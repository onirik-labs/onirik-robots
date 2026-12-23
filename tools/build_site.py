"""Put the landing page and the site of the robot into one folder, ready to upload: make site.

The build photos are never in git (owner, 2026-12-14), and the pages leave out a photo that is missing, without an error. So the site is built on a
computer that has them, in docs/src/photos/build, and this program stops if one that docs/src/build-photos.json names is not there. `make photos`
gets them from their own repository. It uploads nothing.
"""
import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

from serve import MAIN_FILES, MAIN_FOLDERS, NOT_SERVED, headers_for, parse_headers

ROOT = Path(__file__).resolve().parents[1]
LARGEST, MOST = 25 * 1024 * 1024, 20_000  # bytes for a file, and files: the limits of Cloudflare Pages
MAX_LINE, MAX_RULES = 2000, 100  # of _headers: Cloudflare leaves out what is longer, without an error
ANALYTICS = "media/analytics.js"  # of the landing page: it asks the visitor, and counts visits only after a yes. Without the file, no page changes
GOOGLE = {  # https://developers.google.com/tag-platform/security/guides/csp, without the hosts for advertising; no https://, to stay below MAX_LINE
    "script-src": "www.googletagmanager.com",
    "img-src": "www.googletagmanager.com *.google-analytics.com",
    "connect-src": "www.googletagmanager.com *.google-analytics.com *.google.com",
}


def photos(data) -> set[str]:
    """The files that build-photos.json names."""
    if isinstance(data, list):
        return set().union(*map(photos, data))
    if isinstance(data, dict):
        own = {data["file"]} if isinstance(data.get("file"), str) else set()
        return own.union(*map(photos, data.values()))
    return set()


def compare_photos(root: Path) -> tuple[list[str], list[str]]:
    """The photos that a page names and that are not there, and the ones that are there and that no page names."""
    named = photos(json.loads((root / "docs/src/build-photos.json").read_text(encoding="utf-8")))
    there = {file.name for file in (root / "docs/src/photos/build").glob("*") if file.is_file()}
    return sorted(named - there), sorted(there - named)


def joined_headers(main: str, robot: str) -> str:
    """One _headers file for both. The host joins the values of a header that two rules set, and two joined security policies block the
    scripts of the robot pages. So the rule of /robot/ first takes away what the rule of the landing page has set."""
    names = {name.lower() for rule in parse_headers(main) for name, value in rule.lines if value is not None}
    lines, first = [], True
    for line in robot.splitlines():
        name = line.split(":")[0].strip()
        if first and line.startswith((" ", "\t")) and name.lower() in names:
            lines.append(f"  ! {name}")
        first = first and line.strip() != ""  # only the block of /robot/*, which comes first; the ones below it add to it
        lines.append(line)
    text = main.rstrip("\n") + "\n\n" + "\n".join(lines) + "\n"
    if long := [line for line in text.splitlines() if len(line) > MAX_LINE]:
        raise SystemExit(f"_headers: a line has {len(long[0])} characters, the limit is {MAX_LINE}")
    if sum(line.startswith("/") for line in text.splitlines()) > MAX_RULES:
        raise SystemExit(f"_headers: more than {MAX_RULES} rules")
    for path in ("/robot/", "/robot/start-here/today/"):  # the page gets its own headers, and nothing of the landing page
        want = dict(headers_for(parse_headers(robot), path))
        if (got := dict(headers_for(parse_headers(text), path))) != want:
            raise SystemExit(f"_headers: {path} would get {got} and not {want}")
    return text


def allow_analytics(headers: str) -> str:
    """The security policies of the robot pages, with the hosts of Google Analytics."""
    for name, hosts in GOOGLE.items():
        headers = re.sub(rf"(Content-Security-Policy:.*?; {name} 'self')", rf"\1 {hosts}", headers)
    return headers


