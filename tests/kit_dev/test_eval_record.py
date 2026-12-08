"""Tests of the eval record and the promotion it gates (SPEC-0077 rules 10, 15 and 16; REQ-084 AC7,
AC8; brief #2043 build (h), ADR-0847).

`eval_record.py write` turns build (g)'s saved runs into `docs/runs/evals/<date>.md`, naming each
regression beyond `tolerance`; `accept` sets it accepted only on the person's recorded yes; a kit
release and a curated pack need the last accepted record. Saved invented trees, no network, no
model.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import socket
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import KIT_ROOT

sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))

import check_packs  # noqa: E402
import eval_record  # noqa: E402
import steward_owner  # noqa: E402

LAYERS = eval_record.LAYERS
DAY, LAST = "2026-11-27", "2026-11-20"
SAID_AT = "2026-11-27T19:30:00Z"


@pytest.fixture(autouse=True)
def no_socket(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("a socket was opened")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.delenv("AGK_STEWARD_START", raising=False)


def put(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


@pytest.fixture
def kit(tmp_path: Path) -> Path:
    """A saved kit tree: the shipped rubric, a solo files-forge sidecar's settings."""
    root = tmp_path / "kit"
    put(root, "evals/rubric.toml", (KIT_ROOT / "evals" / "rubric.toml").read_text("utf-8"))
    put(
        root,
        "agk.toml",
        'version = "0.66.0"\nreview_mode = "solo"\n\n[personal]\nforge = "files"\n',
    )
    return root


def record(n: int, product: str = "booking-web", score: int | None = None, **over) -> dict:
    data = {
        "product": product,
        "run": n,
        "kit": {"version": "0.66.0", "sha": "a" * 40},
        "tier": "strongest",
        "models": ["model-a"],
        "status": "complete",
        "objective": {"tests_passed": 10 + n, "tests_failed": 0, "accessibility": "not-run"},
        "process": {"questions": 2, "records": 5, "rounds": 1, "minutes": 90},
        "cost": {
            "input": 1000,
            "cache_write": 10,
            "cache_read": 100,
            "output": 50,
            "other": 0,
            "total": 1160,
            "usd": 3.0 * n,
        },
        "review": {layer: (n + 2 if score is None else score) for layer in LAYERS},
        "accepted": ["AC1", "AC2", "AC3"],
    }
    data.update(over)
    return data


def runs(root: Path, records: list[dict]) -> Path:
    folder = root / "runs"
    for rec in records:
        put(folder, f"{rec['product']}/run-{rec['run']}.json", json.dumps(rec))
    return folder


def three(product: str = "booking-web", score: int | None = None) -> list[dict]:
    return [record(n, product, score) for n in (1, 2, 3)]


def accepted_record(root: Path, day: str, score: int) -> Path:
    """A record written from saved runs and set accepted on a yes, as `accept` does."""
    folder = runs(root / day, three("booking-web", score) + three("payments-api", score))
    assert eval_record.write(root, folder, day)[0] == 0
    said = put(root, f"said-{day}.txt", "Yes\n")
    assert eval_record.accept(root, day, said, SAID_AT, None, gh_never)[0] == 0
    return root / eval_record.FOLDER / f"{day}.md"


def gh_never(*a, **k):
    raise AssertionError("a GitHub call was made")


def lines_of(root: Path, day: str = DAY) -> list[str]:
    return (root / eval_record.FOLDER / f"{day}.md").read_text("utf-8").splitlines()


def test_ac7_write_gives_every_line_of_the_record(kit):
    """REQ-084 AC7: SPEC-0077 rule 10 (answer 1: the form of the record)."""
    folder = runs(kit, three() + three("payments-api"))
    code, said = eval_record.write(kit, folder, DAY)
    assert code == 0, said
    text = lines_of(kit)
    digest = hashlib.sha256((kit / "evals" / "rubric.toml").read_bytes()).hexdigest()
    assert text[0] == f"# Eval record {DAY}"
    for line in (
        "- Status: proposed",
        f"- Kit: 0.66.0 at {'a' * 40}",
        f"- Rubric: {digest}",
        "- Tolerance: 0",
        "- Cost per accepted feature: 2.00 usd",
        "- Compared with: none (first record)",
        "- Regressions: none",
        "| product | layer | run 1 | run 2 | run 3 | median |",
        "| booking-web | problem | 3 | 4 | 5 | 4 |",
        "| payments-api | code | 3 | 4 | 5 | 4 |",
        "| booking-web | objective.tests_passed | 11 | 12 | 13 | 12 |",
        "| booking-web | process.questions | 2 | 2 | 2 | 2 |",
        "| booking-web | cost.usd | 3 | 6 | 9 | 6 |",
        "| booking-web | objective.accessibility | not-run | not-run | not-run | - |",
    ):
        assert line in text, line


