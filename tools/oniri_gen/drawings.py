"""The workshop drawings, and what the build guide says about them. tools/gen_drawings.py writes the files.

Sizes come from robot.yaml, through the part list of hardware/cad/registry.py, and outlines and holes are read from the CAD model, so a drawing
cannot differ from the STEP file of the same part. hardware/assembly/build.yaml adds what the workshop needs and the model does not have: the
tolerances and materials. What nobody has decided or measured yet is an Open: it is listed on the
drawing and in the guide, and no size is made up for it.

    sheets(robot, assembly, speakers, lang)   the drawings; speakers is what words.load() returns
    pack(...)                                 the ones for the welder, in the order of the work
    build(robot, assembly, speakers)          the same facts for the guide and the page with the drawings, see docs/src/data/build.json

Every text on a sheet goes through say(), see words.py.
"""
import math
import unicodedata
from dataclasses import dataclass
from itertools import groupby

from build123d import GeomType

from hardware.cad import registry

from . import assembly as assembly_yaml
from . import cad, derived, dxf, words
from .robot import TBD, SourceError
from .sheet import BALLOON, BORDER, LEVEL, LINE, PAD, TEXT, WIDTH, Sheet, View, width
from .words import SUFFIX, number

SCHEMA = 1
FOLDER = "hardware/generated/drawings"
PUBLISHED = "files/drawings"  # where the site serves them; docs/src/pages/files/drawings reads FOLDER, so there is no copy
DRAFT = "draft"
PACK = "welder-pack"  # the file with the sheets for the welder
LEFT, ROOM = BORDER + PAD, WIDTH - 2 * (BORDER + PAD)
SCALES = ((2, "2:1"), (1, "1:1"), (0.5, "1:2"), (0.2, "1:5"), (0.1, "1:10"))
STEEL = "Steel"  # bom.csv: "Welded steel frame: box, inner cross tubes, floor plate, ..."


@dataclass(frozen=True)
class Open:
    """Something a workshop needs to know and nobody has decided or measured. pointer is its TBD value in robot.yaml, if it has a place there."""

    text: str
    pointer: str | None = None


@dataclass(frozen=True)
class Drawing:
    id: str
    title: str
    parts: tuple[str, ...]
    sheet: Sheet
    dimensions: tuple[float, ...]  # every size on it, in mm
    open: tuple[Open, ...]
    material: str | None = None
    thickness: float | None = None
    quantity: int | None = None
    dxf: str | None = None
    size: tuple[float, float] | None = None  # of a plate, as it lies on the drawing

    @property
    def svg(self):
        return self.sheet.svg()


@dataclass(frozen=True)
class Flat:
    """One side of a plate, measured from its lower left corner."""

    outline: tuple[tuple[float, float], ...]
    holes: tuple[tuple[float, float, float], ...]  # (u, v, diameter), all through

    @property
    def size(self):
        return tuple(max(p[i] for p in self.outline) for i in range(2))


@dataclass(frozen=True)
class CutRow:
    mark: str
    name: str
    length: float
    parts: tuple[str, ...]


@dataclass(frozen=True)
class Measure:
    """A size that the drawings take from a shop page or a guess. Measure the real part before its plate is cut."""

    id: str
    label: str
    value: float | None
    status: str
    pointer: str
    affects: str


class _Robot:
    """The sources that all sheets share."""

    def __init__(self, robot, assembly, speakers, lang):
        self.robot, self.assembly = robot, assembly
        self.speakers, self.say = speakers, speakers[lang]
        self.model = cad.build(robot)
        self.parts = assembly_yaml.parts(robot)
        self.boxes = assembly_yaml.boxes(robot, self.parts)
        self.mm = lambda pointer: registry._mm(robot.num(pointer))
        self.length, self.width, self.height, self.tube = (self.mm(f"/frame/{k}_m") for k in ("length", "width", "height", "tube"))
        self.under = self.box("rail_bottom_left")[0][2]  # underside of the main box, above the ground
        self.low = self.box("under_cross_front")[0][2]  # underside of the inner cross tubes, the same as the box

    def box(self, id):
        """Two corners, measured from the rear end, the right side and the ground."""
        return self.boxes[id]

    def material(self, id):
        return self.assembly["materials"].get(id, STEEL)

    def tbd(self, id):
        return self.model.open.get(id, ())

    def waits(self, id):
        """Is this the drawing of a plate that nobody may cut yet?"""
        return id in self.assembly["wait"]


def warning(say):
    """What stands on the drawing of a plate that waits, and why."""
    return say("Do not cut yet"), say("Wait until the real wheels and casters are measured.")


def sheets(robot, assembly, speakers=None, lang="en"):
    return _sheets(_Robot(robot, assembly, speakers or words.load(), lang))


def _sheets(ctx):
    kinds = (_frame, _under_frame, _welded, _floor_plate, _lidar_shelf, _camera_shelf, _wheel_bracket, _clamp_plate, _floor_layout)
    made = [kind(ctx) for kind in kinds] + [_panel(ctx, p) for p in ctx.parts.values() if p.module]
    known = ctx.parts.keys() | {p.id for p in _places(ctx)}
    if odd := {part for d in made for part in d.sheet.parts} - known:
        raise ValueError(f"nobody knows the part {min(odd)} of a drawing")
    return made


def pack(robot, assembly, made, say):
    """The sheets for the welder: first those that can be made now, then a page that says stop, then those that wait."""
    by_id = {d.id: d.sheet for d in made}
    if unknown := {*assembly["welder"], *assembly["wait"]} - by_id.keys():
        raise SourceError(f"{assembly_yaml.NAME}: there is no drawing {min(unknown)}")
    waiting = [by_id[id] for id in assembly["wait"]]
    if not waiting:
        return [by_id[id] for id in assembly["welder"]]
    stop = Sheet(warning(say)[0], say)
    stop.banner(*warning(say))
    stop.caption(say("The drawings on the next pages are not final:"))
    stop.notes([sheet.title for sheet in waiting], bullet="•")
    stop.notes([say("You get new ones when the parts are measured. Please do not cut, drill or weld these plates before that.")])
    facts = [(say("Robot"), f"{robot.get('/name')} {robot.get('/version').upper()}"), (say("Revision"), robot.get("/revision")), (say("Status"), say("draft"))]
    return [by_id[id] for id in assembly["welder"]] + [stop.finish(facts)] + waiting


