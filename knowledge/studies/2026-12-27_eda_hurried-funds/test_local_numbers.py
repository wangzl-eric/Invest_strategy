"""IDEA-117: no number made from a settle can reach a file for the repo (plan section 7).

The whole chain runs here on a made-up world of twenty markets that follow written-down patterns:
no market data, no random number. The release table is the real, public one of this folder.
"""

from __future__ import annotations

import json
import re
import subprocess
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from knowledge.shared.eda.checks import run_checks
from knowledge.shared.eda.notebook import _data_files
from knowledge.shared.eda.report import END, START, write_results

HERE = Path(__file__).resolve().parent
FOLDER = f"knowledge.studies.{HERE.name}"
readers = import_module(f"{FOLDER}.readers")
context = import_module(f"{FOLDER}.context")
outputs = import_module(f"{FOLDER}.outputs")
checks = outputs.checks
D = pd.Timestamp

TRADED = [30, -10, 45, -60, 20, -35, 70, 5, -80, 15, 40, -40]  # adds up to zero
OTHER_MOVES = [0.6, -0.2, -0.5, 0.3, 0.1, -0.7, 0.4]
VIX = [15, 18, 31, 28, 22, 19, 27]


def _positions(days):
    """Funds trade ``TRADED`` in turn, each market a few weeks after the one before; producers
    take six tenths of it. The producers' lean goes slowly up and down."""
    w, m = np.arange(len(days))[:, None], np.arange(20)[None, :]

    def frame(values):
        full = np.broadcast_to(np.asarray(values, float), (len(days), 20))
        return pd.DataFrame(full.copy(), index=days, columns=readers.MARKETS)

    def books(later):
        lean = 0.2 + 0.5 * np.abs(
            ((w + 31 * m + later) % (170 + 9 * m)) / (170 + 9 * m) * 2 - 1
        )
        return frame(2000 * (1 - lean)), frame(2000 * (1 + lean))

    funds = np.cumsum(np.array(TRADED, float)[(w + 5 * m) % 12], axis=0)
    share = {"MM": 1.0, "PM": -0.6, "SD": -0.2, "OR": -0.125, "NR": -0.075}
    (long, short), (old_long, old_short) = books(0), books(40)
    return SimpleNamespace(
        days=days,
        net={k: frame(v * funds) for k, v in share.items()},
        oi=frame(10_000 + 10 * (w % 7)),
        long=long,
        short=short,
        old_net=frame(-0.8 * funds),
        old_long=old_long,
        old_short=old_short,
    )


def _prices(days, other):
    """Made-up weekly tables. ``other`` moves every number a little and no word."""
    weeks = days[(days >= readers.PRICE_START) & (days <= readers.last_price_day(days))]
    w, m = np.arange(len(weeks))[:, None], np.arange(20)[None, :]

    def frame(values):
        return pd.DataFrame(np.asarray(values), index=weeks, columns=readers.MARKETS)

    first = len(days[days < weeks[0]])
    with_funds = np.array(TRADED, float)[(w + first + 5 * m) % 12] / 60
    rho = frame(
        with_funds
        + np.array(OTHER_MOVES)[(3 * w + m) % 7]
        + other * np.cos(w + m) / 100
    )
    rho.iloc[:46] = np.nan
    rho.loc[D("2012-02-07") : D("2012-02-14"), ["LE", "HE", "GF"]] = np.nan
    names = {}
    for root in readers.MARKETS:
        ahead = [readers.weekly._next_active(root, d.year, d.month) for d in weeks]
        names[root] = [
            f"{root}{readers.weekly.MONTH_CODES[mm - 1]}{y}" for y, mm in ahead
        ]
    return SimpleNamespace(
        rho=rho,
        sigma=frame(0.02 + 0.002 * m + 0.0005 * (w % 5) + other * 1e-6 * m),
        settle=frame((400.0 + 10 * m + w % 9) * (1 + other / 1000)),
        carry=frame(np.cos(w / 9 + m + other)),
        momentum=frame(np.cos(w / 13 + 2 * m + other)),
        contract=pd.DataFrame(names, index=weeks),
        holes={"LE": [D("2012-02-03"), D("2012-02-06")]},
    )


