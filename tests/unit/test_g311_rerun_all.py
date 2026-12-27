"""G311: every recorded test once more (research_pack rerun-all), on made-up data only."""

import hashlib
import json
import shutil
import sqlite3
from concurrent.futures import Future
from concurrent.futures.process import BrokenProcessPool

import numpy as np
import pandas as pd
import pytest
import yaml

from alpha_research.factory.config import load_factory_config
from alpha_research.research_pack import rerun_all as RA
from alpha_research.research_pack.stages import StageStore
from alpha_research.signals.evaluate import evaluate, screen_rules_for
from alpha_research.signals.screen import screen_checks
from alpha_research.signals.spec import SignalManifest
from core.paths import repo_root
from tests.unit.signal_fixtures import TICKERS, market

pytestmark = [pytest.mark.unit, pytest.mark.usefixtures("record_under_live_rule_sets")]

COMMIT = {"commit": "aaa", "dirty": False}
BUNDLE = market(n=900)


def _scores(gap=False):
    scores = BUNDLE.curve("carry").copy()
    if (
        gap
    ):  # every score missing for three weeks: the whole book is empty, which is a switch
        scores.iloc[400:415] = np.nan
    return scores


def _record(
    tmp_path, name, *, row, scope="time_series", scores=None, idea="IDEA-017", trials=1
):
    """One made-up recorded screen: spec, saved stages, saved result and its ledger row."""
    spec = {
        "signal_id": name,
        "family": "made_up",
        "idea_ids": [idea],
        "scope": scope,
        "primary_horizon": 21,
        "rebalance_days": 5,
        "signal_fn": "tests.unit.signal_fixtures:planted_signal",
        "inputs": [
            {"kind": "etf_bars", "ids": TICKERS},
            {"kind": "fred", "ids": ["DTB3"]},
        ],
        "target_universe": TICKERS,
        "n_trials": trials,
    }
    manifest = SignalManifest.model_validate(spec)
    spec_dir = tmp_path / "specs" / name
    spec_dir.mkdir(parents=True)
    (spec_dir / "signal.yaml").write_text(yaml.safe_dump(spec))
    folder = tmp_path / "signal_runs" / name / manifest.spec_hash()
    folder.mkdir(parents=True)
    scores = _scores() if scores is None else scores

    frames = {}
    battery = evaluate(
        manifest,
        BUNDLE,
        scores,
        rules=screen_rules_for(manifest),
        capture=frames.__setitem__,
    )
    battery = RA._plain(battery)
    case = RA.Case(
        name,
        "screen",
        [idea],
        folder,
        manifest.spec_hash(),
        None,
        row={"id": row, "family": "made_up"},
    )
    db = tmp_path / "ledger.db"
    fdr = RA.family_bh(
        _roots(tmp_path), case, battery["primary"]["p_one_sided"], manifest.n_trials
    )
    checks = RA._plain(screen_checks(manifest, battery, fdr, load_factory_config()))
    verdict = RA._verdict(checks)
    (folder / "spec.json").write_text(
        json.dumps({"manifest": manifest.model_dump(mode="json", exclude_unset=True)})
    )
    (folder / "signal_eval.json").write_text(
        json.dumps(
            {
                **battery,
                "fdr": fdr,
                "checks": checks,
                "verdict": verdict,
                "family": "made_up",
            }
        )
    )
    items = [
        ("01_data", f"{kind}.{f}", frame)
        for kind, d in BUNDLE.data.items()
        if kind != "futures_curve"
        for f, frame in d.items()
    ]
    items.append(("03_scores", "scores", scores))
    items.append(("05_portfolio", "portfolio_signal", frames["portfolio_signal"]))
    clock = str(BUNDLE.research_clock.date())
    StageStore(folder).write(
        items, meta={"research_clock": clock, "spec_hash": manifest.spec_hash()}
    )
    con = sqlite3.connect(db)
    con.execute(
        "insert into signal_ledger values (?,?,?,?,?,?,?,?)",
        (
            row,
            name,
            "made_up",
            manifest.spec_hash(),
            battery["primary"]["p_one_sided"],
            verdict,
            idea,
            clock,
        ),
    )
    con.commit()
    con.close()
    return folder


