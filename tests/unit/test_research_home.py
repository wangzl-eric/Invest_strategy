"""The research home page (G191): where each card is placed, what decided it, and what the server refuses."""

import json
import os
import re
import sqlite3
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote

import pytest
import yaml
from matplotlib.colors import CSS4_COLORS

from alpha_research.research_pack.__main__ import main as cli
from alpha_research.research_pack.home import basket, bridge, charter
from alpha_research.research_pack.home import cli as home_cli
from alpha_research.research_pack.home import (
    curves,
    effort,
    figures,
    findings_view,
    friends,
    page,
    pipeline,
    reading,
    reports,
    server,
    shapes,
    state,
    threads,
)
from alpha_research.research_pack.home import words as word_list
from alpha_research.research_pack.home.gitsrc import SGT, Commit, GitSource, when
from knowledge.shared import page_look

pytestmark = [pytest.mark.unit, pytest.mark.usefixtures("open_booked")]
ROOT = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 12, 20, 20, 0, tzinfo=SGT)
DAY = "2026-12-18"

CARD = """### IDEA-{n} · card-{n} — title
**status: {status}** · captured 2026-12-01
Mechanism {n}.
*triage:* 2026-12-02 · {triage}
*inspired by:* {by}
"""
EDA = """# EDA
## 8. Conclusion
Recommendation: {rec}
Reason: {reason}
Concluded: 2026-12-18
Lead decision: {lead}
"""


def card(
    n, triage="**testable now** · blocked by: none", status="unvalidated", by="none"
):
    return CARD.format(n=n, triage=triage, status=status, by=by)


IDEAS = "# Ideas\n\n" + "\n".join(
    [
        card("201"),
        card(
            "202",
            "**waiting on dataset** · blocked by: dataset: bond settles before 2000",
        ),
        card("203", "**process card: an audit, never a screen**"),
        card("204", "**closed at triage, no trial** · blocked by: none (power)"),
        card("205"),
        card("206", by="IDEA-205"),
        card("207"),
        card("208"),
        card("209"),
    ]
)


def eda_files(n, rec, reason, lead="pending", run=True):
    folder = f"knowledge/studies/2026-12-10_eda_{n}"
    out = {
        f"{folder}/study.yaml": f"title: EDA {n}\nkind: eda\ncard: IDEA-{n}\ndate: 2026-12-10\nverdict: v\nnext_step: wait\n",
        f"{folder}/eda_plan.md": "# plan\n",
        f"{folder}/page.html": f"<p>page {n}</p>",
    }
    if run:
        out[f"{folder}/eda.md"] = EDA.format(rec=rec, reason=reason, lead=lead)
    return out


FILES = {
    pipeline.IDEAS: IDEAS,
    **eda_files("205", "close", "The returns link fails <b>outright</b>."),
    **eda_files(
        "206",
        "close",
        "r",
        "close (lead, 2026-12-18): the premium is real but too small to pay for its costs",
    ),
    **eda_files("207", "", "", run=False),
    "alpha_research/research/signals/sig_208/signal.yaml": "signal_id: sig_208\nidea_ids: [IDEA-208]\n",
    "alpha_research/research/signals/sig_208/report.md": "# report\n",
    charter.CARDS_ZH: (
        f"IDEA-201:\n  zh: 第一张\n  of: '{charter.slug_hash('card-201')}'\n"
        f"IDEA-205:\n  zh: 第二张\n  of: '{charter.slug_hash('card-205')}'\n"
    ),
    "secret.html": "not for the page",
}


def git(repo, *args):
    env = {
        **os.environ,
        "GIT_AUTHOR_DATE": f"{DAY}T10:00:00+08:00",
        "GIT_COMMITTER_DATE": f"{DAY}T10:00:00+08:00",
    }
    who = [
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@example.invalid",
        "-c",
        "commit.gpgsign=false",
    ]
    subprocess.run(
        ["git", *who, *args], cwd=repo, check=True, capture_output=True, env=env
    )


def commit(repo, files, title):
    for rel, text in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--no-verify", "-m", title)


def make_db(path, rows=(), pool=()):
    con = sqlite3.connect(path)
    con.execute(
        "CREATE TABLE signal_ledger (id INTEGER, signal_id, family, spec_hash, verdict, idea_ids, created_at)"
    )
    con.execute(
        "CREATE TABLE strategy_pool (id INTEGER, strategy_id, state, latest_run_id, latest_verdict, "
        "state_history_json, registered_at, updated_at)"
    )
    con.executemany("INSERT INTO signal_ledger VALUES (?,?,?,?,?,?,?)", rows)
    con.executemany("INSERT INTO strategy_pool VALUES (?,?,?,?,?,?,?,?)", pool)
    con.commit()
    con.close()


LEDGER = [
    (1, "sig_208", "f", "h1", "FAIL", "IDEA-208", "2026-12-16 02:00:00"),
    (2, "look", "f", "h2", "EDA_LOOK", "IDEA-205", "2026-12-17 02:00:00"),
    (3, "sig_209", "f", "h3", "PASS", "IDEA-209", "2026-12-17 03:00:00"),
]


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("RESEARCH_LEAD_DIR", str(tmp_path / "lead"))
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    commit(
        repo,
        {pipeline.IDEAS: IDEAS.replace("Mechanism 205.", "Old text.")},
        "IDEA-205: the card (#1)",
    )
    commit(repo, FILES, "RF-TEAM G1: IDEA-205 EDA (#2)")
    make_db(tmp_path / "l.db", LEDGER)
    return state.Home(repo, tmp_path / "l.db", ref="main")


def by_id(view):
    return {r.id[5:]: r for r in view.rows}


# ------------------------------------------------------------------ placement
def test_every_card_lands_in_one_list_with_its_reason(home):
    v = home.view(NOW)
    got = {k: (r.stage, r.bucket) for k, r in by_id(v).items()}
    assert got == {
        "201": ("idea", "queued"),
        "202": ("idea", "held"),
        "203": ("idea", "method"),
        "204": ("idea", "done"),
        "205": ("eda", "active"),
        "206": ("eda", "done"),
        "207": ("eda", "active"),
        "208": ("screen", "done"),
        "209": ("screen", got["209"][1]),
    }
    assert sum(len(v.bucket(b)) for b in pipeline.LISTS) == len(v.rows) == 9
    for r in v.rows:
        if r.bucket in ("held", "done"):
            assert r.reason and r.reason_from, r.id


def test_a_stopped_card_says_why(home):
    v = home.view(NOW)
    rows = by_id(v)
    assert "bond settles before 2000" in rows["202"].reason
    assert rows["206"].reason.startswith("the premium is real but too small")
    assert rows["205"].verdict == "建议关闭，主管在复核"
    text = page.fragment(v, page.Links())
    assert (
        "bond settles before 2000" in text and "too small to pay for its costs" in text
    )


def test_a_failed_trial_is_done_and_a_pass_is_not_called_failed(home):
    rows = by_id(home.view(NOW))
    assert rows["208"].verdict == "试验 1 次不达标"
    assert rows["208"].report.endswith("sig_208/report.md")
    assert (rows["208"].outcome, rows["208"].bucket) == ("fail", "done")
    # a PASS nobody has read yet is not 通过, and not "not started" either
    assert rows["209"].verdict == "检验达标，主管在复核能不能入池"
    assert (rows["209"].outcome, page.card_state(rows["209"])) == ("", "run")


def test_passed_means_the_card_may_go_into_the_pool():
    """DX186 (owner, 2026-12-23): 通过 is said of the card, by a dated word of the owner or the pool, never by a test."""

    def run(day, verdict="PASS", n=1):
        at = datetime.fromisoformat(f"{day}T10:00:00+08:00")
        return {
            "signal_id": f"sig_{n}",
            "verdict": verdict,
            "at": at,
            "id": n,
            "trial": True,
            "ideas": ["IDEA-208"],
        }

    def at(*lines, status="screened-pass", ledger=(run("2026-12-16"),), more=None):
        files = with_card_line(FILES, "208", "\n".join(lines))
        head = "card-208 — title\n**status: "
        files[pipeline.IDEAS] = files[pipeline.IDEAS].replace(
            head + "unvalidated", head + status
        )
        assert head + status in files[pipeline.IDEAS]
        return rebuilt({**files, **(more or {})}, ledger=list(ledger))["208"]

    def says(row):
        return row.outcome, row.bucket

    pick = "*pool pick:* 2026-12-19 · the owner counts it as passed; alone it is weak."
    shut = "*closed:* {} (lead): closed. The gate adds nothing to plain momentum, whatever the day it is read on."
    assert says(at()) == ("", "active")  # the test alone
    row = at(pick)
    assert says(row) == ("pass", "active") and row.verdict == "通过：可以放进策略池"
    assert row.reason == "the owner counts it as passed; alone it is weak."
    assert page.card_state(row) == "pick" and "通过" in page._outcome_pill(row)
    # it stands over a close of the same day, not over a later one, a later failed run or a card without a PASS
    assert says(at(shut.format("2026-12-19"), pick)) == ("pass", "active")
    row = at(shut.format("2026-12-20"), pick)
    assert says(row) == ("fail", "done") and "adds nothing" in row.reason
    late = (run("2026-12-16"), run("2026-12-20", "FAIL", 2))
    row = at(pick, ledger=late)
    assert says(row) == ("fail", "done")
    assert row.verdict == "试验 1 次达标，1 次不达标"
    assert at(pick, ledger=[run("2026-12-16", "FAIL")]).outcome == "fail"
    assert at(pick, status="graveyard").outcome == "fail"
    # a no-go review after the pick takes it back, a pick after the review stands
    review = {
        "alpha_research/research/strategies/x/proposal.md": "# {} IDEA-208\n**Recommendation: NO-GO.** Too thin.\n"
    }
    for day, out in (("2026-12-18", "pass"), ("2026-12-20", "fail")):
        more = {k: t.format(day) for k, t in review.items()}
        assert at(pick, more=more).outcome == out


def test_a_run_clears_the_line_and_only_a_card_passes(home):
    """The word 通过 on the page is the card's outcome (DX186); what one run's test said is 达标 or 不达标."""
    v = home.view(NOW)
    text = page.fragment(v, page.Links())
    assert "检验达标，主管在复核能不能入池" in text and "次通过" not in text
    cards = re.sub(
        r'<div class="rh-keys">.*?</div>', "", text
    )  # the key at the top shows every word once
    assert 'data-out="pass"' not in cards and "rh-pill rh-pass" not in cards
    row = by_id(v)["208"]
    for verdict, word in (("PASS", "达标"), ("FAIL", "不达标")):
        led = {
            "ideas": ["IDEA-208"],
            "look": False,
            "trial": True,
            "at": NOW,
            "verdict": verdict,
            "signal_id": "s",
            "id": 1,
            "family": "f",
        }
        line = threads.build(row, [], {}, [led], {}, [], [])[0]
        assert line.title == f"检验一次：{word}" and "s，" in line.source


def test_an_old_open_card_is_held_not_in_progress(home):
    rows = by_id(home.view(NOW + timedelta(days=40)))
    assert rows["205"].bucket == rows["207"].bucket == "held"


def test_a_chinese_reason_is_dropped_when_its_record_changes(home):
    row = by_id(home.view(NOW))["202"]
    files = {**home.view(NOW).repo.files}
    told = {"IDEA-202": {"zh": "缺债券数据", "of": pipeline.fingerprint(row.reason)}}

    def again(f):
        rows = pipeline.build(f, [], [], [], {}, NOW.date(), None, told)
        return next(r for r in rows if r.id == "IDEA-202")

    assert again(files).reason_zh == "缺债券数据"
    files[pipeline.IDEAS] = files[pipeline.IDEAS].replace("before 2000", "before 1990")
    assert again(files).reason_zh == "" and "1990" in again(files).reason
    # the page's list of sources names the card, also when only the trial ledger moved (G277)
    late = again(files)
    assert late.zh_gap == "旧" and "旧的：IDEA-202" in state._zh_gaps([late])
    late.zh_gap = "没写"
    assert state._zh_gaps([late]) == "还没有中文：IDEA-202"


# ------------------------------------------------------------------ the lead's files
def test_without_a_queue_file_the_page_says_so(home):
    v = home.view(NOW)
    assert v.queue is None and v.queue_problem == "missing"
    assert page.fragment(v, page.Links()).count("没有队列文件") == 2


def test_a_broken_queue_file_is_reported_not_half_read(home):
    path = bridge.queue_path()
    path.parent.mkdir(parents=True)
    path.write_text(
        '{"schema_version": 1, "updated_at": "2026-12-20T10:00:00+08:00", "goals": [{"id": "G1"}]}'
    )
    v = home.view(NOW)
    assert v.queue is None and "goals.0" in v.queue_problem
    assert "队列文件读不出来" in page.fragment(v, page.Links())
    with pytest.raises(ValueError, match="fix it before writing"):
        bridge.set_ask(path, bridge.Ask(id="A", question="q", since=date(2026, 12, 20)))
    path.write_text("{")
    assert "not valid JSON" in home.view(NOW).queue_problem


def test_the_queue_reaches_the_page_and_moves_its_card(home):
    path = bridge.queue_path()
    goal = bridge.Goal(
        id="G7",
        who="r1",
        status="running",
        line="做第一张",
        kind="research",
        cards=["IDEA-201"],
    )
    bridge.set_goal(path, goal, NOW)
    bridge.set_ask(
        path,
        bridge.Ask(id="Q1", question="买不买<数据>？", since=date(2026, 12, 19)),
        now=NOW,
    )
    v = home.view(NOW)
    assert by_id(v)["201"].bucket == "active" and by_id(v)["201"].goals == ["G7"]
    text = page.fragment(v, page.Links())
    assert "做第一张" in text and "买不买&lt;数据&gt;？" in text and "已经超过一天" not in text
    assert "已经超过一天" in page.fragment(home.view(NOW + timedelta(days=2)), page.Links())
    bridge.set_ask(path, None, drop="Q1", now=NOW)
    assert "现在没有等你决定的事" in page.fragment(home.view(NOW), page.Links())


def test_the_command_line_writes_files_the_page_can_read(home, capsys):
    q = [
        "home",
        "queue",
        "G8",
        "--who",
        "r2",
        "--status",
        "running",
        "--line",
        "一行",
        "--kind",
        "data",
    ]
    assert cli(q) == 0
    assert cli(q[:-1] + ["tooling"]) == 0  # the same goal again replaces it
    assert cli(["home", "note", "IDEA-205", "--who", "主管", "--text", "讨论了成本"]) == 0
    assert cli(["home", "check-bridge"]) == 0
    v = home.view(NOW)
    assert [(g.id, g.kind) for g in v.queue.goals] == [("G8", "tooling")]
    assert [n.text for n in v.notes] == ["讨论了成本"]
    assert cli(["home", "note", "nonsense", "--who", "a", "--text", "b"]) == 1
    assert (
        cli(["home", "ask", "X", "--question", "q", "--link", "javascript:alert(1)"])
        == 1
    )
    assert (
        cli(["home", "ask", "Y", "--question", "q", "--reply", "同意", "--rank", "1"])
        == 0
    )
    assert [(x.reply, x.rank) for x in home.view(NOW).queue.waiting_on_owner] == [
        ("同意", 1)
    ]


def test_the_trial_cap_is_shown_only_for_this_week(home):
    path = bridge.plan_path()
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"week_start": "2026-12-07", "trial_cap": 1}))
    b = home.view(NOW).budget
    assert b["cap"] is None and "2026-12-07" in b["why"] and b["used"] == 2
    path.write_text(json.dumps({"week_start": "2026-12-14", "trial_cap": 3}))
    assert home.view(NOW).budget["cap"] == 3


# ------------------------------------------------------------------ effort
@pytest.mark.parametrize(
    "title, files, kind",
    [
        ("RF-TEAM G1: IDEA-104 EDA", ["knowledge/studies/x/eda.md"], "research"),
        ("UP-21: the EDA step", ["knowledge/studies/x/eda.md"], "process"),
        ("DATA-4: pull", ["alpha_research/quant_data/a.py"], "data"),
        ("DASH-A7: panel", ["dashboard/frontend/a.py"], "tooling"),
        (
            "a tidy title",
            ["alpha_research/research/STRATEGY_TRACKER.md"],
            "unclassified",
        ),
        (
            "a tidy title",
            ["alpha_research/research/tracker/2026-12-21_G220_rf-team-g220-x.md"],
            "unclassified",
        ),
    ],
)
def test_pr_kinds(title, files, kind):
    got, why = effort.classify(Commit("s", NOW, title, 1, [("M", f) for f in files]))
    assert got == kind and why


def test_a_card_named_in_passing_is_not_research_output():
    files = [
        ("M", "alpha_research/quant_data/a.py"),
        ("M", "alpha_research/quant_data/b.py"),
    ]
    assert (
        effort.classify(Commit("s", NOW, "loader fix for IDEA-104", 1, files))[0]
        != "research"
    )


def test_weeks_add_up_and_this_week_comes_first(home):
    v = home.view(NOW)
    assert v.pr_weeks[0]["week"] == v.ledger_weeks[0]["week"] == date(2026, 12, 14)
    assert v.pr_weeks[0]["total"] == 2
    assert all(w["total"] == sum(w[k] for k in effort.KINDS) for w in v.pr_weeks)
    assert (
        v.ledger_weeks[0]["trials"],
        v.ledger_weeks[0]["passes"],
        v.ledger_weeks[0]["looks"],
    ) == (2, 1, 1)


# ------------------------------------------------------------------ the two charters, and the two reading lines
REPORTING = """# Reporting charter

**Draft, not in force.** The owner reads it first.

## Principles

**R1. Give the reader the answer first.**
*Why:* What is not on the first page is not read.
*Case:* One page opened with its answer.

## Every page for the owner (OP)

- **OP-1** Order: the conclusion first. *(no decision row · check: `a check` · open: Q1)*
"""


def test_the_status_line_is_in_chinese():
    assert (
        page._status_zh("In force since 2026-12-20 (DX164).")
        == "已生效，自 2026-12-20 起（DX164）"
    )
    assert page._status_zh("") == ""


def test_the_reporting_charter_is_marked_draft_and_shown_as_written(home):
    # not on main yet: no block, and no sentence about a file that is not there (G284)
    assert "汇报章程" not in page.fragment(home.view(NOW), page.Links())
    commit(home.src.repo, {charter.REPORTING: REPORTING}, "G194: the draft (#6)")
    text = page.fragment(home.view(NOW), page.Links())
    assert "草稿，还没有生效" in text and "Give the reader the answer first." in text
    assert "What is not on the first page is not read." in text
    assert "给你看的每一页（1 条）" in text and "还没定：Q1" in text


def test_every_chart_and_table_has_its_two_reading_lines(home):
    bridge.set_goal(
        bridge.queue_path(),
        bridge.Goal(id="G7", who="r1", status="running", line="一行", kind="research"),
        NOW,
    )
    bridge.set_ask(
        bridge.queue_path(),
        bridge.Ask(id="Q1", question="问", since=date(2026, 12, 19)),
        now=NOW,
    )
    commit(home.src.repo, {charter.REPORTING: REPORTING}, "G194: the draft (#6)")
    text = page.fragment(home.view(NOW), page.Links())
    drawn = text.count("<table") + text.count(" data-drawn")
    assert text.count(" data-drawn") >= 4  # two charts, the open questions, the covers
    assert drawn >= 16
    # each says what it shows; how to read it stands once where several tables of one kind follow each other (G284)
    assert text.count("说明什么：") == drawn
    assert drawn - 6 <= text.count("怎么看：") <= drawn


# ------------------------------------------------------------------ the layout (G213)
def test_questions_come_most_useful_first_with_the_reply_to_say_back(home):
    path = bridge.queue_path()
    for n, (rank, since) in enumerate([(None, 10), (2, 18), (1, 19), (None, 12)]):
        bridge.set_ask(
            path,
            bridge.Ask(
                id=f"Q{n}",
                question=f"问题 {n}，关于 IDEA-201",
                since=date(2026, 12, since),
                rank=rank,
                reply="同意" if n == 2 else None,
            ),
            now=NOW,
        )
    v = home.view(NOW)
    assert [x.id for x in page.ordered_asks(v)] == ["Q2", "Q1", "Q0", "Q3"]
    text = page.fragment(v, page.Links())
    assert (
        text.index("问题 2")
        < text.index("问题 1")
        < text.index("问题 0")
        < text.index("问题 3")
    )
    assert "“同意”" in text and text.count('class="rh-say"') == 1
    assert page.card_state(by_id(v)["201"], page.owner_cards(v)) == "owner"
    assert (
        text.count('<li class="rh-wait">') == 4
    )  # one line per ask, on the first page


