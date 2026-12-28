# 2026-12-13: created by researcher event-flows (lead goal G119, card IDEA-092).
"""Draws the EDA from its saved numbers: the tables of ``eda.md``, the interactive page and its pictures.

    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_real_yield_gate/report.py [--pictures]

``eda.md`` is the one text. This script fills its tables (between ``<!-- table:x -->`` and ``<!-- /table -->``; the
implication table is ``eda fill``'s), then renders it as ``report/2026-12-13_IDEA-092_实际利率跳升撤债券_数据探索.html`` with each picture replaced by the same
chart in interactive form. ``--pictures`` photographs those charts (Playwright) for GitHub and email. Nothing is
computed from market data here. The page's style and script are those of the rate-shock review beside this folder. The
round trips day by day are drawn by goal G116's event-study module.
"""

from __future__ import annotations

import argparse
import base64
import gzip
import html
import json
import re
from pathlib import Path
from typing import Callable, Dict, List, Sequence
from urllib.parse import urljoin

import mistune
import pandas as pd
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs
from plotly.subplots import make_subplots

from alpha_research.backtests.reporting.ml_deliverable.page import render_math
from knowledge.shared.notation import notation_table

HERE = Path(__file__).resolve().parent
DATA, OUT, TEXT = HERE / "data", HERE / "report", HERE / "eda.md"
REVIEW = HERE.parent / "2026-12-13_rate_shock_episodes"
#: the page is sent on its own, so its links name the repository; eda.md is written with relative ones
BLOB = (
    "https://github.com/wangzl-eric/Invest_strategy/blob/main/knowledge/studies/"
    + HERE.name
    + "/"
)

BLACK, GREEN, ORANGE, BLUE = "#000000", "#009E73", "#D55E00", "#0072B2"
AMBER, PINK, SKY = "#E69F00", "#CC79A7", "#56B4E9"
GREY, INK, GRID = "#777777", "#374151", "#e7e7e7"
FONT = dict(
    family='system-ui,-apple-system,"PingFang SC",sans-serif', size=12, color=INK
)
BOOKS = (
    ("core", "plain book", BLACK),
    ("gated", "recorded book", GREEN),
    ("60/40", "60/40", ORANGE),
    ("SPY", "SPY", BLUE),
)
LOOKS = (
    ("p7_1", "10-year Treasury, 1963 to 2002"),
    ("p7_2", "plain book's bond funds, 2012 to 2021"),
)
PROXIES = {
    "rates_falling": "yields falling (10-year down more than 0.50 in 63 sessions)",
    "vol_spike": "volatility spike (VIX above 1.5 times its 21-session low)",
    "qe_expanding": "Fed buying (balance sheet up more than 2% in 13 weeks)",
    "hiking_cycle": "Fed hiking (funds rate up more than 0.75 in 126 sessions)",
    "rates_rising": "yields rising (10-year up more than 0.50 in 63 sessions)",
}


FUNDS = (
    ("TIP", GREEN),
    ("EMB", SKY),
    ("LQD", AMBER),
    ("TLT", ORANGE),
    ("HYG", PINK),
    ("IEF", BLUE),
    ("SHY", GREY),
)
#: round trips drawn day by day: picture name -> (the key in the saved files, dotted lines); Fed dates from the official
#: calendar in the lake
TRIPS = {
    "trip_2020": (
        "2020",
        (("2020-03-15", "Fed cuts"), ("2020-03-23", "Fed: unlimited buying")),
    ),
    "trip_2017": ("2017", (("2017-03-15", "Fed raises rates"),)),
    "trip_2018": (
        "2018",
        (("2018-09-26", "Fed raises rates"), ("2018-11-08", "Fed meeting")),
    ),
}


def load(name: str) -> dict:
    return json.loads((DATA / name).read_text())


def num(value, digits: int = 1, sign: bool = False) -> str:
    """A number with a true minus sign; blank stays blank, and what rounds to zero has no sign."""
    if value is None or pd.isna(value):
        return ""
    if round(value, digits) == 0:
        return f"{0:.{digits}f}"
    return f"{value:{'+' if sign else ''},.{digits}f}".replace("-", "−")


