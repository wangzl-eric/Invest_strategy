"""Research lead (UP-24; owner decision DX44, 2026-11-30).

One weekly manager layer over the research factory. A scheduled agent (the research lead)
writes a weekly plan; the research-autopilot runs work its goals in order; every trial
carries a pass probability written before it runs; a weekly scoreboard counts the trials
that had a fair chance to pass. This package holds the parts that need code:

* ``plan``       — the weekly plan's schema, check and goal updates;
* ``prior``      — ``prior.json`` beside a spec: the expected IC and the pass probability
  the UP-8 planted-signal study gives for it;
* ``scoreboard`` — trials per week from the signal ledger, and how many were powered;
* ``deliverables`` — what a researcher hands over at each level (card → eda → spec →
  screen → proposal) and at the end of a theme, checked before the lead merges (DX55).

    python -m alpha_research.lead --help

Design: ``docs/plans/2026-11-30_research_lead_design.md``.
"""
