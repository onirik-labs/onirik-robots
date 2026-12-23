"""What the web pages read: robot.json, bom.json, parts.json, configs.json and site.json, as dictionaries.

Lengths are millimetres in robot axes (x forward, y left, z up, origin on the ground under the centre of the frame). Every file
path and link is relative to the folder of site.json, the root of the site. A number comes with the status of the least certain
number behind it; a value that is not known yet is null with status TBD.
"""
from itertools import permutations
from math import hypot

from hardware.cad import registry

from . import bom, cad, config, derived
from .robot import TBD

SCHEMA = 1
CURRENCY = "EUR"
FILES = "files"  # folder with the copies that visitors download

STATUS_TEXT = {
    "design": "Chosen by us",
    "datasheet": "From the manufacturer",
    "listing": "From a shop page, not measured yet",
    "estimate": "Our best guess",
    "measured": "Measured on a real part",
    TBD: "We do not have this number yet",
}
TYPES = {"lidar_2d": "2D lidar", "lidar_3d": "3D lidar", "rgbd": "RGB-D camera", "differential": "Differential drive, two hub motors"}

# Values of a part that are somewhere else in robot.yaml than in its own block, or that its own block names
FACTS = {
    "/frame": (("Material", "/frame/material", None), ("Tube wall", "/frame/tube_wall_m", "mm")),
    "/frame/floor_plate": (("Corner notches", "/frame/floor_plate/corner_notch_m", "mm"),),
    "/drive/wheel": (("Model", "/drive/wheel/model", None),),
    "/casters/wheel": (("Model", "/casters/model", None),),
    "/casters/fork": (("Model", "/casters/model", None), ("Swivel offset", "/casters/fork/trail_m", "mm")),
    "/components/battery": (
        ("Model", "/power/battery_model", None), ("Energy", "/power/battery_energy_wh", "Wh"),
        ("Output voltage", "/power/battery_output_v_ac", "V AC"), ("Output power", "/power/battery_output_w", "W"),
    ),
    "/components/power_supply": (
        ("Model", "/power/supply_model", None), ("Output voltage", "/power/supply_output_v_dc", "V DC"),
        ("Output current", "/power/supply_output_a", "A"),
    ),
    "/components/computer": (("Model", "/compute/model", None),),
    "/components/network_switch": (("Model", "/compute/network", None),),
}  # fmt: skip

# Rows of the specs table that name something to buy, and its id in bom.csv; the sensors say theirs in robot.yaml
BOUGHT = {"drive_type": "drive", "battery": "battery", "supply": "psu", "computer": "jetson", "network": "network_switch"}


def build(robot, rows):
    """File name to its content."""
    found = {cfg.id: registry.parts(robot, cfg) for cfg in config.valid(robot)}
    every = {part.id: part for parts in found.values() for part in parts}
    return {
        "robot.json": _robot(robot, rows, found),
        "bom.json": _bom(rows, every.values()),
        "parts.json": _parts(robot, every.values()),
        "configs.json": _configs(robot, rows, found),
        "site.json": _site(robot, rows, found),
    }


def _identity(robot):
    return {"schema": SCHEMA} | {key: robot.get(f"/{key}") for key in ("name", "version", "revision")}


def _robot(robot, rows, found):
    parts = found[config.default(robot).id]
    return _identity(robot) | {
        "statuses": STATUS_TEXT,
        "systems": [{"id": id, "name": name} for id, name in registry.SYSTEMS.items()],
        "specs": _specs(robot, rows, parts),
        "dimensions": _dimensions(robot, parts),
    }


def _site(robot, rows, found):
    default = config.default(robot)
    keep = ("id", "name", "modules", "parts", "mass_kg", "dimensions_mm", "cost")
    known = ("id", "name", "availability", "mass_kg", "mass_status", "cost", "price_status")
    catalogue = _configs(robot, rows, found)
    return _identity(robot) | {
        "poster": "poster.svg",
        "default": default.id,
        "currency": CURRENCY,
        "configs": [{key: cfg[key] for key in keep} for cfg in catalogue["configs"]],
        "modules": [{key: module[key] for key in known} for module in catalogue["modules"]],
        "specs": _specs(robot, rows, found[default.id]),
        "links": {
            "explore": "?config={config}",
            "part": "?config={config}&part={part}",
            "drawings": "drawings/?config={config}&part={part}",
            "cad": "drawings/?config={config}&part={part}",  # the old name, for a landing page that still asks for it
            "bom": "reference/bom/",
            "specs": "reference/specs/",
        },
    }


