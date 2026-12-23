"""Write a pack: one HTML page with its style, script, font, pictures and films beside it. It loads nothing from another address."""
import base64
import html
import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import date
from pathlib import Path

from oniri_gen import ROOT, wiring

from . import checks, findings
from .change import differences

WEB = Path(__file__).parent / "web"
DOCS = ROOT / "docs"
FONTS = {  # family and weight: file
    ("Barlow", 400): "barlow/files/barlow-latin-400-normal.woff2", ("Barlow", 600): "barlow/files/barlow-latin-600-normal.woff2",
    ("Barlow Semi Condensed", 700): "barlow-semi-condensed/files/barlow-semi-condensed-latin-700-normal.woff2",
}  # fmt: skip
TODAY, CHANGED = "Today", "Changed"

STILLS = {
    "corner": "The robot", "side": "From the left", "front": "From the front", "top": "From above", "wheel": "Drive wheel and frame", "strip": "On a strip of 10 mm",
    "hard-stop": "In a hard stop from 1 m/s", "ramp": "On a ramp of 5 %", "hall": "The warehouse of the tests",
}  # fmt: skip
SCANS = {
    "scan-3.0": "Aisle 3.0 m, from above: what the lidar hits", "scan-1.8": "Aisle 1.8 m, from above: what the lidar hits",
    "pallet-3.0": "Aisle 3.0 m: the rays and an empty pallet", "pallet-1.8": "Aisle 1.8 m: the rays and an empty pallet",
}  # fmt: skip
FILMS = {
    "turntable": "All the way around", "drive-and-brake": "Drives off, and brakes at 1 m/s²", "turn": "Drives an arc, then turns on the spot", "strip": "Crosses a strip of 10 mm at 0.3 m/s",
    "ramp-power-off": "On a ramp of 5 % the power goes off", "hard-stop": "A hard stop from 1 m/s, four times slower", "aisle-3.0": "Stops in front of a pallet in the 3.0 m aisle",
    "aisle-1.8": "The same in the 1.8 m aisle, and turns around",
}  # fmt: skip
TEXT = {"today": "The robot as it is described now"}
e = html.escape


def write(folder, change, robots, subjects, shapes, results, fast):
    """Everything goes to a new folder first, so that a stopped run does not leave half a page."""
    folder.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=".making-", dir=folder.parent))
    work.chmod(0o755)
    try:
        view = _assets(work, shapes, results)
        same = len(robots) == 2 and subjects[0] == subjects[1]
        (work / "index.html").write_text(_page(work, change, robots, subjects, results, fast, same, view))
        (work / "pack.json").write_text(json.dumps({"title": change.title if change else TEXT["today"], "reason": change.reason if change else "", "date": date.today().isoformat()}))
        shutil.rmtree(folder, ignore_errors=True)
        os.replace(work, folder)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def index(packs):
    """The list of packs, the newest first."""
    found = []
    for file in packs.glob("*/pack.json"):
        found.append((file.stat().st_mtime, file.parent.name, json.loads(file.read_text())))
    items = "".join(f'<li><h3><a href="{e(name)}/">{e(info["title"])}</a></h3><p>{e(info["reason"] or "No change")}</p><p><small>{e(info["date"])}</small></p></li>' for _, name, info in sorted(found, reverse=True))
    style = next((f"{name}/" for _, name, _ in sorted(found, reverse=True)), "")
    (packs / "index.html").write_text(_frame("Build packs", f'<p class="eyebrow">Onirik V0, on this computer</p><h1>Build packs</h1><ul class="cards">{items}</ul>', style))


def _assets(work, shapes, results):
    """Style, font, script and models. Returns whether there is a 3D view."""
    tokens = (DOCS / "src/styles/tokens.css").read_text()
    (work / "pack.css").write_text(_font(work) + re.sub(r"@import [^;]+;\n", "", tokens) + "\n" + (WEB / "pack.css").read_text())
    tool = DOCS / "node_modules/.bin/rolldown"
    if not tool.exists():
        print("  no 3D view: docs/node_modules is missing; make pack installs it")
        return False
    done = subprocess.run([tool, str(WEB / "pack.ts"), "--file", str(work / "pack.js"), "--format", "iife", "--minify"], cwd=DOCS, capture_output=True, text=True, env=os.environ | {"NODE_ENV": "production"})
    if done.returncode:
        raise RuntimeError(f"rolldown: {done.stderr or done.stdout}")
    names = [TODAY, CHANGED] if len(shapes) == 2 else [TODAY]
    robots = [{"name": name, "model": "data:model/gltf-binary;base64," + base64.b64encode(shape["glb"]).decode()} | {key: shape[key] for key in ("parts", "dimensions", "systems")}
              for name, shape in zip(names, shapes)]  # fmt: skip
    (work / "robots.js").write_text("window.ONIRI_PACK = " + json.dumps(robots, separators=(",", ":")).replace("</", "<\\/") + ";\n")
    return True


