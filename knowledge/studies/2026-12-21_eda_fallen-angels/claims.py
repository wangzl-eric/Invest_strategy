"""The key of every number in the reading lines of the exploration page (G245, 2026-12-22), read by check_numbers.py.

One list per line, in any order. An entry is
    K(printed, "s3.path.to.value", scale)   a value of the saved JSON (results/exploration/section<N>.json)
    F(printed, what, fn, scale)             computed from the saved JSON or the page's own tables (fn(data, html))
    C(printed, why)                         not a result: a window, a level, a count chosen before the data
scale is 100 for a fraction the line prints in %. Path syntax and the rules: knowledge/shared/eda/number_check.py.
"""

from __future__ import annotations

import pandas as pd

from knowledge.shared.eda.number_check import C, F, K, cell, first_number, get


def dur(html, *funds):
    """The average effective duration of some funds in table 1.1."""
    return sum(first_number(cell(html, "表 1.1", t, 4)) for t in funds) / len(funds)


def es1(d, block, t):
    return next(r for r in d["s3"][block] if r["index"] == t)["es_0.01"]


def frame(d, path):
    return pd.DataFrame(get(d, path))


def ser(d, path, idx="months", val="values"):
    b = get(d, path)
    return pd.Series(b[val], index=b[idx])


def roll(d, t, col):
    r = d["s4"]["rolling"][t]
    return pd.Series(r[col], index=r["months"])


def span(s, a, b):
    w = s[(s.index >= a) & (s.index <= b)]
    return w.min(), w.max()


def case(d):
    return pd.DataFrame(d["s6"]["case_2022"]).set_index("month")


def ll_peak(d, block, key):
    c = pd.DataFrame(d["s5"][block][key]).set_index("lag")["corr"]
    i = int(c.abs().idxmax())
    return i, c[i], c[0]


def widen_counts(d, name):
    k = [r["kind"] for r in d["s5"]["widenings_q90_since_1993"][name]["episodes"]]
    return (
        sum(x in ("in recession", "before recession") for x in k),
        k.count("after recession"),
        k.count("none"),
    )


def window_rise(d, name, a0, b0):
    """Table 5.4: the widest month in the window and the lowest month before it."""
    s = ser(d, f"s5.series.{name}")
    w = s[(s.index >= a0) & (s.index <= b0)].dropna()
    hi = w.idxmax()
    return w[hi] - w[w.index <= hi].min()


def ann_lags(d, which):
    out = []
    for c in d["s5"]["cycles"]:
        a = c[f"{which}_announced"]
        if a:
            out.append((pd.Period(a[:7], "M") - pd.Period(c[which], "M")).n)
    return out


def rv(d, t):
    b = d["s3"]["rolling_vol"]
    return pd.Series(b[t], index=b["dates"]).dropna()


def worst_in(d, block, t, field, prefix, n=10):
    return sum(str(r[field]).startswith(prefix) for r in d["s3"][block][t][:n])


def nt(d, peak):
    return next(r for r in d["s5"]["nber_timing"] if r["peak"] == peak)[
        "announced_minus_widest"
    ]


def lend(d):
    return d["s6"]["lending_standards"]


def lend_peak(d, q):
    return dict((a, b) for a, b in lend(d)["extremes"]["peaks_over_40"])[q]


def lend_chg(d, name, q):
    sq = lend(d)["spreads"][name]
    s = pd.Series(sq["values"], index=sq["quarters"])
    return s[q] - s[str(pd.Period(q, "Q") - 4)]


def both(a, b, dec):
    """a, when b rounds to the same number (one printed number standing for two results)."""
    return a if round(a, dec) == round(b, dec) else float("nan")


LM = "s3.tails_monthly_long_vs_spy_10vol"
KU = "s3.kurt_daily_common"
FA = "s4.fits.ANGL"
DD = "s3.drawdowns_daily_vs_month_end"
RLB = "s5.recession_lead_baa_aaa"
WQ = "s5.widenings_q90_since_1993"

VOL10 = C(
    "10%", "every fund scaled to 10% a year before the tail is read (a chosen level)"
)
ES5 = C("5%", "the 5% shortfall: the worst 5% of months (a chosen level)")

