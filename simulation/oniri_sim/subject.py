"""The robot that a test runs on. Every number comes from robot.yaml through the generators; none is typed here."""
import math
from dataclasses import dataclass

from oniri_gen import config, derived, mjcf, model
from oniri_gen import robot as robot_yaml

from hardware.cad import registry


@dataclass(frozen=True)
class Lidar:
    housing: tuple[str, ...]  # its own parts, which its rays do not hit
    x: float
    z: float  # height of the scan plane
    rays: int
    range: float


@dataclass(frozen=True)
class Camera:
    housing: tuple[str, ...]  # its own parts: the eye is inside them
    x: float  # the lens, seen from the origin of the robot
    z: float
    tilt: float  # degrees down
    hfov: float
    vfov: float


@dataclass(frozen=True)
class Subject:
    config: str
    mjcf: str  # the same text as simulation/generated/<config>.xml
    systems: tuple[tuple[str, str, bool], ...]  # part id, its system, and whether only its envelope is known
    axle_x: float
    pivot_x: float
    wheel_y: float  # middle of the left tyre
    pivot_y: float
    wheel_radius: float
    half_width: float  # to the outer face of a tyre
    floor_z: float  # top of the floor plate
    top_z: float  # top of the frame
    clearance: float  # lowest part that does not roll
    turn_radius: float  # what it sweeps when it spins between the drive wheels
    torque_limit: float
    lidar: Lidar
    camera: Camera

    @property
    def track(self):
        return 2 * self.wheel_y


def load(root=robot_yaml.ROOT, config_id=None):
    """The robot that the sources under root describe."""
    robot = robot_yaml.load(root)
    return build(robot, config.parse(config_id, robot) if config_id else config.default(robot))


def build(robot, cfg):
    parts = registry.parts(robot, cfg)
    at = {p.id: p for p in parts}
    bodies = {b.id: b.pos for b in registry.bodies(robot)}
    wheel, (axle_x, wheel_y, radius) = at["wheel_left"], (v / 1000 for v in at["wheel_left"].pos)
    pivot_x, pivot_y, _ = (v / 1000 for v in bodies["caster_swivel_left"])
    boxes = {p.id: derived.bounds(p) for p in parts if p.solid}
    return Subject(
        config=cfg.id,
        mjcf=mjcf.write(model.build(robot, cfg)),
        systems=tuple((p.id, p.system, p.external) for p in parts if p.solid),
        axle_x=axle_x,
        pivot_x=pivot_x,
        wheel_y=wheel_y,
        pivot_y=pivot_y,
        wheel_radius=radius,
        half_width=wheel_y + wheel.primitive.height / 2000,
        floor_z=boxes["floor_plate"][1][2] / 1000,
        top_z=max(boxes[f"rail_top_{side}"][1][2] for side in ("left", "right")) / 1000,
        clearance=min(low[2] for id, (low, _) in boxes.items() if at[id].body == "base") / 1000,
        turn_radius=_turn_radius(robot, parts, boxes, axle_x, pivot_x, pivot_y),
        torque_limit=robot.num("/drive/torque_limit_nm"),
        lidar=_lidar(robot),
        camera=_camera(robot),
    )


def _turn_radius(robot, parts, boxes, axle_x, pivot_x, pivot_y):
    """From the point between the drive wheels to the corner that is farthest away. A caster can point anywhere."""
    reach = [math.hypot(pivot_x - axle_x, pivot_y) + robot.num("/casters/fork/trail_m") + robot.num("/casters/wheel/diameter_m") / 2]
    for part in parts:
        if part.solid and not part.body.startswith("caster"):
            low, high = boxes[part.id]
            reach += [math.hypot(x / 1000 - axle_x, y / 1000) for x in (low[0], high[0]) for y in (low[1], high[1])]
    return max(reach)


def _sensor(robot, type):
    """The first sensor of this type, and where it measures from."""
    for frame in registry.sensor_frames(robot):
        if robot.get(f"{frame.pointer}/type") == type:
            return robot.get(frame.pointer), frame
    raise robot_yaml.SourceError(f"robot.yaml /sensors: the simulation needs a sensor of type {type}")


def _lidar(robot):
    spec, frame = _sensor(robot, "lidar_2d")
    return Lidar(tuple(spec["housing"]), frame.pos[0] / 1000, frame.pos[2] / 1000, spec["sim"]["rays"], spec["sim"]["range_m"])


def _camera(robot):
    spec, frame = _sensor(robot, "rgbd")
    return Camera(tuple(spec["housing"]), frame.pos[0] / 1000, frame.pos[2] / 1000, frame.rpy[1], spec["sim"]["hfov_deg"], spec["sim"]["vfov_deg"])
