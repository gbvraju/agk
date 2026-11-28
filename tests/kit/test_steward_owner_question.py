"""The owner question, its relay and the steward's parking (SPEC-0059 rules 5, 10 and 14; brief
#1322, ADR-0559; REQ-066 AC3 and AC6).

A recorded `gh` double stands in for GitHub (each call kept); no network, no model, invented data
only (example.com).
"""

from __future__ import annotations

import re
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "agk"))

import conductor  # noqa: E402
import steward_owner  # noqa: E402

NOW = datetime(2026, 11, 15, 13, 0, tzinfo=UTC)
REPO = "acme/widgets"
PLAIN = {"minutes": 30, "rest": None, "offset": 0}
GOOD = (
    "Should the report go out on Friday as planned, or wait a week for the second data source? "
    "I recommend waiting: the first source alone misses two of the five totals."
)
PLANTED = [
    "Should we keep `report.md` or drop it? I recommend keeping it.",
    "Should the agk:parked label stay or go? I recommend it stays.",
    "Does rule 10 still hold, or not? I recommend it does.",
    "Is ADR-0559 right, or wrong? I recommend right.",
    "Should I run python3 now or later? I recommend now.",
    "Should the pull request wait, or go? I recommend wait.",
    "Should it run with --force or not? I recommend not.",
    "Should #42 close now or later? I recommend later.",
]
# Brief #2097 (ADR-0872): the decision packet after an ask's first line, in a project and in the kit
SHORT = "Should the report go out on Friday, or wait a week? I recommend waiting."
PARTS = [
    "Changes: the weekly report waits for the second data source",
    "Affects: this project: the report date moves by one week",
    "Why now: 2 of the 5 totals were missing last Friday; cause: one source only",
    "A (recommended): wait one week for the second source",
    "B (industry standard): same as A",
    "C (patch): none, a partial report misleads",
    "Do nothing: the report goes out on Friday with 2 totals missing",
    "Cost: time 2 hours, tokens 40000, CI minutes unknown",
    "Undo: one-way date: the date is promised to the customer",
    "If no answer: the report waits; I ask again after 30 minutes",
]
PASTE = "Maintainer answer: Q-7-1 wait a week"
PACKET = "\n".join([*PARTS, PASTE])
KIT_PACKET = PACKET.replace(
    PARTS[1], "Affects: the kit: every owner ask is checked; projects: none"
)


def packed(body: str, kit: bool = False) -> str:
    """BODY, an ask whose first line is followed by its lines to paste, with the ten parts after
    its first line (brief #2097): what every `Owner needed:` now carries."""
    first, _, rest = body.partition("\n")
    parts = KIT_PACKET.splitlines()[:-1] if kit else PARTS
    return "\n".join([first, *parts, rest.lstrip("\n")])


def at(cid: int, login: str, body: str, minutes: float) -> dict:
    when = (NOW - timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"id": cid, "user": {"login": login}, "body": body, "created_at": when}


class GitHub:
    """`session.gh` recorded: one pull request #7 with its labels and comments in memory."""

    def __init__(self, comments: list, labels: tuple = ()) -> None:
        self.comments, self.labels, self.calls = list(comments), set(labels), []

    def __call__(self, endpoint: str, *extra: str, method: str = "GET"):
        self.calls.append((method, endpoint, extra))
        if method == "GET" and endpoint.endswith("/pulls/7"):
            return {
                "number": 7,
                "user": {"login": "builder1"},
                "created_at": "2026-11-15T10:00:00Z",
                "labels": [{"name": n} for n in sorted(self.labels)],
            }
        if method == "GET" and "/issues/7/comments" in endpoint:
            return list(self.comments)
        if method == "POST" and endpoint.endswith("/labels"):
            self.labels.add(extra[1].split("=", 1)[1])
            return []
        if method == "DELETE" and "/labels/" in endpoint:
            self.labels.discard("agk:parked")
            return {}
        if method == "POST" and endpoint.endswith("/comments"):
            body = extra[1].split("=", 1)[1]
            self.comments.append(at(100 + len(self.comments), "boss", body, 0))
            return {"id": 1}
        raise AssertionError((method, endpoint))

    def posted(self) -> list[str]:
        return [
            x[2][1].split("=", 1)[1] for x in self.calls if x[0] == "POST" and "comments" in x[1]
        ]


