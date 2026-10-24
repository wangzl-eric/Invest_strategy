"""Idea funnel (EXECUTION_PLAN v2, WP-2.4): queue, lifecycle and screen write-back over
the IDEAS card fields in ``knowledge/reports/IDEAS.md``.

    python -m alpha_research.ideas queue            # ranked, dispatchable cards
    python -m alpha_research.ideas show IDEA-037    # one card
    python -m alpha_research.ideas status IDEA-047 selected
"""

from alpha_research.ideas.funnel import (
    QueueEntry,
    queue,
    record_screen,
    screen_summary,
    set_status,
)

__all__ = ["QueueEntry", "queue", "record_screen", "screen_summary", "set_status"]
