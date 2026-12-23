"""The owner's research home page (G191, 2026-12-20): one live, local page over the research records.

``python -m alpha_research.research_pack home serve`` draws it from the sources on every request. Repository facts are
read from a git ref (``origin/main``), never from a working tree; the ledger and the pool read-only from the shared
database; the team's queue from two small files the lead writes. Guide: ``docs/guides/research_home_page.md``.

* :mod:`.gitsrc`  — read files, blobs and merge history of one commit.
* :mod:`.charter` — METHODOLOGY.md and its Chinese text, and the check that they agree.
* :mod:`.pipeline` — every card's stage, list and reason.
* :mod:`.effort`  — merged PRs by kind, trials and reviews by week.
* :mod:`.bridge`  — ``queue.json`` and ``topic_notes.json``: schema, check, writer.
* :mod:`.threads` — one dated thread per card.
* :mod:`.state`   — everything above, cached by source, each with its read time.
* :mod:`.basket` — the 策略篮子 page: saved strategies held together, and the owner's list of baskets (G278).
* :mod:`.page`, :mod:`.server` — the HTML and the local server.
"""
