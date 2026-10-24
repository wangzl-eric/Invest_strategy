"""Reconciliation checks run after every Flex import (dashboard plan A7, 2026-10-23).

Each import of a statement writes one ``reconciliation_results`` row per check,
under one ``run_id``. Status is ``ok``, ``warn``, ``break`` or ``skipped``; a break
is logged at WARNING and shown in the Data Health panel.

Checks:

* ``nav_identity`` — the DB's daily-return input agrees with IBKR's own roll-forward:
  ``ΔNAV − flows`` (DB: closing NAVs in ``pnl_history`` and external flows in
  ``cash_transactions``) ≈ ``MTM + income − fees + other`` (Flex <ChangeInNAV>
  components that are not capital flows). A break means the TWR history is wrong
  over the period (a missing NAV day, a mis-classified flow, a bad import).
* ``flows`` — external flows in the DB vs <ChangeInNAV> deposits/withdrawals and
  transfers over the same report dates.
* ``trade_count`` — every trade row of the statement is in ``trades``; trades in the
  DB for the period that the statement does not have are a warning.
* ``positions_overlap`` — the last TWS position batch taken on the statement's
  closing day vs the Flex batch for that day (quantities by conid when every row
  has one, else by symbol).
  A difference explained by a trade after the TWS batch was taken is a warning.

Sign convention: ``difference = actual (DB) − expected (Flex)``. Amounts are in the
statement's base currency. Owner decision: Flex end-of-day is the truth, so the
Flex side is always "expected".
"""

import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Dict, List, Optional

from sqlalchemy import desc

from core.flex_importer import trade_exec_id
from core.flex_query_client import CHANGE_IN_NAV_FLOW_FIELDS
from core.models import (
    CashTransaction,
    PnLHistory,
    Position,
    PositionSnapshot,
    ReconciliationResult,
    Trade,
)
from core.positions import SOURCE_FLEX, SOURCE_TWS
from core.provenance import utc_to_et_naive

if TYPE_CHECKING:
    from core.flex_query_client import FlexChangeInNav, FlexQueryResult

logger = logging.getLogger(__name__)

OK, WARN, BREAK, SKIPPED = "ok", "warn", "break", "skipped"
_SEVERITY = {SKIPPED: 0, OK: 1, WARN: 2, BREAK: 3}

# Money tolerance: max(ABS, REL × |closing NAV|), in base currency. IBKR rounds each
# component to cents, so a period of a few hundred days stays well inside this.
ABS_TOLERANCE = 1.0
REL_TOLERANCE = 1e-5
QTY_TOLERANCE = 1e-6

# The DB's NAV before the period is used as the start only when it is the close
# just before the statement's first day (allowing for a weekend + holiday).
MAX_START_GAP_DAYS = 4

# Groups of <ChangeInNAV> components shown in the breakdown (everything else that
# is not a flow is "other": FX translation, cost adjustments, ...)
_MTM_FIELDS = {"mtm", "mtmAtPaxos", "realized", "changeInUnrealized"}
_INCOME_FIELDS = {
    "dividends",
    "withholdingTax",
    "withholding871m",
    "withholdingTaxCollected",
    "changeInDividendAccruals",
    "interest",
    "changeInInterestAccruals",
    "changeInIncentiveCouponAccruals",
    "otherIncome",
}
_FEE_FIELDS = {
    "commissions",
    "commissionsAtPaxos",
    "commissionCreditsRedemption",
    "commissionReceivables",
    "forexCommissions",
    "brokerFees",
    "changeInBrokerFeeAccruals",
    "advisorFees",
    "clientFees",
    "otherFees",
    "feesReceivables",
    "referralFee",
    "transactionTax",
    "taxReceivables",
    "salesTax",
    "billableSalesTax",
}


@dataclass
class CheckResult:
    """The outcome of one check (one ``reconciliation_results`` row)."""

    check_name: str
    status: str
    message: str
    expected: Optional[float] = None
    actual: Optional[float] = None
    tolerance: Optional[float] = None
    details: Dict = field(default_factory=dict)

    @property
    def difference(self) -> Optional[float]:
        if self.expected is None or self.actual is None:
            return None
        return self.actual - self.expected


