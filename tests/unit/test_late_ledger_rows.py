"""Late ledger rows (G200): read from a committed record, marked late, and no old value moves."""

import copy
import hashlib
import json
import subprocess
from datetime import datetime
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from alpha_research.review.ledger import TrialLedger
from alpha_research.signals import late
from alpha_research.signals.late import LateEntryRefused, late_entries, load_entries
from alpha_research.signals.ledger import SignalLedger
from core.db_migrations import ensure_columns
from core.models import ExperimentLedger
from core.models import SignalLedger as Row

ROOT = Path(__file__).resolve().parents[2]
ENTRIES = ROOT / "docs" / "plans" / "2026-12-21_g199_late_entries.json"

LINES = [
    {"time": "2026-12-16T11:21:52+08:00", "run": "A", "number": {"sharpe": 0.5}},
    {"time": "2026-12-16T11:21:58+08:00", "run": "B", "number": {"sharpe": 0.4}},
]
LOOK = {"time": "2026-12-03T06:36:17+00:00", "t": -2.0, "ic": -0.1, "h": 10}


PLAN = "# Plan\n\nThe rungs are counted as three\n  trials, all of them.\n"


def git(root, *a):
    out = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", *a],
        cwd=root,
        check=True,
        capture_output=True,
    )
    return out.stdout.decode().strip()


def commit(root, pushed=True):
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "x")
    if pushed:
        git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    return git(root, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "log.jsonl").write_text("".join(json.dumps(x) + "\n" for x in LINES))
    (tmp_path / "look.json").write_text(json.dumps(LOOK))
    (tmp_path / "other.json").write_text(json.dumps({"dsr": 0.7}))
    (tmp_path / "plan.md").write_text(PLAN)
    git(tmp_path, "init", "-q")
    commit(tmp_path)
    return tmp_path


def book(run="A", at=LINES[0]["time"], **fields):
    return {
        "table": "experiment_ledger",
        "source": {"pr": 1, "commit": "HEAD", "path": "log.jsonl", "run": run},
        "ran_at": at,
        "fields": {
            "hypothesis_id": "h",
            "strategy_id": f"h_{run.lower()}",
            "run_id": f"late:{run}",
            "family": "etf_rotation",
            "verdict": "FAIL",
            "evidence_tier": "novel",
            "idea_ids": "IDEA-001",
            "n_trials_declared": 3,
            "n_trials_effective": 3,
            **fields,
        },
        "n_trials_from": {"path": "plan.md", "quote": "counted as three trials"},
        "from_source": {"sharpe": "number.sharpe"},
        "family_reason": "because",
    }


def look(**fields):
    return {
        "table": "signal_ledger",
        "source": {"pr": 1, "commit": "HEAD", "path": "look.json"},
        "ran_at": LOOK["time"],
        "fields": {
            "signal_id": "eda:IDEA-001:P7-1",
            "family": "carry",
            "verdict": "EDA_LOOK",
            "evidence_tier": "novel",
            "idea_ids": "IDEA-001",
            **fields,
        },
        "from_source": {"ic_tstat": "t", "ic_mean": "ic", "primary_horizon": "h"},
        "p_value_from_t": True,
        "family_reason": "the card's",
        "looks_file": "p7_looks.json",
    }


def rows(session):
    return session.query(Row).count(), session.query(ExperimentLedger).count()


def test_a_dry_run_writes_nothing(repo, test_db):
    out = late_entries([book(), look()], test_db, root=repo)
    assert len(out) == 2 and "id" not in out[0]
    assert rows(test_db) == (0, 0) and not (repo / "p7_looks.json").exists()


def test_rows_carry_the_source_and_the_real_writing_time(repo, test_db):
    before = datetime.utcnow()
    second = book("B", LINES[1]["time"])
    second["from_source"]["dsr"] = "other.json::dsr"
    late_entries([book(), second, look()], test_db, write=True, root=repo)

    a, b = test_db.query(ExperimentLedger).order_by(ExperimentLedger.id).all()
    line = json.dumps(LINES[0]).encode()
    assert a.manifest_hash == "log:" + hashlib.sha256(line).hexdigest()
    assert (a.sharpe, b.sharpe, a.dsr, b.dsr) == (0.5, 0.4, None, 0.7)
    assert (a.version, b.version) == (1, 2)
    assert a.recorded_late and a.ran_at == LINES[0]["time"]
    sha = git(repo, "rev-parse", "HEAD")
    assert a.source_ref == f"PR 1 · {sha} · log.jsonl"  # the hash, never a moving name
    assert a.created_at >= before  # never back-dated

    r = test_db.query(Row).one()
    assert r.p_value == pytest.approx(0.97725, abs=1e-5)  # one-sided, t = -2
    assert r.bh_adjusted_p is None and r.n_family_specs is None
    (saved,) = json.loads((repo / "p7_looks.json").read_text())
    assert saved["ledger_id"] == r.id and saved["spec_hash"] == r.spec_hash


