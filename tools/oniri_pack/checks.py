"""The quick checks. They need no simulation, and say at once if a change cannot work."""
import math
from dataclasses import dataclass
from itertools import combinations

from oniri_gen import bom, config, derived, validate
from oniri_gen import robot as robot_yaml

from hardware.cad import registry

CLOSE_MM = 5.0  # a hand with a screwdriver, a cable and a bent sheet all need some room


@dataclass(frozen=True)
class Robot:
    """One robot of a pack, as its sources describe it."""

    root: object  # folder with hardware/
    data: robot_yaml.Robot
    rows: tuple
    parts: tuple
    cfg: config.Config


@dataclass(frozen=True)
class Contact:
    a: str  # names of the parts
    b: str
    ids: tuple[str, str]
    gap_mm: float  # below zero they are in the same place, by this much


def load(root):
    """Read and check the sources. Raises SourceError with every problem."""
    data, rows = robot_yaml.load(root), bom.load(root)
    if problems := validate.problems(data, rows):
        raise robot_yaml.SourceError("\n".join(problems))
    cfg = config.default(data)
    return Robot(root, data, tuple(rows), tuple(registry.parts(data, cfg)), cfg)


def contacts(robot):
    """Parts that are in each other's way, or closer than CLOSE_MM, and are not meant to touch. The box around a part stands for the part."""
    out, boxes = [], {p.id: derived.bounds(p) for p in robot.parts if p.solid}
    floor = boxes["floor_plate"][0][2]
    carrier = {p.id: _carrier(robot.data, p) for p in robot.parts}
    for a, b in combinations((p for p in robot.parts if p.solid), 2):
        if _joined(a, b, carrier):
            continue
        if "floor_plate" in (carrier[a.id], carrier[b.id]) and min(boxes[a.id][1][2], boxes[b.id][1][2]) <= floor:
            continue  # the floor plate is between them
        gap = _gap(boxes[a.id], boxes[b.id])
        if gap < CLOSE_MM - 1e-6:
            out.append(Contact(a.name, b.name, (a.id, b.id), round(gap, 1)))
    return sorted(out, key=lambda c: c.gap_mm)


def _gap(a, b):
    """Between two boxes; if they overlap, how far one must move until they do not, as a negative number."""
    apart = [max(a[0][i] - b[1][i], b[0][i] - a[1][i]) for i in range(3)]
    return max(apart) if max(apart) < 0 else math.hypot(*(max(v, 0) for v in apart))


def _carrier(data, part):
    """The part that it stands on."""
    pointer = part.pointer.split("/housing")[0]
    return (data.get(pointer).get("mount") or {}).get("parent")


def _joined(a, b, carrier):
    """Welded or bolted together, one on the other, or on the same bracket."""
    if a.system == b.system == "frame" or a.external or b.external:
        return True
    if carrier[a.id] == b.id or carrier[b.id] == a.id:
        return True
    if a.system == b.system == "drive" and a.pointer.split("/")[1] == b.pointer.split("/")[1] != "components":
        return True  # a caster is a wheel in a fork
    if {a.system, b.system} == {"frame", "drive"} and "components" not in a.pointer + b.pointer:
        return True  # a wheel in its bracket, a caster under its pad
    same = carrier[a.id] is not None and carrier[a.id] == carrier[b.id]
    return same and carrier[a.id] != "floor_plate"


def totals(robot):
    """Mass, balance and cost, worked out from the part list."""
    parts, cost = robot.parts, bom.cost(robot.rows, robot.cfg.modules)
    centre = derived.centre_of_mass(parts)
    low, high, _ = derived.overall(parts)
    return {
        "mass_kg": derived.mass_kg(parts),
        "centre_mm": centre,
        "drive_share": derived.drive_share(parts, registry.bodies(robot.data)),
        "size_mm": tuple(b - a for a, b in zip(low, high)),
        "cost_eur": cost.eur,
        "unpriced": cost.unpriced,
    }


def warnings(robot):
    """What stops the robot from standing or driving, in words."""
    sums, out = totals(robot), []
    if not 0 < sums["drive_share"] < 1:
        out.append("The centre of mass is not between the drive wheels and the casters: the robot falls over.")
    low, high = min(p.pos[1] for p in robot.parts if p.id.startswith("wheel_")), max(p.pos[1] for p in robot.parts if p.id.startswith("wheel_"))
    if not low < sums["centre_mm"][1] < high:
        out.append("The centre of mass is not between the two drive wheels: the robot falls to the side.")
    for part in robot.parts:
        if part.solid and part.body == "base" and (bottom := derived.bounds(part)[0][2]) < 0:
            out.append(f"{part.name} is {-bottom:.0f} mm below the floor.")
    return out
