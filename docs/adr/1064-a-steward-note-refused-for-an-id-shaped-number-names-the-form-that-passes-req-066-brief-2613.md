# ADR-1064: A steward note refused for an id-shaped number names the form that passes

- Status: Proposed
- Date: 2026-12-24
- Deciders: maintainers (brief #2613, filed on the owner's word in the steward chat, 2026-12-23)
- Related: ADR-0888, brief #2144, brief #561, brief #2053, plan #661
- Requirements: REQ-066

Protected classes: `scripts/agk/`, `.claude/`, `tests/kit/`, `config/`

## Context

The data guard's `INDIA` detector (`scripts/agk/guard.py`) matches a 10-digit number that starts 6 to 9, which is also
the shape of a GitHub comment id today. `number_excluded` skips such a number in a URL, after `#` or after the words
of `BEFORE` (`comment`, `run`, `id`); after any other word (`Owner list`, `verdict`, `lesson`) it is a `PHONE`
finding. `steward.record`, the one place a steward note is scanned before it is written, then refused with
`refused: the text holds PHONE ...`, built from the finding kinds alone, so a note citing its own evidence was refused
with no way shown to pass. Brief #2144 (ADR-0888) fixed only the `--repeat` and `--prevent-of` paths.

## Decision

1. **The hint.** When every finding of a refused note is `PHONE` and each finding's matched run, read from the scanned
   text by `start` and `length` and never kept or printed, is exactly 10 digits with no `+` and no leading `0`,
   `record` adds one line after the refusal:
   `hint: a GitHub id is written comment <id> (setting: [guard]; data guard, SPEC-0042 rule 10)`. Two such findings
   give one line. The refusal, its exit code (2) and the blocked write are unchanged.
2. **The detector is unchanged.** `guard.py`, `BEFORE` and `number_excluded` keep their text: no context word and no
   exclusion is added, and `record` never rewrites a bare number to `comment <id>` itself, since it cannot tell an id
   from a phone number (Q-1 of the brief, the conservative reading; SPEC-0042 rule 10, principle 11).
3. **No hint on a mixed or other shape.** A `PHONE` beside an `EMAIL`, a key or a `CUSTOM-` finding of `[guard]
   patterns`, a number with a country code or a leading `0`, prints the refusal alone, as before.
4. **The role sentence.** The Memory paragraph of `.claude/agents/steward.md` names the form (ids as
   `comment <id>`) and keeps its word count, so the role file stays at its rule budget (Q-2 of the brief).

## Consequences

A steward note that cites a comment id in free words is rewritten once with its evidence instead of guessed at. Every
path that writes a note through `record` (the steward's memory tool and the scripts that call it, in hosted, local and
personal mode, solo or team, and in a plugin or clean project) prints the same hint; the sidecar of personal mode
included. Nothing is posted and no setting is added; `config/signals.toml` gains this decision's row (`steward-id-hint`, kind
`none`), as ADR-1018 asks of every added ADR. The installed role file and `scripts/agk/steward.py` change;
`kit/hashes.json` is a release file a build never edits (session rule 14).

## Residual

- 2026-12-24: GitHub's comment ids pass 10 digits at some point; an 11-digit id gives no `INDIA` finding, so it needs
  no hint, and the hint then fires less often. Not measured when (verify).
