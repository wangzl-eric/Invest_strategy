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
            ("01_data", "prices", frame),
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


def shown(store, stage, name, value, capsys):
    store.check(stage, name, value)
    return capsys.readouterr().out


def test_new_days_after_the_last_saved_day_are_new_data(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv(ON_MISMATCH_ENV, "show")
    store, frame = make(tmp_path)
    more = pd.concat(
        [frame, frame.iloc[[-1]].set_axis(frame.index[-1:] + pd.offsets.BDay(1))]
    )
    out = shown(store, "01_data", "prices", more, capsys)
    assert "后来多了新数据（今天多出 1 个日期，都晚于当时最后一天）" in out and "7 行 × 2 列" in out
    assert "日期对不上" not in out


def test_a_date_missing_in_the_middle_is_not_new_data(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv(ON_MISMATCH_ENV, "show")
    store, frame = make(tmp_path)
    out = shown(store, "01_data", "prices", frame.drop(frame.index[2]), capsys)
    assert "日期对不上（今天多 0 个、少 1 个）：可用日期的规则改过，或数据源改过（没查是哪一个）" in out
    assert "新数据" not in out


def test_same_dates_with_other_values_in_the_data_are_named_as_a_revision_or_our_alignment(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setenv(ON_MISMATCH_ENV, "show")
    store, frame = make(tmp_path)
    out = shown(store, "01_data", "prices", frame + 1.0, capsys)
    assert "同一天的值不同：数据源后来修订过，或我们对齐日期的规则改过（没查是哪一个）" in out and "日期对不上" not in out


def test_a_value_on_one_side_only_is_not_called_a_different_value(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setenv(ON_MISMATCH_ENV, "show")
    store, frame = make(tmp_path)
    holes = frame.copy()
    holes.iloc[1, 0] = float("nan")
    out = shown(store, "01_data", "prices", holes, capsys)
    assert "有些日子一边有值、一边是空" in out and "同一天的值不同" not in out


def test_a_step_after_a_difference_follows_it(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv(ON_MISMATCH_ENV, "show")
    store, frame = make(tmp_path)
    shown(store, "01_data", "prices", frame + 1.0, capsys)
    out = shown(store, "03_scores", "scores", frame + 2.0, capsys)
    assert "上面的 01_data/prices 已经不同，这里跟着变" in out and "修订" not in out


def test_when_the_fingerprints_matched_a_later_difference_is_the_code(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setenv(ON_MISMATCH_ENV, "show")
    store, frame = make(tmp_path)
    assert store.unmoved([], 4).startswith("✓")
    out = shown(store, "03_scores", "scores", frame + 2.0, capsys)
    assert "输入数据和当时完全一样，所以是代码（或程序库版本）后来变了" in out


def test_without_a_fingerprint_it_says_only_what_was_compared(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setenv(ON_MISMATCH_ENV, "show")
    store, frame = make(tmp_path)
    assert "identical" in store.check("01_data", "prices", frame)
    out = shown(store, "03_scores", "scores", frame + 2.0, capsys)
    assert "上面比过的输入都和当时一样，差别来自这一步自己读的数据或代码（没查是哪一个）" in out
    assert "数据源" not in out


def test_a_moved_fingerprint_is_the_first_difference_and_later_steps_follow_it(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setenv(ON_MISMATCH_ENV, "show")
    store, frame = make(tmp_path)
    store.unmoved(["CPIAUCSL"], 4)
    out = capsys.readouterr().out
    assert "CPIAUCSL" in out and "没查是哪一个" in out
    out = shown(store, "03_scores", "scores", frame + 2.0, capsys)
    assert "上面的 01_data/data_lineage 已经不同，这里跟着变" in out


def test_a_json_with_new_keys_and_moved_numbers_says_both(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setenv(ON_MISMATCH_ENV, "show")
    store, frame = make(tmp_path)
    assert "identical" in store.check("01_data", "prices", frame)
    out = shown(
        store,
        "06_verdict",
        "verdict",
        {"v": "PASS", "p": 0.02, "n": 3, "min_hold": 5},
        capsys,
    )
    assert "代码多了参数或字段（今天的结果多出：min_hold）" in out and "上面比过的输入都和当时一样" in out


def test_a_key_that_is_only_digits_keeps_its_parent_and_the_step_name_has_no_trailing_slash(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setenv(ON_MISMATCH_ENV, "show")
    store = StageStore(tmp_path)
    store.write(
        [("04_eval", "battery", {"ic_by_lag": {"0": -0.117, "1": 0.2}})],
        meta={"spec_hash": "a"},
    )
    out = shown(
        store, "04_eval", "battery", {"ic_by_lag": {"0": -0.2, "1": 0.2}}, capsys
    )
    assert "ic_by_lag.0 = -0.117" in out and "ic_by_lag.0 = -0.2" in out
    line = stages.agree(
        "eda_results.json 和 data/*.json", False, "1 个检查的结果不同；不同的文件：panels.json"
    )
    out = capsys.readouterr().out
    assert (
        "eda_results.json 和 data/*.json |" in out
        and "/ |" not in out
        and not line.split("和当时")[0].endswith("/")
    )
