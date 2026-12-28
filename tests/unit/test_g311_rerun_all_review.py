"""G311: the review and conditional-test columns of rerun-all, on made-up data only."""

import json
import sqlite3

import numpy as np
import pandas as pd
import pytest
import yaml

from alpha_research.backtests.strategies.manifest import load_manifest
from alpha_research.factory import config as factory_config_module
from alpha_research.pool.registry import PoolRegistry
from alpha_research.research_pack import rerun as RR
from alpha_research.research_pack import rerun_all as RA
from alpha_research.review import pipeline as P
from alpha_research.review.engine import run_weights_backtest
from alpha_research.signals.condition import condition
from alpha_research.signals.ledger import SignalLedger
from alpha_research.signals.store import SIGNAL_RUNS_ENV
from core.universe import TradableRegistry
from tests.unit.signal_fixtures import cleared, market
from tests.unit.test_g311_rerun_all import _listing, _load, _roots, _run, root
from tests.unit.test_research_pack_part2 import CLOCK, _book_spec
from tests.unit.test_review_pipeline import (
    _macro_loader,
    _make_manifest,
    _price_loader_factory,
)

pytestmark = [pytest.mark.unit, pytest.mark.usefixtures("record_under_live_rule_sets")]

__all__ = ["root"]  # the fixture of the first test file

PRICES = _price_loader_factory()
GATE_WORDS = ("PASS", "REVISE", "KILL")


def _no_rate(series_ids, start, end, index):
    return {}


def _deny(rules):
    """A list without XLK: the book holds it, so the review cannot call it tradable."""
    return TradableRegistry(["XLF", "XLE", "XLV"], rules=rules)


@pytest.fixture
def loaders(monkeypatch):
    monkeypatch.setattr(P, "default_price_loader", PRICES)
    monkeypatch.setattr(P, "default_macro_loader", _macro_loader)


def _review(root, monkeypatch, request, test_db, *, macro=_macro_loader, **kw):
    """A made-up formal review recorded under rule set 1, then the live config again."""
    old = request.getfixturevalue("rule_set_1_config_path")
    live = factory_config_module.CONFIG_PATH
    monkeypatch.setattr(factory_config_module, "CONFIG_PATH", old)
    manifest = _make_manifest(**kw.pop("manifest", {}))
    result = P.run_review(
        manifest,
        output_dir=str(root / "backtest_runs"),
        price_loader=PRICES,
        macro_loader=macro,
        pool=PoolRegistry(session=test_db),
        tearsheet=False,
        **kw,
    )
    monkeypatch.setattr(factory_config_module, "CONFIG_PATH", live)
    run = root / "backtest_runs" / result["run_id"]
    con = sqlite3.connect(root / "ledger.db")
    con.execute("alter table experiment_ledger add column verdict text")
    con.execute(
        "insert into experiment_ledger values (1,?,?,?,?,?)",
        (
            run.name,
            manifest.strategy_id,
            "IDEA-001",
            "2026-01-01",
            result["verdict"],
        ),
    )
    con.commit()
    con.close()
    return run


def _inputs(run):
    """The data and target weights the made-up review was run on."""
    manifest = load_manifest(run / "manifest_snapshot.yaml")
    window = json.loads((run / "data_lineage.json").read_text())["window"]
    data = P.load_review_data(
        manifest,
        factory_config_module.load_factory_config(),
        start=window["start"],
        end=window["research_end"],
        price_loader=PRICES,
        macro_loader=_macro_loader,
    )
    return data, P.review_weights(manifest, data["prices"], data["macro"])[0]


def _stages(run):
    """Save the review's inputs the way a staged review holds them."""
    inputs, target = _inputs(run)
    data, scores = run / "stages" / "01_data", run / "stages" / "03_scores"
    data.mkdir(parents=True)
    scores.mkdir(parents=True)
    inputs["prices"].to_parquet(data / "prices.parquet")
    inputs["rf_daily"].rename("rf").to_frame().to_parquet(data / "rf_daily.parquet")
    target.to_parquet(scores / "target_weights.parquet")


