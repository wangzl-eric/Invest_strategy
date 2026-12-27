"""Equal scores at the last place of a screen's "buy the best k" book (G302, 2026-12-27; part of E-17).

A screen of a ranking signal saves a long-only book of the best third, ``portfolio_top_<k>``. Names with one score share
their average rank, and the book keeps ranks up to k. Two names tied for one place both have rank 1.5, so neither is
kept: IDEA-017's book, where the two credit funds always share a score, stood empty on 155 of 258 rebalance dates while
its rule said "buy credit".

    python -m knowledge.shared.guards ties            # every saved run: how often equal scores meet the last place
    python -m knowledge.shared.guards ties --write    # and bring tied_books.yaml, the committed record, up to date

Only exactly equal scores are counted. Scores that differ by a rounding error decide the last place by chance and count as
"none": in the runs counted on 2026-12-27 that is one date, IDEA-055 on 2010-08-11, one of 216, where all twelve scores
are zero up to rounding.

The saved runs are not in git, so the record is what the check reads in CI (``unlisted``): a recorded ranking screen must
be in it, and a book with such dates must have a corrected series in ``home/basket_faults.yaml``. Nothing here changes how
a screen books equal scores (``signals/evaluate.py``): that is a definition, and the owner's.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, Iterator, Optional, Sequence

import numpy as np
import pandas as pd
import yaml

from knowledge.shared.guards import ROOT, Hit, Repo

RECORD = "knowledge/shared/guards/tied_books.yaml"
FAULTS = "alpha_research/research_pack/home/basket_faults.yaml"
SPECS = "alpha_research/research/signals/*/signal.yaml"
HEAD = (
    "# Saved long-only books of ranking screens, and how often equal scores met the last place (guard E-17, G302).\n"
    "# Written by `python -m knowledge.shared.guards ties --write`, never by hand. none = on no rebalance date;\n"
    "# some = yes, and the count is not written here because the run reads exchange data.\n"
)
#: kinds of input whose counts may stand in a public file, as home/zh_front.py has them
_OPEN = ("etf_bars", "fred")


def share_equally(scores: pd.DataFrame, k: int) -> pd.DataFrame:
    """The best-k book with tied names sharing the places that are left: weights a date, summing to 1.

    Without equal scores at the last place it is the screen's own book. A date with fewer than k names holds them all.
    """
    above = scores.rank(axis=1, ascending=False, method="min") - 1
    same = scores.rank(axis=1, ascending=False, method="max") - above
    place = ((k - above) / same).clip(lower=0.0, upper=1.0)
    total = place.sum(axis=1)
    return place.div(total.where(total > 0), axis=0).fillna(0.0)


def at_the_cut(scores: pd.DataFrame, k: int) -> pd.Series:
    """True on the dates where one score is shared by a name inside the best k and a name outside."""
    above = scores.rank(axis=1, ascending=False, method="min") - 1
    last = scores.rank(axis=1, ascending=False, method="max")
    return ((above < k) & (last > k)).any(axis=1)


def count(run: Path) -> Optional[Dict[str, Any]]:
    """What a saved run (``data/signal_runs/<signal_id>/<spec_hash>``) says; None when it saved no best-k book."""
    books = sorted((run / "stages/05_portfolio").glob("portfolio_top_*.parquet"))
    if not books:
        return None
    k = int(re.fullmatch(r"portfolio_top_(\d+)", books[0].stem)[1])
    told = json.loads((run / "signal_eval.json").read_text(encoding="utf-8"))
    days = pd.read_parquet(run / "stages/04_eval/open_to_open.parquet")
    scores = pd.read_parquet(run / "stages/03_scores/scores.parquet")
    scores = scores.reindex(index=days.index, columns=days.columns)
    read = np.arange(len(scores)) % int(told["rebalance_days"]) == 0
    seen = scores[read & scores.notna().any(axis=1).to_numpy()]
    tied = at_the_cut(seen, k)
    kept = (seen.rank(axis=1, ascending=False) <= k).any(axis=1)
    return {
        "book": f"top_{k}",
        "dates": len(seen),
        "tied": int(tied.sum()),
        "empty": int((tied & ~kept).sum()),
    }


def _open(repo_root: Path, signal_id: str) -> bool:
    """Whether every input of the spec is public data; False where that cannot be read."""
    file = repo_root / SPECS.replace("*", signal_id)
    if not file.is_file():
        return False
    inputs = (yaml.safe_load(file.read_text(encoding="utf-8")) or {}).get("inputs")
    return bool(inputs) and all(
        isinstance(i, dict) and i.get("kind") in _OPEN for i in inputs
    )


def saved(data: Path, repo_root: Path = ROOT) -> Dict[str, Dict[str, Any]]:
    """run (``<signal_id>@<first 12 of the spec hash>``) -> its line of the record, for every saved run with such a book."""
    out: Dict[str, Dict[str, Any]] = {}
    for run in sorted((data / "signal_runs").glob("*/*/")):
        n = count(run) if (run / "signal_eval.json").is_file() else None
        if n is None:
            continue
        row: Dict[str, Any] = {"book": n["book"], "at_the_cut": "none"}
        if n["tied"] and _open(repo_root, run.parent.name):
            row |= {
                "at_the_cut": f"{n['tied']} of {n['dates']}",
                "left_empty": n["empty"],
            }
        elif n["tied"]:
            row["at_the_cut"] = "some"
        out[f"{run.parent.name}@{run.name[:12]}"] = row
    return out


# ---------------------------------------------------------------- the check over committed files (part of E-17)


def _rows(repo: Repo, path: str) -> Any:
    return yaml.safe_load(repo.text(path)) or {} if (repo.root / path).is_file() else {}


def unlisted(repo: Repo) -> Iterator[Hit]:
    """A recorded ranking screen nobody counted, and a best-k book with equal scores at the cut and no corrected series."""
    record, faults = _rows(repo, RECORD), _rows(repo, FAULTS)
    mended = {str(x.get("run")): x.get("corrected") or {} for x in faults or []}
    for path in repo.files(SPECS):
        spec = yaml.safe_load(repo.text(path))
        if not isinstance(spec, dict) or spec.get("scope") != "cross_sectional":
            continue
        folder = (repo.root / path).parent
        report = folder / "report.md"
        if not report.is_file() and not (folder / "WITHHELD.md").is_file():
            continue  # not recorded yet
        said = report.read_text(encoding="utf-8")[:400] if report.is_file() else ""
        spec_hash = re.search(r"\bspec: ([0-9a-f]{12})", said)
        run = f"{folder.name}@{spec_hash[1] if spec_hash else ''}"
        if not any(str(r).startswith(run) for r in record):
            yield Hit(
                "E-17",
                path,
                0,
                f"{folder.name}: nobody counted how often equal scores met the last place of its long-only book",
                "run python -m knowledge.shared.guards ties --write where the saved runs are, and commit the record",
            )
    if repo.files(RECORD, FAULTS):
        for run, row in record.items():
            if row["at_the_cut"] != "none" and row["book"] not in mended.get(run, {}):
                yield Hit(
                    "E-17",
                    RECORD,
                    0,
                    f"{run}: equal scores met the last place of {row['book']} ({row['at_the_cut']}), so it did not hold what its rule says",
                    f"book it again with tied_books.share_equally and name the file under corrected: in {FAULTS}",
                )


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m knowledge.shared.guards ties",
        description="Equal scores at the last place of every saved best-k book.",
    )
    ap.add_argument(
        "--write", action="store_true", help=f"write the committed record {RECORD}"
    )
    a = ap.parse_args(argv)
    rows = saved(Path(os.environ.get("IBKR_SHARED_ROOT", str(ROOT))) / "data")
    if not rows:
        print("no saved run with a best-k book here: set IBKR_SHARED_ROOT")
        return 2
    for run, row in rows.items():
        empty = f", {row['left_empty']} left empty" if "left_empty" in row else ""
        print(f"{run} {row['book']}: {row['at_the_cut']}{empty}")
    file = ROOT / RECORD
    old = yaml.safe_load(file.read_text(encoding="utf-8")) if file.is_file() else {}
    if a.write:
        body = yaml.safe_dump(rows, sort_keys=True, allow_unicode=True)
        file.write_text(HEAD + body, encoding="utf-8")
    elif rows != old:
        print(f"{RECORD} is behind: run with --write")
        return 1
    return 0
