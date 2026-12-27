"""make pack without the simulation: change files, the quick checks, and what the page says about numbers that are missing."""
import math
import re

import pytest
import yaml
from oniri_gen import ROOT, bom
from oniri_gen.robot import SourceError
from oniri_pack import change, checks, edit, findings

import pack

BATTERY = "/components/battery/mount/xyz_m/0"
SECOND = {
    "name": "Second battery", "system": "power", "status": "estimate", "size_m": [0.1, 0.1, 0.1],
    "mount": {"parent": "floor_plate", "xyz_m": [0.0, 0.0, 0.0], "rpy_deg": [0, 0, 0]}, "mass": {"status": "estimate", "kg": 3.0}, "bom": ["battery_2"],
}  # fmt: skip
ROW = {"id": "battery_2", "part": "A second battery", "qty": 1, "unit_price_eur": 200, "price_status": "estimate"}


def written(tmp_path, **content):
    file = tmp_path / "try-this.yaml"
    file.write_text(yaml.safe_dump({"title": "Try", "reason": "To see"} | content))
    return file


def changed(tmp_path, **content):
    """The robot with this change."""
    change.apply(change.load(written(tmp_path, **content)), ROOT, tmp_path / "copy")
    return checks.load(tmp_path / "copy")


def test_without_a_change_the_copy_has_the_same_bytes(tmp_path):
    change.apply(None, ROOT, tmp_path)
    for name in change.SOURCES:
        assert (tmp_path / "hardware" / name).read_bytes() == (ROOT / "hardware" / name).read_bytes()


def test_set_changes_one_value_and_keeps_every_comment(tmp_path):
    changed(tmp_path, robot={"set": {BATTERY: 0.1}})
    old, new = ((root / "hardware/robot.yaml").read_text().splitlines() for root in (ROOT, tmp_path / "copy"))
    (before, after), = [(a, b) for a, b in zip(old, new, strict=True) if a != b]
    assert (before.replace("[-0.210, 0.072, 0.003]", "[0.1, 0.072, 0.003]"), "# at the back" in after) == (after, True)
    assert change.differences(ROOT, tmp_path / "copy") == [("/components/battery/mount/xyz_m", [-0.21, 0.072, 0.003], [0.1, 0.072, 0.003])]


def test_add_a_battery_with_its_row(tmp_path):
    today = checks.load(ROOT)
    robot = changed(tmp_path, robot={"add": {"/components/battery_2": SECOND}}, bom={"add": [ROW]})
    assert checks.totals(robot)["mass_kg"] == pytest.approx(checks.totals(today)["mass_kg"] + 3)
    assert checks.totals(robot)["cost_eur"] == checks.totals(today)["cost_eur"] + 200
    assert "# frame_xyz_m is where" in (tmp_path / "copy/hardware/robot.yaml").read_text()


def test_remove_a_part_and_its_rows(tmp_path):
    robot = changed(tmp_path, robot={"remove": ["/components/network_switch"]}, bom={"remove": ["network_switch", "patch"]})
    assert "network_switch" not in {p.id for p in robot.parts} | {row.id for row in robot.rows}


def test_set_a_price(tmp_path):
    robot = changed(tmp_path, bom={"set": {"frame": {"unit_price_eur": 250, "price_status": "estimate"}}})
    assert bom.cost(robot.rows).unpriced == bom.cost(bom.load()).unpriced - 1
    assert [where for where, *_ in change.differences(ROOT, tmp_path / "copy")] == ["bom.csv: frame, unit_price_eur", "bom.csv: frame, price_status"]


@pytest.mark.parametrize(("content", "why"), [
    ({"robot": {"set": {"/components/batery/mass/kg": 1}}}, "is not in robot.yaml"),
    ({"robot": {"set": {"/components/battery": 1}}}, "whole block"),
    ({"robot": {"add": {"/components/battery": SECOND}}}, "already there"),
    ({"robot": {"remove": ["/components/horn"]}}, "is not in robot.yaml"),
    ({"robot": {"set": {BATTERY: "far"}}}, "battery"),
    ({"robot": {"remove": ["/components/battery/size_m"]}}, "battery"),
    ({"bom": {"set": {"horn": {"qty": 1}}}}, "no row 'horn'"),
    ({"bom": {"set": {"battery": {"price": 1}}}}, "no column 'price'"),
    ({"bom": {"add": [ROW | {"id": "battery"}]}}, "already"),
    ({"bom": {"remove": ["battery"]}}, "battery is not in bom.csv"),
    ({"robot": {"add": {"/components/battery_2": SECOND}}}, "battery_2 is not in bom.csv"),
])  # fmt: skip
def test_a_change_that_cannot_work_says_why(tmp_path, content, why):
    with pytest.raises(SourceError, match=why):
        changed(tmp_path, **content)


