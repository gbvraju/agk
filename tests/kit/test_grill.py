"""Tests of `grill.py questions` (SPEC-0073 rules 2, 3 and 11; REQ-080 AC1 and AC7; brief #1933).

`grill.py questions [--depth D] [--playbook KIND] [--answers FILE] [--root DIR]` prints the grill
items to ask, in order: the items of `default.toml` at or below the depth, then the work type's own
items, then `success` among the critical items. Each is printed as `<id> (critical|-) <text>` with
a `Recommended: <steward fills>` line after a choice and an `Ask open: ...` line after a fact
(amendment 279, brief #2275), and the last line is `budget: <n>`, the depth's checkpoint. It
never prints an id the answers file holds. Without `--depth` it reads `[quality] grill`. Fixtures in
`tmp_path` only: invented data, no network, no model.
"""

from __future__ import annotations

import json
import shutil
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest
from test_check_playbooks import FULL, REL, clean_env, replace

KIT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = KIT_ROOT / "scripts" / "agk" / "grill.py"
DEFAULT = KIT_ROOT / "config" / "playbooks" / "default.toml"
RECOMMENDED = "Recommended: <steward fills>"
ASK_OPEN = 'Ask open: the person\'s own words; at most one example, marked "for example"'
CHOICES = {"guardrails", "non-goals", "riskiest", "pre-mortem", "stop", "first-slice"}

LIGHT = ["problem", "who-hurts", "non-goals", "riskiest"]
STANDARD = [
    "problem",
    "evidence",
    "who-hurts",
    "job",
    "today",
    "why-now",
    "guardrails",
    "non-goals",
    "riskiest",
    "first-slice",
]
DEEP = [*STANDARD[:9], "pre-mortem", "stop", "first-slice"]
OWN = (
    '[[discovery]]\nid = "zz-offline"\ntext = "Must it work offline?"\ndepth = "light"\n'
    "critical = false\n\n"
)
SUCCESS = '[[discovery]]\nid = "success"\ntext = "How will we know the work succeeded?"\n\n'


def project(root: Path, agk: str = "", web_app: str | None = None) -> Path:
    folder = root / "config" / "playbooks"
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(DEFAULT, folder / "default.toml")
    if web_app is not None:
        (root / REL).write_text(web_app, encoding="utf-8")
    runs = root / "docs" / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    (runs / "2026-11-01-example.md").write_text("# a run record\n", encoding="utf-8")
    if agk:
        (root / "agk.toml").write_text(agk, encoding="utf-8")
    return root


def run(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # nosec B603 - fixed argument list
        [sys.executable, str(SCRIPT), "questions", "--root", str(root), *args],
        capture_output=True,
        text=True,
        env=clean_env(),
        check=False,
    )


def asked(result: subprocess.CompletedProcess[str]) -> tuple[list[str], list[str], str]:
    """The ids printed, their critical marks, and the budget line; each choice followed by its
    recommendation line, each fact by the open-question line (brief #2275 answer 2)."""
    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    budget = lines.pop()
    items = [ln for n, ln in enumerate(lines) if n % 2 == 0]
    recs = [ln for n, ln in enumerate(lines) if n % 2 == 1]
    ids = [ln.split(" ", 1)[0] for ln in items]
    assert recs == [RECOMMENDED if i in CHOICES else ASK_OPEN for i in ids], result.stdout
    marks = [ln.split(" ", 2)[1] for ln in items]
    return ids, marks, budget


@pytest.mark.parametrize(
    ("depth", "ids", "budget"),
    [
        ("light", [*LIGHT, "success"], "budget: 5"),
        ("standard", [*STANDARD, "success"], "budget: 12"),
        ("deep", [*DEEP, "success"], "budget: 20"),
    ],
)
def test_ac1_each_depth_prints_exactly_the_composed_items_in_order(tmp_path, depth, ids, budget):
    """REQ-080 AC1: SPEC-0073 rules 2 and 3 (each depth, in order, a recommendation each)."""
    found, marks, last = asked(run(project(tmp_path), "--depth", depth))
    assert found == ids and last == budget
    critical = [i for i, m in zip(found, marks, strict=True) if m == "(critical)"]
    assert critical == [*LIGHT, "success"]
    assert set(marks) <= {"(critical)", "-"}


