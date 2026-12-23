"""make gen-docs: write what the documentation site reads from the sources.

    docs/src/data/*.json       the robot, its parts, configurations and bill of materials (see oniri_gen/docs_data.py),
                               build.json for the build guide (see oniri_gen/drawings.py), wiring.json (see oniri_gen/wiring.py),
                               motor-test.json with its pictures in motor-test/ (see oniri_gen/motor_test.py),
                               connections.json with a picture of each wire in connections/ (see oniri_gen/connections.py),
                               build-tutorial.json and wiring-tutorial.json with their pictures in build/ and wiring/ (see oniri_gen/tutorial.py)
    docs/public/site.json      a summary that other sites can read
    docs/public/poster.svg     a line drawing of the base robot
    docs/public/files/         copies of the CAD files that visitors download
    README.md                  the key numbers and the cost table

Run make gen-cad first: the CAD files are copied as they are."""
import json
import sys
from pathlib import Path

import bom_table
import specs_table
from oniri_gen import ROOT, assembly, bom, cad, config, connections, docs_data, drawings, motor_test, outputs, poster, tutorial, validate, wiring, words
from oniri_gen import robot as robot_yaml

from hardware.cad import registry  # oniri_gen puts it on the import path

DATA, PUBLIC = "docs/src/data", "docs/public"
COPIES = f"{PUBLIC}/{docs_data.FILES}"
OWNED = (DATA, COPIES)  # every file in these folders is ours
HAND_MADE = ("_headers", "favicon.svg", "third-party-notices.txt")  # the other files in docs/public; everything there is published, so a new one is added here on purpose


def texts(robot, rows, root=ROOT):
    """Path, from the root of the repository, to text."""
    readme = robot_yaml.read(root, "README.md")
    speakers = words.load(root)
    cables = wiring.load(robot, root)
    test = motor_test.load(robot, cables, root)
    wires = connections.load(cables, test["steps"], motor_test.names(robot, cables, test["limits"]), root)
    plan = assembly.load(robot, root)
    build = drawings.build(robot, plan, speakers)
    known = tutorial.sources(test)
    steps, pictures = tutorial.build(robot, plan, build["places"], known)
    cabled, wired = tutorial.wiring(robot, cables, build["places"], known)
    content = docs_data.build(robot, rows) | {
        "build.json": build,
        "build-tutorial.json": steps,
        "wiring-tutorial.json": cabled,
        "wiring.json": wiring.build(robot, cables, speakers["es"]),
        "motor-test.json": motor_test.build(test, cables),
        "connections.json": connections.build(wires, test["steps"]),
    }
    tutorial.in_spanish({(motor_test.NAME, "steps"): content["motor-test.json"], (assembly.NAME, "steps"): steps, (wiring.NAME, "tutorial"): cabled}, root)
    files = {f"{PUBLIC if name == 'site.json' else DATA}/{name}": _json(value) for name, value in content.items()}
    files |= {f"{DATA}/motor-test/{name}.svg": text for name, text in motor_test.drawings(robot, test, cables).items()}
    files |= {f"{DATA}/build/{name}.svg": text for name, text in pictures.items()}
    files |= {f"{DATA}/wiring/{name}.svg": text for name, text in wired.items()}
    files |= {f"{DATA}/connections/{name}.svg": text for name, text in connections.pictures(wires).items()}
    base = config.default(robot)
    files[f"{PUBLIC}/poster.svg"] = poster.write(registry.parts(robot, base), f"{robot.get('/name')} {base.version.upper()}")
    files["README.md"] = specs_table.update(bom_table.update(readme, robot, rows), content["robot.json"]["specs"], bom.cost(rows, base.modules))
    return files


def copies(root=ROOT):
    """Path of each copy to the SHA-256 of the CAD file it was made from."""
    manifest = cad.load_manifest(Path(root) / "hardware/generated")
    if manifest is None:
        raise robot_yaml.SourceError("hardware/generated/manifest.json is missing or damaged: run make gen-cad")
    return {f"{COPIES}/{name}": entry["sha256"] for name, entry in manifest["files"].items()}


def generate(root=ROOT):
    """Returns the paths of the files that were written or removed."""
    robot, rows = robot_yaml.load(root), bom.load(root)
    if found := validate.problems(robot, rows):
        raise robot_yaml.SourceError("\n".join(found))
    wanted = {name: text.encode() for name, text in texts(robot, rows, root).items()}
    for name in copies(root):
        wanted[name] = (Path(root) / "hardware/generated" / name.removeprefix(f"{COPIES}/")).read_bytes()
    return outputs.sync(root, wanted, OWNED)


def strays(root=ROOT):
    """Files that would be published without anybody asking for it. make generate leaves them, because they may be someone's work."""
    public = Path(root) / PUBLIC
    names = {file.relative_to(public).as_posix() for file in outputs.files(public)} - {*HAND_MADE, "site.json", "poster.svg"}
    other = sorted(name for name in names if not name.startswith(f"{docs_data.FILES}/"))
    return [f"{PUBLIC}/{name}: not generated, and not in HAND_MADE in tools/gen_docs_data.py" for name in other]


def _json(value):
    return json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n"


def main():
    try:
        changed = generate()
    except robot_yaml.SourceError as error:
        print(error, file=sys.stderr)
        return 1
    print("\n".join(f"changed {name}" for name in changed) or "docs data is up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())
