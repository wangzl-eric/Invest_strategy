"""``python -m alpha_research.research_pack {build,check} <signal.yaml|condition.yaml> | --all``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List

SPECS_ROOT = Path("alpha_research/research/signals")
CONDITIONS_ROOT = Path("alpha_research/research/conditions")


def _specs(args) -> List[Path]:
    if args.all:
        return sorted(SPECS_ROOT.glob("*/signal.yaml")) + sorted(
            CONDITIONS_ROOT.glob("*/condition.yaml")
        )
    if not args.spec:
        sys.exit("give a signal.yaml or --all")
    return [Path(args.spec)]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m alpha_research.research_pack")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser(
        "build", help="stages (backfilled if missing) + notebook + report"
    )
    b.add_argument("spec", nargs="?")
    b.add_argument(
        "--all",
        action="store_true",
        help="every recorded screen and conditional screen",
    )
    b.add_argument(
        "--no-execute",
        action="store_true",
        help="write the notebook without running it",
    )
    b.add_argument(
        "--rebuild-stages", action="store_true", help="re-run the backfill replay"
    )
    c = sub.add_parser("check", help="notebook = report = stages = ledger")
    c.add_argument("spec", nargs="?")
    c.add_argument("--all", action="store_true")
    args = ap.parse_args(argv)

    from alpha_research.research_pack.build import build_any, check_any

    failed = 0
    for spec in _specs(args):
        try:
            if args.cmd == "build":
                out = build_any(
                    spec,
                    execute=not args.no_execute,
                    rebuild_stages=args.rebuild_stages,
                )
                print(json.dumps(out))
            else:
                out = check_any(spec)
                print(
                    ("OK   " if out["ok"] else "FAIL ")
                    + f"{spec.parent.name}: "
                    + (out.get("fingerprint") or "")
                    + (" · " + "; ".join(out["problems"]) if out["problems"] else "")
                )
                failed += not out["ok"]
        except Exception as exc:  # noqa: BLE001 — one bad spec must not stop --all
            failed += 1
            print(f"FAIL {spec.parent.name}: {type(exc).__name__}: {exc}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
