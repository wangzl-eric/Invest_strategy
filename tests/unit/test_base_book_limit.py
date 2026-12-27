"""IDEA-096: the committed numbers on the 1.5x limit are what the saved series give (G302, 2026-12-27)."""

import importlib.util
import json
from pathlib import Path

import pytest

STUDIES = Path(__file__).resolve().parents[2] / "knowledge/studies"
STUDY = STUDIES / "2026-12-16_eda_modular-book"


@pytest.fixture(scope="module")
def study():
    spec = importlib.util.spec_from_file_location(
        "limit_check", STUDY / "limit_check.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_committed_numbers_can_be_computed_again(study):
    assert json.loads(study.OUT.read_text(encoding="utf-8")) == study.compute()


def test_the_limit_stops_the_old_book_below_ten_percent(study):
    limit = study.compute()["limit"]
    # both rules together cannot hold for the old book's positions: the pages must say so
    assert limit["wanted_mean"] > study.LIMIT
    assert limit["vol_with_limit"] < study.TARGET


@pytest.mark.parametrize(
    "folder", ["2026-12-16_eda_modular-book", "2026-12-16_eda_signal-decomposition"]
)
def test_both_pages_say_what_the_limit_does(study, folder):
    page = next((STUDIES / folder).glob("*IDEA-096*数据探索.html"))
    text = page.read_text(encoding="utf-8")
    limit = study.compute()["limit"]
    assert f"{100 * limit['months_over_limit']:.0f}% 的月份" in text
    assert f"波动只到约 {100 * limit['vol_with_limit']:.0f}%" in text
