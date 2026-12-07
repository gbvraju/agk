# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""What `uninstall.py` keeps working, and the `--handover` lines (brief #2039, ADR-0843).

Kit-only (never installed), called by `uninstall.build_plan` and `uninstall.report`. Read only:
the make settings a kept `project.mk` needs, the pytest entries that name a removed path, the
lines that break, the docs the code reads, the kit's names left in the code, the project's own test
command, and the hand-over of a project whose history is replaced, printed and never run.
"""

from __future__ import annotations

import json
import re
import sys
import tomllib
from collections.abc import Callable, Iterable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from launch import BRANCH  # the one branch-name form, as `default_branch` is read there

Texts = Iterable[tuple[str, str]]
UNREAD = "agk.toml unreadable"  # a settings key no TOML can hold: the settings were not read
UNREAD_LINE = "agk.toml is not readable TOML, so {} could not be read"
SAFE = re.compile(r"[^A-Za-z0-9._-]")
MAX = 40
MAKE_SET = re.compile(r"^([A-Za-z_]\w*)\s*\?=")
MAKE_DEF = re.compile(r"^\s*([A-Za-z_]\w*)\s*(?:\?|::|:|\+)?=")
MAKE_USE = re.compile(r"\$[({]([A-Za-z_]\w*)[)}]")
LOADS = re.compile(r"^\s*-?include\s+project\.mk\s*$", re.MULTILINE)
PROJECT_TEST = re.compile(r"^project-test\s*:", re.MULTILINE)
PYTEST_TABLE = "[tool.pytest.ini_options]"
PYTEST_KEY = re.compile(r"^\s*(pythonpath|testpaths)\s*=")
RUNS = re.compile(r"(^|\s)run:|\bpython3?\s|\$\(PY\)\s|\b(pythonpath|testpaths)\b|^(bash|sh)\s")
IMPORT = re.compile(r"^\s*(?:import|from)\s+([A-Za-z_]\w*)")
NAME = re.compile(r"(?<![A-Za-z0-9])(AGK_[A-Z0-9_]+|agk[.-][a-z][a-z0-9_-]*|__agk_[a-z_]+__)")
RUN_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+/=_-")
FILTER = re.compile(r"""["']AGK_["']""")
PATHS = re.compile(r"[\w./-]+")


def make_carry(agk_mk: str, project_mk: str, makefile: str | None) -> tuple[str | None, list[str]]:
    """Answer 1: the Makefile that keeps `project.mk` loadable (MAKEFILE None: the plan deletes
    it), or None when MAKEFILE loads it and defines every carried name; and the names carried."""
    sets = {m.group(1): ln for ln in agk_mk.splitlines() if (m := MAKE_SET.match(ln))}
    used = set(MAKE_USE.findall(project_mk + (makefile or "")))
    have = {m.group(1) for ln in (makefile or "").splitlines() if (m := MAKE_DEF.match(ln))}
    names = [n for n in sets if n in used and n not in have]
    head = "".join(sets[n] + "\n" for n in names)
    if makefile is None:
        return head + "include project.mk\n", names
    if not names and LOADS.search(makefile):
        return None, names
    tail = "" if LOADS.search(makefile) else "include project.mk\n"
    return head + makefile + ("" if makefile.endswith("\n") or not tail else "\n") + tail, names


def pytest_paths(text: str, removed: Callable[[str], bool]) -> tuple[str, list[str]]:
    """Answer 2: TEXT (pyproject.toml) without each `pythonpath` or `testpaths` entry that names a
    removed path (the key goes when empty), and the keys changed; ValueError when tomllib finds
    any other change."""
    lines, out, keys, table, i = text.splitlines(keepends=True), [], [], "", 0
    while i < len(lines):
        line, i = lines[i], i + 1
        table = line.strip() if line.lstrip().startswith("[") and "=" not in line else table
        key = PYTEST_KEY.match(line) if table == PYTEST_TABLE else None
        while key and line.count("[") > line.count("]") and i < len(lines):
            line, i = line + lines[i], i + 1
        value = tomllib.loads("v =" + line.split("=", 1)[1])["v"] if key else None
        keep = [v for v in value if not removed(str(v))] if isinstance(value, list) else value
        if not key or keep == value:
            out.append(line)
            continue
        keys.append(key.group(1))
        out += [f"{key.group(1)} = [{', '.join(json.dumps(v) for v in keep)}]\n"] if keep else []
    new = "".join(out)
    expect = tomllib.loads(text)
    pytest = expect.get("tool", {}).get("pytest", {}).get("ini_options", {})
    for name in keys:
        pytest[name] = [v for v in pytest[name] if not removed(str(v))]
        if not pytest[name]:
            del pytest[name]
    if tomllib.loads(new) != expect:
        raise ValueError("pytest settings")
    return new, keys


def breaks(left: list[tuple[str, int, str]], texts: Texts, stems: set[str]):
    """Answer 2: the kept lines that run or import a removed path (`breaks:`), and the rest."""
    hit: list[tuple[str, int, str]] = []
    rest: list[tuple[str, int, str]] = []
    for rel, n, text in left:
        code = not rel.startswith("docs/") and not rel.endswith(".md")
        run = code and not text.startswith(("#", "//")) and RUNS.search(text)
        (hit if run else rest).append((rel, n, text))
    for rel, text in texts:
        if rel.endswith(".py"):
            for n, line in enumerate(text.splitlines(), 1):
                if (m := IMPORT.match(line)) and m.group(1) in stems:
                    hit.append((rel, n, line.strip()))
    return sorted(hit), rest


def breaks_lines(hit: list[tuple[str, int, str]]) -> list[str]:
    if not hit:
        return []
    lines = [f"breaks: {len(hit)} kept lines run or import a removed path; yours to fix"]
    lines += [f"breaks: {rel}:{n}: {text}" for rel, n, text in hit[:MAX]]
    return lines + ([f"breaks: and {len(hit) - MAX} more"] if len(hit) > MAX else [])


def readers(own: list[str], texts: Texts) -> dict[str, str]:
    """Answer 3: each record that a kept file outside docs/ names by its path or its folder ->
    `<file>:<line>` of the first such line."""
    want = set(own) | {r.rsplit("/", n)[0] for r in own for n in range(1, r.count("/") + 1)}
    seen: dict[str, str] = {}
    for rel, text in texts:
        for n, line in enumerate(text.splitlines(), 1):
            for word in PATHS.findall(line):
                word = word.removeprefix("./").rstrip(".,:;/")
                if "/" in word and word in want:
                    seen.setdefault(word, f"{rel}:{n}")
    out = {}
    for rec in own:
        parts = rec.split("/")
        found = [seen[p] for k in range(len(parts), 0, -1) if (p := "/".join(parts[:k])) in seen]
        if found:
            out[rec] = found[0]
    return out


def keep_lines(read: dict[str, str]) -> list[str]:
    lines = [f"keep: {rec} (read by {where})" for rec, where in sorted(read.items())]
    more = [f"keep: and {len(lines) - MAX} more"] if len(lines) > MAX else []
    return lines[:MAX] + more


def suggest(name: str) -> str:
    if name.startswith("AGK_"):
        return name[4:]
    if name.startswith("__agk_"):
        return "__" + name[6:]
    return "app" + name[3:]


def names_lines(texts: Texts, paths: set[str]) -> list[str]:
    """Answer 5: the kit's names in kept code, report only (`Q-UH-3`); a name inside a base64
    run, a word or a removed file's name is none."""
    found: dict[str, list[str]] = {}
    filters: list[str] = []
    for rel, text in texts:
        for n, line in enumerate(text.splitlines(), 1):
            if FILTER.search(line):
                filters.append(f"{rel}:{n}")
            for m in NAME.finditer(line):
                a, b = m.span()
                while a and line[a - 1] in RUN_CHARS:
                    a -= 1
                while b < len(line) and line[b] in RUN_CHARS:
                    b += 1
                run = line[a:b]
                coded = len(run) >= 32 and any(c.isdigit() for c in run) and run != run.upper()
                if not coded and m.group(1) not in paths:
                    found.setdefault(m.group(1), []).append(rel)
    lines = [
        f"names: {name}: {len(files)} in {', '.join(sorted(set(files)))} -> {suggest(name)}"
        for name, files in sorted(found.items())
    ][:MAX]
    return lines + [
        f"names: {where} filters the environment by the AGK_ prefix; a rename changes it too"
        for where in filters
    ]


def check_lines(command: str, project_mk: str, unread: bool = False) -> list[str]:
    """Answer 4: the project's own test command, printed and never run (`Q-UH-2`)."""
    tail = " after the removal (the tool runs nothing of the project)"
    if unread and not PROJECT_TEST.search(project_mk):
        return [f"check: {UNREAD_LINE.format('project_tests')}; run the project's own tests{tail}"]
    if command.strip():
        return [f"check: run {command.strip()}{tail}; from project_tests of agk.toml"]
    if PROJECT_TEST.search(project_mk):
        return [
            f"check: run make project-test{tail}",
            "check: its recipes need bash on Windows (Git Bash or WSL)",
        ]
    return ["check: no project_tests configured; run the project's own tests after the removal"]


def branch_of(settings: dict) -> str:
    """Answer 8: `default_branch` (absent: main), refused by its name outside the branch form."""
    name = settings.get("default_branch", "main")
    if not isinstance(name, str) or not BRANCH.fullmatch(name) or ".." in name:
        raise ValueError("default_branch must be a branch name (setting default_branch)")
    return name


def branch_or_unread(settings: dict) -> str:
    return "<default branch>" if UNREAD in settings else branch_of(settings)


def refusal(settings: dict) -> str | None:
    if "personal" in settings:
        return "--handover does not apply to a personal sidecar (setting: personal)"
    try:
        branch_or_unread(settings)
    except ValueError as exc:
        return str(exc)
    return None


def quoted(items: Iterable[str]) -> str:
    return "'" + "' '".join(items) + "'"


def script(branch: str, local: bool, labels: tuple[str, ...], issues: tuple[str, ...], red: str):
    """Answer 6: the cleanup script in bash and PowerShell, printed whole; run by the person."""
    runs = "gh api 'repos/{owner}/{repo}/actions/runs?per_page=100' --jq '.workflow_runs[].id'"
    heads = "git ls-remote --heads origin"
    tags = "git ls-remote --tags --refs origin"
    red_q = f"gh issue list --state open --label agk-brief --search '{red} in:title' --json number"
    red_q += " --jq '.[].number'"
    by = "gh issue list --state open --label agk-"  # the kit's own report issues, by label
    issues = tuple(name.removeprefix("agk-") for name in issues)
    bash = [
        f"{heads} | awk '{{print $2}}' | grep -vx 'refs/heads/{branch}' "
        "| xargs -r -n 20 git push origin --delete",
        f"{tags} | awk '{{print $2}}' | xargs -r -n 20 git push origin --delete",
        f'while ids=$({runs}) && [ -n "$ids" ]; do n=0; for id in $ids; do '
        'gh api -X DELETE "repos/{owner}/{repo}/actions/runs/$id" && n=$((n + 1)); done; '
        '[ "$n" -gt 0 ] || break; done',  # a pass that deletes nothing ends the loop
        "gh cache delete --all",
        f"{red_q} | xargs -r -n 1 gh issue close",
        f"for l in {quoted(issues)}; do {by}\"$l\" --json number --jq '.[].number' "
        "| xargs -r -n 1 gh issue close; done",
        f'for l in {quoted(labels)}; do gh label delete "$l" --yes; done',
    ]
    each = "for ($i = 0; $i -lt $r.Count; $i += 20) { git push origin --delete "
    each += "$r[$i..([Math]::Min($i + 19, $r.Count - 1))] }"
    split = "ForEach-Object { ($_ -split '\\s+')[1] }"
    pwsh = [
        f"$r = @({heads} | {split} | Where-Object {{ $_ -ne 'refs/heads/{branch}' }}); {each}",
        f"$r = @({tags} | {split}); {each}",
        f"do {{ $ids = @({runs}); $n = 0; foreach ($id in $ids) {{ "
        'gh api -X DELETE "repos/{owner}/{repo}/actions/runs/$id"; if ($LASTEXITCODE -eq 0) '
        "{ $n++ } } } while ($ids.Count -gt 0 -and $n -gt 0)",
        "gh cache delete --all",
        f"{red_q} | ForEach-Object {{ gh issue close $_ }}",
        f"foreach ($l in @({', '.join(repr(x) for x in issues)})) {{ {by}$l --json number "
        "--jq '.[].number' | ForEach-Object { gh issue close $_ } }",
        f"foreach ($l in @({', '.join(repr(x) for x in labels)})) {{ gh label delete $l --yes }}",
    ]
    if local:  # no workflow runs and no caches in local mode
        bash, pwsh = bash[:2] + bash[4:], pwsh[:2] + pwsh[4:]
    return bash, pwsh


def lines(settings: dict, ruleset: str, name: str, origin: bool, gh: dict) -> list[str]:
    """Answer 6: the hand-over, in order, printed and never run; no ADR skeleton (`Q-UH-1`)."""
    branch, local = branch_or_unread(settings), settings.get("execution") == "local"
    unread = (
        [
            f"hand-over: {UNREAD_LINE.format('default_branch')}; put its name for "
            "<default branch> below"
        ]
        if UNREAD in settings
        else []
    )
    ruleset_line = (
        '3. ruleset: skip (execution = "local": no ruleset and no environment)'
        if local
        else f"3. ruleset: an admin's act: delete or relax the ruleset {ruleset} and the "
        f"`{gh['env']}` environment (Settings), or push to a new repository instead"
    )
    bash, pwsh = script(branch, local, gh["labels"], gh["issues"], gh["red"])
    return [
        "hand-over: printed, never run; each line is the person's act; the history is replaced, "
        "so no ADR skeleton",
        *unread,
        f"1. sessions: {gh['stop']}",
        f'2. backup: git clone --mirror "$(git remote get-url origin)" '
        f"'../{SAFE.sub('-', name)}-history.git' (outside the work tree)",
        ruleset_line,
        f"4. fresh commit: one commit on {branch}: git checkout --orphan agk-handover; "
        "git status --short --ignored (review it: the removal took the kit's .gitignore lines out, "
        "so put back in .gitignore every file that must not be committed, such as .env and "
        ".claude/settings.local.json, before the next command); git add -A; "
        f'git commit -m "Initial commit"; git branch -M {branch}; git push --force origin {branch}',
        f"5. check: git log --oneline origin/{branch} shows one commit",
        "6. cleanup: one script in two forms; run one from the work tree with gh signed in",
        "bash:",
        *bash,
        "PowerShell:",
        *pwsh,
        "then: GitHub keeps old commits behind closed pull requests until its support purges "
        "them; every clone is made again; the backup is the one copy of the old history",
        *([] if origin else ["no remote named origin was found: add it before these lines"]),
    ]
