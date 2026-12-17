# Proposed spec amendments 315 (SPEC-0054; REQ-061)

Date: 2026-12-16 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-1003 (brief #2431), which stays `Proposed` for the maintainers' decision. The path:
`docs/specs/0054-every-dependency-is-scanned-and-listed-in-a-standard-bill-of-materials.md` (rule 9). Brief #2431 reserved
the number 315 and applies it word for word, on the owner's `Maintainer answer: amendment 315 approved`
(2026-12-10T10:54Z); no session posts it.

The sentence (brief #2431), quoted as data: "When a pushed tag passes `check_tag.py`, the tag workflow makes and checks the release's evidence pack and CycloneDX bill, keeps them as one artifact named by the tag and writes their digests in the run's summary."

## What is on the default branch today

Read on main at 40c5e86 (2026-12-16): `.github/workflows/agk-tag.yml` runs only `scripts/agk/check_tag.py` on a pushed `v*`
tag and uploads nothing; `scripts/agk/release_pack.py make` and `scripts/agk/sbom.py make` are run by no workflow, skill
or guide step, so no release had a pack or a CycloneDX bill made at its tag (`git grep -c release_pack .github` gives 0).

## Approach

Follows: SPEC-0052 rules 3, 4 and 10 and SPEC-0054 rules 3, 4 and 5, unchanged; ADR-0505 (the builder proposes the whole
workflow file and the owner applies it), with the owner's default of `Q-B8-1` (a workflow artifact, no write).
Lasting because: `tests/kit_dev/test_tag_pack.py` fails when the tag workflow drops either `make`, either `check` or the
upload, so the pack can no longer be decided and left to a person's memory.
Rejected: attaching the pack to the GitHub release (needs `contents: write`; a later brief by the owner's word); committing it (principle 5)

## Items

1. **SPEC-0054 rule 9, where a bill goes.** Replace "A bill or a scan result is never committed and never posted except as the issue body of rule 8." with "A bill or a scan result is never committed and never posted except as the issue body of rule 8; the bill of a release tag is kept beside its evidence pack in the tag workflow's artifact (SPEC-0052 rule 2, amendment 315)."
Class: behaviour

## Applied

No other rule changes.

Applied: 2026-12-16, item 1 word for word to SPEC-0054 by brief #2431 (ADR-1003), on "Maintainer answer: amendment 315
approved" by the owner on brief #2431 (2026-12-10T10:54Z).
