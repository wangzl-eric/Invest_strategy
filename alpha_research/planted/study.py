"""The UP-8 power study: how often does a planted edge of known size PASS? (simulated)

Grid: universe x scope (time-series, cross-sectional) x planted IC (0 = null) x replicate.
One *job* is one universe and one replicate: a fresh simulated market path, on which every
strength of both scopes is planted with the **same** latent score (common random numbers,
so the power curves are smooth in the strength). Each plant goes through

* the quick screen (``signals.screen``, honest ``n_trials = 1``),
* the conditional gate (``signals.condition``) on a conditional plant of the same strength
  (the score is right in one regime and wrong in the other; the gate is the regime),
* for the first ``review_reps`` replicates, the formal review (``review.pipeline``, sweep
  mode) and the P&L truth check (:func:`harness.pnl_check`).

Replicates past ``reps`` (up to ``null_reps``) run the null only, so the false-positive
rate is measured on more paths. Rows stream to ``results.jsonl`` under the study folder in
``data/planted_runs/`` (gitignored, beside ``SIMULATED.txt``); a rerun resumes.

Nothing here records a trial: see ``harness.py`` for the sandbox.
"""

from __future__ import annotations

import json
import logging
import time
import traceback
import zlib
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict, dataclass, fields, replace
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from alpha_research.planted.marker import BANNER
from alpha_research.planted.universes import UNIVERSES

SCOPES = ("time_series", "cross_sectional")
ICS = (0.02, 0.03, 0.05, 0.08)
DEFAULT_SEED = 20261116


@dataclass
class StudyConfig:
    name: str = "up8_v2"
    universes: Tuple[str, ...] = UNIVERSES
    scopes: Tuple[str, ...] = SCOPES
    ics: Tuple[float, ...] = ICS
    reps: int = 40  # replicates with every strength
    null_reps: int = 100  # replicates of the null (>= reps)
    review_reps: int = 12  # replicates that also run the review + P&L check
    half_life: float = 63.0  # signal decay (sessions)
    regime_duration: float = 126.0  # conditional plants: mean regime spell
    n_pilots: int = 3
    workers: int = 6
    seed: int = DEFAULT_SEED
    stages: Tuple[str, ...] = ("screen", "condition", "review", "pnl")
    # UP-26: keep each screen's daily IC and net book returns under <root>/series/
    save_series: bool = False
    # UP-26: a YAML file with a candidate ``gate_rules`` block; the study's screens and
    # reviews are then judged under its current rule sets (None: the repo's config)
    rules: Optional[str] = None
    # UP-26: every time-series score shifted up by this many of its standard deviations.
    # With no planted edge that is a second null: a score that is long most of the time
    # and has no timing skill, so it earns the market's drift and nothing else. (A
    # cross-sectional score is demeaned each day; a shift does nothing to it.)
    score_bias: float = 0.0

    @property
    def root(self) -> Path:
        from alpha_research.planted.harness import planted_runs_root

        return planted_runs_root() / self.name


def path_seed(cfg: StudyConfig, universe: str, rep: int) -> int:
    return cfg.seed + 1000 * (zlib.crc32(universe.encode()) % 997) + rep


def plant_seed(cfg: StudyConfig, rep: int) -> int:
    """The seed of the planted score's own noise.

    The default study seed keeps ``rep`` (the UP-8 draws reproduce). Any other study seed
    moves the score noise along with the market path, so a study run to confirm a choice
    made on an earlier one shares no draw with it (UP-26).
    """
    return rep if cfg.seed == DEFAULT_SEED else cfg.seed * 1000 + rep


# ---------------------------------------------------------------------------
# Calibration (cached)
# ---------------------------------------------------------------------------


def _calibrate_one(args) -> Tuple[str, Dict[str, Any]]:
    universe, scope, ic, half_life, n_pilots = args
    from alpha_research.planted.market import MarketModel
    from alpha_research.planted.plant import calibrate

    cal = calibrate(
        MarketModel.for_universe(universe),
        scope,
        ic,
        half_life=half_life,
        n_pilots=n_pilots,
    )
    return cal_key(universe, scope, ic), cal