def grid(head: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    return "\n".join(
        lines + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    )


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------


def small(p: float) -> str:
    return "under 0.001" if p < 0.001 else num(p, 3)


def table_looks() -> str:
    """The three readings of each look, side by side."""
    looks = [load(f"look_{key}.json") for key, _ in LOOKS]
    of = ("the position", "the book")
    rows = [
        ["return a day while held, minus return a day while out", *(f"{num(r['recorded']['slope'] * 1e4, 1, True)} bp of {w}" for r, w in zip(looks, of))],
        ["**1.** recorded test: t, one-sided p", *(f"{num(r['recorded']['t'], 2)}, {small(r['recorded']['p_value'])}" for r in looks)],
        ["**2.** of 2,000 copies of the rule moved to random dates, how many did as well", *(f"{r['placebo']['p'] * 2000:,.0f}" for r in looks)],
        ["**3.** round trips: t, one-sided p of their payoffs", *(f"{num(r['round_trips']['t'], 2)}, {small(r['round_trips']['p'])}" for r in looks)],
        ["mean payoff of a round trip", *(f"{num(r['round_trips']['mean'] * 100, 2, True)}% of {w}" for r, w in zip(looks, of))],
        ["round trips that paid", *(f"{r['round_trips']['share_positive'] * r['round_trips']['n']:.0f} of {r['round_trips']['n']}" for r in looks)],
        ["Sharpe of these bonds held all the time / with the rule", *(f"{num(r['information_ratio']['sharpe_held'], 2)} / {num(r['information_ratio']['sharpe_gated'], 2)}" for r in looks)],
        ["information ratio of the rule over holding", *(num(r["information_ratio"]["ratio"], 2) for r in looks)],
        ["verdict in the plan's words", *(f"**{r['word']}**" for r in looks)],
    ]  # fmt: skip
    return grid(["", *(label for _, label in LOOKS)], rows)


def table_split() -> str:
    """Mean payoff of a round trip, cut four ways. Shown without a claim."""
    looks = [load(f"look_{key}.json") for key, _ in LOOKS]

    def cells(pick: Callable[[dict], dict]) -> List[str]:
        got = []
        for r in looks:
            part = pick(r) or {}
            got.append(
                f"{num(part['mean'] * 100, 2, True)}% ({part['n']})"
                if part.get("n")
                else ""
            )
        return got

    rows = []
    for decade in sorted({d for r in looks for d in r["by_decade"]}):
        rows.append(
            [f"alarm in the {decade}s", *cells(lambda r: r["by_decade"].get(decade))]
        )
    for who in ("2-year", "10-year"):
        rows.append(
            [f"rise led by the {who} yield", *cells(lambda r: r["by_leader"].get(who))]
        )
    for name, label in PROXIES.items():
        for state, word in (("1.0", ""), ("0.0", "not: ")):
            row = cells(lambda r: r["by_proxy"].get(name, {}).get(state))
            if any(row):
                rows.append([word + label, *row])
    return grid(["", *(label for _, label in LOOKS)], rows)


def table_path() -> str:
    """The bonds' return after an alarm beside their return after any day of the same years."""
    usual = load("panels.json")["P1"]["return_over_cash_from_any_day"]
    looks = [
        (load(f"look_{key}.json")["excess_after_alarm"], usual[key]) for key, _ in LOOKS
    ]

    def cell(part: dict) -> str:
        return f"{num(part['mean'] * 100, 2, True)}% ({part['share_negative']:.0%})"

    rows = []
    for k in next(iter(usual.values())):
        rows.append([f"{k} sessions"])
        for after, always in looks:
            rows[-1] += [cell(after[k]), cell(always[k])]
    head = ["sessions later"]
    for _, label in LOOKS:
        head += [f"{label}: after an alarm", "after any day"]
    return grid(head, rows)


def table_decades() -> str:
    rows = [
        [
            era if i == 0 else "",
            decade,
            num(p["years"]),
            p["alarms"],
            num(p["a_year"], 1),
            f"{p['share_out']:.0%}",
        ]
        for era, part in load("panels.json")["P4"]["by_decade"].items()
        for i, (decade, p) in enumerate(part.items())
    ]
    return grid(
        [
            "rule on",
            "decade",
            "years",
            "alarms",
            "alarms a year",
            "share of sessions out",
        ],
        rows,
    )


def table_proxies() -> str:
    rows = []
    for name, part in load("panels.json")["P4"]["inside_proxies"].items():
        on, off = part["on"], part["off"]
        rows.append(
            [
                PROXIES[name],
                num(on["years"]),
                f"{num(on['a_year'], 1)} / {num(off['a_year'], 1)}",
                f"{on['share_out']:.0%} / {off['share_out']:.0%}",
                f"{on['new_alarm_within_10']} of {on['alarms']} / {off['new_alarm_within_10']} of {off['alarms']}",
            ]
        )
    head = [
        "state",
        "years in it",
        "alarms a year, in / outside",
        "sessions out, in / outside",
        "quick new alarms, in / outside",
    ]
    return grid(head, rows)


def table_overlap() -> str:
    p8 = load("panels.json")["P8"]["states"]
    rows = [
        [
            name,
            f"{s['on_while_out']:.0%}",
            f"{s['on_while_in']:.0%}",
            f"{s['out_while_on']:.0%}",
            num(s["correlation"], 2),
        ]
        for name, s in p8.items()
    ]
    head = [
        "other sign",
        "on while the gate is out",
        "on while it is in",
        "gate out while the sign is on",
        "correlation",
    ]
    return grid(head, rows)


def day(text: str) -> str:
    at = pd.Timestamp(text)
    return f"{at.day} {at:%b %Y}"


def table_trips() -> str:
    """What the rule sold in the three trips, what the price did while it was out, and what that made or cost."""
    split = load("panels.json")["P4"]["trips_by_holding"]
    trips = [split[key] for key, _ in TRIPS.values()]
    rows = []
    for fund, _ in FUNDS:
        row = [fund]
        for t in trips:
            h = t["by_holding"][fund]
            row += [
                f"{h['weight']:.0%}",
                f"{num(h['price_change'] * 100, 1, True)}%",
                num(-h["left_on_the_table"] * 100, 2, True),
            ]
        rows.append(row)
    last = ["all seven"]
    for t in trips:
        held = t["by_holding"].values()
        last += [
            f"{sum(h['weight'] for h in held):.0%}",
            "",
            f"**{num(-sum(h['left_on_the_table'] for h in held) * 100, 2, True)}**",
        ]
    head = ["fund"]
    for t in trips:
        head += [
            f"{day(t['alarm'])} to {day(t['back'])}: weight sold",
            "price while out",
            "stepping out, points",
        ]
    return grid(head, [*rows, last])


# the failure review (failure_review.py), same trips and same returns as the two looks
ERAS = ("1963 to 1989", "1990 to 2002", "2012 to 2021")


def sandbox() -> Dict[str, dict]:
    """The five training-period runs: name -> its numbers."""
    lines = (HERE / "sandbox_log.jsonl").read_text().splitlines()
    return {line["name"]: line["numbers"] for line in map(json.loads, lines)}


def review() -> dict:
    return load("failure_review.json")


def pct(value, digits: int = 2) -> str:
    return f"{num(value * 100, digits, True)}%"


def paid(cell: dict, count: bool = True) -> str:
    """Mean payoff and how many trips paid."""
    if not cell.get("n"):
        return "none"
    return pct(cell["mean"]) + (f" ({cell['paid']} of {cell['n']})" if count else "")


def table_failed() -> str:
    """The chain link by link: the plan's pass mark and what the data gave. The fourth line is the review's and decided it."""
    saved = json.loads((HERE / "eda_results.json").read_text())
    r, checks = review(), {c["check"]: c["numbers"] for c in saved}
    old, new = (r["eras"][e]["path"]["21"] for e in (ERAS[0], ERAS[2]))
    out, look = r["while_out"], load("look_p7_2.json")
    volatility, seen = checks["pressure_volatility_rises"], checks["trace_early_enough"]
    return grid(
        ["link", "what it says", "measured as", "needed", "found", ""],
        [
            ["who", "holders who follow rules sell late", "Treasury futures of two groups, 8 weeks after an alarm, standard deviations", "−0.25 or lower", num(checks["who_slow_holders_sell"]["both, 8 weeks"], 2, True), "failed"],
            ["pressure", "volatility rises and forces more selling", "yield volatility after the alarm against before the rise", "1.15 or higher in both", f"1963 to 2002: {num(volatility['1963 to 2002, median ratio'], 2)}<br>2004 to 2025: {num(volatility['2004 to 2025, median ratio'], 2)}", "failed"],
            ["trace", "the alarm comes in time", "jumps seen; share of the jump already gone", "at least 22 of 29; at most 50%", f"{seen['seen']} of {seen['jumps']}; {seen['median share of the rise gone']:.0%}", "held"],
            ["**trace**", "**the rise then goes on**", "change of the yield over the next 21 sessions, in normal months' moves, against any day", "above any day", f"1963 to 1989: {num(old['mean'], 2, True)} against {num(old['any_day'], 2, True)}<br>**2012 to 2021: {num(new['mean'], 2, True)} against {num(new['any_day'], 2, True)}**", "held, then **failed**"],
            ["returns", "bonds earn less than cash while the rule is out", "round trips that paid, average payoff, 2012 to 2021", "average above 0", f"{out['paid']} of {out['trips']}, {pct(look['round_trips']['mean'])}", "failed"],
        ],
    )  # fmt: skip


def table_after() -> str:
    """The yield's path after an alarm at five horizons, with the standard error, beside any day of the same years."""
    eras = review()["eras"]
    rows = [
        [f"{k} sessions", *(f"{num(p['mean'], 2, True)} ± {num(p['se'], 2)} ({num(p['any_day'], 2, True)})" for p in (eras[e]["path"][str(k)] for e in ERAS))]
        for k in (5, 10, 21, 42, 63)
    ]  # fmt: skip
    return grid(["after the alarm", *ERAS], rows)


def table_eras() -> str:
    """The same rule in three stretches: what came after the alarm, and what the payoff was made of."""
    r = review()
    eras, fed, random = r["eras"], r["follow_up"]["fed"], r["follow_up"]["random_days"]
    rows = [
        ["alarms", *(str(eras[e]["alarms"]) for e in ERAS)],
        ["10-year yield over the next 21 sessions, normal months' moves (after any day)", *(f"{num(eras[e]['path']['21']['mean'], 2, True)} ({num(eras[e]['path']['21']['any_day'], 2, True)})" for e in ERAS)],
        ["the Fed followed: 3-month bill at least 0.25 points higher 63 sessions later (after any day)", *(f"{fed[e]['followed']} of {fed[e]['alarms']}, {fed[e]['share']:.0%} ({fed[e]['share_any_day']:.0%})" for e in ERAS)],
        ["10-year yield over those 63 sessions: the Fed followed / it did not, points", *(f"{num(fed[e]['ten_year_after']['followed'], 2, True)} / {num(fed[e]['ten_year_after']['not'], 2, True)}" for e in ERAS)],
        ["payoff of a trip when the Fed followed", *(paid(fed[e]["payoff"]["followed"]) for e in ERAS)],
        ["payoff when it did not", *(paid(fed[e]["payoff"]["not"]) for e in ERAS)],
        ["**payoff of all trips**", *(f"**{pct(random[e]['payoff'])}**" for e in ERAS)],
        ["of it: the same number of days out, at random dates", *(pct(random[e]["random_days"]) for e in ERAS)],
        ["of it: the timing of the alarm (t)", *(f"{pct(random[e]['timing'])} ({num(random[e]['timing_t'], 1)})" for e in ERAS)],
        ["at the alarm: inflation / 3-month bill / 10-year above the bill, %", *(" / ".join(num(fed[e]["at_the_alarm"][k], 1) for k in ("inflation", "bill", "curve")) for e in ERAS)],
    ]  # fmt: skip
    return grid(["", *ERAS], rows)


def table_groups() -> str:
    """The 27 trips in three groups: those that paid, those that lost, and the three that touch a known stretch."""
    g = review()["winners_and_losers"]
    names = {"paid": "paid", "lost": "lost", "in a known stretch": "touch a stretch that gave the idea"}  # fmt: skip
    rows = [
        ["trips", *(str(g[k]["n"]) for k in names)],
        ["mean payoff, all days counted, % of the book", *(num(g[k]["payoff"] * 100, 2, True) for k in names)],
        ["sessions out", *(num(g[k]["sessions"], 0) for k in names)],
        ["the real yield rose on by, points", *(num(g[k]["further_points"], 2, True) for k in names)],
        ["sessions from the alarm to its top", *(num(g[k]["top_after"], 0) for k in names)],
        ["real yield when the rule went back in, against the alarm, points", *(num(g[k]["change_points"], 2, True) for k in names)],
        ["10-year yield, the same", *(num(g[k]["nominal_change"], 2, True) for k in names)],
    ]  # fmt: skip
    return grid(["medians, but for the first two lines", *names.values()], rows)


def table_each() -> str:
    """All 27 trips, one line each."""
    t = pd.read_csv(DATA / "failure_trips_new.csv", parse_dates=["alarm", "back"])
    rows = []
    for r in t.itertuples():
        part = [
            num(100 * sum(getattr(r, f"{f}_with_known") for f in names), 2, True)
            for names in (("SHY", "IEF", "TLT"), ("TIP",), ("LQD", "HYG", "EMB"))
        ]
        full = num(r.payoff_with_known * 100, 2, True)
        known = pd.isna(r.payoff) or abs(r.payoff - r.payoff_with_known) > 1e-6
        rows.append(
            [
                day(r.alarm) + (" *" if known else ""),
                str(r.sessions),
                num(r.real_rise_before, 2, True),
                num(r.nominal_rise_before, 2, True),
                num(r.further, 2, True),
                num(r.change, 2, True),
                num(r.nominal_change, 2, True),
                num(r.bill_after, 2, True),
                f"**{full}**" if r.payoff_with_known > 0 else full,
                *part,
            ]
        )
    head = ["alarm", "sessions out", "real yield, month before", "10-year yield, month before", "real yield rose on by", "real yield at the return", "10-year yield at the return", "3-month bill, 63 sessions later", "payoff", "Treasuries", "TIPS", "credit"]  # fmt: skip
    return grid(head, rows)


STATES = {
    "inflation_up": "inflation higher than a year earlier",
    "short_rate_up": "3-month bill up 0.25 points or more in 63 sessions",
    "thin_premium": "10-year less than 1 point above the bill (flat curve)",
    "new_high": "yield at its highest in a year",
    "sudden": "half of the month's rise or more in its last week",
    "high_inflation": "inflation above 4% (added)",
    "fed_behind": "inflation above 4% and above the bill (added)",
}
#: these are known for some of the years only
LATE_STATES = {
    "nominal_too": "the rule on the ordinary 10-year yield is out too",
    "breakeven_down": "expected inflation (breakeven) fell over the month",
    "stocks_down": "SPY fell over the month",
    "led_by_2y": "2-year yield up at least as much as the 10-year over the month (from 1977)",
    "fed_buying": "the Fed was buying bonds",
}


def table_states() -> str:
    """Payoffs with each state on and off at the alarm, by era: every split tried, in the order it was tried."""
    r = review()
    by = r["follow_up"]["by_era"]
    told = {e: r["follow_up"]["fed"][e]["told_by"] for e in ERAS}
    rows = []
    for key, label in {**STATES, **LATE_STATES}.items():
        halves = [f"{paid(by[key][e]['on'])} / {paid(by[key][e]['off'])}" if e in by[key] else "" for e in ERAS]  # fmt: skip
        fed = told[ERAS[0]].get(key)
        followed = " / ".join(f"{fed[w][0]} of {fed[w][1]}" for w in ("on", "off")) if fed else ""  # fmt: skip
        rows.append([label, *halves, followed])
    return grid(
        ["at the alarm: on / off", *(f"payoff, {e}" for e in ERAS), "the Fed followed, 1963 to 1989"], rows
    )  # fmt: skip


def table_holdings() -> str:
    """What the rule sold fund by fund: how much it has to do with yields, and what holding it paid."""
    r = review()
    slope, own = r["new_causes"]["funds"], r["funds"]
    point = {f: v["weight"] * v["per_point_of_real_yield"] for f, v in slope.items()}
    all_of_it = sum(point.values())
    rows = [
        [
            fund,
            f"{own[fund]['weight_at_alarm']:.0%}",
            num(slope[fund]["per_point_of_real_yield"], 1, True),
            f"{point[fund] / all_of_it:.0%}".replace("-", "−"),
            num(own[fund]["premium_a_year"] * 100, 1, True),
            paid(own[fund]["payoff_of_the_fund"]),
            f"{own[fund]['share_of_the_loss']:.0%}",
        ]
        for fund, _ in FUNDS
    ]
    old = pd.read_csv(DATA / "failure_trips_old.csv", parse_dates=["alarm"])
    for era, pick in ((ERAS[0], old.alarm < "1990"), (ERAS[1], old.alarm >= "1990")):
        pay = old.payoff_one_bond[pick]
        held = r["old_held_a_year"][era]["one_bond"]
        rows.append([f"10-year Treasury, {era}", "", "", "", num(held * 100, 1, True), f"{pct(pay.mean())} ({int((pay > 0).sum())} of {len(pay)})", ""])  # fmt: skip
    return grid(
        ["fund", "share of the book at the alarm", "% for +1 point of real yield", "share of the bonds' yield risk", "over cash, % a year", "stepping out of it paid", "share of the loss"], rows
    )  # fmt: skip


def table_scope() -> str:
    """The same 26 alarms with another choice of what is sold and of what is done."""
    r = review()["scope"]
    rows = []
    for name, label in (
        ("all bonds", "**all seven bond funds (the rule as recorded)**"),
        ("Treasuries", "only Treasuries (SHY, IEF, TLT)"),
        ("TIPS", "only TIPS (TIP)"),
        ("credit", "only credit (LQD, HYG, EMB)"),
    ):
        s = r["what"][name]
        rows.append(
            [label, f"{s['weight_at_alarm']:.0%}", paid(s["payoff"]), paid(s["without_2020"], False), pct(s["after_1x"]["mean"]), pct(s["after_3x"]["mean"]), paid(s["at_10_vol"], False), f"{num(s['sharpe_held'], 2)} / {num(s['sharpe_with_rule'], 2)}"]
        )  # fmt: skip
    for name, label in (
        ("half to cash", "all seven, sell only half"),
        ("keep them, short IEF against them", "keep all seven, sell IEF short against them"),
    ):  # fmt: skip
        s = r["how"][name]
        rows.append([label, f"{s['traded']:.0%}", paid(s["payoff"]), paid(s["without_2020"], False), "", pct(s["after_3x"]["mean"]), "", ""])  # fmt: skip
    w = sandbox()["whole_book"]
    rows.append(["the whole book, stocks and commodities too (sandbox)", f"{w['share_traded']:.0%}", paid(w["payoff"]), paid(w["without_march_2020"], False), pct(w["after_1x"]["mean"]), pct(w["after_3x"]["mean"]), paid(w["at_10_vol"], False), f"{num(w['sharpe_held'], 2)} / {num(w['sharpe_with_rule'], 2)}"])  # fmt: skip
    return grid(["what the rule acts on", "share of the book traded", "payoff a trip (paid)", "without March 2020", "after 1x cost", "after 3x cost", "at 10% volatility", "Sharpe held / with the rule"], rows)  # fmt: skip


#: the sandbox runs that change the rule and not what it sells
CHANGED = (
    ("nominal_yield", "the ordinary 10-year yield as the signal"),
    ("window_10", "a window of 10 sessions, not 21"),
    ("window_42", "a window of 42 sessions, not 21"),
    ("back_after_21", "back in after 21 sessions, whatever the yield does"),
)


def table_tried() -> str:
    """The recorded rule beside the sandbox runs with another signal, window or way back in."""
    r = review()["scope"]["what"]["all bonds"]
    old = {
        **r,
        "without_march_2020": r["without_2020"],
        "sessions_out": float(pd.read_csv(DATA / "failure_trips_new.csv").query("payoff == payoff").sessions.median()),
    }  # fmt: skip
    runs = sandbox()
    rows = [
        [label, num(n["sessions_out"], 0), paid(n["payoff"]), paid(n["without_march_2020"], False), pct(n["after_3x"]["mean"]), f"{pct(n['at_10_vol']['mean'])} ({num(n['at_10_vol']['t'])})", f"{num(n['sharpe_held'], 2)} / {num(n['sharpe_with_rule'], 2)}"]
        for label, n in (("**the rule as recorded**", old), *((label, runs[name]) for name, label in CHANGED))
    ]  # fmt: skip
    return grid(["what is changed", "sessions out", "payoff a trip (paid)", "without March 2020", "after 3x cost", "at 10% volatility (t)", "Sharpe held / with the rule"], rows)  # fmt: skip


def table_jumps() -> str:
    """The review's dated jumps to 2021, split by what the plain book held."""
    r = review()["jumps_by_part"]
    parts = ("stocks", "commodities", "Treasuries", "TIPS", "credit")
    rows = [
        [f"{day(j['low'])} to {day(j['high'])}", num(j["points"], 2, True), *(num(j[p], 2, True) for p in parts), num(j["book_net"], 1, True)]
        for j in r["jumps"]
    ]  # fmt: skip
    rows.append(["**average**", "", *(f"**{num(r['mean'][p], 2, True)}**" for p in parts), ""])  # fmt: skip
    rows.append(["jumps with a loss", "", *(f"{r['lost'][p]} of {r['n']}" for p in parts), ""])  # fmt: skip
    return grid(["jump of the real yield, dated afterwards", "points", *parts, "whole book, after cost"], rows)  # fmt: skip


def table_scale(scale: str) -> str:
    perf = json.loads((REVIEW / "data/results.json").read_text())["performance"][scale]
    part = [perf[key] for key, *_ in BOOKS]
    rows = [
        ["return over cash times", *(num(p["k"], 2) for p in part)],
        ["volatility", *(num(p["vol"]) + "%" for p in part)],
        ["return over cash, a year", *(num(p["excess"], 2) + "%" for p in part)],
        ["deepest fall", *(num(p["max_drawdown"]) + "%" for p in part)],
        [
            "return over cash / deepest fall",
            *(num(p["calmar_excess"], 2) for p in part),
        ],
    ]
    if scale == "vol_10":
        rows.insert(2, ["Sharpe", *(num(p["sharpe"], 2) for p in part)])
    return grid(["", *(label for _, label, _ in BOOKS)], rows)


TABLES: Dict[str, Callable[[], str]] = {
    "looks": table_looks,
    "split": table_split,
    "path": table_path,
    "decades": table_decades,
    "proxies": table_proxies,
    "overlap": table_overlap,
    "trips": table_trips,
    "failed": table_failed,
    "after": table_after,
    "eras": table_eras,
    "groups": table_groups,
    "each": table_each,
    "states": table_states,
    "holdings": table_holdings,
    "scope": table_scope,
    "tried": table_tried,
    "jumps": table_jumps,
    "vol_10": lambda: table_scale("vol_10"),
    "maxdd_10": lambda: table_scale("maxdd_10"),
}


def fill(text: str, tables: Dict[str, Callable[[], str]] = TABLES) -> str:
    for key, make in tables.items():
        spot = re.compile(rf"(<!-- table:{key} -->\n).*?(<!-- /table -->)", re.S)
        if not spot.search(text):
            raise ValueError(f"the text has no place for table {key}")
        table = make()
        text = spot.sub(lambda m: f"{m[1]}\n{table}\n\n{m[2]}", text)
    return text


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------


def base_layout(height: int, **more) -> dict:
    return {
        "template": "none",
        "height": height,
        "font": FONT,
        "hoverlabel": {"namelength": -1},
        "legend": {
            "orientation": "h",
            "x": 0,
            "y": 1.0,
            "yanchor": "bottom",
            "font": {"size": 12},
        },
        "margin": {"l": 62, "r": 16, "t": 44, "b": 48},
        **more,
    }


def spells(out: pd.Series) -> List[tuple]:
    """(alarm, first day back in) of each out spell; the last day drawn if it is still open."""
    on = out.eq(1)
    start = out.index[on & ~on.shift(1, fill_value=False)]
    back = out.index[~on & on.shift(1, fill_value=False)]
    return [
        (a, back[back > a][0] if (back > a).any() else out.index[-1]) for a in start
    ]


def chart_alarms(name: str, label: str, windows: Dict[str, tuple]) -> go.Figure:
    """The yield with the out spells shaded, and under it the rise that sets them off against the normal move.

    One slot per calendar day. Over all years a day is narrower than a dot, so the lines are joined over closed days;
    the page's buttons (``layout.meta.stops``) jump to dated stretches, one dot per trading day, closed days blank.
    """
    t = pd.read_csv(DATA / f"daily_{name}.csv.gz", index_col=0, parse_dates=True)
    full = t.reindex(pd.date_range(t.index[0], t.index[-1], freq="D"))
    days = [f"{d:%Y-%m-%d}" for d in full.index]
    lines = (
        (1, "yield", label, dict(color=BLACK, width=1.4), "%{y:.2f}"),
        (2, "rise", "rise over 21 sessions", dict(color=BLUE, width=1.3), "%{y:+.2f}"),
        (
            2,
            "normal_move",
            "normal month's move",
            dict(color=ORANGE, width=1.6, dash="dot"),
            "%{y:.2f}",
        ),
    )
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        row_heights=[0.58, 0.42],
        vertical_spacing=0.06,
    )
    for row, column, title, line, hover in lines:
        values = [None if pd.isna(v) else round(float(v), 3) for v in full[column]]
        fig.add_trace(
            go.Scatter(
                x=days, y=values, name=title, mode="lines", connectgaps=True, line=line, marker=dict(size=4, color=line["color"]), hovertemplate=hover,
            ),
            row=row, col=1,
        )  # fmt: skip
    for a, b in spells(t.out):
        fig.add_vrect(
            x0=f"{a:%Y-%m-%d}",
            x1=f"{b:%Y-%m-%d}",
            fillcolor=ORANGE,
            opacity=0.16,
            line_width=0,
            layer="below",
        )

    def view(a, b) -> dict:
        part = t.loc[a:b]
        edges = (
            (part["yield"].min(), part["yield"].max()),
            (min(part.rise.min(), 0), max(part.rise.max(), part.normal_move.max())),
        )
        pads = [
            [low - 0.06 * (high - low), high + 0.06 * (high - low)]
            for low, high in edges
        ]
        span = [f"{part.index[0]:%Y-%m-%d}", f"{part.index[-1]:%Y-%m-%d}"]
        return {
            "xaxis.range": span,
            "xaxis2.range": span,
            "yaxis.range": pads[0],
            "yaxis2.range": pads[1],
        }

    far = {"connectgaps": True, "mode": "lines"}
    near = {"connectgaps": False, "mode": ["lines+markers", "lines+markers", "lines"]}
    everything = view(t.index[0], t.index[-1])
    years, months = (
        {"xaxis2.dtick": d, "xaxis2.tickformat": f}
        for d, f in ((None, ""), ("M1", "%-d %b"))
    )
    stops = [["all years", far, {**everything, **years}]]
    stops += [[k, near, {**view(a, b), **months}] for k, (a, b) in windows.items()]
    fig.update_layout(base_layout(500, hovermode="x unified"), meta={"stops": stops})
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    fig.update_yaxes(title="%", range=everything["yaxis.range"], row=1)
    fig.update_yaxes(
        title="points",
        zeroline=True,
        zerolinecolor="#6b7280",
        range=everything["yaxis2.range"],
        row=2,
    )
    fig.update_xaxes(showgrid=False, linecolor="#9ca3af", hoverformat="%a %-d %b %Y")
    return fig


