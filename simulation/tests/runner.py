"""Runs the tests of k5.py and k6_1.py: one test, on one robot, in one mode; and how far a result is from what is expected."""
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import k5

import oniri_sim  # noqa: F401  puts tools/ on the path
from oniri_sim import driving, sensing, subject

FROZEN = Path(__file__).parent / "k5"


def k5_robot():
    """Revision K5 as the generators of its own commit made it. Today's generators cannot read its robot.yaml any more: k5/README.md."""
    fields = json.loads((FROZEN / "subject.json").read_text())
    return subject.Subject(
        **fields | {"systems": tuple(map(tuple, fields["systems"])), "lidar": subject.Lidar(**fields["lidar"] | {"housing": tuple(fields["lidar"]["housing"])}),
                    "camera": subject.Camera(**fields["camera"] | {"housing": tuple(fields["camera"]["housing"])})},  # fmt: skip
        mjcf=(FROZEN / "v0.xml").read_text(),
    )


ROBOTS = {"K5": k5_robot, "K6.1": subject.load}
MODES = {"same shapes": (k5.v0_shapes, k5.v0_camera), "as described": (None, None)}


def run(job):
    """One test in one mode, in a process of its own."""
    revision, name, mode = job
    robot, (adjust, camera) = ROBOTS[revision](), MODES[mode]
    if camera:
        robot = camera(robot)
    first, _, rest = name.partition(" ")
    if name in SIMPLE:
        return SIMPLE[name](robot, adjust)
    if first == "strip":
        mm, _, v = rest.split()
        return driving.strip(robot, int(mm) / 1000, float(v), adjust=adjust)
    if first == "load":
        kg, _, torque = rest.split()
        return driving.loaded(robot, float(kg), float(torque), adjust=adjust)
    if first.isdigit():
        return driving.loaded_at(robot, float(first), rest.removeprefix("kg "), adjust=adjust)
    if first == "aisle":
        return sensing.aisle(robot, rest, adjust=adjust)
    return sensing.obstacles(robot, name, adjust=adjust)


SIMPLE = {
    "standing": lambda r, a: driving.standing(r, adjust=a),
    "brake 1 from 0.5": lambda r, a: driving.stop(r, v=0.5, adjust=a),
    "brake 1": lambda r, a: driving.stop(r, adjust=a),
    "brake 2": lambda r, a: driving.stop(r, decel=2.0, adjust=a),
    "hard stop": lambda r, a: driving.stop(r, decel=0, adjust=a),
    **{f"hard stop at {t}": lambda r, a, t=t: driving.stop(r, decel=0, torque=t, adjust=a) for t in (7, 6, 5)},
    "power cut from 0.5": lambda r, a: driving.stop(r, v=0.5, power_cut=True, adjust=a),
    "power cut": lambda r, a: driving.stop(r, power_cut=True, adjust=a),
    "ramp": lambda r, a: driving.ramp(r, adjust=a),
    "ramp without power": lambda r, a: driving.ramp(r, powered=False, adjust=a),
    "turn on the spot": lambda r, a: driving.turn(r, 0.0, 2.0, adjust=a),
    "arc": lambda r, a: driving.turn(r, 1.0, 1.5, adjust=a),
    "lidar": lambda r, a: sensing.lidar(r, adjust=a),
    "run 3.0 m": lambda r, a: sensing.aisle_run(r, "3.0 m", 9, adjust=a),
    "run 1.8 m": lambda r, a: sensing.aisle_run(r, "1.8 m", 9, adjust=a),
}


def results(revision, rows, modes):
    """Every test is run once. Two at a time, so that a laptop stays usable."""
    jobs = list(dict.fromkeys((revision, row.test, mode) for mode in modes for row in rows))
    with ProcessPoolExecutor(int(os.environ.get("SIM_JOBS", 2))) as pool:
        return {job[1:]: value for job, value in zip(jobs, pool.map(run, jobs))}


def miss(value, want, tolerance):
    """How far a result is from what is expected, or None if it is near enough."""
    if isinstance(tolerance, tuple):
        low, high = tolerance
        return None if low <= value <= high else f"{value:.4f} is not from {low:.4f} to {high:.4f}"
    if isinstance(want, dict):
        return next((f"{key}: {why}" for key in want if (why := miss(value[key], want[key], tolerance))), None)
    if want is None or isinstance(want, bool):
        return None if value is want else f"{value}, expected {want}"
    if value is not None and abs(value - want) <= tolerance:
        return None
    return f"{value}, expected {want} +- {tolerance}"


def pick(results, row, mode):
    value = results[row.test, mode]
    for key in row.key.split("/"):
        value = value[key]
    return value
