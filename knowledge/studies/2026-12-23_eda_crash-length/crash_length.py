"""IDEA-009: the falls of SPY since 1993 and what each protection did over the same days.

2026-12-23: session explore-idea009 (goal G279). Lake and saved runs only, cut at 2025-09-30. The falls come from
``selloff_end.falls`` (G248) and the trend books from their saved positions (``change_not_level.book``, G250): no
recorded run is run again. A fall's high and low are known only afterwards; they date the days, they are never a signal,
and nothing here reads a return after a signal or a state of the card.
"""

from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import yaml

from core.paths import shared_path
from knowledge.shared.eda import explore as X
from knowledge.shared.eda import panels as P
from knowledge.shared.eda.data import (
    check_clock,
    load_cash,
    load_etf_panel,
    load_regimes,
)

HERE = Path(__file__).resolve().parent
OUT = HERE / "crash_length.json"
FIRST = "1993-01-01"  # before it, part of the lake is reserved
COMMON = (
    "2006-01-05",
    "2025-04-24",
)  # every protection has a return: the scaling window
TARGET = 0.10
FAST, SLOW = 63, 127
STOCKS = ["SPY", "IWM", "EFA", "EEM", "EWJ"]
CLASSES = {
    "股票": STOCKS,
    "国债": ["SHY", "IEF", "TLT", "TIP"],
    "信用债": ["LQD", "HYG", "EMB"],
    "金银": ["GLD", "SLV"],
    "能源、铜和农产品": ["DBO", "USO", "CPER", "DBA", "GSG"],
}
BOOKS = {
    "slow": "tsmom_12_1_track_a",
    "faster": "ewmac_multi_track_a",
    "breakout": "breakout_multi_track_a",
}
GATE = "cond_trend_gate_6040_equity_leg"
#: key -> Chinese name on the page
NAMES = {
    "SHY": "1–3 年国债",
    "IEF": "7–10 年国债",
    "TLT": "20 年以上国债",
    "GLD": "黄金",
    "USD": "美元指数",
    "slow": "慢趋势（12 个月）",
    "faster": "较快趋势（均线）",
    "breakout": "突破趋势",
}
HEDGES = ["SHY", "IEF", "TLT", "GLD", "USD", "slow", "faster", "breakout"]


def _module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


selloff = _module(
    "selloff_end", HERE.parent / "2026-12-22_exploration_selloff-end/selloff_end.py"
)
recorded = _module(
    "change_not_level",
    HERE.parent / "2026-12-22_exploration_change-not-level/change_not_level.py",
)


def fred(series: str, clock) -> pd.Series:
    """One FRED series on the days it describes, 1993-01-01 to the clock (a signal would need the publication date)."""
    root = shared_path("data_lake/clean/fred/macro/global/native")
    f = pd.read_parquet(
        root / f"series_id={series}" / "part-000.parquet",
        filters=[("date", ">=", pd.Timestamp(FIRST))],  # reserved years never load
    )
    s = pd.Series(
        f["value"].astype(float).to_numpy(), index=pd.to_datetime(f["date"])
    ).sort_index()
    return s.loc[FIRST:clock].dropna().rename(series)


