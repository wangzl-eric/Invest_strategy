"""Keep shared code giving the same numbers on pandas 2.1 and pandas 3 (TOOL-7, DX58).

Both Python environments run this repo until the switch. Two pandas changes are easy to
reintroduce and one of them is silent:

* ``pct_change()`` forward-filled gaps by default; pandas 3 does not. A bare call gives
  different returns on the two versions wherever a price is missing, and no error.
* ``resample("M")`` is gone in pandas 3, and ``"ME"`` does not exist in pandas 2.1.
"""

from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
SCANNED = ("core", "alpha_research", "dashboard", "scripts", "knowledge/shared")
SKIPPED = ("alpha_research/research/",)  # research records are left as they ran


def _calls():
    for top in SCANNED:
        for path in sorted((ROOT / top).rglob("*.py")):
            rel = path.relative_to(ROOT).as_posix()
            if rel.startswith(SKIPPED):
                continue
            for node in ast.walk(ast.parse(path.read_text(), filename=rel)):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                    yield f"{rel}:{node.lineno}", node


@pytest.mark.unit
def test_pct_change_states_its_fill_method():
    bare = [
        where
        for where, call in _calls()
        if call.func.attr == "pct_change"
        and "fill_method" not in {k.arg for k in call.keywords}
    ]
    assert not bare, "write .ffill().pct_change(fill_method=None): " + ", ".join(bare)


@pytest.mark.unit
def test_no_month_end_alias_that_one_version_lacks():
    bad = [
        where
        for where, call in _calls()
        if call.func.attr == "resample"
        and call.args
        and isinstance(call.args[0], ast.Constant)
        and call.args[0].value in ("M", "ME")
    ]
    assert not bad, "write .resample(pd.offsets.MonthEnd()): " + ", ".join(bad)


@pytest.mark.unit
def test_padded_pct_change_is_the_old_default():
    """A gap is carried forward: a zero return on the missing day, then the move across it."""
    prices = pd.Series(
        [100.0, np.nan, 110.0], index=pd.bdate_range("2024-01-01", periods=3)
    )
    returns = prices.ffill().pct_change(fill_method=None)
    np.testing.assert_allclose(returns.to_numpy(), [np.nan, 0.0, 0.10])
