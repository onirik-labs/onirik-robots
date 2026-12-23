"""tools/serve.py: what it serves, what it never serves, and how it stops when the port is taken."""
import http.client
import os
import re
import socket
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest
import serve

HEADERS_MAIN = """/*
  Strict-Transport-Security: max-age=63072000; includeSubDomains
  X-Frame-Options: DENY
  Content-Security-Policy: default-src 'none'
"""
HEADERS_DOCS = """# comment
/robot/*
  Strict-Transport-Security: max-age=63072000
  X-Robots-Tag: noindex
  Content-Security-Policy: default-src 'self'
/robot/files/*
  X-Robots-Tag: nofollow
"""


REDIRECTS = """# comment
/products /#robot 302
/products/ /#robot 302
/old /
/old /second-rule-for-the-same-path
/away https://example.test/ 302
/away2 //example.test/ 302
/away3 /\\example.test/ 302
/any/* / 302
/id/:name /#:name 302
/odd / 200
"""


def write(root: Path, files: dict[str, bytes | str]):
    for name, content in files.items():
        file = root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(content if isinstance(content, bytes) else content.encode())


@pytest.fixture
def folders(tmp_path):
    site, docs = tmp_path / "site", tmp_path / "dist"
    write(site, {
        "index.html": "LANDING", "404.html": "SITE-404", "robots.txt": "Disallow: /", "media/a.mp4": "0123456789", "_headers": HEADERS_MAIN,
        "_redirects": REDIRECTS, "products/index.html": "SECRET", "demo.html": "SECRET", "stealth.html": "SECRET", "story.html": "SECRET",
        "particles.html": "SECRET", "scripts/check-csp.py": "SECRET", ".git/config": "SECRET", "README.md": "SECRET",
    })
    write(docs, {
        "index.html": "ROBOT", "404.html": "DOCS-404", "_headers": HEADERS_DOCS, "cad/index.html": "CAD", "empty/readme.txt": "x",
        "files/robot.glb": b"glTF", "files/v0.step": "ISO-10303", "files/a.stl": "solid", "_astro/x.wasm": b"\0asm", "favicon.svg": "<svg/>",
        "site.json": "{}", ".hidden": "SECRET",
    })
    (tmp_path / "outside.txt").write_text("SECRET")
    (docs / "link.txt").symlink_to(tmp_path / "outside.txt")
    return site, docs


def start(site: Path, docs: Path, packs: Path | None = None):
    box: list = []
    server = ThreadingHTTPServer((serve.HOST, 0), serve.make_handler(serve.Journey(site, docs, packs), lambda: box[0].server_address[1], True))
    box.append(server)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


@pytest.fixture
def server(folders):
    running = start(*folders)
    yield running
    running.shutdown()
    running.server_close()


def get(server, path, method="GET", host=None, span=None):
    port = server.server_address[1]
    conn = http.client.HTTPConnection(serve.HOST, port, timeout=5)
    conn.putrequest(method, path, skip_host=True)
    conn.putheader("Host", host or f"127.0.0.1:{port}")
    if span:
        conn.putheader("Range", span)
    conn.endheaders()
    response = conn.getresponse()
    body = response.read()
    headers = {k.lower(): v for k, v in response.getheaders()}
    conn.close()
    return response.status, headers, body


def test_headers_rules_merge_and_skip_hsts():
    rules = serve.parse_headers(HEADERS_DOCS)
    got = dict(serve.headers_for(rules, "/robot/files/robot.glb"))
    assert got["X-Robots-Tag"] == "noindex, nofollow"
    assert got["Content-Security-Policy"] == "default-src 'self'"
    assert "Strict-Transport-Security" not in got
    assert serve.headers_for(rules, "/products/") == []


def test_headers_wildcards_detach_and_host_rules():
    text = "https://example.test/*\n  A: host rule\n/*\n  A: all\n  B: all\n/x/:id\n  ! B\n  C: one\n"
    rules = serve.parse_headers(text)
    assert serve.headers_for(rules, "/x/7") == [("A", "all"), ("C", "one")]
    assert serve.headers_for(rules, "/x/7/y") == [("A", "all"), ("B", "all")]


@pytest.mark.parametrize("raw", ["/a/../b", "/%2e%2e/x", "/a%2f..%2fb", "/a%00b", "/a\\b", "/%5c..%5cx", "/./x"])
def test_clean_path_refuses(raw):
    assert serve.clean_path(raw) is None


def test_clean_path_decodes_once():
    assert serve.clean_path("/a%20b?x=1") == "/a b"
    assert serve.clean_path("/%252e%252e/x") == "/%2e%2e/x"  # a second decoding would be a way round the check


