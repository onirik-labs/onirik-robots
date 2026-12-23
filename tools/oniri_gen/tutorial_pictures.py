"""The pictures of the build and wiring tutorials, as SVG text, made from the part list of hardware/cad/registry.py and the places of build.yaml.

    robot_view(view, boxes, shapes, old, new, title)   the robot from the front left and above: what is built so far in grey, what a frame adds in colour
    cut_groups(boxes, title)                           the parts of a frame that are only cut, from above, one row for each size with its count
    caster(f)                                          the rear corner from below, with the swivel axis of a caster and the room that its swing needs
    floor(frame, places, before, lit, title)           the floor plate from above: what earlier steps put there in grey, what this one adds in colour
    PAIRS                                              step to its right and wrong pictures

Nothing here types a size: every number comes from robot.yaml or build.yaml through the caller. The pictures have classes and no colours,
like those of motor_pictures.py; docs/src/styles/pictures.css gives them the colours of tokens.css."""
import hashlib
import math

from .motor_pictures import WIDE, Picture, _n, _pair, driver, fuse, stud, supply

HIGH = 250
COS, SIN = math.cos(math.radians(30)), 0.5


def _project(x, y, z):
    """x forward, y left, z up, in mm: seen from the front left and above, so the front is on the left of the picture and the rear on the right."""
    return (y - x) * COS, (x + y) * SIN - z


class View:
    """The same scale and place for every frame of a tutorial, so that a step looks like the one before."""

    def __init__(self, boxes, wide=WIDE, high=HIGH, margin=14):
        points = [_project(*c) for lo, hi in boxes.values() for c in _corners(lo, hi)]
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        self.scale = min((wide - 2 * margin) / (max(xs) - min(xs)), (high - 2 * margin) / (max(ys) - min(ys)))
        self.left = margin + ((wide - 2 * margin) - (max(xs) - min(xs)) * self.scale) / 2 - min(xs) * self.scale
        self.top = margin + ((high - 2 * margin) - (max(ys) - min(ys)) * self.scale) / 2 - min(ys) * self.scale
        self.wide, self.high = wide, high

    def at(self, x, y, z):
        u, v = _project(x, y, z)
        return self.left + u * self.scale, self.top + v * self.scale


def _corners(lo, hi):
    return [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]


def _poly(p, points, look):
    p.path("M" + "L".join(f"{_n(x)} {_n(y)}" for x, y in points) + "Z", look)


def _box(p, view, lo, hi, look):
    """The three faces that one sees: the left side darkest, the front, the top lightest, so that a box reads as a solid."""
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    at = view.at
    _poly(p, [at(x0, y1, z0), at(x1, y1, z0), at(x1, y1, z1), at(x0, y1, z1)], f"{look} face-side")
    _poly(p, [at(x1, y0, z0), at(x1, y1, z0), at(x1, y1, z1), at(x1, y0, z1)], f"{look} face-front")
    _poly(p, [at(x0, y0, z1), at(x1, y0, z1), at(x1, y1, z1), at(x0, y1, z1)], f"{look} face-top")


def _in_front(a, b):
    """True if box a hides part of box b and never the other way round. The viewer looks from +x, +y and +z, so of two boxes that do not
    overlap, the one on the far side of a plane between them is behind. Boxes that touch count as apart."""
    (alo, ahi), (blo, bhi) = a, b
    return any(bhi[k] <= alo[k] + 0.01 for k in range(3))


def _depth_order(boxes, ids):
    """Far boxes first, so that near ones cover them: a topological sort of "is behind", and the distance along the view where it says nothing."""
    depth = {id: sum(boxes[id][0]) + sum(boxes[id][1]) for id in ids}
    behind = {id: {other for other in ids if other != id and _in_front(boxes[id], boxes[other]) and not _in_front(boxes[other], boxes[id])} for id in ids}
    order, left = [], set(ids)
    while left:
        free = [id for id in left if not (behind[id] & left)]
        pick = min(free or left, key=lambda id: (depth[id], id))  # a cycle can only come from boxes that cut into each other
        order.append(pick)
        left.remove(pick)
    return order


def _size(box):
    lo, hi = box
    return tuple(sorted((round(h - l) for l, h in zip(lo, hi)), reverse=True))


def _cm(mm):
    """60 for 600 mm, 0.5 for 5 mm: the cut pictures speak in centimetres (owner, 2026-12-14)."""
    return f"{mm / 10:g}"


