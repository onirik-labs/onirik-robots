"""Every wire of the table test and of the robot: a person wires from these pictures, so none may be missing, and what nobody knows must say so."""
import re
import xml.etree.ElementTree as ET

import pytest
from oniri_gen import ROOT, connections, motor_pictures, motor_test, wiring
from oniri_gen import robot as robot_yaml

MOTOR_POWER = ("P1", "P2", "P3")


@pytest.fixture(scope="module")
def cables():
    return wiring.load(robot_yaml.load(ROOT))


@pytest.fixture(scope="module")
def test_(cables):
    return motor_test.load(robot_yaml.load(ROOT), cables)


@pytest.fixture(scope="module")
def data(cables, test_):
    return connections.load(cables, test_["steps"], motor_test.names(robot_yaml.load(ROOT), cables, test_["limits"]))


@pytest.fixture(scope="module")
def made(data, test_):
    return connections.build(data, test_["steps"])


def ends(one):
    return one["from"], one["to"]


def at(end):
    return end["at"] if isinstance(end["at"], list) else [end["at"]]


def test_nothing_is_missing(data, cables, test_):
    assert connections.problems(data, cables, test_["steps"]) == []


def test_every_cable_that_is_taken_out_is_named(data, cables, test_):
    for id in [c["id"] for c in cables["cables"]]:
        less = data | {"robot": [one for one in data["robot"] if one["cable"] != id]}
        assert f"robot: cable {id} has no connection, so it has no picture and no row in the checklist" in connections.problems(less, cables, test_["steps"])


def test_every_wire_that_is_taken_out_is_named(data, cables, test_):
    for set_ in connections.SETS:
        for one in data[set_]:
            less = data | {set_: [other for other in data[set_] if other["id"] != one["id"]]}
            assert connections.problems(less, cables, test_["steps"]), f"{set_}/{one['id']}"


def test_a_new_cable_and_a_new_step_need_a_connection(data, cables, test_):
    more = cables | {"cables": [*cables["cables"], {"id": "X9"}]}
    assert connections.problems(data, more, test_["steps"]) == ["robot: cable X9 has no connection, so it has no picture and no row in the checklist"]
    steps = [*test_["steps"], {"id": "new_step", "connects": 1}]
    assert connections.problems(data, cables, steps) == ["table: step new_step has 0 connections, and motor-test.yaml says connects: 1"]


@pytest.mark.parametrize("set_", connections.SETS)
def test_every_wire_has_a_picture_and_a_row_for_each_end(data, made, set_):
    drawn = connections.pictures(data)
    assert len(made[set_]) == len(data[set_]) > 30
    for one, record in zip(data[set_], made[set_]):
        svg = drawn[record["picture"]]
        ET.fromstring(svg)
        assert not re.search(r"style=|#[0-9a-f]{3,6}\b|rgb|<image|href", svg, re.I), one["id"]
        shown = " ".join(t.text for t in ET.fromstring(svg).iter("{http://www.w3.org/2000/svg}text")).replace("−", "-")
        assert [row["side"] for row in record["rows"]] == ["From"] * len(at(one["from"])) + ["To"] * len(at(one["to"]))
        for end in ends(one):
            for text in (connections.label(data["parts"], end), *at(end), data["ends"][end["with"]], one["wire"]["colour"], one["wire"]["size"]):
                assert text.replace("−", "-") in shown, (one["id"], text)
    ids = [row["id"] for record in made[set_] for row in record["rows"]]
    assert len(ids) == len(set(ids))


def test_what_nobody_knows_is_not_guessed(made):
    """These were not seen, or are not decided. When one is found out, take it out here and in connections.yaml."""
    said = {text for set_ in connections.SETS for one in made[set_] if (text := one.get("open"))}
    for known in ("size of the fuse screws", "the ends, under the foam", "colour of pin 2", "whether the plugs fit", "rating, earth of the adapter"):
        assert any(text.startswith("Not known, check:") and known in text for text in said), known


