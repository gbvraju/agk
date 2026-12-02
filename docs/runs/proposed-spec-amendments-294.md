# Proposed spec amendments 294 (SPEC-0059; REQ-066)

Date: 2026-12-02 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0953 (brief #2298). The maintainers approved it on the brief ("Maintainer answer: amendment 294 approved",
2026-12-02). The spec is in `docs/specs/` under number 0059 (rule 8). Brief #2298 reserved the number 294. This file
proposes the lines and does not edit the spec. A later pull request applies them word for word.

The sentence (brief #2298): "The kit's own records and tools stay true: the setup plan lists every tool the checks
need, a planning or setup pull request is never labelled a build, no memory write lands while another steward runs, a
parked draft's numbers are checked at filing, and every owner question can be closed."

## What is on the default branch today

Read on main at 0a79d71 (2026-12-02): `scripts/agk/steward.py` refuses `record` and `end` without a live start only in
its command line, so `steward.record` called from `steward_owner.py`, `domain_ask.py`, `eval_record.py`, `packs.py`
and `parts_record.py` writes while another steward runs; `open_question_items` closes an `Owner question:` only by
its Q id, so an entry with none stays open for good.

## Approach

Follows: brief #1741's live-start rule, moved into the one writer, and brief #2144's `comment <id>` form.
Lasting because: `tests/kit/test_memory_writes.py` fails when a writer writes under a foreign live start, or an owner
question with no Q id is recorded or cannot close.
Rejected: refusing every write without this clone's own start (the person's own accepts write with no steward)

## Items

1. **SPEC-0059 rule 8, the memory.** Add: "An `Owner question:` entry names its Q id in its first line; a `Decision:`
   closes an older entry with none by `Closes: comment <id>`. No entry is written while another steward's start is
   live and this clone holds none."
   Class: behaviour

No other rule changes.
