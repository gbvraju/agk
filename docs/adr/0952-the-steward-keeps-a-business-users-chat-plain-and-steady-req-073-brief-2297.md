# ADR-0952: In a project the steward keeps a business user's chat plain and steady (REQ-073)

- Status: Proposed
- Date: 2026-12-02
- Deciders: maintainers (the owner's direction in the steward chat, 2026-12-02T08:48Z: "Yes, file the business chat brief with amendment 292"; amendment 292 approved on the brief)
- Related: brief #2297, brief #1583 (ADR-0663), brief #1584 (ADR-0664), ADR-0582, brief #548 (ADR-0272), brief #1411 (ADR-0594), brief #2272 (ADR-0938), SPEC-0066 rule 3 (amendment 292), SPEC-0059 rules 2 and 6, SPEC-0062 rule 5, SPEC-0065 rule 13, SPEC-0041 rule 1, plan #661
- Requirements: REQ-073

Protected classes: `scripts/agk/`, `.claude/`, `docs/guides/`, `tests/kit/`

## Context

The first live run of a new project on 0.67.0 (2 December; solo, local, WSL) showed the steward built for technical
sessions that restart and own their worktrees, not for one person in a live chat: it stopped three times for a yes
to update a clean folder after the person's own merges, showed raw command output, ended after almost every answer,
named no working copy after `/agk:wsl`, left four helper worktrees beside the project and left a kit fault report in
a temporary folder for the person to copy.

## Decision

1. **A clean folder updates on its own** (SPEC-0066 rule 3 by amendment 292). `common.clean_update` fast-forwards
   the main folder (`git merge --ff-only origin/<default branch>`) only on the default branch, with no uncommitted
   tracked change and `HEAD` an ancestor of `origin/<default branch>`, and returns `updated: <n> commits from GitHub
   (your latest merge)`. Git itself refuses to overwrite an untracked file; an untracked file the pull does not touch
   does not stop it. `steward.py start` and `steward.py branch` print that line and go on; every other case keeps
   today's `branch:` line and the person's yes. `branch_check` and the start hook stay print-only.
2. **No raw output** (voice rule 10). The voice guide gains rule 10, and `steward_voice.py check` refuses a reply with
   a line that reads as command output: a shell prompt, `make: ***`, `FAIL`, `FAILED` or `ERROR` at a line's start,
   a Python traceback, a JSON or table row, a temporary-folder path. A command the person must run goes in a fenced
   block right after the one line that says why; that block is skipped by rules 8 and 10, and a block without its
   why line is refused. The brief named it rule 9, which the guide already holds (lists go to the board), so it is
   rule 10. What the runtime shows of its own tool calls is the runtime's `(verify: the setting that folds it)`.
3. **Stays open while the person is there.** The role file: with the person, `end` only when they are done, leave or
   have no next step, never after each answer; a start with `AGK_STEWARD_START=conductor` still ends when its queue
   is empty (SPEC-0059 rule 2).
4. **One working copy.** `steward.py start --wsl-state <file>` reads `/agk:wsl`'s state and prints `working copy:
   <project_dir>; this folder <folder> follows it` first, or `working copy: not read`; without the option there is
   no line. This folder is brought up to date by decision 1, and uncommitted work in it is named and kept.
5. **Helper folders are tidied.** `session.py tidy --apply --helpers` limits ADR-0272's tidy to the steward's helper
   worktrees (`agk-setup-settings`, `agk-vision`, `agk-design`, `agk-proto`): on any branch, merged only (a closed
   one is kept), no idle wait; a locked, dirty or running one is kept as before, never `--force`. The first-run guide
   runs it at each start and after a change of the steward's merges.
6. **A kit fault is shown, then sent on a yes.** The first-run guide: draft with `steward_owner.py defect` (its
   outbound guard), show at most five lines in the chat, post with `--post` on a yes; never a temporary file. The
   role file sends `updated:`, `working copy:`, helper folders and kit faults to that guide, and stays at its rule
   budget (1065 words, ADR-0874) by moving its `Kit defects` pointer into the guide and shortening four sentences.

## Consequences

No stop for a yes after the person's own merges; replies carry no raw output; one session per conversation; one
named working copy; no stray helper folders; a fault report stays in the chat. No new setting, label, check or
workflow. Personal mode: decision 1 runs in the sidecar's folder; `defect` only prints there, as today.

## Alternatives

- Update any branch the steward made (`Q-2297-1`): rejected, the default branch only is the conservative reading.
- Run the tidy inside `steward.py start`: rejected, one GitHub read per worktree at every start; the guide runs it.

## Residual

- 2026-12-02: `../agk-<name>` folders the steward made other than the four named ones are not known to the code;
  they stay with ADR-0272's builder tidy (`Q-2297-3`).
- 2026-12-02: where `/agk:wsl` keeps its state file is the person's; the steward passes it with `--wsl-state`.
