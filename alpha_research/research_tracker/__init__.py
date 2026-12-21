"""The research tracker: one entry file per PR, one chronological view (G220, owner decision DX172).

    python -m alpha_research.research_tracker new G220 --session bond-state --title "..."
    python -m alpha_research.research_tracker show [--since D] [--grep X]
    python -m alpha_research.research_tracker render            # make tracker
    python -m alpha_research.research_tracker check [paths...]  # pre-commit, unit test, audit check 7
    python -m alpha_research.research_tracker migrate-branch     # an open branch's tracker lines -> an entry file

``entries.py`` reads, checks and renders; ``migrate.py`` moves a branch's added lines of the frozen
``STRATEGY_TRACKER.md`` into an entry file. Guide: ``docs/guides/research_tracker.md``.
"""
