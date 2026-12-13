"""A testing map entry can live in its own small file of one folder (brief #2452, amendment 320).

`[testing] map_dir` names a folder inside the repository; each `*.toml` file directly in it holds
`[[map]]` entries of the `[[testing.map]]` shape, read after the inline entries in file-name order
by `common.config_source`, so every reader of the map sees one union. In the kit, a `(code, test)`
pair the inline map gains over its base fails `check_kit_tests.py`; a change of only map files
selects only the tests they name; rule 4c of `check_brief.py` takes a map file in place of
`agk.toml`. Each case is a stub root in `tmp_path`. Invented data only (example.com); no network.
REQ-062.
"""

from __future__ import annotations

import json
import subprocess  # nosec B404 - fixed argument lists only, no shell

import common
import impact
import pytest
from common import CheckError
from test_check_brief_testing_map import AFTER, KIT_TESTING, M1, body, four_c, result, root_of

DIR = "tests/kit/testing-map"
BAD = "map_dir must be a folder path inside the repository (setting: testing.map_dir)"
GROWS = (
    "FAIL kit-tests: a new map entry or test goes into a file of testing.map_dir, not agk.toml "
    "(setting: testing.map_dir)"
)
INFRA = "tests/kit/test_always_full_infra.py"


def entry(code: str, *tests: str) -> str:
    names = ", ".join(f'"{t}"' for t in tests)
    return f'[[map]]\ncode = "{code}"\ntests = [{names}]\n'


def stub(tmp_path, testing: str, files: dict[str, str] | None = None):
    (tmp_path / "agk.toml").write_text(f"[testing]\n{testing}", encoding="utf-8")
    for rel, text in (files or {}).items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(text, encoding="utf-8")
    return tmp_path


INLINE = f'map_dir = "{DIR}"\n[[testing.map]]\ncode = "app/a.py"\ntests = ["tests/test_a.py"]\n'


def test_req062_the_map_is_the_inline_entries_then_each_file_by_name(tmp_path):
    """REQ-062: answers 1, 2 and 9 (the union, its order, no subfolder and no other file)."""
    root = stub(tmp_path, INLINE, {
        f"{DIR}/brief-9.toml": entry("app/c.py", "tests/test_c.py"),
        f"{DIR}/brief-10.toml": "﻿" + entry("app/b.py", "tests/test_b.py").replace("\n", "\r\n"),
        f"{DIR}/README.md": "# not read\n",
        f"{DIR}/old/brief-1.toml": entry("app/x.py", "tests/test_x.py"),
    })  # fmt: skip
    codes = ["app/a.py", "app/b.py", "app/c.py"]
    assert [e["code"] for e in common.config_source(root)["testing"]["map"]] == codes
    table = impact.testing_table(root)
    assert [e["code"] for e in table["map"]] == codes and table["map_dir"] == DIR


@pytest.mark.parametrize("testing", ["", 'map_dir = "no/such/folder"\n'])
def test_req062_no_key_or_no_folder_reads_the_inline_map_alone(tmp_path, testing):
    """REQ-062: answer 7 (absent: today; a folder not made yet: no file and no failure)."""
    root = stub(
        tmp_path, testing + INLINE.split("\n", 1)[1], {f"{DIR}/a.toml": entry("app/b.py", "t")}
    )
    assert [e["code"] for e in impact.testing_table(root)["map"]] == ["app/a.py"]


@pytest.mark.parametrize("value", ['"/abs"', '"../up"', '"a/../b"', '"maps/*"', '""', "3", '"."'])
def test_req062_a_bad_folder_is_refused_naming_the_setting(tmp_path, value):
    """REQ-062: answer 7 (absolute, `..`, a glob, empty, not a string)."""
    root = stub(tmp_path, f"map_dir = {value}\n")
    with pytest.raises(CheckError) as caught:
        impact.testing_table(root)
    assert str(caught.value) == BAD
    with pytest.raises(ValueError, match="setting: testing.map_dir"):
        common.config_source(root)


@pytest.mark.parametrize(
    "text",
    [
        "[[map]\nsecret-like = 1\n",
        "other = 1\n" + entry("a", "b"),
        '[[map]]\ncode = "a"\nrun = []\n',
    ],
    ids=["unparsed", "another-key", "entry-key"],
)
def test_req062_a_bad_map_file_is_refused_naming_the_setting_never_its_text(tmp_path, text):
    """REQ-062: answers 2 and 7 (unreadable, another key, an entry key; principle 8)."""
    root = stub(tmp_path, f'map_dir = "{DIR}"\n', {f"{DIR}/brief-1.toml": text})
    with pytest.raises(CheckError) as caught:
        impact.testing_table(root)
    said = str(caught.value)
    assert "(setting: testing.map_dir)" in said and "brief-1.toml" in said
    assert "secret-like" not in said and "other" not in said


