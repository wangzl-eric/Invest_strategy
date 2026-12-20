"""python -m alpha_research.lineage {check,export,list} (G146). Guide: docs/guides/model_lineage.md."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from alpha_research.lineage import export as export_mod
from alpha_research.lineage import ideas, registry


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m alpha_research.lineage")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser(
        "check",
        help="registry: ids, parents, cycles, names; cards: inspired-by links exist",
    )
    e = sub.add_parser("export", help="write the Obsidian vault (outside the repo)")
    e.add_argument("--vault", type=Path, default=export_mod.DEFAULT_VAULT)
    e.add_argument(
        "--digests",
        type=Path,
        default=None,
        help="the lead's daily digests folder (read only)",
    )
    sub.add_parser("list", help="one line per model")
    a = p.parse_args(argv)
    if a.cmd == "check":
        problems = registry.check() + ideas.check()
        for x in problems:
            print(f"  - {x}")
        models, cards = registry.load(), ideas.cards()
        links = sum(len(c.links) for c in cards.values())
        if problems:
            print(f"FAIL  {len(problems)} problem(s) in the lineage")
            return 1
        print(
            f"OK    {len(models)} models · {len(cards)} cards · {links} inspired-by links"
        )
        return 0
    if a.cmd == "list":
        for m in registry.load():
            print(
                f"{m.id}  {m.kind:<9} {m.status:<9} parent {m.parent or '-':<6} {m.name}"
            )
        return 0
    try:
        n = export_mod.export(a.vault, digests=a.digests)
    except ValueError as err:
        print(f"refused: {err}")
        return 1
    print(
        f"wrote {n['models']} model notes, {n['cards']} card notes and {n['studies']} study notes, "
        f"a report index of {n['pages']} pages and {n['digests']} digests, to {Path(a.vault).expanduser()}"
        f" (removed {n['removed']} stale)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
