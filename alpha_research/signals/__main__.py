"""CLI for the signal layer.

    python -m alpha_research.signals screen <signal.yaml> [--clock YYYY-MM-DD] [--no-ledger]
    python -m alpha_research.signals condition <condition.yaml> [--clock] [--no-ledger] [--writeback]
    python -m alpha_research.signals list                 # registered features and signals
    python -m alpha_research.signals ledger [--family F]  # screen history
    python -m alpha_research.signals ledger-late <entries.json> [--write]  # a run that never got its row (G200)
    python -m alpha_research.signals failtest <spec> [--run RUN]  # thesis fail conditions vs data (DX16)
    python -m alpha_research.signals precheck write <spec> --findings F.json [--checker-session ID]
    python -m alpha_research.signals precheck show <spec>  # does precheck.json clear the spec now?
    python -m alpha_research.signals diagnose <signal.yaml | run_dir> [--no-ledger]  # UP-23, never a trial
    python -m alpha_research.signals clock-rerun <spec> [--clock YYYY-MM-DD] [--no-ledger]  # DX52, never a trial

A recorded screen (no --no-ledger) refuses a spec without a thesis block (DX16) and a spec
without a ``clear`` pre-check for its current hash (UP-15 Check A, DX29). Before either, it
refuses a spec whose recorded verdict is PASS (DX52): a recorded PASS is never screened again
as a trial, and ``clock-rerun`` is how it is read at a later research clock.
"""

from __future__ import annotations

import argparse
import sys


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m alpha_research.signals")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sc = sub.add_parser("screen", help="quick-screen one signal.yaml")
    sc.add_argument("manifest")
    sc.add_argument(
        "--clock", help="research clock (ISO date, at or before the embargo cutoff)"
    )
    sc.add_argument(
        "--no-ledger",
        action="store_true",
        help="dry run: no ledger row (verdict PROVISIONAL)",
    )
    sc.add_argument(
        "--no-writeback",
        action="store_true",
        help="do not record the verdict on the IDEAS cards in idea_ids (WP-2.4)",
    )
    cd = sub.add_parser(
        "condition", help="conditional screen: does X improve Y as a gate (WP-2.2c)"
    )
    cd.add_argument("spec")
    cd.add_argument("--clock", help="research clock (at or before the embargo cutoff)")
    cd.add_argument(
        "--no-ledger",
        action="store_true",
        help="dry run: no ledger row, no commit check (verdict PROVISIONAL)",
    )
    cd.add_argument(
        "--writeback",
        action="store_true",
        help="also record the result on X's IDEAS cards (as a PROVISIONAL line)",
    )
    ft = sub.add_parser(
        "failtest",
        help="split a recorded test by its thesis failure conditions (DX16)",
    )
    ft.add_argument("spec", help="signal.yaml, condition.yaml or pool manifest.yaml")
    ft.add_argument("--run", help="review run id (pool manifests; default: the latest)")
    ft.add_argument("--no-write", action="store_true", help="print, do not write files")
    pc = sub.add_parser(
        "precheck", help="pre-trial spec check, UP-15 Check A (the checker's output)"
    )
    pcs = pc.add_subparsers(dest="pc_cmd", required=True)
    pw = pcs.add_parser("write", help="write precheck.json beside the spec")
    pw.add_argument("spec", help="signal.yaml or condition.yaml")
    pw.add_argument(
        "--findings",
        required=True,
        help="JSON list of {item, result: ok|note|hold, detail}, one or more per item",
    )
    pw.add_argument("--checker-session", help="the checker's id (default: generated)")
    psh = pcs.add_parser("show", help="does the pre-check clear the spec as it is now?")
    psh.add_argument("spec")
    dg = sub.add_parser(
        "diagnose",
        help="placebo, family n_eff/RAS, shifted windows on a saved screen (UP-23; not a trial)",
    )
    dg.add_argument("target", help="signal.yaml (its saved run) or a run directory")
    dg.add_argument(
        "--no-ledger",
        action="store_true",
        help="write the files only; no signal_diagnostics rows",
    )
    cr = sub.add_parser(
        "clock-rerun",
        help="a recorded PASS at a later research clock: one diagnostic row, never a trial (DX52)",
    )
    cr.add_argument("spec", help="signal.yaml or condition.yaml of a recorded PASS")
    cr.add_argument(
        "--clock",
        help="research clock, later than the recorded one (default: the exploratory cutoff)",
    )
    cr.add_argument(
        "--no-ledger",
        action="store_true",
        help="write the files only; no signal_diagnostics row",
    )
    sub.add_parser("list", help="registered features and signals")
    lg = sub.add_parser("ledger", help="screen history")
    lg.add_argument("--family")
    ll = sub.add_parser(
        "ledger-late",
        help="enter runs that never got a ledger row, from their committed record (G200)",
    )
    ll.add_argument(
        "entries", help="JSON entries file (alpha_research/signals/late.py)"
    )
    ll.add_argument(
        "--write",
        action="store_true",
        help="record the rows (default: check them and show them; no row is written, though a "
        "ledger from before G200 gains its three empty columns)",
    )
    args = parser.parse_args(argv)

    if args.cmd in ("screen", "condition") and not args.no_ledger:
        _refuse_recorded_pass(args.manifest if args.cmd == "screen" else args.spec)
        _require_thesis(args.manifest if args.cmd == "screen" else args.spec)
        _require_precheck(args.manifest if args.cmd == "screen" else args.spec)
    if args.cmd == "precheck":
        return _precheck_cmd(args)
    if args.cmd == "screen":
        from alpha_research.signals.screen import screen

        result = screen(args.manifest, clock=args.clock, record=not args.no_ledger)
        p = result["primary"]
        print(
            f"{result['verdict']}  {result['signal_id']}  {result['gate_statistic']}={p['mean']:.4f} "
            f"t={p['tstat']:.2f}  BH p={result['fdr'].get('bh_adjusted_p')}  -> {result['artifacts']}"
        )
        _note_dry_run(result)
        if not args.no_writeback and result["verdict"] in ("PASS", "FAIL"):
            _write_back(result, args.manifest)
        return 0
    if args.cmd == "condition":
        from alpha_research.signals.condition import condition, condition_summary

        result = condition(args.spec, clock=args.clock, record=not args.no_ledger)
        print(
            f"{result['verdict']}  {condition_summary(result)}  -> {result['artifacts']}"
        )
        _note_dry_run(result)
        if args.writeback and result["ledger"]["recorded"]:
            _write_back_condition(result, args.spec)
        return 0
    if args.cmd == "failtest":
        from alpha_research.signals.failtest import run_failtest

        res = run_failtest(args.spec, run=args.run, write=not args.no_write)
        for r in res["rows"]:
            print(f"{r['outcome']:28s} {r['proxy'] or '-':26s} {r['when']}")
        if not args.no_write:
            print(f"-> failtest.md for {res['test']}")
        return 0
    if args.cmd == "diagnose":
        return _diagnose_cmd(args)
    if args.cmd == "clock-rerun":
        return _clock_rerun_cmd(args)
    if args.cmd == "ledger-late":
        return _ledger_late_cmd(args)
    if args.cmd == "list":
        from alpha_research.signals.registry import features, signals

        for kind, table in (("feature", features()), ("signal", signals())):
            for name, entry in sorted(table.items()):
                print(f"{kind:8s} {name:20s} {entry.fn.__module__}")
        return 0
    from alpha_research.signals.ledger import SignalLedger

    df = SignalLedger().family_summary(args.family)
    cols = [
        "created_at",
        "signal_id",
        "family",
        "spec_hash",
        "p_value",
        "bh_adjusted_p",
        "verdict",
    ]
    print("no screens recorded" if df.empty else df[cols].to_string(index=False))
    for r in [] if df.empty else df[df["recorded_late"].eq(True)].itertuples():
        print(
            f"row {r.id} {r.signal_id}: recorded late, ran {r.ran_at} ({r.source_ref})"
        )
    return 0


