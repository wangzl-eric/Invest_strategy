# 2026-12-12: created by researcher ml-lit-basis (lead goal G114, theme base-book). Reads saved stages; no new backtest.
# 2026-12-13: SPY and the 60/40 bear the book's costs, as in the re-read beside this folder. The interactive page is
#   episode_page.py, which draws the event charts with the team's event-study module (G116).
"""Episode review of the recorded base book rp_trend_book_v1 (run d8cba4eb): the stretches that hurt.

For each stretch: what the holdings did day by day, what the book held before and after the next
rebalance, which holding lost the money, and one page that compares the stretches.

    PYTHONPATH=. python alpha_research/research/strategies/base_book_v1/episodes/episode_review.py \
        --runs-dir <data/backtest_runs of the main checkout> [--charts]

Inputs: the run's saved stages (prices, the weights in force each day, net returns) and, for the
market readings, FRED series in the lake on their observation dates. Writes episodes.json and, with
``--charts``, the figures beside this file. The charts follow the owner's event-study format
(2026-12-12): a calendar axis, a dot only on a trading day, closed days blank, lines broken there.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import textwrap
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RUN, MADE, READ = "d8cba4eb", "2026-11-04", "2026-12-13"
TD = 252
CASH = ["BIL", "SGOV"]
SLEEVES = {
    "stocks": ["SPY", "IWM", "EFA", "EEM", "EWJ"],
    "Treasuries": ["SHY", "IEF", "TLT"],
    "TIPS": ["TIP"],
    "credit and EM debt": ["LQD", "HYG", "EMB"],
    "commodities": ["GLD", "SLV", "USO", "CPER", "DBA", "GSG"],
    "cash": CASH,
}
# One stretch per row. ``peak`` is the last close before the fall, ``trough`` its low inside the
# window (both read from the book's own net returns, except where the stretch is a contrast the
# lead asked for). ``start``/``end`` bound the chart; ``phases`` are shaded. A chart stops within seven
# sessions of the next rebalance, or at the end of the fall if that is later: what came after is what
# IDEA-091 will test.
EPISODES: List[Dict[str, Any]] = [
    {
        "id": "2006-05",
        "name": "May-June 2006: gold and emerging markets unwind",
        "kind": "crowded trade unwinds",
        "start": "2006-05-10",
        "end": "2006-06-21",
        "loss": ("2006-05-11", "2006-06-14"),
        "phases": [("2006-05-10", "2006-06-14", "red", "the fall")],
        "show": ["GLD", "EFA", "EEM"],
    },
    {
        "id": "2008-09",
        "name": "September-October 2008: Lehman",
        "kind": "dash for cash",
        "start": "2008-08-29",
        "end": "2008-10-31",
        "loss": ("2008-09-15", "2008-10-31"),
        "phases": [
            ("2008-09-12", "2008-09-30", "red", "before the rebalance"),
            ("2008-09-30", "2008-10-31", "grey", "after it"),
        ],
        "show": ["TIP", "EMB", "LQD", "TLT"],
    },
    {
        "id": "2010-11",
        "name": "November 2010: bonds sell off after QE2",
        "kind": "rate shock",
        "start": "2010-11-04",
        "end": "2010-12-10",
        "loss": ("2010-11-05", "2010-11-16"),
        "phases": [("2010-11-04", "2010-11-16", "red", "the fall")],
        "show": ["TIP", "EMB", "HYG", "IEF"],
    },
    {
        "id": "2013-05",
        "name": "May-June 2013: the taper tantrum",
        "kind": "rate shock",
        "start": "2013-05-02",
        "end": "2013-06-28",
        "loss": ("2013-05-03", "2013-06-24"),
        "phases": [
            ("2013-05-02", "2013-05-31", "red", "before the rebalance"),
            ("2013-05-31", "2013-06-28", "grey", "after it"),
        ],
        "show": ["TIP", "LQD", "EMB", "HYG"],
    },
    {
        "id": "2015-08",
        "name": "August 2015: China devalues",
        "kind": "stock shock",
        "start": "2015-07-31",
        "end": "2015-09-11",
        "loss": ("2015-08-11", "2015-08-25"),
        "phases": [("2015-08-10", "2015-08-25", "red", "the fall")],
        "show": ["IWM", "EWJ", "TLT"],
    },
    {
        "id": "2018-02",
        "name": "February 2018: the volatility spike",
        "kind": "stock shock",
        "start": "2018-01-26",
        "end": "2018-03-09",
        "loss": ("2018-01-29", "2018-02-08"),
        "phases": [("2018-01-26", "2018-02-08", "red", "the fall")],
        "show": ["EFA", "EWJ", "EEM", "EMB"],
    },
    {
        "id": "2018-10",
        "name": "October 2018: stocks, credit and oil fall together",
        "kind": "stock shock",
        "start": "2018-09-28",
        "end": "2018-11-09",
        "loss": ("2018-10-01", "2018-10-31"),
        "phases": [("2018-09-28", "2018-10-31", "red", "before the rebalance")],
        "show": ["HYG", "IWM", "USO"],
    },
    {
        "id": "2019-09",
        "name": "September 2019: the bond rally reverses",
        "kind": "rate shock",
        "start": "2019-09-04",
        "end": "2019-10-10",
        "loss": ("2019-09-05", "2019-09-13"),
        "phases": [("2019-09-04", "2019-09-13", "red", "the fall")],
        "show": ["TIP", "IEF", "TLT", "LQD"],
    },
    {
        "id": "2020-03",
        "name": "March 2020: the dash for cash",
        "kind": "dash for cash",
        "start": "2020-02-19",
        "end": "2020-04-09",
        "loss": ("2020-03-09", "2020-03-18"),
        "phases": [
            (
                "2020-02-19",
                "2020-03-06",
                "grey",
                "1 flight to quality:\nstocks fall, bonds rise",
            ),
            ("2020-03-06", "2020-03-18", "red", "2 dash for cash:\neverything is sold"),
            (
                "2020-03-18",
                "2020-03-31",
                "grey",
                "3 the Fed steps in:\nprices come back",
            ),
        ],
        "show": ["TIP", "LQD", "EMB", "TLT", "GLD"],
    },
    {
        "id": "2022-01",
        "name": "January-February 2022: the first rate-rise fears",
        "kind": "rate shock",
        "start": "2021-12-31",
        "end": "2022-02-10",
        "loss": ("2022-01-03", "2022-01-31"),
        "phases": [("2021-12-31", "2022-01-31", "red", "before the rebalance")],
        "show": ["TIP", "HYG", "IEF", "GSG"],
    },
    {
        "id": "2024-10",
        "name": "October-November 2024: yields rise after the first cut",
        "kind": "rate shock",
        "start": "2024-09-27",
        "end": "2024-11-15",
        "loss": ("2024-09-30", "2024-11-15"),
        "phases": [
            ("2024-09-27", "2024-10-31", "red", "before the rebalance"),
            ("2024-10-31", "2024-11-15", "grey", "after it"),
        ],
        "show": ["TIP", "IEF", "LQD", "GLD"],
    },
]
# The longer stretches the lead named, read in full (tables only: too long for a daily chart).
LONG = {
    "2008-07 to 2009-06": ("2008-07-15", "2009-06-22"),
    "2009-12 to 2010-05": ("2009-12-03", "2010-05-20"),
    "2013-05 to 2016-03": ("2013-05-03", "2016-03-15"),
    "2015-07 to 2016-02": ("2015-07-20", "2016-02-11"),
    "2018 fourth quarter": ("2018-10-01", "2018-12-24"),
    "2022, January to October": ("2022-01-03", "2022-10-31"),
}
MACRO = ["VIXCLS", "VXVCLS", "BAA10Y", "DGS10", "DFII10", "T10YIE", "DTWEXBGS"]
LIQUIDITY = ["WRESBAL", "WTREGEN", "WALCL", "RRPONTSYD"]
INK, GRID, SHADE = "#3d3d3a", "#e4e3dd", {"grey": "#f0efec", "red": "#fde0dd"}
COLOR = (
    {  # one colour per instrument in every figure (Okabe-Ito order, the lead's example)
        "SPY": "#D55E00",
        "TLT": "#0072B2",
        "TIP": "#009E73",
        "LQD": "#E69F00",
        "EMB": "#CC79A7",
        "GLD": "#56B4E9",
        "IEF": "#5b5bd6",
        "HYG": "#8c6d31",
        "EEM": "#7b3fa0",
        "EFA": "#a8443a",
        "EWJ": "#6f8f2f",
        "IWM": "#c08a5a",
        "USO": "#4d6a6d",
        "GSG": "#4d6a6d",
    }
)


# ---------------------------------------------------------------------------
# data
# ---------------------------------------------------------------------------


def load_run(runs_dir: Path) -> Dict[str, Any]:
    """The saved stages: total-return prices, the weights in force each day, net returns."""
    stage = runs_dir / RUN / "stages"
    prices = pd.read_parquet(stage / "01_data/prices.parquet")
    weights = pd.read_parquet(stage / "05_portfolio/effective_weights.parquet")
    net = pd.read_parquet(stage / "05_portfolio/vectorized_returns.parquet")["net"]
    replay = pd.read_parquet(stage / "05b_native/native_returns_design.parquet")["net"]
    cash = pd.read_parquet(stage / "01_data/rf_daily.parquet")["rf"].reindex(net.index)
    ret = prices.pct_change(fill_method=None)
    parts = weights * ret.reindex(weights.index)[weights.columns]
    return {
        "prices": prices,
        "ret": ret.reindex(net.index),
        "weights": weights,
        "net": net,
        "replay": replay,
        "cash": cash.fillna(0.0),
        "parts": parts,
    }


def benchmarks(runs_dir: Path) -> Dict[str, pd.Series]:
    """SPY and the 60/40 with the book's costs, from the re-read beside this folder, so the two pages agree."""
    path = HERE.parent / "reread/reread_rp_trend_book.py"
    spec = importlib.util.spec_from_file_location("reread_rp_trend_book", path)
    reread = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reread)
    return reread.load_series(runs_dir, RUN)