def made_up(other=0):
    releases = readers.releases()
    before = pd.date_range(
        readers.POSITIONS_START, releases.index[0], freq="7D", inclusive="left"
    )
    days = pd.DatetimeIndex([*before, *releases.index]).as_unit("ns")
    vix = pd.Series(np.resize(np.array(VIX, float), len(days)), index=days)[
        : readers.PRICE_END
    ]
    return context.assemble(
        checks.calc,
        checks.measure,
        _positions(days),
        releases,
        readers.sessions(),
        vix,
        _prices(days, other),
        readers.contract_facts(),
        readers.CLASSES,
        readers,
        readers.weekly.must_change,
    )


@pytest.fixture(scope="module")
def world():
    return made_up()


@pytest.fixture(scope="module")
def results(world):
    return run_checks(checks, world)


@pytest.fixture(scope="module")
def saved(world, tmp_path_factory):
    """One full save in an empty folder: the folder, the word it printed, every file by name."""
    folder = tmp_path_factory.mktemp("one")
    return (folder, *_saved(world, folder))


# ------------------------------------------------------------------ the rows


def test_every_row_gives_an_answer(results):
    assert [r.error for r in results if r.error] == []
    assert [r.check.name for r in results] == list(checks.ROLE)
    for r in results:
        if r.check.name in checks.FILE_ROWS:
            assert r.outcome.numbers == {}, r
        elif r.check.name not in checks.PRICE_ROWS:
            assert (
                r.outcome.numbers
                and np.isfinite(list(r.outcome.numbers.values())).all()
            ), r


def test_the_rows_show_what_the_made_up_world_was_built_with(results):
    numbers = {r.check.name: r.outcome.numbers for r in results}
    who = numbers["who_takes_the_other_side"]
    assert [who[k] for k in ("PM", "SD", "OR", "NR")] == pytest.approx(
        [0.6, 0.2, 0.125, 0.075]
    )
    assert numbers["takers_since_2021"]["PM"] == pytest.approx(0.6)
    status = {r.check.name: r.status for r in results}
    assert status["who_takes_the_other_side"] == status["takers_since_2021"] == "holds"
    assert status["data_suffice"] == "holds"


def test_a_pair_that_speaks_in_a_late_week_is_not_among_the_pairs(world):
    calc, late = checks.calc, ~world.plan["enterable"]
    talk = calc.speaks(world.z, world.classes).loc[world.windows["whole"]].any(axis=1)
    silenced = [w for w in talk.index[talk] if late[w]]
    assert D("2013-10-01") in silenced and len(silenced) > 5
    assert not set(world.pairs["week"]) & set(silenced)
    assert set(world.legs["week"]) == set(world.pairs["week"])


def test_the_versions_and_samples_are_what_their_names_say(world):
    # producers take six tenths in every week: turned round, in their own usual weeks, they are
    # the funds' order again
    table = checks.tables.likeness(world)
    line = checks.tables.pick(
        table, order="funds", beside="producers turned round", window="whole"
    )
    assert line["within classes"] == pytest.approx(1.0) == line["all 20 together"]
    takers = checks.tables.takers(world)
    count = {
        sample: checks._pairs(
            checks._taken(takers[takers["sample"] == sample].assign(sample="legs"))
        )
        for sample in checks.tables.SAMPLES
    }
    # every pair has both legs; the clear market-weeks also hold late and one-sided weeks
    assert count["legs"] == len(world.pairs) < count["all clear market-weeks"]


def test_price_rows_carry_words_and_no_digit(results):
    rows = {
        r.check.name: r.outcome for r in results if r.check.name in checks.PRICE_ROWS
    }
    assert set(rows) == set(checks.PRICE_ROWS) == set(checks.price_tables.ROWS)
    for name, outcome in rows.items():
        assert outcome.numbers == {} and outcome.note, name
        assert not re.search(r"\d", outcome.note), name