def test_the_first_page_lists_the_cards_in_hand_once_and_counts_the_others(home):
    v = home.view(NOW)
    owners = page.owner_cards(v)
    text = page._running(v, page.Links())
    listed = text[text.index('<ul class="run"') :]
    for r in v.rows:
        shown = listed.count(f'class="rc" href="/topic/{r.id}"')
        assert shown == (page.group(r, owners) == "active"), r.id
    n = {g: sum(page.group(r, owners) == g for r in v.rows) for g in pipeline.GROUPS}
    assert f"另有 {n['held']} 张停着、{n['pool']} 张已在策略池、{n['done']} 张已结束" in text
    whole = page.fragment(v, page.Links())
    assert whole.count('<div class="rh-gal') == 1  # the gallery holds the others
    for r in v.rows:
        assert f'href="/topic/{r.id}"' in whole or r.bucket == "method", r.id
    assert page.card_state(by_id(v)["202"]) == "stop"
    assert page.card_state(by_id(v)["201"]) == "queue"
    assert page.card_state(by_id(v)["204"]) == "end"


def test_the_charts_show_the_weekly_numbers_of_the_tables(home):
    import re

    v = home.view(NOW)
    text = page.fragment(v, page.Links())
    charts = re.findall(
        r'<div class="rh-chart" data-drawn.*?<div class="rh-chart-gap">', text, re.S
    )
    assert len(charts) == 2
    trials, prs = charts
    looks = [int(x) for x in re.findall(r'data-tip="[^"]*预测性查看 (\d+) 次"', trials)]
    assert looks == [w["looks"] for w in reversed(v.ledger_weeks) if w["looks"]]
    totals = [
        int(x) for x in re.findall(r'<span class="rh-v(?: rh-z)?">(\d+)</span>', prs)
    ]
    assert totals == [w["total"] for w in reversed(v.pr_weeks)]
    assert (
        page._nice(0) == 1
        and page._nice(7) == 10
        and page._nice(26) == 50
        and page._nice(76) == 100
    )


def test_the_static_copy_has_no_search_and_no_script(app):
    text = page.home(app.home.view(NOW), app.links(page.BASE), live=False)
    assert 'id="rh-q"' not in text and "静态副本不能筛选和搜索" in text and "<script>" not in text
    live = page.home(app.home.view(NOW), app.links())
    assert 'id="rh-q"' in live and "data-live=1" in live and "<script>" in live


# ------------------------------------------------------------------ threads
def test_a_thread_is_dated_newest_first_and_marks_its_source(home):
    bridge.add_note(
        bridge.notes_path(),
        bridge.Note(topic="IDEA-205", date=date(2026, 12, 19), who="主管", text="为什么停"),
    )
    v = home.view(NOW)
    th = home.thread(v, "IDEA-205")
    entries = [e for _, e in th["entries"]]
    assert [e.at[:10] for e in entries] == sorted(
        (e.at[:10] for e in entries), reverse=True
    )
    assert entries[0].what == "note" and entries[0].kind == "summary"
    kinds = {e.what: e.kind for e in entries}
    assert kinds["pr"] == kinds["ledger"] == "record" and kinds["eda"] == "summary"
    made = [e for e in entries if "建卡" in e.title]
    assert [e.link for e in made] == ["pr:1"]
    assert [r.id for r in th["family"]] == ["IDEA-206"]
    assert {c for c, _ in home.thread(v, "IDEA-205", True)["entries"]} == {
        "IDEA-205",
        "IDEA-206",
    }
    assert home.thread(v, "IDEA-999") is None


def test_link_lines_kept_by_tools_are_not_card_edits(home):
    commit(
        home.src.repo,
        {
            pipeline.IDEAS: IDEAS.replace(
                "*inspired by:* IDEA-205", "*inspired by:* IDEA-204"
            )
        },
        "links only (#3)",
    )
    changes = threads.card_changes(home.src, home.src.history(home.src.sha()))
    assert len(changes["IDEA-206"]) == 1


# ------------------------------------------------------------------ live
def test_a_new_commit_shows_on_the_next_read(home):
    first = home.view(NOW)
    commit(home.src.repo, {pipeline.IDEAS: IDEAS + "\n" + card("210")}, "IDEA-210 (#4)")
    assert "210" not in by_id(first) and "210" in by_id(home.view(NOW))


def test_an_unchanged_page_stays_the_same_text(home):
    a = page.fragment(home.view(NOW), page.Links())
    assert a == page.fragment(home.view(NOW + timedelta(minutes=5)), page.Links())


def test_a_missing_ledger_is_said_not_hidden(home, tmp_path):
    home.db = tmp_path / "none.db"
    assert "读不到账本" in page.fragment(home.view(NOW), page.Links())


def test_quoted_records_are_escaped(home):
    text = page.fragment(home.view(NOW), page.Links())
    assert "<b>outright</b>" not in text and "&lt;b&gt;outright&lt;/b&gt;" in text


def test_non_ascii_file_names_survive(home):
    commit(home.src.repo, {"knowledge/studies/x/报告.html": "页"}, "a page (#5)")
    assert ("A", "knowledge/studies/x/报告.html") in home.src.history(home.src.sha())[
        0
    ].files


def test_the_fetch_time_counts_only_fetches_of_main(home):
    assert home.src.last_fetch() is None
    head = home.src.repo / ".git/FETCH_HEAD"
    head.write_text("abc\t\tbranch 'other' of github.com:a/b\n")
    assert home.src.last_fetch() is None
    head.write_text("abc\t\tbranch 'main' of github.com:a/b\n")
    assert home.src.last_fetch() is not None


# ------------------------------------------------------------------ the server
@pytest.fixture
def app(home, tmp_path):
    data, reports = tmp_path / "data", tmp_path / "reports"
    (data / "research_browser/tests").mkdir(parents=True)
    (data / "research_browser/index.html").write_text("old overview")
    (data / "flex_reports").mkdir()
    (data / "flex_reports/a.csv").write_text("account")
    reports.mkdir()
    (reports / "日报.html").write_text("daily")
    (reports / "研究主页.html").write_text("copy")
    (tmp_path / "outside.html").write_text("outside")
    (data / "research_browser/link.html").symlink_to(tmp_path / "outside.html")
    return server.App(home, data, reports)


def test_the_old_browser_pages_keep_their_addresses(app):
    for path in ("/research_browser/index.html", "/research_browser/"):
        assert app.get(path)[2].startswith(
            b"old overview<style>.modebar-btn"
        )  # the upload button rule (G272)
        assert app.get(path + "?raw=1")[2] == b"old overview"
    assert b"\xe7\xa0\x94\xe7\xa9\xb6\xe4\xb8\xbb\xe9\xa1\xb5" in app.get("/")[2]
    assert set(json.loads(app.get("/home/state")[2])) == {"at", "html"}
    assert app.get("/topic/IDEA-205")[0] == app.get("/topic/IDEA-205/family")[0] == 200
    # a saved page keeps its address and words; the server puts the band on it (G272), ?raw=1 does not
    page_205 = "/repo/knowledge/studies/2026-12-10_eda_205/page.html"
    assert b"<p>page 205</p>" in app.get(page_205)[2]
    assert app.get(page_205 + "?raw=1")[2] == b"<p>page 205</p>"
    daily = "/reports/%E6%97%A5%E6%8A%A5.html"
    assert b"daily<style>.modebar-btn" in app.get(daily)[2]
    assert app.get(daily + "?raw=1")[2] == b"daily"
    assert app.links().reports == ["日报.html"]


def test_a_renamed_page_still_opens_at_its_old_address(app, tmp_path):
    repo = tmp_path / "repo"
    old = "knowledge/studies/2026-12-10_eda_205/page.html"
    new = "knowledge/studies/2026-12-10_eda_205/2026-12-10_IDEA-205_新名字_数据探索.html"
    git(repo, "mv", old, new)
    commit(
        repo,
        {"alpha_research/research/report_names.yaml": f"renamed:\n  {old}: {new}\n"},
        "rename the page (#3)",
    )
    assert b"<p>page 205</p>" in app.get("/repo/" + old)[2]
    assert app.get("/repo/knowledge/studies/2026-12-10_eda_205/gone.html")[0] == 404


@pytest.mark.parametrize(
    "path",
    [
        "/flex_reports/a.csv",
        "/research_browser/../flex_reports/a.csv",
        "/research_browser/%2e%2e/flex_reports/a.csv",
        "/research_browser/link.html",
        "/research_browser/tests/",
        "/reports/../outside.html",
        "/reports/",
        "/repo/secret.html",
        "/repo/knowledge/studies/../../secret.html",
        "/repo/knowledge/studies/2026-12-10_eda_205/study.yaml",
        "/repo/knowledge/studies/x%0Amain:secret.html",
        "/topic/IDEA-999",
        "/nothing",
    ],
)
def test_the_server_refuses_everything_else(app, path):
    status, _, body = app.get(path)
    assert status == 404 and b"account" not in body and b"outside" not in body


def test_only_requests_to_localhost_are_answered(app):
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), None)
    port = httpd.server_address[1]
    httpd.RequestHandlerClass = server._handler(app, port)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    def status(host):
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/home/state", headers={"Host": host}
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status
        except urllib.error.HTTPError as exc:
            return exc.code

    try:
        assert status(f"localhost:{port}") == 200
        assert status(f"evil.example:{port}") == 403
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_the_static_copy_points_at_the_server(app):
    text = page.home(app.home.view(NOW), app.links(page.BASE), live=False)
    assert "<script" not in text and "静态副本" in text
    assert (
        'href="http://localhost:8765/topic/IDEA-205"' in text and 'href="/' not in text
    )


def test_the_basket_stands_beside_the_cards_in_the_menu_of_every_page(app):
    """The strategy basket (G278) has an address of its own; its place in the menu is the same everywhere."""
    basket = '<a href="/basket">策略篮子</a>'
    here = basket.replace("<a ", '<a aria-current="page" ')  # as on 发现库 (G284)
    assert "卡片</label>" + basket in app.get("/")[2].decode()
    for path in ("/topic/IDEA-205", "/findings", "/basket"):
        link = here if path == "/basket" else basket
        assert '<a href="/#gal">卡片</a>' + link in app.get(path)[2].decode()
    for path in ("/", "/topic/IDEA-205", "/basket"):
        assert '<a href="/findings">发现</a>' in app.get(path)[2].decode()
    static = page.home(app.home.view(NOW), app.links(page.BASE), live=False)
    assert f'href="{page.BASE}/basket"' in static and 'href="/' not in static


def test_a_card_that_failed_has_no_link_into_the_basket(app):
    rows = {r.id: r for r in app.home.view(NOW).rows}
    assert rows["IDEA-208"].outcome == "fail" and rows["IDEA-209"].outcome == ""
    for card in ("IDEA-208", "IDEA-209"):
        assert "放进篮子看" not in app.get(f"/topic/{card}")[2].decode(), card


# ------------------------------------------------------------------ the repository's own files
def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def test_the_chinese_charter_matches_the_english_one(monkeypatch):
    # the books of the real shelf are not this test's: here their marking is stubbed (``open_booked``), and the count
    # of ``home check`` is tested in test_at_close.py
    monkeypatch.setattr(home_cli, "_close_problems", lambda root: [])
    assert charter.problems(read(charter.CHARTER), read(charter.ZH)) == []
    slugs = {k: v[0] for k, v in pipeline.cards(read(pipeline.IDEAS)).items()}
    assert charter.card_problems(slugs, read(charter.CARDS_ZH)) == []
    assert cli(["home", "check"]) == 0


def test_a_changed_or_missing_charter_line_is_caught():
    md, zh = read(charter.CHARTER), read(charter.ZH)
    line = next(x for x in md.splitlines() if x.startswith("- **GL-1"))
    found = charter.problems(md.replace(line, line + " More."), zh)
    assert len(found) == 1 and found[0].startswith("GL-1:")
    assert "GL-1: not an id of the charter" in charter.problems(
        md.replace(line, ""), zh
    )
    assert "P1: no Chinese entry" in charter.problems(
        md, zh.replace("\n  P1:\n", "\n  P99:\n")
    )


def test_other_commands_do_not_load_the_home_page():
    code = (
        "import sys; from alpha_research.research_pack.__main__ import main\n"
        "try: main(['index', '--help'])\n"
        "except SystemExit: pass\n"
        "sys.exit(any(m.endswith(('home.pipeline', 'home.state')) for m in sys.modules))"
    )
    done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True)
    assert done.returncode == 0, done.stderr


def test_times_are_read_in_singapore_time():
    assert when("2026-12-20T16:30:00Z").isoformat() == "2026-12-21T00:30:00+08:00"


def test_git_source_reads_this_repository():
    src = GitSource(ROOT, "HEAD")
    sha = src.sha()
    assert pipeline.IDEAS in src.texts(sha, [pipeline.IDEAS, "no/such/file"])


# ------------------------------------------------------------------ G196: the independent check's points
def rebuilt(files, history=(), ledger=(), told=None):
    return {
        r.id[5:]: r
        for r in pipeline.build(
            files, list(history), list(ledger), [], {}, NOW.date(), None, told
        )
    }


def with_card_line(files, n, line):
    out = dict(files)
    out[pipeline.IDEAS] = out[pipeline.IDEAS].replace(
        f"Mechanism {n}.\n", f"Mechanism {n}.\n{line}\n", 1
    )
    return out


def test_a_decision_on_the_card_beats_a_stale_pending_field():
    """H1: the EDA's own field says pending; the card says the lead decided."""
    files = with_card_line(
        FILES,
        "205",
        "*spec:* 2026-12-18 · Lead, 2026-12-18: not run, the card stays open. Next design later.",
    )
    row = rebuilt(files)["205"]
    assert row.verdict == "主管决定：不做检验" and row.bucket == "held"
    assert "主管在复核" not in row.verdict and row.reason_from == "主管的决定（卡片）"
    files = with_card_line(
        FILES,
        "207",
        "*triage:* 2026-12-02 (lead): closed at triage, no trial: power about 0.04",
    )
    row = rebuilt(files)["207"]
    assert (row.verdict, row.bucket) == (
        "已关闭",
        "done",
    ) and "closed at triage" in row.reason


def test_a_sentence_about_the_lead_is_not_a_decision():
    files = with_card_line(
        FILES, "205", "*spec:* 2026-12-18 (lead): the lead decides when it starts."
    )
    assert rebuilt(files)["205"].verdict == "建议关闭，主管在复核"
    # a decision older than the EDA's conclusion does not settle the EDA
    old = with_card_line(FILES, "205", "*spec:* 2026-12-01 (lead): closed at triage")
    assert rebuilt(old)["205"].verdict == "建议关闭，主管在复核"


def test_a_reopened_card_is_not_shown_as_closed():
    """IDEA-067: the lead reopened it on 12-22 and its page still said closed, with the reason of 12-08."""

    def at(n, *lines, ledger=(), more=None):
        return rebuilt(
            {**with_card_line(FILES, n, "\n".join(lines)), **(more or {})},
            ledger=ledger,
        )[n]

    again = "*reopened:* 2026-12-19 (lead, G1): reopened, stocks only. The old line is gone."
    lacks = "*reopened:* 2026-12-19 (G1), what is still lacking: blocked by: none"
    row = at("206", again, lacks)  # closed on 12-18 by the lead's decision on its EDA
    assert (row.verdict, row.bucket) == ("重新打开，还没检验", "active")
    assert row.reason == "reopened, stocks only. The old line is gone."
    assert (row.reason_from, row.blocked, row.old_rule) == ("卡片", "", "")
    # an older line, or one of the day of the close, changes nothing; a later close closes it again
    for day in ("2026-12-17", "2026-12-18"):
        assert at("206", again.replace("2026-12-19", day)).verdict == "已关闭"
    assert (
        at("206", again, "*note:* 2026-12-20 (lead): closed, too dear").bucket == "done"
    )
    # a card closed at triage, and one whose test failed before or after the line
    assert at("204", again).verdict == "重新打开，还没检验"

    def failed(day):
        return [
            {
                "signal_id": "sig_208",
                "verdict": "FAIL",
                "at": datetime.fromisoformat(f"{day}T10:00:00+08:00"),
                "id": 1,
                "trial": True,
                "ideas": ["IDEA-208"],
            }
        ]

    row = at("208", again, ledger=failed("2026-12-16"))
    assert (row.verdict, row.bucket) == ("试验 1 次不达标，之后重新打开", "active")
    assert at("208", again, ledger=failed("2026-12-20")).bucket == "done"
    # a spec written since then is what the card shows
    spec = "alpha_research/research/signals/sig_206"
    more = {
        f"{spec}/signal.yaml": "signal_id: sig_206\nidea_ids: [IDEA-206]\n",
        f"{spec}/precheck.json": '{"status": "clear"}',
    }
    row = at("206", again, more=more)
    assert (row.verdict, row.reason) == ("设定已写，没跑", "预检放行")
    # the card's own status has the last word
    grave = {pipeline.IDEAS: FILES[pipeline.IDEAS].replace("unvalidated", "graveyard")}
    assert (
        rebuilt(with_card_line({**FILES, **grave}, "206", again))["206"].bucket
        == "done"
    )


MEMO = """# Close memo

## Cards

| card | goal | data | recommendation | lead | why |
|---|---|---|---|---|---|
| IDEA-205 | G1 | lake | conditioner | accepted "conditioner" | the chain holds but the ranking is a fixed tilt |
"""


def test_a_closed_themes_memo_settles_a_card_whose_decision_field_is_pending():
    theme = "alpha_research/research/themes/t1"
    files = {
        **FILES,
        f"{theme}/theme.yaml": "theme: t1\nstatus: closed\ncards: [IDEA-205]\n",
        f"{theme}/close_memo.md": MEMO,
    }
    row = rebuilt(files)["205"]
    assert (row.verdict, row.bucket, row.reason_from) == ("留作辅助条件", "done", "主题结题书")
    open_theme = {
        **files,
        f"{theme}/theme.yaml": "theme: t1\nstatus: open\ncards: [IDEA-205]\n",
    }
    assert rebuilt(open_theme)["205"].verdict == "建议关闭，主管在复核"


def study(folder, n, added, concluded="2026-12-16"):
    return (
        {
            f"{folder}/study.yaml": f"title: {folder}\nkind: eda\ncard: IDEA-{n}\ndate: {concluded}\n",
            f"{folder}/eda.md": EDA.format(
                rec="close", reason=folder, lead="pending"
            ).replace("2026-12-18", concluded),
        },
        Commit(
            f"s{folder}",
            datetime.fromisoformat(added),
            "t",
            1,
            [("A", f"{folder}/eda.md")],
        ),
    )


def test_two_edas_of_one_day_are_ordered_by_when_they_were_added():
    """H3: the folder name sorts 'z' after 'a', but 'a' was added later."""
    (fa, ca), (fz, cz) = (
        study(
            "knowledge/studies/2026-12-16_eda_a-later",
            "208",
            "2026-12-16T09:15:00+08:00",
        ),
        study(
            "knowledge/studies/2026-12-16_eda_z-earlier",
            "208",
            "2026-12-16T01:00:00+08:00",
        ),
    )
    files = {pipeline.IDEAS: IDEAS, **fa, **fz}
    row = rebuilt(files, history=[ca, cz])["208"]
    assert [e.folder.rsplit("_", 1)[-1] for e in row.edas] == ["z-earlier", "a-later"]
    assert row.reason == "knowledge/studies/2026-12-16_eda_a-later"


def test_a_run_only_the_card_records_is_counted_beside_the_ledger_not_instead_of_the_card():
    """H2: a study-folder holdout that failed is a trial, but the ledger does not hold it."""
    line = "*holdout:* 2026-12-18 · goal G1 · **one run, a trial: FAIL** · the candidate lost to 60/40"
    row = rebuilt(with_card_line(FILES, "205", line))["205"]
    assert [(t.source, t.verdict) for t in row.trials] == [("card", "FAIL")]
    assert (
        row.verdict.startswith("建议关闭，主管在复核")
        and "只记在卡片上" in row.verdict
        and row.stage == "screen"
    )
    weeks = effort.ledger_by_week([], [date(2026, 12, 14)], row.trials)
    assert (weeks[0]["trials"], weeks[0]["off"], weeks[0]["passes"]) == (1, 1, 0)
    # the ledger already holding the same run does not double it
    both = rebuilt(
        with_card_line(FILES, "208", line.replace("2026-12-18", "2026-12-16")),
        ledger=[
            {
                "signal_id": "s",
                "verdict": "FAIL",
                "at": datetime(2026, 12, 16, tzinfo=SGT),
                "id": 1,
                "trial": True,
                "ideas": ["IDEA-208"],
            }
        ],
    )["208"]
    assert len(both.trials) == 1 and both.trials[0].source == "ledger"
    # the reason is the card's own holdout words, not the bare run id of the ledger row (G200's late rows have only that)
    assert "the candidate lost to 60/40" in both.reason and both.reason != "s"


def test_the_tables_say_which_trials_the_ledger_does_not_hold(home):
    line = "*holdout:* 2026-12-18 · goal G1 · **one run, a trial: FAIL** · lost"
    commit(
        home.src.repo,
        {pipeline.IDEAS: with_card_line(FILES, "205", line)[pipeline.IDEAS]},
        "IDEA-205: a holdout (#3)",
    )
    v = home.view(NOW)
    text = page.fragment(v, page.Links())
    assert "只记在卡片上、账本里没有的试验" in text, (v.card_runs, text[text.find("表 1") :][:500])
    assert "IDEA-205 12-18 不达标" in text, text[text.find("表里还算上") :][:200]
    assert v.ledger_weeks[0]["trials"] == 3 and v.ledger_weeks[0]["off"] == 1


