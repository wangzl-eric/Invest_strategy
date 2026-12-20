"""Verify the ALFRED vintages of IDEA-106's series (G206) and write the sign-off report.

Checks, thresholds fixed before the first run (2026-12-21, researcher session rf-team-g162-credit-hedge)
  L0  manifest status success; snapshot sha256 recomputed = manifest; clean rows = manifest          FAIL
  L1  schema (date, realtime_start, value); one row per (date, realtime_start); finite values;
      within a date, each later vintage changes the value                                             FAIL
  L2  first observation = FRED's observation_start                                                    FAIL
      a gap of more than 45 days between observations                                                 WARN
      latest observation older than 90 days at the run                                                WARN
      real time starts after 2001-07 (the window a test would use): the first vintage of the series   WARN
  L3  diffusion indexes within [-100, 100]; levels > 0                                                FAIL
  L4  the latest vintage equals the series FRED serves today, on every observation (within 1e-9)       FAIL
      no observation is first published before its reference month starts                            FAIL
  L5  release timing, real-time observations to 2025-09: days from the reference month's start to
      the first publication (min, median, max); reported, not graded
  L6  golden first prints of April 2020, from the public record (the release headline, its rounding)  FAIL
  L7  revisions, real-time observations to 2025-09: first print against latest, of the level
      (surveys) or of the month-on-month change (activity), as a share of the change's own spread;
      reported, not graded

Changed after the first run (2026-12-21, before any sign-off; the first run's report is kept beside the second):
  * rows without a value ('.' in ALFRED: no value in that vintage) are kept by the ingest. The first run's
    FAILs "vintage_without_change" (UMCSENT 92, INDPRO 26) and DGORDER's start and latest checks came only
    from dropping them. L1's finite check reads the rows with a value, the no-change check every row; L2
    and L4 read the latest value, leaving withdrawn observations out
  * "real time from" was the first month first published after the series' first vintage. PAYEMS showed
    that is wrong when the first vintage does not hold the whole history (1939 first appears in 1961). It
    is now the first month from which every later month was first published after the first vintage.
    A rule "every later month published within 120 days" was tried in between and dropped the same hour:
    the shutdowns of 2013, 2018-19 and 2025 delayed some releases past it, which is a fact about timing,
    not a gap in real time. Those delays are now listed per series (L5, more than 75 days, from 2001), not
    graded. The 2001-07 line of L2 is unchanged

Output: data/verification/fred/macro/alfred_us/<run date>/report.{json,md}
Usage:  python -m alpha_research.quant_data.verify_alfred
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd

from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.pipelines.ingest_alfred import (
    ALFRED_ID,
    COLUMNS,
    SERIES,
    first_release,
    latest,
    snapshot_sha256,
)
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetLayer

REPO = Path(__file__).resolve().parents[2]
REAL_TIME_BY = "2001-07-01"
READ_TO = "2025-09-30"
#: (series, reference month, kind, headline, half the headline's rounding step). Public record: the first
#: release of each statistic for April 2020. "level" is the published value, "change" the month-on-month
#: change in the same vintage (percent, or thousands for payrolls).
GOLDEN = [
    (
        "PAYEMS",
        "2020-04-01",
        "change",
        -20500.0,
        50.0,
    ),  # BLS, 2020-05-08: -20.5 million
    ("INDPRO", "2020-04-01", "change_pct", -11.2, 0.05),  # Fed G.17, 2020-05-15: -11.2%
    ("RSAFS", "2020-04-01", "change_pct", -16.4, 0.05),  # Census, 2020-05-15: -16.4%
    ("HOUST", "2020-04-01", "level", 891.0, 0.5),  # Census, 2020-05-19: 891,000 a year
    ("DGORDER", "2020-04-01", "change_pct", -17.2, 0.05),  # Census, 2020-05-26: -17.2%
    (
        "GACDFSA066MSFRBPHI",
        "2020-04-01",
        "level",
        -56.6,
        0.05,
    ),  # Philadelphia Fed, 2020-04-16
    (
        "GACDISA066MSFRBNY",
        "2020-04-01",
        "level",
        -78.2,
        0.05,
    ),  # New York Fed, 2020-04-15
    ("BACTSAMFRBDAL", "2020-04-01", "level", -73.7, 0.05),  # Dallas Fed, 2020-04-27
    (
        "UMCSENT",
        "2020-04-01",
        "level",
        71.8,
        0.05,
    ),  # University of Michigan final April 2020
]


def as_of(obs: pd.DataFrame, when: pd.Timestamp) -> pd.Series:
    """The series as published on ``when``: each date's last value with realtime_start <= when."""
    v = obs[obs["realtime_start"] <= when]
    return v.sort_values(["date", "realtime_start"]).groupby("date")["value"].last()


