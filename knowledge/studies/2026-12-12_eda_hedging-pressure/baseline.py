"""Baselines IDEA-061 would be judged against (DX113), not the idea's own return curve.

The idea's own curve comes with its recorded test, and none is planned: the lead kept the card as a conditioner
(2026-12-12 01:10 SGT). The reason in force is in eda.md section 8. The pass chances the decision first quoted (0.059 and
0.125 against a 0.20 line) are history since 2026-12-21 (DX165). No score enters here.

- ``basket``: the 20 CME commodity roots held equal-weight, re-weighted every session over the roots that have a
  held-contract return that day, collateral earning the 3-month T-bill. It stands in for the base book's commodity
  sleeve, which has no recorded run yet.
- ``sixty_forty``: SPY/IEF 60/40, rebalanced at each month-end (the base book's benchmark, DX107).

Exploratory data only (to 2025-09-30). Train 2010-06 to 2021-12, validation 2022-01 to 2025-09.

    python knowledge/studies/2026-12-12_eda_hedging-pressure/baseline.py   # writes baseline.json + the figure
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.eda.data import load_etf_panel, load_fred

HERE = Path(__file__).resolve().parent
START = pd.Timestamp("2010-06-08")
TRAIN_END = pd.Timestamp("2021-12-31")
CUTOFF = pd.Timestamp("2025-09-30")
W_EQ, W_BD = 0.6, 0.4
PERIODS = {
    "full": (START, CUTOFF),
    "train": (START, TRAIN_END),
    "validation": (TRAIN_END, CUTOFF),
}


def _card_checks():
    spec = importlib.util.spec_from_file_location("card_checks", HERE / "checks.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sixty_forty(ret: pd.DataFrame) -> pd.Series:
    """60/40 SPY/IEF, rebalanced to target at each month-end, weights drift inside the month."""
    r = ret[["SPY", "IEF"]].dropna()
    out = []
    for _, g in r.groupby(r.index.to_period("M")):
        grow = (1 + g).cumprod()
        v = W_EQ * grow["SPY"] + W_BD * grow["IEF"]
        out.append(v / v.shift(1).fillna(1.0) - 1)
    return pd.concat(out)


def legs(r: pd.Series, n: int = 3) -> list:
    """The n deepest peak-to-trough legs of the compounded series: peak, trough, recovery and depth."""
    tr = (1 + r).cumprod()
    dd = tr / tr.cummax() - 1
    rows = []
    for _, d in dd.groupby((dd >= 0).cumsum()):
        if d.min() >= 0:
            continue
        trough = d.idxmin()
        back = dd.loc[trough:]
        back = back[back >= 0]
        rows.append(
            {
                "peak": str(d.index[0].date()),
                "trough": str(trough.date()),
                "recovered": str(back.index[0].date()) if len(back) else None,
                "depth": round(float(d.min()), 4),
            }
        )
    return sorted(rows, key=lambda x: x["depth"])[:n]


def _month(r: pd.Series) -> pd.Series:
    """Calendar-month returns: the futures sessions carry Sunday dates, so daily dates do not line up with the ETFs."""
    return (1 + r).groupby(r.index.to_period("M")).prod() - 1


def stats(r: pd.Series, cash: pd.Series) -> dict:
    """Total-return statistics; the Sharpe ratio is against cash (DX93)."""
    r = r.dropna()
    ex = r - cash.reindex(r.index).fillna(0.0)
    tr = (1 + r).cumprod()
    years = (r.index[-1] - r.index[0]).days / 365.25
    per_year = (
        len(r) / years
    )  # the futures calendar has about 267 sessions a year, the ETFs 252
    cagr = float(tr.iloc[-1] ** (1 / years) - 1)
    mdd = float((tr / tr.cummax() - 1).min())
    return {
        "start": str(r.index[0].date()),
        "end": str(r.index[-1].date()),
        "sessions": int(len(r)),
        "cagr": round(cagr, 4),
        "vol": round(float(r.std() * np.sqrt(per_year)), 4),
        "sharpe_vs_cash": round(float(ex.mean() / ex.std() * np.sqrt(per_year)), 3),
        "max_drawdown": round(mdd, 4),
        "calmar": round(cagr / abs(mdd), 3),
        "worst_legs": legs(r),
    }


def build() -> dict:
    checks = _card_checks()
    ctx = checks.build_context()
    panel = load_etf_panel(["SPY", "IEF"], clock=str(CUTOFF.date()))
    fred = load_fred(["DTB3"], clock=str(CUTOFF.date()))
    fut = ctx.ret.loc[START:CUTOFF, list(checks.ROOTS)]
    cash_f = (fred["DTB3"].reindex(fut.index, method="ffill") / 100 / 252).fillna(0.0)
    basket = (
        fut.fillna(0.0).mean(axis=1) + cash_f
    )  # fixed 1/20; no return that session = unchanged
    etf = panel["ret"].loc[START:CUTOFF]
    sf = sixty_forty(etf)
    cash_e = (fred["DTB3"].reindex(sf.index, method="ffill") / 100 / 252).fillna(0.0)
    cash = pd.concat([cash_f, cash_e]).groupby(level=0).last()
    series = {"basket": basket, "sixty_forty": sf}
    out = {
        "note": "baselines only (DX113): the idea's own curve comes with its recorded test; none is planned",
        # history (DX165): a pass chance decides nothing; kept so that baseline.json rebuilds as recorded
        "power": {"screen_rule_set_3": 0.059, "conditional_test": 0.125, "line": 0.20},
        "roots_per_session": {
            "median": float(fut.notna().sum(axis=1).median()),
            "min": int(fut.notna().sum(axis=1).min()),
        },
        "corr_monthly": round(
            float(
                pd.concat({k: _month(v) for k, v in series.items()}, axis=1)
                .dropna()
                .corr()
                .iloc[0, 1]
            ),
            3,
        ),
        "futures_sessions_by_weekday": {
            str(k): int(v)
            for k, v in pd.Series(fut.index.dayofweek)
            .value_counts()
            .sort_index()
            .items()
        },
        "stats": {},
    }
    for name, r in series.items():
        out["stats"][name] = {}
        for p, (a, b) in PERIODS.items():
            w = r[(r.index > a) & (r.index <= b)] if p == "validation" else r.loc[a:b]
            out["stats"][name][p] = stats(w, cash)
    _figure(series)
    return out


def _figure(series: dict) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    style = {
        "basket": ("#1B2A6B", "20 commodity roots, equal weight"),
        "sixty_forty": ("#C77C02", "60/40 SPY/IEF"),
    }
    fig, ax = plt.subplots(
        2, 1, figsize=(11, 7), sharex=True, gridspec_kw={"height_ratios": [2, 1]}
    )
    for name, r in series.items():
        tr = (1 + r.dropna()).cumprod()
        color, label = style[name]
        ax[0].plot(tr.index, tr, color=color, lw=1.4, label=label)
        ax[1].plot(tr.index, tr / tr.cummax() - 1, color=color, lw=1.0)
    for a in ax:
        a.axvspan(TRAIN_END, CUTOFF, color="#EEEEEE", zorder=0)
    ax[0].set_yscale("log")
    ax[0].set_ylabel("growth of 1 (log)")
    ax[0].set_title(
        "Baselines IDEA-061 would be judged against (not the idea's curve; that comes only with a recorded test)",
        fontsize=10,
    )
    ax[0].legend(loc="upper left", fontsize=9)
    ax[0].text(TRAIN_END, ax[0].get_ylim()[1], " validation", va="top", fontsize=8)
    ax[1].set_ylabel("drawdown")
    fig.tight_layout()
    fig.savefig(
        HERE / "eda_assets" / "baseline_curve.png", dpi=110, bbox_inches="tight"
    )
    plt.close(fig)


if __name__ == "__main__":
    res = build()
    (HERE / "baseline.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps({k: v for k, v in res.items() if k != "stats"}, indent=2))
    for name, ps in res["stats"].items():
        for p, s in ps.items():
            print(name, p, {k: v for k, v in s.items() if k != "worst_legs"})
        print(name, "worst legs (full):", res["stats"][name]["full"]["worst_legs"])
