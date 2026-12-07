"""The tokens a builder carries from large whole-file reads (brief #2326 build (a), ADR-0962).

REQ-052: `usage.py --reads` prints `Reads: <n> large of <m>; carried <t> tokens (<p>% of usage)`
from the same transcripts `usage.py` reads. A large read is a `Read` with no `offset` and no
`limit`, or a Bash or PowerShell command that prints a file whole (no pipe, no redirect, no count),
whose result is over 350 lines; `carried` is each large read's tokens (characters / 4) times the
assistant turns after it in its own transcript; `<p>` is `carried` over the cache reads of the
same span. No transcript prints `Reads: not shown (<class>)`, never 0. The `Reads:` line is the
second line of a builder's `Report:`, so `metrics.usage_of` reads the first line as today, and
`metrics.reads_of` counts a report without it as `not-reported`. Invented transcripts in
`tmp_path`, no network. The tests were written first.
"""

from __future__ import annotations

import json
import subprocess  # nosec B404 - fixed argument lists, no shell
import sys
from decimal import Decimal
from pathlib import Path

import metrics
import pytest

KIT = Path(__file__).resolve().parents[2]
SCRIPT = KIT / "scripts" / "agk" / "usage.py"
SESSION = "0a1b2c3d-0000-4000-8000-00000000abcd"


def turn(mid: str, at: str, uses=(), read=1000) -> dict:
    """One assistant turn, with its usage record and any tool calls."""
    used = {
        "input_tokens": 2,
        "cache_creation_input_tokens": 10,
        "cache_read_input_tokens": read,
        "output_tokens": 5,
    }
    content = [{"type": "tool_use", "id": i, "name": n, "input": a} for i, n, a in uses]
    message = {"id": mid, "role": "assistant", "content": content, "usage": used}
    return {"type": "assistant", "timestamp": at, "message": message}


def result(tool_id: str, at: str, text, as_list: bool = False) -> dict:
    content = [{"type": "text", "text": text}] if as_list else text
    block = {"type": "tool_result", "tool_use_id": tool_id, "content": content}
    return {"type": "user", "timestamp": at, "message": {"role": "user", "content": [block]}}


def lines(n: int) -> str:
    """A file's text as the Read tool returns it: numbered lines of 40 characters."""
    return "\n".join(f"{i}\t" + "x" * 36 for i in range(1, n + 1))


def at(minute: int) -> str:
    return f"2026-12-01T10:{minute:02d}:00Z"


def write(path: Path, entries: list) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join((e if isinstance(e, str) else json.dumps(e)) + "\n" for e in entries)
    path.write_text(text, encoding="utf-8")
    return path


def usage(*args: str, env: dict | None = None, cwd: Path | None = None) -> str:
    full = {"PATH": "/usr/bin:/bin", "HOME": str(cwd or KIT), **(env or {})}
    proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        env=full,
        cwd=cwd or KIT,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return proc.stdout


def one_read(name: str, args: dict, text: str, after: int = 3) -> list:
    """A read in turn 1, its result, then `after` assistant turns."""
    entries = [turn("m1", at(1), [("t1", name, args)]), result("t1", at(2), text)]
    entries += [turn(f"m{2 + i}", at(3 + i)) for i in range(after)]
    return entries


def reads(tmp_path: Path, entries: list, *more: str) -> str:
    path = write(tmp_path / "t.jsonl", entries)
    return usage("--reads", "--transcript", str(path), *more).strip()


def test_req052_a_whole_read_of_a_400_line_file_counts_and_its_carried_tokens(tmp_path):
    text = lines(400)
    got = reads(tmp_path, one_read("Read", {"file_path": "/w/big.py"}, text))
    carried = len(text) // 4 * 3  # tokens times the three later turns
    share = Decimal(carried * 100) / Decimal(4000)  # four turns of 1000 cache reads
    share = share.quantize(Decimal("0.1"))
    assert got == f"Reads: 1 large of 1; carried {carried} tokens ({share}% of usage)"


def test_req052_a_300_line_file_read_whole_is_not_large(tmp_path):
    got = reads(tmp_path, one_read("Read", {"file_path": "/w/small.py"}, lines(300)))
    assert got == "Reads: 0 large of 1; carried 0 tokens (0.0% of usage)"


def test_req052_the_mark_is_over_350_lines(tmp_path):
    assert reads(tmp_path, one_read("Read", {"file_path": "/w/a"}, lines(350))).startswith(
        "Reads: 0 large of 1;"
    )
    assert reads(tmp_path, one_read("Read", {"file_path": "/w/a"}, lines(351))).startswith(
        "Reads: 1 large of 1;"
    )


@pytest.mark.parametrize("ranged", [{"offset": 10}, {"limit": 500}, {"offset": 1, "limit": 900}])
def test_req052_a_ranged_read_does_not_count(tmp_path, ranged):
    got = reads(tmp_path, one_read("Read", {"file_path": "/w/big.py", **ranged}, lines(900)))
    assert got.startswith("Reads: 0 large of 1; carried 0 tokens")


