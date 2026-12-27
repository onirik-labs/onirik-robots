"""Read hardware/assembly/build.yaml: how the robot goes together. See the comment at its top.

A text in that file can name a size, as {name}. sizes() works the sizes of the robot out from robot.yaml, so that no text repeats a number."""
import math

from hardware.cad import registry

from . import ROOT, bom, config, derived
from .robot import SourceError, read_yaml
from .words import number

SCHEMA = 1
NAME = "hardware/assembly/build.yaml"
LISTS = ("parts", "bom", "drawings", "places", "fasteners", "us")  # what a step uses; the build notes list them
TUTORIAL = ("at", "title", "who", "power", "need", "frames", "do", "done", "warn", "danger", "open", "measure", "details")  # see tools/oniri_gen/tutorial.py
MARKS = ("inventory",)  # inventory: true is the parts list at the start; tutorial.py fills its parts box from every other step


def parts(robot):
    """Every part of every module, by id."""
    everything = config.Config(robot.get("/version"), tuple(sorted({m for c in config.valid(robot) for m in c.modules})))
    return {p.id: p for p in registry.parts(robot, everything)}


def boxes(robot, every):
    """Two corners of each part, in mm, measured from the rear end of the frame, its right side and the ground."""
    shift = [registry._mm(robot.num(f"/frame/{k}_m")) / 2 for k in ("length", "width")] + [0]
    return {id: tuple(tuple(round(v + s, 6) for v, s in zip(corner, shift)) for corner in derived.bounds(p)) for id, p in every.items()}


def sizes(robot, box):
    """The sizes that a text can name and that robot.yaml decides, in mm."""
    mm = lambda pointer: registry._mm(robot.num(pointer))  # noqa: E731
    lip = box["camera_shelf"]
    pivot_from_rear = mm("/frame/length_m") / 2 + mm("/casters/pivot/x_m")
    ground = lambda sensor: box[robot.get(f"{sensor}/mount/parent")][1][2] + sum(mm(f"{sensor}/{k}/2") for k in ("mount/xyz_m", "frame_xyz_m"))  # noqa: E731
    return {
        "diagonal": math.hypot(mm("/frame/length_m"), mm("/frame/width_m")),
        "under": box["rail_bottom_left"][0][2],
        "cross_from_end": box["under_cross_rear"][0][0],
        "under_front": mm("/frame/underside_front_m"),
        "stance": round(abs(registry.stance(robot)), 1),
        "plate_rear": mm("/frame/floor_plate_rear_m"),
        "plate_model": box["rail_bottom_left"][0][2] + mm("/frame/tube_m"),  # the floor plate on the bottom tubes
        "plate_gap": mm("/frame/floor_plate_rear_m") - box["rail_bottom_left"][0][2] - mm("/frame/tube_m"),
        "floor_thick": mm("/frame/floor_plate/thickness_m"),
        "axle_level": box["rail_bottom_left"][0][2] - mm("/drive/wheel/diameter_m") / 2,  # below the box, with the robot level
        "axle_now": mm("/frame/underside_front_m") - mm("/drive/wheel/diameter_m") / 2,  # and as built
        "under_gap": mm("/frame/under_frame/gap_m"),
        "frame_top": box["rail_top_left"][1][2],
        "axle_height": mm("/drive/wheel/diameter_m") / 2,
        **{f"slot_{k}": (box["wheel_bracket_left"][0][2] + box["wheel_bracket_left"][1][2] + s * mm("/drive/wheel_bracket/slot_m/1")) / 2
           for k, s in (("low", -1), ("high", 1))},  # the slot is centred in the web
        "axle_from_rear": mm("/frame/length_m") / 2 + mm("/drive/axle_x_m"),
        "bolt_circle": mm("/drive/wheel/bolt_circle_m"),
        "tyre_gap": mm("/drive/wheel_gap_m"),
        "lidar_shelf_top": box["lidar_shelf"][1][2],
        "lidar_shelf_thick": mm("/mounts/lidar_shelf/thickness_m"),
        "lidar_shelf_out": mm("/mounts/lidar_shelf/out_m"),
        "lidar_shelf_wide": mm("/mounts/lidar_shelf/width_m"),
        "lidar_shelf_high": mm("/mounts/lidar_shelf/height_m"),
        "camera_shelf_drop": mm("/mounts/camera_shelf/drop_m"),
        "bracket_deep": mm("/mounts/camera_bracket_printed/size_m/0"),
        "shelf_room": mm("/mounts/camera_shelf/out_m") - mm("/mounts/camera_shelf/thickness_m"),
        "lidar_height": ground("/sensors/lidar"),
        "camera_shelf_top": lip[1][2],
        "camera_height": ground("/sensors/camera"),
        "battery_raised": box["battery"][0][2] - box["floor_plate"][1][2],
        "battery_room": mm("/frame/tube_m") - mm("/frame/length_m") / 2 - box["battery"][0][0],  # it reaches this far under the rear top tube
        "caster_pivot_from_rear": pivot_from_rear,
        "caster_pivot_from_side": mm("/frame/width_m") / 2 - abs(mm("/casters/pivot/y_m")),
        "caster_overhang": mm("/casters/fork/trail_m") + mm("/casters/wheel/diameter_m") / 2 - pivot_from_rear,  # how far the wheel swings past the rear edge
        "caster_side_overhang": mm("/casters/fork/trail_m") + mm("/casters/wheel/diameter_m") / 2 - mm("/frame/width_m") / 2 + abs(mm("/casters/pivot/y_m")),
        "caster_swing": mm("/casters/fork/trail_m") + mm("/casters/wheel/diameter_m") / 2,  # estimate: trail and wheel radius, without the pedal
        **{f"caster_{name}_{i}": v * 1000 for name, key in (("bolts", "bolt_pattern_m"), ("plate", "plate_m")) for i, v in enumerate(robot.vec(f"/casters/{key}"))},
        "pad_from_rear": mm("/casters/pad/from_rear_m"),
        "pad_from_side": mm("/casters/pad/from_side_m"),
        **_lidar_plate(robot, mm),
    }


