"""What the v0 simulation says about revision K5, and how near this one has to come.

The v0 simulation was a separate program with its own hand-written model. These are its results, and the tolerances were written down before
this simulation ran for the first time. A miss needs an explanation; do not move a number or a tolerance to make it pass.

Every number is compared twice:
  same shapes   the generated robot, with the four shapes changed back that robot.yaml describes better (v0_shapes). Nothing else differs then,
                so a result must be the same to the last digit that the v0 simulation wrote.
  as described  the generated robot as it is. Its mass sits up to a millimetre elsewhere.
"""
import math
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Expected:
    test: str
    key: str
    value: object
    same: float  # tolerance with the v0 shapes
    described: float | tuple[float, float] | None  # tolerance as described, or the range it must be in; None: not compared


def v0_shapes(spec):
    """Four shapes as the v0 simulation had them. The masses are the same.

    motor plates   half a millimetre shorter
    caster plates  110 x 100 mm around the pivot; the real ones are 150 x 135 and reach the corner of the frame
    cradle         its mass where the arms of the printed part are, not spread over its envelope. This box has the same mass, centre and inertia
    camera         0.3 mm farther back and 0.25 mm lower
    """
    for side, s in (("left", 1), ("right", -1)):
        flat, plate = spec.geom(f"motor_flat_{side}"), spec.geom(f"caster_plate_{side}")
        flat.pos, flat.size = (0.15, s * 0.228, 0.11075), (0.04, 0.003, 0.06525)
        plate.pos, plate.size = (-0.205, s * 0.14, 0.133), (0.055, 0.05, 0.003)
    cradle = spec.geom("camera_cradle")
    cradle.pos = CRADLE_CENTRE
    # The box with these moments of inertia, turned about y until it has the same product of inertia
    (xx, yy, zz), xz, kg = CRADLE_INERTIA, CRADLE_XZ, cradle.mass
    half, middle = math.hypot((xx - zz) / 2, xz), (xx + zz) / 2
    angle = 0.5 * math.atan2(2 * xz, xx - zz)
    a, c = middle + half, middle - half
    cradle.size = [math.sqrt(12 * (s - i) / kg) / 2 for s, i in (((a + yy + c) / 2, a), ((a + yy + c) / 2, yy), ((a + yy + c) / 2, c))]
    cradle.quat = (math.cos(-angle / 2), 0, math.sin(-angle / 2), 0)
    spec.geom("camera").pos = (0.34735, 0, 0.49)


def v0_camera(subject):
    """The lens goes with the camera. The person and the pallet jack are placed as seen from it."""
    return replace(subject, camera=replace(subject.camera, x=0.381, z=0.49))


CRADLE_CENTRE = (0.332804542, 0.0, 0.462416092)
CRADLE_INERTIA, CRADLE_XZ = (9.27628087e-05, 4.24760114e-05, 9.58389462e-05), 9.87261366e-06

DIGIT = 0.00051  # the v0 simulation wrote three decimals
CENTS = 0.0051  # and two for the loads on top
PEAK = 0.05  # N; a peak is one sample, and the solver adds up the wheels in another order here

# Highest load on a wheel: robot.yaml moves the mass a little, so a wheel meets the edge at another moment. How much that does was measured on the
# v0 model, with the strip moved by -0.3 to 0.3 mm: lowest and highest of seven peaks. As described the peak must be in this range, give or take 5 %.
STRIP_PEAKS = {  # height mm, speed: peak, lowest, highest
    (10, 0.2): (325.325, 287.01, 325.36),
    (10, 0.5): (508.225, 501.06, 508.22),
    (15, 0.2): (335.016, 331.69, 335.05),
    (15, 0.5): (578.235, 578.24, 2259.75),
    (20, 0.2): (375.169, 370.91, 375.21),
    (20, 0.5): (641.325, 641.32, 662.21),
}
LOADED_PEAKS = {  # kg on top, speed, at 8 N m over 20 mm
    (10, 0.2): (498.62, 487.65, 498.68),
    (10, 0.5): (792.58, 792.58, 2601.46),
    (20, 0.2): (596.81, 593.09, 598.04),
    (20, 0.5): (920.75, 920.75, 1238.78),
    (30, 0.2): (544.04, 524.85, 753.51),
    (30, 0.5): (1347.0, 1027.33, 3210.77),
    (40, 0.2): (581.67, 581.61, 586.23),
    (40, 0.5): (1587.72, 1122.85, 1587.72),
}


