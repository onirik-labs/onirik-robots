"""1:1 pictures of the bolts, washers and nuts of a step, for the parts box: printed at 100 %, a bolt laid on its picture shows whether it is the
right one, as in the parts list of a flat-pack manual.

The size comes from the words of build.yaml ("M4 x 16, washer, nyloc nut", "M6 x 16 socket head", "Stud M6 x 20"); a size without a length
("M5") or not decided gets no picture. The other sizes are the ones of the standards, not measured: ISO 4017 (hex head), ISO 4762 (socket
head), ISO 10642 (countersunk, whose length includes its head), ISO 7089 (washer), ISO 4032 (nut) and ISO 10511 (nyloc nut). The picture has classes and no colours (docs/src/styles/pictures.css),
and its width and height in millimetres, so that paper gets it at its real size."""
import re
from dataclasses import dataclass

# thread: (hex head across flats, height), (socket head diameter, height), washer (outer, thickness), nut (across flats, height), nyloc height
COUNTERSUNK = {2.5: (5.0, 1.5), 3: (6.0, 1.7), 4: (8.0, 2.3), 5: (10.0, 2.8), 6: (12.0, 3.3)}  # head diameter, height
HEX = {3: (5.5, 2.0), 4: (7.0, 2.8), 5: (8.0, 3.5), 6: (10.0, 4.0), 8: (13.0, 5.3), 10: (16.0, 6.4)}
SOCKET = {3: (5.5, 3.0), 4: (7.0, 4.0), 5: (8.5, 5.0), 6: (10.0, 6.0), 8: (13.0, 8.0), 10: (16.0, 10.0)}
WASHER = {3: (7.0, 0.5), 4: (9.0, 0.8), 5: (10.0, 1.0), 6: (12.0, 1.6), 8: (16.0, 1.6), 10: (20.0, 2.0)}
NUT = {3: 2.4, 4: 3.2, 5: 4.7, 6: 5.2, 8: 6.8, 10: 8.4}
NYLOC = {3: 4.0, 4: 5.0, 5: 5.0, 6: 6.0, 8: 8.0, 10: 10.0}
PAD, GAP, RULER = 2.0, 3.0, 4.5  # mm: round the picture, between the pieces, the ruler under the bolt
STACK = 1.2  # mm between the washers of one screw


@dataclass(frozen=True)
class Fastener:
    thread: float  # M
    length: float  # under the head, mm
    head: str  # hex, socket or stud
    washers: int  # how many go with it: "washer" is one, "2 washers" is two
    nut: str  # "", nut or nyloc

    @property
    def name(self):
        washers = "" if not self.washers else "-washer" if self.washers == 1 else f"-{self.washers}washers"
        return f"gauge-m{self.thread:g}x{self.length:g}-{self.head}".replace(".", "_") + washers + (f"-{self.nut}" if self.nut else "")

    @property
    def label(self):
        return f"M{self.thread:g} × {self.length:g}"


def parse(words):
    """The fastener that words name, or None when they give no length or a thread the tables do not have."""
    found = re.search(r"\bM(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)", words, re.I)
    if not found:
        return None
    thread, lower = float(found[1]), words.lower()
    head = "stud" if "stud" in lower else "socket" if "socket" in lower else "countersunk" if "countersunk" in lower else "hex"
    if thread not in (COUNTERSUNK if head == "countersunk" else HEX):
        return None
    nut = "nyloc" if "nyloc" in lower else "nut" if re.search(r"\bnuts?\b", lower) else ""
    # "with 2 washers" is two, and the picture shows two: with one, the screw of the 24 V supply goes too far into its case (step 19)
    several = re.search(r"\b(\d+) washers\b", lower)
    washers = int(several[1]) if several else 1 if "washer" in lower else 0
    return Fastener(thread, float(found[2]), head, washers, nut)


