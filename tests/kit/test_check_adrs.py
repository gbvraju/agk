"""Tests of scripts/agk/check_adrs.py."""

from __future__ import annotations

import pytest


def adr(num="0001", status="Accepted", extra="", date="2026-01-02", sections=True):
    text = (
        f"# ADR-{num}: Title\n\n- Status: {status}\n- Date: {date}\n- Deciders: maintainers\n"
        f"- Related: none\n- Requirements: REQ-004\n{extra}\n"
    )
    if sections:
        text += "## Context\n\nc\n\n## Decision\n\nd\n\n## Consequences\n\nq\n\n## Residual\n\nr\n"
    return text


def check(repo):
    return repo.run("check_adrs.py", "--base", "main")


def start(repo, **files):
    repo.commit({"docs/adr/0001-first.md": adr(), **files}, "base")
    repo.branch()


def test_valid_adr_passes(repo):
    """REQ-004"""
    start(repo)
    assert check(repo).returncode == 0


def test_missing_header_field_fails(repo):
    """REQ-004"""
    start(repo)
    repo.commit({"docs/adr/0002-x.md": adr("0002").replace("- Deciders: maintainers\n", "")})
    proc = check(repo)
    assert proc.returncode == 1
    assert "0002-x.md" in proc.stdout


def test_missing_section_fails(repo):
    """REQ-004"""
    start(repo)
    repo.commit({"docs/adr/0002-x.md": adr("0002", sections=False)})
    assert check(repo).returncode == 1


def test_bad_status_and_date_fail(repo):
    """REQ-004"""
    start(repo)
    repo.commit({"docs/adr/0002-x.md": adr("0002", status="Maybe")})
    assert check(repo).returncode == 1
    repo.commit({"docs/adr/0002-x.md": adr("0002", date="02/01/2026")})
    assert check(repo).returncode == 1


def test_filename_number_must_match_title_and_be_unique(repo):
    """REQ-004"""
    start(repo)
    repo.commit({"docs/adr/0002-x.md": adr("0001")})
    assert check(repo).returncode == 1


def test_template_is_not_checked(repo):
    """REQ-004"""
    start(repo)
    repo.commit({"docs/adr/TEMPLATE.md": "# ADR-NNNN: Title\n"})
    assert check(repo).returncode == 0


def test_ac1_accepted_adr_body_change_fails(repo):
    """REQ-004 AC1"""
    start(repo)
    repo.commit({"docs/adr/0001-first.md": adr().replace("\nd\n", "\nchanged\n")})
    proc = check(repo)
    assert proc.returncode == 1
    assert "0001-first.md" in proc.stdout


def test_ac1_accepted_adr_status_only_change_passes(repo):
    """REQ-004 AC1"""
    start(repo)
    repo.commit({"docs/adr/0001-first.md": adr(status="Superseded")})
    assert check(repo).returncode == 0


def test_ac1_accepted_adr_deleted_fails(repo):
    """REQ-004 AC1"""
    start(repo)
    repo.commit({"docs/adr/0001-first.md": None})
    assert check(repo).returncode == 1


def test_proposed_adr_may_change(repo):
    """REQ-004 AC1"""
    repo.commit({"docs/adr/0001-first.md": adr(status="Proposed")}, "base")
    repo.branch()
    repo.commit({"docs/adr/0001-first.md": adr(status="Proposed").replace("\nd\n", "\nz\n")})
    assert check(repo).returncode == 0


def test_ac2_amends_must_reference_existing_adr(repo):
    """REQ-004 AC2"""
    start(repo)
    repo.commit({"docs/adr/0002-x.md": adr("0002", extra="- Amends: ADR-0001\n")})
    assert check(repo).returncode == 0
    repo.commit({"docs/adr/0003-y.md": adr("0003", extra="- Amends: ADR-0042\n")})
    assert check(repo).returncode == 1


