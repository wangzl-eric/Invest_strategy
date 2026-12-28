"""``python -m alpha_research.research_pack {build,check} <spec> [--run RUN] | --all``,
``sync <notebook>``, ``rerun <spec>``, ``rerun-all`` (every recorded test once more, records nothing;
:mod:`alpha_research.research_pack.rerun_all`), ``signoff <spec> --version N --by owner``,
``home {serve,build,check,...}`` (the owner's home page, :mod:`alpha_research.research_pack.home`).

``<spec>`` is a ``signal.yaml`` (quick screen), a ``condition.yaml`` (conditional screen) or
a pool ``manifest.yaml`` (formal review: every recorded run with a native replay, or the one
given by ``--run``).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional, Tuple

SPECS_ROOT = Path("alpha_research/research/signals")
CONDITIONS_ROOT = Path("alpha_research/research/conditions")
POOL_ROOT = Path("alpha_research/research/pool")


def _specs(args) -> List[Path]:
    if args.all:
        return (
            sorted(SPECS_ROOT.glob("*/signal.yaml"))
            + sorted(CONDITIONS_ROOT.glob("*/condition.yaml"))
            + sorted(POOL_ROOT.glob("*/manifest.yaml"))
        )
    if not args.spec:
        sys.exit("give a signal.yaml, condition.yaml or pool manifest.yaml, or --all")
    return [Path(args.spec)]


# what `build` writes beside a spec: any of these says a trial was recorded
PACK_FILES = ("report.md", "notebook.ipynb", "failtest.md", "failtest.json")


def never_run(spec: Path, kind: str, *, ledger=None) -> bool:
    """True only when nothing says this signal or condition spec was ever run.

    A spec is committed before its pre-check (DX29), so one that waits for its trial, or was
    replaced before it got one, has no pack to check. Any trace keeps the spec in the check,
    where a missing pack fails: a pack file beside it, a run or dry-run folder under its id
    (whatever version of the spec), or a ledger row under its id. So does doubt: a spec or
    ledger that cannot be read, or an empty ledger.
    """
    from alpha_research.signals.condition import load_condition_spec
    from alpha_research.signals.ledger import SignalLedger
    from alpha_research.signals.spec import load_signal_manifest
    from alpha_research.signals.store import DRY_DIR, signal_runs_root

    try:
        sid = (
            load_signal_manifest(spec).signal_id
            if kind == "screen"
            else load_condition_spec(spec).condition_id
        )
        root = signal_runs_root()
        traces = [spec.parent / name for name in PACK_FILES]
        traces += [root / sid, root / DRY_DIR / sid]
        if any(path.exists() for path in traces):
            return False
        rows = (ledger or SignalLedger()).family_summary()
        return not rows.empty and sid not in set(rows["signal_id"])
    except Exception:  # noqa: BLE001 — unsure means check it, and the check says why
        return False


def _targets(
    specs: List[Path], run: Optional[str], *, every: bool = False, ledger=None
) -> Tuple[list, list]:
    """(spec, run) pairs to process, and (label, reason) pairs skipped.

    With ``every`` (``--all``) a spec that was never run is skipped and named; given on the
    command line it is processed, and fails for want of stages.
    """
    from alpha_research.research_pack.build import review_targets, spec_kind

    todo, skipped = [], []
    for spec in specs:
        kind = spec_kind(spec)
        if kind != "review":
            if every and never_run(spec, kind, ledger=ledger):
                skipped.append((spec.parent.name, "never run: no trial to check"))
            else:
                todo.append((spec, None))
            continue
        t = review_targets(spec, run)
        todo += [(spec, r) for r in t["runs"]]
        skipped += [
            (
                f"{spec.parent.name}@{r}",
                "legacy run (before the native replay): not replayable",
            )
            for r in t["legacy"]
        ]
    return todo, skipped


def _label(spec: Path, run: Optional[str]) -> str:
    return f"{spec.parent.name}@{run}" if run else spec.parent.name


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
        help="every recorded screen, conditional screen and review run",
    )
    b.add_argument("--run", help="one review run of a pool manifest")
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
    c.add_argument("--run", help="one review run of a pool manifest")
    y = sub.add_parser(
        "sync", help="refresh the report's exploration addendum from a notebook"
    )
    y.add_argument("notebook")
    r = sub.add_parser(
        "rerun",
        help="replay with today's code and data; new report.vN.md if numbers moved",
    )
    r.add_argument("spec")
    ix = sub.add_parser(
        "index",
        help="RESEARCH_INDEX.md + the local research browser (every test, every stage)",
    )
    ix.add_argument("--no-browser", action="store_true", help="only the markdown index")
    ix.add_argument(
        "--browser-only",
        action="store_true",
        help="only the research browser, under the shared data folder (git-ignored): writes no tracked file (G224)",
    )
    ra = sub.add_parser(
        "rerun-all",
        help="every recorded test once more: recorded, again under its rules, and today's rules; records nothing",
    )
    ra.add_argument(
        "--only", nargs="+", metavar="ID", help="test names, review run ids or card ids"
    )
    ra.add_argument(
        "--out", type=Path, help="the only folder written to (default: data/rerun_all)"
    )
    ra.add_argument("--workers", type=int, default=1, help="processes (default 1)")
    ra.add_argument("--fresh", action="store_true", help="ignore finished files")
    ra.add_argument(
        "--explain",
        metavar="ID",
        help="one test: which rule of the current set moved it",
    )
    so = sub.add_parser("signoff", help="owner accepts a held re-run (verdict flip)")
    so.add_argument("spec")
    so.add_argument("--version", type=int, required=True)
    so.add_argument("--by", required=True)
    from alpha_research.research_pack.home import cli as home_cli

    home_cli.add_parser(sub)
    args = ap.parse_args(argv)

    if args.cmd == "home":
        return home_cli.run(args)
    if args.cmd == "index":
        from alpha_research.research_pack.index import build_index

        if args.no_browser and args.browser_only:
            ap.error("--no-browser and --browser-only exclude each other")
        print(
            json.dumps(
                build_index(browser=not args.no_browser, markdown=not args.browser_only)
            )
        )
        return 0
    if args.cmd == "sync":
        from alpha_research.research_pack.sync import sync

        print(json.dumps(sync(Path(args.notebook))))
        return 0
    if args.cmd == "rerun":
        from alpha_research.research_pack.rerun import rerun

        print(json.dumps(rerun(Path(args.spec)), default=str))
        return 0
    if args.cmd == "rerun-all":
        from alpha_research.research_pack import rerun_all

        return rerun_all.main(args)
    if args.cmd == "signoff":
        from alpha_research.research_pack.rerun import signoff

        print(json.dumps(signoff(Path(args.spec), args.version, args.by)))
        return 0

    from alpha_research.research_pack.build import build_any, check_any

    todo, skipped = _targets(_specs(args), args.run, every=args.all)
    failed = 0
    for spec, run in todo:
        try:
            if args.cmd == "build":
                out = build_any(
                    spec,
                    run=run,
                    execute=not args.no_execute,
                    rebuild_stages=args.rebuild_stages,
                )
                print(json.dumps(out))
            else:
                out = check_any(spec, run=run)
                print(
                    ("OK   " if out["ok"] else "FAIL ")
                    + f"{_label(spec, run)}: "
                    + (out.get("fingerprint") or "")
                    + (" · " + "; ".join(out["problems"]) if out["problems"] else "")
                    + (" · NOTE " + "; ".join(out["notes"]) if out.get("notes") else "")
                )
                failed += not out["ok"]
        except Exception as exc:  # noqa: BLE001 — one bad spec must not stop --all
            failed += 1
            print(f"FAIL {_label(spec, run)}: {type(exc).__name__}: {exc}")
    for label, reason in skipped:
        print(f"SKIP {label}: {reason}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
