"""Read hardware/bom.csv and the makers' pages in hardware/datasheets.csv, and add up prices."""
import csv
import io
import math
from dataclasses import dataclass

from . import ROOT
from .robot import TBD, SourceError, read

COLUMNS = ["id", "part", "qty", "unit_price_eur", "price_status", "supplier", "link", "module", "notes"]
DATASHEET_COLUMNS = ["bom", "label", "url"]


@dataclass(frozen=True)
class Datasheet:
    """A page or a PDF by the maker of a part."""

    label: str
    url: str


@dataclass(frozen=True)
class Row:
    """One part to get. unit_price_eur, price_status, supplier and link are None while they are TBD."""

    id: str
    part: str
    qty: int
    unit_price_eur: float | None
    price_status: str | None  # listing: a shop page shows it; estimate: our guess
    supplier: str | None
    link: str | None
    module: str  # "base", or the module that needs this part
    notes: str
    datasheets: tuple[Datasheet, ...] = ()

    @property
    def line_eur(self):
        return None if self.unit_price_eur is None else self.qty * self.unit_price_eur


@dataclass(frozen=True)
class Cost:
    eur: float  # sum of the rows that have a price
    unpriced: int  # rows that do not


def load(root=ROOT):
    reader = csv.DictReader(io.StringIO(read(root, "hardware/bom.csv")))
    if reader.fieldnames != COLUMNS:
        raise SourceError(f"bom.csv: columns are {reader.fieldnames}, expected {COLUMNS}")
    sheets = _datasheets(root)
    rows = [_row(raw, reader.line_num, sheets) for raw in reader]
    if unknown := sorted(sheets.keys() - {row.id for row in rows}):
        raise SourceError(f"datasheets.csv: {', '.join(unknown)} is not in bom.csv")
    return rows


def _datasheets(root):
    """The id of a row of bom.csv to its datasheets, in the order of the file."""
    reader = csv.DictReader(io.StringIO(read(root, "hardware/datasheets.csv")))
    if reader.fieldnames != DATASHEET_COLUMNS:
        raise SourceError(f"datasheets.csv: columns are {reader.fieldnames}, expected {DATASHEET_COLUMNS}")
    found = {}
    for raw in reader:
        if None in raw or not all(raw.values()):
            raise SourceError(f"datasheets.csv line {reader.line_num}: it needs a value in each of the {len(DATASHEET_COLUMNS)} columns")
        if not raw["url"].startswith("https://"):
            raise SourceError(f"datasheets.csv line {reader.line_num} ({raw['bom']}): url must start with https://")
        found.setdefault(raw["bom"], []).append(Datasheet(raw["label"], raw["url"]))
    return found


def _row(raw, line, sheets):
    def fail(why):
        raise SourceError(f"bom.csv line {line} ({raw['id']}): {why}")

    if None in raw or None in raw.values():
        fail("wrong number of columns")
    known = {key: None if value == TBD else value for key, value in raw.items()}
    for key in COLUMNS[:-1]:
        if not raw[key]:
            fail(f"{key} is empty; write TBD if it is not known")
    try:
        known["qty"] = int(raw["qty"])
        known["unit_price_eur"] = None if raw["unit_price_eur"] == TBD else float(raw["unit_price_eur"])
    except ValueError as error:
        fail(error)
    price = known["unit_price_eur"]
    if price is not None and not math.isfinite(price):
        fail(f"price {raw['unit_price_eur']!r} is not a usable number; write TBD if it is not known")
    if known["qty"] < 1 or (price is not None and not 0 < price < 1e6):
        fail("quantity and price must be above zero")  # a free or unknown part is TBD, never 0
    if (price is None) != (known["price_status"] is None):
        fail("price and price_status must both be TBD, or neither")
    if known["price_status"] not in (None, "listing", "estimate"):
        fail(f"price_status {known['price_status']!r} is not listing or estimate")
    if known["link"] and not known["link"].startswith("https://"):
        fail("link must start with https://")
    return Row(**known, datasheets=tuple(sheets.get(raw["id"], ())))


def cost(rows, modules=()):
    """Cost of the base plus the given modules."""
    used = [row for row in rows if row.module == "base" or row.module in modules]
    return Cost(round(sum(r.line_eur for r in used if r.line_eur is not None), 2), sum(r.line_eur is None for r in used))
