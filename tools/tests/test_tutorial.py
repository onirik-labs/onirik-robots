"""The build guide as a tutorial: short steps, pictures made from the part list, and no number that nobody measured."""
import copy
import json
import re
import xml.etree.ElementTree as ET

import pytest
import yaml
from oniri_gen import ROOT, assembly, drawings, fastener_pictures, motor_test, tutorial, tutorial_pictures, wiring
from oniri_gen import robot as robot_yaml
from oniri_gen.robot import SourceError


@pytest.fixture(scope="module")
def robot():
    return robot_yaml.load(ROOT)


@pytest.fixture(scope="module")
def plan(robot):
    return assembly.load(robot)


@pytest.fixture(scope="module")
def known(robot):
    cables = wiring.load(robot)
    return tutorial.sources(motor_test.load(robot, cables))


@pytest.fixture(scope="module")
def made(robot, plan, known):
    return tutorial.build(robot, plan, drawings.build(robot, plan)["places"], known)


def step(made, id):
    return next(s for s in made[0]["steps"] if s["id"] == id)


def test_a_step_is_short(made):
    """docs/dev/TUTORIALS.md: a title of 4 words, at most 3 lines of 12 words, one warning, and never more than 30 words on the step."""
    for s in made[0]["steps"]:
        assert len(s["do"]) <= 3 and all(len(line.split()) <= 12 for line in s["do"]), s["id"]
        assert len(s["title"].split()) <= 4 and len(s.get("warn", [])) <= 1, s["id"]
        assert tutorial.words(s) <= tutorial.MOST_WORDS == 30, s["id"]
        assert s["done"] and s["details"] and s["need"] and 1 <= len(s["frames"]) <= 3, s["id"]


def test_the_chassis_has_no_electronics(made):
    """Part 1 starts with the list of its parts (step 0) and ends with the check of the frame. The battery goes in after the wiring, so it has a
    page of its own. Step 0 lists the parts of part 1 only, so it has no electronics either."""
    on = {name: [s["id"] for s in made[0]["steps"] if s["page"] == name] for name in ("build", "fit_parts", "fit_battery")}
    assert on["build"][:2] == ["parts", "cut_tubes"] and on["build"][-1] == "frame_check" and len(on["build"]) == 16
    assert on["fit_parts"][0] == "camera_bracket" and on["fit_parts"][-1] == "cables"
    assert on["fit_battery"] == ["battery", "open_top"]
    electric = {"supply", "battery", "driver", "relay", "timer", "fuse", "computer", "camera", "lidar", "adapter", "emergency_stop", "network_switch"}
    assert not electric & {n["thing"] for s in made[0]["steps"] if s["page"] == "build" for n in s["need"]}


def test_every_picture_has_a_title_and_no_colour(made):
    """The page gives the colours of tokens.css; a screen reader reads the title."""
    page, pictures = made
    assert {name for s in page["steps"] for name in s["frames"]} <= pictures.keys()
    for name, svg in pictures.items():
        root = ET.fromstring(svg.split("-->", 1)[1])
        assert root.find("{http://www.w3.org/2000/svg}title").text, name
        assert not re.search(r'(fill|stroke|style)="', svg), name


def test_a_dangerous_step_shows_right_and_wrong_and_two_people_check(made):
    page, pictures = made
    danger = [s for s in page["steps"] if "danger" in s]
    assert {s["id"] for s in danger} == set(tutorial_pictures.PAIRS) >= {"weld_bottom", "supply"}
    for s in danger:
        assert "Two people" in s["who"] and s["warn"], s["id"]
        assert pictures[f"{s['id']}-right"].count("<title>Right: ") == 1 and "<title>Wrong, never do this: " in pictures[f"{s['id']}-wrong"]