def test_the_drivers_hang_on_their_fuses_without_a_relay_on_the_robot(data):
    """As built (owner, 2026-12-21): no relay; each driver's DC+ and DC- go in with a ferrule, DC+ behind its own fuse."""
    dc = [end for one in data["robot"] if one["cable"] in MOTOR_POWER for end in ends(one) if at(end)[0] in ("DC+", "DC-")]
    assert len(dc) == 4 and {end["with"] for end in dc} == {"ferrule"}
    assert not [one["id"] for one in data["robot"] if any(end["part"] == "relay" for end in ends(one))]
    plus = [one for one in data["robot"] if one["cable"] == "P3" and any(at(end)[0] == "DC+" for end in ends(one))]
    assert len(plus) == 2 and all(one["from"]["part"] == "fuse" for one in plus)


def test_the_supply_is_drawn_like_its_label(data):
    """From the left, with the screws towards you. The datasheet of the LRS counts the same screws from the other side: 1 L, 2 N, 3 FG, 4 to 6 -V, 7 to 9 +V."""
    supply = data["parts"]["supply"]["terminals"]
    assert supply == {"+V": (1, 2, 3), "-V": (4, 5, 6), "earth": (7,), "N": (8,), "L": (9,)}
    drawn = [{"PE": "earth"}.get(name, name).replace("−", "-") for name in motor_pictures.SCREWS]
    assert drawn == [name for name, places in supply.items() for _ in places]


def test_the_texts_count_the_rings_right(data, test_):
    """Step 0a says how many rings the table needs."""
    used = [one for one in data["table"] if set(one["steps"]) & {"power_path", "terminals"}]
    colours = sorted(one["wire"]["colour"] for one in used for end in ends(one) if end["with"] == "ring")
    assert colours == ["black", "red", "red", "red"] and len(colours) == test_["limits"]["rings"]


def test_red_is_plus_and_black_is_minus(data):
    """A black wire of a motor or of a harness is not minus, and is not drawn like one."""
    for set_ in connections.SETS:
        for one in data[set_]:
            names = {t for end in ends(one) for t in at(end)}
            if one["wire"]["look"] == "plus":
                assert not names & {"-V", "DC-", "85", "A2"}, one["id"]
            if one["wire"]["look"] == "minus":
                assert not names & {"+V", "DC+", "A", "B", "C", "30", "87"}, one["id"]


LISTS = ["wheels", "table_tests"]


def on_page(test_, list_):
    """The steps of the guide of a list."""
    ids, first, last = [s["id"] for s in test_["steps"]], test_["pages"]["motor_test"], test_["pages"]["table_tests"]
    assert ids[0] == first
    return [s for s in test_["steps"] if (ids.index(s["id"]) < ids.index(last)) == (list_ == "wheels")]


@pytest.mark.parametrize("list_", LISTS)
def test_the_checklist_of_a_guide_has_every_wire_of_its_steps_and_no_other(data, made, test_, list_):
    """Read here from the steps themselves, and not from checklists. A wire that stays in from part 2 is not listed again."""
    steps = [s["id"] for s in on_page(test_, list_)]
    due = {one["id"] for one in data["table"] if set(one["steps"]) & set(steps)}
    stages = made["checklists"][list_]
    listed = [id for stage in stages for id in stage["wires"]]
    assert sorted(listed) == sorted(due)
    wires = {one["id"]: one for one in data["table"]}
    if list_ == "wheels":
        assert not {end["part"] for id in listed for end in ends(wires[id])} & {"stud_plus", "stud_minus"}  # the studs come in at step 10d
        for stage in stages:  # one driver at a time, and nothing of the CAN cable or the relay
            units = {end.get("unit", "0") for id in stage["wires"] for end in ends(wires[id])}
            assert stage["id"] == "second_driver" or units <= {"0"}, stage["id"]
        parts = {end["part"] for id in listed for end in ends(wires[id])}
        assert not parts & {"adapter", "driver_can", "can_out", "can_in", "timer", "lamp", "relay", "stop", "stop_fuse", "stop_joint"}


