"""G207: when was each FRED series in pit.py's lag table really first published? (2026-12-21, researcher session spare-4)

Ran before G286 (2026-12-23). H.10 and H.4.1 are release rules in pit.py since then, so this script needs pit.py as of
commit 05836eed.

Reads ALFRED (FRED's vintage archive) for every series in ``PUBLICATION_LAG_DAYS`` and compares each observation's
first publication day with the day ``apply_publication_lag`` makes it visible: reference date + lag. Reads no price,
no return, no ledger; writes two CSV files beside this script.

A FRED API key comes from ``FRED_API_KEY`` (environment or the repo's .env through ``core.config``). Responses are
cached in ``--cache`` (outside git), so a second run reads no network.

  python docs/plans/2026-12-21_g207_pit_lags/measure_pit_lags.py --cache <dir> [--extra SERIES ...]

Definitions (all from ALFRED, ``output_type=4``, the first published value of each observation):
* real time: observations first published after the series' first ALFRED vintage (older ones carry the archive's
  start date, not their publication day);
* delay: first publication day minus reference date, in calendar days; pit.py's lag is the same quantity, assumed;
* late: the first session that really had the value comes after the first session pit.py lets see it
  (sessions: US business days without federal holidays, an approximation of the NYSE calendar);
* month-end leak: the last session of the month in which pit.py first shows the value comes before the value was
  public, so a decision taken on month ends saw it early.
"""

from __future__ import annotations

import argparse
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from pandas.tseries.holiday import USFederalHolidayCalendar

from alpha_research.quant_data.pit import PUBLICATION_LAG_DAYS

API = "https://api.stlouisfed.org/fred/"
HERE = Path(__file__).resolve().parent
# Federal shutdowns that delayed statistical releases; months published in these windows are listed apart.
SHUTDOWNS = [
    ("2013-10-01", "2013-12-31"),
    ("2018-12-22", "2019-04-30"),
    ("2025-10-01", "2026-04-30"),
]


def _key() -> str:
    key = os.getenv("FRED_API_KEY", "")
    if not key:
        from core.config import settings

        key = settings.market_data.fred_api_key or ""
    if not key:
        raise SystemExit("no FRED_API_KEY")
    return key


def _get(path: str, **params) -> dict:
    params.update(api_key=_key(), file_type="json")
    for attempt in range(5):
        r = requests.get(API + path, params=params, timeout=120)
        if r.status_code == 200:
            return r.json()
        time.sleep(3 * (attempt + 1))
    r.raise_for_status()
    return {}


def first_releases(series_id: str, cache: Path) -> tuple[pd.DataFrame, str]:
    """(date, realtime_start, value) of each observation's first release, and the first vintage date."""
    out = cache / f"{series_id}.parquet"
    vfile = cache / f"{series_id}.vintages.txt"
    if out.exists() and vfile.exists():
        return pd.read_parquet(out), vfile.read_text().split()[0]
    vintages, offset = [], 0
    while True:
        page = _get(
            "series/vintagedates", series_id=series_id, offset=offset, limit=10000
        )["vintage_dates"]
        vintages += page
        if len(page) < 10000:
            break
        offset += 10000
    best: dict[str, tuple[str, str]] = {}
    # ALFRED refuses more than 2,000 vintages a call: read overlapping windows, skip rows carried into a window
    chunks = [vintages[i : i + 1500] for i in range(0, len(vintages), 1400)]
    for n, chunk in enumerate(chunks):
        rows = _get(
            "series/observations",
            series_id=series_id,
            realtime_start=chunk[0],
            realtime_end=chunk[-1],
            output_type=4,
            limit=100000,
        )["observations"]
        for o in rows:
            if n > 0 and o["realtime_start"] == chunk[0]:
                continue
            if o["date"] not in best or o["realtime_start"] < best[o["date"]][0]:
                best[o["date"]] = (o["realtime_start"], o["value"])
    df = pd.DataFrame(
        [{"date": d, "realtime_start": r, "value": v} for d, (r, v) in best.items()]
    )
    df.to_parquet(out)
    vfile.write_text("\n".join(vintages))
    return df, vintages[0]


