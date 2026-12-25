"""The scenes of the browser simulation (tools/gen_browser.py, simulation/oniri_sim/browser.py): the robot is the generated one, it stands,
drives and turns, the lidar sees the place and its own frame, and the page finds the names it looks up."""
import json
import math
import xml.etree.ElementTree as ET

import gen_browser
import gen_mjcf
import mujoco
import numpy as np
import pytest
from oniri_gen import ROOT
from oniri_gen import robot as robot_yaml
from oniri_sim import browser
from oniri_sim import subject as subject_mod


@pytest.fixture(scope="module")
def made():
    return gen_browser.files(robot_yaml.load())


@pytest.fixture(scope="module")
def warehouse(made):
    return mujoco.MjModel.from_xml_string(made["warehouse.xml"])


@pytest.fixture(scope="module")
def office(made):
    if "office.xml" not in made:
        pytest.skip("no simulation/assets/office/world.json")
    return mujoco.MjModel.from_xml_string(made["office.xml"])


def _start(m):
    d = mujoco.MjData(m)
    mujoco.mj_resetDataKeyframe(m, d, 0)
    mujoco.mj_forward(m, d)
    return d


def _yaw(q):
    w, x, y, z = q
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def _robot(m):
    base = m.body("base").id
    return {b for b in range(m.nbody) if m.body_rootid[b] == base}


def _cast(m, d, dirs):
    """The rays of the lidar as the page casts them: from its site, groups 0 to 2, leaving out its own body."""
    site = m.site("lidar").id
    vec = (d.site_xmat[site].reshape(3, 3) @ np.asarray(dirs, float).T).T.reshape(-1)
    n = len(dirs)
    gid, dist, normal = np.zeros(n, np.int32), np.zeros(n), np.zeros(3 * n)
    mujoco.mj_multiRay(m, d, d.site_xpos[site].copy(), vec, np.array([1, 1, 1, 0, 0, 0], np.uint8), 1, m.body("lidar_unit").id, gid, dist, normal, n, 40.0)
    return gid, dist


def test_same_bytes_every_time(made):
    assert gen_browser.files(robot_yaml.load()) == made
    assert not any(str(ROOT) in text for text in made.values())


def test_scenes_json_names_its_files(made):
    index = json.loads(made["scenes.json"])
    assert index["config"] == "v0" and "warehouse" in index["scenes"]
    for scene in index["scenes"].values():
        assert scene["file"] in made
        g = scene["nav_grid"]
        assert g["res"] == 0.05 and 0 < g["w"] * g["h"] < 400_000
        x, y, _ = scene["start"]
        assert g["ox"] < x < g["ox"] + g["w"] * g["res"] and g["oy"] < y < g["oy"] + g["h"] * g["res"]
    lidar = robot_yaml.load().get("/sensors/lidar/sim")
    assert index["sensors"]["lidar"]["rays"] == lidar["rays"] and index["sensors"]["lidar"]["range_m"] == lidar["range_m"]


def test_names_the_page_looks_up(warehouse):
    for kind, name in ((mujoco.mjtObj.mjOBJ_BODY, "base"), (mujoco.mjtObj.mjOBJ_BODY, "lidar_unit"), (mujoco.mjtObj.mjOBJ_SITE, "lidar"),
                       (mujoco.mjtObj.mjOBJ_CAMERA, "oak_rgb"), (mujoco.mjtObj.mjOBJ_ACTUATOR, "wheel_left_motor"),
                       (mujoco.mjtObj.mjOBJ_ACTUATOR, "wheel_right_motor"), (mujoco.mjtObj.mjOBJ_GEOM, "wheel_left"),
                       (mujoco.mjtObj.mjOBJ_BODY, "wheel_left"), (mujoco.mjtObj.mjOBJ_BODY, "wheel_right")):  # fmt: skip
        assert mujoco.mj_name2id(warehouse, kind, name) >= 0, name
    assert warehouse.nkey == 1