def test_no_base_locally_still_checks_format(repo):
    """REQ-004"""
    repo.commit({"docs/adr/0001-first.md": adr().replace("- Date: 2026-01-02\n", "")})
    repo.git("branch", "-m", "trunk")
    proc = repo.run("check_adrs.py")
    assert proc.returncode == 1


# --- `--pending` reads the records a merge of main brought in (brief #1370, ADR-0575) ----------

PENDING_ADR = "docs/adr/0002-second.md"
REVIEWERS = "version: 1\nverdict_authors: [reviewer]\n"


def final_record(pr: int, cid: int, number: str = "0002") -> str:
    from common import MERGED_BY  # the merger's squash message line

    return f"Example (#{pr})\n\nADR-{number} Accepted (Final {cid})\n{MERGED_BY}\n"


def final_comment(pr: int, cid: int, path: str = PENDING_ADR) -> dict:
    return {
        "id": cid,
        "issue_url": f"https://api.example.com/repos/example-owner/example-repo/issues/{pr}",
        "user": {"login": "reviewer"},
        "body": f"Verdict: fix list a1b2c3d\n\nreviewed.\n\nFinal: {path} Proposed -> Accepted\n",
    }


def comments_at(repo, *items: dict) -> str:
    import json

    path = repo.root.parent / "final-comments.json"
    path.write_text(json.dumps(list(items)), encoding="utf-8")
    return str(path)


def release_branch(repo) -> None:
    """main holds two Proposed ADRs; a release branch starts from it."""
    repo.commit(
        {
            "config/reviewers.yaml": REVIEWERS,
            "docs/adr/0001-first.md": adr(),
            PENDING_ADR: adr("0002", status="Proposed"),
            "docs/adr/0003-third.md": adr("0003", status="Proposed"),
        },
        "base",
    )
    repo.branch("release")
    repo.commit({"CHANGELOG.md": "release\n"}, "release notes")


def pending(repo, saved: str):
    return repo.run("check_adrs.py", "--pending", "--comments", saved, "--base", "main")


def test_pending_lists_an_adr_whose_record_a_merge_of_main_brought_in(repo):
    """REQ-050: brief #1370 answer 1 (bug #1266: the record is on the second parent)."""
    release_branch(repo)
    repo.git("checkout", "-q", "main")
    repo.commit({"README.md": "x\n"}, final_record(7, 42))
    repo.git("checkout", "-q", "release")
    repo.git("merge", "-q", "--no-ff", "-m", "Merge main", "main")
    proc = pending(repo, comments_at(repo, final_comment(7, 42)))
    assert proc.returncode == 0, proc.stdout
    assert proc.stdout.splitlines() == [PENDING_ADR]


def test_pending_without_a_merge_of_main_lists_as_before(repo):
    """REQ-050: brief #1370 answer 2 (a record in HEAD's own history; none elsewhere)."""
    release_branch(repo)
    saved = comments_at(repo, final_comment(7, 42))
    assert pending(repo, saved).stdout == ""
    repo.commit({"README.md": "x\n"}, final_record(7, 42))
    proc = pending(repo, saved)
    assert proc.returncode == 0, proc.stdout
    assert proc.stdout.splitlines() == [PENDING_ADR]


def test_pending_lists_an_adr_once_when_head_and_the_merge_base_both_record_it(repo):
    """REQ-050: brief #1370 answer 1 (each ADR once)."""
    release_branch(repo)
    repo.git("checkout", "-q", "main")
    repo.commit({"README.md": "x\n"}, final_record(7, 42))
    repo.commit({"README.md": "y\n"}, final_record(8, 43, "0003"))
    repo.git("checkout", "-q", "-b", "later", "main")
    proc = pending(
        repo,
        comments_at(repo, final_comment(7, 42), final_comment(8, 43, "docs/adr/0003-third.md")),
    )
    assert proc.returncode == 0, proc.stdout
    assert proc.stdout.splitlines() == [PENDING_ADR, "docs/adr/0003-third.md"]