def _font(work):
    css = ""
    for (family, weight), path in FONTS.items():
        file = DOCS / "node_modules/@fontsource" / path
        if file.exists():
            shutil.copy(file, work / file.name)
            css += f"@font-face {{ font-family: '{family}'; font-weight: {weight}; font-display: swap; src: url({file.name}) format('woff2'); }}\n"
    return css


def _frame(title, body, style="", scripts=""):
    return f"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<link rel="icon" href="data:,">
<link rel="stylesheet" href="{e(style)}pack.css">
<body>
{body}
{scripts}
</body>
</html>
"""


def _page(work, change, robots, subjects, results, fast, same, view):
    two = len(robots) == 2
    shown = results[-1:] if same else results  # one picture is enough for two robots that the simulation cannot tell apart
    sides = [f"{TODAY} and {CHANGED.lower()}"] if same else [TODAY, CHANGED] if two else [""]
    parts = [("changes", "What changes", _changes(robots))] if two else []
    parts += [
        ("numbers", "Key numbers", _numbers(robots, results)),
        ("loads", "With a load", _loads(subjects, shown, sides)),
        ("limits", "Safety limits", _limits(robots, subjects, shown, sides)),
        ("robot", "3D view", _view(two, view)),
    ]
    if not fast:
        parts += [("pictures", "Pictures", _pictures(work, shown, sides, STILLS)), ("films", "Films", _films(work, shown, sides))]
    parts += [
        ("parts", "Parts and cost", _parts(robots)),
        ("weight", "Weight budget", _budget(robots)),
        ("sensors", "Camera and lidar", _sensors(work, shown, sides, fast)),
        ("more", "Drawings, build guide and wiring", _links(two)),
    ]
    title = change.title if change else TEXT["today"]
    data, day = robots[0].data, date.today().strftime("%-d %B %Y")
    head = f'<p class="eyebrow">{e(data.get("/name"))} {e(data.get("/version").upper())}, revision {e(data.get("/revision"))} · build pack · {day}</p><h1>{e(title)}</h1>'
    head += f'<p class="lead">{e(change.reason)}</p>' if change else '<p class="lead">All numbers, pictures and parts of the robot that the repository describes.</p>'
    if same:
        head += "<p>For the simulation both robots are the same, so each result is shown once.</p>"
    if fast:
        head += "<p>This is the fast version, without pictures and films.</p>"
    head += '<p class="note">These results come from a simulation, not from a real robot. The limits are a start for tests, not a safety case.</p>'
    head += "<nav aria-label='On this page'><ul>" + "".join(f'<li><a href="#{id}">{e(name)}</a></li>' for id, name, _ in parts) + "</ul></nav>"
    body = f"<header>{head}</header>\n<main>" + "\n".join(f'<section aria-labelledby="{id}"><h2 id="{id}">{e(name)}</h2>{content}</section>' for id, name, content in parts) + "</main>"
    scripts = '<script src="robots.js"></script>\n<script src="pack.js"></script>' if view else ""
    return _frame(f"{title} · build pack", body, scripts=scripts)


def _table(head, rows, caption):
    """The cells are text, or _Markup. With today, changed and the difference, a phone shows the label above its numbers."""
    top = "".join(f'<th scope="col">{e(h)}</th>' for h in head)
    body = "".join(row if isinstance(row, str) else "<tr>" + f'<th scope="row">{_text(row[0])}</th>' + "".join(f"<td>{_text(cell)}</td>" for cell in row[1:]) + "</tr>" for row in rows)
    kind = " compare" if head[1:4] == (TODAY, CHANGED, "Difference") else " wide" if len(head) > 4 else ""
    return f'<div class="table{kind}" role="region" tabindex="0" aria-label="{e(caption)}"><table><thead><tr>{top}</tr></thead><tbody>{body}</tbody></table></div>'


class _Markup(str):
    pass


def _text(cell):
    return cell if isinstance(cell, _Markup) else e(str(cell))


def _changes(robots):
    rows = []
    for where, old, new in differences(*(robot.root for robot in robots)):
        rows.append((_Markup(f"<code>{e(where)}</code>"), *("not there" if v is None else json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v for v in (old, new))))
    out = _table(("Value", TODAY, CHANGED), rows, "What changes")
    old, new = ({c.ids: c for c in checks.contacts(robot)} for robot in robots)
    fresh = [c for ids, c in new.items() if ids not in old or c.gap_mm < old[ids].gap_mm - 0.05]
    out += "<h3>Parts that are in the way of each other</h3>"
    if fresh:
        out += '<div class="note">' + _contacts(fresh) + "</div>"
    else:
        out += "<p>The change brings no parts closer together than they were.</p>"
    if rest := [c for ids, c in new.items() if c not in fresh]:
        out += f"<p>Closer than {checks.CLOSE_MM:g} mm, as today:</p>" + _contacts(rest)
    return out + "<p><small>Each part counts as the box around it.</small></p>"


def _contacts(found):
    say = lambda c: f"in the same place by {-c.gap_mm:g} mm" if c.gap_mm < 0 else "they touch" if c.gap_mm == 0 else f"{c.gap_mm:g} mm apart"  # noqa: E731
    return "<ul>" + "".join(f"<li>{e(c.a)} and {e(c.b)}: {say(c)}</li>" for c in found) + "</ul>"


def _numbers(robots, results):
    every = [findings.numbers(checks.totals(robot), result) for robot, result in zip(robots, results)]
    sums = [checks.totals(robot) for robot in robots]
    size = [" x ".join(findings.num(v, 0) for v in s["size_mm"]) + " mm" for s in sums]
    cost = [_cost(s) for s in sums]
    two, rows, group = len(robots) == 2, [], None
    head = ("", TODAY, CHANGED, "Difference") if two else ("", "Value")
    rows.append(("Size: length, width, height", *size, *(["same" if size[0] == size[1] else ""] if two else [])))
    rows.append(("Parts with a price", *cost, *([findings.difference(sums[0]["cost_eur"], sums[1]["cost_eur"], "EUR", 2)] if two else [])))
    for lines in zip(*every):
        name, label, text, value, unit, digits = lines[0]
        if name != group:
            group = name
            rows.append(f'<tr class="group"><th colspan="{len(head)}" scope="colgroup">{e(name)}</th></tr>')
        if not two:
            rows.append((label, text))
            continue
        other = lines[1]
        step = "varies" if unit == findings.RANGE else findings.difference(value, other[3], unit, digits) or ("same" if text == other[2] else "differs")
        moved = step not in ("same", "varies")
        rows.append(f'<tr{" class=moved" if moved else ""}><th scope="row">{e(label)}</th><td class="today">{e(text)}</td><td>{e(other[2])}</td><td{"" if moved else " class=same"}>{e(step)}</td></tr>')
    out = _table(head, rows, "Key numbers")
    return out + "<p><small>The highest load on a wheel is one thousandth of a second long. It changes a lot when the strip lies 0.1 mm farther, so the table shows the range of five places. A difference between two robots means nothing here unless it is large.</small></p>"


def _cost(s):
    left = f", and {s['unpriced']} rows have no price yet" if s["unpriced"] else ""
    return f"{findings.num(s['cost_eur'], 0 if s['cost_eur'] == int(s['cost_eur']) else 2)} EUR{left}"


def _sided(sides, blocks):
    """The same thing for each robot, with its name above it."""
    return "".join((f"<h3>{e(side)}</h3>" if side else "") + block for side, block in zip(sides, blocks))


def _loads(subjects, results, sides):
    blocks = []
    for one, r in zip(subjects[-len(results):], results):  # fmt: skip
        blocks.append(_table(findings.LOAD_HEAD, findings.loads(one, r), "Load on top") + _table(findings.PLACE_HEAD, findings.places(r), "Load in other places"))
    return "<p>In the simulation a block stands on the middle of the top, with its centre 100 mm above the frame. The second table has the same mass in other places.</p>" + _sided(sides, blocks)


def _rules(robot):
    """The rules of hardware/assembly/wiring.yaml for who drives the first robot. They are stricter than the simulation."""
    bold = lambda text: re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", e(text))  # noqa: E731
    rules = wiring.load(robot.data)["safety"]["driving"]
    return '<div class="note"><strong>The driving rules come first.</strong> They are in the wiring guide, for the robot as it is today:<ul>' + "".join(f"<li>{bold(rule)}</li>" for rule in rules) + "</ul></div>"


def _limits(robots, subjects, results, sides):
    every = [findings.limits(one, r) for one, r in zip(subjects[-len(results):], results)]  # fmt: skip
    cards = []
    for same in zip(*every):
        if len(same) == 1 or same[0] == same[1]:
            cards.append(f"<li><h3>{e(same[0][0])}</h3><p>{e(same[0][1])}</p></li>")
        else:
            title = same[0][0] if same[0][0] == same[1][0] else f"{same[1][0]}"
            cards.append(f"<li><h3>{e(title)}</h3>" + "".join(f"<p><strong>{e(side)}:</strong> {e(f'{t}. ' if same[0][0] != same[1][0] else '')}{e(text)}</p>" for side, (t, text) in zip(sides, same)) + "</li>")
    return _rules(robots[0]) + f'<h3>What follows from the simulation</h3><ul class="cards">{"".join(cards)}</ul>'


def _view(two, view):
    if not view:
        return "<p>This pack has no 3D view, because the packages of the site are not installed. Run <code>make pack</code> again with Node.</p>"
    switch = ""
    if two:
        switch = f'<div class="switch" role="group" aria-label="Which robot"><button type="button" data-robot="0" aria-pressed="false">{TODAY}</button><button type="button" data-robot="1" aria-pressed="true">{CHANGED}</button></div>'
    looks = "".join(f'<button type="button" data-look="{look}">{name}</button>' for look, name in (("corner", "Corner"), ("front", "Front"), ("side", "Side"), ("top", "Top")))
    return f"""<div data-explorer data-state="loading">