def measure(
    series_id: str, lag: int, cache: Path, sessions: pd.DatetimeIndex
) -> tuple[dict, pd.DataFrame]:
    raw, first_vintage = first_releases(series_id, cache)
    d = raw.assign(
        date=pd.to_datetime(raw["date"]), rt=pd.to_datetime(raw["realtime_start"])
    )
    d = d[d["rt"] > pd.Timestamp(first_vintage)].sort_values("date").copy()
    if d.empty:
        return {
            "series": series_id,
            "lag": lag,
            "note": "nothing first published after the first vintage",
        }, d
    d["delay"] = (d["rt"] - d["date"]).dt.days
    d["pit_session"] = sessions[
        sessions.searchsorted(d["date"] + pd.to_timedelta(lag, "D"))
    ]
    d["real_session"] = sessions[sessions.searchsorted(d["rt"])]
    d["sessions_early"] = sessions.searchsorted(
        d["real_session"]
    ) - sessions.searchsorted(d["pit_session"])
    month_end = (
        pd.Series(sessions, index=sessions).groupby(sessions.to_period("M")).max()
    )
    d["month_end_leak"] = (
        month_end.reindex(d["pit_session"].dt.to_period("M")).to_numpy()
        < d["real_session"]
    )
    shut = np.any([(d["rt"] >= a) & (d["rt"] <= b) for a, b in SHUTDOWNS], axis=0)
    d["shutdown"] = shut
    late = d[d["sessions_early"] > 0]
    since = d[d["date"] >= "2010-01-01"]
    calm = since[~since["shutdown"]]
    row = {
        "series": series_id,
        "lag": lag,
        "real_time_from": str(d["date"].min().date())[:7],
        "n": len(d),
        "median_delay": int(d["delay"].median()),
        "p95_delay": int(d["delay"].quantile(0.95)),
        "max_delay": int(d["delay"].max()),
        "share_late": round(len(late) / len(d), 3),
        "share_late_since_2010": round(float((since["sessions_early"] > 0).mean()), 3)
        if len(since)
        else None,
        "median_sessions_early": float(late["sessions_early"].median())
        if len(late)
        else 0.0,
        "worst_sessions_early": int(late["sessions_early"].max()) if len(late) else 0,
        "month_end_leaks": int(d["month_end_leak"].sum()),
        "max_delay_since_2010_no_shutdown": int(calm["delay"].max())
        if len(calm)
        else None,
        "late_years": " ".join(
            f"{y}:{n}"
            for y, n in late["date"].dt.year.value_counts().sort_index().items()
        ),
    }
    return row, d.assign(series=series_id)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True, type=Path)
    ap.add_argument(
        "--extra",
        nargs="*",
        default=[],
        help="series read through the 45-day monthly fallback",
    )
    a = ap.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    sessions = pd.bdate_range(
        "1920-01-01",
        "2027-12-31",
        freq="C",
        holidays=USFederalHolidayCalendar().holidays("1920", "2028"),
    )
    table = {
        **PUBLICATION_LAG_DAYS,
        **{s: 45 for s in a.extra if s not in PUBLICATION_LAG_DAYS},
    }
    rows, detail = [], []
    for sid, lag in table.items():
        row, d = measure(sid, lag, a.cache, sessions)
        rows.append(row)
        if not d.empty:
            seen_early = d[(d["sessions_early"] > 0) | d["month_end_leak"]]
            detail.append(
                seen_early[
                    [
                        "series",
                        "date",
                        "rt",
                        "delay",
                        "sessions_early",
                        "month_end_leak",
                        "shutdown",
                    ]
                ]
            )
    pd.DataFrame(rows).to_csv(HERE / "pit_lag_measured.csv", index=False)
    pd.concat(detail).rename(columns={"rt": "first_published"}).to_csv(
        HERE / "pit_lag_late_observations.csv.gz",
        index=False,
        compression={"method": "gzip", "mtime": 0},
    )


if __name__ == "__main__":
    main()
