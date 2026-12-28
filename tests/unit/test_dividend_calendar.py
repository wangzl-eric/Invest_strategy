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


def test_a_fund_that_stopped_paying_stays_a_known_gap():
    """Nothing after December 2020. While 2021 is the last year, each lost month shows; with prices to the end of
    2024 the rule has nothing to judge them by and falls silent. The list did not change, so none of them is gone.
    """
    stopped = paid(monthly(end="2020-12-15"))
    first = found(stopped, end=pd.Timestamp("2021-12-31"))
    assert first == [("missing", f"2021-{m:02d}-15") for m in range(1, 12)]
    later, _ = dc.dataset_gaps({"AAA": stopped}, {"AAA": bars_of()})
    assert later.empty
    listed = rows(*[("AAA", kind, day) for kind, day in first])
    known, new, gone = dc.compare(later, listed, {"AAA": stopped})
    assert (len(known), len(new), len(gone)) == (11, 0, 0)
    known, _, gone = dc.compare(later, listed, {"AAA": paid(monthly())})
    assert (len(known), len(gone)) == (0, 11)  # the vendor filled them in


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
        listed,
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
    assert counts["known"] == 1

    res, counts = check(paid(monthly()), listed)  # the vendor repaired its list
    assert res["fail"] == {} and list(res["warn"]) == ["dividend_gap_gone"]
    assert res["warn"]["dividend_gap_gone"]["dates"] == ["2019-06-15"]
    assert counts["gone"] == 1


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
        "new": 1,
        "gone": 0,
        "too_short": [],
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
    assert "- Dividend gaps: 1 known, 0 new, 0 listed but gone; 0 funds" in text


# ---------------------------------------------------------------- the list in the repository, and the lake


def test_the_known_list_is_well_formed_and_holds_no_amounts():
    listed = dc.load_known("etf_us")
    assert list(listed.columns) == ["fund", "kind", "date", "class", "sources", "note"]
    assert set(listed["kind"]) == {"missing", "doubled"}
    assert listed["class"].value_counts().to_dict() == {
        "open": 66,
        "vendor_error": 27,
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
    assert (len(known), len(new), len(gone)) == (97, 0, 0)
    assert (
        known["pct"].notna().all()
    )  # each of them is found today, none is only carried on
