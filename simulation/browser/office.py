"""The scanned office of the browser simulation, from the scan that nav-rs's agentic-sim demo uses: Neverwhere hurdle_226_blue_carpet_v3,
MIT, publishable. make sim-assets runs it:

    python simulation/browser/office.py fetch     # download the scan (198 MB) into simulation/browser/assets/source/, check its SHA-256
    python simulation/browser/office.py splat     # write assets/office.spz: the trained scan, cleaned, with its full colour
    python simulation/browser/office.py world     # write simulation/assets/office/world.json: walls, start, map window (committed)

The frame is the scan's own (frame "given" in nav-rs world.py): its collision_tf.json maps the splat onto its collision mesh, which is metric
with z up. The walls and obstacles are the cells of a 5 cm grid that the splat (sliced at 6 cm to 1.2 m) or the mesh fill, merged into boxes,
and the edge of the scanned floor. The splat is only drawn; physics, the lidar and the map see the boxes.

What the page draws is the trained model in the download (3dgs/model.pt, a gsplat checkpoint), not its model.splat export: the export keeps
one colour a splat, the model has the colour that changes with the angle of view (spherical harmonics of degree 3). The checkpoint is read
with an unpickler that builds float arrays and nothing else, so torch is not needed and the file cannot run code. Kept: the splats that
model.splat kept round the floor, less the floaters, splats over FLOAT_M from the scan's visual mesh. The splats stay in the scan's own
frame, and world.json gives the page the transform: Spark works out the colour for the direction of view in the splat's own frame, so
the harmonics need no rotation. Spark's own encoder (simulation/browser/spz.mjs, Node) writes the .spz.

Nothing here runs in make generate: world.json is committed, and browser.py makes the scene from it and the generated robot."""
import argparse
import base64
import collections
import hashlib
import io
import json
import math
import pickle
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import occupancy as occ  # noqa: E402

ROOT = HERE.parents[1]
ASSETS = HERE / "assets"  # office.spz, which the page bundles
SOURCE = ASSETS / "source"  # the download and the files taken from it; nothing here is bundled
WORLD = ROOT / "simulation" / "assets" / "office" / "world.json"
ZIP = SOURCE / "hurdle_226_blue_carpet_v3.zip"
URL = "https://huggingface.co/datasets/ziyc/neverwhere/resolve/1df3d0d24d42676692c9ab3431e5760615b7e71e/scenes/hurdle_226_blue_carpet_v3.zip"
SHA256 = "b36604d74cf4b73309f2620ac96e5222dd00190bc032f68a8a5ec538eeff136a"  # nav-rs demos/agentic-sim/assets.toml
MEMBERS = ("3dgs/model.splat", "geometry/collision_mesh.obj", "geometry/visual_mesh_simplified.obj", "geometry/collision_tf.json")
MODEL = "3dgs/model.pt"  # read straight from the zip: 191 MB
CREDITS = ("Scan: Neverwhere Visual Parkour Benchmark, scene hurdle_226_blue_carpet_v3 (Chen et al., IROS 2026), MIT. "
           "https://huggingface.co/datasets/ziyc/neverwhere")  # fmt: skip

SPLAT = np.dtype([("pos", "<f4", 3), ("scale", "<f4", 3), ("rgba", "u1", 4), ("rot", "u1", 4)])  # the antimatter15 .splat record
RES = 0.05
BANDS = occ.Bands(obs_lo=0.06, obs_hi=1.2, floor_abs=0.04)  # nav-rs scenes.toml [default.bands]
WALL_H = 1.2  # the lidar plane is at about 0.21 m, the robot 0.5 m high
MIN_ALPHA = 12 / 255  # fainter splats are not drawn: mostly floaters
MARGIN, Z_KEEP = 1.0, (-0.4, 3.6)  # splats kept round the floor, and between these heights
FLOAT_M = 0.25  # splats farther than this from the visual mesh are floaters: blotches in mid-air that show from some angles
SH_DEGREE = 3  # all the model has; 2 or 1 make a smaller file (12 and 10 MB against 14)
SPZ = ASSETS / "office.spz"
VIEW_BAND, VIEW_CLEAR = (0.6, 2.2), 0.35  # the view's camera keeps this far from what the scan has between these heights


