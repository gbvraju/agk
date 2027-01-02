# Reference

Every command and file of the kit, one section each. For the first steps in a new repository read
[getting-started.md](getting-started.md) first. This page is the former command reference of the README, moved here unchanged
in substance.

## Run the checks

    make governance   # all checks against the base branch (the default branch in agk.toml)
    make test         # tests of the checks (needs pytest)
    make lint         # ruff over the kit paths in agk.toml

The kit's own commands are in `agk.mk` (`make -f agk.mk agk-governance | agk-lint | agk-test`); the `Makefile` is thin
aliases of them. Kit tests are collected only through `agk.mk` (they need `AGK_KIT_TESTS=1`).

Set `AGK_BASE=<ref>` (or pass `--base`) to compare against another base. In CI the pull-request base SHA is used.

Before a push, `python3 scripts/agk/prepush.py [--body FILE] [--base REF] [--quick] [--no-lock]` runs the fast checks CI would
fail on first, in order, and stops at the first failure with its message: the pull request body check (on `FILE`), `make lint`
where the Makefile has the target, `make -f agk.mk agk-governance` (no network; `not run` without `make`), the secret scan over
the branch's commits (a missing `gitleaks` fails the run, naming the tool and the pinned version, also with `--quick`;
ADR-0306), and the tests that `test_plan.py` selects
(`--quick` runs only the `[testing] whole_tests` files, as one run named `whole`; ADR-0825). It prints `prepush: <step> ok|FAIL|skipped (<s>s)` per step and exits 0 when no step failed, 1 when one
did, 2 on a usage error (session rule 31, ADR-0186). `--no-lock` leaves the heavy-step lock (`lock.py`, name `heavy`) of the
tests step out, for CI. In the kit, governance's `check_kit_tests.py` also holds the rules of the kit's own testing
map (each test that runs the gate runner is in the `scripts/agk/gates/*.py` entry; each map test name matches a test
file), so `--quick` fails on a map miss too, and a later rule over that map is added there (ADR-0777). The optional hook `kit/templates/pre-push` calls it; see [getting-started.md](getting-started.md).
`python3 scripts/agk/reviewers.py --codeowners` prints the rendered CODEOWNERS; with `--write` it writes the file (in an
adopted repository only the marked block). `python3 scripts/agk/traceability.py` prints the requirement-to-test matrix to stdout; it is never committed.

## Installing

1. Create the target repository empty (no files).
2. Make one first commit directly on the default branch (a PR needs a base branch); record it in the target's
   ADR-0001.
3. From a checkout of agk, run init as a maintainer-approved step (an agent session blocks running a cloned script
   until a maintainer authorizes it):

       python3 scripts/agk/init.py TARGET [--dry-run] [--unreleased] [--login-from-env] [--solo] [--project-tests CMD] [--layout plugin [--rehearsal]]

   Init never overwrites a differing file (it refuses and lists it) and a second run changes nothing.
   Init installs only the files of a release: run it from a release tag (`git checkout v<version>`). Between two
   releases it refuses, naming the release; `--unreleased` installs the checkout as it is, for the kit's own tests.
4. Apply the printed ruleset and repository settings by hand on GitHub; init configures nothing there.

The setup flags of init and adopt (SPEC-0062 rule 11, ADR-0679), which the steward passes: `--login-from-env` writes the
login in `AGK_SETUP_LOGIN` (read by `gh api user`, never printed) on both `@REPLACE-ME` lines of `config/reviewers.yaml`;
`--solo` writes `review_mode = "solo"` and its line in ADR-0001, refused without one person in the reviewers file;
`--project-tests CMD` writes `project_tests`. Init and adopt themselves still run no command and reach no network.