def _roots(tmp_path):
    return RA.Roots(
        db=tmp_path / "ledger.db",
        signal_runs=tmp_path / "signal_runs",
        backtest_runs=tmp_path / "backtest_runs",
        specs=tmp_path / "specs",
        conditions=tmp_path / "conditions",
    )


@pytest.fixture
def root(tmp_path):
    con = sqlite3.connect(tmp_path / "ledger.db")
    con.execute(
        "create table signal_ledger (id integer, signal_id text, family text, spec_hash text,"
        " p_value real, verdict text, idea_ids text, research_clock text)"
    )
    con.execute(
        "create table experiment_ledger (id integer, run_id text, strategy_id text, idea_ids text, created_at text)"
    )
    con.commit()
    con.close()
    (tmp_path / "backtest_runs").mkdir()
    return tmp_path


def _run(root, **kw):
    lines = []
    out = root / "out"
    code = RA.run(
        out,
        roots=_roots(root),
        commit=kw.pop("commit", COMMIT),
        echo=lines.append,
        **kw,
    )
    return code, out, lines


def _listing(root):
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file() and root / "out" not in p.parents
    }


def _load(out, name):
    return json.loads((out / f"{name}.json").read_text())


def test_tolerance():
    assert RA.same(1.0, 1.0 + 5e-7) and not RA.same(1.0, 1.0 + 5e-6)
    assert RA.same(1000.0, 1000.0005) and not RA.same(1000.0, 1000.01)
    assert RA.same(0.0, 5e-10) and not RA.same(0.0, 5e-9)
    assert RA.same(float("nan"), float("nan")) and not RA.same(1.0, float("nan"))
    assert RA.same(None, None) and not RA.same(None, 0.0) and not RA.same(True, False)
    moved = RA.compare(
        {"a": {"b": 1.0, "c": [1, 2]}, "d": "x", "e": None},
        {"a": {"b": 1.1, "c": [1, 2]}},
    )
    assert [m["name"] for m in moved] == ["a.b", "d"]
    assert moved[0] == {"name": "a.b", "recorded": 1.0, "again": 1.1}


def test_drawdown_at_ten_percent_volatility_does_not_depend_on_scale():
    r = pd.Series(np.random.default_rng(0).normal(0.0, 0.01, 800))
    assert RA.drawdown_at_10_vol(r) == pytest.approx(RA.drawdown_at_10_vol(3 * r))
    assert RA.drawdown_at_10_vol(r) < 0 and RA.drawdown_at_10_vol(r * 0) is None


def test_three_columns_and_nothing_written_outside_out(root):
    _record(root, "made_up_a", row=1)
    before = _listing(root)
    code, out, lines = _run(root)
    assert code == 0, lines
    assert _listing(root) == before
    record = _load(out, "made_up_a")
    assert record["error"] is None and record["differs_from_record"] == []
    recorded, again, now = (record["columns"][k] for k in ("recorded", "again", "now"))
    current = load_factory_config().screen_rules_version()
    assert (recorded["rule_set"], again["rule_set"], now["rule_set"]) == (1, 1, current)
    assert (
        recorded["verdict"] in ("PASS", "FAIL")
        and again["verdict"] == recorded["verdict"]
    )
    assert recorded["gate_verdict"] == recorded["verdict"]
    for col in (recorded, again, now):
        assert col["status"] == "ok"
        assert {"fdr", "baselines", "half_life"} <= set(col["gates"])
        assert (
            col["statistic"]["t"] is not None
            and col["statistic"]["p_adjusted"] is not None
        )
        assert col["max_drawdown_at_10_vol"] < 0
    assert again["net_sharpe"] == pytest.approx(recorded["net_sharpe"])
    assert "nonoverlap" in now["gates"]  # a gate that set 1 does not have
    assert record["vendor"] is False and record["data_files"]
    assert record["code"] == COMMIT and record["ledger_row"] == 1
    summary = json.loads((out / "summary.json").read_text())
    assert summary["listed"] == summary["done"] == 1 and summary["could_not_run"] == []
    assert str(recorded["net_sharpe"])[:6] not in "\n".join(
        lines
    )  # printed lines carry no number of a test


