<!--
SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
SPDX-License-Identifier: LicenseRef-AGK-Proprietary
AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
-->
# Review checklist

Answer every question in the verdict's `Checklist:` lines, with evidence or `n/a`. One question per catch-log kind (`docs/runs/architect-catches-N.md`, kinds in its header), at
most fifteen. This file changes only by a pull request whose decision record cites a row of a catch log; no question is added from opinion.

The last pull request of a brief without `Closes #<brief>` or `Finishes:` is a fix item.

1. `wrong-assumption`: which assumption, or term (against docs/glossary.md), did you check against the record, and what did it say?
2. `false-declaration`: does every declaration (`Behaviour: unchanged`, a count, a status) match the change? Show the line and the evidence.
3. `test-proves-less`: what would a passing test still allow? Name it. Mocked internals? Derived expected values?
4. `stale-claim`: does any text or output claim something the current head no longer does? Quote the claim and head.
5. `fragile-code`: does any behaviour depend on a string's ending, order or spelling? Name it.
6. `security`: credentials, redirects, origins, permissions, what is logged: what did you read, and what could a stranger do?
7. `vendored-file-change`: does the change touch a verbatim kit file? Are the kit bump, hash and ADR there?
8. `scope-rule`: is every changed path and rule inside what the Approved text and the brief name? List what is not.
9. `process-order`: tests first and shown failing, then proof, the verdict, a person's merge: which step is out of order?
10. `kit-defect`: does the change work around a kit gap, or rebuild what the project's code, a part or a kit feature already does? Name what exists, and write the generic residual instead.
11. `cost`: what does the change add per run (requests, file reads, minutes)? Measured, or a residual?
12. `late-discovery`: is there a fact found after intake that intake should have asked? Which question would have exposed it?
