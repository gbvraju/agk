# ADR-0937: In solo mode the steward merges the first setup pull request on the person's chat yes once its checks are green (REQ-072)

- Status: Proposed
- Date: 2026-12-01
- Deciders: maintainers (the owner's direction in the steward chat, 2026-12-01T19:32Z: "Yes, file the setup merge brief with amendments 275 and 276")
- Related: brief #2269, brief #2186 (ADR-0908), brief #2229 (ADR-0920), brief #2250 (ADR-0930), brief #1358 (ADR-0570), SPEC-0039 rule 8, SPEC-0059 rule 11, SPEC-0065, SPEC-0041 rule 1, amendments 275 and 276, plan #661
- Requirements: REQ-072

Protected classes: `constitution/`, `scripts/agk/`, `.claude/`, `skills/`, `tests/kit/`, `agk.toml`, `config/`, `tests/kit_dev/`

## Context

The first live run of a new project on 0.67.0 made two setup pull requests, and the person merged the first on
GitHub's website: `setup.py settings` refused while the default branch had no `agk.toml`, and nothing in the kit could
merge a first install. The default branch has no `config/reviewers.yaml` (no listed verdict author), no conductor runs
yet, `--owner` is refused in an agent session, and the steward's guard denied every `merge_cleared` form. Principle 2
allowed only the conductor's merge.

## Decision

1. **One setup pull request.** With no `agk.toml` on the default branch and the working tree on the `agk/install`
   branch, whose every change from the default branch adds a file, `setup.py settings --yes` writes the choices into
   that branch's `agk.toml` and its project ADR beside it and prints `git add -A` and the title `Set up AGK: the
   workforce and your choices`. Another branch is refused as before; a changed or deleted tracked file is refused
   naming the working tree. With `agk.toml` on the default branch nothing changes.
2. **The setup form.** `merge_cleared.py --setup --pr <n> <sha>` merges only when the default branch holds no
   `agk.toml`; the pull request is open, not a draft, from `agk/install` at `<sha>`; its files are only those
   `kit/manifest.json` installs (any layout), `agk.toml`, `config/reviewers.yaml` and one project settings ADR; the
   head's `agk.toml` is solo with `[steward] run_setup` on (unset: on); its reviewers file lists exactly one person,
   the signed-in login; every check reported on the head is `success` and every `required_checks` name reported; in
   local mode `evidence.py check --head <sha>` passes; the person's yes names this head (the steward's `Owner lift:`
   post read by `owner_lifted` with `approvals = "chat"`, else the person's own typed `Owner lift: #<n> <sha>`); and
   the would-be merge of the fetched default branch and the head succeeds. Else one `held:` or `refused:` line names
   the rule or setting and nothing merges. It merges with the kit's one method, squash, pinned to the head, as the
   signed-in account, and posts one `Merged:` comment ending `Who: AGK`.
3. **The guard.** `steward_guard.py` allows exactly `python3 <the kit's own merge_cleared.py> --setup --pr <n>
   <sha>`, a regular file, those words in that order, in solo mode with `run_setup` on and not under
   `AGK_STEWARD_START=conductor`; every other form, `--owner`, `gh pr merge` and the REST merge stay denied, as a
   table test proves.
4. **The ask.** `/agk:setup` waits with `session.py watch --pr <n> --until-event`, asks one plain question, records
   the yes with `steward_owner.py ask` and `approve`, runs the setup form and explains each held line plainly.
5. **Principle 2** gains the second exception, in the owner's words of the brief's `Q-1` reading.

6. **The test map.** `agk.toml`'s `[[testing.map]]` entries of `merge_cleared.py` and `setup.py` name the two new
   test files, so a change to either selects them (`agk.toml` is named for that alone).

7. **The rule budget.** Principle 2's new sentence (28 words) and the steward's line (3 words) are recorded in
   `config/rule-budget.txt`; the total is 31 words over ADR-0874's ceiling. The maintainers answered `Q-2269-3` with
   (a): the ceiling (`CEILING` in `tests/kit/test_rule_budget.py`) rises by 31 words, from 14878 to 14909, for this
   constitutional sentence alone; rule lines stay at 194 and the budget only goes down again from here.

## Consequences

A solo business user answers one question in the chat instead of merging on GitHub's website, and setup makes one
pull request instead of two. Team mode, `run_setup = false` and personal mode keep today's path. Once the install is
merged the setup form refuses for ever, and later settings changes go through the conductor. SPEC-0039 rule 8 and
SPEC-0059 rule 11 change by amendments 275 and 276, applied on the spec approvers' lines.

## Alternatives

- Let the steward run `--owner`: rejected, it is the owner's own merge and must stay refused in any session.
- Ask the person to merge on GitHub: rejected, it is the step the live run showed a business user cannot take.

## Residual

- 2026-12-01: the merge method is squash, the one value `[flow] auto_merge_method` accepts (`auto_merge_setting`);
  the brief's "default merge commit" does not exist in the code.
- 2026-12-01: `tests/kit_dev/test_distribution.py` names the setup skill's second script, `merge_cleared`.
- 2026-12-01: `/agk:init` writes into the working tree and makes no branch; the steward makes `agk/install` before it
  (the skill's text), the one name both answers read.
