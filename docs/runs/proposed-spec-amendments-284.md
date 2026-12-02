# Proposed spec amendments 284 (SPEC-0066; REQ-073)

Date: 2026-12-02 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0943 (brief #2277), which stays `Proposed` for the maintainers' decision. The spec is in `docs/specs/` under number
0066. Brief #2277 reserved the number 284, and the owner approved it on the brief ("Maintainer answer: amendment 284
approved", 2026-12-01T20:59Z). This file proposes the lines and does not edit the spec. A later pull request applies them
word for word.

The sentence (brief #2277): "After a new idea the steward goes straight to discovery and the vision, needing only Claude;
the repository and the kit come with the person's yes to the vision, in one setup change, and the machine setup waits
until the plan is approved and building is about to start."

## What is on the default branch today

Read on main at 0dbdad3 (2026-12-02): `docs/guides/steward-first-run.md`, Day zero steps 4 to 6, offers the tools, GitHub
and the whole setup right after the idea; `day_zero.py offer` prints `offer: github` as soon as the folder is not a
repository; the `vision` skill needs an installed repository.

## Approach

Follows: the day-zero store of ADR-0664 and ADR-0938, which already keeps the person's answers outside any checkout.
Lasting because: the vision is text the steward writes and the person approves; nothing in it needs the repository or
the machine, so neither is asked before it is needed.
Rejected: a shorter setup before the vision (still setup before the idea is clear)

## Items

1. **SPEC-0066 rule 8, a new idea in a folder that is not a project yet.** After the welcome, the steward asks the
   discovery questions and drafts the vision and the charter in a draft folder of the person's Claude folder, outside
   the opened folder, needing no repository; the repository and the kit come with the person's yes to the vision, in
   one setup change that carries the answers, the vision, the charter and the discovery record; `[steward] setup_first
   = true` keeps the earlier order.
   Class: behaviour

No other rule changes.
