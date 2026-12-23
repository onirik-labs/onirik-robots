"""Read hardware/assembly/wiring.yaml, and draw its cables.

    load(robot, root)      the file, with every {name} filled in
    sheets(robot, data, say)   the two diagrams, in the language of say
    build(robot, data)         the same facts for the pages, see docs/src/data/wiring.json

The diagrams are drawn by hand, box by box: a few lines that a person can follow need more thought than a program has. sheets() checks that every
cable of the file is on one of the two, and no other."""
import math

from hardware.cad import registry

from . import ROOT, assembly, config, derived, drawings, words
from .robot import SourceError, read_yaml
from .sheet import BORDER, LINE, PAD, TEXT, Sheet
from .words import ENGLISH, number

SCHEMA = 1
NAME = "hardware/assembly/wiring.yaml"
SMALL = 3.0  # mm: the names of the terminals
LEFT = BORDER + PAD
TERMINALS = {"R-", "R+", "A", "B", "C", "DC-", "DC+"}


def load(robot, root=ROOT):
    data = read_yaml(root, NAME)
    limits, found = data["limits"], []
    if data.get("schema") != SCHEMA:
        found.append(f"schema is not {SCHEMA}")
    if data["revision"] != robot.get("/revision"):
        found.append(f"it is for revision {data['revision']}, and robot.yaml is {robot.get('/revision')}: go through every line, then change it")
    if limits["torque_nm"] != robot.num("/drive/torque_limit_nm"):
        found.append(f"limits/torque_nm is {limits['torque_nm']}, and robot.yaml has {robot.num('/drive/torque_limit_nm'):g}")
    if not limits["trip_v"] < limits["supply_trip_v"]:
        found.append("limits: the motor drivers must trip before the supply does")
    ids = [cable["id"] for cable in data["cables"]]
    found += [f"cables: {id} is there twice" for id in sorted({id for id in ids if ids.count(id) > 1})]
    found += [f"cables/{c['id']}: there is no group {c['group']}" for c in data["cables"] if c["group"] not in data["groups"]]
    if sorted(data["driver_terminals"]) != sorted(TERMINALS):
        found.append(f"driver_terminals: it needs {', '.join(sorted(TERMINALS))}, each one time")
    if found:
        raise SourceError("\n".join(f"{NAME}: {line}" for line in found))
    parts = registry.parts(robot, config.default(robot))
    names = {key: f"{value:g}" for key, value in limits.items()} | {
        "turn_rate": f"{limits['ramp_m_s2'] / (math.pi * robot.num('/drive/wheel/diameter_m')):.2f}",
        "lidar_height": number(assembly.sizes(robot, assembly.boxes(robot, assembly.parts(robot)))["lidar_height"]),
        "axle_mm": number(robot.num("/drive/axle_x_m") * 1000),
        "battery_v": f"{robot.num('/power/battery_output_v_ac'):g}",
        "battery_w": f"{robot.num('/power/battery_output_w'):g}",
        "mass": f"{derived.mass_kg(parts):.1f}",
        "terminals": ", ".join(data["driver_terminals"]),
        "power_wire": _cable(next(c for c in data["cables"] if c["id"] == "P1"))["size"],
    }
    # The tutorial names the wire of each of its cables too, so tools/oniri_gen/tutorial.py fills it in, cable by cable
    tutorial = data.pop("tutorial", [])
    return assembly.filled(data, names, NAME) | {"tutorial": tutorial, "names": names}


def awg(mm2):
    """The thinnest wire with an even AWG number, the ones that shops have, that is not thinner than mm2."""
    return next(n for n in range(30, -1, -2) if math.pi / 4 * (0.127 * 92 ** ((36 - n) / 39)) ** 2 >= mm2)


def _cable(cable):
    mm2 = cable["mm2"]
    if isinstance(mm2, (int, float)):
        cores = f"{cable['cores']} x " if "cores" in cable else ""
        size = f"{cores}{mm2:g} mm², or {cores}{awg(mm2)} AWG"
    else:
        size = mm2
    return {key: cable[key] for key in ("id", "group", "from", "to", "connector", "colour", "length_m", "do")} | {"size": size, "who": cable.get("who")}