def test_req062_a_bad_entry_of_a_map_file_is_refused_by_its_number(tmp_path):
    """REQ-062: answer 1 (`impact.check_map` names `testing.map_dir` and the entry's number)."""
    files = {f"{DIR}/a.toml": entry("app/b.py", "t"), f"{DIR}/b.toml": entry("/abs", "t")}
    with pytest.raises(CheckError, match=r"\(setting: testing\.map_dir\[2\]\.code\)"):
        impact.testing_table(stub(tmp_path, f'map_dir = "{DIR}"\n', files))


def test_req062_personal_mode_refuses_the_folder_by_name(tmp_path):
    """REQ-062: answer 7 (`[personal] forge = "files"`: no file goes into the repository)."""
    root = stub(tmp_path, f'map_dir = "{DIR}"\n[personal]\nforge = "files"\n')
    with pytest.raises(CheckError, match=r"\(setting: testing\.map_dir, personal\.forge\)"):
        impact.testing_table(root)


# --- answer 4: the kit's inline map stops growing -------------------------------------------------

WHOLE = "tests/kit/test_w.py"


def kit_toml(inline: list[tuple[str, str]], map_dir: bool = True) -> str:
    text = f'default_branch = "main"\n[testing]\nwhole_tests = ["{WHOLE}"]\n'
    text += f'map_dir = "{DIR}"\n' if map_dir else ""
    return text + "".join(f'[[testing.map]]\ncode = "{c}"\ntests = ["{t}"]\n' for c, t in inline)


def kit(repo, map_dir: bool = True) -> None:
    manifest = {"kit_version": "0.0.0", "kit_tests": "tests/kit", "verbatim": []}
    repo.commit({
        "kit/manifest.json": json.dumps(manifest) + "\n",
        "kit/agk-kit.mk": "# the kit\n",
        WHOLE: "def test_w():\n    assert True\n",
        "tests/kit/test_a.py": "def test_a():\n    assert True\n",
        "tests/kit/test_b.py": "def test_b():\n    assert True\n",
        "agk.toml": kit_toml([("scripts/agk/a.py", "tests/kit/test_a.py")], map_dir),
    })  # fmt: skip
    repo.branch()


def test_req062_a_new_inline_pair_in_the_kit_fails_naming_the_setting(repo):
    """REQ-062: answers 4 and 10 (a new entry, and a test joining an entry)."""
    kit(repo)
    for inline in (
        [("scripts/agk/b.py", "tests/kit/test_b.py")],
        [("scripts/agk/a.py", "tests/kit/test_b.py")],
    ):
        repo.commit({"agk.toml": kit_toml([("scripts/agk/a.py", "tests/kit/test_a.py"), *inline])})
        proc = repo.run("check_kit_tests.py")
        assert proc.returncode == 1 and GROWS in proc.stdout, proc.stdout + proc.stderr


def test_req062_a_move_into_a_map_file_or_no_folder_passes(repo):
    """REQ-062: answer 4 (a removal or a move passes; without `map_dir` nothing is compared)."""
    kit(repo)
    repo.commit({
        "agk.toml": kit_toml([]),
        f"{DIR}/brief-7.toml": entry("scripts/agk/a.py", "tests/kit/test_a.py")
        + entry("scripts/agk/b.py", "tests/kit/test_b.py"),
    })  # fmt: skip
    proc = repo.run("check_kit_tests.py")
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_req062_without_the_folder_the_inline_map_may_grow(repo):
    """REQ-062: answer 4 (no `map_dir`: today's rules)."""
    kit(repo, map_dir=False)
    two = [("scripts/agk/a.py", "tests/kit/test_a.py"), ("scripts/agk/b.py", "tests/kit/test_b.py")]
    repo.commit({"agk.toml": kit_toml(two, map_dir=False)})
    assert repo.run("check_kit_tests.py").returncode == 0


# --- answer 5: a map-file-only change selects only its tests --------------------------------------

