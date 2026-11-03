"""Strategy sub-books (dashboard plan B3): books + unassigned = account.

All data here is synthetic (fake account, invented numbers) — the repo is public.
"""
from datetime import date, datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.database import get_db
from core.models import PnLHistory, Position, PositionSnapshot, Trade
from core.strategy_books import (
    UNASSIGNED,
    books_summary,
    signed_quantity,
    strategy_books,
)
from dashboard.backend.api.execution_routes import router
from dashboard.frontend.components.strategy_monitor import build_sub_books_section

pytestmark = pytest.mark.unit

ACCT = "U0000000"
_ids = iter(range(1, 10_000))


def _trade(db, day, symbol, side, shares, strategy=None, sec_type="STK", account=ACCT):
    db.add(
        Trade(
            account_id=account,
            exec_id=f"e{next(_ids)}",
            exec_time=datetime(2026, 1, day, 15, 30),
            symbol=symbol,
            sec_type=sec_type,
            side=side,
            shares=shares,
            price=100.0,
            strategy_id=strategy,
        )
    )
    db.commit()


def _batch(db, day, holdings, source="flex", account=ACCT):
    snapshot_id = f"{source}:{account}:202601{day:02d}"
    db.add(
        PositionSnapshot(
            snapshot_id=snapshot_id,
            account_id=account,
            taken_at=datetime(2026, 1, day),
            source=source,
        )
    )
    for symbol, quantity in holdings.items():
        db.add(
            Position(
                account_id=account,
                timestamp=datetime(2026, 1, day),
                symbol=symbol,
                quantity=quantity,
                snapshot_id=snapshot_id,
            )
        )
    db.commit()


def _assert_books_add_up(days):
    """The plan's done-when: sum of sub-books = account, per symbol per day."""
    for d in days:
        symbols = set(d.account) | set(d.unassigned)
        for held in d.books.values():
            symbols |= set(held)
        for symbol in symbols:
            booked = sum(held.get(symbol, 0.0) for held in d.books.values())
            total = booked + d.unassigned.get(symbol, 0.0)
            assert total == pytest.approx(d.account.get(symbol, 0.0))


class TestSignedQuantity:
    @pytest.mark.parametrize(
        "side,expected",
        [("BUY", 10), ("BOT", 10), ("SELL", -10), ("SLD", -10), ("buy", 10)],
    )
    def test_flex_and_tws_sides(self, side, expected):
        assert signed_quantity(Trade(side=side, shares=10)) == expected

    @pytest.mark.parametrize("side", ["", None, "???"])
    def test_unknown_side_counts_nothing(self, side):
        assert signed_quantity(Trade(side=side, shares=10)) == 0


class TestBooks:
    def test_tagged_trades_explain_the_account(self, test_db):
        _trade(test_db, 5, "SPY", "BUY", 100, "mom_v2")
        _trade(test_db, 5, "SPY", "BUY", 40)  # untagged: discretionary
        _trade(test_db, 6, "SPY", "SELL", 30, "mom_v2")
        _trade(test_db, 6, "QQQ", "SELL", 5, "carry")  # short
        _batch(test_db, 5, {"SPY": 140})
        _batch(test_db, 6, {"SPY": 110, "QQQ": -5})

        days = strategy_books(test_db, ACCT)

        assert [d.day for d in days] == [date(2026, 1, 5), date(2026, 1, 6)]
        assert days[1].books == {
            "carry": {"QQQ": -5},
            "discretionary": {"SPY": 40},
            "mom_v2": {"SPY": 70},
        }
        assert all(not d.unassigned for d in days)
        _assert_books_add_up(days)

    def test_position_before_the_trade_history_is_unassigned(self, test_db):
        _trade(test_db, 6, "SPY", "BUY", 10)
        _batch(test_db, 6, {"SPY": 110, "TLT": 7})  # 100 SPY + 7 TLT predate the DB

        day = strategy_books(test_db, ACCT)[0]

        assert day.unassigned == {"SPY": 100, "TLT": 7}
        _assert_books_add_up([day])

    def test_book_with_no_account_position_is_negative_unassigned(self, test_db):
        _trade(test_db, 5, "SPY", "BUY", 10, "mom_v2")
        _batch(test_db, 5, {})  # empty batch: the account really holds nothing

        day = strategy_books(test_db, ACCT)[0]

        assert day.unassigned == {"SPY": -10}
        _assert_books_add_up([day])

    def test_closed_position_leaves_every_book(self, test_db):
        _trade(test_db, 5, "SPY", "BUY", 0.1, "mom_v2")
        _trade(test_db, 5, "SPY", "BUY", 0.2, "mom_v2")
        _trade(test_db, 6, "SPY", "SELL", 0.3, "mom_v2")  # 0.1 + 0.2 - 0.3 != 0.0
        _batch(test_db, 6, {})

        day = strategy_books(test_db, ACCT)[0]

        assert day.books == {} and day.unassigned == {}

    def test_retagging_moves_quantity_between_books(self, test_db):
        _trade(test_db, 5, "SPY", "BUY", 10)
        _batch(test_db, 5, {"SPY": 10})
        assert strategy_books(test_db, ACCT)[0].books == {"discretionary": {"SPY": 10}}

        test_db.query(Trade).update({"strategy_id": "my_book"})
        test_db.commit()

        day = strategy_books(test_db, ACCT)[0]
        assert day.books == {"my_book": {"SPY": 10}}
        assert not day.unassigned

    def test_fx_conversions_are_not_positions(self, test_db):
        _trade(test_db, 5, "USD.HKD", "BUY", 5000, sec_type="CASH")
        _trade(test_db, 5, "SPY", "BUY", 10)
        _batch(test_db, 5, {"SPY": 10})

        day = strategy_books(test_db, ACCT)[0]

        assert day.books == {"discretionary": {"SPY": 10}}
        assert not day.unassigned

    def test_only_flex_days_of_this_account_count(self, test_db):
        _trade(test_db, 5, "SPY", "BUY", 10)
        _trade(test_db, 5, "AAA", "BUY", 99, account="U0000001")
        _batch(test_db, 5, {"SPY": 10})
        _batch(test_db, 6, {"SPY": 999}, source="tws")  # provisional, not the truth
        _batch(test_db, 7, {"BBB": 1}, account="U0000001")

        days = strategy_books(test_db, ACCT)

        assert [d.day for d in days] == [date(2026, 1, 5)]
        assert days[0].books == {"discretionary": {"SPY": 10}}

    def test_trades_after_the_day_do_not_count(self, test_db):
        _trade(test_db, 5, "SPY", "BUY", 10)
        _trade(test_db, 6, "SPY", "BUY", 5)
        _batch(test_db, 5, {"SPY": 10})
        _batch(test_db, 6, {"SPY": 15})

        days = strategy_books(test_db, ACCT)

        assert [d.books["discretionary"]["SPY"] for d in days] == [10, 15]
        assert all(not d.unassigned for d in days)

    def test_start_keeps_earlier_trades_and_end_cuts_days(self, test_db):
        _trade(test_db, 5, "SPY", "BUY", 10)
        _batch(test_db, 5, {"SPY": 10})
        _batch(test_db, 6, {"SPY": 10})
        _batch(test_db, 7, {"SPY": 10})

        days = strategy_books(
            test_db, ACCT, start=date(2026, 1, 6), end=date(2026, 1, 6)
        )

        assert [d.day for d in days] == [date(2026, 1, 6)]
        assert days[0].books == {"discretionary": {"SPY": 10}}