def test_ac1_an_item_line_carries_the_playbook_text(tmp_path):
    """REQ-080 AC1: SPEC-0073 rule 2 (`<id> (critical|-) <text>`)."""
    result = run(project(tmp_path), "--depth", "light")
    first = result.stdout.splitlines()[0]
    assert first.startswith("problem (critical) ") and first.endswith("?")
    success = [ln for ln in result.stdout.splitlines() if ln.startswith("success ")]
    assert success and success[0].startswith("success (critical) ")


def test_ac7_without_depth_the_quality_grill_setting_decides(tmp_path):
    """REQ-080 AC7: SPEC-0073 rule 11 (`grill`: absent standard, set, and light for a pilot)."""
    root = project(tmp_path)
    assert asked(run(root))[2] == "budget: 12"
    (root / "agk.toml").write_text('[quality]\ngrill = "deep"\n', encoding="utf-8")
    assert asked(run(root))[2] == "budget: 20"
    assert asked(run(root, "--depth", "light"))[2] == "budget: 5"


def test_ac7_a_declared_pilot_runs_the_light_grill(tmp_path):
    """REQ-080 AC7: SPEC-0073 rule 11 (`light` with a declared pilot and no `grill` key)."""
    pilot = (KIT_ROOT / "config" / "playbooks" / "pilot.toml").read_text(encoding="utf-8")
    root = project(tmp_path, '[delivery]\nwork_type = "pilot"\n')
    (root / "config" / "playbooks" / "pilot.toml").write_text(pilot, encoding="utf-8")
    ids, _, budget = asked(run(root))
    assert ids == [*LIGHT, "success"] and budget == "budget: 5"


def test_ac7_a_refused_quality_table_is_refused_naming_the_key(tmp_path):
    """REQ-080 AC7: SPEC-0073 rule 11 (`grill = 3` is refused naming quality.grill)."""
    root = project(tmp_path, "[quality]\ngrill = 3\n")
    result = run(root)
    assert result.returncode == 1
    assert "(setting: quality.grill)" in result.stdout + result.stderr


def test_ac1_an_answered_item_is_never_printed(tmp_path):
    """REQ-080 AC1: SPEC-0073 rule 2 (never an item already answered)."""
    answers = tmp_path / "answers.json"
    rows = [{"id": "problem", "answer": "zz-words"}, {"id": "success", "open": True}]
    answers.write_text(json.dumps({"answers": rows, "grill": [{"id": "riskiest"}]}), "utf-8")
    result = run(project(tmp_path / "p"), "--depth", "light", "--answers", str(answers))
    ids, _, budget = asked(result)
    assert ids == ["who-hurts", "non-goals"] and budget == "budget: 5"
    assert "zz-words" not in result.stdout


def test_ac1_an_unreadable_answers_file_is_refused_never_read_as_empty(tmp_path):
    """REQ-080 AC1: brief #1933 answer 9 (refused naming `--answers`)."""
    bad = tmp_path / "answers.json"
    bad.write_text("zz-not-json", encoding="utf-8")
    root = project(tmp_path / "p")
    for path in (bad, tmp_path / "missing.json"):
        result = run(root, "--answers", str(path))
        out = result.stdout + result.stderr
        assert result.returncode == 1 and "--answers" in out and "zz-not-json" not in out


def test_ac1_a_work_type_s_own_items_follow_the_default_s(tmp_path):
    """REQ-080 AC1: SPEC-0073 rule 3 (a work type may add its own items, after the defaults)."""
    web_app = replace(SUCCESS, SUCCESS + OWN, FULL)
    root = project(tmp_path, web_app=web_app)
    ids, marks, _ = asked(run(root, "--depth", "light", "--playbook", "web-app"))
    assert ids == [*LIGHT, "zz-offline", "success"] and marks[4] == "-"
    (root / "agk.toml").write_text('[delivery]\nwork_type = "web-app"\n', encoding="utf-8")
    assert asked(run(root, "--depth", "light"))[0] == ids


def test_ac1_a_copied_playbook_with_no_grill_items_adds_nothing(tmp_path):
    """REQ-080 AC1: brief #1933 answer 9 (a playbook copied before this build)."""
    root = project(tmp_path, web_app=FULL)
    assert asked(run(root, "--depth", "light", "--playbook", "web-app"))[0] == [*LIGHT, "success"]


def test_ac1_a_work_type_outside_the_list_is_refused_naming_the_setting(tmp_path):
    """REQ-080 AC1: brief #1933 answer 8 (refused as `engines.playbook_questions` refuses it)."""
    result = run(project(tmp_path), "--playbook", "zz-unknown")
    out = result.stdout + result.stderr
    assert result.returncode == 1 and "(setting: work-type)" in out and "zz-unknown" not in out


