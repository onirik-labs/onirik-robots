"""The simulation of revision K6.1, the chassis as built: the baseline that a later change of the robot or of the simulation is compared with.

The tests and their keys are those of k5.py, on the robot as described (no "same shapes" mode: there is no other program to match). The numbers
are this simulation's own, from `python simulation/tests/measure.py`, so they say what K6.1 does and not whether that is right. They were
compared with predictions made by hand before the first run (2026-12-14), and each miss was explained.

The wheels as measured (2026-12-26) moved the side tipping (10.30 to 10.00 m/s2) and the side angle (46.4 to 45.6 degrees) as predicted, and nothing
of braking, climbing and turning. Two misses. Some highest peaks at 0.2 m/s are 1.3 to 3.6 times as high: single steps of the solver, which come back every
0.2 mm of the strip's place, the way of one step; the middle one of 13 peaks moved by 0.5 % at most. And 10 kg low in the middle no longer crawls
over 20 mm: it needs between 8.0 and 8.2 N m, where it needed between 7.8 and 8.0, and the limit is 8.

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
    "strip 10 at 0.2": (270.07, 988.59),
    "strip 10 at 0.5": (481.85, 2276.39),
    "strip 15 at 0.2": (313.81, 317.02),
    "strip 15 at 0.5": (561.18, 570.46),
    "strip 20 at 0.2": (349.14, 353.03),
    "strip 20 at 0.5": (626.3, 640.75),
    "load 10 at 0.2": (474.16, 479.75),
    "load 10 at 0.5": (808.01, 1016.42),
    "load 20 at 0.2": (576.49, 1593.36),
    "load 20 at 0.5": (953.74, 1242.7),
    "load 30 at 0.2": (554.13, 559.2),
    "load 30 at 0.5": (1093.32, 1435.26),
    "load 40 at 0.2": (611.53, 825.4),
    "load 40 at 0.5": (1575.32, 1668.85),
}

# What this simulation gives for K6.1 with the wheels as measured on 2026-12-26 (555 over them, 509 between their middles; 584 and 529 before),
# rounded to 4 decimals (measure.py)
RESULTS = {  # fmt: skip
    "standing": {"mass_kg": 35.2351, "drive_share": 0.6481, "wheel_kg": 11.9751, "centre_height_mm": 215.2961, "tips_forward": 6.4943,
        "tips_backward": 11.9596, "tips_sideways": 10.0008, "side_angle_deg": 45.5519},
    "brake 1 from 0.5": {"distance_m": 0.1184},
    "brake 1": {"distance_m": 0.4857, "torque_nm": 2.4575, "casters_n": 84.0518, "pitch_deg": 0.0334},
    "brake 2": {"distance_m": 0.2373, "torque_nm": 5.2451, "casters_n": 57.0965, "pitch_deg": 0.0363},
    "hard stop": {"distance_m": 0.1013, "torque_nm": 8.0, "casters_n": 22.8254, "pitch_deg": 0.0353},
    "hard stop at 7": {"distance_m": 0.1153, "casters_n": 33.3473},
    "hard stop at 6": {"distance_m": 0.1338, "casters_n": 43.8858},
    "hard stop at 5": {"distance_m": 0.1594, "casters_n": 54.4438},
    "power cut from 0.5": {"distance_m": 1.0069, "stopped": True},
    "power cut": {"distance_m": 3.1879, "stopped": True},
    "ramp": {"rolled_m": 0.0087, "hold_nm": 0.6258, "climb_peak_nm": 1.8658, "climb_nm": 1.0175, "climb_speed": 0.4945},
    "ramp without power": {"rolled_m": 1.2884},
    "strip 10 at 0.2": {"crossed": True, "peak_n": 322.7203},
    "strip 10 at 0.5": {"crossed": True, "peak_n": 2276.388},
    "strip 15 at 0.2": {"crossed": True, "peak_n": 313.8447},
    "strip 15 at 0.5": {"crossed": True, "peak_n": 561.1779},
    "strip 20 at 0.2": {"crossed": True, "peak_n": 352.9848},
    "strip 20 at 0.5": {"crossed": True, "peak_n": 632.2286, "pitch_deg": 2.6788, "torque_nm": 8.0},
    "turn on the spot": {"lowest_wheel_n": 101.3101, "rate": 1.9909, "roll_deg": 0.0029},
    "arc": {"lowest_wheel_n": 84.5511, "rate": 1.5141, "roll_deg": 0.0117},
    "load 10 at 5": {"mass_kg": 45.2351, "centre_height_mm": 295.7978, "tips_forward": 4.8587, "side_angle_deg": 36.4535,
        "casters_hard_stop_n": 67.5077, "casters_brake_n": 102.1057, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 412.8061, "peak_20_fast_n": 815.3381, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "load 20 at 5": {"mass_kg": 55.2351, "centre_height_mm": 347.1304, "tips_forward": 4.2123, "side_angle_deg": 32.1149,
        "casters_hard_stop_n": 88.1093, "casters_brake_n": 121.264, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 492.1005, "peak_20_fast_n": 958.011, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "load 30 at 5": {"mass_kg": 65.2351, "centre_height_mm": 382.7131, "tips_forward": 3.8665, "side_angle_deg": 29.6034,
        "casters_hard_stop_n": 113.0665, "casters_brake_n": 141.1284, "strip_10_slow": False, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 554.1857, "peak_20_fast_n": 1081.3249, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "load 40 at 5": {"mass_kg": 75.2351, "centre_height_mm": 408.8266, "tips_forward": 3.6514, "side_angle_deg": 27.9713,
        "casters_hard_stop_n": 140.7245, "casters_brake_n": 161.5084, "strip_10_slow": False, "strip_20_slow": False, "strip_20_fast": False,
        "peak_20_slow_n": 825.4045, "peak_20_fast_n": 1668.8547, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "load 10 at 6": {"mass_kg": 45.2351, "centre_height_mm": 295.7978, "tips_forward": 4.8587, "side_angle_deg": 36.4535,
        "casters_hard_stop_n": 52.8526, "casters_brake_n": 102.1057, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 412.8061, "peak_20_fast_n": 815.3381, "crawl_10": True, "crawl_15": False, "crawl_20": False},
    "load 20 at 6": {"mass_kg": 55.2351, "centre_height_mm": 347.1304, "tips_forward": 4.2123, "side_angle_deg": 32.1149,
        "casters_hard_stop_n": 70.6051, "casters_brake_n": 121.264, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 492.1005, "peak_20_fast_n": 958.011, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "load 30 at 6": {"mass_kg": 65.2351, "centre_height_mm": 382.7131, "tips_forward": 3.8665, "side_angle_deg": 29.6034,
        "casters_hard_stop_n": 93.541, "casters_brake_n": 141.1284, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 554.1857, "peak_20_fast_n": 1081.3249, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "load 40 at 6": {"mass_kg": 75.2351, "centre_height_mm": 408.8266, "tips_forward": 3.6514, "side_angle_deg": 27.9713,
        "casters_hard_stop_n": 119.6688, "casters_brake_n": 161.5084, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": False,
        "peak_20_slow_n": 825.4045, "peak_20_fast_n": 1668.8547, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "load 10 at 8": {"mass_kg": 45.2351, "centre_height_mm": 295.7978, "tips_forward": 4.8587, "side_angle_deg": 36.4535,
        "casters_hard_stop_n": 23.7213, "casters_brake_n": 102.1057, "strip_10_slow": True, "strip_20_slow": True, "strip_20_fast": True,
        "peak_20_slow_n": 479.6788, "peak_20_fast_n": 815.3381, "crawl_10": True, "crawl_15": True, "crawl_20": False},
    "load 20 at 8": {"mass_kg": 55.2351, "centre_height_mm": 347.1304, "tips_forward": 4.2123, "side_angle_deg": 32.1149,
        "casters_hard_stop_n": 36.0835, "casters_brake_n": 121.264, "strip_10_slow": True, "strip_20_slow": True, "strip_20_fast": True,
        "peak_20_slow_n": 1593.3635, "peak_20_fast_n": 958.011, "crawl_10": True, "crawl_15": False, "crawl_20": False},
    "load 30 at 8": {"mass_kg": 65.2351, "centre_height_mm": 382.7131, "tips_forward": 3.8665, "side_angle_deg": 29.6034,
        "casters_hard_stop_n": 54.8562, "casters_brake_n": 141.1284, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 554.1857, "peak_20_fast_n": 1435.256, "crawl_10": True, "crawl_15": False, "crawl_20": False},
    "load 40 at 8": {"mass_kg": 75.2351, "centre_height_mm": 408.8266, "tips_forward": 3.6514, "side_angle_deg": 27.9713,
        "casters_hard_stop_n": 77.8331, "casters_brake_n": 161.5084, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 825.4045, "peak_20_fast_n": 1668.8547, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "10 kg over the drive axle, high": {"mass_kg": 45.2351, "drive_share": 0.7258, "tips_forward": 3.9766, "side_angle_deg": 39.675,
        "casters_hard_stop_n": 0.0, "casters_brake_n": 69.9486, "hard_stop_m": 0.1275, "climb_speed": 0.4934, "hold_nm": 0.8455,
        "strip_20_slow": True, "crawl_10": True, "crawl_20": False},
    "20 kg over the drive axle, high": {"mass_kg": 55.2351, "drive_share": 0.7755, "tips_forward": 2.8656, "side_angle_deg": 36.713,
        "casters_hard_stop_n": 0.0, "casters_brake_n": 56.9112, "hard_stop_m": 0.1292, "climb_speed": 0.4922, "hold_nm": 1.065,
        "strip_20_slow": False, "crawl_10": True, "crawl_20": False},
    "30 kg over the drive axle, high": {"mass_kg": 65.2351, "drive_share": 0.8099, "tips_forward": 2.2396, "side_angle_deg": 34.9377,
        "casters_hard_stop_n": 0.0, "casters_brake_n": 44.566, "hard_stop_m": 0.1284, "climb_speed": 0.4911, "hold_nm": 1.2844,
        "strip_20_slow": False, "crawl_10": False, "crawl_20": False},
    "40 kg over the drive axle, high": {"mass_kg": 75.2351, "drive_share": 0.8352, "tips_forward": 1.8378, "side_angle_deg": 33.7571,
        "casters_hard_stop_n": 0.0, "casters_brake_n": 32.6897, "hard_stop_m": 0.1271, "climb_speed": 0.49, "hold_nm": 1.5038, "strip_20_slow": False,
        "crawl_10": False, "crawl_20": False},
    "10 kg low in the middle": {"mass_kg": 45.2351, "drive_share": 0.6384, "tips_forward": 6.5709, "side_angle_deg": 44.9859,
        "casters_hard_stop_n": 55.7934, "casters_brake_n": 113.0939, "hard_stop_m": 0.1282, "climb_speed": 0.4934, "hold_nm": 0.8456,
        "strip_20_slow": True, "crawl_10": True, "crawl_20": False},
    "20 kg low in the middle": {"mass_kg": 55.2351, "drive_share": 0.6322, "tips_forward": 6.6193, "side_angle_deg": 44.6295,
        "casters_hard_stop_n": 89.6434, "casters_brake_n": 142.5121, "hard_stop_m": 0.1551, "climb_speed": 0.4923, "hold_nm": 1.0652,
        "strip_20_slow": True, "crawl_10": True, "crawl_20": False},
    "30 kg low in the middle": {"mass_kg": 65.2351, "drive_share": 0.6279, "tips_forward": 6.653, "side_angle_deg": 44.3849,
        "casters_hard_stop_n": 124.0453, "casters_brake_n": 172.2336, "hard_stop_m": 0.182, "climb_speed": 0.4912, "hold_nm": 1.2848,
        "strip_20_slow": False, "crawl_10": True, "crawl_20": False},
    "40 kg low in the middle": {"mass_kg": 75.2351, "drive_share": 0.6247, "tips_forward": 6.6781, "side_angle_deg": 44.2071,
        "casters_hard_stop_n": 158.7518, "casters_brake_n": 202.2032, "hard_stop_m": 0.2088, "climb_speed": 0.4902, "hold_nm": 1.5044,
        "strip_20_slow": False, "crawl_10": False, "crawl_20": False},
    "10 kg low at the rear": {"mass_kg": 45.2351, "drive_share": 0.5564, "tips_forward": 8.0622, "side_angle_deg": 43.9006,
        "casters_hard_stop_n": 88.552, "casters_brake_n": 146.2477, "hard_stop_m": 0.1283, "climb_speed": 0.4935, "hold_nm": 0.8457,
        "strip_20_slow": True, "crawl_10": True, "crawl_20": False},
    "20 kg low at the rear": {"mass_kg": 55.2351, "drive_share": 0.4979, "tips_forward": 9.0401, "side_angle_deg": 42.8283,
        "casters_hard_stop_n": 155.4923, "casters_brake_n": 208.9165, "hard_stop_m": 0.1552, "climb_speed": 0.4924, "hold_nm": 1.0655,
        "strip_20_slow": False, "crawl_10": True, "crawl_20": False},
    "30 kg low at the rear": {"mass_kg": 65.2351, "drive_share": 0.4573, "tips_forward": 9.7108, "side_angle_deg": 42.0789,
        "casters_hard_stop_n": 223.0726, "casters_brake_n": 272.1881, "hard_stop_m": 0.1821, "climb_speed": 0.4914, "hold_nm": 1.2853,
        "strip_20_slow": False, "crawl_10": False, "crawl_20": False},
    "40 kg low at the rear": {"mass_kg": 75.2351, "drive_share": 0.4273, "tips_forward": 10.2023, "side_angle_deg": 41.5287,
        "casters_hard_stop_n": 291.653, "casters_brake_n": 335.5768, "hard_stop_m": 0.209, "climb_speed": 0.4904, "hold_nm": 1.5051,
        "strip_20_slow": False, "crawl_10": False, "crawl_20": False},
    "10 kg on top, in the middle": {"mass_kg": 45.2351, "drive_share": 0.6383, "tips_forward": 5.0081, "side_angle_deg": 37.2891,
        "casters_hard_stop_n": 27.5365, "casters_brake_n": 103.3782, "hard_stop_m": 0.1281, "climb_speed": 0.4934, "hold_nm": 0.8456,
        "strip_20_slow": True, "crawl_10": True, "crawl_20": True},
    "20 kg on top, in the middle": {"mass_kg": 55.2351, "drive_share": 0.632, "tips_forward": 4.3953, "side_angle_deg": 33.2258,
        "casters_hard_stop_n": 42.466, "casters_brake_n": 123.7393, "hard_stop_m": 0.1549, "climb_speed": 0.4924, "hold_nm": 1.0653,
        "strip_20_slow": True, "crawl_10": True, "crawl_20": False},
    "30 kg on top, in the middle": {"mass_kg": 65.2351, "drive_share": 0.6276, "tips_forward": 4.0611, "side_angle_deg": 30.8323,
        "casters_hard_stop_n": 63.1769, "casters_brake_n": 144.7832, "hard_stop_m": 0.1818, "climb_speed": 0.4913, "hold_nm": 1.2849,
        "strip_20_slow": False, "crawl_10": True, "crawl_20": False},
    "40 kg on top, in the middle": {"mass_kg": 75.2351, "drive_share": 0.6244, "tips_forward": 3.851, "side_angle_deg": 29.2599,
        "casters_hard_stop_n": 87.6995, "casters_brake_n": 166.3327, "hard_stop_m": 0.2086, "climb_speed": 0.4902, "hold_nm": 1.5045,
        "strip_20_slow": False, "crawl_10": False, "crawl_20": False},
    "lidar": {"plane_m": 0.2156, "field_deg": 257.25},
    "aisle 3.0 m": {"bare_pallet_m": 6.2967, "bare_pallet_seen": False, "loaded_pallet_m": 2.2651, "over_pallet_mm": 71.5826, "side_m": 1.52,
        "turn_room_m": 0.9784, "stop_room_m": 1.1225, "hits": {"upright": 35, "pallet": 0, "load": 307, "other": 63, "robot": 207, "nothing": 108}},
    "aisle 1.8 m": {"bare_pallet_m": 5.2981, "bare_pallet_seen": False, "loaded_pallet_m": 2.2651, "side_m": 0.92, "turn_room_m": 0.3784,
        "stop_room_m": 0.5225, "hits": {"upright": 29, "pallet": 0, "load": 447, "other": 0, "robot": 207, "nothing": 37}},
    "run 3.0 m": {"gap_m": 0.892},
    "run 1.8 m": {"gap_m": 0.892},
    "far": {"person/camera_pixels": 7942, "person/camera_good_pixels": 7942, "person/camera_m": 1.83, "person/lidar_hits": 14,
        "person/lidar_m": 2.0001, "forks/camera_pixels": 2243, "forks/camera_good_pixels": 2243, "forks/camera_m": 1.5, "forks/lidar_hits": 0,
        "forks/lidar_m": None, "jack/camera_pixels": 1508, "jack/camera_good_pixels": 1508, "jack/camera_m": 2.65, "jack/lidar_hits": 22,
        "jack/lidar_m": 2.7017},
    "middle": {"person/camera_pixels": 28309, "person/camera_good_pixels": 28309, "person/camera_m": 0.83, "person/lidar_hits": 27,
        "person/lidar_m": 1.0263, "forks/camera_pixels": 9297, "forks/camera_good_pixels": 9297, "forks/camera_m": 0.8, "forks/lidar_hits": 0,
        "forks/lidar_m": None, "jack/camera_pixels": 2714, "jack/camera_good_pixels": 2714, "jack/camera_m": 1.95, "jack/lidar_hits": 30,
        "jack/lidar_m": 2.009},
    "near": {"person/camera_pixels": 59752, "person/camera_good_pixels": 0, "person/camera_m": None, "person/lidar_hits": 40,
        "person/lidar_m": 0.6133, "forks/camera_pixels": 17583, "forks/camera_good_pixels": 9036, "forks/camera_m": 0.701, "forks/lidar_hits": 0,
        "forks/lidar_m": None, "jack/camera_pixels": 4119, "jack/camera_good_pixels": 4119, "jack/camera_m": 1.6, "jack/lidar_hits": 36,
        "jack/lidar_m": 1.6622},
}