def test_a_recorded_number_that_does_not_come_back_is_listed(root):
    folder = _record(root, "made_up_a", row=1)
    saved = json.loads((folder / "signal_eval.json").read_text())
    saved["primary"]["mean"] += 0.001
    (folder / "signal_eval.json").write_text(json.dumps(saved))
    _, out, _ = _run(root)
    moved = _load(out, "made_up_a")["differs_from_record"]
    assert [m["name"] for m in moved] == ["battery.primary.mean"]
    assert moved[0]["recorded"] - moved[0]["again"] == pytest.approx(0.001)


def test_a_run_goes_on_where_it_stopped(root):
    _record(root, "made_up_a", row=1)
    _run(root)
    path = root / "out" / "made_up_a.json"
    first = path.read_bytes()
    _, _, lines = _run(root)
    assert path.read_bytes() == first and "(kept)" in lines[0]
    _, _, lines = _run(
        root, commit={"commit": "bbb", "dirty": False}
    )  # other code: again
    assert (
        "(kept)" not in lines[0]
        and _load(root / "out", "made_up_a")["code"]["commit"] == "bbb"
    )
    _, _, lines = _run(
        root, commit={"commit": "bbb", "dirty": True}
    )  # local edits: again
    assert "(kept)" not in lines[0]
    _run(root)
    _, _, lines = _run(root, fresh=True)
    assert "(kept)" not in lines[0]
    case = RA.list_cases(_roots(root))[0][0]
    assert RA.finished(root / "out", case, COMMIT, case.spec_hash) is not None
    assert RA.finished(root / "out", case, COMMIT, "another spec hash") is None


def test_a_test_that_cannot_run_does_not_stop_the_others(root):
    broken = _record(root, "made_up_a", row=1)
    _record(root, "made_up_b", row=2, scores=_scores() * -1, trials=2)
    shutil.rmtree(broken / "stages")
    code, out, lines = _run(root)
    assert code == 1
    bad, good = _load(out, "made_up_a"), _load(out, "made_up_b")
    assert bad["error"].startswith("again: FileNotFoundError")
    assert (
        bad["columns"]["recorded"]["status"] == "ok"
        and bad["columns"]["now"]["status"] == "error"
    )
    assert good["error"] is None and good["columns"]["now"]["status"] == "ok"
    assert json.loads((out / "summary.json").read_text())["could_not_run"] == [
        "made_up_a"
    ]
    code, _, lines = _run(root)  # a failed test is tried again, a finished one is kept
    assert code == 1 and sum("(kept)" in x for x in lines) == 1


def test_a_refusal_is_shown_as_refused_before_the_test(root):
    _record(root, "made_up_a", row=1, scope="cross_sectional", scores=_scores(gap=True))
    code, out, lines = _run(root)
    assert code == 0, lines
    record = _load(out, "made_up_a")
    now = record["columns"]["now"]
    assert now["status"] == "refused" and now["verdict"] == RA.REFUSED
    assert "switch" in now["reason"] and now["net_sharpe"] is None
    assert record["for_owner"] is True and "FOR THE OWNER" in lines[0]


def test_explain_switches_off_one_difference_at_a_time(root):
    _record(root, "made_up_a", row=1)
    lines = []
    out = root / "out"
    before = _listing(root)
    assert (
        RA.explain(out, "made_up_a", roots=_roots(root), echo=lines.append) == 0
    ), lines
    assert _listing(root) == before
    variants = {
        v["variant"]: v
        for v in json.loads((out / "made_up_a.explain.json").read_text())["variants"]
    }
    assert "nonoverlap" in variants["now, nothing switched off"]["gates"]
    assert (
        "nonoverlap" not in variants["without non-overlapping t gate (set 2)"]["gates"]
    )
    assert variants["recorded set plus only the G300 rules"]["rule_set"] == 1