def test_the_robot_is_the_generated_one(warehouse):
    """Every shape of the generated model is there, where the model has it relative to the base, with its mass: the lidar's only moved
    into a body of its own. And the whole robot weighs what the generated model weighs."""
    subject = subject_mod.load()
    source = ET.fromstring(subject.mjcf)
    generated = mujoco.MjModel.from_xml_string(subject.mjcf)
    d, g = _start(warehouse), mujoco.MjData(generated)
    mujoco.mj_forward(generated, g)
    base, gbase = warehouse.body("base").id, generated.body("base").id
    for geom in source.find("worldbody").iter("geom"):
        name = geom.get("name")
        got = d.xmat[base].reshape(3, 3).T @ (d.geom_xpos[warehouse.geom(name).id] - d.xpos[base])
        want = g.xmat[gbase].reshape(3, 3).T @ (g.geom_xpos[generated.geom(name).id] - g.xpos[gbase])
        assert got == pytest.approx(want, abs=1e-9), name
        assert warehouse.geom_size[warehouse.geom(name).id] == pytest.approx(generated.geom_size[generated.geom(name).id])
    assert warehouse.body_subtreemass[base] == pytest.approx(generated.body_subtreemass[gbase], abs=1e-4)  # the XML writes 6 digits
    lidar = {warehouse.geom(n).id for n in subject.lidar.housing}
    assert {warehouse.geom_bodyid[i] for i in lidar} == {warehouse.body("lidar_unit").id}


def test_camera_looks_ahead_with_the_field_of_view_of_robot_yaml(warehouse):
    d, subject = _start(warehouse), subject_mod.load()
    cam = warehouse.camera("oak_rgb").id
    look = -d.cam_xmat[cam].reshape(3, 3)[:, 2]
    tilt = math.radians(subject.camera.tilt)
    assert look == pytest.approx([math.cos(tilt), 0, -math.sin(tilt)], abs=1e-9)
    assert warehouse.cam_fovy[cam] == pytest.approx(subject.camera.vfov)
    w, h = warehouse.cam_resolution[cam]
    hfov = 2 * math.degrees(math.atan(math.tan(math.radians(subject.camera.vfov / 2)) * w / h))
    assert hfov == pytest.approx(subject.camera.hfov, abs=0.2)


def test_stands_still_and_level(warehouse):
    d = _start(warehouse)
    x0 = d.qpos[:2].copy()
    for _ in range(1000):
        mujoco.mj_step(warehouse, d)
    assert d.qpos[:2] == pytest.approx(x0, abs=0.002) and abs(_yaw(d.qpos[3:7])) < 0.001
    assert np.linalg.norm(d.qvel[:3]) < 0.01


def test_drives_straight_and_turns(warehouse):
    d, subject = _start(warehouse), subject_mod.load()
    w = 0.5 / subject.wheel_radius
    d.ctrl[:] = [w, w]
    x0, y0 = d.qpos[0], d.qpos[1]
    for _ in range(1000):  # 2 s at 0.5 m/s
        mujoco.mj_step(warehouse, d)
    assert 0.8 < d.qpos[0] - x0 < 1.05
    assert abs(d.qpos[1] - y0) < 0.02 and abs(math.degrees(_yaw(d.qpos[3:7]))) < 2
    d.ctrl[:] = [-w, w]  # left back, right forward: a turn to the left
    yaw0 = _yaw(d.qpos[3:7])
    for _ in range(250):
        mujoco.mj_step(warehouse, d)
    assert _yaw(d.qpos[3:7]) - yaw0 > 0.5


def test_racks_are_solid(warehouse):
    d = _start(warehouse)
    w = 0.6 / subject_mod.load().wheel_radius
    d.ctrl[:] = [w, w]
    base = warehouse.body("base").id
    d.qpos[1] = 2.1  # into the row of racks on the left of the 3.0 m aisle
    mujoco.mj_forward(warehouse, d)
    for _ in range(3000):
        mujoco.mj_step(warehouse, d)
    assert d.xpos[base][0] < browser.warehouse.START_X + 0.5  # it stopped at the first upright


def test_lidar_sees_the_aisle_and_its_own_frame(warehouse):
    d = _start(warehouse)
    robot = _robot(warehouse)
    gid, dist = _cast(warehouse, d, [(1, 0, 0), (-1, 0, 0), (0, 1, 0)])
    assert gid[0] >= 0 and warehouse.geom_bodyid[gid[0]] not in robot and dist[0] > 3  # ahead: the aisle
    assert gid[1] >= 0 and warehouse.geom_bodyid[gid[1]] in robot  # behind: the battery
    assert gid[2] >= 0 and warehouse.geom_bodyid[gid[2]] not in robot  # aside: the wall


