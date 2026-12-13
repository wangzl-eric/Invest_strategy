# 2026-12-13: written by researcher etf-pairs-rv (goal G131) on the plan committed in 2db358b8 / 3711ce4f.
"""What IDEA-093 reads, and how much of it leaves this file.

``load_seen`` gives the frames of the seen years and stops at 2021-12-31. The years after that and the years before 2008
may become unseen years of a final run, so :func:`count_unseen` and :func:`count_old` hand back whole numbers only: how
many squeezes each definition counts. No date, size, return or alarm of those years leaves this file (plan, header).
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import liq_rules as sq  # noqa: E402

SEEN_END = pd.Timestamp("2021-12-31")
CUTOFF = pd.Timestamp("2025-09-30")
SEEN = (pd.Timestamp("2008-01-02"), SEEN_END)
UNSEEN = (pd.Timestamp("2022-01-03"), CUTOFF)
OLD = (pd.Timestamp("1993-07-01"), pd.Timestamp("2007-11-30"))
FIRST = "1993-01-01"
SIGNAL_FRED = [
    "VIXCLS",
    "VXVCLS",
    "DTWEXBGS",
    "DFF",
    "DTB3",
    "BAA10Y",
    "DFII10",
    "T10YIE",
    "DGS10",
    "WRESBAL",
]
DATASETS = ("yfinance/bars/etf_us/1d", "fred/macro/global/native")
FUTURES = ["SP500", "US5", "US10", "US20", "GOLD", "COPPER", "CRUDE_W", "DX"]


def described(series: list[str], end: pd.Timestamp) -> pd.DataFrame:
    """FRED values on the days they describe (outcomes only: a signal may not read these)."""
    from alpha_research.quant_data import research

    clock = min(end + pd.Timedelta(days=5), pd.Timestamp("2025-12-31"))
    f = research.load("fred", series, FIRST, end, research_clock=clock)
    return f.pivot(index="reference_date", columns="id", values="value")[series]


def bars(end: pd.Timestamp) -> SimpleNamespace:
    """ETF bars on SPY's sessions, cash per session and returns over cash, to ``end``."""
    from knowledge.shared.eda.data import load_cash, load_etf_panel

    panel = load_etf_panel(sq.UNIVERSE, clock=str(end.date()), start=FIRST)
    days = panel["ret"]["SPY"].dropna().index
    panel = {k: v.reindex(days) for k, v in panel.items()}
    cash = load_cash(days, clock=str(end.date()))
    return SimpleNamespace(
        panel=panel, days=days, cash=cash, ex=panel["ret"].sub(cash, axis=0)
    )


def label_days(
    b: SimpleNamespace, window: tuple, outcome: pd.DataFrame
) -> dict[str, pd.Series]:
    """Squeeze days of both definitions inside ``window``; the last ten sessions of the window are left out."""
    w = sq.mix_weights(b.ex[sq.UNIVERSE], sq.SLEEVES)
    parts = sq.sleeve_results(w, b.ex, sq.SLEEVES)
    usd, baa = outcome["DTWEXBGS"], outcome["BAA10Y"]
    at_usd, at_baa = sq.on_sessions(usd, b.days), sq.on_sessions(baa, b.days)
    up_usd = np.log(at_usd.shift(-sq.H) / at_usd)
    up_baa = at_baa.shift(-sq.H) - at_baa
    move_usd = sq.on_sessions(sq.ordinary_move(usd, log=True), b.days)
    move_baa = sq.on_sessions(sq.ordinary_move(baa, log=False), b.days)
    d1 = sq.d1_days(parts, up_usd, move_usd, up_baa, move_baa, breadth=4)
    falling = (
        (parts.sum(axis=1, skipna=False) <= -sq.LOSS)
        & ((parts < 0).sum(axis=1) >= 4)
        & (up_baa >= sq.MOVES * move_baa)
        & (up_usd < 0)
    )
    inside = b.days[(b.days >= window[0]) & (b.days <= window[1])]
    use = inside[: -sq.H]
    return {
        "d1": d1.reindex(use).fillna(False),
        "d2": sq.d2_days(b.ex, up_usd).reindex(use).fillna(False),
        "dollar_falls": falling.reindex(use).fillna(False),
        "weights": w.reindex(inside),
        "parts": parts.reindex(use),
        "moves": pd.DataFrame(
            {
                "dollar": up_usd / move_usd,
                "spread": up_baa / move_baa,
            }
        ).reindex(use),
    }


