"""Event study (G116, 2026-12-13): the owner's chart format of 2026-12-12 and the loss by holding, on known answers.

The toy run is written the way a review writes one: the real engine's returns and weights, the real stage
store. The lake is faked by day of the week, so no test needs data; the last test replays the recorded run
d8cba4eb where its frames are on this machine.
"""

import base64
import gzip
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml
from plotly.offline import get_plotlyjs

from alpha_research.backtests.reporting import event_study as es
from alpha_research.backtests.reporting.event_study import book as bk
from alpha_research.backtests.reporting.event_study import panels as pn
from alpha_research.backtests.reporting.event_study import render as rd
from alpha_research.backtests.reporting.event_study.__main__ import main
from alpha_research.backtests.run_manager import DEFAULT_RUN_ROOT
from alpha_research.quant_data import research
from alpha_research.research_pack.stages import StageStore
from alpha_research.review.engine import rebalance_dates, run_weights_backtest

# days New York did not trade, and the one day in the two windows when only the bond market was shut
HOLIDAYS = ["2008-07-04", "2008-09-01", "2019-12-25", "2020-01-01", "2020-01-20"]
HOLIDAYS += ["2020-02-17", "2020-04-10"]
COLUMBUS_DAY = pd.Timestamp("2008-10-13")
YIELDS = ["BAA10Y", "DGS10", "T10YIE", "DFII10"]
WEEKLY = {"ICSA": "W-SAT", "WRESBAL": "W-WED", "WTREGEN": "W-WED", "WALCL": "W-WED"}
SLEEVES = {"equity": ["SPY", "EFA"], "rates": ["IEF"], "commodity": ["GLD", "SLV"]}
UNIVERSE = ["SPY", "EFA", "IEF", "GLD", "SLV", "BIL"]


def make_run(folder, start, end, fill="t+1_open", run="toy00001"):
    """A monthly toy book through the real engine, saved as a review saves it."""
    days = pd.bdate_range(start, end).difference(pd.DatetimeIndex(HOLIDAYS))
    rng = np.random.default_rng(11)
    moves = rng.normal(0, 0.01, (len(days), len(UNIVERSE)))
    prices = pd.DataFrame(100 * np.exp(moves.cumsum(axis=0)), days, UNIVERSE)
    opens = prices.shift(1).fillna(100.0) * np.exp(rng.normal(0, 0.004, prices.shape))
    prices.loc[:"2020-03-10", "SLV"] = opens.loc[:"2020-03-10", "SLV"] = np.nan
    decided = rebalance_dates(days, "monthly")
    targets = pd.DataFrame(rng.dirichlet(np.ones(5), len(decided)), decided)
    targets.columns = ["SPY", "EFA", "IEF", "GLD", "BIL"]
    rate = pd.Series(0.00005, days, name="rf")
    result = run_weights_backtest(
        targets.reindex(days).reindex(columns=UNIVERSE).fillna(0.0).loc[decided],
        prices,
        cost_bps=5.0,
        cash_rate=rate,
        open_prices=opens if fill == "t+1_open" else None,
    )
    folder.mkdir(parents=True)
    manifest = {
        "strategy_id": "toy_v1",
        "name": "Toy book",
        "track": "etf_rotation",
        "universe": UNIVERSE,
        "entrypoint": "alpha_research.backtests.runners.allocator_book:build_weights",
        "params": {"sleeves": SLEEVES, "cash_instruments": ["BIL"]},
        "rebalance": {"frequency": "monthly", "execution_convention": fill},
        "cost_model": {"id": "proportional", "bps": 5},
        "description": "A toy\n  book.",
    }
    (folder / "manifest_snapshot.yaml").write_text(yaml.safe_dump(manifest))
    (folder / "config.yaml").write_text(
        yaml.safe_dump({"run_id": run, "created_at": "2026-11-04T15:42:56Z"})
    )
    StageStore(folder).write(
        [
            ("01_data", "prices", prices),
            ("01_data", "opens", opens),
            ("01_data", "rf_daily", rate),
            ("05_portfolio", "vectorized_returns", result.daily_returns.rename("net")),
            ("05_portfolio", "effective_weights", result.weights),
        ],
        meta={"run_id": run},
    )
    return folder


@pytest.fixture
def run_2020(tmp_path):
    return make_run(tmp_path / "run", "2019-12-02", "2020-04-30")


