"""Things around the robot: pallets, racks, two aisles, a person and a pallet jack. All are only to see: the robot does not touch them.

Everything is made of boxes, so that the sizes are exact where a sensor measures. Four models are scanned ones from the AWS RoboMaker
small warehouse (MIT-0, see assets/warehouse): they stand where no test measures, except the jack at the end of the 3.0 m aisle."""
import math
import random

import mujoco

from . import ROOT

ASSETS = ROOT / "simulation" / "assets" / "warehouse"
MODELS = {"clutter_boxes": ("ClutteringA_01_0", "ClutteringA_01_1", "ClutteringA_01_2"), "clutter_pile": ("ClutteringC_01_0",),
          "jack": ("PalletJackB_01_0", "PalletJackB_01_1"), "bucket": ("Bucket_01_0",)}  # fmt: skip

BOX, CAPSULE = mujoco.mjtGeom.mjGEOM_BOX, mujoco.mjtGeom.mjGEOM_CAPSULE
WOOD, CARTON, WRAPPED = (0.76, 0.60, 0.40, 1), (0.72, 0.55, 0.36, 1), (0.93, 0.93, 0.91, 1)
BLUE, ORANGE = (0.10, 0.30, 0.65, 1), (0.95, 0.45, 0.10, 1)
# Groups: pallets on the floor and the feet of the racks can be shown alone, for a look at the scan from above
TALL, LOW = 1, 2

AISLES = {"3.0 m": (0.0, 3.0), "1.8 m": (4.9, 1.8)}  # y of the middle line, width
PALLET_H = 0.144  # EUR pallet
PALLET_X = 3.0  # where the pallet in each aisle stands
# Pallet racking as European makers sell it. A row is the front and the back of its pallets; the aisles run along x
ROWS = ((-2.7, -1.5), (1.5, 2.7), (2.8, 4.0), (5.8, 7.0))
UPRIGHT = (0.090, 0.070)
BAYS, SPAN, PITCH, START_X = 6, 2.70, 2.79, -2.0
LEVELS, HEIGHT = (1.6, 3.2, 4.8, 6.4), 6.6
OVERHANG = 0.05  # a pallet is deeper than its rack
FILL_H = 0.9  # the load that racks(floor_full=True) puts where a place on the floor is empty or its pallet is bare
FOOT = 0.30  # the part of an upright that the low lidar can meet is a box of its own


def yaw(degrees):
    return math.cos(math.radians(degrees) / 2), 0, 0, math.sin(math.radians(degrees) / 2)


def geom(spec, type, pos, size, rgba, group=TALL, name="", **more):
    size = tuple(size) + (0,) * (3 - len(size))
    return spec.worldbody.add_geom(name=name, type=type, pos=pos, size=size, rgba=rgba, group=group, contype=0, conaffinity=0, **more)


def pallet(spec, x, y, turn=0.0):
    """EUR pallet, 1200 x 800 x 144 mm, from its boards and blocks."""
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))

    def board(dx, dy, z, *half):
        geom(spec, BOX, (x + c * dx - s * dy, y + s * dx + c * dy, z), half, WOOD, LOW, quat=yaw(turn))

    for dy in (-0.3275, -0.1638, 0.0, 0.1638, 0.3275):
        board(0, dy, 0.133, 0.6, 0.05 if abs(dy) == 0.1638 else 0.0725, 0.011)
    for dx in (-0.5275, 0.0, 0.5275):
        board(dx, 0, 0.111, 0.0725, 0.4, 0.011)
    for dy in (-0.3275, 0.0, 0.3275):
        board(0, dy, 0.011, 0.6, 0.0725, 0.011)
        for dx in (-0.5275, 0.0, 0.5275):
            board(dx, dy, 0.061, 0.0725, 0.0725, 0.039)


def racks(spec, floor_full=False):
    """Four rows with pallets on the floor and on three levels. The loads have random sizes, the same ones every time. floor_full: every place
    on the floor has a pallet with a load on it; everything else stays as it is without."""
    chance = random.Random(7)
    posts = loads = 0
    columns = [START_X + UPRIGHT[0] / 2 + PITCH * k for k in range(BAYS + 1)]
    ties = [FOOT + 1.55 * i for i in range(5)]
    for front, back in ROWS:
        near, far = front + OVERHANG, back - OVERHANG
        a, b = near + UPRIGHT[1], far - UPRIGHT[1]
        for x in columns:
            for y in (near + UPRIGHT[1] / 2, far - UPRIGHT[1] / 2):
                posts += 1
                geom(spec, BOX, (x, y, FOOT / 2), (UPRIGHT[0] / 2, UPRIGHT[1] / 2, FOOT / 2), BLUE, LOW, f"upright_{posts}")
                geom(spec, BOX, (x, y, (FOOT + HEIGHT) / 2), (UPRIGHT[0] / 2, UPRIGHT[1] / 2, (HEIGHT - FOOT) / 2), BLUE)
            for z in ties:
                geom(spec, BOX, (x, (a + b) / 2, z), (0.015, (b - a) / 2, 0.015), BLUE)
            for i, (low, high) in enumerate(zip(ties, ties[1:])):
                run, rise = (b - a) * (1 if i % 2 == 0 else -1), high - low
                lean = math.atan2(rise, run) / 2
                geom(spec, BOX, (x, (a + b) / 2, (low + high) / 2), (0.012, math.hypot(run, rise) / 2, 0.012), BLUE, quat=(math.cos(lean), math.sin(lean), 0, 0))
        for left, right in zip(columns, columns[1:]):
            for top in LEVELS:
                for y in (near + 0.025, far - 0.025):
                    geom(spec, BOX, ((left + right) / 2, y, top - 0.06), (SPAN / 2, 0.025, 0.06), ORANGE)
            for k in range(3):
                x, y = left + 0.52 + 0.875 * k, (front + back) / 2
                for base in (0.0, *LEVELS[:3]):
                    fill = floor_full and not base
                    if chance.random() < 0.15:
                        if fill:
                            pallet(spec, x, y, 90)
                            geom(spec, BOX, (x, y, PALLET_H + FILL_H / 2), (0.38, 0.58, FILL_H / 2), CARTON)
                        continue
                    if base:
                        geom(spec, BOX, (x, y, base + PALLET_H / 2), (0.4, 0.6, PALLET_H / 2), WOOD)
                    else:
                        pallet(spec, x, y, 90)
                    if chance.random() >= 0.20:
                        high = chance.uniform(0.6, 1.2)
                        colour = WRAPPED if chance.random() < 0.3 else CARTON
                        loads += base == 0
                        geom(spec, BOX, (x, y, base + PALLET_H + high / 2), (0.38, 0.58, high / 2), colour, name="" if base else f"load_{loads}")
                    elif fill:
                        geom(spec, BOX, (x, y, PALLET_H + FILL_H / 2), (0.38, 0.58, FILL_H / 2), CARTON)


