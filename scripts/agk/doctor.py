# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""agk doctor (SPEC-0006): report what is misconfigured in a repository that agk governs.

Standard library only. Read-only: it reads local files and runs `git` only to read, and `gh api`
only with GET on seven paths of the repository, an eighth where the product report is installed,
two more with `builder_start = "assign"` (the assignments issue and its slot markers, ADR-0402)
and one more of the kit's own repository, its newest release (brief #320; `gh` holds the
credential; this script holds none). It writes nothing, and it never changes a session's
permission mode or a `.claude/settings*.json` file (brief #1411, ADR-0594): the runtime's own
`/doctor` is another command `(verify)`, and a steward that lost its reads after it restarts.
A check that could not read what it needs is `cannot-check` with a reason class, never `ok`.
Messages name a setting or a path class, never a value. Output is a text report or, with --json,
the same findings as one JSON object; the exit code is 0 only when every check is ok.
A paused project (`paused = true` in agk.toml, brief #348) is reported as the state `paused` alone,
exit 0, with no read of GitHub; `--paused [--ref REF]` prints only `agk paused` or `agk not paused`.
After a removal (brief #348 build (b), ADR-0203), a git work tree with no agk.toml and none of the
kit's files left is reported as `no kit installed`, exit 0; anything else without agk.toml is the
refusal of SPEC-0006 rule 13.
`actions-minutes` (brief #370, ADR-0215) prints the one line of `minutes.py --line`: it reads, also
with GET, the account's Actions billing only (brief #2011, ADR-0832: at most two calls with the
repository read, never the run history); a warning from the 50% level on, never a failure.
Brief #548 (ADR-0272): with more than five linked worktrees it reads, with one GET each, the pull
requests of their branches and prints `tidy: <n> finished worktrees; run session.py tidy` before
the summary when more than five are candidates of `session.py tidy`; it changes no exit code.
SPEC-0044 rule 7 (brief #583): `--record FILE` reads that one prepush record, and never searches for
another; when its `full` regression run took longer than `[testing] slow_suite_seconds` (600) while
`workers` is 1, it prints one information line naming `testing.workers` before the summary. A record
that cannot be read prints one line naming the option. Neither changes the exit code.
SPEC-0044 rules 9 and 10 (brief #997): beside it, for any record whose `full` run and `head` are
there, one line suggests `proof_timeout` as ceil(n * 1.5 / 60) * 60, the formula of prepush's
warning (ADR-0258); and when the configured `test_dirs` and `test_patterns` match no test file
while `tree_walk.FRONTEND_PATTERNS` match some outside the test walk's skipped folders, one line
names `test_dirs`. Both are information lines: they write nothing and change no exit code.
Brief #1154 (ADR-0490): when files that look like tests sit outside every `test_dirs` folder and
match no `test_patterns`, one information line names up to three of their topmost folders and the
fix.
Brief #632 (ADR-0306): one information line after the checks (before `tidy:` and the summary),
and the same text as `secret_scan` in `--json`, says whether gitleaks is on PATH and which version
`gitleaks version` prints (that one fixed argument list, no shell), naming the governance
workflow's pin when the version is another, or, when gitleaks is missing, that prepush fails until
it is installed and how. It changes no exit code.
SPEC-0046 rule 11 (build (f)): when `[testing]` sets one of the retired run-folder keys of ADR-0299
(`results_dir`, `keep_passed`, `keep_runs`), it prints `deprecated: testing.results_dir (ADR-0303)`
before the summary; the exit code is unchanged.
SPEC-0038 rule 5 (brief #650, ADR-0312): one line says which playbook applies, before the tidy,
test and deprecation lines: `work type: none (no playbook)` with no `[delivery] work_type`,
`work type: <work type> (playbook config/playbooks/<work type>.toml)`, or `FAIL work type:
<problem>`, naming the setting and never its value, which makes the exit code 1; the JSON report
carries it as `work_type`.
SPEC-0048 rule 12 (brief #691): after that line, one `skill: <name> present|absent` for each skill
the declared work type's playbook names, by the lookup of `[engines]` (`SKILL.md` exists, nothing
is read); the JSON report carries them as `skills`. An absent skill changes no exit code.
Brief #1757 (ADR-0735): after them, one `warn work type:` line when a discovery document names a
work type other than `pilot` and none is declared, or one `note work type:` line when the declared
one differs; each names the setting `work_type`, never a value, and changes no exit code.
Brief #1685 (ADR-0702): after them, when the chosen runtime has no standards pack yet, one line
`warn standards: no pack for this stack yet (setting: stack record)`, also under `skills` in the
JSON report; it changes no exit code.
SPEC-0037 rule 15 (amendment 161 item 6, brief #1064): after those, one information line for each
imported version `docs/design/imported/i<n>/`, `design import: i<n> manifest matches the files|<n>
problems|cannot be read; map complete|<n> problems|absent|not checked (<n> pages)`, the counts of
`design_import`'s own checks, never a file name or a value; the JSON report carries them as
`design_import`. A project with no imported version prints none, and no line changes the exit code.
Brief #1245 (ADR-0527): `misplaced-settings` names each key that the kit reads from a table of
agk.toml (`config.TABLE_KEYS`) but that stands at the top level or in another table, with the
table it is in and the table it belongs to, never its value.
Brief #1390 (ADR-0587): `autopilot-settings` names each of `[flow] auto_start`, `launch_adapter`
and `[capacity]` still set, which `[autopilot]` replaces: read for one release while that table is
absent, then from it only; never a value. Brief #1480 (ADR-0628): its fix names
`[autopilot] adapter`, and `model-names` also warns for `[autopilot] mode = "on"` with an `adapter`.
SPEC-0071 rule 7 (brief #1458, ADR-0616): in a clean project (`[kit] layout = "plugin"`), one
`warn kit-in-repository:` line names the path class of each kit manifest file found in it other than
rule 2's kept files, never a file or its content; and `--paused`, a session's first command, prints
the grant's `valid_until` warning to stderr when a `[licence]` table is present. Neither changes the
exit code or the one stdout line of `--paused`.
SPEC-0066 rule 5 (brief #1582, ADR-0662): `launch-adapter` also warns, naming
`flow.launch_adapter` and never the command, when a script file the setting names starts `claude`
and never passes `--agent`; nothing is refused (the upgrade's refusal is build (d)'s).
Brief #1738 (ADR-0724), beside `brief-finished`: `lost-record` prints, before the summary, one line
`lost-record: #<n> ADR-<nnnn>[, ADR-<nnnn>] merged without the merger (the release cannot accept
it)` for each squash commit `(#n)` on the default branch's first-parent line that merge_cleared.py
did not make and that adds or changes an ADR the default branch reads `Proposed`, when that pull
request's latest verdict by a record author is a covered fix list whose `Final:` lines accept such
ADRs and no record accepts them (`check_adrs.hand_merges`, `check_adrs.lost_final`). The commits
come from local `git`; only those pull requests' comments are read, with GET. A read that fails
prints `lost-record: #<n> unknown (cannot be read)`. It is a warning: no exit code changes; the
JSON report carries the lines as `lost_record`.

Brief #2179 (ADR-0903): where a `[proof]` area has a `device` level whose `env` names something
`AGK_TEST_ENV` lacks, it prints once `device level: not run (set AGK_TEST_ENV=emulator when an
Android emulator is running)`; it never fails.
"""

from __future__ import annotations

import datetime
import fnmatch
import hashlib
import json
import math
import os
import re
import shlex
import shutil
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

# The kit scripts the doctor imports, each one a project installs, never a kit-only file such as
# `adopt.py` (brief #1214, ADR-0514): the router's list is read as upgrade.py writes it, and
# the check names of a workflow's jobs as the router reads them (brief #283); the minutes line as
# minutes.py prints it (brief #370).
import design_import  # noqa: E402
import impact  # noqa: E402
import merge_cleared  # noqa: E402
import minutes  # noqa: E402
import playbook_format  # noqa: E402
import session  # noqa: E402
import session_plan  # noqa: E402
from common import (  # noqa: E402
    GITLEAKS_INSTALL,
    GITLEAKS_PIN,
    PAUSED_LINE,
    PERSONAL_PINNED,
    REMOTE_RUNTIME,
    ROUTER_WORKFLOW,
    CheckError,
    experimental_enabled,
    governance_level,
    jobs_of,
    load_config,
    main_folder_line,
    minutes_warn,
    paused,
    personal_table,
    proof_areas,
    proof_timeout,
    router_names,
    router_wanted,
    utf8_output,
    with_router_names,
    without_agent,
    work_root,
)
from common import starts_unnamed as starts_unnamed_text  # noqa: E402
from tree_walk import FRONTEND_PATTERNS, SKIP_DIRS, walked_dirs  # noqa: E402

import config as models  # noqa: E402

# The digest governance.yml pins beside GITLEAKS_PIN (ADR-0158), and the one line the owner adds to
# a cloud environment's setup script (brief #1471 answer 4, ADR-0626); printed, never run.
GITLEAKS_SHA256 = "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb"
GITLEAKS_SETUP = (
    f'cd "$(mktemp -d)" && curl -sSfL -o gitleaks.tgz https://github.com/gitleaks/gitleaks/releases/'
    f"download/v{GITLEAKS_PIN}/gitleaks_{GITLEAKS_PIN}_linux_x64.tar.gz && echo "
    f'"{GITLEAKS_SHA256}  gitleaks.tgz" | sha256sum --check --strict && '
    "tar -xzf gitleaks.tgz -C /usr/local/bin gitleaks"
)
NO_RECORD = "tests: the prepush record cannot be read; nothing about the suite (option: --record)"
USAGE = (
    "usage: doctor.py [--repo OWNER/REPO] [--kit-root PATH] [--api-dir DIR] [--json] "
    "[--record FILE] [ROOT]\n"
    "       doctor.py --paused [--ref REF] [ROOT]"
)
RESUME = (
    "the kit is paused (setting: paused in agk.toml): no check blocks, the router writes no label "
    "and no session acts; remove the line `paused = true` (with an ADR in the same pull request) "
    "to resume"
)
NO_KIT = "no kit installed"
UNMAPPED_SHOWN = 20
NO_KIT_TEXT = "agk.toml and the kit's files are gone; nothing to check"
# Files any install of the kit holds; one of them left without agk.toml is a broken install.
KIT_TRACES = (
    "agk.mk",
    "scripts/agk",
    ".github/workflows/governance.yml",
    ".github/workflows/proof.yml",
    ".github/workflows/agk-route.yml",
    ".claude/hooks/stop_check.py",
    # the kit's own tests folder, which releases up to 0.27.0 installed; written as two parts, since
    # a new install's text never names that folder (lean install, ADR-0052)
    str(Path("tests", "kit").as_posix()),
)
PLACEHOLDER = "@REPLACE-ME"
DRIFT_WORKFLOW = ".github/workflows/drift-audit.yml"
DRIFT_NAME = "drift-audit.yml"
REPORT_WORKFLOW = ".github/workflows/product-report.yml"
BRIEF_WORKFLOW = ".github/workflows/agk-brief.yml"
REPORT_NAME = "product-report.yml"
ISSUE_WRITERS = ("metrics.yml", "drift-audit.yml", "product-report.yml")  # `issues: write`
DEFAULT_REQUIRED = ["proof", "governance"]  # the default of `required_checks` (common.py)
KIT_ONLY = ("kit/",)
KIT_ONLY_FILES = ("scripts/agk/init.py", "scripts/agk/adopt.py")
MARKERS = {
    "hash": ("# >>> agk", "# <<< agk"),
    "html": ("<!-- >>> agk -->", "<!-- <<< agk -->"),
}
ABSENT_AS_BLOCK = {".gitignore", ".gitattributes"}
ENGINE_KEYS = ("vision", "stack", "design", "review")
ENGINE_NAME = re.compile(r"^[a-z][a-z0-9-]*$")
ENGINE_FIX = (
    "install the skill the setting names, or remove the setting so the kit's own template is used "
    "(a change to agk.toml needs an ADR in the same pull request)"
)
LIST_LIMIT = 10
SLOT_OFFSETS = (5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 0, 1, 2, 4)  # minutes past the quarter (not 3)
TIDY_LIMIT = 5  # more finished worktrees than this prints the tidy line (brief #548 answer 5)

# id -> (severity, text when ok, text when it fails, printed fix); the order is the report order.
CHECKS: dict[str, tuple[str, str, str, str]] = {
    "ruleset-missing": (
        "error",
        "a ruleset targets the default branch",
        "no ruleset targets the default branch",
        "create the ruleset of ADR-0001 decision 3: active; no bypass; target the default branch; "
        "restrict deletions; require linear history; require a pull request (dismiss stale "
        "approvals, no merge commits); block force pushes; required status check `governance`; "
        "classic branch protection is not read; use a ruleset (ADR-0001 decision 3)",
    ),
    "ruleset-enforcement": (
        "error",
        "ruleset enforcement is active",
        "ruleset: enforcement is not active",
        "set the ruleset to Active",
    ),
    "ruleset-bypass": (
        "error",
        "ruleset has no bypass actors",
        "ruleset: bypass_actors is not empty",
        "remove every bypass actor",
    ),
    "ruleset-target": (
        "error",
        "the ruleset targets the default branch",
        "ruleset: no branch ruleset includes the default branch",
        "target the default branch",
    ),
    "ruleset-deletion": (
        "error",
        "ruleset restricts deletions",
        "ruleset: the deletion rule is missing",
        "restrict deletions",
    ),
    "ruleset-linear-history": (
        "error",
        "ruleset requires linear history",
        "ruleset: the required_linear_history rule is missing",
        "require linear history",
    ),
    "ruleset-force-push": (
        "error",
        "ruleset blocks force pushes",
        "ruleset: the non_fast_forward rule is missing",
        "block force pushes",
    ),
    "ruleset-pull-request": (
        "error",
        "ruleset requires a pull request",
        "ruleset: pull_request rule missing, stale approvals not dismissed on push, or merge "
        "commits allowed",
        "require a pull request, dismiss stale approvals on push, and do not allow merge commits "
        "(ADR-0001 decision 3 uses squash only)",
    ),
    "required-check-governance": (
        "error",
        "the status check `governance` is required",
        "ruleset: the required status check `governance` is missing",
        "require the status check `governance`; if the ruleset was applied in phase 1 and "
        "`governance` has not yet run on the default branch, run `/agk:ruleset` after its first "
        "run",
    ),
    "repo-auto-merge": (
        "warn",
        "repository setting allow_auto_merge is on",
        "repository setting allow_auto_merge is off",
        "allow auto-merge",
    ),
    "repo-delete-branch": (
        "warn",
        "repository setting delete_branch_on_merge is on",
        "repository setting delete_branch_on_merge is off",
        "auto-delete head branches",
    ),
    "placeholder-team-reviewers": (
        "error",
        "config/reviewers.yaml has no placeholder team",
        "config/reviewers.yaml still names the placeholder team (maintainers or spec_approvers)",
        "replace the placeholder with a real team or user in maintainers and with your user "
        "handle in spec_approvers, then run "
        "`python3 scripts/agk/reviewers.py --codeowners --write`",
    ),
    "placeholder-team-codeowners": (
        "error",
        ".github/CODEOWNERS has no placeholder team",
        ".github/CODEOWNERS still names the placeholder team",
        "replace the placeholder with a real team or user, then run "
        "`python3 scripts/agk/reviewers.py --codeowners --write`",
    ),
    "origin-head": (
        "warn",
        "refs/remotes/origin/HEAD exists",
        "refs/remotes/origin/HEAD is missing",
        "run `git remote set-head origin <default_branch>` (no network; `-a` asks the remote)",
    ),
    "drift-workflow-file": (
        "error",
        ".github/workflows/drift-audit.yml has a schedule",
        ".github/workflows/drift-audit.yml is absent or has no schedule with a cron",
        "restore the file from the kit",
    ),
    "layout": (
        "error",
        "[kit] layout in agk.toml is installed or plugin",
        "[kit] layout in agk.toml is neither installed nor plugin (setting: layout)",
        'set [kit] layout = "plugin" in agk.toml, or remove it for the installed layout '
        "(SPEC-0071 rule 2)",
    ),
    "drift-workflow-state": (
        "error",
        "the drift-audit workflow (and the product-report workflow, where installed) is active",
        "the drift-audit workflow or the product-report workflow is not active on GitHub",
        "enable the workflow (GitHub disables scheduled workflows after inactivity (verify))",
    ),
    "issues-disabled": (
        "error",
        "Issues are enabled, or no workflow that writes issues is installed",
        "repository setting has_issues is off and workflows that write issues are installed",
        "enable Issues in the repository settings (General, Features), or delete the workflow "
        "files that write issues (.github/workflows/metrics.yml, drift-audit.yml, "
        "product-report.yml)",
    ),
    "kit-version": (
        "warn",
        "the kit version equals version in agk.toml",
        "the kit version differs from version in agk.toml",
        "run /agk:upgrade (SPEC-0008)",
    ),
    "kit-behind": (
        "warn",
        "the installed kit is not older than the newest kit release",
        "the installed kit is older than the newest kit release",
        "run /agk:upgrade with the newest kit release (SPEC-0008); the upgrade ends with the "
        "opt-in features the newer releases offer",
    ),
    "vendored-missing": (
        "error",
        "every vendored file is present",
        "vendored files are missing",
        "restore them from the kit",
    ),
    "vendored-differs": (
        "error",
        "every vendored file equals the kit's copy",
        "vendored files differ from the kit's copy",
        "review `git log -p -- <path>`; restore the kit's copy, or record the deliberate edit in "
        "an ADR that names the path class",
    ),
    "router-wake": (
        "warn",
        "the router wakes when each workflow of required_checks finishes",
        "a workflow that holds a check of required_checks is not in the workflow_run list of "
        "the router, or the list cannot be read",
        "run /agk:upgrade (SPEC-0008), which writes the list from required_checks; or add the "
        "workflow's name to `workflows:` of `workflow_run` in .github/workflows/agk-route.yml "
        "(a change needs an ADR). Until then a `Verdict:` comment, or an edit of the pull "
        "request's title or description, wakes the router",
    ),
    "ci-drafts": (
        "warn",
        "no workflow that holds a check of required_checks runs on draft pull requests",
        "a workflow under .github/workflows/ that holds a check of required_checks runs on draft "
        "pull requests, or skips drafts but has no ready_for_review",
        "skip its heavy jobs or steps while `github.event.pull_request.draft` is true and add "
        "`ready_for_review` to its pull_request types, so the check runs once the draft is ready; "
        "a workflow that skips drafts without it leaves the draft's green check in place when the "
        "draft is marked ready with no new commit (docs/guides/project-ci.md of the kit; a change "
        "to .github/ needs an ADR)",
    ),
    "ci-concurrency": (
        "warn",
        "every workflow that holds a check of required_checks has a concurrency group",
        "a workflow under .github/workflows/ that holds a check of required_checks has no "
        "concurrency group",
        "add a `concurrency:` group per pull request with `cancel-in-progress: true` for pull "
        "requests, so a superseded run is cancelled (docs/guides/project-ci.md of the kit; a "
        "change to .github/ needs an ADR)",
    ),
    "default-branch-config": (
        "warn",
        "default_branch in agk.toml equals the repository's default branch",
        "default_branch in agk.toml differs from the repository's default branch",
        "set default_branch in agk.toml",
    ),
    "brief-label": (
        "warn",
        "the repository has the agk-brief label",
        "the repository has no agk-brief label",
        "create the label agk-brief (briefs are the issues that carry it)",
    ),
    "brief-finished": (
        "warn",
        "no open brief has only pull requests that merged more than a day ago",
        "open briefs whose pull requests all merged more than a day ago",
        "close each brief listed as completed if its work is done; the last pull request of each "
        "brief carries `Finishes: #n` beside `Brief: #n`, so that the router closes it when it "
        "merges (session rule 28)",
    ),
    "amendment-unapplied": (  # brief #1967 (ADR-0814), beside `brief-finished`
        "warn",
        "no approved spec amendment has waited more than a day unapplied",
        "approved spec amendments unapplied for more than a day",
        "apply each listed amendment word for word in a docs pull request and close its file with "
        "the applied line (brief #1900)",
    ),
    "state-labels": (
        "warn",
        "every state label of the router names its actor",
        "state labels missing or not naming their actor",
        "create or edit each label listed with the description `route.py` gives it in `STATES` "
        "(SPEC-0032 rule 2, ADR-0385)",
    ),
    "brief-invalid-label": (
        "warn",
        "the repository has the agk-brief-invalid label, or no workflow that needs it",
        "the repository has the brief-check workflow and no agk-brief-invalid label",
        "create the label agk-brief-invalid (the brief check sets it on a refused brief)",
    ),
    "brief-broad-touches": (
        "warn",
        "no open brief has a Touches entry the brief check refuses as broad",
        "an open brief has a Touches entry over flow.max_touch_glob files",
        "name the exact files on its Touches and Adds lines, or add a Broad line for a sweep",
    ),
    "pr-mode": (
        "warn",
        "pr_mode in agk.toml is strict or flow",
        "pr_mode in agk.toml is neither strict nor flow",
        "set pr_mode in agk.toml to strict or flow (a change needs an ADR)",
    ),
    "ruleset-up-to-date": (
        "warn",
        "pull requests are up to date before merge, or it is not needed",
        "ruleset: a pull request need not be up to date before merge with auto_merge on",
        'turn on "Require branches to be up to date before merging" in the ruleset, or set '
        "merge_queue in the flow table of agk.toml (brief #853, ADR-0387)",
    ),
    "merge-queue-setting": (
        "warn",
        "merge queue: ",
        "merge queue: ",
        "set merge_queue in the flow table of agk.toml to true or false (brief #972, ADR-0417; "
        "a change needs an ADR in the same pull request)",
    ),
    "auto-merge-setting": (
        "error",
        "auto-merge: ",
        "auto-merge: ",
        "set auto_merge in the flow table of agk.toml to true or false and auto_merge_method to "
        '"squash" (SPEC-0039 rule 1; a change needs an ADR in the same pull request)',
    ),
    "actions-minutes": (
        "warn",
        "the Actions minutes are under the 50% level, or their level is unknown",
        "the Actions minutes have passed the 50% level",
        "the Actions minutes have passed the 50% level (setting: minutes_warn in agk.toml sets the "
        "middle level); see `python3 scripts/agk/minutes.py` for where they go, the defaults in "
        "docs/guides/project-ci.md to use fewer, and local mode in docs/guides/local-mode.md for "
        "when they run out",
    ),
    "slot-schedule": (  # brief #776 build (c), ADR-0402: answer 4
        "warn",
        "each builder slot has run in the last hour, or builder_start is not assign",
        "a builder slot has no run in the last hour",
        "create the scheduled tasks this line lists, one task per slot at each of its minutes "
        "(setting: builder_slots in the flow table of agk.toml)",
    ),
    "model-routes": (  # SPEC-0006 rule 5, amendment 145 item 6 (brief #1099, ADR-0470)
        "warn",
        "the model routes are read",
        "a model route needs attention",
        "correct the setting the refusal names, or add the tier's route (SPEC-0045 rule 3)",
    ),
    "always-full-infra": (  # SPEC-0055 rule 6 as amendment 153 proposes (brief #878, ADR-0393)
        "error",
        "[testing] always_full names test infrastructure, or each other entry has a reason",
        "[testing] always_full has entries that are not test infrastructure and have no reason:",
        'keep only the files that change how tests are found or run, or add an adjacent "# full: '
        '<reason>" comment (a change to agk.toml needs an ADR in the same pull request)',
    ),
    "design-ui-paths": (  # SPEC-0037 rule 10 (brief #460): information, never a failure
        "warn",
        "ui_paths in [design] of agk.toml: ",
        "ui_paths in [design] of agk.toml cannot be read",
        "set ui_paths in the [design] table of agk.toml to the globs of the project's UI files, so "
        "that check_brief.py asks a UI brief for its Screens line (agk.toml is a protected path)",
    ),
    "capacity": (  # SPEC-0006 rule 5, SPEC-0034 rule 1 (brief #842, ADR-0409): a printed line
        "warn",
        "capacity: ",
        "the [capacity] table of agk.toml is refused",
        "correct the setting the refusal names in agk.toml (a protected path)",
    ),
    "reviewer-slots": (  # brief #1248 (ADR-0528): the reviewer agent is installed only so
        "error",
        "reviewer_slots is 0, or experimental_reviewer = true installs the architect-review agent",
        "reviewer_slots is 1 or more without the architect-review agent",
        "set experimental_reviewer = true in agk.toml beside [flow] reviewer_slots and run "
        "/agk:upgrade (docs/guides/local-mode.md), or set reviewer_slots = 0",
    ),
    "launch-adapter": (  # brief #1237 (ADR-0525): information, never a failure of the run
        "warn",
        "launch adapter: ",
        "launch adapter: ",
        "install the kit's adapter (python3 scripts/agk/upgrade.py writes a missing template) and "
        "set launch_adapter in the flow table of agk.toml to the line above (a protected path)",
    ),
    "tier-use": (  # brief #1617 answer 1 (ADR-0686): information, never a failure of the run
        "warn",
        "each tier a kind uses gets an open brief, or there is none",
        "a tier that a kind uses gets no open brief",
        "information only: a kit brief that touches a protected path is `build` (SPEC-0045 "
        "rule 4); the tiers are set in the [models] table of agk.toml (a protected path)",
    ),
    "review-ceiling": (  # brief #1617 answer 1 (ADR-0686): information only, no proposed value
        "warn",
        "reviews_in_flight is not under max_builders",
        "reviews_in_flight is under max_builders",
        "information only: reviews_in_flight and max_builders are settings of agk.toml (a "
        "protected path)",
    ),
    "slot-use": (  # brief #1617 answer 1 (ADR-0686): information, never a failure of the run
        "warn",
        "no builder slot is stale or idle, or builder_start is not assign",
        "a builder slot is stale or its starts are idle",
        "turn off the scheduled tasks of a stale slot, or lower builder_slots in the flow table of "
        "agk.toml (a protected path)",
    ),
    "model-names": (  # brief #1252 (ADR-0530): information, never a failure of the run
        "warn",
        "model names: ",
        "model names: ",
        "set [models.names] in agk.toml to the project's model name for each tier, so that the "
        "launch adapter starts each builder on its kind's model (docs/guides/local-mode.md, "
        "Running unattended; agk.toml is a protected path)",
    ),
    "misplaced-settings": (  # brief #1245 (ADR-0527): a table key written outside its table
        "warn",
        "every setting the kit reads from a table of agk.toml is in that table",
        "agk.toml: ",
        "move each named setting into the table it belongs to (a change to agk.toml needs an ADR "
        "in the same pull request)",
    ),
    "quality-settings": (  # brief #1933 (ADR-0801): the [quality] table, SPEC-0073 rule 11
        "warn",
        "quality: ",
        "agk.toml: ",
        "set each [quality] key to a value of its form, or remove it to keep the default (a "
        "change to agk.toml needs an ADR in the same pull request)",
    ),
    "domain-settings": (  # brief #1935 (ADR-0804): the [domain] table, SPEC-0074 rule 12
        "warn",
        "domain: ",
        "agk.toml: ",
        "set each [domain] key to a value of its form, or remove it to keep the default (a "
        "change to agk.toml needs an ADR in the same pull request)",
    ),
    "packs-settings": (  # brief #2031 (ADR-0838): the [packs] table, SPEC-0077 rule 12
        "warn",
        "ok ",
        "agk.toml: ",
        "set each [packs] key to a value of its form, or remove it to keep the default (a "
        "change to agk.toml needs an ADR in the same pull request)",
    ),
    "parts-settings": (  # brief #2068 (ADR-0858): the [parts] table, SPEC-0076 rule 9
        "warn",
        "ok ",
        "agk.toml: ",
        "set each [parts] key (record, max_age_months, advisories) to a value of its form, or "
        "remove it to keep the default (a change to agk.toml needs an ADR in the same pull "
        "request)",
    ),
    "data-settings": (  # brief #2667 (ADR-1083): the [data] table, SPEC-0075 rule 10
        "warn",
        "ok ",
        "agk.toml: ",
        "set each [data] key (model, migrations, patterns, review) to a value of its form, or "
        "remove it to keep the default (a change to agk.toml needs an ADR in the same pull "
        "request)",
    ),
    "autopilot-settings": (  # brief #1390 (ADR-0587): read for one release, then [autopilot] only
        "warn",
        "no setting that [autopilot] replaces is set",
        "agk.toml: ",
        "set [autopilot] mode (and [autopilot] adapter for launch_adapter) and remove the named "
        "settings and the watchdog's scheduler task (python3 scripts/agk/autopilot.py on "
        "installs its own); they are read for one release "
        "while [autopilot] is absent (a change to agk.toml needs an ADR in the same pull request)",
    ),
    "merger-variable": (  # brief #1554 answer 4 (ADR-0654)
        "warn",
        "the merger's jobs start only where they can merge",
        "merger-variable: ",
        "the owner runs the one printed command (repository variable AGK_MERGER); a session "
        "never runs it (session rule 30, brief #1554, ADR-0654)",
    ),
    "actions-setting": (  # brief #2410 answer 3 (ADR-0653, SPEC-0032 rule 15)
        "warn",
        "the setting actions, the variable AGK_ACTIONS and the kit's workflows agree",
        "actions-setting: ",
        "the owner runs `python3 scripts/agk/local_mode.py actions <value>`, which prints the "
        "variable's call and each kit workflow's enable or disable (build (c) of brief #1555); a "
        "session never runs it (session rule 30, brief #2410, ADR-0653). Nothing switches on its "
        "own when the repository's visibility changes",
    ),
    "local-mode-switch": (
        "warn",
        "the local-mode switch-over is consistent",
        "local mode (setting: execution) but the switch-over is not finished",
        'follow docs/guides/local-mode.md, section "A kit\'s own repository goes private": the '
        "owner runs `python3 scripts/agk/local_mode.py enter --write` and changes the ruleset's "
        "required checks; a session changes neither (brief #1471, ADR-0626)",
    ),
    "engines-keys": (
        "warn",
        "[engines] in agk.toml has only the keys vision, stack, design and review",
        "[engines] in agk.toml is not a table of the keys vision, stack, design and review",
        "keep only those four keys, each the name of a skill (a change to agk.toml needs an ADR "
        "in the same pull request)",
    ),
    "engine-vision": (
        "warn",
        "engines.vision is absent or names a skill the session can see",
        "engines.vision is invalid, or names a skill the session cannot find",
        ENGINE_FIX,
    ),
    "engine-stack": (
        "warn",
        "engines.stack is absent or names a skill the session can see",
        "engines.stack is invalid, or names a skill the session cannot find",
        ENGINE_FIX,
    ),
    "engine-design": (
        "warn",
        "engines.design is absent or names a skill the session can see",
        "engines.design is invalid, or names a skill the session cannot find",
        ENGINE_FIX,
    ),
    "engine-review": (
        "warn",
        "engines.review is absent or names a skill the session can see",
        "engines.review is invalid, or names a skill the session cannot find",
        ENGINE_FIX,
    ),
}
RULESET_IDS = [
    "ruleset-enforcement",
    "ruleset-bypass",
    "ruleset-target",
    "ruleset-deletion",
    "ruleset-linear-history",
    "ruleset-force-push",
    "ruleset-pull-request",
    "required-check-governance",
]
HINTS = {
    "gh-missing": "install the GitHub CLI (`gh`)",
    "gh-unauthenticated": "run `gh auth login`",
    "no-admin": "use an account with admin rights on the repository",
    "plan-limit": "GitHub's plan: rulesets and branch protection on a private repository need a "
    "paid plan (GitHub Pro, Team or Enterprise); upgrade the plan or make the repository public, "
    "then check again",
    "forbidden": "GitHub refused the read although the account is an admin of the repository; read "
    "GitHub's message with `gh api` on the same path",
    "admin-unknown": "GitHub refused the read and the account's admin rights could not be read; "
    "`gh api repos/OWNER/REPO --jq .permissions.admin` prints true for an admin (brief #1223)",
    "not-github": "pass --repo OWNER/REPO for a repository on github.com",
    "no-kit-root": "pass --kit-root with the plugin or kit checkout",
    "version-mismatch": "use a kit of the same version as version in agk.toml, or run /agk:upgrade",
    "offline": "check the network connection",
    "bad-response": "the input could not be read",
    "no-answerer": "list an answerer in config/reviewers.yaml (setting: spec_approvers or "
    "verdict_authors)",
    "no-default-branch": "fetch the default branch (setting: default_branch in agk.toml)",
    "shallow-clone": "the clone is shallow; fetch the full history (`git fetch --unshallow`) "
    "so that each file's adding pull request can be read",
    "comments-unbounded": "a pull request has more comments than doctor reads; read it by hand",
    "plugin-unreadable": "only the project's and this plugin's skills are read; check it by hand",
    "no-ruleset": "no ruleset targets the default branch; fix ruleset-missing or ruleset-target",
    "no-release": "the kit's repository has no published release, or it cannot be seen",
    "release-unreadable": "the newest release of the kit's repository could not be read; try "
    "again later or check `gh` access to it",
    "minutes-unknown": "the token cannot read the account's Actions billing; run "
    "`python3 scripts/agk/minutes.py` for the estimate (docs/guides/project-ci.md)",
}


@dataclass
class Result:
    status: str  # ok | fail | cannot-check
    reason: str = ""
    message: str = ""
    fix: str = ""  # a fix of this result alone (windows-tools), else the check's own


class Refusal(Exception):
    def __init__(self, text: str, code: int = 1) -> None:
        super().__init__(text)
        self.code = code


# --- reads ------------------------------------------------------------------------------------


PLAN_LIMIT_WORDS = ("upgrade to github pro", "make this repository public")


def plan_limited(text: str) -> bool:
    """GitHub's answer when a feature needs a paid plan for a private repository (brief #263)."""
    low = text.lower()
    return any(words in low for words in PLAN_LIMIT_WORDS)


# A 403 or 404 that does not say why: `no-admin` for every reader, but the repository and ruleset
# reads ask for it raw and name it by `permissions.admin` (admin_reason; brief #1223, ADR-0522).
REFUSED = "refused"


def http_reason(status: str, message: str = "") -> str:
    if status == "403" and plan_limited(message):
        return "plan-limit"
    if status == "403" and "admin rights" in message.lower():
        return "no-admin"  # GitHub's own message names the missing rights
    return {"401": "gh-unauthenticated", "403": REFUSED, "404": REFUSED}.get(status, "bad-response")


def error_payload(data: Any) -> str | None:
    """The reason class of a GitHub error body ({"message": ..., "status": "403"}), else None."""
    if isinstance(data, dict) and "message" in data and str(data.get("status", "")).isdigit():
        return http_reason(str(data["status"]), str(data.get("message") or ""))
    return None


def admin_of(repo_data: Any) -> bool | None:
    """`permissions.admin` of the repository read (`gh api repos/{owner}/{repo} --jq
    .permissions.admin`), or None when it could not be read (brief #1223 answer 2)."""
    permissions = repo_data.get("permissions") if isinstance(repo_data, dict) else None
    admin = permissions.get("admin") if isinstance(permissions, dict) else None
    return admin if isinstance(admin, bool) else None


def admin_reason(reason: str, repo_data: Any) -> str:
    """`no-admin` stays only when the account is not known to be an admin: with
    `permissions.admin` true the refusal has another cause, `forbidden` (brief #263 answer 1). A
    refusal that does not say why (`refused`, a raw read) is `no-admin` only with
    `permissions.admin` false, and `admin-unknown` when that could not be read (brief #1223)."""
    admin = admin_of(repo_data)
    if reason == "no-admin" and admin is True:
        return "forbidden"
    if reason == REFUSED:
        if admin is None:
            return "admin-unknown"
        return "forbidden" if admin else "no-admin"
    return reason


class Reads:
    """Where the GitHub responses come from: recorded JSON files, or `gh api` with GET."""

    def __init__(self, repo: str | None, api_dir: Path | None) -> None:
        self.repo = repo
        self.api_dir = api_dir
        self.seen: dict[tuple[str, str, str | None], tuple[Any, str]] = {}

    def get(
        self, name: str, path: str, not_found: str | None = None, raw: bool = False
    ) -> tuple[Any, str]:
        """(data, "") or (None, reason class); a 404 is `not_found` when that is given. Each read
        is made once (the repository is read by two checks, brief #370). A refusal that does not
        say why is `no-admin`, or `refused` with `raw` for a reader that names it by
        `permissions.admin` (admin_reason, brief #1223)."""
        key = (name, path, not_found)
        if key not in self.seen:
            self.seen[key] = self.read(name, path, not_found)
        data, reason = self.seen[key]
        return (data, "no-admin") if reason == REFUSED and not raw else (data, reason)

    def read(self, name: str, path: str, not_found: str | None = None) -> tuple[Any, str]:
        if self.api_dir is not None:
            file = self.api_dir / f"{name}.json"
            if not file.is_file():
                return None, "bad-response"
            try:
                data = json.loads(file.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                raise Refusal("an --api-dir file is not JSON (path class api-dir)", 3) from None
            reason = error_payload(data)
            if not_found and isinstance(data, dict) and str(data.get("status")) == "404":
                return None, not_found
            return (None, reason) if reason else (data, "")
        if not self.repo:
            return None, "not-github"
        endpoint = f"repos/{self.repo}{path}"
        try:
            proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
                ["gh", "api", "--method", "GET", endpoint],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
        except FileNotFoundError:
            return None, "gh-missing"
        except OSError:
            return None, "bad-response"
        if proc.returncode != 0:
            if not_found and "http 404" in f"{proc.stdout}\n{proc.stderr}".lower():
                return None, not_found
            return None, classify_failure(proc.stdout, proc.stderr)
        try:
            data = json.loads(proc.stdout)
        except ValueError:
            return None, "bad-response"
        reason = error_payload(data)
        return (None, reason) if reason else (data, "")


def classify_failure(stdout: str, stderr: str) -> str:
    text = f"{stdout}\n{stderr}".lower()
    if "gh auth login" in text or "not logged in" in text or "http 401" in text:
        return "gh-unauthenticated"
    if "http 403" in text and plan_limited(text):
        return "plan-limit"
    if "admin rights" in text:
        return "no-admin"  # GitHub's own message names the missing rights
    if "http 403" in text or "http 404" in text:
        return REFUSED
    if "could not resolve host" in text or "dial tcp" in text or "timeout" in text:
        return "offline"
    try:
        reason = error_payload(json.loads(stdout))
    except ValueError:
        reason = None
    return reason or "bad-response"


def git_read(root: Path, *args: str) -> tuple[int, str]:
    try:
        proc = subprocess.run(  # nosec B603 B607 - fixed argument list, read-only git, no shell
            ["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8"
        )
    except OSError:
        return 127, ""
    return proc.returncode, proc.stdout.strip()


def origin_repo(root: Path) -> str | None:
    code, url = git_read(root, "config", "--get", "remote.origin.url")
    if code != 0:
        return None
    match = re.search(r"github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?/?$", url)
    return match.group(1) if match else None


# --- the checks -------------------------------------------------------------------------------


def targets_default(ruleset: dict, branch: str) -> bool:
    """Includes the default branch (`~DEFAULT_BRANCH`, `~ALL`, its ref) and does not exclude it."""
    ref_name = (ruleset.get("conditions") or {}).get("ref_name") or {}
    include = ref_name.get("include") or []
    exclude = ref_name.get("exclude") or []
    ref = f"refs/heads/{branch}"
    if "~DEFAULT_BRANCH" in exclude or "~ALL" in exclude or ref in exclude:
        return False
    return "~DEFAULT_BRANCH" in include or "~ALL" in include or ref in include


def rule_params(rulesets: list[dict], kind: str) -> list[dict]:
    return [
        r.get("parameters") or {}
        for d in rulesets
        for r in (d.get("rules") or [])
        if r.get("type") == kind
    ]


LOCAL_NOT_APPLICABLE = " (not applicable: execution is local; see local-mode-switch)"


def has_rule(rulesets: list[dict], kind: str) -> bool:
    return any(r.get("type") == kind for d in rulesets for r in (d.get("rules") or []))


def ruleset_results(reads: Reads, repo_data: Any, branch: str, config: dict) -> dict[str, Result]:
    out: dict[str, Result] = {}

    def cannot_all(reason: str, ids: list[str]) -> None:
        for check in ids:
            out[check] = Result("cannot-check", reason)

    everything = ["ruleset-missing", *RULESET_IDS]
    listing, reason = reads.get("rulesets", "/rulesets", raw=True)
    if not isinstance(listing, list):
        cannot_all(admin_reason(reason or "bad-response", repo_data), everything)
        return out
    branch_rulesets = [r for r in listing if isinstance(r, dict) and r.get("target") == "branch"]
    details = []
    for entry in sorted(branch_rulesets, key=lambda r: str(r.get("id"))):
        data, reason = reads.get(
            f"ruleset-{entry.get('id')}", f"/rulesets/{entry.get('id')}", raw=True
        )
        if not isinstance(data, dict):
            cannot_all(admin_reason(reason or "bad-response", repo_data), everything)
            return out
        details.append(data)
    permissions = repo_data.get("permissions") if isinstance(repo_data, dict) else None
    if not details:
        if isinstance(permissions, dict) and permissions.get("admin") is False:
            cannot_all("no-admin", everything)  # a non-admin may see an empty list
            return out
        out["ruleset-missing"] = Result("fail")
        cannot_all("no-ruleset", RULESET_IDS)
        return out
    out["ruleset-missing"] = Result("ok")
    candidates = [d for d in details if targets_default(d, branch)]
    if not candidates:
        out["ruleset-target"] = Result("fail")
        cannot_all("no-ruleset", [i for i in RULESET_IDS if i != "ruleset-target"])
        return out
    out["ruleset-target"] = Result("ok")

    def verdict(check: str, good: bool) -> None:
        out[check] = Result("ok" if good else "fail")

    active = [d for d in candidates if d.get("enforcement") == "active"]
    verdict("ruleset-enforcement", bool(active))
    # only an active ruleset protects: every other element reads active rulesets alone
    verdict("ruleset-bypass", bool(active) and not any(d.get("bypass_actors") for d in active))
    verdict("ruleset-deletion", has_rule(active, "deletion"))
    verdict("ruleset-linear-history", has_rule(active, "required_linear_history"))
    verdict("ruleset-force-push", has_rule(active, "non_fast_forward"))
    pulls = rule_params(active, "pull_request")
    methods = [p.get("allowed_merge_methods", ["merge", "squash", "rebase"]) for p in pulls]
    verdict(
        "ruleset-pull-request",
        bool(pulls)
        and any(p.get("dismiss_stale_reviews_on_push") is True for p in pulls)
        and not any("merge" in m for m in methods),
    )
    contexts = [
        c.get("context")
        for p in rule_params(active, "required_status_checks")
        for c in (p.get("required_status_checks") or [])
        if isinstance(c, dict)
    ]
    if config.get("execution") == "local":  # brief #2214 answer 1: local-mode-switch judges it
        out["required-check-governance"] = Result("ok", message=LOCAL_NOT_APPLICABLE)
    else:
        verdict("required-check-governance", "governance" in contexts)
    out["ruleset-up-to-date"] = up_to_date_result(active, config)
    return out


def workflow_state_result(reads: Reads, report_installed: bool, config: dict) -> Result:
    """Every scheduled workflow is active: the drift audit, and the product report where installed.

    A workflow that is not active fails the check even when the other could not be read; a file
    that is absent from the repository is reported by `vendored-missing`, not read here. With
    `execution = "local"` it reads nothing: `local-mode-switch` judges the disabled workflows
    (brief #2214 answer 1).
    """
    if config.get("execution") == "local":
        return Result("ok", message=LOCAL_NOT_APPLICABLE)
    names = [("workflow-drift-audit", DRIFT_NAME)]
    if report_installed:
        names.append(("workflow-product-report", REPORT_NAME))
    states, reasons = [], []
    for fixture, name in names:
        data, why = reads.get(fixture, f"/actions/workflows/{name}")
        if isinstance(data, dict) and "state" in data:
            states.append(data["state"])
        else:
            reasons.append(why or "bad-response")
    if any(s != "active" for s in states):
        return Result("fail")
    return Result("cannot-check", reasons[0]) if reasons else Result("ok")


def open_issues(reads: Reads) -> tuple[Any, str]:
    """Every page of the open issues (100 a page), so the record issue never falls off a full
    first page (brief #1471 fix list item 4); (None, reason) when a page cannot be read."""
    found: list = []
    for page in range(1, 1000):
        name = "issues-open" if page == 1 else f"issues-open-{page}"
        data, why = reads.get(name, f"/issues?state=open&per_page=100&page={page}")
        if not isinstance(data, list):
            return None, why or "bad-response"
        found += data
        if len(data) < 100:
            break
    return found, ""


def local_switch_result(reads: Reads, config: dict) -> Result:
    """`local-mode-switch` (brief #1471 answer 6, ADR-0626): with `execution = "local"`, warns
    while a workflow is still active, no open issue is the record issue, or an active ruleset of
    the default branch still requires a check of required_checks. GET only; counts, never values;
    without the setting it reads nothing."""
    if config.get("execution") != "local":
        return Result("ok", message=" (not applicable: execution is not local)")
    repo_data, why = reads.get("repo", "", raw=True)
    flows, why_flows = reads.get("workflows", "/actions/workflows?per_page=100")
    issues, why_issues = open_issues(reads)
    listing, why_rules = reads.get("rulesets", "/rulesets", raw=True)
    if not isinstance(repo_data, dict) or not isinstance(flows, dict):
        return Result(
            "cannot-check",
            (why if not isinstance(repo_data, dict) else why_flows) or "bad-response",
        )
    if not isinstance(issues, list) or not isinstance(listing, list):
        return Result("cannot-check", why_issues or why_rules or "bad-response")
    branch = repo_data.get("default_branch") or config.get("default_branch", "main")
    details = []
    for entry in listing:
        if isinstance(entry, dict) and entry.get("target") == "branch":
            data, why = reads.get(
                f"ruleset-{entry.get('id')}", f"/rulesets/{entry.get('id')}", raw=True
            )
            if not isinstance(data, dict):
                return Result("cannot-check", why or "bad-response")
            details.append(data)
    active = [d for d in details if targets_default(d, branch) and d.get("enforcement") == "active"]
    contexts = {
        c.get("context")
        for p in rule_params(active, "required_status_checks")
        for c in (p.get("required_status_checks") or [])
        if isinstance(c, dict)
    }
    required = config.get("required_checks", DEFAULT_REQUIRED)
    still = len(contexts & {x.strip() for x in required if isinstance(x, str)})
    # brief #2410 answer 4: with `actions` set, a kit workflow the value keeps is expected active
    kept = (
        models.actions_kept(config["actions"])
        if config.get("actions") in models.ACTIONS_VALUES
        else ()
    )
    running = sum(
        1
        for w in flows.get("workflows") or []
        if isinstance(w, dict) and w.get("state") == "active" and workflow_file(w) not in kept
    )
    parts = [f"{running} workflow{'s' if running != 1 else ''} still active"] if running else []
    if not merge_cleared.titled(
        [x for x in issues if isinstance(x, dict)], merge_cleared.RECORD_TITLE
    ):
        parts.append("no open record issue")
    if still:
        plural = "s" if still != 1 else ""
        parts.append(f"the ruleset still requires {still} check{plural} of required_checks")
    return Result("fail", message=f" ({'; '.join(parts)})") if parts else Result("ok")


MERGER_FILE = ".github/workflows/merger.yml"
CRON_EVERY = re.compile(r'cron: "\*/([1-9][0-9]?) \* \* \* \*"')


def scheduled_per_day(text: str) -> int | None:
    """The starts a day of a `*/N * * * *` schedule in the workflow TEXT; None for any other."""
    found = CRON_EVERY.search(text)
    return 1440 // int(found.group(1)) if found else None


def merger_variable_result(root: Path, reads: Reads, config: dict) -> Result:
    """`merger-variable` (brief #1554 answer 4, ADR-0654): with the merger installed, offers the
    one command that keeps its comment and scheduled jobs from starting where it would stop at its
    gate, and warns when auto-merge is on in GitHub mode and they are kept off. One GET of the
    repository variable (404: unset); prints, never runs (session rule 30)."""
    try:
        text = (root / MERGER_FILE).read_text(encoding="utf-8")
    except OSError:
        return Result("ok", message=" (not applicable: the merger workflow is not installed)")
    data, why = reads.get(
        "variable-agk-merger", f"/actions/variables/{merge_cleared.MERGER_VARIABLE}", "unset"
    )
    if why and why != "unset":
        return Result("cannot-check", why)
    value = data.get("value") if isinstance(data, dict) else None
    found = merge_cleared.merger_variable_line(config, value, scheduled_per_day(text))
    if found is None:
        return Result("ok")
    return Result("fail", message=found[1])


def workflow_file(entry: dict) -> str:
    """The file name of a workflow entry of `/actions/workflows` (empty when it has no path)."""
    path = entry.get("path")
    return path.rsplit("/", 1)[-1] if isinstance(path, str) else ""


def _ruleset_holds(reads: Reads, config: dict) -> tuple[bool | None, str]:
    """Whether an active ruleset of the default branch requires a check of required_checks that
    never reports: only in local execution, where no value but `full` runs the checks."""
    if config.get("execution") != "local":
        return False, ""
    repo_data, why = reads.get("repo", "", raw=True)
    listing, why_rules = reads.get("rulesets", "/rulesets", raw=True)
    if not isinstance(repo_data, dict) or not isinstance(listing, list):
        return None, why or why_rules or "bad-response"
    branch = repo_data.get("default_branch") or config.get("default_branch", "main")
    contexts = set()
    for entry in listing:
        if not isinstance(entry, dict) or entry.get("target") != "branch":
            continue
        data, why = reads.get(
            f"ruleset-{entry.get('id')}", f"/rulesets/{entry.get('id')}", raw=True
        )
        if not isinstance(data, dict):
            return None, why or "bad-response"
        if targets_default(data, branch) and data.get("enforcement") == "active":
            contexts |= {
                c.get("context")
                for p in rule_params([data], "required_status_checks")
                for c in (p.get("required_status_checks") or [])
                if isinstance(c, dict)
            }
    required = config.get("required_checks", DEFAULT_REQUIRED)
    return bool(contexts & {x.strip() for x in required if isinstance(x, str)}), ""


def _actions_variable(reads: Reads) -> tuple[str | None, bool, str]:
    """(the value of AGK_ACTIONS or None, whether the organisation's applies, reason class). The
    repository's variable wins; only where it is unset does an organisation variable of the same
    name apply (verify: GitHub's precedence, brief #2410 answer 6)."""
    name = models.ACTIONS_VARIABLE
    data, why = reads.get("variable-agk-actions", f"/actions/variables/{name}", "unset")
    if why and why != "unset":
        return None, False, why
    if isinstance(data, dict):
        return str(data.get("value")), False, ""
    org, why = reads.get("organization-variables", "/actions/organization-variables?per_page=30")
    if not isinstance(org, dict):
        return None, False, why or "bad-response"
    for entry in org.get("variables") or []:
        if isinstance(entry, dict) and entry.get("name") == name:
            return str(entry.get("value")), True, ""
    return None, False, ""


NO_SUPERVISOR = (  # brief #2413 answer 6 (ADR-0653 decision 5, amendment 190 item 2)
    "nothing raises the red-branch issue or closes a brief after a person's merge; run "
    "`python3 scripts/agk/failures.py run --on default` after each merge (setting: actions, "
    "autopilot)"
)


def no_supervisor(root: Path, value: str) -> str | None:
    """NO_SUPERVISOR under `events` or `off` when no supervisor's pass runs (no `[autopilot]`
    table or `[autopilot] mode = "off"`), so nothing checks a person's merge; else None. A refused
    `[autopilot]` is the autopilot row's own finding, so it is not repeated here."""
    if value not in ("events", "off"):
        return None
    try:
        mode = models.autopilot_settings(root)["mode"]
    except CheckError:
        return None
    return NO_SUPERVISOR if mode in (None, "off") else None


REPO_READ = ("repo", "", None)  # the key of the repository read other checks already make


def actions_proposal(reads: Reads, config: dict) -> str | None:
    """Brief #2414 answer 5 (ADR-0653 decision 6, ADR-0995): with `execution = "local"` and no
    `actions`, the value setup proposes by the same rule (`config.actions_default`), from the
    repository read the doctor already made (never a new read); None outside that case."""
    if config.get("execution") != "local" or "actions" in config:
        return None
    kit = config.get("kit")
    clean = isinstance(kit, dict) and kit.get("layout") == "plugin"
    data = reads.seen.get(REPO_READ, (None, ""))[0]
    private = data.get("private") if isinstance(data, dict) else None
    value = models.actions_default(private, clean)
    if value is None:
        return "actions not proposed: this repository's visibility cannot be read"
    return (
        f'proposal: actions = "{value}", for a person to confirm in agk.toml; nothing switches '
        "on its own when the visibility changes"
    )


def actions_setting_result(root: Path, reads: Reads, config: dict) -> Result:
    """`actions-setting` (brief #2410 answer 3, ADR-0653, SPEC-0032 rule 15): compares the setting
    `actions`, the repository variable AGK_ACTIONS and the state of each kit workflow, and says
    where a value holds each guarded merge or no value runs a job. GET only; counts and names,
    never a value. Without the key it reads only the variable."""
    if isinstance(config.get("personal"), dict) and "actions" not in config:
        return Result("ok", message=" (not applicable: personal mode installs no workflow)")
    try:
        value = models.actions_mode(root)
    except CheckError as exc:
        return Result("fail", message=f" ({exc})")
    name = models.ACTIONS_VARIABLE
    alone = no_supervisor(root, value)
    if "actions" not in config:  # absent reads full: only the variable is read (answer 3)
        offer = actions_proposal(reads, config)  # brief #2414 answer 5
        data, why = reads.get("variable-agk-actions", f"/actions/variables/{name}", "unset")
        if why and why != "unset":
            return Result("cannot-check", why)
        if not isinstance(data, dict):
            if alone:
                return Result(
                    "fail", message=f" ({'; '.join([alone, *([offer] if offer else [])])})"
                )
            said = "; ".join(
                ["neither the setting nor the variable is set", *([offer] if offer else [])]
            )
            return Result("ok", message=f" ({said})")
        raw = data.get("value")
        parts = [alone] if alone else []
        if raw not in models.ACTIONS_VALUES:
            parts.append(
                f"the variable {name} is not one of full, events or off, so it reads as full"
            )
        if (raw if raw in models.ACTIONS_VALUES else "full") != value:
            parts.append(f"the setting actions is unset and the variable {name} differs from it")
        if parts and offer:
            parts.append(offer)
        return Result("fail", message=f" ({'; '.join(parts)})") if parts else Result("ok")
    variable, from_org, why = _actions_variable(reads)
    if why:
        return Result("cannot-check", why)
    flows, why = reads.get("workflows", "/actions/workflows?per_page=100")
    allowed, why_allowed = reads.get("actions-permissions", "/actions/permissions")
    if not isinstance(flows, dict) or not isinstance(allowed, dict):
        return Result("cannot-check", why or why_allowed or "bad-response")
    parts = []
    if variable is not None and variable not in models.ACTIONS_VALUES:
        parts.append(f"the variable {name} is not one of full, events or off, so it reads as full")
    read_as = variable if variable in models.ACTIONS_VALUES else "full"
    if read_as != value:
        parts.append(f"the setting actions and the variable {name} differ")
    kept = models.actions_kept(value)
    ours = [w for w in flows.get("workflows") or [] if isinstance(w, dict)]
    ours = [w for w in ours if workflow_file(w) in models.KIT_WORKFLOWS]
    on = sum(1 for w in ours if w.get("state") == "active" and workflow_file(w) not in kept)
    off = sum(1 for w in ours if w.get("state") != "active" and workflow_file(w) in kept)
    for count, words in (
        (on, "active that the setting turns off"),
        (off, "disabled that the setting keeps"),
    ):
        if count:
            parts.append(f"{count} kit workflow{'s' if count != 1 else ''} {words}")
    flow = config.get("flow")
    flow = flow if isinstance(flow, dict) else {}
    if value != "full" and config.get("execution") == "local" and flow.get("auto_merge") is True:
        holds, why = _ruleset_holds(reads, config)
        if holds is None:
            return Result("cannot-check", why)
        if holds:
            parts.append(
                "every guarded merge is held by the ruleset until the owner changes it "
                "(setting: auto_merge)"
            )
    if allowed.get("enabled") is False:
        parts.append("Actions is disabled for the repository, so no value runs a job")
    if alone:
        parts.append(alone)
    org = f"; an organisation variable {name} applies" if from_org else ""
    if parts:
        return Result("fail", message=f" ({'; '.join(parts)}{org})")
    return Result("ok", message=f" ({org[2:]})" if org else "")


def issues_result(repo_data: Any, reason: str, writers: list[str]) -> Result:
    """Fails when has_issues is false and an issue-writing workflow is installed (no new read)."""
    if not writers:
        return Result("ok")
    if not isinstance(repo_data, dict):
        return Result("cannot-check", reason or "bad-response")
    enabled = repo_data.get("has_issues")
    if not isinstance(enabled, bool):
        return Result("cannot-check", "bad-response")
    if enabled:
        return Result("ok")
    return Result("fail", message=f" ({', '.join(writers)})")


def remote_results(
    reads: Reads, config: dict, report_installed: bool, writers: list[str]
) -> dict[str, Result]:
    out: dict[str, Result] = {}
    repo_data, reason = reads.get("repo", "", raw=True)
    reason = admin_reason(reason, None) if reason else reason  # a failed admin read: brief #1223
    out["drift-workflow-state"] = workflow_state_result(reads, report_installed, config)
    out["issues-disabled"] = issues_result(repo_data, reason, writers)
    if not isinstance(repo_data, dict):
        for check in [
            "ruleset-missing",
            *RULESET_IDS,
            "repo-auto-merge",
            "repo-delete-branch",
            "default-branch-config",
            "brief-label",
        ]:
            out[check] = Result("cannot-check", reason or "bad-response")
        out["ruleset-up-to-date"] = up_to_date_result(None, config)
        return out
    branch = repo_data.get("default_branch") or config.get("default_branch", "main")
    out.update(ruleset_results(reads, repo_data, branch, config))
    out.setdefault("ruleset-up-to-date", up_to_date_result(None, config))
    for check, key in (
        ("repo-auto-merge", "allow_auto_merge"),
        ("repo-delete-branch", "delete_branch_on_merge"),
    ):
        if key not in repo_data:
            # only shown to users with push access: `no-admin` only with permissions.admin false
            out[check] = Result("cannot-check", admin_reason(REFUSED, repo_data))
        else:
            out[check] = Result("ok" if repo_data[key] is True else "fail")
    label, why = reads.get("label-agk-brief", "/labels/agk-brief", not_found="missing")
    out["brief-label"] = (
        Result("fail") if why == "missing" else Result("cannot-check", why) if why else Result("ok")
    )
    out["default-branch-config"] = Result(
        "ok" if repo_data.get("default_branch") == config.get("default_branch", "main") else "fail"
    )
    return out


def brief_invalid_label_result(root: Path, reads: Any) -> Result:
    """The label the brief-check workflow sets; a project without that workflow needs none."""
    if not (root / BRIEF_WORKFLOW).is_file():
        return Result("ok")
    _, why = reads.get("label-agk-brief-invalid", "/labels/agk-brief-invalid", not_found="missing")
    if why == "missing":
        return Result("fail")
    return Result("cannot-check", why) if why else Result("ok")


def broad_touches_result(root: Path, reads: Any) -> Result:
    """`brief-broad-touches` (amendment 141 item 9): each open brief and its refused entry."""
    briefs, why = reads.get("briefs-open", "/issues?state=open&labels=agk-brief&per_page=100")
    if not isinstance(briefs, list):
        return Result("cannot-check", why or "bad-response")
    try:
        rules = session_plan.touch_rules(root)
    except CheckError as exc:
        return Result("cannot-check", str(exc))
    listed = [
        f"#{b['number']} {entry}"
        for b in briefs
        if isinstance(b, dict) and "pull_request" not in b and isinstance(b.get("body"), str)
        for entry in session_plan.broad_entries(b["body"], rules)
    ]
    return Result("fail", message=listing(listed)) if listed else Result("ok")


BRIEF_OF = re.compile(r"Brief: #(\d+)")
FINISHED_AFTER = datetime.timedelta(days=1)


def brief_of(body: object) -> int | None:
    """The `n` of the first line `Brief: #n` of a pull request body, else None."""
    for line in str(body or "").splitlines():
        if line.startswith("Brief:"):
            found = BRIEF_OF.fullmatch(line.strip())
            return int(found.group(1)) if found else None
    return None


def merged_time(value: object) -> datetime.datetime | None:
    try:
        return datetime.datetime.strptime(str(value), "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=datetime.UTC
        )
    except ValueError:
        return None


def finished_result(reads: Reads, now: datetime.datetime | None = None) -> Result:
    """`brief-finished` (brief #302): open briefs whose `Brief:` pull requests all merged more
    than a day ago. A brief is listed when at least one pull request names it, none of them is
    open, at least one merged, and the latest merge is older than a day; a pull request closed
    without a merge is not counted. Only the latest 100 pull requests are read."""
    briefs, why = reads.get("briefs-open", "/issues?state=open&labels=agk-brief&per_page=100")
    if not isinstance(briefs, list):
        return Result("cannot-check", why or "bad-response")
    pulls, why = reads.get("pulls-all", "/pulls?state=all&per_page=100")
    if not isinstance(pulls, list):
        return Result("cannot-check", why or "bad-response")
    now = now or datetime.datetime.now(datetime.UTC)
    open_numbers = {
        b["number"]
        for b in briefs
        if isinstance(b, dict) and "pull_request" not in b and isinstance(b.get("number"), int)
    }
    held: dict[int, list[dict]] = {}
    for pr in pulls:
        number = brief_of(pr.get("body")) if isinstance(pr, dict) else None
        if number is not None and number in open_numbers:
            held.setdefault(number, []).append(pr)
    listed = []
    for number in sorted(held):
        prs = held[number]
        if any(p.get("state") == "open" for p in prs):
            continue
        times = [t for p in prs if (t := merged_time(p.get("merged_at"))) is not None]
        if times and now - max(times) > FINISHED_AFTER:
            listed.append(f"#{number}")
    return Result("fail", message=listing(listed)) if listed else Result("ok")


LOST_PAGES = 10  # pages of 100 comments read per pull request at most


def lost_ref(root: Path, config: dict) -> str | None:
    """The default branch to read: `origin/<default_branch>`, else the local branch, else None."""
    branch = str(config.get("default_branch") or "main")
    for ref in (f"origin/{branch}", branch):
        code, _ = git_read(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
        if code == 0:
            return ref
    return None


def pull_comments(reads: Reads, number: int) -> list[dict] | None:
    """Every comment of pull request NUMBER, read 100 a page with GET; None when a read fails."""
    found: list[dict] = []
    for page in range(1, LOST_PAGES + 1):
        name = f"comments-{number}" + (f"-p{page}" if page > 1 else "")
        data, why = reads.get(name, f"/issues/{number}/comments?per_page=100&page={page}")
        if why or not isinstance(data, list):
            return None
        found += [c for c in data if isinstance(c, dict)]
        if len(data) < 100:
            return found
    return None  # more than the pages read: not a clean result


AMENDMENT_DAYS = 30  # brief #1967 answer 2: files added in the last 30 days (Q-AA-5: a constant)
AMENDMENT_FILES = 20  # and of those the 20 newest
AMENDMENT_FILE = re.compile(r"docs/runs/proposed-spec-amendments-(\d+)\.md")
ADDING_PR = re.compile(r"\(#(\d+)\)\s*$")


def added_amendments(root: Path, ref: str) -> list[tuple[int, str, datetime.datetime, str]]:
    """(number, path, when added, adding commit subject) of each amendment file on REF, newest
    first, from `git log --diff-filter=A`; a file added again counts from its newest add."""
    code, out = git_read(
        root, "log", "--diff-filter=A", "--format=%x00%cI%x00%s", "--name-only", ref, "--",
        "docs/runs/",
    )  # fmt: skip
    if code != 0:
        return []
    code, tree = git_read(root, "ls-tree", "-r", "--name-only", ref, "--", "docs/runs/")
    present = set(tree.splitlines()) if code == 0 else set()
    found: dict[str, tuple[int, str, datetime.datetime, str]] = {}
    parts = out.split("\x00")
    for i in range(1, len(parts) - 1, 2):
        try:
            when = datetime.datetime.fromisoformat(parts[i].strip())
        except ValueError:
            continue
        subject, _, names = parts[i + 1].partition("\n")
        for name in names.split():
            hit = AMENDMENT_FILE.fullmatch(name)
            if hit and name in present and name not in found:
                found[name] = (int(hit.group(1)), name, when, subject)
    return sorted(found.values(), key=lambda f: f[2], reverse=True)


def git_text(root: Path, spec: str) -> str | None:
    """The file SPEC (`<ref>:<path>`) as git holds it, unstripped (a digest reads it), else None."""
    try:
        proc = subprocess.run(  # nosec B603 B607 - fixed argument list, read-only git, no shell
            ["git", "-C", str(root), "show", spec], capture_output=True, text=True, encoding="utf-8"
        )
    except (OSError, UnicodeDecodeError):
        return None
    return proc.stdout if proc.returncode == 0 else None


def comments_reason(reads: Reads, number: int) -> str:
    """The reason class of a failed `pull_comments` read of NUMBER (answer 4)."""
    _, why = reads.get(f"comments-{number}", f"/issues/{number}/comments?per_page=100&page=1")
    return why or "comments-unbounded"


def amendment_result(
    root: Path, config: dict, reads: Reads, now: datetime.datetime | None = None
) -> Result:
    """`amendment-unapplied` (brief #1967, ADR-0814): each amendment file on the default branch,
    added in the last `AMENDMENT_DAYS` (the `AMENDMENT_FILES` newest), with no applied line, whose
    adding pull request holds an answerer's approval older than a day. A warning; GET only."""
    import check_amendments as amend

    personal = config.get("personal")
    if isinstance(personal, dict) and personal.get("forge") == "files":
        return Result("ok", message=" (not applicable: personal mode reads no forge)")
    now = now or datetime.datetime.now(datetime.UTC)
    ref = lost_ref(root, config)
    if ref is None:
        tree = list((root / "docs" / "runs").glob("proposed-spec-amendments-*.md"))
        return Result("cannot-check", "no-default-branch") if tree else Result("ok")
    if git_read(root, "rev-parse", "--is-shallow-repository")[1] == "true":
        _, names = git_read(root, "ls-tree", "-r", "--name-only", ref, "--", "docs/runs/")
        if any(AMENDMENT_FILE.fullmatch(name) for name in names.splitlines()):
            return Result("cannot-check", "shallow-clone")  # each file's add is the graft's
    since = now - datetime.timedelta(days=AMENDMENT_DAYS)
    open_files = []  # the AMENDMENT_FILES newest with no applied line: at most that many GETs
    for number, path, when, subject in added_amendments(root, ref):
        text = git_text(root, f"{ref}:{path}")
        if when >= since and text is not None and not amend.applied(text):
            open_files.append((number, path, subject, text))
        if len(open_files) == AMENDMENT_FILES:
            break
    if not open_files:
        return Result("ok")
    _, answerers = session.owner_people(root, {})
    if not answerers:
        return Result("cannot-check", "no-answerer")
    exact = config.get("review_mode") == "solo"
    settle = amend.settle_on(root)
    listed: list[tuple[int, str]] = []
    unread = 0
    for number, _, subject, text in open_files:
        pr = ADDING_PR.search(subject)
        if pr is None:
            unread += 1
            continue
        comments = pull_comments(reads, int(pr.group(1)))
        if comments is None:
            return Result("cannot-check", comments_reason(reads, int(pr.group(1))))
        settles = amend.digests({f"amendment {number}": text}, root) if settle else None
        approved_at = amend.approval(comments, answerers, number, settles, exact)
        if approved_at is not None and now - approved_at > FINISHED_AFTER:
            listed.append((number, f"amendment {number} (#{pr.group(1)})"))
    tail = f" (unread {unread})" if unread else ""
    if not listed:
        return Result("ok", message=tail)
    names = ", ".join(name for _, name in sorted(listed))  # at most AMENDMENT_FILES, all named
    return Result("fail", message=f" ({names}){tail}")


def lost_record_lines(root: Path, reads: Reads) -> list[str]:
    """`lost-record` (brief #1738, ADR-0724): one line per hand-merged pull request whose Final
    accepts ADRs the release cannot accept; `unknown` for one whose comments cannot be read."""
    import check_adrs

    ref = lost_ref(root, read_config(root))
    if ref is None:
        return []
    try:
        merges = check_adrs.hand_merges(root, ref)
        authors = check_adrs.record_authors(root) if merges else []
    except (CheckError, OSError):
        return []
    lines: list[str] = []
    for number, _ in merges:
        comments = pull_comments(reads, number)
        if comments is None:
            lines.append(f"lost-record: #{number} unknown (cannot be read)")
            continue
        lost = check_adrs.lost_final(root, ref, comments, authors)
        if lost is not None:
            names = ", ".join(f"ADR-{p.removeprefix('docs/adr/')[:4]}" for p in lost[2])
            lines.append(
                f"lost-record: #{number} {names} merged without the merger "
                "(the release cannot accept it)"
            )
    return lines


def state_labels_result(root: Path, config: dict, reads: Reads) -> Result:
    """`state-labels` (ADR-0385): each state label of `route.STATES` exists and its description
    names its actor; one GET, and none without a router or in local mode."""
    if not (root / ROUTER_WORKFLOW).is_file() or config.get("execution") == "local":
        return Result("ok", message=" (not applicable: no router)")
    import route

    labels, why = reads.get("labels", "/labels?per_page=100")
    if not isinstance(labels, list):
        return Result("cannot-check", why or "bad-response")
    found = {
        str(x.get("name")): str(x.get("description") or "") for x in labels if isinstance(x, dict)
    }
    listed = [
        name
        for name, actor, _ in route.STATES
        if not found.get(name, "").startswith(f"AGK: {actor} acts next: ")
    ]
    return Result("fail", message=listing(listed)) if listed else Result("ok")


def router_result(root: Path, config: dict) -> Result:
    """`router-wake`: every workflow that holds a required check is in the router's list."""
    path = root / ROUTER_WORKFLOW
    if not path.is_file():
        return Result("ok", message=" (no router installed)")
    try:
        names = router_names(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return Result("cannot-check", "bad-response")
    if names is None:
        return Result("fail")
    required = config.get("required_checks", DEFAULT_REQUIRED)
    if not isinstance(required, list) or not all(isinstance(x, str) for x in required):
        return Result("cannot-check", "bad-response")
    missing = router_wanted(root, [x.strip() for x in required], names)[len(names) :]
    return Result("fail") if missing else Result("ok")


PR_TRIGGER = re.compile(r"^\s*pull_request\s*:|^on:.*\bpull_request\b(?!_)")
DRAFT_FLAG = "github.event.pull_request.draft"
READY = "ready_for_review"
GROUP = re.compile(r"^\s*concurrency\s*:")


def ci_results(root: Path, config: dict) -> dict[str, Result]:
    """`ci-drafts` and `ci-concurrency` (brief #283 answer 3): each workflow that holds a check of
    required_checks names the draft flag outside a comment when it runs on pull requests, and then
    also `ready_for_review` (else the draft's green check stays when it is marked ready), and has a
    `concurrency:` group, at the top or on a job. Warnings only; text rules; no workflow named."""
    required = config.get("required_checks", DEFAULT_REQUIRED)
    if not isinstance(required, list) or not all(isinstance(x, str) for x in required):
        return {c: Result("cannot-check", "bad-response") for c in ("ci-drafts", "ci-concurrency")}
    wanted = {x.strip() for x in required}
    folder = root / ".github" / "workflows"
    drafts = unready = groups = 0
    if folder.is_dir():
        for path in sorted([*folder.glob("*.yml"), *folder.glob("*.yaml")]):
            if f".github/workflows/{path.name}" == ROUTER_WORKFLOW or not path.is_file():
                continue
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeDecodeError):
                bad = Result("cannot-check", "bad-response")
                return {"ci-drafts": bad, "ci-concurrency": bad}
            if not jobs_of(lines) & wanted:
                continue
            code = [ln for ln in lines if not ln.lstrip().startswith("#")]
            if any(PR_TRIGGER.search(ln) for ln in code):
                if not any(DRAFT_FLAG in ln for ln in code):
                    drafts += 1
                elif not any(READY in ln for ln in code):
                    unready += 1
            if not any(GROUP.match(ln) for ln in code):
                groups += 1
    parts = [f"{drafts} runs on drafts"] if drafts else []
    if unready:
        parts.append(f"{unready} skips drafts but has no ready_for_review")
    draft_result = Result("fail", message=f" ({'; '.join(parts)})") if parts else Result("ok")
    group_result = Result("fail", message=f" ({groups})") if groups else Result("ok")
    return {"ci-drafts": draft_result, "ci-concurrency": group_result}


def minutes_result(root: Path, reads: Reads, today: datetime.date | None = None) -> Result:
    """`actions-minutes` (brief #370 answer 2): the line of `minutes.py --line`; a warning from the
    50% level on, never a failure; cannot-check when the repository cannot be read, or when
    billing cannot (`minutes-unknown`; brief #2011 answer 1: billing only, no estimate)."""
    repo_data, reason = reads.get("repo", "")
    if not isinstance(repo_data, dict):
        return Result("cannot-check", reason or "bad-response")
    try:
        warn = minutes_warn(root)
    except CheckError:
        return Result("cannot-check", "bad-response")
    if reads.api_dir is not None:
        src: Any = minutes.ApiDir(reads.api_dir)
    elif reads.repo:
        src = minutes.Gh(reads.repo)
    else:
        return Result("cannot-check", "not-github")
    if not isinstance(repo_data.get("owner"), dict):  # the owner as the full name gives it
        owner = str(repo_data.get("full_name") or reads.repo or "").split("/")[0]
        repo_data = {**repo_data, "owner": {"login": owner}}
    try:
        level, line = minutes.outlook(
            src, repo_data, today or datetime.datetime.now(datetime.UTC).date(), warn
        )
    except CheckError:
        return Result("cannot-check", "bad-response")
    if line.startswith("actions minutes: unknown"):
        return Result("cannot-check", "minutes-unknown")
    return Result("ok" if level in ("ok", "unknown") else "fail", message=f" ({line})")


def up_to_date_result(active: list[dict] | None, config: dict) -> Result:
    """Brief #853 answer 3: with `[flow] auto_merge` on and no merge queue, the ruleset requires a
    pull request to be up to date before it merges; ACTIVE is None when no ruleset was read."""
    flow = config.get("flow")
    if not isinstance(flow, dict) or flow.get("auto_merge") is not True:
        return Result("ok", message=" (auto-merge off)")
    if flow.get("merge_queue") is True:
        return Result("ok", message=" (merge queue)")
    if active is None:
        return Result("cannot-check", "bad-response")
    params = rule_params(active, "required_status_checks")
    strict = any(p.get("strict_required_status_checks_policy") is True for p in params)
    return Result("ok" if strict else "fail")


def auto_merge_result(config: dict) -> Result:
    """`auto-merge: off` or `auto-merge: on, method squash` (SPEC-0039 rule 1, brief #528), by
    merge_cleared.py's one reading; a malformed value fails naming the setting, never the value."""
    try:
        state = merge_cleared.auto_merge_setting(config)
    except CheckError as err:
        return Result("fail", message=str(err))
    return Result("ok", message="on, method squash" if state == "on" else "off")


def merge_queue_result(config: dict, repo_data: Any = None) -> Result:
    """`merge queue: on` or `merge queue: off` (brief #972 answer 5, amendment 158 item 7), from
    the setting, never from the ruleset; a malformed value fails naming the setting. In CI mode
    (not `execution = "local"`) with the queue off, a repository REPO_DATA reads as owned by a
    user account is `unavailable (user-owned repository)`: GitHub offers the queue only to an
    organization, so the owner merges with `merge_cleared.py --pr <n> --owner` (brief #1358
    answer 3, ADR-0570). The kit changes no ruleset."""
    try:
        state = merge_cleared.merge_queue_setting(config)
    except CheckError as err:
        return Result("fail", message=str(err))
    if state:
        return Result("ok", message="on")
    owner = repo_data.get("owner") if isinstance(repo_data, dict) else None
    user = isinstance(owner, dict) and owner.get("type") == "User"
    if user and config.get("execution") != "local":
        return Result("ok", message="unavailable (user-owned repository)")
    return Result("ok", message="off")


def slot_minutes(number: int) -> list[int]:
    """The four minutes of the hour at which a slot starts: a quarter hour apart, one offset per
    slot, none on the conductor's own (:03, :18, :33, :48)."""
    first = SLOT_OFFSETS[(number - 1) % len(SLOT_OFFSETS)]
    return [first + 15 * n for n in range(4)]


def slot_schedule_result(root: Path, reads: Reads) -> Result:
    """Brief #776 answer 4: the schedule a pool needs, and whether each slot has run. An account's
    scheduled tasks cannot be read from here, so a slot's own marker is the evidence."""
    try:
        if session.builder_start(root) != "assign":
            return Result("ok", message=" (builder_start is not assign)")
        count = session.builder_slots(root)
    except CheckError:
        return Result("cannot-check", reason="bad-response")
    times = ", ".join(
        f"s{n} " + " ".join(f":{m:02d}" for m in slot_minutes(n)) for n in range(1, count + 1)
    )
    needed = f"; {count} slots x 4 starts = {count * 4} an hour: {times}"
    found, reason = reads.get(
        "conductor-issue", "/issues?state=open&labels=agk-conductor&per_page=100"
    )
    if reason or not isinstance(found, list) or not found:
        return Result("cannot-check", reason=reason or "bad-response")
    hour_ago = datetime.datetime.now(datetime.UTC) - datetime.timedelta(hours=1)
    since = hour_ago.strftime("%Y-%m-%dT%H:%M:%SZ")
    path = f"/issues/{found[0].get('number')}/comments?since={since}&per_page=100"
    comments, reason = reads.get("slot-markers", path)
    if reason or not isinstance(comments, list):
        return Result("cannot-check", reason=reason or "bad-response")
    ran = {  # the marker's own time decides: an edit of another line also moves `since=`
        match.group(3)
        for c in comments
        if (match := session.SLOT_LINE.fullmatch(session.first_line(c)))
        and session.moment(match.group(2)) >= hour_ago
    }
    missing = [f"s{n}" for n in range(1, count + 1) if f"s{n}" not in ran]
    if missing:
        return Result("fail", message=f" (no run in the last hour: {' '.join(missing)}){needed}")
    return Result("ok", message=needed)


DAY = datetime.timedelta(hours=24)


def tier_use_result(root: Path, reads: Any) -> Result:
    """`tier-use` (brief #1617 answer 1, ADR-0686, Q-1617-1): the kind of each open brief
    (`session.kind_of`) and the tier `[models]` gives it, each tier's count, and a warning for a
    tier that a brief kind uses and no open brief gets. The read of `brief-broad-touches`."""
    try:
        settings = models.model_settings(root)
    except CheckError as exc:
        found = re.search(r"\(setting: [^)]+\)", str(exc))
        return Result("fail", message=f" {found.group(0) if found else '(setting: models)'}")
    briefs, why = reads.get("briefs-open", "/issues?state=open&labels=agk-brief&per_page=100")
    if not isinstance(briefs, list):
        return Result("cannot-check", why or "bad-response")
    bodies = [
        str(b.get("body") or "") for b in briefs if isinstance(b, dict) and "pull_request" not in b
    ]
    if not bodies:
        return Result("ok", message=" (no open briefs)")
    protected, existing = session.protected_entries(root), session.existing_adrs(root)
    used = [
        t
        for t in models.MODEL_TIERS
        if any(s["tier"] == t for k, s in settings.items() if k != "review")
    ]
    counts = dict.fromkeys(used, 0)
    for body in bodies:
        counts[settings[session.kind_of(body, protected, existing)]["tier"]] += 1
    shown = ", ".join(f"{t} {n}" for t, n in counts.items())
    unused = [f"{t}: 0 of {len(bodies)} open briefs" for t, n in counts.items() if not n]
    if unused:
        return Result("fail", message=f" ({'; '.join(unused)}; {shown})")
    return Result("ok", message=f" ({shown})")


def review_ceiling_result(root: Path) -> Result:
    """`review-ceiling` (brief #1617 answer 1, ADR-0686, Q-1617-3): `reviews_in_flight` under
    `max_builders` (`session_plan.ceilings`) prints the builds that may wait for a review;
    information only, no proposed value. A refused value names the setting."""
    try:
        ceil = session_plan.ceilings(
            root, session.flow_int(root, "max_builders", session.MAX_BUILDERS, 1)
        )
    except CheckError as err:
        return Result("fail", message=f" ({err})")
    builders, reviews = ceil["max_builders"], ceil["reviews_in_flight"]
    if reviews >= builders:
        return Result("ok")
    gap = builders - reviews
    return Result(
        "fail",
        message=f" ({gap} build{'s' if gap != 1 else ''} may wait for a review: reviews_in_flight "
        f"{reviews}, max_builders {builders})",
    )


def slot_use_result(root: Path, reads: Any, now: datetime.datetime | None = None) -> Result:
    """`slot-use` (brief #1617 answer 1, ADR-0686): with `builder_start = "assign"`, the slots whose
    newest marker is over 24 hours old (stale: their scheduled tasks may still fire) and the share
    of the runs of the last 24 hours that decided `none` (idle starts). Every marker is read,
    since a marker edited in place keeps no older time; an account's scheduled tasks cannot be
    read from here `(verify)`."""
    try:
        if session.builder_start(root) != "assign":
            return Result("ok", message=" (builder_start is not assign)")
        count = session.builder_slots(root)
    except CheckError as err:
        return Result("fail", message=f" ({err})")
    found, why = reads.get(
        "conductor-issue", "/issues?state=open&labels=agk-conductor&per_page=100"
    )
    if why or not isinstance(found, list) or not found or not isinstance(found[0], dict):
        return Result("cannot-check", why or "bad-response")
    comments: list = []
    for page in range(1, 100):
        name = "slot-markers-day" if page == 1 else f"slot-markers-day-{page}"
        path = f"/issues/{found[0].get('number')}/comments?per_page=100&page={page}"
        data, why = reads.get(name, path)
        if not isinstance(data, list):
            return Result("cannot-check", why or "bad-response")
        comments += [c for c in data if isinstance(c, dict)]
        if len(data) < 100:
            break
    newest: dict[str, tuple[datetime.datetime, dict]] = {}
    for c in comments:
        match = session.SLOT_LINE.fullmatch(session.first_line(c))
        if (
            match
            and (at := session.moment(match.group(2)))
            > newest.get(match.group(3), (datetime.datetime.min.replace(tzinfo=datetime.UTC), {}))[
                0
            ]
        ):
            newest[match.group(3)] = (at, c)
    day_ago = (now or datetime.datetime.now(datetime.UTC)) - DAY
    slots = [f"s{n}" for n in range(1, count + 1)]
    stale = [s for s in slots if s in newest and newest[s][0] < day_ago]
    recent = [session.slot_log(newest[s][1]) for s in slots if s in newest and s not in stale]
    runs = [log for log in recent if log is not None]
    idle = sum(1 for log in runs if log[2] == "none")
    parts = [f"stale: {' '.join(stale)}, their scheduled tasks may still fire"] if stale else []
    if idle:
        parts.append(f"idle: {idle} of {len(runs)} runs in the last 24 hours decided none")
    if not parts:
        return Result("ok")
    parts.append("the account's scheduled tasks cannot be read from here")
    return Result("fail", message=f" ({'; '.join(parts)}) (verify)")


def model_routes_result(root: Path) -> Result:
    """Amendment 145 item 6: a refused `[models.routes]` names the setting; a tier that a kind uses
    and that has no route of its own names the route it uses instead; no table is one route. It
    never fails the run (severity `warn`)."""
    try:
        start = session.builder_start(root)
        slots = session.builder_slots(root) if start == "assign" else 0
        routes = models.model_routes(root, start, slots)
        tiers = {s["tier"] for s in models.model_settings(root).values()}
    except CheckError as exc:
        found = re.search(r"\(setting: [^)]+\)", str(exc))
        return Result("fail", message=f" {found.group(0) if found else '(setting: models)'}")
    if not routes:
        return Result("ok", message=" (one route)")
    missing = [t for t in models.MODEL_TIERS if t in tiers and t not in routes]
    if missing:
        used = {t: cast(tuple[str, dict], models.route_of(routes, t))[0] for t in missing}
        moved = "; ".join(f"{t} has no route; it uses the route of {used[t]}" for t in missing)
        return Result("fail", message=f" ({moved})")
    return Result("ok", message=" (each tier the kinds use has its own route)")


def always_full_result(root: Path) -> Result:
    """Brief #878 answer 3: each `always_full` entry names test infrastructure or has a reason. A
    malformed `[testing]` table is ok here; the commands that read it refuse it naming the
    setting."""
    try:
        found = impact.always_full_problems(root)
    except CheckError:
        return Result("ok")
    return Result("fail", message=" " + "; ".join(found)) if found else Result("ok")


SUGGEST_GB = ((8, "small"), (32, "balanced"))  # free memory under n GB suggests the profile


def suggested_profile(available: float | None) -> str | None:
    """`small` under 8 GB free, `balanced` under 32 GB, `full` above; None when unread."""
    if available is None:
        return None
    return next((p for gb, p in SUGGEST_GB if available < gb * 1024**3), "full")


def capacity_result(root: Path, measure: bool = True) -> Result:
    """The profile, every ceiling and every measured figure, and the profile suggested for the
    machine (amendment 149 item 9); a refused table fails, naming the setting. With `--api-dir`
    (`measure` false) every figure prints `unknown`, so two runs print the same bytes; a live
    run measures (the maintainer answer to Q-842-17)."""
    import session
    import session_plan as plan

    try:
        flow_max = session.flow_int(root, "max_builders", session.MAX_BUILDERS, 1)
        ceil = plan.ceilings(root, flow_max)
    except CheckError as err:
        return Result("fail", message=f" ({err})")
    keys = ("max_builders", "reviews_in_flight", *(key for _, key in plan.MEASURES))
    set_ = ", ".join(f"{k} {ceil[k]}" for k in keys if ceil[k] is not None)
    free = {name: plan.figure(root, name)[0] if measure else None for name, _ in plan.MEASURES}
    shown = []
    for name, value in free.items():
        cap = {name: {plan.FREE_KEYS[name]: value}}
        shown.append(f"{name} " + ("unknown" if value is None else plan.figure_text(cap, name)))
    suggested = suggested_profile(free["memory"]) or "unknown"
    text = f"profile {ceil['profile']}; {set_}; {', '.join(shown)}; suggested profile {suggested}"
    return Result("ok", message=text)


ADAPTERS = {  # the kit's adapter templates (brief #1237): the file and the line that runs it
    "win32": (
        "scripts/start-session-windows.ps1",
        'launch_adapter = "pwsh -NoProfile -File scripts/start-session-windows.ps1"',
    ),
    "posix": (
        "scripts/start-session-local.sh",
        'launch_adapter = "bash scripts/start-session-local.sh"',
    ),
}
SCRIPT_SUFFIXES = (".ps1", ".sh", ".py", ".cmd", ".bat")


def reviewer_slots_result(root: Path) -> Result:
    """Brief #1248 (the co-owner's note): `[flow] reviewer_slots` of 1 or more needs the
    `architect-review` agent, which the kit installs only with `experimental_reviewer = true`."""
    try:
        count = session.reviewer_slots(root)
    except CheckError:
        return Result("fail", message=" (setting: reviewer_slots in the flow table of agk.toml)")
    if count and not experimental_enabled(root):
        return Result(
            "fail",
            message=" (settings: reviewer_slots in the flow table and experimental_reviewer in "
            "agk.toml)",
        )
    return Result("ok")


def misplaced_settings_result(config: dict) -> Result:
    """Brief #1245 (ADR-0527): each key the kit reads from a table (`config.TABLE_KEYS`) that is
    at the top level or in another table, with where it is and where it belongs; never a value.
    Brief #2615: a top-level setting found inside a table belongs at the top level."""
    found = models.misplaced_settings(config)
    if not found:
        return Result("ok")

    def home(homes: tuple[str, ...]) -> str:
        if homes == (models.TOP_LEVEL,):
            return "at the top level"
        return f"in {' or '.join(f'[{t}]' for t in homes)}"

    parts = [
        f"{key} is {'at the top level' if where == models.TOP_LEVEL else f'in [{where}]'}, "
        f"it belongs {home(homes)}"
        for key, where, homes in found
    ]
    return Result("fail", message="; ".join(parts))


def domain_settings_result(root: Path) -> Result:
    """Brief #1935 (ADR-0804): the `[domain]` settings, or the refusal naming the key, never a
    value."""
    try:
        found = models.domain_settings(root)
    except CheckError as exc:
        return Result("fail", message=str(exc))
    packs = ", ".join(found["packs"]) or "none"
    return Result("ok", message=f"packs {packs}, stale after {found['stale_months']} months")


def packs_settings_result(root: Path) -> Result:
    """Brief #2031 (ADR-0838): the `[packs]` settings, or the refusal naming the key, never a
    value."""
    try:
        found = models.packs_settings(root)
    except CheckError as exc:
        return Result("fail", message=str(exc))
    import packs  # noqa: PLC0415 - brief #2044 (ADR-0845): the allowed documentation servers

    try:
        count = len(packs.servers(root))
    except (CheckError, OSError, UnicodeDecodeError, ValueError):
        count = 0
    message = f"({len(found['use'])} packs, trust {found['trust']}, servers {count})"
    return Result("ok", message=message)


def parts_settings_result(root: Path) -> Result:
    """Brief #2068 (ADR-0858): the `[parts]` settings, or the refusal naming the key, never a
    value."""
    try:
        found = models.parts_settings(root)
    except CheckError as exc:
        return Result("fail", message=str(exc))
    return Result(
        "ok",
        message=f"(record {found['record']}, max age {found['max_age_months']} months, "
        f"advisories {found['advisories']})",
    )


def data_settings_result(root: Path) -> Result:
    """Brief #2667 (ADR-1083): the `[data]` settings, each list by its count when set, or the
    refusal naming the key, never a value."""
    try:
        found = models.data_settings(root)
    except CheckError as exc:
        return Result("fail", message=str(exc))
    lists = "".join(f", {k} {len(found[k])}" for k in ("migrations", "patterns") if found[k])
    return Result("ok", message=f"(model {found['model']}, review {found['review']}{lists})")


def quality_settings_result(root: Path) -> Result:
    """Brief #1933 (ADR-0801): the `[quality]` settings in the kit's own words, or the refusal
    naming the key, never a value."""
    try:
        found = models.quality_settings(root)
    except CheckError as exc:
        return Result("fail", message=str(exc))
    days = found["survey_days"]
    return Result(
        "ok",
        message=(
            f"grill {found['grill']}, hold {'on' if found['grill_hold'] else 'off'}, "
            f"glossary {found['glossary_terms']}, designs {found['designs']}, "
            f"survey {f'{days} days' if days else 'off'}"
        ),
    )


def autopilot_settings_result(root: Path) -> Result:
    """Brief #1390 (ADR-0587): the old settings `[autopilot]` replaces, by name, never a value."""
    try:
        found = models.autopilot_settings(root)
    except CheckError as exc:
        return Result("fail", message=str(exc))
    if not found["legacy"]:
        return Result("ok")
    names = ", ".join(f"[{n}]" if n == "capacity" else n for n in found["legacy"])
    when = "read for one release" if found["mode"] is None else "not read: [autopilot] is set"
    return Result("fail", message=f"{names} ({when})")


def main_folder_lines(root: Path) -> list[str]:
    """`MAIN-FOLDER: on <branch>, <n> untracked` when the main folder of a clone that several
    sessions share is off the default branch or holds untracked files (brief #1301, ADR-0551);
    information, never a failure of the run; nothing outside git."""
    line = main_folder_line(root)
    return [f"MAIN-FOLDER: {line}"] if line else []


def launch_adapter_result(
    root: Path, platform: str | None = None, cloud: bool | None = None
) -> Result:
    """With `auto_start` on, the kit's adapter for the platform and the `launch_adapter` line,
    when that setting is unset or a script file it names is missing (brief #1237, ADR-0525).
    A word of the command that names a file of the project (a path, or a script suffix) must
    exist; a command found on PATH alone is not checked. The project's command is never printed."""
    import launch

    file, line = ADAPTERS["win32" if (platform or sys.platform) == "win32" else "posix"]
    try:
        auto, adapter, _ = launch.start_settings(root)  # brief #2548: the supervisor's adapter
    except CheckError as err:
        return Result("fail", message=f"{err}")
    if not auto:
        return Result("ok", message="auto_start off")
    try:
        words = shlex.split(adapter or "")
    except ValueError:
        words = []
    fit = adapter_fit(words, platform or sys.platform, cloud)
    if adapter is None:
        return Result(
            "fail",
            message=f"auto_start is on and launch_adapter is unset; the kit's "
            f"adapter is {file}: set {line}" + "".join(f"; {x}" for x in fit),
        )
    named = [w for w in words if "/" in w or "\\" in w or w.lower().endswith(SCRIPT_SUFFIXES)]
    missing = [w for w in named if not (Path(w) if Path(w).is_absolute() else root / w).is_file()]
    more = "".join(f"; {x}" for x in fit)
    if missing:
        return Result(
            "fail",
            message=f"auto_start is on and a file launch_adapter names is "
            f"missing; the kit's adapter is {file}: set {line}" + more,
        )
    if any(starts_unnamed(Path(w) if Path(w).is_absolute() else root / w) for w in named):
        return Result(  # SPEC-0066 rule 5 (brief #1582, ADR-0662): a warning, never a refusal
            "fail",
            message='the launch adapter starts claude without --agent; pass --agent "$AGK_AGENT" '
            f"as the kit's adapter {file} does (setting: flow.launch_adapter)" + more,
        )
    if fit:
        return Result("fail", message="; ".join(fit))
    return Result("ok", message="auto_start on, the adapter is there")


ADAPTER_SETTING = "(setting: [flow] launch_adapter)"


def adapter_fit(words: list[str], platform: str, cloud: bool | None) -> list[str]:
    """Brief #1617 answer 1 (ADR-0686, Q-1617-2): with `auto_start` on, a cloud session starts
    nothing (`not run here`, never a failure; a session the runtime's variable does not mark is
    treated as not cloud), and a `.ps1` adapter on a machine that is not Windows."""
    if cloud is None:
        cloud = os.environ.get(REMOTE_RUNTIME) == "true"
    found = []
    if cloud:
        found.append(
            f"auto_start starts nothing from a cloud session, not run here {ADAPTER_SETTING} "
            "(verify)"
        )
    if platform != "win32" and any(w.lower().endswith(".ps1") for w in words):
        found.append(f"the adapter is for Windows {ADAPTER_SETTING}")
    return found


def starts_unnamed(path: Path) -> bool:
    """True when the script at PATH starts `claude` and never passes `--agent` (ADR-0662)."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return starts_unnamed_text(text)


def model_names_result(root: Path) -> Result:
    """Brief #1252 (ADR-0530): with `auto_start` on and `launch_adapter` set, or (brief #1480,
    ADR-0628) `[autopilot] mode = "on"` with its `adapter`, a missing
    `[models.names]` table starts every builder on the person's default model whatever its kind.
    A refused setting is named, never its value."""
    import launch

    try:
        auto, adapter, _ = launch.start_settings(root)  # brief #2548
        pilot = models.autopilot_settings(root)  # brief #1480 (ADR-0628): [autopilot] adapter
        on = pilot["mode"] == "on" and pilot["adapter"] is not None
        started = (auto and adapter is not None) or on
        names = models.model_names(root) if started else None
    except CheckError as err:
        return Result("fail", message=f"{err}")
    if names is None:
        return Result("ok", message="auto_start off or no launch_adapter")
    if not names:
        first = (
            "the autopilot is on with [autopilot] adapter"
            if on
            else ("auto_start is on with a launch_adapter")
        )
        return Result(
            "fail",
            message=f"{first} and [models.names] is unset, so "
            "every adapter-started builder runs on the default model whatever its kind",
        )
    return Result("ok", message="set")


def design_ui_result(root: Path, config: dict) -> Result:
    """`ui_paths` of the `[design]` table (SPEC-0037 rule 10): `absent` when a prototype folder
    exists and the list is unset or empty; always ok, and never a glob in the message."""
    design = config.get("design")
    globs = design.get("ui_paths") if isinstance(design, dict) else None
    if isinstance(globs, list) and globs:
        return Result("ok", message="set")
    if (root / "docs" / "design" / "prototype").is_dir():
        return Result(
            "ok", message="absent; docs/design/prototype/ exists, so no brief is a UI brief"
        )
    return Result("ok", message="not needed (no docs/design/prototype/)")


def placeholder_result(path: Path) -> Result:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return Result("cannot-check", "bad-response")
    return Result("fail" if PLACEHOLDER in text else "ok")


# brief #1223 answer 1 (ADR-0522): reported on Windows only, after the checks of CHECKS.
WINDOWS_TOOLS = (
    "warn",
    "python3, make and gitleaks are on PATH",
    "a tool the hooks run is missing on this Windows machine",
)
WINDOWS_FIXES = {
    "python3": "python3 is the Microsoft Store shortcut or absent: turn off the App execution "
    "aliases for python.exe and python3.exe (Settings, Apps, Advanced app settings), then copy "
    "python.exe to python3.exe in the folder of your Python install",
    "make": "make is absent: winget install ezwinports.make",
    "gitleaks": "gitleaks is absent: winget install gitleaks.gitleaks --version " + GITLEAKS_PIN,
}


def store_shortcut(path: str) -> bool:
    """A `python3` under `WindowsApps` is the Store's alias, which opens the Store instead."""
    return "windowsapps" in path.replace("/", "\\").lower().split("\\")


def windows_tools_result(platform: str, which: Any) -> Result | None:
    """`windows-tools`: None off Windows; else each tool the hooks run that is missing, with the
    exact fix of each (brief #1223 answer 1)."""
    if not platform.startswith("win"):
        return None
    python3 = which("python3")
    missing = [] if python3 and not store_shortcut(python3) else ["python3"]
    missing += [tool for tool in ("make", "gitleaks") if not which(tool)]
    if not missing:
        return Result("ok")
    return Result(
        "fail",
        message=f" ({', '.join(missing)})",
        fix="; ".join(WINDOWS_FIXES[tool] for tool in missing),
    )


EOL_WARNING = (
    'line endings: this machine rewrites LF to CRLF; add "* text=auto eol=lf" to .gitattributes'
    " (setting: core.autocrlf)"
)


RENORMALISE = (
    "line endings: this checkout of the kit repository predates its LF rule; on this clean tree run"
    " git rm --cached -r -q . && git reset --hard (setting: .gitattributes)"
)


def renormalise_lines(root: Path) -> list[str]:
    """Brief #1540 answer 6 (ADR-0648): in the kit repository only, on a clean tree, when a
    tracked file whose attributes say `eol=lf` is CRLF on disk (a checkout made before the kit
    repository's `* text=auto eol=lf`), the one line naming the command that checks it out
    again. The doctor prints it and never runs it; read-only git, no network."""
    if not (root / "kit" / "manifest.json").is_file():
        return []
    code, status = git_read(root, "status", "--porcelain")
    if code != 0 or status:
        return []
    code, listed = git_read(root, "ls-files", "--eol")
    if code != 0:
        return []
    for line in listed.splitlines():
        fields = line.split()
        if len(fields) >= 3 and fields[1] == "w/crlf" and "eol=lf" in line.split("\t")[0]:
            return [RENORMALISE]
    return []


def line_ending_lines(root: Path, platform: str | None = None) -> list[str]:
    """Brief #1360 answer 3 (ADR-0572): on Windows, with `core.autocrlf` true and no `*` line with
    an `eol=` attribute in the project's `.gitattributes`, the one warning line; else none. The
    kit never changes the project's `.gitattributes` itself. In the kit repository, first the line
    of `renormalise_lines` when it has one (brief #1540 answer 6)."""
    if not (platform or sys.platform).startswith("win"):
        return []
    found = renormalise_lines(root)
    if found:
        return found
    code, value = git_read(root, "config", "core.autocrlf")
    if code != 0 or value.strip().lower() != "true":
        return []
    try:
        text = (root / ".gitattributes").read_text(encoding="utf-8", errors="replace")
    except OSError:
        text = ""
    for line in text.splitlines():
        fields = line.split()
        if fields and fields[0] == "*" and any(f.startswith("eol=") for f in fields[1:]):
            return []
    return [EOL_WARNING]


WSL_DRIVE = "wsl: the project is on a Windows drive; move it inside WSL (/agk:wsl)"
WSL_OFFER = (
    "wsl: WSL is on this machine and the sessions run on Windows; /agk:wsl moves them into WSL 2"
)


PROC_VERSION = Path("/proc/version")  # names Microsoft inside WSL; read at call time (#2554)


def inside_wsl(version: Path | None = None) -> bool:
    """Whether this Linux runs inside WSL, read from the kernel's version text."""
    try:
        text = (version or PROC_VERSION).read_text(encoding="utf-8", errors="replace")
        return "microsoft" in text.lower()
    except OSError:
        return False


def wsl_lines(
    root: Path, platform: str, in_wsl: bool, adapter: str | None, wsl_exe: str | None
) -> list[str]:
    """Brief #1376 answer 5 (ADR-0577): inside WSL with the project under `/mnt/`, the move line;
    on Windows with the kit's Windows adapter set and `wsl` found, the one line naming `/agk:wsl`.
    Information only, never a failure; the adapter's command is never printed."""
    if platform.startswith("linux") and in_wsl and root.as_posix().startswith("/mnt/"):
        return [WSL_DRIVE]
    windows = ADAPTERS["win32"][1].split(" = ", 1)[1].strip('"')
    if platform.startswith("win") and wsl_exe and (adapter or "").strip() == windows:
        return [WSL_OFFER]
    return []


DEVICE_NOT_RUN = (
    "device level: not run (set AGK_TEST_ENV=emulator when an Android emulator is running)"
)


def device_level_lines(root: Path) -> list[str]:
    """Brief #2179 answer 3 (ADR-0903): one line, never failing, when a `[proof]` area has a level
    named `device` whose `env` this machine's `AGK_TEST_ENV` lacks; nothing otherwise, and nothing
    for a `[proof]` table that cannot be read (its own check names it)."""
    try:
        areas = proof_areas(root) or []
    except (CheckError, OSError, ValueError):
        return []
    have = {n.strip() for n in impact.machine_env().split(",") if n.strip()}
    for area in areas:
        for level in area.get("levels") or []:
            if level["name"] == "device" and any(n not in have for n in level["env"]):
                return [DEVICE_NOT_RUN]
    return []


def machine_wsl_lines(root: Path) -> list[str]:
    import launch

    try:
        adapter = launch.start_adapter(root)  # brief #2548: the adapter the supervisor reads
    except CheckError:
        adapter = None
    in_wsl = sys.platform.startswith("linux") and inside_wsl()
    return wsl_lines(root, sys.platform, in_wsl, adapter, shutil.which("wsl"))


def windows_tools_entry(res: Result) -> dict:
    severity, ok_text, fail_text = WINDOWS_TOOLS
    message = (ok_text if res.status == "ok" else fail_text) + res.message
    fix = res.fix or "; ".join(WINDOWS_FIXES.values())
    return {
        "id": "windows-tools",
        "severity": severity,
        "status": res.status,
        "message": message,
        "fix": fix,
    }


def drift_file_result(root: Path, config: dict | None = None) -> Result:
    """The drift workflow's schedule; in the clean layout an absent file is `ok`: the drift audit
    runs from the plugin or not at all (brief #1668, ADR-0695). A present one as ever."""
    path = root / DRIFT_WORKFLOW
    if layout_of(config or {}) == "plugin" and not path.exists():
        return Result("ok", message=" or is absent (layout: plugin)")
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return Result("fail")
    lines = [ln for ln in text.splitlines() if not ln.lstrip().startswith("#")]
    for i, line in enumerate(lines):
        if re.match(r"^\s*schedule:\s*$", line):
            rest = lines[i + 1 :]
            return Result("ok" if any(re.match(r"^\s*-\s*cron:", ln) for ln in rest) else "fail")
    return Result("fail")


def origin_head_result(root: Path) -> Result:
    code, _ = git_read(root, "symbolic-ref", "-q", "refs/remotes/origin/HEAD")
    if code == 0:
        return Result("ok")
    if code == 1:
        return Result("fail")
    return Result("cannot-check", "bad-response")


def find_block(text: str, style: str) -> tuple[str, str | None]:
    begin, end = MARKERS[style]
    lines = text.splitlines(keepends=True)
    begins = [i for i, ln in enumerate(lines) if ln.rstrip("\r\n") == begin]
    ends = [i for i, ln in enumerate(lines) if ln.rstrip("\r\n") == end]
    if not begins and not ends:
        return "none", None
    if len(begins) != 1 or len(ends) != 1 or ends[0] < begins[0]:
        return "broken", None
    return "ok", "".join(lines[begins[0] + 1 : ends[0]])


def installed_files(
    manifest: dict, mode: str, experimental: bool = False
) -> tuple[list[str], dict[str, str]]:
    """(verbatim paths the installer for `mode` writes, marked blocks compared inside markers)."""
    listed = [
        *manifest.get("verbatim", []),
        *(manifest.get("experimental", []) if experimental else []),
    ]
    verbatim = [p for p in listed if not p.startswith(KIT_ONLY) and p not in KIT_ONLY_FILES]
    if mode == "init":
        # an extendable file (brief #269) is compared only inside its block
        ext = {p: s for p, s in (manifest.get("extendable") or {}).items() if p in verbatim}
        return sorted(set(verbatim) - set(ext)), dict(sorted(ext.items()))
    spec = manifest.get("adopt") or {}
    blocks = dict(spec.get("blocks") or {})
    files = set(verbatim) - set(spec.get("skip") or []) - set(blocks)
    rendered = set(manifest.get("rendered") or [])
    return sorted(files), {p: s for p, s in sorted(blocks.items()) if p not in rendered}


def lf(data: bytes) -> bytes:
    """CRLF line ends as LF, a file with a NUL byte as it is: the rule of `common.lf` (brief #263
    item 7), kept here as it was (the doctor imports from `common.py` only the router helpers)."""
    return data if b"\0" in data else data.replace(b"\r\n", b"\n")


def same_file(rel: str, data: bytes, kit: bytes) -> bool:
    """DATA equals the kit's copy; for the router, with its `workflow_run` list read as the kit's
    (the names are the project's, brief #285)."""
    data = without_agent(rel, data)  # the project's agent line (SPEC-0066 rule 2, ADR-0663)
    if data == kit or rel != ROUTER_WORKFLOW:
        return data == kit
    try:
        names = router_names(kit.decode("utf-8"))
        text = with_router_names(data.decode("utf-8"), names or [])
    except UnicodeDecodeError:
        return False
    return names is not None and text is not None and text.encode("utf-8") == kit


def compare_tree(
    root: Path,
    kit: Path,
    files: list[str],
    blocks: dict[str, str],
    sources: dict[str, str] | None = None,
    kept: dict[str, int] | None = None,
) -> tuple[list[str], list[str]]:
    """(missing, differs). KEPT, when given, collects the number of lines outside the block of each
    path it names on entry that matches the kit (the project's lines, brief #269)."""
    missing: list[str] = []
    differs: list[str] = []
    for rel in files:
        target = root / rel
        if not target.is_file():
            missing.append(rel)
        elif not same_file(rel, lf(target.read_bytes()), lf((kit / rel).read_bytes())):
            differs.append(rel)
    for rel, style in blocks.items():
        target = root / rel
        if not target.is_file():
            missing.append(rel)
            continue
        source = (sources or {}).get(rel, rel)
        whole = (kit / source).read_text(encoding="utf-8").rstrip("\n") + "\n"
        text = target.read_text(encoding="utf-8")
        state, inner = find_block(text, style)
        if state == "ok":
            same = inner == whole
            if same and kept is not None and rel in kept:
                kept[rel] = len(text.splitlines()) - len(inner.splitlines()) - 2
        else:
            same = state == "none" and text == whole and rel not in ABSENT_AS_BLOCK
        if not same:
            differs.append(rel)
    return missing, differs


def kit_results(root: Path, kit_root: Path | None, config: dict) -> tuple[dict[str, Result], str]:
    names = ["kit-version", "vendored-missing", "vendored-differs"]
    if kit_root is None:
        return {n: Result("cannot-check", "no-kit-root") for n in names}, "unknown"
    try:
        manifest = json.loads((kit_root / "kit" / "manifest.json").read_text(encoding="utf-8"))
        kit_version = str(manifest["kit_version"])
    except (OSError, ValueError, KeyError):
        return {n: Result("cannot-check", "bad-response") for n in names}, "unknown"
    installed = config.get("version")
    mode = config.get("mode")
    if not isinstance(installed, str) or mode not in ("init", "adopt"):
        return {n: Result("cannot-check", "bad-response") for n in names}, kit_version
    if installed != kit_version:
        out = {n: Result("cannot-check", "version-mismatch") for n in names}
        out["kit-version"] = Result("fail")
        return out, kit_version
    files, blocks = installed_files(manifest, mode, config.get("experimental_reviewer") is True)
    clean = layout_of(config) == "plugin"
    if clean:  # SPEC-0071 rule 2: only the kept files (brief #1668, ADR-0695)
        files = [rel for rel in files if clean_kept(rel)]
        blocks = {rel: style for rel, style in blocks.items() if clean_kept(rel)}
    try:
        sources = (manifest.get("adopt") or {}).get("block_sources") or {}
        kept = {rel: 0 for rel in manifest.get("extendable") or {}}
        missing, differs = compare_tree(root, kit_root, files, blocks, sources, kept)
        if clean:
            state = clean_claude_state(root, kit_root, kit_version, mode)
            (missing if state == "missing" else differs).extend([] if state is None else [CLAUDE])
    except (OSError, UnicodeDecodeError, re.error):
        return {n: Result("cannot-check", "bad-response") for n in names}, kit_version
    return {
        "kit-version": Result("ok"),
        "vendored-missing": Result("fail", message=listing(missing)) if missing else Result("ok"),
        "vendored-differs": Result("fail", message=listing(differs))
        if differs
        else Result("ok", message=kept_lines(kept)),
    }, kit_version


PLUGIN = ".claude-plugin/plugin.json"
KIT_RELEASE = "/releases/latest"
RELEASE_TAG = re.compile(r"v?(\d+(?:\.\d+)*)")


def version_numbers(text: object) -> tuple[int, ...] | None:
    """The numbers of a dotted version (`0.59.0`, or a tag `v0.59.0`), else None."""
    found = RELEASE_TAG.fullmatch(text) if isinstance(text, str) else None
    return tuple(int(n) for n in found.group(1).split(".")) if found else None


def kit_repo(kit_root: Path) -> tuple[str | None, str]:
    """(OWNER/REPO of the kit, "") from the `repository` of the kit's plugin file, else (None,
    reason class)."""
    try:
        data = json.loads((kit_root / PLUGIN).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, "bad-response"
    url = data.get("repository") if isinstance(data, dict) else None
    if isinstance(url, dict):
        url = url.get("url")
    if not isinstance(url, str):
        return None, "bad-response"
    match = re.fullmatch(r"(?:https://|git@)github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?/?", url)
    return (match.group(1), "") if match else (None, "not-github")


def kit_behind_result(kit_root: Path | None, config: dict, api_dir: Path | None) -> Result:
    """`kit-behind` (brief #320 answer 1): the installed version against the newest release of the
    kit's repository, read with one GET. Older fails naming both; equal or newer (a checkout
    between releases) is ok; a release that cannot be read is cannot-check, never ok."""
    if kit_root is None:
        return Result("cannot-check", "no-kit-root")
    installed = config.get("version")
    if version_numbers(installed) is None:
        return Result("cannot-check", "bad-response")
    repo, why = kit_repo(kit_root)
    if repo is None:
        return Result("cannot-check", why)
    data, why = Reads(repo, api_dir).get("kit-release", KIT_RELEASE, not_found="no-release")
    if data is None:
        return Result("cannot-check", "release-unreadable" if why == "no-admin" else why)
    tag = data.get("tag_name") if isinstance(data, dict) else None
    newest = version_numbers(tag)
    if newest is None:
        return Result("cannot-check", "bad-response")
    mine = version_numbers(installed) or ()
    width = max(len(mine), len(newest))  # `1.0` and `1.0.0` are the same version
    mine, newest = mine + (0,) * (width - len(mine)), newest + (0,) * (width - len(newest))
    if mine < newest:
        shown = RELEASE_TAG.fullmatch(str(tag))
        return Result("fail", message=f" (installed {installed}, newest release {shown.group(1)})")
    if mine > newest:
        return Result("ok", message=" (newer than the newest release: a checkout between releases)")
    return Result("ok")


def kept_lines(kept: dict[str, int]) -> str:
    """The one report of the project's lines of each extendable file (brief #269 answer 2)."""
    shown = [f"{rel}: project lines kept: {n}" for rel, n in sorted(kept.items()) if n]
    return f" ({'; '.join(shown)})" if shown else ""


def seen_by_the_user(root: Path, name: str) -> bool:
    """A skill of the project or of the user (`~/.claude/skills`): a file-existence check only."""
    places = [root / ".claude" / "skills"]
    try:
        places.append(Path.home() / ".claude" / "skills")
    except (RuntimeError, KeyError):
        pass
    return any(in_skills_folder(place, name) for place in places)


def in_skills_folder(folder: Path, name: str) -> bool:
    return (folder / name / "SKILL.md").is_file()


PACK_MISSING = Result(
    "fail",
    message=" (missing: packs)",
    fix="pin a pack that holds the skill and passes `python3 scripts/agk/packs.py verify` "
    "(setting: packs.use), or remove the setting so the kit's own template is used "
    "(a change to agk.toml needs an ADR in the same pull request)",
)


def pack_skill(root: Path, pid: str, name: str) -> bool | None:
    """SPEC-0029 rules 1 and 2 by amendment 261 (SPEC-0077 rule 12; brief #2035, ADR-0842): None
    when PID names no pack of `[packs] use` (or a refused table), and for `agk` also no pack the
    lock holds, so today's reading stands; else whether the lock holds `skills/<NAME>/SKILL.md` of
    the pack and the pack passes `check_packs.problems` and `packs.verify`. Only the lock's
    verified folder counts, never an unlocked copy; nothing is printed (`Q-PE-1`)."""
    import check_packs
    import packs

    try:
        use = models.packs_settings(root)["use"]
    except CheckError:
        return None
    entry = next((e for e in packs.read_lock(root) or [] if e["id"] == pid), None)
    if pid not in {u["id"] for u in use} or (entry is None and pid == "agk"):
        return None
    if entry is None or check_packs.problems(root / check_packs.FOLDER / pid):
        return False
    label = f"rule 4: {check_packs.FOLDER}/{pid}:"
    if any(line.startswith(label) for line in packs.verify(root, use)):
        return False
    return f"skills/{name}/SKILL.md" in {f["path"] for f in entry["files"]}


def pack_ids(root: Path) -> list[str]:
    try:
        return [u["id"] for u in models.packs_settings(root)["use"]]
    except CheckError:
        return []


def engine_results(root: Path, kit_root: Path | None, config: dict) -> dict[str, Result]:
    """`[engines]` (SPEC-0029 rules 1 and 2): present, absent or missing; names the setting only.

    A skill is seen when its `SKILL.md` exists in the project's `.claude/skills/<name>/`, in the
    user's `~/.claude/skills/<name>/` or in the plugin's `skills/<name>/`; only the existence of
    the file is tested, nothing is read or printed. Other plugins' skills are not read (verify).
    A `<pack id>:<skill>` of a pack in use reads from its locked folder (`pack_skill`).
    """
    table = config.get("engines", {})
    out: dict[str, Result] = {}
    if not isinstance(table, dict):
        out["engines-keys"] = Result("fail")
        table = {}
    else:
        extra = [k for k in table if k not in ENGINE_KEYS]
        out["engines-keys"] = Result("fail" if extra else "ok")
    for key in ENGINE_KEYS:
        if key not in table:
            out[f"engine-{key}"] = Result("ok", message=" (absent: the kit's own template is used)")
            continue
        name = table[key]
        plugin, _, local = name.rpartition(":") if isinstance(name, str) else ("", "", "")
        found = pack_skill(root, plugin, local) if plugin and ENGINE_NAME.match(local) else None
        if found is not None:  # amendment 261: a skill of a pack in use, from its locked folder
            out[f"engine-{key}"] = Result("ok", message=" (present)") if found else PACK_MISSING
            continue
        if not isinstance(name, str) or not ENGINE_NAME.match(local) or plugin not in ("", "agk"):
            valid = isinstance(name, str) and ENGINE_NAME.match(local) and ":" in name
            out[f"engine-{key}"] = (
                Result("cannot-check", "plugin-unreadable")
                if valid
                else Result("fail", message=" (invalid)")
            )
            continue
        if not plugin and seen_by_the_user(root, local):
            out[f"engine-{key}"] = Result("ok", message=" (present)")
        elif kit_root is None:
            out[f"engine-{key}"] = Result("cannot-check", "no-kit-root")
        elif in_skills_folder(kit_root / "skills", local):
            out[f"engine-{key}"] = Result("ok", message=" (present)")
        else:
            out[f"engine-{key}"] = Result("fail", message=" (missing)")
    return out


def listing(paths: list[str]) -> str:
    shown = ", ".join(paths[:LIST_LIMIT])
    more = f" and {len(paths) - LIST_LIMIT} more" if len(paths) > LIST_LIMIT else ""
    return f" ({shown}{more})"


# --- the report -------------------------------------------------------------------------------


def read_config(root: Path) -> dict:
    agk_toml = root / "agk.toml"
    if not agk_toml.is_file():
        raise Refusal("agk.toml missing (path class agk.toml); this is not an agk target")
    try:
        return tomllib.loads(agk_toml.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Refusal("agk.toml is not readable TOML (path class agk.toml)", 3) from None


LICENCE_TABLE = "licence"
LICENCE_UNINSTALL = "/agk:uninstall (docs/guides/reference.md, Removing the kit)"


def grant_date(value: object) -> datetime.date | None:
    """`valid_until` as a date: a TOML date or a `YYYY-MM-DD` string; None otherwise."""
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    if isinstance(value, str):
        try:
            return datetime.date.fromisoformat(value.strip())
        except ValueError:
            return None
    return None


def grant_repository(value: object) -> str | None:
    """`owner/name` of the `repository` setting (a slug or a GitHub URL), lower case."""
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    match = re.search(r"github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?/?$", text)
    slug = match.group(1) if match else text.removesuffix(".git").strip("/")
    return slug.lower() if re.fullmatch(r"[^/\s]+/[^/\s]+", slug) else None


def licence_lines(root: Path, today: datetime.date | None = None) -> list[str]:
    """The licence grant of the project (brief #1419 answer 4, ADR-0596): a warning, never a block,
    when the `[licence]` table of agk.toml is missing, when its `repository` is not the `origin`
    remote or the remote cannot be read (an unknown origin is not a match), or after its
    `valid_until`, naming the uninstall step. None in the kit's own repository. Names the setting,
    never its value; no network."""
    if (root / "kit" / "manifest.json").is_file():
        return []
    try:
        config = tomllib.loads((root / "agk.toml").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return []
    table = config.get(LICENCE_TABLE)
    if not isinstance(table, dict) or not all(
        table.get(key) for key in ("grant", "repository", "valid_until")
    ):
        return [
            "warn licence-grant: agk.toml names no written grant of the AGK Proprietary Licence "
            "(setting: [licence] grant, repository, valid_until; see LICENSE-AGK)"
        ]
    lines: list[str] = []
    origin = origin_repo(root)
    named = grant_repository(table.get("repository"))
    if named is not None and origin is None:
        lines.append(
            "warn licence-grant: the granted repository could not be compared, the origin remote "
            "cannot be read (setting: [licence] repository; see LICENSE-AGK)"
        )
    elif named is None or named != (origin or "").lower():
        lines.append(
            "warn licence-grant: the granted repository is not the origin remote "
            "(setting: [licence] repository; see LICENSE-AGK)"
        )
    until = grant_date(table.get("valid_until"))
    day = today or datetime.datetime.now(datetime.UTC).date()
    if until is None or day > until:
        lines.append(
            "warn licence-grant: the grant has ended (setting: [licence] valid_until); stop using "
            f"AGK and remove it with {LICENCE_UNINSTALL}, see LICENSE-AGK"
        )
    return lines


# SPEC-0071 rule 2: the files of the manifest that a clean project keeps (git and GitHub read them
# only from the repository; `CLAUDE.md` is the short project file; `LICENSE-AGK`, brief #1419).
CLEAN_KEEPS = (".gitignore", "CLAUDE.md", "LICENSE-AGK", ".github/PULL_REQUEST_TEMPLATE.md")
CLEAN_KEEPS_UNDER = (".github/ISSUE_TEMPLATE/",)
CLEAN_TEMPLATE = "kit/templates/clean-claude.md"
CLAUDE = "CLAUDE.md"
LAYOUTS = ("installed", "plugin")
KIT_IN_REPOSITORY = "warn kit-in-repository: "


def layout_of(config: dict) -> object:
    """`[kit] layout` of agk.toml: `installed` when absent, else the value as written."""
    kit = config.get("kit")
    return kit.get("layout", "installed") if isinstance(kit, dict) else "installed"


def layout_result(config: dict) -> Result:
    """The `layout` line (brief #1668, ADR-0695): ok naming the layout, else a fail naming the
    setting, never the value."""
    value = layout_of(config)
    return Result("ok", message=f" (layout: {value})") if value in LAYOUTS else Result("fail")


def clean_kept(rel: str) -> bool:
    """A file of the manifest the clean layout keeps, but the short CLAUDE.md (SPEC-0071 rule 2)."""
    return rel in CLEAN_KEEPS and rel != CLAUDE or rel.startswith(CLEAN_KEEPS_UNDER)


def clean_claude_state(root: Path, kit: Path, version: str, mode: str) -> str | None:
    """None when CLAUDE.md is the short one of `CLEAN_TEMPLATE` (for init at the top of the file,
    the project's own rules below it; for adopt as the whole marked block, or as init's when it
    has no markers), else missing or
    differs. `{{project}}` is any one-line name; `{{kit_version}}` is the installed version."""
    path = root / CLAUDE
    if not path.is_file():
        return "missing"
    template = (kit / CLEAN_TEMPLATE).read_text(encoding="utf-8").rstrip("\n") + "\n"
    parts = template.replace("{{kit_version}}", version).split("{{project}}")
    pattern = re.compile("[^\n]+".join(re.escape(part) for part in parts))
    text = lf(path.read_bytes()).decode("utf-8")
    state, inner = find_block(text, "html") if mode == "adopt" else ("none", None)
    if state == "ok":
        return None if pattern.fullmatch(inner or "") else "differs"
    return None if state == "none" and pattern.match(text + "\n") else "differs"


def clean_layout(root: Path) -> bool:
    """True when `[kit] layout = "plugin"` in agk.toml (SPEC-0071 rule 2); unreadable is False."""
    try:
        config = tomllib.loads((root / "agk.toml").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return False
    return layout_of(config) == "plugin"


MANIFEST_REL = "kit/manifest.json"


def kit_in_repository_lines(root: Path, kit: Path | None = None) -> list[str]:
    """SPEC-0071 rule 7 (brief #1458, ADR-0616): in a clean project, one warning naming the path
    class of each kit manifest file (`verbatim`, `experimental`, `kit_tests`) found in it, other
    than rule 2's kept files; never a file's content. The manifest is the plugin's (`kit`, else
    the plugin `kit_root.kit_file` finds, ADR-0886). Nothing in an installed project; a warning,
    never a failure."""
    if not clean_layout(root):
        return []
    import kit_root  # noqa: PLC0415 - the one resolver, never the copy beside this file

    try:
        found = kit / "kit" / "manifest.json" if kit else kit_root.kit_file(root, MANIFEST_REL)
        manifest = json.loads(found.read_text(encoding="utf-8"))
        listed = [*manifest.get("verbatim", []), *manifest.get("experimental", [])]
        tests = str(manifest.get("kit_tests") or "").strip("/")
    except (OSError, UnicodeDecodeError, ValueError, AttributeError, TypeError, kit_root.Refused):
        return [
            KIT_IN_REPOSITORY + "cannot be checked, the plugin's kit manifest cannot be read "
            "(path class: kit/manifest.json)"
        ]
    classes = set()
    for rel in listed:
        if rel in CLEAN_KEEPS or rel.startswith(CLEAN_KEEPS_UNDER):
            continue
        if (root / rel).is_file():
            classes.add(rel.rsplit("/", 1)[0] + "/" if "/" in rel else rel)
    if tests and (root / tests).is_dir() and any(p.is_file() for p in (root / tests).rglob("*")):
        classes.add(tests + "/")
    if not classes:
        return []
    return [
        KIT_IN_REPOSITORY + "kit files are in this clean project, whose kit runs from the plugin "
        f"(path class: {', '.join(sorted(classes))}); remove them (SPEC-0071 rule 7)"
    ]


def grant_start_lines(root: Path) -> list[str]:
    """The grant's end at a session's start (SPEC-0071 rule 7, Q-S0071-3): the `valid_until` line
    of `licence_lines` when a `[licence]` table is present, else nothing; it never stops work."""
    try:
        table = tomllib.loads((root / "agk.toml").read_text(encoding="utf-8")).get(LICENCE_TABLE)
    except (OSError, UnicodeDecodeError, ValueError):
        return []
    if not isinstance(table, dict):
        return []
    return [line for line in licence_lines(root) if "valid_until" in line]


def no_kit(root: Path) -> bool:
    """True after a removal (answer 5): a git work tree with no agk.toml, no `[tool.agk]` stamp in
    pyproject.toml and none of the kit's files (KIT_TRACES)."""
    if (root / "agk.toml").exists() or not (root / ".git").exists():
        return False
    if any((root / rel).exists() or (root / rel).is_symlink() for rel in KIT_TRACES):
        return False
    pyproject = root / "pyproject.toml"
    try:
        text = pyproject.read_text(encoding="utf-8") if pyproject.is_file() else ""
    except (OSError, UnicodeDecodeError):
        return False
    return not re.search(r"(?m)^\[tool\.agk\]", text)


def render_no_kit(as_json: bool) -> str:
    if as_json:
        data = {"doctor": "none", "state": NO_KIT, "message": NO_KIT_TEXT, "checks": []}
        data["summary"] = {"ok": 0, "fail": 0, "cannot-check": 0}
        return json.dumps(data, indent=2, sort_keys=True) + "\n"
    return f"agk doctor none\n{NO_KIT}: {NO_KIT_TEXT}\nsummary: {NO_KIT}\n"


HASHES_REL = "kit/hashes.json"
PINNED_SETTING = "(setting: personal.plugin_version)"
NO_ROW = "kit/hashes.json has no row for the recorded version"
WINDOWS_PERMISSIONS = (
    "permissions: not checked on Windows; the state folder keeps the profile's permissions "
    "(rule 28)"
)


def plugin_hashes(root: Path) -> Path | None:
    """The plugin's `kit/hashes.json` by `kit_root.plugin_root` (brief #2142, ADR-0886): a sidecar
    and a clean project run the plugin's copy of this script, and only the plugin holds the table;
    None where no plugin is found (an installed project's own copy), never the copy beside this
    file."""
    import kit_root  # noqa: PLC0415 - the one resolver

    try:
        return kit_root.plugin_root(root) / HASHES_REL
    except kit_root.Refused:
        return None


def pinned_lines(root: Path, version: object, hashes: Path | None = None) -> list[str]:
    """SPEC-0041 rule 26: each pinned copy in the sidecar against `kit/hashes.json` for the
    recorded plugin version (the plugin's, `plugin_hashes`), its bytes as they are and with CRLF
    read as LF; a difference is reported, never its text and never the version (Q-1506-3: it does
    not fail the doctor)."""
    if not isinstance(version, str) or not version:
        return [f"pinned: not checked: no plugin version is recorded {PINNED_SETTING}"]
    hashes = hashes or plugin_hashes(root)
    try:
        if hashes is None:
            raise OSError(HASHES_REL)
        releases = json.loads(hashes.read_text(encoding="utf-8")).get("releases") or {}
    except (OSError, ValueError, AttributeError):
        return ["pinned: not checked: kit/hashes.json cannot be read (path class: kit/)"]
    row = releases.get(version) if isinstance(releases, dict) else None
    if not isinstance(row, dict):
        return [f"pinned: not checked: {NO_ROW} {PINNED_SETTING}"]
    verbatim = row.get("verbatim") or {}
    problems = []
    for rel in PERSONAL_PINNED:
        path = root / rel
        if not path.is_file():
            problems.append(f"pinned: {rel} is missing")
            continue
        data = path.read_bytes()
        seen = {hashlib.sha256(d).hexdigest() for d in (data, data.replace(b"\r\n", b"\n"))}
        if not seen & set(verbatim.get(rel) or ()):
            problems.append(f"pinned: {rel} differs from kit/hashes.json")
    return problems or [f"pinned: {len(PERSONAL_PINNED)} files match kit/hashes.json"]


def personal_line(root: Path, osname: str | None = None) -> tuple[int, str] | None:
    """On a sidecar (SPEC-0041 rule 1): the personal-mode line, the pinned files of rule 26 and,
    on Windows, rule 28's note, with the exit and no network read; None in team mode. A malformed
    `[personal]` table fails naming the setting."""
    try:
        table = personal_table(root)
    except CheckError as exc:
        return 1, f"refused: {exc}"
    except (OSError, ValueError):
        return 1, "refused: agk.toml cannot be read (setting: personal)"
    if table is None:
        return None
    lines = [
        f"personal mode: forge {table['forge']}, level {table['level']}, "
        f"disclosure {table['ai_disclosure']}",
        *pinned_lines(root, table.get("plugin_version")),
        *pack_stale_lines(root),
        *pack_server_lines(root),
    ]
    if (osname or os.name) == "nt":
        lines.append(WINDOWS_PERMISSIONS)
    return 0, "\n".join(lines)


def paused_report(root: Path) -> str | None:
    """The kit version when ROOT is paused (brief #348, ADR-0196), else None; reads agk.toml."""
    config = read_config(root)
    try:
        if not paused(root):
            return None
    except CheckError as exc:
        raise Refusal(str(exc)) from None
    return str(config.get("version") or "unknown")


def render_paused(version: str, as_json: bool) -> str:
    if as_json:
        data = {"doctor": version, "state": "paused", "message": RESUME, "checks": []}
        data["summary"] = {"ok": 0, "fail": 0, "cannot-check": 0}
        return json.dumps(data, indent=2, sort_keys=True) + "\n"
    return f"agk doctor {version}\npaused {PAUSED_LINE}: {RESUME}\nsummary: paused\n"


def paused_query(root: Path, ref: str | None) -> int:
    """`--paused`: one line, `agk paused` or `agk not paused` (exit 0), or a refusal; no `gh`."""
    try:
        state = paused(root, ref)
    except CheckError as exc:
        print(f"refused: {exc}")
        return 1 if "setting: paused" in str(exc) else 3
    print(PAUSED_LINE if state else "agk not paused")
    for line in grant_start_lines(root):
        print(line, file=sys.stderr)  # a warning at start, never a stop (SPEC-0071 rule 7)
    return 0


def run_checks(
    root: Path, repo: str | None, kit_root: Path | None, api_dir: Path | None
) -> tuple[list[dict], str]:
    config = read_config(root)
    results: dict[str, Result] = {}
    writers = [n for n in ISSUE_WRITERS if (root / ".github" / "workflows" / n).is_file()]
    reads = Reads(repo or origin_repo(root), api_dir)
    results.update(remote_results(reads, config, (root / REPORT_WORKFLOW).is_file(), writers))
    results["brief-finished"] = finished_result(reads)
    results["amendment-unapplied"] = amendment_result(root, config, reads)
    results["state-labels"] = state_labels_result(root, config, reads)
    results["brief-invalid-label"] = brief_invalid_label_result(root, reads)
    results["brief-broad-touches"] = broad_touches_result(root, reads)
    results["placeholder-team-reviewers"] = placeholder_result(root / "config" / "reviewers.yaml")
    results["placeholder-team-codeowners"] = placeholder_result(root / ".github" / "CODEOWNERS")
    results["origin-head"] = origin_head_result(root)
    results["layout"] = layout_result(config)
    results["drift-workflow-file"] = drift_file_result(root, config)
    mode = config.get("pr_mode", "strict")
    results["pr-mode"] = (
        Result("ok", message=f" (mode: {mode})") if mode in ("strict", "flow") else Result("fail")
    )
    kit, version = kit_results(root, kit_root, config)
    results.update(kit)
    results["kit-behind"] = kit_behind_result(kit_root, config, api_dir)
    results["router-wake"] = router_result(root, config)
    results.update(ci_results(root, config))
    results.update(engine_results(root, kit_root, config))
    results["actions-minutes"] = minutes_result(root, reads)
    results["auto-merge-setting"] = auto_merge_result(config)
    results["merge-queue-setting"] = merge_queue_result(config, reads.get("repo", "", raw=True)[0])
    results["model-routes"] = model_routes_result(root)
    results["always-full-infra"] = always_full_result(root)
    results["slot-schedule"] = slot_schedule_result(root, reads)
    results["design-ui-paths"] = design_ui_result(root, config)
    results["capacity"] = capacity_result(root, measure=api_dir is None)
    results["reviewer-slots"] = reviewer_slots_result(root)
    results["launch-adapter"] = launch_adapter_result(root)
    results["tier-use"] = tier_use_result(root, reads)
    results["review-ceiling"] = review_ceiling_result(root)
    results["slot-use"] = slot_use_result(root, reads)
    results["model-names"] = model_names_result(root)
    results["misplaced-settings"] = misplaced_settings_result(config)
    results["autopilot-settings"] = autopilot_settings_result(root)
    results["quality-settings"] = quality_settings_result(root)
    results["domain-settings"] = domain_settings_result(root)
    results["packs-settings"] = packs_settings_result(root)
    results["parts-settings"] = parts_settings_result(root)
    results["data-settings"] = data_settings_result(root)
    results["local-mode-switch"] = local_switch_result(reads, config)
    results["merger-variable"] = merger_variable_result(root, reads, config)
    results["actions-setting"] = actions_setting_result(root, reads, config)
    report = []
    for check, (severity, ok_text, fail_text, fix) in CHECKS.items():
        res = results[check]
        if res.status == "ok":
            message = ok_text + res.message
        elif res.status == "fail":
            message = fail_text + res.message
        else:
            message = f"cannot check ({res.reason})"
        entry = {"id": check, "severity": severity, "status": res.status, "message": message}
        entry["fix"] = fix
        if res.status == "cannot-check":
            entry["reason"] = res.reason
        report.append(entry)
    windows = windows_tools_result(sys.platform, shutil.which)
    if windows is not None:
        report.append(windows_tools_entry(windows))
    return report, version


def tidy_line(root: Path, reads: Reads) -> str | None:
    """`tidy: <n> finished worktrees; run session.py tidy` when more than TIDY_LIMIT linked
    worktrees are candidates of `session.py tidy` (brief #548, ADR-0272); with no more linked
    worktrees than that it reads nothing. Each read is one GET; a failed read keeps the item."""
    import session

    try:
        linked = [i for i in session.worktrees_of(root) if not i.main]
        if len(linked) <= TIDY_LIMIT:
            return None
        owner = (reads.repo or "").split("/", 1)[0]

        def pulls(branch: str) -> Any:
            name = "tidy-pulls-" + re.sub(r"[^A-Za-z0-9._-]", "-", branch)
            data, reason = reads.get(name, f"/pulls?head={owner}:{quote(branch)}&state=all")
            return None if reason else data

        items = session.tidy_items(root, pulls, session.live_records(root), root)
    except (CheckError, OSError):
        return None
    count = sum(1 for i in items if i.path and i.kept is None)
    return f"tidy: {count} finished worktrees; run session.py tidy" if count > TIDY_LIMIT else None


def full_seconds(record: dict) -> float | None:
    """The seconds of the record's `full` regression run, None without one."""
    for step in record.get("steps") or []:
        if isinstance(step, dict) and step.get("name") == "tests":
            for run in step.get("runs") or []:
                if isinstance(run, dict) and (run.get("name"), run.get("set")) == (
                    "full",
                    "regression",
                ):
                    seconds = run.get("seconds")
                    if isinstance(seconds, (int, float)) and not isinstance(seconds, bool):
                        return float(seconds)
                    return None
    return None


def read_record(path: Path) -> dict | None:
    """The prepush record as an object, None when it cannot be read."""
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return None
    return record if isinstance(record, dict) else None


def suite_lines(root: Path, path: Path) -> list[str]:
    """SPEC-0044 rule 7: the information line for a slow single-process full run of one record."""
    record = read_record(path)
    if record is None:
        return [NO_RECORD]
    seconds = full_seconds(record)
    try:
        limit, workers = impact.slow_suite_seconds(root), impact.workers_setting(root)
    except CheckError as exc:
        return [f"tests: {exc}"]
    if seconds is None or seconds <= limit or workers != 1:
        return []
    return [
        f"tests: the full suite took {round(seconds)} s in one process, more than "
        f"slow_suite_seconds ({limit} s); see the testing guide on workers "
        "(setting: testing.workers)"
    ]


def headroom(seconds: float) -> int:
    """SPEC-0044 rule 9: the suggested `proof_timeout`, ceil(n * 1.5 / 60) * 60 of the rounded run.
    The same formula is in `prepush.full_suite_warning` (ADR-0258); a test holds the two equal."""
    return math.ceil(round(seconds) * 1.5 / 60) * 60


def timeout_lines(root: Path, path: Path) -> list[str]:
    """SPEC-0044 rule 9: the `proof_timeout` suggestion from one record's full run, whatever the
    run took against the setting; nothing without a full run or a head, or for an unread record."""
    record = read_record(path)
    seconds = full_seconds(record) if record is not None else None
    head = record.get("head") if record is not None else None
    if seconds is None or not isinstance(head, str) or not head:
        return []
    try:
        limit = proof_timeout(root)
    except CheckError as exc:
        return [f"tests: {exc}"]
    except (OSError, UnicodeDecodeError, ValueError):
        return []
    return [
        f"tests: proof_timeout {limit} s; the recorded full suite took {round(seconds)} s "
        f"(record {head[:12]}); a value of about {headroom(seconds)} s leaves headroom "
        "(setting: proof_timeout)"
    ]


def record_lines(root: Path, path: Path) -> list[str]:
    """SPEC-0044 rules 7 and 9 for `--record FILE`: one `NO_RECORD` line, or both kinds of line."""
    lines = suite_lines(root, path)
    if lines == [NO_RECORD]:
        return lines
    return list(dict.fromkeys(lines + timeout_lines(root, path)))


def configured_test_found(root: Path, dirs: list[str], patterns: list[str]) -> bool:
    """Whether any file under a configured test folder matches a configured file-name pattern."""
    for folder in dirs:
        base = root / folder
        if not base.is_dir():
            continue
        for _here, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in SKIP_DIRS]
            if any(fnmatch.fnmatch(n, p) for n in filenames for p in patterns):
                return True
    return False


def frontend_count(root: Path) -> int:
    """The files matching `FRONTEND_PATTERNS` outside the folders a test walk skips (tree_walk)."""
    count = 0
    for here, dirnames, filenames in os.walk(root):
        rel_here = Path(here).relative_to(root).as_posix()
        dirnames[:] = walked_dirs("" if rel_here == "." else rel_here, dirnames)
        count += sum(1 for n in filenames if any(fnmatch.fnmatch(n, p) for p in FRONTEND_PATTERNS))
    return count


def frontend_lines(root: Path) -> list[str]:
    """SPEC-0044 rule 10: the stamped folders and patterns find no test while front-end tests are
    there. A malformed setting gives none here; the commands that read it refuse it by name."""
    try:
        cfg = load_config(root)
    except (CheckError, OSError, UnicodeDecodeError, ValueError):
        return []
    dirs, patterns = cfg.get("test_dirs"), cfg.get("test_patterns")
    if not (isinstance(dirs, list) and isinstance(patterns, list)):
        return []
    if not all(isinstance(i, str) for i in [*dirs, *patterns]):
        return []
    if configured_test_found(root, dirs, patterns):
        return []
    count = frontend_count(root)
    if count == 0:
        return []
    return [
        f"tests: test_dirs and test_patterns match no test file; {count} files match the "
        "front-end test patterns (setting: test_dirs)"
    ]


# Names of files that look like tests, whatever the configured patterns (brief #1154, ADR-0490).
TEST_LOOKING = ("test_*.py", "*_test.py", "*.test.*", "*.spec.*", "*_test.go")
OUTSIDE_SKIPPED = ("vendor",)
OUTSIDE_NAMED = 3


def outside_test_dirs_lines(root: Path) -> list[str]:
    """Brief #1154 answer 2: files that look like tests sit outside every `test_dirs` folder and
    match no `test_patterns`. Names up to three topmost folders. A malformed setting gives none
    here; the commands that read it refuse it by name."""
    try:
        cfg = load_config(root)
    except (CheckError, OSError, UnicodeDecodeError, ValueError):
        return []
    dirs, patterns = cfg.get("test_dirs"), cfg.get("test_patterns")
    if not (isinstance(dirs, list) and isinstance(patterns, list)):
        return []
    if not all(isinstance(i, str) for i in [*dirs, *patterns]):
        return []
    inside = [d.strip("/") for d in dirs]
    if any(d in ("", ".") for d in inside):
        return []
    found: set[str] = set()
    for here, dirnames, filenames in os.walk(root):
        rel_here = Path(here).relative_to(root).as_posix()
        rel_here = "" if rel_here == "." else rel_here
        if any(rel_here == d or rel_here.startswith(d + "/") for d in inside):
            dirnames[:] = []
            continue
        dirnames[:] = [d for d in walked_dirs(rel_here, dirnames) if d not in OUTSIDE_SKIPPED]
        for name in filenames:
            if not any(fnmatch.fnmatchcase(name, p) for p in TEST_LOOKING):
                continue
            if any(fnmatch.fnmatchcase(name, p) for p in patterns):
                continue
            found.add(rel_here or ".")
    top = sorted(
        d for d in found if not any(d.startswith(e + "/") for e in found if e not in (d, "."))
    )
    if not top:
        return []
    return [
        f"doctor: warning: test files outside test_dirs: {', '.join(top[:OUTSIDE_NAMED])}; "
        "fix: add them to test_dirs in agk.toml"
    ]


def governance_line(root: Path) -> str | None:
    """SPEC-0041 rule 31 (ADR-0639): the team-mode governance level in force, or None when unset.
    A refused `[governance]` table stops the doctor naming the setting, never the value."""
    try:
        level = governance_level(root)
    except CheckError as exc:
        raise Refusal(str(exc)) from None
    if level is None:
        return None
    return (
        f"governance level: {level} (the floor, the secret scan and no regression, "
        "runs at every level)"
    )


def secret_scan_line(
    in_wsl: bool | None = None, in_cloud: bool | None = None, local: bool = False
) -> str:
    """Whether gitleaks is on PATH and at which version (brief #632, ADR-0306). Missing inside
    WSL, the line names the setup's `gitleaks` step (brief #1450, ADR-0608); missing in a cloud
    session of a project with `execution = "local"` (LOCAL), the one setup-script line the owner
    adds, printed and never run (brief #1471); hosted and hybrid projects keep their line."""
    tool = shutil.which("gitleaks")
    if tool is None:
        if in_wsl is None:
            in_wsl = sys.platform.startswith("linux") and inside_wsl()
        if in_cloud is None:
            in_cloud = local and os.environ.get(REMOTE_RUNTIME) == "true"
        in_cloud = in_cloud and local
        fix = (
            f"run /agk:wsl again; it installs gitleaks {GITLEAKS_PIN}"
            if in_wsl
            else GITLEAKS_INSTALL + "; in a cloud session the owner adds this one line to the "
            "environment's setup script (verify: the environment setup script of the runtime), "
            "never a session: " + GITLEAKS_SETUP
            if in_cloud
            else GITLEAKS_INSTALL
        )
        return (
            "secret scan: gitleaks is not installed; prepush fails until it is (tool: gitleaks); "
            + fix
        )
    try:
        proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
            [tool, "version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False,
        )
        out = proc.stdout.strip().splitlines() if proc.returncode == 0 else []
    except (OSError, subprocess.SubprocessError):
        out = []
    version = out[0].strip().removeprefix("v") if out and out[0].strip() else "unknown"
    line = f"secret scan: gitleaks {version} is installed"
    if version != GITLEAKS_PIN:
        line += f"; the governance workflow pins {GITLEAKS_PIN}"
    return line


def deprecation_lines(root: Path) -> list[str]:
    """SPEC-0046 rule 11: the deprecation line of the retired run-folder keys, or none. A malformed
    `[testing]` table gives none here; the commands that read it refuse it naming the setting."""
    try:
        line = impact.run_folder_deprecation(root)
    except CheckError:
        return []
    return [line] if line else []


def unmapped_lines(root: Path) -> list[str]:
    """Brief #773 answer 5: the tracked files that would make a `balanced` selection full, at most
    UNMAPPED_SHOWN. A malformed `[testing]` table gives none here; the commands that read it refuse
    it naming the setting."""
    try:
        found = impact.uncovered(root)
    except CheckError:
        return []
    lines = [f"tests: unmapped: {p} (no entry, no test names it)" for p in found[:UNMAPPED_SHOWN]]
    more = len(found) - UNMAPPED_SHOWN
    return lines + ([f"tests: unmapped: and {more} more"] if more > 0 else [])


WHOLE_REFUSED = "tests: whole tests refused: {what} (setting: testing.whole_tests)"


def whole_lines(root: Path) -> list[str]:
    """Brief #1798 answer 2: `tests: whole tests <n>` for a set `[testing] whole_tests`, or one
    refusal naming the first bad entry by its place, never its value; nothing without the key."""
    try:
        table = impact.config_source(root).get("testing")
    except (OSError, UnicodeDecodeError, ValueError):
        return []
    if not isinstance(table, dict) or impact.WHOLE_KEY not in table:
        return []
    value = table[impact.WHOLE_KEY]
    if not isinstance(value, list) or not value:
        return [WHOLE_REFUSED.format(what="not a non-empty list")]
    for place, name in enumerate(value, start=1):
        if (
            not isinstance(name, str)
            or not impact._glob_ok(name)
            or any(c in name for c in "*?[]")
            or not (root / name).is_file()
        ):
            what = f"entry {place} is not a test file of the repository"
            return [WHOLE_REFUSED.format(what=what)]
    return [f"tests: whole tests {len(dict.fromkeys(value))}"]


STANDARDS_LINE = "warn standards: no pack for this stack yet (setting: stack record)"


def work_type_line(root: Path) -> tuple[str, bool]:
    """SPEC-0038 rule 5: the one work-type line and whether it fails; reads only agk.toml and the
    presence of the declared playbook."""
    value, problems = playbook_format.declaration(root)
    if problems:
        return f"FAIL work type: {problems[0]}", True
    if value is None:
        return "work type: none (no playbook)", False
    return f"work type: {value} (playbook {playbook_format.FOLDER}/{value}.toml)", False


def modules_lines(root: Path) -> list[str]:
    """Amendment 301 (brief #2360, ADR-0975): one `modules: <names>` line under the work type line
    when `[delivery] modules` names any; nothing when it is empty or refused (the work type line
    fails then, naming the setting)."""
    names = playbook_format.declared_modules(root)
    return [f"modules: {', '.join(names)}"] if names else []


def work_type_discovery_lines(root: Path) -> list[str]:
    """Brief #1757 (ADR-0735): one warning when discovery names a work type and `agk.toml`
    declares none, or one note when the declared one differs; never a value, no exit code."""
    value, problems = playbook_format.declaration(root)
    found = playbook_format.discovered_work_types(root) if not problems else {}
    if not found:
        return []
    if value is None:
        return [
            "warn work type: discovery names a work type that is not declared; the owner chooses"
            " it (setting: work_type)"
        ]
    if value not in found:
        return [
            "note work type: the declared work type differs from discovery; the declared one is"
            " kept (setting: work_type)"
        ]
    return []


def standards_lines(root: Path) -> list[str]:
    """Brief #1685 (ADR-0702): one warn line when the chosen runtime has no standards pack yet,
    by the gate runner's own reading; it changes no exit code."""
    import run_gates  # noqa: PLC0415 - only this line needs the runner

    try:
        stack = run_gates.no_pack(root)
    except (CheckError, OSError, UnicodeDecodeError, ValueError):
        return []
    return [STANDARDS_LINE] if stack else []


HELD_SECRETS = (
    "warn secrets: the baseline holds {n} committed secret {files}; follow"
    " docs/runbooks/leaked-secret.md, rotate and remove each, then lower it with"
    " run_gates.py --baseline (path class: config/agk-baseline/)"
)


def held_secret_lines(root: Path) -> list[str]:
    """Brief #1777 (ADR-0743): one warn line while the `secrets` baseline holds a line, naming
    the path class and the runbook, never a file or a value; it changes no exit code."""
    from gates import baseline  # noqa: PLC0415 - only this line needs the baseline

    try:
        held = baseline.read(root, "secrets") or {}
    except (OSError, UnicodeDecodeError):
        return []
    if not held:
        return []
    return [HELD_SECRETS.format(n=len(held), files="file" if len(held) == 1 else "files")]


def history_scan_lines(root: Path) -> list[str]:
    """Brief #1835 (ADR-0764): in an adopted project only, the state of the one whole-history
    secret scan read from its record (never running gitleaks); a warn line changes no exit code."""
    import history_scan  # noqa: PLC0415 - only this line needs the record's reader
    from gates import baseline  # noqa: PLC0415

    if not baseline.adopted(root):
        return []
    level, text = history_scan.state(root / history_scan.RECORD)
    return [f"{level} history-scan: {text}"]


HELD_LICENCES = (
    "warn licences: the baseline holds {n} {packages} whose licence is not on the allowed list;"
    " name them with python3 {kit}/gates/licences.py --names, then replace, remove or allow each"
    " by a project ADR (path class: config/agk-baseline/)"
)


def held_licence_lines(root: Path) -> list[str]:
    """Brief #1838 (ADR-0768): one warn line while the `licences` baseline holds a line, naming
    the count and the person's `--names` command, never a package; it changes no exit code."""
    import kit_root  # noqa: PLC0415 - only this line needs the `<kit>` form
    from gates import baseline  # noqa: PLC0415 - only this line needs the baseline

    try:
        n = sum((baseline.read(root, "licences") or {}).values())
    except (OSError, UnicodeDecodeError, ValueError):
        return []
    if not n:
        return []
    try:
        kit = kit_root.form(root)
    except kit_root.Refused as exc:
        raise Refusal(str(exc)) from exc
    packages = "package" if n == 1 else "packages"
    return [HELD_LICENCES.format(n=n, packages=packages, kit=kit)]


HELD_FLOOR = (
    "warn standards: the project's own {stack} configuration leaves {n} of the pack's rules or"
    " compiler options off; turn them on, or keep one off with an ADR, then lower it with"
    " run_gates.py --baseline (setting: standards.config)"
)
IDLE_PACK = "warn standards: the {stack} pack reads no file (setting: project_lint_paths)"


def held_floor_lines(root: Path) -> list[str]:
    """Brief #1837 (ADR-0766): one warn line per floor baseline file that holds a line, and one
    per pack that is on and reads no file; never a file, a rule or a value; no exit code."""
    import run_gates  # noqa: PLC0415 - only these lines need the runner
    from gates import baseline  # noqa: PLC0415

    out = []
    try:
        for file in sorted((root / baseline.FOLDER).glob("standards-*-floor.txt")):
            n = sum(baseline.parse(file.read_text(encoding="utf-8")).values())
            stack = file.stem.removeprefix("standards-").removesuffix("-floor")
            if n:
                out.append(HELD_FLOOR.format(stack=stack.removesuffix("-type"), n=n))
        out += [IDLE_PACK.format(stack=s) for s in run_gates.idle_packs(root)]
    except (CheckError, OSError, UnicodeDecodeError, ValueError):
        return out
    return out


def pack_stale_lines(root: Path) -> list[str]:
    """Brief #2045 (ADR-0848, SPEC-0077 rule 8): one warn line per stale date of a pack in use,
    with the date and `(verify)`; nothing when the table or a pack is refused (the `packs-settings`
    row or the `playbooks` step names it); no exit code."""
    import packs  # noqa: PLC0415 - only these lines read the packs

    try:
        return packs.stale(root)
    except (CheckError, OSError, UnicodeDecodeError, ValueError):
        return []


def pack_server_lines(root: Path) -> list[str]:
    """Brief #2044 (ADR-0845, SPEC-0077 rule 7): one warn line per `[packs] mcp` name no verified
    pack in use declares, never the name; nothing when the table is refused (the `packs-settings`
    row names it). Never reads or writes the runtime's server settings; no exit code."""
    import packs  # noqa: PLC0415 - only these lines read the packs

    try:
        return [packs.SERVER_LEFT_OUT for _ in packs.left_out(root)]
    except (CheckError, OSError, UnicodeDecodeError, ValueError):
        return []


KNOWLEDGE_TABLES = ("packs", "parts", "domain")  # brief #2135 (ADR-0883): the template's tables


def knowledge_table_lines(root: Path) -> list[str]:
    """Brief #2135 (ADR-0883): one note naming each knowledge table the project's `agk.toml` does
    not hold, whose reader's defaults apply; nothing when all are set or the file is unreadable
    (other rows report that). Never a warning, never a value, no exit code."""
    try:
        source = models.config_source(root)
    except (OSError, UnicodeDecodeError, ValueError):
        return []
    absent = [f"[{name}]" for name in KNOWLEDGE_TABLES if name not in source]
    if not absent:
        return []
    return [f"note: knowledge tables absent: {', '.join(absent)} (defaults apply)"]


def _count(n: int) -> str:
    return f"{n} problem" if n == 1 else f"{n} problems"


def design_import_lines(root: Path) -> list[str]:
    """SPEC-0037 rule 15 (amendment 161 item 6): one information line per imported version with
    its manifest and map state, from the checks of `design_import`; never a file or a value."""
    try:
        found = design_import.versions(root)
        states = design_import.inventory_states(root) if found else None
    except (CheckError, OSError, UnicodeDecodeError, ValueError):
        return ["design import: the imported versions cannot be read; check_design.py names why"]
    lines = []
    for version in found:
        rel = f"{design_import.IMPORTED}/{version}"
        folder = root / rel
        try:
            problems, listed = design_import._record_problems(folder, rel)
            if listed is None:
                text = "manifest cannot be read; map not checked"
            else:
                manifest = _count(len(problems)) if problems else "matches the files"
                pages = f"({len(listed)} pages)"
                if not (folder / design_import.MAP).is_file():
                    mapped = f"absent {pages}"
                else:
                    found_map = design_import._map_problems(folder, rel, listed, states, set())
                    state = _count(len(found_map)) if found_map else "complete"
                    mapped = f"{state} {pages}"
                text = f"manifest {manifest}; map {mapped}"
        except (CheckError, OSError, UnicodeDecodeError, ValueError):
            text = "cannot be read"
        clean = text.startswith("manifest matches the files; map ") and " problem" not in text
        tail = "" if clean else "; check_design.py names each problem"
        lines.append(f"design import: {version} {text}{tail}")
    return lines


def skill_lines(root: Path, kit_root: Path | None) -> list[str]:
    """SPEC-0048 rule 12: one line per skill the declared playbook names; none installs or fails."""
    path = playbook_format.selected(root)
    if path is None:
        return []
    out = []
    for name in playbook_format.skills(path, root):
        found = (
            seen_by_the_user(root, name)
            or (kit_root is not None and in_skills_folder(kit_root / "skills", name))
            or any(pack_skill(root, pid, name) for pid in pack_ids(root))  # brief #2035
        )
        out.append(f"skill: {name} {'present' if found else 'absent'}")
    return out


def summary(report: list[dict]) -> dict[str, int]:
    return {s: sum(1 for c in report if c["status"] == s) for s in ("ok", "fail", "cannot-check")}


def render_text(
    report: list[dict],
    version: str,
    tidy: str | None = None,
    extra: list[str] | None = None,
    scan: str | None = None,
    work: str | None = None,
    deprecation: list[str] | None = None,
    skills: list[str] | None = None,
    design: list[str] | None = None,
    licence: list[str] | None = None,
    governance: str | None = None,
    lost: list[str] | None = None,
    knowledge: list[str] | None = None,
) -> str:
    lines = [f"agk doctor {version}"]
    marks = {"ok": "ok", "fail": "FAIL", "cannot-check": "??"}
    for c in report:
        lines.append(f"{marks[c['status']]} {c['id']} {c['severity']} {c['message']}")
        if c["status"] == "fail":
            lines.append(f"  fix: {c['fix']}")
        elif c["status"] == "cannot-check":
            lines.append(f"  to check: {HINTS.get(c['reason'], HINTS['bad-response'])}")
    s = summary(report)
    # The information lines before the summary, in the order deprecation (SPEC-0046 rule 11),
    # secret scan (ADR-0306) and work type (SPEC-0038 rule 5); the suite lines of SPEC-0044
    # (`extra`) stay last, right before the summary (its rule 7's test).
    lines += [tidy] if tidy else []
    lines += lost or []  # brief #1738: a decision a hand merge left Proposed, a warning only
    lines += deprecation or []
    lines += licence or []  # the licence grant (ADR-0596), a warning only
    lines += [scan] if scan else []
    lines += [governance] if governance else []  # SPEC-0041 rule 31, after the secret scan
    lines += knowledge or []  # brief #2135 (ADR-0883): the absent knowledge tables, a note
    lines += [work] if work else []
    lines += skills or []
    lines += design or []  # SPEC-0037 rule 15: the imported versions, information only
    lines += extra or []
    lines.append(f"summary: {s['ok']} ok, {s['fail']} fail, {s['cannot-check']} cannot-check")
    return "\n".join(lines) + "\n"


def render_json(
    report: list[dict],
    version: str,
    tidy: str | None = None,
    extra: list[str] | None = None,
    scan: str | None = None,
    work: str | None = None,
    deprecation: list[str] | None = None,
    skills: list[str] | None = None,
    design: list[str] | None = None,
    licence: list[str] | None = None,
    governance: str | None = None,
    lost: list[str] | None = None,
    knowledge: list[str] | None = None,
) -> str:
    data: dict[str, Any] = {"doctor": version, "checks": report, "summary": summary(report)}
    if scan:
        data["secret_scan"] = scan
    if governance:
        data["governance_level"] = governance
    if work:
        data["work_type"] = work
    if knowledge:  # brief #2135 (ADR-0883)
        data["knowledge"] = knowledge
    if skills:
        data["skills"] = skills
        history = [s for s in skills if s.split(" ", 2)[1:2] == ["history-scan:"]]
        if history:  # brief #1835: the same text under its own key
            data["history_scan"] = history
    if design:
        data["design_import"] = design
    if tidy:
        data["tidy"] = tidy
    if lost:
        data["lost_record"] = lost
    if licence:
        data["licence"] = licence
    if extra or deprecation:  # `tests` carries the suite and deprecation lines, as before
        data["tests"] = (extra or []) + (deprecation or [])
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def exit_code(report: list[dict]) -> int:
    if any(c["status"] == "fail" and c["severity"] == "error" for c in report):
        return 1
    if any(c["status"] != "ok" for c in report):
        return 4
    return 0


def parse_args(args: list[str]) -> dict | None:
    options: dict = {"repo": None, "kit": None, "api": None, "json": False, "root": None}
    options.update(paused=False, ref=None, record=None)
    i = 0
    while i < len(args):
        arg = args[i]
        if arg in ("--json", "--paused"):
            options[arg[2:]] = True
            i += 1
        elif arg in ("--repo", "--kit-root", "--api-dir", "--ref", "--record") and i + 1 < len(
            args
        ):
            key = {"--repo": "repo", "--kit-root": "kit", "--api-dir": "api", "--ref": "ref"}.get(
                arg, "record"
            )
            options[key] = args[i + 1]
            i += 2
        elif not arg.startswith("-") and options["root"] is None:
            options["root"] = arg
            i += 1
        else:
            return None
    others = options["json"] or options["repo"] or options["kit"] or options["api"]
    others = others or options["record"]
    if options["ref"] is not None and not options["paused"] or options["paused"] and others:
        return None
    return options


def own_root() -> Path:
    """With no ROOT: the working folder, or outside every repository the clone `AGK_PROJECT` names
    (brief #2545, ADR-1035); a wrong one is this script's one-line refusal."""
    try:
        return work_root()
    except CheckError as exc:
        raise Refusal(str(exc)) from None


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    options = parse_args(list(sys.argv[1:] if argv is None else argv))
    if options is None:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        root = Path(options["root"]) if options["root"] else own_root()
        if not root.is_dir():
            raise Refusal("ROOT is not a directory (path class: the target root)")
        if options["paused"]:
            return paused_query(root.resolve(), options["ref"])
        personal = personal_line(root.resolve())
        if personal is not None:
            print(personal[1])
            return personal[0]
        governance = governance_line(root.resolve())
        if no_kit(root.resolve()):
            sys.stdout.write(render_no_kit(options["json"]))
            return 0
        held = paused_report(root.resolve())
        if held is not None:
            sys.stdout.write(render_paused(held, options["json"]))
            return 0
        report, version = run_checks(
            root.resolve(),
            options["repo"],
            Path(options["kit"]) if options["kit"] else None,
            Path(options["api"]) if options["api"] else None,
        )
        api = Path(options["api"]) if options["api"] else None
        reads = Reads(options["repo"] or origin_repo(root.resolve()), api)
        tidy = tidy_line(root.resolve(), reads)
        lost = lost_record_lines(root.resolve(), reads)
        extra = record_lines(root.resolve(), Path(options["record"])) if options["record"] else []
        extra = (
            extra
            + frontend_lines(root.resolve())
            + outside_test_dirs_lines(root.resolve())
            + unmapped_lines(root.resolve())
            + whole_lines(root.resolve())
            + main_folder_lines(root.resolve())
            + line_ending_lines(root.resolve())
            + machine_wsl_lines(root.resolve())
            + device_level_lines(root.resolve())
            + kit_in_repository_lines(
                root.resolve(), Path(options["kit"]) if options["kit"] else None
            )
        )
        licence = licence_lines(root.resolve())
        deprecation = deprecation_lines(root.resolve())
        scan = secret_scan_line(local=read_config(root.resolve()).get("execution") == "local")
        work, work_failed = work_type_line(root.resolve())
        skills = modules_lines(root.resolve())  # amendment 301: under the work type line
        skills += skill_lines(root.resolve(), Path(options["kit"]) if options["kit"] else None)
        skills += work_type_discovery_lines(root.resolve())
        skills += standards_lines(root.resolve())
        skills += held_secret_lines(root.resolve())
        skills += history_scan_lines(root.resolve())
        skills += held_licence_lines(root.resolve())
        skills += held_floor_lines(root.resolve())
        skills += pack_stale_lines(root.resolve())
        skills += pack_server_lines(root.resolve())
        design = design_import_lines(root.resolve())
        knowledge = knowledge_table_lines(root.resolve())
    except Refusal as exc:
        print(f"refused: {exc}")
        return exc.code
    except OSError:
        print("error: cannot read the target (path class: the target root)")
        return 3
    sys.stdout.write(
        (render_json if options["json"] else render_text)(
            report,
            version,
            tidy,
            extra,
            scan,
            work,
            deprecation,
            skills,
            design,
            licence,
            governance=governance,
            lost=lost,
            knowledge=knowledge,
        )
    )
    return 1 if work_failed else exit_code(report)


if __name__ == "__main__":
    sys.exit(main())
