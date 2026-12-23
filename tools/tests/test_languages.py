"""The drawings in two languages: the same sizes, every sentence translated, and PDF files that a printer understands."""
import re
from collections import Counter

import gen_drawings
import pytest
from oniri_gen import ROOT, assembly, drawings, pdf, sheet, wiring, words
from oniri_gen import robot as robot_yaml


def everything(robot):
    """Language to the workshop drawings by id, and language to every sheet by id."""
    plan, cables, speakers = assembly.load(robot), wiring.load(robot), words.load()
    made = {lang: {d.id: d for d in drawings.sheets(robot, plan, speakers, lang)} for lang in speakers}
    return made, {lang: {id: d.sheet for id, d in made[lang].items()} | wiring.sheets(robot, cables, say) for lang, say in speakers.items()}


@pytest.fixture(scope="module")
def real():
    return everything(robot_yaml.load())


@pytest.fixture(scope="module")
def texts():
    return {name.rsplit("/", 1)[1]: text for name, text in gen_drawings.texts(robot_yaml.load()).items()}


def numbers(sheet):
    """Every number on it, as a value."""
    point, comma = (".", ",") if sheet.say.lang == "en" else (",", ".")
    found = [n for _, _, text, *_ in sheet.words for n in re.findall(r"(?<![A-Z])\d+(?:[.,]\d+)*", text)]  # not the revision, K6.1, a name
    return Counter(float(n.replace(comma, "").replace(point, ".")) for n in found)


def boxes(sheet):
    """Where the words are when they are printed: (text, left, top, right, bottom)."""
    for x, y, text, anchor, size, bold, turned in sheet.words:
        wide = pdf.width(text, size, bold)
        start = -wide * {"start": 0, "middle": 0.5, "end": 1}[anchor]
        up, down = 0.72 * size, 0.2 * size  # the height of a capital, and how far a p goes below the line
        yield (text, x - up, y - start - wide, x + down, y - start) if turned else (text, x + start, y - up, x + start + wide, y + down)


def check_layout(sheets):
    for id, one in sheets.items():
        where = list(boxes(one))
        for index, (text, left, top, right, bottom) in enumerate(where):
            assert left > sheet.BORDER and right < sheet.WIDTH - sheet.BORDER and top > sheet.BORDER and bottom < one.height - sheet.BORDER, (id, text)
            for other, l2, t2, r2, b2 in where[:index]:
                beside, below = max(left, l2) - min(right, r2), max(top, t2) - min(bottom, b2)  # the room between the two
                assert beside > 0.7 or below > 0.3, (id, text, other)


def test_both_languages_show_the_same_sizes(real):
    made, sheets = real
    for id, english in sheets["en"].items():
        spanish = sheets["es"][id]
        assert english.dimensions == spanish.dimensions
        assert numbers(english) == numbers(spanish), id
        assert (english.lines[0], english.parts) == (spanish.lines[0], spanish.parts)
    for id, drawing in made["en"].items():
        assert (drawing.thickness, drawing.quantity, drawing.parts) == (made["es"][id].thickness, made["es"][id].quantity, made["es"][id].parts)


def test_a_spanish_sheet_writes_numbers_as_in_spain(real):
    said = [" ".join(text for _, _, text, *_ in real[1][lang]["frame"].words) for lang in ("en", "es")]
    assert "4,920 in all" in said[0] and "4920 en total" in said[1] and "(23,62)" in said[1]
    assert "187,5" in [text for _, _, text, *_ in real[1]["es"]["welded-plates"].words]


def test_no_word_is_cut_off_or_on_top_of_another_one(real):
    for sheets in real[1].values():
        check_layout(sheets)


def test_the_sheets_also_fit_when_everything_is_measured(robot):
    robot.data["casters"]["bolt_pattern_m"] = [0.075, 0.045]
    robot.data["frame"]["floor_plate_rear_m"] = 0.230  # the floor plate misses the model: one more open item on the welded plates
    robot.data["casters"]["height_m"] = 0.155
    made, sheets = everything(robot)
    assert any(i.text.startswith("Detrás: la chapa de suelo se midió a 230") for i in made["es"]["welded-plates"].open)
    for both in sheets.values():
        check_layout(both)


def test_every_part_on_a_diagram_is_a_part_or_has_a_place_on_the_floor_plate(real):
    robot = robot_yaml.load()
    data = drawings.build(robot, assembly.load(robot))
    known = {p["id"] for p in data["places"]} | {id for d in data["drawings"] for id in d["shows"]} | {"camera", "lidar_base"}
    assert {part for id in ("wiring-power", "wiring-signals") for part in real[1]["en"][id].parts} <= known


# The translation


