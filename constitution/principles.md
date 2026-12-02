<!--
SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
SPDX-License-Identifier: LicenseRef-AGK-Proprietary
AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
-->
# Principles

The twelve rules. Briefs cite them by number.

1. A protected change requires an ADR in the same PR, or, for a build of an Approved spec, a `Covered-by:` line naming that spec's Accepted ADR, which names the class.
2. Agents never merge, and never bypass checks. The one exception: with `auto_merge = true` on the default branch, the conductor alone may merge a pull request it cleared, and only through `scripts/agk/merge_cleared.py`. The second exception: in solo mode, on the person's recorded yes for the head, the steward may merge the first setup pull request with `[steward] run_setup` on, only through `merge_cleared.py --setup`, and a planning-stage pull request with `[steward] hands = "steward"`, only through `merge_cleared.py --planning`.
3. One PR per item, branched from the default branch; never stacked on another's unmerged change (a dependence is declared with `Depends-on`).
4. Build-state is only appended, and only by docs commits.
5. Generated files are never committed.
6. Approved specs are owned by a reviewer group; agents propose patches.
7. Questions are recorded, never guessed; the steward may answer one that the evidence settles (SPEC-0059 rule 3), citing it; unconfirmed facts are marked (verify).
8. Refusals name the setting or path class, never the value.
9. No secrets in the repository or in an agent session; scanners' ignore lists never grow.
10. Dates come from `date -u`; PR bodies state what they advance; tests carry REQ markers or, in personal mode, the state's test map.
11. A check is never weakened to go green; it is changed by ADR.
12. Unattended work stops on ambiguity and reports per PR.
