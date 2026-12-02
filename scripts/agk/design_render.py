# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The headless browser of the design commands: reflow, screenshots and the pixel diff (SPEC-0037
rules 8 and 11, brief #461).

Kit-only (never installed); `design.py screenshots --version` and `design_compare.py` use it.
`find_browser()` is `design.py`'s. `measure(browser, page, width, mode)` opens PAGE from the files,
offline, in an `iframe` WIDTH px wide of a wrapper page written to a temporary folder outside the
version (the version gains no script), and returns True when the page's document is wider than
its viewport (a sideways scroll). `shoot(browser, page, width, mode, target)` writes one PNG.
`pixel_share(first, second)` decodes two PNGs with the standard library (`zlib`) and returns the
share of pixels that differ (1.0 when the sizes differ). `reflow(root, version)` is the
`screenshots --version` command: at each breakpoint of the standard, in light and dark, it writes
`docs/design/prototype/<version>/screenshots/<screen>--<state>-<width>-<mode>.png` and
`screenshots/reflow.json`, `{"version": ..., "entries": [{"page", "breakpoint", "mode",
"result"}]}` with `result` one of `ok`, `sideways` or `not run`, as `design_prototype_check.py`
reads it; without a browser every entry reads `not run`. A phone version (its pages carry
`data-platform="mobile"`, written for `work_type = "mobile"`; brief #2183, ADR-0905) is opened in
a phone frame, a wrapper with the status bar and the home indicator drawn over the screen so that
content under them is seen, at each of `design_standard.PHONE_SIZES` in light and dark:
`measure_phone` returns its `result` and two more entries of the record, `touch` (`ok` or `small`: a
control under the platform's touch size) and `safe-area` (`ok` or `under`: text or a control under
the status bar at the top of the page, or under the home indicator at its end), each `not run`
without a browser; each entry also holds the size's `height`. Each page is opened at `#screen`,
which hides its presenter panel (brief #2279), so the record and the shots are of the screen alone.
`screenshots/` is written only by `design.py screenshots`, never by hand. The browser runs with
`design.OFFLINE` (`--host-resolver-rules=MAP * ~NOTFOUND` and `--no-proxy-server`), so no request
leaves the machine; `proxied(port)` is the flags of the one call through `design_compare.py`'s files
server (ADR-0762). Messages name the rule, never a value; a found browser that fails adds one
fixed cause, `design.browser_cause` (brief #1876, ADR-0779).

The review shots (brief #2282, ADR-0947, amendment 289): for `work_type` `mobile` and `web-app`
`reflow` also writes `screenshots/review-<page>-<width>-<mode>.png` of `index.html` and each page at
`design_standard.review_sizes` (390 x 844 in the phone frame; 1280 for a web app), screen only, in
light and dark, and `screenshots/review.json`, `{"version", "work_type", "review": "not run",
"entries": [{"page", "width", "height", "mode", "result"}]}`, `result` `ok` or `not run`. With
no browser, or with `render = false` in `[design]` (the boolean; a command string is rule 11's),
every entry reads `not run` and no screenshot is made; another work type gets neither. The fresh
reviewer reads those shots.
"""

from __future__ import annotations

import html
import json
import re
import struct
import subprocess  # nosec B404 - a fixed argument list, no shell
import sys
import tempfile
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import design
import design_prototype_check
import design_signoff
import design_standard
from common import CheckError, config_source

BREAKPOINTS = design_standard.BREAKPOINTS  # the web widths, as `design_compare.py` reads them
HEIGHT = 800
MODES = ("light", "dark")
# Measured on Chromium (2026-11-08): with these flags a file page is opened, its iframe read and no
# host resolved; `--no-proxy-server` keeps a machine proxy out (brief #1828). One definition.
OFFLINE = design.OFFLINE
# The address mark that hides a page's presenter panel (`#screen`, brief #2279, ADR-0944): the
# measures and the shots are of the app's screen alone; a page without the panel ignores it.
SCREEN = "#screen"
MARK = re.compile(r'id="agk-reflow">(ok|sideways)<')
PAGE = re.compile(r"^[a-z0-9][a-z0-9-]*--[a-z0-9][a-z0-9-]*\.html$")
REFLOW = "reflow.json"
NO_BROWSER = "design: no headless browser found; reflow not run"
REVIEW = "review.json"
RENDER_OFF = "design: [design] render is false; screenshots skipped, the review reads not run"
WRAPPER = (
    '<!doctype html><html><body style="margin:0"><iframe style="width:{width}px;height:{height}px;'
    'border:0" src="{src}" onload="var d=this.contentDocument.documentElement;'
    "document.getElementById('agk-reflow').textContent=d.scrollWidth>d.clientWidth?'sideways':'ok'"
    '"></iframe><pre id="agk-reflow">pending</pre></body></html>\n'
)
# The phone frame (brief #2183): the screen, the status bar band and the home indicator, drawn over
# it half-transparent; a 12 px bezel around it. The wrapper is written outside the version.
BEZEL = 12
TOUCH_SELECTOR = (
    'button,select,textarea,input:not([type="hidden"]),.button,.nav-link,.tab,'
    '[role="button"],[role="tab"]'
)
PHONE_MARK = re.compile(r'id="agk-reflow"[^>]*>(ok|sideways) (ok|small) (ok|under)<')
PHONE_SCRIPT = (  # @name@ marks are replaced by `phone_wrapper`; braces are the script's own
    "var f=document.getElementById('agk-screen');f.onload=function(){"
    "var w=f.contentWindow,d=f.contentDocument,e=d.documentElement,S='@selector@';"
    "var side=e.scrollWidth>e.clientWidth?'sideways':'ok',small=false,under=false;"
    "d.querySelectorAll(S).forEach(function(n){var r=n.getBoundingClientRect();"
    "if(r.width>0&&r.height>0&&(r.width<@touch@-0.5||r.height<@touch@-0.5))small=true;});"
    "function leaves(){var l=[];d.querySelectorAll('body *').forEach(function(n){"
    "var r=n.getBoundingClientRect();if(!r.width||!r.height)return;var t=n.matches(S);"
    "for(var c=n.firstChild;c&&!t;c=c.nextSibling){if(c.nodeType===3&&c.textContent.trim())"
    "t=true;}if(t)l.push(r);});return l;}"
    "w.scrollTo(0,0);leaves().forEach(function(r){if(r.top<@top@&&r.bottom>0)under=true;});"
    "w.scrollTo(0,e.scrollHeight);leaves().forEach(function(r){"
    "if(r.bottom>@height@-@bottom@&&r.top<@height@)under=true;});w.scrollTo(0,0);"
    "document.getElementById('agk-reflow').textContent=side+' '+(small?'small':'ok')+' '+"
    "(under?'under':'ok');};"
)
PHONE_WRAPPER = (
    '<!doctype html><html><body style="margin:0;background:#1f1f1f">'
    '<div style="position:relative;margin:{bezel}px;width:{width}px;height:{height}px;'
    'overflow:hidden;border-radius:{radius}px">'
    '<iframe id="agk-screen" style="display:block;width:{width}px;height:{height}px;border:0" '
    'src="{src}"></iframe>'
    '<div style="position:absolute;left:0;right:0;top:0;height:{top}px;'
    'background:rgba(0,0,0,0.22)"></div>'
    '<div style="position:absolute;left:0;right:0;bottom:0;height:{bottom}px;'
    'background:rgba(0,0,0,0.12)"></div>'
    '<div style="position:absolute;left:50%;bottom:8px;width:134px;height:5px;margin-left:-67px;'
    'border-radius:3px;background:rgba(0,0,0,0.6)"></div></div>'
    '<pre id="agk-reflow" style="display:none">pending</pre><script>{script}</script>'
    "</body></html>\n"
)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
CHANNELS = {0: 1, 2: 3, 4: 2, 6: 4}  # grey, RGB, grey and alpha, RGBA
NOT_PNG = "rule 11: a screenshot is not a PNG the comparison reads"


def find_browser() -> str | None:
    return design.find_browser()


def proxied(port: int) -> tuple[str, ...]:
    """The flags of the one call through the comparison's files server on 127.0.0.1:PORT: only that
    address escapes the resolver rule (measured on Chrome 153: without it the proxy is unreachable),
    and every request, the loopback names included, goes to the server (ADR-0762)."""
    return (
        "--headless",
        "--disable-gpu",
        "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
        f"--proxy-server=http://127.0.0.1:{port}",
        "--proxy-bypass-list=<-loopback>",
    )


def _run(command: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(  # nosec B603 - a fixed argument list, no shell
        command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120
    )


def measure(browser: str, page: Path, width: int, mode: str) -> bool:
    """True when PAGE scrolls sideways at WIDTH px in MODE; refused when it cannot be measured."""
    with tempfile.TemporaryDirectory(prefix="agk-reflow-") as scratch:
        wrapper = Path(scratch) / "wrapper.html"
        src = html.escape(page.resolve().as_uri() + SCREEN, quote=True)
        wrapper.write_text(WRAPPER.format(width=width, height=HEIGHT, src=src), encoding="utf-8")
        command = [
            browser,
            *OFFLINE,
            "--dump-dom",
            "--allow-file-access-from-files",
            f"--window-size={width},{HEIGHT}",
            design.SCHEME[mode],
            wrapper.as_uri(),
        ]
        proc = design.browser_run(command)
    found = MARK.search(proc.stdout or "")
    if proc.returncode != 0 or found is None:
        raise design.browser_refusal("rule 8: the headless browser did not measure a page", proc)
    return found.group(1) == "sideways"


def platform_of(width: int, height: int) -> str:
    """The platform of a phone size (`design_standard.PHONE_SIZES`); `android` for another."""
    return next(
        (p for w, h, p in design_standard.PHONE_SIZES if (w, h) == (width, height)), "android"
    )


def phone_wrapper(page: Path | str, width: int, height: int, bezel: int = BEZEL) -> str:
    """The phone frame page around PAGE (a file, or a URL as `design_compare.py` serves an
    imported page) at WIDTH x HEIGHT, measuring as it loads; BEZEL 0 leaves out the bezel and the
    rounded corners, so a shot of the frame is the screen alone (brief #2202)."""
    platform = platform_of(width, height)
    top, bottom = design_standard.SAFE_AREA[platform]
    script = PHONE_SCRIPT
    for name, value in (
        ("selector", TOUCH_SELECTOR.replace("'", "\\'")),
        ("touch", design_standard.TOUCH_MIN[platform]),
        ("top", top),
        ("bottom", bottom),
        ("height", height),
    ):
        script = script.replace(f"@{name}@", str(value))
    uri = page if isinstance(page, str) else page.resolve().as_uri() + SCREEN
    src = html.escape(uri, quote=True)
    return PHONE_WRAPPER.format(
        bezel=bezel,
        radius=24 if bezel else 0,
        width=width,
        height=height,
        src=src,
        top=top,
        bottom=bottom,
        script=script,
    )


def measure_phone(
    browser: str, page: Path, width: int, height: int, mode: str = "light"
) -> dict[str, str]:
    """{result, touch, safe-area} of PAGE in the phone frame at WIDTH x HEIGHT in MODE."""
    with tempfile.TemporaryDirectory(prefix="agk-phone-") as scratch:
        wrapper = Path(scratch) / "phone.html"
        wrapper.write_text(phone_wrapper(page, width, height), encoding="utf-8")
        command = [
            browser,
            *OFFLINE,
            "--dump-dom",
            "--allow-file-access-from-files",
            f"--window-size={width + 2 * BEZEL},{height + 2 * BEZEL}",
            design.SCHEME[mode],
            wrapper.as_uri(),
        ]
        proc = design.browser_run(command)
    found = PHONE_MARK.search(proc.stdout or "")
    if proc.returncode != 0 or found is None:
        raise design.browser_refusal("rule 8: the headless browser did not measure a page", proc)
    return dict(zip(("result", "touch", "safe-area"), found.groups(), strict=True))


def shoot(
    browser: str, page: Path, width: int, mode: str, target: Path, height: int | None = None
) -> None:
    """Write one screenshot of PAGE at WIDTH px in MODE to TARGET; with HEIGHT, of PAGE in the
    phone frame at WIDTH x HEIGHT."""
    if height is not None:
        with tempfile.TemporaryDirectory(prefix="agk-phone-") as scratch:
            wrapper = Path(scratch) / "phone.html"
            wrapper.write_text(phone_wrapper(page, width, height), encoding="utf-8")
            command = [
                browser,
                *OFFLINE,
                "--allow-file-access-from-files",
                f"--screenshot={target}",
                f"--window-size={width + 2 * BEZEL},{height + 2 * BEZEL}",
                design.SCHEME[mode],
                wrapper.as_uri(),
            ]
            proc = design.browser_run(command)
        if proc.returncode != 0 or not target.is_file():
            raise design.browser_refusal(
                "rule 8: the headless browser did not make a screenshot", proc
            )
        return
    command = [
        browser,
        *OFFLINE,
        f"--screenshot={target}",
        f"--window-size={width},{HEIGHT}",
        design.SCHEME[mode],
        page.resolve().as_uri() + SCREEN,
    ]
    proc = design.browser_run(command)
    if proc.returncode != 0 or not target.is_file():
        raise design.browser_refusal("rule 8: the headless browser did not make a screenshot", proc)


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def decode_png(path: Path) -> tuple[int, int, int, bytes]:
    """(width, height, bytes per pixel, the unfiltered pixel bytes) of an 8-bit PNG."""
    try:
        data = path.read_bytes()
    except OSError:
        raise CheckError(NOT_PNG) from None
    if not data.startswith(PNG_SIGNATURE):
        raise CheckError(NOT_PNG)
    pos, header, idat = 8, None, bytearray()
    while pos + 8 <= len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        kind, body = data[pos + 4 : pos + 8], data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat += body
        elif kind == b"IEND":
            break
    if header is None or header[2] != 8 or header[3] not in CHANNELS or header[6] != 0:
        raise CheckError(NOT_PNG)
    width, height, bpp = header[0], header[1], CHANNELS[header[3]]
    try:
        raw = zlib.decompress(bytes(idat))
    except zlib.error:
        raise CheckError(NOT_PNG) from None
    stride = width * bpp
    if len(raw) < height * (stride + 1):
        raise CheckError(NOT_PNG)
    out = bytearray(height * stride)
    previous = bytearray(stride)
    for y in range(height):
        kind = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1 : (y + 1) * (stride + 1)])
        if kind == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif kind == 2:
            line = bytearray((x + p) & 255 for x, p in zip(line, previous, strict=True))
        elif kind == 3:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + previous[i]) >> 1)) & 255
        elif kind == 4:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                up_left = previous[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + _paeth(left, previous[i], up_left)) & 255
        elif kind != 0:
            raise CheckError(NOT_PNG)
        out[y * stride : (y + 1) * stride] = line
        previous = line
    return width, height, bpp, bytes(out)


def pixel_share(first: Path, second: Path) -> float:
    """The share of pixels that differ between two PNGs; 1.0 when their sizes differ."""
    w1, h1, b1, p1 = decode_png(first)
    w2, h2, b2, p2 = decode_png(second)
    if (w1, h1) != (w2, h2):
        return 1.0
    total = w1 * h1
    if total == 0:
        return 0.0
    if b1 == b2 and p1 == p2:
        return 0.0
    differ = sum(p1[i * b1 : (i + 1) * b1] != p2[i * b2 : (i + 1) * b2] for i in range(total))
    return differ / total


def pages(folder: Path) -> list[str]:
    """The `<screen>--<state>.html` pages of a version folder, sorted (not `index.html`)."""
    return sorted(p.name for p in folder.glob("*.html") if PAGE.match(p.name))


def version_folder(root: Path, version: str) -> Path:
    folder = root / design_signoff.PROTOTYPE / version
    if not design_signoff.VERSION.match(version) or not folder.is_dir():
        raise CheckError("rule 8: the version is not a prototype version folder")
    return folder


def reflow(root: Path, version: str) -> int:
    """`design.py screenshots --version`: the screenshots and `reflow.json` of a version."""
    folder = version_folder(root, version)
    out = folder / design_signoff.SCREENSHOTS
    off = render_off(root)
    browser = None if off else find_browser()
    entries, sideways = [], []
    phone = design_prototype_check.phone_version(folder)
    if browser is not None:
        out.mkdir(exist_ok=True)
    for name in pages(folder):
        for width, height, _platform in design_prototype_check.version_sizes(folder):
            for mode in MODES:
                entry = {"page": name, "breakpoint": width, "mode": mode, "result": "not run"}
                if phone:
                    entry = {**entry, "height": height, "touch": "not run", "safe-area": "not run"}
                shot = out / f"{name[:-5]}-{width}-{mode}.png"
                if browser is not None and phone:
                    shoot(browser, folder / name, width, mode, shot, height)
                    entry.update(measure_phone(browser, folder / name, width, height, mode))
                elif browser is not None:
                    shoot(browser, folder / name, width, mode, shot)
                    entry["result"] = (
                        "sideways" if measure(browser, folder / name, width, mode) else "ok"
                    )
                if entry["result"] == "sideways":
                    sideways.append(f"{name[:-5]} {width} {mode}")
                entries.append(entry)
    out.mkdir(exist_ok=True)
    text = json.dumps({"version": version, "entries": entries}, indent=2) + "\n"
    (out / REFLOW).write_text(text, encoding="utf-8")
    review_shots(root, version, folder, browser)
    if browser is None:
        print(RENDER_OFF if off else NO_BROWSER)
        return 0
    where = f"{design_signoff.PROTOTYPE}/{version}/{design_signoff.SCREENSHOTS}/"
    print(f"wrote {len(entries)} screenshots and {REFLOW} in {where}")
    for line in sideways:
        print(f"sideways: {line}")
    return 0


def render_off(root: Path) -> bool:
    """True when `[design] render` is the boolean false (brief #2282 answer 5)."""
    try:
        section = config_source(root).get("design", {})
    except (OSError, UnicodeDecodeError, ValueError):
        return False
    return isinstance(section, dict) and section.get("render") is False


def review_shots(root: Path, version: str, folder: Path, browser: str | None) -> None:
    """The review shots and `screenshots/review.json` of a version (brief #2282)."""
    import playbook_format

    work = playbook_format.declaration(root)[0]
    if not design_standard.review_sizes(work):
        return  # any other work type keeps today's screenshots
    entries = []
    shots = folder / design_signoff.SCREENSHOTS
    index = ["index.html"] if (folder / "index.html").is_file() else []
    for name in [*index, *pages(folder)]:
        for width, height in design_standard.review_sizes(work):
            for mode in MODES:
                entry = {"page": name, "width": width, "height": height, "mode": mode}
                shot = shots / f"review-{name[:-5]}-{width}-{mode}.png"
                if browser is not None:
                    # a phone-wide shot in the phone wrapper, the web width as a page; screen only
                    phone = width < design_standard.BREAKPOINTS[1]
                    shoot(browser, folder / name, width, mode, shot, height if phone else None)
                entries.append({**entry, "result": "not run" if browser is None else "ok"})
    record = {"version": version, "work_type": work, "review": "not run", "entries": entries}
    path = folder / design_signoff.SCREENSHOTS / REVIEW
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
