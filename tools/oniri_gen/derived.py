"""Totals that follow from the part list. Lengths in millimetres, like the registry."""
from itertools import product

from hardware.cad.registry import _rotate

STATUSES = ("estimate", "listing", "design", "datasheet", "measured")  # least certain first


def weakest(statuses):
    """A result is as certain as the least certain number in it."""
    return min(statuses, key=STATUSES.index)


def bounds(part):
    """Lowest and highest corner of the box around a part."""
    half = [v / 2 for v in part.primitive.bounds]
    corners = [_rotate([s * h for s, h in zip(signs, half)], part.rpy) for signs in product((-1, 1), repeat=3)]
    return tuple(tuple(round(part.pos[i] + pick(c[i] for c in corners), 6) for i in range(3)) for pick in (min, max))


def overall(parts):
    """Lowest and highest corner of everything that has a shape, and the parts that touch each side."""
    boxes = {p.id: bounds(p) for p in parts if p.solid}
    low, high = (tuple(pick(box[k][i] for box in boxes.values()) for i in range(3)) for k, pick in enumerate((min, max)))
    touching = tuple({id for id, box in boxes.items() if box[0][i] == low[i] or box[1][i] == high[i]} for i in range(3))
    return low, high, touching


def mass_kg(parts):
    return sum(p.mass_kg for p in parts)


def chassis_kg(parts):
    """What was on the scale: the frame and everything welded or bolted to it, the drive wheels and the casters. No component
    but the welds and bolts, no sensor."""
    return sum(p.mass_kg for p in parts if p.system == "frame" or (p.system == "drive" and not p.pointer.startswith("/components")))


def centre_of_mass(parts):
    total = mass_kg(parts)
    return tuple(sum(p.mass_kg * p.pos[i] for p in parts) / total for i in range(3))


def track_width(parts):
    """Between the centres of the two drive wheels."""
    at = {p.id: p.pos for p in parts}
    return at["wheel_left"][1] - at["wheel_right"][1]


def drive_share(parts, bodies):
    """Part of the weight on the drive wheels, standing still. The casters carry the rest at their pivots: the contact
    point moves around the pivot as they swivel."""
    at = {b.id: b.pos[0] for b in bodies}
    axle, pivot = at["wheel_left"], at["caster_swivel_left"]
    return (centre_of_mass(parts)[0] - pivot) / (axle - pivot)
