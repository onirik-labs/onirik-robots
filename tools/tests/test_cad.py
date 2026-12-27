"""The builders, the generator and the check. One full set of files is made once and copied for the tests that change it."""
import json
import shutil
import struct

import check_cad
import example_modules
import gen_cad
import numpy as np
import pytest
from build123d import Axis, Box, Cylinder, Location
from oniri_gen import cad, config, derived, glb
from oniri_gen import robot as robot_yaml

from hardware.cad import registry

lid = example_modules.builder("lid")


@pytest.fixture
def robot(modular):
    """With the two modules of the tests, so that there is more than one configuration."""
    return modular


def volume(robot, id):
    part = {p.id: p for p in registry.parts(robot)}[id]
    return part.shape(robot).volume, part.primitive.volume


def holes(shape):
    """Where the axis of each hole is."""
    return [face.bounding_box().center() for face in shape.faces() if face.geom_type.name == "CYLINDER"]


@pytest.fixture(scope="session")
def made(tmp_path_factory):
    out = tmp_path_factory.mktemp("generated")
    gen_cad.generate(example_modules.add(robot_yaml.load()), out)
    return out


@pytest.fixture
def out(made, tmp_path):
    return shutil.copytree(made, tmp_path / "generated")


def test_the_tubes_are_hollow_and_open(robot):
    wall = 40**2 - 37**2  # 1.5 mm wall
    for id, length in (("rail_top_left", 600), ("cross_bottom_rear", 370), ("post_front_right", 260), ("under_cross_front", 370), ("under_cross_rear", 370)):
        assert volume(robot, id)[0] == pytest.approx(wall * length)


def test_the_floor_plate_goes_around_the_corner_posts(robot):
    cut, plain = volume(robot, "floor_plate")
    assert cut == pytest.approx(plain - 4 * 40 * 40 * 1)  # notched around the 40 mm posts
    built = {p.id: p.build(robot) for p in registry.parts(robot) if p.id == "floor_plate" or p.id.startswith("post_")}
    floor = built.pop("floor_plate")
    assert len(built) == 4
    for id, post in built.items():
        assert not (floor & post), id  # nothing is in both
    robot.data["frame"]["floor_plate"]["corner_notch_m"] = 0.037
    with pytest.raises(robot_yaml.SourceError, match="too small for the corner posts"):
        volume(robot, "floor_plate")


def test_the_wheel_bracket_is_a_channel_with_a_slot(robot):
    """Its mass is typed in robot.yaml, because the density would weigh its outer box: the two must agree."""
    cut, plain = volume(robot, "wheel_bracket_left")
    assert plain == 90 * 40 * 100
    assert cut == pytest.approx(90 * 5 * 100 - 15 * 5 * 60 + 2 * 5 * 35 * 100)
    parts = {p.id: p for p in registry.parts(robot)}
    assert parts["wheel_bracket_left"].mass_kg == pytest.approx(cut * 7850e-9, abs=0.001)
    for s, side in registry.SIDES:
        bracket = parts[f"wheel_bracket_{side}"].build(robot)
        web = bracket.bounding_box()
        assert (web.min.Z, web.max.Z, s * web.max.Y if s > 0 else -web.min.Y) == pytest.approx((40, 140, 225))
        slot = Location((160, s * 222.5, 90)) * Box(14, 4, 59)  # inside the slot of the web: no steel
        assert not (bracket & slot)


def test_the_clamp_plates_lie_inside_the_web_above_and_below_the_axle(robot):
    """Owner's photo: across the slot, both on the axle's x, one above it and one below, 12 apart (estimate) for the cable."""
    parts = {p.id: p for p in registry.parts(robot)}
    for s, side in registry.SIDES:
        clamps = [parts[f"wheel_clamp_{side}_{end}"] for end in ("upper", "lower")]
        assert [c.pos[0] for c in clamps] == [160, 160]
        assert [c.pos[2] for c in clamps] == [90 + 21, 90 - 21]
        assert clamps[0].pos[1] == s * 217.5