def model(spec, name, x, y, turn=0.0):
    for part in MODELS[name]:
        if not any(mesh.name == part for mesh in spec.meshes):
            spec.add_mesh(name=part, file=str(ASSETS / f"{part}.obj"))
            spec.add_texture(name=part, type=mujoco.mjtTexture.mjTEXTURE_2D, file=str(ASSETS / f"{part}.png"))
            textures = [""] * mujoco.mjtTextureRole.mjNTEXROLE
            textures[mujoco.mjtTextureRole.mjTEXROLE_RGB] = part
            spec.add_material(name=part, textures=textures)
        spec.worldbody.add_geom(type=mujoco.mjtGeom.mjGEOM_MESH, meshname=part, material=part, pos=(x, y, 0), quat=yaw(turn), group=TALL, contype=0, conaffinity=0)


def hall(spec, aisles):
    """Both aisles. aisles is "clear" with nothing in the way, "pallet" with a bare pallet in each, or "loaded" with a load on it."""
    racks(spec)
    model(spec, "clutter_boxes", -3.6, 3.4)
    model(spec, "clutter_pile", -3.5, -3.6)
    model(spec, "bucket", -3.8, 3.2)
    if aisles == "clear":
        model(spec, "jack", -3.5, 1.5, 180)
        pallet(spec, -3.6, -1.6)
        return
    model(spec, "jack", 6.5, 0.15, 180)
    for number, (y, _) in enumerate(AISLES.values(), 1):
        pallet(spec, PALLET_X, y, 90)
        if aisles == "loaded":
            geom(spec, BOX, (PALLET_X, y, PALLET_H + 0.4), (0.4, 0.6, 0.4), CARTON, name=f"obstacle_load_{number}")


def person(spec, x, y):
    """1.72 m tall, facing the robot."""
    skin, shirt, trousers, shoe = (0.85, 0.68, 0.55, 1), (0.20, 0.30, 0.55, 1), (0.15, 0.15, 0.18, 1), (0.10, 0.10, 0.10, 1)
    for side, dy in (("left", 0.11), ("right", -0.11)):
        geom(spec, BOX, (x - 0.04, y + dy, 0.04), (0.13, 0.05, 0.04), shoe, name=f"person_shoe_{side}")
        _between(spec, f"person_leg_{side}", (x, y + dy, 0.14), (x, y + dy, 0.88), 0.065, trousers)
        _between(spec, f"person_arm_{side}", (x, y + 1.9 * dy, 1.40), (x + 0.05, y + 2.0 * dy, 0.85), 0.045, shirt)
    geom(spec, BOX, (x, y, 1.15), (0.12, 0.19, 0.30), shirt, name="person_torso")
    geom(spec, mujoco.mjtGeom.mjGEOM_SPHERE, (x, y, 1.61), (0.11,), skin, name="person_head")


def pallet_jack(spec, x, y):
    """Hand pallet jack with its forks down and their tips at x, towards the robot. Forks 1150 x 160 mm, 85 mm high, 540 mm over both."""
    red, black = (0.85, 0.20, 0.15, 1), (0.15, 0.15, 0.15, 1)
    for side, dy in (("left", 0.19), ("right", -0.19)):
        geom(spec, BOX, (x + 0.575, y + dy, 0.0425), (0.575, 0.08, 0.0425), red, name=f"fork_{side}")
    end = x + 1.15
    geom(spec, BOX, (end + 0.10, y, 0.15), (0.10, 0.27, 0.15), red, name="jack_body")
    geom(spec, mujoco.mjtGeom.mjGEOM_CYLINDER, (end + 0.12, y, 0.45), (0.05, 0.15), black, name="jack_pump")
    _between(spec, "jack_handle", (end + 0.12, y, 0.60), (end + 0.35, y, 1.20), 0.02, black)
    _between(spec, "jack_grip", (end + 0.35, y - 0.18, 1.20), (end + 0.35, y + 0.18, 1.20), 0.02, black)


def _between(spec, name, start, end, radius, rgba):
    geom(spec, CAPSULE, (0, 0, 0), (radius,), rgba, name=name, fromto=(*start, *end))