def test_late_rows_count_for_later_specs_only(repo, test_db):
    led = SignalLedger(session=test_db)
    led.record(
        signal_id="old",
        family="carry",
        spec_hash="o",
        p_value=0.01,
        bh_adjusted_p=0.01,
        verdict="FAIL",
    )
    old = led.latest("o")
    late_entries(
        [book(), book("B", LINES[1]["time"]), look()], test_db, write=True, root=repo
    )
    assert led.latest("o") == old
    assert not old["recorded_late"] and old["ran_at"] is None
    assert led.bh_adjust("carry", "new", 0.02)["n_family_specs"] == 3
    plan = TrialLedger(session=test_db).plan_trial("h", "new", 1)
    assert plan["n_trials_effective"] == 3 and plan["version"] == 3


def test_the_same_run_is_entered_once(repo, test_db):
    late_entries([book(), look()], test_db, write=True, root=repo)
    with pytest.raises(LateEntryRefused, match="already in experiment_ledger"):
        late_entries([book()], test_db, write=True, root=repo)
    with pytest.raises(LateEntryRefused, match="already in signal_ledger"):
        late_entries([look()], test_db, write=True, root=repo)
    with pytest.raises(LateEntryRefused, match="listed twice"):
        twice = book("B", LINES[1]["time"])
        late_entries([twice, copy.deepcopy(twice)], test_db, write=True, root=repo)


def test_one_bad_entry_stops_them_all(repo, test_db):
    bad = book("B", LINES[0]["time"])  # run B was not at that time
    with pytest.raises(LateEntryRefused, match="exactly one is needed"):
        late_entries([book(), bad], test_db, write=True, root=repo)
    assert rows(test_db) == (0, 0)


@pytest.mark.parametrize(
    "change, why",
    [
        *[
            (lambda e, v=v: e["fields"].update(verdict=v), "owner's")
            for v in ("PASS", "Pass", "PROMOTED", "REVISE", "fail", "EDA_LOOK")
        ],
        (lambda e: e["from_source"].pop("sharpe"), "needs its sharpe"),
        (lambda e: e["from_source"].update(sharpe="run"), "not a number"),
        (lambda e: e["fields"].pop("n_trials_declared"), "n_trials_declared"),
        (lambda e: e["fields"].pop("n_trials_effective"), "n_trials_effective"),
        (lambda e: e["fields"].update(n_trials_effective=2), "not below"),
        (lambda e: e["fields"].update(n_trials_declared=True), "whole numbers"),
        (lambda e: e["fields"].update(n_trials_declared=1), "does not say"),
        (lambda e: e.pop("n_trials_from"), "no n_trials_from"),
        (lambda e: e["n_trials_from"].update(quote="three trials or so"), "not say"),
        (lambda e: e["n_trials_from"].update(path="gone.md"), "is not in commit"),
        (lambda e: e["source"].update(commit="no-such"), "not in this clone"),
        (lambda e: e["source"].update(path="./log.jsonl"), "plain path"),
        (lambda e: e["fields"].update(sharpe=9.9), "read it from the record"),
        (lambda e: e["fields"].update(created_at="2026-12-16"), "set by the command"),
        (lambda e: e["fields"].update(manifest_hash="abc"), "set by the command"),
        (lambda e: e["fields"].update(psr=0.9), "leave it out"),
        (lambda e: e["fields"].update(run_id="abc"), "late:"),
        (lambda e: e.update(family_reason=" "), "family_reason"),
        (lambda e: e.update(ran_at="2026-12-16T11:21:52"), "no time zone"),
        (lambda e: e["source"].update(path="gone.jsonl"), "is not in commit"),
        (lambda e: e["from_source"].update(sharpe="number.none"), "no field"),
    ],
)
def test_what_a_book_entry_may_not_do(repo, test_db, change, why):
    e = book()
    change(e)
    with pytest.raises(LateEntryRefused, match=why):
        late_entries([e], test_db, write=True, root=repo)
    assert rows(test_db) == (0, 0)


