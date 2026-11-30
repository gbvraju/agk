"""Kit-only tests of the comparison of a mobile build with an imported prototype in the phone frame
(SPEC-0037 rule 11 by amendment 264, brief #2202, ADR-0914).

In a project whose work type is `mobile`, `design_compare.py --version i<n>` renders an imported
page and the built screen each inside the phone frame at every phone size in light mode and
compares the pixels per size; a phone screenshot whose size is a phone size times a whole scale of
1 to 4 is compared with the built screen shot in the frame at that size and scale. A fake
browser (a Python script on PATH) logs each call and writes a plain PNG of the window size times
the device scale; no network beyond the comparison's own loopback server, no model.
"""

from __future__ import annotations

import json
import re
import struct
import sys
import zlib
from pathlib import Path

import pytest
from conftest import KIT_ROOT
from test_design_compare import compare, imported

sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))
import design_compare  # noqa: E402
import design_render  # noqa: E402
import design_standard  # noqa: E402

PHONES = [(w, h) for w, h, _ in design_standard.sizes(design_standard.MOBILE_WORK_TYPE)]
WHITE = (255, 255, 255)


def solid(path: Path, width: int, height: int, colour=WHITE) -> Path:
    """A plain 8-bit RGB PNG of one colour, written quickly at any size."""
    row = b"\x00" + bytes(colour) * width

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    data = design_render.PNG_SIGNATURE + chunk(b"IHDR", header)
    data += chunk(b"IDAT", zlib.compress(row * height, 1)) + chunk(b"IEND", b"")
    path.write_bytes(data)
    return path


FAKE = r'''#!{python}
import json, re, struct, sys, urllib.parse, urllib.request, zlib
from pathlib import Path
here = Path(__file__).parent
conf = json.loads((here / "conf.json").read_text())
args = sys.argv[1:]
with open(here / "calls", "a") as log:
    log.write(" ".join(args) + "\n")
opt = lambda name: next((a.split("=", 1)[1] for a in args if a.startswith(name + "=")), None)
last = args[-1]
src = last
if last.startswith("file://"):
    text = Path(urllib.parse.unquote(last[7:])).read_text()
    found = re.search(r'src="([^"]+)"', text)
    src = found.group(1).replace("&amp;", "&") if found else last
imported = src.startswith("http://{host}/")
body = None
if imported and opt("--proxy-server") and conf["fetch"]:
    proxy = urllib.request.ProxyHandler({{"http": opt("--proxy-server")}})
    opener = urllib.request.build_opener(proxy)
    body = opener.open(src, timeout=10).read()
target = opt("--screenshot")
w, h = (int(n) for n in opt("--window-size").split(","))
scale = int(opt("--force-device-scale-factor") or 1)
if conf["ignore_scale"]:
    scale = 1
if body is not None and body.startswith(b"\x89PNG"):
    Path(target).write_bytes(body)
    sys.exit(0)
colour = conf["imported"] if imported else conf["built"]
if not imported and f"{{w}},{{h}}" in conf["drift_at"]:
    colour = [0, 0, 0]
w, h = w * scale, h * scale
row = b"\x00" + bytes(colour) * w
def chunk(kind, data):
    b = kind + data
    return struct.pack(">I", len(data)) + b + struct.pack(">I", zlib.crc32(b))
png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
png += chunk(b"IDAT", zlib.compress(row * h, 1)) + chunk(b"IEND", b"")
Path(target).write_bytes(png)
'''


def browser(directory: Path, drift_at=(), fetch=True, ignore_scale=False) -> Path:
    """The fake `chromium`: it logs its arguments, fetches through the proxy it was given the
    imported page or picture (also when a phone frame wraps it), and writes a white PNG of the
    window size times `--force-device-scale-factor` (black for a built shot at a DRIFT_AT window;
    the fetched picture itself for an imported picture)."""
    directory.mkdir(parents=True, exist_ok=True)
    conf = {
        "fetch": fetch,
        "built": list(WHITE),
        "imported": list(WHITE),
        "drift_at": [f"{w},{h}" for w, h in drift_at],
        "ignore_scale": ignore_scale,
    }
    (directory / "conf.json").write_text(json.dumps(conf), encoding="utf-8")
    script = directory / "chromium"
    script.write_text(FAKE.format(python=sys.executable, host=design_compare.HOST), "utf-8")
    script.chmod(0o755)
    return directory / "calls"


