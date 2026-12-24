"""IDEA-116 code (goal G297, 2026-12-24) on MADE-UP numbers only: no return or dollar value of the card is read here.

Made-up data test the code and nothing else; no number below is evidence.
"""

import importlib.util
import json
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data import pit
from knowledge.shared.eda.predictive import LookRefused

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "knowledge/studies/2026-12-24_eda_dollar-fall-foreign-stocks"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"idea116_t_{name}", FOLDER / f"{name}.py")  # fmt: skip
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


C = _load("checks")
L = C.L
R = L.R
BP = {**{f: 4.0 for f in L.FUNDS}, R.US: 2.0}


def _released(series):
    return lambda d: pit.available_dates(series, d)


def _world(b, months=208, start="1978-12", seed=1, noise=0.02, eps=1.0, only=None, trend=0.0):  # fmt: skip
    """A made-up world: D of month t+1 = b x S of month t + 0.3 x U + noise. ``only``: the effect lives in those months."""
    rng = np.random.default_rng(seed)
    idx = pd.period_range(start, periods=months, freq="M")
    s = pd.Series((np.arange(months) // 4) % 2, idx, dtype=float)
    u = pd.Series(rng.normal(0.005, 0.04, months), idx)
    hit = b * s.shift(1).fillna(0)
    if only is not None:
        hit = hit.where((idx >= only[0]) & (idx <= only[1]), 0.0)
    d = hit + 0.3 * u + pd.Series(rng.normal(0, noise * eps, months), idx)
    c = pd.Series(rng.normal(0.01, 0.01, months), idx)
    totals = pd.DataFrame({f: d + u for f in L.FUNDS})
    totals[R.US] = u
    return {"d": d.iloc[1:], "u": u.iloc[1:], "s": s, "c": c, "totals": totals.iloc[1:]}  # fmt: skip


def _two(x):
    return R.look_two(x["d"], x["u"], x["s"], x["c"], x["totals"], BP)


# --------------------------------------------------------------------------------------------------- the four conditions
def test_a_planted_effect_is_found():
    out = _two(_world(0.02))
    assert out["yes"] and all(out["conditions"].values())
    assert out["equation_1"]["b"] == pytest.approx(0.02, abs=0.008)
    assert out["equation_1"]["n"] == 207 and out["equation_2"]["n"] == 195
    assert (out["first_return"], out["last_return"]) == ("1979-01", "1996-03")


def test_no_effect_and_the_wrong_sign_give_no():
    said = [_two(_world(0.0, seed=k))["yes"] for k in range(40)]
    assert sum(said) <= 2  # a rule without effect passes at most by rare luck
    out = _two(_world(-0.02))
    assert not out["yes"] and not any(out["conditions"].values())


def test_one_stretch_alone_does_not_carry_a_yes():
    era = (pd.Period("1985-03", "M"), pd.Period("1987-12", "M"))
    out = _two(_world(0.12, only=era, noise=0.01))
    assert out["conditions"]["2_gain_after_costs"]  # large on the whole
    assert not out["conditions"]["3_no_single_stretch"] and not out["yes"]
    # an effect inside two years that are not the named ones is caught by the moving cut
    two = (pd.Period("1990-01", "M"), pd.Period("1991-12", "M"))
    out = _two(_world(0.15, only=two, noise=0.01))
    assert out["b_without_1985_03_to_1987_12"] > R.HALF * out["equation_1"]["b"]
    assert not out["conditions"]["3_no_single_stretch"]


def test_a_price_trend_under_another_name_is_caught():
    rng = np.random.default_rng(3)
    idx = pd.period_range("1978-12", periods=208, freq="M")
    d = pd.Series(0.0, idx)
    for i in range(
        1, 208
    ):  # D follows its own last three months, the dollar has no part of its own
        d.iloc[i] = 0.30 * d.iloc[max(0, i - 3) : i].sum() + rng.normal(0, 0.02)
    s = (d.rolling(3, min_periods=1).sum() > 0).astype(float)
    x = _world(0.0)
    x.update(d=d.iloc[1:], s=s)
    out = _two(x)
    assert out["equation_1"]["b"] > 0
    assert not out["conditions"]["4_not_price_trend_or_rates"] and not out["yes"]


def test_a_market_move_alone_leaves_no_b_and_a_changing_slope_leaves_what_the_plan_says():
    """No noise: b is exact. One slope on U gives zero; a slope that differs by 0.4 gives 0.4 x the mean of U."""
    x = _world(0.0, noise=0.0)
    lag = x["s"].shift(1).reindex(x["u"].index)
    u = x["u"] + 0.02 * lag  # US shares themselves do better after a dollar fall
    rows = R.sample(-0.4 * u, u, x["s"])
    assert R.slope(rows) == pytest.approx(0, abs=1e-12)
    flat = pd.Series(np.where(np.arange(len(u)) % 2, 0.045, -0.035), u.index)
    rows = R.sample((-0.6 + 0.4 * lag) * flat, flat, x["s"])  # mean of U 0.5% a month
    assert R.gain(rows, R.slope(rows)) == pytest.approx(0.006, abs=0.0005)


def test_a_small_gain_fails_the_size_line():
    out = _two(_world(0.004, noise=0.002))
    assert out["conditions"]["1_b_above_zero_and_t"] and not out["conditions"]["2_gain_after_costs"]  # fmt: skip
    assert not out["yes"]


def test_the_numbers_by_hand():
    x = _world(0.02)
    out = _two(x)
    rows = R.sample(x["d"], x["u"], x["s"])
    X = np.column_stack([np.ones(207), rows["S"], rows["U"]])
    b = np.linalg.lstsq(X, rows["D"], rcond=None)[0][1]
    assert out["equation_1"]["b"] == pytest.approx(b)
    assert out["equation_1"]["t"] == min(out["equation_1"]["t_6"], out["equation_1"]["t_19"])  # fmt: skip
    w = rows["S"].mean()
    assert out["gain"] == pytest.approx(12 * w * (1 - w) * b)
    # the switch of December 1978 meets the return of January 1979
    assert rows["S"].iloc[0] == x["s"].iloc[0]
    full = R.sample(x["d"], x["u"], x["s"], x["c"]).dropna()
    t = pd.Period("1985-06", "M")
    assert full.at[t + 1, "M3"] == pytest.approx(x["d"].loc[t - 2 : t].sum())
    assert full.at[t + 1, "M12"] == pytest.approx(x["d"].loc[t - 11 : t - 1].sum())
    assert full.at[t + 1, "U_last"] == x["u"][t] and full.at[t + 1, "C"] == x["c"][t]


def test_cost_of_a_switch():
    idx = pd.period_range("2000-01", periods=12, freq="M")
    flat = pd.DataFrame(0.0, idx, [*L.FUNDS, R.US])
    s = pd.Series([0] * 6 + [1] * 6, idx, dtype=float)
    assert R.cost_a_year(s, flat, BP) == pytest.approx((4.0 + 2.0) / 1e4)
    assert R.cost_a_year(s * 0, flat, BP) == 0
    with pytest.raises(ValueError):
        R.cost_a_year(s, flat, {R.US: 2.0})


def test_nothing_forbidden_is_returned():
    out = _two(_world(0.02))
    assert set(out) == {
        "equation_1", "share_foreign", "switches", "spells", "gain", "cost", "gain_net",
        "smallest_b_without_any_24_months", "b_without_1985_03_to_1987_12", "equation_2",
        "b_of_equation_1_on_the_months_of_equation_2", "conditions", "yes", "first_return", "last_return",
    }  # fmt: skip
    assert set(out["equation_1"]) == {"n", "b", "t_6", "t_19", "t", "slope_U"}
    assert set(out["equation_2"]) == {"n", "b", "t_6", "t_19", "t", "slope_U", "slope_M3", "slope_M12", "slope_U_last", "slope_C"}  # fmt: skip


# ---------------------------------------------------------------------------------------------------------- the switch
def _weekly(values, last="1990-08-29"):
    return pd.Series(values, pd.date_range(end=last, periods=len(values), freq="W-WED"), dtype=float)  # fmt: skip


def test_the_wednesday_and_thirteen_weeks():
    day = pd.Timestamp(
        "1990-08-31"
    )  # a Friday: the Wednesday nine days old is too young
    assert R.last_wednesday(day) == pd.Timestamp("1990-08-15")
    x = _weekly(np.arange(100.0, 140.0))
    x["1990-05-16"] = 200.0  # 91 days before the 15th
    out = R.switch(x, [day], _released("TWEX"))
    assert out["S"].tolist() == [1.0] and out["fresh"].all()
    x["1990-05-16"] = x["1990-08-15"]  # no change is not a fall
    assert R.switch(x, [day], _released("TWEX"))["S"].tolist() == [0.0]


def test_a_dollar_date_one_day_early_is_seen(monkeypatch):
    day = pd.Timestamp("1990-08-31")
    x = _weekly(np.full(40, 100.0))
    x["1990-08-22"] = 90.0  # the fall comes in the week that is only nine days old
    right = R.switch(x, [day], _released("TWEX"))["S"].iloc[0]
    assert right == 0.0
    monkeypatch.setattr(R, "MIN_AGE", pd.Timedelta(days=9))
    assert R.switch(x, [day], _released("TWEX"))["S"].iloc[0] == 1.0
    monkeypatch.undo()
    # daily values dated one day early: Thursday's fall is read as Wednesday's and turns the switch
    daily = pd.Series(100.0, pd.bdate_range("2010-01-04", "2010-08-31"))
    daily["2010-08-19":] = 90.0  # a Thursday
    end = [pd.Timestamp("2010-08-31")]  # reads Wednesday the 18th
    early = daily.set_axis(daily.index - pd.Timedelta(days=1))
    assert R.switch(daily, end, _released("DTWEXBGS"))["S"].tolist() == [0.0]
    assert R.switch(early, end, _released("DTWEXBGS"))["S"].tolist() == [1.0]
    # the weekly index moved by a day is refused outright
    with pytest.raises(R.EarlyDate):
        R.on_wednesdays(x.set_axis(x.index - pd.Timedelta(days=1)))


def test_a_value_not_yet_released_is_refused():
    x = _weekly(np.arange(40.0, 80.0))
    late = lambda d: d + pd.Timedelta(days=30)  # noqa: E731
    with pytest.raises(R.EarlyDate):
        R.switch(x, [pd.Timestamp("1990-08-31")], late)


def test_a_missing_week_gives_no_switch():
    days = [pd.Timestamp("1990-07-31"), pd.Timestamp("1990-08-31")]
    x = _weekly(np.linspace(140.0, 100.0, 40))
    assert R.switch(x, days, _released("TWEX"))["S"].tolist() == [1.0, 1.0]
    up = x.copy()
    up["1990-08-15"] = 300.0
    assert R.switch(up, days, _released("TWEX"))["S"].tolist() == [1.0, 0.0]
    for gone in ("1990-08-15", "1990-05-16"):  # this week, or the one 13 weeks before
        out = R.switch(up.drop(pd.Timestamp(gone)), days, _released("TWEX"))
        assert out["S"].tolist() == [1.0, 1.0] and out["fresh"].tolist() == [True, False]  # fmt: skip
    # a holiday on a Wednesday: Tuesday's value counts
    daily = pd.Series(100.0, pd.bdate_range("2010-01-04", "2010-08-31")).drop(pd.Timestamp("2010-08-18"))  # fmt: skip
    daily["2010-08-17"] = 90.0
    assert R.switch(daily, [pd.Timestamp("2010-08-31")], _released("DTWEXBGS"))["S"].tolist() == [1.0]  # fmt: skip
    # nothing before the first pair of values
    short = _weekly(np.arange(100.0, 105.0))
    assert R.switch(short, days, _released("TWEX"))["S"].isna().all()


@pytest.mark.parametrize(
    "series, first, last, start, freq",
    [
        ("TWEX", "1978-12-01", "1996-03-31", "1978-09-06", "W-WED"),
        ("DTWEXBGS", "2006-01-01", "2021-12-31", "2006-01-02", "B"),
    ],
)
def test_every_switch_agrees_with_a_walk_through_the_calendar(series, first, last, start, freq):  # fmt: skip
    """All month-ends of both looks, holidays blanked, rebuilt day by day without the code under test."""
    from pandas.tseries.holiday import USFederalHolidayCalendar

    dates = pd.date_range(start, last, freq=freq)
    if freq == "B":
        dates = dates.difference(USFederalHolidayCalendar().holidays(start, last))
    rng = np.random.default_rng(4)
    x = pd.Series(100 + rng.normal(0, 0.5, len(dates)).cumsum(), dates)
    days = L.month_ends(L.sessions(first, last))
    out = R.switch(x, days, _released(series))
    day_1 = pd.Timedelta(days=1)

    def walk(day):
        for _ in range(7):
            if day in x.index:
                return day
            day -= day_1
        return None

    held = np.nan
    for day, got in zip(days, out["S"]):
        wed = day - 10 * day_1
        while wed.day_name() != "Wednesday":
            wed -= day_1
        now, before = walk(wed), walk(wed - 13 * 7 * day_1)
        if now is not None and before is not None:
            held = 1.0 if x[now] < x[before] else 0.0
            assert 12 <= (day - wed).days <= 16
            # worst weekday seen in the 1980s: out on the Friday of the week after, usable the day after
            assert wed + 9 * day_1 + day_1 <= day - 2 * day_1
        assert (np.isnan(got) and np.isnan(held)) or got == held


def test_the_calendar_gives_the_months_the_plan_states():
    early = L.month_ends(L.sessions("1978-12-01", "1996-03-31"))
    assert len(early) == 208 and early[0] == pd.Timestamp("1978-12-29")
    assert pd.Timestamp("1982-05-28") in early and pd.Timestamp("1991-03-28") in early
    # the broad index starts on 2006-01-02: the first switch is April's, the first return May's
    days = L.month_ends(L.sessions("2006-01-01", "2021-12-31"))
    index = pd.Series(1.0, pd.bdate_range("2006-01-02", "2021-12-31"))
    s = R.switch(index, days, _released("DTWEXBGS"))["S"]
    assert str(s.first_valid_index()) == "2006-04"
    assert len(pd.period_range(s.first_valid_index() + 1, "2021-12", freq="M")) == L.MONTHS["P7-1"][2]  # fmt: skip
    # the oldest TWEX value needed lies inside the exception of the register
    assert R.last_wednesday(early[0]) - R.LOOK_BACK - R.FALLBACK >= pd.Timestamp(L.RESERVED_FROM)  # fmt: skip


# ----------------------------------------------------------------------------------------------------- look 1, the veto
def _one(b, **k):
    x = _world(b, months=192, start="2006-01", **k)
    x["s"] = x["s"].iloc[3:]  # first switch April 2006
    return x


def test_look_one_goes_on_only_when_both_conditions_hold():
    x = _one(0.02)
    out = R.look_one(x["d"], x["u"], x["s"], x["totals"], BP)
    assert out["go_on"] and out["dollar_rule"]["n"] == out["price_rule"]["n"] == 188
    assert out["dollar_rule"]["gain_net"] == out["dollar_rule"]["gain"] - out["dollar_rule"]["cost"]  # fmt: skip
    x = _one(-0.02)
    assert not R.look_one(x["d"], x["u"], x["s"], x["totals"], BP)["go_on"]
    # a dollar switch that is a late copy of the price rule loses to it
    rng = np.random.default_rng(5)
    d = pd.Series(np.repeat(rng.choice([-0.03, 0.03], 32), 6), x["totals"].index.insert(0, pd.Period("2006-01")))  # fmt: skip
    s = R.price_switch(d).shift(1).loc["2006-04":]
    out = R.look_one(d.iloc[1:], x["u"], s, x["totals"], BP)
    assert out["price_rule"]["gain_net"] > out["dollar_rule"]["gain_net"]
    assert not out["go_on"]


# ------------------------------------------------------------------------------------------------- the ledger and locks
@pytest.fixture
def ledger(test_db):
    from alpha_research.signals.ledger import SignalLedger

    return SignalLedger(session=test_db)


def _plan(tmp_path):
    p = tmp_path / "eda_plan.md"
    p.write_text((FOLDER / "eda_plan.md").read_text())
    return p


def test_a_look_is_recorded_once_and_stops_at_its_clock(tmp_path, ledger):
    plan = _plan(tmp_path)
    x = _one(0.02)
    out = L.run("P7-1", x, BP, "abc", plan=plan, ledger=ledger, committed=False)
    assert out["go_on"] and out["plan_commit"] == "abc" and out["ledger_id"]
    row = json.loads((tmp_path / "p7_looks.json").read_text())[0]
    assert row["research_clock"] == "2021-12-31" and row["ic_mean"] == out["dollar_rule"]["b"]  # fmt: skip
    with pytest.raises(LookRefused, match="never repeated"):
        L.run("P7-1", x, BP, "abc", plan=plan, ledger=ledger, committed=False)
    y = _world(0.02)
    out = L.run("P7-2", y, BP, "abc", plan=plan, ledger=ledger, committed=False)
    assert out["yes"] and out["equation_1"]["n"] == 207


def test_months_after_the_clock_change_nothing_and_missing_months_stop_the_look(tmp_path):  # fmt: skip
    plan = _plan(tmp_path)
    x = _one(0.02)
    a = L.run("P7-1", x, BP, "c", plan=plan, record=False, committed=False)
    late = pd.period_range("2022-01", periods=6, freq="M")
    more = {k: pd.concat([v, v.iloc[-6:].set_axis(late) * 50]) for k, v in x.items()}
    assert L.run("P7-1", more, BP, "c", plan=plan, record=False, committed=False) == a
    with pytest.raises(LookRefused, match="the plan says"):
        L.run("P7-1", {k: v.iloc[:-1] for k, v in x.items()}, BP, "c", plan=plan, record=False, committed=False)  # fmt: skip


def _repo(tmp_path, text):
    """A small made-up repository with a pushed plan."""
    far, here = tmp_path / "far.git", tmp_path / "here"

    def git(*a, cwd=here):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a], cwd=cwd, check=True, capture_output=True)  # fmt: skip

    git("init", "--bare", str(far), cwd=tmp_path)
    git("init", str(here), cwd=tmp_path)
    git("config", "core.hooksPath", "/dev/null")
    for name in L.CODE:
        (here / name).write_text("x = 1\n")
    (here / "eda_plan.md").write_text(text)
    git("add", ".")
    git("commit", "-m", "plan")
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=here, capture_output=True, text=True).stdout.strip()  # fmt: skip
    return here, git, head, far