@pytest.mark.parametrize(
    "change, why",
    [
        (lambda e: e["fields"].update(verdict="FAIL"), "recorded by `signals screen`"),
        (lambda e: e["fields"].update(p_value=0.01), "read it from the record"),
        (lambda e: e["from_source"].update(p_value="t"), "p_value_from_t"),
        (lambda e: e["fields"].update(bh_adjusted_p=0.01), "leave it out"),
        (lambda e: e["fields"].update(signal_id="x"), "eda:<card>:<look>"),
        (lambda e: e.pop("looks_file"), "looks_file"),
        (lambda e: e.update(looks_file="../p7_looks.json"), "plain path"),
        (lambda e: e.update(looks_file="other.json"), "must be a p7_looks.json"),
        (lambda e: e.update(looks_file="gone/p7_looks.json"), "folder gone is missing"),
    ],
)
def test_what_a_look_entry_may_not_do(repo, test_db, change, why):
    e = look()
    change(e)
    with pytest.raises(LateEntryRefused, match=why):
        late_entries([e], test_db, write=True, root=repo)
    assert rows(test_db) == (0, 0)


def test_a_commit_that_is_not_on_main_is_refused(repo, test_db):
    (repo / "log.jsonl").write_text(json.dumps(LINES[0]) + "\n")
    local = commit(repo, pushed=False)
    for name in ("HEAD", local, local[:8]):
        e = book()
        e["source"]["commit"] = name
        with pytest.raises(LateEntryRefused, match="not on origin/main"):
            late_entries([e], test_db, write=True, root=repo)
    e["source"]["commit"] = git(repo, "rev-parse", "--short", "HEAD~1")
    (done,) = late_entries([e], test_db, write=True, root=repo)
    assert git(repo, "rev-parse", "HEAD~1") in done["row"]["source_ref"]


def test_a_run_whose_log_was_written_again_is_the_same_run(repo, test_db):
    first = git(repo, "rev-parse", "HEAD")
    # the same two runs, other spacing: every key changes
    (repo / "log.jsonl").write_text(
        "".join(json.dumps(x, separators=(",", ":")) + "\n" for x in LINES)
    )
    commit(repo)
    old, again = book(), book(strategy_id="other", run_id="late:other")
    old["source"]["commit"] = first
    with pytest.raises(LateEntryRefused, match="already in the entries file"):
        late_entries([old, again], test_db, write=True, root=repo)
    late_entries([old], test_db, write=True, root=repo)
    with pytest.raises(LateEntryRefused, match="same path, run and time"):
        late_entries([again], test_db, write=True, root=repo)
    # a row from before G202 holds a short hash; it is read back the same way
    row = test_db.query(ExperimentLedger).one()
    row.source_ref = row.source_ref.replace(first, first[:8])
    test_db.commit()
    with pytest.raises(LateEntryRefused, match="same path, run and time"):
        late_entries([again], test_db, write=True, root=repo)
    assert rows(test_db) == (0, 1)


def test_two_runs_of_one_second_are_two_runs(repo, test_db):
    both = [dict(LINES[0]), {**LINES[1], "time": LINES[0]["time"]}]
    (repo / "log.jsonl").write_text("".join(json.dumps(x) + "\n" for x in both))
    commit(repo)
    late_entries([book(), book("B")], test_db, write=True, root=repo)
    assert rows(test_db) == (0, 2)


def test_a_run_id_is_used_once(repo, test_db):
    second = book("B", LINES[1]["time"], run_id="late:A")
    with pytest.raises(LateEntryRefused, match="run_id late:A is listed twice"):
        late_entries([book(), second], test_db, write=True, root=repo)
    late_entries([book()], test_db, write=True, root=repo)
    with pytest.raises(LateEntryRefused, match="run_id late:A is already in"):
        late_entries([second], test_db, write=True, root=repo)
    assert rows(test_db) == (0, 1)


def test_the_verdict_agrees_with_the_record(repo, test_db):
    rec = {**LINES[0], "number": {"sharpe": 0.5, "verdict": "FAIL"}}
    (repo / "log.jsonl").write_text(json.dumps(rec) + "\n")
    commit(repo)
    with pytest.raises(LateEntryRefused, match="record's verdict is 'FAIL', not BASE"):
        late_entries([book(verdict="BASE")], test_db, write=True, root=repo)
    late_entries([book(verdict="FAIL")], test_db, write=True, root=repo)
    assert rows(test_db) == (0, 1)


