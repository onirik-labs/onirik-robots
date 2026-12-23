"""make check: are the sources valid, and is every generated file the one that make generate writes?

Text files are made again and compared byte by byte. CAD files are measured instead (see check_cad.py), and the copies that
visitors download are compared with the manifest, because another machine can give a CAD file other bytes."""
import sys
from pathlib import Path

import check_cad
import gen_browser
import gen_docs_data
import gen_drawings
import gen_mjcf
from oniri_gen import ROOT, bom, drawings, outputs, validate
from oniri_gen import robot as robot_yaml

MODELS, CAD = "simulation/generated", "hardware/generated"


def problems(root=ROOT):
    """What is wrong, one line each. Empty when all is well."""
    root = Path(root)
    robot, rows = robot_yaml.load(root), bom.load(root)
    if found := validate.problems(robot, rows):
        return found  # nothing can be generated from sources that do not agree
    wanted = {f"{MODELS}/{name}": text for name, text in gen_mjcf.files(robot).items()}
    wanted |= gen_docs_data.texts(robot, rows, root) | gen_drawings.texts(robot, root)
    wanted |= {f"{gen_browser.FOLDER}/{name}": text for name, text in gen_browser.files(robot).items()}
    hashes = {name: outputs.sha256(text.encode()) for name, text in wanted.items()}
    found = [f"{CAD}/{line}" for line in check_cad.problems(robot, root / CAD)]
    try:
        hashes |= gen_docs_data.copies(root)
        owned = (MODELS, gen_browser.FOLDER, drawings.FOLDER, *gen_docs_data.OWNED)
    except robot_yaml.SourceError:  # no manifest: already reported, and without it nobody knows which copies belong there
        owned = (MODELS, gen_browser.FOLDER, drawings.FOLDER, gen_docs_data.DATA)
    return outputs.problems(root, hashes, owned) + gen_docs_data.strays(root) + found


def main():
    try:
        found = problems()
    except robot_yaml.SourceError as error:
        found = [str(error)]
    if found:
        print("\n".join(found), file=sys.stderr)
        print(f"\n{len(found)} problems. If a source changed, run make generate; generated files are never edited by hand.", file=sys.stderr)
        return 1
    print("sources valid, every generated file is up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())