def test_a_digit_in_the_sentence_of_a_price_row_is_refused(world, monkeypatch):
    slip = checks.price_tables.Answer("holds", "price explains 41% of it", {})
    monkeypatch.setitem(
        checks.price_tables.ROWS, "not_only_last_weeks_price", lambda ctx: slip
    )
    got = run_checks(checks, world, only=["not_only_last_weeks_price"])[0]
    assert got.status == "error" and "41%" not in got.error


def test_the_error_of_a_price_row_does_not_tell_the_price(world, monkeypatch):
    def fails(ctx):
        raise ValueError("no cost at a price of 71.4")

    monkeypatch.setitem(checks.price_tables.ROWS, "can_pay_cost", fails)
    got = run_checks(checks, world, only=["can_pay_cost"])[0]
    assert (
        got.status == "error" and "71.4" not in got.error and "ValueError" in got.error
    )


# ------------------------------------------------------- positions and prices apart


def test_rows_and_tables_for_the_repo_work_without_any_price(world, results):
    shown = context.public(world)
    assert not hasattr(shown, "price") and hasattr(world, "price")
    public_rows = [name for name in checks.ROLE if name not in checks.PRICE_ROWS]
    again = run_checks(checks, shown, only=public_rows)
    before = {r.check.name: r.outcome for r in results}
    assert len(again) == 8 and all(r.outcome == before[r.check.name] for r in again)
    assert set(checks.tables.all_tables(shown)) == {
        *("audit", "complete_share", "late_reports", "late_by_year", "late_days"),
        *("missing_sessions", "speaking", "takers", "waves", "likeness", "heavy_side"),
    }


def _saved(ctx, folder):
    (folder / "eda.md").write_text(f"# made up\n\n{START}\n{END}\n")
    write_results(run_checks(checks, ctx), folder)
    word = outputs.save(ctx, folder)
    files = {
        str(p.relative_to(folder)): p.read_bytes()
        for p in folder.rglob("*")
        if p.is_file()
    }
    # how long a row took is no result
    files["eda_results.json"] = re.sub(
        rb'"seconds": [\d.]+', b"", files["eda_results.json"]
    )
    return word, files


def test_no_file_for_the_repo_changes_when_every_price_changes(world, saved, tmp_path):
    _, word, one = saved
    other_word, two = _saved(made_up(other=1), tmp_path)
    assert word == other_word and set(one) == set(two)
    local = {f for f in one if f.startswith("data/")}
    names = {f"data/{n}.tsv" for n in checks.price_tables.all_tables(world)}
    files = {f"data/{n}.tsv" for n in (*outputs.FILE_TABLES, "price_files")}
    assert local == names | files and len(names) == 7
    assert not [f for f in one if f.startswith("tables/") and b"files lack" in one[f]]
    for f in sorted(set(one) - local):
        assert one[f] == two[f], f
    for f in ("answers", "explained", "held_already", "cost", "cost_by_market"):
        assert one[f"data/{f}.tsv"] != two[f"data/{f}.tsv"], f


def test_the_shared_walkthrough_never_picks_up_a_local_table(saved):
    """``eda notebook`` shows the .csv and .json files of a study, ``data/`` included, in a notebook
    that is committed with its outputs. Neither a fresh save nor this folder may offer it one.
    """
    for folder in (saved[0], HERE):
        names = [p.relative_to(folder).as_posix() for p in _data_files(folder)]
        assert not [
            n for n in names if n.startswith("data/")
        ], "save local tables as .tsv"
    assert "tables/takers.csv" in [
        p.relative_to(saved[0]).as_posix() for p in _data_files(saved[0])
    ]


def test_the_word_and_the_line_are_printed_from_the_rows(results, saved):
    _, word, files = saved
    assert json.loads(files["end_word.json"]) == word
    answers = {r.check.name: r.status for r in results}
    assert word["IDEA-117"] == checks.words.end_word(answers).word
    assert word["IDEA-061"].endswith("the word of 2026-12-22 not to run it stands")


def test_outputs_refuse_rows_of_another_run(world, tmp_path):
    results = run_checks(checks, world)
    path = write_results(results, tmp_path)
    rows = json.loads(path.read_text())
    rows[1]["numbers"]["PM"] = 0.61
    path.write_text(json.dumps(rows))
    with pytest.raises(ValueError, match="another numbers"):
        outputs.save(world, tmp_path)
    assert [p.name for p in tmp_path.iterdir()] == [
        "eda_results.json"
    ]  # nothing was written


