"""Every part of the robot, once. The models, the CAD files and the docs data are all made from this list, so a part has
the same id in all of them. Scripts in tools/ import oniri_gen first; that puts the repo root on the import path.

    robot = oniri_gen.robot.load()
    parts(robot, config)     the parts of a configuration
    bodies(robot)            what moves: base, wheels and casters, with their joints
    sensor_frames(robot)     where each sensor measures from

Lengths are millimetres (robot.yaml has metres), angles degrees. x forward, y left, z up, origin on the ground under the
centre of the frame. Reading the list does not import build123d; only Part.build() does.
"""
import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from importlib import import_module

from oniri_gen.robot import SourceError, TbdError

# Groups for "show only this system", in display order
SYSTEMS = {"frame": "Frame", "drive": "Drive", "power": "Power", "compute": "Compute", "sensors": "Sensors", "covers": "Covers"}


@dataclass(frozen=True)
class Box:
    size: tuple[float, float, float]

    @property
    def bounds(self):
        return self.size

    @property
    def volume(self):
        return math.prod(self.size)


@dataclass(frozen=True)
class Cylinder:
    radius: float
    height: float
    axis: str  # "x", "y" or "z"

    @property
    def bounds(self):
        return tuple(self.height if a == self.axis else 2 * self.radius for a in "xyz")

    @property
    def volume(self):
        return math.pi * self.radius**2 * self.height


@dataclass(frozen=True)
class Part:
    id: str  # unique, no "/"
    name: str
    system: str  # a key of SYSTEMS
    primitive: Box | Cylinder
    pos: tuple[float, float, float]  # centre of the primitive, in the robot frame
    mass: float | TbdError  # read mass_kg instead
    mass_status: str  # where its mass comes from, see robot.yaml
    pointer: str  # its block in robot.yaml
    bom: tuple[str, ...]  # bom.csv ids; the first one is the part itself
    status: str  # where its dimensions come from, see robot.yaml
    explode: tuple[float, float, float]  # move by this much in a fully exploded view
    rpy: tuple[float, float, float] = (0.0, 0.0, 0.0)  # roll, pitch, yaw about the fixed axes, as in URDF
    body: str = "base"  # the Body it moves with
    module: str | None = None  # None for the base robot
    solid: bool = True  # False: a mass for the models, with nothing to draw or export
    external: bool = False  # someone else's part: draw its envelope, export no file
    builder: str = "registry:primitive"  # module:function in hardware/cad, see shape()
    cad_files: Mapping[str, str] = field(default_factory=dict, hash=False)  # kind to path under hardware/generated

    @property
    def mass_kg(self):
        if isinstance(self.mass, TbdError):  # only a step that uses the mass needs it to be known
            raise self.mass
        return self.mass

    @property
    def path(self):
        """Its place in the CAD tree."""
        return f"/robot/{self.system}/{self.id}"

    def shape(self, robot):
        """build123d solid centred on the origin, labelled with the part id.

        A builder is called as builder(part, robot). It returns the shape centred on the origin, and the shape's bounding
        box is the primitive's."""
        module, function = self.builder.split(":")
        try:
            builder = getattr(import_module(f"hardware.cad.{module}"), function, None)
        except ModuleNotFoundError as error:
            if not error.name.startswith("hardware"):  # the builder is there, but something it imports is not
                raise
            builder = None
        if builder is None:
            raise NotImplementedError(f"{self.id}: no builder {self.builder} in hardware/cad")
        solid = builder(self, robot)
        solid.label = self.id
        return solid

    def placed(self, shape):
        """The result of shape(), moved to where the part sits on the robot."""
        from build123d import Extrinsic, Location

        solid = Location(self.pos, self.rpy, Extrinsic.XYZ) * shape
        solid.label = self.id
        return solid

    def build(self, robot):
        """build123d solid in the robot frame."""
        return self.placed(self.shape(robot))


@dataclass(frozen=True)
class Body:
    id: str
    parent: str | None  # None for the base
    pos: tuple[float, float, float]  # in the robot frame, at rest
    joint: str | None = None
    axis: tuple[int, int, int] | None = None
    driven: bool = False
    dynamics: str | None = None  # its contact and joint values in robot.yaml


