"""The build and wiring tutorials in the form of docs/dev/TUTORIALS.md: the steps of build.yaml, and the tutorial of wiring.yaml.

    build(robot, plan, places, known)     the steps of "Build Onirik V0" for the page, and their pictures by name

A step is checked against hardware/assembly/tutorial.schema.json and counted: do, warn and done together never have more than 30 words.
The pictures come from the part list (hardware/cad/registry.py) and the places of build.yaml; none is drawn by hand, and none types a size."""
import json
import re

from jsonschema import Draft202012Validator

from hardware.cad import registry

from . import ROOT, assembly, derived, fastener_pictures, motor_pictures, motor_test, tutorial_pictures
from .robot import SourceError, read, read_yaml
from .words import NAME as SPANISH, number

SCHEMA = "hardware/assembly/tutorial.schema.json"
MOST_WORDS = motor_test.MOST_WORDS
DESIGN = {"design": {"name": "the design of Onirik V0, in hardware/", "url": "https://github.com/onirik-labs/onirik-robots/tree/main/hardware"}}
KEYS = ("at", "title", "who", "power", "need", "do", "done", "warn", "danger", "open", "measure", "details")
TBD = "Not decided yet"
WHY = {"listing": "from the shop page", "estimate": "an estimate", "datasheet": "from the datasheet", "design": "our choice"}  # the statuses of robot.yaml
mm = registry._mm


def words(step):
    return motor_test.words(step)


def sources(test):
    """The sources that a detail can name: those of the motor test, and the design itself."""
    return test["sources"] | DESIGN


def problems(name, steps, known, pairs, where):
    """What is wrong with steps (id to step, as the file has it). known: the sources; pairs: the right and wrong pictures; where: view to the ids it can light."""
    schema = json.loads(read(ROOT, SCHEMA))
    validator = Draft202012Validator({**schema["$defs"]["step"], "$defs": schema["$defs"]})
    found = []
    for id, step in steps.items():
        errors = [f"steps/{id}/{'/'.join(map(str, e.absolute_path))}: {e.message}" for e in validator.iter_errors({k: step[k] for k in (*KEYS, "frames") if k in step})]
        found += errors
        if not errors and words(step) > MOST_WORDS:
            found.append(f"steps/{id}: {words(step)} words, more than {MOST_WORDS}: move some to details")
        if "danger" in step and not (step.get("warn") and "Two people" in step["who"]):
            found.append(f"steps/{id}: a danger needs a warning and two people")
        if ("danger" in step) != (id in pairs):
            found.append(f"steps/{id}: a step has a right and a wrong picture in tutorial_pictures.PAIRS exactly when it has danger")
        found += [f"steps/{id}: there is no picture of {n['thing']}, see motor_pictures.THINGS" for n in step.get("need", []) if n["thing"] not in motor_pictures.THINGS]
        found += [f"steps/{id}: there is no source {s}" for d in step.get("details", []) for s in d["from"] if s not in known and s != motor_test.OURS]
        for frame in step.get("frames", []):
            found += [f"steps/{id}/frames: the {frame['view']} view has no {lit}" for lit in [*frame.get("lit", []), *frame.get("bench", [])] if lit not in where.get(frame["view"], ())]
    found += [f"steps: there is no step {id} for its right and wrong pictures" for id in sorted(pairs.keys() - steps.keys())]
    ats = [step.get("at") for step in steps.values()]
    found += [f"steps: {at} is there twice" for at in sorted({a for a in ats if ats.count(a) > 1})]
    if found:
        raise SourceError("\n".join(f"{name}: {line}" for line in found))


def _open(robot, entries):
    """What is not measured or decided: what robot.yaml has, with where it comes from, or "Not decided yet". Never a guess of ours."""
    out = []
    for entry in entries:
        if "pointer" not in entry:
            out.append({"name": entry["name"], "value": entry.get("value", TBD)})
            continue
        value, block = robot.get(entry["pointer"]), robot.get(entry["pointer"].rsplit("/", 1)[0])
        status = block.get("status") if isinstance(block, dict) else None
        shown = TBD if value == "TBD" else f"Not measured. The design takes {number(mm(value))} mm" + (f", {WHY[status]}" if status in WHY else "")
        out.append({"name": entry["name"], "value": shown})
    return out


