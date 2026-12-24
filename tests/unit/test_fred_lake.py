"""FRED lake (WP-1.1a part 3): PIT availability from the lag table, the
fail-closed ingest, the PIT read path, and verifier fault injection — all on
synthetic series, never the network."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data import lake
from alpha_research.quant_data import verify_fred as v
from alpha_research.quant_data.connectors import fred_series as fs
from alpha_research.quant_data.pipelines import ingest_fred as pipe
from alpha_research.quant_data.qconfig import QuantDataSettings

TODAY = "2024-03-20"


def daily(n: int = 2000, value=None) -> pd.DataFrame:
    dates = pd.bdate_range(end="2024-03-18", periods=n)  # ~8 years, current at TODAY
    vals = np.full(n, 2.0) if value is None else value
    return pd.DataFrame({"date": dates, "value": vals})


def monthly(start: str = "2010-01-01", end: str = "2024-02-01") -> pd.DataFrame:
    dates = pd.date_range(start, end, freq="MS")
    return pd.DataFrame({"date": dates, "value": np.linspace(200, 300, len(dates))})


def info(obs: pd.DataFrame, freq: str, units: str = "Percent") -> dict:
    return {
        "frequency": freq,
        "units": units,
        "observation_start": str(obs["date"].iloc[0].date()),
    }


def test_availability_is_reference_date_plus_registered_lag():
    obs = monthly("2024-01-01", "2024-02-01")
    out = fs.with_availability(obs, "CPIAUCSL")  # lag 56 (G209)
    first = out["value_available_at"].iloc[0]
    assert str(first.tz) == "UTC"
    assert first.tz_convert(fs.ET) == pd.Timestamp("2024-02-26 09:00", tz=fs.ET)


def test_unregistered_series_is_refused():
    with pytest.raises(KeyError, match="no publication lag"):
        fs.with_availability(monthly(), "NOT_A_SERIES")


def test_revisions_count_changed_and_removed_observations():
    old = monthly("2023-01-01", "2023-06-01")
    new = old.copy()
    new.loc[2, "value"] += 0.1
    rev = fs.revisions(old, new.drop(index=5))
    assert rev["revised"] == 1 and rev["deleted"] == 1
    assert rev["sample"][0] == "2023-03-01"


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path / "tracker"))
    return QuantDataSettings(
        data_lake_root=tmp_path / "lake",
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=tmp_path / "lake" / "x.duckdb",
    )


def series_fixture():
    d10, d2 = daily(value=np.full(2000, 3.0)), daily(value=np.full(2000, 1.0))
    t = daily(value=np.full(2000, 2.0))
    cpi = monthly()
    return {
        "DGS10": (d10, info(d10, "Daily")),
        "DGS2": (d2, info(d2, "Daily")),
        "T10Y2Y": (t, info(t, "Daily")),
        "CPIAUCSL": (cpi, info(cpi, "Monthly", "Index 1982-1984=100")),
    }


def run_ingest(settings, frames, today=TODAY):
    return pipe.ingest_fred(
        list(frames), fetch=lambda s: frames[s], pause=0, settings=settings, today=today
    )


def test_ingest_writes_pit_observations_readable_through_the_lake(settings):
    m = run_ingest(settings, series_fixture())
    assert m.status == "success" and m.outputs["series"] == 4
    got = lake.scan(
        kind="macro",
        provider="fred",
        start="2024-01-01",
        end="2024-02-01",
        filters={"series_id": "CPIAUCSL"},
        settings=settings,
    )
    # PIT view: `date` is when the value became known, the period is kept
    assert got["reference_date"].tolist() == [
        pd.Timestamp("2024-01-01"),
        pd.Timestamp("2024-02-01"),
    ]
    assert got["date"].tolist() == [
        pd.Timestamp("2024-02-26"),  # reference date + 56 (G209)
        pd.Timestamp("2024-03-28"),
    ]


def test_weekly_release_is_written_by_the_rule_and_old_files_are_held_when_read(
    settings,
):
    """G286: the ingest dates a H.10 week by its release. A file written under the old one-day lag stays as it is on
    disk (and the verifier says so), and the reader takes the later of the two dates."""
    fx = daily()
    walcl = pd.DataFrame({"date": pd.date_range("2016-01-06", "2024-03-13", freq="7D")})
    walcl["value"] = 1.0
    frames = {
        "DTWEXBGS": (fx, info(fx, "Daily", "Index")),
        "WALCL": (walcl, info(walcl, "Weekly", "Millions")),
        "DGS10": (fx, info(fx, "Daily")),
    }
    m = run_ingest(settings, frames)
    entry = {f["series_id"]: f for f in m.files}
    assert (entry["DTWEXBGS"]["lag_days"], entry["DTWEXBGS"]["release_rule"]) == (
        9,
        "H.10",
    )
    assert (entry["DGS10"]["lag_days"], entry["DGS10"]["release_rule"]) == (1, "")

    def read(sid, **kw):
        got = lake.scan(
            kind="macro",
            provider="fred",
            start="2024-02-12",
            end="2024-02-16",
            filters={"series_id": sid},
            settings=settings,
            **kw,
        )
        return got

    # the week before Presidents' Day (Monday 2024-02-19): out on Tuesday, usable on Wednesday
    assert (read("DTWEXBGS")["date"] == pd.Timestamp("2024-02-21")).all()
    dgs10 = read("DGS10")

    part = "clean/fred/macro/global/native/series_id={}/part-000.parquet"
    path = settings.data_lake_root / part.format("DTWEXBGS")
    old = pd.read_parquet(path)
    old["value_available_at"] = (
        (old["date"] + pd.Timedelta(days=1, hours=9))
        .dt.tz_localize(fs.ET)
        .dt.tz_convert("UTC")
    )
    old.to_parquet(path, index=False)
    before = path.read_bytes()

    got = read("DTWEXBGS")
    assert len(got) == 5 and (got["date"] == pd.Timestamp("2024-02-21")).all()
    assert got["reference_date"].is_monotonic_increasing
    assert (read("DTWEXBGS", columns=["value"])["date"] == got["date"]).all()
    assert path.read_bytes() == before
    pd.testing.assert_frame_equal(read("DGS10"), dgs10)
    res = v.check_series(old, entry["DTWEXBGS"], series_id="DTWEXBGS", today=TODAY)
    assert res["fail"] == {"availability": True}


def test_ingest_refuses_unregistered_series_and_writes_nothing(settings):
    frames = series_fixture()
    frames["MYSTERY"] = frames["DGS10"]
    with pytest.raises(RuntimeError, match="MYSTERY"):
        run_ingest(settings, frames)
    clean = settings.data_lake_root / "clean/fred/macro/global/native"
    assert not list(clean.glob("series_id=*"))


def test_reserved_dollar_indices_come_only_when_named(monkeypatch, capsys):
    from types import SimpleNamespace

    asked = []
    done = SimpleNamespace(status="success", outputs={}, anomalies={})
    monkeypatch.setattr(pipe, "ingest_fred", lambda s: asked.append(s) or done)
    monkeypatch.setattr("sys.argv", ["ingest_fred"])
    pipe.main()
    monkeypatch.setattr("sys.argv", ["ingest_fred", "--series", "TWEX,TWEXMTHY"])
    pipe.main()
    everything = set(pipe.PUBLICATION_LAG_DAYS)
    assert everything - set(asked[0]) == {"TWEX", "TWEXMTHY"}
    assert "DTWEXBGS" in asked[0] and asked[1] == ["TWEX", "TWEXMTHY"]
    monkeypatch.setattr("sys.argv", ["ingest_fred", "--help"])
    with pytest.raises(SystemExit):
        pipe.main()
    assert "except TWEX, TWEXMTHY" in " ".join(capsys.readouterr().out.split())


def test_second_ingest_records_revisions(settings):
    frames = series_fixture()
    run_ingest(settings, frames, today="2024-03-19")
    cpi, meta = frames["CPIAUCSL"]
    cpi = cpi.copy()
    cpi.loc[10, "value"] += 0.5
    frames["CPIAUCSL"] = (cpi, meta)
    m = run_ingest(settings, frames)
    assert m.anomalies["revised_observations"] == 1


def test_verify_clean_lake_passes_identity_and_golden(settings, monkeypatch):
    run_ingest(settings, series_fixture())
    monkeypatch.setattr(v, "GOLDEN", [("DGS10", "2020-03-09", 3.0)])
    report = v.verify(settings, today=TODAY)
    assert report["status"] == "PASS", report
    assert report["L5_t10y2y"]["within_0.011"] == 1.0
    assert report["L5_zq_dff"] is None  # no futures chain in this lake


def test_verify_catches_broken_identity_and_golden(settings, monkeypatch):
    frames = series_fixture()
    t, meta = frames["T10Y2Y"]
    frames["T10Y2Y"] = (t.assign(value=2.5), meta)
    run_ingest(settings, frames)
    monkeypatch.setattr(v, "GOLDEN", [("DGS10", "2020-03-09", 0.54)])
    report = v.verify(settings, today=TODAY)
    assert report["status"] == "FAIL"
    assert {"L5_t10y2y", "L6_golden"} <= set(report["fail"])


def test_verify_partial_manifest_reads_identity_and_golden_series_from_the_lake(
    settings, monkeypatch
):
    """G245: a --series ingest writes a manifest of those series only; L5 and L6 still run on the lake's files."""
    frames = series_fixture()
    run_ingest(settings, frames)
    run_ingest(
        settings, {"CPIAUCSL": frames["CPIAUCSL"]}
    )  # partial: the manifest lists CPIAUCSL only
    monkeypatch.setattr(v, "GOLDEN", [("DGS10", "2020-03-09", 3.0)])
    report = v.verify(settings, today=TODAY)
    assert list(report["per_series"]) == ["CPIAUCSL"]
    assert {"DGS10", "DGS2", "T10Y2Y"} <= set(report["read_from_lake"])
    assert report["L5_t10y2y"]["within_0.011"] == 1.0
    assert report["golden"][0]["pass"] and not report["golden"][0]["not_run"]
    assert report["status"] == "PASS", report