def build(robot, data, spanish=None):
    """What the pages read, as a dictionary."""
    spanish = spanish or words.load()["es"]
    diagrams = [{"id": id, "title": sheet.title, "title_es": spanish(sheet.title), "shows": sheet.parts, "files": drawings.files(id)} for id, sheet, _ in _diagrams(data, ENGLISH)]
    return {"schema": SCHEMA, "revision": data["revision"], "drawings": diagrams, "cables": [_cable(c) for c in data["cables"]]} | {
        key: data[key] for key in ("safety", "questions", "regions", "groups", "termination", "stop_chain", "driver_terminals", "later", "settings", "first_power")
    }


def sheets(robot, data, say=ENGLISH):
    """Id to sheet."""
    made, on = {}, []
    facts = [(say("Robot"), f"{robot.get('/name')} {robot.get('/version').upper()}"), (say("Revision"), data["revision"]), (say("Status"), say("draft"))]
    for id, sheet, cables in _diagrams(data, say):
        sheet.notes([say("Thick lines carry power, thin lines a signal, dashed lines data. The names are the ones of the cable table. A dot joins wires.")])
        made[id] = sheet.finish(facts, say("As built"))
        on += cables
    if wrong := set(on) ^ {cable["id"] for cable in data["cables"]}:
        raise SourceError(f"{NAME}: {min(wrong)} is not both in cables and on a diagram of tools/oniri_gen/wiring.py")
    return made


def _diagrams(data, say):
    return [("wiring-power", *_power(data["driver_terminals"], say)), ("wiring-signals", *_signals(say))]


class _Draw:
    def __init__(self, title, say):
        self.sheet, self.cables = Sheet(title, say), []

    def box(self, x, y, w, h, text, ports=(), aside=0, part=None):
        """ports: (name, x, y) on the edge of the box. The name stands inside, next to its terminal. aside: moves the title away from them.
        part: what it is on the robot, or on the floor plate."""
        with self.sheet.part(part):
            self.sheet.path([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], "thick", closed=True, shade=True)
        lines = text.split("\n")
        for row, line in enumerate(lines):
            self.sheet.text(x + w / 2 + aside, y + h / 2 + TEXT * 0.36 + (row - (len(lines) - 1) / 2) * LINE, line, "middle", bold=True)
        for name, px, py in ports:
            self.sheet.circle(px, py, 0.8, "thick")
            if not name:
                continue
            if px in (x, x + w):
                self.sheet.text(px + (2 if px == x else -2), py + SMALL * 0.36, name, "start" if px == x else "end", size=SMALL)
            else:
                self.sheet.text(px, py + (4 if py == y else -1.8), name, "middle", size=SMALL)

    def wire(self, id, points, style="thick", label=None):
        """label: where the name of the cable goes."""
        self.sheet.path(points, style)
        if label:
            self.sheet.text(*label, id, "middle", bold=True)
            self.cables.append(id)

    def dot(self, x, y):
        self.sheet.circle(x, y, 0.8, "arrow")

    def stud(self, id, x, y, reach=6, style="thin", label=None):
        """A short wire down to the - stud."""
        self.wire(id, [(x, y), (x, y + reach)], style, label)
        self.sheet.path([(x - 2.5, y + reach), (x + 2.5, y + reach)], "thick")
        self.sheet.text(x, y + reach + 4, self.sheet.say("Stud -"), "middle", size=SMALL)


