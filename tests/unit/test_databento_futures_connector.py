"""Offline unit tests for the Databento CME futures-chain connector.

No network: the statistics / definition frames are built by hand in the shape
``DBNStore.to_df()`` returns (index = ts_recv). They lock in the point-in-time
rules — final-over-preliminary settles, holiday rows dropped, expiration-based
ranking with far-end trimming — which were verified against live GLBX.MDP3 data.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data.connectors.databento_futures import (
    CHAIN_COLUMNS,
    DatabentoFuturesConnector,
    build_chain,
    build_chain_with_anomalies,
    continuous_symbols,
    normalize_statistics,
    normalize_statistics_with_anomalies,
)

UTC = "UTC"


def _ts(s: str) -> pd.Timestamp:
    return pd.Timestamp(s, tz=UTC)


def _stat(recv, iid, ref, stat_type, price=float("nan"), qty=0, flags=0, action=1):
    return {
        "ts_recv": _ts(recv),
        "instrument_id": iid,
        "ts_ref": _ts(ref),
        "stat_type": stat_type,
        "price": price,
        "quantity": qty,
        "stat_flags": flags,
        "update_action": action,
    }


def _stats(rows) -> pd.DataFrame:
    return pd.DataFrame(rows).set_index("ts_recv")


def _defs(rows) -> pd.DataFrame:
    df = pd.DataFrame(
        [
            {
                "ts_recv": _ts("2026-09-01"),
                "instrument_id": iid,
                "instrument_class": cls,
                "asset": root,
                "raw_symbol": raw,
                "expiration": _ts(exp),
            }
            for iid, cls, root, raw, exp in rows
        ]
    )
    return df.set_index("ts_recv")


DEFS = _defs(
    [
        (1, "F", "CL", "CLV6", "2026-09-22 18:30"),
        (2, "F", "CL", "CLX6", "2026-10-20 18:30"),
        (3, "F", "CL", "CLZ6", "2026-11-20 19:30"),
        (99, "S", "CL", "CLV6-CLX6", "2026-09-22 18:30"),  # calendar spread — excluded
    ]
)


class TestSymbols:
    def test_continuous_symbols_pad_far_end(self):
        assert continuous_symbols({"CL": 2}) == ["CL.c.0", "CL.c.1", "CL.c.2"]
        assert continuous_symbols({"CL": 2}, extra=0) == ["CL.c.0", "CL.c.1"]


class TestNormalizeStatistics:
    def test_final_settle_wins_over_later_preliminary(self):
        rows = [
            _stat("2026-09-14 18:30", 2, "2026-09-14", 3, price=97.10, flags=2),
            _stat("2026-09-14 23:02", 2, "2026-09-14", 3, price=97.14, flags=3),
            # a stray preliminary arriving after the final must not overwrite it
            _stat("2026-09-14 23:30", 2, "2026-09-14", 3, price=99.99, flags=2),
        ]
        out = normalize_statistics(_stats(rows))
        assert len(out) == 1
        assert out.loc[0, "settle"] == 97.14
        assert bool(out.loc[0, "settle_final"])
        assert out.loc[0, "settle_available_at"] == _ts("2026-09-14 23:02")

    def test_preliminary_kept_when_no_final(self):
        out = normalize_statistics(
            _stats(
                [_stat("2026-09-25 18:30", 2, "2026-09-25", 3, price=92.41, flags=2)]
            )
        )
        assert out.loc[0, "settle"] == 92.41
        assert not bool(out.loc[0, "settle_final"])

    def test_oi_published_next_day_keeps_session_and_receipt_time(self):
        rows = [
            _stat("2026-09-11 18:30", 2, "2026-09-11", 3, price=96.0, flags=3),
            _stat(
                "2026-09-14 14:06", 2, "2026-09-11", 9, qty=259949
            ),  # Friday OI lands Monday
            _stat("2026-09-14 14:06", 2, "2026-09-11", 6, qty=250434),
        ]
        out = normalize_statistics(_stats(rows))
        assert len(out) == 1
        assert out.loc[0, "session_date"] == pd.Timestamp("2026-09-11")
        assert out.loc[0, "open_interest"] == 259949
        assert out.loc[0, "cleared_volume"] == 250434
        assert out.loc[0, "open_interest_available_at"] == _ts("2026-09-14 14:06")

    def test_lone_delete_yields_no_value(self):
        rows = [
            _stat(
                "2026-09-14 18:30", 2, "2026-09-14", 3, price=97.0, flags=3, action=2
            ),
        ]
        assert normalize_statistics(_stats(rows)).empty


class TestLegacyFeed:
    """Pre-2015-11 (FIX/FAST) semantics, from real 2013 GLBX records."""

    def _legacy(self, iid_dtype="int64"):
        nat = pd.NaT
        rows = [
            # Friday 2013-03-01: trading-tick (4) and clearing-tick (0) settles, same timestamp
            _stat("2013-03-01 21:24:03", 7, "2013-03-01", 3, price=1504.25, flags=4),
            _stat("2013-03-01 21:24:03", 7, "2013-03-01", 3, price=1504.20, flags=0),
            # later stand-alone flags-0 record rounded to the trading tick (ESM0 2010 pattern)
            _stat("2013-03-02 00:32:02", 7, "2013-03-01", 3, price=1504.25, flags=0),
            # Monday-morning OI / volume without ts_ref -> belongs to Friday
            _stat("2013-03-04 07:10:54", 7, "2013-03-01", 9, qty=176527),
            _stat("2013-03-04 14:32:21", 7, "2013-03-01", 9, qty=175175),
            _stat("2013-03-04 14:32:21", 7, "2013-03-01", 6, qty=219961),
        ]
        df = _stats(rows)
        df.loc[df["stat_type"].isin([6, 9]), "ts_ref"] = nat
        df["instrument_id"] = df["instrument_id"].astype(iid_dtype)
        return df

    def test_legacy_settle_uses_clearing_tick_and_unknown_finality(self):
        daily, anom = normalize_statistics_with_anomalies(self._legacy())
        row = daily.set_index("session_date").loc[pd.Timestamp("2013-03-01")]
        assert row["settle"] == 1504.20
        assert bool(row["settle_legacy"]) and not bool(row["settle_theoretical"])
        assert pd.isna(row["settle_final"])
        assert "theoretical_only" not in set(anom["kind"])

    def test_oi_without_ts_ref_maps_to_previous_settle_session(self):
        daily, anom = normalize_statistics_with_anomalies(
            self._legacy(iid_dtype="uint32")
        )
        row = daily.set_index("session_date").loc[pd.Timestamp("2013-03-01")]
        assert row["open_interest"] == 175175 and row["cleared_volume"] == 219961
        assert (anom["kind"] == "inferred_session").sum() == 3
        assert "missing_ts_ref" not in set(anom["kind"])

    def test_mdp3_prefers_clearing_tick_and_no_cross_tick_conflict(self):
        rows = [
            _stat("2020-03-02 21:30", 7, "2020-03-02", 3, price=3065.00, flags=7),
            _stat("2020-03-02 21:30", 7, "2020-03-02", 3, price=3065.10, flags=3),
        ]
        daily, anom = normalize_statistics_with_anomalies(_stats(rows))
        assert daily.loc[0, "settle"] == 3065.10 and not bool(
            daily.loc[0, "settle_conflict"]
        )
        assert anom.empty


class TestRecordHygiene:
    """SOP P0: every excluded / modified record shows up in the anomaly log."""

    def test_same_morning_carry_is_excluded_not_a_conflict(self):
        """Real pattern (CLH7 2016-12-05): Friday's 53.52 re-sent as a 'final actual' for Monday."""
        rows = [
            _stat(
                "2016-12-05 04:42", 2, "2016-12-05", 3, price=53.52, flags=3
            ),  # Sun 23:42 ET
            _stat(
                "2016-12-05 15:07", 2, "2016-12-05", 3, price=53.52, flags=3
            ),  # Mon 10:07 ET
            _stat("2016-12-05 22:42", 2, "2016-12-05", 3, price=53.76, flags=2),
            _stat("2016-12-06 00:05", 2, "2016-12-05", 3, price=53.76, flags=3),
        ]
        daily, anom = normalize_statistics_with_anomalies(_stats(rows))
        assert daily.loc[0, "settle"] == 53.76 and not bool(
            daily.loc[0, "settle_conflict"]
        )
        assert anom["kind"].tolist() == ["prior_settle_carry", "prior_settle_carry"]

    def test_expiry_morning_final_settlement_is_kept(self):
        """Real pattern (ESU9 2019-09-20): SOQ final settlement 3013.61 at 09:49 ET, nothing after."""
        rows = [
            _stat("2019-09-19 21:30", 2, "2019-09-19", 3, price=3007.50, flags=3),
            _stat("2019-09-20 13:49", 2, "2019-09-20", 3, price=3013.61, flags=3),
        ]
        daily, anom = normalize_statistics_with_anomalies(_stats(rows))
        assert (
            daily.set_index("session_date").loc[pd.Timestamp("2019-09-20"), "settle"]
            == 3013.61
        )
        assert anom.empty

    def test_late_volume_for_earlier_session_is_kept(self):
        """Real pattern (E1D, Juneteenth 2026): 06-18 volume re-published 06-22 after 06-19's."""
        rows = [
            _stat("2026-06-19 21:00", 2, "2026-06-18", 3, price=50.0, flags=3),
            _stat("2026-06-19 22:00", 2, "2026-06-18", 6, qty=600),
            _stat("2026-06-21 17:30", 2, "2026-06-19", 6, qty=0),
            _stat("2026-06-22 18:07", 2, "2026-06-18", 6, qty=651),
        ]
        daily, anom = normalize_statistics_with_anomalies(_stats(rows))
        vol = daily.set_index("session_date")["cleared_volume"]
        assert vol[pd.Timestamp("2026-06-18")] == 651
        assert anom["kind"].tolist() == ["late_revision"]

    def test_late_settle_agreeing_with_final_is_kept(self):
        rows = [
            _stat("2026-09-11 23:00", 2, "2026-09-11", 3, price=96.0, flags=3),
            _stat("2026-09-14 18:30", 2, "2026-09-14", 3, price=97.0, flags=2),
            _stat(
                "2026-09-14 19:00", 2, "2026-09-11", 3, price=96.0, flags=3
            ),  # same value re-sent
        ]
        daily, anom = normalize_statistics_with_anomalies(_stats(rows))
        assert (
            daily.set_index("session_date").loc[pd.Timestamp("2026-09-11"), "settle"]
            == 96.0
        )
        assert anom["kind"].tolist() == ["late_revision"]

    def test_ts_ref_regression_excluded_and_logged(self):
        rows = [
            _stat("2026-09-11 23:00", 2, "2026-09-11", 3, price=96.0, flags=3),
            _stat("2026-09-14 18:30", 2, "2026-09-14", 3, price=97.0, flags=2),
            # final for 09-14 mislabelled as 09-11 (the CLK0 2020-04-20 pattern)
            _stat("2026-09-14 21:43", 2, "2026-09-11", 3, price=97.0, flags=3),
        ]
        daily, anom = normalize_statistics_with_anomalies(_stats(rows))
        by_day = daily.set_index("session_date")["settle"]
        assert by_day[pd.Timestamp("2026-09-11")] == 96.0  # not overwritten
        assert by_day[pd.Timestamp("2026-09-14")] == 97.0
        assert anom["kind"].tolist() == ["ts_ref_regression"]

    def test_weekend_final_for_friday_is_not_a_regression(self):
        rows = [
            _stat("2026-09-11 18:30", 2, "2026-09-11", 3, price=96.0, flags=2),
            _stat("2026-09-13 16:23", 2, "2026-09-11", 3, price=96.0, flags=3),
            _stat("2026-09-14 18:30", 2, "2026-09-14", 3, price=97.0, flags=2),
        ]
        daily, anom = normalize_statistics_with_anomalies(_stats(rows))
        assert anom.empty
        assert bool(
            daily.set_index("session_date").loc[
                pd.Timestamp("2026-09-11"), "settle_final"
            ]
        )

    def test_delete_retracts_earlier_value_but_keeps_later_add(self):
        rows = [
            _stat("2026-09-15 14:00", 2, "2026-09-14", 9, qty=100),
            _stat("2026-09-15 14:05", 2, "2026-09-14", 9, qty=100, action=2),
            _stat("2026-09-15 14:10", 2, "2026-09-14", 9, qty=120),
            _stat("2026-09-15 14:00", 3, "2026-09-14", 9, qty=50),
            _stat("2026-09-15 14:05", 3, "2026-09-14", 9, qty=50, action=2),
        ]
        daily, anom = normalize_statistics_with_anomalies(_stats(rows))
        oi = daily.set_index("instrument_id")["open_interest"]
        assert oi[2] == 120
        assert 3 not in oi.index or pd.isna(oi.get(3))
        assert (anom["kind"] == "delete_applied").sum() == 2

    def test_conflicting_finals_flagged(self):
        rows = [
            _stat("2026-09-14 23:00", 2, "2026-09-14", 3, price=97.00, flags=3),
            _stat("2026-09-15 01:00", 2, "2026-09-14", 3, price=97.25, flags=3),
        ]
        daily, anom = normalize_statistics_with_anomalies(_stats(rows))
        assert bool(daily.loc[0, "settle_conflict"])
        assert daily.loc[0, "settle"] == 97.25  # correction kept, but flagged
        assert (anom["kind"] == "final_conflict").sum() == 2

    def test_conflict_resolved_by_preliminary_when_bogus_final_comes_last(self):
        """Real pattern (ES options 2024-02-01): 25.75 final at 19:03 ET, bogus 0.02 'final' next morning."""
        rows = [
            _stat("2024-02-01 21:05", 2, "2024-02-01", 3, price=25.75, flags=2),
            _stat("2024-02-02 00:03", 2, "2024-02-01", 3, price=25.75, flags=3),
            _stat("2024-02-02 13:47", 2, "2024-02-01", 3, price=0.02, flags=3),
        ]
        daily, anom = normalize_statistics_with_anomalies(_stats(rows))
        assert daily.loc[0, "settle"] == 25.75 and not bool(
            daily.loc[0, "settle_conflict"]
        )
        assert anom["kind"].tolist() == ["final_conflict_resolved"]

    def test_conflict_resolved_by_preliminary_when_bogus_final_comes_first(self):
        """Real pattern (ES options 2016-08-22): bogus 0.05 final at 19:19 ET, real 261.00 re-sent 23:35 ET."""
        rows = [
            _stat("2016-08-22 21:41", 2, "2016-08-22", 3, price=261.00, flags=2),
            _stat("2016-08-22 23:19", 2, "2016-08-22", 3, price=0.05, flags=3),
            _stat("2016-08-23 03:35", 2, "2016-08-22", 3, price=261.00, flags=3),
        ]
        daily, anom = normalize_statistics_with_anomalies(_stats(rows))
        assert daily.loc[0, "settle"] == 261.00 and not bool(
            daily.loc[0, "settle_conflict"]
        )
        assert anom["kind"].tolist() == ["final_conflict_resolved"]

    def test_identical_repeated_finals_are_not_a_conflict(self):
        rows = [
            _stat("2026-09-13 16:23", 2, "2026-09-11", 3, price=96.0, flags=3),
            _stat("2026-09-13 18:05", 2, "2026-09-11", 3, price=96.0, flags=3),
        ]
        daily, anom = normalize_statistics_with_anomalies(_stats(rows))
        assert not bool(daily.loc[0, "settle_conflict"]) and anom.empty

    def test_sentinel_quantity_becomes_nan(self):
        rows = [
            _stat("2026-09-14 23:00", 2, "2026-09-14", 3, price=97.0, flags=3),
            _stat("2026-09-15 14:00", 2, "2026-09-14", 9, qty=np.iinfo(np.int64).max),
        ]
        daily, anom = normalize_statistics_with_anomalies(_stats(rows))
        assert pd.isna(daily.loc[0, "open_interest"])
        assert anom["kind"].tolist() == ["sentinel"]


