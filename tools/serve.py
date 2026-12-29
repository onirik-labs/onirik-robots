#!/usr/bin/env python3
"""Serve the whole visitor journey on this machine: make serve, then http://127.0.0.1:8140.

    /        main site: index.html          (folder: --site, $ONIRIK_SITE_DIR, or site beside this repository)
    /robot/  this repository's docs/dist    (folder: --docs)
    /robot/packs/  what make pack wrote     (folder: --packs; only here, never on the public site)

Each site is served with the headers of its own _headers file, so a Content-Security-Policy mistake shows here and not after a deploy.
The simple rules in the _redirects file of the main site work too: /products/, an old address, leads to the robot on the landing page.
Of the main site only the files that its deploy copies are served. Standard library only; it listens on 127.0.0.1 and nowhere else.
If the port is taken it says so and stops. It never stops another program.
"""
import argparse
import errno
import html
import os
import re
import shutil
import sys
from dataclasses import dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
HOST = "127.0.0.1"
DEFAULT_PORT = 8140
ROBOT = "/robot"
PACKS = f"{ROBOT}/packs"
# A pack is a page with its files beside it. The 3D model in it is a data: address, which the browser counts as a connection
PACK_HEADERS = (
    ("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; font-src 'self'; media-src 'self'; "
                                "connect-src 'self' data: blob:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"),
    ("X-Content-Type-Options", "nosniff"),
    ("Referrer-Policy", "no-referrer"),
)

# The files that deploy.yml of the main site copies to dist/site. Nothing else of that folder is served: not the demo,
# not the design explorations (story, particles, stealth), not scripts, not .git. _headers and _redirects are read
# here, never sent: the host takes them as its own configuration and does not serve them either. A test compares this list with deploy.yml.
MAIN_FILES = frozenset({"index.html", "404.html", "robots.txt", "sitemap.xml", "llms.txt", "favicon.ico", "favicon.svg", "apple-touch-icon.png"})
MAIN_FOLDERS = ("media/", "blog/", "ovidian/")  # the pictures and films of the landing page, the blog, and the page of the simulator Ovidian
NOT_SERVED = "blog/posts/"  # what the posts are made from

TYPES = {
    ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8", ".json": "application/json", ".map": "application/json",
    ".txt": "text/plain; charset=utf-8", ".md": "text/markdown; charset=utf-8", ".csv": "text/csv; charset=utf-8", ".xml": "application/xml",
    ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
    ".mp4": "video/mp4", ".webm": "video/webm", ".webp": "image/webp", ".avif": "image/avif", ".ico": "image/x-icon", ".woff2": "font/woff2", ".woff": "font/woff",
    ".ttf": "font/ttf", ".wasm": "application/wasm", ".glb": "model/gltf-binary", ".gltf": "model/gltf+json",
    ".pdf": "application/pdf", ".dxf": "image/vnd.dxf", ".step": "model/step", ".stp": "model/step", ".stl": "model/stl", ".webmanifest": "application/manifest+json",
}

# Browsers ignore HSTS sent over plain http (RFC 6797 section 8.1), but a server must not rely on that: with includeSubDomains it would
# be one slip away from pinning https on a name that this machine then cannot serve, and the header means nothing on http.
# So it is dropped here. It is the only header of _headers that is not passed on.
NOT_LOCAL = {"strict-transport-security"}


@dataclass(frozen=True)
class Rule:
    pattern: re.Pattern
    lines: tuple  # (name, value) to set, or (name, None) to remove


def parse_headers(text: str) -> list[Rule]:
    """The _headers format of Cloudflare Pages: a path on a line of its own, then indented `Name: value` lines. `*` and `:name` are wildcards."""
    rules: list[tuple[str, list]] = []
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if not raw[0].isspace():
            rules.append((raw.strip(), []))
        elif rules:
            line = raw.strip()
            if line.startswith("!"):
                rules[-1][1].append((line[1:].strip(), None))
            elif ":" in line:
                name, _, value = line.partition(":")
                rules[-1][1].append((name.strip(), value.strip()))
    out = []
    for path, lines in rules:
        if not path.startswith("/"):
            continue  # a rule for a host name, which has no meaning on 127.0.0.1
        parts = re.split(r"(\*|:[A-Za-z]\w*)", path)
        regex = "".join(".*" if p == "*" else "[^/]+" if p.startswith(":") and len(p) > 1 else re.escape(p) for p in parts)
        out.append(Rule(re.compile(regex + r"\Z", re.S), tuple(lines)))
    return out