@pytest.mark.parametrize("limit", ["FORCED", "NON_TRADABLE"])
def test_a_review_keeps_its_recorded_verdict_beside_its_gate_verdict(
    root, loaders, monkeypatch, request, test_db, limit
):
    if limit == "FORCED":
        monkeypatch.setattr(P, "default_macro_loader", _no_rate)
        run = _review(root, monkeypatch, request, test_db, macro=_no_rate, force=True)
    else:
        monkeypatch.setattr(P, "_default_tradable_registry", _deny)
        run = _review(root, monkeypatch, request, test_db)
    gates = json.loads((run / "gates.json").read_text())
    assert gates["verdict"] == limit and gates["gate_verdict"] in GATE_WORDS
    before = _listing(root)
    code, out, lines = _run(root)
    assert code == 0, lines
    assert _listing(root) == before
    record = _load(out, run.name)
    recorded, again, now = (record["columns"][k] for k in ("recorded", "again", "now"))
    for col in (recorded, again):
        assert col["verdict"] == limit
        assert col["gate_verdict"] == gates["gate_verdict"]
    assert record["differs_from_record"] == []
    assert "again" not in record["for_owner_why"]
    assert f"recorded={limit} (gates {gates['gate_verdict']})" in lines[0]
    # today's column: the same limit applies, and no verdict word stands in it
    assert now["verdict"] is None and now["gate_verdict"] is None
    assert now["rule_set"] == 5 and now["limits"]
    assert "XLK" not in " ".join(now["limits"])  # counts, never the names
    said = lines[0].split("| now:")[1].split("FOR THE OWNER")[0]
    assert not any(w in said for w in (*GATE_WORDS, limit))
    assert "a limit outside the gates applies" in said


def test_a_limit_that_applies_today_is_for_the_owner(
    root, loaders, monkeypatch, request, test_db
):
    run = _review(root, monkeypatch, request, test_db)
    word = json.loads((run / "gates.json").read_text())["verdict"]
    assert word in GATE_WORDS
    monkeypatch.setattr(P, "_default_tradable_registry", _deny)
    _, out, lines = _run(root)
    record = _load(out, run.name)
    assert record["columns"]["again"]["verdict"] == "NON_TRADABLE"
    assert record["columns"]["again"]["gate_verdict"] == word
    assert record["for_owner_why"] == ["again", "now"]
    assert [d["name"] for d in record["differs_from_record"]] == ["verdict"]
    assert f"again=NON_TRADABLE (gates {word})" in lines[0]
    assert record["columns"]["now"]["limits"] == [
        "instruments held that are not tradable: 1"
    ]


def test_review_now_is_comparable_only_on_inputs_that_give_the_record_back(
    root, loaders, monkeypatch, request, test_db
):
    run = _review(root, monkeypatch, request, test_db)
    # no stages: no cash rate was saved, so "now" cannot stand for the run
    _, out, lines = _run(root)
    record = _load(out, run.name)
    now = record["columns"]["now"]
    assert now["comparable"] is False and "no cash rate was saved" in now["reason"]
    assert "[not comparable]" in lines[0]
    lineage = json.loads((run / "data_lineage.json").read_text())["window"]
    assert record["window"] == {
        "start": lineage["start"],
        "end": lineage["research_end"],
        "note": None,
    }
    _stages(run)
    _, out, _ = _run(root)
    now = _load(out, run.name)["columns"]["now"]
    assert now["control"] == {"reproduces_record": True, "moved": []}
    assert now["comparable"] is True
    path = run / "stages" / "03_scores" / "target_weights.parquet"
    pd.read_parquet(path).shift(5).fillna(0.0).to_parquet(path)
    _, out, _ = _run(root)
    now = _load(out, run.name)["columns"]["now"]
    assert now["comparable"] is False
    names = [m["name"] for m in now["control"]["moved"]]
    assert "metrics.sharpe_ratio" in names and "daily_returns.parquet" in names


def test_a_review_without_lineage_states_the_window_it_used(
    root, loaders, monkeypatch, request, test_db
):
    run = _review(root, monkeypatch, request, test_db)
    (run / "data_lineage.json").unlink()
    _, out, _ = _run(root)
    window = _load(out, run.name)["window"]
    last = RA._indexed(pd.read_parquet(run / "daily_returns.parquet")).index.max()
    assert window["end"] == str(last.date()) and window["start"]
    assert "predates the research clock" in window["note"]
    row = json.loads((out / "summary.json").read_text())["rows"][0]
    assert row["window"] == window


@pytest.mark.parametrize("convention,bars", [("t_close", 1), ("t+1_open", 2)])
def test_saved_positions_are_not_delayed_a_second_time(
    root, loaders, monkeypatch, request, test_db, convention, bars
):
    """An early review saved no stages: ``weights.parquet`` holds positions, which
    already carry the delay between a target and its fill."""
    rebalance = {"frequency": "monthly", "execution_convention": convention}
    run = _review(
        root, monkeypatch, request, test_db, manifest={"rebalance": rebalance}
    )
    case = RA.list_cases(_roots(root))[0][0]
    test = RA.ReviewTest(case, _roots(root))
    _, rf, target, up = test._saved_inputs()
    held = RA._indexed(pd.read_parquet(run / "weights.parquet"))
    again = run_weights_backtest(target, up, shift_bars=bars).weights
    pd.testing.assert_frame_equal(
        again.loc[held.index, held.columns], held, check_freq=False, check_names=False
    )
    assert rf is None
    said = "no open prices were saved: fills approximated by a 2-bar shift"
    assert (said in test.caveats()) is (convention == "t+1_open")
    assert "no cash rate was saved" in test.caveats()


