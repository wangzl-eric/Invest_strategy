# 2026-12-13: written AFTER the first data run (post hoc), by researcher ml-lit-basis, goal IDEA-091.
"""Why one false copper price halves the whole core, and whether the same thing deepens a real cut. Post hoc.

    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_won_back_falls/estimator.py   # data/clean/estimator.{csv,json}

The allocator estimates the covariance of the 18 funds with Ledoit-Wolf shrinkage to a scaled identity: every fund's variance
is pulled toward the average variance of all 18, and harder when the sample looks noisy. One wild day in one fund lifts the
average and the pull at once, so a short Treasury fund suddenly looks as risky as copper. Three estimates are compared at
every rebalance, for the weights the allocator chose (before scaling and before the 25% cap, which is then applied to
each), so only the size of the book moves:

* ``shrunk``: the allocator's own;
* ``plain``: the sample covariance;
* ``own``: each fund keeps its own variance and only the correlations are shrunk.

Sizes and volatilities only, all months, no return. It settles nothing about IDEA-091.
"""

from __future__ import annotations

import json
from typing import Any, Dict

import numpy as np
import pandas as pd
from clean_prices import CLEAN, frames, load_checks, traded_only

KINDS = ("shrunk", "plain", "own")


def estimates(x: np.ndarray) -> Dict[str, Any]:
    from sklearn.covariance import ledoit_wolf

    plain = np.cov(x.T, bias=True)
    shrunk, pull = ledoit_wolf(x)
    sd = x.std(axis=0)
    corr, _ = ledoit_wolf((x - x.mean(axis=0)) / sd)
    d = np.sqrt(np.diag(corr))
    return {
        "shrunk": shrunk * 252,
        "plain": plain * 252,
        "own": corr / np.outer(d, d) * np.outer(sd, sd) * 252,
        "pull": float(pull),
    }


def before_the_cap(m: Any, core: Any, t: pd.Timestamp) -> pd.Series | None:
    """The allocator's weights at one rebalance, unscaled and uncapped."""
    cap, m.MAX_WEIGHT = m.MAX_WEIGHT, np.inf
    try:
        w = core.weigh(t)
    finally:
        m.MAX_WEIGHT = cap
    return None if w is None else w["weights"] / w["k"]


def by_rebalance(m: Any, ret: pd.DataFrame) -> pd.DataFrame:
    core, rows = m.Core(ret), {}
    for t in core.rebal:
        net = before_the_cap(m, core, t)
        if net is None:
            continue
        live = net.index[net.abs() > 0]
        est = estimates(core.window(core.fund_ret, t, None)[live].dropna().to_numpy())
        n = net[live].to_numpy()
        after = core.fund_ret.loc[core.fund_ret.index > t, live].fillna(0.0) @ n
        i = live.get_loc("SHY")
        row = {"pull": est["pull"]}
        for k in KINDS:
            vol = float(np.sqrt(n @ est[k] @ n))
            row[f"vol_{k}"] = vol
            row[f"shy_{k}"] = float(np.sqrt(est[k][i, i]))
            scale = min(m.TARGET / vol, m.GROSS_MAX / np.abs(n).sum())
            row[f"size_{k}"] = float(
                np.abs(np.clip(n * scale, -m.MAX_WEIGHT, m.MAX_WEIGHT)).sum()
            )
        for h, (a, b) in {"quarter": (0, 63), "rest": (63, 252)}.items():
            row[f"real_{h}"] = (
                float(after.iloc[a:b].std() * np.sqrt(252))
                if len(after) >= b
                else np.nan
            )
        rows[t] = row
    return pd.DataFrame(rows).T


def sleeve_shares(m: Any, ret: pd.DataFrame) -> pd.DataFrame:
    """Share of the book's risk each sleeve carries when measured with the plain covariance; the allocator aims at 20%."""
    from alpha_research.portfolio.allocator import (
        cap_budgets,
        erc_weights,
        ledoit_wolf,
        risk_contributions,
    )

    core, rows = m.Core(ret), {}
    for t in core.rebal:
        hist = core.window(core.sleeve_ret, t, None).dropna()
        if len(hist) < m.LEAST or any(
            u.loc[t].isna().all() for u in core.units.values()
        ):
            continue
        x = erc_weights(
            ledoit_wolf(hist.to_numpy()),
            cap_budgets(np.ones(len(m.SLEEVES)), m.MAX_RISK),
        )
        rows[t] = risk_contributions(x, np.cov(hist.to_numpy().T, bias=True))
    return pd.DataFrame(rows, index=list(m.SLEEVES)).T


