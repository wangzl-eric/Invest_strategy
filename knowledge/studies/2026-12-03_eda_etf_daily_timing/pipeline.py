"""IDEA-071 pipeline (eda_plan.md §5-§9), the one code path for synthetic worlds and the real looks.

Inputs are date x ticker frames of daily excess returns (over cash), plus VIX and VIX3M series and
the asset-class tag per ticker. Nothing here reads data: callers pass frames already cut at the
clock. Outputs: out-of-sample direction score, size and weight, and the forward 10-session excess
return for the looks.
"""

from __future__ import annotations

from typing import Dict, Mapping, Optional

import lightgbm as lgb
import numpy as np
import pandas as pd

H = 10  # label horizon, sessions
PURGE = 10
EMBARGO = 10
FIRST_TEST_YEAR, LAST_TEST_YEAR = 2012, 2021
COST_BP = 5.0  # synthetic runs: proportional cost per unit of weight traded (1x)

DIR_PARAMS = dict(
    objective="binary",
    n_estimators=300,
    learning_rate=0.03,
    num_leaves=7,
    min_child_samples=500,
    colsample_bytree=0.8,
    subsample_freq=1,
    random_state=0,
    verbose=-1,
    n_jobs=1,
)
SIZE_PARAMS = dict(DIR_PARAMS, objective="regression")


def _ema(x: pd.DataFrame, span: int) -> pd.DataFrame:
    return x.ewm(span=span, adjust=False, min_periods=span).mean()


def features(
    ex: pd.DataFrame, vix: pd.Series, vix3m: pd.Series
) -> Dict[str, pd.DataFrame]:
    """Direction (trend) and sizing (vol) features, each date x ticker, data up to t only."""
    lp = np.log1p(ex).cumsum().where(ex.notna())
    rv = {
        w: ex.rolling(w, min_periods=max(5, int(w * 0.7))).std() * np.sqrt(252)
        for w in (5, 21, 63, 252)
    }
    sig = rv[63] / np.sqrt(
        252
    )  # daily vol for scaling price differences (log-price units)
    d: Dict[str, pd.DataFrame] = {}
    for n in (5, 10, 21, 63, 126, 252):
        d[f"ret_{n}"] = (lp - lp.shift(n)) / (sig * np.sqrt(n))
    d["ret_252_21"] = (lp.shift(21) - lp.shift(252)) / (sig * np.sqrt(231))
    for f, s in ((8, 32), (16, 64), (32, 128), (64, 256)):
        d[f"ewmac_{f}_{s}"] = (_ema(lp, f) - _ema(lp, s)) / sig
    for n in (50, 200):
        d[f"ma_{n}"] = (lp - lp.rolling(n, min_periods=n).mean()) / sig
    for n in (20, 120):
        lo, hi = lp.rolling(n, min_periods=n).min(), lp.rolling(n, min_periods=n).max()
        d[f"brk_{n}"] = (lp - lo) / (hi - lo).replace(0, np.nan)
    d["disagree"] = (
        (np.sign(lp - lp.shift(21)) != np.sign(lp - lp.shift(252)))
        .astype(float)
        .where(lp.shift(252).notna())
    )
    v: Dict[str, pd.DataFrame] = {}

    def bc(s: pd.Series) -> pd.DataFrame:  # one market series broadcast to every ticker
        return pd.DataFrame(
            np.repeat(s.to_numpy()[:, None], ex.shape[1], 1),
            index=ex.index,
            columns=ex.columns,
        )

    v["log_vix"] = bc(np.log(vix.reindex(ex.index).ffill()))
    v["vix_ratio"] = bc((vix / vix3m).reindex(ex.index).ffill())
    for w in (5, 21, 63, 252):
        v[f"log_rv_{w}"] = np.log(rv[w])
    v["rv_5_63"] = rv[5] / rv[63]
    v["semivol_21"] = np.log(
        ex.clip(upper=0).pow(2).rolling(21, min_periods=15).mean().pow(0.5)
        * np.sqrt(252)
    )
    return {"dir": d, "vol": v}


