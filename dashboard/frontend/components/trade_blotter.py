"""History tab: the trades blotter with an editable Strategy column (plan B2).

Rows come from ``GET /api/trades``; an edited Strategy cell goes to
``PATCH /api/trades/{id}/strategy``. A blank cell drops the manual tag: the trade
goes back to its order's tag, else ``discretionary``. The Source column says where
each tag came from: ``order_ref``, ``manual`` or ``default`` (untagged).
"""

import logging
import os

import dash
import requests
from dash import Input, Output, State, callback, dash_table, html

from dashboard.frontend.components.money import fmt_money
from dashboard.frontend.theme import (
    BG,
    BLUE,
    BORDER,
    BORDER_SUBTLE,
    FAINT,
    FONT_SANS,
    FS_SM,
    FS_XS,
    GREEN,
    MUTED,
    RED,
    SURFACE,
    TEXT,
)

logger = logging.getLogger(__name__)

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000/api")

PAGE_SIZE = 25

COLUMNS = [
    ("date", "Date"),
    ("symbol", "Symbol"),
    ("side", "Side"),
    ("quantity", "Qty"),
    ("price", "Price"),
    ("commission", "Commission"),
    ("realized", "Realized P&L"),
    ("strategy_id", "Strategy"),
    ("strategy_source", "Source"),
]
_RIGHT_ALIGNED = ("quantity", "price", "commission", "realized")


def trade_rows(trades):
    """Table rows from ``GET /api/trades``; money in the trade's own currency."""
    rows = []
    for t in trades:
        ccy = t.get("currency")
        realized = t.get("realized_pnl")
        rows.append(
            {
                "id": t["id"],
                "date": (t.get("exec_time") or "")[:10] or "N/A",
                "symbol": t.get("symbol"),
                "side": t.get("side"),
                "quantity": f"{t.get('shares', 0):,.2f}",
                "price": fmt_money(t.get("price", 0), ccy),
                "commission": fmt_money(t.get("commission", 0), ccy),
                "realized": fmt_money(realized, ccy) if realized else "N/A",
                "strategy_id": t.get("strategy_id"),
                "strategy_source": t.get("strategy_source"),
            }
        )
    return rows


def apply_tag_edits(rows, previous, send):
    """Save the Strategy cells that changed; returns ``(rows, message)``.

    ``send(trade_id, value)`` returns the saved ``strategy_id`` and
    ``strategy_source``, or raises ValueError / a requests error. A refused cell goes
    back to its previous value, so the table never shows a tag that was not saved.
    """
    before = {row["id"]: row for row in previous or []}
    saved, errors, out = 0, [], []
    for row in rows:
        old = before.get(row["id"])
        if old is None or row.get("strategy_id") == old.get("strategy_id"):
            out.append(row)
            continue
        try:
            update = send(row["id"], row.get("strategy_id"))
        except (ValueError, requests.RequestException) as e:
            logger.warning(f"Strategy tag not saved for trade {row['id']}: {e}")
            errors.append(f"{row.get('symbol')}: {e}")
            out.append({**row, "strategy_id": old.get("strategy_id")})
            continue
        saved += 1
        out.append(
            {
                **row,
                "strategy_id": update["strategy_id"],
                "strategy_source": update["strategy_source"],
            }
        )
    message = f"Saved {saved} strategy tag{'' if saved == 1 else 's'}" if saved else ""
    if errors:
        message = " ".join(filter(None, [message, "Not saved —", "; ".join(errors)]))
    return out, message


def _send_tag(trade_id, value):
    resp = requests.patch(
        f"{API_BASE_URL}/trades/{trade_id}/strategy",
        json={"strategy_id": value},
        timeout=10,
    )
    if resp.status_code != 200:
        raise ValueError(resp.json().get("detail", f"HTTP {resp.status_code}"))
    return resp.json()


@callback(
    Output("trades-table", "data"),
    Output("trades-tag-status", "children"),
    Input("trades-table", "data_timestamp"),
    State("trades-table", "data"),
    State("trades-table", "data_previous"),
    prevent_initial_call=True,
)
def save_strategy_tags(_timestamp, rows, previous):
    if not rows or not previous:
        return dash.no_update, dash.no_update
    return apply_tag_edits(rows, previous, _send_tag)


def build_trade_blotter(trades):
    """The Recent Trades card; a filterable table with one editable column."""
    table = dash_table.DataTable(
        id="trades-table",
        data=trade_rows(trades),
        columns=[
            {"id": key, "name": name, "editable": key == "strategy_id"}
            for key, name in COLUMNS
        ],
        filter_action="native",
        page_action="native",
        page_size=PAGE_SIZE,
        style_table={"overflowX": "auto"},
        style_cell={
            "backgroundColor": SURFACE,
            "color": TEXT,
            "border": "none",
            "borderBottom": f"1px solid {BORDER_SUBTLE}",
            "textAlign": "left",
            "padding": "7px 12px",
            "fontFamily": FONT_SANS,
            "fontSize": FS_SM,
            "fontVariantNumeric": "tabular-nums",
        },
        style_cell_conditional=[
            {"if": {"column_id": key}, "textAlign": "right"} for key in _RIGHT_ALIGNED
        ],
        style_header={
            "backgroundColor": SURFACE,
            "color": MUTED,
            "fontWeight": 500,
            "fontSize": FS_XS,
            "textTransform": "uppercase",
            "letterSpacing": "0.06em",
            "borderBottom": f"1px solid {BORDER}",
        },
        style_filter={
            "backgroundColor": BG,
            "color": TEXT,
            "borderBottom": f"1px solid {BORDER}",
        },
        style_data_conditional=[
            {
                "if": {"filter_query": '{side} = "BUY"', "column_id": "side"},
                "color": GREEN,
            },
            {
                "if": {"filter_query": '{side} = "SELL"', "column_id": "side"},
                "color": RED,
            },
            {"if": {"column_id": "strategy_id"}, "color": BLUE},
            {"if": {"column_id": "strategy_source"}, "color": FAINT},
            # Dash paints the cell being edited pale pink: unreadable on this theme
            *[
                {
                    "if": {"state": state},
                    "backgroundColor": BG,
                    "border": f"1px solid {BLUE}",
                    "color": TEXT,
                }
                for state in ("active", "selected")
            ],
        ],
    )
    return html.Div(
        [
            html.H5("Recent Trades", className="section-title"),
            table,
            html.Div(id="trades-tag-status", className="text-dim mt-2"),
        ],
        className="data-card",
    )
