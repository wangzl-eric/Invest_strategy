# 2026-12-07: created by Claude (researcher event-flows, plan G70) — per-ETF, per-year trading
# cost of the screen's ETF universe from our own daily bars (Abdi-Ranaldo 2017, Corwin-Schultz
# 2012), checked against the issuers' published 30-day median spreads, plus IBKR tiered fees.
"""Measured one-way trading cost per ETF and year, for the owner's decision on the screen's 5 bp.

Universe: every ETF of the verified lake (``config/universe/etf_lake.yaml``, 114 tickers),
years 2006 to 2025 (2025 = January to September; the research clock is 2025-09-30).
Daily bars are the lake's raw (unadjusted) yfinance OHLC, so a cent is a cent.

Per ETF-year, from the bars alone:

* ``ar_bp`` — Abdi & Ranaldo (2017): s^2 = 4 E[(c_t - eta_t)(c_t - eta_{t+1})], c the log
  close, eta the log mid-range (high + low) / 2. Monthly estimates with a negative mean set to
  zero, averaged over the year (the paper's convention); ``ar_pooled_bp`` pools the year's
  days without truncation, with its Newey-West standard error of s^2.
* ``cs_bp`` — Corwin & Schultz (2012), two-day estimator with the overnight adjustment,
  negatives set to zero, monthly means averaged over the year.
* ``tick_bp`` — one cent over the year's mean close: the narrowest quoted spread possible.
* ``spread_bp`` — the spread used for the cost: an ETF with a published value keeps its own
  level (``anchor`` = published / its 2025 model value) and takes the model's change across
  years; an ETF without one takes the model level (which under-reads the widest spreads).
* ``model_spread_bp`` — the spread the published values imply: log(published) regressed
  on log tick, log median dollar volume and log daily volatility across the ETFs with a
  published value (inputs from the 2025 bars), applied to every ETF-year, never below one
  tick. The published values are 2026-12 snapshots (``issuer_spreads_20261207.csv``); the
  history is this model, not a measurement.

Placebo: the two estimators on simulated days with no spread at all (a one-minute random
walk at the ETF's daily volatility) and with a 1 bp spread, to show what they read when the
true cost is 0 or 1 bp.

One-way cost = half the spread + IBKR Pro tiered fees (``backtests/costs/ibkr.py``
``COST_MODELS["ibkr_tiered"]``) on one order of ``ORDER_USD`` at the year's mean price.

    python alpha_research/research/themes/event-flows/g70_costs/costs_g70.py

writes ``etf_year_costs.csv`` and ``costs_g70.json`` beside this file.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
START, END = "2005-12-01", "2025-09-30"
YEARS = list(range(2006, 2026))
ORDER_USD = 25_000.0  # design capital 100k over the four ETFs of IDEA-074's book
ORDER_SENSITIVITY = (5_000.0, 25_000.0, 100_000.0)
PUBLISHED = HERE / "issuer_spreads_20261207.csv"
MIN_DAYS = 100  # an ETF-year needs this many valid day pairs
THRESHOLDS = (1.0, 2.0, 5.0)  # one-way bp

ASSET_CLASS = {
    **{t: "cash" for t in ("BIL", "SGOV")},
    **{t: "rates" for t in ("SHY", "IEI", "IEF", "TLT", "ZROZ", "TIP", "AGG", "MBB")},
    **{
        t: "credit"
        for t in ("LQD", "HYG", "EMB", "EMLC", "MUB", "FLOT", "BKLN", "CWB", "PFF")
    },
    **{
        t: "commodity"
        for t in (
            "GLD", "IAU", "SLV", "PPLT", "PALL", "DBO", "USO", "USL", "BNO", "UNG",
            "CPER", "DBA", "CORN", "SOYB", "WEAT", "GSG",
        )  # fmt: skip
    },
}


def asset_class(t: str) -> str:
    return ASSET_CLASS.get(t, "equity")


def load_bars() -> pd.DataFrame:
    from alpha_research.quant_data.lake import scan

    df = scan(kind="bars", universe="etf_us", provider="yfinance", start=START, end=END)
    return df.sort_values(["symbol", "date"]).reset_index(drop=True)


def corwin_schultz(H, L, C) -> np.ndarray:
    """Two-day Corwin-Schultz spread for each pair (t, t+1), overnight-adjusted (raw, may be < 0)."""
    H1, L1 = H[1:].copy(), L[1:].copy()
    up = L1 > C[:-1]
    H1[up] -= L1[up] - C[:-1][up]
    L1[up] = C[:-1][up]
    dn = H1 < C[:-1]
    L1[dn] += C[:-1][dn] - H1[dn]
    H1[dn] = C[:-1][dn]
    beta = np.log(H[:-1] / L[:-1]) ** 2 + np.log(H1 / L1) ** 2
    gamma = np.log(np.maximum(H[:-1], H1) / np.minimum(L[:-1], L1)) ** 2
    k = 3 - 2 * np.sqrt(2)
    alpha = (np.sqrt(2 * beta) - np.sqrt(beta)) / k - np.sqrt(gamma / k)
    return 2 * (np.exp(alpha) - 1) / (1 + np.exp(alpha))


def abdi_ranaldo_products(H, L, C) -> np.ndarray:
    """4 (c_t - eta_t)(c_t - eta_{t+1}) for each pair (t, t+1); its mean is s^2."""
    c = np.log(C)
    eta = (np.log(H) + np.log(L)) / 2
    return 4 * (c[:-1] - eta[:-1]) * (c[:-1] - eta[1:])


def nw_se(x: np.ndarray, lags: int = 1) -> float:
    x = x - x.mean()
    n = len(x)
    v = (x @ x) / n
    for k in range(1, lags + 1):
        v += 2 * (1 - k / (lags + 1)) * (x[k:] @ x[:-k]) / n
    return float(np.sqrt(max(v, 0) / n))


def pair_frame(g: pd.DataFrame) -> pd.DataFrame:
    """One row per valid day pair (t, t+1) of one ETF."""
    H, L, C = (g[k].to_numpy(float) for k in ("high", "low", "close"))
    raw = g["close"].pct_change().to_numpy()
    # an ex-date or split on t+1 moves the raw price by the distribution: drop the pair
    event = np.abs(g["ret_total"].to_numpy() - raw) > 1e-6
    flat = (H == L) | (g["volume"].to_numpy() <= 0)
    ok = ~(flat[:-1] | flat[1:] | event[1:])
    d = pd.DataFrame(
        {
            "date": g["date"].to_numpy()[:-1],
            "ar": abdi_ranaldo_products(H, L, C),
            "cs": corwin_schultz(H, L, C),
            "close": C[:-1],
            "dollar_volume": (g["close"] * g["volume"]).to_numpy()[:-1],
            "logret": np.r_[np.nan, np.diff(np.log(C))][:-1],
        }
    )
    d = d[ok]
    d["year"] = pd.to_datetime(d["date"]).dt.year
    d["month"] = pd.to_datetime(d["date"]).dt.to_period("M")
    return d


def etf_year_table(bars: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for sym, g in bars.groupby("symbol"):
        d = pair_frame(g.reset_index(drop=True))
        for y, gy in d.groupby("year"):
            if y not in YEARS or len(gy) < MIN_DAYS:
                continue
            m_ar = gy.groupby("month")["ar"].mean()
            m_cs = gy.groupby("month")["cs"].apply(lambda x: x.clip(lower=0).mean())
            s2 = gy["ar"].mean()
            rows.append(
                {
                    "ticker": sym,
                    "asset_class": asset_class(sym),
                    "year": int(y),
                    "n_days": int(len(gy)),
                    "price": float(gy["close"].mean()),
                    "dollar_volume_median": float(gy["dollar_volume"].median()),
                    "vol_bp": float(gy["logret"].std() * 1e4),
                    "ar_bp": float(np.sqrt(m_ar.clip(lower=0)).mean() * 1e4),
                    "ar_pooled_bp": float(np.sign(s2) * np.sqrt(abs(s2)) * 1e4),
                    "ar_pooled_s2_t": float(s2 / nw_se(gy["ar"].to_numpy())),
                    "cs_bp": float(m_cs.mean() * 1e4),
                    "tick_bp": float(0.01 / gy["close"].mean() * 1e4),
                }
            )
    return pd.DataFrame(rows)


def published() -> pd.DataFrame:
    p = pd.read_csv(PUBLISHED)
    p = p[p["status"] == "ok"].copy()
    p["published_bp"] = p["median_spread_pct"] * 100
    return p.set_index("ticker")[["issuer", "published_bp", "as_of", "closing_price"]]


def _design(t: pd.DataFrame) -> np.ndarray:
    return np.column_stack(
        [
            np.ones(len(t)),
            np.log(t["tick_bp"]),
            np.log(t["dollar_volume_median"]),
            np.log(t["vol_bp"]),
        ]
    )


def fit_model(table: pd.DataFrame, pub: pd.DataFrame) -> Dict[str, Any]:
    """log(published spread) on the 2025 bars' tick, dollar volume and volatility.

    A published 0.00% (rounded) is read as 0.25 bp, the middle of [0, 0.5)."""
    x = table[table["year"] == 2025].set_index("ticker").join(pub, how="inner")
    y = np.log(x["published_bp"].clip(lower=0.25)).to_numpy()
    X = _design(x)
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    fit = X @ b
    loo = []
    for i in range(len(x)):
        m = np.ones(len(x), bool)
        m[i] = False
        bi, *_ = np.linalg.lstsq(X[m], y[m], rcond=None)
        loo.append(float(X[i] @ bi))
    loo_bp = np.maximum(np.exp(np.array(loo)), x["tick_bp"].to_numpy())
    err = loo_bp - x["published_bp"].to_numpy()
    return {
        "coef": dict(
            zip(["const", "log_tick", "log_dollar_volume", "log_vol"], b.round(4))
        ),
        "n": int(len(x)),
        "r2_log": round(
            float(1 - ((y - fit) ** 2).sum() / ((y - y.mean()) ** 2).sum()), 3
        ),
        "loo_median_abs_err_bp": round(float(np.median(np.abs(err))), 2),
        "loo_share_within_1bp": round(float(np.mean(np.abs(err) <= 1.0)), 3),
        "loo_median_err_bp": round(float(np.median(err)), 2),
        "_b": b,
        "_loo": pd.Series(loo_bp, index=x.index),
    }


def validation(
    table: pd.DataFrame, pub: pd.DataFrame, loo: pd.Series
) -> Dict[str, Any]:
    """Each estimator's 2025 value against the published 2026-12 spread, ETF by ETF."""
    x = table[table["year"] == 2025].drop(columns=["published_bp"], errors="ignore")
    x = x.set_index("ticker").join(pub, how="inner")
    x["model_loo_bp"] = loo
    ref = x["published_bp"].clip(lower=0.25)
    out: Dict[str, Any] = {
        "n": int(len(x)),
        "published_median_bp": float(x["published_bp"].median()),
    }
    for col in ("ar_bp", "ar_pooled_bp", "cs_bp", "tick_bp", "model_loo_bp"):
        ratio = x[col] / ref
        out[col] = {
            "median_estimate_bp": round(float(x[col].median()), 2),
            "median_ratio_to_published": round(float(ratio.median()), 2),
            "spearman": round(
                float(stats.spearmanr(x[col], x["published_bp"]).correlation), 2
            ),
        }
    by_class = {}
    for cls, g in x.groupby("asset_class"):
        by_class[cls] = {
            "n": int(len(g)),
            "published_median_bp": float(g["published_bp"].median()),
            "ar_median_bp": round(float(g["ar_bp"].median()), 1),
            "cs_median_bp": round(float(g["cs_bp"].median()), 1),
            "model_loo_median_bp": round(float(g["model_loo_bp"].median()), 2),
            "vol_median_bp": round(float(g["vol_bp"].median()), 1),
        }
    out["by_asset_class"] = by_class
    # where the OHLC estimators are biased: their excess over published, against volatility
    excess = np.log(x["ar_bp"].clip(lower=0.1) / ref)
    out["ar_bias_vs_vol_spearman"] = round(
        float(stats.spearmanr(excess, x["vol_bp"]).correlation), 2
    )
    out["ar_over_vol_median"] = round(float((x["ar_bp"] / x["vol_bp"]).median()), 2)
    near = x[x["published_bp"] <= 1.0]
    out["published_at_most_1bp"] = {
        "n": int(len(near)),
        "ar_median_bp": round(float(near["ar_bp"].median()), 1),
        "cs_median_bp": round(float(near["cs_bp"].median()), 1),
        "ar_min_bp": round(float(near["ar_bp"].min()), 2),
        "ar_within_2bp": int((near["ar_bp"] <= 2.0).sum()),
    }
    x[
        [
            "asset_class",
            "published_bp",
            "vol_bp",
            "tick_bp",
            "ar_bp",
            "cs_bp",
            "model_loo_bp",
        ]
    ].round(3).to_csv(HERE / "validation_2025.csv")
    return out


