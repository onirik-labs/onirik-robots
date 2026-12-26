import json
import subprocess
import sys

import pytest
from oniri_gen import ROOT, config, derived
from oniri_gen.robot import TbdError

from hardware.cad import registry

FULL = "v0-lid-tray"  # with the two modules of example_modules.py


def by_id(robot, cfg="v0"):
    return {p.id: p for p in registry.parts(robot, config.parse(cfg, robot))}


def test_reads_without_build123d():
    code = (
        "import sys; sys.modules['build123d'] = None\n"  # makes any import of it fail
        "import oniri_gen.robot as r; from hardware.cad import registry\n"
        "print(len(registry.parts(r.load())))"
    )
    run = subprocess.run([sys.executable, "-c", code], cwd=ROOT / "tools", capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    assert int(run.stdout) == 61  # with the printed lidar plate


# The v0 simulation of revision K5 gives these, moved by hand to the K6.1 chassis as built. Change them only together with a new
# revision or a weighed part. The centre of mass stands 0.4 mm higher here than in MuJoCo, where the robot settles on its contacts.
def test_totals_match_the_v0_simulation(robot):
    parts = registry.parts(robot)
    assert derived.mass_kg(parts) == pytest.approx(35.235, abs=0.001)  # K6.1 35.206, and the printed lidar plate
    assert derived.drive_share(parts, registry.bodies(robot)) == pytest.approx(0.6481, abs=0.002)
    assert derived.centre_of_mass(parts)[2] == pytest.approx(215.30, abs=0.5)
    assert derived.track_width(parts) == pytest.approx(509)  # K6.1 529, before its wheels were measured


def test_every_part_is_complete(modular):
    robot, parts = modular, by_id(modular, FULL)
    assert {p.module for p in parts.values()} == {None, "lid", "tray"}
    for part in parts.values():
        assert "/" not in part.id and part.system in registry.SYSTEMS
        assert part.path == f"/robot/{part.system}/{part.id}"
        assert isinstance(robot.get(part.pointer), dict)
        assert part.mass_kg > 0 and min(part.primitive.bounds) > 0
        assert bool(part.cad_files) == (part.solid and not part.external)
    assert {p.id for p in parts.values() if not p.solid} == {"wiring", "welds_and_bolts"}
    assert {p.id for p in parts.values() if p.external} == {"camera_bracket_printed"}


def test_the_schema_knows_the_same_systems():
    schema = json.loads((ROOT / "hardware" / "robot.schema.json").read_text())
    assert schema["$defs"]["system"]["enum"] == list(registry.SYSTEMS)


def test_modules_add_parts_at_their_interface(modular):
    base, full = by_id(modular), by_id(modular, FULL)
    assert full.keys() - base.keys() == {"lid_plate", "tray_panel"}
    assert derived.mass_kg(full.values()) - derived.mass_kg(base.values()) == pytest.approx(3)
    top = full["rail_top_left"].pos[2] + 20
    assert full["lid_plate"].pos[2] - 1.5 == top  # on the frame
    assert full["tray_panel"].pos[2] + 1.5 == top  # in the opening, under the lid
    opening = full["post_front_left"].pos[0] * 2 - 40, full["post_front_left"].pos[1] * 2 - 40
    assert full["tray_panel"].primitive.size[:2] == pytest.approx(opening)


def test_parts_move_with_bodies_that_exist(robot):
    bodies = {b.id: b for b in registry.bodies(robot)}
    assert {p.body for p in registry.parts(robot)} == set(bodies)
    assert {b.id for b in bodies.values() if b.driven} == {"wheel_left", "wheel_right"}
    for body in list(bodies.values())[1:]:
        assert body.parent in bodies and robot.get(body.dynamics)


def test_sensor_frames(robot):
    lidar, camera = registry.sensor_frames(robot)
    assert (lidar.sensor, lidar.pos) == ("lidar", (335, 0, 215.8))  # on its 5 mm printed plate, on the bent shelf level with the floor plate (181)
    assert (camera.sensor, camera.pos) == ("camera", (371.84, 0, 513.25))  # the bracket centred on the shelf (owner); the camera 67.34 deep


def test_a_bigger_wheel_moves_the_axle_and_not_the_frame(robot):
    before = by_id(robot)
    robot.data["drive"]["wheel"]["diameter_m"] = 0.181
    after = by_id(robot)
    changed = {i for i in before if (before[i].primitive, before[i].pos) != (after[i].primitive, after[i].pos)}
    assert changed == {"wheel_left", "wheel_right", *(f"wheel_clamp_{side}_{end}" for side in ("left", "right") for end in ("upper", "lower"))}
    assert after["wheel_left"].pos[2] == after["wheel_clamp_left_upper"].pos[2] - 21 == 90.5


def test_the_slot_can_level_the_robot(robot):
    """Owner: the slot runs 20..80 below the box. Level at 140 the axle is 50 below it; as built it is 80 below, at the slot's bottom end."""
    assert registry.slot_miss(robot) is None
    assert registry.stance(robot) == pytest.approx(4.24, abs=0.01)  # nose-up: 30 mm over the 405 mm from the caster pivot to the axle
    robot.data["drive"]["wheel_bracket"]["slot_m"][1] = 0.020  # 40..60 below the box: the axle at 50 still fits
    assert registry.slot_miss(robot) is None
    robot.data["drive"]["wheel"]["diameter_m"] = 0.150  # the axle 65 below the box
    assert registry.slot_miss(robot) == "level at 140, the axle is 65 below the box and the slot ends 60 below it: the slot cannot level the robot"
    assert by_id(robot)["wheel_bracket_left"]  # a report, not an error


def test_the_box_stands_level_on_the_caster_pads(robot):
    parts = by_id(robot)
    assert derived.bounds(parts["rail_bottom_left"])[0][2] == 125 + 15 == derived.bounds(parts["caster_pad_left"])[1][2]  # caster and pad, measured
    assert derived.bounds(parts["wheel_bracket_left"])[1][2] == 140  # welded under the side tube
    assert derived.bounds(parts["under_cross_rear"])[0][2] == 140  # in the plane of the bottom rectangle
    assert registry.plate_miss(robot) == "rear: floor plate measured 200 off the floor, the model has 180 (box underside 140 + tube): 20 mm not explained"
    robot.data["frame"]["floor_plate_rear_m"] = 0.180
    assert registry.plate_miss(robot) is None
    assert parts["under_cross_rear"].pos[0] == -220 and parts["under_cross_front"].pos[0] == 220  # end tube 0..40, gap 40..60, cross 60..100
    assert parts["wheel_left"].pos[0] == 160  # 140 from the front


def test_an_unknown_mass_stops_only_what_needs_it(robot):
    robot.data["components"]["battery"]["mass"]["kg"] = "TBD"
    battery = by_id(robot)["battery"]
    assert battery.primitive.size == (164, 161, 240)
    with pytest.raises(TbdError, match="/components/battery/mass/kg"):
        battery.mass_kg


def test_a_mount_needs_a_parent_that_is_there(robot):
    robot.data["sensors"]["lidar"]["mount"]["parent"] = "mast"
    with pytest.raises(ValueError, match="/sensors/lidar/mount/parent: there is no part 'mast'"):
        registry.parts(robot)


def test_plain_parts_build_to_their_primitive(robot):
    robot.data["sensors"]["camera"]["mount"]["rpy_deg"] = [10, 20, 30]  # so the rotation order is checked too
    plain = [p for p in by_id(robot).values() if p.builder == "registry:primitive" and p.solid]
    assert {type(p.primitive) for p in plain} == {registry.Box, registry.Cylinder}
    for part in plain:
        solid = part.build(robot)
        assert solid.label == part.id
        assert solid.volume == pytest.approx(part.primitive.volume)
        assert tuple(solid.center()) == pytest.approx(part.pos, abs=1e-6)
        if not any(part.rpy):
            assert tuple(solid.bounding_box().size) == pytest.approx(part.primitive.bounds, abs=1e-3)
    camera = by_id(robot)["camera"]
    corner = registry._sum(camera.pos, registry._rotate([s / 2 for s in camera.primitive.size], camera.rpy))
    assert min((v.center() - corner).length for v in camera.build(robot).vertices()) < 1e-3


def test_a_missing_builder_says_so(robot):
    part = by_id(robot)["battery"]
    object.__setattr__(part, "builder", "nowhere:battery")
    with pytest.raises(NotImplementedError, match="battery: no builder nowhere:battery"):
        part.build(robot)


def test_the_inner_cross_tubes_keep_their_gap(robot):
    parts = by_id(robot)
    cross, end = (derived.bounds(parts[id]) for id in ("under_cross_front", "cross_bottom_front"))
    assert end[0][0] - cross[1][0] == 20 and cross[0][2] == end[0][2]  # the gap, in the plane of the bottom rectangle
    spacers = [derived.bounds(p) for id, p in parts.items() if id.startswith("under_spacer_front_")]
    assert len(spacers) == 2 and all((s[0][0], s[1][0]) == (cross[1][0], end[0][0]) for s in spacers)  # owner: they close the gap at its ends
    robot.data["frame"]["under_frame"]["gap_m"] = 0.030  # the crosses follow the gap
    assert by_id(robot)["under_cross_front"].pos[0] == 300 - 40 - 30 - 20
