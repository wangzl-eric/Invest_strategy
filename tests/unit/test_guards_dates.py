"""E-01 to E-04: the old mistakes are put back in a small made-up repository and must be refused (knowledge.shared.guards.dates)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd
import pytest

from knowledge.shared import guards
from knowledge.shared.guards import Hit, Repo
from knowledge.shared.guards.dates import GUARDS
from knowledge.shared.guards.right_way import by_day

pytestmark = pytest.mark.unit

RUNNERS = (
    "allocator_book",
    "base_book",
    "composite",
    "sector_rotation",
    "vol_conditioned_reversal",
)
OLD = "knowledge/studies/2026-12-08_eda_old"
NEW = "knowledge/studies/2027-01-05_eda_new"
# Places that may stay for good, at most. The list may only get shorter: lower the number when one goes.
MOST_KNOWN = {"E-01": 6, "E-02": 0, "E-03": 10, "E-04": 0}


def repo_of(tmp_path: Path, files: Dict[str, str]) -> Repo:
    for name, text in files.items():
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    return Repo(tmp_path)


def hits(tmp_path: Path, kind: str, files: Dict[str, str]) -> List[Hit]:
    return list(GUARDS[kind](repo_of(tmp_path, files)))


def test_the_known_list_does_not_grow():
    held = guards.known()
    for kind, most in MOST_KNOWN.items():
        assert len(held.get(kind, {})) <= most, kind


# ------------------------------------------------------------------ E-01

STATE = 'reg = load_regimes(["vol_spike"], clock=C)\nx = ret[reg["vol_spike"] == 1].mean()\n'


def test_a_study_of_spike_days_must_say_which_day(tmp_path):
    # the real case: IDEA-081 read the day after the spike as the day of the spike, and the sign of the gap changed
    out = hits(tmp_path, "E-01", {f"{OLD}/checks.py": STATE, f"{OLD}/eda.md": "x\n"})
    assert [h.path for h in out] == [f"{OLD}/eda.md"]
    assert "vol_spike" in out[0].what and "Which day" in out[0].fix


@pytest.mark.parametrize(
    "line",
    [
        "Which day: `vol_spike` by the known day, one session after the close.",
        "- **Which day:** vol_spike by the known day.",
        "按哪一天：vol_spike 按知道的那天。",
    ],
)
def test_the_stated_day_passes(tmp_path, line):
    files = {f"{OLD}/checks.py": STATE, f"{OLD}/eda.md": line + "\n"}
    assert hits(tmp_path, "E-01", files) == []


def test_new_code_that_says_own_day_must_move_the_state(tmp_path):
    say = {f"{NEW}/eda.md": "Which day: vol_spike by the own day.\n"}
    assert hits(tmp_path / "a", "E-01", {**say, f"{NEW}/checks.py": STATE})
    moved = STATE + 'own = by_day(reg["vol_spike"], day="own")\n'
    assert hits(tmp_path / "b", "E-01", {**say, f"{NEW}/checks.py": moved}) == []


def test_new_study_with_any_fred_series_says_the_day(tmp_path):
    code = {f"{NEW}/checks.py": 'y = load_fred(["DGS10"], on=days)\n'}
    assert hits(tmp_path / "a", "E-01", code)
    say = {f"{NEW}/eda.md": "Which day: DGS10 by the known day.\n"}
    assert hits(tmp_path / "b", "E-01", {**code, **say}) == []


@pytest.mark.parametrize(
    "line, refused",
    [
        ('dx = ctx.fred["DTWEXBGS"].pct_change()', True),  # IDEA-083, as it stood
        ('dy = ctx.fred["DGS10"].diff()', True),
        ('w = ctx.fred["WALCL"]\ndw = w.diff()', True),
        ('dw = ctx.fred["WALCL"].pct_change(13)', False),  # a quarter, not a day
        ('dx = nb.fred("DTWEXBGS", END).pct_change()', False),
        ('v = ctx.fred["DGS10"].diff().rolling(63).std()', False),
        (
            '# own days: read from reference_date in build_context\ndy = ctx.fred["DGS10"].diff()',
            False,
        ),
        (
            'ctx = SimpleNamespace(fred=on_sessions(f))\nd = ctx.fred["DGS10"].diff()',
            False,
        ),
    ],
)
def test_a_daily_change_on_the_day_of_publication(tmp_path, line, refused):
    files = {f"{OLD}/checks.py": f"f = load_fred(IDS)\n{line}\n"}
    assert bool(hits(tmp_path, "E-01", files)) is refused


def test_by_day_moves_the_state_back_one_session():
    days = pd.bdate_range("2024-01-01", periods=5)
    known = pd.Series([0, 0, 1, 0, 0], index=days, dtype=float)
    own = by_day(known, day="own")
    assert own.idxmax() == days[1] and pd.isna(own.iloc[-1])
    assert by_day(known, day="known").equals(known)
    with pytest.raises(ValueError):
        by_day(known, day="")


# ------------------------------------------------------------------ E-02

RUNNER = "alpha_research/backtests/runners/book.py"
BOOK = "def build_weights(prices, macro, params):\n    return prices.{}\n"


@pytest.mark.parametrize(
    "tail",
    [
        "shift(-1)",
        "bfill()",
        'fillna(method="bfill")',
        "rolling(5, center=True).mean()",
        'reindex(d, method="backfill")',
    ],
)
def test_a_book_that_takes_a_later_row(tmp_path, tail):
    test = {
        "tests/unit/test_book.py": "def test_truncation(): from runners import book\n"
    }
    out = hits(tmp_path, "E-02", {RUNNER: BOOK.format(tail), **test})
    assert [h.path for h in out] == [RUNNER]


def test_a_book_needs_a_test_that_cuts_the_later_data(tmp_path):
    good = BOOK.format("shift(1)")
    assert "no test" in hits(tmp_path / "a", "E-02", {RUNNER: good})[0].what
    test = {"tests/unit/test_book.py": "import book\ndef test_no_look_ahead(): ...\n"}
    assert hits(tmp_path / "b", "E-02", {RUNNER: good, **test}) == []


def test_new_study_may_label_with_later_returns_but_not_fill_from_later(tmp_path):
    label = {f"{NEW}/checks.py": "fwd = ret.shift(-1)\n"}
    assert hits(tmp_path / "a", "E-02", label) == []
    assert hits(tmp_path / "b", "E-02", {f"{NEW}/checks.py": "x = vix.bfill()\n"})
    assert hits(tmp_path / "c", "E-02", {f"{NEW}/checks.py": "x = load(pit=False)\n"})


# the five books, each with the made-up prices of its own test file
def _books():
    from tests.unit import test_allocator as al
    from tests.unit import test_base_book_runner as bb
    from tests.unit import test_composite_runner as co
    from tests.unit import test_sector_rotation_strategy as sr
    from tests.unit import test_vol_conditioned_reversal_strategy as vr

    px = al._prices()
    allocator = {"sleeves": al.SLEEVES, "cash_instruments": ["CASH"], "gate": None}
    yield "allocator_book", al.build_weights, px, None, allocator
    px = bb._prices()
    yield "base_book", bb.bb.build_weights, px, bb._macro(px.index), bb.PARAMS
    yield "composite", co.build_weights, co._prices(), None, co._params(vol_target=0.02)
    px = sr._sector_prices()
    yield "sector_rotation", sr.build_weights, px, sr._macro(px.index), sr.FAST_PARAMS
    px = vr._sector_prices()
    yield "vol_conditioned_reversal", vr.build_weights, px, vr._vix(
        px.index
    ), vr.FAST_PARAMS


def _moves_with_tomorrow(build, px, macro, params) -> bool:
    """Change every price after a rebalance day: does the weight of that same day move?

    The older tests cut the data anywhere in a month. A monthly book that peeks one to five days ahead passes them,
    because its last weight was set long before the cut.
    """
    full = build(px, macro, params).dropna(how="all")
    for day in full.index[-9:-1:2]:
        later = px.copy()
        late = later.index > day
        later.loc[late] *= np.linspace(0.5, 1.5, px.shape[1])
        later_macro = macro and {
            k: v.where(v.index <= day, v + 3.0) for k, v in macro.items()
        }
        again = build(later, later_macro, params)
        if not np.allclose(full.loc[day], again.loc[day], atol=1e-9, equal_nan=True):
            return True
    return False


@pytest.mark.parametrize("name", RUNNERS)
def test_no_book_reads_the_day_after_its_rebalance(name):
    _, build, px, macro, params = next(b for b in _books() if b[0] == name)
    assert not _moves_with_tomorrow(build, px, macro, params)

    def peeks(prices, m, p):
        return build(prices.shift(-1).ffill(), m, p)

    assert _moves_with_tomorrow(peeks, px, macro, params), "the check has no teeth here"


def test_every_book_is_in_the_list_above():
    found = {
        Path(p).stem
        for p in Repo().files("alpha_research/backtests/runners/*.py")
        if "def build_weights" in Repo().text(p)
    }
    assert found == set(RUNNERS)


# ------------------------------------------------------------------ E-03


@pytest.mark.parametrize(
    "line, refused",
    [
        (
            "fred = fred.reindex(ret.index).ffill()",
            True,
        ),  # the timing study, as it stood
        ("c = fred['DTB3'].reindex(ret.index).fillna(0.0)", True),
        ("fred = fred.reindex(ret.index.union(fred.index)).ffill()", False),
        ("fred = fred.reindex(ret.index)\\\n    .ffill()", True),
        ("w = weights.reindex(ret.index).ffill()", False),
        (
            "# same days: the loader returns the value as of each session\nc = fred.reindex(ret.index).ffill()",
            False,
        ),
    ],
)
def test_a_value_published_on_a_saturday_is_not_lost(tmp_path, line, refused):
    files = {
        f"{OLD}/checks.py": f"fred = load_fred(['DTB3'])\nweights = book()\n{line}\n"
    }
    assert bool(hits(tmp_path, "E-03", files)) is refused


def test_what_the_old_line_did_to_a_monday():
    # Friday's close is published on Saturday: the old line gives Monday the value of Thursday's close
    published = pd.Series(
        [1.0, 2.0], index=pd.to_datetime(["2024-01-05", "2024-01-06"])
    )
    days = pd.to_datetime(["2024-01-05", "2024-01-08"])
    assert published.reindex(days).ffill().iloc[-1] == 1.0
    assert published.reindex(days.union(published.index)).ffill()[days[-1]] == 2.0


# ------------------------------------------------------------------ E-04

STUDY = """data_cutoff: "2025-09-30"
inputs:
  - dataset: fred/daily
    series: [DGS10]
    read_from: "2010-01-01"
