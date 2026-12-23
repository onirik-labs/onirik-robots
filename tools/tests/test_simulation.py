"""The simulation package, without the long comparison: that is make test-sim."""
import copy
import json

import numpy
import pytest
from oniri_gen import ROOT, config, tokens
from oniri_gen import robot as robot_yaml

from oniri_sim import catalog, driving, scene, sensing, subject, video, warehouse
from oniri_sim.sim import Sim


@pytest.fixture(scope="module")
def today():
    return subject.load()


def test_the_robot_is_the_generated_model(today):
    assert today.mjcf == (ROOT / "simulation/generated/v0.xml").read_text()


def test_a_heavier_battery_reaches_the_simulation(robot, today):
    robot.data["components"]["battery"]["mass"]["kg"] += 5
    heavier = subject.build(robot, config.default(robot))
    assert driving.standing(heavier)["mass_kg"] == pytest.approx(driving.standing(today)["mass_kg"] + 5, abs=0.01)


def test_it_stands_still_and_stops(today):
    sim = Sim(today, scene.Scene())
    sim.run(1.0)
    assert sim.speed < 1e-3
    stopped = driving.stop(today, v=0.5)
    assert stopped["stopped"] and 0.10 < stopped["distance_m"] < 0.13


def test_a_load_adds_its_mass_and_no_shape(today):
    with_load = Sim(today, scene.Scene(load=driving.on_top(today, 20)))
    assert with_load.model.body_subtreemass[with_load.base] == pytest.approx(Sim(today, scene.Scene()).model.body_subtreemass[with_load.base] + 20)


def test_the_lidar_sees_over_a_pallet_and_not_over_its_load(today):
    seen = sensing.aisle(today, "3.0 m")
    assert not seen["bare_pallet_seen"]
    assert seen["loaded_pallet_m"] < warehouse.PALLET_X


def test_every_test_has_one_name(today):
    assert not catalog.numbers(today).keys() & catalog.media(today).keys()


def test_a_result_is_kept_for_the_same_robot_only(today, robot, tmp_path, monkeypatch):
    runs = []
    monkeypatch.setattr(catalog, "numbers", lambda s: {"count": lambda: runs.append(s) or {"n": len(runs)}})
    assert catalog.cached(today, "count", tmp_path) is None
    assert catalog.run(today, "count", tmp_path) == catalog.run(today, "count", tmp_path) == {"n": 1}
    other = robot_yaml.Robot(copy.deepcopy(robot.data))
    other.data["components"]["battery"]["mass"]["kg"] += 1
    assert catalog.run(subject.build(other, config.default(other)), "count", tmp_path) == {"n": 2}
    assert not list(tmp_path.glob("making-*"))


def test_a_stopped_test_leaves_nothing_behind(today, tmp_path, monkeypatch):
    monkeypatch.setattr(catalog, "numbers", lambda s: {"broken": lambda: 1 / 0})
    with pytest.raises(ZeroDivisionError):
        catalog.run(today, "broken", tmp_path)
    assert not list(tmp_path.iterdir())


def test_results_are_plain_json(today):
    json.dumps([driving.standing(today), sensing.lidar(today), sensing.view(today, 5)], allow_nan=False)


def test_a_film_without_an_encoder_is_an_animated_picture(tmp_path, monkeypatch):
    monkeypatch.setattr(video, "encoder", lambda: "webp")
    frames = [numpy.full((50, 80, 3), i * 8, dtype=numpy.uint8) for i in range(12)]
    file = video.write(tmp_path / "film", frames, 30)
    with video.Image.open(file) as picture:
        assert (picture.format, picture.n_frames) == ("WEBP", 4)


def test_tokens_of_the_dark_look():
    found = tokens.colours()
    assert sum(found["bg"]) < 0.3 < sum(found["ink"])


def test_asset_files_are_small_and_have_their_licence():
    files = [f for f in (ROOT / "simulation/assets").rglob("*") if f.is_file()]
    assert max(f.stat().st_size for f in files) < 1_000_000
    assert (ROOT / "simulation/assets/warehouse/LICENSE-AWS-MIT-0.txt").is_file()
