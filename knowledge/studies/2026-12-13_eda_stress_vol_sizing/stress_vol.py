"""IDEA-090: what the EDA computes (goal G263, 2026-12-22). One module for the checks, the notebook and the page.

The plan is ``eda_plan.md`` (committed 2026-12-13, before any data). Its definitions are used as written there:
sigma = 63-session volatility of a fund's daily total return, S = the highest sigma so far, g = sigma / S,
J = volatility of the next 21 sessions over sigma. Description only: no return is sorted by anything known earlier,
and no return of a resized book is computed.

Choices the plan leaves open, fixed here BEFORE the first run (eda.md lists them):

* **Spring 2020.** "February to April 2020 is left out of every check and shown beside it": a month-end is left out
  of a check that reads J when its own date or any of the 21 sessions after it is in those months (January to April
  2020); of a check that reads only levels at the month-end, when the month-end is in them (February to April).
* **J_t >= 2 and the 5% largest J** are taken over the plan's months.
* ``who_trade_in_stress``: the ratio of a set of months is the mean of its monthly ratios; the median is shown beside.
* ``trace_peak_covers``: the share that decides is pooled over the four funds; each fund is shown.
* ``trace_standing_cut``: the mean that decides is the average of the four funds' means.
* ``returns_paid_for_stress``: the mean return leaves out February to April 2020. S is the rule's own number (highest
  in the record, which may date from spring 2020); the ratio with spring 2020 also left out of S is shown beside.
* ``fail_backstop``: a run starts at the month-end with J >= 2; the count is from the first later session whose
  10-session volatility is at or above 1.5 sigma_t to the first after it that is under; a month-end that falls inside
  a run already counted is not counted again.
* A plan row with no refutation condition is recorded ``undecided`` with the direction it showed.
"""

from __future__ import annotations

from functools import lru_cache
from types import SimpleNamespace

import numpy as np
import pandas as pd
import yaml

from alpha_research.backtests.reporting.raw_sharpe import cash_per_session
from alpha_research.backtests.runners.allocator_book import trend_gate
from alpha_research.backtests.runners.composite import build_weights
from alpha_research.portfolio.construct import add_cash
from alpha_research.quant_data import research
from alpha_research.signals.bundle import load_bundle
from alpha_research.signals.library.stress import rv_stress
from alpha_research.signals.library.vol_memory import vol_blend_ratio
from alpha_research.signals.spec import SignalInput
from knowledge.shared.eda import panels
from knowledge.shared.eda.data import (
    check_clock,
    load_etf_panel,
    load_fred,
    load_regimes,
)

FIRST = pd.Timestamp("1993-01-01")  # RES-001: nothing earlier is read
FOUR = ["LQD", "HYG", "EMB", "TIP"]
LIQUID = ["SPY", "IEF", "GLD"]
SEVEN = FOUR + LIQUID
CORE = [
    "SPY",
    "IWM",
    "EFA",
    "EEM",
    "EWJ",
    "SHY",
    "IEF",
    "TLT",
    "TIP",
    "LQD",
    "HYG",
    "EMB",
    "GLD",
    "SLV",
    "USO",
    "DBA",
    "GSG",
]  # the recorded 18-ETF core without CPER (plan section 5)
CASH = ["SGOV", "BIL"]
SLEEVE = {
    **{t: "股票" for t in ("SPY", "IWM", "EFA", "EEM", "EWJ")},
    **{t: "国债" for t in ("SHY", "IEF", "TLT")},
    "TIP": "通胀保值债",
    **{t: "信用与新兴市场债" for t in ("LQD", "HYG", "EMB")},
    **{t: "商品" for t in ("GLD", "SLV", "USO", "DBA", "GSG")},
}
NAMES = {
    "LQD": "LQD 投资级公司债",
    "HYG": "HYG 高收益公司债",
    "EMB": "EMB 新兴市场美元债",
    "TIP": "TIP 通胀保值国债",
    "SPY": "SPY 美股标普 500",
    "IEF": "IEF 美国 7-10 年国债",
    "GLD": "GLD 黄金",
}
W, H, YEAR = 63, 21, 252
SPRING = (pd.Timestamp("2020-02-01"), pd.Timestamp("2020-04-30"))
AUTUMN = (pd.Timestamp("2008-09-15"), pd.Timestamp("2008-10-31"))
BEFORE = pd.Timestamp("2008-08-29")


def in_spring(dates) -> np.ndarray:
    d = pd.DatetimeIndex(dates)
    return np.asarray((d >= SPRING[0]) & (d <= SPRING[1]))


