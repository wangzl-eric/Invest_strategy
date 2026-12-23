# 2026-12-15: created by researcher base-book-components (lead goal G137).
"""The best-book study (knowledge/studies/2026-12-15_eda_best-book): its rules on made-up data, its text on its results."""

import importlib.util
import itertools
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

STUDIES = Path(__file__).resolve().parents[2] / "knowledge" / "studies"
HERE = STUDIES / "2026-12-15_eda_best-book"
OUT = HERE / "results"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


bk = _load(HERE / "books.py", "g137_books")
rc = bk.rc
sc = _load(STUDIES / "2026-12-13_train_bench" / "score.py", "g134_score")

DAYS = pd.bdate_range("2011-01-03", periods=1500)


def _returns(seed: int = 0) -> pd.Series:
    return pd.Series(np.random.default_rng(seed).normal(0, 0.01, len(DAYS)), index=DAYS)


def _rows(seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    n = len(DAYS)
    return pd.DataFrame(
        {
            "date": DAYS,
            "realized_vol": rng.lognormal(-2, 0.3, n),
            "overnight_return": rng.normal(0, 0.005, n),
            "realized_vol_ratio": rng.lognormal(0, 0.3, n),
        }
    )


class TestForecast:
    def test_inputs_stop_at_the_close_and_the_table_one_session_before(self):
        r, rows, at = _returns(), _rows(), 900
        before = rc.panel(r, rows, DAYS)
        r2, rows2 = r.copy(), rows.copy()
        r2.iloc[at + 1 :] *= 5  # everything after the close of `at`
        late = [c for c in rows.columns if c != "date"]
        rows2.loc[at:, late] *= 3  # the table's row of `at` itself and all later ones
        after = rc.panel(r2, rows2, DAYS)
        slow = [c for c in before.columns if not c.endswith("_fast")]
        pd.testing.assert_frame_equal(before[slow].iloc[: at + 1], after[slow].iloc[: at + 1])  # fmt: skip
        assert before["t1"].iloc[at + 1] != after["t1"].iloc[at + 1]
        assert before["t1_fast"].iloc[at] != after["t1_fast"].iloc[at]

    def test_the_outcome_is_the_sessions_after_the_close(self):
        r = pd.Series(0.0, index=DAYS)
        r.iloc[100] = 0.02
        v = rc.ahead(r, 5)
        assert set(np.flatnonzero(v.fillna(0) > 0)) == {95, 96, 97, 98, 99}
        assert v.iloc[99] == pytest.approx(252 / 5 * 0.02**2)
        assert v.iloc[-5:].isna().all()

    def test_a_year_is_forecast_by_a_fit_that_has_not_seen_it(self):
        year, h = 2013, 21
        keep = rc.training(DAYS, year, h)
        inside = np.flatnonzero(DAYS.year == year)
        assert not keep[inside[0] - h : inside[-1] + 1 + rc.EMBARGO].any()
        assert keep[inside[0] - h - 1] and keep[inside[-1] + 1 + rc.EMBARGO]
        r, rows = _returns(), _rows()
        p = rc.panel(r, rows, DAYS)
        need = rc.CLOSES + rc.TABLE
        one = rc.run_one(p, r, h, {"both": rc.MODELS["both"]}, need)
        loud = r.copy()
        loud.iloc[inside] *= 4  # outcomes of 2013 change, inputs stay as they were
        two = rc.run_one(p, loud, h, {"both": rc.MODELS["both"]}, need)
        pd.testing.assert_series_equal(one["both|out|var"].iloc[inside], two["both|out|var"].iloc[inside])  # fmt: skip
        assert not np.allclose(one["both|in|var"].iloc[inside], two["both|in|var"].iloc[inside])  # fmt: skip

    def test_the_loss_punishes_a_low_forecast_more(self):
        assert rc.qlike(1.0, 1.0) == pytest.approx(0)
        assert rc.qlike(4.0, 1.0) == pytest.approx(1.614, abs=1e-3)
        assert rc.qlike(1.0, 4.0) == pytest.approx(0.636, abs=1e-3)


class TestLimits:
    def test_limits_cut_and_never_add(self):
        small = pd.Series({"SPY": 0.10, "IEF": 0.20})
        pd.testing.assert_series_equal(bk.at_most(small), small)
        big = pd.Series({c: 0.4 for c in "ABCDEFGH"})
        x = bk.at_most(big)
        assert x.max() <= bk.WEIGHT_CAP and x.sum() == pytest.approx(bk.GROSS_CAP)
        assert bk.at_most(big, gross=False).sum() == pytest.approx(8 * bk.WEIGHT_CAP)

    def test_stocks_are_held_to_their_share_of_the_risk(self):
        rng = np.random.default_rng(3)
        ret = pd.DataFrame(rng.normal(0, [0.012, 0.003], (400, 2)), index=DAYS[:400], columns=["SPY", "IEF"])  # fmt: skip
        day, rest = DAYS[399], pd.Series({"IEF": 0.5})
        much, little = pd.Series({"SPY": 0.6}), pd.Series({"SPY": 0.05})
        assert bk.stock_share(much, rest, ret, day) > bk.SHARE_CAP
        f = bk.shrink_to_share(much, rest, ret, day)
        assert 0 < f < 1
        assert bk.stock_share(much * f, rest, ret, day) == pytest.approx(bk.SHARE_CAP, abs=1e-6)  # fmt: skip
        assert bk.shrink_to_share(little, rest, ret, day) == 1.0

    def test_between_month_ends_only_a_large_change_trades(self):
        size = pd.Series([1.0, 1.2, 1.3, 1.5, 1.4], index=DAYS[:5])
        got = bk.band_rows(size, pd.DatetimeIndex([DAYS[0], DAYS[4]]))
        assert got.to_dict() == {DAYS[0]: 1.0, DAYS[2]: 1.3, DAYS[4]: 1.4}


CELLS = [bk.name(*c) for c in itertools.product(bk.SIZES, bk.SIZINGS, bk.TRENDS, bk.LINES)]  # fmt: skip


class TestPick:
    def _score(self, better: dict) -> pd.Series:
        """50 everywhere, lower (better) where the position named is in the key."""
        return pd.Series({c: 50.0 - sum(v for p, v in better.items() if p in c.split("|")) for c in CELLS})  # fmt: skip

    def test_a_switch_moves_only_when_it_is_better_in_both_samples(self):
        everything = self._score({"20": 5, "all": 9, "on": 4})
        assert bk.choose(everything, self._score({"all": 3, "on": 2})) == {"size": 0.20, "sizing": "fixed", "trend": "all", "line": "on"}  # fmt: skip
        assert bk.choose(everything, self._score({"rest": 3, "on": 2}))["trend"] == "rest"  # fmt: skip

    def test_a_year_left_out_has_no_say_in_its_own_pick(self):
        days = pd.bdate_range("2009-01-01", "2012-12-31")
        rng = np.random.default_rng(5)
        f = pd.DataFrame(rng.normal(3e-4, 0.005, (len(days), len(CELLS))), index=days, columns=CELLS)  # fmt: skip
        f["cash"], f["SPY"] = 1e-5, rng.normal(3e-4, 0.01, len(days))
        f["60/40"] = 0.6 * f["SPY"]
        _, one = bk.years_left_out(sc, f, CELLS)
        g = f.copy()
        g.loc["2011", CELLS] = rng.normal(0, 0.02, (int((days.year == 2011).sum()), len(CELLS)))  # fmt: skip
        _, two = bk.years_left_out(sc, g, CELLS)
        pick = lambda rows, y: next(r for r in rows if r["left_out"] == y)  # noqa: E731
        assert pick(one, 2011) == pick(two, 2011)
        assert pick(one, 2010)["k"] != pick(two, 2010)["k"]


def _json(name: str):
    return json.loads((OUT / f"{name}.json").read_text())


class TestWhatWasWritten:
    """The committed text says what the committed results say."""

    def test_nothing_after_the_training_years(self):
        for p in OUT.glob("*.csv.gz"):
            if p.name in (
                "holdout_daily.csv.gz",
                "holdout_weights.csv.gz",
            ):  # G138's one run and its re-read, below
                continue
            dates = pd.to_datetime(pd.read_csv(p, usecols=["date"])["date"])
            assert dates.max() <= pd.Timestamp("2021-12-31"), p.name
        assert all(x["read"] for x in (json.loads(y) for y in (HERE / "sandbox_log.jsonl").read_text().splitlines()))  # fmt: skip


class TestHoldout:
    """G138: one run on 2022-01 to 2025-09, never a second, nothing after 2025-09-30."""

    def test_one_run_and_nothing_after_the_cutoff(self):
        log = [
            json.loads(y) for y in (HERE / "sandbox_log.jsonl").read_text().splitlines()
        ]
        late = [
            x
            for x in log
            if x["data_to"] != "2021-12-31" and x.get("kind") != "re-read"
        ]
        reread = [x for x in log if x.get("kind") == "re-read"]
        assert len(reread) <= 1 and all(
            x["number"]["days_over_stored_digit"] == 0 for x in reread
        )
        assert (
            len(late) == 1
            and late[0]["kind"] == "holdout trial"
            and late[0]["data_to"] == "2025-09-30"
        )
        dates = pd.to_datetime(
            pd.read_csv(OUT / "holdout_daily.csv.gz", usecols=["date"])["date"]
        )
        assert dates.min() == pd.Timestamp(
            "2005-09-01"
        ) and dates.max() == pd.Timestamp("2025-09-30")

    def test_a_second_run_is_refused(self):
        ho = _load(HERE / "holdout.py", "g138_holdout")
        with pytest.raises(SystemExit, match="never run twice"):
            ho.go()

    def test_the_card_and_page_quote_the_run(self):
        r = _json("holdout")
        out = r["numbers"]["out"]
        assert (
            r["verdict"]["of_record"]["pass"] is False
            and r["symptoms"]["reading"] == "cannot tell"
        )
        card = (STUDIES.parent / "reports" / "IDEAS.md").read_text()
        line = next(
            x for x in card.splitlines() if x.startswith("*holdout:* 2026-12-15")
        )
        for v in (
            out["candidate"]["raw"]["sharpe"],
            out["60/40"]["raw"]["sharpe"],
            r["verdict"]["of_record"]["bar"],
        ):
            assert f"{v:.2f}" in line
        html = (HERE / "2026-12-16_IDEA-095_多放股票急跌止损_回测.html").read_text()
        assert "<!-- 这里留给主管的读法 -->" in html and "[[" not in html.split("<script>")[0]
        # the shared chart (G139) draws the line where the unseen years begin, and a button starts the chart there
        assert '"marks":[["2022-01-01","样本外 →"]]' in html
        assert 'data-s="2022-01-01">从 2022 年初起（只看样本外）<' in html

    def test_the_pick_follows_from_the_saved_ranks(self):
        grid = _json("grid")
        assert len(grid["rank"]["all"]) == len(CELLS) == 54
        got = bk.choose(pd.Series(grid["rank"]["all"]), pd.Series(grid["rank"]["neither"]))  # fmt: skip
        key = bk.name(got["size"], got["sizing"], got["trend"], got["line"])
        assert (
            key == grid["picked"] == _json("candidate")["picked"] == "10|fixed|all|on"
        )

    def test_the_spec_quotes_the_results(self):
        text = (HERE / "candidate.md").read_text()
        numbers = _json("candidate")["numbers"]
        for label, c in (
            ("candidate, in sample", "candidate"),
            ("candidate, picked again without each year", "candidate_out_of_year"),
            ("recorded book", "recorded"),
            ("60/40", "60/40"),
            ("SPY", "SPY"),
        ):
            line = re.search(rf"^\| (?:\*\*)?{re.escape(label)}(?:\*\*)? \| .*$", text, re.M)  # fmt: skip
            assert line, label
            got = [float(v.strip(" %")) for v in line[0].split("|")[2:9]]
            x = numbers[c]["raw"]
            want = [x["sharpe"], 100 * x["excess"], 100 * x["vol"], 100 * x["max_dd"], x["calmar"], 100 * x["worst_month"], x["beta"]]  # fmt: skip
            assert got == pytest.approx(want, abs=0.0501), label

    def test_the_close_is_complete(self):
        text = (HERE / "eda.md").read_text()
        assert "Predictive looks: 0" in text and "Recommendation: close" in text
        gains = _json("race")["gains"]
        assert [gains[f"stocks|{h}"]["both - closes"]["verdict"] for h in (5, 10, 21)] == ["yes", "yes", "no"]  # fmt: skip
        assert f"**+{100 * gains['stocks|5']['both - closes']['lower_by']:.1f}%**" in text  # fmt: skip

    def test_the_page_leaves_the_lead_room_and_numbers_its_charts(self):
        html = (HERE / "2026-12-15_IDEA-095_多放股票急跌止损_数据探索.html").read_text()
        assert "<!-- 这里留给主管的读法 -->" in html and "[[" not in html.split("<script>")[0]  # fmt: skip
        for word in ("图", "表"):
            got = [int(x) for x in re.findall(rf'<p class="cap">{word} (\d+)', html)]
            assert got == list(range(1, len(got) + 1)) and got
