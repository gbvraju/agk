# ADR-1023: The plan reads a merged build from its title or one body line Build: (REQ-041)

- Status: Proposed
- Date: 2026-12-10
- Deciders: maintainers (the conductor's answer to Q-2448-1, comment 7584218920)
- Related: brief #2448, ADR-0195 (the plan's reading of takes and builds), ADR-0529 (decision 4), ADR-0393, brief #330
- Requirements: REQ-041

Protected classes: `scripts/agk/`, `tests/kit/`, `agk.toml`

## Context

ADR-0195 stands: `session.py plan`, `next` and `claim` read takes and builds the same way. The plan read which build a
merged pull request delivered from its title only (`brief #<n> build (<x>)`). On #2046, titled "SPEC-0077 build (g)
part (a)", the plan printed `build (b) waits for build (a)` after the merge, and nothing started until a person
retitled the pull request 46 minutes later (the steward's lesson 7226314240). Brief #2448 reserved no ADR; the answer
to Q-2448-1 gave this number because the build changes `agk.toml`, which ADR-0195 does not name.

## Decision

1. `names_build` is true when the title names the build, as before. When the title names no build, it is true when the
   body has `Brief: #<n>` and exactly one line `Build: (<x>)` outside fenced code that names the build. Free text is
   never read, and two `Build:` lines name none. `fits` and `names_any_build` read the line the same way. The
   `Brief:` line (`session.BRIEF_LINE`) is unchanged.
2. While a build of a brief with a `Builds:` line is pending, a merged pull request of the brief that names none of its
   builds, or whose title and line name different builds, is listed as the wait
   `#<pr> merged for brief #<n> names no build; add Build: (<x>) to its body or its title (setting: Build:)`.
   Nothing is counted on a guess, and no build starts while that wait stands.
3. The builder's prompts ask for the line: `session.py prompt` for a take of a build of a brief built in parts, and
   `launch.py` `PROMPT` and `CARRY_TAKE` with the named build. A take of a whole brief is asked for none.
4. `tests/kit/test_plan_build_line.py` joins the `agk.toml` `[[testing.map]]` entries of `scripts/agk/session_plan.py`,
   `scripts/agk/session.py` and `scripts/agk/launch.py` (ADR-0393's rule that an importing test is mapped).

## Consequences

A merged build with an odd title starts its next build on the next pass once it carries the line. A merged pull request
that names no build is no longer a silent wait. A plan that would before have started build (a) again after such a
merge now names the pull request instead.

## Residual

- 2026-12-10: Q-B34d-1, whether `check_pr_body.py` refuses a build brief's pull request that names no build, stays
  unanswered; this build follows its recommendation (no), and the plan's wait of decision 2 is where the miss is seen.