def test_pending_fails_closed_on_a_record_of_the_merge_base_without_the_comments(repo):
    """REQ-050: brief #1370 answer 1 (a record of the merge base is read like one of HEAD's)."""
    release_branch(repo)
    repo.git("checkout", "-q", "main")
    repo.commit({"README.md": "x\n"}, final_record(7, 42))
    repo.git("checkout", "-q", "release")
    repo.git("merge", "-q", "--no-ff", "-m", "Merge main", "main")
    proc = repo.run("check_adrs.py", "--pending", "--base", "main")
    assert proc.returncode == 1
    assert proc.stdout.startswith("FAIL adrs: rule 3a")


# --- a decision cleared on a pull request merged by hand (brief #1738, ADR-0724) ---------------
# `--pending --pulls FILE` also lists an ADR of a squash commit the merger did not make,
# only when the latest verdict's Final verifies and the payload says that the head it named merged
# as that commit. Commits come from a temporary repository; comments and payloads are fixtures.

HEAD_A = "a" * 40
HEAD_B = "b" * 40


def hand_verdict(pr: int, cid: int, head: str = HEAD_A, path: str = PENDING_ADR, **extra) -> dict:
    return {
        "id": cid,
        "issue_url": f"https://api.example.com/repos/example-owner/example-repo/issues/{pr}",
        "user": {"login": "reviewer"},
        "created_at": extra.get("at", "2026-11-20T10:00:00Z"),
        "body": extra.get(
            "body", f"Verdict: fix list {head}\n\nreviewed.\n\nFinal: {path} Proposed -> Accepted\n"
        ),
    }


def pull_payload(pr: int, sha: str, head: str = HEAD_A, merged: bool = True) -> dict:
    return {"number": pr, "merged": merged, "merge_commit_sha": sha, "head": {"sha": head}}


def pulls_at(repo, *items) -> str:
    import json

    path = repo.root.parent / "pulls.json"
    path.write_text(json.dumps(list(items)), encoding="utf-8")
    return str(path)


def hand_world(repo, message: str = "Add the second decision (#7)", status: str = "Proposed"):
    """main: a base, then a squash commit `(#7)` that adds ADR-0002; a release branch from it."""
    repo.commit({"config/reviewers.yaml": REVIEWERS, "docs/adr/0001-first.md": adr()}, "base")
    repo.commit({PENDING_ADR: adr("0002", status=status)}, message)
    sha = repo.git("rev-parse", "HEAD").strip()
    repo.branch("release")
    repo.commit({"CHANGELOG.md": "release\n"}, "release notes")
    return sha


def pending_pulls(repo, comments: str, pulls: str):
    args = ("--pending", "--comments", comments, "--pulls", pulls, "--base", "main")
    return repo.run("check_adrs.py", *args)


def test_1738_a_hand_merged_decision_is_listed_with_pulls_only(repo):
    """REQ-035: brief #1738 answer 2 and edge case 5(a) (#1719's facts)."""
    sha = hand_world(repo)
    saved = comments_at(repo, hand_verdict(7, 42))
    assert pending(repo, saved).stdout == ""  # without --pulls nothing changes
    proc = pending_pulls(repo, saved, pulls_at(repo, pull_payload(7, sha)))
    assert proc.returncode == 0, proc.stdout
    assert proc.stdout.splitlines() == [PENDING_ADR]


def test_1738_a_verdict_on_an_older_head_is_never_accepted(repo):
    """REQ-035: brief #1738 edge case 5(c)."""
    sha = hand_world(repo)
    saved = comments_at(repo, hand_verdict(7, 42, head=HEAD_A))
    proc = pending_pulls(repo, saved, pulls_at(repo, pull_payload(7, sha, head=HEAD_B)))
    assert (proc.returncode, proc.stdout) == (0, "")