def _step(robot, step):
    """The step as the page reads it: the fasteners go in the parts box, a difference in the US goes in the details."""
    out = {key: step[key] for key in KEYS if key in step}
    out["need"] = step["need"] + [{"thing": "bolt", "count": f["count"], "name": f["size"]} for f in step.get("fasteners", [])]
    out["details"] = step["details"] + [{"text": f"In the US: {text}", "from": ["design"]} for text in step.get("us", [])]
    if "open" in step:
        out["open"] = _open(robot, step["open"])
    return out


def caster_facts(robot, plan):
    """Where the swivel axis of a caster is, from the rear edge and from the side, in mm; and what its swing needs on top of its own size."""
    length, width = (mm(robot.num(f"/frame/{k}_m")) for k in ("length", "width"))
    rear = length / 2 + mm(robot.num("/casters/pivot/x_m"))
    side = width / 2 - abs(mm(robot.num("/casters/pivot/y_m")))
    return {"pivot_from_rear": number(rear), "pivot_from_side": number(side), "pivot_from_rear_mm": rear, "pivot_from_side_mm": side,
            "margin": str(plan.value("caster_swing_margin")), "swing": number(mm(robot.num("/casters/fork/trail_m")) + mm(robot.num("/casters/wheel/diameter_m")) / 2)}


