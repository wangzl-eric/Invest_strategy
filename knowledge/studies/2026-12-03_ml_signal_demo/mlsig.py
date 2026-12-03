# 2026-12-03: created by researcher ml-signal-demo, plan G38 (owner decision DX60). The one pipeline both
# the synthetic runs (block 1) and the real-data look (block 2) go through; settings are fixed in plan.md.
"""Features, labels, purged walk-forward, three models and metrics for the G38 ML-signal study."""
from __future__ import annotations

import numpy as np
import pandas as pd
import yaml
from scipy.stats import norm

CLOCK = "2021-12-31"
TEST_YEARS = list(range(2006, 2022))
BASE = [
    "mom_1m",
    "mom_3m",
    "mom_6m",
    "mom_12_1",
    "vol_1m",
    "vol_6m",
    "mdd_12m",
    "dist_52wh",
    "kf_slope",
]
RANKS = [f"{f}_rank" for f in BASE]
MACRO = ["vix", "vix_chg_1m", "baa10y", "t10y2y"]
FEATURES = BASE + RANKS + MACRO
MODELS = ["logistic", "lightgbm", "xgboost"]
MIN_HIST = 253


# ----------------------------------------------------------------------------- data
def core_tickers() -> list:
    u = yaml.safe_load(open("config/universe/core_etfs.yaml"))
    return [e["ticker"] for e in u["etfs"] if e["role"] == "core"]


def load_real() -> dict:
    """Daily TR index, daily cash and daily macro, all cut at CLOCK by the loader (PIT facade)."""
    from alpha_research.signals.bundle import load_bundle
    from alpha_research.signals.spec import SignalInput

    tick = core_tickers()
    b = load_bundle(
        [
            SignalInput(kind="etf_bars", ids=tick),
            SignalInput(kind="fred", ids=["DTB3", "VIXCLS", "BAA10Y", "T10Y2Y"]),
        ],
        research_clock=CLOCK,
    )
    tr = b.etf("tr_index")[tick].sort_index()
    assert tr.index.max() <= pd.Timestamp(CLOCK)
    if "CPER" in tr:  # ETF-KI-2: bad print 2014-12-04 and the session after it
        bad = tr.index[(tr.index >= "2014-12-04")][:2]
        tr.loc[bad, "CPER"] = np.nan
    tr = tr.dropna(how="all")
    macro = b.macro()
    assert macro.index.max() <= pd.Timestamp(CLOCK)
    idx = tr.index
    m = macro.reindex(idx.union(macro.index)).ffill().reindex(idx)
    rf_d = (m["DTB3"] / 100 / 360).fillna(0.0)
    return {"tr": tr, "rf_d": rf_d, "macro": m[["VIXCLS", "BAA10Y", "T10Y2Y"]]}


# ----------------------------------------------------------------------------- features
def kalman_slope(logp: np.ndarray, sig: np.ndarray) -> np.ndarray:
    """Forward-filtered local-linear-trend slope / daily vol; never smoothed. logp, sig: (T, N)."""
    T, N = logp.shape
    lev, slo = np.zeros(N), np.zeros(N)
    p11, p12, p22 = np.full(N, 100.0), np.zeros(N), np.full(N, 100.0)
    started = np.zeros(N, bool)
    out = np.full((T, N), np.nan)
    for t in range(T):
        y, s2 = logp[t], sig[t] ** 2
        ok = ~np.isnan(y)
        new = ok & ~started
        lev[new], slo[new], p11[new], p12[new], p22[new] = (
            y[new],
            0.0,
            100.0,
            0.0,
            100.0,
        )
        started |= new
        run = started & ~new
        # predict
        lev = np.where(run, lev + slo, lev)
        q = np.where(np.isnan(s2), 1e-7, 1e-3 * s2)
        n11 = p11 + 2 * p12 + p22
        n12 = p12 + p22
        n22 = p22 + q
        p11, p12, p22 = (
            np.where(run, n11, p11),
            np.where(run, n12, p12),
            np.where(run, n22, p22),
        )
        # update where observed
        up = run & ok
        r = np.where(np.isnan(s2), 1e-4, s2)
        S = p11 + r
        k1, k2 = p11 / S, p12 / S
        v = np.where(up, y - lev, 0.0)
        lev = lev + np.where(up, k1 * v, 0.0)
        slo = slo + np.where(up, k2 * v, 0.0)
        a11, a12, a22 = p11 - k1 * p11, p12 - k1 * p12, p22 - k2 * p12
        p11, p12, p22 = (
            np.where(up, a11, p11),
            np.where(up, a12, p12),
            np.where(up, a22, p22),
        )
        out[t] = np.where(
            started & ok, slo / np.sqrt(np.where(np.isnan(s2), np.nan, s2)), np.nan
        )
    return out


def month_ends(idx: pd.DatetimeIndex) -> pd.DatetimeIndex:
    s = pd.Series(idx, index=idx)
    return pd.DatetimeIndex(s.groupby([idx.year, idx.month]).max().values)