def test_1738_a_payload_naming_another_merge_commit_or_not_merged_is_not_accepted(repo):
    """REQ-035: brief #1738 edge case 5(h) and answer 2 (`merged: true`)."""
    sha = hand_world(repo)
    saved = comments_at(repo, hand_verdict(7, 42))
    other = pending_pulls(repo, saved, pulls_at(repo, pull_payload(7, "c" * 40)))
    assert (other.returncode, other.stdout) == (0, "")
    unmerged = pending_pulls(repo, saved, pulls_at(repo, pull_payload(7, sha, merged=False)))
    assert (unmerged.returncode, unmerged.stdout) == (0, "")
    absent = pending_pulls(repo, saved, pulls_at(repo, pull_payload(8, sha)))
    assert (absent.returncode, absent.stdout) == (0, "")


def test_1738_a_later_numbered_fix_list_or_rejection_is_the_latest_verdict(repo):
    """REQ-035: brief #1738 edge case 5(d) (the latest verdict by a record author decides)."""
    sha = hand_world(repo)
    pulls = pulls_at(repo, pull_payload(7, sha))
    for body in (
        f"Verdict: fix list {HEAD_A}\n\n1. fix it (rule: none).\n",
        f"Verdict: rejected {HEAD_A}\n",
    ):
        later = hand_verdict(7, 43, at="2026-11-21T10:00:00Z", body=body)
        proc = pending_pulls(repo, comments_at(repo, hand_verdict(7, 42), later), pulls)
        assert (proc.returncode, proc.stdout) == (0, ""), body


def test_1738_a_verdict_by_an_unlisted_author_does_not_count(repo):
    """REQ-035: brief #1738 answer 1 (a record author, `check_adrs.record_authors`)."""
    sha = hand_world(repo)
    verdict = hand_verdict(7, 42)
    verdict["user"] = {"login": "someone-else"}
    proc = pending_pulls(repo, comments_at(repo, verdict), pulls_at(repo, pull_payload(7, sha)))
    assert (proc.returncode, proc.stdout) == (0, "")


def test_1738_a_merger_made_squash_is_read_as_today(repo):
    """REQ-035: brief #1738 edge case 5(b)."""
    sha = hand_world(repo, message=final_record(7, 42))
    saved = comments_at(repo, final_comment(7, 42))
    import check_adrs

    assert check_adrs.hand_merges(repo.root, "main") == []
    for proc in (
        pending(repo, saved),
        pending_pulls(repo, saved, pulls_at(repo, pull_payload(7, sha))),
    ):
        assert proc.stdout.splitlines() == [PENDING_ADR], proc.stdout


def test_1738_an_adr_the_default_branch_reads_accepted_is_not_read(repo):
    """REQ-035: brief #1738 edge case 5(e)."""
    import check_adrs

    sha = hand_world(repo, status="Accepted")
    assert check_adrs.hand_merges(repo.root, "main") == []
    proc = pending_pulls(
        repo, comments_at(repo, hand_verdict(7, 42)), pulls_at(repo, pull_payload(7, sha))
    )
    assert (proc.returncode, proc.stdout) == (0, "")


def test_1738_a_two_parent_merge_or_a_commit_off_the_first_parent_line_is_not_read(repo):
    """REQ-035: brief #1738 edge case 5(f)."""
    import check_adrs

    repo.commit({"config/reviewers.yaml": REVIEWERS, "docs/adr/0001-first.md": adr()}, "base")
    repo.branch("side")
    repo.commit({PENDING_ADR: adr("0002", status="Proposed")}, "Add the second decision (#7)")
    repo.git("checkout", "-q", "main")
    repo.git("merge", "-q", "--no-ff", "-m", "Merge the side (#8)", "side")
    assert check_adrs.hand_merges(repo.root, "main") == []


