# 2026-12-07: created by Claude (researcher afml-etf-meta, plan G69) — cost-aware power of this spec,
# through the real screen battery, on SIMULATED returns and the real macro calendar.
# 2026-12-07: NYSE sessions instead of weekdays; the spec's windows now sit on the published NYSE schedule
# (forward_calendar nyse_scheduled, after the pre-check held the first spec for look-ahead).
"""Cost-aware power of ``macro_announcement_ts_idea075`` (IDEA-075, G69). SIMULATED DATA ONLY.

Why: the UP-26 rule-set-2 power table (``lead power``) plants a slow, mean-zero score
(half-life 63 sessions, horizon 21). It sees neither the screen's cost on a score that steps
in and out around every release nor what the IC half-life gate does with a one-session
window. This check runs the spec's own score through the screen's own battery
(``evaluate`` and ``screen_checks``) on simulated returns with a planted announcement premium
of known size, the way the IDEA-074 spec did (G65).

What is real and what is simulated:

* real: the spec, the signal function, the macro calendar (the ``macro_calendar`` input read
  through the lake and cut at the research clock), the month-end control, the screen battery,
  rule set 2, and the family's ledger p-values for the BH pass;
* simulated: every ETF return, on the NYSE's sessions 2000-01-03 to 2025-09-30
  (``exchange_calendars`` XNYS, 6,475: the dates of the lake's ETF bars, so the unscheduled
  closures cost the windows they cost the screen), from the UP-8 market model's theme104
  universe (GARCH-t volatility, Student-t
  joint tails, correlations; an ETF without its own fit follows an asset-class proxy, see
  ``alpha_research/planted/universes.py``). Each ETF is listed from its first lake session
  (Parquet footers; no price is read). No return of a real ETF is read.

The planted premium: the label of a window session (open t+1 to open t+2) gains
``delta * sigma`` in every ETF, with ``sigma`` the simulated day's conditional volatility.
``delta`` is therefore the premium in daily standard deviations, the unit of the card's prior
(0.04, range 0.02 to 0.10; 0.08 assumed for FOMC alone). The model's own drift stays in every
session, as the real ETFs have one.

Reported per planted premium and cost (5 bp per unit of turnover, the screen's default; 1 bp,
a liquid-ETF sensitivity):

* the PASS rate and each gate's pass rate;
* the PASS rate without the IC half-life gate (a diagnostic, not a rule);
* the gate IC reached, the decay at lags 0 and 1, and the half-life;
* the book's net and gross Sharpe and the joint spanning alpha t.

The same simulation reads four variants of the spec's ``n_trials`` list (FOMC alone with and
without the control, the three kinds without the control, the 104-ETF pool). They are never
run on real data.

Run from the repo root: ``PYTHONPATH=. python alpha_research/research/signals/macro_announcement_ts_idea075/power_check.py``
(``--sims`` paths per premium for the spec and FOMC alone, ``--variant-sims`` for the other
variants, ``--workers`` processes). Writes ``power_check.json`` beside the spec. Nothing goes
to the signal ledger, the trial ledger or a research index.
"""

from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
import yaml

HERE = Path(__file__).resolve().parent
SPEC = HERE / "signal.yaml"
OUT = HERE / "power_check.json"
CLOCK = pd.Timestamp("2025-09-30")
DELTAS = (0.0, 0.02, 0.04, 0.08, 0.12, 0.18)
VARIANT_DELTAS = (0.04, 0.08, 0.18)
PRIOR_DELTA = {"spec": 0.04, "fomc_alone": 0.08}
#: bp per unit of turnover: the screen's default, and a liquid-ETF sensitivity
COSTS = (5.0, 1.0)
OFF = {"month_end_last": 0, "month_end_first": 0}
FOMC = {"before_open": [], "during_session": ["FOMC"]}
#: name -> (universe: None = the spec's, "core104" = the whole pool; param overrides; premiums;
#: which --sims count). Each is a variant of the spec's n_trials list: simulated, never run.
VARIANTS = {
    "fomc_alone_control_on": (None, FOMC, DELTAS, "sims"),
    "fomc_alone_control_off": (None, {**FOMC, **OFF}, VARIANT_DELTAS, "variant_sims"),
    "all_kinds_control_off": (None, OFF, VARIANT_DELTAS, "variant_sims"),
    "all_kinds_core104_control_on": ("core104", {}, VARIANT_DELTAS, "variant_sims"),
}
SIM = "SIM_"


def _manifest():
    from alpha_research.signals.spec import load_signal_manifest

    return load_signal_manifest(SPEC)


def core104() -> List[str]:
    from core.paths import repo_root

    data = yaml.safe_load((repo_root() / "config/universe/core_etfs.yaml").read_text())
    return [e["ticker"] for e in data["etfs"] if e.get("role") == "core"]


