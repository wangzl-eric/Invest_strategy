"""Manual strategy tags (dashboard plan B2): CLI, API and blotter edits.

Every trade has exactly one strategy; an untagged trade reads as discretionary. All
data here is synthetic (fake account, invented numbers) — the repo is public.
"""
import io
from contextlib import contextmanager
from datetime import datetime
from types import SimpleNamespace

import pandas as pd
import pytest
import requests
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.database import get_db
from core.models import Trade
from core.strategy_tags import (
    DISCRETIONARY,
    effective_strategy,
    strategy_source,
    validate_strategy_id,
)
from dashboard.backend import tags
from dashboard.backend.api.routes import router
from dashboard.backend.export import export_trades_excel
from dashboard.frontend.components.trade_blotter import apply_tag_edits, trade_rows

pytestmark = pytest.mark.unit

ACCT = "U0000000"


def _trade(exec_id, symbol="SPY", day=5, strategy_id=None, order_ref=None):
    return Trade(
        account_id=ACCT,
        exec_id=exec_id,
        exec_time=datetime(2026, 1, day, 10, 0),
        symbol=symbol,
        side="BUY",
        shares=10,
        price=100.0,
        currency="USD",
        strategy_id=strategy_id,
        order_ref=order_ref,
    )


@pytest.fixture
def trades(test_db):
    """Untagged, tagged by its order, and tagged by hand."""
    rows = [
        _trade("e1", "SPY", 5),
        _trade("e2", "SPY", 6),
        _trade("e3", "QQQ", 7),
        _trade("e4", "QQQ", 8, "mom_v2", "mom_v2|run42"),
        _trade("e5", "TLT", 9, "manual_book"),
    ]
    test_db.add_all(rows)
    test_db.commit()
    return rows


@pytest.fixture
def cli_db(test_db, monkeypatch):
    """The CLI on the in-memory DB, with commit visible to the test session."""

    @contextmanager
    def _ctx():
        yield test_db
        test_db.commit()

    monkeypatch.setattr("core.database.get_db_context", _ctx)
    monkeypatch.setattr("core.database.init_db", lambda: None)
    return test_db


def _by_exec_id(db):
    db.expire_all()
    return {t.exec_id: t.strategy_id for t in db.query(Trade)}


# ---------------------------------------------------------------------------
# One strategy per trade
# ---------------------------------------------------------------------------


class TestEffectiveStrategy:
    def test_untagged_reads_as_discretionary(self):
        assert effective_strategy(None) == DISCRETIONARY == "discretionary"
        assert effective_strategy("") == DISCRETIONARY
        assert effective_strategy("mom_v2") == "mom_v2"

    def test_source(self):
        assert strategy_source(None, None) == "default"
        assert strategy_source("mom_v2", "mom_v2|run42") == "order_ref"
        assert strategy_source("my_book", "mom_v2|run42") == "manual"
        assert strategy_source("my_book", None) == "manual"

    @pytest.mark.parametrize("bad", ["", "   ", None, "a|b"])
    def test_invalid_ids_are_refused(self, bad):
        with pytest.raises(ValueError):
            validate_strategy_id(bad)

    def test_ids_are_stripped(self):
        assert validate_strategy_id("  my_book ") == "my_book"

    def test_summary_counts_every_trade_once(self, trades):
        assert tags.summarize(trades) == [
            ("discretionary", "default", 3),
            ("manual_book", "manual", 1),
            ("mom_v2", "order_ref", 1),
        ]


# ---------------------------------------------------------------------------
# Tagging
# ---------------------------------------------------------------------------


class TestSetAndClear:
    def test_set_tags_untagged_trades(self, test_db, trades):
        result = tags.set_strategy(trades[:2], "my_book")
        assert (result.changed, result.unchanged, result.skipped) == (2, 0, 0)
        assert trades[0].strategy_id == "my_book"

    def test_order_tag_is_kept_unless_forced(self, trades):
        order_tagged = trades[3]
        assert tags.set_strategy([order_tagged], "my_book").skipped == 1
        assert order_tagged.strategy_id == "mom_v2"

        assert tags.set_strategy([order_tagged], "my_book", force=True).changed == 1
        assert tags.source_of(order_tagged) == "manual"

    def test_set_is_idempotent(self, trades):
        assert tags.set_strategy([trades[4]], "manual_book").unchanged == 1

    def test_invalid_tag_changes_nothing(self, trades):
        with pytest.raises(ValueError):
            tags.set_strategy(trades, "a|b")
        assert trades[0].strategy_id is None

    def test_clear_goes_back_to_the_order_tag(self, trades):
        forced = trades[3]
        tags.set_strategy([forced], "my_book", force=True)

        assert tags.clear_strategy([forced, trades[4]]).changed == 2

        assert forced.strategy_id == "mom_v2"
        assert trades[4].strategy_id is None  # discretionary again

    def test_select_filters_and_inclusive_end_day(self, test_db, trades):
        got = tags.select_trades(
            test_db,
            symbol="SPY",
            start=datetime(2026, 1, 5),
            end=datetime(2026, 1, 6),  # a trade at 10:00 on the 6th is inside
        )
        assert [t.exec_id for t in got] == ["e1", "e2"]
        assert tags.select_trades(test_db, exec_ids=["e4"])[0].symbol == "QQQ"