def test_the_caster_step_asks_for_a_measure_and_guesses_nothing(robot, plan, made):
    """The swing is not in the listing: the step shows an estimate from the trail and the wheel, and asks for the measure."""
    s = step(made, "caster_measure")
    assert {m["id"] for m in s["measure"]} >= {"caster_height", "caster_wheel", "caster_trail", "caster_swing"}
    shown = {o["name"]: o["value"] for o in s["open"]}
    assert shown["Measure the swing: axis to farthest wheel or pedal point"] == tutorial.TBD
    assert all(v == tutorial.TBD or v.startswith("Not measured.") for v in shown.values())
    facts = tutorial.caster_facts(robot, plan)
    frame = {k: robot.num(f"/frame/{k}_m") * 1000 for k in ("length", "width")}
    assert facts["pivot_from_rear_mm"] == pytest.approx(frame["length"] / 2 + robot.num("/casters/pivot/x_m") * 1000)
    assert facts["pivot_from_side_mm"] == pytest.approx(frame["width"] / 2 - abs(robot.num("/casters/pivot/y_m")) * 1000)
    picture = made[1][s["frames"][0]]
    assert f"{facts['pivot_from_rear']} mm" in picture and f"swing + {facts['margin']} mm" in picture
    assert facts["swing"] == "88" and "swing about 88 mm + pedal (estimate)" in picture  # trail 38 + wheel radius 50


def test_a_place_on_the_floor_plan_comes_from_build_yaml(made):
    """A floor frame lights the places of its step; the earlier ones stay grey."""
    supply = made[1][step(made, "supply")["frames"][0]]
    assert supply.count('<g class="new">') == 1
    drivers = made[1][step(made, "drivers")["frames"][0]]
    assert drivers.count('<g class="new">') == 2 and drivers.count('<g class="old">') > 2


def test_a_floor_frame_shows_its_piece_of_the_plate_with_names(made):
    """Audit A4: the new part is large enough to see at 390 px, and it has its name, or a number with its name under the picture."""
    for s in made[0]["steps"]:
        for name in s["frames"]:
            svg = made[1][name]
            if "floor plate from above" not in svg:
                continue
            said = [t.text for t in ET.fromstring(svg.split("-->", 1)[1]).iter("{http://www.w3.org/2000/svg}text")]
            assert len(said) > 2, name
    rail = made[1][step(made, "rail")["frames"][0]]
    sizes = [float(w) for w in re.findall(r'<g class="new">\n<rect x="[\d.]+" y="[\d.]+" width="([\d.]+)"', rail)]
    assert len(sizes) == 2 and min(sizes) > 20  # 10 px and less on the whole plate
    said = " ".join(t.text for t in ET.fromstring(rail.split("-->", 1)[1]).iter("{http://www.w3.org/2000/svg}text"))
    for place in ("Terminal blocks", "USB-CAN adapter"):
        assert place in said, place


@pytest.mark.parametrize(("change", "message"), [
    (lambda s: s["cut_tubes"].update(do=["Cut every tube of the cut list, both ends straight."] * 3), "words, more than 30"),
    (lambda s: s["cut_tubes"].update(title="Cut all of the tubes"), "does not match"),
    (lambda s: s["supply"].update(who=["Mechanic"]), "a danger needs a warning and two people"),
    (lambda s: s["supply"].pop("danger"), "exactly when it has danger"),
    (lambda s: s["rail"]["frames"][0]["lit"].append("nowhere"), "the floor view has no nowhere"),
    (lambda s: s["wheels"]["frames"][0]["lit"].append("wheel_middle"), "the robot view has no wheel_middle"),
    (lambda s: s["caps"]["need"].append({"thing": "hammer", "name": "Hammer"}), "no picture of hammer"),
    (lambda s: s["caps"]["details"][0].update({"from": ["nobody"]}), "there is no source nobody"),
    (lambda s: s["caps"].update(at="1"), "1 is there twice"),
])  # fmt: skip
def test_a_mistake_in_a_step_is_named(robot, plan, known, change, message):
    steps = copy.deepcopy(plan["steps"])
    change(steps)
    where = {"robot": assembly.parts(robot).keys(), "floor": {p["id"] for p in drawings.build(robot, plan)["places"]}}
    with pytest.raises(SourceError, match=message):
        tutorial.problems(assembly.NAME, steps, known, tutorial_pictures.PAIRS, where)


def test_a_part_that_is_only_cut_is_not_on_the_robot_yet(made):
    """The tubes of step 1 are cut, not welded: the first welding step starts from an empty picture."""
    first = made[1][step(made, "weld_bottom")["frames"][0]]
    assert 'class="old' not in first and 'class="new' in first
    later = made[1][step(made, "weld_top")["frames"][0]]
    assert 'class="old' in later