def fetch():
    SOURCE.mkdir(parents=True, exist_ok=True)
    if not ZIP.is_file() or _sha256(ZIP) != SHA256:
        print(f"downloading {URL}")
        urllib.request.urlretrieve(URL, ZIP)
    if (got := _sha256(ZIP)) != SHA256:
        ZIP.unlink()
        raise SystemExit(f"{ZIP.name}: SHA-256 {got}, expected {SHA256}")
    with zipfile.ZipFile(ZIP) as z:
        for name in MEMBERS:
            (SOURCE / Path(name).name).write_bytes(z.read(name))
    print(f"{ZIP.name}: checked; {', '.join(Path(n).name for n in MEMBERS)} in {SOURCE.relative_to(ROOT)}")


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _euler_xyz(e):
    """MuJoCo xyz Euler angles (moving axes), as nav-rs world.py reads mesh_euler."""
    cx, sx, cy, sy, cz, sz = math.cos(e[0]), math.sin(e[0]), math.cos(e[1]), math.sin(e[1]), math.cos(e[2]), math.sin(e[2])
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return rx @ ry @ rz


def _quat(R):
    w = math.sqrt(max(0.0, 1 + R[0, 0] + R[1, 1] + R[2, 2])) / 2
    x = math.copysign(math.sqrt(max(0.0, 1 + R[0, 0] - R[1, 1] - R[2, 2])) / 2, R[2, 1] - R[1, 2])
    y = math.copysign(math.sqrt(max(0.0, 1 - R[0, 0] + R[1, 1] - R[2, 2])) / 2, R[0, 2] - R[2, 0])
    z = math.copysign(math.sqrt(max(0.0, 1 - R[0, 0] - R[1, 1] + R[2, 2])) / 2, R[1, 0] - R[0, 1])
    return np.array([w, x, y, z])


def _frame():
    """The scan's frame in the simulation's: p -> s R p + t."""
    tf = json.loads((SOURCE / "collision_tf.json").read_text())
    return float(tf["mesh_scale"]), _euler_xyz(tf["mesh_euler"]), np.asarray(tf["mesh_pos"], float)


def scan():
    """The splat records of model.splat in the frame of the simulation (p -> s R p + t on centres, scales and rotations)."""
    s, R, t = _frame()
    rec = np.fromfile(SOURCE / "model.splat", dtype=np.uint8).view(SPLAT).copy()
    rec["pos"] = (s * rec["pos"].astype(np.float64) @ R.T + t).astype(np.float32)
    rec["scale"] = (rec["scale"].astype(np.float64) * s).astype(np.float32)
    q = (rec["rot"].astype(np.float64) - 128.0) / 128.0
    q /= np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9)
    w1, x1, y1, z1 = _quat(R)
    w2, x2, y2, z2 = q.T
    q = np.stack([w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                  w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2], axis=1)  # fmt: skip
    q *= np.where(q[:, :1] < 0, -1.0, 1.0)
    rec["rot"] = np.clip(np.round(q * 128 + 128), 0, 255).astype(np.uint8)
    return rec


def _floor_box(pos):
    flo = pos[np.abs(pos[:, 2]) < BANDS.floor_abs][:, :2]
    return np.percentile(flo, 0.5, axis=0), np.percentile(flo, 99.5, axis=0)


class _Checkpoint(pickle.Unpickler):
    """torch.save's data.pkl, with the tensors built as numpy arrays from the zip's storages. Any other class is refused."""

    TYPES = {"FloatStorage": np.float32, "DoubleStorage": np.float64, "IntStorage": np.int32, "LongStorage": np.int64}

    def __init__(self, inner, folder):
        super().__init__(io.BytesIO(inner.read(f"{folder}/data.pkl")))
        self.inner, self.folder = inner, folder

    def find_class(self, module, name):
        if (module, name) == ("torch._utils", "_rebuild_tensor_v2"):
            return _tensor
        if (module, name) == ("collections", "OrderedDict"):
            return collections.OrderedDict
        if module == "torch" and name in self.TYPES:
            return name
        raise pickle.UnpicklingError(f"{MODEL}: {module}.{name} is not a tensor")

    def persistent_load(self, pid):
        _, kind, key, _, _ = pid
        return np.frombuffer(self.inner.read(f"{self.folder}/data/{key}"), dtype=self.TYPES[kind])