def cut_list(robot):
    """The tubes of the frame, longest first, with a letter for each length; the inner cross tubes get their own, for their own sheet."""
    tubes = [p for p in registry.parts(robot) if p.builder == "base:square_tube"]
    tubes.sort(key=lambda p: (-max(p.primitive.size), p.id.startswith("under_")))
    names = {"rail": "Long tubes, front to back", "cross": "Cross tubes, between the long ones", "post": "Corner posts, between bottom and top",
             "under": "Inner cross tubes"}  # fmt: skip
    rows = []
    for (_, length, _), group in groupby(tubes, key=lambda p: (p.builder, max(p.primitive.size), p.id.startswith("under_"))):
        group = list(group)
        kinds = list(dict.fromkeys(names[p.id.split("_")[0]] for p in group))
        rows.append(CutRow("ABCDEF"[len(rows)], "; ".join(kinds), length, tuple(p.id for p in group)))
    return rows


def inches(mm):
    return f"{mm / 25.4:.2f}"


def section(robot, say=words.ENGLISH):
    tube, wall = (registry._mm(robot.num(f"/frame/{k}_m")) for k in ("tube", "tube_wall"))
    return say.size((tube, tube, wall))


def measures(robot):
    """Sizes of bought parts that other sizes hang on."""
    mm = lambda pointer: registry._mm(robot.num(pointer))  # noqa: E731
    rows = [
        Measure("wheel_diameter", "Diameter of the drive wheel", mm("/drive/wheel/diameter_m"), robot.get("/drive/wheel/status"),
                "/drive/wheel/diameter_m", "Where the axle sits in the slot of the wheel brackets"),
        Measure("wheel_offset", "Drive wheel: from the face that is bolted on to the side of the tyre", mm("/drive/wheel_gap_m"), robot.get("/drive/status"),
                "/drive/wheel_gap_m", "The space between the tyre and the wheel bracket"),
        Measure("caster_height", "Height of the caster, from the ground to the top of its plate", mm("/casters/height_m"), robot.get("/casters/status"),
                "/casters/height_m", "The height of the frame, and where the axle sits in the slot"),
        Measure("caster_bolts", "Spacing of the four bolt holes of the caster", None, _status(robot, "/casters", "bolt_pattern_m"),
                "/casters/bolt_pattern_m", "The holes in the caster pads and the frame"),
    ]  # fmt: skip
    return [row for row in rows if row.status != "measured"]


def _status(robot, block, key):
    return TBD if robot.get(f"{block}/{key}") == TBD else robot.get(f"{block}/status")


def build(robot, assembly, speakers=None):
    """What the guide and the page with the drawings read, as a dictionary."""
    speakers = speakers or words.load()
    ctx = _Robot(robot, assembly, speakers, "en")
    made, rows, steps = _sheets(ctx), cut_list(robot), assembly["steps"]
    frame = {k: registry._mm(robot.num(f"/frame/{k}_m")) for k in ("length", "width", "height")}
    listed = {item.pointer for sheet in made for item in sheet.open if item.pointer}
    if missing := [pointer for pointer in robot.tbd() if pointer not in listed]:
        raise ValueError(f"no drawing says that {missing[0]} is still open")
    known = {d.id for d in made}
    if unknown := ({id for step in steps.values() for id in step.get("drawings", [])} | set(assembly["wait"]) | set(assembly["welder"])) - known:
        raise SourceError(f"{assembly_yaml.NAME}: there is no drawing {min(unknown)}")
    expect, places = assembly["expect"], _places(ctx)
    materials = {d.material for d in made if d.material}
    return {
        "schema": SCHEMA,
        "revision": robot.get("/revision"),
        "status": DRAFT,
        "folder": FOLDER,
        "drawings": [{
            "id": d.id,
            "title": d.title,
            "parts": list(d.parts),
            "material": d.material,
            "size_mm": [_whole(v) for v in (*d.size, d.thickness)] if d.size else None,
            "thickness_mm": d.thickness,
            "quantity": d.quantity,
            "wait": d.id in assembly["wait"],
            "shows": d.sheet.parts,
            "files": files(d.id) | ({"dxf": f"{PUBLISHED}/{d.id}.dxf"} if d.dxf else {}),
            "open": [item.text for item in d.open],
        } for d in made],
        "welder": {"drawings": assembly["welder"] + assembly["wait"], "files": {lang: f"{PUBLISHED}/{PACK}{end}.pdf" for lang, end in SUFFIX.items()}},
        "cut_list": {
            "material": robot.get("/frame/material"),
            "section_mm": section(robot),
            "rows": [{"mark": r.mark, "name": r.name, "length_mm": _whole(r.length), "length_in": inches(r.length), "quantity": len(r.parts), "parts": list(r.parts)} for r in rows],
            "total_mm": _whole(sum(r.length * len(r.parts) for r in rows)),
        },
        "frame": {f"{k}_mm": _whole(v) for k, v in frame.items()},
        "measure": [{"label": m.label, "expect": expect.get(m.id) or f"{number(m.value)} mm", "affects": m.affects} for m in measures(robot)] + assembly["measure"],
        "undecided": assembly["undecided"],
        "arrival": assembly["arrival"],
        "places": [{
            "number": n, "id": p.id, "name": p.name, "part": p.id if p.id in ctx.parts else None,
            "from_rear_mm": _whole(p.middle[0]), "from_right_mm": _whole(p.middle[1]), "size_mm": [_whole(v) for v in p.size],
        } for n, p in enumerate(places, 1)],
        "steps": {id: {"at": step["at"], "title": step["title"]} | {key: step.get(key, []) for key in assembly_yaml.LISTS} for id, step in steps.items()},
        "es": spanish(speakers["es"], [*derived.STATUSES, *warning(words.ENGLISH), *(d.title for d in made), *sorted(materials), *(p.name for p in ctx.parts.values()), *(p.name for p in places)]),
    }  # fmt: skip


