# ADR-0895: A fix line names an open found-bug issue, and the merge holds one that does not

- Status: Accepted
- Date: 2026-11-29
- Deciders: maintainers
- Related: ADR-0880, ADR-0884, SPEC-0046, REQ-053, brief #2162, #2155, #2156, #2157, #2159
- Requirements: REQ-053

Protected classes: `agk.toml`, `scripts/agk/`, `tests/kit/`

## Context

SPEC-0046 rule 7 asks a fix pull request for one `Fixes-failure: #<issue>` line naming the failure issue it fixes;
rule 8 closes that issue at the merge and `failures.py seen` finds its fix record through it. `check_pr_body.py`
checked the line's form only ("the issue's kind is not checked (no network)"), and `merge_cleared.py` never read it.
Pull request #2159 (brief #2157) merged on 2026-11-29 with `Fixes-failure: #2157`, its own brief, so the failure
issues #2155 and #2156 stayed open and their fix record is not found. Measured on main e7b6c02: #2159's body passes
`check_pr_body.py` (`ok pr-body`). Two `found-bug` issues for that one failure were filed by hand ten minutes apart.

## Decision

1. `check_pr_body.py`, with no network, fails a body whose one `Fixes-failure: #n` equals the body's `Brief:` or
   `Finishes:` value: `SPEC-0046 rule 7: Fixes-failure names the brief; name the failure issue (setting: Fixes-failure:)`.
   The message names the rule and the line, never the number. The router's red-branch issue (title exactly
   `The default branch is red`) is both the brief and the failure issue of a red fix (`merge_cleared.red_fix`, brief
   #610), so a number that the saved issue copy (`--issues`, which CI passes) lists with that title passes. With no
   saved copy (`prepush.py`) the two cannot be told apart, so the line prints a `WARN` and CI fails it.
2. `merge_cleared.py`, among the holds of SPEC-0039 rule 5 after `depends-on`, reads with one GET (through the
   shared reader, retried as every read) the issue that each whole stripped `Fixes-failure: #n` line names. A pull
   request, an issue without the `found-bug` label, a closed issue, or one GitHub cannot answer holds the merge:
   `held: Fixes-failure names no open found-bug issue (rule 7)`. The open issue titled
   `The default branch is red` does not hold, as in decision 1; a closed one holds. The hold is not owner-only; `--owner` does not lift
   it. A body with no such line reads nothing and is unchanged.
3. One failure has one `found-bug` issue: the conductor closes a second one filed for a failure already open as a
   duplicate with the comment `Duplicate of #<first>`, so one `Fixes-failure:` line closes it, and lists it once in
   its report. The rule is written in step 4 of `docs/runbooks/red-default-branch.md`, not in
   `.claude/agents/conductor.md`: the rule budget of the agent files only goes down (ADR-0874).
4. Settings: `[failures] issues` on or off changes nothing here (the line is the builder's in both). The merge step
   runs only where `merge_cleared.py` merges: `auto_merge` on, `execution` not `local`, `forge` not `files`. With
   `auto_merge` off, in local mode and in personal mode the person or the conductor merges, and decision 1 still
   refuses the brief's number in the body.
5. The `[testing]` map of the kit's `agk.toml` names `tests/kit/test_merge_cleared_fix_issue.py` beside the other
   tests of `merge_cleared.py`, so a change to it selects the new test. No setting is added.

## Consequences

A fix line naming the brief is refused before review; one naming a pull request, a brief or a failure closed by
hand is held at the merge, so the failure issue closes at the merge (SPEC-0046 rule 8) and `failures.py seen` finds
its record. A fix merge costs one more GET per `Fixes-failure:` line; a body without one costs nothing.

## Residual

- 2026-12-13: brief #2162 answer 4 asks personal mode to read the sidecar's failure record by its number; personal
  mode merges nothing through `merge_cleared.py` (SPEC-0041 rule 9), so there is no merge step to hold there today.
  A later brief can add the check to the personal merge path if one is built.
