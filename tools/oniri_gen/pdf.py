"""Sheets as a PDF to print: one A4 page for each, black on white, with lines and letters and no pictures.

One unit of a sheet is one millimetre on paper, so a print at 100 % has the scale that the sheet names. The sheet is in the middle of the page, so that a
print on US Letter loses nothing either. The text is in Helvetica, which every PDF reader has. The file is plain ASCII, without a date or compression:
equal sheets give equal bytes on every machine."""
import unicodedata

from .sheet import HEAVY, THICK, THIN, WIDTH

PAGE = 210, 297  # mm
POINT = 72 / 25.4  # per mm
ROUND = 0.5522847  # a quarter of a circle as a Bezier curve
# Width of a letter in thousandths of its height, from the metrics that Adobe publishes for the fonts that every reader has
FONTS = {False: ("F1", "Helvetica"), True: ("F2", "Helvetica-Bold")}
_ASCII = {
    False: "278 278 355 556 556 889 667 191 333 333 389 584 278 333 278 278 556 556 556 556 556 556 556 556 556 556 278 278 584 584 584 556 1015 667 667 722 722 667 "
    "611 778 722 278 500 667 556 833 722 778 667 778 722 667 611 722 667 944 667 667 611 278 278 278 469 556 333 556 556 500 556 556 278 556 556 222 222 500 222 "
    "833 556 556 556 556 333 500 278 556 500 722 500 500 500 334 260 334 584",
    True: "278 333 474 556 556 889 722 238 333 333 389 584 278 333 278 278 556 556 556 556 556 556 556 556 556 556 333 333 584 584 584 611 975 722 722 722 722 667 "
    "611 778 722 278 556 722 611 833 722 778 667 778 722 667 611 722 667 944 667 667 611 333 278 333 584 556 333 556 611 556 611 556 333 611 611 278 278 556 278 "
    "889 611 611 611 611 389 556 333 611 556 778 556 556 500 389 280 389 584",
}  # fmt: skip
WIDTHS = {bold: {chr(32 + i): int(w) for i, w in enumerate(text.split())} for bold, text in _ASCII.items()}
_MORE = {"•": 350, "±": 584, "²": 333, "¿": 611, "¡": 333, "°": 400, "í": 278, "Ø": 778}  # the same in both fonts
WIDTHS = {bold: table | _MORE for bold, table in WIDTHS.items()}


def width(text, size, bold=False):
    """In millimetres. An accent does not change the width of its letter."""
    table = WIDTHS[bold]
    return sum(table[c] if c in table else table[unicodedata.normalize("NFD", c)[0]] for c in text) / 1000 * size


def write(sheets, title, lang):
    """The text of the file."""
    objects = {
        1: f"<< /Type /Catalog /Pages 2 0 R /Lang ({lang}) /ViewerPreferences << /PrintScaling /None /DisplayDocTitle true >> >>",  # so that a reader offers 100 %
        2: f"<< /Type /Pages /Count {len(sheets)} /Kids [{' '.join(f'{6 + 2 * i} 0 R' for i in range(len(sheets)))}] >>",
        **{3 + i: f"<< /Type /Font /Subtype /Type1 /BaseFont /{name} /Encoding /WinAnsiEncoding >>" for i, (_, name) in enumerate(FONTS.values())},
        5: f"<< /Title <FEFF{title.encode('utf-16-be').hex().upper()}> >>",
    }
    size = " ".join(_n(v * POINT) for v in PAGE)
    for index, sheet in enumerate(sheets):
        content = _content(sheet)
        objects[6 + 2 * index] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {size}] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {7 + 2 * index} 0 R >>"
        )
        objects[7 + 2 * index] = f"<< /Length {len(content)} >>\nstream\n{content}\nendstream"
    out, places = "%PDF-1.4\n% Generated from hardware/robot.yaml by make generate. Do not edit.\n", []
    for id, body in sorted(objects.items()):
        places.append(len(out))
        out += f"{id} 0 obj\n{body}\nendobj\n"
    table = "".join(f"{place:010d} 00000 n \n" for place in places)
    head = f"<< /Size {len(objects) + 1} /Root 1 0 R /Info 5 0 R >>"
    return f"{out}xref\n0 {len(objects) + 1}\n0000000000 65535 f \n{table}trailer\n{head}\nstartxref\n{len(out)}\n%%EOF\n"


def _content(sheet):
    """The drawing in the units and axes of the sheet: millimetres, y down."""
    look = {
        "shade": "0.93 g", "heavy": f"{HEAVY} w [] 0 d", "thick": f"{THICK} w [] 0 d", "thin": f"{THIN} w [] 0 d", "dashed": f"{1.5 * THIN:g} w [2 1.2] 0 d",
        "axis": f"{THIN} w [4 0.8 0.8 0.8] 0 d", "arrow": "0 g",
    }  # fmt: skip
    (wide, high), k = PAGE, f"{POINT:.6f}"
    out = [f"{k} 0 0 -{k} {_n((wide - WIDTH) / 2 * POINT)} {_n((high - (high - sheet.height) / 2) * POINT)} cm", "1 j 0 G"]
    for style, setting in look.items():  # the shade comes first, because it would cover the lines
        shapes = [_path(points, closed) for kind, points, closed, _ in sheet.lines if kind == style]
        shapes += [_circle(x, y, r) for x, y, r, kind, _ in sheet.circles if kind == style]
        if shapes:
            out += [setting, *(f"{shape} {'f' if style in ('shade', 'arrow') else 'S'}" for shape in shapes)]
    out += ["0 g", "BT"]
    for x, y, text, anchor, size, bold, turned in sheet.words:
        back = width(text, size, bold) * {"start": 0, "middle": 0.5, "end": 1}[anchor]
        place = f"0 -1 -1 0 {_n(x)} {_n(y + back)}" if turned else f"1 0 0 -1 {_n(x - back)} {_n(y)}"
        out.append(f"/{FONTS[bold][0]} {size:g} Tf {place} Tm ({_escape(text)}) Tj")
    return "\n".join([*out, "ET"])


def _path(points, closed):
    (x, y), *rest = points
    return " ".join([f"{_n(x)} {_n(y)} m", *(f"{_n(a)} {_n(b)} l" for a, b in rest), *(["h"] if closed else [])])


def _circle(x, y, r):
    k = ROUND * r
    curves = [(r, k, k, r, 0, r), (-k, r, -r, k, -r, 0), (-r, -k, -k, -r, 0, -r), (k, -r, r, -k, r, 0)]
    return " ".join([f"{_n(x + r)} {_n(y)} m", *(" ".join(_n(v + (y if i % 2 else x)) for i, v in enumerate(c)) + " c" for c in curves), "h"])


def _escape(text):
    """In the encoding of the font (WinAnsi), with a code for everything that is not ASCII."""
    return "".join(f"\\{byte:03o}" if byte > 126 or byte in b"()\\" else chr(byte) for byte in text.encode("cp1252"))


def _n(value):
    return f"{round(value, 3) + 0.0:g}" if abs(value) < 1000 else f"{round(value, 2):.2f}"