def test_the_shelves_have_no_holes_yet(robot):
    """Owner: the camera's screw holes wait for its printed bracket (TBD), and the lidar's printed plate is not designed yet."""
    parts = {p.id: p for p in registry.parts(robot)}
    for id in ("camera_shelf", "camera_shelf_upright", "lidar_shelf", "lidar_shelf_upright"):
        assert holes(parts[id].build(robot)) == []
    assert robot.get("/mounts/camera_shelf/holes") == "TBD"


def test_the_end_caps_close_the_open_ends_of_the_long_tubes(robot):
    """Head 3 mm outside the tube end, plug 8 mm inside it, as large as the inside of the tube."""
    parts = {p.id: p for p in registry.parts(robot)}
    caps = sorted(id for id in parts if id.startswith("cap_"))
    assert len(caps) == 8 and {id.rsplit("_", 1)[0][4:] for id in caps} == {"bottom_left", "bottom_right", "top_left", "top_right"}
    cut, plain = volume(robot, "cap_top_left_front")
    assert (cut, plain) == (pytest.approx(3 * 40 * 40 + 8 * 37 * 37), 11 * 40 * 40)
    front, rear = (derived.bounds(parts[f"cap_top_left_{end}"]) for end in ("front", "rear"))
    assert (front[0][0], front[1][0], rear[0][0], rear[1][0]) == (292, 303, -303, -292)


def test_the_printed_bracket_is_five_boxes_in_its_envelope(robot):
    cut, plain = volume(robot, "camera_bracket_printed")
    assert (cut, plain) == (pytest.approx(2 * 53 * 110 * 5 + 6 * 110 * 37 + 47 * 6 * 37 + 2 * 6 * 18 * 40), 53 * 110 * 87)
    robot.data["mounts"]["camera_bracket_printed"]["wall_height_m"] = 0.040
    with pytest.raises(robot_yaml.SourceError, match="90 mm high, and size_m says 87 mm"):
        volume(robot, "camera_bracket_printed")


def test_the_model_lists_what_it_was_built_without(robot):
    assert cad.build(robot).open == {}  # the caster bolts go through rubber pads, which are not drilled in the model


def test_a_fingerprint_sees_a_face_that_moves(robot):
    """The two ears of the printed bracket move in together, so its volume and its bounding box do not change."""
    bracket = {p.id: p for p in registry.parts(robot)}["camera_bracket_printed"]
    before = cad.fingerprint(bracket, bracket.shape(robot))
    assert cad.same(before, cad.fingerprint(bracket, bracket.shape(robot)))
    robot.data["mounts"]["camera_bracket_printed"]["ear_y_m"] -= 0.00001
    assert not cad.same(before, cad.fingerprint(bracket, bracket.shape(robot)))


def test_fresh_files_pass_and_are_not_written_again(robot, out):
    names = {f.relative_to(out).as_posix() for f in out.rglob("*") if f.is_file()}
    assert {"v0.step", "v0-tray.step", "v0-lid.step", "v0-lid-tray.step", "robot.glb", "manifest.json"} <= names
    assert {"parts/camera_shelf.step", "parts/lid_plate.step"} <= names
    assert not {"parts/camera_bracket_printed.step", "parts/lidar_plate.step", "parts/wiring.step"} & names
    assert check_cad.problems(robot, out) == []
    assert gen_cad.generate(robot, out) == []


def test_a_colour_or_a_mass_does_not_rewrite_the_parts(robot, out, monkeypatch):
    robot.data["components"]["battery"]["mass"]["kg"] = 5
    assert "the sources changed" in check_cad.problems(robot, out)[0]
    assert gen_cad.generate(robot, out) == []
    assert check_cad.problems(robot, out) == []
    tint = cad.colours() | {"covers": "#123456"}
    monkeypatch.setattr(cad, "colours", lambda: tint)
    changed = gen_cad.generate(robot, out)
    assert {"robot.glb", "v0-tray.step"} <= set(changed)
    assert not [name for name in changed if name.startswith("parts/")]


def test_new_generator_code_alone_does_not_rewrite_a_file(robot, out, monkeypatch):
    """The coloured STEP files come out in another order each time; their content is compared."""
    monkeypatch.setattr(cad, "writers", lambda: "other")
    assert gen_cad.generate(robot, out) == []


