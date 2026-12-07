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
#: the 2026-12 extension (G56): its own chain, ``databento/futures_chain/cme_ext/1d``
EXT_ROOTS = {
    "HO", "RB", "BZ", "PL", "PA", "KE", "ZM", "ZL", "ZO", "ZR", "LE", "HE", "GF",
    "6S", "6N", "ZT", "ZF", "ZB", "UB", "TN", "YM", "EMD", "NKD",
}  # fmt: skip
#: currencies with serial months: the deeper chain ``databento/futures_chain/cme_fx/1d`` (FUT-KI-7)
FX_ROOTS = {"6E", "6J", "6B", "6A", "6C", "6M"}


@pytest.mark.unit
class TestSpecFile:
    def test_lake_roots_and_micros(self):
        specs = fspec.load_specs()
        assert set(fspec.lake_roots("cme")) == LAKE_ROOTS
        assert set(fspec.lake_roots("cme_ext")) == EXT_ROOTS
        assert set(fspec.lake_roots("cme_fx")) == FX_ROOTS
        assert set(fspec.lake_roots()) == LAKE_ROOTS | EXT_ROOTS | FX_ROOTS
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

    def test_each_root_names_its_chain(self):
        assert fspec.get_spec("CL").chain_dataset == "databento/futures_chain/cme/1d"
        assert fspec.get_spec("MES").lake_universe == "cme"  # spec-only micro, default
        for roots, universe in ((EXT_ROOTS, "cme_ext"), (FX_ROOTS, "cme_fx")):
            for root in roots:
                spec = fspec.get_spec(root)
                assert spec.in_lake and spec.lake_universe == universe, root
                assert spec.chain_dataset == f"databento/futures_chain/{universe}/1d"

    def test_extension_economics(self):
        e6, zt, le = (fspec.get_spec(r) for r in ("6E", "ZT", "LE"))
        assert (e6.multiplier, e6.tick_value) == (125000, 6.25)
        assert zt.tick_value == pytest.approx(7.8125)
        assert le.asset_class == "livestock" and le.price_unit == "USc/lb"
        pa, tn = fspec.get_spec("PA"), fspec.get_spec("TN")
        assert (pa.tick_size, pa.tick_value) == (
            0.5,
            50.0,
        )  # Databento definition, 2025
        assert tn.data_start == pd.Timestamp(
            "2016-01-11"
        )  # earlier TN rows: another product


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
    # the 2026-12 extension (rules added for it: nth_weekday, nth_bday, last_weekday)
    ("6E", 2025, 3, "2025-03-17"),  # two business days before the third Wednesday
    ("6C", 2025, 3, "2025-03-18"),  # one business day before it
    ("NKD", 2025, 3, "2025-03-13"),  # business day before the second Friday
    ("HE", 2025, 2, "2025-02-14"),  # tenth business day
    ("BZ", 2025, 3, "2025-01-31"),  # last business day, two months before
    ("ZT", 2025, 3, "2025-03-31"),  # last business day
    ("ZB", 2025, 3, "2025-03-20"),  # seventh business day before the last
    # exceptions seen in the cme_ext lake expiries (all 3,398 expired contracts match)
    (
        "6E",
        2025,
        10,
        "2025-10-10",
    ),  # Columbus Day is a bank holiday: Friday, not Monday
    (
        "6M",
        2021,
        1,
        "2021-01-15",
    ),  # two bank days before the third Wednesday (MLK Monday)
    ("6M", 2023, 6, "2023-06-16"),  # Juneteenth Monday
    ("BZ", 2016, 1, "2015-12-16"),  # old ICE rule: day before the 15th day prior
    (
        "BZ",
        2016,
        2,
        "2016-01-14",
    ),  # 15th day prior is a Sunday: roll back, then one more
    ("BZ", 2017, 2, "2016-12-29"),  # business day before New Year's Day moves back one
    ("BZ", 2020, 10, "2020-08-28"),  # London summer bank holiday on 31 August
    ("GF", 2023, 11, "2023-11-16"),  # November: the Thursday before Thanksgiving
    ("GF", 2024, 5, "2024-05-23"),  # Memorial Day in the four days before: a week early
    ("GF", 2025, 4, "2025-04-17"),  # Good Friday in the four days before
    ("GF", 2025, 3, "2025-03-27"),  # plain last Thursday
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
@pytest.mark.parametrize(
    "symbol,parsed",
    [
        ("6EH5", ("6E", "H", "5")),  # a root may start with a digit
        ("6MH5", ("6M", "H", "5")),  # the root's own letter is a month code
        ("TNH6", ("TN", "H", "6")),
        ("GFF5", ("GF", "F", "5")),
        ("EMDH5", ("EMD", "H", "5")),
        ("SR3U7", ("SR3", "U", "7")),
    ],
)
def test_parse_symbol_extension_roots(symbol, parsed):
    assert fspec.parse_symbol(symbol) == parsed


@pytest.mark.unit
def test_parse_symbol_rejects_spreads():
    with pytest.raises(ValueError):
        fspec.parse_symbol("ESH4-ESM4")
