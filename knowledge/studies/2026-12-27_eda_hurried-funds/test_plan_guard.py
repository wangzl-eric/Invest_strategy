"""What must stay true of this folder before and after the run (plan section 7, goal G304).

Run: python -m pytest knowledge/studies/2026-12-27_eda_hurried-funds/test_plan_guard.py
"""

from __future__ import annotations

import csv
import importlib.util
import json
import re
from pathlib import Path

from knowledge.shared.eda.checks import collect
from knowledge.shared.eda.report import plan_rows

HERE = Path(__file__).resolve().parent


def _checks():
    spec = importlib.util.spec_from_file_location("idea117_checks", HERE / "checks.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_notebook_shows_no_number_of_a_price_row():
    """The walkthrough carries outputs (2026-12-28); what stands beside a price row in them must be words."""
    text = (HERE / "eda.ipynb").read_text()
    plan = (
        HERE / "eda_plan.md"
    ).read_text()  # the lines fixed beforehand may stand there
    assert "event_windows" not in text
    names = _checks().PRICE_ROWS + _checks().FILE_ROWS
    for cell in json.loads(text)["cells"]:
        for line in json.dumps(cell.get("outputs", []), ensure_ascii=False).split(
            "<tr"
        ):
            if any(n in line for n in names):
                words = re.sub(r"<[^>]*>|&[a-z#0-9]+;|\\\\n", " ", line)
                numbers = re.findall(r"\d+\.\d+|\d+(?= ?%)", words)
                assert not [n for n in numbers if n not in plan], words[:300]


def test_checks_are_the_rows_of_the_plan():
    mod = _checks()
    rows = plan_rows(HERE / "eda_plan.md")
    assert [r["check"].strip("`") for r in rows] == [f.__name__ for f in collect(mod)]
    assert {r["check"].strip("`"): r["role"] for r in rows} == mod.ROLE
    assert set(mod.PRICE_ROWS) <= set(mod.ROLE)


def test_price_rows_carry_no_number():
    path = HERE / "eda_results.json"
    if not path.exists():
        return
    price = _checks().PRICE_ROWS + _checks().FILE_ROWS
    for row in json.loads(path.read_text()):
        if row.get("name", row.get("check")) in price:
            assert not row.get("numbers"), row
            assert not re.search(r"\d", str(row.get("note") or "")), row


def test_no_price_picture_is_tracked():
    names = [p.name for p in (HERE / "eda_assets").glob("*")]
    assert not [
        n for n in names if re.search(r"price|cost|carry|momentum|settle", n)
    ], names


def test_release_dates_say_what_the_plan_says():
    with (HERE / "release_dates.csv").open() as f:
        rows = [r for r in csv.DictReader(f) if r["positions_date"] < "2022"]
    public = [r["public_before_monday"] for r in rows]
    assert (len(rows), public.count("no"), public.count("unknown")) == (626, 56, 1)