@pytest.fixture
def root(tmp_path, monkeypatch):
    (tmp_path / "agk.toml").write_text('default_branch = "main"\n', encoding="utf-8")
    monkeypatch.setattr(steward_owner.session, "repo_name", lambda root: REPO)
    monkeypatch.setattr(
        steward_owner.session, "owner_people", lambda r, p: ({"boss"}, {"boss", "owner"})
    )
    monkeypatch.setattr(steward_owner.session, "owner_wait_settings", lambda r: PLAIN)
    told: list = []
    monkeypatch.setattr(steward_owner.session, "tell", lambda r, me, text: told.append((me, text)))
    records: list = []
    monkeypatch.setattr(
        steward_owner.steward,
        "record",
        lambda r, kind, text, gh: records.append((kind, text)) or (0, ["recorded"]),
    )
    return tmp_path, told, records


def personal(root: Path) -> None:
    (root / "agk.toml").write_text('[personal]\nforge = "files"\n', encoding="utf-8")


def test_req066_the_owner_question_has_no_kit_term(root):
    """REQ-066 AC3: rule 5, one plain sentence with choices and a recommendation; each planted kit
    term is refused naming the rule, never the term."""
    assert steward_owner.question_problem(GOOD) is None
    for text in PLANTED:
        found = steward_owner.question_problem(text)
        assert found and "kit term" in found and "SPEC-0059 rule 5" in found, text
        assert not any(w in found for w in ("report.md", "agk:parked", "ADR-0559", "--force"))
    assert "recommendation" in steward_owner.question_problem("Ship it on Friday?")
    assert "one line" in steward_owner.question_problem(f"{GOOD}\nA second line.")


def test_req066_ask_records_tells_the_owner_and_posts_for_the_maintainers(
    root, monkeypatch, capsys
):
    """REQ-066 AC3: rule 5, the memory entry, the sentence for the chat and the `Question:` line."""
    base, _, records = root
    gh = GitHub([])
    monkeypatch.setattr(steward_owner.session, "gh", gh)
    code, lines = steward_owner.ask(base, "Q-7-1", 7, GOOD + "\n", PACKET + "\n")
    assert code == 0 and lines[0] == f"ask the owner: {GOOD}" and lines[1:11] == PARTS
    assert records == [("Owner question", f"Q-7-1 {GOOD}\n{PACKET}")]
    assert gh.posted() == [
        f"Question: Q-7-1 for the maintainers: {GOOD}\n{PACKET}\n\nWho: AGK steward"
    ]


def test_req066_a_relay_without_the_owners_quote_or_a_malformed_one_is_refused():
    """REQ-066 AC3: rule 5, the three lines of a relayed owner answer."""
    good = steward_owner.relay_body(
        "Q-7-1", "wait a week", "Wait a week, the totals matter.", "2026-11-15T12:40Z"
    )
    assert good.splitlines() == [
        "Maintainer answer: Q-7-1 wait a week",
        'Owner said (2026-11-15T12:40Z): "Wait a week, the totals matter."',
        "Who: ProductOwner",
    ]
    assert steward_owner.relay_problem(good) is None
    missing = "Maintainer answer: Q-7-1 wait a week\nWho: ProductOwner\n"
    assert "second line" in steward_owner.relay_problem(missing)
    for said in (
        'Owner said: "Wait."',
        'Owner said (15 Nov 18:10 IST): "Wait."',
        "Owner said (2026-11-15T12:40Z): Wait.",
        'Owner said (2026-11-15T12:40Z): ""',
    ):
        body = f"Maintainer answer: Q-7-1 wait\n{said}\nWho: ProductOwner\n"
        assert "second line" in steward_owner.relay_problem(body), said
    no_who = 'Maintainer answer: Q-7-1 wait\nOwner said (2026-11-15T12:40Z): "Wait."\n'
    assert "last line" in steward_owner.relay_problem(no_who)


def relay_args(base: Path, words: str = "Wait a week, the totals matter.") -> list[str]:
    said = base / "said.txt"
    said.write_text(words + "\n", encoding="utf-8")
    return [
        "relay",
        "--qid",
        "Q-7-1",
        "--on",
        "7",
        "--answer",
        "wait a week",
        "--said",
        str(said),
        "--at",
        "2026-11-15T12:40Z",
        "--conductor",
        "c1",
    ]


def test_req066_rule10a_the_steward_parks_an_unanswered_owner_question(root, monkeypatch):
    """REQ-066 AC6: rule 10 (a), an owner question unanswered for the wait parks it."""
    base, told, _ = root
    gh = GitHub([at(1, "boss", "Question: Q-7-1 for the maintainers: Friday or a week?", 31)])
    monkeypatch.setattr(steward_owner.session, "gh", gh)
    assert steward_owner.park(base, 7, "c1", NOW) == (0, ["parked #7 Q-7-1"])
    assert "agk:parked" in gh.labels and gh.posted()[-1].startswith("Parked-by: wait Q-7-1")
    assert told == []


