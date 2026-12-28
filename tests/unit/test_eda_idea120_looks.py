"""IDEA-120, looks 1 and 2: every line of the plan with one case that passes and one that fails, by hand (G317)."""

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

STUDY = (
    Path(__file__).resolve().parents[2]
    / "knowledge/studies/2026-12-28_eda_market-state"
)


@pytest.fixture(scope="module")
def m():
    """The study's modules, under their own names only while these tests run."""
    names = (
        "market_state",
        "saved_gate",
        "looks",
        "compare",
        "made_up",
        "second_program",
        "second_looks",
    )
    before = {n: sys.modules.get(n) for n in names}
    sys.path.insert(0, str(STUDY))
    out = {}
    for n in (
        "market_state",
        "looks",
        "saved_gate",
        "compare",
        "made_up",
        "second_program",
        "second_looks",
    ):
        spec = importlib.util.spec_from_file_location(n, STUDY / f"{n}.py")
        out[n] = sys.modules[n] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(out[n])
    yield type("M", (), out)
    sys.path.remove(str(STUDY))
    for n, old in before.items():
        sys.modules.pop(n, None)
        if old is not None:
            sys.modules[n] = old


DAYS = pd.bdate_range("2010-01-04", periods=12)
# two falls: sessions 2, 3 (after the high on 1) and 7, 8 (after the high on 6)
FALLS = pd.DataFrame({"start": DAYS[[1, 6]], "low": DAYS[[3, 8]], "sessions": [2, 2]})
CASH = pd.Series(0.0, DAYS)


def days(other, a, b):
    x = np.full(12, float(other))
    x[[2, 3]], x[[7, 8]] = a, b
    return pd.Series(x / 100, DAYS)


def books(**change):
    ret = {
        "step 1": days(1.0, (-2, -2), (-1, -1)),
        "step 2": days(0.9, (-0.5, -1.5), (-0.5, -0.5)),
        "fixed mix of step 2": days(0.6, (-1.2, -1.2), (-0.6, -0.6)),
        "noise mix of step 2": days(0.6, (-1.1, -1.1), (-0.6, -0.6)),
        "step 2m": days(0.6, (-1.2, -1.2), (-0.6, -0.6)),
    }
    return {**ret, **{k.replace("_", " "): v for k, v in change.items()}}


GOOD = {"10 and 63": 0.1, "21 and 126": 0.2}


def told(m, gaps=GOOD, **change):
    return m.looks.lines("step 2", books(**change), CASH, FALLS, gaps)


def failed(line):
    return {k for k in "34567" if not line[k]}


def test_all_lines_pass_and_the_numbers_are_the_ones_worked_by_hand(m):
    x = told(m)
    assert m.looks.passes(x) and failed(x) == set()
    # step 1 loses 4 and 2; the step 2 and 1: it avoids 3. The fixed mix 2.4, the other 2.6
    won = x["numbers"]["all falls"]["avoided"]
    assert [
        won[b] for b in ("step 2", "fixed mix of step 2", "noise mix of step 2")
    ] == pytest.approx([3.0, 2.4, 2.6])
    # step: sum 4.2 over 12 days, squares around the mean 8.01: 0.35 / sqrt(8.01 / 11) x sqrt(252)
    assert x["numbers"]["all falls"]["sharpe"]["step 2"] == pytest.approx(
        0.35 / np.sqrt(8.01 / 11) * np.sqrt(252)
    )
    assert x["numbers"]["best fall"] == str(
        DAYS[1].date()
    )  # 0.4 points better there, 0.2 in the other
    without = x["numbers"]["without the best fall"]["avoided"]
    assert [without[b] for b in ("step 2", "fixed mix of step 2")] == pytest.approx(
        [1.0, 0.8]
    )


def test_line_3_fails_when_the_noise_matched_mix_avoids_more(m):
    assert failed(told(m, noise_mix_of_step_2=days(0.1, (0, -0.5), (0, 0)))) == {
        "3",
        "6",
    }


def test_line_3_fails_on_a_tie(m):
    assert "3" in failed(told(m, noise_mix_of_step_2=books()["step 2"]))


def test_line_4_fails_when_the_month_end_version_has_the_better_sharpe(m):
    steady = pd.Series(np.tile([0.005, 0.006], 6), DAYS)
    assert failed(told(m, step_2m=steady)) == {"4", "6"}


