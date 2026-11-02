"""Strategy Monitor panel: active strategies, target weights vs positions, paper PnL, order log."""

import dash_bootstrap_components as dbc
from dash import html

from dashboard.frontend.components.money import fmt_money
from dashboard.frontend.theme import AMBER, GREEN, MUTED, RED, chip


def _side(side: str) -> html.Td:
    return html.Td(side, className="text-pos" if side == "BUY" else "text-neg")


def _table(headers, rows, empty: str):
    """A small table; ``headers`` items are (label, right_aligned)."""
    return dbc.Table(
        [
            html.Thead(
                html.Tr(
                    [
                        html.Th(h, className="num-r" if right else None)
                        for h, right in headers
                    ]
                )
            ),
            html.Tbody(
                rows
                or [html.Tr(html.Td(empty, colSpan=len(headers), className="text-dim"))]
            ),
        ],
        bordered=False,
        hover=True,
        size="sm",
    )


def _qty(value: float) -> str:
    return f"{value:,.2f}" if value else "—"


def _sub_books_status(books: dict) -> html.Div:
    days, broken = books["days_checked"], books["days_unassigned"]
    if books["balanced"] and not broken:
        chip_el = chip("BALANCED", GREEN)
        note = f"All {days} Flex days reconcile to the account."
    elif books["balanced"]:
        chip_el = chip("BALANCED", GREEN)
        note = (
            f"Newest day reconciles; {broken} of {days} Flex days had unassigned "
            f"quantities ({books['first_unassigned_day']} to "
            f"{books['last_unassigned_day']})."
        )
    else:
        chip_el = chip("UNASSIGNED", AMBER)
        note = (
            f"{broken} of {days} Flex days have quantities no trade explains: "
            "history before the imported trades, a corporate action or a transfer."
        )
    return html.Div(
        [chip_el, html.Span(f" {note}", className="text-dim")], className="mb-2"
    )


def build_sub_books_section(books: dict) -> html.Div:
    """Positions per strategy vs the account: strategies + unassigned = account."""
    strategies = books.get("strategies") or []
    headers = [
        ("Symbol", False),
        *[(s, True) for s in strategies],
        ("Unassigned", True),
        ("Account", True),
    ]
    rows = [
        html.Tr(
            [
                html.Td(row["symbol"], className="position-symbol"),
                *[
                    html.Td(_qty(row["books"].get(s, 0)), className="num-r")
                    for s in strategies
                ],
                html.Td(
                    _qty(row["unassigned"]),
                    className="num-r",
                    style={"color": AMBER} if row["unassigned"] else None,
                ),
                html.Td(_qty(row["account"]), className="num-r"),
            ]
        )
        for row in books.get("rows") or []
    ]
    as_of = books.get("as_of")
    title = (
        f"Strategy Sub-books · {as_of} close (Flex)" if as_of else "Strategy Sub-books"
    )
    return html.Div(
        [
            html.Div(title, className="section-title"),
            _sub_books_status(books) if as_of else None,
            html.Div(
                _table(headers, rows, "No Flex position batches yet"),
                style={"overflowX": "auto"},
            ),
        ],
        className="data-card",
    )


