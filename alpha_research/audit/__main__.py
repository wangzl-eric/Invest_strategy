"""Process audit — one command, red or green, no model (UP-18, decision DX32).

Usage (from repo root, PYTHONPATH=.):

    python -m alpha_research.audit                           # the checks below
    python -m alpha_research.audit --notion-experiments 26   # with the Notion Experiments count
    python -m alpha_research.audit --json                    # for another program
    python -m alpha_research.audit --allow-not-run           # exit 0 although a check could not run

The checks (rules in ``checks.py``):

    1   every ledger screen has a card whose status agrees with the verdict
    2   no research PR is open longer than 48 hours
    3   every recorded screen has a clear pre-check
    4a  the ledger and the research index list the same screens
    4b  the ledger and Notion Experiments agree on the count (the count is an input)
    5   ``research_pack check --all`` passes
    6   the main checkout is not behind origin/main
    7   the research tracker: frozen history unchanged, entry files well formed, no open PR edits the history
    8   every card with a concluded EDA or a recorded test has its one HTML report, every card a Chinese line (G224)

Exit code: 0 green · 1 at least one check failed · 2 nothing failed but a check could not run.

It reads the checkout it is run from (cards, spec files, research index) and the shared ledger,
changes nothing but the fetched ``origin/main`` ref, and repairs nothing.
"""

from __future__ import annotations

import argparse
import functools
import json
import sys
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional

from alpha_research.audit import checks, sources
from alpha_research.audit.checks import FAIL, NOT_RUN, PASS, TITLES, CheckResult

TAGS = {PASS: "PASS   ", FAIL: "FAIL   ", NOT_RUN: "NOT RUN"}


def _safely(check_id: str, fn: Callable[[], CheckResult]) -> CheckResult:
    try:
        return fn()
    except (
        Exception
    ) as exc:  # noqa: BLE001 — a crashed check is red; it must not hide the others
        return CheckResult(
            check_id,
            TITLES[check_id],
            FAIL,
            f"the check crashed: {type(exc).__name__}: {exc}",
        )


def run_audit(
    notion_experiments: Optional[int] = None, now: Optional[datetime] = None
) -> List[CheckResult]:
    """Run every check and return the results in the order of ``TITLES``."""
    now = now or datetime.now(timezone.utc)
    todo: Dict[str, Callable[[], CheckResult]] = {}

    rows, why = sources.read_ledger()
    if rows is None:
        for check_id in ("1", "3", "4a", "4b"):
            todo[check_id] = functools.partial(checks.not_run, check_id, why)
    else:
        specs = functools.lru_cache(maxsize=None)(sources.read_specs)
        todo["1"] = lambda: checks.check_cards(
            rows, specs()[0], sources.read_cards(), specs()[1]
        )
        todo["3"] = lambda: checks.check_prechecks(rows, specs()[0])
        todo["4a"] = lambda: checks.check_index(rows, sources.read_index_ids())
        todo["4b"] = lambda: checks.check_notion_count(rows, notion_experiments)

    read_prs = functools.lru_cache(maxsize=None)(sources.read_open_prs)

    def open_prs() -> CheckResult:
        prs, reason = read_prs()
        if prs is None:
            return checks.not_run("2", reason)
        return checks.check_open_prs(prs, now)

    def not_behind() -> CheckResult:
        states, fetch_error = sources.read_checkouts()
        return checks.check_not_behind(states, fetch_error)

    todo["2"] = open_prs
    todo["5"] = lambda: checks.check_research_pack(*sources.run_research_pack_check())
    todo["6"] = not_behind
    todo["7"] = lambda: checks.check_tracker(
        sources.read_tracker_problems(), *read_prs()
    )
    todo["8"] = lambda: checks.check_reports(sources.read_report_problems())
    return [_safely(check_id, todo[check_id]) for check_id in TITLES]


def render(results: List[CheckResult], line: str, now: datetime) -> str:
    out = [f"Process audit — {now:%Y-%m-%d %H:%M} UTC", ""]
    for r in results:
        out.append(f"{TAGS[r.status]}  {r.check_id:<2}  {r.title} — {r.summary}")
        out += [f"{'':13}! {problem}" for problem in r.problems]
        out += [f"{'':13}· {note}" for note in r.notes]
    out += ["", line]
    return "\n".join(out)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m alpha_research.audit",
        description="Process audit: one command, red or green, no model (UP-18).",
    )
    ap.add_argument(
        "--notion-experiments",
        type=int,
        metavar="N",
        help=f"the count for check 4b: {checks.NOTION_COUNT_RULE}",
    )
    ap.add_argument(
        "--allow-not-run",
        action="store_true",
        help="exit 0 when nothing failed although a check could not run",
    )
    ap.add_argument("--json", action="store_true", help="print the results as JSON")
    args = ap.parse_args(argv)

    now = datetime.now(timezone.utc)
    results = run_audit(args.notion_experiments, now)
    colour, code, line = checks.verdict(results, args.allow_not_run)
    if args.json:
        print(
            json.dumps(
                {
                    "generated_at": now.isoformat(timespec="seconds"),
                    "result": colour,
                    "exit_code": code,
                    "checks": [r.to_dict() for r in results],
                },
                indent=2,
            )
        )
    else:
        print(render(results, line, now))
    return code


if __name__ == "__main__":
    sys.exit(main())
