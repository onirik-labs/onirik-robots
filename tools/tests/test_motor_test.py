"""The first test of the motor drivers: a person follows it with 230 V on the table, so its numbers, its order and its pictures have to be right."""
import json
import math
import re
import shutil
import xml.etree.ElementTree as ET

import pytest
from oniri_gen import ROOT, motor_pictures, motor_test, wiring
from oniri_gen import robot as robot_yaml
from oniri_gen.robot import SourceError

ORDER = ["R-", "R+", "A", "DC-", "B", "DC+", "C"]  # from left to right on the drawing of the datasheet, with the capacitors above


@pytest.fixture(scope="module")
def robot():
    return robot_yaml.load(ROOT)


@pytest.fixture(scope="module")
def cables(robot):
    return wiring.load(robot)


@pytest.fixture(scope="module")
def data(robot, cables):
    return motor_test.load(robot, cables)


@pytest.fixture(scope="module")
def page(data, cables):
    return motor_test.build(data, cables)


@pytest.fixture(scope="module")
def drawings(robot, data, cables):
    return motor_test.drawings(robot, data, cables)


def step(data, id):
    return next(s for s in data["steps"] if s["id"] == id)


def texts(value):
    if isinstance(value, dict):
        return [text for child in value.values() for text in texts(child)]
    return [text for child in value for text in texts(child)] if isinstance(value, list) else [str(value)]


@pytest.mark.parametrize(("old", "new", "message"), [
    ("revision: K6", "revision: K4", "it is for revision K4"),
    ("  off_v: 1 ", "  trip_v: 30\n  off_v: 1 ", "limits/trip_v is in wiring.yaml too"),
    ("GUI: +, choose the ODrive, Connect.", "Now connect the laptop, the isolator and the driver, then switch AC on.", "does not match"),
    ('      - "The GUI or odrivetool: the same one until step 8."', '      - "Set."\n      - "Save."\n      - "Read back."', "too long"),
    ("title: Stop and switch off", "title: Stop and then switch off", "does not match"),
    ('    done: "AC off, meter under {off_v} V, then both plugs out."', '    done: "The wheel stands still, the meter shows under {off_v} V, and both plugs are out of their sockets."', "words, more than 30"),
    ("who: [Two people]\n    power: true\n    danger: { right: \"Own fuse each", "who: [Electrician]\n    power: true\n    danger: { right: \"Own fuse each", "a danger needs a warning and two people"),
    ('    danger: { right: "Hands off, said aloud", wrong: "A hand on the wheel" }\n', "", "every step with danger"),
    ("thing: screwdriver, count: 1, name: Screwdriver }\n    do:\n      - \"Resistor", "thing: hammer, count: 1, name: Hammer }\n    do:\n      - \"Resistor", "no picture of hammer"),
    ('      - { thing: screwdriver, count: 1, name: "Screwdriver: red and black wire tried in the terminal" }\n', "", "steps/before: step 3b needs screwdriver"),
    ("also: [bolt, clamp, tape]", "also: [bolt, clamp]", "steps/before: step 2 needs tape"),
    ("also: [soldering_iron, heat_shrink]", "also: [soldering_iron]", "steps/before: step 3b needs heat_shrink"),
    ("from: [staff_can]", "from: [nobody]", "there is no nobody"),
    ("from: [changelog]", "from: [ours]", "sources/changelog: no step uses it"),
    ("id: gui_v,", "id: wires_v,", "measure wires_v is there twice"),
    ("code: turn", "code: stop", "turn is not both in a step"),
    ("setting: axis0.controller.config.vel_limit", "setting: axis0.config.watchdog_timeout", "watchdog_timeout has no value for the first test"),
    ("{supply_v} V? AC off. The", "{supply} V? AC off. The", "supply"),
    ("fuse: 30 A ", "fuse: 40 A ", "not the fuse of cable P1"),
    ('    done: "Two people read it on the board: black DC-, red DC+."\n', "", "'done' is a required property"),
    ("pages: { motor_test: before, ", "pages: { motor_test: wire_ends, ", "the first page begins at before"),
    ("table_tests: both_power }", "table_tests: both }", "each page needs its first step"),
    ('title: "Supply, fuse, wires"', 'title: "Supply, fuse, studs"', "names a stud or a block"),
])  # fmt: skip
def test_a_mistake_in_the_file_is_named(robot, cables, tmp_path, old, new, message):
    (tmp_path / "hardware/assembly").mkdir(parents=True)
    shutil.copy(ROOT / motor_test.SCHEMA, tmp_path / motor_test.SCHEMA)
    text = (ROOT / motor_test.NAME).read_text()
    assert text.count(old) == 1
    (tmp_path / motor_test.NAME).write_text(text.replace(old, new))
    with pytest.raises(SourceError, match=message):
        motor_test.load(robot, cables, tmp_path)


