# ADR-1046: A builder is told, and allowed, the command forms its rules order

- Status: Proposed
- Date: 2026-12-22
- Deciders: maintainers (brief #2569, filed on the owner's word in the steward chat, 2026-12-22)
- Related: ADR-0851, ADR-0957, ADR-1037, brief #2053, brief #2318, brief #2551, plan #661
- Requirements: REQ-071

Protected classes: `.claude/`, `scripts/agk/`, `kit/`, `docs/`, `tests/kit/`, `config/`

## Context

On 2026-12-21 six scheduled builder jobs on the owner's laptop stopped on a command their own rules order, with nobody
there to approve it: opening the draft pull request by the REST form of session rule 7 (three jobs; the steward opened
the pull requests by hand), the kit's selected-test form `python3 -m pytest -c tests/kit/pytest.ini -q <files>` (two
jobs), a `git merge` with an option before the branch, and a read of a pull request whose `--jq` filter named
`mergeable_state`. ADR-0851 checks a role's ordered forms against the `deny` and `ask` entries only; a form in no
`allow` entry passes that check and still stops a job in print mode.

## Decision

1. **The allow list.** `.claude/settings.json` allows the forms a builder's rules order: the POST that opens a pull
   request, `gh api repos/*/pulls -f *` and `gh api repos/*/pulls -F *`; a read of one pull request by a filter,
   `gh api repos/*/pulls/* --jq *`; the kit's selected-test form, `python3 -m pytest -c tests/kit/pytest.ini *`; and a
   draft under a kit temp folder, `Edit(//tmp/agk-*/**)` (Claude Code matches path rules by `Edit(...)` only). Two
   deny entries are added beside the `PUT` ones, `Bash(gh api *-X DELETE*)` and `Bash(gh api *--method DELETE*)`, so a
   DELETE through the new read entry is refused. The deny entry `Bash(gh api *merge*)` and every other deny entry stay:
   a deny wins over an allow.
2. **The forms page.** `docs/guides/session-forms.md` gains the section `Builder command forms`: each command alone (no
   inline script, redirect or variable assignment in front); the open form; `git merge origin/<default branch>` with no
   option between `merge` and the branch; a read of a pull request by a field that does not hold the word `merge`; the
   test form; drafts written with the file tool.
3. **The prompts.** The builder start prompt (`session.py prompt`) and `kit/templates/runtime/builder.txt` point at that
   section in one sentence. `builder.txt`'s own test form is written in the kit's order, `-c tests/kit/pytest.ini -q`,
   so it is the one form the list allows.
4. **The class stays closed.** `tests/kit/test_role_commands.py` judges every span of that section, the open form of
   session rule 7 and each `python3 -m pytest` form of the builder's files against the settings: it fails when one is
   held by a `deny` or `ask` entry or is in no `allow` entry. A new rule that orders a builder a form allows it in the
   same pull request.

## Consequences

A scheduled builder opens its own draft, runs its tests and reads its pull request with no approval. A form outside the
section may still wait for one; the builder names it in its `Report:` or `Question:` and ends, as before. Conductor
and steward forms, the kit's settings and a machine's own `.claude/settings.local.json` are unchanged. The settings
file is deny-protected from every session (ADR-1037 decision 4), so its seven lines of decision 1 (four `Bash` allow
lines, one `Edit` allow line and two `Bash` deny lines) are written by a person in this pull request.

## Residual

- 2026-12-22: Claude Code's `*` in a Bash rule matches any characters, spaces included, so
  `gh api repos/*/pulls/* --jq *` also matches a call that adds `-X PATCH` before `--jq`; a builder may already edit its
  own pull request, and a merge stays denied by name (verify: how Claude Code matches `*` across words). A `DELETE`
  (`-X DELETE` or `--method DELETE`) is now denied; `-X PATCH` is not.
- 2026-12-22: the brief names a `Write(//tmp/agk-*/**)` entry to replace; `.claude/settings.json` on `main` holds none
  (the warning comes from a machine's own settings), so the `Edit(...)` entry is added and nothing is removed.