def test_no_look_without_a_release_line_of_a_pushed_plan(tmp_path):
    here, git, c, far = _repo(tmp_path, "# plan\n\n## 9. Releases\n")
    plan = here / "eda_plan.md"
    with pytest.raises(LookRefused, match="0 release lines"):
        L.released_commit("P7-1", plan)
    plan.write_text(plan.read_text() + f"RELEASE P7-1: lead, 2026-12-25, plan commit {c[:12]}\n")  # fmt: skip
    with pytest.raises(LookRefused, match="unmodified"):
        L.released_commit("P7-1", plan)
    git("commit", "-am", "release")
    with pytest.raises(LookRefused, match="no remote branch"):
        L.released_commit("P7-1", plan)
    git("remote", "add", "origin", str(far))
    git("push", "origin", "HEAD:refs/heads/x")
    git("fetch", "origin")
    assert L.released_commit("P7-1", plan) == c[:12]
    with pytest.raises(LookRefused, match="0 release lines"):
        L.released_commit("P7-2", plan)  # one release opens one look
    (here / "rule.py").write_text("x = 2\n")
    git("commit", "-am", "code")
    with pytest.raises(LookRefused, match="code changed"):
        L.released_commit("P7-1", plan)
    (here / "rule.py").write_text("x = 1\n")
    shared = here / L.SHARED[0].removeprefix(":/")
    shared.parent.mkdir(parents=True)
    shared.write_text("x = 1\n")
    git("add", ".")
    git("commit", "-m", "back, and shared code")
    with pytest.raises(LookRefused, match="code changed"):
        L.released_commit("P7-1", plan)
    shared.unlink()
    git("commit", "-am", "shared code back")
    assert L.released_commit("P7-1", plan) == c[:12]
    plan.write_text(plan.read_text().replace("# plan", "# another plan"))
    git("commit", "-am", "plan edited")
    with pytest.raises(LookRefused, match="plan changed"):
        L.released_commit("P7-1", plan)