def test_1738_a_copied_record_line_in_a_hand_merge_is_still_not_a_record(repo):
    """REQ-035: brief #1738 edge case 5(g)."""
    import check_adrs

    sha = hand_world(repo, message="Add the second decision (#7)\n\nADR-0002 Accepted (Final 42)\n")
    assert check_adrs.final_records(repo.root, "main") == {}
    assert check_adrs.hand_merges(repo.root, "main") == [(7, sha)]
    assert pending(repo, comments_at(repo, hand_verdict(7, 42))).stdout == ""


def test_1738_a_pulls_file_that_is_not_a_list_of_pull_requests_is_refused(repo):
    """REQ-035: brief #1738 answer 2 (refused naming the option, never a value)."""
    hand_world(repo)
    saved = comments_at(repo, hand_verdict(7, 42))
    bad = repo.root.parent / "bad-pulls.json"
    for text in ("not json at all", '{"title": "secret-value"}', "[]"):
        bad.write_text(text, encoding="utf-8")
        proc = pending_pulls(repo, saved, str(bad))
        assert proc.returncode == 1, text
        assert "option --pulls" in proc.stdout and "secret-value" not in proc.stdout


def test_1738_payloads_one_after_another_are_read_like_a_list(repo):
    """REQ-035: brief #1738 answer 2 (GET pulls/<n> payloads appended to one file)."""
    import json

    sha = hand_world(repo)
    path = repo.root.parent / "pulls-stream.json"
    path.write_text(
        json.dumps(pull_payload(9, "d" * 40)) + "\n" + json.dumps(pull_payload(7, sha)) + "\n",
        encoding="utf-8",
    )
    proc = pending_pulls(repo, comments_at(repo, hand_verdict(7, 42)), str(path))
    assert proc.stdout.splitlines() == [PENDING_ADR], proc.stdout


# --- brief #2096 (ADR-0871): a decision that replaces another marks it -------------------------

REQS = "# Requirements\n\n### REQ-004 — Accepted decisions are immutable except Status\n"


def decided(num: str, decision: str, extra: str = "", status: str = "Proposed", **kw) -> str:
    return adr(num, status=status, extra=extra, **kw).replace("\nd\n", f"\n{decision}\n")


def fails(repo) -> list[str]:
    proc = check(repo)
    return [ln for ln in proc.stdout.splitlines() if ln.startswith("FAIL adrs:")]


def test_req004_2096_a_supersedes_needs_the_target_marked_in_the_same_change(repo):
    """REQ-004 AC2: (a) fails naming the two ids; the Status-line mark passes the status rule."""
    start(repo)
    repo.commit({"docs/adr/0002-x.md": adr("0002", extra="- Supersedes: ADR-0001\n")})
    found = fails(repo)
    assert len(found) == 1 and "ADR-0001" in found[0] and "ADR-0002" in found[0]
    assert "Supersedes" in found[0]
    repo.commit({"docs/adr/0001-first.md": adr(status="Superseded by ADR-0002")})
    assert check(repo).returncode == 0


def test_req004_2096_a_superseded_by_that_the_named_adr_does_not_name_fails(repo):
    """REQ-004 AC2: (b)."""
    start(repo, **{"docs/adr/0002-x.md": adr("0002")})
    repo.commit({"docs/adr/0001-first.md": adr(status="Superseded by ADR-0002")})
    found = fails(repo)
    assert len(found) == 1 and "ADR-0001" in found[0] and "ADR-0002" in found[0]
    assert "Superseded by" in found[0]


def test_req004_2096_withdraws_reads_as_supersedes(repo):
    """REQ-004 AC2: rules.py's `- Withdraws:` field needs the same mark."""
    start(repo)
    repo.commit({"docs/adr/0002-x.md": adr("0002", extra="- Withdraws: ADR-0001\n")})
    assert check(repo).returncode == 1
    repo.commit({"docs/adr/0001-first.md": adr(status="Superseded by ADR-0002")})
    assert check(repo).returncode == 0