def load(clock=None) -> SimpleNamespace:
    when = check_clock(clock)
    panel = load_etf_panel(["SPY", "SHY", "IEF", "TLT", "GLD"], start=FIRST, clock=when)
    keep = panel["ret"]["SPY"].notna() | panel["close"]["SPY"].notna()
    close, ret = panel["close"].loc[keep], panel["ret"].loc[keep]
    days = close.index
    cash = load_cash(days, clock=when)
    macro = {
        k: fred(k, when)
        for k in (
            "DGS2",
            "DGS5",
            "DGS10",
            "DFF",
            "DFII10",
            "DTWEXBGS",
            "BAA10Y",
            "VIXCLS",
            "CPIAUCSL",
        )
    }
    ex = ret.sub(cash, axis=0)
    usd = macro["DTWEXBGS"]
    # the index has no value on some bank holidays: the last one stands, and the change falls on the next value
    ex["USD"] = usd.reindex(days.union(usd.index)).ffill().reindex(days).pct_change()
    ex.loc[: usd.index[0], "USD"] = np.nan
    books = {}
    for key, name in BOOKS.items():
        m, run, W, R, err, cost = recorded.book(name)
        W, R, cost = W.loc[:when], R.loc[:when], cost.loc[:when]
        parts = (W * R).fillna(0.0)
        books[key] = SimpleNamespace(
            name=name,
            W=W,
            R=R,
            total=parts.sum(axis=1),
            stock=parts[STOCKS].sum(axis=1),
            classes=pd.DataFrame(
                {
                    n: parts[[t for t in names if t in parts]].sum(axis=1)
                    for n, names in CLASSES.items()
                }
            ),
            stock_weight=W[STOCKS].fillna(0.0).sum(axis=1),
            net=parts.sum(axis=1) - cost,
            err=err,
            score=pd.read_parquet(run / "scores.parquet")["SPY"].loc[:when],
            oo=pd.read_parquet(run / "stages/04_eval/open_to_open.parquet")["SPY"].loc[
                :when
            ],
        )
        ex[key] = books[key].total.reindex(days)
    runs = shared_path("data/signal_runs") / GATE
    stage = sorted(runs.glob("*/stages/05_portfolio"))[0]
    gate = {
        k: pd.read_parquet(stage / f"returns_{k}.parquet")["value"].loc[:when]
        for k in ("gated", "ungated")
    }
    weights = {
        # targets stand from one monthly trade to the next
        k: pd.read_parquet(stage.parent / f"03_scores/weights_{k}.parquet")
        .loc[:when]
        .ffill()
        for k in ("gated", "ungated")
    }
    # total return, as the selloff-end study reads its rule; the price alone adds one fall (2023-07 to 2023-10)
    wealth = (1 + ret["SPY"].fillna(0.0)).cumprod()
    falls = selloff.falls(wealth)
    return SimpleNamespace(
        close=close,
        ret=ret,
        cash=cash,
        ex=ex,
        macro=macro,
        books=books,
        gate=gate,
        gate_weights=weights,
        wealth=wealth,
        falls=falls,
        falls_price=selloff.falls(close["SPY"]),
        days=days,
        volume=panel["volume"].loc[keep],
    )


def multiples(d) -> pd.Series:
    """The one number per protection that brings it to 10% volatility over the common window."""
    x = d.ex.loc[COMMON[0] : COMMON[1], HEDGES + ["SPY"]]
    return TARGET / (x.std() * math.sqrt(252))


def span(d, start, end, late: bool) -> pd.DatetimeIndex:
    """The return days of (close of start, close of end]; ``late``: open after start to open after end."""
    a, b = d.days.get_loc(start) + 1, d.days.get_loc(end)
    return d.days[a + late : b + 1 + late]


def pay(d, key: str, start, end, k: float = 1.0, late=None) -> float | None:
    """Compounded return above cash over the stretch, in percent; None when a day is missing."""
    late = (key in BOOKS) if late is None else late
    x = d.ex[key].reindex(span(d, start, end, late))
    if x.isna().any() or not len(x):
        return None
    return float(((1 + k * x).prod() - 1) * 100)


def kind(n: int) -> str:
    return "fast" if n <= FAST else "slow" if n >= SLOW else "middle"


def at(s: pd.Series, day) -> float | None:
    """The last value on or before ``day`` by its own dates (at most 45 days old, for the monthly series)."""
    x = s.loc[:day]
    if not len(x) or (pd.Timestamp(day) - x.index[-1]).days > 45:
        return None
    return float(x.iloc[-1])


def change(s: pd.Series, a, b) -> float | None:
    if pd.Timestamp(a) < s.index[0]:
        return None
    x, y = at(s, a), at(s, b)
    return None if x is None or y is None else y - x


def half_back(d, f) -> pd.Timestamp | None:
    """First close that has won back half of the fall."""
    c = d.wealth
    line = (c[f["high"]] + c[f["low"]]) / 2
    after = c.loc[f["low"] :]
    hit = after.index[after >= line]
    return hit[0] if len(hit) else None


def turn(series: pd.Series, d, high, low, shift: int) -> int | None:
    """Sessions from the high to the first close at which ``series`` (known at that close) is below zero, up to the low."""
    i = d.days.get_loc(high)
    for n in range(0, d.days.get_loc(low) - i + 1):
        j = i + n + shift
        if j < len(d.days) and series.get(d.days[j], np.nan) < 0:
            return n
    return None