def mobile(tmp_path: Path, work_type: str = "mobile", picture=None) -> Path:
    """`imported`'s project and version i1, with the work type declared; PICTURE (width, height)
    replaces the picture page `shot.png` with a white phone screenshot of that size."""
    files = imported(tmp_path)
    playbooks = tmp_path / "config" / "playbooks"
    playbooks.mkdir(parents=True)
    source = KIT_ROOT / "config" / "playbooks" / f"{work_type}.toml"
    (playbooks / source.name).write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    toml = tmp_path / "agk.toml"
    text = toml.read_text(encoding="utf-8") + f'\n[delivery]\nwork_type = "{work_type}"\n'
    toml.write_text(text, encoding="utf-8")
    if picture is not None:
        solid(files / "shot.png", *picture)
    return files


def run(tmp_path: Path, screens: str, **kwargs):
    log = browser(tmp_path.parent / (tmp_path.name + "-bin"), **kwargs)
    proc = compare(tmp_path, "--version", "i1", "--screens", screens, path=str(log.parent))
    calls = log.read_text(encoding="utf-8").splitlines() if log.is_file() else []
    return proc, calls


def window(call: str) -> tuple[int, int]:
    found = re.search(r"--window-size=(\d+),(\d+)", call)
    assert found, call
    return int(found.group(1)), int(found.group(2))


def scale(call: str) -> int:
    found = re.search(r"--force-device-scale-factor=(\d+)", call)
    return int(found.group(1)) if found else 1


def snapshot(root: Path) -> dict[str, bytes]:
    folder = root / "docs" / "design" / "imported"
    found = (p for p in folder.rglob("*") if p.is_file())
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in found}


def test_a_mobile_imported_page_is_shot_in_the_phone_frame_at_each_phone_size(tmp_path):
    """REQ-044: amendment 264, brief #2202 answer 1 (each phone size in light mode, the built
    screen and the imported page each in the frame; on main: once each, at 1440 px)."""
    mobile(tmp_path)
    proc, calls = run(tmp_path, "home/default")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout == "home/default match\n"
    assert len(calls) == 2 * len(PHONES)
    bezel = 2 * design_render.BEZEL
    assert sorted({window(c) for c in calls}) == sorted((w + bezel, h + bezel) for w, h in PHONES)
    assert all("dark" not in c and "--window-size=1440," not in c for c in calls)
    assert all(c.split()[-1].startswith("file://") for c in calls)  # the frame page, never i<n>
    framed = [c for c in calls if "--proxy-server=http://127.0.0.1:" in c]
    assert len(framed) == len(PHONES)
    assert all("--no-proxy-server" in c for c in calls if c not in framed)


def test_a_drift_at_one_phone_size_names_that_size(tmp_path):
    """REQ-044: brief #2202 answer 1 (`pixel_tolerance` per size, never summed; the line names
    each size that drifted; the visible text is compared once)."""
    mobile(tmp_path)
    bezel = 2 * design_render.BEZEL
    drifted = (PHONES[1][0] + bezel, PHONES[1][1] + bezel)
    proc, _ = run(tmp_path, "home/default", drift_at=[drifted])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout == f"home/default drift: pixels; sizes: {PHONES[1][0]}x{PHONES[1][1]}\n"


def test_a_phone_screenshot_is_compared_at_its_phone_size_and_scale(tmp_path):
    """REQ-044: brief #2202 answer 2 (a 1179x2556 picture is a 393x852 screen at scale 3: the
    built screen is shot in the frame at 393x852 with the device scale 3; on main: 1179x2556 at
    scale 1)."""
    mobile(tmp_path, picture=(1179, 2556))
    proc, calls = run(tmp_path, "home/empty")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout == "home/empty match\n"
    built = [c for c in calls if "--proxy-server=" not in c]
    assert len(built) == 1
    assert window(built[0]) == (393, 852) and scale(built[0]) == 3
    assert built[0].split()[-1].startswith("file://")  # the frame page
    theirs = [c for c in calls if "--proxy-server=" in c]
    assert len(theirs) == 1 and window(theirs[0]) == (1179, 2556) and scale(theirs[0]) == 1
    assert theirs[0].endswith(f"http://{design_compare.HOST}/shot.png")


