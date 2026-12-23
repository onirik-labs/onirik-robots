"""What the lidar and the camera see. Distances are ideal: a real camera is noisier on thin forks and on dark cloth."""
import math

import numpy

from . import warehouse
from .eyes import AHEAD, DEPTH_MAX, DEPTH_MIN, Scan, through_camera
from .scene import Scene
from .sim import Sim


def lidar(subject, adjust=None):
    """Height of the scan plane, and how much of the turn the robot itself does not block."""
    sim = Sim(subject, Scene(hall="pallet"), adjust)
    sim.run(1.0)
    return {"plane_m": float(sim.data.site("lidar").xpos[2]), "field_deg": 360 * float((~Scan(sim, 1440, 1.0).own).sum()) / 1440}


def aisle(subject, name, adjust=None):
    """What the lidar returns in an aisle with a pallet in the way, and the room there is to turn."""
    middle, width = warehouse.AISLES[name]
    sims = {}
    for hall in ("pallet", "loaded"):
        sims[hall] = Sim(subject, Scene(hall=hall, start=(0.0, middle)), adjust)
        sims[hall].run(1.0)
    sim, scan = sims["pallet"], Scan(sims["pallet"])
    side = scan.range[scan.free & (numpy.abs(numpy.abs(scan.angle) - math.pi / 2) <= AHEAD)]
    hits = {"upright": 0, "pallet": 0, "load": 0, "other": 0}
    for geom in scan.hit[scan.free]:
        label = sim.model.geom(int(geom)).name
        kind = "upright" if label.startswith("upright") else "load" if "load" in label else "pallet" if sim.model.geom_group[geom] == warehouse.LOW else "other"
        hits[kind] += 1
    bare = scan.ahead()
    return {
        "bare_pallet_m": bare,
        "bare_pallet_seen": bare is not None and bare < warehouse.PALLET_X,
        "loaded_pallet_m": Scan(sims["loaded"]).ahead(),
        "over_pallet_mm": float(sim.data.site("lidar").xpos[2] - warehouse.PALLET_H) * 1000,
        "side_m": float(side.min()) if side.size else None,
        "hits": hits | {"robot": int(scan.own.sum()), "nothing": int((scan.hit < 0).sum())},
        "turn_room_m": width / 2 - subject.turn_radius,
        "stop_room_m": width / 2 - subject.half_width - BESIDE,
    }


BESIDE = 0.10  # the robot stops for what is ahead within its own width and this much on each side
SAFE_STOP = 0.9  # it plans to stand this far from what is ahead of the lidar


def clear_ahead(sim):
    """Distance from the lidar to the nearest thing that the robot would drive into."""
    scan = Scan(sim, 180, 6.0)
    with numpy.errstate(invalid="ignore"):  # a ray that meets nothing is infinitely long
        forward, aside = scan.range * numpy.cos(scan.angle), scan.range * numpy.sin(scan.angle)
        ahead = scan.free & (forward > 0) & (numpy.abs(aside) <= sim.subject.half_width + BESIDE)
    return float(forward[ahead].min()) if ahead.any() else math.inf


def aisle_run(subject, name, seconds, adjust=None):
    """Drives along an aisle until the lidar sees the loaded pallet, and stops with 1 m/s2."""
    found = {"gap_m": None}
    for _ in aisle_frames(subject, name, seconds, found=found, adjust=adjust):
        pass
    return found


def aisle_frames(subject, name, seconds, found, spin=False, v=0.6, adjust=None, dark=False):
    """The run of aisle_run(), 30 times a second. With spin it turns around afterwards. found gets the distance that is left."""
    sim = Sim(subject, Scene(hall="loaded", start=(-2.0, warehouse.AISLES[name][0]), dark=dark), adjust)
    sim.run(0.5)
    speed, stopped, turn_at, heading = 0.0, False, math.inf, None
    for _ in range(30 * seconds):
        ahead = clear_ahead(sim)
        goal = v if ahead > SAFE_STOP + v**2 / 2 and not stopped else 0.0
        for _ in range(round(1 / 30 / sim.dt)):
            speed = min(goal, speed + sim.dt) if goal > speed else max(goal, speed - sim.dt)
            rate = 0.0
            if spin and sim.time > turn_at:
                heading = sim.heading() if heading is None else heading
                left = math.pi - ((sim.heading() - heading + math.pi / 2) % (2 * math.pi) - math.pi / 2)
                rate = min(1.0, max(0.0, 2.0 * left)) if left > 0.01 else 0.0
            sim.drive(speed, rate)
            sim.step()
        if goal == 0 and not stopped and sim.speed < 0.01:
            found["gap_m"], stopped, turn_at = ahead, True, sim.time + 0.5
        yield sim


# The person and the tips of the forks, metres ahead of the lens; the person stands to the left, the pallet jack to the right
DISTANCES = {"far": (2.0, 1.5), "middle": (1.0, 0.8), "near": (0.55, 0.45)}
PERSON_Y, JACK_Y = 0.45, -0.55
PICTURE = 900  # pixels across


def obstacles(subject, distance, adjust=None, keep=None):
    """A person and a pallet jack with its forks down. keep gets the camera picture, its depth and the simulation."""
    far, forks = DISTANCES[distance]
    lens = subject.camera.x
    things = (lambda spec: warehouse.person(spec, lens + far, PERSON_Y), lambda spec: warehouse.pallet_jack(spec, lens + forks, JACK_Y))
    sim = Sim(subject, Scene(hall="clear", things=things), adjust)
    sim.run(0.5)
    picture, depth, shown = through_camera(sim, PICTURE)
    scan = Scan(sim)
    out = {"person_m": far, "forks_m": forks}
    names = [sim.model.geom(i).name for i in range(sim.model.ngeom)]
    for thing, prefix in (("person", "person_"), ("forks", "fork_"), ("jack", "jack_")):
        ids = [i for i, name in enumerate(names) if name.startswith(prefix)]
        seen = numpy.isin(shown, ids)
        good = seen & (depth >= DEPTH_MIN) & (depth <= DEPTH_MAX)
        hits = numpy.isin(scan.hit, ids) & scan.free
        out[thing] = {
            "camera_pixels": int(seen.sum()),
            "camera_good_pixels": int(good.sum()),
            "camera_m": float(depth[good].min()) if good.any() else None,
            "lidar_hits": int(hits.sum()),
            "lidar_m": float(scan.range[hits].min()) if hits.any() else None,
        }
    if keep:
        keep(picture, depth, sim)
    return out


def view(subject, tilt, height=None):
    """What a lens at this height and tilt has in its picture, from the geometry alone."""
    height, half = height or subject.camera.z, subject.camera.vfov / 2
    return {
        "height_m": height,
        "tilt_deg": tilt,
        "floor_from_m": height / math.tan(math.radians(tilt + half)),
        "middle_on_floor_m": height / math.tan(math.radians(tilt)) if tilt > 0 else None,
        "above_horizon": (half - tilt) / (2 * half),
    }
