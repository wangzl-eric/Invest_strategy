"""Flex Web Service fetch policy: one attempt, never a retry loop (dashboard plan A8).

Every fetch of a Flex statement from IBKR goes through :func:`run_fetch`, which
checks the policy, records the attempt in ``flex_fetch_log`` and classifies
IBKR's error codes. The rules (owner decision 2026-10-17):

* **Scheduled**: one attempt each morning at ``schedule_time_hkt`` (Asia/Hong_Kong).
  It is skipped if this morning's slot already had a scheduled attempt, or any
  successful fetch, or if an earlier failure blocked fetching until later.
* **Manual** (dashboard button / API): allowed at any time except within
  ``MANUAL_MIN_GAP`` of the previous attempt, or while a 1025 lockout lasts
  (``force`` overrides both; use it only when you know the lockout has cleared).
* **Errors**: one request per query, no retries. ``1025`` (token locked out for
  hours) and ``1001`` / ``1018`` (statement unavailable / too many requests) block
  automatic fetches until the next day's slot; after any IBKR error the remaining
  queries of the run are not requested. Polling a reference code while IBKR
  answers ``1019`` (still generating) is bounded inside FlexQueryClient.

Times in the log are naive UTC.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from typing import Any, Callable, Dict, List, Optional
from zoneinfo import ZoneInfo

from sqlalchemy import desc

from core.config import FlexQueryDefinition, settings
from core.database import get_db_context
from core.flex_query_client import FlexQueryClient, FlexQueryError
from core.models import FlexFetchLog

logger = logging.getLogger(__name__)

HKT = ZoneInfo("Asia/Hong_Kong")
UTC = ZoneInfo("UTC")

SCHEDULED, MANUAL = "scheduled", "manual"
RUNNING, SUCCESS, LOCKED_OUT, DEFERRED, ERROR = (
    "running",
    "success",
    "locked_out",
    "deferred",
    "error",
)
# Outcomes of a run that sent nothing to IBKR (not logged)
BLOCKED, BUSY, NOT_CONFIGURED = "blocked", "busy", "not_configured"

LOCKOUT_CODES = {"1025"}
NEXT_DAY_CODES = {"1001", "1018"}
MANUAL_MIN_GAP = timedelta(minutes=10)
# A "running" row older than this is a crashed run, not a fetch in flight
STALE_RUNNING = timedelta(minutes=15)

_lock = asyncio.Lock()


def _utcnow() -> datetime:
    return datetime.utcnow()


def _schedule_time(hhmm: Optional[str] = None) -> time:
    hhmm = hhmm or settings.flex_query.schedule_time_hkt
    hour, minute = (int(part) for part in hhmm.split(":"))
    return time(hour, minute)


def _slot_utc(day, at: time) -> datetime:
    """The HKT slot on HKT calendar ``day`` as naive UTC."""
    return datetime.combine(day, at, tzinfo=HKT).astimezone(UTC).replace(tzinfo=None)


def current_slot(now: datetime, hhmm: Optional[str] = None) -> datetime:
    """The latest scheduled slot at or before ``now`` (naive UTC in and out)."""
    at = _schedule_time(hhmm)
    today = now.replace(tzinfo=UTC).astimezone(HKT).date()
    slot = _slot_utc(today, at)
    return slot if slot <= now else _slot_utc(today - timedelta(days=1), at)


def next_slot(now: datetime, hhmm: Optional[str] = None) -> datetime:
    """The first scheduled slot after ``now``."""
    return current_slot(now, hhmm) + timedelta(days=1)


def next_day_slot(now: datetime, hhmm: Optional[str] = None) -> datetime:
    """The slot on the next HKT calendar day (where failures back off to)."""
    tomorrow = now.replace(tzinfo=UTC).astimezone(HKT).date() + timedelta(days=1)
    return _slot_utc(tomorrow, _schedule_time(hhmm))


def classify_error(code: Optional[str], now: datetime):
    """IBKR error code -> (status, blocked_until)."""
    if code in LOCKOUT_CODES:
        return LOCKED_OUT, next_day_slot(now)
    if code in NEXT_DAY_CODES:
        return DEFERRED, next_day_slot(now)
    return ERROR, None


@dataclass
class Decision:
    allowed: bool
    reason: str = ""
    retry_after: Optional[datetime] = None


def latest_attempt(db) -> Optional[FlexFetchLog]:
    return db.query(FlexFetchLog).order_by(desc(FlexFetchLog.started_at)).first()


def check_allowed(
    db, trigger: str, now: Optional[datetime] = None, force: bool = False
) -> Decision:
    """May a fetch with this trigger send a request to IBKR now?"""
    now = now or _utcnow()
    last = latest_attempt(db)
    if (
        last is not None
        and last.status == RUNNING
        and now - last.started_at < STALE_RUNNING
    ):
        return Decision(False, "A Flex fetch is already running.")
    blocked_until = last.blocked_until if last is not None else None
    blocked = blocked_until is not None and now < blocked_until

    if trigger == SCHEDULED:
        if blocked:
            return Decision(
                False,
                f"Blocked after IBKR error {last.error_code} until the next morning.",
                blocked_until,
            )
        slot = current_slot(now)
        since_slot = db.query(FlexFetchLog).filter(FlexFetchLog.started_at >= slot)
        if since_slot.filter(FlexFetchLog.trigger == SCHEDULED).first() is not None:
            return Decision(
                False, "This morning's scheduled fetch already ran.", next_slot(now)
            )
        if since_slot.filter(FlexFetchLog.status == SUCCESS).first() is not None:
            return Decision(
                False, "Already fetched since this morning's slot.", next_slot(now)
            )
        return Decision(True)

    if force:
        return Decision(True, "forced")
    if blocked and last.status == LOCKED_OUT:
        return Decision(
            False,
            "IBKR locked the Flex token out (error 1025); another request now would "
            "extend the lockout.",
            blocked_until,
        )
    if last is not None and now - last.started_at < MANUAL_MIN_GAP:
        return Decision(
            False,
            "The last Flex fetch was less than "
            f"{int(MANUAL_MIN_GAP.total_seconds() // 60)} minutes ago.",
            last.started_at + MANUAL_MIN_GAP,
        )
    return Decision(True)


@dataclass
class QueryOutcome:
    query: FlexQueryDefinition
    result: Any  # FlexQueryResult
    import_stats: Optional[Dict] = None


@dataclass
class FetchRun:
    """What one call of run_fetch did."""

    status: str
    message: str = ""
    error_code: Optional[str] = None
    blocked_until: Optional[datetime] = None
    retry_after: Optional[datetime] = None
    attempt_id: Optional[int] = None
    results: List[QueryOutcome] = field(default_factory=list)
    errors: List[Dict] = field(default_factory=list)

    @property
    def sent_request(self) -> bool:
        return self.attempt_id is not None


def _reconciliation_status(stats) -> Optional[str]:
    rec = stats.get("reconciliation") if isinstance(stats, dict) else None
    return rec.get("status") if isinstance(rec, dict) else None


async def run_fetch(
    trigger: str,
    *,
    import_fn: Optional[Callable] = None,
    queries: Optional[List[FlexQueryDefinition]] = None,
    token: Optional[str] = None,
    force: bool = False,
    client: Optional[FlexQueryClient] = None,
    now: Optional[datetime] = None,
) -> FetchRun:
    """Fetch (and import) every query once, if the policy allows it now.

    ``import_fn(result)`` imports each statement; its return value is kept in
    the outcome. Never raises for IBKR or import errors: they end the run and
    are recorded.
    """
    token = settings.flex_query.token if token is None else token
    queries = queries if queries is not None else settings.flex_query.get_all_queries()
    if not token or not queries:
        return FetchRun(NOT_CONFIGURED, "Flex token or query not configured.")
    if _lock.locked():
        return FetchRun(BUSY, "A Flex fetch is already running.")

    async with _lock:
        started = now or _utcnow()
        with get_db_context() as db:
            decision = check_allowed(db, trigger, started, force)
            if not decision.allowed:
                logger.info(f"Flex fetch ({trigger}) not sent: {decision.reason}")
                return FetchRun(
                    BLOCKED, decision.reason, retry_after=decision.retry_after
                )
            row = FlexFetchLog(
                trigger=trigger,
                started_at=started,
                status=RUNNING,
                queries=",".join(q.id for q in queries),
            )
            db.add(row)
            db.flush()
            run = FetchRun(SUCCESS, attempt_id=row.id)

        client = client or FlexQueryClient(token=token)
        for query in queries:
            try:
                result = await client.fetch_statement(
                    query_id=query.id,
                    query_name=query.name,
                    query_type=query.type,
                    save_raw=True,
                )
            except FlexQueryError as e:
                run.status, run.blocked_until = classify_error(e.error_code, started)
                run.error_code, run.message = e.error_code, e.message
                run.errors.append(
                    {
                        "query_id": query.id,
                        "error_code": e.error_code,
                        "error": e.message,
                    }
                )
                break  # never send another request after an IBKR error
            except Exception as e:  # network, parse: no retry either
                run.status, run.message = ERROR, str(e)
                run.errors.append({"query_id": query.id, "error": str(e)})
                break
            outcome = QueryOutcome(query, result)
            run.results.append(outcome)
            if import_fn is not None:
                try:
                    outcome.import_stats = import_fn(result)
                except Exception as e:
                    logger.exception(f"Importing Flex query {query.id} failed")
                    run.status, run.message = ERROR, f"Import failed: {e}"
                    run.errors.append({"query_id": query.id, "error": run.message})
                    break

        if run.status == SUCCESS:
            run.message = f"Fetched {len(run.results)} of {len(queries)} queries."
        to_dates = [o.result.to_date for o in run.results if o.result.to_date]
        rec = [_reconciliation_status(o.import_stats) for o in run.results]
        with get_db_context() as db:
            row = db.get(FlexFetchLog, run.attempt_id)
            row.finished_at = _utcnow()
            row.status = run.status
            row.error_code = run.error_code
            row.message = run.message
            row.blocked_until = run.blocked_until
            row.statement_to_date = max(to_dates) if to_dates else None
            row.reconciliation_status = next((r for r in rec if r), None)

        log = logger.info if run.status == SUCCESS else logger.warning
        log(f"Flex fetch ({trigger}) {run.status}: {run.message}")
        return run


def _row(row: Optional[FlexFetchLog]) -> Optional[Dict]:
    if row is None:
        return None
    return {
        "id": row.id,
        "trigger": row.trigger,
        "status": row.status,
        "started_at": row.started_at,
        "finished_at": row.finished_at,
        "error_code": row.error_code,
        "message": row.message,
        "blocked_until": row.blocked_until,
        "statement_to_date": row.statement_to_date,
        "reconciliation_status": row.reconciliation_status,
    }


def fetch_status(db, now: Optional[datetime] = None) -> Dict:
    """Last attempt, last success, next scheduled slot and whether a manual
    fetch would be sent now (datetimes are naive UTC)."""
    now = now or _utcnow()
    last = latest_attempt(db)
    last_success = (
        db.query(FlexFetchLog)
        .filter(FlexFetchLog.status == SUCCESS)
        .order_by(desc(FlexFetchLog.started_at))
        .first()
    )
    manual = check_allowed(db, MANUAL, now)
    blocked_until = last.blocked_until if last is not None else None
    return {
        "last_attempt": _row(last),
        "last_success": _row(last_success),
        "scheduled_enabled": settings.flex_query.scheduled_fetch_enabled,
        "schedule_time_hkt": settings.flex_query.schedule_time_hkt,
        "next_scheduled_at": next_slot(now),
        "blocked_until": blocked_until
        if blocked_until is not None and blocked_until > now
        else None,
        "manual_allowed": manual.allowed,
        "manual_reason": manual.reason,
        "manual_retry_after": manual.retry_after,
    }
