# 2026-12-15: created by researcher base-book-components (lead goal G137). Plan: eda_plan.md, sections 5A to 5D.
"""Three stock sizes, the 54 books, sizing by each forecast, and the one candidate. Training years only, G134's bench.

    DATA_LAKE_ROOT=<main checkout>/data_lake PYTHONPATH=. python <this folder>/books.py      # after race.py

Stages ``grid`` (grid.json, daily.csv.gz), ``forecast`` (sized.json) and ``candidate`` (candidate.json, candidate.csv.gz,
candidate_weights.csv.gz), all under ``results/``. Sandbox (DX136): every variant is logged, none is a trial.
"""

from __future__ import annotations

import importlib.util
import itertools
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("g137_race", HERE / "race.py")
rc = importlib.util.module_from_spec(spec)
sys.modules["g137_race"] = rc
spec.loader.exec_module(rc)
OUT, TD = HERE / "results", 252
STOCKS = ["SPY", "IWM", "EFA", "EEM", "EWJ"]
SIZES = (0.10, 0.20, 0.40)
SIZINGS = ("fixed", "stocks", "book")
TRENDS = ("rest", "all", "none")
LINES = ("off", "on")
SWITCHES = {"size": SIZES, "sizing": SIZINGS, "trend": TRENDS, "line": LINES}
DEFAULT = {"sizing": "fixed", "trend": "rest", "line": "off"}
FOUR = ["sharpe", "max_dd", "calmar", "worst_month"]  # higher is better in all of them
BAND = 0.25
WEIGHT_CAP, GROSS_CAP, SHARE_CAP, TARGET = 0.25, 1.5, 0.40, 0.10
PERIODS = {  # calendar periods, as asked
    "2008-09 to 2008-11": ("2008-09-01", "2008-11-30"),
    "2011-08": ("2011-08-01", "2011-08-31"),
    "2015-08": ("2015-08-01", "2015-08-31"),
    "2018 Q4": ("2018-10-01", "2018-12-31"),
    "2020-03": ("2020-03-01", "2020-03-31"),
}
HALVES = {
    "2005-2010": ("2005-01-01", "2010-12-31"),
    "2011-2021": ("2011-01-01", "2021-12-31"),
}


def name(size, sizing, trend, line) -> str:
    return f"{int(round(100 * size))}|{sizing}|{trend}|{line}"


# ------------------------------------------------------------------------------------------------ targets
def parts(s) -> dict:
    """Month-end targets: the rest with and without the trend score, the stock sleeve with and without it."""
    from alpha_research.backtests.runners.allocator_book import trend_gate
    from alpha_research.backtests.strategies.manifest import load_manifest
    from alpha_research.portfolio import allocator as al

    ctx = s.ctx
    p = load_manifest(s.b.module(s.b.G120, "variants").MANIFEST).params
    px = ctx.universe.drop(columns=ctx.cash)
    sleeves = {n: al.inverse_vol_sleeve(px, t, int(p["vol_window"])) for n, t in p["sleeves"].items()}  # fmt: skip
    if p["sleeves"]["equity"] != STOCKS:
        raise SystemExit("the stock sleeve is not the recorded one")
    gate = trend_gate(px[sorted({t for ts in p["sleeves"].values() for t in ts})], None, p["gate"])  # fmt: skip
    limits = replace(al.AllocatorLimits.from_factory_config(vol_target=None), drawdown_tiers=())  # fmt: skip
    start = ctx.base["trend"].index[0]
    book = {}
    for k, cond in (("cut", gate), ("uncut", None)):
        res = al.allocate(
            sleeves, ctx.universe, ctx.rebal, limits, cov_window=int(p["cov_window"]), max_weight=float(p["max_weight"]),
            conditioner=cond, cash_instruments=ctx.cash, rules=ctx.rules, start=start, short_history="leave_out",
        )  # fmt: skip
        book[k] = res.weights[ctx.risky].dropna(how="all").fillna(0.0)
    rest = {k: w.drop(columns=STOCKS) for k, w in book.items()}
    u = sleeves["equity"].reindex(rest["cut"].index)
    cut = (u * gate[STOCKS].reindex(u.index)).fillna(0.0)
    raw = {"rest_full": rest["uncut"].copy()}
    raw["rest"] = {"cut": rest["cut"], "uncut": rest["uncut"] * (rest["cut"].sum(axis=1).mean() / rest["uncut"].sum(axis=1).mean())}  # fmt: skip
    raw["stocks"] = {"uncut": u, "cut": cut / cut.sum(axis=1).mean()}
    raw["scale"] = {
        "rest": float(rest["cut"].sum(axis=1).mean() / rest["uncut"].sum(axis=1).mean()),
        "stocks": float(cut.sum(axis=1).mean()),
    }  # fmt: skip
    return raw


