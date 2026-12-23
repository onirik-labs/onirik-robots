"""Read hardware/assembly/connections.yaml: every wire of the test on the table and of the robot, with both of its ends.

    load(wiring, steps, names, root)   the file, checked, with every {name} filled in and the wire of each cable from wiring.yaml
    pictures(made)                     connection to SVG: both parts, the terminal, the wire, and what is on each end of it
    build(made, steps)                 what the pages read, see docs/src/data/connections.json: the connections, and one row for each wire end

problems() is what keeps the wiring complete: no cable, no step and no terminal of a part can stay without a picture and a row, unless the file says why."""
import json
import re

from jsonschema import Draft202012Validator

from . import ROOT, assembly
from . import wiring as wiring_yaml
from .motor_pictures import THINGS, Picture
from .robot import SourceError, read, read_yaml

NAME = "hardware/assembly/connections.yaml"
SCHEMA = "hardware/assembly/connections.schema.json"
SETS = ("table", "robot")
UNKNOWN = "Not known"
ANY = "any colour"
LOOKS = {"red": "plus", "black": "minus"}  # only of the cables below: a black wire of a motor is not minus
POLES = ("P1", "P2", "C2")
CORES = {"Live, L": "core-brown", "Neutral, N": "core-blue", "Earth, PE": "core-earth"}
GROUPS = {"earth": "brake", "mains": "mains", "power": "brake", "stop": "signal", "motor": "phase", "data": "data"}


def wires_of(step, rows):
    """The wires of one step of the table."""
    return [one for one in rows if step["id"] in one.get("steps", [])]


def load(wiring, steps, names, root=ROOT):
    """wiring: what wiring.load() returns. steps: the steps of motor-test.yaml. names: what the texts can name, from motor_test.names()."""
    data = read_yaml(root, NAME)
    term = {f"term_{t['at'].rsplit(' ', 1)[-1]}": "on" if t["resistor"] else "off" for t in wiring["termination"]}  # adapter, left, right
    for set_ in SETS:
        data[set_] = [one for raw in data.get(set_, []) for one in _copies(raw)]
    data = assembly.filled(data, names | term, NAME)
    found = [f"{'/'.join(map(str, e.absolute_path)) or 'the file'}: {e.message}" for e in Draft202012Validator(json.loads(read(root, SCHEMA))).iter_errors(data)]
    _stop(found)
    data["parts"] = {id: part | {"terminals": _terminals(part["terminals"], wiring["driver_terminals"])} for id, part in data["parts"].items()}
    _stop(problems(data, wiring, steps))
    cables, regions = {c["id"]: c for c in wiring["cables"]}, {r["what"]: r for r in wiring["regions"]}
    for set_ in SETS:
        for one in data[set_]:
            one["wire"] = _wire(one, cables.get(one.get("cable")), regions)
    return data


def _stop(found):
    if found:
        raise SourceError("\n".join(f"{NAME}: {line}" for line in found))


def _copies(raw):
    """A connection for each entry of each, with its values in the place of their names."""
    def put(value, names):
        if isinstance(value, str):
            for key, text in names.items():
                value = value.replace(f"{{{key}}}", text)
            return value
        if isinstance(value, list):
            return [put(v, names) for v in value]
        return {k: put(v, names) for k, v in value.items()} if isinstance(value, dict) else value

    each = raw.get("each")
    rest = {key: value for key, value in raw.items() if key != "each"}
    return [put(rest, names) for names in each] if each else [rest]


def _terminals(entries, driver):
    """Name of a terminal to the places that it has on the part: (1, 2, 3) for three screws beside each other."""
    out, place = {}, 1
    for entry in driver if entries == "driver" else entries:
        name, _, count = entry.partition("*")
        out[name] = tuple(range(place, place + int(count or 1)))
        place += int(count or 1)
    return out


def _ends(one):
    return one["from"], one["to"]


def _at(end):
    return end["at"] if isinstance(end["at"], list) else [end["at"]]