def load_macro() -> pd.DataFrame:
    """FRED series on their observation dates (what markets showed that day, not what was known)."""
    import duckdb

    from alpha_research.quant_data.qconfig import QuantDataSettings

    lake = QuantDataSettings.from_env().data_lake_root
    root = lake / "clean/fred/macro/global/native"
    ids = ",".join(f"'{s}'" for s in MACRO + LIQUIDITY)
    frame = (
        duckdb.connect()
        .execute(
            "select date, series_id, value from read_parquet("
            f"'{root}/**/*.parquet', hive_partitioning=true) where series_id in ({ids}) "
            "and date <= '2025-09-30'"
        )
        .df()
    )
    frame["date"] = pd.to_datetime(frame["date"])
    return frame.pivot_table(index="date", columns="series_id", values="value")


# ---------------------------------------------------------------------------
# numbers
# ---------------------------------------------------------------------------


def total(r: pd.Series) -> float:
    return float((1 + r).prod() - 1)


def rebalances(weights: pd.DataFrame) -> pd.DatetimeIndex:
    """Sessions on which the weights in force changed (the book trades at that day's open)."""
    moved = weights.diff().abs().sum(axis=1)
    return moved.index[moved > 1e-6]


def skipped_rebalances(weights: pd.DataFrame) -> pd.DatetimeIndex:
    """First sessions of a month on which the book traded nothing: the fault goal G126 found.

    One newly listed ETF with too short a history stopped the whole book's rebalance, so every
    old target stayed in force for that month.
    """
    month = weights.index.to_period("M")
    first = pd.Series(weights.index, index=weights.index).groupby(month).min()
    return pd.DatetimeIndex(first.iloc[1:]).difference(rebalances(weights))


def stale_sessions(weights: pd.DataFrame, a: str, b: str) -> List[int]:
    """[sessions from a to b that fall in a month whose rebalance was skipped, all sessions]."""
    days = weights.loc[a:b].index
    months = skipped_rebalances(weights).to_period("M")
    return [int(days.to_period("M").isin(months).sum()), len(days)]


def deepest_falls(net: pd.Series, n: int = 10) -> List[Dict[str, Any]]:
    """The n deepest falls from a high to the low before the next new high."""
    level = (1 + net).cumprod()
    high = level.cummax()
    under = level < high
    out = []
    for _, run in level[under].groupby((~under).cumsum()[under]):
        low = run.idxmin()
        top = level.loc[: run.index[0]].iloc[:-1]
        start = top.index[-1] if len(top) else run.index[0]
        later = level.loc[run.index[-1] :].iloc[1:]
        out.append(
            {
                "high": str(start.date()),
                "low": str(low.date()),
                "depth": float(run.min() / high.loc[low] - 1),
                "sessions_down": int(net.index.get_loc(low) - net.index.get_loc(start)),
                "new_high": str(later.index[0].date()) if len(later) else None,
            }
        )
    return sorted(out, key=lambda x: x["depth"])[:n]


def at_ten_percent(r: pd.Series, cash: pd.Series) -> pd.Series:
    """The stream at 10% volatility: cash + k x (return - cash), one k for the whole history."""
    excess = r - cash
    return cash + 0.10 / (excess.std() * np.sqrt(TD)) * excess


def step(series: pd.Series, a: str, b: str) -> Optional[List[float]]:
    """The last value on or before ``a`` and on or before ``b`` (weekly series included)."""
    s = series.dropna()
    if s.empty or s.index[0] > pd.Timestamp(a):
        return None
    return [float(s.loc[:a].iloc[-1]), float(s.loc[:b].iloc[-1])]


def read_episode(
    d: Dict[str, Any], macro: pd.DataFrame, ep: Dict[str, Any]
) -> Dict[str, Any]:
    net, weights, ret, parts = d["net"], d["weights"], d["ret"], d["parts"]
    a, b = (pd.Timestamp(x) for x in ep["loss"])
    window = net.loc[a:b]
    before = net.index[net.index < a][-1]
    moves = rebalances(weights)
    last, following = moves[moves <= a][-1], moves[moves > a][0]
    seen = net.index[net.index < last][
        -1
    ]  # the close the last rebalance was decided on
    level = (1 + net).cumprod()
    after = level.loc[b:]
    back = after.index[after >= level.loc[before]]
    contribution = parts.loc[a:b].sum()
    losers = contribution.nsmallest(4).index.tolist()
    vol = ret.rolling(63).std() * np.sqrt(TD)
    held = weights.loc[a]
    held = held[(held > 0.005) & ~held.index.isin(CASH)].index
    moved = {t: total(ret.loc[a:b, t].dropna()) for t in held}
    out = {
        "id": ep["id"],
        "name": ep["name"],
        "kind": ep["kind"],
        "loss_window": [str(a.date()), str(b.date())],
        "sessions": int(len(window)),
        "book": total(window),
        "book_replay": total(d["replay"].loc[a:b]),
        "sixty_forty": total(d["mix"].loc[a:b]),
        "spy": total(d["spy"].loc[a:b]),
        "at_10pct_volatility": {
            k: total(d["scaled"][k].loc[a:b]) for k in ("book", "sixty_forty", "spy")
        },
        "last_rebalance": str(last.date()),
        "next_rebalance": str(following.date()),
        "worst_holding_month": worst_holding_month(net, moves, a, b),
        "sessions_to_recover": (
            int(net.index.get_loc(back[0]) - net.index.get_loc(b))
            if len(back)
            else None
        ),
        "recovered_on": str(back[0].date()) if len(back) else None,
        "contribution": {
            k: float(v)
            for k, v in contribution.sort_values().items()
            if abs(v) >= 0.0001
        },
        "by_sleeve": {k: float(contribution[v].sum()) for k, v in SLEEVES.items()},
        "rest": float(window.sum() - contribution.sum()),
        "weights_before": weight_table(weights.loc[a]),
        "weights_after": weight_table(weights.loc[following]),
        "held_returns": moved,
        "holdings_that_fell": [
            int(sum(v < 0 for v in moved.values())),
            int(len(moved)),
        ],
        "volatility": {
            t: {
                "seen_at_rebalance": float(vol.loc[seen, t]),
                "in_the_window": float(ret.loc[a:b, t].std() * np.sqrt(TD)),
            }
            for t in losers
            if np.isfinite(vol.loc[seen, t])
        },
        "asset_returns": {
            t: total(ret.loc[a:b, t])
            for t in ("SPY", "TLT", "IEF", "TIP", "LQD", "HYG", "EMB", "GLD", "GSG")
            if ret.loc[a:b, t].notna().all()
        },
    }
    out["against_model"] = against_model(d, out["worst_holding_month"], a, b)
    out["market"] = market(macro, before, b, seen)
    return out


def weight_table(row: pd.Series) -> Dict[str, float]:
    """The weights in force, with everything not in a risky ETF as cash (below 0: borrowed)."""
    w = {k: float(v) for k, v in row.items() if v > 0.0005 and k not in CASH}
    w["cash"] = 1.0 - sum(w.values())
    return dict(sorted(w.items(), key=lambda kv: -kv[1]))


def worst_holding_month(
    net: pd.Series, moves: pd.DatetimeIndex, a: pd.Timestamp, b: pd.Timestamp
) -> Dict[str, Any]:
    """The holding period, from one rebalance to the next, that holds most of the loss."""
    window = net.loc[a:b]
    period = pd.Series(
        [moves[moves <= day][-1] for day in window.index], index=window.index
    )
    by = {k: total(g) for k, g in window.groupby(period)}
    start = min(by, key=by.get)
    later = moves[moves > start]
    return {
        "set_on": str(start.date()),
        "until": str(later[0].date()) if len(later) else None,
        "loss": by[start],
        "share": by[start] / total(window),
        "periods": len(by),
    }