def count_unseen() -> dict[str, int]:
    """2022-01-03 to 2025-09-30: the number of squeezes, and nothing else."""
    b = bars(CUTOFF)
    lab = label_days(b, UNSEEN, described(["DTWEXBGS", "BAA10Y"], CUTOFF))
    return {
        "d1": len(sq.squeezes(lab["d1"])),
        "d2": len(sq.squeezes(lab["d2"])),
        "sessions": int(len(lab["d1"])),
    }


# --------------------------------------------------------------------------------- the years before 2008
def par_bond(yield_pct: pd.Series, years: int = 20) -> pd.Series:
    """Daily return of a par bond with half-yearly coupons, bought yesterday at par and priced at today's yield."""
    y = yield_pct.dropna() / 100
    old, new = y.shift(1), y
    gap = y.index.to_series().diff().dt.days / 365.25
    n = 2 * years
    v = (1 + new / 2) ** (-n)
    price = old / new * (1 - v) + v
    return (price - 1 + old * gap).dropna()


def futures_returns(end: pd.Timestamp) -> pd.DataFrame:
    """Daily returns of the old futures: the move of the roll-adjusted price over yesterday's traded price.

    A futures return is already over cash. Nothing before January 1993 is kept."""
    from alpha_research.quant_data.pipelines.ingest_pysystemtrade import (
        load_pysystemtrade,
    )

    out = {}
    for name in FUTURES:
        adj = load_pysystemtrade("adjusted", [name], daily=True)
        raw = load_pysystemtrade("multiple", [name], daily=True)
        a = adj.set_index("session_date")["price"].dropna()
        r = raw.set_index("session_date")["price"].dropna()
        a, r = a.loc[FIRST:end], r.loc[FIRST:end]
        both = a.index.intersection(r.index)
        out[name] = a.loc[both].diff() / r.loc[both].shift(1)
    return pd.DataFrame(out)


def old_frame(end: pd.Timestamp) -> SimpleNamespace:
    """Four sleeves, the dollar future and the Baa spread on SPY's sessions, January 1993 to ``end``."""
    from knowledge.shared.eda.data import load_cash, load_etf_panel

    days = (
        load_etf_panel(["SPY"], clock=str(end.date()), start=FIRST)["ret"]["SPY"]
        .dropna()
        .index
    )
    fut = futures_returns(end)
    f = described(["BAA10Y", "DGS10"], end)
    cash = load_cash(days, clock=str(end.date()))
    baa = par_bond((f["BAA10Y"] + f["DGS10"]).dropna())
    level = pd.DataFrame(
        {c: sq.on_sessions((1 + fut[c].dropna()).cumprod(), days) for c in fut}
    )
    level["BAA20"] = sq.on_sessions((1 + baa).cumprod(), days)
    ex = level.pct_change(fill_method=None)
    ex["BAA20"] = ex["BAA20"] - cash
    return SimpleNamespace(
        days=days, ex=ex, dollar=level["DX"], spread=f["BAA10Y"], cash=cash
    )


