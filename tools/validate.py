"""make validate: check hardware/robot.yaml and hardware/bom.csv."""
import sys

from oniri_gen import bom, robot, validate


def main():
    try:
        description, rows = robot.load(), bom.load()
        found = validate.problems(description, rows)
        lines = [] if found else validate.report(description, rows)
    except robot.SourceError as error:
        found = [str(error)]
    if found:
        print("\n".join(found), file=sys.stderr)
        return 1
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