def _configs(robot, rows, found):
    default, modules = config.default(robot), robot.get("/modules")
    base = {part.id for part in found[default.id]}
    configs = []
    for cfg in config.valid(robot):
        parts = found[cfg.id]
        low, high, _ = derived.overall(parts)
        configs.append({
            "id": cfg.id,
            "name": _name(robot, cfg),
            "modules": list(cfg.modules),
            "parts": [p.id for p in parts],
            "mass_kg": _n(derived.mass_kg(parts), 3),
            "mass_status": derived.weakest(p.mass_status for p in parts),
            "centre_of_mass_mm": [_n(v) for v in derived.centre_of_mass(parts)],
            "dimensions_mm": {key: _n(b - a) for key, a, b in zip(("length", "width", "height"), low, high)},
            "cost": _cost(bom.cost(rows, cfg.modules)),
            "files": {"step": f"{FILES}/{cad.step_file(cfg)}"},
        })  # fmt: skip
    catalogue = []
    for id, spec in modules.items():
        own = [row for row in rows if row.module == id]
        priced = {row.price_status for row in own if row.price_status}
        parts = [] if spec["availability"] == "concept" else [p for p in found[config.Config(default.version, (id,)).id] if p.id not in base]
        catalogue.append({
            "id": id,
            "name": spec["name"],
            "availability": spec["availability"],
            "selectable": spec["availability"] != "concept",
            "reason": _reason(robot, spec),
            "parts": [p.id for p in parts],
            "mass_kg": _n(derived.mass_kg(parts), 3) if parts else None,
            "mass_status": derived.weakest(p.mass_status for p in parts) if parts else None,
            "cost": _cost(bom.cost(own, (id,))) if own else None,
            "price_status": derived.weakest(priced) if priced else None,
        })  # fmt: skip
    return _identity(robot) | {
        "default": default.id,
        "currency": CURRENCY,
        "aliases": _aliases(robot),
        "modules": catalogue,
        "configs": configs,
        "files": {"glb": f"{FILES}/{cad.GLB}"},
    }


def _reason(robot, spec):
    revision = f"{robot.get('/version').upper()} revision {robot.get('/revision')}"
    return {
        "available": f"Built on {revision}.",
        "planned": f"Fits {revision}. Not built yet.",
        "concept": f"Planned for a future version: {revision} has no {spec['interface'].replace('_', ' ')} to attach it to.",
    }[spec["availability"]]


def _aliases(robot):
    """Ids with the modules in another order, as someone may type them, to the id that is used everywhere."""
    orders = ((cfg, order) for cfg in config.valid(robot) for order in permutations(cfg.modules) if order != cfg.modules)
    return {config.Config(cfg.version, order).id: cfg.id for cfg, order in orders}


def _name(robot, cfg):
    names = [robot.get(f"/modules/{module}/name") for module in cfg.modules]
    return f"{robot.get('/name')} {cfg.version.upper()}" + (f" with {' and '.join(n.lower() for n in names)}" if names else "")


def _cost(cost):
    return {"eur": _n(cost.eur, 2), "unpriced": cost.unpriced}


def _bom(rows, parts):
    listed = []
    for row in rows:
        own = [p for p in parts if row.id in p.bom]
        listed.append({
            "id": row.id,
            "part": row.part,
            "qty": row.qty,
            "unit_price_eur": _n(row.unit_price_eur, 2),
            "line_eur": _n(row.line_eur, 2),
            "price_status": row.price_status or TBD,
            "supplier": row.supplier,
            "link": row.link,
            "datasheets": _sheets(row),
            "module": None if row.module == "base" else row.module,
            "notes": row.notes,
            "parts": [p.id for p in own],
            "on_model": any(p.solid for p in own),
        })  # fmt: skip
    return {"schema": SCHEMA, "currency": CURRENCY, "rows": listed, "not_on_model": [row["id"] for row in listed if not row["on_model"]]}


def _sheets(row):
    return [{"label": sheet.label, "url": sheet.url} for sheet in row.datasheets]