class TestCli:
    def test_set_by_symbol(self, cli_db, trades, capsys):
        assert tags.main(["set", "my_book", "--symbol", "SPY"]) == 0
        assert _by_exec_id(cli_db)["e1"] == "my_book"
        assert "changed 2" in capsys.readouterr().out

    def test_set_untagged_only(self, cli_db, trades):
        assert tags.main(["set", "my_book", "--source", "default"]) == 0
        assert _by_exec_id(cli_db) == {
            "e1": "my_book",
            "e2": "my_book",
            "e3": "my_book",
            "e4": "mom_v2",
            "e5": "manual_book",
        }

    def test_dry_run_writes_nothing(self, cli_db, trades, capsys):
        assert tags.main(["set", "my_book", "--symbol", "SPY", "--dry-run"]) == 0
        assert _by_exec_id(cli_db)["e1"] is None
        assert "would change 2" in capsys.readouterr().out

    @pytest.mark.parametrize(
        "argv", [["set", "my_book"], ["clear"], ["set", "x", "--account", ACCT]]
    )
    def test_refuses_to_touch_every_trade(self, cli_db, trades, argv):
        with pytest.raises(SystemExit):
            tags.main(argv)
        assert _by_exec_id(cli_db)["e1"] is None

    def test_invalid_tag_exits_with_an_error(self, cli_db, trades, capsys):
        assert tags.main(["set", "a|b", "--symbol", "SPY"]) == 2
        assert "must not contain" in capsys.readouterr().err

    def test_clear(self, cli_db, trades):
        assert tags.main(["clear", "--exec-id", "e5"]) == 0
        assert _by_exec_id(cli_db)["e5"] is None

    @pytest.mark.parametrize("command", ["summary", "list"])
    def test_output_never_shows_the_account(self, cli_db, trades, capsys, command):
        assert tags.main([command]) == 0
        out = capsys.readouterr().out
        assert "SPY" in out or "discretionary" in out
        assert ACCT not in out

    def test_list_limit_keeps_the_newest(self, cli_db, trades, capsys):
        assert tags.main(["list", "--limit", "1"]) == 0
        out = capsys.readouterr().out
        assert "TLT" in out and "SPY" not in out and "newest 1 of 5" in out


# ---------------------------------------------------------------------------
# API and export
# ---------------------------------------------------------------------------


@pytest.fixture
def client(test_db):
    app = FastAPI()
    app.include_router(router, prefix="/api")

    def _override_get_db():
        yield test_db

    app.dependency_overrides[get_db] = _override_get_db
    return TestClient(app)


class TestApi:
    def test_trades_show_one_strategy_each(self, client, trades):
        rows = client.get("/api/trades").json()
        assert {
            r["exec_id"]: (r["strategy_id"], r["strategy_source"]) for r in rows
        } == {
            "e1": ("discretionary", "default"),
            "e2": ("discretionary", "default"),
            "e3": ("discretionary", "default"),
            "e4": ("mom_v2", "order_ref"),
            "e5": ("manual_book", "manual"),
        }

    def test_patch_tags_a_trade(self, client, test_db, trades):
        resp = client.patch(
            f"/api/trades/{trades[0].id}/strategy", json={"strategy_id": " my_book "}
        )
        assert resp.status_code == 200
        assert resp.json() == {
            "id": trades[0].id,
            "strategy_id": "my_book",
            "strategy_source": "manual",
        }
        assert _by_exec_id(test_db)["e1"] == "my_book"

    def test_patch_overrides_the_order_tag(self, client, trades):
        resp = client.patch(
            f"/api/trades/{trades[3].id}/strategy", json={"strategy_id": "my_book"}
        )
        assert resp.json()["strategy_source"] == "manual"

    @pytest.mark.parametrize("value", ["", "   ", None])
    def test_blank_drops_the_manual_tag(self, client, trades, value):
        resp = client.patch(
            f"/api/trades/{trades[4].id}/strategy", json={"strategy_id": value}
        )
        assert resp.json()["strategy_id"] == "discretionary"
        assert resp.json()["strategy_source"] == "default"

    def test_bad_tag_and_missing_trade(self, client, trades):
        url = f"/api/trades/{trades[0].id}/strategy"
        assert client.patch(url, json={"strategy_id": "a|b"}).status_code == 422
        missing = client.patch("/api/trades/999/strategy", json={"strategy_id": "x"})
        assert missing.status_code == 404

    def test_export_has_the_strategy(self, test_db, trades, monkeypatch):
        @contextmanager
        def _ctx():
            yield test_db

        monkeypatch.setattr("dashboard.backend.export.get_db_context", _ctx)
        sheet = pd.read_excel(io.BytesIO(export_trades_excel()))
        assert sorted(sheet["Strategy"].unique()) == [
            "discretionary",
            "manual_book",
            "mom_v2",
        ]