def past_vol(
    weights: pd.DataFrame, ret: pd.DataFrame, window: int = 63, ddof: int = 1
) -> pd.Series:
    """Volatility a year of each row's holdings over the sessions up to that row."""
    r = ret[weights.columns].fillna(0.0)
    out = {}
    for d, w in weights.iterrows():
        out[d] = float((r.loc[:d].tail(window) @ w).std(ddof=ddof) * np.sqrt(TD))
    return pd.Series(out)


def simple(
    weights: pd.DataFrame, ret: pd.DataFrame, first=None, last=None
) -> pd.Series:
    """Daily return of targets held from the next session on, before costs: only used to set equal volatilities."""
    held = weights.reindex(ret.index).ffill().shift(1).loc[first:last]
    return (
        (held * ret[weights.columns].loc[first:last].fillna(0.0)).sum(axis=1).dropna()
    )


def sized(
    weights: pd.DataFrame, forecast: pd.Series, ret: pd.DataFrame, first=None
) -> pd.DataFrame:
    """``weights`` times one over the forecast, with the constant that keeps their realized volatility."""
    w = weights.div(forecast.reindex(weights.index), axis=0)
    a = simple(weights, ret, first).std() / simple(w, ret, first).std()
    return w * a


def together(stocks: pd.DataFrame, rest: pd.DataFrame, risky: list[str]) -> pd.DataFrame:  # fmt: skip
    return pd.concat([stocks, rest], axis=1).reindex(columns=risky).fillna(0.0)


def stock_legs(s, raw: dict, size: float, sizing: str, trend: str) -> tuple[pd.DataFrame, pd.DataFrame]:  # fmt: skip
    """The stock sleeve before and after the trend score, at the average size of plan 5C."""
    u = raw["stocks"]["uncut"]
    held = size * raw["stocks"]["cut" if trend == "all" else "uncut"]
    before = size * u / (raw["scale"]["stocks"] if trend == "all" else 1.0)
    if sizing == "stocks":
        by = 1 / past_vol(u, s.ret)
        plain, moved = simple(held, s.ret), simple(held.mul(by, axis=0), s.ret)
        by *= plain.std() / moved.std()
        before, held = before.mul(by, axis=0), held.mul(by, axis=0)
    return before, held


def grid_targets(s, raw: dict) -> dict[str, pd.DataFrame]:
    """The 27 target frames; the VIX line is an action on top of them."""
    out = {}
    for size, sizing, trend in itertools.product(SIZES, SIZINGS, TRENDS):
        rest = raw["rest"]["uncut" if trend == "none" else "cut"]
        stocks = stock_legs(s, raw, size, sizing, trend)[1]
        base = together(stocks, rest, s.ctx.risky)
        if sizing == "book":
            base = sized(base, past_vol(base, s.ret), s.ret)
        out[name(size, sizing, trend, "off")[:-4]] = base
    return out


def run(s, base: pd.DataFrame, line: bool = False):
    b, ctx = s.b, s.ctx
    ctx.base["_"] = base
    row = next(r for r in b.ROWS if r.key == "deep") if line else None
    return b.run_row(ctx, "_", row)


# ------------------------------------------------------------------------------------------------ sizing by a forecast
def fund_forecasts(s, runs: dict) -> tuple[dict[tuple[str, int], pd.DataFrame], dict]:
    """Out-of-year volatility forecast of all 18 ETFs at every close, by model and horizon, and the holes filled.

    A fund that did not move for five sessions (CPER, 2012) has no log volatility: its 63-session forecast stands in.
    """
    only = {m: rc.MODELS[m] for m in ("closes", "std63")}
    base, holes = {}, {}
    for h in (5, 21):
        cols = {}
        for t in s.ctx.risky:
            p = s.panels[t].loc[s.window]
            f = rc.run_one(p, s.ret[t], h, only, rc.CLOSES + ["std63"])
            own, spare = np.sqrt(f["closes|out|var"]), np.sqrt(f["std63|out|var"])
            gone = own.isna() & spare.notna()
            if gone.any():
                holes[f"{t}|{h}"] = int(gone.sum())
            cols[t] = own.fillna(spare)
        base[h] = pd.DataFrame(cols)
    out = {}
    for m in ("std63", "ewma20", "closes", "table", "both"):
        for h in (5, 21):
            f = base[h].copy()
            for t in rc.ROOT:
                own = np.sqrt(runs[(t, h)][f"{m}|out|var"])
                f[t] = own.where(own.notna(), f[t])  # gold has holes: closes there
            out[(m, h)] = f
    return out, holes


def group_vol(w: pd.Series, d: pd.Timestamp, f: pd.DataFrame, ret: pd.DataFrame) -> float:  # fmt: skip
    """Volatility of holdings ``w``: the ETFs' forecasts and their correlation over 252 sessions."""
    w = w[w > 0]
    c = ret[w.index].loc[:d].tail(TD).corr(min_periods=63).fillna(0.0).to_numpy().copy()
    np.fill_diagonal(c, 1.0)
    x = (w * f.loc[d, w.index]).to_numpy(float)
    if not np.isfinite(x).all():
        raise ValueError(f"no forecast for {list(w.index[~np.isfinite(x)])} on {d}")
    return float(np.sqrt(x @ c @ x))


