"""CLI for the idea funnel (WP-2.4).

    python -m alpha_research.ideas queue [--all] [--top N]   # ranked cards, dispatchable first
    python -m alpha_research.ideas show IDEA-037             # one card's funnel fields
    python -m alpha_research.ideas status IDEA-047 selected  # move a card along the lifecycle
    python -m alpha_research.ideas inputs                    # conditioner / risk cards kept as inputs
    python -m alpha_research.ideas role IDEA-037 conditioner --date 2026-10-24 --note "..."
    python -m alpha_research.ideas fork IDEA-049 --from <spec> --stage 02_features/carry \
        --slug ... --statement "..." --sketch "..." --scores 3 3 4   # WP-2.8: a derived card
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
    sub.add_parser("inputs", help="conditioner / risk cards kept as research inputs")
    r = sub.add_parser("role", help="set a card's role (and its *role:* note)")
    r.add_argument("idea_id")
    r.add_argument("role")
    r.add_argument("--date", default="", help="YYYY-MM-DD, required with --note")
    r.add_argument("--note", default="", help="the evidence it is still useful")
    f = sub.add_parser(
        "fork",
        help="a linked card + starter notebook from a saved stage of a recorded test",
    )
    f.add_argument("parent", help="the parent card, e.g. IDEA-049")
    f.add_argument(
        "--from", dest="spec", required=True, help="the recorded test's spec"
    )
    f.add_argument("--run", help="review run id when --from is a pool manifest")
    f.add_argument(
        "--stage", required=True, help="<stage>/<name>, e.g. 02_features/carry"
    )
    f.add_argument("--slug", required=True)
    f.add_argument("--statement", required=True)
    f.add_argument("--sketch", required=True)
    f.add_argument("--mechanism", default="")
    f.add_argument(
        "--scores", type=int, nargs=3, required=True, metavar=("ECON", "DUR", "TEST")
    )
    a = ap.parse_args(argv)

    if a.cmd == "fork":
        import json
        from pathlib import Path

        from alpha_research.ideas.fork import fork

        out = fork(
            a.parent,
            spec=Path(a.spec),
            run=a.run,
            stage=a.stage,
            slug=a.slug,
            statement=a.statement,
            sketch=a.sketch,
            mechanism=a.mechanism,
            scores=a.scores,
        )
        print(json.dumps(out, indent=2))
        return 0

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
        print(
            "alpha cards only — conditioner / risk inputs: python -m alpha_research.ideas inputs"
        )
        return 0
    if a.cmd == "inputs":
        print(f"{'idea':9} {'role':11} {'status':14} {'family':16} {'screen':16} slug")
        for e in funnel.inputs():
            last = " ".join(e.last_screen[:2]) if e.last_screen else "—"
            print(
                f"{e.idea_id:9} {e.role:11} {e.status:14} {e.family:16} {last:16} {e.slug}"
            )
            print(f"{'':10}{e.note}")
        return 0
    if a.cmd == "role":
        funnel.set_role(a.idea_id.upper(), a.role, date=a.date, note=a.note)
        print(f"{a.idea_id.upper()} role → {a.role}")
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
                f"family {c.family} · data {c.data} · role {c.role}"
            )
            print(f"  sketch: {c.sketch}")
            for sc in c.screens:
                print(f"  screen {sc.date}: {sc.verdict} · {sc.signal or '?'}")
                if sc.summary:
                    print(f"    {sc.summary}")
            if c.role_note:
                print(f"  role: {c.role_note}")
        return 0
    funnel.set_status(a.idea_id.upper(), a.status)
    print(f"{a.idea_id.upper()} → {a.status}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