@pytest.mark.parametrize(
    "text,flagged",
    [
        ("closed: pass probability about 0.04 under the rule", True),
        ("a spec needs a measured pass probability of at least 0.10", True),
        ("the pass rule fires in 0/20 worlds, below the 0.20 stop line", True),
        ("power at the written prior is 0.059", True),
        ("通过概率 0.08，低于 0.10 的线", True),
        ("the premium is real, but the sample is short (power)", False),
        ("24 exits lost 1.49% each after cost", False),
    ],
)
def test_the_abolished_pass_chance_is_recognised(text, flagged):
    assert pipeline.chance(text) is flagged


def test_a_pass_chance_is_history_and_a_parenthesis_with_only_the_number_is_dropped():
    """H4 (DX165)."""
    kept = pipeline.strip_chance(
        "too few squeezes to prove any gate (pass probability 0.08, line 0.10)"
    )
    assert kept == "too few squeezes to prove any gate" and not pipeline.chance(kept)
    files = {**FILES}
    files[pipeline.IDEAS] = files[pipeline.IDEAS].replace(
        "**closed at triage, no trial** · blocked by: none (power)",
        "**closed at triage, no trial: pass probability about 0.04** · blocked by: none",
    )
    row = rebuilt(files)["204"]
    assert row.old_rule == "stopped"
    v_text = page._why(row)
    assert "以前还因为“事前通过率”停过" in v_text and "12 月 21 日取消" in v_text
    assert (
        "历史</span>" in v_text and "DX165" not in v_text
    )  # no decision number on the page (G284)
    assert rebuilt(FILES)["204"].old_rule == ""


def test_a_card_that_waits_for_an_input_says_which():
    files = {**FILES}
    files[pipeline.IDEAS] = files[pipeline.IDEAS].replace(
        "Mechanism 207.\n*triage:* 2026-12-02 · **testable now** · blocked by: none",
        "Mechanism 207.\n*triage:* 2026-12-02 · **testable now** · blocked by: dataset: a free live source",
    )
    row = rebuilt(files)["207"]
    assert row.bucket == "active" and "free live source" in row.blocked
    assert "还缺" in page._why(row)


def test_a_changed_card_statement_fails_the_check_and_drops_the_line():
    slugs = {"IDEA-201": "card-201", "IDEA-205": "card-205"}
    text = FILES[charter.CARDS_ZH]
    assert charter.card_problems(slugs, text) == []
    changed = dict(slugs, **{"IDEA-205": "card-205-reversed"})
    found = charter.card_problems(changed, text)
    assert (
        len(found) == 1
        and found[0].startswith("IDEA-205:")
        and "translate again" in found[0]
    )
    assert charter.card_lines(text, changed) == {"IDEA-201": "第一张"}
    assert (
        charter.card_problems(slugs, "IDEA-201: 第一张\n") != []
    )  # a line without its hash is not enough
    assert charter.card_problems({}, text) == [
        "IDEA-201: not a card in IDEAS.md",
        "IDEA-205: not a card in IDEAS.md",
    ]


def test_stamping_a_card_line_records_the_present_statement(tmp_path):
    (tmp_path / "knowledge/reports").mkdir(parents=True)
    (tmp_path / "alpha_research/research").mkdir(parents=True)
    (tmp_path / pipeline.IDEAS).write_text(
        IDEAS.replace("card-205", "card-205-new"), encoding="utf-8"
    )
    (tmp_path / charter.CARDS_ZH).write_text(FILES[charter.CARDS_ZH], encoding="utf-8")
    slugs = {
        k: v[0]
        for k, v in pipeline.cards(
            (tmp_path / pipeline.IDEAS).read_text(encoding="utf-8")
        ).items()
    }
    zh = lambda: (tmp_path / charter.CARDS_ZH).read_text(encoding="utf-8")  # noqa: E731
    assert [p.split(":")[0] for p in charter.card_problems(slugs, zh())] == ["IDEA-205"]
    assert charter.stamp(tmp_path, ["IDEA-205"]) == ["IDEA-205"]
    assert charter.card_problems(slugs, zh()) == []
    with pytest.raises(ValueError):
        charter.stamp(tmp_path, ["IDEA-999"])


# ------------------------------------------------------------------ the effort chart: the strict share, the missing PRs
def pr(title, paths, n=1, kind=None):
    return Commit(f"c{n}", NOW, title, n, [("M", p) for p in paths])


@pytest.mark.parametrize(
    "title,paths,new_card,counts,why",
    [
        (
            "IDEA-901 EDA",
            [
                "knowledge/studies/2026-12-10_eda_901/eda.md",
                "knowledge/reports/IDEAS.md",
            ],
            False,
            True,
            "",
        ),
        (
            "IDEA-901 card",
            ["knowledge/reports/IDEAS.md", "knowledge/studies/x/notes.md"],
            True,
            True,
            "",
        ),
        (
            "IDEA-901 screen",
            ["alpha_research/research/signals/s/report.md"],
            False,
            True,
            "",
        ),
        (
            "theme close memo, IDEA-901 IDEA-902 theme closed",
            ["alpha_research/research/themes/t/close_memo.md"],
            False,
            False,
            "files",
        ),
        (
            "IDEA-901: independent check of the EDA",
            ["knowledge/studies/2026-12-10_eda_901/eda.md"],
            False,
            False,
            "kind",
        ),
        (
            "IDEA-901: re-render of the report",
            ["knowledge/studies/2026-12-10_eda_901/eda.md"],
            False,
            False,
            "title",
        ),
        ("UP-5 tooling", ["scripts/x.py"], False, False, "kind"),
    ],
)
def test_the_strict_share_counts_only_cards_edas_trials_and_reviews(
    title, paths, new_card, counts, why
):
    c = pr(title, paths)
    kind = effort.classify(c)[0]
    assert effort.strict_kind(c, kind, new_card) == (counts, why)


def test_both_shares_and_their_rules_are_on_the_page(home):
    v = home.view(NOW)
    text = page.fragment(v, page.Links())
    assert "严格口径" in text and effort.STRICT_RULE_ZH in text and "宽口径：研究产出" in text
    assert all("strict" in w for w in v.pr_weeks)
    assert sum(w["strict"] for w in v.pr_weeks) <= sum(
        w["research"] for w in v.pr_weeks
    )


def test_prs_that_only_github_lists_are_counted_and_the_page_says_where_they_came_from(
    home, monkeypatch
):
    listed = [
        {
            "number": 1,
            "title": "IDEA-205: the card",
            "mergedAt": "2026-12-18T01:00:00Z",
            "mergeCommit": {"oid": "a"},
        },
        {
            "number": 77,
            "title": "RF-TEAM G9: IDEA-777 EDA, closed",
            "mergedAt": "2026-12-19T01:00:00Z",
            "mergeCommit": {"oid": "b"},
        },
        {"number": "bad", "title": "x"},
    ]
    asked = []

    def files(repo, numbers):
        asked.append(list(numbers))
        paths = [
            "knowledge/studies/2026-12-19_eda_777/eda.md",
            "knowledge/reports/IDEAS.md",
        ]
        return {n: [{"path": p} for p in paths] for n in numbers}, ""

    monkeypatch.setattr(state.github, "read", lambda repo: (listed, ""))
    monkeypatch.setattr(state.github, "files", files)
    assert home.fetch_github() == "" and home.fetch_github() == ""
    assert asked == [[77]]  # only the PR main's history cannot show, and only once
    v = home.view(NOW)
    extra = [p for p in v.prs if p.source == "github"]
    assert (
        [p.pr for p in extra] == [77]
        and extra[0].strict
        and extra[0].kind == "research"
    )
    assert v.github_problem == "" and sum(w["total"] for w in v.pr_weeks) == len(
        [p for p in v.prs if p.at.date() >= v.pr_weeks[-1]["week"]]
    )
    assert "GitHub 的列表没读到" not in page.fragment(v, page.Links())
    v.github_problem = "断网"
    assert "GitHub 的列表没读到（断网）" in page.fragment(v, page.Links())


def test_when_github_cannot_be_read_the_page_says_what_it_leaves_out(home, monkeypatch):
    def boom(*a, **k):
        raise FileNotFoundError

    monkeypatch.setattr(
        state.github,
        "subprocess",
        SimpleNamespace(run=boom, TimeoutExpired=subprocess.TimeoutExpired),
    )
    assert state.github.read(home.src.repo) == ([], "找不到 gh")
    assert home.fetch_github() == "找不到 gh"
    text = page.fragment(home.view(NOW), page.Links())
    assert "GitHub 的列表没读到" in text and "数会偏少" in text


def test_gh_is_found_from_a_service_that_has_no_homebrew_on_its_path(
    tmp_path, monkeypatch
):
    """The live page runs under launchd: for weeks it said gh was not installed and left 35 merged PRs out (G277)."""
    gh = tmp_path / "gh"
    gh.write_text("#!/bin/sh\n")
    monkeypatch.setattr(state.github.shutil, "which", lambda name: None)
    monkeypatch.setattr(state.github, "PLACES", (str(tmp_path / "none"), str(gh)))
    assert state.github.program() == str(gh)
    monkeypatch.setattr(state.github, "PLACES", ())
    assert state.github.program() == "gh"  # then the call itself says 找不到 gh


def test_the_files_of_prs_are_read_in_batches_and_a_broken_answer_is_said(
    tmp_path, monkeypatch
):
    calls = []

    def ask(repo, args, timeout):
        query = args[-1]
        numbers = [int(n) for n in re.findall(r"pullRequest\(number: (\d+)\)", query)]
        calls.append(len(numbers))
        nodes = {f"p{n}": {"files": {"nodes": [{"path": f"{n}.py"}]}} for n in numbers}
        if 999 in numbers:
            nodes["p999"] = None
        return {"data": {"repository": nodes}}, ""

    monkeypatch.setattr(state.github, "_ask", ask)
    got, why = state.github.files(tmp_path, list(range(1, 51)))
    assert why == "" and calls == [40, 10] and got[50] == [{"path": "50.py"}]
    assert state.github.files(tmp_path, [999]) == ({}, "gh 的输出读不出来")
    assert state.github.files(tmp_path, []) == ({}, "")


def test_a_notes_file_nobody_has_written_is_not_a_fault(home):
    v = home.view(NOW)
    row = next(s for s in v.sources if s.name == "讨论记录文件")
    assert v.notes_problem == "missing"
    assert row.problem == "" and row.as_of == "还没有人写过"


# ------------------------------------------------------------------ the smaller points
def test_the_done_list_says_which_passed_cards_it_holds(home):
    v = home.view(NOW)
    rows = [r for r in v.rows if r.bucket == "done"]
    text = page._card_means("done", rows, len(rows))
    assert "通过的卡不在这里" in text and "检验过了线" not in text
    passed = pipeline.Row(
        "IDEA-999",
        "x",
        "",
        "unvalidated",
        trials=[pipeline.Trial("s", "PASS", "2026-12-01", 1)],
    )
    assert "IDEA-999" in page._card_means("done", rows + [passed], len(rows) + 1)


def test_a_rule_without_a_program_check_is_marked():
    block = charter.Block(
        "TR-4", "x", source="D17", check="**no check**".replace("**", "")
    )
    assert page._check_zh(block) == '<span class="warn">没有</span>'
    assert (
        page._check_zh(charter.Block("TR-1", "x", source="s", check="check: `a check`"))
        == "有"
    )
    assert page._check_zh(charter.Block("X-1", "x")) == ""


def test_a_pr_for_another_card_that_edited_this_one_says_so(home):
    commit(
        home.src.repo,
        {pipeline.IDEAS: IDEAS.replace("Mechanism 201.", "Mechanism 201 edited.")},
        "RF-TEAM G5: IDEA-202 card, EDA plan (#9)",
    )
    th = home.thread(home.view(NOW), "IDEA-201")
    made = [e for _, e in th["entries"] if e.what == "pr" and "IDEA-202" in e.source]
    # it changed nothing about this card: counted in one line, its title in the fold for researchers (G284)
    assert made and all(e.tidy for e in made)
    text = topic_of(home, home.view(NOW), "201")
    assert "次整理（不影响结论）" in text
    assert text.index("出处（给研究员看）") < text.index("RF-TEAM G5: IDEA-202 card")


# ------------------------------------------------------------------ G198 follow-up: written marks, unrecorded runs
def _told(row, **extra):
    return {row.id: {"zh": "x", "of": pipeline.fingerprint(row.reason), **extra}}


def test_a_written_mark_wins_over_the_text_and_goes_stale_with_the_record():
    files = {**FILES}
    files[pipeline.IDEAS] = files[pipeline.IDEAS].replace(
        "**closed at triage, no trial** · blocked by: none (power)",
        "**closed at triage, no trial: pass probability about 0.04** · blocked by: none",
    )
    row = rebuilt(files)["204"]
    assert row.old_rule == "stopped"  # the text alone says it was stopped by the chance
    told = _told(row, rule="mentions", why="it failed on the evidence")
    marked = rebuilt(files, told=told)["204"]
    assert (
        marked.old_rule == "mentions" and marked.rule_why == "it failed on the evidence"
    )
    shown = page._why(marked)
    assert "提到的事前通过率已经作废" in shown and "停过" not in shown
    assert 'title="it failed on the evidence"' in shown
    stale = {"IDEA-204": {**told["IDEA-204"], "of": "0000000000"}}
    assert (
        rebuilt(files, told=stale)["204"].old_rule == "stopped"
    )  # the record changed: the written mark is dropped


def test_a_card_whose_text_has_no_number_can_still_be_marked():
    files = {**FILES}
    files[pipeline.IDEAS] = files[pipeline.IDEAS].replace(
        "**closed at triage, no trial** · blocked by: none (power)",
        "**closed at triage, no trial: the detection depends on the rule** · blocked by: none",
    )
    row = rebuilt(files)["204"]
    assert row.old_rule == ""
    marked = rebuilt(files, told=_told(row, rule="mentions", why="w"))["204"]
    assert marked.old_rule == "mentions"


def test_the_card_reasons_file_is_checked_for_its_marks():
    ok = "IDEA-1:\n  zh: a\n  of: b\n  rule: mentions\n  why: because\n"
    assert charter.reason_problems(ok) == []
    assert charter.reason_problems(ok.replace("because", "''"))
    assert charter.reason_problems(ok.replace("mentions", "gone"))
    assert charter.reason_problems("IDEA-1:\n  zh: a\n  of: b\n  why: orphan\n")
    assert (
        charter.reason_problems("IDEA-1:\n  zh: a\n  of: b\n  how: 主要因为股票拿得少\n") == []
    )
    assert charter.reason_problems(f"IDEA-1:\n  zh: a\n  of: b\n  how: {'长' * 15}\n")
    assert charter.reason_problems("IDEA-1:\n  zh: a\n")
    assert charter.reason_problems("IDEA-1: [unclosed")


def test_a_chinese_reason_must_sum_up_the_present_record():
    """IDEA-090 closed on 12-22 with a new English reason; its Chinese line still pointed at the old one (G265)."""

    def row(reason="closed, a tie", bucket="done", source="探索分析"):
        r = pipeline.Row("IDEA-1", "x", "", "")
        r.bucket, r.reason, r.reason_from = bucket, reason, source
        return r

    right = pipeline.fingerprint("closed, a tie")
    told = {"IDEA-1": {"zh": "打平", "of": right}}
    assert charter.unmatched_reasons([row()], told) == []
    (missing,) = charter.unmatched_reasons([row()], {})
    assert "no Chinese reason" in missing and right in missing
    (old,) = charter.unmatched_reasons([row("closed, worse")], told)
    assert "changed" in old and pipeline.fingerprint("closed, worse") in old
    # a method card, a run in the shared database, and a reason the page writes in Chinese itself need no line
    for r in (row(bucket="method"), row(source="账本"), row("「预检」 拦下，clear 以后再跑")):
        assert charter.unmatched_reasons([r], {}) == []


def test_a_failed_run_without_a_screen_line_names_the_ledger_as_its_source():
    run = {
        "signal_id": "sig_208",
        "verdict": "FAIL",
        "at": datetime.fromisoformat("2026-12-16T10:00:00+08:00"),
        "id": 1,
        "trial": True,
        "ideas": ["IDEA-208"],
    }
    assert rebuilt(dict(FILES), ledger=[run])["208"].reason_from == "账本"
    with_line = with_card_line(FILES, "208", "*screen:* 2026-12-16 FAIL, t 0.3")
    assert rebuilt(with_line, ledger=[run])["208"].reason_from == "卡片的筛选记录"


def test_the_real_marks_are_the_known_cards_with_a_reason_each():
    text = (Path(state.PACKAGE_ROOT) / state.CARD_REASONS_ZH).read_text(
        encoding="utf-8"
    )
    assert charter.reason_problems(text) == []
    data = yaml.safe_load(text)
    marked = {k: v["rule"] for k, v in data.items() if v.get("rule")}
    # G280 (2026-12-23): 076, 084, 087, 088 no longer mention the abolished line, so they carry no mark
    # and 083 only mentions it: the evidence (in 50 of 94 funds high yield is the defensive side) carries its close
    # G279 (2026-12-24): 058, 061, 065, 075 and 100 were decided again on their evidence, so they lost the mark too
    stopped = {f"IDEA-{n}" for n in ("057", "066")}
    mentions = {f"IDEA-{n}" for n in ("059", "083")}
    assert marked == {
        **dict.fromkeys(stopped, "stopped"),
        **dict.fromkeys(mentions, "mentions"),
    }
    assert all(data[k]["why"].strip() for k in marked)


def _late_db(path):
    """A ledger with the G200 columns: a late look (ran 12-03, written 12-21) and a late book trial (ran 12-16)."""
    con = sqlite3.connect(path)
    con.execute(
        "CREATE TABLE signal_ledger (id INTEGER, signal_id, family, spec_hash, verdict, idea_ids, created_at, ran_at)"
    )
    con.execute(
        "CREATE TABLE experiment_ledger (id INTEGER, run_id, family, verdict, idea_ids, created_at, ran_at, recorded_late)"
    )
    con.execute(
        "CREATE TABLE strategy_pool (id INTEGER, strategy_id, state, latest_run_id, latest_verdict, "
        "state_history_json, registered_at, updated_at)"
    )
    con.execute(
        "INSERT INTO signal_ledger VALUES (1,'eda:IDEA-205:P7-3','f','log:a','EDA_LOOK','IDEA-205',"
        "'2026-12-21 06:00:00','2026-12-03T14:36:00+08:00')"
    )
    con.execute(
        "INSERT INTO experiment_ledger VALUES (1,'late:G144:R1','f','NOT_PROMOTED','IDEA-209',"
        "'2026-12-21 06:00:00','2026-12-16T11:21:52+08:00',1)"
    )
    con.execute(
        "INSERT INTO experiment_ledger VALUES (2,'real_run','f','REVISE','IDEA-209','2026-11-07 02:00:00',NULL,0)"
    )
    con.commit()
    con.close()


def test_late_rows_are_read_from_both_ledgers_and_dated_by_the_run(tmp_path):
    from alpha_research.research_pack.home import records

    db = tmp_path / "late.db"
    _late_db(db)
    ledger, _ = records.read(db)
    by = {r["signal_id"]: r for r in ledger}
    assert set(by) == {
        "eda:IDEA-205:P7-3",
        "late:G144:R1",
    }  # the ordinary experiment_ledger row is not read
    assert (
        by["eda:IDEA-205:P7-3"]["look"]
        and by["eda:IDEA-205:P7-3"]["at"].date().isoformat() == "2026-12-03"
    )
    book = by["late:G144:R1"]
    assert (
        book["trial"]
        and book["at"].date().isoformat() == "2026-12-16"
        and book["ideas"] == ["IDEA-209"]
    )


def test_an_old_database_without_the_late_columns_still_reads(tmp_path):
    from alpha_research.research_pack.home import records

    db = tmp_path / "old.db"
    make_db(db, LEDGER)
    ledger, _ = records.read(db)
    assert len(ledger) == 3 and not any(r.get("late") for r in ledger)


def test_a_book_trial_is_named_after_its_own_ledger_and_its_verdict_is_in_chinese(
    home, tmp_path
):
    """experiment_ledger rows number apart from signal_ledger's: the thread must not send the owner to the wrong row."""
    db = tmp_path / "late2.db"
    _late_db(db)
    con = sqlite3.connect(db)
    con.execute("UPDATE experiment_ledger SET idea_ids = 'IDEA-205' WHERE id = 1")
    con.commit()
    con.close()
    home.db = db
    th = home.thread(home.view(NOW), "IDEA-205")
    ledger = [
        e for _, e in th["entries"] if e.what == "ledger" and "late:G144:R1" in e.source
    ]
    assert len(ledger) == 1
    assert "策略试验账本第 1 行，家族 f" in ledger[0].source
    assert "不达标" in ledger[0].title and "NOT_PROMOTED" not in ledger[0].title