def _midnight(value: datetime) -> datetime:
    return value.replace(hour=0, minute=0, second=0, microsecond=0)


def money_tolerance(nav: Optional[float]) -> float:
    return max(ABS_TOLERANCE, REL_TOLERANCE * abs(nav or 0.0))


def split_change_in_nav(change: "FlexChangeInNav") -> Dict[str, float]:
    """Flex roll-forward -> {flows, pnl, mtm, income, fees, other, residual}.

    IBKR reports trading P&L either as ``mtm`` or as ``realized`` +
    ``changeInUnrealized`` (the other is zero); if both are filled, ``mtm`` wins so
    it is not counted twice. ``residual`` is the roll-forward's own error and
    should be ~0.
    """
    comps = dict(change.components)
    if comps.get("mtm") and (comps.get("realized") or comps.get("changeInUnrealized")):
        comps.pop("realized", None)
        comps.pop("changeInUnrealized", None)
    parts = {"flows": 0.0, "mtm": 0.0, "income": 0.0, "fees": 0.0, "other": 0.0}
    for name, value in comps.items():
        if name in CHANGE_IN_NAV_FLOW_FIELDS:
            parts["flows"] += value
        elif name in _MTM_FIELDS:
            parts["mtm"] += value
        elif name in _INCOME_FIELDS:
            parts["income"] += value
        elif name in _FEE_FIELDS:
            parts["fees"] += value
        else:
            parts["other"] += value
    parts["pnl"] = parts["mtm"] + parts["income"] + parts["fees"] + parts["other"]
    parts["residual"] = (
        change.ending_value - change.starting_value - parts["flows"] - parts["pnl"]
    )
    return parts


def _nav_on(db, account_id: str, day: datetime) -> Optional[PnLHistory]:
    return (
        db.query(PnLHistory)
        .filter(
            PnLHistory.account_id == account_id,
            PnLHistory.date == day,
            PnLHistory.net_liquidation.isnot(None),
        )
        .first()
    )


def _nav_before(db, account_id: str, day: datetime) -> Optional[PnLHistory]:
    return (
        db.query(PnLHistory)
        .filter(
            PnLHistory.account_id == account_id,
            PnLHistory.date < day,
            PnLHistory.net_liquidation.isnot(None),
        )
        .order_by(desc(PnLHistory.date))
        .first()
    )


def _db_flows(db, account_id: str, start: datetime, end: datetime) -> float:
    """External flows with report date in [start, end] (base currency)."""
    rows = (
        db.query(CashTransaction.amount_in_base)
        .filter(
            CashTransaction.account_id == account_id,
            CashTransaction.is_external_flow.is_(True),
            CashTransaction.report_date >= start,
            CashTransaction.report_date < end + timedelta(days=1),
        )
        .all()
    )
    return float(sum(amount for (amount,) in rows))


def _change_for(result: "FlexQueryResult") -> Optional["FlexChangeInNav"]:
    for change in result.change_in_nav:
        if change.account_id in ("", result.account_id):
            return change
    return None