@pytest.mark.parametrize("content", [{}, {"robot": {"move": {}}}, {"robots": {}}, {"title": ""}, {"robot": {"set": [1]}}, {"robot": [1]}])
def test_a_wrong_file_is_refused(tmp_path, content):
    with pytest.raises(SourceError):
        change.load(written(tmp_path, **content))


def test_a_list_gets_and_loses_a_value():
    text = edit.Text("a: [1, 2]  # why\nb: { c: 3 }\n")
    text.add("/a/-", 4)
    text.remove("/a/0")
    text.add("/b/d", "five")
    text.remove("/b/c")
    assert yaml.safe_load(text.text) == {"a": [2, 4], "b": {"d": "five"}}
    assert "# why" in text.text


def test_the_examples_give_a_robot(tmp_path):
    for file in (ROOT / "simulation/changes").glob("*.yaml"):
        change.apply(change.load(file), ROOT, tmp_path / file.stem)
        assert not checks.warnings(checks.load(tmp_path / file.stem)), file.name


def test_the_examples_of_the_guide_work(tmp_path):
    page = (ROOT / "docs/src/content/docs/simulation/try-a-change.md").read_text()
    examples = re.findall(r"```yaml\n(.*?)```", page, re.S)
    assert len(examples) == 2
    for i, text in enumerate(examples):
        (tmp_path / f"example-{i}.yaml").write_text(text)
        change.apply(change.load(tmp_path / f"example-{i}.yaml"), ROOT, tmp_path / str(i))
        robot = checks.load(tmp_path / str(i))
        assert not checks.warnings(robot) and not [c for c in checks.contacts(robot) if c.gap_mm < 0]


def test_parts_in_the_same_place_are_listed(tmp_path):
    assert not [c for c in checks.contacts(checks.load(ROOT)) if c.gap_mm < 0]
    found = checks.contacts(changed(tmp_path, robot={"set": {BATTERY: -0.1}}))
    assert ("battery", "power_supply") in {c.ids for c in found if c.gap_mm < 0}


def test_a_robot_that_falls_over_is_not_simulated(tmp_path, monkeypatch):
    heavy = change.load(written(tmp_path, robot={"set": {"/components/battery/mass/kg": 200, BATTERY: 0.2}}))
    with pytest.raises(SourceError, match="falls over"):
        pack.pack(heavy, True, tmp_path / "packs", tmp_path / "cache")
    assert not (tmp_path / "packs").exists()


def test_accept_writes_the_sources_and_only_a_good_change(tmp_path, sources):
    root = sources("bom.csv", "frame,", "frame,")
    good = change.load(written(tmp_path, robot={"set": {BATTERY: 0.1}}))
    pack.accept(good, root)
    assert checks.load(root).data.get(BATTERY) == 0.1
    before = (root / "hardware/robot.yaml").read_bytes()
    with pytest.raises(SourceError):
        pack.accept(change.load(written(tmp_path, robot={"set": {BATTERY: "far"}})), root)
    assert (root / "hardware/robot.yaml").read_bytes() == before


def test_a_missing_number_is_not_known_yet():
    assert findings.num(None) == findings.num(math.nan) == findings.num(math.inf) == "not known yet"
    assert (findings.num(-0.001, 1, "m"), findings.num(1234.5, 0, "N")) == ("0.0\u00a0m", "1,234\u00a0N")
    assert (findings.difference(1.0, 1.04, "m", 1), findings.difference(1.0, 0.5, "m", 1), findings.difference(None, 1, "m", 1)) == ("same", "−0.5\u00a0m", "")


def test_packs_are_not_in_git():
    assert "/packs/" in (ROOT / ".gitignore").read_text().splitlines()