def files(id):
    """What there is of every drawing, by kind and language."""
    return {f"{kind}{end.replace('.', '_')}": f"{PUBLISHED}/{id}{end}.{kind}" for kind in ("svg", "pdf") for end in SUFFIX.values()}


def spanish(say, names):
    """The Spanish words that the page with the drawings shows, by the English ones."""
    return {name: say(name) for name in dict.fromkeys(names)} | words.on_page(say)


def _whole(value):
    value = round(value, 2)
    return int(value) if value == int(value) else value


# Reading the CAD model


def flat(shape, u, v):
    """The side of a plate with the axes u and v (0, 1 and 2 are x, y and z)."""
    axis = 3 - u - v
    normal = lambda face: abs(tuple(face.normal_at())[axis]) > 0.999  # noqa: E731
    face = max((f for f in shape.faces() if f.geom_type == GeomType.PLANE and normal(f)), key=lambda f: f.area)
    ends = {}
    for edge in face.outer_wire().edges():
        if edge.geom_type != GeomType.LINE:
            raise NotImplementedError("a plate with a round outline")
        a, b = (_round(tuple(edge @ t)) for t in (0, 1))
        for p, q in ((a, b), (b, a)):
            ends.setdefault((p[u], p[v]), []).append((q[u], q[v]))
    first = min(ends, key=lambda p: (p[1], p[0]))
    outline, last = [first], None
    step = min(ends[first], key=lambda p: math.atan2(p[1] - first[1], p[0] - first[0]))  # anticlockwise
    while step != first:
        last = outline[-1]
        outline.append(step)
        step = next(p for p in ends[step] if p != last)
    low = tuple(min(p[i] for p in outline) for i in range(2))
    thick = shape.bounding_box().size
    through = [(c[u] - low[0], c[v] - low[1], d) for c, d, depth in _bores(shape, axis) if math.isclose(depth, tuple(thick)[axis], abs_tol=1e-3)]
    return Flat(tuple((_tidy(x - low[0]), _tidy(y - low[1])) for x, y in outline), tuple(sorted((_tidy(x), _tidy(y), d) for x, y, d in through)))


def _bores(shape, axis):
    """Round holes along an axis: centre, diameter and depth."""
    found = set()
    for face in shape.faces().filter_by(GeomType.CYLINDER):
        if abs(tuple(face.axis_of_rotation.direction)[axis]) > 0.999:
            box = face.bounding_box()
            found.add((_round(tuple(box.center())), _tidy(2 * face.radius), _tidy(tuple(box.size)[axis])))
    return sorted(found)


def _round(values):
    return tuple(_tidy(v) for v in values)


def _tidy(value):
    return round(value, 4) + 0.0


def _turned(side):
    """The same plate, turned over."""
    wide = side.size[0]
    return tuple(sorted((_tidy(wide - u), v, d) for u, v, d in side.holes))


# Pieces of a sheet


def _scale(size, room, largest=2):
    """The largest usual scale at which it fits."""
    for factor, name in SCALES:
        if factor <= largest and all(s * factor <= r for s, r in zip(size, room)):
            return factor, name
    raise ValueError(f"{size} mm does not fit on a sheet")


def _view(sheet, size, scale, left, above):
    """A view with room for the dimension lines above it. Its lower left corner is (0, 0)."""
    return View(sheet, left, sheet.y + above * LEVEL + 2 + size[1] * scale, scale)


def _below(sheet, view, levels):
    """Go on under a view and its dimension lines."""
    sheet.y = view.low + levels * LEVEL + 5


def _facts(ctx, scale, material=None, thickness=None, quantity=None):
    say = ctx.say
    facts = [(say("Material"), material and say(material)), (say("Thickness"), thickness and say.number(thickness)), (say("Quantity"), quantity and str(quantity))]
    facts += [(say("Robot"), f"{ctx.robot.get('/name')} {ctx.robot.get('/version').upper()}"), (say("Revision"), ctx.robot.get("/revision")), (say("Status"), say("draft"))]
    return [(k, v) for k, v in facts if v] + [(say("Projection"), say("third angle")), (say("Scale"), scale)]


def _list_open(sheet, items):
    if items:
        sheet.text(LEFT, sheet.y + TEXT, sheet.say("Not set yet"), bold=True)
        sheet.y += LINE + 1
        sheet.notes([item.text for item in items], bullet="•")


def _name(part):
    return part.name.split(",")[0]


# The sheets


def _frame(ctx):
    say, rows = ctx.say, cut_list(ctx.robot)
    sheet = Sheet(say("Frame: tubes and cut list"), say)
    mark = {id: row.mark for row in rows for id in row.parts if not id.startswith("under_")}  # those have a sheet of their own
    L, W, H, T = ctx.length, ctx.width, ctx.height, ctx.tube
    scale, name = _scale((L, W + H), (ROOM - 5 * LEVEL, 170))

    def tubes(view, level, axes, drop):
        for id, letter in mark.items():
            low, high = ctx.box(id)
            if level(id):
                a, b = ((low[i] - d, high[i] - d) for i, d in zip(axes, drop))
                with sheet.part(id):
                    view.box(a[0], b[0], a[1], b[1], shade=True)
                yield id, letter, view.at((a[0] + a[1]) / 2, (b[0] + b[1]) / 2)

    sheet.caption(say("Seen from above, the front is on the right"))
    top = _view(sheet, (L, W), scale, LEFT + 2.5 * LEVEL, 1)
    for _, letter, at in list(tubes(top, lambda id: "top" in id, (0, 1), (0, 0))):
        sheet.balloon(*at, letter)
    top.across(0, L, W)
    top.along(0, W, L)
    top.along(W - T, W, 0, -1)
    _below(sheet, top, 0)
    sheet.caption(say("Seen from the right side, the front is on the right"))
    side = _view(sheet, (L, H), scale, LEFT + 2.5 * LEVEL, 0)
    for _, letter, at in list(tubes(side, lambda id: id.endswith("right"), (0, 2), (0, ctx.under))):
        sheet.balloon(*at, letter)
    side.along(0, H, L)
    side.along(0, T, 0, -1)
    side.along(T, H - T, 0, -1)
    caps = sum(p.id.startswith("cap_") for p in ctx.parts.values())  # beside the view: the notes under it fill the page
    side.point_at(L, H - T / 2, side.at(L, H)[0] + 2 * LEVEL + 4, side.at(L, H)[1] + 4,
                  [say("End cap, {material}", material=say(ctx.robot.get("/frame/end_caps/material"))), say("{count} in all, after paint", count=caps)])
    _below(sheet, side, 0)
    sheet.y -= 2  # the notes have to fit on the paper
    rows = [r for r in rows if set(r.parts) & mark.keys()]
    _cut_table(sheet, rows)
    total = sum(r.length * len(r.parts) for r in rows)
    diagonal = math.hypot(L, W)
    value = ctx.assembly.value
    sheet.notes([
        say("Square tube {section}, {total} in all without what the saw takes. Lengths within {within}.", section=section(ctx.robot, say), total=total, within=value("tolerance")),
        say("Both diagonals, bottom and top: {diagonal} at the outer corners, within {within}. Flat within {flat}.",
            diagonal=diagonal, within=value("diagonal_tolerance"), flat=value("flatness")),
        say("Corners: tack, measure, then weld all along the joint. Not set yet: how thick the welds are."),
        say("Galvanised tube gives toxic fumes. Grind the zinc off at every joint before you weld."),  # also in build.yaml, but the welder has only this sheet
    ])  # fmt: skip
    items = (Open(say("The thickness of the welds.")),)
    sheet.finish(_facts(ctx, name, ctx.robot.get("/frame/material"), quantity=1))
    return Drawing("frame", sheet.title, tuple(mark), sheet, tuple(sheet.dimensions), items, ctx.robot.get("/frame/material"), quantity=1)


