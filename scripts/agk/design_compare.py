# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""agk design compare: match or drift of each built screen against its signed-off version.

Usage:
    python3 design_compare.py --version v<n> --screens "<screen>/<state>, ..." [--root DIR]

Kit-only (never installed), run by the builder of a UI build before it marks its pull request
ready (SPEC-0037 rule 11, brief #461); `proof.py`, the CI proof job and `check_pr_body.py` do not
run or read it (`Q-S0037-11`). `--screens` takes the brief's `Screens:` pairs: `<screen>/*` is
every state of the screen, and a bare `*` every page of the version. For each pair it runs the
`render` command of `[design]` (read through `common.config_source`; split into words, no shell,
run in the root) with `AGK_DESIGN_SCREEN`, `AGK_DESIGN_STATE` and `AGK_DESIGN_OUT` set, reads
`<out>/<screen>--<state>.html` and compares it with the frozen page of
`docs/design/prototype/<version>/`: the structure (the landmarks, the heading outline, the controls
with their labels and the text of the links in order; the prototype's own state bar, demo bar,
link to `index.html` and runtime are left out), the tokens used (the standard's custom properties
referenced by `var()` in the page and in the stylesheets it links in its folder, except the
version's copy of the standard, `standard.css`, whose own references are not the page's) and, with a
headless browser (`design_render.py`), the share of differing pixels at each breakpoint and mode
against `pixel_tolerance` (default 0.01).

It prints one line per screen and state, `<screen>/<state> match` or
`<screen>/<state> drift: structure, tokens, pixels` (the kinds found), ending `; pixels: not run`
without a browser, and exits 0 on drift: it fails nothing. It exits 1 only on a usage error, an
unset or failing `render`, a bad `pixel_tolerance`, a version without a `design` row in
`docs/design/signoffs.md` or a pair the version has no page for, naming the setting or the rule
and never a value. It writes nothing into the project; no network (the browser runs offline).

An imported version `i<n>` (amendment 161 item 5, brief #1063): `--version i<n>` takes the pairs
that `docs/design/imported/i<n>/map.md` covers (a bare `*` is every one), and compares each built
screen with its mapped file; the structure and token comparisons do not apply. For a page (an HTML
file) it compares the visible text in order (the text of the body without scripts, styles,
templates and `hidden` elements) and, with a headless browser, the pixels at 1440 px in light mode
within `pixel_tolerance`; for a picture page, the pixels only: an image at its own width and height
(1440 by 800 px when its header gives none), a PDF page rendered at 1440 px wide by `pdftoppm`
(`pixels: not run` without it). A line reads `<screen>/<state> match`, `drift: pixels, text` (the
kinds found) or, for a picture page without a browser, `<screen>/<state> pixels: not run`, never
`match` for pixels it did not compare. The imported page is opened only here, through `FilesServer`:
a loopback server that the browser sends every request to (`--proxy-server`, the loopback
included) and that serves only the files under `docs/design/imported/i<n>/files/`, refusing every
other request, so a page with an external reference renders without it. Only that call escapes
the offline rule, for 127.0.0.1 alone (`design_render.proxied`); every other call runs with
`design.OFFLINE`, no proxy. A shot of a page the server never served is refused (exit 1, rule 11,
whatever `pixel_tolerance`), and a page whose references `external.txt` lists ends its line
`; external: <n> not loaded (<path of external.txt>)` (brief #1828, ADR-0762). No check and no
workflow runs this script.

In a project whose work type is `mobile` (`playbook_format.declaration`, as the prototype reads it;
amendment 264, brief #2202, ADR-0914), an imported page and the built screen are each shot inside
the phone frame (`design_render.phone_wrapper`, written to the temporary folder) at every size of
`design_standard.sizes("mobile")` in light mode and compared per size, the line ending
`; sizes: <w>x<h>, ...` for the sizes that drifted; the visible text is compared once. A picture
page whose size is a phone size times a whole scale of 1 to 4 is compared with the built screen
shot in the frame, without a bezel, at that size and `--force-device-scale-factor` (a shot that
comes back at another size reads `pixels: not run`); any other picture and a PDF page as above.
"""

from __future__ import annotations

import mimetypes
import os
import re
import shlex
import shutil
import struct
import subprocess  # nosec B404 - a fixed argument list, no shell
import sys
import tempfile
import threading
import urllib.parse
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import cast

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import check_brief
import design
import design_import
import design_render
import design_signoff
import design_standard
import playbook_format
from common import CheckError, config_source

KIT = Path(__file__).resolve().parents[2]
STANDARD = KIT / "kit" / "templates" / "design-standard.css"
STANDARD_COPY = "standard.css"  # the kit's standard as `design.py prototype` copies it
USAGE = (
    'usage: design_compare.py --version v<n>|i<n> --screens "<screen>/<state>, ..." [--root DIR]'
)
FLAGS = ("--version", "--screens", "--root")
DEFAULT_TOLERANCE = 0.01
DECLARED = re.compile(r"(--[a-zA-Z0-9-]+)\s*:")
USED = re.compile(r"var\(\s*(--[a-zA-Z0-9-]+)")
LANDMARKS = {"header", "nav", "main", "aside", "footer", "form", "search"}
CONTROLS = {"input", "select", "textarea", "button"}
HEADINGS = {f"h{n}": n for n in range(1, 7)}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "wbr"}
NOT_SIGNED = f"rule 11: the version has no design row in {design_signoff.SIGNOFFS}"
NO_RENDER = "rule 11: render in [design] of agk.toml is not set"
RENDER_FAILED = "rule 11: the render command of [design] (setting: render) wrote no page"
BAD_TOLERANCE = "rule 11: pixel_tolerance in [design] of agk.toml is not a share from 0 to 1"
UNREADABLE = "rule 11: agk.toml cannot be read (setting: [design])"
IMPORTED_DIR = "docs/design/imported"
HOST = "agk-imported.invalid"  # the name the imported files are served under; never resolved
IMPORTED_WIDTH = 1440
SCALES = (1, 2, 3, 4)  # the whole device scales a phone screenshot is matched at (brief #2202)
PAGE_FILES = (".html", ".htm")
PDF_PAGE = re.compile(r"^(?P<file>.+\.pdf)#page=(?P<page>[1-9]\d*)$", re.IGNORECASE)
HIDDEN = {"head", "script", "style", "template", "noscript"}
NOT_SERVED = "rule 11: the headless browser did not open the imported page through the files server"
GONE = (BrokenPipeError, ConnectionResetError)  # the browser left before the answer: nothing to say


class UsageError(Exception):
    """Options the command does not take."""


def _words(text: str) -> str:
    return " ".join(text.split())


class Outline(HTMLParser):
    """The structure of a page, with the prototype's own parts left out."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.items: list[tuple] = []
        self.stylesheets: list[str] = []
        self.css: list[str] = []
        self.skip = 0  # depth inside a prototype-only element
        self.stack: list[str] = []
        self.text: list[list[str]] = []  # open text collectors (headings, links, buttons, labels)
        self.labels: dict[str, str] = {}
        self.pending: list[tuple] = []  # controls waiting for their `label for`
        self.in_style = False

    def _prototype_only(self, tag: str, attrs: dict[str, str | None]) -> bool:
        return (
            attrs.get("id") == "states"
            or "data-demo" in attrs
            or tag == "script"
            or (tag == "a" and attrs.get("href") == "index.html")
        )

    def handle_starttag(self, tag: str, attr_list: list) -> None:
        attrs = {k: v for k, v in attr_list}
        if tag == "style":
            self.in_style = True
        if tag == "link" and "stylesheet" in (attrs.get("rel") or "").split():
            self.stylesheets.append(attrs.get("href") or "")
        if attrs.get("style"):
            self.css.append(attrs["style"] or "")
        if self.skip or self._prototype_only(tag, attrs):
            if tag not in VOID:
                self.skip += 1
            return
        if tag in VOID:
            self._element(tag, attrs, closed=True)
            return
        self.stack.append(tag)
        self._element(tag, attrs, closed=False)

    def _element(self, tag: str, attrs: dict[str, str | None], closed: bool) -> None:
        role = attrs.get("role")
        if tag in LANDMARKS or role:
            self.items.append(("landmark", role or tag, attrs.get("aria-label") or ""))
        if tag in HEADINGS or tag == "a" or tag == "button" or tag == "label":
            self.text.append([])
        if tag == "label":
            self._label_for = attrs.get("for") or ""
        if tag in CONTROLS and tag != "button":
            self.pending.append(
                (tag, attrs.get("type") or "", attrs.get("aria-label") or "", attrs.get("id") or "")
            )
            self.items.append(("control", len(self.pending) - 1))

    def handle_endtag(self, tag: str) -> None:
        if tag == "style":
            self.in_style = False
        if self.skip:
            if tag not in VOID:
                self.skip -= 1
            return
        if tag not in self.stack:
            return
        while self.stack and self.stack.pop() != tag:
            pass
        if tag in HEADINGS or tag in ("a", "button", "label"):
            text = _words(" ".join(self.text.pop())) if self.text else ""
            if tag in HEADINGS:
                self.items.append(("heading", HEADINGS[tag], text))
            elif tag == "a":
                self.items.append(("link", text))
            elif tag == "button":
                self.items.append(("button", text))
            elif getattr(self, "_label_for", ""):
                self.labels[self._label_for] = text

    def handle_data(self, data: str) -> None:
        if self.in_style:
            self.css.append(data)
            return
        if self.skip:
            return
        for collector in self.text:
            collector.append(data)

    def structure(self) -> list[tuple]:
        out = []
        for item in self.items:
            if item[0] == "control":
                tag, kind, aria, ident = self.pending[item[1]]
                out.append(("control", tag, kind, aria or self.labels.get(ident, "")))
            else:
                out.append(item)
        return out


def standard_tokens() -> set[str]:
    return set(DECLARED.findall(STANDARD.read_text(encoding="utf-8")))


def read_page(path: Path) -> tuple[list[tuple], set[str]]:
    """(the structure, the standard's tokens used) of a page and its own linked stylesheets."""
    parser = Outline()
    parser.feed(path.read_text(encoding="utf-8"))
    parser.close()
    css = list(parser.css)
    folder = path.parent.resolve()
    for href in parser.stylesheets:
        sheet = (folder / href).resolve()
        if sheet.is_file() and sheet.parent == folder and sheet.name != STANDARD_COPY:
            css.append(sheet.read_text(encoding="utf-8"))
    used = set(USED.findall("\n".join(css))) & standard_tokens()
    return parser.structure(), used


def settings(root: Path) -> tuple[list[str], float]:
    """(the `render` command as words, `pixel_tolerance`) of `[design]`, refused naming each."""
    try:
        design = config_source(root).get("design", {})
    except (OSError, UnicodeDecodeError, ValueError):
        raise CheckError(UNREADABLE) from None
    if not isinstance(design, dict):
        raise CheckError(UNREADABLE)
    render = design.get("render", "")
    if not isinstance(render, str) or not render.strip():
        raise CheckError(NO_RENDER)
    tolerance = design.get("pixel_tolerance", DEFAULT_TOLERANCE)
    if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)):
        raise CheckError(BAD_TOLERANCE)
    if not 0 <= tolerance <= 1:
        raise CheckError(BAD_TOLERANCE)
    try:
        words = shlex.split(render)
    except ValueError:
        raise CheckError(NO_RENDER) from None
    return words, float(tolerance)


def pairs(root: Path, version: str, screens: str) -> list[tuple[str, str]]:
    """The (screen, state) pairs named, `*` expanded as `check_brief.py` reads a Screens line."""
    signed = {r["version"] for r in design_signoff.rows(root) if r["kind"] == "design"}
    if version not in signed:
        raise CheckError(NOT_SIGNED)
    if screens.strip() == "*":
        folder = root / design_signoff.PROTOTYPE / version
        found = []
        for page in design_render.pages(folder):
            screen, _, state = page[:-5].rpartition("--")
            found.append((screen, state))
        return found
    try:
        return check_brief.screens_named(f"Screens: {version} {screens.strip()}", root)
    except CheckError as exc:
        if str(exc) == check_brief.SHAPE:
            raise UsageError from None
        raise CheckError(str(exc).replace("rule 10:", "rule 11:", 1)) from None


def render(root: Path, command: list[str], screen: str, state: str, out: Path) -> Path:
    env = dict(os.environ)
    env.update(AGK_DESIGN_SCREEN=screen, AGK_DESIGN_STATE=state, AGK_DESIGN_OUT=str(out))
    try:
        proc = subprocess.run(  # nosec B603 - the project's own command, no shell
            command,
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=600,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise CheckError(RENDER_FAILED) from None
    page = out / f"{screen}--{state}.html"
    if proc.returncode != 0 or not page.is_file():
        raise CheckError(RENDER_FAILED)
    return page


def pixels_drift(browser: str, frozen: Path, built: Path, tolerance: float, scratch: Path) -> bool:
    for width in design_render.BREAKPOINTS:
        for mode in design_render.MODES:
            first = scratch / f"frozen-{width}-{mode}.png"
            second = scratch / f"built-{width}-{mode}.png"
            design_render.shoot(browser, frozen, width, mode, first)
            design_render.shoot(browser, built, width, mode, second)
            if design_render.pixel_share(first, second) > tolerance:
                return True
    return False


class TextReader(HTMLParser):
    """The text of a page a reader sees, in order."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.words: list[str] = []
        self.stack: list[bool] = []  # per open element: inside a part a reader does not see

    def handle_starttag(self, tag: str, attr_list: list) -> None:
        if tag in VOID:
            return
        hidden = tag in HIDDEN or any(k == "hidden" for k, _ in attr_list)
        self.stack.append(hidden or (bool(self.stack) and self.stack[-1]))

    def handle_endtag(self, tag: str) -> None:
        if tag not in VOID and self.stack:
            self.stack.pop()

    def handle_data(self, data: str) -> None:
        if not (self.stack and self.stack[-1]):
            self.words += data.split()


def visible_text(text: str) -> str:
    reader = TextReader()
    reader.feed(text)
    reader.close()
    return " ".join(reader.words)


def served(files: Path, target: str) -> Path | None:
    """The file under FILES that a proxied request for TARGET may read, or None: only
    `http://<HOST>/<path>` naming a file inside FILES; every other request is refused."""
    parts = urllib.parse.urlsplit(target)
    if parts.scheme != "http" or parts.hostname != HOST or parts.port is not None:
        return None
    rel = urllib.parse.unquote(parts.path)
    if not rel.startswith("/") or rel.startswith("//"):
        return None
    base = files.resolve()
    found = (base / rel.lstrip("/")).resolve()
    if base not in found.parents or not found.is_file():
        return None
    return found


class _Server(ThreadingHTTPServer):
    def handle_error(self, request, client_address) -> None:
        if not isinstance(sys.exc_info()[1], GONE):
            super().handle_error(request, client_address)


class FilesServer:
    """A loopback server, used as the browser's proxy, that serves the files of one imported
    version under `http://<HOST>/` and refuses every other request with 403. As a context
    manager it yields its port. `served` holds each path it answered with 200, `refused` counts
    the rest (brief #1828)."""

    def __init__(self, files: Path) -> None:
        root = files
        self.served: set[str] = set()
        self.refused = 0
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args) -> None:  # the comparison prints its own lines only
                return

            def _answer(self) -> None:
                found = served(root, self.path) if self.command in ("GET", "HEAD") else None
                try:
                    if found is None:
                        owner.refused += 1
                        self.send_error(403)
                        return
                    data = found.read_bytes()
                    kind = mimetypes.guess_type(found.name)[0] or "application/octet-stream"
                    self.send_response(200)
                    self.send_header("Content-Type", kind)
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    if self.command == "GET":
                        self.wfile.write(data)
                    owner.served.add(urllib.parse.unquote(urllib.parse.urlsplit(self.path).path))
                except GONE:
                    self.close_connection = True

            do_GET = do_HEAD = do_POST = do_PUT = do_DELETE = do_OPTIONS = do_PATCH = _answer
            do_CONNECT = _answer

        self.server = _Server(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self) -> int:
        self.thread.start()
        return int(self.server.server_address[1])

    def __exit__(self, *exc) -> None:
        self.server.shutdown()
        self.server.server_close()


def image_size(path: Path) -> tuple[int, int] | None:
    """(width, height) from the header of a PNG, JPEG or WebP; None when it gives none."""
    data = path.read_bytes()[:65536]
    if data[:8] == design_render.PNG_SIGNATURE and len(data) >= 24:
        return struct.unpack(">II", data[16:24])
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP" and len(data) >= 30:
        if data[12:16] == b"VP8X":
            w = int.from_bytes(data[24:27], "little") + 1
            return w, int.from_bytes(data[27:30], "little") + 1
        if data[12:16] == b"VP8 ":
            w, h = struct.unpack("<HH", data[26:30])
            return w & 0x3FFF, h & 0x3FFF
        if data[12:16] == b"VP8L" and len(data) >= 25:
            bits = int.from_bytes(data[21:25], "little")
            return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    if data[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(data) and data[i] == 0xFF:
            marker, length = data[i + 1], int.from_bytes(data[i + 2 : i + 4], "big")
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                h, w = struct.unpack(">HH", data[i + 5 : i + 9])
                return w, h
            i += 2 + length
    return None


def shoot_at(browser: str, url: str, size: tuple[int, int], target: Path, port=None) -> None:
    """One screenshot of URL at SIZE in light mode; through the files server when PORT is set."""
    flags = design_render.OFFLINE if port is None else design_render.proxied(port)
    command = [
        browser,
        *flags,
        f"--screenshot={target}",
        f"--window-size={size[0]},{size[1]}",
        design.SCHEME["light"],
        url,
    ]
    proc = design.browser_run(command)
    if proc.returncode != 0 or not target.is_file():
        raise design.browser_refusal(
            "rule 11: the headless browser did not make a screenshot", proc
        )


def mobile_project(root: Path) -> bool:
    """True when the project's work type is `mobile`, read as the prototype reads it (#2183)."""
    return playbook_format.declaration(root)[0] == design_standard.MOBILE_WORK_TYPE


def phone_sizes() -> list[tuple[int, int]]:
    """The phone sizes of the standard, (width, height) in CSS px."""
    return [(w, h) for w, h, _ in design_standard.sizes(design_standard.MOBILE_WORK_TYPE)]


def phone_scale(size: tuple[int, int]) -> tuple[int, int, int] | None:
    """(width, height, scale) when SIZE is a phone size times a whole scale of 1 to 4, else None
    (a landscape picture or one of another size is not a phone screenshot)."""
    for w, h in phone_sizes():
        for scale in SCALES:
            if size == (w * scale, h * scale):
                return w, h, scale
    return None


def shoot_framed(
    browser: str,
    src: str,
    size: tuple[int, int],
    target: Path,
    port: int | None = None,
    scale: int = 1,
    bezel: int = design_render.BEZEL,
) -> None:
    """One screenshot of SRC inside the phone frame at SIZE in light mode, at the device SCALE;
    the frame page is written beside TARGET, in the comparison's temporary folder, never in the
    version. Through the files server when PORT is set (amendment 264, brief #2202)."""
    width, height = size
    wrapper = target.with_name(target.stem + "-frame.html")
    wrapper.write_text(design_render.phone_wrapper(src, width, height, bezel), encoding="utf-8")
    flags = design_render.OFFLINE if port is None else design_render.proxied(port)
    command = [browser, *flags, "--allow-file-access-from-files", f"--screenshot={target}"]
    command.append(f"--window-size={width + 2 * bezel},{height + 2 * bezel}")
    if scale != 1:
        command.append(f"--force-device-scale-factor={scale}")
    command += [design.SCHEME["light"], wrapper.as_uri()]
    proc = design.browser_run(command)
    if proc.returncode != 0 or not target.is_file():
        raise design.browser_refusal(
            "rule 11: the headless browser did not make a screenshot", proc
        )


def pdf_page(renderer: str, pdf: Path, page: int, target: Path) -> Path | None:
    """The PDF page rendered at 1440 px wide as a PNG, or None when it cannot be rendered."""
    stem = target.with_suffix("")
    command = [renderer, "-png", "-singlefile", "-f", str(page), "-l", str(page)]
    command += ["-scale-to-x", str(IMPORTED_WIDTH), "-scale-to-y", "-1", str(pdf), str(stem)]
    try:
        proc = design_render._run(command)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return target if proc.returncode == 0 and target.is_file() else None


def not_loaded(folder: Path, files: Path, name: str) -> int:
    """The references `external.txt` lists for page NAME and the stylesheets it links."""
    try:
        listed = (folder / design_import.EXTERNAL).read_text(encoding="utf-8").splitlines()
        text = (files / name).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return 0
    names = {p.relative_to(files).as_posix() for p in files.rglob("*") if p.is_file()}
    linked = design_import._references(name, text, names)
    own = {name} | {n for n in linked if n.lower().endswith(design_import.STYLESHEETS)}
    return sum(line.split(" ", 1)[0] in own for line in listed)


def compare_imported(root: Path, version: str, screens: str) -> int:
    """`--version i<n>`: each built screen against the file its version's map names."""
    command, tolerance = settings(root)
    signed = {r["version"] for r in design_signoff.rows(root) if r["kind"] == "design"}
    if version not in signed:
        raise CheckError(NOT_SIGNED)
    mapped = check_brief.imported_map(root, version)
    if screens.strip() == "*":
        named = list(mapped)
    else:
        named = pairs(root, version, screens)
    files = root / IMPORTED_DIR / version / "files"
    browser = design_render.find_browser()
    renderer = shutil.which("pdftoppm")
    phone = mobile_project(root)
    for screen, state in named:
        name = mapped[(screen, state)]
        extra = sizes = ""
        pdf = PDF_PAGE.match(name)
        page = not pdf and name.lower().endswith(PAGE_FILES)
        with tempfile.TemporaryDirectory(prefix="agk-compare-") as scratch:
            work = Path(scratch)
            out = work / "out"
            out.mkdir()
            built = render(root, command, screen, state, out)
            kinds: list[str] = []
            ran = browser is not None
            source = files / (pdf.group("file") if pdf else name)
            if not source.is_file() or files.resolve() not in source.resolve().parents:
                raise CheckError("rule 11: a file the map names is not in the version's files")
            if ran and pdf:
                reference = None
                if renderer is not None:
                    reference = pdf_page(renderer, source, int(pdf.group("page")), work / "pdf.png")
                ran = reference is not None
                if reference is not None:
                    w, h = design_render.decode_png(reference)[:2]
                    shot = work / "built.png"
                    shoot_at(cast(str, browser), built.resolve().as_uri(), (w, h), shot)
                    if design_render.pixel_share(reference, shot) > tolerance:
                        kinds.append("pixels")
            elif ran and phone and page:
                url = f"http://{HOST}/" + urllib.parse.quote(name)
                drifted = []
                server = FilesServer(files)
                with server as port:
                    for w, h in phone_sizes():
                        first, second = work / f"built-{w}x{h}.png", work / f"imported-{w}x{h}.png"
                        shoot_framed(cast(str, browser), built.resolve().as_uri(), (w, h), first)
                        shoot_framed(cast(str, browser), url, (w, h), second, port)
                        if design_render.pixel_share(first, second) > tolerance:
                            drifted.append(f"{w}x{h}")
                if f"/{name}" not in server.served:
                    raise CheckError(NOT_SERVED)
                if count := not_loaded(files.parent, files, name):
                    where = f"{IMPORTED_DIR}/{version}/{design_import.EXTERNAL}"
                    extra = f"; external: {count} not loaded ({where})"
                if drifted:
                    kinds.append("pixels")
                    sizes = "; sizes: " + ", ".join(drifted)
            elif ran:
                size = (IMPORTED_WIDTH, design_render.HEIGHT)
                if not page:
                    size = image_size(source) or size
                scaled = phone_scale(size) if phone and not page else None
                first, second = work / "built.png", work / "imported.png"
                if scaled is None:
                    shoot_at(cast(str, browser), built.resolve().as_uri(), size, first)
                else:  # a phone screenshot: the built screen in the frame at its size and scale
                    w, h, scale = scaled
                    uri = built.resolve().as_uri()
                    shoot_framed(cast(str, browser), uri, (w, h), first, scale=scale, bezel=0)
                url = f"http://{HOST}/" + urllib.parse.quote(name)
                server = FilesServer(files)
                with server as port:
                    shoot_at(cast(str, browser), url, size, second, port)
                if f"/{name}" not in server.served:
                    raise CheckError(NOT_SERVED)
                if page and (count := not_loaded(files.parent, files, name)):
                    where = f"{IMPORTED_DIR}/{version}/{design_import.EXTERNAL}"
                    extra = f"; external: {count} not loaded ({where})"
                if scaled is not None and design_render.decode_png(first)[:2] != size:
                    ran = False  # Q-2202-2: the browser kept another scale; nothing compared
                elif design_render.pixel_share(first, second) > tolerance:
                    kinds.append("pixels")
                    sizes = f"; sizes: {scaled[0]}x{scaled[1]}" if scaled else ""
            if page:
                built_text = visible_text(built.read_text(encoding="utf-8", errors="replace"))
                theirs = visible_text(source.read_text(encoding="utf-8", errors="replace"))
                if built_text != theirs:
                    kinds.append("text")
        if not page and not ran:
            print(f"{screen}/{state} pixels: not run")
            continue
        line = f"{screen}/{state} " + (f"drift: {', '.join(kinds)}" if kinds else "match")
        print(line + sizes + ("" if ran else "; pixels: not run") + extra)
    return 0


def compare(root: Path, version: str, screens: str) -> int:
    if not design_signoff.VERSION.match(version):
        raise UsageError
    if version.startswith("i"):
        return compare_imported(root, version, screens)
    command, tolerance = settings(root)
    named = pairs(root, version, screens)
    folder = root / design_signoff.PROTOTYPE / version
    browser = design_render.find_browser()
    for screen, state in named:
        with tempfile.TemporaryDirectory(prefix="agk-compare-") as scratch:
            out = Path(scratch) / "out"
            out.mkdir()
            built = render(root, command, screen, state, out)
            frozen = folder / f"{screen}--{state}.html"
            frozen_structure, frozen_tokens = read_page(frozen)
            built_structure, built_tokens = read_page(built)
            kinds = []
            if frozen_structure != built_structure:
                kinds.append("structure")
            if frozen_tokens != built_tokens:
                kinds.append("tokens")
            if browser is not None and pixels_drift(
                browser, frozen, built, tolerance, Path(scratch)
            ):
                kinds.append("pixels")
        line = f"{screen}/{state} " + (f"drift: {', '.join(kinds)}" if kinds else "match")
        print(line + ("" if browser is not None else "; pixels: not run"))
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    opts: dict[str, str] = {}
    it = iter(args)
    try:
        for arg in it:
            value = next(it, None)
            if arg not in FLAGS or value is None or arg[2:] in opts:
                raise UsageError
            opts[arg[2:]] = value
        if not {"version", "screens"} <= set(opts):
            raise UsageError
        return compare(Path(opts.get("root", ".")), opts["version"], opts["screens"])
    except UsageError:
        print(USAGE)
        return 1
    except CheckError as exc:
        print(f"FAIL design-compare: {exc}", flush=True)
        design.print_browser_log(exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
