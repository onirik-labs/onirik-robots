"""The scenes of the browser simulation (the page Simulate): the generated robot, with what the web app looks up, in the warehouse of
warehouse.py or in a scanned office. make generate writes them to simulation/browser/generated/, and the site bundles them.

What the web app needs and the generated model does not have:
- the lidar's housing in a body of its own, lidar_unit, so that the rays leave it out and still meet the rest of the robot;
- a camera oak_rgb at the lens, looking ahead, with the vertical field of view of robot.yaml, and its aspect as its resolution;
- the colours of the systems from tokens.css, as the dark pictures of scene.py have them;
- a world that the robot bumps into. The warehouse of warehouse.py is only to see, so here its shapes are made solid, and a wall goes round
  it so that the lidar ends somewhere. The browser loads no files, so the four scanned models of the warehouse are left out.
- pallets on its floor that the lidar sees, each with a load on it (FLOOR_PALLETS), so that nav-rs plans round them. The floor of the
  racks is full of them too: over a bare one the lidar sees free floor, and the robot drove in and pushed (2026-12-25).

The office is a scan (Neverwhere hurdle_226, MIT): its walls and obstacles are the boxes in simulation/assets/office/world.json, which
simulation/browser/office.py made once from the scan. The splat that the page draws is not in git: make sim-assets fetches it."""
import json
import math

import mujoco
import numpy as np
from oniri_gen import tokens

from . import ROOT, warehouse
from . import subject as subject_mod

OFFICE = ROOT / "simulation" / "assets" / "office" / "world.json"
TIMESTEP = 0.002  # twice the generated model's: the browser has to keep up, and the robot only drives on a flat floor here
WAREHOUSE_START = (-4.0, 0.0, 0.0)  # the drive axle, metres, and the heading in degrees: before the racks, down the 3.0 m aisle
WALLS = ((-7.0, 17.5), (-4.5, 8.5))  # x and y inside the wall round the warehouse
WALL = (0.1, 2.0)  # half thickness, height
# Pallets on the floor of the warehouse, each with a load: x, y, turn (degrees), height of the load (m). The lidar, 216 mm up, passes
# over a bare EUR pallet (144 mm), so nav-rs would plan through one and the robot would drive into it; a load stands in the lidar's plane.
# Two stand in the 3.0 m aisle, one to each side, so the robot goes round them, and one closes the 1.8 m aisle; three are on the open
# floor before the racks, and two past them stand against the east wall. Off the aisles, none leaves a gap under 1.6 m: the robot needs
# 1.3 m to turn round, and its controller only drives forward, so in a narrower gap it would be stuck. The pallet jack of warehouse.py is
# left out: its forks are 85 mm high (2026-12-18).
FLOOR_PALLETS = (
    (3.0, -0.6, 90, 1.0), (8.0, 0.6, 90, 0.8),
    (3.0, 4.9, 90, 1.2),
    (-4.6, -2.2, 90, 0.9), (-4.8, 3.0, 0, 1.1), (-4.5, 6.0, 0, 0.7),
    (17.05, 2.4, 90, 1.0), (17.05, -1.8, 90, 0.9),
)  # fmt: skip


def files(robot, cfg):
    """File name in simulation/browser/generated/ to text: a scene file for each scene, and scenes.json that the page reads."""
    subject = subject_mod.build(robot, cfg)
    (x0, x1), (y0, y1) = WALLS
    scenes = {"warehouse": {"file": "warehouse.xml", "title": "Warehouse", "start": list(WAREHOUSE_START),
                            "nav_grid": _grid(x0 - 0.5, y0 - 0.5, x1 + 0.5, y1 + 0.5), "view_solid": _view_solid()}}  # fmt: skip
    out = {"warehouse.xml": warehouse_xml(subject)}
    if OFFICE.is_file():
        world = json.loads(OFFICE.read_text(encoding="utf-8"))
        out["office.xml"] = office_xml(subject, world)
        scenes["office"] = {"file": "office.xml", "title": world["title"], "start": world["start"], "nav_grid": world["nav_grid"],
                            "credits": world["credits"], "splat": world["splat"], "view_free": world.get("view_free"),
                            "light": world.get("light")}  # fmt: skip
    sensors = {"lidar": {"rays": subject.lidar.rays, "range_m": subject.lidar.range, "height_m": round(subject.lidar.z, 4)},
               "camera": {"hfov_deg": subject.camera.hfov, "vfov_deg": subject.camera.vfov}}  # fmt: skip
    out["scenes.json"] = json.dumps({"schema": 1, "config": cfg.id, "sensors": sensors, "scenes": scenes}, indent=2) + "\n"
    return out


def _view_solid():
    """What the page's camera stays out of, so that it sees the robot: past the walls, up to their height, and the racks as whole blocks.
    Each is x0, y0, x1, y1, height."""
    (x0, x1), (y0, y1) = WALLS
    end = warehouse.START_X + warehouse.PITCH * warehouse.BAYS + warehouse.UPRIGHT[0]
    racks = [[warehouse.START_X, front, round(end, 3), back, warehouse.HEIGHT] for front, back in warehouse.ROWS]
    return {"room": [x0, y0, x1, y1, WALL[1]], "racks": racks}


def _grid(x0, y0, x1, y1, res=0.05):
    """The window of nav-rs's map: the place, in cells of res."""
    return {"ox": x0, "oy": y0, "res": res, "w": round((x1 - x0) / res), "h": round((y1 - y0) / res)}


