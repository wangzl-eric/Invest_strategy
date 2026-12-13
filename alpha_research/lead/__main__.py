"""Command line of the research lead package (UP-24, DX44).

    python -m alpha_research.lead plan-check [--plan PATH]
        exit 0 = plan valid and current, 1 = invalid, 2 = missing or stale (runs fall back)
    python -m alpha_research.lead next [--plan PATH]
        the goal a run works now, as JSON; exit 2 = no plan in force (fall back),
        3 = plan in force but no goal a run may take now
    python -m alpha_research.lead goal G2 --status done --note "run 24: ..." [--plan PATH]
    python -m alpha_research.lead power --test screen --universe track_a --scope cross_sectional --ic 0.04 [--n-trials 1]
        [--gate-rules N]   a quick screen is read under the config's current screen rule set unless N is given
    python -m alpha_research.lead prior SPEC --ic 0.04 --ic-source "where the IC comes from"
        [--universe track_a --universe-note "why it stands in"]
    python -m alpha_research.lead prior SPEC --pass-probability 0.3 --method "reasoning"
    python -m alpha_research.lead scoreboard [--weeks 6] [--json]
        exit 2 = the signal ledger cannot be read
    python -m alpha_research.lead deliverable IDEA-0NN --level card|eda|proposal [--json]
    python -m alpha_research.lead deliverable IDEA-0NN --level spec|screen --spec SPEC [--json]
    python -m alpha_research.lead deliverable --theme NAME --level final [--json]
    python -m alpha_research.lead deliverable --level backtest --folder STUDY/deliverable [--json]
        a researcher's deliverable at one level (DX54; backtest = the DX69/DX79 page from the
        shared builder, G51); exit 0 = complete, 1 = an item is missing, 2 = the check could not run
    python -m alpha_research.lead team [--json]
        per theme: each card's level, EDA conclusions this week (floor 1), cards waiting for an
        EDA (cap 2); exit 1 = a theme is over the cap
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from typing import List, Optional

from alpha_research.lead.plan import (
    STALE_AFTER_DAYS,
    PlanError,
    PlanMissing,
    is_stale,
    load_plan,
    next_goal,
    update_goal,
    week_start,
)
from alpha_research.lead.prior import (
    SCOPES,
    SECTIONS,
    UNIVERSES,
    PriorError,
    pass_probability,
    write_prior,
)


def _plan_check(args: argparse.Namespace) -> int:
    try:
        plan = load_plan(args.plan)
    except PlanMissing as exc:
        print(f"MISSING: {exc}")
        return 2
    except PlanError as exc:
        print(f"INVALID: {exc}")
        return 1
    if is_stale(plan):
        print(
            f"STALE: issued {plan.issued_at.isoformat()}, "
            f"more than {STALE_AFTER_DAYS} days ago"
        )
        return 2
    n_open = sum(g.status == "open" for g in plan.goals)
    waits = (
        " (not begun: trial goals wait until then)"
        if week_start(datetime.now(timezone.utc)) < plan.week_start
        else ""
    )
    print(
        f"OK: week {plan.week_start}{waits}, trial cap {plan.trial_cap}, "
        f"{n_open} of {len(plan.goals)} goals open, {len(plan.questions)} owner questions"
    )
    return 0


def _next(args: argparse.Namespace) -> int:
    from alpha_research.audit import sources
    from alpha_research.lead.scoreboard import trials_in_week

    try:
        plan = load_plan(args.plan)
    except PlanError as exc:
        print(json.dumps({"goal": None, "fallback": True, "reason": str(exc)}))
        return 2
    if is_stale(plan):
        print(
            json.dumps({"goal": None, "fallback": True, "reason": "the plan is stale"})
        )
        return 2
    this_week = week_start(datetime.now(timezone.utc))
    rows, why = sources.read_ledger()
    used: Optional[int] = None if rows is None else trials_in_week(rows, this_week)
    if rows is None:
        note = f"signal ledger unreadable ({why}): trial goals are held"
    elif this_week < plan.week_start:
        note = (
            f"the plan is written for the week of {plan.week_start}: "
            "its trial goals wait until then"
        )
    else:
        note = ""
    goal = next_goal(plan, plan.trial_cap if note or used is None else used)
    print(
        json.dumps(
            {
                "goal": goal.model_dump(mode="json") if goal else None,
                "fallback": False,
                "week_start": this_week.isoformat(),
                "trials_this_week": used,
                "trial_cap": plan.trial_cap,
                "note": note,
            },
            indent=2,
        )
    )
    return 0 if goal else 3


def _goal(args: argparse.Namespace) -> int:
    try:
        plan = update_goal(args.goal_id, args.status, args.note, args.plan)
    except PlanError as exc:
        print(f"ERROR: {exc}")
        return 1
    goal = next(g for g in plan.goals if g.id == args.goal_id)
    print(f"OK: {goal.id} is {goal.status}")
    return 0


def _power(args: argparse.Namespace) -> int:
    try:
        gate_rules = args.gate_rules
        if gate_rules is None:  # what a new trial is judged under
            from alpha_research.factory.config import load_factory_config

            gate_rules = load_factory_config().screen_rules_version()
        p, method = pass_probability(
            args.test,
            args.universe,
            args.scope,
            args.ic,
            args.n_trials,
            gate_rules=gate_rules,
        )
    except PriorError as exc:
        print(f"ERROR: {exc}")
        return 1
    print(f"{p:.3f}  {method}")
    return 0


def _prior(args: argparse.Namespace) -> int:
    try:
        out, prior = write_prior(
            args.spec,
            expected_ic=args.ic,
            ic_source=args.ic_source,
            universe=args.universe,
            universe_note=args.universe_note,
            manual_probability=args.pass_probability,
            manual_method=args.method,
            written_by=args.written_by,
        )
    except Exception as exc:  # noqa: BLE001 — a spec that does not load is reported
        print(f"ERROR: {type(exc).__name__}: {exc}")
        return 1
    verdict = "powered" if prior.powered else "not powered"
    print(
        f"WROTE {out}: pass probability {prior.pass_probability:.3f} "
        f"({verdict}: the pre-trial line is {prior.pretrial_line:.0%})"
    )
    print(f"  {prior.method}")
    print("Commit and push it with the spec, before the pre-check.")
    return 0


def _scoreboard(args: argparse.Namespace) -> int:
    from alpha_research.lead.scoreboard import scoreboard

    report, why = scoreboard(args.weeks)
    if report is None:
        print(f"NOT RUN: {why}")
        return 2
    if args.json:
        print(
            json.dumps({k: v for k, v in report.items() if k != "markdown"}, indent=2)
        )
    else:
        print(report["markdown"])
    return 0


def _deliverable(args: argparse.Namespace) -> int:
    from alpha_research.lead.deliverables import check

    try:
        rep = check(
            args.level,
            card=args.card,
            spec=args.spec,
            theme=args.theme,
            folder=args.folder,
        )
    except (ValueError, KeyError) as exc:
        print(f"ERROR: {exc}")
        return 2
    if args.json:
        print(json.dumps(rep.as_dict(), indent=2, ensure_ascii=False))
    else:
        print("\n".join(rep.lines()))
    return 0 if rep.ok else 1


def _team(args: argparse.Namespace) -> int:
    from alpha_research.lead.deliverables import OPEN_CARD_CAP, team_status

    try:
        rows = team_status()
    except Exception as exc:  # noqa: BLE001 — a view; say why it could not be read
        print(f"ERROR: could not read the team ({type(exc).__name__}: {exc})")
        return 2
    if args.json:
        print(json.dumps(rows, indent=2, ensure_ascii=False))
    else:
        for t in rows:
            print(
                f"{t['theme']} ({t['status']}): EDA conclusions this week "
                f"{t['eda_this_week']}/{t['weekly_floor']}, cards waiting for an EDA "
                f"{len(t['waiting_for_eda'])}/{OPEN_CARD_CAP}"
                + (
                    "  OVER THE CAP: no new card until one is concluded"
                    if t["over_cap"]
                    else ""
                )
            )
            for r in t["cards"]:
                when = f"  concluded {r['concluded']}" if r.get("concluded") else ""
                print(f"  {r['card']}  {r['level']}{when}")
    return 1 if any(t["over_cap"] for t in rows) else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m alpha_research.lead",
        description="Research lead (UP-24, DX44, DX54): weekly plan, priors, scoreboard, "
        "researcher deliverables.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("plan-check", help="check the weekly plan")
    p.add_argument(
        "--plan", help="plan file (default ~/.claude/research-lead/plan/current.json)"
    )
    p.set_defaults(func=_plan_check)

    p = sub.add_parser("next", help="the goal a run works now")
    p.add_argument("--plan")
    p.set_defaults(func=_next)

    p = sub.add_parser("goal", help="set a goal's status or note")
    p.add_argument("goal_id")
    p.add_argument("--status", choices=["open", "done", "blocked", "dropped"])
    p.add_argument("--note")
    p.add_argument("--plan")
    p.set_defaults(func=_goal)

    p = sub.add_parser(
        "power", help="pass probability for an expected IC, off the generated tables"
    )
    p.add_argument("--test", required=True, choices=sorted(SECTIONS))
    p.add_argument("--universe", required=True, choices=sorted(UNIVERSES))
    p.add_argument("--scope", required=True, choices=list(SCOPES))
    p.add_argument("--ic", required=True, type=float)
    p.add_argument("--n-trials", type=int, default=1)
    p.add_argument(
        "--gate-rules",
        type=int,
        default=None,
        help="screen rule set to read a quick screen under (default: the config's "
        "current one, which a new spec must declare); a conditional test has none",
    )
    p.set_defaults(func=_power)

    p = sub.add_parser("prior", help="write prior.json beside a spec")
    p.add_argument("spec", help="signal.yaml or condition.yaml")
    p.add_argument("--ic", type=float, help="expected IC in the signal's direction")
    p.add_argument("--ic-source", default="", help="where the expected IC comes from")
    p.add_argument("--universe", choices=sorted(UNIVERSES))
    p.add_argument("--universe-note", default="")
    p.add_argument(
        "--pass-probability",
        type=float,
        help="manual, for a test the tables do not cover",
    )
    p.add_argument("--method", default="", help="reasoning for a manual probability")
    p.add_argument("--written-by")
    p.set_defaults(func=_prior)

    p = sub.add_parser("scoreboard", help="trials and powered trials per week")
    p.add_argument("--weeks", type=int, default=6)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=_scoreboard)

    p = sub.add_parser(
        "deliverable", help="check a researcher's deliverable at one level (DX54)"
    )
    p.add_argument(
        "card", nargs="?", help="IDEA-0NN (not for --level final or backtest)"
    )
    p.add_argument(
        "--level",
        required=True,
        choices=["card", "eda", "spec", "screen", "proposal", "final", "backtest"],
    )
    p.add_argument("--spec", help="signal.yaml or condition.yaml (spec and screen)")
    p.add_argument("--theme", help="theme name (final)")
    p.add_argument(
        "--folder",
        help="a study's deliverable folder of saved outputs (backtest: the DX69/DX79 page, G51)",
    )
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=_deliverable)

    p = sub.add_parser(
        "team", help="per theme: card levels, the weekly EDA floor, the open-card cap"
    )
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=_team)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
