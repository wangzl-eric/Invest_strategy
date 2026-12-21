"""G211 (2026-12-21, researcher session spare-1): numbers for the validation report of the 12-series FRED re-ingest.

Reads the lake read-only: the backup of the old clean files (taken before the ingest) and the new clean files, and the
verify_fred report. Writes results.json beside this file. Reads no price, no return, no ledger.

  python docs/data/history/2026-12-21_g211_fred_pit_reingest/compute.py --lake <data_lake root> \
      --backup _backup_before_g209_2026-12-21 --late <pit_lag_late_observations.csv>
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

KEYS = [
    "CPIAUCSL",
    "CPILFESL",
    "PCEPI",
    "PCEPILFE",
    "INDPRO",
    "RSAFS",
    "HOUST",
    "PAYEMS",
    "UNRATE",
    "GDP",
    "GDPC1",
    "NCBEILQ027S",
]
NEW_LAG = {
    "CPIAUCSL": 56,
    "CPILFESL": 56,
    "PCEPI": 63,
    "PCEPILFE": 63,
    "INDPRO": 48,
    "RSAFS": 48,
    "HOUST": 51,
    "PAYEMS": 40,
    "UNRATE": 40,
    "GDP": 121,
    "GDPC1": 121,
    "NCBEILQ027S": 177,
}
ET = "America/New_York"
HERE = Path(__file__).resolve().parent


def avail_date(c: pd.DataFrame) -> pd.Series:
    """The stored availability as a New York calendar date (09:00 ET)."""
    return c["value_available_at"].dt.tz_convert(ET).dt.tz_localize(None).dt.normalize()


def lags(c: pd.DataFrame) -> pd.Series:
    return (avail_date(c) - c["date"]).dt.days


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lake", required=True)
    ap.add_argument("--backup", required=True)
    ap.add_argument("--late", required=True)
    a = ap.parse_args()
    root = Path(a.lake) / "clean/fred/macro/global/native"
    late = pd.read_csv(a.late, parse_dates=["date", "first_published"])
    out: dict = {"series": {}, "golden": [], "shutdown": {}}
    for sid in KEYS:
        old = pd.read_parquet(root / a.backup / f"series_id={sid}" / "part-000.parquet")
        new = pd.read_parquet(root / f"series_id={sid}" / "part-000.parquet")
        lo, ln = lags(old), lags(new)
        m = old.merge(
            new, on="date", how="outer", suffixes=("_old", "_new"), indicator=True
        )
        both = m[m["_merge"] == "both"]
        ch = ~np.isclose(both["value_old"], both["value_new"], rtol=1e-9, atol=1e-12)
        d = both[ch].copy()
        d["abs"] = (d["value_new"] - d["value_old"]).abs()
        d["rel"] = d["abs"] / d["value_old"].abs()
        top = d.sort_values("rel", ascending=False).head(1)
        absmax = d.sort_values("abs", ascending=False).head(1)
        res = {
            "rows_old": len(old),
            "rows_new": len(new),
            "first": str(new["date"].iloc[0].date()),
            "last": str(new["date"].iloc[-1].date()),
            "lag_old_min": int(lo.min()),
            "lag_old_max": int(lo.max()),
            "lag_new_min": int(ln.min()),
            "lag_new_max": int(ln.max()),
            "lag_registered": NEW_LAG[sid],
            "l4_new_ok": bool((ln == NEW_LAG[sid]).all()) or None,
            "added_rows": [
                str(x.date()) for x in m[m["_merge"] == "right_only"]["date"]
            ],
            "removed_rows": [
                str(x.date()) for x in m[m["_merge"] == "left_only"]["date"]
            ],
            "revised": int(ch.sum()),
            "revised_months": [str(x.date()) for x in d["date"]],
            "max_rel": float(top["rel"].iloc[0]) if len(top) else None,
            "max_rel_month": str(top["date"].iloc[0].date()) if len(top) else None,
            "max_rel_old": float(top["value_old"].iloc[0]) if len(top) else None,
            "max_rel_new": float(top["value_new"].iloc[0]) if len(top) else None,
            "max_abs": float(absmax["abs"].iloc[0]) if len(absmax) else None,
            "max_abs_month": str(absmax["date"].iloc[0].date())
            if len(absmax)
            else None,
            "same_values_where_unrevised": bool(len(both) - int(ch.sum()) > 0),
        }
        # the two worst ordinary months since 2010 (the ones that set the lag), and the shutdown months
        x = late[(late.series == sid) & (late.date >= "2010-01-01")]
        ordinary = x[~x.shutdown].sort_values("delay", ascending=False).head(2)
        for _, r in ordinary.iterrows():
            o = old[old["date"] == r["date"]]
            n = new[new["date"] == r["date"]]
            if len(o) and len(n):
                od, nd = avail_date(o).iloc[0], avail_date(n).iloc[0]
                out["golden"].append(
                    {
                        "series": sid,
                        "reference": str(r["date"].date()),
                        "first_published": str(r["first_published"].date()),
                        "stored_old": str(od.date()),
                        "stored_new": str(nd.date()),
                        "old_early_days": int((r["first_published"] - od).days),
                        "new_ok": bool(nd >= r["first_published"]),
                    }
                )
        sh = x[x.shutdown]
        still = 0
        for _, r in sh.iterrows():
            n = new[new["date"] == r["date"]]
            if len(n) and avail_date(n).iloc[0] < r["first_published"]:
                still += 1
        out["shutdown"][sid] = {"since_2010": int(len(sh)), "still_early": still}
        out["series"][sid] = res
    (HERE / "results.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                k: (v["revised"], v["lag_old_min"], v["lag_new_min"])
                for k, v in out["series"].items()
            }
        )
    )
    print(
        sum(g["new_ok"] for g in out["golden"]), "of", len(out["golden"]), "golden ok"
    )


if __name__ == "__main__":
    main()
