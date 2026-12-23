"""make check-cad: are the files in hardware/generated up to date, untouched and right?

The files are read back and measured against the part list, so a wrong unit, axis, id or hole is found wherever it came from.
STEP files are compared face by face. A mesh has no faces, so there it is the bounding box and the volume."""
import argparse
import gzip
import math
import sys
from pathlib import Path

import numpy as np
from build123d import Color, GeomType, Location, import_step

from oniri_gen import cad, config, glb, outputs
from oniri_gen import robot as robot_yaml

from hardware.cad.registry import Cylinder, primitive  # oniri_gen puts it on the import path


ROUNDING = 1e-4  # mm: the meshes have 32-bit numbers
DRAWINGS = "drawings/"  # text, made by tools/gen_drawings.py and compared by tools/check.py


def problems(robot, out=cad.OUT):
    """What is wrong, one line each. Empty when all is well."""
    out, manifest = Path(out), cad.load_manifest(out)
    if manifest is None:
        return [f"{cad.MANIFEST}: missing or damaged: run make gen-cad"]
    found = []
    if manifest["inputs"] != cad.inputs(robot):
        found.append(f"{cad.MANIFEST}: the sources changed after these files were made: run make gen-cad")
    present = {f.relative_to(out).as_posix() for f in outputs.files(out)} - {cad.MANIFEST}
    present = {name for name in present if not name.startswith(DRAWINGS)}
    for name, entry in manifest["files"].items():
        if name not in present:
            found.append(f"{name}: missing")
        elif cad.sha256(out / name) != entry["sha256"]:
            found.append(f"{name}: not the file that make gen-cad wrote")
    found += [f"{name}: not in {cad.MANIFEST}" for name in sorted(present - manifest["files"].keys())]

    model = cad.build(robot)
    hashes = {name: {"sha256": entry["sha256"]} for name, entry in manifest["files"].items()}
    entries = {name: hashes.get(name, {}) | cad.tree(model, name, ids) for name, ids in cad.contents(robot, model).items()}
    found += _solids(model, manifest)
    # Apart from its hashes and its measurements, which are checked one by one, the manifest follows from the sources
    if not found and (out / cad.MANIFEST).read_bytes() != cad.dump(cad.new_manifest(robot, model, entries, manifest["parts"])).encode():
        found.append(f"{cad.MANIFEST}: not the one that make gen-cad wrote")
    if not found:  # reading a file that is stale or damaged would only repeat the line above, or fail
        found += _steps(robot, model, out) + _meshes(model, out) + _stls(model, out)
    for name, limit in cad.BUDGET_KB.items():
        if name in present and kilobytes(out / name) > limit:
            found.append(f"{name}: {kilobytes(out / name):.0f} KB after gzip, the budget is {limit}")
    return found


def kilobytes(file):
    return len(gzip.compress(file.read_bytes(), mtime=0)) / 1000


def _solids(model, manifest):
    found = []
    for id, part in model.parts.items():
        shape, half = model.shapes[id], np.array(part.primitive.bounds) / 2
        if len(shape.solids()) != 1 or not shape.is_valid:
            found.append(f"{id}: the builder does not make one valid solid")
        found += _compare(id, "the model", _bounds(shape), (-half, half))
        committed = manifest["parts"].get(id)
        if committed is None or not cad.same(committed, cad.fingerprint(part, shape)):
            found.append(f"{id}: its shape or place is not the one in {cad.MANIFEST}")
    found += [f"{id}: in {cad.MANIFEST}, but not a part" for id in manifest["parts"] if id not in model.parts]
    return found


def _steps(robot, model, out):
    found, tint = [], cad.colours()
    for cfg in config.valid(robot):
        name = cad.step_file(cfg)
        leaves = {"/" + "/".join(n.label for n in leaf.path): leaf for leaf in import_step(out / name).leaves}
        found += _same_ids(name, leaves, [model.parts[id].path for id in cad.ids(robot, cfg)])
        for id in cad.ids(robot, cfg):
            part = model.parts[id]
            if part.path in leaves:
                leaf = leaves[part.path]
                found += _solid(id, name, leaf, part.placed(model.shapes[id]), placed_bounds(part))
                # Without the opacity, which import_step does not read
                if leaf.color is None or not np.allclose(tuple(leaf.color)[:3], tuple(Color(tint[part.system]))[:3], atol=1e-3):
                    found.append(f"{id}: its colour in {name} is not the one of its system")
    for id, part in model.parts.items():
        if "step" in part.cad_files:
            name, standing = part.cad_files["step"], Location((0, 0, part.primitive.bounds[2] / 2)) * model.shapes[id]
            found += _solid(id, name, import_step(out / name), standing, standing_bounds(part))
    return found


