"""CLI for the UP-8 planted-signal harness (simulated data only).

    python -m alpha_research.planted fit                      # refit market moments from the lake
    python -m alpha_research.planted calibrate [--name N]     # k for each target IC (cached)
    python -m alpha_research.planted run [--name N] [--reps R] [--null-reps R0]
                                         [--review-reps RR] [--workers W] [--max-jobs J]
                                         [--stages screen ...] [--half-life D] [--save-series]
                                         [--rules candidate_gate_rules.yaml] [--seed S]
                                         [--scopes time_series ...] [--score-bias B] [--ics 0.02 ...]
    python -m alpha_research.planted report [--name N] [--out PATH]
    python -m alpha_research.planted rule-set-power --rule-set N --names STUDY [STUDY ...] --out PATH
                                         [--rules candidate_gate_rules.yaml]
                                         # pass-probability table of a screen rule set in force,
                                         # from saved studies judged under it (no trial gate reads it, DX165)

Nothing here records a trial, writes the signal or trial ledger, registers in the pool or
enters the research index; outputs go to data/planted_runs/<name>/ beside SIMULATED.txt.
"""

from __future__ import annotations

import argparse
import logging
import sys

from alpha_research.planted.marker import BANNER


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m alpha_research.planted", description=BANNER
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fit", help="refit market moments (before the embargo cutoff)")
    for name in ("calibrate", "run", "report"):
        p = sub.add_parser(name)
        p.add_argument("--name", default="up8_v2")
        p.add_argument("--reps", type=int, default=40)
        p.add_argument("--null-reps", type=int, default=100)
        p.add_argument("--review-reps", type=int, default=12)
        p.add_argument("--workers", type=int, default=6)
        p.add_argument("--universes", nargs="*", default=None)
        p.add_argument("--stages", nargs="*", default=None)
        p.add_argument("--half-life", type=float, default=None)
        if name == "run":
            p.add_argument("--max-jobs", type=int, default=None)
            p.add_argument(
                "--seed",
                type=int,
                default=None,
                help="another study seed: fresh market paths and fresh score noise",
            )
            p.add_argument("--save-series", action="store_true")
            p.add_argument("--scopes", nargs="*", default=None)
            p.add_argument(
                "--ics", nargs="*", type=float, default=None, help="planted ICs (> 0)"
            )
            p.add_argument(
                "--score-bias",
                type=float,
                default=None,
                help="shift every time-series score up by this many standard deviations: "
                "with no planted edge, a long-biased score without timing skill",
            )
            p.add_argument(
                "--rules",
                default=None,
                help="YAML with a candidate gate_rules block to judge the study under",
            )
        if name == "report":
            p.add_argument("--out", default=None)
    p = sub.add_parser(
        "rule-set-power",
        help="pass-probability table of a screen rule set in force, from saved studies",
    )
    p.add_argument("--rule-set", type=int, required=True)
    p.add_argument("--names", nargs="+", required=True, help="saved studies")
    p.add_argument("--out", required=True)
    p.add_argument(
        "--rules",
        default=None,
        help="candidate gate_rules YAML that defines the rule set (before the config does)",
    )
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    print(BANNER, file=sys.stderr)

    if a.cmd == "rule-set-power":
        from alpha_research.planted import study

        try:
            out = study.rule_set_power(a.names, a.rule_set, a.out, a.rules)
        except ValueError as exc:
            print(f"ERROR: {exc}")
            return 1
        print(f"wrote {out}")
        return 0

    if a.cmd == "fit":
        from alpha_research.planted.market import fit_moments
        from alpha_research.planted.universes import fit_tickers

        out = fit_moments(fit_tickers())
        print(f"wrote {out}")
        return 0

    from alpha_research.planted import study

    kw = dict(
        name=a.name,
        reps=a.reps,
        null_reps=max(a.null_reps, a.reps),
        review_reps=a.review_reps,
        workers=a.workers,
    )
    if a.universes:
        kw["universes"] = tuple(a.universes)
    if a.stages:
        kw["stages"] = tuple(a.stages)
    if a.half_life:
        kw["half_life"] = a.half_life
    if getattr(a, "save_series", False):
        kw["save_series"] = True
    if getattr(a, "rules", None):
        kw["rules"] = a.rules
    if getattr(a, "seed", None) is not None:
        kw["seed"] = a.seed
    if getattr(a, "scopes", None):
        kw["scopes"] = tuple(a.scopes)
    if getattr(a, "ics", None):
        kw["ics"] = tuple(a.ics)
    if getattr(a, "score_bias", None):
        kw["score_bias"] = a.score_bias
    cfg = study.StudyConfig(**kw)
    if a.cmd == "calibrate":
        from concurrent.futures import ProcessPoolExecutor

        with ProcessPoolExecutor(max_workers=cfg.workers) as pool:
            cal = study.calibration(cfg, pool)
        for k, v in sorted(cal.items()):
            print(
                f"{k:40s} k={v['k']:.5f} ic={v['pilot_ic']:.4f} spread={v.get('k_spread', 0):.5f}"
            )
        return 0
    if a.cmd == "run":
        print(f"results: {study.run(cfg, max_jobs=a.max_jobs)}")
        return 0
    print(f"wrote {study.report(cfg, a.out)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
