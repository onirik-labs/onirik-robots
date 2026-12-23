"""The scanned office of the browser simulation (simulation/browser/office.py): the trained model is read without running anything from it,
floaters are found by their distance to the scan's surface, and world.json tells the page where the splat goes, where its camera may be
and what light the robot takes. The tests on the download are skipped when make sim-assets has not fetched it."""
import base64
import importlib.util
import io
import json
import pickle
import zipfile

import numpy as np
import pytest
from oniri_gen import ROOT

_spec = importlib.util.spec_from_file_location("office", ROOT / "simulation" / "browser" / "office.py")
office = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(office)

WORLD = json.loads(office.WORLD.read_text(encoding="utf-8"))
needs_download = pytest.mark.skipif(not office.ZIP.is_file(), reason="the scan is not downloaded: make sim-assets")


class _Evil:
    def __reduce__(self):
        import os

        return (os.system, ("echo should never run",))


def _torch_like_zip(payload):
    """A zip laid out as torch.save's, with this data.pkl."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("ckpt/data.pkl", payload)
        z.writestr("ckpt/byteorder", "little")
    return zipfile.ZipFile(io.BytesIO(buf.getvalue()))


def test_the_checkpoint_reader_refuses_anything_but_tensors():
    inner = _torch_like_zip(pickle.dumps(_Evil()))
    with pytest.raises(pickle.UnpicklingError, match="not a tensor"):
        office._Checkpoint(inner, "ckpt").load()


def test_a_point_near_the_surface_is_kept_and_one_in_mid_air_is_not():
    xs, ys = np.meshgrid(np.linspace(0, 2, 41), np.linspace(0, 2, 41))
    floor = np.stack([xs.ravel(), ys.ravel(), np.zeros(xs.size)], axis=1)
    pts = np.array([[1.0, 1.0, 0.1], [1.0, 1.0, 0.2], [1.0, 1.0, 0.6], [1.0, 1.0, 1.5]])
    assert office._near(pts, floor, 0.25).tolist() == [True, True, False, False]


def test_the_ply_has_every_harmonic_of_the_degree(tmp_path):
    n = 3
    sp = {"means": np.zeros((n, 3)), "quats": np.tile([1.0, 0, 0, 0], (n, 1)), "scales": np.zeros((n, 3)), "opacities": np.zeros(n),
          "sh0": np.zeros((n, 1, 3)), "shN": np.arange(n * 15 * 3, dtype=float).reshape(n, 15, 3)}  # fmt: skip
    for degree, rest in ((0, 0), (1, 9), (3, 45)):
        office._write_ply(tmp_path / "x.ply", sp, np.ones(n, bool), degree)
        head, body = (tmp_path / "x.ply").read_bytes().split(b"end_header\n")
        names = [line.split()[-1] for line in head.decode().splitlines() if line.startswith("property")]
        assert len(names) == 17 + rest and len(body) == n * len(names) * 4
        if rest:  # all red, then all green, then all blue
            row = np.frombuffer(body, np.float32).reshape(n, -1)[0]
            assert row[names.index("f_rest_0")] == sp["shN"][0, 0, 0] and row[names.index(f"f_rest_{rest // 3}")] == sp["shN"][0, 0, 1]


def test_world_places_the_splat_with_a_unit_rotation():
    splat = WORLD["splat"]
    if splat is None:
        pytest.skip("world.json was written without the splat")
    assert splat["file"].endswith(".spz") and splat["sh_degree"] == office.SH_DEGREE
    q = np.array(splat["frame"]["quaternion"])
    assert abs(np.linalg.norm(q) - 1) < 1e-9 and splat["frame"]["scale"] > 0


def test_the_view_may_be_over_the_open_floor_where_the_robot_starts():
    g = WORLD["nav_grid"]
    bits = np.unpackbits(np.frombuffer(base64.b64decode(WORLD["view_free"]), np.uint8))
    assert len(bits) == -(-g["w"] * g["h"] // 8) * 8
    free = bits[: g["w"] * g["h"]].reshape(g["h"], g["w"]).astype(bool)
    x, y, _ = WORLD["start"]
    assert free[int((y - g["oy"]) / g["res"]), int((x - g["ox"]) / g["res"])]
    assert 10 < free.sum() * g["res"] ** 2 < 60  # m²: the open floor of the room, not all of the grid


def test_the_robot_takes_colours_from_the_scan():
    for key in ("sky", "ground"):
        assert len(WORLD["light"][key]) == 7 and WORLD["light"][key].startswith("#")


@needs_download
def test_the_trained_model_is_the_flat_export_with_colour_by_direction():
    sp = office.model()
    n = len(sp["means"])
    assert sp["shN"].shape == (n, 15, 3)  # harmonics of degree 3
    at = {row.tobytes(): i for i, row in enumerate(np.ascontiguousarray(sp["means"], np.float32))}
    flat = np.fromfile(office.SOURCE / "model.splat", dtype=office.SPLAT)[::400]
    j = np.array([at.get(np.ascontiguousarray(p, np.float32).tobytes(), -1) for p in flat["pos"]])
    assert (j >= 0).all()  # the export is the model's own splats, in the same frame
    rgb = np.clip(0.5 + 0.28209479177387814 * sp["sh0"][j, 0, :], 0, 1) * 255
    assert np.abs(rgb - flat["rgba"][:, :3]).max() <= 1.0
