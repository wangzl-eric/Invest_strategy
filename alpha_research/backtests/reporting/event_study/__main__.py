"""CLI of the event study: list a run's worst stretches, or draw one window.

    python -m alpha_research.backtests.reporting.event_study <run> --worst 3
    python -m alpha_research.backtests.reporting.event_study <run> --start DATE --end DATE --out <folder>
        [--phase START:END:grey|red|blue[:label]] [--mark DATE:label] [--sections prices,loss] [--no-pictures]

``<run>`` is a run id under ``data/backtest_runs`` or a run folder. Exit 0 done, 1 the run or the window cannot
be drawn as asked, 2 the command could not run.
"""

from __future__ import annotations

import argparse
import sys

from .book import EventStudyError, load_run, worst_stretches
from .panels import SECTIONS, Mark, Phase, build, missing
from .render import write


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m alpha_research.backtests.reporting.event_study"
    )
    parser.add_argument("run", help="run id under data/backtest_runs, or a run folder")
    parser.add_argument(
        "--worst", type=int, metavar="N", help="list the N deepest drawdowns and stop"
    )
    parser.add_argument("--start", help="first calendar day, YYYY-MM-DD")
    parser.add_argument("--end", help="last calendar day, YYYY-MM-DD")
    parser.add_argument("--out", help="folder for the page and the pictures")
    parser.add_argument(
        "--phase", action="append", default=[], metavar="START:END:COLOUR[:label]"
    )
    parser.add_argument("--mark", action="append", default=[], metavar="DATE:label")
    parser.add_argument(
        "--sections", default=",".join(SECTIONS), help="comma-separated panel sets"
    )
    parser.add_argument("--no-pictures", action="store_true", help="the page only")
    args = parser.parse_args(argv)
    if args.worst is None and not (args.start and args.end and args.out):
        parser.error("give --start, --end and --out, or --worst N")
    try:
        book = load_run(args.run)
        if args.worst is not None:
            print(f"{book.name}, run {book.run} (made {book.made}), {book.costs}, net:")
            print(worst_stretches(book.net, args.worst).round(2).to_string(index=False))
            return 0
        study = build(
            book,
            args.start,
            args.end,
            sections=[s.strip() for s in args.sections.split(",") if s.strip()],
            phases=[Phase.parse(p) for p in args.phase],
            marks=[Mark.parse(m) for m in args.mark],
        )
        print(study.window.headline())
        for section in study.sections:
            print(f"{section.title}: {missing(section, study.window)}")
            if section.table is not None:
                print(section.table.round(2).to_string(index=False, na_rep=""))
        for path in write(study, args.out, pictures=not args.no_pictures).values():
            print(f"saved {path} ({path.stat().st_size / 1024:,.0f} KB)")
    except EventStudyError as exc:
        print(f"FAIL: {exc}")
        return 1
    except Exception as exc:  # noqa: BLE001 - say why the command could not run
        print(f"ERROR: {type(exc).__name__}: {exc}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
