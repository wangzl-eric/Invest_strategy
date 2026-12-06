"""CLI of the shared deliverable builder: validate a folder of saved outputs, or build its page.

    python -m alpha_research.backtests.reporting.ml_deliverable validate <folder>
    python -m alpha_research.backtests.reporting.ml_deliverable build <folder> [--out PAGE] [--paths N]
    python -m alpha_research.backtests.reporting.ml_deliverable synthetic <folder> [--g55-size]
    python -m alpha_research.backtests.reporting.ml_deliverable mark-old <page>   # G49/G50's pages of 2026-12-04 only

Exit 0 done, 1 the folder breaks the schema or a page rule, 2 the command could not run.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .intuition import IntuitionError
from .page import BuildError, build, check_page
from .schema import SchemaError, load_deliverable, verify_inputs


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m alpha_research.backtests.reporting.ml_deliverable"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser(
        "validate", help="check a deliverable folder against ml_deliverable/1"
    )
    p.add_argument("folder")
    p = sub.add_parser("build", help="write deliverable.html from the saved outputs")
    p.add_argument("folder")
    p.add_argument("--out")
    p.add_argument(
        "--paths", type=int, default=None, help="normal-model paths (default 10,000)"
    )
    p = sub.add_parser(
        "synthetic", help="write the synthetic ML fixture (not a research result)"
    )
    p.add_argument("folder")
    p.add_argument(
        "--g55-size",
        action="store_true",
        help="G55's real size (104 ETFs, 2005-2025, two labels, five books): the page-size fixture",
    )
    p = sub.add_parser(
        "mark-old",
        help="add the real-run mark to a page made before the builder (G51e; the pages in legacy.OLD_PAGES only)",
    )
    p.add_argument("page")
    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            dlv = load_deliverable(Path(args.folder))
            print(
                f"OK: {dlv.folder} ({dlv.kind}, {dlv.source}; runs {', '.join(r.run_id for r in dlv.runs)})"
            )
            # a page built from these outputs must say where its numbers come from (G51e)
            page = dlv.folder / "deliverable.html"
            if page.exists():
                text = page.read_text(encoding="utf-8")
                if f";{verify_inputs(dlv.folder).stamp}" not in text:
                    print(
                        "NOTE: deliverable.html is older than the saved outputs (rebuild it); its marks not checked"
                    )
                else:
                    bad = [
                        f"{item}: {detail}"
                        for item, ok, detail in check_page(text, dlv.config, dlv.folder)
                        if not ok
                    ]
                    if bad:
                        raise BuildError("deliverable.html: " + "; ".join(bad))
                    print(
                        "OK: deliverable.html has its banner, title, basis labels and look rows"
                    )
        elif args.command == "build":
            kwargs = {"normal_paths": args.paths} if args.paths else {}
            done = build(
                Path(args.folder), Path(args.out) if args.out else None, **kwargs
            )
            print(
                f"OK: {done.path} {done.size_kb:,.0f} KB, inputs {done.inputs_sha256[:16]}"
            )
        elif args.command == "mark-old":
            from .legacy import check_old_page, mark, relative

            rel = relative(Path(args.page))
            print(f"OK: {mark(rel)}")
            for item, ok, detail in check_old_page(rel):
                print(f"  {'ok     ' if ok else 'missing'}  {item}: {detail}")
        else:
            from .synthetic import make, scale

            print(f"OK: {(scale if args.g55_size else make)(Path(args.folder))}")
    except (SchemaError, IntuitionError, BuildError) as exc:
        print(f"FAIL: {exc}")
        return 1
    except Exception as exc:  # noqa: BLE001 — say why the command could not run
        print(f"ERROR: {type(exc).__name__}: {exc}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
