"""IDEA-105 engine (G163): pysystemtrade only, 1993-01..2011-05, the definitions of eda_plan.md §0 (9fe20f3e).

Forecasts are G161's (``../2026-12-16_eda_managed-futures/cta.py``), unchanged. Nothing before 1993-01-01 is read (1970-1992
is reserved for G127) and nothing after 2011-05-31 is read from pysystemtrade. The cost parameters (tick, fee,
multiplier) come from the matching CME root's ``FuturesTerms``; the CME price is used only to put pysystemtrade's
price on the same unit (``unit_factor``), never as a return.
"""

from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Mapping, Optional, Sequence

import duckdb
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "cta", HERE.parent / "2026-12-16_eda_managed-futures" / "cta.py"
)
cta = importlib.util.module_from_spec(_spec)
sys.modules[
    "cta"
] = cta  # G161's engine, loaded by path so this folder's own modules are not shadowed
_spec.loader.exec_module(cta)

from alpha_research.backtests.native.futures import FuturesTerms  # noqa: E402
from alpha_research.quant_data.qconfig import QuantDataSettings  # noqa: E402

START, END = "1993-01-01", "2011-05-31"
CLASSES: Dict[str, list] = {
    "energy": ["CRUDE_W", "BRENT_W", "GAS_US", "HEATOIL", "GASOILINE"],
    "metals": ["GOLD", "SILVER", "COPPER", "PLAT", "PALLAD"],
    "agriculture": ["CORN", "SOYBEAN", "WHEAT", "KR_WHEAT", "SOYMEAL", "SOYOIL", "OATS", "RICE", "LIVECOW",
                    "LEANHOG", "FEEDCOW"],
}  # fmt: skip
CLASS_OF = {r: c for c, rs in CLASSES.items() for r in rs}
ROOTS = [r for rs in CLASSES.values() for r in rs]
CME = {"CRUDE_W": "CL", "BRENT_W": "BZ", "GAS_US": "NG", "HEATOIL": "HO", "GASOILINE": "RB", "GOLD": "GC",
       "SILVER": "SI", "COPPER": "HG", "PLAT": "PL", "PALLAD": "PA", "CORN": "ZC", "SOYBEAN": "ZS", "WHEAT": "ZW",
       "KR_WHEAT": "KE", "SOYMEAL": "ZM", "SOYOIL": "ZL", "OATS": "ZO", "RICE": "ZR", "LIVECOW": "LE",
       "LEANHOG": "HE", "FEEDCOW": "GF", "SP500": "ES", "US10": "ZN"}  # fmt: skip
LABEL = {"SP500": 0.6, "US10": 0.4}
MIN_CARRY_OBS = 20  # carry prices in the last 63 sessions for a root to enter


def lake() -> Path:
    return (
        Path(QuantDataSettings.from_env().data_lake_root)
        / "clean/pysystemtrade/futures_chain/pst/native"
    )


def _read(table: str, codes: Sequence[str], cols: str, end: str = END) -> pd.DataFrame:
    q = (f"select instrument, ts, session_date, {cols} from read_parquet('{lake()}/table={table}/**/*.parquet', "
         f"hive_partitioning=1) where session_date >= '{START}' and session_date <= '{end}' "
         f"and instrument in ({', '.join(repr(c) for c in codes)}) order by instrument, ts")  # fmt: skip
    df = duckdb.sql(q).df()
    df["session_date"] = pd.to_datetime(df["session_date"])
    return (
        df.groupby(["instrument", "session_date"]).last().reset_index()
    )  # the last snapshot of each session


