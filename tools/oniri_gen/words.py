"""The words on the drawings, in English and in Spanish.

The generators write every sentence in English and pass it through a Words: say("Holes, {d} wide", d=6.6). The Spanish sentence for it is in
hardware/assembly/es.yaml, with the English one as its key. Numbers are never in a translation: they come in through the braces, so both languages
show the same values. check() stops make generate when a sentence has no translation, or when a translation has no sentence any more."""
import ast
import re
from functools import cache
from pathlib import Path
from string import Formatter

from . import ROOT
from .robot import SourceError, read_yaml

NAME = "hardware/assembly/es.yaml"
SUFFIX = {"en": "", "es": ".es"}  # of the files: frame.svg, frame.es.svg
PAGE = ("docs/src/pages/drawings.astro", "docs/src/components/RobotNav.astro", "docs/src/components/drawings/*.astro", "docs/src/scripts/drawing-data.ts")  # the page that has both languages
SPEAKERS = ("oniri_gen/drawings.py", "oniri_gen/sheet.py", "oniri_gen/wiring.py", "gen_drawings.py")  # the files that say something


def number(value, lang="en"):
    """As a workshop reads it: 600, 25.5, 4,920; in Spanish 25,5 and 4920. Files for machines have more digits."""
    value = round(value, 1)
    value = int(value) if value == int(value) else value
    return f"{value:,}" if lang == "en" else str(value).replace(".", ",")


class Words:
    def __init__(self, lang="en", table=None):
        self.lang, self.table, self.used = lang, table, set()

    def __call__(self, text, **values):
        """The sentence in this language. Numbers in values are written as this language does."""
        if self.table is not None:
            self.used.add(text)
            if text not in self.table:
                raise SourceError(f"{NAME}: no translation of {text!r}")
            text = self.table[text]
        return text.format(**{key: value if isinstance(value, str) else self.number(value) for key, value in values.items()})

    def number(self, value):
        return number(value, self.lang)

    def size(self, values):
        return " x ".join(self.number(v) for v in values)


ENGLISH = Words()


def load(root=ROOT):
    """Language to its Words. The Spanish ones also have page: what only the page with the drawings says."""
    data = read_yaml(root, NAME)
    if found := [line for section in data.values() for pair in section.items() for line in _problems(*pair)]:
        raise SourceError("\n".join(f"{NAME}: {line}" for line in found))
    if both := data["drawings"].keys() & data["page"].keys():
        raise SourceError(f"{NAME}: {min(both)!r} is there twice")
    spanish = Words("es", data["drawings"])
    spanish.page = data["page"]
    if unused := data["page"].keys() - page_texts():
        raise SourceError(f"{NAME}: the page with the drawings does not say {min(unused)!r} any more")
    return {"en": Words(), "es": spanish}


def _problems(english, spanish):
    if not isinstance(spanish, str) or not spanish.strip():
        return [f"no translation of {english!r}"]
    names = [sorted(name for _, name, *_ in Formatter().parse(text) if name is not None) for text in (english, spanish)]
    digits = [sorted(re.findall(r"\d+", re.sub(r"\{.*?\}", "", text))) for text in (english, spanish)]
    return [f"{english!r} and its translation do not have the same {what}" for what, (a, b) in (("names in braces", names), ("numbers", digits)) if a != b]


def check(spanish):
    """Call it when everything is drawn. A sentence that shows only after something is measured counts too, so the code is read for them."""
    wanted = _sentences() | spanish.used
    if missing := wanted - spanish.table.keys():
        raise SourceError("\n".join(f"{NAME}: no translation of {text!r}" for text in sorted(missing)))
    if unused := spanish.table.keys() - wanted:
        raise SourceError("\n".join(f"{NAME}: nothing says {text!r} any more" for text in sorted(unused)))


def on_page(spanish):
    """Every text of the page with the drawings, English to Spanish. It can use the words of the sheets too."""
    known = spanish.table | spanish.page
    if missing := page_texts() - known.keys():
        raise SourceError("\n".join(f"{NAME}: no translation of {text!r}" for text in sorted(missing)))
    return {text: known[text] for text in sorted(page_texts())}


@cache
def page_texts():
    """Every text between quotes in <T en="..." /> and both('...')."""
    files = [file for pattern in PAGE for file in sorted(ROOT.glob(pattern))]
    return {text for file in files for pair in re.findall(r'<T en="([^"{]+)"|both\(\'([^\']+)\'\)', file.read_text()) for text in pair if text}


@cache
def _sentences():
    """Every text that the code says: say("...") and x.say("...")."""
    found = set()
    for name in SPEAKERS:
        for node in ast.walk(ast.parse((Path(__file__).parents[1] / name).read_text())):
            if isinstance(node, ast.Call) and node.args and "say" in (getattr(node.func, "id", None), getattr(node.func, "attr", None)):
                if isinstance(node.args[0], ast.Constant):
                    found.add(node.args[0].value)
    return found
