### 2026-12-22 — G247: findings library across cards (DX179) (researcher session spare-1)
- Owner DX179: the exploration findings of different cards go in one place, to brainstorm directions and new ideas from; a closed card's findings stay useful. Added `knowledge/shared/findings.py` (format, closed vocabularies, check, `python -m knowledge.shared.findings check|list`) and a `findings.yaml` in each of the 41 concluded exploration folders (137 findings, 2 to 5 each; 2 where a conclusion supports no more; numbers copied from each `eda.md`, checked to appear in it, nothing recomputed; IDEA-058's breadth line left out because it is the abolished pass-chance line, DX165). The home page has a view 发现库 at `/findings` (filters by product, driver, when, evidence, use; each finding links to its card and page) and each card page lists its own findings. `study_registry check` refuses a concluded exploration dated 2026-12-23 or later without a `findings.yaml`. No trial, no look, no data run.
- Files: `knowledge/shared/findings.py`, `knowledge/studies/*/findings.yaml` (41), `knowledge/shared/study_registry.py`, `alpha_research/research_pack/home/findings_view.py` (new), `page.py` (link, card list), `state.py` (reads the files), `server.py` (route), `tests/unit/test_findings_library.py`, `docs/plans/2026-11-19_eda_step_design.md`, `knowledge/studies/TEMPLATE.md`, `docs/guides/research_home_page.md`.
- Status: COMPLETE (PR open, not merged)

### 2026-12-22 — G247: the lead's pass over the 135 findings (research lead)
- Seven findings quoted t-values from before the lag correction of G238 (IDEA-058, 064, 066, 086, 103, 106 twice). They now
  give the re-read values (for example IDEA-058 2.97 → 1.91, IDEA-066 −2.15 → −1.12 and 2.26 → 1.78, IDEA-106 1.97 → 1.64)
  and point to `framework_audit/2026-12-22_g238_look_lag.md`. IDEA-058's two findings are marked as an input for another
  strategy, not as a strategy of their own. No recorded verdict changes.
- 85 sentences rewritten in plain Chinese; every number was looked up again in the study's own files (0 not found). A payer
  written as "the same as above" now names the payer, because a finding is read alone.
- The word check refuses more desk words (book, gate and sleeve in the old translation, internal state names).
- Files: `knowledge/studies/*/findings.yaml`, `knowledge/shared/findings.py`, `tests/unit/test_findings_library.py`
- Status: [COMPLETE]