def _cut_table(sheet, rows):
    say = sheet.say
    inch = lambda mm: f"({inches(mm)})" if say.lang == "en" else f"({inches(mm)})".replace(".", ",")  # noqa: E731
    head = ("", say("Tubes to cut"), say("Length"), say("(inches)"), say("Quantity"))
    sheet.table(head, [(r.mark, "; ".join(map(say, r.name.split("; "))), say.number(r.length), inch(r.length), len(r.parts)) for r in rows],
                ((8, "start"), (92, "start"), (24, "end"), (26, "end"), (26, "end")), row=LINE)  # fmt: skip


def _under_frame(ctx):
    """The three inner cross tubes of the bottom rectangle, with their spacers, seen from above as the welder lays them out."""
    say, rows = ctx.say, cut_list(ctx.robot)
    sheet = Sheet(say("Inner cross tubes"), say)
    mark = {id: row.mark for row in rows for id in row.parts if id.startswith("under_")}
    spacers = [id for id in ctx.parts if id.startswith("under_spacer_")]
    L, W = ctx.length, ctx.width
    gap = ctx.mm("/frame/under_frame/gap_m")
    scale, name = _scale((L, W), (ROOM - 5 * LEVEL, 150))
    sheet.caption(say("Seen from above, the front is on the right"))
    view = _view(sheet, (L, W), scale, LEFT + 2.5 * LEVEL, 1)
    for id in ("rail_bottom_left", "rail_bottom_right", "cross_bottom_front", "cross_bottom_rear"):
        low, high = ctx.box(id)
        with sheet.part(id):
            view.box(low[0], low[1], high[0], high[1], "dashed")
    for id in [*mark, *spacers]:
        low, high = ctx.box(id)
        with sheet.part(id):
            view.box(low[0], low[1], high[0], high[1], shade=True)
        if id in mark:
            sheet.balloon(*view.at((low[0] + high[0]) / 2, (low[1] + high[1]) / 2), mark[id])
    rear, front, middle = ctx.box("under_cross_rear"), ctx.box("under_cross_front"), ctx.box("under_cross_middle")
    view.across(0, L, W)
    view.across(0, rear[0][0], 0, -1)  # below the view: above it they ran into the caption
    view.across(front[1][0], L, 0, -1)
    view.across(0, middle[0][0], 0, -2)
    view.along(0, W, L)
    view.along(front[0][1], front[1][1], L, 2)
    _below(sheet, view, 2)
    _cut_table(sheet, [r for r in rows if set(r.parts) & mark.keys()])
    sheet.notes([
        say("Square tube {section}, the same as the box. Three inner cross tubes, in the plane of the bottom rectangle, between the side tubes: one {gap} inside each end tube, one across the middle.",
            section=section(ctx.robot, say), gap=gap),
        say("Spacers: {count} pieces, {gap} long, in the gap at both ends, welded to the end tube and to the cross tube. The gap is open between them.",
            count=len(spacers), gap=gap),
        say("Their underside is flush with the box, {under} above the ground. The dashed tubes are the bottom rectangle of the box.", under=ctx.under),
    ])  # fmt: skip
    items = (Open(say("The section of the spacers: read from photos.")), Open(say("The place of the middle tube: read from a photo.")),
             Open(say("The thickness of the welds.")))
    _list_open(sheet, items)
    sheet.finish(_facts(ctx, name, ctx.robot.get("/frame/material"), quantity=1))
    return Drawing("under-frame", sheet.title, (*mark, *spacers), sheet, tuple(sheet.dimensions), items, ctx.robot.get("/frame/material"), quantity=1)


