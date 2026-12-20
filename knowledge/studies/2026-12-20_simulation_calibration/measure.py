# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G177, part A).
"""Do the ranges of plan_a.md hold what the same series did from 1993 to 2021? Second moments only.

Reads no day before 1993-01-01 (the filter is in the read itself) and none after 2021-12-31. Means are taken out and never
written. Nothing here is a return, a Sharpe ratio or a trend.

* ``clustering``: the volatility all markets share is the part of log|return| that different markets carry over from one week to
  another. With log volatility h, cov(log|r_i(t)|, log|r_j(t+k)|) = var(h) a^k for i != j, whatever the tails are.
* ``tail``: the t distribution that fits each series best after dividing by its own trailing volatility (com 13 weeks).
* ``common``: from the average covariance between futures of different groups. ``stock_commodity``: covariance with stocks over it.

Run: PYTHONPATH=. python knowledge/studies/2026-12-20_simulation_calibration/measure.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t as student

sys.path.insert(0, str(Path(__file__).resolve().parent))
import worlds as X  # noqa: E402

from core.paths import shared_path  # noqa: E402

START, STOP = pd.Timestamp("1993-01-01"), pd.Timestamp("2021-12-31")
PARTS = {
    "1993-2001": ("1993", "2001"),
    "2002-2011": ("2002", "2011"),
    "2012-2021": ("2012", "2021"),
    "1993-2021": ("1993", "2021"),
}
LAKE = Path(shared_path("data_lake")) / "clean"
PST = LAKE / "pysystemtrade/futures_chain/pst/native"


def read(path: Path, day: str, columns: list, more: tuple = ()) -> pd.DataFrame:
    f = pd.read_parquet(path / "part-000.parquet", columns=columns, filters=[(day, ">=", START), (day, "<=", STOP), *more])  # fmt: skip
    assert f[day].min() >= START and f[day].max() <= STOP
    return f


def weekly() -> pd.DataFrame:
    """Weekly returns of stocks, the 10-year Treasury and the 21 futures of G127."""
    B = X.B
    s = read(LAKE / "ken_french/factors/us/native/table=ff3_daily", "date", ["date", "series", "value"], (("series", "==", "Mkt-RF"),))  # fmt: skip
    stocks = B.compound_week(s.set_index("date")["value"].sort_index())
    y = read(
        LAKE / "fred/macro/global/native/series_id=DGS10", "date", ["date", "value"]
    )
    y = (
        B.last_of_week(y.set_index("date")[["value"]].dropna())["value"].reindex(
            stocks.index
        )
        / 100
    )
    out = {"stocks": stocks, "treasury": pd.Series(B.par_bond_return(y.shift(1).to_numpy(), y.to_numpy(), 10.0), stocks.index)}  # fmt: skip
    for m in X.NAMES:
        px = {}
        for table in ("adjusted", "multiple"):
            f = read(PST / f"table={table}/instrument={m}", "session_date", ["ts", "session_date", "price"])  # fmt: skip
            f = f.sort_values("ts").drop_duplicates("session_date", keep="last")
            px[table] = f.set_index("session_date")[["price"]].set_axis([m], axis=1)
        out[m] = B.futures_return(
            B.last_of_week(px["adjusted"]), B.last_of_week(px["multiple"])
        )[m]
    return pd.DataFrame(out).iloc[1:]


def part(r: pd.DataFrame) -> dict:
    W, names = X.B.WEEKS, [m for m in X.NAMES if r[m].notna().mean() > 0.9]
    d = r[["stocks", "treasury", *names]]
    d = d - d.mean()
    cov = d.cov() * W
    group = {m: X.C.group_of(m) for m in names}
    pairs = [(a, b) for a in names for b in names if a < b and group[a] != group[b]]
    across = float(np.mean([cov.loc[a, b] for a, b in pairs]))
    common = float(np.sqrt(max(across, 0)))
    vol = np.sqrt(np.diag(cov))
    # volatility the markets share
    z = np.log(d.abs().where(d.abs() > 1e-6))
    z = (z - z.mean()).clip(-3, 3)
    lags = np.arange(1, 14)
    shared = []
    for k in lags:
        a, b = z.iloc[:-k], z.iloc[k:]
        c = (a.fillna(0).T.to_numpy() @ b.fillna(0).to_numpy()) / (len(z) - k)
        shared.append(float(c[~np.eye(len(c), dtype=bool)].mean()))
    # each market's own clustering, its own lagged covariance
    own = float(
        np.mean([[(z[c].iloc[:-k].to_numpy() * z[c].iloc[k:].fillna(0).to_numpy())[z[c].iloc[:-k].notna()].mean() for c in z] for k in (1, 2, 3, 4)])  # fmt: skip
    )
    past = np.sqrt((d**2).ewm(com=13, min_periods=26).mean().shift(1))
    df = {}
    for c in d:
        x = (d[c] / past[c]).dropna()
        df[c] = float(student.fit(x / x.std(), floc=0)[0])
    s, b = d["stocks"], d["treasury"]
    return {
        "weeks": int(len(d)),
        "futures": len(names),
        "stock_vol": float(vol[0]),
        "treasury_vol": float(vol[1]),
        "futures_vol_median": float(np.median(vol[2:])),
        "futures_vol_model_median": float(
            np.median([np.sqrt(0.06**2 + X.C.GROUP[group[m]] ** 2 + X.C.MARKETS[m][2] ** 2) for m in names])  # fmt: skip
        ),
        "stock_bond": float(s.corr(b)),
        "common": common,
        "stock_commodity": (
            float(np.mean([cov.loc["stocks", m] for m in names]) / vol[0] / common)
            if common
            else None
        ),
        "clustering_shared": float(np.sqrt(max(np.mean(shared[:4]), 0))),
        "clustering_own": float(np.sqrt(max(own, 0))),
        "shared_by_lag": [round(v, 4) for v in shared],
        "tail_stocks": df["stocks"],
        "tail_treasury": df["treasury"],
        "tail_futures_median": float(np.median([df[m] for m in names])),
        "stock_skew": float(s.skew()),
        "stock_weeks_below_-10pct_a_year": float((r["stocks"] < -0.10).mean() * W),
    }


def main() -> None:
    r = weekly()
    out = {
        "made": pd.Timestamp.now(tz="Asia/Singapore").isoformat(timespec="seconds"),
        "first_day_read": str(START.date()),
        "last_day_read": str(STOP.date()),
        "first_week": str(r.index[0].date()),
        "note": "second moments only; means removed and not written",
        "parts": {k: part(r.loc[a:b]) for k, (a, b) in PARTS.items()},
    }
    (X.HERE / "results/measure.json").write_text(json.dumps(out, indent=1) + "\n")
    print(pd.DataFrame(out["parts"]).to_string())


if __name__ == "__main__":
    main()