CLAIMS = {
    # ------------------------------------------------------------------------------------------------- top box
    "top 2": [K("50", "s3.covid_window.days")],
    "top 4": [
        K("48", f"{KU}.ANGL.all"),
        K("7.0", f"{KU}.ANGL.ex_covid"),
        VOL10,
        ES5,
        K("6.6%", f"{LM}.HYG.all.es5", 100),
        K("6.2%", f"{LM}.HYG.all.es5_spy", 100),
        K("6.0%", f"{LM}.ANGL.all.es5", 100),
        K("5.9%", f"{LM}.ANGL.all.es5_spy", 100),
    ],
    "top 5": [
        K("61%", f"{FA}.all.r2", 100),
        K("0.58", f"{FA}.stress.coef.SPY"),
        K("0.34", f"{FA}.calm.coef.SPY"),
    ],
    "top 6": [
        F(
            "8",
            "fewest months from the low to the recession start",
            lambda d, h: min(r["low_months_before_peak"] for r in get(d, RLB)),
        ),
        F(
            "70",
            "most months from the low to the recession start",
            lambda d, h: max(r["low_months_before_peak"] for r in get(d, RLB)),
        ),
        F(
            "1",
            "k of the strongest BAA10Y-IP correlation without 2007-10",
            lambda d, h: ll_peak(d, "lead_lag_ex_2007_2010", "baa10y__ip_yoy")[0],
        ),
        F(
            "12",
            "widenings of both spreads (table 5.5)",
            lambda d, h: sum(widen_counts(d, "baa10y"))
            + sum(widen_counts(d, "baa_aaa")),
        ),
        F(
            "5",
            "widenings without a recession",
            lambda d, h: widen_counts(d, "baa10y")[2] + widen_counts(d, "baa_aaa")[2],
        ),
        F("6", "BAA10Y widenings", lambda d, h: sum(widen_counts(d, "baa10y"))),
        F(
            "2",
            "BAA10Y widenings without a recession",
            lambda d, h: widen_counts(d, "baa10y")[2],
        ),
        F("6", "Baa-Aaa widenings", lambda d, h: sum(widen_counts(d, "baa_aaa"))),
        F(
            "3",
            "Baa-Aaa widenings without a recession",
            lambda d, h: widen_counts(d, "baa_aaa")[2],
        ),
    ],
    "top 7": [
        F("9%", "highest CPI inflation 2021-23", lambda d, h: case(d)["cpi_yoy"].max()),
        F(
            "0.5",
            "rise of both spreads from 2022-01 to their 2021-23 high",
            lambda d, h: both(
                case(d)["baa10y"].max() - case(d).loc["2022-01", "baa10y"],
                case(d)["baa_aaa"].max() - case(d).loc["2022-01", "baa_aaa"],
                1,
            ),
        ),
    ],
    # ------------------------------------------------------------------------------------------------- section 1
    "表 1.1": [
        F(
            "4.4",
            "average duration of ANGL and FALN (table 1.1)",
            lambda d, h: dur(h, "ANGL", "FALN"),
        ),
        F(
            "3.2",
            "average duration of HYG and JNK (table 1.1)",
            lambda d, h: dur(h, "HYG", "JNK"),
        ),
        F(
            "1",
            "duration gap, fallen angels over HYG/JNK (table 1.1)",
            lambda d, h: dur(h, "ANGL", "FALN") - dur(h, "HYG", "JNK"),
        ),
        F(
            "7.6",
            "duration of LQD (table 1.1)",
            lambda d, h: first_number(cell(h, "表 1.1", "LQD", 4)),
        ),
    ],
    "表 1.2": [
        F(
            "10%",
            "ANGL's index cap (table 1.1)",
            lambda d, h: first_number(cell(h, "表 1.1", "ANGL", 3).split("H0CF")[0]),
        ),
        F(
            "3%",
            "FALN's index cap (table 1.1)",
            lambda d, h: first_number(cell(h, "表 1.1", "FALN", 3)),
        ),
        F(
            "132",
            "ANGL holdings (table 1.1)",
            lambda d, h: first_number(cell(h, "表 1.1", "ANGL", 6)),
        ),
        F(
            "160",
            "FALN holdings (table 1.1)",
            lambda d, h: first_number(cell(h, "表 1.1", "FALN", 6)),
        ),
    ],
    # ------------------------------------------------------------------------------------------------- section 2
    "表 2.1": [
        K("30", "s2.etf[0].zero_volume_days"),
        K("36", "s2.etf[1].zero_volume_days"),
    ],
    # ------------------------------------------------------------------------------------------------- section 3
    "图 3.1": [
        C(
            "6",
            "a 6-standard-deviation day, the reference the chart's dashed normal curve is read against",
        ),
        K("1,947", "s3.covid_window.of"),
        K("−9.3%", "s3.worst_days.ANGL[0].return", 100),
        F(
            "15",
            "ANGL's worst day in daily standard deviations",
            lambda d, h: -get(d, "s3.worst_days.ANGL[0].return")
            / get(d, "s3.dist_daily_common[ANGL].sd"),
        ),
    ],
    "表 3.1": [
        K("48", "s3.dist_daily_common[ANGL].excess_kurtosis"),
        K("-2.2", "s3.dist_daily_common[ANGL].skew"),
        K("13", "s3.dist_daily_common[SPY].excess_kurtosis"),
        K("-0.3", "s3.dist_daily_common[SPY].skew"),
        F(
            "-1.0",
            "least negative monthly skew of ANGL, FALN, HYG",
            lambda d, h: max(
                get(d, f"s3.dist_monthly_common[{t}].skew")
                for t in ("ANGL", "FALN", "HYG")
            ),
        ),
        F(
            "-1.2",
            "most negative monthly skew of ANGL, FALN, HYG",
            lambda d, h: min(
                get(d, f"s3.dist_monthly_common[{t}].skew")
                for t in ("ANGL", "FALN", "HYG")
            ),
        ),
        K("-0.5", "s3.dist_monthly_common[SPY].skew"),
    ],
    "表 3.2": [
        K("50", "s3.covid_window.days"),
        K("48", f"{KU}.ANGL.all"),
        K("7.0", f"{KU}.ANGL.ex_covid"),
        K("7.6", f"{KU}.SPY.ex_covid"),
        C("1%", "the 1% shortfall: the worst 1% of days (a chosen level)"),
        F(
            "3.13%",
            "ANGL 1% daily shortfall at 10% vol",
            lambda d, h: es1(d, "tails_daily_common_10vol", "ANGL"),
            100,
        ),
        F(
            "2.50%",
            "the same without the 50 days",
            lambda d, h: es1(d, "tails_daily_common_10vol_ex_covid", "ANGL"),
            100,
        ),
        F(
            "2.33%",
            "SPY without the 50 days",
            lambda d, h: es1(d, "tails_daily_common_10vol_ex_covid", "SPY"),
            100,
        ),
        ES5,
        K("6.6%", f"{LM}.HYG.all.es5", 100),
        K("6.2%", f"{LM}.HYG.all.es5_spy", 100),
        K("6.3%", f"{LM}.LQD.all.es5", 100),
        K("6.5%", f"{LM}.LQD.all.es5_spy", 100),
        K("6.0%", f"{LM}.ANGL.all.es5", 100),
        K("5.9%", f"{LM}.ANGL.all.es5_spy", 100),
    ],
    "表 3.3": [
        C("10", "the table lists each fund's 10 worst days"),
        F(
            "6",
            "ANGL's worst 10 days in 2020-03",
            lambda d, h: worst_in(d, "worst_days", "ANGL", "date", "2020-03"),
        ),
    ],
    "表 3.4": [
        C("10", "the table lists each fund's 10 worst months"),
        F(
            "4",
            "ANGL's worst 10 months in 2022",
            lambda d, h: worst_in(d, "worst_months", "ANGL", "month", "2022"),
        ),
        K("−13.9%", "s3.worst_months.ANGL[0].return", 100),
    ],
    "图 3.2": [
        F(
            "50%",
            "HYG's highest 63-day volatility",
            lambda d, h: rv(d, "HYG").max(),
            100,
        ),
        F(
            "40%",
            "ANGL's highest 63-day volatility",
            lambda d, h: rv(d, "ANGL").max(),
            100,
        ),
        C("63", "the window: 63 trading days"),
        F(
            "6.4%",
            "HYG's median 63-day volatility",
            lambda d, h: rv(d, "HYG").median(),
            100,
        ),
        F(
            "5.7%",
            "ANGL's median 63-day volatility",
            lambda d, h: rv(d, "ANGL").median(),
            100,
        ),
    ],
    "表 3.5": [
        K("+0.11", "s3.acf_daily[LQD].lag1"),
        K("+0.10", "s3.acf_daily[FALN].lag1"),
        C("1", "lag 1 day"),
        K("-0.14", "s3.acf_daily[SPY].lag1"),
    ],
    "表 3.6": [
        K("−18.1%", "s3.drawdowns_monthly_own.ANGL[0].depth", 100),
        K("−14.6%", "s3.drawdowns_monthly_own.ANGL[1].depth", 100),
        F(
            "30%",
            "HYG's 2008 drawdown",
            lambda d, h: -get(d, "s3.drawdowns_monthly_own.HYG[0].depth"),
            100,
        ),
    ],
    "表 3.7": [
        K("-29.3%", f"{DD}.ANGL_2020.daily_depth", 100),
        K("-19.3%", f"{DD}.ANGL_2022.daily_depth", 100),
        K("-22.0%", f"{DD}.HYG_2020.daily_depth", 100),
        K("-15.8%", f"{DD}.HYG_2022.daily_depth", 100),
        K("43%", f"{DD}.ANGL_2020.recovered_by_2020_03_31", 100),
    ],
    # ------------------------------------------------------------------------------------------------- section 4
    "表 4.1": [
        K("0.61", f"{FA}.all.r2"),
        K("0.56", f"{FA}.all.share.SPY"),
        K("0.34", f"{FA}.calm.coef.SPY"),
        K("0.58", f"{FA}.stress.coef.SPY"),
        K("0.31", f"{FA}.calm.coef.IEF"),
        K("0.12", f"{FA}.stress.coef.IEF"),
        K("0.6", f"{FA}.stress.t.IEF"),
        K("0.86", "s4.fits.LQD.all.coef.IEF"),
    ],
    "图 4.1": [
        F(
            "0.55",
            "ANGL SPY beta, low 2022-01..2023-02",
            lambda d, h: span(roll(d, "ANGL", "SPY"), "2022-01", "2023-02")[0],
        ),
        F(
            "0.59",
            "ANGL SPY beta, high 2022-01..2023-02",
            lambda d, h: span(roll(d, "ANGL", "SPY"), "2022-01", "2023-02")[1],
        ),
        F(
            "0.33",
            "ANGL SPY beta, low 2023-03..2024-12",
            lambda d, h: span(roll(d, "ANGL", "SPY"), "2023-03", "2024-12")[0],
        ),
        F(
            "0.43",
            "ANGL SPY beta, high 2023-03..2024-12",
            lambda d, h: span(roll(d, "ANGL", "SPY"), "2023-03", "2024-12")[1],
        ),
        F(
            "0.24",
            "ANGL SPY beta 2025-09",
            lambda d, h: roll(d, "ANGL", "SPY")["2025-09"],
        ),
        F(
            "0.39",
            "HYG SPY beta, low 2022-01..2023-02",
            lambda d, h: span(roll(d, "HYG", "SPY"), "2022-01", "2023-02")[0],
        ),
        F(
            "0.47",
            "HYG SPY beta, high 2022-01..2023-02",
            lambda d, h: span(roll(d, "HYG", "SPY"), "2022-01", "2023-02")[1],
        ),
        F(
            "0.34",
            "HYG SPY beta, low 2023-03..2024-12",
            lambda d, h: span(roll(d, "HYG", "SPY"), "2023-03", "2024-12")[0],
        ),
        F(
            "0.39",
            "HYG SPY beta, high 2023-03..2024-12",
            lambda d, h: span(roll(d, "HYG", "SPY"), "2023-03", "2024-12")[1],
        ),
        F(
            "0.27",
            "HYG SPY beta 2025-09",
            lambda d, h: roll(d, "HYG", "SPY")["2025-09"],
        ),
    ],
    "图 4.2": [
        F("0.46", "LQD IEF beta, lowest", lambda d, h: roll(d, "LQD", "IEF").min()),
        F("1.11", "LQD IEF beta, highest", lambda d, h: roll(d, "LQD", "IEF").max()),
        F(
            "0.69",
            "LQD IEF beta, low 2022",
            lambda d, h: span(roll(d, "LQD", "IEF"), "2022-01", "2022-12")[0],
        ),
        F(
            "0.84",
            "LQD IEF beta, high 2022",
            lambda d, h: span(roll(d, "LQD", "IEF"), "2022-01", "2022-12")[1],
        ),
        F(
            "0.98",
            "LQD IEF beta, low 2023-03..2025-09",
            lambda d, h: span(roll(d, "LQD", "IEF"), "2023-03", "2025-09")[0],
        ),
        F(
            "1.04",
            "LQD IEF beta, high 2023-03..2025-09",
            lambda d, h: span(roll(d, "LQD", "IEF"), "2023-03", "2025-09")[1],
        ),
    ],
    "表 4.2": [
        K("0.38", "s4.daily_fits.ANGL.coef.SPY"),
        K("0.46", f"{FA}.all.coef.SPY"),
    ],
    # ------------------------------------------------------------------------------------------------- section 5
    "表 5.1": [
        F("+1", "1980: announced minus widest", lambda d, h: nt(d, "1980-01")),
        F("+3", "1990", lambda d, h: nt(d, "1990-07")),
        F("+1", "2001", lambda d, h: nt(d, "2001-03")),
        F("0", "2008", lambda d, h: nt(d, "2007-12")),
        F("+2", "2020", lambda d, h: nt(d, "2020-02")),
        F("−8", "1981-82", lambda d, h: nt(d, "1981-07")),
    ],
    "图 5.1": [
        F(
            "3.4",
            "Baa-Aaa widest in the 2008 recession",
            lambda d, h: get(d, "s5.recession_table_baa_aaa[peak=2007-12].widest"),
        ),
        F(
            "6.0",
            "BAA10Y widest in the 2008 recession",
            lambda d, h: get(d, "s5.recession_table_baa10y[peak=2007-12].widest"),
        ),
        F(
            "1.4",
            "Baa-Aaa widest around the 2001 recession",
            lambda d, h: get(d, "s5.recession_table_baa_aaa[peak=2001-03].widest"),
        ),
        F(
            "3.3",
            "BAA10Y widest around the 2001 recession",
            lambda d, h: get(d, "s5.recession_table_baa10y[peak=2001-03].widest"),
        ),
        K("21", "hy.baa10y.n_months"),
        K("0.83", "hy.baa10y.corr_monthly_changes"),
        K("0.56", "hy.baa_aaa.corr_monthly_changes"),
    ],
    "图 5.2": [C("0", "month 0 of the chart is the month a recession starts")],
    "图 5.4": [
        K("10", "s5.recession_lead_baa10y[peak=2007-12].low_months_before_peak"),
        F(
            "1",
            "BAA10Y at the 2007-12 peak minus its low",
            lambda d, h: get(d, "s5.recession_lead_baa10y[peak=2007-12].at_peak")
            - get(d, "s5.recession_lead_baa10y[peak=2007-12].low"),
        ),
        F(
            "3.5",
            "BAA10Y widest of the 2008 recession minus its level at the peak",
            lambda d, h: get(d, "s5.recession_table_baa10y[peak=2007-12].widest")
            - get(d, "s5.recession_lead_baa10y[peak=2007-12].at_peak"),
        ),
    ],
    "表 5.2": [
        F(
            "8",
            "fewest months from the low to the start",
            lambda d, h: min(r["low_months_before_peak"] for r in get(d, RLB)),
        ),
        F(
            "70",
            "most months from the low to the start",
            lambda d, h: max(r["low_months_before_peak"] for r in get(d, RLB)),
        ),
        F(
            "0",
            "final widening, fewest months before the start",
            lambda d, h: min(
                r["final_widening_months_before_peak"] for r in get(d, RLB)
            ),
        ),
        F(
            "14",
            "final widening, most months before the start",
            lambda d, h: max(
                r["final_widening_months_before_peak"] for r in get(d, RLB)
            ),
        ),
        K("0.86", f"{RLB}[peak=2001-03].at_peak"),
        K("0.55", f"{RLB}[peak=2001-03].low"),
        F(
            "9",
            "widest month, most months before the end",
            lambda d, h: -min(
                r["widest_vs_trough"] for r in get(d, "s5.recession_table_baa_aaa")
            ),
        ),
        F(
            "6",
            "widest month, most months after the end",
            lambda d, h: max(
                r["widest_vs_trough"] for r in get(d, "s5.recession_table_baa_aaa")
            ),
        ),
        F(
            "4",
            "NBER announcement of a start, fewest months",
            lambda d, h: min(ann_lags(d, "peak")),
        ),
        F(
            "12",
            "NBER announcement of a start, most months",
            lambda d, h: max(ann_lags(d, "peak")),
        ),
        F(
            "8",
            "NBER announcement of an end, fewest months",
            lambda d, h: min(ann_lags(d, "trough")),
        ),
        F(
            "21",
            "NBER announcement of an end, most months",
            lambda d, h: max(ann_lags(d, "trough")),
        ),
    ],
    "表 5.3": [
        K("75", "s5.recession_lead_baa10y[peak=2001-03].low_months_before_peak"),
        K("10", "s5.recession_lead_baa10y[peak=2007-12].low_months_before_peak"),
        K("24", "s5.recession_lead_baa10y[peak=2020-02].low_months_before_peak"),
        K(
            "11",
            "s5.recession_lead_baa10y[peak=2001-03].final_widening_months_before_peak",
        ),
        K(
            "4",
            "s5.recession_lead_baa10y[peak=2007-12].final_widening_months_before_peak",
        ),
        K(
            "0",
            "s5.recession_lead_baa10y[peak=2020-02].final_widening_months_before_peak",
        ),
    ],
    "表 5.4": [
        F(
            "+0.71",
            "Baa-Aaa, 2011 window",
            lambda d, h: window_rise(d, "baa_aaa", "2011-01", "2012-12"),
        ),
        F(
            "+0.83",
            "BAA10Y, 2011 window",
            lambda d, h: window_rise(d, "baa10y", "2011-01", "2012-12"),
        ),
        F(
            "+0.52",
            "Baa-Aaa, 2022 window",
            lambda d, h: window_rise(d, "baa_aaa", "2021-07", "2023-06"),
        ),
        F(
            "+0.59",
            "BAA10Y, 2022 window",
            lambda d, h: window_rise(d, "baa10y", "2021-07", "2023-06"),
        ),
        F(
            "+1.15",
            "BAA10Y, 1998 window",
            lambda d, h: window_rise(d, "baa10y", "1997-07", "1999-06"),
        ),
        F(
            "+1.37",
            "BAA10Y, 2015-16 window",
            lambda d, h: window_rise(d, "baa10y", "2014-06", "2016-06"),
        ),
        F(
            "+1.29",
            "BAA10Y widening before 2001 (table 5.5)",
            lambda d, h: next(
                r["rise"]
                for r in get(d, f"{WQ}.baa10y.episodes")
                if r["kind"] == "before recession" and r["first"] < "2001"
            ),
        ),
    ],
    "表 5.5": [
        F("6", "BAA10Y widenings", lambda d, h: sum(widen_counts(d, "baa10y"))),
        F(
            "3",
            "BAA10Y, in or before a recession",
            lambda d, h: widen_counts(d, "baa10y")[0],
        ),
        F("1", "BAA10Y, after a recession", lambda d, h: widen_counts(d, "baa10y")[1]),
        F("2", "BAA10Y, no recession", lambda d, h: widen_counts(d, "baa10y")[2]),
        F("6", "Baa-Aaa widenings", lambda d, h: sum(widen_counts(d, "baa_aaa"))),
        F(
            "2",
            "Baa-Aaa, in or before a recession",
            lambda d, h: widen_counts(d, "baa_aaa")[0],
        ),
        F(
            "1",
            "Baa-Aaa, after a recession",
            lambda d, h: widen_counts(d, "baa_aaa")[1],
        ),
        F("3", "Baa-Aaa, no recession", lambda d, h: widen_counts(d, "baa_aaa")[2]),
        K("0.73", f"{WQ}.baa10y.rise_2011_09"),
        K("0.59", f"{WQ}.baa10y.rise_2022_max"),
        K("0.80", f"{WQ}.baa10y.threshold"),
        K("0.52", f"{WQ}.baa_aaa.rise_2022_max"),
        K("0.51", f"{WQ}.baa_aaa.threshold"),
        F("6", "BAA10Y widenings", lambda d, h: sum(widen_counts(d, "baa10y"))),
        F("2", "BAA10Y, no recession", lambda d, h: widen_counts(d, "baa10y")[2]),
        F("6", "Baa-Aaa widenings", lambda d, h: sum(widen_counts(d, "baa_aaa"))),
        F("3", "Baa-Aaa, no recession", lambda d, h: widen_counts(d, "baa_aaa")[2]),
        F(
            "12",
            "both",
            lambda d, h: sum(widen_counts(d, "baa10y"))
            + sum(widen_counts(d, "baa_aaa")),
        ),
        F(
            "5",
            "both, no recession",
            lambda d, h: widen_counts(d, "baa10y")[2] + widen_counts(d, "baa_aaa")[2],
        ),
    ],
    "图 5.5": [
        F(
            "3",
            "k, Baa-Aaa vs IP",
            lambda d, h: ll_peak(d, "lead_lag", "baa_aaa__ip_yoy")[0],
        ),
        F(
            "-0.54",
            "corr at that k",
            lambda d, h: ll_peak(d, "lead_lag", "baa_aaa__ip_yoy")[1],
        ),
        F(
            "-0.46",
            "corr at k = 0",
            lambda d, h: ll_peak(d, "lead_lag", "baa_aaa__ip_yoy")[2],
        ),
        F(
            "4",
            "k, Baa-Aaa vs unemployment change",
            lambda d, h: ll_peak(d, "lead_lag", "baa_aaa__unrate_chg12")[0],
        ),
        F(
            "0.43",
            "corr at that k",
            lambda d, h: ll_peak(d, "lead_lag", "baa_aaa__unrate_chg12")[1],
        ),
        F(
            "6",
            "k, Baa-Aaa vs payrolls",
            lambda d, h: ll_peak(d, "lead_lag", "baa_aaa__payrolls_yoy")[0],
        ),
        F(
            "-0.36",
            "corr at that k",
            lambda d, h: ll_peak(d, "lead_lag", "baa_aaa__payrolls_yoy")[1],
        ),
        F(
            "0.4",
            "smallest of the three strongest correlations",
            lambda d, h: min(
                abs(ll_peak(d, "lead_lag", f"baa_aaa__{k}")[1])
                for k in ("ip_yoy", "unrate_chg12", "payrolls_yoy")
            ),
        ),
        F(
            "0.5",
            "largest of the three",
            lambda d, h: max(
                abs(ll_peak(d, "lead_lag", f"baa_aaa__{k}")[1])
                for k in ("ip_yoy", "unrate_chg12", "payrolls_yoy")
            ),
        ),
        F(
            "1",
            "k without 2007-10",
            lambda d, h: ll_peak(d, "lead_lag_ex_2007_2010", "baa_aaa__ip_yoy")[0],
        ),
        F(
            "-0.52",
            "corr at that k",
            lambda d, h: ll_peak(d, "lead_lag_ex_2007_2010", "baa_aaa__ip_yoy")[1],
        ),
        F(
            "-0.48",
            "corr at k = 0",
            lambda d, h: ll_peak(d, "lead_lag_ex_2007_2010", "baa_aaa__ip_yoy")[2],
        ),
    ],
    "图 5.6": [
        F(
            "5",
            "k, BAA10Y vs IP",
            lambda d, h: ll_peak(d, "lead_lag", "baa10y__ip_yoy")[0],
        ),
        F(
            "-0.59",
            "corr at that k",
            lambda d, h: ll_peak(d, "lead_lag", "baa10y__ip_yoy")[1],
        ),
        F(
            "-0.41",
            "corr at k = 0",
            lambda d, h: ll_peak(d, "lead_lag", "baa10y__ip_yoy")[2],
        ),
        F(
            "1",
            "k without 2007-10",
            lambda d, h: ll_peak(d, "lead_lag_ex_2007_2010", "baa10y__ip_yoy")[0],
        ),
        F(
            "-0.40",
            "corr at that k",
            lambda d, h: ll_peak(d, "lead_lag_ex_2007_2010", "baa10y__ip_yoy")[1],
        ),
        F(
            "-0.35",
            "corr at k = 0",
            lambda d, h: ll_peak(d, "lead_lag_ex_2007_2010", "baa10y__ip_yoy")[2],
        ),
    ],
    # ------------------------------------------------------------------------------------------------- section 6
    "表 6.1": [
        K("8", "s6.baa10y_1993.sd.vix"),
        K("0.42", "s6.baa10y_1993.one_sd_effect.vix"),
        K("5.8", "s6.baa10y_1993.t.vix"),
        K("0.50", "s6.baa10y_1993_changes.one_sd_effect.vix"),
    ],
    "表 6.2": [
        C("1", "one percentage point of unemployment, the unit of the coefficient"),
        K("0.14", "s6.baa_aaa_1955.coef.unrate"),
        K("6.2", "s6.baa_aaa_1955.t.unrate"),
        K("0.36", "s6.baa_aaa_by_decade.1975-1984.coef.unrate"),
        K("0.13", "s6.baa_aaa_by_decade.2005-2014.r2"),
        K("0.14", "s6.baa_aaa_by_decade.2015-2024.r2"),
    ],
    "图 6.1": [
        F(
            "1.4%",
            "CPI inflation 2021-01",
            lambda d, h: case(d).loc["2021-01", "cpi_yoy"],
        ),
        F("9.0%", "highest CPI inflation", lambda d, h: case(d)["cpi_yoy"].max()),
        F("0.1%", "fed funds 2022-01", lambda d, h: case(d).loc["2022-01", "fedfunds"]),
        F("5.3%", "highest fed funds", lambda d, h: case(d)["fedfunds"].max()),
        F("1.82", "BAA10Y 2022-01", lambda d, h: case(d).loc["2022-01", "baa10y"]),
        F("2.32", "BAA10Y high", lambda d, h: case(d)["baa10y"].max()),
        F("1.62", "BAA10Y 2023-12", lambda d, h: case(d).loc["2023-12", "baa10y"]),
        F("0.65", "Baa-Aaa 2022-01", lambda d, h: case(d).loc["2022-01", "baa_aaa"]),
        F("1.17", "Baa-Aaa high", lambda d, h: case(d)["baa_aaa"].max()),
        F(
            "0.9",
            "Baa-Aaa low 2023",
            lambda d, h: span(case(d)["baa_aaa"], "2023-01", "2023-12")[0],
        ),
        F(
            "1.1",
            "Baa-Aaa high 2023",
            lambda d, h: span(case(d)["baa_aaa"], "2023-01", "2023-12")[1],
        ),
        F(
            "0.90",
            "Baa-Aaa 2023-12",
            lambda d, h: ser(d, "s5.series.baa_aaa")["2023-12"],
        ),
        F(
            "0.69",
            "Baa-Aaa 2024-06",
            lambda d, h: ser(d, "s5.series.baa_aaa")["2024-06"],
        ),
        F(
            "0.60",
            "Baa-Aaa 2024-12",
            lambda d, h: ser(d, "s5.series.baa_aaa")["2024-12"],
        ),
    ],
    "图 6.2": [
        F("54.4", "DRTSCILM 1990Q2", lambda d, h: lend_peak(d, "1990Q2")),
        F("59.6", "DRTSCILM 2001Q1", lambda d, h: lend_peak(d, "2001Q1")),
        F("83.6", "DRTSCILM highest", lambda d, h: lend(d)["extremes"]["max"][1]),
        F("71.2", "DRTSCILM 2020Q3", lambda d, h: lend_peak(d, "2020Q3")),
        F("50.8", "DRTSCILM 2023Q3", lambda d, h: lend_peak(d, "2023Q3")),
        F(
            "0.43",
            "BAA10Y 4-quarter change to 2023Q3, sign turned",
            lambda d, h: -lend_chg(d, "baa10y", "2023Q3"),
        ),
        F("-32.4", "DRTSCILM lowest", lambda d, h: lend(d)["extremes"]["min"][1]),
    ],
    "表 6.3": [
        C("12", "the 12-month change of the spread"),
        F(
            "−1",
            "k of the strongest correlation, BAA10Y 12-month change",
            lambda d, h: lend(d)["summary"]["baa10y_chg4"]["best_lag"],
        ),
        F(
            "0.60",
            "that correlation",
            lambda d, h: lend(d)["summary"]["baa10y_chg4"]["corr_best"],
        ),
        F(
            "0.47",
            "Baa-Aaa, same",
            lambda d, h: lend(d)["summary"]["baa_aaa_chg4"]["corr_best"],
        ),
        F(
            "−1",
            "k of the strongest correlation, Baa-Aaa 12-month change",
            lambda d, h: lend(d)["summary"]["baa_aaa_chg4"]["best_lag"],
        ),
        F(
            "0.55",
            "BAA10Y without 2007-10",
            lambda d, h: lend(d)["summary"]["baa10y_chg4_ex"]["corr_best"],
        ),
        F(
            "0.40",
            "Baa-Aaa without 2007-10",
            lambda d, h: lend(d)["summary"]["baa_aaa_chg4_ex"]["corr_best"],
        ),
        F(
            "0.51",
            "BAA10Y level, same quarter",
            lambda d, h: lend(d)["summary"]["baa10y_level"]["corr_0"],
        ),
        F(
            "0.33",
            "the same without 2007-10",
            lambda d, h: lend(d)["summary"]["baa10y_level_ex"]["corr_0"],
        ),
    ],
    # ------------------------------------------------------------------------------------------------- section 8
    "finding 1": [
        K("50", "s3.covid_window.days"),
        K("48", f"{KU}.ANGL.all"),
        K("7.0", f"{KU}.ANGL.ex_covid"),
        K("7.6", f"{KU}.SPY.ex_covid"),
        VOL10,
        ES5,
        K("6.0%", f"{LM}.ANGL.all.es5", 100),
        K("5.9%", f"{LM}.ANGL.all.es5_spy", 100),
    ],
    "finding 2": [
        K("-29.3%", f"{DD}.ANGL_2020.daily_depth", 100),
        K("-14.6%", f"{DD}.ANGL_2020.month_end_depth", 100),
        K("-19.3%", f"{DD}.ANGL_2022.daily_depth", 100),
        K("-18.1%", f"{DD}.ANGL_2022.month_end_depth", 100),
        K("43%", f"{DD}.ANGL_2020.recovered_by_2020_03_31", 100),
    ],
    "finding 3": [
        K("0.58", f"{FA}.stress.coef.SPY"),
        K("0.34", f"{FA}.calm.coef.SPY"),
        K("0.12", f"{FA}.stress.coef.IEF"),
        K("0.31", f"{FA}.calm.coef.IEF"),
    ],
    "finding 4": [
        F(
            "5",
            "recessions where the spread was at or past its widest when NBER announced",
            lambda d, h: sum(
                r["announced_minus_widest"] >= 0 for r in get(d, "s5.nber_timing")
            ),
        ),
        F("+1", "1980", lambda d, h: nt(d, "1980-01")),
        F("−8", "1981-82", lambda d, h: nt(d, "1981-07")),
        F("+3", "1990", lambda d, h: nt(d, "1990-07")),
        F("+1", "2001", lambda d, h: nt(d, "2001-03")),
        F("0", "2008", lambda d, h: nt(d, "2007-12")),
        F("+2", "2020", lambda d, h: nt(d, "2020-02")),
    ],
    "finding 5": [
        F(
            "8",
            "fewest months from the low to the start",
            lambda d, h: min(r["low_months_before_peak"] for r in get(d, RLB)),
        ),
        F(
            "70",
            "most months",
            lambda d, h: max(r["low_months_before_peak"] for r in get(d, RLB)),
        ),
        F(
            "+5",
            "k, BAA10Y vs IP",
            lambda d, h: ll_peak(d, "lead_lag", "baa10y__ip_yoy")[0],
        ),
        F(
            "-0.59",
            "corr at that k",
            lambda d, h: ll_peak(d, "lead_lag", "baa10y__ip_yoy")[1],
        ),
        F(
            "1",
            "k without 2007-10",
            lambda d, h: ll_peak(d, "lead_lag_ex_2007_2010", "baa10y__ip_yoy")[0],
        ),
        F(
            "-0.40",
            "corr at that k",
            lambda d, h: ll_peak(d, "lead_lag_ex_2007_2010", "baa10y__ip_yoy")[1],
        ),
    ],
}