def problems(data, wiring, steps):
    """Everything that is missing or that does not exist."""
    found, parts = [], data["parts"]
    cables, ids = {c["id"] for c in wiring["cables"]}, [s["id"] for s in steps]
    cores = {r["what"] for r in wiring["regions"]}
    if odd := data["ends"].keys() ^ GLYPHS.keys():
        found.append(f"ends: {min(odd)} does not have both a name here and a drawing in connections.py")
    found += [f"parts/{id}: there is no picture of {p['thing']}, see motor_pictures.THINGS" for id, p in parts.items() if p["thing"] not in THINGS]
    for set_ in SETS:
        rows, used = data[set_], {}
        names = [one["id"] for one in rows]
        found += [f"{set_}: {id} is there twice" for id in sorted({n for n in names if names.count(n) > 1})]
        for one in rows:
            where = f"{set_}/{one['id']}"
            if "cable" in one and one["cable"] not in cables:
                found.append(f"{where}: there is no cable {one['cable']}")
            if "core" in one and one["core"] not in cores:
                found.append(f"{where}: regions of wiring.yaml has no {one['core']}")
            if "cable" not in one and not ("colour" in one and "size" in one):
                found.append(f"{where}: without a cable it needs a colour and a size")
            found += [f"{where}: there is no step {s}" for s in one.get("steps", []) if s not in ids]
            for end in _ends(one):
                part = parts.get(end["part"])
                if part is None:
                    found.append(f"{where}: there is no part {end['part']}")
                    continue
                found += [f"{where}: {end['part']} has no terminal {t}" for t in _at(end) if t not in part["terminals"]]
                used.setdefault((end["part"], end.get("unit")), set()).update(_at(end))
        free = {}
        for entry in data["free"].get(set_, []):
            key = entry["part"], entry.get("unit")
            free.setdefault(key, set()).update(entry["terminals"])
            if key not in used:
                found.append(f"free/{set_}: nothing is connected to {' '.join(filter(None, key))}")
        for key, on in used.items():
            if key[0] not in parts:
                continue
            name = " ".join(filter(None, key))
            found += [f"{set_}: terminal {t} of {name} has no connection, and free does not say why" for t in parts[key[0]]["terminals"] if t not in on | free.get(key, set())]
            found += [f"free/{set_}: {t} of {name} has a connection" for t in sorted(on & free.get(key, set()))]
    found += [f"table/{one['id']}: it needs a step" for one in data["table"] if not one.get("steps")]
    count = lambda set_, has: sum(has(one) for one in data[set_])  # noqa: E731
    for id in sorted(cables | data["wires"].keys()):
        there, said = count("robot", lambda one: one.get("cable") == id), data["wires"].get(id)
        if id in cables and not there:
            found.append(f"robot: cable {id} has no connection, so it has no picture and no row in the checklist")
        elif there != said:
            found.append(f"robot: cable {id} has {there} connections, and wires says {said}")
    named = [s for plan in data["checklists"].values() for s in (plan["first"], plan["last"])] + [s for part in data["checks"].values() for s in part]
    found += [f"checklists: there is no step {s}" for s in named if s not in ids]
    for step in steps:  # a step says itself how many wires it connects, so a new step cannot forget one
        if step["connects"] != len(wires := wires_of(step, data["table"])):
            found.append(f"table: step {step['id']} has {len(wires)} connections, and motor-test.yaml says connects: {step['connects']}")
    return found


def _wire(one, cable, regions):
    """Colour, size, and the class of its line."""
    colour, size, group, look = one.get("colour"), one.get("size"), None, None
    if cable:
        group = cable["group"]
        mm2 = cable["mm2"]
        if size is None:
            size = f"{mm2:g} mm², or {wiring_yaml.awg(mm2)} AWG" if isinstance(mm2, (int, float)) else mm2 or UNKNOWN
        if cable["id"] in POLES:
            look = LOOKS[cable["colour"]]
        colour = colour or (cable["colour"] if cable["colour"] != "As supplied" else "as supplied") or (ANY if isinstance(mm2, (int, float)) else "as supplied")
        if group == "earth" and "(" in colour:
            colour = colour.split(" (")[0]
    if "core" in one:
        colour, look = one.get("colour") or regions[one["core"]]["eu"].lower(), CORES[one["core"]]  # without the US colours: black is minus on these pages
    if look is None:
        look = GROUPS[group] if group else LOOKS.get(colour, "data")
    return {"colour": colour, "size": size[0].lower() + size[1:] if size.startswith("As ") else size, "look": look}