def one_fall(d, f, k) -> dict:
    h, lo = f["high"], f["low"]
    n = int(d.days.get_loc(lo) - d.days.get_loc(h))
    spy = pay(d, "SPY", h, lo)
    cpi = d.macro["CPIAUCSL"]
    yoy = (cpi / cpi.shift(12) - 1) * 100
    month = h.to_period("M").to_timestamp()
    cycles = X.nber_cycles()
    rec = any(
        c["peak"].to_timestamp(how="end") <= lo
        and c["trough"].to_timestamp(how="end") >= h
        for _, c in cycles.iterrows()
    )
    vix = d.macro["VIXCLS"]
    spike = vix >= 1.5 * vix.rolling(21, min_periods=21).min()
    inside = spike.reindex(d.days).loc[span(d, h, lo, False)].dropna()
    r2 = d.ret.loc[span(d, h, lo, False), ["SPY", "IEF"]].dropna()
    row = {
        "high": str(h.date()),
        "low": str(lo.date()),
        "sessions": n,
        "kind": kind(n),
        "depth": f["depth"] * 100,
        "per_day": f["depth"] * 100 / n,
        "spy": spy,
        "spy_late": pay(d, "SPY", h, lo, late=True),
        "cash": float(((1 + d.cash[span(d, h, lo, False)]).prod() - 1) * 100),
        "raw": {c: pay(d, c, h, lo) for c in HEDGES},
        "vol10": {c: pay(d, c, h, lo, float(k[c])) for c in HEDGES},
        "vol10_early": {c: pay(d, c, h, lo, float(k[c]), late=False) for c in BOOKS},
        "yields_bp": {
            c: None
            if change(d.macro[c], h, lo) is None
            else change(d.macro[c], h, lo) * 100
            for c in ("DGS2", "DGS5", "DGS10", "DFII10", "DFF", "BAA10Y")
        },
        "cpi": None if month not in yoy.index else float(yoy[month]),
        "recession": bool(rec),
        "vix_spike_share": float(inside.mean()) if len(inside) else None,
        "vix_days": int(len(inside)),
        "corr_ief": float(r2.corr().iloc[0, 1]) if len(r2) >= 9 else None,
    }
    ends = half_back(d, f)
    row["half_back"] = None if ends is None else str(ends.date())
    row["half_back_sessions"] = (
        None if ends is None else int(d.days.get_loc(ends) - d.days.get_loc(lo))
    )
    row["books"] = {}
    for c, b in d.books.items():
        i = d.days.get_loc(h)
        if d.days[i + 1] < b.total.index[0]:
            continue
        w = b.stock_weight
        s = d.ex[c].reindex(span(d, h, lo, True))
        stock = b.stock.reindex(s.index)
        row["books"][c] = {
            # W on label t is what is held from the open of t-1: the close of the high lies in label high+1
            "weight_high": float(w[d.days[i + 1]]),
            "weight_low": float(w[d.days[i + n + 1]]),
            "turn_held": turn(w, d, h, lo, 1),
            "turn_score": turn(b.score, d, h, lo, 0),
            "stock_part": float(stock.sum() * 100),
            "other_part": float((s - stock).sum() * 100),
            "classes_vol10": {
                n: float(v * 100 * k[c])
                for n, v in b.classes.reindex(s.index).sum().items()
            },
            "stock_part_vol10": float(stock.sum() * 100 * k[c]),
            "other_part_vol10": float((s - stock).sum() * 100 * k[c]),
            "rebound_vol10": None if ends is None else pay(d, c, lo, ends, float(k[c])),
            "round_trip_vol10": (
                None if ends is None else pay(d, c, h, ends, float(k[c]))
            ),
            "net": float(((1 + b.net.reindex(s.index)).prod() - 1) * 100),
        }
    row.update(switch(d, h, lo))
    row["cpi_low"] = at(yoy, lo)
    year = h - pd.DateOffset(years=1)
    before = change(d.macro["DFF"], year, h)
    row["fed_year_before_bp"] = None if before is None else before * 100
    near = [
        (c["peak"], c["trough"])
        for _, c in cycles.iterrows()
        if c["peak"].to_timestamp(how="end") <= lo
        and c["trough"].to_timestamp(how="end") >= h
    ]
    row["recession_after_high_months"] = row["low_before_trough_months"] = None
    if near:
        row["recession_after_high_months"] = (near[0][0] - h.to_period("M")).n
        row["low_before_trough_months"] = (near[0][1] - lo.to_period("M")).n
    end = f["end"] if f["end"] is not None else d.days[-1]
    wide = d.macro["BAA10Y"].loc[h:end]
    row["spread_top"] = str(wide.idxmax().date())
    row["spread_top_after_low"] = int(
        d.days.searchsorted(wide.idxmax()) - d.days.get_loc(lo)
    )
    return row