@pytest.fixture(scope="module")
def wired(robot, plan, known):
    return tutorial.wiring(robot, wiring.load(robot), drawings.build(robot, plan)["places"], known)


def test_a_wiring_step_is_short_and_has_one_cable_with_both_ends(robot, wired):
    page, pictures = wired
    cables = {c["id"] for c in wiring.load(robot)["cables"]}
    steps = [s for s in page["steps"] if "cable" in s]
    assert sorted(s["cable"]["id"] for s in steps) == sorted(cables)  # every cable once, one cable for each step
    for s in page["steps"]:
        assert tutorial.words(s) <= tutorial.MOST_WORDS and len(s["title"].split()) <= 4, s["id"]
        assert set(s["frames"]) <= pictures.keys(), s["id"]
    assert not re.search(r"\{[a-z_]+\}", json.dumps(page))  # every name is filled from robot.yaml, the limits or the cable
    for s in steps:
        assert [e["side"] for e in s["ends"]] == ["From", "To"], s["id"]
        assert all(e["terminal"] and e["fit"] and e["picture"] in pictures for e in s["ends"]), s["id"]
        assert s["cable"]["wire"] and s["cable"]["length"], s["id"]
        assert s["details"][0]["text"] == next(c["do"] for c in wiring.load(robot)["cables"] if c["id"] == s["cable"]["id"])


def test_no_relay_each_driver_on_its_fuse_and_one_battery(wired):
    """As built (owner, 2026-12-21): no relay, each driver's DC+ behind its own fuse; and, from 11 December, one Anker battery feeds all."""
    steps = {s["id"]: s for s in wired[0]["steps"]}
    for id in ("p3", "p2"):
        assert "danger" in steps[id] and steps[id]["ends"][1]["terminal"] in ("DC+", "DC-"), id
    assert "es1" not in steps and "es2" not in steps
    text = " ".join(d["text"] for s in steps.values() for d in s["details"]).lower()
    assert "no relay" in text and "ac button" in text and "one battery" in text and "second battery" not in text and "precharge" not in text


def test_a_driver_is_drawn_with_its_terminals_in_the_order_of_the_datasheet(robot, wired):
    """R-, R+, A, DC-, B, DC+, C from left to right: the picture where a driver is connected has seven terminals in a row."""
    order = wiring.load(robot)["driver_terminals"]
    assert order == ["R-", "R+", "A", "DC-", "B", "DC+", "C"]
    svg = wired[1]["p3-wrong"]
    xs = [float(x) for x in re.findall(r'<rect class="dim" x="([\d.]+)"', svg)]
    assert len(xs) >= len(order) and xs == sorted(xs)


def test_a_wiring_step_with_a_cable_that_does_not_exist_is_named(robot, plan, known):
    data = copy.deepcopy(wiring.load(robot))
    data["tutorial"][1]["cable"] = "XX"
    with pytest.raises(SourceError, match="there is no cable XX"):
        tutorial.wiring(robot, data, drawings.build(robot, plan)["places"], known)


def test_a_wiring_step_number_starts_with_w(robot, plan, known, wired):
    """W0 to W17: the build has steps 1 to 29, so a bare "step 15" would name two steps (owner, 2026-12-17)."""
    assert [s["at"] for s in wired[0]["steps"]][:2] == ["W0", "W1"] and all(s["at"].startswith("W") for s in wired[0]["steps"])
    data = copy.deepcopy(wiring.load(robot))
    data["tutorial"][1]["at"] = "1"
    with pytest.raises(SourceError, match="the number 1 has no W in front"):
        tutorial.wiring(robot, data, drawings.build(robot, plan)["places"], known)


@pytest.fixture
def pages(robot, made, wired):
    cables = wiring.load(robot)
    return copy.deepcopy({(motor_test.NAME, "steps"): motor_test.build(motor_test.load(robot, cables), cables), (assembly.NAME, "steps"): made[0],
                          (wiring.NAME, "tutorial"): wired[0]})