@pytest.mark.parametrize("list_", LISTS)
def test_the_checklist_of_a_guide_keeps_the_order_and_its_checks(made, test_, list_):
    stages, steps = made["checklists"][list_], on_page(test_, list_)
    assert [s["id"] for s in stages] == [s["id"] for s in steps]  # no step is left out
    for stage, step in zip(stages, steps):
        assert set(step.get("warn", [])) <= set(stage["warn"]) and stage["after"], stage["id"]
        assert [f["id"] for f in stage["fields"]] == [m["id"] for m in step.get("measure", [])], stage["id"]
    before = {s["id"]: " ".join(s["before"]) for s in stages}
    for id in {"check_wires", "connect_motor", "terminals", "laptop_on", "second_driver", "both_power", "can_cable"} & before.keys():
        assert before[id].startswith("AC off. Meter under 1 V. Plug out."), id
    if list_ == "wheels":
        assert "+24.0 V, no minus sign" in before["second_driver"] and "about 2 ohm, and no connection" in before["second_driver"]


@pytest.mark.parametrize(("id", "limit", "ticks"), [
    ("wire_ends", ("Rings fit supply and fuse", "ferrule fits the S1", "Pulled hard, no crimp moves"), ("ring M4 fits the screw of the supply", "goes over the screw of its holder, probably M5", "ferrule of 4 mm² fits the terminal of the S1", "pulled hard: no crimp moves")),
    ("mains_side", ("Switch 230V", "cover on", "plug out", "two people"), ("Switch 230V, cover on, plug out", "green beeps to the metal strip", "the size of its cores")),
    ("supply_alone", ("24.0 V while on, then under 1 V",), ("24.0 V while on, then under 1 V",)),
    ("check_wires", ("+24.0 V, no minus sign", "under 1 V"), ("+24.0 V, no minus sign",)),
    ("connect_motor", ("about 2 ohm", "no connection to its body", "No wire pulls out"), ("about 2 ohm", "no connection from each of its wires to its black body", "No wire pulls out")),
    ("terminals", ("Two people read it", "black DC-, red DC+"), ("Two people read it", "black DC-, red DC+")),
    ("isolator_test", ("No connection", "shell to shell", "ground to ground"), ("Metal shell to metal shell: no connection.", "Ground pin to ground pin: no connection.")),
    ("limits", ("Two people", "every value read back matches"), ("every value read back matches",)),
    ("switch_off", ("AC off, meter under 1 V, then both plugs out",), ("under 1 V, then both plugs out",)),
    ("can_cable", ("about 60 ohm",), ("about 60 ohm",)),
])  # fmt: skip
def test_a_limit_stands_on_its_step_and_has_a_box_in_its_checklist(made, test_, id, limit, ticks):
    """The steps have no box to write into. So the value that lets a person go on is on the step, and the tick and the number are in the checklist."""
    done = next(s for s in test_["steps"] if s["id"] == id)["done"]
    assert all(text in done for text in limit), done
    for stages in made["checklists"].values():
        for stage in stages:
            if stage["id"] == id:
                assert all(text in " ".join(stage["before"] + stage["after"]) for text in ticks), stage


def test_the_cores_of_the_mains_cord_have_their_european_colours_only(made):
    """Black is minus everywhere on these pages, so the black L of the US is in the notes and not on a wire."""
    cores = {one["id"]: one["colour"] for set_ in connections.SETS for one in made[set_] if one["id"] in ("T1", "T2", "T3", "AC3-L", "AC3-N", "AC3-PE")}
    assert cores == {"T1": "brown", "T2": "blue", "T3": "green, or green and yellow", "AC3-L": "brown", "AC3-N": "blue", "AC3-PE": "green, or green and yellow"}
    assert not [one["id"] for set_ in connections.SETS for one in made[set_] if "US:" in one["colour"]]


def test_the_wires_of_the_table_say_where_to_cut(made, data):
    """Our choice, not measured. The wires of one driver are 90 cm of each colour, and the parts list and the words of the step say the same numbers."""
    cut = {one["id"]: one["length_cm"] for one in data["table"] if "length_cm" in one}
    assert {one["id"] for one in data["table"] if one.get("cable") in ("P1", "P2")} >= cut.keys() >= {"T4-0", "T5-0", "T6-0", "T4-1", "T5-1", "T6-1"}
    for unit in "01":  # each driver its own three wires
        assert cut[f"T4-{unit}"] + cut[f"T5-{unit}"] == cut[f"T6-{unit}"] == 90
    shown = {one["id"]: one for one in made["table"]}
    for id, cm in cut.items():
        assert shown[id]["length"] == f"{cm} cm" and f", {cm} cm</text>" in connections.pictures(data)[f"table-{id}"], id


