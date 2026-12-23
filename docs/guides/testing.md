<!--
SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
SPDX-License-Identifier: LicenseRef-AGK-Proprietary
AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
-->
# Testing: which tests guard which code

AGK itself has one area (`[proof.kit]`), one language, one runner (pytest), a curated map (the `[[testing.map]]` entries of `agk.toml`, written by hand), together with the `[[map]]` entries of the TOML files of the folder that `[testing] map_dir` names, read in file-name order after the inline entries, one file per brief so that two briefs never edit the same lines (amendment 320) and tests of its own checks. A project has many stacks and test levels, a map that must be generated and must learn, and test costs that depend on the environment.

A one-line change should not have to run every test of the project, and it should never run too few. The optional
`[testing]` table of `agk.toml` says, by rule, which tests guard which code, and the test plan shows, before anything runs,
the regression tests that a change selects and the rule that chose each. The rules belong to the project, not to the agent:
`agk.toml` is a protected path, so a change of a rule comes with an ADR in the same pull request, and an agent cannot loosen
the rules to pass a gate.

The pre-push gate (`prepush.py`) runs the selection before a push, as described [below](#the-pre-push-gate). Proof also
runs the selected tests on the head, only with `proof_regression = true` in the `[testing]` table, off by default. By default
governance still runs every project test on every ready push; with `pr_tests = "selected"` a pull request runs only the selected
tests, while the default branch and every release pull request run them all (see the project CI guide).

## Writing a test

Selection decides which tests run; these five rules decide whether a passing test proves anything (SPEC-0073 rule 8).
A builder reads them before writing the brief's tests, and the review asks them as checklist item 3 (`test-proves-less`).
They name no language and apply to every stack; a change with no code (text only) has nothing for them to check.

1. One behaviour per test, and the test is named by that behaviour, so a failure says what broke.
2. The expected value comes from the spec, the brief or the requirement, never from running the code and copying what it printed.
3. Replace (mock, stub or fake) only system boundaries (the network, the forge, a subprocess, the clock, the file system outside `tmp_path`, randomness), never the module under test or its own helpers; a boundary the code takes as an injected argument, such as a clock, is still a boundary.
4. Test through the public interface (the command, the function another module calls), so a refactor changes no test.
5. End-to-end tests come last, after the unit slices they cross are green.

## Refactor on green

After the selected tests pass, a builder may add one `refactor:` commit. It changes no test file and no behaviour, only
the shape of the code the tests already prove. Before the next push the builder re-runs the selected tests with
`python3 scripts/agk/prepush.py`; a red run means the refactor changed behaviour, and it is undone, not the test.
The checkpoints of session rule 7 are unchanged: the refactor commit is one more step that leaves the tests green.
A `refactor:` or `refactor(<scope>):` commit that changes a test file is refused, naming the rule and the path class:
by `prepush.py`'s tests step, by `proof.py` and by the personal `tests-first` gate (brief #2398). A merge commit is not read.

## The table

```toml
[testing]
profile = "balanced"
always_full = ["tests/conftest.py", "pytest.ini", "pyproject.toml"]
map = [
  { code = "app/billing/**", tests = ["tests/billing/**"] },
  { code = "app/shop/*.py", tests = ["tests/shop/test_*.py", "tests/test_smoke.py"] },
]
budget_seconds = 300
```

- `profile`: how cautious the selection is.
  - `fast`: a changed file that no entry covers is only listed.
  - `balanced` (the default): a changed file that no entry covers selects the full suite. When unsure, run more.
  - `thorough`: every change selects the full suite.
- `always_full`: path globs. A changed file that matches one selects the full suite, whatever the profile. It names the files that
  change how tests are found or run: test configuration, shared fixtures, the build and CI files and the test runner's own code
  (Python `conftest.py`, `pytest.ini`, `pyproject.toml`; JavaScript and TypeScript `jest.config.*`, `vitest.config.*`,
  `package.json`; Gradle, Xcode and Go their build files). Any other entry needs an adjacent `# full: <reason>` comment on its
  line or the line above it; `check_kit_tests.py` and `doctor.py` refuse one without it, naming the entry's place (SPEC-0055 rule 6
  as amendment 153 proposes, ADR-0393). A changed file that is ordinary code selects its map entries' tests and the tests of
  every file that imports it, one level, and the plan prints `selected: <file> -> <k> tests (<j> by importers)`.