def first_prints(obs: pd.DataFrame) -> pd.DataFrame:
    """First print of each observation, with the previous month as published on the same day."""
    f = first_release(obs).set_index("date")
    prev = []
    by_date = {
        d: g.sort_values("realtime_start")
        for d, g in obs.dropna(subset=["value"]).groupby("date")
    }
    for d, row in f.iterrows():
        g = by_date.get(d - pd.offsets.MonthBegin(1))
        if g is None:
            prev.append(np.nan)
            continue
        g = g[g["realtime_start"] <= row["realtime_start"]]
        prev.append(g["value"].iloc[-1] if len(g) else np.nan)
    f["previous_same_vintage"] = prev
    return f


def real_time_from(obs: pd.DataFrame) -> Optional[pd.Timestamp]:
    """First reference month from which every month was first published after the series' first vintage."""
    f = first_release(obs).sort_values("date").reset_index(drop=True)
    old = f["realtime_start"] <= obs["realtime_start"].min()
    if old.iloc[-1]:
        return None
    return f["date"].iloc[old[old].index.max() + 1] if old.any() else f["date"].iloc[0]


def late_first_prints(
    obs: pd.DataFrame, after: str = "2001-01-01", days: int = 75
) -> list:
    """Real-time months first published more than ``days`` after their month start (delayed releases)."""
    f = first_release(obs)
    f = f[(f["realtime_start"] > obs["realtime_start"].min()) & (f["date"] >= after)]
    late = f[(f["realtime_start"] - f["date"]).dt.days > days]
    return [
        [str(d.date())[:7], str(r.date())]
        for d, r in zip(late["date"], late["realtime_start"])
    ]