@pytest.mark.parametrize(
    "decision",
    [
        "1. This amends ADR-0001 decision 2.",
        "1. It replaces ADR-0001 whole.",
        "1. The rule of ADR-0001 is narrowed: it narrows ADR-0001 to the kit.",
        "1. This overrides the old ADR-0001.",
    ],
)
def test_req004_2096_an_added_adr_that_changes_another_unmarked_fails(repo, decision):
    """REQ-004 AC2: (c) reads the added ADR's `## Decision` against the merge base."""
    start(repo)
    repo.commit({"docs/adr/0002-x.md": decided("0002", decision)})
    found = fails(repo)
    assert len(found) == 1 and "ADR-0001" in found[0] and "ADR-0002" in found[0]
    assert "dad" not in found[0]  # names the ids and the rule, never the text


@pytest.mark.parametrize(
    "decision",
    [
        "1. This does not change ADR-0001.",
        "1. It changes nothing in ADR-0001.",
        "1. There is no change to ADR-0001.",
        "1. As ADR-0001 says, the step runs once.",
    ],
)
def test_req004_2096_a_negated_or_plain_mention_is_no_change(repo, decision):
    """REQ-004 AC2: `no`, `not` or `nothing` in the phrase is no change."""
    start(repo)
    repo.commit({"docs/adr/0002-x.md": decided("0002", decision)})
    assert fails(repo) == []


def test_req004_2096_a_part_change_is_declared_on_the_new_adr_only(repo):
    """REQ-004 AC2: `Amends: ADR-n (decision k)` passes and leaves the earlier file untouched."""
    start(repo)
    repo.commit(
        {
            "docs/adr/0002-x.md": decided(
                "0002", "1. This amends ADR-0001 decision 2.", "- Amends: ADR-0001 (decision 2)\n"
            )
        }
    )
    assert check(repo).returncode == 0


def test_req004_2096_the_old_change_verbs_are_not_read_without_a_base(repo):
    """REQ-004 AC2: (c) needs a base; (a) and (b) read the tree in every mode."""
    repo.commit(
        {
            "docs/adr/0001-first.md": adr(),
            "docs/adr/0002-x.md": decided("0002", "It replaces ADR-0001."),
        }
    )
    repo.git("branch", "-m", "trunk")
    assert repo.run("check_adrs.py").returncode == 0
    repo.commit({"docs/adr/0003-y.md": adr("0003", extra="- Supersedes: ADR-0001\n")})
    assert repo.run("check_adrs.py").returncode == 1


@pytest.mark.parametrize(
    ("extra", "field"),
    [
        ("- Supersedes: ADR-0042\n", "Supersedes"),
        ("- Supersedes: ADR-0002\n", "Supersedes"),
        ("- Amends: ADR-0001 (part 2)\n", "Amends"),
        ("- Ends: 2026-01-01\n- Root cause: #12\n", "Ends"),
        ("- Ends: 01/02/2027\n- Root cause: #12\n", "Ends"),
        ("- Ends: 2027-01-01\n- Root cause: 12\n", "Root cause"),
    ],
)
def test_req004_2096_a_bad_field_is_refused_naming_it(repo, extra, field):
    """REQ-004 AC2: a missing target, a self-reference, a bad part, an `Ends:` before `Date:`."""
    start(repo)
    repo.commit({"docs/adr/0002-x.md": adr("0002", extra=extra)})
    found = fails(repo)
    assert found and all(field in ln for ln in found)


def test_req004_2096_a_second_superseder_is_refused_naming_the_first(repo):
    """REQ-004 AC2: `Superseded by` holds one id."""
    start(
        repo,
        **{
            "docs/adr/0001-first.md": adr(status="Superseded by ADR-0002"),
            "docs/adr/0002-x.md": adr("0002", extra="- Supersedes: ADR-0001\n"),
        },
    )
    repo.commit({"docs/adr/0003-y.md": adr("0003", extra="- Supersedes: ADR-0001\n")})
    found = fails(repo)
    assert len(found) == 1 and "ADR-0002" in found[0] and "ADR-0003" in found[0]


