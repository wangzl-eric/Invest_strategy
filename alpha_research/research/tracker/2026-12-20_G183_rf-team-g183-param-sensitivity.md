---
section: Base book of documented premia (theme base-book, G101, DX107)
---

### 2026-12-20 — RF-TEAM G183: parameter sensitivity in sample beside out of sample, a tool that only shows, and its first two reads (researcher session rf-team-g160-bond-state)
- Why: principle 4 of the charter (DX158, a plateau and not a spike) had no check. Plan committed first. Tool `alpha_research/review/param_read.py`: a separate module and command that calls the recorded entrypoint with every number of the manifest halved, times 0.8, 1.2 and doubled. No gate, no verdict input, no trial; no existing code file changed; trend speeds between Carver's printed ones are filled only inside the tool's process.
- Both recorded books come back (`d8cba4eb` to 7e-14 on 4112 days, `dbc75d7c` to 6e-17 on 2371), then to 2021-12-31: `rp_trend_book_v1` 0.53 to 0.68 around 0.62 (11 numbers), `sector_rotation_v1` 0.83 to 0.87 around 0.85 (6 numbers). No flag.
- **The flag cannot judge either book:** equal weights with no strategy keep 61% and 96% of the Sharpe ratio. Net of beta to its basket the sector book has 0.26, standard error 0.33: no skill seen. Proposal (post hoc, not built): a state "cannot judge", and then read the own part.
- Choosing the best setting on past years added 0.03 on average over four later periods (first book) and came 19th of 24 in the one period of the second.
- Plan amendment 1: the second book's credit series has no day before 2023-10 (FRED-KI-1), in the recorded run too, so its credit tilt never worked in these years. Written before the run, committed after it (a hook had refused the commit).
- Episode review of `dbc75d7c` to 2021 (2020, 2018, August 2015): the market fell, moving between sectors did not help. Observed, not tested. New lineage id M-140 (the equal-weight basket).
- Files: `alpha_research/review/param_read.py`, `tests/unit/test_param_read.py`, `docs/guides/parameter_sensitivity.md`, `knowledge/studies/2026-12-20_param_sensitivity/`
- 2026-12-21, after the independent check G192 (PR #374; every number reproduced, hold on two points): the page, guide and docstring now say that numbers written in the code are not reached, and name them. The check moved the sector book's three score weights: 0.83 to 0.86 against 0.85, reading unchanged. Open: the registry-version change after PR #368 merges.
- Status: [COMPLETE; waits for PR #368, then the second point, then the lead]