class TestBuildChain:
    def _session(self, day, prices):
        return [
            _stat(f"{day} 23:00", iid, day, 3, price=p, flags=3)
            for iid, p in prices.items()
        ]

    def test_columns_and_ranking_by_expiration(self):
        stats = _stats(self._session("2026-09-18", {3: 92.05, 1: 100.30, 2: 96.08}))
        ch = build_chain(stats, DEFS)
        assert list(ch.columns) == list(CHAIN_COLUMNS)
        assert ch["raw_symbol"].tolist() == ["CLV6", "CLX6", "CLZ6"]
        assert ch["rank"].tolist() == [0, 1, 2]

    def test_roll_expired_contract_drops_out(self):
        stats = _stats(self._session("2026-09-23", {1: 94.0, 2: 92.16, 3: 89.51}))
        ch = build_chain(stats, DEFS)
        # CLV6 expired 2026-09-22 → CLX6 becomes rank 0
        assert ch.set_index("rank")["raw_symbol"].to_dict() == {0: "CLX6", 1: "CLZ6"}

    def test_expiry_day_contract_still_ranked(self):
        stats = _stats(self._session("2026-09-22", {1: 94.59, 2: 90.52}))
        ch = build_chain(stats, DEFS)
        assert ch.loc[ch["rank"] == 0, "raw_symbol"].item() == "CLV6"

    def test_trim_to_depth(self):
        stats = _stats(self._session("2026-09-18", {1: 100.3, 2: 96.08, 3: 92.05}))
        ch = build_chain(stats, DEFS, roots={"CL": 2})
        assert ch["rank"].max() == 1 and len(ch) == 2

    def test_holiday_oi_only_rows_dropped(self):
        rows = [
            _stat("2026-09-08 14:49", 1, "2026-09-07", 9, qty=231068)
        ]  # Labor Day: OI, no settle
        assert build_chain(_stats(rows), DEFS).empty

    def test_spreads_excluded(self):
        stats = _stats(self._session("2026-09-18", {1: 100.3, 99: 4.2}))
        ch = build_chain(stats, DEFS)
        assert 99 not in ch["instrument_id"].tolist()

    def test_empty_inputs(self):
        empty = pd.DataFrame()
        assert build_chain(empty, DEFS).columns.tolist() == list(CHAIN_COLUMNS)

    def test_missing_contract_stays_nan_instead_of_shifting_ranks(self):
        # CLX6 (rank 1) has no settle this session: CLZ6 must stay rank 2.
        stats = _stats(self._session("2026-09-18", {1: 100.30, 3: 92.05}))
        ch = build_chain(stats, DEFS)
        by_rank = ch.set_index("rank")
        assert by_rank.loc[1, "raw_symbol"] == "CLX6" and pd.isna(
            by_rank.loc[1, "settle"]
        )
        assert (
            by_rank.loc[2, "raw_symbol"] == "CLZ6" and by_rank.loc[2, "settle"] == 92.05
        )

    def test_revised_expiration_is_one_identity(self):
        """Real pattern (GCX1, 2021): expiration re-published 18:30 → 17:30 UTC."""
        defs = pd.DataFrame(
            {
                "ts_recv": [_ts("2021-11-19"), _ts("2021-11-26")],
                "instrument_id": [1612, 1612],
                "instrument_class": ["F", "F"],
                "asset": ["GC", "GC"],
                "raw_symbol": ["GCX1", "GCX1"],
                "expiration": [_ts("2021-11-26 18:30"), _ts("2021-11-26 17:30")],
                "activation": [_ts("2021-08-30 21:30"), _ts("2021-08-30 21:30")],
            }
        ).set_index("ts_recv")
        stats = _stats(self._session("2021-11-22", {1612: 1805.3}))
        ch, anom = build_chain_with_anomalies(stats, defs)
        assert ch["settle"].tolist() == [1805.3]
        assert ch["expiration"].iloc[0] == _ts(
            "2021-11-26 17:30"
        )  # latest definition wins
        assert "identity_ambiguous" not in set(anom["kind"])

    def test_not_yet_listed_contract_not_ranked(self):
        defs = _defs(
            [
                (1, "F", "CL", "CLV6", "2026-09-22 18:30"),
                (2, "F", "CL", "CLX6", "2026-10-20 18:30"),
            ]
        )
        defs["activation"] = [_ts("2020-01-01"), _ts("2026-09-20")]
        stats = _stats(self._session("2026-09-18", {1: 100.30}))
        ch = build_chain(stats, defs)
        assert ch["raw_symbol"].tolist() == ["CLV6"]


FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "databento"


class TestGoldenCL202004:
    """Known answers from real GLBX.MDP3 records (SOP L6). CLK0 = May-2020 WTI."""

    @pytest.fixture(scope="class")
    def result(self):
        st = pd.read_csv(
            FIXTURES / "cl_2020_04_statistics.csv", parse_dates=["ts_recv", "ts_ref"]
        ).set_index("ts_recv")
        d = pd.read_csv(
            FIXTURES / "cl_2020_04_definition.csv",
            parse_dates=["ts_recv", "expiration", "activation"],
        ).set_index("ts_recv")
        return build_chain_with_anomalies(st, d, {"CL": 3})

    @pytest.mark.parametrize(
        "symbol,day,settle",
        [
            ("CLK0", "2020-04-16", 19.87),
            ("CLK0", "2020-04-17", 18.27),
            ("CLK0", "2020-04-20", -37.63),
            ("CLK0", "2020-04-21", 10.01),
            ("CLM0", "2020-04-17", 25.03),
            ("CLM0", "2020-04-20", 20.43),
            ("CLM0", "2020-04-21", 11.57),
            ("CLM0", "2020-04-22", 13.78),
        ],
    )
    def test_settles(self, result, symbol, day, settle):
        ch, _ = result
        row = ch[(ch.raw_symbol == symbol) & (ch.session_date == pd.Timestamp(day))]
        assert len(row) == 1
        assert row["settle"].item() == pytest.approx(settle)

    def test_mislabelled_final_is_the_only_anomaly(self, result):
        _, anom = result
        assert anom["kind"].tolist() == ["ts_ref_regression"]
        assert anom["price"].item() == pytest.approx(-37.63)
        assert anom["session_date"].item() == pd.Timestamp("2020-04-17")

    def test_roll_after_expiry(self, result):
        ch, _ = result
        rank0 = ch[ch["rank"] == 0].set_index("session_date")["raw_symbol"]
        assert rank0[pd.Timestamp("2020-04-21")] == "CLK0"
        assert rank0[pd.Timestamp("2020-04-22")] == "CLM0"


