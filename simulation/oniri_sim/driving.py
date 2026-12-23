"""Tests of how the robot stands, stops, rolls and crosses things. Each takes a subject and returns plain numbers.

The steps are the ones of the v0 simulation, so that its results for revision K5 hold here (simulation/tests/test_k5.py)."""
import math

from .scene import STRIP_AHEAD, STRIP_HALF, Load, Scene
from .sim import Sim

G = 9.81
STILL = 0.02  # m/s: slower counts as standing


def standing(subject, load=None, adjust=None):
    """Weight, balance, and the acceleration that starts to tip it."""
    sim = Sim(subject, Scene(load=load), adjust)
    sim.run(2.0)
    loads = sim.loads()
    x, _, height = sim.data.subtree_com[sim.base]
    x -= sim.data.qpos[0]
    # The casters carry their load at the pivots: the contact point moves around the pivot as they swivel
    share = (x - subject.pivot_x) / (subject.axle_x - subject.pivot_x)
    aside = subject.pivot_y + (subject.wheel_y - subject.pivot_y) * share
    return {
        "mass_kg": sum(loads.values()) / G,
        "drive_share": float(share),
        "wheel_kg": loads["wheel_left"] / G,
        "centre_height_mm": float(height) * 1000,
        "tips_forward": float(G * (subject.axle_x - x) / height),
        "tips_backward": float(G * (x - subject.pivot_x) / height),
        "tips_sideways": float(G * aside / height),
        "side_angle_deg": float(math.degrees(math.atan(aside / height))),
    }


def stop(subject, v=1.0, decel=1.0, power_cut=False, torque=None, load=None, adjust=None):
    """From v to standing. decel 0 orders speed zero at once, so the motors brake with all the torque they may use."""
    sim = Sim(subject, Scene(load=load, torque=torque), adjust)
    sim.run(1.0)
    sim.speed_up(v)
    sim.run(0.5)
    start, since = sim.x, sim.time
    if power_cut:
        sim.power(False)
    elif not decel:
        sim.drive(0)
    pitch = peak = 0.0
    casters, end = math.inf, None
    while sim.time - since < (20.0 if power_cut else 4.0):
        if decel and not power_cut:
            sim.drive(max(0.0, v - decel * (sim.time - since)))
        sim.step()
        loads = sim.loads()
        pitch, peak = max(pitch, abs(sim.pitch())), max(peak, sim.torque())
        casters = min(casters, loads["caster_wheel_left"] + loads["caster_wheel_right"])
        if end is None and sim.speed < STILL:
            end = sim.x
            if power_cut:
                break
    return {"distance_m": (sim.x if end is None else end) - start, "stopped": end is not None, "pitch_deg": pitch, "torque_nm": peak, "casters_n": casters}


def ramp(subject, percent=5.0, powered=True, load=None, adjust=None):
    """Stands still facing up for three seconds. With power it then climbs at 0.5 m/s."""
    sim = Sim(subject, Scene(ramp=percent, load=load), adjust)
    sim.run(1.0)
    sim.power(powered)
    start = sim.x
    sim.run(3.0)
    out = {"rolled_m": start - sim.x}
    if powered:
        out["hold_nm"], peak = sim.torque(), 0.0
        sim.speed_up(0.5, 0.5)
        for _ in range(1500):
            sim.step()
            peak = max(peak, sim.torque())
        out |= {"climb_peak_nm": peak, "climb_nm": sim.torque(), "climb_speed": math.hypot(sim.data.qvel[0], sim.data.qvel[2])}
    return out


def strip(subject, height, v, shift=0.0, torque=None, load=None, adjust=None):
    """Drives over a strip of this height. The highest load on a wheel is one sample of one millisecond, so it depends on where the wheel
    is when it meets the edge: strip_range() says how much."""
    sim = Sim(subject, Scene(strip=height, strip_shift=shift, torque=torque, load=load), adjust)
    sim.run(1.0)
    sim.speed_up(v)
    sim.drive(v)
    force = peak = pitch = 0.0
    since = sim.time
    while sim.time - since < min(8.0, 2.2 / v) and sim.x < 1.8:
        sim.step()
        loads = sim.loads()
        force = max(force, loads["wheel_left"], loads["wheel_right"])
        peak, pitch = max(peak, sim.torque()), max(pitch, abs(sim.pitch()))
    return {"crossed": _over(sim), "peak_n": force, "torque_nm": peak, "pitch_deg": pitch}


def strip_range(subject, height, v, shifts=(-0.2, -0.1, 0.1, 0.2), **more):
    """strip(), with the lowest and the highest peak when the strip lies up to 0.2 mm nearer or farther."""
    first = strip(subject, height, v, **more)
    peaks = [first["peak_n"], *(strip(subject, height, v, shift=mm / 1000, **more)["peak_n"] for mm in shifts)]
    return first | {"peak_low_n": min(peaks), "peak_high_n": max(peaks)}