def placebo(n_years: int = 60, seed: int = 7) -> Dict[str, Any]:
    """The estimators on simulated days: a one-minute random walk (390 steps a day) at a given
    daily volatility, traded at mid +/- half the spread, with no other friction.

    Each trade prints at the ask or the bid with equal chance, so high and low carry the
    half-spread and the close sits on one side: the setting both estimators assume."""
    rng = np.random.default_rng(seed)
    out: Dict[str, Any] = {}
    for vol_bp in (10, 25, 50, 100, 150):
        for spread_bp in (0.0, 1.0, 5.0):
            ar_y, cs_y = [], []
            for _ in range(n_years):
                n_days, steps = 252, 390
                z = (
                    rng.standard_normal((n_days, steps))
                    * (vol_bp / 1e4)
                    / np.sqrt(steps)
                )
                mid = np.log(100.0) + np.cumsum(z.ravel()).reshape(n_days, steps)
                side = rng.choice([-1.0, 1.0], size=(n_days, steps))
                px = np.exp(mid + side * spread_bp / 2e4)
                H, L, C = px.max(axis=1), px.min(axis=1), px[:, -1]
                prod = abdi_ranaldo_products(H, L, C)
                months = np.arange(n_days - 1) // 21
                m = pd.Series(prod).groupby(months).mean()
                ar_y.append(float(np.sqrt(m.clip(lower=0)).mean() * 1e4))
                cs = (
                    pd.Series(corwin_schultz(H, L, C))
                    .clip(lower=0)
                    .groupby(months)
                    .mean()
                )
                cs_y.append(float(cs.mean() * 1e4))
            out[f"vol_{vol_bp}bp_spread_{spread_bp:g}bp"] = {
                "ar_mean_bp": round(float(np.mean(ar_y)), 2),
                "ar_sd_bp": round(float(np.std(ar_y)), 2),
                "cs_mean_bp": round(float(np.mean(cs_y)), 2),
                "cs_sd_bp": round(float(np.std(cs_y)), 2),
            }
    return out