def against_model(
    d: Dict[str, Any], month: Dict[str, Any], a: pd.Timestamp, b: pd.Timestamp
) -> Dict[str, Any]:
    """The worst holding month's loss in units of what the last 63 sessions had shown.

    One "normal move" is one standard deviation over the same number of sessions. The loss in normal
    moves of the book is the holdings' average move (in their own normal moves, weighted by risk)
    divided by the share of their separate risks the book expected to keep after they offset each other.
    """
    net, ret = d["net"], d["ret"]
    start, until = pd.Timestamp(month["set_on"]), pd.Timestamp(month["until"])
    days = net.index[
        (net.index >= max(a, start)) & (net.index <= b) & (net.index < until)
    ]
    w = d["weights"].loc[days[0]]
    w = w[(w > 0.0005) & ~w.index.isin(CASH)]
    seen = net.index[net.index < start][-1]
    past = ret.loc[:seen, w.index].tail(63)
    inside = ret.loc[days, w.index]
    sigma, cov, n = past.std(), past.cov(), len(days)
    risk, moved = w * sigma, inside.sum()
    book = float(np.sqrt(w @ cov @ w))
    loss = float((w * moved).sum())
    return {
        "sessions": n,
        "loss": loss,
        "book_volatility_seen": book * float(np.sqrt(TD)),
        "loss_in_normal_moves": loss / (book * np.sqrt(n)),
        "average_holding_move": float((w * moved).sum() / (risk.sum() * np.sqrt(n))),
        "risk_kept_after_offsets": float(book / risk.sum()),
        "volatility_now_over_seen": float((w * inside.std()).sum() / risk.sum()),
        "fell": [int((moved < 0).sum()), int(len(w))],
    }


def market(
    macro: pd.DataFrame, before: pd.Timestamp, end: pd.Timestamp, seen: pd.Timestamp
) -> Dict[str, Any]:
    """What the market showed: at the close before the fall and at its end."""
    a, b = str(before.date()), str(end.date())
    pair = macro[["VIXCLS", "VXVCLS"]].dropna()
    ratio = pair["VIXCLS"] / pair["VXVCLS"]
    out: Dict[str, Any] = {
        k: step(macro[s], a, b)
        for k, s in {
            "vix": "VIXCLS",
            "baa_spread": "BAA10Y",
            "ten_year": "DGS10",
            "real_ten_year": "DFII10",
            "breakeven": "T10YIE",
            "dollar": "DTWEXBGS",
            "reserves_bn": "WRESBAL",
            "treasury_account_bn": "WTREGEN",
            "fed_assets_bn": "WALCL",
            "overnight_rrp_bn": "RRPONTSYD",
        }.items()
    }
    for k in ("reserves_bn", "treasury_account_bn", "fed_assets_bn"):
        out[k] = None if out[k] is None else [x / 1000.0 for x in out[k]]
    if len(ratio.loc[:seen]) == 0:
        out["vix_over_vix3m"] = None
        return out
    inside = ratio.loc[before - pd.Timedelta(days=20) : end]
    inverted = inside.index[inside > 1]
    out["vix_over_vix3m"] = {
        "at_last_rebalance": float(ratio.loc[:seen].iloc[-1]),
        "before_the_fall": float(ratio.loc[:before].iloc[-1]),
        "highest": float(ratio.loc[before:end].max()),
        "first_inverted": str(inverted[0].date()) if len(inverted) else None,
        "inverted_sessions": int((ratio.loc[before:end] > 1).sum()),
    }
    return out


def run(runs_dir: Path) -> Dict[str, Any]:
    d = load_run(runs_dir)
    both = benchmarks(runs_dir)
    d["mix"], d["spy"] = both["sixty_forty"], both["spy"]
    d["scaled"] = {
        "book": at_ten_percent(d["net"], d["cash"]),
        "sixty_forty": at_ten_percent(d["mix"], d["cash"]),
        "spy": at_ten_percent(d["spy"], d["cash"]),
    }
    macro = load_macro()
    out: Dict[str, Any] = {
        "label": f"re-read of the saved stages of recorded run {RUN} (made {MADE})",
        "deepest_falls": deepest_falls(d["net"]),
        "deepest_falls_replay": deepest_falls(d["replay"]),
        "episodes": [read_episode(d, macro, ep) for ep in EPISODES],
        "long": {},
    }
    for name, (a, b) in LONG.items():
        out["long"][name] = {
            "window": [a, b],
            "sessions": int(len(d["net"].loc[a:b])),
            "book": total(d["net"].loc[a:b]),
            "sixty_forty": total(d["mix"].loc[a:b]),
            "spy": total(d["spy"].loc[a:b]),
            "at_10pct_volatility": {
                k: total(v.loc[a:b]) for k, v in d["scaled"].items()
            },
            "mean_cash_weight": float(
                1.0 - d["weights"].loc[a:b].drop(columns=CASH).sum(axis=1).mean()
            ),
            "by_sleeve": {
                k: float(d["parts"].loc[a:b, v].sum().sum()) for k, v in SLEEVES.items()
            },
        }
    w, tenth = d["weights"], out["deepest_falls"][9]
    skipped = skipped_rebalances(w)
    out["skipped_rebalances"] = {
        "found_by": "goal G126, PR #290, 2026-12-13",
        "months": [str(p) for p in skipped.to_period("M")],
        "monthly_decisions": int(w.index.to_period("M").nunique()),
        "stale_sessions_of_all": {
            "whole history": stale_sessions(w, w.index[0], w.index[-1]),
            "falls": {
                e["id"]: stale_sessions(w, *e["loss_window"]) for e in out["episodes"]
            },
            "long": {
                k: stale_sessions(w, *x["window"]) for k, x in out["long"].items()
            },
            "2006-05, start of the fall to the new high": stale_sessions(
                w,
                out["episodes"][0]["loss_window"][0],
                out["episodes"][0]["recovered_on"],
            ),
            "tenth-deepest fall": stale_sessions(
                w,
                str((pd.Timestamp(tenth["high"]) + pd.Timedelta(days=1)).date()),
                tenth["low"],
            ),
        },
    }
    return out, d, macro


# ---------------------------------------------------------------------------
# charts, in the owner's event-study format
# ---------------------------------------------------------------------------


def _style(ax) -> None:
    ax.set_facecolor("white")
    ax.tick_params(colors=INK, length=0, labelsize=8.5)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#c3c2b7")


def _spread(values: List[float], gap: float) -> List[float]:
    """Label heights at least ``gap`` apart, as close to the values as that allows."""
    order = np.argsort(values)
    y = [values[i] for i in order]
    for _ in range(200):
        moved = False
        for i in range(len(y) - 1):
            short = gap - (y[i + 1] - y[i])
            if short > 1e-9:
                y[i] -= short / 2
                y[i + 1] += short / 2
                moved = True
        if not moved:
            break
    out = [0.0] * len(values)
    for rank, i in enumerate(order):
        out[i] = y[rank]
    return out