def test_each_result_counts_the_etfs_its_recorded_book_holds_short(root):
    """A fact beside the columns, not a gate: a time-series book is short what scores
    below zero. Here: nothing, then one made-up score path below zero."""
    flat = _scores().abs() + 1.0
    one_short = flat.copy()
    one_short.iloc[:, 0] = -1.0
    _record(root, "made_up_long", row=1, scores=flat)
    _record(root, "made_up_short", row=2, scores=one_short, idea="IDEA-051")
    code, out, lines = _run(root)
    assert code == 0, lines
    assert _load(out, "made_up_long")[RA.SHORT_FIELD] == 0
    assert _load(out, "made_up_short")[RA.SHORT_FIELD] == 1
    summary = json.loads((out / "summary.json").read_text())
    assert [r[RA.SHORT_FIELD] for r in summary["rows"]] == [0, 1]
    # futures are not ETFs: the same short book in futures counts none
    book = pd.DataFrame({"AAA": [-1.0]}, index=BUNDLE.curve("carry").index[:1])
    assert RA.etfs_held_short([book]) == 1
    assert RA.etfs_held_short([book], futures=["AAA"]) == 0


def test_the_list_comes_from_the_record(root):
    _record(root, "made_up_a", row=1)
    _record(root, "made_up_b", row=2, idea="IDEA-105", scores=_scores() * -1, trials=2)
    con = sqlite3.connect(root / "ledger.db")
    con.execute(
        "insert into signal_ledger values (3,'look','made_up','h',0.5,'EDA_LOOK','IDEA-017','2020-01-01')"
    )
    con.execute(
        "insert into experiment_ledger values (1,'gone','s','IDEA-001','2026-01-01')"
    )
    con.commit()
    con.close()
    for run, files in (
        ("run_with", ["manifest_snapshot.yaml", "weights.parquet"]),
        ("run_without", []),
    ):
        folder = root / "backtest_runs" / run
        folder.mkdir()
        for name in files or ["manifest_snapshot.yaml"]:
            (folder / name).write_text("x")
    cases, left = RA.list_cases(_roots(root))
    assert [(c.name, c.kind) for c in cases] == [
        ("made_up_a", "screen"),
        ("run_with", "review"),
    ]
    assert len(left) == 3 and all(
        any(x.startswith(start) for x in left)
        for start in ("made_up_b:", "review run_without:", "experiment row 1 (gone):")
    )
    with pytest.raises(ValueError, match="no recorded test"):
        RA._select(cases, ["nothing"])


def test_two_workers(root):
    _record(root, "made_up_a", row=1)
    _record(root, "made_up_b", row=2, scores=_scores() * -1, trials=2)
    code, out, lines = _run(root, workers=2)
    assert code == 0, lines
    assert json.loads((out / "summary.json").read_text())["done"] == 2


# -- the repairs after the second person's review -----------------------------


def _edit(path, change):
    saved = json.loads(path.read_text())
    change(saved)
    path.write_text(json.dumps(saved))


def test_keys_that_only_the_recorded_screen_writes_are_not_differences(root):
    folder = _record(root, "made_up_a", row=1)
    extra = {
        "precheck": {"verdict": "clear"},
        "native_replay": {"signal": {"n_orders": 3}},
        "universe_rules": 2,
        "would_refuse": ["x"],
        "kept_apart": {"reason": "y"},
        "diagnostics": {"a": 1},
        "paper_red_flags": ["z"],
    }
    _edit(folder / "signal_eval.json", lambda saved: saved.update(extra))
    code, out, lines = _run(root)
    assert code == 0, lines
    record = _load(out, "made_up_a")
    assert record["differs_from_record"] == []
    assert set(record["not_compared"]) == {f"battery.{k}" for k in extra}
    assert record["columns"]["now"]["comparable"] is True


