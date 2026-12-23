"""The wiring: one list of cables behind the diagrams and the pages, with every rule that keeps people safe."""
import copy
import json
import re

import pytest

from oniri_gen import ROOT, config, derived, wiring
from oniri_gen import robot as robot_yaml
from oniri_gen.robot import SourceError

from hardware.cad import registry  # oniri_gen puts it on the import path


@pytest.fixture(scope="module")
def robot():
    return robot_yaml.load(ROOT)


@pytest.fixture(scope="module")
def data(robot):
    return wiring.load(robot)


def broken(tmp_path, change):
    """The folder of a repository whose wiring.yaml is different."""
    text = (ROOT / wiring.NAME).read_text()
    assert change[0] in text
    (tmp_path / "hardware/assembly").mkdir(parents=True)
    (tmp_path / wiring.NAME).write_text(text.replace(*change, 1))
    return tmp_path


@pytest.mark.parametrize(("change", "message"), [
    (("revision: K6", "revision: K4"), "it is for revision K4"),
    (("torque_nm: 8 ", "torque_nm: 9 "), "robot.yaml has 8"),
    (("trip_v: 26.5", "trip_v: 28"), "must trip before the supply"),
    (("id: PE2", "id: PE1"), "PE1 is there twice"),
    (("group: data", "group: dataa"), "there is no group dataa"),
    (("A, DC-, B, DC+, C]", "A, DC-, B, DC-, C]"), "driver_terminals"),
    (("wait {wait_s} s", "wait {wait} s"), "wait"),
])  # fmt: skip
def test_a_mistake_in_the_file_is_named(robot, tmp_path, change, message):
    with pytest.raises(SourceError, match=message):
        wiring.load(robot, broken(tmp_path, change))


def test_a_cable_without_a_place_on_a_diagram_stops_the_generator(robot, data):
    more = copy.deepcopy(data)
    more["cables"].append(more["cables"][0] | {"id": "X1"})
    with pytest.raises(SourceError, match="X1"):
        wiring.sheets(robot, more)


def test_every_cable_is_named_on_a_diagram(robot, data):
    words = {word for sheet in wiring.sheets(robot, data).values() for _, _, word, *_ in sheet.words}
    assert {cable["id"] for cable in data["cables"]} <= words


@pytest.mark.parametrize(("mm2", "awg"), [(0.5, 20), (0.75, 18), (1, 16), (2.5, 12), (3.3, 12), (4, 10)])
def test_the_awg_size_is_never_thinner(mm2, awg):
    # The area of the AWG sizes, in mm2, from the standard table (ASTM B258)
    area = {20: 0.518, 18: 0.823, 16: 1.31, 14: 2.08, 12: 3.31, 10: 5.26, 8: 8.37}
    assert wiring.awg(mm2) == awg
    assert area[awg] >= mm2 > area.get(awg + 2, 0)


def test_no_safety_rule_is_lost(robot, data):
    """Each of these has to stay in the rules that stand at the top of the pages. Do not make this list shorter to pass.
    2026-12-21 (owner): the rules of the robot as built. No relay and no precharge: each driver hangs on its own fuse, and the AC button of
    the Anker is the stop. Floor driving is allowed at the speed limit, with 3 m clear and a hand at the AC button; a new robot first in the air."""
    before, driving = (" ".join(data["safety"][key]) for key in ("before", "driving"))
    for words in (
        "qualified electrician", "terminal cover", "the cover stays on", "120 V is dangerous too", "to the local rules", "unplug it, and wait 30 s",
        "The AC button of the Anker is the stop", "not next to each other", "does not tolerate reversed polarity",
        "No USB cable goes into a motor driver while it has 24 V", "roll on in IDLE", "cannot take energy back", "no brake",
    ):  # fmt: skip
        assert words in before, words
    for words in ("Two people: one drives", "with a hand at the AC button", "Keep 3 m clear", "no other people", "Never faster than the speed limit: 0.3 m/s today", "0.5 m/s is the most", "wheels in the air first", "lower than 215.8 mm", "open top is not a load surface", "Nothing goes on it until a plate is designed and bolted on", "does not drive backwards", "Never drive while the battery charges", "more than the motors can give", "never a step"):
        assert words in driving, words


