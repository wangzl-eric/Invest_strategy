# 2026-12-20: created by researcher session spare-4 (lead goal G174).
"""Which lake datasets hold history before 2005? Names, dates and row counts only.

Every query selects a name column, min(date), max(date) and count(*). No price, yield or return column is named anywhere in
this file, so no value of a blind window can be read by it. ``months`` counts calendar months that hold at least one row.

Run: PYTHONPATH=. DATA_LAKE_ROOT=<lake> python docs/plans/2026-12-20_hedge_idea_test_windows_inventory.py
"""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path

import duckdb

LAKE = Path(os.environ.get("DATA_LAKE_ROOT", "data_lake"))
CLEAN = LAKE / "clean"
OUT = Path(__file__).with_name("2026-12-20_hedge_idea_test_windows_inventory.json")
BEFORE = "2005-01-01"
# dataset: (folder, name column, date column)
SETS = {
    "ken_french": ("ken_french/factors/us/native/table=*_daily", "series", "date"),
    "ken_french_monthly": (
        "ken_french/factors/us/native/table=*_monthly",
        "series",
        "date",
    ),
    "fred": ("fred/macro/global/native", "series_id", "date"),
    "pysystemtrade": (
        "pysystemtrade/futures_chain/pst/native/table=multiple",
        "instrument",
        "session_date",
    ),
    "pysystemtrade_fx": (
        "pysystemtrade/futures_chain/pst/native/table=fx",
        "instrument",
        "session_date",
    ),
    "eia": ("eia/futures_chain/nymex_energy_nearby/1d", "product", "date"),
    "cboe": ("cboe/bars/vol_indices/1d", "symbol", "session_date"),
    "cboe_vx": ("cboe/futures_chain/vx/1d", "'VX'", "trade_date"),
    "yfinance_etf": ("yfinance/bars/etf_us/1d", "symbol", "session_date"),
    "databento_cme": (
        "databento/futures_chain/cme/1d/root=*",
        "'all roots'",
        "session_date",
    ),
    "cot": ("official/positions/cftc_cot/native/table=legacy", "'all'", "report_date"),
}


def main() -> None:
    con, out = duckdb.connect(), {}
    for name, (folder, who, day) in SETS.items():
        rows = con.execute(
            f"select {who} as who, min(cast({day} as date)), max(cast({day} as date)), count(*), "
            f"count(distinct date_trunc('month', cast({day} as date))) "
            f"from read_parquet('{CLEAN / folder}/**/*.parquet', union_by_name=true, hive_partitioning=true) "
            "group by 1 order by 2, 1"
        ).fetchall()
        out[name] = {
            "series": len(rows),
            "before_2005": {
                str(w): {"first": str(a), "last": str(b), "rows": n, "months": m}
                for w, a, b, n, m in rows
                if str(a) < BEFORE
            },
        }
    groups = {}
    for f in (LAKE / "inbox/pysystemtrade/csvconfig").rglob("instrumentconfig.csv"):
        with f.open() as fh:
            for r in csv.DictReader(fh):
                groups[r["Instrument"]] = [
                    r.get("AssetClass"),
                    r.get("Currency"),
                    r.get("Region"),
                ]
    for k, v in out["pysystemtrade"]["before_2005"].items():
        v["class"], v["currency"], v["region"] = groups.get(k, [None] * 3)
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    for name, d in out.items():
        print(
            "\n##", name, d["series"], "series,", len(d["before_2005"]), "before 2005"
        )
        for k, v in d["before_2005"].items():
            print(f"{k}:{v['first'][:7]}>{v['last'][:7]}({v['months']}){v.get('class') or ''}{v.get('currency') or ''}", end="  ")  # fmt: skip


if __name__ == "__main__":
    main()
