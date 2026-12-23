"""Pictures and films of the robot. The views are chosen so that no rack stands in the way."""
import mujoco

from . import sensing, video, warehouse
from .eyes import SHAPES, camera, depth_picture, draw, renderer, through_camera
from .scene import Scene
from .sensing import aisle_frames
from .sim import Sim

STILL, FILM = (1280, 800), (800, 500)  # pixels
HEIGHTS = (0.0, 0.15, 0.30)  # metres that the lens is tried above its place
TILTS = (0, 5, 10)  # degrees down


def _robot(subject, **more):
    sim = Sim(subject, Scene(dark=True, **more))
    sim.run(1.0)
    return sim


def _near(sim, azimuth, elevation, distance, height=0.28, ahead=0.0):
    base = sim.data.body("base").xpos
    return camera(azimuth, elevation, distance, (base[0] + ahead, base[1], base[2] + height))


def _on_strip(subject):
    sim = _robot(subject, strip=0.010)
    sim.speed_up(0.3)
    while sim.x + subject.axle_x < 0.80:
        sim.step()
    return sim


def _hard_stop(subject):
    sim = _robot(subject)
    sim.speed_up(1.0)
    sim.run(0.5)
    sim.drive(0)
    sim.run(0.12)
    return sim


def _in_aisle(subject, name, hall="pallet"):
    return _robot(subject, hall=hall, start=(0.0, warehouse.AISLES[name][0]))


def _above(sim):
    """Straight down, with the tall things hidden."""
    return camera(0, -89.9, 11.0, (2.5, sim.scene.start[1], 0))


# Name to a function that gives a simulation, a view, and how to draw it
STILLS = {
    "corner": lambda s: ((sim := _robot(s)), _near(sim, 142, -22, 1.55), {}),
    "side": lambda s: ((sim := _robot(s)), _near(sim, 90, -6, 1.35, 0.27), {}),
    "front": lambda s: ((sim := _robot(s)), _near(sim, 180, -6, 1.5, 0.27), {}),
    "top": lambda s: ((sim := _robot(s)), _near(sim, 0, -89.9, 1.35, 0.2), {}),
    "wheel": lambda s: ((sim := _robot(s)), _near(sim, 112, -8, 1.1, 0.18), {}),
    "ramp": lambda s: ((sim := _robot(s, ramp=5.0, hall="clear")), _near(sim, 90, -6, 2.1, 0.35), {}),
    "strip": lambda s: ((sim := _on_strip(s)), _near(sim, 100, -10, 1.35, 0.22, 0.15), {}),
    "hard-stop": lambda s: ((sim := _hard_stop(s)), _near(sim, 90, -4, 1.5), {}),
    "hall": lambda s: (_in_aisle(s, "3.0 m"), camera(0, -32, 14.0, (5.5, 2.45, 0.5)), {}),
    "scan-3.0": lambda s: ((sim := _in_aisle(s, "3.0 m")), _above(sim), {"hide": [warehouse.TALL], "rays": "hits"}),
    "scan-1.8": lambda s: ((sim := _in_aisle(s, "1.8 m")), _above(sim), {"hide": [warehouse.TALL], "rays": "hits"}),
    "pallet-3.0": lambda s: (_in_aisle(s, "3.0 m"), camera(-18, -14, 3.6, (1.6, 0, 0.25)), {"rays": "all"}),
    "pallet-1.8": lambda s: (_in_aisle(s, "1.8 m"), camera(0, -24, 5.0, (1.2, 4.9, 0.3)), {"rays": "all"}),
}


def still(subject, name):
    sim, view, how = STILLS[name](subject)
    with renderer(sim, STILL) as out:
        return draw(out, sim, view, **how)


# ---- what the sensors see, in the light hall that they get


def through(subject, height, tilt):
    """The camera picture in the 3.0 m aisle, with the lens this much higher and tilted this much down."""
    sim = Sim(subject, Scene(hall="pallet"))
    sim.run(0.5)
    return through_camera(sim, sensing.PICTURE, tilt, subject.camera.z + height)[0]