def cal_key(universe: str, scope: str, ic: float) -> str:
    return f"{universe}|{scope}|{ic:.3f}"


def calibration(
    cfg: StudyConfig, pool: Optional[ProcessPoolExecutor] = None
) -> Dict[str, Any]:
    path = cfg.root / "calibration.json"
    cached = json.loads(path.read_text()) if path.exists() else {}
    todo = [
        (u, s, ic, cfg.half_life, cfg.n_pilots)
        for u in cfg.universes
        for s in cfg.scopes
        for ic in cfg.ics
        if cal_key(u, s, ic) not in cached
    ]
    if todo:
        results = (
            pool.map(_calibrate_one, todo)
            if pool is not None
            else map(_calibrate_one, todo)
        )
        for key, cal in results:
            cached[key] = cal
            logging.info("calibrated %s: k=%.5f", key, cal["k"])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cached, indent=1))
    return cached


# ---------------------------------------------------------------------------
# One job: one universe, one replicate
# ---------------------------------------------------------------------------

BIAS_STAGES = ("screen", "review")  # what a long-biased study may run


def with_bias(p: Any, bias: float) -> Any:
    """``p`` with its time-series score shifted up by ``bias`` (UP-26). The planted push is
    untouched, so the edge, if any, is the same; a cross-sectional plant comes back as is.
    """
    if not bias or p.scope != "time_series":
        return p
    return replace(p, score=p.score + bias)


def run_job(
    cfg: StudyConfig, universe: str, rep: int, cal: Dict[str, Any]
) -> List[Dict]:
    import warnings

    warnings.filterwarnings("ignore")
    logging.disable(logging.WARNING)
    from alpha_research.planted import harness as H
    from alpha_research.planted.market import MarketModel, sim_dates
    from alpha_research.planted.plant import plant
    from alpha_research.signals.screen import embargo_cutoff

    clock = embargo_cutoff()
    config = H.candidate_config(cfg.rules) if cfg.rules else None
    series_dir = (cfg.root / "series") if cfg.save_series else None
    model = MarketModel.for_universe(universe)
    seed = path_seed(cfg, universe, rep)
    path = model.simulate(sim_dates(clock), seed=seed)
    sandbox = H.Sandbox.create(cfg.root / "work" / f"{universe}_{rep:03d}")
    strengths = (0.0,) + tuple(cfg.ics) if rep < cfg.reps else (0.0,)
    rows: List[Dict] = []
    for scope in cfg.scopes:
        for ic in strengths:
            k = 0.0 if ic == 0 else cal[cal_key(universe, scope, ic)]["k"]
            base = {
                "universe": universe,
                "scope": scope,
                "target_ic": ic,
                "k": k,
                "rep": rep,
                "seed": seed,
                "n_instruments": len(path.tickers),
            }
            label = f"{universe}_{scope[:2]}_{int(ic * 1000):03d}_{rep:03d}"
            kw = dict(half_life=cfg.half_life, seed=plant_seed(cfg, rep))
            p = with_bias(plant(path, scope, k, **kw), cfg.score_bias)
            if cfg.score_bias:
                base["score_bias"] = cfg.score_bias
            stages = []
            if "screen" in cfg.stages:
                stages.append(
                    lambda: H.run_screen(
                        path,
                        p,
                        sandbox,
                        clock=clock,
                        label=label,
                        series_dir=series_dir,
                        config=config,
                    )
                )
            if "condition" in cfg.stages:
                pc = plant(
                    path,
                    scope,
                    k,
                    conditional=True,
                    regime_duration=cfg.regime_duration,
                    **kw,
                )
                stages.append(
                    lambda pc=pc: H.run_condition(
                        path, pc, sandbox, clock=clock, label=label
                    )
                )
            if rep < cfg.review_reps:
                if "review" in cfg.stages:
                    stages.append(
                        lambda: H.run_review(
                            path,
                            p,
                            sandbox,
                            label=label,
                            series_dir=series_dir,
                            config=config,
                        )
                    )
                if "pnl" in cfg.stages:
                    stages.append(lambda: H.pnl_check(path, p))
            for fn in stages:
                t0 = time.time()
                try:
                    out = fn()
                except (
                    Exception
                ) as exc:  # noqa: BLE001 — one failed stage is a data point
                    out = {
                        "stage": "error",
                        "error": f"{type(exc).__name__}: {exc}",
                        "trace": traceback.format_exc(limit=3),
                    }
                rows.append({**base, **out, "secs": round(time.time() - t0, 2)})
    import shutil

    shutil.rmtree(sandbox.root, ignore_errors=True)
    sandbox.session.close()
    return rows


