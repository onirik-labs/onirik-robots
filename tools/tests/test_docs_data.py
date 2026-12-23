"""The data of the site: the JSON files, the two README tables and the poster."""
import json
import re

import bom_table
import gen_docs_data
import pytest
import specs_table
from oniri_gen import bom, cad, docs_data, outputs, poster
from oniri_gen.robot import SourceError, TbdError

from hardware.cad import registry

README = f"before\n{bom_table.START}\nold\n{bom_table.END}\nafter\n"


@pytest.fixture
def data(robot, rows):
    return docs_data.build(robot, rows)


@pytest.mark.parametrize("which, ids", [("robot", ["v0"]), ("modular", ["v0", "v0-lid", "v0-tray", "v0-lid-tray"])])
def test_ids_and_files_agree_in_every_file(request, rows, which, ids):
    robot = request.getfixturevalue(which)
    data = docs_data.build(robot, rows)
    assert [c["id"] for c in data["configs.json"]["configs"]] == ids
    parts = {p["id"]: p for p in data["parts.json"]["parts"]}
    rows = {r["id"]: r for r in data["bom.json"]["rows"]}
    for part in parts.values():
        assert part["bom"] and all(part["id"] in rows[id]["parts"] for id in part["bom"])
        assert (part["shape"] is not None) == part["solid"]
    configs = data["configs.json"]
    assert set(configs["configs"][-1]["parts"]) == parts.keys()
    files = [f for x in (*parts.values(), *configs["configs"], configs) for f in x["files"].values()]
    assert {f"files/{name}" for name in cad.contents(robot, cad.build(robot))} == set(files)
    assert data["site.json"]["configs"][0].items() <= configs["configs"][0].items()


def test_modules_say_why_they_can_be_selected(modular, rows):
    data = docs_data.build(modular, rows)
    modules = {m["id"]: m for m in data["configs.json"]["modules"]}
    lid = modules["lid"]
    assert (lid["selectable"], lid["parts"], lid["mass_kg"], lid["reason"]) == (True, ["lid_plate"], 2, "Fits V0 revision K6.1. Not built yet.")
    assert (lid["mass_status"], lid["price_status"], lid["cost"]) == ("estimate", "estimate", {"eur": 40, "unpriced": 0})
    for module in data["site.json"]["modules"]:  # the main site reads these
        assert module.items() <= modules[module["id"]].items()
    assert not modules["mast"]["selectable"]
    assert modules["mast"]["reason"] == "Planned for a future version: V0 revision K6.1 has no mast socket to attach it to."
    assert data["configs.json"]["aliases"] == {"v0-tray-lid": "v0-lid-tray"}


def test_only_the_mast_is_a_module_and_it_has_no_numbers(data):
    (mast,) = data["configs.json"]["modules"]
    assert mast == {"id": "mast", "name": "Sensor mast", "availability": "concept", "selectable": False, "parts": [], "reason": mast["reason"],
                    "mass_kg": None, "mass_status": None, "cost": None, "price_status": None}  # fmt: skip
    assert data["configs.json"]["aliases"] == {} and [c["cost"] for c in data["configs.json"]["configs"]] == [{"eur": 3026.47, "unpriced": 6}]


def test_what_the_model_does_not_show_is_listed(data):
    assert {"service", "mesh"} <= set(data["bom.json"]["not_on_model"])
    welds = next(p for p in data["parts.json"]["parts"] if p["id"] == "welds_and_bolts")
    assert welds["shape"] is None


def test_a_result_is_as_certain_as_its_weakest_number(data):
    specs = {s["id"]: s for s in data["robot.json"]["specs"]}
    assert (specs["mass"]["value"], specs["mass"]["status"]) == (35.2, "estimate")
    assert (specs["width"]["value"], specs["width"]["status"]) == (584, "listing")
    assert (specs["lidar"]["label"], specs["lidar"]["value"]) == ("2D lidar", "Slamtec RPLIDAR C1")