def build_panel(tr: pd.DataFrame, rf_d: pd.Series, macro: pd.DataFrame) -> pd.DataFrame:
    """Rows (date, ticker) at month ends with features at t and labels over (t, t+1]."""
    tr = tr.sort_index()
    idx = tr.index
    r = tr.pct_change(fill_method=None)
    sd126 = r.rolling(126, min_periods=20).std()
    kf = pd.DataFrame(
        kalman_slope(np.log(tr.to_numpy()), sd126.to_numpy()),
        index=idx,
        columns=tr.columns,
    )
    feats = {
        "mom_1m": tr / tr.shift(21) - 1,
        "mom_3m": tr / tr.shift(63) - 1,
        "mom_6m": tr / tr.shift(126) - 1,
        "mom_12_1": tr.shift(21) / tr.shift(252) - 1,
        "vol_1m": r.rolling(21, min_periods=15).std() * np.sqrt(252),
        "vol_6m": r.rolling(126, min_periods=100).std() * np.sqrt(252),
        "dist_52wh": tr / tr.rolling(252, min_periods=240).max() - 1,
        "kf_slope": kf,
    }
    me = month_ends(idx)
    pos = idx.get_indexer(me)
    hist = tr.notna().cumsum()
    rf_cum = (1 + rf_d.reindex(idx).fillna(0.0)).cumprod()
    arr = tr.to_numpy()
    rows = []
    for k, (t, p) in enumerate(zip(me, pos)):
        if p < 252:
            continue
        elig = (hist.iloc[p] >= MIN_HIST).to_numpy() & ~np.isnan(arr[p])
        if elig.sum() == 0:
            continue
        w = arr[p - 251 : p + 1]
        mdd = np.nanmin(w / np.fmax.accumulate(w, axis=0) - 1, axis=0)
        d = pd.DataFrame(
            {f: feats[f].iloc[p].to_numpy() for f in feats}, index=tr.columns
        )
        d["mdd_12m"] = mdd
        d["ex_12_1"] = d["mom_12_1"] - (rf_cum.iloc[p - 21] / rf_cum.iloc[p - 252] - 1)
        if k + 1 < len(me):
            q = pos[k + 1]
            d["fwd"] = arr[q] / arr[p] - 1
            d["rf_next"] = rf_cum.iloc[q] / rf_cum.iloc[p] - 1
        else:
            d["fwd"], d["rf_next"] = np.nan, np.nan
        mac = macro.iloc[p]
        d["vix"], d["vix_chg_1m"] = (
            mac["VIXCLS"],
            mac["VIXCLS"] - macro["VIXCLS"].iloc[p - 21],
        )
        d["baa10y"], d["t10y2y"] = mac["BAA10Y"], mac["T10Y2Y"]
        d = d[elig & d["mom_12_1"].notna().to_numpy()]
        d["date"] = t
        rows.append(d.rename_axis("ticker").reset_index())
    pan = pd.concat(rows, ignore_index=True)
    pan = pan[
        pan["fwd"].notna()
    ].copy()  # the last month has no label inside the cutoff
    g = pan.groupby("date")
    for f in BASE:
        pan[f + "_rank"] = g[f].rank(pct=True)
    pan["fwd_rank"] = g["fwd"].rank(pct=True)
    pan["y_xs"] = (pan["fwd_rank"] > 0.5).astype(int)
    pan["trend_on"] = pan["ex_12_1"] > 0
    pan["fwd_ex"] = pan["fwd"] - pan["rf_next"]
    pan["y_meta"] = (pan["fwd_ex"] > 0).astype(int)
    return pan.reset_index(drop=True)


# ----------------------------------------------------------------------------- models
def make_model(name: str):
    if name == "logistic":
        from sklearn.impute import SimpleImputer
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler

        return make_pipeline(
            SimpleImputer(strategy="median"),
            StandardScaler(),
            LogisticRegression(C=1.0, max_iter=2000),
        )
    if name == "lightgbm":
        from lightgbm import LGBMClassifier

        return LGBMClassifier(
            n_estimators=200,
            learning_rate=0.03,
            num_leaves=7,
            max_depth=3,
            min_child_samples=200,
            subsample=0.7,
            subsample_freq=1,
            colsample_bytree=0.7,
            reg_lambda=1.0,
            random_state=0,
            verbose=-1,
            n_jobs=1,
        )
    if name == "xgboost":
        from xgboost import XGBClassifier

        return XGBClassifier(
            n_estimators=200,
            learning_rate=0.03,
            max_depth=3,
            min_child_weight=50,
            subsample=0.7,
            colsample_bytree=0.7,
            reg_lambda=1.0,
            tree_method="hist",
            random_state=0,
            n_jobs=1,
        )
    raise ValueError(name)


def target_rows(pan: pd.DataFrame, target: str) -> tuple:
    if target == "xs":
        return pan, "y_xs"
    return pan[pan["trend_on"]], "y_meta"