def switch(d, h, lo) -> dict:
    """The saved trend switch on the SPY part of 60/40, in points of the whole book over one fall.

    gated minus ungated = less stock on average + the timing. The first part is what the same average stock weight,
    held all the time, would have saved: it needs no trend rule."""
    days = span(d, h, lo, False)
    g = (d.gate["gated"] - d.gate["ungated"]).reindex(days)
    if g.isna().any():
        return {"switch": None}
    # weights decided at a close earn from the next close on (checked against the saved returns, see `gate_dating`)
    on, full = (d.gate_weights[k]["SPY"].shift(1) for k in ("gated", "ungated"))
    live = d.gate["gated"].index
    average = float((on[live] - full[live]).mean())
    level = float((average * d.ex["SPY"].reindex(days)).sum() * 100)
    return {
        "switch": float(g.sum() * 100),
        "switch_level": level,
        "switch_timing": float(g.sum() * 100) - level,
        "switch_weight_high": float(on[days[0]]),
        "switch_weight_low": float(on[days[-1]]),
        "switch_weight_average": float(on[live].mean()),
        "switch_weight_always": float(full[live].mean()),
    }


def gate_dating(d) -> dict:
    """Largest difference between the saved returns and weights(one day before) x same-day returns, before costs."""
    out = {}
    for lag in (1, 2):
        w = d.gate_weights["gated"].shift(lag)[["SPY", "IEF"]]
        x = (w * d.ex[["SPY", "IEF"]]).sum(axis=1).reindex(d.gate["gated"].index)
        out[f"corr_lag{lag}"] = float(x.corr(d.gate["gated"]))
    return out


def gap(rows, key, measure="vol10", drop=None) -> dict:
    """Slow minus fast mean and the rank correlation of the pay with the length, for one protection."""
    r = [
        (x["sessions"], x["kind"], x[measure][key], x["high"])
        for x in rows
        if x[measure].get(key) is not None and x["high"] != drop
    ]
    slow = [v for _, t, v, _ in r if t == "slow"]
    fast = [v for _, t, v, _ in r if t == "fast"]
    s = pd.DataFrame(r, columns=["n", "t", "v", "h"])
    return {
        "falls": len(r),
        "slow": float(np.mean(slow)),
        "fast": float(np.mean(fast)),
        "middle": float(np.mean([v for _, t, v, _ in r if t == "middle"] or [np.nan])),
        "slow_median": float(np.median(slow)),
        "fast_median": float(np.median(fast)),
        "gap": float(np.mean(slow) - np.mean(fast)),
        "rank": float(s["n"].corr(s["v"], method="spearman")),
    }


def leave_one_out(rows, key, measure="vol10") -> dict:
    full = gap(rows, key, measure)
    used = [x["high"] for x in rows if x[measure].get(key) is not None]
    each = {h: gap(rows, key, measure, drop=h) for h in used}
    out = dict(full)
    for m in ("gap", "rank"):
        v = {h: e[m] for h, e in each.items()}
        lo, hi = min(v, key=v.get), max(v, key=v.get)
        out[m + "_min"], out[m + "_min_without"] = v[lo], lo
        out[m + "_max"], out[m + "_max_without"] = v[hi], hi
    return out


def outside(d, rows, k) -> dict:
    """Pay a year at 10% volatility on the days outside every fall (high to low), and inside, in the common window."""
    x = (d.ex[HEDGES + ["SPY"]] * k).loc[COMMON[0] : COMMON[1]]
    out = {}
    for c in x:
        late = c in BOOKS
        mask = pd.Series(False, index=d.days)
        for r in rows:
            mask[span(d, pd.Timestamp(r["high"]), pd.Timestamp(r["low"]), late)] = True
        m = mask.reindex(x.index)
        out[c] = {
            "inside": float(x[c][m].mean() * 252 * 100),
            "outside": float(x[c][~m].mean() * 252 * 100),
            "all": float(x[c].mean() * 252 * 100),
            "days_inside": int(m.sum()),
            "days": int(len(m)),
        }
    return out