@pytest.fixture
def lake(monkeypatch):
    """The facade's shape: one row per observation; yields and the spread have none on Columbus Day."""

    def load(kind, ids, start, end, research_clock):
        assert pd.Timestamp(research_clock) > pd.Timestamp(end)
        rows = []
        for n, sid in enumerate(ids):
            for d in pd.date_range(start, end, freq=WEEKLY.get(sid, "B")):
                if not (d == COLUMBUS_DAY and sid in YIELDS[1:]):
                    blank = d == COLUMBUS_DAY and sid == YIELDS[0]
                    value = np.nan if blank else 1e6 * (n + 1) + d.day
                    rows.append((d + pd.Timedelta(days=1), d, sid, value))
        frame = pd.DataFrame(rows, columns=["date", "reference_date", "id", "value"])
        frame.attrs["verification"] = [f"{kind}@2026-12-01T09:00:00+00:00"]
        return frame

    monkeypatch.setattr(research, "load", load)


def drawn(study, section, panel):
    """What each renderer puts on the chart: name -> (Plotly values, picture values), one slot per calendar day."""
    traces = [t for t in rd.figure(panel, study).data if t.meta != "label"]
    axes = rd.picture(study, section).axes[list(section.panels).index(panel)]
    assert len(traces) == len(axes.lines) == len(panel.lines)
    return {
        t.name: (
            np.array([np.nan if v is None else v for v in t.y], dtype=float),
            np.asarray(line.get_ydata(), dtype=float),
        )
        for t, line in zip(traces, axes.lines)
    }


# ---------------------------------------------------------------------------
# The format
# ---------------------------------------------------------------------------


def test_feb_to_march_2020_has_42_days_30_trading_days_30_dots(run_2020, lake):
    study = es.build(es.load_run(run_2020), "2020-02-19", "2020-03-31")
    window = study.window
    assert [len(window.calendar), len(window.sessions), len(window.closed)] == [
        42,
        30,
        12,
    ]
    assert "42 calendar days, 30 trading days = 30 dots per line" in window.headline()
    open_days = window.calendar.isin(window.sessions)
    lines = 0
    for section in study.sections:
        for panel in (p for p in section.panels if p.lines):
            for name, values in drawn(study, section, panel).items():
                if next(x for x in panel.lines if x.label == name).joined:
                    lines += 1
                    for y in values:  # the page's, then the picture's
                        assert len(y) == 42
                        assert np.array_equal(np.isfinite(y), open_days), name
            assert not any(t.connectgaps for t in rd.figure(panel, study).data)
    assert [s.key for s in study.sections] == list(pn.SECTIONS)
    # prices 3 + 4 priced holdings, positions 3 sleeves + cash, loss 5 held + residual + book,
    # macro 3 + 7 daily series, liquidity 3 + ON RRP
    assert lines == 7 + 4 + 7 + 10 + 4


def test_the_axis_labels_every_day_and_greys_the_closed_ones(run_2020, lake):
    study = es.build(
        es.load_run(run_2020), "2020-02-19", "2020-03-31", sections=["loss"]
    )
    labels = rd.picture(study, study.sections[0]).axes[0].get_xticklabels()
    assert len(labels) == 42 and labels[0].get_text() == "Wed 19 Feb"
    grey = [t.get_text()[:3] for t in labels if t.get_color() == "#b0b0b0"]
    assert sorted(grey) == ["Sat"] * 6 + ["Sun"] * 6


def test_a_long_window_labels_some_mondays_and_the_year(tmp_path, lake):
    """512 days: every Monday would be 74 labels, more than 62, so every second one."""
    book = es.load_run(make_run(tmp_path / "run", "2018-10-01", "2020-04-30"))
    study = es.build(book, "2018-12-03", "2020-04-27", sections=["positions"])
    axis = rd.picture(study, study.sections[0]).axes[0]
    labels = [t.get_text() for t in axis.get_xticklabels()]
    assert labels[:2] == ["Mon 3 Dec 2018", "Mon 17 Dec 2018"] and len(labels) == 37
    assert '["2020-01-01", "Wed 1 Jan 2020", 1, 2]' in es.page(study)