def band_rows(
    size: pd.Series, monthly: pd.DatetimeIndex, band: float = BAND
) -> pd.Series:
    """Sizes acted on: every month-end, and in between only when the new size is more than ``band`` away from the held."""
    out, held = {}, None
    for d, x in size.items():
        if d in monthly or held is None or abs(x / held - 1) > band:
            out[d], held = x, x
    return pd.Series(out)


def by_forecast(s, raw: dict, runs: dict) -> tuple[dict, dict]:
    """The 20 rows of plan 5B and the fixed one: daily returns, and what each did."""
    ret, risky = s.ret, s.ctx.risky
    first = s.window[0]
    ends = raw["rest"]["cut"].index
    monthly = ends[ends >= first].insert(0, first)
    weekly = pd.DatetimeIndex(
        pd.Series(s.window, index=s.window).groupby(s.window.to_period("W-FRI")).max()
    )
    rest = raw["rest"]["cut"].reindex(ends.union([first])).ffill()
    u = 0.20 * raw["stocks"]["uncut"].reindex(ends.union([first])).ffill()
    both = together(u, rest, risky)
    fixed = run(s, both.loc[monthly])
    nets, info = {"fixed": fixed}, {}
    fc, info["holes"] = fund_forecasts(s, runs)
    for (what, w), pace in itertools.product(
        (("stocks", u), ("book", both)), ("month", "week")
    ):
        days = monthly if pace == "month" else monthly.union(weekly)
        h = 21 if pace == "month" else 5
        held = w.reindex(days.union(w.index)).ffill().loc[days]
        for m in ("std63", "ewma20", "closes", "table", "both"):
            vol = pd.Series({d: group_vol(held.loc[d], d, fc[(m, h)], ret) for d in days})  # fmt: skip
            size = band_rows(1 / vol, monthly) if pace == "week" else 1 / vol
            at = size.index
            x = held.loc[at].mul(size, axis=0)
            x *= simple(w.loc[w.index >= ends[ends < first][-1]], ret, first).std() / simple(x, ret, first).std()  # fmt: skip
            base = x if what == "book" else together(x, rest.reindex(at, method="ffill"), risky)  # fmt: skip
            key = f"{what}|{pace}|{m}"
            nets[key] = run(s, base[risky])
            info[key] = {"decisions": len(at), "largest": float((x.sum(axis=1) / held.loc[at].sum(axis=1)).max()), "smallest": float((x.sum(axis=1) / held.loc[at].sum(axis=1)).min())}  # fmt: skip
    return nets, info


# ------------------------------------------------------------------------------------------------ reading the curves
def one_path(sc, f: pd.DataFrame, curves: list[str]) -> pd.DataFrame:
    """The bench's numbers at 10% volatility, without drawn paths: curve x number."""
    cash, mask = sc.by_month(f["cash"].to_numpy(), f.index)
    spy = sc.by_month((f["SPY"] - f["cash"]).to_numpy(), f.index)[0]
    mix = sc.by_month(f["60/40"].to_numpy(), f.index)[0]
    out = {}
    for c in curves:
        ex = sc.by_month((f[c] - f["cash"]).to_numpy(), f.index)[0]
        x = sc.numbers(ex[None], cash[None], mask[None], spy[None], mix[None])
        out[c] = {n: float(x[n][0, 1]) for n in sc.NAMES}
    return pd.DataFrame(out).T


def mean_rank(numbers: pd.DataFrame) -> pd.Series:
    """Mean of the four ranks, 1 = best."""
    return numbers[FOUR].rank(ascending=False).mean(axis=1)


def position_scores(score: pd.Series) -> dict[str, dict]:
    """Mean score of every position of every switch, over all books that have it."""
    keys = pd.DataFrame([k.split("|") for k in score.index], index=score.index)
    return {
        sw: {str(p): float(score[keys[i] == (str(int(round(100 * p))) if sw == "size" else p)].mean()) for p in ps}
        for i, (sw, ps) in enumerate(SWITCHES.items())
    }  # fmt: skip


def choose(everything: pd.Series, calm: pd.Series) -> dict:
    """The plan's rule: the best size; another switch moves from its default only if it is better in both samples."""
    a, c = position_scores(everything), position_scores(calm)
    pick = {"size": float(min(a["size"], key=a["size"].get))}
    for sw, default in DEFAULT.items():
        best = min(a[sw], key=a[sw].get)
        moved = a[sw][best] < a[sw][default] and c[sw][best] < c[sw][default]
        pick[sw] = best if moved else default
    return pick


