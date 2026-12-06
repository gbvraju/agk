# ADR-0949: A merge ask names only the owner command and never parks the cleared head it asks about (REQ-039)

- Status: Accepted
- Date: 2026-12-02
- Deciders: maintainers (the owner's word, the steward chat, 2026-12-02 10:15 IST: "File small kit fixes as well")
- Related: brief #2287, SPEC-0032 rule 2, SPEC-0039 rule 5, ADR-0722, ADR-0747, ADR-0872, ADR-0885, plan #661
- Requirements: REQ-039

Protected classes: `scripts/agk/`, `.claude/`, `kit/`, `tests/kit/`, `agk.toml`

## Context

On 2 Dec #2284 was cleared and the conductor's merge was refused by its session. It asked the owner in an `Owner needed:`
naming `merge_cleared.py --pr 2284 --sha ...`. The owner wait knows a merge ask only by `merge_cleared.OWNER_COMMAND`
(`--pr <n> --owner`, ADR-0722), so it read the ask as an ordinary `owner-needed` and parked the cleared head until the
conductor withdrew the ask by hand. No post check asked for the form of a merge line.

## Decision

1. **One refusal.** `steward_owner.packet_check`, which `conductor.py line_problem` reads for every `Owner needed:`
   (`check-verdict` and the guard before a post) and the steward's own asks read directly, refuses an ask holding a
   line that names `merge_cleared.py` with `--pr` or `--sha` unless the line is the owner form, with `--owner` and no
   `--sha`: `refused: a merge ask names the owner command (setting: Owner needed:)`, naming the setting, never a value.
2. **Quoted lines too.** A `--sha` merge line quoted as history, in backticks or a code block, is refused all the same
   (Q-2287-1, the most conservative reading).
3. **The form.** `.claude/agents/conductor.md` and `kit/templates/runtime/conductor.txt` give the one merge-ask line,
   `python3 scripts/agk/merge_cleared.py --pr <n> --owner`, for any merge the conductor's own run cannot make.
4. **The test map.** `tests/kit/test_conductor_merge_ask.py` joins the `[[testing.map]]` entries of `agk.toml` for
   `conductor.py`, `merge_cleared.py`, `session.py` and `steward_owner.py`, the scripts it names or reads.
5. **Settings unchanged.** `[flow] auto_merge`, `execution`, `owner_wait_minutes`, `owner_rest_hours` and `review_mode`
   keep their readers and meanings; with any of their values the owner form is the one merge ask. No setting is added.

## Consequences

A merge ask is read the same by the router (`agk:owner-merge`), the owner wait (handed over, never parked) and the post
check. An ask in another form is refused before it is posted, so a cleared head is no longer parked by its own ask.

## Residual

- 2026-12-02: personal mode is not applicable: a sidecar has no conductor post.