def _welded(ctx):
    """Where the plates go on the frame."""
    say, L, W = ctx.say, ctx.length, ctx.width
    sheet = Sheet(say("Frame: where the plates are welded"), say)
    plates = ("wheel_bracket_left", "wheel_bracket_right", "caster_pad_left", "caster_pad_right", "lidar_shelf_upright", "lidar_shelf", "camera_shelf_upright", "camera_shelf")
    tubes = [id for row in cut_list(ctx.robot) for id in row.parts if not id.startswith("under_")]
    front, top = ctx.box("lidar_shelf")[1][0], ctx.under + ctx.height
    scale, name = _scale((front, top), (ROOM - 5 * LEVEL, 90))  # 1:5 fits a frame top under 500, and leaves the notes no room

    def draw(view, axes, ids, style, shade=False):
        for id in ids:
            low, high = ctx.box(id)
            with sheet.part(id):
                view.box(low[axes[0]], low[axes[1]], high[axes[0]], high[axes[1]], style, shade)

    sheet.caption(say("Seen from the right side, the front is on the right"))
    side = _view(sheet, (front, top), scale, LEFT + 2.5 * LEVEL, 0)
    wheel, pivot = ctx.parts["wheel_right"], ctx.mm("/casters/pivot/x_m") + L / 2
    axle = wheel.pos[0] + L / 2, wheel.pos[2]
    with sheet.part("wheel_right"):  # before the plates, which are in front of it on the page
        side.circle(*axle, 2 * wheel.primitive.radius, "dashed")
    side.cross(*axle, 5)
    draw(side, (0, 2), [id for id in tubes if id.endswith("right")], "thin", True)
    draw(side, (0, 2), [id for id in plates if not id.endswith("left")], "thick")
    ground = lambda view, end: view.line((-40, 0), (end + 40, 0))  # noqa: E731
    ground(side, front)
    side.line((pivot, 0), (pivot, ctx.low + 15), "axis")
    side.along(0, axle[1], 0, -1)
    side.across(0, pivot, 0, -1)
    side.across(0, axle[0], 0, -2)
    side.along(0, ctx.low, front, 1)
    side.along(0, ctx.box("camera_shelf")[1][2], front, 2)
    side.along(0, top, front, 3)
    side.point_at(pivot, ctx.low - 3, *_plus(side.at(pivot, ctx.low), 10, 9), [say("Swivel axis")])
    _below(sheet, side, 2)
    sheet.y -= 3

    sheet.caption(say("Seen from the front. This view belongs on the right of the one above"))
    start = sheet.y
    face = View(sheet, LEFT + 4 + (ctx.box("wheel_right")[0][1] * -1) * scale, sheet.y + LEVEL + 2 + top * scale, scale)
    draw(face, (1, 2), [id for id in tubes if "front" in id or "rail" in id], "thin", True)
    draw(face, (1, 2), [id for id in plates if "caster" not in id], "thick")
    draw(face, (1, 2), ["wheel_left", "wheel_right"], "dashed")
    ground(face, W)
    bracket, shelf = ctx.box("camera_shelf_upright"), ctx.box("lidar_shelf")
    face.across(0, bracket[0][1], top, 1)
    face.across(bracket[0][1], bracket[1][1], top, 1)
    face.across(0, shelf[0][1], 0, -1)  # below the ground: the shelf lies on the bottom tube, where its dimensions would cross the tubes
    face.across(shelf[0][1], shelf[1][1], 0, -1)
    _below(sheet, face, 1)
    column = face.at(ctx.box("wheel_left")[1][1], 0)[0] + 8
    where = {"left": column, "room": WIDTH - BORDER - 3 - column}
    low, high = ctx.box("wheel_bracket_right")
    value, rear, edge = ctx.assembly.value, ctx.mm("/casters/pad/from_rear_m"), ctx.mm("/casters/pad/from_side_m")
    sheet.y = max(sheet.y, sheet.notes([
        say("Lidar shelf: bent, its upright flat on the front bottom tube, its top level with the floor plate; {out} out in front.",
            out=ctx.mm("/mounts/lidar_shelf/out_m")),
        say("Camera shelf: in a notch of the top front tube."),
        say("Earth stud, M6: inside the rear right post, {high} above the floor plate. No paint.", high=value("stud_above_floor")),
        say("Wheel brackets: {wide} wide, under the bottom side tubes, web flush outside.", wide=high[0] - low[0]),
        say("Caster pads, rubber, not welded: centre {rear} from the rear, {side} from the side.", rear=rear, side=edge),
        say("Not set yet: welds, caster bolts."),
    ], y=start, **where))  # fmt: skip
    items = (Open(say("The thickness of the welds.")),
             Open(say("The bolts through the casters, the pads and the frame: their size.")))
    if registry.plate_miss(ctx.robot):
        items += (Open(say("Rear: the floor plate was measured {measured} off the floor; on the tubes, {under} up, it would be {model}.",
                           measured=ctx.mm("/frame/floor_plate_rear_m"), under=ctx.under, model=ctx.under + ctx.tube)),)  # fmt: skip
    sheet.finish(_facts(ctx, name))
    return Drawing("welded-plates", sheet.title, plates, sheet, tuple(sheet.dimensions), items)


def _plus(at, dx, dy):
    return at[0] + dx, at[1] + dy


def _plate(ctx, ids, axes, draw, items, notes=(), *, material=STEEL, marks=(), caption=None, shown=0, above=1, right=1, left=2, below=1, later=False):
    """A sheet with one side of a flat plate, the one of ids[shown]. draw(view, side) adds the dimensions.

    later: its holes are drilled on assembly, so they are drawn and the cutter's file has none. _flat_sheet's bent: a bent part, with no file for
    the cutter, because the bend allowance is not known."""
    part = ctx.parts[ids[0]]
    side = flat(ctx.model.shapes[ids[0]], *axes)
    for id in ids[1:]:
        other = flat(ctx.model.shapes[id], *axes)
        if other.size != side.size or (other.holes != side.holes and _turned(other) != side.holes and _flipped(other) != side.holes):
            raise ValueError(f"{id} is not the same plate as {ids[0]}: it needs its own drawing")
    thick = part.primitive.size[3 - sum(axes)]
    return _flat_sheet(ctx, _name(part), ids, ids[shown], len(ids), side, thick, draw, items, notes, material, marks, caption, (above, right, left, below), later)