def _lidar_plate(robot, mm):
    """The printed lidar plate on its shelf: its size, what it leaves of the shelf, and its holes."""
    plate = "/mounts/lidar_plate_printed"
    if "lidar_plate_printed" not in robot.get("/mounts"):
        return {}
    deep, wide, thick = (registry._mm(v) for v in robot.vec(f"{plate}/size_m"))
    return {
        "plate_deep": deep, "plate_wide": wide, "plate_thick": thick,
        "plate_spare_front": (mm("/mounts/lidar_shelf/out_m") - deep) / 2,
        "plate_spare_side": (mm("/mounts/lidar_shelf/width_m") - wide) / 2,
        "lidar_holes_pitch": mm(f"{plate}/lidar_holes/pitch_m"),
        "shelf_bolt_pitch": mm(f"{plate}/shelf_bolts/pitch_m"),
        "shelf_bolt_hole": mm(f"{plate}/shelf_bolts/hole_m"),
    }  # fmt: skip


def _plate_bolts(robot, values, known):
    """How far the screws of the lidar plate reach, from the lengths in values: the M2.5 into the lidar, the M4 into its nut. Stops when a
    length does not fit, as a wrong one would press into the lidar or hold on half a nut."""
    if "plate_thick" not in known:
        return {}
    thick, steel = known["plate_thick"], registry._mm(robot.num("/mounts/lidar_shelf/thickness_m"))
    pocket = registry._mm(robot.num("/mounts/lidar_plate_printed/shelf_bolts/nut_depth_m"))
    screw_in = values["lidar_screw"] - thick
    tip = values["shelf_bolt"] - values["washer"] - steel  # above the shelf, inside the plate
    low, high = thick - pocket + values["nut_fill"] * pocket, thick - values["tip_clearance"]
    if not 0 < screw_in <= values["lidar_screw_max"]:
        raise SourceError(f"{NAME}: an M2.5 x {values['lidar_screw']} goes {screw_in:g} mm into the lidar; at most {values['lidar_screw_max']} mm")
    if not low - 1e-9 <= tip <= high + 1e-9:
        raise SourceError(f"{NAME}: an M4 x {values['shelf_bolt']} with its washer ends {tip:g} mm into the plate; it must be {low:g} to {high:g} mm")
    return {"lidar_screw_in": screw_in, "m4_below_lidar": thick - tip, "m4_tip_min": low, "m4_tip_max": high}


def _supply_screws(values, known):
    """How far the screws of the 24 V supply go into its case, from their length and the washers under their heads. Stops when one goes
    too far: inside the case is mains."""
    if "supply_screw" not in values:
        return {}
    into = values["supply_screw"] - known["floor_thick"] - values["supply_washers"] * values["washer"]
    if not 0 < into <= values["supply_screw_max"] + 1e-9:
        raise SourceError(f"{NAME}: an M4 x {values['supply_screw']} with {values['supply_washers']} washers goes {into:g} mm into the supply; "
                          f"at most {values['supply_screw_max']} mm")
    return {"supply_screw_in": into}


