"""Read hardware/robot.yaml. Values are looked up by JSON pointer, so an error can name the line to fix."""
import json
import math
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from . import ROOT

TBD = "TBD"


class SourceError(ValueError):
    """A source file is wrong."""


class TbdError(SourceError):
    """A generator needs a value that is still TBD."""

    def __init__(self, pointer):
        super().__init__(f"{pointer} is TBD in hardware/robot.yaml and this step needs it")
        self.pointer = pointer


def read(root, name):
    """Text of a source file."""
    try:
        return (Path(root) / name).read_text()
    except FileNotFoundError:
        raise SourceError(f"{name}: missing") from None


class _Loader(yaml.SafeLoader):
    """YAML keeps the last of two equal keys without a word; here that is an error."""

    def construct_mapping(self, node, deep=False):
        keys = [self.construct_object(k, deep=deep) for k, _ in node.value]
        for key in keys:
            if keys.count(key) > 1:
                raise SourceError(f"robot.yaml{node.start_mark}: key {key!r} appears twice")
        return super().construct_mapping(node, deep)


def read_yaml(root, file):
    """Another source file. A key that is there twice is an error here too."""
    try:
        return yaml.load(read(root, file), _Loader)
    except yaml.YAMLError as error:
        raise SourceError(f"{file}: {error}") from error
    except SourceError as error:
        raise SourceError(str(error).replace("robot.yaml", file, 1)) from None


class Robot:
    def __init__(self, data):
        self.data = data

    def get(self, pointer):
        """The value as written: it can be TBD."""
        value = self.data
        for key in pointer.strip("/").split("/"):
            value = value[int(key) if isinstance(value, list) else key]
        return value

    def num(self, pointer):
        value = self.get(pointer)
        if value == TBD:
            raise TbdError(pointer)
        return float(value)

    def vec(self, pointer):
        value = self.get(pointer)
        if value == TBD:
            raise TbdError(pointer)
        return tuple(self.num(f"{pointer}/{i}") for i in range(len(value)))

    def tbd(self):
        """Pointers of every TBD value."""
        found = []

        def walk(value, pointer):
            items = value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ()
            for key, child in items:
                walk(child, f"{pointer}/{key}")
            if value == TBD:
                found.append(pointer)

        walk(self.data, "")
        return found


def _reject_non_finite(value, pointer=""):
    """YAML reads .nan and .inf as numbers, and the schema lets them through: a comparison with NaN is never true."""
    if isinstance(value, float) and not math.isfinite(value):
        raise SourceError(f"robot.yaml {pointer}: {value} is not a usable number; write TBD if it is not known")
    for key, child in value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ():
        _reject_non_finite(child, f"{pointer}/{key}")


def load(root=ROOT):
    """Read robot.yaml under root and check it against the schema next to it."""
    try:
        data = yaml.load(read(root, "hardware/robot.yaml"), _Loader)
    except yaml.YAMLError as error:
        raise SourceError(f"robot.yaml: {error}") from error
    _reject_non_finite(data)
    schema = json.loads(read(root, "hardware/robot.schema.json"))
    errors = sorted(Draft202012Validator(schema).iter_errors(data), key=lambda e: e.json_path)
    if errors:
        raise SourceError("\n".join(f"robot.yaml /{'/'.join(map(str, e.absolute_path))}: {e.message}" for e in errors))
    return Robot(data)
