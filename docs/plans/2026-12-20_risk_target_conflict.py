# 2026-12-20: created by researcher session rf-team-g162-credit-hedge (lead goal G185, second part). Committed before its first run.
# 2026-12-21 (G197, G204): its pysystemtrade rows (daily, to 2011-05) are void, outside the data sign-off; a rerun is not a result.
"""A book sized at 10% volatility against a 10% drawdown line: how often they conflict, and what three uses of the line do.

The owner keeps both numbers (DX160): the volatility target sizes the book, the drawdown is looked at beside it.
Real saved series and formulas only (DX155, DX156). Rows before 1993 and after 2021 are dropped (loaders of the first script).
POST HOC: these histories were seen before, and the whole-history ratios of drawdown to volatility were already computed. No
trial, no verdict. Nothing is tuned: the brake is today's rule, taken from factory_config.yaml and the allocator's own class.

FIXED HERE, BEFORE THE FIRST RUN
--------------------------------
Size. Main: each series times one constant so its whole-history volatility is 10% (hindsight, the friendliest case).
  Second: as a live book would, at each month end 10% / volatility of the last 252 sessions, held from the next session, no
  leverage limit. No extra borrowing cost is charged. Returns over cash, compounded; drawdown from the running high at each close.
Episode: from a high until that high is regained, if the loss passed 10% on the way. Its length is high to regained high.
Months under water: share of month ends more than 10% below the high. By stretch: the high runs on from the stretches before.
Formula: constant volatility v, Sharpe S, a = -ln(0.9), m = S v - v^2 / 2, x = 2 m a / v^2:
  mean years to the first 10% loss = v^2 (e^x - x - 1) / (2 m^2) (Taylor 1975); long-run share of time below the line = e^-x.
Three uses of the line:
  a  reported only: the series as it is
  b  a written review each time the line is first crossed since the last high: one review per episode
  c  today's rule: half size at -10% until the loss is back above -5%; flat for 21 sessions at -20%, then half with a new high
     mark, then full. Decided at the close, held from the next session, read on the braked book's own value; 6 bp of 1.5 times
     the size changed. Cost and saving against (a): drawdown, return, Sharpe, and inside each unbraked episode the return saved
     down to its low and given up after it.
Today's real size: the recorded run d8cba4eb of rp_trend_book_v1, its own allocator.json, rebalances to 2021.

ADDED AFTER THE FIRST RUN (no number of the first run changed)
--------------------------------------------------------------
  The brake judged as an overlay, with the first script's own comparison: against the same book held smaller, at the braked
  book's volatility. The Sharpe at which a 10% volatility would keep 10% drawdown over 20 years. Cash interest (DTB3) view.
2026-12-21 (DX162: compare at the same volatility or the same drawdown, no rule): at_10pct_drawdown, each series times the one
  constant that makes its own whole-history maximum drawdown exactly 10% (compounded, daily closes). same_days: each book
  that is not a 60/40 beside the 60/40 of the same data vendor on the same days, both scaled on those days.

Run: PYTHONPATH=. python docs/plans/2026-12-20_risk_target_conflict.py
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.integrate import simpson
from scipy.optimize import brentq

from alpha_research.portfolio.allocator import (
    AllocatorLimits,
    DrawdownRules,
    _TierState,
)

HERE = Path(__file__).resolve().parent
OUT = HERE / "2026-12-20_risk_target_conflict.json"
LINE, TARGET, COST, GROSS = 0.10, 0.10, 0.0006, 1.5
RUN = "data/backtest_runs"


def first_script():
    path = HERE / "2026-12-20_risk_target_and_overlay_lines.py"
    spec = importlib.util.spec_from_file_location("risk_lines", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["risk_lines"] = mod
    spec.loader.exec_module(mod)
    return mod


L = first_script()


def constant(r: pd.Series) -> pd.Series:
    return r * TARGET / L.vol(r)


def at_drawdown(r: pd.Series) -> dict:
    x = r * L.s10(r) / L.vol(r)
    w = water(x)
    return {"times_recorded": round(L.s10(r) / L.vol(r), 3), **{k: w[k] for k in ("years", "vol_pct", "excess_pct", "sharpe", "maxdd_pct")}}  # fmt: skip


def same_days(books: dict) -> dict:
    out = {}
    for k, ref in (("M-010", "M-001"), ("M-030", "M-001"), ("M-070", "M-001"), ("M-130", "M-129")):  # fmt: skip
        x = pd.concat({k: books[k], ref: books[ref]}, axis=1, sort=True).dropna()
        out[k] = {"against": ref, "from": str(x.index[0].date()), "to": str(x.index[-1].date())}  # fmt: skip
        for n in (k, ref):
            v, d = water(constant(x[n])), at_drawdown(x[n])
            out[k][n] = {"sharpe": v["sharpe"], "at_10pct_vol": {"excess_pct": v["excess_pct"], "maxdd_pct": v["maxdd_pct"]},
                         "at_10pct_drawdown": {"excess_pct": d["excess_pct"], "vol_pct": d["vol_pct"]}}  # fmt: skip
    return out


def live_size(r: pd.Series) -> pd.Series:
    """Month-end size from the last 252 sessions, held from the next session."""
    k = TARGET / (r.rolling(L.TD).std() * np.sqrt(L.TD))
    last = k.groupby(k.index.to_period("M")).tail(1)
    return (r * last.reindex(r.index).ffill().shift(1)).dropna()


def under(r: pd.Series) -> pd.Series:
    g = (1 + r).cumprod()
    return g / np.maximum(g.cummax(), 1.0) - 1


def episodes(r: pd.Series) -> list[dict]:
    dd = under(r)
    at_high = dd >= 0
    out = []
    for _, x in dd[~at_high].groupby(at_high.cumsum()[~at_high]):
        if x.min() > -LINE:
            continue
        before = dd.index[dd.index < x.index[0]]
        after = dd.index[dd.index > x.index[-1]]
        peak = before[-1] if len(before) else x.index[0]
        end = after[0] if len(after) else None
        out.append({"high": str(peak.date()), "crossed": str(x[x <= -LINE].index[0].date()), "low": str(x.idxmin().date()),
                    "regained": str(end.date()) if end is not None else None, "depth_pct": round(100 * float(x.min()), 1),
                    "years": round(((end or x.index[-1]) - peak).days / 365.25, 1)})  # fmt: skip
    return out


def water(r: pd.Series) -> dict:
    dd, ep = under(r), episodes(r)
    me = dd.groupby(dd.index.to_period("M")).last()
    cross = [int(e["crossed"][:4]) for e in ep]
    by = {f"{a}-{b}": {"months_below_pct": round(100 * float((x < -LINE).mean()), 0), "new_episodes": sum(a <= c <= b for c in cross)}
          for a, b in L.BLOCKS for x in [me[(me.index.year >= a) & (me.index.year <= b)]] if len(x) >= 36}  # fmt: skip
    return {"from": str(r.index[0].date()), "to": str(r.index[-1].date()), "years": round(len(r) / L.TD, 1), "vol_pct": round(100 * L.vol(r), 1),
            "maxdd_pct": round(100 * L.maxdd(r), 1), "sharpe": round(float(r.mean() / r.std() * np.sqrt(L.TD)), 2),
            "excess_pct": round(100 * float(r.mean()) * L.TD, 2), "months_below_pct": round(100 * float((me < -LINE).mean()), 1),
            "episodes": len(ep), "longest_years": max((e["years"] for e in ep), default=0.0), "episode_list": ep, "by_stretch": by}  # fmt: skip


# ---------------------------------------------------------------- the three uses
def brake(r: pd.Series, tiers) -> tuple[pd.Series, pd.Series, list]:
    state = _TierState(tiers, DrawdownRules())
    nav, mult, pay, out, held, events = 1.0, 1.0, 0.0, [], [], []
    for d, x in r.items():
        y = mult * x - pay
        nav *= 1 + y
        out.append(y)
        held.append(mult)
        e = state.step(nav)
        if e:
            events.append({"date": str(d.date()), "event": e})
        pay, mult = COST * GROSS * abs(state.mult - mult), state.mult
    return pd.Series(out, r.index), pd.Series(held, r.index), events


def uses(r: pd.Series, tiers) -> dict:
    b, held, events = brake(r, tiers)
    w0, w1 = water(r), water(b)
    diff = b - r
    saved = given = 0.0
    for e in w0["episode_list"]:
        saved += float(diff[e["crossed"] : e["low"]].sum())
        stop = e["regained"] or str(r.index[-1].date())
        given += float(diff[e["low"] : stop].iloc[1:].sum())
    n = {k: sum(e["event"] == k for e in events) for k in ("halve_gross", "flatten_and_review")}  # fmt: skip
    keys = ("vol_pct", "maxdd_pct", "sharpe", "excess_pct", "months_below_pct")
    return {"reviews": w0["episodes"], "halved": n["halve_gross"], "went_flat": n["flatten_and_review"],
            "days_not_full_pct": round(100 * float((held < 1).mean()), 0), "as_is": {k: w0[k] for k in keys}, "braked": {k: w1[k] for k in keys},
            "saved_to_the_low_pct": round(100 * saved, 1), "given_up_after_pct": round(100 * given, 1), "total_pct": round(100 * float(diff.sum()), 1),
            "against_holding_less": {k: v for k, v in L.overlay(b, r).items() if k != "lines"}, "events": events}  # fmt: skip


def formula(s: float, v: float = TARGET) -> dict:
    a, m = -np.log(1 - LINE), s * v - v * v / 2
    x = 2 * m * a / v**2
    t = np.linspace(0.0, 60.0, 241)
    alive = [1.0] + [1 - L.chance_deeper(v, s, float(u)) for u in t[1:]]
    check = simpson(alive, x=t)
    return {"mean_years_to_first": round(float(v**2 * (np.exp(x) - x - 1) / (2 * m * m)), 2), "same_by_integration": round(float(check), 2),
            "time_below_line_pct": round(100 * float(np.exp(-x)), 0), "chance_in_10_years_pct": round(100 * L.chance_deeper(v, s, 10), 1)}  # fmt: skip


def today() -> dict:
    """What the recorded book really ran at, from its own files."""
    root = next(p for p in [HERE, *HERE.parents] if (p / RUN).is_dir() and any((p / RUN).glob("d8cba4eb*")))  # fmt: skip
    a = json.loads(next((root / RUN).glob("d8cba4eb*/allocator.json")).read_text())
    keep = [d for d in a["scale"] if d <= L.LAST]
    k, v = (pd.Series({d: a[n][d] for d in keep}) for n in ("scale", "ex_ante_vol"))
    # Added after the check G188: gross_issued below covers the whole run, not the years to 2021.
    # Every day's holdings, without the two cash ETFs.
    f = next((root / RUN).glob("d8cba4eb*/weights.parquet"))
    w = pd.read_parquet(f).set_index("date").drop(columns=["BIL", "SGOV"])
    w.index = pd.to_datetime(w.index)
    g = w.abs().sum(axis=1).loc[: L.LAST]
    return {"gross_held_to_2021": {"from": str(g.index[0].date()), "to": str(g.index[-1].date()), "mean": round(float(g.mean()), 3), "max": round(float(g.max()), 3)},
            "run": "d8cba4eb", "rebalances_to_2021": len(keep), "limits": a["limits"], "at_the_gross_limit_pct": round(100 * float((k > 1.499).mean()), 0),
            "ex_ante_vol_pct": {"mean": round(100 * float(v.mean()), 2), "max": round(100 * float(v.max()), 2)},
            "whole_run": {n: a[n] for n in ("gross_issued", "mean_gate", "tier_days", "simulated_nav_max_drawdown")}}  # fmt: skip


def with_cash(r: pd.Series) -> pd.Series:
    """What the account shows: the same series plus the three-month bill rate (FRED DTB3, not a reserved series)."""
    from knowledge.shared.eda.data import load_cash

    return r + load_cash(r.index, clock=L.LAST).reindex(r.index).fillna(0.0)


def main() -> None:
    books, parts = L.series()
    old = L.saved("2026-12-16_eda_modular-book/results/r0_daily.csv.gz")
    books["M-030"] = old[
        "candidate|A4"
    ].dropna()  # the candidate before its own drawdown rule  # fmt: skip
    every = {**books, **parts}
    limits = AllocatorLimits.from_factory_config()
    out = {"kind": "post hoc reading of real saved series, and formulas; nothing simulated or resampled", "books": list(books),
           "rule": {"tiers": limits.drawdown_tiers, "re_entry": DrawdownRules().__dict__},
           "at_10pct_vol": {k: water(constant(r)) for k, r in every.items()},
           "at_10pct_vol_with_cash_interest": {k: water(with_cash(constant(r))) for k, r in books.items()},
           "at_10pct_drawdown": {k: at_drawdown(r) for k, r in books.items()},
           "same_days": same_days(books),
           "sized_live": {k: water(live_size(r)) for k, r in every.items()},
           "uses": {k: uses(constant(r), limits.drawdown_tiers) for k, r in every.items()},
           "uses_sized_live": {k: uses(live_size(r), limits.drawdown_tiers) for k, r in every.items()},
           "formula": {f"sharpe {s}": formula(s) for s in (0.3, 0.5, 0.7, 1.0)},
           "formula_at_own_sharpe": {k: formula(float(r.mean() / r.std() * np.sqrt(L.TD))) for k, r in books.items()},
           "sharpe_that_keeps_both": {f"{q:.0%} over {y} years": round(brentq(lambda s: L.chance_deeper(TARGET, s, y) - (1 - q), 0.5, 9.0, xtol=1e-4), 2)
                                      for q in (0.5, 0.95) for y in (10, 20)},
           "recorded_size": {k: water(r) for k, r in books.items()},
           "today": today()}  # fmt: skip
    OUT.write_text(json.dumps(out, indent=1, default=float) + "\n")


if __name__ == "__main__":
    main()
