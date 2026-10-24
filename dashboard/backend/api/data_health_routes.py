"""Data Health API: Flex import reconciliation (plan A7) and Flex fetch status (A8)."""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from core.database import get_db
from core.flex_fetch import fetch_status
from core.provenance import hkt_display, report_date, utc_instant
from core.reconciliation import latest_runs
from dashboard.backend.auth import get_current_user_or_api_key

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/data-health", tags=["data-health"])


def _serialise_run(run: dict) -> dict:
    out = dict(run)
    # created_at is a naive-UTC instant; statement generation time is IBKR's (ET)
    out["created_at"] = utc_instant(run["created_at"])
    gen = run["statement_generated_at"]
    out["statement_generated_at"] = gen.isoformat() if gen else None
    out["period_start"] = report_date(run["period_start"])
    out["period_end"] = report_date(run["period_end"])
    out["checks"] = [
        {
            **check,
            "period_start": report_date(check["period_start"]),
            "period_end": report_date(check["period_end"]),
        }
        for check in run["checks"]
    ]
    return out


@router.get("/reconciliation")
async def get_reconciliation(
    account_id: Optional[str] = Query(None),
    limit: int = Query(10, ge=1, le=100, description="Number of import runs"),
    current_user: Optional = Depends(get_current_user_or_api_key),
    db: Session = Depends(get_db),
):
    """Reconciliation runs after each Flex import, newest first.

    ``latest`` is the newest run (its ``status`` is the worst of its checks);
    ``runs`` is the history. Check statuses: ok / warn / break / skipped.
    """
    runs = [_serialise_run(r) for r in latest_runs(db, account_id, limit)]
    return {"latest": runs[0] if runs else None, "runs": runs}


_INSTANTS = ("started_at", "finished_at", "blocked_until")


def _serialise_attempt(row: Optional[dict]) -> Optional[dict]:
    if row is None:
        return None
    out = dict(row)
    for key in _INSTANTS:
        out[key] = utc_instant(row[key])
    out["started_at_hkt"] = hkt_display(row["started_at"])
    out["statement_to_date"] = report_date(row["statement_to_date"])
    return out


@router.get("/flex-fetch")
async def get_flex_fetch_status(
    current_user: Optional = Depends(get_current_user_or_api_key),
    db: Session = Depends(get_db),
):
    """Last Flex fetch attempt and success, the next scheduled slot, and whether a
    manual fetch would be sent now (core.flex_fetch). Instants are ISO UTC."""
    status = fetch_status(db)
    status["last_attempt"] = _serialise_attempt(status["last_attempt"])
    status["last_success"] = _serialise_attempt(status["last_success"])
    status["next_scheduled_hkt"] = hkt_display(status["next_scheduled_at"])
    for key in ("next_scheduled_at", "blocked_until", "manual_retry_after"):
        status[key] = utc_instant(status[key])
    return status