def _power(terminals, say):
    draw = _Draw(say("Wiring: mains and motor power"), say)
    sheet = draw.sheet
    sheet.caption(say("Mains, 230 V (EU) or 120 V (US). A qualified electrician wires the 24 V supply"))
    draw.box(LEFT, 21, 34, 50, say("Battery"), [(say("Outlet 1"), 45, 28), (say("Outlet 2"), 45, 50)], aside=-8, part="battery")
    draw.box(64, 21, 42, 14, say("AC adapter of\nthe computer"), part="computer_adapter")
    draw.box(157, 21, 42, 14, say("Computer"), part="computer")
    draw.wire("AC1", [(45, 28), (64, 28)], label=(54.5, 27))
    draw.wire("AC1", [(106, 28), (157, 28)])
    draw.box(64, 41, 42, 30, say("Double\nadapter"), [("A", 106, 48), ("B", 106, 64)], part="double_adapter")
    draw.wire("AC2", [(45, 50), (64, 50)], label=(54.5, 49))
    draw.box(116, 41, 34, 14, say("AC adapter of\nthe switch"), part="switch_adapter")
    draw.box(165, 41, 34, 14, say("Network\nswitch"), part="network_switch")
    draw.wire("AC2", [(106, 48), (116, 48)])
    draw.wire("AC2", [(150, 48), (165, 48)])
    draw.box(157, 60, 42, 14, say("24 V supply"), [("L N PE", 157, 64)], aside=7, part="power_supply")
    draw.wire("AC3", [(106, 64), (157, 64)], label=(131, 63))

    sheet.y = 84
    sheet.caption(say("24 V to the motor drivers"))
    draw.box(LEFT, 93, 30, 52, say("24 V\nsupply"), [("+V", 41, 102), ("-V", 41, 120), ("FG", 41, 138)], aside=-4, part="power_supply")
    draw.box(50, 95, 20, 14, say("Fuse\n30 A"), part="fuse")
    draw.box(116, 97, 18, 10, say("Stud +"), part="stud_plus")
    draw.box(116, 115, 18, 10, say("Stud -"), part="stud_minus")
    draw.wire("P1", [(41, 102), (50, 102)], label=(45.5, 101))
    draw.wire("P1", [(70, 102), (116, 102)])
    draw.wire("P2", [(41, 120), (116, 120)], label=(80, 119))
    for y, side, text in ((93, "left", say("Motor\ndriver,\nleft")), (123, "right", say("Motor\ndriver,\nright"))):
        draw.box(162, y, 37, 22, text, [("DC+", 162, y + 5), ("DC-", 162, y + 17)], aside=4, part=f"motor_driver_{side}")
    # Each driver its own 30 A fuse after the + stud (owner, 2026-12-17); the fuse beside the supply stays, for the wires to the studs
    for y, side in ((98, "left"), (128, "right")):
        draw.box(140, y - 6, 15, 12, say("Fuse\n30 A"), part=f"fuse_{side}")
        draw.wire("P3", [(155, y), (162, y)])
    draw.wire("P3", [(134, 102), (136, 102), (136, 98), (140, 98)])
    draw.wire("P3", [(136, 102), (136, 128), (140, 128)], label=(131.5, 112.5))
    draw.wire("P2", [(134, 120), (138, 120), (138, 110), (162, 110)])
    draw.wire("P2", [(138, 120), (138, 140), (162, 140)])
    draw.dot(136, 102)
    draw.dot(138, 120)
    draw.box(64, 131, 46, 14, say("Earth stud\non the frame"), part="earth_stud")
    draw.wire("PE1", [(41, 138), (64, 138)], label=(58, 137))
    draw.wire("PE2", [(48, 120), (48, 128), (72, 128), (72, 131)], label=(58, 127))
    draw.dot(48, 120)

    sheet.text(LEFT, 153, say("No relay: the AC button of the battery cuts the 24 V supply, and with it both motor drivers."), bold=True)

    sheet.y = 161
    sheet.caption(say("Each motor driver: one left, one right. The capacitors are above the terminals"))
    at = {name: 66 + 12 * i for i, name in enumerate(terminals)}  # x of each terminal, in the order of the board
    draw.box(54, 170, 96, 24, say("Motor\ndriver"), [("CAN", 54, 177), (say("Feedback"), 150, 177)] + [(name, x, 194) for name, x in at.items()])
    for x in (70, 77, 120, 127):  # the capacitors, to see which way up the board is
        sheet.circle(x, 175, 2.6, "thin")
    draw.box(LEFT, 199, 40, 14, say("Brake resistor\nof this driver"))
    draw.wire("P4", [(at["R-"], 194), (at["R-"], 203), (51, 203)], label=(57, 202))
    draw.wire("P4", [(at["R+"], 194), (at["R+"], 209), (51, 209)])
    draw.box(166, 170, 33, 47, say("Drive wheel,\nsame side"), [(say("Sensors"), 166, 177)] + [("", 166, y) for y in (199, 206, 213)])
    for name, y in (("C", 199), ("B", 206), ("A", 213)):
        draw.wire("M1", [(at[name], 194), (at[name], y), (166, y)], label=(155, y - 1) if name == "C" else None)
    draw.wire("M2", [(150, 177), (166, 177)], "dashed", label=(158, 176))
    for name, id in (("DC-", "P2"), ("DC+", "P3")):
        draw.wire(id, [(at[name], 194), (at[name], 199)])
        sheet.text(at[name] + 1.5, 203, id, "middle", bold=True)
    draw.wire("C1", [(48, 177), (54, 177)], "dashed")
    sheet.text(47, 178, say("C1, see the other sheet"), "end", size=SMALL)
    sheet.y = 221
    return sheet, draw.cables


