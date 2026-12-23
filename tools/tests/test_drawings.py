import io
import json
import math
import re
import shutil

import example_modules
import ezdxf
import pytest
from oniri_gen import ROOT, assembly, drawings, words
from oniri_gen import robot as robot_yaml


def made(robot):
    return {d.id: d for d in drawings.sheets(robot, assembly.load(robot))}


@pytest.fixture(scope="module")
def real():
    return made(robot_yaml.load())


@pytest.fixture
def build_yaml(sources, tmp_path):
    """Change one line of build.yaml in a copy of the sources, and read it."""
    (tmp_path / "hardware/assembly").mkdir()
    shutil.copy(ROOT / assembly.NAME, tmp_path / assembly.NAME)
    return lambda old, new: assembly.load(robot_yaml.load(), sources("assembly/build.yaml", old, new))


def mm(robot, pointer):
    return robot.num(pointer) * 1000


def plate(drawing):
    """The outline and the holes of a DXF file, as another program reads them."""
    read = ezdxf.read(io.StringIO(drawing.dxf))
    assert not read.audit().errors
    (line,) = read.modelspace().query("POLYLINE[layer=='CUT']")
    assert line.is_closed
    holes = sorted((*(round(v, 3) for v in (c.dxf.center.x, c.dxf.center.y)), round(2 * c.dxf.radius, 3)) for c in read.modelspace().query("CIRCLE[layer=='CUT']"))
    return [(v.dxf.location.x, v.dxf.location.y) for v in line.vertices], holes


def test_the_sizes_on_a_drawing_are_the_ones_of_robot_yaml(robot, real):
    frame = {k: mm(robot, f"/frame/{k}_m") for k in ("length", "width", "height", "tube")}
    bracket = "/drive/wheel_bracket"
    under = mm(robot, "/casters/height_m") + mm(robot, "/casters/pad/size_m/2")  # the box stands level on the pads
    wanted = {
        "frame": [*frame.values(), frame["height"] - 2 * frame["tube"]],
        "under-frame": [frame["length"], frame["width"], mm(robot, "/frame/under_frame/length_m"), frame["tube"] + mm(robot, "/frame/under_frame/gap_m")],
        "welded-plates": [mm(robot, f"{bracket}/width_m"), mm(robot, "/casters/pad/from_rear_m"), frame["length"] / 2 + mm(robot, "/drive/axle_x_m"),
                          mm(robot, "/casters/height_m") + mm(robot, "/casters/pad/size_m/2"), under + frame["height"]],
        "floor-plate": [mm(robot, "/frame/floor_plate/length_m"), mm(robot, "/frame/floor_plate/width_m")],
        "wheel-bracket": [mm(robot, f"{bracket}/width_m"), mm(robot, f"{bracket}/drop_m"), *(v * 1000 for v in robot.vec(f"{bracket}/slot_m"))],
        "clamp-plate": [mm(robot, "/drive/wheel_clamp/size_m/0"), mm(robot, "/drive/wheel_clamp/size_m/2"), 35, 15],  # the hole at the middle, owner
        "lidar-shelf": [*(mm(robot, f"/mounts/lidar_shelf/{k}_m") for k in ("width", "out", "height", "thickness"))],
        "camera-shelf": [*(mm(robot, f"/mounts/camera_shelf/{k}_m") for k in ("width", "out", "drop", "thickness"))],
    }  # fmt: skip
    assert real.keys() - wanted.keys() == {"floor-layout"}
    for id, values in wanted.items():
        for value in values:
            assert any(math.isclose(value, d, abs_tol=1e-3) for d in real[id].dimensions), (id, value)
    assert (real["wheel-bracket"].thickness, real["wheel-bracket"].quantity) == (mm(robot, f"{bracket}/thickness_m"), 2)
    assert (real["clamp-plate"].thickness, real["clamp-plate"].quantity) == (mm(robot, "/drive/wheel_clamp/size_m/1"), 4)


def test_a_longer_frame_changes_the_cut_list_and_the_drawings(robot):
    before = drawings.cut_list(robot)
    # the second 370s are the three inner cross tubes, a sheet of their own
    assert [(r.length, len(r.parts)) for r in before] == [(600, 4), (370, 4), (370, 3), (260, 4)]
    robot.data["frame"]["length_m"] = 0.700
    assert [(r.length, len(r.parts)) for r in drawings.cut_list(robot)] == [(700, 4), (370, 4), (370, 3), (260, 4)]
    after = made(robot)
    assert 700 in after["frame"].dimensions and ">700</text>" in after["frame"].svg
    assert drawings.build(robot, assembly.load(robot))["cut_list"]["total_mm"] == 6430  # 5.99 m measured, 4 x 100 longer
    assert "832.2 mm" in assembly.load(robot)["steps"]["weld_bottom"]["done"]  # the diagonal in the words of a step


def test_a_plate_for_the_cutter_has_the_outline_and_the_holes_of_the_drawing(robot, real):
    outline, holes = plate(real["clamp-plate"])
    assert (max(x for x, _ in outline), max(y for _, y in outline)) == (70, 30) and holes == [(35, 15, 6.5)]  # the M6 clearance, cut
    outline, holes = plate(real["floor-plate"])
    assert len(outline) == 12 and holes == []  # four corners cut out; the two cable holes are drilled later
    area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1]))) / 2
    assert area == 600 * 450 - 4 * 40 * 40
    robot.data["drive"]["wheel_clamp"]["size_m"][0] = 0.040
    assert max(x for x, _ in plate(made(robot)["clamp-plate"])[0]) == 40


