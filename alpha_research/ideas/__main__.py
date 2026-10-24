"""CLI for the idea funnel (WP-2.4).

    python -m alpha_research.ideas queue [--all] [--top N]   # ranked cards, dispatchable first
    python -m alpha_research.ideas show IDEA-037             # one card's funnel fields
    python -m alpha_research.ideas status IDEA-047 selected  # move a card along the lifecycle
"""

from __future__ import annotations

import argparse
import sys


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m alpha_research.ideas")
    sub = ap.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("queue", help="rank the screenable cards")
    q.add_argument("--top", type=int, default=15)
    q.add_argument("--all", action="store_true", help="list every ranked card")
    s = sub.add_parser("show", help="one card")
    s.add_argument("idea_id")
    st = sub.add_parser("status", help="set a card's lifecycle status")
    st.add_argument("idea_id")
    st.add_argument("status")
    a = ap.parse_args(argv)

    from alpha_research.ideas import funnel
    from alpha_research.kb_index import parser

    if a.cmd == "queue":
        entries = funnel.queue()
        atoms = list(parser.mechanisms())
        busy = [x.id for x in atoms if x.status in funnel.IN_FLIGHT]
        print(
            f"quick-screen queue: {len(busy)}/{funnel.MAX_IN_FLIGHT} in flight {busy or ''}"
        )
        print(
            f"{'':2}{'idea':9} {'score':>5}  {'family':16} {'via':11} {'data':9} slug"
        )
        for e in entries if a.all else entries[: a.top]:
            mark = "→ " if e.dispatchable else "  "
            print(
                f"{mark}{e.idea_id:9} {e.score:5.2f}  {e.family:16} {e.tradable_via:11} "
                f"{e.data:9} {e.slug}"
            )
        print("→ = dispatchable now (score ≥ threshold, data not a gap, a free slot)")
        return 0
    if a.cmd == "show":
        idea = a.idea_id.upper()
        atom = next((x for x in parser.mechanisms() if x.id == idea), None)
        if atom is None:
            print(f"{idea} not in the pool")
            return 1
        c = atom.card
        print(
            f"{atom.id} · {atom.slug} · {atom.kind} · status {atom.status} · {atom.total}/15"
        )
        if c:
            print(
                f"  tradable via {c.tradable_via} · evidence {c.evidence_tier} · "
                f"family {c.family} · data {c.data}"
            )
            print(f"  sketch: {c.sketch}")
            for date, verdict in c.screens:
                print(f"  screen {date}: {verdict}")
        return 0
    funnel.set_status(a.idea_id.upper(), a.status)
    print(f"{a.idea_id.upper()} → {a.status}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
