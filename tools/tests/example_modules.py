"""Two modules that only the tests have: a lid on top of the frame and a tray in its opening. The robot has no module that can be selected yet, and the
code for modules must keep working until it has one.

    add(robot, rows)     puts them in memory
    write(root)          puts them in the sources of a copy of the repository, as somebody does who follows "Add a module" in AGENTS.md
    python tools/tests/example_modules.py <dir>     makes that copy of the repository, with everything generated, for docs/tests/modules.spec.ts
"""
import csv
import io
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import yaml

ROOT = Path(__file__).resolve().parents[2]
FULL = "v0-lid-tray"

ROBOT = """\
  lid:
    name: Example lid
    availability: planned
    interface: frame_top
    parts:
      lid_plate:
        name: Example lid
        status: design
        material: steel
        size_m: [0.600, 0.450, 0.003]
        mass: { status: estimate, kg: 2 }
        bom: [lid]
  tray:
    name: Example tray
    availability: planned
    interface: frame_opening
    parts:
      tray_panel:
        name: Example tray
        status: estimate
        material: steel
        size_m: [0.520, 0.370, 0.003]
        mass: { status: estimate, kg: 1 }
        bom: [tray]
"""
ROWS = """\
lid,"Example lid, 600 x 450 x 3 mm",1,40,estimate,TBD,TBD,lid,
tray,"Example tray, 520 x 370 x 3 mm",1,30,estimate,TBD,TBD,tray,
"""
STEP = """\
  example:
    at: "28a"
    title: Lid and tray
    who: [Mechanic]
    parts: [lid_plate, tray_panel]
    bom: [lid, tray]
    drawings: [example-lid, example-tray]
    need:
      - { thing: plate, count: 2, name: "Example lid and example tray" }
    frames:
      - { view: robot, lit: [lid_plate, tray_panel] }
    do:
      - "Lay the tray in the opening, the lid on top."
    done: "Both lie flat."
    details:
      - { text: "Two example modules, for the tests.", from: [design] }
"""
SPANISH = """\
  "Example lid": "Tapa de ejemplo"
  "Example tray": "Bandeja de ejemplo"
"""
STEP_SPANISH = """\
  "Lid and tray": "Tapa y bandeja"
  "Lay the tray in the opening, the lid on top.": "Pon la bandeja en la abertura y la tapa encima."
  "Both lie flat.": "Las dos quedan planas."
"""
BUILDER = "from ..registry import primitive\n\n\ndef {part}(part, robot):\n    return primitive(part, robot)\n"
BUILDERS = {"lid": "lid_plate", "tray": "tray_panel"}


def add(robot, rows=None):
    from oniri_gen import bom

    for module in BUILDERS:
        builder(module)
    robot.data["modules"] = yaml.safe_load(ROBOT) | robot.data["modules"]
    if rows is not None:
        rows += [bom._row(row, 0, {}) for row in csv.DictReader(io.StringIO(",".join(bom.COLUMNS) + "\n" + ROWS))]
    return robot


def builder(module):
    """The Python module with the builder of a part, without a file. A test can put another builder in it."""
    from hardware.cad import registry

    made = sys.modules.setdefault(f"hardware.cad.modules.{module}", ModuleType(module))
    if not hasattr(made, BUILDERS[module]):
        setattr(made, BUILDERS[module], registry.primitive)
    return made


def write(root):
    def insert(name, before, text):
        file = root / name
        whole = file.read_text()
        assert whole.count(before) == 1, f"{before!r} is in {name} {whole.count(before)} times"
        file.write_text(whole.replace(before, text + before))

    insert("hardware/robot.yaml", "  mast:\n", ROBOT)
    insert("hardware/assembly/build.yaml", "  open_top:\n", STEP)
    insert("hardware/assembly/es.yaml", "  # Where a size comes from\n", SPANISH)
    insert("hardware/assembly/es.yaml", "  # Wire Onirik V0\n", STEP_SPANISH)  # the face of its build step
    with (root / "hardware/bom.csv").open("a") as file:
        file.write(ROWS)
    (root / "hardware/cad/modules").mkdir(exist_ok=True)
    for module, part in BUILDERS.items():
        (root / f"hardware/cad/modules/{module}.py").write_text(BUILDER.format(part=part))


def main(target):
    shutil.rmtree(target, ignore_errors=True)
    skip = shutil.ignore_patterns("__pycache__", "node_modules", "dist", ".astro", "test-results", target.name)
    for tree in ("hardware", "tools", "simulation", "docs"):
        shutil.copytree(ROOT / tree, target / tree, ignore=skip)
    for name in ("Makefile", "README.md"):
        shutil.copy(ROOT / name, target)
    write(target)
    subprocess.run(["make", "-s", "generate", "RUN="], cwd=target, check=True)  # with the Python of this process


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
