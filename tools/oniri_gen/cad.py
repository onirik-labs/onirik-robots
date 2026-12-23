"""The CAD model of every part, and the manifest that says which files were made from it.

The CAD kernel may give slightly different numbers on another machine, so a fresh file is not compared byte by byte with the
committed one. The manifest has, for every part, where it sits and measurements of each of its faces: two models are the same if
these agree within TOLERANCE.
"""
import hashlib
import json
import math
import re
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path

from build123d import Color, Compound
from jsonschema import Draft202012Validator
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from ocp_tessellate.convert import tessellate_group, to_ocpgroup

from hardware.cad import registry

from . import ROOT, config
from .robot import TBD, Robot, SourceError, read

OUT = ROOT / "hardware" / "generated"
MANIFEST, SCHEMA = "manifest.json", 2
_HASH = {"type": "string"}
_FACE = {"type": "array", "prefixItems": [{"type": "string"}], "items": {"type": "number"}, "minItems": 17, "maxItems": 17}
_AT = {"type": "array", "items": {"type": "number"}, "minItems": 6, "maxItems": 6}
USABLE = Draft202012Validator({
    "type": "object",
    "required": ["schema", "inputs", "writers", "open", "files", "parts"],
    "properties": {
        "schema": {"const": SCHEMA},
        "inputs": _HASH,
        "writers": _HASH,
        "open": {"type": "object"},
        "files": {"type": "object", "additionalProperties": {"type": "object", "required": ["sha256"], "properties": {"sha256": _HASH}}},
        "parts": {"type": "object", "additionalProperties": {
            "type": "object", "required": ["at", "faces"], "properties": {"at": _AT, "faces": {"type": "array", "items": _FACE}},
        }},
    },
})  # fmt: skip
GLB = "robot.glb"
BUDGET_KB = {GLB: 500}  # after gzip

TOLERANCE = 1e-3  # mm
ANGLE = 0.2  # radians between the facets of a curve
DEFLECTION = 0.1  # how far a facet may be from the curve: mm in an STL, relative to the size of the part on the web pages
TIMESTAMP = "2000-01-01T00:00:00"  # a STEP file holds the time it was written; a fixed one keeps it reproducible
PACKAGES = ("build123d", "cadquery-ocp-novtk", "ocp-tessellate")


@dataclass(frozen=True)
class Model:
    """Every part that has a shape, of every module that can be selected."""

    parts: dict  # id to registry part
    shapes: dict  # id to solid, centred on the origin
    open: dict  # id to the TBD values it was built without, such as a hole that is not cut yet


class _Noting(Robot):
    """Notes which TBD values a builder meets."""

    def __init__(self, data):
        super().__init__(data)
        self.met = []

    def get(self, pointer):
        value = super().get(pointer)
        if value == TBD:
            self.met.append(pointer)
        return value


def build(robot):
    everything = config.Config(robot.get("/version"), tuple(sorted({m for c in config.valid(robot) for m in c.modules})))
    parts = {p.id: p for p in registry.parts(robot, everything) if p.solid}
    shapes, missing = {}, {}
    for id, part in parts.items():
        noting = _Noting(robot.data)
        shapes[id] = part.shape(noting)
        if noting.met:
            missing[id] = sorted(set(noting.met))
    return Model(parts, shapes, missing)


def step_file(cfg):
    return f"{cfg.id}.step"


def ids(robot, cfg):
    """Parts of a configuration that have a shape."""
    return [p.id for p in registry.parts(robot, cfg) if p.solid]


def contents(robot, model):
    """Every file that should be there, and the parts in it."""
    files = {step_file(cfg): ids(robot, cfg) for cfg in config.valid(robot)}
    files |= {name: [id] for id, part in model.parts.items() for name in part.cad_files.values()}
    return files | {GLB: list(model.parts)}


def assembly(model, chosen):
    """Tree robot / <system> / <part id> of the chosen parts."""
    tint, groups = colours(), []
    for system in registry.SYSTEMS:
        members = []
        for id in chosen:
            part = model.parts[id]
            if part.system == system:
                solid = part.placed(model.shapes[id])
                solid.color = Color(tint[system], alpha=alpha(part))
                members.append(solid)
        if members:
            groups.append(Compound(label=system, children=members))
    return Compound(label="robot", children=groups)


def alpha(part):
    """The envelope of someone else's part is see-through: the real part is inside it."""
    return 0.25 if part.external else 1.0


