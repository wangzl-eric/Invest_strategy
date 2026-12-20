"""SQLAlchemy database models."""
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()


class AccountSnapshot(Base):
    """End-of-day account values: one row per account per report date (midnight).

    Written only from Flex statements. Intraday TWS readings go to LiveSnapshot.
    """

    __tablename__ = "account_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(String, nullable=False, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # Account values
    total_cash_value = Column(Float)
    net_liquidation = Column(Float)
    buying_power = Column(Float)
    gross_position_value = Column(Float)
    available_funds = Column(Float)
    excess_liquidity = Column(Float)

    # Calculated values
    equity = Column(Float)

    created_at = Column(DateTime, default=datetime.utcnow)


class Position(Base):
    """Current position snapshot."""

    __tablename__ = "positions"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(String, nullable=False, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # Contract details
    symbol = Column(String, nullable=False, index=True)
    sec_type = Column(String)  # STK, OPT, FUT, etc.
    currency = Column(String)
    exchange = Column(String)
    conid = Column(String, index=True)  # IBKR contract id -> instruments.conid
    multiplier = Column(Float)  # contract multiplier (1 for stocks)
    # Batch this row belongs to (position_snapshots.snapshot_id); see core.positions
    snapshot_id = Column(String, index=True)

    # Position details
    quantity = Column(Float, nullable=False)
    avg_cost = Column(Float)
    market_price = Column(Float)
    market_value = Column(Float)
    unrealized_pnl = Column(Float)

    created_at = Column(DateTime, default=datetime.utcnow)


class PositionSnapshot(Base):
    """One complete set of holdings: a TWS fetch or a Flex statement's as-of date.

    Holdings are read per batch, never "latest row per symbol", so a position that
    is closed simply is not in the next batch. A batch with no position rows means
    the account held nothing (recorded for Flex only; see core.positions).
    """

    __tablename__ = "position_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    snapshot_id = Column(String, unique=True, nullable=False, index=True)
    account_id = Column(String, nullable=False, index=True)
    # Flex: report date at midnight; TWS: fetch time (UTC)
    taken_at = Column(DateTime, nullable=False, index=True)
    source = Column(String, nullable=False)  # "flex" | "tws" | "tws_legacy"
    created_at = Column(DateTime, default=datetime.utcnow)


class PnLHistory(Base):
    """End-of-day NAV / P&L: one row per account per report date (midnight).

    Written only from Flex statements (and legacy end-of-day imports); this is the
    series returns are computed from. Intraday TWS readings go to LiveSnapshot.
    """

    __tablename__ = "pnl_history"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(String, nullable=False, index=True)
    date = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # PnL breakdown
    realized_pnl = Column(Float, default=0.0)
    unrealized_pnl = Column(Float, default=0.0)
    total_pnl = Column(Float, default=0.0)
    mtm = Column(Float, default=0.0)  # Mark-to-Market PnL

    # Account values
    net_liquidation = Column(Float)
    total_cash = Column(Float)

    # Returns (calculated from net_liquidation)
    daily_return = Column(
        Float
    )  # Daily return: (net_liquidation_today / net_liquidation_yesterday) - 1
    cumulative_return = Column(Float)  # Cumulative return from start of series

    created_at = Column(DateTime, default=datetime.utcnow)


class LiveSnapshot(Base):
    """Intraday account / P&L reading from TWS or IB Gateway (provisional).

    Never part of the end-of-day history: the official value for a day is the Flex
    row in AccountSnapshot / PnLHistory. Rows with source "tws" are pruned after
    LIVE_RETENTION_DAYS; "tws_legacy" rows (moved out of the EOD tables) are kept.
    """

    __tablename__ = "live_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(String, nullable=False, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    source = Column(String, nullable=False, default="tws", index=True)

    # Account values (from the account summary request)
    net_liquidation = Column(Float)
    total_cash = Column(Float)
    buying_power = Column(Float)
    gross_position_value = Column(Float)
    available_funds = Column(Float)
    excess_liquidity = Column(Float)

    # P&L (from the PnL request)
    realized_pnl = Column(Float)
    unrealized_pnl = Column(Float)
    total_pnl = Column(Float)

    created_at = Column(DateTime, default=datetime.utcnow)


class Instrument(Base):
    """Contract details keyed by IBKR conid (Flex <SecurityInfo> / TWS contract).

    The multiplier turns a price into money: value = qty x price x multiplier x FX
    (core.instruments). Flex is authoritative; TWS fills in contracts Flex has not
    reported yet and never overwrites a Flex row.
    """

    __tablename__ = "instruments"

    id = Column(Integer, primary_key=True, index=True)
    conid = Column(String, unique=True, nullable=False, index=True)
    symbol = Column(String, index=True)
    description = Column(String)
    asset_category = Column(String)  # STK, OPT, FUT, FOP, CASH, BOND, ...
    currency = Column(String)
    multiplier = Column(Float)
    underlying_conid = Column(String)
    underlying_symbol = Column(String)
    strike = Column(Float)
    expiry = Column(DateTime)
    put_call = Column(String)  # "C" / "P" for options
    listing_exchange = Column(String)
    isin = Column(String)
    source = Column(String, nullable=False, default="flex")  # "flex" | "tws"
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class FxRate(Base):
    """Daily FX rate from an IBKR Flex <ConversionRate> row: 1 from_currency = rate to_currency.

    IBKR reports every currency into the account's base currency once per report
    date; core.fx derives inverses and crosses (e.g. HKD -> USD) from these.
    """

    __tablename__ = "fx_rates"
    __table_args__ = (
        UniqueConstraint("date", "from_currency", "to_currency", name="uq_fx_rate"),
    )

    id = Column(Integer, primary_key=True, index=True)
    date = Column(DateTime, nullable=False, index=True)  # report date, midnight
    from_currency = Column(String, nullable=False, index=True)
    to_currency = Column(String, nullable=False, index=True)
    rate = Column(Float, nullable=False)
    source = Column(String, nullable=False, default="flex")
    created_at = Column(DateTime, default=datetime.utcnow)


class CashTransaction(Base):
    """Cash movement from an IBKR Flex <CashTransaction> row.

    Dividends, withholding tax, broker interest, fees and deposits/withdrawals.
    ``is_external_flow`` marks owner capital flows (deposits/withdrawals), which
    are stripped out when computing returns; everything else is P&L.
    """

    __tablename__ = "cash_transactions"
    __table_args__ = (
        UniqueConstraint("account_id", "transaction_id", name="uq_cash_txn"),
    )

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(String, nullable=False, index=True)
    transaction_id = Column(String, nullable=False)

    date_time = Column(DateTime, nullable=False)
    report_date = Column(DateTime, nullable=False, index=True)
    settle_date = Column(DateTime)

    type = Column(String, nullable=False, index=True)
    is_external_flow = Column(Boolean, nullable=False, default=False)
    description = Column(String)
    symbol = Column(String)
    conid = Column(String)
    asset_category = Column(String)

    currency = Column(String, nullable=False)
    amount = Column(Float, nullable=False)
    fx_rate_to_base = Column(Float, nullable=False, default=1.0)
    amount_in_base = Column(Float, nullable=False)
    base_currency = Column(String)

    created_at = Column(DateTime, default=datetime.utcnow)


class MTMPerformanceSummary(Base):
    """Period mark-to-market P&L per underlying, in base currency.

    From IBKR Flex <MTMPerformanceSummaryInBase>. One row per
    (account, statement period, underlying); a re-import of the same period
    replaces the period's rows.
    """

    __tablename__ = "mtm_performance_summary"
    __table_args__ = (
        UniqueConstraint(
            "account_id", "from_date", "to_date", "row_key", name="uq_mtm_perf_row"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(String, nullable=False, index=True)
    from_date = Column(DateTime, nullable=False, index=True)
    to_date = Column(DateTime, nullable=False, index=True)
    # conid for securities, description for account-level lines (FX, interest)
    row_key = Column(String, nullable=False)

    symbol = Column(String)
    description = Column(String)
    conid = Column(String)
    asset_category = Column(String)
    underlying_symbol = Column(String)
    base_currency = Column(String)

    prev_close_quantity = Column(Float)
    prev_close_price = Column(Float)
    close_quantity = Column(Float)
    close_price = Column(Float)

    transaction_mtm = Column(Float)
    prior_open_mtm = Column(Float)
    commissions = Column(Float)
    other = Column(Float)
    total = Column(Float)
    total_with_accruals = Column(Float)

    created_at = Column(DateTime, default=datetime.utcnow)


class ReconciliationResult(Base):
    """One reconciliation check of one Flex import (core.reconciliation).

    Each import writes one row per check under a shared ``run_id``; ``status`` is
    "ok", "warn", "break" or "skipped". Amounts are in ``currency`` (the
    account's base currency) and the check's own inputs go in ``details_json``.
    """

    __tablename__ = "reconciliation_results"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(String, nullable=False, index=True)
    account_id = Column(String, nullable=False, index=True)
    check_name = Column(String, nullable=False, index=True)
    status = Column(String, nullable=False, index=True)

    # Statement period the check covers (report dates, midnight)
    period_start = Column(DateTime)
    period_end = Column(DateTime, index=True)

    expected = Column(Float)  # the Flex side
    actual = Column(Float)  # the DB side
    difference = Column(Float)
    tolerance = Column(Float)
    currency = Column(String)
    message = Column(Text, default="")
    details_json = Column(Text, default="{}")

    statement_generated_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)


class FlexFetchLog(Base):
    """One Flex Web Service fetch attempt (core.flex_fetch, dashboard plan A8).

    ``status``: running / success / locked_out (1025) / deferred (1001, 1018) /
    error. ``blocked_until`` (naive UTC) is when the next automatic attempt is
    allowed after a failure. Times are naive UTC instants.
    """

    __tablename__ = "flex_fetch_log"

    id = Column(Integer, primary_key=True, index=True)
    trigger = Column(String, nullable=False)  # "scheduled" | "manual"
    started_at = Column(DateTime, nullable=False, index=True)
    finished_at = Column(DateTime)
    status = Column(String, nullable=False, index=True)
    error_code = Column(String)
    message = Column(Text, default="")
    blocked_until = Column(DateTime)
    queries = Column(String, default="")  # query ids, comma-separated
    statement_to_date = Column(DateTime)  # latest report date fetched
    reconciliation_status = Column(String)


class Trade(Base):
    """Trade execution record."""

    __tablename__ = "trades"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(String, nullable=False, index=True)
    exec_id = Column(String, unique=True, nullable=False, index=True)
    # Naive US/Eastern exchange time, as IBKR Flex reports it (core.provenance)
    exec_time = Column(DateTime, nullable=False, index=True)

    # Contract details
    symbol = Column(String, nullable=False, index=True)
    sec_type = Column(String)
    currency = Column(String)
    exchange = Column(String)

    # Execution details
    side = Column(String)  # BUY, SELL
    shares = Column(Float, nullable=False)
    price = Column(Float, nullable=False)
    avg_price = Column(Float)
    cum_qty = Column(Float)
    proceeds = Column(Float)

    # Commission and fees
    commission = Column(Float, default=0.0)
    taxes = Column(Float, default=0.0)

    # P&L
    cost_basis = Column(Float)
    realized_pnl = Column(Float, default=0.0)
    realized_pnl_base = Column(Float, default=0.0)  # P&L in base currency (HKD)
    mtm_pnl = Column(Float, default=0.0)

    # FX
    fx_rate_to_base = Column(Float, default=1.0)
    base_currency = Column(String, default="HKD")

    # Options specific
    underlying = Column(String)
    strike = Column(Float)
    expiry = Column(String)
    put_call = Column(String)
    multiplier = Column(Float, default=1.0)

    # Order info
    order_type = Column(String)
    trade_id = Column(String)
    conid = Column(String, index=True)  # IBKR contract id -> instruments.conid

    # Strategy attribution (plan B1): Flex orderReference "<strategy_id>|<run_id>"
    order_ref = Column(String)  # raw IBKR order reference, as Flex reports it
    strategy_id = Column(String, index=True)  # NULL = untagged

    created_at = Column(DateTime, default=datetime.utcnow)


class PerformanceMetric(Base):
    """Calculated performance metrics — no longer written or read (plan A9).

    ``/performance`` and the performance export compute these rows on read from the
    end-of-day NAV (core.account_performance). The table is kept so existing
    databases keep their schema.
    """

    __tablename__ = "performance_metrics"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(String, nullable=False, index=True)
    date = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # Returns
    daily_return = Column(Float)
    cumulative_return = Column(Float)

    # Risk metrics
    sharpe_ratio = Column(Float)
    sortino_ratio = Column(Float)
    max_drawdown = Column(Float)

    # Trade statistics
    total_trades = Column(Integer, default=0)
    winning_trades = Column(Integer, default=0)
    losing_trades = Column(Integer, default=0)
    win_rate = Column(Float)
    avg_win = Column(Float)
    avg_loss = Column(Float)
    profit_factor = Column(Float)

    created_at = Column(DateTime, default=datetime.utcnow)


class ExecutionOrder(Base):
    """Orders submitted by the strategy runner (paper or live)."""

    __tablename__ = "execution_orders"

    id = Column(Integer, primary_key=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    account_id = Column(String, index=True)
    mode = Column(String, nullable=False, default="paper")  # paper/live/sim

    symbol = Column(String, nullable=False, index=True)
    sec_type = Column(String, default="STK")
    currency = Column(String, default="USD")
    exchange = Column(String, default="")

    side = Column(String, nullable=False)  # BUY/SELL
    quantity = Column(Float, nullable=False)
    order_type = Column(String, default="MKT")  # MKT/LMT
    limit_price = Column(Float)

    status = Column(
        String, default="created"
    )  # created/submitted/filled/cancelled/rejected
    external_order_id = Column(String, index=True)  # IBKR orderId or simulator id
    error = Column(Text, default="")

    # Strategy attribution (plan B1); order_ref is the IBKR orderRef sent
    strategy_id = Column(String, index=True)
    order_ref = Column(String)


class ExecutionFill(Base):
    """Fills produced by the broker (paper or live)."""

    __tablename__ = "execution_fills"

    id = Column(Integer, primary_key=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    order_id = Column(Integer, ForeignKey("execution_orders.id"), index=True)
    symbol = Column(String, nullable=False, index=True)
    side = Column(String, nullable=False)
    quantity = Column(Float, nullable=False)
    fill_price = Column(Float, nullable=False)
    commission = Column(Float, default=0.0)
    venue = Column(String, default="")
    exec_id = Column(String, index=True)
    strategy_id = Column(String, index=True)  # plan B1


class RiskEvent(Base):
    """Risk engine events (blocks, warnings, kill-switch triggers)."""

    __tablename__ = "risk_events"

    id = Column(Integer, primary_key=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    severity = Column(String, default="WARN")  # INFO/WARN/ERROR
    event_type = Column(
        String, nullable=False
    )  # e.g. MAX_DAILY_LOSS, MAX_POSITION_NOTIONAL
    message = Column(Text, default="")
    context_json = Column(Text, default="{}")


class User(Base):
    """User account model."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, nullable=False, index=True)
    username = Column(String, unique=True, nullable=False, index=True)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String)
    is_active = Column(Boolean, default=True)
    is_superuser = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    accounts = relationship(
        "UserAccount", back_populates="user", cascade="all, delete-orphan"
    )
    api_keys = relationship(
        "APIKey", back_populates="user", cascade="all, delete-orphan"
    )
    preferences = relationship(
        "UserPreferences",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )


class UserAccount(Base):
    """Link between users and IBKR accounts."""

    __tablename__ = "user_accounts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    account_id = Column(String, nullable=False, index=True)  # IBKR account ID
    account_name = Column(String)  # User-friendly name
    is_primary = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    user = relationship("User", back_populates="accounts")


class UserPreferences(Base):
    """User preferences and settings."""

    __tablename__ = "user_preferences"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer, ForeignKey("users.id"), unique=True, nullable=False, index=True
    )
    default_account_id = Column(String)  # Default IBKR account to use
    theme = Column(String, default="dark")  # dark/light
    timezone = Column(String, default="UTC")
    currency = Column(String, default="USD")
    date_format = Column(String, default="YYYY-MM-DD")
    notifications_enabled = Column(Boolean, default=True)
    preferences_json = Column(Text, default="{}")  # Additional JSON preferences
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="preferences")


class APIKey(Base):
    """API keys for programmatic access."""

    __tablename__ = "api_keys"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    key_name = Column(String, nullable=False)  # User-friendly name for the key
    key_hash = Column(String, unique=True, nullable=False, index=True)  # Hashed API key
    key_prefix = Column(String, nullable=False)  # First 8 chars for display
    is_active = Column(Boolean, default=True)
    expires_at = Column(DateTime)  # Optional expiration
    last_used_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    user = relationship("User", back_populates="api_keys")


class Role(Base):
    """Role definitions for RBAC."""

    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(
        String, unique=True, nullable=False, index=True
    )  # admin, viewer, trader, analyst
    description = Column(Text)
    permissions_json = Column(Text, default="{}")  # JSON object with permissions
    created_at = Column(DateTime, default=datetime.utcnow)


class UserRole(Base):
    """Many-to-many relationship between users and roles."""

    __tablename__ = "user_roles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Unique constraint
    __table_args__ = ({"sqlite_autoincrement": True},)


class AuditLog(Base):
    """Audit log for user actions."""

    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    action = Column(
        String, nullable=False, index=True
    )  # login, logout, create, update, delete, etc.
    resource_type = Column(String, index=True)  # user, account, trade, etc.
    resource_id = Column(String, index=True)
    ip_address = Column(String)
    user_agent = Column(String)
    details_json = Column(Text, default="{}")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)


class AlertRule(Base):
    """Configurable alert rules."""

    __tablename__ = "alert_rules"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(String, nullable=False, index=True)
    name = Column(String, nullable=False)
    description = Column(Text)

    # Rule type: PNL_THRESHOLD, POSITION_SIZE, DRAWDOWN, VOLATILITY, CORRELATION
    rule_type = Column(String, nullable=False, index=True)

    # Rule configuration (JSON stored as text)
    # For PNL_THRESHOLD: {"threshold": -1000, "period": "daily"}
    # For POSITION_SIZE: {"symbol": "AAPL", "max_notional": 10000}
    # For DRAWDOWN: {"max_drawdown": 0.10}  # 10%
    # For VOLATILITY: {"max_volatility": 0.30}  # 30%
    # For CORRELATION: {"min_correlation": 0.7, "symbols": ["AAPL", "MSFT"]}
    rule_config = Column(Text, nullable=False)  # JSON string

    # Alert settings
    enabled = Column(Boolean, default=True, index=True)
    severity = Column(String, default="WARN")  # INFO/WARN/ERROR/CRITICAL

    # Notification channels (comma-separated channel IDs)
    channel_ids = Column(String, default="")

    # Cooldown period in minutes (prevent duplicate alerts)
    cooldown_minutes = Column(Integer, default=60)

    # Escalation
    escalation_enabled = Column(Boolean, default=False)
    escalation_after_minutes = Column(Integer, default=30)
    escalation_channel_ids = Column(String, default="")

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Alert(Base):
    """Triggered alerts."""

    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    rule_id = Column(Integer, ForeignKey("alert_rules.id"), nullable=False, index=True)
    account_id = Column(String, nullable=False, index=True)

    # Relationships
    rule = relationship("AlertRule", backref="alerts")

    # Alert details
    severity = Column(String, nullable=False, index=True)
    message = Column(Text, nullable=False)
    context_json = Column(Text, default="{}")  # Additional context data

    # Status
    status = Column(
        String, default="ACTIVE", index=True
    )  # ACTIVE, ACKNOWLEDGED, RESOLVED
    acknowledged_at = Column(DateTime, nullable=True)
    acknowledged_by = Column(String, nullable=True)
    resolved_at = Column(DateTime, nullable=True)

    # Notification tracking
    notifications_sent = Column(Boolean, default=False)
    notification_attempts = Column(Integer, default=0)
    last_notification_at = Column(DateTime, nullable=True)

    # Escalation
    escalated = Column(Boolean, default=False)
    escalated_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)


class AlertHistory(Base):
    """Historical record of alerts (for audit and analysis)."""

    __tablename__ = "alert_history"

    id = Column(Integer, primary_key=True, index=True)
    alert_id = Column(Integer, ForeignKey("alerts.id"), nullable=False, index=True)
    rule_id = Column(Integer, ForeignKey("alert_rules.id"), nullable=False, index=True)
    account_id = Column(String, nullable=False, index=True)

    # Event details
    event_type = Column(
        String, nullable=False
    )  # TRIGGERED, ACKNOWLEDGED, RESOLVED, NOTIFICATION_SENT
    message = Column(Text)
    context_json = Column(Text, default="{}")

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)


class AlertChannel(Base):
    """Notification channels for alerts."""

    __tablename__ = "alert_channels"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(String, nullable=False, index=True)
    name = Column(String, nullable=False)
    channel_type = Column(
        String, nullable=False, index=True
    )  # EMAIL, SMS, PUSH, SLACK, TEAMS, WEBHOOK

    # Channel configuration (JSON stored as text)
    # For EMAIL: {"to": "user@example.com", "smtp_server": "...", "smtp_port": 587, "username": "...", "password": "..."}
    # For SMS: {"phone_number": "+1234567890", "twilio_account_sid": "...", "twilio_auth_token": "...", "twilio_from": "..."}
    # For PUSH: {"endpoint": "...", "keys": {...}}
    # For SLACK: {"webhook_url": "..."}
    # For TEAMS: {"webhook_url": "..."}
    # For WEBHOOK: {"url": "...", "method": "POST", "headers": {...}}
    config_json = Column(Text, nullable=False)

    enabled = Column(Boolean, default=True, index=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class StrategyPoolEntry(Base):
    """Strategy pool registry entry (lifecycle state machine).

    The manifest YAML in git is the canonical spec; this row holds the
    mutable state: lifecycle (candidate -> paper -> live -> retired),
    latest review run, and health metrics written by monitoring jobs.
    """

    __tablename__ = "strategy_pool"

    id = Column(Integer, primary_key=True, index=True)
    strategy_id = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, default="")
    track = Column(String, default="")  # etf_rotation / cta_futures / factor_etf
    state = Column(
        String, nullable=False, default="candidate", index=True
    )  # candidate / paper / live / retired
    manifest_path = Column(String, nullable=False)
    latest_run_id = Column(String, default="", index=True)
    latest_verdict = Column(String, default="")  # PASS / REVISE
    # JSON list of {"state": ..., "at": ISO-8601, "reason": ...}
    state_history_json = Column(Text, default="[]")
    # JSON health metrics written by monitoring/refinement jobs (Phase 4)
    health_json = Column(Text, default="{}")
    registered_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class PnLAttribution(Base):
    """LLM-generated explanations for PnL movements."""

    __tablename__ = "pnl_attributions"

    id = Column(Integer, primary_key=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # Scope: portfolio or signal/strategy level
    scope = Column(String, nullable=False, index=True)  # 'portfolio' or 'signal'

    # Target identification
    account_id = Column(String, index=True)  # Nullable for cross-portfolio analysis
    target_name = Column(
        String, nullable=False, index=True
    )  # 'main_portfolio' or 'momentum_tech'

    # Date being analyzed
    analysis_date = Column(DateTime, nullable=False, index=True)

    # PnL change that triggered this analysis
    pnl_change_pct = Column(Float, nullable=False)
    pnl_change_dollar = Column(Float, nullable=False)

    # Previous day's values (for context)
    previous_pnl = Column(Float)  # PnL at close yesterday
    current_pnl = Column(Float)  # PnL at close today

    # News used for attribution (JSON array of article metadata)
    news_articles_json = Column(Text, default="[]")

    # News sources used: 'ibkr', 'newsapi', or 'ibkr+newsapi'
    news_sources = Column(String, default="")

    # Number of news articles fetched
    news_count = Column(Integer, default=0)

    # LLM explanation (JSON)
    # {
    #   "sentiment": "negative",
    #   "themes": ["fed_hawkish", "tech_selloff"],
    #   "catalysts": ["FOMC_minutes", "NVDA_guidance"],
    #   "narrative": "...",
    #   "strategy_specific_impact": "...",
    #   "confidence": 0.85
    # }
    explanation_json = Column(Text, nullable=False, default="{}")

    # Position impacts (JSON array)
    # [{"symbol": "AAPL", "pnl_contribution": -500, "reason": "earnings_miss"}]
    position_impacts_json = Column(Text, default="[]")

    # Confidence score from LLM (0.0 - 1.0)
    confidence = Column(Float)

    # Status: 'success', 'failed', 'skipped'
    status = Column(String, index=True, default="success")

    # Error message if failed
    error_message = Column(Text, default="")

    # Trigger type: 'threshold_portfolio', 'threshold_signal', 'manual'
    trigger_type = Column(String, index=True)


class ExperimentLedger(Base):
    """Global trial ledger — the factory's multiple-testing control.

    One row per review run (alpha_factory_workflow.md §4.1). An automated
    factory is a multiple-testing machine; per-strategy DSR with a self-declared
    ``n_trials`` is necessary but not sufficient. This table is the system of
    record for *every* backtest that hit the review pipeline, so the effective
    ``n_trials`` fed to DSR can be computed from the ledger (across spec
    versions and researchers) rather than trusted from the manifest — the
    manifest value is only a floor.

    Trial identity uses ``manifest_hash``: a hash of the *economic* spec
    (params, universe, rebalance, costs, data, promotion rules) that
    deliberately EXCLUDES the entrypoint, so N independent implementations of
    one idea (the multi-impl robustness cross-check) collapse to a single
    trial instead of inflating the count. ``hypothesis_id`` groups spec
    versions of the same idea; the quarterly Benjamini–Hochberg FDR pass scans
    ``psr`` across a ``family``.
    """

    __tablename__ = "experiment_ledger"

    id = Column(Integer, primary_key=True, index=True)
    # Idea-level grouping (strategy_id with trailing _vN / _implX stripped).
    hypothesis_id = Column(String, nullable=False, index=True)
    # The concrete spec id reviewed (manifest.strategy_id).
    strategy_id = Column(String, nullable=False, index=True)
    # Coarse asset family for FDR grouping (manifest.track).
    family = Column(String, default="", index=True)
    # Monotonic per hypothesis_id; same manifest_hash reuses its version.
    version = Column(Integer, nullable=False, default=1)
    # sha256 of the economic spec (entrypoint excluded — see class docstring).
    manifest_hash = Column(String, nullable=False, index=True)
    run_id = Column(String, nullable=False, index=True)
    # PASS / REVISE / KILL / NON_TRADABLE / FORCED / PROVISIONAL
    # (a late row keeps its study's own word, e.g. FAIL, BASE, NOT_PROMOTED; never PASS)
    verdict = Column(String, default="")
    sharpe = Column(Float)  # net Sharpe at 1x costs
    psr = Column(Float)  # probabilistic Sharpe (feeds the FDR pass)
    dsr = Column(Float)  # deflated Sharpe at the effective n_trials
    n_trials_declared = Column(Integer, default=1)  # manifest floor at run time
    n_trials_effective = Column(Integer, default=1)  # ledger-derived count used
    # v2 (2026-10-01; added to existing DBs by core.db_migrations):
    evidence_tier = Column(String, default="novel")  # documented | novel (DSR gate)
    final_run = Column(Boolean, default=False)  # embargo window unlocked
    idea_ids = Column(String, default="")  # comma-separated IDEA-NNN ids
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    # Late entry (G200; set only by ``python -m alpha_research.signals ledger-late``). ``created_at``
    # stays the moment of writing; ``ran_at`` is the run's own time, as its log wrote it.
    recorded_late = Column(Boolean, default=False)
    ran_at = Column(String)  # ISO time with zone, copied from the source record
    source_ref = Column(
        String
    )  # PR · commit · path of the record the row was read from


class SignalLedger(Base):
    """Quick-screen trial ledger — one row per signal screen (WP-2.2, D9/D10).

    The signal-level twin of ``ExperimentLedger``. Trial identity is
    ``spec_hash`` (the economic spec of a ``SignalManifest``); the
    Benjamini–Hochberg pass runs over the latest p-value of every distinct spec
    in a ``family``, and the distinct-spec count per family feeds a strategy's
    DSR ``n_trials``. ``evidence_tier`` is fixed by the first row of a
    ``signal_id`` and may not change afterwards.
    """

    __tablename__ = "signal_ledger"

    id = Column(Integer, primary_key=True, index=True)
    signal_id = Column(String, nullable=False, index=True)
    family = Column(String, nullable=False, index=True)
    spec_hash = Column(String, nullable=False, index=True)
    evidence_tier = Column(String, default="novel")
    primary_horizon = Column(Integer)
    research_clock = Column(String)  # ISO date the screen was blind after
    ic_mean = Column(Float)  # gating IC statistic at the primary horizon
    ic_tstat = Column(Float)  # Newey-West, lag = horizon
    p_value = Column(Float)  # one-sided, raw
    bh_adjusted_p = Column(Float)  # across the family at screen time
    n_family_specs = Column(Integer)  # BH family size used
    verdict = Column(String, default="")  # PASS | FAIL | EDA_LOOK
    idea_ids = Column(String, default="")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    # Late entry (G200; set only by ``python -m alpha_research.signals ledger-late``). ``created_at``
    # stays the moment of writing; ``ran_at`` is the run's own time, as its log wrote it.
    recorded_late = Column(Boolean, default=False)
    ran_at = Column(String)  # ISO time with zone, copied from the source record
    source_ref = Column(
        String
    )  # PR · commit · path of the record the row was read from


class SignalDiagnostic(Base):
    """A diagnostic look at a screened spec — never a trial (UP-23, DX43).

    Placebo controls, the family's effective number of tests and RAS bound,
    shifted-window reruns, and the re-run of a recorded PASS at a later research
    clock (DX52). Kept apart from ``signal_ledger`` so no diagnostic can enter a
    Benjamini–Hochberg pass or a spec count; recorded so every look is auditable.
    """

    __tablename__ = "signal_diagnostics"

    id = Column(Integer, primary_key=True, index=True)
    signal_id = Column(String, nullable=False, index=True)
    family = Column(String, nullable=False, index=True)
    spec_hash = Column(String, nullable=False, index=True)
    # placebo | family_stats | shifted_windows | clock_rerun
    kind = Column(String, nullable=False)
    research_clock = Column(String)
    headline = Column(Float)  # the one number the report shows for this kind
    summary = Column(String, default="")
    detail_json = Column(Text, default="{}")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