def test_verify_golden_without_a_lake_file_is_not_run_and_never_passes(
    settings, monkeypatch
):
    run_ingest(settings, series_fixture())
    monkeypatch.setattr(v, "GOLDEN", [("UNRATE", "2020-04-01", 14.8)])
    report = v.verify(settings, today=TODAY)
    g = report["golden"][0]
    assert g["not_run"] and not g["pass"]
    assert report["status"] == "FAIL" and "L6_golden" in report["fail"]


def test_net_percentage_series_may_run_to_minus_100_other_percent_series_not():
    """G245: DRTSCILM is a net share (tightening minus easing): -32.4 is net easing, not an error."""
    dates = pd.date_range("2000-01-01", periods=96, freq="QS")
    clean = fs.with_availability(
        pd.DataFrame({"date": dates, "value": np.r_[np.full(95, 10.0), -32.4]}),
        "DRTSCILM",
    )
    net = {
        "title": "Net Percentage of Domestic Banks Tightening Standards for C&I Loans",
        "frequency": "Quarterly",
        "units": "Percent",
        "observation_start": "2000-01-01",
    }
    plain = dict(net, title="Some Rate")
    assert (
        "value_domain"
        not in v.check_series(clean, net, series_id="DRTSCILM", today="2024-02-01")[
            "fail"
        ]
    )
    assert (
        "value_domain"
        in v.check_series(clean, plain, series_id="DRTSCILM", today="2024-02-01")[
            "fail"
        ]
    )
    below = clean.assign(value=clean["value"].where(clean.index < 95, -100.5))
    assert (
        "value_domain"
        in v.check_series(below, net, series_id="DRTSCILM", today="2024-02-01")["fail"]
    )