# ------------------------------------------------------------------ the strategy gallery (G213)
def saved_screen(data, signal_id="sig_209", spec="h3", days=300):
    """A screen's saved files as the screen writes them: the eval and the two portfolio stages."""
    import numpy as np
    import pandas as pd

    folder = data / "signal_runs" / signal_id / spec
    (folder / "stages/05_portfolio").mkdir(parents=True)
    idx = pd.bdate_range("2010-01-04", periods=days)
    up = pd.DataFrame({"gross": 0.001, "net": 0.0008, "turnover": 0.0}, index=idx)
    flat = pd.DataFrame(
        {
            "gross": 0.0,
            "net": np.where(np.arange(days) % 2, 0.001, -0.001),
            "turnover": 0.0,
        },
        index=idx,
    )
    up.to_parquet(folder / "stages/05_portfolio/portfolio_signal.parquet")
    flat.to_parquet(folder / "stages/05_portfolio/portfolio_equal_weight.parquet")
    (folder / "signal_eval.json").write_text(
        json.dumps({"portfolios": {"signal": {"net": {"sharpe": 1.23}}}})
    )
    return idx


@pytest.fixture
def gallery_home(home, tmp_path):
    data = tmp_path / "data"
    saved_screen(data)
    return state.Home(home.src.repo, home.db, ref="main", data=data)


def test_a_card_cover_is_the_saved_curve_of_its_recorded_run(gallery_home):
    v = gallery_home.view(NOW)
    c = v.covers["IDEA-209"]
    assert (c.run, c.kind, c.verdict, c.sharpe) == (
        "sig_209@h3",
        "screen",
        "PASS",
        1.23,
    )
    assert c.curve[-1][1] == pytest.approx(
        1.0008**300, abs=1e-5
    )  # growth read off the saved net series
    assert c.max_dd == 0.0 and c.bench and not c.problem
    # IDEA-208 has a run in the ledger but no saved files: the card says so, no curve is made up
    miss = v.covers["IDEA-208"]
    assert not miss.curve and miss.problem.startswith("曲线文件缺失")
    assert "IDEA-205" not in v.covers  # an EDA look is not a run


def test_a_reason_that_quotes_a_replay_says_which_months_it_covers(gallery_home):
    """IDEA-070: its card gave 0.04 where the basket and the combination page, over other months, gave 0.07 and 0.06.
    The months come from the replay's own record; a reason that quotes no replay gets no such line.
    """
    native = gallery_home.data / "signal_runs/sig_209/h3/stages/05b_native"
    native.mkdir(parents=True)
    windows = {
        "signal": ["2001-03-01", "2025-08-29"],
        "top_25": ["2001-02-09", "2025-09-30"],
    }
    (native / "native.json").write_text(
        json.dumps({k: {"window": w} for k, w in windows.items()})
    )
    of = pipeline.fingerprint(by_id(gallery_home.view(NOW))["209"].reason)

    def told(zh, n):
        rel = "alpha_research/research/card_reasons_zh.yaml"
        commit(
            gallery_home.src.repo,
            {rel: f"IDEA-209:\n  zh: {zh}\n  of: '{of}'\n"},
            f"IDEA-209: reason (#{n})",
        )
        v = gallery_home.view(NOW)
        return by_id(v)["209"], topic_of(gallery_home, v, "209")

    row, text = told("逐笔回放更弱，超过现金的夏普只有 0.04。", 12)
    assert row.replay == ("2001-02", "2025-09")
    assert "逐股回放的数字算的是 2001-02 到 2025-09。" in text
    row, text = told("检验过了线。", 13)
    assert row.replay == ("", "") and "逐股回放的数字算的是" not in text


@pytest.mark.parametrize(
    "recommended, decided, under",
    [("spec", "close", "decision"), ("close", "close", "eda"), ("close", "", "eda")],
)
def test_a_reason_stands_under_the_decision_it_explains(recommended, decided, under):
    """IDEA-100: the exploration said go, the lead closed; the reason of the close stood under the go (G284)."""
    entries = [
        threads.Entry("2026-12-19", "summary", w, w) for w in ("eda", "decision")
    ]
    eda = SimpleNamespace(recommendation=recommended, decision=decided)
    row = SimpleNamespace(
        reason_from="探索分析", reason_zh="关闭。", edas=[eda], bucket="done"
    )
    threads._tell(row, entries)
    assert [e.what for e in entries if e.lines] == [under]


@pytest.mark.parametrize(
    "recommended, said",
    [
        # IDEA-075: "建议去做检验" had "关闭，设定写了没有跑" under it
        ("spec", "关闭，设定写了没有跑。"),
        # IDEA-076: what was found on 22 December stood under 7 December
        ("close", "关闭。2026-12-22 看过一次收益：没有效果。"),
    ],
)
def test_a_reason_does_not_stand_under_an_event_it_does_not_fit(recommended, said):
    entries = [threads.Entry("2026-12-07", "summary", "eda", "探索做完")]
    eda = SimpleNamespace(recommendation=recommended, decision="")
    row = SimpleNamespace(reason_from="探索分析", reason_zh=said, edas=[eda], bucket="done")
    threads._tell(row, entries)
    assert not entries[0].lines


def test_a_days_events_stand_in_the_order_they_happened():
    """From new to old: the owner's word, the lead's decision, then the exploration it was made on (G284)."""
    day = "2026-12-12"
    entries = [threads.Entry(day, "summary", w, w) for w in ("eda", "decision", "pick")]
    entries.append(threads.Entry(day + " 23:59", "record", "ledger", "ledger"))
    entries.sort(key=threads.order, reverse=True)
    assert [e.what for e in entries] == ["pick", "decision", "eda", "ledger"]


def test_a_parked_cards_reason_does_not_repeat_its_verdict():
    said = pipeline.after_verdict("主管决定：暂存", "暂存。没有安排正式检验。")
    assert said == "没有安排正式检验。"


def test_a_new_card_reaches_the_page_by_itself(home, tmp_path):
    """The owner's rule (G277, DX188): the card, its exploration and its test are committed, and nobody touches the page."""
    import re
    from urllib.parse import quote

    data, kept = tmp_path / "data", tmp_path / "reports"
    kept.mkdir()
    repo = home.src.repo
    app = server.App(
        state.Home(repo, home.db, ref="main", data=data, reports_dir=kept), data, kept
    )

    def tile():
        text = app.get("/")[2].decode()
        return re.search(
            r'<div class="rh-sc[^>]*data-q="IDEA-210 .*?(?=<div class="rh-sc[" ]|<p class="rh-read)',
            text,
            re.S,
        )[0]

    # 1. the card and its Chinese line
    zh = f"IDEA-210:\n  zh: 新来的\n  of: '{charter.slug_hash('card-210')}'\n"
    commit(
        repo,
        {
            pipeline.IDEAS: IDEAS + "\n" + card("210"),
            charter.CARDS_ZH: FILES[charter.CARDS_ZH] + zh,
        },
        "IDEA-210: the card (#9)",
    )
    got = tile()
    assert "新来的" in got and "还只是想法" in got and 'data-rank="5"' in got

    # 2. the plan of its exploration
    folder = "knowledge/studies/2026-12-10_eda_210"
    plan = eda_files("210", "", "", run=False)
    del plan[f"{folder}/page.html"]
    commit(repo, plan, "RF-TEAM G9: IDEA-210 EDA plan (#10)")
    assert "正在做探索" in tile()

    # 3. the exploration: its page's first figure is the cover, on the card's own page too
    name = f"{folder}/2026-12-10_IDEA-210_新来的_数据探索.html"
    drawing = (
        '<p class="cap">图 1 每月多少（蓝线）</p><div id="a"></div><script>Plotly.newPlot("a", '
        '[{"type":"scatter","x":["2010-01-29","2010-02-26","2010-03-31"],"y":[1,3,2]}], {})</script>'
    )
    commit(
        repo,
        {
            name: drawing,
            f"{folder}/eda.md": EDA.format(rec="screen", reason="r", lead="pending"),
            f"{folder}/eda.ipynb": "{}",
        },
        "RF-TEAM G9: IDEA-210 EDA (#11)",
    )
    got = tile()
    assert "探索图，不是检验结果" in got and "<polyline" in got and 'data-rank="4"' in got
    words = re.sub(
        r"<[^>]+>", "", got
    )  # a date is set in a span of its own, so the words are read without tags
    assert "还没做过正式检验 · 最近 2026-12-18" in words and quote(name) in got
    assert (
        "建议screen" not in got
    )  # a decision word never reaches the page in English (G284)
    own = app.get("/topic/IDEA-210")[2].decode()
    assert "图 1 每月多少" in own and "没有回测曲线" in own and "eda.ipynb" in own

    # 4. the recorded test: the saved curve takes the figure's place, with the result and the backtest page
    saved_screen(data, "sig_210", "h9")
    con = sqlite3.connect(home.db)
    row = (4, "sig_210", "f", "h9", "FAIL", "IDEA-210", "2026-12-18 03:00:00")
    con.execute("INSERT INTO signal_ledger VALUES (?,?,?,?,?,?,?)", row)
    con.commit()
    con.close()
    spec = "alpha_research/research/signals/sig_210"
    back = f"{spec}/2026-12-18_IDEA-210_新来的_回测.html"
    commit(
        repo,
        {
            f"{spec}/signal.yaml": "signal_id: sig_210\nidea_ids: [IDEA-210]\n",
            f"{spec}/report.md": "# report\n",
            back: "<p>back</p>",
        },
        "RF-TEAM G9: IDEA-210 screen (#12)",
    )
    got = tile()
    assert 'data-curve="1"' in got and "探索图" not in got and "没通过" in got
    assert quote(back) in got and quote(name) in got


def test_an_unreadable_page_is_named_and_the_card_keeps_its_words(home):
    folder = "knowledge/studies/2026-12-10_eda_205"
    commit(home.src.repo, {f"{folder}/eda.ipynb": "not a notebook"}, "break it (#3)")
    v = home.view(NOW)
    assert "IDEA-205" not in v.figures and "eda.ipynb" in v.figures_problem
    assert any(v.figures_problem == s.problem for s in v.sources)


def saved_condition(data, k, de_levered, bills=True):
    """A condition test's saved files: both books, the recorded volatility match and the bill rate the run used."""
    import pandas as pd

    folder = data / "signal_runs/cond_x/h9"
    for stage in ("01_data", "05_portfolio"):
        (folder / "stages" / stage).mkdir(parents=True)
    idx = pd.bdate_range("2010-01-04", periods=40)
    for name, step in (("gated", 0.0004), ("ungated", 0.0010)):
        pd.DataFrame({"value": step}, index=idx).to_parquet(
            folder / f"stages/05_portfolio/returns_{name}.parquet"
        )
    if bills:  # published every other session, 5.04% a year: 0.0002 a session
        pd.DataFrame({"DTB3": 5.04}, index=idx[::2]).to_parquet(
            folder / "stages/01_data/fred.value.parquet"
        )
    (folder / "condition_eval.json").write_text(
        json.dumps({"vol_match": {"k": k, "de_levered": de_levered}})
    )
    return {
        "run": "cond_x@h9",
        "signal_id": "cond_x",
        "spec_hash": "h9",
        "verdict": "FAIL",
        "at": idx[-1],
    }


@pytest.mark.parametrize(
    "k, de_levered, want, words",
    [
        # half in the ungated book, half in bills: 0.5 x 0.0010 + 0.5 x 0.0002, not 0.5 x 0.0010 alone
        (0.5, "ungated", 0.0006, "国库券利率计息"),
        # the gated book was the riskier one: the other is lifted to it with borrowed money
        (0.5, "gated", 0.0018, "借钱"),
        (1.0, None, 0.0010, "调到同样波动"),
    ],
)
def test_a_condition_cover_draws_the_pair_the_test_compared(
    tmp_path, k, de_levered, want, words
):
    """G233: leaving out the interest on idle money put IDEA-086's grey line 20 log points too low."""
    run = saved_condition(tmp_path, k, de_levered)
    c = curves.Reader(tmp_path).signal_run(run, "IDEA-9")
    assert not c.problem and len(c.bench_daily) == 40
    assert c.bench_daily.to_numpy() == pytest.approx([want] * 40)
    assert words in c.note
    # drawn above the bill rate the run itself saved (0.0002 a session)
    assert c.same_vol and c.curve[-1][1] == pytest.approx(1.0002**40, abs=1e-5)


def test_a_cover_draws_both_lines_at_the_same_volatility(tmp_path):
    """G275: 14 of 24 covers compared two books at different volatility, up to 3.5 times apart (DX160, DX162)."""
    import numpy as np
    import pandas as pd

    folder = tmp_path / "signal_runs/s/h"
    (folder / "stages/05_portfolio").mkdir(parents=True)
    idx = pd.bdate_range("2010-01-04", periods=500)
    for name, size in (("signal", 0.002), ("equal_weight", 0.007)):  # same mean return
        pd.DataFrame(
            {"net": 0.0002 + size * np.where(np.arange(500) % 2, 1, -1)}, index=idx
        ).to_parquet(folder / f"stages/05_portfolio/portfolio_{name}.parquet")
    (folder / "signal_eval.json").write_text("{}")
    run = {
        "run": "s@h",
        "signal_id": "s",
        "spec_hash": "h",
        "verdict": "PASS",
        "at": idx[-1],
    }
    c = curves.Reader(tmp_path).signal_run(run, "IDEA-9")
    assert c.same_vol and c.mult == pytest.approx(3.5 * c.bench_mult)
    assert float((c.daily * c.mult).std()) * 252**0.5 == pytest.approx(0.10)
    assert c.drawn_sharpe == pytest.approx(
        3.5 * c.bench_sharpe
    )  # same return, less risk
    assert c.curve[-1][1] > c.bench[-1][1] and c.drawn_dd < 0


def test_a_cover_starts_on_the_first_day_with_a_position(tmp_path):
    """G277: IDEA-017 saved ten years before its first trade; in the 10% they lifted every later year above it."""
    import numpy as np
    import pandas as pd

    folder = tmp_path / "signal_runs/s/h"
    (folder / "stages/05_portfolio").mkdir(parents=True)
    idx = pd.bdate_range("2010-01-04", periods=800)
    r = 0.0002 + 0.005 * np.where(np.arange(800) % 2, 1, -1)
    book = np.where(np.arange(800) < 300, 0.0, r)
    for name, net in (("signal", book), ("equal_weight", r)):
        pd.DataFrame({"net": net}, index=idx).to_parquet(
            folder / f"stages/05_portfolio/portfolio_{name}.parquet"
        )
    (folder / "signal_eval.json").write_text("{}")
    run = {
        "run": "s@h",
        "signal_id": "s",
        "spec_hash": "h",
        "verdict": "PASS",
        "at": idx[-1],
    }
    c = curves.Reader(tmp_path).signal_run(run, "IDEA-9")
    assert c.traded_from == c.span[0] == f"{idx[300]:%Y-%m-%d}"
    assert len(c.daily) == len(c.bench_daily) == 500
    assert c.mult == pytest.approx(c.bench_mult)  # the same book from there on
    assert float((c.daily * c.mult).std()) * 252**0.5 == pytest.approx(0.10)


@pytest.mark.parametrize("recorded, drawn", [(None, True), (2.0, False)])
def test_a_review_draws_the_mix_it_compared_with_only_when_the_record_agrees(
    tmp_path, recorded, drawn
):
    """The pool's card stood alone on its cover: its review saved the numbers of 60/40 and no line."""
    import numpy as np
    import pandas as pd

    folder = tmp_path / "backtest_runs/r1"
    (folder / "stages/01_data").mkdir(parents=True)
    idx = pd.bdate_range("2010-01-04", periods=600)
    rng = np.random.default_rng(5)
    r = pd.DataFrame(rng.normal(0.0004, 0.008, (600, 2)), idx, ["SPY", "IEF"])
    r.iloc[0] = 0.0
    (100 * (1 + r).cumprod()).to_parquet(folder / "stages/01_data/prices.parquet")
    rf = pd.DataFrame({"rf": 0.0001}, index=idx)
    rf.to_parquet(folder / "stages/01_data/rf_daily.parquet")
    mix = r @ [0.6, 0.4]
    sharpe = float((mix - 0.0001).mean() / mix.std() * 252**0.5)
    told = {"sharpe": recorded or sharpe, "vol": float(mix.std() * 252**0.5)}
    (folder / "benchmark_portfolio.json").write_text(
        json.dumps(
            {
                "mix": {"SPY": 0.6, "IEF": 0.4},
                "window": ["2010-01-04", "2030-01-01"],
                "streams": {"mix_raw": told},
            }
        )
    )
    (folder / "metrics.json").write_text('{"sharpe_ratio": 0.5, "max_drawdown": -0.1}')
    eq = (1 + pd.Series(rng.normal(0.0004, 0.004, 600), idx)).cumprod()
    pd.DataFrame({"date": idx, "portfolio_value": eq.to_numpy()}).to_parquet(
        folder / "equity_curve.parquet"
    )
    run = {"run": "r1", "verdict": "PASS", "at": idx[-1]}
    c = curves.Reader(tmp_path).review_run(run, "IDEA-9")
    assert not c.problem and bool(c.bench) == drawn
    assert (c.bench_model == "M-001") == drawn
    assert c.told == ("" if drawn else "对照 2.00（60/40，评审记录的数）")
    assert f"{told['sharpe']:.2f}" in c.note


def test_a_condition_cover_without_its_saved_bill_rate_says_so(tmp_path):
    run = saved_condition(tmp_path, 0.5, "ungated", bills=False)
    c = curves.Reader(tmp_path).signal_run(run, "IDEA-9")
    assert c.problem.startswith("曲线文件缺失") and not c.curve


def test_the_gallery_draws_one_scale_and_says_why_a_card_has_no_curve(gallery_home):
    v = gallery_home.view(NOW)
    text = page.fragment(v, page.Links())
    gal = text[text.index('<div class="rh-gal"') :]
    cards = gal.split('<div class="rh-sc')[1:]
    assert (
        sum(1 for x in cards if "<svg" in x) == 1 and "IDEA-209" in cards[0]
    )  # the pass first
    assert 'data-curve="1"' in cards[0] and "达标" in cards[0] and "1.23" in cards[0]
    assert "通过" not in cards[0]  # a cleared test is not a passed card (DX186)
    assert any("曲线文件缺失" in x and "IDEA-208" in x for x in cards)
    assert any(
        "rh-neutral" in x and "IDEA-205" in x for x in cards
    )  # stage in words, no box, no curve
    assert "试算，不是检验结果" not in gal
    v.covers["IDEA-209"].sandbox = True
    text = page.fragment(v, page.Links())
    assert "试算，不是检验结果" in text and 'class="rh-sc rh-sandbox"' in text
    assert 'id="rh-sbx" checked' in text  # one switch hides them


def test_a_run_in_the_pool_wins_then_a_review_then_a_pass():
    at = datetime(2026, 12, 1, tzinfo=SGT)
    runs = [
        {
            "table": "signal_ledger",
            "id": 1,
            "run": "s@1",
            "verdict": "PASS",
            "ideas": ["IDEA-1"],
            "at": at,
        },
        {
            "table": "experiment_ledger",
            "id": 2,
            "run": "r1",
            "verdict": "FAIL",
            "ideas": ["IDEA-1"],
            "at": at,
        },
        {
            "table": "experiment_ledger",
            "id": 3,
            "run": "r2",
            "verdict": "FAIL",
            "ideas": ["IDEA-1"],
            "at": at,
        },
        {
            "table": "signal_ledger",
            "id": 4,
            "run": "s@2",
            "verdict": "FAIL",
            "ideas": ["IDEA-2"],
            "at": at,
        },
        {
            "table": "signal_ledger",
            "id": 5,
            "run": "s@3",
            "verdict": "PASS",
            "ideas": ["IDEA-2"],
            "at": at,
        },
        {
            "table": "experiment_ledger",
            "id": 6,
            "run": "x",
            "verdict": "PASS",
            "ideas": ["IDEA-2"],
            "at": at,
            "late": 1,
        },
    ]
    assert curves.choose(runs, [{"run": "r2"}], "IDEA-1")["run"] == "r2"
    assert (
        curves.choose(runs, [], "IDEA-1")["run"] == "r2"
    )  # newest review (same time: higher id)
    assert (
        curves.choose(runs, [], "IDEA-2")["run"] == "s@3"
    )  # a screen before a late row, a pass before a fail
    assert curves.choose(runs, [], "IDEA-3") is None


def test_the_cover_draws_the_run_the_cards_report_is_about():
    """G233: IDEA-047's comparator, recorded right after the card's own gate, stood on its cover."""
    at = datetime(2026, 12, 1, tzinfo=SGT)

    def row(i, run, verdict="FAIL", minutes=0):
        return {
            "table": "signal_ledger",
            "id": i,
            "run": run,
            "verdict": verdict,
            "ideas": ["IDEA-1"],
            "at": at + timedelta(minutes=minutes),
        }

    runs = [row(1, "own@a"), row(2, "comparator@b", minutes=5)]
    last = "comparator@b"
    assert curves.choose(runs, [], "IDEA-1")["run"] == last  # no page says which
    assert curves.choose(runs, [], "IDEA-1", "own")["run"] == "own@a"
    passed = runs + [row(3, "variant@c", "PASS")]
    assert curves.choose(passed, [], "IDEA-1", "own")["run"] == "variant@c"
    assert curves.choose(runs, [{"run": last}], "IDEA-1", "own")["run"] == last