def chart_trips() -> go.Figure:
    """One bar per round trip: what stepping out gained or lost."""
    old, new = (
        pd.read_csv(
            DATA / f"round_trips_{key}.csv", parse_dates=["alarm", "back"]
        ).dropna(subset=["payoff"])
        for key, _ in LOOKS
    )
    paid = [f"{int((t.payoff > 0).sum())} of {len(t)} paid" for t in (old, new)]
    fig = make_subplots(
        rows=2, cols=1, vertical_spacing=0.2,
        subplot_titles=(f"10-year Treasury at 10% volatility<br>% of the position, {paid[0]}", f"The plain book's bond funds<br>% of the book, {paid[1]}"),
    )  # fmt: skip
    for row, (t, width) in enumerate(((old, 70), (new, 20)), 1):
        text = [
            f"out {a:%-d %b %Y} to {'the end' if pd.isna(b) else format(b, '%-d %b %Y')}, {n} sessions"
            for a, b, n in zip(t.alarm, t.back, t.sessions)
        ]
        fig.add_trace(
            go.Bar(
                x=[f"{d:%Y-%m-%d}" for d in t.alarm], y=(t.payoff * 100).round(2), text=text, textposition="none", width=width * 864e5,
                marker=dict(color=[BLUE if v > 0 else ORANGE for v in t.payoff]), showlegend=False,
                hovertemplate="%{text}<br>stepping out paid %{y:+.2f}%<extra></extra>",
            ),
            row=row, col=1,
        )  # fmt: skip
    fig.update_layout(base_layout(560, margin={"l": 62, "r": 16, "t": 52, "b": 40}))
    fig.update_yaxes(gridcolor=GRID, zerolinecolor="#6b7280", ticksuffix="%")
    fig.update_xaxes(showgrid=False)
    for note in fig.layout.annotations:
        note.update(font=dict(size=12, color=INK), x=0, xanchor="left", align="left")
    return fig


