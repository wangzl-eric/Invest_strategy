"""Research lead (UP-24; owner decision DX44, 2026-11-30).

One weekly manager layer over the research factory. A scheduled agent (the research lead)
writes a weekly plan; the research-autopilot runs work its goals in order; a weekly scoreboard
counts the trials and the passes. This package holds the parts that need code:

* ``plan``       — the weekly plan's schema, check and goal updates;
* ``prior``      — the retired pass-chance tables (DX165), kept to replay finished studies;
* ``scoreboard`` — trials and passes per week from the signal ledger;
* ``deliverables`` — what a researcher hands over at each level (card → eda → spec →
  screen → proposal) and at the end of a theme, checked before the lead merges (DX54).

    python -m alpha_research.lead --help

Design: ``docs/plans/2026-11-30_research_lead_design.md``.
"""
