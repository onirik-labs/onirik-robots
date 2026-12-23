"""Read hardware/assembly/motor-test.yaml, the first test of the motor drivers on the table.

    load(robot, wiring, root)   the file, checked, with every {name} filled in
    build(data, wiring)         what the page reads, see docs/src/data/motor-test.json
    drawings(robot, data, wiring)   the pictures of the page, name to SVG

A number that wiring.yaml or robot.yaml has comes from there, also in the commands that people copy into odrivetool."""
import json
import math
import re

from jsonschema import Draft202012Validator

from . import ROOT, assembly, motor_pictures
from . import wiring as wiring_yaml
from .robot import SourceError, read, read_yaml

NAME = "hardware/assembly/motor-test.yaml"
SCHEMA = "hardware/assembly/motor-test.schema.json"
OURS = "ours"  # a detail that nobody else says
BRAKE = "config.brake_resistor0."
HEARTBEAT = 0x01  # the command of the message; the number of the driver is in front of it
LETTERS = "abcd"  # 3a to 3d: a step between two others gets a letter, so that no number changes
# The table has neither studs nor grey blocks (owner, 2026-12-17). The robot's studs come with its wiring, and no step of the table names them (2026-12-21)
NO_STUD = re.compile(r"\b(studs?|blocks?)\b", re.I)
HIDDEN = ("id", "at", "thing", "also", "from", "link", "code", "check", "who", "page", "url")  # keys of a step that no reader sees as text
MOST_WORDS = 30  # of do, warn and done together, see docs/dev/TUTORIALS.md: more is two steps


def load(robot, wiring, root=ROOT):
    """wiring: what wiring.load() returns."""
    data = read_yaml(root, NAME)
    limits, found = data.get("limits", {}), []
    if twice := limits.keys() & wiring["limits"].keys():
        found.append(f"limits/{min(twice)} is in wiring.yaml too: take it out here")
    if data.get("revision") != robot.get("/revision"):
        found.append(f"it is for revision {data.get('revision')}, and robot.yaml is {robot.get('/revision')}: go through every line, then change it")
    _stop(found)
    data = assembly.filled(data, names(robot, wiring, limits), NAME)
    for error in Draft202012Validator(json.loads(read(root, SCHEMA))).iter_errors(data):
        found.append(f"{'/'.join(map(str, error.absolute_path)) or 'the file'}: {error.message}")
    _stop(found)
    for step in data["steps"]:
        step.setdefault("do", [])
    _stop(_wrong(data, wiring))
    return data


def _stop(found):
    if found:
        raise SourceError("\n".join(f"{NAME}: {line}" for line in found))


def _text(value):
    """24.0 stays 24.0, because the meter shows it like that."""
    return str(value) if isinstance(value, (str, float)) else f"{value:g}"


def names(robot, wiring, own):
    """What a text can name: the limits of wiring.yaml and of this file, and a few numbers made from them."""
    limits = wiring["limits"]
    first, second = limits["first_turns_s"], limits["second_turns_s"]
    brake_mm2 = next(c["mm2"] for c in wiring["cables"] if c["id"] == "P4")
    return {key: f"{value:g}" for key, value in limits.items()} | {key: _text(value) for key, value in own.items()} | {
        "terminals": ", ".join(wiring["driver_terminals"]),
        "power_wire": wiring_yaml._cable(next(c for c in wiring["cables"] if c["id"] == "P1"))["size"],
        "brake_wire": f"{brake_mm2:g} mm²",
        "cord_mm2": f"{next(c['mm2'] for c in wiring['cables'] if c['id'] == 'AC3'):g}",
        "bolt_circle": f"{robot.num('/drive/wheel/bolt_circle_m') * 1000:g}",
        "first_turn_takes_s": f"{1 / first:g}",
        "second_turn_takes_s": f"{1 / second:g}",
        "second_m_s": f"{second * math.pi * robot.num('/drive/wheel/diameter_m'):.2f}",
        "heartbeat_0": heartbeat(0),
        "heartbeat_1": heartbeat(1),
    } | _mains(robot, wiring, own)


def _mains(robot, wiring, own):
    """What the supply on hand would take from the battery with both drivers at their limit. Calculated: nobody has measured it."""
    amps = float(next(s["first"] for s in wiring["settings"] if s["name"] == "config.dc_max_positive_current"))
    volts, most = robot.num("/power/battery_output_v_ac"), robot.num("/power/battery_output_w")
    watts = 2 * amps * own["supply_v"] / own["lrs_efficiency"]
    return {
        "driver_a": f"{amps:g}",
        "battery_v": f"{volts:g}",
        "battery_w": f"{most:g}",
        "battery_a": f"{most / volts:.1f}",
        "lrs_w": f"{watts:.0f}",
        "lrs_mains_a": f"{watts / own['lrs_power_factor'] / volts:.1f}",
    }


def _texts(value):
    """Every text that a person reads in a step."""
    if isinstance(value, dict):
        return [text for key, one in value.items() if key not in HIDDEN for text in _texts(one)]
    if isinstance(value, list):
        return [text for one in value for text in _texts(one)]
    return [value] if isinstance(value, str) else []


