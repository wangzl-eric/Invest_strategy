# 2026-12-07: created by Claude (researcher event-flows, plan G65) — cost-aware power of this spec,
# through the real screen battery, on SIMULATED returns and the real auction calendar.
"""Cost-aware power of ``auction_cycle_ts_idea074`` (IDEA-074, G65). SIMULATED DATA ONLY.

Why: the UP-26 rule-set-2 power table (``lead power``) plants a slow score (half-life 63
sessions, horizon 21) and is cost-blind in practice, because a slow score barely trades. This
score flips every few sessions, so the screen's fixed cost (5 bp per unit of turnover, the
``evaluate()`` default) decides the spanning test. This check runs the spec's own score
through the screen's own battery (``evaluate`` and ``screen_checks``) on simulated returns
with a planted edge of known size.

What is real and what is simulated:

* real: the spec, the signal function, the auction calendar (``treasury_auction_calendar``,
  read through the lake, cut at the research clock), the controls, the screen battery, the
  rule set, and the family's ledger p-values for the BH pass;
* simulated: every ETF return. Weekday sessions 2002-07-01 to 2025-09-30, the UP-8 market
  model fitted to IEI, IEF, TLT and TIP (GARCH-t volatility, Student-t joint tails,
  correlations; ``alpha_research/planted/fits/moments.json``), listed from each ETF's first
  trading day. No return of the real ETFs is read.

The planted edge: the score at t moves the screen's label for t, the open-to-open return from
t+1 to t+2, by ``k * sigma * s[t]`` (``sigma`` the simulated day's volatility). ``k`` is set
so the screen's gate IC (time series, horizon 1) equals the target on pilot paths; the IC
reached is measured again in every run. The simulated open-to-open series doubles as open,
close and total-return index (no distributions), so the screen's labels and books read it
directly.

The same simulation reads three variants of the spec's ``n_trials`` list (2: the four ETFs
without controls; 5 and 6: TLT alone with and without them) at IC 0.03 and 0.05. They are
never run on real data; their power is recorded so the choice between them is on file.

Run from the repo root: ``PYTHONPATH=. python alpha_research/research/signals/auction_cycle_ts_idea074/power_check.py``
(``--sims`` paths per IC, ``--variant-sims`` per IC for the variants, ``--workers`` processes). Writes ``power_check.json`` beside the spec.
Nothing goes to the signal ledger, the trial ledger or a research index.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SPEC = HERE / "signal.yaml"
OUT = HERE / "power_check.json"
CLOCK = pd.Timestamp("2025-09-30")
FIRST_TRADE = {  # first trading day of each ETF
    "IEI": "2007-01-11",
    "IEF": "2002-07-30",
    "TLT": "2002-07-30",
    "TIP": "2003-12-05",
}
TARGETS = (0.0, 0.02, 0.03, 0.04, 0.05)
COSTS = (
    5.0,
    1.0,
)  # bp per unit of turnover: the screen's default, and a liquid-ETF sensitivity
PILOT_SEEDS = range(900, 908)
PILOT_K = 0.2
OFF = {"month_end_last": 0, "month_end_first": 0, "payroll": False}
#: Variants of the spec's n_trials list (numbered as there), simulated the same way: never run.
VARIANTS = {
    "2_four_etfs_controls_off": (None, OFF),
    "5_tlt_only_controls_on": (["TLT"], {}),
    "6_tlt_only_controls_off": (["TLT"], OFF),
}
VARIANT_TARGETS = (0.03, 0.05)


def _manifest():
    from alpha_research.signals.spec import load_signal_manifest

    return load_signal_manifest(SPEC)


def _sessions(manifest) -> pd.DatetimeIndex:
    return pd.bdate_range(manifest.start, CLOCK)


def _listed(sessions: pd.DatetimeIndex, tickers: List[str]) -> pd.DataFrame:
    return pd.DataFrame(
        {t: sessions >= pd.Timestamp(FIRST_TRADE[t]) for t in tickers}, index=sessions
    )


def real_scores(manifest) -> pd.DataFrame:
    """The spec's score on the real auction calendar and weekday sessions."""
    from alpha_research.signals.bundle import SignalBundle, load_bundle
    from alpha_research.signals.registry import compute_scores

    cal = [i for i in manifest.inputs if i.kind == "treasury_auction_calendar"]
    calendar = load_bundle(cal, research_clock=CLOCK, start=manifest.start).data
    sessions = _sessions(manifest)
    tickers = list(manifest.target_universe)
    listed = _listed(sessions, tickers)
    tr = pd.DataFrame(1.0, index=sessions, columns=tickers).where(listed)
    bundle = SignalBundle(
        research_clock=CLOCK, data={"etf_bars": {"tr_index": tr}, **calendar}
    )
    return compute_scores(manifest, bundle)


