"""After a new idea the steward goes straight to the vision; setup waits until it is needed
(brief #2277, ADR-0943, amendment 284 to SPEC-0066 rule 8; REQ-073).

`day_zero.py draft` makes the vision's draft folder in the person's Claude folder, never in the
opened folder; the kit's vision and grill checks run on it with `--root`; `offer` says `vision`
until the person's yes to the vision is kept, then `github`; `write --draft` carries the vision,
the charter and the discovery record into the setup change only after that yes, and a no writes
nothing. One test drives the first run from the welcome to the vision yes and fails on any GitHub
or machine step before it. Invented data only (example.com); no network, no model.
"""

from __future__ import annotations

import json
import subprocess  # nosec B404 - fixed argument lists only, no shell
from pathlib import Path

import day_zero
import engines
import grill
import pytest
import steward

IDEA = "Dog walkers at example.com book walks from their phone."
SECTIONS = (
    "## What this is for\n\nWalkers book walks.\n\n## Who it serves\n\nDog walkers.\n\n"
    "## How success is measured\n\nTen walks booked a week.\n\n## Out of scope\n\nPayments.\n"
)
CHARTER = "# ADR-0001: Project charter\n\n- Status: Proposed\n"


def git(*args: str, cwd: Path) -> None:
    subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", *args], cwd=cwd, check=True, capture_output=True
    )


@pytest.fixture
def home(tmp_path, monkeypatch) -> Path:
    claude = tmp_path / "home" / ".claude"
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(claude))
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    return claude


@pytest.fixture
def empty(tmp_path) -> Path:
    folder = tmp_path / "idea"
    folder.mkdir()
    return folder


def said(tmp_path: Path, text: str, name: str = "said.txt") -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def made_draft(empty: Path, capsys) -> Path:
    assert day_zero.main(["draft", "--folder", str(empty)]) == 0
    line = capsys.readouterr().out.strip()
    assert line.startswith("draft: ")
    return Path(line.removeprefix("draft: "))


def drafted_vision(tmp_path: Path, draft: Path) -> None:
    idea, body = said(tmp_path, IDEA, "idea.txt"), said(tmp_path, SECTIONS, "sections.md")
    args = ["--idea-file", str(idea), "--draft-file", str(body), "--root", str(draft)]
    assert engines.main(["vision-write", *args]) == 0
    (draft / "docs" / "adr").mkdir(parents=True)
    (draft / "docs" / "adr" / "0001-project-charter.md").write_text(CHARTER, encoding="utf-8")
    (draft / "docs" / "discovery").mkdir(parents=True)
    (draft / "docs" / "discovery" / "dog-walks.md").write_text("# Discovery\n", encoding="utf-8")


def test_draft_is_made_outside_the_opened_folder(tmp_path, home, empty, capsys):
    """REQ-073: answer 1 (b): the draft lives in the person's Claude folder; the opened folder
    stays empty."""
    draft = made_draft(empty, capsys)
    assert draft.is_relative_to(home) and not draft.is_relative_to(empty)
    assert (draft / "config" / "playbooks" / "default.toml").is_file()
    assert list(empty.iterdir()) == []
    inside = ["draft", "--folder", str(empty), "--root", str(empty / "draft")]
    assert day_zero.main(inside) == 1
    assert "setting: --root" in capsys.readouterr().err
    assert list(empty.iterdir()) == []


def test_vision_check_and_readiness_pass_on_the_draft(tmp_path, home, empty, capsys):
    """REQ-073: answer 1 (b): `vision-check` and the grill's readiness run with `--root <draft>`."""
    draft = made_draft(empty, capsys)
    drafted_vision(tmp_path, draft)
    assert engines.main(["vision-check", "--root", str(draft)]) == 0
    answers = tmp_path / "grill.json"
    answers.write_text('{"answers": []}\n', encoding="utf-8")
    asked = grill.main(["questions", "--root", str(draft), "--answers", str(answers)])
    lines = capsys.readouterr().out.splitlines()
    assert asked == 0
    for item in [x.split()[0] for x in lines if " (critical) " in x]:
        words = said(tmp_path, f"The walker said this about {item}.")
        record = ["record", "--answers", str(answers), "--id", item, "--stated", str(words)]
        assert grill.main([*record, "--root", str(draft)]) == 0
    assert grill.main(["ready", "--answers", str(answers), "--root", str(draft)]) == 0


def test_offer_waits_for_the_vision_yes(tmp_path, home, empty, capsys):
    """REQ-073: answers 1 and 4: no GitHub offer before the person's yes to the vision, or
    setup_first."""
    assert day_zero.main(["offer", "--folder", str(empty)]) == 0
    assert capsys.readouterr().out.strip() == "offer: vision"
    yes = said(tmp_path, "Yes, that is my product.")
    keep = ["keep", "--yes", "--folder", str(empty), "--answer-file", str(yes)]
    assert day_zero.main([*keep, "--id", day_zero.VISION_YES]) == 0
    capsys.readouterr()
    assert day_zero.main(["offer", "--folder", str(empty)]) == 0
    assert capsys.readouterr().out.strip() == "offer: github"