def _group(boxes, names, tubes):
    """One row for each thing to cut: tubes by length, other parts by name (a part drawn as two boxes, like a bent plate, is one).
    Returns [(label, size to draw, count)], the longest first."""
    rows = {}
    for id, box in boxes.items():
        key = ("tube", _size(box)) if id in tubes else ("part", names[id].split(",")[0])
        rows.setdefault(key, []).append(box)
    out = []
    for (kind, key), group in rows.items():
        sizes = [_size(box) for box in group]
        size = max(sizes)
        count = max(sizes.count(s) for s in set(sizes))
        if kind == "tube":
            label = f"{count} × tube, {_cm(size[0])} cm"
        elif len(set(sizes)) > 1:  # a bent plate, as an upright and a shelf: its width, then the shelf out and the upright high
            out_x, wide, high = (max(hi[i] for _, hi in group) - min(lo[i] for lo, _ in group) for i in range(3))
            label = f"{count} × {key}, {_cm(wide)} × {_cm(out_x)} + {_cm(high)} cm, bent"
            size = tuple(sorted((round(wide), round(out_x + high), min(min(s) for s in sizes)), reverse=True))  # drawn flat, before the bend
        else:
            label = f"{count} × {key}, {' × '.join(_cm(v) for v in size)} cm"
        out.append((label, size, count))
    return sorted(out, key=lambda r: (-r[1][0], -r[1][1]))


def cut_groups(boxes, names, tubes, title):
    """The parts of a cutting step from above, one row for each size or part, with the count beside it: what to cut, and how many.
    names: id to the part's name; tubes: the ids that are cut from tube, grouped by length."""
    rows = _group(boxes, names, tubes)
    longest = max(size[0] for _, size, _ in rows)
    left, top = 12, 8
    scale = (WIDE - 2 * left) / longest  # the label sits above its row, so the parts get the whole width
    placed, y = [], top
    for label, size, count in rows:
        thick = min(max(size[1] * scale, 5), 60)  # a wide plate is cut short in the picture; its size is in the label
        placed.append((y, label, size, count, thick))
        y += 18 + count * (thick + 3) - 3 + 12
    p = Picture(title, WIDE, y - 12 + top)
    for y, label, size, count, thick in placed:
        p.text(left, y + 13, label, "b", "start")
        for i in range(count):
            p.rect(left, y + 18 + i * (thick + 3), size[0] * scale, thick, 1, "new face-top")
    return p.svg()


def _hull(points):
    points = sorted(set(points))
    if len(points) < 3:
        return points
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])  # noqa: E731
    lower, upper = [], []
    for pt in points:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], pt) <= 0:
            lower.pop()
        lower.append(pt)
    for pt in reversed(points):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], pt) <= 0:
            upper.pop()
        upper.append(pt)
    return lower[:-1] + upper[:-1]


def _cylinder(p, view, lo, hi, axis, look):
    """A wheel or the lidar: its outline, and the end that faces the viewer."""
    middle = [(a + b) / 2 for a, b in zip(lo, hi)]
    k = "xyz".index(axis)
    others = [i for i in range(3) if i != k]
    r = (hi[others[0]] - lo[others[0]]) / 2
    ends = []
    for side in (lo[k], hi[k]):
        ring = []
        for i in range(24):
            point = list(middle)
            point[k] = side
            point[others[0]] += r * math.cos(i * math.pi / 12)
            point[others[1]] += r * math.sin(i * math.pi / 12)
            ring.append(view.at(*point))
        ends.append(ring)
    _poly(p, _hull(ends[0] + ends[1]), look)
    _poly(p, ends[1], f"{look} dim")  # the end with the larger x, y or z faces the viewer


def _notched(p, view, lo, hi, n, look):
    """A thin plate with a square cut from each corner, as the floor plate around the posts: its top, which is all one sees."""
    (x0, y0, _), (x1, y1, z) = lo, hi
    corners = [(x0 + n, y0), (x1 - n, y0), (x1 - n, y0 + n), (x1, y0 + n), (x1, y1 - n), (x1 - n, y1 - n), (x1 - n, y1), (x0 + n, y1),
               (x0 + n, y1 - n), (x0, y1 - n), (x0, y0 + n), (x0 + n, y0 + n)]
    _poly(p, [view.at(x, y, z) for x, y in corners], f"{look} face-top")


def turned(boxes):
    """The boxes of the robot turned over about its length, as one turns it to work under it: the underside on top, the left on the right."""
    top = max(hi[2] for _, hi in boxes.values())
    return {id: ((lo[0], -hi[1], top - hi[2]), (hi[0], -lo[1], top - lo[2])) for id, (lo, hi) in boxes.items()}