def test_ac7_an_incomplete_run_is_shown_with_its_stage_never_0(kit):
    """REQ-084 AC7: SPEC-0077 rules 9 and 10 (answer 1, `Q-PH-2`)."""
    broken = record(2, status="incomplete", stage="review", review={}, accepted=[])
    folder = runs(kit, [record(1), broken, record(3)])
    assert eval_record.write(kit, folder, DAY)[0] == 0
    text = lines_of(kit)
    assert "| booking-web | problem | 3 | incomplete (review) | 5 | 4 |" in text
    assert "- Regressions:" in text and "- booking-web incomplete review" in text
    scored = [line for line in text if any(f"| {layer} |" in line for layer in LAYERS)]
    assert len(scored) == 8 and not any("| 0 |" in line for line in scored)


def test_ac7_compare_names_the_product_the_layer_and_the_score_past_tolerance():
    """REQ-084 AC7: SPEC-0077 rule 10 (answer 2)."""
    last = {"booking-web": {"problem": 5.0, "code": 4.0}, "payments-api": {"data": 3.0}}
    new = {"booking-web": {"problem": 3.0, "code": 4.0}, "web-new": {"problem": 1.0}}
    assert eval_record.compare(new, last, 1) == [
        "booking-web problem 3 (was 5, tolerance 1)",
        "payments-api data missing",
    ]
    assert eval_record.compare(new, last, 2) == ["payments-api data missing"]
    assert eval_record.compare(new, None, 0) == []


def test_ac7_three_runs_within_tolerance_give_no_regression(kit):
    """REQ-084 AC7: SPEC-0077 rule 15 (three runs differ by at most `tolerance`)."""
    accepted_record(kit, LAST, 5)
    rubric = kit / "evals" / "rubric.toml"
    rubric.write_text(rubric.read_text("utf-8").replace("tolerance = 0", "tolerance = 1"), "utf-8")
    folder = runs(kit, three(score=4) + three("payments-api", 4))
    # a changed rubric is refused at accept, never at write; the comparison reads `tolerance` today
    assert eval_record.write(kit, folder, DAY)[0] == 0
    assert "- Regressions: none" in lines_of(kit)
    assert f"- Compared with: {LAST}" in lines_of(kit)


def test_ac7_a_median_below_the_last_beyond_tolerance_is_a_regression(kit):
    """REQ-084 AC7: SPEC-0077 rule 10 (`Measured:` after: product, layer, score)."""
    accepted_record(kit, LAST, 5)
    folder = runs(kit, three(score=4) + three("payments-api", 5))
    assert eval_record.write(kit, folder, DAY)[0] == 0
    text = lines_of(kit)
    assert "- booking-web problem 4 (was 5, tolerance 0)" in text
    assert "- Regressions: none" not in text


def test_ac7_a_first_record_states_none_for_each_product(kit):
    """REQ-084 AC7: SPEC-0077 rule 10 (brief #2364 answer 5: compared with nothing, and says so)."""
    folder = runs(kit, three() + three("voice-notes-mobile"))
    assert eval_record.write(kit, folder, DAY)[0] == 0
    found = [x for x in lines_of(kit) if x.startswith("- Compared with:")]
    assert found == [
        "- Compared with: none (first record)",
        "- Compared with: none for booking-web",
        "- Compared with: none for voice-notes-mobile",
    ]
    assert eval_record.parse("\n".join(lines_of(kit)))["medians"]  # the record keeps its form


def test_ac7_a_product_the_last_record_lacks_is_compared_with_none(kit):
    """REQ-084 AC7: SPEC-0077 rule 10 (brief #2364 answer 5: a new product is never compared
    silently with a record that never held it; a held product names the record alone)."""
    accepted_record(kit, LAST, 5)
    folder = runs(kit, three(score=5) + three("payments-api", 5) + three("voice-notes-mobile", 2))
    assert eval_record.write(kit, folder, DAY)[0] == 0
    text = lines_of(kit)
    found = [x for x in text if x.startswith("- Compared with:")]
    assert found == [f"- Compared with: {LAST}", "- Compared with: none for voice-notes-mobile"]
    assert "- Regressions: none" in text
    assert eval_record.parse("\n".join(text))["regressions"] == []


@pytest.mark.parametrize("value", ["-1", "7", "true", '"1"', None])
def test_ac8_a_bad_tolerance_is_refused_naming_tolerance(kit, value):
    """REQ-084 AC8: SPEC-0077 rule 10 (answer 6: `tolerance`, never the value)."""
    rubric = kit / "evals" / "rubric.toml"
    text = rubric.read_text("utf-8")
    new = "" if value is None else f"tolerance = {value}"
    rubric.write_text(text.replace("tolerance = 0", new), "utf-8")
    code, said = eval_record.write(kit, runs(kit, three()), DAY)
    assert code == 1
    assert said == ["refused: evals/rubric.toml (setting: tolerance)"]
    assert not (kit / eval_record.FOLDER).exists()


def test_ac7_write_never_overwrites_and_refuses_runs_out_of_form(kit):
    """REQ-084 AC7: SPEC-0077 rule 10 (answer 7: an existing record; runs of another rubric)."""
    folder = runs(kit, three())
    assert eval_record.write(kit, folder, DAY)[0] == 0
    code, said = eval_record.write(kit, folder, DAY)
    assert code == 1 and said == [
        "refused: a record exists for the date (path class: docs/runs/evals/)"
    ]
    old = record(1, review={layer: 3 for layer in LAYERS[:-1]})
    other = runs(kit / "old", [old, record(2), record(3)])
    code, said = eval_record.write(kit, other, "2026-11-28")
    assert code == 1 and said[-1] == eval_record.BAD_RUNS


