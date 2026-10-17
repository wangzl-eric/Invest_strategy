"""Contract specs (WP-1.3a): YAML validation, expiry rules, contract naming."""

from pathlib import Path

import pandas as pd
import pytest

from alpha_research.quant_data.futures import spec as fspec

LAKE_ROOTS = {
    "CL",
    "NG",
    "GC",
    "SI",
    "HG",
    "ZC",
    "ZS",
    "ZW",
    "ES",
    "NQ",
    "RTY",
    "SDA",
    "ZN",
    "ZQ",
    "SR3",
}


@pytest.mark.unit
class TestSpecFile:
    def test_lake_roots_and_micros(self):
        specs = fspec.load_specs()
        assert set(fspec.lake_roots()) == LAKE_ROOTS
        micros = {r for r, s in specs.items() if s.micro_of}
        assert {"MES", "MNQ", "M2K", "MCL", "MGC"} <= micros
        assert all(
            specs[s.micro_of].in_lake and not s.in_lake for s in map(specs.get, micros)
        )

    def test_economics(self):
        es, zq, zc = (fspec.get_spec(r) for r in ("ES", "ZQ", "ZC"))
        assert (es.multiplier, es.tick_size, es.tick_value) == (50, 0.25, 12.5)
        assert zq.multiplier * zq.tick_size == pytest.approx(10.4175)
        assert zc.price_unit == "USc/bu" and zc.multiplier == 50

    def test_active_months_exclude_serials(self):
        assert not fspec.get_spec("GC").is_active("H")  # FUT-KI-4
        assert not fspec.get_spec("SR3").is_active("K")
        assert fspec.get_spec("SI").active_months == "HKNUZ"

    def test_bad_tick_value_is_rejected(self, tmp_path: Path):
        text = fspec.CONTRACTS_YAML.read_text().replace(
            "tick_value: 12.5", "tick_value: 12.0", 1
        )
        bad = tmp_path / "contracts.yaml"
        bad.write_text(text)
        with pytest.raises(ValueError, match="tick_value"):
            fspec.load_specs(bad)

    def test_unknown_root(self):
        with pytest.raises(KeyError, match="contracts.yaml"):
            fspec.get_spec("XX")


# Expiries observed in the lake (``expiration``, exchange-local date).
GOLDEN_EXPIRIES = [
    ("ES", 2024, 3, "2024-03-15"),
    ("NQ", 2027, 3, "2027-03-19"),
    ("SDA", 2028, 12, "2028-12-15"),
    ("CL", 2026, 11, "2026-10-20"),
    ("CL", 2024, 6, "2024-05-21"),
    ("NG", 2027, 3, "2027-02-24"),
    ("GC", 2026, 12, "2026-12-29"),
    ("GC", 2024, 6, "2024-06-26"),
    ("HG", 2026, 11, "2026-11-25"),
    ("SI", 2026, 9, "2026-09-28"),
    ("ZC", 2027, 3, "2027-03-12"),
    ("ZS", 2027, 1, "2027-01-14"),
    ("ZW", 2027, 7, "2027-07-14"),
    ("ZN", 2026, 12, "2026-12-21"),
    ("ZQ", 2027, 8, "2027-08-31"),
    ("SR3", 2027, 9, "2027-12-14"),
    ("SR3", 2024, 3, "2024-06-18"),
]


@pytest.mark.unit
@pytest.mark.parametrize("root,year,month,expected", GOLDEN_EXPIRIES)
def test_last_trade_rules_match_lake_expiries(root, year, month, expected):
    assert fspec.get_spec(root).last_trade_date(year, month) == pd.Timestamp(expected)


@pytest.mark.unit
class TestRollDeadline:
    def test_physical_anchors_on_first_notice(self):
        # GCJ4: first notice = last business day of March 2024 (Good Friday 03-29 closed).
        gc = fspec.get_spec("GC")
        assert gc.first_notice_date(2024, 4) == pd.Timestamp("2024-03-28")
        assert gc.roll_deadline(2024, 4) == pd.Timestamp("2024-03-26")

    def test_cash_settled_anchors_on_last_trade_override(self):
        es = fspec.get_spec("ES")
        assert es.roll_deadline(2024, 3) == pd.Timestamp("2024-03-13")
        assert es.roll_deadline(
            2024, 3, last_trade=pd.Timestamp("2024-03-14")
        ) == pd.Timestamp("2024-03-12")


@pytest.mark.unit
@pytest.mark.parametrize(
    "symbol,expiration,label",
    [
        ("ESH7", "2017-03-17", "ESH2017"),
        ("ESH7", "2027-03-19", "ESH2027"),  # the same exchange symbol a decade later
        ("CLF7", "2026-12-18", "CLF2027"),  # expires the month before
        ("SR3Z6", "2027-03-16", "SR3Z2026"),  # expires a quarter after
        ("NGF27", "2026-12-29", "NGF2027"),
    ],
)
def test_contract_id_resolves_recycled_symbols(symbol, expiration, label):
    assert fspec.contract_id(symbol, pd.Timestamp(expiration, tz="UTC")) == label


@pytest.mark.unit
def test_parse_symbol_rejects_spreads():
    with pytest.raises(ValueError):
        fspec.parse_symbol("ESH4-ESM4")
