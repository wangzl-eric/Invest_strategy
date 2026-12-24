"""The training-period bench (goal G134): its clock, its actions on known answers, its saved results and its page."""

import importlib.util
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

HERE = Path(__file__).resolve().parents[2] / "knowledge/studies/2026-12-13_train_bench"


def load(name):
    spec = importlib.util.spec_from_file_location(f"tb_{name}", HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    import sys

    sys.modules[spec.name] = mod  # dataclasses look their module up
    spec.loader.exec_module(mod)
    return mod


bench, score = load("bench"), load("score")
DAYS = pd.bdate_range("2010-01-04", periods=6)


def test_the_clock_is_the_training_end_and_later_rows_are_refused():
    assert bench.CLOCK == pd.Timestamp("2021-12-31")
    ok = pd.Series([1.0], index=pd.DatetimeIndex(["2021-12-31"]))
    assert bench.locked(ok) is ok
    with pytest.raises(ValueError, match="2021-12-31"):
        bench.locked(pd.Series([1.0], index=pd.DatetimeIndex(["2022-01-03"])))
    with pytest.raises(ValueError):
        bench.from_dates(
            [["2021-12-30", "2022-01-03"]], pd.bdate_range("2021-12-01", "2021-12-31")
        )


def test_saved_results_stop_at_the_clock():
    f = pd.read_csv(HERE / "results/daily.csv.gz", index_col="date", parse_dates=True)
    assert f.index.max() <= bench.CLOCK
    run = json.loads((HERE / "results/run.json").read_text())
    assert run["clock"] == "2021-12-31"
    for rows in run["alarms"].values():
        assert all(x["on"] <= run["clock"] for x in rows)


def test_hedge_is_bought_at_the_open_held_in_shares_and_sold_at_the_open():
    bars = pd.DataFrame(
        {
            "open": [10, 10, 12, 11, 11, 11],
            "close": [10, 11, 12, 11, 11, 11],
            "ret": [0, 0.1, 12 / 11 - 1, 11 / 12 - 1, 0, 0],
        },
        index=DAYS,
        dtype=float,
    )
    flat, zero = pd.Series(0.0, index=DAYS), pd.Series(0.0, index=DAYS)

    def fee(share, price):
        return 0.0

    net, part = bench.add_hedge(flat, flat, [(1, 3)], 0.01, bars, fee, zero, 0.0)
    # bought at 10, sold at 11: 1% of NAV earns 10%
    assert (1 + net).prod() - 1 == pytest.approx(0.001, abs=1e-12)
    assert part.iloc[[0, 4, 5]].abs().max() == 0
    dear, _ = bench.add_hedge(
        flat, flat, [(1, 3)], 0.01, bars, lambda s, p: s * 0.001, zero, 0.0
    )
    assert (net - dear).sum() == pytest.approx(0.01 * 0.001 * 2.1, rel=1e-2)


def day(base, ratio, past=None):
    b = pd.Series(base, dtype=float)
    return bench.Day(DAYS[1], DAYS[0], b, b, lambda d: past, pd.Series(ratio))


def test_two_steps_halves_then_clears():
    base = {"LQD": 0.1, "HYG": 0.1, "EMB": 0.1, "TIP": 0.1, "IEF": 0.2, "SPY": 0.1}
    half = bench.two_steps(day(base, [1.0, 1.05]))
    assert half["LQD"] == half["TIP"] == 0.05 and half["SPY"] == 0.1
    gone = bench.two_steps(day(base, [1.0, 1.12, 1.01]))
    assert gone[bench.FUNDS].sum() == 0 and gone["IEF"] == 0.2


def test_credit_is_swapped_for_the_same_volatility_of_treasuries():
    r = np.tile([0.01, -0.01], 40)
    past = pd.DataFrame({"LQD": r, "HYG": r, "EMB": r, "IEF": r / 2, "SPY": r})
    out = bench.credit_to_treasuries(
        day({"LQD": 0.1, "HYG": 0.1, "EMB": 0.1, "IEF": 0.2, "SPY": 0.1}, [1.0], past)
    )
    assert out[bench.CREDIT].sum() == 0 and out["SPY"] == 0.1
    assert out["IEF"] == pytest.approx(0.2 + 0.6)


def test_deep_alarm_waits_for_the_line_and_lasts_twenty_sessions():
    days = pd.bdate_range("2012-01-02", periods=90)
    r = pd.Series(0.9, index=days)
    r.iloc[10], r.iloc[14] = 1.02, 1.11  # inside the ten sessions
    r.iloc[50], r.iloc[65] = 1.02, 1.0  # never reaches the line
    assert bench.spells(bench.deep_alarm(r)) == [(14, 34)]


def test_the_log_keeps_one_definition_per_name(tmp_path, monkeypatch):
    monkeypatch.setattr(bench, "LOG", tmp_path / "log.jsonl")
    line = {"run": "X|trend", "changed": "a", "number": "1"}
    bench.record(line)
    bench.record(line)
    assert len(bench.logged_runs()) == 1
    with pytest.raises(ValueError, match="another definition"):
        bench.record({**line, "changed": "b"})


def test_both_yardsticks_are_met_and_a_curve_minus_itself_is_zero():
    rng = np.random.default_rng(1)
    days = pd.bdate_range("2015-01-01", "2018-12-31")
    f = pd.DataFrame(
        rng.normal(3e-4, 0.006, (len(days), 3)),
        index=days,
        columns=["x", "60/40", "SPY"],
    )
    f["cash"] = 1e-5
    f["y"] = f["x"]
    seen, drawn = score.score(f, ["x", "y"], paths=20)
    assert seen["x"]["vol10"]["vol"] == pytest.approx(0.10)
    assert seen["x"]["dd10"]["max_dd"] == pytest.approx(-0.10, abs=1e-4)
    sd = (f["x"] - f["cash"]).std() * np.sqrt(252)
    assert seen["x"]["raw"]["vol"] == pytest.approx(sd)
    d = score.differences(seen, drawn, [("y", "x")])["y"]["vol10"]["excess"]
    assert d[:3] == [0, 0, 0]


def test_the_cuts_take_out_the_whole_event():
    days = pd.bdate_range("2008-01-01", "2021-12-31")
    f = pd.DataFrame({"x": 0.0}, index=days)
    cut = score.cut_out(f, "neither").index
    assert not (cut.year == 2020).any()
    assert not ((cut >= "2008-09-01") & (cut <= "2008-11-30")).any()
    assert len(score.cut_out(f, "all")) == len(f)


def test_every_logged_run_has_a_curve_a_score_and_a_place_on_the_page():
    runs = bench.logged_runs()
    res = json.loads((HERE / "results/score.json").read_text())
    page = (HERE / "bench.html").read_text()
    data = page[page.index("const D={") + 8 :].split(";\nconst COL", 1)[0]
    data = json.loads(data)
    assert {x["run"] for x in runs} == {
        f"{r.key}|{b}" for r in bench.ROWS for b in bench.BOOKS
    }
    # figures 1 to 4 are the shared book chart (G139): each carries its own dates and curves
    charts = [
        json.JSONDecoder().raw_decode(page, at)[0]
        for at in (m.start() for m in re.finditer(r'\{"dates":\[', page))
    ]
    drawn = {b["key"] for c in charts for b in c["books"]}
    for x in runs:
        assert x["run"] in drawn and x["run"] in data["name"]
        for sample in score.SAMPLES:
            assert x["run"] in res["samples"][sample]["minus_baseline"]
    assert len(charts) == 4 and all(max(c["dates"]) <= "2021-12-31" for c in charts)