def check_nav_identity(db, result: "FlexQueryResult") -> CheckResult:
    """ΔNAV − flows (DB) ≈ MTM + income − fees + other (Flex <ChangeInNAV>)."""
    name = "nav_identity"
    change = _change_for(result)
    if change is None:
        return CheckResult(
            name,
            SKIPPED,
            "Statement has no <ChangeInNAV> section (add it to the Flex query).",
        )
    acct = result.account_id
    start_day = _midnight(change.from_date or result.from_date)
    end_day = _midnight(change.to_date or result.to_date)
    parts = split_change_in_nav(change)

    end_row = _nav_on(db, acct, end_day)
    if end_row is None:
        return CheckResult(
            name,
            BREAK,
            f"No closing NAV in the DB for {end_day:%Y-%m-%d}, the statement's last day.",
            expected=parts["pnl"],
            details={"flex": parts},
        )
    prev = _nav_before(db, acct, start_day)
    if prev is not None and (start_day - prev.date).days <= MAX_START_GAP_DAYS:
        start_nav, start_source = prev.net_liquidation, f"db {prev.date:%Y-%m-%d}"
    else:
        # First statement for this history (or a gap): start from IBKR's opening
        # value, so the check still covers every NAV and flow inside the period.
        start_nav, start_source = change.starting_value, "flex startingValue"

    flows = _db_flows(db, acct, start_day, end_day)
    db_pnl = end_row.net_liquidation - start_nav - flows
    tol = money_tolerance(end_row.net_liquidation)
    details = {
        "flex": parts,
        "db": {
            "start_nav": start_nav,
            "start_source": start_source,
            "end_nav": end_row.net_liquidation,
            "flows": flows,
            "pnl": db_pnl,
        },
        "flex_start_nav": change.starting_value,
        "flex_end_nav": change.ending_value,
    }
    diff = db_pnl - parts["pnl"]
    if abs(parts["residual"]) > tol:
        status = BREAK
        message = (
            f"<ChangeInNAV> does not add up by {parts['residual']:,.2f}; "
            "a component may be unparsed."
        )
    elif abs(diff) > tol:
        status = BREAK
        message = (
            f"DB ΔNAV − flows differs from Flex MTM + income − fees by {diff:,.2f} "
            f"(tolerance {tol:,.2f})."
        )
    else:
        status = OK
        message = f"DB and Flex P&L agree within {tol:,.2f}."
    return CheckResult(name, status, message, parts["pnl"], db_pnl, tol, details)


def check_flows(db, result: "FlexQueryResult") -> CheckResult:
    """External flows in the DB vs <ChangeInNAV> flows over the statement period."""
    name = "flows"
    change = _change_for(result)
    if change is None:
        return CheckResult(name, SKIPPED, "Statement has no <ChangeInNAV> section.")
    start_day = _midnight(change.from_date or result.from_date)
    end_day = _midnight(change.to_date or result.to_date)
    flex_flows = split_change_in_nav(change)["flows"]
    db_flows = _db_flows(db, result.account_id, start_day, end_day)
    tol = money_tolerance(change.ending_value)
    diff = db_flows - flex_flows
    if abs(diff) > tol:
        status = BREAK
        message = (
            f"External flows differ by {diff:,.2f}: a deposit/withdrawal or transfer "
            "is missing or mis-classified, so returns count it as performance."
        )
    else:
        status = OK
        message = "External flows agree."
    return CheckResult(
        name,
        status,
        message,
        flex_flows,
        db_flows,
        tol,
        {
            "flex_components": {
                k: v
                for k, v in change.components.items()
                if k in CHANGE_IN_NAV_FLOW_FIELDS and v
            }
        },
    )


def check_trade_count(db, result: "FlexQueryResult") -> CheckResult:
    """Every statement trade is in the DB; extra DB trades in the period warn."""
    name = "trade_count"
    acct = result.account_id
    statement_ids = set()
    for trade in result.trades:
        if trade.account_id not in ("", acct):
            continue
        exec_id = trade_exec_id(trade)
        if exec_id is not None:
            statement_ids.add(exec_id)

    start_day = _midnight(result.from_date)
    end_next = _midnight(result.to_date) + timedelta(days=1)
    stored = set()
    for chunk_start in range(0, len(statement_ids), 500):
        chunk = list(statement_ids)[chunk_start : chunk_start + 500]
        stored.update(
            exec_id
            for (exec_id,) in db.query(Trade.exec_id).filter(Trade.exec_id.in_(chunk))
        )
    missing = sorted(statement_ids - stored)
    in_period = {
        exec_id
        for (exec_id,) in db.query(Trade.exec_id).filter(
            Trade.account_id == acct,
            Trade.exec_time >= start_day,
            Trade.exec_time < end_next,
        )
    }
    extra = sorted(in_period - statement_ids)

    details = {"missing": missing[:50], "extra": extra[:50]}
    if missing:
        status = BREAK
        message = f"{len(missing)} statement trade(s) are not in the DB."
    elif extra:
        status = WARN
        message = (
            f"{len(extra)} DB trade(s) in the period are not in the statement "
            "(e.g. TWS executions under another id)."
        )
    else:
        status = OK
        message = f"All {len(statement_ids)} statement trades are in the DB."
    return CheckResult(
        name,
        status,
        message,
        float(len(statement_ids)),
        float(len(in_period)),
        0.0,
        details,
    )