def sessions_for(manifest) -> pd.DatetimeIndex:
    """The NYSE's sessions from the spec's start to the clock (the lake's ETF bar dates)."""
    import exchange_calendars as xcals

    start = pd.Timestamp(manifest.start)
    cal = xcals.get_calendar("XNYS", start=start - pd.DateOffset(years=1))
    days = cal.sessions_in_range(start, CLOCK)
    return pd.DatetimeIndex(days.tz_localize(None) if days.tz is not None else days)


def first_sessions(tickers: List[str]) -> Dict[str, pd.Timestamp]:
    """Each ETF's first lake session, from the Parquet footers (no price read)."""
    from alpha_research.quant_data.research import etf_inception

    found = etf_inception(tickers)
    missing = [t for t in tickers if found.get(t) is None]
    if missing:
        raise RuntimeError(f"no lake inception for {missing}")
    return {t: pd.Timestamp(found[t]) for t in tickers}


def listed_mask(sessions, tickers, first) -> pd.DataFrame:
    return pd.DataFrame({t: sessions >= first[t] for t in tickers}, index=sessions)


def macro_calendar(manifest) -> Dict[str, Any]:
    from alpha_research.signals.bundle import load_bundle

    cal = [i for i in manifest.inputs if i.kind == "macro_calendar"]
    return load_bundle(cal, research_clock=CLOCK, start=manifest.start).data


def real_scores(manifest, calendar, sessions, listed) -> pd.DataFrame:
    """The spec's score on the real calendar and the NYSE sessions."""
    from alpha_research.signals.bundle import SignalBundle
    from alpha_research.signals.registry import compute_scores

    tickers = list(manifest.target_universe)
    tr = pd.DataFrame(1.0, index=sessions, columns=tickers).where(listed[tickers])
    bundle = SignalBundle(
        research_clock=CLOCK, data={"etf_bars": {"tr_index": tr}, **calendar}
    )
    return compute_scores(manifest, bundle)


def calendar_stats(manifest, scores: pd.DataFrame, unblocked: pd.Series) -> Dict:
    """Windows, the share the control drops, and the book's turnover (calendar only)."""
    from alpha_research.signals.evaluate import held, positions

    years = len(scores) / 252.0
    w = scores.max(axis=1)  # one calendar: every listed ETF carries the same score
    w_on = unblocked == 1
    w_kept = w == 1
    book = held(
        positions(scores, "time_series", manifest.kind), manifest.rebalance_days
    )
    turnover = float(book.diff().abs().sum(axis=1).sum() / years)
    runs = (w_kept & ~w_kept.shift(1, fill_value=False)).sum()
    return {
        "sessions": int(len(scores)),
        "years": round(years, 2),
        "window_sessions_per_year_before_control": round(float(w_on.sum() / years), 1),
        "window_sessions_per_year": round(float(w_kept.sum() / years), 1),
        "share_of_windows_dropped_by_control": round(
            float(1 - w_kept.sum() / max(w_on.sum(), 1)), 3
        ),
        "share_of_sessions_dropped_by_control": round(float(w.isna().mean()), 3),
        "separate_entries_per_year": round(float(runs / years), 1),
        "book_turnover_per_year": round(turnover, 1),
        "cost_bp_per_year": {f"{c:g}bp": round(turnover * c, 0) for c in COSTS},
    }


def variant_manifest(manifest, universe: Optional[List[str]], overrides: Dict):
    params = {**manifest.params, **overrides}
    update: Dict[str, Any] = {"params": params}
    if universe:
        update["target_universe"] = list(universe)
        update["inputs"] = [
            (
                i.model_copy(update={"ids": list(universe)})
                if i.kind == "etf_bars"
                else i
            )
            for i in manifest.inputs
        ]
    return manifest.model_copy(update=update)


# ---------------------------------------------------------------------------
# One simulated path (worker side; read-only state set once per pool)
# ---------------------------------------------------------------------------

_STATE: Dict[str, Any] = {}


def _init(state: Dict[str, Any]) -> None:
    from alpha_research.planted.market import MarketModel, load_fit
    from alpha_research.planted.universes import members

    pool = state["pool"]
    by_ticker = {m.ticker: m for m in members("theme104")}
    model = MarketModel("g69_core104", [by_ticker[t] for t in pool], load_fit())
    _STATE.clear()
    _STATE.update(state, model=model)