def test_setup_first_keeps_the_earlier_order(tmp_path, home, empty, capsys):
    """REQ-073: answer 5: a person who asks to set up first gets today's order for this folder."""
    first = said(tmp_path, "Set up my computer first, please.")
    keep = ["keep", "--yes", "--folder", str(empty), "--answer-file", str(first)]
    assert day_zero.main([*keep, "--id", day_zero.SETUP_FIRST]) == 0
    capsys.readouterr()
    assert day_zero.main(["offer", "--folder", str(empty)]) == 0
    assert capsys.readouterr().out.strip() == "offer: github"


def test_write_carries_the_draft_into_the_setup_change(tmp_path, home, empty, capsys):
    """REQ-073: answer 1 (c): the answers, vision, charter and discovery record ride in one
    change, the yes quoted with its time."""
    draft = made_draft(empty, capsys)
    drafted_vision(tmp_path, draft)
    yes = said(tmp_path, "Yes, build that.")
    keep = ["keep", "--yes", "--folder", str(empty), "--answer-file", str(yes)]
    assert day_zero.main([*keep, "--id", day_zero.VISION_YES]) == 0
    git("init", "-q", "-b", "agk/setup-settings", cwd=empty)
    args = ["write", "--root", str(empty), "--folder", str(empty), "--draft", str(draft)]
    assert day_zero.main(args) == 0
    assert (empty / "constitution" / "vision.md").read_text(encoding="utf-8").count(IDEA) == 1
    assert (empty / "docs" / "adr" / "0001-project-charter.md").read_text("utf-8") == CHARTER
    assert (empty / "docs" / "discovery" / "dog-walks.md").is_file()
    assert not (empty / "config" / "playbooks").exists()  # the kit's copy is not carried
    source = (empty / day_zero.SOURCE).read_text(encoding="utf-8")
    assert f"## {day_zero.VISION_YES}" in source and "> Yes, build that." in source
    assert "Given 20" in source  # quoted with its UTC time


def test_a_no_to_the_vision_writes_nothing(tmp_path, home, empty, capsys):
    """REQ-073: answer 5: without the vision yes nothing is carried and nothing is written."""
    draft = made_draft(empty, capsys)
    drafted_vision(tmp_path, draft)
    words = said(tmp_path, "Dog walkers.")
    keep = ["keep", "--yes", "--folder", str(empty), "--answer-file", str(words), "--id", "users"]
    assert day_zero.main(keep) == 0
    capsys.readouterr()
    args = ["write", "--root", str(empty), "--folder", str(empty), "--draft", str(draft)]
    assert day_zero.main(args) == 1
    assert f"setting: {day_zero.VISION_YES}" in capsys.readouterr().err
    assert list(empty.iterdir()) == []


MACHINE = {"gh", "winget", "apt", "apt-get", "dnf", "wsl", "wsl.exe", "podman", "docker",
           "podman-compose", "schtasks", "crontab", "systemctl", "sdkmanager", "brew"}  # fmt: skip


def test_no_github_or_machine_step_before_the_vision_yes(
    tmp_path, home, empty, capsys, monkeypatch
):
    """REQ-073: answer 6: welcome, discovery, the draft, the checks and the vision yes start no
    GitHub call and no machine step; the class stays closed."""
    started: list[str] = []
    real = subprocess.run

    def watched(args, *rest, **kw):
        started.append(Path(str(args[0])).name)
        return real(args, *rest, **kw)

    monkeypatch.setattr(subprocess, "run", watched)
    assert steward.first_run(empty, "2026-12-02") == "greet"
    words = said(tmp_path, "Dog walkers at example.com.")
    keep = ["keep", "--yes", "--folder", str(empty), "--answer-file", str(words)]
    assert day_zero.main([*keep, "--id", "users"]) == 0
    assert day_zero.main(["offer", "--folder", str(empty)]) == 0
    capsys.readouterr()
    draft = made_draft(empty, capsys)
    drafted_vision(tmp_path, draft)
    assert engines.main(["vision-check", "--root", str(draft)]) == 0
    assert day_zero.main([*keep, "--id", day_zero.VISION_YES]) == 0
    assert not MACHINE & set(started), sorted(MACHINE & set(started))
    assert list(empty.iterdir()) == []
    kept = json.loads(day_zero.kept_path(empty).read_text(encoding="utf-8"))["answers"]
    assert [r["id"] for r in kept] == ["users", day_zero.VISION_YES]
