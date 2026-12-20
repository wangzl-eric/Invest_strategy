# 2026-12-15: created by researcher base-book-components (lead goal G136).
"""The flow-feature exploration (knowledge/studies/2026-12-15_flow_features_exploration) on made-up data."""

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

STUDIES = Path(__file__).resolve().parents[2] / "knowledge" / "studies"
HERE = STUDIES / "2026-12-15_flow_features_exploration"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


fl = _load(HERE / "flow.py", "g136_flow")


def _rows(days: pd.DatetimeIndex, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    n = len(days)
    volume = rng.uniform(1e5, 2e5, n)
    return pd.DataFrame(
        {
            "date": days,
            "volume": volume,
            "signed_volume": volume * rng.normal(0, 0.1, n),
            "vpin": rng.uniform(0.1, 0.4, n),
            "last_hour_return": rng.normal(0, 0.002, n),
            "realized_vol_ratio": rng.lognormal(0, 0.3, n),
            "day_return": rng.normal(0, 0.008, n),
            "overnight_return": rng.normal(0, 0.005, n),
        }
    )


DAYS = pd.bdate_range("2015-01-01", periods=700)


def _tables() -> dict:
    return {r: _rows(DAYS, i) for i, r in enumerate(("ES", "ZN", "GC", "CL"))}


class TestFeatures:
    def test_a_close_never_sees_its_own_row_or_a_later_one(self):
        tables, at = _tables(), 500
        before = fl.panel(tables, DAYS)
        late = {r: t.copy() for r, t in tables.items()}
        for t in late.values():  # the row of session 500 and everything after it
            t.loc[at:, t.columns != "date"] *= 7.0
        after = fl.panel(late, DAYS)
        for g in fl.GROUPS:
            pd.testing.assert_frame_equal(before[g].iloc[: at + 1], after[g].iloc[: at + 1])  # fmt: skip
            assert not before[g].iloc[at + 1].equals(after[g].iloc[at + 1])

    def test_missing_rows_are_not_filled(self):
        tables = _tables()
        for c in ("signed_volume", "vpin"):
            tables["ES"].loc[600:602, c] = np.nan  # three of five: too few left
        x = fl.panel(tables, DAYS)["stocks"]
        # row 602 is what session 603 knows; three rows with a value are back at row 605
        assert np.isnan(x["vpin"].iloc[603]) and np.isfinite(x["vpin"].iloc[604])
        assert x["sell5"].iloc[603:606].isna().all()
        assert np.isfinite(x["sell5"].iloc[[602, 606]]).all()
        # a session without any row counts as a missing one
        tables = _tables()
        tables["ES"] = tables["ES"].drop(index=[600, 601, 602])
        assert np.isnan(fl.panel(tables, DAYS)["stocks"]["sell5"].iloc[603])

    def test_five_day_selling_by_hand(self):
        t = _rows(DAYS)
        w = t.iloc[300:305]
        raw = fl.raw_features(t, DAYS)
        assert raw["sell5"].iloc[304] == pytest.approx(-w["signed_volume"].sum() / w["volume"].sum())  # fmt: skip
        gap = (w["day_return"] - w["overnight_return"]).mean()
        assert raw["day5"].iloc[304] == pytest.approx(-gap)
        z = fl.against_own_past(raw[["vpin"]])["vpin"].iloc[304]
        past = t["vpin"].iloc[52:304]
        assert z == pytest.approx((t["vpin"].iloc[304] - past.mean()) / past.std())

    def test_flight_is_turned_around_for_treasuries(self):
        x = fl.panel(_tables(), DAYS)
        a, b = x["stocks"]["flight5"], x["treasuries"]["flight5"]
        pd.testing.assert_series_equal(a, -b)


class TestCases:
    def test_fall_day_and_outcome_by_hand(self):
        rng = np.random.default_rng(3)
        r = rng.normal(0, 0.01, 300)
        r[200:203] = [-0.02, -0.03, -0.02]
        close = pd.DataFrame({"A": 100 * np.exp(np.cumsum(r))}, index=DAYS[:300])
        on, depth, normal = fl.fall_days(close)
        sd = pd.Series(np.diff(np.log(close["A"]), prepend=np.nan)).iloc[137:200].std()
        assert normal["A"].iloc[202] == pytest.approx(sd)
        assert depth["A"].iloc[202] == pytest.approx(0.07 / (sd * np.sqrt(3)))
        assert bool(on["A"].iloc[202]) and not bool(on["A"].iloc[199])
        rf = pd.Series(0.0001, index=close.index)
        got = fl.traded_return(close, rf, 10)["A"].iloc[202]
        want = close["A"].iloc[213] / close["A"].iloc[203] - 1.0001**10
        assert got == pytest.approx(want)
        assert fl.traded_return(close, rf, 10)["A"].iloc[-11:].isna().all()

    def test_separate_falls(self):
        assert fl.separate(np.array([5, 6, 7, 18, 40, 41])) == 3
        assert fl.separate(np.array([5, 15, 25])) == 1


def _world(strength: float, seed: int, n: int = 1500):
    """Four groups with 120 cases each and one slow feature that moves the outcome by ``strength``."""
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2011-01-03", periods=n)
    x, parts = {}, []
    for g in fl.GROUPS:
        e = rng.normal(size=(n, 3))
        v = pd.DataFrame(e).ewm(span=5).mean().to_numpy()
        x[g] = (v - v.mean(0)) / v.std(0)
        at = np.sort(rng.choice(n, 120, replace=False))
        y = -strength * x[g][at, 1] + np.sqrt(1 - strength**2) * rng.normal(size=120)
        parts.append(pd.DataFrame({"at": at, "g": g, "y": y}))
    d = pd.concat(parts)
    a = [d[k].to_numpy() for k in ("at", "g", "g", "y", "y")]
    return x, fl.Cases(a[0], a[1].astype(str), a[2].astype(str), a[3], a[4], days)


class TestLuck:
    def test_a_planted_relation_is_found_and_noise_is_not(self):
        x, c = _world(0.35, 1)
        got = fl.luck(x, c, step=10)
        assert got["best"] == 1 and got["mean"][1] < 0 and got["luck"] <= 0.025
        share = [fl.luck(*_world(0.0, s), step=10)["luck"] for s in range(20)]
        assert 0.25 < np.mean(share) < 0.75 and np.mean(np.array(share) <= 0.1) <= 0.3

    def test_a_year_is_judged_by_the_other_years_only(self):
        x, c = _world(0.35, 1)
        flag, used = fl.years_left_out(x, c)
        year = 2013
        other = {g: v.copy() for g, v in x.items()}
        hit = c.date.year == year
        y = c.y.copy()
        y[hit] = -y[hit]  # the year's own outcomes change nothing in its flags
        flag2, used2 = fl.years_left_out(other, fl.Cases(c.at, c.group, c.fund, y, c.pct, c.days))  # fmt: skip
        np.testing.assert_array_equal(flag[hit], flag2[hit])
        pick = [u for u in used if u["year"] == year] + [u for u in used2 if u["year"] == year]  # fmt: skip
        assert pick[0]["medians"] == pick[1]["medians"]


class TestGate:
    def test_the_recorded_rule_gives_the_recorded_exits(self):
        """With the ratio and 1.10 the rule is the bench's ``deep`` alarm, on a made-up ratio."""
        bench = _load(STUDIES / "2026-12-13_train_bench" / "bench.py", "g134_bench_test")  # fmt: skip
        rng = np.random.default_rng(8)
        days = pd.bdate_range("2008-06-06", periods=1500)
        walk = 0.95 + pd.Series(rng.normal(0, 0.02, 1500)).ewm(span=15).mean() * 15
        ratio = pd.Series(walk.to_numpy(), index=days)
        want = [a for a, _ in bench.spells(bench.deep_alarm(ratio))]
        alarms, r = [], ratio.to_numpy()
        for i in np.flatnonzero(r >= 1):
            if (not alarms or i - alarms[-1] >= 21) and i + 21 < len(r):
                alarms.append(int(i))
        got = [t for t, _ in fl.act_on(r, 1.10, np.array(alarms))]
        assert got == want and len(got) > 3

    def test_same_number_of_exits(self):
        rng = np.random.default_rng(2)
        v = pd.Series(rng.normal(size=2000)).ewm(span=5).mean().to_numpy()
        alarms = np.arange(50, 1900, 60)
        line, got = fl.same_number(v, alarms, 9)
        assert len(got) == 9 and all(v[t] >= line for t, _ in got)

    def test_f_without_the_best_episode(self):
        rows = np.array([10, 40, 200, 400, 600])
        paid = np.array([3.0, 2.0, -1.0, 2.0, -1.0])  # the first two are one episode
        assert fl.without_the_best(rows, paid) == pytest.approx(1.0)


def test_the_stop_is_scored_on_pairs_of_one_year_only():
    tables = _load(HERE / "tables.py", "g136_tables")
    rng = np.random.default_rng(3)
    year, score, bad = (
        rng.integers(2011, 2015, 200),
        rng.normal(size=200),
        rng.random(200) < 0.4,
    )
    won = pairs = 0.0
    for i in np.flatnonzero(bad):
        for j in np.flatnonzero(~bad & (year == year[i])):
            won, pairs = won + (score[i] > score[j]), pairs + 1
    assert tables.auc_in_years(score, bad, year) == pytest.approx(won / pairs)
    moved = score + 10.0 * (year - 2011)  # knowing which year was bad earns nothing
    assert tables.auc_in_years(moved, bad, year) == pytest.approx(won / pairs)


def test_what_a_stop_has_to_know():
    tb = _load(HERE / "tables.py", "g136_tables")
    pct = np.array([-4.0, -2.0, 3.0, 3.0, 3.0])
    got = tb.what_it_takes(pct, cost=0.5)
    assert got["lost"] == 0.4 and got["loss"] == 3.0 and got["gain"] == 3.0
    assert got["sell_all"] == pytest.approx(-0.6 - 0.5)
    # knowing every fall saves the loss less the cost, on the two days in five that lose
    assert got["areas"]["1.00"] == {"pays": pytest.approx(0.4 * 2.5), "sold": 0.4}
    # it must be right 0.6 * 3.5 / (0.4 * 2.5) times as often as wrong
    assert got["right_to_wrong"] == pytest.approx(2.1)
    pays = [v["pays"] for v in got["areas"].values()]
    assert pays == sorted(pays) and 0 <= pays[0] < 0.01


def test_more_falls_show_a_smaller_edge():
    tb = _load(HERE / "tables.py", "g136_tables")
    few, more = tb.area_seen(61, 0.36), tb.area_seen(165, 0.36)
    assert 0.5 < more < few < 1
    # drawn by chance alone, the share of rightly ordered pairs passes the 5% line one time in twenty
    rng, at = np.random.default_rng(0), int(0.36 * 165)
    line = 0.5 + (more - 0.5) * 1.6449 / (1.6449 + 0.8416)
    year = np.zeros(165, int)
    bad = np.arange(165) < at
    luck = [tb.auc_in_years(rng.random(165), bad, year) > line for _ in range(2000)]
    assert np.mean(luck) == pytest.approx(0.05, abs=0.015)
    later = tb.new_years(22, 0.36)
    assert 0.067 / 4 < later["passes"]["0.56"] < later["passes"]["0.65"] < 0.5
    # with the falls of a century in place of 22 the same stop would pass almost always
    assert tb.new_years(550, 0.36)["passes"]["0.65"] > 0.99


def test_the_study_stays_in_the_training_period():
    log = HERE / "sandbox_log.jsonl"
    if not log.exists():
        pytest.skip("no look taken yet")
    lines = [json.loads(x) for x in log.read_text().splitlines()]
    assert lines and all(x["data_to"] == "2021-12-31" for x in lines)
