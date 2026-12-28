"""IDEA-117: write the tables, print the end word and the closing line of IDEA-061 (plan section 6).

Written 2026-12-27 (goal G304) before any data run. Run it on this Mac, after the rows:

    python -m knowledge.shared.eda run knowledge/studies/2026-12-27_eda_hurried-funds
    python knowledge/studies/2026-12-27_eda_hurried-funds/outputs.py

Two folders, two sources, and no third way:

* ``tables/`` and ``end_word.json`` may be committed. They are made from ``context.public(ctx)``,
  which has no price part, and from the words of the rows.
* ``data/`` holds every number made from a settle, and every count or date taken from the CME files. Git ignores the folder. Its tables end in
  ``.tsv`` on purpose: the shared walkthrough notebook (``eda notebook``, made again whenever a
  concluded ``eda.md`` is written) shows every ``.csv`` and ``.json`` of a study, those in ``data/``
  first, and is committed with what it shows. It does not pick up ``.tsv``.
"""

from __future__ import annotations

import json
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace
from typing import Mapping, NamedTuple, Sequence

import pandas as pd

from knowledge.shared.eda.checks import run_checks
from knowledge.shared.eda.report import results_json

HERE = Path(__file__).resolve().parent
_HERE = f"knowledge.studies.{HERE.name}"
checks = import_module(f"{_HERE}.checks")


class Place(NamedTuple):
    folder: str
    ending: str
    sep: str


FOR_THE_REPO, THIS_MAC_ONLY = Place("tables", ".csv", ","), Place("data", ".tsv", "\t")
END_WORD, RESULTS = "end_word.json", "eda_results.json"


# Counts and dates taken from the CME files (goal G315): no settle, but made from licensed files.
FILE_TABLES = ("complete_share", "missing_sessions")
FILE_COLUMNS = ["weeks with a price", "sessions the files lack"]


def apart(shown: Mapping[str, pd.DataFrame]) -> tuple[dict, dict]:
    """The tables for the repo, and what of them stays on this Mac."""
    repo = {k: v for k, v in shown.items() if k not in FILE_TABLES}
    mac = {k: shown[k] for k in FILE_TABLES}
    mac["price_files"] = repo["audit"][["market", *FILE_COLUMNS]]
    repo["audit"] = repo["audit"].drop(columns=FILE_COLUMNS)
    return repo, mac


def write(tables: Mapping[str, pd.DataFrame], home: Path, place: Place) -> None:
    folder = home / place.folder
    folder.mkdir(exist_ok=True)
    for name, table in tables.items():
        path = folder / f"{name}{place.ending}"
        table.to_csv(path, sep=place.sep, index=False, float_format="%.6g")


def same_as_saved(results: Sequence, home: Path) -> None:
    """The rows as computed now must be the rows the tool wrote: one run, one set of numbers."""
    saved = {row["check"]: row for row in json.loads((home / RESULTS).read_text())}
    for row in json.loads(json.dumps(results_json(results), default=str)):
        old = saved.get(row["check"], {})
        for key in ("status", "numbers", "note"):
            if json.dumps(row[key]) != json.dumps(old.get(key)):
                raise ValueError(
                    f"{row['check']}: {RESULTS} has another {key}; run the rows again"
                )


def the_word(results: Sequence, speaking: pd.DataFrame) -> dict:
    """What the code says at the end. A row in error gives no word."""
    end = checks.words.end_word({r.check.name: r.status for r in results})
    slow = checks.tables.slow_answer(speaking)
    return {
        "IDEA-117": end.word,
        "because of": end.because,
        "named beside it": end.beside,
        "IDEA-061": checks.words.line_for_061(
            slow["same_pair"], slow["episodes_a_year"]
        ),
        "IDEA-061, from": slow,
    }


def save(ctx: SimpleNamespace, home: Path) -> dict:
    """Everything is computed first; nothing is written when a step fails."""
    local = checks.price_tables.all_tables(ctx)
    shown = checks.tables.all_tables(checks.context.public(ctx))
    results = run_checks(checks, ctx)
    same_as_saved(results, home)
    word = the_word(results, shown["speaking"])
    repo, mac = apart(shown)
    write({**local, **mac}, home, THIS_MAC_ONLY)
    write(repo, home, FOR_THE_REPO)
    (home / END_WORD).write_text(json.dumps(word, indent=2) + "\n")
    return word


if __name__ == "__main__":
    print(json.dumps(save(checks.build_context(), HERE), indent=2))
