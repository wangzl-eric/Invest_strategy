"""python -m alpha_research.research_tracker {new,show,render,check,migrate-branch} (G220, DX172)."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional

from alpha_research.research_tracker import entries as en
from alpha_research.research_tracker import migrate as mg

SGT = timezone(timedelta(hours=8))


def _root() -> Path:
    here = Path.cwd()
    for p in (here, *here.parents):
        if (p / ".git").exists():
            return p
    return here


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m alpha_research.research_tracker", description=__doc__
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("new", help="start this PR's entry file")
    a.add_argument("item", help="work item id, e.g. G220 or IDEA-106")
    a.add_argument(
        "--session",
        required=True,
        help="who writes it, e.g. bond-state or spare-4 (in the heading)",
    )
    a.add_argument(
        "--tag",
        default="",
        help="last part of the file name (default: this branch's name, unique among open PRs)",
    )
    a.add_argument("--title", required=True, help="one line: what this PR does")
    a.add_argument(
        "--section",
        default="",
        help="optional topic, e.g. 'Base book of documented premia'",
    )
    a.add_argument(
        "--date", default="", help="YYYY-MM-DD (default: today in Singapore)"
    )

    s = sub.add_parser("show", help="print the chronological view")
    s.add_argument("--since", default="", help="YYYY-MM-DD")
    s.add_argument(
        "--grep", default="", help="only entries matching this regular expression"
    )

    r = sub.add_parser(
        "render", help=f"write the chronological view to {en.RENDER_FILE} (git-ignored)"
    )
    r.add_argument("--out", default="", help=f"default {en.RENDER_FILE}")

    c = sub.add_parser(
        "check", help="frozen history unchanged, entry files well formed"
    )
    c.add_argument(
        "paths", nargs="*", help="files a commit touches (pre-commit passes them)"
    )

    m = sub.add_parser(
        "migrate-branch",
        help="move this branch's added tracker lines into an entry file",
    )
    m.add_argument("--base", default="origin/main")
    m.add_argument(
        "--item", default="", help="override the item id read from the first heading"
    )
    m.add_argument(
        "--tag",
        default="",
        help="last part of the file name (default: the branch name)",
    )
    m.add_argument(
        "--head",
        default="HEAD",
        help="the branch to read (another ref only with --dry-run)",
    )
    m.add_argument(
        "--dry-run", action="store_true", help="print the entry file, change nothing"
    )
    m.add_argument("--commit", action="store_true", help="commit the move")

    args = ap.parse_args(argv)
    root = _root()

    if args.cmd == "new":
        day = args.date or datetime.now(SGT).strftime("%Y-%m-%d")
        try:
            tag = mg.branch_tag(mg.current_branch(root), args.tag)
        except mg.MigrateError as exc:
            print(f"refused: {exc}", file=sys.stderr)
            return 1
        path = root / en.ENTRY_DIR / en.entry_name(day, args.item, tag)
        if path.exists():
            print(
                f"{path.relative_to(root)} exists: add your entry to it",
                file=sys.stderr,
            )
            return 1
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            en.new_entry(day, args.item, args.session, args.title, args.section),
            encoding="utf-8",
        )
        print(path.relative_to(root))
        return 0

    if args.cmd in ("show", "render"):
        entries = en.from_texts(en.read(root))
        if args.cmd == "show":
            print(en.render(en.filtered(entries, args.since, args.grep)))
            return 0
        out = Path(args.out) if args.out else root / en.RENDER_FILE
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(en.render(entries), encoding="utf-8")
        print(f"{out} — {len(entries)} entries")
        return 0

    if args.cmd == "check":
        problems = en.check(root, args.paths)
        for p in problems:
            print(f"FAIL {p}")
        if not problems:
            n = len(en.entry_paths(en.read(root)))
            print(f"OK   frozen history unchanged; {n} entry files well formed")
        return 1 if problems else 0

    try:
        if args.head != "HEAD" and not args.dry_run:
            raise mg.MigrateError(
                "--head reads another ref: use it with --dry-run, or check the branch out"
            )
        plan = mg.migrate_branch(
            root, args.base, args.head, item=args.item, tag=args.tag
        )
        if args.dry_run:
            print(
                f"--- would write {en.ENTRY_DIR}/{plan.name} ({plan.n_entries} entries)\n{plan.text}"
            )
        else:
            target = mg.apply(root, plan, args.base, commit=args.commit)
            print(
                f"wrote {target.relative_to(root)} ({plan.n_entries} entries); {en.HISTORY} put back to {args.base}"
                + ("; committed" if args.commit else "; both staged, not committed")
            )
        for d in plan.dropped:
            print(f"dropped header line (its entry is kept): {d[:120]}")
    except mg.MigrateError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