def _path(seed: int):
    """Simulated daily returns (T x n, no premium) and conditional vols of the spec's ETFs.

    The whole pool is simulated and the spec's columns are taken, so a variant on the pool
    sees the same path as the spec on its ETFs (common random numbers)."""
    s = _STATE
    path = s["model"].simulate(s["sessions"], seed, listed_all=True)
    c = path.components(None)
    ret = (1 + c["gap"]) * (1 + c["intra"]) - 1
    idx = [s["pool"].index(t) for t in s["tickers"]]
    return ret[:, idx], path.sigma[:, idx], path.rf_annual_pct


def _push(scores: np.ndarray, sigma: np.ndarray, delta: float) -> np.ndarray:
    """Extra return booked on day t+2 (the label of t: open t+1 -> open t+2)."""
    s = np.nan_to_num(scores)
    push = np.zeros_like(s)
    push[2:] = delta * sigma[2:] * s[:-2]
    return push


def one_run(job) -> Dict[str, Any]:
    from alpha_research.backtests.stats.multiple_testing import fdr_correction
    from alpha_research.factory.config import load_factory_config
    from alpha_research.signals.bundle import SignalBundle
    from alpha_research.signals.evaluate import evaluate
    from alpha_research.signals.screen import screen_checks

    seed, delta = job
    s = _STATE
    manifest, scores, listed = s["manifest"], s["scores"], s["listed"]
    cfg = load_factory_config()
    rules = cfg.screen_rules(manifest.gate_rules)
    sim_cols = [SIM + t for t in scores.columns]
    sim_manifest = manifest.model_copy(
        update={
            "signal_id": "sim_" + manifest.signal_id,
            "target_universe": sim_cols,
        }
    )
    sim_scores = scores.set_axis(sim_cols, axis=1)
    ret, sigma, rf_pct = _path(seed)
    ret = ret + _push(scores.to_numpy(dtype=float), sigma, delta)
    px = pd.DataFrame(100.0 * np.cumprod(1 + ret, axis=0), scores.index, sim_cols)
    px = px.where(listed[list(scores.columns)].to_numpy())
    bars = {f: px.copy() for f in ("open", "close", "tr_index")}
    dtb3 = pd.DataFrame({"DTB3": rf_pct}, index=scores.index)
    bundle = SignalBundle(
        research_clock=CLOCK, data={"etf_bars": bars, "fred": {"value": dtb3}}
    )
    row: Dict[str, Any] = {"seed": seed, "delta": delta}
    for cost in COSTS:
        res = evaluate(sim_manifest, bundle, sim_scores, cost_bps=cost, rules=rules)
        prim = res["primary"]
        p = prim.get("p_one_sided")
        family_p = s["family_p"]
        values = np.concatenate([family_p, [1.0 if p is None or np.isnan(p) else p]])
        values = np.concatenate(
            [values, np.ones(max(0, manifest.n_trials - len(values)))]
        )
        _, adj = fdr_correction(values)
        fdr = {"available": True, "bh_adjusted_p": float(adj[len(family_p)])}
        checks = screen_checks(sim_manifest, res, fdr, cfg)
        passed = {name: bool(c["passed"]) for name, c in checks.items()}
        lags = res["decay"]["ic_by_lag"]
        row[f"{cost:g}bp"] = {
            "ic": prim.get("mean"),
            "t": prim.get("tstat"),
            "bh_p": fdr["bh_adjusted_p"],
            "ic_lag0": lags.get("0"),
            "ic_lag1": lags.get("1"),
            "half_life": res["decay"]["half_life_days"],
            "joint_alpha_t": (res.get("spanning_vs_baselines") or {}).get(
                "alpha_tstat"
            ),
            "net_sharpe": res["portfolios"]["signal"]["net"].get("sharpe"),
            "gross_sharpe": res["portfolios"]["signal"]["gross"].get("sharpe"),
            "pass": passed,
            "PASS": all(passed.values()),
            "PASS_without_half_life": all(
                v for k, v in passed.items() if k != "half_life"
            ),
        }
    return row


def _med(xs) -> Optional[float]:
    vals = [np.nan if x is None else float(x) for x in xs]
    return None if np.all(np.isnan(vals)) else float(np.nanmedian(vals))