def test_the_noise_of_another_processor_is_no_change(out, tmp_path):
    """x86 and ARM write numbers such as 1.05E-16 and 1.22E-16 for the same zero. A part that moved by 0.01 mm is a change."""
    step, model = (out / name for name in ("v0.step", "robot.glb"))
    data = model.read_bytes()
    length = struct.unpack_from("<I", data, 12)[0]

    def written(by_mm):
        text = json.loads(data[20 : 20 + length])
        next(n for n in text["nodes"] if n["name"] == "battery")["translation"][0] += by_mm / 1000
        text = json.dumps(text).encode()
        text += b" " * (-len(text) % 4)
        (tmp_path / "other.glb").write_bytes(data[:12] + struct.pack("<I", len(text)) + data[16:20] + text + data[20 + length :])
        head, points = step.read_text().split("DATA;", 1)
        (tmp_path / "other.step").write_text(head + "DATA;" + gen_cad.NUMBER.sub(lambda m: f"{float(m[0]) + by_mm:.12E}", points))
        return [gen_cad._same_model(tmp_path / f"other{old.suffix}", old) for old in (step, model)]

    assert written(1e-10) == [True, True]
    assert written(0.01) == [False, False]
    corners = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], float)
    one, other = corners[[0, 1, 2, 0, 2, 3]], corners[[0, 1, 3, 1, 2, 3]]  # a flat face, cut along either diagonal
    assert gen_cad._same_corners(one, other) and not gen_cad._same_corners(one, other[:3])


def test_only_the_files_that_show_a_changed_part_are_rewritten(robot, out):
    robot.data["modules"]["lid"]["parts"]["lid_plate"]["size_m"][2] = 0.004
    assert any(p.startswith("lid_plate: its shape") for p in check_cad.problems(robot, out))
    changed = {"v0-lid.step", "v0-lid-tray.step", "parts/lid_plate.step", "robot.glb"}
    assert set(gen_cad.generate(robot, out)) == changed
    assert check_cad.problems(robot, out) == []


def rounded(part, robot):
    plate = registry.primitive(part, robot)
    return plate.fillet(20, plate.edges().filter_by(Axis.Z))


def chamfered(part, robot):
    plate = registry.primitive(part, robot)
    return plate.chamfer(20, None, plate.edges().filter_by(Axis.Z))


def drilled(degrees, radius=4):
    """A plate with a hole that leans to the left or to the right."""
    return lambda part, robot: Box(*part.primitive.size) - Location((100, 0, 0), (degrees, 0, 0)) * Cylinder(radius, 30)


@pytest.mark.parametrize("one, other", [(chamfered, rounded), (drilled(20), drilled(-20))])
def test_a_shape_with_the_same_bounding_boxes_is_written_again(robot, out, monkeypatch, one, other):
    monkeypatch.setattr(lid, "lid_plate", one)
    changed = {"v0-lid.step", "v0-lid-tray.step", "parts/lid_plate.step", "robot.glb"}
    assert set(gen_cad.generate(robot, out)) == changed
    monkeypatch.setattr(lid, "lid_plate", other)
    assert check_cad.problems(robot, out) == ["lid_plate: its shape or place is not the one in manifest.json"]
    assert set(gen_cad.generate(robot, out)) == changed
    assert check_cad.problems(robot, out) == []


def test_a_shape_that_the_fingerprint_does_not_tell_apart_is_written_again(robot, out, monkeypatch):
    """The fingerprint is only a summary; the numbers in the STEP file decide."""
    monkeypatch.setattr(cad, "same_faces", lambda a, b: True)
    monkeypatch.setattr(lid, "lid_plate", rounded)
    assert {"v0-lid.step", "parts/lid_plate.step", "robot.glb"} <= set(gen_cad.generate(robot, out))


def test_a_difference_between_machines_keeps_the_files(robot, out):
    manifest = cad.load_manifest(out)
    manifest["inputs"] = "from another machine"
    manifest["parts"]["battery"]["at"][0] += 0.0005
    cad.save_manifest(out, manifest)
    assert gen_cad.generate(robot, out) == []
    assert cad.load_manifest(out)["parts"] == manifest["parts"]  # still the numbers the files were made with


