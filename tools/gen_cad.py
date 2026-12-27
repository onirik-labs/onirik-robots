"""make gen-cad: write hardware/generated from robot.yaml and hardware/cad.

    <config>.step          every part of one configuration, where it sits on the robot
    parts/<id>.step .stl   one part, with the centre of its underside on the origin
    robot.glb              every part that can be selected, for the robot page (axes: see oniri_gen/glb.py)
    manifest.json          what the files were made from, see oniri_gen/cad.py

A file that would show the same model stays as it is, so a small change does not rewrite every binary in git.
"""
import argparse
import functools
import hashlib
import itertools
import math
import re
import sys
import tempfile
from pathlib import Path

import numpy as np
from build123d import Location, export_step, export_stl

from oniri_gen import cad, config, glb
from oniri_gen import robot as robot_yaml

NUMBER = re.compile(r"-?\d+\.\d*(?:E[+-]?\d+)?")
NOISE = 1e-6  # how far the numbers in a file may be apart because another machine wrote it: millimetres in STEP, metres in glTF
OCCURRENCE = re.compile(r"(NEXT_ASSEMBLY_USAGE_OCCURRENCE\()'\d+'([^;]*;)")


def generate(robot, out=cad.OUT):
    """Bring out up to date. Returns the names of the files that were written or removed."""
    out, old = Path(out), cad.load_manifest(out) or {}
    files = old.get("files", {})
    intact = {name for name, entry in files.items() if (out / name).is_file() and cad.sha256(out / name) == entry["sha256"]}
    model = cad.build(robot)
    prints = {id: cad.fingerprint(model.parts[id], shape) for id, shape in model.shapes.items()}
    before = old.get("parts", {}) if old.get("writers") == cad.writers() else {}
    moved = {id for id, new in prints.items() if id not in before or not cad.same(before[id], new)}
    reshaped = {id for id in moved if id not in before or not cad.same_faces(before[id]["faces"], prints[id]["faces"])}

    write, entries, changed = _writers(robot, model), {}, []
    with tempfile.TemporaryDirectory() as scratch:
        # A fingerprint is a summary. The STEP file of a part has every surface and curve, so it decides if the shape is the same
        for id, part in model.parts.items():
            if name := part.cad_files.get("step"):
                fresh = Path(scratch) / Path(name).name
                write[name](fresh)
                if name not in intact or not _same_step(fresh, out / name):
                    reshaped.add(id)
        moved |= reshaped
        for name, chosen in cad.contents(robot, model).items():
            tree, known = cad.tree(model, name, chosen), files[name] if name in intact else None
            # A part file is in the part's own frame, so it stays the same when the part moves
            if not known or tree.items() - known.items() or (reshaped if name.startswith("parts/") else moved) & set(chosen):
                fresh = Path(scratch) / Path(name).name
                write[name](fresh)
                if not known or not _same_model(fresh, out / name):
                    (out / name).parent.mkdir(parents=True, exist_ok=True)
                    (out / name).write_bytes(fresh.read_bytes())
                    changed.append(name)
            entries[name] = {"sha256": cad.sha256(out / name)} | tree
    for name in files.keys() - entries.keys():
        (out / name).unlink(missing_ok=True)
        changed.append(name)
    # A part that did not change keeps its old numbers, so small differences between machines cannot add up
    kept = {id: new if id in moved else before[id] for id, new in prints.items()}
    cad.save_manifest(out, cad.new_manifest(robot, model, entries, kept))
    return changed


def _writers(robot, model):
    """File name to the function that writes it."""
    write = {cad.GLB: lambda file: glb.write(file, *cad.tessellate(cad.assembly(model, model.parts)))}
    for cfg in config.valid(robot):
        write[cad.step_file(cfg)] = lambda file, cfg=cfg: _step(cad.assembly(model, cad.ids(robot, cfg)), file)
    for part in model.parts.values():
        for kind, name in part.cad_files.items():
            write[name] = lambda file, part=part, save={"step": _step, "stl": _stl}[kind]: save(_standing(model, part), file)
    return write


def _standing(model, part):
    """The part with the centre of its underside on the origin."""
    shape = Location((0, 0, part.primitive.bounds[2] / 2)) * model.shapes[part.id]
    shape.label = part.id
    return shape


def _step(shape, file):
    export_step(shape, file, timestamp=cad.TIMESTAMP)
    number = itertools.count(1)  # the CAD kernel goes on counting from the files it wrote before this one
    # It also wraps the line after the old number, so the line is joined again
    file.write_text(OCCURRENCE.sub(lambda m: f"{m[1]}'{next(number)}'" + re.sub(r"\s*\n\s*", "", m[2]), file.read_text()))


def _stl(shape, file):
    if not export_stl(shape, file, tolerance=cad.DEFLECTION, angular_tolerance=cad.ANGLE):
        raise RuntimeError(f"could not write {file.name}")


def _same_step(a, b):
    """Do two files of one part describe the same surfaces and curves? Only their numbers may differ, by NOISE."""
    a, b = (re.sub(r"\s+", "", file.read_text()) for file in (a, b))
    return NUMBER.sub("", a) == NUMBER.sub("", b) and all(
        math.isclose(float(x), float(y), rel_tol=0, abs_tol=NOISE) for x, y in zip(NUMBER.findall(a), NUMBER.findall(b), strict=True)
    )


def _same_model(a, b):
    """Do two files show the same model? Another processor writes other noise in the numbers, and cuts a flat face into other triangles
    with the same corners."""
    if a.suffix == ".step":
        return _content(a) == _content(b)
    if a.suffix == ".stl":
        return _same_corners(_corners(a), _corners(b))
    a, b = glb.read(a), glb.read(b)
    return a.keys() == b.keys() and all(a[k][1:] == b[k][1:] and _same_corners(a[k].points, b[k].points) for k in a)


def _corners(stl):
    triangles = np.frombuffer(stl.read_bytes()[84:], [("normal", "<f4", 3), ("corners", "<f4", (3, 3)), ("attributes", "<u2")])
    return triangles["corners"].reshape(-1, 3) / 1000


def _same_corners(a, b):
    """Has every corner of each a corner of the other, within NOISE? In metres."""
    a, b = np.unique(a, axis=0), np.unique(b, axis=0)
    near = np.array([(abs(b - corner) <= NOISE).all(1) for corner in a])
    return bool(near.any(1).all() and near.any(0).all())


def _content(file):
    """Of a STEP file: a hash that ignores the order of its entities, which changes from run to run when the
    parts have colours, and rounds the numbers."""
    text = OCCURRENCE.sub(r"\1''\2", file.read_text())
    head, data = text.split("DATA;", 1)
    entities = {m[1]: NUMBER.sub(_rounded, re.sub(r"\s+", "", m[2])) for m in re.finditer(r"#(\d+)\s*=\s*(.*?);\s*\n", data, re.S)}

    @functools.cache
    def expand(number):
        return hashlib.sha256(re.sub(r"#(\d+)", lambda m: expand(m[1]), entities[number]).encode()).hexdigest()

    return head, sorted(map(expand, entities))


def _rounded(number):
    return f"{round(float(number[0]), 6) + 0.0:.6f}"  # + 0.0: no minus zero


def main():
    parser = argparse.ArgumentParser(description="Write the CAD files.")
    parser.add_argument("--out", type=Path, default=cad.OUT)
    out = parser.parse_args().out
    try:
        changed = generate(robot_yaml.load(), out)
    except robot_yaml.SourceError as error:
        print(error, file=sys.stderr)
        return 1
    print("\n".join(f"changed {name}" for name in changed) or "CAD files are up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())