def words(step):
    """What a person reads on the step itself: the lines to do, the warning and the check."""
    return sum(len(text.split()) for text in [*step["do"], *step.get("warn", []), step["done"]])


def heartbeat(driver):
    """The id of the message on the CAN bus, as candump shows it."""
    return f"{driver << 5 | HEARTBEAT:03X}"


def _wrong(data, wiring):
    """What a schema cannot see."""
    steps, sources, settings = data["steps"], data["sources"], {s["name"]: s for s in wiring["settings"]}
    ids, ats = [s["id"] for s in steps], [s["at"] for s in steps]
    measures = [m["id"] for s in steps for m in s.get("measure", [])]
    used = {source for s in steps for text in [*s["details"], *s.get("wrong", [])] for source in text["from"]}
    codes = {code for s in steps for code in (s.get("code"), s.get("check"), *(d.get("code") for d in s["details"])) if code}
    found = [f"{list_} {one} is there twice" for list_, all_ in (("step", ids), ("at", ats), ("measure", measures)) for one in sorted({i for i in all_ if all_.count(i) > 1})]
    found += [f"sources: there is no {one}" for one in sorted(used - sources.keys() - {OURS})]
    found += [f"sources/{one}: no step uses it" for one in sorted(sources.keys() - used)]
    found += [f"steps: there is no picture of {one}, see motor_pictures.py" for one in sorted({n["thing"] for s in steps for n in s["need"]} - motor_pictures.THINGS.keys())]
    page = assembly.paged(data["pages"], ids, NAME)
    part_2 = [s for s in steps if page[s["id"]] == "motor_test"]  # one driver at a time; a step of the next page lists its own parts
    ready = {thing for s in part_2 if s["id"] == "before" for n in s["need"] for thing in (n["thing"], *n.get("also", []))}
    found += [f"steps/before: step {s['at']} needs {n['thing']}, and it is not on the list" for s in part_2 for n in s["need"] if n["thing"] not in ready]
    found += [f"steps/{s['id']}: {text!r} names a stud or a block, and the table has neither" for s in steps for text in _texts(s) if NO_STUD.search(text)]
    if {s["id"] for s in steps if "danger" in s} != motor_pictures.PAIRS.keys():
        found.append("steps: every step with danger, and only those, has a right and a wrong picture in motor_pictures.PAIRS")
    if set(ids) != motor_pictures.STEPS.keys():
        found.append(f"steps: {min(set(ids) ^ motor_pictures.STEPS.keys())} does not have both a step and a picture in motor_pictures.py")
    found += [f"steps/{s['id']}/again: {at} is not a step before it" for s in steps for at in s.get("again", []) if at not in ats[:ids.index(s["id"])]]
    found += [f"steps/{s['id']}: {words(s)} words, more than {MOST_WORDS}: move some to details" for s in steps if words(s) > MOST_WORDS]
    found += [f"steps/{s['id']}: a danger needs a warning and two people" for s in steps if "danger" in s and not (s.get("warn") and "Two people" in s["who"])]
    if ats != sorted(ats, key=lambda at: (int(at.rstrip(LETTERS)), at)):
        found.append("steps: they are not in the order of their numbers")
    found += [f"gui: {row['setting']} has no value for the first test in wiring.yaml" for row in data["gui"] if "setting" in row and not settings.get(row["setting"], {}).get("first")]
    if f"Fuse {data['limits']['fuse']}" not in next(c["to"] for c in wiring["cables"] if c["id"] == "P1"):
        found.append("limits/fuse is not the fuse of cable P1 in wiring.yaml")
    if odd := codes ^ _code(data, wiring).keys():
        found.append(f"code: {min(odd)} is not both in a step and in motor_test.py")
    order = [name for name in settings if name.startswith(BRAKE)]
    if list(settings)[-len(order):] != order or order[-1] != f"{BRAKE}enable":  # fmt: skip
        found.append("wiring.yaml: the brake resistor must be the last of the settings, and its enable the very last")
    return found


def _value(setting):
    """What one types into odrivetool."""
    value = setting.get("code", setting["first"])
    return f"{setting['enum']}.{value}" if "enum" in setting else value


def _settings(wiring):
    return [s for s in wiring["settings"] if s["first"] is not None]


def _readback(setting):
    name = f"odrv0.{setting['name']}"
    if "enum" in setting:
        return f'print({name} == {_value(setting)}, "must be True")'
    return f'print({name}, "must be {_value(setting)}")'