def test_line_4_needs_more_than_the_fixed_mix_but_only_as_much_as_the_other_two(m):
    same = books()["step 2"]
    x = m.looks.lines("step 2", books(step_2m=same), CASH, FALLS, GOOD)
    assert x["4"]
    assert not told(m, fixed_mix_of_step_2=same)["4"]


def test_line_5_fails_when_the_scaled_step_falls_deeper(m):
    late = days(1.85, (-0.5, -1.5), (-0.5, -0.5))
    late.iloc[
        [9, 10]
    ] = -0.024  # the second fall goes on for two days that are in no fall
    x = told(m, step_2=late, noise_mix_of_step_2=books()["fixed mix of step 2"])
    assert not x["5"] and x["3"] and x["4"]


def test_line_6_fails_when_one_fall_made_it_all(m):
    assert failed(told(m, step_2=days(0.9, (0, 0), (-1.2, -1.2)))) == {"6"}


def test_line_7_fails_when_one_other_pair_of_speeds_turns_the_sign(m):
    assert failed(told(m, gaps={"10 and 63": 0.1, "21 and 126": -0.01})) == {"7"}


# ---------------------------------------------------------------- step 3 for step 2
def eighteen(better):
    """18 falls of two sessions; the steps' switches differ in the first 15, step 3 avoids more in ``better`` of them."""
    d = pd.bdate_range("2010-01-04", periods=18 * 5)
    falls = pd.DataFrame({"start": d[1::5], "low": d[3::5], "sessions": 2})
    f2 = pd.DataFrame({"shares": 1.0, "treasuries": 1.0}, d)
    f3 = f2.copy()
    r2 = pd.Series(np.tile([1.0, 1.0, -1.0, -1.0, 1.0], 18) / 100, d)
    r3 = r2.copy()
    r2.iloc[0], r3.iloc[0] = (
        -0.05,
        -0.04,
    )  # the deepest fall of both, outside the list, a little less deep in step 3
    for i in range(18):
        if i < 15:
            f2.iloc[5 * i + 2, 0], f3.iloc[5 * i + 2, 1] = (
                0.5,
                0.5,
            )  # 0.30 of the money out, against 0.20
        r3.iloc[5 * i + 2] += 0.002 if i < better else -0.0001 if i < 15 else 0
    return (
        {"step 2": r2, "step 3": r3},
        {"step 2": f2, "step 3": f3},
        pd.Series(0.0, d),
        falls,
    )


PASSES = {"step 3": dict.fromkeys("34567", True)}


def test_step_3_replaces_step_2_only_when_every_condition_holds(m):
    x = m.looks.replaces(PASSES, *eighteen(10))
    assert x["replaces"] and (x["falls that differ"], x["avoids more in"]) == (15, 10)
    x = m.looks.replaces(PASSES, *eighteen(9))  # 9 of 15 is less than two thirds
    assert not x["replaces"] and [k for k, v in x["tests"].items() if not v] == [
        "avoids more in two thirds of them"
    ]
    ret, f, cash, falls = eighteen(10)
    more_out = {"step 2": f["step 3"], "step 3": f["step 2"]}
    assert not m.looks.replaces(PASSES, ret, more_out, cash, falls)["tests"][
        "out no more"
    ]
    assert not m.looks.replaces(PASSES, ret, f, cash, falls.iloc[1:])["tests"][
        "differ in at least 15 falls"
    ]
    line = {"step 3": {**PASSES["step 3"], "6": False}}
    assert not m.looks.replaces(line, ret, f, cash, falls)["replaces"]


# ---------------------------------------------------------------- the table of falls
def one_fall(bad_from, m):
    """Step 1 holds 60 and 40. Shares close at 100, 98, 95, 90, 91; opens are the closes before, except 97 on day 3."""
    d = pd.bdate_range("2010-01-04", periods=6)
    spy = pd.Series([100, 100, 98, 95, 90, 91.0], d)
    close = pd.DataFrame({"SPY": spy, "IEF": 100.0})
    opens = close.shift(1).bfill()
    opens.loc[d[3], "SPY"] = 97.0
    ret = 0.6 * (spy / 100).diff().fillna(
        0
    )  # 60 shares' worth of points: value 1, 1, 0.988, ...
    value = 1 + ret.cumsum()
    first = pd.DataFrame(
        {
            "ret": value.pct_change().fillna(0),
            "SPY": 0.6 * spy / 100 / value,
            "IEF": 0.4 / value,
        }
    )
    f = pd.DataFrame({"shares": 1.0, "treasuries": 1.0}, d)
    f.loc[d[bad_from] :, "shares"] = 0.5
    falls = pd.DataFrame({"start": [d[1]], "low": [d[4]], "sessions": [3]})
    all_books = {"step 1": first, "step 2": first, "step 3": first}
    return (
        m.looks.fall_table(
            all_books,
            {"step 2": f, "step 3": f},
            {"close": close, "open": opens},
            falls,
        )[0],
        d,
    )