def test_part_files_do_not_depend_on_what_was_written_before(robot, out, made):
    robot.data["drive"]["wheel"]["diameter_m"] = 0.181
    assert "parts/wheel_left.step" in gen_cad.generate(robot, out)
    gen_cad.generate(example_modules.add(robot_yaml.load()), out)
    for file in (*made.glob("parts/*"), made / cad.GLB):
        assert (out / file.relative_to(made)).read_bytes() == file.read_bytes(), file.name


@pytest.mark.parametrize("name", ["parts/battery.step", "robot.glb", "v0-lid.step"])
def test_a_hand_edit_is_named_and_undone(robot, out, name):
    good = (out / name).read_bytes()
    (out / name).write_bytes(good[:-1] + b"?")
    assert check_cad.problems(robot, out) == [f"{name}: not the file that make gen-cad wrote"]
    assert gen_cad.generate(robot, out) == [name]
    assert check_cad.problems(robot, out) == []


@pytest.mark.parametrize("old, new", [('"open"', '"open" '), ('"open": {}', '"open": {"wheel_left": []}'), ('"writers": "', '"writers": "0'), ('"tree": "', '"tree": "0')])
def test_a_hand_edit_of_the_manifest_is_found_and_undone(robot, out, old, new):
    file = out / cad.MANIFEST
    file.write_text(file.read_text().replace(old, new, 1))
    assert check_cad.problems(robot, out) == ["manifest.json: not the one that make gen-cad wrote"]
    assert gen_cad.generate(robot, out) == []
    assert check_cad.problems(robot, out) == []


@pytest.mark.parametrize("text", ["<<<<<<< ours", "[]", '{"schema": 2}', None])
def test_a_damaged_manifest_is_made_again(robot, out, text):
    good = cad.load_manifest(out)
    del good["files"]["robot.glb"]["sha256"]
    (out / cad.MANIFEST).write_text(text or cad.dump(good))
    assert check_cad.problems(robot, out) == ["manifest.json: missing or damaged: run make gen-cad"]
    gen_cad.generate(robot, out)
    assert check_cad.problems(robot, out) == []


def test_other_line_endings_in_the_manifest_are_found_and_undone(robot, out):
    file = out / cad.MANIFEST
    file.write_bytes(file.read_bytes().replace(b"\n", b"\r\n"))
    assert check_cad.problems(robot, out) == ["manifest.json: not the one that make gen-cad wrote"]
    assert gen_cad.generate(robot, out) == []
    assert check_cad.problems(robot, out) == []


def test_files_that_are_missing_or_left_over_are_named(robot, out):
    (out / "parts/battery.step").unlink()
    (out / "parts/old.step").write_text("")
    assert check_cad.problems(robot, out) == ["parts/battery.step: missing", "parts/old.step: not in manifest.json"]


def test_files_of_a_module_that_is_gone_are_removed(robot, out):
    robot.data["modules"]["tray"]["availability"] = "concept"
    changed = gen_cad.generate(robot, out)
    assert {"v0-tray.step", "v0-lid-tray.step", "parts/tray_panel.step", "robot.glb"} <= set(changed)
    assert not (out / "v0-tray.step").exists()
    assert check_cad.problems(robot, out) == []


def edit_nodes(file, change):
    """Change the nodes of a glb file and leave the rest as it is."""
    data = file.read_bytes()
    length = struct.unpack_from("<I", data, 12)[0]
    gltf = json.loads(data[20 : 20 + length])
    change(gltf["nodes"])
    text = json.dumps(gltf).encode()
    text += b" " * (-len(text) % 4)
    file.write_bytes(struct.pack("<IIIII", 0x46546C67, 2, 20 + len(text) + len(data) - 20 - length, len(text), 0x4E4F534A) + text + data[20 + length :])


def test_a_wrong_file_is_found_even_if_the_manifest_agrees(robot, out):
    """A fault in the generator gives a matching hash, so the check also measures what the files hold."""
    def edit(nodes):
        wheel = next(node for node in nodes if node["name"] == "wheel_left")
        wheel["translation"][2] += 0.001  # more than the facets may lie inside the round tyre (0.45 mm): 0.01 mm hid in them at Ø180
        next(node for node in nodes if node["name"] == "wheel_right")["name"] = "wheel"

    edit_nodes(out / "robot.glb", edit)
    (out / "parts/battery.step").write_bytes((out / "parts/computer.step").read_bytes())
    manifest = cad.load_manifest(out)
    for name in ("robot.glb", "parts/battery.step"):
        manifest["files"][name]["sha256"] = cad.sha256(out / name)
    cad.save_manifest(out, manifest)
    found = check_cad.problems(robot, out)
    assert [line.split(" is ")[0] for line in found] == [
        "battery: its bounding box in parts/battery.step",
        "robot.glb: /robot/drive/wheel_right",
        "robot.glb: /robot/drive/wheel",
        "wheel_left: its bounding box in robot.glb",
    ]


