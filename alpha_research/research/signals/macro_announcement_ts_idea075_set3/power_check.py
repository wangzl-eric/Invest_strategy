# 2026-12-08: created by Claude (researcher afml-etf-meta, plan G83) — cost-aware power of the IDEA-075
# spec under screen rule set 3 (UP-29, DX95/DX96), through the real screen battery, on SIMULATED returns
# and the real macro calendar. G69's power_check.py (the set-2 spec, macro_announcement_ts_idea075/) with
# set 3's book costing: the no-trade band and each ETF's measured cost.
"""Cost-aware power of ``macro_announcement_ts_idea075_set3`` (IDEA-075, G83). SIMULATED DATA ONLY.

Why: the rule-set tables (``lead power``) plant a slow, mean-zero score (half-life 63
sessions, horizon 21). They see neither the cost of a score that steps in and out around
every release nor what the IC half-life gate does with a one-session window. G69 ran the
set-2 spec's own score through the screen's own battery on simulated returns with a planted
announcement premium of known size (``../macro_announcement_ts_idea075/power_check.py``);
this is the same read under screen rule set 3.

What set 3 changes in the read (factory_config ``gate_rules.screen.sets.3``): the gates are
set 2's, value for value; the books are costed differently.

* A no-trade band on every costed book: ``b_t = 0.25 / n_t``. A holding more than ``b_t``
  from its target trades to the band's edge. On this score that means the book enters a
  window at 0.75 of the target and leaves it at 0.25, where it stays until the next window:
  half the turnover of set 2, and a standing long of a quarter of the book between windows.
* Each ETF's measured one-way cost from the dated table
  (``alpha_research/backtests/costs/tables/``) at an order of the design capital over the
  spec's ETFs, never below 2 bp; set 2 charged a flat 5 bp.
* The net line at twice the cost, shown, never gated (read here as ``stress``).

What is real and what is simulated:

* real: the spec, the signal function, the macro calendar (the ``macro_calendar`` input read
  through the lake and cut at the research clock), the month-end control, the screen battery,
  rule set 3 (band, gates, stress), each ETF's measured cost from the real table, and the
  family's ledger p-values for the BH pass;
* simulated: every ETF return, on the NYSE's sessions 2000-01-03 to 2025-09-30
  (``exchange_calendars`` XNYS, 6,475: the dates of the lake's ETF bars), from the UP-8
  market model's theme104 universe (GARCH-t volatility, Student-t joint tails,
  correlations; an ETF without its own fit follows an asset-class proxy, see
  ``alpha_research/planted/universes.py``). Each ETF is listed from its first lake session
  (Parquet footers; no price is read). No return of a real ETF is read.

The simulated ETFs carry a ``SIM_`` prefix so nothing real is read by name; each is charged
the measured cost of the real ETF it stands for (the battery's own ``measured_cost`` step is
handed that map, so the band, the gates and the stress line run as the screen runs them).

The planted premium: the label of a window session (open t+1 to open t+2) gains
``delta * sigma`` in every ETF, with ``sigma`` the simulated day's conditional volatility.
``delta`` is the premium in daily standard deviations, the unit of the card's prior (0.04,
range 0.02 to 0.10; 0.08 assumed for FOMC alone). The model's drift stays in every session.

Reported per planted premium and cost case (``measured``: set 3's charge; ``floor_2bp``:
every ETF at the 2 bp floor, a sensitivity below every measured cost of these ETFs):

* the PASS rate and each gate's pass rate, and the PASS rate without the IC half-life gate
  (a diagnostic, not a rule);
* the gate IC, the IC at lags 0 and 1, the half-life;
* the book's net and gross Sharpe, the joint spanning alpha t, the banded turnover, and the
  stress line (net Sharpe and joint alpha t at twice the cost).

``set2_reference`` copies G69's set-2 numbers from the set-2 spec's power_check.json, so
the two read side by side. One variant of the spec's n_trials list is read the same way
(FOMC alone, control on: the cheapest form); it is never run on real data.

Run from the repo root: ``PYTHONPATH=. python alpha_research/research/signals/macro_announcement_ts_idea075_set3/power_check.py``
(``--sims`` paths per premium for the spec, ``--variant-sims`` for the variant, ``--workers``
processes). Writes ``power_check.json`` beside the spec. Nothing goes to the signal ledger,
the trial ledger or a research index.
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
SET2 = HERE.parent / "macro_announcement_ts_idea075" / "power_check.json"
CLOCK = pd.Timestamp("2025-09-30")
DELTAS = (0.0, 0.02, 0.04, 0.08, 0.12, 0.18)
PRIOR_DELTA = {"spec": 0.04, "fomc_alone": 0.08}
#: cost cases: set 3's measured per-ETF cost, and every ETF at the 2 bp floor
CASES = ("measured", "floor_2bp")
FLOOR_CASE_BPS = 2.0
FOMC = {"before_open": [], "during_session": ["FOMC"]}
OFF = {"month_end_last": 0, "month_end_first": 0}
#: name -> param overrides. A variant of the spec's n_trials list: simulated, never run.
VARIANTS = {"fomc_alone_control_on": FOMC}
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


def measured_costs(manifest, rules) -> tuple:
    """Set 3's charge for the spec's real ETFs: (ticker -> one-way bp, the table record)."""
    from alpha_research.backtests.costs.screen_costs import etf_costs
    from alpha_research.factory.config import load_factory_config

    return etf_costs(
        list(manifest.target_universe),
        capital=load_factory_config().design_capital(),
        floor_bps=float(rules.cost_floor_bps),
        missing_bps=float(rules.cost_missing_bps),
    )


def calendar_stats(
    manifest, scores: pd.DataFrame, unblocked: pd.Series, listed, rules, costs
) -> Dict:
    """Windows, the share the control drops, and the book's turnover with and without
    set 3's band (calendar only: no return is read)."""
    from alpha_research.signals.evaluate import banded_held, held, positions

    years = len(scores) / 252.0
    w = scores.max(axis=1)  # one calendar: every listed ETF carries the same score
    w_on = unblocked == 1
    w_kept = w == 1
    target = positions(scores, "time_series", manifest.kind)
    plain = held(target, manifest.rebalance_days)
    n = listed[list(scores.columns)].sum(axis=1).astype(float)
    band = (float(rules.no_trade_band) / n.where(n > 0)).fillna(np.inf)
    banded = banded_held(target, manifest.rebalance_days, band)
    per = pd.Series(costs).reindex(scores.columns).to_numpy(float)

    def turnover(book: pd.DataFrame) -> float:
        return float(book.diff().abs().sum(axis=1).sum() / years)

    def cost_bp(book: pd.DataFrame) -> float:
        return float(np.nansum(book.diff().abs().to_numpy() * per) / years)

    runs = (w_kept & ~w_kept.shift(1, fill_value=False)).sum()
    gross = banded.sum(axis=1)
    return {
        "sessions": int(len(scores)),
        "years": round(years, 2),
        "window_sessions_per_year_before_control": round(float(w_on.sum() / years), 1),
        "window_sessions_per_year": round(float(w_kept.sum() / years), 1),
        "share_of_windows_dropped_by_control": round(
            float(1 - w_kept.sum() / max(w_on.sum(), 1)), 3
        ),
        "separate_entries_per_year": round(float(runs / years), 1),
        "book_turnover_per_year_no_band": round(turnover(plain), 1),
        "book_turnover_per_year_banded": round(turnover(banded), 1),
        "cost_bp_per_year": {
            "set2_flat_5bp_no_band": round(turnover(plain) * 5.0, 0),
            "set3_measured_banded": round(cost_bp(banded), 0),
            "set3_measured_banded_x2": round(2 * cost_bp(banded), 0),
            "floor_2bp_banded": round(turnover(banded) * FLOOR_CASE_BPS, 0),
        },
        "banded_gross_on_window_sessions_median": round(
            float(gross[w_kept].median()), 3
        ),
        "banded_gross_off_window_median": round(
            float(
                gross[~w_kept & (gross.index >= gross[gross > 0].index.min())].median()
            ),
            3,
        ),
    }