def test_yields_stay_blank_on_columbus_day_2008(tmp_path, lake):
    book = es.load_run(make_run(tmp_path / "run", "2008-06-02", "2008-11-26"))
    study = es.build(book, "2008-09-02", "2008-10-31", sections=["macro"])
    (macro,) = study.sections
    at = list(study.window.calendar).index(COLUMBUS_DAY)
    assert COLUMBUS_DAY in study.window.sessions
    for panel in macro.panels[:4]:
        for name, (page, picture) in drawn(study, macro, panel).items():
            shut = name in ("Baa spread", "nominal", "breakeven", "real (TIPS)")
            assert (
                np.isnan(page[at]) == np.isnan(picture[at]) == shut
            ), name  # never filled
    said = "13 Oct 2008 (Baa spread, nominal, breakeven, real (TIPS))."
    assert pn.missing(macro, study.window).endswith(said)


def test_weekly_series_are_unjoined_dots_on_their_own_day(run_2020, lake):
    study = es.build(
        es.load_run(run_2020), "2020-02-19", "2020-03-31", sections=["macro"]
    )
    claims = study.sections[0].panels[-1]
    (line,) = claims.lines
    days = line.values.dropna().index
    assert not line.joined and len(days) == 6 and set(days.dayofweek) == {5}
    assert rd.figure(claims, study).data[0].mode == "markers"
    assert rd.picture(study, study.sections[0]).axes[5].lines[0].get_linewidth() == 0
    assert line.values.dropna().iloc[0] == pytest.approx((8e6 + 22) / 1e6)


def test_the_gap_is_named_until_the_treasury_series_are_in_the_lake(
    run_2020, lake, monkeypatch
):
    book = es.load_run(run_2020)
    window = es.Window.of(book, "2020-02-19", "2020-03-31")
    assert pn.TREASURY_KIND not in research.KINDS
    gap = pn.liquidity_section(book, window).panels[1]
    assert not gap.lines and "NOT IN THE LAKE" in gap.title
    assert "federal debt" in gap.note and "Treasury General Account" in gap.note
    monkeypatch.setitem(research.KINDS, pn.TREASURY_KIND, object())
    section = pn.liquidity_section(book, window)
    assert [p.lines[0].label for p in section.panels[1:3]] == [
        "federal debt",
        "TGA, close",
    ]
    assert "TREASURY DAILY" in section.sources[-1]


# ---------------------------------------------------------------------------
# The book's numbers
# ---------------------------------------------------------------------------


def toy(net, weights, prices, opens=None):
    days = pd.DatetimeIndex(["2020-03-02", "2020-03-03", "2020-03-04"])
    frames = [None if f is None else pd.DataFrame(f, days) for f in (prices, opens)]
    return (
        es.Book("toy", pd.Series(net, days), pd.DataFrame(weights, days), *frames),
        days,
    )


def test_profit_by_holding_by_hand():
    """A goes 100 -> 105 at the open, half is sold for B, then 110, 121; B goes 50 -> 55 -> 55."""
    book, days = toy(
        [0.0, 0.05 + 0.5 * 5 / 105 + 0.5 * 0.1, 0.05],
        {"A": [1.0, 0.5, 0.5], "B": [0.0, 0.5, 0.5]},
        {"A": [100.0, 110.0, 121.0], "B": [50.0, 55.0, 55.0]},
        {"A": [100.0, 105.0, 110.0], "B": [50.0, 50.0, 55.0]},
    )
    profit = bk.profit_by_holding(book, es.Window.of(book, days[0], days[-1]))
    # day 1 makes 12.381%; day 2 makes 5% of the 112.381 the book is worth by then
    assert profit["A"].tolist() == pytest.approx([0, 5 + 50 / 21, 13.0])
    assert profit["B"].tolist() == pytest.approx([0, 5.0, 5.0])
    assert profit[bk.RESIDUAL].abs().max() < 1e-12


@pytest.mark.parametrize("fill", ["t+1_open", "t_close"])
def test_holdings_add_up_to_the_engines_net_return(tmp_path, lake, fill):
    book = es.load_run(
        make_run(tmp_path / "run", "2019-12-02", "2020-04-30", fill=fill)
    )
    window = es.Window.of(book, "2020-02-19", "2020-03-31")
    profit = bk.profit_by_holding(book, window)
    total = bk.level(book.net, window) - 100
    assert (profit.sum(axis=1) - total).abs().max() < 1e-12
    # decided at the closes of 28 Feb and 31 Mar: filled at the next open, or at that same close
    traded = [str(d.date()) for d in bk.trades(book, window).index]
    at_close = ["2020-02-28", "2020-03-31"]
    assert traded == (["2020-03-02"] if fill == "t+1_open" else at_close)
    weight = (
        book.weights.loc["2020-03-02", "SPY"],
        book.weights.loc["2020-02-28", "SPY"],
    )
    assert weight[0] != weight[1]
    table = bk.loss_table(book, window)
    assert table.iloc[:-2, 1].is_monotonic_increasing
    for column, value in ((1, total.min()), (2, total.iloc[-1])):
        assert table.iloc[:-1, column].sum() == pytest.approx(value)
        assert table.iloc[-1, column] == pytest.approx(value)