def _holdings(rows, by_conid: bool) -> Dict[str, Dict]:
    """{key: {symbol, quantity}}; key is the conid when ``by_conid``, else the symbol."""
    out: Dict[str, Dict] = {}
    for pos in rows:
        key = pos.conid if by_conid else pos.symbol
        entry = out.setdefault(key, {"symbol": pos.symbol, "quantity": 0.0})
        entry["quantity"] += pos.quantity or 0.0
    return out


def check_positions_overlap(db, result: "FlexQueryResult") -> CheckResult:
    """Last TWS batch of the statement's closing day vs that day's Flex batch."""
    name = "positions_overlap"
    acct = result.account_id
    day = _midnight(result.to_date).date()

    flex = (
        db.query(PositionSnapshot)
        .filter(
            PositionSnapshot.account_id == acct,
            PositionSnapshot.source == SOURCE_FLEX,
            PositionSnapshot.taken_at == _midnight(result.to_date),
        )
        .first()
    )
    if flex is None:
        return CheckResult(name, SKIPPED, f"No Flex position batch for {day:%Y-%m-%d}.")

    # TWS batches are stamped in UTC; the statement day is a US/Eastern trading day.
    window = (
        datetime.combine(day, datetime.min.time()) - timedelta(days=1),
        datetime.combine(day, datetime.min.time()) + timedelta(days=2),
    )
    tws = None
    for snap in (
        db.query(PositionSnapshot)
        .filter(
            PositionSnapshot.account_id == acct,
            PositionSnapshot.source == SOURCE_TWS,
            PositionSnapshot.taken_at >= window[0],
            PositionSnapshot.taken_at < window[1],
        )
        .order_by(desc(PositionSnapshot.taken_at))
    ):
        if utc_to_et_naive(snap.taken_at).date() == day:
            tws = snap
            break
    if tws is None:
        return CheckResult(
            name,
            SKIPPED,
            f"No TWS position batch taken on {day:%Y-%m-%d} (US/Eastern) to compare.",
        )

    flex_rows = (
        db.query(Position).filter(Position.snapshot_id == flex.snapshot_id).all()
    )
    tws_rows = db.query(Position).filter(Position.snapshot_id == tws.snapshot_id).all()
    # Match by contract id only when every row has one (older rows may not)
    by_conid = all(p.conid for p in flex_rows + tws_rows)
    flex_h, tws_h = _holdings(flex_rows, by_conid), _holdings(tws_rows, by_conid)
    taken_et = utc_to_et_naive(tws.taken_at)
    later_trades = {
        key
        for conid, symbol in db.query(Trade.conid, Trade.symbol).filter(
            Trade.account_id == acct,
            Trade.exec_time > taken_et,
            Trade.exec_time
            < datetime.combine(day, datetime.min.time()) + timedelta(days=1),
        )
        for key in (conid, symbol)
        if key
    }

    mismatches: List[Dict] = []
    for key in sorted(set(flex_h) | set(tws_h)):
        f_qty = flex_h.get(key, {}).get("quantity", 0.0)
        t_qty = tws_h.get(key, {}).get("quantity", 0.0)
        if abs(f_qty - t_qty) <= QTY_TOLERANCE:
            continue
        symbol = (flex_h.get(key) or tws_h.get(key))["symbol"]
        mismatches.append(
            {
                "key": key,
                "symbol": symbol,
                "flex": f_qty,
                "tws": t_qty,
                "explained_by_later_trade": key in later_trades
                or symbol in later_trades,
            }
        )

    details = {
        "flex_snapshot": flex.snapshot_id,
        "tws_snapshot": tws.snapshot_id,
        "tws_taken_at_et": taken_et.isoformat(timespec="seconds"),
        "mismatches": mismatches[:50],
    }
    unexplained = [m for m in mismatches if not m["explained_by_later_trade"]]
    if unexplained:
        status = BREAK
        message = (
            f"{len(unexplained)} position(s) differ between TWS and Flex "
            f"for {day:%Y-%m-%d}: {', '.join(m['symbol'] for m in unexplained[:5])}."
        )
    elif mismatches:
        status = WARN
        message = (
            f"{len(mismatches)} position(s) changed after the TWS batch was taken "
            "(explained by later trades)."
        )
    else:
        status = OK
        message = f"TWS and Flex agree on all {len(flex_h)} positions."
    return CheckResult(
        name,
        status,
        message,
        float(len(flex_h)),
        float(len(tws_h)),
        QTY_TOLERANCE,
        details,
    )