def months(c: pd.Series) -> pd.Series:
    c = pd.to_numeric(c, errors="coerce") // 100  # yyyymm00 -> yyyymm
    return (c // 100) * 12 + (c % 100)


def unit_factor(root: str) -> float:
    """pysystemtrade price / CME settle, median over 2010-06-07..2010-12-31, to put the CME cost terms on
    pysystemtrade's unit. Read once, for costs only."""
    from alpha_research.quant_data.futures.continuous import by_session, continuous

    cs = by_session(continuous(CME[root], "2010-06-01", "2010-12-31"))
    cme = cs.series["unadjusted"]
    p = _read("multiple", [root], "price", end="2010-12-31").set_index("session_date")[
        "price"
    ]
    j = pd.concat([p, cme], axis=1).dropna()
    return float((j.iloc[:, 0] / j.iloc[:, 1]).median()) if len(j) else float("nan")


def load(roots: Sequence[str] = ROOTS) -> cta.Data:
    mul = _read("multiple", roots, "price, carry, price_contract, carry_contract")
    adj = _read("adjusted", roots, "price")
    ret, price, level, carry, cost, rolls = {}, {}, {}, {}, {}, {}
    for r in roots:
        m = mul[mul.instrument == r].set_index("session_date")
        a = adj[adj.instrument == r].set_index("session_date")["price"]
        if m.empty or a.empty:
            continue
        p = m["price"].where(m["price"] > 0)
        price[r], level[r] = p, a
        ret[r] = (a.diff() / p.shift(1)).where(p.shift(1).notna())
        pc, cc = months(m["price_contract"]), months(m["carry_contract"])
        dT = (cc - pc) / 12.0
        car = m["carry"].where(m["carry"] > 0)
        carry[r] = ((np.log(p) - np.log(car)) / dT).where(
            (dT != 0) & car.notna()
        )  # (ln near - ln far)/dT either way
        ch = m["price_contract"].ne(m["price_contract"].shift(1))
        rolls[r] = pd.DatetimeIndex(m.index[ch][1:])
        t, f = FuturesTerms.from_spec(CME[r]), unit_factor(r)
        cost[r] = (t.tick_size * f * t.slippage_ticks) / p + t.fee_per_contract / (
            t.multiplier / f * p
        )
    df = lambda d: pd.DataFrame(d).sort_index().loc[START:END]  # noqa: E731
    return cta.Data(df(ret), df(price), df(level), df(carry), rolls, df(cost))


def label_returns() -> pd.DataFrame:
    """Daily returns of SP500 and US10 (pysystemtrade, from 1993-01) and the 60/40 proxy."""
    d = load(list(LABEL))
    out = d.ret[list(LABEL)].copy()
    # a leg with no print that day (a bond holiday) is a 0 return, as in the books
    six = sum(w * out[c].fillna(0.0) for c, w in LABEL.items())
    out["6040"] = six.where(out.notna().any(axis=1))
    return out


def live(d: cta.Data, roots: Sequence[str] = ROOTS) -> pd.DataFrame:
    """§0 entry: 256 sessions of returns from 1993-01 and a carry price on 20 of the last 63 sessions; once in, stays."""
    n = d.ret[roots].notna().cumsum()
    c = d.carry.reindex(d.ret.index)[roots].notna().rolling(63, min_periods=1).sum()
    enter = (n >= cta.MIN_HISTORY) & (c >= MIN_CARRY_OBS)
    return (
        enter.cummax()
    )  # a state: a session with no print for one root keeps it live (its return is 0 that day)


def counted(lv: pd.DataFrame) -> pd.Series:
    """Month-ends at which every class has at least 2 live roots."""
    me = lv.groupby(lv.index.to_period("M")).tail(1)
    return pd.concat({c: me[[r for r in rs if r in me]].sum(axis=1) >= 2 for c, rs in CLASSES.items()},
                     axis=1).all(axis=1)  # fmt: skip


def run_book(
    d: cta.Data,
    forecast: pd.DataFrame,
    sig: pd.DataFrame,
    ok: pd.DataFrame,
    class_of: Mapping[str, str],
    start: Optional[pd.Timestamp] = None,
) -> cta.Book:
    """G161's run_book with the class map passed in and the live set ``ok`` given (the same for LO and TC)."""
    roots = list(ok.columns)
    ok = ok & forecast[roots].notna() & sig[roots].notna()
    cls = pd.Series({r: class_of[r] for r in roots})
    per_class = ok.T.groupby(cls).sum().T
    n_classes = (per_class > 0).sum(axis=1)
    b = pd.DataFrame(
        {r: cta.RISK / n_classes / per_class[class_of[r]] for r in roots}
    ).where(ok)
    unit = b / sig[roots]
    target = (forecast[roots] / 10.0 * unit).where(ok).fillna(0.0)
    tv, uv = target.to_numpy(), unit.fillna(0.0).to_numpy()
    w, cur = np.zeros_like(tv), np.zeros(tv.shape[1])
    for i in range(len(tv)):
        move = np.abs(tv[i] - cur) > cta.BUFFER * np.abs(uv[i])
        cur = np.where(move | (uv[i] == 0), tv[i], cur)
        w[i] = cur
    W = pd.DataFrame(w, index=target.index, columns=roots)
    if start is not None:
        W.loc[: start - pd.Timedelta(days=1)] = 0.0
    R = d.ret[roots].reindex(W.index).fillna(0.0)
    held = W.shift(1).fillna(0.0)
    roll = pd.DataFrame(0.0, index=W.index, columns=roots)
    for r in roots:
        days = d.rolls[r].intersection(W.index)
        roll.loc[days, r] = 2.0 * held.loc[days, r].abs()
    turnover = (W - held).abs() + roll
    cost_c = turnover * d.cost_rate[roots].reindex(W.index).ffill().fillna(0.0)
    net_c = held * R - cost_c
    return cta.Book(
        (held * R).sum(axis=1),
        net_c.sum(axis=1),
        cost_c.sum(axis=1),
        W,
        net_c,
        turnover,
    )


@dataclass
class Arms:
    d: cta.Data
    sig: pd.DataFrame
    trend: pd.DataFrame
    carry: pd.DataFrame
    F: pd.DataFrame
    ok: pd.DataFrame
    start: pd.Timestamp
    books: Dict[str, cta.Book]


def build(
    d: cta.Data,
    roots: Sequence[str],
    class_of: Mapping[str, str],
    ok: pd.DataFrame,
    start: pd.Timestamp,
    speeds=cta.SPEEDS,
) -> Arms:
    sig = cta.ann_vol(d.ret[roots])
    sub = cta.Data(d.ret[roots], d.price[roots], d.level[roots], d.carry.reindex(columns=roots), d.rolls,
                   d.cost_rate[roots])  # fmt: skip
    tr, ca = cta.trend_forecast(sub, sig, speeds), cta.carry_forecast(
        sub, sig
    ).reindex_like(sig)
    F = cta.combined(tr, ca)
    ten = pd.DataFrame(10.0, index=sig.index, columns=roots)
    books = {
        "LO": run_book(sub, ten, sig, ok, class_of, start),
        "TC": run_book(sub, F, sig, ok, class_of, start),
        "trend": run_book(sub, tr, sig, ok, class_of, start),
        "carry": run_book(sub, ca.where(ca.notna(), 0.0), sig, ok, class_of, start),
    }
    return Arms(sub, sig, tr, ca, F, ok, start, books)