def test_req066_rule10b_an_answer_within_the_wait_parks_nothing(root, monkeypatch):
    """REQ-066 AC6: rule 10 (b), the owner's answer, or the steward's evidence answer, within the
    wait parks nothing."""
    base, _, _ = root
    asked = at(1, "boss", "Question: Q-7-1 for the maintainers: Friday or a week?", 31)
    for answer in ("Maintainer answer: Q-7-1 wait", "Answer: Q-7-1 wait (evidence: docs/x.md)"):
        gh = GitHub([asked, at(2, "boss", answer, 20)])
        monkeypatch.setattr(steward_owner.session, "gh", gh)
        assert steward_owner.park(base, 7, "c1", NOW) == (0, ["#7: nothing to park"])
        assert gh.labels == set()


def test_req066_rule10c_the_relay_unparks_and_tells_the_conductor_once(root, monkeypatch, capsys):
    """REQ-066 AC6: rule 10 (c), the owner's reply relayed after parking removes the label and
    sends one `Tell:` naming the pull request and the Q id."""
    base, told, _ = root
    gh = GitHub(
        [
            at(1, "boss", "Question: Q-7-1 for the maintainers: Friday or a week?", 90),
            at(2, "boss", "Parked-by: wait Q-7-1", 50),
        ],
        labels=("agk:parked",),
    )
    monkeypatch.setattr(steward_owner.session, "gh", gh)
    monkeypatch.setattr(steward_owner, "repo_root", lambda: base)
    assert steward_owner.main(relay_args(base)) == 0
    assert gh.posted()[0].startswith("Maintainer answer: Q-7-1 wait a week\nOwner said")
    assert gh.labels == set() and gh.posted()[-1].startswith("Unparked-by: answer Q-7-1")
    assert told == [("c1", "parked #7 answered Q-7-1")]
    assert "unparked #7 Q-7-1" in capsys.readouterr().out


def test_req066_rule10_a_conductor_with_no_steward_still_parks_and_resumes(monkeypatch, tmp_path):
    """REQ-066 AC6: rule 10, with no steward the conductor's sweep parks and unparks as before."""
    comments = [at(1, "builder1", "Question: Q-7-1 for the maintainers: Friday or a week?", 40)]
    labels: set = set()

    def park(repo, number, key):
        labels.add("agk:parked")
        comments.append(at(5, "boss", f"Parked-by: wait {key}", 0))
        return True

    def pull() -> dict:
        return {
            "number": 7,
            "user": {"login": "builder1"},
            "created_at": "2026-11-15T10:00:00Z",
            "labels": [{"name": n} for n in labels],
        }

    monkeypatch.setattr(conductor, "read", lambda endpoint, what: list(comments))
    monkeypatch.setattr(conductor.session, "owner_read", lambda repo, n: (pull(), list(comments)))
    monkeypatch.setattr(conductor.session, "park_pull", park)
    monkeypatch.setattr(conductor.session, "unpark_pull", lambda *a, **k: labels.clear() or True)
    monkeypatch.setattr(conductor, "parked_mark", lambda root: tmp_path / "parked")

    def lines() -> list[str]:
        return conductor.owner_lines("root", REPO, [pull()], PLAIN, ["boss"], ["owner"], NOW)

    assert lines() == ["PARKED #7 Q-7-1"]
    comments.append(at(6, "owner", "Maintainer answer: Q-7-1 wait", 0))
    assert lines() == ["UNPARKED #7 Q-7-1; run: python3 scripts/agk/session.py resume --pr 7"]


def test_req066_rule14_personal_mode_prints_and_parks_nothing(root, monkeypatch, capsys):
    """REQ-066 AC3 and AC6: rule 14, in personal mode the question and the relay are printed,
    nothing is posted and nothing is parked."""
    base, told, records = root
    personal(base)
    gh = GitHub([])
    monkeypatch.setattr(steward_owner.session, "gh", gh)
    monkeypatch.setattr(steward_owner, "repo_root", lambda: base)
    code, lines = steward_owner.ask(base, "Q-7-1", 7, GOOD, PACKET)
    assert code == 0 and lines[11] == (
        f"post on #7: Question: Q-7-1 for the maintainers: {GOOD}\n{PACKET}"
    )
    assert steward_owner.main(relay_args(base)) == 0
    out = capsys.readouterr().out
    assert 'Owner said (2026-11-15T12:40Z): "Wait a week, the totals matter."' in out
    assert steward_owner.park(base, 7, "c1", NOW) == (0, ["personal mode: nothing is parked"])
    assert gh.calls == [] and told == [] and len(records) == 1