def _colour(one):
    """The colour, and where to cut: the length is on the wire itself."""
    return one["wire"]["colour"] + (f", {one['length_cm']} cm" if "length_cm" in one else "")


def label(parts, end):
    """The part and which one it is: Driver 0, Resistor left."""
    return " ".join(filter(None, (parts[end["part"]]["name"], end.get("unit"))))


def places(parts, end):
    """The screws of a terminal that has more than one, as numbers from the left."""
    part = parts[end["part"]]["terminals"]
    at = part[_at(end)[0]]
    return f", any of screws {at[0]} to {at[-1]}" if len(at) > 1 else ""


def _warning(one):
    if "check" in one:
        return f"{UNKNOWN}, check: {one['check']}"
    return f"Open: {one['later']}" if "later" in one else None


# The picture: part, terminal, wire, terminal, part. 360 units wide, like the pictures of motor_pictures.py

WIDE, PART, TOP = 360, 100, 26


def _ring(p, x, y, way):
    p.circle(x + way * 8, y, 7, "open")
    p.rect(min(x + way * 15, x + way * 27), y - 4, 12, 8, 1)


def _ferrule(p, x, y, way):
    p.rect(min(x, x + way * 16), y - 2.5, 16, 5, 1)
    p.rect(min(x + way * 16, x + way * 26), y - 5, 10, 10, 2)


def _plug(p, x, y, way):
    p.rect(min(x + way * 2, x + way * 20), y - 7, 18, 14, 3)


def _solder(p, x, y, way):
    p.rect(min(x, x + way * 26), y - 6, 26, 12, 5)
    p.line((x + way * 6, y), (x + way * 20, y), look="thin")


def _clip(p, x, y, way):
    p.path(f"M{x} {y - 5}l{way * 16} 2v6l{-way * 16} 2l{way * 8} -5z")
    p.rect(min(x + way * 16, x + way * 26), y - 4, 10, 8, 2)


def _splice(p, x, y, way):
    p.rect(min(x + way * 4, x + way * 28), y - 5, 24, 10, 4)
    p.line((x + way * 16, y - 5), (x + way * 16, y + 5), look="thin")


def _open(p, x, y, way):
    p.rect(min(x + way * 14, x + way * 32), y - 6, 18, 12, 3, "tape")


def _unknown(p, x, y, way):
    p.rect(min(x, x + way * 26), y - 19, 26, 38, 8, "dim")
    p.text(x + way * 13, y + 5, "?", "b hot")


GLYPHS = {
    "ring": _ring, "ferrule": _ferrule, "plug": _plug, "solder": _solder, "clip": _clip, "splice": _splice,
    "jumper": lambda p, x, y, way: p.rect(min(x, x + way * 16), y - 4, 16, 8, 1), "open": _open, "supplied": lambda p, x, y, way: p.rect(min(x, x + way * 8), y - 5, 8, 10, 1), "unknown": _unknown,
}  # fmt: skip
START = {"open": 14, "unknown": 26}  # where the wire begins, from the part