def _flat_sheet(ctx, name, ids, shown, quantity, side, thick, draw, items, notes, material, marks, caption, levels, later=False, bent=False):
    id, say, (above, right, left, below) = name.lower().replace(" ", "-"), ctx.say, levels
    sheet = Sheet(say(name), say)
    if ctx.waits(id):
        sheet.banner(*warning(say))
    scale, drawn = _scale(side.size, (ROOM - (left + right) * LEVEL - 6, 150), 1)
    if caption:
        sheet.caption(caption)
    view = _view(sheet, side.size, scale, LEFT + left * LEVEL + 3, above)
    with sheet.part(shown):
        view.outline(side.outline, shade=True)
        for u, v, diameter in side.holes:
            view.circle(u, v, diameter)
    for u, v, diameter in side.holes:
        view.cross(u, v, diameter / 2 * view.scale + 1.6)
    for u, v in marks:
        view.mark(u, v)
    view.across(0, side.size[0], side.size[1])
    view.along(0, side.size[1], side.size[0])
    draw(view, side)
    _below(sheet, view, below)
    steel = not ids or not ctx.parts[ids[0]].module  # the tolerance is one of the welded frame
    sheet.notes([*notes, say("Sizes within {within}.", within=ctx.assembly.value("tolerance"))] if steel else notes)
    _list_open(sheet, items)
    sheet.finish(_facts(ctx, drawn, material, thick, quantity))
    about = f"{name}, {material.lower()}, {number(thick)} mm, quantity {quantity}"
    stop = [" / ".join(_plain(warning(speak)[0]) for speak in ctx.speakers.values())] if ctx.waits(id) else []
    notes = [*stop, f"{ctx.robot.get('/name')} {ctx.robot.get('/version').upper()} revision {ctx.robot.get('/revision')}, {DRAFT}", about, *(f"NOT SET YET: {i.text}" for i in items)]
    cut = dxf.write(side.outline, () if later else side.holes, marks, notes) if say.lang == "en" and not bent else None  # one file for both languages
    return Drawing(id, sheet.title, tuple(ids), sheet, tuple(sheet.dimensions), tuple(items), material, thick, quantity, cut, side.size)


def _plain(text):
    """In capitals without accents: a DXF file of this kind has only ASCII."""
    return unicodedata.normalize("NFD", text.upper()).encode("ascii", "ignore").decode()


def _flipped(side):
    high = side.size[1]
    return tuple(sorted((u, _tidy(high - v), d) for u, v, d in side.holes))


def _floor_plate(ctx):
    low, high = ctx.box("floor_plate")
    say, cut, value = ctx.say, ctx.mm("/frame/floor_plate/corner_notch_m"), ctx.assembly.value
    small = ctx.assembly["small_parts"]
    later = sorted((small[id]["at"][0] - low[0], small[id]["at"][1] - low[1]) for id in ("cable_hole_right", "cable_hole_left"))

    def draw(view, side):
        view.across(0, cut, 0, -1)
        view.along(0, cut, 0, -1)
        for u, v in later:
            view.circle(u, v, value("floor_hole"), "dashed")
            view.cross(u, v, value("floor_hole") / 2 * view.scale + 1.6)
        view.across(-low[0], later[0][0], 0, -2)  # from the rear end of the frame, as the welder measures: the plate's edge is inset
        view.along(0, later[0][1], side.size[0], 2)
        view.along(later[0][1], later[1][1], side.size[0], 2)

    notes = [
        say("It lies on the four bottom tubes, flush with the outer sides of the frame. The four corner notches, {cut} x {cut}, go around the corner posts.", cut=cut)
        if low[0] == 0 else
        say("It lies on the four bottom tubes, {inside} inside the outer sides of the frame. The four corner notches, {cut} x {cut}, go around the corner posts.",
            inside=low[0], cut=cut),
        say("Welds: {long} long, every {pitch}.", long=value("floor_weld"), pitch=value("floor_weld_pitch")),
        say("The two dashed holes, {wide} wide, are for the motor cables. Drill them after the wheel brackets are welded. They are not in the DXF file.", wide=value("floor_hole")),
        say("The {hole} to the holes is from the rear end of the frame, the same as the rear edge of the plate.", hole=later[0][0])
        if low[0] == 0 else
        say("Their {hole} is from the rear end of the frame, over the axle; the plate's edge is {inset} inside it.", hole=later[0][0] + low[0], inset=low[0]),
    ]
    items = [Open(say("Holes for fixing the electronics and the loops of the battery strap: drill them when the real parts are in place."))]
    return _plate(ctx, ["floor_plate"], (0, 1), draw, items, notes, caption=say("Seen from above, the front is on the right"), right=2, below=2)


def _wheel_bracket(ctx):
    """The web of the bent channel, seen from outside: the slot is square-ended, so it is drawn here and is no round hole of the model."""
    say, ids = ctx.say, ["wheel_bracket_left", "wheel_bracket_right"]
    side = flat(ctx.model.shapes[ids[1]], 0, 2)
    if flat(ctx.model.shapes[ids[0]], 0, 2) != side:
        raise ValueError(f"{ids[0]} is not the same bracket as {ids[1]}: it needs its own drawing")
    low, _ = ctx.box(ids[1])
    pointer = "/drive/wheel_bracket"
    thick, bent = ctx.mm(f"{pointer}/thickness_m"), ctx.mm(f"{pointer}/side_m")
    slot = registry._mm(ctx.robot.vec(f"{pointer}/slot_m"))
    wheel = ctx.parts["wheel_right"]
    axle = wheel.pos[0] + ctx.length / 2 - low[0], wheel.pos[2] - low[2]
    middle = (side.size[0] / 2, side.size[1] / 2)
    corner = (middle[0] - slot[0] / 2, middle[1] - slot[1] / 2, middle[0] + slot[0] / 2, middle[1] + slot[1] / 2)
    clamps = [ctx.box(f"wheel_clamp_right_{end}") for end in ("upper", "lower")]
    clamps = [(a[0] - low[0], a[2] - low[2], b[0] - low[0], b[2] - low[2]) for a, b in clamps]  # inside the web, so dashed from outside
    items = []
    tube, front = low[2] + side.size[1], ctx.mm("/frame/underside_front_m")
    if not registry.slot_miss(ctx.robot) and front != tube:
        now, reach = front - wheel.pos[2], (side.size[1] + slot[1]) / 2
        where = say("at the bottom end of the slot") if now == reach else say("{reach} is the bottom end of the slot", reach=reach)
        items.append(Open(say("Level the robot: move the axle up the slot to {level} below the frame. As built it is {now} below, {where}; the box is {front} "
                              "off the floor here and {tube} at the rear.", level=tube - wheel.pos[2], now=now, where=where, front=front, tube=tube)))  # fmt: skip
    notes = [
        say("Steel plate {thick}, bent into a channel: the web {wide} x {high}, and two sides of {side} bent the same way.", thick=thick, wide=side.size[0], high=side.size[1], side=bent),
        say("The slot, {wide} x {long}, is in the middle of the web. The axle and the motor cable pass it.", wide=slot[0], long=slot[1]),
        say("Dashed: the two clamp plates, inside the web, one above the axle and one below it."),
        say("Weld the top edges under the bottom side tube of the box, centred on the axle, the web flush with the outer side. The left and the right bracket are mirror images."),
        say("No DXF file: the bend allowance is not known."),
    ]  # fmt: skip

    def draw(view, side):
        with view.sheet.part(ids[1]):
            view.box(*corner)
        for clamp in clamps:
            view.box(*clamp, "dashed")
        view.across(corner[0], corner[2], 0, -1)
        view.along(corner[1], corner[3], 0, -1)
        view.across(0, corner[0], 0, -2)
        view.along(0, corner[1], 0, -2)
        if 0 <= axle[1] <= side.size[1]:  # below the bracket while the wheel diameter is open
            view.cross(*axle, 5)
            x, y = view.at(side.size[0], axle[1])
            view.point_at(*axle, x + 2 * LEVEL + 4, y, say("Axle, {high} above\nthe ground", high=wheel.pos[2]).split("\n"))

    return _flat_sheet(ctx, "Wheel bracket", ids, ids[1], len(ids), side, thick, draw, items, notes, ctx.material("wheel_bracket"), [],
                       say("Right bracket, seen from outside, the front is on the right"), (1, 8, 3, 2), bent=True)  # fmt: skip