def add_analytics(robot: Path):
    """Load the file of the landing page on each page under /robot/ too. The source of the robot pages has no analytics: a copy of it counts nothing."""
    for page in robot.rglob("*.html"):
        text = page.read_text(encoding="utf-8")
        page.write_text(text.replace("</head>", f'<script src="/{ANALYTICS}" defer></script></head>', 1), encoding="utf-8")


def assemble(site: Path, docs: Path, out: Path, unused: list[str] = ()):
    """unused: photos that no page shows. Astro copies every photo of the folder into the build, and these stay off the site."""
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for name in sorted(MAIN_FILES | {"_redirects"}):
        shutil.copy2(site / name, out / name)
    for folder in MAIN_FOLDERS:
        if (site / folder).is_dir():
            shutil.copytree(site / folder, out / folder)
    shutil.rmtree(out / NOT_SERVED, ignore_errors=True)
    if drafts := [str(page.relative_to(out)) for page in (out / "blog").rglob("*.html") if '<p class="draft">' in page.read_text(encoding="utf-8")]:
        raise SystemExit(f"a draft of the blog is in the site: {', '.join(drafts)}. Run scripts/build-blog.py of the main site without --drafts")
    stems = {Path(name).stem for name in unused}  # Astro names a copy <stem>.<hash>.jpg
    skip = lambda folder, names: {n for n in names if (n == "_headers" and Path(folder) == docs) or (Path(folder).name == "_astro" and n.split(".")[0] in stems)}
    shutil.copytree(docs, out / "robot", ignore=skip)
    robot = (docs / "_headers").read_text(encoding="utf-8")
    if (out / ANALYTICS).is_file():
        add_analytics(out / "robot")
        robot = allow_analytics(robot)
    headers = joined_headers((site / "_headers").read_text(encoding="utf-8"), robot)
    (out / "_headers").write_text(headers, encoding="utf-8")
    files = [file for file in out.rglob("*") if file.is_file()]
    if heavy := [str(file.relative_to(out)) for file in files if file.stat().st_size > LARGEST]:
        raise SystemExit(f"larger than 25 MiB, so the host refuses them: {', '.join(heavy)}")
    if len(files) > MOST:
        raise SystemExit(f"{len(files)} files, and the host takes {MOST}")
    return files


def dead_links(out: Path) -> list[str]:
    """The addresses in llms.txt and in the sitemaps that lead to no file. Search engines and AI agents follow them, and nobody else would see it."""
    dead = []
    for text in [file for file in (out / "llms.txt", out / "robot/llms.txt", *out.rglob("sitemap*.xml")) if file.is_file()]:
        for path in re.findall(r"https://oniriklabs\.ai/([^\s<>()#]*)", text.read_text(encoding="utf-8")):
            if not (out / path / "index.html" if path == "" or path.endswith("/") else out / path).is_file():
                dead.append(f"{text.relative_to(out)}: /{path}")
    return sorted(set(dead))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--photos", action="store_true", help="only check that every photo is there")
    parser.add_argument("--site", type=Path, default=Path(os.environ.get("ONIRIK_SITE_DIR") or ROOT.parent / "site"), help="the checkout of the landing page")
    parser.add_argument("--out", type=Path, default=ROOT / "dist-site")
    args = parser.parse_args()
    gone, unused = compare_photos(ROOT)
    if gone:
        sys.exit(f"{len(gone)} photos are not in docs/src/photos/build, and the pages would leave them out (make photos gets them): {', '.join(gone)}")
    if args.photos:
        return
    if not (args.site / "index.html").is_file():
        sys.exit(f"no landing page at {args.site}: set ONIRIK_SITE_DIR to its folder")
    files = assemble(args.site, ROOT / "docs/dist", args.out, unused)
    if dead := dead_links(args.out):
        sys.exit("these addresses lead nowhere: " + ", ".join(dead))
    size = sum(file.stat().st_size for file in files) / 1e6
    print(f"{args.out}: {len(files)} files, {size:.0f} MB, with every photo that a page shows ({len(unused)} others stay off the site). Nothing is uploaded: docs/README.md says how.")


if __name__ == "__main__":
    main()
