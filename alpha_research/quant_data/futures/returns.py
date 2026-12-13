"""Point-in-time daily futures returns: CME continuous, EIA rolled, and the splice (UP-6, F4).

Signals and screens read futures through **returns only** (DX40, UP-6 design §3):
back-adjusted levels change after every later roll, returns do not.

* :func:`continuous_returns` — the CME continuous series' daily return, one per
  session, ``panama.diff() / unadjusted.shift(1)``. On a roll date ``panama.diff()`` is
  the old contract's settle change and ``unadjusted`` the session before is the old
  contract's settle, so the return is always the return of the contract held
  overnight. It stays defined through a non-positive settle (CL on 2020-04-20),
  where ``ratio.pct_change()`` is NaN.
* :func:`eia_held_returns` — the EIA NYMEX history has settles of the four nearest
  contracts but no contract identity. The rolled return **holds contract 2**: on
  the first session after a contract-1 last trade, yesterday's contract 2 has
  become today's contract 1, so the return is ``c1[t] / c2[t-1] - 1``; on every
  other session ``c2[t] / c2[t-1] - 1``. Contract 2 is never the expiring
  contract. Last-trade dates come from the NYMEX rules in ``contracts.yaml``
  (CL, NG, HO, RB).
* :func:`reconcile_eia_cme` — the same hold-contract-2 return computed from the
  CME chain ranks (EIA contract *k* = chain rank *k-1*) over the overlap
  (2010-06 → 2024-04): checks the method and the data, before EIA history is used.
* :func:`futures_returns` — one daily return series per root: EIA rolled returns
  before the first CME continuous return, CME after (CL, NG, HO, RB; the HO and RB
  chain is the 2026-12 extension, ``cme_ext``); CME only for every other root.
  ``source`` says which, ``available`` the day the settle was first known.

Every return is dated on the **session it was earned in** (G111), so it lines up with an
ETF's return of that day, with a calendar month and with a window counted in sessions. It
is known after that session and before the next one opens: CME's final settles come out the
same evening, most Friday ones on Sunday afternoon, EIA's are stamped 18:00 New York. A
decision taken after session *t* and traded at *t+1* may therefore use it; anything that
needs the publication day reads ``available``. Until 2026-12-13 the CME returns sat on the
publication day itself, with Friday's return on Sunday and zero returns on repeated
sessions; ``continuous_returns(cs, dated="available")`` still gives that index, for the
studies that were recorded on it.
"""

from __future__ import annotations

from typing import Callable, Optional

import numpy as np
import pandas as pd

from alpha_research.quant_data.futures.continuous import (
    ContinuousSeries,
    by_session,
    continuous,
)
from alpha_research.quant_data.futures.spec import (
    MONTH_CODES,
    get_spec,
    last_trade_date,
)
from alpha_research.quant_data.qconfig import QuantDataSettings

#: EIA products and the root whose last-trade rule dates their contracts
EIA_PRODUCTS = ("CL", "HO", "RB", "NG")
#: CME roots that have an EIA history to splice in front of the chain
EIA_SPLICE = ("CL", "NG", "HO", "RB")
#: roots with EIA history only: none since the CME extension (``cme_ext``, 2026-12-07)
#: holds HO and RB; kept so callers can still ask
EIA_ONLY: tuple[str, ...] = ()
HOLD = 2
RETURN_COLUMNS = ["ret", "source", "available"]

EiaReader = Callable[[], pd.DataFrame]
ChainReader = Callable[[str], pd.DataFrame]


# --------------------------------------------------------------------------- CME
def continuous_returns(cs: ContinuousSeries, dated: str = "session") -> pd.Series:
    """Daily return of the contract held overnight, one per session, dated on the session.

    ``dated="available"`` keeps the index of ``cs`` as built (one row per publication day:
    Friday's return on Sunday, a zero on each repeated session). It exists to replay the
    studies recorded before G111; do not pair it with anything dated by session.
    """
    if dated not in ("session", "available"):
        raise ValueError(f"dated must be 'session' or 'available', got {dated!r}")
    s = (by_session(cs) if dated == "session" else cs).series
    prev = s["unadjusted"].shift(1)
    ret = s["panama"].diff() / prev.where(prev != 0)
    return ret.rename(cs.root)