def _turn_badge(p, back):
    """A round arrow about a level axis in the top left corner, as the manuals of building toys say "turn it over". back: turn it right way up."""
    cx, cy, r = 34, 30, 16
    p.path(f"M{_n(cx - r)} {_n(cy)}A{r} {_n(r * 0.45)} 0 1 {0 if back else 1} {_n(cx + r)} {_n(cy)}", "go")
    tip = (cx + r, cy) if not back else (cx - r, cy)
    p.path(f"M{_n(tip[0] - 6)} {_n(tip[1] - 5)}L{_n(tip[0])} {_n(tip[1] + 3)}L{_n(tip[0] + 6)} {_n(tip[1] - 5)}Z", "go tip")
    p.rect(cx - 9, cy + 10, 18, 6, 1, "old")


def robot_view(view, boxes, shapes, old, new, title, notches=None, turn=None):
    """boxes: id to (lowest corner, highest corner); shapes: id to the axis of a cylinder, or None for a box;
    notches: id to the size of the square cut from each corner of a plate, in mm. turn: "over" or "back", a badge for a view that changed
    since the frame before."""
    p = Picture(title, view.wide, view.high)
    for id in _depth_order(boxes, [*old, *new]):
        look = "new" if id in new else "old"
        lo, hi = boxes[id]
        if (notches or {}).get(id):
            _notched(p, view, lo, hi, notches[id], look)
        elif shapes.get(id):
            _cylinder(p, view, lo, hi, shapes[id], look)
        else:
            _box(p, view, lo, hi, look)
    if turn:
        _turn_badge(p, turn == "back")
    return p.svg()


def caster(f):
    """The rear right corner of the frame from below. f has the sizes as text and as numbers: pivot_from_rear, pivot_from_side, margin."""
    p = Picture(
        f"The rear corner of the frame from below. The swivel axis of the caster is {f['pivot_from_rear']} mm from the rear edge and {f['pivot_from_side']} mm "
        f"from the side. The wheel and the brake pedal swing around it: their farthest point from the axis, plus {f['margin']} mm, must fit inside both. "
        f"The listing does not give that point: trail and wheel make about {f['swing']} mm, plus the pedal, an estimate", WIDE, 290)
    s = 1.5  # px for each mm: a corner of 200 mm by 148 mm
    x0, y0 = 40, 30  # the corner: the rear edge along the top, the side edge along the left
    with p.group("old"):
        p.rect(x0, y0, 300, 222, 2, "area")
        p.line((x0, y0), (x0 + 300, y0), look="axis")
        p.line((x0, y0), (x0, y0 + 222), look="axis")
    cx, cy = x0 + f["pivot_from_side_mm"] * s, y0 + f["pivot_from_rear_mm"] * s
    with p.group("new"):
        p.circle(cx, cy, 46, "area")
        p.circle(cx, cy, 5)
        p.line((cx, cy), (cx + 32, cy + 32))
    p.line((cx, y0), (cx, cy - 8), look="measure")
    p.line((x0, cy), (cx - 8, cy), look="measure")
    p.text(cx + 8, y0 + (cy - y0) / 2 + 5, f"{f['pivot_from_rear']} mm", "b", "start")
    p.text(x0 + (cx - x0) / 2, cy - 8, f"{f['pivot_from_side']} mm", "b")
    p.text(cx, cy + 66, f"swing about {f['swing']} mm + pedal (estimate)", "hot b")  # inside the corner, under the circle
    p.text(x0 + 6, y0 - 8, "rear edge", "s m", "start")
    p.text(x0 + 150, y0 + 250, f"swing + {f['margin']} mm: inside both edges", "b")
    return p.svg()


# The floor plate from above: the front at the top, the left side at the left, as one looks down into the box from behind.

def _floor_at(frame, place, s, x0, y0):
    """The middle of a place on the plate, in px."""
    return x0 + (frame["width"] - place["from_right_mm"]) * s, y0 + (frame["length"] - place["from_rear_mm"]) * s


CHAR, LINE = 7.6, 15  # the width of a letter of a label (12.5 px, bold) and the height of its line, in px: for the room that a label takes
AREA = (8, 26, 292, 280)  # where the zoomed plate is drawn: left, top, width, height. The whole plate, small, is to the right of it
MIN_MM, PAD_MM = 180, 40  # the smallest piece of the plate that a frame shows, and the room around what it lights