class TestSummary:
    def test_no_batches(self):
        summary = books_summary([])
        assert summary["as_of"] is None and summary["balanced"] is None

    def test_rows_add_up_and_days_are_counted(self, test_db):
        _trade(test_db, 5, "SPY", "BUY", 10, "mom_v2")
        _batch(test_db, 5, {"SPY": 12})  # 2 unexplained
        _trade(test_db, 6, "SPY", "BUY", 2, "carry")
        _batch(test_db, 6, {"SPY": 12})

        summary = books_summary(strategy_books(test_db, ACCT))

        assert summary["as_of"] == "2026-01-06"
        assert summary["strategies"] == ["carry", "mom_v2"]
        assert summary["balanced"] is True
        assert (summary["days_checked"], summary["days_unassigned"]) == (2, 1)
        assert summary["first_unassigned_day"] == "2026-01-05"
        row = summary["rows"][0]
        assert sum(row["books"].values()) + row[UNASSIGNED] == row["account"] == 12


class TestApiAndPanel:
    @pytest.fixture
    def client(self, test_db):
        app = FastAPI()
        app.include_router(router, prefix="/api")

        def _override_get_db():
            yield test_db

        app.dependency_overrides[get_db] = _override_get_db
        return TestClient(app)

    def _nav(self, db):
        db.add(
            PnLHistory(
                account_id=ACCT,
                date=datetime(2026, 1, 6),
                net_liquidation=1_000_000.0,
            )
        )
        db.commit()

    def test_endpoint(self, client, test_db):
        self._nav(test_db)
        _trade(test_db, 5, "SPY", "BUY", 10, "mom_v2")
        _batch(test_db, 5, {"SPY": 10})

        body = client.get("/api/execution/strategy-books").json()

        assert body["balanced"] is True
        assert body["rows"][0]["books"] == {"mom_v2": 10}

    def test_as_of_cuts_the_range(self, client, test_db):
        self._nav(test_db)
        _trade(test_db, 5, "SPY", "BUY", 10)
        _batch(test_db, 5, {"SPY": 10})
        _batch(test_db, 6, {"SPY": 99})

        body = client.get(
            "/api/execution/strategy-books", params={"as_of": "2026-01-05"}
        ).json()

        assert (body["as_of"], body["days_checked"]) == ("2026-01-05", 1)

    def test_no_account_yet(self, client):
        body = client.get("/api/execution/strategy-books").json()
        assert body["rows"] == [] and body["balanced"] is None

    def test_panel_shows_the_residual(self, test_db):
        _trade(test_db, 5, "SPY", "BUY", 10, "mom_v2")
        _batch(test_db, 5, {"SPY": 12})

        text = str(
            build_sub_books_section(books_summary(strategy_books(test_db, ACCT)))
        )

        assert "mom_v2" in text and "UNASSIGNED" in text and "2.00" in text

    def test_panel_with_no_data(self):
        assert "No Flex position batches" in str(build_sub_books_section({}))
