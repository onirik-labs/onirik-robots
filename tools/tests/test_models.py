import json
import math
import subprocess
import sys
import xml.etree.ElementTree as ET

import check_model
import gen_mjcf
import mujoco
import numpy
import pytest
from oniri_gen import ROOT, config, model, urdf
from oniri_gen.robot import TbdError

from hardware.cad import registry

FULL = "v0-lid-tray"  # with the two modules of example_modules.py


def load(text):
    """Compiled model and its state at rest."""
    spec = mujoco.MjSpec.from_string(text)
    spec.compiler.fusestatic = False
    compiled = spec.compile()
    data = mujoco.MjData(compiled)
    mujoco.mj_forward(compiled, data)
    return compiled, data


def names(compiled, count, kind):
    return [getattr(compiled, kind)(i).name for i in range(count)]


def misses(files, config="v0"):
    return {r.quantity for r in check_model.check(files) if r.config == config and not r.ok}


@pytest.fixture
def files(robot):
    return gen_mjcf.files(robot)


def test_generator_runs_without_mujoco_and_build123d(tmp_path, files):
    code = (
        "import sys; sys.modules['mujoco'] = sys.modules['build123d'] = None\n"  # makes any import of them fail
        "import gen_mjcf; sys.argv = ['gen_mjcf', '--out', sys.argv[1]]; sys.exit(gen_mjcf.main())"
    )
    run = subprocess.run([sys.executable, "-c", code, str(tmp_path)], cwd=ROOT / "tools", capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    assert {p.name: p.read_text() for p in tmp_path.iterdir()} == files  # and another process gives the same bytes
    assert not any(str(ROOT) in text for text in files.values())


def test_index_matches_the_models(modular):
    robot, files = modular, gen_mjcf.files(modular)
    index = json.loads(files["index.json"])
    assert index["default"] == "v0"
    assert [c["id"] for c in index["configs"]] == [c.id for c in config.valid(robot)]
    assert files.keys() == {"index.json"} | {name for c in index["configs"] for name in c["files"].values()}
    for entry in index["configs"]:
        mjcf, _ = load(files[entry["files"]["mjcf"]])
        assert ET.fromstring(files[entry["files"]["mjcf"]]).get("model") == entry["id"]
        assert [n for n in names(mjcf, mjcf.njnt, "joint") if n] == entry["joints"]
        assert names(mjcf, mjcf.nu, "actuator") == entry["actuators"]
        assert names(mjcf, mjcf.nsite, "site") == entry["sites"]
        tree = ET.fromstring(files[entry["files"]["urdf"]])
        assert tree.get("name") == entry["id"]
        assert [j.get("name") for j in tree.iter("joint") if j.get("type") == "continuous"] == entry["joints"]
        assert set(map(urdf.ros, entry["sites"])) < {link.get("name") for link in tree.iter("link")}


def test_every_part_is_in_the_mjcf_where_the_registry_has_it(modular):
    robot = modular
    robot.data["sensors"]["camera"]["mount"]["rpy_deg"] = [10, 20, 30]
    robot.data["sensors"]["lidar"]["mount"]["rpy_deg"] = [0, 25, 40]  # a tilted cylinder
    compiled, data = load(gen_mjcf.files(robot)[f"{FULL}.xml"])
    parts = registry.parts(robot, config.parse(FULL, robot))
    assert set(names(compiled, compiled.ngeom, "geom")) == {p.id for p in parts} | {f"{p.id}_tread" for p in parts if "wheel" in p.body}
    for part in parts:
        geom = compiled.geom(part.id)
        turn = data.geom(part.id).xmat.reshape(3, 3)
        assert data.geom(part.id).xpos * 1000 == pytest.approx(part.pos, abs=1e-5)
        assert compiled.body(geom.bodyid[0]).name == part.body
        if isinstance(part.primitive, registry.Box):
            assert geom.size * 2000 == pytest.approx(part.primitive.size)
            expected = numpy.array([registry._rotate(v, part.rpy) for v in numpy.eye(3)]).T
            assert turn == pytest.approx(expected, abs=1e-8)
        else:
            assert geom.size[:2] * 1000 == pytest.approx((part.primitive.radius, part.primitive.height / 2))
            along = registry._rotate([float(a == part.primitive.axis) for a in "xyz"], part.rpy)
            assert abs(turn[:, 2] @ along) == pytest.approx(1, abs=1e-8)


@pytest.mark.parametrize("axis", "xyz")
def test_a_cylinder_on_any_axis_can_be_tilted(axis):
    tilt = (10, 20, 30)
    part = registry.Part("p", "", "frame", registry.Cylinder(10, 40, axis), (0, 0, 0), 1.0, "", "", (), "", (0, 0, 0), rpy=tilt)
    shape = model._shape(part, (0, 0, 0))
    along = registry._rotate([float(a == axis) for a in "xyz"], tilt)
    assert abs(sum(a * b for a, b in zip(registry._rotate((0, 0, 1), shape.rpy), along))) == pytest.approx(1)


def test_link_inertias_in_the_urdf_are_what_mujoco_gets_from_the_shapes(modular):
    robot = modular
    robot.data["sensors"]["camera"]["mount"]["rpy_deg"] = [10, 20, 30]
    files = gen_mjcf.files(robot)
    (mjcf, at_m), (urdf_model, at_u) = load(files[f"{FULL}.xml"]), load(files[f"{FULL}.urdf"])

    def tensor(compiled, data, body):
        turn = data.body(body).ximat.reshape(3, 3)
        return turn @ numpy.diag(compiled.body(body).inertia) @ turn.T

    for body in names(mjcf, mjcf.nbody, "body")[1:]:
        name = urdf.ros(body)
        assert urdf_model.body(name).mass == pytest.approx(mjcf.body(body).mass, abs=1e-7)
        assert at_u.body(name).xipos == pytest.approx(at_m.body(body).xipos, abs=1e-7)
        assert tensor(urdf_model, at_u, name) == pytest.approx(tensor(mjcf, at_m, body), abs=1e-7), body
    for sensor in robot.get("/sensors"):
        assert at_u.body(urdf.ros(sensor)).xpos == pytest.approx(at_m.site(sensor).xpos, abs=1e-8)
        assert at_u.body(urdf.ros(sensor)).xmat == pytest.approx(at_m.site(sensor).xmat, abs=1e-8)


def test_the_urdf_uses_ros_names(files):
    tree = ET.fromstring(files["v0.urdf"])
    links = {link.get("name") for link in tree.iter("link")}
    assert {"base_link", "laser", "camera", "wheel_left", "wheel_right"} <= links
    assert not links & {"base", "lidar"}
    mount = tree.find("joint[@name='lidar_mount']")
    assert (mount.find("parent").get("link"), mount.find("child").get("link")) == ("base_link", "laser")


def test_a_part_that_is_not_solid_is_only_a_mass(files):
    compiled, _ = load(files["v0.xml"])
    links = list(ET.fromstring(files["v0.urdf"]).iter("link"))
    drawn = {shape.get("name") for link in links for use in ("visual", "collision") for shape in link.iter(use)}
    assert "battery" in drawn
    for part in ("wiring", "welds_and_bolts"):
        geom = compiled.geom(part)
        assert part not in drawn
        assert geom.contype == geom.conaffinity == 0 and not geom.rgba.any()
    assert compiled.geom("battery").contype == 1


def test_defaults_do_not_reach_the_scene(files):
    spec = mujoco.MjSpec.from_string(files["v0.xml"])
    spec.worldbody.add_geom(name="floor", type=mujoco.mjtGeom.mjGEOM_PLANE, size=[1, 1, 1])
    assert spec.compile().geom("floor").conaffinity == 1


def test_an_unknown_value_stops_the_generator(robot):
    robot.data["components"]["battery"]["mass"]["kg"] = "TBD"
    with pytest.raises(TbdError, match="/components/battery/mass/kg"):
        gen_mjcf.files(robot)


def test_check_accepts_the_models(files):
    results = check_model.check(files)
    assert [str(r) for r in results if not r.ok] == []
    assert {r.config for r in results} == {"v0"}


def test_check_predicts_the_mass_of_every_configuration(modular, monkeypatch):
    files = gen_mjcf.files(modular)
    with pytest.raises(KeyError, match="lid"):  # a module needs its own prediction
        check_model.check(files)
    monkeypatch.setattr(check_model, "MODULE_KG", {"lid": 2, "tray": 1})
    results = check_model.check(files)
    assert [str(r) for r in results if not r.ok] == []
    assert {r.config for r in results} == {"v0", "v0-lid", "v0-tray", FULL}
    modular.data["modules"]["lid"]["parts"]["lid_plate"]["mass"]["kg"] = 2.002
    changed = gen_mjcf.files(modular)
    assert misses(changed) == set() and misses(changed, "v0-lid") == misses(changed, FULL) == {"mass"}


def test_check_sees_a_battery_at_the_wrong_place(robot):
    robot.data["components"]["battery"]["mount"]["xyz_m"][0] = -0.195
    assert misses(gen_mjcf.files(robot)) == {"drive share"}


def test_check_sees_a_wrong_mass(robot):
    robot.data["components"]["computer"]["mass"]["kg"] += 0.002
    assert misses(gen_mjcf.files(robot)) == {"mass"}


@pytest.mark.parametrize(
    "old, new, quantity",
    [
        ('<mass value="1.24" />', '<mass value="1.24001" />', "URDF - MJCF mass"),
        ('<origin xyz="-0.245 0.155 0.125"', '<origin xyz="-0.245 0.155 0.126"', "URDF - MJCF centre of mass"),
    ],
)
def test_check_sees_a_urdf_that_differs(files, old, new, quantity):
    assert old in files["v0.urdf"]
    files["v0.urdf"] = files["v0.urdf"].replace(old, new, 1)
    assert misses(files) == {quantity}


def test_numbers_are_written_one_way():
    assert [model.number(v) for v in (0.0, -1e-12, 1.0, 0.1 + 0.2, -math.pi / 2)] == ["0", "0", "1", "0.3", "-1.570796327"]
