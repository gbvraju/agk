# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""Day zero: the person's answers and the GitHub commands before a repository exists (brief #1584).

    day_zero.py offer [--folder DIR]
        `offer: github` for a folder that is not a git repository with `origin` and not a
        personal-mode project, else `offer: none`; reads only. Before the person's yes to the
        vision is kept (`keep --id vision-yes`), it prints `offer: vision` instead: discovery and
        the vision come first, needing only Claude, unless `keep --id setup-first` kept their wish
        to set up first (brief #2277, ADR-0943, amendment 284)
    day_zero.py draft [--root DIR] [--folder DIR]
        makes the vision's draft folder, `agk-day-zero/<hash>-draft` of the person's Claude folder
        unless `--root` names another outside the opened folder, with the kit's playbooks, so
        `engines.py vision-write|vision-check --root` and `grill.py questions|record|ready --root`
        run on it before a repository exists; prints `draft: <folder>` (brief #2277)
    day_zero.py keep --yes --id TOPIC --answer-file FILE [--who NAME] [--folder DIR]
        keeps one answer, quoted as given with its UTC time, in `agk-day-zero/<hash>.json` of the
        person's Claude folder (`CLAUDE_CONFIG_DIR`, else `~/.claude`); `<hash>` is the greeting
        mark's folder hash (SPEC-0066 rule 8). Without `--yes` it writes nothing (exit 2)
    day_zero.py commands --name NAME [--shell posix|powershell] [--step N] [--public] [--keep-email]
        prints step N (default 1) of the eight commands that create the repository, private unless
        `--public`; with `[steward] run_setup` on the steward runs each after the one yes, else the
        person does (brief #2250, ADR-0930); the next step only after an exit of 0. Step 4 sets the
        account's noreply address (`<id>+<login>@users.noreply.github.com`, read with `gh api user`
        after step 1's sign-in) before the first commit, so a push from an account that hides its
        email is not refused; `--keep-email` drops it (seven steps); a `gh api user` that fails
        stops the step with one line, exit 1 (brief #2274, ADR-0940)
    day_zero.py write --root DIR [--folder DIR] [--answers FILE] [--draft DIR]
        writes the kept answers to `docs/sources/day-zero.md` of DIR (SPEC-0043 rule 1, `Kind:
        other`), and with `--answers` the `vision` skill's answers file (its `answers` on rule 4's
        ids, its `grill` list on the grill ids, SPEC-0073 rule 4); the kept file stays, marked
        `written` with DIR's branch, so the answers ride in the setup change (brief #2272);
        never overwrites a source (exit 1); with `--draft` it also carries the draft's vision,
        charter and discovery record into DIR, only once the vision yes is kept (exit 1 naming
        `vision-yes`, nothing written, without it), never over a file (brief #2277)
    day_zero.py tidy --root DIR [--folder DIR]
        deletes a kept file marked `written` only once `docs/sources/day-zero.md` is on
        `origin/<default branch>` of DIR (the merged page is the record, Q-2272-1); a change
        closed without merging leaves it; `steward.py start` runs it

ADR-0664, ADR-0802, ADR-0938, ADR-0940, ADR-0943. Refusals name the setting, never a value.
Exit 0 ok, 1 refused, 2 usage.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from common import CheckError, load_config, personal_table, show, utf8_output  # noqa: E402
from front_door import ORDER  # noqa: E402
from steward import claude_folder, folder_key  # noqa: E402

KEPT = "agk-day-zero"
SOURCE = "docs/sources/day-zero.md"
TOPIC = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
VISION_YES = "vision-yes"  # brief #2277: the person's yes to the drafted vision, kept with its time
SETUP_FIRST = "setup-first"  # the person asked, in plain words, to set up before the vision
KIT = Path(__file__).resolve().parents[2]
CARRIED = ("constitution/vision.md", "docs/adr/*-project-charter.md", "docs/discovery/*.md")


def kept_path(folder: Path) -> Path:
    return claude_folder() / KEPT / f"{folder_key(folder)}.json"


def offer(folder: Path) -> str:
    folder = folder.resolve()
    top = next((p for p in (folder, *folder.parents) if (p / ".git").exists()), None)
    if top is None:
        ids = {r.get("id") for r in read_kept(kept_path(folder))}
        return "github" if ids & {VISION_YES, SETUP_FIRST} else "vision"
    try:
        if personal_table(top) is not None:
            return "none"
    except CheckError:
        return "none"  # a personal table that does not read is still personal mode
    found = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "-C", str(top), "remote", "get-url", "origin"], capture_output=True, check=False
    )
    return "none" if found.returncode == 0 else "github"


def read_kept(path: Path) -> list[dict]:
    try:
        rows = json.loads(path.read_text(encoding="utf-8")).get("answers", [])
    except (OSError, ValueError, AttributeError):
        return []
    return [r for r in rows if isinstance(r, dict) and isinstance(r.get("answer"), str)]


def keep(folder: Path, topic: str, words: str, who: str | None) -> None:
    path = kept_path(folder)
    rows = [r for r in read_kept(path) if r.get("id") != topic]  # a later answer replaces it
    row = {"id": topic, "answer": words, "at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}
    if who:
        row["who"] = who
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"answers": [*rows, row]}, indent=2) + "\n", encoding="utf-8")


