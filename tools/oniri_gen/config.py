"""Configurations: the base version plus modules, as one id such as v0-arm-mast.

The id goes in file names and in the URL: ?config=<id>&part=<id>."""
from dataclasses import dataclass
from itertools import combinations
from urllib.parse import urlencode

from .robot import SourceError

MAX_CONFIGS = 16  # each one is a full set of generated files


class ConfigError(ValueError):
    """reason is one of: version, module, repeated, concept."""

    def __init__(self, reason, message):
        super().__init__(message)
        self.reason = reason


@dataclass(frozen=True)
class Config:
    version: str
    modules: tuple[str, ...] = ()

    @property
    def id(self):
        return "-".join((self.version, *self.modules))


def default(robot):
    return Config(robot.get("/version"))


def concept_note(robot, module):
    return f"concept (no interface {robot.get(f'/modules/{module}/interface')})"


def parse(text, robot):
    """Config for an id. Modules may come in any order; the result is sorted."""
    version, *modules = text.split("-")
    if version != robot.get("/version"):
        raise ConfigError("version", f"{text}: version {version!r} is not {robot.get('/version')}")
    for module in modules:
        if module not in robot.get("/modules"):
            raise ConfigError("module", f"{text}: there is no module {module!r}")
        if modules.count(module) > 1:
            raise ConfigError("repeated", f"{text}: module {module} appears twice")
        if robot.get(f"/modules/{module}/availability") == "concept":
            raise ConfigError("concept", f"{text}: {module} is a {concept_note(robot, module)}")
    return Config(version, tuple(sorted(modules)))


def valid(robot):
    """Every configuration that can be selected, smallest first."""
    modules = sorted(m for m, spec in robot.get("/modules").items() if spec["availability"] != "concept")
    if 2 ** len(modules) > MAX_CONFIGS:
        raise SourceError(f"{len(modules)} selectable modules give {2 ** len(modules)} configurations; the cap is {MAX_CONFIGS}")
    return [Config(robot.get("/version"), c) for n in range(len(modules) + 1) for c in combinations(modules, n)]


def query(config, part=None):
    """URL query that selects this configuration, and a part in it."""
    return "?" + urlencode({"config": config.id} | ({"part": part} if part else {}))
