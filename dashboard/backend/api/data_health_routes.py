"""Data Health API: reconciliation results of the Flex imports (dashboard plan A7)."""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from core.database import get_db
from core.provenance import report_date, utc_instant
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