def month_ends(days: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """The last session of every complete month of ``days``."""
    s = pd.Series(days, index=days)
    return pd.DatetimeIndex(s.groupby(days.to_period("M")).last())


def annual_vol(ret: pd.DataFrame, window: int) -> pd.DataFrame:
    return ret.rolling(window).std() * np.sqrt(YEAR)


def forward_vol(ret: pd.DataFrame, window: int = H) -> pd.DataFrame:
    """Volatility of the ``window`` sessions AFTER each day (descriptive; J of the plan). NaN near the end."""
    return annual_vol(ret, window).shift(-window)


def spring_after(days: pd.DatetimeIndex) -> np.ndarray:
    """True where the day or any of the H sessions after it lies in February to April 2020."""
    hit = pd.Series(in_spring(days).astype(float), index=days)
    ahead = hit[::-1].rolling(H + 1, min_periods=1).max()[::-1]
    return ahead.to_numpy() > 0


@lru_cache(maxsize=4)
def load(clock: str | None = None) -> SimpleNamespace:
    """Everything the checks read, once: lake only, nothing before 1993, cut at the exploratory cutoff."""
    end = check_clock(clock)
    etf = load_etf_panel(CORE + CASH, start=FIRST, clock=end)
    ret, close, volume = etf["ret"], etf["close"], etf["volume"]
    days = ret.index
    # the total-return index of the book code; NaN before a fund's first return
    px = (1.0 + ret.fillna(0.0)).cumprod().where(ret.notna().cummax())
    rets = px.pct_change(fill_method=None)
    sigma = annual_vol(rets, W)
    stress = sigma.expanding().max()
    ahead = forward_vol(rets)
    jump = ahead / sigma.where(sigma > 0)
    g = sigma / stress.where(stress > 0)

    mes = month_ends(days)
    first_emb = sigma["EMB"].first_valid_index()
    months = mes[(mes >= first_emb) & ahead["EMB"].reindex(mes).notna().to_numpy()]
    keep_j = months[
        ~pd.Series(spring_after(days), index=days).reindex(months).to_numpy()
    ]
    keep_level = months[~in_spring(months)]

    long = research.load(
        "fred",
        ["BAA10Y", "DGS10", "CPIAUCSL"],
        start=FIRST,
        end=end,
        research_clock=end,
    )
    assert (
        long["reference_date"].min() >= FIRST
    ), "a value from before 1993 was read (RES-001)"
    by_session = long.drop_duplicates(["reference_date", "id"], keep="last").pivot(
        index="reference_date", columns="id", values="value"
    )
    fred = load_fred(["VIXCLS", "DTB3"], on=days, start=FIRST, clock=end)
    rf = cash_per_session(fred["DTB3"], days)
    regimes = load_regimes(
        ["vol_spike", "rates_rising", "low_vol", "qe_expanding"], start=FIRST, clock=end
    ).reindex(days)
    nber = yaml.safe_load(
        (research_root() / "knowledge/shared/eda/nber_cycles.yaml").read_text()
    )["recessions"]
    return SimpleNamespace(
        end=end,
        days=days,
        ret=rets,
        px=px,
        close=close,
        volume=volume,
        sigma=sigma,
        stress=stress,
        ahead=ahead,
        jump=jump,
        g=g,
        months=months,
        keep_j=keep_j,
        keep_level=keep_level,
        baa=(by_session["BAA10Y"] + by_session["DGS10"]).dropna(),
        cpi=by_session["CPIAUCSL"].dropna(),
        vix=fred["VIXCLS"],
        rf=rf,
        regimes=regimes,
        nber=nber,
    )


def research_root():
    from pathlib import Path

    return Path(__file__).resolve().parents[3]


# ---------------------------------------------------------------------------------------------- the plan's rows
def who_trade(d) -> pd.DataFrame:
    """Dollar volume of the month after t over its median of the 63 sessions to t: the 5% of months with the largest
    J against all other months."""
    dollar = d.close[FOUR] * d.volume[FOUR]
    after = dollar.rolling(H).mean().shift(-H)
    before = dollar.rolling(W).median()
    ratio = (after / before).reindex(d.keep_j)
    spring = (after / before).reindex(d.months.difference(d.keep_j))
    rows = {}
    for t in FOUR:
        j = d.jump[t].reindex(d.keep_j)
        top = j >= j.quantile(0.95)
        rows[t] = {
            "n_top": int(top.sum()),
            "top_mean": ratio[t][top].mean(),
            "other_mean": ratio[t][~top].mean(),
            "top_median": ratio[t][top].median(),
            "other_median": ratio[t][~top].median(),
            "spring_2020": spring[t].max(),
        }
    return pd.DataFrame(rows).T


def jump_size(d) -> pd.DataFrame:
    """95th percentile of J over the month-ends, per fund, with and without spring 2020."""
    out = pd.DataFrame(
        {
            "p95": d.jump.reindex(d.keep_j)[SEVEN].quantile(0.95),
            "p95_with_spring": d.jump.reindex(d.months)[SEVEN].quantile(0.95),
            "median": d.jump.reindex(d.keep_j)[SEVEN].median(),
            "n": d.jump.reindex(d.keep_j)[SEVEN].count(),
        }
    )
    return out


def calm_hides(d) -> pd.DataFrame:
    """Rank correlation across month-ends of sigma_t / its own expanding median with J_t."""
    level = d.sigma / d.sigma.expanding().median()
    rows = {}
    for t in SEVEN:
        for label, idx in (("corr", d.keep_j), ("with_spring", d.months)):
            pair = pd.concat(
                [level[t].reindex(idx), d.jump[t].reindex(idx)], axis=1
            ).dropna()
            rows.setdefault(t, {})[label] = pair.iloc[:, 0].corr(
                pair.iloc[:, 1], method="spearman"
            )
        rows[t]["n"] = len(
            pd.concat([level[t], d.jump[t]], axis=1).reindex(d.keep_j).dropna()
        )
    return pd.DataFrame(rows).T


def coverage_months(d, t: str, idx: pd.DatetimeIndex) -> pd.DataFrame:
    """Month-ends of ``idx`` with S known and the next 21 sessions complete."""
    f = pd.DataFrame(
        {"next": d.ahead[t], "stress": d.stress[t], "recent": d.sigma[t]}
    ).reindex(idx)
    return f.dropna()


def peak_covers(d) -> dict:
    """Share of month-ends from 2009-01 whose next 21 sessions stay at or below S_t (and sigma_t beside it)."""
    main = d.keep_j[d.keep_j >= "2009-01-01"]
    spring = d.months.difference(d.keep_j)
    last_early = d.days[d.days < AUTUMN[0]][-H - 1]
    early = month_ends(d.days)
    early = early[early <= last_early]
    per, exceed = {}, []
    pooled = {"stress": [], "recent": []}
    for t in FOUR:
        f = coverage_months(d, t, main)
        e = coverage_months(d, t, early)
        s = coverage_months(d, t, spring)
        per[t] = {
            "n": len(f),
            "share_stress": (f["next"] <= f["stress"]).mean(),
            "share_recent": (f["next"] <= f["recent"]).mean(),
            "n_early": len(e),
            "share_stress_early": (e["next"] <= e["stress"]).mean()
            if len(e)
            else np.nan,
            "share_recent_early": (e["next"] <= e["recent"]).mean()
            if len(e)
            else np.nan,
            "n_spring": len(s),
            "share_stress_spring": (s["next"] <= s["stress"]).mean(),
            "worst_spring": (s["next"] / s["stress"]).max(),
        }
        pooled["stress"].append(f["next"] <= f["stress"])
        pooled["recent"].append(f["next"] <= f["recent"])
        for when, frame in (("2009 起", f), ("2020 年春", s), ("2008 年秋以前", e)):
            over = frame[frame["next"] > frame["stress"]]
            exceed += [
                {
                    "fund": t,
                    "sample": when,
                    "month_end": day,
                    "next": r["next"],
                    "stress": r["stress"],
                }
                for day, r in over.iterrows()
            ]
    return {
        "per_fund": pd.DataFrame(per).T,
        "pooled_stress": float(pd.concat(pooled["stress"]).mean()),
        "pooled_recent": float(pd.concat(pooled["recent"]).mean()),
        "exceed": pd.DataFrame(exceed),
    }


def longer_memory(d) -> dict:
    """Highest 63-observation volatility up to 2008-08-29 over the volatility of 2008-09-15 to 2008-10-31: the Baa
    yield's daily change from 1993, and LQD's own daily return."""
    change = d.baa.diff().dropna()
    lqd = d.ret["LQD"].dropna()
    out = {}
    for label, s in (("baa", change), ("lqd", lqd)):
        rolling = s.rolling(W).std()
        before = rolling[:BEFORE]
        came = s[AUTUMN[0] : AUTUMN[1]].std()
        out[label] = {
            "first": s.index.min(),
            "peak_day": before.idxmax(),
            "peak": float(before.max()),
            "came": float(came),
            "ratio": float(before.max() / came),
        }
    out["series"] = change.rolling(W).std()
    return out


def standing_cut(d) -> pd.DataFrame:
    """g at month-ends from 2008-12: level, spread, share below 0.5, and how much a constant accounts for."""
    idx = d.keep_level[d.keep_level >= "2008-12-01"]
    rows = {}
    for t in FOUR:
        g = d.g[t].reindex(idx).dropna()
        spring = d.g[t].reindex(d.months.difference(d.keep_level)).dropna()
        rows[t] = {
            "n": len(g),
            "mean": g.mean(),
            "q25": g.quantile(0.25),
            "median": g.median(),
            "q75": g.quantile(0.75),
            "below_half": (g < 0.5).mean(),
            "constant_share": g.mean() ** 2 / (g**2).mean(),
            "spring_mean": spring.mean(),
        }
    return pd.DataFrame(rows).T


def stress_paid(d) -> pd.DataFrame:
    """Mean excess return a year, 2008-01 to 2025-09 without February to April 2020, over S at the end."""
    idx = d.days[(d.days >= "2008-01-01") & ~in_spring(d.days)]
    excess = d.ret[SEVEN].sub(d.rf, axis=0).reindex(idx)
    s_end = d.stress[SEVEN].iloc[-1]
    # S without the 63-session windows that touch February to April 2020
    hit = (
        pd.Series(in_spring(d.days).astype(float), index=d.days)
        .rolling(W, min_periods=1)
        .max()
    )
    s_other = d.sigma[SEVEN].where(hit == 0, np.nan).max()
    mean = excess.mean() * YEAR
    return pd.DataFrame(
        {
            "mean_excess": mean,
            "S": s_end,
            "ratio": mean / s_end,
            "S_without_spring": s_other,
            "ratio_without_spring": mean / s_other,
            "sharpe": mean / (excess.std() * np.sqrt(YEAR)),
        }
    )


def first_run(d) -> pd.DataFrame:
    rows = {}
    for t in FOUR:
        r = d.ret[t].dropna()
        came = r[AUTUMN[0] : AUTUMN[1]].std() * np.sqrt(YEAR)
        s = d.stress[t][:BEFORE].dropna()
        rows[t] = {
            "first": r.index.min(),
            "age_years": (AUTUMN[0] - r.index.min()).days / 365.25,
            "S": s.iloc[-1] if len(s) else np.nan,
            "came": came,
            "S_over_came": (s.iloc[-1] / came) if len(s) else np.nan,
        }
    return pd.DataFrame(rows).T


def rate_shock(d) -> pd.DataFrame:
    state = d.regimes["rates_rising"].reindex(d.keep_j)
    j = d.jump[FOUR].reindex(d.keep_j)
    return pd.DataFrame(
        {
            "inside": j[state == 1].median(),
            "outside": j[state == 0].median(),
            "n_inside": j[state == 1].count(),
            "n_outside": j[state == 0].count(),
        }
    )


def long_calm(d) -> dict:
    state = d.regimes["low_vol"].reindex(d.keep_level)
    g = d.g[FOUR].reindex(d.keep_level)
    table = pd.DataFrame(
        {
            "inside": g[state == 1].mean(),
            "outside": g[state == 0].mean(),
            "n_inside": g[state == 1].count(),
            "n_outside": g[state == 0].count(),
        }
    )
    all_cut = (d.g[FOUR].reindex(d.months) < 0.5).all(axis=1)
    runs, n, start = [], 0, None
    for day, hit in all_cut.items():
        if hit:
            start, n = start or day, n + 1
        elif n:
            runs.append((start, n))
            start, n = None, 0
    if n:
        runs.append((start, n))
    longest = max(runs, key=lambda x: x[1]) if runs else (None, 0)
    return {
        "table": table,
        "longest_months": int(longest[1]),
        "longest_from": longest[0],
        "share_all_cut": float(all_cut.mean()),
    }


def backstop(d) -> pd.DataFrame:
    """After each month-end with J >= 2: sessions until the 10-session volatility is back under 1.5 sigma_t."""
    ten = annual_vol(d.ret[FOUR], 10)
    rows = []
    for t in FOUR:
        busy_until = None
        for day in d.months:
            if not (d.jump[t].get(day, np.nan) >= 2):
                continue
            if busy_until is not None and day <= busy_until:
                continue
            limit = 1.5 * d.sigma[t][day]
            later = ten[t][ten[t].index > day]
            above = later[later >= limit]
            if above.empty:
                continue
            after = later[later.index > above.index[0]]
            back = after[after < limit]
            if back.empty:
                continue
            busy_until = back.index[0]
            rows.append(
                {
                    "fund": t,
                    "month_end": day,
                    "sessions": int(
                        (
                            (later.index > above.index[0])
                            & (later.index <= back.index[0])
                        ).sum()
                    ),
                    "J": float(d.jump[t][day]),
                    "qe": d.regimes["qe_expanding"].get(day, np.nan),
                    "spring": bool(spring_after(d.days)[d.days.get_loc(day)]),
                }
            )
    return pd.DataFrame(rows)


def coverage_table(d) -> pd.DataFrame:
    rows = {}
    for t in SEVEN + CASH:
        s = d.ret[t].dropna()
        rows[t] = {"first": s.index.min(), "last": s.index.max()}
        if t in FOUR:
            first_s = d.stress[t].reindex(month_ends(d.days)).dropna()
            rows[t]["first_S_month_end"] = first_s.index.min()
    long = research.load(
        "fred",
        ["BAA10Y", "DGS10", "DTB3"],
        start=FIRST,
        end=d.end,
        research_clock=d.end,
    )
    for sid, g in long.groupby("id"):
        rows[sid] = {
            "first": g["reference_date"].min(),
            "last": g["reference_date"].max(),
        }
    return pd.DataFrame(rows).T


@lru_cache(maxsize=2)
def _book(clock: str | None = None):
    d = load(clock)
    spec = yaml.safe_load(
        (
            research_root()
            / "alpha_research/research/conditions/cond_vol_blend_track_a_rp/condition.yaml"
        ).read_text()
    )
    construct = dict(spec["base"]["construct"])
    px = d.px[CORE + CASH]
    params = {
        "signals": [],
        "construct": {**construct, "cash_instruments": CASH},
        "rebalance": spec["base"]["rebalance"],
    }
    base = build_weights(px, None, params)
    rows = base.dropna(how="all").index
    risky = base.loc[rows, CORE].fillna(0.0)
    g = d.g[FOUR].reindex(rows)
    ready = risky.gt(0).all(axis=1) & g.notna().all(axis=1)
    start = ready[ready].index[0]
    risky, g = risky.loc[start:], g.loc[start:]
    scaled = risky.copy()
    scaled[FOUR] = risky[FOUR] * g
    after = add_cash(scaled, px, CASH).loc[scaled.index]
    return d, construct, risky, scaled, after


def rest_of_book(clock: str | None = None) -> dict:
    """Weights and each sleeve's share of forecast risk on every rebalance, before and after the rule.

    Weights and trailing covariances only: no return of either book is computed.
    """
    d, construct, before, scaled, _ = _book(clock)
    window = int(construct["cov_window"])
    weights, risk, vols = [], [], []
    for day in before.index:
        cov = d.ret[CORE].loc[:day].tail(window).cov().to_numpy() * YEAR
        for label, book in (("before", before), ("after", scaled)):
            w = book.loc[day].to_numpy()
            var = float(w @ cov @ w)
            share = pd.Series(w * (cov @ w) / var, index=CORE).groupby(SLEEVE).sum()
            risk.append({"date": day, "book": label, **share.to_dict()})
            held = pd.Series(w, index=CORE).groupby(SLEEVE).sum()
            weights.append(
                {"date": day, "book": label, **held.to_dict(), "现金": 1.0 - w.sum()}
            )
            vols.append(
                {"date": day, "book": label, "vol": np.sqrt(var), "invested": w.sum()}
            )
    return {
        "weights": pd.DataFrame(weights),
        "risk": pd.DataFrame(risk),
        "vol": pd.DataFrame(vols),
        "start": before.index[0],
    }


def four_after(clock: str | None = None) -> pd.DataFrame:
    """Weight of each of the four before and after the rule, every rebalance."""
    _, _, before, scaled, _ = _book(clock)
    return pd.concat({"before": before[FOUR], "after": scaled[FOUR]}, axis=1)


# ---------------------------------------------------------------------------------------------- panel P8
def gauges(d) -> dict:
    """The recorded state variables the plan names, on the trading days (levels only)."""
    bundle = load_bundle(
        [SignalInput(kind="etf_bars", ids=CORE)], research_clock=d.end, start=FIRST
    )
    blend = vol_blend_ratio(bundle, {"panel": FOUR, "window": 63, "span": 35, "slow_days": 2520,
                                     "slow_weight": 0.3, "min_periods": 252})  # fmt: skip
    rv = rv_stress(
        bundle, {"symbol": "SPY", "window": 21, "q": 0.975, "min_periods": 252}
    )
    manifest = yaml.safe_load(
        (
            research_root()
            / "alpha_research/research/pool/rp_trend_book_v1/manifest.yaml"
        ).read_text()
    )
    gate = trend_gate(d.px[FOUR], None, manifest["params"]["gate"])
    return {
        "vol_blend_ratio": blend,
        "rv_stress": rv["RV_STRESS"],
        "vix": d.vix,
        "trend_gate": gate,
    }


def redundancy(d) -> pd.DataFrame:
    """Rank correlation across month-ends of g with each recorded gauge."""
    other = gauges(d)
    idx = d.keep_level
    rows = {}
    for t in FOUR:
        g = d.g[t].reindex(idx)
        series = {
            "两速波动比（IDEA-048）": other["vol_blend_ratio"][t],
            "股市实现波动压力（rv_stress）": other["rv_stress"],
            "VIX": other["vix"],
            "记录过的趋势门控（同一基金）": other["trend_gate"][t],
        }
        rows[t] = {
            k: g.corr(v.reindex(idx), method="spearman") for k, v in series.items()
        }
    return pd.DataFrame(rows).T


# ---------------------------------------------------------------------------------------------- panels P1, P3, P4
SINCE = (
    "2008-01-01"  # the common window of the comparisons (EMB starts in December 2007)
)


def distributions(d) -> pd.DataFrame:
    """P1: sigma, S, J and g of each of the four over the plan's month-ends."""
    idx = d.months
    frames = {"sigma": d.sigma, "S": d.stress, "J": d.jump, "g": d.g}
    rows = []
    for name, f in frames.items():
        for t in FOUR:
            s = f[t].reindex(idx).dropna()
            rows.append(
                {
                    "number": name,
                    "fund": t,
                    "n": len(s),
                    "p05": s.quantile(0.05),
                    "median": s.median(),
                    "p95": s.quantile(0.95),
                    "max": s.max(),
                }
            )
    return pd.DataFrame(rows)


def g_by_year(d) -> pd.DataFrame:
    g = d.g[FOUR].reindex(d.months)
    return g.groupby(g.index.year).mean()


#: Month-ends before a jump whose cause is a well-known public event (named from general knowledge, not checked
#: one by one); the rest are left unnamed.
CAUSES = {
    "2008-08": "雷曼破产、货币基金挤兑（2008 年 9-10 月）",
    "2008-09": "雷曼之后的继续抛售（2008 年 10 月）",
    "2010-04": "希腊债务危机与闪崩（2010 年 5 月）",
    "2011-07": "美国评级下调与欧债危机（2011 年 8 月）",
    "2013-05": "美联储暗示缩减购债（2013 年 6 月）",
    "2014-11": "油价暴跌与卢布危机（2014 年 12 月）",
    "2015-11": "一只高收益债基金停止赎回（2015 年 12 月）",
    "2016-10": "美国大选（2016 年 11 月）",
    "2018-01": "股市波动率爆发（2018 年 2 月）",
    "2018-09": "股市急跌（2018 年 10 月）",
    "2020-01": "新冠开始扩散（2020 年 2 月）",
    "2020-02": "新冠引发的抢现金（2020 年 3 月）",
    "2021-01": "利率急升（2021 年 2 月）",
    "2022-02": "俄乌战争、加息开始（2022 年 3 月）",
    "2025-03": "美国关税公告（2025 年 4 月）",
}


def jump_months(d) -> pd.DataFrame:
    """Every month-end where any of the four had J >= 2, with J of the four and of the liquid three."""
    j = d.jump.reindex(d.months)
    hit = j[FOUR][(j[FOUR] >= 2).any(axis=1)].index
    out = j.loc[hit, SEVEN].copy()
    out["n_four"] = (out[FOUR] >= 2).sum(axis=1)
    out["n_liquid"] = (out[LIQUID] >= 2).sum(axis=1)
    out["cause"] = [CAUSES.get(f"{x:%Y-%m}", "没有指认") for x in hit]
    return out


def tails(d) -> dict:
    """P3: exceedance correlation and tail beta of the four with SPY and with IEF, daily, from 2008."""
    r = d.ret[SEVEN].loc[SINCE:]
    out = []
    for t in FOUR + ["SPY", "IEF", "GLD"]:
        for x in ("SPY", "IEF"):
            if t == x:
                continue
            tb = panels.tail_beta(r[t], r[x])
            ex = panels.exceedance_corr(r[t], r[x], qs=(0.05,))
            out.append(
                {
                    "fund": t,
                    "against": x,
                    "beta": tb["full"]["beta"],
                    "beta_down": tb["down"]["beta"],
                    "beta_up": tb["up"]["beta"],
                    "corr_lower_5": float(ex["lower_corr"].iloc[0]),
                    "corr": r[t].corr(r[x]),
                }
            )
    return pd.DataFrame(out)


# ------------------------------------------------------------------------------- the exploration page (DX178)
def _moments(x: pd.Series) -> dict:
    return {
        "n": len(x),
        "skew": x.skew(),
        "kurt": x.kurt(),
        "p01": x.quantile(0.01),
        "p05": x.quantile(0.05),
        "vol": x.std(),
    }


def monthly(d, names=SEVEN) -> pd.DataFrame:
    """Month total returns from 2008-01 (complete months only)."""
    px = d.px[names].loc[: d.days[-1]]
    m = px.reindex(month_ends(d.days)).pct_change(fill_method=None)
    return m.loc[SINCE:]


def return_distribution(d) -> pd.DataFrame:
    """Daily and monthly returns from 2008, with and without February to April 2020."""
    rows = []
    for freq, frame in (("日", d.ret[SEVEN].loc[SINCE:]), ("月", monthly(d))):
        for label, keep in (
            ("含 2020 年春", frame),
            ("不含 2020 年春", frame[~in_spring(frame.index)]),
        ):
            for t in SEVEN:
                rows.append(
                    {
                        "freq": freq,
                        "sample": label,
                        "fund": t,
                        **_moments(keep[t].dropna()),
                    }
                )
    return pd.DataFrame(rows)


def same_vol(d) -> pd.DataFrame:
    """Each asset's excess return scaled to SPY's volatility: average of the worst 5% months, tail beta on the
    days SPY or IEF fell by more than two of their standard deviations."""
    excess_d = d.ret[SEVEN].sub(d.rf, axis=0).loc[SINCE:]
    cash_m = (
        (1.0 + d.rf).cumprod().reindex(month_ends(d.days)).pct_change(fill_method=None)
    )
    excess_m = monthly(d).sub(cash_m.loc[SINCE:], axis=0)
    rows = []
    for label, keep in (("含 2020 年春", True), ("不含 2020 年春", False)):
        md = excess_m if keep else excess_m[~in_spring(excess_m.index)]
        dd = excess_d if keep else excess_d[~in_spring(excess_d.index)]
        k = dd["SPY"].std() / dd.std()
        scaled_m, scaled_d = md * k, dd * k
        n = int(np.ceil(0.05 * len(md)))
        for t in SEVEN:
            row = {
                "sample": label,
                "fund": t,
                "k": k[t],
                "worst5_month": scaled_m[t].nsmallest(n).mean(),
                "n": n,
            }
            for x in ("SPY", "IEF"):
                if t != x:
                    row[f"tail_beta_{x}"] = panels.tail_beta(scaled_d[t], dd[x])[
                        "down"
                    ]["beta"]
            rows.append(row)
    return pd.DataFrame(rows)


def states(d) -> pd.DataFrame:
    """One row per month from 2008: what was true OF that month (not known before it)."""
    mes = month_ends(d.days).to_series().loc[SINCE:]
    periods = pd.PeriodIndex(mes.index, freq="M")
    recession = np.zeros(len(mes), dtype=bool)
    for r in d.nber:
        recession |= (periods > pd.Period(r["peak"], "M")) & (
            periods <= pd.Period(r["trough"], "M")
        )
    yoy = d.cpi / d.cpi.shift(12) - 1.0
    yoy.index = pd.PeriodIndex(yoy.index, freq="M")
    cpi_up = (yoy - yoy.shift(3)).reindex(periods)
    return pd.DataFrame(
        {
            "衰退": np.where(recession, "衰退", "扩张"),
            "通胀": np.where(cpi_up.isna(), None, np.where(cpi_up > 0, "通胀在升", "通胀在降")),
            "利率": np.where(
                d.regimes["rates_rising"].reindex(mes.to_numpy()).to_numpy() == 1,
                "利率急升",
                "其他时候",
            ),
        },
        index=mes.index,
    )


def by_state(d) -> pd.DataFrame:
    """Volatility (from daily returns of the months) and mean monthly return a year, by the month's state."""
    st = states(d)
    m = monthly(d).reindex(st.index)
    daily = d.ret[SEVEN].loc[SINCE:]
    rows = []
    for label, keep in (
        ("含 2020 年春", ~np.zeros(len(st), dtype=bool)),
        ("不含 2020 年春", ~in_spring(st.index)),
    ):
        for kind in st.columns:
            for value in [v for v in pd.unique(st[kind]) if v is not None]:
                sel = st.index[(st[kind] == value) & keep]
                days = daily[daily.index.to_period("M").isin(sel.to_period("M"))]
                for t in SEVEN:
                    rows.append(
                        {
                            "sample": label,
                            "kind": kind,
                            "state": value,
                            "fund": t,
                            "months": len(sel),
                            "vol": days[t].std() * np.sqrt(YEAR),
                            "ret": m.loc[sel, t].mean() * 12,
                        }
                    )
    return pd.DataFrame(rows)


def vix_link(d) -> pd.DataFrame:
    """Same-month correlation of each asset's return with the change of VIX, and the share of its worst 5% months in
    which VIX ended above 25."""
    level = d.vix.reindex(month_ends(d.days))
    change = level.diff().loc[SINCE:]
    m = monthly(d)
    n = int(np.ceil(0.05 * len(m)))
    high = (level.loc[SINCE:] > 25).reindex(m.index)
    return pd.DataFrame(
        {
            "corr_vix_change": m.corrwith(change.reindex(m.index)),
            "worst_months_vix_above_25": {
                t: float(high.reindex(m[t].nsmallest(n).index).mean()) for t in SEVEN
            },
            "all_months_vix_above_25": float(high.mean()),
        }
    )


# ------------------------------------------------------------------------ post hoc: the failure review (section 9)
def ratio_by_percentile(d) -> pd.DataFrame:
    """POST HOC. The pressure ratio at other percentiles than the plan's 95th: is 1.00 an accident of one cut?"""
    j = d.jump.reindex(d.keep_j)
    rows = []
    for q in (0.90, 0.925, 0.95, 0.975, 0.99):
        a, b = j[FOUR].quantile(q).median(), j[LIQUID].quantile(q).median()
        rows.append({"q": q, "four": a, "liquid": b, "ratio": a / b})
    return pd.DataFrame(rows)


SCOPES = {
    "四只（卡片的选择）": FOUR,
    "只保护 HYG、EMB": ["HYG", "EMB"],
    "只保护 LQD、TIP": ["LQD", "TIP"],
    "股票 ETF（SPY IWM EFA EEM EWJ）": ["SPY", "IWM", "EFA", "EEM", "EWJ"],
    "国债 ETF（SHY IEF TLT）": ["SHY", "IEF", "TLT"],
    "商品 ETF（GLD SLV USO DBA GSG）": ["GLD", "SLV", "USO", "DBA", "GSG"],
}


def scope_table(d) -> pd.DataFrame:
    """POST HOC. The same month-ends for other choices of what the rule protects: jump size only, no return."""
    j = d.jump.reindex(d.keep_j)[CORE]
    liquid = d.jump.reindex(d.keep_j)[LIQUID].quantile(0.95).median()
    at = d.jump.reindex([pd.Timestamp("2008-08-29"), pd.Timestamp("2020-02-28")])
    rows = []
    for label, group in SCOPES.items():
        p95 = j[group].quantile(0.95).median()
        rows.append(
            {
                "scope": label,
                "p95": p95,
                "over_liquid": p95 / liquid,
                "share_months_2x": (j[group] >= 2).mean().mean(),
                "J_2008_08": at.iloc[0][group].median(),
                "J_2020_02": at.iloc[1][group].median(),
            }
        )
    return pd.DataFrame(rows).set_index("scope")


def scope_book(clock: str | None = None) -> pd.DataFrame:
    """POST HOC. The book's shape if the same rule covered another group: stock share of forecast risk, forecast
    volatility and cash, medians over the rebalances. Weights and trailing covariances only, no return.
    """
    d, construct, before, _, _ = _book(clock)
    window = int(construct["cov_window"])
    covs = {
        day: d.ret[CORE].loc[:day].tail(window).cov().to_numpy() * YEAR
        for day in before.index
    }
    stocks = np.array([SLEEVE[t] == "股票" for t in CORE])
    rows = []
    for label, group in {"不加规则": [], **SCOPES}.items():
        book = before.copy()
        if group:
            book[group] = before[group] * d.g[group].reindex(before.index)
        share, vol, cash = [], [], []
        for day in before.index:
            w = book.loc[day].to_numpy()
            risk = w * (covs[day] @ w)
            share.append(risk[stocks].sum() / risk.sum())
            vol.append(np.sqrt(risk.sum()))
            cash.append(1.0 - w.sum())
        rows.append(
            {
                "scope": label,
                "stock_share": np.median(share),
                "forecast_vol": np.median(vol),
                "cash": np.median(cash),
            }
        )
    return pd.DataFrame(rows).set_index("scope")
