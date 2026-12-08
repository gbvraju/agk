# ADR-0973: The light re-prove hands the brief's comments to the sandboxed prepush

- Status: Proposed
- Date: 2026-12-08
- Deciders: maintainers (the owner's yes on brief #2353, 2026-12-08T05:09Z)
- Related: ADR-0899, ADR-0913, ADR-0918, ADR-0966, SPEC-0030, SPEC-0050, REQ-057, brief #2353, plan #661
- Requirements: REQ-057

Protected classes: `scripts/agk/`, `tests/kit/`, `agk.toml`, `docs/`

## Context

The conductor's light re-prove (SPEC-0050 rule 6, brief #1969) runs the head's own `prepush.py --quick --record --body FILE`
under `env -i` with only `PATH` and a scratch `HOME`, so no GitHub token and no stored `gh` sign-in reach the head's code
(SPEC-0030 rule 6). Since brief #2173 (ADR-0899) the pr-body step reads the comments of the brief that the body's
`Brief: #N` names with `gh api` GETs; inside the sandbox they fail and the step fails with `CORRECTION_UNREAD`. Every kit
brief's pull request carries `Brief: #N`, so every light re-prove of one failed there: #2350 at 2026-12-08T01:54Z ended
`Local evidence: none (prepush step pr-body)` and a builder round of 25 to 35 minutes followed.

## Decision

1. **The conductor reads first.** Before the sandboxed run, `conductor.py` `record_in` reads the brief's comments with
   `prepush.github_comments`, in its own environment, and writes them as JSON to `reprove-<n>.comments.json` beside the scratch
   worktree; the file is removed with the worktree. A read that fails ends the re-prove with
   `Local evidence: none (the brief's comments cannot be read)`, never a pass. A body with no `Brief: #N` line reads nothing
   and passes no option.
2. **Prepush takes them.** `prepush.py` gains `--brief-comments FILE`: with it, `brief_correction` uses that list instead of
   calling `gh`. The file must be a regular file, not a link, holding a JSON list; else the run is refused with
   `prepush: the option is refused (option: --brief-comments)` (exit 2), never naming a value. A queued run keeps the option.
   Without it nothing changes.
3. **Same judgement.** `unapplied_correction` and `verdict_authors` are unchanged; in personal mode (`forge = "files"`) the
   sidecar's file is still read and the option has no effect. The conductor's `evidence.py check` re-checks the record outside
   the sandbox as before; the pr-body unit it rebuilds is `check_pr_body.py`, unchanged.
4. **No token in the sandbox.** The comments travel as data; no token is passed into `env -i` (Q-1208b-1).

## Consequences

A light re-prove of a brief's pull request whose merge is clean posts `Local evidence: <head> ...` in minutes instead of
handing over to a builder. The GETs are the same, made by the conductor. No new key; the light re-prove still runs only in
local mode. A head whose own kit predates the option refuses it as a usage error and ends `none (prepush)`, as such a head
failed before at pr-body.

## Residual

- 2026-12-08: a correction posted between the conductor's read and the run is not seen by the record; the merger's own
  correction hold (brief #2173) still holds the merge.
