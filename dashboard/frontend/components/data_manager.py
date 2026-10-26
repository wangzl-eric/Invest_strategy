"""Data Manager tab — browse, pull, and preview stored market data.

Renders the Data tab in the main dashboard with three sections:
1. Data Catalog table
2. Pull Data form
3. Data Viewer / chart
"""

from datetime import datetime, timedelta
from typing import Optional

import dash_bootstrap_components as dbc
from dash import dcc, html

from dashboard.frontend.theme import AMBER as YELLOW
from dashboard.frontend.theme import BLUE, GREEN, MUTED, RED, chip

_CARD_STYLE = "data-card"
_SECTION_TITLE = "section-title"

# Available asset classes for the pull form dropdowns
_YF_ASSET_OPTIONS = [
    {"label": "Equities", "value": "equities"},
    {"label": "FX", "value": "fx"},
    {"label": "Commodities", "value": "commodities"},
    {"label": "Rates (YF)", "value": "rates_yf"},
]

_FRED_CATEGORY_OPTIONS = [
    {"label": "Treasury Yields", "value": "treasury_yields"},
    {"label": "Macro Indicators", "value": "macro_indicators"},
    {"label": "Fed Liquidity", "value": "fed_liquidity"},
]

# Data source options for pull form
_DATA_SOURCE_OPTIONS = [
    {"label": "Yahoo Finance", "value": "yfinance"},
    {"label": "FRED", "value": "fred"},
    {"label": "IBKR (via API)", "value": "ibkr"},
    {"label": "Auto (Best Available)", "value": "auto"},
]


def _freshness_badge(last_updated: Optional[str]):
    """Return a coloured badge indicating data freshness."""
    if not last_updated:
        return chip("No data", MUTED)

    try:
        dt = datetime.fromisoformat(last_updated)
        age = datetime.utcnow() - dt
        if age < timedelta(hours=6):
            color, label = GREEN, "Fresh"
        elif age < timedelta(days=1):
            color, label = YELLOW, "Today"
        elif age < timedelta(days=7):
            color, label = YELLOW, f"{age.days}d ago"
        else:
            color, label = RED, f"{age.days}d ago"
    except Exception:
        color, label = MUTED, "?"

    return chip(label, color)


def _source_status_badge(status: str) -> html.Span:
    """Return a coloured badge indicating source status."""
    colors = {
        "healthy": GREEN,
        "degraded": YELLOW,
        "unavailable": RED,
        "unknown": MUTED,
    }
    return chip(status.upper(), colors.get(status, MUTED))


def _build_source_status_panel(source_info: dict) -> html.Div:
    """Render a panel showing data source status."""
    if not source_info:
        return html.Div()

    badges = []
    for source, info in source_info.items():
        status = info.get("status", "unknown")
        badges.append(
            html.Span(
                [
                    html.Span(source.upper(), className="value me-2"),
                    _source_status_badge(status),
                ]
            )
        )

    return html.Div([html.Span("Sources"), *badges], className="info-strip")


def _build_catalog_table(catalog: dict) -> html.Div:
    """Render a table showing every stored dataset."""
    if not catalog:
        return html.Div(
            [
                html.P(
                    "No data stored yet. Use the pull form below or click 'Update All' to populate the data lake.",
                    className="empty-state",
                ),
            ]
        )

    header = html.Thead(
        html.Tr(
            [
                html.Th(h, className="num-r" if h in ("Rows", "Size") else None)
                for h in [
                    "Dataset",
                    "Source",
                    "Tickers",
                    "Date Range",
                    "Rows",
                    "Size",
                    "Freshness",
                ]
            ]
        )
    )

    rows = []
    for key, entry in sorted(catalog.items()):
        tickers = entry.get("tickers", [])
        ticker_display = ", ".join(tickers[:5])
        if len(tickers) > 5:
            ticker_display += f" +{len(tickers) - 5} more"

        start = entry.get("start_date", "—")
        end_val = entry.get("end_date", "—")
        date_range = f"{start} → {end_val}" if start != "—" else "—"

        rows.append(
            html.Tr(
                [
                    html.Td(key, className="position-symbol"),
                    html.Td(entry.get("source", "—"), className="text-dim"),
                    html.Td(
                        ticker_display,
                        style={
                            "maxWidth": "250px",
                            "overflow": "hidden",
                            "textOverflow": "ellipsis",
                        },
                        title=", ".join(tickers),
                    ),
                    html.Td(date_range, className="num"),
                    html.Td(f"{entry.get('row_count', 0):,}", className="num-r"),
                    html.Td(
                        f"{entry.get('file_size_mb', 0):.1f} MB",
                        className="num-r text-dim",
                    ),
                    html.Td(_freshness_badge(entry.get("last_updated"))),
                ]
            )
        )

    return html.Div(
        dbc.Table(
            [header, html.Tbody(rows)],
            bordered=False,
            hover=True,
            size="sm",
        ),
        style={"overflowX": "auto"},
    )