def test_site_files_and_types(server):
    for path, text in [("/", b"LANDING"), ("/robots.txt", b"Disallow: /"),
                       ("/robot/", b"ROBOT"), ("/robot/cad/", b"CAD")]:
        status, _, body = get(server, path)
        assert (status, body) == (200, text), path
    types = {"/robot/files/robot.glb": "model/gltf-binary", "/robot/files/v0.step": "model/step", "/robot/files/a.stl": "model/stl",
             "/robot/_astro/x.wasm": "application/wasm", "/robot/favicon.svg": "image/svg+xml", "/robot/site.json": "application/json"}
    for path, ctype in types.items():
        assert get(server, path)[1]["content-type"] == ctype, path


def test_a_film_of_the_main_site_can_be_read_in_parts(server):
    status, headers, body = get(server, "/media/a.mp4")
    assert (status, headers["content-type"], headers["accept-ranges"], body) == (200, "video/mp4", "bytes", b"0123456789")
    for span, want, where in [("bytes=0-1", b"01", "0-1"), ("bytes=7-", b"789", "7-9"), ("bytes=-2", b"89", "8-9"), ("bytes=4-99", b"456789", "4-9")]:
        status, headers, body = get(server, "/media/a.mp4", span=span)
        assert (status, body, headers["content-range"]) == (206, want, f"bytes {where}/10"), span
    for span in ("bytes=20-", "bytes=0-1,3-4", "bytes=-", "lines=1-2"):  # a server may answer a range that it does not know with the whole file
        assert get(server, "/media/a.mp4", span=span)[::2] == (200, b"0123456789"), span
    assert get(server, "/media/%2e%2e/demo.html")[0] == get(server, "/media/")[0] == 404


def test_redirects_keep_the_query(server):
    assert get(server, "/robot?config=v0")[0] == 308
    assert get(server, "/robot?config=v0")[1]["location"] == "/robot/?config=v0"
    assert get(server, "/robot/cad?config=v0-mast")[1]["location"] == "/robot/cad/?config=v0-mast"
    assert get(server, "/index.html")[1]["location"] == "/"


def test_the_redirects_of_the_main_site(server):
    for path in ("/products", "/products/"):
        status, headers, body = get(server, path)
        assert (status, headers["location"], body) == (302, "/#robot", b""), path
        assert headers["x-frame-options"] == "DENY"
    assert get(server, "/products/?a=b%20c")[1]["location"] == "/?a=b%20c#robot"  # the query goes before the fragment
    assert get(server, "/old")[0] == 302 and get(server, "/old")[1]["location"] == "/"


def test_redirects_stay_on_this_site_and_are_exact_paths():
    assert serve.parse_redirects(REDIRECTS) == {"/products": (302, "/#robot"), "/products/": (302, "/#robot"), "/old": (302, "/")}


@pytest.mark.parametrize("path", [
    "/demo.html", "/stealth.html", "/story.html", "/particles.html", "/.git/config", "/.git/", "/scripts/check-csp.py", "/scripts/",
    "/README.md", "/_headers", "/_redirects", "/404.html", "/products/index.html", "/products/demo.html", "/away", "/any/x", "/nonexistent",
])
def test_main_site_serves_only_the_allowlist(server, path):
    status, _, body = get(server, path)
    assert status == 404 and body == b"SITE-404"


@pytest.mark.parametrize("path", [
    "/robot/_headers", "/robot/.hidden", "/robot/link.txt", "/robot/empty/", "/robot/empty", "/robot/files/", "/robot/missing/",
    "/robot/../demo.html", "/robot/%2e%2e/demo.html", "/robot/..%2fdemo.html", "/robot/%2e%2e%2f%2e%2e%2foutside.txt",
    "/robot/files/../../outside.txt", "/robot/%5c..%5coutside.txt",
])
def test_robot_never_leaves_its_folder_or_lists(server, path):
    status, _, body = get(server, path)
    assert status in (404, 308), path
    assert b"SECRET" not in body and b"readme.txt" not in body


def test_directory_without_index_is_not_listed(server):
    status, _, body = get(server, "/robot/empty/")
    assert status == 404 and body == b"DOCS-404"


def test_each_site_gets_its_own_headers(server):
    _, main, _ = get(server, "/")
    assert main["content-security-policy"] == "default-src 'none'" and main["x-frame-options"] == "DENY"
    assert "x-robots-tag" not in main
    _, robot, _ = get(server, "/robot/files/robot.glb")
    assert robot["content-security-policy"] == "default-src 'self'" and robot["x-robots-tag"] == "noindex, nofollow"
    assert "x-frame-options" not in robot
    assert "strict-transport-security" not in main and "strict-transport-security" not in robot


def test_404_pages_have_their_site_headers(server):
    status, headers, _ = get(server, "/robot/nothing")
    assert status == 404 and headers["x-robots-tag"] == "noindex"
    status, headers, _ = get(server, "/nothing")
    assert status == 404 and headers["content-security-policy"] == "default-src 'none'"


