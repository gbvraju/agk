# ADR-1003: Every release tag makes and checks its evidence pack and bill and keeps them as one artifact

- Status: Proposed
- Date: 2026-12-16
- Deciders: maintainers (the owner's yes on the gap plan, brief #2431, 2026-12-10T10:48Z)
- Related: ADR-0343, ADR-0349, ADR-0505, ADR-0133, SPEC-0052, SPEC-0054, REQ-059, REQ-061, brief #2431, brief #2411, plan #661
- Requirements: REQ-059, REQ-061

Protected classes: `.github/`, `tests/kit_dev/`, `tests/kit/`, `agk.toml`, `config/`, `docs/specs/`, `docs/runs/`

## Context

`scripts/agk/release_pack.py` (SPEC-0052, ADR-0343) makes and checks a release's evidence pack, and `scripts/agk/sbom.py`
(SPEC-0054, ADR-0349) makes and checks a CycloneDX bill of a ref, but no workflow, skill or guide step runs either:
`.github/workflows/agk-tag.yml` runs only `check_tag.py` on a pushed `v*` tag and uploads nothing, and
`git grep -c release_pack .github` gives 0. SPEC-0052 rules 2 and 11 and `Q-S0052-3` left making the pack at the tag to
a later change with the owner's yes for the workflow; SPEC-0054 rule 9 kept a bill out of every upload. The owner gave
that yes on the gap plan and approved amendments 314 and 315 (2026-12-10). A workflow change writes its own ADR
(session rule 36).

## Decision

1. **The steps.** After `Check the tag`, each only when its outcome is `success` and `scripts/agk/release_pack.py`
   exists: `Make the evidence pack` (`GH_TOKEN`, GET reads only) runs `release_pack.py make` into
   `$RUNNER_TEMP/evidence` and then `release_pack.py check` on the tag's folder; `Make the bill of materials` runs
   `sbom.py make --ref <tag>` to `$RUNNER_TEMP/evidence/bom.cdx.json` and then `sbom.py check`; `Keep the evidence`
   uploads `$RUNNER_TEMP/evidence/` with the SHA-pinned `actions/upload-artifact` (v7.0.2, the pin of
   `product-report.yml`) as `agk-evidence-<tag>`, `retention-days: 90`, `if-no-files-found: error`; `Record the
   digests` writes the SHA-256 of `pack.json` and of `bom.cdx.json` to the run's summary, the copy of the index kept
   outside the pack (SPEC-0052's third residual).
2. **Permissions.** The workflow's block becomes `contents: read`, `issues: write`, `actions: read` and `checks: read`:
   the reads `make` needs for the tagged commit's check runs and jobs `(verify: the least set against GitHub's
   documentation on the first tag run)`. No write is added; the artifact upload goes through the runner's own service,
   not the token `(verify)`. A read the token lacks makes that part `unknown`, never a pass.
3. **A failure.** A `make` or `check` that fails fails the job with its own line and skips the later steps; it opens no
   issue (the `agk-release` issue stays the tag check's alone) and the tag is never moved or deleted. Nothing is
   attached to a release, committed or posted.
4. **The amendments.** Amendment 314 changes SPEC-0052 rules 2 and 11 and amendment 315 changes SPEC-0054 rule 9, word
   for word as the owner approved them; no other rule changes.
5. **The proposal.** The builder commits the whole file at `.agk/workflow-proposals/agk-tag.yml`; the owner applies it
   with `/agk:workflow-apply <pr>` before the merge (ADR-0505). The job keeps the `AGK_ACTIONS` gate of brief #2411.
   `agk-tag.yml` stays kit-only (not in `kit/manifest.json`): projects get nothing new and no setting is added.
6. **The test.** `tests/kit_dev/test_tag_pack.py` reads the proposal while it waits, else the installed file, and fails
   when the workflow drops either `make`, either `check`, the upload, the gate or the digests, or gains a write; it runs
   the steps' commands on a fixture tag with saved responses. The map file `tests/kit/testing-map/brief-2431.toml`
   adds it to `release_pack.py` and `sbom.py` (`[testing] map_dir`, ADR-1012), and `config/signals.toml` gives the
   decision the row `releases-with-pack` (ADR-1018).
   `tests/kit/test_scorecard.py`'s rule that no workflow names `release_pack` now excepts `agk-tag.yml` alone, the
   change of SPEC-0052 rule 11 by amendment 314; no gate, prepush step or other workflow may run it. The workflow's
   header says why its artifact keeps 90 days rather than 7 (brief #283's retention default).

## Consequences

Every release from the next tag has a checked evidence pack and CycloneDX bill, kept 90 days with their digests in the
run's summary, for a few seconds of the tag job and one small artifact. Under `execution = "local"` no workflow runs and
a person runs the same two `make` commands. The pack's dependency scan still reads `not run` until SPEC-0054 build (e).

## Residual

- Q-B8-1 (2026-12-16): the pack is kept as a workflow artifact, the owner's default; attaching it to the GitHub release
  needs `contents: write` and its own brief.
- Q-B8-2 (2026-12-16): 90 days drops the evidence of older releases; a longer keep is the release attachment of Q-B8-1.
- Q-2431-1 (2026-12-16): the owner applies the proposal with `/agk:workflow-apply <pr>` before the merge.