def test_ac8_accept_on_a_yes_writes_the_status_the_line_and_one_setup_entry(kit):
    """REQ-084 AC8: SPEC-0077 rules 10 and 12 (answer 3; `forge = "files"` posts nothing)."""
    assert eval_record.write(kit, runs(kit, three()), DAY)[0] == 0
    said = put(kit, "said.txt", "Yes\n")
    code, out = eval_record.accept(kit, DAY, said, SAID_AT, "someone", gh_never)
    assert code == 0, out
    text = lines_of(kit)
    assert "- Status: accepted" in text
    assert f'- Accepted: the person said "Yes" at {SAID_AT}' in text
    memory = (kit / "docs" / "runs" / "steward" / "memory.md").read_text("utf-8")
    assert memory.count("Setup: eval-record") == 1
    assert (
        f'Setup: eval-record {DAY}: accepted because the person said "Yes" at {SAID_AT}' in memory
    )
    assert eval_record.accepted(kit)[0] == DAY


@pytest.mark.parametrize("words", ["maybe later", "", "Yes, but change the rubric first"])
def test_ac8_any_other_reply_writes_nothing(kit, words):
    """REQ-084 AC8: SPEC-0077 rule 10 (answer 3: any other reply changes no file)."""
    assert eval_record.write(kit, runs(kit, three()), DAY)[0] == 0
    before = lines_of(kit)
    code, out = eval_record.accept(kit, DAY, put(kit, "said.txt", words), SAID_AT, None, gh_never)
    assert code == 1 and out == [f"eval-record {DAY}: not accepted"]
    assert lines_of(kit) == before
    assert not (kit / "docs" / "runs" / "steward").exists()
    assert eval_record.accepted(kit) is None


def test_ac8_a_session_the_conductor_started_accepts_nothing(kit, monkeypatch):
    """REQ-084 AC8: SPEC-0077 rule 10 (principle 2: `AGK_STEWARD_START`)."""
    assert eval_record.write(kit, runs(kit, three()), DAY)[0] == 0
    monkeypatch.setenv("AGK_STEWARD_START", "conductor")
    code, out = eval_record.accept(kit, DAY, put(kit, "s.txt", "Yes"), SAID_AT, None, gh_never)
    assert code == 2 and "(setting: AGK_STEWARD_START)" in out[0]
    assert "- Status: proposed" in lines_of(kit)


def test_ac8_in_team_mode_only_a_spec_approver_accepts(kit, monkeypatch):
    """REQ-084 AC8: SPEC-0077 rules 10 and 12 (answer 6: `review_mode = "team"`)."""
    monkeypatch.setattr(steward_owner, "review_mode", lambda root: "team")
    monkeypatch.setattr(eval_record, "review_mode", lambda root: "team")
    monkeypatch.setattr("reviewers.spec_approvers", lambda root: ["approver-a"])
    assert eval_record.write(kit, runs(kit, three()), DAY)[0] == 0
    said = put(kit, "said.txt", "Yes")
    code, out = eval_record.accept(kit, DAY, said, SAID_AT, "someone-else", gh_never)
    assert code == 2 and "(setting: spec_approvers)" in out[0]
    assert eval_record.accept(kit, DAY, said, SAID_AT, "approver-a", gh_never)[0] == 0
    assert f'- Accepted: the person said "Yes" at {SAID_AT} (by approver-a)' in lines_of(kit)


def test_ac8_accept_refuses_a_regressed_an_accepted_or_a_rerubricked_record(kit):
    """REQ-084 AC8: SPEC-0077 rule 10 (answer 3, `Q-PH-4`)."""
    accepted_record(kit, LAST, 5)
    said = put(kit, "said.txt", "Yes")
    code, out = eval_record.accept(kit, LAST, said, SAID_AT, None, gh_never)
    assert code == 1 and out == ["refused: the record is already accepted (SPEC-0077 rule 10)"]
    assert eval_record.write(kit, runs(kit, three(score=4) + three("payments-api", 5)), DAY)[0] == 0
    code, out = eval_record.accept(kit, DAY, said, SAID_AT, None, gh_never)
    assert code == 1 and out == [
        "refused: a record with a regression is never accepted (SPEC-0077 rule 10)"
    ]
    day = "2026-11-28"
    assert (
        eval_record.write(kit, runs(kit / day, three(score=5) + three("payments-api", 5)), day)[0]
        == 0
    )
    rubric = kit / "evals" / "rubric.toml"
    rubric.write_text(rubric.read_text("utf-8") + "\n", "utf-8")
    code, out = eval_record.accept(kit, day, said, SAID_AT, None, gh_never)
    assert code == 1 and out == [
        "refused: the record was scored on another rubric (path class: evals/)"
    ]
    assert eval_record.accepted(kit)[0] == LAST