def test_the_cover_is_told_which_folder_holds_the_cards_report(
    gallery_home, monkeypatch
):
    folder = "alpha_research/research/signals/sig_209"

    def backtest(where, root):
        page = reports.Page(f"{root}/x.html", where, 0, root)
        return reports.Reports(backtest=reports.Pick(page))

    picks = {
        "IDEA-209": backtest("repo", folder),
        "IDEA-208": backtest(
            "reports", ""
        ),  # a copy in the owner's folder names no run
        "IDEA-205": reports.Reports(),
    }
    seen, real = [], curves.covers
    monkeypatch.setattr(gallery_home, "_picks", lambda *a: picks)
    monkeypatch.setattr(curves, "covers", lambda *a: seen.append(a[-1]) or real(*a))
    v = gallery_home.view(NOW)
    assert seen == [{"IDEA-209": "sig_209"}]
    assert v.covers["IDEA-209"].run == "sig_209@h3"


def test_every_class_is_prefixed_so_the_page_can_be_mounted(app):
    import re

    text = page.home(app.home.view(NOW), app.links())
    names = {n for m in re.findall(r'class="([^"]*)"', text) for n in m.split()}
    assert names and names - {"rh"} == {n for n in names if n.startswith("rh-")}
    assert re.search(r"class=[^\"]", text) is None
    css = page.CSS
    rules = re.findall(r"^([^@{}\n][^{}\n]*)\{", css, re.M)
    assert all(
        r.strip().startswith(".rh")
        or r.strip()[0].isdigit()
        or r.strip() in ("from", "to")
        for r in rules
    )
    assert (
        page.scope('<p class=read><b class="rh-x y">')
        == '<p class="rh-read"><b class="rh-x rh-y">'
    )
    chart = '<div class="book-chart"><button class="bc-on">'
    assert page.scope(chart) == chart  # it brings its own style sheet (G275)


def test_the_embed_page_has_no_title_bar_of_its_own(app):
    status, _, body = app.get("/embed")
    text = body.decode()
    assert status == 200 and 'class="rh-brand"' not in text and 'id="rh-live"' in text
    assert 'class="rh-brand"' in app.get("/")[2].decode()


def test_the_topic_page_draws_a_new_run_before_it_has_a_lineage_id(gallery_home):
    v = gallery_home.view(NOW)
    th = gallery_home.thread(v, "IDEA-209", False)
    text = page.topic(v, th, page.Links())
    # no registry id yet (G146): the cover's own curve, drawn large, and what is missing (G277); never no curve
    assert "这次运行还没登记编号" in text and "画不出来" not in text
    big = text[text.index('class="rh-cv rh-cvbig"') :]
    assert 'class="rh-ln" points="' in big[: big.index("</div>")]
    th = gallery_home.thread(v, "IDEA-205", False)
    assert "没有回测曲线" in page.topic(v, th, page.Links())


# ---- G237: a late run's saved curve, named by the lineage registry ---------------------------------------------------


def _daily(tmp_path):
    """A committed daily-return file: a book, its 60/40 line and cash, three months of business days."""
    import gzip

    import numpy as np
    import pandas as pd

    idx = pd.bdate_range("2022-01-03", periods=60)
    rng = np.random.default_rng(3)
    d = pd.DataFrame(
        {
            "book": rng.normal(0.0006, 0.004, len(idx)),
            "60/40": rng.normal(0.0003, 0.005, len(idx)),
            "cash": 0.0001,
        },
        index=idx,
    )
    path = tmp_path / "study" / "daily.csv.gz"
    path.parent.mkdir()
    with gzip.open(path, "wt") as fh:
        d.to_csv(fh)
    return d, "study/daily.csv.gz"


def _late_run(at="2026-12-15"):
    import pandas as pd

    return {
        "table": "experiment_ledger",
        "id": 1,
        "run": "late:T1",
        "verdict": "FAIL",
        "sharpe": 0.15,
        "ideas": ["IDEA-9"],
        "at": pd.Timestamp(at, tz="UTC"),
        "late": True,
        "source_ref": "PR 1 · abc · study/log.jsonl",
    }


def test_series_reads_a_column_a_difference_and_a_window(tmp_path):
    d, rel = _daily(tmp_path)
    blob = (
        lambda p: (tmp_path / p).read_bytes() if (tmp_path / p).exists() else b""
    )  # noqa: E731
    raw = curves.series(blob, f"{rel}#book")
    assert len(raw) == 60 and abs(raw.iloc[0] - d["book"].iloc[0]) < 1e-6
    excess = curves.series(blob, f"{rel}#book-cash")
    assert abs(excess.iloc[0] - (d["book"].iloc[0] - 0.0001)) < 1e-6
    assert excess.attrs["above_cash"] and not raw.attrs["above_cash"]
    # a file that holds the return above cash already: the same column, marked
    told = curves.series(blob, f"{rel}#book:excess@2022-01-10:2022-01-14")
    assert told.attrs["above_cash"] and told.equals(raw.loc[told.index])
    assert len(told) == 5
    cut = curves.series(blob, f"{rel}#60/40@2022-01-10:2022-01-14")
    assert (
        len(cut) == 5
    )  # the name '60/40' holds no '-': read whole; both window ends included
    with pytest.raises(ValueError, match="column 'nope'"):
        curves.series(blob, f"{rel}#nope")
    with pytest.raises(ValueError, match="not on main"):
        curves.series(blob, "study/gone.csv.gz#book")


def test_a_late_run_with_a_registered_curve_draws_it_raw_and_says_so(tmp_path):
    d, rel = _daily(tmp_path)
    blob = (
        lambda p: (tmp_path / p).read_bytes() if (tmp_path / p).exists() else b""
    )  # noqa: E731
    run = _late_run()
    spec = {"late:T1": f"{rel}#book", "late:T1#对照": f"{rel}#60/40"}
    c = curves.Reader(tmp_path).late_run(run, "IDEA-9", lambda p: "", spec, blob)
    assert not c.problem and c.path == rel and len(c.daily) == 60
    assert c.bench_daily is not None and len(c.curve) and len(c.bench)
    assert "没有减现金" in c.note and "同一个文件里的 60/40" in c.note
    assert (
        "超额夏普" in c.note
    )  # the recorded 0.15 is not the raw line's Sharpe, and the cover says so
    assert (
        c.max_dd is not None and c.max_dd < 0 and c.dd_read
    )  # none recorded: read off the shown series


def test_a_late_run_is_drawn_above_the_lakes_bill_rate(tmp_path):
    """A saved total return gives up the lake's bill rate (G275). No lake: as saved."""
    import pandas as pd

    d, rel = _daily(tmp_path)

    def blob(p):
        return (tmp_path / p).read_bytes()

    spec = {"late:T1": f"{rel}#book", "late:T1#对照": f"{rel}#60/40"}
    reader = curves.Reader(tmp_path / "data")
    bare = reader.late_run(_late_run(), "IDEA-9", lambda p: "", spec, blob)
    assert not bare.same_vol and bare.drawn_sharpe is None and bare.curve
    lake = tmp_path / curves.LAKE_BILLS
    lake.parent.mkdir(parents=True)
    pd.DataFrame({"date": d.index[:1], "value": [5.04]}).to_parquet(lake)
    c = reader.late_run(_late_run(), "IDEA-9", lambda p: "", spec, blob)
    net = d["book"] - 0.0002
    assert c.same_vol and c.drawn_sharpe == pytest.approx(
        net.mean() / net.std() * 252**0.5, abs=1e-3
    )


def test_a_late_run_saved_above_cash_does_not_give_up_the_bill_rate_twice(tmp_path):
    """G278: IDEA-096's file holds returns above cash; taking the bill rate off again made its Sharpe 0.38, not 0.55."""
    import pandas as pd

    d, rel = _daily(tmp_path)
    lake = tmp_path / curves.LAKE_BILLS
    lake.parent.mkdir(parents=True)
    pd.DataFrame({"date": d.index[:1], "value": [5.04]}).to_parquet(lake)

    def late(book, line):
        spec = {"late:T1": f"{rel}#{book}", "late:T1#对照": f"{rel}#{line}"}
        reader = curves.Reader(tmp_path / "data")
        return reader.late_run(
            _late_run(),
            "IDEA-9",
            lambda p: "",
            spec,
            lambda p: (tmp_path / p).read_bytes(),
        )

    c = late("book:excess", "60/40:excess")
    assert c.above_cash and c.cash is None and c.same_vol
    assert c.bench_zh == "对照：60/40"  # the mark in the registry is no part of its name
    for got, name in ((c.drawn_sharpe, "book"), (c.bench_sharpe, "60/40")):
        own = d[name].mean() / d[name].std() * 252**0.5
        assert got == pytest.approx(own, abs=1e-3), name
    assert "已经减掉现金" in c.note and "没有减现金" not in c.note
    assert "记录里的 0.15 对不上" in c.note and "超额夏普" not in c.note
    # one line above cash beside one that is not would be no comparison: nothing is drawn, and the cover says why
    for book, line in (("book:excess", "60/40"), ("book", "60/40:excess")):
        mixed = late(book, line)
        assert "another basis" in mixed.problem and not mixed.curve, (book, line)


def test_a_recorded_drawdown_is_kept_and_a_matching_sharpe_needs_no_basis_note(
    tmp_path,
):
    d, rel = _daily(tmp_path)
    blob = lambda p: (tmp_path / p).read_bytes()  # noqa: E731
    run = _late_run()
    own = float(d["book"].mean() / d["book"].std() * 252**0.5)
    run["sharpe"] = own
    log = '{"time": "2026-12-15T00:00:00+00:00", "number": {"max_dd": -0.0123}}\n'
    c = curves.Reader(tmp_path).late_run(
        run, "IDEA-9", lambda p: log, {"late:T1": f"{rel}#book"}, blob
    )
    assert c.max_dd == -0.0123 and "超额夏普" not in c.note and "原始线上读出来" not in c.note
    assert c.bench_daily is None  # no registered line to beat: none drawn


def test_a_late_run_without_a_curve_or_with_a_bad_one_says_why(tmp_path):
    d, rel = _daily(tmp_path)
    blob = (
        lambda p: (tmp_path / p).read_bytes() if (tmp_path / p).exists() else b""
    )  # noqa: E731
    reader = curves.Reader(tmp_path)
    c = reader.late_run(_late_run(), "IDEA-9", lambda p: "", {}, blob)
    assert "研究只记了数字" in c.problem and not c.curve
    c = reader.late_run(_late_run(), "IDEA-9", lambda p: "", None, None)
    assert "研究只记了数字" in c.problem
    c = reader.late_run(
        _late_run(), "IDEA-9", lambda p: "", {"late:T1": f"{rel}#nope"}, blob
    )
    assert c.problem.startswith("曲线文件缺失") and "nope" in c.problem and not c.curve


def test_covers_hands_the_registry_curves_to_the_late_run(tmp_path):
    d, rel = _daily(tmp_path)
    blob = lambda p: (tmp_path / p).read_bytes()  # noqa: E731
    got = curves.covers(
        [_late_run()],
        [],
        ["IDEA-9"],
        curves.Reader(tmp_path),
        lambda p: "",
        {"late:T1": "M-1", "late:T1#对照": "M-2"},
        {"late:T1": f"{rel}#book", "late:T1#对照": f"{rel}#60/40"},
        blob,
    )
    c = got["IDEA-9"]
    assert c.model == "M-1" and c.bench_model == "M-2" and len(c.curve) and len(c.bench)


def test_the_two_registered_late_curves_read_from_the_committed_files():
    """IDEA-095 (G138, the holdout) and IDEA-096 (G144 R5) draw their saved series; the raw drawdown is the recorded one."""
    import yaml

    root = Path(__file__).resolve().parents[2]
    reg = yaml.safe_load(
        (root / "alpha_research/research/lineage/models.yaml").read_text(
            encoding="utf-8"
        )
    )
    cf = {
        str(m["run"]): str(m["curve"]) for m in reg if m.get("run") and m.get("curve")
    }
    assert set(cf) == {"late:G138", "late:G138#对照", "late:G144:R5", "late:G144:R5#对照"}
    blob = lambda p: (root / p).read_bytes()  # noqa: E731
    holdout = curves.series(blob, cf["late:G138"])
    assert (
        holdout.index[0].date().isoformat(),
        holdout.index[-1].date().isoformat(),
    ) == ("2022-01-03", "2025-09-30")
    assert (
        round(curves._max_drawdown(holdout), 4) == -0.0963
    )  # the recorded maximum drawdown, on the raw series
    r5 = curves.series(blob, cf["late:G144:R5"])
    assert (
        round(float(r5.mean() / r5.std() * 252**0.5), 4) == 0.5453
        and round(curves._max_drawdown(r5), 4) == -0.0679
    )
    # the ladder study saved its books less the bill rate, so the recorded 0.5453 is above cash; the holdout did not
    assert r5.attrs["above_cash"] and not holdout.attrs["above_cash"]
    assert curves.series(blob, cf["late:G144:R5#对照"]).attrs["above_cash"]
    assert not curves.series(blob, cf["late:G138#对照"]).attrs["above_cash"]
    assert len(curves.series(blob, cf["late:G138#对照"])) == len(holdout)


# ---- G277, second part: what the page check of 2026-12-23 found ------------------------------------------------------
SIG = "alpha_research/research/signals"


def ledger_row(n, verdict="PASS", day="2026-12-16", signal=None, rid=1):
    return {
        "signal_id": signal or f"sig_{n}",
        "verdict": verdict,
        "at": datetime.fromisoformat(f"{day}T10:00:00+08:00"),
        "id": rid,
        "trial": True,
        "look": False,
        "family": "f",
        "ideas": [f"IDEA-{n}"],
    }


def words(html_text):
    """What a reader sees: the text without tags."""
    return re.sub(r"<[^>]+>", "", html_text)


def tile(v, n, links=None):
    """One card's tile in the gallery."""
    links = links or page.Links(picks=v.picks)
    row = by_id(v)[n]
    return page._tile_of(
        row,
        v.covers.get(row.id),
        v.figures.get(row.id),
        links,
        page.owner_cards(v),
        {},
        0.5,
        2,
        v=v,
    )


def topic_of(home, v, n):
    th = home.thread(v, f"IDEA-{n}", False)
    return page.topic(v, th, page.Links(picks=v.picks))


def test_a_card_closed_at_triage_is_over_whatever_its_first_bold_word_says():
    """cards-1: IDEA-014 and 015 stood under 等条件 with a close on the same line."""
    shut = "**waiting on dataset** · blocked by: dataset: x · the calendar is all there is. Closed at triage, no trial."
    ideas = "# Ideas\n\n" + card("201", shut)
    row = rebuilt({pipeline.IDEAS: ideas})["201"]
    assert (row.bucket, row.verdict) == ("done", "初筛时关闭")
    assert "the calendar is all there is" in row.reason
    waits = shut.replace("no trial.", "no trial, until the data is here.")
    row = rebuilt({pipeline.IDEAS: "# Ideas\n\n" + card("201", waits)})["201"]
    assert row.bucket == "held"


def test_a_narrowed_card_nobody_works_on_has_stopped():
    """cards-3: 在做 needs a running goal or a spec that waits for its run."""
    narrow = eda_files("205", "narrow", "r", "narrow (lead, 2026-12-18): one use left")
    files = {**FILES, **narrow}
    row = rebuilt(files)["205"]
    assert (row.bucket, page.card_state(row)) == ("held", "stop")
    spec = {f"{SIG}/sig_205/signal.yaml": "signal_id: sig_205\nidea_ids: [IDEA-205]\n"}
    assert rebuilt({**files, **spec})["205"].bucket == "active"
    running = pipeline.build(
        files, [], [], [], {}, NOW.date(), {"IDEA-205": ["G9"]}, None
    )
    assert next(r for r in running if r.id == "IDEA-205").bucket == "active"


def test_a_reason_is_read_to_the_end_of_its_paragraph():
    """cards-4 and cards-7: a wrapped reason was cut after its first line."""
    long = "the first line of the reason\nruns on to a second line\nand a third."
    row = rebuilt({**FILES, **eda_files("205", "close", long)})["205"]
    assert row.reason.endswith("runs on to a second line and a third.")
    decided = eda_files("205", "close", "r", f"narrow (lead, 2026-12-18): {long}")
    row = rebuilt({**FILES, **decided})["205"]
    assert "and a third." in row.reason and "Recommendation" not in row.reason

    from alpha_research.lead import deliverables

    got = deliverables.conclusion(
        EDA.format(rec="close", reason=long, lead="close (lead, 2026-12-18): x")
    )
    assert got["reason"] == " ".join(long.split())
    assert (got["concluded"], got["lead_decision"]) == ("2026-12-18", "close")


def test_the_newest_close_is_the_reason_and_the_chinese_must_follow_it():
    """cards-6: IDEA-067 showed the English of an older record beside the Chinese of the newest decision."""
    files = with_card_line(
        FILES,
        "206",
        "*closed:* 2026-12-19 (lead): closed, counted as a FAIL. The one complete test left nothing over the market.",
    )
    row = rebuilt(files)["206"]
    assert "left nothing over the market" in row.reason
    assert row.reason_from == "卡片（主管的决定）"
    older = rebuilt(FILES)["206"].reason
    told = {
        "IDEA-206": {"zh": "旧的那句。", "of": pipeline.fingerprint(older)},
    }
    row = rebuilt(files, told=told)["206"]
    assert (row.reason_zh, row.zh_gap) == ("", "旧")
    told["IDEA-206"]["of"] = pipeline.fingerprint(row.reason)
    assert rebuilt(files, told=told)["206"].reason_zh == "旧的那句。"


def test_a_card_closed_without_an_eda_gives_the_leads_reason():
    """G279: IDEA-107 was closed on 2026-12-23 and still showed its triage line, which had put it in the queue."""
    line = (
        "not selected; it joins the queue · blocked by: none"
        " · 2026-12-23 (lead): close. One more switch on how much stock to hold, and nobody who must trade is named."
    )
    shut = card("201", line, status="graveyard")
    row = rebuilt({pipeline.IDEAS: "# Ideas\n\n" + shut})["201"]
    assert (row.bucket, row.verdict) == ("done", "已关闭")
    assert "nobody who must trade is named" in row.reason
    assert "joins the queue" not in row.reason
    assert row.reason_from == "卡片（主管的决定）"


def test_a_card_whose_reason_waits_for_the_owner_says_so(home):
    """cards-9: IDEA-096 stood under 在做 while its own reason waited for the owner."""
    lead = "narrow (lead, 2026-12-18): no further rung until the owner settles two definitions."
    commit(home.src.repo, eda_files("205", "spec", "r", lead), "IDEA-205: narrow (#3)")
    v = home.view(NOW)
    row = by_id(v)["205"]
    assert row.owner_waits and page.card_state(row) == "owner"
    assert page.group(row) == "active" and "1 张等你决定" in page._running(v, page.Links())
    assert "等你决定" in topic_of(home, v, "205")
    # the lead's queue has no question for it: the table of sources says that too
    from alpha_research.research_pack.home import bridge as b

    b.queue_path().parent.mkdir(parents=True, exist_ok=True)
    b.queue_path().write_text(
        json.dumps(
            {
                "updated_at": NOW.isoformat(),
                "goals": [],
                "waiting_on_owner": [],
            }
        )
    )
    v = home.view(NOW)
    assert v.queue, v.queue_problem
    # so the page asks it from the card's own record: the count and the list cannot disagree (G284)
    asks = page.ordered_asks(v)
    assert [x.id for x in asks] == ["card-IDEA-205"]
    text = page.fragment(v, page.Links())
    assert "这张卡在等你决定，要定什么写在卡片页上。" in text
    assert "card-IDEA-205" not in text  # an id of ours is never shown
    row = by_id(v)["205"]
    row.ask = {"title": "两个算法", "question": "先量还是后量？", "default": "照旧"}
    text = page.fragment(v, page.Links())
    assert "两个算法" in text and "先量还是后量？" in text and "照旧" in text


def test_the_waiting_count_is_one_number_everywhere(home):
    """A reader met 5 in one place and 1 in another under 等你决定: the things asked and the cards are counted apart."""
    lead = "narrow (lead, 2026-12-18): no further rung until the owner settles two definitions."
    commit(home.src.repo, eda_files("205", "spec", "r", lead), "IDEA-205: narrow (#3)")
    bridge.queue_path().parent.mkdir(parents=True, exist_ok=True)
    bridge.queue_path().write_text(
        json.dumps({"updated_at": NOW.isoformat(), "goals": [], "waiting_on_owner": []})
    )
    ask = ["home", "ask", "DATA", "--question", "要不要买数据", "--reply", "买"]
    assert cli(ask + ["--rank", "1"]) == 0
    v = home.view(NOW)
    assert page.asked_count(v) == 2
    said = "1 张等你决定（等你决定的事一共 2 件）"
    assert said in page._running(v, page.Links())
    assert "<h2>等你决定（2 件）</h2>" in page._today(v, page.Links())


