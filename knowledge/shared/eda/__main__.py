"""EDA toolkit CLI (UP-21, DX42).

    python -m knowledge.shared.eda new IDEA-0NN --slug <topic> [--title ...]   # new EDA folder
    python -m knowledge.shared.eda run <folder>              # run the card's checks → eda_results.json + eda.md table
                                                             # (exit 2, nothing read: a script copies blank FRED rows, G129)
    python -m knowledge.shared.eda summary <folder> IDEA-0NN # eda.md from the template if missing, table from saved results
    python -m knowledge.shared.eda fill <folder>             # eda.md section 2 table from eda_results.json (no check re-run)
    python -m knowledge.shared.eda notebook <folder> [--force] | --all   # the read-only walkthrough notebook (G232)
    python -m knowledge.shared.eda check IDEA-0NN [--spec <spec>]   # spec-check item 7 (exit 1 on hold);
                                                             # a close needs its failure review, IDEA-094+ (G132)
    python -m knowledge.shared.eda looks IDEA-0NN            # P7 looks the ledger holds for a card
    python -m knowledge.shared.eda verify-events             # event anchors vs SPY / TLT / USO moves
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path


def _load_checks(folder: Path):
    spec = importlib.util.spec_from_file_location(
        f"eda_checks_{folder.name}", folder / "checks.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m knowledge.shared.eda")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new")
    p.add_argument("card")
    p.add_argument("--slug", required=True)
    p.add_argument("--title", default="")
    p = sub.add_parser("run")
    p.add_argument("folder", type=Path)
    p.add_argument("--only", nargs="*")
    p = sub.add_parser("summary")
    p.add_argument("folder", type=Path)
    p.add_argument("card")
    p.add_argument("--title", default="")
    p = sub.add_parser("fill")
    p.add_argument("folder", type=Path)
    p = sub.add_parser("notebook")
    p.add_argument("folder", nargs="?", type=Path)
    p.add_argument(
        "--all",
        action="store_true",
        help="every concluded EDA folder (the backfill; re-runnable)",
    )
    p.add_argument("--force", action="store_true", help="remake even when fresh")
    p.add_argument(
        "--no-run", action="store_true", help="write without executing (no outputs)"
    )
    p = sub.add_parser("check")
    p.add_argument("card")
    p.add_argument("--spec", type=Path)
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("looks")
    p.add_argument("card")
    sub.add_parser("verify-events")
    a = ap.parse_args(argv)

    if a.cmd == "new":
        from knowledge.shared.eda.scaffold import new_eda

        folder = new_eda(a.card, a.slug, a.title)
        print(
            f"created {folder}\nnext: fill eda_plan.md, commit it, add an *eda:* line to {a.card} "
            f"linking ../studies/{folder.name}/, then write checks.py and run the notebook"
        )
        return 0
    if a.cmd == "run":
        from knowledge.shared.eda.blank_rows import scan
        from knowledge.shared.eda.checks import run_checks
        from knowledge.shared.eda.report import implication_table, write_results

        blank = scan(sorted(a.folder.rglob("*.py")))
        if blank:
            for path, lines in blank.items():
                print(f"{path}: line {', '.join(map(str, lines))}", file=sys.stderr)
            print(
                "not run: these lines read a FRED frame of several series with "
                'reindex(method="ffill"), which leaves days blank (no interest, once filled '
                "with 0). Use load_cash(days) or load_fred(..., on=days).",
                file=sys.stderr,
            )
            return 2
        mod = _load_checks(a.folder)
        ctx = mod.build_context()
        results = run_checks(mod, ctx, a.only)
        out = write_results(results, a.folder)
        print(implication_table(results))
        print(f"\nwrote {out}")
        return 1 if any(r.status == "error" for r in results) else 0
    if a.cmd == "summary":
        from knowledge.shared.eda.scaffold import write_summary_template

        print(write_summary_template(a.folder, a.card, a.title))
        return 0
    if a.cmd == "fill":
        from knowledge.shared.eda.report import FillError, fill_table

        try:
            print(f"wrote the table of {fill_table(a.folder)} from the saved results")
        except FillError as exc:
            print(f"cannot fill: {exc}", file=sys.stderr)
            return 1
        return 0
    if a.cmd == "notebook":
        from knowledge.shared.eda import notebook as nbk

        root = Path(__file__).resolve().parents[3]
        folders = (
            nbk.concluded_folders(root) if a.all else [a.folder] if a.folder else []
        )
        if not folders:
            print("give a folder, or --all", file=sys.stderr)
            return 2
        failed = 0
        for f in folders:
            st, detail = nbk.build(f, run=not a.no_run, force=a.force)
            failed += st == "failed"
            print(f"{st:8} {Path(f).resolve().name}  {detail}")
        return 1 if failed else 0
    if a.cmd == "check":
        from knowledge.shared.eda.gate import gate

        res = gate(a.card, a.spec)
        if a.json:
            print(json.dumps(res, indent=2))
        else:
            print(
                f"{a.card}: eda {res['status'].upper()}"
                + ("" if res["required"] else " (not required)")
            )
            for f in res["findings"]:
                print(f"  [{f['result']}] {f['detail']}")
        return 1 if res["status"] == "hold" else 0
    if a.cmd == "looks":
        from knowledge.shared.eda.predictive import card_looks

        rows = card_looks(a.card)
        print(rows.to_string() if len(rows) else f"no P7 looks for {a.card}")
        return 0
    if a.cmd == "verify-events":
        from knowledge.shared.eda.data import load_etf_panel
        from knowledge.shared.eda.events import verify_events

        ret = load_etf_panel(["SPY", "TLT", "USO"], start="2006-01-01")["ret"]
        table = verify_events(ret["SPY"])
        for alt in ("TLT", "USO"):
            other = verify_events(ret[alt])
            table[f"ok_{alt}"] = other["ok"]
        table["ok_any"] = table[["ok", "ok_TLT", "ok_USO"]].any(axis=1)
        print(table.to_string())
        return 0 if table["ok_any"].all() else 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