def test_a_step_is_short(data):
    """docs/dev/TUTORIALS.md: a title of 4 words, at most 2 lines of 12 words, one warning, and never more than 30 words on the step."""
    for s in data["steps"]:
        assert len(s["do"]) <= 2 and all(len(line.split()) <= 12 for line in s["do"]), s["id"]
        assert len(s["title"].split()) <= 4 and len(s.get("warn", [])) <= 1, s["id"]
        assert motor_test.words(s) <= motor_test.MOST_WORDS == 30, s["id"]
        assert s["done"] and s["details"] and s["need"], s["id"]


def test_the_list_of_things_has_no_box_and_its_checks_are_in_their_steps(data):
    """The first step is only the list. The ferrule is tried in the terminal, and the resistor measured, in the step that uses them."""
    before = step(data, "before")
    assert before["do"] == [] and "measure" not in before and before["warn"] == ["The AC button of the Anker is the stop: it cuts power."]
    assert any("screw terminals, not bare pads" in n["name"] for n in before["need"])
    assert {n["thing"]: n["count"] for n in before["need"] if n["thing"] in ("driver", "resistor")} == {"driver": 2, "resistor": 2}
    assert "ferrule fits the S1" in step(data, "wire_ends")["done"]
    assert "Resistor about 2 ohm, no connection to its body." in step(data, "connect_motor")["done"] and "resistor_ohm" in {m["id"] for m in step(data, "connect_motor")["measure"]}


def test_a_step_that_can_break_something_shows_right_and_wrong(data):
    """Power, the current limits and the first spin: never folded away, and two people check."""
    danger = {s["id"] for s in data["steps"] if "danger" in s}
    assert danger >= {"supply_alone", "check_wires", "terminals", "laptop_on", "limits", "calibration", "slow_turn"}
    assert danger == motor_pictures.PAIRS.keys()
    for id in danger:
        assert step(data, id)["warn"] and "Two people" in step(data, id)["who"], id


def test_every_source_is_one_that_we_can_link(data):
    assert all(source["url"].startswith("https://") for source in data["sources"].values())
    assert all("forum" in source["name"] for id, source in data["sources"].items() if id.startswith(("staff_", "user_")))
    assert all("discourse.odriverobotics.com" in source["url"] for id, source in data["sources"].items() if id.startswith(("staff_", "user_")))


def test_nothing_says_that_somebody_has_tested_it(data):
    assert not [t for t in texts(data["steps"]) if re.search(r"\b(we|we have) (tested|tried|measured)\b|works for us|proven", t, re.I)]


def test_the_commands_have_the_values_of_the_first_test(page, cables):
    lines = page["code"]["settings"].splitlines()
    set_ = dict(line.split(" = ") for line in lines if " = " in line)
    for setting in cables["settings"]:
        name = f"odrv0.{setting['name']}"
        if setting["first"] is None:
            assert name not in set_
        elif "code" not in setting:
            assert set_[name].split(".", 1)[-1 if "enum" in setting else 0:] == setting["first"].split(".", 0 if "enum" in setting else 1), name
    assert float(set_["odrv0.axis0.config.motor.current_soft_max"]) <= 5  # what the BotWheel can take all the time
    assert float(set_["odrv0.config.dc_max_negative_current"]) == -0.01
    assert float(set_["odrv0.config.dc_bus_overvoltage_trip_level"]) < cables["limits"]["supply_trip_v"]
    assert set_["odrv0.axis0.config.can.node_id"] == "0"
    assert page["code"]["second"] == "odrv0.axis0.config.can.node_id = 1"
    assert page["code"]["readback"].count("print(") == len([s for s in cables["settings"] if s["first"] is not None])


def test_the_brake_resistor_is_switched_on_last_and_after_it_is_connected(page, data):
    lines = [line for line in page["code"]["settings"].splitlines() if not line.startswith("#")]
    assert lines[-2:] == ["odrv0.config.brake_resistor0.enable = True", "odrv0.save_configuration()"]
    ids = [s["id"] for s in data["steps"]]
    assert ids.index("connect_motor") < ids.index("terminals") < ids.index("laptop_on") < ids.index("firmware") < ids.index("limits") < ids.index("calibration")


