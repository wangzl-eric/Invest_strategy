"""IDEA-088 EDA: the daily option-chain measures, their yardsticks and the SPY / IEF prices.

2026-12-12: written by Claude (researcher afml-etf-meta, theme option-structure, goal G102), with every
definition fixed in eda_plan.md §0 before this script first ran.

- Chain aggregates (ES parents ES, EW, EW1, EW2, EW4; OZB) are read month by month with the reader's
  point-in-time anchor ``open_interest``: ``date`` is the day the open interest became known, and a
  cleared volume that arrived on a later day is null. Each session's aggregate is placed at the most
  common availability date of its rows, from rows known by then.
- The out-of-the-money put share takes each (session, expiry)'s forward from the built ``iv_expiry``
  features; rows with no forward are dropped and counted.
- The left-out ES parents (EW3 and the Monday to Thursday weeklies) are read for their volume only (P1).
- Everything is mapped to SPY sessions as of the session it is known: the value at session t is the
  latest one placed on or before t, and none older than 7 calendar days.

Usage (repo root): python knowledge/studies/2026-12-12_eda_option_structure/build_measures.py
writes data/chain_es.csv, data/chain_ozb.csv, data/excluded_volume.csv and data/measures.csv.
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_research.quant_data import lake
from alpha_research.quant_data.options.features import read_features
from knowledge.shared.eda.data import cutoff, load_etf_panel, load_fred

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
START = pd.Timestamp("2010-06-01")
ES_PARENTS = ["ES", "EW", "EW1", "EW2", "EW4"]
LEFT_OUT = ["EW3"] + [f"E{d}{w}" for d in "12345" for w in "ABCD"]
OZB_DAILY = (
    HERE.parent / "2026-12-08_eda_idea080_treasury_vrp" / "data" / "daily_vol.csv"
)
OTM = 0.95  # puts with K/F <= 0.95
MAX_DAYS = 90  # expiries 1 to 90 calendar days out
VOL_SUM = 5  # sessions summed for the volume ratios
STALE_DAYS = 7  # as-of tolerance when mapping to SPY sessions
COLS = ["option_type", "strike", "expiration", "open_interest", "cleared_volume"]

log = logging.getLogger("idea088.build")


def months(lo: pd.Timestamp, hi: pd.Timestamp):
    m = pd.Timestamp(lo.year, lo.month, 1)
    while m <= hi:
        nxt = m + pd.offsets.MonthBegin(1)
        yield m, min(nxt - pd.Timedelta(days=1), hi)
        m = nxt


def _local_day(s: pd.Series) -> pd.Series:
    t = pd.to_datetime(s)
    if getattr(t.dt, "tz", None) is not None:
        t = t.dt.tz_convert("America/Chicago").dt.tz_localize(None)
    return t.dt.normalize()


def _placed(c: pd.DataFrame) -> pd.DataFrame:
    """Rows known by their session's placement date: the mode of the session's availability dates."""
    c = c.copy()
    c["d"] = pd.to_datetime(c["date"]).dt.normalize()
    c["s"] = pd.to_datetime(c["reference_date"]).dt.normalize()
    mode = c.groupby("s")["d"].agg(lambda x: x.value_counts().idxmax())
    c["placed"] = c["s"].map(mode)
    return c[c["d"] <= c["placed"]]


def chain_month(parents, lo, hi, forwards=None) -> pd.DataFrame:
    """Per-session put/call open interest and volume (and the OTM put share inputs)."""
    c = lake.get_option_chain(
        parents,
        lo,
        hi + pd.Timedelta(days=10),
        columns=COLS,
        pit_anchor="open_interest",
    )
    if c.empty:
        return pd.DataFrame()
    c = _placed(c)
    c = c[(c["s"] >= lo) & (c["s"] <= hi)]
    c["oi"] = pd.to_numeric(c["open_interest"], errors="coerce")
    c["vol"] = pd.to_numeric(c["cleared_volume"], errors="coerce")
    c["put"] = c["option_type"].astype(str).str.upper().str.startswith("P")
    c["exp"] = _local_day(c["expiration"])
    c["days"] = (c["exp"] - c["s"]).dt.days
    g = c.groupby("s")
    out = pd.DataFrame(
        {
            "placed": g["placed"].first(),
            "rows": g.size(),
            "oi_missing": g["oi"].apply(lambda x: int(x.isna().sum())),
            "vol_missing": g["vol"].apply(lambda x: int(x.isna().sum())),
            "put_oi": c[c["put"]].groupby("s")["oi"].sum(),
            "call_oi": c[~c["put"]].groupby("s")["oi"].sum(),
            "put_vol": c[c["put"]].groupby("s")["vol"].sum(),
            "call_vol": c[~c["put"]].groupby("s")["vol"].sum(),
        }
    )
    if forwards is not None:
        near = c[(c["days"] >= 1) & (c["days"] <= MAX_DAYS)].merge(
            forwards, on=["s", "exp"], how="left"
        )
        has_f = near["forward"].notna()
        near_f = near[has_f]
        otm_put = near_f["put"] & (near_f["strike"] / near_f["forward"] <= OTM)
        out["near_rows"] = near.groupby("s").size()
        out["near_no_forward"] = near[~has_f].groupby("s").size()
        out["near_vol"] = near_f.groupby("s")["vol"].sum()
        out["otm_put_vol"] = near_f[otm_put].groupby("s")["vol"].sum()
    return out


def excluded_volume(lo, hi) -> pd.DataFrame:
    c = lake.get_option_chain(
        LEFT_OUT,
        lo,
        hi + pd.Timedelta(days=10),
        columns=COLS,
        pit_anchor="open_interest",
    )
    if c.empty:
        return pd.DataFrame()
    c = _placed(c)
    c = c[(c["s"] >= lo) & (c["s"] <= hi)]
    c["vol"] = pd.to_numeric(c["cleared_volume"], errors="coerce")
    return c.groupby("s").agg(placed=("placed", "first"), left_out_vol=("vol", "sum"))


def es_forwards() -> pd.DataFrame:
    f = read_features("iv_expiry")[["reference_date", "expiration", "forward"]]
    f = f.assign(
        s=pd.to_datetime(f["reference_date"]).dt.normalize(),
        exp=_local_day(f["expiration"]),
    )
    return f.groupby(["s", "exp"], as_index=False)["forward"].last()


def build_chains(end: pd.Timestamp, test: bool = False) -> None:
    fw = es_forwards()
    es, ozb, left = [], [], []
    span = list(months(START, end))
    if test:
        span = span[-1:]
    for lo, hi in span:
        es.append(chain_month(ES_PARENTS, lo, hi, forwards=fw))
        ozb.append(chain_month(["OZB"], lo, hi))
        left.append(excluded_volume(lo, hi))
        log.info("month %s done", lo.strftime("%Y-%m"))
    DATA.mkdir(exist_ok=True)
    suffix = "_test" if test else ""
    pd.concat(es).to_csv(DATA / f"chain_es{suffix}.csv")
    pd.concat(ozb).to_csv(DATA / f"chain_ozb{suffix}.csv")
    pd.concat(left).to_csv(DATA / f"excluded_volume{suffix}.csv")


def _asof(values: pd.Series, sessions: pd.DatetimeIndex) -> pd.Series:
    """The latest value placed on or before each session, none older than STALE_DAYS."""
    v = values.dropna().sort_index()
    v = v[~v.index.duplicated(keep="last")]
    left = pd.DataFrame({"t": pd.DatetimeIndex(sessions).as_unit("ns")})
    right = pd.DataFrame({"t": pd.DatetimeIndex(v.index).as_unit("ns"), "x": v.values})
    m = pd.merge_asof(
        left,
        right,
        on="t",
        direction="backward",
        tolerance=pd.Timedelta(days=STALE_DAYS),
    )
    return pd.Series(m["x"].values, index=sessions)


def _placed_series(chain: pd.DataFrame, col: str) -> pd.Series:
    s = chain.set_index(pd.to_datetime(chain["placed"]))[col]
    return s.groupby(level=0).last()


def build_measures(end: pd.Timestamp) -> pd.DataFrame:
    px = load_etf_panel(["SPY", "IEF"], start="2009-01-01", clock=end)
    ret = px["ret"]
    sessions = ret.loc[START:end].index
    out = pd.DataFrame(index=sessions)
    for t in ("SPY", "IEF"):
        r = ret[t]
        tri = (1 + r.fillna(0)).cumprod()
        out[f"{t.lower()}_tr"] = tri.reindex(sessions)
        lr = np.log1p(r)
        out[f"{t.lower()}_rv21"] = (
            lr.rolling(21, min_periods=21).std() * np.sqrt(252)
        ).reindex(sessions)

    fred = load_fred(["VIXCLS", "VXVCLS"], start="2009-01-01", clock=end)
    for sid, name in (("VIXCLS", "vix"), ("VXVCLS", "vix3m")):
        out[name] = _asof(fred[sid], sessions)
    out["vix_vix3m"] = out["vix"] / out["vix3m"]

    f = read_features("iv_cm")
    f = f.assign(d=pd.to_datetime(f["date"]).dt.normalize()).sort_values(
        ["d", "reference_date"]
    )
    f = f.groupby("d").last()
    out["es_atm30"] = _asof(f["atm_iv_30"], sessions)
    out["es_skew"] = _asof(f["skew_30"], sessions)
    out["es_term"] = _asof(f["atm_iv_30"] / f["atm_iv_90"], sessions)

    es = pd.read_csv(DATA / "chain_es.csv", parse_dates=["s", "placed"])
    for col in ("put_oi", "call_oi", "put_vol", "call_vol", "otm_put_vol", "near_vol"):
        out[f"es_{col}"] = _asof(_placed_series(es, col), sessions)
    out["es_pc_oi"] = out["es_put_oi"] / out["es_call_oi"]
    sums = (
        out[["es_put_vol", "es_call_vol", "es_otm_put_vol", "es_near_vol"]]
        .rolling(VOL_SUM, min_periods=VOL_SUM)
        .sum()
    )
    out["es_pc_vol"] = sums["es_put_vol"] / sums["es_call_vol"]
    out["es_otm_put"] = sums["es_otm_put_vol"] / sums["es_near_vol"]

    oz = pd.read_csv(DATA / "chain_ozb.csv", parse_dates=["s", "placed"])
    for col in ("put_oi", "call_oi", "put_vol", "call_vol"):
        out[f"ozb_{col}"] = _asof(_placed_series(oz, col), sessions)
    out["ozb_pc_oi"] = out["ozb_put_oi"] / out["ozb_call_oi"]
    vs = (
        out[["ozb_put_vol", "ozb_call_vol"]].rolling(VOL_SUM, min_periods=VOL_SUM).sum()
    )
    out["ozb_pc_vol"] = vs["ozb_put_vol"] / vs["ozb_call_vol"]

    dv = pd.read_csv(OZB_DAILY, parse_dates=["date"]).set_index("date").sort_index()
    nxt = pd.Series(
        sessions[1:], index=sessions[:-1]
    )  # one session after the session described
    dv = dv[dv.index.isin(nxt.index)]
    dv.index = nxt.reindex(dv.index).values
    out["ozb_iv"] = _asof(dv["iv"], sessions)
    out["ozb_skew"] = _asof(-dv["rr25"] / dv["iv"], sessions)
    return out


def main(argv=None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    end = cutoff()
    test = bool(os.environ.get("IDEA088_TEST"))
    if "--measures-only" not in (argv or sys.argv[1:]):
        build_chains(end, test=test)
    if not test:
        m = build_measures(end)
        m.to_csv(DATA / "measures.csv", float_format="%.8g")
        print(
            f"wrote data/measures.csv: {len(m)} sessions, {m.index[0].date()} to {m.index[-1].date()}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