def _parts(robot, parts):
    listed = []
    for part in parts:
        block = robot.get(part.pointer)
        listed.append({
            "id": part.id,
            "name": part.name,
            "system": part.system,
            "module": part.module,
            "status": part.status,
            "solid": part.solid,
            "external": part.external,
            "note": block.get("note"),
            "shape": _shape(part),
            "position_mm": [_n(v, 3) for v in part.pos],
            "rotation_deg": [_n(v, 3) for v in part.rpy],
            "explode_mm": list(part.explode),
            "spec": _part_spec(robot, part),
            "bom": list(part.bom),
            "files": {kind: f"{FILES}/{name}" for kind, name in part.cad_files.items()},
        })  # fmt: skip
    return {"schema": SCHEMA, "parts": listed}


def _shape(part):
    """None for a part that is only a mass in the models."""
    if not part.solid:
        return None
    if isinstance(part.primitive, registry.Box):
        return {"kind": "box", "size_mm": [_n(v, 3) for v in part.primitive.size]}
    return {"kind": "cylinder", "diameter_mm": _n(2 * part.primitive.radius, 3), "length_mm": _n(part.primitive.height, 3), "axis": part.primitive.axis}


def _part_spec(robot, part):
    block, shape, out = robot.get(part.pointer), part.primitive, []
    if not part.solid:
        pass
    elif isinstance(shape, registry.Box):
        out += [_field(label, v, "mm", part.status, 3) for label, v in zip(("Length", "Width", "Height"), shape.size)]
    else:
        out += [_field("Diameter", 2 * shape.radius, "mm", part.status, 3)]
        out += [_field("Height" if shape.axis == "z" else "Width", shape.height, "mm", part.status, 3)]
    out.append(_field("Mass", part.mass_kg, "kg", part.mass_status, 3))
    out += [_fact(robot, *fact) for fact in FACTS.get(part.pointer, ())]
    if part.pointer.startswith("/sensors/"):
        out.append(_fact(robot, "Model", f"{part.pointer.split('/housing')[0]}/model"))
    if part.module:
        out.append(_fact(robot, "Material", f"{part.pointer}/material"))
    # A value of its own that is still open, such as a hole that is not cut yet
    out += [_field(_words(key), None, None, TBD) for key, value in block.items() if value == TBD]
    return out


def _words(key):
    """cable_hole_m is Cable hole."""
    return key.rsplit("_", 1)[0].replace("_", " ").capitalize()


def _fact(robot, label, pointer, unit=None):
    value = robot.get(pointer)
    if value == TBD:
        return _field(label, None, unit, TBD)
    if unit == "mm":
        value *= 1000
    return _field(label, TYPES.get(value, value), unit, robot.get(f"{pointer.rsplit('/', 1)[0]}/status"), 3)


def _field(label, value, unit, status, digits=1):
    return {"label": label, "value": value if value is None or isinstance(value, str) else _n(value, digits), "unit": unit, "status": status}