FILES = {
    "agk.toml": 'default_branch = "main"\ntest_dirs = ["tests"]\n[testing]\n'
    f'map_dir = "{DIR}"\n[[testing.map]]\ncode = "app/a.py"\ntests = ["tests/test_a.py"]\n',
    "app/a.py": "# a\n",
    "tests/test_a.py": "# a\n",
    "tests/test_b.py": "# b\n",
    "tests/test_c.py": "# c\n",
    INFRA: "# infra\n",
    f"{DIR}/brief-1.toml": entry("app/b.py", "tests/test_b.py"),
}


@pytest.mark.parametrize(
    ("head", "picked"),
    [
        ({f"{DIR}/brief-1.toml": entry("app/b.py", "tests/test_b.py", "tests/test_c.py")},
         [INFRA, "tests/test_c.py"]),
        ({f"{DIR}/brief-2.toml": entry("app/a.py", "tests/test_c.py")}, [INFRA, "tests/test_c.py"]),
        ({f"{DIR}/brief-1.toml": None}, [INFRA, "tests/test_b.py"]),
    ],
    ids=["changed", "added", "removed"],
)  # fmt: skip
def test_req062_a_map_file_only_change_selects_only_its_tests(repo, head, picked):
    """REQ-062: answer 5 (as ADR-0509 does for agk.toml)."""
    repo.commit(FILES, "base")
    repo.branch()
    repo.commit(head)
    found = impact.impact(repo.root, repo.git("rev-parse", "main").strip(), "HEAD")
    assert found.full is False and found.unmapped == [] and found.named == {}
    assert [s.test for s in found.selected] == picked
    assert {s.code for s in found.selected} == {impact.MAP_FILE_ONLY}


# --- answer 6: rule 4c takes a map file in place of agk.toml --------------------------------------

MAPPED = KIT_TESTING.replace("[testing]\n", f'[testing]\nmap_dir = "{DIR}"\n')
M1_DIR = M1.replace(" (setting:", " or a file of testing.map_dir (setting:")


@pytest.mark.parametrize("touches", [f"{DIR}/*", f"{DIR}/brief-5.toml", f"{DIR}/"])
def test_req062_a_map_file_in_touches_or_adds_stands_for_agk_toml(tmp_path, touches):
    """REQ-062: answer 6 (a file of the folder, a glob of it, or the folder)."""
    for n, text in enumerate((body("scripts/agk/new_probe.py", touches),
                              body(f"scripts/agk/new_probe.py, {DIR}/brief-5.toml"))):  # fmt: skip
        failures, warnings = result(root_of(tmp_path / str(n), MAPPED), text, AFTER)
        assert failures == [] and four_c(warnings) == []


def test_req062_without_the_folder_rule_4c_reads_as_today(tmp_path):
    """REQ-062: answer 6 (no `map_dir`: only agk.toml; with it, the message names the folder)."""
    text = body("scripts/agk/new_probe.py", f"{DIR}/*")
    assert result(root_of(tmp_path / "a"), text, AFTER)[0] == [M1]
    assert result(root_of(tmp_path / "b", MAPPED), body("scripts/agk/new_probe.py"), AFTER)[0] == [
        M1_DIR
    ]


# --- answer 3: two briefs never meet in the map ---------------------------------------------------


def test_req062_two_map_files_merge_cleanly_where_inline_entries_conflict(repo):
    """REQ-062: answers 3 and 11 (`git merge-tree`)."""
    head = '[testing]\nprofile = "balanced"\n'
    repo.commit({"agk.toml": head + '[[testing.map]]\ncode = "z.py"\ntests = ["t_z.py"]\n'})
    clean = {}
    for name in ("one", "two"):
        repo.git("checkout", "-q", "-b", name, "main")
        inline = f'[[testing.map]]\ncode = "{name}.py"\ntests = ["t_{name}.py"]\n'
        repo.commit({f"{DIR}/brief-{name}.toml": entry(f"{name}.py", f"t_{name}.py")})
        clean[name] = repo.git("rev-parse", "HEAD").strip()
        repo.git("checkout", "-q", "-b", f"{name}-inline", "main")
        repo.commit(
            {"agk.toml": head + inline + '[[testing.map]]\ncode = "z.py"\ntests = ["t_z.py"]\n'}
        )

    def merges(a: str, b: str) -> int:
        return subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
            ["git", "merge-tree", "--write-tree", a, b], cwd=repo.root, capture_output=True
        ).returncode

    assert merges(clean["one"], clean["two"]) == 0
    assert merges("one-inline", "two-inline") == 1