def test_ac7_accepted_is_the_newest_well_formed_accepted_record(kit):
    """REQ-084 AC7: SPEC-0077 rule 10 (answer 7: two records, a record out of form)."""
    accepted_record(kit, LAST, 5)
    accepted_record(kit, DAY, 5)
    assert eval_record.accepted(kit)[0] == DAY
    path = kit / eval_record.FOLDER / f"{DAY}.md"
    path.write_text(path.read_text("utf-8").replace("| 5 |\n", "| 9 |\n", 1), "utf-8")
    assert eval_record.accepted(kit)[0] == LAST
    assert eval_record.accepted(kit / "nowhere") is None


# --- the release (answer 4 (a)) -----------------------------------------------------------------

RELEASE = KIT_ROOT / "scripts" / "agk" / "check_release.py"
OLD_LOG = (
    "# Changelog\n\n## Unreleased\n\n- #5 a change\n\n## 1.0.0 (2026-11-01)\n\n- #1 the start\n"
)
NEW_LOG = (
    "# Changelog\n\n## Unreleased\n\n## 1.1.0 (2026-11-28)\n\n- #5 a change\n\n"
    "## 1.0.0 (2026-11-01)\n\n- #1 the start\n"
)


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def versions(root: Path, version: str, mode: str = "flow") -> None:
    put(root, "agk.toml", f'version = "{version}"\npr_mode = "{mode}"\nreview_mode = "solo"\n')
    put(root, "kit/manifest.json", json.dumps({"kit_version": version}))
    put(root, ".claude-plugin/plugin.json", json.dumps({"name": "agk", "version": version}))


def release_tree(tmp_path: Path, evals: bool, record_day: str | None, mode: str = "flow") -> Path:
    root = tmp_path / "rel"
    root.mkdir()
    for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@example.invalid")):
        git(root, *args)
    git(root, "config", "user.name", "t")
    git(root, "config", "commit.gpgsign", "false")
    versions(root, "1.0.0")
    put(root, "CHANGELOG.md", OLD_LOG)
    put(root, "kit/hashes.json", "{}\n")
    put(root, "scripts/agk/check_release.py", "# on the base\n")
    if evals:
        put(root, "evals/rubric.toml", (KIT_ROOT / "evals" / "rubric.toml").read_text("utf-8"))
    if record_day:
        put(
            root,
            "agk.toml",
            'version = "1.0.0"\nreview_mode = "solo"\n\n[personal]\nforge = "files"\n',
        )
        accepted_record(root, record_day, 5)
        shutil.rmtree(root / record_day)
        versions(root, "1.0.0")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "base")
    git(root, "switch", "-q", "-c", "release")
    versions(root, "1.1.0", mode)
    put(root, "CHANGELOG.md", NEW_LOG)
    put(root, "kit/hashes.json", '{"new": 1}\n')
    return root


def check_release(root: Path) -> subprocess.CompletedProcess:
    base = subprocess.run(
        ["git", "rev-parse", "main"], cwd=root, capture_output=True, text=True, check=True
    ).stdout.strip()
    env = {"PATH": "/usr/bin:/bin", "HOME": str(root), "AGK_BASE": base}
    return subprocess.run(
        [sys.executable, str(RELEASE)], cwd=root, capture_output=True, text=True, env=env
    )


def test_ac7_a_release_with_evals_and_no_accepted_record_fails(tmp_path):
    """REQ-084 AC7: SPEC-0077 rule 10 (`Measured:` after: one FAIL naming rule 10)."""
    proc = check_release(release_tree(tmp_path, True, None))
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert proc.stdout.strip() == (
        "FAIL release: SPEC-0077 rule 10: a release pull request needs an accepted eval record"
        " (path class docs/runs/evals/)"
    )


def test_ac7_a_release_with_an_accepted_record_after_the_last_release_passes(tmp_path):
    """REQ-084 AC7: SPEC-0077 rule 10 (answer 4 (a))."""
    proc = check_release(release_tree(tmp_path, True, "2026-11-02"))
    assert (proc.returncode, proc.stdout) == (0, "ok release\n"), proc.stdout + proc.stderr


def test_ac7_a_record_older_than_the_last_release_does_not_count(tmp_path):
    """REQ-084 AC7: SPEC-0077 rule 10 (answer 4 (a): on or after the newest release heading)."""
    proc = check_release(release_tree(tmp_path, True, "2026-10-30"))
    assert proc.returncode == 1 and "SPEC-0077 rule 10" in proc.stdout


@pytest.mark.parametrize(("evals", "mode"), [(False, "flow"), (True, "strict")])
def test_ac8_no_evals_or_strict_mode_checks_as_today(tmp_path, evals, mode):
    """REQ-084 AC8: SPEC-0077 rule 12 (`Q-PH-1`: no `evals/` on the base, or strict mode)."""
    proc = check_release(release_tree(tmp_path, evals, None, mode))
    assert (proc.returncode, proc.stdout) == (0, "ok release\n"), proc.stdout + proc.stderr


# --- the curated pack (answer 4 (b)) --------------------------------------------------------------


