# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""Print one agk configuration value (lists space-joined); used by agk.mk.

Usage: python3 scripts/agk/config.py KEY
KEY is one of default_branch, test_dirs, lint_paths, project_tests.

`guard_settings(root)` reads the `[guard]` table of agk.toml (SPEC-0042 rule 1, brief #561): it may
only add to the data guard's built-in rules. An unknown key, a key of the wrong kind, a pattern that
does not compile or an `allow_paths` entry that is not one relative file with a reason (or that
names a built-in secret file) is refused, naming the setting and never the value. An
`allow_paths` or `allowed_hosts` entry counts only when the same entry is in agk.toml at
`origin/<default branch>` as last fetched (no network), so a branch cannot loosen its own guard.

`model_settings(root)` reads the optional `[models]` table (SPEC-0045 rules 1 to 3, brief #623):
each of the five kinds gets a tier and an effort, the table's or rule 2's default; a kind, tier or
effort outside the lists, a non-string value or `review` below `strongest` at `high` is refused,
naming `setting: models.<kind>` and never the value. `model_names(root)` reads the optional
`[models.names]` table, a tier to a project's model name, which the kit never ships. No check,
gate or reading list reads either in this build (rule 1). `model_providers(root)` reads the
optional `[models.providers]` table (SPEC-0053 rule 3, brief #763): a tier to its ordered list of
plain labels. `model_prices(root)` reads the optional `[models.prices]` table (SPEC-0045 rule 8,
brief #798 build (a)): a tier to a price per million tokens, 0 or more; the kit ships none.

`failures_settings(root)` reads the optional `[failures]` table (SPEC-0046 rule 2, brief #634):
`issues` and `artifacts` (booleans, false) and `artifact_paths` (relative path patterns, empty).
An unknown key or a value of the wrong kind is refused, naming `setting: failures.<key>` and never
the value.

`capacity_settings(root)` reads the optional `[capacity]` table (SPEC-0034 rule 1, brief #842,
ADR-0409; `builders_run` is `here` or `cloud`, ADR-0435); an unknown key or a wrong value is
refused, naming `setting: capacity.<key>`.

`scorecard_settings(root)` reads the optional `[scorecard]` table (SPEC-0047 rule 3, brief #713):
a line per metric and the windows `trend_weeks` and `close_weeks`, else the kit defaults. An
unknown key, a non-number or a negative number is refused, naming `setting: scorecard.<key>`.

`caps_settings(root)` reads the optional `[caps]` table (SPEC-0049 rule 2, brief #714): `S`, `M`
and `L`, each `{ tokens = <n>, hours = <h> }`, whole numbers above zero, a larger size never below
a smaller one; the kit's `DEFAULT_CAPS` without the table, None for a table holding only
`enabled = false` (amendment 316, brief #2459). Any other shape is refused, naming
`setting: caps.<key>` (`caps.enabled` for an `enabled` in another form or place).

`brief_code_paths(root)` reads `brief_code_paths` of the `[flow]` table (amendment 168 of SPEC-0030
rule 4, brief #1121, ADR-0479): the most code paths a brief of `Size: S` and of `Size: M` may name,
`{ S = 3, M = 6 }` when unset. A table of other keys, or a value that is not a whole number of 1 or
more, is refused naming `setting: flow.brief_code_paths`, never the value.

`stop_check_mode(root)` reads `stop_check` of the `[flow]` table (brief #1254, ADR-0531): `changed`
(the default), `full` or `off`, the mode of the stop hook. Another value, or `off` while
`review_mode` is `solo`, is refused naming `setting: flow.stop_check`, never the value.

`write_check_mode(root)` reads `write_check` of the `[flow]` table (brief #2584, ADR-1052): `on`
(the default) or `off`, the mode of the write hook `.claude/hooks/write_check.py`. Another value, or
`off` while `review_mode` is `solo`, is refused naming `setting: flow.write_check`, never the value.

`owner_wait_settings(root)` reads three keys of the real `[flow]` table (brief #1282, ADR-0543):
`owner_wait_minutes` (a whole number, 0 or more, 30 when unset; 0 parks at once),
`owner_rest_hours` (empty when unset, else `"HH:MM-HH:MM"`, which may cross midnight) and
`owner_utc_offset` (`"+00:00"` when unset, a fixed offset `"+HH:MM"` or `"-HH:MM"`, so no time-zone
database is needed). A bad value is refused naming `setting: flow.<key>`, never the value.

`steward_settings(root)` reads the optional `[steward]` table (SPEC-0059 rule 12, brief #1320,
ADR-0557): `auto_file`, `false` or a whole number from 0 to 3, 0 when unset, and `fix_briefs`,
`true` or `false` (default, brief #1715, ADR-0714). An unknown key or another value is refused
naming `setting: steward.<key>`, never the value.

`autopilot_settings(root)` reads the optional `[autopilot]` table (SPEC-0064 rules 7 and 8, brief
#1390, ADR-0587): `mode` (`off`, `assist` or `on`; `assist` when the table names none, None with no
table, when today's `auto_start`, `launch_adapter` and `[capacity]` decide for one release),
`interval_minutes` (5), `daily_budget` (absent or `"off"`: no limit; else whole tokens above 0) and
`show_jobs`, with `legacy`, the names of those old settings still set, and `adapter` (brief #1480,
ADR-0628: the launch adapter in `[flow] launch_adapter`'s form, None when unset or ""). An unknown
key or another value is refused naming `setting: autopilot.<key>`, never the value. Brief #2492
(ADR-1027): `adapter_windows` and `adapter_wsl`, one adapter per side of a laptop with WSL, and
`primary` (`wsl` or `windows`), the side that works while the other stands by.

`project_lint_paths(root)` reads the top-level `project_lint_paths` (SPEC-0072 rule 6, brief #1589,
ADR-0669): the globs of the product code the standards pack reads, None when unset (the pack then
reads the paths of `[architecture] layers`). Anything but a non-empty list of relative globs is
refused naming `setting: project_lint_paths`, never the value. `lint_paths` is not changed by it.

`TABLE_KEYS["kit"]` names the `[kit]` table of a clean project (SPEC-0071 rules 2 and 6, briefs
#1453 and #1455, ADR-0613): `layout` and `plugin_version`, which `kit_root.py` reads; the start
check is `kit_root.pin_refusal`, run by `common` on import.
"""

from __future__ import annotations

import math
import re
import sys
import tomllib
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from common import (
    DEFAULT_CONFIG,
    CheckError,
    config_source,
    load_config,
    repo_root,
    run,
    show,
    utf8_output,
)
from common import _verify as verify_ref

NAME = "config"
GUARD_LISTS = ("deny_paths", "deny_commands", "allowed_hosts")
GUARD_KEYS = ("patterns", *GUARD_LISTS, "allow_paths")
PATTERN_NAME = re.compile(r"[A-Za-z0-9_-]+")


class GuardSettingError(CheckError):
    """The `[guard]` table is refused (exit 2); the message names the setting, never the value."""


def _refuse(key: str) -> GuardSettingError:
    return GuardSettingError(f"the [guard] table is refused (setting: [guard] {key})")


def _strings(table: dict, key: str) -> list[str]:
    value = table.get(key, [])
    if not isinstance(value, list) or not all(isinstance(v, str) and v.strip() for v in value):
        raise _refuse(key)
    return list(value)


def _allow_path(entry: object) -> dict:
    from guard import secret_file_name  # noqa: PLC0415 - agk.mk runs config.py without guard.py

    if not isinstance(entry, dict) or set(entry) != {"path", "reason"}:
        raise _refuse("allow_paths")
    path, reason = entry["path"], entry["reason"]
    if not isinstance(path, str) or not isinstance(reason, str) or not reason.strip():
        raise _refuse("allow_paths")
    parts = path.replace("\\", "/").split("/")
    if (
        not path
        or path.startswith(("/", "~", "\\"))
        or re.match(r"[A-Za-z]:", path)
        or any(c in path for c in "*?[]{}")
        or ".." in parts
        or secret_file_name(path)
    ):
        raise _refuse("allow_paths")
    return {"path": path, "reason": reason}


def _guard_table(source: dict) -> dict:
    """The validated `[guard]` table of one agk.toml, with every key present."""
    table = source.get("guard", {})
    if not isinstance(table, dict):
        raise _refuse("guard")
    for key in table:
        if key not in GUARD_KEYS:
            raise _refuse(key)
    patterns = []
    raw = table.get("patterns", [])
    if not isinstance(raw, list):
        raise _refuse("patterns")
    for entry in raw:
        if not isinstance(entry, dict) or set(entry) != {"name", "regex"}:
            raise _refuse("patterns")
        name, regex = entry["name"], entry["regex"]
        if (
            not isinstance(name, str)
            or not PATTERN_NAME.fullmatch(name)
            or not isinstance(regex, str)
        ):
            raise _refuse("patterns")
        try:
            re.compile(regex)
        except re.error:
            raise _refuse("patterns") from None
        patterns.append((name, regex))
    allow = table.get("allow_paths", [])
    if not isinstance(allow, list):
        raise _refuse("allow_paths")
    settings = {"patterns": patterns, **{k: _strings(table, k) for k in GUARD_LISTS}}
    settings["allow_paths"] = [_allow_path(e) for e in allow]
    return settings


PROJECT_LINT = "project_lint_paths"


def project_lint_paths(root: Path) -> list[str] | None:
    """SPEC-0072 rule 6: the product globs the pack reads; None when unset (the layers' paths)."""
    value = config_source(root).get(PROJECT_LINT)
    if value is None:
        return None
    good = isinstance(value, list) and value and all(isinstance(v, str) for v in value)
    if not good or any(
        not v.strip() or v.startswith(("/", "\\")) or ":" in v or ".." in re.split(r"[/\\]", v)
        for v in value
    ):
        raise CheckError(f"not an accepted value (setting: {PROJECT_LINT})")
    return list(value)


TOUCHED_SETTING = "touched_files"


def touched_files(root: Path) -> str:
    """Brief #1844 (ADR-0773): `hold` (absent, the default: rule 7's no-rise) or `meet` (a file
    the change touches is held to 0 by the pack's steps); another value is refused, never named."""
    value = config_source(root).get(TOUCHED_SETTING, "hold")
    if value not in ("hold", "meet") or not isinstance(value, str):
        raise CheckError(f"not an accepted value (setting: {TOUCHED_SETTING})")
    return value


def guard_settings(root: Path) -> dict:
    """The `[guard]` additions that count; raises GuardSettingError when the table is refused."""
    try:
        source = config_source(root)
    except (OSError, ValueError):
        raise _refuse("guard") from None
    settings = _guard_table(source)
    branch = load_config(root)["default_branch"]
    default_text = show(root, f"origin/{branch}", "agk.toml")
    try:
        default = _guard_table(tomllib.loads(default_text)) if default_text else None
    except (CheckError, ValueError):
        default = None  # an unreadable or refused default-branch table: no escape counts
    for key in ("allow_paths", "allowed_hosts"):
        settings[key] = [e for e in settings[key] if default and e in default[key]]
    return settings


def guard_patterns(start: Path) -> list:
    """The `[guard] patterns` of the nearest agk.toml at or above START, read with no program and
    no network, for the log reader (SPEC-0042 rule 11): patterns only add, so they need no
    default-branch check. No agk.toml means none; a refused table raises GuardSettingError."""
    for folder in (start, *start.parents):
        path = folder / "agk.toml"
        if path.is_file():
            try:
                source = tomllib.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                raise _refuse("guard") from None
            return _guard_table(source)["patterns"]
    return []


# --- the [models] table (SPEC-0045 rules 1 to 3, brief #623) ---------------------------------

MODEL_KINDS = ("design", "review", "build", "small", "mechanical")
MODEL_TIERS = ("strongest", "mid", "fast")
MODEL_EFFORTS = ("low", "medium", "high")  # (verify: the names a runtime accepts, Q-S0045-2)
# Rule 2's defaults (verify: what the conductor uses today; no file records it, Q-S0045-14).
MODEL_DEFAULTS = {
    "design": ("strongest", "high"),
    "review": ("strongest", "high"),
    "build": ("strongest", "medium"),
    "small": ("mid", "low"),
    "mechanical": ("mid", "low"),
}
# Rules 2 and 6: a reviewer runs on `strongest`, at `high` for a first review (Q-623-1).
REVIEW_FLOOR = {"tier": "strongest", "effort": "high"}
MODEL_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")  # SPEC-0053 rule 3


class ModelSettingError(CheckError):
    """The `[models]` table is refused (exit 2); the message names the setting, never the value."""


def _refuse_model(setting: str) -> ModelSettingError:
    return ModelSettingError(f"the [models] table is refused (setting: {setting})")


def _models_table(root: Path) -> dict:
    """The raw `[models]` table of agk.toml, {} when there is none; an unreadable file refuses."""
    try:
        table = config_source(root).get("models", {})
    except (OSError, ValueError):
        raise _refuse_model("models") from None
    if not isinstance(table, dict):
        raise _refuse_model("models")
    return table


def model_names(root: Path) -> dict[str, str]:
    """The optional `[models.names]` table: a tier to a project's own model name (rule 3)."""
    names = _models_table(root).get("names", {})
    if not isinstance(names, dict):
        raise _refuse_model("models.names")
    for tier, name in names.items():
        if tier not in MODEL_TIERS or not isinstance(name, str) or not name.strip():
            raise _refuse_model(f"models.names.{tier}")
    return dict(names)


def model_providers(root: Path) -> dict[str, list[str]]:
    """The optional `[models.providers]` table: a tier to its labels in the order of trial
    (SPEC-0053 rule 3). An unknown tier names only the table, for a key may be anything."""
    table = _models_table(root).get("providers", {})
    if not isinstance(table, dict):
        raise _refuse_model("models.providers")
    names = model_names(root)
    seen: set[str] = set()
    for tier, labels in table.items():
        if tier not in MODEL_TIERS:
            raise _refuse_model("models.providers")
        if (
            not isinstance(labels, list)
            or not labels
            or not all(isinstance(x, str) and MODEL_LABEL.fullmatch(x) for x in labels)
            or len(set(labels)) != len(labels)
            or seen & set(labels)
            or labels[0] != names.get(tier, labels[0])
        ):
            raise _refuse_model(f"models.providers.{tier}")
        seen |= set(labels)
    return {tier: list(labels) for tier, labels in table.items()}


class ProviderRefused(CheckError):
    """A fallback label is refused (exit 2); the message names the option, never the value."""


def next_provider(root: Path, tier: str, after: str | None, option: str = "--after") -> str | None:
    """The label after AFTER in TIER's list of `[models.providers]`, the first when AFTER is None,
    and None when none is left or the tier has no list (SPEC-0053 rule 4, brief #2433 answer 1). An
    AFTER outside a list is refused naming OPTION; it is never a label of another tier."""
    labels = model_providers(root).get(tier, [])
    if after is None or not labels:
        return labels[0] if labels and after is None else None
    if after not in labels:
        raise ProviderRefused(f"the fallback is refused (option: {option})")
    rest = labels[labels.index(after) + 1 :]
    return rest[0] if rest else None


def model_prices(root: Path) -> dict[str, int | float]:
    """The optional `[models.prices]` table (rule 8): a tier to a price per million tokens, an
    integer or a decimal of 0 or more. An unknown tier names only the table, for a key may be
    anything; a bad price names its tier."""
    table = _models_table(root).get("prices", {})
    if not isinstance(table, dict):
        raise _refuse_model("models.prices")
    for tier, price in table.items():
        if tier not in MODEL_TIERS:
            raise _refuse_model("models.prices")
        if type(price) not in (int, float) or not math.isfinite(price) or price < 0:
            raise _refuse_model(f"models.prices.{tier}")
    return dict(table)


ROUTE_KEYS = ("task", "flag", "slots")
SLOT_NAME = re.compile(r"s([1-9]\d*)")


def _route_problem(route: object, start: str, slots: int, has_name: bool) -> bool:
    """Whether one route of rule 3 is refused: exactly one of `task`, `flag` or `slots`, of the
    shape rule 3 gives and allowed under `builder_start` (amendment 145, item 1)."""
    if not isinstance(route, dict) or len(route) != 1 or next(iter(route)) not in ROUTE_KEYS:
        return True
    key, value = next(iter(route.items()))
    if key == "task":
        return start != "start" or not (isinstance(value, str) and MODEL_LABEL.fullmatch(value))
    if key == "flag":
        return start != "start" or value is not True or not has_name
    if start != "assign" or not isinstance(value, list) or not value:
        return True
    found = [SLOT_NAME.fullmatch(x) if isinstance(x, str) else None for x in value]
    return not all(m and int(m.group(1)) <= slots for m in found) or len(set(value)) != len(value)


def model_routes(root: Path, start: str = "start", slots: int = 0) -> dict[str, dict]:
    """The optional `[models.routes]` table (SPEC-0045 rule 3): a tier to one route, `{ task =
    "<label>" }` or `{ flag = true }` under `builder_start = "start"`, `{ slots = [...] }` under
    `assign`. A table that routes any tier routes `strongest`; under `assign` each slot `s1` to
    `s<slots>` is in exactly one route. A refusal names the setting, never the value."""
    table = _models_table(root).get("routes", {})
    if not isinstance(table, dict):
        raise _refuse_model("models.routes")
    if not table:
        return {}
    if any(tier not in MODEL_TIERS for tier in table) or "strongest" not in table:
        raise _refuse_model("models.routes")
    names, providers = model_names(root), model_providers(root)
    for tier, route in table.items():
        has_name = tier in names or bool(providers.get(tier))
        if _route_problem(route, start, slots, has_name):
            raise _refuse_model(f"models.routes.{tier}")
    if start == "assign":
        listed = [s for route in table.values() for s in route["slots"]]
        if sorted(listed) != sorted(f"s{n}" for n in range(1, slots + 1)):
            raise _refuse_model("models.routes")
    return {tier: dict(route) for tier, route in table.items()}


def route_of(routes: dict[str, dict], tier: str) -> tuple[str, dict] | None:
    """Rule 5: the route of a tier, else of the next stronger tier, never a weaker one; None with
    no table (today's one route)."""
    if not routes:
        return None
    for name in MODEL_TIERS[: MODEL_TIERS.index(tier) + 1][::-1]:
        if name in routes:
            return name, routes[name]
    return None  # unreachable: a table without `strongest` is refused


def model_settings(root: Path) -> dict[str, dict[str, str]]:
    """The tier and effort of every kind (rule 2): the table's entry or the default. A kind, tier
    or effort outside the lists, a value that is not a string, an entry that is not exactly
    `{ tier, effort }` and `review` below `strongest` at `high` are refused."""
    table = _models_table(root)
    model_providers(root)
    model_prices(root)
    model_reader(root)
    settings = {k: {"tier": t, "effort": e} for k, (t, e) in MODEL_DEFAULTS.items()}
    for kind, entry in table.items():
        if kind in ("names", "providers", "prices", "routes", "conductor", "reader"):
            continue
        if (
            kind not in MODEL_KINDS
            or not isinstance(entry, dict)
            or set(entry) != {"tier", "effort"}
            or entry["tier"] not in MODEL_TIERS
            or entry["effort"] not in MODEL_EFFORTS
            or (kind == "review" and entry != REVIEW_FLOOR)
        ):
            raise _refuse_model(f"models.{kind}")
        settings[kind] = {"tier": entry["tier"], "effort": entry["effort"]}
    return settings


# Brief #2326 build (b), amendment 296 (ADR-0982): the large-read nudge and its mark in lines.
READER_DEFAULTS = {"nudge": False, "lines": 350}
READER_LINES = range(100, 20001)


def model_reader(root: Path) -> dict:
    """`[models] reader = { nudge, lines }` with its defaults: `nudge` a boolean, `lines` a whole
    number from 100 to 20000; any other shape is refused naming `setting: models.reader`."""
    entry = _models_table(root).get("reader", {})
    if not isinstance(entry, dict) or set(entry) - set(READER_DEFAULTS):
        raise _refuse_model("models.reader")
    got = {**READER_DEFAULTS, **entry}
    if type(got["nudge"]) is not bool or type(got["lines"]) is not int:
        raise _refuse_model("models.reader")
    if got["lines"] not in READER_LINES:
        raise _refuse_model("models.reader")
    return got


# Brief #1359 answer 3 (ADR-0571): a project may pin every conductor pass to `strongest`.
CONDUCTOR_PINS = ("strongest",)


def conductor_pin(root: Path) -> str | None:
    """`[models] conductor`, the one pin of the conductor's pass tier, else None; another value
    is refused, naming the setting."""
    value = _models_table(root).get("conductor")
    if value is None:
        return None
    if value not in CONDUCTOR_PINS:
        raise _refuse_model("models.conductor")
    return value


FAILURES_DEFAULTS = {"issues": False, "artifacts": False, "artifact_paths": []}


class FailuresSettingError(CheckError):
    """The `[failures]` table is refused (exit 2), naming the setting and never the value."""


def _refuse_failures(setting: str) -> FailuresSettingError:
    return FailuresSettingError(f"the [failures] table is refused (setting: {setting})")


def _relative(value: object) -> bool:
    """A non-empty path pattern inside the run's folder: not absolute, no drive, no `..` part."""
    if not isinstance(value, str) or not value.strip() or "\\" in value:
        return False
    return not value.startswith("/") and ":" not in value and ".." not in value.split("/")


def failures_settings(root: Path) -> dict:
    """The three `[failures]` settings (rule 2): the table's value or the default."""
    try:
        table = config_source(root).get("failures", {})
    except (OSError, ValueError):
        raise _refuse_failures("failures") from None
    if not isinstance(table, dict) or any(k not in FAILURES_DEFAULTS for k in table):
        raise _refuse_failures("failures")
    for key in ("issues", "artifacts"):
        if not isinstance(table.get(key, False), bool):
            raise _refuse_failures(f"failures.{key}")
    paths = table.get("artifact_paths", [])
    if not isinstance(paths, list) or not all(_relative(p) for p in paths):
        raise _refuse_failures("failures.artifact_paths")
    return {**FAILURES_DEFAULTS, **table, "artifact_paths": list(paths)}


# --- the [scorecard] table (SPEC-0047 rule 3, brief #713) ------------------------------------

# The kit's lines, all guesses until build (f) measures four weeks (verify). None: no line (a
# count reported and judged by its trend), or, for the rule counts, the totals of the budget file.
SCORECARD_LINES: dict[str, float | None] = {
    "full_check_minutes": 20,
    "prepush_seconds": 300,  # the [testing] budget_seconds default
    "red_hours": 4,
    "flaky_rate": 2,
    "fix_list_rate": 50,
    "lead_time_hours": 48,
    "restore_hours": 4,
    "ci_minutes_per_merge": 30,
    "rule_words": None,
    "rule_lines": None,
    "old_failure_issues": 0,
    "verify_marks": None,
    "verify_oldest_days": 90,
    "residuals_past_due": 0,
    "pins_behind": None,
    "pins_oldest_gap_days": 180,
    "kit_releases_behind": 3,
    "stale_guides": 0,
    "stale_playbooks": 0,  # amendment 313, brief #2429: a whole number (verify)
    "shallow_files": 0,  # amendment 239, brief #2401: a whole number (verify)
    "goals_not_met": 0,  # SPEC-0051 rule 9 (verify)
}
SCORECARD_WINDOWS = {"trend_weeks": 4, "close_weeks": 2}  # (verify)


class ScorecardSettingError(CheckError):
    """The `[scorecard]` table is refused, naming the setting and never the value."""


def _refuse_scorecard(setting: str) -> ScorecardSettingError:
    return ScorecardSettingError(f"the [scorecard] table is refused (setting: {setting})")


def scorecard_settings(root: Path) -> dict:
    """`lines` (metric to number or None) and the two windows: the table's or the default. A
    window is a whole number of weeks, at least 1."""
    try:
        table = config_source(root).get("scorecard", {})
    except (OSError, ValueError):
        raise _refuse_scorecard("scorecard") from None
    if not isinstance(table, dict) or any(
        k not in SCORECARD_LINES and k not in SCORECARD_WINDOWS for k in table
    ):
        raise _refuse_scorecard("scorecard")
    for key, value in table.items():
        number = isinstance(value, int | float) and not isinstance(value, bool) and value >= 0
        if key in SCORECARD_WINDOWS:
            number = number and isinstance(value, int) and value >= 1
        if key in ("shallow_files", "stale_playbooks"):  # counts of files (briefs #2401, #2429)
            number = number and isinstance(value, int)
        if not number:
            raise _refuse_scorecard(f"scorecard.{key}")
    lines = {k: table.get(k, v) for k, v in SCORECARD_LINES.items()}
    return {"lines": lines, **{k: table.get(k, v) for k, v in SCORECARD_WINDOWS.items()}}


# --- the [caps] table (SPEC-0049 rule 2, brief #714) -----------------------------------------

CAP_SIZES = ("S", "M", "L")  # smallest first: a larger size is never below a smaller one
CAP_KEYS = ("tokens", "hours")
# The kit's default caps (amendment 316, ADR-1007): the owner's values of Q-B9-1 on brief #2459,
# retuned only by SPEC-0049 rule 13.
DEFAULT_CAPS = {
    "S": {"tokens": 50_000_000, "hours": 4},
    "M": {"tokens": 150_000_000, "hours": 12},
    "L": {"tokens": 300_000_000, "hours": 24},
}


class CapsSettingError(CheckError):
    """The `[caps]` table is refused, naming the setting and never the value."""


def _refuse_caps(setting: str) -> CapsSettingError:
    return CapsSettingError(f"the [caps] table is refused (setting: {setting})")


def caps_settings(root: Path) -> dict | None:
    """Each size's `{tokens, hours}` cap: the table's, the defaults without it, or None when the
    table holds only `enabled = false` (nothing is capped)."""
    try:
        source = config_source(root)
    except (OSError, ValueError):
        raise _refuse_caps("caps") from None
    if "caps" not in source:
        return {size: dict(cap) for size, cap in DEFAULT_CAPS.items()}
    table = source["caps"]
    if not isinstance(table, dict):
        raise _refuse_caps("caps")
    if "enabled" in table:
        table = dict(table)
        enabled = table.pop("enabled")
        if type(enabled) is not bool or enabled != bool(table):  # off alone, on beside the sizes
            raise _refuse_caps("caps.enabled")
        if not enabled:
            return None
    for size in [*table, *CAP_SIZES]:
        entry = table.get(size)
        if (
            size not in CAP_SIZES
            or not isinstance(entry, dict)
            or set(entry) != set(CAP_KEYS)
            or not all(type(entry[k]) is int and entry[k] > 0 for k in CAP_KEYS)
        ):
            raise _refuse_caps(f"caps.{size}")
    for smaller, larger in zip(CAP_SIZES, CAP_SIZES[1:], strict=False):
        if any(table[larger][k] < table[smaller][k] for k in CAP_KEYS):
            raise _refuse_caps(f"caps.{larger}")
    return {size: dict(table[size]) for size in CAP_SIZES}


# --- the size of a brief (amendment 168 of SPEC-0030 rule 4, brief #1121, ADR-0479) ---------------

BRIEF_CODE_PATHS = {"S": 3, "M": 6}


class BriefSizeSettingError(CheckError):
    """`[flow] brief_code_paths` is refused, naming the setting and never the value."""


def brief_code_paths(root: Path) -> dict[str, int]:
    """The most code paths each of `Size: S` and `Size: M` allows; the defaults when unset."""
    refused = BriefSizeSettingError(
        "rule 4: the setting is refused (setting: flow.brief_code_paths)"
    )
    try:
        flow = config_source(root).get("flow", {})
    except (OSError, ValueError):
        raise refused from None
    value = flow.get("brief_code_paths", BRIEF_CODE_PATHS) if isinstance(flow, dict) else None
    if (
        not isinstance(value, dict)
        or not set(value) <= set(BRIEF_CODE_PATHS)
        or not all(type(n) is int and n >= 1 for n in value.values())
    ):
        raise refused
    return BRIEF_CODE_PATHS | value


# --- the brief study's Prior warnings (brief #1819, ADR-0758, Maintainer answer Q-F11-1) -------

BRIEF_PRIOR_WARNINGS = 10


class BriefPriorSettingError(CheckError):
    """`[flow] brief_prior_warnings` is refused, naming the setting and never the value."""


def brief_prior_warnings(root: Path) -> int:
    """The most strong Accepted ADRs the brief study warns for: a whole number, 10 when unset."""
    refused = BriefPriorSettingError("the setting is refused (setting: flow.brief_prior_warnings)")
    try:
        flow = config_source(root).get("flow", {})
    except (OSError, ValueError):
        raise refused from None
    value = (
        flow.get("brief_prior_warnings", BRIEF_PRIOR_WARNINGS) if isinstance(flow, dict) else None
    )
    if type(value) is not int or value < 0:
        raise refused
    return value


# --- the day the brief study fails from (brief #1815, ADR-0757) ---------------------------------

DAY_FORM = re.compile(r"\d{4}-\d{2}-\d{2}")


class BriefStudyDaySettingError(CheckError):
    """`[flow] brief_study_fails_from` is refused, naming the setting and never the value."""


def brief_study_fails_from(root: Path) -> date | None:
    """The UTC day from which a brief filed without its study lines fails: a TOML date or a
    `"YYYY-MM-DD"` string; None when unset (the study lines only warn)."""
    refused = BriefStudyDaySettingError(
        "rule 4: the setting is refused (setting: flow.brief_study_fails_from)"
    )
    try:
        flow = config_source(root).get("flow", {})
    except (OSError, ValueError):
        raise refused from None
    value = flow.get("brief_study_fails_from") if isinstance(flow, dict) else None
    if value is None:
        return None
    if type(value) is date:
        return value
    if isinstance(value, str) and DAY_FORM.fullmatch(value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            raise refused from None
    raise refused


# --- the day the brief practice fails from (brief #2402, ADR-0993) ------------------------------


class BriefPracticeDaySettingError(CheckError):
    """`[flow] brief_practice_fails_from` is refused, naming the setting and never the value."""


def brief_practice_fails_from(root: Path) -> date | None:
    """The UTC day from which a brief without its Evidence, three answers or redesign line fails:
    a TOML date or a `"YYYY-MM-DD"` string; None when unset, so they only warn (Q-2402-1: a
    default day would fail every project, and every test root, that never set one)."""
    refused = BriefPracticeDaySettingError(
        "rule 4: the setting is refused (setting: flow.brief_practice_fails_from)"
    )
    try:
        flow = config_source(root).get("flow", {})
    except (OSError, ValueError):
        raise refused from None
    value = flow.get("brief_practice_fails_from") if isinstance(flow, dict) else None
    if value is None:
        return None
    if type(value) is date:
        return value
    if isinstance(value, str) and DAY_FORM.fullmatch(value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            raise refused from None
    raise refused


# --- how often requirement statuses follow their proof (brief #2428, ADR-0999) -----------------

STATUS_HOURS = 24
STATUS_HOURS_MAX = 720


class StatusHoursSettingError(CheckError):
    """`[flow] status_hours` is refused, naming the setting and never the value."""


def status_hours(root: Path) -> int:
    """The least hours between two `req_status.py report --save` runs of the supervisor's pass
    (SPEC-0010 rule 28): 24 when unset, 0 off, a whole number up to 720."""
    refused = StatusHoursSettingError(
        f"[flow] status_hours must be a whole number from 0 to {STATUS_HOURS_MAX} "
        "(setting: flow.status_hours)"
    )
    try:
        flow = config_source(root).get("flow", {})
    except (OSError, ValueError):
        raise refused from None
    value = flow.get("status_hours", STATUS_HOURS) if isinstance(flow, dict) else STATUS_HOURS
    if type(value) is not int or not 0 <= value <= STATUS_HOURS_MAX:
        raise refused
    return value


# --- the stop hook's mode (brief #1254, ADR-0531) -------------------------------------------------

STOP_CHECK_MODES = ("changed", "full", "off")


class StopCheckSettingError(CheckError):
    """`[flow] stop_check` is refused, naming the setting and never the value."""


def stop_check_mode(root: Path) -> str:
    """The stop hook's mode: `changed` when unset; `off` is refused in solo review mode."""
    refused = StopCheckSettingError("the setting is refused (setting: flow.stop_check)")
    try:
        source = config_source(root)
    except (OSError, ValueError):
        raise refused from None
    flow = source.get("flow", {})
    value = flow.get("stop_check", "changed") if isinstance(flow, dict) else None
    if value not in STOP_CHECK_MODES:
        raise refused
    if value == "off" and source.get("review_mode") == "solo":
        raise refused
    return value


# --- the write hook's mode (brief #2584, ADR-1052) ------------------------------------------------

WRITE_CHECK_MODES = ("on", "off")


class WriteCheckSettingError(CheckError):
    """`[flow] write_check` is refused, naming the setting and never the value."""


def write_check_mode(root: Path) -> str:
    """The write hook's mode: `on` when unset; `off` is refused in solo review mode."""
    refused = WriteCheckSettingError("the setting is refused (setting: flow.write_check)")
    try:
        source = config_source(root)
    except (OSError, ValueError):
        raise refused from None
    flow = source.get("flow", {})
    value = flow.get("write_check", "on") if isinstance(flow, dict) else None
    if value not in WRITE_CHECK_MODES:
        raise refused
    if value == "off" and source.get("review_mode") == "solo":
        raise refused
    return value


# --- which kit GitHub jobs run (brief #2410, ADR-0653, SPEC-0032 rule 15) -------------------------

ACTIONS_SETTING = "actions"
ACTIONS_VALUES = ("full", "events", "off")
ACTIONS_VARIABLE = "AGK_ACTIONS"
# The kit's workflows: the eight kit/manifest.json installs and the kit's own tag check.
KIT_WORKFLOWS = (
    "agk-brief.yml",
    "agk-route.yml",
    "drift-audit.yml",
    "governance.yml",
    "merger.yml",
    "metrics.yml",
    "product-report.yml",
    "proof.yml",
    "agk-tag.yml",
)
EVENTS_WORKFLOWS = ("agk-route.yml", "merger.yml")


class ActionsSettingError(CheckError):
    """`actions` is refused, naming the setting and the layout or mode, never a value."""


def actions_kept(value: str) -> tuple[str, ...]:
    """The kit workflows VALUE keeps enabled (rule 15): all, the router and merger, or none."""
    return {"full": KIT_WORKFLOWS, "events": EVENTS_WORKFLOWS}.get(value, ())


def actions_default(private: bool | None, clean: bool) -> str | None:
    """The value setup and the doctor propose for a person to confirm (ADR-0653 decision 6, brief
    #2414, ADR-0995): `off` for a clean-layout project, else `events` for a private repository and
    `full` for a public one; None when the visibility is unknown."""
    if clean:
        return "off"
    if not isinstance(private, bool):
        return None
    return "events" if private else "full"


def _actions_source(root: Path, ref: str | None) -> dict:
    unreadable = ActionsSettingError("agk.toml is not readable TOML (path class agk.toml)")
    if ref is None:
        try:
            return config_source(root)
        except (OSError, ValueError):
            raise unreadable from None
    if verify_ref(root, ref) is None:
        raise ActionsSettingError(
            "the commit to read agk.toml at cannot be read (path class agk.toml)"
        )
    text = show(root, ref, "agk.toml")
    try:
        return tomllib.loads(text) if text is not None else {}
    except tomllib.TOMLDecodeError:
        raise unreadable from None


def actions_mode(root: Path, ref: str | None = None, given: str | None = None) -> str:
    """The top-level `actions` of agk.toml (at REF when given, as `common.paused` reads it):
    `full` when absent, `off` when absent in a clean-layout project (Q-1555a-1). Refused, naming
    the setting and the layout or mode, never a value: another value; `events` or `off` unless
    `execution = "local"`; `full` or `events` with `[kit] layout = "plugin"`; any value in personal
    mode (`[personal] forge = "files"`), which installs no workflow. GIVEN, when set, is checked by
    the same rules in place of the key (`local_mode.py actions`, brief #2412)."""
    source = _actions_source(root, ref)
    if given is not None:
        source = {**source, ACTIONS_SETTING: given}
    kit = source.get("kit")
    clean = isinstance(kit, dict) and kit.get("layout") == "plugin"
    if ACTIONS_SETTING not in source:
        return "off" if clean else "full"
    value = source[ACTIONS_SETTING]
    if not isinstance(value, str) or value not in ACTIONS_VALUES:
        raise ActionsSettingError("actions must be one of full, events or off (setting: actions)")
    if isinstance(source.get("personal"), dict):
        raise ActionsSettingError(
            "personal mode installs no workflow, so it takes no actions (setting: actions, forge)"
        )
    if clean and value != "off":
        raise ActionsSettingError(
            "a clean-layout project takes off only (setting: actions, layout)"
        )
    if value != "full" and source.get("execution") != "local":
        raise ActionsSettingError(
            "only the default value runs without local execution (setting: actions, execution)"
        )
    return value


# --- the stage pull requests from an idea (brief #2021, ADR-0836) ------------------------------

STAGE_PULLS = ("stage", "step")


class StagePullsSettingError(CheckError):
    """`[plan] stage_pulls` is refused, naming the setting and never the value."""


def stage_pulls(root: Path) -> str:
    """How the path from an idea splits into pull requests: `stage` (four, one per stage of
    `steward_evidence.STAGE_PULLS`) or `step` (one per step, as before); `step` when unset, so an
    upgrade changes nothing."""
    refused = StagePullsSettingError("the setting is refused (setting: plan.stage_pulls)")
    try:
        plan = config_source(root).get("plan", {})
    except (OSError, ValueError):
        raise refused from None
    value = plan.get("stage_pulls", "step") if isinstance(plan, dict) else None
    if value not in STAGE_PULLS:
        raise refused
    return value


# --- the owner's waits (brief #1282, ADR-0543) --------------------------------------------------

OWNER_WAIT_MINUTES = 30
OWNER_CLOCK = r"([01]\d|2[0-3]):([0-5]\d)"
OWNER_REST = re.compile(f"{OWNER_CLOCK}-{OWNER_CLOCK}")
OWNER_OFFSET = re.compile(r"([+-])(0\d|1[0-4]):([0-5]\d)")


class OwnerWaitSettingError(CheckError):
    """An owner-wait key of `[flow]` is refused, naming the setting and never the value."""


def _refuse_owner(key: str) -> OwnerWaitSettingError:
    return OwnerWaitSettingError(f"the setting is refused (setting: flow.{key})")


def owner_wait_settings(root: Path) -> dict:
    """`{"minutes": int, "rest": (start, end) | None, "offset": int}`: the wait in minutes, the rest
    hours as minutes of the owner's day (the end not included) and the owner's offset from UTC in
    minutes. Only the `[flow]` table is read: keys under a commented `# [flow]` are not in it."""
    try:
        flow = config_source(root).get("flow", {})
    except (OSError, ValueError):
        raise _refuse_owner("owner_wait_minutes") from None
    flow = flow if isinstance(flow, dict) else {}
    minutes = flow.get("owner_wait_minutes", OWNER_WAIT_MINUTES)
    if type(minutes) is not int or minutes < 0:
        raise _refuse_owner("owner_wait_minutes")
    rest_text = flow.get("owner_rest_hours", "")
    if not isinstance(rest_text, str):
        raise _refuse_owner("owner_rest_hours")
    rest = None
    if rest_text.strip():
        found = OWNER_REST.fullmatch(rest_text.strip())
        if not found:
            raise _refuse_owner("owner_rest_hours")
        hours = [int(x) for x in found.groups()]
        rest = (hours[0] * 60 + hours[1], hours[2] * 60 + hours[3])
        if rest[0] == rest[1]:
            raise _refuse_owner("owner_rest_hours")
    offset_text = flow.get("owner_utc_offset", "+00:00")
    found = OWNER_OFFSET.fullmatch(offset_text) if isinstance(offset_text, str) else None
    if not found:
        raise _refuse_owner("owner_utc_offset")
    offset = (int(found.group(2)) * 60 + int(found.group(3))) * (-1 if found.group(1) == "-" else 1)
    return {"minutes": minutes, "rest": rest, "offset": offset}


# --- the [capacity] table (SPEC-0034 rule 1, brief #842 build (b), ADR-0409) ---------------

CAPACITY_PROFILES = ("auto", "full", "balanced", "small", "fixed")
CAPACITY_NUMBERS = (
    "max_builders",
    "reviews_in_flight",
    "builder_memory_gb",
    "builder_cpus",
    "builder_disk_gb",
    "review_minutes",
)
REVIEW_MINUTES = 15
BUILDERS_RUN = ("here", "cloud")  # amendment 149 item 4, Q-842-3; `here` when unset (ADR-0435)


class CapacitySettingError(CheckError):
    """The `[capacity]` table is refused, naming the setting and never the value."""


def _refuse_capacity(setting: str) -> CapacitySettingError:
    return CapacitySettingError(f"the [capacity] table is refused (setting: capacity.{setting})")


def capacity_settings(root: Path) -> dict | None:
    """The `[capacity]` table with `profile` and `review_minutes` filled, or None without it; a
    personal project (`forge = "files"`) reads `profile` as `small` when no table sets it."""
    try:
        source = config_source(root)
    except (OSError, ValueError):
        raise _refuse_capacity("table") from None
    personal = isinstance(source.get("personal"), dict) and source["personal"].get("forge") == (
        "files"
    )
    if "capacity" not in source and not personal:
        return None
    table = source.get("capacity", {})
    if not isinstance(table, dict):
        raise _refuse_capacity("table")
    for key in sorted(table):
        value = table[key]
        if key == "profile":
            if value not in CAPACITY_PROFILES:
                raise _refuse_capacity(key)
        elif key == "builders_run":
            if value not in BUILDERS_RUN:
                raise _refuse_capacity(key)
        elif key not in CAPACITY_NUMBERS or type(value) is not int or value < 1:
            raise _refuse_capacity(key)
    found = {"profile": "small" if personal else "auto", "review_minutes": REVIEW_MINUTES}
    return found | table


# --- the [steward] table (SPEC-0059 rule 12, brief #1320, ADR-0557) -----------------------------

STEWARD_DEFAULTS = {
    "auto_file": 0,
    "fix_briefs": False,
    "settle_amendments": False,  # ADR-0813
    "approvals": "chat",  # brief #2229 (ADR-0920): how a solo person approves
    "run_setup": None,  # brief #2250 (ADR-0930): unset follows `review_mode`
    "hands": None,  # brief #2276 (ADR-0942): who sends and merges planning changes
    "setup_first": False,  # brief #2277 (ADR-0943): true keeps setup right after the idea
    "ladder_auto_file": False,  # brief #2585 (ADR-1053): the steward files due guard briefs
    "repeat_after": 3,  # brief #2585 (ADR-1053): pull requests before a review finding repeats
}
APPROVAL_CHANNELS = ("chat", "github")
LADDER_KEYS = ("ladder_auto_file", "repeat_after")  # a refused value works as `false`
HANDS = ("steward", "person")
STEWARD_SWITCHES = ("fix_briefs", "settle_amendments", "run_setup", "setup_first")  # ADR-0943


class StewardSettingError(CheckError):
    """The `[steward]` table is refused, naming the setting and never the value."""


def steward_settings(root: Path) -> dict:
    """`auto_file`: the highest brief priority the steward files without the owner's word, a whole
    number from 0 to 3, or `false` for none; 0 when unset or with no table. `fix_briefs`: whether
    `steward_owner.py fix-brief` writes a brief's mechanical lines (brief #1715), `false` unset.
    `settle_amendments`: whether the steward settles a correction or implementation amendment
    (brief #1957, ADR-0813), `false` unset, and read as `false` until principle 6 holds ADR-0813's
    clause (`settle_refusal` names principle 6). `approvals`: `"chat"` (unset) or `"github"`, how a
    solo person approves (brief #2229, ADR-0920). `run_setup`: whether the steward runs the
    day-zero and setup settings commands itself after the person's one yes (brief #2250,
    ADR-0930); unset, `true` when `review_mode` is `"solo"` or unset, `false` in team mode.
    `hands`: `"steward"` or `"person"`, who sends and merges a planning change (brief #2276,
    ADR-0942); unset, `"steward"` in solo mode and `"person"` in team mode; personal mode
    (SPEC-0041) reads `"person"`. `setup_first`: `true` keeps setup right after a new idea,
    `false` (unset) drafts the vision first and waits with the machine for the approved plan
    (brief #2277, ADR-0943)."""
    try:
        source = config_source(root)
        table = source.get("steward", {})
    except (OSError, ValueError):
        raise StewardSettingError("the [steward] table is refused (setting: steward)") from None
    if not isinstance(table, dict):
        raise StewardSettingError("the [steward] table is refused (setting: steward)")
    for key, value in table.items():
        if key in LADDER_KEYS:
            continue  # read by `ladder_settings`, refused alone
        number = isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 3
        ok = isinstance(value, bool) if key in STEWARD_SWITCHES else number or value is False
        if key == "approvals":
            ok = isinstance(value, str) and value in APPROVAL_CHANNELS
        if key == "hands":
            ok = isinstance(value, str) and value in HANDS
        if key not in STEWARD_DEFAULTS or not ok:
            raise StewardSettingError(f"the [steward] table is refused (setting: steward.{key})")
    found = {**STEWARD_DEFAULTS, **table}
    found.update(ladder_values(table)[0])
    if found["run_setup"] is None:
        found["run_setup"] = source.get("review_mode", "solo") == "solo"
    found["hands"] = hands_of(source, found["hands"])
    if found["settle_amendments"] is True and not principle_six_applied(root):
        found["settle_amendments"] = False  # refused alone (`settle_refusal`); the rest still read
    return found


def ladder_values(table: dict) -> tuple[dict, list[str]]:
    """Brief #2585 answer 4 (ADR-1053): `ladder_auto_file`, `true` or `false` (unset); and
    `repeat_after`, a whole number from 2 to 10 (3 unset) or `false`. Any other value is refused,
    naming the setting and never the value, and works as `false`: (values, refusal lines)."""
    values, refused = {}, []
    for key in LADDER_KEYS:
        value = table.get(key, STEWARD_DEFAULTS[key])
        if key == "ladder_auto_file":
            ok = isinstance(value, bool)
        else:
            number = isinstance(value, int) and not isinstance(value, bool) and 2 <= value <= 10
            ok = number or value is False
        if not ok:
            refused.append(f"refused: (setting: steward.{key})")
            value = False
        values[key] = value
    return values, refused


def ladder_settings(root: Path) -> tuple[dict, list[str]]:
    """The two ladder settings of ROOT's `[steward]` table and their refusal lines; a table that
    cannot be read works as unset (`steward_settings` refuses it by name)."""
    try:
        table = config_source(root).get("steward", {})
    except (CheckError, OSError, ValueError):
        table = {}
    return ladder_values(table if isinstance(table, dict) else {})


def hands_of(source: dict, value: object = None) -> str:
    """`[steward] hands` of a parsed agk.toml SOURCE (brief #2276 answer 1): personal mode reads
    `"person"`; unset follows `review_mode`."""
    if "personal" in source:
        return "person"
    if value is None:
        return "steward" if source.get("review_mode", "solo") == "solo" else "person"
    return str(value)


def settle_refusal(root: Path) -> str | None:
    """Brief #1957 answer 5 (ADR-0813): `settle_amendments = true` is refused, naming principle 6,
    until principle 6 holds ADR-0813's clause; `auto_file` and `fix_briefs` stay read."""
    try:
        table = config_source(root).get("steward", {})
    except (OSError, ValueError):
        return None  # `steward_settings` refuses the table itself
    if isinstance(table, dict) and table.get("settle_amendments") is True:
        if not principle_six_applied(root):
            return "settle_amendments is refused (setting: steward.settle_amendments; principle 6)"
    return None


def principle_six_applied(root: Path) -> bool:
    """Whether `constitution/principles.md` at ROOT holds ADR-0813's clause in principle 6."""
    from check_amendments import PRINCIPLE_CLAUSE
    from kit_root import kit_file

    try:  # the kit's own constitution, read where the layout puts it (ADR-0759)
        text = kit_file(root, "constitution/principles.md").read_text(encoding="utf-8")
    except (CheckError, OSError, UnicodeDecodeError):
        return False
    six = next((x for x in text.splitlines() if x.startswith("6. ")), "")
    return PRINCIPLE_CLAUSE in six


# --- the [quality] table (SPEC-0073 rule 11, brief #1933, ADR-0801) -----------------------------

QUALITY_DEFAULTS = {
    "grill": "standard",
    "grill_hold": True,
    "glossary_terms": 40,
    "designs": 2,
    "survey_days": 7,
}
GRILL_DEPTHS = ("light", "standard", "deep")
QUALITY_NUMBERS = {"glossary_terms": (10, 200), "designs": (1, 2), "survey_days": (0, 30)}


class QualitySettingError(CheckError):
    """The `[quality]` table is refused, naming the setting and never the value."""


def _quality_ok(key: str, value: object) -> bool:
    if key == "grill":
        return value in GRILL_DEPTHS and isinstance(value, str)
    if key == "grill_hold":
        return isinstance(value, bool)
    low, high = QUALITY_NUMBERS[key]
    return type(value) is int and low <= value <= high


def quality_settings(root: Path) -> dict:
    """SPEC-0073 rule 11: the five keys of `[quality]` with their defaults; a declared `[delivery]
    work_type = "pilot"` makes the unset `grill` light and the unset `designs` 1. A `bool` is never
    taken as a number; a refusal names `quality.<key>`, never the value."""
    try:
        source = config_source(root)
    except (OSError, ValueError):
        raise QualitySettingError("the [quality] table is refused (setting: quality)") from None
    table = source.get("quality", {})
    if not isinstance(table, dict):
        raise QualitySettingError("the [quality] table is refused (setting: quality)")
    for key, value in table.items():
        if key not in QUALITY_DEFAULTS or not _quality_ok(key, value):
            raise QualitySettingError(f"the [quality] table is refused (setting: quality.{key})")
    delivery = source.get("delivery")
    found = dict(QUALITY_DEFAULTS)
    if isinstance(delivery, dict) and delivery.get("work_type") == "pilot":
        found |= {"grill": "light", "designs": 1}
    return found | table


# --- the [domain] table (SPEC-0074 rule 12, brief #1935, ADR-0804) ------------------------------

DOMAIN_DEFAULTS: dict = {"packs": [], "stale_months": 12}
STALE_MONTHS = (1, 60)


class DomainSettingError(CheckError):
    """The `[domain]` table is refused, naming the setting and never the value."""


def _refuse_domain(key: str = "") -> DomainSettingError:
    named = f"domain.{key}" if key else "domain"
    return DomainSettingError(f"the [domain] table is refused (setting: {named})")


def domain_settings(root: Path) -> dict:
    """SPEC-0074 rule 12: `packs`, the domain packs in order, each a pack under `config/domains/`
    that passes `check_domains.py` (`[]`, none, when unset); `stale_months`, a whole number from 1
    to 60 (12). A `bool` is never taken as a number; a refusal names `domain.<key>`, never a
    value. The kit's own repository has no table."""
    try:
        table = config_source(root).get("domain", {})
    except (OSError, ValueError):
        raise _refuse_domain() from None
    if not isinstance(table, dict):
        raise _refuse_domain()
    for key in sorted(table):
        if key not in DOMAIN_DEFAULTS:
            raise _refuse_domain(key)
    months = table.get("stale_months", DOMAIN_DEFAULTS["stale_months"])
    low, high = STALE_MONTHS
    if type(months) is not int or not low <= months <= high:
        raise _refuse_domain("stale_months")
    names = table.get("packs", [])
    if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
        raise _refuse_domain("packs")
    if len(set(names)) != len(names):  # brief #1936: a pack listed twice
        raise _refuse_domain("packs")
    import check_domains  # here: the check imports this module for `stale_months`

    for name in names:
        path = check_domains.pack_path(root, name)
        if path is None or check_domains.problems(path, root):
            raise _refuse_domain("packs")
    return {"packs": list(names), "stale_months": months}


# --- the [packs] table (SPEC-0077 rule 12, brief #2031, ADR-0838) -------------------------------

PACKS_DEFAULTS: dict = {"use": [], "trust": "curated", "stale_months": 12, "mcp": []}
PACK_TIERS = ("official", "curated", "community")
USE_KEYS = frozenset({"id", "version", "sha256"})


class PacksSettingError(CheckError):
    """The `[packs]` table is refused, naming the setting and never the value."""


def _refuse_packs(key: str = "") -> PacksSettingError:
    named = f"packs.{key}" if key else "packs"
    return PacksSettingError(f"the [packs] table is refused (setting: {named})")


def _pack_used(root: Path, item: object, seen: set) -> dict | None:
    """The `[packs] use` entry ITEM when it is in form: its three keys strings, an exact version,
    a pack folder whose `agk-pack.toml` hashes to `sha256` and holds that version; else None."""
    import check_packs  # here: the check imports this module for the table

    if not isinstance(item, dict) or set(item) != USE_KEYS:
        return None
    if not all(isinstance(v, str) for v in item.values()) or item["id"] in seen:
        return None
    pid, version = item["id"], item["version"]
    if not check_packs.SLUG.match(pid) or pid == check_packs.CORE:
        return None
    path = Path(root) / check_packs.FOLDER / pid / check_packs.MANIFEST
    if not check_packs.VERSION.match(version) or not path.is_file():
        return None
    if check_packs.digest(path) != item["sha256"]:
        return None
    if (check_packs.load(path) or {}).get("version") != version:
        return None
    seen.add(pid)
    return dict(item)


def packs_settings(root: Path) -> dict:
    """SPEC-0077 rule 12: `use`, the packs in order, each `{ id, version, sha256 }` with `sha256`
    the hash of `config/packs/<id>/agk-pack.toml` (`[]`, only `agk-core`, when unset); `trust`, a
    tier (`curated`); `stale_months`, a whole number from 1 to 60 (12); `mcp`, the documentation
    servers by name, each declared in a used pack's `permissions.mcp` (`[]`). A `bool` is never
    taken as a number; a refusal names `packs.<key>`, never a value. The kit has no table."""
    try:
        table = config_source(root).get("packs", {})
    except (OSError, ValueError):
        raise _refuse_packs() from None
    if not isinstance(table, dict):
        raise _refuse_packs()
    for key in sorted(table):
        if key not in PACKS_DEFAULTS:
            raise _refuse_packs(key)
    found = {**PACKS_DEFAULTS, **table}
    if found["trust"] not in PACK_TIERS or not isinstance(found["trust"], str):
        raise _refuse_packs("trust")
    low, high = STALE_MONTHS
    if type(found["stale_months"]) is not int or not low <= found["stale_months"] <= high:
        raise _refuse_packs("stale_months")
    if not isinstance(found["use"], list):
        raise _refuse_packs("use")
    seen: set = set()
    use: list[dict] = []
    for item in found["use"]:
        chosen = _pack_used(root, item, seen)
        if chosen is None:
            raise _refuse_packs("use")
        use.append(chosen)
    import check_packs
    import packs
    from guard import scan_text

    names = found["mcp"]
    if not isinstance(names, list) or not all(
        isinstance(n, str) and check_packs.NAMES.match(n) for n in names
    ):
        raise _refuse_packs("mcp")
    if any(scan_text(n, guard_patterns(Path(root))) for n in names):  # brief #2044, answer 6
        raise _refuse_packs("mcp")
    if not set(names) <= set(packs.declared(root, use)):
        raise _refuse_packs("mcp")
    return {
        "use": use,
        "trust": found["trust"],
        "stale_months": found["stale_months"],
        "mcp": list(names),
    }


# --- the [parts] table (SPEC-0076 rule 9, brief #2068, ADR-0858) --------------------------------

PARTS_DEFAULTS: dict = {"record": "optional", "max_age_months": 12, "advisories": "critical-high"}
PARTS_RECORD = ("required", "optional")
PARTS_ADVISORIES = ("critical-high", "critical", "any")


class PartsSettingError(CheckError):
    """The `[parts]` table is refused, naming the setting and never the value."""


def _refuse_parts(key: str = "") -> PartsSettingError:
    named = f"parts.{key}" if key else "parts"
    return PartsSettingError(f"the [parts] table is refused (setting: {named})")


def parts_settings(root: Path) -> dict:
    """SPEC-0076 rule 9: `record` (`required` or `optional`, `optional`), `max_age_months` (a
    whole number from 1 to 60, 12) and `advisories` (`critical-high`, `critical` or `any`,
    `critical-high`). A `bool` is never a number or a word; a refusal names `parts.<key>`, never
    a value. Read and printed here; builds (c) and (d) act on them (ADR-0858 Residual)."""
    try:
        table = config_source(root).get("parts", {})
    except (OSError, ValueError):
        raise _refuse_parts() from None
    if not isinstance(table, dict):
        raise _refuse_parts()
    for key in sorted(table):
        if key not in PARTS_DEFAULTS:
            raise _refuse_parts(key)
    found = {**PARTS_DEFAULTS, **table}
    if not isinstance(found["record"], str) or found["record"] not in PARTS_RECORD:
        raise _refuse_parts("record")
    low, high = STALE_MONTHS
    months = found["max_age_months"]
    if type(months) is not int or not low <= months <= high:
        raise _refuse_parts("max_age_months")
    if not isinstance(found["advisories"], str) or found["advisories"] not in PARTS_ADVISORIES:
        raise _refuse_parts("advisories")
    return found


# --- the [data] table (SPEC-0075 rule 10, brief #2667, ADR-1083) --------------------------------

DATA_DEFAULTS: dict = {"model": "optional", "migrations": [], "patterns": [], "review": "fresh"}
DATA_MODEL = ("required", "optional", "off")
DATA_REVIEW = ("fresh", "conductor")
DATA_PATTERN_FILE = re.compile(r"config/data-patterns/[A-Za-z0-9_-]+\.toml")  # never a `..`


class DataSettingError(CheckError):
    """The `[data]` table is refused, naming the setting and never the value."""


def _refuse_data(key: str = "") -> DataSettingError:
    named = f"data.{key}" if key else "data"
    return DataSettingError(f"the [data] table is refused (setting: {named})")


def data_settings(root: Path) -> dict:
    """SPEC-0075 rule 10: `model` (`required`, `optional` or `off`, `optional`), `migrations` (a
    list of globs, `[]`; build (f) matches them), `patterns` (the project's catalogue files, each
    `config/data-patterns/<topic>.toml`, there and passing `check_data_patterns`, `[]`) and
    `review` (`fresh` or `conductor`, `fresh`). A `bool` is never a word and a string never a
    list; any other key, `engine` too, is refused naming `data.<key>`, never a value."""
    import check_data_patterns  # here, as the pack check: agk.mk runs this file for one value

    try:
        table = config_source(root).get("data", {})
    except (OSError, ValueError):
        raise _refuse_data() from None
    if not isinstance(table, dict):
        raise _refuse_data()
    for key in sorted(table):
        if key not in DATA_DEFAULTS:
            raise _refuse_data(key)
    found = {**DATA_DEFAULTS, **table}
    for key, words in (("model", DATA_MODEL), ("review", DATA_REVIEW)):
        if not isinstance(found[key], str) or found[key] not in words:
            raise _refuse_data(key)
    for key in ("migrations", "patterns"):
        if not isinstance(found[key], list) or not all(isinstance(v, str) for v in found[key]):
            raise _refuse_data(key)
        found[key] = list(found[key])
    for name in found["patterns"]:
        path = Path(root) / name
        if not DATA_PATTERN_FILE.fullmatch(name) or not path.is_file():
            raise _refuse_data("patterns")
        if check_data_patterns.findings(root, [("project", path)]):
            raise _refuse_data("patterns")
    return found


# --- the [autopilot] table (SPEC-0064 rules 7 and 8, brief #1390, ADR-0587) ---------------------

AUTOPILOT_MODES = ("off", "assist", "on")
AUTOPILOT_INTERVAL = 5  # minutes between quiet passes (rule 2)
AUTOPILOT_KEYS = (
    "mode", "interval_minutes", "daily_budget", "show_jobs", "adapter",
    "adapter_windows", "adapter_wsl", "primary",
)  # fmt: skip
AUTOPILOT_SIDES = ("windows", "wsl")  # the two sides of one laptop (brief #2492, amendment 327)


class AutopilotSettingError(CheckError):
    """The `[autopilot]` table is refused, naming the setting and never the value."""


def _refuse_autopilot(key: str = "") -> AutopilotSettingError:
    named = f"autopilot.{key}" if key else "autopilot"
    return AutopilotSettingError(f"the [autopilot] table is refused (setting: {named})")


def legacy_autopilot(source: dict) -> list[str]:
    """The settings `[autopilot]` replaces that this agk.toml still sets, by name only."""
    flow = source.get("flow", {}) if isinstance(source.get("flow"), dict) else {}
    found = [k for k in ("auto_start", "launch_adapter") if flow.get(k) not in (None, "", False)]
    return found + (["capacity"] if "capacity" in source else [])


def autopilot_settings(root: Path) -> dict:
    """`mode` (None with no table: today's settings decide for one release; `assist` when the
    table names none), `interval_minutes` (5), `daily_budget` (None when absent or `"off"`, else
    a whole number of tokens above 0), `show_jobs` (false), `legacy`, the old settings set, and
    `adapter` (None when unset; brief #1480)."""
    try:
        source = config_source(root)
    except (OSError, ValueError):
        raise _refuse_autopilot() from None
    return autopilot_of(source)


def autopilot_of(source: dict) -> dict:
    """`autopilot_settings` of the settings SOURCE as read (a checkout's, or a commit's agk.toml:
    brief #2548), by the same rule."""
    legacy = legacy_autopilot(source)
    found: dict = {"mode": None, "interval_minutes": AUTOPILOT_INTERVAL, "daily_budget": None}
    found |= {"show_jobs": False, "legacy": legacy, "adapter": None}
    found |= {"adapter_windows": None, "adapter_wsl": None, "primary": None}
    if "autopilot" not in source:
        return found
    table = source["autopilot"]
    if not isinstance(table, dict):
        raise _refuse_autopilot()
    for key in sorted(table):
        if key not in AUTOPILOT_KEYS:
            raise _refuse_autopilot(key)

    def whole(value: object) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and value >= 1

    found["mode"] = table.get("mode", "assist")
    found["interval_minutes"] = table.get("interval_minutes", AUTOPILOT_INTERVAL)
    found["daily_budget"] = table.get("daily_budget", "off")
    found["show_jobs"] = table.get("show_jobs", False)
    if found["mode"] not in AUTOPILOT_MODES:
        raise _refuse_autopilot("mode")
    if not whole(found["interval_minutes"]):
        raise _refuse_autopilot("interval_minutes")
    if found["daily_budget"] == "off":
        found["daily_budget"] = None
    elif not whole(found["daily_budget"]):
        raise _refuse_autopilot("daily_budget")
    if not isinstance(found["show_jobs"], bool):
        raise _refuse_autopilot("show_jobs")
    adapter = table.get("adapter")  # brief #1480 (ADR-0628): `[flow] launch_adapter`'s form
    blank = isinstance(adapter, str) and adapter != "" and not adapter.strip()
    if blank or (adapter is not None and not isinstance(adapter, str)):
        raise AutopilotSettingError(
            "adapter of the autopilot table must be a command, a non-empty string "
            "(setting: autopilot.adapter)"
        )
    found["adapter"] = adapter or None
    return found | sides_of(table, found["adapter"])


def sides_of(table: dict, adapter: str | None) -> dict:
    """Brief #2492 (ADR-1027): `adapter_windows` and `adapter_wsl` (None when unset; a command
    otherwise, never a `.ps1` on the WSL side) and `primary` (None, `wsl` or `windows`; required
    once both side adapters are set, and naming a side that has an adapter)."""
    found: dict = {}
    for side in AUTOPILOT_SIDES:
        key = f"adapter_{side}"
        value = table.get(key)
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise _refuse_autopilot(key)
        if side == "wsl" and isinstance(value, str) and ".ps1" in value.lower():
            raise _refuse_autopilot(key)
        found[key] = value
    primary = table.get("primary")
    both = all(found[f"adapter_{side}"] for side in AUTOPILOT_SIDES)
    if primary is None and both:
        raise _refuse_autopilot("primary")
    if primary is not None and (
        primary not in AUTOPILOT_SIDES or not (found[f"adapter_{primary}"] or adapter)
    ):
        raise _refuse_autopilot("primary")
    found["primary"] = primary
    return found


# --- the known keys of each table (brief #1245, ADR-0527) ---------------------------------------

TABLE_KEYS: dict[str, frozenset[str]] = {
    "flow": frozenset(
        {
            "after_merge_timeout",
            "assign",
            "auto_merge",
            "auto_merge_method",
            "auto_start",
            "brief_code_paths",
            "brief_practice_fails_from",
            "brief_prior_warnings",
            "brief_study_fails_from",
            "builder_memory_gb",
            "builder_slots",
            "builder_start",
            "claim_hours",
            "conductor_lapse_minutes",
            "claim_stale_hours",
            "idle_minutes",
            "launch_adapter",
            "max_behind_merges",
            "max_builders",
            "max_touch_glob",
            "merge_hours",
            "merge_queue",
            "min_free_memory_mb",
            "owner_rest_hours",
            "owner_utc_offset",
            "owner_wait_minutes",
            "plan_issue",
            "reprove_paths",
            "review_minutes",
            "reviewer_slots",
            "reviews_in_flight",
            "shared_indexes",
            "slot_seen_minutes",
            "stale_commits",
            "stall_hours",
            "stall_minutes",
            "status_hours",
            "stop_check",
            "summary_lines",
            "wake_minutes",
            "write_check",
        }
    ),
    "testing": frozenset(
        {
            "always_full",
            "budget_seconds",
            "every_script_tests",
            "excluded",
            "full_when_share",
            "hub_importers",
            "install_helpers",
            "junit",
            "keep_passed",
            "keep_runs",
            "links",
            "local_full",
            "map",
            "map_dir",
            "map_source",
            "parallel_command",
            "pr_tests",
            "pre_merge_tests",
            "profile",
            "proof_regression",
            "quick_selection",
            "rerun_alone",
            "results_dir",
            "slow_suite_seconds",
            "smoke",
            "tools_file",
            "whole_tests",
            "worker_memory_mb",
            "workers",
        }
    ),
    "capacity": frozenset({"profile", "builders_run", *CAPACITY_NUMBERS}),
    "plan": frozenset(
        {
            "active_milestones",
            "board",
            "board_template",
            "calibration_min",
            "default_hours",
            "iteration_days",
            "max_questions",
            "stage_pulls",
        }
    ),
    "design": frozenset({"pixel_tolerance", "render", "ui_paths"}),
    "delivery": frozenset({"work_type", "modules"}),  # amendment 301 (ADR-0975)
    "steward": frozenset(STEWARD_DEFAULTS),
    "quality": frozenset(QUALITY_DEFAULTS),  # brief #1933 (ADR-0801)
    "domain": frozenset(DOMAIN_DEFAULTS),  # brief #1935 (ADR-0804)
    "packs": frozenset(PACKS_DEFAULTS),  # brief #2031 (ADR-0838)
    "parts": frozenset(PARTS_DEFAULTS),  # brief #2068 (ADR-0858)
    "data": frozenset(DATA_DEFAULTS),  # brief #2667 (ADR-1083)
    "kit": frozenset({"layout", "plugin_version"}),
}
TOP_LEVEL = "top level"
# Keys of a TABLE_KEYS row that a table with no row reads too, so they are at home there (brief
# #2667, ADR-1083): the guard's patterns, the review kind, the review engine; a `[proof]` key is
# the name a project gives an area.
SHARED_KEYS: dict[str, frozenset[str]] = {
    "guard": frozenset({"patterns"}),
    "models": frozenset({"review"}),
    "engines": frozenset({"review"}),
    "proof": frozenset(DATA_DEFAULTS),
}

# --- every setting the kit reads in agk.toml (brief #1892, ADR-0786) ----------------------------
# The top-level keys a reader takes that DEFAULT_CONFIG does not hold, each with its reader.
TOP_KEYS: frozenset[str] = frozenset(
    {
        "version",  # upgrade.py, doctor.py: the installed release
        "installed",  # adopt.py: the install date
        "mode",  # init or adopt (also in DEFAULT_CONFIG)
        "paused",  # common.paused (ADR-0196)
        "experimental_reviewer",  # common.EXPERIMENTAL_KEY
        "execution",  # common.execution: hosted, hybrid, pool or local
        "actions",  # config.actions_mode: full, events or off (ADR-0653)
        "governance",  # common.governance_level (SPEC-0041 rule 31)
        "project_lint_paths",  # config.project_lint_paths (ADR-0669)
        "touched_files",  # config.touched_files (ADR-0773)
        "rule_tags_from",  # common.RULE_TAGS_FROM
        "lock_dir",  # lock.lock_folder
        "lock_stale_minutes",  # lock.py
        "lock_slots",  # common.lock_slots
        "lock_cleanup",  # common.lock_cleanup
    }
)
# The tables read by name that have no TABLE_KEYS row; judged by name only.
OTHER_TABLES: frozenset[str] = frozenset(
    {
        "personal",  # common.personal_table (SPEC-0041); its keys are common.PERSONAL_KEYS
        "guard",  # config.guard_settings
        "models",  # config.model_settings and its sub-tables
        "failures",  # config.failures_settings
        "scorecard",  # config.scorecard_settings
        "caps",  # config.caps_settings
        "autopilot",  # config.autopilot_settings, launch.py
        "locks",  # common.py: the lock queue
        "rules",  # rules.py
        "proof",  # common.py
        "checklist",  # checklist.py
        "cost",  # metrics.py
        "tidy",  # session.py
        "engines",  # doctor.py
    }
)
KIT_SETTINGS: frozenset[str] = (
    frozenset(DEFAULT_CONFIG) | TOP_KEYS | frozenset(TABLE_KEYS) | OTHER_TABLES
)


def misplaced_settings(source: dict) -> list[tuple[str, str, tuple[str, ...]]]:
    """(key, where it is, the tables it belongs to) for each key of TABLE_KEYS found at the top
    level of an agk.toml or in a table that does not read it, sorted; a top-level setting of the
    kit (DEFAULT_CONFIG) is never one. Brief #2615: a top-level setting (TOP_KEYS, DEFAULT_CONFIG)
    found inside a table with a TABLE_KEYS row that does not name it is one too, with the home
    (TOP_LEVEL,): TOML reads a key written after a table header as that table's. Only names are
    returned, never a value."""
    homes: dict[str, tuple[str, ...]] = {}
    for table, keys in TABLE_KEYS.items():
        for key in keys:
            homes[key] = tuple(sorted({*homes.get(key, ()), table}))
    top = TOP_KEYS | frozenset(DEFAULT_CONFIG)
    found = []
    for name, value in source.items():
        if isinstance(value, dict):
            strays = [k for k in value if k not in SHARED_KEYS.get(name, ())]
            found += [(k, name, homes[k]) for k in strays if k in homes and name not in homes[k]]
            if name in TABLE_KEYS:
                found += [(k, name, (TOP_LEVEL,)) for k in value if k in top and k not in homes]
        elif name in homes and name not in DEFAULT_CONFIG:
            found.append((name, TOP_LEVEL, homes[name]))
    return sorted(found)


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        raise CheckError("usage: config.py KEY")
    key = args[0]
    if key not in DEFAULT_CONFIG:
        raise CheckError(f"unknown configuration setting '{key}'")
    value = load_config(repo_root())[key]
    print(" ".join(value) if isinstance(value, list) else value)
    return 0


if __name__ == "__main__":
    sys.exit(run(NAME, main))
