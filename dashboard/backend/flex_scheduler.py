"""Daily Flex statement fetch, once each morning HKT (dashboard plan A8).

The job only calls core.flex_fetch.run_fetch, which decides whether a request may
be sent and never retries. If the backend was down at the slot, a catch-up job a
minute after startup makes this morning's one attempt (the policy skips it when the
morning already had one).
"""

import logging
from datetime import datetime, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger

from core.config import settings
from core.flex_fetch import HKT, SCHEDULED, run_fetch
from core.flex_importer import import_flex_query_result

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler(timezone=HKT)

JOB_ID = "flex_daily_fetch"
CATCH_UP_DELAY = timedelta(seconds=60)


async def scheduled_flex_fetch():
    """The scheduled attempt: fetch and import every configured query once."""
    try:
        run = await run_fetch(SCHEDULED, import_fn=import_flex_query_result)
        logger.info(f"Scheduled Flex fetch: {run.status} {run.message}")
    except Exception as e:  # never let the job kill the scheduler
        logger.error(f"Scheduled Flex fetch failed: {e}", exc_info=True)


def start_flex_scheduler() -> bool:
    """Schedule the daily fetch; returns False when disabled or not configured."""
    cfg = settings.flex_query
    if not cfg.scheduled_fetch_enabled:
        logger.info(
            "Scheduled Flex fetch disabled (flex_query.scheduled_fetch_enabled)"
        )
        return False
    if not cfg.is_configured:
        logger.info("Scheduled Flex fetch not started: Flex token/query not configured")
        return False
    if scheduler.running:
        return True

    hour, minute = (int(part) for part in cfg.schedule_time_hkt.split(":"))
    scheduler.add_job(
        scheduled_flex_fetch,
        trigger=CronTrigger(hour=hour, minute=minute, timezone=HKT),
        id=JOB_ID,
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=3600,
    )
    scheduler.add_job(
        scheduled_flex_fetch,
        trigger=DateTrigger(run_date=datetime.now(HKT) + CATCH_UP_DELAY),
        id=f"{JOB_ID}_catch_up",
        replace_existing=True,
    )
    scheduler.start()
    logger.info(f"Flex fetch scheduled daily at {cfg.schedule_time_hkt} HKT")
    return True


def stop_flex_scheduler():
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Flex fetch scheduler stopped")