def _window(frame, places, ids, legs):
    """The piece of the plate that a frame shows, in mm from the right and from the rear: the places that it lights and the runs of its
    cable, with room around them, as large as the area allows. None when that is about the whole plate."""
    points = [p for a, b in legs for p in (a, b)]
    xs = [v for id in [*ids, *points] for v in (places[id]["from_right_mm"] - places[id]["size_mm"][1] / 2, places[id]["from_right_mm"] + places[id]["size_mm"][1] / 2)]
    ys = [v for id in [*ids, *points] for v in (places[id]["from_rear_mm"] - places[id]["size_mm"][0] / 2, places[id]["from_rear_mm"] + places[id]["size_mm"][0] / 2)]
    if not xs:
        return None
    (x0, x1), (y0, y1) = (min(xs) - PAD_MM, max(xs) + PAD_MM), (min(ys) - PAD_MM, max(ys) + PAD_MM)
    s = min(AREA[2] / max(x1 - x0, MIN_MM), AREA[3] / max(y1 - y0, MIN_MM))
    w, h = AREA[2] / s, AREA[3] / s  # the shape of the area, around the middle of what is lit
    if w >= frame["width"] * 0.8 and h >= frame["length"] * 0.8:
        return None

    def placed(lo, hi, size, total):
        middle = (lo + hi) / 2
        return min(max(middle - size / 2, 0), max(total - size, 0)) if size < total else (total - size) / 2

    return placed(x0, x1, w, frame["width"]), placed(y0, y1, h, frame["length"]), w, h, s


def _label_box(x, y, text, anchor):
    w = len(text) * CHAR
    left = {"middle": x - w / 2, "start": x, "end": x - w}[anchor]
    return left, y - 11, w, LINE


def _apart(a, b, gap=2):
    return a[0] + a[2] + gap <= b[0] or b[0] + b[2] + gap <= a[0] or a[1] + a[3] + gap <= b[1] or b[1] + b[3] + gap <= a[1]


def _lines(name):
    """A long name in two lines: at its comma, or else at the space nearest its middle."""
    if len(name) * CHAR <= 120 or " " not in name:
        return [name]
    if ", " in name:
        return name.split(", ", 1)
    cut = min((i for i, c in enumerate(name) if c == " "), key=lambda i: abs(i - len(name) / 2))
    return [name[:cut], name[cut + 1:]]


def _labels(boxes, order, lit, bounds, taken):
    """A name beside each place where there is room: the lit ones first, then their neighbours, nearest first. A name never covers another
    word or a box; a lit place without room gets a number, and its name goes under the picture. bounds: the room for words; taken:
    rectangles where no word may stand. Returns (x, y, text, anchor, look), and the numbered names."""
    out, numbered = [], []

    def put(id, lines, look, free=True):
        (x, y, w, h), _ = boxes[id]
        below, above = y + h + 13, y - 4 - LINE * (len(lines) - 1)
        tries = [(x + w / 2, below, "middle"), (x + w / 2, above, "middle"), (x + w + 5, y + h / 2 + 4, "start"), (x - 5, y + h / 2 + 4, "end"),
                 (x, below, "start"), (x + w, below, "end"), (x, above, "start"), (x + w, above, "end")]
        if w >= max(len(t) for t in lines) * CHAR + 6 and h >= LINE * len(lines) + 4:
            tries.insert(0, (x + w / 2, y + h / 2 + 4 - LINE * (len(lines) - 1) / 2, "middle"))
        others = [b[0] for other, b in boxes.items() if other != id]
        for tx, ty, anchor in tries:
            rows = [_label_box(tx, ty + LINE * i, t, anchor) for i, t in enumerate(lines)]
            inside = all(bounds[0] <= r[0] and r[0] + r[2] <= bounds[0] + bounds[2] and bounds[1] <= r[1] and r[1] + r[3] <= bounds[1] + bounds[3] for r in rows)
            if inside and all(_apart(r, t) for r in rows for t in taken) and (not free or all(_apart(r, o, 0) for r in rows for o in others)):
                taken.extend(rows)
                out.extend((tx, ty + LINE * i, t, anchor, look) for i, t in enumerate(lines))
                return True
        return False

    missing = [id for id in order if id in lit and not put(id, _lines(boxes[id][1]), "s b")]
    for n, id in enumerate(missing, 1):
        if not (put(id, [str(n)], "s b") or put(id, [str(n)], "s b", free=False)):
            (x, y, w, h), _ = boxes[id]
            out.append((x + w / 2, y + h / 2 + 4, str(n), "middle", "s b"))
        numbered.append(f"{n}: {boxes[id][1]}")
    for id in order:
        if id not in lit:
            put(id, _lines(boxes[id][1]), "s")
    return out, numbered


