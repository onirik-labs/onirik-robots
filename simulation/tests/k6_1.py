"""The simulation of revision K6.1, the chassis as built: the baseline that a later change of the robot or of the simulation is compared with.

The tests and their keys are those of k5.py, on the robot as described (no "same shapes" mode: there is no other program to match). The numbers
are this simulation's own, from `python simulation/tests/measure.py`, so they say what K6.1 does and not whether that is right. They were
compared with predictions made by hand before the first run (2026-12-14), and each miss was explained.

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
    "strip 10 at 0.2": (269.15, 271.67),
    "strip 10 at 0.5": (479.33, 2268.07),
    "strip 15 at 0.2": (312.65, 315.81),
    "strip 15 at 0.5": (561.26, 2333.96),
    "strip 20 at 0.2": (347.84, 351.62),
    "strip 20 at 0.5": (624.38, 638.65),
    "load 10 at 0.2": (472.31, 505.01),
    "load 10 at 0.5": (805.63, 2850.97),
    "load 20 at 0.2": (574.73, 582.89),
    "load 20 at 0.5": (950.8, 1225.87),
    "load 30 at 0.2": (552.04, 557.1),
    "load 30 at 0.5": (1077.82, 1386.14),
    "load 40 at 0.2": (613.97, 619.55),
    "load 40 at 0.5": (1207.3, 1554.08),
}

# What this simulation gives for K6.1 with the printed lidar plate (working copy of 2026-12-16, after 0b150e7), rounded to 4 decimals (measure.py)
RESULTS = {  # fmt: skip
    "standing": {"mass_kg": 35.2351, "drive_share": 0.6481, "wheel_kg": 11.9743, "centre_height_mm": 215.2923, "tips_forward": 6.4942,
        "tips_backward": 11.96, "tips_sideways": 10.2963, "side_angle_deg": 46.3856},
    "brake 1 from 0.5": {"distance_m": 0.1184},
    "brake 1": {"distance_m": 0.4857, "torque_nm": 2.4569, "casters_n": 84.0564, "pitch_deg": 0.0326},
    "brake 2": {"distance_m": 0.2373, "torque_nm": 5.2438, "casters_n": 57.1066, "pitch_deg": 0.0356},
    "hard stop": {"distance_m": 0.1013, "torque_nm": 8.0, "casters_n": 22.8193, "pitch_deg": 0.0346},
    "hard stop at 7": {"distance_m": 0.1153, "casters_n": 33.3419},
    "hard stop at 6": {"distance_m": 0.1338, "casters_n": 43.8811},
    "hard stop at 5": {"distance_m": 0.1594, "casters_n": 54.4398},
    "power cut from 0.5": {"distance_m": 1.0068, "stopped": True},
    "power cut": {"distance_m": 3.1876, "stopped": True},
    "ramp": {"rolled_m": 0.0087, "hold_nm": 0.6258, "climb_peak_nm": 1.8656, "climb_nm": 1.0174, "climb_speed": 0.4945},
    "ramp without power": {"rolled_m": 1.2884},
    "strip 10 at 0.2": {"crossed": True, "peak_n": 271.6392},
    "strip 10 at 0.5": {"crossed": True, "peak_n": 479.3293},
    "strip 15 at 0.2": {"crossed": True, "peak_n": 312.6862},
    "strip 15 at 0.5": {"crossed": True, "peak_n": 656.4397},
    "strip 20 at 0.2": {"crossed": True, "peak_n": 351.5778},
    "strip 20 at 0.5": {"crossed": True, "peak_n": 630.1801, "pitch_deg": 2.6783, "torque_nm": 8.0},
    "turn on the spot": {"lowest_wheel_n": 101.4236, "rate": 1.9911, "roll_deg": 0.0028},
    "arc": {"lowest_wheel_n": 85.1592, "rate": 1.5128, "roll_deg": 0.011},
    "load 10 at 5": {"mass_kg": 45.2351, "centre_height_mm": 295.7943, "tips_forward": 4.8586, "side_angle_deg": 37.2456,
        "casters_hard_stop_n": 67.499, "casters_brake_n": 102.1106, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 504.9554, "peak_20_fast_n": 812.8338, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "load 20 at 5": {"mass_kg": 55.2351, "centre_height_mm": 347.1269, "tips_forward": 4.2123, "side_angle_deg": 32.8575,
        "casters_hard_stop_n": 88.0972, "casters_brake_n": 121.2667, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 490.332, "peak_20_fast_n": 955.0468, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "load 30 at 5": {"mass_kg": 65.2351, "centre_height_mm": 382.7096, "tips_forward": 3.8664, "side_angle_deg": 30.309,
        "casters_hard_stop_n": 113.0521, "casters_brake_n": 141.1266, "strip_10_slow": False, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 552.0929, "peak_20_fast_n": 1385.44, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "load 40 at 5": {"mass_kg": 75.2351, "centre_height_mm": 408.8232, "tips_forward": 3.6514, "side_angle_deg": 28.6498,
        "casters_hard_stop_n": 140.7087, "casters_brake_n": 161.5007, "strip_10_slow": False, "strip_20_slow": False, "strip_20_fast": False,
        "peak_20_slow_n": 619.4761, "peak_20_fast_n": 1228.6607, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "load 10 at 6": {"mass_kg": 45.2351, "centre_height_mm": 295.7943, "tips_forward": 4.8586, "side_angle_deg": 37.2456,
        "casters_hard_stop_n": 52.8427, "casters_brake_n": 102.1106, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 504.9554, "peak_20_fast_n": 812.8338, "crawl_10": True, "crawl_15": False, "crawl_20": False},
    "load 20 at 6": {"mass_kg": 55.2351, "centre_height_mm": 347.1269, "tips_forward": 4.2123, "side_angle_deg": 32.8575,
        "casters_hard_stop_n": 70.5915, "casters_brake_n": 121.2667, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 490.332, "peak_20_fast_n": 955.0468, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "load 30 at 6": {"mass_kg": 65.2351, "centre_height_mm": 382.7096, "tips_forward": 3.8664, "side_angle_deg": 30.309,
        "casters_hard_stop_n": 93.525, "casters_brake_n": 141.1266, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 552.0929, "peak_20_fast_n": 1077.816, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "load 40 at 6": {"mass_kg": 75.2351, "centre_height_mm": 408.8232, "tips_forward": 3.6514, "side_angle_deg": 28.6498,
        "casters_hard_stop_n": 119.6513, "casters_brake_n": 161.5007, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": False,
        "peak_20_slow_n": 619.4761, "peak_20_fast_n": 1228.6607, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "load 10 at 8": {"mass_kg": 45.2351, "centre_height_mm": 295.7943, "tips_forward": 4.8586, "side_angle_deg": 37.2456,
        "casters_hard_stop_n": 23.7086, "casters_brake_n": 102.1106, "strip_10_slow": True, "strip_20_slow": True, "strip_20_fast": True,
        "peak_20_slow_n": 504.9554, "peak_20_fast_n": 812.8338, "crawl_10": True, "crawl_15": True, "crawl_20": False},
    "load 20 at 8": {"mass_kg": 55.2351, "centre_height_mm": 347.1269, "tips_forward": 4.2123, "side_angle_deg": 32.8575,
        "casters_hard_stop_n": 36.0667, "casters_brake_n": 121.2667, "strip_10_slow": True, "strip_20_slow": True, "strip_20_fast": True,
        "peak_20_slow_n": 575.0066, "peak_20_fast_n": 955.0468, "crawl_10": True, "crawl_15": False, "crawl_20": False},
    "load 30 at 8": {"mass_kg": 65.2351, "centre_height_mm": 382.7096, "tips_forward": 3.8664, "side_angle_deg": 30.309,
        "casters_hard_stop_n": 54.837, "casters_brake_n": 141.1266, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 552.0929, "peak_20_fast_n": 1077.816, "crawl_10": True, "crawl_15": False, "crawl_20": False},
    "load 40 at 8": {"mass_kg": 75.2351, "centre_height_mm": 408.8232, "tips_forward": 3.6514, "side_angle_deg": 28.6498,
        "casters_hard_stop_n": 77.8125, "casters_brake_n": 161.5007, "strip_10_slow": True, "strip_20_slow": False, "strip_20_fast": True,
        "peak_20_slow_n": 619.4761, "peak_20_fast_n": 1228.6607, "crawl_10": False, "crawl_15": False, "crawl_20": False},
    "10 kg over the drive axle, high": {"mass_kg": 45.2351, "drive_share": 0.7258, "tips_forward": 3.9766, "side_angle_deg": 40.5633,
        "casters_hard_stop_n": 0.0, "casters_brake_n": 69.9527, "hard_stop_m": 0.1275, "climb_speed": 0.4933, "hold_nm": 0.8454,
        "strip_20_slow": True, "crawl_10": True, "crawl_20": False},
    "20 kg over the drive axle, high": {"mass_kg": 55.2351, "drive_share": 0.7755, "tips_forward": 2.8655, "side_angle_deg": 37.6198,
        "casters_hard_stop_n": 0.0, "casters_brake_n": 56.912, "hard_stop_m": 0.1292, "climb_speed": 0.4922, "hold_nm": 1.0649,
        "strip_20_slow": False, "crawl_10": True, "crawl_20": False},
    "30 kg over the drive axle, high": {"mass_kg": 65.2351, "drive_share": 0.8099, "tips_forward": 2.2395, "side_angle_deg": 35.8526,
        "casters_hard_stop_n": 0.0, "casters_brake_n": 44.5621, "hard_stop_m": 0.1284, "climb_speed": 0.4911, "hold_nm": 1.2844,
        "strip_20_slow": False, "crawl_10": False, "crawl_20": False},
    "40 kg over the drive axle, high": {"mass_kg": 75.2351, "drive_share": 0.8352, "tips_forward": 1.8376, "side_angle_deg": 34.6762,
        "casters_hard_stop_n": 0.0, "casters_brake_n": 32.6866, "hard_stop_m": 0.127, "climb_speed": 0.49, "hold_nm": 1.5038, "strip_20_slow": False,
        "crawl_10": False, "crawl_20": False},
    "10 kg low in the middle": {"mass_kg": 45.2351, "drive_share": 0.6384, "tips_forward": 6.5709, "side_angle_deg": 45.8114,
        "casters_hard_stop_n": 55.7887, "casters_brake_n": 113.0986, "hard_stop_m": 0.1282, "climb_speed": 0.4934, "hold_nm": 0.8455,
        "strip_20_slow": True, "crawl_10": True, "crawl_20": True},
    "20 kg low in the middle": {"mass_kg": 55.2351, "drive_share": 0.6322, "tips_forward": 6.6193, "side_angle_deg": 45.4495,
        "casters_hard_stop_n": 89.6396, "casters_brake_n": 142.5169, "hard_stop_m": 0.1551, "climb_speed": 0.4923, "hold_nm": 1.0651,
        "strip_20_slow": True, "crawl_10": True, "crawl_20": False},
    "30 kg low in the middle": {"mass_kg": 65.2351, "drive_share": 0.6279, "tips_forward": 6.653, "side_angle_deg": 45.2011,
        "casters_hard_stop_n": 124.0425, "casters_brake_n": 172.2381, "hard_stop_m": 0.182, "climb_speed": 0.4912, "hold_nm": 1.2847,
        "strip_20_slow": False, "crawl_10": True, "crawl_20": False},
    "40 kg low in the middle": {"mass_kg": 75.2351, "drive_share": 0.6247, "tips_forward": 6.6781, "side_angle_deg": 45.0203,
        "casters_hard_stop_n": 158.7498, "casters_brake_n": 202.2073, "hard_stop_m": 0.2088, "climb_speed": 0.4902, "hold_nm": 1.5043,
        "strip_20_slow": False, "crawl_10": False, "crawl_20": False},
    "10 kg low at the rear": {"mass_kg": 45.2351, "drive_share": 0.5564, "tips_forward": 8.0622, "side_angle_deg": 44.6488,
        "casters_hard_stop_n": 88.5471, "casters_brake_n": 146.2527, "hard_stop_m": 0.1283, "climb_speed": 0.4934, "hold_nm": 0.8456,
        "strip_20_slow": True, "crawl_10": True, "crawl_20": False},
    "20 kg low at the rear": {"mass_kg": 55.2351, "drive_share": 0.4979, "tips_forward": 9.0401, "side_angle_deg": 43.5164,
        "casters_hard_stop_n": 155.4883, "casters_brake_n": 208.9216, "hard_stop_m": 0.1552, "climb_speed": 0.4924, "hold_nm": 1.0655,
        "strip_20_slow": False, "crawl_10": True, "crawl_20": False},
    "30 kg low at the rear": {"mass_kg": 65.2351, "drive_share": 0.4573, "tips_forward": 9.7108, "side_angle_deg": 42.7227,
        "casters_hard_stop_n": 223.069, "casters_brake_n": 272.1919, "hard_stop_m": 0.1821, "climb_speed": 0.4914, "hold_nm": 1.2852,
        "strip_20_slow": False, "crawl_10": False, "crawl_20": False},
    "40 kg low at the rear": {"mass_kg": 75.2351, "drive_share": 0.4273, "tips_forward": 10.2023, "side_angle_deg": 42.1386,
        "casters_hard_stop_n": 291.6501, "casters_brake_n": 335.5816, "hard_stop_m": 0.209, "climb_speed": 0.4903, "hold_nm": 1.505,
        "strip_20_slow": False, "crawl_10": False, "crawl_20": False},
    "10 kg on top, in the middle": {"mass_kg": 45.2351, "drive_share": 0.6383, "tips_forward": 5.0081, "side_angle_deg": 38.0877,
        "casters_hard_stop_n": 27.5254, "casters_brake_n": 103.3835, "hard_stop_m": 0.1281, "climb_speed": 0.4934, "hold_nm": 0.8456,
        "strip_20_slow": True, "crawl_10": True, "crawl_20": True},
    "20 kg on top, in the middle": {"mass_kg": 55.2351, "drive_share": 0.632, "tips_forward": 4.3952, "side_angle_deg": 33.9813,
        "casters_hard_stop_n": 42.4518, "casters_brake_n": 123.7425, "hard_stop_m": 0.1549, "climb_speed": 0.4923, "hold_nm": 1.0652,
        "strip_20_slow": True, "crawl_10": True, "crawl_20": False},
    "30 kg on top, in the middle": {"mass_kg": 65.2351, "drive_share": 0.6276, "tips_forward": 4.061, "side_angle_deg": 31.555,
        "casters_hard_stop_n": 63.1609, "casters_brake_n": 144.782, "hard_stop_m": 0.1817, "climb_speed": 0.4913, "hold_nm": 1.2848,
        "strip_20_slow": False, "crawl_10": True, "crawl_20": False},
    "40 kg on top, in the middle": {"mass_kg": 75.2351, "drive_share": 0.6244, "tips_forward": 3.851, "side_angle_deg": 29.958,
        "casters_hard_stop_n": 87.6828, "casters_brake_n": 166.3263, "hard_stop_m": 0.2085, "climb_speed": 0.4902, "hold_nm": 1.5044,
        "strip_20_slow": False, "crawl_10": False, "crawl_20": False},
    "lidar": {"plane_m": 0.2156, "field_deg": 257.25},
    "aisle 3.0 m": {"bare_pallet_m": 6.2967, "bare_pallet_seen": False, "loaded_pallet_m": 2.2651, "over_pallet_mm": 71.5747, "side_m": 1.52,
        "turn_room_m": 0.9784, "stop_room_m": 1.108, "hits": {"upright": 35, "pallet": 0, "load": 307, "other": 63, "robot": 207, "nothing": 108}},
    "aisle 1.8 m": {"bare_pallet_m": 5.2981, "bare_pallet_seen": False, "loaded_pallet_m": 2.2651, "side_m": 0.92, "turn_room_m": 0.3784,
        "stop_room_m": 0.508, "hits": {"upright": 29, "pallet": 0, "load": 447, "other": 0, "robot": 207, "nothing": 37}},
    "run 3.0 m": {"gap_m": 0.8921},
    "run 1.8 m": {"gap_m": 0.8921},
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