def test_the_mains_cord_has_insulated_rings_of_its_own_size(data, made):
    """The screws of the supply are open: a ring cannot slip out. The yellow ones are for 4-6 mm² and do not hold a core of 1 mm²."""
    for set_ in connections.SETS:
        mains = [one for one in data[set_] if one["id"] in ("T1", "T2", "T3", "AC3-L", "AC3-N", "AC3-PE")]
        assert len(mains) == 3
        for one in mains:
            assert (one["to"]["part"], one["to"]["with"]) == ("supply", "ring"), one["id"]
            assert one["to"]["fit"] == "insulated ring, red, 0.5-1.5 mm²: the electrician decides"


def test_one_picture_has_the_ends_of_the_wires_of_the_supply(data):
    svg = connections.pictures(data)["cuts-step"]
    shown = re.findall(r"<text[^>]*>([^<]*)</text>", svg)
    assert [text for text in shown if re.match(r"(Red|Black)( \d)?: ", text)] == ["Red 1: 20 cm", "Red 2: 70 cm", "Black: 90 cm"]
    fits = ["Yellow ring, M4", "Yellow ring, probably M5", "Yellow ring, probably M5", "Ferrule, 4 mm²", "Yellow ring, M4", "Ferrule, 4 mm²"]
    assert [text for text in shown if text in set(fits)] == fits
    assert "2 yellow rings M4 and 2 yellow rings M5, all 4-6 mm²" in shown
    assert "M is the hole for the screw" in svg and "No screw is measured yet" in svg
    assert not re.search(r"stud|block", svg, re.I)


def test_the_list_to_cut_has_every_wire_for_one_driver(data, made):
    """The owner stood in front of the coil and did not find how long and how many (2026-12-16)."""
    svg = connections.pictures(data)["cuts-all"]
    shown = re.findall(r"<text[^>]*>([^<]*)</text>", svg)
    assert [text for text in shown if re.match(r"(Red|Black)( \d)?: ", text)] == ["Red 1: 20 cm", "Red 2: 70 cm", "Black: 90 cm"]
    assert "In all 90 cm red and 90 cm black, for one driver" in shown and "2 ferrules" in shown
    assert {"Driver 0, DC+", "Driver 0, DC-"} <= set(shown)
    assert not re.search(r"stud|block", svg, re.I)


def test_a_number_of_a_screw_comes_after_its_letters(made):
    """The datasheet of Mean Well counts the screws from the other end, so a number alone would lead to the wrong one."""
    for set_ in connections.SETS:
        for row in (row for one in made[set_] for row in one["rows"] if "screws" in row["terminal"]):
            assert re.match(r"[+-]V, any of screws \d", row["terminal"]), row["id"]


def test_each_driver_has_its_own_fuse_and_its_own_screws(data):
    """Owner, 2026-12-17: no grey blocks. Each driver has its own +V screw, its own fuse and its own -V screw; the table never has the robot's studs."""
    table = {one["id"]: one for one in data["table"]}
    for unit in "01":
        assert (table[f"T4-{unit}"]["to"]["part"], table[f"T4-{unit}"]["to"]["unit"]) == ("driver_fuse", unit)
        assert (table[f"T5-{unit}"]["from"]["part"], table[f"T5-{unit}"]["from"]["unit"], table[f"T5-{unit}"]["to"]["at"]) == ("driver_fuse", unit, "DC+")
        assert (table[f"T6-{unit}"]["from"]["at"], table[f"T6-{unit}"]["to"]["at"]) == ("-V", "DC-")
    on_studs = {one["id"] for one in data["table"] if {end["part"] for end in ends(one)} & {"stud_plus", "stud_minus"}}
    assert not on_studs, on_studs
    assert not [one["id"] for one in data["table"] if "instead" in one or any(end["part"].startswith("block_") for end in ends(one))]
    assert table["T27"]["to"]["part"] == "supply" and table["T27"]["to"]["at"] == "-V"
