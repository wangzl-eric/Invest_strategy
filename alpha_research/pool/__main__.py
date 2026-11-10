"""Strategy pool CLI.

Usage (from repo root, PYTHONPATH=.):

    python -m alpha_research.pool list [--state candidate]
    python -m alpha_research.pool list --construction allocation   # RF-TAXO-1 filters (also --style, --asset)
    python -m alpha_research.pool show <strategy_id>
    python -m alpha_research.pool promote <strategy_id> --to paper --reason "..."
    python -m alpha_research.pool retire <strategy_id> --reason "..."
"""

from __future__ import annotations

import argparse
import json
import sys

from alpha_research.pool.registry import LIFECYCLE_STATES, PoolRegistry
from alpha_research.signals.taxonomy import (
    ASSETS,
    CONSTRUCTIONS,
    STYLES,
    matches,
    of_spec,
)


def _with_taxonomy(df):
    """Add construction / style / asset read from each entry's manifest (RF-TAXO-1).

    The axes live in the git-versioned manifest, not the pool table, so they are always the
    manifest's current ones; an unreadable manifest shows "—".
    """
    from core.paths import repo_root

    paths = df["manifest_path"] if "manifest_path" in df else [None] * len(df)
    taxes = [of_spec(repo_root() / str(path)) if path else None for path in paths]
    for axis in ("construction", "style", "asset"):
        df[axis] = [getattr(t, axis, None) or "—" for t in taxes]
    return df, taxes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="alpha_research.pool")
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="List pool entries")
    p_list.add_argument("--state", choices=LIFECYCLE_STATES, default=None)
    p_list.add_argument("--construction", choices=CONSTRUCTIONS)
    p_list.add_argument("--style", choices=STYLES)
    p_list.add_argument("--asset", choices=ASSETS)

    p_show = sub.add_parser("show", help="Show one entry (full JSON)")
    p_show.add_argument("strategy_id")

    p_promote = sub.add_parser("promote", help="Transition lifecycle state")
    p_promote.add_argument("strategy_id")
    p_promote.add_argument("--to", required=True, choices=LIFECYCLE_STATES)
    p_promote.add_argument("--reason", required=True)

    p_retire = sub.add_parser("retire", help="Retire a strategy")
    p_retire.add_argument("strategy_id")
    p_retire.add_argument("--reason", required=True)

    args = parser.parse_args(argv)
    pool = PoolRegistry()

    if args.command == "list":
        df = pool.list_entries(state=args.state)
        flt = dict(construction=args.construction, style=args.style, asset=args.asset)
        if not df.empty:
            df, taxes = _with_taxonomy(df)
            df = df[[matches(t, **flt) for t in taxes]]
        if df.empty:
            print(
                "(no pool entry matches the filters)"
                if any(flt.values())
                else "(pool is empty)"
            )
        else:
            cols = [
                "strategy_id",
                "track",
                "construction",
                "style",
                "asset",
                "state",
                "latest_run_id",
                "latest_verdict",
                "registered_at",
            ]
            print(df[cols].to_string(index=False))
        return 0

    if args.command == "show":
        print(json.dumps(pool.get(args.strategy_id), indent=2))
        return 0

    if args.command == "promote":
        entry = pool.set_state(args.strategy_id, args.to, reason=args.reason)
        print(f"{args.strategy_id}: -> {entry['state']}")
        return 0

    if args.command == "retire":
        entry = pool.set_state(args.strategy_id, "retired", reason=args.reason)
        print(f"{args.strategy_id}: -> {entry['state']}")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