def _signal_ledger():
    from alpha_research.signals.ledger import SignalLedger

    return SignalLedger()


def _ledger_late_cmd(args) -> int:
    from alpha_research.signals.late import (
        LateEntryRefused,
        describe,
        late_entries,
        load_entries,
    )
    from core.database import SessionLocal, init_db

    init_db()
    session = SessionLocal()
    try:
        done = late_entries(load_entries(args.entries), session, write=args.write)
    except LateEntryRefused as exc:
        raise SystemExit(f"refused, nothing written:\n{exc}")
    finally:
        session.close()
    for d in done:
        print(describe(d))
    print(
        f"{len(done)} rows written"
        if args.write
        else f"{len(done)} rows checked, nothing written (add --write)"
    )
    return 0


def _note_dry_run(result) -> None:
    """Say so when a run that recorded nothing wrote under ``_dry/``."""
    note = result.get("kept_apart")
    if note:
        print(
            f"nothing recorded: this run's files are under {note['written_under']}/ and "
            f"the spec's run folder is untouched ({note['reason']})"
        )


def _refuse_recorded_pass(path: str) -> None:
    """DX52: a recorded PASS is never screened again as a trial; say so first.

    ``screen`` / ``condition`` enforce the same rule themselves. This only keeps a user
    from being sent to write a thesis or run a spec-check for a spec that cannot be a
    trial again.
    """
    from alpha_research.signals.ledger import RecordedPass, recorded_pass_guard
    from alpha_research.signals.precheck import load_spec

    try:
        spec = load_spec(path)
    except Exception:  # noqa: BLE001 — a spec that does not load is refused further on
        return
    name = getattr(spec, "condition_id", None) or spec.signal_id
    try:
        recorded_pass_guard(_signal_ledger(), spec.spec_hash(), name)
    except RecordedPass as exc:
        raise SystemExit(f"refused: {exc}")