def test_a_count_is_read_as_a_number_not_as_digits_inside_another():
    assert late._states("DSR 0.73 at five trials", 5)
    assert late._states("novel, **18 tests**: 13 and these 5.", 18)
    assert late._states("these 5.", 5)
    assert not late._states("R1 to R5, Sharpe 0.5, 15 tests, 5.2", 5)
    assert not late._states("someone counted", 1)


@pytest.mark.parametrize("had_file", [True, False])
def test_a_look_and_its_file_are_written_together_or_not_at_all(
    repo, test_db, monkeypatch, had_file
):
    path = repo / "p7_looks.json"
    before = '[{"signal_id": "eda:IDEA-001:P7-0"}]'
    if had_file:
        path.write_text(before)

    def broken(*a, **k):
        raise OSError("disk full")

    with monkeypatch.context() as m:  # the file cannot be written: no row
        m.setattr(late.os, "replace", broken)
        with pytest.raises(OSError):
            late_entries([book(), look()], test_db, write=True, root=repo)
    assert rows(test_db) == (0, 0)
    with monkeypatch.context() as m:  # the rows cannot be saved: the file as it was
        m.setattr(test_db, "commit", broken)
        with pytest.raises(OSError):
            late_entries([book(), look()], test_db, write=True, root=repo)
    assert rows(test_db) == (0, 0)
    assert path.read_text() == before if had_file else not path.exists()
    assert not list(repo.glob("*.part"))

    late_entries([book(), look()], test_db, write=True, root=repo)
    assert rows(test_db) == (1, 1) and len(json.loads(path.read_text())) == 1 + had_file


def test_a_looks_file_that_holds_the_look_already(repo, test_db):
    path = repo / "p7_looks.json"
    path.write_text('[{"signal_id": "eda:IDEA-001:P7-1", "spec_hash": "abc"}]')
    with pytest.raises(LateEntryRefused, match="lists another"):
        late_entries([look()], test_db, root=repo)
    path.write_text("{")
    with pytest.raises(LateEntryRefused, match="not a list of looks"):
        late_entries([look()], test_db, root=repo)
    path.unlink()
    (done,) = late_entries([look()], test_db, root=repo)
    path.write_text(json.dumps([{**done["row"]}]))  # the same look: one entry, not two
    late_entries([look()], test_db, write=True, root=repo)
    (saved,) = json.loads(path.read_text())
    assert saved["ledger_id"] == test_db.query(Row).one().id


def test_an_old_database_gains_the_columns_and_old_rows_read_as_not_late(tmp_path):
    eng = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    added = {"recorded_late", "ran_at", "source_ref"}
    cols = ", ".join(
        f"{c.name} {c.type}" for c in Row.__table__.columns if c.name not in added
    )
    with eng.begin() as c:
        c.execute(text(f"CREATE TABLE signal_ledger ({cols})"))
        c.execute(
            text(
                "INSERT INTO signal_ledger (id, signal_id, family, spec_hash, p_value, created_at)"
                " VALUES (1, 's', 'f', 'h', 0.25, '2026-10-24 14:58:46.604718')"
            )
        )
    assert set(ensure_columns(eng)) == {f"signal_ledger.{a}" for a in added}
    session = sessionmaker(bind=eng)()
    row = SignalLedger(session=session).latest("h")
    assert row["p_value"] == 0.25 and row["recorded_late"] is False
    assert row["ran_at"] is None and row["source_ref"] is None
    session.close()


def test_the_g199_entries_match_the_files_in_this_checkout():
    """Without git history (CI clones one commit): the same records, read from the tree."""
    keys = set()
    for e in load_entries(ENTRIES):
        blob = (ROOT / e["source"]["path"]).read_bytes()
        if e["source"]["path"].endswith(".jsonl"):
            hits = [
                x
                for x in blob.splitlines()
                if json.loads(x).get("run") == e["source"]["run"]
                and json.loads(x)["time"] == e["ran_at"]
            ]
            assert len(hits) == 1
            blob = hits[0]
        else:
            assert json.loads(blob)["time"] == e["ran_at"]
        keys.add(hashlib.sha256(blob).hexdigest())
        assert e["fields"]["family"] != "rates_curve"
        if e["table"] == "experiment_ledger":
            assert e["fields"]["verdict"] in late.LATE_VERDICTS
            told = e["n_trials_from"]
            text = " ".join((ROOT / told["path"]).read_text().split())
            assert told["quote"] in text
            assert late._states(told["quote"], e["fields"]["n_trials_declared"])
    assert len(keys) == 7
