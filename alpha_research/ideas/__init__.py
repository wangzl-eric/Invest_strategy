"""Idea funnel (EXECUTION_PLAN v2, WP-2.4): queue, lifecycle and screen write-back over
the IDEAS card fields in ``knowledge/reports/IDEAS.md``.

    python -m alpha_research.ideas queue            # ranked, dispatchable cards
    python -m alpha_research.ideas show IDEA-037    # one card
    python -m alpha_research.ideas status IDEA-047 selected
    python -m alpha_research.ideas inputs           # conditioner / risk cards kept as inputs
"""

from alpha_research.ideas.funnel import (
    InputEntry,
    QueueEntry,
    inputs,
    queue,
    record_screen,
    screen_summary,
    set_role,
    set_status,
)

__all__ = [
    "InputEntry",
    "QueueEntry",
    "inputs",
    "queue",
    "record_screen",
    "screen_summary",
    "set_role",
    "set_status",
]