def obstacle(subject, distance):
    """The camera picture of the person and the pallet jack, and its depth."""
    kept = []
    sensing.obstacles(subject, distance, keep=lambda picture, depth, sim: kept.extend((picture, depth_picture(depth))))
    return kept


# ---- films


def film(stem, sim, orders, view, seconds, fps=30):
    """orders(t) gives the command at every step. view(t) gives the camera at every frame."""
    start, steps = sim.time, round(1 / fps / sim.dt)

    def frames():
        with renderer(sim, FILM) as out:
            for _ in range(round(seconds * fps)):
                for _ in range(steps):
                    orders(sim.time - start)
                    sim.step()
                yield draw(out, sim, view(sim.time - start))

    return video.write(stem, frames(), fps)


def _turntable(s, stem):
    sim = _robot(s)
    return film(stem, sim, lambda t: sim.drive(0), lambda t: _near(sim, 142 + 45 * t, -22, 1.6), 8)


def _drive_and_brake(s, stem):
    sim = _robot(s)
    return film(stem, sim, lambda t: sim.drive(min(t, 1.0) if t < 3 else max(0.0, 1.0 - (t - 3))), lambda t: _near(sim, 90, -12, 1.9), 5.5)


def _turn(s, stem):
    sim = _robot(s)
    view = _near(sim, 0, -50, 3.4)
    return film(stem, sim, lambda t: sim.drive(min(t, 0.5), min(t, 1.0)) if t < 5 else sim.drive(0, 1.5), lambda t: view, 9)


def _strip(s, stem):
    sim = _robot(s, strip=0.010)
    return film(stem, sim, lambda t: sim.drive(min(t, 0.3)), lambda t: _near(sim, 100, -12, 2.0), 6)


def _ramp_power_off(s, stem):
    sim = _robot(s, ramp=5.0, hall="clear")

    def orders(t):
        if t < 3:
            sim.drive(min(0.4 * t, 0.4) if t < 1.5 else 0.0)
        elif sim.powered:
            sim.power(False)

    side = sim.data.body("base").xpos[1]

    def view(t):
        at = _near(sim, 90, -6, 2.1, 0.30)
        at.lookat[1] = side  # it drifts to the side when it rolls back, and the picture should not
        return at

    return film(stem, sim, orders, view, 7)


def _hard_stop_film(s, stem):
    """At a quarter of the speed."""
    sim = _robot(s)
    frames, fps = 2.4 * 120, 30
    start = sim.time

    def pictures():
        with renderer(sim, FILM) as out:
            for _ in range(round(frames)):
                for _ in range(round(1 / 120 / sim.dt)):
                    t = sim.time - start
                    sim.drive(min(t, 1.0) if t < 1.6 else 0.0)
                    sim.step()
                yield draw(out, sim, _near(sim, 90, -3, 2.1))

    return video.write(stem, pictures(), fps)


def _aisle(name, azimuth, seconds, spin):
    def make(s, stem):
        def pictures():
            out = None
            for sim in aisle_frames(s, name, seconds, {}, spin, dark=True):
                out = out or mujoco.Renderer(sim.model, FILM[1], FILM[0], max_geom=SHAPES)
                x, y, _ = sim.data.body("base").xpos
                yield draw(out, sim, camera(azimuth, -34, 5.0, (x + 1.0, y, 0.4)), rays="all")
            out.close()

        return video.write(stem, pictures(), 30)

    return make


FILMS = {
    "turntable": _turntable,
    "drive-and-brake": _drive_and_brake,
    "turn": _turn,
    "strip": _strip,
    "ramp-power-off": _ramp_power_off,
    "hard-stop": _hard_stop_film,
    "aisle-3.0": _aisle("3.0 m", -12, 9, False),
    "aisle-1.8": _aisle("1.8 m", 0, 13, True),
}
