"""make gen-models: write an MJCF and a URDF file for every configuration, and index.json that lists them."""
import argparse
import json
import sys
from pathlib import Path

from oniri_gen import ROOT, config, mjcf, model, outputs, robot, urdf

OUT = ROOT / "simulation" / "generated"


def files(description):
    """File name to text."""
    out, index = {}, []
    for cfg in config.valid(description):
        neutral = model.build(description, cfg)
        names = {"mjcf": f"{cfg.id}.xml", "urdf": f"{cfg.id}.urdf"}
        out[names["mjcf"]], out[names["urdf"]] = mjcf.write(neutral), urdf.write(neutral)
        index.append({
            "id": cfg.id,
            "files": names,
            "joints": [joint.name for joint in neutral.joints],
            "actuators": [mjcf.motor(joint) for joint in neutral.joints if joint.driven],
            "sites": [frame.id for frame in neutral.frames],
        })  # fmt: skip
    out["index.json"] = json.dumps({"schema": 1, "default": config.default(description).id, "configs": index}, indent=2) + "\n"
    return out


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--out", type=Path, default=OUT, help="folder to write to")
    out = args.parse_args().out
    try:
        written = files(robot.load())
    except robot.SourceError as error:
        print(error, file=sys.stderr)
        return 1
    changed = outputs.sync(out, {name: text.encode() for name, text in written.items()}, owned=["."] if out == OUT else [])
    print("\n".join(f"changed {name}" for name in changed) or "models are up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())