def crawl(subject, height, v=0.05, torque=None, load=None, adjust=None):
    """Does it get over the strip so slowly that only the motor torque helps?"""
    sim = Sim(subject, Scene(strip=height, torque=torque, load=load), adjust)
    sim.run(1.0)
    sim.speed_up(v, 0.5)
    sim.drive(v)
    since = sim.time
    while sim.time - since < max(25.0, 1.5 / v) and sim.x < 1.8:
        sim.run(0.01)
    return {"crossed": _over(sim)}


def _over(sim):
    """The casters are past the strip too."""
    return bool(sim.x + sim.subject.pivot_x > STRIP_AHEAD + STRIP_HALF + 0.06)


def turn(subject, v, rate, adjust=None):
    """Four seconds of an arc, or of a turn on the spot with v 0."""
    sim = Sim(subject, Scene(), adjust)
    sim.run(1.0)
    if v:
        sim.speed_up(v, 1.0, rate)
    else:
        sim.speed_up(0.001, 0.001)
        for k in range(1, 1001):
            sim.drive(0, rate * k / 1000)
            sim.step()
    roll, lowest = 0.0, math.inf
    sim.drive(v, rate)
    for _ in range(4000):
        sim.step()
        loads = sim.loads()
        roll, lowest = max(roll, abs(sim.roll())), min(lowest, loads["wheel_left"], loads["wheel_right"])
    return {"roll_deg": roll, "lowest_wheel_n": lowest, "rate": float(sim.data.qvel[5])}


def on_top(subject, kg):
    """A load of 300 x 300 x 200 mm in the middle of the top, with the centre of its mass 100 mm above the frame."""
    return Load(kg, 0.0, subject.top_z + 0.10)


# Where a load of 200 x 200 x 100 mm stands: x, and the height of its centre
PLACES = {
    "over the drive axle, high": lambda s: (s.axle_x, s.floor_z + 0.30),
    "low in the middle": lambda s: (0.0, s.floor_z + 0.05),
    "low at the rear": lambda s: (-0.15, s.floor_z + 0.05),
    "on top, in the middle": lambda s: (0.0, s.top_z + 0.06),
}


def at_place(subject, kg, place):
    return Load(kg, *PLACES[place](subject), size=(0.20, 0.20, 0.10))


def loaded(subject, kg, torque, adjust=None):
    """With a load on top, at one torque limit."""
    load = on_top(subject, kg)
    more = {"load": load, "torque": torque, "adjust": adjust}
    stands = standing(subject, load, adjust)
    return {
        "mass_kg": stands["mass_kg"],
        "centre_height_mm": stands["centre_height_mm"],
        "tips_forward": stands["tips_forward"],
        "side_angle_deg": stands["side_angle_deg"],
        "casters_hard_stop_n": stop(subject, decel=0, **more)["casters_n"],
        "casters_brake_n": stop(subject, decel=1.0, **more)["casters_n"],
        "strip_10_slow": strip(subject, 0.010, 0.2, **more)["crossed"],
        "strip_20_slow": (slow := strip(subject, 0.020, 0.2, **more))["crossed"],
        "strip_20_fast": (fast := strip(subject, 0.020, 0.5, **more))["crossed"],
        "peak_20_slow_n": slow["peak_n"],
        "peak_20_fast_n": fast["peak_n"],
        **{f"crawl_{mm}": crawl(subject, mm / 1000, **more)["crossed"] for mm in (10, 15, 20)},
    }


def loaded_at(subject, kg, place, adjust=None):
    """With a load somewhere else, at the torque limit of the robot."""
    load = at_place(subject, kg, place) if kg else None
    more = {"load": load, "adjust": adjust}
    stands, hard, climb = standing(subject, **more), stop(subject, decel=0, **more), ramp(subject, **more)
    return {
        "mass_kg": stands["mass_kg"],
        "drive_share": stands["drive_share"],
        "tips_forward": stands["tips_forward"],
        "side_angle_deg": stands["side_angle_deg"],
        "casters_hard_stop_n": hard["casters_n"],
        "hard_stop_m": hard["distance_m"],
        "casters_brake_n": stop(subject, decel=1.0, **more)["casters_n"],
        "climb_speed": climb["climb_speed"],
        "hold_nm": climb["hold_nm"],
        "strip_20_slow": strip(subject, 0.020, 0.2, **more)["crossed"],
        "crawl_10": crawl(subject, 0.010, 0.1, **more)["crossed"],
        "crawl_20": crawl(subject, 0.020, 0.1, **more)["crossed"],
    }
