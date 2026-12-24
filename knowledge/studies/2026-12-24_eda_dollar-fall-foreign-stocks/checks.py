"""IDEA-116 EDA: the checks of eda_plan.md section 3. None of them reads a return (goal G297, 2026-12-24).

The two looks are in ``run_looks.py``; checks marked predictive only repeat what a finished look wrote. The reserved years
(before 1996-04) are not opened before look 1 has run and said go on. It said stop (2026-12-24), so their checks stay undecided.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

from knowledge.shared.eda.checks import Outcome, eda_check

HERE = Path(__file__).resolve().parent
_s = importlib.util.spec_from_file_location("idea116_looks", HERE / "run_looks.py")
L = importlib.util.module_from_spec(_s)
_s.loader.exec_module(L)
R = L.R
FIRST, LAST = pd.Period("1979-01", "M"), pd.Period(
    "1996-03", "M"
)  # return months of look 2
SHUT = "early years: shut until look 1 says go on, or a file is not in the lake"
STOPPED = "not run: look 1 stopped the work"
PROXIES = ["dollar_rally", "equity_bear", "zero_rates"]


def _held(series: str, first: str, last: str) -> pd.Series:
    """One FRED series, or an empty one when it is not in the lake."""
    from alpha_research.quant_data.qconfig import QuantDataSettings
    from alpha_research.quant_data.verify_kit import fred_series

    return fred_series(QuantDataSettings.from_env(), series).loc[first:last]


def build_context(clock=None):
    """Switches, dates and blanks. Country and US returns are turned into 'there or not' at once."""
    from alpha_research.quant_data import pit, research
    from alpha_research.quant_data.pipelines.ingest_ken_french_countries import (
        load_countries,
    )
    from knowledge.shared.eda.data import load_regimes

    end = L.END["P7-1"]
    days = L.month_ends(L.sessions("2006-01-01", end))
    seen = L.dollar_switch("DTWEXBGS", "2006-01-01", end, days)
    proxies = load_regimes(PROXIES, clock=end).reindex(days, method="ffill")
    proxies.index = proxies.index.to_period("M")
    there, early = None, None
    if not _look("P7-1").get(
        "go_on"
    ):  # the reserved years stay shut until look 1 says go on
        none = pd.Series(dtype=float)
        return SimpleNamespace(seen=seen, proxies=proxies, week=none, month=none, early=early, there=there)  # fmt: skip
    week = _held("TWEX", L.RESERVED_FROM, L.END["P7-2"])
    month = _held("TWEXMTHY", L.RESERVED_FROM, L.END["P7-2"])
    if len(week):
        old_days = L.month_ends(L.sessions("1978-12-01", L.END["P7-2"]))
        early = R.switch(R.on_wednesdays(week), old_days, lambda d: pit.available_dates("TWEX", d))  # fmt: skip
    local = load_countries()
    if len(local):
        local = local.loc[L.STOCKS_FROM : L.END["P7-2"]]
        us = research.load("french_monthly", ["Mkt-RF", "RF"], L.STOCKS_FROM, L.END["P7-2"], "1996-12-31")  # fmt: skip
        rate = L.fred(L.RATES, "1978-12-01", L.END["P7-2"])
        there = {
            "countries": _months(local.notna(), FIRST),
            "us_and_bills": _months(us.pivot(index="reference_date", columns="id", values="value").notna(), FIRST),  # fmt: skip
            "short_rates": _months(rate.notna(), FIRST - 1),
        }
    return SimpleNamespace(seen=seen, proxies=proxies, week=week, month=month, early=early, there=there)  # fmt: skip


def _months(there: pd.DataFrame, first: pd.Period) -> dict:
    """Missing months per column between ``first`` and 1996-03."""
    want = pd.period_range(first, LAST, freq="M")
    have = there.set_axis(there.index.to_period("M")).reindex(want)
    return {c: int((~have[c].eq(True)).sum()) for c in there.columns}


def _look(name: str) -> dict:
    p = L.DETAIL[name]
    return json.loads(p.read_text()) if p.exists() else {}


def _why_shut() -> str:
    """Why a check of the early years has no answer: look 1 said stop, or it has not opened them yet."""
    return STOPPED if _look("P7-1").get("go_on") is False else SHUT


@eda_check(
    link="who",
    implication="Foreign funds are net buyers of the five markets after a dollar fall",
    refuted_if="purchases do not rise",
)
def foreign_buyers(ctx):
    return Outcome("undecided", {}, "no flows by country in the lake; sources of the time: yes for Germany to early 1986, no for US buyers later in 1986")  # fmt: skip


@eda_check(
    link="pressure",
    implication="Short rates of the five fall against the US rate after a dollar fall",
    refuted_if="the gap does not move or widens",
)
def money_eases(ctx):
    return Outcome("undecided", {}, "not computed: outside the outputs the plan allowed in the reserved years, which stay unread")  # fmt: skip


@eda_check(
    link="trace",
    implication="The buying lasts for months",
    refuted_if="it stops in the same month",
)
def buying_lasts(ctx):
    return Outcome("undecided", {}, "no flows by country in the lake")


@eda_check(
    link="trace",
    implication="The files hold every month the rule needs, 1979-01 to 1996-03",
    refuted_if="one of the five countries, a short rate or the US lacks a month, or one month has no fresh switch",
)
def history_complete(ctx):
    if ctx.there is None or ctx.early is None:
        return Outcome("undecided", {}, _why_shut())
    n = {f"{k}_missing_months": sum(v.values()) for k, v in ctx.there.items()}
    used = ctx.early.loc[FIRST - 1 : LAST - 1]
    n["months_without_fresh_switch"] = int((~used["fresh"]).sum())
    return Outcome("refuted" if sum(n.values()) else "holds", n)


@eda_check(
    link="trace",
    implication="TWEX is the weekly form of the Fed's ten-currency index",
    refuted_if="its monthly mean is 1% or more away from TWEXMTHY in any month from 1978-09 to 1996-03",
)
def index_matches_monthly(ctx):
    from alpha_research.quant_data.verify_ken_french_countries import month_average_gaps

    if ctx.week.empty or ctx.month.empty:
        return Outcome("undecided", {}, _why_shut())
    g = month_average_gaps(ctx.week, ctx.month)
    n = {k: g[k] for k in ("months_compared", "months_beyond_1pct")}
    ok = n["months_beyond_1pct"] == 0 and n["months_compared"] == len(pd.period_range("1978-09", LAST, freq="M"))  # fmt: skip
    return Outcome("holds" if ok else "refuted", n)


@eda_check(
    link="trace",
    implication="The switch takes both sides often enough to compare them",
    refuted_if="one side holds fewer than a tenth of the months (said on the page; it stops nothing)",
)
def direction_counts(ctx):
    n = {"seen_" + k: v for k, v in R.spells(ctx.seen["S"].loc["2006-04":"2021-11"]).items()}  # fmt: skip
    shares = [n["seen_share_foreign"]]
    if ctx.early is not None:
        old = R.spells(ctx.early["S"].loc[FIRST - 1 : LAST - 1])
        n.update({"early_" + k: v for k, v in old.items()})
        shares.append(old["share_foreign"])
    ok = all(0.1 <= s <= 0.9 for s in shares)
    return Outcome("holds" if ok else "refuted", n, "" if ctx.early is not None else f"look 1's months; early years {_why_shut()}")  # fmt: skip


@eda_check(
    link="returns",
    implication="On five funds the rule beats a fixed mix after costs and beats the three-month price rule (look 1)",
    refuted_if="not above zero after costs, or not better than the price rule",
    tier="predictive",
)
def seen_years(ctx):
    x = _look("P7-1")
    if not x:
        return Outcome("undecided", {}, "look 1 not run")
    n = {k: x[k]["gain_net"] for k in ("dollar_rule", "price_rule")}
    return Outcome("holds" if x["go_on"] else "refuted", n)


@eda_check(
    link="returns",
    implication="After a dollar fall the five beat the US next month, in local money above their own short rates (look 2)",
    refuted_if="one of the four conditions of section 4 fails",
    tier="predictive",
)
def early_years(ctx):
    x = _look("P7-2")
    if not x:
        return Outcome("undecided", {}, _why_shut())
    n = {"b": x["equation_1"]["b"], "t": x["equation_1"]["t"], "gain_net": x["gain_net"], **x["conditions"]}  # fmt: skip
    return Outcome("holds" if x["yes"] else "refuted", n)


def _states(ctx, proxy: str) -> Outcome:
    """How often the feared state was on, and which side the rule held then. No return."""
    s = ctx.seen["S"].loc["2006-04":"2021-11"]
    on = ctx.proxies[proxy].reindex(s.index).eq(1)
    n = {"months_on": int(on.sum()), "of": len(s), "holding_the_five": int(s[on].sum())}
    return Outcome("undecided", n, "states only; no return in them was read")  # fmt: skip


@eda_check(
    link="failure:dollar_rally",
    implication="A fast dollar rise helps foreign exporters while the rule holds US shares",
    refuted_if="the state never came in 2006 to 2021",
)
def fast_dollar_rise(ctx):
    return _states(ctx, "dollar_rally")


@eda_check(
    link="failure:equity_bear",
    implication="A bear market moves all shares together and leaves nothing to choose",
    refuted_if="the state never came in 2006 to 2021",
)
def bear_market(ctx):
    return _states(ctx, "equity_bear")


@eda_check(
    link="failure:zero_rates",
    implication="Rates near zero leave no room for easier money",
    refuted_if="the state never came in 2006 to 2021",
)
def no_room_to_ease(ctx):
    return _states(ctx, "zero_rates")


@eda_check(
    link="failure:exporters_profits",
    implication="Exporters' profits suffer more than the buying helps",
    refuted_if="b is clearly above zero in look 2",
)
def exporters_profits(ctx):
    return Outcome("undecided", {}, f"no profit forecasts by country in the lake; look 2 {_why_shut()}")  # fmt: skip


@eda_check(
    link="failure:funds_take_gains",
    implication="Foreign funds cash in their currency gains and sell, as US investors did after mid-1986",
    refuted_if="flows by country show no such sales",
)
def funds_take_gains(ctx):
    return Outcome("undecided", {}, "no flows by country in the lake")


@eda_check(
    link="failure:money_does_not_follow",
    implication="A country's money does not follow the fall of the dollar index",
    refuted_if="its short rate falls after every fall of the index",
)
def money_does_not_follow(ctx):
    return Outcome("undecided", {}, "not computed: outside the outputs the plan allowed in the reserved years, which stay unread")  # fmt: skip


@eda_check(
    link="failure:own_price_trend",
    implication="It is the markets' own price trend under another name",
    refuted_if="b of equation (2) is at least half of b of equation (1), and look 1 beats the price rule",
)
def own_price_trend(ctx):
    a, z = _look("P7-1"), _look("P7-2")
    if not z:
        note = f"look 2 {_why_shut()}" if a else "no look run"
        return Outcome("undecided", dict(a.get("conditions", {})), note)
    ok = a["conditions"]["better_than_price_rule"] and z["conditions"]["4_not_price_trend_or_rates"]  # fmt: skip
    return Outcome("refuted" if ok else "holds", {"b_1": z["equation_1"]["b"], "b_2": z["equation_2"]["b"]})  # fmt: skip
