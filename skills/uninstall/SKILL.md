---
name: uninstall
description: Pause the agk kit, or remove it in one reviewable branch (agk uninstall). A dry run by default; never commits, pushes or changes GitHub settings.
disable-model-invocation: true
argument-hint: "[--pause] [--remove-docs] [--handover] (target directory, default .)"
---
<!--
SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
SPDX-License-Identifier: LicenseRef-AGK-Proprietary
AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
-->

# /agk:uninstall

Pause the kit first, or remove it. Both are a dry run until the person agrees; `--write` then makes one new branch in
the repository and writes the change there, uncommitted. The removal deletes only the kit files that still match a
released copy, lists every kit file the project changed, keeps the project's own work (requirements, ADRs, specs,
briefs, the vision, design documents, the tests) and prints, never does, what to undo on GitHub.

Run the plugin's `uninstall.py` (from the plugin root or a kit checkout, SPEC-0008 rule 4) whatever kit version the
project was installed at: it reads every release row of `kit/hashes.json`. An installed project has no `uninstall.py` of
its own; never upgrade the project first.

1. To pause (no check blocks, no session acts, nothing is deleted), preview:

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/uninstall.py" . --pause
   ```

   Show the output. Only after the person agrees, build the branch:

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/uninstall.py" . --pause --write
   ```

2. To remove, preview (add `--remove-docs` when the person asks which of the project's own documents they could delete
   by hand; the tool never deletes them):

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/uninstall.py" .
   ```

   Show the output: the files to delete, the files to edit, every `changed` kit file (kept for the person to decide)
   and the GitHub list. Only after the person agrees, build the branch:

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/uninstall.py" . --write
   ```

   In a clean project (`[kit] layout = "plugin"` in `agk.toml`), the removal also takes out `LICENSE-AGK` and the short
   `CLAUDE.md`, and keeps every record (the specs and decisions too) unless the person names it: add one
   `--agreed <path>` for each record or folder that the owner and the customer agreed in writing to remove. It then
   prints the history clean-up with its checklist: show it whole, and never run it, force-push or change a GitHub
   setting; those are the repository owner's acts.
   At the end of a project, when the person replaces the history and hands the repository over, add `--handover` to
   both commands. It prints no ADR skeleton and instead the hand-over checklist, in order: stop the sessions, a mirror
   backup, the ruleset (an admin's act), one fresh commit pushed to the default branch, and a cleanup script in bash and
   PowerShell. Each line is the person's act: show it whole, and never run any of it.
3. Show the `breaks:` lines (kept lines that run or import a removed path, the person's to fix), the `keep:` docs the
   code reads, the `names:` the kit left in the code (a report, never applied) and the `check:` command, which the
   person runs after the removal.
4. Show the printed protected classes and the ADR skeleton (none with `--handover`). Write no ADR and edit no protected path yourself: the
   pull request needs an ADR that the maintainers decide. The person commits the branch, pushes it and opens one pull
   request, which git can revert.
5. Show the GitHub list (the ruleset by name, the labels, the issues, the plugin removal command). Each is a person's
   act with admin rights; do none of them.

Do not commit, push or merge. Do not delete a file the output lists as `changed` or `remove by hand`.