def test_the_order_keeps_people_safe(data):
    ids = [s["id"] for s in data["steps"]]
    assert ids.index("supply_alone") < ids.index("check_wires") < ids.index("terminals")  # the wires are measured before they go into the driver
    assert ids[-4:] == ["both_power", "can_cable", "heartbeats", "stop_here"]  # no relay and no timer: each driver on its own fuse (owner, 2026-12-21)
    assert ids.index("wire_ends") < ids.index("mains_side") < ids.index("power_path") < ids.index("supply_alone")
    assert ids.index("isolator_test") < ids.index("laptop_on")
    assert "is the stop" in step(data, "before")["warn"][0] and "AC button" in step(data, "before")["warn"][0]
    assert any("without the isolator" in text for text in step(data, "laptop_on")["warn"])
    assert "off the floor until part 4" in " ".join(step(data, "stop_here")["warn"])
    powered = {s["id"] for s in data["steps"] if s.get("power")}  # these show how to cut the power
    assert powered >= {"supply_alone", "check_wires", "laptop_on", "firmware", "limits", "calibration", "slow_turn", "switch_off", "heartbeats"}


def test_the_table_test_ends_before_both_drivers_have_power(page):
    """Part 2 is one wheel at a time. What runs both drivers together is on the next page, still on the table."""
    on = {name: [s["id"] for s in page["steps"] if s["page"] == name] for name in ("motor_test", "table_tests")}
    assert on["motor_test"][0] == "before" and on["motor_test"][-1] == "second_driver"
    assert on["table_tests"] == ["both_power", "can_cable", "heartbeats", "stop_here"]


def test_a_block_that_moves_the_wheel_ends_at_speed_0(page):
    speeds = [float(v) for v in re.findall(r"input_vel = ([\d.]+)", page["code"]["turn"])]
    assert speeds == [0, 0.2, 0.5, 0]
    stop = page["code"]["stop"]
    assert stop.index("input_vel = 0") < stop.index("AxisState.IDLE")  # in IDLE the wheel does not brake


def test_the_numbers_follow_from_the_sources(robot, cables, data, page):
    turn = " ".join(texts(step(data, "slow_turn")))
    assert "Speed 0.2: one turn takes 5 s" in turn and "Speed 0.5: one turn takes 2 s" in turn
    assert f"{0.5 * math.pi * robot.num('/drive/wheel/diameter_m'):.2f} m/s" in turn
    assert [motor_test.heartbeat(driver) for driver in (0, 1)] == ["001", "021"]
    assert "candump can0,001:7FF,021:7FF" in page["code"]["can"]
    assert len({c["mm2"] for c in cables["cables"] if c["id"] in ("P1", "P2")}) == 1  # step 0 gives red and black the size of P1
    assert [n["name"] for n in step(data, "before")["need"] if n["thing"] in ("red_wire", "black_wire")] == [f"{colour} silicone wire, 3.3 mm², or 12 AWG" for colour in ("Red", "Black")]


def test_the_supply_on_hand_is_checked_before_its_plug_goes_in(data):
    """An LRS-350-24 has a manual switch for the mains voltage and bare terminal screws. The design stays the RSP-320-24."""
    first = step(data, "supply_alone")
    assert "230V" in next(n["name"] for n in first["need"] if n["thing"] == "supply")  # in the parts box, because paper does not print the fold-out
    for id in ("before", "supply_alone"):
        assert "must show 230V" in " ".join(texts(step(data, id))) or "shows 230V" in " ".join(texts(step(data, id))), id
    assert "not decided yet: the LRS only for this test" in " ".join(texts(step(data, "before")))
    watts = 2 * 4 * 24 / 0.88
    assert f"{watts:.0f} W from the mains, and that is {watts / 0.45 / 230:.1f} A at 230 V. The 300 W of the Anker are {300 / 230:.1f} A" in " ".join(texts(first))
    assert "Calculated, not measured" in " ".join(texts(first))


def test_every_picture_is_small_and_takes_its_colours_from_the_page(drawings):
    assert len(drawings) == len(motor_pictures.STEPS) + len(motor_pictures.THINGS) + len(motor_pictures.HELP) + len(motor_pictures.EXTRA) + 2 * len(motor_pictures.PAIRS)
    for name, svg in drawings.items():
        ET.fromstring(svg)
        assert len(svg) < 20_000, name
        assert not re.search(r"style=|#[0-9a-f]{3,6}\b|rgb|<image|href", svg, re.I), name