def variant_manifest(manifest, overrides: Dict):
    return manifest.model_copy(update={"params": {**manifest.params, **overrides}})


# ---------------------------------------------------------------------------
# One simulated path (worker side; read-only state set once per pool)
# ---------------------------------------------------------------------------

_STATE: Dict[str, Any] = {}


def _init(state: Dict[str, Any]) -> None:
    import alpha_research.signals.evaluate as ev
    from alpha_research.planted.market import MarketModel, load_fit
    from alpha_research.planted.universes import members

    pool = state["pool"]
    by_ticker = {m.ticker: m for m in members("theme104")}
    model = MarketModel("g83_core104", [by_ticker[t] for t in pool], load_fit())
    _STATE.clear()
    _STATE.update(state, model=model)
    # The battery's measured-cost step looks the SIM_ names up in the cost table and finds
    # none; hand it the real ETFs' measured costs (passed in as cost_bps) instead. The band,
    # the gates and the 2x stress line still run as the screen runs them.
    info = state["cost_info"]
    ev.measured_cost = lambda universe, rules, asset, flat: (flat, info)


def _path(seed: int):
    """Simulated daily returns (T x n, no premium) and conditional vols of the spec's ETFs.

    The whole pool is simulated and the spec's columns are taken (common random numbers
    with G69's set-2 read: the same seeds give the same paths)."""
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
    measured = {SIM + t: float(c) for t, c in s["costs"].items()}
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
    for case in CASES:
        cost = measured if case == "measured" else FLOOR_CASE_BPS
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
        stress = res.get("cost_stress") or res.get("stress") or {}
        row[case] = {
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
            "turnover_banded": (res.get("turnover") or {}).get(
                "annual_turnover_banded"
            ),
            "stress_net_sharpe": (stress.get("signal_net") or {}).get("sharpe"),
            "stress_joint_alpha_t": (stress.get("spanning_vs_baselines") or {}).get(
                "alpha_tstat"
            ),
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


def _r(x: Optional[float], nd: int) -> Optional[float]:
    return None if x is None or np.isnan(x) else round(float(x), nd)


def summarise(rows: List[Dict[str, Any]], deltas) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for delta in deltas:
        sub = [r for r in rows if r["delta"] == delta]
        cell: Dict[str, Any] = {"n": len(sub)}
        for case in CASES:
            got = [r[case] for r in sub]
            gates = got[0]["pass"].keys() if got else []
            lag0 = np.array(
                [np.nan if g["ic_lag0"] is None else g["ic_lag0"] for g in got]
            )
            lag1 = np.array(
                [np.nan if g["ic_lag1"] is None else g["ic_lag1"] for g in got]
            )
            cell[case] = {
                "pass_rate": round(float(np.mean([g["PASS"] for g in got])), 3),
                "gate_rates": {
                    k: round(float(np.mean([g["pass"][k] for g in got])), 3)
                    for k in gates
                },
                "pass_rate_without_half_life_gate": round(
                    float(np.mean([g["PASS_without_half_life"] for g in got])), 3
                ),
                "ic_reached_mean": round(float(np.nanmean([g["ic"] for g in got])), 4),
                "t_median": _r(_med(g["t"] for g in got), 2),
                "ic_lag0_mean": round(float(np.nanmean(lag0)), 4),
                "ic_lag1_mean": round(float(np.nanmean(lag1)), 4),
                "share_lag1_above_half_lag0": round(float(np.mean(lag1 > lag0 / 2)), 3),
                "half_life_median": _r(_med(g["half_life"] for g in got), 2),
                "joint_alpha_t_median": _r(_med(g["joint_alpha_t"] for g in got), 2),
                "net_sharpe_median": _r(_med(g["net_sharpe"] for g in got), 2),
                "gross_sharpe_median": _r(_med(g["gross_sharpe"] for g in got), 2),
                "turnover_banded_median": _r(
                    _med(g["turnover_banded"] for g in got), 1
                ),
                "stress_net_sharpe_median": _r(
                    _med(g["stress_net_sharpe"] for g in got), 2
                ),
                "stress_joint_alpha_t_median": _r(
                    _med(g["stress_joint_alpha_t"] for g in got), 2
                ),
            }
        out[f"delta_{delta:g}"] = cell
    return out


def set2_reference() -> Dict[str, Any]:
    """G69's set-2 read of the same score (flat 5 bp and 1 bp, no band)."""
    d = json.loads(SET2.read_text())
    keep = (
        "pass_rate",
        "pass_rate_without_half_life_gate",
        "joint_alpha_t_median",
        "net_sharpe_median",
        "gross_sharpe_median",
    )
    return {
        "source": f"{SET2.parent.name}/{SET2.name}",
        "spec_hash": d["spec_hash"],
        "gate_rules": 2,
        "calendar": d["calendar"],
        "summary": {
            dk: {
                c: {k: v[c][k] for k in keep}
                | {"half_life": v[c]["gate_rates"]["half_life"]}
                for c in ("5bp", "1bp")
            }
            for dk, v in d["summary"].items()
        },
        "fomc_alone_control_on": {
            dk: {c: {k: v[c][k] for k in keep[:2]} for c in ("5bp", "1bp")}
            for dk, v in d["variants"]["fomc_alone_control_on"]["summary"].items()
        },
    }


def run_config(state: Dict[str, Any], deltas, sims: int, workers: int) -> List[Dict]:
    jobs = [(seed, d) for d in deltas for seed in range(sims)]
    with ProcessPoolExecutor(workers, initializer=_init, initargs=(state,)) as ex:
        return list(ex.map(one_run, jobs, chunksize=4))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sims", type=int, default=200)
    ap.add_argument("--variant-sims", type=int, default=100)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--only-spec", action="store_true", help="skip the variant")
    a = ap.parse_args(argv)

    from alpha_research.factory.config import load_factory_config
    from alpha_research.signals.ledger import SignalLedger

    t0 = time.time()
    manifest = _manifest()
    rules = load_factory_config().screen_rules(manifest.gate_rules)
    if rules.cost_model != "etf_measured" or not rules.no_trade_band:
        raise RuntimeError(
            f"rule set {manifest.gate_rules} is not a banded, measured-cost set"
        )
    sessions = sessions_for(manifest)
    pool = core104()
    first = first_sessions(pool)
    listed = listed_mask(sessions, pool, first)
    calendar = macro_calendar(manifest)
    fam = SignalLedger().family_pvalues(manifest.family)
    family_p = fam.drop(manifest.spec_hash(), errors="ignore").fillna(1.0).to_numpy()
    costs, cost_info = measured_costs(manifest, rules)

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
            "costs": costs,
            "cost_info": cost_info,
            "calendar_stats": calendar_stats(
                m, scores, unblocked, listed, rules, costs
            ),
        }

    spec_state = prepare(manifest)
    print("calendar:", json.dumps(spec_state["calendar_stats"]), flush=True)
    rows = run_config(spec_state, DELTAS, a.sims, a.workers)
    summary = summarise(rows, DELTAS)
    print(json.dumps(summary, indent=1), flush=True)

    variants: Dict[str, Any] = {}
    if not a.only_spec:
        for name, overrides in VARIANTS.items():
            vm = variant_manifest(manifest, overrides)
            st = prepare(vm)
            v_rows = run_config(st, DELTAS, a.variant_sims, a.workers)
            variants[name] = {
                "params": {k: vm.params[k] for k in sorted(vm.params)},
                "n_etfs": len(vm.target_universe),
                "calendar": st["calendar_stats"],
                "sims_per_delta": a.variant_sims,
                "summary": summarise(v_rows, DELTAS),
            }
            print(name, json.dumps(variants[name]["summary"]), flush=True)

    cost_values = np.array(list(costs.values()), dtype=float)
    OUT.write_text(
        json.dumps(
            {
                "what": (
                    "SIMULATED returns; real spec, macro calendar, month-end control, "
                    "screen battery, rule set 3 (band, measured per-ETF cost, 2x stress line), "
                    "and family p-values"
                ),
                "spec": SPEC.name,
                "spec_hash": manifest.spec_hash(),
                "gate_rules": manifest.gate_rules,
                "research_clock": str(CLOCK.date()),
                "premium_unit": "planted premium delta in daily standard deviations, on every window label",
                "prior_delta": PRIOR_DELTA,
                "cost_cases": {
                    "measured": "set 3's charge: each ETF's measured one-way cost (floor 2 bp)",
                    "floor_2bp": "every ETF at the 2 bp floor (a sensitivity; no ETF of the spec measures under it)",
                },
                "measured_cost": {
                    **{k: v for k, v in cost_info.items() if k != "missing"},
                    "n_missing": len(cost_info.get("missing") or []),
                    "median_bps": round(float(np.median(cost_values)), 2),
                    "mean_bps": round(float(cost_values.mean()), 2),
                    "min_bps": round(float(cost_values.min()), 2),
                    "max_bps": round(float(cost_values.max()), 2),
                },
                "sims_per_delta": a.sims,
                "n_trials": manifest.n_trials,
                "family_ledger_pvalues": [round(float(x), 6) for x in family_p],
                "calendar": spec_state["calendar_stats"],
                "summary": summary,
                "variant_sims_per_delta": a.variant_sims,
                "variants": variants,
                "set2_reference": set2_reference(),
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
