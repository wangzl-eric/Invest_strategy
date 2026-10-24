"""VIX / market-vol dynamics vs Treasuries, gold and equities (exploratory study).

Created 2026-10-18 (Claude, at the owner's request). Knowledge space: no rigor gates.
Data stop at 2025-03-25 (owner rule for exploratory work: the last 18 months stay
untouched for any strategy's final run).

Inputs
  verified lake  : SPY / TLT / IEF / GLD total returns (yfinance/bars/etf_us/1d),
                   DGS10, T10YIE (fred/macro/global/native, reference dates)
  yfinance       : ^VIX, ^VIX3M, ^MOVE, ^GVZ closes (signal-only indices, unverified)
Output
  data/results.json — every number and series the report draws
  data/inputs.parquet — the aligned daily panel

Run: PYTHONPATH=. python knowledge/studies/2026-10-18_vix_cross_asset/vix_study.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_research.quant_data import lake

CUTOFF = pd.Timestamp("2025-03-25")
OUT = Path(__file__).resolve().parent / "data"
ETFS = ["SPY", "TLT", "IEF", "GLD"]
VOL = {"VIX": "^VIX", "VIX3M": "^VIX3M", "MOVE": "^MOVE", "GVZ": "^GVZ"}


def load() -> pd.DataFrame:
    bars = lake.scan(
        kind="bars",
        provider="yfinance",
        universe="etf_us",
        start="1993-01-01",
        end=CUTOFF,
        filters={"symbol": ETFS},
        pit=False,
    )
    ret = bars.pivot(index="session_date", columns="symbol", values="ret_total")
    macro = lake.scan(
        kind="macro",
        provider="fred",
        start="1990-01-01",
        end=CUTOFF,
        filters={"series_id": ["DGS10", "T10YIE"]},
        pit=False,
    )
    rates = macro.pivot(index="date", columns="series_id", values="value")
    import yfinance as yf

    vol = {}
    for name, tk in VOL.items():
        h = yf.Ticker(tk).history(period="max", auto_adjust=False)["Close"]
        h.index = h.index.tz_localize(None).normalize()
        vol[name] = h
    vol = pd.DataFrame(vol)
    df = ret.add_prefix("r_").join(rates, how="outer").join(vol, how="outer")
    df = df[(df.index <= CUTOFF) & (df.index >= "1990-01-02")]
    return df[df["r_SPY"].notna() | df["VIX"].notna()]


def half_life(x: pd.Series) -> float:
    y = np.log(x.dropna())
    b = np.polyfit(y.shift(1).dropna(), y.iloc[1:], 1)[0]
    return float(np.log(0.5) / np.log(b))


def episodes(v: pd.Series, n: int = 8, gap: int = 120) -> list:
    """Largest VIX peaks at least ``gap`` sessions apart, with the pre-spike level
    (60-session median before the peak) and sessions until VIX had retraced half
    of the spike."""
    out, taken = [], []
    for day in v.sort_values(ascending=False).index:
        i = v.index.get_loc(day)
        if any(abs(i - j) < gap for j in taken):
            continue
        taken.append(i)
        base = float(v.iloc[max(0, i - 60) : i].median())
        half = base + (v.iloc[i] - base) / 2
        after = v.iloc[i:]
        hit = after[after <= half]
        out.append(
            {
                "peak_date": str(day.date()),
                "peak": float(v.iloc[i]),
                "pre_level": base,
                "days_to_half": int(after.index.get_loc(hit.index[0]))
                if len(hit)
                else None,
            }
        )
        if len(out) == n:
            break
    return sorted(out, key=lambda e: e["peak_date"])


def stats(df: pd.DataFrame) -> dict:
    v = df["VIX"].dropna()
    spy = df["r_SPY"]
    # realised forward 21d SPY vol (annualised, %) aligned to the VIX quote date
    fwd_rv = spy[::-1].rolling(21).std()[::-1].shift(-1) * np.sqrt(252) * 100
    vrp = (df["VIX"] - fwd_rv).dropna()
    d = df.dropna(subset=["VIX", "r_SPY"]).copy()
    d["dVIX"] = d["VIX"].diff()
    d = d.dropna(subset=["dVIX"])
    up, dn = d[d["r_SPY"] > 0], d[d["r_SPY"] < 0]
    beta_up = np.polyfit(up["r_SPY"] * 100, up["dVIX"], 1)[0]
    beta_dn = np.polyfit(dn["r_SPY"] * 100, dn["dVIX"], 1)[0]

    ts = (df["VIX"] / df["VIX3M"]).dropna()
    fwd21 = (1 + spy).rolling(21).apply(np.prod, raw=True).shift(-21) - 1
    tsb = pd.DataFrame({"ratio": ts, "fwd": fwd21}).dropna()
    tsb["bucket"] = pd.cut(
        tsb["ratio"],
        [0, 0.85, 0.95, 1.0, 1.1, 9],
        labels=["< 0.85", "0.85–0.95", "0.95–1.00", "1.00–1.10", "> 1.10"],
    )
    by_ts = tsb.groupby("bucket", observed=True).agg(
        days=("fwd", "size"),
        mean=("fwd", "mean"),
        hit=("fwd", lambda s: (s > 0).mean()),
    )

    # cross-asset on VIX shock days (top 5% daily VIX change, 2003+ so TLT exists)
    x = (
        df[df.index >= "2003-01-01"]
        .dropna(subset=["VIX", "r_SPY", "r_TLT", "r_GLD"])
        .copy()
    )
    x["dVIX"] = x["VIX"].diff()
    x["dY10"] = x["DGS10"].ffill().diff() * 100
    cut = x["dVIX"].quantile(0.95)
    shock = x[x["dVIX"] >= cut]
    eras = {
        "2003–2020": ("2003-01-01", "2020-12-31"),
        "2021–2025Q1": ("2021-01-01", "2025-03-25"),
    }
    shock_rows = {}
    for era, (a, b) in eras.items():
        s = shock.loc[a:b]
        shock_rows[era] = {
            "days": len(s),
            "SPY": s["r_SPY"].mean() * 100,
            "TLT": s["r_TLT"].mean() * 100,
            "GLD": s["r_GLD"].mean() * 100,
            "dY10_bp": s["dY10"].mean(),
        }

    # returns by VIX regime (quintile of the prior close), next-day returns, 2003+
    x["q"] = pd.qcut(
        x["VIX"].shift(1), 5, labels=["Q1 calm", "Q2", "Q3", "Q4", "Q5 stressed"]
    )
    by_q = x.groupby("q", observed=True)[["r_SPY", "r_TLT", "r_GLD"]].agg(
        ["mean", "std"]
    )
    regime = {
        str(q): {
            a: {
                "ann_ret": by_q.loc[q, (f"r_{a}", "mean")] * 252 * 100,
                "ann_vol": by_q.loc[q, (f"r_{a}", "std")] * np.sqrt(252) * 100,
            }
            for a in ["SPY", "TLT", "GLD"]
        }
        for q in by_q.index
    }
    vix_q_edges = x["VIX"].shift(1).quantile([0.2, 0.4, 0.6, 0.8]).round(1).tolist()

    # worst SPY months: what did TLT / GLD do?
    m = (1 + df[["r_SPY", "r_TLT", "r_GLD"]].loc["2003-01-01":]).resample(
        "M"
    ).prod() - 1
    worst = m[m["r_SPY"] <= m["r_SPY"].quantile(0.1)]
    hedge = {
        era: {a: worst.loc[a0:b0, f"r_{a}"].mean() * 100 for a in ["SPY", "TLT", "GLD"]}
        | {"months": int(len(worst.loc[a0:b0]))}
        for era, (a0, b0) in eras.items()
    }

    # stock-bond / stock-gold correlation of daily returns by era
    corr = {
        era: {
            "SPY_TLT": x.loc[a:b, "r_SPY"].corr(x.loc[a:b, "r_TLT"]),
            "SPY_GLD": x.loc[a:b, "r_SPY"].corr(x.loc[a:b, "r_GLD"]),
            "TLT_GLD": x.loc[a:b, "r_TLT"].corr(x.loc[a:b, "r_GLD"]),
        }
        for era, (a, b) in eras.items()
    }

    return {
        "cutoff": str(CUTOFF.date()),
        "episodes": episodes(v),
        "corr_by_era": corr,
        "vix": {
            "start": str(v.index[0].date()),
            "mean": v.mean(),
            "median": v.median(),
            "p95": v.quantile(0.95),
            "max": v.max(),
            "max_date": str(v.idxmax().date()),
            "share_above_30": (v > 30).mean(),
            "half_life_days": half_life(v),
        },
        "vrp": {
            "mean": vrp.mean(),
            "median": vrp.median(),
            "share_positive": (vrp > 0).mean(),
            "start": str(vrp.index[0].date()),
        },
        "asymmetry": {
            "beta_down": beta_dn,
            "beta_up": beta_up,
            "corr": d["dVIX"].corr(d["r_SPY"]),
        },
        "term_structure": {
            "share_backwardation": (ts > 1).mean(),
            "start": str(ts.index[0].date()),
            "by_bucket": {
                str(k): {
                    "days": int(r.days),
                    "fwd21_mean_pct": r["mean"] * 100,
                    "hit": r.hit,
                }
                for k, r in by_ts.iterrows()
            },
        },
        "shock": {"threshold_vix_pts": cut, "eras": shock_rows},
        "regime": regime,
        "vix_quintile_edges": vix_q_edges,
        "worst_months": hedge,
        "vol_corr": {
            k: df["VIX"].pct_change().corr(df[k].pct_change()) for k in ["MOVE", "GVZ"]
        },
    }


def series(df: pd.DataFrame) -> dict:
    w = df.resample("W-FRI").last()
    roll = df[["r_SPY", "r_TLT", "r_GLD"]].dropna()
    c_tlt = roll["r_SPY"].rolling(252).corr(roll["r_TLT"]).resample("W-FRI").last()
    c_gld = roll["r_SPY"].rolling(252).corr(roll["r_GLD"]).resample("W-FRI").last()
    spy = df["r_SPY"]
    fwd_rv = spy[::-1].rolling(21).std()[::-1].shift(-1) * np.sqrt(252) * 100
    vrp = (df["VIX"] - fwd_rv).resample("M").mean()
    ts = (df["VIX"] / df["VIX3M"]).resample("W-FRI").last()

    def pts(s: pd.Series, nd: int = 2) -> list:
        s = s.dropna()
        return [[d.strftime("%Y-%m-%d"), round(float(v), nd)] for d, v in s.items()]

    return {
        "vix": pts(w["VIX"], 1),
        "move": pts(w["MOVE"], 1),
        "gvz": pts(w["GVZ"], 1),
        "ts_ratio": pts(ts, 3),
        "vrp": pts(vrp, 1),
        "corr_spy_tlt": pts(c_tlt, 3),
        "corr_spy_gld": pts(c_gld, 3),
        "breakeven": pts(w["T10YIE"], 2),
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    df = load()
    df.to_parquet(OUT / "inputs.parquet")
    res = {"stats": stats(df), "series": series(df)}
    (OUT / "results.json").write_text(json.dumps(res, default=float, indent=1) + "\n")
    print(json.dumps(res["stats"], default=float, indent=1))


if __name__ == "__main__":
    main()