def test_look_two_stays_shut_without_a_go_on(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "HERE", tmp_path)
    monkeypatch.setattr(L, "DETAIL", {k: tmp_path / v.name for k, v in L.DETAIL.items()})  # fmt: skip
    with pytest.raises(LookRefused, match="stays shut"):
        L.order_kept("P7-2")
    L.DETAIL["P7-1"].write_text(json.dumps({"go_on": False}))
    with pytest.raises(LookRefused, match="stays shut"):
        L.order_kept("P7-2")
    with pytest.raises(LookRefused, match="was run"):
        L.order_kept("P7-1")
    L.DETAIL["P7-1"].write_text(json.dumps({"go_on": True}))
    with pytest.raises(LookRefused, match="without returns"):
        L.order_kept("P7-2")


def test_every_row_of_the_plan_has_its_check():
    from knowledge.shared.eda.checks import collect
    from knowledge.shared.eda.report import plan_rows

    rows = {r["check"].strip("`"): r["link"] for r in plan_rows(FOLDER / "eda_plan.md")}
    code = {f.__name__: f.__eda_check__.link for f in collect(C)}
    assert rows == code


# ------------------------------------------------------------------------------- the readers, on made-up tables
def _long(wide, **attrs):
    out = wide.rename_axis("reference_date").reset_index().melt("reference_date", var_name="id", value_name="value")  # fmt: skip
    out.attrs.update(missing=[], **attrs)
    return out


