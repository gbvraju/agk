# Proposed spec amendments 333 (SPEC-0073 rules 5, 12 and 14; REQ-080)

Date: 2027-01-01 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-1098 (brief #2702), which stays `Proposed` for the maintainers' decision. The path:
`docs/specs/0073-every-idea-is-grilled-before-its-vision-and-held-to-industr.md`. The number comes from the conductor's
fix list on the pull request (comment 8293371026). The pull request applies the items to the spec word for word, and it
waits for the maintainers' approval.

The sentence (brief #2702), quoted as data: "With nobody present at the grill's checkpoint, the grill goes on for the open
critical items only, each settled as an assumption with its test, records that choice, and stops when only non-critical
items remain."

## What is on the default branch today

Read on main at 8db102b1: rule 5 marks nothing settled by evidence in planning without the person's yes. Rule 12 keeps a
team item past `[flow] owner_wait_minutes` a `D-<n>` open point. Rule 14 lets a critical item not yet known be an
assumption only when the person agrees. So with nobody present the grill stops (ADR-1096), and critical items stay open
before the design.

What the approval decides: an assumption with its test counts as settled (rule 6). With nobody present, a critical item
settled this way therefore no longer holds the design, in solo and in team mode, although no person has answered it.

## Approach

Follows: rule 5's `assumption` status with its test, and rule 6, which already counts it as settled.
Lasting because: one exception is stated once, in rule 5, and rules 12 and 14 point to it; the assumption never reads as a person's answer.
Rejected: a go on by nobody present (it records a yes nobody gave); accepting each open critical item as a risk (rule 6 needs a person's yes); leaving a critical fact open because it has no recommendation (most critical items are facts, the success number among them); solo mode only (brief #2702 answer 6 has the grill run the same everywhere)

## Items

1. **SPEC-0073 rule 5, the exception.** In "A recommendation becomes an answer", replace "(SPEC-0059 rule 3, SPEC-0048 rule 17)." with "(SPEC-0059 rule 3, SPEC-0048 rule 17), with the one exception of the next bullet."
Class: behaviour
2. **SPEC-0073 rule 5, with nobody present.** After that bullet, rule 5 gains the bullet: "**With nobody present at the checkpoint** (the depth's question budget is spent and no person answers whether to go on, within `[flow] owner_wait_minutes` or through a stand-in with a mandate for that choice), the grill goes on for the open critical items only and settles each as an `assumption` with its test. A choice is assumed from its recommendation; a fact, which has no recommendation, from the answer that the sources of rule 2 best support. Such an assumption is never `stated`, an `accepted recommendation` or an accepted risk, and it is not the person's answer: their own words replace it whenever they give them. A critical item with nothing to test, and each non-critical item still open, stays `open` with its `D-<n>`."
Class: behaviour
3. **SPEC-0073 rule 12, team mode.** Replace "the grill goes on and the item stays a `D-<n>` open point." with "the grill goes on and the item stays a `D-<n>` open point, except a critical item with nobody present at the checkpoint, which rule 5 settles as an `assumption` with its test: its posted question stays open, the assumption is no reviewer's answer and accepts no risk, and the first answer by a reviewer of its area replaces it."
Class: behaviour
4. **SPEC-0073 rule 14, `not known yet` on a critical item.** Replace "or an `assumption` tested by the first slice when the person agrees; never invented." with "or an `assumption` tested by the first slice when the person agrees or, with nobody present at the checkpoint, as rule 5 says; never invented, so one with nothing to test stays `open`."
Class: behaviour
5. **SPEC-0073 Tests, the rule 5 line.** Replace "a recommendation without the plain yes stays `open`;" with "a recommendation without the plain yes stays `open` or, for a critical item with nobody present at the checkpoint, is an `assumption` with its test;".
Class: behaviour
6. **SPEC-0073 Tests, the rule 12 line.** Replace "and a lapse leaves a `D-<n>`;" with "and a lapse leaves a `D-<n>` or, for a critical item with nobody present at the checkpoint, an `assumption` with its test;".
Class: behaviour

No other rule changes: SPEC-0073 rules 6, 7 and 11 are within. SPEC-0059 rule 3 and SPEC-0048 rule 17 keep their text,
since an assumption answers nothing for the person and their question stays theirs. Amendments 278 and 295 change other
lines of SPEC-0073 and are not applied here.
