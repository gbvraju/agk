# ADR-1008: A workflow of its own scans the kit's bill with a pinned OSV-Scanner and keeps one issue

- Status: Proposed
- Date: 2026-12-13
- Deciders: maintainers (the owner's yes on the gap plan, brief #2434, 2026-12-10T10:48Z)
- Related: ADR-0349, ADR-0171, ADR-0505, SPEC-0054, REQ-061, brief #2434, brief #811, brief #1596, plan #661
- Requirements: REQ-061

Protected classes: `.github/`, `tests/kit_dev/`, `agk.toml`

## Context

SPEC-0054 builds (b) and (c) give the kit a bill of materials (`sbom.py make`) and a reader of a scanner's result
(`sbom.py findings`), but no workflow scans anything: `git grep -i osv -- .github` gives 0 matches, and the residual of
SPEC-0054 (due 2027-01-31) says nothing scans the components until build (d) lands. Rule 9 leaves build (d), the one
workflow change, to the owner's yes in its brief and to its own ADR (session rule 36); ADR-0349 excludes it.

## Decision

1. **A workflow of its own.** `.github/workflows/dependency-scan.yml` (name `dependency-scan`) runs on each push to
   the default branch, once a week (Mondays 05:17 UTC) and by hand, guarded by
   `github.ref_name == github.event.repository.default_branch`, with `contents: read` and `issues: write` only and one
   concurrency group per ref that cancels an older run. It is never the `governance` job, never a required check and in
   no ruleset (rule 6). Its actions are SHA-pinned (rule 1).
2. **The pinned scanner.** OSV-Scanner `2.7.1`, the linux x64 release binary, pinned once at job level by
   `OSV_SCANNER_VERSION` and `OSV_SCANNER_SHA256`, so `sbom.py` lists it as a `scanner` component and it scans itself.
   ADR-0171's form: a cached copy keyed on version and digest is used only when it matches; a failed download prints
   one plain line and fails the run; `sha256sum --check --strict` runs before the binary first runs (`Q-2434-1`).
3. **The steps.** `sbom.py make --ref "$GITHUB_SHA"`, then the scanner on that `bom.json` with every package in a JSON
   result (`--all-packages`, so a pin with no advisory is named and not listed `unknown`), then `sbom.py findings`.
   The scanner's exit 0 (no finding) and 1 (findings) go on; any other exit, the database out of reach among them,
   fails the run and leaves the issue as it is.
4. **The one issue (rule 8).** The open issues labelled `agk-supply-chain` titled
   `Known weaknesses in pinned components` are listed and the lowest number is kept. With findings it is edited, or
   created with its label (`|| true` on the label, as metrics does). With none, an open one's body becomes
   `no known weakness at <short SHA>` followed by rule 7's counts and its `unknown` components, so the body is never a
   clean report while a component is unknown; none is created. With an unreadable result, an open one's body becomes
   `unknown: the scan result cannot be read` and the run fails (rule 7). A body over 65536 characters fails the run and
   is not cut. Nothing else is posted; the bill and the result are neither uploaded nor committed (rule 9).
5. **Kit-only.** The file is in `tests/kit_dev/test_kit_manifest.py` `REPO_ONLY` and not in `kit/manifest.json`:
   projects get nothing new. It reads no `agk.toml` key and adds no setting or threshold. Under `execution = "local"`
   no workflow runs and the issue keeps its body.
6. **The proposal.** The builder commits the whole file at `.agk/workflow-proposals/dependency-scan.yml` and the owner
   applies it with `/agk:workflow-apply <pr>` before the merge (ADR-0505); `tests/kit_dev/test_docs.py` counts a
   proposal's file name as a workflow, so the security guide names it before it is moved, and a leftover proposal
   still blocks the merge (ADR-0505 decision 4).
7. **The test.** `tests/kit_dev/test_dependency_scan_workflow.py` pins this form and runs the two `run:` steps with
   stand-ins (a `curl`, a scanner and a `gh`), so dropping the digest check, moving the scan into `governance` or
   posting more than rule 7's body fails. It joins `[testing] whole_tests` in `agk.toml` (no other key).

## Consequences

A known weakness in a pinned component of the kit is seen within a week, in one issue, without blocking any merge,
release or pack. About one Actions minute per push to main and per week `(verify)`. The release pack's dependency
entry names `osv-scanner` with outcome `unknown` until build (e).

## Residual

- Q-2434-1 (2026-12-13): the version and digest were read from the release's asset list when the build started; the
  owner's apply and merge is the yes for the pin `(verify)`.
- Q-2434-2 (2026-12-13): the scanner's options (`scan source -L`, `--all-packages`, `--format json`,
  `--output-file`) and exit codes 0 and 1 are those of the release's documentation `(verify)` on the first run.
- Q-B11-2 (2026-12-10): products that install the kit get no scan from this build; a separate brief.
