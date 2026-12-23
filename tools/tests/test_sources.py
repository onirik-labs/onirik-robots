import pytest
from oniri_gen import bom, derived, validate
from oniri_gen.robot import SourceError, TbdError, load

from hardware.cad import registry


def test_the_sources_agree(robot, rows):
    assert validate.problems(robot, rows) == []


def test_report_is_what_make_validate_promises(robot, rows):
    assert validate.report(robot, rows)[:3] == [
        "schema OK",
        "v0 mass 35.235 kg",
        "configurations: v0",
    ]
    assert "mast: concept (no interface mast_socket)" in validate.report(robot, rows)


def test_the_report_puts_the_model_against_the_scale(robot, rows):
    parts = registry.parts(robot)
    model, weighed = derived.chassis_kg(parts), robot.num("/measured/chassis/kg")
    line = next(line for line in validate.report(robot, rows) if line.startswith("chassis: "))
    assert line == f"chassis: model {model:.3f} kg, weighed {weighed:g} kg, {model - weighed:.3f} kg not explained"
    assert float(line.split(", ")[-1].split()[0]) == pytest.approx(model - weighed, abs=5e-4)
    robot.data["frame"]["tube_wall_m"] = 0.002  # a suspect only while it is thicker than what was measured
    assert "tube wall 2 -> 1.5 mm" in validate.report(robot, rows)[4]


def test_report_has_every_module(modular, rows):
    assert validate.problems(modular, rows) == []
    assert {"configurations: v0, v0-lid, v0-tray, v0-lid-tray", "lid: planned", "tray: planned"} <= set(validate.report(modular, rows))


def test_a_tbd_value_is_readable_but_not_usable(robot):
    robot.data["casters"]["bolt_pattern_m"] = "TBD"  # from the listing since K6.1; the test needs one value that is not known
    assert robot.get("/casters/bolt_pattern_m") == "TBD"
    assert "/casters/bolt_pattern_m" in robot.tbd()
    with pytest.raises(TbdError, match="/casters/bolt_pattern_m is TBD"):
        robot.num("/casters/bolt_pattern_m")
    robot.get("/casters/fork/size_m")[1] = "TBD"
    with pytest.raises(TbdError, match="/casters/fork/size_m/1 is TBD"):
        robot.vec("/casters/fork/size_m")


@pytest.mark.parametrize(
    "old, new, message",
    [
        ("diameter_m: 0.180", "diameter_m: -0.180", "/drive/wheel/diameter_m"),
        ("diameter_m: 0.180", "diametre_m: 0.180", "diametre_m"),
        ("diameter_m: 0.180", "diameter_m: 0.180\n    diameter_m: 0.181", "appears twice"),
        ("status: estimate, kg: 4.13", "kg: 4.13", "'status' is a required property"),
        ("revision: K6", "revision: [K6", "robot.yaml"),
        ("diameter_m: 0.180", "diameter_m: .nan", "/drive/wheel/diameter_m: nan is not"),
        ("xyz_m: [0.01317, 0, 0.047]", "xyz_m: [0.01317, -.inf, 0.047]", "/sensors/camera/mount/xyz_m/1: -inf is not"),
        ("rays: 720", "rays: .inf", "/sensors/lidar/sim/rays: inf is not"),
    ],
)
def test_robot_yaml_mistakes_are_named(sources, old, new, message):
    with pytest.raises(SourceError, match=message):
        load(sources("robot.yaml", old, new))


@pytest.mark.parametrize(
    "old, new, message",
    [
        ("pack (use 8)\",1,8,", "pack (use 8)\",1,0,", "above zero"),
        ("pack (use 8)\",1,8,", "pack (use 8)\",1,TBD,", "both be TBD"),
        ("pack (use 8)\",1,8,", "pack (use 8)\",,8,", "qty is empty"),
        ("pack (use 8)\",1,8,", "pack (use 8)\",1,nan,", "'nan' is not a usable number"),
        ("pack (use 8)\",1,8,", "pack (use 8)\",1,inf,", "'inf' is not a usable number"),
        ("id,part,", "id,item,", "columns are"),
    ],
)
def test_bom_mistakes_are_named(sources, old, new, message):
    with pytest.raises(SourceError, match=message):
        bom.load(sources("bom.csv", old, new))


@pytest.mark.parametrize(
    "old, new, message",
    [
        ("lidar,RPLIDAR", "radar,RPLIDAR", "radar is not in bom.csv"),
        ("lidar,RPLIDAR C1 specifications,", "lidar,,", r"line \d+: it needs a value"),
        ("https://www.slamtec.com", "http://www.slamtec.com", r"\(lidar\): url must start with https"),
        ("bom,label,url", "bom,name,url", "columns are"),
    ],
)
def test_datasheet_mistakes_are_named(sources, old, new, message):
    with pytest.raises(SourceError, match=f"^datasheets.csv.*{message}"):
        bom.load(sources("datasheets.csv", old, new))


def test_references_between_the_files_are_checked(robot, rows):
    robot.data["components"]["computer"]["bom"] = ["nothing"]
    assert validate.problems(robot, rows) == ["robot.yaml /components/computer: nothing is not in bom.csv"]


def test_a_row_of_a_module_is_only_for_that_module(modular, rows):
    modular.data["components"]["computer"]["bom"] = ["lid"]
    assert "lid is listed for module lid, not base" in validate.problems(modular, rows)[0]
    del modular.data["modules"]["lid"]
    assert "bom.csv: lid is for module 'lid', which robot.yaml does not have" in validate.problems(modular, rows)


def test_a_concept_has_no_interface_and_the_others_do(robot, rows):
    robot.data["modules"]["mast"]["availability"] = "planned"
    assert validate.problems(robot, rows) == ["robot.yaml /modules/mast: it is planned, but interface mast_socket does not exist"]


def test_cost_leaves_out_unpriced_rows_and_counts_them(modular, rows):
    assert bom.cost(rows) == bom.Cost(3026.47, 6)
    assert bom.cost(rows, ("lid", "tray")) == bom.Cost(3096.47, 6)
    assert next(r for r in rows if r.id == "canjst").line_eur == 15


def test_rows_without_a_part_are_reported(robot, rows):
    assert validate.report(robot, rows)[-1] == "bom.csv rows without a part: usb_isolator, service, mesh"
    robot.data["components"]["wiring"]["bom"] += ["usb_isolator", "service", "mesh"]
    assert validate.report(robot, rows)[-1] == "bom.csv rows without a part: none"


def test_a_part_has_the_status_of_its_own_numbers(robot):
    status = {p.id: p.status for p in registry.parts(robot)}
    assert status["cap_top_left_front"] == status["caster_fork_left"] == status["under_spacer_front_left"] == "estimate"
    assert (status["lidar_base"], status["camera"], status["caster_wheel_left"], status["caster_pad_left"]) == ("datasheet", "listing", "listing", "measured")


@pytest.mark.parametrize("name", ["robot.yaml", "robot.schema.json", "bom.csv", "datasheets.csv"])
def test_a_missing_source_is_named(sources, name):
    root = sources("bom.csv", "canusb,", "canusb,")
    (root / "hardware" / name).unlink()
    with pytest.raises(SourceError, match=f"^hardware/{name}: missing$"):
        load(root), bom.load(root)
