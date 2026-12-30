# ADR-1091: Success is asked as a business result with a number (REQ-080)

- Status: Proposed
- Date: 2026-12-30
- Deciders: maintainers (brief #2685, filed on the owner's word of 2026-12-30T14:19Z: "yes")
- Related: brief #2685, SPEC-0073, ADR-0801, ADR-0941, plan #661
- Requirements: REQ-080

Protected classes: `config/`, `skills/`, `tests/kit/`

## Context

Each playbook's `success` question asked which calls, pages or results show that the work succeeded. That wording
invites a technical answer: brief #2685 reports that in the evaluation of 2026-12-30 all three payments-api runs named
passing acceptance tests as their success, and each lost a point in the problem layer. The vision skill said nothing on
what kind of measure success is.

## Decision

1. **The question.** The `success` item of every shipped playbook asks first for a business result with a number and a
   date, with three examples (people served, money taken, time saved), then for the product result that shows it on the
   way, in the work type's own words (calls, pages, the device).
2. **The recommendation.** When the person gives no success number, `/agk:vision` recommends one business result with a
   number, its source and how it is measured. Success stays a fact (ADR-0941 decision 2): it is asked open first, the
   recommendation is the grill's one follow-up, and only the person's own words are recorded.
3. **Tests are not success.** Passing tests are a product result. A person who answers with a test count is asked once
   for the business result, within the grill's budget.
4. **Closed.** A test reads every playbook by a glob and fails on a `success` item that asks for no business result.

## Consequences

`check_playbooks.py`, the item's id, its place in the order and every setting are unchanged. A project past discovery
keeps its record. A project's own playbook is not read by the kit's test. The question is longer than before.

## Alternatives

- Refuse a technical success question in `check_playbooks.py`: rejected by the brief; it would fail a project's own
  playbook on upgrade.
- Add a second discovery item for the business result: rejected, one more question for every project.

## Residual

- 2026-12-30: whether the next evaluation's discovery records state a business number is read in its record (due
  2027-03-31).