class _FakeStore:
    def __init__(self, df):
        self._df = df

    def to_df(self):
        return self._df


class _FakeTimeseries:
    def __init__(self, frames):
        self.frames = frames
        self.calls = []

    def get_range(self, **kw):
        self.calls.append(kw)
        return _FakeStore(self.frames[kw["schema"]])


class _FakeClient:
    def __init__(self, frames):
        self.timeseries = _FakeTimeseries(frames)


def test_fetch_chain_uses_continuous_symbology_and_padding():
    stats = _stats(
        [_stat("2026-09-18 23:00", 1, "2026-09-18", 3, price=100.3, flags=3)]
    )
    client = _FakeClient({"statistics": stats, "definition": DEFS})
    con = DatabentoFuturesConnector(client=client)
    ch = con.fetch_chain("2026-09-18", "2026-09-19", roots={"CL": 1})
    assert len(ch) == 1
    call = client.timeseries.calls[0]
    assert call["dataset"] == "GLBX.MDP3" and call["stype_in"] == "continuous"
    assert call["symbols"] == ["CL.c.0", "CL.c.1"]


def test_config_requires_key(monkeypatch):
    from alpha_research.quant_data.connectors import databento_futures as mod

    monkeypatch.delenv("DATABENTO_API_KEY", raising=False)
    monkeypatch.setitem(
        sys.modules, "dotenv", None
    )  # force the no-dotenv path; repo .env is not read
    with pytest.raises(ValueError):
        mod.DatabentoConfig.from_env()


def test_weekend_trade_date_is_excluded():
    """Real pattern (CL 2014-02-23, a Sunday): Friday's settles re-sent with a Sunday ts_ref,
    plus a spurious CLJ4 102.21 (Friday settled 102.20)."""
    daily, anom = normalize_statistics_with_anomalies(
        _stats(
            [
                _stat("2014-02-21 19:30", 1, "2014-02-21", 3, 102.20, flags=3),
                _stat("2014-02-23 19:00", 1, "2014-02-23", 3, 102.21, flags=3),
            ]
        )
    )
    assert daily["session_date"].tolist() == [pd.Timestamp("2014-02-21")]
    assert anom["kind"].tolist() == ["weekend_session"]