def _signals(say):
    """The data cables. There is no stop circuit: the AC button of the battery is the stop (owner, 2026-12-21)."""
    draw = _Draw(say("Wiring: data"), say)
    sheet = draw.sheet
    sheet.caption(say("Data"))
    top = sheet.y - 121  # the boxes below count from the caption
    at = lambda *points: [(x, top + y) for x, y in points]  # noqa: E731
    box = lambda x, y, w, h, text, ports=(), **more: draw.box(x, top + y, w, h, text, [(n, px, top + py) for n, px, py in ports], **more)  # noqa: E731
    box(LEFT, 130, 34, 80, say("Computer"), [("USB", 45, 140), ("USB", 45, 174), ("Ethernet", 45, 200)], aside=-5, part="computer")
    box(62, 130, 36, 20, say("USB-CAN\nadapter"), [("", 98, 140), ("GND", 92, 150)], part="usb_can")
    box(116, 130, 34, 20, say("Motor driver,\nleft"), [("", 116, 140), ("", 150, 140)], part="motor_driver_left")
    box(165, 130, 34, 20, say("Motor driver,\nright"), [("", 165, 140)], part="motor_driver_right")
    draw.wire("C1", at((45, 140), (62, 140)), "dashed", label=(53.5, top + 139))
    draw.wire("C1", at((98, 140), (116, 140)), "dashed", label=(107, top + 139))
    draw.wire("C1", at((150, 140), (165, 140)), "dashed", label=(157.5, top + 139))
    draw.stud("C2", 92, top + 150, 5, label=(98, top + 155))
    for x, text in ((74, say("120 ohm on")), (133, say("120 ohm off")), (182, say("120 ohm on"))):
        sheet.text(x, top + 154.5, text, "middle", size=SMALL)
    box(62, 167, 36, 14, say("Lidar USB\nboard"))
    box(116, 167, 34, 14, say("Lidar"), part="lidar_base")
    draw.wire("L1", at((45, 174), (62, 174)), "dashed", label=(53.5, top + 173))
    draw.wire("L1", at((98, 174), (116, 174)), "dashed")
    box(62, 193, 36, 14, say("Network\nswitch"), part="network_switch")
    box(116, 193, 34, 14, say("Camera"), part="camera")
    draw.wire("E2", at((45, 200), (62, 200)), "dashed", label=(53.5, top + 199))
    draw.wire("E1", at((98, 200), (116, 200)), "dashed", label=(107, top + 199))
    sheet.y = top + 216
    return sheet, draw.cables