def _tensor(storage, offset, size, stride, *_):
    return np.lib.stride_tricks.as_strided(storage[offset:], tuple(size), tuple(k * storage.itemsize for k in stride)).copy()


def model():
    """The splats of the trained model: means, quats (w x y z), scales (log), opacities (logit), sh0 (N 1 3), shN (N 15 3)."""
    with zipfile.ZipFile(ZIP) as z:
        inner = zipfile.ZipFile(io.BytesIO(z.read(MODEL)))
    pkl = next(n for n in inner.namelist() if n.endswith("/data.pkl"))
    folder = pkl.rsplit("/", 1)[0]
    if inner.read(f"{folder}/byteorder") != b"little":
        raise SystemExit(f"{MODEL}: not little-endian")
    return _Checkpoint(inner, folder).load()["splats"]


def _near(pts, surface, reach, res=0.05):
    """True for the points within about `reach` of a surface given as points: cells of `res`, grown by `reach` along each axis."""
    lo = np.minimum(surface.min(0), pts.min(0)) - res
    shape = np.ceil((np.maximum(surface.max(0), pts.max(0)) - lo) / res).astype(int) + 1
    grid = np.zeros(shape, bool)
    grid[tuple(((surface - lo) // res).astype(int).T)] = True
    k = int(round(reach / res))
    for ax in range(3):
        c = np.cumsum(grid, axis=ax, dtype=np.int32)
        n = grid.shape[ax]
        hi = np.take(c, np.minimum(np.arange(n) + k, n - 1), axis=ax)
        below = np.take(c, np.maximum(np.arange(n) - k - 1, 0), axis=ax)
        below[(slice(None),) * ax + (slice(0, min(k + 1, n)),)] = 0
        grid = hi - below > 0
    return grid[tuple(((pts - lo) // res).astype(int).T)]


def _write_ply(path, sp, keep, degree):
    """The standard 3DGS .ply (INRIA): the higher harmonics all red, then all green, then all blue."""
    n, m = int(keep.sum()), (degree + 1) ** 2 - 1
    q = sp["quats"][keep] / np.linalg.norm(sp["quats"][keep], axis=1, keepdims=True)
    cols = [sp["means"][keep], np.zeros((n, 3)), sp["sh0"][keep][:, 0, :], sp["shN"][keep][:, :m, :].transpose(0, 2, 1).reshape(n, 3 * m),
            sp["opacities"][keep][:, None], sp["scales"][keep], q]  # fmt: skip
    names = ["x", "y", "z", "nx", "ny", "nz", "f_dc_0", "f_dc_1", "f_dc_2", *(f"f_rest_{i}" for i in range(3 * m)),
             "opacity", "scale_0", "scale_1", "scale_2", "rot_0", "rot_1", "rot_2", "rot_3"]  # fmt: skip
    head = f"ply\nformat binary_little_endian 1.0\nelement vertex {n}\n" + "".join(f"property float {k}\n" for k in names) + "end_header\n"
    with open(path, "wb") as f:
        f.write(head.encode())
        f.write(np.concatenate([np.asarray(c, np.float32) for c in cols], axis=1).tobytes())


def _visual_surface():
    """Points on the scan's visual mesh, in the frame of the simulation."""
    s, R, t = _frame()
    V, F = _read_obj(SOURCE / "visual_mesh_simplified.obj")  # in the scan's frame, as the splats
    return occ.sample_triangles(s * V @ R.T + t, F, 0.025)


def _view_free(spec, labels):
    """The cells the view's camera may be over: scanned floor, VIEW_CLEAR from anything between the heights of VIEW_BAND. Seen from
    inside a wall or a desk the scan is a smear of the splats round the camera; the page pulls the camera in front of them."""
    pts = _visual_surface()
    pts = pts[(pts[:, 2] > VIEW_BAND[0]) & (pts[:, 2] < VIEW_BAND[1])]
    ix, iy = spec.cell(pts[:, 0], pts[:, 1])
    inside = (ix >= 0) & (ix < spec.width) & (iy >= 0) & (iy < spec.height)
    tall = np.zeros((spec.height, spec.width), bool)
    tall[iy[inside], ix[inside]] = True
    return (labels != occ.VOID) & (occ.distance_cells(tall) * spec.res >= VIEW_CLEAR)


def _light(rec):
    """Colours for the light on the robot, from the scan: the walls' above, the floor's below (mean in linear light, as sRGB)."""
    pos, rgba = rec["pos"], rec["rgba"].astype(np.float64) / 255
    solid = rgba[:, 3] > 0.5
    lin = np.where(rgba[:, :3] <= 0.04045, rgba[:, :3] / 12.92, ((rgba[:, :3] + 0.055) / 1.055) ** 2.4)

    def hexed(mask):
        c = lin[mask & solid].mean(axis=0)
        c = np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)
        return "#" + "".join(f"{round(float(v) * 255):02x}" for v in np.clip(c, 0, 1))

    return {"sky": hexed((pos[:, 2] > 1.0) & (pos[:, 2] < 2.5)), "ground": hexed(np.abs(pos[:, 2]) < BANDS.floor_abs)}


def splat():
    sp = model()
    s, R, t = _frame()
    pos = s * sp["means"].astype(np.float64) @ R.T + t
    alpha = 1 / (1 + np.exp(-sp["opacities"].astype(np.float64)))
    lo, hi = _floor_box(pos[alpha >= MIN_ALPHA])
    keep = ((alpha >= MIN_ALPHA) & (pos[:, 0] > lo[0] - MARGIN) & (pos[:, 0] < hi[0] + MARGIN) & (pos[:, 1] > lo[1] - MARGIN)
            & (pos[:, 1] < hi[1] + MARGIN) & (pos[:, 2] > Z_KEEP[0]) & (pos[:, 2] < Z_KEEP[1]))  # fmt: skip
    room = int(keep.sum())
    near = _near(pos[keep], _visual_surface(), FLOAT_M)
    keep[np.flatnonzero(keep)[~near]] = False
    order = np.argsort(-(np.exp(sp["scales"][keep].astype(np.float64)).prod(axis=1) * alpha[keep]), kind="stable")  # big and solid first
    keep_idx = np.flatnonzero(keep)[order]
    sp = {k: v[keep_idx] for k, v in sp.items()}
    ply = SOURCE / "office.ply"
    _write_ply(ply, sp, np.ones(len(keep_idx), bool), SH_DEGREE)
    node = shutil.which("node")
    if not node:
        raise SystemExit("office.py splat: needs Node (the docs build's) for Spark's .spz encoder")
    subprocess.run([node, str(HERE / "spz.mjs"), str(ply), str(SPZ), str(SH_DEGREE)], check=True)
    ply.unlink()
    (ASSETS / "office.splat").unlink(missing_ok=True)  # the flat export that the page drew before 2026-12-19
    print(f"office.spz: {len(keep_idx)} of {len(pos)} splats ({room - len(keep_idx)} floaters dropped), harmonics of degree {SH_DEGREE}, "
          f"{SPZ.stat().st_size / 1e6:.1f} MB")  # fmt: skip


def _read_obj(path):
    vs, fs = [], []
    for line in path.read_text().splitlines():
        if line.startswith("v "):
            vs.append([float(t) for t in line.split()[1:4]])
        elif line.startswith("f "):
            fs.append([int(t.split("/")[0]) - 1 for t in line.split()[1:4]])
    return np.array(vs), np.array(fs, dtype=np.int64)


def _start(labels, spec, clearance=0.8):
    """A floor cell with room round it, nearest the middle of the floor, facing the longer way."""
    floor = labels == occ.FLOOR
    dist = occ.distance_cells(~floor) * spec.res
    ys, xs = np.nonzero(floor & (dist >= clearance))
    fy, fx = np.nonzero(floor)
    k = int(np.argmin((ys - fy.mean()) ** 2 + (xs - fx.mean()) ** 2))
    cx, cy = spec.centre(xs[k], ys[k])
    return [round(float(cx), 3), round(float(cy), 3), 0.0 if np.ptp(fx) >= np.ptp(fy) else 90.0]


def world():
    rec = scan()
    pos, alpha, scl = rec["pos"].astype(np.float64), rec["rgba"][:, 3] / 255.0, rec["scale"].astype(np.float64)
    lo, hi = _floor_box(pos)
    spec = occ.GridSpec.around(lo, hi, res=RES, margin=0.5)
    labels = occ.slice_labels(spec, pos, alpha, scl, BANDS)
    V, F = _read_obj(SOURCE / "collision_mesh.obj")
    mesh = occ.slice_labels(spec, occ.sample_triangles(V, F, 0.02), None, None, occ.Bands(**{**BANDS.__dict__, "k_obs": 1, "k_floor": 1}))
    iou = occ.tolerant_iou(labels == occ.OBSTACLE, mesh == occ.OBSTACLE, 1)
    if iou < 0.6:
        raise SystemExit(f"splat and collision mesh disagree (tolerant IoU {iou:.2f} < 0.6): a wrong frame?")
    labels[mesh == occ.OBSTACLE] = occ.OBSTACLE
    labels[(labels == occ.VOID) & (mesh == occ.FLOOR)] = occ.FLOOR
    labels = occ.clean(labels, BANDS)
    cover = (labels == occ.OBSTACLE) | occ.rim(labels == occ.VOID, labels == occ.FLOOR, 2)
    boxes = []
    for ix0, iy0, ix1, iy1 in occ.rect_merge(cover):
        boxes.append([round(spec.origin[0] + (ix0 + ix1) / 2 * RES, 4), round(spec.origin[1] + (iy0 + iy1) / 2 * RES, 4),
                      round((ix1 - ix0) / 2 * RES, 4), round((iy1 - iy0) / 2 * RES, 4)])  # fmt: skip
    made = SPZ
    w, x, y, z = _quat(_frame()[1])
    out = {
        "title": "Scanned office",
        "credits": CREDITS,
        "source": {"url": URL, "sha256": SHA256},
        "splat": {"file": made.name, "bytes": made.stat().st_size, "sha256": _sha256(made), "sh_degree": SH_DEGREE,
                  "frame": {"scale": _frame()[0], "position": [float(v) for v in _frame()[2]], "quaternion": [float(v) for v in (x, y, z, w)]}}
        if made.is_file() else None,  # frame: where the page puts the splat, which is in the scan's frame (three.js order x y z w)
        "iou_splat_mesh": round(float(iou), 3),
        "start": _start(labels, spec),
        "nav_grid": {"ox": round(spec.origin[0], 4), "oy": round(spec.origin[1], 4), "res": RES, "w": spec.width, "h": spec.height},
        "wall_h": WALL_H,
        "light": _light(rec),
        # rows of nav_grid from the lowest y, packed 8 cells a byte, the first in the high bit
        "view_free": base64.b64encode(np.packbits(_view_free(spec, labels).ravel()).tobytes()).decode(),
        "boxes": boxes,
    }
    WORLD.parent.mkdir(parents=True, exist_ok=True)
    WORLD.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(f"{WORLD.relative_to(ROOT)}: {len(boxes)} boxes, start {out['start']}, IoU {out['iou_splat_mesh']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("what", choices=("fetch", "splat", "world", "all"))
    a = ap.parse_args()
    for step in (("fetch", "splat", "world") if a.what == "all" else (a.what,)):
        {"fetch": fetch, "splat": splat, "world": world}[step]()


if __name__ == "__main__":
    main()