def test_check_series_fault_injection():
    obs = monthly()
    clean = fs.with_availability(obs, "CPIAUCSL")
    meta = info(obs, "Monthly", "Index")
    assert v.check_series(clean, meta, series_id="CPIAUCSL", today=TODAY)["warn"] == {}

    gap = fs.with_availability(obs.drop(index=50), "CPIAUCSL")
    assert (
        "gaps" in v.check_series(gap, meta, series_id="CPIAUCSL", today=TODAY)["warn"]
    )
    late = v.check_series(clean, meta, series_id="CPIAUCSL", today="2024-07-01")
    assert "stale_end" in late["warn"]
    neg = clean.assign(value=-clean["value"])
    assert (
        "value_domain"
        in v.check_series(neg, meta, series_id="CPIAUCSL", today=TODAY)["fail"]
    )
    early = clean.assign(
        value_available_at=clean["value_available_at"] - pd.Timedelta(days=30)
    )
    assert (
        "availability"
        in v.check_series(early, meta, series_id="CPIAUCSL", today=TODAY)["fail"]
    )
    short = fs.with_availability(monthly("2022-01-01"), "CPIAUCSL")
    res = v.check_series(
        short, info(short, "Monthly", "Index"), series_id="CPIAUCSL", today=TODAY
    )
    assert "short_history" in res["warn"]


def test_fetch_series_normalises_fredapi_output(monkeypatch):
    import sys
    import types

    class FakeFred:
        def __init__(self, api_key):
            assert api_key == "k"

        def get_series(self, sid):
            idx = pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"])
            return pd.Series([1.0, np.nan, 3.0], index=idx)

        def get_series_info(self, sid):
            return pd.Series(
                {
                    "title": "T",
                    "frequency": "Daily",
                    "units": "Percent",
                    "observation_start": "2024-01-01",
                    "last_updated": "x",
                }
            )

    monkeypatch.setitem(sys.modules, "fredapi", types.SimpleNamespace(Fred=FakeFred))
    obs, meta = fs.fetch_series("DGS10", api_key="k")
    assert obs["value"].tolist() == [1.0, 3.0]
    assert meta["missing_dropped"] == 1 and meta["observation_start"] == "2024-01-01"


def test_zq_identity_against_a_synthetic_expiry(settings, monkeypatch):
    days = pd.date_range("2024-01-01", "2024-01-31")
    dff = pd.DataFrame({"date": days, "value": np.where(days.day <= 15, 5.33, 5.31)})
    settle = 100 - dff["value"].mean()
    exp = pd.Timestamp("2024-01-31 21:00", tz="UTC")
    chain = pd.DataFrame(
        {
            "raw_symbol": ["ZQF4"],
            "session_date": [pd.Timestamp("2024-01-31")],
            "expiration": [exp],
            "settle": [round(settle, 4)],
        }
    )
    monkeypatch.setattr(lake, "get_futures_chain", lambda *a, **k: chain)
    got = v.zq_identity(dff, settings)
    assert got["contracts"] == 1 and got["within_0.5bp"] == 1.0


def test_write_report_renders_json_and_markdown(settings, tmp_path, monkeypatch):
    run_ingest(settings, series_fixture())
    monkeypatch.setattr(v, "GOLDEN", [])
    path = v.write_report(v.verify(settings, today=TODAY), tmp_path / "out")
    assert path.read_text().endswith("\n")
    assert "| CPIAUCSL | Monthly |" in (tmp_path / "out" / "report.md").read_text()
