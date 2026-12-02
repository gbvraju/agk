# Design review

The short visual rubric a fresh read-only reviewer applies to a prototype version before the person sees it (SPEC-0037
rule 8, amendment 289). The reviewer gets only the version's review screenshots (`screenshots/review-*.png`, written by
`design.py screenshots --version v<n>`) and this page, and nothing else. The review is advice: never a check failure and
never a sign-off, which stays the person's `Approve: design` line.

Score each item 0 to 2 (0 no, 1 partly, 2 yes), looking only at the screenshots:

1. It looks like a finished app, not a wireframe or a page of links.
2. The inspiration and the theme are visible: the colours, the icons and the feel the person chose.
3. Each screen has one clear main action.
4. The text is readable at a glance: size, contrast and length.
5. The flow is obvious: where to tap next, and how to go back.
6. The states look deliberate: empty, loading, error and success screens are designed, not blank.
7. The brand and the tone the person chose are carried through: the logo, the typeface, the colours and the voice of
   the words.
8. Spacing, type and alignment follow `design-principles.md`: one spacing grid, one type scale, aligned edges.
9. Each screen has one clear main action, at every breakpoint of its frame.

Return the total of 18 and at most five findings, each naming the screen and what a person would see, in one plain
sentence; no fix in code. A total below the bar of 13 of 18 means a new version, at most three rounds; then the best one
is shown with its findings. Record it with `design.py review --version v<n> --score <total>` (or `--score not-run` when
the review could not run), which writes the version's `reviewed:` line.
