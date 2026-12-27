"""The simulation of revision K6.1, the chassis as built: the baseline that a later change of the robot or of the simulation is compared with.

The tests and their keys are those of k5.py, on the robot as described (no "same shapes" mode: there is no other program to match). The numbers
are this simulation's own, from `python simulation/tests/measure.py`, so they say what K6.1 does and not whether that is right. They were
compared with predictions made by hand before the first run (2026-12-14), and each miss was explained.

The wheels as measured (2026-12-26) moved the side tipping (10.30 to 10.00 m/s2) and the side angle (46.4 to 45.6 degrees) as predicted, and nothing
of braking, climbing and turning. Two misses. Some highest peaks at 0.2 m/s are 1.3 to 3.6 times as high: single steps of the solver, which come back every
0.2 mm of the strip's place, the way of one step; the middle one of 13 peaks moved by 0.5 % at most. And 10 kg low in the middle no longer crawls
over 20 mm: it needs between 8.0 and 8.2 N m, where it needed between 7.8 and 8.0, and the limit is 8.

The battery at the back (2026-12-27) moved the centre of mass 29 mm back and 4 mm to the left. Predicted by hand and found: tipping forward 6.49 to 7.80 m/s2,
backward 11.96 to 10.65; the casters keep 22 N more when it brakes (24.5 predicted); 88 N on the lowest wheel in a turn on the spot (101 before, 91 predicted).
Two misses. "standing" takes the robot as symmetric, so its side values (9.68 m/s2, 44.6 degrees) do not have the 4 mm: to the left it is 9.50 and 44.1.
With 20 to 40 kg high over the drive axle a hard stop is 20 to 32 % longer: before, the robot tipped forward in that stop, and now the motors' limit of 8 N m
sets the distance. The strips that a load just crosses or just does not cross changed both ways, as less weight is on the drive wheels and more on the casters.

The tolerances were fixed before the first run: each is k5.py's "as described" tolerance of the same test and key. Two follow the number:
  the highest load on a wheel   the range of seven peaks with the strip moved by -0.3 to 0.3 mm on this robot (PEAKS), give or take 5 %
  pixels of the camera          2 % of the count here, at least 2
  casters on a hard stop        1.5 N, as at 7, 6 and 5 N m: k5's 0.001 N was for casters lifted off (0 N); here they stay down (owner, 2026-12-14)
A miss needs an explanation; do not move a number or a tolerance to make it pass. A change of the robot gives a new baseline, in a file of its own.
"""
from dataclasses import dataclass

import k5

DESCRIBED = {(row.test, row.key): row.described for row in [*k5.expected(), *k5.seen()]}


@dataclass(frozen=True)
class Expected:
    test: str
    key: str
    value: object
    tolerance: float | tuple[float, float] | None  # the range it must be in; None: not compared


def expected():
    for test, values in RESULTS.items():
        for key, value in values.items():
            yield Expected(test, key, value, _tolerance(test, key, value))


def _tolerance(test, key, value):
    first, _, rest = test.partition(" ")
    if key == "peak_n":  # strip <mm> at <v>
        mm, _, v = rest.split()
        return k5.within(*PEAKS[f"strip {mm} at {v}"])
    if key.startswith("peak_"):  # load <kg> at <torque>
        kg, _, torque = rest.split()
        return k5.within(*PEAKS[f"load {kg} at {0.2 if 'slow' in key else 0.5}"]) if torque == "8" else None
    if key.endswith("_pixels"):
        return max(2, 0.02 * value)
    if (test, key) == ("hard stop", "casters_n"):
        return DESCRIBED["hard stop at 7", key]
    return DESCRIBED[test, key]


# Lowest and highest peak in newtons, from seven runs with the strip moved by -0.3, -0.2 ... 0.3 mm (measure.py). Loads at 8 N m over 20 mm
PEAKS = {  # fmt: skip
    "strip 10 at 0.2": (245.82, 247.94),
    "strip 10 at 0.5": (457.26, 2311.12),
    "strip 15 at 0.2": (286.87, 342.87),
    "strip 15 at 0.5": (543.2, 668.18),
    "strip 20 at 0.2": (318.44, 368.63),
    "strip 20 at 0.5": (614.43, 757.11),
    "load 10 at 0.2": (444.1, 1286.93),
    "load 10 at 0.5": (821.93, 1105.95),
    "load 20 at 0.2": (555.01, 556.04),
    "load 20 at 0.5": (969.82, 1342.13),
    "load 30 at 0.2": (564.34, 741.11),
    "load 30 at 0.5": (1106.37, 3771.05),
    "load 40 at 0.2": (628.15, 840.51),
    "load 40 at 0.5": (1488.01, 1713.2),
}

