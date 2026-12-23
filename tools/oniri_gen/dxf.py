"""A flat plate as a DXF file for a laser or plasma cutter: what to cut on layer CUT, marks and words on layer NOTE.

This is DXF R12 text, which every cutting program reads. It has no time stamp and no ids, so equal plates give equal bytes."""

TEXT_MM = 5


def write(outline, holes, marks=(), notes=()):
    """outline: corners in order. holes: (x, y, diameter). marks: (x, y) of a hole without a size yet. Millimetres, the lower left corner on 0, 0."""
    left, low = (min(p[i] for p in outline) for i in range(2))
    place = lambda x, y: ((10, x - left), (20, y - low))  # noqa: E731
    body = [(0, "POLYLINE"), (8, "CUT"), (66, 1), (70, 1)]
    for x, y in outline:
        body += [(0, "VERTEX"), (8, "CUT"), *place(x, y)]
    body += [(0, "SEQEND")]
    for x, y, diameter in holes:
        body += [(0, "CIRCLE"), (8, "CUT"), *place(x, y), (40, diameter / 2)]
    for x, y in marks:
        for dx, dy in ((TEXT_MM, 0), (0, TEXT_MM)):
            body += [(0, "LINE"), (8, "NOTE"), *place(x - dx, y - dy), (11, x + dx - left), (21, y + dy - low)]
    for row, text in enumerate(notes):
        body += [(0, "TEXT"), (8, "NOTE"), (10, 0.0), (20, -2.0 * TEXT_MM * (row + 1)), (40, float(TEXT_MM)), (1, text)]
    head = [(0, "SECTION"), (2, "HEADER"), (9, "$ACADVER"), (1, "AC1009"), (9, "$INSUNITS"), (70, 4), (0, "ENDSEC")]
    pairs = [*head, (0, "SECTION"), (2, "ENTITIES"), *body, (0, "ENDSEC"), (0, "EOF")]
    return "".join(f"{code}\n{_text(value)}\n" for code, value in pairs)


def _text(value):
    return f"{round(value, 4) + 0.0:g}" if isinstance(value, float) else str(value)