ERA_COLORS = dict(zip(ERAS, (BLUE, GREEN, ORANGE)))
#: the words of the charts that the owner's page (in Chinese) shares with eda.md
WORDS = {
    "en": {
        "eras": dict(zip(ERAS, ERAS)),
        "alarm": "after an alarm",
        "any": "after any day",
        "path_x": "trading sessions after the alarm",
        "path_y": "change of the 10-year yield,<br>in normal months' moves",
        "fed_x": "3-month bill 63 sessions later, points",
        "fed_y": "payoff of stepping out,<br>at 10% volatility",
        "fed_tip": "alarm {alarm}<br>3-month bill %{{x:+.2f}} points<br>stepping out paid %{{y:+.1f}}%",
        "fed_title": "{era}<br>Fed: {n} of {of}",
        "follow": "+0.25",
        "mean": "mean {}",
        "date": "%-d %b %Y",
        "choices": (
            "the rule: all seven bond funds",
            "only Treasuries",
            "only TIPS",
            "only credit",
            "the whole book",
            "signal: the ordinary yield",
            "window: 10 sessions",
            "window: 42 sessions",
            "back after 21 sessions",
        ),
        "choices_x": "average payoff of a trip at 10% volatility",
        "choices_tip": "{label}<br>average %{{x:+.2f}}%<br>two standard errors either way: {low} to {high}",
    },
    "zh": {
        "eras": dict(zip(ERAS, ("1963–1989 年", "1990–2002 年", "2012–2021 年"))),
        "alarm": "报警之后",
        "any": "任意一天之后",
        "path_x": "报警后第几个交易日",
        "path_y": "10 年期利率的变化<br>（1 = 平常一个月的波动）",
        "fed_x": "国库券利率后来变了多少（百分点）",
        "fed_y": "退出一次的盈亏<br>（波动调到 10%）",
        "fed_tip": "{alarm} 报警<br>短端利率 %{{x:+.2f}} 个百分点<br>退出这一次 %{{y:+.1f}}%",
        "fed_title": "{era}<br>跟了 {n}/{of}",
        "follow": "+0.25",
        "mean": "平均 {}",
        "date": "%Y-%m-%d",
        "choices": (
            "原规则：七只债券基金",
            "只卖国债",
            "只卖通胀债",
            "只卖信用债",
            "整本底仓都卖",
            "信号换成名义利率",
            "窗口 10 个交易日",
            "窗口 42 个交易日",
            "固定 21 个交易日后买回",
        ),
        "choices_x": "退出一次的平均盈亏（波动调到 10%）",
        "choices_tip": "{label}<br>平均 %{{x:+.2f}}%<br>左右各两个标准误：{low} 到 {high}",
    },
}