def walk_forward(
    pan: pd.DataFrame, target: str, model: str, keep_models: bool = False
) -> dict:
    """Expanding yearly refits; train months t <= t0 - 2 (purge the month whose label meets t0, embargo one)."""
    d, ycol = target_rows(pan, target)
    months = np.sort(pan["date"].unique())
    mpos = {m: i for i, m in enumerate(months)}
    di = d["date"].map(mpos).to_numpy()
    oos, ins, fits = [], [], []
    for Y in TEST_YEARS:
        test_m = [m for m in months if pd.Timestamp(m).year == Y]
        if not test_m:
            continue
        i0 = mpos[test_m[0]]
        tr_mask, te_mask = di <= i0 - 2, np.isin(d["date"].to_numpy(), test_m)
        Xtr, ytr = d.loc[tr_mask, FEATURES], d.loc[tr_mask, ycol]
        if len(ytr) < 500 or ytr.nunique() < 2:
            continue
        mdl = make_model(model).fit(Xtr, ytr)
        base = float(ytr.mean())
        p_te = mdl.predict_proba(d.loc[te_mask, FEATURES])[:, 1]
        p_tr = mdl.predict_proba(Xtr)[:, 1]
        oos.append(
            d.loc[
                te_mask, ["date", "ticker", "fwd", "fwd_ex", "fwd_rank", ycol]
            ].assign(score=p_te, base=base, year=Y)
        )
        ins.append(
            d.loc[
                tr_mask, ["date", "ticker", "fwd", "fwd_ex", "fwd_rank", ycol]
            ].assign(score=p_tr, base=base, year=Y)
        )
        if keep_models:
            fits.append((Y, mdl, d.loc[te_mask]))
    out = {
        "oos": pd.concat(oos, ignore_index=True),
        "ins": pd.concat(ins, ignore_index=True),
        "ycol": ycol,
    }
    if keep_models:
        out["fits"] = fits
    return out


# ----------------------------------------------------------------------------- metrics
def monthly_ic(df: pd.DataFrame, ret: str, min_n: int) -> pd.Series:
    def ic(g):
        if len(g) < min_n or g["score"].nunique() < 2:
            return np.nan
        return g["score"].rank().corr(g[ret].rank())

    return df.groupby("date")[["score", ret]].apply(ic).dropna()


def tstat(s: pd.Series) -> float:
    s = s.dropna()
    return (
        float(s.mean() / s.std(ddof=1) * np.sqrt(len(s)))
        if len(s) > 2 and s.std() > 0
        else np.nan
    )


def xs_metrics(df: pd.DataFrame) -> dict:
    ic = monthly_ic(df, "fwd", 10)
    q = df.groupby("date")["score"].rank(pct=True)
    top, bot = df[q > 0.8], df[q <= 0.2]
    spread = top.groupby("date")["fwd"].mean() - bot.groupby("date")["fwd"].mean()
    sets = top.groupby("date")["ticker"].apply(set)
    turn = [
        1 - len(a & b) / max(len(b), 1) for a, b in zip(sets.iloc[:-1], sets.iloc[1:])
    ]
    return {
        "ic_mean": float(ic.mean()),
        "ic_t": tstat(ic),
        "ic_by_year": {
            int(k): float(v) for k, v in ic.groupby(ic.index.year).mean().items()
        },
        "spread_mean": float(spread.mean()),
        "spread_t": tstat(spread),
        "turnover": float(np.mean(turn)) if turn else np.nan,
        "n_months": int(len(ic)),
    }


def meta_metrics(df: pd.DataFrame) -> dict:
    y = df["y_meta"].to_numpy()
    kept = (df["score"] >= df["base"]).to_numpy()
    base = float(y.mean())
    prec = float(y[kept].mean()) if kept.any() else np.nan
    hit = float(((kept & (y == 1)) | (~kept & (y == 0))).mean())
    ic = monthly_ic(df, "fwd_ex", 5)
    w = 2 * df["score"]
    unsized = df.groupby("date")["fwd_ex"].mean()
    sized = (df["fwd_ex"] * w).groupby(df["date"]).sum() / df.groupby("date").size()
    return {
        "base_rate": base,
        "precision": prec,
        "uplift": prec - base,
        "hit_rate": hit,
        "kept_share": float(kept.mean()),
        "ic_mean": float(ic.mean()) if len(ic) else np.nan,
        "ic_t": tstat(ic),
        "ic_by_year": {
            int(k): float(v) for k, v in ic.groupby(ic.index.year).mean().items()
        },
        "pnl_unsized_mean": float(unsized.mean()),
        "pnl_sized_mean": float(sized.mean()),
        "pnl_diff_t": tstat(sized - unsized),
        "n_cells": int(len(df)),
    }


def metrics(res: dict, target: str) -> dict:
    f = xs_metrics if target == "xs" else meta_metrics
    return {"oos": f(res["oos"]), "ins": f(res["ins"])}


def normal_score(x: np.ndarray) -> np.ndarray:
    """Normal score of cross-sectional ranks (NaN kept)."""
    out = np.full_like(x, np.nan, dtype=float)
    ok = ~np.isnan(x)
    n = ok.sum()
    if n > 1:
        out[ok] = norm.ppf((pd.Series(x[ok]).rank().to_numpy() - 0.5) / n)
    return out
