import pytest
from oniri_gen import config
from oniri_gen.robot import SourceError


def test_valid_configurations(robot):
    assert [c.id for c in config.valid(robot)] == ["v0"]
    assert config.default(robot).id == "v0"


def test_each_module_that_can_be_selected_doubles_the_configurations(modular):
    assert [c.id for c in config.valid(modular)] == ["v0", "v0-lid", "v0-tray", "v0-lid-tray"]


def test_an_id_survives_a_round_trip_and_modules_are_sorted(modular):
    robot = modular
    for cfg in config.valid(robot):
        assert config.parse(cfg.id, robot) == cfg
    assert config.parse("v0-tray-lid", robot).id == "v0-lid-tray"


@pytest.mark.parametrize(
    "text, reason",
    [("v0-mast", "concept"), ("v0-arm", "module"), ("v0-lid-lid", "repeated"), ("v1", "version"), ("", "version"), ("v0-", "module")],
)
def test_rejected_with_a_reason(modular, text, reason):
    with pytest.raises(config.ConfigError) as error:
        config.parse(text, modular)
    assert error.value.reason == reason


def test_an_old_link_to_a_module_that_is_gone_is_rejected(robot):
    for text in ("v0-deck", "v0-cover", "v0-cover-deck"):
        with pytest.raises(config.ConfigError, match="there is no module"):
            config.parse(text, robot)


def test_the_number_of_configurations_is_capped(modular):
    for name in "abc":
        modular.data["modules"][name] = modular.data["modules"]["lid"]
    with pytest.raises(SourceError, match="32 configurations; the cap is 16"):
        config.valid(modular)


def test_query(modular):
    assert config.query(config.parse("v0-lid", modular)) == "?config=v0-lid"
    assert config.query(config.default(modular), "wheel_left") == "?config=v0&part=wheel_left"