def headers_for(rules: list[Rule], path: str) -> list[tuple[str, str]]:
    """Every matching rule applies; a name that two rules set gets both values, joined by a comma, as on the host."""
    merged: dict[str, tuple[str, list[str]]] = {}
    for rule in rules:
        if not rule.pattern.match(path):
            continue
        for name, value in rule.lines:
            key = name.lower()
            if value is None:
                merged.pop(key, None)
            elif key in merged:
                merged[key][1].append(value)
            else:
                merged[key] = (name, [value])
    return [(name, ", ".join(values)) for key, (name, values) in merged.items() if key not in NOT_LOCAL]


def parse_redirects(text: str) -> dict[str, tuple[int, str]]:
    """The _redirects format of Cloudflare Pages, `source destination [code]`, for exact paths that lead to a page of the same site. The
    first rule for a path counts. A line with a wildcard, a placeholder or another host is left out: the main site does not need them."""
    out: dict[str, tuple[int, str]] = {}
    for raw in text.splitlines():
        words = raw.split()
        if not 2 <= len(words) <= 3 or words[0].startswith("#"):
            continue
        source, target, code = words[0], words[1], words[2] if len(words) == 3 else "302"
        plain = source.startswith("/") and target.startswith("/") and not target.startswith(("//", "/\\")) and not re.search(r"\*|:[A-Za-z]", source + target)
        if plain and code in ("301", "302", "303", "307", "308"):
            out.setdefault(source, (int(code), target))
    return out


def clean_path(raw: str) -> str | None:
    """The path of a request, decoded once, or None if it must not be served: a NUL, a backslash, or a dot segment."""
    path = unquote(urlsplit(raw).path)
    if not path.startswith("/") or "\x00" in path or "\\" in path:
        return None
    if any(seg in (".", "..") for seg in path.split("/")):
        return None
    return path


@dataclass(frozen=True)
class Reply:
    status: int
    file: Path | None = None
    location: str | None = None
    page: str | None = None  # a short page that this server writes itself
    rules: str = "main"      # whose _headers apply: "main" or "robot"; "packs" has PACK_HEADERS


def inside(root: Path, rel: str) -> Path | None:
    """The file at rel under root, or None if it is missing, not a file, hidden, or reached through a link that leaves root."""
    if any(seg.startswith(".") for seg in rel.split("/")):
        return None
    target = root / rel
    if not target.is_file() or not target.resolve().is_relative_to(root.resolve()):
        return None
    return target


def byte_range(header: str | None, size: int) -> tuple[int, int] | None:
    """The first and the last byte of a `Range: bytes=` header with one range, or None to send the whole file. Safari plays no film without it."""
    found = re.fullmatch(r"bytes=(\d*)-(\d*)", (header or "").strip())
    if not found or found.groups() == ("", ""):
        return None
    first, last = found.groups()
    if first == "":  # the last n bytes
        start, end = max(size - int(last), 0), size - 1
    else:
        start, end = int(first), min(int(last), size - 1) if last else size - 1
    return (start, end) if start <= end else None


def missing_page(what: str, fix: str) -> str:
    return (f'<!doctype html><meta charset="utf-8"><title>{html.escape(what)}</title>'
            f'<body style="font:16px/1.5 system-ui;max-width:36rem;margin:3rem auto;padding:0 1rem">'
            f"<h1>{html.escape(what)}</h1><p>{fix}</p>")


