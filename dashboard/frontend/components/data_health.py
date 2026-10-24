"""Data Health panel: reconciliation of each Flex import (dashboard plan A7).

Shows the newest reconciliation run check by check (NAV identity, flows, trade
count, TWS vs Flex positions) and the recent run history. Data comes from
``GET /api/data-health/reconciliation``.
"""

import dash_bootstrap_components as dbc
from dash import html

from dashboard.frontend.components.money import fmt_money

GREEN = "#34d399"
RED = "#f87171"
YELLOW = "#fbbf24"
MUTED = "#9094a1"
TEXT_PRIMARY = "#e4e6eb"

STATUS_STYLE = {
    "ok": (GREEN, "OK"),
    "warn": (YELLOW, "WARN"),
    "break": (RED, "BREAK"),
    "skipped": (MUTED, "SKIPPED"),
}

CHECK_LABELS = {
    "nav_identity": "ΔNAV − flows vs MTM + income − fees",
    "flows": "Deposits / withdrawals",
    "trade_count": "Flex trades vs DB",
    "positions_overlap": "TWS vs Flex positions (closing day)",
}

# Checks whose expected/actual are money amounts (the others are counts)
_MONEY_CHECKS = {"nav_identity", "flows"}

_MONO = {"fontFamily": "JetBrains Mono"}


def status_badge(status: str) -> html.Span:
    color, label = STATUS_STYLE.get(status, (MUTED, (status or "?").upper()))
    return html.Span(
        label,
        style={
            "color": color,
            "border": f"1px solid {color}",
            "borderRadius": "4px",
            "padding": "0 0.4rem",
            "fontSize": "0.75rem",
            "fontWeight": 600,
            **_MONO,
        },
    )


def _value(check: dict, key: str) -> str:
    value = check.get(key)
    if value is None:
        return "—"
    if check.get("check_name") in _MONEY_CHECKS:
        return fmt_money(value, check.get("currency") or "HKD")
    return f"{value:,.0f}"


def _checks_table(run: dict) -> dbc.Table:
    header = html.Thead(
        html.Tr(
            [
                html.Th("Check"),
                html.Th("Status"),
                html.Th("Flex (expected)"),
                html.Th("DB (actual)"),
                html.Th("Difference"),
                html.Th("Detail"),
            ]
        )
    )
    rows = []
    for check in run.get("checks", []):
        name = check.get("check_name", "")
        rows.append(
            html.Tr(
                [
                    html.Td(CHECK_LABELS.get(name, name)),
                    html.Td(status_badge(check.get("status"))),
                    html.Td(_value(check, "expected"), style=_MONO),
                    html.Td(_value(check, "actual"), style=_MONO),
                    html.Td(_value(check, "difference"), style=_MONO),
                    html.Td(check.get("message", ""), style={"color": MUTED}),
                ]
            )
        )
    return dbc.Table(
        [header, html.Tbody(rows)],
        bordered=False,
        hover=True,
        size="sm",
        className="table-dark",
    )


def _history_table(runs: list) -> dbc.Table:
    rows = []
    for run in runs:
        statuses = {c["check_name"]: c["status"] for c in run.get("checks", [])}
        rows.append(
            html.Tr(
                [
                    html.Td(run.get("created_at") or "—", style=_MONO),
                    html.Td(
                        f"{run.get('period_start')} → {run.get('period_end')}",
                        style=_MONO,
                    ),
                    html.Td(status_badge(run.get("status"))),
                    *[
                        html.Td(status_badge(statuses.get(name, "skipped")))
                        for name in CHECK_LABELS
                    ],
                ]
            )
        )
    header = html.Thead(
        html.Tr(
            [
                html.Th("Imported (UTC)"),
                html.Th("Statement period"),
                html.Th("Overall"),
                html.Th("NAV"),
                html.Th("Flows"),
                html.Th("Trades"),
                html.Th("Positions"),
            ]
        )
    )
    return dbc.Table(
        [header, html.Tbody(rows)],
        bordered=False,
        hover=True,
        size="sm",
        className="table-dark",
    )


def build_reconciliation_section(data: dict) -> html.Div:
    """The reconciliation part of the Data Health page."""
    latest = (data or {}).get("latest")
    if not latest:
        return html.Div(
            [
                html.Div("Reconciliation", className="section-title"),
                html.P(
                    "No reconciliation runs yet. They run automatically after each "
                    "Flex import.",
                    style={"color": MUTED},
                ),
            ],
            className="data-card",
        )
    color = STATUS_STYLE.get(latest.get("status"), (MUTED, ""))[0]
    return html.Div(
        [
            html.Div(
                [
                    html.Span(
                        "Reconciliation — latest import ", className="section-title"
                    ),
                    status_badge(latest.get("status")),
                ],
                style={"marginBottom": "0.5rem"},
            ),
            html.P(
                f"Account {latest.get('account_id')} · statement "
                f"{latest.get('period_start')} → {latest.get('period_end')} · "
                f"checked {latest.get('created_at')}",
                style={"color": MUTED, "fontSize": "0.85rem"},
            ),
            _checks_table(latest),
            html.Div(
                "Recent imports",
                className="section-title",
                style={"marginTop": "1.5rem"},
            ),
            _history_table(data.get("runs") or []),
        ],
        className="data-card",
        style={"borderLeft": f"3px solid {color}"},
    )


def build_data_health_layout(reconciliation: dict) -> html.Div:
    """The Data Health tab."""
    return html.Div([build_reconciliation_section(reconciliation)])