- `hub_importers`: optional, a whole number of at least 1; without it every changed file expands to its importers as above.
  A changed code file with more direct importers that are not test files is a hub: it selects its own entries' tests, the
  tests that name it and the test files that import it, not its importer scripts' map tests, and the plan prints
  `selected: <file> -> <k> tests (hub: <n> importers, importers not expanded; setting: testing.hub_importers)`. Any other
  value is refused naming the setting (brief #2055, ADR-0853). Under `balanced` a covered file also selects the tests that
  name its exact path, never its folder words; a file no entry covers still reads its folder (SPEC-0055 rule 6).
- `install_helpers`: optional, a non-empty list of names (the kit sets the install helpers of its own development tests);
  without it the selection is as above. A changed file of the installed set (listed by `kit/manifest.json`, or under
  `kit/templates/` or `config/forms/`) selects, under every profile, each test file that imports one of the names or takes one
  as a fixture, read statically, and the plan prints `installed: <file> -> <k> readers`. Any other value is refused naming the
  setting (brief #2161, ADR-0894).
- `map`: a list of entries. Each names a `code` glob and the `tests` globs of the tests that guard that code.
- `budget_seconds`: the target time of the full project suite, 300 seconds if unset. It is reported, never enforced: the weekly report
  gives the full suite's median on the default branch against it, the slowest ten test files and the workers' balance, and over
  budget it says that one brief splits or speeds up the slowest files, never removing a test. The kit itself sets 600 for its
  own suite, which runs on a push in four `kit-suite` shards (`AGK_SHARD=<i>/<n>`, kit repository only), prints the durations of
  every test of half a second or more and is read at its longest shard (brief #2437, ADR-1015); a project keeps 300 and its command.
- `excluded`: a list of `"<tag>: <reason>"` texts, the tests that the project's own command leaves out (brief #425, ADR-0230).
  Nothing in the selection interprets them; proof lists them in its manifest.
- `proof_regression`: a boolean, false by default; with true and a `[proof]` table, proof also runs the selection on the head
  (brief #442, ADR-0238, off until a person approves the spec change).
- `pr_tests`: `full` (the default) or `selected`. With `selected`, the CI step `Project tests` of a pull request runs only the
  selection, and a push and a release pull request run the full suite (brief #453, ADR-0242; `docs/guides/project-ci.md`,
  "Selected tests on pull requests"). Any other value is refused with `setting: pr_tests`.
- `links`: `[[testing.links]]` entries, each `code` (path globs) and `run` (`<area>:<level>` names). A changed file that matches a
  `code` glob selects each named level on the pull request, even one whose `when` has no `pr`: the selected tests of that level,
  or all of it when none is selected. A link only adds tests. `test_map.py build` adds one link
  for a schema file (a `.proto`, `.graphql`, `.graphqls` or `.gql` file, or an OpenAPI or Swagger YAML or JSON file) that a file of
  another area names, naming that area's `contract` level when it has one. A linked level whose environment is absent fails the
  test step in CI, naming `testing.links`, and is `not run` on a developer's machine.

Every key is optional; an empty `[testing]` table takes the defaults. A bad entry is refused, and the message names the setting
(for example `setting: testing.map[2].tests`), never its value.

A glob is a path from the top of the repository. `*` and `?` stay inside one folder, `**` crosses folders, and a glob that ends
in `/` means everything below that folder. A glob uses `/` between folders, never `\`, and may not start with `/` or hold a `..` part.

A new project's first values come from its stack ADR: the pull request that accepts the stack copies the `[testing]` profile
and the `always_full` paths that the chosen option's `test selection` practice names into this table, by a second ordinary
commit (`/agk:stack`, ADR-0228); after the second commit, `stack-check` prints whether the copy matches, in one information
line that names the setting and never fails it (`engines.py stack-check`, ADR-0241).

## What a change selects

For a change, the selection is worked out from git and files only, with no network:

- **Selected tests.** For each changed file, every entry whose `code` glob matches it selects the test files of the head that its
  `tests` globs match. Only test files count: files under `test_dirs` whose names match `test_patterns`, as for proof. Each
  selected file is shown with the changed file and the entry that chose it.
  When init finds `e2e/`, `tests/e2e/`, `frontend/src/test/`, `frontend/tests/`, `src/__tests__/` or `cypress/`, it writes them
  into `test_dirs` beside `tests` and prints one line naming them. Doctor warns, naming up to three folders and the line to add,
  when files that look like tests sit outside every `test_dirs` folder and match no `test_patterns`.
- **Full suite.** The selection is the full suite, with its reason, when a changed file matches `always_full`, when the profile
  is `thorough`, or, under `balanced`, when a changed file is unmapped and no test names it.
- **Unmapped files.** A changed file that no entry covers, or whose entries select no existing test file (a typo in `tests`,
  a renamed folder), is unmapped, and it is always listed. Only the change's own test files and documentation are never
  unmapped; a helper such as `tests/conftest.py` is. Under `balanced` a file that no entry covers selects the test files that name
  its path or its folder, printed as `unmapped: <path> -> <k> tests that name it` (SPEC-0055 rule 6), and it makes the selection
  full only when no test names it; a covered file whose entries select no existing test stays full.
- **Documentation.** A change of only documentation selects nothing, under every profile, unless one of its files matches
  `always_full`. Documentation is a file under `docs/`, or a `*.md` file that no map entry covers and no class of
  `config/protected-paths.txt` holds; a mapped or protected `*.md` file, such as a skill or an agent, is code (brief #1792).
  Such a file is never unmapped. A test names a file also when it builds the path in parts from quoted literals
  (`ROOT / "skills" / "upgrade" / "SKILL.md"`, `Path("a", "b.md")`, `os.path.join("a", "b.md")`).
- **No table.** Without a `[testing]` table the selection is the full suite, which is what governance runs today.

**Whole tests.** A whole test reads every file of a kind (installed, tracked, kit, or a manifest of them) and asserts one
rule over all of them: an architecture, contract, licence or layering test. Its map can never name every file it reads, so
list it in `[testing] whole_tests` (SPEC-0055 rule 6a): every change that is not documentation only, and a change of only
`*.md` files when one of them is installed or protected, runs the listed files beside its selection, each printed
`whole: <file>`. List a test there in the pull request that adds it. The cost is the list's time on every such run (the
kit's 16 files take about 50 s on two workers), so list only tests that read a whole class. The list never covers a
changed file and never makes a run full. The kit never fills a project's list: it stays empty until the project sets one,
and `python3 scripts/agk/doctor.py` prints `tests: whole tests <n>` once it does.
The older `[testing] every_script_tests` is retired (ADR-0755) and refused: prepush, the `Project tests` step and the
test plan stop naming `(setting: testing.every_script_tests)`, whatever its value, an empty list too. Move its files
into `whole_tests` and delete the key. An upgrade names the key first (`retired-key agk.toml
testing.every_script_tests`) and never moves the files for you.

## A map per module

Give each module of the project its own map entry, naming only that module's tests. An invented project with a back end of
two modules and one front end:

```toml
[testing]
profile = "balanced"
pr_tests = "selected"
always_full = [
  "pytest.ini", "package.json",
  "backend/common/**", # full: every back-end module imports the shared code
]

[[testing.map]]
code = "backend/orders/**"
tests = ["tests/backend/orders/**"]

[[testing.map]]
code = "backend/users/**"
tests = ["tests/backend/users/**"]

[[testing.map]]
code = "frontend/src/**"
tests = ["tests/frontend/**"]
```

A change to `backend/orders/x.py` then selects only the tests under `tests/backend/orders/`, and a change to
`backend/common/x.py` selects the full suite. One broad entry such as `{ code = "backend/**", tests = ["tests/backend/**"] }`
makes every back-end change run every back-end test, which is the full back-end suite on each pull request. The full suite
still runs on each push to the default branch, which is once per merge wave, so a selection never replaces it (ADR-0492).

### One map file per brief

Where several builders add map entries at once, set `[testing] map_dir = "<folder>"` (a folder path inside the
repository) and write each pull request's new entries, or the new tests of an existing script's entry, into their own
file of that folder, for example `<folder>/brief-<n>.toml`:

```toml
[[map]]
code = "backend/billing/**"
tests = ["tests/backend/billing/**"]
```

Each `*.toml` file directly in the folder is read after the inline `[[testing.map]]` entries, in file-name order; a
subfolder and any other file are not read, and a folder not made yet is read as empty. Two pull requests then write two
new files and never conflict in `agk.toml`. A change of only map files selects only the tests they name. A bad folder
or file is refused naming `testing.map_dir` (brief #2452, ADR-1012, amendment 320). The kit sets the key for its own
map, and there a new inline entry fails `check_kit_tests.py`.

## The plan

```
python3 scripts/agk/test_plan.py [--base REF] [--head REF] [--json] [ROOT]
```

After the tests that proof runs, the plan prints a `regression` section, here for a change under the `fast` profile:

```
regression: 2 test files selected
  file: tests/billing/test_pay.py (app/billing/pay.py matches code app/billing/**, tests tests/billing/**)
  file: tests/test_smoke.py (app/shop/cart.py matches code app/shop/*.py, tests tests/shop/test_*.py, tests/test_smoke.py)
unmapped (no [testing] map entry covers it): app/other.py
```

or `regression: full (<reason>)`, for example `regression: full (always_full app/auth/** matches app/auth/login.py)`,
`regression: full (profile balanced: 1 unmapped file)` or `regression: full (no [testing] table)`, followed by the unmapped
files. With `--json` the same section is the `regression` object: `table`, `profile`, `full`, `reason`, `selected` (each with
`file`, `changed`, `code` and `tests`) and `unmapped`.

## The pre-push gate

```
python3 scripts/agk/prepush.py [--body FILE] [--base REF] [--quick] [--no-lock] [--record [FILE]]
```

With a `[testing]` table, the `tests` step of the pre-push gate first runs the pull request's own test files, as proof plans
them, and then the regression set of the change:

- **Full.** When the selection is full, `project_tests` runs once, in the top folder.
- **Selected files.** Otherwise each selected file runs through the command of the `[proof]` area it lies in, with `{files}`
  filled in as proof fills it, in the area's folder: one run per area.
- **No area.** A selected file that lies in no `[proof]` area is listed as `not run (in no [proof] area)`, never dropped, and
  the run ends `prepush: passed; not run: tests`. Without a `[proof]` table no area can take single files, so `project_tests`
  runs once instead.
- **Nothing selected.** A change that selects nothing says so, for example
  `regression: nothing selected (only documentation changed)`; an unmapped file is listed as in the plan.

Each run prints one line with the rule that chose it:

```
prepush: tests kit ok (0.4s): the pull request's own test files (the proof plan)
prepush: tests kit ok (2.1s): app/billing/pay.py matches code app/billing/**, tests tests/billing/**
prepush: tests full FAIL (41.0s): profile balanced: 1 unmapped file
```

The gate stops at the first run that fails, with its output, as before. Each run keeps proof's time limit (`proof_timeout`)
and is listed in the `--record` file with its `set` (`proof` or `regression`) and its `reason`.
So that proof can finish, set `proof_timeout` above the full suite's time with headroom, and prepush warns when it is not:
after a `full` run that took longer, it prints `prepush: warning: the full suite took <n> s, more than proof_timeout`
with both durations and a suggested value, and the line is in the record's `notes` (ADR-0258).

**The heavy-step lock.** Two gates that run the tests at once on one machine slow each other down and can collide. The `tests`
step holds the machine's heavy-step lock (`lock.py`, name `heavy`) for as long as it runs, and prints lock.py's own lines while
it waits, `lock heavy: waiting; held by <session> ...` and `lock heavy: taken`. The lock is released when the step ends, also
when a test fails. A gate started under the lock already, as session rule 31 runs it
(`python3 scripts/agk/lock.py run --name heavy --session ID -- python3 scripts/agk/prepush.py`), does not take it again and
says `lock heavy: held by this run's caller (lock.py run); not taken again`. `--no-lock` leaves the lock out, for CI, where a
runner runs one job.

`--quick` still skips every test and takes no lock. Without a `[testing]` table the `tests` step runs exactly as before: proof's
plan alone, with no regression set and no lock.

## Reading the suite as a whole

    python3 scripts/agk/test_audit.py [--json] [--since YYYY-MM-DD] [--limit N]

Beside the per-file timing of the prepush record and doctor's slow-suite line, one read-only command shows how the suite
has grown (brief #2007, ADR-0831). For the test files of the `[proof]` areas (absent: `tests/` with `test_*.py`) it prints
the files, the test functions (read with Python's `ast`, never run), the test lines and the code lines of the map's `code`
entries, and with `--since` the `def test_` lines that local git added and removed since that day. Then five lists, each
capped at `--limit` names (20 by default) with its full count:

- **equal tests**: test functions whose bodies, docstrings left out, are the same;
- **wording-only tests**: a test that reads a `.md` file and only checks that phrases are in it, running no kit code and no
  command;
- **brief-pinned names**: a test whose name holds `brief`, `adr` or `amendment` and a number;
- **unselected files**: a test file that no `[[testing.map]]` entry, `whole_tests` entry or `always_full` glob names, so no
  map entry chooses it: it runs in the full suite, and under `balanced` also when it names a changed file (`no testing map`
  without a `[testing]` table);
- **slowest files**: the slowest files of the newest prepush record, or `per-file timing: unknown` without one.

Each list is a candidate for a person to review, never a ruling: the command removes nothing, and a later clean-up names
its tests and its reason in a pull request reviewed as any other. A Python file that does not parse is named once as
`not read`; test files of other languages are counted as `other test files: <n>, not read`. `--json` prints the same as
one object. A malformed option exits 2 naming the option, and a malformed `[testing]` table is refused naming the setting.

## The flake ledger

A flaky test passes and fails on the same code. Retrying it until it passes, or skipping it quietly, hides it: nobody owns it
and nobody fixes it. The kit records each one in `docs/runs/flakes.md`, which init, adopt and upgrade install from the kit's
template when the file is absent and never overwrite. The file holds one table:

```
| test | owner | strikes | status | expires | issue |
| --- | --- | --- | --- | --- | --- |
```

- `test`: the test's id, as the test runner names it; one row per test.
- `owner`: one role or session id (`conductor`, a builder's session id), who looks after the entry.
- `strikes`: a whole number, how many flaky failures have been seen.
- `status`: `watch`, the test still runs, or `quarantined`, the test is set aside until its expiry.
- `expires`: the date the quarantine ends, `YYYY-MM-DD`. A quarantine always names its expiry; a `watch` row leaves it empty.
- `issue`: the issue that fixes the flake, `#n` or a link, empty until there is one.

**To add a strike**, when a test fails and then passes on the same code: find its row and add one to `strikes`, or, for a test
not yet in the ledger, add a row with `strikes` 1, status `watch`, an owner and empty `expires` and `issue`. The change goes in
a pull request of its own, never into an unrelated one: session rule 34 keeps a builder's own pull request unchanged when it
finds a flake, and a fix of the test belongs in its own pull request too.

**To quarantine** a test that blocks work: set its status to `quarantined` and its `expires` to the date the quarantine ends,
and name the issue that fixes it. A quarantine without an expiry is malformed. When the date passes, the entry is listed
`expired`, and its owner fixes the test, ends the quarantine or sets a new date in a pull request that says why.

```
python3 scripts/agk/flakes.py [--today YYYY-MM-DD] [--json]
```

`flakes.py` reads the ledger and lists, in the order of the file:

```
expired: line 9: tests/test_upload.py::test_retries (owner conductor; quarantined until <date>)
brief due: line 10: tests/test_list.py::test_order (owner builder-x1; 2 strikes, no issue)
malformed: line 11: strikes is not a whole number
flakes: 3 listed (1 expired, 1 brief due, 1 malformed) in docs/runs/flakes.md
```

- `expired`: a quarantined entry whose `expires` date is before today (today is `--today`, else the UTC date).
- `brief due`: an entry with two strikes or more and no issue. Its owner files a bug brief (session rule 34) and writes its
  number in `issue`.
- `malformed`: a row that is not an entry, with its line number and the column at fault, never the value; a test listed twice;
  a file without the ledger table, or with a second one; and a row below the table, after a blank line or prose
  (`a row outside the ledger table`), so a row is never skipped. Rows inside a fenced block, such as the template's invented
  example, are not read.

It exits 0 when nothing is listed, also when there is no ledger (`flakes: no ledger at docs/runs/flakes.md; nothing due`), and
1 otherwise. `--json` prints the same lists as an object: `ledger`, `present`, `today`, `entries`, `expired`, `brief_due`
and `malformed`. `flakes.py` is not a governance step and blocks nothing; adding it to a project's checks is the project's
choice.

## Mutation testing in the weekly audit

Coverage says which lines ran; it does not say whether a test would notice a wrong line. A mutation-testing tool injects
small faults into the code and counts how many of them the tests catch. The optional `mutation` setting of `agk.toml`,
empty (off) by default, is a shell command of the project's own; the kit ships, chooses and installs none. When it is set,
the weekly drift audit runs it once a week beside `unused_code` and `coverage`, with `AGK_CHANGED_FILES` naming a file
that lists, one path per line, the code files changed on the default branch in the last 7 days (not documentation, not
test files; at most 20, the first by name, so a run can be repeated). The command prints the score, the share of injected
faults killed, as a number on its last line, with or without `%`. An invented example, where the script is the project's
own:

```toml
mutation = "sh scripts/mutation-score.sh \"$AGK_CHANGED_FILES\""
```

The audit lists it under D9 as `mutation | killed <n>% of injected faults in <k> files`, with the change since the
previous audit, as it does for coverage. A command that fails, runs longer than `proof_timeout` or prints no number reads
`unknown`; with no changed code file the command is not run, and the line says so. The line is listed, never blocking: a
low score is a question for the next brief, not a failure.

The decisions are ADR-0220 (brief #373), ADR-0227 (brief #417), ADR-0234 (brief #435) and ADR-0240 (brief #449).