<div class="view" data-view><div class="frame" data-frame></div><div class="labels" data-labels></div>{switch}
<div class="zoom"><button type="button" data-zoom="1.3" aria-label="Closer">+</button><button type="button" data-zoom="0.77" aria-label="Farther">−</button></div></div>
<div class="controls">{looks}<button type="button" data-dimensions aria-pressed="false">Dimensions</button>
<label class="explode">Take apart <input type="range" min="0" max="100" value="0" data-explode></label></div>
<p role="status" data-says></p>
<div class="part" data-part aria-live="polite">Tap a part to see its size and mass.</div>
<p id="view-help" class="visually-hidden">Drag to turn, pinch or use the wheel with Ctrl to come closer, tap a part to see its facts.</p>
</div>"""


def _media(work, files, side):
    """Copy files of the cache into the pack. Returns their addresses."""
    folder = work / "media" / (re.sub(r"\W+", "-", side.lower()) or "robot")
    folder.mkdir(parents=True, exist_ok=True)
    return [str(Path(shutil.copyfile(file, folder / Path(file).name)).relative_to(work)) for file in files]


def _picture(address, label, size=None):
    wide = f' width="{size[0]}" height="{size[1]}"' if size else ""
    return f'<figure><img src="{e(address)}" alt="{e(label)}" loading="lazy"{wide}><figcaption>{e(label)}</figcaption></figure>'


def _size(file):
    from PIL import Image

    with Image.open(file) as picture:
        return picture.size


def _row(figures):
    return f'<div class="media{" two" if len(figures) == 2 else ""}">{"".join(figures)}</div>'


def _labelled(label, side):
    return f"{side}: {label[0].lower() + label[1:]}" if side else label


def _pictures(work, results, sides, names):
    figures = []
    for name, label in names.items():
        pair = []
        for side, r in zip(sides, results):
            file = r[f"still {name}"][0]
            pair.append(_picture(_media(work, [file], side)[0], _labelled(label, side), _size(file)))
        figures.append(pair)
    return "".join(map(_row, figures)) if len(results) == 2 else _row([one for pair in figures for one in pair])


def _films(work, results, sides):
    from oniri_sim import video

    rows = []
    for name, label in FILMS.items():
        row = []
        for side, r in zip(sides, results):
            address, said = _media(work, r[f"film {name}"], side)[0], _labelled(label, side)
            if address.endswith(".webp"):
                row.append(_picture(address, said))
            else:
                row.append(f'<figure><video src="{e(address)}" controls muted loop playsinline preload="metadata" width="800" height="500" aria-label="{e(said)}"></video><figcaption>{e(said)}</figcaption></figure>')
        rows.append(row)
    body = "".join(map(_row, rows)) if len(results) == 2 else _row([one for row in rows for one in row])
    return body + f"<p><small>Films made with {e('an animated picture, because no encoder works here' if video.encoder() == 'webp' else video.encoder())}.</small></p>"


def _parts(robots):
    lists = [findings.bought(robot) for robot in robots]
    price = lambda line: findings.UNKNOWN if line is None else f"{findings.num(line, 0 if line == int(line) else 2)} EUR"  # noqa: E731
    if len(robots) == 1:
        rows = [(part, qty, price(line)) for part, qty, line in lists[0].values()]
        return _table(("Part", "Quantity", "Price"), rows, "Parts") + f"<p>Together: {e(_cost(checks.totals(robots[0])))}.</p>"
    old, new = lists
    rows = []
    for id in old | new:
        was, now = old.get(id), new.get(id)
        name, texts = (now or was)[0], [f"{one[1]} for {price(one[2])}" if one and one[2] is not None else f"{one[1]}, price {findings.UNKNOWN}" if one else "not there" for one in (was, now)]
        moved = was != now
        known = all(one is None or one[2] is not None for one in (was, now))
        step = ("same" if not moved else findings.difference((was or (0, 0, 0))[2], (now or (0, 0, 0))[2], "EUR", 2) if known else findings.UNKNOWN)
        rows.append(f'<tr{" class=moved" if moved else ""}><th scope="row">{e(name)}</th><td class="today">{e(texts[0])}</td><td>{e(texts[1])}</td><td{"" if moved else " class=same"}>{e(step)}</td></tr>')
    sums = [checks.totals(robot) for robot in robots]
    step = findings.difference(sums[0]["cost_eur"], sums[1]["cost_eur"], "EUR", 2)
    text = f"{TODAY}: {_cost(sums[0])}. {CHANGED}: {_cost(sums[1])}. Difference of the known prices: {'none' if step == 'same' else step}."
    return f"<p>{e(text)}</p>" + _table(("Part", TODAY, CHANGED, "Difference"), rows, "Parts")


def _budget(robots):
    lists = [{id: (name, kg, status) for id, name, kg, status in findings.budget(robot)} for robot in robots]
    kilo = lambda row: findings.num(row[1], 2, "kg") if row else "not there"  # noqa: E731
    total = [findings.num(checks.totals(robot)["mass_kg"], 2, "kg") for robot in robots]
    if len(robots) == 1:
        rows = [(name, f"{findings.num(kg, 2, 'kg')}", status) for name, kg, status in lists[0].values()]
        return _table(("Part", "Mass", "Where the number is from"), [*rows, ("Together", total[0], "")], "Weight budget")
    old, new = lists
    rows = []
    for id in new | old:
        was, now = old.get(id), new.get(id)
        step = findings.difference((was or (0, 0))[1], (now or (0, 0))[1], "kg", 2)
        moved = step != "same"
        rows.append(f'<tr{" class=moved" if moved else ""}><th scope="row">{e((now or was)[0])}</th><td class="today">{kilo(was)}</td><td>{kilo(now)}</td><td{"" if moved else " class=same"}>{e(step)}</td><td>{e((now or was)[2])}</td></tr>')
    rows.append(("Together", *total, findings.difference(*(checks.totals(robot)["mass_kg"] for robot in robots), "kg", 2), ""))
    return _table(("Part", TODAY, CHANGED, "Difference", "Where the number is from"), rows, "Weight budget")


def _sensors(work, results, sides, fast):
    blocks = []
    for side, r in zip(sides, results):
        out = _table(("Lidar", "Result"), findings.lidar(r), "Lidar")
        if not fast:
            out += _row([_picture(_media(work, r[f"still {name}"], side)[0], label, _size(r[f"still {name}"][0])) for name, label in SCANS.items()])
        out += "<h3>A person and a pallet jack in front of it</h3>" + _table(findings.SEEN_HEAD, findings.seen(r), "A person and a pallet jack")
        if not fast:
            figures = []
            for distance in ("far", "middle", "near"):
                files = r[f"seen {distance}"]
                at = findings.num(r[f"obstacles {distance}"]["person_m"], 2, "m")
                figures += [_picture(address, f"{label}, person at {at}", _size(file)) for address, file, label in zip(_media(work, files, side), files, ("Camera", "Distance in the camera picture"))]
            out += _row(figures) + "<p><small>In the distance pictures near is red and far is blue. Dark parts are too close, and black parts too far.</small></p>"
        rows = findings.views(r)
        out += "<h3>The camera in other places</h3>" + _table(findings.VIEW_HEAD, [row for _, row in rows], "The camera in other places")
        if not fast:
            out += _row([_picture(_media(work, r[name], side)[0], f"{row[0]} high, {row[1]} down", _size(r[name][0])) for name, row in rows])
        blocks.append(out)
    return _sided(sides, blocks)


def _links(two):
    note = "<p>They show the robot of the repository, without this change. After <code>make pack-accept</code> and <code>make generate</code> they follow.</p>" if two else ""
    links = (("../../drawings/", "Drawings"), ("../../start-here/build-v0/", "Build guide"), ("../../start-here/wire-v0/", "Wiring"), ("../../start-here/first-power/", "First power"), ("../../", "The robot"))
    return note + "<ul>" + "".join(f'<li><a href="{address}">{name}</a></li>' for address, name in links) + "</ul><p><small>These links work when the page is open in <code>make serve</code>.</small></p>"