def build_strategy_monitor_layout(data: dict) -> html.Div:
    """Build the Strategy Monitor layout from API data."""
    if not data:
        return html.Div(
            [
                html.I(className="fas fa-chess-knight empty-state-icon"),
                html.H4("No strategy data"),
                html.P(
                    "Run the strategy runner to submit paper orders. Data will appear here."
                ),
            ],
            className="empty-state",
        )

    positions = data.get("positions") or []
    total_mv = data.get("total_market_value") or 0
    pnl_summary = data.get("pnl_summary") or {}
    orders = data.get("orders") or []
    fills = data.get("fills") or []
    # Strategy-runner orders default to USD (core.models.ExecutionOrder.currency)
    book_ccy = data.get("currency") or "USD"

    # Positions table
    pos_rows = []
    for p in positions[:20]:
        qty = p.get("quantity", 0)
        mv = p.get("market_value", 0)
        px = p.get("market_price", 0)
        sym = p.get("symbol", "")
        row_ccy = p.get("currency") or book_ccy
        weight_pct = (abs(mv) / total_mv * 100) if total_mv > 0 else 0
        pos_rows.append(
            html.Tr(
                [
                    html.Td(sym, className="position-symbol"),
                    html.Td(f"{qty:,.2f}", className="num-r"),
                    html.Td(fmt_money(px, row_ccy), className="num-r"),
                    html.Td(fmt_money(mv, row_ccy), className="num-r"),
                    html.Td(f"{weight_pct:.1f}%", className="num-r text-dim"),
                ]
            )
        )

    positions_table = html.Div(
        [
            html.Div("Current Positions", className="section-title"),
            _table(
                [
                    ("Symbol", False),
                    ("Qty", True),
                    ("Price", True),
                    ("Market Value", True),
                    ("Weight", True),
                ],
                pos_rows,
                "No positions",
            ),
        ],
        className="data-card",
    )

    # PnL summary
    total_recent = pnl_summary.get("total_recent") or 0
    pnl_class = "positive" if total_recent >= 0 else "negative"
    pnl_cards = html.Div(
        [
            html.Div(
                [
                    html.P("Recent PnL (7d)", className="metric-label"),
                    html.P(
                        fmt_money(total_recent, book_ccy),
                        className=f"metric-value {pnl_class}",
                    ),
                ],
                className="metric-card",
            ),
            html.Div(
                [
                    html.P("Portfolio Value", className="metric-label"),
                    html.P(
                        fmt_money(total_mv, book_ccy), className="metric-value neutral"
                    ),
                ],
                className="metric-card",
            ),
        ],
        className="metric-strip",
    )

    # Order log
    order_rows = []
    for o in orders[:15]:
        status = o.get("status", "")
        status_color = (
            GREEN if status == "filled" else (RED if status == "rejected" else MUTED)
        )
        order_rows.append(
            html.Tr(
                [
                    html.Td(
                        o.get("created_at", "")[:19].replace("T", " ")
                        if o.get("created_at")
                        else "-",
                        className="num text-dim",
                    ),
                    html.Td(o.get("symbol", ""), className="position-symbol"),
                    _side(o.get("side", "")),
                    html.Td(f"{o.get('quantity', 0):,.2f}", className="num-r"),
                    html.Td(status, style={"color": status_color}),
                ]
            )
        )

    orders_section = html.Div(
        [
            html.Div("Order Log", className="section-title"),
            _table(
                [
                    ("Time", False),
                    ("Symbol", False),
                    ("Side", False),
                    ("Qty", True),
                    ("Status", False),
                ],
                order_rows,
                "No orders",
            ),
        ],
        className="data-card",
    )

    # Fills
    fill_rows = []
    for f in fills[:15]:
        fill_rows.append(
            html.Tr(
                [
                    html.Td(
                        f.get("created_at", "")[:19].replace("T", " ")
                        if f.get("created_at")
                        else "-",
                        className="num text-dim",
                    ),
                    html.Td(f.get("symbol", ""), className="position-symbol"),
                    _side(f.get("side", "")),
                    html.Td(f"{f.get('quantity', 0):,.2f}", className="num-r"),
                    html.Td(
                        fmt_money(
                            f.get("fill_price", 0), f.get("currency") or book_ccy
                        ),
                        className="num-r",
                    ),
                ]
            )
        )

    fills_section = html.Div(
        [
            html.Div("Recent Fills", className="section-title"),
            _table(
                [
                    ("Time", False),
                    ("Symbol", False),
                    ("Side", False),
                    ("Qty", True),
                    ("Price", True),
                ],
                fill_rows,
                "No fills",
            ),
        ],
        className="data-card",
    )

    return html.Div(
        [
            html.Div(
                [
                    html.H4("Strategy Monitor", className="page-title"),
                    html.P(
                        "Active paper strategies, current positions, PnL, and execution audit trail.",
                        className="page-subtitle",
                    ),
                ],
                className="page-header",
            ),
            pnl_cards,
            build_sub_books_section(data.get("sub_books") or {}),
            dbc.Row(
                [
                    dbc.Col(positions_table, md=6),
                    dbc.Col(orders_section, md=6),
                ]
            ),
            dbc.Row(
                [
                    dbc.Col(fills_section, md=12),
                ]
            ),
        ]
    )