def within(low, high):
    return 0.95 * low, 1.05 * high


def expected():
    yield from _rows("standing", [
        ("mass_kg", 34.488, DIGIT, 0.001), ("drive_share", 0.662, DIGIT, 0.002), ("wheel_kg", 11.875, DIGIT, 0.05), ("centre_height_mm", 229.517, DIGIT, 0.5),
        ("tips_forward", 5.122, DIGIT, 0.03), ("tips_backward", 10.052, DIGIT, 0.03), ("tips_sideways", 9.509, DIGIT, 0.02), ("side_angle_deg", 44.107, DIGIT, 0.05),
    ])  # fmt: skip
    # From 0.5 m/s the v0 program gives 0.11687 m; it is not in its result file
    yield from _rows("brake 1 from 0.5", [("distance_m", 0.117, DIGIT, 0.001)])
    yield from _rows("brake 1", [("distance_m", 0.483, DIGIT, 0.002), ("torque_nm", 2.4, DIGIT, 0.05), ("casters_n", 71.655, DIGIT, 1.5), ("pitch_deg", 0.05, DIGIT, 0.005)])
    yield from _rows("brake 2", [("distance_m", 0.234, DIGIT, 0.002), ("torque_nm", 5.127, DIGIT, 0.05), ("casters_n", 37.971, DIGIT, 1.5), ("pitch_deg", 0.056, DIGIT, 0.005)])
    yield from _rows("hard stop", [("distance_m", 0.090, DIGIT, 0.002), ("torque_nm", 8.0, DIGIT, 0.001), ("casters_n", 0.0, DIGIT, 0.001), ("pitch_deg", 1.22, DIGIT, 0.15)])
    for torque, metres, newtons in ((7, 0.107, 4.433), (6, 0.124, 18.049), (5, 0.148, 31.703)):
        yield from _rows(f"hard stop at {torque}", [("distance_m", metres, DIGIT, 0.002), ("casters_n", newtons, DIGIT, 1.5)])
    yield from _rows("power cut from 0.5", [("distance_m", 0.934, DIGIT, 0.003), ("stopped", True, 0, 0)])
    yield from _rows("power cut", [("distance_m", 2.953, DIGIT, 0.01), ("stopped", True, 0, 0)])
    yield from _rows("ramp", [("rolled_m", 0.008, DIGIT, 0.001), ("hold_nm", 0.571, DIGIT, 0.003), ("climb_peak_nm", 1.754, DIGIT, 0.02),
                              ("climb_nm", 0.964, DIGIT, 0.005), ("climb_speed", 0.495, DIGIT, 0.001)])  # fmt: skip
    yield from _rows("ramp without power", [("rolled_m", 1.18, DIGIT, 0.005)])
    for (mm, v), (peak, low, high) in STRIP_PEAKS.items():
        yield from _rows(f"strip {mm} at {v}", [("crossed", True, 0, 0), ("peak_n", peak, PEAK, within(low, high))])
    yield from _rows("strip 20 at 0.5", [("pitch_deg", 3.111, DIGIT, 0.1), ("torque_nm", 8.0, DIGIT, 0.001)])
    yield from _rows("turn on the spot", [("lowest_wheel_n", 101.544, DIGIT, 1.0), ("rate", 1.992, DIGIT, 0.005), ("roll_deg", 0.002, DIGIT, 0.005)])
    yield from _rows("arc", [("lowest_wheel_n", 81.821, DIGIT, 1.0), ("rate", 1.51, DIGIT, 0.005), ("roll_deg", 0.012, DIGIT, 0.005)])
    for name, row in LOADED.items():
        kg, torque = map(int, name.split(" at "))
        values = dict(zip(LOADED_KEYS, row))
        near = {"mass_kg": 0.01, "centre_height_mm": 0.5, "tips_forward": 0.03, "side_angle_deg": 0.15, "casters_hard_stop_n": 1.5, "casters_brake_n": 1.5}
        for key, value in values.items():
            if key.startswith("peak"):
                range_ = LOADED_PEAKS.get((kg, 0.2 if "slow" in key else 0.5)) if torque == 8 else None
                yield Expected(f"load {name}", key, value, PEAK, within(*range_[1:]) if range_ else None)
            else:
                yield Expected(f"load {name}", key, value, 0 if isinstance(value, bool) else CENTS, near.get(key, 0))
    for (place, kg), row in PLACED.items():
        near = {"mass_kg": (0.051, 0.051), "drive_share": (DIGIT, 0.002), "tips_forward": (CENTS, 0.03), "side_angle_deg": (0.051, 0.15), "casters_hard_stop_n": (0.051, 1.5),
                "casters_brake_n": (0.051, 1.5), "hard_stop_m": (DIGIT, 0.002), "climb_speed": (CENTS, CENTS), "hold_nm": (CENTS, CENTS)}  # fmt: skip
        for key, value in zip(PLACED_KEYS, row):
            yield Expected(f"{kg} kg {place}", key, value, *near.get(key, (0, 0)))
    yield from _rows("lidar", [("plane_m", 0.172, DIGIT, DIGIT), ("field_deg", 196.25, 0.0, 0.5)])
    yield from _rows("aisle 3.0 m", [
        ("bare_pallet_m", 6.297, DIGIT, 0.01), ("bare_pallet_seen", False, 0, 0), ("loaded_pallet_m", 2.268, DIGIT, 0.003), ("over_pallet_mm", 27.627, 0.01, 0.5),
        ("side_m", 1.52, DIGIT, 0.003), ("turn_room_m", 0.996, 0.002, 0.002), ("stop_room_m", 1.108, DIGIT, DIGIT),
        ("hits", {"upright": 25, "pallet": 0, "load": 274, "other": 9, "robot": 327, "nothing": 85}, 0, 2),
    ])  # fmt: skip
    yield from _rows("aisle 1.8 m", [
        ("bare_pallet_m", 5.298, DIGIT, 0.01), ("bare_pallet_seen", False, 0, 0), ("loaded_pallet_m", 2.268, DIGIT, 0.003), ("side_m", 0.92, DIGIT, 0.003),
        ("turn_room_m", 0.396, 0.002, 0.002), ("stop_room_m", 0.508, DIGIT, DIGIT),
        ("hits", {"upright": 29, "pallet": 0, "load": 328, "other": 0, "robot": 327, "nothing": 36}, 0, 2),
    ])  # fmt: skip
    yield from _rows("run 3.0 m", [("gap_m", 0.894, DIGIT, 0.005)])
    yield from _rows("run 1.8 m", [("gap_m", 0.894, DIGIT, 0.005)])


