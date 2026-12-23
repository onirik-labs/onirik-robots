"""The robot as moving links with primitive shapes: what the MJCF and the URDF writer have in common.

Built from the part registry, in SI units (degrees for angles). Positions inside a link are relative to the link's origin.
Nothing here imports MuJoCo or build123d: MuJoCo judges the result in check_model.py, it does not make it."""
from dataclasses import dataclass

from hardware.cad import registry


@dataclass(frozen=True)
class Shape:
    id: str  # the part id
    kind: str  # "box" or "cylinder"
    size: tuple[float, ...]  # box: x, y, z; cylinder: radius, length along its own z
    pos: tuple[float, float, float]  # centre
    rpy: tuple[float, float, float]  # about the fixed axes, as in URDF
    mass: float
    solid: bool  # False: a mass only, with nothing to see or touch


@dataclass(frozen=True)
class Joint:
    name: str
    axis: tuple[int, int, int]
    driven: bool
    damping: float
    friction_loss: float


@dataclass(frozen=True)
class Link:
    id: str
    parent: str | None
    pos: tuple[float, float, float]  # in the parent link
    joint: Joint | None  # None for the base, which moves freely
    contact: tuple[float, ...] | None  # friction of a wheel on the ground; None for a link that does not roll
    shapes: tuple[Shape, ...]


@dataclass(frozen=True)
class Frame:
    id: str  # the sensor id
    link: str
    pos: tuple[float, float, float]
    rpy: tuple[float, float, float]


@dataclass(frozen=True)
class Model:
    config: str
    revision: str
    links: tuple[Link, ...]  # a parent comes before its children
    frames: tuple[Frame, ...]
    timestep: float
    speed_gain: float
    torque_limit: float

    @property
    def joints(self):
        return [link.joint for link in self.links if link.joint]


def build(robot, config):
    parts, bodies = registry.parts(robot, config), registry.bodies(robot)
    at = {body.id: body.pos for body in bodies}
    links = []
    for body in bodies:
        joint = contact = None
        if body.joint:
            values = body.dynamics
            joint = Joint(body.joint, body.axis, body.driven, robot.num(f"{values}/damping"), robot.num(f"{values}/friction_loss"))
            contact = robot.vec(f"{values}/friction") if "friction" in robot.get(values) else None
        shapes = tuple(_shape(part, body.pos) for part in parts if part.body == body.id)
        links.append(Link(body.id, body.parent, _metres(body.pos, at.get(body.parent, (0, 0, 0))), joint, contact, shapes))
    return Model(
        config.id,
        robot.get("/revision"),
        tuple(links),
        tuple(Frame(f.sensor, "base", _metres(f.pos), f.rpy) for f in registry.sensor_frames(robot)),
        robot.num("/simulation/timestep_s"),
        robot.num("/simulation/wheel_speed_gain"),
        robot.num("/drive/torque_limit_nm"),
    )


def inertial(link):
    """Mass, centre of mass, and inertia (ixx, iyy, izz, ixy, ixz, iyz) about it, along the link's axes."""
    mass = sum(s.mass for s in link.shapes)
    centre = tuple(sum(s.mass * s.pos[i] for s in link.shapes) / mass for i in range(3))
    total = [[0.0] * 3 for _ in range(3)]
    for s in link.shapes:
        own = _principal(s)
        axes = [registry._rotate(v, s.rpy) for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
        d = [s.pos[i] - centre[i] for i in range(3)]
        for i in range(3):
            for j in range(3):
                turned = sum(own[k] * axes[k][i] * axes[k][j] for k in range(3))
                total[i][j] += turned + s.mass * ((i == j) * sum(v * v for v in d) - d[i] * d[j])
    return mass, centre, (total[0][0], total[1][1], total[2][2], total[0][1], total[0][2], total[1][2])


def number(value):
    """Nine decimals (a nanometre, a microgram), so equal sources give equal bytes."""
    text = f"{value:.9f}".rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


def numbers(values):
    return " ".join(map(number, values))


def _shape(part, origin):
    primitive, (roll, pitch, yaw) = part.primitive, part.rpy
    if isinstance(primitive, registry.Box):
        kind, size = "box", primitive.size
    else:
        kind, size = "cylinder", (primitive.radius, primitive.height)
        # MJCF and URDF cylinders lie along z. The turn onto y or x comes before the part's own rotation; a cylinder looks
        # the same after a roll about its own axis, so this is exact.
        roll, pitch = {"x": (0, pitch + 90), "y": (roll + 90, pitch), "z": (roll, pitch)}[primitive.axis]
    return Shape(part.id, kind, _metres(size), _metres(part.pos, origin), (roll, pitch, yaw), part.mass_kg, part.solid)


def _metres(mm, origin=None):
    return tuple((v - o) / 1000 for v, o in zip(mm, origin or (0,) * len(mm)))


def _principal(shape):
    if shape.kind == "box":
        xx, yy, zz = (v * v for v in shape.size)
        return tuple(shape.mass / 12 * v for v in (yy + zz, xx + zz, xx + yy))
    radius, length = shape.size
    across = shape.mass * (3 * radius**2 + length**2) / 12
    return across, across, shape.mass * radius**2 / 2