@pytest.mark.parametrize(
    "args",
    [["--depth", "zz-extreme"], ["--depth"], ["--zz-flag", "x"]],
    ids=["bad-depth", "no-value", "unknown-flag"],
)
def test_ac1_a_usage_error_exits_2(tmp_path, args):
    """REQ-080 AC1: brief #1933 answer 5 (exit 2 for usage)."""
    result = run(project(tmp_path), *args)
    assert result.returncode == 2
    assert "zz-extreme" not in result.stdout


def test_ac1_no_command_is_a_usage_error():
    """REQ-080 AC1: brief #1933 answer 5 (no command, or one with no flags, is usage)."""
    for args in ([], ["record"], ["ready"], ["zz-other"]):
        result = subprocess.run(  # nosec B603 - fixed argument list
            [sys.executable, str(SCRIPT), *args],
            capture_output=True,
            text=True,
            env=clean_env(),
            check=False,
        )
        assert result.returncode == 2


@pytest.mark.parametrize(
    "text",
    ['{"answers": 5}', '{"answers": null}', '{"grill": "zz-x"}', '{"answers": [5]}', "[]"],
    ids=["a-number", "null", "a-string", "a-row-not-an-object", "a-list"],
)
def test_ac1_an_answers_file_of_another_shape_is_refused_without_a_traceback(tmp_path, text):
    """REQ-080 AC1: brief #1933 answer 9 (refused naming `--answers`, never a traceback)."""
    bad = tmp_path / "answers.json"
    bad.write_text(text, encoding="utf-8")
    result = run(project(tmp_path / "p"), "--answers", str(bad))
    out = result.stdout + result.stderr
    assert result.returncode == 1, out
    assert "the answers file is not an object of lists (setting: --answers)" in out
    assert "Traceback" not in out and "zz-x" not in out


