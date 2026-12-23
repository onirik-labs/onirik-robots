"""The installed packages are the ones pyproject.toml pins."""
import tomllib
from importlib.metadata import version
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def test_installed_versions_match_the_pins():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    pins = project["project"]["dependencies"] + project["dependency-groups"]["dev"]
    for name, pinned in (p.split("==") for p in pins):
        assert version(name) == pinned, name


def test_cad_and_physics_import_together():
    import build123d
    import mujoco

    assert build123d.Box(1, 1, 1).volume == pytest.approx(1.0)
    assert mujoco.MjModel.from_xml_string("<mujoco/>").nbody == 1
