"""make test-accept: one change to a source reaches every file that depends on it, and no other."""
import os
import re
import shutil
import subprocess

import pytest
from oniri_gen import ROOT, config
from oniri_gen import robot as robot_yaml

TREES = ("hardware", "tools", "simulation/generated", "simulation/browser/generated", "simulation/assets", "simulation/oniri_sim", "docs/src/data", "docs/src/styles", "docs/src/pages", "docs/src/components", "docs/src/scripts", "docs/public")


@pytest.fixture
def repo(tmp_path):
    """A copy of the sources, the tools and the committed files, which must be up to date."""
    for tree in TREES:
        shutil.copytree(ROOT / tree, tmp_path / tree, ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("Makefile", "README.md"):
        shutil.copy(ROOT / name, tmp_path)
    assert stale(tmp_path) == set()
    return tmp_path


def edit(root, name, old, new):
    text = (root / name).read_text()
    assert text.count(old) == 1, f"{old!r} is in {name} {text.count(old)} times"
    (root / name).write_text(text.replace(old, new))


def make(root, target):
    """RUN is empty, so that the copy uses the Python environment of this test."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("MAKE")}
    return subprocess.run(["make", "-s", target, "RUN="], cwd=root, env=env, capture_output=True, text=True)


def stale(root):
    """The files that make check names. It fails if there is one, and only then."""
    done = make(root, "check")
    if done.returncode == 0:
        assert (done.stdout, done.stderr) == ("sources valid, every generated file is up to date\n", "")
        return set()
    lines, summary = done.stderr.split("\n\n", 1)
    assert "If a source changed, run make generate" in summary, done.stderr
    return {line.split(":")[0] for line in lines.splitlines()}


def generate(root):
    """Run make generate. Returns the files that have other bytes afterwards."""
    before = content(root)
    done = make(root, "generate")
    assert done.returncode == 0, done.stderr
    after = content(root)
    return {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}


def content(root):
    return {file.relative_to(root).as_posix(): file.read_bytes() for file in root.rglob("*") if file.is_file() and "__pycache__" not in file.parts}


def test_a_bigger_wheel_changes_models_cad_docs_data_and_poster(repo):
    edit(repo, "hardware/robot.yaml", "diameter_m: 0.180", "diameter_m: 0.190")
    named = stale(repo)
    changed = generate(repo)
    wanted = {f"simulation/generated/{cfg.id}.{kind}" for cfg in config.valid(robot_yaml.load(repo)) for kind in ("xml", "urdf")}
    for name in ("v0.step", "robot.glb", "parts/wheel_left.step"):
        wanted |= {f"hardware/generated/{name}", f"docs/public/files/{name}"}
    wanted |= {"hardware/generated/manifest.json", "docs/public/poster.svg", "docs/public/site.json", "README.md"}  # the README has the size of the wheels
    wanted |= {f"docs/src/data/{name}.json" for name in ("robot", "parts", "configs", "build")}
    wanted |= {f"hardware/generated/drawings/{name}" for name in ("wheel-bracket.svg", "wheel-bracket.es.svg", "wheel-bracket.pdf", "welded-plates.svg", "welder-pack.es.pdf")}
    assert wanted <= changed
    assert "docs/src/data/bom.json" not in changed and "3,026.47 EUR" in (repo / "README.md").read_text()  # a wheel size does not change the cost
    assert not [name for name in changed if "battery" in name and not name.startswith("docs/src/data/build/")]  # a step picture shows the whole robot, wheels too
    assert "hardware/generated/drawings/lidar-shelf.svg" not in changed
    for name in ("simulation/generated/v0.xml", "docs/src/data/parts.json", "docs/public/poster.svg", "hardware/generated/manifest.json"):
        assert name in named
    assert stale(repo) == set()


def test_a_price_changes_only_the_files_that_show_a_cost(repo):
    edit(repo, "hardware/bom.csv", "24 V 13.4 A\",1,61,", "24 V 13.4 A\",1,62,")
    wanted = {"README.md", "docs/src/data/bom.json", "docs/src/data/configs.json", "docs/public/site.json"}
    assert stale(repo) == wanted
    assert generate(repo) == wanted
    assert stale(repo) == set()


def test_a_hand_edit_of_any_kind_of_file_is_named_and_undone(repo):
    edited = {
        "README.md", "simulation/generated/v0.xml", "simulation/browser/generated/warehouse.xml", "docs/src/data/parts.json", "docs/public/site.json", "docs/public/poster.svg",
        "docs/public/files/v0.step", "docs/public/files/robot.glb", "hardware/generated/parts/battery.step",
        "hardware/generated/drawings/frame.svg", "hardware/generated/drawings/clamp-plate.dxf",
    }  # fmt: skip
    for name in edited - {"README.md"}:
        (repo / name).write_bytes((repo / name).read_bytes() + b" ")
    row = re.search(r"\| `v0` \| [\d,.]+ EUR", (repo / "README.md").read_text()).group()  # the total changes with every price
    edit(repo, "README.md", row, "| `v0` | 999 EUR")
    extra = {"simulation/generated/v0-mast.xml", "docs/src/data/old.json", "docs/public/files/parts/old.step", "hardware/generated/drawings/old.svg"}
    for name in extra:
        (repo / name).write_text("")
    assert stale(repo) == edited | extra
    assert generate(repo) == edited | extra
    assert stale(repo) == set()


def test_a_stray_file_that_would_be_published_is_named_and_kept(repo):
    strays = {"docs/public/notes.txt", "docs/public/old/site.json"}
    (repo / "docs/public/old").mkdir()
    for name in strays:
        (repo / name).write_text("")
    assert stale(repo) == strays
    assert generate(repo) == set()
    assert stale(repo) == strays


def test_the_mast_is_rejected_as_a_concept():
    with pytest.raises(config.ConfigError) as error:
        config.parse("v0-mast", robot_yaml.load())
    assert error.value.reason == "concept"