def monthly(d, k) -> pd.DataFrame:
    x = (d.ex[HEDGES + ["SPY"]] * k).loc[COMMON[0] : COMMON[1]]
    m = (1 + x).groupby(x.index.to_period("M")).prod() - 1
    return m.iloc[:-1]  # the last month is not complete


def more(d, rows, k) -> dict:
    """Added after the first run (post hoc): is it the length, or something that comes with it?"""
    f = pd.DataFrame(
        [{"n": r["sessions"], "depth": -r["depth"], "high": r["high"]} for r in rows]
    )
    out = {
        "length_depth_rank_all": float(f["n"].corr(f["depth"], method="spearman")),
        "per_session": {},
        "per_100": {},
        "depth_rank": {},
        "beta_part": {},
        "above_fewer_shares": {},
    }
    spy = (d.ex["SPY"] * k["SPY"]).loc[COMMON[0] : COMMON[1]]
    for c in HEDGES:
        use = [r for r in rows if r["vol10"][c] is not None]
        s = pd.Series([r["sessions"] for r in use])
        v = pd.Series([r["vol10"][c] for r in use])
        size = pd.Series([-r["spy"] for r in use])
        for name, x in (("per_session", v / s), ("per_100", v / size * 100)):
            t = pd.Series([r["kind"] for r in use])
            out[name][c] = {
                "slow": float(x[t == "slow"].mean()),
                "fast": float(x[t == "fast"].mean()),
                "rank": float(s.corr(x, method="spearman")),
                "each": {r["high"]: float(q) for r, q in zip(use, x)},
            }
        out["depth_rank"][c] = float(size.corr(v, method="spearman"))
        # what selling shares with the same full-window beta would have paid over the same days
        y = (d.ex[c] * k[c]).loc[COMMON[0] : COMMON[1]]
        beta = float(y.cov(spy) / spy.var())
        same = {
            r["high"]: float(
                beta
                * k["SPY"]
                * d.ex["SPY"]
                .reindex(
                    span(
                        d,
                        pd.Timestamp(r["high"]),
                        pd.Timestamp(r["low"]),
                        c in BOOKS,
                    )
                )
                .sum()
                * 100
            )
            for r in use
        }
        out["beta_part"][c] = same
        out["above_fewer_shares"][c] = {
            r["high"]: r["vol10"][c] - same[r["high"]] for r in use
        }
    state = load_regimes(["bear_rebound"], clock=d.days[-1])["bear_rebound"].reindex(
        d.days
    )
    out["bear_rebound"] = {}
    for c in BOOKS:
        x = (d.ex[c] * k[c]).dropna()
        s = state.reindex(x.index)
        out["bear_rebound"][c] = {
            "inside_bp": float(x[s == 1].mean() * 1e4),
            "outside_bp": float(x[s == 0].mean() * 1e4),
            "days_inside": int((s == 1).sum()),
            "by_year": {
                int(y): int(v)
                for y, v in s[s == 1].groupby(s[s == 1].index.year).size().items()
            },
        }
    return out