def words(svg):
    """The texts of a picture with their places: (text, x, y)."""
    return [(t.text, float(t.get("x")), float(t.get("y"))) for t in ET.fromstring(svg).iter("{http://www.w3.org/2000/svg}text")]


def test_the_close_up_has_the_seven_terminals_in_their_order(drawings, cables):
    assert cables["driver_terminals"] == ORDER
    shown = [(x, text.replace("−", "-")) for text, x, _ in words(drawings["terminals"]) if text.replace("−", "-") in ORDER]
    assert [text for _, text in sorted(shown)] == ORDER


@pytest.mark.parametrize(("id", "drivers"), [("terminals", 1), ("both_power", 2)])
def test_red_goes_to_dc_plus_and_black_to_dc_minus(drawings, id, drivers):
    """The wires that leave a driver are the highest ones. Each starts beside the name of its terminal."""
    names = [(x, text.replace("−", "-")) for text, x, _ in words(drawings[id]) if text.replace("−", "-") in ("DC-", "DC+")]
    wires = [(float(y), float(x), look) for look, x, y in re.findall(r'<path class="wire (plus|minus)" d="M([\d.]+) ([\d.]+)L', drawings[id])]
    at_drivers = [(x, {"plus": "DC+", "minus": "DC-"}[look]) for y, x, look in wires if y == min(wires)[0]]
    assert len(at_drivers) == len(names) == 2 * drivers
    for x, terminal in at_drivers:
        assert min(names, key=lambda name: abs(name[0] - x)) == (pytest.approx(x, abs=8), terminal)


def test_the_right_picture_has_red_at_dc_plus_and_the_wrong_one_has_them_swapped(drawings):
    for side, plus in (("right", "DC+"), ("wrong", "DC-")):
        svg = drawings[f"terminals-{side}"]
        names = {text.replace("−", "-"): x for text, x, _ in words(svg) if text.replace("−", "-") in ("DC-", "DC+")}
        red = [float(x) for x in re.findall(r'<path class="wire plus" d="M([\d.]+) ', svg)]
        assert red == [pytest.approx(names[plus])], side
        assert ("Right:" if side == "right" else "Wrong") in svg


def test_the_meter_point_with_the_driver_is_not_known_and_the_rule_is_said_once(data, page):
    """Steps 1 and 3a clip on the free ends. After them nobody knows where a clip holds, so step 4 keeps the rule, once."""
    said = [text for s in data["steps"] for text in [*s["do"], s["done"], *s.get("warn", []), s.get("careful", ""), *s.get("notes", [])]]
    assert said.count("No meter point? No AC on.") == 1 and "No meter point? No AC on." in step(data, "laptop_on")["do"]
    assert "Not known: where the clips of the meter hold while red and black are in the driver, steps 4 to 10c." in " ".join(texts(step(data, "laptop_on")["details"]))
    assert "driver_meter_point" in {m["id"] for m in step(data, "laptop_on")["measure"]}  # a new id: the old meter point was on the blocks
    assert "Clip the meter to the two free ends" in " ".join(texts(step(data, "supply_alone")["details"]))
    assert all("way" not in s and "blocks" not in s for s in data["steps"]) and all("way" not in s for s in page["steps"])


def test_each_driver_has_its_own_fuse_and_no_step_before_the_studs_names_one(data, page, drawings):
    """Owner, 2026-12-17: no grey blocks, and each driver has its own +V screw, its own fuse and its own -V screw. The table never has the robot's studs."""
    assert next(n for n in step(data, "before")["need"] if n["thing"] == "fuse")["count"] == 2
    both = " ".join(texts(step(data, "both_power")["details"]))
    assert "Never red from +V to a driver without a fuse between them." in both and "share" not in both
    assert next(n for n in step(data, "can_cable")["need"] if n["thing"] == "ground_wire")["name"].endswith("a free -V screw")
    for s in page["steps"]:
        shown = [s["title"], *s["do"], s["done"], *s.get("warn", []), *s.get("notes", []), *(n["name"] for n in s["need"]), *s.get("danger", {}).values(), *texts(s.get("details", []))]
        assert not re.search(r"\b(studs?|blocks?)\b", " ".join(shown), re.I), s["at"]
    assert [text for text, _, _ in words(drawings["both_power"])].count("30 A") == 2 and "share" not in drawings["both_power"]