def chart_path(lang: str = "en") -> go.Figure:
    """Did the rise go on? The average yield path after an alarm in three stretches; dotted, after any day."""
    say, eras = WORDS[lang], review()["eras"]
    fig = go.Figure()
    for word, dash in ((say["alarm"], "solid"), (say["any"], "dot")):
        # two entries for the legend; the stretches are named at the line ends
        fig.add_trace(
            go.Scatter(x=[None], y=[None], name=word, mode="lines", line=dict(color=INK, width=2, dash=dash))
        )  # fmt: skip
    for era, color in ERA_COLORS.items():
        path, name = eras[era]["mean_path"], say["eras"][era]
        any_day = {0: 0.0, **{int(k): v["any_day"] for k, v in eras[era]["path"].items()}}  # fmt: skip
        for word, line, style in (
            (say["alarm"], dict(enumerate(path)), dict(width=2.4)),
            (say["any"], any_day, dict(width=1.2, dash="dot")),
        ):
            fig.add_trace(
                go.Scatter(
                    x=list(line), y=[round(v, 3) for v in line.values()], name=f"{name}, {word}" if lang == "en" else f"{name}{word}",
                    mode="lines", line=dict(color=color, **style), showlegend=False, hovertemplate="%{y:+.2f}",
                )
            )  # fmt: skip
        fig.add_annotation(
            x=len(path) - 1, y=path[-1], text=f" {name}", showarrow=False, xanchor="left", font=dict(size=12, color=INK),
        )  # fmt: skip
    ticks = (-0.5, 0, 0.5)
    fig.update_layout(
        base_layout(
            400,
            hovermode="x unified",
            xaxis=dict(title=say["path_x"], showgrid=False, zeroline=False, tickvals=[0, 5, 10, 21, 42, 63], range=[0, 63]),
            yaxis=dict(
                title=say["path_y"], gridcolor=GRID, zerolinecolor="#6b7280", tickvals=ticks, ticktext=[num(v, 1, True) if v else "0" for v in ticks],
            ),
            margin={"l": 74, "r": 112, "t": 44, "b": 48},
        )
    )  # fmt: skip
    return fig


