"""Every test, picture and film of a build pack, by name, and the cache of their results.

A result is kept under a hash of the robot, the name of the test and the code of this package. So the same robot is not simulated again, and
a change of a price, or a test run on another day, costs nothing."""
import functools
import hashlib
import json
import os
import shutil
import tempfile
from importlib.metadata import version
from pathlib import Path

from PIL import Image

from . import ROOT, driving, pictures, sensing, video, warehouse

LOADS = (10, 20, 30, 40)  # kg
PLACED = 20  # kg, for the load in different places
STRIPS = (10, 15, 20)  # mm
SPEEDS = (0.2, 0.5)  # m/s
STOPS = (0.5, 1.0)  # m/s


def torques(subject):
    """Limits in N m: two lower ones, and the one of the robot."""
    return sorted({5.0, 6.0, subject.torque_limit})


def numbers(subject):
    """Name to a function without arguments that returns numbers."""
    d, s = driving, functools.partial
    out = {"standing": s(d.standing, subject), "lidar": s(sensing.lidar, subject)}
    for v in STOPS:
        out[f"brake 1 from {v}"] = s(d.stop, subject, v=v)
        out[f"brake 2 from {v}"] = s(d.stop, subject, v=v, decel=2.0)
        out[f"hard stop from {v}"] = s(d.stop, subject, v=v, decel=0)
        out[f"power cut from {v}"] = s(d.stop, subject, v=v, power_cut=True)
    out |= {"ramp": s(d.ramp, subject), "ramp without power": s(d.ramp, subject, powered=False)}
    out |= {f"strip {mm} at {v}": s(d.strip_range, subject, mm / 1000, v) for mm in STRIPS for v in SPEEDS}
    out |= {f"crawl {mm}": s(d.crawl, subject, mm / 1000) for mm in STRIPS}
    out |= {"turn on the spot": s(d.turn, subject, 0.0, 2.0), "arc": s(d.turn, subject, 1.0, 1.5)}
    out |= {f"load {kg} at {torque:g}": s(d.loaded, subject, kg, torque) for kg in LOADS for torque in torques(subject)}
    out |= {f"place {place}": s(d.loaded_at, subject, PLACED, place) for place in d.PLACES}
    out |= {f"aisle {name}": s(sensing.aisle, subject, name) for name in warehouse.AISLES}
    out |= {f"run {name}": s(sensing.aisle_run, subject, name, 9) for name in warehouse.AISLES}
    out |= {f"obstacles {distance}": s(sensing.obstacles, subject, distance) for distance in sensing.DISTANCES}
    out |= {f"view {height:.2f} {tilt}": s(sensing.view, subject, tilt, subject.camera.z + height) for height in pictures.HEIGHTS for tilt in pictures.TILTS}
    return out


def media(subject):
    """Name to a function that gets a path without a suffix, writes one or more files there, and returns them."""
    s = functools.partial
    out = {f"still {name}": s(_still, subject, name) for name in pictures.STILLS}
    out |= {f"camera {height:.2f} {tilt}": s(_camera, subject, height, tilt) for height in pictures.HEIGHTS for tilt in pictures.TILTS}
    out |= {f"seen {distance}": s(_seen, subject, distance) for distance in sensing.DISTANCES}
    return out | {f"film {name}": s(make, subject) for name, make in pictures.FILMS.items()}


def _save(picture, stem):
    file = stem.with_suffix(".webp")
    Image.fromarray(picture).save(file, quality=80, method=4)
    return file


def _still(subject, name, stem):
    return [_save(pictures.still(subject, name), stem)]


def _camera(subject, height, tilt, stem):
    return [_save(pictures.through(subject, height, tilt), stem)]


def _seen(subject, distance, stem):
    colour, depth = pictures.obstacle(subject, distance)
    return [_save(colour, stem), _save(depth, stem.with_name(f"{stem.name}-depth"))]


@functools.cache
def _code():
    """Changes when anything that can change a result does, apart from the robot."""
    here = Path(__file__).parent
    files = [*sorted(here.glob("*.py")), *sorted(p for p in (ROOT / "simulation/assets").rglob("*") if p.is_file()), ROOT / "docs/src/styles/tokens.css"]
    total = hashlib.sha256(f"{version('mujoco')} {version('numpy')}".encode())
    for file in files:
        total.update(file.name.encode() + b"\0" + hashlib.sha256(file.read_bytes()).digest())
    return total.hexdigest()


def key(subject, name):
    extra = video.encoder() if name.startswith("film ") else ""
    return hashlib.sha256("\0".join((_code(), repr(subject), name, extra)).encode()).hexdigest()[:24]


def cached(subject, name, cache):
    """The numbers of a test, or the files of a picture or film; None if it has not been made yet."""
    folder = Path(cache) / key(subject, name)
    try:
        found = json.loads((folder / "result.json").read_text())
    except (OSError, ValueError):
        return None
    return found["numbers"] if "numbers" in found else [folder / file for file in found["files"]]


def run(subject, name, cache):
    """The same, and makes it if it is missing. The folder appears when it is complete, so a stopped run leaves nothing half done."""
    if (found := cached(subject, name, cache)) is not None:
        return found
    folder = Path(cache) / key(subject, name)
    folder.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="making-", dir=cache))
    try:
        if name in (tests := numbers(subject)):
            result = {"test": name, "numbers": tests[name]()}
        else:
            # The folder is made first: an encoder writes the file itself. It may add a suffix, so the functions say the names
            files = media(subject)[name](work / name.partition(" ")[2].replace(" ", "-").replace(".", "_"))
            result = {"test": name, "files": [Path(f).name for f in (files if isinstance(files, list) else [files])]}
        (work / "result.json").write_text(json.dumps(result))
        shutil.rmtree(folder, ignore_errors=True)
        os.replace(work, folder)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return cached(subject, name, cache)
