"""StageStore.check in the reading clone (G255): strict by default, a Chinese table and carry on in ``show``."""

import numpy as np
import pandas as pd
import pytest

from alpha_research.research_pack import stages
from alpha_research.research_pack.stages import (
    ON_MISMATCH_ENV,
    StageMismatch,
    StageStore,
)

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    monkeypatch.delenv(ON_MISMATCH_ENV, raising=False)


def make(tmp_path):
    idx = pd.date_range("2020-01-01", periods=6, freq="B").as_unit(
        "ns"
    )  # the unit older files hold
    frame = pd.DataFrame({"A": np.arange(6.0), "B": np.ones(6)}, index=idx)
    store = StageStore(tmp_path)
    store.write(
        [
            ("03_scores", "scores", frame),
            ("06_verdict", "verdict", {"v": "PASS", "p": 0.01, "n": 3}),
        ],
        meta={
            "spec_hash": "abc",
            "research_clock": "2020-01-07",
            "code": {"commit": "c0ffee"},
        },
    )
    return store, frame


def test_default_is_strict(tmp_path):
    store, frame = make(tmp_path)
    with pytest.raises(StageMismatch):
        store.check("03_scores", "scores", frame + 1.0)
    with pytest.raises(StageMismatch):
        store.check("06_verdict", "verdict", {"v": "FAIL", "p": 0.01, "n": 3})


@pytest.mark.parametrize("value", ["raise", "show ", "SHOW", "yes", "1"])
def test_only_exactly_show_shows(tmp_path, monkeypatch, value):
    monkeypatch.setenv(ON_MISMATCH_ENV, value)
    store, frame = make(tmp_path)
    if value.strip() == "show":
        assert store.check("03_scores", "scores", frame + 1.0).startswith("⚠")
    else:
        with pytest.raises(StageMismatch):
            store.check("03_scores", "scores", frame + 1.0)


def test_the_reading_clone_is_show_and_any_other_checkout_is_raise(
    monkeypatch, tmp_path
):
    from alpha_research.research_pack.home import readclone

    monkeypatch.setattr(stages, "repo_root", lambda: tmp_path)
    monkeypatch.setenv("RESEARCH_READING_CLONE", str(tmp_path))
    assert stages.on_mismatch() == "show"
    monkeypatch.setenv("RESEARCH_READING_CLONE", str(tmp_path / "elsewhere"))
    assert readclone.clone_path() != tmp_path
    assert stages.on_mismatch() == "raise"
    monkeypatch.setenv(ON_MISMATCH_ENV, "raise")  # the variable wins over the path
    monkeypatch.setenv("RESEARCH_READING_CLONE", str(tmp_path))
    assert stages.on_mismatch() == "raise"


def test_show_prints_the_table_with_rows_and_the_largest_gap(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setenv(ON_MISMATCH_ENV, "show")
    store, frame = make(tmp_path)
    today = frame.copy()
    today.iloc[3, 0] += 0.5  # one value moved, on 2020-01-06
    today = today.iloc[:-1]  # and the last day is gone
    line = store.check("03_scores", "scores", today)
    out = capsys.readouterr().out
    assert line.startswith("⚠") and "记录在案的结论不变" in line
    assert "6 行 × 2 列" in out and "5 行 × 2 列" in out  # saved and today
    assert "2 行" in out  # the moved row and the missing row
    assert "0.5" in out and "2020-01-06" in out
    assert "记录在案的结论不变，下面用今天的数据继续" in out


def test_show_on_a_new_key_names_it(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv(ON_MISMATCH_ENV, "show")
    store, _ = make(tmp_path)
    line = store.check(
        "06_verdict", "verdict", {"v": "PASS", "p": 0.01, "n": 3, "min_hold": 5}
    )
    out = capsys.readouterr().out
    assert line.startswith("⚠") and "min_hold" in out and "代码多了参数" in out


def test_show_names_a_number_that_moved(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv(ON_MISMATCH_ENV, "show")
    store, _ = make(tmp_path)
    store.check("06_verdict", "verdict", {"v": "PASS", "p": 0.0125, "n": 3})
    out = capsys.readouterr().out
    assert "0.0025" in out and "25.00%" in out and "06_verdict/verdict" in out


def test_a_matching_stage_still_confirms_in_both_modes(tmp_path, monkeypatch):
    store, frame = make(tmp_path)
    assert "identical" in store.check("03_scores", "scores", frame)
    monkeypatch.setenv(ON_MISMATCH_ENV, "show")
    assert "identical" in store.check("03_scores", "scores", frame)


def test_a_date_unit_is_not_a_difference_in_either_mode(tmp_path):
    store, frame = make(tmp_path)
    us = frame.copy()
    us.index = us.index.as_unit("us")
    assert us.index.dtype != frame.index.dtype
    assert store.check("03_scores", "scores", us).startswith(
        "✓"
    )  # strict mode, no raise
    other = us.copy()
    other.iloc[0, 0] = 99.0
    with pytest.raises(StageMismatch):  # a value that differs still does
        store.check("03_scores", "scores", other)


def test_recorded_execution_is_strict_even_where_show_is_set(monkeypatch):
    import inspect

    from alpha_research.research_pack import notebook

    src = inspect.getsource(notebook.execute)
    assert 'os.environ[ON_MISMATCH_ENV] = "raise"' in src


def test_new_days_are_named_as_new_data_and_an_empty_cell_is_counted(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setenv(ON_MISMATCH_ENV, "show")
    store, frame = make(tmp_path)
    more = pd.concat(
        [frame, frame.iloc[[-1]].set_axis(frame.index[-1:] + pd.offsets.BDay(1))]
    )
    store.check("03_scores", "scores", more)
    out = capsys.readouterr().out
    assert "多了新数据（今天多出 1 个日期）" in out and "7 行 × 2 列" in out
    holes = frame.copy()
    holes.iloc[2, 1] = np.nan
    store.check("03_scores", "scores", holes)
    assert "1 个格子一边有值、一边是空" in capsys.readouterr().out
