"""The research home page (G191): where each card is placed, what decided it, and what the server refuses."""

import json
import os
import sqlite3
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from alpha_research.research_pack.__main__ import main as cli
from alpha_research.research_pack.home import (
    bridge,
    charter,
    effort,
    page,
    pipeline,
    server,
    state,
    threads,
)
from alpha_research.research_pack.home.gitsrc import SGT, Commit, GitSource, when

pytestmark = pytest.mark.unit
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
    charter.CARDS_ZH: "IDEA-201: 第一张\nIDEA-205: 第二张\n",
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
    assert rows["205"].verdict == "建议关闭，等主管决定"
    text = page.fragment(v, page.Links())
    assert (
        "bond settles before 2000" in text and "too small to pay for its costs" in text
    )


def test_a_failed_trial_is_done_and_a_pass_is_not_called_failed(home):
    rows = by_id(home.view(NOW))
    assert rows["208"].verdict == "试验 1 次失败"
    assert rows["208"].report.endswith("sig_208/report.md")
    assert "失败" not in rows["209"].verdict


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
    assert "汇报章程还没有合并进主分支" in page.fragment(home.view(NOW), page.Links())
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
    drawn = text.count("<table") + text.count('class="bars"')
    assert drawn >= 12
    assert text.count("怎么看：") == text.count("说明什么：") == drawn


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
    made = [e for e in entries if "建卡" in e.lines]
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
        assert app.get(path)[::2] == (200, b"old overview")
    assert b"\xe7\xa0\x94\xe7\xa9\xb6\xe4\xb8\xbb\xe9\xa1\xb5" in app.get("/")[2]
    assert set(json.loads(app.get("/home/state")[2])) == {"at", "html"}
    assert app.get("/topic/IDEA-205")[0] == app.get("/topic/IDEA-205/family")[0] == 200
    assert (
        app.get("/repo/knowledge/studies/2026-12-10_eda_205/page.html")[2]
        == b"<p>page 205</p>"
    )
    assert app.get("/reports/%E6%97%A5%E6%8A%A5.html")[2] == b"daily"
    assert app.links().reports == ["日报.html"]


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
    text = page.home(app.home.view(NOW), app.links(page.BASE), app.css, live=False)
    assert "<script" not in text and "静态副本" in text
    assert (
        'href="http://localhost:8765/topic/IDEA-205"' in text and 'href="/' not in text
    )


# ------------------------------------------------------------------ the repository's own files
def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def test_the_chinese_charter_matches_the_english_one():
    assert charter.problems(read(charter.CHARTER), read(charter.ZH)) == []
    assert (
        charter.card_problems(
            pipeline.cards(read(pipeline.IDEAS)), read(charter.CARDS_ZH)
        )
        == []
    )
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