def changed(tmp_path, old, new):
    text = (ROOT / words.NAME).read_text()
    assert text.count(old) == 1
    (tmp_path / "hardware/assembly").mkdir(parents=True)
    (tmp_path / words.NAME).write_text(text.replace(old, new))
    return tmp_path


@pytest.mark.parametrize(("old", "new", "message"), [
    ("Longitudes: ±{within}", "Longitudes: ±1", "do not have the same names in braces"),
    ("Adaptador USB-CAN", "Adaptador 2 USB-CAN", "do not have the same numbers"),
    ('"Floor plate": "Chapa de suelo"', '"Floor plate": ""', "no translation of 'Floor plate'"),
    ('  "Lidar shelf": ', '  "Floor plate": ', "appears twice"),
])  # fmt: skip
def test_a_mistake_in_a_translation_is_named(tmp_path, old, new, message):
    with pytest.raises(robot_yaml.SourceError, match=message):
        words.load(changed(tmp_path, old, new))


def test_a_sentence_that_shows_only_later_needs_a_translation_now(tmp_path):
    later = '  "Rear: the floor plate was measured {measured} off the floor; on the tubes, {under} up, it would be {model}.": "Detrás: la chapa de suelo se midió a {measured} del suelo; sobre los tubos, a {under}, quedaría a {model}."\n'
    with pytest.raises(robot_yaml.SourceError, match="no translation of 'Rear: the floor plate"):
        words.check(words.load(changed(tmp_path, later, ""))["es"])


def test_a_translation_that_nothing_uses_stops_the_generator(tmp_path):
    speakers = words.load(changed(tmp_path, '  "Lidar shelf": ', '  "Old sentence": "Frase antigua"\n  "Lidar shelf": '))
    with pytest.raises(robot_yaml.SourceError, match="nothing says 'Old sentence' any more"):
        words.check(speakers["es"])


def test_every_text_of_the_page_with_the_drawings_has_a_translation_that_it_needs(tmp_path):
    assert {"Drawings", "Files", "Do not cut yet", "Tube"} <= words.page_texts() <= words.on_page(words.load()["es"]).keys()
    line = '  "Downloads": "Descargas"\n'
    with pytest.raises(robot_yaml.SourceError, match="no translation of 'Downloads'"):
        words.on_page(words.load(changed(tmp_path, line, ""))["es"])
    (tmp_path / words.NAME).write_text((ROOT / words.NAME).read_text().replace(line, line + '  "Old button": "Botón antiguo"\n'))
    with pytest.raises(robot_yaml.SourceError, match="does not say 'Old button' any more"):
        words.load(tmp_path)


# The PDF files


def test_a_pdf_is_plain_text_without_a_date_and_every_object_is_where_its_table_says(texts):
    for name, text in texts.items():
        if name.endswith(".pdf"):
            assert text.isascii() and "Date" not in text
            start = int(re.search(r"startxref\n(\d+)\n%%EOF\n$", text)[1])
            table = re.findall(r"(\d{10}) 00000 n ", text[start:])
            for id, place in enumerate(table, 1):
                assert text[int(place) :].startswith(f"{id} 0 obj\n"), (name, id)
            for length, stream in re.findall(r"<< /Length (\d+) >>\nstream\n(.*?)\nendstream", text, re.DOTALL):
                assert len(stream) == int(length)


def test_the_pack_for_the_welder_keeps_the_plates_that_wait_behind_a_warning(texts):
    said = [[text for _, _, text, *_ in page.words] for page in pages("en")]
    titles = ["Frame: tubes and cut list", "Inner cross tubes", "Frame: where the plates are welded", "Floor plate", "Lidar shelf", "Camera shelf", "Wheel bracket", "Clamp plate"]
    assert [next(title for title in titles if title in page) for page in said] == titles
    assert not any("Do not cut yet" in page for page in said)  # the wheels and casters are measured: nothing waits
    assert not any("No cortar todavía" in [text for _, _, text, *_ in page.words] for page in pages("es"))
    for name in ("welder-pack.pdf", "welder-pack.es.pdf"):
        assert "/Count 8 " in texts[name]


def pages(lang):
    robot, speakers = robot_yaml.load(), words.load()
    plan = assembly.load(robot)
    return drawings.pack(robot, plan, drawings.sheets(robot, plan, speakers, lang), speakers[lang])


def test_the_warning_is_also_in_the_file_for_the_cutter(texts):
    waiting = {name for name, text in texts.items() if "DO NOT CUT YET / NO CORTAR TODAVIA" in text}
    assert waiting == set()


def test_a_pack_without_a_drawing_that_exists_is_named(tmp_path):
    robot = robot_yaml.load()
    plan = assembly.load(robot)
    plan.data["welder"] = ["frames"]
    with pytest.raises(robot_yaml.SourceError, match="there is no drawing frames"):
        drawings.pack(robot, plan, drawings.sheets(robot, plan), words.ENGLISH)
