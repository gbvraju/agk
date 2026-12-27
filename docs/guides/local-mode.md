<!--
SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
SPDX-License-Identifier: LicenseRef-AGK-Proprietary
AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
-->
# Local mode: keep working when GitHub Actions is blocked

Local mode is how a project keeps building when its GitHub Actions jobs cannot run, and how it comes back. Every check still
runs, on a machine you control instead of on GitHub, and every merge is recorded in one place. Follow the steps as written; the
point of this page is that nobody has to invent the process under pressure (brief #322, ADR-0182).

Read it once before you need it. In a pilot the team found each step by hand over several hours, and a person nearly pasted a
command into the wrong window.

## When to use it

Use local mode only when GitHub refuses to start the jobs, never because a check is red:

- **Minutes exhausted.** A private repository has a monthly allowance of Actions minutes. When it runs out, every job is refused,
  the router's job included.
- **Billing blocked.** A failed payment or a spending limit of zero stops every job with a message that recent account payments
  have failed or that the spending limit needs to be increased.
- **An outage.** GitHub's status page reports that Actions is down or degraded for more than an hour.

Signs: the checks of a new head never start (no run appears on the Actions tab for it), or every job fails at once with the
refusal message that recent account payments have failed or that the spending limit needs to be increased, before any step
runs. A billing block shows as red jobs carrying that message, not as missing checks. A builder says so in one line of its
`Report:` ("checks refused: Actions is blocked"), never as a red check of its own change. If a job starts, runs its steps and
fails, you are not in local mode: read the failing job's log.

Heads pushed before the workflows were disabled keep those red refusals. Once the workflows are off, each builder must push a new
head (an empty commit is enough) so that its checks show as never reported rather than red.

## Enter local mode

A person with admin on the repository does this once, in a terminal on their own machine with a logged-in `gh`.

1. **Disable the workflows**, so that nothing queues and nothing is billed when Actions returns. With the kit, one command
   lists every active workflow, the kit's and the project's, and the call that disables each; it is a dry run and changes
   nothing until you add `--write`, which disables the workflows, prints one line per workflow (a refused call is reported, with
   the call to run by hand, and the rest are still made) and then opens the record issue of step 2 (`recorded: Local mode
   since <today>`), unless one is open or a workflow is still active; the dry run prints that call too (brief #2216):

       python3 scripts/agk/local_mode.py enter
       python3 scripts/agk/local_mode.py enter --write

   It needs a token that may change workflows (Actions write is enough), so the person runs it in their own terminal:
   `--write` refuses to run inside an agent session, and the kit's settings deny it to a session. When every workflow is
   already off by hand, `enter` takes the day of the earliest as the start, opens the record issue of step 2 in the form
   `leave` reads (`--write`, only when none is open) and prints the exact `leave --since` command to keep. For a person without the
   kit, disable each workflow with one command (`gh workflow disable` takes the file name):

       gh workflow disable agk-brief.yml
       gh workflow disable agk-route.yml
       gh workflow disable governance.yml
       gh workflow disable proof.yml
       gh workflow disable drift-audit.yml
       gh workflow disable merger.yml
       gh workflow disable metrics.yml
       gh workflow disable product-report.yml

   `enter` also sets the repository variable `AGK_ACTIONS` to
   `off` (printed in the dry run, made with `--write`), so that a job that starts anyway skips itself. Disable the project's own workflows the same way, by their file names under `.github/workflows/`. `gh workflow list --all`
   shows each one and its state. Where `gh workflow` is not available, the REST form is
   `gh api --method PUT repos/{owner}/{repo}/actions/workflows/<file>/disable` (and `/enable` to leave).

2. **Open the record issue**, the one place where every merge in local mode is written down. `enter --write` of step 1
   opens it; without the kit, or when that call was refused, open it by hand:

       gh api --method POST repos/{owner}/{repo}/issues -f title="Local mode since $(date -u +%F)" \
         -f body="Actions is blocked: <minutes exhausted | billing blocked | outage>. One comment per merge: Local merge: #<n> <head sha> <evidence>."

   `gh api` fills `{owner}/{repo}` from the checkout. Keep exactly one such issue open; the conductor and the builders find it
   by its title.

3. **Unfreeze the labels** (only with a kit before brief #1212; from it on `route.py --all` relabels them, see What is
   lost). The router's `agk:ci-running` label stays on every pull request that had it when Actions stopped,
   and `review-queue` skips such a pull request as "checks running". Remove it from each open pull request that carries it, one
   line per pull request:

       gh pr edit <n> --remove-label agk:ci-running

4. **The merge rule.** The ruleset of the default branch requires the `governance` check, which no longer reports. Merging
   while the check is missing is the admin's call, made pull request by pull request on the local evidence below: no session
   ever changes the ruleset, merges or bypasses it.

## What a builder runs before asking for review

A builder runs the governance checks and its own proof on its head, on its own machine, and records what ran in a file
instead of pasting output into the pull request body. Several sessions on one machine take turns through one lock, so two
heavy runs never compete for the same memory and disk: each heavy step, governance included, runs under `python3 scripts/agk/lock.py run --name heavy --session <id> -- <command...>`, which waits
its turn, runs the command without a shell and releases the lock when it ends, also when it fails or is interrupted. Each line
stands alone, so the lines can be run one by one, as an agent runs them. In a
clean project (`[kit] layout = "plugin"`) the governance line is `AGK_BASE="$base" python3 <plugin>/scripts/agk/kit_root.py governance` (`<plugin>` the plugin's folder), which runs
the same checks from the plugin; these are the lines of an installed project:

    base=$(git merge-base HEAD origin/main)
    python3 scripts/agk/lock.py run --name heavy --session <id> -- make governance AGK_BASE="$base"
    python3 scripts/agk/lock.py run --name heavy --session <id> -- make test
    python3 scripts/agk/lock.py run --name heavy --session <id> -- python3 scripts/agk/proof.py --base "$base" --head HEAD
    python3 scripts/agk/check_pr_body.py --draft false body.md
    python3 scripts/agk/lock.py run --name heavy --session <id> -- python3 scripts/agk/prepush.py --body body.md --record

A pull request that carries an `accepted` acceptance record new or changed against the base passes the owner's yes to the
governance run: save the pull request's comments with `gh api --paginate --slurp --method GET repos/<owner>/<repo>/issues/<n>/comments > pr-comments.json`
and add `--pr-comments pr-comments.json` to the `prepush.py` line, which sets `AGK_PR_COMMENTS` for its governance run
only (brief #2426, ADR-1004). An accepted record unchanged at the base needs no comments.

The last line is the record the conductor checks. `prepush.py --record` (brief #374) runs the body check, lint,
governance, the secret scan and the selected tests, in that order, and writes one JSON record of what ran: the head and
base, whether the work tree was clean, and each step's command, exit code and a digest of its output, never the output
itself. With no FILE after `--record` the record goes to one fixed place (brief #1269, ADR-0536):
`<git common dir>/agk-evidence/<40-hex head>.json`, in the folder `git rev-parse --git-common-dir` names, which every worktree
of the clone shares, so every session on the machine can read it and the conductor finds it from the head alone. It is never
tracked and never makes the tree dirty. A session on the same machine as the conductor runs `--record` with no FILE: the
conductor's guard reads only that shared folder (`evidence.py check --head <sha>`) or a record in its own scratch folder, and
prepush prints one line when a FILE lands anywhere else (brief #1329, ADR-0564). A session on another machine also runs
`--record` with no FILE: in local mode prepush stores the record, unchanged, as a git note of the head under
`refs/notes/agk-evidence` (the secret guard reads it first), and the session pushes with
`python3 scripts/agk/evidence.py push --branch <branch>`, which sends that ref with the branch (brief #1447, ADR-0605). When
the conductor's folder has no record of the head, `evidence.py check --head <sha>` fetches that ref from `origin` and checks the
note exactly as a record file: the note is evidence to re-check, never a pass. When another machine pushed notes meanwhile, `push`
says to run it again. If a ruleset refuses the notes ref (a cloud session may push only its own branch, so it is refused
there every time), `push` says so naming the setting and the next step: `python3 scripts/agk/evidence.py post --pr <n> --head <sha>`
posts the shared record of that head on the pull request as one comment, its first line `Evidence record: <head> <sha256>`
and the record's bytes in one fenced `json` block (brief #2329, ADR-0963); the builder's `Report:` names that comment's id.
The conductor's `evidence.py check --head <sha> --pr <n>` reads the newest such comment of the pull request's author (or an
`agent_apps` app) for exactly that head whose digest holds, and checks it exactly as a record file: evidence to re-check,
never a pass. `post` posts nothing outside `execution = "local"` or in personal mode.

That comment is what makes a head ready in local mode (brief #2456, ADR-1013). With `execution = "local"` and no
`[personal]` table, `prepush.py` records by default (a run without `--record` is `--record auto`) and prints
`after the push: python3 scripts/agk/evidence.py post --pr <n> --head <head>`. The router, the review queue and the
builder's stop hook read readiness one way, `route.ready_record`: a ready `Report:` on a head with no trusted
`Evidence record:` comment for it is labelled `agk:build`, is skipped by `session.py review-queue` with
`no evidence record for this head (the builder posts it)`, and the stop hook blocks the builder's stop once asking
for the post. The `Evidence:` line in a report is a pointer, not the proof. Only where neither the note nor a
comment can be made, the last fallback is the copy by hand: pass a FILE (`--record <record file>`), kept outside the
repository (a record inside it makes the tree dirty), and copy it into the conductor's scratch folder or the shared folder
before the conductor runs `evidence.py check "<file>" --head <sha>`, the two places its guard reads. A path is always quoted: a temp folder with a space (a Windows user folder) splits an unquoted one, which the guard refuses (brief #2288). Run it on a clean
tree: a record of a dirty tree is reported as such.

In PowerShell write `$base = git merge-base HEAD origin/main` and `python` where `python3` is not on the path; the `lock.py`
lines are the same (in an installed project `make governance AGK_BASE=$base` gives the base to the checks as an environment variable on every platform). While another session holds the lock, `lock.py` prints one line at once and then one a
minute, `lock heavy: waiting; held by <session> (pid <n>, host <name>) for <m> min`; `--timeout <seconds>` gives up with exit 3.
The lock is a folder `agk-lock-heavy` in the user's temp folder (or `lock_dir` in `agk.toml`), outside every repository, so it is
never committed and is shared by all of the machine's projects. A lock left by a session that died is cleared by the next run,
with a line saying so: when its process no longer runs on this machine. A holder that still runs here is never cleared, whatever
its age and also after the machine slept; a lock of another host is cleared only when its heartbeat, written about once a minute,
is older than `lock_stale_minutes` (120 by default, ADR-0295). `python3 scripts/agk/lock.py status --name heavy` prints the holder or `free` and changes nothing. `make test` runs the
kit's checks and the project's own tests (`project_tests` in `agk.toml`); `body.md` is a copy of the pull request body. The
secret scan of the governance workflow is not part of the governance gate (`make governance` in an installed project): `prepush.py` runs the same scanner over the branch's
commits, and fails, naming the tool and the version the workflow pins, when the scanner is not installed (ADR-0306): install
it first, since a scan is never skipped in any mode. `doctor.py` prints whether the scanner is installed and at which version.

On Windows with `core.autocrlf` set to `true`, git rewrites the project's own files to CRLF line endings on checkout and an
edit commits them back changed; the kit keeps LF only for its own files. `doctor.py` then prints
`line endings: this machine rewrites LF to CRLF; add "* text=auto eol=lf" to .gitattributes (setting: core.autocrlf)`.
Add that line to the project's `.gitattributes` yourself, outside the kit's lines; the kit never changes it (brief #1360). The Node and
Python format steps judge content and keep each file's own line end unless the project sets one (prettier's `endOfLine`,
`.editorconfig`'s `end_of_line`, ruff's `line-ending`), so a CRLF checkout gives the result CI gives; a `test_dirs` entry
may be written with back slashes or `./` (`tests\`, `.\tests`) and is read as `tests` (brief #1839, ADR-0769).

On Windows the check before a merge reads the committed bytes (brief #1540, ADR-0648): every temporary checkout the kit
makes (the guarded merge's check, the heavy-queue jobs, proof, batch, the evidence check and the release checks) is added
with `-c core.autocrlf=false -c core.eol=lf`, so its tests see what CI on Linux sees, whatever the person's git
configuration says; the project's own `eol` attributes still win, in the check as in CI. Hashes taken from a checkout are
taken as committed, and the check's temporary folder carries the long name, never an 8.3 short one. In a clone of the kit's
own repository made before its `* text=auto eol=lf` line, `doctor.py` prints, on a clean tree only, the one command that
checks the files out again: `git rm --cached -r -q . && git reset --hard`.

Then add the `Evidence:` line that prepush printed to the pull request body, beside `Verified:`, and one line that names
the head it ran on:

    Evidence: prepush schema 1, head <sha12>, <n> steps ok, record <sha12 of the file> in the shared evidence folder
    Local evidence: <head sha> governance ok; tests <n> passed; proof <outcome>; pr body ok; secret scan <result>

with each figure copied verbatim from the output; the Evidence line ends `in the given file` when a FILE was passed, and
with no FILE prepush prints one more line naming `evidence.py check --head <sha12>`, the way to read it (brief #1360). A new push makes both lines stale: run again and replace them. Mark the pull
request ready only when they name the current head.

### The stop hook between turns

The stop hook runs at the end of every turn of a session, and in local mode it runs on this machine. It runs only the
governance checks that the session's own changes need (brief #1254, ADR-0531): it reads the changed files with local git (the
work tree and the branch's commits that are not on the default branch), runs nothing and lets the turn end at once when there
are none, runs the checks that read those files when every one is a documentation or configuration path that
`scripts/agk/governance_map.py` knows, and runs the whole `agk-governance` recipe of `agk.mk` for any other path. A check that
runs still keeps the turn going while it is red. Each run prints one line, `stop check: <n> checks for <m> changed files, <s> s`
or `stop check: no changes`. `[flow] stop_check` in `agk.toml` chooses the mode: `"changed"` (the default), `"full"` (every
check on every turn, as before) or `"off"` (none; refused when `review_mode` is `"solo"`, which has no other gate before a
push). The gates are unchanged: `prepush.py` before every push, CI's governance and the conductor's review still run every check.

## What the conductor checks instead of CI

Step 1 of the conductor's protocol (CI first) has nothing to read in local mode, so the conductor runs governance itself:

1. Run `python3 scripts/agk/session.py review-queue --all`. A pull request whose required checks never reported is listed with
   the reason `checks not reported`; one still labelled `agk:ci-running` shows as a skip line, and the person removes that label
   (see Enter local mode). That reason, and the one open record issue, is how the conductor knows it is in local mode. The
   exception to CI first holds only while the one local-mode record issue is open, and only for required checks that never
   reported on that head: a red check still blocks a clearing verdict.
2. Check the builder's record against the head with one command (brief #434):

       python3 scripts/agk/evidence.py check --head <sha> --pr <n> --body <file>

   `<file>` holds the pull request body, read with one GET and saved in the conductor's scratch folder: governance then reads
   its `Covered-by:` line as the builder's prepush did, so a covered protected change agrees (brief #1566, ADR-0656). The
   last line ends `body <sha12>`, or `body not given` without the option; a body that cannot be read is a difference.

   With no record file it reads the clone's shared record of that head, then the note of the head, then (with
   `--pr <n>`) the builder's `Evidence record:` comment on pull request `<n>`, and when there is none it exits 3 with
   `evidence: no record for this head in the shared evidence folder, the note or the pull request (option: --pr)`: ask
   the builder to run `prepush.py --record` on that head and `evidence.py post`. For a record file from another machine, run `check <record file> --head <sha>`.

   It reports `stale` when the record names another head, `dirty` when the builder's tree was not clean and `failed` when a
   recorded step failed; otherwise it adds a detached worktree of the head in a temporary folder, runs governance there with
   the record's base, rebuilds from the head the commands prepush runs (a recorded command that is not one of them is
   reported as `not what prepush runs` and never run), re-runs a sample of them (one by default, `--sample N` for more; the
   same head always gives the same sample) under the heavy-step lock, compares their exit codes with the record's and
   removes the worktree. A different
   output digest is a note, not a failure. It posts nothing and ends with one line to quote:
   `Evidence check: agrees|differs, head <sha12>, record <sha12>, governance <outcome>, <tests>, sample <k> of <m> same exit` (`<tests>`: `tests ran`, `tests whole only`, `docs only` or `tests skipped (<reason>)`; in local mode the guarded merge holds a head whose tests did not run, brief #2217), exit 0
   when the record agrees and 1 when it differs. Its `record` digest must equal the one in the builder's `Evidence:` line.
3. Read the builder's `Local evidence:` line. It must name the head the verdict names; a line for an older head is no evidence.
   On a head the conductor's light re-prove made (`conductor.py reprove --apply`, brief #1969, ADR-0818), that
   `Report:` carries the `Evidence:` line, `Local evidence: <head> Evidence check: agrees, ... (the conductor's light re-prove
   record)` and the record in a fenced `json` block, and its line stands for the builder's. A failed run posts
   `Local evidence: none (<step or reason>)` instead, exits 3 and the re-prove goes back to a builder.
4. Name in the verdict the local evidence it relied on, in one line:

       Local evidence: <head sha> Evidence check: agrees, ... (conductor's run); proof <outcome>, tests <n> passed (builder's line)

Without a record (a builder on a kit older than brief #374), re-run governance by hand as before: `git worktree add <scratch>
<sha>`, then `env -i PATH="$PATH" HOME=<scratch> AGK_BASE=<base sha> make -C <scratch> -f agk.mk agk-governance`, then
remove the worktree. Use the `-f agk.mk agk-governance` form: `agk.mk` is the kit's own file, present in every project set up
with init or adopt, while a project set up with adopt may have no Makefile with a `governance` target; the older
`make -C <scratch> governance` still works where the project's Makefile has that target (brief #1264).

A verdict in local mode that clears a head without that line clears nothing.

## The main folder stays on the default branch

Where several sessions share one clone, the main folder (the clone itself, not one of its worktrees) stays on the default
branch and is only pulled: the conductor and the planner read it. Every session, also one you open by hand, starts in its own
worktree: `git worktree add ../agk-<session> origin/<default branch>`, then open the session in that folder (brief #1301,
ADR-0551). In the main folder of such a clone (`execution = "local"`, a `[flow] launch_adapter`, or another `agk-*` worktree),
`session.py claim` and `next --take` are refused and `prepush.py` refuses a push except from the default branch; in personal
mode they only warn. When the main folder leaves the default branch or gains untracked files, the stop hook prints
`main folder: on <branch>, <n> untracked; switch back with git checkout <default branch>`, and `conductor.py sweep` and
`doctor.py` print `MAIN-FOLDER: on <branch>, <n> untracked`. The plan reads brief paths for its `Adds:` check from
`origin/<default branch>`, never from the main folder's working files.

## Tidying finished builders

Each builder session gets a worktree and a branch of its own, and they stay after the pull request merges; `git branch -d`
refuses a squash-merged branch, so removing them by hand is slow and risky. From the main clone, run:

    python3 scripts/agk/session.py tidy

It changes nothing: it prints `remove <path> <branch> #<pr> merged|closed` for each builder worktree or local branch whose pull
request is merged or closed, whose tip is that pull request's last head, with no uncommitted or untracked files and no ignored file
outside a cache folder, unchanged for an hour, not locked, not the current worktree or the main clone, and not named as running by
a lock or queue file of `lock.py`; every other item prints `kept: <reason>`. A builder branch is the `[tidy] branch_prefix` of
`agk.toml` followed by a number; `[tidy] min_idle_minutes` (60) and `[tidy] caches` set the rest. A failed read of GitHub keeps the item. Add `--apply` to remove exactly the listed candidates (`git worktree
remove` without `--force`, then `git branch -D` after the tip is checked again); remote branches are never deleted, and `--json`
prints the same as JSON. The conductor runs `tidy --apply` at its start and after each merge it makes; a builder never does.
`doctor.py` prints `tidy: <n> finished worktrees; run session.py tidy` when more than five have piled up.

## Running unattended

In local mode nothing in the cloud starts a session: the launcher tasks of the cloud need Actions and cloud sessions. So that a
night is not lost when a builder or the conductor dies of a crash or a memory hit while nobody is watching, one supervisor per
machine starts every session as a short job (SPEC-0064, ADR-0587, ADR-0589). Set it up on the machine that runs the sessions,
in this order. Each change to `agk.toml` is a protected change with an ADR in the same pull request.

1. **The adapter.** The kit installs two launch adapters, which a project then owns: `scripts/start-session-windows.ps1`
   (Windows; it needs PowerShell 7) and `scripts/start-session-local.sh` (Linux and macOS), each starting one session per call
   in its own worktree. Each runs its job headless in the background, with no terminal tab and no Windows Terminal needed,
   and writes the job's output to the worktree's `.agk-session.log` (brief #1388, ADR-0588). With `show_jobs = true` in the
   `[autopilot]` table of `agk.toml` (default false) a job also shows in a terminal tab that closes when it ends, its output
   still in the log. Each writes `<worktree>/.agk-session-exit` when its session ends. Try the one for the machine once by
   hand, as [the getting-started guide](getting-started.md) shows ("Automatic starts after a review pass"). Then set the
   command that starts one session as `adapter` in the `[autopilot]` table (step 2; the note after step 4 says more):

       echo hello | AGK_SESSION=builder-x bash scripts/start-session-local.sh

2. **The `[autopilot]` table.** In `agk.toml` set `adapter` (the command from step 1), `mode` (`off`, `assist` or `on`; `assist` starts reviews, the steward and the
   conductor, and a build only on your yes), `interval_minutes` (5 when unset) and `daily_budget` (a whole number of tokens;
   absent or `"off"` means no limit):

       [autopilot]
       mode = "on"
       interval_minutes = 5
       daily_budget = 2000000
       adapter = "bash scripts/start-session-local.sh"

3. **Turn it on.** Run `python3 scripts/agk/autopilot.py on` (`agk autopilot on`) once on the machine: it installs the
   supervisor's one scheduler entry (a crontab line, or on Windows the task `agk-autopilot`), checks the machine and prints the
   `[autopilot] mode` line to set by pull request. `agk autopilot off` removes the entry, and `agk status` shows the running
   jobs and what waits on you. `python3 scripts/agk/doctor.py` passes the setup when no replaced setting is still set.
4. **The capacity.** Set `builder_memory_gb` in the `[flow]` table to the memory one builder needs with its containers, so
   that the plan starts no more builders than the machine's free memory holds.

   **Older settings** (kept for one release). `auto_start` and `launch_adapter` in the `[flow]` table, the `[capacity]` table
   and the conductor's watchdog task (`python3 scripts/agk/conductor.py watchdog`) are read only while `[autopilot]` is
   absent; once it is set they are not read, and `doctor.py` fails `autopilot-settings` naming each one still set. Remove
   them in the pull request that sets `[autopilot]`.

   **The adapter setting.** The autopilot starts its jobs through `adapter` in the `[autopilot]` table (brief #1480,
   ADR-0628), the same command form as the older setting in the `[flow]` table, for example `adapter = "bash scripts/start-session-local.sh"`;
   `agk autopilot on` and `agk next` read it from there and nothing else. The older one is not read once `[autopilot]`
   is set (see the note above): remove it in the pull request that sets `adapter`.

   **The watchdog, the older way: the scripted pass** (brief #1310, ADR-0554): `watchdog --pass` keeps the conductor's model asleep while nothing
   changed. It takes or renews the lease under its name itself (another live holder, such as an interactive conductor with
   `/loop`, starts nothing), runs `session.py review-queue --fingerprint`, the plan and `conductor.py sweep` as scripts, and
   starts one conductor job through the adapter only when the fingerprint or the sweep's lines (without their ages) differ
   from those of the last job, the plan's `Start` line starts a brief, or no job ran for 24 hours; otherwise it prints
   `watchdog: nothing changed; no job started`. The job does one pass and ends, and leaves the lease to the script; a job
   that fails is tried again on the next pass, and while a job still runs (it renews the lease as it works) the pass
   starts no second one (`watchdog: job <name> still running; nothing started`). `watchdog --install --pass` prints the line that runs it every 10 minutes.
   The sessions the watchdog and `launch.py` start get the runtime's variable that turns its idle recaps off
   `(verify)`; your own session is untouched.

   **The watchdog keeps builders too** (brief #1355, ADR-0568). Each adapter writes `<worktree>/.agk-session-pid` (the
   session, its process id, the UTC start time and the brief) before the session's first turn, kept out of git as the exit
   file is. After its conductor checks, each pass reads every builder with that record and a live take, and prints
   `watchdog: builder <name> #<brief> ended|idle|live -> restarted|left|held (<reason>)`: an ended builder is restarted under
   its name with the resume prompt. A builder is idle only when every sign of work has been quiet for `[flow]
   idle_minutes` (60 by default, never below `silent_minutes`): it owes the next move and posted and pushed nothing, its
   runtime transcript was not written `(verify)`, no local commit and no file change in its worktree, no lock of
   `lock.py` with a fresh heartbeat, and two reads of its process tree 5 to 30 minutes apart (one per pass) show the
   same processes and the same CPU time; any one sign makes it live, so a heavy step of any length is never stopped,
   and until the two reads agree the line says `held (working)`. An idle one is
   stopped and restarted only when its worktree is clean and pushed, a parked one is never restarted, a handed-over one
   only on a verdict, correction or answer by a listed account (`verdict_authors` or `spec_approvers`) newer than its
   last hand-over (brief #2645, ADR-1075), one stopped `over cap` only on
   such an account's newer `Maintainer answer:` or a raised `Size:` of its brief, and never once its pull request is
   closed (brief #2650, ADR-1077), and a
   session is restarted at most once an hour; a held one is a `NEEDS-YOU:` line of the next sweep. A builder whose brief is
   closed is never restarted: the line says `left (brief closed)` and its record is removed. A take of an ended builder's
   name on another open brief, with no pull request and no sign of work, is released in the same pass
   (`watchdog: take of #<n> by <name> released: no builder works on it`), so that brief is ready again; a take younger
   than one pass and one whose builder waits for an answer are kept (brief #2634, ADR-1072). `launch.py` never
   starts a second session of a name whose process is still there. Install the scheduled task on the machine that runs
   the sessions, `python3 scripts/agk/conductor.py watchdog --install --pass`, and run the line it prints.

   **One conductor per machine** (brief #1409, ADR-0592). Before any conductor start (`watchdog`, `watchdog --pass`,
   `launch.py role --role conductor` and both adapters, for a job of kind `conductor`), the kit reads this machine's job
   records of kind `conductor` under any name and the process list (`ps`, on Windows `Get-CimInstance Win32_Process`) for
   a session started with `--agent conductor`. While one is alive nothing starts:
   `watchdog: conductor <name> is running on this machine; nothing started`. The lease stays the rule between machines.
   When the lease has lapsed beside a conductor the kit started, the pass reads it by the builders' signs of work: a
   working one is `left (working)`; an idle one is stopped and one starts in its place, at most once an hour. A conductor
   a person started is never stopped. When more than one already runs, the sweep and `agk status` print
   `NEEDS-YOU: <n> conductors on this machine: keep <lease holder>, close <names>; stop with: <command>`. No conductor and
   no builder restart starts below `[flow] min_free_memory_mb`; the next pass tries again. Only a verdict author's
   machine starts a conductor (brief #1449, ADR-0607): on any other login the pass prints `this login is not a verdict
   author; conductor not started, builders only` and runs builders only.
5. **A fresh reviewer at the gate** (brief #1248, ADR-0528). Set both `experimental_reviewer = true` (top level of
   `agk.toml`) and `reviewer_slots = 1` in the `[flow]` table, then run `/agk:upgrade` so that the `architect-review` agent
   is installed; `doctor.py` fails `reviewer-slots` when only the second is set. For each ready head the conductor then
   runs `python3 scripts/agk/conductor.py review --pr <n> --start`: it posts one `Review: r1 #<n> <head>` line on the
   conductor issue and starts one reviewer session through the same adapter (`AGK_SESSION=r1`, `AGK_ROLE=reviewer`,
   `AGK_AGENT=architect-review`), held back by `[flow] min_free_memory_mb` as builders are. That session reads only the
   bundle, posts the verdict, releases its slot and ends, so no reviewer stays in memory between heads. Meanwhile the
   conductor gives no verdict of its own; only when no reviewer verdict comes within `[flow] review_minutes` (15 by default)
   does it post one ending `(conductor fallback)`. With `reviewer_slots = 0`, the default, the conductor reviews as before.
6. **The model for each kind** (brief #1252, ADR-0530). `[models.names]` is the one setting that routes builders by kind:
   `launch.py` gives each builder the tier of its brief's kind (design and build on `strongest`, small and mechanical on
   `mid`; a stopped builder resumes one tier up) and hands the adapter that tier's name as `AGK_MODEL`, which both adapters
   pass to the session command as `--model`, with `--effort` beside it. Without the table every builder runs on the default model of
   the person's runtime whatever its kind. Write the project's own names in place of the placeholders:

       [models.names]
       strongest = "<the project's strongest model name>"
       mid = "<its mid model name>"

   Run the conductor itself on the strongest model, because it reviews. `python3 scripts/agk/doctor.py` warns
   `model names: ...` when the table is unset while the older start settings (see the note in step 4) are on; it does not read `[autopilot]`.

## Running the workforce in WSL 2

On Windows the sessions run faster and without the Windows-only failures (console encoding, CRLF line endings,
PowerShell lines) inside WSL 2, with the project on WSL's own disk; under `/mnt/c` file-heavy work is about ten times
slower, and `doctor.py` says so (brief #1376, ADR-0577). In the runtime on the Windows host run `/agk:wsl`: it shows a
plan of five lines or fewer, sets up WSL and the clone on your yes (each step skips what is done, so a stopped run
resumes), tells you when to do the GitHub and runtime sign-ins in your browser, and makes the one pull request that sets
`[autopilot] adapter` to `bash scripts/start-session-local.sh`, removing an old `[flow] launch_adapter` line (brief #2215, ADR-0916); it never merges. After you merge it, `/agk:wsl` again moves
the watchdog into WSL and disables (never deletes) the Windows task; with `[autopilot]` set on the default branch it
runs `agk autopilot on` inside WSL instead, which registers the one Windows task `agk-autopilot (WSL)` through
`schtasks.exe` to run whether or not you are signed in (Windows itself asks for your sign-in; declined, the task runs
only while you are signed in and `on` warns), and `off` removes that task only (brief #1448, ADR-0606). `/agk:wsl status` reports each part and
`/agk:wsl back` returns. Behind a company proxy a download fails until the company root certificate is given: the skill
asks for its file. Screenshots that `design_compare.py` compares are captured again once on Linux, where fonts differ.

A laptop can run a supervisor on both sides, so that one side failing never stops the queue (brief #2492, ADR-1027,
amendment 327). Set `adapter_windows` and `adapter_wsl` in the `[autopilot]` table, one adapter per side (never a
`.ps1` on the WSL side), and `primary = "wsl"` or `"windows"`, then run `agk autopilot on` on each side: each installs
its own task (`agk-autopilot` on Windows, `agk-autopilot (WSL)` from WSL) and leaves the other's on. Each pass writes a
heartbeat to `agk` in the Windows user's local application folder; the standby starts nothing while the primary passed
within three times `interval_minutes` (15 minutes at the default 5), takes over when it is quieter, and yields once the
primary passes again, never stopping a running job. One conductor and one session of a name run across both sides.
`daily_budget` counts both sides' spend of the day. `agk status` and the conductor's sweep print one `supervisor:`
line, for example `supervisor: wsl primary live (2 min); windows standby`. Since
`/agk:wsl` makes this table for you, `wsl.py status` reads both tasks on as expected once both adapters are set.

The container engine is a choice (brief #1379, ADR-0579): `/agk:wsl` reads the project's container files and scripts
and the engines on the machine, recommends one with its reason, and gives the chosen engine the same checks: its version
on Windows and in WSL, the volumes listed with export and import commands (nothing moved), one container and one compose
service started, and the Windows engine stopped after the move (never uninstalled) and started again by
`/agk:wsl back`. Two engines never share the ports. The engines it offers, with their licence and group notes, are in
the skill's own page, `skills/wsl/SKILL.md`.

## When work waits on the owner

Local mode uses the same three `[flow]` settings, labels and comments as CI mode. A pull request that waits on the owner
(a question for the maintainers, an `Owner needed:`, a spec approval or a merge only the owner may do) waits
`owner_wait_minutes` (30 by default; 0 parks at once), or not at all inside `owner_rest_hours` read at `owner_utc_offset`.
For example, `owner_rest_hours = "20:00-08:00"` and `owner_utc_offset = "+05:30"`. Then it is labelled `agk:parked`, its
builder hands over and moves on, and the parked pull request no longer takes a builder slot. When the owner answers, the
router's own run on that answer comment unparks it within seconds (a `Maintainer answer:`, an `Approve:` or a
`Correction:` or an `Answer:`), the supervisor's next pass unparks it when the
router could not, even while a conductor job still runs, and the next `conductor.py sweep` prints its `resume --pr <n>`
command, before new briefs. Every park and unpark reads the pull request again just before it writes, so an answer
posted at the moment of the park is never missed: the park is undone in the same step and no second answer is needed.
A park ends when the item it waited for is answered, whenever that answer was posted, and never on an answer to another
question. The owner's line must lead the comment: the router and the unpark read only its first line, so a
comment `Thanks` with `Maintainer answer: yes` on its second line starts nothing and unparks nothing (brief #1554).
Where the merger would stop at its gate anyway (`auto_merge` not `true`, or `execution = "local"`), the owner may set
the repository variable once with `gh variable set AGK_MERGER --body off` (verify the form): the merger's comment and
scheduled jobs then start no more, and `doctor.py`'s `merger-variable` line offers it; a session never runs it. A bad value is refused with a line naming the setting. In personal mode there are no pull requests, so nothing
is parked.

## Which edits need no prompt

A session's edit of a file inside its own worktree is approved by a hook, so an unattended builder never waits for an answer
nobody can give (brief #2551, ADR-1037). These still prompt, and a job nobody sits at is then refused: a file outside the
worktree, also through a link, and a file in `.git`. No session edits the two settings files that hold its permissions with
its edit tools, and a job's edit of the hook itself, `permission_answer.py`, is not approved: a person changes those. In a
project with the plugin installed, a job also runs the plugin's guards beside the project's copies. The guards are a second
line: what holds a change is the pull request, its checks and the verdict. A project's own extra `ask` entries are kept and
still prompt. Merges are unchanged.

## When a guard refuses a command

Every refusal by a hook (the data guard, the conductor's, the steward's and the architect's guard) is kept on the machine,
so it is not lost when the session closes (brief #1410, ADR-0593). Each one adds a line to `refusals.log` in the `agk`
folder of the clone's git folder, which is never tracked or posted: the time in UTC, the session, the role, the hook, the
reason and the refused command or path with every secret and personal value replaced by a label, cut at 500 characters. The
file rolls over at 1 MB and keeps one older file. When a guard fails inside itself, its line also names the kind of error
and the place in the hook, never a value, and the refusal says `see agk logs --refusals`.

The plugin's own hook keeps its refusals too, as hook `plugin hooks` (brief #2608, ADR-1059). Its guards of one call
share 9 seconds, one under the hook's registered 10, and a guard that is missing, crashes or runs out of that time is
refused by name, for example `plugin hooks: cannot-judge (conductor_guard.py timeout): ask the person to run it`; the
other causes are `hook input`, `setting agk.toml` and `setting plugin settings`. The conductor's guard never waits out a
GitHub rate limit inside the hook: it refuses at once with `the pull request cannot be read (rate limit)`, and the
conductor posts again after the reset.

- Read them with `agk logs --refusals` (`python3 scripts/agk/guard_logs.py --refusals`), from the project folder.
- `agk status` shows today's count by reason, for example `refusals today: 2 (cannot-judge (hook error) 2)`.
- A guard that refuses a command it should judge, such as a seed run against a throwaway database, is a defect of the kit.
  Report it with the redacted lines from `agk logs --refusals`, never with the raw command.

## Reporting a defect of the kit

A defect of the kit itself is reported in one form, kept apart from the project's own work (brief #1411, ADR-0594).
Draft it with `python3 scripts/agk/steward_owner.py defect --title "<one line>" --file <what should happen instead>`:
the draft adds the kit version, the operating system and shell, the reason codes and the newest redacted refusal lines,
and the outbound data guard checks it before anything is posted. With `--post`, on the owner's word, it becomes one issue
in this project labelled `agk-kit-defect`, never `agk-brief`, so the conductor never schedules it. The steward lists the
open ones with `python3 scripts/agk/steward_owner.py defects`. Nothing is sent to the kit's maintainers by itself: the
owner decides whether to pass a report on. In personal mode the draft is printed for the person and nothing is posted.

When a steward's `gh api` reads stop working in a session (after a `/doctor` or settings change, for example),
`python3 scripts/agk/steward_owner.py reads` names, once, the setting or permission mode that refuses them and the step
that restores them; usually that is restarting the steward session. The kit's `doctor.py` never changes a permission
mode.

## What is lost

Say it plainly to everyone working on the project:

- **Router labels from the local evidence.** The router's job does not run, so `python3 scripts/agk/route.py --all` is run
  once per review pass with a person's own `gh` (brief #1212, ADR-0513). The conductor runs it on each pass (brief #1263,
  ADR-0534); a person runs it only when no conductor is alive. While the one record
  issue is open, a required check that never reported on a head is read from the builder's newest `Report:` on that head: its
  `Evidence:` line naming the head counts as green, a `prepush: stopped at ...` or `failed: step ...` line in it as red
  (`agk:ci-red`), and no such line leaves the pull request with the builder (`agk:build`), never at `agk:ci-running`. A check
  that did report is read as before. `agk:merge-ready` also needs the verdict's `Local evidence:` and `Evidence check: agrees`
  for the head, as the guarded merge reads them. `session.py watch` then also ends on a label change, and step 3 of Enter
  local mode (the unfreeze) is no longer needed. So that the labels move, a builder puts the `Evidence:` line in its
  `Report:` as well as in the body.
- **No server-side proof.** Governance, the tests and proof ran on the builder's and the conductor's machines, not on a clean
  runner that nobody controls. Nothing GitHub records shows that they ran.
- **No scheduled runs.** The drift audit, the metrics and the weekly report do not run until local mode ends.
- **Every merge is the person's call.** The required check is missing, so a merge rests on the local evidence of the builder and
  the conductor. The person who merges posts one comment on the record issue: `Local merge: #<n> <head sha> <evidence>`.
  In solo mode with one person listed and `auto_merge = true`, the person never posts it: the conductor's `Auto merge:` line
  below takes its place, and the person's yes in the steward chat is the call (brief #2186, ADR-0908).

With `auto_merge = true`, the conductor merges a cleared pull request itself through the guarded command, which in local mode
needs the verdict's `Local evidence:` and `Evidence check: agrees` for the head and posts its `Auto merge:` line on this record
issue in place of `Local merge:`. [The auto-merge guide](auto-merge.md) says how to set it up, what each line means and how to stop it.

With `[flow] conductor_lapse_minutes` set (15 to 1440 minutes; absent is off), cleared work does not wait for the next conductor
run: once the conductor's lease on the plan issue has had no holder for that many minutes past its end, the merger's scheduled
sweep runs the same guarded command on each cleared head. Such a merge needs the verdict's `Local evidence:` with `Evidence check:
agrees` and every required check green on GitHub for that head, is never made while this record issue is open, and its
`Auto merge:` line ends `merged by the sweep after a conductor lapse`. A release or a protected class still waits for the owner's
`python3 scripts/agk/merge_cleared.py --pr <n> --owner`, which the sweep's `UNMERGED` line names (brief #1615, ADR-0684).
In solo mode with one person listed, the person may instead say yes in the steward chat: `steward_owner.py approve` posts
`Owner lift: #<n> <head sha>` with the person's `Owner said` quote and the `Asked` line naming that head, and the guarded command
then lifts the release or protected-class hold for that head alone and merges with `auto_merge = true`; a new head needs a new
yes, and with `auto_merge` off the owner's own command still merges it (brief #2186, ADR-0908).

## Leave local mode

When Actions runs again (minutes renewed, billing fixed, the outage over):

1. **Re-enable the workflows.** With the kit, one command takes the start of local mode from the day the record issue names
   (`Local mode since YYYY-MM-DD`), lists every workflow disabled by hand since then and the call that enables each, the pull
   requests merged on local evidence since then, and the state of the catch-up run; it is a dry run until you add `--write`,
   which reads the merges first and then makes the calls:

       python3 scripts/agk/local_mode.py leave
       python3 scripts/agk/local_mode.py leave --write

   Run `leave` again after the next merge to read the catch-up: one line per check of `required_checks` on the head of the
   default branch, `catch-up: not run yet` until one runs, then `catch-up: green`, or a red line that says to file a
   priority-0 brief naming the failing run and the merges. Without an open record issue, give the day local mode began as
   `--since YYYY-MM-DD`; without either, `leave` enables nothing and says the start is unknown. A workflow disabled before
   local mode (one a person turned off for good, or one GitHub disabled for inactivity) is named and left as it is. A read
   that does not answer is printed as `unknown`, never as 0, and the command exits 4. For a person without the kit, enable
   each workflow with one command, and the project's own the same way:

       gh workflow enable agk-brief.yml
       gh workflow enable agk-route.yml
       gh workflow enable governance.yml
       gh workflow enable proof.yml
       gh workflow enable drift-audit.yml
       gh workflow enable merger.yml
       gh workflow enable metrics.yml
       gh workflow enable product-report.yml

   With the kit, `leave` enables of the kit's workflows only those the `actions` setting keeps (all of them when it is
   unset) and sets `AGK_ACTIONS` back to the setting, or deletes it for `full`; see the next section.

2. **Let one pull request run green.** Push a new head to an open pull request (or open a small one) and wait until governance
   and proof both end green on GitHub. Its merge runs governance on the default branch again, which checks every commit merged
   in local mode.
3. **Close the record issue** with a last comment that names that pull request and its green run. From then on the normal
   rules apply again, and a verdict names CI, not local evidence.

If the first green run finds something a local run missed, file it as an issue and link it from the closed record issue.

## Which kit jobs run: the `actions` setting

The top-level setting `actions` in `agk.toml` says which of the kit's GitHub jobs a repository runs (ADR-0653,
SPEC-0032 rule 15), and the repository variable `AGK_ACTIONS` is what each kit job reads:

- `full` (also when unset): every kit workflow enabled, as before; the only value without `execution = "local"`.
- `events`: only `agk-route.yml` and `merger.yml` enabled, the router and the merger on comments; labels after a push
  wait for the conductor's `route.py --all`. Needs `execution = "local"`.
- `off`: no kit workflow enabled and no run created; the conductor's and the supervisor's passes do the rest. Needs
  `execution = "local"`, and is the only value a clean-layout project (`[kit] layout = "plugin"`) takes.

Under `events` and `off` the required checks never report, so the ruleset holds each merge until the owner changes it.
Personal mode installs no workflow and refuses the setting.

The order is always the same: first a pull request sets `actions` in `agk.toml` and merges; then a person with admin
runs the switch in their own terminal, which reads the value on the default branch:

    python3 scripts/agk/local_mode.py actions events
    python3 scripts/agk/local_mode.py actions events --write

The first line is a dry run: one line per kit workflow (`in step: <file>`, or the call that enables or disables it) and
the variable's call (`PATCH` when it exists, the `POST` that creates it, or for `full` the `DELETE`, since unset reads
`full`). `--write` makes the calls, one line each; a refused call is printed with the call to run by hand and the rest are
still made (exit 3). `--write` is refused while the value differs from `actions` on the default branch, naming the
setting, and refused inside an agent session: a session never runs it. The project's own workflows are never touched,
and an organisation variable of the same name is not touched either. The kit's own repository has one more kit
workflow, its tag check, which the switch counts with the others; by hand, step 1 and Leave step 1 there also take
`gh workflow disable agk-tag.yml` and `gh workflow enable agk-tag.yml`. After a switch back to `full`, push a new head to
each open pull request whose head never ran, so its checks run.

## A kit's own repository goes private

The kit's own repository set `execution = "local"` in `agk.toml` (brief #1471, ADR-0626), so it could be made private
without paying for Actions minutes and without dropping a check: the builder runs every gate on its head with
`python3 scripts/agk/prepush.py --record` (lint, governance, the secret scan, the selected tests and proof), the conductor
runs `python3 scripts/agk/evidence.py check --head <sha>` on the note that travels with the head, and the merge still needs
`Local evidence:` and `Evidence check: agrees` in the verdict. With that setting the main folder of a clone that several
sessions share counts as shared, so a builder there starts in its own worktree (`git worktree add ../agk-<session>
origin/main`); a cloud session's own clone is exempt (Q-1471-1 (a)). In a cloud session
without the secret scanner, `python3 scripts/agk/doctor.py` prints the one line the owner adds to the environment's setup script.

The switch-over is the owner's, in this order. Each step is printed for the owner and never run by a session:

1. Brief #1447 and brief #1471 are merged while Actions still runs, so both are proven in CI.
2. The owner first adds the one setup line that `python3 scripts/agk/doctor.py` prints for the secret scanner to each
   cloud environment's setup script, since `Secret-scan: deferred to CI` defers to a check that no longer runs; then the
   owner runs `python3 scripts/agk/local_mode.py enter --write`: it disables the workflows and opens the record issue.
3. The owner changes the ruleset's required checks so that a merge no longer waits for `proof` and `governance` from
   Actions; the guarded merge still requires the evidence lines.
4. The owner makes the repository private, after reading `python3 scripts/agk/minutes.py --line` and the plan costs of
   rulesets for a private repository.
5. The owner grants read access to each person allowed to install the plugin.
6. To return to hosted mode, `python3 scripts/agk/local_mode.py leave` and the reverse steps; nothing here deletes a
   workflow.

`python3 scripts/agk/doctor.py` warns with `local-mode-switch` until steps 2 and 3 are done: a workflow still active, no
open record issue, or the ruleset still requiring a check of `required_checks`. It names the setting, never a value.

The kit's own repository went back to hosted mode on brief #2508 (ADR-1028): it stayed public, and its loop runs in
cloud sessions, which keep no local record and need `python3 scripts/agk/cloud.py plan`, refused in local mode naming
`execution`. CI's `proof` and `governance` are its gate again, and its builders start by name (`builder_start = "start"`).
After that merge, `python3 scripts/agk/local_mode.py leave` (a dry run) shows nothing to enable. The steps above stay as
the way back to local mode, should the repository go private.
