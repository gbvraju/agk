# ADR-0953: The kit's own records and tools stay true: setup lists every checked tool, planning changes are not builds, the memory has one writer (REQ-066)

- Status: Accepted
- Date: 2026-12-02
- Deciders: maintainers (the owner's direction in the steward chat, 2026-12-02T08:48Z: "Yes, file the kit integrity brief with amendments 293 and 294")
- Related: brief #2298, amendments 293 and 294, brief #1741 (ADR-0726), brief #1765, brief #854, brief #2144 (ADR-0888), brief #2249, amendment 150, plan #661
- Requirements: REQ-066

Protected classes: `scripts/agk/`, `tests/kit/`

## Context

The first live run of a new project on 0.67.0 and the steward's own work of 2026-11-30 to 2026-12-02 showed five
records or tools that trusted their caller: the setup plan did not name `ruff`, `make` or `pytest`, which the
installed checks run; a settings pull request with `Brief: none` was labelled `agk:build`; `steward_owner.py
file-brief` wrote to the memory while another steward's start was live; three numbers held by parked draft briefs
were taken by builders; and two `Owner question:` entries with no Q id could never close.

## Decision

1. **Setup's tools.** `setup.py`'s `MINIMUM` gains `ruff` and `pytest` at the pins of `config/ci-tools.txt` and
   `make` at any version. `plan` lists them with the other tools; `install` installs `make` by the platform's package
   (winget `ezwinports.make`, apt or dnf `make`) and `ruff` and `pytest` by `python -m pip install --user`, read back
   by `python -m <tool> --version`. A test reads every recipe of `agk.mk` and fails on a tool missing from `MINIMUM`.
2. **A planning change is not a build (amendment 293).** In `route.base_state` a pull request with no `Brief: #<n>`
   line whose head branch is not a builder's (`[tidy] branch_prefix` and a number, `session.is_builder`) never takes
   `agk:build`: running or unreported checks give `agk:ci-running` (in local mode too), a failed one `agk:ci-red`, and
   green with no verdict naming the head `agk:approve`. A builder's pull request, and facts read without the branch,
   keep today's states.
3. **One memory writer (amendment 294).** `steward.record` and `steward.end` refuse, naming the rule, when a
   steward's start is live in the memory this clone holds and none of the live ones is this clone's own; with no
   live start they write as today. `file-brief` checks the same before it files.
4. **A draft's numbers at filing.** `file-brief` reads the draft's `Reserved:` REQ, SPEC and ADR numbers against the
   default branch, the open builder pull requests, the open briefs' `Reserved:` lines and the live takes
   (`session.number_taken`) and, when one is taken, refuses naming its kind and prints the next free numbers. It never
   renumbers.
5. **Every owner question can close (amendment 294).** `record --kind "Owner question"` refuses a first line with no
   Q id (`Q-<n>-<k>` or `Q-S<spec>-<k>`). A `Decision:` line `Closes: comment <id>` closes the `Owner question:`
   entry with that id; one naming any other comment is ignored, and `record` reports it.

## Consequences

The plan names every tool the checks run before the one yes; a person's planning or setup pull request waits on the
owner, not on a builder that does not exist; no memory write lands under another steward's live start; a number
taken since the draft was written stops the filing; every owner question can be closed. No new setting, label,
check or workflow.

## Alternatives

- Hold a parked draft's numbers (`Q-2298-1`): rejected, a draft can wait for weeks and would block builders.
- A new label for a green planning change (`Q-2298-2`): rejected, `agk:approve` is the owner's state already.
- Refuse every memory write without this clone's own start, as the command line does: rejected, the person's own
  `eval_record.py accept` and `packs.py add` write with no steward running.

## Residual

- 2026-12-02: the live-start check reads the memory as this clone's last start or refresh read it; a start made
  since on another machine is seen at the next read.
- 2026-12-02: amendment numbers on a `Reserved:` line are not checked at filing; only REQ, SPEC and ADR numbers are.
- 2026-12-02: `pip --user` puts `ruff` on a folder the PATH may not hold; the row reads it through `python -m`.