def test_ac7_the_plugin_layout_reads_the_plugin_s_playbooks_and_installed_the_project_s(tmp_path):
    """REQ-080 AC7: brief #1933 answer 8 (`[kit] layout = "plugin"`: the playbooks from the plugin
    root, as `engines.py` reads them; installed: from the project)."""
    env = {**clean_env(), "CLAUDE_PLUGIN_ROOT": str(KIT_ROOT)}
    clean = tmp_path / "clean"
    clean.mkdir()
    (clean / "agk.toml").write_text('mode = "init"\n\n[kit]\nlayout = "plugin"\n', "utf-8")
    assert not (clean / "config" / "playbooks").exists()
    found = subprocess.run(  # nosec B603 - fixed argument list
        [sys.executable, str(SCRIPT), "questions", "--root", str(clean), "--depth", "light"],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert asked(found)[0] == [*LIGHT, "success"]
    installed = project(tmp_path / "installed", '[kit]\nlayout = "installed"\n')
    own = installed / "config" / "playbooks" / "default.toml"
    text = own.read_text(encoding="utf-8")
    cut = text.index('[[discovery]]\nid = "riskiest"')
    end = text.index("[[discovery]]", cut + 1)
    own.write_text(text[:cut] + text[end:], encoding="utf-8")
    found = subprocess.run(  # nosec B603 - fixed argument list
        [sys.executable, str(SCRIPT), "questions", "--root", str(installed), "--depth", "light"],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert asked(found)[0] == ["problem", "who-hurts", "non-goals", "success"]


# --- `record` and `ready` (SPEC-0073 rules 5 and 6; brief #1934 answers 2, 3 and 10) -------------

SOLO = 'review_mode = "solo"\n'
TEAM = 'review_mode = "team"\n'


def grill(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # nosec B603 - fixed argument list
        [sys.executable, str(SCRIPT), *args, "--root", str(root)],
        capture_output=True,
        text=True,
        env=clean_env(),
        check=False,
    )


def words(root: Path, text: str, name: str = "words.txt") -> str:
    path = root / name
    path.write_text(text, encoding="utf-8")
    return str(path)


def answers_file(root: Path, data: dict | None = None) -> Path:
    path = root / "answers.json"
    path.write_text(json.dumps(data or {"answers": []}), encoding="utf-8")
    return path


def rows(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["grill"]


def record(root: Path, path: Path, item: str, *args: str) -> subprocess.CompletedProcess[str]:
    return grill(root, "record", "--answers", str(path), "--id", item, *args)


def test_ac3_a_stated_answer_is_kept_as_given(tmp_path):
    """REQ-080 AC3: SPEC-0073 rule 5 (the answer is the person's, quoted as given)."""
    root = project(tmp_path, SOLO)
    path = answers_file(
        root, {"answers": [{"id": "users", "answer": "x", "where": "in session 2026-11-01"}]}
    )
    claim = "Studio owners at example.com\nlose bookings."
    found = record(
        root, path, "problem", "--stated", words(root, claim + "\n"), "--source", "day zero"
    )
    assert found.returncode == 0, found.stdout + found.stderr
    assert rows(path) == [
        {"id": "problem", "claim": claim, "status": "stated", "source": "day zero"}
    ]
    assert json.loads(path.read_text(encoding="utf-8"))["answers"][0]["id"] == "users"


def test_ac3_a_second_vague_answer_ends_as_an_assumption_with_its_test(tmp_path):
    """REQ-080 AC3: SPEC-0073 rule 5 (vague twice: recorded as given and marked `assumption`)."""
    root = project(tmp_path, SOLO)
    path = answers_file(root)
    given = words(root, "Some people, probably.")
    found = record(root, path, "who-hurts", "--assumption", given, "--test", "the first slice")
    assert found.returncode == 0, found.stdout
    assert rows(path) == [
        {
            "id": "who-hurts",
            "claim": "Some people, probably.",
            "status": "assumption",
            "test": "the first slice",
        }
    ]


def test_ac3_an_assumption_without_its_test_is_refused(tmp_path):
    """REQ-080 AC3: brief #1934 answer 10 (an untested answer cannot pass)."""
    root = project(tmp_path, SOLO)
    path = answers_file(root)
    found = record(root, path, "riskiest", "--assumption", words(root, "zz-secret-claim"))
    assert found.returncode == 1
    assert "an assumption carries its test (setting: --test)" in found.stdout
    assert "zz-secret-claim" not in found.stdout
    assert "grill" not in json.loads(path.read_text(encoding="utf-8"))


def test_ac3_an_id_outside_the_grill_items_is_refused(tmp_path):
    """REQ-080 AC3: brief #1934 answer 2 (only a grill item of the composed playbook)."""
    root = project(tmp_path, SOLO)
    path = answers_file(root)
    for item in ("users", "zz-unknown"):
        found = record(root, path, item, "--open")
        assert found.returncode == 1
        assert "is not a grill item of the composed playbook (setting: --id)" in found.stdout


def test_ac3_open_records_nothing_invented(tmp_path):
    """REQ-080 AC3: SPEC-0073 rule 14 (`not known yet`: open, never invented)."""
    root = project(tmp_path, SOLO)
    path = answers_file(root)
    assert record(root, path, "non-goals", "--open").returncode == 0
    assert rows(path) == [{"id": "non-goals", "claim": "", "status": "open"}]


def test_ac3_a_second_row_never_overwrites_the_first(tmp_path):
    """REQ-080 AC3: SPEC-0073 rule 5 (nothing is overwritten; a revision is added after it)."""
    root = project(tmp_path, SOLO)
    path = answers_file(root)
    first = words(root, "Studio owners.", "one.txt")
    assert record(root, path, "non-goals", "--stated", first, "--accepted", "chat").returncode == 0
    again = record(root, path, "non-goals", "--stated", words(root, "Teachers.", "two.txt"))
    assert again.returncode == 1
    assert "is recorded; a revision needs the person's words (setting: --replace)" in again.stdout
    assert len(rows(path)) == 1
    open_again = record(root, path, "non-goals", "--open", "--replace")
    assert open_again.returncode == 1  # a revision is the person's words, never `--open`
    revised = record(
        root, path, "non-goals", "--stated", words(root, "Teachers.", "two.txt"), "--replace"
    )
    assert revised.returncode == 0, revised.stdout
    kept = rows(path)
    assert [r["claim"] for r in kept] == ["Studio owners.", "Teachers."]
    assert kept[0]["accepted"].startswith("accepted recommendation (chat, ")
    assert kept[1]["revised"] is True and "accepted" not in kept[1]


def test_ac3_a_plain_yes_is_recorded_in_solo_mode(tmp_path):
    """REQ-080 AC3: SPEC-0073 rule 5 (`accepted recommendation` with where and when)."""
    root = project(tmp_path, SOLO)
    path = answers_file(root)
    given = words(root, "Studio owners.")
    assert record(root, path, "non-goals", "--stated", given, "--accepted", "chat").returncode == 0
    accepted = rows(path)[0]["accepted"]
    assert accepted.startswith("accepted recommendation (chat, ") and accepted.endswith("Z)")


def test_ac8_a_plain_yes_is_refused_in_team_mode_naming_review_mode(tmp_path):
    """REQ-080 AC8: SPEC-0073 rule 12 (a plain yes never holds in team mode)."""
    root = project(tmp_path, TEAM)
    path = answers_file(root)
    given = words(root, "Studio owners.")
    found = record(root, path, "who-hurts", "--stated", given, "--accepted", "chat")
    assert found.returncode == 1
    assert "a plain yes never holds in team mode (setting: review_mode)" in found.stdout
    risk = record(root, path, "riskiest", "--risk-accepted")
    assert risk.returncode == 1 and "(setting: review_mode)" in risk.stdout
    assert record(root, path, "who-hurts", "--stated", given).returncode == 0


def test_ac3_the_data_guard_refuses_an_answer_naming_the_class(tmp_path):
    """REQ-080 AC3: SPEC-0073 rule 14 (a secret in an answer: refused, naming the class)."""
    root = project(tmp_path, SOLO)
    path = answers_file(root)
    secret = "ghp_" + "Ab3dEf6hIj9kLm2nOp5qRs8tUv1wXy4zAb7c"
    found = record(root, path, "problem", "--stated", words(root, f"the key is {secret}"))
    assert found.returncode == 1
    assert "the data guard finds" in found.stdout and secret not in found.stdout
    assert "grill" not in json.loads(path.read_text(encoding="utf-8"))


def test_ac3_a_recorded_item_is_never_asked_again(tmp_path):
    """REQ-080 AC3: SPEC-0073 rule 14 (the person leaves mid-grill: never re-asked)."""
    root = project(tmp_path, SOLO)
    path = answers_file(root)
    assert record(root, path, "problem", "--open").returncode == 0
    ids, _, _ = asked(run(root, "--depth", "light", "--answers", str(path)))
    assert ids == ["who-hurts", "non-goals", "riskiest", "success"]


def ready(root: Path, path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return grill(root, "ready", "--answers", str(path), *args)


def settle(root: Path, path: Path, *ids: str) -> None:
    for item in ids:
        given = words(root, f"An answer for {item}.", f"{item}.txt")
        assert record(root, path, item, "--stated", given).returncode == 0


def test_ac3_ready_exits_1_while_a_critical_item_is_open(tmp_path):
    """REQ-080 AC3: SPEC-0073 rule 6 (the readiness line; exit 1 with a critical item open)."""
    root = project(tmp_path, SOLO)
    path = answers_file(root, {"answers": [{"id": "success", "answer": "40 bookings by May"}]})
    settle(root, path, "problem", "who-hurts", "non-goals")
    assert record(root, path, "riskiest", "--open").returncode == 0
    found = ready(root, path, "--depth", "light")
    assert found.returncode == 1
    assert found.stdout.strip() == (
        "critical 4/5; risk accepted: none; questions 4/5; accepted recommendations 0\nsettled 5/5"
    )


def test_ac3_ready_exits_0_with_an_accepted_risk(tmp_path):
    """REQ-080 AC3: SPEC-0073 rule 6 (`Risk accepted: <id> (<UTC time>)` settles an item)."""
    root = project(tmp_path, SOLO)
    path = answers_file(root)
    settle(root, path, "problem", "who-hurts", "success")
    given = words(root, "No mobile app.")
    assert record(root, path, "non-goals", "--stated", given, "--accepted", "chat").returncode == 0
    assert record(root, path, "riskiest", "--open").returncode == 0
    assert record(root, path, "riskiest", "--risk-accepted").returncode == 0
    risk = rows(path)[-1]
    assert risk["id"] == "riskiest" and risk["risk"].startswith("Risk accepted: riskiest (")
    found = ready(root, path)
    assert found.returncode == 0, found.stdout
    assert found.stdout.strip() == (
        "critical 5/5; risk accepted: riskiest; questions 5/12; accepted recommendations 1\n"
        "settled 5/11"
    )


def test_ac3_an_assumption_with_its_test_settles_and_open_success_does_not(tmp_path):
    """REQ-080 AC3: SPEC-0073 rule 6 (stated or an assumption with its test settles)."""
    root = project(tmp_path, SOLO)
    path = answers_file(root, {"answers": [{"id": "success", "open": True}]})
    settle(root, path, "problem", "who-hurts", "non-goals")
    given = words(root, "Owners will pay.")
    assert (
        record(root, path, "riskiest", "--assumption", given, "--test", "slice 1").returncode == 0
    )
    found = ready(root, path, "--depth", "deep")
    assert found.returncode == 1
    assert found.stdout.startswith("critical 4/5; risk accepted: none; questions 4/20;")
    assert found.stdout.splitlines()[-1] == "settled 5/13"


def test_ac3_ready_on_a_file_with_no_grill_list_reads_none(tmp_path):
    """REQ-080 AC3: brief #1934 answer 8 (an answers file with no `grill` list: none)."""
    root = project(tmp_path, SOLO)
    found = ready(root, answers_file(root))
    assert found.returncode == 1
    assert found.stdout.strip() == (
        "critical 0/5; risk accepted: none; questions 0/12; accepted recommendations 0\n"
        "settled 0/11"
    )


def test_ac1_a_choice_carries_a_recommendation_and_a_fact_none(tmp_path):
    """REQ-080 AC1: brief #1934 answer 10 as brief #2275 answer 2 changes it (no `Recommended:`
    line for a fact)."""
    lines = run(project(tmp_path), "--depth", "deep").stdout.splitlines()[:-1]
    pairs = {lines[n].split(" ", 1)[0]: lines[n + 1] for n in range(0, len(lines), 2)}
    assert {i for i, hint in pairs.items() if hint == RECOMMENDED} == CHOICES
    assert {i for i, hint in pairs.items() if hint == ASK_OPEN} == {*DEEP, "success"} - CHOICES


def test_ac1_the_grill_ids_are_the_composed_items_and_success(tmp_path):
    """REQ-080 AC1: brief #1934 answer 5 (`grill.grill_ids`, read by `day_zero.py write`)."""
    sys.path.insert(0, str(SCRIPT.parent))
    import grill as module

    found = module.grill_ids(project(tmp_path))
    assert found == {*DEEP, "success"}
    assert module.grill_ids(tmp_path / "no-playbook") == set()


def test_ac2_an_answers_file_with_a_grill_list_passes_discovery_write(tmp_path):
    """REQ-080 AC2: SPEC-0073 rule 4 (`answers` stays ORDER only; the real `discovery-write`
    reads a file with a `grill` list as before)."""
    root = project(tmp_path, SOLO)
    where = "https://example.com/issues/1#c1"
    path = answers_file(root, {"answers": [{"id": "users", "answer": "Owners.", "where": where}]})
    assert record(root, path, "problem", "--open").returncode == 0
    issue = root / "issue.json"
    issue.write_text(
        json.dumps(
            {
                "title": "Example bookings",
                "html_url": "https://example.com/issues/1",
                "labels": [{"name": "agk-problem"}],
                "body": "Problem: invented bookings at example.com are lost",
            }
        ),
        encoding="utf-8",
    )
    done = subprocess.run(  # nosec B603 - fixed argument list
        [sys.executable, str(SCRIPT.parent / "front_door.py"), "discovery-write"]
        + ["--issue", str(issue), "--answers", str(path), "--root", str(root)],
        capture_output=True,
        text=True,
        env=clean_env(),
        check=False,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    written = (root / "docs" / "discovery" / "example-bookings.md").read_text(encoding="utf-8")
    assert "- users: (given: https://example.com/issues/1#c1)" in written
    assert "problem" not in written.split("## Answers", 1)[1].split("##", 1)[0]


def test_ac3_empty_words_are_refused_naming_the_words_file(tmp_path):
    """REQ-080 AC3: fix list 7170304873 item 1 (an empty answer is never `stated`)."""
    root = project(tmp_path, SOLO)
    path = answers_file(root)
    for kind in (["--stated"], ["--assumption"]):
        extra = ["--test", "slice 1"] if kind == ["--assumption"] else []
        found = record(root, path, "problem", *kind, words(root, " \n\n"), *extra)
        assert found.returncode == 1
        assert "the answer is empty (setting: the words file)" in found.stdout
    assert "grill" not in json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("flag", ["--test", "--source", "--accepted"])
def test_ac3_the_data_guard_reads_every_value_written(tmp_path, flag):
    """REQ-080 AC3: fix list 7170304873 item 2 (`--test`, `--source`, `--accepted`)."""
    root = project(tmp_path, SOLO)
    path = answers_file(root)
    secret = "ghp_" + "Ab3dEf6hIj9kLm2nOp5qRs8tUv1wXy4zAb7c"
    values = {"--test": "slice 1", "--source": "day zero", "--accepted": "chat", flag: secret}
    args = [a for k, v in values.items() for a in (k, v)]
    found = record(root, path, "riskiest", "--assumption", words(root, "Owners."), *args)
    assert found.returncode == 1
    assert "the data guard finds" in found.stdout and f"in the value of {flag}" in found.stdout
    assert secret not in found.stdout
    assert "grill" not in json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("kind", ["--open", "--risk-accepted"])
def test_ac3_a_plain_yes_with_no_words_is_refused_naming_the_flag(tmp_path, kind):
    """REQ-080 AC3: fix list 7170304873 item 3 (`--accepted` with `--open` or a risk)."""
    root = project(tmp_path, SOLO)
    path = answers_file(root)
    found = record(root, path, "riskiest", kind, "--accepted", "chat")
    assert found.returncode == 1
    assert "(setting: --accepted)" in found.stdout
    assert "grill" not in json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("bad", [["riskiest"], 5, None])
def test_ac3_a_grill_row_whose_id_is_not_text_is_refused(tmp_path, bad):
    """REQ-080 AC3: fix list 7170304873 item 4 (refused naming `--answers`, never a traceback)."""
    root = project(tmp_path, SOLO)
    path = answers_file(root, {"answers": [], "grill": [{"id": bad, "status": "stated"}]})
    for found in (ready(root, path), record(root, path, "problem", "--open")):
        out = found.stdout + found.stderr
        assert found.returncode == 1, out
        assert "the answers file is not an object of lists (setting: --answers)" in out
        assert "Traceback" not in out


# --- the pre-mortem's risks (SPEC-0073 rule 7; brief #1938 answer 1, ADR-0803) -----------------

RISK = ("--risk", "Payments fail at the busiest hour", "--sign", "timeouts rise", "--owner", "ops")


def test_ac4_a_risk_is_appended_to_the_risks_list_and_never_to_grill(tmp_path):
    """REQ-080 AC4: SPEC-0073 rule 7 (`record --risk --sign --owner` keeps one `risks` row)."""
    root = project(tmp_path, SOLO)
    path = answers_file(root)
    found = record(root, path, "pre-mortem", *RISK)
    assert found.returncode == 0, found.stdout + found.stderr
    assert found.stdout == "recorded: pre-mortem risk\n"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert "grill" not in data
    assert data["risks"] == [
        {
            "id": "pre-mortem",
            "risk": "Payments fail at the busiest hour",
            "sign": "timeouts rise",
            "owner": "ops",
        }
    ]
    assert record(root, path, "pre-mortem", *RISK).returncode == 0
    assert len(json.loads(path.read_text(encoding="utf-8"))["risks"]) == 2


@pytest.mark.parametrize(
    "args,setting",
    [
        (RISK[:4], None),
        (("--risk", "", "--sign", "s", "--owner", "o"), "--risk"),
        (("--risk", "two\nlines", "--sign", "s", "--owner", "o"), "--risk"),
        (("--risk", "r", "--sign", "s", "--owner", "10.1.2.3"), None),
        ((*RISK, "--open"), None),
    ],
    ids=["no-owner", "empty", "two-lines", "guarded", "with-open"],
)
def test_ac4_a_risk_out_of_form_is_refused_and_nothing_is_written(tmp_path, args, setting):
    """REQ-080 AC4: SPEC-0073 rules 7 and 14 (one line each, the data guard, one kind)."""
    root = project(tmp_path, SOLO)
    path = answers_file(root)
    found = record(root, path, "pre-mortem", *args)
    assert found.returncode in (1, 2), found.stdout
    if setting:
        assert f"(setting: {setting})" in found.stdout
    assert "10.1.2.3" not in found.stdout + found.stderr
    assert json.loads(path.read_text(encoding="utf-8")) == {"answers": []}


# --- brief #2275: ready, not a count; facts asked open (amendments 278 and 279) ------------------

FACTS = {"problem", "evidence", "who-hurts", "job", "today", "why-now", "success"}


def test_ac1_the_seed_items_ask_values_are_pinned():
    """REQ-080 AC1: brief #2275 answer 2 (the seed items' `ask`)."""
    sys.path.insert(0, str(SCRIPT.parent))
    import playbook_format

    found = playbook_format.asks(DEFAULT)
    assert {i for i, a in found.items() if a == "choice"} == CHOICES
    assert {i for i, a in found.items() if a == "fact"} == FACTS - {"success"}


@pytest.mark.parametrize("depth", ["light", "standard", "deep"])
def test_ac1_at_the_checkpoint_the_line_comes_and_every_item_is_still_printed(tmp_path, depth):
    """REQ-080 AC1: brief #2275 answer 1 (`CHECKPOINT: <n> still open` at 5, 12 and 20)."""
    sys.path.insert(0, str(SCRIPT.parent))
    import grill as module

    budget = module.BUDGET[depth]
    kept = [{"id": f"zz-{n}", "claim": "", "status": "open"} for n in range(budget)]
    path = answers_file(tmp_path, {"answers": [], "grill": kept})
    root = project(tmp_path / "p")
    before = run(root, "--depth", depth).stdout.splitlines()
    lines = run(root, "--depth", depth, "--answers", str(path)).stdout.splitlines()
    assert lines[0] == f"CHECKPOINT: {(len(before) - 1) // 2} still open"
    assert lines[1:] == before
    fewer = answers_file(tmp_path, {"answers": [], "grill": kept[:-1]})
    assert not run(root, "--depth", depth, "--answers", str(fewer)).stdout.startswith("CHECK")


def test_ac3_a_plain_yes_is_refused_for_a_fact_and_kept_for_a_choice(tmp_path):
    """REQ-080 AC3: brief #2275 answer 2 (`record --accepted` refused for a fact, naming ask)."""
    root = project(tmp_path, SOLO)
    path = answers_file(root)
    given = words(root, "Families run short of water in the dry months.")
    found = record(root, path, "evidence", "--stated", given, "--accepted", "chat")
    assert found.returncode == 1
    assert "rule 5: a fact is the person's own words (setting: ask)" in found.stdout
    assert "grill" not in json.loads(path.read_text(encoding="utf-8"))
    assert record(root, path, "evidence", "--stated", given).returncode == 0
    yes = record(root, path, "first-slice", "--stated", given, "--accepted", "chat")
    assert yes.returncode == 0 and "accepted" in rows(path)[-1]


def test_ac1_an_ask_outside_fact_and_choice_is_refused_naming_ask(tmp_path):
    """REQ-080 AC1: amendment 279 (SPEC-0038 rule 2: `ask` is `fact` or `choice`)."""
    sys.path.insert(0, str(SCRIPT.parent))
    import playbook_format

    good = replace(SUCCESS, SUCCESS + OWN.replace("critical", 'ask = "choice"\ncritical'), FULL)
    root = project(tmp_path / "a", web_app=good)
    assert playbook_format.problems(root / REL, root) == []
    for bad in ('ask = "maybe"\n', 'ask = "fact"\n'):
        text = OWN.replace("critical", f"{bad}critical") if "maybe" in bad else OWN
        text = replace(SUCCESS, SUCCESS.replace("\n\n", f"\n{bad}\n") + text, FULL)
        root = project(tmp_path / bad[7:11], web_app=text)
        found = playbook_format.problems(root / REL, root)
        assert any("(key: ask)" in p for p in found), found


@pytest.mark.parametrize(
    "kind", sorted(p.stem for p in DEFAULT.parent.glob("*.toml") if p.stem != "default")
)
def test_ac1_no_playbook_lets_a_fact_be_a_yes_or_the_grill_end_on_a_count(tmp_path, kind):
    """REQ-080 AC1: brief #2275 answer 7, the class (each playbook: no fact by `--accepted`, no
    `Recommended:` line for a fact, no end with a depth item unsettled)."""
    root = project(tmp_path, SOLO)
    shutil.copyfile(DEFAULT.parent / f"{kind}.toml", root / "config" / "playbooks" / f"{kind}.toml")
    sys.path.insert(0, str(SCRIPT.parent))
    import grill as module

    asks = module.asks(root, kind)
    lines = run(root, "--depth", "deep", "--playbook", kind).stdout.splitlines()[:-1]
    for n in range(0, len(lines), 2):
        item = lines[n].split(" ", 1)[0]
        assert (lines[n + 1] == RECOMMENDED) == (asks.get(item, "fact") == "choice"), item
    path = answers_file(root)
    given = words(root, "Our own words.")
    items = [i[0] for i in module.composed(root, kind)]
    for item in items:
        yes = record(root, path, item, "--stated", given, "--accepted", "chat", "--playbook", kind)
        assert (yes.returncode == 0) == (asks.get(item, "fact") == "choice"), item
        if yes.returncode:
            assert record(root, path, item, "--open", "--playbook", kind).returncode == 0
        out = ready(root, path, "--depth", "deep", "--playbook", kind).stdout
        done = items.index(item) + 1
        assert out.splitlines()[-1] == f"settled {done}/{len(items)}", out