@pytest.mark.parametrize(
    "tool, command",
    [
        ("Bash", "cat src/widget.py"),
        ("Bash", "cd /w && cat big.py"),
        ("Bash", "head big.py"),
        ("Bash", "cat -n big.py"),
        ("Bash", "cat -A big.py"),
        ("PowerShell", "gc big.py -Encoding utf8"),
        ("PowerShell", "Get-Content src\\widget.py"),
        ("PowerShell", "type big.py"),
    ],
)
def test_req052_a_whole_file_print_counts(tmp_path, tool, command):
    got = reads(tmp_path, one_read(tool, {"command": command}, lines(500)))
    assert got.startswith("Reads: 1 large of 1;")


@pytest.mark.parametrize(
    "tool, command",
    [
        ("Bash", "cat big.py | grep def"),
        ("Bash", "cat big.py > /tmp/copy"),
        ("Bash", "head -50 big.py"),
        ("Bash", "tail -n 20 big.py"),
        ("Bash", "cat <<'EOF'\nx\nEOF"),
        ("Bash", "pytest -q tests/"),
        ("PowerShell", "Get-Content big.py -TotalCount 20"),
        ("PowerShell", "gc big.py -Tail 5"),
        ("PowerShell", "Get-Content big.py | Select-String def"),
    ],
)
def test_req052_a_piped_redirected_or_counted_print_is_not_a_whole_read(tmp_path, tool, command):
    got = reads(tmp_path, one_read(tool, {"command": command}, lines(500)))
    assert got.startswith("Reads: 0 large of 0;")


def test_req052_carried_is_tokens_times_later_turns_and_a_list_result_counts(tmp_path):
    text = lines(600)
    entries = one_read("Read", {"file_path": "/w/a"}, "", after=0)
    entries[1] = result("t1", at(2), text, as_list=True)
    entries += [turn(f"n{i}", at(10 + i)) for i in range(5)]
    entries += [turn("n4", at(30))]  # a repeated message id is one turn
    got = reads(tmp_path, entries)
    assert f"carried {len(text) // 4 * 5} tokens" in got


def test_req052_a_file_read_whole_twice_counts_twice(tmp_path):
    big = lines(400)
    entries = [
        turn("m1", at(1), [("t1", "Read", {"file_path": "/w/a"})]),
        result("t1", at(2), big),
        turn("m2", at(3), [("t2", "Read", {"file_path": "/w/a"})]),
        result("t2", at(4), big),
        turn("m3", at(5)),
    ]
    got = reads(tmp_path, entries)
    assert got.startswith(f"Reads: 2 large of 2; carried {len(big) // 4 * 3} tokens")


def test_req052_a_bad_line_or_an_image_result_is_skipped(tmp_path):
    image = {
        "type": "image",
        "source": {"type": "base64", "media_type": "image/png", "data": "AA=="},
    }
    entries = [
        "not json at all",
        turn("m1", at(1), [("t1", "Read", {"file_path": "/w/shot.png"})]),
        {
            "type": "user",
            "timestamp": at(2),
            "message": {
                "role": "user",
                "content": [{"type": "tool_result", "tool_use_id": "t1", "content": [image]}],
            },
        },
        turn("m2", at(3)),
    ]
    assert reads(tmp_path, entries).startswith("Reads: 0 large of 0; carried 0 tokens")


def test_req052_since_keeps_only_reads_at_or_after_it(tmp_path):
    entries = one_read("Read", {"file_path": "/w/a"}, lines(400), after=1)
    assert reads(tmp_path, entries, "--since", at(3)).startswith("Reads: 0 large of 0;")
    assert reads(tmp_path, entries, "--since", at(1)).startswith("Reads: 1 large of 1;")


def test_req052_a_helpers_read_stays_in_its_own_span(tmp_path):
    main = write(tmp_path / "s.jsonl", [turn("m1", at(1)), turn("m2", at(2)), turn("m3", at(3))])
    helper = tmp_path / "s" / "subagents" / "agent-a.jsonl"
    write(helper, one_read("Read", {"file_path": "/w/a"}, lines(400), after=1))
    got = usage("--reads", "--helpers", "--transcript", str(main)).strip()
    carried = len(lines(400)) // 4 * 1  # one turn after it in the helper's own file
    assert got.startswith(f"Reads: 1 large of 1; carried {carried} tokens")
    alone = usage("--reads", "--transcript", str(main)).strip()
    assert alone.startswith("Reads: 0 large of 0; carried 0 tokens")


def test_req052_no_transcript_is_not_shown_never_0(tmp_path):
    assert usage("--reads", env={"HOME": str(tmp_path)}, cwd=tmp_path).strip() == (
        "Reads: not shown (no-session-id)"
    )
    env = {"CLAUDE_CODE_SESSION_ID": SESSION, "CLAUDE_CONFIG_DIR": str(tmp_path / "home")}
    assert usage("--reads", env=env, cwd=tmp_path).strip() == "Reads: not shown (no-transcript)"
    missing = tmp_path / "missing.jsonl"
    assert usage("--reads", "--transcript", str(missing)).strip() == (
        "Reads: not shown (no-transcript)"
    )


