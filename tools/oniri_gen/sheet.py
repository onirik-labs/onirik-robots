"""A drawing on paper: views, dimension lines, notes and a title block, as SVG text. pdf.py makes a PDF of the same sheet.

One unit is one millimetre on paper, so a print at 100 % has the scale that the title block names, on A4 and on US Letter. Everything is one colour, currentColor, so
each page can set it. Nothing here knows about the robot: part() only notes which part a line belongs to, for the page where one can tap it.
"""
import math
from contextlib import contextmanager
from dataclasses import dataclass, field
from html import escape

from .words import ENGLISH, Words

LONGEST = 279  # mm: US Letter is 216 x 279 and A4 is 210 x 297, and a sheet has to fit on both
WIDTH, BORDER, PAD = 210, 6, 5
TEXT, LINE = 3.6, 5.0  # height of the letters, and from one line of text to the next
LEVEL = 7.0  # from the part to its first dimension line, and from there to the next
HEAVY, THICK, THIN = 1.2, 0.5, 0.18
ARROW = 2.4
BALLOON = 5.8  # across
LETTER = 0.56  # width of a letter, as a share of its height: more than most need, because each page brings its own font


def width(text, size=TEXT):
    return LETTER * size * len(text)


def wrap(text, room, size=TEXT):
    lines = [""]
    for word in text.split():
        longer = f"{lines[-1]} {word}".strip()
        if width(longer, size) <= room or not lines[-1]:
            lines[-1] = longer
        else:
            lines.append(word)
    return lines


@dataclass(frozen=True)
class View:
    """Where a view of the part lies on the sheet. (u, v) are millimetres of the part, v up."""

    sheet: "Sheet"
    left: float  # on the sheet, of u0
    low: float  # on the sheet, of v0
    scale: float
    u0: float = 0.0
    v0: float = 0.0

    def at(self, u, v):
        return self.left + (u - self.u0) * self.scale, self.low - (v - self.v0) * self.scale

    def box(self, u1, v1, u2, v2, style="thick", shade=False):
        self.outline([(u1, v1), (u2, v1), (u2, v2), (u1, v2)], style, shade)

    def outline(self, points, style="thick", shade=False):
        self.sheet.path([self.at(*p) for p in points], style, closed=True, shade=shade)

    def line(self, a, b, style="thin"):
        self.sheet.path([self.at(*a), self.at(*b)], style)

    def circle(self, u, v, diameter, style="thick"):
        self.sheet.circle(*self.at(u, v), diameter / 2 * self.scale, style)

    def cross(self, u, v, reach):
        """Centre lines of something round, reach millimetres of the sheet to each side."""
        x, y = self.at(u, v)
        self.sheet.path([(x - reach, y), (x + reach, y)], "axis")
        self.sheet.path([(x, y - reach), (x, y + reach)], "axis")

    def mark(self, u, v):
        """The place of a hole that has no size yet: a cross in a dashed square, so that nobody takes it for a hole of that size."""
        x, y = self.at(u, v)
        self.cross(u, v, 4)
        self.sheet.path([(x - 2.5, y - 2.5), (x + 2.5, y - 2.5), (x + 2.5, y + 2.5), (x - 2.5, y + 2.5)], "dashed", closed=True)

    def across(self, u1, u2, v, level=1, label=""):
        """Dimension from u1 to u2, above v, or below it if level is negative."""
        self._dimension(self.at(u1, v), self.at(u2, v), (0, -math.copysign(1, level)), abs(level), u2 - u1, label)

    def along(self, v1, v2, u, level=1, label=""):
        """Dimension from v1 to v2, to the right of u, or to the left if level is negative."""
        self._dimension(self.at(u, v1), self.at(u, v2), (math.copysign(1, level), 0), abs(level), v2 - v1, label)

    def _dimension(self, a, b, out, level, value, label):
        sheet, away = self.sheet, level * LEVEL
        for x, y in (a, b):
            sheet.path([(x + out[0], y + out[1]), (x + out[0] * (away + 1), y + out[1] * (away + 1))], "thin")
        a, b = ((x + out[0] * away, y + out[1] * away) for x, y in (a, b))
        text = sheet.say.number(value) + (f" {label}" if label else "")
        sheet.dimensions.append(round(value, 4))
        span, flat = math.dist(a, b), a[1] == b[1]
        along = ((b[0] - a[0]) / span, (b[1] - a[1]) / span)
        if inside := span >= width(text) + 1:
            middle = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        else:  # no room: the words stand past the second end
            reach = (ARROW * 2 if span < 2.5 * ARROW else 0) + width(text) / 2 + 1
            middle = b[0] + along[0] * reach, b[1] + along[1] * reach
        outside = span < 2.5 * ARROW
        for (x, y), sign in ((a, 1), (b, -1)):
            sheet.arrow(x, y, *(sign * (-1 if outside else 1) * d for d in along))
        tail = ARROW * 2 if outside else 0
        end = tail if inside else max(tail, abs(reach) + width(text) / 2)
        sheet.path([(a[0] - along[0] * tail, a[1] - along[1] * tail), (b[0] + along[0] * end, b[1] + along[1] * end)], "thin")
        if flat:
            sheet.text(middle[0], middle[1] - 1, text, "middle")
        else:
            sheet.text(middle[0] - 1, middle[1], text, "middle", turned=True)

    def point_at(self, u, v, x, y, lines):
        """Words at (x, y) on the sheet with a line to a place on the part."""
        a = self.at(u, v)
        right = x >= a[0]
        self.sheet.path([a, (x - 1 if right else x + 1, y), (x, y)], "thin")
        self.sheet.arrow(*a, *_unit((x - a[0], y - a[1])))
        for row, line in enumerate(lines):
            self.sheet.text(x + (1 if right else -1), y + TEXT * 0.35 + row * LINE, line, "start" if right else "end")