def seen():
    """What camera and lidar see of a person and a pallet jack. This needs a graphics driver, and another one may draw an edge pixel differently."""
    for distance, things in SEEN.items():
        for thing, (pixels, good, camera, hits, lidar) in things.items():
            yield from (
                Expected(distance, f"{thing}/{key}", value, same, described)
                for key, value, same, described in (
                    ("camera_pixels", pixels, max(2, 0.01 * pixels), max(2, 0.02 * pixels)), ("camera_good_pixels", good, max(2, 0.01 * good), max(2, 0.02 * good)),
                    ("camera_m", camera, 0.002, 0.002), ("lidar_hits", hits, 0, 1), ("lidar_m", lidar, 0.001, 0.002),
                )  # fmt: skip
            )


def _rows(test, rows):
    for key, value, same, described in rows:
        yield Expected(test, key, value, same, described)


LOADED_KEYS = ("mass_kg", "centre_height_mm", "tips_forward", "side_angle_deg", "casters_hard_stop_n", "casters_brake_n", "strip_10_slow", "strip_20_slow", "strip_20_fast",
               "peak_20_slow_n", "peak_20_fast_n", "crawl_10", "crawl_15", "crawl_20")  # fmt: skip
LOADED = {
    "10 at 5": (44.49, 307.26, 4.05, 35.61, 43.0, 89.77, True, False, True, 498.62, 1009.24, False, False, False),
    "20 at 5": (54.49, 356.44, 3.61, 31.51, 63.42, 109.19, True, False, True, 469.62, 1230.35, False, False, False),
    "30 at 5": (64.49, 390.34, 3.38, 29.11, 89.02, 129.56, True, False, False, 526.28, 1134.18, False, False, False),
    "40 at 5": (74.49, 415.12, 3.23, 27.55, 117.85, 151.18, False, False, False, 581.67, 1133.97, False, False, False),
    "10 at 6": (44.49, 307.26, 4.05, 35.61, 24.55, 89.77, True, True, True, 498.62, 792.58, True, False, False),
    "20 at 6": (54.49, 356.44, 3.61, 31.51, 41.47, 109.19, True, False, True, 469.62, 1182.74, False, False, False),
    "30 at 6": (64.49, 390.34, 3.38, 29.11, 64.49, 129.56, True, False, True, 526.28, 1033.03, False, False, False),
    "40 at 6": (74.49, 415.12, 3.23, 27.55, 91.18, 151.18, True, False, False, 581.67, 1133.97, False, False, False),
    "10 at 8": (44.49, 307.26, 4.05, 35.61, 0.0, 89.77, True, True, True, 498.62, 792.58, True, True, False),
    "20 at 8": (54.49, 356.44, 3.61, 31.51, 0.04, 109.19, True, True, True, 596.81, 920.75, True, False, False),
    "30 at 8": (64.49, 390.34, 3.38, 29.11, 16.86, 129.56, True, False, True, 544.04, 1347.0, True, False, False),
    "40 at 8": (74.49, 415.12, 3.23, 27.55, 39.09, 151.18, True, False, True, 581.67, 1587.72, False, False, False),
}
PLACED_KEYS = ("mass_kg", "drive_share", "tips_forward", "side_angle_deg", "casters_hard_stop_n", "casters_brake_n", "hard_stop_m", "climb_speed", "hold_nm",
               "strip_20_slow", "crawl_10", "crawl_20")  # fmt: skip