# --- the decision packet (brief #2097, ADR-0872) -------------------------------------------------


def drop(index: int) -> str:
    return "\n".join([*PARTS[:index], *PARTS[index + 1 :], PASTE])


def swap(index: int, line: str, packet: str = PACKET) -> str:
    return packet.replace(PARTS[index], line)


def problem(packet: str, kit: bool = False, doors=frozenset()) -> str | None:
    return steward_owner.packet_problem(f"{SHORT}\n{packet}", kit, doors)


def test_req066_each_missing_or_malformed_packet_part_is_refused_naming_it():
    """REQ-066 AC3: brief #2097 answer 1, each part refused by its name, never its text."""
    assert problem(PACKET) is None and problem(f"\n{PACKET}") is None
    assert problem("\u200b" + PACKET.replace("Changes:", "Chan\u200bges:")) is None
    for index, name in enumerate(steward_owner.PARTS):
        found = problem(drop(index))
        assert found and name in found and "ADR-0872" in found, name
        assert problem(swap(index, name)) == found, name  # an empty part is a missing one
    malformed = {
        "Why now:": ["Why now: the totals were missing; cause: one source",
                     "Why now: 2 totals were missing last Friday",
                     "Why now: see https://example.com/a and https://example.com/b; cause: x"],
        "Cost:": ["Cost: time 2 hours, CI minutes 0", "Cost: time soon, tokens 4, CI minutes 0",
                  "Cost: time 2 hours, tokens many, CI minutes 0"],
        "Undo:": ["Undo: easy", "Undo: two-way date: change the date back",
                  "Undo: one-way magic: it cannot"],
        "Changes:": ["Changes: " + "the report waits " * 7, "Changes: edit report.md now",
                     "Changes: the pull request waits"],
    }  # fmt: skip
    for name, lines in malformed.items():
        index = steward_owner.PARTS.index(name)
        for line in lines:
            found = problem(swap(index, line))
            assert found and name in found and "report" not in found, line
    assert "paste" in problem("\n".join(PARTS))
    assert problem(f"```\n{PACKET}\n```") and problem("> " + PACKET.replace("\n", "\n> "))
    linked = swap(2, "Why now: totals missing https://example.com/run/2; cause: one source")
    assert problem(linked) is None


def test_req066_the_packet_scope_of_the_kit_and_of_a_project():
    """REQ-066 AC3: brief #2097 answer 2, a project never sees a kit item."""
    assert problem(KIT_PACKET, kit=True) is None
    found = problem(KIT_PACKET)
    assert found == (
        "refused: a kit finding goes to the kit: steward_owner.py defect (setting: Affects:)"
    )
    assert "Affects:" in problem(PACKET, kit=True)


def test_req066_a_two_way_door_of_the_policy_goes_to_the_steward():
    """REQ-066 AC3: brief #2097 answer 4, a policy class is the steward's, a one-way class never."""
    two = swap(8, "Undo: two-way wording: say it again in other words")
    assert problem(two) is None
    assert problem(two, doors=frozenset({"wording"})) == (
        "refused: a two-way door of the decision policy: ask the steward as Question: for the "
        "maintainers (setting: config/decision-doors.txt)"
    )
    assert "Undo:" in problem(swap(8, "Undo: two-way cost: pay it back"), doors={"cost"})
    assert steward_owner.ONE_WAY.isdisjoint(steward_owner.TWO_WAY)


def test_req066_the_chat_form_of_a_packet_passes_the_voice_check():
    """REQ-066 AC3: brief #2097 answer 1, the sentence and its ten parts in the chat, unchanged."""
    import steward_voice

    shown = steward_owner.chat_form(SHORT, PACKET)
    assert shown.splitlines() == [SHORT, *PARTS]
    assert steward_voice.problems(shown) == []
    assert steward_voice.choices(shown) == 3


def test_req066_an_ask_without_a_packet_posts_and_records_nothing(root, monkeypatch, capsys):
    """REQ-066 AC3: brief #2097 answer 3, `ask` and `ask_target` refuse before any call."""
    base, _, records = root
    gh = GitHub([])
    monkeypatch.setattr(steward_owner.session, "gh", gh)
    monkeypatch.setattr(steward_owner, "repo_root", lambda: base)
    line = base / "line.txt"
    line.write_text("Maintainer answer: Q-7-1 go\n", encoding="utf-8")
    for packet in (None, "", drop(7)):
        code, lines = steward_owner.ask(base, "Q-7-1", 7, GOOD, packet)
        assert code == 2 and "ADR-0872" in lines[0], packet
        code, lines = steward_owner.ask_target(base, "Q-7-1", "pr:7", GOOD, line, NOW, packet)
        assert code == 2 and "ADR-0872" in lines[0], packet
    question = base / "q.txt"
    question.write_text(GOOD + "\n", encoding="utf-8")
    assert steward_owner.main(["ask", "--qid", "Q-7-1", "--on", "7", "--file", str(question)]) == 2
    assert gh.calls == [] and records == []


