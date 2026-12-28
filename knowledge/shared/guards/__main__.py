"""``python -m knowledge.shared.guards check [--kind E-07 …] [--known] [file …]``: exit 1 when an old mistake is back.

``python -m knowledge.shared.guards read <page> --author NAME`` prepares the second reader's record (reading.py).
``python -m knowledge.shared.guards ties`` counts equal scores at the last place of the saved best-k books (tied_books.py).
"""

from __future__ import annotations

import argparse
import sys
from typing import Optional, Sequence

from knowledge.shared import guards as g
from knowledge.shared.guards import reading, tied_books


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["read"]:  # the second reader's record has its own options
        return reading.main(args[1:])
    if args[:1] == ["ties"]:
        return tied_books.main(args[1:])
    ap = argparse.ArgumentParser(
        prog="python -m knowledge.shared.guards", description=__doc__
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser(
        "check", help="run the checks over the repository, or over the files named"
    )
    c.add_argument(
        "--kind", action="append", default=[], help="only this kind, for example E-07"
    )
    c.add_argument(
        "--known", action="store_true", help="print the known older places too"
    )
    c.add_argument("files", nargs="*")
    sub.add_parser("list", help="the kinds that have a check")
    sub.add_parser("read", help="the second reader's record of a page: read --help")
    sub.add_parser("ties", help="equal scores in the saved best-k books: ties --help")
    a = ap.parse_args(args)
    if a.cmd == "list":
        for kind, check in g.guards().items():
            print(
                kind,
                (check.__doc__ or "").strip().splitlines()[0] if check.__doc__ else "",
            )
        return 0
    hits = g.run(g.Repo(only=a.files or None), a.kind)
    new = g.fresh(hits)
    for h in hits if a.known else new:
        print(h)
    print(f"guards: {len(new)} new, {len(hits) - len(new)} known older places")
    return 1 if new else 0


if __name__ == "__main__":
    sys.exit(main())