PLACED = {
    ("over the drive axle, high", 10): (44.5, 0.738, 3.2, 39.1, 0.0, 55.3, 0.091, 0.49, 0.78, True, True, True),
    ("over the drive axle, high", 20): (54.5, 0.786, 2.32, 36.6, 0.0, 40.1, 0.09, 0.49, 0.99, False, True, False),
    ("over the drive axle, high", 30): (64.5, 0.819, 1.83, 35.1, 0.0, 26.0, 0.09, 0.49, 1.2, False, False, False),
    ("over the drive axle, high", 40): (74.5, 0.844, 1.5, 34.1, 0.0, 12.5, 0.089, 0.49, 1.41, False, False, False),
    ("low in the middle", 10): (44.5, 0.643, 5.43, 43.9, 27.7, 102.4, 0.12, 0.49, 0.78, True, True, True),
    ("low in the middle", 20): (54.5, 0.631, 5.63, 43.7, 65.1, 133.7, 0.145, 0.49, 0.99, True, True, False),
    ("low in the middle", 30): (64.5, 0.622, 5.76, 43.6, 103.0, 165.6, 0.171, 0.49, 1.2, False, True, False),
    ("low in the middle", 40): (74.5, 0.616, 5.87, 43.5, 141.1, 198.2, 0.196, 0.49, 1.41, False, True, False),
    ("low at the rear", 10): (44.5, 0.548, 6.88, 42.3, 65.1, 140.8, 0.12, 0.49, 0.78, True, True, False),
    ("low at the rear", 20): (54.5, 0.475, 8.0, 41.1, 140.7, 211.5, 0.145, 0.49, 0.99, False, True, False),
    ("low at the rear", 30): (64.5, 0.425, 8.79, 40.2, 218.2, 281.7, 0.171, 0.49, 1.2, False, False, False),
    ("low at the rear", 40): (74.5, 0.388, 9.37, 39.6, 294.4, 352.1, 0.196, 0.49, 1.41, False, False, False),
    ("on top, in the middle", 10): (44.5, 0.643, 4.17, 36.4, 0.0, 91.2, 0.116, 0.49, 0.78, True, True, True),
    ("on top, in the middle", 20): (54.5, 0.63, 3.77, 32.6, 6.8, 112.1, 0.145, 0.49, 0.99, True, True, False),
    ("on top, in the middle", 30): (64.5, 0.622, 3.54, 30.3, 27.1, 133.9, 0.17, 0.49, 1.2, False, True, False),
    ("on top, in the middle", 40): (74.5, 0.615, 3.41, 28.8, 51.6, 157.0, 0.196, 0.49, 1.41, False, True, False),
}
SEEN = {
    "far": {
        "person": (7942, 7942, 1.83, 14, 2.012),
        "forks": (2203, 2203, 1.5, 0, None),
        "jack": (1508, 1508, 2.65, 22, 2.713),
    },
    "middle": {
        "person": (27645, 27645, 0.83, 26, 1.037),
        "forks": (9018, 9018, 0.8, 0, None),
        "jack": (2707, 2707, 1.95, 30, 2.018),
    },
    "near": {
        "person": (58652, 0, None, 40, 0.623),
        "forks": (19143, 8704, 0.701, 0, None),
        "jack": (4048, 4048, 1.6, 35, 1.674),
    },
}
