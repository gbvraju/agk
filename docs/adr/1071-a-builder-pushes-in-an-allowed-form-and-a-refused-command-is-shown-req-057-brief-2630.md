# ADR-1071: A builder pushes in an allowed form, and a refused command is shown (REQ-057)

- Status: Proposed
- Date: 2026-12-25
- Deciders: maintainers (brief #2630, filed on the owner's word of 2026-12-25T12:41Z: "yes")
- Related: brief #2630, brief #2615, brief #2569, brief #2628 (ADR-1070), brief #2418, SPEC-0050 rule 5, SPEC-0064
  rule 4, plan #661
- Requirements: REQ-057

Protected classes: `kit/`, `scripts/agk/`, `tests/kit/`, `docs/`, `config/` (its signal row)

## Context

Brief #2615 was built and its quick prepush passed at about 10:45 UTC on 2026-12-25, yet it had no pull request at
12:42 UTC. Its builder ran `git push -u origin claude/brief-2615` twice and was refused both times (`This command
requires approval`); the conductor answered its question `this needs a person`. The builder's allow list in
`.claude/settings.json` holds `git push -u origin HEAD` and `git push origin claude/*`, not that form, and the builder's
runtime prompt (`kit/templates/runtime/builder.txt`) named no push form at all. Meanwhile `autopilot.py status` printed
`owner: none`: its `owner:` lines are the sweep's `NEEDS-YOU:` lines, and none came from a brief waiting on a person
after a refused command (root cause `push-form-silent`).

## Decision

1. **The prompt names the push forms.** The builder's runtime prompt says, in a `PUSH FORMS` paragraph: the first push
   `git push -u origin HEAD`, a later push `git push origin claude/brief-<n>`, each run alone; a refused command is a
   block (session rule 21), asked with `Question:` whose body names it as `The refused command: <command>` in backticks.
2. **The sweep tells a person-wait.** `conductor.py sweep` prints `NEEDS-YOU: brief #<n> <command>` (or
   `pull request #<n>` for a pull request that names no brief) for an open brief or pull request whose newest
   `Question:` names a refused command (`refused command ... `<command>``) and whose newest `Answer:` or
   `Maintainer answer:` after it says `needs a person`. A brief's comments and those of its open pull requests count
   together. The line drops once a `Report:` lands after the question, or a push: a pull request of the brief opened,
   or a commit on it made, after the question. `autopilot.py status` shows it as an `owner:` line, unchanged.
3. **Edge cases.** An answer that settles the question (no `needs a person`), an unanswered question and a question
   naming no refused command add no line. A command longer than 120 characters is cut at a word with `...`. Personal
   mode prints none, as `problem_lines` does. The pull request's commits are read only for a brief that still waits.
4. **The class stays closed.** A test reads the prompt's every backticked `git ...` and `python3 <kit>/...` command,
   fills its placeholders, and asserts each matches an allow entry of `.claude/settings.json`; it also asserts the
   form brief #2615 was refused for is still not allowed.

No setting is added or changed, and the allow list is unchanged.

## Consequences

A builder's first push no longer stops for its form, and a builder that does stop on a refused command reaches the
owner's status at the next sweep instead of when someone asks. The sweep reads no new GitHub list: the comments it
reads are those it already reads; only a waiting brief adds one read of its pull request's commits.

## Alternatives

- Widen the allow list to `git push -u origin claude/*`: rejected, the brief changes no permission.
- Read the kit's refusal log: rejected, it holds the kit's own guard refusals, never a runtime's permission prompt.
- Detect a push from the head's commit date alone: rejected, a commit made before the question may be pushed after
  it; the builder's `Report:` after every push and a pull request opened after the question cover that case.

## Residual

- 2026-12-25: measured by the next refused command (expected: the status names the brief and the command at the next
  sweep).
- The prompt-against-allow-list test covers the `git` and kit-script forms; the prompt's `gh` and `pip` forms are run
  under other rules (the builder command forms of `docs/guides/session-forms.md`) and are not matched here.
