# Proposed spec amendments 314 (SPEC-0052; REQ-059)

Date: 2026-12-16 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-1003 (brief #2431), which stays `Proposed` for the maintainers' decision. The path:
`docs/specs/0052-every-release-carries-one-evidence-pack-named-by-its-tag.md` (rules 2 and 11). Brief #2431 reserved the
number 314 and applies it word for word, on the owner's `Maintainer answer: amendment 314 approved` (2026-12-10T10:54Z);
no session posts it.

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

1. **SPEC-0052 rule 2, where a pack is kept.** Replace "and nothing in the kit uploads it, attaches it to a release or posts it" with "and nothing in the kit attaches it to a release or posts it; the tag workflow keeps it, with the bill of SPEC-0054 rule 3 beside it, as one workflow artifact named `agk-evidence-<tag>` for 90 days and writes the SHA-256 of `pack.json` in its run's summary (amendment 314)."
Class: behaviour
2. **SPEC-0052 rule 11, what does not change.** Replace "running `make` from `.github/workflows/agk-tag.yml`, or attaching a pack to a GitHub release, is a later change that needs the owner's yes for the workflow and a write it would add" with "`.github/workflows/agk-tag.yml` runs `make` and `check` on each tag that passes rule 4, with read permissions only (amendment 314); attaching a pack to a GitHub release is a later change that needs the owner's yes for the write it would add".
Class: behaviour

## Applied

No other rule changes.

Applied: 2026-12-16, items 1 and 2 word for word to SPEC-0052 by brief #2431 (ADR-1003), on "Maintainer answer:
amendment 314 approved" by the owner on brief #2431 (2026-12-10T10:54Z).