def check_series(
    obs: pd.DataFrame, entry: dict[str, Any], served: Optional[pd.Series], today: str
) -> dict:
    fails: dict[str, Any] = {}
    warns: dict[str, Any] = {}
    sid = entry["series_id"]
    if list(obs.columns) != list(COLUMNS):
        fails["schema"] = list(obs.columns)
    if obs.duplicated(["date", "realtime_start"]).any():
        fails["duplicate_vintage"] = int(
            obs.duplicated(["date", "realtime_start"]).sum()
        )
    live = obs["value"].dropna()
    if not np.isfinite(live).all():
        fails["non_finite"] = int((~np.isfinite(live)).sum())
    o = obs.sort_values(["date", "realtime_start"])
    before = o.groupby("date")["value"].shift()
    repeat = o.duplicated("date") & (
        (o["value"] == before) | (o["value"].isna() & before.isna())
    )
    if repeat.any():
        fails["vintage_without_change"] = int(repeat.sum())

    last = latest(obs).set_index("date")["value"]
    first_obs = last.index.min()
    if (
        entry.get("observation_start")
        and str(first_obs.date()) != entry["observation_start"]
    ):
        fails["start_not_observation_start"] = {
            "first": str(first_obs.date()),
            "fred": entry["observation_start"],
        }
    d = pd.Series(sorted(last.index))
    gaps = d.diff().dt.days
    if (gaps > 45).any():
        warns["gaps"] = {
            "n": int((gaps > 45).sum()),
            "after": [str(x.date()) for x in d[gaps > 45][-5:]],
        }
    if (pd.Timestamp(today) - d.iloc[-1]).days > 90:
        warns["stale_end"] = str(d.iloc[-1].date())
    rt = real_time_from(obs)
    if rt is None or rt > pd.Timestamp(REAL_TIME_BY):
        warns["real_time_starts_late"] = str(rt.date()) if rt is not None else None

    diffusion = "iffusion" in SERIES[sid][1]
    v = obs.dropna(subset=["value"])
    bad = ~v["value"].between(-100, 100) if diffusion else v["value"] <= 0
    if bad.any():
        fails["value_domain"] = [str(x.date()) for x in v.loc[bad, "date"][:20]]

    if served is not None:
        j = pd.concat([last.rename("alfred"), served.rename("fred")], axis=1)
        off = j[~np.isclose(j["alfred"], j["fred"], rtol=0, atol=1e-9)]
        if len(off):
            fails["latest_differs_from_fred"] = {
                "n": len(off),
                "dates": [str(x.date()) for x in off.index[:10]],
            }
    early = first_release(obs)
    early = early[early["realtime_start"] < early["date"]]
    if len(early):
        fails["published_before_month_start"] = [
            str(x.date()) for x in early["date"][:10]
        ]

    fp = first_prints(obs)
    win = fp.loc[
        (fp.index >= (rt or fp.index.max())) & (fp.index <= pd.Timestamp(READ_TO))
    ]
    days = (win["realtime_start"] - win.index.to_series()).dt.days
    timing = (
        {
            "n": int(len(days)),
            "min": int(days.min()),
            "median": float(days.median()),
            "max": int(days.max()),
        }
        if len(days)
        else None
    )
    revisions = None
    if len(win) > 12:
        lat = last.reindex(win.index)
        lat_prev = last.reindex(win.index - pd.offsets.MonthBegin(1)).to_numpy()
        if diffusion or sid == "UMCSENT":
            first_x, latest_x = win["value"], lat
            spread = latest_x.diff().std()
            unit = "index points"
        else:
            first_x = 100 * (win["value"] / win["previous_same_vintage"] - 1)
            latest_x = 100 * (lat / lat_prev - 1)
            spread = latest_x.std()
            unit = "percent, month on month"
        rev = (latest_x - first_x).dropna()
        revisions = {
            "measure": "level"
            if (diffusion or sid == "UMCSENT")
            else "month-on-month change",
            "unit": unit,
            "n": int(len(rev)),
            "mean_abs_revision": round(float(rev.abs().mean()), 3),
            "spread_of_the_measure": round(float(spread), 3),
            "revision_share_of_spread": round(float(rev.abs().mean() / spread), 3)
            if spread
            else None,
            "share_revised": round(float((rev.abs() > 1e-9).mean()), 3),
        }
    return {
        "side": SERIES[sid][0],
        "what": SERIES[sid][1],
        "rows": len(obs),
        "observations": int(len(last)),
        "withdrawn_rows": int(obs["value"].isna().sum()),
        "first": str(first_obs.date()),
        "last": str(d.iloc[-1].date()),
        "first_vintage": str(obs["realtime_start"].min().date()),
        "real_time_from": str(rt.date()) if rt is not None else None,
        "seasonal_adjustment": entry.get("seasonal_adjustment"),
        "L5_release_days_after_month_start": timing,
        "L5_late_first_prints": late_first_prints(obs),
        "L7_revisions": revisions,
        "fail": fails,
        "warn": warns,
    }


def golden(frames: dict[str, pd.DataFrame]) -> list[dict[str, Any]]:
    out = []
    for sid, day, kind, want, tol in GOLDEN:
        obs = frames.get(sid)
        got = None
        if obs is not None:
            fp = first_prints(obs)
            t = pd.Timestamp(day)
            if t in fp.index:
                r = fp.loc[t]
                if kind == "level":
                    got = float(r["value"])
                elif kind == "change":
                    got = float(r["value"] - r["previous_same_vintage"])
                else:
                    got = float(100 * (r["value"] / r["previous_same_vintage"] - 1))
                published = str(r["realtime_start"].date())
        out.append(
            {
                "series": sid,
                "month": day,
                "kind": kind,
                "want": want,
                "got": None if got is None else round(got, 3),
                "published": published if got is not None else None,
                "pass": got is not None and abs(got - want) <= tol + 1e-9,
            }
        )
    return out