def picture(parts, ends, one):
    warning = _warning(one)
    lines = [line for line in (one.get("note"), warning) if line]
    wires = max(len(_at(end)) for end in _ends(one))
    said = [f"{label(parts, end)}, {' '.join(_at(end))}{places(parts, end)}: {end.get('fit', ends[end['with']])}" for end in _ends(one)]
    wire = one["wire"]
    title = f"Connection {one['id']}. From {said[0]}. To {said[1]}. Wire: {_colour(one)}, {wire['size']}" + "".join(f". {line}" for line in lines)
    p = Picture(title, WIDE, 134 + 18 * len(lines))
    y, edges = TOP + 32, (4 + 18 + 64 + 4, WIDE - 4 - 18 - 64 - 4)
    rows = [y + 13 * (i - (wires - 1) / 2) for i in range(wires)]
    for at in rows:
        x1, x2 = (x + way * START.get(end["with"], 10) for x, way, end in zip(edges, (1, -1), _ends(one)))
        p.wire(wire["look"], (x1, at), (x2, at))
    for side, (x, way, end) in enumerate(zip(edges, (1, -1), _ends(one))):
        left = 4 if side == 0 else WIDE - 4 - PART
        part = parts[end["part"]]
        with p.group("old"):
            p.out.append(f'<g transform="translate({left + 18} {TOP})">')
            THINGS[part["thing"]](p)
            p.out.append("</g>")
        with p.group("new"):
            for at in rows if end["with"] != "unknown" else [y]:  # one question mark is enough for three wires
                GLYPHS[end["with"]](p, x, at, way)
        _strip(p, left, part["terminals"], _at(end))
        p.text(left + PART / 2, 18, label(parts, end), "b s")
        p.text(left + PART / 2, 122, ", ".join(_at(end)) + places(parts, end).replace("any of screws ", "").replace(" to ", "-"), "b s")
        p.text(x, TOP + 66 - (6 if wires == 1 else 0), ends[end["with"]], "s m" if end["with"] not in ("unknown", "open") else "s hot", "start" if side == 0 else "end")
    p.text(WIDE / 2, 18, one["id"], "s m")
    p.text(WIDE / 2, TOP + (10 if wires == 1 else 8), _colour(one), "b s" if wire["colour"] != UNKNOWN else "b s hot")
    p.text(WIDE / 2, 110, wire["size"], "s" if wire["size"] != UNKNOWN else "s hot")
    for i, line in enumerate(lines):
        p.text(WIDE / 2, 144 + 18 * i, line, "b s hot" if line is warning else "s")
    return p.svg()


def _strip(p, left, terminals, lit):
    """The terminals of the part in their order, with the ones of this connection in colour."""
    count = sum(len(at) for at in terminals.values())
    if count < 2:
        return
    step = min(16, PART / count)
    x = left + (PART - step * count) / 2
    for name, at in terminals.items():
        with p.group("new" if name in lit else "quiet"):
            for place in at:
                p.rect(x + step * (place - 1) + 1, 96, step - 2, 11, 1)


def cuts(data, all_=False):
    """The wires of one step, or with all_ every wire for one driver, to cut and to fit with ends, under each other: the length, and what goes on each end. With the sum of the yellow rings."""
    steps = data["cuts"]["one_driver"] if all_ else [data["cuts"]["step"]]
    wires = [one for one in data["table"] if set(steps) & set(one["steps"]) and "length_cm" in one]
    wires.sort(key=lambda one: one["wire"]["colour"] != "red")  # red first, and the order of the table in each colour
    colours, said = [one["wire"]["colour"] for one in wires], []
    rings = [end["fit"] for one in wires for end in _ends(one) if end["with"] == "ring"]  # a ring to cut always says its size
    holes = [found[1] for fit in rings if (found := re.search(r"\byellow ring, (?:probably )?(M\d)", fit))]
    total = " and ".join(f"{holes.count(hole)} yellow rings {hole}" for hole in sorted(set(holes)))
    below = 96 * len(wires) + 22
    sums = {colour: sum(one["length_cm"] for one in wires if one["wire"]["colour"] == colour) for colour in dict.fromkeys(colours)}
    ferrules = sum(end["with"] == "ferrule" for one in wires for end in _ends(one))
    lines = [f"{ferrules} ferrules", f"In all {' and '.join(f'{size} cm {colour}' for colour, size in sums.items())}, for one driver"] if all_ else data["cuts"]["say"]
    p = Picture("", WIDE, below + 18 + 16 * len(lines))
    for i, one in enumerate(wires):
        y, colour = 96 * i, one["wire"]["colour"]
        name = f"{colour} {colours[: i + 1].count(colour)}" if colours.count(colour) > 1 else colour
        p.text(WIDE / 2, y + 20, f"{name}: {one['length_cm']} cm".capitalize(), "b")
        p.wire(one["wire"]["look"], (60, y + 38), (WIDE - 60, y + 38))
        for x, way_, end in ((10, 1, one["from"]), (WIDE - 10, -1, one["to"])):
            with p.group("new"):
                if end["with"] == "ring":
                    p.circle(x + way_ * 22, y + 38, 12, "open")
                    p.rect(min(x + way_ * 34, x + way_ * 60), y + 30, 26, 16, 3, "tape")
                else:
                    _ferrule(p, x + way_ * 30, y + 38, way_)
            fit, _, first = end.get("fit", data["ends"][end["with"]]).partition(": ")
            place = ", ".join([label(data["parts"], end), *(_at(end) if len(data["parts"][end["part"]]["terminals"]) > 1 and end["with"] in ("ring", "ferrule") else [])])
            anchor = "start" if way_ == 1 else "end"
            for down, text, look in ((64, fit[0].upper() + fit[1:], "b s"), (78, first, "s"), (92, place, "s m")):
                if text:
                    p.text(x, y + down, text, look, anchor)
            said.append(f"{name} {one['length_cm']} cm, at {place}: {fit}{f', {first}' if first else ''}")
    p.text(WIDE / 2, below, f"{total}, {data['cuts']['all']}", "b s")
    for i, text in enumerate(lines):
        p.text(WIDE / 2, below + 18 + 16 * i, text, "s")
    p.title = f"The wires to make, and what goes on each end. {'. '.join(said)}. In all {total}" + (f". {'. '.join(lines[-2:])}" if all_ else "")
    return p.svg()