def chart_fed(lang: str = "en") -> go.Figure:
    """One dot per alarm: what the short rate did next against what stepping out paid. The same axes in all panels; the
    short lines are the means on either side of +0.25 points."""
    say, fed = WORDS[lang], review()["follow_up"]["fed"]
    old = pd.read_csv(DATA / "failure_trips_old.csv", parse_dates=["alarm"])
    new = pd.read_csv(DATA / "failure_trips_new.csv", parse_dates=["alarm"])
    new = new[new.payoff.notna()].assign(payoff=lambda t: t.payoff_10_vol)
    groups = (old[old.alarm < "1990"], old[old.alarm >= "1990"], new)
    fig = make_subplots(
        rows=1, cols=3, shared_yaxes=True, horizontal_spacing=0.03,
        subplot_titles=[say["fed_title"].format(era=say["eras"][e], n=fed[e]["followed"], of=fed[e]["alarms"]) for e in ERAS],
    )  # fmt: skip
    edges = [min(g.bill_after.min() for g in groups) - 0.3, max(g.bill_after.max() for g in groups) + 0.3]  # fmt: skip
    for col, (era, t) in enumerate(zip(ERAS, groups), 1):
        t = t.dropna(subset=["bill_after"])
        fig.add_trace(
            go.Scatter(
                x=t.bill_after.round(2), y=(t.payoff * 100).round(2), mode="markers", showlegend=False,
                marker=dict(color=ERA_COLORS[era], size=8, opacity=0.7, line=dict(color="#ffffff", width=1)),
                hovertemplate=[say["fed_tip"].format(alarm=format(d, say["date"])) + "<extra></extra>" for d in t.alarm],
            ),
            row=1, col=col,
        )  # fmt: skip
        fig.add_vline(x=0.25, line=dict(color="#6b7280", dash="dot", width=1), row=1, col=col)  # fmt: skip
        for side, (x0, x1), anchor in (
            ("not", (edges[0], 0.25), "left"),
            ("followed", (0.25, edges[1]), "right"),
        ):
            mean = fed[era]["payoff"][side]["mean"] * 100
            both = [cell["mean"] * 100 for cell in fed[era]["payoff"].values()]
            # two lines close together: the label of the higher one above it, of the lower one below
            above = anchor == "left" if max(both) - min(both) > 2 else mean == max(both)
            fig.add_shape(type="line", x0=x0, x1=x1, y0=mean, y1=mean, line=dict(color=INK, width=1.4), row=1, col=col)  # fmt: skip
            fig.add_annotation(
                x=x0 if anchor == "left" else x1, y=mean, text=say["mean"].format(num(mean, 1, True) + "%"), showarrow=False,
                xanchor=anchor, yanchor="bottom" if above else "top", font=dict(size=11, color=INK),
                bgcolor="rgba(255,255,255,0.8)", borderpad=0, row=1, col=col,
            )  # fmt: skip
    fig.add_annotation(
        x=0.25, y=1, xref="x", yref="y domain", text=f" {say['follow']}", showarrow=False, xanchor="left", yanchor="top",
        font=dict(size=10, color="#6b7280"),
    )  # fmt: skip
    fig.update_layout(base_layout(430, margin={"l": 74, "r": 16, "t": 56, "b": 56}))
    ticks = list(range(-4, 4))
    fig.update_yaxes(gridcolor=GRID, zerolinecolor="#6b7280", ticksuffix="%")
    fig.update_yaxes(title=say["fed_y"], row=1, col=1)
    fig.update_xaxes(
        showgrid=False, zeroline=False, range=edges, tickvals=ticks, ticktext=[num(v, 0, True) if v else "0" for v in ticks],
    )  # fmt: skip
    fig.update_xaxes(title=say["fed_x"], row=1, col=2)
    for note in fig.layout.annotations[:3]:
        note.update(font=dict(size=12, color=INK))
    return fig


def chart_choices(lang: str = "en") -> go.Figure:
    """Would another choice have paid? One dot per choice, all at 10% volatility, with two standard errors either way."""
    say, what, runs = WORDS[lang], review()["scope"]["what"], sandbox()
    tests = [what[k]["at_10_vol"] for k in ("all bonds", "Treasuries", "TIPS", "credit")]  # fmt: skip
    tests += [runs[k]["at_10_vol"] for k in ("whole_book", *(name for name, _ in CHANGED))]  # fmt: skip
    mean = [t["mean"] * 100 for t in tests]
    width = [abs(2 * m / t["t"]) for m, t in zip(mean, tests)]
    labels = list(say["choices"])
    tips = [
        say["choices_tip"].format(label=label, low=num(m - w, 1, True) + "%", high=num(m + w, 1, True) + "%") + "<extra></extra>"
        for label, m, w in zip(labels, mean, width)
    ]  # fmt: skip
    fig = go.Figure(
        go.Scatter(
            x=[round(m, 2) for m in mean], y=labels, mode="markers", showlegend=False, hovertemplate=tips,
            marker=dict(size=11, color=[BLACK] + [BLUE] * (len(labels) - 1)),
            error_x=dict(type="data", array=[round(w, 2) for w in width], color="#9ca3af", thickness=1.6, width=0),
        )
    )  # fmt: skip
    for label, m in zip(labels, mean):
        fig.add_annotation(x=m, y=label, text=num(m, 2, True) + "%", showarrow=False, yshift=13, font=dict(size=11, color=INK))  # fmt: skip
    fig.add_vline(x=0, line=dict(color="#6b7280", width=1.2))
    for y in (3.5, 4.5):
        fig.add_hline(y=y, line=dict(color=GRID, width=1))
    ticks = [-3, -2, -1, 0, 1]
    fig.update_layout(base_layout(430, margin={"l": 190, "r": 20, "t": 16, "b": 48}))
    fig.update_yaxes(autorange="reversed", showgrid=False, zeroline=False, automargin=False)  # fmt: skip
    fig.update_xaxes(title=say["choices_x"], gridcolor=GRID, zeroline=False, tickvals=ticks, ticktext=["0" if v == 0 else num(v, 0, True) + "%" for v in ticks])  # fmt: skip
    return fig


def chart_positions() -> go.Figure:
    """Net futures positions from eight weeks before an alarm to thirteen weeks after, beside any other week."""
    path = load("panels.json")["P4"]["futures_positions_around_an_alarm"]
    fig = go.Figure()
    for name, color in (
        ("asset managers", BLUE),
        ("leveraged funds", ORANGE),
        ("both", BLACK),
    ):
        weeks = [int(k) for k in path[name]]
        for what, dash, width in (
            ("after an alarm", "solid", 2.2),
            ("any week", "dot", 1.2),
        ):
            label = name if what == "after an alarm" else f"{name}, any week"
            fig.add_trace(
                go.Scatter(
                    x=weeks, y=[path[name][str(k)][what] for k in weeks], name=label, mode="lines+markers" if dash == "solid" else "lines",
                    line=dict(color=color, width=width, dash=dash), marker=dict(size=6), hovertemplate="%{y:+.2f}",
                )
            )  # fmt: skip
    fig.add_vline(x=0, line=dict(color="#6b7280", dash="dot", width=1))
    fig.update_layout(
        base_layout(
            400,
            hovermode="x unified",
            xaxis=dict(
                title="weeks from the last report before the alarm",
                showgrid=False,
                zeroline=False,
                dtick=2,
            ),
            yaxis=dict(
                title="net long, standard deviations",
                gridcolor=GRID,
                zerolinecolor="#6b7280",
            ),
            margin={"l": 62, "r": 16, "t": 70, "b": 48},
        )
    )
    return fig


