"""IBKR Analytics Dashboard - Modern Frontend."""
import logging
import os
from datetime import datetime

import dash
import dash_bootstrap_components as dbc
import pandas as pd
import plotly.graph_objs as go
import requests
from dash import ALL, Input, Output, State, callback, ctx, dcc, html

from dashboard.frontend.components.data_health import (
    build_data_health_layout,
    flex_fetch_badge_text,
)
from dashboard.frontend.components.data_manager import build_data_manager_layout
from dashboard.frontend.components.ideas import build_ideas_layout
from dashboard.frontend.components.market_panels import build_markets_layout
from dashboard.frontend.components.money import (
    DEFAULT_DISPLAY_CURRENCY,
    DISPLAY_CURRENCIES,
    currency_symbol,
    fmt_money,
)
from dashboard.frontend.components.strategy_monitor import build_strategy_monitor_layout
from dashboard.frontend.theme import (
    AMBER,
    BLUE,
    GRAPH_CONFIG,
    GREEN,
    MUTED,
    RED,
    SERIES,
    TEXT,
    rgba,
    signed_color,
)
from dashboard.frontend.websocket_client import create_websocket_client_component

logger = logging.getLogger(__name__)

# Initialize Dash app with a modern dark theme
app = dash.Dash(
    __name__,
    external_stylesheets=[
        dbc.themes.CYBORG,  # Dark theme, retuned by assets/custom.css
        dbc.icons.FONT_AWESOME,
        "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap",
    ],
    suppress_callback_exceptions=True,
    meta_tags=[
        {"name": "viewport", "content": "width=device-width, initial-scale=1"},
        {"name": "mobile-web-app-capable", "content": "yes"},
        {"name": "apple-mobile-web-app-capable", "content": "yes"},
    ],
)

app.title = "Portfolio Analytics"

# ============================================================================
# Clientside callback for inline loading indicator
# Shows loading when refresh is triggered, hides when data updates
# ============================================================================
app.clientside_callback(
    """
    function(n_clicks, n_intervals, portfolio_data) {
        // Get the loading indicator element
        const loadingEl = document.getElementById('inline-loading');
        if (!loadingEl) return {display: 'none'};

        // If we have new portfolio data, hide the loading indicator
        if (portfolio_data) {
            return {display: 'none'};
        }

        // If refresh button was clicked or auto-refresh triggered, show loading
        // Note: n_clicks > 0 means button was clicked at least once
        // n_intervals > 0 means auto-refresh has fired at least once
        if (n_clicks > 0 || (n_intervals && n_intervals > 0)) {
            // Show near the refresh button
            return {display: 'flex', alignItems: 'center', position: 'fixed',
                    bottom: '20px', right: '20px', zIndex: 9999};
        }

        return {display: 'none'};
    }
    """,
    Output("inline-loading", "style"),
    [
        Input("refresh-btn", "n_clicks"),
        Input("auto-refresh-interval", "n_intervals"),
        Input("portfolio-data-store", "data"),
    ],
)

# API base URL
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000/api")

# App layout
app.layout = html.Div(
    [
        # WebSocket client for real-time updates
        create_websocket_client_component(API_BASE_URL),
        # Stores for data
        dcc.Store(id="portfolio-data-store", data=None),
        dcc.Store(id="last-update-store", data=None),
        dcc.Store(
            id="flex-data-store", data=None
        ),  # Separate store for Flex Query data
        dcc.Store(
            id="performance-date-range-store",
            data={"start_date": None, "end_date": None},
        ),  # Store for performance date range (None = all data)
        dcc.Store(
            id="realtime-updates-store", data=None
        ),  # Store for real-time WebSocket updates
        dcc.Store(
            id="market-data-store", data=None
        ),  # Store for cross-asset market data
        dcc.Store(
            id="mover-news-store", data=None
        ),  # Store for mover news with LLM summary
        dcc.Store(id="data-catalog-store", data=None),  # Store for data lake catalog
        dcc.Store(id="source-status-store", data=None),  # Store for data source status
        dcc.Store(
            id="strategy-monitor-store", data=None
        ),  # Store for strategy monitor (orders, fills, positions)
        dcc.Store(
            id="data-health-store", data=None
        ),  # Flex fetch status (A8) + reconciliation runs (A7)
        dcc.Store(id="ideas-store", data=None),  # idea pool (GET /api/ideas)
        dcc.Store(
            id="hist-chart-state", data=None
        ),  # Markets expanded chart {ticker, days}
        dcc.Store(
            id="ibkr-status-store", data=None
        ),  # Store for IBKR connection status
        dcc.Store(
            id="ibkr-prev-reachable", data=False
        ),  # Track previous IBKR state for reconnect detection
        dcc.Store(
            id="auto-refresh-settings", data={"enabled": True, "interval_minutes": 5}
        ),  # Auto-refresh settings
        # Toast notification for Flex Query
        dbc.Toast(
            id="flex-toast",
            header="Flex Query",
            is_open=False,
            dismissable=True,
            duration=5000,
            icon="info",
            style={
                "position": "fixed",
                "top": 66,
                "right": 10,
                "width": 350,
                "zIndex": 1050,
            },
        ),
        # Auto-refresh interval (portfolio data)
        dcc.Interval(
            id="auto-refresh-interval",
            interval=5 * 60 * 1000,  # 5 minutes
            n_intervals=0,
        ),
        # Market data refresh interval (15 seconds, disabled until Markets tab is active)
        dcc.Interval(
            id="market-refresh-interval",
            interval=15 * 1000,  # 15 seconds for live data
            n_intervals=0,
            disabled=True,
        ),
        # IBKR status check interval (every 30 seconds)
        dcc.Interval(
            id="ibkr-status-interval",
            interval=30 * 1000,
            n_intervals=0,
        ),
        # IBKR warning banner (hidden by default, shown when TWS/Gateway is not reachable)
        html.Div(
            id="ibkr-warning-banner",
            children=[],
            style={"display": "none"},
        ),
        # Header: title + controls on one bar, connection / freshness line below
        html.Div(
            dbc.Container(
                [
                    html.Div(
                        [
                            html.H1("Portfolio Analytics", className="dashboard-title"),
                            html.Div(
                                [
                                    # Display currency (remembered per browser)
                                    dbc.RadioItems(
                                        id="display-currency",
                                        options=[
                                            {"label": c, "value": c}
                                            for c in DISPLAY_CURRENCIES
                                        ],
                                        value=DEFAULT_DISPLAY_CURRENCY,
                                        inline=True,
                                        persistence=True,
                                        persistence_type="local",
                                        className="segmented",
                                        inputClassName="btn-check",
                                        labelClassName="btn btn-outline-secondary btn-sm",
                                        labelCheckedClassName="active",
                                    ),
                                    html.Span(className="control-divider"),
                                    dbc.Button(
                                        [html.I(className="fas fa-rotate"), "Refresh"],
                                        id="refresh-btn",
                                        color="primary",  # the header's one primary action
                                        size="sm",
                                    ),
                                    # Auto-refresh controls
                                    dbc.Button(
                                        [html.I(className="fas fa-clock"), "Auto"],
                                        id="auto-refresh-toggle",
                                        size="sm",
                                        color="secondary",
                                        outline=True,
                                        title="Toggle auto-refresh",
                                    ),
                                    dcc.Dropdown(
                                        id="auto-refresh-interval-dropdown",
                                        options=[
                                            {"label": f"{m} min", "value": str(m)}
                                            for m in (1, 5, 15, 30)
                                        ],
                                        value="5",
                                        clearable=False,
                                        searchable=False,
                                        style={"width": "88px"},
                                    ),
                                    html.Span(className="control-divider"),
                                    dbc.Button(
                                        [
                                            html.I(className="fas fa-download"),
                                            "Fetch Flex Query",
                                        ],
                                        id="fetch-flex-btn",
                                        size="sm",
                                        color="secondary",
                                        outline=True,
                                    ),
                                    html.A(
                                        [
                                            html.I(
                                                className="fas fa-arrow-up-right-from-square"
                                            ),
                                            "IBKR Login",
                                        ],
                                        href="https://www.interactivebrokers.com/sso/Login",
                                        target="_blank",
                                        rel="noopener noreferrer",
                                        className="btn btn-sm btn-ghost",
                                    ),
                                ],
                                className="header-controls",
                            ),
                        ],
                        className="header-bar",
                    ),
                    html.Div(
                        [
                            html.Span(
                                id="connection-status",
                                children=[
                                    html.Span(
                                        className="status-indicator disconnected",
                                        id="status-indicator",
                                    ),
                                    html.Span("Checking…", id="connection-status-text"),
                                ],
                            ),
                            html.Span(id="last-update-text"),
                            html.Span(id="auto-refresh-status"),
                            # Last Flex fetch / next scheduled (A8)
                            html.Span(id="flex-fetch-status"),
                        ],
                        className="header-status",
                    ),
                ],
                fluid=True,
            ),
            className="dashboard-header",
        ),
        # Main content
        dbc.Container(
            [
                # Summary metrics row
                dbc.Row(id="summary-metrics-row", className="mb-4"),
                # Main content tabs
                dbc.Tabs(
                    id="main-tabs",
                    active_tab="portfolio",
                    children=[
                        dbc.Tab(label=label, tab_id=tab_id)
                        for label, tab_id in (
                            ("Portfolio", "portfolio"),
                            ("Performance", "performance"),
                            ("Positions", "positions"),
                            ("History", "history"),
                            ("Markets", "markets"),
                            ("Data", "data"),
                            ("Strategy", "strategy"),
                            ("Data Health", "data-health"),
                            ("Ideas", "ideas"),
                        )
                    ],
                    className="mb-4",
                ),
                # Tab content
                html.Div(id="tab-content"),
                # Inline loading indicator (replaces full-page overlay)
                html.Div(
                    id="inline-loading",
                    style={
                        "position": "fixed",
                        "bottom": "20px",
                        "right": "20px",
                        "zIndex": 9999,
                        "display": "none",  # Hidden by default
                    },
                    children=[
                        dbc.Spinner(size="sm", color="primary"),
                        html.Span("Updating…", className="ms-2"),
                    ],
                ),
            ],
            fluid=True,
            style={"paddingBottom": "3rem"},
        ),
    ]
)


