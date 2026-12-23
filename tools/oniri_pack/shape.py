"""What the 3D view of a pack needs: the model, and the facts of every part. The CAD kernel takes long to start, so both are kept."""
import hashlib
import json
import os
import tempfile
from pathlib import Path

from oniri_gen import ROOT

SOURCES = ("hardware/cad", "tools/oniri_gen")


def key(robot):
    """The robot and the code that draws it. Prices are not in it: they do not change the model."""
    total = hashlib.sha256(json.dumps(robot.data.data, sort_keys=True).encode())
    for file in [Path(__file__), *sorted(f for folder in SOURCES for f in (ROOT / folder).rglob("*.py"))]:
        total.update(file.relative_to(ROOT).as_posix().encode() + b"\0" + hashlib.sha256(file.read_bytes()).digest())
    return total.hexdigest()[:24]


def cached(robot, cache):
    """{"parts", "dimensions", "systems", "glb"}, or None if it has not been made yet."""
    folder = Path(cache) / f"shape-{key(robot)}"
    try:
        return json.loads((folder / "parts.json").read_text()) | {"glb": (folder / "robot.glb").read_bytes()}
    except (OSError, ValueError):
        return None


def make(robot, cache):
    from oniri_gen import cad, docs_data, glb

    folder = Path(cache) / f"shape-{key(robot)}"
    folder.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="making-", dir=cache))
    model = cad.build(robot.data)
    glb.write(work / "robot.glb", *cad.tessellate(cad.assembly(model, {p.id: p for p in robot.parts if p.solid})))
    data = docs_data.build(robot.data, list(robot.rows))
    own = {p.id for p in robot.parts}  # the data of the site has the parts of every module that can be added
    facts = {"parts": [p for p in data["parts.json"]["parts"] if p["id"] in own]} | {key: data["robot.json"][key] for key in ("dimensions", "systems")}
    (work / "parts.json").write_text(json.dumps(facts))
    if folder.exists():  # another run was faster
        return
    os.replace(work, folder)