def chart_growth(scale: str) -> go.Figure:
    """Growth of 1 (log scale) with the fall from the last high under it: the review's saved curves."""
    curve = pd.read_csv(
        REVIEW / f"data/curves_{scale}.csv", index_col=0, parse_dates=True
    )
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        row_heights=[0.62, 0.38],
        vertical_spacing=0.05,
    )
    days = [f"{d:%Y-%m-%d}" for d in curve.index]
    for key, label, color in BOOKS:
        value = curve[key]
        under = (value / value.cummax().clip(lower=1.0) - 1) * 100
        kind = dict(
            x=days,
            mode="lines",
            line=dict(color=color, width=1.6),
            legendgroup=key,
            name=label,
        )
        fig.add_trace(
            go.Scatter(y=value.round(3), hovertemplate="%{y:.2f}", **kind), row=1, col=1
        )
        fig.add_trace(
            go.Scatter(
                y=under.round(2), showlegend=False, hovertemplate="%{y:.1f}%", **kind
            ),
            row=2,
            col=1,
        )
    fig.update_layout(base_layout(520, hovermode="x unified"))
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    fig.update_xaxes(showgrid=False, linecolor="#9ca3af", hoverformat="%-d %b %Y")
    ticks = [
        v for v in (0.7, 0.8, 1, 1.25, 1.5, 2, 2.5, 3, 4) if v > curve.min().min() * 0.9
    ]
    fig.update_yaxes(
        title="growth of 1, log scale",
        type="log",
        tickvals=ticks,
        ticktext=[f"{v:g}" for v in ticks],
        row=1,
    )
    fig.update_yaxes(title="below the last high, %", ticksuffix="%", row=2, col=1)
    for row in (1, 2):
        fig.add_vline(
            x="2021-12-31",
            line=dict(color="#6b7280", dash="dot", width=1),
            row=row,
            col=1,
        )
    fig.add_annotation(
        x="2021-12-31", y=1, yref="y domain", text="the second look ends", showarrow=False, xanchor="right", yanchor="top",
        font=dict(size=10, color="#6b7280"),
    )  # fmt: skip
    return fig


def trip_groups() -> Dict[str, dict]:
    """The trips of ``TRIPS`` day by day in the owner's episode format: one slot per calendar day, one dot per trading
    day, closed days blank and the line broken there. ``page.js`` zooms the charts of one trip together.
    """
    from alpha_research.backtests.reporting.event_study.book import Window
    from alpha_research.backtests.reporting.event_study.panels import (
        Line,
        Mark,
        Panel,
        Phase,
        Study,
    )
    from alpha_research.backtests.reporting.event_study.render import figure

    split = load("panels.json")["P4"]["trips_by_holding"]
    groups = {}
    for name, (key, marks) in TRIPS.items():
        t = pd.read_csv(DATA / f"trip_{key}.csv.gz", index_col=0, parse_dates=True)
        alarm, back = (pd.Timestamp(split[key][k]) for k in ("alarm", "back"))
        window = Window(pd.date_range(t.index[0], t.index[-1], freq="D"), t.index)
        study = Study(
            None,
            window,
            (),
            [Phase(alarm, back, "red")],
            [Mark(pd.Timestamp(d), label) for d, label in marks],
        )
        panels = [
            Panel(
                "10-year real yield",
                "%, linear scale",
                [Line("real yield", window.joined(t["real_yield"]), BLACK)],
                2,
            ),
            Panel(
                "What the rule sold: fund prices, dividends reinvested",
                f"level, {day(alarm)} = 100, linear scale",
                [
                    Line(fund, window.joined(t[f"price.{fund}"]), color)
                    for fund, color in FUNDS
                ],
            ),
        ]
        drawn = []
        for panel in panels:
            chart = json.loads(figure(panel, study).to_json())
            chart["layout"].pop("template", None)
            values = [v for line in panel.lines for v in line.values.dropna()]
            low, high = min(values), max(values)  # room above the lines for the marks
            pad = (high - low) * 0.05
            chart["layout"]["yaxis"]["range"] = [low - pad, high + 3 * pad]
            drawn.append(chart)
        closed = set(window.closed)
        groups[name] = {
            "titles": [panel.title for panel in panels],
            "note": f"{len(window.calendar)} calendar days, {len(window.sessions)} trading days, one dot each; closed "
            "days are blank and break the line. Shaded: the rule is out of bonds, from the close of "
            f"{day(alarm)} to the close of {day(back)}.",
            "days": [
                [f"{d:%Y-%m-%d}", label, int(d in closed), d.weekday()]
                for d, label in zip(window.calendar, window.labels())
            ],
            "figures": drawn,
        }
    return groups


CHARTS: Dict[str, Callable[[], go.Figure]] = {
    "trips": chart_trips,
    "path": chart_path,
    "fed": chart_fed,
    "choices": chart_choices,
    "positions": chart_positions,
    "alarms_real": lambda: chart_alarms(
        "real",
        "10-year real yield",
        {
            "2013": ("2013-03-01", "2013-12-31"),
            "2016": ("2016-07-01", "2017-03-31"),
            "2018": ("2017-11-01", "2018-06-30"),
            "2021": ("2020-12-01", "2021-07-31"),
            "2022": ("2021-12-01", "2022-12-30"),
            "2023": ("2023-06-01", "2023-12-29"),
        },
    ),
    "alarms_old": lambda: chart_alarms(
        "old",
        "10-year yield",
        {
            "1969-70": ("1969-01-01", "1970-12-31"),
            "1973-75": ("1973-01-01", "1975-12-31"),
            "1979-82": ("1979-06-01", "1982-12-31"),
            "1987": ("1987-01-01", "1987-12-31"),
            "1994": ("1993-09-01", "1995-03-31"),
        },
    ),
    "growth_vol10": lambda: chart_growth("vol_10"),
    "growth_maxdd10": lambda: chart_growth("maxdd_10"),
}


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------


#: the year buttons under a chart that has ``layout.meta.stops``: [label, what the lines look like, what is in view]
BUTTONS = """
for (const b of document.querySelectorAll('.stops button')) b.addEventListener('click', async () => {
  const el = b.closest('figure').querySelector('.plot');
  if (!el.dataset.drawn) return;
  const [, lines, view] = structuredClone(el.layout.meta.stops[b.dataset.n]);
  await Plotly.update(el, lines, view);
  for (const other of b.parentNode.children) other.setAttribute('aria-pressed', other === b);
});
"""
STYLE = """
.stops{display:flex;flex-wrap:wrap;gap:6px;padding:2px 4px 6px}
.stops button{font:inherit;font-size:12px;padding:6px 11px;border:1px solid #d1d5db;border-radius:6px;background:#fff;color:#111827;cursor:pointer}
.stops button[aria-pressed=true]{background:#e5effa;border-color:#0b61a4}
.trip h4{font-size:14px;margin:16px 0 2px}.trip .note{font-size:13px;color:#4b5563;margin:2px 0 8px}
.trip figure{margin:0;padding:6px}
"""


def packed(text: str) -> str:
    return base64.b64encode(gzip.compress(text.encode(), 9, mtime=0)).decode()


def _formula(latex: str) -> str:
    svg = render_math(html.unescape(latex).strip())
    size = {
        k: float(re.search(rf'{k}="([\d.]+)pt"', svg)[1]) for k in ("width", "height")
    }
    svg = re.sub(
        r'(width|height)="[\d.]+pt"',
        lambda m: f'{m[1]}="{size[m[1]] * 0.86:.1f}"',
        svg,
        count=2,
    )
    return f'<span class="formula" role="img" aria-label="{html.escape(latex, quote=True)}">{svg}</span>'