@pytest.mark.parametrize("missing", ["opens.parquet", "trial_ledger.json"])
def test_a_missing_saved_input_of_a_review_fails_loudly(
    root, loaders, monkeypatch, request, test_db, missing
):
    at_open = {"frequency": "monthly", "execution_convention": "t+1_open"}
    run = _review(root, monkeypatch, request, test_db, manifest={"rebalance": at_open})
    _stages(run)  # without opens.parquet
    if missing == "trial_ledger.json":
        prices = RA._indexed(pd.read_parquet(run / "prices.parquet"))
        prices.to_parquet(run / "stages" / "01_data" / "opens.parquet")
        (run / "trial_ledger.json").unlink()
    code, out, lines = _run(root)
    assert code == 1, lines
    record = _load(out, run.name)
    assert missing in record["error"]
    assert record["columns"]["now"]["status"] == "error"


def test_a_conditional_test_through_run(root, monkeypatch, request, test_db):
    old = request.getfixturevalue("rule_set_1_config_path")
    live = factory_config_module.CONFIG_PATH
    monkeypatch.setattr(factory_config_module, "CONFIG_PATH", old)  # to record
    monkeypatch.setenv(SIGNAL_RUNS_ENV, str(root / "signal_runs"))
    spec = _book_spec()
    folder = root / "conditions" / spec.condition_id
    folder.mkdir(parents=True)
    path = folder / "condition.yaml"
    path.write_text(yaml.safe_dump(spec.model_dump(mode="json")))
    result = condition(
        path,
        clock=CLOCK,
        ledger=SignalLedger(session=test_db),
        bundle=market(),
        require_commit=False,
        precheck=cleared(path),
    )
    assert result["verdict"] in ("PASS", "FAIL") and result["precheck"]
    monkeypatch.setattr(factory_config_module, "CONFIG_PATH", live)
    con = sqlite3.connect(root / "ledger.db")
    con.execute(
        "insert into signal_ledger values (1,?,?,?,?,?,?,?)",
        (
            spec.condition_id,
            result["family"],
            result["spec_hash"],
            result["primary"]["p_one_sided"],
            result["verdict"],
            "IDEA-001",
            result["research_clock"],
        ),
    )
    con.commit()
    con.close()
    real = RR._replay
    monkeypatch.setattr(RR, "_replay", lambda p, bundle=None: real(p, market()))
    before = _listing(root)
    code, out, lines = _run(root)
    assert code == 0, lines
    assert _listing(root) == before
    record = _load(out, spec.condition_id)
    recorded, again, now = (record["columns"][k] for k in ("recorded", "again", "now"))
    assert record["kind"] == "condition" and record["again_how"] == "from raw data"
    assert recorded["verdict"] == again["verdict"] == result["verdict"]
    assert record["differs_from_record"] == []
    assert "battery.precheck" in record["not_compared"]
    assert now["verdict"] is None and now["comparable"] is True
    assert now["gates_today"] == (
        "all pass" if result["verdict"] == "PASS" else "not all pass"
    )
    assert now["outcome_differs"] is False and record["for_owner"] is False
    assert again["statistic"]["value"] == pytest.approx(recorded["statistic"]["value"])


#: ZZZ is a made-up instrument. Under universe version 1 the made-up list lacks it, so it
#: carries a made-up minimum hold; under a later version no list and no hold apply.
MADE_UP = ["AAA", "ZZZ"]


def made_up_weights(prices, macro, params):
    """A made-up book that moves weight into ZZZ and out again, month by month."""
    zzz = np.where(prices.index.month % 2 == 0, 0.8, 0.2)
    return pd.DataFrame({"AAA": 1.0 - zzz, "ZZZ": zzz}, index=prices.index)


def _made_up_manifest():
    return {
        "universe": list(MADE_UP),
        "entrypoint": f"{__name__}:made_up_weights",
        "params": {},
    }


def _made_up_registry(rules):
    if rules.local_list:
        return TradableRegistry(
            ["AAA"], MADE_UP, min_hold_days_off_list=200, rules=rules
        )
    return TradableRegistry(MADE_UP, MADE_UP, rules=rules)