def commission_bp(price: np.ndarray, order_usd: float) -> np.ndarray:
    """IBKR Pro tiered fees on one order of ``order_usd``, in bp of the order (one way)."""
    from alpha_research.backtests.costs.ibkr import COST_MODELS

    c = COST_MODELS["ibkr_tiered"]
    shares = np.floor(order_usd / price)
    broker = np.minimum(
        np.maximum(shares * c["per_share"], c["min_per_order"]),
        order_usd * c["max_pct"],
    )
    fee = broker + shares * c["pass_through_per_share"]
    return fee / order_usd * 1e4 + c["regulatory_bps"]


def shares_under(table: pd.DataFrame, col: str) -> Dict[str, Any]:
    out = {}
    for y, g in table.groupby("year"):
        out[str(y)] = {"n": int(len(g))} | {
            f"under_{t:g}bp": round(float((g[col] < t).mean()), 3) for t in THRESHOLDS
        }
    return out


def main() -> int:
    bars = load_bars()
    table = etf_year_table(bars)
    pub = published()
    model = fit_model(table, pub)
    b = model.pop("_b")
    loo = model.pop("_loo")
    table["model_spread_bp"] = np.maximum(np.exp(_design(table) @ b), table["tick_bp"])
    table = table.join(pub["published_bp"], on="ticker")
    # Anchor: an ETF with a published spread keeps its own level (published / its 2025 model
    # value); the model gives only the change across years. No published value: model level.
    m25 = table[table["year"] == 2025].set_index("ticker")["model_spread_bp"]
    anchor = (table["published_bp"].clip(lower=0.25) / table["ticker"].map(m25)).fillna(
        1.0
    )
    table["anchor"] = anchor
    table["spread_bp"] = np.maximum(table["model_spread_bp"] * anchor, table["tick_bp"])
    table["commission_bp"] = commission_bp(table["price"].to_numpy(), ORDER_USD)
    table["cost_bp"] = table["spread_bp"] / 2 + table["commission_bp"]
    table["cost_ar_bp"] = table["ar_bp"] / 2 + table["commission_bp"]
    table["cost_cs_bp"] = table["cs_bp"] / 2 + table["commission_bp"]
    table.round(4).to_csv(HERE / "etf_year_costs.csv", index=False)

    last = table[table["year"] == 2025]
    sens = {
        f"{o:,.0f}": round(
            float(np.median(commission_bp(last["price"].to_numpy(), o))), 3
        )
        for o in ORDER_SENSITIVITY
    }
    idea074 = {
        t: {
            "cost_bp_mean_2007_2025": round(float(g["cost_bp"].mean()), 3),
            "cost_bp_max_year": round(float(g["cost_bp"].max()), 3),
            "max_year": int(g.loc[g["cost_bp"].idxmax(), "year"]),
            "cost_bp_2008": round(float(g.loc[g["year"] == 2008, "cost_bp"].iloc[0]), 3)
            if (g["year"] == 2008).any()
            else None,
            "cost_bp_2025": round(
                float(g.loc[g["year"] == 2025, "cost_bp"].iloc[0]), 3
            ),
            "published_bp": None
            if pd.isna(g["published_bp"].iloc[0])
            else float(g["published_bp"].iloc[0]),
        }
        for t, g in table[
            table["ticker"].isin(["IEI", "IEF", "TLT", "TIP", "SHY"])
            & (table["year"] >= 2007)
        ].groupby("ticker")
    }
    out = {
        "what": "G70: measured one-way trading cost per ETF and year (lake ETFs, 2006-2025-09)",
        "universe": {
            "tickers": int(table["ticker"].nunique()),
            "etf_years": int(len(table)),
        },
        "order_usd": ORDER_USD,
        "commission_median_bp_2025_by_order_usd": sens,
        "spread_model": model,
        "validation_2025_vs_published": validation(table, pub, loo),
        "placebo": placebo(),
        "shares_under_one_way": {
            "cost_bp (anchored spread / 2 + fees)": shares_under(table, "cost_bp"),
            "cost_ar_bp (Abdi-Ranaldo / 2 + fees)": shares_under(table, "cost_ar_bp"),
            "cost_cs_bp (Corwin-Schultz / 2 + fees)": shares_under(table, "cost_cs_bp"),
        },
        "median_cost_bp_by_year": {
            str(y): {
                "anchored": round(float(g["cost_bp"].median()), 2),
                "ar": round(float(g["cost_ar_bp"].median()), 2),
                "cs": round(float(g["cost_cs_bp"].median()), 2),
            }
            for y, g in table.groupby("year")
        },
        "median_cost_bp_2025_by_class": {
            c: round(float(g["cost_bp"].median()), 2)
            for c, g in last.groupby("asset_class")
        },
        "idea074_etfs": idea074,
    }
    (HERE / "costs_g70.json").write_text(
        json.dumps(out, indent=1, default=float) + "\n"
    )
    print(
        json.dumps(
            {
                k: out[k]
                for k in (
                    "universe",
                    "spread_model",
                    "commission_median_bp_2025_by_order_usd",
                )
            },
            indent=1,
            default=float,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