def episode_chart(d: Dict[str, Any], ep: Dict[str, Any], e: Dict[str, Any]) -> Path:
    """Prices of what it held, what it held, and which holding lost the money."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    start, end = pd.Timestamp(ep["start"]), pd.Timestamp(ep["end"])
    sessions = d["net"].loc[start:end].index
    days = pd.date_range(start, end, freq="D")
    closed = [x for x in days if x not in sessions]
    where = {x: i for i, x in enumerate(days)}

    fig = plt.figure(figsize=(13.5, 10.4), facecolor="white")
    grid = fig.add_gridspec(
        2, 2, height_ratios=[1.35, 1], hspace=0.42, wspace=0.24, width_ratios=[1, 1]
    )
    ax = fig.add_subplot(grid[0, :])
    for a, b, shade, _ in ep["phases"]:
        ax.axvspan(
            where[pd.Timestamp(a)], where[pd.Timestamp(b)], color=SHADE[shade], zorder=0
        )
    for x in closed:
        ax.axvspan(where[x] - 0.5, where[x] + 0.5, color="white", zorder=1)

    def level(r: pd.Series) -> pd.Series:
        grown = (1 + r.loc[start:end].iloc[1:]).cumprod() * 100
        return pd.concat([pd.Series(100.0, index=sessions[:1]), grown])

    lines = [
        (level(d["ret"][t]), COLOR[t], t, 1.4, "-") for t in ep["show"] if t != "SPY"
    ]
    lines += [
        (level(d["spy"]), COLOR["SPY"], "SPY buy and hold", 1.4, "-"),
        (level(d["mix"]), "#6b6b66", "60/40", 1.8, "--"),
        (level(d["net"]), "black", "the book", 2.4, "-"),
    ]
    missing = {}
    for s, color, name, width, dash in lines:
        missing[name] = int(s.reindex(sessions).isna().sum())
        ax.plot(
            range(len(days)),
            s.reindex(
                days
            ).values,  # no value on a closed day, so the line breaks there
            color=color,
            lw=width,
            ls=dash,
            marker="o",
            ms=3.4 if name.startswith("the book") else 2.6,
            zorder=4 if name.startswith("the book") else 3,
        )
    lo, hi = ax.get_ylim()
    last = [float(s.dropna().iloc[-1]) for s, *_ in lines]
    for (s, color, name, *_), y, v in zip(
        lines, _spread(last, (hi - lo) * 0.052), last
    ):
        ax.annotate(
            f"{name}: {v:.1f}",
            (where[s.dropna().index[-1]], v),
            xytext=(len(days) + 0.4, y),
            textcoords="data",
            va="center",
            fontsize=8.8,
            color=INK,
            fontweight="bold" if name.startswith("the book") else "normal",
            arrowprops={"arrowstyle": "-", "color": color, "lw": 1.6},
        )
    for a, b, _, text in ep["phases"]:
        ax.text(
            (where[pd.Timestamp(a)] + where[pd.Timestamp(b)]) / 2,
            hi + (hi - lo) * 0.015,
            text,
            ha="center",
            va="bottom",
            fontsize=8.6,
            color=INK,
        )
    for x in rebalances(d["weights"]):
        if start < x <= end:
            ax.axvline(where[x], color="#8a8a84", ls=":", lw=1.1, zorder=2)
            ax.text(
                where[x] + 0.25,
                lo,
                f"rebalance, {x:%-d %b}",
                fontsize=8,
                color=INK,
                va="bottom",
                rotation=90,
            )
    ax.set_ylim(lo, hi)
    ax.set_xlim(-0.8, len(days) - 0.2)
    ax.set_xticks(range(len(days)))
    ax.set_xticklabels([f"{x:%a %-d %b}" for x in days], rotation=90, fontsize=6.6)
    _style(ax)
    for label, x in zip(ax.get_xticklabels(), days):
        label.set_color("#b5b4ad" if x in closed else INK)
    ax.set_ylabel(f"total return, {start:%-d %b %Y} = 100, linear scale", color=INK)
    ax.grid(axis="y", color=GRID, lw=0.7, zorder=0)

    left = fig.add_subplot(grid[1, 0])
    was, now = dict(e["weights_before"]), dict(e["weights_after"])
    names = [k for k in {**was, **now} if max(was.get(k, 0), now.get(k, 0)) >= 0.004]
    names.sort(key=lambda k: -max(was.get(k, 0.0), now.get(k, 0.0)))
    small = names[10:]
    if (
        len(small) > 1
    ):  # the smallest holdings as one bar, so every label stays readable
        other = f"{len(small)} others"
        for table in (was, now):
            table[other] = sum(table.get(k, 0.0) for k in small)
        names = names[:10] + [other]
    y = np.arange(len(names))
    for shift, table, color, label in (
        (
            -0.2,
            was,
            "#4d4d4a",
            f"in force on {pd.Timestamp(e['loss_window'][0]):%-d %b}",
        ),
        (
            0.2,
            now,
            "#b9b8b0",
            f"after the {pd.Timestamp(e['next_rebalance']):%-d %b} rebalance",
        ),
    ):
        values = [100 * table.get(k, 0.0) for k in names]
        left.barh(y + shift, values, height=0.36, color=color, label=label)
        for i, v in enumerate(values):
            left.text(
                max(v, 0) + 0.6,
                i + shift,
                f"{v:.1f}",
                va="center",
                fontsize=7.4,
                color=INK,
            )
    left.set_yticks(y, names)
    left.invert_yaxis()
    left.set_xlim(min(0, min(100 * was["cash"], 100 * now["cash"]) - 3), None)
    left.set_xlabel("weight, % of the book", color=INK, fontsize=9)
    left.legend(frameon=False, fontsize=8.5, loc="lower right", labelcolor=INK)
    left.set_title("What the book held", loc="left", fontsize=10.5, color=INK)
    _style(left)

    right = fig.add_subplot(grid[1, 1])
    parts = {k: 100 * v for k, v in e["contribution"].items() if abs(v) >= 0.0003}
    parts = dict(sorted(parts.items(), key=lambda kv: kv[1]))
    right.barh(
        list(parts),
        list(parts.values()),
        color=[COLOR.get(k, "#8f8f89") for k in parts],
    )
    for i, v in enumerate(parts.values()):
        right.annotate(
            f"{v:+.2f}",
            (v, i),
            xytext=(-4 if v < 0 else 4, 0),
            textcoords="offset points",
            ha="right" if v < 0 else "left",
            va="center",
            fontsize=7.8,
            color=INK,
        )
    span = max(parts.values()) - min(0, min(parts.values()))
    right.set_xlim(
        min(parts.values()) - 0.14 * span, max(0, max(parts.values())) + 0.14 * span
    )
    right.axvline(0, color=INK, lw=0.8)
    right.set_xlabel(
        "percentage points of the book (weight x return, summed)", color=INK, fontsize=9
    )
    a, b = (pd.Timestamp(x) for x in e["loss_window"])
    right.set_title(
        f"Where the {100 * e['book']:+.2f}% of {a:%-d %b} to {b:%-d %b} came from",
        loc="left",
        fontsize=10.5,
        color=INK,
    )
    _style(right)

    gaps = {k: v for k, v in missing.items() if v}
    fig.suptitle(
        f"{ep['name']}\nDAILY on a calendar axis, {start:%-d %b %Y} to {end:%-d %b %Y}: {len(days)} calendar "
        f"days, {len(sessions)} trading days = {len(sessions)} dots per line.\nClosed days (white bands, grey "
        "labels) have no dot and the line is broken there.",
        x=0.06,
        y=0.985,
        ha="left",
        fontsize=10.5,
        color=INK,
    )
    foot = (
        "Assumptions: the book is net of IBKR Tiered commissions and 5 bp slippage, rebalanced monthly on data up "
        "to the day before, filled at the next session's open. The 60/40 is 60% SPY and 40% IEF, reset at each "
        "month's first session; it and SPY bear the same costs. The other ETF lines are total returns. "
        f"Source: saved stages of recorded run {RUN} (rp_trend_book_v1, vectorized "
        f"screen, made {MADE}, data to 2025-03-25), as run, not scaled. Re-read on {READ}; no new backtest. "
        f"Missing values on trading days: {gaps or 'none'}."
    )
    fig.text(
        0.06,
        0.012,
        "\n".join(textwrap.wrap(foot, 205)),
        fontsize=7.8,
        color=INK,
        va="bottom",
    )
    fig.subplots_adjust(left=0.06, right=0.88, top=0.885, bottom=0.12)
    out = HERE / f"episode_{ep['id']}.png"
    fig.savefig(out, dpi=105)
    plt.close(fig)
    return out


KIND_COLOR = {
    "dash for cash": "#257de0",
    "rate shock": "#f47230",
    "stock shock": "#00b894",
    "crowded trade unwinds": "#6a4ce2",
}
SLEEVE_COLOR = {
    "TIPS": "#257de0",
    "credit and EM debt": "#f47230",
    "stocks": "#00b894",
    "commodities": "#f2a600",
    "Treasuries": "#ee7fac",
}


def cash_words(e: Dict[str, Any]) -> str:
    cash = 100 * e["weights_before"]["cash"]
    return (
        f"{cash:.0f}% in cash before it"
        if cash >= 0
        else f"{-cash:.0f}% borrowed before it"
    )


def compare_chart(d: Dict[str, Any], rows: List[Dict[str, Any]]) -> Path:
    """One page: how deep, at the same risk as the 60/40, and which sleeve lost the money."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    rows = sorted(rows, key=lambda e: e["book"], reverse=True)
    names = [f"{e['id']}  {e['kind']}\n{cash_words(e)}" for e in rows]
    y = np.arange(len(rows))
    fig, (left, mid, right) = plt.subplots(
        1,
        3,
        figsize=(14.5, 6.6),
        sharey=True,
        gridspec_kw={"width_ratios": [1, 1.15, 1]},
    )
    for i, e in enumerate(rows):
        left.barh(i, 100 * e["book"], color=KIND_COLOR[e["kind"]], height=0.62)
        left.text(
            100 * e["book"] - 0.1,
            i,
            f"{100 * e['book']:.2f}",
            ha="right",
            va="center",
            fontsize=8.5,
            color=INK,
        )
    left.set_xlim(-8.6, 0.3)
    left.set_title(
        "1. The book as run (2.6% volatility)", loc="left", fontsize=10, color=INK
    )
    left.set_xlabel("return over the stretch, %", color=INK, fontsize=9)
    left.set_yticks(y, names)
    marks = (
        ("sixty_forty", "60/40", "#8f8f89", "s"),
        ("spy", "SPY buy and hold", "#D55E00", "D"),
        ("book", "the book", "black", "o"),
    )
    for i, e in enumerate(rows):
        scaled = [100 * e["at_10pct_volatility"][k] for k, *_ in marks]
        mid.plot([min(scaled), max(scaled)], [i, i], color="#d5d4cc", lw=2, zorder=1)
    for key, label, color, shape in marks:
        mid.plot(
            [100 * e["at_10pct_volatility"][key] for e in rows],
            y,
            ls="none",
            marker=shape,
            color=color,
            ms=8 if key == "book" else 6.5,
            label=label,
            zorder=3 if key == "book" else 2,
        )
    mid.axvline(0, color=INK, lw=0.8)
    mid.legend(frameon=False, fontsize=8.5, loc="lower left", labelcolor=INK)
    mid.set_title(
        "2. All three at 10% volatility a year", loc="left", fontsize=10, color=INK
    )
    mid.set_xlabel("return over the stretch, %", color=INK, fontsize=9)
    for i, e in enumerate(rows):
        base = 0.0
        for sleeve, color in SLEEVE_COLOR.items():
            v = 100 * min(e["by_sleeve"][sleeve], 0.0)
            right.barh(
                i,
                v,
                left=base,
                color=color,
                height=0.62,
                edgecolor="white",
                lw=1.2,
                label=sleeve if i == 0 else None,
            )
            base += v
    right.legend(frameon=False, fontsize=8.5, loc="lower left", labelcolor=INK)
    right.set_title(
        "3. Which sleeves lost it (losses only)", loc="left", fontsize=10, color=INK
    )
    right.set_xlabel("percentage points of the book, as run", color=INK, fontsize=9)
    for ax in (left, mid, right):
        _style(ax)
        ax.grid(axis="x", color=GRID, lw=0.7)
        ax.set_axisbelow(True)
    fig.suptitle(
        "At the same volatility the book lost more than a 60/40 when a shock came out of a calm market, and no more "
        "than it when the trend gate had already cut what fell",
        x=0.01,
        ha="left",
        fontsize=11.5,
        color=INK,
    )
    foot = (
        f"Each row is one fall, from the last close before it to its low (dates in the table). Source: saved stages of "
        f"recorded run {RUN} (rp_trend_book_v1, made {MADE}), net of IBKR Tiered commissions and 5 bp slippage, monthly "
        "rebalance, next-open fills; SPY and the 60/40 (reset monthly) bear the same costs. Panel 2 scales "
        "each stream's return over cash by one constant for the whole 2005-2025 history (the book 3.9 times, the 60/40 "
        f"0.9, SPY 0.5); a comparison after the fact, not a sizing. Re-read on {READ}; no new backtest."
    )
    fig.text(
        0.01,
        0.01,
        "\n".join(textwrap.wrap(foot, 210)),
        fontsize=8,
        color=INK,
        va="bottom",
    )
    fig.tight_layout(rect=[0, 0.075, 1, 0.97])
    out = HERE / "compare.png"
    fig.savefig(out, dpi=115)
    plt.close(fig)
    return out


