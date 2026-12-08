# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The eval record and its acceptance (SPEC-0077 rules 10 and 16; REQ-084; brief #2043 build (h),
ADR-0847). Kit-only: `kit/manifest.json` lists it nowhere.

    python3 scripts/agk/eval_record.py write --runs DIR [--date YYYY-MM-DD]
    python3 scripts/agk/eval_record.py accept <date> --said FILE --at <UTC time> [--by LOGIN]
    python3 scripts/agk/eval_record.py accept <date> --comment ID [--by LOGIN]

`write` reads build (g)'s run records `DIR/<product>/run-<n>.json` and writes
`docs/runs/evals/<date>.md` (`- Status: proposed`), with each median compared with the last
accepted record's beyond `tolerance` of `evals/rubric.toml`; it never overwrites. `accept` sets
`- Status: accepted` and one `- Accepted:` line only on the person's plain yes
(`steward_owner.yes_of`, in team mode a `spec_approvers` login), recording one `Setup` entry; any
other reply changes no file; `--comment` reads the owner's posted `Accept: eval-record` line
instead (brief #2347, ADR-0971). `accepted` is the one reader that `check_release`, `check_packs`
and `scorecard` use. Each record carries `- Gate: SHIP`, `REVIEW (<reasons>)` or `HOLD (<reasons>)`
and `- Consistency:` (pass@3 and pass^3 of each product's acceptance ids), brief #2346, ADR-0970.
Files and git only: no network, no model. Refusals name the path class or the setting, never a
value.
"""

from __future__ import annotations

import hashlib
import re
import statistics
import subprocess  # nosec B404 - git with fixed argument lists, no shell
import sys
import tomllib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

LAYERS: tuple[str, ...] = ()
RUNS = 3
try:
    from eval_run import LAYERS, RUNS
except ImportError:  # outside the kit: `main` refuses before any use
    pass

KIT = Path(__file__).resolve().parents[2]
FOLDER = "docs/runs/evals"
RUBRIC = "evals/rubric.toml"
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
AT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?Z")
FIELD = re.compile(
    r"- (Status|Accepted|Kit|Rubric|Tolerance|Cost per accepted feature|Compared with"
    r"|Gate|Consistency|Regressions):(?: (.*))?$"
)
HEADER = "| product | layer | run 1 | run 2 | run 3 | median |"
TOLERANCE = "refused: evals/rubric.toml (setting: tolerance)"
EXISTS = f"refused: a record exists for the date (path class: {FOLDER}/)"
NO_RECORD = f"refused: no record in its form for the date (path class: {FOLDER}/)"
BAD_RUNS = "refused: a run record is out of form (path class: the run folder)"
ONE_KIT = "refused: the runs are not of one kit (path class: the run folder)"
GUARDED = f"refused: a line the data guard flags (path class: {FOLDER}/)"
ALREADY = "refused: the record is already accepted (SPEC-0077 rule 10)"
REGRESSED = "refused: a record with a regression is never accepted (SPEC-0077 rule 10)"
OTHER_RUBRIC = "refused: the record was scored on another rubric (path class: evals/)"


def _git(root: Path, *args: str) -> str | None:
    done = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", *args], cwd=root, capture_output=True, check=False
    )
    return done.stdout.decode("utf-8", "replace") if done.returncode == 0 else None


def review_mode(root: Path) -> str:
    from common import review_mode as mode

    return mode(root)


def _num(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def tolerance(root: Path) -> float | None:
    """Rule 10's `tolerance`: a number from 0 to 6, never a `bool`; None when it is not."""
    try:
        value = tomllib.loads((Path(root) / RUBRIC).read_text("utf-8")).get("tolerance")
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return None
    return float(value) if 0 <= value <= 6 else None


def rubric_digest(root: Path) -> str:
    try:
        return hashlib.sha256((Path(root) / RUBRIC).read_bytes()).hexdigest()
    except OSError:
        return ""


def applies(root: Path, ref: str | None = None) -> bool:
    """Whether the tree (the checkout, or REF) holds `evals/rubric.toml`: the kit."""
    if ref is None:
        return (Path(root) / RUBRIC).is_file()
    return _git(Path(root), "cat-file", "-e", f"{ref}:{RUBRIC}") is not None


def _show(value: Any) -> str:
    return f"{value:g}" if _num(value) else str(value).replace("|", "/").replace("\n", " ")


def compare(new: dict, last: dict | None, tol: float) -> list[str]:
    """Rule 10: a regression is a median below the last accepted one by more than TOL (higher is
    better), or a product or layer of the last record missing from the new; none with no last."""
    out = []
    for product, layers in (last or {}).items():
        for layer, was in layers.items():
            now = new.get(product, {}).get(layer, "missing")
            if now == "missing":
                out.append(f"{product} {layer} missing")
            elif now is not None and was is not None and now < was - tol:
                out.append(f"{product} {layer} {now:g} (was {was:g}, tolerance {tol:g})")
    return out


def _complete(recs: list) -> list[dict]:
    return [r for r in recs if r and r.get("status") == "complete"]


def _ids(root: Path, product: str, complete: list[dict]) -> list[str]:
    """The product's acceptance ids from `evals/<product>/product.toml`, else those accepted."""
    try:
        rows = tomllib.loads((Path(root) / "evals" / product / "product.toml").read_text("utf-8"))
        ids = [str(r["id"]) for r in rows.get("acceptance", [])]
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError, KeyError, TypeError):
        ids = []
    return ids or sorted({a for r in complete for a in r.get("accepted", [])})


def consistency(root: Path, runs: dict[str, list]) -> dict[str, str]:
    """Answer 2: per product, `pass@3 <a>/<n> pass^3 <b>/<n>` of its complete runs' accepted ids."""
    out = {}
    for product, recs in runs.items():
        complete = _complete(recs)
        ids = _ids(root, product, complete)
        sets = [set(r.get("accepted", [])) & set(ids) for r in complete]
        some = len(set().union(*sets)) if sets else 0
        every = len(set.intersection(*sets)) if sets else 0
        out[product] = f"pass@{RUNS} {some}/{len(ids)} pass^{RUNS} {every}/{len(ids)}"
    return out


def _was(text: str | None) -> dict[str, str]:
    """A record's `- Consistency:` field by product; empty for none (an older record)."""
    out = {}
    for part in (text or "").split("; "):
        found = re.fullmatch(r"(\S+) (pass@\d+ \d+/\d+ pass\^\d+ \d+/\d+)(?: \(was .*\))?", part)
        if found:
            out[found[1]] = found[2]
    return out


def _scores(recs: list, layer: str) -> list:
    return [r["review"].get(layer) for r in _complete(recs)]


def record_gate(root: Path, record: dict, runs: dict[str, list]) -> dict[str, str]:
    """Answer 1: `gate` (SHIP, REVIEW (<reasons>) or HOLD (<reasons>)) and `consistency` of a
    record (`medians`, `cost`) and its runs, against the last accepted record. HOLD: a regression
    of `compare`; REVIEW: evidence missing or invalid; SHIP: neither."""
    root = Path(root)
    tol = tolerance(root) or 0.0
    last = accepted(root)
    day, base = last if last else ("", {})
    hold = []
    for line in compare(record["medians"], base["medians"] if base else None, tol):
        product, layer = line.split()[:2]
        if line.endswith(" missing"):
            hold.append(line)
            continue
        was, now = base["medians"][product][layer], record["medians"][product][layer]
        scores = _scores(runs.get(product, []), layer)
        every = all(_num(x) and x < was - tol for x in scores)
        spread = max(scores) - min(scores) if scores and all(map(_num, scores)) else "unknown"
        how = "in all three runs" if every else "mixed runs: re-run with --fresh"
        shown = "/".join(_show(x) for x in scores)
        hold.append(
            f"{product} {layer} {now:g} (was {was:g}) runs {shown} spread {_show(spread)} {how}"
        )
    review = []
    if not base:
        review.append("first record")
    elif base["rubric"] != rubric_digest(root):
        review.append(f"rubric changed since {day}")
    review += [f"incomplete: {p} at {s}" for p, s in record.get("incomplete", [])]
    if record["cost"] == "unknown":
        review.append("cost per accepted feature unknown")
    for product, recs in runs.items():
        for key in dict.fromkeys(k for r in _complete(recs) for k in r.get("objective", {})):
            if any(r["objective"].get(key) == "unknown" for r in _complete(recs)):
                review.append(f"objective {product} {key} unknown")
    reasons = "; ".join(hold + review)
    gate = "HOLD" if hold else "REVIEW" if review else "SHIP"
    was = _was(base.get("consistency") if base else None)
    now = consistency(root, runs)
    return {
        "gate": gate + (f" ({reasons})" if reasons else ""),
        "consistency": "; ".join(
            f"{p} {c}" + (f" (was {was[p]})" if p in was else "") for p, c in now.items()
        ),
    }


def spread_lines(root: Path, folder: Path) -> list[str]:
    """Answer 3: the runs of each slice whose runs differ, then the largest spread per layer over
    the last accepted record's run cells; `tolerance` is never changed here."""
    out = []
    for product, recs in _runs(Path(folder)).items():
        for layer in LAYERS:
            scores = _scores(recs, layer)
            if all(map(_num, scores)) and len(set(scores)) > 1:
                shown = "/".join(_show(x) for x in scores)
                out.append(
                    f"spread: {product} {layer} runs {shown} spread {max(scores) - min(scores):g}"
                )
    last = accepted(root)
    if last:
        widest: dict[str, float] = {}
        for layers in last[1]["runs"].values():
            for layer, cells in layers.items():
                if cells:
                    widest[layer] = max(widest.get(layer, 0), max(cells) - min(cells))
        listed = ", ".join(f"{x} {widest[x]:g}" for x in LAYERS if x in widest)
        out.append(f"spread: largest per layer over the last accepted record: {listed}")
    return out


def _product(name: str, recs: list) -> tuple[list[str], dict, str | None, list]:
    """(table rows, layer medians, the incomplete line, complete runs) of one product."""
    complete = [r for r in recs if r and r["status"] == "complete"]

    def cell(rec: dict | None, value: Any) -> str:
        if rec is None:
            return "missing"
        return f"incomplete ({rec['stage']})" if rec["status"] != "complete" else _show(value)

    keys: list[tuple[str, str]] = [("review", layer) for layer in LAYERS]
    for part in ("objective", "process", "cost"):
        for rec in complete:
            keys += [(part, k) for k in rec[part] if (part, k) not in keys]
    rows, medians = [], {}
    for part, key in keys:
        values = [r[part].get(key) for r in complete]
        mid = statistics.median(values) if values and all(map(_num, values)) else None
        if part == "review":
            medians[key] = mid
        label = key if part == "review" else f"{part}.{key}"
        cells = [cell(r, r[part].get(key) if r else None) for r in recs]
        rows.append(
            f"| {name} | {label} | {' | '.join(cells)} | {_show(mid) if mid is not None else '-'} |"
        )
    short = None
    if len(complete) < RUNS:
        stage = next((r["stage"] for r in recs if r and r["status"] != "complete"), "missing")
        short = f"{name} incomplete {stage}"
    return rows, medians, short, complete


def _runs(folder: Path) -> dict[str, list]:
    import json

    out = {}
    for product in sorted(p for p in folder.iterdir() if p.is_dir()):
        recs = []
        for n in range(1, RUNS + 1):
            path = product / f"run-{n}.json"
            recs.append(json.loads(path.read_text("utf-8")) if path.is_file() else None)
        out[product.name] = recs
    return out


def write(root: Path, runs: Path, day: str) -> tuple[int, list[str]]:
    """Answer 1: the record of the runs under RUNS for DAY, compared with the last accepted."""
    import eval_run
    import metrics
    from common import CheckError
    from guard import scan_text

    from config import guard_patterns

    root = Path(root)
    tol = tolerance(root)
    if tol is None:
        return 1, [TOLERANCE]
    path = root / FOLDER / f"{day}.md"
    if path.exists():
        return 1, [EXISTS]
    try:
        prices = metrics.cost_prices(root)
    except CheckError as exc:
        return 1, [str(exc)]
    fails = eval_run.median(Path(runs))[0] if Path(runs).is_dir() else []
    products = _runs(Path(runs)) if Path(runs).is_dir() and not fails else {}
    if fails or not products:
        return 1, list(dict.fromkeys([*fails, BAD_RUNS]))
    kits = {(r["kit"]["version"], r["kit"]["sha"]) for recs in products.values() for r in recs if r}
    if len(kits) != 1:
        return 1, [ONE_KIT]
    table, medians, regressions, costs, shorts = (
        [HEADER, "| --- | --- | --- | --- | --- | --- |"],
        {},
        [],
        [],
        [],
    )
    for name, recs in products.items():
        rows, medians[name], short, complete = _product(name, recs)
        table += rows
        regressions += [short] if short else []
        shorts += [(name, short.split()[-1])] if short else []
        costs += complete
    cost = eval_run.feature_costs(costs, prices)  # the median's pricing (brief #2172 answer 5)
    last = accepted(root)
    regressions += compare(medians, last[1]["medians"] if last else None, tol)
    held = set(last[1]["medians"]) if last else set()  # brief #2364 answer 5 (ADR-0979)
    gate = record_gate(root, {"medians": medians, "cost": cost, "incomplete": shorts}, products)
    ((version, sha),) = kits
    lines = [
        f"# Eval record {day}",
        "",
        "- Status: proposed",
        f"- Kit: {version} at {sha}",
        f"- Rubric: {rubric_digest(root)}",
        f"- Tolerance: {tol:g}",
        f"- Cost per accepted feature: {cost}",
        f"- Compared with: {last[0] if last else 'none (first record)'}",
        *(f"- Compared with: none for {name}" for name in sorted(set(medians) - held)),
        f"- Gate: {gate['gate']}",
        f"- Consistency: {gate['consistency']}",
        "- Regressions:" + ("" if regressions else " none"),
        *(f"- {r}" for r in regressions),
        "",
        *table,
    ]
    patterns = guard_patterns(root)
    if any(scan_text(line, patterns) for line in lines):
        return 1, [GUARDED]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0, [f"wrote {FOLDER}/{day}.md ({len(regressions)} regressions)"]


def parse(text: str) -> dict | None:
    """The record's fields and layer medians; None when it is out of answer 1's form."""
    fields: dict[str, str] = {}
    regressions: list[str] = []
    medians: dict[str, dict] = {}
    cells_of: dict[str, dict] = {}
    lines = text.splitlines()
    for n, line in enumerate(lines):
        found = FIELD.match(line)
        if found and found.group(1) not in fields:
            fields[found.group(1)] = (found.group(2) or "").strip()
            if found.group(1) == "Regressions" and not fields["Regressions"]:
                for more in lines[n + 1 :]:
                    if not more.startswith("- ") or FIELD.match(more):
                        break
                    regressions.append(more[2:].strip())
        cells = (
            [c.strip() for c in line.strip().strip("|").split("|")] if line.startswith("| ") else []
        )
        if len(cells) == 6 and cells[1] in LAYERS:
            if cells[5] != "-":
                try:
                    value = float(cells[5])
                except ValueError:
                    return None
                if not 0 <= value <= 6:
                    return None
            medians.setdefault(cells[0], {})[cells[1]] = None if cells[5] == "-" else value
            scores = [float(c) for c in cells[2:5] if re.fullmatch(r"\d+(\.\d+)?", c)]
            cells_of.setdefault(cells[0], {})[cells[1]] = scores
    need = ("Status", "Kit", "Rubric", "Tolerance", "Cost per accepted feature", "Compared with")
    if any(k not in fields for k in (*need, "Regressions")) or not medians:
        return None
    if fields["Status"] not in ("proposed", "accepted") or not re.fullmatch(
        r"[0-9a-f]{64}", fields["Rubric"]
    ):
        return None
    if fields["Regressions"] not in ("", "none") or (
        fields["Regressions"] == "" and not regressions
    ):
        return None
    return {
        "status": fields["Status"],
        "accepted": fields.get("Accepted") or None,
        "rubric": fields["Rubric"],
        "cost": fields["Cost per accepted feature"],
        "regressions": regressions,
        "medians": medians,
        "kit": fields["Kit"],
        "gate": fields.get("Gate") or None,
        "consistency": fields.get("Consistency") or None,
        "runs": cells_of,
    }


def of_day(root: Path, day: str) -> dict | None:
    """Brief #2263: the record of DAY as `parse` reads it, `{}` out of form, None for none."""
    path = Path(root) / FOLDER / f"{day}.md"
    if not path.is_file():
        return None
    try:
        return parse(path.read_text("utf-8")) or {}
    except (OSError, UnicodeDecodeError):
        return {}


def drop_proposed(root: Path, day: str) -> bool:
    """Brief #2263 answer 2: remove the record of DAY only while it is `- Status: proposed`, so
    `write` replaces it; an accepted record is never touched."""
    rec = of_day(root, day)
    if not rec or rec.get("status") != "proposed":
        return False
    (Path(root) / FOLDER / f"{day}.md").unlink()
    return True


def accepted(
    root: Path, ref: str | None = None, path: str | None = None
) -> tuple[str, dict] | None:
    """Answer 4: the newest record (of the checkout, or of REF) with `- Status: accepted`, an
    `- Accepted:` line and `- Regressions: none`; with PATH, that record only."""
    root = Path(root)
    if ref is None:
        folder = root / FOLDER
        names = [p.name for p in folder.glob("*.md")] if folder.is_dir() else []
    else:
        listing = _git(root, "ls-tree", "--name-only", ref, f"{FOLDER}/") or ""
        names = [Path(x).name for x in listing.splitlines()]
    if path is not None:
        want = path if path.endswith(".md") else f"{path}.md"
        names = [n for n in names if f"{FOLDER}/{n}" == want]
    for name in sorted(
        (n for n in names if DAY.fullmatch(n[:-3]) and n.endswith(".md")), reverse=True
    ):
        rel = f"{FOLDER}/{name}"
        try:
            text = (
                (root / rel).read_text("utf-8")
                if ref is None
                else _git(root, "show", f"{ref}:{rel}")
            )
        except (OSError, UnicodeDecodeError):
            text = None
        rec = parse(text or "")
        if rec and rec["status"] == "accepted" and rec["accepted"] and not rec["regressions"]:
            return name[:-3], rec
    return None


def _proposed(root: Path, day: str) -> tuple[str, str | None]:
    """The text of DAY's record, or the refusal: none, accepted, regressed or another rubric."""
    path = root / FOLDER / f"{day}.md"
    text = path.read_text("utf-8") if DAY.fullmatch(day) and path.is_file() else ""
    rec = parse(text)
    if rec is None:
        return text, NO_RECORD
    if rec["status"] == "accepted":
        return text, ALREADY
    if rec["regressions"]:
        return text, REGRESSED
    if rec["rubric"] != rubric_digest(root):
        return text, OTHER_RUBRIC
    return text, None


def _accepted(
    root: Path, day: str, text: str, words: str, at: str, by: str | None, gh, where: str = ""
) -> tuple[int, list[str]]:
    """The plain yes recorded: one `Setup` entry, then `- Status: accepted` and `- Accepted:`."""
    import steward
    import steward_voice

    if not words or not steward_voice.is_yes(words):
        return 1, [f"eval-record {day}: not accepted"]
    who = f" (by {by})" if by and review_mode(root) == "team" else ""
    line = f'the person said "{" ".join(words.split())}" at {at}{who}{where}'
    code, out = steward.record(root, "Setup", f"eval-record {day}: accepted because {line}", gh)
    if code:
        return code, out
    (root / FOLDER / f"{day}.md").write_text(
        text.replace("- Status: proposed", f"- Status: accepted\n- Accepted: {line}", 1), "utf-8"
    )
    return 0, [*out, f"accepted {FOLDER}/{day}.md"]


def accept(root: Path, day: str, said: Path, at: str, by: str | None, gh) -> tuple[int, list[str]]:
    """Answer 3: the record of DAY accepted only on the person's plain yes."""
    import steward_owner

    root = Path(root)
    text, refusal = _proposed(root, day)
    if refusal:
        return 1, [refusal]
    code, refusal, words = steward_owner.yes_of(root, Path(said), by)
    if refusal:
        return code, [refusal]
    return _accepted(root, day, text, words, at, by, gh)


ACCEPT_LINE = re.compile(r"Accept: eval-record (\d{4}-\d{2}-\d{2}) ([0-9a-f]{40})")
OWNER_SAID = re.compile(r'Owner said \((\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?Z)\): "(.+)"')
PERSONAL = (
    "refused: a posted line is not read in personal mode; accept with --said (setting: [personal])"
)
UNREAD = "refused: the comment cannot be read (option: --comment)"
NOT_THE_LINE = (
    "refused: the comment's first line is not `Accept: eval-record <date> <head>` for this date and"
    " the checkout's head (option: --comment)"
)
NOT_COUNTED = (
    "refused: the comment is not the person's posted yes for this head (SPEC-0077 rule 10)"
)
NOT_OWN = (
    "refused: in team mode only a spec approver's own comment counts (setting: spec_approvers)"
)


def accept_posted(
    root: Path, day: str, comment: str, by: str | None, gh, fetch=None, repo: str | None = None
) -> tuple[int, list[str]]:
    """Brief #2347 answer 2 (ADR-0971): DAY's record accepted from the owner's posted line, read
    with one GET of COMMENT: its first line `Accept: eval-record <DAY> <the checkout's HEAD>`, its
    words and time those of its `Owner said` line. In solo mode it counts only as
    `reviewers.chat_yes` reads it; in team mode only when posted by the `spec_approvers` login BY
    from their own account (no agent app). `[personal]` reads no comment: `--said` stays."""
    import reviewers
    import session
    import steward_owner

    root = Path(root)
    if steward_owner.personal_table(root) is not None:
        return 2, [PERSONAL]
    text, refusal = _proposed(root, day)
    if refusal:
        return 1, [refusal]
    if not comment.isdigit():
        return 2, [UNREAD]
    item = (fetch or session.gh)(
        f"repos/{repo or session.repo_name(root)}/issues/comments/{comment}"
    )
    if not isinstance(item, dict) or not isinstance(item.get("body"), str):
        return 2, [UNREAD]
    lines = [x.strip() for x in item["body"].replace("\r\n", "\n").strip().splitlines()]
    named = ACCEPT_LINE.fullmatch(lines[0]) if lines else None
    head = (_git(root, "rev-parse", "HEAD") or "").strip()
    if named is None or named[1] != day or named[2] != head:
        return 2, [NOT_THE_LINE]
    if review_mode(root) == "team":
        code, refusal = steward_owner.yes_refusal(root, by)
        if refusal:
            return code, [refusal]
        apps = steward_owner.agent_apps(root)
        if reviewers.login_of(item) != (by or "").lower() or reviewers.via_agent(item, apps):
            return 2, [NOT_OWN]
    else:
        code, refusal = steward_owner.yes_refusal(root, None)
        if refusal:
            return code, [refusal]
        person = reviewers.solo_person(root)
        chat = steward_owner.chat_chosen(root)
        if person is None or not reviewers.chat_yes(item, True, [person], chat):
            return 2, [NOT_COUNTED]
    said = [m for x in lines if (m := OWNER_SAID.fullmatch(x))]
    if len(said) != 1:
        return 2, [NOT_THE_LINE]
    return _accepted(root, day, text, said[0][2], said[0][1], by, gh, f" (comment {comment})")


USAGE = (
    "usage: eval_record.py write --runs DIR [--date YYYY-MM-DD]"
    " | accept <date> --said FILE --at <UTC time> [--by LOGIN]"
    " | accept <date> --comment ID [--by LOGIN]"
)


def _options(args: list[str], allowed: tuple[str, ...]) -> dict[str, str]:
    from common import option_pairs

    if len(args) % 2:
        raise ValueError(USAGE)
    pairs = option_pairs(args, strict=True)
    names = [name for name, _ in pairs]
    if any(n not in allowed for n in names) or len(set(names)) != len(names):
        raise ValueError(USAGE)
    return dict(pairs)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not ((KIT / "kit" / "manifest.json").is_file() and (KIT / "evals").is_dir()):
        print(
            "eval_record: runs only in the kit's own repository (path class: evals/)",
            file=sys.stderr,
        )
        return 2
    try:
        if args[:1] == ["write"]:
            opts = _options(args[1:], ("--runs", "--date"))
            day = opts.get("--date") or datetime.now(UTC).date().isoformat()  # as `date -u`
            if "--runs" not in opts or not DAY.fullmatch(day):
                raise ValueError(f"{USAGE} (option: --runs or --date)")
            code, lines = write(KIT, Path(opts["--runs"]), day)
        elif args[:1] == ["accept"] and len(args) >= 2:
            import steward

            opts = _options(args[2:], ("--said", "--at", "--by", "--comment"))
            if "--comment" in opts:  # brief #2347 answer 2: the owner's posted line
                if "--said" in opts or "--at" in opts:
                    raise ValueError(USAGE)
                if not opts["--comment"].isdigit():
                    raise ValueError("the comment is a number (option: --comment)")
                code, lines = accept_posted(
                    KIT, args[1], opts["--comment"], opts.get("--by"), steward.gh_api
                )
                print("\n".join(lines), file=sys.stderr if code else sys.stdout)
                return code
            if "--said" not in opts or not AT.fullmatch(opts.get("--at", "")):
                raise ValueError(f"{USAGE} (option: --said or --at)")
            if not Path(opts["--said"]).is_file():
                raise ValueError("the words file cannot be read (option: --said)")
            code, lines = accept(
                KIT, args[1], Path(opts["--said"]), opts["--at"], opts.get("--by"), steward.gh_api
            )
        else:
            raise ValueError(USAGE)
    except ValueError as exc:
        print(f"eval_record: {exc}", file=sys.stderr)
        return 2
    print("\n".join(lines), file=sys.stderr if code else sys.stdout)
    return code


if __name__ == "__main__":
    sys.exit(main())