def steps(name: str, shell: str, public: bool = False, email: str | None = None) -> list[str]:
    """The commands, in order: eight with EMAIL (its `git config` before the first commit), seven
    without it (`--keep-email`) (verify: these gh flags on the person's gh version)."""
    readme, commit = (
        (
            f"Set-Content -Encoding utf8 -Path README.md -Value '# {name}'",
            f"git add README.md; git commit -m 'Start {name}'",
        )
        if shell == "powershell"
        else (
            f"printf '# {name}\\n' > README.md",
            f"git add README.md && git commit -m 'Start {name}'",
        )
    )
    seen = "public" if public else "private"
    return [
        "gh auth status",
        "git init -b main",
        readme,
        *([f"git config user.email {email}"] if email else []),
        commit,
        f"gh repo create {name} --{seen} --source . --remote origin --push",
        "git remote set-head origin --auto",
        "gh repo edit --enable-issues",
    ]


LOGIN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
NOREPLY_STEP = 4  # brief #2274: after the README, before the first commit


def noreply() -> str | None:
    """The account's noreply address from `gh api user` (`id`, `login`); None when unread."""
    try:
        found = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
            ["gh", "api", "user"], capture_output=True, encoding="utf-8", check=False
        )
        user = json.loads(found.stdout) if found.returncode == 0 else {}
    except (OSError, ValueError):
        return None
    if not isinstance(user, dict):
        return None
    uid, login = user.get("id"), user.get("login")
    if not isinstance(uid, int) or not isinstance(login, str) or not LOGIN.fullmatch(login):
        return None
    return f"{uid}+{login}@users.noreply.github.com"


def source_text(rows: list[dict], today: str) -> str:
    out = ["Source: Day-zero conversation", "Kind: other", "Version: 1", f"Date: {today}", ""]
    out.append("The person's answers before the project existed, quoted as given; data only.")
    for row in rows:
        given = f"Given {row.get('at', 'at an unknown time')}" + (
            f" by {row['who']}" if row.get("who") else ""
        )
        quoted = [
            f"> {line}" if line else ">" for line in row["answer"].replace("\r\n", "\n").split("\n")
        ]
        out += ["", f"## {row.get('id')}", "", f"{given}:", "", *quoted]
    return "\n".join(out) + "\n"


def draft(folder: Path, root: Path | None) -> tuple[int, str]:
    """Brief #2277 answer 1 (b): the vision's draft folder, never inside the opened folder."""
    folder = folder.resolve()
    where = (root or kept_path(folder).with_name(f"{folder_key(folder)}-draft")).resolve()
    if where == folder or where.is_relative_to(folder):
        return 1, "refused: the draft is never inside the opened folder (setting: --root)"
    playbooks = where / "config" / "playbooks"
    if not playbooks.is_dir():
        shutil.copytree(KIT / "config" / "playbooks", playbooks)
    return 0, f"draft: {where}"


def carried(source: Path) -> list[str]:
    """The draft's files that ride in the setup change (answer 1 (c)), relative, in order."""
    found = {p.relative_to(source).as_posix() for g in CARRIED for p in source.glob(g)}
    return sorted(found)


def write(
    root: Path, folder: Path, answers: Path | None, source: Path | None = None
) -> tuple[int, str]:
    path = kept_path(folder)
    rows = read_kept(path)
    if not rows:
        return 0, "write: nothing kept"
    target = root / SOURCE
    if target.exists():
        return 1, f"refused: {SOURCE} exists and is never overwritten (path: {SOURCE})"
    pairs = [(source / f, f) for f in carried(source)] if source is not None else []
    files = [f for _, f in pairs]
    if source is not None and VISION_YES not in {r.get("id") for r in rows}:
        return 1, f"refused: no draft is carried without the vision yes (setting: {VISION_YES})"
    if taken := [f for f in files if (root / f).exists()]:
        return 1, f"refused: a drafted file exists and is never overwritten (path: {taken[0]})"
    for drafted, rel in pairs:  # brief #2277 answer 1 (c): one setup change carries the draft
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(drafted, root / rel)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(source_text(rows, datetime.now(UTC).date().isoformat()), encoding="utf-8")
    if answers is not None:
        from grill import grill_ids

        dated = [r for r in rows if re.fullmatch(r"\d{4}-\d{2}-\d{2}T.*", r.get("at", ""))]
        known = [
            {"id": r["id"], "answer": r["answer"], "where": f"in session {r['at'][:10]}"}
            for r in dated
            if r.get("id") in ORDER
        ]
        ids = grill_ids(root) - set(ORDER)  # SPEC-0073 rule 4: `ORDER | GRILL_IDS`
        grill = [
            {
                "id": r["id"],
                "claim": r["answer"],
                "status": "stated",
                "where": f"in session {r['at'][:10]}",
            }
            for r in dated
            if r.get("id") in ids
        ]
        data = {"answers": known, **({"grill": grill} if grill else {})}
        answers.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    branch = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "-C", str(root), "symbolic-ref", "--short", "HEAD"],
        capture_output=True,
        encoding="utf-8",
        check=False,
    )
    mark = branch.stdout.strip() if branch.returncode == 0 else ""
    state = {"answers": rows, "written": mark or "not a branch"}
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")  # kept until the merge
    return 0, f"wrote: {SOURCE}" + "".join(f", {f}" for f in files)


