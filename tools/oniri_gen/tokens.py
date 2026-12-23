"""Read the colours in docs/src/styles/tokens.css, the only place that defines them, for pictures that are not web pages."""
import re

from . import ROOT
from .robot import SourceError, read

FILE = "docs/src/styles/tokens.css"


def colours(root=ROOT):
    """Name without --oni- to (red, green, blue) from 0 to 1. The dark theme, which comes first in the file: the films of the simulation are dark."""
    found = {}
    for name, value in re.findall(r"--oni-([\w-]+):\s*#([0-9A-Fa-f]{6})\b", read(root, FILE)):
        found.setdefault(name, tuple(int(value[i : i + 2], 16) / 255 for i in (0, 2, 4)))
    if missing := {"bg", "surface", "surface-2", "ink", "muted", "mark", "soon", "ok"} - found.keys():
        raise SourceError(f"tokens.css: no --oni-{sorted(missing)[0]}")
    return found