def test_req066_the_packet_command_checks_a_file_and_prints_the_template(root, monkeypatch, capsys):
    """REQ-066 AC3: brief #2097 answer 3, `packet FILE` and `packet --template`."""
    base = root[0]
    monkeypatch.setattr(steward_owner, "repo_root", lambda: base)
    path = base / "packet.txt"
    path.write_text(PACKET + "\n", encoding="utf-8")
    assert steward_owner.main(["packet", str(path)]) == 0
    assert capsys.readouterr().out == "packet: ok\n"
    path.write_text(drop(7) + "\n", encoding="utf-8")
    assert steward_owner.main(["packet", str(path)]) == 1
    assert "Cost:" in capsys.readouterr().out
    assert steward_owner.main(["packet", "--template"]) == 0
    shown = capsys.readouterr().out.splitlines()
    assert shown[:10] == list(steward_owner.PARTS) and len(shown) == 11


def test_req066_the_owner_ask_class_stays_closed():
    """REQ-066 AC3: brief #2097 answer 9, an owner ask is built only where the packet is read, and
    the one-way list and the decision policy are read only by the steward's two scripts."""
    kit = Path(steward_owner.__file__).resolve().parent
    asks, doors = set(), set()
    for path in sorted(kit.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        if re.search(r'f"Question: \{[^"\n]*\} for the maintainers', text):
            asks.add(path.stem)
        if 'f"Owner needed:' in text:
            asks.add(path.stem)
        if "decision-doors.txt" in text or "ONE_WAY" in text:
            doors.add(path.stem)
    # session_plan drafts the cycle ask for the conductor, whose post the guard checks
    assert asks == {"steward_owner", "session_plan"}
    assert doors == {"steward_owner", "steward_evidence"}
    import inspect  # the not-proven note: each ask calls the check, which reads packet_problem

    for function in (steward_owner.ask, steward_owner.ask_target):
        assert "packet_refusal(" in inspect.getsource(function)
    assert "packet_check(" in inspect.getsource(steward_owner.packet_refusal)
    assert "packet_problem(" in inspect.getsource(steward_owner.packet_check)
    guards = Path(steward_owner.__file__).resolve().parents[2] / ".claude" / "hooks"
    assert "steward_owner.packet_check" in (guards / "steward_guard.py").read_text("utf-8")
    assert '"Owner needed:"' in (guards / "conductor_guard.py").read_text(encoding="utf-8")


def test_req066_fix_list_a_packet_is_one_block_whose_paste_lines_close_the_ask(root, monkeypatch):
    """REQ-066 AC3: fix list items 2, 3 and 5 on 10f31c0: text after a blank line, paste lines that
    do not close the ask and a repeated part are refused before any call; only the block posts."""
    base, _, records = root
    gh = GitHub([])
    monkeypatch.setattr(steward_owner.session, "gh", gh)
    line = base / "line.txt"
    line.write_text("Approve: SPEC-0062\n", encoding="utf-8")
    wrong = [
        f"{PACKET}\n\nApprove: SPEC-0001",
        PACKET.replace(PASTE, "Approve: SPEC-0001"),
        f"{PACKET}\nConfirmed: #7 abc",
    ]
    for packet in wrong:
        code, lines = steward_owner.ask(base, "Q-7-1", 7, GOOD, packet)
        assert code == 2 and "setting: --packet" in lines[0], packet
    code, lines = steward_owner.ask_target(base, "Q-7-1", "pr:7", GOOD, line, NOW, PACKET)
    assert code == 2 and "close this ask" in lines[0]
    twice = PACKET.replace(PARTS[8], f"{PARTS[8]}\nUndo: two-way order: it can move back")
    assert "Undo: part twice" in problem(twice)
    assert gh.calls == [] and records == []
    code, _ = steward_owner.ask(base, "Q-7-1", 7, GOOD, f"\u200b{PACKET}\n")
    assert code == 0 and gh.posted() == [
        f"Question: Q-7-1 for the maintainers: {GOOD}\n{PACKET}\n\nWho: AGK steward"
    ]