def years_left_out(sc, f: pd.DataFrame, cells: list[str]) -> tuple[pd.Series, list]:
    """The picking done again without each year; that year's return comes from the book picked without it."""
    block = pd.Series(f.index.year, index=f.index).clip(lower=2006)
    out, rows = [], []
    for y in sorted(block.unique()):
        seen = f[block != y]
        pick = choose(
            mean_rank(one_path(sc, seen, cells)),
            mean_rank(one_path(sc, sc.cut_out(seen, "neither"), cells)),
        )
        key = name(pick["size"], pick["sizing"], pick["trend"], pick["line"])
        ex = seen[key] - seen["cash"]
        k = TARGET / (ex.std() * np.sqrt(TD))
        g = f[block == y]
        out.append(g["cash"] + k * (g[key] - g["cash"]))
        rows.append({"left_out": int(y), "picked": key, "k": float(k)})
    return pd.concat(out), rows


def worth(drawn: dict, seen: dict, cells: list[str]) -> dict:
    """Each switch: the average change over all pairs that differ in nothing else, at 10% volatility, and its range."""
    res = {}
    table = {tuple(k.split("|")): k for k in cells}
    for i, (sw, ps) in enumerate(SWITCHES.items()):
        ps = [str(int(round(100 * p))) if sw == "size" else p for p in ps]
        base = "10" if sw == "size" else DEFAULT[sw]
        for p in ps:
            if p == base:
                continue
            pairs = [(v, table[tuple(base if j == i else x for j, x in enumerate(k))]) for k, v in table.items() if k[i] == p]  # fmt: skip
            row = {"pairs": len(pairs)}
            for n in ["sharpe", "excess", "max_dd", "calmar", "worst_month"]:
                d = np.mean([drawn[a][n][:, 1] - drawn[b][n][:, 1] for a, b in pairs], axis=0)  # fmt: skip
                x = [seen[a]["vol10"][n] - seen[b]["vol10"][n] for a, b in pairs]
                row[n] = [float(np.mean(x)), *np.percentile(d, [2.5, 97.5]).tolist(), float(np.mean(np.array(x) > 0))]  # fmt: skip
            res[f"{sw}: {p} for {base}"] = row
    return res


def described(f: pd.DataFrame, c: str, gross: pd.Series | None, turnover: float | None, spread: float) -> dict:  # fmt: skip
    """What the bench's scorer does not give: the calendar periods, borrowing, and SPY and cash with the same beta."""
    ex, spy = f[c] - f["cash"], f["SPY"] - f["cash"]
    k = TARGET / (ex.std() * np.sqrt(TD))
    r = f["cash"] + k * ex
    beta = float(k * ex.cov(spy) / spy.var())
    twin = f["cash"] + beta * spy

    def fall(x):
        level = (1 + x).cumprod()
        return float((level / np.maximum(level.cummax(), 1.0) - 1).min())

    def over(x, a, b):
        return float((1 + x.loc[a:b]).prod() - 1) if len(x.loc[a:b]) else None

    out = {
        "k": float(k),
        "beta": beta,
        "periods": {n: over(r, a, b) for n, (a, b) in PERIODS.items()},
        "twin": {
            "excess": float((twin - f["cash"]).mean() * TD),
            "max_dd": fall(twin),
            "worst_month": float(
                ((1 + twin).groupby(f.index.to_period("M")).prod() - 1).min()
            ),
            "periods": {n: over(twin, a, b) for n, (a, b) in PERIODS.items()},
        },
    }
    if gross is not None:
        g = gross.reindex(f.index)
        lent = k * np.maximum(g - 1, 0)  # already charged inside the run
        out |= {
            "gross": float(k * g.mean()),
            "gross_max": float(k * g.max()),
            "over_limit": float((k * g > GROSS_CAP).mean()),
            "borrowing": float(spread * (np.maximum(k * g - 1, 0) - lent).mean()),
        }
    if turnover is not None:
        out["turnover"] = float(k * turnover)
    return out


# ------------------------------------------------------------------------------------------------ the candidate
def stock_share(stocks: pd.Series, rest: pd.Series, ret: pd.DataFrame, d) -> float:
    """The stock sleeve's share of the variance of both, over 252 sessions: the recorded book's limit, before the score."""
    r = ret.loc[:d].tail(TD).fillna(0.0)
    a, b = r[stocks.index] @ stocks, r[rest.index] @ rest
    c = np.cov(a, b)
    return float((c[0, 0] + c[0, 1]) / c.sum())


def shrink_to_share(
    stocks: pd.Series, rest: pd.Series, ret: pd.DataFrame, d, cap: float = SHARE_CAP
) -> float:
    """The factor, at most 1, that brings the share down to ``cap``."""
    if stock_share(stocks, rest, ret, d) <= cap:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (
            (lo, mid) if stock_share(stocks * mid, rest, ret, d) > cap else (mid, hi)
        )
    return lo


