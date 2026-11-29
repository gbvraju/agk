# Proposed spec amendments 264 (SPEC-0037; REQ-044)

Date: 2026-11-29 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). It is
written for ADR-0914 (brief #2202), which stays `Proposed` for the maintainers' decision. The path is
`docs/specs/0037-a-project-s-design-phase-delivers-a-click-through-prototype.md` (rule 11). Amendments up to 263 are on
the default branch, and no open brief or pull request reserves 264 but brief #2202, so this one is 264. This file
proposes the lines and does not edit the spec. They are applied word for word on a person's `Approve: SPEC-0037`; no
session posts that line. The owner's `Maintainer answer: amendment 264 approved` is on brief #2202.

## Why

Rule 11 compares a build with an imported version at 1440 px in light mode, and a picture page at the width of the
image. In a mobile project (SPEC-0073) the customer drew a phone screen, so a build compared at 1440 px, or a phone
screenshot shot as a 1179 px desktop window, reads `drift: pixels` whatever the build. Brief #2183 answer 6 and
ADR-0905 left the imported prototype in the phone frame to this brief (Q-2183-3).

## Approach

Follows: the phone frame and phone sizes of rule 8 (ADR-0905), so a build and the customer's drawing are seen the way
the prototype is reviewed.
Lasting because: the work type alone picks the sizes, read once as the prototype reads it, so a new phone size in the
standard reaches the comparison with no change here.
Rejected: a new `[design]` setting for the comparison sizes (a second place to name phone sizes); matching a picture to a phone size in a web project (the work type decides, never the picture)

## Items

1. **SPEC-0037 rule 11, an imported version of a mobile project.** After "The structure and token comparisons above do
   not apply." insert: "In a project whose work type is `mobile` (SPEC-0073), a page and the built screen are each
   rendered inside the phone frame of rule 8 at each phone size in light mode and compared per size, the visible text
   once; a picture page whose size is a phone size times a whole scale of 1 to 4 is compared at that size and scale;
   any other picture and a PDF page as above (amendment 264)."
   Class: behaviour
