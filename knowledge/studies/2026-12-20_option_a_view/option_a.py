# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G186). Rules: plan.md, committed first.
"""The formula chance (option A, DX161) of every card with a written prior, and of G127's frozen design.

Reads cards.json and the p-values of the trial ledger (read-only). No price, no return, no simulation, no resampling.
Run: PYTHONPATH=. python <this folder>/option_a.py <path of ibkr_analytics.db>
The ledger p-values used are saved in results/family_p.json, so that a later run needs no database: leave the path out.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import brentq

from alpha_research.backtests.stats.multiple_testing import fdr_correction

HERE = Path(__file__).resolve().parent
DATA = json.loads((HERE / "cards.json").read_text())
K = DATA["constants"]
PLAIN_P = 0.05
PLAIN = float(stats.norm.isf(PLAIN_P))
G127 = HERE.parents[2] / "alpha_research/research/strategies/base_book_1970_1992"
DAY = 0.08 / np.sqrt(252)  # the event cards' looks scale returns to 8% a year


def family_p(db: Path | None) -> dict:
    """Latest p-value per spec of each card's family, as the ledger stood at the row named in cards.json."""
    saved = HERE / "results/family_p.json"
    if db is None:
        return json.loads(saved.read_text())
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    out = {}
    for c in DATA["cards"]:
        if c.get("family"):
            rows = con.execute(
                "select spec_hash, p_value from signal_ledger where family=? and id<=? order by id",
                (c["family"], c["ledger_to"]),
            ).fetchall()
            out[c["id"]] = sorted(dict(rows).values())
    saved.write_text(json.dumps(out, indent=1) + "\n")
    return out


def own_bar(others: list, n_trials: int) -> float:
    """The largest raw p that still has an adjusted p of at most 0.067 in its family, as a z-value."""
    pad = [1.0] * max(0, n_trials - len(others) - 1)

    def adjusted(p: float) -> float:
        return float(fdr_correction(np.array([p, *others, *pad]))[1][0])

    lo, hi = 0.0, K["adjusted_p_max"]
    if adjusted(hi) <= K["adjusted_p_max"]:
        return float(stats.norm.isf(hi))
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if adjusted(mid) <= K["adjusted_p_max"] else (lo, mid)
    return float(stats.norm.isf(lo))


def standard_error(s: dict) -> float:
    if "slope" in s:
        return s["slope"] / DAY / s["t"]
    if "pairs" in s:
        return float(np.median([ic / t for ic, t in s["pairs"]]))
    if "n_two" in s:
        return s["sd"] * np.sqrt(sum(1 / n for n in s["n_two"]))
    if "sd" in s:
        return s["sd"] / np.sqrt(s["n_test"])
    if "dates" in s:
        return s["average_sd"] / (s["score_sd_half"] * np.sqrt(s["dates"]))
    if "bets" in s:
        return 1 / np.sqrt(s["bets"] * s["n_test"])
    se = s["ic"] / s["t"] * np.sqrt(s.get("n_look", 1) / s.get("n_test", 1))
    return se * np.sqrt(s.get("bets_look", 1) / s.get("bets_test", 1))


def cost_in_t(cost: dict, expected: float) -> dict:
    """The cost in units of t: one number when the record gives it, otherwise the low and high end of the bracket."""
    if "ratio" in cost:
        out = {"low": expected * cost["ratio"][0] / cost["ratio"][1]}
        out["high"], out["how"] = out["low"], "recorded cost and gain"
        if "ratio_flat" in cost:
            out["flat"] = expected * cost["ratio_flat"][0] / cost["ratio_flat"][1]
        return out
    if "ratio_median" in cost:
        r = float(np.median([side * a / b for side, a, b in cost["ratio_median"]]))
        return {
            "low": expected * r,
            "high": expected * r,
            "how": "recorded cost and gain",
        }
    low_vol, high_vol = K["book_vol_bracket"]
    root = np.sqrt(cost["years"])
    if "cost_a_year" in cost:
        a, how = (cost["cost_a_year"],) * 2, "recorded cost a year"
        turnover = None
    else:
        if "rho" in cost:
            turnover = (12 * np.sqrt(2 * (1 - cost["rho"])),) * 2
            how = "turnover from the recorded rank correlation"
        else:
            turnover, how = cost["turnover"], "turnover not recorded"
        a = tuple(x * K["cost_bp"][cost["cost"]] / 1e4 for x in turnover)
    return {
        "low": a[0] / high_vol * root,
        "high": a[1] / low_vol * root,
        "cost_a_year": a,
        "turnover": turnover,
        "how": how,
    }


def chance(expected: float, bar: float, cost: float, ceiling: float = 1.0) -> float:
    return min(
        ceiling, float(stats.norm.cdf(expected - max(bar, K["z_after_costs"] + cost)))
    )


def side(low: float, high: float) -> str:
    if high < K["line"]:
        return "below"
    return "at_or_above" if low >= K["line"] else "cannot_say"


def noncentral(
    d: float, n: int, n_trials: int, p: float = K["adjusted_p_max"]
) -> float:
    crit = stats.t.isf(p / n_trials, n - 1)
    return float(stats.nct.sf(crit, n - 1, d * np.sqrt(n)))