def build(robot, plan, places, known):
    """plan: assembly.load(robot); places: the places of build.json. Returns the data of the page and the pictures, by name without .svg."""
    every = assembly.parts(robot)
    solid = {id: p for id, p in every.items() if p.solid}
    steps, spots = plan["steps"], {p["id"]: p for p in places}
    problems(assembly.NAME, steps, known, tutorial_pictures.PAIRS, {"robot": solid.keys(), "floor": spots.keys()})
    boxes = {id: derived.bounds(p) for id, p in solid.items()}  # in mm, as the parts give them
    shapes = {id: p.primitive.axis for id, p in solid.items() if hasattr(p.primitive, "axis") and not any(p.rpy)}
    notch = robot.data.get("frame", {}).get("floor_plate", {}).get("corner_notch_m")  # absent until the notches are in robot.yaml
    notches = {"floor_plate": mm(float(notch))} if notch else {}  # the floor plate is cut around the corner posts
    view = tutorial_pictures.View({id: box for id, box in boxes.items() if every[id].module is None})  # a module does not move the robot in the picture
    over = tutorial_pictures.turned(boxes)  # the robot turned over, for the steps under it
    view_over = tutorial_pictures.View({id: box for id, box in over.items() if every[id].module is None})
    was_turned = False
    frame = {k: mm(robot.num(f"/frame/{k}_m")) for k in ("length", "width")}
    caster = caster_facts(robot, plan)
    pictures, out, built, placed, page = {}, [], [], [], assembly.paged(plan["pages"], [*steps])
    for id, step in steps.items():
        names, bench = [], []
        for n, shown in enumerate(step["frames"], 1):
            name, lit = f"{id}-{n}", shown.get("lit", [])
            if shown["view"] == "robot" and shown.get("bench"):  # a sub-assembly on the bench, larger, in a box of its own
                title = f"Step {step['at']}: on the bench, from the front left: {_names(every, shown['bench'])} in grey; in colour: {_names(every, lit)}"
                near = {id: boxes[id] for id in [*shown["bench"], *lit]}
                pictures[name] = tutorial_pictures.robot_view(tutorial_pictures.View(near), near, shapes, shown["bench"], lit, title)
                bench.append(name)
            elif shown["view"] == "robot" and step.get("inventory"):  # what its page builds, as on the cover of a flat-pack manual
                title = f"Step {step['at']}: the robot at the end of this page, from the front left"
                ids = [*steps]
                end = max(i for i, s in enumerate(ids) if page[s] == page[id])
                made = {p for s in ids[:end + 1] for p in [*steps[s].get("parts", []), *(p for f in steps[s]["frames"] for p in f.get("lit", []))]}
                finished = [p for p in solid if every[p].module is None and p in made]
                pictures[name] = tutorial_pictures.robot_view(view, boxes, shapes, finished, [], title, notches)
            elif shown["view"] == "robot" and not shown.get("alone"):
                upside = bool(shown.get("turned"))
                turn = ("over" if upside else "back") if upside != was_turned else None
                was_turned = upside
                where = "turned over, its underside up, seen from the front left" if upside else "from the front left"
                title = (f"Step {step['at']}: the robot {where}" + ({"over": ". An arrow: turn it over", "back": ". An arrow: turn it back"}.get(turn, ""))
                         + ". What is built so far is grey" + (f"; in colour: {_names(every, lit)}" if lit else ""))  # fmt: skip
                pictures[name] = tutorial_pictures.robot_view(view_over if upside else view, over if upside else boxes, shapes,
                                                              [p for p in built if p not in lit], lit, title, notches, turn)  # fmt: skip
                built += [p for p in lit if p not in built]
            elif shown["view"] == "robot":
                title = f"Step {step['at']}: the robot from the front left. What is built so far is grey" + (f"; in colour: {_names(every, lit)}" if lit else "")
                if shown.get("alone"):  # only cut: one row for each size, with how many to cut
                    title = f"Step {step['at']}: the parts to cut, one row for each size, with the count: {_names(every, lit)}"
                    pictures[name] = tutorial_pictures.cut_groups({p: boxes[p] for p in lit}, {p: every[p].name for p in lit},
                                                                     {p for p in lit if every[p].builder == "base:square_tube"}, title)
                else:
                    pictures[name] = tutorial_pictures.robot_view(view, boxes, shapes, [p for p in built if p not in lit], lit, title, notches)
                built += [] if shown.get("alone") else [p for p in lit if p not in built]
            elif shown["view"] == "floor":
                title = f"Step {step['at']}: the floor plate from above, the front at the top. In colour: {', '.join(spots[p]['name'] for p in lit)}"
                pictures[name] = tutorial_pictures.floor(frame, spots, placed, lit, title)
                placed += [p for p in lit if p not in placed]
            else:
                pictures[name] = tutorial_pictures.caster(caster)
            names.append(name)
        # a part that is only cut is not on the robot yet, nor one that a step only measures, with a picture of its own (the caster of step 7)
        if not any(shown.get("alone") for shown in step["frames"]) and any(shown["view"] in ("robot", "floor") for shown in step["frames"]):
            built += [p for p in step.get("parts", []) if p in solid and p not in built]
        record = {"id": id, "page": page[id]} | _step(robot, step) | {"frames": names} | ({"bench": bench} if bench else {})
        for thing in record["need"]:  # a bolt with a length gets its picture at 1:1, as in the parts list of a flat-pack manual
            if thing["thing"] == "bolt" and (fastener := fastener_pictures.parse(thing["name"])):
                pictures[fastener.name] = fastener_pictures.gauge(fastener)
                thing["gauge"] = fastener.name
        out.append(record)
    for record in out:
        if steps[record["id"]].get("inventory"):
            record["need"] = inventory([r for r in out if r["page"] == record["page"] and not steps[r["id"]].get("inventory")])
    for id, draw in tutorial_pictures.PAIRS.items():
        pictures |= {f"{id}-{side}": svg for side, svg in draw().items()}
    return {"revision": robot.get("/revision"), "sources": known, "steps": out}, pictures


TOOLS = {"saw", "tape_measure", "clamp", "drill", "welder", "level", "spray", "meter", "soldering_iron", "laptop"}  # a thing that stays in the workshop
GROUPS = ("Parts", "Bolts, at their real size", "Tools")


def _tool(thing):
    name = thing["name"].lower()
    return thing["thing"] in TOOLS or (thing["thing"] == "printer" and "printer" in name) or (thing["thing"] == "screwdriver" and name.startswith("screwdriver"))


def inventory(records):
    """The parts box of the inventory step: what the other steps need, in the order they need it, each once. The same part twice adds its
    counts; a tool is listed once and has no count; "Nothing yet" is left out. Each thing gets its group, in the order of GROUPS."""
    found = {group: {} for group in GROUPS}
    for record in records:
        for thing in record["need"]:
            if thing["name"].startswith("Nothing yet") or thing.get("again"):
                continue
            group = GROUPS[2] if _tool(thing) else GROUPS[1] if thing["thing"] == "bolt" else GROUPS[0]
            key = (thing["thing"], thing["name"])
            if group == GROUPS[2]:
                found[group].setdefault(key, {"thing": thing["thing"], "name": thing["name"]})
                continue
            if key not in found[group]:
                found[group][key] = dict(thing)
            elif "count" in thing:
                found[group][key]["count"] = found[group][key].get("count", 0) + thing["count"]
    return [thing | {"group": group} for group in GROUPS for thing in found[group].values()]


