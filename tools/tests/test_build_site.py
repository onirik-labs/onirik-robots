"""tools/build_site.py: the folder to upload has both sites with the right headers, and it is not made when a photo is missing."""
import json

import build_site
import pytest
from serve import headers_for, parse_headers

MAIN = "/*\n  X-Frame-Options: DENY\n  Content-Security-Policy: default-src 'none'; script-src 'sha256-landing'\n"
ROBOT = "/robot/*\n  X-Frame-Options: DENY\n  Content-Security-Policy: default-src 'none'; script-src 'self'\n\n# fixed names\n/robot/_astro/*\n  Cache-Control: immutable\n"


def write(root, files):
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)


@pytest.fixture
def folders(tmp_path):
    main = {"index.html": "landing", "404.html": "", "robots.txt": "", "sitemap.xml": "", "llms.txt": "", "favicon.ico": "", "favicon.svg": "", "apple-touch-icon.png": "", "_redirects": "", "_headers": MAIN, "media/a.jpg": "a", "story.html": "SECRET", "scripts/x.py": "SECRET"}
    write(tmp_path / "main", main)
    write(tmp_path / "docs", {"index.html": "robot", "start-here/index.html": "guide", "_astro/a.js": "", "_headers": ROBOT})
    return tmp_path


def test_the_folder_has_both_sites_and_nothing_else(folders):
    out = folders / "out"
    write(out, {"old.html": "from the last time"})
    build_site.assemble(folders / "main", folders / "docs", out)
    found = {str(file.relative_to(out)) for file in out.rglob("*") if file.is_file()}
    assert found == {"index.html", "404.html", "robots.txt", "sitemap.xml", "llms.txt", "favicon.ico", "favicon.svg", "apple-touch-icon.png", "_redirects", "_headers", "media/a.jpg", "robot/index.html", "robot/start-here/index.html", "robot/_astro/a.js"}
    assert "SECRET" not in "".join(file.read_text() for file in out.rglob("*") if file.is_file())


def test_each_page_gets_one_security_policy():
    rules = parse_headers(build_site.joined_headers(MAIN, ROBOT))
    policy = lambda path: dict(headers_for(rules, path))["Content-Security-Policy"]
    assert policy("/") == "default-src 'none'; script-src 'sha256-landing'"
    assert policy("/robot/") == policy("/robot/start-here/today/") == "default-src 'none'; script-src 'self'"
    assert dict(headers_for(rules, "/robot/_astro/a.js"))["Cache-Control"] == "immutable"


def test_the_robot_pages_ask_about_analytics_only_when_the_landing_page_does(folders):
    policy = "/robot/*\n  X-Frame-Options: DENY\n  Content-Security-Policy: default-src 'none'; script-src 'self' 'sha256-a'; img-src 'self' data:; connect-src 'self'\n"
    write(folders / "docs", {"index.html": "<head></head>robot", "_headers": policy})
    out = folders / "out"
    build_site.assemble(folders / "main", folders / "docs", out)
    assert "script src" not in (out / "robot/index.html").read_text() and "google" not in (out / "_headers").read_text()
    write(folders / "main", {"media/analytics.js": ""})
    build_site.assemble(folders / "main", folders / "docs", out)
    assert (out / "robot/index.html").read_text() == '<head><script src="/media/analytics.js" defer></script></head>robot'
    got = dict(headers_for(parse_headers((out / "_headers").read_text()), "/robot/"))["Content-Security-Policy"]
    assert got == ("default-src 'none'; script-src 'self' www.googletagmanager.com 'sha256-a'; img-src 'self' www.googletagmanager.com *.google-analytics.com data:; "
                   "connect-src 'self' www.googletagmanager.com *.google-analytics.com *.google.com")


def test_a_header_line_that_the_host_would_ignore_stops_it():
    with pytest.raises(SystemExit, match="the limit is 2000"):
        build_site.joined_headers(MAIN, ROBOT.replace("'self'", "'self' " + "x" * 2000))


def test_a_missing_photo_is_named(tmp_path):
    steps = {"steps": {"3": [{"file": "here.jpg"}, {"file": "gone.jpg"}]}, "wiring": {"W1": [{"file": "away.jpg"}]}}
    write(tmp_path, {"docs/src/build-photos.json": json.dumps(steps), "docs/src/photos/build/here.jpg": ""})
    write(tmp_path, {"docs/src/photos/build/old.jpg": ""})
    assert build_site.compare_photos(tmp_path) == (["away.jpg", "gone.jpg"], ["old.jpg"])


def test_a_photo_that_no_page_shows_stays_off_the_site(folders):
    write(folders / "docs", {"_astro/old.Ab_1.jpg": "", "_astro/old_two.Cd.jpg": ""})
    build_site.assemble(folders / "main", folders / "docs", folders / "out", ["old.jpg"])
    assert {file.name for file in (folders / "out/robot/_astro").iterdir()} == {"a.js", "old_two.Cd.jpg"}


def test_an_address_for_search_engines_and_agents_that_leads_nowhere_is_found(tmp_path):
    write(tmp_path, {
        "index.html": "", "robot/index.html": "", "robot/a.md": "", "sitemap.xml": "<loc>https://oniriklabs.ai/</loc><loc>https://oniriklabs.ai/robot/gone/</loc>",
        "llms.txt": "- [Robot](https://oniriklabs.ai/robot/): x\n- [A](https://oniriklabs.ai/robot/a.md)\n- [B](https://oniriklabs.ai/robot/b.md) hello@oniriklabs.ai https://github.com/onirik-labs/nav-rs",
    })
    assert build_site.dead_links(tmp_path) == ["llms.txt: /robot/b.md", "sitemap.xml: /robot/gone/"]