def old_label_days(o: SimpleNamespace, window: tuple) -> pd.Series:
    cols = [c for names in sq.OLD_SLEEVES.values() for c in names]
    w = sq.mix_weights(o.ex[cols], sq.OLD_SLEEVES)
    parts = sq.sleeve_results(w, o.ex, sq.OLD_SLEEVES)
    at = sq.on_sessions(o.spread, o.days)
    d1 = sq.d1_days(
        parts,
        np.log(o.dollar.shift(-sq.H) / o.dollar),
        sq.ordinary_move(o.dollar, log=True).reindex(o.days),
        at.shift(-sq.H) - at,
        sq.on_sessions(sq.ordinary_move(o.spread, log=False), o.days),
        breadth=3,
    )
    inside = o.days[(o.days >= window[0]) & (o.days <= window[1])]
    return d1.reindex(inside[: -sq.H]).fillna(False)


def count_old() -> dict[str, int]:
    """1993-07 to 2007-11 on the older label: the number of squeezes, and nothing else."""
    lab = old_label_days(old_frame(OLD[1]), OLD)
    return {"d1_old": len(sq.squeezes(lab)), "sessions": int(len(lab))}


def count_old_label_in_seen_years() -> tuple[pd.Series, SimpleNamespace]:
    """The older label on the seen years, to compare with D1 day by day (seen years only)."""
    o = old_frame(SEEN_END)
    return old_label_days(o, SEEN), o


# --------------------------------------------------------------------------------- the seen years
def lake_root() -> Path:
    from alpha_research.quant_data.qconfig import QuantDataSettings

    return QuantDataSettings.from_env().data_lake_root


def load_seen() -> SimpleNamespace:
    """Everything the checks read, cut at 2021-12-31."""
    from alpha_research.quant_data import research
    from knowledge.shared.eda.data import load_fred

    used, _ = research.check_verified(list(DATASETS))
    b = bars(SEEN_END)
    fred = load_fred(SIGNAL_FRED, on=b.days, start=FIRST, clock=str(SEEN_END.date()))
    outcome = described(["DTWEXBGS", "BAA10Y"], SEEN_END)
    lab = label_days(b, SEEN, outcome)
    one, per_fund = sq.indicators(b.panel, b.ex, fred)
    pct, five, average = sq.readings(one, per_fund)
    start = average.first_valid_index()
    win = b.days[b.days >= start]
    curve = fred["VIXCLS"] / fred["VXVCLS"]
    gates = {
        "vix": sq.vix_gate(curve.loc[win]),
        "pair": sq.pair_gate(curve.loc[win], pct.loc[win]),
        "five": sq.five_gate(average.loc[win]),
    }
    return SimpleNamespace(
        used=used,
        bars=b,
        fred=fred,
        outcome=outcome,
        lab=lab,
        one=one,
        per_fund=per_fund,
        pct=pct,
        five=five,
        average=average,
        win=win,
        gates=gates,
    )


def holes(end: pd.Timestamp, since: pd.Timestamp) -> dict[str, object]:
    """Missing values between ``since`` and ``end``: counts and first dates, no value."""
    b = bars(end)
    out = {}
    for field in ("ret", "open", "high", "low", "volume"):
        f = b.panel[field][sq.UNIVERSE]
        f = f.where(f > 0) if field == "volume" else f
        miss = {}
        for c in f:
            first = b.panel["ret"][c].first_valid_index()
            n = int(f[c].loc[max(first, since) : end].isna().sum())
            if n:
                miss[c] = n
        out[field] = miss
    f = described(SIGNAL_FRED, end)
    gaps = {}
    for c in f:
        v = f[c].dropna().loc[since:end]
        gaps[c] = int(v.index.to_series().diff().dt.days.max())
    out["fred_longest_gap_days"] = gaps
    return out


def starts() -> dict[str, str]:
    """First day of every input, from January 1993 at the earliest."""
    b = bars(SEEN_END)
    out = {c: str(b.panel["ret"][c].first_valid_index().date()) for c in sq.UNIVERSE}
    f = described(SIGNAL_FRED, SEEN_END)
    out.update({c: str(f[c].first_valid_index().date()) for c in f})
    fut = futures_returns(SEEN_END)
    out.update({c: str(fut[c].first_valid_index().date()) for c in fut})
    return out
