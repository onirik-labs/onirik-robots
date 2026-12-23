"""Line drawing of the robot from the part list, with hidden lines removed. One colour, currentColor, so each page can set it."""
import math
from html import escape

import numpy as np

from hardware.cad.registry import Box, _rotate

AZIMUTH, ELEVATION = 38, 24  # degrees: where the viewer stands, from straight ahead towards the robot's left, and up
STEP = 1.0  # mm between the points of a line that are tested
THROUGH = 0.5  # mm of material in front of a point that hide it; less is the surface the point is on
MARGIN, STROKE = 12, 2


def write(parts, title):
    """SVG text. One unit is one millimetre seen from the front of the drawing."""
    solids = [p for p in parts if p.solid]
    towards, right, up = _view()
    runs = []
    for part in solids:
        for points in _edges(part, towards):
            hidden = np.zeros(len(points), bool)
            for other in solids:
                hidden |= _behind(points, other, towards)
            straight = np.allclose(points[len(points) // 2], (points[0] + points[-1]) / 2)
            for run in _visible(~hidden):
                seen = points[[run[0], run[-1]]] if straight else points[run]
                runs.append(np.stack([seen @ right, -(seen @ up)], axis=1))
    everything = np.concatenate(runs)
    low, size = everything.min(0) - MARGIN, np.ptp(everything, axis=0) + 2 * MARGIN
    path = "".join("M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in run - low) for run in runs)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size[0]:.0f} {size[1]:.0f}" role="img" fill="none" stroke="currentColor" '
        f'stroke-width="{STROKE}" stroke-linecap="round" stroke-linejoin="round">\n'
        f"<!-- Generated from hardware/robot.yaml by make generate. Do not edit. -->\n<title>{escape(title)}</title>\n"
        f'<path d="{path}"/>\n</svg>\n'
    )


def _view():
    """Unit vectors in robot axes: towards the viewer, and the right and up of the drawing."""
    a, e = math.radians(AZIMUTH), math.radians(ELEVATION)
    towards = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
    right = np.array([-math.sin(a), math.cos(a), 0.0])
    return towards, right, np.cross(towards, right)


def _turn(part):
    """Rotation matrix: the part's own axes as columns."""
    return np.array([_rotate(axis, part.rpy) for axis in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]).T


def _edges(part, towards):
    """Every edge as an array of points close to each other, in the robot frame."""
    turn, lines = _turn(part), []
    if isinstance(part.primitive, Box):
        half = np.array(part.primitive.size) / 2
        for axis in range(3):
            for s in (-1, 1):
                for t in (-1, 1):
                    start = half * np.insert([s, t], axis, -1)
                    end = start.copy()
                    end[axis] *= -1
                    lines.append(_line(start, end))
    else:
        axis = "xyz".index(part.primitive.axis)
        u, v = (np.eye(3)[(axis + k) % 3] * part.primitive.radius for k in (1, 2))
        along = np.eye(3)[axis] * part.primitive.height / 2
        angles = np.linspace(0, 2 * math.pi, 97)[:, None]
        rim = np.cos(angles) * u + np.sin(angles) * v
        lines += [rim - along, rim + along]
        eye = turn.T @ towards  # the outline: where the surface turns away from the viewer
        outline = np.cross(eye, along)
        if np.linalg.norm(outline) > 1e-6:
            outline *= part.primitive.radius / np.linalg.norm(outline)
            lines += [_line(s * outline - along, s * outline + along) for s in (-1, 1)]
    return [line @ turn.T + part.pos for line in lines]


def _line(start, end):
    count = max(3, math.ceil(np.linalg.norm(end - start) / STEP) + 1)
    return start + np.linspace(0, 1, count)[:, None] * (end - start)


def _behind(points, part, towards):
    """Which points have this part between them and the viewer."""
    turn = _turn(part)
    local, ray = (points - part.pos) @ turn, towards @ turn
    if isinstance(part.primitive, Box):
        enter, leave = _slabs(local, ray, np.array(part.primitive.size) / 2, range(3))
    else:
        axis = "xyz".index(part.primitive.axis)
        half = np.full(3, part.primitive.height / 2)
        enter, leave = _slabs(local, ray, half, [axis])
        side = [(axis + 1) % 3, (axis + 2) % 3]
        p, d = local[:, side], ray[side]
        a, b, c = d @ d, p @ d, (p * p).sum(1) - part.primitive.radius**2
        root = np.sqrt(np.maximum(b * b - a * c, 0))
        enter, leave = np.maximum(enter, (-b - root) / a), np.minimum(leave, (-b + root) / a)
    return leave - np.maximum(enter, 0) > THROUGH


def _slabs(points, ray, half, axes):
    """Where a ray from each point towards the viewer enters and leaves the space between pairs of planes."""
    enter, leave = np.full(len(points), -np.inf), np.full(len(points), np.inf)
    for i in axes:
        ends = np.sort(np.stack([(-half[i] - points[:, i]) / ray[i], (half[i] - points[:, i]) / ray[i]]), axis=0)
        enter, leave = np.maximum(enter, ends[0]), np.minimum(leave, ends[1])
    return enter, leave


def _visible(seen):
    """Runs of at least two visible points, as index arrays."""
    index = np.flatnonzero(seen)
    return [run for run in np.split(index, np.flatnonzero(np.diff(index) > 1) + 1) if len(run) > 1]
