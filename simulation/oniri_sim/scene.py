"""The generated robot in a place: adds floor, light, strip, ramp, load and warehouse to its model."""
import math
from dataclasses import dataclass, field

import mujoco
from oniri_gen import tokens

from . import warehouse

BOX = mujoco.mjtGeom.mjGEOM_BOX
DROP = 0.002  # it starts this far above the floor
STRIP_AHEAD, STRIP_HALF = 0.85, 0.04  # middle of the strip from the start, half its length along the way
# Groups of the robot's shapes in a scene. The generated model uses 0 for what one sees, and 3 for the rolling shapes and bare masses
CAMERA, LIDAR = 4, 5


@dataclass(frozen=True)
class Load:
    """A block that stands fast on or in the robot. It has no shape to bump into, only mass."""

    kg: float
    x: float
    z: float  # its centre
    size: tuple[float, float, float] = (0.30, 0.30, 0.20)


@dataclass(frozen=True)
class Scene:
    strip: float = 0.0  # height of a strip across the way
    strip_shift: float = 0.0  # moves it along the way
    ramp: float = 0.0  # percent
    hall: str | None = None  # see warehouse.hall
    start: tuple[float, float] = (0.0, 0.0)
    load: Load | None = None
    torque: float | None = None  # another limit than the one in robot.yaml
    things: tuple = field(default=())  # functions that add something to the spec
    dark: bool = False  # the colours of the pages, for pictures; the sensors get a light hall


def build(subject, scene=Scene()):
    """The robot in its scene, as an MjSpec: compile() makes the model."""
    spec = mujoco.MjSpec.from_string(subject.mjcf)
    base = spec.body("base")
    for geom in base.geoms:
        if geom.name in subject.lidar.housing:
            geom.group = LIDAR
        elif geom.name in subject.camera.housing:
            geom.group = CAMERA
    if scene.torque is not None:
        for motor in spec.actuators:
            motor.forcerange = (-scene.torque, scene.torque)
    if scene.load:
        base.add_geom(name="load", type=BOX, pos=(scene.load.x, 0, scene.load.z), size=[v / 2 for v in scene.load.size], mass=scene.load.kg,
                      rgba=warehouse.CARTON, contype=0, conaffinity=0)  # fmt: skip
    _look(spec, subject, scene.dark)
    _ground(spec, scene, base)
    if scene.hall:
        warehouse.hall(spec, scene.hall)
    for add in scene.things:
        add(spec)
    return spec


def _look(spec, subject, dark):
    spec.visual.global_.offwidth, spec.visual.global_.offheight = 1600, 1200
    # A smooth edge mixes what is in front with what is behind it. That is right for a picture, and wrong for a distance
    spec.visual.quality.shadowsize, spec.visual.quality.offsamples = 4096, 8 if dark else 0
    sky, tiles, ambient, strong = (0.94, 0.95, 0.96), ((0.80, 0.82, 0.84), (0.74, 0.76, 0.79)), 0.45, 0.4
    if dark:
        colour = tokens.colours()
        sky, tiles, ambient, strong = colour["bg"], (colour["surface-2"], colour["glow"]), 0.5, 0.75
        for id, system, envelope in subject.systems:
            spec.geom(id).rgba = (*colour[f"system-{system}"], 0.35 if envelope else 1)
    light = spec.visual.headlight
    light.ambient, light.diffuse, light.specular = (ambient,) * 3, (0.3,) * 3, (0.1,) * 3
    spec.add_texture(name="sky", type=mujoco.mjtTexture.mjTEXTURE_SKYBOX, builtin=mujoco.mjtBuiltin.mjBUILTIN_FLAT, rgb1=sky, rgb2=sky, width=64, height=64)
    spec.add_texture(name="tiles", type=mujoco.mjtTexture.mjTEXTURE_2D, builtin=mujoco.mjtBuiltin.mjBUILTIN_CHECKER, rgb1=tiles[0], rgb2=tiles[1], width=256, height=256)
    textures = [""] * mujoco.mjtTextureRole.mjNTEXROLE
    textures[mujoco.mjtTextureRole.mjTEXROLE_RGB] = "tiles"
    spec.add_material(name="floor", textures=textures, texrepeat=(8, 8), texuniform=True, reflectance=0)
    spec.worldbody.add_light(pos=(1, -2, 3), dir=(-0.3, 0.5, -0.8), diffuse=(strong,) * 3, castshadow=True)


def _ground(spec, scene, base):
    """The floor has MuJoCo's friction of 1. MuJoCo takes the higher one of two surfaces, so a tyre grips with 1 and not with the 0.9 of
    robot.yaml. The v0 simulation has the same floor; its numbers are only comparable with it."""
    x, y = scene.start
    plane, floor = mujoco.mjtGeom.mjGEOM_PLANE, {"name": "floor", "material": "floor"}
    slope = math.atan(scene.ramp / 100)
    uphill = (math.cos(slope / 2), 0, -math.sin(slope / 2), 0)
    if scene.ramp and scene.hall:  # 4 m of ramp beside the middle of the 3.0 m aisle, with the robot half way up
        foot, side, up = 3.0, 0.8, 2.0
        c, s = math.cos(slope), math.sin(slope)
        spec.worldbody.add_geom(type=plane, size=(30, 30, 0.1), **floor)
        spec.worldbody.add_geom(name="ramp", type=BOX, pos=(foot + 2 * c + 0.05 * s, side, 2 * s - 0.05 * c), size=(2.0, 0.6, 0.05), quat=uphill, rgba=(0.55, 0.58, 0.62, 1))
        base.pos, base.quat = (foot + up * c, side, up * s + DROP), uphill
        return
    tilted = {"quat": uphill, "size": (8, 8, 0.1)} if scene.ramp else {"size": (30, 30, 0.1)}
    spec.worldbody.add_geom(type=plane, **tilted, **floor)
    base.pos = (x, y, DROP)
    if scene.ramp:
        base.quat = uphill
    if scene.strip:
        half = min(1.0, 1.45 - abs(y))  # it stays in the 3 m aisle
        spec.worldbody.add_geom(name="strip", type=BOX, pos=(x + STRIP_AHEAD + scene.strip_shift, y, scene.strip / 2), size=(STRIP_HALF, half, scene.strip / 2),
                                rgba=(0.95, 0.75, 0.10, 1))  # fmt: skip
