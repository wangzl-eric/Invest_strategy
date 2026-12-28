"""E-05, E-06, E-17: the old mistakes are put back in a small made-up repository and must be refused (guards.stats)."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd
import pytest
import yaml

from alpha_research.signals import evaluate as ev
from knowledge.shared import guards
from knowledge.shared.guards import Hit, Repo, tied_books
from knowledge.shared.guards.right_way import ACTED, acted, mean_t
from knowledge.shared.guards.stats import GUARDS, LOOKS, RIGHT_T

pytestmark = pytest.mark.unit

OLD = "knowledge/studies/2026-11-30_eda_old"
NEW = "knowledge/studies/2027-01-05_eda_new"
SPEC = "alpha_research/research/signals/s_idea900/signal.yaml"
GATE = "alpha_research/research/conditions/c/condition.yaml"
# Places that may stay for good, at most. The list may only get shorter: lower the number when one goes.
MOST_KNOWN = {"E-05": 0, "E-06": 0, "E-17": 0}


def look(**more: Any) -> Dict[str, Any]:
    row = {"card": "IDEA-900", "look_id": "P7-1", "family": "f", "ledger_id": 900}
    return {**row, "recorded": True, **more}


def hits(tmp_path: Path, kind: str, files: Dict[str, Any]) -> List[Hit]:
    for name, text in files.items():
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            text if isinstance(text, str) else json.dumps(text), encoding="utf-8"
        )
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    return list(GUARDS[kind](Repo(tmp_path)))


def test_the_known_list_does_not_grow():
    held = guards.known()
    for kind, most in MOST_KNOWN.items():
        assert len(held.get(kind, {})) <= most, kind


# ------------------------------------------------------------------ E-05

TABLE = {RIGHT_T: "| IDEA-900 P7-1 | 21 | 127 | 2.97 | **1.91** | 21 → 1 |\n"}


@pytest.mark.parametrize(
    "text, refused",
    [
        (
            "The main link holds ($t$ 2.97).",
            True,
        ),  # IDEA-058, as it stood before 2026-12-22
        ("The main link holds ($t$ 1.91; the ledger row says 2.97).", False),
        ("The spread moved 2.97% that day.", False),
        ("The link is negative (t −2.97).", False),  # another number: the sign differs
    ],
)
def test_a_text_that_keeps_a_t_with_the_small_error(tmp_path, text, refused):
    files = {**TABLE, f"{OLD}/{LOOKS}": [look()], f"{OLD}/eda.md": text + "\n"}
    assert bool(hits(tmp_path, "E-05", files)) is refused


def test_the_card_and_the_page_are_read_too(tmp_path):
    files = {
        **TABLE,
        f"{OLD}/{LOOKS}": [look()],
        f"{OLD}/page.html": "<p>t 值 <b>2.97</b></p>",
        "knowledge/reports/IDEAS.md": "### IDEA-900 · x\nP7-1 $t$ 2.97\n### IDEA-901 · y\nP7-1 $t$ 1.91\n",
    }
    assert {h.path.rsplit("/", 1)[-1] for h in hits(tmp_path, "E-05", files)} == {
        "page.html",
        "IDEAS.md",
    }


@pytest.mark.parametrize(
    "line, refused",
    [
        ("t = stats.ttest_1samp(x, 0)", True),
        ("se = x.std() / np.sqrt(len(x))", True),
        ("se = x.std() / math.sqrt(n)", True),
        ("fit = sm.OLS(y, X).fit()", True),
        ("fit = sm.OLS(y, X).fit(cov_type='HAC', cov_kwds={'maxlags': 5})", False),
        ("r = mean_nw(x)", True),
        ("r = mean_nw(x, lags=3)", False),
        (
            "r = mean_nw(x.dropna().reset_index(drop=True), lags=3)",
            True,
        ),  # nine years between two rows
        ("r = mean_t(x, window=12)", False),
        ("vol = x.std() * np.sqrt(252)", False),
        (
            "# no overlap: one row a year, each its own window\nt = stats.ttest_1samp(x, 0)",
            False,
        ),
    ],
)
def test_new_study_code_uses_the_shared_error(tmp_path, line, refused):
    files = {f"{NEW}/checks.py": line + "\n"}
    assert bool(hits(tmp_path, "E-05", files)) is refused


def test_mean_t_allows_for_overlap_gaps_and_repeated_dates():
    # plain arithmetic, no market: twelve-month sums of a series that changes sign once a year
    months = pd.period_range("2000-01", periods=240, freq="M")
    step = pd.Series(np.where(np.arange(240) // 12 % 3 == 0, -1.0, 1.0), index=months)
    summed = step.rolling(12).sum().dropna()
    plain = summed.mean() / (summed.std() / np.sqrt(len(summed)))
    assert mean_t(summed, window=12)["t"] < plain / 2
    # the same rows for ten countries are the same information: the t must not grow
    ten = pd.concat([summed] * 10)
    assert mean_t(ten, window=12)["t"] == pytest.approx(mean_t(summed, window=12)["t"])
    # two halves far apart are not neighbours: moving the second half away changes the overlap across the join only
    far = summed.copy()
    far.index = summed.index[:114].append(summed.index[114:] + 600)
    assert mean_t(far, window=12)["t"] != mean_t(summed, window=12)["t"]
    with pytest.raises(ValueError):
        mean_t(summed, window=0)


# ------------------------------------------------------------------ E-06


@pytest.mark.parametrize(
    "rows, refused",
    [
        ([look()], False),
        (
            [look(ledger_id=None)],
            True,
        ),  # read, never booked: seven such rows on 2026-12-21
        ([look(recorded=False)], True),
        ([look(), look(look_id="P7-2")], True),  # two looks on one ledger row
        ([look(), look(look_id="P7-2", ledger_id=901)], False),
    ],
)
def test_every_look_has_its_own_ledger_row(tmp_path, rows, refused):
    assert bool(hits(tmp_path, "E-06", {f"{OLD}/{LOOKS}": rows})) is refused


@pytest.mark.parametrize(
    "text, refused",
    [
        ("No predictive look was read.", True),
        ("One counted look was read.", False),
        ("Three P7 looks were read.", True),
        ("At most three P7 looks are allowed.", False),
        (
            "No predictive look was read.\n2026-12-20: one look was read after all.",
            False,
        ),
    ],
)
def test_the_text_admits_the_looks_it_took(tmp_path, text, refused):
    files = {f"{OLD}/{LOOKS}": [look()], f"{OLD}/eda.md": "# t\n\n" + text + "\n"}
    assert bool(hits(tmp_path, "E-06", files)) is refused


@pytest.mark.parametrize(
    "n, day, refused",
    [(1, "2027-01-05", True), (2, "2027-01-05", False), (1, "2026-12-01", False)],
)
def test_a_new_spec_counts_the_looks_before_it(tmp_path, n, day, refused):
    spec = f"# {day}: written\nidea_id: IDEA-900\nfamily: f\nn_trials: {n}\n"
    files = {f"{OLD}/{LOOKS}": [look()], SPEC: spec}
    assert bool(hits(tmp_path, "E-06", files)) is refused


# ------------------------------------------------------------------ E-17

HEAD = "# The equity book goes to cash on days VIX is above VIX3M.{}\nschema_version: 1\nrebalance: {}\n"


@pytest.mark.parametrize(
    "more, step, refused",
    [
        ("", "monthly", True),  # IDEA-047, as it stood before 2026-12-23
        (" Read at month-end rebalances only.", "monthly", False),
        ("", "daily", False),
    ],
)
def test_a_daily_rule_that_is_read_once_a_month(tmp_path, more, step, refused):
    assert bool(hits(tmp_path, "E-17", {GATE: HEAD.format(more, step)})) is refused


def test_a_new_rule_needs_a_record_of_how_often_it_acted(tmp_path):
    files = {
        f"{NEW}/eda.md": "The kill switch closes the book.\n",
        f"{NEW}/data/daily_returns.csv": "date\n",
    }
    assert hits(tmp_path / "a", "E-17", files)
    row = acted("kill switch", has_data=[True] * 4, changed=[False, True, False, False])
    assert hits(tmp_path / "b", "E-17", {**files, f"{NEW}/{ACTED}": [row]}) == []
    silent = {
        **row,
        "with_data": 1,
    }  # the credit rule of the sector rotation: no data on 90% of dates
    assert hits(tmp_path / "c", "E-17", {**files, f"{NEW}/{ACTED}": [silent]})
    said = {**silent, "says": "The switch had data on 1 of 4 dates."}
    assert hits(tmp_path / "d", "E-17", {**files, f"{NEW}/{ACTED}": [said]})
    files[f"{NEW}/eda.md"] += "The switch had data on 1 of 4 dates.\n"
    assert hits(tmp_path / "e", "E-17", {**files, f"{NEW}/{ACTED}": [said]}) == []


def test_acted_refuses_a_rule_that_never_acted_unless_it_is_said():
    with pytest.raises(ValueError):
        acted("cap", has_data=[True, True], changed=[False, False])
    assert (
        acted(
            "cap",
            has_data=[True, True],
            changed=[False, False],
            says="The cap never bound.",
        )["acted"]
        == 0
    )


# ------------------------------------------------------------------ the attack of 2026-12-24: mistakes that got through


@pytest.mark.parametrize(
    "words, refused",
    [
        ("没有做预测检验。", True),
        ("预测检验做了一次（P7-1）。", False),
    ],
)
def test_a_chinese_text_that_denies_its_look(tmp_path, words, refused):
    study = "knowledge/studies/2026-12-26_eda_x"
    files = {f"{study}/eda.md": f"# x\n\n{words}\n", f"{study}/p7_looks.json": [look()]}
    assert bool(hits(tmp_path, "E-06", files)) == refused


# ------------------------------------------------------------------ E-17: equal scores at the last place (G302)


def test_tied_names_share_the_places_that_are_left():
    scores = pd.DataFrame(
        {"A": [1.0, 3.0, 1.0], "B": [2.0, 2.0, 1.0], "C": [2.0, 1.0, np.nan]}
    )
    one = tied_books.share_equally(scores, 1)
    assert one.to_numpy().tolist() == [[0, 0.5, 0.5], [1, 0, 0], [0.5, 0.5, 0]]
    assert tied_books.at_the_cut(scores, 1).tolist() == [True, False, True]
    two = tied_books.share_equally(scores, 2)
    assert two.to_numpy().tolist() == [[0, 0.5, 0.5], [0.5, 0.5, 0], [0.5, 0.5, 0]]
    assert not tied_books.at_the_cut(scores, 2).any()
    # what the screen books today: nothing where two names tie for its one place (IDEA-017)
    held = ev.long_only_book(scores, "cross_sectional", 3)[1]
    assert held.sum(axis=1).tolist() == [0, 1, 0]


RANKED = "scope: cross_sectional\n"
REPORT = "<!-- research-pack fingerprint: a spec: 0123456789ab clock: 2025-03-25 -->\n"


@pytest.mark.parametrize(
    "record, faults, refused",
    [
        ("{}", "[]", "nobody counted"),
        ("{book: top_1, at_the_cut: none}", "[]", ""),
        ("{book: top_1, at_the_cut: 155 of 258}", "[]", "did not hold"),
        ("{book: top_1, at_the_cut: some}", "[]", "did not hold"),
        (
            "{book: top_1, at_the_cut: some}",
            "[{run: s_idea900@0123456789ab, corrected: {top_1: x.csv.gz}}]",
            "",
        ),
    ],
)
def test_a_book_that_equal_scores_emptied_is_refused(tmp_path, record, faults, refused):
    row = "" if record == "{}" else f"s_idea900@0123456789ab: {record}\n"
    files = {
        SPEC: RANKED,
        str(Path(SPEC).with_name("report.md")): REPORT,
        tied_books.RECORD: row,
        tied_books.FAULTS: faults,
    }
    got = [h.what for h in hits(tmp_path, "E-17", files)]
    assert [refused in w for w in got] == ([True] if refused else [])


def test_the_committed_record_is_what_the_saved_runs_say():
    data = Path(os.environ.get("IBKR_SHARED_ROOT", str(guards.ROOT))) / "data"
    got = tied_books.saved(data)
    if not got:
        pytest.skip("the saved runs are not on this machine")
    record = yaml.safe_load(
        (guards.ROOT / tied_books.RECORD).read_text(encoding="utf-8")
    )
    assert got == record
