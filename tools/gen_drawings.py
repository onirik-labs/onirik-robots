"""make gen-drawings: write the workshop drawings and the diagrams of the wiring to hardware/generated/drawings.

    <id>.svg, <id>.pdf         a drawing, in English; <id>.es.svg and <id>.es.pdf in Spanish
    <id>.dxf                   a flat plate, for a program that cuts it; one for both languages
    welder-pack.pdf, .es.pdf   the drawings for the welder in one file

The site serves them from there (docs/src/pages/files/drawings), so there is no second copy. See oniri_gen/drawings.py and oniri_gen/wiring.py."""
import sys

from oniri_gen import ROOT, assembly, drawings, outputs, pdf, wiring, words
from oniri_gen import robot as robot_yaml


def texts(robot, root=ROOT):
    """Path, from the root of the repository, to text."""
    plan, cables, speakers, files = assembly.load(robot, root), wiring.load(robot, root), words.load(root), {}
    for lang, say in speakers.items():
        end = words.SUFFIX[lang]
        made = drawings.sheets(robot, plan, speakers, lang)
        for id, sheet in ({d.id: d.sheet for d in made} | wiring.sheets(robot, cables, say)).items():
            files |= {f"{id}{end}.svg": sheet.svg(), f"{id}{end}.pdf": pdf.write([sheet], sheet.title, lang)}
        files |= {f"{d.id}.dxf": d.dxf for d in made if d.dxf}
        files[f"{drawings.PACK}{end}.pdf"] = pdf.write(drawings.pack(robot, plan, made, say), say("Drawings for the welder"), lang)
    drawings.build(robot, plan, speakers)  # it says the names that only the page shows
    words.check(speakers["es"])
    return {f"{drawings.FOLDER}/{name}": text for name, text in files.items()}


def generate(root=ROOT):
    """Returns the paths of the files that were written or removed."""
    wanted = {name: text.encode() for name, text in texts(robot_yaml.load(root), root).items()}
    return outputs.sync(root, wanted, [drawings.FOLDER])


def main():
    try:
        changed = generate()
    except robot_yaml.SourceError as error:
        print(error, file=sys.stderr)
        return 1
    print("\n".join(f"changed {name}" for name in changed) or "drawings are up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())