def second_look(d, rows, k) -> dict:
    """Added by the second reader (post hoc): what else could make the slow book pay more in the long falls?

    Same days as before, saved positions only. `already_held`: what the positions of the day of the high would have made if
    nobody had touched them; it tells pay that came from waiting from pay that was in the book before the fall began.
    """
    b, m = d.books["slow"], k["slow"] * 100
    goods = [t for t in CLASSES["能源、铜和农产品"] if t in b.W]
    always = b.W.loc[COMMON[0] : COMMON[1]].mean()
    out = {"falls": {}}
    for r in rows:
        if "slow" not in r["books"]:
            continue
        h, lo = pd.Timestamp(r["high"]), pd.Timestamp(r["low"])
        days = span(d, h, lo, True)
        ret = b.R.loc[days].fillna(0.0)
        first = b.W.loc[d.days[d.days.get_loc(h) + 1]]  # held at the close of the high
        x = {
            "goods_weight_high": float(first[goods].sum() * m),
            "goods_pay": float((b.W.loc[days, goods] * ret[goods]).sum().sum() * m),
            "goods_already_held": float((ret[goods] * first[goods]).sum().sum() * m),
            "stock_already_held": float((ret[STOCKS] * first[STOCKS]).sum().sum() * m),
            "total": float((b.W.loc[days] * ret).sum().sum() * m),
            "all_already_held": float((ret * first).sum().sum() * m),
            "constant_book": float((ret * always).sum().sum() * m),
            "stock": r["books"]["slow"]["stock_part_vol10"],
            "vol_inside": {},
            "own_vol10": {},
        }
        for c in HEDGES:
            y = d.ex[c].reindex(span(d, h, lo, c in BOOKS))
            v = float(y.std() * math.sqrt(252))
            x["vol_inside"][c] = v * float(k[c]) * 100
            x["own_vol10"][c] = pay(d, c, h, lo, TARGET / v)
        out["falls"][r["high"]] = {
            **x,
            "sessions": r["sessions"],
            "kind": r["kind"],
            "high": r["high"],
        }
    f = list(out["falls"].values())
    flat = [{**x, "one": {q: x[q] for q in ("stock", "goods_pay", "constant_book")}} for x in f]  # fmt: skip
    out["gap_by_part"] = {q: leave_one_out(flat, q, "one") for q in flat[0]["one"]}
    out["gap_own_vol10"] = {c: leave_one_out(f, c, "own_vol10") for c in HEDGES}
    # how often the 10-year yield went down over any stretch as long as each fall, whatever else was going on
    y = d.macro["DGS10"]
    y = y.reindex(d.days.union(y.index)).ffill().reindex(d.days)
    share = {}
    for r in rows:
        move = (y.shift(-r["sessions"]) - y).dropna()
        share[r["high"]] = float((move < 0).mean())
    out["yield_down_any_stretch"] = share
    return out


def histogram(d, k) -> dict:
    """Days by size in standard deviations (half a deviation per bar), one row per protection, common window."""
    edges = np.arange(-8, 8.01, 0.5)
    out = {"edges": edges.tolist()}
    for c in HEDGES + ["SPY"]:
        x = d.ex[c].loc[COMMON[0] : COMMON[1]].dropna()
        z = ((x - x.mean()) / x.std()).clip(-7.99, 7.99)
        out[c] = np.histogram(z, bins=edges)[0].tolist()
    return out


def standard(d, k) -> dict:
    """The standard panels: P1 audit, P2 beta, P4 stock weight at the fixed events, P8 correlations of the books."""
    prices = d.close
    cov = P.coverage(prices)["per_column"]
    out = {
        "p1_etf": json.loads(cov.astype(str).to_json(orient="index")),
        "p1_missing": json.loads(
            P.missing_structure(prices)["summary"].astype(str).to_json(orient="index")
        ),
        "p1_duplicates": [str(x) for x in P.duplicates(d.ret)],
        "p1_sentinels": json.loads(
            P.sentinels(d.ret).astype(str).to_json(orient="index")
        ),
        "p1_fred": {
            c: {
                "first": str(v.index[0].date()),
                "last": str(v.index[-1].date()),
                "values": int(len(v)),
                "longest_gap_days": int(v.index.to_series().diff().dt.days.max()),
            }
            for c, v in d.macro.items()
        },
        "p2_beta": {},
        "p4_events": [],
    }
    y = (d.ex[HEDGES + ["SPY"]] * k).loc[COMMON[0] : COMMON[1]]
    for c in HEDGES:
        fit = P.beta_hac(y[c], y["SPY"])
        out["p2_beta"][c] = {q: float(v) for q, v in fit.items() if np.isscalar(v)}
    events = yaml.safe_load((Path(P.__file__).parent / "events.yaml").read_text())
    events = next(v for v in events.values() if isinstance(v, list))
    for e in events:
        i = d.days.searchsorted(pd.Timestamp(e["date"]))
        row = {"event": e["name"], "date": str(d.days[i].date())}
        for c, b in d.books.items():
            w = b.stock_weight
            row[c] = (
                float(w[d.days[i + 1]] * k[c] * 100)
                if d.days[i + 1] in w.index
                else None
            )
        out["p4_events"].append(row)
    out["p8_daily"] = y.corr().round(4).to_dict()
    return out