# ---------------------------------------------------------------------------
# Blotter
# ---------------------------------------------------------------------------


def _row(trade_id, strategy="discretionary", source="default"):
    return {
        "id": trade_id,
        "symbol": "SPY",
        "strategy_id": strategy,
        "strategy_source": source,
    }


class TestBlotterEdits:
    def test_saves_only_changed_cells(self):
        sent = []

        def send(trade_id, value):
            sent.append((trade_id, value))
            return {"strategy_id": value, "strategy_source": "manual"}

        rows, message = apply_tag_edits(
            [_row(1, "my_book"), _row(2)], [_row(1), _row(2)], send
        )

        assert sent == [(1, "my_book")]
        assert rows[0]["strategy_source"] == "manual"
        assert message == "Saved 1 strategy tag"

    def test_blank_cell_shows_what_the_server_resolved(self):
        def send(*_):
            return {"strategy_id": "mom_v2", "strategy_source": "order_ref"}

        rows, _ = apply_tag_edits([_row(1, "")], [_row(1, "my_book", "manual")], send)

        assert rows[0]["strategy_id"] == "mom_v2"
        assert rows[0]["strategy_source"] == "order_ref"

    @pytest.mark.parametrize(
        "error", [ValueError("must not contain '|'"), requests.ConnectionError("down")]
    )
    def test_refused_cell_goes_back_to_its_old_value(self, error):
        def send(*_):
            raise error

        rows, message = apply_tag_edits([_row(1, "a|b")], [_row(1)], send)

        assert rows[0]["strategy_id"] == "discretionary"
        assert message.startswith("Not saved") and "SPY" in message

    def test_partial_save_reports_both(self):
        def send(trade_id, value):
            if trade_id == 2:
                raise ValueError("no")
            return {"strategy_id": value, "strategy_source": "manual"}

        rows, message = apply_tag_edits(
            [_row(1, "ok"), _row(2, "bad")], [_row(1), _row(2)], send
        )

        assert [r["strategy_id"] for r in rows] == ["ok", "discretionary"]
        assert "Saved 1" in message and "Not saved" in message

    def test_rows_format_each_trade(self):
        row = trade_rows(
            [
                {
                    "id": 7,
                    "exec_time": "2026-01-05T10:00:00-05:00",
                    "symbol": "SPY",
                    "side": "BUY",
                    "shares": 1234.5,
                    "price": 100.0,
                    "currency": "USD",
                    "strategy_id": "discretionary",
                    "strategy_source": "default",
                }
            ]
        )[0]
        assert row["date"] == "2026-01-05"
        assert row["quantity"] == "1,234.50"
        assert row["realized"] == "N/A"
        assert row["strategy_id"] == "discretionary"


class TestHistoryTab:
    def _render(self, monkeypatch, trades, data=None):
        import dashboard.frontend.app as front

        monkeypatch.setattr(front, "ctx", SimpleNamespace(triggered_id="trades-store"))
        return front.render_tab_content(
            "history",
            data,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            trades_data=trades,
        )

    def test_trades_show_without_any_portfolio_data(self, monkeypatch):
        # The tab has its own store: an account with no snapshots still has a blotter
        layout = self._render(
            monkeypatch,
            [
                {
                    "id": 1,
                    "symbol": "SPY",
                    "strategy_id": "discretionary",
                    "strategy_source": "default",
                }
            ],
        )
        assert "trades-table" in str(layout)
        assert "No portfolio data" not in str(layout)

    def test_no_trades_explains_how_to_get_them(self, monkeypatch):
        assert "No trade history" in str(self._render(monkeypatch, []))

    def test_timer_refreshes_leave_the_table_alone(self, monkeypatch):
        # Rebuilding the table would wipe a tag being typed
        import dash

        import dashboard.frontend.app as front

        monkeypatch.setattr(
            front, "ctx", SimpleNamespace(triggered_id="portfolio-data-store")
        )
        assert (
            front.render_tab_content(
                "history", {}, None, None, None, None, None, None, None
            )
            is dash.no_update
        )