def _solid(id, name, got, wanted, bounds):
    if found := _compare(id, name, _bounds(got), bounds):
        return found
    if cad.same_faces(cad.faces(got), cad.faces(wanted)):
        return []
    return [f"{id}: its faces in {name} are not the ones of the model"]


def _bounds(shape):
    box = shape.bounding_box()
    return tuple(box.min), tuple(box.max)


def _meshes(model, out):
    found, tint = [], cad.colours()
    # A viewer sees the glb in metres with y up: robot x, y, z are its x, -z, y
    web = {path: mesh._replace(points=mesh.points[:, [0, 2, 1]] * (1000, -1000, 1000)) for path, mesh in glb.read(out / cad.GLB).items()}
    found += _same_ids(cad.GLB, web, [p.path for p in model.parts.values()])
    for id, part in model.parts.items():
        if part.path in web:
            mesh = web[part.path]
            found += _mesh(id, cad.GLB, mesh.points, part, model.shapes[id], placed_bounds(part))
            if (mesh.colour, mesh.alpha) != (tint[part.system].lower(), cad.alpha(part)):
                found.append(f"{id}: its colour in {cad.GLB} is not the one of its system")
    return found


def _stls(model, out):
    found = []
    for id, part in model.parts.items():
        if "stl" in part.cad_files:
            data = (out / part.cad_files["stl"]).read_bytes()
            facets = np.frombuffer(data, np.dtype([("normal", "<3f4"), ("points", "<9f4"), ("unused", "<u2")]), offset=84)
            found += _mesh(id, part.cad_files["stl"], facets["points"].reshape(-1, 3), part, model.shapes[id], standing_bounds(part))
    return found


def _mesh(id, name, points, part, shape, bounds):
    """points has the three corners of each triangle."""
    if found := _compare(id, name, (points.min(0), points.max(0)), bounds, slack(part)):
        return found
    a, b, c = points.reshape(-1, 3, 3).astype(float).transpose(1, 0, 2)
    off = np.einsum("ij,ij->", a, np.cross(b, c)) / 6 - shape.volume
    # Each face may be off by the rounding of the file, and a curved one also by the height of a facet
    limit = sum(face.area * (ROUNDING + _curve(face)) for face in shape.faces())
    return [] if abs(off) <= limit else [f"{id}: its volume in {name} is {abs(off):.1f} mm3 off, more than its facets explain"]


def _curve(face):
    if face.geom_type == GeomType.PLANE:
        return 0
    return _facet(face.radius or max(face.bounding_box().size) / 2)


def placed_bounds(part):
    """Bounding box of the primitive where the part sits."""
    half = np.array(part.primitive.bounds) / 2
    if any(part.rpy):  # the box of a turned part is not the turned box
        return _bounds(part.placed(primitive(part, None)))
    return np.array(part.pos) - half, np.array(part.pos) + half


def standing_bounds(part):
    """Bounding box in the part's own file: the centre of its underside is on the origin."""
    x, y, z = part.primitive.bounds
    return (-x / 2, -y / 2, 0), (x / 2, y / 2, z)


def slack(part):
    """The facets of a curve lie inside it, by at most this much."""
    return _facet(part.primitive.radius) if isinstance(part.primitive, Cylinder) else 0


def _facet(radius):
    return radius * (1 - math.cos(cad.ANGLE / 2))


def _compare(id, where, got, wanted, slack=0.0):
    """Both corners of a bounding box, within TOLERANCE. With slack it may also be that much smaller."""
    inside = [*(np.subtract(got[0], wanted[0])), *(np.subtract(wanted[1], got[1]))]
    if all(-cad.TOLERANCE <= d <= slack + cad.TOLERANCE for d in inside):
        return []
    return [f"{id}: its bounding box in {where} is {max(map(abs, inside)):.4f} mm off"]


def _same_ids(name, got, wanted):
    got, wanted = set(got), set(wanted)
    return [f"{name}: {path} is missing" for path in sorted(wanted - got)] + [f"{name}: {path} is not a part" for path in sorted(got - wanted)]


def main():
    parser = argparse.ArgumentParser(description="Check the CAD files.")
    parser.add_argument("--out", type=Path, default=cad.OUT)
    out = parser.parse_args().out
    try:
        robot = robot_yaml.load()
        found = problems(robot, out)
    except robot_yaml.SourceError as error:
        found = [str(error)]
    if found:
        print("\n".join(found), file=sys.stderr)
        return 1
    manifest = cad.load_manifest(out)
    print(f"{len(manifest['files'])} files up to date, {len(manifest['parts'])} parts within {cad.TOLERANCE} mm, the same ids everywhere")
    print(", ".join(f"{name} {kilobytes(out / name):.1f} KB of {limit}" for name, limit in cad.BUDGET_KB.items()) + " after gzip")
    for id, pointers in manifest["open"].items():
        print(f"open: {id} is made without {', '.join(pointers)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