def _job(args):
    return run_job(*args)


def jobs(cfg: StudyConfig) -> List[Tuple[str, int]]:
    return [(u, r) for r in range(cfg.null_reps) for u in cfg.universes]


def run(cfg: StudyConfig, *, max_jobs: Optional[int] = None) -> Path:
    """Run (or resume) the study; returns the ``results.jsonl`` path."""
    if cfg.score_bias and not set(cfg.stages) <= set(BIAS_STAGES):
        raise ValueError(
            f"a long-biased study runs {BIAS_STAGES} only (the conditional plant and the "
            f"P&L truth check are built for the unshifted score), got {cfg.stages}"
        )
    root = cfg.root
    root.mkdir(parents=True, exist_ok=True)
    (root / "SIMULATED.txt").write_text(BANNER + "\n")
    (root / "config.json").write_text(json.dumps(asdict(cfg), indent=1))
    if (
        cfg.rules
    ):  # the candidate block the study was judged under, kept with its results
        (root / "gate_rules.yaml").write_text(Path(cfg.rules).read_text())
    out = root / "results.jsonl"
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            r = json.loads(line)
            done.add((r["universe"], r["rep"]))
    todo = [j for j in jobs(cfg) if j not in done]
    if max_jobs is not None:
        todo = todo[:max_jobs]
    with ProcessPoolExecutor(max_workers=cfg.workers) as pool:
        cal = calibration(cfg, pool)
        futures = {pool.submit(_job, (cfg, u, r, cal)): (u, r) for u, r in todo}
        n = 0
        t0 = time.time()
        for fut in as_completed(futures):
            u, r = futures[fut]
            try:
                rows = fut.result()
            except Exception as exc:  # noqa: BLE001
                logging.error("job %s/%d failed: %s", u, r, exc)
                continue
            with out.open("a") as fh:
                for row in rows:
                    fh.write(
                        json.dumps({"simulated": True, **row}, default=_json) + "\n"
                    )
            n += 1
            logging.info(
                "%d/%d jobs (%s rep %d) %.0fs", n, len(todo), u, r, time.time() - t0
            )
    return out


def _json(o):
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    return str(o)


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------


def load(path: Path) -> pd.DataFrame:
    return pd.DataFrame(
        [json.loads(x) for x in Path(path).read_text().splitlines() if x]
    )


def wilson(k: int, n: int, z: float = 1.96) -> Tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def screen_pass_at(df: pd.DataFrame, n_trials: int) -> pd.Series:
    """Would-pass at another honest ``n_trials``: BH with one real p and n-1 pads of 1
    gives ``min(1, p * n)``; the other checks do not depend on the count."""
    fdr = (df["p"].astype(float) * n_trials).clip(upper=1.0) <= df["p_max"].astype(
        float
    )
    out = fdr & df["baselines_pass"].astype(bool) & df["half_life_pass"].astype(bool)
    if "nonoverlap_pass" in df:  # a later screen rule set's fourth check (UP-26)
        out &= df["nonoverlap_pass"].map(lambda v: True if pd.isna(v) else bool(v))
    return out


