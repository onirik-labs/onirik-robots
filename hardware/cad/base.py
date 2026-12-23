"""Builders of the welded frame. Each returns the part centred on the origin, with the axes of the robot."""
import math

from build123d import Box, Cylinder, Location

from oniri_gen.robot import SourceError

from .registry import _mm


def square_tube(part, robot):
    """Tube with open ends. It runs along its longest side."""
    inner = 2 * _mm(robot.num("/frame/tube_wall_m"))
    size = part.primitive.size
    return Box(*size) - Box(*(s if s == max(size) else s - inner for s in size))


def floor_plate(part, robot):
    """Plate on the bottom tubes, with a square cut out of each corner for the corner post."""
    cut, (length, width, thickness) = _mm(robot.num(f"{part.pointer}/corner_notch_m")), part.primitive.size
    tube = _mm(robot.num("/frame/tube_m"))
    needed = max(tube - (_mm(robot.num(f"/frame/{side}_m")) - size) / 2 for side, size in (("length", length), ("width", width)))
    if cut < needed:
        raise SourceError(f"robot.yaml {part.pointer}/corner_notch_m: {cut:g} mm is too small for the corner posts, which need {needed:g} mm")
    plate = Box(length, width, thickness)
    for x, y in _corners((length - cut) / 2, (width - cut) / 2):
        plate -= Location((x, y, 0)) * Box(cut, cut, 2 * thickness)
    return plate


def wheel_bracket(part, robot):
    """Bent channel under the bottom rail: a web flush with the outer side, with the upright slot, and two sides across the rail."""
    mm = lambda key: _mm(robot.num(f"{part.pointer}/{key}"))  # noqa: E731
    wide, deep, high = part.primitive.size
    thick, (slot_wide, slot_long) = mm("thickness_m"), _mm(robot.vec(f"{part.pointer}/slot_m"))
    outer = math.copysign(1, part.pos[1]) * (deep - thick) / 2
    channel = Location((0, outer, 0)) * Box(wide, thick, high)
    for end in (-1, 1):
        channel += Location((end * (wide - thick) / 2, 0, 0)) * Box(thick, deep, high)
    return channel - Location((0, outer, 0)) * Box(slot_wide, 2 * thick, slot_long)


def wheel_clamp(part, robot):
    """Flat plate across the slot, with the hole for its M6 at the middle, through the plate along y."""
    hole, (along, thick, high) = _mm(robot.num(f"{part.pointer}/hole_m")), part.primitive.size
    return Box(along, thick, high) - Cylinder(hole / 2, 2 * thick, rotation=(90, 0, 0))


def end_cap(part, robot):
    """Plastic cap: a head outside the tube end, towards +x, and a plug as large as the inside of the tube."""
    head, (long, wide, high) = _mm(robot.num(f"{part.pointer}/head_m")), part.primitive.size
    inner = 2 * _mm(robot.num("/frame/tube_wall_m"))
    cap = Location(((long - head) / 2, 0, 0)) * Box(head, wide, high)
    return cap + Location((-head / 2, 0, 0)) * Box(long - head, wide - inner, high - inner)


def _corners(a, b):
    return [(i * a, j * b) for i in (-1, 1) for j in (-1, 1)]