def floor(frame, places, before, lit, title, legs_before=(), legs=()):
    """places: id to a place of build.json; before: the places that earlier steps filled, grey; lit: those of this frame, in colour.
    legs: the runs of a cable, as pairs of place ids; legs_before: those of the cables before, faint.
    The frame shows only the piece of the plate around what it lights (audit A4: a whole plate at 390 px made a new part a box of 10 px),
    with the names of the lit places and of their neighbours. The whole plate, small, on the right says where that piece is."""
    window = _window(frame, places, lit, legs)
    if window:
        wx, wy, ww, wh, s = window
        x0, y0 = AREA[0] - (frame["width"] - wx - ww) * s, AREA[1] - (frame["length"] - wy - wh) * s  # where the front left corner of the plate is
        high = AREA[3]
    else:
        s = min(330 / frame["width"], 250 / frame["length"])
        x0, y0, high = (WIDE - frame["width"] * s) / 2, 26, frame["length"] * s
    shown = [id for id in [*before, *lit] if id in places]
    boxes = {}
    for id in shown:
        place = places[id]
        x, y = _floor_at(frame, place, s, x0, y0)
        w, h = max(place["size_mm"][1] * s, 6), max(place["size_mm"][0] * s, 6)
        boxes[id] = ((x - w / 2, y - h / 2, w, h), place["name"])
    left, top, wide = (AREA[0], AREA[1], AREA[2]) if window else (x0, y0, frame["width"] * s)
    seen = {id: b for id, b in boxes.items() if b[0][0] + b[0][2] > left and b[0][0] < left + wide and b[0][1] + b[0][3] > top and b[0][1] < top + high}
    middle = [sum(seen[id][0][k] + seen[id][0][k + 2] / 2 for id in lit if id in seen) / max(len([id for id in lit if id in seen]), 1) for k in (0, 1)]
    near = sorted((id for id in seen if id not in lit), key=lambda id: math.dist(middle, (seen[id][0][0] + seen[id][0][2] / 2, seen[id][0][1] + seen[id][0][3] / 2)))
    words, missing = _labels(seen, [id for id in lit if id in seen] + near, set(lit), (6, top, WIDE - 12 if not window else AREA[0] + AREA[2] - 6, high), [])
    extra = missing + [f"In colour: {places[id]['name']}" for id in lit if id not in seen]
    p = Picture(title, WIDE, top + high + 30 + (LINE * len(extra) + 12 if extra else 0))
    p.text((left + wide / 2) if window else WIDE / 2, 17, "front", "s m")
    p.text((left + wide / 2) if window else WIDE / 2, top + high + 20, "rear", "s m")
    clip = f"floor-{hashlib.sha1(title.encode()).hexdigest()[:10]}"  # ids are unique on a page with many pictures
    if window:
        p.out.append(f'<clipPath id="{clip}"><rect x="{_n(AREA[0])}" y="{_n(AREA[1])}" width="{_n(AREA[2])}" height="{_n(AREA[3])}"/></clipPath><g clip-path="url(#{clip})">')
    with p.group("old"):
        p.rect(x0, y0, frame["width"] * s, frame["length"] * s, 4, "area")
    for id in shown:
        (x, y, w, h), _ = boxes[id]
        with p.group("new" if id in lit else "old"):
            p.rect(x, y, w, h, 2, "" if id in lit else "dim")
    for runs, look in ((legs_before, "data faint"), (legs, "data")):
        for a, b in runs:
            (xa, ya), (xb, yb) = (_floor_at(frame, places[i], s, x0, y0) for i in (a, b))
            p.wire(look, (xa, ya), (xa, yb), (xb, yb))
    if window:
        p.out.append("</g>")
        k = 48 / frame["width"]  # the whole plate, small, and the piece of it that the frame shows
        with p.group("old"):
            p.rect(306, 30, frame["width"] * k, frame["length"] * k, 2, "area")
        p.rect(306 + (frame["width"] - wx - ww) * k, 30 + (frame["length"] - wy - wh) * k, ww * k, wh * k, 1, "box")
    for x, y, text, anchor, look in words:
        p.text(x, y, text, look, anchor)
    for i, text in enumerate(extra):
        p.text(WIDE / 2, top + high + 40 + LINE * i, text, "s b")
    return p.svg()