def test_req004_2096_an_amends_of_a_superseded_adr_is_refused(repo):
    """REQ-004 AC2: a Superseded ADR is no longer in force."""
    start(
        repo,
        **{
            "docs/adr/0001-first.md": adr(status="Superseded by ADR-0002"),
            "docs/adr/0002-x.md": adr("0002", extra="- Supersedes: ADR-0001\n"),
        },
    )
    repo.commit({"docs/adr/0003-y.md": adr("0003", extra="- Amends: ADR-0001\n")})
    found = fails(repo)
    assert len(found) == 1 and "Amends" in found[0] and "ADR-0001" in found[0]


def test_req004_2096_the_plain_superseded_and_the_old_amends_stay_valid(repo):
    """REQ-004 AC2: ADR-0299's plain form and the 14 old one-id `Amends:` files."""
    start(repo, **{"docs/adr/0002-x.md": adr("0002", status="Superseded")})
    repo.commit({"docs/adr/0003-y.md": adr("0003", extra="- Amends: ADR-0001\n")})
    assert check(repo).returncode == 0


def test_req004_2096_a_standing_ruling_added_needs_ends_and_root_cause(repo):
    """REQ-004 AC2: answer 4; the requirement reads the base, so only added ADRs."""
    start(repo)
    ruling = adr("0002").replace("Title", "A standing ruling on imports")
    repo.commit({"docs/adr/0002-x.md": ruling})
    found = fails(repo)
    assert any("Ends" in ln for ln in found) and any("Root cause" in ln for ln in found)
    fixed = ruling.replace("- Related", "- Ends: 2027-01-31\n- Root cause: #12\n- Related")
    repo.commit({"docs/adr/0002-x.md": fixed})
    assert check(repo).returncode == 0


def test_req004_2096_status_of_reads_the_long_form_as_superseded():
    """REQ-004 AC2: every reader of the status word is unchanged."""
    from check_adrs import status_of, validate

    text = adr(status="Superseded by ADR-0002")
    assert status_of(text) == "Superseded"
    assert validate("0001-first.md", text, {"0001", "0002"}) == []


def index(repo, *extra: str):
    return repo.run("check_adrs.py", "--index", *extra)


def test_req004_2096_the_index_groups_by_requirement_and_drops_the_superseded(repo):
    """REQ-004 AC2: answer 2: in force, part changes under the ADR they change, waiting last."""
    repo.commit(
        {
            "docs/requirements.md": REQS,
            "docs/adr/0001-first.md": adr(status="Superseded by ADR-0002"),
            "docs/adr/0002-x.md": adr("0002", extra="- Supersedes: ADR-0001\n"),
            "docs/adr/0003-y.md": adr(
                "0003", status="Proposed", extra="- Amends: ADR-0002 (decision 1)\n"
            ),
            "docs/adr/0004-z.md": adr("0004", status="Rejected"),
        },
        "base",
    )
    proc = index(repo)
    assert proc.returncode == 0
    lines = proc.stdout.splitlines()
    assert lines[0] == "REQ-004 Accepted decisions are immutable except Status"
    assert "  ADR-0002 Title (Accepted)" in lines
    assert not any("changed in part" in ln for ln in lines)  # a waiting ADR changes nothing
    assert lines[-1] == "  ADR-0003 Title (waiting)"
    assert not any("ADR-0001 " in ln or "ADR-0004" in ln for ln in lines)
    assert index(repo, "--area", "REQ-004").stdout == proc.stdout


def test_req004_2096_the_index_refuses_an_unknown_area_naming_the_option(repo):
    """REQ-004 AC2"""
    repo.commit({"docs/requirements.md": REQS, "docs/adr/0001-first.md": adr()}, "base")
    proc = index(repo, "--area", "REQ-999")
    assert proc.returncode != 0
    assert "--area" in proc.stdout and "REQ-999" not in proc.stdout