def agree(out):
    """Make the manifest say that the files are what the generator wrote."""
    manifest = cad.load_manifest(out)
    for name, entry in manifest["files"].items():
        entry["sha256"] = cad.sha256(out / name)
    cad.save_manifest(out, manifest)


def test_a_wrong_hole_is_found_in_every_file(robot, out, tmp_path, monkeypatch):
    """The files have a hole of another size, with the same bounding boxes of the part."""
    files = {"v0-lid.step", "v0-lid-tray.step", "parts/lid_plate.step", "robot.glb"}
    monkeypatch.setattr(lid, "lid_plate", drilled(0, radius=12))
    gen_cad.generate(robot, tmp_path / "wrong")
    monkeypatch.setattr(lid, "lid_plate", drilled(0, radius=4))
    gen_cad.generate(robot, out)
    for name in files:
        shutil.copy(tmp_path / "wrong" / name, out / name)
    agree(out)
    found = check_cad.problems(robot, out)
    assert len(found) == len(files) and all(line.startswith("lid_plate: ") for line in found)
    assert all(any(name in line for line in found) for name in files)


def test_a_wrong_colour_is_found_in_every_file(robot, out, tmp_path, monkeypatch):
    right = cad.colours()
    monkeypatch.setattr(cad, "colours", lambda: right | {"covers": "#123456"})
    files = {"v0-lid.step", "v0-tray.step", "v0-lid-tray.step", "robot.glb"}
    gen_cad.generate(robot, tmp_path / "wrong")
    for name in files:
        shutil.copy(tmp_path / "wrong" / name, out / name)
    agree(out)
    monkeypatch.setattr(cad, "colours", lambda: right)
    found = check_cad.problems(robot, out)
    assert {line.split(" in ")[1].split(" is ")[0] for line in found} == files and all(": its colour" in line for line in found)


def test_the_glb_is_in_metres_with_y_up(made, robot):
    parts = {path: mesh.points for path, mesh in glb.read(made / cad.GLB).items()}
    assert parts.keys() == {p.path for p in cad.build(robot).parts.values()}
    low, high = parts["/robot/sensors/camera"].min(0), parts["/robot/sensors/camera"].max(0)
    assert high[0] == pytest.approx(0.37184, abs=1e-6)  # robot x, forward
    assert high[1] == pytest.approx(0.5345, abs=1e-6)  # robot z, up
    assert parts["/robot/drive/wheel_left"][:, 2].max() == pytest.approx(-0.2315, abs=1e-6)  # left is -z
    assert low[2] == pytest.approx(-high[2])


def test_the_glb_nodes_are_what_a_viewer_needs(made):
    data = (made / cad.GLB).read_bytes()
    gltf = json.loads(data[20 : 20 + int.from_bytes(data[12:16], "little")])
    assert int.from_bytes(data[8:12], "little") == len(data)
    names = [node["name"] for node in gltf["nodes"]]
    assert len(names) == len(set(names))  # three.js renames the second of two equal names
    assert gltf["nodes"][gltf["scenes"][0]["nodes"][0]] | {"children": []} == {"name": "robot", "rotation": glb.ROOT_ROTATION, "children": []}
    assert [m["pbrMetallicRoughness"]["baseColorFactor"][3] for m in gltf["materials"] if m.get("alphaMode") == "BLEND"] == [0.25]


def test_step_files_hold_no_date(made):
    assert all(cad.TIMESTAMP in file.read_text()[:400] for file in made.rglob("*.step"))


def test_every_configuration_has_its_parts(robot):
    for cfg in config.valid(robot):
        assert ("lid_plate" in cad.ids(robot, cfg)) == ("lid" in cfg.modules)
        assert "wiring" not in cad.ids(robot, cfg)