# What this simulation gives for K6.1 with the battery at the back (2026-12-27), and with the wheels as measured on 2026-12-26 (555 over them, 509 between their middles),
# rounded to 4 decimals (measure.py)
RESULTS = {  # fmt: skip
    "standing": {"mass_kg": 35.2351, "drive_share": 0.5772, "wheel_kg": 11.0631, "centre_height_mm": 215.2722, "tips_forward": 7.8026,
        "tips_backward": 10.6533, "tips_sideways": 9.6807, "side_angle_deg": 44.6198},
    "brake 1 from 0.5": {"distance_m": 0.1184},
    "brake 1": {"distance_m": 0.4858, "torque_nm": 2.4845, "casters_n": 106.3759, "pitch_deg": 0.0429},
    "brake 2": {"distance_m": 0.2373, "torque_nm": 5.2998, "casters_n": 79.3323, "pitch_deg": 0.0457},
    "hard stop": {"distance_m": 0.1013, "torque_nm": 8.0, "casters_n": 44.8846, "pitch_deg": 0.0446},
    "hard stop at 7": {"distance_m": 0.1154, "casters_n": 55.4257},
    "hard stop at 6": {"distance_m": 0.1339, "casters_n": 65.9962},
    "hard stop at 5": {"distance_m": 0.1594, "casters_n": 76.5999},
    "power cut from 0.5": {"distance_m": 1.007, "stopped": True},
    "power cut": {"distance_m": 3.1676, "stopped": True},
    "ramp": {"rolled_m": 0.0088, "hold_nm": 0.6361, "climb_peak_nm": 1.8896, "climb_nm": 1.0287, "climb_speed": 0.4945},
    "ramp without power": {"rolled_m": 1.2558},
    "strip 10 at 0.2": {"crossed": True, "peak_n": 247.9207},
    "strip 10 at 0.5": {"crossed": True, "peak_n": 457.2583},
    "strip 15 at 0.2": {"crossed": True, "peak_n": 286.9019},
    "strip 15 at 0.5": {"crossed": True, "peak_n": 668.1823},
    "strip 20 at 0.2": {"crossed": True, "peak_n": 318.4717},
    "strip 20 at 0.5": {"crossed": True, "peak_n": 617.0451, "pitch_deg": 2.6902, "torque_nm": 8.0},
    "turn on the spot": {"lowest_wheel_n": 88.2004, "rate": 1.9911, "roll_deg": 0.0026},
    "arc": {"lowest_wheel_n": 75.1708, "rate": 1.5193, "roll_deg": 0.0116},
    "load 10 at 5": {"mass_kg": 45.2351, "centre_height_mm": 295.7742, "tips_forward": 5.6009, "side_angle_deg": 35.7609,
        "casters_hard_stop_n": 89.6926, "casters_brake_n": 124.379, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 415.7123, "peak_20_fast_n": 817.9702, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "load 20 at 5": {"mass_kg": 55.2351, "centre_height_mm": 347.1075, "tips_forward": 4.7306, "side_angle_deg": 31.5803,
        "casters_hard_stop_n": 110.3559, "casters_brake_n": 143.5466, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 499.3717, "peak_20_fast_n": 1190.6057, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "load 30 at 5": {"mass_kg": 65.2351, "centre_height_mm": 382.69, "tips_forward": 4.2648, "side_angle_deg": 29.1712,
        "casters_hard_stop_n": 135.338, "casters_brake_n": 163.4698, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 564.3939, "peak_20_fast_n": 1318.8244, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "load 40 at 5": {"mass_kg": 75.2351, "centre_height_mm": 408.8021, "tips_forward": 3.975, "side_angle_deg": 27.6096,
        "casters_hard_stop_n": 163.0254, "casters_brake_n": 183.9492, "strip_10_slow": False, "strip_20_slow": False, "strip_20_fast": False,
        "peak_20_slow_n": 840.4291, "peak_20_fast_n": 1713.1993, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "load 10 at 6": {"mass_kg": 45.2351, "centre_height_mm": 295.7742, "tips_forward": 5.6009, "side_angle_deg": 35.7609,
        "casters_hard_stop_n": 74.892, "casters_brake_n": 124.379, "strip_10_slow": True, "strip_20_slow": True, "strip_20_fast": True,
        "peak_20_slow_n": 450.2732, "peak_20_fast_n": 817.9702, "crawl_10": True, "crawl_15": False, "crawl_20": False},
    "load 20 at 6": {"mass_kg": 55.2351, "centre_height_mm": 347.1075, "tips_forward": 4.7306, "side_angle_deg": 31.5803,
        "casters_hard_stop_n": 92.768, "casters_brake_n": 143.5466, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 499.3717, "peak_20_fast_n": 969.8243, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "load 30 at 6": {"mass_kg": 65.2351, "centre_height_mm": 382.69, "tips_forward": 4.2648, "side_angle_deg": 29.1712,
        "casters_hard_stop_n": 115.737, "casters_brake_n": 163.4698, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 564.3939, "peak_20_fast_n": 1360.1795, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "load 40 at 6": {"mass_kg": 75.2351, "centre_height_mm": 408.8021, "tips_forward": 3.975, "side_angle_deg": 27.6096,
        "casters_hard_stop_n": 141.8888, "casters_brake_n": 183.9492, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 840.4291, "peak_20_fast_n": 1713.1993, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "load 10 at 8": {"mass_kg": 45.2351, "centre_height_mm": 295.7742, "tips_forward": 5.6009, "side_angle_deg": 35.7609,
        "casters_hard_stop_n": 45.6072, "casters_brake_n": 124.379, "strip_10_slow": True, "strip_20_slow": True, "strip_20_fast": True,
        "peak_20_slow_n": 1286.4774, "peak_20_fast_n": 971.6396, "crawl_10": True, "crawl_15": False, "crawl_20": False},
    "load 20 at 8": {"mass_kg": 55.2351, "centre_height_mm": 347.1075, "tips_forward": 4.7306, "side_angle_deg": 31.5803,
        "casters_hard_stop_n": 57.8652, "casters_brake_n": 143.5466, "strip_10_slow": True, "strip_20_slow": True, "strip_20_fast": True,
        "peak_20_slow_n": 555.9061, "peak_20_fast_n": 969.8243, "crawl_10": True, "crawl_15": False, "crawl_20": False},
    "load 30 at 8": {"mass_kg": 65.2351, "centre_height_mm": 382.69, "tips_forward": 4.2648, "side_angle_deg": 29.1712,
        "casters_hard_stop_n": 76.7741, "casters_brake_n": 163.4698, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 564.3939, "peak_20_fast_n": 1356.1745, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "load 40 at 8": {"mass_kg": 75.2351, "centre_height_mm": 408.8021, "tips_forward": 3.975, "side_angle_deg": 27.6096,
        "casters_hard_stop_n": 99.8331, "casters_brake_n": 183.9492, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 840.4291, "peak_20_fast_n": 1713.1993, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "10 kg over the drive axle, high": {"mass_kg": 45.2351, "drive_share": 0.6706, "tips_forward": 4.7779, "side_angle_deg": 38.9885,
        "casters_hard_stop_n": 19.862, "casters_brake_n": 92.1465, "hard_stop_m": 0.1281, "climb_speed": 0.4934, "hold_nm": 0.8557,
        "strip_20_slow": True, "crawl_10": True, "crawl_20": True},
    "20 kg over the drive axle, high": {"mass_kg": 55.2351, "drive_share": 0.7302, "tips_forward": 3.4434, "side_angle_deg": 36.1771,
        "casters_hard_stop_n": 3.3821, "casters_brake_n": 78.8951, "hard_stop_m": 0.1548, "climb_speed": 0.4923, "hold_nm": 1.0751,
        "strip_20_slow": False, "crawl_10": True, "crawl_20": False},
    "30 kg over the drive axle, high": {"mass_kg": 65.2351, "drive_share": 0.7716, "tips_forward": 2.6915, "side_angle_deg": 34.4997,
        "casters_hard_stop_n": 0.0, "casters_brake_n": 66.3325, "hard_stop_m": 0.1691, "climb_speed": 0.4912, "hold_nm": 1.2945,
        "strip_20_slow": False, "crawl_10": False, "crawl_20": False},
    "40 kg over the drive axle, high": {"mass_kg": 75.2351, "drive_share": 0.8019, "tips_forward": 2.2089, "side_angle_deg": 33.3873,
        "casters_hard_stop_n": 0.0, "casters_brake_n": 54.2918, "hard_stop_m": 0.1677, "climb_speed": 0.4901, "hold_nm": 1.5138,
        "strip_20_slow": False, "crawl_10": False, "crawl_20": False},
    "10 kg low in the middle": {"mass_kg": 45.2351, "drive_share": 0.5832, "tips_forward": 7.5748, "side_angle_deg": 44.2596,
        "casters_hard_stop_n": 77.8825, "casters_brake_n": 135.4193, "hard_stop_m": 0.1283, "climb_speed": 0.4934, "hold_nm": 0.8556,
        "strip_20_slow": True, "crawl_10": True, "crawl_20": False},
    "20 kg low in the middle": {"mass_kg": 55.2351, "drive_share": 0.587, "tips_forward": 7.4338, "side_angle_deg": 44.0347,
        "casters_hard_stop_n": 111.8426, "casters_brake_n": 164.8504, "hard_stop_m": 0.1551, "climb_speed": 0.4924, "hold_nm": 1.0751,
        "strip_20_slow": True, "crawl_10": True, "crawl_20": False},
    "30 kg low in the middle": {"mass_kg": 65.2351, "drive_share": 0.5896, "tips_forward": 7.3384, "side_angle_deg": 43.8815,
        "casters_hard_stop_n": 146.2769, "casters_brake_n": 194.5928, "hard_stop_m": 0.182, "climb_speed": 0.4913, "hold_nm": 1.2946,
        "strip_20_slow": False, "crawl_10": True, "crawl_20": False},
    "40 kg low in the middle": {"mass_kg": 75.2351, "drive_share": 0.5915, "tips_forward": 7.2699, "side_angle_deg": 43.7709,
        "casters_hard_stop_n": 181.0123, "casters_brake_n": 224.599, "hard_stop_m": 0.2089, "climb_speed": 0.4902, "hold_nm": 1.514,
        "strip_20_slow": False, "crawl_10": True, "crawl_20": False},
    "10 kg low at the rear": {"mass_kg": 45.2351, "drive_share": 0.5012, "tips_forward": 9.0667, "side_angle_deg": 43.1479,
        "casters_hard_stop_n": 110.7612, "casters_brake_n": 168.6129, "hard_stop_m": 0.1283, "climb_speed": 0.4935, "hold_nm": 0.8557,
        "strip_20_slow": True, "crawl_10": True, "crawl_20": False},
    "20 kg low at the rear": {"mass_kg": 55.2351, "drive_share": 0.4527, "tips_forward": 9.8559, "side_angle_deg": 42.1985,
        "casters_hard_stop_n": 177.774, "casters_brake_n": 231.3596, "hard_stop_m": 0.1553, "climb_speed": 0.4925, "hold_nm": 1.0753,
        "strip_20_slow": False, "crawl_10": True, "crawl_20": False},
    "30 kg low at the rear": {"mass_kg": 65.2351, "drive_share": 0.4189, "tips_forward": 10.399, "side_angle_deg": 41.5392,
        "casters_hard_stop_n": 245.5557, "casters_brake_n": 294.7971, "hard_stop_m": 0.1821, "climb_speed": 0.4914, "hold_nm": 1.2949,
        "strip_20_slow": False, "crawl_10": False, "crawl_20": False},
    "40 kg low at the rear": {"mass_kg": 75.2351, "drive_share": 0.3941, "tips_forward": 10.7973, "side_angle_deg": 41.0566,
        "casters_hard_stop_n": 313.9318, "casters_brake_n": 357.9729, "hard_stop_m": 0.209, "climb_speed": 0.4904, "hold_nm": 1.5147,
        "strip_20_slow": False, "crawl_10": False, "crawl_20": False},
    "10 kg on top, in the middle": {"mass_kg": 45.2351, "drive_share": 0.5831, "tips_forward": 5.7732, "side_angle_deg": 36.5904,
        "casters_hard_stop_n": 49.4386, "casters_brake_n": 125.66, "hard_stop_m": 0.1282, "climb_speed": 0.4935, "hold_nm": 0.8557,
        "strip_20_slow": True, "crawl_10": True, "crawl_20": False},
    "20 kg on top, in the middle": {"mass_kg": 55.2351, "drive_share": 0.5868, "tips_forward": 4.9361, "side_angle_deg": 32.6814,
        "casters_hard_stop_n": 64.3253, "casters_brake_n": 146.031, "hard_stop_m": 0.155, "climb_speed": 0.4924, "hold_nm": 1.0752,
        "strip_20_slow": True, "crawl_10": True, "crawl_20": False},
    "30 kg on top, in the middle": {"mass_kg": 65.2351, "drive_share": 0.5893, "tips_forward": 4.4795, "side_angle_deg": 30.3895,
        "casters_hard_stop_n": 85.1979, "casters_brake_n": 167.1309, "hard_stop_m": 0.1818, "climb_speed": 0.4913, "hold_nm": 1.2947,
        "strip_20_slow": False, "crawl_10": True, "crawl_20": False},
    "40 kg on top, in the middle": {"mass_kg": 75.2351, "drive_share": 0.5911, "tips_forward": 4.1924, "side_angle_deg": 28.8876,
        "casters_hard_stop_n": 109.7523, "casters_brake_n": 188.778, "hard_stop_m": 0.2086, "climb_speed": 0.4902, "hold_nm": 1.5142,
        "strip_20_slow": False, "crawl_10": True, "crawl_20": False},
    "lidar": {"plane_m": 0.2156, "field_deg": 279.0},
    "aisle 3.0 m": {"bare_pallet_m": 6.2968, "bare_pallet_seen": False, "loaded_pallet_m": 2.2651, "over_pallet_mm": 71.6325, "side_m": 1.52,
        "turn_room_m": 0.9784, "stop_room_m": 1.1225, "hits": {"upright": 41, "pallet": 0, "load": 307, "other": 77, "robot": 163, "nothing": 132}},
    "aisle 1.8 m": {"bare_pallet_m": 5.298, "bare_pallet_seen": False, "loaded_pallet_m": 2.2651, "side_m": 0.92, "turn_room_m": 0.3784,
        "stop_room_m": 0.5225, "hits": {"upright": 29, "pallet": 0, "load": 465, "other": 10, "robot": 163, "nothing": 53}},
    "run 3.0 m": {"gap_m": 0.8915},
    "run 1.8 m": {"gap_m": 0.8915},
    "far": {"person/camera_pixels": 7942, "person/camera_good_pixels": 7942, "person/camera_m": 1.83, "person/lidar_hits": 14,
        "person/lidar_m": 2.0002, "forks/camera_pixels": 2243, "forks/camera_good_pixels": 2243, "forks/camera_m": 1.5, "forks/lidar_hits": 0,
        "forks/lidar_m": None, "jack/camera_pixels": 1508, "jack/camera_good_pixels": 1508, "jack/camera_m": 2.65, "jack/lidar_hits": 22,
        "jack/lidar_m": 2.7018},
    "middle": {"person/camera_pixels": 28309, "person/camera_good_pixels": 28309, "person/camera_m": 0.83, "person/lidar_hits": 27,
        "person/lidar_m": 1.0264, "forks/camera_pixels": 9297, "forks/camera_good_pixels": 9297, "forks/camera_m": 0.8, "forks/lidar_hits": 0,
        "forks/lidar_m": None, "jack/camera_pixels": 2714, "jack/camera_good_pixels": 2714, "jack/camera_m": 1.95, "jack/lidar_hits": 30,
        "jack/lidar_m": 2.009},
    "near": {"person/camera_pixels": 59752, "person/camera_good_pixels": 0, "person/camera_m": None, "person/lidar_hits": 40,
        "person/lidar_m": 0.6133, "forks/camera_pixels": 17583, "forks/camera_good_pixels": 9036, "forks/camera_m": 0.701, "forks/lidar_hits": 0,
        "forks/lidar_m": None, "jack/camera_pixels": 4119, "jack/camera_good_pixels": 4119, "jack/camera_m": 1.6, "jack/lidar_hits": 36,
        "jack/lidar_m": 1.6622},
}