def pictures(data):
    return {f"{set_}-{one['id']}": picture(data["parts"], data["ends"], one) for set_ in SETS for one in data[set_]} | {"cuts-step": cuts(data), "cuts-all": cuts(data, True)}


def checklists(data, steps):
    """The lists to print: the steps in their order, each with its checks, the wires that go in and the fields to write into."""
    ids, checks, out = [s["id"] for s in steps], data["checks"], {}
    for name, plan in data["checklists"].items():
        span = steps[ids.index(plan["first"]):ids.index(plan["last"]) + 1]  # fmt: skip
        inside, out[name] = [s["id"] for s in span], []
        for step in span:
            id = step["id"]
            out[name].append({
                "id": id, "at": step["at"], "title": step["title"],
                "before": checks["before"].get(id, []),
                "warn": step.get("warn", []),
                "wires": [one["id"] for one in wires_of(step, data["table"]) if next(s for s in one["steps"] if s in inside) == id],  # once, where it goes in
                "fields": step.get("measure", []),
                "after": checks["checks"].get(id, [" ".join(filter(None, (checks["after"].get(id), step["done"])))]),
            })  # fmt: skip
    return out


def build(data, steps):
    """The connections of each set, with one row for each wire end, and the checklists of the table."""
    parts, ends, out = data["parts"], data["ends"], {}
    for set_ in SETS:
        out[set_] = []
        for one in data[set_]:
            rows = [{"id": f"{one['id']}-{side}{n if len(_at(end)) > 1 else ''}", "side": word, "part": label(parts, end), "terminal": terminal + places(parts, end), "fit": end.get("fit", ends[end["with"]])}
                    for side, word, end in (("a", "From", one["from"]), ("b", "To", one["to"])) for n, terminal in enumerate(_at(end), 1)]
            record = {"id": one["id"], "picture": f"{set_}-{one['id']}", "colour": one["wire"]["colour"], "size": one["wire"]["size"], "rows": rows}
            if "length_cm" in one:
                record["length"] = f"{one['length_cm']} cm"
            record |= {key: one[key] for key in ("cable", "steps", "who", "note") if key in one}
            if warning := _warning(one):
                record["open"] = warning
            out[set_].append(record)
        out[f"{set_}_free"] = [{"part": label(parts, entry), "terminals": entry["terminals"], "why": entry["why"]} for entry in data["free"].get(set_, [])]
    return out | {"checklists": checklists(data, steps)}


def count(data, set_, on, steps):
    """How many wire ends of this kind the connections of these steps have, for a text that names the number."""
    return sum(len(_at(end)) for one in data[set_] if set(one.get("steps", [])) & set(steps) for end in _ends(one) if end["with"] == on)