# ---------------------------------------------------------------------------
# the page
# ---------------------------------------------------------------------------


def pc(x: float, digits: int = 2) -> str:
    return f"{round(100 * x, digits) + 0.0:.{digits}f}%"  # + 0.0 turns -0.0 into 0.0


def readings(o: Dict[str, Any]) -> Dict[str, str]:
    """The economic reading of each stretch; every number comes from episodes.json."""
    e = {row["id"]: row for row in o["episodes"]}

    def r(i: str, t: str) -> str:
        return pc(e[i]["asset_returns"][t], 1)

    def m(i: str, k: str) -> List[str]:
        return [f"{v:.2f}" for v in e[i]["market"][k]]

    def w(i: str, *names: str, after: bool = False) -> str:
        table = e[i]["weights_after" if after else "weights_before"]
        return f"{100 * sum(table.get(n, 0.0) for n in names):.1f}%"

    def lost(i: str, t: str) -> str:
        return f"{100 * e[i]['contribution'][t]:.2f}"

    def vol(i: str, t: str) -> str:
        v = e[i]["volatility"][t]
        return f"{100 * v['seen_at_rebalance']:.1f}% to {100 * v['in_the_window']:.1f}%"

    stocks = ("SPY", "IWM", "EFA", "EEM", "EWJ")
    x20, x08 = e["2020-03"], e["2008-09"]
    return {
        "2020-03": (
            "**Who sold, and why.** Funds and companies that needed cash sold what they could sell, which was the "
            "good paper: investment-grade credit, TIPS, emerging-market debt, then Treasuries and gold (Haddad, "
            f"Moreira & Muir 2021; Vissing-Jorgensen 2021). The 10-year real yield rose from {m('2020-03', 'real_ten_year')[0]}% to "
            f"{m('2020-03', 'real_ten_year')[1]}% while breakeven inflation fell from {m('2020-03', 'breakeven')[0]}% to "
            f"{m('2020-03', 'breakeven')[1]}%. That pair is the mark of a sale for cash, not of a new view on inflation.\n\n"
            f"**What the book held.** Stocks were {w('2020-03', *stocks)}: the gate had cut them. But "
            f"{w('2020-03', 'TIP', 'LQD', 'HYG', 'EMB')} sat in TIPS, credit and EM debt, sized on how calm they had been. "
            f"TIP's volatility went from {vol('2020-03', 'TIP')} a year, LQD's from {vol('2020-03', 'LQD')}, EMB's from "
            f"{vol('2020-03', 'EMB')}.\n\n"
            "**Could the rule have known?** Not this rule. Its trend signals on bonds were still up and it looks once a "
            f"month. The market did show it: VIX was above VIX3M from {x20['market']['vix_over_vix3m']['first_inverted']}, and "
            f"the ratio was {x20['market']['vix_over_vix3m']['at_last_rebalance']:.2f} at the close the 2 March weights were decided on.\n\n"
            f"**What it did next.** The 1 April rebalance cut credit and EM debt from {w('2020-03', 'LQD', 'HYG', 'EMB')} to "
            f"{w('2020-03', 'LQD', 'HYG', 'EMB', after=True)} and TIPS from {w('2020-03', 'TIP')} to {w('2020-03', 'TIP', after=True)}, two weeks "
            f"after the low. The book was back at its 6 March level on {x20['recovered_on']}."
        ),
        "2008-09": (
            "**Who sold, and why.** The same kind of selling as 2020, after Lehman failed on 15 September. "
            f"TIP lost {r('2008-09', 'TIP')}, LQD {r('2008-09', 'LQD')}, HYG {r('2008-09', 'HYG')}, EMB {r('2008-09', 'EMB')}; the real yield rose from "
            f"{m('2008-09', 'real_ten_year')[0]}% to {m('2008-09', 'real_ten_year')[1]}% and the breakeven fell from "
            f"{m('2008-09', 'breakeven')[0]}% to {m('2008-09', 'breakeven')[1]}%. Campbell, Shiller & Viceira (2009) trace part "
            "of the TIPS move to large positions unwound after Lehman.\n\n"
            f"**What the book held.** The crisis was already a year old, so the gate had cut stocks to {w('2008-09', *stocks)} and "
            f"credit to {w('2008-09', 'LQD', 'HYG')}, with {w('2008-09', 'cash')} in cash. The rest was the same trap in a smaller size: "
            f"TIPS {w('2008-09', 'TIP')} and EM debt {w('2008-09', 'EMB')}.\n\n"
            f"**Could the rule have known?** VIX was below VIX3M when the 2 September weights were set (ratio "
            f"{x08['market']['vix_over_vix3m']['at_last_rebalance']:.2f}) and above it from {x08['market']['vix_over_vix3m']['first_inverted']}, "
            "four sessions before the fall.\n\n"
            f"**What it did next.** The 1 October rebalance took TIPS and EM debt to zero and cash to {w('2008-09', 'cash', after=True)}; "
            "October then cost almost nothing."
        ),
        "2006-05": (
            "**Who sold, and why.** Investors who had borrowed to buy commodities and emerging markets unwound as central "
            f"banks kept raising rates. Gold fell {r('2006-05', 'GLD')} and SPY {r('2006-05', 'SPY')}, while Treasuries rose "
            f"(TLT {r('2006-05', 'TLT')}) and the Baa spread hardly moved ({m('2006-05', 'baa_spread')[0]} to {m('2006-05', 'baa_spread')[1]} points). "
            "A crowded trade came apart; credit and funding did not.\n\n"
            f"**What the book held.** Gold was the only commodity ETF in the universe in 2006, so the whole commodity "
            f"sleeve's risk sat in it, at {w('2006-05', 'GLD')}. It cost {lost('2006-05', 'GLD')} of the {100 * e['2006-05']['book']:.2f} points.\n\n"
            f"**Could the rule have known?** No. Gold's trend was strongly up and VIX was {m('2006-05', 'vix')[0]}. "
            "VIX3M data start in December 2007."
        ),
        "2010-11": (
            f"**Who sold, and why.** Yields rose after the Fed announced its second bond-buying round on 3 November: the 10-year "
            f"from {m('2010-11', 'ten_year')[0]}% to {m('2010-11', 'ten_year')[1]}%, the real yield from {m('2010-11', 'real_ten_year')[0]}% to "
            f"{m('2010-11', 'real_ten_year')[1]}%. Every one of the 16 holdings fell.\n\n"
            f"**What the book held.** Only {w('2010-11', 'cash')} in cash; TIPS {w('2010-11', 'TIP')}, credit and EM debt "
            f"{w('2010-11', 'LQD', 'HYG', 'EMB')}. Each holding moved about two of its own normal moves, which is nothing special. "
            "The loss was large because they all moved the same way.\n\n"
            "**Could the rule have known?** VIX never rose above VIX3M. A stress gate on volatility would have been silent."
        ),
        "2013-05": (
            "**Who sold, and why.** On 22 May the Fed's chair said bond purchases could be reduced in the coming meetings. "
            f"The 10-year real yield went from {m('2013-05', 'real_ten_year')[0]}% to {m('2013-05', 'real_ten_year')[1]}%. EMB lost "
            f"{r('2013-05', 'EMB')}, TLT {r('2013-05', 'TLT')}, TIP {r('2013-05', 'TIP')}, gold {r('2013-05', 'GLD')}; SPY only {r('2013-05', 'SPY')}.\n\n"
            f"**What the book held.** TIPS {w('2013-05', 'TIP')} and credit with EM debt {w('2013-05', 'LQD', 'HYG', 'EMB')}. "
            f"{100 * e['2013-05']['worst_holding_month']['share']:.0f}% of the loss came in May, before the 3 June rebalance moved "
            f"{w('2013-05', 'cash', after=True)} to cash.\n\n"
            "**Could the rule have known?** VIX was above VIX3M on one day of the window. This is the second kind of "
            "'everything falls': the discount rate rises and all that has duration falls together, without panic."
        ),
        "2015-08": (
            f"**Who sold, and why.** China devalued on 11 August and stocks fell {r('2015-08', 'SPY')} in eleven sessions. Treasuries "
            f"rose (TLT {r('2015-08', 'TLT')}).\n\n"
            f"**What the book held.** {w('2015-08', 'cash')} in cash after a year and a half of weak trends, and {w('2015-08', *stocks)} in stocks. "
            "It lost little because it held little. The price of that is the rest of the period: from May 2013 to March 2016 "
            f"it lost {pc(-o['long']['2013-05 to 2016-03']['book'], 1)} while the 60/40 earned {pc(o['long']['2013-05 to 2016-03']['sixty_forty'], 1)}."
        ),
        "2018-02": (
            "**Who sold, and why.** A long calm rise in stocks broke. Strong US wage data on 2 February raised rate fears, and "
            f"on 5 February funds that were short volatility had to buy it back. VIX went from {m('2018-02', 'vix')[0]} to "
            f"{m('2018-02', 'vix')[1]}, SPY lost {r('2018-02', 'SPY')}, and bonds did not help (TLT {r('2018-02', 'TLT')}).\n\n"
            f"**What the book held.** {w('2018-02', *stocks)} in stocks, its highest of the eleven stretches, sized on a SPY "
            f"volatility that went from {vol('2018-02', 'SPY')} a year. All 14 holdings fell.\n\n"
            f"**Could the rule have known?** VIX rose above VIX3M on {e['2018-02']['market']['vix_over_vix3m']['first_inverted']}, one "
            "session before the worst day. The 1 February rebalance had just left stocks where they were."
        ),
        "2018-10": (
            f"**Who sold, and why.** Stocks, credit and oil fell together after yields rose early in the month (SPY {r('2018-10', 'SPY')}, "
            f"TLT {r('2018-10', 'TLT')}).\n\n"
            f"**What the book held.** {w('2018-10', 'cash')} in cash, {w('2018-10', 'HYG')} in high yield, {w('2018-10', *stocks)} in stocks. On 1 November "
            f"it sold all of them. In November and December, when SPY fell again, it held only cash and short Treasuries: the whole "
            f"fourth quarter to 24 December cost {pc(-o['long']['2018 fourth quarter']['book'])} against {pc(-o['long']['2018 fourth quarter']['sixty_forty'], 1)} for the 60/40."
        ),
        "2019-09": (
            f"**Who sold, and why.** The summer's bond rally reversed in seven sessions: the 10-year went from {m('2019-09', 'ten_year')[0]}% "
            f"to {m('2019-09', 'ten_year')[1]}%. SPY rose {r('2019-09', 'SPY')}. This was profit-taking in bonds, not a crisis.\n\n"
            f"**What the book held.** Almost everything in what had just rallied: {w('2019-09', 'SHY', 'IEF', 'TLT')} Treasuries, {w('2019-09', 'TIP')} TIPS, "
            f"{w('2019-09', 'LQD', 'HYG', 'EMB')} credit and EM debt, {w('2019-09', 'cash')} cash. A trend gate is most open right after a long rally.\n\n"
            "**Could the rule have known?** No stress signal: VIX stayed below VIX3M during the whole fall."
        ),
        "2022-01": (
            "**Who sold, and why.** The Fed signalled faster rate rises and the real yield rose from "
            f"{m('2022-01', 'real_ten_year')[0]}% to {m('2022-01', 'real_ten_year')[1]}% in a month.\n\n"
            f"**What the book held.** {w('2022-01', 'cash')} in cash already; TIPS {w('2022-01', 'TIP')} cost the most. On 1 February the gate "
            f"moved it to {w('2022-01', 'cash', after=True)} cash, and it stayed near there. From January to October 2022 the book made "
            f"{pc(o['long']['2022, January to October']['book'])} while the 60/40 lost {pc(-o['long']['2022, January to October']['sixty_forty'], 1)}. "
            "The year that broke the 60/40 was slow enough for a monthly gate."
        ),
        "2024-10": (
            f"**Who sold, and why.** Yields rose after the Fed's first cut in September: the 10-year from {m('2024-10', 'ten_year')[0]}% to "
            f"{m('2024-10', 'ten_year')[1]}%. SPY rose {r('2024-10', 'SPY')}.\n\n"
            f"**What the book held.** More than all its money: {-100 * e['2024-10']['weights_before']['cash']:.0f}% borrowed, {w('2024-10', 'TIP')} in TIPS. After a "
            f"year of rising trends its own measured volatility was {pc(e['2024-10']['against_model']['book_volatility_seen'], 1)}, twice its average. So the loss was "
            f"an ordinary one for the risk it ran ({-e['2024-10']['against_model']['loss_in_normal_moves']:.1f} normal moves in the worst month). It shows that the "
            "gate carries the most risk at the end of a long rise."
        ),
    }


