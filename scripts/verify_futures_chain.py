"""Verify the Databento CME futures chain (SOP L1–L6) and write a report.

Checks (docs/guides/data_verification_sop.md):
  L1  primary-key uniqueness, sentinel leakage
  L2  NaN settles inside the depth, sessions vs exchange calendars (holidays must be
      NYSE-closed days; gaps on NYSE-open days are listed), weekend sessions (FAIL),
      rank-0 roll continuity
  L3  non-positive settles (only exceptions allowed), contract daily moves > 25%
  L4  settle / OI availability never before the session
  L5  ZQ identity: expiry-day settle vs 100 − mean daily EFFR (FRED DFF, direct API);
      rank-0 settle vs Yahoo continuous close on non-roll days
  L5  (extension) HO / RB hold-contract-2 returns vs the independent EIA NYMEX history
  L6  golden values (CLK0 / CLM0 April 2020)

Checks on a root run only when the chain holds it (ZQ identity, CL golden values, EIA).

Output: data/verification/databento/futures_chain/<universe>/<run date>/report.{json,md}

Usage: PYTHONPATH=. python scripts/verify_futures_chain.py
       VERIFY_UNIVERSE=cme_ext PYTHONPATH=. python scripts/verify_futures_chain.py
"""

from __future__ import annotations

import json
import logging
import os
import urllib.parse
import urllib.request
import warnings
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.dataset as ds

warnings.filterwarnings("ignore")
logging.disable(logging.WARNING)

UNIVERSE = os.getenv("VERIFY_UNIVERSE", "cme")  # cme | cme_ext (the 2026-12 extension)
DATASET = f"databento/futures_chain/{UNIVERSE}/1d"
LAKE = Path(os.getenv("VERIFY_LAKE", f"data_lake/clean/{DATASET}"))
OUT = Path(
    os.getenv(
        "VERIFY_OUT",
        str(
            Path(f"data/verification/databento/futures_chain/{UNIVERSE}")
            / date.today().isoformat()
        ),
    )
)
CALENDARS = {
    "CL": "NYMEX", "NG": "NYMEX", "GC": "COMEX", "SI": "COMEX", "HG": "COMEX",
    "ZC": "CBOT", "ZS": "CBOT", "ZW": "CBOT", "ZN": "CBOT", "ZQ": "CBOT",
    "SR3": "CME", "ES": "CMES", "NQ": "CMES", "RTY": "CMES", "SDA": "CMES",
    # the 2026-12 extension (cme_ext)
    "HO": "NYMEX", "RB": "NYMEX", "BZ": "NYMEX", "PL": "NYMEX", "PA": "NYMEX",
    "KE": "CBOT", "ZM": "CBOT", "ZL": "CBOT", "ZO": "CBOT", "ZR": "CBOT",
    "LE": "CME", "HE": "CME", "GF": "CME",
    "6E": "CME", "6J": "CME", "6B": "CME", "6A": "CME", "6C": "CME", "6S": "CME",
    "6N": "CME", "6M": "CME",
    "ZT": "CBOT", "ZF": "CBOT", "ZB": "CBOT", "UB": "CBOT", "TN": "CBOT",
    "YM": "CMES", "EMD": "CMES", "NKD": "CMES",
}  # fmt: skip
YAHOO = {
    "CL": "CL=F", "NG": "NG=F", "GC": "GC=F", "SI": "SI=F", "HG": "HG=F", "ZC": "ZC=F",
    "ZS": "ZS=F", "ZW": "ZW=F", "ZN": "ZN=F", "ES": "ES=F", "NQ": "NQ=F",
    # the 2026-12 extension (cme_ext); a root Yahoo does not carry reports 0 days
    "HO": "HO=F", "RB": "RB=F", "BZ": "BZ=F", "PL": "PL=F", "PA": "PA=F", "KE": "KE=F",
    "ZM": "ZM=F", "ZL": "ZL=F", "ZO": "ZO=F", "ZR": "ZR=F", "LE": "LE=F", "HE": "HE=F",
    "GF": "GF=F", "6E": "6E=F", "6J": "6J=F", "6B": "6B=F", "6A": "6A=F", "6C": "6C=F",
    "6S": "6S=F", "6N": "6N=F", "6M": "6M=F", "ZT": "ZT=F", "ZF": "ZF=F", "ZB": "ZB=F",
    "UB": "UB=F", "TN": "TN=F", "YM": "YM=F", "EMD": "EMD=F", "NKD": "NKD=F",
}  # fmt: skip
GOLDEN = {("CLK0", "2020-04-16"): 19.87, ("CLK0", "2020-04-17"): 18.27, ("CLK0", "2020-04-20"): -37.63,
          ("CLK0", "2020-04-21"): 10.01, ("CLM0", "2020-04-17"): 25.03, ("CLM0", "2020-04-20"): 20.43,
          ("CLM0", "2020-04-21"): 11.57, ("CLM0", "2020-04-22"): 13.78}  # fmt: skip