class Journey:
    def __init__(self, site: Path, docs: Path, packs: Path | None = None):
        self.site, self.docs, self.packs = site, docs, packs

    def route(self, path: str) -> Reply:
        if path == ROBOT:
            return Reply(308, location=ROBOT + "/", rules="robot")
        if self.packs and (path == PACKS or path.startswith(PACKS + "/")):
            return self.pack(path[len(PACKS) + 1:]) if path != PACKS else Reply(308, location=PACKS + "/", rules="packs")
        if path.startswith(ROBOT + "/"):
            return self.robot(path[len(ROBOT) + 1:])
        return self.main(path)

    def main(self, path: str) -> Reply:
        if not (self.site / "index.html").is_file():
            fix = (f"The main site folder <code>{html.escape(str(self.site))}</code> has no <code>index.html</code>. "
                   "Pass <code>--site &lt;folder&gt;</code> or set <code>ONIRIK_SITE_DIR</code>. "
                   f'The robot pages still work at <a href="{ROBOT}/">{ROBOT}/</a>.')
            return Reply(503, page=missing_page("Main site not found", fix))
        redirects = self.site / "_redirects"  # these come before the files, as on the host
        if redirects.is_file() and (found := parse_redirects(redirects.read_text(encoding="utf-8")).get(path)):
            return Reply(found[0], location=found[1])
        rel = path[1:]
        if rel == "index.html":  # the host sends it to the folder
            return Reply(308, location="/")
        if rel == "" or rel.endswith("/"):  # a folder of the blog, or the landing page
            rel += "index.html"
        found = inside(self.site, rel) if rel in MAIN_FILES - {"404.html"} or rel.startswith(MAIN_FOLDERS) and not rel.startswith(NOT_SERVED) else None  # 404.html is the body of a miss, not a page
        return Reply(200, file=found) if found else self.not_found_main()

    def not_found_main(self) -> Reply:
        page = inside(self.site, "404.html")
        return Reply(404, file=page) if page else Reply(404, page=missing_page("Not found", "No such page."))

    def robot(self, rel: str) -> Reply:
        if not (self.docs / "index.html").is_file():
            fix = (f"The robot pages are built into <code>{html.escape(str(self.docs))}</code>, and that folder is missing. "
                   "Run <code>make docs</code> in the robot repository, then reload.")
            return Reply(503, page=missing_page("Robot pages not built", fix), rules="robot")
        if rel == "" or rel.endswith("/"):
            rel += "index.html"
        elif (self.docs / rel).is_dir() and (self.docs / rel / "index.html").is_file():
            return Reply(308, location=f"{ROBOT}/{rel}/", rules="robot")
        if rel == "_headers":  # the host's own configuration, never a page
            return self.not_found_robot()
        found = inside(self.docs, rel)
        return Reply(200, file=found, rules="robot") if found else self.not_found_robot()

    def pack(self, rel: str) -> Reply:
        if not (self.packs / "index.html").is_file():
            return Reply(404, page=missing_page("No build pack yet", "Run <code>make pack</code> in the robot repository, then reload."), rules="packs")
        if rel and not rel.endswith("/") and (self.packs / rel).is_dir() and inside(self.packs, f"{rel}/index.html"):
            return Reply(308, location=f"{PACKS}/{rel}/", rules="packs")
        found = inside(self.packs, rel + "index.html" if rel == "" or rel.endswith("/") else rel)
        return Reply(200, file=found, rules="packs") if found else Reply(404, page=missing_page("Not found", f'No such page. <a href="{PACKS}/">All build packs</a>'), rules="packs")

    def not_found_robot(self) -> Reply:
        page = inside(self.docs, "404.html")
        return Reply(404, file=page, rules="robot") if page else Reply(404, page=missing_page("Not found", "No such page."), rules="robot")


