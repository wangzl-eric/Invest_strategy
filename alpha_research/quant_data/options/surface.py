"""Per-expiry implied-vol smiles from the point-in-time option chain (WP-1.2).

Input is the lake chain read with ``pit=True`` (:func:`quant_data.lake.get_option_chain`):
every row carries the availability ``date`` of its settle and the session it
describes in ``reference_date``. One session is processed as of its **primary
availability date** — the date most of its settles became known. Rows that arrived
later (a corrected strike) were not knowable then and are dropped from that
session's smile, so a smile never mixes information from two dates.

Pipeline per session:

1. **Forward** per underlying future (``underlying_id``): the signed-off futures
   settle of that contract for the same session (``forward_source="futures"``).
   The futures chain is two contracts deep for ES, so options on deferred futures
   use the put-call-parity forward instead: ``C - P = DF·(F - K)`` regressed on
   near-the-money strikes of each *European* expiry on that future, median across
   expiries (``"parity"``). American (quarterly) prices only bound parity, so they
   never set a forward.
2. **Time to expiry** ``T`` = (expiration instant − the session's settlement
   instant) / 365 days, settlement time and zone from the futures spec table.
3. **Rate** — the FRED effective fed funds rate (DFF) known on the availability
   date (as-of join). Its effect on the out-of-the-money vols used here is far
   below a hundredth of a vol point at these tenors.
4. **Implied vol** of out-of-the-money options only (puts below the forward,
   calls at or above it — the liquid side), Black-76, American rows
   de-Americanised (:func:`black76.implied_vol`, exercise style per parent from
   ``parents.yaml``). Strikes listed in several European parents for the same
   expiry instant settle identically (verifier P3d) and are deduplicated.
5. **Smile summary** per (session, expiry instant, underlying, exercise style):
   ATM vol by linear interpolation in log-moneyness ``k = ln(K/F)`` between the
   nearest OTM put below and OTM call above the forward; 25-delta call / put vols
   by linear interpolation in *forward* delta (``N(d1)`` / ``N(d1) − 1``).
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from alpha_research.quant_data.options.black76 import black76_delta, implied_vol
from alpha_research.quant_data.options.spec import load_parents, session_close

log = logging.getLogger(__name__)

DAY_YEARS = 1.0 / 365.0
MIN_T = 1.0 * DAY_YEARS  # same-day expiries settle against a fixing, not the settle
MAX_T = 1.0  # longest expiry kept (years); constant maturities go to 90 days
MIN_PRICE = 0.5  # OTM settles below 2 ES ticks carry no usable vol information
K_WIDTH = 1.2  # keep |ln K/F| <= K_WIDTH * sqrt(T) + K_PAD (25-delta up to σ≈150%)
K_PAD = 0.02
ATM_BAND = 0.05  # nearest OTM strikes must lie within ±5% of the forward
PARITY_BAND = 0.03  # strikes within ±3% of the rough forward enter the parity fit
PARITY_MIN_PAIRS = 4
DELTA_WING = 0.25

OPTION_COLUMNS = [
    "session_date",
    "asset",
    "underlying",
    "underlying_id",
    "option_type",
    "strike",
    "expiration",
    "settle",
    "settle_conflict",
]

SMILE_COLUMNS = [
    "date",
    "reference_date",
    "expiration",
    "underlying",
    "underlying_id",
    "exercise",
    "parents",
    "tenor_days",
    "T",
    "forward",
    "forward_source",
    "rate",
    "n_iv",
    "atm_iv",
    "iv_25c",
    "iv_25p",
    "k_25c",
    "k_25p",
]


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------


def _exercise_map() -> dict[str, str]:
    return {p: spec.exercise for p, spec in load_parents().items()}


def primary_rows(options: pd.DataFrame) -> pd.DataFrame:
    """Keep, per session, the rows known on its primary availability date.

    The primary date is the most frequent ``date`` among the session's rows (ties:
    the earliest). Later rows are corrections that were not knowable then.
    """
    counts = (
        options.groupby(["reference_date", "date"]).size().rename("n").reset_index()
    )
    counts = counts.sort_values(
        ["reference_date", "n", "date"], ascending=[True, False, True]
    )
    primary = counts.drop_duplicates("reference_date").set_index("reference_date")[
        "date"
    ]
    keep = (
        options["date"].to_numpy() == options["reference_date"].map(primary).to_numpy()
    )
    late = int((~keep).sum())
    if late:
        log.info(
            "dropped %d late-arriving option row(s) (not known on the primary date)",
            late,
        )
    return options[keep]


def prepare_options(options: pd.DataFrame) -> pd.DataFrame:
    """Clean PIT chain rows: valid settles, exercise style, time to expiry."""
    d = options[options["settle"].notna()].copy()
    if "settle_conflict" in d:
        d = d[~d["settle_conflict"].fillna(False).astype(bool)]
    d["date"] = pd.to_datetime(d["date"])
    d["reference_date"] = pd.to_datetime(d["reference_date"])
    d = primary_rows(d)
    styles = _exercise_map()
    d["parent"] = d["asset"].astype(str).str.upper()
    unknown = sorted(set(d["parent"]) - set(styles))
    if unknown:
        raise KeyError(f"option parents {unknown} missing from parents.yaml")
    d["exercise"] = d["parent"].map(styles)
    expiration = pd.to_datetime(d["expiration"], utc=True)
    # each parent's session closes at its own futures settlement (ES 15:00 CT, ZB 14:00 CT)
    roots = d["parent"].map({p: s.underlying_root for p, s in load_parents().items()})
    close = pd.Series(pd.NaT, index=d.index, dtype="datetime64[ns, UTC]")
    for root in roots.unique():
        m = roots == root
        close[m] = session_close(d.loc[m, "reference_date"], root)
    d["T"] = (expiration - close).dt.total_seconds().to_numpy() / (365.0 * 86400.0)
    d["expiration"] = expiration
    return d[(d["T"] >= MIN_T) & (d["T"] <= MAX_T)]


def parity_forwards(options: pd.DataFrame) -> pd.DataFrame:
    """Put-call-parity forward per (session, underlying_id) from European expiries."""
    g = ["reference_date", "underlying_id", "expiration"]
    eu = options[options["exercise"] == "european"]
    eu = eu.drop_duplicates(g + ["strike", "option_type"])
    c = eu[eu["option_type"] == "C"].set_index(g + ["strike"])["settle"]
    p = eu[eu["option_type"] == "P"].set_index(g + ["strike"])["settle"]
    x = pd.concat({"c": c, "p": p}, axis=1, join="inner")
    x = x[(x["c"] > 0) & (x["p"] > 0)].reset_index()
    if x.empty:
        return pd.DataFrame(
            columns=["reference_date", "underlying_id", "parity_forward"]
        )
    x["y"] = x["c"] - x["p"]
    # Rough forward: the strike where |C - P| is smallest, shifted by C - P there.
    idx = x.groupby(g)["y"].transform(lambda s: s.abs().idxmin()).to_numpy()
    x["k0"] = x.loc[idx, "strike"].to_numpy() + x.loc[idx, "y"].to_numpy()
    x = x[(x["strike"] / x["k0"] - 1.0).abs() <= PARITY_BAND]
    s = (
        x.assign(xy=x["strike"] * x["y"], xx=x["strike"] ** 2)
        .groupby(g)
        .agg(
            n=("y", "size"),
            sx=("strike", "sum"),
            sy=("y", "sum"),
            sxy=("xy", "sum"),
            sxx=("xx", "sum"),
        )
    )
    s = s[s["n"] >= PARITY_MIN_PAIRS]
    slope = (s["n"] * s["sxy"] - s["sx"] * s["sy"]) / (s["n"] * s["sxx"] - s["sx"] ** 2)
    icept = (s["sy"] - slope * s["sx"]) / s["n"]
    fwd = pd.DataFrame({"df": -slope, "fwd": icept / -slope}).reset_index()
    fwd = fwd[(fwd["df"] > 0) & (fwd["df"] <= 1.0 + 1e-6)]
    return (
        fwd.groupby(["reference_date", "underlying_id"])["fwd"]
        .median()
        .rename("parity_forward")
        .reset_index()
    )


def attach_forwards(options: pd.DataFrame, futures: pd.DataFrame) -> pd.DataFrame:
    """Forward per row: futures settle via ``underlying_id``, else parity forward.

    Adds ``forward``, ``forward_source`` and ``forward_date`` (availability date of
    the futures settle; the option row's own date for a parity forward).
    """
    fut = futures[futures["settle"].notna()][
        ["reference_date", "instrument_id", "settle", "date"]
    ].rename(
        columns={
            "instrument_id": "underlying_id",
            "settle": "futures_settle",
            "date": "futures_date",
        }
    )
    fut["reference_date"] = pd.to_datetime(fut["reference_date"])
    fut["futures_date"] = pd.to_datetime(fut["futures_date"])
    fut = fut.drop_duplicates(["reference_date", "underlying_id"], keep="last")
    par = parity_forwards(options)
    out = options.merge(fut, on=["reference_date", "underlying_id"], how="left")
    out = out.merge(par, on=["reference_date", "underlying_id"], how="left")
    has_fut = out["futures_settle"].notna()
    out["forward"] = out["futures_settle"].where(has_fut, out["parity_forward"])
    out["forward_source"] = np.where(
        has_fut, "futures", np.where(out["parity_forward"].notna(), "parity", None)
    )
    out["forward_date"] = out["futures_date"].where(has_fut, out["date"])
    return out[out["forward"].notna() & (out["forward"] > 0)]


def attach_rates(options: pd.DataFrame, rates: pd.DataFrame) -> pd.DataFrame:
    """As-of join of the PIT short rate (``date``, ``rate`` in decimal) on ``asof``."""
    r = rates[["date", "rate"]].dropna().copy()
    r["date"] = pd.to_datetime(r["date"]).astype("datetime64[ns]")
    r = r.sort_values("date").drop_duplicates("date", keep="last")
    left = options.assign(asof=options["asof"].astype("datetime64[ns]")).sort_values(
        "asof"
    )
    out = pd.merge_asof(left, r.rename(columns={"date": "asof"}), on="asof")
    return out


# ---------------------------------------------------------------------------
# Smiles
# ---------------------------------------------------------------------------


def otm_vols(options: pd.DataFrame) -> pd.DataFrame:
    """Implied vols of the OTM options in a forward/rate-attached chain."""
    d = options.copy()
    d["k"] = np.log(d["strike"] / d["forward"])
    otm = np.where(d["option_type"] == "P", d["k"] < 0, d["k"] >= 0)
    near = d["k"].abs() <= K_WIDTH * np.sqrt(d["T"]) + K_PAD
    d = d[otm & near & (d["settle"] >= MIN_PRICE)]
    key = [
        "reference_date",
        "expiration",
        "underlying_id",
        "exercise",
        "strike",
        "option_type",
    ]
    d = d.drop_duplicates(key)
    if d.empty:
        return d.assign(iv=pd.Series(dtype=float), delta=pd.Series(dtype=float))
    d["iv"] = implied_vol(
        d["settle"].to_numpy(),
        d["forward"].to_numpy(),
        d["strike"].to_numpy(),
        d["T"].to_numpy(),
        d["rate"].fillna(0.0).to_numpy(),
        d["option_type"].to_numpy(),
        american=(d["exercise"] == "american").to_numpy(),
    )
    d = d[d["iv"].notna()]
    d["delta"] = black76_delta(
        d["forward"].to_numpy(),
        d["strike"].to_numpy(),
        d["T"].to_numpy(),
        d["iv"].to_numpy(),
        d["option_type"].to_numpy(),
    )
    return d


SMILE_KEY = ["reference_date", "expiration", "underlying_id", "exercise"]


def _crossing(side: pd.DataFrame, target: float, pick: str) -> pd.DataFrame:
    """Linear interpolation of iv (and k) at ``delta == target`` per smile.

    ``side`` holds one option type sorted by (smile, strike). A crossing is a pair
    of adjacent strikes whose deltas straddle the target; ``pick`` chooses the
    first or last crossing per smile (the one nearest the money).
    """
    s = side.reset_index(drop=True)
    same = (s[SMILE_KEY].shift(1) == s[SMILE_KEY]).all(axis=1)
    d0, d1 = s["delta"].shift(1), s["delta"]
    cross = same & ((d0 - target) * (d1 - target) <= 0) & (d0 != d1)
    i = np.flatnonzero(cross.to_numpy())
    if not len(i):
        return pd.DataFrame(columns=[*SMILE_KEY, "iv", "k"])
    w = (target - d0.iloc[i].to_numpy()) / (
        d1.iloc[i].to_numpy() - d0.iloc[i].to_numpy()
    )
    iv0, iv1 = s["iv"].to_numpy()[i - 1], s["iv"].to_numpy()[i]
    k0, k1 = s["k"].to_numpy()[i - 1], s["k"].to_numpy()[i]
    out = s.loc[i, SMILE_KEY].reset_index(drop=True)
    out["iv"] = iv0 + w * (iv1 - iv0)
    out["k"] = k0 + w * (k1 - k0)
    return out.drop_duplicates(SMILE_KEY, keep=pick)


def summarize_smiles(vols: pd.DataFrame) -> pd.DataFrame:
    """ATM and 25-delta vols per (session, expiry instant, underlying, exercise)."""
    if vols.empty:
        return pd.DataFrame(columns=SMILE_COLUMNS)
    v = vols.sort_values([*SMILE_KEY, "strike"])
    puts = v[v["option_type"] == "P"]
    calls = v[v["option_type"] == "C"]

    below = puts.drop_duplicates(SMILE_KEY, keep="last").set_index(SMILE_KEY)[
        ["k", "iv"]
    ]
    above = calls.drop_duplicates(SMILE_KEY, keep="first").set_index(SMILE_KEY)[
        ["k", "iv"]
    ]
    atm = below.join(above, lsuffix="_p", rsuffix="_c", how="inner")
    atm = atm[(atm["k_p"] >= -ATM_BAND) & (atm["k_c"] <= ATM_BAND)]
    w = (0.0 - atm["k_p"]) / (atm["k_c"] - atm["k_p"])
    atm_iv = (atm["iv_p"] + w * (atm["iv_c"] - atm["iv_p"])).rename("atm_iv")

    c25 = _crossing(calls, DELTA_WING, "first").set_index(SMILE_KEY)
    p25 = _crossing(puts, -DELTA_WING, "last").set_index(SMILE_KEY)

    meta = v.groupby(SMILE_KEY).agg(
        date=("asof", "max"),
        underlying=("underlying", "first"),
        parents=("parent", lambda s: ",".join(sorted(set(s)))),
        T=("T", "first"),
        forward=("forward", "first"),
        forward_source=("forward_source", "first"),
        rate=("rate", "first"),
        n_iv=("iv", "size"),
    )
    out = meta.join(atm_iv).join(c25.rename(columns={"iv": "iv_25c", "k": "k_25c"}))
    out = out.join(p25.rename(columns={"iv": "iv_25p", "k": "k_25p"})).reset_index()
    out["tenor_days"] = out["T"] * 365.0
    return (
        out[SMILE_COLUMNS]
        .sort_values(["date", "reference_date", "T"])
        .reset_index(drop=True)
    )


def expiry_smiles(
    options: pd.DataFrame,
    futures: pd.DataFrame,
    rates: pd.DataFrame,
) -> pd.DataFrame:
    """Per-expiry smile summaries, keyed by availability ``date``.

    ``options``: PIT option chain (lake reader columns, ``asset`` = parent);
    ``futures``: PIT futures chain of the underlying root; ``rates``: PIT short rate
    with columns ``date`` and ``rate`` (decimal). A smile's ``date`` is the later of
    its options' primary availability date and its futures settle's.
    """
    d = prepare_options(options)
    if d.empty:
        return pd.DataFrame(columns=SMILE_COLUMNS)
    d = attach_forwards(d, futures)
    d["asof"] = d[["date", "forward_date"]].max(axis=1)
    # One availability date per session: the latest input any of its smiles used.
    d["asof"] = d.groupby("reference_date")["asof"].transform("max")
    d = attach_rates(d, rates)
    return summarize_smiles(otm_vols(d))


def fred_rate(
    series_id: str = "DFF", start: str = "2010-01-01", settings=None
) -> pd.DataFrame:
    """PIT FRED rate from the lake as (``date``, ``rate`` decimal)."""
    from alpha_research.quant_data import lake

    raw = lake.scan(
        kind="macro",
        provider="fred",
        start=start,
        filters={"series_id": series_id},
        settings=settings,
    )
    if raw.empty:
        raise FileNotFoundError(f"FRED {series_id} not in the lake")
    return pd.DataFrame(
        {"date": pd.to_datetime(raw["date"]), "rate": raw["value"] / 100.0}
    )


__all__ = [
    "OPTION_COLUMNS",
    "SMILE_COLUMNS",
    "attach_forwards",
    "expiry_smiles",
    "fred_rate",
    "otm_vols",
    "parity_forwards",
    "prepare_options",
    "primary_rows",
    "summarize_smiles",
]