def _code(data, wiring):
    """The commands, name to lines. odrivetool is a Python prompt, so # starts a comment."""
    limits, settings = wiring["limits"], _settings(wiring)
    line = lambda s: f"odrv0.{s['name']} = {_value(s)}"  # noqa: E731
    speed = lambda value: f"odrv0.axis0.controller.input_vel = {value:g}"  # noqa: E731
    state = lambda name: f"odrv0.axis0.requested_state = AxisState.{name}"  # noqa: E731
    save = "odrv0.save_configuration()"
    result, volts, errors = "odrv0.axis0.procedure_result", "odrv0.vbus_voltage", "dump_errors(odrv0)"
    node = next(s["name"] for s in settings if s["name"].endswith("can.node_id"))
    beats = ",".join(f"{heartbeat(driver)}:7FF" for driver in (0, 1))
    calibrations = ("MOTOR_CALIBRATION", "ENCODER_HALL_POLARITY_CALIBRATION", "ENCODER_HALL_PHASE_CALIBRATION", "ENCODER_OFFSET_CALIBRATION")
    return {
        "install": [
            "python3 -m pip install --upgrade odrive",
            'sudo bash -c "curl https://cdn.odriverobotics.com/files/odrive-udev-rules.rules > /etc/udev/rules.d/91-odrive.rules && udevadm control --reload-rules && udevadm trigger"',
            "sudo apt install can-utils",
        ],
        "firmware": [f"odrivetool new-dfu --version {data['limits']['firmware']}"],
        "backup": ["odrivetool backup-config left_wheel.json", "odrivetool restore-config left_wheel.json"],
        "settings": [
            "# The motor: ODrive's values for the BotWheel",
            *(f"odrv0.{text}" for text in data["motor"]),
            "# The limits of the first test",
            *(line(s) for s in settings if not s["name"].startswith(BRAKE)),
            "# The brake resistor: only when it is connected to R- and R+",
            *(line(s) for s in settings if s["name"].startswith(BRAKE)),
            "# Save. The driver restarts",
            save,
        ],
        "readback": [_readback(s) for s in settings],
        "calibration": [text for name in calibrations for text in (state(name), f"{result}  # when it stands: must be 0")] + [errors, save],
        "turn": [
            speed(0),
            state("CLOSED_LOOP_CONTROL") + "  # the motor is on, and the wheel stands",
            volts,
            speed(limits["first_turns_s"]),
            volts,
            errors,
            speed(limits["second_turns_s"]),
            volts,
            speed(0) + f"; print(max({volts} for _ in range(2000)))  # the highest volts while it slows down",
            errors,
        ],
        "two_turns": [
            state("IDLE"),
            "start = odrv0.axis0.pos_estimate",
            f"odrv0.axis0.trap_traj.config.vel_limit = {limits['first_turns_s']:g}",
            "odrv0.axis0.trap_traj.config.accel_limit = 0.3",
            "odrv0.axis0.trap_traj.config.decel_limit = 0.3",
            "odrv0.axis0.controller.config.control_mode = ControlMode.POSITION_CONTROL",
            "odrv0.axis0.controller.config.input_mode = InputMode.PASSTHROUGH",
            "odrv0.axis0.controller.input_pos = start",
            state("CLOSED_LOOP_CONTROL") + "  # the motor is on, and the wheel stands",
            "odrv0.axis0.controller.config.input_mode = InputMode.TRAP_TRAJ",
            "odrv0.axis0.controller.input_pos = start + 2  # it turns now, for about 11 s",
            "odrv0.axis0.pos_estimate - start  # when it stands: about 2",
            errors,
            state("IDLE"),
            "odrv0.axis0.controller.config.control_mode = ControlMode.VELOCITY_CONTROL",
            "odrv0.axis0.controller.config.input_mode = InputMode.VEL_RAMP",
            speed(0),
        ],
        "stop": [speed(0), "odrv0.axis0.vel_estimate  # about 0: the wheel stands", state("IDLE")],
        "second": [f"odrv0.{node} = 1"],
        "can": ["modinfo gs_usb", f"sudo ip link set can0 up type can bitrate {limits['bitrate']:g}", f"candump can0,{beats}", "sudo ip link set can0 down"],
    }


def build(data, wiring):
    first = {s["name"]: " ".join(filter(None, (s["first"], s.get("unit")))) for s in _settings(wiring)}
    gui = [{"page": row["page"], "field": row["field"], "value": row.get("value") or first[row["setting"]]} for row in data["gui"]]
    code = {name: "\n".join(lines) for name, lines in _code(data, wiring).items()}
    page = assembly.paged(data["pages"], [s["id"] for s in data["steps"]], NAME)
    return {"schema": data["schema"], "revision": data["revision"], "gui": gui, "code": code, "sources": data["sources"], "meter": data["meter"], "steps": [{"page": page[s["id"]]} | s | _drawn(s) for s in data["steps"]]}


BEFORE = {"cuts-all", "resistor_wires"}  # the pictures that come before the one of the step itself


def _drawn(step):
    """The pictures of a step, where it is not only the one with its own name."""
    more = motor_pictures.MORE.get(step["id"], [])
    first, later = [one for one in more if one in BEFORE], [one for one in more if one not in BEFORE]  # cut, then make the ends; the resistor alone first
    return {"frames": [*first, step["id"], *later]} if more else {}


def drawings(robot, data, wiring):
    """Name without .svg to text: the pictures of the steps, and the things with thing- in front."""
    made = motor_pictures.pictures(names(robot, wiring, data["limits"]) | {"terminals": wiring["driver_terminals"]})
    return made | {f"thing-{id}": svg for id, svg in motor_pictures.icons().items()}