def test_the_button_in_colour_is_the_small_one_above_the_right_socket():
    """The large round one beside the display of the Anker is not the AC button."""
    p = motor_pictures.Picture("t", 100, 100)
    motor_pictures.battery(p, 0, 0, 100, 100, button=True)
    circles = [tuple(map(float, re.findall(r'c?[xyr]="([\d.]+)"', c))) for c in re.findall(r"<circle[^>]+>", "".join(p.out))]
    large, _, socket, button = circles
    assert button[2] < large[2] and large[1] < button[1] < socket[1] and button[0] > socket[0]


def test_the_fuse_holder_is_drawn_in_the_order_of_its_layers(drawings, data):
    """Read from a photo of the open holder. The ring lies on the metal of the fuse: a washer between them would carry the current."""
    shown = {text: y for text, _, y in words(drawings["fuse_holder"])}
    layers = ["5 Screw: tighten it last", "4 Its washers", "3 Ring, flat on the fuse metal", "2 Fuse: its metal tab", "1 Black holder"]
    assert [shown[text] for text in layers] == sorted(shown[text] for text in layers)
    assert {"no washer between 2 and 3", "from +V", "to DC+ of the driver", "lid closed"} <= shown.keys()
    said = " ".join(texts(step(data, "power_path")))
    assert "probably M5" in said and "Not known: the size of the two screws." in said and "Nobody knows the torque" in said


def test_the_mains_picture_names_each_core_and_leads_it_to_its_screw(drawings):
    """Brown to L, blue to N, green to earth. The numbers are those under the screws, and the words are there for a person who does not see the colours."""
    svg = drawings["mains_side"]
    shown = words(svg)
    numbers = {text: x for text, x, _ in shown if text in ("7", "8", "9")}
    for look, text, screw in (("core-earth", "Green: earth, 7", "7"), ("core-blue", "Blue: N, 8", "8"), ("core-brown", "Brown: L, 9", "9")):
        x, down = re.search(rf'<path class="wire {look}" d="M([\d.]+) [\d.]+L[\d.]+ ([\d.]+)L', svg).groups()
        assert float(x) == pytest.approx(numbers[screw]), text
        assert any(t == text and 0 < float(down) - y < 12 for t, _, y in shown), text  # the name is on its own wire
    assert {"or green and yellow", "Plug: out", "230 V: electrician only", "Cover on before the plug goes in"} <= {t for t, _, _ in shown}


def test_the_mains_step_shows_the_red_rings_and_their_slot(drawings, data):
    shown = {t for t, _, _ in words(drawings["mains_rings"])}
    assert {"Red ring 0.5-1.5 mm²: crimper, red dot", "One on each core: 3 rings", "green", "blue", "brown", "Cord says 2.5 mm²? Blue ring, blue dot."} <= shown
    assert "over 1.5 mm²" in step(data, "mains_side")["careful"]


def test_the_mains_step_says_what_can_be_mixed_up(data):
    mains = step(data, "mains_side")
    notes, why = " ".join(mains["notes"]), " ".join(texts(mains["details"]))
    assert "green to the metal strip" in notes and "no beep between the three" in notes and "No yellow stripe" in notes
    assert "Only the mains cord goes here." in notes and "In the US" in why and "black means minus" in why
    assert "Not known, check: the size of the cores" in why
    assert mains["do"][0].startswith("Cut the tinned part off") and "Not the yellow rings" in why and "clamping plate" in why and "The electrician decides" in why


def test_every_step_with_a_meter_can_say_how_to_use_it(data, page):
    said = " ".join(page["meter"])
    assert "black in COM" in said and "never used here" in said and "Never on the 230 V side" in said and "everything unplugged" in said and "Not known: what the screen shows first" in said
    for s in data["steps"]:
        if re.search(r"\bmeter\b", " ".join([*s["do"], s["done"], *s.get("notes", [])]), re.I):
            assert "meter" in {n["thing"] for n in s["need"]}, s["id"]


def test_the_letters_on_the_supply_count_and_not_the_numbers(data, drawings):
    """Our pictures count its screws from the left, and the datasheet of Mean Well from the other end: 1 is +V here and L there."""
    for s in [s for s in data["steps"] if s["id"] in ("mains_side", "power_path")]:
        assert "Go by the letters printed on the supply, not by the number. Mean Well counts from the other end." in s["notes"]
    for name in ("mains_side", "power_path"):
        for text, _, _ in words(drawings[name]):
            assert not re.search(r"\d", text) or re.fullmatch(r"[1-9]", text) or re.search(r"(earth|N|L|V), \d|30 A|230 V|12 mm", text), text


