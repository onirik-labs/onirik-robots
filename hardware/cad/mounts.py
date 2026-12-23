"""Builders of the parts that carry the sensors. Each returns the part centred on the origin, with the axes of the robot."""
from build123d import Box, Cone, Cylinder, Location, RegularPolygon, extrude

from oniri_gen.robot import SourceError

from .registry import _mm


def camera_bracket_printed(part, robot):
    """Someone else's printed bracket, as five boxes: base, camera seat, back wall, centre web and two ears on the seat at the back."""
    mm = lambda key: _mm(robot.num(f"{part.pointer}/{key}"))  # noqa: E731
    deep, wide, high = part.primitive.size
    plate, wall, inner = mm("plate_m"), mm("wall_m"), mm("wall_height_m")
    ear_wide, ear_high = _mm(robot.vec(f"{part.pointer}/ear_m"))
    if abs(2 * plate + inner + ear_high - high) > 1e-6:
        raise SourceError(f"robot.yaml {part.pointer}: base, walls, seat and ears are {2 * plate + inner + ear_high:g} mm high, and size_m says {high:g} mm")
    back = -deep / 2 + wall / 2
    boxes = [
        ((deep, wide, plate), (0, 0, plate / 2)),
        ((deep, wide, plate), (0, 0, plate + inner + plate / 2)),
        ((wall, wide, inner), (back, 0, plate + inner / 2)),
        ((deep - wall, wall, inner), (wall / 2, 0, plate + inner / 2)),
        *(((wall, ear_wide, ear_high), (back, side * mm("ear_y_m"), high - ear_high / 2)) for side in (-1, 1)),
    ]
    bracket = None
    for size, at in boxes:
        piece = Location((at[0], at[1], at[2] - high / 2)) * Box(*size)
        bracket = piece if bracket is None else bracket + piece
    return bracket


def lidar_plate_printed(part, robot):
    """Our printed plate under the lidar: 4 M2.5 holes on a square, countersunk from below for the screws into the lidar, and 2 M4 holes on
    the centre line, each with a hex pocket for its nut, open at the top under the lidar."""
    mm = lambda key: _mm(robot.num(f"{part.pointer}/{key}"))  # noqa: E731
    deep, wide, thick = part.primitive.size
    pitch, hole, head, sink = mm("lidar_holes/pitch_m"), mm("lidar_holes/hole_m"), mm("lidar_holes/head_m"), mm("lidar_holes/head_depth_m")
    bolts, bolt_hole, nut, pocket = mm("shelf_bolts/pitch_m"), mm("shelf_bolts/hole_m"), mm("shelf_bolts/nut_m"), mm("shelf_bolts/nut_depth_m")
    if pocket >= thick:
        raise SourceError(f"robot.yaml {part.pointer}/shelf_bolts: a nut pocket of {pocket:g} mm leaves no floor in a {thick:g} mm plate")
    if pitch + head > min(deep, wide):
        raise SourceError(f"robot.yaml {part.pointer}/lidar_holes: the heads of the screws run off the plate")
    plate = Box(deep, wide, thick)
    low, high = -thick / 2, thick / 2
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * pitch / 2, sy * pitch / 2
            plate -= Location((x, y, 0)) * Cylinder(hole / 2, thick)
            plate -= Location((x, y, low + sink / 2)) * Cone(head / 2, hole / 2, sink)  # the head from below
    for sx in (-1, 1):
        x = sx * bolts / 2
        plate -= Location((x, 0, 0)) * Cylinder(bolt_hole / 2, thick)
        plate -= Location((x, 0, high - pocket)) * extrude(RegularPolygon(nut / 2, 6, major_radius=False), pocket)
    return plate