# --------------------------------------------------------------------------- EIA
def last_trade_dates(product: str, start_year: int, end_year: int) -> pd.DatetimeIndex:
    """Rule-based last-trade dates of every monthly contract in [start_year, end_year]."""
    rule = get_spec(product).last_trade
    days = [
        last_trade_date(rule, year, month)
        for year in range(start_year, end_year + 1)
        for month in range(1, len(MONTH_CODES) + 1)
    ]
    return pd.DatetimeIndex(sorted(days))


def nearby_panel(frame: pd.DataFrame, product: str) -> pd.DataFrame:
    """``date × contract`` settles of one EIA product (columns 1..4)."""
    f = frame[frame["product"] == product]
    wide = f.pivot_table(
        index="date", columns="contract", values="settle", aggfunc="last"
    )
    wide.index = pd.DatetimeIndex(wide.index, name="date")
    return wide.sort_index()


def held_returns(
    panel: pd.DataFrame, expiries: pd.DatetimeIndex, hold: int = HOLD
) -> pd.DataFrame:
    """Hold-contract-``hold`` returns from a nearby panel and contract-1 last trades.

    A row of the output is a session where contract ``hold`` settled and the previous
    such session exists. ``switch`` marks a session whose interval (prev, t] spans a
    contract-1 last trade; the return then compares ``c[hold-1]`` today with
    ``c[hold]`` yesterday. Two last trades inside one interval (a gap of a month or
    more) leave the return NaN.
    """
    held = panel[hold].dropna()
    held = held[held.index.notna()]
    prev_date = held.index.to_series().shift(1)
    prev_px = held.shift(1)
    # number of last trades L with prev <= L < t
    lo = np.searchsorted(
        expiries.values, prev_date.values.astype("datetime64[ns]"), "left"
    )
    hi = np.searchsorted(expiries.values, held.index.values, "left")
    n_switch = pd.Series(hi - lo, index=held.index).where(prev_date.notna(), 0)
    near = panel[hold - 1].reindex(held.index) if hold > 1 else held
    today = held.where(n_switch == 0, near)
    ret = (today / prev_px.where(prev_px > 0) - 1).where(n_switch <= 1)
    out = pd.DataFrame(
        {"ret": ret, "switch": n_switch == 1, "prev_date": prev_date, "settle": held}
    )
    return out.iloc[1:]


def read_eia(settings: Optional[QuantDataSettings] = None) -> pd.DataFrame:
    """The EIA clean layer (all products, contracts 1-4)."""
    from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
    from alpha_research.quant_data.pipelines.ingest_eia_futures import (
        EIA_ID,
        read_clean,
    )
    from alpha_research.quant_data.spec import DatasetLayer

    settings = settings or QuantDataSettings.from_env()
    lake = DataLakeConfig(root=settings.data_lake_root)
    return read_clean(dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=EIA_ID))


def eia_held_returns(
    product: str, frame: Optional[pd.DataFrame] = None, hold: int = HOLD
) -> pd.DataFrame:
    """Hold-contract-2 rolled returns of one EIA product."""
    if product not in EIA_PRODUCTS:
        raise KeyError(f"{product!r} is not an EIA product ({EIA_PRODUCTS})")
    frame = read_eia() if frame is None else frame
    panel = nearby_panel(frame, product)
    if panel.empty or hold not in panel.columns:
        return pd.DataFrame(columns=["ret", "switch", "prev_date", "settle"])
    years = panel.index.year
    expiries = last_trade_dates(product, int(years.min()) - 1, int(years.max()) + 1)
    return held_returns(panel, expiries, hold)


# ----------------------------------------------------------------- reconciliation
def chain_as_nearby(chain: pd.DataFrame, product: str) -> pd.DataFrame:
    """The CME chain ``(session_date, rank, settle)`` in EIA shape (contract = rank+1)."""
    c = chain[chain["rank"].between(0, 3)]
    return pd.DataFrame(
        {
            "date": pd.to_datetime(c["session_date"]),
            "product": product,
            "contract": c["rank"].astype(int) + 1,
            "settle": c["settle"],
        }
    )


