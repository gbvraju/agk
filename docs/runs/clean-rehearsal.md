# The clean-layout rehearsal: runbook (SPEC-0071 rule 11, brief #2268, ADR-0936)

The trial that unlocks the clean layout. It runs once, after the owner's yes (`Q-2268-3`), on two sample private
repositories the owner names, never on a customer project and never with the 25 Nov pilots' figures (`Q-2268-2`).
Invented data only (`example.com`). It costs about ten merged pull requests.

## The two runs

1. Create two sample local-mode projects of the same invented product, solo mode, `execution = "local"`:
   - installed: `python3 <kit>/init.py <folder>`;
   - clean: `python3 <kit>/init.py <folder> --layout plugin --rehearsal` (the only place `--rehearsal` is used).
2. File the same five briefs in both (the same text, invented data), and run each with the conductor and two builders.
3. Note each run's first and last day (`date -u`) as `YYYY-MM-DD..YYYY-MM-DD`.

## The four figures, per run

Run in each sample project after its five pull requests merged:

- lead time per brief (hours) and tokens per merged pull request: `python3 <kit>/metrics.py --cost --days <run days>`;
- first-review pass rate (%): the share of the five pull requests whose `review_rounds` is 0 in `python3 <kit>/metrics.py`;
- failed checks: the sum of `governance_failures` over the five pull requests in the same output.

Write each run's figures to one JSON file:

```json
{"dates": "2026-12-03..2026-12-04", "briefs": [1, 2, 3, 4, 5],
 "lead time per brief": 3.5, "tokens per merged pull request": 98000,
 "first-review pass rate": 80, "failed checks": 2}
```

## Record and accept

1. `python3 <kit>/rehearsal.py record --installed installed.json --clean clean.json`: writes the
   `### Rehearsal record` table into SPEC-0071's Proof section, in a pull request of the kit. It refuses a missing figure
   or other briefs, naming the figure; it never writes the acceptance.
2. `python3 <kit>/rehearsal.py check`: `not held: not accepted ...` alone means the figures pass; a `worse by more than
   10%` line means the trial did not pass, and nothing is offered.
3. The steward asks the owner once (the steward's guide, The layout). On a plain yes:
   `python3 <kit>/rehearsal_accept.py <YYYY-MM-DD> --said <file of the words> --at <UTC time>` writes
   `Accepted: <date> by the maintainers` and one `Setup` entry; in team mode add `--by <spec approver login>`.
4. `rehearsal.py check` then prints `proof held`, and `setup.py plan` names `Layout: clean` for a new local project.
