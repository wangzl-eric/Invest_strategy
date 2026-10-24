"""Build the dashboard's CSV files from the study outputs (2026-10-19).

Reads data/results.json (vix_study.py) and data/drift.json (vix_drift.py) and writes, through the
shared study-dashboard writer (embargo and size checks), every file the report attaches:

  data/report/study_facts.csv          facts: headline figures and the small tables
  data/report/weekly_vol_corr.csv      series: weekly VIX, MOVE, GVZ, VIX/VIX3M, rolling correlations
  data/report/monthly_vrp.csv          series: monthly mean VRP
  data/report/vix_ou_fit.csv           table: OU fit, horizon half-lives, two-speed fit
  data/report/vix_drift_curve.csv      table: kernel drift and diffusion by VIX level, OU null band
  data/report/vix_halflife_by_horizon.csv, vix_halflife_by_level.csv   tables: half-life tests
  data/report/report_manifest.json     title, description, rows and sha256 of each file

Run: PYTHONPATH=. python knowledge/studies/2026-10-18_vix_cross_asset/export_report.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from knowledge.shared.study_dashboard.writer import ReportWriter, clip_period_labels

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"

OU_LABELS = {
    "b": "AR(1) slope b",
    "kappa_per_session": "OU speed κ (per session)",
    "mu_vix": "OU long-run level e^μ (VIX)",
    "sigma_annual": "OU σ (annualised, log VIX)",
    "half_life_ou": "OU half-life (sessions)",
    "eq_np_vix": "Kernel-drift equilibrium (VIX)",
    "bandwidth_log": "Kernel bandwidth (log VIX)",
    "n_sessions": "Sessions",
    "w_fast": "Two-speed fit: weight of fast part",
    "hl_fast": "Two-speed fit: fast half-life (sessions)",
    "hl_slow": "Two-speed fit: slow half-life (sessions)",
    "hl_h1": "Implied half-life at 1-session horizon",
    "hl_h21": "Implied half-life at 21-session horizon",
    "hl_h252": "Implied half-life at 252-session horizon",
    "null_hl_h252_hi": "OU null, 95th pct at 252 sessions",
    "share_grid_outside_null": "Share of VIX grid where kernel drift is outside the OU band",
}


def facts(st: dict) -> dict:
    v, ts = st["vix"], st["term_structure"]
    out = {
        "headline": {
            k: {"value": x}
            for k, x in {
                "vix_mean": v["mean"],
                "vix_median": v["median"],
                "vix_p95": v["p95"],
                "vix_max": v["max"],
                "vix_share_above_30": v["share_above_30"],
                "vix_half_life_days": v["half_life_days"],
                "vix_max_date": v["max_date"],
                "vrp_mean": st["vrp"]["mean"],
                "vrp_median": st["vrp"]["median"],
                "vrp_share_positive": st["vrp"]["share_positive"],
                "ts_backwardation_share": ts["share_backwardation"],
                "asym_beta_down": st["asymmetry"]["beta_down"],
                "asym_beta_up": st["asymmetry"]["beta_up"],
                "asym_corr": st["asymmetry"]["corr"],
                "volcorr_MOVE": st["vol_corr"]["MOVE"],
                "volcorr_GVZ": st["vol_corr"]["GVZ"],
                "shock_threshold": st["shock"]["threshold_vix_pts"],
            }.items()
        }
    }
    out["ts_bucket"] = {
        k: {"days": r["days"], "fwd21_mean_pct": r["fwd21_mean_pct"], "hit": r["hit"]}
        for k, r in ts["by_bucket"].items()
    }
    out["shock"] = st["shock"]["eras"]
    out["worst_months"] = {
        era: {"months": r["months"], **{a: r[a] for a in ["SPY", "TLT", "GLD"]}}
        for era, r in st["worst_months"].items()
    }
    out["corr_era"] = st["corr_by_era"]
    out["regime"] = {
        q: {
            f"{a}_{m}": r[a][f"ann_{m}"]
            for a in ["SPY", "TLT", "GLD"]
            for m in ["ret", "vol"]
        }
        for q, r in st["regime"].items()
    }
    out["regime_edges"] = {
        f"q{i + 1}": {"value": e} for i, e in enumerate(st["vix_quintile_edges"])
    }
    out["episodes"] = {
        e["peak_date"]: {
            "peak": e["peak"],
            "pre_level": e["pre_level"],
            "days_to_half": e["days_to_half"],
        }
        for e in st["episodes"]
    }
    return out


def series(ser: dict, names: dict, last_obs: pd.Timestamp) -> pd.DataFrame:
    cols = {
        col: pd.Series({pd.Timestamp(d): x for d, x in ser[key]})
        for col, key in names.items()
    }
    frame = pd.DataFrame(cols).sort_index()
    frame.index = clip_period_labels(
        frame.index, last_obs
    )  # a W-FRI / month-end label can sit after the data
    return frame


def main() -> None:
    res = json.loads((DATA / "results.json").read_text())
    drift = json.loads((DATA / "drift.json").read_text())
    last_obs = (
        pd.read_parquet(DATA / "inputs.parquet", columns=["VIX"]).dropna().index.max()
    )

    rw = ReportWriter(DATA / "report")
    rw.facts(
        "study_facts",
        facts(res["stats"]),
        title="Study statistics",
        description="Summary statistics from vix_study.py: VIX level and half-life, VRP, term-structure buckets, "
        "shock-day and worst-month returns by era, correlations, VIX-quintile returns, spike episodes.",
    )
    weekly = series(
        res["series"],
        {
            "vix": "vix",
            "move": "move",
            "gvz": "gvz",
            "ts_ratio": "ts_ratio",
            "corr_spy_tlt": "corr_spy_tlt",
            "corr_spy_gld": "corr_spy_gld",
        },
        last_obs,
    )
    rw.series(
        "weekly_vol_corr",
        weekly,
        date_col="week",
        title="Weekly vol and correlations",
        description="Weekly closes of VIX, MOVE, GVZ and VIX/VIX3M (yfinance), plus rolling 1-year SPY–TLT and "
        "SPY–GLD return correlations from the verified ETF lake.",
    )
    rw.series(
        "monthly_vrp",
        series(res["series"], {"vrp": "vrp"}, last_obs),
        date_col="month",
        title="Monthly variance risk premium",
        description="Monthly mean of VIX minus SPY's realised volatility over the next 21 sessions, in vol points.",
    )
    ou = drift["ou"]
    rw.table(
        "vix_ou_fit",
        pd.DataFrame(
            [{"key": k, "label": lab, "value": ou[k]} for k, lab in OU_LABELS.items()]
        ),
        title="OU fit to log VIX",
        description="OU baseline (FIRV ch.2 mapping), kernel-drift equilibrium, implied "
        "half-life by horizon, OU null bound and two-speed fit (vix_drift.py).",
    )
    rw.table(
        "vix_drift_curve",
        pd.DataFrame(drift["curve"]),
        title="VIX drift by level",
        description="Local-linear kernel drift and kernel diffusion of log VIX by VIX level, with the OU line and "
        "the 5–95% band from simulated OU paths (vix_drift.py).",
    )
    rw.table(
        "vix_halflife_by_horizon",
        pd.DataFrame(drift["horizon"]),
        title="Half-life by horizon",
        description="Implied half-life of log VIX from regressions over 1 to 252 sessions, against the OU constant, "
        "the simulated-OU band and the two-speed fit (vix_drift.py).",
    )
    rw.table(
        "vix_halflife_by_level",
        pd.DataFrame(drift["buckets"]),
        title="Half-life by VIX level",
        description="Sessions for the average log-VIX path to close half the gap to equilibrium, by starting VIX "
        "bucket: observed, kernel-model Monte Carlo and OU (vix_drift.py).",
    )
    print("wrote", rw.close())


if __name__ == "__main__":
    main()
