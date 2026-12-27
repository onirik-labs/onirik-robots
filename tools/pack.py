"""make pack: a page with everything about the robot as it is described, and about a change next to it.

    make pack                              the robot as it is       packs/today/
    make pack CHANGE=simulation/changes/battery-30-mm-forward.yaml  packs/battery-30-mm-forward/
    make pack-accept CHANGE=<file>         write the change into hardware/

A change is made in a temporary copy, so the sources stay as they are until somebody accepts it. simulation/changes/ has examples."""
import argparse
import sys
import tempfile
import time
from pathlib import Path

from oniri_gen import ROOT
from oniri_gen.robot import SourceError

sys.path.insert(0, str(ROOT / "simulation"))  # oniri_sim

from oniri_pack import change as changes  # noqa: E402
from oniri_pack import checks  # noqa: E402

PACKS = ROOT / "packs"
CACHE = PACKS / ".cache"


def say(text):
    print(text, flush=True)


def quick(robots):
    """Print the quick checks. Returns what makes a simulation pointless."""
    for name, robot in zip(("today", "changed"), robots):
        s = checks.totals(robot)
        say(f"{name}: {s['mass_kg']:.2f} kg, {100 * s['drive_share']:.1f} % of it on the drive wheels, centre of mass {s['centre_mm'][2]:.0f} mm high, "
            f"{s['cost_eur']:g} EUR and {s['unpriced']} rows without a price")  # fmt: skip
        for c in checks.contacts(robot):
            say(f"  {c.a} and {c.b}: " + (f"in the same place by {-c.gap_mm:g} mm" if c.gap_mm < 0 else f"{c.gap_mm:g} mm apart"))
    return checks.warnings(robots[-1])


def pack(change, fast, packs=PACKS, cache=CACHE):
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="oniri-pack-") as copy:
        robots = [checks.load(ROOT)]
        if change:
            changes.apply(change, ROOT, Path(copy))
            robots.append(checks.load(Path(copy)))
        if broken := quick(robots):
            raise SourceError("\n".join([*broken, "Nothing was simulated."]))
        say(f"quick checks: {time.monotonic() - start:.1f} s")
        from oniri_pack import page, runs  # these load the simulation, and a change with a mistake should be told before that

        before = time.monotonic()
        shapes = runs.shapes(robots, cache, say)
        say(f"3D models: {time.monotonic() - before:.1f} s")
        before = time.monotonic()
        results = runs.results(robots, fast, cache, say)
        say(f"simulation: {time.monotonic() - before:.1f} s")
        before = time.monotonic()
        folder = packs / (change.name if change else "today")
        page.write(folder, change, robots, runs.subjects(robots), shapes, results, fast)
        page.index(packs)
        say(f"page: {time.monotonic() - before:.1f} s")
    size = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()) / 1e6
    say(f"\n{folder.relative_to(ROOT) if folder.is_relative_to(ROOT) else folder}/index.html, {size:.1f} MB, {time.monotonic() - start:.0f} s in all")
    say(f"Open the file, or run make serve and go to http://127.0.0.1:8140/robot/packs/{folder.name}/")


def accept(change, root=ROOT):
    """Write the change into the sources, if a robot comes out that make validate accepts."""
    with tempfile.TemporaryDirectory(prefix="oniri-pack-") as copy:
        changes.apply(change, root, Path(copy))
        checks.load(Path(copy))
    changes.apply(change, root, root)
    say(f"{change.title}: written to hardware/. Nothing is committed.")
    say("Next: make generate, then look at git diff. To drop it: git checkout hardware/, and make generate again.")


def main():
    parser = argparse.ArgumentParser(description="Make a build pack, for the robot as it is or with a change.")
    parser.add_argument("change", nargs="?", help="a change file")
    parser.add_argument("--fast", action="store_true", help="without pictures and films")
    parser.add_argument("--accept", action="store_true", help="write the change into hardware/ instead")
    args = parser.parse_args()
    if args.accept and not args.change:
        parser.error("say which change: make pack-accept CHANGE=<file>")
    try:
        change = changes.load(args.change) if args.change else None
        accept(change) if args.accept else pack(change, args.fast)
    except SourceError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