@pytest.fixture
def made_up_lake(monkeypatch):
    """Every reader the runner and the checks call, replaced by random numbers of the right shape."""
    import alpha_research.quant_data.pipelines.ingest_ken_french_countries as kfc
    import knowledge.shared.eda.data as data
    from alpha_research.quant_data import research

    rng = np.random.default_rng(9)
    days = L.sessions("2005-12-01", "2021-12-31")
    held = {}

    def panel(tickers, *, start, clock):
        assert pd.Timestamp(clock) == pd.Timestamp("2021-12-31")
        return {"ret": pd.DataFrame(rng.normal(0, 0.01, (len(days), len(tickers))), days, tickers)}  # fmt: skip

    def load(kind, ids, start, end, clock):
        if kind == "french_monthly":
            idx = pd.date_range("1979-01-31", "1996-03-31", freq=pd.offsets.MonthEnd())
            v = pd.DataFrame(rng.normal(0.005, 0.03, (len(idx), 2)), idx, ids)
        elif ids[0].startswith("IR3"):
            idx = pd.date_range("1978-12-01", "1996-03-01", freq="MS")
            v = pd.DataFrame(rng.uniform(5, 12, (len(idx), 5)), idx, ids)
        elif ids == ["TWEX"]:
            idx = pd.date_range("1978-09-06", "1996-03-27", freq="W-WED")
            v = pd.DataFrame(100 + rng.normal(0, 1, (len(idx), 1)).cumsum(0), idx, ids)
        else:
            assert ids == ["DTWEXBGS"]
            idx = pd.bdate_range("2006-01-02", "2021-12-31")
            v = pd.DataFrame(100 + rng.normal(0, 0.3, (len(idx), 1)).cumsum(0), idx, ids)  # fmt: skip
        assert pd.Timestamp(start) <= idx[0] and idx[-1] <= pd.Timestamp(end)
        held[ids[0]] = v
        return _long(v)

    months = pd.date_range("1975-01-31", "2024-12-31", freq=pd.offsets.MonthEnd())
    countries = pd.DataFrame(rng.normal(0.01, 0.05, (len(months), 5)), months, L.COUNTRIES)  # fmt: skip
    monkeypatch.setattr(data, "load_etf_panel", panel)
    monkeypatch.setattr(data, "load_cash", lambda d, clock: pd.Series(0.0001, d, name="cash"))  # fmt: skip
    monkeypatch.setattr(data, "load_regimes", lambda names, clock: pd.DataFrame(1.0, days, names))  # fmt: skip
    monkeypatch.setattr(research, "load", load)
    monkeypatch.setattr(kfc, "load_countries", lambda: countries)
    held["countries"] = countries
    return held