def _unit(d):
    length = math.hypot(*d)
    return d[0] / length, d[1] / length


@dataclass
class Sheet:
    title: str
    say: Words = ENGLISH
    lines: list = field(default_factory=list)  # (style, points, closed, part)
    circles: list = field(default_factory=list)  # (x, y, radius, style, part)
    words: list = field(default_factory=list)  # (x, y, text, anchor, size, bold, turned)
    dimensions: list = field(default_factory=list)  # every value that a dimension line shows, in mm, not rounded for print
    y: float = BORDER + PAD  # where the next block starts
    height: int = 0  # known after finish()
    _part: str | None = None

    @contextmanager
    def part(self, id):
        """What is drawn inside belongs to this part."""
        before, self._part = self._part, id
        yield
        self._part = before

    @property
    def parts(self):
        """Every part that has a shape here, in the order in which they are drawn."""
        return list(dict.fromkeys(part for *_, part in [*self.lines, *self.circles] if part))

    def path(self, points, style, closed=False, shade=False):
        """The style shade has no line around it."""
        self.lines += [(kind, tuple(points), closed, self._part) for kind in ([style, "shade"] if shade else [style])]

    def circle(self, x, y, radius, style):
        self.circles.append((x, y, radius, style, self._part))

    def arrow(self, x, y, dx, dy):
        """Its point is at (x, y) and it lies in the direction (dx, dy) from there."""
        wide = ARROW / 6
        base = x + dx * ARROW, y + dy * ARROW
        self.path([(x, y), (base[0] - dy * wide, base[1] + dx * wide), (base[0] + dy * wide, base[1] - dx * wide)], "arrow", closed=True)

    def text(self, x, y, text, anchor="start", size=TEXT, bold=False, turned=False):
        self.words.append((x, y, text, anchor, size, bold, turned))

    def balloon(self, x, y, text):
        self.circle(x, y, BALLOON / 2, "thin")
        self.text(x, y + TEXT * 0.36, text, "middle", bold=True)

    def banner(self, text, why):
        """A warning that nobody can miss, across the sheet."""
        left, right, high = BORDER + PAD, WIDTH - BORDER - PAD, 19
        self.path([(left, self.y), (right, self.y), (right, self.y + high), (left, self.y + high)], "heavy", closed=True)
        self.text(WIDTH / 2, self.y + 10, text, "middle", size=9, bold=True)
        self.text(WIDTH / 2, self.y + 16, why, "middle")
        self.y += high + LINE

    def caption(self, text):
        """Name of the view below it."""
        self.text(BORDER + PAD, self.y + TEXT, text, bold=True)
        self.y += LINE + 2

    def notes(self, lines, left=BORDER + PAD, room=WIDTH - 2 * (BORDER + PAD), bullet="", y=None):
        """Paragraphs. Without y they go below everything so far. Returns where they end."""
        flow = y is None
        at = self.y if flow else y
        indent = 3.5 if bullet else 0
        for text in lines:
            for row, line in enumerate(wrap(text, room - indent)):
                if bullet and row == 0:
                    self.text(left, at + TEXT, bullet)
                self.text(left + indent, at + TEXT, line)
                at += LINE
            at += 0.8
        if flow:
            self.y = at
        return at

    def table(self, head, rows, columns, left=BORDER + PAD, row=LINE + 1):
        """columns: (width, anchor) of each column. row: height of one. Goes below everything so far."""
        right = left + sum(w for w, _ in columns)
        for index, cells in enumerate([head, *rows]):
            x = left
            for (wide, anchor), cell in zip(columns, cells, strict=True):
                if width(str(cell)) > wide:
                    raise ValueError(f"{self.title}: {cell!r} does not fit in its column")
                if cell != "":
                    self.text(x if anchor == "start" else x + wide - 2, self.y + row - 1.6, str(cell), anchor, bold=index == 0)
                x += wide
            self.y += row
            self.path([(left, self.y - 0.6), (right, self.y - 0.6)], "thin")
        self.y += 2

    def finish(self, facts, note=None):
        """The title block with its facts, (label, value), a note, and the border. Nothing can be drawn after it."""
        left, right, row = BORDER, WIDTH - BORDER, 11.0
        self.y += 2
        self.path([(left, self.y), (right, self.y)], "thick")
        self.text(left + PAD, self.y + 7.6, self.title, size=6, bold=True)
        self.text(right - PAD, self.y + 7.2, note or self.say("All dimensions in millimetres"), "end")
        self.y += row
        x, self_rows = left, [[]]
        for label, value in facts:
            wide = max(width(label, 3), width(value)) + 5
            if x + wide > right:
                self_rows.append([])
                x = left
            self_rows[-1].append((label, value, wide))
            x += wide
        for cells in self_rows:
            self.path([(left, self.y), (right, self.y)], "thin")
            spare, x = (right - left - sum(w for *_, w in cells)) / len(cells), left
            for index, (label, value, wide) in enumerate(cells):
                if index:
                    self.path([(x, self.y), (x, self.y + row)], "thin")
                self.text(x + 2.5, self.y + 4.2, label, size=3)
                self.text(x + 2.5, self.y + 9, value, bold=True)
                x += wide + spare
            self.y += row
        height = math.ceil(self.y + BORDER)
        if height > LONGEST:
            raise ValueError(f"{self.title}: {height} mm high, and {LONGEST} fit on paper")
        self.path([(left, BORDER), (right, BORDER), (right, self.y), (left, self.y)], "thick", closed=True)
        self.height = height
        return self

    def svg(self):
        look = {
            "shade": 'fill="currentColor" fill-opacity="0.07" stroke="none"', "heavy": f'stroke-width="{HEAVY}"', "thick": f'stroke-width="{THICK}"',
            "thin": f'stroke-width="{THIN}"', "dashed": f'stroke-width="{1.5 * THIN}" stroke-dasharray="2 1.2"',
            "axis": f'stroke-width="{THIN}" stroke-dasharray="4 0.8 0.8 0.8"', "arrow": 'fill="currentColor" stroke="none"',
        }  # fmt: skip
        out = [
            f'<svg xmlns="http://www.w3.org/2000/svg" lang="{self.say.lang}" width="{WIDTH}mm" height="{self.height}mm" viewBox="0 0 {WIDTH} {self.height}" role="img" '
            'fill="none" stroke="currentColor" stroke-linejoin="round" font-family="sans-serif">',
            "<!-- Generated from hardware/robot.yaml by make generate. Do not edit. -->",
            f"<title>{escape(self.title)}</title>",
        ]
        for part in [*self.parts, None]:
            shapes = []
            for style in look:
                if data := [_data(points, closed) for kind, points, closed, owner in self.lines if (kind, owner) == (style, part)]:
                    shapes.append(f'<path {look[style]} d="{"".join(data)}"/>')
                shapes += [f'<circle {look[style]} cx="{_n(x)}" cy="{_n(y)}" r="{_n(r)}"/>' for x, y, r, kind, owner in self.circles if (kind, owner) == (style, part)]
            out += [f'<g data-part="{part}">', *shapes, "</g>"] if part else shapes
        out.append(f'<g fill="currentColor" stroke="none" font-size="{TEXT}">')
        for x, y, text, anchor, size, bold, turned in self.words:
            more = "" if anchor == "start" else f' text-anchor="{anchor}"'
            more += "" if size == TEXT else f' font-size="{size}"'
            more += ' font-weight="700"' if bold else ""
            more += f' transform="rotate(-90 {_n(x)} {_n(y)})"' if turned else ""
            out.append(f'<text x="{_n(x)}" y="{_n(y)}"{more}>{escape(text)}</text>')
        return "\n".join([*out, "</g>", "</svg>", ""])


def _data(points, closed):
    return "M" + "L".join(f"{_n(x)} {_n(y)}" for x, y in points) + ("Z" if closed else "")


def _n(value):
    return f"{round(value, 2) + 0.0:g}"