def test_the_terminals_of_the_driver_are_in_the_order_of_the_board(robot, data):
    """From left to right, with the capacitors above: the drawing in the datasheet of the ODrive S1. The wrong order destroys a driver."""
    order = ["R-", "R+", "A", "DC-", "B", "DC+", "C"]
    assert data["driver_terminals"] == order
    assert ", ".join(order) in next(c for c in data["cables"] if c["id"] == "P2")["do"]
    drawn = sorted((x, word) for x, y, word, *_ in wiring.sheets(robot, data)["wiring-power"].words if word in order and y > 170)
    assert [word for _, word in drawn] == order


def test_the_first_power_test_ends_with_the_first_drive(data):
    """As built (owner, 2026-12-21): no relay and no precharge. The test goes from the table to the wheels in the air, then to the floor."""
    assert not any("precharge" in q or "relay" in q for q in data["questions"])
    tests = {t["id"]: t for t in data["first_power"]}
    assert list(tests) == ["bench", "dead", "supports", "floor"]
    assert not any("wait" in test for test in tests.values())
    assert "wheels turn free in the air" in tests["supports"]["where"] and "AC button" in tests["supports"]["where"]
    assert any("AC button" in c["do"] for c in tests["supports"]["checks"]) and any("disarmed" in c["expect"] for c in tests["supports"]["checks"])
    assert "Only after every check above has passed" in tests["floor"]["where"]


def test_the_settings_fit_the_supply_and_the_motor(data):
    settings = {s["name"]: s for s in data["settings"]}
    first = lambda name: float(settings[name]["first"])  # noqa: E731
    for column in ("first", "later"):
        assert float(settings["config.dc_max_negative_current"][column]) == -0.01  # 0 switches the motor off at once
        assert float(settings["config.max_regen_current"][column]) == 0
        assert float(settings["axis0.config.motor.current_soft_max"][column]) < float(settings["axis0.config.motor.current_hard_max"][column])
    assert first("config.dc_bus_undervoltage_trip_level") < 24 < first("config.dc_bus_overvoltage_trip_level") < 27.6
    assert first("axis0.config.motor.current_soft_max") <= 5 and first("axis0.config.torque_soft_max") <= 5  # what the motor can take all the time
    assert first("axis0.config.torque_soft_min") == -first("axis0.config.torque_soft_max")
    assert settings["axis0.controller.config.control_mode"]["first"] == "VELOCITY_CONTROL"
    names = list(settings)
    assert names[-2:] == ["config.brake_resistor0.resistance", "config.brake_resistor0.enable"]  # only when everything else is right


def test_mains_work_is_for_an_electrician(data):
    for cable in data["cables"]:
        if cable["id"] in ("PE1", "PE2", "AC3"):
            assert cable["who"] == "electrician"


def test_the_two_boards_at_the_ends_of_the_can_cable_have_the_resistor(data):
    assert [t["resistor"] for t in data["termination"]] == [True, False, True]


def test_numbers_come_from_the_robot(robot, data):
    text = json.dumps({k: v for k, v in data.items() if k != "tutorial"})  # the tutorial is filled cable by cable: test_tutorial.py
    assert not re.search(r"\{[a-z_]+\}", text)
    mass = f"{derived.mass_kg(registry.parts(robot, config.default(robot))):.1f}"
    assert data["first_power"][-1]["checks"][-1]["expect"] == f"About {mass} kg"


def test_each_driver_has_its_own_fuse_in_the_robot(robot, data):
    """Owner, 2026-12-17: one 30 A fuse for each driver after the + stud, and the fuse beside the supply stays. Three in all, from a BOM row of packs of 2."""
    cables = {c["id"]: c for c in data["cables"]}
    assert cables["P1"]["to"].endswith("stud +") and "fuse of each motor driver" in cables["P3"]["do"]
    assert "to DC+ of its driver" in cables["P3"]["do"] and "relay" not in cables["P1"]["to"].lower()
    boxes = [word for x, y, word, *_ in wiring.sheets(robot, data)["wiring-power"].words if word == "30 A" and 84 < y < 150]
    assert len(boxes) == 3
    row = next(line for line in (ROOT / "hardware/bom.csv").read_text().splitlines() if line.startswith("fuse,"))
    assert "pack of 2" in row and row.split('",')[1].split(",")[0] == "2"