def _names(every, ids):
    return ", ".join(dict.fromkeys(every[id].name for id in ids))


EDGES = {"front": 1.0, "rear": 0.0}  # a place off the floor plate: the middle of that edge, as a share of the length from the rear


def card(cable, size):
    """What the page shows of a cable beside its pictures: the wire, and its two ends. A size of null is not decided; a colour of null
    is left out, as the cable table of the wiring notes does (any colour, or the cable as supplied)."""
    shown = size or TBD
    wire = ", ".join([shown] + ([cable["colour"]] if cable["colour"] and cable["colour"] != shown else []))
    return {"id": cable["id"], "colour": cable["colour"] or "", "size": shown, "wire": wire, "length": _length(cable["length_m"]), "connector": cable["connector"]}


def _length(value):
    if value is None:
        return "length: measure on the robot"
    return value if value.endswith(("m", "more")) else f"{value} m"


def wiring(robot, data, places, known):
    """data: wiring.load(robot); places: those of build.json. Returns the data of the page "Wire Onirik V0" and its pictures, by name."""
    from . import wiring as wiring_yaml

    cables = {c["id"]: c for c in data["cables"]}
    frame = {k: mm(robot.num(f"/frame/{k}_m")) for k in ("length", "width")}
    spots = {p["id"]: p for p in places} | {
        edge: {"id": edge, "name": f"the {edge} edge", "from_rear_mm": frame["length"] * share, "from_right_mm": frame["width"] / 2, "size_mm": [0, 0, 0]} for edge, share in EDGES.items()}
    steps, cards, found = {}, {}, []
    for raw in data["tutorial"]:
        cable = cables.get(raw.get("cable"))
        if "cable" in raw and cable is None:
            found.append(f"tutorial/{raw['id']}: there is no cable {raw['cable']}")
            continue
        names = data["names"]
        if cable:
            cards[raw["id"]] = card(cable, wiring_yaml._cable(cable)["size"])
            names = names | {key: cards[raw["id"]][key] for key in ("colour", "size", "length", "connector")}
        step = assembly.filled({k: v for k, v in raw.items() if k != "id"}, names, wiring_yaml.NAME)
        groups = step.pop("frames", None) or [step.get("legs", [])]  # the legs of each frame; one frame without frames
        step["legs"] = [leg for group in groups for leg in group]
        if cable:  # the words of the cable table come first, so the step never writes them twice
            step["details"] = [{"text": cable["do"], "from": ["design"]}, *step.get("details", [])]
        found += [f"tutorial/{raw['id']}: no place {p} in build.yaml, and not {' or '.join(EDGES)}" for leg in step.get("legs", []) for p in leg if p not in spots]
        found += [f"tutorial/{raw['id']}: no place {e['at']}" for e in step.get("ends", []) if e["at"] not in spots]
        if not raw["at"].startswith("W"):  # W0 to W17: "step 15" is a build step, never a cable (owner, 2026-12-17)
            found.append(f"tutorial/{raw['id']}: the number {raw['at']} has no W in front")
        step["frames"] = [{"view": "floor"} for _ in groups]
        step["groups"] = groups
        steps[raw["id"]] = step
    found += [f"tutorial: no step connects cable {id}" for id in sorted(cables.keys() - {s.get("cable") for s in steps.values()})]
    if found:
        raise SourceError("\n".join(f"{wiring_yaml.NAME}: {line}" for line in found))
    pairs = tutorial_pictures.wiring_pairs(data["driver_terminals"])
    problems(wiring_yaml.NAME, steps, known, pairs, {"floor": spots.keys()})
    pictures, out, before = {}, [], []
    for id, step in steps.items():
        legs = [tuple(leg) for leg in step.get("legs", [])]
        ends = [e["at"] for e in step.get("ends", [])]
        what = f"cable {step['cable']} in colour, from {cables[step['cable']]['from']} to {cables[step['cable']]['to']}" if "cable" in step else "nothing connected yet"
        context = [p for p in spots if p not in EDGES and p not in ends]  # every place in grey, so that one sees where the cable runs
        shown, done = [], list(before)
        for n, group in enumerate(step["groups"], 1):  # each frame its own legs in colour; the frames before it faint, as the cables before
            head = f"Step {step['at']}, frame {n}: {step['do'][n - 1].rstrip('.')}. The" if len(step["groups"]) > 1 else f"Step {step['at']}: the"
            pictures[f"{id}-{n}"] = tutorial_pictures.floor(frame, spots, context, ends, f"{head} floor plate from above, the front at the top: {what}. The cables before are faint", done, [tuple(leg) for leg in group])
            shown.append(f"{id}-{n}")
            done += [tuple(leg) for leg in group if tuple(leg) not in done]
        record = {"id": id} | {key: step[key] for key in KEYS if key in step} | {"frames": shown}
        if "open" in step:
            record["open"] = _open(robot, step["open"])
        if id in cards:
            sides = []
            for side, end in zip(("From", "To"), step["ends"]):
                name = f"{id}-{side.lower()}"
                pictures[name] = tutorial_pictures.end(cards[id], side, end["terminal"], end["fit"])
                sides.append({"side": side, "place": spots[end["at"]]["name"], "terminal": end["terminal"], "fit": end["fit"], "picture": name})
            record |= {"cable": cards[id], "ends": sides}
        out.append(record)
        before += [leg for leg in legs if leg not in before]
    for id, draw in pairs.items():
        pictures |= {f"{id}-{side}": svg for side, svg in draw().items()}
    return {"revision": data["revision"], "sources": known, "steps": out}, pictures