def _clock_rerun_cmd(args) -> int:
    from alpha_research.signals.diagnostics.clock_rerun import (
        ClockRerunRefused,
        clock_rerun,
    )

    try:
        res = clock_rerun(
            args.spec,
            clock=args.clock,
            ledger=_signal_ledger(),
            record=not args.no_ledger,
        )
    except ClockRerunRefused as exc:
        raise SystemExit(f"refused: {exc}")
    print(res["summary"])
    for name, check in res["rerun"]["checks"].items():
        print(f"  {'pass' if check['passed'] else 'FAIL'}  {name}")
    if res["verdict_differs"]:
        print(
            "WOULD NOT PASS at this clock. No verdict changes: the recorded PASS stands, "
            "and the difference is the owner's to weigh."
        )
    row = res["diagnostic_row"]
    logged = (
        f"signal_diagnostics row {row['id']}" if row else "no signal_diagnostics row"
    )
    print(f"-> {res['artifact']}  ({logged}; not a trial)")
    return 0


def _require_thesis(path: str) -> None:
    """DX16: a recorded trial states its economics first."""
    import yaml

    from alpha_research.signals.thesis import Thesis, ThesisMissing

    raw = yaml.safe_load(open(path)) or {}
    if not raw.get("thesis"):
        raise SystemExit(str(ThesisMissing(f"{path} has no thesis block (DX16)")))
    Thesis.model_validate(raw["thesis"])


def _require_precheck(path: str) -> None:
    """UP-15 Check A: refuse a recorded trial without a clear pre-check, with a clean message.

    ``screen`` / ``condition`` enforce the same rule themselves; this only turns the
    refusal into a CLI exit before any data is loaded.
    """
    from alpha_research.signals.precheck import PrecheckError, load_spec, require_clear

    try:
        require_clear(load_spec(path), spec_path=path)
    except PrecheckError as exc:
        raise SystemExit(
            f"refused: {exc}\nRun the spec-check skill first (.claude/skills/spec-check)."
        )


def _diagnose_cmd(args) -> int:
    from pathlib import Path

    from alpha_research.signals.diagnostics.run import diagnose_screen_run

    target = Path(args.target)
    if target.is_file():
        from alpha_research.signals.spec import load_signal_manifest
        from alpha_research.signals.store import run_dir

        target = run_dir(load_signal_manifest(target))
    if (target / "condition_eval.json").exists():
        raise SystemExit(
            f"{target} is a conditional test (condition_eval.json); the UP-23 diagnostics "
            "cover IC screens only for now"
        )
    if not (target / "stages").is_dir():
        raise SystemExit(f"no saved stages under {target}; nothing to diagnose")
    res = diagnose_screen_run(target, record=not args.no_ledger)
    print((target / "diagnostics" / "diagnostics.md").read_text())
    print(f"-> {res['artifact']}  ({len(res['recorded'])} signal_diagnostics rows)")
    return 0


def _precheck_cmd(args) -> int:
    import json
    from pathlib import Path

    from alpha_research.signals.precheck import (
        PrecheckError,
        describe,
        load_precheck,
        write_precheck,
    )

    if args.pc_cmd == "show":
        line = describe(args.spec)
        print(line)
        return 0 if line.startswith("CLEAR") else 1
    findings = json.loads(Path(args.findings).read_text())
    try:
        out = write_precheck(args.spec, findings, checker_session=args.checker_session)
    except PrecheckError as exc:
        raise SystemExit(f"not written: {exc}")
    pc = load_precheck(out)
    print(
        f"{pc.status.upper()}  {pc.spec_kind} {pc.spec_id} {pc.spec_hash[:12]}  -> {out}"
    )
    for f in pc.holds:
        print(f"  hold  {f.item}: {f.detail}")
    return 0


def _write_back(result: dict, manifest_path: str) -> None:
    """Record a PASS/FAIL on every IDEAS card the signal declares (idea funnel, WP-2.4)."""
    from pathlib import Path

    from alpha_research.ideas import record_screen, screen_summary
    from alpha_research.research_pack.withheld import is_withheld

    for idea in result.get("idea_ids") or []:
        try:
            record_screen(
                idea,
                date=result["screened_at"][:10],
                verdict=result["verdict"],
                signal_id=result["signal_id"],
                spec_hash=result.get("spec_hash", ""),
                summary=screen_summary(
                    result, withheld=is_withheld(Path(manifest_path).parent)
                ),
                manifest_path=manifest_path,
            )
            print(f"  recorded on {idea}")
        except (KeyError, ValueError) as exc:
            # the screen stands; the card needs a hand
            print(f"  could not record on {idea}: {exc}")


def _write_back_condition(result: dict, spec_path: str) -> None:
    """A conditional result on X's cards: PROVISIONAL, so X's own status is untouched.

    The card grammar has no conditional line type yet (follow-up); the conditional
    verdict travels in the summary.
    """
    from alpha_research.ideas import record_screen
    from alpha_research.signals.condition import condition_summary

    for idea in result.get("idea_ids") or []:
        try:
            record_screen(
                idea,
                date=result["screened_at"][:10],
                verdict="PROVISIONAL",
                signal_id=result["condition_id"],
                spec_hash=result["spec_hash"],
                summary=condition_summary(result),
                manifest_path=spec_path,
            )
            print(f"  recorded on {idea}")
        except (KeyError, ValueError) as exc:
            print(f"  could not record on {idea}: {exc}")


if __name__ == "__main__":
    sys.exit(main())