def summarise(rows: List[Dict[str, Any]], deltas) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for delta in deltas:
        sub = [r for r in rows if r["delta"] == delta]
        cell: Dict[str, Any] = {"n": len(sub)}
        for cost in COSTS:
            got = [r[f"{cost:g}bp"] for r in sub]
            gates = got[0]["pass"].keys() if got else []
            lag0 = np.array(
                [np.nan if g["ic_lag0"] is None else g["ic_lag0"] for g in got]
            )
            lag1 = np.array(
                [np.nan if g["ic_lag1"] is None else g["ic_lag1"] for g in got]
            )
            cell[f"{cost:g}bp"] = {
                "pass_rate": round(float(np.mean([g["PASS"] for g in got])), 3),
                "gate_rates": {
                    k: round(float(np.mean([g["pass"][k] for g in got])), 3)
                    for k in gates
                },
                "pass_rate_without_half_life_gate": round(
                    float(np.mean([g["PASS_without_half_life"] for g in got])), 3
                ),
                "ic_reached_mean": round(float(np.nanmean([g["ic"] for g in got])), 4),
                "t_median": round(_med(g["t"] for g in got) or np.nan, 2),
                "ic_lag0_mean": round(float(np.nanmean(lag0)), 4),
                "ic_lag1_mean": round(float(np.nanmean(lag1)), 4),
                "share_lag1_above_half_lag0": round(float(np.mean(lag1 > lag0 / 2)), 3),
                "half_life_median": round(_med(g["half_life"] for g in got) or 0.0, 2),
                "joint_alpha_t_median": round(
                    _med(g["joint_alpha_t"] for g in got) or np.nan, 2
                ),
                "net_sharpe_median": round(
                    _med(g["net_sharpe"] for g in got) or np.nan, 2
                ),
                "gross_sharpe_median": round(
                    _med(g["gross_sharpe"] for g in got) or np.nan, 2
                ),
            }
        out[f"delta_{delta:g}"] = cell
    return out


def run_config(state: Dict[str, Any], deltas, sims: int, workers: int) -> List[Dict]:
    jobs = [(seed, d) for d in deltas for seed in range(sims)]
    with ProcessPoolExecutor(workers, initializer=_init, initargs=(state,)) as ex:
        return list(ex.map(one_run, jobs, chunksize=4))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sims", type=int, default=200)
    ap.add_argument("--variant-sims", type=int, default=100)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--only-spec", action="store_true", help="skip the variants")
    a = ap.parse_args(argv)

    from alpha_research.signals.ledger import SignalLedger

    t0 = time.time()
    manifest = _manifest()
    sessions = sessions_for(manifest)
    pool = core104()
    first = first_sessions(pool)
    listed = listed_mask(sessions, pool, first)
    calendar = macro_calendar(manifest)
    fam = SignalLedger().family_pvalues(manifest.family)
    family_p = fam.drop(manifest.spec_hash(), errors="ignore").fillna(1.0).to_numpy()

    def prepare(m) -> Dict[str, Any]:
        scores = real_scores(m, calendar, sessions, listed)
        unblocked = real_scores(
            m.model_copy(update={"params": {**m.params, **OFF}}),
            calendar,
            sessions,
            listed,
        ).max(axis=1)
        return {
            "manifest": m,
            "scores": scores,
            "listed": listed,
            "sessions": sessions,
            "pool": pool,
            "tickers": list(m.target_universe),
            "family_p": family_p,
            "calendar_stats": calendar_stats(m, scores, unblocked),
        }

    spec_state = prepare(manifest)
    print("calendar:", json.dumps(spec_state["calendar_stats"]), flush=True)
    rows = run_config(spec_state, DELTAS, a.sims, a.workers)
    summary = summarise(rows, DELTAS)
    print(json.dumps(summary, indent=1), flush=True)

    variants: Dict[str, Any] = {}
    if not a.only_spec:
        for name, (universe, overrides, deltas, which) in VARIANTS.items():
            vm = variant_manifest(
                manifest, pool if universe == "core104" else None, overrides
            )
            st = prepare(vm)
            n = a.sims if which == "sims" else a.variant_sims
            v_rows = run_config(st, deltas, n, a.workers)
            variants[name] = {
                "params": {k: vm.params[k] for k in sorted(vm.params)},
                "n_etfs": len(vm.target_universe),
                "calendar": st["calendar_stats"],
                "sims_per_delta": n,
                "summary": summarise(v_rows, deltas),
            }
            print(name, json.dumps(variants[name]["summary"]), flush=True)

    OUT.write_text(
        json.dumps(
            {
                "what": (
                    "SIMULATED returns; real spec, macro calendar, month-end control, "
                    "screen battery, rule set 2 and family p-values"
                ),
                "spec": SPEC.name,
                "spec_hash": manifest.spec_hash(),
                "research_clock": str(CLOCK.date()),
                "premium_unit": "planted premium delta in daily standard deviations, on every window label",
                "prior_delta": PRIOR_DELTA,
                "sims_per_delta": a.sims,
                "n_trials": manifest.n_trials,
                "family_ledger_pvalues": [round(float(x), 6) for x in family_p],
                "calendar": spec_state["calendar_stats"],
                "summary": summary,
                "variant_sims_per_delta": a.variant_sims,
                "variants": variants,
                "runtime_seconds": round(time.time() - t0),
            },
            indent=1,
        )
        + "\n"
    )
    print(f"wrote {OUT.name} in {time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