def robot_spec(subject, start):
    """The generated model, ready for the browser, standing with its axle at start (x, y, heading in degrees)."""
    spec = mujoco.MjSpec.from_string(subject.mjcf)
    spec.option.timestep = TIMESTEP
    base = spec.body("base")
    colour = tokens.colours()
    for id, system, envelope in subject.systems:
        spec.geom(id).rgba = (*colour[f"system-{system}"], 0.35 if envelope else 1)
    _lidar_unit(spec, base, subject)
    _camera(spec, base, subject)
    x, y, heading = start
    turn = math.radians(heading)
    base.pos = (x - subject.axle_x * math.cos(turn), y - subject.axle_x * math.sin(turn), 0.001)
    base.quat = (math.cos(turn / 2), 0, 0, math.sin(turn / 2))
    return spec


def _lidar_unit(spec, base, subject):
    site = spec.site("lidar")
    sx, sy, sz = site.pos
    unit = base.add_body(name="lidar_unit", pos=(sx, sy, 0))
    for name in subject.lidar.housing:
        g = spec.geom(name)
        copy = {"type": g.type, "size": g.size.copy(), "pos": (g.pos[0] - sx, g.pos[1] - sy, g.pos[2]), "quat": g.quat.copy(), "mass": g.mass,
                "rgba": g.rgba.copy(), "group": g.group, "contype": g.contype, "conaffinity": g.conaffinity}  # fmt: skip
        spec.delete(g)
        unit.add_geom(name=name, **copy)
    spec.delete(site)
    unit.add_site(name="lidar", pos=(0, 0, sz))


def _camera(spec, base, subject):
    """A MuJoCo camera looks down its -z with +y up: x is the robot's -y, y its +z, so it looks along +x, then tilts down."""
    cam = subject.camera
    tilt = math.radians(cam.tilt)
    look = np.array([math.cos(tilt), 0, -math.sin(tilt)])
    up = np.array([math.sin(tilt), 0, math.cos(tilt)])
    right = np.cross(look, up)
    mat = np.column_stack([right, up, -look]).reshape(-1)
    quat = np.zeros(4)
    mujoco.mju_mat2Quat(quat, mat)
    aspect = math.tan(math.radians(cam.hfov / 2)) / math.tan(math.radians(cam.vfov / 2))
    base.add_camera(name="oak_rgb", pos=spec.site("camera").pos, quat=quat, fovy=cam.vfov, resolution=(1280, round(1280 / aspect)))


def _finish(spec, model):
    """Every shape of the world is solid; the start is a keyframe, as the web app resets to it."""
    for g in spec.worldbody.geoms:
        g.contype, g.conaffinity = 1, 1
    spec.add_key(name="start", qpos=spec.compile().qpos0)
    spec.modelname = model
    return spec.to_xml()


def warehouse_xml(subject):
    spec = robot_spec(subject, WAREHOUSE_START)
    spec.worldbody.add_light(pos=(1, -2, 8), dir=(-0.3, 0.5, -0.8), type=mujoco.mjtLightType.mjLIGHT_DIRECTIONAL)
    spec.worldbody.add_geom(name="floor", type=mujoco.mjtGeom.mjGEOM_PLANE, size=(30, 30, 0.1), rgba=(0.62, 0.62, 0.60, 1))
    warehouse.racks(spec, floor_full=True)  # a bare pallet is lower than the lidar looks, and an empty place is a way into the rack
    for k, (x, y, turn, high) in enumerate(FLOOR_PALLETS, 1):
        warehouse.pallet(spec, x, y, turn)
        warehouse.geom(spec, warehouse.BOX, (x, y, warehouse.PALLET_H + high / 2), (0.58, 0.38, high / 2), warehouse.CARTON,
                       name=f"floor_load_{k}", quat=warehouse.yaw(turn))
    warehouse.person(spec, 12.5, -0.6)
    (x0, x1), (y0, y1) = WALLS
    t, h = WALL
    grey = (0.80, 0.81, 0.83, 1)
    for name, pos, size in (("wall_west", (x0 - t, (y0 + y1) / 2, h / 2), (t, (y1 - y0) / 2 + 2 * t, h / 2)),
                            ("wall_east", (x1 + t, (y0 + y1) / 2, h / 2), (t, (y1 - y0) / 2 + 2 * t, h / 2)),
                            ("wall_south", ((x0 + x1) / 2, y0 - t, h / 2), ((x1 - x0) / 2, t, h / 2)),
                            ("wall_north", ((x0 + x1) / 2, y1 + t, h / 2), ((x1 - x0) / 2, t, h / 2))):  # fmt: skip
        spec.worldbody.add_geom(name=name, type=mujoco.mjtGeom.mjGEOM_BOX, pos=pos, size=size, rgba=grey)
    return _finish(spec, "oniri_warehouse")


def office_xml(subject, world):
    """Floor and walls are opaque in the model, because MuJoCo's rays skip a shape with alpha 0; the page does not draw them."""
    sx, sy, heading = world["start"]
    spec = robot_spec(subject, (sx, sy, heading))
    spec.worldbody.add_light(pos=(0, 0, 8), dir=(0.2, 0.3, -1), type=mujoco.mjtLightType.mjLIGHT_DIRECTIONAL)
    spec.worldbody.add_geom(name="floor", type=mujoco.mjtGeom.mjGEOM_PLANE, size=(40, 40, 0.1), rgba=(0.5, 0.5, 0.5, 1))
    h = world["wall_h"]
    for k, (cx, cy, hx, hy) in enumerate(world["boxes"]):
        spec.worldbody.add_geom(name=f"wall_{k}", type=mujoco.mjtGeom.mjGEOM_BOX, pos=(cx, cy, h / 2), size=(hx, hy, h / 2), rgba=(0.85, 0.35, 0.25, 1))
    return _finish(spec, "oniri_office")