def create_metric_card(
    label, value, value_class="neutral", prefix="", suffix="", caption=None
):
    """Create a styled metric card; ``caption`` is the data provenance line."""
    children = [
        html.P(label, className="metric-label"),
        html.P(f"{prefix}{value}{suffix}", className=f"metric-value {value_class}"),
    ]
    if caption:
        children.append(html.P(caption, className="metric-caption"))
    return html.Div(children, className="metric-card")


def fetch_flex_data():
    """Fetch ALL configured Flex Query reports from IBKR (on-demand only)."""
    try:
        # Call the endpoint that fetches all configured reports
        response = requests.post(
            f"{API_BASE_URL}/flex-query/fetch-all-reports", timeout=180
        )
        if response.status_code == 200:
            return response.json()
        if response.status_code == 429:
            # Refused by the fetch policy (lockout / back-off / 10-minute gap)
            return {"blocked": response.json().get("detail", "Flex fetch refused")}
        logger.warning(
            f"Flex Query API returned {response.status_code}: {response.text}"
        )
        return None
    except Exception as e:
        logger.error(f"Error fetching Flex data: {e}")
        return None


def fetch_db_data(ccy=None):
    """Fetch data from database APIs, money values converted to ``ccy``.

    ``data["provenance"][<key>]`` holds each response's X-Data-Label, e.g.
    "2026-10-16 close (Flex)" or "2026-10-19 09:30 HKT (TWS, provisional)".
    """
    data = {"provenance": {}}
    params = {"ccy": ccy} if ccy else {}
    try:
        # Account summary
        resp = requests.get(
            f"{API_BASE_URL}/account/summary", params=params, timeout=10
        )
        if resp.status_code == 200:
            data["account"] = resp.json()
            data["provenance"]["account"] = resp.headers.get("X-Data-Label")

        # Positions
        resp = requests.get(f"{API_BASE_URL}/positions", params=params, timeout=10)
        if resp.status_code == 200:
            data["positions"] = resp.json()
            data["provenance"]["positions"] = resp.headers.get("X-Data-Label")

        # PnL history (get more data for analytics)
        resp = requests.get(
            f"{API_BASE_URL}/pnl", params={"limit": 365, **params}, timeout=10
        )
        if resp.status_code == 200:
            data["pnl_history"] = resp.json()
            data["provenance"]["pnl_history"] = resp.headers.get("X-Data-Label")

        # Performance metrics (Sharpe, Sortino, max drawdown, etc.)
        # computed on read from the Flex EOD NAV (plan A9), in the display currency
        resp = requests.get(
            f"{API_BASE_URL}/performance",
            params={"limit": 365, **params},
            timeout=10,
        )
        if resp.status_code == 200:
            data["performance"] = resp.json()

    except Exception as e:
        logger.error(f"Error fetching DB data: {e}")

    return data


def fetch_fresh_data_from_ibkr():
    """Fetch fresh data from IBKR TWS/Gateway for display (does NOT store PnL records)."""
    try:
        # Trigger a fresh fetch from IBKR (store_pnl=False means don't store PnL)
        resp = requests.post(f"{API_BASE_URL}/fetch-data?store_pnl=false", timeout=60)
        if resp.status_code == 200:
            result = resp.json()
            logger.info(
                f"Successfully fetched fresh data from IBKR (PnL not stored): {result}"
            )
            return True
        else:
            logger.warning(
                f"Failed to fetch from IBKR: {resp.status_code} - {resp.text}"
            )
            return False
    except Exception as e:
        logger.error(f"Error fetching fresh data from IBKR: {e}")
        return False


@callback(
    Output("realtime-updates-store", "data"),
    Input("realtime-updates-store", "data"),
    prevent_initial_call=True,
)
def handle_realtime_updates(data):
    """Handle real-time WebSocket updates and trigger UI refresh."""
    if data:
        update_type = data.get("type")
        logger.info(f"Received real-time update: {update_type}")

        # Trigger a refresh of the relevant data
        # This will be handled by the existing refresh mechanism
        return data
    return None


@callback(
    Output("ibkr-status-store", "data"),
    Input("ibkr-status-interval", "n_intervals"),
    prevent_initial_call=False,
)
def poll_ibkr_status(n):
    """Poll the backend for IBKR TWS/Gateway reachability + data freshness."""
    try:
        resp = requests.get(f"{API_BASE_URL}/health/ibkr", timeout=5)
        if resp.status_code == 200:
            return resp.json()
    except Exception:
        pass
    return {"ibkr_reachable": False, "message": "Backend not reachable"}


def _format_age(seconds):
    """Human-readable age string."""
    if seconds is None:
        return "no data"
    seconds = int(seconds)
    if seconds < 60:
        return f"{seconds}s ago"
    if seconds < 3600:
        return f"{seconds // 60}m ago"
    if seconds < 86400:
        return f"{seconds // 3600}h {(seconds % 3600) // 60}m ago"
    return f"{seconds // 86400}d ago"


@callback(
    [
        Output("status-indicator", "className"),
        Output("connection-status-text", "children"),
        Output("ibkr-warning-banner", "children"),
        Output("ibkr-warning-banner", "style"),
    ],
    Input("ibkr-status-store", "data"),
)
def update_ibkr_status_ui(status_data):
    """Update the header indicator, warning banner, and data freshness based on IBKR status."""
    if not status_data:
        return (
            "status-indicator disconnected",
            "Checking…",
            [],
            {"display": "none"},
        )

    reachable = status_data.get("ibkr_reachable", False)
    host = status_data.get("host", "127.0.0.1")
    port = status_data.get("port", 7497)
    freshness = status_data.get("data_freshness", {})
    any_stale = status_data.get("any_stale", False)

    # Build freshness summary chips
    freshness_chips = []
    for label in ["positions", "account", "pnl"]:
        info = freshness.get(label, {})
        age_sec = info.get("age_seconds")
        stale = info.get("stale", True)
        age_text = _format_age(age_sec)
        freshness_chips.append(
            html.Span(
                f"{label} {age_text}",
                className="chip",
                style={"color": RED if stale else GREEN, "marginLeft": "0.5rem"},
            )
        )

    if reachable and not any_stale:
        return (
            "status-indicator connected",
            html.Span(
                [
                    "IBKR Connected",
                    *freshness_chips,
                ]
            ),
            [],
            {"display": "none"},
        )
    elif reachable and any_stale:
        banner = dbc.Alert(
            children=[
                html.Div(
                    [
                        html.Strong("Portfolio data is stale "),
                        html.Span(
                            "— IBKR is connected but some data hasn't been refreshed recently. "
                            "Click Refresh to pull fresh data.",
                        ),
                    ],
                ),
            ],
            color="info",
            dismissable=True,
            is_open=True,
        )
        return (
            "status-indicator connected",
            html.Span(
                [
                    "IBKR Connected",
                    *freshness_chips,
                ]
            ),
            [banner],
            {"display": "block"},
        )
    else:
        banner = dbc.Alert(
            children=[
                html.Div(
                    [
                        html.Strong("IBKR TWS/Gateway is not running "),
                        html.Span(
                            f"— cannot reach {host}:{port}. "
                            "Start TWS or IB Gateway to enable live data, order execution, and real-time updates.",
                        ),
                    ],
                ),
            ],
            color="warning",
            dismissable=True,
            is_open=True,
        )
        return (
            "status-indicator disconnected",
            html.Span(
                [
                    "IBKR Disconnected",
                    *freshness_chips,
                ]
            ),
            [banner],
            {"display": "block"},
        )


@callback(
    Output("ibkr-prev-reachable", "data"),
    Input("ibkr-status-store", "data"),
    State("ibkr-prev-reachable", "data"),
    prevent_initial_call=True,
)
def track_ibkr_reconnection(status_data, prev_reachable):
    """Track IBKR connection state. Returns True when currently reachable."""
    if not status_data:
        return False
    return status_data.get("ibkr_reachable", False)