def test_the_now_column_is_not_worded_as_a_verdict(root):
    _record(root, "made_up_a", row=1)
    _, out, lines = _run(root)
    now = _load(out, "made_up_a")["columns"]["now"]
    assert now["verdict"] is None and now["gate_verdict"] is None
    assert now["not_a_verdict"] is True
    failed = [k for k, g in now["gates"].items() if not g["passed"]]
    assert now["failed_gates"] == failed
    assert now["gates_today"] == ("not all pass" if failed else "all pass")
    said = lines[0].split("| now:")[1]
    assert "(not a verdict)" in said and "PASS" not in said and "FAIL" not in said
    row = json.loads((out / "summary.json").read_text())["rows"][0]
    assert row["columns"]["now"]["verdict"] is None
    said = []
    RA.explain(out, "made_up_a", roots=_roots(root), echo=said.append)
    assert all("PASS" not in x and "FAIL" not in x for x in said), said
    for v in json.loads((out / "made_up_a.explain.json").read_text())["variants"]:
        assert v["verdict"] is None and v["gates_today"]


def test_now_is_comparable_only_when_the_saved_data_give_the_record_back(root):
    _record(root, "made_up_a", row=1)
    _, out, _ = _run(root)
    now = _load(out, "made_up_a")["columns"]["now"]
    assert now["comparable"] is True
    assert now["control"] == {"reproduces_record": True, "moved": []}
    # an ordinary card: "again" is from raw data, so only "now" reads the saved scores
    folder = root / "signal_runs" / "made_up_a"
    (path,) = folder.glob("*/stages/03_scores/scores.parquet")
    pd.read_parquet(path).shift(1).to_parquet(path)
    case = RA.list_cases(_roots(root))[0][0]
    test = RA.ScreenTest(case, _roots(root))
    _, theirs = test.recorded()
    col = RA.as_today(test.now()[0])
    RA.mark_comparable(col, test.control(theirs))
    assert col["comparable"] is False and "not comparable" in col["reason"]
    names = [m["name"] for m in col["control"]["moved"]]
    assert "battery.portfolios.signal.net.sharpe" in names
    assert "05_portfolio/portfolio_signal" in names
    code, out, lines = _run(root)  # the same through run(): the card starts from scores
    assert code == 0 and "[not comparable]" in lines[0] and "(kept)" not in lines[0]
    summary = json.loads((out / "summary.json").read_text())
    assert summary["not_comparable"] == ["made_up_a"]


def test_a_changed_saved_portfolio_is_listed(root):
    folder = _record(root, "made_up_a", row=1)
    path = folder / "stages" / "05_portfolio" / "portfolio_signal.parquet"
    frame = pd.read_parquet(path)
    frame.iloc[100, 0] += 0.01
    frame.to_parquet(path)
    _, out, _ = _run(root)
    now = _load(out, "made_up_a")["columns"]["now"]
    assert now["comparable"] is False
    assert now["control"]["moved"] == [
        {
            "name": "05_portfolio/portfolio_signal",
            "recorded": "the saved frame",
            "again": f"1 of {len(frame)} rows differ",
        }
    ]


def test_an_outcome_that_differs_in_again_is_for_the_owner(root, monkeypatch):
    _record(root, "made_up_a", row=1)
    real = RA.ScreenTest.again

    def flipped(self):
        col, mine, how = real(self)
        word = "PASS" if col["verdict"] == "FAIL" else "FAIL"
        return {**col, "verdict": word, "gate_verdict": word}, mine, how

    monkeypatch.setattr(RA.ScreenTest, "again", flipped)
    _, out, lines = _run(root)
    record = _load(out, "made_up_a")
    assert record["for_owner"] is True and "again" in record["for_owner_why"]
    assert "FOR THE OWNER (again" in lines[0]


