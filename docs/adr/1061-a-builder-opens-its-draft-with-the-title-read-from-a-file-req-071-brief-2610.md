# ADR-1061: A builder opens its draft with the title read from a file

- Status: Proposed
- Date: 2026-12-23
- Deciders: maintainers (brief #2610, filed on the owner's word in the steward chat, 2026-12-23)
- Related: ADR-1046, ADR-1051, brief #2569, brief #2582, brief #1029, plan #661
- Requirements: REQ-071

Protected classes: `config/`, `kit/`, `docs/`, `tests/kit/`

## Context

ADR-1046 allowed the form that opens a builder's draft pull request, `gh api repos/*/pulls -f *`, and kept the deny
entry `Bash(gh api *merge*)` that keeps merges out of sessions. The ordered form put the title on the command line
(`-f title=<one line>`), and the deny entry is matched against the whole line, so a title that holds the word `merge`
makes the line denied, and a deny entry wins over an allow entry (the kit's reading, as `settings_rule` models it;
verify, Q-1221cm-3). Three of the kit's last 100 pull request titles hold the word (#2472, #2455, #2453); with that
form each would wait for an approval nobody gives. The form test filled free text with `one line`, so it never tried
the word.

## Decision

1. **The title from a file.** The draft form of the forms page (`docs/guides/session-forms.md`, `Builder command
   forms`) and of session rule 7 reads the title from a file, as the body already is:
   `gh api repos/{owner}/{repo}/pulls -f draft=true -f head=<branch> -f base=<default branch> -F title=@<title file> -F body=@<body file>`.
   The builder writes the title file with the file tool beside the body file, one line with no newline at its end.
   No free text of the person's is then on the line. No allow or deny entry is added, removed or changed.
2. **What stays denied.** A merge address (`.../pulls/<n>/merge`) with any method, and a line whose head, base or
   file path holds the word (a scratch folder, `[tidy] branch_prefix` or `default_branch` that holds it) stay denied;
   the forms page names them. The kit's own names (`claude/brief-<n>`, `agk-<session>`) never hold the word.
   No new refusal of such a setting is added here (Q-1221cm-2, the conservative reading).
3. **The class stays closed.** `tests/kit/test_role_commands.py` runs every builder-ordered form and every reviewer
   read form twice, once with the free-text placeholders (`<one line>`, `<message>`) filled as before and once with a
   text that holds `merge`, so a form that puts a person's words on a `gh api` line fails. It also judges the open form
   with titles holding `merge`, `Merge` and `merged`, the merge addresses that stay denied, and the rules that
   `local_rules` copies into a plugin or clean project.
4. **The rule's words.** Session rule 7 keeps its word count (the rule budget, `config/rule-budget.txt`, is exact):
   the three words of the title field are offset by `whose subject starts` for `with a commit subject that starts`.

## Consequences

An unattended builder opens its draft with any title, in hosted and local execution alike, and in a customer project
of the plugin or clean layout, whose copied rules are the kit's. Personal mode opens no pull request on a forge and is
unchanged. The installed forms page and rule 7 change (`kit/manifest.json`); `kit/hashes.json` is a release file a
build never edits (session rule 14), so the release refreshes it.

## Residual

- 2026-12-23: whether `gh api -F title=@<file>` sends the file's text unchanged, a trailing newline included, how
  GitHub stores such a title, and whether `@` reads a native Windows path are not measured (verify, Q-1221cm-1); the
  forms page asks for a title file with no newline at its end, and the builder checks the opened title in its `Report:`.
- 2026-12-23: the kit's model matches deny entries case-sensitively, so `Merge` on the line is not held there; how
  Claude Code matches case is not measured (verify, Q-1221cm-3). The title leaves the line either way.