def test_the_electrician_does_the_ends_at_the_supply_and_the_step_shows_it(data):
    """230 V is on the same row of screws. In the fold-out alone nobody reads it."""
    for s in [s for s in data["steps"] if s["id"] == "power_path"]:
        assert "Supply ends, beside 230 V: only the electrician." in s["warn"]


def test_the_wire_ends_say_the_tool_and_how_a_ring_goes_on(drawings, data):
    """The photos are not in git, so the picture and the words have all of it too."""
    shown = {text for text, _, _ in words(drawings["wire_ends"])}
    assert {"Yellow ring 4-6 mm²: ratchet crimper, yellow dot", "the tube + 1 mm", "all strands in", "yellow sleeve on", "until it opens", "Ferrule 4 mm²: the ferrule pliers"} <= shown
    ends = step(data, "wire_ends")
    why = " ".join(texts(ends["details"]))
    assert ends["do"] == ["Cut the three wires: picture 1."] and ends["careful"] == "The electrician confirms the wire before anybody cuts it."
    assert any("Not pliers." in note for note in ends["notes"]) and any("not the ring crimper" in note for note in ends["notes"])
    for text in ("or with 4-6 mm²", "about 1 mm more", "The yellow sleeve stays on", "insulation stops at the metal tube", "ratchet opens by itself", "Cut it off and make a new one"):
        assert text in why, text


def test_the_cut_can_cable_goes_by_the_print_of_the_adapter(drawings, data):
    """Audit B11: the cut cable, pin 1 taped, and the screws of the adapter from the left as printed on it. A generated drawing, not a sheet."""
    names = [text for text, _, _ in sorted(words(drawings["can_ends"]), key=lambda w: w[1]) if text in ("CANL", "CANH", "GND", "empty")]
    assert names == ["CANL", "CANH", "GND", "empty"]
    said = " ".join(text for text, _, _ in words(drawings["can_ends"]))
    assert "12 V: cut short, taped" in said and "Go by the print on yours" in said and "to a free −V screw" in said
    assert motor_test._drawn(step(data, "can_cable"))["frames"] == ["can_cable", "can_ends"]


def test_the_wires_of_the_resistor_come_first_and_keep_every_warning_of_the_sheet(drawings, data):
    """Audit B10: the hand-made sheet of the resistor is a drawing now; what it warned about is in the drawing or in the step."""
    said = " ".join(text for text, _, _ in words(drawings["resistor_wires"]))
    for text in ("not the ears", "Glasses on, fresh air", "Hot for minutes after", "wire to body: OL", "A number? Stop:", "do not use it", "about 2 ohm"):
        assert text in said, text
    resistor = step(data, "connect_motor")
    assert motor_test._drawn(resistor)["frames"] == ["resistor_wires", "connect_motor"] and "nobody touches it: it gets hot" in resistor["careful"]


def test_a_sheet_that_a_drawing_replaced_is_not_in_the_photos():
    photos = json.loads((ROOT / "docs/src/build-photos.json").read_text())
    files = {one["file"] for set_ in ("steps", "motor-test", "wiring") for some in photos[set_].values() for one in some}
    assert not files & {"m3b_resistor_solder.jpg", "m10b_cable.jpg", "m10b_tips.jpg"}


def test_a_photo_of_somebody_else_has_its_credit():
    photos = json.loads((ROOT / "docs/src/build-photos.json").read_text())
    for id, one in ((id, one) for set_ in ("steps", "motor-test", "wiring") for id, some in photos[set_].items() for one in some):
        assert "credit" not in one or photos["credits"][one["credit"]].keys() == {"by", "source", "licence", "terms", "changed"}, one["file"]
        assert ("credit" in one) == one["file"].startswith(("m0a_ring_", "m0a_ferrule_")), f"{id}: {one['file']}"  # the only photos that are not ours


def test_the_rings_to_buy_have_the_sizes_of_the_wires(data):
    yellow, red = step(data, "wire_ends")["buy"]
    assert "4-6 mm²" in yellow["name"] and "M4 and M5" in yellow["use"]
    assert "0.5-1.5 mm²" in red["name"] and "if the core size printed on it fits" in red["use"] and "Only the electrician" in red["use"]