def summarise(df: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    keys = ["universe", "scope", "target_ic"]
    out: Dict[str, pd.DataFrame] = {}

    s = df[df.stage == "screen"].copy()
    if len(s):
        s["pass_n3"] = screen_pass_at(s, 3)
        s["pass_n7"] = screen_pass_at(s, 7)
        # What-ifs for the report (descriptive only; the screen's rule is unchanged):
        # (a) baselines judged by spanning alpha alone, without the raw-IC comparison;
        # (b) the incremental IC (signal residualised on the baselines) as the test.
        span_ok = s["baseline_span_t"].apply(
            lambda d: all(v is None or v > 0 for v in (d or {}).values())
        )
        s["whatif_span_only"] = (
            s["fdr_pass"].astype(bool) & span_ok & s["half_life_pass"]
        )
        s["whatif_incremental"] = (
            s["incremental_p"].astype(float) <= s["p_max"].astype(float)
        ) & s["half_life_pass"].astype(bool)
        g = s.groupby(keys)
        tab = g.agg(
            n=("would_pass", "size"),
            ic_achieved=("ic", "mean"),
            ic_sd=("ic", "std"),
            t_median=("tstat", "median"),
            power=("would_pass", "mean"),
            power_n3=("pass_n3", "mean"),
            power_n7=("pass_n7", "mean"),
            whatif_span_only=("whatif_span_only", "mean"),
            whatif_incremental=("whatif_incremental", "mean"),
            incremental_ic=("incremental_ic", "mean"),
            fdr_ok=("fdr_pass", "mean"),
            baselines_ok=("baselines_pass", "mean"),
            half_life_ok=("half_life_pass", "mean"),
            sharpe_signal=("sharpe_signal_net", "median"),
            sharpe_long_only=("sharpe_long_only_net", "median"),
            sharpe_ew=("sharpe_equal_weight", "median"),
        )
        for b in ("equal_weight", "inverse_vol", "momentum_12_1"):
            s[f"fail_{b}"] = s["baselines_failed"].apply(lambda x, b=b: b in (x or []))
            s[f"bic_{b}"] = s["baseline_ic"].apply(lambda d, b=b: (d or {}).get(b))
        tab = tab.join(
            s.groupby(keys)[
                [f"fail_{b}" for b in ("equal_weight", "inverse_vol", "momentum_12_1")]
            ].mean()
        ).join(
            s.groupby(keys)[
                [f"bic_{b}" for b in ("equal_weight", "inverse_vol", "momentum_12_1")]
            ].median()
        )
        lo_hi = g["would_pass"].agg(lambda x: wilson(int(x.sum()), len(x)))
        tab["power_lo"] = lo_hi.apply(lambda t: t[0])
        tab["power_hi"] = lo_hi.apply(lambda t: t[1])
        out["screen"] = tab.reset_index()

    c = df[df.stage == "condition"].copy()
    if len(c):
        c["pass_n3"] = ((c["p"].astype(float) * 3).clip(upper=1) <= c["p_max"]) & c[
            "improves"
        ]
        g = c.groupby(keys)
        tab = g.agg(
            n=("would_pass", "size"),
            delta_ic=("delta_ic", "mean"),
            ic_ungated=("ic_ungated", "mean"),
            ic_gated=("ic_gated", "mean"),
            t_median=("tstat", "median"),
            power=("would_pass", "mean"),
            power_n3=("pass_n3", "mean"),
        )
        lo_hi = g["would_pass"].agg(lambda x: wilson(int(x.sum()), len(x)))
        tab["power_lo"] = lo_hi.apply(lambda t: t[0])
        tab["power_hi"] = lo_hi.apply(lambda t: t[1])
        out["condition"] = tab.reset_index()

    r = df[df.stage == "review"].copy()
    if len(r):
        for gate in (
            "psr",
            "dsr",
            "minbtl",
            "cost_survival",
            "correlation",
            "spanning_alpha",
        ):
            r[f"g_{gate}"] = r["gates"].apply(
                lambda d, gate=gate: bool((d or {}).get(gate))
            )
        r["killed"] = r["kills"].apply(lambda d: any((d or {}).values()))
        for kname in ("standalone_sharpe", "max_drawdown"):
            r[f"k_{kname}"] = r["kills"].apply(
                lambda d, kname=kname: bool((d or {}).get(kname))
            )
        for n in ("10", "30"):
            r[f"dsr{n}_ok"] = r["dsr_at_n_trials"].apply(
                lambda d, n=n: bool(((d or {}).get(n) or 0) >= 0.95)
            )
        r["replay_gap"] = r["replay"].apply(lambda d: (d or {}).get("sharpe_gap"))
        r["reconciled"] = r["reconciliation"].apply(
            lambda d: bool((d or {}).get("reconciled"))
        )
        g = r.groupby(keys)
        out["review"] = g.agg(
            n=("would_pass", "size"),
            power=("would_pass", "mean"),
            sharpe=("sharpe", "median"),
            baseline_sharpe=("baseline_sharpe", "median"),
            max_dd=("max_drawdown", "median"),
            psr_ok=("g_psr", "mean"),
            dsr_ok=("g_dsr", "mean"),
            dsr10_ok=("dsr10_ok", "mean"),
            dsr30_ok=("dsr30_ok", "mean"),
            spanning_ok=("g_spanning_alpha", "mean"),
            killed=("killed", "mean"),
            kill_sharpe=("k_standalone_sharpe", "mean"),
            kill_dd=("k_max_drawdown", "mean"),
            replay_gap=("replay_gap", "median"),
            reconciled=("reconciled", "mean"),
        ).reset_index()

    p = df[df.stage == "pnl"].copy()
    if len(p):
        g = p.groupby(["universe", "scope"])
        out["pnl"] = g.agg(
            n=("weights_match", "size"),
            weights_match=("weights_match", "mean"),
            max_abs_daily_diff=("max_abs_daily_diff", "max"),
            z_mean=("z_realized_vs_expected", "mean"),
            z_sd=("z_realized_vs_expected", "std"),
            planted_ann=("planted_ann", "mean"),
        ).reset_index()
        # the noise gap is the same at every strength of one path: count each path once
        z = p.drop_duplicates(["universe", "scope", "rep"])[
            "z_realized_vs_expected"
        ].dropna()
        out["pnl_z"] = pd.DataFrame(
            [
                {
                    "n": len(z),
                    "mean": z.mean(),
                    "sd": z.std(),
                    "share_abs_gt_2": (z.abs() > 2).mean(),
                }
            ]
        )

    e = df[df.stage == "error"]
    out["errors"] = (
        e.groupby(["universe", "scope"])["error"].agg(["size", "first"]).reset_index()
        if len(e)
        else pd.DataFrame()
    )
    out["detectable"] = detectable(out)
    return out


def detectable(tabs: Dict[str, pd.DataFrame], level: float = 0.8) -> pd.DataFrame:
    """Smallest planted IC with power >= ``level`` at each stage, universe and scope."""
    rows = []
    for stage in ("screen", "condition", "review"):
        t = tabs.get(stage)
        if t is None or not len(t):
            continue
        for (u, s), grp in t[t.target_ic > 0].groupby(["universe", "scope"]):
            hit = grp[grp.power >= level].target_ic
            null = t[(t.universe == u) & (t.scope == s) & (t.target_ic == 0)]
            rows.append(
                {
                    "stage": stage,
                    "universe": u,
                    "scope": s,
                    "smallest_ic_80pct": float(hit.min()) if len(hit) else None,
                    "false_positive_rate": float(null.power.iloc[0])
                    if len(null)
                    else None,
                }
            )
    return pd.DataFrame(rows)


def judged_under(cfg: StudyConfig) -> str:
    """One sentence naming the candidate rule sets a study was judged under (UP-26), from
    the block ``run`` kept beside its results; empty for a study under the repo's config.
    """
    path = cfg.root / "gate_rules.yaml"
    if not path.exists():
        return ""
    import yaml

    block = yaml.safe_load(path.read_text()) or {}
    block = block.get("gate_rules", block)
    current = {
        kind: (block.get(kind) or {}).get("current", 1) for kind in ("screen", "review")
    }
    return (
        " Judged under the candidate gate rules kept beside the results "
        f"(`gate_rules.yaml`: screen rule set {current['screen']}, review rule set "
        f"{current['review']}), not under the rules in force."
    )


def render(tabs: Dict[str, pd.DataFrame], cfg: StudyConfig) -> str:
    """The generated results file (tables only; the plain-language report is separate)."""

    def md(df: pd.DataFrame, floatfmt: str = ".3f") -> str:
        if df is None or not len(df):
            return "_none_\n"
        return df.to_markdown(index=False, floatfmt=floatfmt) + "\n"

    parts = [
        f"# UP-8 planted-signal study — generated tables (`{cfg.name}`)",
        "",
        f"> **{BANNER}**",
        "",
        f"Generated {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC by "
        "`python -m alpha_research.planted report`. Config: "
        f"{cfg.reps} replicates per strength, {cfg.null_reps} of the null, "
        f"{cfg.review_reps} reviewed; signal half-life {cfg.half_life:g} sessions; "
        f"conditional regime spell {cfg.regime_duration:g} sessions. `power` = share of "
        "runs whose checks all pass (the verdict a recorded run would get); "
        "`target_ic = 0` rows are the false-positive rate." + judged_under(cfg),
        "",
        "## Smallest planted IC detected 80 % of the time",
        md(tabs.get("detectable")),
        "## Quick screen",
        md(tabs.get("screen")),
        "## Conditional gate (in-regime IC = target; the gate's delta IC is about half)",
        md(tabs.get("condition")),
        "## Review (sweep mode, n_trials = 1; DSR also shown at 10 and 30 trials)",
        md(tabs.get("review")),
        "## P&L truth check",
        md(tabs.get("pnl"), ".3g"),
        md(tabs.get("pnl_z")),
        "## Errors",
        md(tabs.get("errors")),
    ]
    return "\n".join(parts)


def report(cfg: StudyConfig, out_md: Optional[Path] = None) -> Path:
    df = load(cfg.root / "results.jsonl")
    tabs = summarise(df)
    for name, t in tabs.items():
        if t is not None and len(t):
            t.to_csv(cfg.root / f"summary_{name}.csv", index=False)
    text = render(tabs, cfg)
    out_md = Path(out_md or cfg.root / "RESULTS.md")
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(text)
    return out_md


# ---------------------------------------------------------------------------
# The pass-probability table of a screen rule set in force (UP-26)
# ---------------------------------------------------------------------------

RULE_SET_POWER_COLUMNS = (
    "universe",
    "scope",
    "target_ic",
    "n",
    "ic_achieved",
    "ic_sd",
    "t_median",
    "power",
    "power_lo",
    "power_hi",
    "power_n3",
    "power_n7",
    "fdr_ok",
    "baselines_ok",
    "half_life_ok",
    "nonoverlap_ok",
)


def saved_config(name: str) -> StudyConfig:
    """The config a study was run with (``config.json`` beside its results)."""
    path = StudyConfig(name=name).root / "config.json"
    if not path.exists():
        raise ValueError(f"{name}: no saved study ({path.name} is missing)")
    raw = json.loads(path.read_text())
    known = {f.name for f in fields(StudyConfig)}
    return StudyConfig(
        **{
            k: tuple(v) if isinstance(v, list) else v
            for k, v in raw.items()
            if k in known
        }
    )


def _sha256(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def _cost_settings(rules) -> list:
    """Rows for how a rule set costs its books (UP-29); none for sets 1 and 2."""
    rows = []
    if rules.no_trade_band is not None:
        rows.append(
            ("no-trade band, share of an equal slot", f"{rules.no_trade_band:g}")
        )
    if rules.cost_model != "flat":
        rows += [
            ("cost model", rules.cost_model),
            ("cost floor, bp one way", f"{rules.cost_floor_bps:g}"),
            (
                "cost of an ETF missing from the table, bp",
                f"{rules.cost_missing_bps:g}",
            ),
        ]
    if rules.cost_stress_multiple is not None:
        rows.append(
            ("cost-stress line (shown, not gated)", f"{rules.cost_stress_multiple:g}x")
        )
    return rows


def rule_set_power(
    names: Sequence[str],
    version: int,
    out_md: Path,
    rules_path: Optional[str | Path] = None,
) -> Path:
    """Write the quick-screen pass-probability table of screen rule set ``version``.

    Read from saved studies whose screens were judged under that rule set: no screen runs
    again, so the table is the verdicts those runs got, in the layout of the UP-8 results.
    Since DX165 (2026-12-21) no pass chance is read off it before a trial: it documents how
    a rule set judges simulated markets. Refused: a rule set factory_config.yaml does not define; a study
    judged under other values than the config's (the block kept beside its results, the
    rule set and the p limit on every screen row); a long-biased study (the table is for
    the zero-mean score, as the UP-8 one); a study with missing screen runs; two studies
    covering the same universe and scope. The output has no timestamp: the same studies
    give the same bytes.

    ``rules_path``: a candidate ``gate_rules`` block (UP-29) that defines the rule set
    before the config does; the table then says it was judged under the candidate, and
    it stands for the config's set only once the config holds the same values.
    """
    from alpha_research.factory.config import load_factory_config
    from alpha_research.planted import harness as H

    live = H.candidate_config(rules_path) if rules_path else load_factory_config()
    where = (
        f"the candidate block `{Path(rules_path).as_posix()}`"
        if rules_path
        else "factory_config.yaml"
    )
    if version not in live.rule_set_versions("screen"):
        raise ValueError(
            f"{where} defines no screen rule set {version} "
            f"(defined: {live.rule_set_versions('screen')})"
        )
    rules = live.screen_rules(version)
    frames, sources, owner = [], [], {}
    for name in names:
        cfg = saved_config(name)
        if cfg.score_bias:
            raise ValueError(
                f"{name}: a long-biased study (score_bias {cfg.score_bias:g}); the table "
                "is for the zero-mean score"
            )
        kept = cfg.root / "gate_rules.yaml"
        judged = "the repo config at run time"
        if kept.exists():
            try:
                kept_rules = H.candidate_config(kept).screen_rules(version)
            except Exception as exc:  # noqa: BLE001 - the kept block has no such set
                raise ValueError(
                    f"{name}: the rules kept beside it define no screen rule set "
                    f"{version} ({exc})"
                ) from exc
            if kept_rules != rules:
                raise ValueError(
                    f"{name}: judged under {kept_rules}, but {where} "
                    f"defines screen rule set {version} as {rules}"
                )
            judged = (
                f"`gate_rules.yaml` kept beside the results, sha256 `{_sha256(kept)}`"
            )
        results = cfg.root / "results.jsonl"
        df = load(results)
        s = df[df.stage == "screen"].copy() if len(df) else df
        if not len(s):
            raise ValueError(f"{name}: no screen rows")
        declared = (
            pd.to_numeric(s["gate_rules"], errors="coerce").fillna(1).astype(int)
            if "gate_rules" in s
            else pd.Series(1, index=s.index)
        )
        if set(declared) != {version}:
            raise ValueError(
                f"{name}: screens judged under rule set(s) {sorted(set(declared))}, "
                f"not {version}"
            )
        for universe in cfg.universes:
            for scope in cfg.scopes:
                cell = s[(s.universe == universe) & (s.scope == scope)]
                p_max = rules.p_max(scope, live.quick_screen_p_max())
                if not np.allclose(cell["p_max"].astype(float), p_max):
                    raise ValueError(
                        f"{name}: {universe} / {scope} was judged at a p limit other "
                        f"than {p_max:g}"
                    )
                got = {
                    round(float(ic), 6): int(n)
                    for ic, n in cell.groupby("target_ic").size().items()
                }
                want = {0.0: cfg.null_reps}
                want.update({round(float(ic), 6): cfg.reps for ic in cfg.ics})
                if got != want:
                    raise ValueError(
                        f"{name}: {universe} / {scope} is incomplete: screen runs per "
                        f"planted IC {got}, the study's config asks for {want}"
                    )
                if (universe, scope) in owner:
                    raise ValueError(
                        f"{universe} / {scope} is in both {owner[(universe, scope)]} "
                        f"and {name}"
                    )
                owner[(universe, scope)] = name
        frames.append(s)
        sources.append(
            {
                "study": name,
                "scopes": ", ".join(cfg.scopes),
                "universes": ", ".join(cfg.universes),
                "seed": cfg.seed,
                "runs per planted IC": cfg.reps,
                "runs with no edge": cfg.null_reps,
                "signal half-life": f"{cfg.half_life:g}",
                "results.jsonl sha256": f"`{_sha256(results)}`",
                "judged under": judged,
            }
        )
    s = pd.concat(frames, ignore_index=True)
    keys = ["universe", "scope", "target_ic"]
    tab = summarise(s)["screen"]
    columns = list(RULE_SET_POWER_COLUMNS)
    if rules.nonoverlap_tstat_min is None:
        columns.remove("nonoverlap_ok")  # the rule set has no such check
    else:
        s["nonoverlap_ok"] = s["nonoverlap_pass"].map(bool)
        tab = tab.merge(
            s.groupby(keys)["nonoverlap_ok"].mean().reset_index(), on=keys, how="left"
        )
    tab = tab[columns].sort_values(keys).reset_index(drop=True)
    for col in columns[2:]:
        tab[col] = pd.to_numeric(tab[col])

    p_ts = rules.p_max("time_series", live.quick_screen_p_max())
    p_xs = rules.p_max("cross_sectional", live.quick_screen_p_max())
    settings = pd.DataFrame(
        [
            ("BH-adjusted p limit, time series", f"{p_ts:g}"),
            ("BH-adjusted p limit, cross-sectional", f"{p_xs:g}"),
            ("baseline rule, time series", rules.baseline_rule("time_series")),
            (
                "minimum spanning-alpha t, time series",
                f"{rules.spanning_min_tstat('time_series'):g}",
            ),
            ("baseline rule, cross-sectional", rules.baseline_rule("cross_sectional")),
            ("IC t-stat method", rules.ic_tstat_method),
            (
                "minimum t of the non-overlapping subsample",
                (
                    "not a pass condition"
                    if rules.nonoverlap_tstat_min is None
                    else f"{rules.nonoverlap_tstat_min:g}"
                ),
            ),
        ]
        + _cost_settings(rules),
        columns=["setting", "value"],
    )
    names_arg = " ".join(names) + (
        f" --rules {Path(rules_path).as_posix()}" if rules_path else ""
    )
    parts = [
        f"# Quick-screen pass probability under gate rule set {version}: generated table",
        "",
        f"> **{BANNER}**",
        "",
        "Generated by `python -m alpha_research.planted rule-set-power --rule-set "
        f"{version} --names {names_arg} --out <this file>` from the saved studies listed "
        "below. No screen was run again: each row is the verdict the simulated runs got "
        "when they were judged under this rule set. The same studies give the same file, "
        "byte for byte.",
        "",
        "The research lead reads the `## Quick screen` table for a `signal.yaml` that "
        f"declares `gate_rules: {version}` (`alpha_research/lead/prior.py`). A spec under "
        "rule set 1 and every conditional test are read on "
        "`UP-8_planted_signal_results.md`: the conditional test has no rule sets.",
        "",
        *(
            [
                f"Judged under {where}, before the config defines rule set {version}: the "
                "table stands for the config's rule set only while the config holds the "
                "same values (`tests/unit/test_up29_rule_set_3.py` checks it).",
                "",
            ]
            if rules_path
            else []
        ),
        f"## Rule set {version} as {where} defines it",
        settings.to_markdown(index=False) + "\n",
        "## Studies",
        pd.DataFrame(sources).to_markdown(index=False) + "\n",
        "## Reading the table",
        "",
        "- `power`: the share of simulated runs that pass every check of the rule set "
        "at an honest `n_trials` of 1, which is the verdict a recorded run would get. "
        "`power_lo` and `power_hi` are its 95 % Wilson interval. `power_n3` and "
        "`power_n7` are the same share at 3 and 7 trials.",
        "- `target_ic = 0` rows: a score with no edge. Their `power` is the false-pass "
        "rate.",
        "- `fdr_ok`, `baselines_ok`, `half_life_ok`"
        + ("" if rules.nonoverlap_tstat_min is None else ", `nonoverlap_ok`")
        + ": the share of runs that pass each check on its own.",
        "- The planted score has zero mean, as in the UP-8 table. Scores that are long "
        "most of the time, with and without skill, are in "
        "`UP-26_gate_settings_calibration.md`.",
        "",
        "## Quick screen",
        tab.to_markdown(index=False, floatfmt=".3f") + "\n",
    ]
    out_md = Path(out_md)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(parts))
    return out_md


__all__ = [
    "ICS",
    "RULE_SET_POWER_COLUMNS",
    "SCOPES",
    "StudyConfig",
    "calibration",
    "detectable",
    "judged_under",
    "report",
    "rule_set_power",
    "run",
    "run_job",
    "saved_config",
    "screen_pass_at",
    "summarise",
    "with_bias",
]
