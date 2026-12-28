"""The dividend gap check (G313): made-up payment lists with known answers, its place in the ETF verifier and in the
ingest, and one run on the lake the known list was made from (skipped anywhere else)."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data import dividend_calendar as dc
from alpha_research.quant_data import verify_etf as v
from alpha_research.quant_data.pipelines import ingest_etf_bars as pipe
from alpha_research.quant_data.qconfig import QuantDataSettings

DAY = pd.Timedelta(days=1)
DAYS = pd.bdate_range("2015-01-01", "2024-12-31")
END = DAYS[-1]


def monthly(start="2015-01-15", end="2024-12-15") -> list[pd.Timestamp]:
    months = pd.date_range(start[:7] + "-01", end, freq="MS")
    return [m + pd.Timedelta(days=14) for m in months]  # the 15th of each month


def paid(days, amount=0.5) -> pd.DataFrame:
    return pd.DataFrame(
        {"ex_date": pd.to_datetime(sorted(days)), "dividend": float(amount)}
    )


def without(days, *months) -> list[pd.Timestamp]:
    return [d for d in days if d.strftime("%Y-%m") not in months]


def closes(end=END) -> pd.Series:
    return pd.Series(100.0, index=DAYS[DAYS <= end])


def found(actions, *, end=END) -> list[tuple[str, str]]:
    out = dc.gaps(actions, closes(end))
    return [(r.kind, str(r.date.date())) for r in out.itertuples()]


def bars_of() -> pd.DataFrame:
    price = closes()
    return pd.DataFrame({"session_date": price.index, "close": price.to_numpy()})


# ---------------------------------------------------------------- the rule


def test_a_full_monthly_list_has_no_gap():
    assert found(paid(monthly())) == []


def test_a_month_taken_out_is_named_with_the_usual_day_and_its_size():
    out = dc.gaps(paid(without(monthly(), "2019-06")), closes())
    assert out.to_dict("records") == [
        {"kind": "missing", "date": pd.Timestamp("2019-06-15"), "pct": 0.5}
    ]


def test_a_month_of_the_last_year_is_named_at_once():
    short = paid(without(monthly(), "2024-06"))  # no following year to judge it by
    assert found(short) == [("missing", "2024-06-15")]


def test_a_fund_is_judged_by_its_own_prices_only():
    """Found by the second program on 2026-12-28: 114 of 120 funds were silent about their last year, because six
    others had prices three weeks newer."""
    lost = paid(without(monthly(), "2024-06"))
    newer = bars_of().assign(
        session_date=lambda b: b["session_date"] + pd.Timedelta(days=21)
    )
    out, _ = dc.dataset_gaps(
        {"AAA": lost, "ZZZ": paid(monthly())}, {"AAA": bars_of(), "ZZZ": newer}
    )
    assert [(r.fund, str(r.date.date())) for r in out.itertuples()] == [
        ("AAA", "2024-06-15")
    ]


def test_the_usual_day_must_be_24_days_past():
    days = paid(monthly(end="2024-05-15"))  # June 2024 has not been paid yet
    assert found(days, end=pd.Timestamp("2024-07-08")) == []  # 23 days after June 15
    assert found(days, end=pd.Timestamp("2024-07-09")) == [("missing", "2024-06-15")]


def test_two_months_in_a_row_are_two_rows():
    assert found(paid(without(monthly(), "2019-06", "2019-07"))) == [
        ("missing", "2019-06-15"),
        ("missing", "2019-07-15"),
    ]


def test_a_payment_shifted_by_20_days_is_nothing():
    quarterly = [d for d in monthly() if d.month % 3 == 0]
    days = without(quarterly, "2019-06") + [pd.Timestamp("2019-06-15") + DAY * 20]
    assert found(paid(days)) == []
    assert found(paid(without(quarterly, "2019-06"))) == [("missing", "2019-06-15")]


def test_a_payment_twice_within_12_days_is_doubled_and_dated_by_the_second():
    days = monthly() + [pd.Timestamp("2019-06-18")]
    assert found(paid(days)) == [("doubled", "2019-06-18")]
    # 13 days apart, or a second one under 75% of the first, is not the same payment twice
    assert found(paid(monthly() + [pd.Timestamp("2019-06-28")])) == []
    small = paid(days)
    small.loc[small["ex_date"] == "2019-06-18", "dividend"] = 0.3
    assert found(small) == []


def test_a_pair_that_comes_every_december_is_a_habit():
    days = monthly() + [pd.Timestamp(f"{y}-12-23") for y in range(2015, 2025)]
    assert found(paid(days)) == []


def test_a_doubled_payment_is_one_lost_payment_the_year_after():
    days = without(monthly(), "2020-06") + [pd.Timestamp("2019-06-18")]
    assert found(paid(days)) == [
        ("doubled", "2019-06-18"),
        ("missing", "2020-06-15"),
    ]


def test_quarterly_turning_monthly_is_nothing_in_the_first_year():
    days = [d for d in monthly(end="2020-12-15") if d.month % 3 == 0]
    days += monthly("2021-01-15")
    out = found(paid(days))
    assert [d for _, d in out if d < "2022"] == []


def test_fewer_than_six_payments_is_too_short_and_is_reported():
    five = paid(monthly(end="2015-05-15"))
    assert dc.gaps(five, closes()) is None
    bars = {"OLD": bars_of(), "NEW": bars_of()}
    rows, short = dc.dataset_gaps(
        {"OLD": paid(without(monthly(), "2019-06")), "NEW": five}, bars
    )
    assert short == ["NEW"]
    assert rows[["fund", "kind"]].values.tolist() == [["OLD", "missing"]]


# ---------------------------------------------------------------- the known list and the verifier


def rows(*entries) -> pd.DataFrame:
    frame = pd.DataFrame(list(entries), columns=["fund", "kind", "date"])
    return frame.assign(date=pd.to_datetime(frame["date"]))


HEADER = "fund,kind,date,class,sources,note\n"


def test_compare_matches_the_closest_listed_row_first():
    now = rows(("AAA", "missing", "2019-05-26"), ("AAA", "missing", "2019-06-15"))
    listed = rows(("AAA", "missing", "2019-06-15"), ("BBB", "missing", "2019-05-26"))
    actions = {"AAA": paid(without(monthly(), "2019-06")), "BBB": paid(monthly())}
    known, new, gone = dc.compare(now, listed, actions)
    assert [str(d.date()) for d in known["date"]] == ["2019-06-15"]
    assert [str(d.date()) for d in new["date"]] == ["2019-05-26"]
    assert gone["fund"].tolist() == ["BBB"]
    # only the funds at hand are compared: BBB is not there, so nothing is said about it
    assert dc.compare(now, listed, {"AAA": actions["AAA"]})[2].empty


def test_lost_months_of_a_fund_that_stopped_stay_known_and_the_stop_is_one_row():
    """Nothing after December 2020. While 2021 is the last year, each lost month shows; with prices to the end of
    2024 the rule has nothing to judge them by. The list did not change, so none of them is gone.
    """
    stopped = paid(monthly(end="2020-12-15"))
    first = found(stopped, end=pd.Timestamp("2021-12-31"))
    assert first == [("missing", f"2021-{m:02d}-15") for m in range(1, 12)]
    later, _ = dc.dataset_gaps({"AAA": stopped}, {"AAA": bars_of()})
    assert later[["kind", "date", "pct"]].to_dict("records") == [
        {"kind": "stopped", "date": pd.Timestamp("2021-12-15"), "pct": 0.5}
    ]
    listed = rows(*[("AAA", kind, day) for kind, day in first])
    known, new, gone = dc.compare(later, listed, {"AAA": stopped})
    assert (len(known), len(new), len(gone)) == (11, 1, 0)
    listed = rows(
        *[("AAA", kind, day) for kind, day in first], ("AAA", "stopped", "2021-12-15")
    )
    assert [len(x) for x in dc.compare(later, listed, {"AAA": stopped})] == [12, 0, 0]
    known, _, gone = dc.compare(later[:0], listed, {"AAA": paid(monthly())})
    assert (len(known), len(gone)) == (0, 12)  # the vendor filled them in


def test_a_fund_has_stopped_after_400_days_and_not_before():
    days = paid(monthly(end="2023-06-15"))
    last = pd.Timestamp("2023-06-15")
    assert "stopped" not in {k for k, _ in found(days, end=last + DAY * 400)}
    later = found(days, end=last + DAY * 404)
    assert [row for row in later if row[0] == "stopped"] == [("stopped", "2024-06-15")]
    # the eleven lost months before it are their own holes; the one of June 2024 is the stopped row itself
    assert [d for k, d in later if k == "missing"][-1] == "2024-05-15"
    assert len(later) == 12


def test_a_stopped_row_goes_when_the_fund_pays_again():
    listed = rows(("AAA", "stopped", "2021-12-15"))
    none = rows()
    # still the same last payment, and not yet 400 days old at the prices at hand: known, not gone
    stopped = {"AAA": paid(monthly(end="2020-12-15"))}
    assert [len(x) for x in dc.compare(none, listed, stopped)] == [1, 0, 0]
    again = {"AAA": paid(monthly(end="2020-12-15") + [pd.Timestamp("2022-03-15")])}
    assert [len(x) for x in dc.compare(none, listed, again)] == [0, 0, 1]


def test_a_hole_that_waits_for_the_payment_two_years_after_is_listed_and_then_found():
    """June 2017 and June 2019 are lost. 2019 has no June two years before it, so only June 2021 can confirm it."""
    lost = without(monthly(), "2017-06", "2019-06")
    listed = rows(("AAA", "missing", "2017-06-15"), ("AAA", "missing", "2019-06-15"))
    for end, seen in (("2021-05-31", False), ("2021-08-31", True)):
        actions = paid([d for d in lost if d <= pd.Timestamp(end)])
        assert (
            ("missing", "2019-06-15") in found(actions, end=pd.Timestamp(end))
        ) is seen
        now, _ = dc.dataset_gaps({"AAA": actions}, {"AAA": bars_of()[DAYS <= end]})
        known, new, gone = dc.compare(now, listed, {"AAA": actions})
        assert (len(known), len(new), len(gone)) == (2, 0, 0)
        assert known["pct"].isna().sum() == (0 if seen else 1)


def test_a_too_short_fund_is_new_unless_listed_and_a_listed_one_goes_at_six_payments():
    five = {"NEW": paid(monthly(end="2015-05-15"))}
    none = dc.dataset_gaps(five, {"NEW": bars_of()})[0]
    known, new, gone = dc.compare(none, rows(), five)
    assert (len(known), len(gone)) == (0, 0)
    assert new[["fund", "kind"]].values.tolist() == [["NEW", "short"]]
    listed = rows(("NEW", "short", None))
    assert [len(x) for x in dc.compare(none, listed, five)] == [1, 0, 0]
    wiped = {"NEW": paid([])}
    assert [len(x) for x in dc.compare(none, rows(), wiped)] == [0, 1, 0]
    six = {"NEW": paid(monthly(end="2015-06-15"))}
    assert [len(x) for x in dc.compare(none, listed, six)] == [0, 0, 1]


def test_a_double_with_a_third_payment_beside_it_goes_when_the_twin_goes():
    """OIH, August 2011: a smaller payment a few days before the pair is not a twin of either."""
    pair = paid(monthly() + [pd.Timestamp("2019-06-18")])
    third = pd.DataFrame({"ex_date": [pd.Timestamp("2019-06-07")], "dividend": [0.1]})
    three = pd.concat([pair, third]).sort_values("ex_date", ignore_index=True)
    listed = rows(("AAA", "doubled", "2019-06-18"))
    now = rows()
    assert [len(x) for x in dc.compare(now, listed, {"AAA": three})] == [1, 0, 0]
    once = three[three["ex_date"] != pd.Timestamp("2019-06-18")]
    assert [len(x) for x in dc.compare(now, listed, {"AAA": once})] == [0, 0, 1]


def test_a_double_is_gone_when_its_twin_is():
    twice = paid(monthly() + [pd.Timestamp("2019-06-18")])
    listed = rows(("AAA", "doubled", "2019-06-18"))
    now, _ = dc.dataset_gaps({"AAA": twice}, {"AAA": bars_of()})
    assert [len(x) for x in dc.compare(now, listed, {"AAA": twice})] == [1, 0, 0]
    assert [len(x) for x in dc.compare(now[:0], listed, {"AAA": twice})] == [1, 0, 0]
    once = {"AAA": paid(monthly())}
    assert [len(x) for x in dc.compare(now[:0], listed, once)] == [0, 0, 1]


def check(actions: pd.DataFrame, listed: pd.DataFrame):
    per_symbol = {"AAA": {"fail": {}, "warn": {}}, "NEW": {"fail": {}, "warn": {}}}
    counts = v.check_dividends(
        per_symbol,
        {"AAA": actions, "NEW": paid(monthly(end="2015-05-15"))},
        {"AAA": bars_of(), "NEW": bars_of()},
        pd.concat([listed, rows(("NEW", "short", None))], ignore_index=True),
    )
    assert counts["too_short"] == ["NEW"] and per_symbol["NEW"] == {
        "fail": {},
        "warn": {},
    }
    return per_symbol["AAA"], counts


def test_a_new_gap_fails_a_listed_one_warns_and_a_repaired_one_warns():
    lost = paid(without(monthly(), "2019-06"))
    listed = rows(("AAA", "missing", "2019-06-15"))

    res, counts = check(lost, rows())
    assert res["fail"]["dividend_gap_new"] == {
        "n": 1,
        "dates": ["2019-06-15"],
        "kinds": ["missing"],
        "pct_of_price": [0.5],
    }
    assert res["warn"] == {} and counts["new"] == 1

    res, counts = check(lost, listed)
    assert res["fail"] == {} and list(res["warn"]) == ["dividend_gap_known"]
    assert (counts["known"], counts["carried"], counts["new"]) == (1, 0, 0)

    res, counts = check(paid(monthly()), listed)  # the vendor repaired its list
    assert res["fail"] == {} and list(res["warn"]) == ["dividend_gap_gone"]
    assert res["warn"]["dividend_gap_gone"]["dates"] == ["2019-06-15"]
    assert counts["gone"] == 1


def test_an_unlisted_short_fund_fails_and_a_listed_fund_that_is_gone_is_only_named():
    per_symbol = {"NEW": {"fail": {}, "warn": {}}}
    counts = v.check_dividends(
        per_symbol,
        {"NEW": paid(monthly(end="2015-05-15"))},
        {"NEW": bars_of()},
        rows(("OLD", "missing", "2019-06-15")),
    )
    assert per_symbol["NEW"]["fail"]["dividend_gap_new"] == {
        "n": 1,
        "dates": [""],
        "kinds": ["short"],
        "pct_of_price": [None],
    }
    assert per_symbol["NEW"]["warn"] == {}
    assert (counts["new"], counts["known"], counts["carried"], counts["gone"]) == (
        1,
        0,
        0,
        0,
    )
    assert counts["not_checked"] == ["OLD"]
    line = v._dividend_line({"dividend_gaps": counts})
    assert line[1] == "- On the dividend list but not among the funds checked: OLD"


@pytest.mark.parametrize(
    "text, said",
    [
        ("", "line 1: column missing: fund, kind, date"),
        ("fund,kind,class\nAAA,missing,open\n", "line 1: column missing: date"),
        (HEADER + "AAA,missing\n", "line 2: column missing"),
        (HEADER + "AAA,mising,2019-06-15,open,,x\n", "line 2: unknown kind 'mising'"),
        (HEADER + "AAA,missing,2019-13-01,open,,x\n", "line 2: date cannot be read"),
        (HEADER + "AAA,missing,15/06/2019,open,,x\n", "line 2: date cannot be read"),
        (HEADER + "AAA,missing,,open,,x\n", "line 2: date cannot be read"),
        (HEADER + "AAA,short,soon,,,x\n", "line 2: date cannot be read"),
        (HEADER + "AAA,short,,,,x\nAAA,short,,,,y\n", "line 3: this row stands twice"),
    ],
)
def test_a_damaged_list_file_is_refused_with_its_line(
    tmp_path, monkeypatch, text, said
):
    monkeypatch.setattr(dc, "KNOWN_DIR", tmp_path)
    (tmp_path / "etf_us_dividend_gaps.csv").write_text(text)
    with pytest.raises(ValueError, match="etf_us_dividend_gaps.csv " + said):
        dc.load_known("etf_us")


# ---------------------------------------------------------------- ingest and verify on a made-up lake


def snapshot(lost: str = "2019-06") -> pd.DataFrame:
    n = len(DAYS)
    dividend = np.zeros(n)  # paid on the first business day from the 15th
    dividend[DAYS.searchsorted(without(monthly(), lost))] = 0.1
    return pd.DataFrame(
        {
            "session_date": DAYS,
            "open": 100.0,
            "high": 101.0,
            "low": 99.0,
            "close": 100.0,
            "adj_close": 100.0,
            "volume": np.full(n, 1000, dtype="int64"),
            "dividend": dividend,
            "capital_gain": 0.0,
            "split_ratio": 1.0,
        }
    )


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path / "tracker"))
    monkeypatch.delenv("DATA_TRACKER_SPOOL", raising=False)
    monkeypatch.setattr(dc, "KNOWN_DIR", tmp_path / "known")
    return QuantDataSettings(
        data_lake_root=tmp_path / "lake",
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=tmp_path / "lake" / "x.duckdb",
    )


def ingest(settings, universe="etf_us"):
    return pipe.ingest_etf_bars(
        ["AAA"],
        fetch=lambda s: (snapshot(), {}),
        pause=0,
        settings=settings,
        today="2025-01-02",
        universe=universe,
    )


def dividend_event(tmp_path, universe="etf_us") -> str:
    ledger = (tmp_path / "tracker" / "ledger.jsonl").read_text().splitlines()
    wanted = f"yfinance/corporate_actions/{universe}/1d"
    return [e["summary"] for e in map(json.loads, ledger) if e["dataset"] == wanted][-1]


def test_ingest_prints_new_gaps_and_counts_them_in_its_event(
    settings, tmp_path, capsys
):
    assert ingest(settings).status == "success"
    assert "NEW dividend gap: AAA missing 2019-06-15 (0.10% of price)" in (
        capsys.readouterr().out
    )
    assert dividend_event(tmp_path).endswith(
        "new dividend gaps 1 (0 funds too short to judge)"
    )


def test_a_fault_in_the_check_does_not_break_the_ingest(
    settings, tmp_path, monkeypatch, capsys
):
    def boom(*args, **kwargs):
        raise KeyError("dividend")

    monkeypatch.setattr(dc, "dataset_gaps", boom)
    assert ingest(settings).status == "success"
    assert "dividend gap check failed: KeyError" in capsys.readouterr().out
    assert "dividend gap check FAILED: KeyError" in dividend_event(tmp_path)


def test_a_damaged_list_does_not_break_the_ingest(settings, tmp_path, capsys):
    (tmp_path / "known").mkdir()
    (tmp_path / "known" / "etf_us_dividend_gaps.csv").write_text(
        HEADER + "AAA,mising,,,,\n"
    )
    assert ingest(settings).status == "success"
    assert "dividend gap check failed: ValueError" in capsys.readouterr().out
    assert "line 2: unknown kind" in dividend_event(tmp_path)


def test_ingest_names_a_fund_that_turned_too_short(
    settings, tmp_path, monkeypatch, capsys
):
    monkeypatch.setattr(dc, "MIN_PAYMENTS", 1000)
    assert ingest(settings).status == "success"
    assert (
        "NEW dividend gap: AAA has too few payments to judge" in capsys.readouterr().out
    )
    assert dividend_event(tmp_path).endswith(
        "new dividend gaps 1 (1 funds too short to judge; too short and not listed: AAA)"
    )


def test_other_universes_are_not_checked(settings, tmp_path, capsys):
    ingest(settings, universe="benchmark_etf")
    assert "dividend gap" not in capsys.readouterr().out
    assert "dividend gap" not in dividend_event(tmp_path, "benchmark_etf")


def test_verify_fails_on_a_new_gap_and_warns_on_a_listed_one(settings, tmp_path):
    ingest(settings)
    report = v.verify(settings, today="2025-01-02", golden_values=[])
    assert report["status"] == "FAIL"
    assert "dividend_gap_new" in report["per_symbol"]["AAA"]["fail"]
    assert report["dividend_gaps"] == {
        "known": 0,
        "carried": 0,
        "new": 1,
        "gone": 0,
        "too_short": [],
        "not_checked": [],
    }

    (tmp_path / "known").mkdir()
    (tmp_path / "known" / "etf_us_dividend_gaps.csv").write_text(
        "fund,kind,date,class,sources,note\nAAA,missing,2019-06-15,open,,not settled\n"
    )
    report = v.verify(settings, today="2025-01-02", golden_values=[])
    assert "dividend_gap_new" not in report["per_symbol"]["AAA"]["fail"]
    assert "dividend_gap_known" in report["per_symbol"]["AAA"]["warn"]
    v.write_report(report, tmp_path / "out")
    text = (tmp_path / "out" / "report.md").read_text()
    assert (
        "- Dividend gaps: 1 known (1 found today, 0 only carried on from the list), 0 new, 0 listed but gone; 0 funds"
        in text
    )


# ---------------------------------------------------------------- the list in the repository, and the lake


def test_the_known_list_is_well_formed_and_holds_no_amounts():
    listed = dc.load_known("etf_us")
    assert list(listed.columns) == ["fund", "kind", "date", "class", "sources", "note"]
    assert listed["kind"].value_counts().to_dict() == {
        "missing": 91,
        "short": 15,
        "doubled": 10,
        "stopped": 2,
    }
    assert listed["class"].value_counts().to_dict() == {
        "open": 72,
        "vendor_error": 27,
        "": 15,  # a short row is not a finding to judge
        "real": 4,
    }
    assert not listed.duplicated(["fund", "kind", "date"]).any()
    proven = listed[listed["class"] == "vendor_error"]
    assert (proven["sources"].str.count("https://") == 2).all()


#: the newest session of the ``etf_us`` lake the known list was made from (2026-12-28)
LISTED_FROM = ("2026-12-21", "2026-12-18")


def test_the_lake_the_list_was_made_from_shows_exactly_the_listed_rows():
    lake = QuantDataSettings.from_env().data_lake_root / "clean/yfinance"
    manifest = lake / "bars/etf_us/1d/_ingest_manifest.json"
    if not manifest.exists():
        pytest.skip("no ETF lake here")
    meta = json.loads(manifest.read_text())
    state = (
        meta["started_at"][:10],
        max(f["last_session"] for f in meta["files"]),
    )
    if state != LISTED_FROM:
        pytest.skip("the lake has moved on: the verifier compares it with the list")

    funds = [f["symbol"] for f in meta["files"]]

    def read(kind: str) -> dict[str, pd.DataFrame]:
        root = lake / kind / "etf_us/1d"
        return {
            f: pd.read_parquet(root / f"symbol={f}/part-000.parquet") for f in funds
        }

    actions = read("corporate_actions")
    now, _ = dc.dataset_gaps(actions, read("bars"))
    known, new, gone = dc.compare(now, dc.load_known("etf_us"), actions)
    assert (len(known), len(new), len(gone)) == (103 + 15, 0, 0)
    gap_rows = known[known["kind"] != "short"]
    carried = gap_rows[gap_rows["pct"].isna()]  # listed, not found today
    assert sorted(carried["fund"]) == ["BOTZ", "CIBR", "TIP", "XBI"]