def _zinc(p, f, right):
    """The end of a galvanised tube, with its zinc layer ground off, or not."""
    with p.group("old"):
        p.rect(20, 54, 110, 40, 2)
    if right:
        p.rect(106, 54, 24, 40, 0, "dim")
        p.text(118, 112, "bare", "b")
    else:
        p.line((20, 54), (130, 54), look="bare")
        p.line((20, 94), (130, 94), look="bare")
        p.text(118, 112, "zinc", "b hot")
    with p.group("new"):
        p.line((150, 36), (134, 70), look="go")
        p.circle(152, 32, 5)


def _cover(p, f, right):
    """The 24 V supply with its terminal cover on, or off."""
    supply(p, 30, 46, 120, 66)
    if not right:
        with p.group("new"):
            p.rect(30, 46, 24, 66, 3, "area")
        p.text(42, 128, "230 V", "b hot")


PAIRS = {
    "weld_bottom": _pair(lambda f, ok: "the zinc is ground off where the tube is welded" if ok else "welding over the zinc layer of a galvanised tube", _zinc),
    "supply": _pair(lambda f, ok: "the terminal cover of the 24 V supply is on" if ok else "the terminal cover is off, and the mains terminals are open", _cover),
}
PAIRS = {id: (lambda draw: lambda: draw({}))(draw) for id, draw in PAIRS.items()}


# The ends of a cable, close up. A wire has the colour of its kind; a wire whose colour is not given is grey.
WIRES = {"red": "plus", "black": "minus"}


def end(card, side, terminal, fit):
    """One end of a cable: the wire, the ring lug or the ferrule or the plug, and the terminal with its name."""
    p = Picture(f"{side} end of cable {card['id']}: {terminal}, with {fit}. The wire: {card['wire']}", 180, 140)
    look = WIRES.get((card["colour"].split(" ") or [""])[0].lower(), "phase")
    p.text(10, 22, f"{side}: {card['id']}", "s m", "start")
    with p.group("old"):
        p.rect(112, 34, 58, 52, 6)
        p.circle(141, 60, 11, "dim")
    p.wire(look, (10, 60), (92, 60))
    with p.group("new"):
        if "lug" in fit.lower():
            p.rect(88, 54, 22, 12, 2)
            p.circle(141, 60, 15, "open")
        elif "ferrule" in fit.lower():
            p.rect(88, 55, 40, 10, 2)
        else:
            p.rect(88, 50, 28, 20, 3)
    p.text(90, 114, terminal, "b" if len(terminal) <= 18 else "b s")
    return p.svg()


def _driver_ends(sign):
    """The wires from a stud to a motor driver, as built: plus over the driver's own fuse to DC+, minus in black to DC-.
    Plus goes over the driver's own fuse first (owner, 2026-12-17). Wrong: DC+ without its fuse, or the wires swapped."""
    def draw(p, f, right):
        if sign == "+":
            stud(p, 22, 71, sign, 12)
            if right:
                p.wire("plus", (34, 71), (44, 71))
                with p.group("new"):
                    fuse(p, 44, 60, 52, 22)
                p.wire("plus", (96, 71), (118, 71))
            else:
                p.wire("plus", (34, 71), (118, 71))
            p.text(92, 118, "own fuse, then DC+" if right else "DC+ without its fuse", "b" if right else "b hot")
        else:
            stud(p, 22, 71, sign, 12)
            with p.group("new"):
                p.wire("minus" if right else "plus", (34, 71), (118, 71))
            p.text(92, 118, "black at DC-" if right else "red at DC-: swapped", "b" if right else "b hot")
        driver(p, 118, 50, f["terminals"], 56, plain=True)
    return draw


def wiring_pairs(terminals):
    """Step of wiring.yaml to its right and wrong pictures."""
    f = {"terminals": terminals}
    made = {
        "ac3": _pair(lambda f, ok: "the terminal cover of the 24 V supply is on, the plug is out" if ok else "the terminal cover is off, and the mains terminals are open", _cover),
        "p3": _pair(lambda f, ok: "the + stud goes to each driver's own fuse, and from that fuse to DC+ with a ferrule" if ok else "a driver's DC+ on the + stud without its fuse", _driver_ends("+")),
        "p2": _pair(lambda f, ok: "the black wire from the - stud goes to DC- of the driver" if ok else "the wires swapped: red at DC- of the driver", _driver_ends("-")),
    }
    return {id: (lambda draw: lambda: draw(f))(draw) for id, draw in made.items()}
