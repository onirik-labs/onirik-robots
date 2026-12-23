"""Simulation of the robot that hardware/robot.yaml describes, in MuJoCo.

    subject.py    the robot: the generated model of a configuration, and the few sizes a test needs
    scene.py      what is around it: floor, strip, ramp, load, warehouse, person, pallet jack
    sim.py        one run: drive, cut the power, read the loads on the wheels
    driving.py    the tests, each a function of a subject that returns numbers
    sensing.py    what the lidar and the camera see
    eyes.py       the rays of the lidar, the camera of the robot, and a camera for us
    pictures.py   pictures and films
    video.py      the encoder of the films
    catalog.py    which tests make a build pack, and the cache of their results

Lengths are metres here, as in MuJoCo; the part list in hardware/cad/registry.py has millimetres."""
import ctypes.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# The generators are scripts' modules in tools/, not an installed package
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

# MuJoCo reads this when it is first imported, and stops if the library is missing. No window is needed: EGL uses the graphics card, or Mesa without
# one. Where neither is there, the numbers still work and the pictures do not
if sys.platform == "linux" and ctypes.util.find_library("EGL"):
    os.environ.setdefault("MUJOCO_GL", "egl")