ALLOWED_NON_POSITIVE = {
    ("CLK0", "2020-04-20")
}  # WTI May-2020 contract, real negative settle


def _sessions(cal: str, start, end) -> pd.DatetimeIndex:
    import exchange_calendars as xc

    s = xc.get_calendar(cal).sessions_in_range(start, end)
    return s.tz_localize(None) if s.tz is not None else s


def fred(series: str, start: str = "2010-01-01") -> pd.Series:
    from dotenv import load_dotenv

    load_dotenv(".env")
    q = urllib.parse.urlencode(
        {
            "series_id": series,
            "api_key": os.environ["FRED_API_KEY"],
            "file_type": "json",
            "observation_start": start,
        }
    )
    obs = json.load(
        urllib.request.urlopen(
            f"https://api.stlouisfed.org/fred/series/observations?{q}", timeout=60
        )
    )
    return pd.Series(
        {
            pd.Timestamp(o["date"]): float(o["value"])
            for o in obs["observations"]
            if o["value"] != "."
        }
    )


def main() -> None:
    import yfinance as yf

    ch = ds.dataset(LAKE, format="parquet", partitioning="hive").to_table().to_pandas()
    an = pd.read_parquet(LAKE / "_anomalies.parquet")
    manifest = json.loads((LAKE / "_ingest_manifest.json").read_text())
    f: dict = {"manifest_status": manifest["status"], "rows": len(ch)}

    # L1
    f["L1_dup_keys"] = int(ch.duplicated(["root", "session_date", "rank"]).sum())
    f["L1_sentinel"] = int(
        (ch.open_interest.astype("float") > 9e18).sum()
        + (ch.cleared_volume.astype("float") > 9e18).sum()
    )
    # L2
    f["L2_nan_settle"] = ch[ch.settle.isna()].groupby("root").size().to_dict()
    held = set(ch.root.unique())
    unknown = sorted(held - set(CALENDARS))
    if unknown:
        raise SystemExit(f"no exchange calendar for {unknown}: add them to CALENDARS")
    cal_rows = {}
    for root, cal in CALENDARS.items():
        if root not in held:
            continue
        s = pd.DatetimeIndex(sorted(ch.loc[ch.root == root, "session_date"].unique()))
        exch, nyse = _sessions(cal, s.min(), s.max()), _sessions(
            "XNYS", s.min(), s.max()
        )
        missing, extra = exch.difference(s), s.difference(exch)
        cal_rows[root] = {
            "sessions": len(s),
            "missing_on_nyse_open_days": [
                str(d.date()) for d in missing.intersection(nyse)
            ],
            "extra_on_nyse_open_days": [
                str(d.date()) for d in extra.intersection(nyse)
            ],
            # sessions outside the exchange calendar (listed for review: the calendar
            # library misses some real CME sessions, e.g. Good Fridays for CMES)
            "extra_not_in_exchange_calendar": [str(d.date()) for d in extra],
        }
    f["L2_calendar"] = cal_rows
    # a CME trade date is never a weekend (VA-006: phantom Sunday sessions)
    f["L2_weekend_sessions"] = sorted(
        {
            f"{r} {d.date()}"
            for r, d in zip(ch.root, ch.session_date)
            if d.dayofweek >= 5
        }
    )
    r0 = ch[ch["rank"] == 0].sort_values(["root", "session_date"]).copy()
    r0["prev_sym"], r0["prev_exp"] = (
        r0.groupby("root").raw_symbol.shift(),
        r0.groupby("root").expiration.shift(),
    )
    early = r0[
        r0.prev_sym.notna()
        & (r0.raw_symbol != r0.prev_sym)
        & (r0.prev_exp.dt.tz_localize(None).dt.normalize() >= r0.session_date)
    ]
    f["L2_roll_before_expiry"] = (
        early[["root", "session_date", "prev_sym", "raw_symbol"]]
        .astype(str)
        .to_dict("records")
    )
    # L3
    neg = ch[ch.settle <= 0]
    f["L3_non_positive_unexpected"] = [
        (r.raw_symbol, str(r.session_date.date()), r.settle)
        for r in neg.itertuples()
        if (r.raw_symbol, str(r.session_date.date())) not in ALLOWED_NON_POSITIVE
    ]
    c = ch.dropna(subset=["settle"]).sort_values(
        ["instrument_id", "raw_symbol", "session_date"]
    )
    keys = [c["instrument_id"], c["raw_symbol"]]
    c["ret"] = c.settle.groupby(keys).ffill().groupby(keys).pct_change(fill_method=None)
    f["L3_moves_gt_25pct_ex_rates"] = int(
        ((c.ret.abs() > 0.25) & ~c.root.isin(["ZQ", "SR3"])).sum()
    )
    # L4
    a = ch.dropna(subset=["settle"])
    f["L4_settle_before_session"] = int(
        (a.settle_available_at.dt.tz_localize(None) < a.session_date).sum()
    )
    o = ch.dropna(subset=["open_interest"])
    f["L4_oi_before_session_end"] = int(
        (
            o.open_interest_available_at.dt.tz_localize(None)
            < o.session_date + pd.Timedelta(hours=12)
        ).sum()
    )
    # L5 ZQ identity (when the chain holds ZQ)
    zq_rows = ch[ch.root == "ZQ"]
    dff = fred("DFF") if len(zq_rows) else pd.Series(dtype=float)
    zq = (
        ch[ch.root == "ZQ"]
        .dropna(subset=["settle"])
        .sort_values("session_date")
        .groupby("raw_symbol")
        .tail(1)
    )
    zq = zq[zq.expiration.dt.tz_localize(None).dt.normalize() == zq.session_date]
    diffs = []
    for r in zq.itertuples():
        m = r.expiration.tz_localize(None).to_period("M")
        eff = dff.reindex(pd.date_range(m.start_time, m.end_time.normalize()))
        if not eff.isna().any():
            diffs.append((r.settle - (100 - eff.mean())) * 100)
    d = pd.Series(diffs, dtype=float)
    f["L5_zq_identity"] = {
        "contracts": len(d),
        "within_0.5bp": int((d.abs() <= 0.5).sum()),
        "max_abs_bp": round(float(d.abs().max()), 4) if len(d) else None,
        "applies": bool(len(zq_rows)),
    }
    # L5 Yahoo
    yrows = {}
    for root, t in YAHOO.items():
        if root not in held:
            continue
        raw = yf.download(t, start="2010-06-01", progress=False, auto_adjust=False)
        # squeeze columns only: a one-row download must stay a Series, not a scalar
        y = (
            raw["Close"].squeeze(axis="columns")
            if "Close" in raw
            else pd.Series(dtype=float)
        )
        rr = r0[(r0.root == root) & (r0.raw_symbol == r0.prev_sym)].set_index(
            "session_date"
        )
        if y.empty:
            yrows[root] = {"days": 0, "equal": None, "within_0.5pct": None}
            continue
        j = rr[["settle"]].join(y.rename("y"), how="inner").dropna()
        rel = (j.settle / j.y - 1).abs()
        yrows[root] = {
            "days": len(j),
            "equal": round(float((rel <= 1e-6).mean()), 4) if len(j) else None,
            "within_0.5pct": round(float((rel <= 0.005).mean()), 4) if len(j) else None,
        }
    f["L5_yahoo"] = yrows
    # L5 EIA: HO / RB hold-contract-2 returns from this chain vs the EIA NYMEX history
    from alpha_research.quant_data.futures.returns import reconcile_eia_cme

    f["L5_eia"] = {
        p: reconcile_eia_cme(
            p, chain=ch.loc[ch.root == p, ["session_date", "rank", "settle"]]
        )
        for p in ("HO", "RB")
        if p in held
    }
    # L6 (golden values are CL contracts; they apply when the chain holds CL)
    got = ch.set_index(["raw_symbol", ch.session_date.dt.strftime("%Y-%m-%d")])[
        "settle"
    ]
    f["L6_golden_failures"] = [
        (k, v, float(got.get(k, np.nan)))
        for k, v in GOLDEN.items()
        if "CL" in held and not np.isclose(got.get(k, np.nan), v)
    ]
    f["L6_applies"] = "CL" in held
    f["anomalies"] = an.kind.value_counts().to_dict()
    f["vendor_degraded_dates"] = [
        x["date"] for x in manifest["condition"].get("not_available", [])
    ]

    fail = (
        f["L1_dup_keys"]
        or f["L1_sentinel"]
        or f["L2_weekend_sessions"]
        or f["L3_non_positive_unexpected"]
        or f["L4_settle_before_session"]
        or f["L6_golden_failures"]
        or f["L5_zq_identity"]["within_0.5bp"] != f["L5_zq_identity"]["contracts"]
        or manifest["status"] != "success"
    )
    warn = (
        any(v["missing_on_nyse_open_days"] for v in cal_rows.values())
        or f["L2_roll_before_expiry"]
        or sum(f["L2_nan_settle"].values()) > 0
    )
    f["status"] = "FAIL" if fail else ("WARN" if warn else "PASS")

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "report.json").write_text(json.dumps(f, indent=2, default=str))
    lines = [
        f"# Futures chain verification ({DATASET}) — {date.today()}",
        "",
        f"**Status: {f['status']}** (rows {f['rows']:,})",
        "",
    ]
    lines += [
        f"- **{k}**: `{json.dumps(v, default=str)[:600]}`"
        for k, v in f.items()
        if k not in ("status", "rows")
    ]
    (OUT / "report.md").write_text("\n".join(lines) + "\n")
    print(
        json.dumps(
            {
                k: f[k]
                for k in (
                    "status",
                    "L5_zq_identity",
                    "L6_golden_failures",
                    "L2_nan_settle",
                    "L2_roll_before_expiry",
                    "anomalies",
                )
            },
            indent=1,
            default=str,
        )
    )
    print("report ->", OUT)

    from alpha_research.quant_data.tracker import record_safely

    zq = f["L5_zq_identity"]
    summary = (
        f"rows {f['rows']:,}; NaN settles {sum(f['L2_nan_settle'].values())}; early rolls {len(f['L2_roll_before_expiry'])}; "
        f"ZQ identity {zq['within_0.5bp']}/{zq['contracts']}; golden failures {len(f['L6_golden_failures'])}"
    )
    record_safely(
        "verify",
        DATASET,
        summary,
        status=f["status"],
        ref=str(OUT / "report.json"),
    )


if __name__ == "__main__":
    main()