def test_the_stage_bar_marks_only_the_stages_with_a_record(home):
    """cards-10: a card screened without an exploration did not pass through one."""
    text = topic_of(home, home.view(NOW), "208")
    bar = text[text.index('class="rh-steps"') :]
    bar = bar[: bar.index("</div>")]
    assert '<span class="rh-skip" title="没有做这一步">探索</span>' in bar
    assert '<span class="rh-here">检验</span>' in bar
    assert '<span class="rh-past">想法</span>' in bar


BAD = "card: IDEA-205\ntitle: [never closed\n"


def test_one_broken_file_costs_its_own_card_a_line_and_nothing_else(home):
    """newcard-1, 2, 4 and 5: any YAML file with a slip in it took the whole page down."""
    study_ = "knowledge/studies/2026-12-10_eda_205"
    before = {k: r.bucket for k, r in by_id(home.view(NOW)).items()}
    commit(
        home.src.repo,
        {
            f"{study_}/study.yaml": BAD,
            f"{study_}/findings.yaml": "findings: 7\n",
            f"{SIG}/sig_208/signal.yaml": "idea_ids: [IDEA-208]\nsignal_id: : x\n",
            reports.OVERRIDES: "IDEA-201: {exploration: [\n",
            threads.MODELS: "id: M-1\n",
            "alpha_research/research/themes/t/theme.yaml": "theme: [\n",
            state.CARD_REASONS_ZH: "IDEA-201: {zh: x\n",
        },
        "slips (#4)",
    )
    v = home.view(NOW)
    rows = by_id(v)
    assert len(rows) == 9
    assert any("study.yaml 读不出来" in x for x in rows["205"].unread)
    assert any("signal.yaml 读不出来" in x for x in rows["208"].unread)
    assert not rows["201"].unread and rows["206"].bucket == before["206"]
    text = page.fragment(v, page.Links(picks=v.picks))
    assert "显示不出来" not in text and "study.yaml 读不出来" in tile(v, "205")
    assert "study.yaml 读不出来" in topic_of(home, v, "205")
    src = page._sources(v, page.Links())
    for name in (
        "study.yaml",
        "findings.yaml",
        "signal.yaml",
        "card_reports.yaml",
        "models.yaml",
        "theme.yaml",
        "card_reasons_zh.yaml",
    ):
        assert f"读不出来的文件：{name}" in src, name


def test_a_card_that_cannot_be_placed_or_drawn_keeps_the_others(home, monkeypatch):
    """newcard-1: whatever breaks on one card, the page stands."""
    real = pipeline._place

    def place(row, *a):
        if row.id == "IDEA-205":
            raise KeyError("odd")
        return real(row, *a)

    monkeypatch.setattr(pipeline, "_place", place)
    v = home.view(NOW)
    row = by_id(v)["205"]
    assert (row.bucket, row.verdict) == ("held", pipeline.UNREAD)
    assert by_id(v)["206"].bucket == "done"
    assert any("IDEA-205" in s.problem for s in v.sources)
    whole = page._scard
    monkeypatch.setattr(
        page,
        "_scard",
        lambda r, *a, **k: 1 / 0 if r.id == "IDEA-206" else whole(r, *a, **k),
    )
    text = page._gallery(v, page.Links())
    assert "这张卡显示不出来（ZeroDivisionError）" in text and "IDEA-208" in text
    monkeypatch.setattr(page, "_team", lambda *a: 1 / 0)
    text = page.fragment(v, page.Links())
    assert "团队显示不出来" in text and "IDEA-208" in text


def test_a_lost_ledger_shows_no_zeros(home, tmp_path):
    """newcard-3: 0 次试验 and 没有回测 were printed for tested cards."""
    v = state.Home(home.src.repo, tmp_path / "none.db", ref="main").view(NOW)
    assert v.db_problem
    top = words(page._running(v, page.Links()) + page._week_line(v))
    assert "0 次" not in top and "账本读不到，数不出来" in top and "通过的卡—" in top
    text = page.fragment(v, page.Links())
    assert "账本读不到：</b>试验次数、达标、通过和卡片状态现在都不准，先别看" in text
    assert "这张图和表 1 现在画不出来" in text and "策略池是空的" not in text
    assert page.UNKNOWN in tile(v, "208") and "没有回测" not in tile(v, "208")
    assert "账本读不到" in topic_of(home, v, "208")


def test_a_ledger_that_comes_back_is_read_again(gallery_home, monkeypatch):
    """The covers were kept empty after one failed read, until the ledger or main moved."""
    real = state.records.runs

    def fail(db):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(state.records, "runs", fail)
    v = gallery_home.view(NOW)
    assert v.covers == {} and "database is locked" in v.covers_problem
    monkeypatch.setattr(state.records, "runs", real)
    assert "IDEA-209" in gallery_home.view(NOW).covers


def test_one_broken_run_costs_one_card_its_curve(gallery_home, monkeypatch):
    """newcard-8: one odd eval file took every cover away."""
    real = curves.Reader.signal_run

    def read_(self, run, card):
        if card == "IDEA-208":
            raise AttributeError("'list' object has no attribute 'get'")
        return real(self, run, card)

    monkeypatch.setattr(curves.Reader, "signal_run", read_)
    v = gallery_home.view(NOW)
    assert v.covers["IDEA-209"].curve and not v.covers["IDEA-208"].curve
    assert v.covers["IDEA-208"].verdict == "FAIL"
    assert "IDEA-208（AttributeError）" in v.covers_problem
    assert "这次运行的文件读不出来" in tile(v, "208")
    monkeypatch.setattr(curves.Reader, "signal_run", real)
    assert gallery_home.view(NOW).covers["IDEA-208"].problem.startswith(curves.MISSING)


def test_a_run_recorded_just_now_waits_for_its_files(gallery_home, tmp_path):
    """newcard-9: the row comes before the files; nothing re-read them until main moved."""
    con = sqlite3.connect(gallery_home.db)
    con.execute(
        "INSERT INTO signal_ledger VALUES (4,'sig_201','f','h4','PASS','IDEA-201','2026-12-20 11:00:00')"
    )
    con.commit()
    con.close()
    v = gallery_home.view(NOW)
    assert v.covers["IDEA-201"].problem == "曲线文件还没写好，稍后自动再读"
    saved_screen(tmp_path / "data", "sig_201", "h4")
    assert gallery_home.view(NOW).covers["IDEA-201"].curve


def test_the_newest_ledger_row_is_named_whatever_row_comes_last(home):
    """newcard-11 and words-12: a run entered late stands last with an older date."""
    v = home.view(NOW)
    assert any("最新一行 12-17 11:00" in s.as_of for s in v.sources)
    v.ledger.append({**v.ledger[0], "at": v.ledger[0]["at"] - timedelta(days=5)})
    assert any("最新一行 12-17 11:00" in s.as_of for s in home._sources(v, ""))


def test_a_page_whose_chart_is_cut_off_is_said(home):
    """newcard-6: a half-written page lost its picture without a word."""
    folder = "knowledge/studies/2026-12-10_eda_205"
    name = f"{folder}/2026-12-10_IDEA-205_第二张_数据探索.html"
    half = '<h2>图 1</h2><div id="c"></div><script>Plotly.newPlot("c", [{"x": [1, 2'
    commit(home.src.repo, {name: half}, "half a page (#5)")
    v = home.view(NOW)
    assert "IDEA-205 的探索页里有图，但读不出来" in v.figures_problem
    commit(home.src.repo, {name: "<p>words only</p>"}, "no chart at all (#6)")
    assert home.view(NOW).figures_problem == ""


def test_a_page_named_against_the_rule_is_said(home):
    """newcard-10: a page no button leads to."""
    commit(home.src.repo, {f"{SIG}/sig_208/report.html": "<p>r</p>"}, "a page (#7)")
    v = home.view(NOW)
    assert any(
        "IDEA-208 有页面但名字不合规则" in s.problem and "report.html" in s.problem
        for s in v.sources
    )


def test_a_missing_reports_folder_is_said(home, tmp_path):
    gone = state.Home(home.src.repo, home.db, ref="main", reports_dir=tmp_path / "gone")
    v = gone.view(NOW)
    assert any(s.problem == "找不到这个文件夹" for s in v.sources)
    text = topic_of(gone, v, "208")
    assert "找不到研究报告文件夹，不知道有没有回测报告" in text


def test_a_finished_exploration_without_a_page_is_not_called_missing(home):
    """newcard-7: 探索分析已完成 stood beside 还没有探索分析."""
    folder = "knowledge/studies/2026-12-10_eda_205"
    book = json.dumps({"cells": [], "metadata": {}, "nbformat": 4, "nbformat_minor": 5})
    commit(home.src.repo, {f"{folder}/eda.ipynb": book}, "a notebook (#8)")
    v = home.view(NOW)
    for text in (topic_of(home, v, "205"), tile(v, "205")):
        assert "探索已做完，还没做成报告页" in text and "看笔记本" in text
        assert "还没有探索分析" not in text
    assert "还没做成报告页" not in tile(v, "207")  # not run yet


def test_a_forced_review_is_said_as_not_passed_yet(gallery_home):
    """covers-3: 强制跑的 alone does not say whether it passed."""
    v = gallery_home.view(NOW)
    v.covers["IDEA-209"].verdict = "FORCED"
    got = tile(v, "209")
    assert ">总评审不达标</b>" in got and "强制" not in got
    assert "总评审还没达标" in topic_of(gallery_home, v, "209")


def test_a_training_trial_is_not_called_no_backtest(home):
    """covers-9 and words-6: 没有回测 stood above a 回测报告 button."""
    folder = "knowledge/studies/2026-12-10_eda_205"
    name = f"{folder}/2026-12-10_IDEA-205_第二张_回测.html"
    commit(home.src.repo, {name: "<p>b</p>"}, "a training run (#9)")
    v = home.view(NOW)
    got = tile(v, "205")
    assert page.TRIED in got and "回测报告</a>" in got
    assert "没有回测" not in got and "未回测" not in got
    text = topic_of(home, v, "205")
    assert page.TRIED_LONG in text and "没有回测曲线" not in text
    assert page.TRIED not in tile(v, "207")


def test_the_gallery_says_what_a_cover_is(gallery_home):
    """covers-12."""
    v = gallery_home.view(NOW)
    text = page.fragment(v, page.Links())
    assert "左上角写着“探索图”的不是检验结果" in text
    c = v.covers["IDEA-209"]
    c.kind = "late"
    drawn = page._svg(c, 0.5, 2)
    assert "的研究里的一次检验：" in drawn and "sig_209" not in drawn


PICK = "*pool pick:* 2026-12-19 · the owner counts it as passed; alone it is weak."
SHUT = "*closed:* 2026-12-19 (lead): closed. The gate adds nothing."


def test_the_owner_s_pick_has_its_own_line_on_top(home):
    """words-3: under a green 通过 the timeline said the lead closed the card."""
    text = with_card_line(FILES, "209", f"{SHUT}\n{PICK}")[pipeline.IDEAS]
    text = text.replace(
        "card-209 — title\n**status: unvalidated",
        "card-209 — title\n**status: screened-pass",
    )
    commit(home.src.repo, {pipeline.IDEAS: text}, "IDEA-209: picked (#10)")
    v = home.view(NOW)
    assert by_id(v)["209"].outcome == "pass"
    titles = [e.title for _, e in home.thread(v, "IDEA-209", False)["entries"]]
    assert titles[0] == "你的决定：通过，可以放进策略池"
    assert "主管决定：关闭（后来被你的决定取代）" in titles
    assert "从新到旧" in topic_of(home, v, "209")
    # words-1: what a passed card still has to do, in one wording
    assert f"1 张{page.PICKED}" in words(page._running(v, page.Links()))
    assert page.PICKED in page._lists(v, page.Links())
    assert "在看能不能" not in page.fragment(v, page.Links())


def test_one_name_and_one_count_per_state_on_every_tab(home):
    """words-7: 搁置, 暂缓 and 停着 were one state with two counts."""
    con = sqlite3.connect(home.db)
    con.execute(
        "INSERT INTO strategy_pool VALUES (1,'s','candidate','r','PASS','[]','2026-12-17','2026-12-17')"
    )
    con.commit()
    con.close()
    commit(
        home.src.repo,
        {
            "alpha_research/research/pool/s/manifest.yaml": "strategy_id: s\nidea_ids: [IDEA-209]\n"
        },
        "a pool entry (#11)",
    )
    v = home.view(NOW)
    owners = page.owner_cards(v)
    n = {g: sum(page.group(r, owners) == g for r in v.rows) for g in pipeline.GROUPS}
    assert sum(n.values()) == len(v.rows) and n["pool"] == 1
    lists = page._lists(v, page.Links())
    for g in pipeline.GROUPS:
        assert f"{pipeline.LIST_ZH[g]}（{n[g]}）" in lists, g
    running = words(page._running(v, page.Links()))
    assert f"推进中 {n['active']} 张" in running and f"{n['held']} 张停着" in running
    assert f"{n['pool']} 张已在策略池" in running and f"{n['done']} 张已结束" in running
    whole = page.fragment(v, page.Links())
    assert not re.search("搁置|暂缓|已完成（", whole)
    assert "它们在“推进中”或“已在策略池”" in lists


def test_a_closed_theme_with_a_card_in_hand_says_so(home):
    """words-12."""
    folder = "alpha_research/research/themes/t"
    text = "theme: t\nstatus: closed\nopened: 2026-12-01\ncards: [{}]\n"
    commit(home.src.repo, {f"{folder}/theme.yaml": text.format("IDEA-205")}, "t (#12)")
    got = words(page._themes(home.view(NOW), page.Links()))
    assert "不再开新卡；其中 1 张卡还在推进（IDEA-205）。" in got and "已结束" in got
    commit(home.src.repo, {f"{folder}/theme.yaml": text.format("IDEA-206")}, "t (#13)")
    got = words(page._themes(home.view(NOW), page.Links()))
    assert "不再开新卡。" in got and "还在推进" not in got


def test_a_theme_is_over_when_every_card_in_it_has_ended(home):
    """Nobody has to edit theme.yaml: a theme still open on file leaves the list of open ones with its last card."""
    folder = "alpha_research/research/themes/t"
    text = "theme: t\nstatus: open\nopened: 2026-12-01\ncards: [{}]\n"
    commit(home.src.repo, {f"{folder}/theme.yaml": text.format("IDEA-206")}, "t (#12)")
    got = words(page._themes(home.view(NOW), page.Links()))
    assert "其中 1 个的卡都关了，结题的总结还没写。" in got and "0 个主题开着" in got
    commit(home.src.repo, {f"{folder}/theme.yaml": text.format("IDEA-205")}, "t (#13)")
    got = words(page._themes(home.view(NOW), page.Links()))
    assert "1 个主题开着" in got and "结题的总结还没写" not in got


def test_what_a_card_lacks_is_chinese_or_folded_and_never_on_a_closed_card():
    """words-11."""
    row = pipeline.Row("IDEA-201", "x", "", "unvalidated", bucket="held")
    row.blocked = "dataset: bond settles before 2000"
    row.reason_zh, row.reason = "等数据。", "waits"
    got = page._why(row)
    assert "<summary>还缺数据或工具，见英文原文</summary>" in got
    row.lacks = (
        "2000 年以前的债券结算价"  # written beside the reason: shown, nothing folded (G284)
    )
    assert "还缺：2000 年以前的债券结算价" in page._why(row)
    assert "<details" not in page._why(row)
    row.lacks = ""
    row.reason_zh = ""
    assert "还缺数据或工具，见英文原文" in page._why(row)
    row.blocked = "国债期货 2000 年以前的结算价"
    assert "还缺：国债期货" in page._why(row) and "lack-" not in page._why(row)
    row.bucket = "done"
    assert "还缺" not in page._why(row)


def test_a_condition_test_on_the_sharpe_is_written_as_a_plain_number():
    from alpha_research.signals.condition import condition_summary

    def said(metric, delta):
        return condition_summary(
            {
                "primary": {"metric": metric, "delta": delta, "p": 0.2},
                "fdr": {"bh_adjusted_p": 0.3},
                "base": {"signal_id": "b"},
                "family": "f",
                "verdict": "FAIL",
                "ledger": {"recorded": True},
                "condition_id": "c",
            }
        )

    try:
        text = said("sharpe", 0.08)
    except KeyError as exc:
        pytest.fail(f"the made-up result lacks {exc}")
    assert "0.08" in text and "8.00%" not in text
    assert "8.00%" in said("ret", 0.08)


def test_a_rule_is_shown_without_its_code_names_and_speaks_to_the_reader():
    """The charter's text stays as written; what the page shows of it is ordinary words (G284)."""
    said, codes = page._plain_rule(
        "负责人签收后才算数（`gate_rules.review.current`），用 `python -m x.y run` 检查 `signal.yaml`（DX95）"
    )
    assert said == "你签收后才算数，用程序检查检验的设定"
    assert "gate_rules.review.current" in codes and "signal.yaml" in codes


def test_a_run_that_cleared_on_a_card_that_did_not_pass_says_both(gallery_home):
    v = gallery_home.view(NOW)
    row, c = by_id(v)["209"], v.covers["IDEA-209"]
    assert page._result(row, c)[0] == "达标"
    row.outcome = "fail"
    assert page._result(row, c) == ("检验达标", "但被别的条件挡下")
    row.short = "附加条件不达标"
    assert page._result(row, c)[1] == "但附加条件不达标"
    row.stage, c.verdict = "pool", "FORCED"
    assert page._result(row, c)[0] == "总评审不达标"


def test_a_table_of_sentences_can_stack_on_a_phone():
    got = page._table(["卡", "为什么"], [["a", "b"]], stack=True)
    assert "class=stack" in got and 'data-h="为什么"' in got
    assert "data-h" not in page._table(["卡", "为什么"], [["a", "b"]])


def test_a_theme_is_named_in_chinese_and_its_folder_name_is_folded(home):
    folder = "alpha_research/research/themes/t-9"
    text = "theme: t-9\nzh: 底仓\nstatus: open\ncards: [IDEA-205]\n"
    commit(home.src.repo, {f"{folder}/theme.yaml": text}, "t (#13)")
    got = page._themes(home.view(NOW), page.Links())
    assert "底仓" in got and got.index("出处（给研究员看）") < got.index("t-9")


def test_a_page_block_has_at_most_one_fold_for_researchers():
    assert page._origin("k", ["", ""]) == ""
    got = page._origin("k", ["a", "b"], "英文记录")
    assert got.count("<details") == 1 and "出处（给研究员看）：英文记录" in got


def test_the_new_keys_of_a_reason_are_checked():
    good = "IDEA-1:\n  zh: x\n  of: '1'\n  short: 附加条件没过\n  lacks: 数据\n  ask: {title: 甲, question: 乙}\n"
    assert charter.reason_problems(good) == []
    assert charter.reason_problems(good.replace("附加条件没过", "长" * 13))
    assert charter.reason_problems(good.replace(", question: 乙", ""))


def test_a_lead_question_can_have_a_title(home):
    bridge.set_ask(
        bridge.queue_path(),
        bridge.Ask(id="Q1", title="买数据", question="问", since=date(2026, 12, 19)),
        now=NOW,
    )
    text = page.fragment(home.view(NOW), page.Links())
    assert "买数据" in text and ">Q1<" not in text


# ---- G287: a cover and its button are one run, and what 通过 does not say ---------------------------------------------
@pytest.mark.parametrize("verdict", ["", *pipeline.NOT_CLEARED, "SOMETHING_NEW"])
def test_a_candidate_whose_review_is_not_cleared_says_what_passed_means(verdict):
    said = pipeline.pass_note([{"state": "candidate", "verdict": verdict}])
    assert said.startswith("“通过”只表示能进策略池；") and "总评审还没达标：" in said
    assert said.count("。") == 1 and "SOMETHING_NEW" not in said


@pytest.mark.parametrize(
    "live",
    [
        [{"state": "candidate", "verdict": "PASS"}],
        [{"state": "paper", "verdict": "FORCED"}],
        [{"state": "live", "verdict": ""}],
        [],
    ],
)
def test_a_cleared_or_later_or_untested_card_gets_no_such_sentence(live):
    assert pipeline.pass_note(live) == ""


def _pooled(home, verdict, state_="candidate"):
    """IDEA-209 in the pool with this verdict; run ``r`` of strategy ``s``."""
    con = sqlite3.connect(home.db)
    con.execute("DELETE FROM strategy_pool")
    con.execute(
        "INSERT INTO strategy_pool VALUES (1,'s',?,'r',?,'[]','2026-12-17','2026-12-17')",
        (state_, verdict),
    )
    con.commit()
    con.close()
    where = "alpha_research/research/pool/s/manifest.yaml"
    if not (home.src.repo / where).exists():
        commit(
            home.src.repo,
            {where: "strategy_id: s\nidea_ids: [IDEA-209]\n"},
            "a pool entry (#14)",
        )
    return home.view(NOW)