def pack(root: Path, tier: str, evals: str | None) -> Path:
    folder = root / "config" / "packs" / "pack-a"
    body = put(folder, "playbooks/a.md", '# A\n\n- basis = "expected"\n')
    digest = hashlib.sha256(body.read_bytes()).hexdigest()
    manifest = (
        'format = 1\nid = "pack-a"\nversion = "1.0.0"\npublisher = "Example"\n'
        f'tier = "{tier}"\nlicence = "MIT"\nsource = "https://example.com/pack-a"\n'
        'kit = ">=0.1.0"\n'
        'as_of = "2026-11-01"\nreviewed = "2026-11-01 by the maintainers"\nkinds = ["playbooks"]\n'
        + (f'evals = "{evals}"\n' if evals else "")
        + f'[files]\n"playbooks/a.md" = "{digest}"\n[permissions]\n'
    )
    put(folder, "agk-pack.toml", manifest)
    return folder


CURATED = "rule 10: config/packs/pack-a: a curated pack needs an accepted eval record (key: evals)"


def test_ac7_a_curated_pack_needs_an_accepted_record_only_where_evals_exist(kit, tmp_path):
    """REQ-084 AC7: SPEC-0077 rule 10 (answer 4 (b), `Q-PH-5`)."""
    folder = pack(kit, "curated", None)
    assert f"{CURATED}" in check_packs.problems(folder, kit)
    day = accepted_record(kit, LAST, 5).name
    named = pack(kit, "curated", f"docs/runs/evals/{day}")
    assert CURATED not in check_packs.problems(named, kit)
    assert CURATED not in check_packs.problems(pack(kit, "community", None), kit)
    project = tmp_path / "project"
    assert CURATED not in check_packs.problems(pack(project, "curated", None), project)


# --- the class stays closed (answer 9) ------------------------------------------------------------


def test_ac8_only_eval_record_writes_or_reads_the_records():
    """REQ-084 AC8: SPEC-0077 rule 16 (answer 9: one writer, one reader)."""
    folder = re.compile(r"docs/runs/evals|Status: accepted")
    for path in (KIT_ROOT / "scripts" / "agk").rglob("*.py"):
        if path.name != "eval_record.py":
            assert not folder.search(path.read_text("utf-8")), path.name
    for name in ("check_release.py", "check_packs.py", "scorecard.py"):
        text = (KIT_ROOT / "scripts" / "agk" / name).read_text("utf-8")
        assert "eval_record.accepted(" in text, name


def test_ac8_the_script_is_kit_only_and_refuses_outside_the_kit(tmp_path):
    """REQ-084 AC8: SPEC-0077 rule 12 (answer 6: `[kit] layout`, never installed)."""
    copy = tmp_path / "scripts" / "agk"
    copy.mkdir(parents=True)
    shutil.copy(KIT_ROOT / "scripts" / "agk" / "eval_record.py", copy)
    proc = subprocess.run(
        [sys.executable, str(copy / "eval_record.py"), "write", "--runs", str(tmp_path)],
        capture_output=True,
        text=True,
        env={"PATH": "/usr/bin:/bin"},
    )
    assert proc.returncode == 2 and "(path class: evals/)" in proc.stderr


def test_ac8_write_prices_a_saved_two_model_run_at_most_as_the_median_does(kit):
    """REQ-084 AC8: brief #2172 answer 5 (`write` uses the median's pricing; no run rewritten)."""
    prices = "[cost.prices.model-a]\ninput = 1\noutput = 2\n"
    prices += "[cost.prices.model-b]\ninput = 3\noutput = 4\n"
    put(kit, "agk.toml", (kit / "agk.toml").read_text("utf-8") + prices)
    cost = {"input": 1_000_000, "cache_write": 0, "cache_read": 0, "output": 1_000_000}
    cost.update(other="unknown", total=2_000_000, usd="not priced (setting: cost.prices)")
    old = [
        record(n, p, models=["model-a", "model-b"], cost=dict(cost))
        for p in ("booking-web", "payments-api")
        for n in (1, 2, 3)
    ]
    folder = runs(kit, old)
    before = {p: p.read_bytes() for p in folder.rglob("*.json")}
    code, said = eval_record.write(kit, folder, DAY)
    assert code == 0, said
    assert "- Cost per accepted feature: at most 2.33 usd (priced at median)" in lines_of(kit)
    assert {p: p.read_bytes() for p in folder.rglob("*.json")} == before


# --- the gate, consistency and spread (brief #2346, ADR-0970) -----------------------------------


def field(root: Path, name: str, day: str = DAY) -> str:
    found = [x for x in lines_of(root, day) if x.startswith(f"- {name}: ")]
    assert len(found) == 1, (name, found)
    return found[0][len(f"- {name}: ") :]


def scored(product: str, scores: tuple[int, int, int], **over) -> list[dict]:
    return [record(n, product, s, **over) for n, s in zip((1, 2, 3), scores, strict=True)]


def test_ac8_a_clean_tree_against_its_baseline_is_ship(kit):
    """REQ-084 AC8: SPEC-0077 rule 10 (brief #2346 answer 1: SHIP)."""
    accepted_record(kit, LAST, 4)
    folder = runs(kit, three(score=4) + three("payments-api", 4))
    assert eval_record.write(kit, folder, DAY)[0] == 0
    assert field(kit, "Gate") == "SHIP"
    assert field(kit, "Consistency") == (
        "booking-web pass@3 3/3 pass^3 3/3 (was pass@3 3/3 pass^3 3/3);"
        " payments-api pass@3 3/3 pass^3 3/3 (was pass@3 3/3 pass^3 3/3)"
    )
    text = lines_of(kit)
    assert text.index("- Consistency: " + field(kit, "Consistency")) < text.index(
        "- Regressions: none"
    )