def _spanish_value(value):
    """A number as Spanish writes it: 4920 and 25,5. Other words stay as they are."""
    return re.sub(r"(?<=\d)\.(?=\d)", ",", re.sub(r"(?<=\d),(?=\d{3}\b)", "", value))


def _pattern(raw):
    """The text of the source as a pattern that finds the value of each name in braces in the English text."""
    seen = set()

    def group(match):
        name = match[1]
        if name in seen:
            return f"(?P={name})"
        seen.add(name)
        return f"(?P<{name}>.+?)"
    return re.sub(r"\\\{(\w+)\\\}", group, re.escape(raw))


def in_spanish(pages, root=ROOT):
    """Adds es to every step: its face in Spanish (title, lines, warning, "Done when", right and wrong), from the tutorials of es.yaml.
    pages: (source file, key of its steps) to the data of the page. The key of a translation is the text of the source with its braces;
    the values come from the English text, so both languages show the same numbers. Stops when a text has no translation, or a translation no text."""
    table = read_yaml(root, SPANISH).get("tutorials") or {}
    used, found = set(), []

    def say(raw, shown):
        used.add(raw)
        if raw not in table:
            found.append(f"no translation of {raw!r}")
            return shown
        values = re.fullmatch(_pattern(raw), shown, re.S)
        if values is None:
            found.append(f"the English text {shown!r} is not made from {raw!r}")
            return shown
        return table[raw].format(**{name: _spanish_value(value) for name, value in values.groupdict().items()})

    for (file, key), page in pages.items():
        raws = read_yaml(root, file)[key]
        raws = {s["id"]: s for s in raws} if isinstance(raws, list) else raws
        for step in page["steps"]:
            raw = raws[step["id"]]
            es = {"title": say(raw["title"], step["title"]), "do": [say(r, s) for r, s in zip(raw.get("do", []), step["do"])], "done": say(raw["done"], step["done"])}
            if "warn" in step:
                es["warn"] = [say(r, s) for r, s in zip(raw["warn"], step["warn"])]
            if "careful" in step:
                es["careful"] = say(raw["careful"], step["careful"])
            if "notes" in step:
                es["notes"] = [say(*texts) for texts in zip(raw["notes"], step["notes"])]
            if "danger" in step:
                es["danger"] = {side: say(raw["danger"][side], step["danger"][side]) for side in ("right", "wrong")}
            step["es"] = es
    found += [f"nothing says {text!r} any more" for text in sorted(table.keys() - used)]
    if found:
        raise SourceError("\n".join(f"{SPANISH}: {line}" for line in found))