def test_the_readers_give_the_months_and_the_differences_the_plan_states(made_up_lake, tmp_path):  # fmt: skip
    plan = _plan(tmp_path)
    x = L.inputs_one()
    L.run("P7-1", x, L.costs(), "c", plan=plan, record=False, committed=False)
    x = L.inputs_two()
    out = L.run("P7-2", x, L.costs(), "c", plan=plan, record=False, committed=False)
    assert (out["equation_1"]["n"], out["equation_2"]["n"]) == (207, 195)
    local, us, rate = (made_up_lake[k] for k in ("countries", "Mkt-RF", L.RATES[0]))
    by_hand = (local.loc["1985-06-30"].to_numpy() - rate.loc["1985-05-01"].to_numpy() / 1200).mean()  # fmt: skip
    m = pd.Period("1985-06", "M")
    assert x["d"][m] == pytest.approx(by_hand - us.at["1985-06-30", "Mkt-RF"])
    assert x["c"][m] == pytest.approx(rate.loc["1985-06-01"].mean() / 100 - 12 * us.at["1985-06-30", "RF"])  # fmt: skip


def test_the_shared_code_frozen_by_a_release_exists():
    assert all((ROOT / p.removeprefix(":/")).is_file() for p in L.SHARED)


def test_costs_come_from_the_measured_table():
    bp = L.costs()
    assert set(bp) == {*L.FUNDS, R.US} and all(2.0 <= v <= 10.0 for v in bp.values())