@dataclass(frozen=True)
class Frame:
    sensor: str
    pos: tuple[float, float, float]
    rpy: tuple[float, float, float]
    pointer: str


def primitive(part, robot):
    """The part as its plain primitive, centred on the origin."""
    import build123d

    if isinstance(part.primitive, Box):
        return build123d.Box(*part.primitive.size)
    turn = {"x": (0, 90, 0), "y": (90, 0, 0), "z": (0, 0, 0)}[part.primitive.axis]
    return build123d.Cylinder(part.primitive.radius, part.primitive.height, rotation=turn)


# How far parts move in the exploded view. A part that is not listed moves with its system.
EXPLODE = {
    "frame": (0, 0, 0), "drive": (0, 0, 220), "power": (0, 0, 220), "compute": (0, 0, 220), "sensors": (220, 0, 60), "covers": (0, 0, 520),
    "floor_plate": (0, 0, -60), "battery": (0, 0, 420),
    "lidar_shelf": (60, 0, 0), "lidar_shelf_upright": (60, 0, 0), "camera_shelf_upright": (50, 0, 0), "camera_shelf": (50, 0, 0),
    "lidar_base": (130, 0, 30), "lidar_head": (130, 0, 80), "lidar_plate_printed": (130, 0, 0), "camera_bracket_printed": (130, 0, 30),
    "under_cross_front": (0, 0, -40), "under_cross_rear": (0, 0, -40), "under_cross_middle": (0, 0, -40),
    "wheel_bracket_left": (0, 60, -40), "wheel_bracket_right": (0, -60, -40), "wheel_left": (0, 180, 0), "wheel_right": (0, -180, 0),
    "wheel_clamp_left_upper": (0, 30, -40), "wheel_clamp_left_lower": (0, 30, -40), "wheel_clamp_right_upper": (0, -30, -40), "wheel_clamp_right_lower": (0, -30, -40),
    "caster_pad_left": (0, 0, -40), "caster_pad_right": (0, 0, -40),
    "caster_fork_left": (0, 0, -110), "caster_fork_right": (0, 0, -110),
    "caster_wheel_left": (0, 0, -180), "caster_wheel_right": (0, 0, -180),
}  # fmt: skip

SIDES = ((1, "left"), (-1, "right"))


def parts(robot, config=None):
    """Parts of a configuration (of the base robot without one), in a fixed order."""
    build = _Build(robot)
    build.frame()
    build.drive()
    build.casters()
    build.mounts()
    build.components()
    build.sensors()
    for module in config.modules if config else ():
        build.module(module)
    return list(build.parts.values())


def bodies(robot):
    at = {p.id: p.pos for p in parts(robot)}
    top = _mm(robot.num("/casters/height_m"))
    pivot = _mm(robot.num("/casters/pivot/x_m"))
    out = [Body("base", None, (0.0, 0.0, 0.0))]
    for _, side in SIDES:
        wheel, swivel, caster = f"wheel_{side}", f"caster_swivel_{side}", f"caster_wheel_{side}"
        out += [
            Body(wheel, "base", at[wheel], f"{wheel}_joint", (0, 1, 0), True, "/simulation/wheel"),
            Body(swivel, "base", (pivot, at[caster][1], top), f"{swivel}_joint", (0, 0, 1), False, "/simulation/caster_swivel"),
            Body(caster, swivel, at[caster], f"{caster}_joint", (0, 1, 0), False, "/simulation/caster_wheel"),
        ]
    return out


def sensor_frames(robot):
    build = _Build(robot)
    build.frame()
    build.mounts()
    out = []
    for name in robot.get("/sensors"):
        pointer = f"/sensors/{name}"
        origin, rpy = build.mount_point(pointer)
        offset = _rotate(_mm(robot.vec(f"{pointer}/frame_xyz_m")), rpy)
        out.append(Frame(name, _sum(origin, offset), rpy, pointer))
    return out