def _clamp_plate(ctx):
    say, ids = ctx.say, [p for p in ctx.parts if p.startswith("wheel_clamp_")]
    items = [Open(say("The thickness of the plates, and the gap between them: read from a photo."))]
    notes = [say("Two for each wheel, inside the web of the wheel bracket, on the side away from the wheel. They lie across the slot, one just above the axle and "
                 "one just below it, {gap} apart: the motor cable comes out between them.", gap=ctx.mm("/drive/wheel_clamp/gap_m")),
             say("One M6 x 16 socket head screw through the hole in the middle, {hole} for clearance, and the slot, into the end of the motor axle. Not welded.",
                 hole=ctx.mm("/drive/wheel_clamp/hole_m"))]

    def draw(view, side):
        (u, v, wide), = side.holes
        view.across(0, u, 0, -1)
        view.along(0, v, 0, -1)
        view.point_at(u, v, view.at(side.size[0], 0)[0] + 2 * LEVEL + 4, view.at(0, side.size[1])[1] - 4, [say.number(wide)])

    return _plate(ctx, ids, (0, 2), draw, items, notes, material=ctx.material("wheel_clamp"),
                  caption=say("Seen from inside the robot, as it stands"), left=2, right=2)  # fmt: skip


def _lidar_shelf(ctx):
    say = ctx.say

    def notes(thick, wide, high, deep, top):
        return [
            say("Steel plate {thick}, {long} wide, bent: {deep} forward from the front of the frame, then {high} down.", thick=thick, long=wide, high=high, deep=deep),
            say("The upright is welded flat on the front face of the front bottom tube, in the middle of the robot."),
            say("The top of the shelf is level with the top of the floor plate, {high} above the ground.", high=top),
            say("Two holes for M4 on the middle line, {pitch} apart: drill them through the printed lidar plate, the template.", pitch=say.number(ctx.mm("/mounts/lidar_plate_printed/shelf_bolts/pitch_m"))),
            say("The lidar stands on its printed plate, in the middle of the shelf."),
        ]  # fmt: skip

    items = (Open(say("Its place across, in the middle: read from a photo.")),
             Open(say("Which side of the bend is on the tube: read from a photo.")))
    return _bent_shelf(ctx, "lidar-shelf", "Lidar shelf", ("lidar_shelf_upright", "lidar_shelf"), notes, items)


def _panel(ctx, part):
    """A plate of a module."""
    say, spec = ctx.say, ctx.robot.get(part.pointer)
    shape = flat(ctx.model.shapes[part.id], 0, 1)
    items = []
    if not shape.holes:
        items.append(Open(say("How it is fixed to the frame, so it has no holes.")))
    notes, opening = [], (ctx.length - 2 * ctx.tube, ctx.width - 2 * ctx.tube)
    if shape.size == opening:
        items.append(Open(say("The play around it: this is the size of the opening between the top tubes, so it would not go in.")))
    elif shape.size == (ctx.length, ctx.width):
        notes.append(say("It is as large as the frame and lies on the top tubes."))
    return _plate(ctx, [part.id], (0, 1), lambda view, side: None, items, notes, material=spec["material"].capitalize(),
                  caption=say("Seen from above, the front is on the right"), left=0, below=0)  # fmt: skip


def _camera_shelf(ctx):
    say = ctx.say

    def notes(thick, wide, high, deep, top):
        return [
            say("Steel plate {thick}, {long} wide, bent: {high} down from the top of the frame, then {deep} forward.", thick=thick, long=wide, high=high, deep=deep),
            say("The upright stands in a notch of the top front tube, in the middle of the robot, flush with its top."),
            say("Then the top of the shelf is {high} above the ground.", high=top),
            say("No holes."),
        ]  # fmt: skip

    items = (Open(say("How deep the notch in the top front tube is, and the flange of the shelf in it.")),
             Open(say("Camera screw holes: not decided yet, from the printed camera bracket."), "/mounts/camera_shelf/holes"))
    return _bent_shelf(ctx, "camera-shelf", "Camera shelf", ("camera_shelf_upright", "camera_shelf"), notes, items)


