"""make gen-browser: the scenes of the browser simulation (the page Simulate), in simulation/browser/generated/.

The robot is the generated model of the default configuration; simulation/oniri_sim/browser.py says what it adds and where the scenes come
from. This needs MuJoCo, which gen_mjcf.py does not, so it is a generator of its own."""
import argparse
import sys
from pathlib import Path

from oniri_gen import ROOT, config, outputs, robot

sys.path.insert(0, str(ROOT / "simulation"))  # oniri_sim
from oniri_sim import browser  # noqa: E402

FOLDER = "simulation/browser/generated"
OUT = ROOT / FOLDER


def files(description):
    """File name to text."""
    return browser.files(description, config.default(description))


def main():
    args = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    args.add_argument("--out", type=Path, default=OUT, help="folder to write to")
    out = args.parse_args().out
    try:
        written = files(robot.load())
    except robot.SourceError as error:
        print(error, file=sys.stderr)
        return 1
    changed = outputs.sync(out, {name: text.encode() for name, text in written.items()}, owned=["."] if out == OUT else [])
    print("\n".join(f"changed {name}" for name in changed) or "browser scenes are up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())
