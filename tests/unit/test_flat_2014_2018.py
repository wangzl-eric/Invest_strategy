"""Why the base book was flat from 2014 to 2018: the split adds up, stops at the clock, and the page shows every book."""

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

HERE = (
    Path(__file__).resolve().parents[2] / "knowledge/studies/2026-12-14_flat_2014_2018"
)


def load(name):
    spec = importlib.util.spec_from_file_location(f"flat_{name}", HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


split, score = load("split"), load("score")


@pytest.fixture(scope="module")
def saved():
    f = pd.read_csv(HERE / "results/daily.csv.gz", index_col="date", parse_dates=True)
    return (
        f,
        json.loads((HERE / "results/score.json").read_text()),
        json.loads((HERE / "results/run.json").read_text()),
    )


def test_nothing_after_the_training_period(saved):
    f, _, run = saved
    assert run["clock"] == "2021-12-31" and f.index.max() <= pd.Timestamp("2021-12-31")


def test_the_parts_add_up_to_each_book(saved):
    f, _, _ = saved
    for b in ("trend", "core", "equal"):
        part = f[[c for c in f if c.startswith(f"part|{b}|")]].sum(axis=1)
        assert (part + f["cash"] - f[f"free|{b}"]).abs().max() < 1e-7


def test_classes_and_steps_both_add_up_to_the_gap(saved):
    _, r, _ = saved
    gap = r["shortfall"]["gap"]
    assert sum(r["shortfall"]["by_class"].values()) == pytest.approx(gap, abs=1e-4)
    assert sum(r["shortfall"]["by_step"].values()) == pytest.approx(gap, abs=1e-4)
    for p in score.PERIODS:
        assert sum(r["ladder"][p].values()) == pytest.approx(
            r["books"][p]["trend"]["excess"]
        )


def test_spells_split_a_score_at_each_change_of_state():
    d = pd.date_range("2010-01-31", periods=6, freq=pd.offsets.MonthEnd())
    s = pd.DataFrame({"X": [0.0, 0.0, 0.4, 0.9, 0.0, 0.2]}, index=d)
    live = pd.DataFrame({"X": [False, True, True, True, True, True]}, index=d)
    assert split.spells_of(s, live) == [
        ("X", False, 1, 2),
        ("X", True, 2, 4),
        ("X", False, 4, 5),
        ("X", True, 5, 6),
    ]


def test_slope_finds_a_known_beta():
    x = np.random.default_rng(0).normal(0, 1, 180)
    b, lo, hi = score.slope(2 * x + 1, x)
    assert b == pytest.approx(2) and lo == pytest.approx(2) and hi == pytest.approx(2)


def test_falls_of_a_known_path():
    dd = load("drawdowns")
    days = pd.bdate_range("2010-01-04", periods=7)
    r = pd.Series([0.1, -0.1, -0.1, 0.3, 0.0, -0.05, 0.01], index=days)
    one, two = dd.falls(r)
    assert (one["high"], one["low"], one["back"]) == (0, 2, 3)
    assert one["depth"] == pytest.approx(0.81 - 1)
    assert (two["high"], two["low"], two["back"]) == (4, 5, None)
    part = pd.DataFrame({"a": r * 0.7, "b": r * 0.3})
    lost = dd.who(part, r, r * 0, 1.0, one)
    assert sum(lost.values()) == pytest.approx(-19)


def test_the_first_cut_equals_the_bench_page():
    mine = json.loads((HERE / "results/drawdowns.json").read_text())["without"]
    path = HERE.parent / "2026-12-13_train_bench/results/score.json"
    bench = json.loads(path.read_text())["samples"]
    for b in ("trend", "core", "60/40", "SPY"):
        for way, name in (("nothing", "all"), ("calendar", "neither")):
            want = bench[name]["curves"][b]["vol10"]["max_dd"] * 100
            assert mine[way][b]["depth"] == pytest.approx(want, abs=1e-3)


def test_every_logged_book_has_a_curve_and_a_row_on_the_page(saved):
    f, _, _ = saved
    log = (HERE / "sandbox_log.jsonl").read_text().splitlines()
    page = (HERE / "flat.html").read_text()
    table = page[page.index("表 18　") :]
    names = load("build_page").BOOK
    assert len(log) == len(split.SAID) == 8
    for x in map(json.loads, log):
        assert x["run"] in f and names[x["run"]] in table