def at_most(row: pd.Series, cap: bool = True, gross: bool = True) -> pd.Series:
    """25% per ETF and 1.5 times the capital. What is cut goes to cash."""
    x = row.clip(upper=WEIGHT_CAP) if cap else row
    total = x.sum()
    return x * min(1.0, GROSS_CAP / total) if gross and total > 0 else x


def shaped(s, raw: dict, key: str, share: bool = True, skip_year=None) -> tuple[pd.DataFrame, float]:  # fmt: skip
    """Targets of one book of the grid at 10% volatility, the stock sleeve held to 40% of the risk, and the factor.

    The factor comes from daily returns without costs, over all training years or all but one.
    """
    size, sizing, trend, _ = key.split("|")
    before, held = stock_legs(s, raw, int(size) / 100, sizing, trend)
    if share:
        full = raw["rest_full"]
        f = {d: shrink_to_share(before.loc[d], full.loc[d], s.ret, d) for d in held.index}  # fmt: skip
        held = held.mul(pd.Series(f), axis=0)
    base = together(held, raw["rest"]["uncut" if trend == "none" else "cut"], s.ctx.risky)  # fmt: skip
    if sizing == "book":
        base = sized(base, past_vol(base, s.ret), s.ret)
    r = simple(base, s.ret).loc[base.index[0] :].iloc[1:]
    if skip_year:
        r = r[r.index.year != skip_year]
        r = r[r.index.year != 2005] if skip_year == 2006 else r
    return base, TARGET / float(r.std() * np.sqrt(TD))


def real_run(s, base: pd.DataFrame, line: bool, cap: bool, gross: bool, tiers: bool, mult: float = 1.0):  # fmt: skip
    """The bench's daily loop at the real size with the limits inside it, borrowing paid by the engine."""
    from alpha_research.review.engine import run_weights_backtest

    b, ctx = s.b, s.ctx
    row = next(r for r in b.ROWS if r.key == "deep") if line else None
    if row is not None and (cap or gross):
        plain = row.action
        row = replace(row, action=lambda day: at_most(plain(day), cap, gross))
    w = base.apply(at_most, axis=1, cap=cap, gross=gross) if cap or gross else base
    w, trades = b.daily_pass(ctx, w, ctx.tiers if tiers else (), row)
    w = w.reindex(columns=ctx.universe.columns)
    issued = w.notna().any(axis=1)
    w.loc[issued] = w.loc[issued].fillna(0.0)
    return run_weights_backtest(w, ctx.universe, **ctx.engine_kw(mult))


# ------------------------------------------------------------------------------------------------ stages
def load_all():
    s = rc.setup()
    s.sc = rc.load_module(rc.BENCH.with_name("score.py"), "g134_score")
    s.saved = pd.read_csv(
        rc.BENCH.parent / "results" / "daily.csv.gz",
        index_col="date",
        parse_dates=True,
    )
    s.b.locked(s.saved)
    from alpha_research.backtests.strategies.manifest import load_manifest

    man = load_manifest(s.b.module(s.b.G120, "variants").MANIFEST)
    s.sleeves = man.params["sleeves"]
    return s


def risk_split(
    stocks: pd.DataFrame, rest: pd.DataFrame, ret: pd.DataFrame, first=None
) -> dict:
    """Share of the book's variance that comes from the stock sleeve, over the whole sample."""
    first = first or ret.index[ret.index.get_loc(stocks.index[0]) + 1]
    a, b = simple(stocks, ret, first), simple(rest, ret, first)
    c = np.cov(a, b)
    return {
        "stocks_vol": float(a.std() * np.sqrt(TD)),
        "rest_vol": float(b.std() * np.sqrt(TD)),
        "correlation": float(np.corrcoef(a, b)[0, 1]),
        "stock_share": float((c[0, 0] + c[0, 1]) / c.sum()),
    }


