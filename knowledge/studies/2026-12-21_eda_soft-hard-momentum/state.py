"""IDEA-106: the soft-hard state, built exactly as eda_plan.md §2 fixes it (G208, 2026-12-21).

Written after the owner's go-ahead for the EDA and before any check, panel or look ran. Nothing here reads a return.

At each month end t (the last SPY trading day of the month), every series is read from the vintage public on day t,
through the tested reader ``ingest_alfred.as_of``. The day each value counts as public (plan §2d) is put into the
rows' ``realtime_start`` before reading, so the reader itself is unchanged:

- hard side (PAYEMS INDPRO RSAFS HOUST DGORDER): its ALFRED publication day;
- Philadelphia and Empire (not seasonally adjusted): ALFRED day; months before ALFRED's first vintage count on the 26th
  of the reference month (released by the 21st / 18th; decisions are never before the 26th);
- Dallas (P8 only): ALFRED day; months before ALFRED's first vintage count on the 26th of the month after;
- Michigan: the later of its ALFRED day + 35 days and Michigan's next release (the next month's first ALFRED day).

Momentum: W-month change (levels for surveys, logs for activity) of the latest published month L; z against the
W-month changes of the 120 months before L in the same vintage, at least 36 of them. S, H = mean z of each side,
G = S - H, state on when G < threshold.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Iterable, List

import numpy as np
import pandas as pd

from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.pipelines.ingest_alfred import ALFRED_ID, as_of
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetLayer

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"

MICHIGAN = "UMCSENT"
REGIONAL = [
    "GACDFNA066MNFRBPHI",
    "NOCDFNA066MNFRBPHI",
    "GACDINA066MNFRBNY",
    "NOCDINA066MNFRBNY",
]
DALLAS = "BACTUAMFRBDAL"
HARD = ["PAYEMS", "INDPRO", "RSAFS", "HOUST", "DGORDER"]
SA_SURVEYS = [
    "GACDFSA066MSFRBPHI",
    "NOCDFSA066MSFRBPHI",
    "GACDISA066MSFRBNY",
    "NOCDISA066MSFRBNY",
    "BACTSAMFRBDAL",
]
RULE = [MICHIGAN] + REGIONAL + HARD
ALL = RULE + [DALLAS] + SA_SURVEYS

STD_MONTHS, MIN_MONTHS = 120, 36  # plan §2b, fixed outside the grid
WINDOWS = (12, 6)  # plan §2c
THRESHOLDS = (0.0, -0.5)
SOFT_SETS = {"mich": [MICHIGAN] + REGIONAL, "regional": REGIONAL}
BASE = (12, 0.0, "mich")
FIRST_STATE = pd.Timestamp(
    "2001-06-01"
)  # plan §2b: the hard side is in real time from 2001-06
READ_TO = pd.Timestamp("2025-09-30")  # exploratory cutoff (DX42)
TRAIN_END = pd.Timestamp("2021-12-31")  # P7 looks and every return read (DX52, GL-8)


def cell_name(w: int, thr: float, soft: str) -> str:
    return f"w{w}_t{'0' if thr == 0 else 'm05'}_{soft}"


CELLS = [(w, t, s) for w in WINDOWS for t in THRESHOLDS for s in SOFT_SETS]
BASE_CELL = cell_name(*BASE)


def load_rows(series: Iterable[str]) -> Dict[str, pd.DataFrame]:
    """The lake's ALFRED rows (date, realtime_start, value; a blank value is a withdrawn or blank vintage row)."""
    settings = QuantDataSettings.from_env()
    root = dataset_root(
        DataLakeConfig(root=settings.data_lake_root),
        layer=DatasetLayer.CLEAN,
        dataset_id=ALFRED_ID,
    )
    out = {}
    for sid in series:
        df = pd.read_parquet(root / f"series_id={sid}" / "part-000.parquet")
        df["date"] = pd.to_datetime(df["date"])
        df["realtime_start"] = pd.to_datetime(df["realtime_start"])
        out[sid] = df.sort_values(["date", "realtime_start"]).reset_index(drop=True)
    return out


def first_release_day(obs: pd.DataFrame) -> pd.Series:
    """Per reference month, the first ALFRED day with a value."""
    live = obs.dropna(subset=["value"])
    return live.groupby("date")["realtime_start"].min()


def public_rows(sid: str, obs: pd.DataFrame) -> pd.DataFrame:
    """The rows with ``realtime_start`` replaced by the day the value counts as public (plan §2d)."""
    o = obs.copy()
    rs = o["realtime_start"]
    if sid in REGIONAL or sid == DALLAS:
        first = rs.min()
        lag = 1 if sid == DALLAS else 0
        own = (
            o["date"] + pd.DateOffset(months=lag) + pd.Timedelta(days=25)
        )  # the 26th of the month it counts in
        initial = rs == first
        o.loc[initial, "realtime_start"] = own[initial].clip(upper=first)
    elif sid == MICHIGAN:
        d = first_release_day(o)
        nxt = (o["date"] + pd.DateOffset(months=1)).map(d)  # Michigan's next release
        plus35 = rs + pd.Timedelta(days=35)
        o["realtime_start"] = pd.concat([plus35, nxt], axis=1).max(axis=1)
    return o.sort_values(["date", "realtime_start"]).reset_index(drop=True)


