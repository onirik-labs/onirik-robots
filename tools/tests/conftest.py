import copy
import shutil

import example_modules
import pytest
from oniri_gen import ROOT, bom
from oniri_gen import robot as robot_yaml


@pytest.fixture
def robot():
    """The real robot, as a copy that a test can edit in memory."""
    return robot_yaml.Robot(copy.deepcopy(robot_yaml.load().data))


@pytest.fixture
def rows():
    return bom.load()


@pytest.fixture
def modular(robot, rows):
    """The real robot and bill of materials with the two modules of example_modules.py."""
    return example_modules.add(robot, rows)


@pytest.fixture
def sources(tmp_path):
    """A copy of the source files on disk; edit(name, old, new) changes one."""
    (tmp_path / "hardware").mkdir()
    for name in ("robot.yaml", "robot.schema.json", "bom.csv", "datasheets.csv"):
        shutil.copy(ROOT / "hardware" / name, tmp_path / "hardware" / name)

    def edit(name, old, new):
        file = tmp_path / "hardware" / name
        text = file.read_text()
        assert text.count(old) == 1, f"{old!r} is in {name} {text.count(old)} times"
        file.write_text(text.replace(old, new))
        return tmp_path

    return edit