def grid_stage(s) -> None:
    """Parts A and C: the recorded book, the rest alone and the 54 books, 2005-09 to 2021."""
    sc, raw = s.sc, parts(s)
    f = s.saved[["cash", "SPY", "60/40", "trend"]].rename(
        columns={"trend": "recorded"}
    )  # fmt: skip
    info: dict = {"scale": raw["scale"], "books": {}, "risk": {}}
    again = s.b.run_row(s.ctx, "trend", None)
    info["recorded_again"] = float((again.net - f["recorded"]).abs().max())
    info["books"]["recorded"] = {"turnover": again.turnover}
    gross = {"recorded": again.weights[s.ctx.risky].sum(axis=1)}
    targets = {
        "0|fixed|rest": together(
            0 * raw["stocks"]["uncut"], raw["rest"]["cut"], s.ctx.risky
        ),
        **grid_targets(s, raw),
    }
    for key, base in targets.items():
        for line in ("off",) if key.startswith("0|") else LINES:
            x = run(s, base, line == "on")
            c = f"{key}|{line}"
            f[c] = x.net
            gross[c] = x.weights[s.ctx.risky].sum(axis=1)
            info["books"][c] = {"turnover": x.turnover}
    if f.isna().any().any():
        raise SystemExit("a curve has a hole")
    s.b.locked(f)
    cells = [c for c in f if c.count("|") == 3 and not c.startswith("0|")]
    assert len(cells) == 54
    rest = raw["rest"]["cut"]
    for size in SIZES:
        u = size * raw["stocks"]["uncut"]
        info["risk"][f"{int(100 * size)}"] = {
            "after_score": risk_split(u, rest, s.ret),
            "before_score": risk_split(u, raw["rest_full"], s.ret),
            "before_score_252": float(
                np.mean(
                    [
                        stock_share(u.loc[d], raw["rest_full"].loc[d], s.ret, d)
                        for d in u.index
                    ]
                )
            ),
        }
    curves = ["recorded", "60/40", "SPY", "0|fixed|rest|off", *cells]
    seen, drawn = sc.score(f, curves)
    res = {
        "window": [str(f.index[0].date()), str(f.index[-1].date())],
        "sessions": len(f),
        **info,
        "numbers": seen,
        "samples": {},
        "halves": {},
        "fall_dates": {},
    }
    main_rows = ["0|fixed|rest|off", "10|fixed|rest|off", "20|fixed|rest|off", "40|fixed|rest|off"]  # fmt: skip
    for c in ["recorded", *cells, main_rows[0]]:
        res["books"][c] |= described(f, c, gross[c], res["books"][c]["turnover"], s.ctx.spread)  # fmt: skip
    for c in ("60/40", "SPY"):
        res["books"][c] = described(f, c, None, None, s.ctx.spread)
    for c in ["recorded", "60/40", "SPY", *main_rows]:
        k = res["books"][c]["k"]
        scaled = pd.DataFrame({c: f["cash"] + k * (f[c] - f["cash"])})
        res["fall_dates"][c] = sc.fall_dates(scaled, c)
    res["against_recorded"] = sc.differences(seen, drawn, [(c, "recorded") for c in main_rows])  # fmt: skip
    res["against_6040"] = sc.differences(seen, drawn, [(c, "60/40") for c in ["recorded", *main_rows]])  # fmt: skip
    everything = one_path(sc, f, curves)
    calm = one_path(sc, sc.cut_out(f, "neither"), curves)
    res["samples"] = {
        "neither": calm.T.to_dict(),
        "no_2020": one_path(sc, sc.cut_out(f, "no_2020"), curves).T.to_dict(),
    }
    for h, (a, b) in HALVES.items():
        res["halves"][h] = one_path(sc, f.loc[a:b], curves).T.to_dict()
    r_all, r_calm = mean_rank(everything.loc[cells]), mean_rank(calm.loc[cells])
    res["rank"] = {"all": r_all.to_dict(), "neither": r_calm.to_dict()}
    res["positions"] = {
        "all": position_scores(r_all),
        "neither": position_scores(r_calm),
    }
    res["worth"] = worth(drawn, seen, cells)
    res["pick"] = choose(r_all, r_calm)
    chain, rows = years_left_out(sc, f, cells)
    f["out_of_year"] = chain
    res["years_left_out"] = rows
    res["out_of_year"] = one_path(sc, f, ["out_of_year"]).loc["out_of_year"].to_dict()
    key = name(*(res["pick"][x] for x in SWITCHES))
    res["picked"] = key
    res["in_sample"] = everything.loc[key].to_dict()
    for c in ["0|fixed|rest|off", *cells]:
        x = seen[c]["vol10"]
        rc.record(
            f"book {c}",
            "stocks | sizing | trend score | VIX line",
            "Sharpe, deepest fall, Calmar, worst month at 10% volatility, 2005-09 to 2021",
            {n: round(x[n], 4) for n in FOUR},
        )
    keep = ["cash", "SPY", "60/40", "recorded", *main_rows, "out_of_year"]
    keep += [c for c in (key,) if c not in keep]
    f.index.name = "date"
    s.b.module(s.b.G120, "variants").write_gz(f[keep], OUT / "daily.csv.gz")
    (OUT / "grid.json").write_text(json.dumps(rc.clean(res), indent=1) + "\n")
    print("picked", key, "| recorded rebuilt within", info["recorded_again"])


