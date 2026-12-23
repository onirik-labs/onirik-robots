"""The key numbers in README.md, from the specs table of the site (hardware/robot.yaml) and hardware/bom.csv. make gen-docs writes it."""
from math import floor

import bom_table

START, END = "<!-- SPECS_TABLE_START -->", "<!-- SPECS_TABLE_END -->"
UNKNOWN = "To be confirmed"
GUESS = "estimate"  # the status of a number that nobody measured and no maker gave: the README says so beside it


def table(specs, cost):
    """One row for each thing a visitor asks first. The specs page has every number, with its source."""
    spec = {s["id"]: s for s in specs}
    sensors = [s for s in specs if s["group"] == "Sensors" and s["unit"] is None]  # the model of each sensor, not its height
    rows = [
        ("Size", _size([spec[id] for id in ("length", "width", "height")])),
        ("Mass", _value(spec["mass"])),
        ("Drive", f"{_value(spec['drive_type'])}, {_value(spec['wheel_diameter'])} wheels"),
        ("Battery", f"{_value(spec['battery'])}, {_value(spec['battery_energy'])}"),
        ("Computer", _value(spec["computer"])),
        *((s["label"], _value(s)) for s in sensors),
        ("Cost of the parts", _cost(cost)),
    ]
    return "\n".join(["| | |", "|---|---|", *(f"| {name} | {value} |" for name, value in rows)])


def update(text, specs, cost):
    """README text with a fresh table between the two markers."""
    return bom_table.between(text, START, END, table(specs, cost))


def _value(spec):
    """35.2 kg (estimate), 288 Wh, or a name. A value that nobody knows yet says so."""
    value = spec["value"]
    if value is None:
        return UNKNOWN
    if isinstance(value, str):
        return value
    return f"{value:,} {spec['unit']}{_mark([spec])}"


def _size(sides):
    """705 × 584 × 535 mm: length, width and height in whole millimetres."""
    if any(s["value"] is None for s in sides):
        return UNKNOWN
    return f"{' × '.join(str(floor(s['value'] + 0.5)) for s in sides)} mm, length × width × height{_mark(sides)}"


def _mark(specs):
    return f" ({GUESS})" if any(s["status"] == GUESS for s in specs) else ""


def _cost(cost):
    rest = f", and {cost.unpriced} {'part has' if cost.unpriced == 1 else 'parts have'} no price yet" if cost.unpriced else ""
    return f"{bom_table.euros(cost.eur)} EUR{rest}"