def colours():
    """Colour of each system. tokens.css is the only place that defines colours."""
    css = read(ROOT, "docs/src/styles/tokens.css")
    found = dict(re.findall(r"--oni-system-(\w+):\s*(#[0-9A-Fa-f]{6});", css))
    missing = registry.SYSTEMS.keys() - found.keys()
    if missing:
        raise SourceError(f"tokens.css: no --oni-system-{sorted(missing)[0]}")
    return {system: found[system] for system in registry.SYSTEMS}


def tessellate(tree):
    """Meshes, and the tree that uses them, as glb.write() takes them."""
    instances, shapes, _ = tessellate_group(*to_ocpgroup(tree), {"deviation": DEFLECTION, "angular_tolerance": ANGLE})
    return instances, shapes


def fingerprint(part, shape):
    """Where the part sits, and its faces in the part's own frame. Millimetres and degrees."""
    return {"at": _tidy((*part.pos, *part.rpy)), "faces": faces(shape)}


def faces(shape):
    """For each face its kind, bounding box, square root of the area, centre, and how the area is spread around that centre.

    The box alone would not see a fillet in place of a chamfer (the kind and the area differ), nor a hole that leans the
    other way (the spread differs). All numbers are lengths, so one tolerance fits them all."""
    return sorted(_face(face) for face in shape.faces())


def _face(face):
    measured = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face.wrapped, measured)
    area, centre, inertia = measured.Mass(), measured.CentreOfMass(), measured.MatrixOfInertia()
    moments = [inertia.Value(i, j) / area for i, j in ((1, 1), (2, 2), (3, 3), (1, 2), (1, 3), (2, 3))]
    radius = math.sqrt(sum(moments[:3]))
    box, spread = face.bounding_box(), [m / radius for m in moments]
    return [face.geom_type.name, *_tidy((*box.min, *box.max, math.sqrt(area), centre.X(), centre.Y(), centre.Z(), *spread))]


def _tidy(values):
    return [round(v, 4) + 0.0 for v in values]  # + 0.0 turns -0.0 into 0.0


def same_faces(a, b):
    """Every face of one is a face of the other."""
    left = list(b)
    for face in a:
        match = next((other for other in left if face[0] == other[0] and _near(face[1:], other[1:])), None)
        if match is None:
            return False
        left.remove(match)
    return not left


def same(a, b):
    return _near(a["at"], b["at"]) and same_faces(a["faces"], b["faces"])


def _near(a, b):
    return all(math.isclose(x, y, rel_tol=0, abs_tol=TOLERANCE) for x, y in zip(a, b, strict=True))


def inputs(robot):
    """Hash of everything the files are made from. Comments in robot.yaml do not count."""
    return _hash(robot.data, colours(), writers(), *(_source(f) for f in sorted((ROOT / "hardware/cad").rglob("*.py"))))


def writers():
    """Hash of what turns the same geometry into other bytes: our own code and the CAD packages."""
    code = ("tools/gen_cad.py", "tools/oniri_gen/cad.py", "tools/oniri_gen/glb.py")
    return _hash({name: version(name) for name in PACKAGES}, *(_source(ROOT / name) for name in code))


def tree(model, name, chosen):
    """What a file says about its parts besides their geometry, as a hash in the form of a manifest entry."""
    if name.startswith("parts/"):  # only the id, which is also its name
        return {}
    digest = _hash(colours(), [(model.parts[id].path, alpha(model.parts[id])) for id in chosen])
    return {"tree": digest}


def _source(file):
    return file.relative_to(ROOT).as_posix(), file.read_text()


def _hash(*values):
    return hashlib.sha256(json.dumps(values).encode()).hexdigest()


def sha256(file):
    return hashlib.sha256(Path(file).read_bytes()).hexdigest()


def new_manifest(robot, model, files, parts):
    return {"schema": SCHEMA, "inputs": inputs(robot), "writers": writers(), "open": model.open, "files": files, "parts": parts}


def load_manifest(out):
    """None if there is no usable one."""
    try:
        manifest = json.loads((Path(out) / MANIFEST).read_text())
    except (FileNotFoundError, ValueError):  # not there, not text, or not JSON
        return None
    return manifest if USABLE.is_valid(manifest) else None


def save_manifest(out, manifest):
    (Path(out) / MANIFEST).write_text(dump(manifest))


def dump(manifest):
    """One line per file and per part, so that a diff shows which ones changed."""
    lines = []
    for key, value in manifest.items():
        if isinstance(value, dict):
            rows = ",\n".join(f"    {json.dumps(k)}: {json.dumps(v)}" for k, v in value.items())
            lines.append(f"  {json.dumps(key)}: {{\n{rows}\n  }}" if rows else f"  {json.dumps(key)}: {{}}")
        else:
            lines.append(f"  {json.dumps(key)}: {json.dumps(value)}")
    return "{\n" + ",\n".join(lines) + "\n}\n"