def test_an_unknown_value_is_null_and_an_unknown_mass_stops(robot, rows):
    robot.data["power"]["battery_energy_wh"] = "TBD"
    specs = {s["id"]: s for s in docs_data.build(robot, rows)["robot.json"]["specs"]}
    assert (specs["battery_energy"]["value"], specs["battery_energy"]["status"]) == (None, "TBD")
    robot.data["components"]["battery"]["mass"]["kg"] = "TBD"
    with pytest.raises(TbdError, match="/components/battery/mass/kg"):
        docs_data.build(robot, rows)


def test_the_readme_table_shows_both_totals_with_their_unpriced_count(modular, rows):
    robot, text = modular, bom_table.update(README, modular, rows)
    assert "| `v0` | 3,026.47 EUR | 6 |" in text and "| `v0-lid-tray` | 3,096.47 EUR | 6 |" in text
    assert text.startswith("before\n") and text.endswith("\nafter\n") and "old" not in text
    assert bom_table.update(text, robot, rows) == text
    with pytest.raises(SourceError, match="README.md needs one"):
        bom_table.update("no markers", robot, rows)


def test_the_readme_numbers_are_those_of_the_specs_page(robot, rows, data):
    readme, cost = f"before\n{specs_table.START}\nold\n{specs_table.END}\nafter\n", bom.cost(rows, [])
    text = specs_table.update(readme, data["robot.json"]["specs"], cost)
    for row in ("| Size | 705 × 584 × 535 mm, length × width × height (estimate) |", "| Mass | 35.2 kg (estimate) |", "| Battery | Anker SOLIX C300, 288 Wh |",
                "| Drive | Differential drive, two hub motors, 180 mm wheels |", "| 2D lidar | Slamtec RPLIDAR C1 |", "| Cost of the parts | 3,026.47 EUR, and 6 parts have no price yet |"):
        assert row in text  # a number from a maker has no mark; a name has none either
    assert text.startswith("before\n") and text.endswith("\nafter\n") and "old" not in text
    assert specs_table.update(text, data["robot.json"]["specs"], cost) == text
    robot.data["power"]["battery_energy_wh"] = "TBD"
    assert "| Battery | Anker SOLIX C300, To be confirmed |" in specs_table.table(docs_data.build(robot, rows)["robot.json"]["specs"], cost)
    with pytest.raises(SourceError, match="README.md needs one <!-- SPECS_TABLE_START -->"):
        specs_table.update("no markers", data["robot.json"]["specs"], cost)


def test_the_poster_hides_what_is_behind(robot):
    box = {p.id: p for p in registry.parts(robot)}["battery"]
    count = lambda svg: len(re.findall("M", svg.split('<path d="')[1]))  # noqa: E731
    assert count(poster.write([box], "x")) == 9  # of the twelve edges of a box, three are at the back
    svg = poster.write(registry.parts(robot), "Onirik V0")
    assert "currentColor" in svg and not re.search(r"#[0-9A-Fa-f]{3}|rgb", svg)


def test_sync_writes_only_what_changed_and_removes_the_rest(tmp_path):
    (tmp_path / "ours").mkdir()
    (tmp_path / "ours/old.json").write_text("")
    (tmp_path / "theirs.txt").write_text("")
    (tmp_path / "theirs").mkdir()
    (tmp_path / "ours/link").symlink_to(tmp_path / "theirs")
    wanted = {"ours/a.json": b"1", "b.svg": b"2"}
    assert outputs.sync(tmp_path, wanted, ["ours"]) == ["ours/a.json", "b.svg", "ours/link", "ours/old.json"]
    assert outputs.sync(tmp_path, wanted, ["ours"]) == []
    assert (tmp_path / "theirs.txt").exists() and (tmp_path / "theirs").exists()


def test_the_json_files_have_no_nan(robot, rows):
    for name, text in gen_docs_data.texts(robot, rows).items():
        if name.endswith(".json"):
            json.loads(text, parse_constant=lambda found: pytest.fail(f"{found} in {name}"))
    with pytest.raises(ValueError):
        gen_docs_data._json(float("nan"))


def test_a_missing_readme_is_named(robot, rows, tmp_path):
    with pytest.raises(SourceError, match="^README.md: missing$"):
        gen_docs_data.texts(robot, rows, tmp_path)
