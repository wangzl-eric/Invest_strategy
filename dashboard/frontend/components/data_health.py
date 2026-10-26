"""Data Health panel: Flex fetch status (plan A8) and import reconciliation (A7).

Shows the last Flex fetch attempt / success and the next scheduled one
(``GET /api/data-health/flex-fetch``), then the newest reconciliation run check by
check (NAV identity, flows, trade count, TWS vs Flex positions) and the recent run
history (``GET /api/data-health/reconciliation``).
"""

import dash_bootstrap_components as dbc
from dash import html

from dashboard.frontend.components.money import fmt_money
from dashboard.frontend.theme import AMBER as YELLOW
from dashboard.frontend.theme import GREEN, MUTED, RED, chip

STATUS_STYLE = {
    "ok": (GREEN, "OK"),
    "warn": (YELLOW, "WARN"),
    "break": (RED, "BREAK"),
    "skipped": (MUTED, "SKIPPED"),
    # Flex fetch attempts (core.flex_fetch)
    "success": (GREEN, "OK"),
    "running": (YELLOW, "RUNNING"),
    "deferred": (YELLOW, "DEFERRED"),
    "locked_out": (RED, "LOCKED OUT"),
    "error": (RED, "ERROR"),
}

CHECK_LABELS = {
    "nav_identity": "ΔNAV − flows vs MTM + income − fees",
    "flows": "Deposits / withdrawals",
    "trade_count": "Flex trades vs DB",
    "positions_overlap": "TWS vs Flex positions (closing day)",
}

# Checks whose expected/actual are money amounts (the others are counts)
_MONEY_CHECKS = {"nav_identity", "flows"}

# Left accent of the reconciliation card by overall status
_ACCENT = {"ok": "accent-ok", "warn": "accent-warn", "break": "accent-break"}


def status_badge(status: str) -> html.Span:
    color, label = STATUS_STYLE.get(status, (MUTED, (status or "?").upper()))
    return chip(label, color)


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
                html.Th("Flex (expected)", className="num-r"),
                html.Th("DB (actual)", className="num-r"),
                html.Th("Difference", className="num-r"),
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
                    html.Td(_value(check, "expected"), className="num-r"),
                    html.Td(_value(check, "actual"), className="num-r"),
                    html.Td(_value(check, "difference"), className="num-r"),
                    html.Td(check.get("message", ""), className="text-dim"),
                ]
            )
        )
    return dbc.Table(
        [header, html.Tbody(rows)],
        bordered=False,
        hover=True,
        size="sm",
    )


def _history_table(runs: list) -> dbc.Table:
    rows = []
    for run in runs:
        statuses = {c["check_name"]: c["status"] for c in run.get("checks", [])}
        rows.append(
            html.Tr(
                [
                    html.Td(run.get("created_at") or "—", className="num"),
                    html.Td(
                        f"{run.get('period_start')} → {run.get('period_end')}",
                        className="num",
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
                    className="note",
                ),
            ],
            className="data-card",
        )
    accent = _ACCENT.get(latest.get("status"), "")
    return html.Div(
        [
            html.Div(
                [
                    html.Span("Reconciliation — latest import", className="me-2"),
                    status_badge(latest.get("status")),
                ],
                className="section-title",
            ),
            html.P(
                f"Account {latest.get('account_id')} · statement "
                f"{latest.get('period_start')} → {latest.get('period_end')} · "
                f"checked {latest.get('created_at')}",
                className="note",
            ),
            _checks_table(latest),
            html.Div("Recent imports", className="section-title mt-4"),
            _history_table(data.get("runs") or []),
        ],
        className=f"data-card {accent}",
    )


def flex_fetch_badge_text(status: dict) -> str:
    """One-line Flex fetch status for the header, e.g.
    "Flex ✓ 2026-10-23 08:30 HKT · next 2026-10-24 08:30 HKT"."""
    if not status:
        return ""
    last = status.get("last_attempt")
    nxt = status.get("next_scheduled_hkt")
    if not last:
        text = "Flex: never fetched"
    elif last.get("status") == "success":
        text = f"Flex ✓ {last.get('started_at_hkt')}"
    else:
        code = f" {last['error_code']}" if last.get("error_code") else ""
        label = STATUS_STYLE.get(last.get("status"), (MUTED, last.get("status")))[1]
        text = f"Flex ✗ {label.lower()}{code} {last.get('started_at_hkt')}"
    if not status.get("manual_allowed") and status.get("blocked_until"):
        text += " · blocked"
    if nxt and status.get("scheduled_enabled"):
        text += f" · next {nxt}"
    return text


def _attempt_row(label: str, row: dict) -> html.Tr:
    if not row:
        return html.Tr([html.Td(label), html.Td("—", colSpan=4)])
    return html.Tr(
        [
            html.Td(label),
            html.Td(status_badge(row.get("status"))),
            html.Td(row.get("started_at_hkt") or "—", className="num"),
            html.Td(
                f"statement to {row['statement_to_date']}"
                if row.get("statement_to_date")
                else ""
            ),
            html.Td(
                " ".join(
                    part
                    for part in (
                        row.get("trigger"),
                        f"IBKR {row['error_code']}" if row.get("error_code") else "",
                        row.get("message") or "",
                    )
                    if part
                ),
                className="text-dim",
            ),
        ]
    )


def build_flex_fetch_section(status: dict) -> html.Div:
    """Last Flex fetch, last success, schedule and whether a manual fetch is allowed."""
    if not status:
        return html.Div()
    if status.get("manual_allowed"):
        manual = "Manual fetch allowed now."
    else:
        manual = f"Manual fetch not sent now: {status.get('manual_reason')}"
    schedule = (
        f"Scheduled daily at {status.get('schedule_time_hkt')} HKT; next "
        f"{status.get('next_scheduled_hkt')}."
        if status.get("scheduled_enabled")
        else "Scheduled fetch disabled."
    )
    return html.Div(
        [
            html.Div("Flex fetch", className="section-title"),
            html.P(
                f"{schedule} One request per query, never retried. {manual}",
                className="note",
            ),
            dbc.Table(
                html.Tbody(
                    [
                        _attempt_row("Last attempt", status.get("last_attempt")),
                        _attempt_row("Last success", status.get("last_success")),
                    ]
                ),
                bordered=False,
                size="sm",
            ),
        ],
        className="data-card",
    )


def build_data_health_layout(reconciliation: dict, flex_fetch: dict = None) -> html.Div:
    """The Data Health tab."""
    return html.Div(
        [
            html.Div(
                [
                    html.H4("Data Health", className="page-title"),
                    html.P(
                        "Flex fetch schedule and the reconciliation checks run after "
                        "each import.",
                        className="page-subtitle",
                    ),
                ],
                className="page-header",
            ),
            build_flex_fetch_section(flex_fetch or {}),
            build_reconciliation_section(reconciliation),
        ]
    )