def forecast_stage(s) -> None:
    """Part B in the book: 20 rows and the fixed one, 2011 to 2021."""
    sc, raw = s.sc, parts(s)
    runs = rc.races(s)
    nets, info = by_forecast(s, raw, runs)
    f = s.saved[["cash", "SPY", "60/40", "trend"]].rename(columns={"trend": "recorded"})  # fmt: skip
    for k, x in nets.items():
        f[k] = x.net
    f = f.loc[nets["fixed"].net.index[0] :].dropna()
    s.b.locked(f)
    keys = [k for k in nets if k != "fixed"]
    seen, drawn = sc.score(f, ["fixed", "60/40", *keys])
    pairs = [(k, "fixed") for k in keys]
    res = {
        "window": [str(f.index[0].date()), str(f.index[-1].date())],
        "numbers": seen,
        "no_2020": one_path(
            sc, sc.cut_out(f, "no_2020"), ["fixed", "60/40", *keys]
        ).T.to_dict(),
        "info": info,
        "books": {},
        "against_fixed": sc.differences(seen, drawn, pairs),
        "table_against_closes": {},
    }
    for k in ["fixed", *keys]:
        g = nets[k].weights[s.ctx.risky].sum(axis=1)
        res["books"][k] = described(f, k, g, nets[k].turnover, s.ctx.spread)
    for what in ("stocks", "book"):
        for pace in ("month", "week"):
            stem = f"{what}|{pace}"
            for a, b in (("both", "closes"), ("both", "std63"), ("closes", "std63")):
                d = sc.differences(seen, drawn, [(f"{stem}|{a}", f"{stem}|{b}")])
                res["table_against_closes"][f"{stem}|{a} - {b}"] = d[f"{stem}|{a}"]["vol10"]  # fmt: skip
    for k in ["fixed", *keys]:
        x = seen[k]["vol10"]
        rc.record(
            f"sized {k}",
            "what is sized | pace | forecast; 20% in stocks, score on the rest, no line",
            "Sharpe, deepest fall, Calmar, worst month at 10% volatility, 2011 to 2021",
            {n: round(x[n], 4) for n in FOUR},
        )
    (OUT / "sized.json").write_text(json.dumps(rc.clean(res), indent=1) + "\n")


LADDER = {  # each row adds one limit in force: stock share of the risk, per ETF, capital, drawdown
    "no limit": (False, False, False, False),
    "stocks at most 40% of the risk": (True, False, False, False),
    "and 25% per ETF": (True, True, False, False),
    "and 1.5 times the capital": (True, True, True, False),
    "and half at -10%, out at -20%": (True, True, True, True),
}


