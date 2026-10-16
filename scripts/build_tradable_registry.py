"""Build the LOCAL tradable-instrument list from the owner's compliance PDF.

    python scripts/build_tradable_registry.py --pdf /path/to/compliance_list.pdf

Writes ``<main checkout>/config/local/tradable_instruments.yaml`` (gitignored).
Keeps only ticker, region, asset class, kind (etf | index) and name — never
internal IDs or ISINs. The list is private: never commit it, never print it.

Rows look like (``pdftotext -layout``, columns separated by 2+ spaces)::

    <row> <page> <ticker> <region> <isin> <internal id> <name> <issuer> <asset class>

Index rows are recognised by the asset-class column (some carry region USA, not INDEX).
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.universe import LOCAL_LIST_PATH  # noqa: E402

_ROW_RE = re.compile(r"^\s*\d+\s+[\d\-]+\s+\S")
_SPLIT_RE = re.compile(r"\s{2,}")
_TICKER_RE = re.compile(r"^\*?[A-Z0-9][A-Z0-9.\-]*$")


def parse_line(line: str) -> Optional[Dict[str, str]]:
    """Parse one layout line into a row dict, or None for non-data lines."""
    if not _ROW_RE.match(line):
        return None
    fields = [f.strip() for f in _SPLIT_RE.split(line.strip()) if f.strip()]
    if len(fields) < 5:
        return None
    ticker, region = fields[2], fields[3].upper()
    if not _TICKER_RE.match(ticker) or not region.isalpha():
        return None
    asset_class = fields[-1]
    kind = "index" if asset_class.lower() == "index" or region == "INDEX" else "etf"
    # name sits after the ISIN + internal-id columns when both are present
    name = fields[6] if len(fields) >= 9 else ""
    return {
        "ticker": ticker.lstrip("*"),
        "region": region,
        "asset_class": asset_class,
        "kind": kind,
        "name": name,
    }


def parse_text(text: str) -> List[Dict[str, str]]:
    rows, seen = [], set()
    for line in text.splitlines():
        row = parse_line(line)
        if row and (row["ticker"], row["region"]) not in seen:
            seen.add((row["ticker"], row["region"]))
            rows.append(row)
    return rows


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pdf", required=True, type=Path)
    ap.add_argument("--out", type=Path, default=LOCAL_LIST_PATH)
    args = ap.parse_args(argv)

    text = subprocess.run(
        ["pdftotext", "-layout", str(args.pdf), "-"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    rows = parse_text(text)
    if not rows:
        print("no rows parsed — check the PDF layout", file=sys.stderr)
        return 1
    args.out.parent.mkdir(parents=True, exist_ok=True)
    # Self-ignoring directory: stays out of git even without the root .gitignore rule.
    (args.out.parent / ".gitignore").write_text("*\n")
    args.out.write_text(
        "# LOCAL ONLY — never commit (repo is public). Built by "
        "scripts/build_tradable_registry.py\n"
        + yaml.safe_dump(
            {"version": 1, "source": args.pdf.name, "instruments": rows},
            sort_keys=False,
            allow_unicode=True,
        )
    )
    by_region: Dict[str, int] = {}
    for r in rows:
        by_region[r["region"]] = by_region.get(r["region"], 0) + 1
    n_index = sum(r["kind"] == "index" for r in rows)
    print(f"wrote {len(rows)} instruments ({n_index} index rows) -> {args.out}")
    print("by region:", dict(sorted(by_region.items())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
