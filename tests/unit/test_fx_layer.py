"""A3 currency layer: FX table, Flex conversion-rate import, TWS base values, USD view.

Synthetic accounts, rates and amounts only (the repo is public).
"""
from datetime import date, datetime
from types import SimpleNamespace

import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from core.fx import FxTable, account_base_currency, upsert_fx_rates
from core.ibkr_client import pick_base_account_values
from core.models import Base, CashTransaction, FxRate, PnLHistory
from core.returns import daily_twr, load_nav_and_flows

pytestmark = pytest.mark.unit

ACCT = "U0000000"
ROWS = [  # 1 USD = rate HKD; 1 EUR = rate HKD
    (datetime(2026, 1, 8), "USD", "HKD", 7.80),
    (datetime(2026, 1, 9), "USD", "HKD", 7.75),
    (datetime(2026, 1, 9), "EUR", "HKD", 8.50),
]


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()


class TestFxTable:
    fx = FxTable(ROWS)

    def test_direct_inverse_cross_identity(self):
        assert self.fx.rate("USD", "HKD", date(2026, 1, 9)) == 7.75
        assert self.fx.rate("HKD", "USD", date(2026, 1, 9)) == pytest.approx(1 / 7.75)
        assert self.fx.rate("EUR", "USD", date(2026, 1, 9)) == pytest.approx(
            8.50 / 7.75
        )
        assert self.fx.rate("HKD", "HKD", date(2026, 1, 9)) == 1.0

    def test_as_of_uses_latest_rate_on_or_before(self):
        assert self.fx.rate("USD", "HKD", datetime(2026, 1, 8, 15, 0)) == 7.80
        assert self.fx.rate("USD", "HKD", date(2026, 1, 11)) == 7.75  # Sunday

    def test_before_first_rate_uses_earliest(self):
        assert self.fx.rate("USD", "HKD", date(2025, 12, 1)) == 7.80

    def test_unknown_currency_has_no_rate(self):
        assert self.fx.rate("JPY", "HKD", date(2026, 1, 9)) is None
        assert self.fx.convert(100, "JPY", "HKD", date(2026, 1, 9)) is None

    def test_convert_series_uses_each_dates_rate(self):
        s = pd.Series(
            [780.0, 775.0], index=pd.to_datetime(["2026-01-08", "2026-01-09"])
        )
        assert self.fx.convert_series(s, "HKD", "USD").tolist() == pytest.approx(
            [100.0, 100.0]
        )


def test_upsert_is_idempotent_and_keeps_stored_rates(db):
    assert upsert_fx_rates(db, ROWS) == 3
    changed = [(datetime(2026, 1, 9), "USD", "HKD", 9.99), *ROWS]
    assert upsert_fx_rates(db, changed) == 0
    stored = db.query(FxRate).filter_by(from_currency="USD", date=datetime(2026, 1, 9))
    assert stored.one().rate == 7.75


def test_flex_parser_reads_every_conversion_rate():
    from core.flex_query_client import FlexQueryClient

    xml = f"""<FlexQueryResponse queryName="Synthetic" type="AF"><FlexStatements count="1">
<FlexStatement accountId="{ACCT}" fromDate="20260108" toDate="20260109" period="Custom" whenGenerated="20260110;080000">
<ConversionRates>
<ConversionRate reportDate="20260108" fromCurrency="USD" toCurrency="HKD" rate="7.8" />
<ConversionRate reportDate="20260109" fromCurrency="USD" toCurrency="HKD" rate="7.75" />
<ConversionRate reportDate="20260109" fromCurrency="XAU" toCurrency="HKD" rate="-1" />
</ConversionRates>
</FlexStatement></FlexStatements></FlexQueryResponse>"""
    result = FlexQueryClient(token="").parse_statement(xml)
    assert sorted((d.day, s, r) for d, s, _, r in result.conversion_rates) == [
        (8, "USD", 7.8),
        (9, "USD", 7.75),
    ]


class TestTwsBaseValues:
    @staticmethod
    def _av(tag, value, currency):
        return SimpleNamespace(tag=tag, value=value, currency=currency)

    def test_prefers_base_rows_over_per_currency_rows(self):
        rows = [
            self._av("NetLiquidation", "1000", "HKD"),
            self._av("TotalCashValue", "10", "USD"),
            self._av("TotalCashValue", "120", "BASE"),
            self._av("TotalCashValue", "42", "HKD"),
            self._av("BuyingPower", "4000", "HKD"),
        ]
        out = pick_base_account_values(rows)
        assert out == {
            "NetLiquidation": 1000.0,
            "TotalCashValue": 120.0,
            "BuyingPower": 4000.0,
            "Currency": "HKD",
        }

    def test_falls_back_to_base_currency_row_then_skips_ambiguous(self):
        rows = [
            self._av("NetLiquidation", "1000", "HKD"),
            self._av("TotalCashValue", "10", "USD"),
            self._av("TotalCashValue", "42", "HKD"),
            self._av("AvailableFunds", "5", "USD"),
            self._av("AvailableFunds", "6", "EUR"),
        ]
        out = pick_base_account_values(rows)
        assert out["TotalCashValue"] == 42.0
        assert "AvailableFunds" not in out


def _account(db):
    for day, nav in ((8, 780.0), (9, 1555.0)):
        db.add(
            PnLHistory(
                account_id=ACCT, date=datetime(2026, 1, day), net_liquidation=nav
            )
        )
    db.add(
        CashTransaction(
            account_id=ACCT,
            transaction_id="1",
            date_time=datetime(2026, 1, 9),
            report_date=datetime(2026, 1, 9),
            type="Deposits/Withdrawals",
            is_external_flow=True,
            currency="HKD",
            amount=775.0,
            fx_rate_to_base=1.0,
            amount_in_base=775.0,
            base_currency="HKD",
        )
    )
    upsert_fx_rates(db, ROWS)
    db.commit()


def test_usd_view_converts_nav_and_flows_at_their_own_dates(db):
    _account(db)
    assert account_base_currency(db, ACCT) == "HKD"
    nav_usd, flows_usd = load_nav_and_flows(db, ACCT, currency="USD")
    assert nav_usd.tolist() == pytest.approx([100.0, 1555.0 / 7.75])
    assert flows_usd.tolist() == pytest.approx([100.0])
    # HKD view: (1555 - 780 - 775) / 780 = 0; the USD view adds the 7.80 -> 7.75 move
    nav_hkd, flows_hkd = load_nav_and_flows(db, ACCT)
    assert daily_twr(nav_hkd, flows_hkd).tolist() == pytest.approx([0.0])
    usd_r = daily_twr(nav_usd, flows_usd).iloc[0]
    assert usd_r == pytest.approx((1555.0 / 7.75 - 100.0 - 100.0) / 100.0)
    assert usd_r == pytest.approx(7.80 / 7.75 - 1.0)


def test_money_formatting_always_names_the_currency():
    from dashboard.frontend.components.money import currency_symbol, fmt_money

    assert fmt_money(1234567.891, "HKD") == "HK$ 1,234,567.89"
    assert fmt_money(-12, "USD") == "-US$ 12.00"
    assert fmt_money(5, "USD", signed=True) == "+US$ 5.00"
    assert fmt_money(3, "EUR", decimals=0) == "EUR 3"
    assert fmt_money(None, "HKD") == "N/A"
    assert fmt_money(float("nan"), "HKD") == "N/A"
    assert currency_symbol("usd") == "US$"