def test_req052_the_running_sessions_transcript_is_found_as_usage_finds_it(tmp_path):
    home = tmp_path / "home"
    write(
        home / "projects" / "p" / f"{SESSION}.jsonl",
        one_read("Read", {"file_path": "/a"}, lines(400)),
    )
    env = {"CLAUDE_CODE_SESSION_ID": SESSION, "CLAUDE_CONFIG_DIR": str(home)}
    assert usage("--reads", env=env, cwd=tmp_path).startswith("Reads: 1 large of 1;")


def test_req052_without_reads_the_usage_line_is_unchanged(tmp_path):
    path = write(tmp_path / "t.jsonl", one_read("Read", {"file_path": "/a"}, lines(400)))
    assert usage("--transcript", str(path)).strip() == (
        "Usage: 4068 tokens (input 8, cache write 40, cache read 4000, output 20)"
    )


# --- the Report: comment and the weekly sums (metrics.py) ----------------------------------------

FIRST = (
    "Report: abc1234 ready for review; CI pending. "
    "Usage: 1200 tokens (input 2, cache write 3, cache read 1100, output 95)"
)


def comment(body: str, login: str = "builder") -> dict:
    return {"body": body, "user": {"login": login}, "created_at": "2026-12-01T10:00:00Z"}


def test_req052_usage_of_still_reads_a_report_whose_second_line_is_reads():
    second = "Reads: 2 large of 9; carried 500 tokens (45.5% of usage)"
    assert metrics.usage_of([comment(f"{FIRST}\n{second}\n\nWho: AGK builder")], "builder") == 1200


def test_req052_reads_of_counts_a_report_without_the_line_as_not_reported():
    comments = [
        comment(f"{FIRST}\nReads: 1 large of 4; carried 300 tokens (27.3% of usage)"),
        comment(FIRST),
        comment(f"{FIRST}\nReads: not shown (no-transcript)"),
        comment("Progress: abc1234 done 1/3; next: tests; Usage: 10 tokens"),
        comment(f"{FIRST}\nReads: 1 large of 1; carried 9 tokens (9.0% of usage)", login="other"),
    ]
    assert metrics.reads_of(comments, "builder") == [Decimal("27.3"), None, None]
    assert metrics.reads_of(None, "builder") == "unknown"


def test_req052_reads_line_prints_count_median_top_and_not_reported():
    values = [Decimal("10.0"), Decimal("30.0"), None, Decimal("20.0"), Decimal("50.0")]
    assert metrics.reads_line("build", values) == (
        "reads: build 4 reports, median 25.0%, top 50.0% (1 not-reported)"
    )
    assert metrics.reads_line("small", [None]) == "reads: small 0 reports (1 not-reported)"
    assert metrics.reads_line("design", "unknown") == "reads: design unknown"


def test_req052_usage_by_kind_prints_the_reads_line_per_kind(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "protected-paths.txt").write_text("scripts/agk/\n", encoding="utf-8")
    brief = {"body": 'Sentence: "x"\n\nSize: M\nTouches: src/**\n'}
    comments = [
        comment(f"{FIRST}\nReads: 1 large of 4; carried 300 tokens (20.0% of usage)", "b"),
        comment(FIRST, "b"),
    ]

    class Src:
        def get(self, name, endpoint, until=None):
            return {"issue-12": brief, "comments-3": comments}.get(name)

    pull = {"number": 3, "state": "merged", "brief": 12, "usage": 2400}  # facts keep no author
    pull |= {"created_at": at(1), "merged_at": at(2), "verdicts": []}
    doc, window = {"pull_requests": [pull]}, [("all", None, None)]
    assert "reads:" not in metrics.usage_by_kind(Src(), tmp_path, doc, window)  # asked only
    text = metrics.usage_by_kind(Src(), tmp_path, doc, window, reads=True)
    assert "reads: build 1 reports, median 20.0%, top 20.0% (1 not-reported)" in [
        x.strip() for x in text.splitlines()
    ]


def test_req052_metrics_reads_goes_with_usage_by_kind_only():
    assert metrics.parse_args(["--usage-by-kind", "facts.json", "--reads"])["reads"] is True
    assert metrics.parse_args(["--reads"]) is None
    assert metrics.parse_args(["--signals", "--reads"]) is None


def test_req052_cat_n_of_a_400_line_file_is_a_large_read(tmp_path):
    """Fix list on #2341 item 1: a count flag belongs to `head` and `tail` only."""
    got = reads(tmp_path, one_read("Bash", {"command": "cat -n src/widget.py"}, lines(400)))
    assert got.startswith("Reads: 1 large of 1;")
