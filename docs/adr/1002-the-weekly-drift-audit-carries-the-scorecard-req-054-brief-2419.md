# ADR-1002: The weekly drift audit carries the scorecard

- Status: Proposed
- Date: 2026-12-16
- Deciders: maintainers (the owner's `Maintainer answer: amendment 128 approved` on brief #2419, 2026-12-10T10:49Z)
- Related: ADR-0311, ADR-0177, ADR-0505, ADR-0994, ADR-1017, SPEC-0047, SPEC-0004, REQ-054, brief #2419, plan #661
- Requirements: REQ-054

Protected classes: `.github/`, `.claude/`, `config/`, `scripts/agk/`, `tests/kit/`, `docs/specs/`, `docs/runs/`

## Context

SPEC-0047 decided a weekly scorecard whose weeks are kept in the drift audit issue (rule 7) and whose findings open,
comment on or close one `agk-scorecard` issue per metric (rule 5), run as a step of the weekly audit (rule 6). Builds (b)
to (d) are on the default branch, but no workflow runs them: `git grep -c scorecard .github/workflows/drift-audit.yml`
gives 0, and no week has ever been kept. ADR-0311 leaves build (e) its own ADR because it changes a workflow (session rule
36). The audit has two jobs (ADR-0177): `report` runs the project's own commands and holds no writing token, and `file`
writes the audit issue, runs no project command and checks nothing out. `scorecard.py issues` writes with the caller's
token, so it can run in neither job as it is.

## Decision

1. **The plan, decided in the tested script.** `scorecard.py plan --out FILE` reads as `issues` does, writes no issue and
   writes to `--out` one JSON list of the writes `issues` would make, `{"verb", "number", "metric", "body"}` each, after
   the guard scan (a withheld body is left out and counted on stderr); it prints the section. `--out` in the working
   tree and not ignored by git is refused, naming the path class. `issues` is unchanged for a person's run and makes the
   same writes from the same function (`plan_issues`).
2. **The splice.** `scorecard.py splice --report FILE --section FILE` prints the audit report with the section right
   before the note of SPEC-0004 rule 23; with `--audit-action A --open-issues 'N N' --print-action` it prints the audit
   action: `A`, or `update <lowest open>` when `A` is `none`, an audit issue is open and the section is not empty, so a
   clean week keeps its weeks and creates no audit issue (amendment 128 item 4). An empty or unreadable section leaves the
   report as it was.
3. **The report job.** Its permissions are `contents: read`, `issues: read` and `actions: read`. A step `Scorecard (GET
   only, before any project command)` runs after the read of the open audit issues and before `Audit`, with the
   workflow token and `continue-on-error: true`: it runs `scorecard.py plan` only and hands the plan on as the job output
   `plan` (base64); on a failure both files are emptied and the audit goes on as without it. The `Audit` step keeps no
   token and takes its action and report from decision 2.
4. **The file job.** It keeps `issues: write` only and no checkout. After the audit write, a step reads the plan item by
   item with `jq`: a verb other than `create`, `comment` or `close`, a number that is not digits (or a `create` with a
   number), or a metric that is not lowercase words joined by `_`, is refused and the rest go on; `create` makes the
   label with `gh label create agk-scorecard` when missing and posts the issue, `comment` posts to
   `issues/<n>/comments`, `close` patches `state=closed`, `state_reason=completed`. Every `gh api` call is on
   `repos/$GH_REPO/issues...`; the step never fails the job.
5. **Why no third job.** SPEC-0047 rule 6 says a step of the same job, written when the audit had one job (`Q-2419-1`): the
   read and the plan are a step of `report`, the writes a step of `file`. A third job that checks out and writes would
   put the repository's code beside a writing token, which SPEC-0004's split forbids.
6. **The workflow, by proposal.** `.agk/workflow-proposals/drift-audit.yml` (ADR-0505) is the whole proposed file; the
   owner applies it with `/agk:workflow-apply <pr>`. The new steps sit inside the two jobs that ADR-0994's `AGK_ACTIONS`
   gates already cover, so they carry no `if:` of their own. The build never edits `.github/`.
7. **The spec and the conductor.** Amendment 128 changes SPEC-0004 rules 2, 3, 13, 14 and 21, word for word.
   `.claude/agents/conductor.md` reads an open `agk-scorecard` issue like a `found-bug` one and files one brief for it
   unless an open brief carries `Scorecard: #<n>` (`Q-S0047-8`); the same number of words is cut from that file, so
   `config/rule-budget.txt` is unchanged.
8. **The class stays closed.** `tests/kit/test_drift_workflow.py` pins the step's place (after the read, before
   `Audit`), its `continue-on-error`, its one script, the three report permissions and the file job's `issues`-only
   `gh api` calls, so an edit that drops the wiring fails. `config/signals.toml` gains the row `scorecard-weekly`
   (kind `none`, ADR-1018).

## Consequences

The next weekly run after the owner applies the proposal writes the scorecard section into the open audit issue, on a
clean week too, and a metric past its line opens one `agk-scorecard` issue that the conductor turns into one brief. A
failed or refused scorecard (a refused `[scorecard]` table: `(setting: scorecard.<key>)`) leaves the audit as it was.
In local mode, with `[kit] layout = "plugin"` and with `[personal] forge = "files"` no workflow runs, so nothing changes
there and a person runs `scorecard.py`. Projects receive the step with `/agk:upgrade` (`kit/manifest.json` installs the
workflow verbatim); there `rule_words` and `rule_lines` read `not applicable` (`Q-S0047-14`). The pull request changes
`.github/workflows/`, so the guarded merge holds it for the owner (`OWNER_HOLDS`).

## Residual

- 2026-12-16: the live run on GitHub (the plan's writes with the workflow token, `gh api -F body=@file`, the label made
  on the first `create`) is (verify) until the first weekly run after the apply; a person reads the run's log then
  (due 2027-01-31).