def stance(robot):
    """How far the real robot leans, in degrees, nose-up positive: the box underside is caster + pad at the rear and measured above the axle. The
    model keeps the box level at the rear's height."""
    mm = lambda pointer: _mm(robot.num(pointer))  # noqa: E731
    span = mm("/drive/axle_x_m") - mm("/casters/pivot/x_m")
    return math.degrees(math.atan2(mm("/frame/underside_front_m") - _Build(robot).bottom, span))


def slot_miss(robot):
    """Why the axle of a wheel on the floor is not in the slot of the level model, or None. A report, not an error: the real robot leans instead."""
    mm = lambda pointer: _mm(robot.num(pointer))  # noqa: E731
    bracket = "/drive/wheel_bracket"
    radius, slot, drop = mm("/drive/wheel/diameter_m") / 2, _mm(robot.vec(f"{bracket}/slot_m")), mm(f"{bracket}/drop_m")
    tube = _Build(robot).bottom
    below, reach = tube - radius, (drop + slot[1]) / 2  # how far under the box the axle is, and the slot reaches
    if (drop - slot[1]) / 2 <= below <= reach:
        return None
    return f"level at {tube:g}, the axle is {below:g} below the box and the slot ends {reach:g} below it: the slot cannot level the robot"


def plate_miss(robot):
    """The floor plate at the rear, as measured against the model, or None. A cross-check of the rear height: the plate lies on the bottom tubes."""
    mm = lambda pointer: _mm(robot.num(pointer))  # noqa: E731
    box = _Build(robot).bottom
    model, measured = box + mm("/frame/tube_m"), mm("/frame/floor_plate_rear_m")  # the plate's underside, on the tubes
    if abs(model - measured) < 1e-6:
        return None
    return f"rear: floor plate measured {measured:g} off the floor, the model has {model:g} (box underside {box:g} + tube): {abs(measured - model):g} mm not explained"


def _mm(metres):
    """Rounded to a nanometre, so float noise does not reach the generated files."""
    if isinstance(metres, tuple):
        return tuple(_mm(v) for v in metres)
    return round(metres * 1000, 6)


def _sum(*vectors):
    return tuple(round(sum(v), 6) for v in zip(*vectors))


def _rotate(v, rpy):
    """v turned by roll, pitch, yaw about the fixed axes."""
    x, y, z = v
    (sr, cr), (sp, cp), (sy, cy) = ((math.sin(a), math.cos(a)) for a in map(math.radians, rpy))
    y, z = y * cr - z * sr, y * sr + z * cr
    x, z = x * cp + z * sp, z * cp - x * sp
    return x * cy - y * sy, x * sy + y * cy, z