def test_every_step_face_has_its_spanish_with_the_same_numbers(pages):
    """The tutorials section of es.yaml: keyed by the text of the source, with the numbers of the English text, as Spanish writes them."""
    tutorial.in_spanish(pages)
    for page in pages.values():
        for s in page["steps"]:
            es = s["es"]
            assert len(es["do"]) == len(s["do"]) and es["title"] and es["done"], s["id"]
            assert ("danger" in es) == ("danger" in s) and len(es.get("warn", [])) == len(s.get("warn", [])), s["id"]
            digits = lambda text: re.findall(r"\d+", text)
            assert digits(" ".join(es["do"] + [es["done"]])) == digits(" ".join(s["do"] + [s["done"]])), s["id"]
    first = next(s for s in pages[(motor_test.NAME, "steps")]["steps"] if s["id"] == "slow_turn")
    assert re.search(r"\d,\d", first["es"]["done"]) and re.search(r"\d\.\d", first["done"])  # 26,5 in Spanish, 26.5 in English


@pytest.mark.parametrize(("change", "message"), [
    (lambda table: table.pop("Cut the tubes"), "no translation of 'Cut the tubes'"),
    (lambda table: table.update({"Nobody says this": "Nadie dice esto"}), "nothing says 'Nobody says this' any more"),
])
def test_a_missing_or_unused_spanish_text_is_named(pages, tmp_path, change, message):
    data = yaml.safe_load((ROOT / "hardware/assembly/es.yaml").read_text())
    change(data["tutorials"])
    (tmp_path / "hardware/assembly").mkdir(parents=True)
    (tmp_path / "hardware/assembly/es.yaml").write_text(yaml.safe_dump(data, allow_unicode=True))
    for name in ("build.yaml", "motor-test.yaml", "wiring.yaml"):
        (tmp_path / "hardware/assembly" / name).write_text((ROOT / "hardware/assembly" / name).read_text())
    with pytest.raises(SourceError, match=re.escape(message)):
        tutorial.in_spanish(pages, tmp_path)


def test_a_screw_that_goes_too_far_stops_the_build(made):
    """Step 19 bolts the 24 V supply from below, and inside its case is mains: an M4 x 5 with one washer goes 3.2 mm in, past its 3 mm. Two
    washers take it to 2.4 mm. The guide gives the depth that assembly.py works out, so a change of plate or screw cannot make it wrong."""
    values = {"supply_screw": 5, "supply_washers": 2, "washer": 0.8, "supply_screw_max": 3}
    assert assembly._supply_screws(values, {"floor_thick": 1.0}) == pytest.approx({"supply_screw_in": 2.4})
    with pytest.raises(SourceError, match="3.2 mm into the supply"):
        assembly._supply_screws(values | {"supply_washers": 1}, {"floor_thick": 1.0})
    assert "goes 2.4 mm in" in json.dumps(step(made, "supply")["details"])


def test_a_bolt_picture_has_as_many_washers_as_the_words(made):
    """The text of step 19 asks for two washers, because with one the screw goes too far into the 24 V supply. Its picture drew one."""
    two, one = fastener_pictures.parse("M4 x 5 with 2 washers, from below"), fastener_pictures.parse("M4 x 16, washer, nyloc nut")
    assert (two.washers, one.washers, fastener_pictures.parse("M6 x 16 socket head").washers) == (2, 1, 0)
    assert (two.name, one.name) == ("gauge-m4x5-hex-2washers", "gauge-m4x16-hex-washer-nyloc")
    washer = 'width="0.8" height="9"'  # an M4 washer on its side: 0.8 mm thick, 9 mm across
    assert (fastener_pictures.gauge(two).count(washer), fastener_pictures.gauge(one).count(washer)) == (2, 1)
    assert "Beside it: 2 washers." in fastener_pictures.gauge(two)
    bolt = next(thing for thing in step(made, "supply")["need"] if thing["thing"] == "bolt")
    assert "2 washers" in bolt["name"] and bolt["gauge"] == two.name


def test_the_nuts_of_the_lidar_plate_go_in_before_the_lidar(made):
    """The two nut pockets of the printed plate are under the lidar: once the lidar is screwed on, no nut goes in."""
    lines = step(made, "lidar")["do"]
    assert "nut in each pocket" in lines[0] and "lidar" in lines[1].lower()


def test_the_computer_leaves_the_room_that_the_battery_needs_to_come_out(robot):
    box = assembly.boxes(robot, assembly.parts(robot))
    room = assembly.sizes(robot, box)["battery_room"]
    assert 0 < room <= box["computer"][0][0] - box["battery"][1][0]