def errors(d: pd.DataFrame) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for h in ("quarter", "rest"):
        real = d[f"real_{h}"].dropna()
        e = {k: np.log(d.loc[real.index, f"vol_{k}"] / real) for k in KINDS}
        out[h] = {
            k: {
                "months": int(len(real)),
                "mean_log_ratio": round(float(e[k].mean()), 3),
                "mean_error": round(float(e[k].abs().mean()), 3),
                "closer_than_shrunk": round(
                    float((e[k].abs() < e["shrunk"].abs()).mean()), 2
                ),
            }
            for k in KINDS
        }
    return out


def realised(d: pd.DataFrame) -> Dict[str, Any]:
    """The core's realised volatility if every month were sized by the other estimates. Volatility only: the saved daily
    returns of the core (``baseline.py``) times the ratio of the two sizes, so the mix of funds stays the allocator's.
    """
    daily = pd.read_csv(CLEAN / "baseline.csv", index_col=0, parse_dates=True)
    x = daily["core"] - daily["cash"]
    out: Dict[str, Any] = {}
    for k in KINDS:
        ratio = (d[f"size_{k}"] / d["size_shrunk"]).astype(float)
        r = (x * ratio.reindex(x.index, method="ffill").shift(1)).dropna()
        quarter = r.rolling(63).std()
        out[k] = {
            "all_days": round(float(r.std() * np.sqrt(252)), 4),
            "median_quarter": round(float(quarter.median() * np.sqrt(252)), 4),
        }
    return out


def main() -> None:
    m = load_checks()
    panel, _, _ = frames(m)
    calendar = panel["ret"]["SPY"].dropna().index
    sets = {
        "recorded": panel["ret"].reindex(calendar),
        "clean": traded_only(panel["ret"], panel["volume"])[0].reindex(calendar),
    }
    tables = {k: by_rebalance(m, r) for k, r in sets.items()}
    frame = pd.concat(tables, axis=1)
    frame.columns = [f"{a}_{b}" for a, b in frame.columns]
    frame.round(5).to_csv(CLEAN / "estimator.csv", index_label="rebalance")

    def at(which: str, day: str) -> Dict[str, float]:
        x = tables[which].loc[pd.Timestamp(day)]
        keep = ["pull"] + [f"{a}_{k}" for k in KINDS for a in ("size", "shy")]
        return {k: round(float(x[k]), 4) for k in keep}

    size = {k: t["size_shrunk"].astype(float) for k, t in tables.items()}
    saved = pd.read_csv(CLEAN / "size.csv", index_col=0, parse_dates=True)
    if (size["clean"] - saved["invested_usual"]).abs().max() > 1e-5:
        raise RuntimeError("the size rebuilt here is not the core's")
    gap = size["recorded"] / size["clean"] - 1
    hit = gap[gap < -0.05]
    share = sleeve_shares(m, sets["clean"])
    before = m.Core(sets["clean"]).weigh(pd.Timestamp("2014-11-28"))["weights"]
    out = {
        "false_price_day": "2014-12-04",
        "weight_of_CPER_before_it": round(float(before["CPER"]), 4),
        "2014-12-31": {k: at(k, "2014-12-31") for k in sets},
        "2020-02-28": at("clean", "2020-02-28"),
        "2020-03-31": at("clean", "2020-03-31"),
        "rebalances_smaller_by_over_5pct": [
            int(len(hit)),
            str(hit.index[0].date()),
            str(hit.index[-1].date()),
        ],
        "average_size_lost_in_them": round(float(-gap[hit.index].mean()), 3),
        "pull_quantiles": {
            str(q): round(float(tables["clean"]["pull"].quantile(q)), 3)
            for q in (0.05, 0.5, 0.95, 1.0)
        },
        "mean_size": {
            k: round(float(tables["clean"][f"size_{k}"].mean()), 3) for k in KINDS
        },
        "errors_all_months": errors(tables["clean"]),
        "realised_volatility_if_sized_by": realised(tables["clean"]),
        "risk_share_by_the_plain_covariance": {
            "aim": 0.2,
            "mean": {k: round(float(v), 3) for k, v in share.mean().items()},
            "2020-03-31": {
                k: round(float(v), 3)
                for k, v in share.loc[pd.Timestamp("2020-03-31")].items()
            },
        },
    }
    (CLEAN / "estimator.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