def filled(value, names, file=NAME):
    """The same data, with every {name} in its texts replaced."""
    if isinstance(value, dict):
        return {key: filled(child, names, file) for key, child in value.items()}
    if isinstance(value, list):
        return [filled(child, names, file) for child in value]
    if not isinstance(value, str):
        return value
    try:
        return value.format_map(names)
    except (KeyError, ValueError, IndexError) as error:
        raise SourceError(f"{file}: {value!r} names a size that nobody defines: {error}") from None


def paged(pages, ids, file=NAME):
    """Step to its page. pages: each page with its first step, in the order of the steps, so that no step is on two pages or on none."""
    if not pages or [*pages.values()] != [id for id in ids if id in pages.values()] or next(iter(pages.values())) != ids[0]:
        raise SourceError(f"{file}: pages: each page needs its first step, in the order of the steps, and the first page begins at {ids[0]}")
    starts, out, page = {first: name for name, first in pages.items()}, {}, None
    for id in ids:
        page = starts.get(id, page)
        out[id] = page
    return out


class Assembly:
    """data is the file, with every size that a text names filled in."""

    def __init__(self, data, names):
        self.names = names  # name to text
        self.data = filled(data, names)

    def __getitem__(self, key):
        return self.data[key]

    def value(self, name):
        """A number of values, as it is written."""
        return self.data["values"][name]


def load(robot, root=ROOT):
    data = read_yaml(root, NAME)
    every = parts(robot)
    if found := _problems(data, robot, every, {row.id for row in bom.load(root)}):
        raise SourceError("\n".join(f"{NAME}: {line}" for line in found))
    values = data["values"]
    known = sizes(robot, boxes(robot, every))
    base = [p for p in every.values() if p.module is None]
    known |= {"chassis_model": round(derived.chassis_kg(base), 1), "chassis_weighed": robot.num("/measured/chassis/kg")}
    if both := known.keys() & values.keys():
        raise SourceError(f"{NAME}: robot.yaml decides {min(both)}, so it cannot be in values")
    known |= _plate_bolts(robot, values, known) | _supply_screws(values, known)
    names = {name: number(value) for name, value in known.items()} | {name: str(value) for name, value in values.items()}
    for name, pointer in (("battery_size", "/components/battery/size_m"), ("bracket_size", "/mounts/camera_bracket_printed/size_m")):
        names[name] = " x ".join(number(registry._mm(v)) for v in robot.vec(pointer))
    names["measured_cut_list"] = ", ".join(f"{count} x {number(registry._mm(length))}" for length, count in robot.get("/measured/cut_list/tubes_m"))
    return Assembly(data, names)


def _problems(data, robot, every, rows):
    """Names that do not exist. The drawings are checked in drawings.build, which makes them."""
    found = []
    if data.get("schema") != SCHEMA:
        found.append(f"schema is not {SCHEMA}")
    if data["revision"] != robot.get("/revision"):
        found.append(f"it is for revision {data['revision']}, and robot.yaml is {robot.get('/revision')}: go through every step, then change it")
    components = robot.get("/components")
    if unknown := set(data["split"]) - components.keys():
        found.append(f"split: {min(unknown)} is not a component of robot.yaml")
    places = data["small_parts"].keys() | components.keys() - set(data["split"])
    for id, part in data["small_parts"].items():
        if part["bom"] not in rows:
            found.append(f"small_parts/{id}: no row {part['bom']} in bom.csv")
        if id in components:
            found.append(f"small_parts/{id}: robot.yaml has a component with this name")
    used = {"parts": every.keys(), "bom": rows, "places": places}
    for id, step in data["steps"].items():
        if odd := step.keys() - {*LISTS, *TUTORIAL, *MARKS}:
            found.append(f"steps/{id}: a step has no {min(odd)}")
        for key, known in used.items():
            found += [f"steps/{id}: no {name} in {key}" for name in step.get(key, []) if name not in known]
    for key, known in {"parts": {p.id for p in every.values() if p.solid}, "bom": rows}.items():
        if missing := known - {name for step in data["steps"].values() for name in step.get(key, [])}:
            found.append(f"no step says what to do with {', '.join(sorted(missing))} of {key}")
    return found