def test_ac8_a_fall_in_every_run_is_hold_naming_product_layer_score_runs_and_spread(kit):
    """REQ-084 AC8: SPEC-0077 rule 10 (brief #2346 answer 1: HOLD, in all three runs)."""
    accepted_record(kit, LAST, 5)
    folder = runs(kit, scored("booking-web", (3, 3, 3)) + three("payments-api", 5))
    assert eval_record.write(kit, folder, DAY)[0] == 0
    gate = field(kit, "Gate")
    assert gate.startswith("HOLD (booking-web problem 3 (was 5) runs 3/3/3 spread 0 in all three")
    assert "- booking-web problem 3 (was 5, tolerance 0)" in lines_of(kit)


def test_ac8_a_flaky_slice_is_hold_with_mixed_runs_and_rerun_fresh(kit):
    """REQ-084 AC8: SPEC-0077 rule 10 (brief #2346 answer 9: 4/4/5 against 5)."""
    accepted_record(kit, LAST, 5)
    folder = runs(kit, scored("booking-web", (4, 4, 5)) + three("payments-api", 5))
    assert eval_record.write(kit, folder, DAY)[0] == 0
    gate = field(kit, "Gate")
    assert (
        "booking-web usability 4 (was 5) runs 4/4/5 spread 1 mixed runs: re-run with --fresh"
        in gate
    )
    assert gate.startswith("HOLD (")
    rec = eval_record.parse("\n".join(lines_of(kit)))
    assert rec["gate"] == gate and all(r.startswith("booking-web ") for r in rec["regressions"])
    assert not any(r.startswith(("Gate", "Consistency")) for r in rec["regressions"])


def test_ac8_the_first_record_is_review_never_ship(kit):
    """REQ-084 AC8: SPEC-0077 rule 10 (brief #2346 answer 1: missing evidence is REVIEW)."""
    folder = runs(kit, three(score=4) + three("payments-api", 4))
    assert eval_record.write(kit, folder, DAY)[0] == 0
    assert field(kit, "Gate") == "REVIEW (first record)"
    assert field(kit, "Consistency") == (
        "booking-web pass@3 3/3 pass^3 3/3; payments-api pass@3 3/3 pass^3 3/3"
    )


def test_ac8_a_baseline_on_another_rubric_is_review_naming_its_date(kit):
    """REQ-084 AC8: SPEC-0077 rule 10 (brief #2346 answer 1: the 2026-12-04 gap)."""
    accepted_record(kit, LAST, 4)
    rubric = kit / "evals" / "rubric.toml"
    rubric.write_text(rubric.read_text("utf-8") + "# an invented change\n", "utf-8")
    folder = runs(kit, three(score=4) + three("payments-api", 4))
    assert eval_record.write(kit, folder, DAY)[0] == 0
    assert field(kit, "Gate") == f"REVIEW (rubric changed since {LAST})"


def test_ac8_an_unknown_cost_or_objective_figure_is_review(kit):
    """REQ-084 AC8: SPEC-0077 rule 15 (brief #2346 answer 1: never a silent SHIP)."""
    accepted_record(kit, LAST, 4)
    cost = {**record(1)["cost"], "usd": "unknown"}
    objective = {"tests_passed": "unknown", "tests_failed": 0}
    folder = runs(
        kit,
        scored("booking-web", (4, 4, 4), cost=cost, objective=objective) + three("payments-api", 4),
    )
    assert eval_record.write(kit, folder, DAY)[0] == 0
    assert field(kit, "Gate") == (
        "REVIEW (cost per accepted feature unknown; objective booking-web tests_passed unknown)"
    )


def test_ac8_pass_at_3_and_pass_hat_3_count_the_products_acceptance_ids(kit):
    """REQ-084 AC8: SPEC-0077 rule 9 (brief #2346 answer 2: k = 3, never HOLD by itself)."""
    accepted_record(kit, LAST, 4)
    rows = "".join(f'[[acceptance]]\nid = "AC{n}"\n' for n in (1, 2, 3, 4))
    put(kit, "evals/booking-web/product.toml", rows)
    kinds = (["AC1", "AC2"], ["AC1", "AC3"], ["AC1"])
    recs = [record(n, score=4, accepted=a) for n, a in zip((1, 2, 3), kinds, strict=True)]
    folder = runs(kit, recs + three("payments-api", 4))
    assert eval_record.write(kit, folder, DAY)[0] == 0
    assert field(kit, "Consistency").startswith(
        "booking-web pass@3 3/4 pass^3 1/4 (was pass@3 3/3 pass^3 3/3); payments-api"
    )
    assert not field(kit, "Gate").startswith("HOLD")


