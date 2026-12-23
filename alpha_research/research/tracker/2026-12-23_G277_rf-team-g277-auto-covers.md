### 2026-12-23 — G277: a new run is drawn without anyone naming it first (research lead)
- The owner (DX188): a new card, its cover and its state must reach the home page by script. Found on the way: IDEA-070's cover showed its
  curve and its own page did not, because the lineage registry held the run under `#signal` while the page looks up the bare run.
- The card's own page now draws a run that has no lineage id yet as the cover's curve in large, and says the id is missing; before, it drew
  nothing. With an id it stays the shared chart with the movable start.
- `python -m alpha_research.lineage check` (pre-commit) refuses a `run` with a `#` part whose bare run has no entry. IDEA-070's book is now the
  bare run, its equal-weight line `#对照`; M-222, M-224 and M-226 go from `rejected` to `tested`, since the card counts as passed (DX186).
- Files: `alpha_research/research_pack/home/page.py`, `alpha_research/lineage/registry.py`, `alpha_research/research/lineage/models.yaml`,
  `docs/guides/{model_lineage,research_home_page}.md`, `tests/unit/{test_lineage,test_research_home}.py`
- Status: COMPLETE
