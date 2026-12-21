### 2026-12-21 — G228: IDEA-109 EDA run: the Treasury futures 2s5s10s butterfly, close recommended (researcher session bond-state)
- Ran IDEA-109's EDA by its committed plan (a4afd2ae, §9 144b568f) on the lead's go of 2026-12-21. The daily ZT/ZF/ZN
  fly, neutral to the first two principal components, is the third component (0.14% of the legs' variance).
- Three looks recorded once (family `rates_curve`, signal ledger rows 85-87):
  - P7-1, the daily slope: t 0.35.
  - P7-2, the weekly pysystemtrade sample to 2010-05: t 0.32.
  - P7-3, the fixed book net of 1x costs: −0.47% a month, t −4.51, 112 training months.
- Checks:
  - `futures_vs_cash` refuted: correlation 0.24.
  - `reversion_speed` holds: VR(60) 0.75.
  - `episodes` holds: no episode past the 10% line, but not worth a sleeve at −5.64% a year.
- Recommendation: close. Failure review in eda.md §9: costs of 6% a year against a gross return near zero under every
  neighbouring choice. A post-hoc stress-only fade (gross +10% a year in `high_vol`, 218 sessions) is the one new
  hypothesis.
- The book's return and the reversion checks read only to 2021-12-31: the final run's verdict window, 2022-01 to
  2024-01, stays unseen (plan §9).
- Lineage M-192 to M-194 added. Owner page in Chinese with the `book_chart` curve. Event study of the three worst
  gross legs (pages git-ignored).
- Files: `knowledge/studies/2026-12-21_eda_treasury-butterfly/` (flydata.py, checks.py, run_looks.py,
  run_panels.py, run_events.py, build_page.py, eda.md, eda_results.json, p7_looks.json, data/*.json,
  data/book_daily.csv.gz, treasury_butterfly_eda.html, study.yaml), `knowledge/reports/IDEAS.md` (IDEA-109 `*eda:*`
  line), `knowledge/studies/INDEX.md`, `alpha_research/research/lineage/models.yaml`.
- Status: COMPLETE (lead decision pending)