def card(c: dict, p: dict) -> dict:
    out = {k: c[k] for k in ("id", "name", "effect", "old", "old_kind", "looks")}
    out["ran"] = c.get("ran", "")
    out["old_side"] = "at_or_above" if c["old"] >= K["line"] else "below"
    if "noncentral" in c:
        x = noncentral(**c["noncentral"])
        plain = noncentral(0.35, 27, 1, PLAIN_P)
        out.update(own=[x, x], plain_bar=[plain, plain], side=side(x, x))
        return out
    if "negative" in c:
        out.update(own=[0.0, 0.05], plain_bar=[0.0, 0.05], side="below")
        return out
    se = standard_error(c["se"])
    e = c["effect"] / se
    bar = own_bar(p.get(c["id"], []), c["n_trials"])
    cost = cost_in_t(c["cost"], e)
    ceiling = 1.0
    if c.get("baseline"):
        ceiling = float(
            stats.norm.cdf((c["effect"] - K["momentum_ic"]) / (np.sqrt(2) * se))
        )
        out["beats_momentum"] = ceiling
    out.update(
        se=se,
        se_rank=c["se"]["rank"],
        expected_t=e,
        own_bar=bar,
        cost=cost,
        significance_only={
            "own": float(stats.norm.cdf(e - bar)),
            "plain": float(stats.norm.cdf(e - PLAIN)),
        },
        own=[chance(e, bar, cost[x], ceiling) for x in ("high", "low")],
        plain_bar=[chance(e, PLAIN, cost[x], ceiling) for x in ("high", "low")],
    )
    for key in ("count", "independent"):  # plan change 4: other standard errors
        if key in c:
            e2 = c["effect"] * np.sqrt(c[key][0] * c[key][1])
            both = cost_in_t(c["cost"], e2)
            out[f"own_by_{key}"] = [
                chance(e2, bar, both[x], ceiling) for x in ("high", "low")
            ]
    if "flat" in cost:
        out["own_at_flat_5bp"] = chance(e, bar, cost["flat"], ceiling)
    out["side"] = side(*out["own"])
    out["side_plain"] = side(*out["plain_bar"])
    return out


def g127(rho: float, sharpe_line: float, share: float = 0.75) -> dict:
    """Algebra of the frozen book: exposures from its risk shares, then Sharpe, alpha t and their joint chance."""
    years, risk = 22.0, np.array([0.34, 0.26, 0.31, 0.09])
    basket_vol = 0.0523 / 0.43
    sharpe = share * np.array([0.38, 0.26, 0.43, 0.76])
    sharpe[2] -= 0.01 / basket_vol  # rolls cost about 1% a year on the basket's money
    corr = np.eye(4)
    corr[0, 1] = corr[1, 0] = rho

    def bond(s: float) -> float:
        return risk[0] / s / rho - s / rho if rho else 0.0

    # s (s + rho b) = 0.34 and b (b + rho s) = 0.26: solve for the stock exposure s
    s = brentq(
        lambda s: bond(s) * (bond(s) + rho * s) - risk[1],
        *(
            (0.45, np.sqrt(risk[0]) - 1e-9)
            if rho > 0
            else (np.sqrt(risk[0]) + 1e-9, 0.75)
        ),
    )
    x = np.array([s, bond(s), np.sqrt(risk[2]), np.sqrt(risk[3])])  # sums to variance 1
    assert abs(x @ corr @ x - 1) < 1e-9
    book = float(x @ sharpe)
    mix = np.array([0.149, 0.085, basket_vol, 0.0]) / 3
    base = np.array([mix, [0.149, 0, 0, 0]])
    beta = np.linalg.solve(base @ corr @ base.T, base @ corr @ x)
    left = x - beta @ base
    noise = float(np.sqrt(left @ corr @ left))
    alpha_t = float(left @ sharpe / noise * np.sqrt(years))
    mean = np.array([alpha_t, book * np.sqrt(years)])
    low = np.array([1.96, sharpe_line * np.sqrt(years)])
    both = float(
        stats.multivariate_normal([0, 0], [[1, noise], [noise, 1]]).cdf(mean - low)
    )
    return {
        "exposures": x.tolist(),
        "book_sharpe": book,
        "alpha_t": alpha_t,
        "noise_share": noise,
        "alpha_only": float(stats.norm.cdf(alpha_t - 1.96)),
        "sharpe_only": float(stats.norm.cdf(mean[1] - low[1])),
        "both": both,
    }


def main() -> None:
    p = family_p(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
    fake = json.loads((G127 / "chances.json").read_text())["share 0.75"]
    out = {
        "made": pd.Timestamp.now(tz="Asia/Singapore").isoformat(timespec="seconds"),
        "cards": [card(c, p) for c in DATA["cards"]],
        "g127": {
            f"{name}, {tier}": g127(rho, line)
            for name, rho in (("frozen +0.3", 0.3), ("measured -0.23", -0.23))
            for tier, line in (("documented", 0.30), ("novel", 0.35))
        },
        "g127_made_up": {
            k: fake[k] for k in ("sharpe", "alpha_t", "ok_alpha_t", "ok_sharpe")
        },
    }
    (HERE / "results/option_a.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False) + "\n"
    )
    for c in out["cards"]:
        print(
            c["id"],
            c["old"],
            f"e={c.get('expected_t', 0):.2f} bar={c.get('own_bar', 0):.2f}",
            [round(v, 3) for v in (*c["own"], *c["plain_bar"])],
            c.get("own_at_flat_5bp"),
            round(c.get("beats_momentum", 0), 2),
            c["side"],
            c.get("side_plain"),
        )
    print(json.dumps(out["g127"], indent=1))


if __name__ == "__main__":
    main()