def test_a_summary_counts_only_results_of_this_code_and_spec(root):
    _record(root, "made_up_a", row=1)
    _record(root, "made_up_b", row=2, scores=_scores() * -1, trials=2)
    _run(root)
    _, out, lines = _run(
        root, only=["made_up_a"], commit={"commit": "bbb", "dirty": False}
    )
    summary = json.loads((out / "summary.json").read_text())
    assert summary["done"] == 1 and summary["stale"] == ["made_up_b"]
    assert summary["could_not_run"] == ["made_up_b"]
    assert "could not run 1" in lines[-1]
    assert "columns" not in summary["rows"][1]
    (out / "made_up_b.json").unlink()
    _run(root, only=["made_up_a"])
    summary = json.loads((out / "summary.json").read_text())
    assert summary["not_run"] == summary["could_not_run"] == ["made_up_b"]


class _Dead:
    """A process pool whose workers die."""

    def __init__(self, **_):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def submit(self, *_):
        job = Future()
        job.set_exception(BrokenProcessPool("a child process terminated abruptly"))
        return job


def test_a_dead_worker_is_a_test_that_could_not_run(root, monkeypatch):
    _record(root, "made_up_a", row=1)
    _run(root)  # an older result is there
    monkeypatch.setattr(RA, "ProcessPoolExecutor", _Dead)
    code, out, lines = _run(root, workers=2, fresh=True)
    assert code == 1
    assert _load(out, "made_up_a")["error"].startswith("worker died")
    summary = json.loads((out / "summary.json").read_text())
    assert summary["could_not_run"] == summary["errors"] == ["made_up_a"]
    assert summary["done"] == 0 and "could not run 1" in lines[-1]


def test_a_killed_run_leaves_no_earlier_summary(root, monkeypatch):
    _record(root, "made_up_a", row=1)
    _run(root)

    def killed(self):
        raise KeyboardInterrupt

    monkeypatch.setattr(RA.ScreenTest, "now", killed)
    with pytest.raises(KeyboardInterrupt):
        _run(root, fresh=True)
    assert not (root / "out" / "summary.json").exists()


def test_a_changed_record_or_local_input_is_run_again(root, monkeypatch):
    folder = _record(root, "made_up_a", row=1)
    local = root / "tradable.yaml"
    monkeypatch.setattr("core.universe.LOCAL_LIST_PATH", local)
    _run(root)
    assert "(kept)" in _run(root)[2][0]
    local.write_text("instruments: []")  # the git-ignored list
    assert "(kept)" not in _run(root)[2][0]
    _edit(folder / "signal_eval.json", lambda s: s["primary"].update(mean=0.5))
    _, out, lines = _run(root)
    assert "(kept)" not in lines[0]
    assert _load(out, "made_up_a")["differs_from_record"]
    # a data file that was read and is rewritten since
    data = folder / "stages" / "01_data"
    case = RA.list_cases(_roots(root))[0][0]
    spec_now = RA.spec_hash_now(case)
    assert RA.finished(out, case, COMMIT, spec_now) is not None
    read = [f["path"] for f in _load(out, "made_up_a")["data_files"]]
    assert any(p.startswith(str(data)) for p in read)
    other = root / "lake.parquet"
    other.write_bytes(b"first")
    result = _load(out, "made_up_a")
    result["data_files"] += RA._file_rows([str(other)])
    (out / "made_up_a.json").write_text(json.dumps(result))
    assert RA.finished(out, case, COMMIT, spec_now) is not None
    other.write_bytes(b"revised since")
    assert RA.finished(out, case, COMMIT, spec_now) is None


def test_out_inside_the_record_is_refused(root):
    folder = _record(root, "made_up_a", row=1)
    before = _listing(root)
    for out in (
        root / "signal_runs",
        folder / "stages",
        root / "backtest_runs" / "new",
        root / "specs" / "made_up_a",
        repo_root() / "data_lake" / "rerun",
        repo_root() / "alpha_research" / "research" / "rerun",
    ):
        with pytest.raises(ValueError, match="folder of its own"):
            RA.run(out, roots=_roots(root), commit=COMMIT, echo=lambda _: None)
        with pytest.raises(ValueError, match="folder of its own"):
            RA.explain(out, "made_up_a", roots=_roots(root), echo=lambda _: None)
    assert _listing(root) == before