def test_the_loss_is_split_at_the_books_low_too():
    """A falls 20% and comes back, B loses 5%: at the low A did the damage, at the end only B shows a loss."""
    book, days = toy(
        [0.0, 0.5 * -0.2 + 0.5 * -0.04, 0.5 * 0.25 + 0.5 * (95 / 96 - 1)],
        {"A": [0.5] * 3, "B": [0.5] * 3},
        {"A": [100.0, 80.0, 100.0], "B": [100.0, 96.0, 95.0]},
        {"A": [100.0, 100.0, 80.0], "B": [100.0, 100.0, 96.0]},
    )
    table = bk.loss_table(book, es.Window.of(book, days[0], days[-1]))
    low, end = table.columns[1:3]
    assert low == "profit at the low, 3 Mar 2020, %"
    assert end == "profit at the end, 4 Mar 2020, %"
    assert table["holding"].tolist() == ["A", "B", bk.RESIDUAL, "the book"]
    # the low: half of -20% and half of -4%; then the book, worth 88, makes 12.5% on A and -0.5208% on B
    assert table[low].tolist() == pytest.approx([-10.0, -2.0, 0.0, -12.0])
    assert table[end].tolist() == pytest.approx(
        [-10 + 88 * 0.125, -2 - 88 * 0.5 / 96, 0.0, -12 + 88 * (0.125 - 0.5 / 96)]
    )


def test_a_book_that_does_not_add_up_is_refused(run_2020, lake):
    book = es.load_run(run_2020)
    book.weights.loc["2020-03-12", "SPY"] += 0.01
    with pytest.raises(es.EventStudyError, match="do not add up"):
        es.build(book, "2020-02-19", "2020-03-31", sections=["loss"])


def test_sleeves_and_cash_are_the_whole_book(run_2020, lake):
    study = es.build(
        es.load_run(run_2020), "2020-02-19", "2020-03-31", sections=["positions"]
    )
    lines = {x.label: x.values for x in study.sections[0].panels[0].lines}
    assert set(lines) == {"Equity", "Rates", "Commodity", "Cash"}
    assert pd.DataFrame(lines).sum(
        axis=1, min_count=4
    ).dropna().to_numpy() == pytest.approx([100.0] * 30)
    assert "the cash ETFs (BIL)" in " ".join(study.sections[0].notes)


def test_sixty_forty_by_hand():
    """SPY doubles in January: 0.6 x 2 + 0.4 = 1.6. Reset to 60/40, then SPY +10%: 1.6 x 1.06."""
    days = pd.DatetimeIndex(["2020-01-02", "2020-01-31", "2020-02-03"])
    prices = pd.DataFrame({"SPY": [100.0, 200.0, 220.0], "IEF": 50.0}, days)
    window = es.Window(pd.date_range(days[0], days[-1]), days)
    assert bk.mix_level(prices, window).tolist() == pytest.approx([100, 160, 169.6])


def test_a_holding_without_a_price_is_named_not_drawn(run_2020, lake):
    study = es.build(
        es.load_run(run_2020), "2020-02-19", "2020-03-31", sections=["prices"]
    )
    labels = [x.label for p in study.sections[0].panels for x in p.lines]
    assert "GLD" in labels and not any(x.startswith("SLV") for x in labels)
    assert "No price on 19 Feb 2020, so not drawn: SLV." in study.sections[0].notes


def test_worst_stretches_by_hand():
    net = pd.Series([0.1, -0.5, 0.0, 1.5, -0.1], pd.date_range("2020-01-01", periods=5))
    table = es.worst_stretches(net)
    assert table["depth %"].tolist() == pytest.approx([-50.0, -10.0])
    assert [str(x) for x in table.iloc[0][["peak", "trough", "regained"]]] == [
        "2020-01-01",
        "2020-01-02",
        "2020-01-04",
    ]
    assert table.iloc[1]["regained"] == "not yet"


# ---------------------------------------------------------------------------
# The files
# ---------------------------------------------------------------------------