def test_todays_column_of_a_review_takes_todays_universe_rules(
    root, loaders, monkeypatch, request, test_db, tmp_path
):
    monkeypatch.setattr(P, "_default_tradable_registry", _made_up_registry)
    run = _review(root, monkeypatch, request, test_db, manifest=_made_up_manifest())
    _stages(run)
    # the known answer: the same review where nothing has to be held
    live = factory_config_module.CONFIG_PATH
    monkeypatch.setattr(
        factory_config_module,
        "CONFIG_PATH",
        request.getfixturevalue("rule_set_1_config_path"),
    )
    free = P.run_review(
        _make_manifest(**_made_up_manifest()),
        output_dir=str(tmp_path / "free"),
        price_loader=PRICES,
        macro_loader=_macro_loader,
        pool=PoolRegistry(session=test_db),
        tradable_registry=TradableRegistry.allow_all(),
        tearsheet=False,
        register=False,
        use_ledger=False,
    )
    monkeypatch.setattr(factory_config_module, "CONFIG_PATH", live)
    metrics = tmp_path / "free" / free["run_id"] / "metrics.json"
    answer = json.loads(metrics.read_text())["sharpe_ratio"]

    code, out, lines = _run(root)
    assert code == 0, lines
    record = _load(out, run.name)
    recorded, again, now = (record["columns"][k] for k in ("recorded", "again", "now"))
    assert not RA.same(recorded["net_sharpe"], answer)  # the made-up hold bites
    assert again["net_sharpe"] == pytest.approx(recorded["net_sharpe"])  # its own rules
    assert now["net_sharpe"] == pytest.approx(answer)  # today's: no minimum hold
    assert now["limits"] == [] and now["comparable"] is True
    assert record[RA.SHORT_FIELD] == 0


def test_todays_limits_of_a_review_count_the_etfs_held_short(root):
    config = factory_config_module.load_factory_config()
    manifest = _make_manifest(universe_rules=config.universe_version())
    weights = pd.DataFrame(
        {"XLK": [-0.5, 0.0], "XLF": [0.5, 0.5], "XLE": [0.5, -0.1]},
        index=pd.bdate_range("2022-01-03", periods=2),
    )
    case = RA.Case("made_up", "review", [], root, "h", None, row={})
    verdict, limits = RA.ReviewTest(case, _roots(root))._limits(
        manifest, config, weights, "KILL", []
    )
    assert verdict == "NON_TRADABLE" and limits == ["ETFs held short: 2"]


def _pool_record(root, named_run):
    """A made-up review whose record names one of two saved runs of a pool strategy,
    by the correlation of its own returns with that run."""
    idx = pd.bdate_range("2022-01-03", periods=200)
    rng = np.random.default_rng(7)
    runs = {
        name: pd.Series(rng.normal(0.0, 0.01, len(idx)), index=idx, name="returns")
        for name in ("early", "late", "mine")
    }
    for name, series in runs.items():
        folder = root / "backtest_runs" / name
        folder.mkdir()
        series.to_frame().to_parquet(folder / "daily_returns.parquet")
    mine = root / "backtest_runs" / "mine"
    corr = 0.999 if named_run is None else runs["mine"].corr(runs[named_run])
    (mine / "spanning.json").write_text(
        json.dumps({"regressors": ["ew_baseline", "pool:made_up_pool"]})
    )
    (mine / "correlations.json").write_text(
        json.dumps({"pairwise": {"made_up_pool": float(corr)}})
    )
    con = sqlite3.connect(root / "ledger.db")
    for i, (name, day) in enumerate((("early", "01"), ("late", "02"))):
        con.execute(
            "insert into experiment_ledger values (?,?,?,?,?)",
            (i, name, "made_up_pool", "IDEA-001", f"2026-01-{day}"),
        )
    con.commit()
    con.close()
    case = RA.Case("mine", "review", [], mine, "h", None, row={"created_at": "2026-02"})
    return RA.ReviewTest(case, _roots(root)), runs


def test_the_pool_run_is_the_one_the_record_names_not_the_last_one(root):
    test, runs = _pool_record(root, "early")
    streams = test._pool_streams()
    np.testing.assert_array_equal(streams["made_up_pool"].values, runs["early"].values)
    assert test.pool_unnamed == [] and test.pool_note() is None


def test_a_record_that_names_no_pool_run_says_so(root, monkeypatch):
    test, _ = _pool_record(root, None)
    assert test._pool_streams() == {}
    assert test.pool_unnamed == ["made_up_pool"]
    assert "names no one saved run" in test.pool_note()
    # and today's column is marked not comparable, with that reason
    monkeypatch.setattr(
        test, "_saved_inputs", lambda: (pd.DataFrame(), pd.Series(dtype=float), 0, 0)
    )
    monkeypatch.setattr(test, "_open_fills", lambda: False)
    assert test.caveats() == [test.pool_note()]
    # a record with no alpha test names no run at all
    (test.case.folder / "spanning.json").unlink()
    assert test._pool_streams() == {} and test.pool_unnamed == ["made_up_pool"]