def by_price(d, k) -> dict:
    """The same claims with the falls dated on the price without dividends: fifteen falls instead of fourteen."""
    rows = [one_fall(d, f, k) for f in d.falls_price]
    keep = (
        "high",
        "low",
        "sessions",
        "kind",
        "depth",
        "spy",
        "vol10",
        "yields_bp",
        "cpi",
    )
    return {
        "falls": [{q: r[q] for q in keep} for r in rows],
        "claims": {c: leave_one_out(rows, c) for c in HEDGES},
    }


def drawdown(x: pd.Series) -> float:
    w = (1 + x).cumprod()
    return float((w / w.cummax() - 1).min() * 100)


def results(d) -> dict:
    k = multiples(d)
    rows = [one_fall(d, f, k) for f in d.falls]
    m = monthly(d, k)
    worst = m["SPY"] <= m["SPY"].quantile(0.10)
    daily = (d.ex[HEDGES + ["SPY"]] * k).loc[COMMON[0] : COMMON[1]]
    dist = X.distribution_summary(daily * 100)
    table = {}
    for c in HEDGES + ["SPY"]:
        x = daily[c].dropna()
        top = x.sort_values()
        table[c] = {
            "multiple": float(k[c]),
            "raw_vol": float(TARGET / k[c] * 100),
            "sharpe": float(x.mean() / x.std() * math.sqrt(252)),
            "drawdown": drawdown(x),
            "worst_months": float(m.loc[worst, c].mean() * 100),
            "corr": float(m[c].corr(m["SPY"])),
            "corr_worst": float(m.loc[worst, c].corr(m.loc[worst, "SPY"])),
            "beta": float(x.cov(daily["SPY"]) / daily["SPY"].var()),
            "skew": float(dist.loc[c, "skew"]),
            "kurt": float(dist.loc[c, "excess_kurtosis"]),
            "worst_days": [
                [str(t.date()), float(v / k[c] * 100)] for t, v in top.head(3).items()
            ],
            "best_days": [
                [str(t.date()), float(v / k[c] * 100)]
                for t, v in top.tail(3)[::-1].items()
            ],
        }
    years = (1 + daily).groupby(daily.index.year).prod() - 1
    eras = {
        "2006–2009": ("2006", "2009"),
        "2010–2019": ("2010", "2019"),
        "2020–2025": ("2020", "2025"),
    }
    return {
        "falls": rows,
        "claims": {c: leave_one_out(rows, c) for c in HEDGES},
        "claims_raw": {c: leave_one_out(rows, c, "raw") for c in HEDGES},
        "outside": outside(d, rows, k),
        "more": more(d, rows, k),
        "second_look": second_look(d, rows, k),
        "by_price": by_price(d, k),
        "gate_dating": gate_dating(d),
        "standard": standard(d, k),
        "histogram": histogram(d, k),
        "assets": table,
        "worst_months": int(worst.sum()),
        "months": int(len(m)),
        "months_corr": m.corr().round(4).to_dict(),
        "years": {
            c: {int(y): float(v * 100) for y, v in years[c].items()} for c in years
        },
        "eras": {
            e: {c: float(daily.loc[a:b, c].mean() * 252 * 100) for c in daily}
            for e, (a, b) in eras.items()
        },
        "books_error": {c: b.err for c, b in d.books.items()},
        "starts": {
            c: str(d.ex[c].first_valid_index().date()) for c in HEDGES + ["SPY"]
        },
    }


def paths(d, k) -> dict:
    """Per fall: SPY, the stock weight of the books and the running pay, by session from the high to the low."""
    out = {}
    for f in d.falls:
        h, lo = f["high"], f["low"]
        i, n = d.days.get_loc(h), d.days.get_loc(lo) - d.days.get_loc(h)
        row = {
            "session": list(range(n + 1)),
            "spy": ((d.wealth.iloc[i : i + n + 1] / d.wealth.iloc[i] - 1) * 100)
            .round(3)
            .tolist(),
        }
        for c, b in d.books.items():
            if d.days[i + 1] < b.total.index[0]:
                continue
            row["w_" + c] = (
                (b.stock_weight.reindex(d.days[i + 1 : i + n + 2]) * k[c] * 100)
                .round(2)
                .tolist()
            )
        out[str(h.date())] = row
    return out


def main() -> None:
    d = load()
    r = results(d)
    r["paths"] = paths(d, multiples(d))
    OUT.write_text(json.dumps(r, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print("wrote", OUT.name)


if __name__ == "__main__":
    main()