def test_a_browser_that_ignores_the_scale_reads_pixels_not_run_never_match(tmp_path):
    """REQ-044: brief #2202 Q-2 (a scaled shot that comes back at another size is not compared)."""
    mobile(tmp_path, picture=(1179, 2556))
    proc, _ = run(tmp_path, "home/empty", ignore_scale=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout == "home/empty pixels: not run\n"


@pytest.mark.parametrize("size", [(1179 * 2, 2556 * 2), (2556, 1179), (500, 900)])
def test_another_picture_keeps_its_own_size_shot(tmp_path, size):
    """REQ-044: brief #2202 answers 2 and 6 (larger than 4 times, landscape or no phone size:
    the own-size shot of today)."""
    mobile(tmp_path, picture=size)
    proc, calls = run(tmp_path, "home/empty")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout == "home/empty match\n"
    assert [window(c) for c in calls] == [size, size]
    assert all(scale(c) == 1 for c in calls)
    assert calls[0].split()[-1].endswith("--empty.html")


def test_a_web_project_is_compared_as_today(tmp_path):
    """REQ-044: brief #2202 answers 5 and 6 (any other work type: one shot each at 1440 px, and
    a phone picture at its own size; the work type decides, never the picture)."""
    mobile(tmp_path, work_type="web-app", picture=(1179, 2556))
    proc, calls = run(tmp_path, "home/default, home/empty")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout == "home/default match\nhome/empty match\n"
    assert [window(c) for c in calls] == [(1440, 800), (1440, 800), (1179, 2556), (1179, 2556)]
    assert all("--force-device-scale-factor" not in c for c in calls)


def test_the_imported_files_are_never_rewritten(tmp_path):
    """REQ-044: brief #2202 answer 3 (the frame page is written only into the comparison's
    temporary folder; nothing under `docs/design/imported/` changes)."""
    mobile(tmp_path, picture=(1179, 2556))
    before = snapshot(tmp_path)
    proc, _ = run(tmp_path, "home/default, home/empty")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert snapshot(tmp_path) == before


def test_a_frame_whose_page_the_server_never_served_is_refused(tmp_path):
    """REQ-044: brief #2202 answer 3 (the files server's guard holds inside the frame)."""
    mobile(tmp_path)
    proc, _ = run(tmp_path, "home/default", fetch=False)
    assert proc.returncode == 1
    assert proc.stdout == f"FAIL design-compare: {design_compare.NOT_SERVED}\n"


def test_without_a_browser_a_mobile_comparison_reads_not_run(tmp_path):
    """REQ-044: brief #2202 answer 6 (no headless browser: never passed)."""
    mobile(tmp_path, picture=(1179, 2556))
    proc = compare(tmp_path, "--version", "i1", "--screens", "home/default, home/empty")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout == "home/default match; pixels: not run\nhome/empty pixels: not run\n"


def test_a_bad_tolerance_in_a_mobile_project_is_refused_naming_the_setting(tmp_path):
    """REQ-044: brief #2202 answer 5 (refused as today, naming the setting, never the value)."""
    mobile(tmp_path)
    toml = tmp_path / "agk.toml"
    toml.write_text(toml.read_text("utf-8").replace("= 0.3", "= 7"), encoding="utf-8")
    proc, _ = run(tmp_path, "home/default")
    assert proc.returncode == 1
    assert proc.stdout == f"FAIL design-compare: {design_compare.BAD_TOLERANCE}\n"
    assert "7" not in proc.stdout


def test_the_class_stays_closed_every_mobile_shot_is_a_phone_size_or_the_picture_size(tmp_path):
    """REQ-044: brief #2202 answer 7 (no comparison of a mobile project is left at the web width:
    every window is a phone size, in the frame or bare at a scale, or the picture's own size)."""
    mobile(tmp_path, picture=(1179, 2556))
    proc, calls = run(tmp_path, "*")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    bezel = 2 * design_render.BEZEL
    allowed = {(w + bezel, h + bezel) for w, h in PHONES} | set(PHONES) | {(1179, 2556)}
    assert calls and all(window(c) in allowed for c in calls), calls
