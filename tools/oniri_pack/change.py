"""Read a change file and apply it to a copy of the sources. simulation/changes/ has examples; the page "Try a change" explains the format.

    title: Move the battery to the middle
    reason: More weight on the casters when it brakes
    robot:                      # pointers into hardware/robot.yaml
      set:    { /components/battery/mount/xyz_m/0: 0.05 }
      add:    { /components/horn: { ... } }
      remove: [/components/wiring/note]
    bom:                        # rows of hardware/bom.csv, by id
      set:    { psu: { unit_price_eur: 70 } }
      add:    [{ id: horn, part: A horn, qty: 1 }]
      remove: [caps]
"""
import csv
import io
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from oniri_gen import ROOT, bom
from oniri_gen import robot as robot_yaml
from oniri_gen.robot import TBD, SourceError

from .edit import Text

SOURCES = ("robot.yaml", "robot.schema.json", "bom.csv", "datasheets.csv")
KEYS = {"title", "reason", "robot", "bom"}
ACTIONS = {"set", "add", "remove"}


@dataclass(frozen=True)
class Change:
    name: str  # of its folder in packs/
    title: str
    reason: str
    robot: dict = field(default_factory=dict)
    bom: dict = field(default_factory=dict)


def load(file):
    file = Path(file)
    try:
        raw = yaml.safe_load(file.read_text())
    except (OSError, yaml.YAMLError) as error:
        raise SourceError(f"{file}: {error}") from error
    if not isinstance(raw, dict) or raw.keys() - KEYS:
        raise SourceError(f"{file}: a change has title, reason, robot and bom, and nothing else")
    if not all(isinstance(raw.get(key), str) and raw[key].strip() for key in ("title", "reason")):
        raise SourceError(f"{file}: it needs a title and a reason")
    for part in ("robot", "bom"):
        actions = raw.setdefault(part, {}) or {}
        if not isinstance(actions, dict) or actions.keys() - ACTIONS:
            raise SourceError(f"{file}: {part} has set, add and remove, and nothing else")
        raw[part] = {action: value for action, value in actions.items() if value}
        lists = {"remove"} | ({"add"} if part == "bom" else set())
        for action, value in raw[part].items():
            if not isinstance(value, list if action in lists else dict):
                raise SourceError(f"{file}: {part}/{action} is a {'list' if action in lists else 'mapping'}")
    if not raw["robot"] and not raw["bom"]:
        raise SourceError(f"{file}: it changes nothing")
    name = re.sub(r"[^a-z0-9]+", "-", file.stem.lower()).strip("-")
    if not name or name == "today":
        raise SourceError(f"{file}: give the file another name; it names the folder of the pack")
    return Change(name, raw["title"].strip(), raw["reason"].strip(), raw["robot"], raw["bom"])


def apply(change, source, target):
    """Write the sources under source to target, with the change in them. target can be the same folder. Nothing is written if something is wrong."""
    texts = {name: robot_yaml.read(source, f"hardware/{name}") for name in SOURCES}
    if change:
        texts["robot.yaml"] = _robot(texts["robot.yaml"], change.robot)
        texts["bom.csv"] = _bom(texts["bom.csv"], change.bom)
        gone = set(change.bom.get("remove", ())) - {row["id"] for row in change.bom.get("add", ())}
        texts["datasheets.csv"] = "".join(line for line in texts["datasheets.csv"].splitlines(True) if line.split(",")[0] not in gone)
    folder = Path(target) / "hardware"
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in texts.items():
        if not (folder / name).is_file() or (folder / name).read_text() != text:
            (folder / name).write_text(text)


def _robot(text, actions):
    edited, data = Text(text), yaml.safe_load(text)
    for pointer in actions.get("remove", ()):
        edited.remove(pointer)
        above, key = _walk(data, pointer)
        del above[int(key) if isinstance(above, list) else key]
    for pointer, value in actions.get("set", {}).items():
        edited.set(pointer, value)
        above, key = _walk(data, pointer)
        above[int(key) if isinstance(above, list) else key] = value
    for pointer, value in actions.get("add", {}).items():
        edited.add(pointer, value)
        above, key = _walk(data, pointer)
        above.append(value) if isinstance(above, list) else above.__setitem__(key, value)
    if yaml.safe_load(edited.text) != data:
        raise SourceError("the change could not be written into robot.yaml: the text does not give the values that it should")
    return edited.text


def _walk(data, pointer):
    *path, key = pointer.split("/")[1:]
    for step in path:
        data = data[int(step) if isinstance(data, list) else step]
    return data, key


def _bom(text, actions):
    lines = text.splitlines(True)
    at = {next(csv.reader([line]))[0]: i for i, line in enumerate(lines)}
    known = lambda id, verb: at.get(id) or _fail(f"bom.csv has no row {id!r} to {verb}")  # noqa: E731
    for id, values in actions.get("set", {}).items():
        i = known(id, "set")
        row = dict(zip(bom.COLUMNS, next(csv.reader([lines[i]]))))
        lines[i] = _line(row | values)
    for id in actions.get("remove", ()):
        lines[known(id, "remove")] = ""
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    for row in actions.get("add", ()):
        if not isinstance(row, dict) or not row.get("id"):
            _fail("a new row of bom.csv needs an id")
        if at.get(row["id"]) and lines[at[row["id"]]]:
            _fail(f"bom.csv has a row {row['id']!r} already: use set")
        lines.append(_line(dict.fromkeys(bom.COLUMNS, TBD) | {"qty": 1, "module": "base", "notes": ""} | row))
    return "".join(lines)


def _line(row):
    if unknown := row.keys() - set(bom.COLUMNS):
        _fail(f"bom.csv has no column {sorted(unknown)[0]!r}")
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerow([row[key] for key in bom.COLUMNS])
    return out.getvalue()


def _fail(why):
    raise SourceError(why)


def differences(before, after):
    """What is different between two folders with sources: (where, today, changed). None stands for something that is not there."""
    out = []
    old, new = (dict(_leaves(yaml.safe_load(robot_yaml.read(root, "hardware/robot.yaml")))) for root in (before, after))
    out += [(pointer, old.get(pointer), new.get(pointer)) for pointer in old | new if old.get(pointer) != new.get(pointer)]
    old, new = ({row["id"]: row for row in csv.DictReader(io.StringIO(robot_yaml.read(root, "hardware/bom.csv")))} for root in (before, after))
    for id in old | new:
        was, now = old.get(id, {}), new.get(id, {})
        out += [(f"bom.csv: {id}, {key}", was.get(key), now.get(key)) for key in bom.COLUMNS[1:] if was.get(key) != now.get(key)]
    return out


def _leaves(value, pointer=""):
    """Pointer and value of everything that is not a block. A list of plain values is one value."""
    if isinstance(value, dict):
        for key, child in value.items():
            yield from _leaves(child, f"{pointer}/{key}")
    elif isinstance(value, list) and any(isinstance(child, (dict, list)) for child in value):
        for i, child in enumerate(value):
            yield from _leaves(child, f"{pointer}/{i}")
    else:
        yield pointer, value


def accept(change, root=ROOT):
    """Write the change into the sources of this repository."""
    apply(change, root, root)