def test_req004_2096_every_mark_in_the_kit_pairs_up():
    """REQ-004 AC2: answer 9: no later ADR leaves an earlier one silently in force."""
    from pathlib import Path

    from check_adrs import mark_problems, records

    root = Path(__file__).resolve().parents[2]
    assert mark_problems(records(root)) == []


def test_req004_2096_a_plain_requirement_heading_is_an_area_with_no_title(repo):
    """REQ-004 AC2: fix list item 1: a `### REQ-nnn` heading with no title is an area."""
    repo.commit(
        {
            "docs/requirements.md": "# Requirements\n\n### REQ-101\n",
            "docs/adr/0001-first.md": adr(),
        },
        "base",
    )
    repo.commit({"docs/adr/0001-first.md": adr().replace("REQ-004", "REQ-101")})
    proc = index(repo, "--area", "REQ-101")
    assert proc.returncode == 0
    assert proc.stdout.splitlines() == ["REQ-101", "  ADR-0001 Title (Accepted)"]


def test_req004_2096_only_a_decision_in_force_changes_another_in_the_index(repo):
    """REQ-004 AC2: fix list item 2: a Rejected or waiting ADR's `Amends` is not shown."""
    repo.commit(
        {
            "docs/requirements.md": REQS,
            "docs/adr/0001-first.md": adr(),
            "docs/adr/0002-x.md": adr("0002", extra="- Amends: ADR-0001 (decision 1)\n"),
            "docs/adr/0003-y.md": adr("0003", status="Rejected", extra="- Amends: ADR-0001\n"),
            "docs/adr/0004-z.md": adr("0004", status="Proposed", extra="- Amends: ADR-0001\n"),
        },
        "base",
    )
    lines = index(repo).stdout.splitlines()
    assert [ln for ln in lines if "changed in part" in ln] == [
        "    changed in part by ADR-0002 (decision 1)"
    ]


def test_req004_2096_a_change_verb_wrapped_onto_the_next_line_is_read(repo):
    """REQ-004 AC2: fix list item 4: one hard wrap between the verb and the id."""
    start(repo)
    repo.commit(
        {"docs/adr/0002-x.md": decided("0002", "1. This rule replaces the old\n   ADR-0001.")}
    )
    found = fails(repo)
    assert len(found) == 1 and "ADR-0001" in found[0]


def test_req004_2096_a_recorded_adr_marked_superseded_leaves_the_pending_list(repo, monkeypatch):
    """REQ-004 AC2: not proven 1: a Proposed ADR a Final record accepts, once marked, is no flip."""
    import check_adrs

    repo.commit(
        {
            "docs/adr/0001-first.md": adr(status="Proposed"),
            "docs/adr/0002-x.md": adr("0002", extra="- Supersedes: ADR-0001\n"),
        },
        "base",
    )
    monkeypatch.setattr(check_adrs, "verified_records", lambda *_a: {"0001"})
    monkeypatch.setattr(check_adrs, "resolve_base", lambda *_a: None)  # CI sets a base ref
    path = repo.root / "docs" / "adr" / "0001-first.md"
    assert check_adrs.pending_paths(repo.root, [path]) == [path]
    path.write_text(adr(status="Superseded by ADR-0002"), encoding="utf-8")
    assert check_adrs.pending_paths(repo.root, [path]) == []


def test_req004_2096_a_sidecar_without_a_base_fails_closed(repo):
    """REQ-004 AC2: not proven 2: (c) needs a base; a sidecar refuses rather than skip it."""
    repo.commit(
        {
            "agk.toml": '[personal]\nforge = "files"\n',
            "docs/adr/0001-first.md": adr(),
            "docs/adr/0002-x.md": decided("0002", "It replaces ADR-0001."),
        }
    )
    repo.git("branch", "-m", "trunk")
    proc = repo.run("check_adrs.py")
    assert proc.returncode == 1
    assert "SPEC-0041 rule 15: no base ref" in proc.stdout
