"""The cost table in README.md, from hardware/bom.csv. make gen-docs writes it."""
from oniri_gen import bom, config
from oniri_gen.robot import SourceError

START, END = "<!-- BOM_TABLE_START -->", "<!-- BOM_TABLE_END -->"


def table(robot, rows):
    lines = ["| Build | Parts with a price | Parts without a price yet |", "|---|---|---|"]
    for cfg in config.valid(robot):
        cost = bom.cost(rows, cfg.modules)
        lines.append(f"| `{cfg.id}` | {euros(cost.eur)} EUR | {cost.unpriced} |")
    return "\n".join(lines)


def euros(amount):
    return f"{amount:,.0f}" if amount == int(amount) else f"{amount:,.2f}"


def update(text, robot, rows):
    """README text with a fresh table between the two markers."""
    return between(text, START, END, table(robot, rows))


def between(text, start, end, body):
    """The text with a new body between two markers. Each marker is there once, the start first."""
    if text.count(start) != 1 or text.count(end) != 1 or text.index(start) > text.index(end):
        raise SourceError(f"README.md needs one {start} and, after it, one {end}")
    return f"{text.split(start)[0]}{start}\n{body}\n{end}{text.split(end)[1]}"
