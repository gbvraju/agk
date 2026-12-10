"""The plan reads a merged build from its title or one body line `Build: (<x>)` (brief #2448; REQ-041).

The #2046 case rebuilt with invented numbers: a pull request titled "SPEC-0099 build (g) part (a)"
merged for a brief built in parts, and the plan waited on it in silence. Recorded pull requests
only, no network.
"""

from __future__ import annotations

import launch
import session
import session_plan

REPO = "example/project"
BRIEF = 4100
BUILDS = "Builds: (a) the reader; (b) the writer"
TITLE = "SPEC-0099 build (g) part (a)"


def pull(number: int, body: str, title: str = TITLE, merged: bool = True) -> dict:
    return {
        "number": number,
        "state": "closed" if merged else "open",
        "title": title,
        "body": body,
        "merged_at": "2026-12-01T10:00:00Z" if merged else None,
    }


def survey(*prs: dict) -> session_plan.Survey:
    return session_plan.Survey(REPO, "", 9, 8, list(prs), [], comments={BRIEF: []})


def brief() -> dict:
    return {"number": BRIEF, "body": f"Sentence: invented.\n{BUILDS}\n"}


def test_a_build_line_counts_the_build_its_title_does_not_name():
    """REQ-041 AC1: brief #2448 answer 1: the #2046 title with `Build: (a)` counts build (a)."""
    found = pull(51, f"Brief: #{BRIEF}\nBuild: (a)\n")
    assert session_plan.names_build(found, BRIEF, "a")
    assert not session_plan.names_build(found, BRIEF, "b")
    assert session_plan.next_build(survey(found), brief()) == ("b", [], None)


def test_the_title_form_still_counts():
    """REQ-041 AC1: brief #2448 answer 1: `brief #<n> build (<x>)` in the title, as today."""
    found = pull(52, f"Brief: #{BRIEF}\n", title=f"brief #{BRIEF} build (a): the reader")
    assert session_plan.names_build(found, BRIEF, "a")


def test_free_text_of_the_body_counts_nothing():
    """REQ-041 AC1: brief #2448 answer 1: "build (b) is not in this pull request" is not read."""
    found = pull(53, f"Brief: #{BRIEF}\nBuild (b) is not in this pull request.\nBuild: b\n")
    assert not session_plan.names_build(found, BRIEF, "b")
    assert not session_plan.names_any_build(found, BRIEF)


def test_two_build_lines_count_none():
    """REQ-041 AC1: brief #2448 answer 1: two `Build:` lines count as none."""
    found = pull(54, f"Brief: #{BRIEF}\nBuild: (a)\nBuild: (b)\n")
    assert not session_plan.names_build(found, BRIEF, "a")
    assert not session_plan.names_build(found, BRIEF, "b")


def test_a_build_line_needs_the_brief_line_of_the_same_brief():
    """REQ-041 AC1: brief #2448 answer 1: the line counts only beside `Brief: #<number>`."""
    assert not session_plan.names_build(pull(55, "Brief: #4101\nBuild: (a)\n"), BRIEF, "a")
    assert not session_plan.names_build(pull(56, "Build: (a)\n"), BRIEF, "a")


def test_a_build_line_inside_a_fenced_block_is_not_read():
    """REQ-041 AC1: brief #2448 answer 6: a `Build:` line inside a fenced block is not read."""
    found = pull(57, f"Brief: #{BRIEF}\n```\nBuild: (a)\n```\n")
    assert not session_plan.names_build(found, BRIEF, "a")


def test_the_title_wins_over_the_build_line():
    """REQ-041 AC1: brief #2448 answer 6: a title naming (a) and a line naming (b) count (a)."""
    found = pull(58, f"Brief: #{BRIEF}\nBuild: (b)\n", title=f"brief #{BRIEF} build (a)")
    assert session_plan.names_build(found, BRIEF, "a")
    assert not session_plan.names_build(found, BRIEF, "b")


def test_fits_and_names_any_build_read_the_line():
    """REQ-041 AC1: brief #2448 answer 1: a take's pull request is matched by the line too."""
    found = pull(59, f"Brief: #{BRIEF}\nBuild: (b)\n", merged=False)
    assert session_plan.names_any_build(found, BRIEF)
    take_b = (None, 1, "cb1", "someone", [], None, "b")
    take_a = (None, 1, "cb1", "someone", [], None, "a")
    assert session_plan.fits(found, BRIEF, take_b)
    assert not session_plan.fits(found, BRIEF, take_a)


def test_a_merged_build_that_names_no_build_is_said():
    """REQ-041 AC1: brief #2448 answer 3: the wait names the pull request, nothing is counted."""
    found = pull(60, f"Brief: #{BRIEF}\n")
    start, waits, why = session_plan.next_build(survey(found), brief())
    assert start is None and why is None
    text = session_plan.wait_text(waits[0])
    assert text == (
        f"#60 merged for brief #{BRIEF} names no build; add Build: (<x>) to its body or its "
        "title (setting: Build:)"
    )


def test_a_title_and_line_mismatch_is_said_for_the_other_build():
    """REQ-041 AC1: brief #2448 answer 6: title (a), line (b): (a) counts, the wait names #61."""
    found = pull(61, f"Brief: #{BRIEF}\nBuild: (b)\n", title=f"brief #{BRIEF} build (a)")
    start, waits, _ = session_plan.next_build(survey(found), brief())
    assert start is None
    assert session_plan.wait_text(waits[0]).startswith(f"#61 merged for brief #{BRIEF} names")


def test_a_brief_with_no_builds_is_unchanged():
    """REQ-041 AC1: brief #2448 answer 6: a brief with no `Builds:` line: nothing changes."""
    found = pull(62, f"Brief: #{BRIEF}\n")
    plain = {"number": BRIEF, "body": "Sentence: invented.\n"}
    assert session_plan.next_build(survey(found), plain) == (None, [], session_plan.MERGED_ALL)


def test_the_prompt_for_a_build_take_asks_for_the_build_line():
    """REQ-041 AC1: brief #2448 answers 2 and 7: the builder's prompt asks for `Build: (<x>)`."""
    assert "`Build: (b)`" in launch.prompt_for("cb1", BRIEF, "b")
    assert "Build: (" not in launch.prompt_for("cb1", BRIEF)
    assert "`Build: (b)`" in launch.resume_for("cb1", BRIEF, "b", None, None)
    assert "Build: (" not in launch.resume_for("cb1", BRIEF, None, None, None)
    assert "`Build: (<x>)`" in session.PROMPT_HEAD
    assert session.BRIEF_LINE.pattern == r"Brief: #(\d+)"