def month_ends(
    days: pd.DatetimeIndex, start=FIRST_STATE, end=READ_TO
) -> pd.DatetimeIndex:
    """The last trading day of each month."""
    d = pd.Series(days, index=days)
    me = d.groupby(days.to_period("M")).max()
    me = pd.DatetimeIndex(me.values)
    return me[(me >= pd.Timestamp(start)) & (me <= pd.Timestamp(end))]


def _momentum(values: pd.Series, w: int, log: bool) -> pd.Series:
    full = pd.date_range(values.index.min(), values.index.max(), freq="MS")
    s = values.reindex(full)
    if log:
        return np.log(s) - np.log(s.shift(w))
    return s - s.shift(w)


def z_of(values: pd.Series, w: int, log: bool):
    """(z, momentum, latest month) of one vintage; z is NaN with fewer than 36 past changes."""
    values = values.dropna()
    if len(values) < w + MIN_MONTHS + 1:
        return np.nan, np.nan, pd.NaT
    mom = _momentum(values, w, log)
    last = values.index.max()
    m = mom.get(last, np.nan)
    past = mom.loc[
        (mom.index >= last - pd.DateOffset(months=STD_MONTHS)) & (mom.index < last)
    ].dropna()
    if not np.isfinite(m) or len(past) < MIN_MONTHS:
        return np.nan, m, last
    sd = past.std(ddof=1)
    return ((m - past.mean()) / sd if sd > 0 else np.nan), m, last


def series_panel(
    rows: Dict[str, pd.DataFrame], ends: pd.DatetimeIndex, revised_at=READ_TO
) -> pd.DataFrame:
    """One row per month end: z and momentum for each series and window, its latest month, and for the hard side
    the same months read from the vintage of ``revised_at`` (the revised values, for ``lead_in_real_time``).
    """
    recs: List[dict] = []
    pub = {sid: public_rows(sid, obs) for sid, obs in rows.items()}
    revised = {sid: as_of(rows[sid], revised_at) for sid in HARD if sid in rows}
    for t in ends:
        r = {"t": t}
        for sid, obs in pub.items():
            v = as_of(obs, t)
            log = sid in HARD
            for w in WINDOWS:
                z, m, last = z_of(v, w, log)
                r[f"{sid}|z{w}"], r[f"{sid}|m{w}"] = z, m
            r[f"{sid}|last"] = v.index.max() if len(v) else pd.NaT
            if sid in revised:
                rv = revised[sid]
                rv = rv[rv.index <= r[f"{sid}|last"]]
                for w in WINDOWS:
                    r[f"{sid}|zrev{w}"] = z_of(rv, w, log)[0]
        recs.append(r)
    return pd.DataFrame(recs).set_index("t")


def side(panel: pd.DataFrame, series: List[str], w: int, kind: str = "z") -> pd.Series:
    cols = [f"{s}|{kind}{w}" for s in series]
    return panel[cols].mean(axis=1, skipna=True)


def cells(panel: pd.DataFrame) -> pd.DataFrame:
    """S, H, G and the state for each of the 8 cells, plus the Dallas variant and the revised hard side."""
    out = {}
    for w, thr, soft in CELLS:
        name = cell_name(w, thr, soft)
        S = side(panel, SOFT_SETS[soft], w)
        H = side(panel, HARD, w)
        G = S - H
        out[f"S|{name}"], out[f"H|{name}"], out[f"G|{name}"] = S, H, G
        out[f"state|{name}"] = (G < thr).astype(float).where(G.notna())
    w = 12
    Sd = side(panel, SOFT_SETS["mich"] + [DALLAS], w)
    Gd = Sd - side(panel, HARD, w)
    out["G|dallas"] = Gd
    out["state|dallas"] = (Gd < 0).astype(float).where(Gd.notna())
    for w in WINDOWS:
        out[f"Hrev|w{w}"] = side(panel, HARD, w, kind="zrev")
    return pd.DataFrame(out)


def build(days: pd.DatetimeIndex, save: bool = True):
    rows = load_rows(ALL)
    ends = month_ends(days)
    panel = series_panel({k: rows[k] for k in RULE + [DALLAS]}, ends)
    st = cells(panel)
    if save:
        OUT.mkdir(exist_ok=True)
        panel.to_csv(OUT / "series_monthly.csv.gz", float_format="%.6g")
        st.to_csv(OUT / "state_monthly.csv.gz", float_format="%.6g")
    return rows, panel, st