def _f(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def gauge(f):
    """The SVG of a fastener at 1:1: the bolt lying, its head on the left, a millimetre ruler under its shank from the head; then the washer
    and the nut on their sides."""
    d = f.thread
    table = {"hex": HEX, "socket": SOCKET, "countersunk": COUNTERSUNK}.get(f.head)
    across, head_w = table[d] if table else (0.0, 0.0)
    tall = max(across, d, WASHER[d][0] if f.washers else 0, (HEX[d][0] if f.nut else 0))
    mid = PAD + tall / 2
    x0 = PAD
    parts = []
    if f.head == "countersunk":  # a cone; its length is counted from the top of the head
        parts.append(f'<path class="new" d="M{_f(x0)} {_f(mid - across / 2)}L{_f(x0 + head_w)} {_f(mid - d / 2)}L{_f(x0 + head_w)} {_f(mid + d / 2)}'
                     f'L{_f(x0)} {_f(mid + across / 2)}Z"/>')  # fmt: skip
    elif head_w:
        parts.append(f'<rect class="new" x="{_f(x0)}" y="{_f(mid - across / 2)}" width="{_f(head_w)}" height="{_f(across)}" rx="{0.6 if f.head == "socket" else 0.2}"/>')
    shank = x0 + head_w
    length = f.length - head_w if f.head == "countersunk" else f.length  # the shank
    parts.append(f'<rect class="new" x="{_f(shank)}" y="{_f(mid - d / 2)}" width="{_f(length)}" height="{_f(d)}" rx="0.2"/>')
    pitch = {2.5: 0.45, 3: 0.5, 4: 0.7, 5: 0.8, 6: 1.0, 8: 1.25}.get(d, 0.5 + 0.1 * d)
    parts += [f'<line class="thread" x1="{_f(x)}" y1="{_f(mid - d / 2)}" x2="{_f(x + pitch / 2)}" y2="{_f(mid + d / 2)}"/>'
              for x in [shank + 0.6 + i * pitch for i in range(int((length - 1.2) / pitch))]]  # fmt: skip
    # the ruler: 0 where the length starts (under a head, or on top of a countersunk one), a tick a millimetre, a long one each 5
    start = x0 if f.head == "countersunk" else shank
    end = shank + length
    y = PAD + tall + 0.8
    parts.append(f'<line class="ruler" x1="{_f(start)}" y1="{_f(y)}" x2="{_f(end)}" y2="{_f(y)}"/>')
    for mm in range(int(f.length) + 1):
        long = mm % 5 == 0 or mm == int(f.length)
        parts.append(f'<line class="ruler" x1="{_f(start + mm)}" y1="{_f(y)}" x2="{_f(start + mm)}" y2="{_f(y + (2.0 if long else 1.0))}"/>')
    parts.append(f'<text class="len" x="{_f(end)}" y="{_f(y + RULER + 1.2)}">{f.length:g} mm</text>')
    x = end + GAP
    extra = []
    if f.washers:
        outer, thick = WASHER[d]
        for i in range(f.washers):  # each on its side; those of one screw stand close together
            parts.append(f'<rect class="new" x="{_f(x)}" y="{_f(mid - outer / 2)}" width="{_f(thick)}" height="{_f(outer)}"/>')
            x += thick + (GAP if i == f.washers - 1 else STACK)
        extra.append("washer" if f.washers == 1 else f"{f.washers} washers")
    if f.nut:
        high = NYLOC[d] if f.nut == "nyloc" else NUT[d]
        parts.append(f'<rect class="new" x="{_f(x)}" y="{_f(mid - HEX[d][0] / 2)}" width="{_f(high)}" height="{_f(HEX[d][0])}" rx="0.3"/>')
        if f.nut == "nyloc":  # the nylon ring at one end
            parts.append(f'<rect class="ring" x="{_f(x + high * 0.7)}" y="{_f(mid - HEX[d][0] * 0.38)}" width="{_f(high * 0.3)}" height="{_f(HEX[d][0] * 0.76)}"/>')
        x += high + GAP
        extra.append("nyloc nut" if f.nut == "nyloc" else "nut")
    width, height = max(x - GAP + PAD, end + PAD), PAD + tall + 0.8 + RULER + 2.5
    head_words = {"hex": "hex head", "socket": "socket head", "countersunk": "countersunk head", "stud": "stud, no head"}[f.head]
    title = (f"{f.label}, {head_words}, at its real size when printed at 100 %: lay the bolt on it. The ruler starts "
             f"{'on top of the head' if f.head == 'countersunk' else 'under the head'} and ends at "
             f"{f.length:g} mm" + (f". Beside it: {' and '.join(extra)}" if extra else "") + ". Sizes from the ISO standards, not measured.")  # fmt: skip
    body = "\n  ".join(parts)
    return ("<!-- Generated by make generate. Do not edit. -->\n" f'<svg xmlns="http://www.w3.org/2000/svg" class="gauge" viewBox="0 0 {_f(width)} {_f(height)}" width="{_f(width)}mm" height="{_f(height)}mm" role="img">\n'
            f"  <title>{title}</title>\n  {body}\n</svg>\n")  # fmt: skip