`--layout plugin` on init or adopt (SPEC-0071 rule 2 as amendment 211 proposes, brief #1603, ADR-0683) starts the
project in the clean layout: it writes only the files the migration of `upgrade.py --clean-repo` keeps (the project's
records and settings, the short `CLAUDE.md`, `LICENSE-AGK`, `.gitignore` and the `.github/` templates) and `agk.toml`
with `execution = "local"` and the `[kit]` table, and no kit script, hook, agent, workflow or guide. It refuses, naming
the setting, in personal mode and with another `execution`, and, naming the proof, until the rehearsal's figures are
accepted (SPEC-0071 rule 11) unless `--rehearsal` on the sample project.

See `docs/specs/0001-agk-init.md` and `docs/runs/k1-live-proof.md`.

## Adopting an existing repository

    python3 scripts/agk/adopt.py TARGET [--dry-run] [--login-from-env] [--solo] [--project-tests CMD] [--layout plugin [--rehearsal]]

Run from a checkout of agk as a maintainer-approved step. TARGET is an existing git work tree. Adopt touches no
product file: it creates its own files (`agk.mk`, `agk.toml`, `scripts/agk/`, `.claude/`, `config/`,
`constitution/`, `docs/`, `.github/workflows/governance.yml`), appends one marked block to `.gitignore` and `.gitattributes`
(`scripts/agk/** linguist-generated=true`, so GitHub collapses the kit's scripts in diffs) and, when they
exist, to `CLAUDE.md`, `.github/CODEOWNERS` and `.github/PULL_REQUEST_TEMPLATE.md`, and refuses rather than overwrite.
The project's `Makefile`, `pyproject.toml` and tests are untouched. See `docs/specs/0002-agk-adopt.md`.

`python3 scripts/agk/survey.py [--clone DIR] [--sidecar DIR] [--today YYYY-MM-DD]` lists a codebase for personal mode and never runs it (ADR-0386).

`scripts/agk/forge.py` is the one record interface of personal mode and has no command: a script imports it and calls `get(name, endpoint)`, `create_issue`, `comment` or `record_pull`. `GithubForge` reads GitHub's records and refuses every write; `FilesForge` keeps GitHub-shaped records under `forge/` of the sidecar, with `git` only and no connection (SPEC-0041 rule 6, ADR-0397).

`python3 scripts/agk/personal.py baseline [--clone DIR] [--sidecar DIR] [--approve]` prints the test command of personal mode and, only with `--approve`, runs it once on the head tree in the sidecar and records the tests already failing in `records/baseline.json` (SPEC-0041 rule 16, ADR-0400).

`python3 scripts/agk/personal.py export --target CLONE [--write] [--branch NAME] [--with-notes]` prints what it would write to a target clone and, only with `--write`, writes on two new branches of the target (never its default branch, never pushed): the adopt plan when AGK is not installed there, the requirements, specs, ADRs, briefs and decisions-log rows renumbered past the target's ids with statuses reset to `planned`, `Draft` and `Proposed`, the test map as markers in the tests on `<branch>-tests`, and `export-map.json`; it prints, never runs, a `gh issue create` command per open brief. `personal.py export --check` fails unless every record of the sidecar is in `records/export-map.json`, mapped or withheld with a reason, naming the count and the first unmapped id (SPEC-0041 rules 24 and 25, ADR-0638).

`python3 scripts/agk/personal.py upgrade [--clone DIR] [--sidecar DIR]` raises the sidecar's `[personal] schema` one step and one sidecar commit at a time to the plugin's, and refuses a newer schema; `personal.py hook install|remove [--clone DIR]` writes or removes the opt-in `pre-push` hook that runs `gate --approve`, the one write under the clone's `.git/`; `personal_state.py detach` removes that hook only when it is unedited, and `doctor.py` on a sidecar checks its pinned copies against `kit/hashes.json` for the recorded `plugin_version` (SPEC-0041 rules 19, 26 and 27, ADR-0637). Personal mode runs from the plugin installed at user scope: `claude plugin install agk --scope user` (verify: the install command and scope flag).

`python3 scripts/agk/personal_adopt.py check|render FILE [--clone DIR] [--sidecar DIR] [--today YYYY-MM-DD]` checks the model's proposals of `/agk:personal-adopt`, refusing each claim whose citation does not exist, and `render` writes the claims left into the sidecar as Draft and Proposed records for the person to confirm (SPEC-0041 rules 13 and 14, ADR-0633).

## Drift audit

    python3 scripts/agk/drift_audit.py [--today YYYY-MM-DD]

A read-only audit of the default branch: protected changes that reached it without an ADR (the last 7 days), done
requirements without a test marker, stale Draft specs and Proposed ADRs, overdue residuals (`(due YYYY-MM-DD)` on
a bullet, or a line of `docs/runs/residuals.md`), and reviewers and CODEOWNERS drift. The installed workflow
`.github/workflows/drift-audit.yml` runs it every Saturday and files at most one issue labelled `agk-drift-audit`;
a clean run writes nothing. GitHub may disable scheduled workflows after a period of repository inactivity: if
scheduled runs stop, start the workflow by hand (`workflow_dispatch`). See `docs/specs/0004-drift-audit.md` and
ADR-0012.

    python3 scripts/agk/drift_audit.py [--today YYYY-MM-DD] [--branch NAME] --print-record-ids

prints, one a line, the Final record comment ids of the window's release commits; the workflow reads each one and passes
them with `--comments FILE`, so a valid release is no finding. An installed copy prints none (amendment 324, ADR-1017).

## Per-PR metrics

    python3 scripts/agk/metrics.py [--today YYYY-MM-DD] [--repo OWNER/REPO] [--print-body [--full]]

Reads the GitHub REST API (`gh api`, GET only) and local git objects, and prints the report for the ISO week before
`--today`: one derived record per closed pull request (rejections, blocked weakenings, deviations, cost class, review
rounds, protected classes, ADRs added, tests before and after, hours open to merge, whether the merged head was
cleared). Review rounds, rejection and the cleared head come from comments whose first line is `Verdict: cleared <short
sha>`, `Verdict: fix list` or `Verdict: rejected`. The installed workflow `.github/workflows/metrics.yml` runs every
Monday and files one issue per week labelled `agk-metrics` (it needs `issues: write`); a week with no closed pull
request is still written. A body that would pass 60,000 characters keeps only `number` and the four core fields in its
table, with one line saying so; `--print-body --full` prints every column, and a body still over exits 4 (ADR-1010).
See `docs/specs/0007-metrics.md` and ADR-0016.

## Measures for a date range

    python3 scripts/agk/measures.py --from YYYY-MM-DD --to YYYY-MM-DD [--json] [--trial] [--repo OWNER/REPO] [--api-dir DIR | --sidecar DIR]

Reads the GitHub REST API (`gh api`, GET only), saved responses (`--api-dir`) or, in personal mode, the sidecar's
`forge/` files (`--sidecar`), and local git objects; it writes no file and posts nothing. The range is UTC days, both
included, at most 92. It prints one row per feature, a brief whose finishing pull request (`Finishes: #n`, else the last
merged one once the brief is closed) merged in the range: its pull requests, the hours from brief to merge (queue, build
and the builder's own turns), rework (fix rounds, rejections, corrections, reopens, follow-ups, first-review pass), backstop
escapes, tokens, Actions minutes and the owner's part (hand and guarded merges, owner lines, owner questions and their
wait). Then the range totals and one row for the merged pull requests tied to no brief. The output holds numbers only,
never a title, a login, a branch or a host; a figure whose input is missing is `unknown`, never 0, and local or personal
mode prints `none (local mode)` or `none (personal mode)` for what it does not keep. `--json` gives the same rows. See
ADR-0659 and amendment 191 (SPEC-0007).

`--trial` adds one `trial` row, a solo trial of the range: speed (pull requests merged, brief to merge median and 90th
percentile, the owner's items and wait including the conductor's `Owner needed:`, park minutes, cleared to merge),
quality (fix rounds per merged pull request, red spells of the default branch and their hours, reverts, a solo person's
confirmations) and cost (tokens per merged pull request, and by the configured tier of the brief's kind). No cost is
estimated. See ADR-0687 and amendment 213 (SPEC-0007).

## The operations checklist

    python3 scripts/agk/metrics.py --save-checklist [--to FILE] [--days N]
    python3 scripts/agk/checklist.py [--root DIR] [--days N] [--saved FILE]

The first command saves one file with GET requests only: the document of `facts.py`, the window's comments with their authors and
Actions runs, the briefs, the listed verdict authors, the open `agk-conductor` issues, the newest weekly `pr tests:`, `pr tests
median:` and `full suite:` lines and, when no weekly line counts a run and the project is not in local mode, the same figures for
the pull requests closed in the window (ADR-0420). By default it is `agk-checklist.json` in the checkout's git directory, which git
never tracks. The second reads that file, writes nothing and makes no network call, and prints nine lines `<n>. <name>:
<yes|partly|no|unknown> <measure>`: machine capacity, conductor runs builders, test optimization, parallel runs, auto-merge,
model selection, conflict planning, smart assignment and cost per pull request. A point it cannot measure prints `unknown` with
the reason, never 0; personal mode prints that for the records it does not keep, and local mode for those that need Actions runs.
The owner's word `AGK-NINE-CHECKLIST` in chat means: run these and give the lines.

A point is `yes` only past its threshold in the optional `[checklist]` table of `agk.toml`: `capacity_use`, `conductor_share`,
`selected_share` and `usage_share` (shares from 0 to 1), `parallel_peak`, `merge_late`, `merge_failed_runs`, `false_hold_rate`
and `idle_minutes`. The defaults are in `scripts/agk/checklist.py` and marked (verify) until measured for four weeks. An
unknown key or a wrong value is refused, naming the setting. See ADR-0374.

## The token figure of a session

    python3 scripts/agk/usage.py [--transcript FILE ...] [--since YYYY-MM-DDTHH:MM:SSZ] [--helpers] [--reads]
    python3 scripts/agk/metrics.py --usage-by-kind FACTS [--before YYYY-MM-DD] [--after YYYY-MM-DD] [--reads]

The first prints `Usage: <n> tokens (input <a>, cache write <b>, cache read <c>, output <d>)` from the running session's
own transcript (with `--helpers`, which only a top-level session passes, also its own sub-agents' transcripts beside
it), each message counted once, `<n>` the sum, or `Usage: not shown
(<class>)` with the class `no-session-id`, `no-transcript`, `unreadable` or `no-usage-record` (ADR-0835); it writes no file, posts nothing and makes no network call, and prints no
text of the transcript. A builder passes `--since` with the time of its previous `Report:` and ends its `Report:` and
`Progress:` lines with the line it prints. The second prints, per kind, the merged pull requests with their tokens, one
line per pull request and, with an optional `[models.prices]` table in `agk.toml` (a tier to a price per million tokens),
one cost line. See SPEC-0045 rules 8 and 9 and ADR-0419.

With `--reads` the first prints instead `Reads: <n> large of <m>; carried <t> tokens (<p>% of usage)`: of the file reads
of the same span (a `Read`, or a command that prints a file whole), the `<n>` read whole whose result is over 350 lines,
their tokens (characters / 4) times the turns after each, and that figure's share of the cache reads; or
`Reads: not shown (<class>)`, never 0. It is the second line of a builder's `Report:`, so the first line stays as the
readers expect. With `--reads` the second also prints, per kind, `reads: <kind> <n> reports, median <p>%, top <p>%
(<k> not-reported)` from the merged pull requests' `Report:` comments. See brief #2326 and ADR-0962.

## The day's model spend

    python3 scripts/agk/metrics.py --cost [--day YYYY-MM-DD] [--days N] [--records DIR] [--save]

Reads the local session records of this clone's sessions (by default `<CLAUDE_CONFIG_DIR or ~/.claude>/projects`, or
`--records DIR`; a reply whose working folder is not the clone or one of its worktrees is skipped and counted) and of
each reply only its usage fields: model, input, output, cache write and cache read tokens, time, branch and session.
It never reads or prints a message's text, and makes no network call. It prints one table per day (`--day`, today in
UTC by default; `--days N` ends there), one row per session, role, brief and model, the day's total, the top five
sessions and briefs, and the share of cache reads against fresh input. With an optional `[cost.prices.<model>]` table
in `agk.toml` (`input`, `output`, `cache_write`, `cache_read`: USD per million tokens; no price ships with the kit) it
adds an estimate in USD; without one it prints tokens only. A figure it cannot read is `unknown`, never 0, and a record file it cannot read is counted and marks the total as a lower
bound. `--save`
writes the day's figures to `docs/runs/cost/<date>.json`. See ADR-0544.

## The sums of the `Report:` lines

    python3 scripts/agk/metrics.py --report-sums FACTS [--after YYYY-MM-DD] [--model ID] [--repo OWNER/REPO] [--api-dir DIR]

Reads the comments of each pull request of a saved facts document (one GET each, or `--api-dir`) and sums the figures
that end their `Report:` lines: one row per pull request with its brief, the reports with and without a figure, the
tokens by kind and the total, then the sums by brief and by role (builder; the other roles post no `Report:` line) and
`usage reported: <k> of <n> reports`. `--after DAY` takes the 7 days from that day. With `--model ID` naming a row of
the `[cost.prices.<model>]` table above it adds USD; a figure without its split, a missing figure or a missing row is
`unknown` or `not priced`, never 0. It writes no file and posts nothing. The weekly metrics issue carries the same
`usage reported:` line. See ADR-0835 and Q-2020-1.

## The signals of use

    python3 scripts/agk/metrics.py --signals [--today YYYY-MM-DD] [--days N] [--repo OWNER/REPO] [--api-dir DIR] [--saved FILE]

Reads `config/signals.toml` (its header and `from`) and every `config/signals.d/*.toml` in name order, one `[[signal]]`
row per file and per shipped feature, the file named by the feature (`ADR-1076` is `1076.toml`, `brief #1163` is
`brief-1163.toml`; ADR-1076). A row has `id`, `feature`, `since`, `kind` of `log`, `comment`, `run`, `commit` or `none`,
and an optional `setting`. It prints the section the weekly metrics issue carries:
`signals: <n> declared; used <a>; unused <b>; new <c>; unknown <d> (14 days to <end>)`, one `unused:` line per row with
no use in the 14 days (ending `; off by <setting>` when that setting is off), one `unknown:` line per row whose reads
were not all answered, never 0, and the decisions dated on or after `from` that no row names. Reads are GET only, at
most 20 (`--api-dir` reads saved answers; `--saved FILE`, a `--save-checklist --days 14` file, serves the comment and
run rows). Neither file nor folder: `signals: none declared`; a broken file: `signals: refused (field: <field>)`, ending
`; file: <file>)` for a row's own file. It writes nothing.
The steward's `Daily:` list carries each unused row as `Built but unused: <id> (<feature>)`. See ADR-0852.

    python3 scripts/agk/metrics.py --signals --draft

Prints one `[[signal]]` block per decision dated on or after `from` that no row names (`kind = "none"`, `reason =
"(verify) for the builder to state"`), each under a comment that names the file to create, and writes nothing; the
registry refuses that reason, so state it before saving the file. In the kit, `check_adrs.py` fails a pull request that
adds such a decision with no row:
`FAIL adrs: ADR-<nnnn> has no row in config/signals.d/<nnnn>.toml (ADR-1018; setting: config/signals.toml)`. See
ADR-1018 and ADR-1076.

## Release pack

    python3 scripts/agk/release_pack.py check <out>/<tag>

Checks one release's evidence pack: a folder named by its tag with exactly `tests.json`, `scans.json`, `coverage.json`,
`bom.json`, `decisions.json` and the index `pack.json`. It reads the folder and git only, with no network, and prints
`ok pack`, or one `FAIL pack: <part> <reason>` line per problem and exits 1, naming the part and never a value. A failed or unknown
check or scan is a `warn pack:` line and passes. A tag that is not a release, or a repository with no release test, is one
`refused:` line. No governance step runs it. See `docs/specs/0052-every-release-carries-one-evidence-pack-named-by-its-tag.md`.

In this repository the tag workflow `agk-tag.yml`, on each pushed tag that passes `check_tag.py`, runs
`release_pack.py make --tag <tag> --out <out>` and `check`, then `sbom.py make --ref <tag> --out <out>/bom.cdx.json` and
`check`, keeps the folder as one workflow artifact `agk-evidence-<tag>` for 90 days and writes the SHA-256 of `pack.json`
and of the bill in the run's summary; it attaches nothing to a release and commits nothing. Under `execution = "local"`
no workflow runs, so a person runs the same two `make` commands with an `<out>` outside the repository. See ADR-1003.

## Doctor

    python3 scripts/agk/doctor.py [--kit-root PATH] [--repo OWNER/REPO] [--json] [ROOT]

A read-only report of what is misconfigured: the ruleset on the default branch against ADR-0001 decision 3 (a minimum, so
stricter is fine), the required status check `governance`, the placeholder team in `config/reviewers.yaml` and CODEOWNERS, a
missing `refs/remotes/origin/HEAD`, the drift-audit workflow (file, schedule, state), and with `--kit-root` the version and every
vendored file against the kit's copy. It reads GitHub with `gh api` (GET only) and holds no credential. A check it could not make
prints `??` with the reason (`gh-unauthenticated`, `no-admin`, `no-kit-root`, ...), never `ok`; exit 0 only when every check is
ok, 1 for an error finding, 4 for a warning or an unchecked item. See `docs/specs/0006-doctor.md` and ADR-0017. Two warnings
keep a project's CI fast and cheap: `ci-drafts` (a workflow of `required_checks` runs on draft pull requests) and
`ci-concurrency` (it has no concurrency group); the five defaults and their snippets are in `docs/guides/project-ci.md`.
With `--kit-root` it also warns `kit-behind` when `version` in `agk.toml` is older than the newest release of the kit's own
repository (the `repository` of the kit's `.claude-plugin/plugin.json`), naming both versions: one more GET, of that
repository's latest release. A kit newer than the newest release (a checkout between releases) is `ok`; a release it cannot
read is `??` (`no-release`, `release-unreadable`, `offline`, ...), never `ok`.
It warns `amendment-unapplied` for each spec amendment on the default branch, added in the last 30 days (the 20 newest
with no applied line), whose adding pull request holds an approval older than a day by an answerer of
`config/reviewers.yaml`: at most 20 more GETs of comments. A failed read is `??`, never `ok` (brief #1967, ADR-0814).
Four warnings say when the start settings do not fit how the project runs (brief #1617, ADR-0686), information only:
`tier-use` (each tier's count of the open briefs, and a tier a brief kind uses that gets none), the `launch-adapter` lines
for a cloud session with `auto_start` on (`not run here`) and a `.ps1` adapter off Windows, `review-ceiling`
(`reviews_in_flight` under `max_builders`) and `slot-use` (with `builder_start = "assign"`, slots whose newest marker is
over 24 hours old and the runs of the last 24 hours that decided `none`).

## Stalls

    python3 scripts/agk/stalls.py [--json]

Lists every place where the project's pull requests or sessions have stopped, each with its cause and its fix in one line:
`stall <kind> #<n>: <cause>; fix: <one plain step>`, or `no stall`. The kinds are `stale-label` (green checks, `agk:ci-running`
still on after 10 minutes), `no-verdict` (`agk:review` for 30 minutes with no verdict naming the head), `stuck-run` (a required
run queued or in progress for 60 minutes, or cancelled with no newer run), `red-default` (the issue "The default branch is
red" is open), `idle-capacity` (the plan names sessions to start and no brief was taken for 15 minutes) and `claim-no-pr` (a
live take with no pull request and no post by its session for 2 hours). `--json` gives the same. It reads with `gh api` (GET
only) and writes nothing; exit 0 with no stall, 3 with any, 1 when the repository cannot be read (ADR-0205).

## Steward memory

    python3 scripts/agk/steward.py start --session ID
    python3 scripts/agk/steward.py refresh --session ID [--since UTC-TIME]
    python3 scripts/agk/steward.py record --kind KIND (--text TEXT | --file FILE) [--repeat ID | --prevent-of ID]
    python3 scripts/agk/steward.py show ID
    python3 scripts/agk/steward.py find WORD
    python3 scripts/agk/steward.py end --session ID [--calls N] [--tokens N]
    python3 scripts/agk/steward.py setup [--adopted] [--detect FILE] [--answer TEXT] [--approvals TEXT]
    python3 scripts/agk/steward.py first-run [--folder DIR]

The memory in force is a digest kept as the memory issue's body (ADR-0873): `start` reads it from the listing and one
`since` page, and prints a summary of at most 80 lines; a missing or hand-edited digest, and a UTC day's first start, read
every page and rebuild it (`digest: rebuilt (<reason>)`, `digest: drift <kind> <count>`); `end` writes it. `show ID`
prints one note in full with one GET, `find WORD` searches the digest with no call. `record --kind Lesson` needs a
`Prevent:` line (`done <check|tool|skill> <path> <sha7|#pr>`, `brief #<n>`, `draft F-<id>`, in a project `kit-defect #<n>`);
`--repeat ID` counts a lesson seen again and `--prevent-of ID` names an older lesson's prevention. In personal mode the
digest is `docs/runs/steward/memory-digest.md` of the sidecar.

Outside a git repository each command of `steward.py`, `steward_daily.py`, `steward_evidence.py`, `steward_onboard.py`
and `steward_owner.py` prints `outside: no project here`, exit 3, and writes nothing (SPEC-0066 rule 8, ADR-0663).
`first-run` prints `first-run: <step>` for the folder (default the working one): `kit`, `project`, `adopt`, `greet` or
`greeted`; only `greet` writes, one line of a hash of the folder's path and the date in `agk-greeted.txt` of the person's
Claude folder (`CLAUDE_CONFIG_DIR`, else `~/.claude`), never in the folder itself.

## Day zero

    python3 scripts/agk/day_zero.py offer [--folder DIR]
    python3 scripts/agk/day_zero.py keep --yes --id TOPIC --answer-file FILE [--who NAME] [--folder DIR]
    python3 scripts/agk/day_zero.py commands --name NAME [--shell posix|powershell] [--step N] [--public]
    python3 scripts/agk/day_zero.py write --root DIR [--folder DIR] [--answers FILE]

Before a repository exists (brief #1584, ADR-0664). `offer` prints `offer: github` for a folder that is not a git
repository with `origin` and not a personal-mode project, else `offer: none`. `keep` writes one answer, quoted as given
with its UTC time, to `agk-day-zero/<hash>.json` of the person's Claude folder, the hash being the greeting mark's, and
only with `--yes` (else exit 2, nothing written). `commands` prints step N of eight commands (seven with `--keep-email`;
step 4 sets the account's noreply email from `gh api user` before the first commit, brief #2274) for the person or,
with `[steward] run_setup` on, the steward to run (the README in PowerShell with `Set-Content -Encoding utf8`),
private unless `--public`, the next only after an exit of 0, and `done:` after the last; a name outside letters, digits, `.`, `_` and `-` is refused (exit 2). `write` writes `docs/sources/day-zero.md`
(`Kind: other`, SPEC-0043 rule 1) and with `--answers` the `vision` skill's answers file, removes the kept file, and
never overwrites a source (exit 1).

The steward's notes (SPEC-0059 rule 8, ADR-0557): one open issue labelled `agk-steward`, created when none is open, one
comment per note under a fixed first word (`Decision`, `Ranking`, `Term`, `Persona`, `Person`, `Pattern`, `Gap`, `Risk`, `Lesson`,
`Owner question`, `Triage`, `Override`, `Onboarded`, `Setup`). `start` reads the notes first, with `since=` from the last one seen,
prints the newest of each kind, posts `Started: steward <session> <UTC time>` and exits 1, writing nothing, while another
steward's marker is live (60 minutes, no `Ended:`); at 500 comments it opens a new issue that carries the open owner
questions and closes the old one. `record` refuses an unknown kind or a text the data guard matches (exit 2). `setup`
(SPEC-0062 rules 9 and 11, ADR-0679) prints one `Setup: <matter>: <choice> because <reason>` line per AGK matter, the
plain questions left and, with `--answer`, the `run:` install command; after the install `--answer` is refused (exit 2). A failed
GitHub call exits 4. In personal mode the notes are `docs/runs/steward/memory.md` of the sidecar and nothing is posted.
In solo mode (SPEC-0062 rule 4) a start with no `Person:` note prints `ask:` with the one question to the person, and a
`Person` note is `<business|technical>: <their words>`, ending `Who: ProductOwner` (else exit 2).
`end` writes the pass's counted calls and tokens on its `Ended:` marker, `not shown` for a figure not given, never 0.

## Steward evidence

    python3 scripts/agk/steward_evidence.py stage [--date YYYY-MM-DD]
    python3 scripts/agk/steward_evidence.py settle --question FILE [--stage STAGE]
    python3 scripts/agk/steward_evidence.py answer --question FILE --number N [--recheck FILE]
    python3 scripts/agk/steward_evidence.py triage --finding FILE
    python3 scripts/agk/steward_evidence.py skill --step STEP
    python3 scripts/agk/steward_evidence.py root-cause --brief FILE [--redesign FILE] [--date YYYY-MM-DD] [--triage T]

The steward's evidence rule, answer form and triage (SPEC-0059 rules 2, 3, 4, 6, 7, 12 and 19, ADR-0558). `stage` names
the stage in the owner's words from the files (`docs/discovery/`, `docs/plan/scope.md`, a `*-stack-options.md` ADR,
`docs/plan/milestones.md` or `scope-lock.md`) and one GET of the open `agk-conductor` issue, which makes it `build`, and
a second line `pull request: <discovery|design|technical design|plan> (plan.stage_pulls: stage)`, `pull request: one per
step (plan.stage_pulls: step)` or, for `build`, `pull request: the build's own` (brief #2021, ADR-0836). A
question file is JSON: `id`, `class` (`technical`, `requirement`, `business`, `scope`, `date`, `cost` or `signoff`),
optional `changes`, `reverses` and `ranking`, and `findings`, each `source` (1 owner decision, 2 Approved spec or
requirement, 3 signed-off prototype, 4 source document, 5 AGK rule or code), `answer`, `place` and `rule`. `settle` prints
the comment `Answer: Q-<id> <answer> (evidence: <source and place>; rule: <rule>)` (exit 0) or `owner: <reason>` with the
recommendation and a `Gap:` to record (exit 3); `answer` posts that one comment, with a `Class:` second line, and nothing
on an owner question. A requirement answer is posted only when `--recheck` (JSON `answer`, the fresh reviewer's) agrees;
otherwise both answers go to the owner, as does a class the owner overrode twice in seven days. A finding file is JSON: `id`,
`triage` (`kit brief`, `kit correction`, `kit question`, `project brief` or `owner question`), `why`, `text`, optional
`cause` and `reproduced`; `triage` prints `file`, `draft` (a kit filing from a project, until build (e)) or `ask` and the
`Triage:` note, or refuses (exit 2) a text without its `Modes:` line, failing the brief shape or the neutrality list, an
unreproduced cause, or a filing above `[steward] auto_file` without an `Owner said` line. `skill` prints the step's skill
from the agent file's table, or `no skill:` (exit 3). A finding with `cause` whose brief text has no `Fix type:` and
`Root cause:` line is refused (`setting: Root cause:`). `root-cause` (brief #2095, ADR-0870) prints the owner's decision
packet of a redesign (exit 3): `cause:`, `open root-cause brief:`, `stage:`, `release: <milestone> <date>` (the earliest
open milestone dated on or after the day, among `[plan] active_milestones` when set; `none dated`; `unknown` when the
milestones cannot be read; in personal mode the `Target:` lines of `docs/plan/milestones.md`, no GET), `recommend:`
(`redesign now` before build or with no dated release; `patch now; root-cause brief parked until after <milestone>` in
build with one; `the owner decides` when unknown), `why:`, `cost:` from the drafts' `Expected:` lines, `reversible:` and
`impact:`. A `root` fix prints `no packet: ...`, an open root-cause brief of the cause `recurrence: #n: ...`, and a kit
triage in a project `kit defect: ...` (exit 0). Filing a `patch`, `steward_owner.py file-brief` posts one `Recurred:
<k+1> times; newest #<new> (<day>)` on its root-cause brief (printed in personal mode), and the daily list adds `Root
cause recurred (<day>): ...`. A failed GitHub call exits 4.

## Steward daily list

    python3 scripts/agk/steward_daily.py daily
    python3 scripts/agk/steward_daily.py bundle --question FILE

The steward's measured quality (SPEC-0059 rules 3 and 13, ADR-0560). `daily`, run after `steward.py start`, posts at the
first start of a UTC day one `Daily: <date>` comment on the memory issue for each day since the last list (the days
missed are listed; no scheduler): each steward `Answer:` with its comment id and evidence, each pass's calls and tokens,
each brief filed without an `Owner said` line with its priority, the owner questions asked and answered, the override
share (owner overrides over steward answers) and any warning (two overrides of one class in seven days, until a
`Decision:` names `class <class>`). It first posts one `Override: Q-<id> class <class>: ...` note per new override. It
reads the repository's comments and issues once each with `since=`; a figure it cannot read is `unknown`, never 0. In
personal mode it prints the list. `bundle` prints what the fresh reviewer is given: the question and its cited evidence,
never the steward's answer (ADR-0430's form). The list ends with the decision lines (brief #2096, ADR-0871), read
from files: a `Waiting decision: ADR-nnnn (<n> days; impact: ...): recommend ...` line for each of the five oldest
Proposed ADRs that no Final record accepts and that are more than seven days old, then `and <n> more: check_adrs.py
--index`, and a `Ruling:` or `Ruling expired:` line for each standing ruling that ends within seven days, has ended or
has no end date; in a project the lines carry no impact part. A failed GitHub call exits 4.

## Decisions in force

    python3 scripts/agk/check_adrs.py --index [--area REQ-nnn]

The decisions in force by requirement (brief #2096, ADR-0871): one block per `Requirements:` id with its title from
`docs/requirements.md`, each Accepted ADR or one a Final record accepts, the `Amends: ADR-n (decision k)` part changes
under the ADR they change, and the Proposed ones no record accepts last as `waiting`; Superseded and Rejected ADRs are
left out. It prints only and exits 0; an `--area` that `docs/requirements.md` does not hold is refused naming `--area`.
The `adrs` step fails a `Supersedes:` or `Withdraws:` whose target does not say `- Status: Superseded by ADR-<new>`, a
`Superseded by` that ADR does not name, and, against the base, an added ADR whose `## Decision` changes another with no
field naming it, or a standing ruling with no `Ends:` and `Root cause:`.

## Steward onboarding

    python3 scripts/agk/steward.py onboard [--again]
    python3 scripts/agk/steward_onboard.py onboard [--again]

The steward's first start (SPEC-0059 rule 20, ADR-0562). With no `Onboarded:` note in the memory it names the entry
point: `day 0` (no Approved spec, no `agk-brief` issue; stage `start`, nothing harvested), `execution` (an open
`agk-conductor` issue, or `docs/plan/scope-lock.md` and a closed brief) or `planning` (the stage of `steward_evidence.py
stage`). Planning and execution harvest, by list pages only: the first lines of the repository's comments
(`Maintainer answer:`, `Answer:`, `Question:`, `Owner needed:`; an answer or `Owner needed:` only from a listed verdict
author or spec approver of `config/reviewers.yaml`), the open `agk:parked` issues, Accepted ADRs,
`docs/runs/decisions/`, Approved specs, `docs/requirements.md` statuses, `docs/design/signoffs.md` and the last line of
`check_plan.py --trace`. The notes are marked `harvested`, each line with its source: `Decision:` (at most 50 lines a
note), one `Owner question:` per open question and per question whose answers disagree, `Risk:` for parked work and
`Gap:` for a source that cannot be read. A line the data guard matches is withheld, naming the class. It ends with
`Onboarded: <stage> <date>, <n> decisions, <n> gaps, <n> open questions` and prints the summary. Onboarded already, it
writes nothing; `--again` writes only lines no note holds. Personal mode reads the files only and writes the sidecar
file. Exit 4: the memory or the stage cannot be read.

## Outbound data guard

    python3 scripts/agk/steward_outbound.py check (--text TEXT | --file FILE) [--root DIR]

Checks a text bound for the kit repository from a project (SPEC-0059 rule 6, ADR-0561), fail closed: the tokens of
`config/neutrality.txt` (and `kit/templates/neutrality.txt` where present), the data guard's detectors with the
`[guard] patterns`, URLs and names of the hosts of the project's git remotes, and repository names other than the
kit's. A match prints one line per class naming the setting, never the value, and exits 2; so does a list or the
remotes that cannot be read. A clean text prints `ok outbound` (exit 0). The steward's guard denies a post to the kit
repository that this check refuses.

## Steward and the owner

    python3 scripts/agk/steward_owner.py ask --qid Q --on N --file FILE --packet FILE
    python3 scripts/agk/steward_owner.py ask --target pr:N --qid Q --file FILE --line FILE
    python3 scripts/agk/steward_owner.py packet FILE | --template
    python3 scripts/agk/steward_owner.py approve --ask Q --said FILE --at TIME [--by LOGIN]
    python3 scripts/agk/steward_owner.py relay --qid Q --on N --answer TEXT --said FILE --at TIME [--conductor ID]
    python3 scripts/agk/steward_owner.py park --pr N [--conductor ID]
    python3 scripts/agk/steward_owner.py ready --plan FILE --trace FILE --session ID [--start]
    python3 scripts/agk/steward_owner.py defect --title TEXT --file FILE [--refusals N] [--post]
    python3 scripts/agk/steward_owner.py defects
    python3 scripts/agk/steward_owner.py reads [--session ID] [--refused]
    python3 scripts/agk/steward_owner.py standard [--playbook SLUG]
    python3 scripts/agk/steward_owner.py confirm --said FILE --at TIME [--by LOGIN]
    python3 scripts/agk/steward_owner.py research --said FILE --at TIME --describe TEXT [--server NAME]
    python3 scripts/agk/steward_owner.py draft --slug SLUG
    python3 scripts/agk/launch.py role --role steward|conductor --session ID [--adapter COMMAND]
    python3 scripts/agk/launch.py prompts --plan FILE|- [--resume] [--adapter COMMAND | --job]

The owner's question and its relay (SPEC-0059 rules 2, 5, 10 and 14, ADR-0559). `ask` takes one plain business sentence
with its choices and `I recommend` and no kit term, records it as an `Owner question:` note, prints it for the chat and
posts `Question: <Q> for the maintainers: <sentence>`. Both forms of `ask` also take `--packet FILE`, the decision packet,
and refuse without it (brief #2097, ADR-0872); `packet FILE` checks one and `packet --template` prints its parts. `relay` posts the owner's reply as `Maintainer answer:`, `Owner
said (<UTC time>): "<words>"` and `Who: ProductOwner`, refuses it without a well-formed quote, then removes the owner
wait's `agk:parked` and tells the conductor `parked #<n> answered <Q>`. `park` is the steward's pass of the owner wait on
one pull request. `ready` starts the conductor through `launch.py role` only when the plan check's trace ends `ok plan`,
no brief is malformed, the scope is locked and no open owner question blocks the first milestone; else `not ready:`
lines, exit 1. In personal mode everything is printed and nothing is parked. `defect` drafts a kit-defect report (kit version, machine, reason codes, redacted refusal lines, what should happen), checks it with the outbound guard and, with `--post`, files it labelled `agk-kit-defect`, which the plan never offers; `defects` lists the open ones one line each; `reads` checks `gh api rate_limit` and, once per session, names the setting that refuses it and the step that restores it (brief #1411, ADR-0594). `launch.py prompts --job` prints each builder prompt with its job line and, first, `Job: <kind> #<item>` for a start with no adapter (a cloud runtime), since every adapter start already carries it (SPEC-0064 rule 4, ADR-0855). `launch.py role` prints a role's prompt or
calls the adapter once; a refused start prints `stuck: <role> <session> not started (<why>)`, exit 1.

The one-yes approval (SPEC-0062 rules 13, 14 and 16, brief #1690, ADR-0703). `ask --target pr:<n> --line FILE`
reads the pull request's full head with one GET, refuses a closed one and a line this command never writes (`Merge:`,
`Verdict:`, `Final:`, `Correction:`, another head, another Q id; `Confirmed:` in team mode), records the ask with its
head, link and session (`AGK_SESSION`, else the memory's newest open `Started: steward <id>`), keeps it as the session's one open ask (a newer ask closes the older) and posts today's `Question:`
line. `approve --ask <Q> --said FILE --at TIME` takes the person's one-line reply to that latest open ask: it refuses an ask of
another or an ended session, a moved head, a closed target, an older ask, a reply time before the ask or after now, an ask older than four times `[flow] owner_wait_minutes` (24 hours when unset
or 0), a supervisor-started steward, a data-guard match, a question mark or a condition word, and in team mode a `--by`
outside `spec_approvers`; `Not yet` is recorded and posts nothing. On a yes it records a `Decision:` first (a memory
that cannot be written posts nothing), then posts the line it reads again from the stored ask, with `Owner said`, `Asked`
and `Who: ProductOwner` lines, by `-F body=@<file>`: a `Maintainer answer:` form in either mode, and, only with
`review_mode = "solo"` and one person listed (brief #1691, ADR-0704), it posts the `Approve:` or `Confirmed:` body too
and reads it back; a post GitHub marks with an app of `agent_apps` does not count, so it says so and prints the body to
paste, as it does in a cloud session (`common.REMOTE_RUNTIME`) and with nobody or two people listed. Team mode posts no
approval, naming `review_mode`. In personal mode (a `REQ-nnn`, `SPEC-nnnn` or `ADR-nnnn` target) it prints the
`personal.py confirm` command and posts nothing. These two are the steward's natural path (`skills/confirm/SKILL.md`,
`docs/guides/steward-voice.md`, brief #1692); the standard's `confirm` below is another command.

The standard (SPEC-0072 rule 8, brief #1601, ADR-0681; `docs/guides/engineering-standard.md`). `standard` prints the
composed standard of the declared work type, or of `--playbook`: one plain screen in solo mode, the full list in team
mode, or the work-type question when there is none. `confirm` records one `Setup: standard: confirmed` entry only on an
explicit yes (in team mode `--by` a spec approver), else `not confirmed: nothing applied`, exit 1; `ready` is not ready
without it while a work type is declared. `research` records the web-research permission and, only on a yes, prints
`search: <TEXT>` for a generic description; with `--server NAME` (SPEC-0077 rule 7, brief #2044, ADR-0845), a name
outside `packs.servers` (listed in `[packs] mcp` and declared by a pack in use that `packs.py verify` passes) is refused
before anything is recorded, `refused: the documentation server is not allowed (setting: packs.mcp)`, exit 2, and on a
yes the record ends `(server: NAME)` and `server: NAME` is printed beside `search:`. `draft` writes the project playbook on `default.toml` and its Proposed ADR,
never `[delivery] work_type`.

## Autopilot status

    python3 scripts/agk/autopilot.py status [--week] [--root DIR]

`agk status` (SPEC-0064 rules 3, 5 and 10, ADR-0584): the running jobs of this machine from their records (kind, item,
head, since, last event), each `claude` process with no record as `unrecorded: process <pid> (not adopted)`, the
queue, the owner's waits, the held jobs and one `quiet:` reason, from the reads of one pass; it posts nothing. A
`refusals today:` line counts the hooks' refusals of the UTC day by reason (brief #1410, ADR-0593). `--week` prints the week of `agk-autopilot.jsonl` in the temp folder and the tokens per merged pull request, `unknown`
where a figure cannot be read.

    python3 scripts/agk/autopilot.py on|off|budget on|budget off [--today]|retry N [--root DIR]

`agk autopilot` (SPEC-0064 rules 7, 8 and 11, ADR-0587): `on` installs the one scheduler entry (a tagged crontab line
or the Windows task `agk-autopilot`, every `[autopilot] interval_minutes`) and runs the machine checks, each `ok:` or
`warn:` naming its setting, changing no power setting; `off` removes the entry. Both print, never write, the protected
`agk.toml` change of `[autopilot] mode`. `budget off [--today]` relaxes `daily_budget`, `budget on` ends that, and
`retry N` lifts a hold, each kept in `<git dir>/agk/autopilot.json`; `status` starts with the mode and the budget line,
then, on a laptop with WSL whose `[autopilot] primary` is set, one `supervisor:` line for both sides (brief #2492,
ADR-1027): with `adapter_windows`, `adapter_wsl` and `primary`, each side's `watchdog --pass` writes its heartbeat to
the shared folder and a standby starts nothing while the primary passed within three intervals.

    python3 scripts/agk/autopilot.py jobs [--claim] | next [--brief N] [--root DIR]

`agk next` (SPEC-0064 rule 13, ADR-0589): `next` runs one job in the foreground (the next review, fix or build job by
the supervisor's rules, or the build of brief N), waits for its end and posts nothing; in personal mode it reads the
files forge. `jobs` prints the pass's `job:`, `held:` and `not started:` lines from GitHub, and `--claim` posts one
`Started:` claim per build or fix job first: CI mode's launcher task reads them and starts one cloud session per job.

## Steward voice

    python3 scripts/agk/steward_voice.py check FILE
    python3 scripts/agk/steward_voice.py choose FILE
    python3 scripts/agk/steward_voice.py form FILE
    python3 scripts/agk/steward_voice.py confirm FILE --answers FILE
    python3 scripts/agk/steward_voice.py shortened --rules N[,N]
    python3 scripts/agk/steward_voice.py explained FILE
    python3 scripts/agk/steward_voice.py playback FILE --reply TEXT
    python3 scripts/agk/steward_voice.py offtopic --product TEXT

The steward's voice (ADR-0582, brief #1382). `check` reads a reply to a person and prints one `voice: rule <n>:` line per
broken rule, naming the rule and never the text (exit 1), or `voice: ok`: the first line is an ask or an answer; at most
5 bullets, 12 lines and 100 characters a line; more than three choices only with a "more"; a decision names its
recommendation; a status is three lines (`Done:`, `In progress:`, `Waiting on you:`); no kit term of SPEC-0059 rule 5's
list. `choose` renders a decision JSON (`decision`, `options` of `label` with optional `score`, `group` or `ruled_out`,
`recommend`, `because`, optional `ask`) as `Decision: · Options: A / B / C · I recommend · Reply`, dropping what the
evidence rules out, grouping kinds, keeping the best three by score with `say more for N other options`, or asking the
one sharper question. `form` renders 1 to 5 inputs (`name`, `default`, optional `choices`) as one form with each default;
`confirm` plays the answers back in at most three lines. `shortened` records one `Shortened:` marker, counted in the
daily list. In `check`, a term of the guide's `Kit terms` list passes only with its one sentence in the sentence that
first names it, and only once: `explained` records each term a reply explains for the first time as one `Term: kit:`
entry, and a later reply that explains it again fails (SPEC-0062 rule 5). `playback` exits 0 (`go on`) only when the
play-back is three sentences or fewer and `--reply` is a plain yes, else 1 (`play back again`); `offtopic` prints the one
line back to the product. Exit 2: a refused input; exit 4: the memory cannot be written.

## Conductor routines

    python3 scripts/agk/conductor.py watch [--since 2026-11-06T10:00:00Z] [--once]
    python3 scripts/agk/conductor.py sweep
    python3 scripts/agk/conductor.py merge-queue [--dry-run] [--max-batch N]
    python3 scripts/agk/conductor.py rerun --pr N [--apply]
    python3 scripts/agk/conductor.py check-verdict FILE [--pr N] [--root DIR] [--open-briefs FILE]
    python3 scripts/agk/conductor.py lease (--show | --take NAME | --release NAME)
    python3 scripts/agk/conductor.py watchdog [--session NAME] [--install] [--pass] [--conductor-only]
    python3 scripts/agk/conductor.py review --pr N [--start]
    python3 scripts/agk/conductor.py plan-body [--write] [--since-start] | --close-complete | --why NAME FILE
    python3 scripts/agk/session.py prompt --brief N [--session ID] [--follow-up TEXT]
    python3 scripts/agk/session.py slot (--take | --renew | --release | --next) SLOT
    python3 scripts/agk/session.py summary --pr N --file FILE

The restart line (brief #2482, ADR-1024). After `lease: free`, `lease --show` prints one more line, read from the newest
`Started: <session> <UTC> ...` comment on the plan issue by a listed verdict author (a `Started: cb...` builder or
`Started: steward...` line is no conductor start): `restart: due (no live start)` when there is none or a `Conductor:`
marker was stamped at or after it, under any name; `restart: wait <m> min (start <session> <UTC> has not taken the lease)`
while that start is younger than 15 minutes (`START_GRACE`, the lease's 10 plus 5); `restart: due (start <session> <UTC>
took no lease in <m> min)` after; and `restart: none (agk paused)` while paused. A held lease prints none, the exit stays 0
and no call is added. A cloud launcher restarts the conductor when the line says `restart: due`, never on a time window of
its own; changing the launcher tasks to that rule is the owner's step.

The last line (brief #2607). After the `restart:` line, paused or not, `lease --show` prints a third line from the same
`Conductor:` marker: `last: <name> released <UTC> (<m> min ago)` for a released marker at its stamp, `last: <name> lapsed
<UTC> (<m> min ago)` for an active marker whose 10 minutes ran out, at its stamp plus 10 minutes, and `last: none` when no
listed verdict author wrote one. Minutes are whole, rounded down and never negative; a stamp that is no real time prints
`last: <name> unreadable time`. The first two lines are unchanged, so `setup.py` and a launcher read them as before. On
`restart: due (no live start)` the steward says from this line since when nothing has run the conductor and names no
restarter.

The plan's tracker (brief #2444, ADR-1019). `plan-body` prints the block between `<!-- agk-plan-tracker -->` and
`<!-- /agk-plan-tracker -->` of the `[flow] plan_issue` body: each milestone's counts and due date, one `#<brief> merged
#<pr>` line per merged pull request whose `Brief: #n` names an issue of it, `slipped:` with the owner's `why:` (else `not
stated`) for one past due with work open, and `complete: ready to close`. `--write` edits only that block, when it changed;
the supervisor's pass runs it at most once an hour while it holds the lease. `--close-complete` closes the complete
milestones and `--why NAME FILE` sets one slip's reason: both are a person's commands. Unset `plan_issue` or personal mode
reads nothing and names the setting.

Problem issues (brief #2418, SPEC-0048 rules 1, 3 and 13). `sweep` prints `PROBLEM #<n> <line>` for each open
`agk-problem` issue, the line `front_door.py status --issue` prints, and `NEEDS-YOU: problem #<n> <what>` when it waits
for the person (an entry that fails `check-issue`, the answer to a round, or the go); a read that fails prints `PROBLEM
#<n> unknown (cannot be read)`, and personal mode prints none. `watch` also wakes on a listed approver's `Auto-pilot: on`
or answer on an open problem issue, never on one posted through an agent app.

Waits that cost no model turns (brief #1310, ADR-0554). `session.py watch --pr N` and `watch --assign ID` take
`--until-event`: they return only on an event, printing every event line of one read, or after `[flow] wake_minutes` (110
by default) with `renew: no event`, renewing a slot's lease every 240 s themselves. `session.py summary --pr N --file FILE`
posts the pull request's one working summary (`Summary: <head>` and the file, at most `[flow] summary_lines` lines, 25 by
default) and edits it in place on the next run; `resume --pr N` prints it with the `git diff` since its head. `conductor.py
watchdog --pass` runs the review queue's fingerprint, the plan and the sweep as scripts and starts one conductor job only when
they changed since the last job, the plan starts a brief, or no job ran for 24 hours; `--install --pass` prints the line that
runs it every 10 minutes.

The conductor's watch and sweep (brief #643, ADR-0308). `watch` ends on the first poll that finds a comment created after
`--since` (default: the start) whose first line starts `Question:` or `Report:`, or is an owner's answer or approval (an
`Answer: Q-…` or `Maintainer answer: Q-…`, or an `Approve:` by a listed spec approver; brief #1112, ADR-0475), on an open
issue labelled `agk-brief` or an open pull request, and prints `<number> <first line>` for each; on a poll with none it also prints, at most once per 5 minutes, `HELD VERDICT #<n>` for each open, ready pull request that `sweep` would print it for, the same one again only after a further 15 minutes (its marks in the git directory; brief #1125, ADR-0482); `--once` reads once and prints `nothing new` when there is none.
`sweep` prints `#<n> <head7> <state> <age>` per open pull request (`draft`, `ready: no verdict`, `fix list on <head7>`,
`cleared on <head7>`, `cleared, head moved`, `waiting: Approve SPEC-nnnn at <head7>`, `blocked: Question Q-n unanswered <age>`,
`checks pending`, `red`), then the latest run of the default branch and any open red-branch issue; a `Question:` or `Report:`
that no listed verdict author answered within `conductor_late_minutes` (30 by default) is marked `LATE`. Then a taken brief with no
branch `claude/brief-<n>`, no pull request and no `Progress:`, `Report:` or `Question:` after its take, older than
`silent_minutes` (30 by default), is listed as `SILENT <brief> <session> <minutes>` with the line to re-fire it; a brief with a
`Report: ... escalate` never is (brief #669, ADR-0322). The poll interval is
`conductor_poll_seconds` (60 by default), all of the `[flow]` table of agk.toml. Both read with `gh api` (GET only) and write
nothing; the conductor guard allows exactly these forms.
Both also read the Tells to the conductor's id (its lease name, else `AGK_SESSION` with `AGK_ROLE=conductor`) on the
open `agk-conductor` issue (brief #1970, ADR-0823): `watch` ends on a new one with `<issue> Tell: <id> <message>`, and `sweep`
prints each unread one once as `TELL <comment id> reply-to <steward session|none>: <line>` (the steward's session only for a
Tell signed `Who: AGK steward`), moving the `inbox` mark in the git directory after it printed them; with no id, no listed author or a failed
read it prints one `TELL:` line naming what is missing; with no `agk-conductor` issue it prints none.

`merge-queue` (brief #643 build (b), ADR-0329) is the batched merge: with `auto_merge` on, it judges every open pull request by
`merge_cleared.py`'s own holds (a cleared head, green required checks, every hold of SPEC-0039 rule 5, the clearing verdict by a
listed verdict author), prints `not queued: #<n> <sha12>: <reason>` for a cleared one that is held, and merges the rest in the
order of their verdicts, at most `--max-batch N` of them (5 by default), each through
`python3 scripts/agk/merge_cleared.py --pr <n> --sha <head>` with its line printed in full and no wait for the default branch's
run in between. It stops at the first run that is not a merge (`merge-queue: stopped at #<n> (exit <code>); merged: ...`), then
waits once for the default branch's run on the last merge (`full_run.covered`, polled every `conductor_poll_seconds` for at most
`merge_queue_wait_minutes`, 60 by default) and prints `<branch> green at <sha12> after the batch #a #b`, or
`stopped: <branch> red at <sha12> after the batch #a #b` (exit 1); in local mode there is no run to wait for. `--dry-run` prints
the order and merges nothing. It posts nothing; the guard allows the dry run always and a run that merges only with `auto_merge`
on in the checkout and on the default branch, and builders are asked first (`.claude/settings.json`).

`watchdog` (brief #1237, ADR-0525) is one pass, for local mode: when no live conductor holds the lease on the plan issue, `auto_start` and `launch_adapter` are set in the checkout and on the default branch, the project is not paused and the machine's free memory holds one builder (`builder_memory_gb`), it starts one conductor through the adapter (`conductor-local`, or `--session NAME`), which takes the lease itself; otherwise it prints why and starts nothing. It posts nothing. `--install` prints the one scheduler line that runs it every 30 minutes (`schtasks` on Windows, a crontab line elsewhere) and runs nothing; the person runs that line. It is not a command of the conductor's session, and its guard does not allow it. [Local mode, "Running unattended"](local-mode.md#running-unattended) says how to set it up.

`review --pr N [--start]` (brief #1248, ADR-0528) puts a fresh reviewer at the gate when `[flow] reviewer_slots` is 1 or more
(0, the default, prints `review: off` and changes nothing). It reads the pull request, its comments and the `Review:` lines on the
conductor issue and prints one line: the head has its verdict; a slot has it, and the conductor gives no verdict until
`review_minutes` pass (`[flow]`, else `[capacity]`, else 15); the fallback is due; no slot is free; or `review: ask Review: r<k>
#<n> <head>` for the conductor to post. In local mode `--start` posts that line and starts one reviewer session through
`launch_adapter`, as `launch.py` starts a builder (`auto_start` and the adapter set in the checkout and on the default branch,
not paused, `[flow] min_free_memory_mb` held). With slots counted, `check-verdict --pr N` refuses a verdict without the slot's
marker lines (`agent: architect-review`, `tier: strongest`, `session: r<k>`) unless it ends `(conductor fallback)`, and refuses a
fallback before `review_minutes`, after the reviewer's verdict, or with no `Review:` line for the head. The conductor guard
allows both forms, `--start` only with the adapter configured.

The last private routines (brief #700, ADR-0330). `rerun --pr N` reads the pull request and the `pull_request` runs of its head and
prints one line per cancelled run; `--apply` reruns them (catch log row 18). When every run of the head skipped (a push to a ready
pull request, row 19) it prints the one step that starts them, converting the pull request to a draft and back through the
runtime's `ccr/convert_to_draft` and `ccr/ready_for_review` routes `(verify)`, and takes it only with `--apply`; a draft is left
alone. `check-verdict FILE` prints `ok`, or the problem of the verdict's `Final:` lines by the router's own reading
(`common.verdict_problem`), or that its first line is not a verdict or a `Correction:` with text; exit 1 on a problem, nothing
read on GitHub. With `--pr N` it also refuses a verdict on another head, a `Final:` path the head does not have and a fix list
with no item on a pull request with no Proposed ADR, and a read that fails is an error (brief #854, ADR-0388). A fix item or `MALFORMED:` line written
`rename <old> to <new>` whose new name the tree, another open brief or an open pull request holds is refused, naming the item,
the holder and a free name; the open briefs come from `--open-briefs FILE` or the read cache, `--root DIR` names the
checkout (brief #1441, ADR-0602). `lease` is the active-conductor marker: one comment `Conductor: active <time> <name>` on the plan issue that
`plan_issue` of the `[flow]` table names (absent: the lease is off), valid 10 minutes, renewed at every `watch` pass (`watch` returns within 5 minutes with `tick` and any `STALL` lines; ADR-0368, ADR-0402); `--take NAME` posts or edits it in place
unless another name holds a valid lease (exit 3, naming the setting) and keeps the name in the git directory, `--release NAME`
marks it released, `--show` prints `held by <name> until <time>` or `free`; `merge-queue` refuses to run while another name holds a
valid lease. `session.py slot` runs a builder slot when `[flow] builder_start = "assign"` (brief #776, ADR-0362): `--take`, `--renew` and
`--release` keep the slot's 10-minute lease on the assignments issue (a held slot exits 3), and `--next` renews it and prints one
next step; `watch --assign <slot>` renews it too and returns within 5 minutes with `no event` (ADR-0368). With `assign`, every router run keeps the plain issues
`No live conductor` and `Builder pool down` (label `agk-health`) in step with the leases; a slot counts toward `Builder pool down` only when it ran within `slot_active_days` of the `[flow]` table (7 by default), and one never seen or older is listed as retired (ADR-0498); `route.py --health [--dry-run]` is that check alone, for local mode. `doctor.py` prints each slot's four scheduled minutes and warns of a slot with no run in the last hour (`slot-schedule`, ADR-0402). Each scheduled start runs `session.py slot --take <slot>` and ends on exit 3; then `slot --next <slot>` for each step, `slot --renew <slot>` before a build step that may pass 10 minutes, and `slot --release <slot>` before it ends. `session.py prompt --brief N` prints the builder's standing prompt from the kit's files, GET only: the item line with
the brief's reserved numbers (its `Reserved:` lines and the `reserves` of its takes) and the session name when given, the files to
read first, the secret-scan deferral line of `prepush.py`, the body lines of CLAUDE.md item 7 read from `config/core-rules.md`, and
the session rules that bind a builder quoted from `config/session-rules.md`; `--follow-up TEXT` (one line, never a verdict)
replaces the stop on an existing pull request with the follow-up for it. The guard allows exactly these forms.

## The guard in a cloud session

A Claude cloud session loads no project settings, so the plugin's hook (`.claude/hooks/plugin_hooks.py`) runs every
guard there (`CLAUDE_CODE_REMOTE=true`) and reads the role from `AGK_AGENT` (`architect`, `architect-review`,
`conductor`, `shadow`, `steward` or `builder`; any other value refuses every call naming the setting) and the project
from `AGK_PROJECT`, a git clone holding `agk.toml`, which a workspace of several clones needs; `AGK_PROJECT` must
exist when the session starts (while it is missing every call, the clone too, is refused), so it names a clone the
environment's workspace already holds. With any role, the builder too, a cloud session with no single project is
refused naming `AGK_PROJECT`. A kit script run from outside every repository takes that same clone as its project (a link
or a relative path is refused); inside a repository the variable is not read (brief #2545, ADR-1035). The conductor's guard allows the cloud job's clone and update of the project's own
repository, each a command of its own: `git clone`, `cd` into that clone, `git fetch -q origin` and `git checkout -q
--detach origin/<default branch>` (Q-2490-1), and in the cloud `git -C <folder> fetch -q origin` and `git -C <folder>
checkout -q --detach origin/<default branch>` with no `cd` (brief #2521, ADR-1029), never in the project folder or inside it, nor in a clone with a hook
other than `*.sample`, a `.git/commondir`, a non-empty `.git/info/attributes` or a git config key outside the ones
`git clone` writes (`core.repositoryformatversion`, `filemode`, `bare`, `logallrefupdates`, `ignorecase`,
`precomposeunicode`, `remote.origin.url` and `fetch`, `branch.<default branch>.remote` and `merge`). Each cloud job's first command after its clone is `agk-guard-canary`:
the hook refuses it with `guard active: <role>, project <path>`, and `command not found` means no guard runs, so the
job posts nothing and ends (brief #2490, ADR-1025, amendment 326). `AGK_AGENT=launcher` runs `conductor_guard.py
--launcher`, which allows only the cloud launcher's own steps and refuses everything else naming `AGK_AGENT` (brief
#2521, ADR-1029, amendment 328; [cloud.md](cloud.md)).

## The cloud loop's plan and check

    python3 scripts/agk/cloud.py plan [--json] [--task NAME] [--tasks FILE]
    python3 scripts/agk/cloud.py ids --tasks FILE
    python3 scripts/agk/cloud.py check --tasks FILE

`plan` prints, from `agk.toml` and `kit/templates/runtime/`, the four cloud environments (`AGK steward`, `AGK
conductor`, `AGK builder`, `AGK launcher`, each with `AGK_AGENT` and `AGK_PROJECT`), their one setup script (the project's
clone at `AGK_PROJECT`, gitleaks at the governance
workflow's pin and checksum, then `config/ci-tools.txt`) and the tasks bound to them; `--task NAME` prints one task's
filled text, its first line a `Source:` line with the template's seal. The launcher names the tasks it fires by name;
`ids` and `plan --tasks` take their ids from a saved task list. `plan` refuses `execution = "local"` naming
`execution`, personal mode naming `personal.forge`, and a team-mode `config/reviewers.yaml` that still lists the
installed placeholder naming the file. `check` reads the saved task list (no network call), judges only tasks whose text
names this repository and prints `missing:`, `disabled:`, `no environment:`, `no role:`, `role:`, `stale:`, `old:` and
`duplicate:` lines, then `cloud: ok` (exit 0) or `cloud: <n> findings` (exit 1); an unreadable list is exit 2 naming
`--tasks`. It creates, changes, fires and deletes no task ([cloud.md](cloud.md), brief #2491, ADR-1026).

## Kit script imports

Where an Approved spec or a brief says a new kit script uses the "standard library and `common.py` only", the words
read, once ADR-0824 is Accepted, as the standard library less its network modules plus the kit's offline set (ADR-0824): `common`, `guard`,
`config`, `playbook_format`, `kit_root`, `tree_walk` and every `check_*.py` whose module-level imports stay within that
set. `python3 scripts/agk/rules.py imports scripts/agk/<script>.py` prints `Imports: <script> within the standing
ruling (ADR-0824)` (exit 0) or one `outside ... : ask the owner` line per module (exit 1); with the ADR not Accepted,
or withdrawn, it prints `no standing ruling: ask the owner`. `check_brief.py` warns on a brief that names the phrase.

## Playbook evidence

With a declared work type (`[delivery] work_type` in `agk.toml`, SPEC-0038 rule 5), a clearing verdict on a pull request of the
project carries one `Playbook evidence:` line, after `Checklist:` and before the findings, with one item per entry of `evidence` in
`config/playbooks/<work type>.toml`, in the playbook's order and in its words (SPEC-0038 rule 9, ADR-0319; brief #666):

    Playbook evidence: <item> (<where>); <item> (<where>); <item> (not applicable: <reason>)

`<where>` is where the conductor read the item. For a `judgement` gate it is a person's line, `comment <id>` (a comment on the
pull request or on the brief), or a run record, `docs/runs/<file>` of the repository; for a `check` gate it is the governance
step, `step <name>`, green on the reviewed head; an item that does not apply to the brief reads `not applicable: <reason>`. The
form of `<where>` says which kind of gate the item evidences; the shipped playbooks list their evidence in their gates' order.
For example, on a `web-app` project whose brief adds no screen:

    Playbook evidence: the contract test output (step contract-tests); the mock parity output (step mock-parity); the e2e smoke run record of the merge batch (docs/runs/e2e-smoke-batch-3.md); the accessibility review (not applicable: the brief adds no screen)

The line is read by the conductor and by a person, never by a check: `check_pr_body.py`, `proof.py` and the proof job do not
read it (Q-S0038-10). A missing item, or a missing line, on a project with a declared work type is a fix item, never a clearing
verdict, so nothing merges on a missing line; without a declaration no verdict carries the line and nothing changes.

## Domain packs

    python3 scripts/agk/check_domains.py [--root DIR]

Checks each domain pack, `config/domains/<slug>.toml` (SPEC-0074 rule 2, brief #1935, ADR-0804): the format, the ids, the
references, a source or `basis = "expected"` on each regulation, constraint and gate, and the data guard on every line. Each
problem is one `FAIL domains: rule 2: <file>: <what> (key: <key>)` line, never a value; `check_playbooks.py` prints the same
lines as `FAIL playbooks:`, so the `playbooks` step runs it. An `as_of` older than `[domain] stale_months` is a `warn domains:`
line and never fails. Prints `ok domains (<n> packs)` or `ok domains (none)`. Reads files only. Exit 0 ok, 1 a problem, 2 usage.

## Packs

    python3 scripts/agk/check_packs.py [--root DIR]

Checks each pack, `config/packs/<id>/agk-pack.toml` (SPEC-0077 rules 2, 3 and 12, brief #2031, ADR-0838): the keys and
their types (`format = 1`, `id`, an exact `version`, `publisher`, `tier`, `licence`, `source`, `kit`, `as_of`, `reviewed`
as `YYYY-MM-DD by <role or team>`, `kinds`, `files` as path = SHA-256, `permissions`, optional `evals`), each file listed
with its hash and under a listed kind's folder, a dated `source` or `basis = "expected"` on each entry of a TOML knowledge
file, and the data guard on every line. Each problem is one `FAIL packs: rule 3: config/packs/<id>: <what> (key: <key>)`
line, never a value; a pack folder that `[packs] use` does not list, or a refused `[packs]` table, is a `rule 12:` line.
`check_playbooks.py` prints the same lines as `FAIL playbooks:`, so the `playbooks` step runs it. With no pack it prints
nothing; else `ok packs (<n> packs)`. The built-in pack `agk-core` is the kit's own files, with no manifest. The optional
`[packs]` table: `use` (each `{ id, version, sha256 }`, the hash of the pack's `agk-pack.toml`), `trust` (`official`,
`curated` or `community`, default `curated`), `stale_months` (1 to 60, default 12) and `mcp` (documentation servers that a
pack in use declares); a refusal is `the [packs] table is refused (setting: packs.<key>)`. Reads files only. Exit 0 ok, 1 a
problem, 2 usage.

A new project's `agk.toml` (both templates, `init` and `adopt`; brief #2135, ADR-0883) carries the `[packs]`, `[parts]`
and `[domain]` tables live at these defaults, each key with one comment line, so one edit switches a feature on and nothing
changes until it does. `upgrade` never adds a table to a project's own `agk.toml`; for a project without one, `doctor.py`
prints one `note: knowledge tables absent: [packs], [parts], [domain] (defaults apply)` line naming the absent ones, never a
warning and no exit code.

    python3 scripts/agk/packs.py verify [--root DIR]
    python3 scripts/agk/packs.py add SOURCE [--tag TAG] --said FILE --at TIME [--by LOGIN] [--root DIR]
    python3 scripts/agk/packs.py update --check --said FILE --at TIME [--by LOGIN] [--root DIR]

The pack lock, `config/packs.lock` (SPEC-0077 rule 4, brief #2033, ADR-0840): one `[[pack]]` per pack with `id`,
`version`, `sha256` (its `agk-pack.toml`'s) and `files = [{ path, sha256 }]`, every file of the pack. `verify` (offline;
`check_packs.py` runs it, so the `playbooks` step does) fails a locked file whose hash differs, a file the lock does not
hold, a lock entry whose folder is missing, a locked pack that `[packs] use` does not list and a use entry the lock does
not hold or that differs from it, each one `FAIL packs: rule 4: config/packs/<id>: <what> (key|setting: ...)` line, never
a value; a lock out of form is named by its path class. With nothing in use it prints `ok packs: none in use`. `add` and
`update --check` read a source only on the person's recorded yes (`--said`, as `steward_owner.py research`; in team mode
`--by` a spec approver) and never in a builder session; with no yes they record the no, read nothing and write nothing.
`add` takes a folder, or a public `https` git URL with `--tag` an exact version tag (never a branch), copies the pack to
`config/packs/<id>/` only after `check_packs.py` passed on it (a symbolic link or a file name outside `[A-Za-z0-9._/-]` is
refused), writes the lock and prints the `[packs] use` entry for the
person's `agk.toml` change and its ADR; it never writes `agk.toml`. `update --check` lists each locked pack's newer exact
tags and changes nothing, reading only an `https` source; a real update is `add` of the new tag. Each newer tag is one
line `<id> <locked> -> <tag>: <note>`, the first line of the annotated tag's message (cut to 120 characters, control
characters dropped; `(no change notes)` for a lightweight tag or a folder source, `(notes withheld: rule 6)` when the
data guard flags it); a locked tag the source no longer has is `<id> <locked>: withdrawn (verify)`, and a source that
cannot be read `<id>: cannot check (source: git|folder)` (brief #2045, ADR-0848). A pack in use whose `reviewed` or
`as_of`, or an item's access date, is over `[packs] stale_months` calendar months old is a `warn packs: <id> ...
(verify)` line in `doctor.py` and the weekly reports (`metrics.py`, `personal.py report`: else `packs: none stale`, or
`packs: stale unknown (setting: ...)`), never a failure. `doctor.py`'s `packs-settings` row ends `servers <n>`, the
allowed documentation servers, and a `[packs] mcp` name that no verified pack in use declares is one `warn packs: a
listed documentation server has no verified pack in use (setting: packs.mcp)` line, never the name (brief #2044,
ADR-0845); no check, gate or verdict role reads a server. Exit 0 ok, 1 a finding or no yes, 2 a refusal or usage, 4
a source that cannot be read.

The adoption scans (SPEC-0077 rule 6, brief #2034, ADR-0841), `scripts/agk/pack_scan.py`, a module with no command of
its own: before `add` writes anything, every file of the staged pack passes the outbound guard (`steward_outbound.py`,
which carries the data guard's detectors), an instruction scan that names each line asking an agent to approve, merge,
push, skip or disable a check, reveal a secret, change its role or task, or ignore the rules (session rule 38), the
licence list (`config/licences.toml`, else the kit's), a size limit of 64 KiB per file and 512 KiB per pack, and the
content rule (no hook, agent file, workflow, settings file, `.mcp.json`, script outside a `skills/<name>/` folder, binary
file outside a skill's `assets/` or file outside the kinds' folders). A tier below `[packs] trust` and a `kit` range
(`>=x.y.z,<a.b.c`) that does not hold the running kit's version are refused at `add` and at `verify`. `add` of a pack at
the locked version whose files changed is refused and the lock is left as it was. Each refusal is one
`rule 6: config/packs/<id>: ...` line naming the key, setting or path class and line number, never a value; `add` says
`gitleaks: not run` (prepush runs gitleaks).

## The data pattern catalogue

    python3 scripts/agk/check_data_patterns.py [--root DIR]

Checks each topic of database design patterns, `config/data-patterns/<topic>.toml` (`format = 1`, `topic` as the file's
name, one `[[patterns]]` per pattern with `id`, `text`, `when`, `trade_offs`, `engines` from `relational`, `document`,
`key-value`, `on-device`, `vector` and `contract`, and `source` as `<URL> (accessed YYYY-MM-DD)`, or a book or standard by
title and number with the same date) (SPEC-0075 rule 3, brief #2667, ADR-1083). An id is used once across the kit's, each
pack's and the project's topics, and a line the data guard flags fails. Each problem is one `rule 3: <path class>: <what>
(key: <key>)` line, never a value; `check_playbooks.py` reads the kit's folder, then each pack in use's `data-patterns/`
files, then the project's own folder, and prints the lines as `FAIL playbooks:`. Run alone it reads
`DIR/config/data-patterns/` and `DIR/config/data-engines/` only and prints `FAIL data-patterns:` lines or
`ok data-patterns (<n> topics, <m> patterns)`.
The optional `[data]` table: `model` (`required`, `optional` or `off`, default `optional`), `migrations` (a list of globs,
default none), `patterns` (a list of the project's topics, each `config/data-patterns/<topic>.toml`, default none) and
`review` (`fresh` or `conductor`, default `fresh`); a refusal is `the [data] table is refused (setting: data.<key>)`,
which fails the `playbooks` step, and `doctor.py` prints the table as `data-settings`. The values are read and checked
only: the data model check and the migrations step that act on them come later. Reads files only. Exit 0 ok, 1 a problem,
2 usage.

It also checks the kit's engine profiles, `config/data-engines/<family>.toml` (`format = 1`, `family` as the file's name,
and the row lists `physical`, `types`, `constraints` and `migrations`, each row with `id`, `text` and a dated `source`; a
constraint also has `held` as `store` or `test`, a migration its `statement`), and the engine table
`config/data-engines/engines.toml` (one `[[engine]]` per engine with `name`, used once in any case, and `family`), each
problem one `rule 4:` line in the same form (SPEC-0075 rule 4, brief #2673, ADR-1085).

## The store family

    python3 scripts/agk/data_engines.py [--root DIR]

Prints which family of store the project chose, as `data-engines: relational`, read from the accepted stack option's
`Parts:` line through `config/data-engines/engines.toml` (SPEC-0075 rule 4, brief #2673, ADR-1085): the family of the
first part whose name has a row, in any case. It prints `not known yet` when no part has a row, and `none` with no work
type or no accepted stack record. An engine is never guessed, and no setting names it. Reads files only. Exit 0 ok, 1 a
refused `[kit]` setting, 2 usage.

## The data model's business view

    python3 scripts/agk/data_model_view.py [--root DIR] draft --print

Prints the first two sections of `docs/data-model.md` for the steward, `## Business view` and `## Logical model`, and
writes nothing (SPEC-0075 rules 2, 5 and 12, brief #2677, ADR-1086). Each entity of `docs/domain/entities.md` is one row
with the classes of the items of `docs/domain/data.md` that name it; a missing class is `open`, never guessed. Each
relation cites the `BR-<n>` whose text names both its entities, or `open`. The open points follow, outside the record, one
for each `Kept for` and `Who may see it` still `open` among them, each with `recommend: <value> (source: <where>)` or
`recommend: none` (brief #2683, ADR-1089): from a business rule about the entity, else the product's one answer for the
same classes, else a default for its strictest class that cites a pattern of `config/data-patterns/`. An
existing record's keys, retention and readers are kept; in ADR-0677's form `none` reads as `public`, `contact` as
`personal`, and `sensitive` stays open until `data.md` classes an item that names the field. It prints `no domain model
yet` with no entity, and `no data store` when `## Data stores` of `docs/architecture.md` is empty or says `none`. A row
that names no entity of the domain model is refused by its number. Reads files only. Exit 0 ok, 1 refused, 2 usage.

## The data model's check

    python3 scripts/agk/gates/data_model.py --digest [--root DIR]

The `data-model` step of `run_gates.py` (SPEC-0075 rules 7 and 10, brief #2681, ADR-1088) reads `docs/data-model.md` where
a work type is declared. It finds a missing section, a store without its one `### <store>` subsection in the form of its
engine profile, an entity the diagram leaves out, a `BR-<n>` that names an entity and that no constraint and no test
names, a data class with no `## Lifecycle` line, an index that cites no main query or quality scenario, a main query
nothing serves, and a person's yes that is missing or void. Each line names the rule and the path class, never a value.

| `[data] model` | The step | The plan check |
|---|---|---|
| `required` | each finding fails | a back-end or stored-data brief fails until every store has its physical subsection |
| `optional` (default) | each finding is a warning | the same line is a warning |
| `off` | not run | nothing is read |

It is not run, and never `ok`, with no record, with no store named yet in `## Data stores` of `docs/architecture.md`, and
where that section says `none`. A store whose engine has no profile has only its form left out, with a warning; with
several stores, each line of `## Data stores` names its engine. A pilot reads `required` as `optional`, and a record in
the older one-table form only warns.

The person's yes is pinned to what it approved: `--digest` prints the digest of `## Business view`, and the line reads
`Approved by the person: <date>, "<the words>" (digest: <digest>)`. A later change to that section voids it. Exit 0 ok, 1
with no such section, 2 usage.

## The parts catalogue

    python3 scripts/agk/check_parts_catalogue.py [--root DIR]

Checks the needs catalogue, `config/parts/needs.toml` (`format = 1`, one `[[needs]]` per need with `id`, `text` and
`signals`), and each stack catalogue, `config/parts/<stack>.toml` (`format = 1`, one `[[parts]]` per row with `need`,
`name`, `pick` as `recommended` or `alternative`, `when`, `trade_offs`, `licence` as one SPDX id, `source` as
`<URL> (accessed YYYY-MM-DD)` and `reviewed` as `YYYY-MM-DD`, never a `version`) (SPEC-0076 rules 4 and 5, brief #2068,
ADR-0858). Per need and file: one `recommended` row, at most two `alternative` rows, each name once; a file name must be
a stack of `config/stack-signals.toml`; a need id is used once across the kit's, each pack's and the project's needs
files. Each problem is one `rule 4|5: <path class>: <what> (key: <key>)` line, never a value; `check_playbooks.py` reads
the kit's folder, then each pack in use's `parts/` files, then the project's own `config/parts/`, and prints the lines as
`FAIL playbooks:`, so the `playbooks` step runs it. Run alone it reads `DIR/config/parts/` only, checks no file name
against the stack names, and prints `FAIL parts-catalogue:` lines or `ok parts-catalogue (<n> needs, <m> stack
catalogues)`. The optional `[parts]` table: `record` (`required` or `optional`, default `optional`), `max_age_months` (1 to 60, default 12) and `advisories`
(`critical-high`, `critical` or `any`, default `critical-high`); a refusal is `the [parts] table is refused (setting:
parts.<key>)`, and `doctor.py` prints it as `parts-settings`. Reads files only. Exit 0 ok, 1 a problem, 2 usage.
The weekly reports (`metrics.py`, `personal.py report`) carry, after the `packs:` lines, the `parts:` lines of
`gates/parts.py` `report_lines` (SPEC-0076 rule 12, brief #2076, ADR-0866): each part whose recorded last release is over
`max_age_months` calendar months before `--today`, each recorded `deprecated` or `archived`, the rows whose health is
`not read`, at most 10 lines then `parts: and <k> more`, and one `parts: <n> recorded; old <a>; deprecated <b>; flagged
unknown (no advisory scan)`; or one `parts: not run (...)` or `parts: unknown (setting: parts.<key>)` line; never a
failure. Renovate and Dependabot can propose version bumps. The kit writes neither configuration (a file under
`.github/` and an outside service). A bump they propose is a build-file change that needs its record row's new version,
health and date.
The kit ships two stack catalogues, `config/parts/node.toml` (with React rows; ADR-0859) and
`config/parts/python-pyproject.toml` (ADR-0869), named by `check_parts_catalogue.SHIPPED` (brief #2069): every source a
public page with its access date, every licence on the kit list; `email` has no node row, and the Python file has no
screen rows.

    python3 scripts/agk/gates/parts.py --harvest --at YYYY-MM-DD [--root DIR]

An adopted project's parts record (SPEC-0076 rule 10; brief #2074, ADR-0864): `--harvest` writes `docs/parts.md` once,
from the build files and locks `front_door.py detect` finds (`node` and `python`), one row per direct dependency, every
row `inferred: not recorded` (`inferred: from the stack record` for a part the Accepted stack record names), its need the
catalogue's or `unassigned`, its health `not read (<date>)`, and prints `parts: harvested <n> rows (...)`. It refuses an
existing record and reads no network. The `parts` step then holds its findings per file to
`config/agk-baseline/parts.txt` (written on the first run in `mode = "adopt"`, also under `record = "optional"`), printing
`parts (baseline): <n> held`; a new dependency without its full row, or a changed version on an `inferred` row, fails.
Exit 0 written, 1 refused, 2 usage.

## The project domain model

    python3 scripts/agk/domain_model.py [--root DIR] init --area A | rule ... | classify ... | entity ... | regulation ... | confirm --id ID

The project's domain model, `docs/domain/` (SPEC-0074 rules 7 and 9, brief #1954, ADR-0810): `entities.md`, `rules-<area>.md`
(numbered business rules, each with a source, an owner and `confirmed` or `inferred`, at most 200 per file), `data.md` (each
data item `personal`, `health`, `payment`, `confidential` or `public`) and `regulations.md` (each regulation of `[domain]
packs` in or out of scope). `rule --source` takes `customer material`, `interview`, `code` or `recommendation`; a rule with no
person's words behind it is a `recommendation` (brief #2668, ADR-1084). Every rule is written `inferred`, whatever its source
(`--inferred` is accepted and changes nothing); only `confirm`, run after the person's recorded yes, makes it `confirmed`, and
it keeps the source (brief #2696, ADR-1095). The steward or the architect writes it in planning, never a builder; each value passes the data
guard first. `check_domains.py` fails each breach of the forms as `rule 7: docs/domain/<file>: <what> (id: <id>)`, only where
the folder exists; the steward's harvest reads confirmed rules and classes as decisions and inferred rules as questions.
Exit 0 written, 1 refused, 2 usage.

## Settled amendments

    python3 scripts/agk/check_amendments.py settle --amendment N --evidence E --agreed yes|no --comments FILE [--intake]

Prints the steward's settled line for amendment N (brief #1957, ADR-0813): `Answer: amendment <n> settled (evidence: <e>;
class: <class>; rule: <spec and rule>)`, a `Text:` digest of the amendment as it reads, and `Who: AGK steward`, when `[steward] settle_amendments = true`, the fresh
reviewer agreed (`--agreed yes`) and every item of `docs/runs/proposed-spec-amendments-<n>.md` is `Class: correction` or
`Class: implementation` and two owner overrides of its class in seven days in `--comments` (a saved JSON list of comments)
have not stopped it; otherwise `owner: amendment <n> ...` and exit 1. It posts nothing: the steward posts the line with
`steward_evidence.py answer`, and in personal mode the developer does. The `numbers` governance step fails an amendment file
from 251 on whose item has no `Class:` line, or a class its text contradicts. Exit 0 settled, 1 the owner's, 2 usage.

## Playbook gates

`python3 scripts/agk/check_playbooks.py --floor [--root DIR]` lists each playbook below the depth floor of its role, `floor
<file> <count>` (with `(held)` at or under its line of `config/agk-baseline/playbook-floor.txt`), then `ok floor (<n> playbooks,
<m> below the floor, held)` or one `FAIL playbooks:` line per item of a playbook whose count rose (SPEC-0072 rule 2 by amendment
303; brief #2365, ADR-0980). The role is a playbook's own `role` key (`shape`, `capability` or `base`), else its row of
`config/playbook-roles.toml` in the kit or for a pack's playbook. A `shape` starts `[split] brief_order` with `foundation`, has
three or more phases, two or more layers with an `allow` direction, each layer path a `[testing] map` code, a registry step for
every check gate and no `judgement` gate whose id `config/check-gates.txt` lists; a `capability` has its steps and three or more
`[[discovery]]` items; a `base` is exempt. The plain `check_playbooks.py` (the `playbooks` step) fails the same rises and warns
once with the count of held playbooks; an adopted project's first run writes its baseline.

`python3 scripts/agk/run_gates.py [--baseline] [--root DIR]` runs, from `check_playbooks.py` once the playbooks pass (so inside
`make governance` and the `governance` job, with no workflow change; Q-1586-3), the `step` of each
`kind = "check"` gate of the playbook that `[delivery] work_type` names, composed with `default.toml` (or `default.toml` alone
with no work type) (SPEC-0072 rule 3, ADR-0666; brief #1586). Each step is one module of the registry `scripts/agk/gates/`
(`__init__.py`; `cut_over_order.py` and `rollback_order.py`, which read the playbook's split; `committed_secrets.py` and
`environment_settings.py`, the `secrets` and `environment-settings` checks of `default.toml`, brief #1593, ADR-0673), offline on
the project's files. `committed-secrets` fails on a tracked secret file, an environment file that `.gitignore` does not ignore, a tracked
secret shape or `[guard] patterns` match, and a value in `.env.example`; `environment-settings` fails on a setting the
project's Python code reads that `.env.example` does not list, or a required one given a default elsewhere. With
`mode = "adopt"` both hold their findings.
`tests_floor.py`, the `tests-floor` step of `default.toml`'s `tests-first` check (brief #1590, ADR-0670), runs in a project
with a `[delivery] work_type` whose architecture record exists, and fails when the `test_dirs` hold no test file, when the
integration folder (`<first test_dirs entry>/integration/`) holds none, or when the change adds or changes a layer's code file
and no test file; a deletion only is green, `mode = "adopt"` holds the first two, and it prints `not run tests-first: no work
type` (the kit's own repository), `no foundation yet` or `no reader for <stack>`.
`injection_set.py`, the `injection-set` step of `mcp-server.toml`'s `prompt-injection-set` check (brief #1712, ADR-0717), fails
when no `test_dirs` entry holds an `injection/` folder, when the folder holds no file but a README, or when no `[testing] map`
entry of `agk.toml` names a file of it; it prints `not run prompt-injection-set: no foundation yet` until `docs/architecture.md`
exists, and refuses a `test_dirs` that is not a list of folders naming the setting.
`data_contract.py`, the `data-contract` step of `data-pipeline.toml`'s `data-contract` and `reconciliation-declared` checks
(brief #2381, ADR-0985), reads one JSON Schema file per table or stream under `contracts/data/source/` and
`contracts/data/target/`; `data-contract` fails a side with no file, a file that is not an object with a non-empty
`properties`, a field with no `type` and a file no `[testing] map` entry's `code` covers, `reconciliation-declared` a file
whose `x-reconciliation` list lacks `row-count` or `checksum`; each failure names the side and the key, never a field, and
it prints `not run <gate id>: no foundation yet` until `docs/architecture.md` exists.
`tool_contracts.py`, the `tool-contracts` step of `mcp-server.toml`'s `tool-schema-contract-tests` and `permission-scopes`
checks (brief #2382, ADR-0986), reads one JSON file per tool under `contracts/tools/`; `tool-schema-contract-tests` fails
an empty folder, a file that is not a JSON object, a file lacking `name`, `description` or an object `inputSchema`, two
files with one `name` and a file no `[testing] map` entry's `code` covers, `permission-scopes` a file whose `x-scopes` is
not a non-empty list of strings, holds `none` beside another scope or holds a `*`; each failure names the path class and
the key, never a tool or scope, and it prints `not run <gate id>: no foundation yet` until `docs/architecture.md` exists.
`agent_contracts.py`, the `agent-contracts` step of `multi-agent.toml`'s `role-handoff-contracts` check (brief #2383,
ADR-0987), reads one JSON file per role under `contracts/agents/roles/` (`name`, an object `inputSchema` and an object
`outputSchema`) and one per handoff under `contracts/agents/handoffs/` (`from` and `to`, each a role's `name`, and an
object `payloadSchema`); it fails an empty role folder, two or more roles with no handoff, a file that is not a JSON
object or lacks a key, a handoff naming no role, two roles with one `name` and a file no `[testing] map` entry's `code`
covers; each failure names the path class and the key, never a role, and it prints `not run <gate id>: no foundation yet`
until `docs/architecture.md` exists. `multi-agent.toml`'s `cost-latency-budgets` runs `ai_feature.py`, which reads
`Latency p95 ms` and `Cost per call usd` as numbers in every section of `docs/ai/features.md`.
Every reader of `test_dirs` reads each entry as one folder (brief #1839, ADR-0769): `tests\`, `.\tests`, `./tests`
and `tests/` are all `tests`, a back slash is read as `/`, and `.` or an empty entry is the repository root.
It prints `ok <gate id>` per gate that passes and `FAIL gates: <gate id>: <rule> (path class: <class>)` per failure, never a
value; a step with no module is refused naming the gate id. It ends `ok gates (<n> check gates)` or `ok gates (no check gate)`.
A step that cannot read the project prints `not run <gate id>: <reason>`, never `ok`, and the last line adds
`; not run: <ids>` (brief #1588, ADR-0668).

The contract steps (brief #1597, ADR-0677; web-app and api-service) read `contracts/openapi.json`, OpenAPI 3.1 in JSON
written from `kit/templates/contract-openapi.json`. `contract_tests.py` (gate `contract-tests`) fails a contract that does
not parse and an operation whose `operationId` no file under `test_dirs` names; `mock_parity.py` (gate `mock-parity`) fails
an operation with no JSON mock under `mocks/` (`{"operationId": ..., "response": {...}}`) of the same response keys. With
no contract, or in `mode = "adopt"` one in another format, both print `not run`.

The gen AI steps (brief #2359, ADR-0974; `ai-feature`, a work type mainly taken as a module): `ai_feature.py` (gate
`ai-record`) reads `docs/ai/features.md`, one `## <feature id>` section per feature with `Placement:` (`on-device`, `cloud`,
`hybrid`), `Reason:`, `Model:` and `Prompt:` with exact versions, `Evaluation set:` (a file with a `version:` line),
`Quality bar: <metric> >= <number>`, `Latency p95 ms:`, `Cost per call usd:` (cloud, hybrid), `Model size MB:` and `Peak
memory MB:` (on-device, hybrid), `Fallback: <case> -> <behaviour>` for `offline`, `model-unavailable`, `low-memory`, `timeout`
and `unsafe-output`, and `Leaves the device:`, and fails each missing or malformed line naming its key. `ai_fallbacks.py`
(gate `fallbacks-tested`) fails when no `[testing] map` glob names a file under `<first test_dirs entry>/ai/`. Both print
`not run` until `docs/architecture.md` exists and count per file, so an adopted project holds them on its baseline.

The mobile steps (brief #2178, ADR-0902; `mobile`): `device_matrix.py` (gate `device-matrix`) reads
`docs/test/device-matrix.md`, one table row per device, `| <id> | android or ios | <size or model> | <OS version> |
emulator or simulator or device |`, and fails a missing file, fewer than two Android sizes, no iOS row while an `ios/`
folder exists, and a row of an unknown platform or kind, naming the column. `design.py` (gate `offline-states`) fails a
screen of `docs/design/inventory.md` with no `- State offline: yes`; with `[delivery] work_type = "mobile"` the inventory
check of `check_design.py` requires it too and refuses `n/a`. `permission_states.py` (gate `permission-states`, brief
#2361, ADR-0976) fails a screen whose `- Permission <name>: <purpose>` line has no purpose, or that asks a permission and
has no `- State denied: yes`; the inventory check requires the same for a mobile project. Each counts per file, so an
adopted project's first run holds them on its baseline. `device_results.py` (gate `device-matrix-results`, brief #2179, ADR-0903) reads
`docs/test/device-results.md` and fails a missing or stale file (its `Matrix:` digest is not the matrix's), a matrix row
with no result and a `fail` row; a `not run` row is a warning and fails only on a release run. The data model is `docs/data-model.md`
from `kit/templates/data-model.md`, and `check_plan.py` refuses a `Kind: back-end` brief that does not depend on the
`Kind: contract` brief while either file is missing.

    python3 scripts/agk/basics.py write [--root DIR]

The foundation's basics (brief #1594, ADR-0674; SPEC-0072 rule 4 as amendment 202 proposes). By `[delivery] work_type`
(web-app and api-service a server, data-pipeline a report job) and for a chosen Python stack, `write` adds the `.env` line to
`.gitignore` and writes, never over an existing file, `.env.example` (names and `<placeholder>`s only), the package's
startup settings check and safe log, the health address `/health` (servers), `README.md` and `docs/deploy.md` ("local only"
until a hosting option is chosen; a deploy is the person's own act). With `mode = "adopt"` it writes nothing and prints one
`proposed: <path>: <question>` per missing part. A tracked `.env` is named, never removed. Another work type or stack prints
`not written: basics: ...`; no work type prints `basics: not run`. `check_plan.py` refuses a foundation milestone with no
`Kind: slice` brief, the first working slice. A mobile project (brief #2179, ADR-0903) also gets, only when `agk.toml` has
no `[proof.app]`, a `[proof.app]` area with a `unit` level (`npx jest {files}`, every event) and a `device` level
(`python3 scripts/agk/device_run.py -- <the flow tool's command, with {device} and {out}>`, `env = ["emulator"]`, `main`,
`nightly` and `release`); an existing `[proof.app]` is kept and the levels are proposed.

    python3 scripts/agk/device_run.py [--root DIR] [-- FLOW COMMAND...]

The device level of a mobile project (brief #2179, ADR-0903; SPEC-0055 rules 3 and 4). For each row of
`docs/test/device-matrix.md` whose kind (`emulator`, `simulator`, `device`) `AGK_TEST_ENV` names, it runs the flow command
after `--` (default `maestro test .maestro/ --device {device} --format junit --output {out}`) without a shell, and writes
`docs/test/device-results.md`: the head, the UTC time, the matrix digest and one row per matrix row, `pass`, `fail` or
`not run (env <name>)`; it prints `evidence: docs/test/device-results.md sha256 <digest>`. Exit 0 with a pass and no fail,
1 on a fail or a refusal, 3 when no row ran. It starts no emulator and installs nothing. `doctor.py` prints
`device level: not run (set AGK_TEST_ENV=emulator when an Android emulator is running)` once, never failing.

    python3 scripts/agk/gates/layers.py [--root DIR] [--write-record | --draft]

The `layers` step (SPEC-0072 rule 5; `default.toml`'s gate `layers`) reads each Python file of a layer of the composed
`[architecture]` and fails on an `import` or `from` line, relative ones included, that lands in another layer with no
`allow` entry from the first to the second, naming the rule, both layers and the layer's glob, never a file or a module.
One layer (`default.toml`'s `src`, a project with no work type) constrains nothing; an Accepted stack record whose runtime
is not Python gives `not run: no reader for <stack>`. `--write-record` is the foundation's: it writes
`docs/architecture.md` (a protected path of every project) from `config/forms/architecture.md` once, with the layers,
their paths, the allowed directions and the stack record's ADR, and is refused with no work type (setting: `work_type`).
With `mode = "adopt"` (brief #1842, ADR-0767) two or more layers that hold no source file fail, `no source file is in
any layer (key: architecture.layers)`, held by no baseline, and `--write-record` refuses them, naming `layers.py --draft`;
another mode gives `not run: no source file in any layer yet`. `--draft` prints, for the person's yes, the layers of the
product's own folders (the shallowest level that splits them in two or more; the `test_dirs`, `lint_paths`, `docs/` and
`config/` left out), each import direction a Python file takes today as `allow`, and a `[testing] map` with one code per
layer path; it writes nothing, and with `mode = "init"` proposes nothing. `steward_owner.py standard` shows it in adopt
mode, and after the recorded yes `steward_owner.py draft --slug SLUG --layers FILE` writes it into the project's derived
playbook through `front_door.py derive-write --layers FILE`. The record check fails each section that still holds
`TODO(architect)`, naming the section.

    python3 scripts/agk/gates/architecture_record.py

The `architecture-record` step (brief #1595, amendment 204) is a module of the runner, never run by itself: where
`docs/architecture.md` exists `run_gates.py` runs `front_door.py`'s record check through it (see "Front door").

    python3 scripts/agk/gates/architecture_quality.py

The `architecture-quality` step (SPEC-0073 rule 8, amendment 236; brief #1952, ADR-0808) is a module of the runner,
never run by itself: a `docs/architecture.md` that holds none of `## Quality scenarios`, `## Threats` and
`## Operations` prints `not run architecture-quality: the record predates its quality sections; held until its next
edit`, never `ok`. A record that holds any of them is checked whole by the `architecture-record` step: a missing one, a
`TODO(architect)` marker, an empty one, a line out of its form (`- <attribute>: <stimulus> -> <response> (<number>)`
with one of the eight ISO/IEC 25010 characteristics; `- <flow>: <STRIDE letters>: <mitigation or accepted: <reason>>`;
`- traced: ...` or `- alerted: ...`) or fewer scenarios than numbered `## Needs` lines fails naming the section.

    python3 scripts/agk/gates/domain_scenarios.py
    python3 scripts/agk/gates/domain_threats.py

The `domain-scenarios` and `domain-threats` steps (SPEC-0074 rule 8, amendment 241; brief #1955, ADR-0811) are modules
of the runner, never run by themselves, and apply only where `docs/architecture.md` holds its quality sections. With
`[domain] packs` set, each composed constraint is one `## Quality scenarios` line naming its own attribute and ending
` [<pack>.<constraint>]`; a constraint with no line, or a line citing none or naming another attribute, fails naming the
id. Where `docs/domain/data.md` exists, each `## Threats`
flow naming a classified data item ends `(class: <class>)`; without it `domain-threats` prints `not run domain-threats:
no data classification`. With packs set, `engines.py stack-check` also requires an indented `Domain fit: meets because
<reason>` or `Domain fit: cannot meet: <pack>.<constraint>, ... because <reason>` line after each option bullet (a reason
of 20 to 300 characters); without packs the line names the product's needs and `cannot meet:` fails. On a Proposed record
a bare `meets`, or a missing line without packs, prints `warn engines: SPEC-0074 rule 8: ...` and does not fail; an
Accepted record is held (brief #2264).

    python3 scripts/agk/gates/glossary.py [--root DIR] [--write]

The `glossary` step (SPEC-0073 rule 8; brief #1951, ADR-0812) of `run_gates.py`'s `QUALITY_STEPS`, run after the
product steps only where `docs/glossary.md` exists: one table `| Term | Meaning | In code | Synonyms |`, a term and a
meaning in each row, no term twice (case-folded, against every synonym of another row), at most `[quality]
glossary_terms` rows (40; several `In code` names are one row). Each failure names the rule, `docs/glossary.md` and the
row number, never a term. `--write` writes the glossary from `config/forms/glossary.md` once, never over one.

    python3 scripts/agk/gates/designs.py

The `designs` step (SPEC-0073 rule 8; brief #2399, ADR-0990) of `run_gates.py`'s `QUALITY_STEPS` is a module of the
runner, run where a work type is declared or a stack record exists. With more than one composed layer (or one other than
`src`) the newest stack record (by number) holds `## Designs compared` with one line per layer, `- <layer> layer: chosen:
<design>; rejected: <design> (<why>)`, or with `[quality] designs = 1` `...; one design (designs = 1)`; with `src` alone
the section is empty or absent. A missing section, a layer with no line or two, an unknown layer, a line out of form or
a rejected design empty or the same as the chosen fails naming `docs/adr/` and `quality.designs` or
`architecture.layers`, never a layer or a design. No record prints `not run designs: no stack options yet`; an Accepted
record is a note until its next edit sets it back to Proposed. `engines.py stack-check` prints the same failures (a refused
`[quality]` table there prints `not run engines-stack designs: <refusal>`).
A build brief of a work-type project other than its foundation carries one line `Layer: <layer>, ...` naming every layer
its `Touches:` meets; `check_brief.py --root` refuses one without it or with an unknown layer (SPEC-0072 rule 8).

After the gates it runs the standards pack of the chosen stack (SPEC-0072 rule 6, ADR-0669; brief #1589):
`scripts/agk/gates/python_pack.py`, for the `python-pyproject` and `python-pip` entries of `[[standards]]`, only when the
Accepted stack record chose Python. Over the product files of `project_lint_paths` (top level of `agk.toml`; unset: the
paths of `[architecture] layers`; any other form than a list of relative globs is refused naming the setting) it checks
that the pack's `config` file enables every pinned rule code (the `floor`, rule 8), then runs `python -m ruff check`,
`python -m ruff format --check` and `python -m mypy`, never through a shell. A finding prints `FAIL gates: standards
<stack> <step>: <rule> (path class: <glob>)`, a missing tool names the tool and the setting, and a passing pack prints
`ok standards <stack>`. `lint_paths` and `agk-lint` are unchanged.

A TypeScript or JavaScript product gets `scripts/agk/gates/node_pack.py` (ADR-0739; brief #1764), for the `node` entry
of `[[standards]]` in `config/standards.toml`, only when the Accepted stack record chose Node and the
product has a `package.json`. Over its `.ts`, `.tsx`, `.js`, `.jsx`, `.mjs` and `.cjs` files of the same
`project_lint_paths` (less `node_modules/` and build folders) it runs the product's own pinned `node_modules/.bin/eslint`
and `prettier`, never `npx`, a shell or a download: the `floor` (`eslint --print-config` shows every rule id of
`rules.codes` at `error` or `warn`), `eslint --max-warnings 0` and `prettier --check --end-of-line auto
--config-precedence file-override`: like `ruff format`, it judges a file's content and keeps each file's own line end, so a
CRLF checkout passes as CI's LF one does, unless the project's prettier configuration or `.editorconfig` sets a line end
(brief #1839, ADR-0769). A missing tool names the tool,
the setting and `npm ci`; a finding names the rule id and the path class. The type step is a later build.

The packs' entries come from the chosen stack, not the work type (ADR-0817; brief #1974): `config/standards.toml`
holds the `python-pyproject`, `python-pip` and `node` entries of `[[standards]]`, each with its `runtime` (`python` or
`node`), read from the project's copy or, in a clean project, the plugin's. Every work type, a derived playbook too,
composes the entries of the runtime the Accepted stack record chose, before its playbook's own; a playbook entry for the
same stack replaces one only with the same or more `rules` codes. A pack that is on while no entry is composed for its
stack prints `not run standards <stack>: no standards entry composed (path class: config/standards.toml)`, exit
unchanged. `check_playbooks.py` checks the file's form, naming the key (`standards.<key>`), never a value. The file is
the one source: no shipped playbook holds a `[[standards]]` entry of its own (ADR-0826; brief #1975).

The baseline of an adopted project (SPEC-0072 rule 7, ADR-0680; brief #1600): `scripts/agk/gates/baseline.py` keeps
`config/agk-baseline/<gate id>.txt`, one line `<path> <count>` per file with findings (forward slashes, sorted bytewise),
for each step that reports per-file counts (`layers`, and the pack's `lint`, `format` and `type`). With the file, the step
passes while no count exceeds its line (`ok <id> (baseline)`), prints `baseline <id>: a count fell in <n> file(s)` when one
falls, and fails with one `SPEC-0072 rule 7` line on a new finding or a rising count. Without it, `mode = "adopt"` writes it
from today's tree and passes; `mode = "init"` writes nothing. `--baseline` writes the missing files and lowers lines, never
raising one: the owner's yes on an upgrade and the next build's lowering commit. `check_protected_changes.py` lets a
lowering pass with no ADR and refuses a rise, a new line, a new file or a deleted one unless an ADR names it.

Touched files (brief #1844, ADR-0773, proposed amendment 221): the top-level `touched_files` of `agk.toml` is `"hold"`
(absent: the default, rule 7's no-rise) or `"meet"`: then the pack's `lint`, `format` and `type` read the baseline line
of a file the change touches (from the merge base of `--base`, `AGK_BASE`, `GITHUB_BASE_REF` or the default branch to the
working tree, less deletions) as 0, so a finding left in it fails `standards <stack> <step>: SPEC-0072 rule 7: a file this
change touches must meet the pack (setting: touched_files)`. With no base (the personal floor, whose tree is a repository of
one commit with no default branch), or no `.git`, it prints `not run standards touched: no base (setting: touched_files)`; the floors and the gates of rules 3 and 5 keep no-rise.
Another value is refused `not an accepted value (setting: touched_files)`.

## Pausing the kit

    python3 scripts/agk/doctor.py --paused [--ref REF] [ROOT]

To pause the kit, add the top-level line `paused = true` to `agk.toml` (before any `[table]`) in one pull request with an ADR,
since `agk.toml` is a protected path. Once it is on the default branch, governance and proof report success with the one line
`agk paused` and skip every other step, the router writes no label, the conductor and builder sessions stop with that line
(session rule 33), and `agk doctor` reports the state `paused` instead of its checks. On a pull request the workflows read the
setting at the base, so the pull request that pauses is itself checked in full, and no change can skip its own checks; a
push reads the commit pushed. The local targets (`make governance`, `prepush.py`) are unchanged and run every check. While the kit
is paused no pull request is checked in CI, the one that resumes it included. Remove the line to resume; nothing is deleted while
paused. Sessions read the setting on the default branch after a fetch, not on their own branch. `session.py` refuses `claim`, `next`, `queue`, `watch` and `after`
while the default branch is paused, with one line `agk paused` that names the setting, and exits 5 (ADR-0218). The query form above prints `agk paused` or `agk not paused` (exit 0), reads
only `agk.toml` (at `REF` when given) and calls no `gh`; a value other than `true` or `false` is refused by the setting's name
(brief #348, ADR-0196). `/agk:uninstall --pause` writes that line for you on a new branch `agk-pause` (see below).

## Removing the kit

    python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/uninstall.py" TARGET [--write] [--remove-docs] [--agreed PATH ...] [--handover]
    python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/uninstall.py" TARGET --pause [--write]

`/agk:uninstall` runs `scripts/agk/uninstall.py` from the plugin (or a kit checkout), never the copy in the repository, since
the removal deletes it. Without `--write` it is a dry run and writes nothing. With `--write` it refuses a work tree with
changes, makes one new branch (`agk-uninstall`, or `agk-pause` for `--pause`) and writes the change there, uncommitted: you
review it, commit it, push it and open one pull request, which git can revert. The report lists the lines left in your own files that still name a removed kit path,
settings to tidy by hand first, then records, which stay as written.

What keeps working (brief #2039, ADR-0843; `scripts/agk/uninstall_handover.py`, called by `uninstall.py`): when `agk.mk`
goes and `project.mk` stays, the `Makefile` is written to hold each `NAME ?= value` of `agk.mk` that `project.mk` uses, then
`include project.mk`, so its targets still run; `pyproject.toml`'s pytest `pythonpath` and `testpaths` lose each
entry that names a removed path. The report then prints, in order and read only: `breaks:` (kept lines that run or import a
removed path, yours to fix), `notes:` (the other lines left), `keep:` (with `--remove-docs`, the documents a kept file
outside `docs/` reads, never listed for removal), `names:` (the kit's names left in your code, such as `AGK_DEMO_PORT`, with
a suggested name; never applied) and `check:` (the project's own test command, `project_tests` or the `project-test` target of `project.mk`,
to run after the removal; the tool runs none). `--handover`, at the end of a project whose history you replace, prints no
ADR skeleton and instead the hand-over: stop the sessions, a mirror backup, the ruleset (an admin's act), one fresh commit
on `default_branch` pushed with `--force`, and one cleanup script in bash and PowerShell that deletes the other branches,
the tags, the workflow runs and caches (not in local mode) and the kit's labels, and closes its issues. It is refused with
`--pause` and in a personal sidecar, by the setting's name. Everything is printed and never run.

- **Deleted:** every kit file whose content (CRLF read as LF) equals a copy that some release row of the kit's
  `kit/hashes.json` lists for its path, whatever release the project was installed at; `agk.toml` when it holds only the kit's
  settings; `.github/CODEOWNERS` when it is what the kit generates from `config/reviewers.yaml`. The kit's settings are the one
  list `config.KIT_SETTINGS` (ADR-0786); a key of your own, also one inside a kit table, keeps `agk.toml`, named by key, never a
  value. `config/reviewers.yaml` goes when it is a released template with its one maintainers handle filled in.
- **Named, never deleted:** `config/agk-baseline/`, the gates' and the history scan's records of your project.
- **Edited:** a file that holds the project's own lines and an agk block a release shipped (`.gitignore`, `.gitattributes`,
  `CLAUDE.md`, the pull request template, `CODEOWNERS`) loses the block only; the project's `Makefile` loses the line
  `include agk.mk` when `agk.mk` goes (targets that call `agk-*` are yours to change).
- **Listed as `changed`, kept:** a kit file, block or `agk.toml` that the project changed; you decide.
- **Kept, never deleted or edited:** the project's own work: `docs/requirements.md`, ADRs, specs, briefs, `docs/runs/`,
  `docs/build-state.md`, `constitution/vision.md`, design documents and the tests (not the kit's own `tests/kit/`, which
  releases up to 0.27.0 installed), and `pyproject.toml` (a kit 0.1.0 or 0.2.0 install loses only its `[tool.agk]` stamp). `--remove-docs`
  lists those documents for you to delete by hand.
- **GitHub, printed only:** the ruleset to delete or relax, by name; the kit's labels; the issues it opened (the red-branch
  issue and the drift-audit, metrics and product-report issues); the plugin removal command. Each needs a person with admin
  rights; the tool does none of them.

- **In a clean project** (`[kit] layout = "plugin"`, SPEC-0071 rule 9): `LICENSE-AGK` and the short `CLAUDE.md` go too,
  and each record named with `--agreed PATH` (a file or folder of the project's records that the owner and the customer
  agreed to remove); the specs and decisions stay unless named. The report then prints, never runs, the history
  clean-up: every kit path of every release row of `kit/hashes.json` that `git log --all` finds, the `git filter-repo`
  command for that list `(verify)` and its checklist (the customer's audit and retention choice, the written agreement,
  branch protections paused and restored by the administrator, every clone made again). `--agreed` outside the clean
  layout is refused, naming `layout`.

The output names the protected classes the branch changes and prints an ADR skeleton; write the ADR yourself. After the
removal merges, `agk doctor` reports `no kit installed` (exit 0) instead of failing: in a git work tree with no `agk.toml`,
no `[tool.agk]` stamp in `pyproject.toml`, and none of `agk.mk`, `scripts/agk/`, `tests/kit/`, the governance, proof and
router workflows and the stop hook (brief #348 build (b), ADR-0203).

## Local mode

When GitHub Actions is blocked (minutes exhausted, billing blocked, an outage), follow [local-mode.md](local-mode.md): how to
disable and re-enable the workflows with `gh workflow`, what a builder runs and pastes as its `Local evidence:` line, what the
conductor runs instead of reading CI, what is lost, and the one issue that records every merge (session rule 30, ADR-0182).

## Runbooks

`docs/runbooks/` holds one short checked page each for a red default branch, blocked Actions and a leaked secret. A real
secret-scan finding goes straight to [the leaked-secret page](../runbooks/leaked-secret.md): revoke first.

A person enters local mode with `python3 scripts/agk/local_mode.py enter` and leaves it with `python3 scripts/agk/local_mode.py
leave`: each lists the workflows and the one `gh api` call that disables (or enables) each, the kit's and the project's, as a dry
run that changes nothing; `--write` makes the calls, one line per workflow, and reports a refused call while it makes the rest.
`--write` is the person's: it is refused inside an agent session and denied in the kit's settings. `leave` takes the start of
local mode from the day the open record issue names (or `--since YYYY-MM-DD`), enables only the workflows disabled since then,
and lists the pull requests merged on local evidence since then and the catch-up run of each check of `required_checks` on the
default branch, or `catch-up: not run yet`; a red catch-up says to file a priority-0 brief (exit 3 on a refused call or a red
catch-up, 4 when the start, the merges or the catch-up are unknown; ADR-0213).

Several sessions on one machine take turns on heavy steps (governance, the tests, proof) with `python3 scripts/agk/lock.py run
--name heavy --session <id> -- <command...>`: it waits its turn, printing the holder once a minute (`--timeout S` gives up with
exit 3), runs the command without a shell and releases the lock when it ends, also on failure or interrupt, with the command's exit
code. A lock left by a session that died is cleared with a line saying so: when neither its process nor its command runs on this
machine. A holder that still runs on this machine is never cleared by age; a lock of another host is cleared only when its
heartbeat, written about once a minute, is older than `lock_stale_minutes` (120 by default, ADR-0295). The lock is a folder in the
user's temp folder, or `lock_dir` in `agk.toml`. `python3 scripts/agk/lock.py status --name heavy` prints the holder, its age and
the heartbeat's age, or `free` (ADR-0191).

When several pull requests are ready, `python3 scripts/agk/batch.py PR [PR...] [--command CMD] [--json] [--record FILE]` merges
their heads in a scratch worktree and runs the heavy command (`make -f agk.mk agk-project-test` by default) once under the
heavy-step lock, and per pull request only when that run fails; it only reports, one `#<n> <status> <sha12>` line per pull
request ([self-hosted-runner.md](self-hosted-runner.md#a-batch-run-of-ready-pull-requests), ADR-0235).

A machine that can carry several heavy runs sets `lock_slots` in `agk.toml` (a positive whole number, 1 by default; with 1
nothing changes): `run` takes any free slot (slot 1 is the folder `agk-lock-heavy`, slot k `agk-lock-heavy.k`) and `status`
prints one line per slot with its holder. `run --priority P` (0 to 3, 2 by default) orders the waiting runs: a run that waits
leaves a ticket, a free slot goes to the lowest priority and then to the oldest ticket, and the ticket of a process that no
longer runs is dropped with a line saying so. `lock_cleanup` in `agk.toml` (empty by default; the kit ships none) is a command
run once, through `sh -c`, when the lock of a run whose process no longer runs is cleared, with `AGK_LOCK_SESSION` and
`AGK_LOCK_PID` of that run; its output is shown, and a failure is reported and never blocks. It is not run for a lock cleared by
age, whose run may still go on, nor for one that names no session. The locked command gets `AGK_LOCK_SESSION`, so a project can
label what it starts, for example containers, by session (ADR-0231).

A builder in local mode records its run with `python3 scripts/agk/prepush.py --record` (ADR-0208; with no FILE the record goes
to `<git common dir>/agk-evidence/<head>.json`, the clone's shared folder, ADR-0536), and the conductor checks that record
before its verdict with `python3 scripts/agk/evidence.py check --head SHA [--sample N] [--body FILE] [--json]` (`--body`: the pull request body for governance, brief #1566), or `check RECORD [--head SHA]`
for a record file passed from another machine: `stale`,
`dirty` or `failed` when the record names another head, an unclean tree or a failed step; otherwise, in a temporary worktree of
the head under the heavy-step lock, governance runs and a sample of the steps (one by default, chosen from the head sha) re-runs
as prepush builds them from the head, never as the record writes them, exit codes compared; a recorded command that is not what
prepush runs is a difference. It ends with one `Evidence check: agrees|differs, ...` line to quote, posts nothing, and
exits 0 when the record agrees, 1 when it differs, 2 on a usage error or a bad record, 3 on an I/O error (ADR-0233).

Without gitleaks, the conductor's light re-prove record in local mode runs the head's prepush with
`python3 scripts/agk/prepush.py --carry-scan <old head>` (a 40-hex commit, else refused naming the option): the
`secret-scan` step carries the old head's gitleaks scan from its record in the shared folder only when the new head is
the light merge of the old head and the default branch (`session_plan.light_merge`), along at most 8 light merges, and
records it as `["carried", <old head>, <record sha12>]`; `evidence.py check` accepts it on the same proof, and the merger
still needs every required check green on GitHub for that head (brief #2201, ADR-0913).

The record runs under `env -i`, where no GitHub sign-in reaches the pr-body step's read of the brief's comments, so the
conductor reads them first, in its own session, and runs the head's prepush with
`python3 scripts/agk/prepush.py --brief-comments FILE` (a regular file holding a JSON list, else refused naming the
option): the brief correction check reads that list instead of calling `gh`. A read that fails ends the re-prove with
`Local evidence: none (the brief's comments cannot be read)`; a body without `Brief: #N` reads nothing (brief #2353,
ADR-0973).

When the shared folder lacks that old record, the conductor first runs
`python3 scripts/agk/evidence.py save --head <old head> --pr N --body FILE`: it reads the old record as `check --pr`
does (the note of the head, then the newest trusted `Evidence record:` comment of exactly that head; in personal mode
the note only), checks those bytes as `check` does and, only when the check agrees, writes the same bytes to the folder,
never over a file already there, printing `evidence: record saved from <channel>, record <sha12>`. The carried line
then ends `(secret scan carried) (old record saved from <channel>)`; a save that differs or fails gives
`Local evidence: none (the old head's record cannot be saved: <option or setting>)` and the record-only builder follows
(brief #2335, ADR-0966).

## Actions minutes

    python3 scripts/agk/minutes.py [--json | --line] [--repo OWNER/REPO] [--today YYYY-MM-DD] [--api-dir DIR]

Shows how many GitHub Actions minutes the repository has used this month and warns before they run out. It prints the
minutes used, the plan's included minutes where the billing API answers, an estimate from the run history, the minutes per
merged pull request, and a warning past `minutes_warn` percent; a figure it cannot read is `unknown`, never 0. It reads with
`gh api` (GET only) and writes nothing. It also gives a level (`ok`, `50%`, `minutes_warn`, `95%`) and the day the included
minutes run out at this month's rate; `--line` prints only that, the line that `doctor.py` (`actions-minutes`) and
the launch skill print (ADR-0215). See [project-ci.md](project-ci.md#how-many-minutes-are-left) and ADR-0184.

A private repository short of minutes can run its own heavy jobs on an ephemeral self-hosted runner, one job per runner, no
secret beyond the job's own, never for forks, while governance and proof stay on GitHub-hosted runners:
[self-hosted-runner.md](self-hosted-runner.md) (ADR-0217).

## GitHub calls of a job

A kit script that calls GitHub inside GitHub Actions (`GITHUB_ACTIONS=true`), such as the router's `route.py` and the
merger's `merge_cleared.py`, ends with one line in its log and its job summary (`GITHUB_STEP_SUMMARY`):
`github calls: <workflow> / <job>: <n> calls (<c> cached, <w> writes, <k> waits, <s> s waited); limit <r> of <l> left,
resets <HH:MM>Z`. The limit figures are the last `x-ratelimit-*` headers a call saw, else one free `GET rate_limit`; a
figure that cannot be read is `unknown`, never 0. A script that made no call, or runs outside Actions, prints nothing. The
line names counts and times only, never changes the exit code, and a summary that cannot be written prints
`github calls: the job summary cannot be written (setting: GITHUB_STEP_SUMMARY)`. The reads that the workflow files make
themselves (governance's fetch steps) are not counted (brief #1877, ADR-0776).

## Where checks run

    python3 scripts/agk/execution.py [--json] [--repo OWNER/REPO] [--api-dir DIR]

`execution` in `agk.toml` names, in one top-level line, where the heavy checks run: `hosted` (the default, also when unset),
`hybrid` (the required light checks on GitHub-hosted runners, the heavy checks on a pool or locally), `pool` or `local`; any
other value is refused, naming the setting. The command prints one line, `execution: <set> (recommended: <profile>:
<reason>)`, from a fixed table: Actions disabled for the repository or its included minutes used up gives `local` (see
[local-mode.md](local-mode.md)); a public repository gives `hosted`; a private one past half of its included minutes, or past
`minutes_warn`, gives `hybrid`; more than half left, or a billing reading that is unknown, gives `hosted` with that reason.
With `pool` or `hybrid` set and no repository variable `AGK_HEAVY_RUNNER`, a second line points to
[self-hosted-runner.md](self-hosted-runner.md). It reads through `minutes.py` (GET only), changes no workflow and writes
nothing (ADR-0237).

## The files that conflict most

    python3 scripts/agk/conflict_files.py [--days N] [--prefix P]

Replays each merge commit of the last N days (30 by default) that a session branch reaches (local and `origin` branches
starting P, `claude/` by default) with `git merge-tree` on its first two parents, and prints `conflict_files: <m> merges in
<N> days, <c> conflicted, <u> unknown`, then one line `<count> <path> unioned: yes|no shared index: yes|no` per conflicting
file, most first. `unioned` is the file's `merge` attribute now; `shared index` is whether `[flow] shared_indexes` lists
it. A replay that fails is counted as unknown, never dropped; no merge prints `no merges in N days`. A project reads its
own list here before it chooses a union line. It writes nothing and makes no network call (brief #2637, ADR-1073).

## A governance fetch step

    python3 scripts/agk/gh_get.py ENDPOINT --out FILE [--paginate] [--jq EXPR] [--fallback TEXT] [--fail-unread]

One `gh api --method GET` read of a governance workflow step, written to `FILE`. A rate limit whose reset is at most 10
minutes away is waited out and the read retried (at most five times); past that, or on another failure, `FILE` holds
`{"unread": "<class>"}` (`rate-limited` with its reset, `refused` or `failed`), never a partial list, and one line
`unread: <class> <endpoint kind>` is printed. `--fallback TEXT` writes TEXT instead, for a step whose empty value is read
as unknown; `--fail-unread` exits 1. `check_pr_mode` and `check_pr_body` fail on an `unread` record naming its cause. It
is a workflow step, never a check. See ADR-1011.

## Which kit GitHub jobs run

`actions` in `agk.toml` names, in one top-level line, which kit workflows a repository runs (SPEC-0032 rule 15, ADR-0653):
`full` (the default, also when unset: every kit workflow), `events` (only the comment jobs of the router and the merger) or
`off` (none). `events` and `off` are refused unless `execution = "local"`; a clean-layout project (`[kit] layout =
"plugin"`) takes `off` only and reads an absent key as `off`; personal mode refuses the key. Each refusal names the setting
and the layout or mode, never a value. `config.actions_mode` reads it, at a ref when given. The jobs read the repository
variable `AGK_ACTIONS` (unset reads as `full`); `agk doctor`'s `actions-setting` line compares the setting, the variable and
each kit workflow's state with GET calls only, and says when auto-merge is held by the ruleset or Actions is disabled.
Reading the variable takes the same token permission as reading `AGK_MERGER` (the repository's Actions variables, read;
verify). Where the repository has no `AGK_ACTIONS` and its organisation has one, the organisation's applies (GitHub's
precedence: the repository's variable wins over the organisation's; verify), and the doctor reads
`GET repos/{owner}/{repo}/actions/organization-variables` (verify) and says so by name. The owner switches with
`python3 scripts/agk/local_mode.py actions <value>`; a session never does (session rule 30).

## Draft state at run time

    python3 scripts/agk/pr_state.py --pull FILE [--event-draft true|false]

Prints `true` when the pull request is a draft at the time the governance job runs, else `false`: `FILE` holds the answer
of the one GET of the pull request that the job makes, and the payload's draft state, when given, can only turn a draft
into `false`. A read that failed, or an answer without a true or false `draft`, prints `false`, so the heavy steps run. It
reads a file only, with no network. See ADR-0499.

## CI tools

    python3 scripts/agk/ci_tools.py check [--upstream] [--responses DIR]

The governance workflow's `Install tooling` step installs the CI test tools from `config/ci-tools.txt`, one exact
`<name>==<version>` pin per line in name order, so a tool update changes that file only. `check` prints the pins and fails,
naming the path, on a line that is not an exact pin, a repeated tool or a tool out of order; it makes no network call. With
`--upstream` it reads the package index's JSON once per pin and prints which pins are behind, the gap in days and `unknown`
for an upstream it cannot read; a person opens the update pull request from that output (ADR-0328).

## Bill of materials

    python3 scripts/agk/sbom.py make [--ref REF] --out FILE
    python3 scripts/agk/sbom.py check FILE [--ref REF]

`make` writes one CycloneDX JSON bill of what the repository's files declare at the commit (default `HEAD`): the Python
requirements, the CI tools, the pinned scanners, the actions and, in the kit, the installed files. It reads the commit with
local `git` only, and the same commit gives the same bytes. A requirement or `uses:` that is not pinned exactly is listed
as `unpinned` with no version. `FILE` inside the repository must be ignored by git, because a bill is never committed.
`check` prints `ok bom`, or one `FAIL bom: <class> <reason>` line per problem and exits 1, naming the component class and
never a value. No governance step runs it (SPEC-0054, ADR-0370).

    python3 scripts/agk/sbom.py scan [--ref REF] --out RESULT [--bom FILE]

Where no workflow scans (`execution = "local"`, the clean layout, personal mode), the supervisor's pass runs `scan` under
the heavy lock weekly and on each lock change: it makes the bill, runs the OSV-Scanner found on PATH when its version is
the pinned one, and writes the JSON result (and the bill, with `--bom`). A missing scanner or another version prints
`not run: <how to install it> (setting: the scanner pin)` and exits 3 with no result. A scan not run stays due; after a
run of the scanner that failed, the pass starts it again only an hour later. The pass reads the result with
`findings` and opens or edits the one `agk-supply-chain` issue, or, in personal mode, writes the sidecar's
`supply-chain.md` and posts nothing. No check, test, `make governance` or `prepush.py` runs it (SPEC-0054 rule 6, brief
#2449, ADR-0676).

## Test plan

    python3 scripts/agk/test_plan.py [--base REF] [--head REF] [--json] [ROOT]

Shows, before anything runs, which tests proof will run for a change and why. For each `[proof]` area it lists the added or
changed test files, the command line with `{files}` filled in and its folder, then the areas with nothing to run and the test
files in no area as "not run by proof"; without the table it prints `project_tests` and the files it selects. It reads git and
files only and runs no test. See [existing-codebase.md](existing-codebase.md#step-4-tell-the-proof-check-how-to-run-your-tests)
and ADR-0185.

## Test suite audit

    python3 scripts/agk/test_audit.py [--json] [--since YYYY-MM-DD] [--limit N]

Reads the test suite as a whole and prints its size, its growth since a day and five candidate lists: equal tests,
wording-only tests, brief-pinned names, unselected files and the slowest files. It reads tracked files and local git only,
writes nothing and is never a gate. See [testing.md](testing.md#reading-the-suite-as-a-whole) and ADR-0831.

## Smoke run after a merge

    python3 scripts/agk/smoke.py [--base REF] [--head REF] [--run]

Chooses the smoke run after a merge from what changed (by default the last merge on the default branch, read from local git)
and prints one line, `smoke: <choice>: <reason>`: the `frontend` or `contract` kind of `[testing] smoke` when every changed
file outside documentation matches its `code`, `none` for documentation only, and `full` (the `project_tests` run) for
anything else or without the list. `--run` runs the choice under the heavy-step lock. It is never a gate. See SPEC-0044
rule 8.

## Test map

    python3 scripts/agk/test_map.py build [--root DIR]

Writes the git-ignored file `.agk-test-map.toml` from the tree at the head: which tests cover which files, read from Python
imports and the JavaScript or TypeScript import graph, with folder conventions as the fallback. The same tree gives the same
bytes, and nothing reads the file yet. It reads git and files only and runs no test. See ADR-0379 and SPEC-0055 rule 5.

## Requirement status

    python3 scripts/agk/req_status.py report [--json] [--req REQ-nnn ...] [--save] [ROOT]
    python3 scripts/agk/req_status.py apply [--req REQ-nnn ...] [ROOT]

`report` prints each requirement whose status disagrees with its proof: `REQ-nnn planned -> done (proof: <n> tests pass)`,
`REQ-nnn done but proof fails (<test file>)`, `REQ-nnn proof unknown (<test file> timed out)` and `REQ-nnn: no proof
mapped`, then a summary line, and changes nothing. The proof is SPEC-0010 rule 1 (a `REQ-nnn ACn` marker for every
criterion); it passes when each test file holding those markers passes when its `[proof]` area's command runs it alone.
It runs every proving test file once, so a whole report is a heavy step. `apply` sets only the `- Status:` lines of the
`-> done` requirements to `done`, in the one pull request the conductor opens for it. Exit 1 on a `done` whose proof
fails, 4 on an unknown proof. See [existing-codebase.md](existing-codebase.md#step-4-tell-the-proof-check-how-to-run-your-tests)
and ADR-0321.

`report --save` also writes `<git dir>/agk/req-status.json` (never tracked): the time, the HEAD it ran on and the ids of
each outcome. The supervisor's pass (`conductor.py watchdog --pass`) starts it in the background under the heavy lock on
each new default-branch tip, at most once every `[flow] status_hours` (24 when unset, 0 off, up to 720), and
`conductor.py sweep` reads it: `STATUS-DUE:` with the `apply` command, `NEEDS-YOU:` for a `done` whose proof fails, and
`STATUS-CHECK due` when no run is newer than the setting. SPEC-0010 rule 28, ADR-0999.

## Scanning the whole history once

    python3 scripts/agk/history_scan.py run [--root DIR] [--write] [--sidecar DIR]

The one whole-history secret scan of an adopted project (brief #1835, ADR-0764): gitleaks over every local and
remote-tracking ref, offline, each finding printed as its rule id, count and path class, never a path, value, commit or
message, then the leaked-secret page. `--write` records the run in `config/agk-baseline/history-scan.json` (with
`--sidecar`, the sidecar's `records/`); a `clean` or `findings` record is never rewritten. Adopt prints the command as its
last line, the adopt skill runs it, and doctor's `history-scan` line reports the record. Exit 0 clean or nothing to scan,
1 otherwise (findings, incomplete, gitleaks missing or failed).

## The grill's questions

    python3 scripts/agk/grill.py questions [--depth light|standard|deep] [--playbook KIND] [--answers FILE] [--root DIR]

The items the grill asks before a vision (SPEC-0073, brief #1933, ADR-0801), in order: the grill items of
`config/playbooks/default.toml` at or below the depth, then the work type's own, then `success`; each as
`<id> (critical|-) <text>` with a `Recommended:` line, never an id the answers file holds, and a last `budget: <n>` line
(5, 12 or 20). Without `--depth` the depth is `[quality] grill`. Reads files only. Exit 0 ok, 1 refused, 2 usage.

    python3 scripts/agk/grill.py record --answers FILE --id ID (--stated WORDS-FILE | --assumption WORDS-FILE --test TEXT | --open | --risk-accepted) [--accepted WHERE] [--source TEXT] [--replace] [--playbook KIND] [--root DIR]
    python3 scripts/agk/grill.py record --answers FILE --id checkpoint --choice go-on|critical-only|stop --who WHO [--root DIR]
    python3 scripts/agk/grill.py ready --answers FILE [--depth D] [--playbook KIND] [--root DIR]

`record` appends one row to the answers file's `grill` list, the claim quoted as given (brief #1934, ADR-0802), and never
writes `answers`. It refuses an id that is not a grill item, an assumption with no test, a second row for one id without
`--replace` and the person's words, an answer the data guard flags, and a plain yes (`--accepted`, `--risk-accepted`) in
team mode, naming `review_mode`. `ready` prints `critical <settled>/<total>; risk accepted: <ids or none>; questions
<asked>/<budget>; accepted recommendations <n>` and exits 1 while a critical item is open with no accepted risk. Its
second line is `settled <s>/<t>`. `record --id checkpoint` keeps the answer to the checkpoint question in the answers
file's `checkpoints` list, and refuses a go on by `nobody present`, who may choose `critical-only`: go on for the open
critical items only (brief #2702, ADR-1098). Once questions were asked past the budget the settled line ends `; past
budget: go on (<who>)`, `; past budget: critical items only (<who>)` or `; past budget: no recorded choice` (brief
#2697, ADR-1096).

## The solution record

    python3 scripts/agk/solution.py draft --answers FILE [--gap ID ...] [--replace] [--root DIR]
    python3 scripts/agk/solution.py check [--root DIR]
    python3 scripts/agk/solution.py refresh [--root DIR]

Before the foundation brief, one record, `docs/solution.md` from `config/forms/solution.md` (SPEC-0072 rule 8 by amendment
304, brief #2366, ADR-0981): the shape (`[delivery] work_type`), the capabilities (`[delivery] modules`), the domain
(`[domain] packs`), the stack (the Accepted stack record, else `not chosen yet`), a `Critical:` line of the answered critical grill ids (the
grill keeps its answers file outside the repository, so the record carries them) and one `## Needs` row per critical grill
answer naming the part that covers it (`shipped <playbook>`, `pack <id>`, `domain <slug>`) or `gap`, with two or more
options, trade-offs, a source `<URL> (accessed YYYY-MM-DD)` from `steward_owner.py research` and a `(verify)`
recommendation. `draft` refuses to overwrite a record without `--replace`. `refresh`, run once the stack record is
Accepted (brief #2665, ADR-1082), rewrites only a `## Stack` that does not name the newest Accepted stack record, and
`check` fails such a section. `check`, run by `check_playbooks.py` beside the
domain check, fails a missing record while the foundation is pending (a declared work type, a planned `Kind: foundation` brief file and
no `docs/architecture.md`), a critical
answer with no row, a part not shipped, installed or declared, and a gap with no options or source, each as `rule 8:
docs/solution.md: <what> (section: <section>)`, never a value. The standard screen shows it: two plain lines in solo mode,
the rows in team mode; the standard's yes names the record's digest, so an edit after the yes asks the yes again. Reads files only. Exit 0 ok, 1 a problem or a refusal, 2 usage.

## Reading a log

    python3 scripts/agk/guard_logs.py [--max-lines N] FILE|-|--refusals

`agk logs`: prints the last `N` lines (default 2000) of a log, or of standard input with `-`, with every secret and every
piece of personal data that the data guard's detectors find replaced by a label such as `[EMAIL-1]`, `[CARD-1]` or
`[TOKEN-1]`; the same value keeps the same label in one run, and the rest of each line is unchanged. The last line holds
the counts per kind only. It opens no socket, writes no file and keeps the values in memory only. A custom kind is added
with `patterns` in the `[guard]` table of `agk.toml`, which can only add to the built-in detectors; a refused table, a bad
option or a file it cannot read exits 2 naming the setting or option. See SPEC-0042 rules 10 and 11 and ADR-0268.
`agk logs --refusals` prints the hooks' refusal log (`refusals.log` in the `agk` folder of the git common dir, and its one
older file first) the same way, or `agk logs: no refusals recorded` (brief #1410, ADR-0593).

## The guard ladder

    python3 scripts/agk/lessons.py ladder [--root DIR] [--today YYYY-MM-DD]

Reads the catch logs (`docs/runs/*-catches-*.md`) and prints each row's guard level (`lesson`, `rule`, `test`, `check`,
`workflow`), every row due to climb and the rule it meets, every guard whose file is missing or has no line citing its row,
every malformed guard, and one count line. It reads files only; it exits 1 on a missing line or file or a malformed guard,
and the due list never blocks. See [guard-ladder.md](guard-ladder.md) and ADR-0309.

## Flake ledger

    python3 scripts/agk/flakes.py [--today YYYY-MM-DD] [--json]

Reads `docs/runs/flakes.md`, the one table of flaky tests with their owner, strikes, status and expiry, and lists each
quarantine past its expiry (`expired`), each test with two strikes or more and no issue (`brief due`) and each malformed row
with its line number. Exit 0 when nothing is listed, 1 otherwise. It is not a governance step and blocks nothing. See
[testing.md](testing.md#the-flake-ledger) and ADR-0234.

## Front door

    python3 scripts/agk/front_door.py check-issue --issue FILE
    python3 scripts/agk/front_door.py discovery-write (--issue FILE | --vision FILE) --answers FILE [--root DIR]
    python3 scripts/agk/front_door.py check-discovery [FILE ...] [--root DIR]
    python3 scripts/agk/front_door.py check-research --date YYYY-MM-DD [FILE ...] [--root DIR]
    python3 scripts/agk/front_door.py check-design --date YYYY-MM-DD [FILE ...] [--root DIR]
    python3 scripts/agk/front_door.py status --date YYYY-MM-DD [SLUG ...] [--root DIR]
    python3 scripts/agk/front_door.py round --date YYYY-MM-DD --issue N --api-dir DIR [--root DIR]
    python3 scripts/agk/front_door.py check-round --date YYYY-MM-DD --issue N --api-dir DIR --file FILE [--root DIR]

`check-issue` reads a saved problem issue (the JSON of one GET) and refuses one without the `agk-problem` label, without a
first line `Problem: <words>`, with an empty problem or one over 1,500 characters, or with anything the data guard finds.
`discovery-write` writes `docs/discovery/<slug>.md` from the problem and a JSON file of the person's answers, never over an
existing one; `check-discovery` checks each such document. Once the grill has settled its `problem` item, the record names
it under the person's quoted words as `- Problem statement: "<claim>" (A-<n>)`, and the check fails a line that differs
from that assumption. Files only, no network; every refusal names the rule and the file, never a value. See SPEC-0048
rules 3 and 5.

In auto-pilot, `round` prints the draft of the next `Discovery: round <n>` from the saved issue and its comments: at most
three `- <id>: <question>` bullets, each with its hint line, the grill's items first, then the ten common topics, then the
declared playbook's discovery questions, never an id an earlier round named; otherwise one `no round: <why>` line.
`check-round` refuses a filled draft whose first line is not the next round, with no question or more than three, an id
that is no question or was asked before, a `<... fills>` placeholder, a question without its `Recommended:` or `Ask open:`
line, or anything the data guard finds. Neither writes nor posts; the conductor posts the checked file. See brief #2425.

`check-research` checks each `docs/research/<slug>.md`: at least two `## Option: <name>` sections, each with a source line
`- Source: <URL> (accessed YYYY-MM-DD)`, a `## Criteria` table with a row for capability fit, cost, licence, data handling
and residency, maturity, integration effort and lock-in, and a `## Recommendation` marked `(proposal)`. A record that a
design cites fails when any source was accessed more than 180 days before `--date` (pass `date -u +%F`); reading the
sources again and changing their access dates makes it fresh. `check-design` checks each
`docs/design/architecture/<slug>.md`: a fenced plain-text or Mermaid diagram, no image, and exactly one line
`Research: docs/research/<slug>.md` naming a record of the same slug that passes and is fresh. See SPEC-0048 rules 6
and 7.

`check-discovery`, `check-research` and `check-design` run over their whole folders in every governance run: the
`agk-governance` recipe of `agk.mk` (the dated two with `$$(date -u +%F)`), the stop hook and the clean-layout gate
(`kit_root.py governance`, which fill `{date}` in `governance_map.CHECKS` with the run's UTC date) and, once the owner
applies it, the governance workflow. A project with none of the three folders prints three `ok front-door: no ...` lines
and passes. See ADR-0997 (brief #2427).

`check-design` also checks the design's one review artifact, chosen by the `- Screens:` line of
`docs/discovery/<slug>.md` (SPEC-0048 rule 8). With `no` (a pipeline, a migration, an agent, a service) the design has
exactly one line `Demo: docs/runs/<file>` naming the run record of a demo or a dry run on invented data; the check reads
only that the file exists and never opens or runs it. With `yes`, and with `open` or no discovery document (read as
`yes`, the artifact with more to review), a prototype version folder `docs/design/prototype/v<n>/` exists, which
`check_design.py` checks (SPEC-0037). A `Walkthrough: <where it is kept>` line may name a recorded walkthrough: it is
judgement, noted and never opened, never printed and never committed, and it never stands in for the artifact. The
conductor reads the same rule: a design without its artifact is a fix item, never a clearing verdict.

`docs/architecture.md` is the product's one architecture record (brief #1595, amendments 204 and 205). A design is a
slice of it and carries one line `Architecture: docs/architecture.md`: `check-design` refuses a design named on its
command line without it, and warns, until its next edit, about one read with the whole folder. Where the record exists
`check-design` also checks it, as the `architecture-record` step of `run_gates.py` does: `## Context`, `## Parts`,
`## Data stores`, `## Outside services` (each service of the chosen stack option), `## Needs` (`- Busiest hour:`,
`- Downtime:`, `- Cost:`, `- Recovery time:`, `- Logged:`, the first three's numbers those of the quoted `scale` answer
of the charter or a discovery document), `## Diagram` (a fenced block that draws each outside service) and
`## Layers`. Each failure names the rule and the section, never a value; a record with none of these sections, written
before them, is `not run` until its next edit.

`status` prints one line per problem, `<slug>: phase <n> <name>; waits for <what>`, for the slugs named or else for each
`docs/discovery/*.md`, from the files only, and writes nothing: phase 2 discovery until the discovery document passes
`check-discovery`, phase 3 research until the record passes `check-research` and is fresh, phase 4 design until the
design passes `check-design` with its artifact, then `phase 5 the go; waits for the go`. The entry and the go are lines
on the problem issue and the pull request (`Approve:` by an account in `spec_approvers`, never a session's), which
`status` does not read from files (SPEC-0048 rules 1 and 9).

## Failure signature and evidence

    python3 scripts/agk/failures.py signature --output FILE [--step NAME]
    python3 scripts/agk/failures.py evidence --output FILE [--test ID]
    python3 scripts/agk/failures.py issue-body --signature SIG --test ID [--issues FILE]
    python3 scripts/agk/failures.py seen --signature SIG --test ID
    python3 scripts/agk/failures.py close [--issue N]

`signature` prints `<signature> <test id>` for each failed test of a run's output (the `[testing] junit` report when it is
readable, else the `FAILED <id>` lines; `step:NAME` when there is no test id). `evidence` prints the cleaned last 200 lines
of that test's output, or only `evidence withheld: ...`. `issue-body` prints whether a failure needs a new `found-bug` issue
or a comment on an open one, from a saved issue list; with `[failures] issues` off (the default) it prints `action: none`.
It reads files, prints and writes nothing. `seen` reads the project's own closed `found-bug` issues that hold a fix record
and the merged pull requests that name them (GET only, writes nothing) and prints at most three lines
`seen before: #<issue> <symptom>; fixed by #<pull request>`, the exact signature first, then the same test id, newest
first; a read that fails says so in one line and exits 4. See SPEC-0046 rules 2, 3, 5 and 9 and ADR-0303.
`close` closes each open `found-bug` issue (or issue N) whose `Fixes-failure:` pull request merged onto the default
branch's fetched head, unreverted, and whose `Test:` ids (or `Test ids:` list) each passed when run alone there, with
the fix record; else it prints `failures: #N stays open: <why>`. It refuses in a sidecar and on a dirty tree or another
head, and does nothing with `[failures] issues` off (brief #2247, ADR-0928).

## Scorecard

    python3 scripts/agk/scorecard.py [--today YYYY-MM-DD] [--repo OWNER/REPO] [--api-dir DIR]

Prints one table of the week before the run date: each level metric of SPEC-0047 rule 1, its value and its line (the
`[scorecard]` table of `agk.toml`, else the kit default). A value that cannot be read is `unknown`, never 0. It reads
with `gh api` GET only, or saved responses, and writes nothing; no check runs it. See SPEC-0047 rules 1 to 3 and ADR-0311.

    python3 scripts/agk/shallow.py [--today YYYY-MM-DD]

Prints the scorecard's `shallow_files` row alone: the files changed on the default branch in the last `[quality]
survey_days` days that fail the deletion test (each public name used once, by one importer), with up to five
`Shallow candidates:` for the steward's triage. Git and files only; `survey_days = 0` reads `not run: off`. See
amendment 239 and ADR-0992.

## Parity

    python3 scripts/agk/parity.py report [--root DIR]
    python3 scripts/agk/parity.py check [--root DIR]

Lists every discipline the kit applies to itself (each `scripts/agk/*.py`, each `.claude/agents/*.md`, each file directly
under `config/` and each `docs/runs/` log an agent file names) with how a project gets it: `installed` (`kit/manifest.json`),
`plugin` (a skill runs it from the plugin root, or a script the plugin runs imports it) or `kit-only (<reason>)` from
`config/kit-only.txt`. `check` exits 1 naming each discipline in none of the three and each stale, unreasoned, repeated or
empty line of the list; the list may only shrink (`tests/kit/test_parity.py`). A tree without `kit/manifest.json` has nothing
to check. It reads files only. See ADR-0326.

## Core audit

    python3 scripts/agk/core_audit.py [--since YYYY-MM-DD] [--json] [--write] [--today YYYY-MM-DD] [--repo OWNER/REPO | --api-dir DIR] [--authors LOGIN,LOGIN]

Reports which of the kit's governance checks and rules ever refused something, and which never fired. It lists each check
with the pull requests whose governance run failed on it, each session and spec rule with the verdicts that cite it, and the
totals; an unread page is `at least N` or `cannot-check`, never zero. It reads with `gh api` (GET only) and writes only to
stdout, except `--write`, which writes `docs/runs/core-audit-<date>.md` as evidence, not a decision. It audits the kit itself
and is not installed in projects. See
[ADR-0188](../adr/0188-the-kit-reports-which-of-its-checks-and-rules-ever-fired-req-011-brief-328.md).

## Engines

`[engines]` in `agk.toml` names, for each of `vision`, `stack`, `design` and `review`, a skill the session can see. A key that is
absent means the kit's own template is used; the kit pins no engine (a commented example in the template of `agk.toml` shows the
shape). The owner chooses once, and a change is a change of `agk.toml`, a protected path, so it needs an ADR in the same pull
request that names it. An engine only drafts: its output is always written through the kit's template and passed through the
kit's checks, and an engine never decides, never approves, and never edits a protected file by itself (SPEC-0029 rule 3).
`agk doctor` reports each engine as `present` (the skill file exists in the project's `.claude/skills/`, in the user's
`~/.claude/skills/` or in the plugin; only its existence is tested), `absent` (the template is used) or `missing` (named but
not found), and names the setting, never the skill's name. A skill that another plugin provides is not read, so such a name is
reported as unchecked (verify how Claude Code lists plugin skills).

`/agk:vision` is the step an owner takes from a brief idea (SPEC-0029 rule 4). It keeps the idea, in the owner's own words and
unchanged, as the first section of `constitution/vision.md` (between two markers with its digest, so `engines.py vision-check` and
`playbook.py check-start` fail an altered idea), asks the ten discovery questions (users and payer, what exists, where it runs, data,
scale, compliance, devices and widths, accessibility, languages, brand), and the charter records every answer or `not known yet`. The
engine in `[engines]`, or the kit's template, only drafts; the owner approves the step by merging before the next.

`/agk:stack` (SPEC-0029 rule 5) writes one Proposed ADR, `docs/adr/<n>-stack-options.md`, that sets out two or three stacks as options,
each with its trade-offs and the practices it brings. Every practice is marked `check` (it can be verified, and the build that adopts
the stack adds the governance step: pinned actions, least privilege, security headers, a host-boundary test) or `judgement` (recorded
only, enforced by review). The architect accepts one option, and the ADR then locks it (`Chosen`); `engines.py stack-check` fails an
ADR with another number of options, an option without trade-offs or practices, a practice that is not marked, or a lock that does not
name exactly one option. An option is accepted in one plain step: one ordinary commit, in its own pull request, sets `Status: Accepted`
and `Chosen: Option <X> — <one-line reason>` together; `stack-check` accepts the pair and the verdict is a plain `cleared`. It is not a
`Final:` commit, which may change only status lines; `check_final_clearance.py` says so when one changes `Chosen`.

For a business person (brief #1591, ADR-0671, amendment 199), a Proposed stack ADR gives each option its `Cost:`,
`Build speed:`, `Security:` and `Uptime:` in plain words and marks one option `(recommended)` with a `Why:`; `stack-check`
refuses each gap naming the option letter, and an Accepted record is checked as before. `stack-write` writes the
recommended stack of the declared shape from `config/stack-defaults.toml` as Option A, and
`engines.py stack-accept --option X --reason TEXT` makes the accepting change in its two ordinary commits after the
person's one plain yes.

Pinned parts (brief #1592, ADR-0672, amendments 200 and 201): in a Proposed stack ADR each option names its `Parts:`, each
`<name> <exact version> <licence id>` (an SPDX id such as `MIT` or `BSD-3-Clause`, marked `(verify)` until the foundation's
build installs them), and `stack-check` refuses a range, a missing version or a missing licence naming the option and the
part's place. `engines.py stack-files` writes the chosen stack's build file from `kit/templates/stacks/` (Python:
`pyproject.toml`; `node`: `package.json`) and never rewrites a project's own; the lock is made by the stack's own tool on
the builder's machine and committed. With a confirmed parts record (`docs/parts.md`) it writes the record's runtime parts
as dependencies and its dev parts as dev dependencies (Python: `[project.optional-dependencies] dev`), each at its exact
recorded version and nothing else, and prints `wrote <file> from docs/parts.md (<r> runtime, <d> dev parts)`; a row with
an inexact version or another `Kind`, an unreadable record, a refused `[parts]` table and `record = "required"` with no
confirmed record each refuse before any write (amendment 259, ADR-0862).

    python3 scripts/agk/gates/pins.py [locked] [--root DIR]

The `pins` step reads the chosen stack's build file and its lock (`requirements.lock` or `package-lock.json`), offline,
and fails on a direct dependency not pinned exactly or not in the lock, on a missing lock and on a part of the Accepted
stack record whose version differs from the lock's, each line naming the rule and the component class, never a name or a
version. With no `[delivery] work_type` or no Accepted stack record it prints `pins: not run: no stack chosen`.
A part's `(verify)` mark lasts until the foundation's pull request (brief #2692, ADR-1094). `pins.py locked` prints
`<part> <version>` for each chosen part and parts-record row the lock pins, and the foundation brief says to clear those
marks. For one left behind the step prints `warn pins: a part is still marked (verify) after the lock pins it (path class:
docs/adr/)`, or `docs/parts.md`, which fails nothing. `check_adrs.py` lets a line of an Accepted
`docs/adr/<n>-stack-options.md` lose its mark and refuses any other change of it. A part no lock pins (a runtime, a
database engine) keeps its mark with no warning.
With a Python stack it also reads the root `requirements.txt`, each file its `-r` lines name and the files of
`[tool.setuptools.dynamic]` (brief #1838, ADR-0768); a range, a bare name, a wildcard, a URL reference or an `-e` line
other than `-e .` there fails as not pinned exactly, held to that file, and an unreadable or outside `-r` file is the
build file line, held to the file that names it. A `-c` file is not read. The committed lock picks the reader (brief
#2075, ADR-0865): `pyproject.toml` with `uv.lock` alone is read by its uv reader (`[project]` dependencies and optional
groups, each string of `[dependency-groups]` and `[tool.uv] dev-dependencies`, each exact `==` or not pinned exactly), and
`package.json` with `pnpm-lock.yaml` alone by its pnpm reader (npm's rules on `package.json`, so a range, `workspace:` or
`catalog:` spec is not pinned exactly, and a `lockfileVersion: '9.0'` lock only, another version unreadable); with both
locks of one runtime in its folder, `requirements.lock` or `package-lock.json` is read, as before. `licences`, the bill and
the `parts` step read the same lock; a uv or pnpm lock states no licence, so each package takes the stack record's or is
`unknown`. It is one module of the step registry `scripts/agk/gates/` (`__init__.py`, the registry's helpers, as brief #1586 names
them), with the runner's interface.

The `parts` step (`scripts/agk/gates/parts.py`; SPEC-0076 rule 8, brief #2071, ADR-0867) runs after `pins` inside
`run_gates.py` and has no command of its own. It holds every direct dependency of the build files `pins` reads to the parts
record `docs/parts.md`: a dependency that neither the record nor the chosen option's `Parts:` names, a record part missing
from its build file or at another version than the build file or the lock, a row with an empty `Why`, `Alternatives
considered`, `Licence`, `Health (date)` or `For the business`, a second part for one need with no `Decision: <need>` line
and a health `read` date older than `[parts] max_age_months` each name the rule and the component class, never a name or
a version. With `[parts] record = "required"` they fail, a stale date only in a change that touches the record, a build
file or a lock; with `optional` (or no `[parts]` table) they print as `warn parts:` lines and one `parts: <n> warnings
(setting: parts.record)`, never `ok parts`, and the exit code is unchanged. It prints `not run parts:` with `no stack
chosen`, `no reader for this stack`, `no parts record`, `no foundation yet` or `the build files are not read`. Under
`required`, `check_plan.py` also holds a plan's `Kind: foundation` brief until the record ends `Confirmed by: <name>
(<YYYY-MM-DD>)`.

    python3 scripts/agk/gates/licences.py [--root DIR] [--names]

The product's own dependencies (brief #1596, ADR-0676, amendment 206): with a chosen stack, `sbom.py make` also lists each
package of the committed lock (class `python` or `node`) with its version and its licence, from the lock where it states
one, else the stack record's `Parts:`. The `licences` step fails on a licence outside `allowed` of `config/licences.toml`
(absent: the list of `kit/templates/licences.toml`, which `engines.py stack-files` writes once) and on a package whose
licence it cannot read, as `unknown`, naming the rule and the component class only; a list of another form is refused
naming the setting. With no stack or no lock it prints `licences: not run: no lock`. `run_gates.py` runs it and the `bom`
step (the bill of `HEAD`, made and checked in memory) where a stack is chosen and its lock is read; with
`mode = "adopt"` the licence findings are held until the baseline. The list is a project policy, not legal advice.
`--names`, for the person on their machine only (brief #1838, ADR-0768), prints `licence off the list: <class> <package>
<licence id or unknown> (path class: <lock>)` for each failing package, then `licences: <n> to name; the baseline holds
<m> (path class: config/agk-baseline/)`, or `ok licences (none to name)`; it exits 1 when it lists one and writes
nothing. No workflow, gate run or prepush step calls it; `doctor.py` points to it with one `warn licences:` line while
the licence baseline holds a line.

## Design check

    python3 scripts/agk/check_design.py [--root DIR]

An installed check, a step of `make governance` and of the governance workflow (SPEC-0029 rules 7 and 9). It reads `docs/design/theme.md` and the mockup folders `docs/design/mockups/<date>-<name>/` and fails, naming the
rule and the path and never a value, on: a script or an event handler, an external request or a loaded resource, a colour that is not a token
(every colour of a mockup is a `var(--token)`), tokens that are not one block with a light and a dark set, a contrast under 4.5:1 (computed from
the hex tokens in both modes, for the pairs the theme lists under `## Contrast`), a brand value with no `source:`, and an evidence line that
points to no mockup, prototype or imported folder (`Evidence: docs/design/imported/i<n>/` names an imported version, approved by its `design` row, ADR-0770). Two things it prints without failing: `design: the theme is not approved yet` when the evidence folder's `README.md`
has no line `Approved by <name> on <YYYY-MM-DD>`, and `at risk design: placeholder brand` when a brand value is still a `[bracketed]` placeholder
(SPEC-0029 rule 7). The files it reads are written by `/agk:design` (the theme from the engine named by `design` in `[engines]` or from the kit's template, a mockup folder with `Approved: not yet` in its `README.md`, and four screenshots, 360 and 1280 px wide, light and dark, when a headless browser is found) or by hand. The approval line is the owner's: the session never writes `Approved by`. With no `docs/design/` it prints `ok design (no design record)`.

## Design theme

    python3 scripts/agk/design.py theme [--palette NAME] [--root DIR]
    python3 scripts/agk/design.py palettes [--root DIR]
    python3 scripts/agk/design.py brand [--logo-file FILE] [--root DIR]
    python3 scripts/agk/design.py brand --choose --logo L --pairing N --voice V --look K --said S [--root DIR]

A kit-only command (brief #1840, ADR-0770). It writes `docs/design/theme.md` from the kit's template, its brand record (`name`, `primary`,
`font`) filled from the discovery brand answer with a `source: docs/discovery/<file>.md (brand, given: <where>)` line, and its evidence line
naming the newest kit version, else the newest imported version. A brand colour that reads below 4.5:1 in a mode is written as the first shade
that passes, with a proposal comment and an `ask the person:` line. It refuses an existing theme (rule 2) and a project with no version (rule 7),
writing nothing; `design.py prototype` fills a new theme the same way.

For `[delivery] work_type` `mobile` and `web-app` (brief #2280, ADR-0945): with no brand colour, `palettes` prints the three offered palettes
(name, words, light and dark accent; the first recommended) and the `ask the person:` line for the swatches; until the person chooses, the new
theme uses the recommended palette and its primary line stays a placeholder (at risk). `--palette NAME` on `theme` or `prototype` writes that
palette, with the source `the person's choice, <date>`; an unknown name is refused naming the setting `--palette`. The layout block gains
`- style: ride|office|calm` and its density from `docs/design/inspirations.md`, and a version folder gains `icons.svg`, the kit's icon set, of which each page carries inline a copy of each symbol it uses (`#icon-<name>`), so a page opened from its folder draws its icons (brief #2415).

The brand step (brief #2296, ADR-0951; SPEC-0037 rule 2 by amendment 290): `brand` writes `docs/design/brand.md` and, under
`docs/design/brand/`, three logo concepts (`logo-wordmark.svg`, `logo-monogram.svg`, `logo-icon.svg`, each at most 2 KB, made only
from the product's name and the kit's shapes), or the person's own logo copied unchanged with `--logo-file`; two or three theme
pairings (a palette and a heading and body font of the kit's catalogue, `kit/templates/design-fonts/`, open-licence files) as swatch
cards; and the tones (voice: friendly, professional or simple and local; look: calm, bold or playful, mapped to the presets).
`brand --choose` records the choice with `source: the person's choice, <date> ("<words>")` and fills the theme's placeholder
logo, font, voice, colour and preset lines. With no choice the theme uses the recommended pairing, at risk. A version folder copies
only the chosen font files, loaded by `@font-face` from the folder. Every product whose inventory lists screens gets the theme, the
icons and a frame: `mobile` the phone frame, any other work type the browser frame with the desktop 1280, tablet 834 and phone
390 px widths in the panel; an inventory with no screens writes no prototype. `[design] brand_step = false` skips the step;
another value is refused naming `design.brand_step`.

## Evaluations

    python3 scripts/agk/eval_run.py check [--root DIR]
    python3 scripts/agk/eval_run.py median DIR
    python3 scripts/agk/eval_run.py run --product ID --adapter COMMAND --said FILE --at <UTC time> --out DIR [--by LOGIN] [--minutes N] [--resume]
    python3 scripts/agk/eval_run.py all --adapter COMMAND --said FILE --at <UTC time> --out DIR [--by LOGIN] [--minutes N] [--products ID,...] [--fresh] [--if-changed]
    python3 scripts/agk/eval_run.py preflight --adapter COMMAND --out DIR

Three kit-only commands of SPEC-0077 rule 9 (brief #2042, ADR-0846), never run by CI, a check or a governance step, and refused
outside the kit's own repository (path class `evals/`). `check` reads `evals/rubric.toml` and the three invented reference products,
`evals/booking-web/`, `evals/payments-api/` and `evals/voice-notes-mobile/` (brief #2364, ADR-0979: a product may name `modules`,
the kit's playbook stems, and a run writes `[delivery] work_type` and `modules` into its sidecar), and prints `ok evals: 3 products, 8 layers` or one `FAIL evals: <file class>: <rule>:
<what> (setting: <key>)` line per problem, never a value. `median DIR` checks each run record `DIR/<product>/run-<n>.json` and prints
per product and layer the median of three complete runs and the cost per accepted feature, or `<product> incomplete (<k> of 3 runs
complete)`, never 0. A run saved `not priced` is priced from its saved tokens by the kit's `[cost.prices]` rows when it names one
model with a row, and the cost line then ends `(priced at median)` (brief #2153, ADR-0891); the record is never rewritten. A run
saves its tokens by model too (`cost.by_model`), and such a run is priced exactly per model; a saved run of two or more models
without it is priced at the dearest row of its models and reads `at most <x> usd (priced at median)`, and a cost that includes
Claude Haiku 5.5 tokens, whose row is its price for prompts over 100,000 tokens, reads `at most` too; a model with no row stays
`unknown` (brief #2172, ADR-0898). `run` (build (b)) starts nothing without the person's plain yes in `--said` (in team mode a
`spec_approvers` login as `--by`) and is refused under CI (setting `CI`); it then runs the product three times, each over a
scratch files-forge sidecar with no GitHub token, through the person's own `--adapter` command on `strongest`, and has a fresh
reviewer session score the bundle only; it writes `OUT/<product>/run-<n>.json`, a failed or unreviewed run `incomplete`, never 0. With `--resume` (brief #2164, ADR-0896) an `--out` that holds the product is allowed: each `run-<n>.json` that is a
complete record of the same kit sha and tier model is kept (`run <n>: kept`) and the rest run again, a file that is not a record kept
as `run-<n>.json.old`; all three kept prints `ok eval: <product>: 3 runs kept`.
`all` (brief #2263, ADR-0933) checks the yes once and runs every product of `evals/` (or the `--products` listed) in name order as
`run --resume` does, prints the medians and, when every product has three complete runs, writes the record with `eval_record.py
write` and prints a `Summary:` line and, last, the one `accept:` command for the person; it never accepts and makes no GitHub call.
An incomplete product writes no record. A regression prints each `regression:` line and a `re-run:` line naming the regressed
products with `--fresh`, which moves their runs to `run-<n>.json.old` and replaces only a `proposed` record of the day; an accepted
record is refused (path class `docs/runs/evals/`). A second `all` on one `--out` is refused naming `--out` while the first runs.
Each run stands in for the architect with the product file's `stack_choice` and runs the gate and the merge per brief; the gates
read the sidecar's settings, `not-run (setting: ...)` when no playbook or gate is read; each layer's `reasons` are kept in the run
record, and `all` prints the three reasons, cut to 300 characters, of each layer whose median fell or is a product's lowest.
A run's `objective` also holds `lint` (the standards pack of the chosen stack), `scan` (gitleaks over the product's whole history)
and `accessibility` (the pages of the newest prototype version, for a web or mobile product): each is `passed` or `failed` with its
count in `<key>_findings`, `not-run (<setting, path class or tool>)` naming what is absent, or `unknown` (brief #2612, ADR-1063).
`preflight` (brief #2346, ADR-0970) reads files and `PATH` only, needs no yes and starts nothing: it prints one `missing:` line per
missing need (setting `CI`, option `--adapter` when its first word is not on `PATH`, tool `gitleaks`, path class the kit's work
tree), exit 1, else `warning:` lines (setting `models.names.strongest` unset, setting `cost.prices` with no row for that model,
path class `docs/runs/evals/` for each product that no accepted record scores) and
`ready: <n> products, adapter, gitleaks, strongest <model>, prices`; `all` runs the same checks first and stops before the yes and any
session. `all --if-changed` prints `unchanged: the record of <date> holds kit <sha7>; no run` and exits 0 when a record already names
this kit's version and sha; a proposed record of today on another kit is replaced and an accepted one refused (path class
`docs/runs/evals/`). After the medians `all` prints the spread of each slice whose runs differ, the largest spread per layer of the
last accepted record and one `Gate: <SHIP|REVIEW|HOLD> <date> <reasons>` line; `accept:` follows on SHIP and REVIEW, `re-run:` on
HOLD; an incomplete product prints `Gate: REVIEW <date> (incomplete: <product> at <stage>)`.

    python3 scripts/agk/eval_record.py write --runs DIR [--date YYYY-MM-DD]
    python3 scripts/agk/eval_record.py accept <date> --said FILE --at <UTC time> [--by LOGIN]
    python3 scripts/agk/eval_record.py accept <date> --comment ID [--by LOGIN]

Two kit-only commands of SPEC-0077 rule 10 (brief #2043, ADR-0847), never run by CI or a check. `write` turns the run records under
`DIR` into `docs/runs/evals/<date>.md` (`- Status: proposed`): the kit and the rubric's hash, `tolerance`, one table row per product and
layer with the three runs and the median (an incomplete run shown with its stage, never 0), the cost per accepted feature priced as
`median` prices it, and
`- Regressions:` naming each median below the last accepted record's by more than `tolerance`; it never overwrites. Before them it
writes `- Gate:` (HOLD on a regression, naming its three runs, spread and `in all three runs` or `mixed runs: re-run with --fresh`;
REVIEW on missing evidence: the first record, a baseline on another rubric, an incomplete product, an `unknown` cost or objective
figure; else SHIP) and `- Consistency:` (pass@3 and pass^3 of each product's acceptance ids), brief #2346. `accept` sets
`- Status: accepted` only on the person's plain yes in `--said` (in team mode a `spec_approvers` login as `--by`) and records one
`Setup` entry; any other reply changes no file, and a record with a regression is never accepted. Where `evals/rubric.toml` is on the
base, a release pull request needs an accepted record dated on or after the last release, and a `curated` pack an accepted record
named in its `evals`; the scorecard prints one `evals:` note.
`accept --comment ID` (brief #2347, ADR-0971) reads the one comment `ID` with one GET instead of `--said`: its first line must be
`Accept: eval-record <date> <head>` naming the date and the checkout's `HEAD`, and the words and time are those of its
`Owner said (<time>): "<words>"` line. In solo mode it counts only as the solo steward's post of the person's chat yes
(`reviewers.chat_yes`, so not under `[steward] approvals = "github"`); in team mode only when posted by the `spec_approvers` login
that `--by` names, from their own account. Then it runs as `--said` does and the `- Accepted:` line ends `(comment <ID>)`. An
unreadable comment, another date or head, or a line that is not a yes changes no file, naming `--comment`, the setting or the rule;
`[personal]` (`forge = "files"`) is refused naming `[personal]`, where the person accepts with `--said`.

### A scheduled evaluation

The steward asks for the record (brief #2347, ADR-0971): on an open pull request titled `Eval record <date>:` whose record reads
`- Gate: SHIP` it runs `steward_owner.py ask --target pr:<n>` at once with one plain sentence and the line
`Accept: eval-record <date> <the 40-character head>`, and on the owner's plain yes `approve` posts it (solo, the chat chosen),
prints it to paste (`[steward] approvals = "github"`, an `agent_apps` session) or refuses it in team mode, where a
`spec_approvers` login pastes it from their own account. The sentence is plain: "The <day> evaluation shows no score fell on
either product; accept it so the release can go? I recommend yes." On `- Gate: REVIEW` the owner list names each reason and asks
the owner to accept with the exception or re-run; on `- Gate: HOLD` it names each regression's product, layer, score and runs and
the gate's `re-run` step (`--fresh` for mixed runs). Only the newest record pull request is asked; an older one is named for the
owner to close, and a newer ask closes an older one. When a release waits on `eval_gate` and no record pull request is open, the
list asks the owner to start their evaluation task now; an accepted record not yet merged names the merge as the owner's step.
`line_form` refuses the line on a tree without `evals/rubric.toml`, so a project using AGK is unaffected. The steward never runs
`accept`, never merges and never fires a task.

The owner's own scheduled task runs the evaluation and the acceptance. The owner creates it, sets its time and its words file; the
kit creates no scheduled task and changes no workflow, and the task never runs in CI. Fire it nightly and on the owner's "run now",
with this text:

    Fetch the default branch and stop if `python3 scripts/agk/doctor.py --paused --ref origin/main` prints `agk paused`.
    If an open pull request titled `Eval record <date>:` has a comment whose first line is `Accept: eval-record <date> <head>`
    naming its head: check that head out, run `python3 scripts/agk/eval_record.py accept <date> --comment <id>`, commit only
    `docs/runs/evals/<date>.md`, push the pull request's branch and stop.
    Otherwise run `python3 scripts/agk/eval_run.py preflight --adapter <command> --out <a folder outside the kit>`, and on
    `ready:` run `python3 scripts/agk/eval_run.py all --adapter <command> --said <the owner's words file>
    --at <when the owner wrote them> --out <the same folder> --if-changed`. On a written record push a branch holding only
    `docs/runs/evals/<date>.md` and open one pull request titled `Eval record <date>: <gate>`.
    Never accept on your own words and never merge.

The owner merges the record's pull request. The words file is the owner's own words in the owner's own task, kept with its time as
`--at` and printed in each run's `said_at`; stopping the task withdraws it (`Q-1208b-2`). The proven place is the owner's own
machine with a local scheduled task; a cloud scheduled task needs gitleaks, the adapter on `PATH` with model access and a session
that lives through about five hours of runs, and stays `(verify)` until one firing's `preflight` reads `ready` and its record is
written (`Q-1208b-1`); `--resume` keeps complete runs across firings.

## Design screenshots and comparison

    python3 scripts/agk/design.py screenshots --version v<n> [--root DIR]
    python3 scripts/agk/design.py review [--version v<n> --score <0-18>|not-run] [--root DIR]
    python3 scripts/agk/design_compare.py --version v<n> --screens "<screen>/<state>, ..." [--root DIR]

Two kit-only commands of SPEC-0037 rules 8 and 11 (brief #461, ADR-0350), never run by CI. `design.py screenshots --version`
opens each `<screen>--<state>.html` page of a prototype version from the files, offline, at each breakpoint of the standard
(360, 600, 900, 1200 and 1440 px) in light and dark, with a headless browser found on PATH, and writes one screenshot of each
into the version's `screenshots/` folder and `screenshots/reflow.json`, one entry per page, breakpoint and mode (which `check_design.py` reads), `ok` or
`sideways` (the page is wider than the viewport). Without a browser it prints `design: no headless browser found; reflow not run`,
writes every entry as `not run` and succeeds. `screenshots/` is written only by this command and is outside the signed-off
digest. `--folder FOLDER` still takes the four pictures of an old mockup folder.

For `[delivery] work_type` `mobile` and `web-app` it also writes the review shots (brief #2282, ADR-0947): `index.html` and
each page at 390 by 844 (and 1280 for a web app), screen only, in light and dark, as `screenshots/review-*.png`, and
`screenshots/review.json`; with no browser, or with `render = false` in `[design]`, each entry reads `not run`.
`design.py review --version v<n> --score <n>` records a fresh reviewer's score against `kit/templates/design-review.md` as
the version's README line `reviewed: <n>/18` (`--score not-run` writes `reviewed: not run`; a line of 12 written before is
read scaled to 18), refused for a signed-off version; with or without it, the command prints the next step: `revise: write v<n+1> ...` below 13 of 18, at most three
rounds, else `show v<n>: ...`. The review is advice, never a check failure and never a sign-off.

`design_compare.py` is the builder's step before a UI build is marked ready: for each screen and state of the brief's `Screens:`
line (`<screen>/*` is every state, a bare `*` every page of the version) it runs the project's `render` command with
`AGK_DESIGN_SCREEN`, `AGK_DESIGN_STATE` and `AGK_DESIGN_OUT` set, reads `<out>/<screen>--<state>.html` and compares it with
the frozen page: the structure (landmarks, heading outline, controls with their labels, link texts in order; the prototype's
state bar, demo bar and runtime are left out), the standard's tokens it uses, and, with a browser, the share of differing
pixels at each breakpoint and mode. It prints `<screen>/<state> match` or `<screen>/<state> drift: structure, tokens, pixels`
(the kinds found), ending `; pixels: not run` without a browser, and exits 0 on drift; the conductor judges each drift. It
exits 1 only on a usage error, an unset or failing `render`, a bad `pixel_tolerance`, a version without a `design` row in
`docs/design/signoffs.md` or a screen the version lacks, naming the setting or the rule.

Every browser call of these commands, and of `design.py screenshots --folder`, runs offline: no host is resolved and no
proxy is used (`--no-proxy-server`), whatever proxy the machine has. The one exception is the shot of an imported page
(`--version i<n>`), which goes through the comparison's own files server on 127.0.0.1, the only address the offline rule
lets through; a shot of a page that server never served is refused, `rule 11: the headless browser did not open the
imported page through the files server`, whatever `pixel_tolerance`. A page whose external references `external.txt`
lists ends its line `; external: <n> not loaded (docs/design/imported/i<n>/external.txt)`; no URL is printed (brief
#1828, ADR-0762).

A found browser that fails is refused with the call's own rule and one fixed clause after `; `: `the browser could not
start its sandbox (see ...)`, `the browser does not start its sandbox as root (see ...)`, `the browser did not finish within
120 seconds`, `the browser could not be started` or `the browser failed (its own message: AGK_DESIGN_BROWSER_LOG=1)`; exit
1, never `not run`, which is only for a missing browser. The clause holds none of the browser's text. With
`AGK_DESIGN_BROWSER_LOG=1` (that exact value) a refused call also prints the last 20 lines of the browser's standard error to
standard error, each starting `browser: `, the home folder written `~`; nothing of it is written to a file, and a passing
call prints none of it. A sandbox cannot start on Linux kernels that restrict unprivileged user namespaces through AppArmor
(Ubuntu 23.10 and later by default), when running as root, as cloud and container sessions do, and in containers without
user namespaces. Without turning it off, run as a normal user, use a browser whose package brings its AppArmor profile
(verify per distribution), or have the machine's administrator add a profile as Chromium's AppArmor note describes. The kit
picks the first of `chromium`, `chromium-browser`, `google-chrome`, `google-chrome-stable` and `chrome` on PATH, so a
`chromium` that cannot start its sandbox is chosen before a working `google-chrome`. The kit never adds `--no-sandbox`: the
sandbox confines the renderer that runs a page's HTML, CSS and script, the imported pages are a customer's content that may
hold script, and the offline flags stop the network, not local reads; without it a renderer flaw reached by such a page runs
with the full rights of the account (the repository, the `gh` login, keys, the session's environment), and as root with the
whole machine's. A person who turns it off on their own machine, with a browser wrapper of their own, takes that risk (brief
#1876, ADR-0779).

The `[design]` table of `agk.toml` (off when absent): `ui_paths`, the globs of the project's UI files (a brief whose
`Touches:` meets one needs a `Screens:` line); `render`, the project's command that writes the built
page of a screen and state into `AGK_DESIGN_OUT`; and `pixel_tolerance`, the share of a screenshot's pixels that may differ
before pixels are reported as drift (0.01 by default; it only reports, never fails); and `brand_step` (true by default), whether
`design.py brand` runs the brand step (brief #2296).

## Plan intake

    python3 scripts/agk/plan_intake.py validate --proposals FILE [--root DIR]
    python3 scripts/agk/plan_intake.py states [--root DIR]
    python3 scripts/agk/plan_intake.py render --proposals FILE [--again] [--root DIR]
    python3 scripts/agk/plan_intake.py publish --comments FILE --head SHA [--numbers FILE] [--root DIR]

Validates the plan's proposals file: `validate` prints `ok proposals` or one line per problem naming the rule and the item's
`key` or `id`, never its text; `states` prints the inventory's `yes` states that no design source covers. Every command runs
the data guard over each source first and stops with exit 2 when the guard is not installed. It reads files only, with no
network and no model. `validate` and `states` write nothing. See SPEC-0043 rules 3 to 6. `render` validates first, prints
the conflicts and the open questions, and writes once, as new files only, the scope, the milestones, the proposed
requirements, one Draft spec per feature area and one brief per brief under `docs/plan/` (rule 7). `publish` exits 2 without
`Approve: plan <--head>` by an account of `spec_approvers` in the saved comments, and prints one `gh api` command per
milestone and per brief, briefs in dependency order, each withheld until `--numbers` names its milestone and its
dependences; it runs none (rules 8 and 25). Questions of one kind about one feature area are one question for business, a
cross-reference gap is a `Note:` of its requirement, and `validate` warns above `[plan] max_questions` (60 by default).
`render --again` rewrites only the files the last render wrote whose bytes are unchanged since (the digests in
`docs/plan/render-digests.json`), creates new ones and names each edited file it leaves (ADR-0520). Once nothing is withheld its last line ends `; next: /agk:board --yes`.

    python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/board.py" [--title TEXT] [--owner LOGIN] [--project N] [--yes]
        [--template OWNER/NUMBER]

`/agk:board` (the plugin's copy, run with your own `gh` and its `project` scope) makes the plan's GitHub Project board and
keeps it in step (ADR-0506). Without `--yes` it prints the steps and changes nothing. With `--yes` it creates the board
once (`<repository> plan`, under the repository's owner) and prints `board = <n>` for you to add under `[plan]` of
`agk.toml` and commit. With `--template OWNER/NUMBER` (or `[plan] board_template = "<owner>/<number>"`) that first run
copies your template board with its views and columns instead (ADR-0507); without one it prints the three views to make
once. Every run links the repository, adds the `Size`, `Expected hours`, `Persona`, `Requirement`, `Screens` and
`Sign-off` fields when missing and adds each open `agk-brief` issue not yet on the board with its size, the high end of
its hours, its `Persona:`, `Advances:` and `Screens:` lines and `Sign-off` Pending. It never removes or edits an item
already there (a field the run added to the board is filled on it once), and ends `ok board: <a> added, <b> already
there`. A missing scope prints
`gh auth refresh -s project` (exit 2); in a cloud session it prints one `board: needs a machine ...` line and exits 0.

    python3 scripts/agk/design_import.py source --version i<n> --slug <slug> [--root DIR]
    python3 scripts/agk/design_import.py source --version v<n> --slug <slug> [--root DIR]
    python3 scripts/agk/plan_sources.py vision|architecture|parts|data-model [--root DIR]
    python3 scripts/agk/parts_record.py draft --proposal FILE [--root DIR] [--today YYYY-MM-DD]
    python3 scripts/agk/check_plan.py [--root DIR] [--trace] [--facts FILE] [--numbers FILE]

`design_import.py source` writes once `docs/sources/<slug>-prototype-i<n>.md`, a `Kind: design` source with one
`## <screen>/<state>` heading per mapped row of an imported version and the page's visible text under it (SPEC-0043 rule
2a); it refuses a version whose import or map check fails and an existing file. With `--version v<n>` it writes
`docs/sources/<slug>-prototype-v<n>.md` from a kit version, one heading per page `<screen>--<state>.html`, and refuses a
version that is not signed off with the digest its folder has now (brief #1216, ADR-0515). The `source` and `components`
writers live in the installed `scripts/agk/design_source.py`, which `design_import.py` runs (brief #2457).
`plan_sources.py vision`
writes once `docs/sources/vision.md` (`Kind: charter`) from `constitution/vision.md` and the Accepted charter ADR, and
`plan_sources.py architecture` writes once `docs/sources/architecture.md` (`Kind: other`) from the Accepted stack ADR,
each text unchanged; each refuses an ADR that is not Accepted, a missing file and an existing target. `plan_sources.py
parts` writes once `docs/sources/parts.md` (`Kind: other`) from `docs/parts.md`, refusing a record whose last `Confirmed
by:` is missing or `none yet`. `plan_sources.py data-model` writes once `docs/sources/data-model.md` (`Kind: other`) from
`docs/data-model.md`, refusing a record whose last `Approved by the person:` line holds no yes (SPEC-0075 rule 5, brief
#2677, ADR-1086). `parts_record.py draft` writes `docs/parts.md` once from `config/forms/parts.md` and the
steward's TOML proposal (outside `docs/`): one section per runtime of the Accepted stack record, one row per need citing a
`REQ-…` or `engineering`, `stdlib` with no version, `catalogue: none` with no stack catalogue, and the first candidate
that meets the floor (the licence list, `[parts]` `max_age_months` and `advisories`, neither deprecated nor archived);
it records `Setup: parts: drafted ...` and prints `question: <sentence>` for a paid licence, a licence off the list, an
outside service that costs money or sends data out, and a need with no healthy part. It refuses, exit 1 naming the rule
and the key, never a value, a health value with no recorded research yes and any proposal out of form (SPEC-0076 rules
3, 6 and 7, brief #2070, ADR-0860). `check_plan.py` is a governance check: the
source headers and design links (rules 1 and 2), the plan's checks (rule 10) and the coverage line `ok plan: <a> of <b> ...`
(rule 11); `--trace` first prints the matrix from source location to requirement, spec rule, brief, pull request and test
(rule 9). The whole path, with a recorded walk, is in `docs/guides/planning.md`.

## Brief study

    python3 scripts/agk/brief_study.py FILE --root DIR [--open-briefs FILE]

A kit brief shows its study before it is filed (brief #1800, ADR-0752). `brief_study.py` prints the earlier record its
writer must read: the ADRs and specs that name a code path of `Touches:` or a `Wiring:` file or function, the proposed
amendments under `docs/runs/` that name one and are not yet in their spec, and the open briefs of the plan's read cache
(or the saved list) whose `Touches:` meet this one's. `check_brief.py --root` then reads the brief's `Impact:` block
(`Speed:`, `Quality:`, `GitHub:`, `Cost:`, `Tests:`), `Wiring:`, `Prior:` and `Class:` lines and warns
(`warning: study: ...`) for each one missing or wrong, for each open brief the study finds that `Prior:` leaves out,
and for the strong Accepted ADRs it leaves out (brief #1819, ADR-0758): a hit is `strong` when a full code path or a
`Wiring:` `<module>.<function>` stands in the ADR's header or `## Decision` section, and only the first
`[flow] brief_prior_warnings` of them (a whole number, 10 when unset; any other value is refused naming the setting),
ranked by the strong terms they name and then the newer number, are warned, with one line counting the rest.
`brief_study.py` still prints every candidate, each line ending `strong` or `weak`. The study lines' warnings become
failures for a brief filed on or after `[flow] brief_study_fails_from` (brief #1815, ADR-0757): a TOML date or a
`"YYYY-MM-DD"` string, UTC; unset, they only warn; any other value is refused naming the setting. A brief is judged by
its issue's `created_at`, else by today's UTC date, so a brief filed before the day stays warned. A new or adopted
project's `agk.toml` sets the day to its install day (`init` and `adopt` render it into a live `[flow]` table; brief
#2170, ADR-0897); a project installed earlier sets none until it adds the line, and a sidecar sets none. From the day
`session.py plan` lists such a brief `MALFORMED` and `session.py next` skips it. A `Priority: 0` brief, the router's
red-branch brief among them, is held to `Class:` and `Prior:` only. The kit sets its own day; no project template sets
one. Files only.
In the kit (where `kit/agk-kit.mk` is; brief #2052, ADR-0850) a brief also has one line `Existing:` before its Answers
line: `Existing:` alone with items `- ...`, each naming a `<path>:<line>` of a file in the tree and holding `not enough:
<reason>`, or `Existing: none: <text>` with a backquoted `grep`, `git grep`, `rg` or `brief_study.py` command and a
`<n> match(es)` count. It is held as the other study lines are (warned before the day, failed from it, not held for
`Priority: 0`, the placeholder warned only). The study also searches the code for the scripts (`<name>.py`), functions
(`<module>.<name>`, `<name>(`) and settings (`[<table>] <key>`, `<table>.<key>`) that the `Sentence:`, the Answers and the
code paths of `Touches:` name, under `scripts/` and `.claude/hooks/`, and warns `study: Existing leaves out
<path>:<line>, which defines <term>` for at most 10 that the line leaves out, with one line counting the rest; the
command prints each as `code <path>:<line>: <term>`. A project's brief (no `kit/agk-kit.mk`; brief #2065, ADR-0857) is
held to the same line, failing only from the project's own `[flow] brief_study_fails_from` (its install day, ADR-0897); an
item may name a kit command in backquotes without a line. Its search reads the project's source (`project_lint_paths`,
else the tracked source files less docs, tests, vendored and kit folders, at most 2000), the kit's scripts, this guide,
the packs in use and the root build files' dependencies (`docs/parts.md` when present), warning `defines`, `declares`
or `documents`; a layer it cannot read prints one `not run ...` line naming the setting.
A fix brief (brief #2095, ADR-0870: a `Fix type:`, `Root cause:` or `Root-cause:` line, or a `Priority: 0` that is not
the router's pair `Advances: none`, `Priority: 0`) has one `Fix type: root|patch|redesign` and one `Root cause: <cause>:
<why>; before: <refs or none: <search>>; removed by: <design>`, the cause lower-case words joined by `-` (at most 60);
a `patch` has one `Root-cause: #n`, a `root` or `redesign` none, a `redesign` a `Priority:`. From the open briefs (the
plan cache or `--open-briefs`) a `root` or `redesign` of an open redesign brief's cause fails naming that `#n`, and a
`patch` whose `#n` is no open redesign brief of its cause fails; with no cache one warning `study: root causes not
read (no plan cache)`. The command prints each open cause as `cause <key> #n`. Held as the other study lines.
Every writer of a brief runs that same check, `check_brief.brief_result` (brief #1813, ADR-0756): `plan_intake.py
publish` in both modes, the steward's filing, fixing and triage, and the conductor's guard. `plan_intake.py render`
writes the study lines with the placeholder `(verify) for the person to state`, which warns on any day and never fails.
The same check reads the root's `[testing]` table (rule 4c, brief #1856, ADR-0774): when `Touches:` does not name
`agk.toml`, a new kit script (`scripts/agk/*.py`, one level) that no `[[testing.map]]` entry or `always_full` covers, and
a body line that names an added test with `whole_tests` or `whole test`, warn and, from `[flow] brief_study_fails_from`,
fail (`warning: rule 4c: ...`); an added test beside an answer `**The class stays closed.**`, a test outside the map entry
of a code path `Touches:` names, and, in a project, a new file of a folder its curated map covers file by file only warn.
With `[testing] map_dir` set, a `Touches:` or `Adds:` entry naming a file of that folder (a glob of it or the folder)
stands for `agk.toml` in the map rules, whose messages then add `or a file of testing.map_dir`; a whole test still needs
`agk.toml` (brief #2452, ADR-1012).
A `Reserved:` line whose path classes leave out a named `agk.toml` warns as rule 4b. A `Touches:` entry naming a file
of the root's `config/spec-paths.txt` (one line `<path> SPEC-<nnnn> rules <list>`, a glob entry matching it; brief #2143,
ADR-0887) asks each listed rule of that Approved spec in its `Spec fit:` line: `spec fit: <path> is governed by
SPEC-<nnnn> rule <r>` warns, and fails from `[flow] brief_study_fails_from`; a malformed line, or one naming a rule the
spec lacks, is refused naming its line number (exit 2); no file is an empty list. A line `[<table glob>] SPEC-<nnnn>
rule <n> keys <k>, ...` (brief #2198, ADR-0911) reads each backquoted `` `[<table>] <key>` `` of the Answers whose table the
glob matches: a key it does not list is `spec fit: a setting the Answers add is not a key SPEC-<nnnn> rule <n> lists`,
warned then failed as above, unless that spec's `Spec fit:` line changes the rule by amendment; a `keys` line with no
key, or a second one for a table glob, is refused naming its line number. Keys in prose are not read.

## Plan names

    python3 scripts/agk/plan_names.py next --base PATH [--root DIR] [--issues FILE] [--pulls FILE]
    python3 scripts/agk/plan_names.py batch FILE [--root DIR] [--issues FILE] [--pulls FILE]
    python3 scripts/agk/plan_names.py impact PATH [--root DIR] [--issues FILE] [--pulls FILE]

One owner per new path (brief #1425, ADR-0598). `next` prints the base when no file of the default branch, no open brief's
`Adds:` or `Touches:` and no open pull request's added file holds it, else the base with `-2`, `-3` and so on; paths are
compared ignoring case, `./`, a trailing `/` and backslashes. Name a new folder `<feature>-m<milestone>-<part>`
(`access-control-m7-api`). `batch` names one base per line of FILE in one pass, so a batch never clashes with itself.
`impact` lists every open brief and pull request that names a path and who renames it: the steward edits a brief not yet
taken, a taken one gets a fix list. `--issues` and `--pulls` read saved lists (`[{"number", "brief", "added"}]` for pull
requests) instead of one listing each. The brief check with `--root DIR [--open-briefs FILE] [--number N]` refuses an `Adds:`
entry another open brief or pull request holds, naming it and a free name, and `session.py plan` prints
`CLASH: #a and #b both add <path>; rename in the one not taken (#n, free: <name>)` and starts neither until one is renamed.

## Plan ceremony

    python3 scripts/agk/plan_ceremony.py planning|daily|review|retro --facts FILE [--plan DIR] [--today YYYY-MM-DD] [--weeks N] [--stalls FILE] [--matches FILE]

Prints the text of one ceremony of the plan's iteration of `[plan] iteration_days` working days, numbered from the
baseline's date: `planning` the open briefs up to the measured capacity with the forecast, `daily` at most ten lines of
what finished, runs and is blocked (with a saved `stalls.py --json` output), `review` each touched milestone's evidence,
design version and `Demo:` screens with their `Design match:` lines (a saved JSON file), and `retro` measured facts with
at most three candidate briefs. It posts nothing, files nothing and runs no other program. See SPEC-0043 rules 23 and 24.

## Plan estimate

    python3 scripts/agk/plan_estimate.py --facts FILE [--plan DIR] [--today YYYY-MM-DD] [--weeks N]

Estimates each milestone of `docs/plan/milestones.md` from facts made with `facts.py --weeks N` for the same `N` (12 by
default, 4 to 52): the hours and finish dates as P50 and P85 of a seeded simulation over the project's merged pull
requests and its weekly throughput of closed briefs, each followed by its `inputs:` line, or `uncalibrated` with the
reason and the briefs' declared ranges while the history is below `[plan] calibration_min` (10). It reads files only,
with no network and no model, and writes nothing. See SPEC-0043 rules 12 to 16.

## Plan status

    python3 scripts/agk/plan_status.py --facts FILE [--plan DIR] [--today YYYY-MM-DD] [--weeks N] [--json | --base IN --into OUT]

Prints, for each milestone of `docs/plan/milestones.md`, its briefs done and open, the hours spent against the P50 and
P85 of `plan_estimate.py`, the forecast finish, the target, the status (`late`, `unknown`, `at risk` or `on track`), the
trend of the P85 finish since the start of the report's week and at most three measured causes; then the plan or scope
changes that wait for the person. `--json` prints the same as data, and `--base IN --into OUT` writes a copy of the
report's facts `IN` with that data as the key `plan`, from which the weekly report lists the milestones at risk or late
and what waits for you. An input it cannot read prints `unknown`. Files only, no network. See SPEC-0043 rules 17 to 19.

## Upgrade

    python3 scripts/agk/upgrade.py TARGET [--dry-run] [--write-adr [--date D]]

Run from the kit checkout or the plugin root (not installed into targets). Brings an init or adopt target from the kit
version in its `agk.toml` to this kit: a file that equals the kit's copy is skipped, a file that is an old released copy is
replaced, a new file is created; a file the user edited stops the whole run and nothing is written; a file removed from
the kit is reported, never deleted. `kit/hashes.json` (a committed generated file, regenerated by
`python3 scripts/agk/kit_hashes.py --write`) says what each file was at each version. User-owned files are never
rewritten; changed templates and new `agk.toml` keys are printed; only the `version` line of `agk.toml` is set, last. It
prints the target's protected classes and an ADR skeleton for the upgrade pull request; with `--write-adr` it writes that
ADR itself, `docs/adr/<next>-upgrade-agk-to-<version>.md` with every section `check_adrs.py` requires, the protected
classes it changed and `Status: Proposed`, keeps one already titled for the version, and writes none when nothing
changed (ADR-0521). An install stamped only in
`pyproject.toml [tool.agk]` (kits 0.1.0 and 0.2.0) is upgraded through that stamp: `agk.toml` is created last and `pyproject.toml` is
never written. From kit 0.28.0 the kit's own tests are not installed in a project: an upgrade from an earlier kit deletes the
unmodified files of `tests/kit/` and keeps one you edited, reporting it as `removed-in-kit (modified, kept)`; that file tests the kit
and cannot run without the kit's fixtures, so delete it in your own change. The kit's `.gitignore` lines sit
between `# >>> agk` and `# <<< agk`: add your own ignore lines outside that block, and the upgrade and the doctor compare and
replace only the block and report your lines once as `project lines kept: n`; an older `.gitignore` without the markers, the kit's
lines followed by yours, gets the block on the next upgrade (ADR-0164). After a written upgrade it ends with one line
`opt-in: <setting>: <summary>` for each setting of each entry of the kit's `CHANGELOG.md` between your old version and
the new one that ends with the marker `(opt-in: <setting>)` or `(opt-in: <setting>, <setting>)`: a feature that stays off
until you set that setting in `agk.toml` (a change that needs an ADR). An entry that starts `<version> added ` speaks for
that earlier release and is listed when your upgrade crosses it, so an upgrade from 0.58.0 or older also lists the opt-in
settings of 0.59.0 (ADR-0193). With no such entry it prints nothing more; a dry run lists none, and the listing writes
nothing (ADR-0181). See `docs/specs/0008-upgrade.md` and ADR-0018.

## Rehearsal proof

    python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/rehearsal.py" check [--root KIT_ROOT]
    python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/rehearsal.py" record --installed FILE --clean FILE [--root KIT_ROOT]
    python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/rehearsal_accept.py" <YYYY-MM-DD> --said FILE --at <UTC time> [--by LOGIN] [--root KIT_ROOT]

Kit-only, run from the plugin. Checks the rehearsal record (`### Rehearsal record`) in SPEC-0071's proof: an `installed` and a `clean` run of the
same five briefs, each with its dates and four figures (lead time per brief, tokens per merged pull request, first-review
pass rate, failed checks). It fails, naming the figure and never a value, when one is missing or the clean run is worse
by more than 10%. `upgrade.py --clean-repo` refuses without `--rehearsal` until the check passes and the record's
`Accepted:` line carries the maintainers' date. `check` reads one file, writes nothing, no network (ADR-0617). `record`
writes the table from two run summaries (JSON: `dates`, `briefs` and the four figures by name), refusing a missing
figure or other briefs and never writing the acceptance; `rehearsal_accept.py` writes `Accepted: <date> by the maintainers` and one
`Setup` entry only on the person's plain yes to a record `check` passes (in team mode a `spec_approvers` login). The
runbook is `docs/runs/clean-rehearsal.md` (ADR-0936).

## Experimental: reviewer agent

Experimental, advisory and never a gate: the reviewer is not counted as review and human review stays required. In
the shadow reviews it caught 0 of 5 human findings, 3 recorded and 2 held-out (`docs/runs/shadow-review-4.md`).
It is not installed by default: `agk init` and `agk adopt` do not write `.claude/agents/reviewer.md`,
`scripts/agk/review_context.py`, `scripts/agk/check_review_report.py` or their tests. To opt in, set
`experimental_reviewer = true` in `agk.toml` and run `agk upgrade` (or `/agk:upgrade`); `agk doctor` then checks those files
too. This repository keeps its own copies for the experiment.

    python3 scripts/agk/review_context.py [--base REF] --body PR_BODY.md > review-context.md
    # ask the `reviewer` subagent (.claude/agents/reviewer.md) to review review-context.md, save its answer
    python3 scripts/agk/check_review_report.py --axes --context review-context.md --report report.md

The reviewer reads one pull request against its stated intent and the repository's Approved text, and returns a
verdict (`cleared`, `fix list`, `rejected`) with cited findings. It is read-only (`Read`, `Grep`, `Glob`), advises
and never approves or merges; the context and the report are local files and are never committed. The optional
`agk.toml` keys `review_diff_cap` (default 4000) and `review_other_cap` (default 1500) set the line caps of the
context. The context holds the full current text of every changed file and the operating rules of `CLAUDE.md`,
so a rule next to a change is visible. Its last section, `Standards`, holds the product's own `docs/standards.md`, or
else the chosen stack's `config/standards.toml` entries, or `none yet`; the report lists `Standards:` findings, which
cite a heading or key of it, apart from `Spec:` findings (ADR-0991). `--axes` refuses a report missing either heading;
leave it out for an older reviewer that writes one list. See `docs/specs/0003-reviewer-agent.md`, ADR-0011 and `docs/runs/shadow-review-template.md`.

## The kit resolver

    python3 scripts/agk/kit_root.py [--form | governance]

Where the kit's scripts are for the project of the working directory (SPEC-0071 rules 2 and 3, ADR-0611). It prints the
folder: the project's own `scripts/agk/`, or the plugin's in a clean project (`[kit] layout = "plugin"` in `agk.toml`).
`--form` prints the command prefix the session prompts call `<kit>`: `scripts/agk` or `"${CLAUDE_PLUGIN_ROOT}/scripts/agk"`,
or the plugin's folder itself, quoted, when that variable is unset.
`governance` runs the gate: `make -f agk.mk agk-governance` as today, or in a clean project the same checks from the
plugin against the project, stopping at the first that fails; `prepush.py` and `evidence.py` find the gate through it.
With no plugin root, or another `layout`, it refuses naming the setting (exit 1). The clean layout is not offered yet.

## Plugin

The workflow commands are also a Claude Code plugin; this repository is its marketplace. The repository works without it
(`make governance`, the stop hook, the workflows and the `reviewer` subagent need no plugin).

    claude plugin marketplace add gbvraju/agk
    claude plugin install agk@agk

| Command | What it runs | Writes |
| --- | --- | --- |
| `/agk:init` | `scripts/agk/init.py` | new files in the repository |
| `/agk:adopt` | `scripts/agk/adopt.py` | owned files and marked blocks |
| `/agk:doctor` | `scripts/agk/doctor.py --kit-root` the plugin | nothing (a report) |
| `/agk:upgrade` | `scripts/agk/upgrade.py` | vendored files |
| `/agk:uninstall` | `scripts/agk/uninstall.py` (a dry run; `--write` after you say yes) | one new branch: the kit's unchanged files deleted and its own lines removed, or `paused = true` with `--pause`; nothing committed |
| `/agk:ruleset` | `scripts/agk/ruleset.py plan`, then the `gh api` commands it prints, after you say yes | the default branch's ruleset and two repository settings (add-only) |
| `/agk:start` | `scripts/agk/playbook.py start-ids`, `check-start` | `constitution/vision.md` and a project charter ADR (a copy of `kit/templates/charter-adr.md`) on a new branch |
| `/agk:vision` | `scripts/agk/playbook.py start-ids`, `scripts/agk/engines.py vision-write`, `questions`, `vision-check`, `playbook.py check-start` | `constitution/vision.md` (the owner's idea unchanged as its first section) and a project charter ADR (a copy of `kit/templates/charter-adr.md`) on a new branch |
| `/agk:stack` | `scripts/agk/engines.py stack-ids`, `stack-write`, `stack-check`, `stack-files` | one Proposed ADR of stack options on a new branch |
| `/agk:design` | `scripts/agk/design.py write`, `screenshots`, `scripts/agk/check_design.py` | `docs/design/theme.md` (when absent) and a mockup folder with `index.html` and `README.md` on a new branch |
| `/agk:launch` | `scripts/agk/session.py plan`, `scripts/agk/launch.py prompts` | nothing in the repository (after you say yes, one session per planned slot is started through an adapter, or its prompt is printed) |
| `/agk:review-pass` | `scripts/agk/session.py review-queue`, the conductor's protocol, `gh api`, then `scripts/agk/session.py plan --json` and `scripts/agk/launch.py prompts` | one `Verdict:` comment per pull request that needs one (never two on one head), from a conductor session; at the end it prints the plan, and starts the planned sessions through the project's adapter only with `[flow] auto_start = true` |
| `/agk:confirm` | `gh api` (GET), the conductor's protocol | nothing (solo mode: prints the one `Confirmed:` comment for the person to post; a session never posts it) |
| `/agk:spec` | `scripts/agk/new_spec.py`, `scripts/agk/intake.py` | a Draft spec, or a requirement proposal with its ADR draft, or (from one sentence) a requirement, a Draft spec and an ADR stub |
| `/agk:architect` | `scripts/agk/playbook.py architect` | nothing (prints how to start `claude --agent architect`) |
| `/agk:issue` | the issue templates and your own `gh issue create`, after asking | one GitHub issue |
| `/agk:brief` | `scripts/agk/new_spec.py` | one brief |
| `/agk:review` | `review_context.py`, the project's `reviewer` subagent, `check_review_report.py` | local files, never committed |
| `/agk:board` | `scripts/agk/board.py` (a dry run; `--yes` after you say yes), your own `gh project` | the plan's GitHub Project board: copied once from your template board (or created), linked, its fields, and each open brief issue added with its size, hours, persona, requirement, screens and Sign-off Pending (add-only, ADR-0506, ADR-0507) |
| `/agk:scope-lock` | `scripts/agk/check_plan.py` | `docs/plan/scope-lock.md`, the plan's scope lock in plain business words (each milestone's screens, dates and hours, go-live, after go-live, not included, decisions, questions with their dates, risks); it prints the text of a scope lock issue and creates no issue (ADR-0518) |
| `/agk:accept` | `scripts/agk/check_acceptance.py draft`, then the check | `docs/acceptance/<slug>.md`, a problem's acceptance record against its discovery goals, at `- Status: proposed`; the owner's `Approve: acceptance` line is asked by the steward and never posted by the session (ADR-1005) |
| `/agk:workflow-apply` | `scripts/agk/workflow_apply.py --pr <n>` (a dry run; `--yes --head <sha>` of that dry run after you say yes) | the pull request's branch: each `.agk/workflow-proposals/<name>.yml` moved to `.github/workflows/<name>.yml` in one commit, pushed (never forced, never to the default branch), and one `Answer:` comment (ADR-0505) |

No command merges, and none commits or pushes but `/agk:workflow-apply`, which, only after you say yes, commits a builder's proposed workflow file to its pull request's branch and pushes that branch with your own credentials (`/agk:ruleset` and `/agk:issue` write to GitHub only after you say yes, and `/agk:review-pass` writes only `Verdict:` comments, from a conductor session), and none sets a spec `Approved` or an ADR `Accepted`. `/agk:review` is advisory.
GitHub issues are intake only: decisions, requirements, specs and ADRs live in the repository, and an issue decides
nothing (`.github/ISSUE_TEMPLATE/`; a pull request may link one with an optional `Issue: #nnn` line).

To let a team enable the plugin, `agk init` and `agk adopt` print two entries for `.claude/settings.json`
(`extraKnownMarketplaces` and `enabledPlugins`); they merge nothing. What to know before you rely on it:

- A project-scope plugin loads only after the user accepts the workspace trust dialog for the folder, and each
  collaborator installs it on their own machine.
- A cloud session does not add the marketplaces a repository lists under `extraKnownMarketplaces`, so the plugin is
  absent there; the repository's checks do not depend on it.
- A plugin runs with the user's privileges. This one ships no hook, server, monitor or `bin/`, and its scripts are the
  ones in this repository.
- An agent that edits `.claude/settings.json` could point `extraKnownMarketplaces` at another source; the file is a
  protected path class and `permissions.deny` refuses its edit (brief #2551, ADR-1037).
- Each command may ask for approval once per session. Releases are tags `vX.Y.Z`; a third-party marketplace does not
  auto-update by default, so an installed version changes only when the user updates.

See `docs/specs/0005-distribution.md`, ADR-0019 and `docs/runs/spec-0005-verify-facts.md`.

## Developing the kit

This section is for a developer of the kit repository itself; a project that only installs the kit does not need it.
In strict mode (the default of `agk.toml`) a kit build pull request bumps the three versions (`agk.toml`,
`kit/manifest.json` and the plugin) and regenerates `kit/hashes.json`, as before.

In flow mode (`pr_mode = "flow"`, which this repository uses) a kit build pull request does not bump:

1. Leave the three versions as they are and add one file `changelog.d/<slug>.md` (the pull request number or the branch
   slug, `[a-z0-9-]+`) holding one line, `- <one-line change>`, with no pull request number. The build does not edit
   `CHANGELOG.md`; the shape is `kit/templates/changelog.md`. A fragment is required exactly when a file the installer
   writes changes, and a check fails a build that adds none or more than one. A change that a project switches on by a
   setting ends its line with one marker, `- <one-line change> (opt-in: <setting>)` (a key of `agk.toml`, or `table.key`;
   for a table, its name; several settings are separated by `, `, each once); the release keeps it, and `upgrade.py` lists
   it to each project that upgrades past it, one line per setting. The summary it shows is the change up to its first
   `: `. A line that starts `<version> added ` speaks for that earlier release and is listed to an upgrade that crosses it.
2. The build does not edit `kit/hashes.json` either: the table is a function of the history and the tree, and the release
   regenerates it, so the check of the table leaves the row of the current version to the release.
3. A build never collides with another on `CHANGELOG.md` or `kit/hashes.json`, because it does not touch them; each
   fragment is a file of its own.

One release pull request bumps for all the builds. A session opens it on the maintainers' word. It runs
`python3 scripts/agk/changelog_fragments.py gather --version <new version>`, which moves the lines under `## Unreleased` and
the line of every fragment (as `- #<n> <one-line change>`, `<n>` read from the commit that added it, in pull request
order) under `## <new version> (<date>)` of `CHANGELOG.md` and deletes the fragments. It also runs
`python3 scripts/agk/changelog_fragments.py accept --comments <file>`, which sets to `Accepted` the one Status line of each
ADR that `check_adrs.py --pending` lists (brief #1706), so no session edits a Status line by hand; it then raises the three versions
(together, to one greater number) and regenerates the table with `python3 scripts/agk/kit_hashes.py --write`. The pull
request changes only `CHANGELOG.md`, the deleted fragments, the three versions and `kit/hashes.json`.
`scripts/agk/check_release.py` fails a release pull request that changes any other file, leaves a fragment or does not move a
line unchanged; the maintainers merge it and tag it. Tag only the merge commit of a release pull request. In this repository the workflow `agk-tag.yml` (not installed in a project, because its script is kit-only) runs `scripts/agk/check_tag.py` on every pushed tag `v*`: it fails the job, and opens or updates the issue `The tag <tag> is not a release` (a plain issue labelled `agk-release`, for a person, not a brief), when the tagged commit is not a release (no section of the tag in `CHANGELOG.md`, a fragment left, a file that states another version, or a table that does not match). It deletes and moves no tag and makes no release: the fix is to delete the tag and its release by hand and to tag the merge commit.

## Existing scanners

Project-wide scanners (bandit, flake8, pylint, mypy) that read the whole tree also read the kit's code. The kit's
subprocess calls carry justified `# nosec` comments and its type findings are fixed, so what remains for bandit is
the bare `assert` of the kit's tests (rule B101). Init and adopt print the exclusions below after a run and write
none of them (ADR-0010, `docs/runs/scanner-fix.md`):

```
Scanner exclusions (print only; the kit writes none of this). The kit's code under scripts/agk and
.claude/hooks is the kit's, not yours. If a scanner you run reads the whole tree, exclude those paths in your own
configuration:
  bandit:  bandit -r . -x ./scripts/agk,./.claude/hooks
  flake8:  flake8 --extend-exclude scripts/agk,.claude/hooks
  pylint:  [tool.pylint.main] ignore-paths = ['^scripts/agk/.*$'] and ignore = ['.claude']
  mypy:    [tool.mypy] exclude = ['^scripts/agk/', '^\.claude/hooks/']
```

## The licence and its grant

AGK is under the AGK Proprietary Licence (`LicenseRef-AGK-Proprietary`, ADR-0596): `LICENSE` in the kit, copied into
every project as `LICENSE-AGK`; the project's own `LICENSE` is never written. Every kit file carries a three-part
header after any line that must come first (a `#!` line, an encoding line, front matter): the `SPDX-FileCopyrightText`
line, the `SPDX-License-Identifier` line and the notice, as `#` comments or as one `<!-- -->` block. Files that cannot
hold a comment (JSON), the files under `.github/` and the document templates are covered by the annotation of
`REUSE.toml`, which `LICENSE-AGK` repeats. `scripts/agk/check_licence_notice.py` fails on a kit file with neither,
naming its path class; `make governance` and the governance workflow run it; `python3 scripts/agk/check_licence_notice.py --write` adds the
missing headers. `rules.py budget` does not count the header.

A project names its written grant in `agk.toml`:

```toml
[licence]
grant = "G-2026-001"
repository = "example/app"
valid_until = 2027-06-30
```

`doctor.py` warns, and never blocks, when the table is missing, when `repository` is not the `origin` remote, and after
`valid_until`, when it names the uninstall step (`/agk:uninstall`). It reads no network and no licence server.

### The release repository

Customers install AGK from a second, private release repository, never from the development repository, so they never
see its history, briefs or decisions (ADR-0627). Each release is one plugin snapshot of the tag, holding only the paths of
`snapshot` in the tag's `kit/manifest.json` and `LICENSE` and `LICENSE-AGK`. The list holds no `tests/kit/`: nothing reads
the kit's tests from the plugin, and its own repository runs them (ADR-0780). The release repository holds one commit `Release vX.Y.Z` per
release on top of the last. Its name is `[release] repository` in `agk.toml`.

    python3 scripts/agk/plugin_snapshot.py build --tag vX.Y.Z --out DIR
    python3 scripts/agk/plugin_snapshot.py publish --tag vX.Y.Z --dir DIR
    python3 scripts/agk/plugin_snapshot.py verify --tag vX.Y.Z --clone DIR

`build` writes the snapshot from `git archive` of the tag with its own `marketplace.json` (one plugin, `"source": "."`,
the tag's version) and prints its digest; two builds of one tag give one digest. It fails, naming the path class and
writing nothing, on a kit file (as `check_licence_notice.py` defines them) without the licence header (the other files,
such as the kit-only lists of `config/`, carry none and are covered by the two licence files), on a `--tag` that is not a tag or a tag
without the `snapshot` list, on a secret or personal-data shape (`guard.scan_text`) and when
`kit_hashes.py --check` fails at the tag; `kit/hashes.json` keeps every release row. `publish` only prints the owner's
commands: commit, tag and push to the release repository, and grant or revoke one person's read access. After the push
the owner clones the release repository at the tag and runs `verify`, which fails naming the first path that differs.
A session never creates the repository, pushes, tags or grants access.

A customer installs a release with their own GitHub sign-in (Claude Code reads a private marketplace with the person's
git credentials (verify)):

    gh auth login
    gh auth setup-git
    /plugin marketplace add <owner>/<release repository>#vX.Y.Z
    /plugin install agk@agk

The owner grants and revokes one person's read access:

    gh api --method PUT repos/<owner>/<release repository>/collaborators/<login> -f permission=pull
    gh api --method DELETE repos/<owner>/<release repository>/collaborators/<login>

A revoked person keeps the copy already on their machine; the licence and the written grant cover that copy, and
revoking stops only new releases. Every mode (hosted, local, personal) installs the plugin from the release repository;
CI mode still installs the kit files into the project (SPEC-0071 rule 5), and the development repository keeps its own
marketplace for the maintainers.

Licence: proprietary, all rights reserved (see LICENSE).