def _build_pull_form() -> html.Div:
    """Render the data pull form."""
    today = datetime.utcnow().strftime("%Y-%m-%d")
    two_years_ago = (datetime.utcnow() - timedelta(days=730)).strftime("%Y-%m-%d")

    return html.Div(
        [
            dbc.Row(
                [
                    dbc.Col(
                        [
                            html.Label("Source", className="form-label"),
                            dcc.Dropdown(
                                id="data-source-select",
                                options=_DATA_SOURCE_OPTIONS,
                                value="auto",
                                clearable=False,
                            ),
                        ],
                        xs=12,
                        md=2,
                    ),
                    dbc.Col(
                        [
                            html.Label(
                                "Asset Class / Category", className="form-label"
                            ),
                            dcc.Dropdown(
                                id="data-asset-select",
                                options=_YF_ASSET_OPTIONS + _FRED_CATEGORY_OPTIONS,
                                value="equities",
                                clearable=False,
                            ),
                        ],
                        xs=12,
                        md=2,
                    ),
                    dbc.Col(
                        [
                            html.Label(
                                "Tickers (comma-separated)", className="form-label"
                            ),
                            dbc.Input(
                                id="data-tickers-input",
                                placeholder="e.g. ^GSPC, ^NDX, AAPL",
                                value="",
                            ),
                        ],
                        xs=12,
                        md=3,
                    ),
                    dbc.Col(
                        [
                            html.Label("Start Date", className="form-label"),
                            dcc.DatePickerSingle(
                                id="data-start-date",
                                date=two_years_ago,
                                display_format="YYYY-MM-DD",
                            ),
                        ],
                        xs=6,
                        md=2,
                    ),
                    dbc.Col(
                        [
                            html.Label("End Date", className="form-label"),
                            dcc.DatePickerSingle(
                                id="data-end-date",
                                date=today,
                                display_format="YYYY-MM-DD",
                            ),
                        ],
                        xs=6,
                        md=2,
                    ),
                    dbc.Col(
                        [
                            html.Label("\u00A0", className="form-label"),
                            dbc.Button(
                                "Pull Data",
                                id="data-pull-btn",
                                color="primary",
                                size="sm",
                                className="w-100",
                            ),
                        ],
                        xs=12,
                        md=1,
                    ),
                ],
                className="g-2 align-items-end",
            ),
            html.Div(id="data-pull-status", className="mt-2"),
        ]
    )


def _build_preview_form() -> html.Div:
    """Render the data preview / query section."""
    return html.Div(
        [
            dbc.Row(
                [
                    dbc.Col(
                        [
                            html.Label("Dataset", className="form-label"),
                            dcc.Dropdown(
                                id="data-preview-asset",
                                options=_YF_ASSET_OPTIONS + _FRED_CATEGORY_OPTIONS,
                                value="equities",
                                clearable=False,
                            ),
                        ],
                        xs=12,
                        md=3,
                    ),
                    dbc.Col(
                        [
                            html.Label("Tickers (optional)", className="form-label"),
                            dbc.Input(
                                id="data-preview-tickers",
                                placeholder="e.g. ^GSPC, ^NDX",
                                value="",
                            ),
                        ],
                        xs=12,
                        md=3,
                    ),
                    dbc.Col(
                        [
                            html.Label("Start", className="form-label"),
                            dcc.DatePickerSingle(
                                id="data-preview-start",
                                date=None,
                                display_format="YYYY-MM-DD",
                            ),
                        ],
                        xs=6,
                        md=2,
                    ),
                    dbc.Col(
                        [
                            html.Label("End", className="form-label"),
                            dcc.DatePickerSingle(
                                id="data-preview-end",
                                date=None,
                                display_format="YYYY-MM-DD",
                            ),
                        ],
                        xs=6,
                        md=2,
                    ),
                    dbc.Col(
                        [
                            html.Label("\u00A0", className="form-label"),
                            dbc.Button(
                                "Preview",
                                id="data-preview-btn",
                                color="secondary",
                                size="sm",
                                outline=True,
                                className="w-100",
                            ),
                        ],
                        xs=12,
                        md=2,
                    ),
                ],
                className="g-2 align-items-end",
            ),
            dcc.Loading(
                html.Div(id="data-preview-container", className="mt-3"),
                type="dot",
                color=BLUE,
            ),
        ]
    )


# ---------------------------------------------------------------------------
# Main layout builder
# ---------------------------------------------------------------------------


def build_data_manager_layout(catalog: dict, source_info: dict = None) -> html.Div:
    """Assemble the full Data Manager tab.

    Args:
        catalog: The data catalog dictionary
        source_info: Optional source status information
    """
    return html.Div(
        [
            # Header
            html.Div(
                [
                    html.H4("Data Manager", className="page-title"),
                    html.P(
                        "Browse stored market data, trigger new pulls, and preview time series.",
                        className="page-subtitle",
                    ),
                ],
                className="page-header",
            ),
            # Source Status Panel
            _build_source_status_panel(source_info or {}),
            # Section 1: Catalog
            html.Div(
                [
                    html.Div(
                        [
                            html.H5("Data Catalog", className=_SECTION_TITLE),
                            dbc.Button(
                                [html.I(className="fas fa-rotate"), "Update All"],
                                id="data-update-all-btn",
                                color="secondary",
                                size="sm",
                                outline=True,
                            ),
                        ],
                        className="d-flex justify-content-between align-items-start",
                    ),
                    html.Div(id="data-update-all-status"),
                    _build_catalog_table(catalog),
                ],
                className=_CARD_STYLE,
            ),
            # Section 2: Pull Data
            html.Div(
                [
                    html.H5("Pull Data", className=_SECTION_TITLE),
                    html.P(
                        "Download historical data from yfinance, FRED, or IBKR and store in the Parquet data lake.",
                        className="note",
                    ),
                    _build_pull_form(),
                ],
                className=_CARD_STYLE,
            ),
            # Section 3: Data Viewer
            html.Div(
                [
                    html.H5("Data Viewer", className=_SECTION_TITLE),
                    html.P("Query and visualise stored time series.", className="note"),
                    _build_preview_form(),
                ],
                className=_CARD_STYLE,
            ),
        ]
    )