def plain(fig: go.Figure) -> dict:
    """A figure as Plotly's own JSON, without the template."""
    chart = json.loads(fig.to_json())
    chart["layout"].pop("template", None)
    return chart


# (symbol, how to read it, plain meaning, unit, an example from this study)
NOTATION = [
    (r"y_t", "y t", "第 t 天看到的 10 年期实际利率（前一天晚上公布的值）", "%", "—"),
    (r"\sigma_t", "sigma t", "实际利率过去 252 天里每天变化的标准差", "百分点", "—"),
    (
        r"\sigma \sqrt{21}",
        "sigma 根号 21",
        "一个月里正常的波动幅度；涨过它就报警",
        "百分点",
        "2004 年以来的中位数 0.21",
    ),
    (r"t", "t", "公式下标里是第几个交易日；统计里是均值除以它的标准误差", "—", "第二次检验 −1.98"),
    (r"p", "p", "纯属偶然时看到这么强结果的机会", "0 到 1", "第二次检验 0.976"),
    (r"r_s", "r s", "第 s 天卖掉的那部分比现金多赚的收益", "%", "—"),
    (r"u", "u", "买回来的那一天", "—", "—"),
    (r"w_i", "w i", "第 i 只基金在组里的资金权重，波动越小权重越大", "占比", "—"),
    (r"\sigma_i", "sigma i", "第 i 只基金收益的波动", "%", "—"),
    (r"w_s (\Sigma w)_s", "w s 乘 Sigma w 的第 s 项", "第 s 组基金带来的风险份额；五组相等", "方差", "—"),
    (r"\Sigma", "大 Sigma", "各基金收益之间的协方差矩阵", "方差", "—"),
]


def notation() -> str:
    table = notation_table(NOTATION, delim=("$", "$"))
    return re.sub(r"\$([^$<>]+)\$", lambda m: _formula(m[1]), table)


def build(text: str) -> str:
    """``eda.md`` as one page."""
    here = re.search(r"The same text with hover.*?browser\)\.", text, re.S)[0]
    text = text.replace(here, "Drag on a chart to zoom, double-click to go back.")
    charts = {name: plain(make()) for name, make in CHARTS.items()}
    full = page(text, charts, trip_groups(), "report", BLOB)
    at = "<h3>Key evidence</h3>"  # the symbols stand under the rule's formulas
    assert full.count(at) == 1
    return full.replace(at, notation() + at)


def page(
    text: str,
    charts: Dict[str, dict],
    groups: Dict[str, dict],
    pictures: str,
    base: str,
    lang: str = "en",
    library: str = "",
) -> str:
    """A Markdown report as one self-contained page: no network, every picture in ``pictures/`` replaced by the chart
    or the trip it was photographed from, drawn when it comes into view. ``library`` is script that runs with Plotly.
    """

    def interactive(match: re.Match) -> str:
        name = match["name"]
        if name in groups:
            boxes = "".join(
                f'<figure><figcaption>{html.escape(title)}</figcaption><div class="plot" data-group="{name}" data-n="{n}"></div></figure>'
                for n, title in enumerate(groups[name]["titles"])
            )
            return (
                f'<div class="trip" data-trip="{name}"><h4>{match["alt"]}</h4><p class="note">{groups[name]["note"]}</p>'
                f'<div class="grid">{boxes}</div></div>'
            )
        stops = charts[name]["layout"].get("meta", {}).get("stops", [])
        buttons = "".join(
            f'<button data-n="{n}" aria-pressed="{str(n == 0).lower()}">{stop[0]}</button>'
            for n, stop in enumerate(stops)
        )
        row = f'<div class="stops">{buttons}</div>' if buttons else ""
        return f'<figure><figcaption>{match["alt"]}</figcaption><div class="plot" data-chart="{name}"></div>{row}</figure>'

    body = mistune.create_markdown(
        escape=False, plugins=["table", "math", "strikethrough"]
    )(text)
    body = re.sub(
        r'href="(?!https?:|#)([^"]+)"', lambda m: f'href="{urljoin(base, m[1])}"', body
    )
    body = re.sub(
        rf'<p><img src="{pictures}/(?P<name>\w+)\.png" alt="(?P<alt>[^"]*)"\s*/?></p>',
        interactive,
        body,
    )
    body = re.sub(
        r'<span class="math">\\\((.+?)\\\)</span>',
        lambda m: _formula(m[1]),
        body,
        flags=re.S,
    )
    body = re.sub(
        r'<div class="math">\$\$\n?(.+?)\n?\$\$</div>',
        lambda m: f"<p>{_formula(m[1])}</p>",
        body,
        flags=re.S,
    )
    body = re.sub(
        r"(<table>.*?</table>)", r'<div class="scroll">\1</div>', body, flags=re.S
    )
    if "<img" in body or 'class="math"' in body or "$" in re.sub(r"<[^>]+>", "", body):
        raise ValueError(
            "a picture or a formula was not turned into its interactive form"
        )
    missing = {*charts, *groups} - set(re.findall(r'data-(?:chart|trip)="(\w+)"', body))
    if missing:
        raise ValueError(f"the text does not show {', '.join(sorted(missing))}")
    title = re.search(r"^# (.+)$", text, re.M)[1]
    figures = packed(
        json.dumps({"charts": charts, "groups": groups}, separators=(",", ":"))
    )
    style, script = ((REVIEW / f"page.{kind}").read_text() for kind in ("css", "js"))
    return (
        f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{html.escape(title)}</title><style>{style}{STYLE}</style></head><body><main>{body}</main>"
        f'<script>const FIGURES="{figures}";const PLOTLY="{packed(get_plotlyjs() + library)}";{script}{BUTTONS}</script></body></html>\n'
    )


def take_pictures(page: Path, out: Path, charts: Sequence[str], trips: Sequence[str]) -> None:  # fmt: skip
    """The charts as PNG, photographed from the page itself."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="chrome"
        )  # the installed Chrome, with an empty profile
        tab = browser.new_page(
            viewport={"width": 980, "height": 900}, device_scale_factor=2
        )
        tab.goto(page.as_uri())
        for name in charts:
            spot = tab.locator(f'.plot[data-chart="{name}"]')
            spot.scroll_into_view_if_needed()
            tab.wait_for_selector(f'.plot[data-chart="{name}"][data-drawn="1"]')
            tab.wait_for_timeout(300)
            spot.screenshot(path=str(out / f"{name}.png"))
        for name in trips:
            spot = tab.locator(f'.trip[data-trip="{name}"]')
            spot.scroll_into_view_if_needed()
            for n in range(spot.locator(".plot").count()):
                tab.wait_for_selector(
                    f'.plot[data-group="{name}"][data-n="{n}"][data-drawn="1"]'
                )
            tab.wait_for_timeout(300)
            spot.locator(".grid").screenshot(path=str(out / f"{name}.png"))
        browser.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "--pictures",
        action="store_true",
        help="also photograph the charts (needs Playwright)",
    )
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    text = fill(TEXT.read_text(encoding="utf-8"))
    TEXT.write_text(text, encoding="utf-8")
    page = OUT / "2026-12-13_IDEA-092_实际利率跳升撤债券_数据探索.html"
    # the drawn formulas leave spaces at line ends, which the repo's whitespace hook would strip later
    page.write_text(re.sub(r"[ \t]+\n", "\n", build(text)), encoding="utf-8")
    if args.pictures:
        take_pictures(page, OUT, list(CHARTS), list(TRIPS))
    print(f"{page.relative_to(HERE)}: {page.stat().st_size / 1024:,.0f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