def test_methods_and_host(server):
    status, headers, body = get(server, "/", method="HEAD")
    assert status == 200 and body == b"" and headers["content-length"] == str(len("LANDING"))
    assert get(server, "/", method="POST")[0] == 405
    assert get(server, "/", host="evil.test")[0] == 421
    assert get(server, "/", host=f"localhost:{server.server_address[1]}")[0] == 200


def test_listens_on_loopback_only(server):
    assert server.server_address[0] == "127.0.0.1"


def test_missing_docs_leaves_the_main_site_working(folders):
    site, docs = folders
    running = start(site, docs / "gone")
    try:
        assert get(running, "/")[2] == b"LANDING" and get(running, "/products/")[0] == 302
        status, _, body = get(running, "/robot/")
        assert status == 503 and b"make docs" in body
        assert get(running, "/robot/cad/")[0] == 503
        assert get(running, "/robot")[0] == 308
    finally:
        running.shutdown()
        running.server_close()


def test_missing_site_leaves_the_robot_working(folders):
    site, docs = folders
    running = start(site / "gone", docs)
    try:
        assert get(running, "/robot/")[2] == b"ROBOT"
        status, _, body = get(running, "/")
        assert status == 503 and b"--site" in body and b"ONIRIK_SITE_DIR" in body
        assert get(running, "/products/")[0] == 503
    finally:
        running.shutdown()
        running.server_close()


def test_build_packs_have_their_own_folder_and_policy(folders, tmp_path):
    packs = tmp_path / "packs"
    running = start(*folders, packs)
    try:
        status, _, body = get(running, "/robot/packs/")
        assert status == 404 and b"make pack" in body
        write(packs, {"index.html": "PACKS", "today/index.html": "TODAY", "today/media/a.webm": "0123456789", ".cache/x/result.json": "SECRET"})
        status, headers, body = get(running, "/robot/packs/today/")
        assert (status, body, headers["x-content-type-options"]) == (200, b"TODAY", "nosniff")
        assert "default-src 'none'" in headers["content-security-policy"] and "http" not in headers["content-security-policy"]
        assert get(running, "/robot/packs")[1]["location"] == "/robot/packs/"
        assert get(running, "/robot/packs/today")[1]["location"] == "/robot/packs/today/"
        assert get(running, "/robot/packs/today/media/a.webm", span="bytes=2-3")[::2] == (206, b"23")
        assert get(running, "/robot/packs/.cache/x/result.json")[0] == 404
        assert get(running, "/robot/")[2] == b"ROBOT"
    finally:
        running.shutdown()
        running.server_close()


def test_a_taken_port_is_reported_and_left_alone(folders, capsys):
    site, docs = folders
    holder = socket.socket()
    holder.bind((serve.HOST, 0))
    holder.listen()
    port = holder.getsockname()[1]
    try:
        assert serve.main(["--port", str(port), "--site", str(site), "--docs", str(docs)]) == 1
        err = capsys.readouterr().err
        assert f"Port {port}" in err and "already in use" in err
        probe = socket.create_connection((serve.HOST, port), timeout=2)
        probe.close()
    finally:
        holder.close()


@pytest.mark.parametrize("port", ["99999", "65536", "-1", "http"])
def test_a_port_that_cannot_exist_is_refused_in_one_line(port, capsys):
    with pytest.raises(SystemExit) as stop:
        serve.main(["--port", port])
    assert stop.value.code == 2
    err = capsys.readouterr().err
    assert port in err and "Traceback" not in err


def test_default_site_folder_is_beside_the_repository(monkeypatch):
    monkeypatch.delenv("ONIRIK_SITE_DIR", raising=False)
    assert "/home/" not in Path(serve.__file__).read_text()
    assert Path(serve.parse_args([]).site) == serve.ROOT.parent / "site"
    assert serve.parse_args([]).port == 8140


def test_allowlist_is_what_the_main_site_deploys():
    site = Path(os.environ.get("ONIRIK_SITE_DIR") or serve.ROOT.parent / "site").expanduser()
    workflow = site / ".github" / "workflows" / "deploy.yml"
    if not workflow.is_file():
        pytest.skip(f"no main site checkout at {site}: set ONIRIK_SITE_DIR to compare the allowlist with its deploy.yml")
    text = workflow.read_text()
    block = text[text.index("- name: Build"):text.index("- name: Deploy public site")]
    deployed = set()
    for line in block.splitlines():
        match = re.match(r"\s*cp (?:-r )?(.+) dist/site/(\S*)$", line)
        if match:
            deployed |= {match.group(2) + Path(name).name for name in match.group(1).split()}
    deployed -= {"_headers", "_redirects"}  # the host reads them as configuration and does not serve them
    assert deployed == serve.MAIN_FILES | {folder.rstrip("/") for folder in serve.MAIN_FOLDERS}