"""


@pytest.mark.parametrize(
    "line, refused",
    [
        ('y = load_fred(["DGS10"], start="2010-01-01", clock="2025-09-30")', False),
        ('y = load_fred(["DGS10", "VIXCLS"])', True),  # read, not declared
        (
            'p = load_etf_panel(U, start="1998-01-01")',
            True,
        ),  # an earlier year than declared
        (
            'p = load_etf_panel(U, start="2010-01-01", clock="2026-06-30")',
            True,
        ),  # the final test's years
    ],
)
def test_new_code_reads_only_the_declared_series_and_years(tmp_path, line, refused):
    files = {f"{NEW}/study.yaml": STUDY, f"{NEW}/checks.py": line + "\n"}
    assert bool(hits(tmp_path, "E-04", files)) is refused


# ------------------------------------------------------------------ the attack of 2026-12-24: mistakes that got through


@pytest.mark.parametrize(
    "line, refused",
    [
        ("both = pd.concat([px, rate], axis=1, join='inner')", True),
        ("both = px.join(rate).fillna(0)", True),
        ("both = px.join(ret, rsuffix='_ret')", False),
        ("names = ', '.join(rate.columns)", False),
    ],
)
def test_a_merge_loses_a_saturday_too(tmp_path, line, refused):
    code = f"rate = load_fred(['DTB3'])['DTB3']\n{line}\n"
    path = "knowledge/studies/2026-12-26_eda_x/checks.py"
    assert bool(hits(tmp_path, "E-03", {path: code})) == refused


def test_a_start_written_as_a_name_is_read(tmp_path):
    study = "knowledge/studies/2026-12-26_eda_x"
    spec = (
        "kind: eda\ndata_cutoff: 2025-09-30\ninputs:\n"
        "  - {dataset: fred/daily, series: [DGS10], read_from: 2005-01-01}\n"
    )
    for first, refused in (("1995-01-01", 1), ("2005-01-01", 0)):
        code = f"FIRST = '{first}'\nf = load_fred(['DGS10'], start=FIRST)\n"
        files = {f"{study}/study.yaml": spec, f"{study}/checks.py": code}
        assert len(hits(tmp_path, "E-04", files)) == refused