def test_the_checks_keep_the_reserved_years_shut_before_a_go_on(made_up_lake, tmp_path, monkeypatch):  # fmt: skip
    from knowledge.shared.eda.checks import collect

    monkeypatch.setattr(L, "DETAIL", {k: tmp_path / v.name for k, v in L.DETAIL.items()})  # fmt: skip
    ctx = C.build_context()
    said = {f.__name__: f(ctx) for f in collect(C)}
    assert "TWEX" not in made_up_lake and "Mkt-RF" not in made_up_lake
    assert {k for k, v in said.items() if v.status != "undecided"} <= {"direction_counts"}  # fmt: skip
    # after a go on they are read, and a missing month is seen
    x = _one(0.02)
    first = R.look_one(x["d"], x["u"], x["s"], x["totals"], BP)
    L.DETAIL["P7-1"].write_text(json.dumps(first))
    month = {"TWEX": "W-WED", "TWEXMTHY": "MS"}
    monkeypatch.setattr(C, "_held", lambda s, a, b: pd.Series(100.0, pd.date_range(a, b, freq=month[s])))  # fmt: skip
    ctx = C.build_context()
    assert C.history_complete(ctx).status == "holds"  # fmt: skip
    ok = C.index_matches_monthly(ctx)
    assert ok.numbers["months_compared"] == 211
    made_up_lake["countries"].iloc[100, 2] = np.nan
    gap = C.history_complete(C.build_context())
    assert gap.status == "refuted"