def calendar_stats(manifest, scores: pd.DataFrame) -> Dict[str, Any]:
    """Share of sessions the controls drop, and the book's turnover (calendar only)."""
    from alpha_research.signals.evaluate import held, positions
    from alpha_research.signals.library.auction_cycle import (
        month_end_sessions,
        payroll_sessions,
    )

    sessions = scores.index
    p = manifest.params
    me = month_end_sessions(
        sessions, int(p.get("month_end_last", 0)), int(p.get("month_end_first", 0))
    )
    pay = (
        payroll_sessions(sessions)
        if p.get("payroll")
        else np.zeros(len(sessions), dtype=bool)
    )  # only the controls the variant has (the spot-check of 2026-12-07 found 9.2% here
    # for the two variants without controls: a reporting slip, their scores were right)
    years = len(sessions) / 252.0
    w = held(positions(scores, "time_series", manifest.kind), manifest.rebalance_days)
    turnover = float(w.diff().abs().sum(axis=1).sum() / years)
    active = scores.notna() & scores.ne(0)
    return {
        "sessions": int(len(sessions)),
        "years": round(years, 2),
        "share_dropped_month_end": round(float(me.mean()), 3),
        "share_dropped_payroll": round(float(pay.mean()), 3),
        "share_dropped_controls": round(float((me | pay).mean()), 3),
        "share_score_nonzero": {
            t: round(float(active[t][scores[t].notna()].mean()), 3) for t in scores
        },
        "share_book_invested": round(float((w.abs().sum(axis=1) > 0).mean()), 3),
        "book_turnover_per_year": round(turnover, 1),
        "cost_bp_per_year": {f"{c:g}bp": round(turnover * c, 0) for c in COSTS},
    }


def _model():
    from alpha_research.planted.market import MarketModel, load_fit
    from alpha_research.planted.universes import Member

    members = [Member(t, t) for t in FIRST_TRADE]
    return MarketModel("g65_treasury_etfs", members, load_fit())


def _base(seed: int, sessions, tickers):
    """Simulated daily returns (T x n, no edge) and the day's volatility of ``tickers``.

    All four ETFs are simulated together and the columns asked for are returned, so a
    one-ETF variant sees the same path as that ETF in the four-ETF spec."""
    path = _model().simulate(sessions, seed, listed_all=True)
    c = path.components(None)
    ret = (1 + c["gap"]) * (1 + c["intra"]) - 1
    idx = [list(FIRST_TRADE).index(t) for t in tickers]
    return ret[:, idx], path.sigma[:, idx]


def _push(scores: pd.DataFrame, sigma: np.ndarray, k: float) -> np.ndarray:
    """Extra return on day t+2 (the label of t: open t+1 -> open t+2) from the score at t."""
    s = np.nan_to_num(scores.to_numpy(dtype=float))
    push = np.zeros_like(s)
    push[2:] = k * sigma[2:] * s[:-2]
    return push


def _bundle(ret: np.ndarray, scores: pd.DataFrame, listed: pd.DataFrame):
    from alpha_research.signals.bundle import SignalBundle

    sim = ["SIM_" + t for t in scores.columns]
    px = pd.DataFrame(100.0 * np.cumprod(1 + ret, axis=0), scores.index, sim)
    px = px.where(listed.to_numpy())
    bars = {f: px.copy() for f in ("open", "close", "tr_index")}
    return SignalBundle(research_clock=CLOCK, data={"etf_bars": bars})