def test_a_hole_without_a_size_is_never_drawn_as_a_hole(robot, real):
    assert {item.pointer for d in real.values() for item in d.open if item.pointer} == set(robot.tbd()) == {"/mounts/camera_shelf/holes"}  # owner: until decided
    assert "Not set yet" in real["welded-plates"].svg and "caster bolts" in real["welded-plates"].svg
    assert real["wheel-bracket"].dxf is None and real["camera-shelf"].dxf is None and real["lidar-shelf"].dxf is None  # bent: no bend allowance yet


def test_the_shelves_have_no_holes_until_their_printed_parts_are_decided(real):
    """Owner: the camera's screw holes wait for the printed bracket. The lidar shelf gets its two holes through the printed plate, which is
    the template: the sheet says so and draws no hole. No person's name in the docs."""
    shelf, bracket = real["lidar-shelf"], real["camera-shelf"]
    assert "No holes." in bracket.svg and bracket.sheet.circles == []
    assert "No holes." not in shelf.svg and shelf.sheet.circles == []
    assert "Two holes for M4 on the middle line, 32" in shelf.svg and "the template." in shelf.svg
    assert {40, 70, 75, 5} <= set(shelf.dimensions)  # owner: bent, 70 out and 40 high


def test_the_drawings_take_the_colour_of_the_page_and_break_no_policy(real):
    for drawing in real.values():
        assert set(re.findall(r'(?:fill|stroke)="([^"]*)"', drawing.svg)) <= {"none", "currentColor"}
        assert not re.search(r"style|#[0-9a-fA-F]{3}", drawing.svg)
        height = int(re.search(r'viewBox="0 0 210 (\d+)"', drawing.svg)[1])
        assert height <= 279  # US Letter; A4 is longer


def test_every_step_of_the_guide_is_on_one_page():
    """Each page shows the steps of the data that name it, in their order, and the build notes what each of them uses."""
    page = json.loads((ROOT / "docs/src/data/build-tutorial.json").read_text())
    assert [step["id"] for step in page["steps"]] == list(assembly.load(robot_yaml.load())["steps"])
    for name, file in (("build", "build-v0"), ("fit_parts", "fit-parts"), ("fit_battery", "fit-battery")):
        assert f'<Build page="{name}">' in (ROOT / f"docs/src/content/docs/start-here/{file}.mdx").read_text()
    assert {step["page"] for step in page["steps"]} == {"build", "fit_parts", "fit_battery"}


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("revision: K6.1 ", "revision: K4 ", "it is for revision K4, and robot.yaml is K6.1"),
        ("bom: [din, canusb]", "bom: [din, canbus]", "steps/rail: no canbus in bom"),
        ("parts: [caster_fork_left, caster_fork_right, caster_wheel_left, caster_wheel_right, caster_pad_left", "parts: [caster_fork, caster_fork_right, caster_wheel_left, caster_wheel_right, caster_pad_left", "no caster_fork in parts"),
        ("    bom: [caps]\n", "", "no step says what to do with caps of bom"),
        ("Diagonals: {diagonal} mm", "Diagonals: {diagnal} mm", "names a size that nobody defines: 'diagnal'"),
        ("  tolerance: 1 ", "  under: 136\n  tolerance: 1 ", "robot.yaml decides under"),
        ("schema: 1\n", "schema: 1\nschema: 1\n", "key 'schema' appears twice"),
    ],
)
def test_a_mistake_in_build_yaml_is_named(build_yaml, old, new, message):
    with pytest.raises(robot_yaml.SourceError) as error:
        build_yaml(old, new)
    assert message in str(error.value) and assembly.NAME in str(error.value)


def test_names_that_only_the_drawings_know_are_checked_too(build_yaml, robot):
    with pytest.raises(robot_yaml.SourceError, match="no drawing wheel-brackets"):
        drawings.build(robot, build_yaml("wait: []", "wait: [wheel-brackets]"))


def test_a_plate_of_a_module_gets_a_sheet_and_a_file_for_the_cutter(tmp_path):
    """From the sources on, as for a real module: robot.yaml, bom.csv, build.yaml, es.yaml and a builder."""
    shutil.copytree(ROOT / "hardware", tmp_path / "hardware", ignore=shutil.ignore_patterns("generated", "__pycache__"))
    example_modules.write(tmp_path)
    for module in example_modules.BUILDERS:
        example_modules.builder(module)
    robot = robot_yaml.load(tmp_path)
    plan, speakers = assembly.load(robot, tmp_path), words.load(tmp_path)
    by_lang = {lang: {d.id: d for d in drawings.sheets(robot, plan, speakers, lang)} for lang in speakers}
    lid, tray = (by_lang["en"][id] for id in ("example-lid", "example-tray"))
    assert plate(lid) == ([(0, 0), (600, 0), (600, 450), (0, 450)], []) and {600, 450} <= set(lid.dimensions)
    assert {520, 370} <= set(tray.dimensions)
    assert len(lid.open) == 1 and len(tray.open) == 2  # how it is fixed; and the tray is as large as its opening
    assert "Tapa de ejemplo" in by_lang["es"]["example-lid"].svg and "Bandeja de ejemplo" in by_lang["es"]["example-tray"].svg


def test_the_welder_reads_about_the_zinc_on_the_sheet(robot):
    for lang, expected in (("en", ("Galvanised", "toxic fumes", "zinc")), ("es", ("galvanizado", "humos tóxicos", "zinc"))):
        sheet = next(d.sheet for d in drawings.sheets(robot, assembly.load(robot), lang=lang) if d.id == "frame")
        assert all(word in sheet.svg() for word in expected)