def test_ac8_the_spread_lines_name_each_differing_slice_and_the_baselines_largest(kit):
    """REQ-084 AC8: SPEC-0077 rule 15 (brief #2346 answer 3: evidence, tolerance unchanged)."""
    accepted_record(kit, LAST, 4)
    path = kit / eval_record.FOLDER / f"{LAST}.md"
    text = path.read_text("utf-8").replace(
        "| booking-web | data | 4 | 4 | 4 | 4 |", "| booking-web | data | 3 | 4 | 6 | 4 |"
    )
    path.write_text(text, "utf-8")
    folder = runs(kit, scored("booking-web", (4, 5, 4)) + three("payments-api", 4))
    lines = eval_record.spread_lines(kit, folder)
    assert "spread: booking-web problem runs 4/5/4 spread 1" in lines
    assert not any("payments-api" in x for x in lines)
    assert lines[-1].startswith(
        "spread: largest per layer over the last accepted record: problem 0"
    )
    assert "data 3" in lines[-1]
    assert eval_record.tolerance(kit) == 0


def test_ac8_a_record_written_before_the_gate_parses_and_is_accepted_as_today(kit):
    """REQ-084 AC8: SPEC-0077 rule 10 (brief #2346 answer 9: an old record)."""
    path = accepted_record(kit, LAST, 4)
    lines = [x for x in path.read_text("utf-8").splitlines()]
    old = [x for x in lines if not x.startswith(("- Gate:", "- Consistency:"))]
    path.write_text("\n".join(old) + "\n", "utf-8")
    rec = eval_record.accepted(kit)
    assert rec[0] == LAST and rec[1]["gate"] is None and rec[1]["regressions"] == []
    folder = runs(kit, three(score=4) + three("payments-api", 4))
    assert eval_record.write(kit, folder, DAY)[0] == 0
    assert field(kit, "Gate") == "SHIP"  # no pass^3 baseline is never 0
    assert "(was" not in field(kit, "Consistency")


# --- brief #2347 (ADR-0971): accept from the owner's posted `Accept: eval-record` line --------

PR_LINK = "https://example.com/acme/kit/pull/8"
SAID = "2026-11-27T19:30Z"
KEPT: list = []  # the `Setup` entries `steward.record` was given


@pytest.fixture
def posted(tmp_path: Path, monkeypatch) -> Path:
    """A kit checkout in solo mode with one person (no `[personal]`), the proposed record of DAY
    committed at HEAD; `steward.record` kept, never posted."""
    root = tmp_path / "posted"
    put(root, "evals/rubric.toml", (KIT_ROOT / "evals" / "rubric.toml").read_text("utf-8"))
    put(root, "agk.toml", 'version = "0.66.0"\nreview_mode = "solo"\n')
    put(
        root,
        "config/reviewers.yaml",
        "version: 1\nverdict_authors: [boss]\nspec_approvers: [boss]\n",
    )
    for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@example.invalid")):
        git(root, *args)
    git(root, "config", "user.name", "t")
    git(root, "config", "commit.gpgsign", "false")
    assert eval_record.write(root, runs(tmp_path, three()), DAY)[0] == 0
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "record")
    KEPT.clear()
    monkeypatch.setattr(
        "steward.record", lambda r, kind, text, gh: KEPT.append((kind, text)) or (0, ["recorded"])
    )
    return root


def head_of(root: Path) -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, check=True
    ).stdout.strip()


def comment(root: Path, words: str = "Yes, go ahead.", day: str = DAY, head: str | None = None,
            login: str = "boss", app: str | None = "claude", who: bool = True) -> dict:  # fmt: skip
    """The saved GET of the posted line: as `steward_owner.approve` writes it."""
    head = head or head_of(root)
    lines = [
        f"Accept: eval-record {day} {head}",
        f'Owner said ({SAID}): "{words}"',
        f'Asked (2026-11-27T19:20Z): "Accept the evaluation?" {PR_LINK}#issuecomment-41 {head}',
        *(["Who: ProductOwner"] if who else []),
    ]
    mark = {"performed_via_github_app": {"slug": app}} if app else {}
    return {"id": 42, "body": "\n".join(lines) + "\n", "user": {"login": login}, **mark}


class Fetch:
    """`session.gh` for the one GET of comment 42; every call kept."""

    def __init__(self, item) -> None:
        self.item, self.calls = item, []

    def __call__(self, endpoint: str, *extra: str, method: str = "GET"):
        self.calls.append((method, endpoint))
        assert method == "GET" and endpoint == "repos/acme/kit/issues/comments/42"
        return self.item


def accept_posted(root: Path, item, by: str | None = None) -> tuple[int, list[str], Fetch]:
    fetch = Fetch(item)
    code, out = eval_record.accept_posted(root, DAY, "42", by, gh_never, fetch, "acme/kit")
    return code, out, fetch


def test_ac8_accept_comment_takes_the_solo_chat_yes_for_the_head(posted):
    """REQ-084 AC8: brief #2347 answer 2, one GET; the words and time of its `Owner said` line;
    the `Setup` entry and `- Status: accepted`, as `accept --said` writes them."""
    code, out, fetch = accept_posted(posted, comment(posted))
    assert code == 0, out
    assert fetch.calls == [("GET", "repos/acme/kit/issues/comments/42")]
    text = lines_of(posted)
    assert "- Status: accepted" in text
    line = f'the person said "Yes, go ahead." at {SAID} (comment 42)'
    assert f"- Accepted: {line}" in text
    assert KEPT == [("Setup", f"eval-record {DAY}: accepted because {line}")]
    assert eval_record.accepted(posted)[0] == DAY


