"""Prints the numbers of a baseline such as k6_1.py: every test of k5.py on the robot of hardware/robot.yaml, as described, and the range of
each peak that k5.py compares, with the strip moved by -0.3 to 0.3 mm. About two minutes with SIM_JOBS=2.

    uv run --frozen python simulation/tests/measure.py
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parents[1])]
import k5  # noqa: E402
import runner  # noqa: E402

from oniri_sim import driving  # noqa: E402

SHIFTS = (-0.3, -0.2, -0.1, 0.0, 0.1, 0.2, 0.3)  # mm


def peak(job):
    name, mm, v, kg, shift = job
    robot = runner.ROBOTS["K6.1"]()
    more = {"load": driving.on_top(robot, kg), "torque": 8.0} if kg else {}
    return name, driving.strip(robot, mm / 1000, v, shift=shift / 1000, **more)["peak_n"]


def main():
    rows = [*k5.expected(), *k5.seen()]
    found = runner.results("K6.1", rows, ["as described"])
    results = {}
    for row in rows:
        value = runner.pick(found, row, "as described")
        results.setdefault(row.test, {})[row.key] = round(value, 4) if isinstance(value, float) else value
    jobs = [(f"strip {mm} at {v}", mm, v, 0, s) for mm, v in k5.STRIP_PEAKS for s in SHIFTS]
    jobs += [(f"load {kg} at {v}", 20, v, kg, s) for kg, v in k5.LOADED_PEAKS for s in SHIFTS]
    peaks = {}
    with ProcessPoolExecutor(int(os.environ.get("SIM_JOBS", 2))) as pool:
        for name, newtons in pool.map(peak, jobs):
            peaks.setdefault(name, []).append(newtons)
    print(table("PEAKS", {name: (round(min(p), 2), round(max(p), 2)) for name, p in peaks.items()}))
    print(table("RESULTS", results))


def literal(value):
    if isinstance(value, dict):
        return "{" + ", ".join(f'"{key}": {literal(v)}' for key, v in value.items()) + "}"
    return repr(value)


def table(name, rows):
    """As Python, one row a line, wrapped at 150 characters between the items of a row and never inside one."""
    lines = [f"{name} = {{  # fmt: skip"]
    for key, value in rows.items():
        items = [f'"{k}": {literal(v)}' for k, v in value.items()] if isinstance(value, dict) else [literal(value)]
        open_, close = ("{", "}") if isinstance(value, dict) else ("", "")
        line = f'    "{key}": {open_}'
        for i, item in enumerate(items):
            text = item + (", " if i < len(items) - 1 else close + ",")
            if len(line) + len(text.rstrip()) > 150:
                lines.append(line.rstrip())
                line = "        "
            line += text
        lines.append(line)
    return "\n".join([*lines, "}"])


if __name__ == "__main__":
    main()