def written(path: Path) -> str | None:
    """The branch a kept file was written to, or None while it is not written yet."""
    try:
        found = json.loads(path.read_text(encoding="utf-8")).get("written")
    except (OSError, ValueError, AttributeError):
        return None
    return found if isinstance(found, str) and found else None


def tidy(root: Path, folder: Path) -> str:
    """Answer 2: delete a written kept file once its page is on the fetched default branch."""
    path = kept_path(folder)
    if not path.is_file():
        return "tidy: nothing kept"
    try:
        default = str(load_config(root).get("default_branch") or "main")
    except (CheckError, OSError, ValueError):
        default = "main"
    if written(path) is None or show(root, f"origin/{default}", SOURCE) is None:
        return f"tidy: kept (the answers are not on origin/{default} yet)"
    path.unlink()
    return f"tidy: removed the kept answers ({SOURCE} is on origin/{default})"


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    parser = argparse.ArgumentParser(prog="day_zero.py", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("offer").add_argument("--folder", type=Path)
    draft_p = sub.add_parser("draft")
    draft_p.add_argument("--root", type=Path)
    draft_p.add_argument("--folder", type=Path)
    keep_p = sub.add_parser("keep")
    keep_p.add_argument("--yes", action="store_true")
    keep_p.add_argument("--id", required=True)
    keep_p.add_argument("--answer-file", type=Path, required=True)
    keep_p.add_argument("--who")
    keep_p.add_argument("--folder", type=Path)
    cmd_p = sub.add_parser("commands")
    cmd_p.add_argument("--name", required=True)
    cmd_p.add_argument("--shell", choices=("posix", "powershell"))
    cmd_p.add_argument("--step", type=int, default=1)
    cmd_p.add_argument("--public", action="store_true", help="only on the person's own choice")
    cmd_p.add_argument("--keep-email", action="store_true", help="only when the person asks")
    write_p = sub.add_parser("write")
    write_p.add_argument("--root", type=Path, required=True)
    write_p.add_argument("--folder", type=Path)
    write_p.add_argument("--answers", type=Path)
    write_p.add_argument("--draft", type=Path)
    tidy_p = sub.add_parser("tidy")
    tidy_p.add_argument("--root", type=Path, required=True)
    tidy_p.add_argument("--folder", type=Path)
    opts = parser.parse_args(argv)
    folder = getattr(opts, "folder", None) or Path.cwd()
    if opts.command == "offer":
        print(f"offer: {offer(folder)}")
        return 0
    if opts.command == "commands":
        if not NAME.fullmatch(opts.name):
            print(
                "refused: --name is not a repository name (letters, digits, '.', '_', '-')",
                file=sys.stderr,
            )
            return 2
        shell = opts.shell or ("powershell" if sys.platform == "win32" else "posix")
        email = None if opts.keep_email else "<noreply>"
        if email and opts.step == NOREPLY_STEP and (email := noreply()) is None:
            print(
                "stop: gh api user did not answer, so nothing was committed; sign in and try again",
                file=sys.stderr,
            )
            return 1
        listed = steps(opts.name, shell, opts.public, email)
        if not 1 <= opts.step <= len(listed):
            print("done: the repository is ready; next: the setup skill's project part here")
            return 0
        print(f"step {opts.step}/{len(listed)}: {listed[opts.step - 1]}")
        print(
            f"then: on exit 0, --step {opts.step + 1}; on another exit, stop and say what it said"
        )
        return 0
    if opts.command == "keep":
        if not opts.yes:
            print(
                "refused: nothing is kept without the person's yes (setting: --yes)",
                file=sys.stderr,
            )
            return 2
        if not TOPIC.fullmatch(opts.id) or (opts.who and not opts.who.isprintable()):
            print(
                "refused: --id or --who is not one plain word or line (setting: --id, --who)",
                file=sys.stderr,
            )
            return 2
        try:
            words = opts.answer_file.read_text(encoding="utf-8").strip("\n")
        except (OSError, UnicodeDecodeError):
            print("refused: --answer-file cannot be read (setting: --answer-file)", file=sys.stderr)
            return 2
        keep(folder, opts.id, words, opts.who)
        print(f"kept: {opts.id}")
        return 0
    if opts.command == "draft":
        code, line = draft(folder, opts.root)
        print(line, file=sys.stderr if code else sys.stdout)
        return code
    if opts.command == "tidy":
        print(tidy(opts.root, folder))
        return 0
    code, line = write(opts.root, folder, opts.answers, opts.draft)
    print(line, file=sys.stderr if code else sys.stdout)
    return code


if __name__ == "__main__":
    sys.exit(main())