CHECKS = (check_nav_identity, check_flows, check_trade_count, check_positions_overlap)


def overall_status(statuses) -> str:
    statuses = list(statuses)
    if not statuses:
        return SKIPPED
    return max(statuses, key=lambda s: _SEVERITY.get(s, 0))


def run_reconciliation(db, result: "FlexQueryResult") -> Dict:
    """Run every check for one imported statement and store the results.

    Call after the statement's import has been committed. A check that raises is
    stored as a break (with the error) instead of stopping the others.
    """
    run_id = uuid.uuid4().hex[:16]
    checks: List[CheckResult] = []
    for check in CHECKS:
        try:
            checks.append(check(db, result))
        except Exception as exc:  # one bad check must not hide the others
            logger.exception(f"Reconciliation check {check.__name__} failed")
            checks.append(
                CheckResult(
                    check.__name__.replace("check_", ""),
                    BREAK,
                    f"Check failed to run: {exc}",
                )
            )

    for c in checks:
        db.add(
            ReconciliationResult(
                run_id=run_id,
                account_id=result.account_id,
                check_name=c.check_name,
                status=c.status,
                period_start=_midnight(result.from_date),
                period_end=_midnight(result.to_date),
                expected=c.expected,
                actual=c.actual,
                difference=c.difference,
                tolerance=c.tolerance,
                currency=result.base_currency,
                message=c.message,
                details_json=json.dumps(c.details, default=str),
                statement_generated_at=result.generated_at,
            )
        )
        if c.status == BREAK:
            logger.warning(
                f"Reconciliation break [{c.check_name}] for statement "
                f"{result.from_date:%Y-%m-%d}..{result.to_date:%Y-%m-%d}: {c.message}"
            )
    db.flush()

    status = overall_status(c.status for c in checks)
    logger.info(f"Reconciliation run {run_id}: {status}")
    return {
        "run_id": run_id,
        "status": status,
        "checks": {c.check_name: c.status for c in checks},
    }


def _row_dict(row: ReconciliationResult) -> Dict:
    try:
        details = json.loads(row.details_json or "{}")
    except ValueError:
        details = {}
    return {
        "check_name": row.check_name,
        "status": row.status,
        "message": row.message,
        "expected": row.expected,
        "actual": row.actual,
        "difference": row.difference,
        "tolerance": row.tolerance,
        "currency": row.currency,
        "period_start": row.period_start,
        "period_end": row.period_end,
        "details": details,
    }


def latest_runs(db, account_id: Optional[str] = None, limit: int = 10) -> List[Dict]:
    """The newest reconciliation runs, newest first, each with its checks."""
    q = db.query(ReconciliationResult.run_id, ReconciliationResult.created_at)
    if account_id:
        q = q.filter(ReconciliationResult.account_id == account_id)
    run_ids: List[str] = []
    for run_id, _ in q.order_by(
        desc(ReconciliationResult.created_at), desc(ReconciliationResult.id)
    ):
        if run_id not in run_ids:
            run_ids.append(run_id)
            if len(run_ids) >= limit:
                break

    runs = []
    for run_id in run_ids:
        rows = (
            db.query(ReconciliationResult)
            .filter(ReconciliationResult.run_id == run_id)
            .order_by(ReconciliationResult.id)
            .all()
        )
        first = rows[0]
        runs.append(
            {
                "run_id": run_id,
                "account_id": first.account_id,
                "created_at": first.created_at,
                "statement_generated_at": first.statement_generated_at,
                "period_start": first.period_start,
                "period_end": first.period_end,
                "status": overall_status(r.status for r in rows),
                "checks": [_row_dict(r) for r in rows],
            }
        )
    return runs