@pytest.mark.parametrize(
    "over",
    [
        {"head": "b" * 40},
        {"day": LAST},
        {"login": "someone-else"},
        {"who": False},
    ],
)
def test_ac8_accept_comment_refuses_another_head_date_author_or_form(posted, over):
    """REQ-084 AC8: brief #2347 answers 2 and 7, a line naming another head or date, a post by
    anyone but the solo person, or one without its closing lines changes no file."""
    before = lines_of(posted)
    code, out, _ = accept_posted(posted, comment(posted, **over))
    assert code in (1, 2) and out[0].startswith("refused:"), out
    assert "(option: --comment)" in out[0] or "(SPEC-0077 rule 10)" in out[0]
    assert lines_of(posted) == before and KEPT == []


def test_ac8_accept_comment_refuses_a_non_yes_and_an_unreadable_comment(posted):
    """REQ-084 AC8: brief #2347 answer 2, a reply that is not a plain yes, or a comment that
    cannot be read, changes no file."""
    before = lines_of(posted)
    code, out, _ = accept_posted(posted, comment(posted, words="maybe later"))
    assert code == 1 and out == [f"eval-record {DAY}: not accepted"]
    code, out, _ = accept_posted(posted, None)
    assert code == 2 and "(option: --comment)" in out[0]
    assert lines_of(posted) == before and KEPT == []


def test_ac8_accept_comment_under_github_approvals_counts_no_app_post(posted):
    """REQ-084 AC8: brief #2347 answers 2 and 5, `[steward] approvals = "github"`: the steward's
    app-marked post is not a chat yes (`reviewers.chat_yes`), so it accepts nothing."""
    put(
        posted,
        "agk.toml",
        'version = "0.66.0"\nreview_mode = "solo"\n\n[steward]\napprovals = "github"\n',
    )
    code, out, _ = accept_posted(posted, comment(posted))
    assert code == 2 and "(SPEC-0077 rule 10)" in out[0] and KEPT == []


def test_ac8_accept_comment_in_team_mode_counts_only_a_spec_approvers_own_post(posted, monkeypatch):
    """REQ-084 AC8: brief #2347 answers 2 and 5, team mode: the post's author must be the
    `spec_approvers` login `--by` names, posted from their own account."""
    put(posted, "agk.toml", 'version = "0.66.0"\nreview_mode = "team"\n')
    monkeypatch.setattr("reviewers.spec_approvers", lambda root: ["approver-a"])
    own = comment(posted, login="approver-a", app=None, who=False)
    code, out, _ = accept_posted(posted, own, by="someone-else")
    assert code == 2 and "(setting: spec_approvers)" in out[0]
    code, out, _ = accept_posted(
        posted, comment(posted, login="approver-a", who=False), "approver-a"
    )
    assert code == 2 and "(setting: spec_approvers)" in out[0]  # posted through an agent app
    code, out, _ = accept_posted(posted, own, by="approver-a")
    assert code == 0, out
    assert any(x.endswith("(by approver-a) (comment 42)") for x in lines_of(posted))


def test_ac8_accept_comment_refuses_a_regression_and_personal_mode_before_any_read(posted, kit):
    """REQ-084 AC8: brief #2347 answers 2 and 5, a record with a regression and `[personal]`
    (`forge = "files"`) are refused before the GET, naming the rule and the setting."""
    path = posted / eval_record.FOLDER / f"{DAY}.md"
    path.write_text(
        path.read_text("utf-8").replace(
            "- Regressions: none", "- Regressions:\n- booking-web problem 2 (was 4)"
        ),
        "utf-8",
    )
    code, out, fetch = accept_posted(posted, comment(posted))
    assert code == 1 and out == [eval_record.REGRESSED] and fetch.calls == []
    assert eval_record.write(kit, runs(kit, three()), DAY)[0] == 0
    fetch = Fetch(None)
    code, out = eval_record.accept_posted(kit, DAY, "42", None, gh_never, fetch, "acme/kit")
    assert code == 2 and "(setting: [personal])" in out[0] and fetch.calls == []


def test_ac8_the_cli_takes_comment_or_said_never_both(posted, monkeypatch, capsys):
    """REQ-084 AC8: brief #2347 answer 2, `accept <date> --comment <id> [--by LOGIN]` reads the
    comment; `--said` stays; both together are refused as usage."""
    put(posted, "kit/manifest.json", "{}\n")
    monkeypatch.setattr(eval_record, "KIT", posted)
    fetch = Fetch(comment(posted))
    monkeypatch.setattr("session.gh", fetch)
    monkeypatch.setattr("session.repo_name", lambda root: "acme/kit")
    said = put(posted, "said.txt", "Yes\n")
    both = ["accept", DAY, "--comment", "42", "--said", str(said), "--at", SAID_AT]
    assert eval_record.main(both) == 2 and "usage:" in capsys.readouterr().err
    assert eval_record.main(["accept", DAY, "--comment", "x"]) == 2
    assert eval_record.main(["accept", DAY, "--comment", "42"]) == 0
    assert "- Status: accepted" in lines_of(posted)
