"""Checks across robot.yaml and bom.csv that the JSON schema cannot make."""
from collections import Counter

from hardware.cad import registry

from . import config, derived


def problems(robot, rows):
    """What is wrong, one line each. Empty when the sources agree."""
    found = []
    ids = [row.id for row in rows]
    found += [f"bom.csv: id {i} appears twice" for i in sorted({i for i in ids if ids.count(i) > 1})]
    modules, interfaces = robot.get("/modules"), robot.get("/interfaces")
    found += [f"bom.csv: {r.id} is for module {r.module!r}, which robot.yaml does not have" for r in rows if r.module not in ("base", *modules)]
    for name, spec in modules.items():
        fits = spec["interface"] in interfaces
        if fits == (spec["availability"] == "concept"):
            found.append(f"robot.yaml /modules/{name}: it is {spec['availability']}, but interface {spec['interface']} {'exists' if fits else 'does not exist'}")
    if found:
        return found  # the part lists need modules and interfaces that agree
    of = {row.id: row for row in rows}
    for cfg in config.valid(robot):
        try:
            parts = registry.parts(robot, cfg)
        except ValueError as error:
            found.append(f"{cfg.id}: {error}")
            continue
        for part in parts:
            for bom_id in part.bom:
                if bom_id not in of:
                    found.append(f"robot.yaml {part.pointer}: {bom_id} is not in bom.csv")
                elif of[bom_id].module not in ("base", part.module):
                    found.append(f"robot.yaml {part.pointer}: {bom_id} is listed for module {of[bom_id].module}, not {part.module or 'base'}")
    return list(dict.fromkeys(found))


def without_part(robot, rows):
    """Rows that no part in robot.yaml points at: you need them, but neither the models nor the CAD know them."""
    used = {bom_id for cfg in config.valid(robot) for part in registry.parts(robot, cfg) for bom_id in part.bom}
    return [row.id for row in rows if row.id not in used]


def chassis(robot, parts):
    """The model against the scale, and how far each mass that nobody has weighed would move the model. Not a failure: the scale is right
    (owner, 2026-12-14), but nobody knows which masses of robot.yaml are wrong, and a mass fitted to the scale would hide that."""
    model, weighed = derived.chassis_kg(parts), robot.num("/measured/chassis/kg")
    return [f"chassis: model {model:.3f} kg, weighed {weighed:g} kg, {model - weighed:.3f} kg not explained",
            "chassis, suspects: " + ", ".join(f"{name} {kg:+.2f} kg" for name, kg in suspects(robot, parts))]


def tubes(robot, parts):
    """The tubes of the model against the owner's cut list. Not a failure yet: where the frame underneath goes is still asked."""
    model = Counter(round(max(p.primitive.size)) for p in parts if p.builder == "base:square_tube")
    cut = Counter({round(length * 1000): count for length, count in robot.get("/measured/cut_list/tubes_m")})
    text = lambda counts: ", ".join(f"{n} x {length}" for length, n in sorted(counts.items(), reverse=True)) or "nothing"  # noqa: E731
    return f"cut list: measured {text(cut)}; only in the model {text(model - cut)}; only measured {text(cut - model)}"


def suspects(robot, parts):
    """Masses that are estimates, each with what one plausible change does to the chassis; "all of it" is an upper bound. The tube wall (1.5)
    and the floor plate (1 mm) were measured on 2026-12-14, so they are suspects only while robot.yaml has them thicker; the casters were weighed."""
    tube, wall = (1000 * robot.num(f"/frame/{k}_m") for k in ("tube", "tube_wall"))
    section = lambda t: tube**2 - (tube - 2 * t) ** 2  # noqa: E731
    of = lambda pointer: sum(p.mass_kg for p in parts if p.pointer.startswith(pointer))  # noqa: E731
    thick = 1000 * robot.num("/frame/floor_plate/thickness_m")
    found = [(f"tube wall {wall:g} -> 1.5 mm", tubes_kg(parts) * (section(1.5) / section(wall) - 1))] if wall > 1.5 else []
    found += [(f"floor plate {thick:g} -> 1 mm", of("/frame/floor_plate") * (1 / thick - 1))] if thick > 1 else []
    wheels = [p for p in parts if p.pointer == "/drive/wheel"]
    cut = sum(length * count for length, count in robot.get("/measured/cut_list/tubes_m"))
    model = sum(max(p.primitive.size) for p in parts if p.builder == "base:square_tube") / 1000
    found += [(f"tube as cut, {model:.2f} -> {cut:.2f} m", tubes_kg(parts) * (cut / model - 1))] if abs(cut - model) > 1e-6 else []
    return found + [
        ("pads as foam, 1200 -> 100 kg/m3", of("/casters/pad") * (100 / 1200 - 1)),
        ("welds and bolts, all of them", -of("/components/welds_and_bolts")),
        (f"wheels {wheels[0].mass_kg:g} -> {wheels[0].mass_kg - 0.5:g} kg each", -0.5 * len(wheels)),
    ]


def tubes_kg(parts):
    return sum(p.mass_kg for p in parts if p.builder == "base:square_tube")


def report(robot, rows):
    """Lines that make validate prints when the sources are right."""
    parts = registry.parts(robot)
    base = config.default(robot).id
    lines = ["schema OK", f"{base} mass {derived.mass_kg(parts):.3f} kg", "configurations: " + ", ".join(c.id for c in config.valid(robot))]
    lines += chassis(robot, parts)
    lines.append(tubes(robot, parts))
    if miss := registry.slot_miss(robot):
        lines.append(f"wheel bracket: {miss}")
    if miss := registry.plate_miss(robot):
        lines.append(miss)
    lean = registry.stance(robot)
    lines.append(f"stance: {abs(lean):.1f} degrees nose-{'up' if lean > 0 else 'down'}; the model keeps the box level")
    for name, spec in robot.get("/modules").items():
        note = config.concept_note(robot, name) if spec["availability"] == "concept" else spec["availability"]
        lines.append(f"{name}: {note}")
    unpriced = [row.id for row in rows if row.unit_price_eur is None]
    lines.append(f"TBD in robot.yaml: {', '.join(robot.tbd()) or 'nothing'}")
    lines.append(f"TBD prices in bom.csv: {', '.join(unpriced) or 'none'}")
    lines.append(f"bom.csv rows without a part: {', '.join(without_part(robot, rows)) or 'none'}")
    return lines