def _bent_shelf(ctx, id, title, ids, notes, items):
    """A shelf bent from one plate: an upright on the frame and a shelf forward, at the foot of the upright or at its top. No DXF: the bend
    allowance is not known."""
    say = ctx.say
    sheet = Sheet(say(title), say)
    (x, y, up_low), up_high = ctx.box(ids[0])
    (_, _, shelf_low), shelf = ctx.box(ids[1])
    low, top = min(up_low, shelf_low), max(up_high[2], shelf[2])
    deep, wide, high = shelf[0] - x, shelf[1] - y, top - low
    thick = (up_high[0] - x, shelf[2] - shelf_low)
    under = shelf_low - low  # 0 when the shelf is at the foot of the upright
    scale, name = _scale((deep, wide + high), (ROOM - 4 * LEVEL, 180))

    sheet.caption(say("Seen from above, the front is on the right"))
    above = _view(sheet, (deep, wide), scale, LEFT + 2.5 * LEVEL, 1)
    _angle(sheet, above, ids, (0, 0, thick[0], wide), (thick[0], 0, deep, wide))
    above.box(0, 0, deep, wide)
    above.line((thick[0], 0), (thick[0], wide), "thick")
    above.along(0, wide, deep)
    column = above.at(deep, 0)[0] + 3 * LEVEL
    _below(sheet, above, 0)  # no dimensions under it: no holes
    written = sheet.notes(notes(thick[0], wide, high, deep, shelf[2]), left=column, room=WIDTH - BORDER - 3 - column, y=above.at(0, wide)[1] + LINE)
    sheet.y = max(sheet.y, written + 2)  # beside the view, and the side view under both

    sheet.caption(say("Seen from the right side, the front is on the right"))
    side = _view(sheet, (deep, high), scale, LEFT + 2.5 * LEVEL, 1)
    _angle(sheet, side, ids, (0, up_low - low, thick[0], up_high[2] - low), (0, under, deep, under + thick[1]))
    if under:  # the shelf at the top, the upright hanging down
        side.outline([(0, 0), (thick[0], 0), (thick[0], high - thick[1]), (deep, high - thick[1]), (deep, high), (0, high)])
    else:
        side.outline([(0, 0), (deep, 0), (deep, thick[1]), (thick[0], thick[1]), (thick[0], high), (0, high)])
    side.across(0, deep, 0, -1)
    side.along(0, high, 0, -1)
    side.across(0, thick[0], high, 1)
    side.along(under, under + thick[1], deep, 1)
    _below(sheet, side, 1)
    _list_open(sheet, items)
    material = ctx.material(ids[1])
    sheet.finish(_facts(ctx, name, material, thick[0], 1))
    return Drawing(id, sheet.title, ids, sheet, tuple(sheet.dimensions), items, material, thick[0], 1)


def _angle(sheet, view, ids, *boxes):
    """The upright and the shelf are one bent piece of steel with one outline, and two parts of the list."""
    for id, box in zip(ids, boxes, strict=True):
        with sheet.part(id):
            view.box(*box, "shade")


@dataclass(frozen=True)
class Place:
    """Something on the floor plate. middle: from the rear end and from the right side of the frame."""

    id: str
    name: str
    middle: tuple[float, float]
    size: tuple[float, ...]
    round: bool = False


def _places(ctx):
    """From front to rear."""
    found = []
    for id in ctx.robot.get("/components"):
        if ctx.parts[id].solid and id not in ctx.assembly["split"]:
            a, b = ctx.box(id)
            found.append(Place(id, ctx.parts[id].name, tuple(_tidy((p + q) / 2) for p, q in zip(a[:2], b)), tuple(_tidy(q - p) for p, q in zip(a, b))))
    found += [Place(id, p["name"], tuple(p["at"]), tuple(p["size"]), p.get("round", False)) for id, p in ctx.assembly["small_parts"].items()]
    return sorted(found, key=lambda p: (-p.middle[0], -p.middle[1]))


def _floor_layout(ctx):
    say, L, W = ctx.say, ctx.length, ctx.width
    sheet = Sheet(say("Floor plate: where things go"), say)
    plate, places = ctx.box("floor_plate"), _places(ctx)
    scale, name = _scale((L, W), (ROOM - 2 * LEVEL, 150))
    sheet.caption(say("Seen from above, the front is on the right"))
    view = _view(sheet, (L, W), scale, LEFT + 2, 1)
    view.box(0, 0, L, W, "thin")
    with sheet.part("floor_plate"):
        view.box(*plate[0][:2], *plate[1][:2], shade=True)
    for id in ("post_front_left", "post_front_right", "post_rear_left", "post_rear_right"):
        a, b = ctx.box(id)
        with sheet.part(id):
            view.box(*a[:2], *b[:2], "thin", shade=True)
    view.across(0, L, W)
    view.along(0, W, L)
    for index, place in enumerate(places, 1):
        (u, v), (long, wide) = place.middle, place.size[:2]
        with sheet.part(place.id):
            if place.round:
                view.circle(u, v, long)
            else:
                view.box(u - long / 2, v - wide / 2, u + long / 2, v + wide / 2)
        x, y = view.at(u, v)
        if min(long, wide) * scale >= BALLOON:
            sheet.balloon(x, y, str(index))
        elif wide * scale >= width(str(index)) > long * scale:
            sheet.text(x + TEXT * 0.36, y, str(index), "middle", bold=True, turned=True)
        elif long * scale < width(str(index)):  # too small even for the number
            sheet.text(x + long * scale / 2 + 0.6, y + TEXT * 0.36, str(index), bold=True)
        else:
            sheet.text(x, y + TEXT * 0.36, str(index), "middle", bold=True)
    _below(sheet, view, 0)
    rows = [(n, say(p.name), say.number(p.middle[0]), say.number(p.middle[1]), say.size(v for v in p.size if v)) for n, p in enumerate(places, 1)]
    sheet.table(("", say("Part"), say("From rear"), say("From right"), say("Size")), rows, ((8, "start"), (82, "start"), (24, "end"), (26, "end"), (46, "end")), row=4.3)  # 24 places: the two fuses of the drivers (2026-12-17) made 4.6 too tall for Letter
    sheet.notes([
        say("From rear and from right: from the rear end and the right side of the frame to the middle of the part. Sizes: length, width and height."),
        say("Most sizes are not measured yet: put your real parts in place before you drill."),
    ])  # fmt: skip
    sheet.finish(_facts(ctx, name))
    parts = tuple(p.id for p in places if p.id in ctx.parts) + tuple(ctx.assembly["split"])
    return Drawing("floor-layout", sheet.title, parts, sheet, tuple(sheet.dimensions), ())
