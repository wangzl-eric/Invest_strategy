"""CLI for the signal layer.

    python -m alpha_research.signals screen <signal.yaml> [--clock YYYY-MM-DD] [--no-ledger]
    python -m alpha_research.signals list                 # registered features and signals
    python -m alpha_research.signals ledger [--family F]  # screen history
"""

from __future__ import annotations

import argparse
import sys


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m alpha_research.signals")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sc = sub.add_parser("screen", help="quick-screen one signal.yaml")
    sc.add_argument("manifest")
    sc.add_argument(
        "--clock", help="research clock (ISO date, at or before the embargo cutoff)"
    )
    sc.add_argument(
        "--no-ledger",
        action="store_true",
        help="dry run: no ledger row (verdict PROVISIONAL)",
    )
    sc.add_argument(
        "--no-writeback",
        action="store_true",
        help="do not record the verdict on the IDEAS cards in idea_ids (WP-2.4)",
    )
    sub.add_parser("list", help="registered features and signals")
    lg = sub.add_parser("ledger", help="screen history")
    lg.add_argument("--family")
    args = parser.parse_args(argv)

    if args.cmd == "screen":
        from alpha_research.signals.screen import screen

        result = screen(args.manifest, clock=args.clock, record=not args.no_ledger)
        p = result["primary"]
        print(
            f"{result['verdict']}  {result['signal_id']}  {result['gate_statistic']}={p['mean']:.4f} "
            f"t={p['tstat']:.2f}  BH p={result['fdr'].get('bh_adjusted_p')}  -> {result['artifacts']}"
        )
        if not args.no_writeback and result["verdict"] in ("PASS", "FAIL"):
            _write_back(result, args.manifest)
        return 0
    if args.cmd == "list":
        from alpha_research.signals.registry import features, signals

        for kind, table in (("feature", features()), ("signal", signals())):
            for name, entry in sorted(table.items()):
                print(f"{kind:8s} {name:20s} {entry.fn.__module__}")
        return 0
    from alpha_research.signals.ledger import SignalLedger

    df = SignalLedger().family_summary(args.family)
    cols = [
        "created_at",
        "signal_id",
        "family",
        "spec_hash",
        "p_value",
        "bh_adjusted_p",
        "verdict",
    ]
    print("no screens recorded" if df.empty else df[cols].to_string(index=False))
    return 0


def _write_back(result: dict, manifest_path: str) -> None:
    """Record a PASS/FAIL on every IDEAS card the signal declares (idea funnel, WP-2.4)."""
    from alpha_research.ideas import record_screen, screen_summary

    for idea in result.get("idea_ids") or []:
        try:
            record_screen(
                idea,
                date=result["screened_at"][:10],
                verdict=result["verdict"],
                signal_id=result["signal_id"],
                spec_hash=result.get("spec_hash", ""),
                summary=screen_summary(result),
                manifest_path=manifest_path,
            )
            print(f"  recorded on {idea}")
        except (KeyError, ValueError) as exc:
            # the screen stands; the card needs a hand
            print(f"  could not record on {idea}: {exc}")


if __name__ == "__main__":
    sys.exit(main())