def test_share_still_ahead_at_the_open_of_the_sale(m):
    row, d = one_fall(2, m)  # bad at the close of 98, sold at the next open, 97
    # value at the high 1, at the low 0.94, at the open 1 - 0.6 x 0.03 = 0.982: 0.042 / 0.060
    assert row["step 2"]["sold"] == str(d[3].date())
    assert row["step 2"]["share ahead"] == pytest.approx(0.7)
    assert row["step 2"]["caught"] and not row["step 2"]["already out"]
    assert row["points"]["step 1"] == pytest.approx(
        100 * (0.988 - 1 + 0.97 / 0.988 - 1 + 0.94 / 0.97 - 1)
    )


def test_a_late_sale_is_not_caught_and_one_at_the_low_is_none(m):
    row, d = one_fall(
        3, m
    )  # sold at the open of the last day, 95: value 0.97, half of the fall is ahead
    assert row["step 2"]["share ahead"] == pytest.approx(0.5)
    row, _ = one_fall(4, m)  # bad only at the close of the low
    assert row["step 2"] == {
        "already out": False,
        "sold": None,
        "share ahead": None,
        "caught": False,
    }


def test_out_before_the_high_is_listed_apart(m):
    row, _ = one_fall(0, m)
    assert row["step 2"] == {
        "already out": True,
        "sold": None,
        "share ahead": None,
        "caught": False,
    }


def test_the_t_of_a_mean_by_hand(m):
    # 1, 2, 3, 4 with one lag: variance 1.25, neighbours 1.25 / 4 = 0.3125 at weight one half, so 1.5625 / 4
    x = pd.Series([1.0, 2, 3, 4])
    assert m.looks.newey_west_t(x, 1) == pytest.approx(2.5 / np.sqrt(1.5625 / 4))


# ---------------------------------------------------------------- IDEA-086's saved book, on made-up numbers
def curve():
    """A made-up book that has SPY at 0.6, cuts it to 0.2 on session 4 and lets it back on session 9."""
    spy = np.r_[np.full(4, 0.6), np.full(5, 0.2), np.full(3, 0.6)]
    ret = days(0.5, (-1, -1), (-0.3, -0.3))
    return pd.DataFrame({"SPY": spy, "IEF": 0.4, "ret": ret, "cash": 0.0}, DAYS)


def test_the_saved_book_in_each_fall(m, monkeypatch):
    monkeypatch.setattr(m.saved_gate, "START", "2010-01-01")
    monkeypatch.setattr(m.saved_gate, "mix_targets", lambda t: "mix")
    gated, mix = curve(), curve().assign(ret=days(0.5, (-0.8, -0.8), (-0.7, -0.7)))
    x = {"targets": "gated", "saved": gated[["ret"]]}
    out = m.saved_gate.evaluate(x, FALLS, lambda _, t: gated if t == "gated" else mix)
    a, b = out["falls"]
    assert (a["gated"], a["fixed mix"], a["avoided"]) == pytest.approx(
        (-2.0, -1.6, -0.4)
    )
    assert a["SPY below half from"] is None and a["back from"] is None
    # cut on session 4, before the high on 6, and back on session 9, after the low on 8
    assert (b["SPY below half from"], b["back from"]) == (
        str(DAYS[4].date()),
        str(DAYS[9].date()),
    )
    assert out["avoided, all falls"] == pytest.approx(0.4)
    with pytest.raises(AssertionError, match="do not give back"):
        x["saved"] = x["saved"] + 1e-6
        m.saved_gate.evaluate(x, FALLS, lambda _, t: gated)


