"""One-call review CLI.

Usage (from repo root, PYTHONPATH=.):

    python -m alpha_research.review run alpha_research/research/pool/<id>/manifest.yaml
    python -m alpha_research.review run <manifest> --force --no-tearsheet
    python -m alpha_research.review run <manifest> --sweep --workers 4
    python -m alpha_research.review report <run_id> --out <strategy_folder>
    python -m alpha_research.review report-pro <run_id> --out <strategy_folder>
    python -m alpha_research.review diagnose <run_id>   # placebo + crisis table (UP-23; not a trial)
"""

from __future__ import annotations

import argparse
import json
import sys

from alpha_research.backtests.reporting.professional_report import (
    render_professional_report,
)
from alpha_research.backtests.reporting.report import render_backtest_report
from alpha_research.backtests.run_manager import DEFAULT_RUN_ROOT
from alpha_research.review.pipeline import run_review


def _require_thesis(path: str) -> None:
    """Refuse a review of a manifest without a thesis block (DX16)."""
    from alpha_research.backtests.strategies.manifest import load_manifest
    from alpha_research.signals.thesis import ThesisMissing, require_thesis

    try:
        require_thesis(load_manifest(path), path)
    except ThesisMissing as exc:
        raise SystemExit(str(exc)) from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="alpha_research.review")
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="Run the full review battery for a manifest")
    p_run.add_argument("manifest", help="Path to manifest.yaml")
    p_run.add_argument(
        "--force", action="store_true", help="Proceed past a failing data QC report"
    )
    p_run.add_argument(
        "--no-tearsheet", action="store_true", help="Skip the QuantStats HTML report"
    )
    p_run.add_argument(
        "--no-register", action="store_true", help="Do not touch the strategy pool"
    )
    p_run.add_argument(
        "--final",
        action="store_true",
        help="Final run: unlock the embargo window (once per spec version)",
    )
    p_run.add_argument(
        "--over-cap-reason",
        default=None,
        help="Audited reason to exceed the per-version iteration cap",
    )
    p_run.add_argument(
        "--sweep",
        action="store_true",
        help="Fast mode: same gates and ledger row, no reports or pool (still a trial)",
    )
    p_run.add_argument(
        "--workers",
        type=int,
        default=None,
        help="Processes for parameter reruns (default: auto, only when they are slow)",
    )
    p_run.add_argument(
        "--output-dir", default=DEFAULT_RUN_ROOT, help="Run artifact root"
    )

    p_rep = sub.add_parser(
        "report",
        help="Render the chart-embedded backtest report (artifact 02) from a run bundle",
    )
    p_rep.add_argument("run_id", help="Run bundle id under the run root")
    p_rep.add_argument(
        "--out",
        default=None,
        help="Destination dir (e.g. the strategy folder); default: the run bundle dir",
    )
    p_rep.add_argument(
        "--filename",
        default="02_BACKTEST_REPORT.md",
        help="Report filename written into --out",
    )
    p_rep.add_argument("--run-root", default=DEFAULT_RUN_ROOT, help="Run artifact root")

    p_pro = sub.add_parser(
        "report-pro",
        help="Render the professional, presentation-grade report (artifact 03) from a run bundle",
    )
    p_pro.add_argument("run_id", help="Run bundle id under the run root")
    p_pro.add_argument(
        "--out",
        default=None,
        help="Destination dir (e.g. the strategy folder); default: the run bundle dir",
    )
    p_pro.add_argument(
        "--filename",
        default="03_PROFESSIONAL_REPORT.md",
        help="Report filename written into --out",
    )
    p_pro.add_argument("--run-root", default=DEFAULT_RUN_ROOT, help="Run artifact root")

    p_dia = sub.add_parser(
        "diagnose",
        help="Placebo + crisis-window table for a saved run (UP-23, DX43; never a trial)",
    )
    p_dia.add_argument("run_id", help="Run bundle id under the run root")
    p_dia.add_argument("--run-root", default=DEFAULT_RUN_ROOT, help="Run artifact root")
    p_dia.add_argument(
        "--reps", type=int, default=200, help="Placebo rotations (default 200)"
    )

    args = parser.parse_args(argv)

    if args.command == "run":
        _require_thesis(args.manifest)  # DX16: every trial states its economics first
        result = run_review(
            args.manifest,
            output_dir=args.output_dir,
            force=args.force,
            tearsheet=not args.no_tearsheet,
            register=not args.no_register,
            final=args.final,
            over_cap_reason=args.over_cap_reason,
            sweep=args.sweep,
            workers=args.workers,
        )
        print(
            json.dumps(
                {
                    "run_id": result["run_id"],
                    "verdict": result["verdict"],
                    "qc_status": result["qc_status"],
                    "sharpe_ratio": result["metrics"]["sharpe_ratio"],
                    "seconds": result["timings"]["total_s"],
                    "artifacts": result["artifacts"],
                },
                indent=2,
            )
        )
        return 0

    if args.command == "report":
        info = render_backtest_report(
            args.run_id,
            run_root=args.run_root,
            out_dir=args.out,
            filename=args.filename if args.out else "report.md",
        )
        print(json.dumps(info, indent=2))
        return 0

    if args.command == "report-pro":
        info = render_professional_report(
            args.run_id,
            run_root=args.run_root,
            out_dir=args.out,
            filename=args.filename,
        )
        print(json.dumps(info, indent=2))
        return 0

    if args.command == "diagnose":
        from alpha_research.review.crisis_windows import render_crisis_table
        from alpha_research.review.diagnostics import diagnose_run, placebo_line

        out = diagnose_run(args.run_id, run_root=args.run_root, n_reps=args.reps)
        print(placebo_line(out["placebo"]))
        print(json.dumps(out["rebuilt_after_the_run"], indent=2))
        print("\n".join(render_crisis_table(out["crisis_windows"])))
        print(f"wrote {out['artifact']}")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