class _Build:
    """Places the parts one group after the other; a mount can only point at a part that is already there."""

    def __init__(self, robot):
        self.robot = robot
        self.parts = {}
        mm = lambda pointer: _mm(robot.num(pointer))  # noqa: E731
        self.mm = mm
        self.length, self.width, self.height = mm("/frame/length_m"), mm("/frame/width_m"), mm("/frame/height_m")
        self.tube = mm("/frame/tube_m")
        self.bottom = mm("/casters/height_m") + mm("/casters/pad/size_m/2")  # underside of the box at the rear, on the pads; modelled level, see stance
        self.top = self.bottom + self.height

    def add(self, id, name, system, primitive, pos, pointer, *, block=None, mass="mass", share=1.0, stl=False, **more):
        """block has its bom, if that is not the pointer itself. mass is the key of its mass, share its fraction of it."""
        if id in self.parts:
            raise ValueError(f"{pointer}: there are two parts called {id}")
        kinds = ("step", "stl") if stl else ("step",)
        ours = more.get("solid", True) and not more.get("external")
        files = {kind: f"parts/{id}.{kind}" for kind in kinds} if ours else {}
        block = block or pointer
        self.parts[id] = Part(
            id, name, system, primitive, _sum(pos), self.mass(f"{pointer}/{mass}", primitive.volume, share),
            self.robot.get(f"{pointer}/{mass}/status"), pointer, tuple(self.robot.get(f"{block}/bom")), self.robot.get(f"{pointer}/status"), EXPLODE.get(id, EXPLODE[system]),
            cad_files=files, **more,
        )  # fmt: skip

    def mass(self, pointer, volume_mm3, share):
        try:
            if "kg" in self.robot.get(pointer):
                return self.robot.num(f"{pointer}/kg") * share
            return self.robot.num(f"{pointer}/density_kg_m3") * volume_mm3 * 1e-9
        except TbdError as error:
            return error

    def mount_point(self, pointer):
        """Origin and rotation of a mount, in the robot frame."""
        parent_id = self.robot.get(f"{pointer}/mount/parent")
        parent = self.parts.get(parent_id)
        if parent is None:
            raise ValueError(f"{pointer}/mount/parent: there is no part {parent_id!r} before this one")
        if any(parent.rpy):
            raise ValueError(f"{pointer}/mount/parent: {parent_id} is tilted, and mounting on a tilted part is not supported")
        top = (0.0, 0.0, parent.primitive.bounds[2] / 2)
        return _sum(parent.pos, top, _mm(self.robot.vec(f"{pointer}/mount/xyz_m"))), self.robot.vec(f"{pointer}/mount/rpy_deg")

    def add_mounted(self, id, name, system, pointer, **more):
        size = _mm(self.robot.vec(f"{pointer}/size_m"))
        origin, rpy = self.mount_point(pointer)
        self.add(id, name, system, Box(size), _sum(origin, _rotate((0, 0, size[2] / 2), rpy)), pointer, rpy=rpy, **more)

    def frame(self):
        L, W, H, T = self.length, self.width, self.height, self.tube
        tubes = []
        for level, z in (("bottom", self.bottom + T / 2), ("top", self.top - T / 2)):
            for s, side in SIDES:
                tubes.append((f"rail_{level}_{side}", f"{level.title()} rail, {side}", (L, T, T), (0, s * (W - T) / 2, z)))
            for s, end in ((1, "front"), (-1, "rear")):
                tubes.append((f"cross_{level}_{end}", f"{level.title()} cross tube, {end}", (T, W - 2 * T, T), (s * (L - T) / 2, 0, z)))
        for sx, end in ((1, "front"), (-1, "rear")):
            for sy, side in SIDES:
                pos = (sx * (L - T) / 2, sy * (W - T) / 2, self.bottom + H / 2)
                tubes.append((f"post_{end}_{side}", f"Corner post, {end} {side}", (T, T, H - 2 * T), pos))
        total = sum(max(size) for _, _, size, _ in tubes)
        for id, name, size, pos in tubes:
            self.add(id, name, "frame", Box(size), pos, "/frame", share=max(size) / total, builder="base:square_tube")
        caps = "/frame/end_caps"
        head, plug = self.mm(f"{caps}/head_m"), self.mm(f"{caps}/plug_m")
        rails = [(id, pos) for id, _, _, pos in tubes if id.startswith("rail_")]  # the only open ends: posts and cross tubes end against the rails
        for id, (_, y, z) in rails:
            for sx, end in ((1, "front"), (-1, "rear")):
                level, side = id.split("_")[1:]
                self.add(f"cap_{level}_{side}_{end}", f"End cap, {level} {side} {end}", "frame", Box((head + plug, T, T)),
                         (sx * (L / 2 + head - (head + plug) / 2), y, z), caps, share=1 / (2 * len(rails)), builder="base:end_cap",
                         rpy=(0, 0, 0 if sx > 0 else 180))  # fmt: skip
        plate = "/frame/floor_plate"
        size = (self.mm(f"{plate}/length_m"), self.mm(f"{plate}/width_m"), self.mm(f"{plate}/thickness_m"))
        self.add("floor_plate", "Floor plate", "frame", Box(size), (0, 0, self.bottom + T + size[2] / 2), plate, builder="base:floor_plate")
        under = "/frame/under_frame"
        long, gap = self.mm(f"{under}/length_m"), self.mm(f"{under}/gap_m")
        middle = self.length / 2 - T - gap - T / 2
        xs = [middle, -middle]  # owner: in the plane of the bottom rectangle, the gap inside each end tube
        crosses = [*zip(xs, ("front", "rear")), (self.mm(f"{under}/middle/x_m"), "middle")]  # owner: the third across the middle, no spacers
        for x, end in crosses:
            self.add(f"under_cross_{end}", f"Inner cross tube, {end}", "frame", Box((T, long, T)), (x, 0, self.bottom + T / 2), under,
                     share=1 / len(crosses), builder="base:square_tube")  # fmt: skip
        spacer = _mm(self.robot.vec(f"{under}/spacer/size_m"))
        for x, end in zip(xs, ("front", "rear")):
            middle = math.copysign(self.length / 2 - T - gap / 2, x)  # in the gap
            places = ((long / 2 - spacer[1] / 2, "left"), (0, "middle"), (spacer[1] / 2 - long / 2, "right"))
            for y, where in places if self.robot.get(f"{under}/spacer/per_cross") == 3 else places[::2]:  # owner's photo: 2, at the ends
                self.add(f"under_spacer_{end}_{where}", f"Spacer, {end} {where}", "frame", Box(spacer), (middle, y, self.bottom + spacer[2] / 2),
                         f"{under}/spacer", block=under)  # fmt: skip

    def drive(self):
        mm = self.mm
        axle, radius, width = mm("/drive/axle_x_m"), mm("/drive/wheel/diameter_m") / 2, mm("/drive/wheel/width_m")
        bracket, clamp = "/drive/wheel_bracket", "/drive/wheel_clamp"
        wide, drop, side_m, thick = (mm(f"{bracket}/{k}_m") for k in ("width", "drop", "side", "thickness"))
        slot = _mm(self.robot.vec(f"{bracket}/slot_m"))
        middle = self.bottom - drop / 2  # owner: welded under the bottom side tube of the box; the slot is centred in the web
        size = _mm(self.robot.vec(f"{clamp}/size_m"))
        for s, side in SIDES:
            y = s * (self.width / 2 + mm("/drive/wheel_gap_m") + width / 2)
            self.add(f"wheel_bracket_{side}", f"Wheel bracket, {side}", "frame", Box((wide, side_m, drop)), (axle, s * (self.width - side_m) / 2, middle),
                     bracket, builder="base:wheel_bracket")  # fmt: skip
            inside = s * (self.width / 2 - thick - size[1] / 2)  # against the inner face of the web
            off = (mm(f"{clamp}/gap_m") + size[2]) / 2  # owner: across the slot, one above the axle and one below, the cable between them
            for sz, end in ((1, "upper"), (-1, "lower")):
                self.add(f"wheel_clamp_{side}_{end}", f"Clamp plate, {side} {end}", "frame", Box(size), (axle, inside, radius + sz * off), clamp,
                         builder="base:wheel_clamp")  # fmt: skip
            self.add(f"wheel_{side}", f"Drive wheel, {side}", "drive", Cylinder(radius, width, "y"), (axle, y, radius),
                     "/drive/wheel", body=f"wheel_{side}")  # fmt: skip

    def casters(self):
        mm = self.mm
        pivot_x, pivot_y, top, trail = (mm(f"/casters/{k}") for k in ("pivot/x_m", "pivot/y_m", "height_m", "fork/trail_m"))
        radius, width = mm("/casters/wheel/diameter_m") / 2, mm("/casters/wheel/width_m")
        fork, pad = (_mm(self.robot.vec(f"/casters/{k}/size_m")) for k in ("fork", "pad"))
        rear, edge = mm("/casters/pad/from_rear_m"), mm("/casters/pad/from_side_m")
        for s, side in SIDES:
            self.add(f"caster_pad_{side}", f"Caster pad, {side}", "frame", Box(pad), (rear - self.length / 2, s * (self.width / 2 - edge), top + pad[2] / 2),
                     "/casters/pad")  # fmt: skip
            self.add(f"caster_fork_{side}", f"Caster fork, {side}", "drive", Box(fork), (pivot_x - trail / 2, s * pivot_y, top - fork[2] / 2),
                     "/casters/fork", block="/casters", body=f"caster_swivel_{side}")  # fmt: skip
            self.add(f"caster_wheel_{side}", f"Caster wheel, {side}", "drive", Cylinder(radius, width, "y"), (pivot_x - trail, s * pivot_y, radius),
                     "/casters/wheel", block="/casters", body=f"caster_wheel_{side}")  # fmt: skip

    def mounts(self):
        front = self.length / 2
        bent = "/mounts/lidar_shelf"
        wide, out, high, thick = (self.mm(f"{bent}/{k}") for k in ("width_m", "out_m", "height_m", "thickness_m"))
        top = self.bottom + self.tube + self.mm("/frame/floor_plate/thickness_m")  # owner: level with the top of the floor plate
        # One bent plate, two boxes: the upright flat on the front face of the front bottom tube, the shelf forward from its top
        self.add("lidar_shelf_upright", "Lidar shelf, upright", "frame", Box((thick, wide, high - thick)), (front + thick / 2, 0, top - thick - (high - thick) / 2), bent)
        self.add("lidar_shelf", "Lidar shelf", "frame", Box((out, wide, thick)), (front + out / 2, 0, top - thick / 2), bent)
        bent = "/mounts/camera_shelf"
        wide, out, drop, thick = (self.mm(f"{bent}/{k}") for k in ("width_m", "out_m", "drop_m", "thickness_m"))
        # One bent plate, two boxes: its flange in the notch of the tube is not modelled
        self.add("camera_shelf_upright", "Camera shelf, upright", "frame", Box((thick, wide, drop - thick)), (front + thick / 2, 0, self.top - (drop - thick) / 2), bent)
        self.add("camera_shelf", "Camera shelf", "frame", Box((out, wide, thick)), (front + out / 2, 0, self.top - drop + thick / 2), bent)
        self.add_mounted("camera_bracket_printed", "Printed camera bracket", "sensors", "/mounts/camera_bracket_printed", external=True,
                         builder="mounts:camera_bracket_printed")  # fmt: skip
        if "lidar_plate_printed" in self.robot.get("/mounts"):  # ours: a file to print
            self.add_mounted("lidar_plate_printed", "Printed lidar plate", "sensors", "/mounts/lidar_plate_printed", stl=True, builder="mounts:lidar_plate_printed")

    def components(self):
        for id, spec in self.robot.get("/components").items():
            self.add_mounted(id, spec["name"], spec["system"], f"/components/{id}", solid=spec.get("solid", True))

    def sensors(self):
        for sensor, spec in self.robot.get("/sensors").items():
            origin, rpy = self.mount_point(f"/sensors/{sensor}")
            for id, housing in spec["housing"].items():
                pointer = f"/sensors/{sensor}/housing/{id}"
                size, (x, y, z) = _mm(self.robot.vec(f"{pointer}/size_m")), _mm(self.robot.vec(f"{pointer}/xyz_m"))
                if housing["shape"] == "cylinder" and size[0] != size[1]:
                    raise ValueError(f"{pointer}/size_m: a cylinder stands on z, so its x and y are equal")
                shape = Box(size) if housing["shape"] == "box" else Cylinder(size[0] / 2, size[2], "z")
                centre = _sum(origin, _rotate((x, y, z + size[2] / 2), rpy))
                self.add(id, housing["name"], "sensors", shape, centre, pointer, block=f"/sensors/{sensor}", rpy=rpy)

    def module(self, module):
        seat = self.robot.get(f"/interfaces/{self.robot.get(f'/modules/{module}/interface')}/seat")
        for id, spec in self.robot.get(f"/modules/{module}/parts").items():
            pointer = f"/modules/{module}/parts/{id}"
            size = _mm(self.robot.vec(f"{pointer}/size_m"))
            z = self.top + size[2] / 2 * {"above": 1, "flush": -1}[seat]
            self.add(id, spec["name"], "covers", Box(size), (0, 0, z), pointer, module=module, builder=f"modules.{module}:{id}")
