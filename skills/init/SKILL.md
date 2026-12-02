---
name: init
description: Install the agk kit into an empty repository (agk init). Writes new files only; never commits or pushes.
disable-model-invocation: true
argument-hint: "[target directory, default .]"
---
<!--
SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
SPDX-License-Identifier: LicenseRef-AGK-Proprietary
AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
-->

# /agk:init

Install the kit into an empty repository. Run the script of the same name from the plugin root; it refuses rather than
overwrite, and writes nothing when any file conflicts.

1. Preview, with the target directory (the current directory when none is given):

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/init.py" . --dry-run
   ```

2. Show the output to the user. Run it again without `--dry-run` only after the user agrees:

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/init.py" .
   ```

   If it refuses because the plugin's kit files are not those of a release, show the message and the printed plugin
   settings entries and stop: the person installs the plugin at that release's tag (the `ref` of the agk marketplace
   entry), then runs `/agk:init` again.

   The layout follows the `Layout:` line of `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/setup.py" plan` (brief
   #2268, ADR-0936), said to the person before either command. Add `--layout plugin` to both commands exactly when
   that line reads `Layout: clean` (no kit file in the product, SPEC-0071 rule 2), and never otherwise. When it reads
   `Layout: installed (the clean layout waits for its trial)`, ask the person first, as the steward's guide says
   (`docs/guides/steward-first-run.md`, The layout), and install only on "add now": never fall back to the installed
   layout without that answer. `--layout plugin` still refuses, naming the proof, outside local mode or before the
   rehearsal is accepted; show a refusal as it is and stop.

3. Show the printed branch rules, scanner exclusions and plugin settings entries as they are. Do not apply any of them.

Do not commit, push or merge. Do not set a spec `Approved` or an ADR `Accepted`. Stop after reporting what was created.