def _gate_ic(ret, scores, listed) -> float:
    from alpha_research.signals.evaluate import daily_ic, forward_excess_returns

    sim_scores = scores.set_axis(["SIM_" + t for t in scores.columns], axis=1)
    adj = _bundle(ret, scores, listed).etf("tr_index")
    rf = pd.Series(0.0, index=scores.index)
    return float(
        daily_ic(sim_scores, forward_excess_returns(adj, rf, 1), "time_series")[
            "ic"
        ].mean()
    )


def calibrate(scores: pd.DataFrame, listed: pd.DataFrame) -> float:
    """IC per unit of k on pilot paths (the same noise with and without the edge)."""
    slopes = []
    for seed in PILOT_SEEDS:
        ret, sigma = _base(seed, scores.index, list(scores.columns))
        ic0 = _gate_ic(ret, scores, listed)
        ic1 = _gate_ic(ret + _push(scores, sigma, PILOT_K), scores, listed)
        slopes.append((ic1 - ic0) / PILOT_K)
    return float(np.mean(slopes))


def one_run(args) -> Dict[str, Any]:
    from alpha_research.backtests.stats.multiple_testing import fdr_correction
    from alpha_research.factory.config import load_factory_config
    from alpha_research.signals.evaluate import evaluate
    from alpha_research.signals.screen import screen_checks

    seed, target, k, scores, listed, family_p, manifest = args
    cfg = load_factory_config()
    rules = cfg.screen_rules(manifest.gate_rules)
    sim_manifest = manifest.model_copy(
        update={
            "signal_id": "sim_" + manifest.signal_id,
            "target_universe": ["SIM_" + t for t in manifest.target_universe],
        }
    )
    sim_scores = scores.set_axis(["SIM_" + t for t in scores.columns], axis=1)
    ret, sigma = _base(seed, scores.index, list(scores.columns))
    ret = ret + _push(scores, sigma, k)
    bundle = _bundle(ret, scores, listed)
    row: Dict[str, Any] = {"seed": seed, "target_ic": target, "k": k}
    for cost in COSTS:
        res = evaluate(sim_manifest, bundle, sim_scores, cost_bps=cost, rules=rules)
        prim = res["primary"]
        p = prim.get("p_one_sided")
        values = np.concatenate([family_p, [1.0 if p is None or np.isnan(p) else p]])
        pad = max(0, manifest.n_trials - len(values))
        values = np.concatenate([values, np.ones(pad)])
        _, adj = fdr_correction(values)
        fdr = {"available": True, "bh_adjusted_p": float(adj[len(family_p)])}
        checks = screen_checks(sim_manifest, res, fdr, cfg)
        joint = next(iter(res["baselines"].values()), {})
        tag = f"{cost:g}bp"
        row[tag] = {
            "ic": prim.get("mean"),
            "t": prim.get("tstat"),
            "p": p,
            "bh_p": fdr["bh_adjusted_p"],
            "t_nonoverlap": prim.get("tstat_nonoverlap"),
            "half_life": res["decay"]["half_life_days"],
            "joint_alpha_t": (res.get("spanning_vs_baselines") or {}).get(
                "alpha_tstat"
            ),
            "net_sharpe": res["portfolios"]["signal"]["net"].get("sharpe"),
            "gross_sharpe": res["portfolios"]["signal"]["gross"].get("sharpe"),
            "pass": {name: bool(c["passed"]) for name, c in checks.items()},
            "baseline_beaten": bool(joint.get("beaten")),
        }
        row[tag]["PASS"] = all(row[tag]["pass"].values())
    return row


def variant_manifest(manifest, universe, overrides):
    """A variant of the spec (a smaller universe and/or other control params)."""
    params = dict(manifest.params)
    update: Dict[str, Any] = {}
    if universe:
        params["buckets"] = {t: params["buckets"][t] for t in universe}
        update["target_universe"] = list(universe)
    params.update(overrides)
    update["params"] = params
    return manifest.model_copy(update=update)