@callback(
    [
        Output("portfolio-data-store", "data"),
        Output("last-update-store", "data"),
    ],
    [
        Input("refresh-btn", "n_clicks"),
        Input("auto-refresh-interval", "n_intervals"),
        Input("realtime-updates-store", "data"),
        Input("ibkr-status-store", "data"),
        Input("display-currency", "value"),
    ],
    [
        State("flex-data-store", "data"),
        State("ibkr-prev-reachable", "data"),
        State("auto-refresh-settings", "data"),
    ],
    prevent_initial_call=False,
)
def refresh_data(
    n_clicks,
    n_intervals,
    realtime_update,
    ibkr_status,
    display_ccy,
    flex_data,
    prev_reachable,
    auto_refresh_settings,
):
    """Refresh portfolio data (runs in background to avoid UI blocking).

    Triggers:
    - Manual refresh button
    - Auto-refresh interval (configurable: 1, 5, 15, 30 min)
    - Real-time WebSocket updates
    - IBKR reconnection (was unreachable, now reachable) with stale data
    """
    ctx = dash.callback_context
    trigger_id = ctx.triggered[0]["prop_id"].split(".")[0] if ctx.triggered else None

    # Check if auto-refresh is enabled
    auto_refresh_enabled = (
        auto_refresh_settings.get("enabled", True) if auto_refresh_settings else True
    )

    should_fetch_from_ibkr = False

    if trigger_id == "realtime-updates-store" and realtime_update:
        logger.info(f"Real-time update received: {realtime_update.get('type')}")

    elif trigger_id == "refresh-btn":
        # Manual refresh always triggers
        if n_clicks:
            logger.info("Manual refresh triggered - fetching fresh data from IBKR…")
            should_fetch_from_ibkr = True

    elif trigger_id == "auto-refresh-interval":
        # Auto-refresh only if enabled
        if auto_refresh_enabled and n_intervals:
            logger.info(f"Auto-refresh triggered (interval {n_intervals})…")
            should_fetch_from_ibkr = True

    elif trigger_id == "ibkr-status-store" and ibkr_status:
        now_reachable = ibkr_status.get("ibkr_reachable", False)
        any_stale = ibkr_status.get("any_stale", False)
        was_reachable = bool(prev_reachable)

        if now_reachable and not was_reachable and any_stale:
            logger.info(
                "IBKR reconnected with stale data — auto-refreshing portfolio data…"
            )
            should_fetch_from_ibkr = True
        elif now_reachable and any_stale and n_intervals and n_intervals <= 1:
            logger.info("IBKR reachable on startup with stale data — auto-refreshing…")
            should_fetch_from_ibkr = True

    if should_fetch_from_ibkr:
        fetch_fresh_data_from_ibkr()
        import time

        time.sleep(0.5)

    display_ccy = display_ccy or DEFAULT_DISPLAY_CURRENCY
    db_data = fetch_db_data(display_ccy)

    combined_data = {
        "flex": flex_data,
        "db": db_data,
        "ccy": display_ccy,  # currency of every converted amount in "db"
    }

    update_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Let clientside callback handle the loading indicator
    return combined_data, update_time


@callback(
    [
        Output("flex-data-store", "data"),
        Output("flex-toast", "children"),
        Output("flex-toast", "is_open"),
        Output("flex-toast", "icon"),
    ],
    Input("fetch-flex-btn", "n_clicks"),
    prevent_initial_call=True,
)
def fetch_flex_query_on_demand(n_clicks):
    """Fetch ALL configured Flex Query reports when button is clicked."""
    if not n_clicks:
        return None, "", False, "info"

    flex_data = fetch_flex_data()

    if flex_data and flex_data.get("blocked"):
        return dash.no_update, f"⏸ {flex_data['blocked']}", True, "warning"

    if flex_data:
        # Handle new multi-report response format
        successful = flex_data.get("successful", 0)
        total = flex_data.get("total_queries", 0)
        db_stats = flex_data.get("database", {})

        # Build summary message with database import stats
        imported = db_stats.get("new_trades_imported", 0)
        skipped = db_stats.get("duplicates_skipped", 0)

        if imported > 0:
            msg = f"✓ Fetched {successful}/{total} reports! 📊 {imported} new trades imported to DB"
            if skipped > 0:
                msg += f" ({skipped} duplicates skipped)"
        elif skipped > 0:
            msg = f"✓ Fetched {successful}/{total} reports. No new trades ({skipped} already in DB)"
        else:
            msg = f"✓ Fetched {successful}/{total} reports!"

        return flex_data, msg, True, "success"
    else:
        return (
            None,
            "✗ Failed to fetch Flex Query data. Check backend logs.",
            True,
            "danger",
        )


@callback(
    Output("flex-fetch-status", "children"),
    [Input("ibkr-status-interval", "n_intervals"), Input("flex-data-store", "data")],
)
def update_flex_fetch_status(_n, _flex):
    """Header line: last Flex fetch and the next scheduled one (our API, not IBKR)."""
    try:
        resp = requests.get(f"{API_BASE_URL}/data-health/flex-fetch", timeout=5)
        if resp.status_code == 200:
            return flex_fetch_badge_text(resp.json())
    except Exception as e:
        logger.debug(f"Flex fetch status unavailable: {e}")
    return ""


@callback(Output("last-update-text", "children"), Input("last-update-store", "data"))
def update_last_update_text(update_time):
    """Update the last update text."""
    if update_time:
        return f"Last updated: {update_time}"
    return ""


@callback(
    [
        Output("auto-refresh-status", "children"),
        Output("auto-refresh-settings", "data"),
        Output("auto-refresh-interval", "interval"),
    ],
    [Input("auto-refresh-interval", "n_intervals")],
    [State("auto-refresh-settings", "data")],
    prevent_initial_call=False,
)
def manage_auto_refresh(n_intervals, settings):
    """Manage auto-refresh interval and display status."""
    if not settings:
        settings = {"enabled": True, "interval_minutes": 5}

    enabled = settings.get("enabled", True)
    interval = settings.get("interval_minutes", 5)

    # Calculate next refresh time
    if n_intervals and enabled:
        next_refresh = interval - (n_intervals % interval)
        status = f"Auto-refresh in {next_refresh} min"
    elif enabled:
        status = f"Auto-refresh every {interval} min"
    else:
        status = "Auto-refresh disabled"

    interval_ms = interval * 60 * 1000
    return status, settings, interval_ms


@callback(
    Output("auto-refresh-settings", "data", allow_duplicate=True),
    Input("auto-refresh-toggle", "n_clicks"),
    Input("auto-refresh-interval-dropdown", "value"),
    State("auto-refresh-settings", "data"),
    prevent_initial_call=True,
)
def update_auto_refresh_settings(n_clicks, interval_value, current_settings):
    """Update auto-refresh settings from UI controls."""
    if not current_settings:
        current_settings = {"enabled": True, "interval_minutes": 5}

    ctx = dash.callback_context
    if not ctx.triggered:
        return current_settings

    trigger_id = ctx.triggered[0]["prop_id"].split(".")[0]

    if trigger_id == "auto-refresh-toggle":
        current_settings["enabled"] = not current_settings.get("enabled", True)
    elif trigger_id == "auto-refresh-interval-dropdown" and interval_value:
        current_settings["interval_minutes"] = int(interval_value)

    return current_settings


@callback(
    [
        Output("performance-date-range-store", "data"),
        Output("performance-date-picker", "start_date"),
        Output("performance-date-picker", "end_date"),
    ],
    [
        Input("date-range-1w", "n_clicks"),
        Input("date-range-1m", "n_clicks"),
        Input("date-range-6m", "n_clicks"),
        Input("date-range-12m", "n_clicks"),
        Input("date-range-all", "n_clicks"),
        Input("apply-date-range", "n_clicks"),
    ],
    [
        State("performance-date-picker", "start_date"),
        State("performance-date-picker", "end_date"),
    ],
    prevent_initial_call=True,
)
def update_performance_date_range(
    btn_1w, btn_1m, btn_6m, btn_12m, btn_all, btn_apply, picker_start, picker_end
):
    """Update performance date range based on button clicks or date picker."""
    from datetime import datetime, timedelta

    ctx = dash.callback_context
    if not ctx.triggered:
        return {"start_date": None, "end_date": None}, None, None

    trigger_id = ctx.triggered[0]["prop_id"].split(".")[0]
    today = datetime.now()

    if trigger_id == "date-range-1w":
        start_date = (today - timedelta(days=7)).strftime("%Y-%m-%d")
        end_date = today.strftime("%Y-%m-%d")
    elif trigger_id == "date-range-1m":
        start_date = (today - timedelta(days=30)).strftime("%Y-%m-%d")
        end_date = today.strftime("%Y-%m-%d")
    elif trigger_id == "date-range-6m":
        start_date = (today - timedelta(days=180)).strftime("%Y-%m-%d")
        end_date = today.strftime("%Y-%m-%d")
    elif trigger_id == "date-range-12m":
        start_date = (today - timedelta(days=365)).strftime("%Y-%m-%d")
        end_date = today.strftime("%Y-%m-%d")
    elif trigger_id == "date-range-all":
        start_date = None
        end_date = None
    elif trigger_id == "apply-date-range":
        # Use dates from date picker
        start_date = picker_start
        end_date = picker_end
    else:
        return {"start_date": None, "end_date": None}, picker_start, picker_end

    logger.info(f"Date range updated: {trigger_id} -> {start_date} to {end_date}")

    # Update date picker to match selected range
    return {"start_date": start_date, "end_date": end_date}, start_date, end_date


@callback(
    Output("summary-metrics-row", "children"),
    [Input("portfolio-data-store", "data"), Input("flex-data-store", "data")],
)
def update_summary_metrics(data, flex_store):
    """Update the summary metrics cards."""
    if not data and not flex_store:
        return []

    data = data or {}

    # Use flex from dedicated store if available, otherwise from alpha_research.portfolio store
    flex = flex_store or data.get("flex") or {}
    db = data.get("db") or {}
    account = db.get("account") or {}
    ccy = data.get("ccy") or DEFAULT_DISPLAY_CURRENCY

    # Account values come converted to the display currency; the raw Flex summary
    # is in the base currency, so it is only a fallback in the default currency
    flex_summary = flex.get("summary", {}) if ccy == DEFAULT_DISPLAY_CURRENCY else {}
    net_liq = account.get("net_liquidation") or flex_summary.get("net_liquidation")
    total_cash = account.get("total_cash_value") or flex_summary.get("total_cash")
    total_positions = flex.get("summary", {}).get("total_positions") or len(
        db.get("positions", [])
    )

    # Calculate P&L
    pnl_history = db.get("pnl_history", [])
    if pnl_history:
        latest_pnl = pnl_history[0]
        total_pnl = latest_pnl.get("total_pnl", 0) or 0
    else:
        total_pnl = 0

    # Format values
    def format_currency(val):
        return fmt_money(val, ccy)

    provenance = db.get("provenance") or {}
    account_label = provenance.get("account")

    return [
        dbc.Col(
            [
                create_metric_card(
                    "Net Liquidation",
                    format_currency(net_liq),
                    value_class="neutral",
                    caption=account_label,
                )
            ],
            xs=12,
            sm=6,
            md=3,
        ),
        dbc.Col(
            [
                create_metric_card(
                    "Total Cash",
                    format_currency(total_cash),
                    value_class="neutral",
                    caption=account_label,
                )
            ],
            xs=12,
            sm=6,
            md=3,
        ),
        dbc.Col(
            [
                create_metric_card(
                    "Total P&L",
                    format_currency(total_pnl),
                    value_class="positive"
                    if total_pnl > 0
                    else "negative"
                    if total_pnl < 0
                    else "neutral",
                    caption=provenance.get("pnl_history"),
                )
            ],
            xs=12,
            sm=6,
            md=3,
        ),
        dbc.Col(
            [
                create_metric_card(
                    "Positions",
                    str(total_positions),
                    value_class="neutral",
                    caption=provenance.get("positions"),
                )
            ],
            xs=12,
            sm=6,
            md=3,
        ),
    ]


