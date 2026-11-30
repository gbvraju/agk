# ADR-0890: An owner list offers each filing line as the named yes the filing step counts (REQ-066)

- Status: Accepted
- Date: 2026-11-29
- Deciders: maintainers
- Related: brief #2151, ADR-0733, ADR-0582, SPEC-0059
- Requirements: REQ-066

Protected classes: `scripts/agk/`, `.claude/` and `tests/kit/`

## Context

ADR-0733 counts a named yes only in four forms that start `yes` (`Yes, file the <name> brief` and three shorter
ones), and Q-1753-1 keeps a line without `yes` from counting. On 2026-11-29 the steward's owner lists offered
`File the <name> brief` with no `Yes, `; the owner pasted those words, `file-brief` printed `not a yes: nothing
filed` and the steward had to ask again (briefs #2143 and #2144). Nothing read the line offered to the owner: the
steward guard read only reserved, approval, settled, maintainer-answer and maintainers-question first lines.

## Decision

1. `steward_owner.offer_problems(text)` reads each backquoted span that starts, ignoring case, with `file `,
   `brief `, or `yes` (comma optional) and then `file ` or `brief `, reads its name from the span and returns one
   problem for each span `named_amendments` would not count: `an offered filing line is not a named yes: offer Yes,
   file the <name> brief (ADR-0733)`. It names the form, never the span. A line quoted with `>` is not read, and a span whose name is
   not words (a `#<n>` reference, a path or file name, an option) is not an offer.
2. The steward guard runs it on a comment whose first line starts `Owner list:`, `Morning list for the owner:` or
   `Daily:` and denies the post: `steward guard: SPEC-0059 rule 11 denies an owner list: <problem> (setting:
   --name)`. A check that cannot run denies.
3. `steward_voice.py check` prints the same problem, prefixed `voice: `, and exits 1, so a printed list (personal
   mode) or a chat reply is held to the same form.
4. ADR-0733 and Q-1753-1 are unchanged: a line without `yes` is still not a yes; the offer is fixed instead.

## Consequences

The owner's pasted line files the brief the first time. One regular expression per list posted; no new GitHub
call, no setting. `[steward] auto_file`, `review_mode`, personal and local modes read the same check. A list
offering a non-filing line (`Start #1556`) or no filing line passes unchanged.

## Residual

- Q-2151-2 (2026-11-29): other offered lines (`Start #<n>`) are not checked; no miss of theirs has been seen.
