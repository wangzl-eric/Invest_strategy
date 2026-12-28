<!-- 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G183). -->
# Parameter sensitivity, in sample beside out of sample (G183)

- `plan.md`: written and committed before the tool and before any new number.
- Tool: `alpha_research/review/param_read.py`; guide `docs/guides/parameter_sensitivity.md`.
- `results/`: one json and one file of daily returns per book.
- `parameter_sensitivity.html`: the owner's page (Chinese), built by `build_page.py` from `results/` only.
- `sector_episodes.py`: the second book's three deepest drawdowns to 2021, a re-read of run `dbc75d7c`. Its three full pages
  (`episodes/`) draw the VIX day by day, exchange data, and stay on the owner's Mac; `results/sector_episodes.json` still names them.