def test_a_row_in_error_gives_no_word(world, monkeypatch):
    monkeypatch.setitem(checks.price_tables.ROWS, "can_pay_cost", lambda ctx: 1 / 0)
    with pytest.raises(ValueError, match="can_pay_cost"):
        outputs.the_word(run_checks(checks, world), pd.DataFrame())


def test_git_ignores_the_folder_of_the_local_numbers():
    local = outputs.THIS_MAC_ONLY
    names = [f"{local.folder}/{n}{local.ending}" for n in ("cost", "explained")]
    call = ["git", "check-ignore", *names]
    got = subprocess.run(call, cwd=HERE, capture_output=True, text=True)
    assert got.stdout.split() == names
    tracked = subprocess.run(
        ["git", "ls-files", local.folder], cwd=HERE, capture_output=True, text=True
    )
    assert tracked.returncode == 0 and tracked.stdout == ""


def test_the_folder_for_the_repo_holds_no_price_table(world):
    local = set(checks.price_tables.all_tables(world))
    there = {p.stem for p in (HERE / outputs.FOR_THE_REPO.folder).glob("*.csv")}
    assert not there & (local | set(outputs.FILE_TABLES))
    assert there <= set(checks.tables.all_tables(context.public(world)))


# --------------------------------------------- weekly tables only, nothing later


def test_the_context_hands_out_weeks_and_no_price_panel(world):
    def tables(space):
        for name, value in vars(space).items():
            if isinstance(value, SimpleNamespace):
                yield from tables(value)
            elif isinstance(value, dict):
                yield from ((f"{name} {k}", v) for k, v in value.items())
            else:
                yield name, value

    for name, value in tables(world):
        if isinstance(value, pd.DataFrame) and isinstance(
            value.index, pd.DatetimeIndex
        ):
            assert value.index.isin([*world.days, *world.plan.index]).all(), name
    for name, value in vars(world.price).items():
        assert value.index.max() == D("2021-12-28"), name


def test_no_later_week_of_prices_reaches_a_table(world):
    """The tables of the price side, on periods that end on 2019-12-03, a week with three pairs.
    The weeks after it are taken away, then filled with absurd numbers: whoever looks one week
    ahead loses a pair or moves a number."""
    stop = D("2019-12-03")
    assert (world.pairs["week"] == stop).sum() == 3
    until = {name: weeks[weeks <= stop] for name, weeks in world.windows.items()}

    def told(later=None):
        prices = {name: table.copy() for name, table in vars(world.price).items()}
        if later is not None:
            for table in prices.values():
                table.loc[table.index > stop] = later
        seen = {**vars(world), "windows": until, "price": SimpleNamespace(**prices)}
        return checks.price_tables.all_tables(SimpleNamespace(**seen))

    as_it_is = told()
    for later in (np.nan, -1e6):
        for name, table in told(later).items():
            pd.testing.assert_frame_equal(table, as_it_is[name], obj=name)


def test_later_changes_of_violent_weeks_stop_with_2021(world):
    shown = context.public(world)
    absurd = SimpleNamespace(**vars(shown))
    absurd.x = shown.x.copy()
    absurd.x.loc[D("2022-01-01") :] = 1e6
    a, b = (
        checks.tables.waves(c).set_index(["sample", "window", "number"])
        for c in (shown, absurd)
    )
    vix = a.index.get_level_values("window").str.startswith("VIX")
    pd.testing.assert_frame_equal(a[vix], b[vix])
    whole = ("legs", "whole", "C2")
    assert (
        a.loc[whole, "mean"] != b.loc[whole, "mean"]
    )  # there the later weeks do count


def test_the_price_side_never_looks_ahead_in_its_code():
    for name in ("weekly.py", "readers.py", "price_tables.py"):
        text = (HERE / name).read_text()
        assert not re.search(r"shift\(\s*-", text), name
        assert "continuation" not in text and "weeks_ahead" not in text, name