def test_the_tile_and_the_card_page_say_it_beside_the_label(home):
    v = _pooled(home, "FORCED")
    note = by_id(v)["209"].pass_zh
    assert "跳过了不达标的前置检查" in note
    for text in (tile(v, "209"), topic_of(home, v, "209")):
        assert text.count(note) == 1 and "通过" in text
        # right after the label, before anything else is read
        assert text.index("通过") < text.index(note)
    assert "已在策略池，总评审不达标" in page.fragment(v, page.Links())
    assert "还不能上模拟盘" in page._result(by_id(v)["209"], _forced())[1]
    assert not any(r.pass_zh for r in v.rows if r.id != "IDEA-209")


def _forced():
    return curves.Cover(
        "IDEA-209", "r", "review", "experiment_ledger", "2026-12-17", "FORCED"
    )


def test_a_candidate_never_reviewed_is_not_called_a_failed_review(home):
    v = _pooled(home, "")
    text = page.fragment(v, page.Links())
    assert "已在策略池，总评审还没达标" in text and "总评审不达标" not in text


def test_the_sentence_counts_the_gates_the_review_missed(home):
    """The skipped check alone reads as a formality; the numbers beside the report say what else was missed."""
    gates = {"a": {"passed": True}, "b": {"passed": False}}
    said = {"gates": gates, "kills": {"c": {"breached": True}}, "failed_checks": [{}]}
    where = "alpha_research/research/pool/s/runs/r/review_page.json"
    commit(home.src.repo, {where: json.dumps(said)}, "its numbers (#16)")
    note = by_id(_pooled(home, "FORCED"))["209"].pass_zh
    assert note.endswith("还没达标：上次评审 3 道门槛有 2 道没达到，数据检查也是跳过去的。")
    missed = pipeline.review_missed({where: json.dumps(said)})
    assert missed == {"r": "3 道门槛有 2 道没达到，数据检查也是跳过去的"}
    entry = {"state": "candidate", "verdict": "KILL", "missed": missed["r"]}
    assert "结论是放弃，3 道门槛有 2 道没达到" in pipeline.pass_note([entry])
    assert pipeline.review_missed({where: "{}", "x/review_page.json": "no"}) == {}


def test_a_cleared_review_takes_the_sentence_away(home):
    v = _pooled(home, "PASS")
    assert by_id(v)["209"].outcome == "pass" and by_id(v)["209"].pass_zh == ""
    for text in (tile(v, "209"), topic_of(home, v, "209")):
        assert "只表示能进策略池" not in text and 'class="passn"' not in text


def test_a_card_picked_for_the_pool_has_its_own_sentence():
    said = pipeline.pass_note([], True)
    assert "还没进池" in said and "总评审也还没做" in said and "不达标" not in said


def test_the_button_opens_the_page_of_the_run_on_the_cover(gallery_home):
    """IDEA-037: the cover drew one run of the card, the button opened the page of another that had failed."""
    v = gallery_home.view(NOW)
    assert v.covers["IDEA-209"].run == "sig_209@h3"
    own = f"{SIG}/sig_209/2026-12-17_IDEA-209_自己的_筛选.html"
    other = f"{SIG}/other/2026-12-20_IDEA-209_别的_筛选.html"
    commit(
        gallery_home.src.repo,
        {
            own: "<p>own</p>",
            other: "<p>other</p>",
            f"{SIG}/other/signal.yaml": "signal_id: other\nidea_ids: [IDEA-209]\n",
        },
        "two pages (#15)",
    )
    v = gallery_home.view(NOW)
    got = v.picks["IDEA-209"]
    assert got.backtest.page.path == own
    assert [p.path for p in got.related] == [other]
    # the band of a served page and the card use the same rule
    served = gallery_home.card_pages("IDEA-209", gallery_home.src.sha())
    assert served.backtest.page.path == own


def test_a_failed_screen_stays_in_the_related_pages_with_its_day_and_result(home):
    row = by_id(home.view(NOW))["208"]
    old = f"{SIG}/sig_208/2026-12-16_IDEA-208_旧_筛选.html"
    noise = [
        reports.Page(f"knowledge/studies/x/n{i}.html", "repo", 1, "", "")
        for i in range(12)
    ]
    failed = reports.Page(old, "repo", 0, f"{SIG}/sig_208", "2026-12-18")
    links = page.Links(picks={"IDEA-208": reports.Reports(related=[*noise, failed])})
    block = page._report_block(row, links)
    assert "旧" in block and "（2026-12-16 检验，不达标）" in block
    assert "还有 4 页" in block  # the limit cuts the others, never a recorded run


# ---- G272 step 2: one light look, a dark one for the dashboard's frame, no cut sentence, one verdict -----------------
def _tokens(selector):
    """The colour tokens of one rule of the page's style sheet."""
    block = re.search(
        rf"^{re.escape(selector)} {{(.*?)}}", page.CSS, re.M | re.S
    ).group(1)
    return dict(re.findall(r"--([a-z0-9]+): (#[0-9a-fA-F]{6}|rgba\([^)]*\))", block))


def _contrast(one, other):
    def light(colour):
        parts = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        parts = [
            p / 12.92 if p <= 0.03928 else ((p + 0.055) / 1.055) ** 2.4 for p in parts
        ]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]

    a, b = sorted((light(one), light(other)), reverse=True)
    return (a + 0.05) / (b + 0.05)


@pytest.mark.parametrize("selector", [".rh", ".rh.rh-dark"])
def test_every_text_colour_reads_on_every_ground(selector):
    t = {**_tokens(".rh"), **_tokens(selector)}
    for text in ("tx", "tx2", "tx3", "blue", "green", "red", "amber"):
        for ground in ("bg", "bg2", "card"):
            assert _contrast(t[text], t[ground]) >= 4.5, (text, ground)
    assert _contrast(t["amber"], t["you"]) >= 4.5
    for line in ("c1", "c2", "c3", "c4"):
        assert _contrast(t[line], t["bg2"]) >= 3, line
    # the dark set names every colour the light one does, so no light colour shows through in the frame
    assert set(_tokens(".rh.rh-dark")) == set(_tokens(".rh"))


def test_the_page_is_light_and_the_dashboard_frame_stays_dark(app):
    light, dark = app.get("/")[2].decode(), app.get("/embed")[2].decode()
    assert '<div class="rh" id="rh">' in light and "color-scheme:light" in light
    assert '<div class="rh rh-dark" id="rh">' in dark and "color-scheme:dark" in dark
    # a page opened by a click inside the frame turns dark by itself; the frame's own page needs no script for it
    assert "window.top!==window.self" in light
    assert "window.top!==window.self" not in dark
    assert "window.top!==window.self" in app.get("/topic/IDEA-205")[2].decode()


def test_no_sentence_is_cut():
    for css in (page.CSS, basket.CSS, findings_view.CSS, findings_view.MARKET_CSS):
        assert "line-clamp" not in css and "text-overflow" not in css
        assert not re.search(r"overflow(-y)?:\s*hidden[^}]*line", css)


# ---- G272: what the look of the pages may not break. A rule with a test stays; one without it is undone by the next PR --
def _rules(css):
    """Each innermost rule of a style sheet as (selector, declarations), without comments and the @ lines around them."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return [
        (" ".join(sel.split()), body)
        for sel, body in re.findall(r"([^{}]*)\{([^{}]*)\}", css)
    ]


def _declarations(body):
    for one in body.split(";"):
        prop, colon, value = one.partition(":")
        if colon:
            yield prop.strip(), re.sub(r"\"[^\"]*\"|'[^']*'", '""', value.strip())


def _written_colours(value):
    """The colours a value writes out: #hex, rgb() and the like, and colour names (``white``, ``red``)."""
    found = re.findall(
        r"#[0-9a-fA-F]{3,8}\b|(?:rgb|rgba|hsl|hsla|hwb|lab|lch|oklab|oklch|color)\([^)]*\)",
        value,
    )
    named = [
        w
        for w in re.findall(r"(?<![-\w#.])[a-zA-Z]+(?![-\w(])", value)
        if w.lower() in CSS4_COLORS
    ]
    return [c.lower() for c in found + named]


#: the book chart is a white card of its own, light even in the dark frame (G139): its colours are written out
_BOOK_CARD = {
    "#fff",
    "#222",
    "#1553a8",
    "#555",
    "#e6e8ec",
    "#f6f7f9",
    "#0c3a75",
    "#eef4fc",
    "#c8c8c8",
}


#: the sheets of the pages in look B: the home page, 发现库 and 研报探索. 收益分布's sheets (shapes) write the colours of
#: the lines their keys name, so only its sizes are held to the look, below
def _look_b_sheets():
    return (page.CSS, findings_view.MARKET_CSS, findings_view.CSS, reading.CSS)


def test_every_colour_of_the_pages_comes_from_the_shared_look():
    """A written colour stays the same in the dark frame and drifts from the look: the rules say var(--…), and the
    variables are the shared ones (page_look.DESK) and the chart colours."""
    sets = (page_look.DESK, page_look.DESK_DARK, page._CHART_LIGHT, page._CHART_DARK)
    allowed = {c for d in sets for v in d.values() for c in _written_colours(v)}
    for css in _look_b_sheets():
        for selector, body in _rules(css):
            for prop, value in _declarations(body):
                for colour in _written_colours(value):
                    if prop.startswith("--"):
                        assert colour in allowed, (selector, prop, colour)
                    else:
                        assert ".rh-bcw" in selector and colour in _BOOK_CARD, (
                            selector,
                            prop,
                            colour,
                        )


def _font_size(prop, value):
    """The size a ``font-size`` or ``font`` declaration asks for, as written ('' when it asks for none)."""
    got = re.search(r"var\(--desk-size-[a-z]+\)|[\d.]+(?:px|rem|em|%)", value)
    return got[0] if got and prop in ("font-size", "font") else ""


def test_no_text_of_the_pages_is_under_13_px():
    """A drawing's labels are in its own units and grow with it: the steps of a cover's width are counted apart."""
    for name, value in page_look.DESK.items():
        assert (
            not name.startswith("--desk-size-") or float(value.removesuffix("px")) >= 13
        ), name
    css = re.sub(r"/\*.*?\*/", "", page.CSS, flags=re.S)
    step = r"@container \(min-width: (\d+)px\) \{ \.rh \.rh-gal \.rh-cv \.rh-ax \{ font-size: ([\d.]+)px; \} \}"
    steps = [(int(width), float(size)) for width, size in re.findall(step, css)]
    assert steps == sorted(steps) and len(steps) >= 3
    css = re.sub(step, "", css)
    # the big chart of a card's page is drawn at several widths, one shown by the width of its box: a drawing is never
    # shown narrower than it was drawn (its labels are 13 units), and the narrowest fits a 320 px phone (262 px there)
    swap = r"@container \(max-width: ([\d.]+)px\) \{\s*(?:\.rh \.rh-at\w+ \{ display: (?:none|block); \}\s*){2}\}"
    below = [float(x) for x in re.findall(swap, css)]
    css = re.sub(swap, "", css)
    assert "@container" not in css  # every step was read above
    drawn_at = [
        int(w)
        for w in re.findall(
            r"<i>(\d+)</i>", page._both_widths(lambda w, h: f"<i>{w}</i>")
        )
    ]
    assert [round(x) for x in below] == drawn_at[:-1] and drawn_at[-1] <= 262
    tile = re.search(r"\.rh-gal \{[^}]*minmax\(min\((\d+)px", css)
    edge = re.search(r"\.rh-sc \.rh-cv \{ margin: (\d+)px (\d+)px 0; ", css)
    cover = int(tile[1]) - 2 * int(edge[2])  # the drawing's width in the narrowest tile
    drawn = 260  # the width of a cover's drawing, figures.svg and page._svg
    for width, size in [(cover, figures.GLYPH), *steps]:
        assert size * width / drawn >= 13, (width, size)
    for sheet in (css, *_look_b_sheets()[1:], shapes.CSS, shapes.PAGE_CSS):
        for selector, body in _rules(sheet):
            for prop, value in _declarations(body):
                size = _font_size(prop, value)
                if size.startswith("var("):
                    continue  # one of the shared sizes, checked above
                if size:
                    assert size.endswith("px") and float(size[:-2]) >= 13, (
                        selector,
                        value,
                    )
    ax = [
        v
        for sel, body in _rules(css)
        if sel == ".rh .rh-cv .rh-ax"
        for p, v in _declarations(body)
        if p == "font"
    ]
    # the drawings keep room for labels of this size
    assert ax and _font_size("font", ax[0]) == f"{figures.GLYPH}px"


def test_every_class_drawn_on_the_home_page_has_a_rule(app):
    """A rule that is dropped or misspelt leaves its part of the page unstyled, with no other sign."""
    for path in ("/", "/embed"):
        text = app.get(path)[2].decode()
        css = "".join(re.findall(r"<style>(.*?)</style>", text, re.S))
        body = re.sub(r"<(script|style)>.*?</\1>", "", text, flags=re.S)
        drawn = {n for m in re.findall(r'class="([^"]*)"', body) for n in m.split()} - {
            "rh"
        }
        # ":not(.x)" styles no x
        ruled = set(re.findall(r"\.(rh-[\w-]+)", re.sub(r":not\([^)]*\)", "", css)))
        assert sorted(drawn - ruled - _MARKS) == [], path


#: classes with no look of their own, on main as here: state words that look like every other grey chip (only blocked,
#: owner and the three results have their own), and hooks that the script or a test reads
_STATES = "done end method pick pool queue queued review running stop"
_HOOKS = "base eg ep ew neg rp-sw z"
_MARKS = {f"rh-{s}" for s in f"{_STATES} {_HOOKS}".split()}


@pytest.mark.parametrize(
    "label, prop",
    [("pass", "color"), ("fail", "color"), ("open", "border"), ("owner", "color")],
)
def test_each_result_and_the_owners_label_look_different_from_the_rest(label, prop):
    mine = [
        body
        for selector, body in _rules(page.CSS)
        if f".rh .rh-pill.rh-{label}" in [s.strip() for s in selector.split(",")]
    ]
    assert any(p == prop for body in mine for p, _ in _declarations(body)), label


def test_a_day_on_a_cover_does_not_break_at_its_hyphen(gallery_home):
    text = page.home(gallery_home.view(NOW), page.Links(""))
    lines = re.findall(
        r'<div class="rh-(?:prov[\w -]*|riv)"[^>]*>(.*?)</div>', text, re.S
    )
    assert any('<span class="rh-nb">20' in line for line in lines)
    loose = [re.sub(r'<span class="rh-nb">[^<]*</span>', "", line) for line in lines]
    assert [d for line in loose for d in re.findall(r"20\d\d-\d\d", line)] == []
    assert page._days("最近 2026-12-22 · 2026-12") == (
        '最近 <span class="nb">2026-12-22</span> · <span class="nb">2026-12</span>'
    )
    assert (
        page._days("sig_209@h3_2026-12-22 run-2026-01")
        == "sig_209@h3_2026-12-22 run-2026-01"
    )


def _a_browser():
    """A headless browser for the checks that need a layout, or the test is skipped (CI has no browser)."""
    api = pytest.importorskip("playwright.sync_api")
    try:
        pw = api.sync_playwright().start()
    except (
        Exception
    ) as err:  # a broken install (no driver): start() raises AttributeError, not the api's Error
        pytest.skip(f"playwright does not start here: {err!r}")
    try:
        return pw, pw.chromium.launch()
    except api.Error:
        shells = sorted(
            Path.home().glob(
                "Library/Caches/ms-playwright/chromium_headless_shell-*/*/*headless*shell"
            )
        )
        shells += sorted(
            Path.home().glob(
                ".cache/ms-playwright/chromium_headless_shell-*/*/*headless*shell"
            )
        )
        for shell in reversed(shells):
            try:
                return pw, pw.chromium.launch(executable_path=str(shell))
            except api.Error:
                continue
    pw.stop()
    pytest.skip("no headless browser on this computer")


def test_the_pages_are_no_wider_than_the_window(app):
    """At 320, 375 and 1440 px, with every tab and fold open and a long id inside each fold (a run id once widened
    the card pages on a phone)."""
    pw, browser = _a_browser()
    show = """() => { const s = document.createElement('style');
        s.textContent = '.rh .rh-pane, .rh .rh-view { display: block !important }'; document.head.appendChild(s);
        document.querySelectorAll('details').forEach(d => d.open = true);
        document.querySelectorAll('.rh-body').forEach(b => {
          const p = document.createElement('p'); p.textContent = 'sig_' + 'x'.repeat(160); b.appendChild(p); }); }"""
    try:
        pages = {
            path: app.get(path)[2].decode()
            for path in ("/", "/topic/IDEA-205", "/find?q=card-20")
        }
        for width in (320, 375, 1440):
            tab = browser.new_page(viewport={"width": width, "height": 800})
            tab.route("**/*", lambda route: route.abort())  # no request leaves the test
            for path, text in pages.items():
                tab.set_content(text, wait_until="domcontentloaded")
                tab.evaluate(show)
                assert tab.evaluate("document.documentElement.scrollWidth") <= width, (
                    path,
                    width,
                )
            tab.close()
    finally:
        browser.close()
        pw.stop()


# ------------------------------------------------------------------- today's page and the six entries (G272 step 4)
def test_the_menu_has_six_entries_and_an_old_tab_address_still_leads_somewhere(app):
    text = app.get("/")[2].decode()
    nav = re.search(r'<nav class="rh-tabs"[^>]*>(.*?)</nav>', text, re.S)[1]
    assert words(nav) == "今天卡片策略篮子发现团队规则"
    old = dict(
        re.findall(r"(\w+): \['(\w+)', '[\w-]+'\]", page.SCRIPT)
    )  # old address -> the tab it opens
    to = re.findall(
        r"\w+: \['\w+', '([\w-]+)'\]", page.SCRIPT
    )  # and the view or fold inside it
    assert set(old) == {"list", "pipe", "themes", "effort", "src"}
    assert set(old.values()) <= {k for k, _ in page.TABS} and not set(old) & {
        k for k, _ in page.TABS
    }
    for ident in to:
        assert f'id="{ident}"' in text, ident


def test_the_search_opens_one_card_lists_several_and_says_when_none(app):
    for said in ("205", "0205", "IDEA-205", "idea 205"):
        status, _, body = app.get("/find?q=" + quote(said))
        assert status == 200 and 'url=/topic/IDEA-205"' in body.decode(), said
    several = app.get("/find?q=card-20")[2].decode()
    assert (
        "张卡：" in several
        and 'href="/topic/IDEA-205"' in several
        and 'href="/topic/IDEA-208"' in several
    )
    assert "没有找到“没有这张”" in app.get("/find?q=" + quote("没有这张"))[2].decode()
    assert 'url=/"' in app.get("/find?q=")[2].decode()
    for path in (
        "/",
        "/topic/IDEA-205",
        "/findings",
        "/basket",
        "/repo/knowledge/studies/2026-12-10_eda_205/page.html",
    ):
        assert 'action="/find"' in app.get(path)[2].decode(), path
    static = page.home(app.home.view(NOW), app.links(page.BASE), live=False)
    assert 'action="/find"' not in static and 'role="search"' not in static


def test_one_click_copies_a_reply_only_where_a_server_answers(home):
    ask = bridge.Ask(
        id="Q1", question="问题", title="要不要签收", since=date(2026, 12, 17), reply="签收"
    )
    bridge.set_ask(bridge.queue_path(), ask, now=NOW)
    other = bridge.Ask(
        id="Q2", question="另一个问题", title="要不要改", since=date(2026, 12, 18), reply="先不改"
    )
    bridge.set_ask(bridge.queue_path(), other, now=NOW)
    v = home.view(NOW)
    live = page.fragment(v, page.Links())
    assert (
        '<button type="button" class="rh-copy" data-copy="签收">复制“签收”</button>' in live
    )
    assert "要不要签收" in live and "等了 3 天" in live
    # how to use the buttons is said once, beside the first of them
    assert live.count("点复制，到聊天里粘贴发出。") == 1
    assert re.search(
        r'</button><span class="rh-mute rh-small">点复制，到聊天里粘贴发出。</span>', live
    )
    static = page.fragment(v, page.Links(page.BASE), live=False)
    assert "data-copy" not in static and "点复制" not in static


def test_the_lists_of_today_carry_no_reading_lines(home):
    """G272 step 4: the two lines 怎么看 and 说明什么 belong under charts, not under the lists of 今天."""
    bridge.set_ask(
        bridge.queue_path(),
        bridge.Ask(id="Q1", question="问", since=date(2026, 12, 19), reply="照旧"),
        now=NOW,
    )
    v = home.view(NOW)
    waits = page._waiting(v, page.Links()).split("</ul>")[0]
    assert "复制“照旧”" in waits and "怎么看" not in waits and "说明什么" not in waits
    run = page._running(v, page.Links())
    assert "怎么看" not in run and "说明什么" not in run and "通过的卡" in run