def test_every_pallet_on_the_floor_has_a_load_in_the_lidars_plane(warehouse):
    """The lidar passes over a bare pallet (144 mm), so nav-rs would plan through one: every pallet on the floor carries a load that the
    lidar's plane crosses. None stands near the start."""
    d = _start(warehouse)
    z = d.site_xpos[warehouse.site("lidar").id][2]
    sx, sy, _ = browser.WAREHOUSE_START
    for k, (x, y, _, _) in enumerate(browser.FLOOR_PALLETS, 1):
        load = warehouse.geom(f"floor_load_{k}")
        bottom, top = load.pos[2] - load.size[2], load.pos[2] + load.size[2]
        assert bottom == pytest.approx(browser.warehouse.PALLET_H) and bottom < z < top
        assert math.hypot(x - sx, y - sy) > 2.0


def test_every_place_on_the_floor_of_the_racks_has_a_load_in_the_lidars_plane(warehouse):
    """A bare pallet in a rack is as low as one in the aisle, and an empty place is a way into the rack: the robot drove in and pushed."""
    d = _start(warehouse)
    z = d.site_xpos[warehouse.site("lidar").id][2]
    w = browser.warehouse
    boxes = [g for g in range(warehouse.ngeom) if warehouse.geom_type[g] == w.BOX and abs(d.geom_xpos[g][2] - z) < warehouse.geom_size[g][2]]
    for front, back in w.ROWS:
        for bay in range(w.BAYS):
            for k in range(3):
                x, y = w.START_X + w.UPRIGHT[0] / 2 + w.PITCH * bay + 0.52 + 0.875 * k, (front + back) / 2
                on = [g for g in boxes if np.allclose(d.geom_xpos[g][:2], (x, y), atol=1e-3) and warehouse.geom_size[g][0] > 0.3]
                assert len(on) == 1, f"the place at {x:.2f}, {y:.2f}"


def test_the_views_camera_stays_out_of_the_racks_and_walls_that_are_there(made, warehouse):
    """scenes.json gives the page the walls and the racks as blocks. Only racks are higher than 2 m, so whatever is up there is in one."""
    solid = json.loads(made["scenes.json"])["scenes"]["warehouse"]["view_solid"]
    d = _start(warehouse)
    x0, y0, x1, y1, high = solid["room"]
    for name, axis, face in (("wall_west", 0, x0), ("wall_east", 0, x1), ("wall_south", 1, y0), ("wall_north", 1, y1)):
        g = warehouse.geom(name)
        assert abs(g.pos[axis] - face) == pytest.approx(g.size[axis]) and g.pos[2] + g.size[2] == pytest.approx(high)
    seen = [0] * len(solid["racks"])
    for x, y, z in d.geom_xpos[d.geom_xpos[:, 2] > 2]:
        at = [k for k, (a, b, c, e, _) in enumerate(solid["racks"]) if a <= x <= c and b <= y <= e]
        assert len(at) == 1, f"a shape at {x:.2f}, {y:.2f}, {z:.2f} is in {len(at)} racks"
        seen[at[0]] += 1
    assert min(seen) > 20


def test_lidar_height_is_the_one_of_robot_yaml(warehouse):
    d = _start(warehouse)
    assert d.site_xpos[warehouse.site("lidar").id][2] - d.qpos[2] == pytest.approx(subject_mod.load().lidar.z, abs=1e-9)


def test_office_starts_free_and_sees_its_walls(office):
    d = _start(office)
    robot = _robot(office)
    for _ in range(500):
        mujoco.mj_step(office, d)
    for c in d.contact[: d.ncon]:
        b1, b2 = office.geom_bodyid[c.geom1], office.geom_bodyid[c.geom2]
        if (b1 in robot) != (b2 in robot):
            other = c.geom2 if b1 in robot else c.geom1
            assert mujoco.mj_id2name(office, mujoco.mjtObj.mjOBJ_GEOM, other) == "floor", "the robot starts in a wall"
    dirs = [(math.cos(a), math.sin(a), 0) for a in np.linspace(-math.pi / 2, math.pi / 2, 37)]
    gid, dist = _cast(office, d, dirs)
    walls = [i for i in range(len(dirs)) if gid[i] >= 0 and office.geom_bodyid[gid[i]] not in robot]
    assert len(walls) >= 30 and max(dist[i] for i in walls) < 12


def test_model_generator_still_needs_no_mujoco():
    """gen_browser needs MuJoCo; gen_mjcf must not import it (test_models.py checks that it runs without)."""
    assert "browser" not in gen_mjcf.__dict__