def candidate_stage(s) -> None:
    """Part D: the picked book at its real size, limit by limit, and the picking done again without each year."""
    from alpha_research.backtests.stats.sharpe_tests import deflated_sharpe_ratio
    from alpha_research.backtests.stats.spanning import spanning_alpha

    sc, raw = s.sc, parts(s)
    grid = json.loads((OUT / "grid.json").read_text())
    key, risky = grid["picked"], s.ctx.risky
    f = s.saved[["cash", "SPY", "60/40", "trend"]].rename(columns={"trend": "recorded"})  # fmt: skip
    res: dict = {"picked": key, "k": {}}
    runs = {}

    def go(label, k_, share, cap, gross, tiers, mult=1.0, skip=None):
        base, k = shaped(s, raw, k_, share, skip)
        x = real_run(s, k * base, k_.endswith("|on"), cap, gross, tiers, mult)
        runs[label] = x
        res["k"][label] = k
        return x.daily_returns.reindex(f.index)

    for label, flags in LADDER.items():
        f[label] = go(label, key, *flags)
    final = list(LADDER)[-1]
    f["candidate"] = f[final]
    for mult in (2.0, 3.0):
        f[f"cost x{mult:.0f}"] = go(f"cost x{mult:.0f}", key, *LADDER[final], mult)
    # more in stocks at the real size, without the 40% rule: what that rule is holding back
    for size in ("20", "40"):
        other = "|".join([size, *key.split("|")[1:]])
        f[f"{size}% without the 40% rule"] = go(f"{size}% without the 40% rule", other, False, True, True, True)  # fmt: skip
    chain = []
    for row in grid["years_left_out"]:
        y = row["left_out"]
        r = go(f"without {y}", row["picked"], *LADDER[final], skip=y)
        chain.append(r[(r.index.year == y) | ((y == 2006) & (r.index.year == 2005))])
    f["candidate_out_of_year"] = pd.concat(chain).reindex(f.index)
    s.b.locked(f)
    if f.isna().any().any():
        raise SystemExit("a curve has a hole")

    shown = [c for c in f if c not in ("cash",)]
    seen, drawn = sc.score(f, ["candidate", "candidate_out_of_year", "recorded", "60/40", "SPY"])  # fmt: skip
    for c in shown:
        if c not in seen:
            ex = sc.by_month((f[c] - f["cash"]).to_numpy(), f.index)[0]
            cash, mask = sc.by_month(f["cash"].to_numpy(), f.index)
            spy = sc.by_month((f["SPY"] - f["cash"]).to_numpy(), f.index)[0]
            mix = sc.by_month(f["60/40"].to_numpy(), f.index)[0]
            x = sc.numbers(ex[None], cash[None], mask[None], spy[None], mix[None])
            seen[c] = {z: {n: float(x[n][0, j]) for n in sc.NAMES} for j, z in enumerate(sc.SCALES)}  # fmt: skip
    res["numbers"] = seen
    res["halves"] = {h: one_path(sc, f.loc[a:b], shown).T.to_dict() for h, (a, b) in HALVES.items()}  # fmt: skip
    res["samples"] = {n: one_path(sc, sc.cut_out(f, n), shown).T.to_dict() for n in ("no_2020", "neither")}  # fmt: skip
    res["against"] = {
        "recorded": sc.differences(
            seen,
            drawn,
            [("candidate", "recorded"), ("candidate_out_of_year", "recorded")],
        ),
        "60/40": sc.differences(
            seen, drawn, [("candidate", "60/40"), ("candidate_out_of_year", "60/40")]
        ),
    }
    weights = {k: x.weights[risky] for k, x in runs.items()}
    res["books"] = {}
    for label, w in weights.items():
        x = runs[label]
        g = w.sum(axis=1)
        res["books"][label] = {
            "turnover": x.metrics["annual_turnover"],
            "gross_mean": float(g.mean()),
            "gross_max": float(g.max()),
            "stocks_mean": float(w[STOCKS].sum(axis=1).mean()),
            "largest_etf": float(w.max().max()),
            "over_capital": float((g > 1.0).mean()),
        }
    w = weights[final]
    sleeves = {n: [t for t in ts if t in risky] for n, ts in s.sleeves.items()}
    res["weights"] = {n: float(w[ts].sum(axis=1).mean()) for n, ts in sleeves.items()}
    res["weights_by_etf"] = w.mean().sort_values(ascending=False).to_dict()
    by_class = pd.DataFrame({n: w[ts].sum(axis=1) for n, ts in sleeves.items()})
    for c in ("candidate", "candidate_out_of_year", "recorded", "60/40", "SPY"):
        g = weights[final].sum(axis=1) if c == "candidate" else None
        t = res["books"][final]["turnover"] if c == "candidate" else None
        res["books"].setdefault(c, {})
        res["books"][c] |= described(f, c, g, t, s.ctx.spread)
    res["fall_dates"] = {c: sc.fall_dates(f, c) for c in ("candidate", "candidate_out_of_year", "recorded")}  # fmt: skip
    res["tiers"] = tier_days(f["candidate"])
    ex = f.sub(f["cash"], axis=0)
    ew = s.ret[risky].mean(axis=1).reindex(f.index) - f["cash"]
    for c in ("candidate", "candidate_out_of_year"):
        a = spanning_alpha(ex[c], {"SPY": ex["SPY"], "equal weight": ew})
        res["books"][c]["alpha"] = {k: a[k] for k in ("alpha_annual", "alpha_tstat", "r2")}  # fmt: skip
        a = spanning_alpha(ex[c], {"60/40": ex["60/40"]})
        res["books"][c]["alpha_6040"] = {k: a[k] for k in ("alpha_annual", "alpha_tstat", "r2")}  # fmt: skip
        res["books"][c]["correlation_6040"] = float(ex[c].corr(ex["60/40"]))
        res["books"][c]["deflated"] = {str(n): deflated_sharpe_ratio(ex[c].to_numpy(), n) for n in (1, 54)}  # fmt: skip
    for c in [x for x in shown if x not in ("SPY", "60/40", "recorded", "candidate")]:
        x = seen[c]["raw"]
        rc.record(
            f"candidate: {c}",
            "the picked book at its real size; each row one more limit, cost, size or year left out",
            "Sharpe, deepest fall, Calmar, worst month, volatility at the real size, 2005-09 to 2021",
            {n: round(x[n], 4) for n in [*FOUR, "vol"]},
        )
    f.index.name = "date"
    z = s.b.module(s.b.G120, "variants").write_gz
    z(f[["cash", "SPY", "60/40", "recorded", "candidate", "candidate_out_of_year"]], OUT / "candidate.csv.gz")  # fmt: skip
    by_class.index.name = "date"
    z(by_class.round(5), OUT / "candidate_weights.csv.gz")
    (OUT / "candidate.json").write_text(json.dumps(rc.clean(res), indent=1) + "\n")


def tier_days(net: pd.Series) -> dict:
    """Days the candidate spent more than 10% and 20% under its high."""
    level = (1 + net).cumprod()
    dd = level / np.maximum(level.cummax(), 1.0) - 1
    return {"under_10": float((dd <= -0.10).mean()), "under_20": float((dd <= -0.20).mean())}  # fmt: skip


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    stages = {"grid": grid_stage, "forecast": forecast_stage, "candidate": candidate_stage}  # fmt: skip
    for n in sys.argv[1:] or list(stages):
        stages[n](load_all())