def test_end_labels_stand_apart_and_keep_their_order():
    assert rd.spread([0.0, 0.0, 0.0], 1.0) == pytest.approx([-1, 0, 1])
    assert rd.spread([10.0, 0.0, 5.0], 1.0) == [10.0, 0.0, 5.0]
    assert rd.spread([0.2, 0.0], 1.0) == pytest.approx([0.6, -0.4])


def test_the_page_needs_no_network_and_cannot_upload(run_2020, lake):
    study = es.build(
        es.load_run(run_2020),
        "2020-02-19",
        "2020-03-31",
        phases=[es.Phase.parse("2020-03-06:2020-03-18:red:</script><b>sold")],
        marks=[es.Mark.parse("2020-02-28:last rebalance")],
    )
    html = es.page(study)
    packed = re.search(r'const PLOTLY="([^"]+)"', html).group(1)
    assert gzip.decompress(base64.b64decode(packed)).decode() == get_plotlyjs()
    rest = html.replace(packed, "")
    assert not re.search(r"""(src|href)\s*=|@import|url\(|fetch\(""", rest)
    assert "showSendToCloud: false" in rest  # Plotly 4 shows an upload button otherwise
    assert rest.count("</script>") == 1 and "&lt;/script&gt;&lt;b&gt;sold" in rest
    figures = json.loads(re.search(r"const FIGURES=(.+?);const DAYS=", rest).group(1))
    # prices 4, positions 1, loss 1, macro 6, liquidity 6 less the gap
    assert len(figures) == rest.count('<div class="plot">') == 4 + 1 + 1 + 6 + 5
    for said in (
        "re-read of saved returns, no new backtest",
        "2026-11-04",
        "discovery data",
        "(5 bps of the amount traded); monthly rebalance, decided at the close, filled at the next open",
    ):
        assert said in rest


def test_the_command_writes_a_page_and_a_picture_per_set(
    run_2020, lake, tmp_path, capsys
):
    out = tmp_path / "out"
    window = ["--start", "2020-02-19", "--end", "2020-03-31", "--out", str(out)]
    assert main([str(run_2020), *window, "--phase", "2020-03-06:2020-03-18:red"]) == 0
    names = sorted(p.name.split("2020-03-31")[1] for p in out.iterdir())
    assert names == [
        ".html",
        "_1_prices.png",
        "_2_positions.png",
        "_3_loss.png",
        "_4_macro.png",
        "_5_liquidity.png",
    ]
    assert "42 calendar days, 30 trading days" in capsys.readouterr().out
    assert main([str(run_2020), "--worst", "2"]) == 0
    assert "depth %" in capsys.readouterr().out


@pytest.mark.parametrize(
    "extra, says",
    [
        (["--start", "2019-01-02", "--end", "2020-03-31"], "must lie inside"),
        (["--sections", "price"], "unknown panel set price"),
        (["--phase", "2020-03-06:2020-03-18:green"], "colour one of grey, red, blue"),
        (["--mark", "2020-06-01:later"], "outside the window"),
    ],
)
def test_what_cannot_be_drawn_is_refused(run_2020, lake, tmp_path, capsys, extra, says):
    window = ["--start", "2020-02-19", "--end", "2020-03-31", "--out", str(tmp_path)]
    assert main([str(run_2020), *window, *extra]) == 1
    assert says in capsys.readouterr().out
    assert main([str(tmp_path), *window]) == 1
    assert "no saved daily frames" in capsys.readouterr().out


@pytest.mark.skipif(
    not (Path(DEFAULT_RUN_ROOT) / "d8cba4eb" / "stages").is_dir(),
    reason="run d8cba4eb's saved frames are not on this machine",
)
def test_the_recorded_run_feb_to_march_2020():
    book = es.load_run("d8cba4eb")
    window = es.Window.of(book, "2020-02-19", "2020-03-31")
    split = bk.loss_table(book, window).set_index("holding")
    assert "18 Mar 2020" in split.columns[0] and "31 Mar 2020" in split.columns[1]
    for column, book_made, worst, cost in (
        (0, -6.314, "TIP", -1.96),
        (1, -1.601, "EMB", -1.03),
    ):
        table = split.iloc[:, column]
        assert table["the book"] == pytest.approx(book_made, abs=5e-4)
        assert table.iloc[:-2].idxmin() == worst
        assert table[worst] == pytest.approx(cost, abs=5e-3)
        assert table.iloc[:-1].sum() == pytest.approx(table["the book"])