@callback(
    Output("market-refresh-interval", "disabled"),
    Input("main-tabs", "active_tab"),
)
def toggle_market_refresh(active_tab):
    """Enable market data auto-refresh only when Markets tab is active."""
    return active_tab != "markets"


@callback(
    Output("market-data-store", "data"),
    [Input("main-tabs", "active_tab"), Input("market-refresh-interval", "n_intervals")],
)
def fetch_market_data(active_tab, n_intervals):
    """Fetch cross-asset market data when Markets tab is active."""
    logger.info(f"fetch_market_data: tab={active_tab}, n_intervals={n_intervals}")
    if active_tab != "markets":
        return dash.no_update

    try:
        resp = requests.get(f"{API_BASE_URL}/market/overview", timeout=15)
        if resp.status_code == 200:
            return resp.json()
        else:
            logger.warning(f"Market overview API returned {resp.status_code}")
    except Exception as e:
        logger.error(f"Error fetching market data: {e}")
    return None


@callback(
    Output("mover-news-store", "data"),
    [Input("main-tabs", "active_tab"), Input("market-refresh-interval", "n_intervals")],
)
def fetch_mover_news(active_tab, n_intervals):
    """Fetch mover news with LLM summary when Markets tab is active."""
    if active_tab != "markets":
        return dash.no_update

    try:
        # Fetch mover news (this may take longer due to IBKR news + LLM)
        resp = requests.get(f"{API_BASE_URL}/market/mover-news", timeout=60)
        if resp.status_code == 200:
            return resp.json()
        else:
            logger.warning(f"Mover news API returned {resp.status_code}")
    except Exception as e:
        logger.error(f"Error fetching mover news: {e}")
    return None


@callback(
    Output("data-catalog-store", "data"),
    Input("main-tabs", "active_tab"),
    prevent_initial_call=True,
)
def fetch_data_catalog(active_tab):
    """Fetch data catalog when Data tab is active."""
    if active_tab != "data":
        return dash.no_update
    try:
        resp = requests.get(f"{API_BASE_URL}/data/catalog", timeout=15)
        if resp.status_code == 200:
            return resp.json()
    except Exception as e:
        logger.error(f"Error fetching data catalog: {e}")
    return {}


@callback(
    Output("source-status-store", "data"),
    Input("main-tabs", "active_tab"),
    prevent_initial_call=True,
)
def fetch_source_status(active_tab):
    """Fetch data source status when Data tab is active."""
    if active_tab != "data":
        return dash.no_update
    try:
        resp = requests.get(f"{API_BASE_URL}/market/source-status", timeout=10)
        if resp.status_code == 200:
            return resp.json()
    except Exception as e:
        logger.error(f"Error fetching source status: {e}")
    return {}


@callback(
    Output("strategy-monitor-store", "data"),
    Input("main-tabs", "active_tab"),
    prevent_initial_call=True,
)
def fetch_strategy_monitor(active_tab):
    """Fetch strategy monitor data when Strategy tab is active."""
    if active_tab != "strategy":
        return dash.no_update
    try:
        resp = requests.get(f"{API_BASE_URL}/execution/strategy-monitor", timeout=15)
        if resp.status_code == 200:
            return resp.json()
    except Exception as e:
        logger.error(f"Error fetching strategy monitor: {e}")
    return {}


@callback(
    Output("data-health-store", "data"),
    Input("main-tabs", "active_tab"),
    prevent_initial_call=True,
)
def fetch_data_health(active_tab):
    """Fetch Flex fetch status and reconciliation runs for the Data Health tab."""
    if active_tab != "data-health":
        return dash.no_update
    out = {}
    for key, path in (
        ("flex_fetch", "data-health/flex-fetch"),
        ("reconciliation", "data-health/reconciliation"),
    ):
        try:
            resp = requests.get(f"{API_BASE_URL}/{path}", timeout=10)
            if resp.status_code == 200:
                out[key] = resp.json()
        except Exception as e:
            logger.error(f"Error fetching {path}: {e}")
    return out


@callback(
    Output("ideas-store", "data"),
    Input("main-tabs", "active_tab"),
    prevent_initial_call=True,
)
def fetch_ideas(active_tab):
    """Fetch the idea pool each time the Ideas tab is opened (always current)."""
    if active_tab != "ideas":
        return dash.no_update
    try:
        resp = requests.get(f"{API_BASE_URL}/ideas", timeout=10)
        if resp.status_code == 200:
            return resp.json()
    except Exception as e:
        logger.error(f"Error fetching ideas: {e}")
    return {}


# Stores that may re-render each self-contained tab (see render_tab_content)
_TAB_STORES = {
    "markets": ("market-data-store", "mover-news-store"),
    "data": ("data-catalog-store", "source-status-store"),
    "strategy": ("strategy-monitor-store",),
    "data-health": ("data-health-store",),
    "ideas": ("ideas-store",),
}


@callback(
    Output("tab-content", "children"),
    [
        Input("main-tabs", "active_tab"),
        Input("portfolio-data-store", "data"),
        Input("flex-data-store", "data"),
        Input("performance-date-range-store", "data"),
        Input("market-data-store", "data"),
        Input("mover-news-store", "data"),
        Input("data-catalog-store", "data"),
        Input("strategy-monitor-store", "data"),
        Input("source-status-store", "data"),
        Input("data-health-store", "data"),
        Input("ideas-store", "data"),
    ],
    State("hist-chart-state", "data"),
)
def render_tab_content(
    active_tab,
    data,
    flex_store,
    date_range,
    market_data,
    mover_news_data,
    catalog_data,
    strategy_data,
    source_status,
    data_health=None,
    ideas_data=None,
    hist_state=None,
):
    """Render content based on active tab."""
    # Tabs fed by their own store re-render only on a tab switch or when that store
    # changes: the portfolio stores refresh on a timer, and rebuilding these tabs would
    # wipe form messages, an expanded chart, or the Ideas table's filter and open idea.
    own_stores = _TAB_STORES.get(active_tab)
    if own_stores is not None and ctx.triggered_id not in (
        None,
        "main-tabs",
        *own_stores,
    ):
        return dash.no_update

    if active_tab == "markets":
        if market_data:
            # an open history chart is redrawn into the rebuilt tab (15 s refresh)
            return build_markets_layout(
                market_data, mover_news_data, historical=historical_chart(hist_state)
            )
        return html.Div(
            [
                dbc.Spinner(color="primary"),
                html.P("Loading market data…", className="mt-3"),
            ],
            className="empty-state",
        )

    if active_tab == "data":
        return build_data_manager_layout(catalog_data or {}, source_status or {})

    if active_tab == "strategy":
        return build_strategy_monitor_layout(strategy_data or {})

    if active_tab == "ideas":
        if ideas_data is None:
            return html.Div(dbc.Spinner(color="primary"), className="empty-state")
        return build_ideas_layout(ideas_data)

    if active_tab == "data-health":
        data_health = data_health or {}
        return build_data_health_layout(
            data_health.get("reconciliation") or {}, data_health.get("flex_fetch")
        )

    # Merge flex data from dedicated store into data for tab functions
    data = data or {"flex": None, "db": {}}
    if flex_store:
        data["flex"] = flex_store

    # Extract date range for performance tab
    start_date = date_range.get("start_date") if date_range else None
    end_date = date_range.get("end_date") if date_range else None

    # Log date range changes for debugging
    if active_tab == "performance":
        logger.info(
            f"Rendering performance tab with date range: {start_date} to {end_date}"
        )

    # Check if we have any meaningful data
    db_data = data.get("db") or {}
    flex_data = data.get("flex") or {}
    has_positions = bool(db_data.get("positions") or flex_data.get("positions"))
    has_pnl = bool(db_data.get("pnl_history") or db_data.get("performance"))
    has_account = bool(db_data.get("account"))
    has_any_data = has_positions or has_pnl or has_account or bool(flex_data)

    if not has_any_data:
        return html.Div(
            [
                html.I(className="fas fa-chart-pie empty-state-icon"),
                html.H4("No portfolio data loaded"),
                html.P(
                    "Click 'Refresh' to load from database, or 'Fetch Flex Query' to retrieve from IBKR."
                ),
            ],
            className="empty-state",
        )

    if active_tab == "portfolio":
        return create_portfolio_tab(data)
    elif active_tab == "performance":
        return create_performance_tab(data, start_date=start_date, end_date=end_date)
    elif active_tab == "positions":
        return create_positions_tab(data)
    elif active_tab == "history":
        return create_history_tab(data)

    return html.Div("Select a tab")


# ---------------------------------------------------------------------------
# Click-to-expand historical chart
# ---------------------------------------------------------------------------

_HIST_PERIODS = [
    ("1M", 30),
    ("3M", 90),
    ("6M", 180),
    ("1Y", 365),
]

_HIST_CHART_LAYOUT = dict(
    margin=dict(t=40, b=40, l=56, r=20),
    hovermode="x unified",
    height=350,
)