def render(o: Dict[str, Any]) -> str:
    rows = sorted(o["episodes"], key=lambda e: e["book"])
    by = {e["id"]: e for e in rows}
    worst, text = by["2020-03"], readings(o)
    tips = [e for e in rows if next(iter(e["contribution"])) == "TIP"]
    tip_w = [100 * e["weights_before"]["TIP"] for e in tips]
    one_month = [e for e in rows if e["worst_holding_month"]["share"] > 0.995]
    least = min(e["worst_holding_month"]["share"] for e in rows)
    rates = [e for e in rows if e["kind"] == "rate shock"]
    ratio = [e["against_model"]["volatility_now_over_seen"] for e in rates]
    year = o["long"]["2022, January to October"]
    others = [e["book"] for e in rows if e["id"] != "2020-03"]
    slow = [e for e in rows if e["sessions_to_recover"] >= 2 * e["sessions"]]
    back = [e["sessions_to_recover"] for e in slow if e["id"] != "2013-05"]
    quick = sorted(e["id"] for e in rows if e not in slow)
    t10, y10 = worst["at_10pct_volatility"], year["at_10pct_volatility"]
    bear = o["long"]["2008-07 to 2009-06"]
    b10 = bear["at_10pct_volatility"]
    vix = {
        kind: [
            e["market"]["vix"][1] - e["market"]["vix"][0]
            for e in rows
            if e["kind"] == kind
        ]
        for kind in ("rate shock", "dash for cash")
    }
    above = {e["id"]: e["market"]["vix_over_vix3m"]["inverted_sessions"] for e in rates}
    few = [above[k] for k in ("2013-05", "2022-01", "2024-10")]
    assert above["2010-11"] == above["2019-09"] == 0 < min(few)
    falls = o["deepest_falls"]
    gap = o["skipped_rebalances"]
    stale = gap["stale_sessions_of_all"]
    assert not any(n for part in ("falls", "long") for n, _ in stale[part].values())
    back06, tenth = (
        stale["2006-05, start of the fall to the new high"],
        stale["tenth-deepest fall"],
    )

    lines = [
        "<!-- 2026-12-12: created by researcher ml-lit-basis (lead goal G114, theme base-book). Generated by "
        "episode_review.py from episodes.json: edit the script, not this file. -->",
        "# The recorded base book's worst stretches, day by day",
        "",
        "**A re-read of an old run. No new backtest, no trial.** The book is `rp_trend_book_v1`; its successor "
        "`base_book_v1` has not been run. Interactive version with hover and zoom: `episodes.html` in this folder "
        "(download and open it in a browser).",
        "",
        "## In short",
        "",
        "Most of the old book's deepest losses are shocks that do most of their damage **between two monthly rebalances**, before its trend "
        f"gate can cut anything. One of them is in a class of its own: {pc(worst['book'])} in the eight sessions "
        f"from 9 to 18 March 2020, {-worst['against_model']['loss_in_normal_moves']:.0f} times its normal move. The other ten cost "
        f"{pc(-max(others), 1)} to {pc(-min(others), 1)} each. A slow fall hurts it far less: from January to October 2022, with both at 10% volatility, "
        f"it lost {pc(-y10['book'], 1)} and the 60/40 {pc(-y10['sixty_forty'], 1)}, because the trend gate had put {100 * year['mean_cash_weight']:.0f}% of it in cash.",
        "",
        "How sure: these eleven stretches were picked because they were bad. They describe what happened and suggest "
        "causes. They test nothing.",
        "",
        f"**A fault in the recorded run, found since** (goal G126): it skipped {len(gap['months'])} of its {gap['monthly_decisions']} monthly rebalances, "
        "between August 2006 and May 2012, each time because one newly listed ETF had too short a history. None of the eleven falls "
        "and none of the longer stretches has a day in those months, so what is read from them stands. Two side numbers are touched: "
        f"the way back after the 2006 fall ({back06[0]} of its {back06[1]} sessions) and the tenth-deepest fall in the list below ({tenth[0]} of {tenth[1]}).",
        "",
        "| what | kind | made on | data to |",
        "|---|---|---|---|",
        f"| book returns, weights and prices: `rp_trend_book_v1`, run `{RUN}` | re-read of a recorded run's saved stages, no new backtest | run {MADE}, re-read {READ} | 2025-03-25 |",
        f"| SPY and the 60/40, with the book's costs | computed as in the re-read beside this folder | {READ} | 2025-03-25 |",
        f"| market readings (VIX, spreads, yields, dollar, Fed balance sheet) | FRED series in the lake, on their observation dates | read {READ} | 2024-11-15 |",
        "| `base_book_v1` | design only, not run | not run | not run |",
        "",
        "![the eleven stretches compared](compare.png)",
        "",
        "**The numbers that carry it**",
        "",
        f"- **At equal risk, March 2020 hurt the book twice as much as a 60/40.** With every stream at 10% volatility the book lost {pc(-t10['book'], 1)}, the "
        f"60/40 {pc(-t10['sixty_forty'], 1)} and SPY {pc(-t10['spy'], 1)}.",
        f"- **The loss sits inside one holding month.** In {len(one_month)} of the 11 stretches all of it, and never less than {100 * least:.0f}%. A gate read once a month cannot act on that.",
        f"- **One ETF, TIP, was the largest loser in {len(tips)} of the 11**, at {min(tip_w):.0f} to {max(tip_w):.0f}% of the book.",
        f"- **Two different failures.** In March 2020 holdings were {worst['against_model']['volatility_now_over_seen']:.1f} times as volatile as the 63 sessions before. In the five rate shocks the ratio "
        f"was only {min(ratio):.1f} to {max(ratio):.1f}: ordinary moves, all in one direction.",
        "",
        "## What we learned",
        "",
        '1. **"Everything falls" comes in two kinds, and they need different fixes.** In a *dash for cash* (2008, 2020) '
        "holders sell what they can, volatility multiplies within days and VIX rises above VIX3M; in 2020 it ended when the "
        "Fed stepped in. In a *rate shock* (2010, 2013, 2019, 2022, 2024) the discount rate rises and everything with "
        "duration falls by ordinary amounts together. "
        f"VIX rose by at most {max(vix['rate shock']):.0f} points over those five falls, against {min(vix['dash for cash']):.0f} in each dash for cash. "
        "A volatility alarm is built for the first kind, not for the second.",
        "2. **The trend gate protects against slow falls only.** It looks once a month, at trends of two weeks to over a year. "
        "At equal volatility it lost far less than the 60/40 in autumn 2008, August 2015, late 2018 and 2022. A fall that is over within a month it cannot catch.",
        "3. **Sizing on recent volatility puts the most money in whatever has been calm.** In March 2020 that was TIPS, credit and "
        "EM debt. My reading: their bonds trade little in normal times, so they look calm until everyone sells at once.",
        "4. **The successor keeps three of these weak points.** `base_book_v1` also sizes its core on 63 sessions, also "
        "trades monthly, and gives TIPS a sleeve of their own, aimed at about a seventh of the risk on one ETF. Its trend sleeve can go "
        "short, which helps in slow falls, not in eight sessions.",
        "",
        "## Other patterns, observed and not tested",
        "",
        "- **TIPS are a full sleeve in a single ETF.** Equal risk per sleeve is only the aim, and even then it is equal by label, not by exposure: TIP is "
        "real-rate duration, which the Treasury sleeve already holds. Whether TIPS belong in the rates sleeve is a design question "
        "to settle on economic grounds before `base_book_v1` is run, not on these stretches.",
        "- **The gate is most open at the end of a long rise** (2010, 2019, 2020, 2024: cash 17%, 8%, 21% and 2% borrowed), so the book runs its largest positions into the turn.",
        f"- **Getting back took at least twice as long as the fall in {len(slow)} of the 11**: {min(back)} to {max(back)} sessions, and "
        f"{by['2013-05']['sessions_to_recover']:,} after the 2013 one. The exceptions are {' and '.join(quick)}, where the gate had already cut.",
        "- **The VIX curve was already inverted at the last rebalance in one stretch of ten with data (2020)**, and turned within seven sessions of the "
        f"start of the fall in 2008, 2015 and February and October 2018. It was inverted on only {min(few)} to {max(few)} days of the falls of 2013, 2022 and 2024, "
        "and on none in 2010 and 2019.",
        f"- **A small loss as run is partly a small bet.** The book took about a quarter of a 60/40's risk. From July 2008 to June 2009 it lost {pc(-bear['book'], 1)} "
        f"against {pc(-bear['sixty_forty'], 1)}; at equal risk that is {pc(-b10['book'], 1)} against {pc(-b10['sixty_forty'], 1)}, hardly better. That window runs from the "
        "book's own high to its own low, which flatters the 60/40: over SPY's whole fall, October 2007 to March 2009, the book made money (`../reread/`).",
        "",
        "## What I would do next",
        "",
        "- Two cards come out of this review, each with its test plan written before any data is read. IDEA-090: size credit, EM debt and TIPS on a stress volatility. "
        "IDEA-091: a month whose fall is already half won back at the rebalance stays out of the book's one-year risk window, so the book does not cut on it. The daily VIX-curve gate is IDEA-089 "
        "(goal G118) and the rate-shock condition, with the weak years 2014 to 2016, is IDEA-092 (goal G119).",
        "- March 2020 is where these ideas came from, so none of them may be judged on it.",
        "- The charts stop within seven sessions of the next rebalance, or at the end of the fall if that is later. What came after is what IDEA-091 will test.",
        "- `base_book_v1` runs only with goal G126's repair of the allocator. Under the old rule it would have skipped 21 monthly rebalances, by that goal's count.",
        "",
        "## How the book works",
        "",
        "Five sleeves (stocks, Treasuries, TIPS, credit with EM debt, commodities) hold 18 ETFs.",
        "",
        "- **Inside a sleeve**, each ETF's weight is one over its volatility: $w_i \\propto 1/\\sigma_i$, with $\\sigma_i$ from the last 63 sessions. "
        "A calm ETF gets more money, so each brings the same risk.",
        "- **Across sleeves**, weights aim at the same share of the book's risk per sleeve, measured on 252 sessions. The 25% cap per ETF acts after that step, so the real shares are not equal. "
        "In the same five sleeves without the trend gate and the other switches (M-020) they are stocks 30%, credit 25%, commodities 22%, inflation bonds 14%, Treasuries 9%.",
        "- **Size.** The target is 10% volatility, with at most 1.5 times the money invested and 25% in one ETF. The 1.5 limit binds.",
        "- **Trend gate.** Each ETF's weight is then multiplied by $\\mathrm{clip}(z_i, 0, 2)/2$, where $z_i$ averages moving-average and breakout signals over 8 to 320 sessions. "
        "A falling ETF goes to zero and its money to T-bills. This is why the book ran at 2.6% volatility instead of 10%.",
        "- **Trading.** Once a month, on data up to the close, filled at the next session's open.",
        "",
        "## The stretches compared",
        "",
        'All three bear the same costs. "At 10% volatility" multiplies each '
        "stream's return over cash by one constant for the whole history (the book by 3.9, so with leverage); it is a comparison after the fact, not a sizing.",
        "",
        "| stretch | kind | loss dates (sessions) | book | at 10% volatility: book / 60/40 / SPY | cash before → after the next rebalance | share of the loss in one holding month | sessions to a new high |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for e in rows:
        s, was, now = (
            e["at_10pct_volatility"],
            e["weights_before"]["cash"],
            e["weights_after"]["cash"],
        )
        lines.append(
            f"| {e['id']} | {e['kind']} | {e['loss_window'][0]} to {e['loss_window'][1]} ({e['sessions']}) | {pc(e['book'])} | "
            f"{pc(s['book'], 1)} / {pc(s['sixty_forty'], 1)} / {pc(s['spy'], 1)} | {100 * was:.0f}% → {100 * now:.0f}% | "
            f"{100 * e['worst_holding_month']['share']:.0f}% | {e['sessions_to_recover']:,} |"
        )
    lines += [
        "",
        "**Was it bigger moves, or failed offsets?** One normal move is one standard deviation over the same number of sessions, measured on the 63 "
        "sessions before the rebalance. The book's loss in normal moves equals the holdings' average move divided by the share of risk the book expected to "
        "keep once its holdings offset each other. Example: in November 2010 the average holding moved 2.3 of its own normal moves, the book counted on keeping "
        "54% of the risk, and 2.3 / 0.54 is a loss of 4.3 normal moves. A large second column says the sizes were wrong; a small third column says the book "
        "leaned on offsets that did not come.",
        "",
        "| stretch (worst holding month only) | book's loss, in normal moves | average holding's move, in its own | risk expected to be left after offsets | volatility in the window ÷ before | holdings that fell | largest losers, points |",
        "|---|---|---|---|---|---|---|",
    ]
    for e in rows:
        k = e["against_model"]
        top = ", ".join(
            f"{n} {100 * v:.2f}" for n, v in list(e["contribution"].items())[:3]
        )
        lines.append(
            f"| {e['id']} | {-k['loss_in_normal_moves']:.1f} | {-k['average_holding_move']:.1f} | {100 * k['risk_kept_after_offsets']:.0f}% | "
            f"{k['volatility_now_over_seen']:.1f} | {k['fell'][0]} of {k['fell'][1]} | {top} |"
        )
    lines += [
        "",
        "**What markets showed**, at the close before the fall and at its end:",
        "",
        "| stretch | VIX | VIX / VIX3M at the last rebalance; first day above 1 | Baa spread, points | 10-year yield, % | real 10-year, % | breakeven, % | dollar index |",
        "|---|---|---|---|---|---|---|---|",
    ]

    def pair(v: Optional[List[float]], d: int = 2) -> str:
        return "no data" if v is None else f"{v[0]:.{d}f} → {v[1]:.{d}f}"

    for e in rows:
        k = e["market"]
        x = k["vix_over_vix3m"]
        curve = (
            "VIX3M starts in December 2007"
            if x is None
            else f"{x['at_last_rebalance']:.2f}; {x['first_inverted'] or 'never'}"
        )
        lines.append(
            f"| {e['id']} | {pair(k['vix'], 1)} | {curve} | {pair(k['baa_spread'])} | {pair(k['ten_year'])} | {pair(k['real_ten_year'])} | {pair(k['breakeven'])} | {pair(k['dollar'], 1)} |"
        )
    lines += [
        "",
        '"First day above 1" looks from 20 calendar days before the fall to its end.',
        "",
        "**Fed liquidity**, USD billions, at the same two dates (weekly series: the last value on or before the date). These moved after the losses: they describe the "
        "rescue, not a warning. Daily federal debt is not in the lake.",
        "",
        "| stretch | bank reserves | Treasury's account at the Fed | Fed assets | overnight reverse repo |",
        "|---|---|---|---|---|",
    ]
    for e in rows:
        k = e["market"]

        def b(name: str) -> str:
            v = k[name]
            return "no data" if v is None else f"{v[0]:,.0f} → {v[1]:,.0f}"

        lines.append(
            f"| {e['id']} | {b('reserves_bn')} | {b('treasury_account_bn')} | {b('fed_assets_bn')} | {b('overnight_rrp_bn')} |"
        )
    lines += [
        "",
        "**The long stretches**, for the slow falls a daily chart cannot show:",
        "",
        "| stretch | sessions | book | 60/40 | SPY | at 10% volatility: book / 60/40 / SPY | cash, average | stocks / Treasuries / TIPS / credit and EM debt / commodities, points |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, x in o["long"].items():
        s = x["by_sleeve"]
        split = " / ".join(
            f"{100 * s[k]:+.2f}"
            for k in (
                "stocks",
                "Treasuries",
                "TIPS",
                "credit and EM debt",
                "commodities",
            )
        )
        lines.append(
            f"| {name} | {x['sessions']} | {pc(x['book'])} | {pc(x['sixty_forty'], 1)} | {pc(x['spy'], 1)} | "
            f"{' / '.join(pc(x['at_10pct_volatility'][k], 1) for k in ('book', 'sixty_forty', 'spy'))} | {100 * x['mean_cash_weight']:.0f}% | {split} |"
        )
    lines += [
        "",
        "**Why these eleven.** The book's ten deepest falls from a high, below, are covered by a daily chart or by the table above, except the tenth. "
        "2015-08, 2018-10 and 2022-01 are not among them; they are here because the lead asked how the book behaved in those crises.",
        "",
        "| high | low | depth | sessions down | new high |",
        "|---|---|---|---|---|",
    ]
    for x in falls:
        lines.append(
            f"| {x['high']} | {x['low']} | {pc(x['depth'])} | {x['sessions_down']} | {x['new_high'] or 'not yet'} |"
        )
    lines += ["", "## Stretch by stretch", ""]
    for e in rows:
        lines += [
            f"### {e['name']} ({pc(e['book'])})",
            "",
            text[e["id"]],
            "",
            f"![{e['name']}: prices, holdings and losses](episode_{e['id']}.png)",
            "",
        ]
    lines += [
        "## Assumptions and method",
        "",
        "- **Costs and trading.** The book is net of IBKR Tiered commissions and 5 bp slippage, rebalanced monthly on data up to the close, filled at the next "
        "session's open. SPY is buy and hold. The 60/40 is 60% SPY and 40% IEF, reset at each month's first session. Both are total returns and bear the same "
        "costs, which take 2.2 bp a year from the 60/40.",
        "- **Which returns.** The vectorized stream, the only one saved with daily weights. The integer-share replay at USD 100,000, which is the run's official "
        f"number, gives nearly the same stretches: {pc(worst['book_replay'])} instead of {pc(worst['book'])} for March 2020.",
        "- **Loss by holding** is weight times return, added over the days. It misses compounding, trading costs and fills at the open, together at most "
        f"{max(abs(100 * e['rest']) for e in rows):.2f} points.",
        "- **Charts.** Calendar axis, one slot per day, a dot only on a trading day, lines broken over closed days, nothing filled in. The interactive page adds the "
        "daily positions and the market and liquidity panels, drawn by the team's event-study module (goal G116).",
        f"- **Replay.** `PYTHONPATH=. python {HERE.relative_to(HERE.parents[4]).as_posix()}/episode_review.py --runs-dir <data/backtest_runs> --charts`",
        "",
        "## References",
        "",
        "- Campbell, J. Y., Shiller, R. J., & Viceira, L. M. (2009). Understanding inflation-indexed bond markets. *Brookings Papers on Economic Activity*, Spring 2009, 79-120.",
        "- Haddad, V., Moreira, A., & Muir, T. (2021). When selling becomes viral: Disruptions in debt markets in the COVID-19 crisis and the Fed's response. *Review of Financial Studies*, 34(11), 5309-5351.",
        "- Vissing-Jorgensen, A. (2021). The Treasury market in spring 2020 and the response of the Federal Reserve. *Journal of Monetary Economics*, 124, 19-47.",
        "",
        "Dates of policy announcements and company events are from the public record, not from the lake.",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--runs-dir", type=Path, required=True)
    ap.add_argument("--charts", action="store_true")
    args = ap.parse_args()
    result, data, macro_frame = run(args.runs_dir)
    (HERE / "episodes.json").write_text(json.dumps(result, indent=1) + "\n")
    (HERE / "episodes.md").write_text(render(result))
    if args.charts:
        for spec, numbers in zip(EPISODES, result["episodes"]):
            print(episode_chart(data, spec, numbers).name)
        print(compare_chart(data, result["episodes"]).name)