def fred_latest(series_id: str) -> pd.Series:
    from alpha_research.quant_data.connectors.fred_series import fetch_series

    obs, _ = fetch_series(series_id)
    return obs.set_index("date")["value"]


def verify(
    settings: Optional[QuantDataSettings] = None,
    today: Optional[str] = None,
    served=fred_latest,
) -> dict:
    settings = settings or QuantDataSettings.from_env()
    today = today or date.today().isoformat()
    lake = DataLakeConfig(root=settings.data_lake_root)
    raw_root = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=ALFRED_ID)
    clean_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=ALFRED_ID)
    manifest = json.loads((clean_root / "_ingest_manifest.json").read_text())
    report: dict[str, Any] = {
        "dataset": ALFRED_ID.slug(),
        "run_date": today,
        "fail": {},
        "warn": {},
    }
    if manifest.get("status") != "success":
        report["fail"]["L0_manifest"] = manifest.get("error", manifest.get("status"))
    per: dict[str, Any] = {}
    frames: dict[str, pd.DataFrame] = {}
    for entry in manifest.get("files", []):
        sid = entry["series_id"]
        snap = pd.read_parquet(raw_root / entry["snapshot"])
        obs = pd.read_parquet(clean_root / f"series_id={sid}" / "part-000.parquet")
        frames[sid] = obs
        res = check_series(obs, entry, served(sid) if served else None, today)
        if snapshot_sha256(snap) != entry["sha256"]:
            res["fail"]["L0_sha256"] = True
        if len(obs) != entry["rows"]:
            res["fail"]["L0_rows"] = {"clean": len(obs), "manifest": entry["rows"]}
        per[sid] = res
    gold = golden(frames)
    report["golden"] = gold
    if not all(g["pass"] for g in gold):
        report["fail"]["L6_golden"] = [g for g in gold if not g["pass"]]
    report["rows"] = sum(r["rows"] for r in per.values())
    report["per_series"] = per
    any_fail = report["fail"] or any(r["fail"] for r in per.values())
    any_warn = report["warn"] or any(r["warn"] for r in per.values())
    report["status"] = "FAIL" if any_fail else ("WARN" if any_warn else "PASS")
    report["code"] = manifest.get("code")
    return report


def write_report(report: dict, out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, indent=2, default=str) + "\n")
    g = report["golden"]
    lines = [
        f"# ALFRED vintages verification ({report['dataset']}) — {report['run_date']}",
        "",
        f"**Status: {report['status']}** — {report['rows']:,} published values, {len(report['per_series'])} series",
        "",
        f"- Dataset-level FAIL: `{json.dumps(report['fail'], default=str)}`",
        f"- Golden first prints of April 2020: {sum(x['pass'] for x in g)}/{len(g)} pass",
        "",
        "| series | side | observations | first | real time from | release day (median, max) | FAIL | WARN |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for sid, r in report["per_series"].items():
        t = r["L5_release_days_after_month_start"] or {}
        lines.append(
            f"| {sid} | {r['side']} | {r['observations']:,} | {r['first']} | {r['real_time_from']} | "
            f"{t.get('median')}, {t.get('max')} | {', '.join(r['fail']) or '—'} | {', '.join(r['warn']) or '—'} |"
        )
    lines += [
        "",
        "| golden | month | kind | want | got | published | pass |",
        "|---|---|---|---|---|---|---|",
    ]
    for x in g:
        lines.append(
            f"| {x['series']} | {x['month']} | {x['kind']} | {x['want']} | {x['got']} | {x['published']} | {x['pass']} |"
        )
    (out / "report.md").write_text("\n".join(lines) + "\n")
    return out / "report.json"


def main() -> int:
    from alpha_research.quant_data.tracker import record_safely

    report = verify()
    path = write_report(
        report, REPO / "data/verification/fred/macro/alfred_us" / report["run_date"]
    )
    record_safely(
        "verify",
        ALFRED_ID.slug(),
        f"published values {report['rows']:,}, {len(report['per_series'])} series; "
        f"golden {sum(x['pass'] for x in report['golden'])}/{len(report['golden'])}",
        status=report["status"],
        ref=str(path),
    )
    print("STATUS", report["status"], "->", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