@callback(
    Output("hist-chart-state", "data"),
    Input({"type": "instrument-name", "index": ALL}, "n_clicks"),
    Input({"type": "hist-period-btn", "index": ALL}, "n_clicks"),
    Input({"type": "hist-close-btn", "index": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def select_historical_chart(_names, _periods, _closes):
    """Which instrument / period the expanded chart shows (None = closed).

    Kept in a store outside the Markets tab so the chart survives the tab's 15 s
    refresh; inserting new buttons fires this with n_clicks None/0, which is ignored.
    """
    trig = ctx.triggered_id
    if not trig or not ctx.triggered[0].get("value"):
        return dash.no_update
    if trig["type"] == "hist-close-btn":
        return None
    if trig["type"] == "hist-period-btn":
        ticker, days = trig["index"].rsplit("_", 1)
        return {"ticker": ticker, "days": int(days)}
    return {"ticker": trig["index"], "days": 365}


@callback(
    Output("historical-chart-container", "children"),
    Input("hist-chart-state", "data"),
    prevent_initial_call=True,
)
def render_historical_chart(state):
    """Redraw the expanded chart when an instrument, period or Close is clicked."""
    return historical_chart(state)


def historical_chart(state):
    """The expanded history chart for ``{ticker, days}``, or None when closed."""
    if not state or not state.get("ticker"):
        return None
    ticker, days = state["ticker"], state.get("days", 365)
    label = next((lbl for lbl, d in _HIST_PERIODS if d == days), f"{days}d")

    try:
        resp = requests.get(
            f"{API_BASE_URL}/market/historical/{ticker}",
            params={"days": days},
            timeout=30,
        )
        if resp.status_code != 200:
            return html.P(
                f"Could not load history for {ticker}", className="note text-neg"
            )
        payload = resp.json()
        points = payload.get("data") or []
        if not points:
            return html.P(f"No historical data for {ticker}", className="note")

        dates = [p["date"] for p in points]
        closes = [p["close"] for p in points]

        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=dates,
                y=closes,
                mode="lines",
                line=dict(color=BLUE, width=2),
                hovertemplate="%{x}<br>%{y:,.4f}<extra></extra>",
                name=ticker,
            )
        )
        fig.update_layout(**_HIST_CHART_LAYOUT, title=f"{ticker} — {label} history")

        period_buttons = [
            dbc.Button(
                lbl,
                id={"type": "hist-period-btn", "index": f"{ticker}_{d}"},
                n_clicks=0,
                size="sm",
                color="secondary",
                outline=True,
                active=d == days,
            )
            for lbl, d in _HIST_PERIODS
        ]

        return html.Div(
            [
                html.Div(
                    [
                        html.Div(period_buttons, className="segmented"),
                        dbc.Button(
                            "Close",
                            id={"type": "hist-close-btn", "index": ticker},
                            n_clicks=0,
                            size="sm",
                            className="btn-ghost ms-auto",
                        ),
                    ],
                    className="d-flex align-items-center mb-2",
                ),
                dcc.Graph(figure=fig, config=GRAPH_CONFIG),
            ],
            className="data-card",
        )

    except Exception as e:
        logger.error(f"Historical chart error for {ticker}: {e}")
        return html.P(f"Error loading chart: {e}", className="note text-neg")


# ---------------------------------------------------------------------------
# Data Manager callbacks
# ---------------------------------------------------------------------------


@callback(
    Output("data-pull-status", "children"),
    Input("data-pull-btn", "n_clicks"),
    [
        State("data-source-select", "value"),
        State("data-asset-select", "value"),
        State("data-tickers-input", "value"),
        State("data-start-date", "date"),
        State("data-end-date", "date"),
    ],
    prevent_initial_call=True,
)
def trigger_data_pull(n_clicks, source, asset_class, tickers_str, start_date, end_date):
    """POST to /api/data/pull and show job status."""
    if not n_clicks or not source or not asset_class:
        return dash.no_update

    tickers = [t.strip() for t in (tickers_str or "").split(",") if t.strip()]
    if not tickers:
        return html.P("Enter at least one ticker", className="note text-neg")

    try:
        resp = requests.post(
            f"{API_BASE_URL}/data/pull",
            json={
                "source": source,
                "asset_class": asset_class,
                "tickers": tickers,
                "start_date": start_date or "2023-01-01",
                "end_date": end_date or datetime.utcnow().strftime("%Y-%m-%d"),
            },
            timeout=10,
        )
        if resp.status_code == 200:
            data = resp.json()
            return html.P(
                f"Job {data.get('job_id')} started — status: {data.get('status')}",
                className="note text-pos",
            )
        return html.P(f"Error: {resp.status_code}", className="note text-neg")
    except Exception as e:
        return html.P(f"Request failed: {e}", className="note text-neg")


@callback(
    Output("data-update-all-status", "children"),
    Input("data-update-all-btn", "n_clicks"),
    prevent_initial_call=True,
)
def trigger_update_all(n_clicks):
    """POST to /api/data/update-all."""
    if not n_clicks:
        return dash.no_update
    try:
        resp = requests.post(f"{API_BASE_URL}/data/update-all", timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            return html.P(
                f"Update job {data.get('job_id')} started", className="note text-pos"
            )
        return html.P(f"Error: {resp.status_code}", className="note text-neg")
    except Exception as e:
        return html.P(f"Request failed: {e}", className="note text-neg")


@callback(
    Output("data-preview-container", "children"),
    Input("data-preview-btn", "n_clicks"),
    [
        State("data-preview-asset", "value"),
        State("data-preview-tickers", "value"),
        State("data-preview-start", "date"),
        State("data-preview-end", "date"),
    ],
    prevent_initial_call=True,
)
def render_data_preview(n_clicks, asset_class, tickers_str, start_date, end_date):
    """Fetch and display stored data."""
    if not n_clicks or not asset_class:
        return dash.no_update

    params = {"asset_class": asset_class, "limit": 500}
    if tickers_str:
        params["tickers"] = tickers_str
    if start_date:
        params["start"] = start_date
    if end_date:
        params["end"] = end_date

    try:
        resp = requests.get(f"{API_BASE_URL}/data/query", params=params, timeout=30)
        if resp.status_code != 200:
            return html.P(f"Query error: {resp.status_code}", className="note text-neg")

        payload = resp.json()
        rows = payload.get("rows", [])
        total = payload.get("total", 0)

        if not rows:
            return html.P("No data found for this query.", className="note")

        df = pd.DataFrame(rows)
        value_col = "close" if "close" in df.columns else "value"
        id_col = "ticker" if "ticker" in df.columns else "series_id"

        fig = go.Figure()
        for name, grp in df.groupby(id_col):
            fig.add_trace(
                go.Scatter(
                    x=grp["date"],
                    y=grp[value_col],
                    mode="lines",
                    name=str(name),
                    hovertemplate=f"<b>{name}</b><br>%{{x}}<br>%{{y:,.4f}}<extra></extra>",
                )
            )
        fig.update_layout(
            margin=dict(t=30, b=40, l=56, r=20),
            hovermode="x unified",
            height=350,
            legend=dict(xanchor="left", x=0),
        )

        preview_cols = list(df.columns)
        table_header = [html.Thead(html.Tr([html.Th(c) for c in preview_cols]))]
        table_rows = []
        for _, row in df.tail(20).iterrows():
            table_rows.append(
                html.Tr(
                    [
                        html.Td(
                            str(row[c]) if row[c] is not None else "—",
                            className="num",
                        )
                        for c in preview_cols
                    ]
                )
            )

        return html.Div(
            [
                html.P(
                    f"Showing {min(len(rows), 500)} of {total} rows", className="note"
                ),
                dcc.Graph(figure=fig, config=GRAPH_CONFIG),
                html.Div(
                    dbc.Table(
                        table_header + [html.Tbody(table_rows)],
                        bordered=False,
                        hover=True,
                        size="sm",
                    ),
                    style={
                        "overflowX": "auto",
                        "maxHeight": "400px",
                        "overflowY": "auto",
                        "marginTop": "1rem",
                    },
                ),
            ]
        )

    except Exception as e:
        return html.P(f"Error: {e}", className="note text-neg")


def create_portfolio_tab(data):
    """Create portfolio overview tab."""
    flex = data.get("flex") or {}
    db = data.get("db") or {}
    ccy = data.get("ccy") or DEFAULT_DISPLAY_CURRENCY

    # Get positions (DB rows carry values converted to the display currency)
    positions = db.get("positions") or flex.get("positions") or []

    def display_value(pos):
        """NAV contribution in the display currency (futures: unrealized P&L).

        Falls back to the converted market value, then a local qty x price x
        multiplier when the API did not convert.
        """
        for key in ("nav_value_converted", "market_value_converted"):
            if pos.get(key) is not None:
                return pos[key]
        return pos.get("market_value") or pos.get("quantity", 0) * (
            pos.get("market_price") or 0
        ) * (pos.get("multiplier") or 1)

    # Create allocation chart
    if positions:
        # Group by asset type
        allocation_data = {}
        for pos in positions:
            sec_type = pos.get("sec_type", "OTHER")
            market_value = abs(display_value(pos))
            if sec_type in allocation_data:
                allocation_data[sec_type] += market_value
            else:
                allocation_data[sec_type] = market_value

        # Create pie chart
        fig_allocation = go.Figure(
            data=[
                go.Pie(
                    labels=list(allocation_data.keys()),
                    values=list(allocation_data.values()),
                    hole=0.6,
                    marker=dict(colors=SERIES[: len(allocation_data)]),
                    textinfo="label+percent",
                    textposition="outside",
                )
            ]
        )
        fig_allocation.update_layout(
            showlegend=False,
            margin=dict(t=20, b=20, l=20, r=20),
            height=300,
            annotations=[
                dict(
                    text=f"<b>{len(positions)}</b><br>Holdings",
                    x=0.5,
                    y=0.5,
                    font_size=14,
                    showarrow=False,
                )
            ],
        )
        allocation_chart = dcc.Graph(figure=fig_allocation, config=GRAPH_CONFIG)
    else:
        allocation_chart = html.Div(
            "No position data available", className="empty-state"
        )

    # Top holdings list
    top_holdings = sorted(
        [p for p in positions if p.get("quantity", 0) != 0],
        key=lambda x: abs(display_value(x)),
        reverse=True,
    )[:10]

    holdings_list = []
    for pos in top_holdings:
        symbol = pos.get("symbol", "N/A")
        qty = pos.get("quantity", 0)
        price = pos.get("market_price", 0) or 0
        local_ccy = pos.get("currency")
        value = display_value(pos)

        holdings_list.append(
            html.Div(
                [
                    html.Div(
                        [
                            html.Span(symbol, className="position-symbol"),
                            html.Span(
                                f" • {pos.get('sec_type', 'STK')}",
                                className="position-details",
                            ),
                        ]
                    ),
                    html.Div(
                        [
                            html.Span(
                                f"{qty:,.2f} @ {fmt_money(price, local_ccy)}",
                                className="position-details num",
                            ),
                            html.Span(
                                fmt_money(value, ccy), className="position-value"
                            ),
                        ]
                    ),
                ],
                className="position-row",
            )
        )

    # Account info from flex
    account_info = (
        html.Div(
            [
                html.Div(
                    [
                        html.Span("Account", className="kv-label"),
                        html.Span(flex.get("account_id", "N/A"), className="kv-value"),
                    ]
                ),
                html.Div(
                    [
                        html.Span("Period", className="kv-label"),
                        html.Span(
                            f"{flex.get('from_date', 'N/A')[:10] if flex.get('from_date') else 'N/A'} to {flex.get('to_date', 'N/A')[:10] if flex.get('to_date') else 'N/A'}",
                            className="kv-value",
                        ),
                    ]
                ),
            ],
            className="kv-grid",
        )
        if flex
        else html.P(
            "Fetch the Flex Query to show the account and statement period.",
            className="note",
        )
    )

    return html.Div(
        [
            dbc.Row(
                [
                    dbc.Col(
                        [
                            html.Div(
                                [
                                    html.H5(
                                        "Asset Allocation", className="section-title"
                                    ),
                                    allocation_chart,
                                ],
                                className="data-card",
                            ),
                        ],
                        md=5,
                    ),
                    dbc.Col(
                        [
                            html.Div(
                                [
                                    html.H5("Top Holdings", className="section-title"),
                                    html.Div(holdings_list)
                                    if holdings_list
                                    else html.P(
                                        "No holdings data", className="text-muted"
                                    ),
                                ],
                                className="data-card",
                            ),
                        ],
                        md=7,
                    ),
                ]
            ),
            dbc.Row(
                [
                    dbc.Col(
                        [
                            html.Div(
                                [
                                    html.H5(
                                        "Account Information", className="section-title"
                                    ),
                                    account_info,
                                ],
                                className="data-card",
                            ),
                        ]
                    ),
                ]
            ),
        ]
    )


def fetch_performance_analytics(start_date=None, end_date=None, ccy=None):
    """Fetch comprehensive performance analytics from dashboard.backend with optional date range.

    Args:
        start_date: Start date string in format 'YYYY-MM-DD' or None
        end_date: End date string in format 'YYYY-MM-DD' or None
    """
    try:
        params = {"ccy": ccy} if ccy else {}
        if start_date:
            # FastAPI expects ISO format datetime strings
            # Convert 'YYYY-MM-DD' to 'YYYY-MM-DDTHH:MM:SS' format
            if isinstance(start_date, str) and len(start_date) == 10:
                params["start_date"] = f"{start_date}T00:00:00"
            else:
                params["start_date"] = start_date
        if end_date:
            # FastAPI expects ISO format datetime strings
            if isinstance(end_date, str) and len(end_date) == 10:
                params["end_date"] = f"{end_date}T23:59:59"
            else:
                params["end_date"] = end_date

        logger.info(
            f"Fetching performance analytics with date range: {start_date} to {end_date}"
        )
        resp = requests.get(
            f"{API_BASE_URL}/performance/analytics", params=params, timeout=30
        )
        if resp.status_code == 200:
            result = resp.json()
            logger.info(
                f"Successfully fetched analytics: {result.get('data_points', 0)} data points"
            )
            return result
        else:
            logger.warning(
                f"Performance analytics API returned {resp.status_code}: {resp.text}"
            )
    except Exception as e:
        logger.error(f"Error fetching performance analytics: {e}", exc_info=True)
    return None


def create_performance_tab(data, start_date=None, end_date=None):
    """Create enhanced performance tab with metrics, charts, and benchmark comparison.

    Args:
        data: Portfolio data dictionary
        start_date: Optional start date string (YYYY-MM-DD) for filtering
        end_date: Optional end date string (YYYY-MM-DD) for filtering
    """
    db = data.get("db") or {}
    pnl_history = db.get("pnl_history") or []
    performance_data = db.get("performance") or []

    # Try to fetch comprehensive analytics from the new endpoint with date range
    ccy = data.get("ccy") or DEFAULT_DISPLAY_CURRENCY
    analytics = fetch_performance_analytics(
        start_date=start_date, end_date=end_date, ccy=ccy
    )

    # Check if we have any data at all
    has_any_data = bool(
        (
            analytics
            and (analytics.get("returns_series") or analytics.get("equity_series"))
        )
        or pnl_history
        or performance_data
    )

    if not has_any_data:
        return html.Div(
            [
                html.I(className="fas fa-chart-line empty-state-icon"),
                html.H4("No performance data available"),
                html.P("Historical P&L data will appear here once available."),
                html.P(
                    [
                        "Click 'Refresh' to fetch fresh data from IBKR TWS/Gateway, or ",
                        html.Br(),
                        "ensure you have PnL history records in the database.",
                    ],
                ),
            ],
            className="empty-state",
        )

    # Prepare data for charts
    df = pd.DataFrame(pnl_history) if pnl_history else pd.DataFrame()
    if not df.empty:
        # Handle mixed datetime formats (with and without microseconds)
        df["date"] = pd.to_datetime(df["date"], format="ISO8601", errors="coerce")
        # Drop any rows where date parsing failed
        df = df.dropna(subset=["date"])
        df = df.sort_values("date")
        # Cash-flow-adjusted daily returns:
        # Flex records (total_cash is NaN) → use total_pnl / prev_nav (excludes deposits)
        # Live-API records → fall back to NAV pct_change
        if "net_liquidation" in df.columns:
            prev_nav = df["net_liquidation"].shift(1)
            is_flex = (
                df["total_cash"].isna()
                if "total_cash" in df.columns
                else pd.Series(True, index=df.index)
            )
            pnl_return = (
                df["total_pnl"] / prev_nav
                if "total_pnl" in df.columns
                else pd.Series(dtype=float)
            )
            nav_return = df["net_liquidation"].pct_change()

            df["daily_return"] = nav_return
            if not pnl_return.empty:
                df.loc[is_flex, "daily_return"] = pnl_return[is_flex]
            df["cumulative_return"] = (1 + df["daily_return"].fillna(0)).cumprod() - 1

    # Extract metrics from analytics (always prefer fresh analytics over cached performance_data)
    # Analytics are recalculated based on date range, so they should always be used when available
    if analytics and not analytics.get("error"):
        sharpe = analytics.get("sharpe_ratio", 0) or 0
        sortino = analytics.get("sortino_ratio", 0) or 0
        max_dd = analytics.get("max_drawdown", 0) or 0
        volatility = analytics.get("volatility", 0) or 0
        total_return = analytics.get("total_return", 0) or 0
        annualized_return = analytics.get("annualized_return", 0) or 0
        logger.info(
            f"Using analytics metrics: Sharpe={sharpe:.2f}, Sortino={sortino:.2f}, Total Return={total_return:.2%}"
        )
    elif performance_data and len(performance_data) > 0:
        # Fallback to cached performance data if analytics not available
        latest = performance_data[0]
        sharpe = latest.get("sharpe_ratio", 0) or 0
        sortino = latest.get("sortino_ratio", 0) or 0
        max_dd = latest.get("max_drawdown", 0) or 0
        total_return = latest.get("cumulative_return", 0) or 0
        volatility = 0
        annualized_return = 0
        logger.warning("Using cached performance_data instead of fresh analytics")
    else:
        sharpe = sortino = max_dd = volatility = total_return = annualized_return = 0
        logger.warning("No performance metrics available")

    # =========================================================================
    # Metrics Cards Row
    # =========================================================================
    def format_metric(value, is_percent=False, is_ratio=False):
        if value is None:
            return "N/A"
        if is_percent:
            return f"{value * 100:.2f}%"
        if is_ratio:
            return f"{value:.2f}"
        return f"{value:.4f}"

    def metric_color(value, invert=False):
        if value is None:
            return "neutral"
        if invert:
            return "positive" if value < 0 else "negative" if value > 0 else "neutral"
        return "positive" if value > 0 else "negative" if value < 0 else "neutral"

    metrics_row = dbc.Row(
        [
            dbc.Col(
                [
                    create_metric_card(
                        "Sharpe Ratio",
                        format_metric(sharpe, is_ratio=True),
                        metric_color(sharpe),
                    )
                ],
                xs=6,
                sm=4,
                md=2,
            ),
            dbc.Col(
                [
                    create_metric_card(
                        "Sortino Ratio",
                        format_metric(sortino, is_ratio=True),
                        metric_color(sortino),
                    )
                ],
                xs=6,
                sm=4,
                md=2,
            ),
            dbc.Col(
                [
                    create_metric_card(
                        "Max Drawdown",
                        format_metric(max_dd, is_percent=True),
                        metric_color(max_dd, invert=True),
                    )
                ],
                xs=6,
                sm=4,
                md=2,
            ),
            dbc.Col(
                [
                    create_metric_card(
                        "Volatility",
                        format_metric(volatility, is_percent=True),
                        "neutral",
                    )
                ],
                xs=6,
                sm=4,
                md=2,
            ),
            dbc.Col(
                [
                    create_metric_card(
                        "Total Return",
                        format_metric(total_return, is_percent=True),
                        metric_color(total_return),
                    )
                ],
                xs=6,
                sm=4,
                md=2,
            ),
            dbc.Col(
                [
                    create_metric_card(
                        "Ann. Return",
                        format_metric(annualized_return, is_percent=True),
                        metric_color(annualized_return),
                    )
                ],
                xs=6,
                sm=4,
                md=2,
            ),
        ],
        className="mb-4",
    )

    # =========================================================================
    # Cumulative Returns Chart (Portfolio vs S&P 500)
    # =========================================================================
    fig_returns = go.Figure()

    has_portfolio_data = False
    has_benchmark_data = False

    portfolio_dates = []
    portfolio_cum_returns = []
    benchmark_dates = []
    benchmark_cum_returns = []

    # Try to get portfolio cumulative returns from analytics returns_series first
    if analytics and analytics.get("returns_series"):
        returns_series = analytics["returns_series"]
        if returns_series and len(returns_series) > 0:
            try:
                portfolio_dates = [
                    item.get("date") for item in returns_series if item.get("date")
                ]
                # Ensure we're using cumulative_return, not NAV or other values
                portfolio_cum_returns = [
                    item.get("cumulative_return", 0) * 100
                    for item in returns_series
                    if item.get("date")
                ]  # Convert to percentage

                if (
                    portfolio_dates
                    and portfolio_cum_returns
                    and len(portfolio_dates) == len(portfolio_cum_returns)
                ):
                    has_portfolio_data = True
            except Exception as e:
                logger.error(f"Error processing returns_series: {e}")

    # Get benchmark cumulative returns if available (from analytics which is recalculated with date range)
    if analytics and analytics.get("benchmark_comparison"):
        bc = analytics["benchmark_comparison"]
        # Check if there's an error in benchmark comparison
        if not bc.get("error") and bc.get("time_series"):
            ts = bc["time_series"]
            benchmark_dates = ts.get("dates", [])
            # Ensure we're using benchmark_cumulative (cumulative return), not price values
            benchmark_cum_returns = [
                r * 100 for r in ts.get("benchmark_cumulative", [])
            ]  # Convert to percentage

            if (
                benchmark_dates
                and benchmark_cum_returns
                and len(benchmark_dates) == len(benchmark_cum_returns)
            ):
                has_benchmark_data = True
                logger.info(
                    f"Benchmark data available: {len(benchmark_dates)} data points"
                )
            else:
                logger.warning(
                    f"Benchmark time series data incomplete: dates={len(benchmark_dates)}, returns={len(benchmark_cum_returns)}"
                )
        else:
            logger.warning(
                f"Benchmark comparison error or missing: {bc.get('error', 'No time_series data')}"
            )

    # Fallback: use pnl_history data if analytics doesn't have returns_series
    if not has_portfolio_data and not df.empty and "cumulative_return" in df.columns:
        portfolio_dates = df["date"].dt.strftime("%Y-%m-%d").tolist()
        portfolio_cum_returns = (df["cumulative_return"] * 100).tolist()
        has_portfolio_data = True

    # Plot portfolio cumulative returns
    if has_portfolio_data and portfolio_dates and portfolio_cum_returns:
        fig_returns.add_trace(
            go.Scatter(
                x=portfolio_dates,
                y=portfolio_cum_returns,
                mode="lines",
                name="Portfolio",
                line=dict(color=BLUE, width=2),
                fill="tozeroy",
                fillcolor=rgba(BLUE, 0.08),
            )
        )

    # Plot benchmark cumulative returns (S&P 500)
    if has_benchmark_data and benchmark_dates and benchmark_cum_returns:
        fig_returns.add_trace(
            go.Scatter(
                x=benchmark_dates,
                y=benchmark_cum_returns,
                mode="lines",
                name="S&P 500",
                line=dict(color=MUTED, width=1.5, dash="dash"),
            )
        )

    # If still no data, show empty chart with message
    if not has_portfolio_data:
        fig_returns.add_annotation(
            text="No return data available. Please fetch data from IBKR.",
            xref="paper",
            yref="paper",
            x=0.5,
            y=0.5,
            showarrow=False,
            font=dict(color=MUTED),
        )

    fig_returns.update_layout(
        yaxis=dict(ticksuffix="%", title="Cumulative return"),
        margin=dict(t=30, b=40, l=60, r=20),
        height=350,
        hovermode="x unified",
    )

    # =========================================================================
    # Returns Distribution Histogram
    # =========================================================================
    fig_dist = go.Figure()

    if analytics and analytics.get("distribution"):
        dist = analytics["distribution"]
        hist = dist.get("histogram", {})
        stats = dist.get("statistics", {})

        bins = hist.get("bins", [])
        counts = hist.get("counts", [])

        if bins and counts:
            fig_dist.add_trace(
                go.Bar(
                    x=[b * 100 for b in bins],  # Convert to percentage
                    y=counts,
                    name="Daily Returns",
                    marker_color=BLUE,
                    opacity=0.75,
                )
            )

            # Add VaR line
            var_95 = stats.get("var_95", 0)
            if var_95:
                fig_dist.add_vline(
                    x=var_95 * 100,
                    line_dash="dash",
                    line_color=RED,
                    annotation_text=f"VaR 95%: {var_95 * 100:.2f}%",
                    annotation_position="top right",
                    annotation_font_color=RED,
                )
    elif not df.empty and "daily_return" in df.columns:
        returns = df["daily_return"].dropna() * 100
        fig_dist.add_trace(
            go.Histogram(
                x=returns,
                nbinsx=50,
                name="Daily Returns",
                marker_color=BLUE,
                opacity=0.75,
            )
        )

    fig_dist.update_layout(
        xaxis=dict(ticksuffix="%", title="Daily return"),
        yaxis=dict(title="Frequency"),
        margin=dict(t=20, b=40, l=60, r=20),
        height=300,
        showlegend=False,
    )

    # =========================================================================
    # Net Liquidation / Equity Chart
    # =========================================================================
    fig_equity = go.Figure()

    if not df.empty and "net_liquidation" in df.columns:
        fig_equity.add_trace(
            go.Scatter(
                x=df["date"],
                y=df["net_liquidation"],
                mode="lines",
                name="Net Liquidation",
                line=dict(color=GREEN, width=2),
                fill="tozeroy",
                fillcolor=rgba(GREEN, 0.08),
            )
        )

    fig_equity.update_layout(
        yaxis=dict(tickprefix=f"{currency_symbol(ccy)} ", title="Account value"),
        margin=dict(t=20, b=40, l=60, r=20),
        height=300,
        hovermode="x unified",
    )

    # =========================================================================
    # Rolling Metrics Chart
    # =========================================================================
    fig_rolling = go.Figure()

    if analytics and analytics.get("rolling_metrics"):
        rm = analytics["rolling_metrics"]
        dates = rm.get("dates", [])
        rolling_sharpe = rm.get("rolling_sharpe", [])
        rolling_vol = rm.get("rolling_volatility", [])

        if dates and rolling_sharpe:
            fig_rolling.add_trace(
                go.Scatter(
                    x=dates,
                    y=rolling_sharpe,
                    mode="lines",
                    name="30-day rolling Sharpe",
                    line=dict(color=BLUE, width=2),
                    yaxis="y",
                    hovertemplate="<b>%{fullData.name}</b><br>Date: %{x}<br>Sharpe: %{y:.2f}<extra></extra>",
                )
            )

        if dates and rolling_vol:
            fig_rolling.add_trace(
                go.Scatter(
                    x=dates,
                    y=[v * 100 for v in rolling_vol],  # Convert to percentage
                    mode="lines",
                    name="30-day rolling volatility",
                    line=dict(color=AMBER, width=2, dash="dot"),
                    yaxis="y2",
                    hovertemplate="<b>%{fullData.name}</b><br>Date: %{x}<br>Volatility: %{y:.2f}%<extra></extra>",
                )
            )

    fig_rolling.update_layout(
        yaxis=dict(title=dict(text="Sharpe ratio", font=dict(color=BLUE))),
        yaxis2=dict(
            ticksuffix="%",
            title=dict(text="Volatility", font=dict(color=AMBER)),  # match line colour
            overlaying="y",
            side="right",
            showgrid=False,
        ),
        margin=dict(t=30, b=40, l=60, r=60),
        height=300,
        hovermode="x unified",
    )

    # =========================================================================
    # Benchmark Comparison Stats Card
    # =========================================================================
    benchmark_card = None
    if analytics and analytics.get("benchmark_comparison"):
        bc = analytics["benchmark_comparison"]
        if not bc.get("error"):
            alpha = bc.get("alpha", 0) or 0
            bench_ret = bc.get("benchmark_cumulative_return", 0) or 0

            def stat(label, text, color=TEXT):
                return html.Div(
                    [
                        html.Span(label, className="kv-label"),
                        html.Span(text, className="kv-value", style={"color": color}),
                    ]
                )

            benchmark_card = html.Div(
                [
                    html.H5(
                        "Benchmark Comparison (vs S&P 500)", className="section-title"
                    ),
                    html.Div(
                        [
                            stat("Beta", f"{bc.get('beta', 0):.2f}"),
                            stat("Alpha", f"{alpha * 100:.2f}%", signed_color(alpha)),
                            stat("Correlation", f"{bc.get('correlation', 0):.2f}"),
                            stat("Info ratio", f"{bc.get('information_ratio', 0):.2f}"),
                            stat(
                                "Tracking error",
                                f"{(bc.get('tracking_error', 0) or 0) * 100:.2f}%",
                            ),
                            stat(
                                "S&P 500 return",
                                f"{bench_ret * 100:.2f}%",
                                signed_color(bench_ret),
                            ),
                        ],
                        className="kv-grid",
                    ),
                ],
                className="data-card",
            )

    # =========================================================================
    # Date Range Controls
    # =========================================================================
    # Display current date range
    date_range_display = ""
    if start_date and end_date:
        date_range_display = f"Showing {start_date} to {end_date}"
    elif start_date:
        date_range_display = f"From {start_date}"
    elif end_date:
        date_range_display = f"Until {end_date}"
    else:
        date_range_display = "Showing all data"

    date_range_controls = html.Div(
        [
            html.Span("Range", className="form-label mb-0"),
            html.Div(
                [
                    dbc.Button(
                        label,
                        id=f"date-range-{label.lower()}",
                        size="sm",
                        outline=True,
                        color="secondary",
                    )
                    for label in ("1W", "1M", "6M", "12M", "All")
                ],
                className="segmented",
            ),
            html.Span("Custom", className="form-label mb-0 ms-2"),
            dcc.DatePickerRange(
                id="performance-date-picker",
                start_date=start_date,
                end_date=end_date,
                display_format="YYYY-MM-DD",
            ),
            dbc.Button("Apply", id="apply-date-range", size="sm", color="primary"),
            html.Span(date_range_display, className="ms-auto text-accent"),
        ],
        className="info-strip",
    )

    # =========================================================================
    # Assemble the Layout
    # =========================================================================
    # Determine chart title based on available data
    if has_benchmark_data:
        chart_title = "Cumulative Returns (Portfolio vs S&P 500)"
    elif has_portfolio_data:
        chart_title = "Cumulative Returns (Portfolio)"
    else:
        chart_title = "Cumulative Returns"

    def chart_card(title, fig, note=None):
        return html.Div(
            [
                html.H5(title, className="section-title"),
                html.P(note, className="note") if note else None,
                dcc.Graph(figure=fig, config=GRAPH_CONFIG),
            ],
            className="data-card",
        )

    has_rolling = bool(
        analytics
        and analytics.get("rolling_metrics")
        and analytics["rolling_metrics"].get("dates")
    )

    return html.Div(
        [
            date_range_controls,
            metrics_row,
            chart_card(
                chart_title,
                fig_returns,
                "Both lines show cumulative return (%) from the start of the period.",
            ),
            benchmark_card or html.Div(),
            dbc.Row(
                [
                    dbc.Col(chart_card("Returns Distribution", fig_dist), md=6),
                    dbc.Col(chart_card("Account Value Over Time", fig_equity), md=6),
                ]
            ),
            chart_card("Rolling Performance Metrics (30-Day)", fig_rolling)
            if has_rolling
            else html.Div(),
        ]
    )


def create_positions_tab(data):
    """Create detailed positions tab."""
    flex = data.get("flex") or {}
    db = data.get("db") or {}
    ccy = data.get("ccy") or DEFAULT_DISPLAY_CURRENCY

    # Determine data source (DB rows carry values converted to the display currency)
    positions = db.get("positions") or flex.get("positions") or []
    data_source = "Database" if db.get("positions") else "Flex Query"

    # Provenance of the holdings (X-Data-Label of /positions)
    as_of_label = (db.get("provenance") or {}).get("positions")

    if not positions:
        return html.Div(
            [
                html.I(className="fas fa-layer-group empty-state-icon"),
                html.H4("No positions found"),
                html.P("Your current positions will appear here."),
                html.P(
                    [
                        "Click 'Refresh' to fetch fresh data from IBKR TWS/Gateway, or ",
                        html.Br(),
                        "click 'Fetch Flex Query' to get historical positions from IBKR Flex Query.",
                    ],
                ),
            ],
            className="empty-state",
        )

    # Group by asset class
    positions_by_class = {}
    for pos in positions:
        sec_type = pos.get("sec_type", "OTHER")
        if sec_type not in positions_by_class:
            positions_by_class[sec_type] = []
        positions_by_class[sec_type].append(pos)

    sections = []
    for sec_type, pos_list in positions_by_class.items():
        # Create table for this asset class
        rows = []
        for pos in sorted(pos_list, key=lambda x: x.get("symbol", "")):
            symbol = pos.get("symbol", "N/A")
            qty = pos.get("quantity", 0)
            if qty == 0:
                continue

            price = pos.get("market_price", 0) or pos.get("avg_cost", 0) or 0
            value = pos.get("market_value") or (
                qty * price * (pos.get("multiplier") or 1)
            )
            currency = pos.get("currency") or "USD"
            # Display-currency NAV contribution and P&L (local if not converted)
            converted = pos.get("market_value_converted") is not None
            value_display = (
                pos.get("nav_value_converted", pos["market_value_converted"])
                if converted
                else value
            )
            value_ccy = ccy if converted else currency
            pnl = (
                pos.get("unrealized_pnl_converted")
                if converted
                else pos.get("unrealized_pnl")
            )  # Keep None if not present

            # Determine P&L display (handle None explicitly)
            if pnl is not None:
                pnl_display = fmt_money(pnl, value_ccy)
                pnl_color = signed_color(pnl)
            else:
                pnl_display = "N/A"
                pnl_color = MUTED

            rows.append(
                html.Tr(
                    [
                        html.Td(symbol, className="position-symbol"),
                        html.Td(f"{qty:,.4f}", className="num-r"),
                        html.Td(fmt_money(price, currency), className="num-r"),
                        html.Td(
                            fmt_money(value, currency) if value else "N/A",
                            className="num-r",
                        ),
                        html.Td(
                            fmt_money(value_display, value_ccy)
                            if value_display
                            else "N/A",
                            className="num-r",
                        ),
                        html.Td(
                            pnl_display, className="num-r", style={"color": pnl_color}
                        ),
                    ]
                )
            )

        if rows:
            table = html.Table(
                [
                    html.Thead(
                        html.Tr(
                            [
                                html.Th("Symbol"),
                                html.Th("Quantity", className="num-r"),
                                html.Th("Price", className="num-r"),
                                html.Th("Value (local)", className="num-r"),
                                html.Th(f"Value ({ccy})", className="num-r"),
                                html.Th(f"Unrealized P&L ({ccy})", className="num-r"),
                            ]
                        )
                    ),
                    html.Tbody(rows),
                ]
            )

            table_card = html.Div(
                [
                    html.H5(f"{sec_type} ({len(rows)})", className="section-title"),
                    html.Div(table, style={"overflowX": "auto"}),
                ],
                className="data-card",
            )

            sections.append(dbc.Col([table_card], xs=12))

    # Data source info at the top
    data_source_info = html.Div(
        [
            html.Span(["Data source ", html.Span(data_source, className="value")]),
            html.Span(["As of ", html.Span(as_of_label, className="value")])
            if as_of_label
            else None,
        ],
        className="info-strip",
    )

    return html.Div([data_source_info, dbc.Row(sections)])


def create_history_tab(data):
    """Create trade history tab."""
    flex = data.get("flex") or {}

    recent_trades = flex.get("recent_trades") or []

    if not recent_trades:
        return html.Div(
            [
                html.I(className="fas fa-clock-rotate-left empty-state-icon"),
                html.H4("No trade history available"),
                html.P(
                    "Your recent trades will appear here once you configure a Flex Query with trade data."
                ),
                html.P(
                    [
                        "To enable trade history:",
                        html.Br(),
                        "1. Log into IBKR Account Management",
                        html.Br(),
                        "2. Go to Performance & Reports → Flex Queries",
                        html.Br(),
                        "3. Create/Edit query to include 'Trades' section",
                    ],
                ),
            ],
            className="empty-state",
        )

    # Create trades table
    rows = []
    for trade in recent_trades:
        side = trade.get("side", "N/A")
        realized = trade.get("realized_pnl")

        rows.append(
            html.Tr(
                [
                    html.Td(
                        trade.get("trade_date", "N/A")[:10]
                        if trade.get("trade_date")
                        else "N/A",
                        className="num",
                    ),
                    html.Td(trade.get("symbol", "N/A"), className="position-symbol"),
                    html.Td(
                        side, className="text-pos" if side == "BUY" else "text-neg"
                    ),
                    html.Td(f"{trade.get('quantity', 0):,.2f}", className="num-r"),
                    html.Td(
                        fmt_money(trade.get("price", 0), trade.get("currency")),
                        className="num-r",
                    ),
                    html.Td(
                        fmt_money(trade.get("commission", 0), trade.get("currency")),
                        className="num-r text-dim",
                    ),
                    html.Td(
                        fmt_money(realized, trade.get("currency"))
                        if realized
                        else "N/A",
                        className="num-r",
                        style={"color": signed_color(realized)},
                    ),
                ]
            )
        )

    table = html.Table(
        [
            html.Thead(
                html.Tr(
                    [
                        html.Th("Date"),
                        html.Th("Symbol"),
                        html.Th("Side"),
                        html.Th("Qty", className="num-r"),
                        html.Th("Price", className="num-r"),
                        html.Th("Commission", className="num-r"),
                        html.Th("Realized P&L", className="num-r"),
                    ]
                )
            ),
            html.Tbody(rows),
        ]
    )

    return html.Div(
        [
            html.Div(
                [
                    html.H5("Recent Trades", className="section-title"),
                    html.Div(table, style={"overflowX": "auto"}),
                ],
                className="data-card",
            ),
        ]
    )


# Run the server
if __name__ == "__main__":
    app.run_server(debug=True, host="0.0.0.0", port=8050)
