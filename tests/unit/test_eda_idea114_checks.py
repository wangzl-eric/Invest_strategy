"""IDEA-114 EDA code (goal G290, 2026-12-24) on MADE-UP series only: no return of the card is read here.

Made-up data test the code and nothing else (GL-14); no number below is evidence. The main question: when the story is
true by construction, does the estimator return the plan's curve, (k*k + (21-k)*(21-k)) / 441 of the month-end slope?
"""

import copy
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from knowledge.shared.eda.checks import collect, run_checks

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "knowledge/studies/2026-12-23_eda_month-end-chasing"


def _load(name):
    spec = importlib.util.spec_from_file_location(
        f"idea114_{name}", FOLDER / f"{name}.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


C = _load("checks")
RUN = _load("run_looks")


def _calendar(n_months, sessions=21, start="1700-01"):
    """Months of exactly ``sessions`` sessions: the 1st to the 21st of every month, weekends included (made up)."""
    months = pd.period_range(start, periods=n_months, freq="M")
    return pd.DatetimeIndex(
        [m.start_time + pd.Timedelta(days=j) for m in months for j in range(sessions)]
    )


def _story(index, b, sd=0.01, shares=None, seed=114, recency=0.0):
    """Made-up log returns. Each month answers the month before with total slope ``b``, spread by ``shares`` over its
    sessions (evenly by default); ``recency`` instead lets every day answer the 21 sessions before it.
    """
    rng = np.random.default_rng(seed)
    e = rng.normal(0, sd, len(index))
    out = np.zeros(len(index))
    codes = index.year * 12 + index.month
    starts = np.flatnonzero(np.r_[True, codes[1:] != codes[:-1]])
    stops = np.r_[starts[1:], len(index)]
    last = 0.0
    for a, z in zip(starts, stops):
        w = np.full(z - a, 1 / (z - a)) if shares is None else shares[: z - a]
        out[a:z] = e[a:z] + b * last * w
        if recency:
            for t in range(max(a, 21), z):
                out[t] += recency / 21 * out[t - 21 : t].sum()
        last = out[a:z].sum()
    return pd.Series(np.expm1(out), index=index, name="Mom")


def _exact_slope(k, b, shares, months=9):
    """The slope with ``k`` sessions left from the covariance matrix itself: algebra, no draw."""
    n = 21 * months
    answer = np.zeros((n, n))
    for m in range(1, months):
        answer[21 * m : 21 * (m + 1), 21 * (m - 1) : 21 * m] = (
            b * np.asarray(shares)[:, None]
        )
    A = np.linalg.inv(np.eye(n) - answer)
    cov = A @ A.T
    t = 21 * (months - 3) + 20 - k
    past, ahead = np.zeros(n), np.zeros(n)
    past[t - 20 : t + 1], ahead[t + 1 : t + 22] = 1, 1
    return (past @ cov @ ahead) / (past @ cov @ past)


EVEN = np.full(21, 1 / 21)
FRONT = np.r_[np.full(4, 0.25), np.zeros(17)]
BACK = FRONT[::-1]


@pytest.mark.parametrize("k", range(21))
def test_algebra_gives_the_plan_curve(k):
    b = 1e-5  # small, so the second-order terms in b vanish
    assert _exact_slope(k, b, EVEN) / b == pytest.approx(
        float(C.predicted_share(k)), abs=1e-4
    )


def test_plan_numbers_of_the_curve():
    assert C.predicted_share(0) == 1
    assert C.predicted_share([15, 16]).mean() == pytest.approx(0.615, abs=0.001)
    assert C.predicted_share(list(C.MID)).mean() == pytest.approx(0.510, abs=0.001)


@pytest.mark.parametrize("shares", [EVEN, FRONT, BACK])
def test_no_timing_of_the_answer_makes_the_dip_negative(shares):
    """Whenever in the month the money comes, the slope at 15 and 16 left lies between a quarter and three quarters."""
    b = 1e-5
    at = [_exact_slope(k, b, shares) / b for k in C.DIP]
    assert 0.23 < min(at) and max(at) < 0.77
    mid = np.mean([_exact_slope(k, b, shares) / b for k in C.MID])
    assert 0.45 < mid < 0.55


def test_estimator_returns_the_curve_when_the_story_is_true():
    """Five made-up histories of 6,000 months, slope 0.3: the average slope by k is the curve, and so are the groups."""
    b, idx, tables = 0.3, _calendar(6000), []
    for seed in range(5):
        tables.append(C.next_table(_story(idx, b, seed=seed)))

    def average(rows):
        got = [C.group_slope(d, rows(d))[0] for d in tables]
        return (
            np.mean([g["b"] for g in got]),
            np.mean([g["se"] for g in got]) / 5**0.5,
        )

    for k in range(21):
        got, se = average(lambda d: d["k"] == k)
        assert abs(got - _exact_slope(k, b, EVEN)) < 3.5 * se, k
    end, _ = average(lambda d: d["k"] == 0)
    mid, _ = average(lambda d: d["k"].isin(C.MID))
    dip, _ = average(lambda d: d["k"].isin(C.DIP))
    # at a slope of 0.3 the exact shares are 0.60 and 0.68; the plan's 0.51 and 0.62 are their limit for a small slope
    want_mid = np.mean([_exact_slope(k, b, EVEN) for k in C.MID]) / b
    want_dip = np.mean([_exact_slope(k, b, EVEN) for k in C.DIP]) / b
    assert end / b == pytest.approx(1.0, abs=0.07)
    assert mid / end == pytest.approx(want_mid, abs=0.07)
    assert dip / end == pytest.approx(want_dip, abs=0.07)


def test_recency_alone_gives_a_flat_curve():
    """Made-up rival: every day answers the 21 sessions before it. No calendar, so no difference."""
    d = C.next_table(_story(_calendar(6000), 0.0, recency=0.2))
    gap = C.slope_gap(d)
    dip = C.group_slope(d, d["k"].isin(C.DIP))[0]
    assert gap["end"]["b"] > 0.05 and gap["mid"]["b"] > 0.05
    assert abs(gap["diff"]["t"]) < 3
    assert abs(dip["b"] - gap["mid"]["b"]) < 4 * dip["se"]


def test_standard_error_is_the_spread_over_repeated_made_up_histories():
    idx = _calendar(456)
    got = [
        C.slope_gap(C.next_table(_story(idx, 0.1, seed=s)))["diff"] for s in range(60)
    ]
    spread = np.std([g["b"] for g in got], ddof=1)
    assert np.mean([g["se"] for g in got]) == pytest.approx(spread, rel=0.3)


@pytest.fixture(scope="module")
def business():
    """Made-up returns on weekdays of 1963 to 2000: months of 20 to 23 sessions."""
    idx = pd.bdate_range("1963-01-02", "2000-12-29")
    return _story(idx, 0.2)


def test_windows_and_calendar_by_hand(business):
    d, m = C.next_table(business), np.log1p(business)
    t = d.index.get_loc(pd.Timestamp("1970-03-17"))  # ten weekdays after it in March
    row = d.iloc[t]
    assert row["k"] == 10 and row["place"] == 12
    assert row["P"] == pytest.approx(m.iloc[t - 20 : t + 1].sum())
    assert row["N"] == pytest.approx(m.iloc[t + 1 : t + 22].sum())
    assert row["N_skip"] == pytest.approx(m.iloc[t + 2 : t + 22].sum())
    assert row["R"] == pytest.approx(m.iloc[t + 1 : t + 11].sum())
    assert row["B"] == pytest.approx(m.loc["1970-03-01":"1970-03-17"].sum())
    assert row["C"] == pytest.approx(m.loc["1970-02"].sum())
    assert row["shared"] == 9 / 21  # 12 of the 21 sessions are in March, 9 in February
    end = d.loc["1970-03-31"]
    assert end["k"] == 0 and end["shared"] == 1  # 22 sessions in March
    assert d.loc["1970-02-27", "shared"] == 20 / 21  # February has 20
    # the edges: 21 sessions back from the start, 21 ahead before the end
    assert d["P"].first_valid_index() == d.index[20]
    assert d["N"].last_valid_index() == d.index[-22]


def test_past_table_never_reads_ahead(business):
    """Changing every later return leaves a past row as it was."""
    t = pd.Timestamp("1970-03-31")
    other = business.copy()
    other.loc["1970-04-01":] = 0.05
    cols = [c for c in C.past_table(business).columns if c != "month"]
    pd.testing.assert_frame_equal(
        C.past_table(business).loc[:t, cols], C.past_table(other).loc[:t, cols]
    )


def test_stretches_add_up_to_the_month_end_slope(business):
    one = C.look_one(business)
    total = sum(v["b"] for v in one["stretches"].values())
    assert total == pytest.approx(one["end"]["b"], abs=1e-12)
    assert one["end"]["n"] == 455  # 456 months, the last one has nothing after it


def test_front_loaded_money_is_seen_in_the_first_four_sessions():
    idx = pd.bdate_range("1963-01-02", "2000-12-29")
    shares = np.r_[np.full(4, 0.25), np.zeros(19)]
    one = C.look_one(_story(idx, 0.6, shares=shares))
    assert one["first4_share"] > 0.7


def test_look_two_separates_completed_from_running():
    d_story = C.look_two(_story(pd.bdate_range("1963-01-02", "2000-12-29"), 0.6))
    assert d_story["completed"]["b"] == pytest.approx(0.6 * 10 / 21.5, abs=0.1)
    assert abs(d_story["running"]["b"]) < 3 * d_story["running"]["se"]
    assert d_story["diff"]["t"] > 3


# ---- the rule of the plan's section 5, one condition at a time (made-up numbers)
def _e(b, se=0.05):
    return {"b": b, "se": se, "t": b / se, "n": 100}


def _gap(diff, end=0.2):
    return {"end": _e(end), "mid": _e(end - diff), "diff": _e(diff)}


@pytest.fixture
def good():
    one = {
        **_gap(0.1),
        "k15_16": _e(0.12),
        "neighbours_mean": 0.17,
        "early": _gap(0.05),
        "late": _gap(0.15),
        "late_minus_early": _e(0.10),
        "no_quarter_ends": _gap(0.05),
        "no_year_turn": _gap(0.05),
        "skip_first": _gap(0.05),
        "first4_share": 0.3,
    }
    two = {"completed": _e(0.1), "running": _e(0.0), "diff": _e(0.1)}
    return one, two


def test_rule_goes_on_when_all_hold(good):
    assert C.decide(*good)["verdict"] == "go on"


@pytest.mark.parametrize(
    "change, verdict",
    [
        (lambda o, w: o.update(k15_16=_e(-0.01)), "narrow"),
        (lambda o, w: o.update(k15_16=_e(0.0)), "narrow"),
        (lambda o, w: o.update(diff=_e(0.08)), "narrow"),  # t 1.6
        (lambda o, w: o.update(mid=_e(-0.01)), "narrow"),
        (lambda o, w: o.update(early=_gap(0.15)), "narrow"),  # as strong
        (lambda o, w: o.update(late=_gap(-0.01), early=_gap(-0.05)), "narrow"),
        (lambda o, w: o.update(no_quarter_ends=_gap(-0.01)), "narrow"),
        (lambda o, w: o.update(no_year_turn=_gap(-0.01)), "narrow"),
        (lambda o, w: o.update(skip_first=_gap(-0.05, end=-0.01)), "narrow"),
        (lambda o, w: w.update(completed=_e(0.01), running=_e(0.02)), "narrow"),
        (lambda o, w: o.update(neighbours_mean=0.09), "close"),
        (lambda o, w: o.update(diff=_e(-0.01)), "close"),
        (lambda o, w: o.update(end=_e(-0.01)), "close"),
        (lambda o, w: w.update(diff=_e(-0.09)), "close"),
    ],
)
def test_rule_one_condition_fails(good, change, verdict):
    one, two = copy.deepcopy(good)
    change(one, two)
    assert C.decide(one, two)["verdict"] == verdict


def test_silent_second_look_needs_the_first_four_sessions(good):
    one, two = good
    two.update(completed=_e(-0.02), running=_e(0.03), diff=_e(-0.05))
    assert C.decide(one, two)["verdict"] == "narrow"
    one["first4_share"] = 0.6
    assert C.decide(one, two)["verdict"] == "go on"
    assert C.second_look(one, two)[0] == "silent"
    row = C.completed_against_running(_ctx(one, two))
    assert row.status == "undecided" and "no support" in row.note
    two["running"] = _e(0.06)  # no longer within one standard error
    assert C.decide(one, two)["verdict"] == "narrow"


def _ctx(one, two):
    from types import SimpleNamespace

    return SimpleNamespace(looks={"P7-1": one, "P7-2": two})


def test_each_verdict_has_its_sentence_for_idea070(good):
    one, two = copy.deepcopy(good)
    plan = (FOLDER / "eda_plan.md").read_text()
    assert all(text in plan for text in C.RECORD.values())
    assert C.decide(one, two)["record"] == C.RECORD["go on"]
    one["k15_16"] = _e(-0.01)
    assert C.decide(one, two)["record"] == C.RECORD["narrow"]
    one["diff"] = _e(-0.01)
    assert C.decide(one, two)["record"] == C.RECORD["no support"]
    one["end"], two["diff"] = _e(-0.01), _e(-0.09)
    both = f"{C.RECORD['no carry-over']} {C.RECORD['recency']}"
    assert C.decide(one, two)["record"] == both


@pytest.mark.parametrize(
    "gap, late, status",
    [
        (0.09, 0.15, "holds"),
        (0.09, -0.01, "undecided"),
        (0.08, 0.15, "undecided"),
        (-0.08, 0.15, "undecided"),
        (-0.09, 0.15, "refuted"),
    ],
)
def test_halves_need_a_clear_gap(good, gap, late, status):
    one, two = good
    one.update(late_minus_early=_e(gap), late=_gap(late))
    assert C.flow_data(_ctx(one, two)).status == status


def test_gap_between_the_halves_adds_the_squared_errors():
    gap = C.halves_gap(_e(0.1, 0.03), _e(0.2, 0.04))
    assert gap == pytest.approx({"b": 0.1, "se": 0.05, "t": 2.0})


def test_restless_factor_is_never_more_than_a_size(good):
    one, two = good
    for wild, calm in ((0.0, 0.5), (0.5, 0.0)):
        one["by_volatility"] = {"wild": _e(wild), "calm": _e(calm)}
        assert C.restless_factor(_ctx(one, two)).status == "undecided"


def test_reading_of_the_dip(good):
    one, _ = good
    assert C.read_dip(one).startswith("clearly above")
    assert C.read_dip({"k15_16": _e(0.08)}).endswith("not clearly above zero")
    assert C.read_dip({"k15_16": _e(-0.10)}).startswith("clearly below")
    assert C.read_dip({"k15_16": _e(-0.02)}).startswith("zero or below")


# ---- plumbing
def test_loader_keeps_1963_to_2000_on_the_reference_date(monkeypatch):
    """A made-up long frame in the lake reader's format, with days on both sides of the window."""
    from alpha_research.quant_data import research

    days = pd.bdate_range("1962-12-20", "2001-01-10")
    frame = pd.DataFrame(
        {
            "date": days + pd.offsets.MonthEnd(3),
            "reference_date": days,
            "id": "Mom",
            "value": 0.001,
        }
    )
    asked = {}

    def fake(kind, ids, start, end, clock, settings=None):
        asked.update(kind=kind, ids=ids, start=start, end=end)
        return frame

    monkeypatch.setattr(research, "load", fake)
    got = C.load_mom()
    assert asked == {
        "kind": "french_daily",
        "ids": ["Mom"],
        "start": C.START,
        "end": C.END,
    }
    assert (got.index[0], got.index[-1]) == (C.START, C.END)


def test_descriptive_checks_need_only_the_past_and_looks_wait(business):
    from types import SimpleNamespace

    ctx = SimpleNamespace(past=C.past_table(business), looks=None)
    res = {r.check.name: r for r in run_checks(C, ctx)}
    assert not [r.error for r in res.values() if r.error]
    got = res["overlap_with_month"].outcome.numbers
    assert got["month_end"] == pytest.approx(1, abs=0.02)
    assert got["k15_16"] == pytest.approx(0.74, abs=0.05)
    assert got["mid"] == pytest.approx(0.48, abs=0.05)
    waiting = [r for r in res.values() if r.check.tier == "predictive"]
    assert len(waiting) == 6
    assert all(r.outcome.numbers == {} for r in waiting)
    ctx.ret = business
    assert C.panel_p1(ctx)["readings"] == {"month_end": 456, "k15_16": 910, "mid": 2275}
    assert C.panel_p4(ctx)["months"].sum() == 456
    assert 0 <= C.panel_p8(ctx)["same_sign"] <= 1


def test_no_descriptive_panel_pairs_one_month_end_with_the_next(business):
    """Shuffling the month-end readings inside each decade breaks every pair of neighbours and must change nothing.

    P8 is left out: it compares one reading with the year that holds it, and runs after both looks only.
    """
    from types import SimpleNamespace

    past, rng = C.past_table(business), np.random.default_rng(3)
    ends = past.index[(past["k"] == 0) & past["P"].notna()]
    mixed = past.copy()
    for _, days in pd.Series(ends, index=ends).groupby(ends.year // 10):
        mixed.loc[days, "P"] = rng.permutation(past.loc[days, "P"].to_numpy())
    assert not mixed["P"].equals(past["P"])
    a, b = (SimpleNamespace(ret=business, past=p, looks=None) for p in (past, mixed))
    pd.testing.assert_frame_equal(C.panel_p4(a), C.panel_p4(b))
    assert C.panel_p1(a)["readings"] == C.panel_p1(b)["readings"]
    for check in (C.overlap_with_month, C.equal_ruler):
        x, y = check(a).numbers, check(b).numbers
        for key in x:
            np.testing.assert_allclose(x[key], y[key], rtol=1e-9)


def test_overlap_reads_dates_and_no_return(business):
    from types import SimpleNamespace

    other = pd.Series(0.001, index=business.index, name="Mom")
    a, b = (
        C.overlap_with_month(SimpleNamespace(past=C.past_table(r))).numbers
        for r in (business, other)
    )
    assert a == b


def test_every_plan_row_has_its_check():
    from knowledge.shared.eda.report import plan_rows

    rows = {r["check"].strip("`") for r in plan_rows(FOLDER / "eda_plan.md")}
    assert rows == {f.__name__ for f in collect(C)}


def test_looks_refuse_before_the_descriptive_checks(tmp_path):
    path = tmp_path / "eda_results.json"
    with pytest.raises(RUN.LookRefused, match="descriptive"):
        RUN.before_any_look(path)

    def write(overlap, ruler):
        rows = [("overlap_with_month", overlap), ("equal_ruler", ruler)]
        path.write_text(json.dumps([{"check": c, "status": s} for c, s in rows]))

    write("refuted", "holds")
    with pytest.raises(RUN.LookRefused, match="not run"):
        RUN.before_any_look(path)
    write("holds", "undecided")
    assert RUN.before_any_look(path) is False
    write("holds", "refuted")
    assert RUN.before_any_look(path) is True


def test_a_look_needs_plan_code_and_results_committed(tmp_path):
    import subprocess

    def git(*args):
        who = ("-c", "user.name=t", "-c", "user.email=t@example.invalid")
        subprocess.run(["git", *who, *args], cwd=tmp_path, check=True)

    git("init", "-q")
    for name in RUN.FROZEN:
        (tmp_path / name).write_text("a\n")
    git("add", *RUN.FROZEN[:-1])
    git("commit", "-qm", "all but the results", "--no-verify")
    with pytest.raises(RUN.LookRefused, match="eda_results.json"):
        RUN.frozen_commit(tmp_path)
    git("add", ".")
    git("commit", "-qm", "all", "--no-verify")
    assert len(RUN.frozen_commit(tmp_path)) == 40
    for name in RUN.FROZEN:
        (tmp_path / name).write_text("b\n")
        with pytest.raises(RUN.LookRefused, match=name):
            RUN.frozen_commit(tmp_path)
        (tmp_path / name).write_text("a\n")


def test_a_recorded_look_must_agree_when_computed_again(business, tmp_path, test_db):
    """Made-up returns, an in-memory ledger and a copy of the plan: the real ledger is never touched."""
    from alpha_research.signals.ledger import SignalLedger

    plan = tmp_path / "eda_plan.md"
    plan.write_text((FOLDER / "eda_plan.md").read_text())
    ledger = SignalLedger(session=test_db)
    kw = dict(record=True, ledger=ledger, committed=False, plan=plan)
    first = RUN.run_both(business, False, **kw)
    assert RUN.run_both(business, False, **kw) == first  # nothing new is recorded
    looks = tmp_path / "p7_looks.json"
    rows = json.loads(looks.read_text())
    assert [r["look_id"] for r in rows] == ["P7-1", "P7-2"]
    for key in ("difference", "t", "n"):
        bad = copy.deepcopy(rows)
        bad[1][key] += 1
        looks.write_text(json.dumps(bad))
        with pytest.raises(RUN.LookRefused, match=f"P7-2: {key}"):
            RUN.run_both(business, False, **kw)


@pytest.mark.parametrize("ranks", [False, True])
def test_both_looks_through_run_look_unrecorded(business, ranks):
    """The real entry point on made-up returns, unrecorded; the stand-in ledger would fail on any use."""
    ledger = object()
    later = pd.Series(
        9.0, index=pd.bdate_range("2001-01-01", periods=30), name="Mom"
    )  # must be cut, or the numbers explode
    ret = pd.concat([business, later])
    out = RUN.run_both(ret, ranks, record=False, ledger=ledger, committed=False)
    clean = C.look_one(business, ranks)
    assert out["P7-1"]["diff"] == clean["diff"]
    assert out["P7-2"] == C.look_two(business)
    assert C.decide(out["P7-1"], out["P7-2"])["verdict"] in (
        "go on",
        "narrow",
        "close",
    )
    json.dumps(out)
    if ranks:
        d = C.next_table(business)
        g = d[(d["k"] == 0) & d["N"].notna()]
        assert out["P7-1"]["end"]["b"] == pytest.approx(
            g["P"].corr(g["N"], method="spearman")
        )
    from types import SimpleNamespace

    ctx = SimpleNamespace(past=C.past_table(business), looks=out)
    assert not [r.error for r in run_checks(C, ctx) if r.error]