def _specs(robot, bom_rows, parts):
    """The table on the specs page, for the base robot."""
    by_id = {p.id: p for p in parts}
    sides = {d["id"]: d for d in _dimensions(robot, parts)}
    dimension = lambda id: {key: sides[id][key] for key in ("label", "value", "unit", "status")}  # noqa: E731
    mass = derived.weakest(p.mass_status for p in parts)
    rows = [
        ("Size", "length", dimension("length")),
        ("Size", "width", dimension("width")),
        ("Size", "height", dimension("height")),
        ("Size", "frame_top", dimension("frame_top")),
        ("Size", "mass", _field("Mass", derived.mass_kg(parts), "kg", mass)),
        # owner: the site shows the weighed chassis beside the model's mass, which does not match it yet
        ("Size", "chassis_mass", _field(f"Chassis, with wheels and casters, no battery or sensors, weighed {robot.get('/measured/chassis/date')}",
                                        robot.num("/measured/chassis/kg"), "kg", robot.get("/measured/chassis/status"))),
        ("Size", "centre_of_mass", _field("Height of the centre of mass", derived.centre_of_mass(parts)[2], "mm", mass)),
        ("Drive", "drive_type", _fact(robot, "Drive", "/drive/type")),
        ("Drive", "wheel_diameter", dimension("wheel_diameter")),
        ("Drive", "track_width", dimension("track_width")),
        ("Drive", "wheel_torque", _fact(robot, "Torque limit per wheel", "/drive/torque_limit_nm", "N m")),
        ("Drive", "drive_share", _field("Weight on the drive wheels", 100 * derived.drive_share(parts, registry.bodies(robot)), "%", mass)),
        ("Drive", "caster_diameter", _field("Caster wheel diameter", 2 * by_id["caster_wheel_left"].primitive.radius, "mm", by_id["caster_wheel_left"].status)),
        ("Power", "battery", _fact(robot, "Battery", "/power/battery_model")),
        ("Power", "battery_energy", _fact(robot, "Battery energy", "/power/battery_energy_wh", "Wh")),
        ("Power", "battery_output", _fact(robot, "Battery output", "/power/battery_output_w", "W")),
        ("Power", "supply", _fact(robot, "Drive supply", "/power/supply_model")),
        ("Power", "supply_voltage", _fact(robot, "Drive supply voltage", "/power/supply_output_v_dc", "V DC")),
        ("Power", "supply_current", _fact(robot, "Drive supply current", "/power/supply_output_a", "A")),
        ("Compute", "computer", _fact(robot, "Computer", "/compute/model")),
        ("Compute", "network", _fact(robot, "Network", "/compute/network")),
    ]  # fmt: skip
    for id, sensor in robot.get("/sensors").items():
        rows.append(("Sensors", id, _fact(robot, TYPES[sensor["type"]], f"/sensors/{id}/model")))
        rows.append(("Sensors", f"{id}_height", dimension(f"{id}_height")))
    sheets = {row.id: _sheets(row) for row in bom_rows}
    bought = BOUGHT | {id: sensor["bom"][0] for id, sensor in robot.get("/sensors").items()}
    return [{"id": id, "group": group} | field | {"datasheets": sheets[bought[id]] if id in bought else []} for group, id, field in rows]


def _dimensions(robot, parts):
    """Lines to draw over the model, from one point to another."""
    by_id = {p.id: p for p in parts}
    low, high, touching = derived.overall(parts)
    # The printed bracket sets where the camera is, and nobody has measured it
    sides = [derived.weakest({by_id[id].status for id in ids} | {robot.get("/mounts/camera_bracket_printed/status")}) for ids in touching]
    top, ground = by_id["rail_top_left"].pos[2] + by_id["rail_top_left"].primitive.size[2] / 2, robot.get("/casters/status")
    wheel, other = by_id["wheel_left"], by_id["wheel_right"]
    out = [
        _line("length", "Overall length", (low[0], low[1], 0), (high[0], low[1], 0), sides[0]),
        _line("width", "Overall width", (low[0], low[1], 0), (low[0], high[1], 0), derived.weakest(by_id[id].status for id in touching[1])),
        _line("height", "Overall height", (low[0], high[1], 0), (low[0], high[1], high[2]), derived.weakest((sides[2], ground))),
        _line("frame_top", "Height of the frame top", (low[0], low[1], 0), (low[0], low[1], top), derived.weakest((by_id["rail_top_left"].status, ground))),
        _line("wheel_diameter", "Drive wheel diameter", (wheel.pos[0], high[1], 0), (wheel.pos[0], high[1], 2 * wheel.primitive.radius), wheel.status),
        _line("track_width", "Track width", other.pos, wheel.pos, wheel.status),
    ]  # fmt: skip
    for frame in registry.sensor_frames(robot):
        spec = robot.get(frame.pointer)
        label = {"rgbd": "Camera height"}.get(spec["type"], "Lidar scan height")
        # It stands on the casters, the camera on its printed bracket; the lidar on its printed plate, which its mount status says
        statuses = {spec["status"], ground, spec["mount"].get("status", spec["status"])}
        if spec["type"] == "rgbd":
            statuses.add(robot.get("/mounts/camera_bracket_printed/status"))
        status = derived.weakest(statuses)
        out.append(_line(f"{frame.sensor}_height", label, (*frame.pos[:2], 0), frame.pos, status))
    return out


def _line(id, label, start, end, status):
    value = hypot(*(b - a for a, b in zip(start, end)))
    return {"id": id} | _field(label, value, "mm", status) | {"from_mm": [_n(v, 3) for v in start], "to_mm": [_n(v, 3) for v in end]}


def _n(value, digits=1):
    """Rounded, and without a decimal point if it is whole."""
    if value is None:
        return None
    value = round(value, digits)
    return int(value) if value == int(value) else value