def labels(ex: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    lr = np.log1p(ex)
    fwd = lr[::-1].rolling(H, min_periods=H).sum()[::-1].shift(-1)
    sq = (ex**2)[::-1].rolling(H, min_periods=H).sum()[::-1].shift(-1)
    return {
        "up": (fwd > 0).astype(float).where(fwd.notna()),
        "fwd": np.expm1(fwd),
        "logvol": np.log(np.sqrt(sq / H * 252)).replace(-np.inf, np.nan),
    }


def _long(frames: Mapping[str, pd.DataFrame], classes: pd.Series) -> pd.DataFrame:
    df = pd.concat({k: f.stack(future_stack=True) for k, f in frames.items()}, axis=1)
    df.index.names = ["date", "ticker"]
    df["asset_class"] = pd.Categorical(
        df.index.get_level_values("ticker").map(classes),
        categories=sorted(set(classes)),
    )
    return df


def walk_forward(
    ex: pd.DataFrame,
    vix: pd.Series,
    vix3m: pd.Series,
    classes: pd.Series,
    start: str = "2008-01-02",
    end: str = "2021-12-31",
) -> Dict[str, pd.DataFrame]:
    """Yearly expanding refits, test years 2012-2021; returns OOS p, sigma_hat, size, weight."""
    ex = ex.loc[:end]
    feats = features(ex, vix, vix3m)
    lab = labels(ex)
    Xd = _long(feats["dir"], classes)
    Xv = _long(feats["vol"], classes)
    y = _long({"up": lab["up"], "logvol": lab["logvol"]}, classes)[["up", "logvol"]]
    dates = Xd.index.get_level_values("date")
    keep = (dates >= pd.Timestamp(start)) & ex.stack(future_stack=True).reindex(
        Xd.index
    ).notna().to_numpy()
    Xd, Xv, y, dates = Xd[keep], Xv[keep], y[keep], dates[keep]
    n_t = pd.Series(1.0, index=Xd.index).groupby(level="date").transform("sum")
    weight = (1.0 / H) / n_t  # average uniqueness (1/H inside a series) x 1/N_t
    sessions = ex.index
    p_out, s_out = [], []
    for year in range(FIRST_TEST_YEAR, LAST_TEST_YEAR + 1):
        test_start = sessions[sessions >= pd.Timestamp(f"{year}-01-01")][0]
        i0 = sessions.get_loc(test_start)
        train_last = sessions[
            i0 - 1 - PURGE - EMBARGO
        ]  # label of train_last ends EMBARGO sessions before test
        tr = dates <= train_last
        te = (dates >= test_start) & (dates <= pd.Timestamp(f"{year}-12-31"))
        ok_d = tr & y["up"].notna().to_numpy()
        ok_v = tr & y["logvol"].notna().to_numpy()
        frac = float(min(1.0, max(0.05, 1.0 / H)))
        md = lgb.LGBMClassifier(**DIR_PARAMS, subsample=frac)
        md.fit(Xd[ok_d], y["up"][ok_d], sample_weight=weight[ok_d])
        mv = lgb.LGBMRegressor(**SIZE_PARAMS, subsample=frac)
        mv.fit(Xv[ok_v], y["logvol"][ok_v], sample_weight=weight[ok_v])
        base = y["up"][ok_d].groupby(level="ticker").mean()
        sig_train = (
            pd.Series(mv.predict(Xv[ok_v]), index=Xv[ok_v].index)
            .groupby(level="ticker")
            .median()
        )
        p = pd.Series(md.predict_proba(Xd[te])[:, 1], index=Xd[te].index)
        sh = pd.Series(mv.predict(Xv[te]), index=Xv[te].index)
        tick = p.index.get_level_values("ticker")
        p_out.append(
            pd.DataFrame({"p": p, "base": tick.map(base).to_numpy()}, index=p.index)
        )
        star = tick.map(sig_train).to_numpy()
        s_out.append(
            pd.DataFrame({"log_sigma_hat": sh, "log_sigma_star": star}, index=sh.index)
        )
    P = pd.concat(p_out)
    S = pd.concat(s_out)
    p = P["p"].unstack()
    score = (P["p"] - P["base"]).unstack()
    size = np.exp(S["log_sigma_star"] - S["log_sigma_hat"]).clip(upper=1.0).unstack()
    size = size.where(size.notna(), 1.0).where(
        p.notna()
    )  # an ETF new to the model: size 1 until a refit
    d = (p > 0.5).astype(float).where(p.notna())
    return {
        "p": p,
        "score": score,
        "size": size,
        "weight": (d * size),
        "fwd": lab["fwd"].reindex_like(p),
    }


def book(
    weight: pd.DataFrame,
    ex: pd.DataFrame,
    hold_days: Optional[Mapping[str, int]] = None,
    cost_bp: float = COST_BP,
) -> Dict[str, pd.Series]:
    """Equal-sleeve book (1/N_t of capital per ETF available that day): weights set after the close of t,
    earned over t+1; the 30-day hold applied to each sleeve; cost on each unit of weight traded.
    """
    from alpha_research.backtests.hold import apply_min_hold

    w = weight.fillna(0.0)
    if hold_days:
        trade_dates = list(w.index[1:]) + [w.index[-1] + pd.offsets.BDay(1)]
        w = apply_min_hold(w, hold_days, trade_dates)
    r = ex.reindex_like(w).shift(-1)
    live = weight.notna() & r.notna()
    n = live.sum(axis=1).replace(0, np.nan)
    gross = (w * r).where(live).sum(axis=1) / n
    turn = w.diff().abs().where(live).sum(axis=1) / n
    net = gross - turn * cost_bp / 1e4
    avg_w = w.where(live).mean()
    b1 = (r.mul(avg_w, axis=1)).where(live).sum(axis=1) / n
    return {
        "gross": gross.dropna(),
        "net": net.dropna(),
        "b1": b1.dropna(),
        "turnover": turn.dropna(),
        "avg_weight": avg_w,
    }


def spanning_alpha(net: pd.Series, base: pd.Series, lags: int = H) -> Dict[str, float]:
    from knowledge.shared.eda.stats import ols_hac

    d = pd.concat([net, base], axis=1).dropna()
    fit = ols_hac(
        d.iloc[:, 0].to_numpy(),
        np.column_stack([np.ones(len(d)), d.iloc[:, 1].to_numpy()]),
        lags=lags,
    )
    a, se = float(fit["beta"][0]), float(fit["se"][0])
    return {
        "alpha_ann": a * 252,
        "t": a / se if se > 0 else float("nan"),
        "beta": float(fit["beta"][1]),
    }
