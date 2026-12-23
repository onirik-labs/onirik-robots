"""How the robot and the pictures look at a scene: the rays of the lidar, the camera of the robot, and a camera for us."""
import contextlib
import math

import mujoco
import numpy
from oniri_gen import tokens

from .scene import CAMERA, LIDAR

# The rays meet what one can see, and the camera, but not the lidar itself and not the rolling shapes
SEEN = numpy.array([1, 1, 1, 0, 1, 0], dtype=numpy.uint8)
assert (SEEN[CAMERA], SEEN[LIDAR]) == (1, 0)
AHEAD = math.radians(10)  # "straight ahead" is within this angle
DEPTH_MIN, DEPTH_MAX = 0.7, 12.0  # metres: the stereo depth of the camera is not reliable closer, and ends farther away
SHAPES = 20000  # more than a hall with racks has
ROLLING = 3  # group of the shapes that only the physics needs


class Scan:
    """One turn of the lidar: ray 0 points backwards, and the angles go to the left."""

    def __init__(self, sim, rays=None, reach=None):
        model, data, lidar = sim.model, sim.data, sim.subject.lidar
        rays, reach = rays or lidar.rays, reach or lidar.range
        site = model.site("lidar").id
        self.origin, turned = data.site_xpos[site].copy(), data.site_xmat[site].reshape(3, 3)
        self.angle = numpy.linspace(-math.pi, math.pi, rays, endpoint=False)
        self.way = numpy.stack([numpy.cos(self.angle), numpy.sin(self.angle), numpy.zeros(rays)], axis=1) @ turned.T
        self.hit, self.range = numpy.full(rays, -1, dtype=numpy.int32), numpy.zeros(rays)
        mujoco.mj_multiRay(model, data, self.origin, self.way.ravel(), SEEN, 1, -1, self.hit, self.range, None, rays, reach)
        self.hit[(self.range < 0) | (self.range > reach)] = -1
        self.range[self.hit < 0] = numpy.inf
        self.own = (self.hit >= 0) & (model.geom_bodyid[self.hit] != 0)

    @property
    def free(self):
        """Rays that end on something else than the robot."""
        return (self.hit >= 0) & ~self.own

    def ahead(self):
        """The nearest thing straight ahead, or None."""
        ranges = self.range[self.free & (numpy.abs(self.angle) < AHEAD)]
        return float(ranges.min()) if ranges.size else None


def options(hide=()):
    out = mujoco.MjvOption()
    for group in range(6):
        out.geomgroup[group] = group not in (ROLLING, *hide)
    return out


def camera(azimuth, elevation, distance, look):
    out = mujoco.MjvCamera()
    out.azimuth, out.elevation, out.distance = azimuth, elevation, distance
    out.lookat[:] = look
    return out


@contextlib.contextmanager
def renderer(sim, size):
    out = mujoco.Renderer(sim.model, size[1], size[0], max_geom=SHAPES)
    try:
        yield out
    finally:
        out.close()


def draw(out, sim, view, hide=(), rays=None):
    """One picture. rays: None, "hits" for the lidar hits, or "all" with the rays that meet nothing."""
    out.update_scene(sim.data, camera=view, scene_option=options(hide))
    if rays:
        _rays(out.scene, sim, rays == "all")
    return out.render().copy()


def _rays(scene, sim, misses):
    scan = Scan(sim, 360)
    colour = (*tokens.colours()["mark"], 1)
    for way, reach, own in zip(scan.way, scan.range, scan.own):
        hit = numpy.isfinite(reach)
        if own or not (hit or misses):
            continue
        end = scan.origin + way * (reach if hit else 4.0)
        line = _shape(scene, mujoco.mjtGeom.mjGEOM_LINE, (0, 0, 0), (0, 0, 0), (*colour[:3], 0.8 if hit else 0.12))
        mujoco.mjv_connector(line, mujoco.mjtGeom.mjGEOM_LINE, 2.0, scan.origin, end)
        if hit:
            _shape(scene, mujoco.mjtGeom.mjGEOM_SPHERE, (0.025, 0, 0), end, colour)


def _shape(scene, kind, size, pos, rgba):
    shape = scene.geoms[scene.ngeom]
    mujoco.mjv_initGeom(shape, kind, numpy.array(size, float), numpy.array(pos, float), numpy.eye(3).ravel(), numpy.array(rgba, numpy.float32))
    scene.ngeom += 1
    return shape


def through_camera(sim, width, tilt=None, height=None):
    """Colour picture, depth in metres, and the shape in each pixel (-1 for none). tilt and height try another place for the lens."""
    lens, base = sim.subject.camera, sim.data.body("base").xpos
    tilt, height = lens.tilt if tilt is None else tilt, lens.z if height is None else height
    size = width, round(width * math.tan(math.radians(lens.vfov / 2)) / math.tan(math.radians(lens.hfov / 2)))
    way = numpy.array([math.cos(math.radians(tilt)), 0, -math.sin(math.radians(tilt))])
    view = camera(0, -tilt, 0.02, numpy.array([base[0] + lens.x, base[1], height]) + way * 0.02)
    before, sim.model.vis.global_.fovy = sim.model.vis.global_.fovy, lens.vfov
    with renderer(sim, size) as out:
        picture = draw(out, sim, view, hide=[CAMERA])
        out.enable_depth_rendering()
        depth = draw(out, sim, view, hide=[CAMERA])
        out.disable_depth_rendering()
        out.enable_segmentation_rendering()
        shown = draw(out, sim, view, hide=[CAMERA])
    sim.model.vis.global_.fovy = before
    return picture, depth, numpy.where(shown[:, :, 1] == int(mujoco.mjtObj.mjOBJ_GEOM), shown[:, :, 0], -1)


def depth_picture(depth):
    """Near is warm and far is cold. Too close for the camera is dim, and beyond its range black."""
    near = 1 - numpy.clip((depth - 0.5) / 5.5, 0, 1)[..., None]
    stops = numpy.array([[40, 60, 170], [40, 170, 190], [120, 200, 90], [240, 190, 60], [215, 60, 40]], float)
    at = near * (len(stops) - 1)
    low = numpy.minimum(at.astype(int), len(stops) - 2)
    out = stops[low[..., 0]] * (1 - (at - low)) + stops[low[..., 0] + 1] * (at - low)
    out[depth < DEPTH_MIN] *= 0.3
    out[depth > DEPTH_MAX] = 0
    return out.astype(numpy.uint8)