class Server(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        """A browser that has enough of a film closes the connection. That is no error."""
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


def make_handler(journey: Journey, port_of: callable, quiet: bool):
    cache: dict[Path, tuple[int, list[Rule]]] = {}

    def rules(which: str) -> list[Rule]:
        file = (journey.site if which == "main" else journey.docs) / "_headers"
        try:
            stamp = file.stat().st_mtime_ns
        except OSError:
            return []
        if cache.get(file, (None,))[0] != stamp:
            cache[file] = (stamp, parse_headers(file.read_text(encoding="utf-8")))
        return cache[file][1]

    class Handler(BaseHTTPRequestHandler):
        server_version = "onirik-serve"
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):
            if not quiet:
                sys.stderr.write("%s\n" % (fmt % args))

        def send_plain(self, status: int, text: str):
            body = text.encode()
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def handle_one(self):
            # A page on another host name could point it at this port (DNS rebinding) and read what is served: answer only our own names.
            host = (self.headers.get("Host") or "").lower()
            if host not in (f"127.0.0.1:{port_of()}", f"localhost:{port_of()}"):
                return self.send_plain(HTTPStatus.MISDIRECTED_REQUEST, "This server answers only to 127.0.0.1 and localhost.")
            path = clean_path(self.path)
            if path is None:
                return self.send_plain(HTTPStatus.NOT_FOUND, "Not found")
            reply = journey.route(path)
            body, size = None, 0
            if reply.page is not None:
                body = reply.page.encode()
                size = len(body)
                ctype = TYPES[".html"]
            elif reply.file is not None:
                size = reply.file.stat().st_size
                ctype = TYPES.get(reply.file.suffix.lower(), "application/octet-stream")
            part = byte_range(self.headers.get("Range"), size) if reply.file is not None and reply.status == 200 else None
            self.send_response(206 if part else reply.status)
            sent = set()
            for name, value in PACK_HEADERS if reply.rules == "packs" else headers_for(rules(reply.rules), path):
                self.send_header(name, value)
                sent.add(name.lower())
            if reply.page is not None and "x-content-type-options" not in sent:
                self.send_header("X-Content-Type-Options", "nosniff")
            if "cache-control" not in sent:
                self.send_header("Cache-Control", "no-cache")  # a rebuilt page must show at once
            if reply.location is not None:
                query, (target, _, fragment) = urlsplit(self.path).query, reply.location.partition("#")
                self.send_header("Location", quote(target) + ("?" + query if query else "") + ("#" + quote(fragment) if fragment else ""))
                self.send_header("Content-Length", "0")
                return self.end_headers()
            self.send_header("Content-Type", ctype)
            if part:
                self.send_header("Content-Range", f"bytes {part[0]}-{part[1]}/{size}")
                size = part[1] - part[0] + 1
            if reply.file is not None:
                self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(size))
            self.end_headers()
            if self.command == "HEAD":
                return
            if body is not None:
                self.wfile.write(body)
            else:
                with reply.file.open("rb") as source:
                    if part:
                        source.seek(part[0])
                        self.wfile.write(source.read(size))
                    else:
                        shutil.copyfileobj(source, self.wfile)

        def do_GET(self):
            self.handle_one()

        do_HEAD = do_GET

        def do_other(self):
            self.send_response(HTTPStatus.METHOD_NOT_ALLOWED)
            self.send_header("Allow", "GET, HEAD")
            self.send_header("Content-Length", "0")
            self.send_header("Connection", "close")
            self.end_headers()

        do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = do_other

    return Handler


def port(text: str) -> int:
    number = int(text)
    if not 0 <= number <= 65535:
        raise argparse.ArgumentTypeError(f"{number} is not a port: it must be a number from 0 to 65535")
    return number


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Serve the Onirik landing page and the robot pages on 127.0.0.1.")
    parser.add_argument("--port", type=port, default=DEFAULT_PORT, help=f"default {DEFAULT_PORT}; 0 takes a free port")
    parser.add_argument("--site", default=os.environ.get("ONIRIK_SITE_DIR") or str(ROOT.parent / "site"),
                        help="folder of the main site (default: $ONIRIK_SITE_DIR, else the folder site beside this repository)")
    parser.add_argument("--docs", default=str(ROOT / "docs" / "dist"), help="the built robot pages (default: docs/dist)")
    parser.add_argument("--packs", default=str(ROOT / "packs"), help="the build packs of make pack (default: packs)")
    parser.add_argument("--quiet", action="store_true", help="do not log requests")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    site, docs, packs = Path(args.site).expanduser(), Path(args.docs).expanduser(), Path(args.packs).expanduser()
    journey = Journey(site, docs, packs)
    box: list = []
    try:
        server = Server((HOST, args.port), make_handler(journey, lambda: box[0].server_address[1], args.quiet))
    except OSError as error:
        if error.errno == errno.EADDRINUSE:
            print(f"Port {args.port} on {HOST} is already in use, so nothing was started. Another program holds it, and this server "
                  "does not stop other programs. Stop it yourself, or pass --port <free port>.", file=sys.stderr)
        else:
            print(f"Cannot listen on {HOST}:{args.port}: {error}", file=sys.stderr)
        return 1
    box.append(server)
    server.daemon_threads = True
    port = server.server_address[1]
    print(f"Serving the journey at http://{HOST}:{port}/", flush=True)
    for label, folder, ready in (("/", site, (site / "index.html").is_file()), (f"{ROBOT}/", docs, (docs / "index.html").is_file())):
        print(f"  {label:<8} {folder}" + ("" if ready else "   (missing)"), flush=True)
    if (packs / "index.html").is_file():
        print(f"  Build packs: http://{HOST}:{port}{PACKS}/", flush=True)
    if not (docs / "index.html").is_file():
        print("  Run `make docs` to build the robot pages.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.", flush=True)
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