def _on_main(day, *files):
    return Commit(
        day, datetime.fromisoformat(f"{day}T10:00:00+08:00"), "t", None, list(files)
    )


def test_a_page_is_new_by_the_day_it_reached_main_not_by_a_later_move():
    history = [  # newest first, as git gives it
        _on_main(
            "2026-12-23",
            ("A", "knowledge/studies/d/2026-12-23_IDEA-205_甲_回测.html"),
            ("A", "docs/plans/2026-12-20_乙_方案.html"),
            ("A", "knowledge/studies/e/2026-12-23_新名.html"),
        ),
        _on_main(
            "2026-12-22",
            ("D", "knowledge/studies/a/2026-12-02_丙_数据探索.html"),
            ("A", "knowledge/studies/b/2026-12-02_丙_数据探索.html"),
            ("A", "knowledge/studies/c/2026-12-01_丁_回测.html"),
        ),  # committed three weeks after it was made
        _on_main(
            "2026-12-02",
            ("A", "knowledge/studies/a/2026-12-02_丙_数据探索.html"),
            ("A", "knowledge/studies/e/old_name.html"),
        ),
    ]
    paths = sorted(
        {p for c in history for st, p in c.files if st == "A"}
        - {
            "knowledge/studies/a/2026-12-02_丙_数据探索.html",
            "knowledge/studies/e/old_name.html",
        }
    )
    moved = {
        "knowledge/studies/e/old_name.html": "knowledge/studies/e/2026-12-23_新名.html"
    }
    names = [
        "2026-12-24_IDEA-205_本机_数据探索.html",
        "2026-12-23_IDEA-205_甲_回测.html",  # the owner's copy of a committed page
        "2026-12-01_旧的_回测.html",
        "2026-12-25_明天_回测.html",
    ]
    got = reports.arrived(history, paths, moved, names, date(2026, 12, 24))
    assert [(x.day, x.where, x.path.rsplit("/", 1)[-1]) for x in got] == [
        ("2026-12-24", "reports", "2026-12-24_IDEA-205_本机_数据探索.html"),
        ("2026-12-23", "repo", "2026-12-23_IDEA-205_甲_回测.html"),
        ("2026-12-23", "repo", "2026-12-20_乙_方案.html"),
    ]


def test_the_first_page_lists_what_is_new_and_a_copy_leaves_out_the_local_ones(app):
    app.home.reports_dir = app.reports  # as make_app does
    (app.reports / "2026-12-19_IDEA-205_本机看看_回测.html").write_text("<p>x</p>")
    v = app.home.view(NOW)
    new = page._fresh(v, app.links("", v))
    assert "回测　本机看看" in new and "只在这台电脑上" in new and 'href="/reports/2026-12-19_' in new
    assert "回测　本机看看" in page.fragment(v, app.links("", v))
    assert "本机看看" not in page._fresh(v, app.links(page.BASE, v), live=False)


def test_no_inner_scrolling_on_the_overview():
    for selector in (
        ".rh .rh-today",
        ".rh ul.rh-waits",
        ".rh ul.rh-fresh",
        ".rh ul.rh-run",
    ):
        rules = re.findall(rf"{re.escape(selector)}[^{{]*{{([^}}]*)}}", page.CSS)
        assert rules, selector
        for rule in rules:
            assert "overflow" not in rule and not re.search(
                r"(?<!-)height:", rule
            ), selector


_ENGLISH = re.compile(
    r"\b(NOT_PROMOTED|FORCED|NOT_CLEARED|SHADOW|CANDIDATE|BLOCKED|PENDING|PASS|FAIL|KILL|HOLD|TODO|DONE)\b"
)


def _words(html):
    """What a reader sees: no script, style, tag attribute or folded English record."""
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S)
    html = re.sub(r'<details data-k="org-.*?</details>', " ", html, flags=re.S)
    return re.sub(r"<[^>]+>", " ", html)


def test_no_status_word_is_left_in_english(home):
    for verdict in ("FORCED", "PASS", ""):
        v = _pooled(home, verdict)
        seen = [page.fragment(v, page.Links(picks=v.picks))]
        seen += [topic_of(home, v, r.id[5:]) for r in v.rows]
        for html in seen:
            found = _ENGLISH.search(_words(html))
            assert not found, (
                verdict,
                found.group(),
                _words(html)[found.start() - 80 :][:200],
            )


def test_a_passed_card_states_it_once_under_its_name(home):
    text = with_card_line(FILES, "209", PICK)[pipeline.IDEAS].replace(
        "card-209 — title\n**status: unvalidated",
        "card-209 — title\n**status: screened-pass",
    )
    commit(home.src.repo, {pipeline.IDEAS: text}, "IDEA-209: picked (#10)")
    v = home.view(NOW)
    assert by_id(v)["209"].verdict == "通过：可以放进策略池"
    card = topic_of(home, v, "209")
    note = by_id(v)["209"].pass_zh
    assert note
    shown = friends.card_page(v, by_id(v)["209"], friends.FriendLinks(picks=v.picks))
    for text in (card, shown):  # the live page and the friends' edition
        head = text[: text.index('class="rh-steps"')]
        # the result is a label on every card page, so the verdict sentence that opened with the word is not printed
        assert head.count("rh-pill rh-pass") == 1 and "通过：可以放进策略池" not in head
        assert head.index("rh-pill rh-pass") < head.index(note)


# ---- G272 step 3: the card page opens with its two pages, each with the page's own answer ----------------------------
def test_a_card_page_opens_with_two_doors_and_each_quotes_its_page(home, tmp_path):
    data, kept = tmp_path / "data", tmp_path / "reports"
    kept.mkdir()
    repo = home.src.repo
    folder = "knowledge/studies/2026-12-10_eda_205x"
    looked = f"{folder}/2026-12-10_IDEA-205_短_数据探索.html"
    tested = f"{folder}/2026-12-10_IDEA-205_短_筛选.html"
    commit(
        repo,
        {
            looked: "<h1>页</h1><div><p><b>主管的读法</b></p><p><b>一句话：</b>关闭。这条 <em>规则</em> 不管用。</p></div>",
            tested: "<h1>页</h1><p>结论：没过。分不清是真有用还是碰巧。</p>",
        },
        "IDEA-205: two report pages (#9)",
    )
    app = server.App(
        state.Home(repo, home.db, ref="main", data=data, reports_dir=kept), data, kept
    )
    text = app.get("/topic/IDEA-205")[2].decode()
    doors = text[
        text.index('<div class="rh-doors">') : text.index('<div class="rh-steps"')
    ]  # before the steps
    assert doors.count('<div class="rh-door">') == 2 and "rh-none" not in doors
    for path, said in ((looked, "关闭。这条 规则 不管用。"), (tested, "没过。分不清是真有用还是碰巧。")):
        assert f'<p class="rh-dsaid">{said}</p>' in doors
        served = app.get("/repo/" + quote(path))[2].decode()
        assert any(
            said in line for line in reports.lines_of(served)
        )  # word for word on the page it opens
    aside = text[text.index('<div class="rh-side">') :]
    assert (
        "rh-dsaid" not in aside and quote(looked) not in aside
    )  # the two pages are not listed a second time

    # a card with no page: both doors are dashed, and each says why in the card's own words
    bare = app.get("/topic/IDEA-201")[2].decode()
    assert bare.count('<div class="rh-door rh-none">') == 2 and "还没有探索分析" in bare


def test_a_cards_history_shows_its_latest_three_and_folds_the_rest(home, tmp_path):
    repo = home.src.repo
    for n in range(4):
        commit(
            repo,
            {f"knowledge/studies/2026-12-10_eda_205y/{n}.md": str(n)},
            f"IDEA-205: step {n} (#{20 + n})",
        )
    app = server.App(
        state.Home(repo, home.db, ref="main"), tmp_path / "data", tmp_path / "reports"
    )
    seen = []
    for card_id in ("201", "205"):
        text = app.get(f"/topic/IDEA-{card_id}")[2].decode()
        count = int(re.search(r"<h2>往来（(\d+) 条）</h2>", text)[1])
        shown, _, folded = text.partition('<details data-k="older">')
        assert shown.count('<li class="rh-ev') == min(count, page.RECENT_EVENTS)
        assert folded.count('<li class="rh-ev') == max(count - page.RECENT_EVENTS, 0)
        if count > page.RECENT_EVENTS:
            assert f"<summary>更早的 {count - page.RECENT_EVENTS} 条</summary>" in text
        seen.append(count)
    assert max(seen) > page.RECENT_EVENTS  # the fold was there to be tried


# ---- G292: one word for one thing, at most two labels on a card -------------------------------------------------------
def test_an_old_word_is_found_and_a_phrase_that_only_looks_like_one_is_not():
    assert word_list.found("这次没过线，还停住。") == [("没过线", "不达标"), ("停住", "停着")]
    assert word_list.found("在通过线上看，没有越过线") == []
    assert word_list.plain("检验没过关，入池备选") == "检验不达标，可以入池"
    assert set(word_list.OLD.values()) <= {
        *word_list.RESULT.values(),
        *word_list.STATE.values(),
        *word_list.TEST.values(),
    }


def test_the_card_tab_shows_the_key_once(home):
    """Taking main in put a second key under 封面 (G272): 卡片 has one above its views, the gallery alone has its own."""
    v = home.view(NOW)
    said = "一张卡最多两个标签"
    assert page._cards(v, page.Links()).count(said) == 1
    assert page._gallery(v, page.Links()).count(said) == 1  # the friends' edition


def test_the_key_on_the_board_says_every_word_of_the_two_labels():
    key = page._labels()
    for word, means in word_list.MEANS.items():
        assert f"<dt>{word}</dt><dd>{means}</dd>" in key
    assert set(word_list.MEANS) == {
        *word_list.RESULT.values(),
        *word_list.STATE.values(),
    }


def _card(bucket="active", outcome="", runs=(), unsure=False, reason_zh=""):
    row = pipeline.Row(
        "IDEA-205", "x", "", "", bucket=bucket, outcome=outcome, unsure=unsure
    )
    row.trials = [
        pipeline.Trial(f"s{n}", v, "2026-12-17", n) for n, v in enumerate(runs)
    ]
    row.reason_zh = reason_zh
    return row


@pytest.mark.parametrize("bucket", ["active", "queued", "done", "held", "method"])
@pytest.mark.parametrize("outcome", ["pass", "fail", ""])
@pytest.mark.parametrize(
    "runs", [(), ("FAIL",), ("NOT_PROMOTED",), ("PASS",), ("FAIL", "PASS")]
)
def test_every_card_but_a_method_card_says_exactly_one_result(bucket, outcome, runs):
    """G292: the answer the owner was given. No card is left without one of the three words."""
    key = page.result_key(_card(bucket, outcome, runs))
    if outcome:
        assert key == outcome
    elif bucket == "method":
        assert key == ""
    elif bucket == "done":
        assert key == "fail"  # ended, with or without a formal test: it cannot be used
    else:
        assert key == ("fail" if runs and "PASS" not in runs else "open")
    assert bucket == "method" or key in word_list.RESULT


def test_no_result_is_claimed_where_the_records_cannot_be_read(home, tmp_path):
    """G292: 还没检验 about a tested card would be false, and so would 没通过 about one nobody can read."""
    for bucket in ("active", "done", "held"):
        assert page.result_key(_card(bucket, unsure=True)) == ""
    assert page.result_key(_card("done", "pass", unsure=True)) == "pass"  # recorded
    gone = state.Home(home.src.repo, tmp_path / "no-such.db", ref="main").view(NOW)
    assert gone.db_problem
    for row in gone.rows:
        if row.bucket != "method" and not row.outcome:
            assert page.result_key(row) == "", row.id
    board = page._gallery(gone, page.Links())
    assert 'class="pill open"' not in board.split('class="gal"')[1]
    folder = "knowledge/studies/2026-12-10_eda_205"
    commit(
        home.src.repo,
        {f"{folder}/study.yaml": "card: IDEA-205\ntitle: [broken\n"},
        "slip (#9)",
    )
    v = home.view(NOW)
    assert by_id(v)["205"].unread and page.result_key(by_id(v)["205"]) == ""
    assert 'class="pill open"' not in tile(v, "205")
    told = home_cli._result_problems(v.rows)
    assert [p.split(":")[0] for p in told] == ["IDEA-205"]


def test_home_check_wants_one_result_and_no_test_word_on_an_untested_card():
    """还没检验 and 检验达标 on one card read as a contradiction: 达标 is what a recorded test said."""
    looked = "探索里看过一次，检验达标，但很弱。"
    (told,) = home_cli._result_problems([_card("held", reason_zh=looked)])
    assert told.startswith("IDEA-205: 还没检验") and "达标" in told
    assert home_cli._result_problems([_card("held", reason_zh="方向对但很弱，还没做正式检验。")]) == []
    assert (
        home_cli._result_problems([_card("held", runs=("FAIL",), reason_zh=looked)])
        == []
    )
    assert home_cli._result_problems([_card("method", reason_zh=looked)]) == []


def test_the_recorded_verdict_is_said_only_where_the_labels_do_not_say_it():
    """G292: no second vocabulary beside the two labels. The record keeps its words."""
    row = _card("held")
    for quiet in ("已关闭", "等条件", "主管决定：先放着", "通过：可以放进策略池", "策略池：候选"):
        row.verdict = quiet
        assert page.verdict_said(row) == "", quiet
    row.verdict = "主管决定：缩小范围再看，先不检验"
    assert page.verdict_said(row) == "主管决定：缩小范围再看，先不检验。"
    # the reason does not open by repeating the label above it
    assert pipeline.after_verdict("挑错复查：不继续", "没通过。靠的是长期上涨。") == "靠的是长期上涨。"
    tested = _card("held", runs=("FAIL",))
    tested.verdict = row.verdict
    assert page.verdict_said(tested) == "主管决定：缩小范围再看，先不做新的检验。"
    row.verdict = "已关闭；另有 1 次试验只记在卡片上，不在账本里（2026-12-17 不达标）"
    assert page.verdict_said(row).startswith(
        "另有 1 次试验"
    ) and "已关闭" not in page.verdict_said(row)


def test_a_cleared_run_on_a_failed_card_is_never_only_called_passing_its_test(
    home, tmp_path
):
    """G292: the backtest door and the caption under the chart say why it did not pass all the same."""
    row = _card("done", "fail", ("PASS",))
    row.short = "附加条件不达标"
    whole = "检验达标，但附加条件不达标，所以没通过"
    assert page._blocked_pass(row) == whole
    got = reports.Reports(
        None,
        reports.Pick(
            reports.Page("knowledge/x/a_回测.html", "repo", 0, "x", "2026-12-10")
        ),
    )
    links = page.Links("", frozenset(), (), {"IDEA-205": got})
    links.said = lambda p: "检验达标。"
    assert f'<p class="dsaid">{whole}。</p>' in page._doors(row, links)
    row.outcome = "pass"
    assert '<p class="dsaid">检验达标。</p>' in page._doors(row, links)


def test_the_board_filters_by_result_and_by_state_apart(gallery_home):
    v = gallery_home.view(NOW)
    board = page._gallery(v, page.Links())
    bar = board[board.index('class="gtools"') : board.index('class="gal"')]
    result = re.search(r'<select id="rh-fres">(.*?)</select>', bar)[1]
    assert re.findall(r'value="(\w*)"', result) == ["", *word_list.RESULT]
    states = re.search(r'<select id="rh-fst">(.*?)</select>', bar)[1]
    assert re.findall(r'value="(\w*)"', states) == ["", *page.LIVE]
    assert 'type="checkbox" id="rh-fcurve"' in bar
    assert 'data-k="labels-gal"' in board  # the legend of the labels is on this tab too
    for r in page.gallery_rows(v):
        assert f'data-out="{page.result_key(r)}"' in board


def test_a_refresh_keeps_every_control_of_the_board(gallery_home):
    """The page reads itself again every minute. A search, a choice or the opened phone row must survive that: the
    phone key did not, so the row closed under the reader's finger (second reader, 2026-12-27).
    """
    board = page._gallery(gallery_home.view(NOW), page.Links())
    keep = page.SCRIPT[
        page.SCRIPT.index("function keep()") : page.SCRIPT.index("function tick()")
    ]
    tags = re.findall(r"<(?:input|select)\b[^>]*>", board)
    ids = {m[1] for m in (re.search(r'\bid="([\w-]+)"', x) for x in tags) if m}
    assert {"rh-q", "rh-fres", "rh-fst", "rh-ffam", "rh-fsort", "rh-gtog"} <= ids
    for i in sorted(ids):  # read before the new page is put in, and set again after
        assert (
            keep.count(f"'{i}'") >= 2
        ), f"{i} is lost when the page reads itself again"
    # where the phone key has no label on the screen, the Tab key must not stop at it either
    assert ".rh .rh-gtog, .rh #rh-gtog { display: none; }" in page.CSS


def test_home_check_refuses_an_old_word_and_names_the_new_one(tmp_path):
    files = {
        "alpha_research/research/cards_zh.yaml": "IDEA-205: 第二张卡，检验过线了\n",
        "knowledge/studies/2026-12-24_x/2026-12-24_IDEA-205_甲_筛选.html": "<p>结论：没过关。</p>",
        "knowledge/studies/2026-12-24_x/eda_zh.md": "只是在通过线上看\n",
    }
    for rel, text in files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(text, "utf-8")
    card, report = home_cli._word_problems(tmp_path, list(files))
    assert (
        card.startswith("alpha_research/research/cards_zh.yaml:1:")
        and "“过线” 写成 “达标”" in card
    )
    assert "筛选.html" in report and "“没过关” 写成 “不达标”" in report


def test_a_card_may_wait_only_with_a_sentence_and_its_reply(tmp_path, monkeypatch):
    monkeypatch.setenv("RESEARCH_LEAD_DIR", str(tmp_path / "lead"))
    row = SimpleNamespace(id="IDEA-205", owner_waits=True, bucket="held", ask={})
    assert [p.split(":")[0] for p in home_cli._choice_problems([row])] == ["IDEA-205"]
    row.ask = {"title": "两个算法照旧吗", "question": "先量还是后量？", "reply": "照旧"}
    assert home_cli._choice_problems([row]) == []
    row.ask = {}
    asked = bridge.Ask(
        id="Q1", question="IDEA-205 怎么办？", reply="照旧", since=date(2026, 12, 19)
    )
    bridge.set_ask(bridge.queue_path(), asked, now=NOW)
    assert home_cli._choice_problems([row]) == []


def test_a_waiting_card_says_what_to_choose_beside_its_label(home):
    lead = "narrow (lead, 2026-12-18): no further rung until the owner settles two definitions."
    commit(home.src.repo, eda_files("205", "spec", "r", lead), "IDEA-205: narrow (#3)")
    v = home.view(NOW)
    assert "回复" not in words(
        tile(v, "205")
    )  # no question of its own: no sentence is made up
    by_id(v)["205"].ask = {"title": "两个算法照旧吗", "question": "先量还是后量？", "reply": "照旧"}
    for text in (tile(v, "205"), topic_of(home, v, "205")):
        assert "两个算法照旧吗\u3000回复“照旧”" in words(text)
    # its page says the whole question, which the line by the label only names; the tile stays at one line
    assert "要你选什么。先量还是后量？" in words(topic_of(home, v, "205"))
    assert "要你选什么" not in words(tile(v, "205"))


def test_a_chinese_reason_and_a_question_show_the_new_words(home):
    lead = "narrow (lead, 2026-12-18): no further rung until the owner settles two definitions."
    commit(home.src.repo, eda_files("205", "spec", "r", lead), "IDEA-205: narrow (#3)")
    v = home.view(NOW)
    row = by_id(v)["205"]
    row.reason_zh = "那次正式评审没有做。"
    row.ask = {"title": "两个算法照旧吗", "question": "正式评审先做吗？", "reply": "照旧"}
    text = words(topic_of(home, v, "205"))
    assert "那次总评审没有做" in text and "总评审先做吗？" in text
    assert "正式评审" not in text


def test_home_check_reads_the_ask_beside_a_chinese_reason(home, tmp_path, monkeypatch):
    lead = "narrow (lead, 2026-12-18): no further rung until the owner settles two definitions."
    commit(home.src.repo, eda_files("205", "spec", "r", lead), "IDEA-205: narrow (#3)")
    of = pipeline.fingerprint(by_id(home.view(NOW))["205"].reason)
    monkeypatch.setattr("core.paths.shared_path", lambda *x: tmp_path / "l.db")
    _, files = reports.working_tree(home.src.repo)

    def told(extra):
        path = home.src.repo / "alpha_research/research/card_reasons_zh.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"IDEA-205:\n  zh: 缩小范围\n  of: '{of}'\n{extra}", "utf-8")
        return [
            p.split(":")[0] for p in home_cli._reason_problems(home.src.repo, files)
        ]

    assert "IDEA-205" in told("")  # it waits, and nothing says what to reply
    assert "IDEA-205" not in told(
        "  ask: {title: 两个算法照旧吗, question: 先量还是后量？, reply: 照旧}\n"
    )