def test_the_mix_holds_the_average_of_the_period_in_the_same_bill_fund(m):
    d = pd.to_datetime(
        [
            "2006-06-30",
            "2006-07-31",
            "2006-08-01",
            "2006-08-02",
            "2006-08-31",
            "2006-09-01",
        ]
    )
    t = pd.DataFrame(np.nan, d, ["SPY", "IEF", "SGOV", "BIL"])
    t.loc[d[0]], t.loc[d[1]], t.loc[d[4]] = (
        [0.6, 0.4, 0, 0],
        [0.5, 0.4, 0, 0.1],
        [0.2, 0.4, 0.4, 0],
    )
    out = m.saved_gate.mix_targets(t)
    # held on 1, 2 and 31 August: 0.5; on 1 September: 0.2. The average is 0.425
    assert out.loc[d[1]].tolist() == pytest.approx([0.425, 0.4, 0, 0.175])
    assert out.loc[d[4]].tolist() == pytest.approx([0.425, 0.4, 0.175, 0])
    assert out.loc[d[2]].isna().all()


# ---------------------------------------------------------------- nothing runs without the release
def test_no_look_without_the_released_commit(m, monkeypatch):
    monkeypatch.setattr(
        m.market_state, "load", lambda *a, **k: pytest.fail("a price was opened")
    )
    for commit in ("0" * 40, "HEAD", "abc"):
        with pytest.raises(SystemExit):
            m.looks.main(["run", "--released", commit, "--out", "x.json"])


def test_two_results_that_differ_are_named_without_their_values(m):
    a = {"x": [1.0, {"y": True}], "z": "2010-01-04"}
    assert m.compare.disagreements(a, json.loads(json.dumps(a))) == []
    bad = m.compare.disagreements(a, {"x": [1.1, {"y": False}], "w": 1})
    assert [b.split(":")[0] for b in bad] == ["/w", "/z", "/x/0", "/x/1/y"]
    assert "1.1" not in bad[2]


@pytest.mark.parametrize("seed, push", [(11, 1.0), (31, 0.0)])
def test_both_programs_give_the_same_on_made_up_prices(m, seed, push):
    """Every number, line, date and count of both looks and of the saved book, from the prices on."""
    x = pd.read_csv(STUDY / "falls.csv", parse_dates=["start", "low"])
    parts = {k: g.reset_index(drop=True) for k, g in x.groupby("book")}
    one, two = (
        p.evaluate(m.made_up.prices(x, seed, push), parts["60/40"], parts["IEF"])
        for p in (m.looks, m.second_looks)
    )
    assert (
        m.compare.disagreements(
            json.loads(json.dumps(one)), json.loads(json.dumps(two))
        )
        == []
    )
    assert one["ledger"]["P7-1"]["n"] == 3883 and len(one["falls"]) == 37
    run = m.made_up.saved_run(seed + 1)
    run["saved"] = m.saved_gate.saved_days(run, run["targets"])[["ret"]]
    saved = [
        m.saved_gate.evaluate(run, parts["60/40"]),
        m.second_looks.saved_gate(run, parts["60/40"]),
    ]
    assert m.compare.disagreements(*saved) == [] and len(saved[0]["falls"]) == 37


def test_two_ledger_rows_and_no_third(m, tmp_path, monkeypatch, test_db):
    """On made-up prices and a ledger of its own: the plan's two questions, the plan's statistic, once each."""
    from alpha_research.signals.ledger import SignalLedger
    from knowledge.shared.eda import predictive

    x = pd.read_csv(STUDY / "falls.csv", parse_dates=["start", "low"])
    monkeypatch.setattr(m.market_state, "load", lambda: m.made_up.prices(x))
    monkeypatch.setattr(m.looks, "HERE", tmp_path)
    (tmp_path / "eda_plan.md").write_text((STUDY / "eda_plan.md").read_text())
    ledger = SignalLedger(test_db)
    own = {"mean gap a day": 0.0001, "t": 1.5, "n": 3883}
    numbers = {"P7-1": own, "P7-2": {**own, "t": -0.5}}
    before = predictive.statistic
    m.looks.write_ledger(numbers, "abc", ledger=ledger, require_committed=False)
    rows = json.loads((tmp_path / predictive.LOOKS_FILE).read_text())
    assert [(r["look_id"], r["t"], r["n"], r["released"]) for r in rows] == [
        ("P7-1", 1.5, 3883, "abc"),
        ("P7-2", -0.5, 3883, "abc"),
    ]
    assert rows[0]["p_value"] == pytest.approx(0.0668, abs=1e-4)
    assert predictive.statistic is before
    with pytest.raises(predictive.LookRefused, match="never repeated"):
        m.looks.write_ledger(numbers, "abc", ledger=ledger, require_committed=False)