def reconcile_eia_cme(
    product: str,
    eia: Optional[pd.DataFrame] = None,
    chain: Optional[pd.DataFrame] = None,
    *,
    tol: float = 1e-3,
) -> dict:
    """EIA hold-contract-2 returns against the same returns from the CME chain ranks.

    Also reports the correlation with the CME continuous series (a different roll
    rule — OI crossover — so close, not equal).
    """
    if chain is None:
        from alpha_research.quant_data.verify_eia_futures import read_chain

        chain = read_chain(product)
    ours = eia_held_returns(product, eia)
    theirs = eia_held_returns(product, chain_as_nearby(chain, product))
    lo = max(ours.index.min(), theirs.index.min())
    hi = min(ours.index.max(), theirs.index.max())
    a, b = ours.loc[lo:hi, "ret"], theirs.loc[lo:hi, "ret"]
    common = a.dropna().index.intersection(b.dropna().index)
    diff = (a[common] - b[common]).abs()
    within = diff <= tol
    # A session one source has and the other lacks changes the interval of the next
    # return; on sessions with the same previous session the two must agree.
    same = ours.loc[common, "prev_date"] == theirs.loc[common, "prev_date"]
    switch_a = set(ours.loc[lo:hi].index[ours.loc[lo:hi, "switch"]])
    switch_b = set(theirs.loc[lo:hi].index[theirs.loc[lo:hi, "switch"]])
    return {
        "product": product,
        "window": [str(lo.date()), str(hi.date())],
        "common": int(len(common)),
        "match": round(float(within.mean()), 6) if len(common) else None,
        "same_calendar": int(same.sum()),
        "match_same_calendar": round(float(within[same].mean()), 6)
        if same.any()
        else None,
        "max_abs_diff": round(float(diff.max()), 6) if len(common) else None,
        "corr": round(float(a[common].corr(b[common])), 6) if len(common) else None,
        "ann_return_eia": round(float(a[common].mean() * 252), 6),
        "ann_return_cme": round(float(b[common].mean() * 252), 6),
        "switches_eia": len(switch_a),
        "switches_cme": len(switch_b),
        "switches_same": len(switch_a & switch_b),
        "worst": [
            {"date": str(d.date()), "eia": float(a[d]), "cme": float(b[d])}
            for d in diff[~within].sort_values(ascending=False).index[:5]
        ],
    }


# ------------------------------------------------------------------------ splice
def splice(eia: pd.Series, cme: pd.Series) -> pd.DataFrame:
    """EIA returns strictly before the first CME return, CME from then on."""
    cme = cme.dropna()
    eia = eia.dropna()
    if cme.empty:
        out = eia.to_frame("ret")
        out["source"] = "eia_c2"
        return out
    tail = cme.to_frame("ret")
    tail["source"] = "cme_continuous"
    if eia.empty:  # a root with no EIA history (every root outside EIA_SPLICE)
        out = tail
    else:
        head = eia[eia.index < cme.index.min()].to_frame("ret")
        head["source"] = "eia_c2"
        out = pd.concat([head, tail])
    out.index.name = "date"
    return out


def futures_returns(
    root: str,
    start: str | pd.Timestamp = "1980-01-01",
    end: Optional[str | pd.Timestamp] = None,
    *,
    use_eia: bool = True,
    settings: Optional[QuantDataSettings] = None,
    eia: Optional[pd.DataFrame] = None,
    cme: Optional[ContinuousSeries] = None,
) -> pd.DataFrame:
    """Daily returns of one root by session in [start, end]: ``ret``, ``source`` and the
    day the settle was first known, ``available``."""
    root = root.upper()
    lo = pd.Timestamp(start)
    hi = pd.Timestamp(end) if end is not None else None
    eia_ret = pd.Series(dtype=float, index=pd.DatetimeIndex([], name="date"))
    if use_eia and root in EIA_SPLICE + EIA_ONLY:
        frame = read_eia(settings) if eia is None else eia
        eia_ret = eia_held_returns(root, frame)["ret"]
    if root in EIA_ONLY:
        out = splice(eia_ret, pd.Series(dtype=float))
        out["available"] = out.index
    else:
        if cme is None:
            cme_start = max(lo, pd.Timestamp("2010-01-01"))
            cme = continuous(root, cme_start, hi, settings=settings)
        cme = by_session(cme)
        out = splice(eia_ret, continuous_returns(cme))
        # an EIA settle is stamped the evening of its session
        known = cme.series["available"].reindex(out.index)
        out["available"] = out.index.to_series().where(out["source"] == "eia_c2", known)
    out = out[out.index >= lo]
    if hi is not None:
        out = out[out.index <= hi]
    return out.reindex(columns=RETURN_COLUMNS)


__all__ = [
    "EIA_ONLY",
    "EIA_PRODUCTS",
    "EIA_SPLICE",
    "chain_as_nearby",
    "continuous_returns",
    "eia_held_returns",
    "futures_returns",
    "held_returns",
    "last_trade_dates",
    "nearby_panel",
    "read_eia",
    "reconcile_eia_cme",
    "splice",
]