def summarise(rows: List[Dict[str, Any]], targets=TARGETS) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for target in targets:
        sub = [r for r in rows if r["target_ic"] == target]
        cell: Dict[str, Any] = {"n": len(sub)}
        for cost in COSTS:
            tag = f"{cost:g}bp"
            got = [r[tag] for r in sub]
            gates = got[0]["pass"].keys() if got else []
            cell[tag] = {
                "pass_rate": round(float(np.mean([g["PASS"] for g in got])), 3),
                "gate_rates": {
                    name: round(float(np.mean([g["pass"][name] for g in got])), 3)
                    for name in gates
                },
                "ic_reached_mean": round(float(np.nanmean([g["ic"] for g in got])), 4),
                "t_median": round(float(np.nanmedian([g["t"] for g in got])), 2),
                "net_sharpe_median": round(
                    float(
                        np.nanmedian(
                            [
                                np.nan if g["net_sharpe"] is None else g["net_sharpe"]
                                for g in got
                            ]
                        )
                    ),
                    2,
                ),
                "gross_sharpe_median": round(
                    float(
                        np.nanmedian(
                            [
                                np.nan
                                if g["gross_sharpe"] is None
                                else g["gross_sharpe"]
                                for g in got
                            ]
                        )
                    ),
                    2,
                ),
            }
        out[f"ic_{target:g}"] = cell
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sims", type=int, default=100)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--variant-sims", type=int, default=100)
    a = ap.parse_args(argv)

    from alpha_research.signals.ledger import SignalLedger

    manifest = _manifest()
    scores = real_scores(manifest)
    listed = _listed(scores.index, list(scores.columns))
    stats = calendar_stats(manifest, scores)
    print("calendar:", json.dumps(stats))
    fam = SignalLedger().family_pvalues(manifest.family)
    family_p = fam.drop(manifest.spec_hash(), errors="ignore").fillna(1.0).to_numpy()
    slope = calibrate(scores, listed)
    print(f"gate IC per unit k: {slope:.4f}")
    jobs = [
        (seed, t, (t / slope if t else 0.0), scores, listed, family_p, manifest)
        for t in TARGETS
        for seed in range(a.sims)
    ]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(one_run, jobs, chunksize=4))
    summary = summarise(rows)
    print(json.dumps(summary, indent=1))
    variants = {}
    for name, (universe, overrides) in VARIANTS.items():
        vm = variant_manifest(manifest, universe, overrides)
        v_scores = real_scores(vm)
        v_listed = _listed(v_scores.index, list(v_scores.columns))
        v_slope = calibrate(v_scores, v_listed)
        v_jobs = [
            (seed, t, t / v_slope, v_scores, v_listed, family_p, vm)
            for t in VARIANT_TARGETS
            for seed in range(a.variant_sims)
        ]
        with ProcessPoolExecutor(a.workers) as ex:
            v_rows = list(ex.map(one_run, v_jobs, chunksize=4))
        variants[name] = {
            "calendar": calendar_stats(vm, v_scores),
            "gate_ic_per_unit_k": v_slope,
            "summary": summarise(v_rows, VARIANT_TARGETS),
        }
        print(name, json.dumps(variants[name]["summary"]))
    OUT.write_text(
        json.dumps(
            {
                "what": "SIMULATED returns; real spec, calendar, controls, screen battery and family p-values",
                "spec": SPEC.name,
                "spec_hash": manifest.spec_hash(),
                "research_clock": str(CLOCK.date()),
                "sims_per_ic": a.sims,
                "family_ledger_pvalues": [float(x) for x in family_p],
                "gate_ic_per_unit_k": slope,
                "calendar": stats,
                "summary": summary,
                "variant_sims_per_ic": a.variant_sims,
                "variants": variants,
            },
            indent=1,
        )
        + "\n"
    )
    print(f"wrote {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
