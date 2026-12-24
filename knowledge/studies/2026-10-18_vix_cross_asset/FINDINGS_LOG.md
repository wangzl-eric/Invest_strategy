# Findings log — VIX and cross-asset volatility

## 2026-10-18 — first pass (data to 2025-03-25)

1. **VIX level.** Median 17.6, mean 19.5, 95th percentile 33.1; above 30 on 8.1% of days since 1990.
   The peak close was 82.69 on 2020-03-16.
2. **Mean reversion.** Log-VIX half-life ≈ 36 trading days on average. The largest spikes retrace
   half their rise far faster: 2–6 sessions, and 14 for March 2020.
3. **Asymmetry.** Daily $\Delta$VIX vs SPY return: correlation −0.79. VIX rises about 1.39 points
   per −1% SPY day and falls about 0.96 per +1% day.
4. **Term structure.** VIX > VIX3M on 11% of days since 2006. Mean next-21-session SPY return by
   VIX/VIX3M: < 0.85 → +0.6%, 1.00–1.10 → +2.7%, > 1.10 → −1.8% (127 overlapping days,
   most of them in the autumn of 2008 and the spring of 2020, so about two episodes, not 127 cases).
5. **VRP.** VIX exceeded forward realised vol on 83% of days (mean +3.6, median +4.3 vol points).
   It went most negative in the month before shocks (Feb 2020, Sep–Oct 2008, Jul 2011, Jan 2018). This is so by
   definition: the gap subtracts the volatility of the next 21 sessions, so it could not be seen at the time and is no
   warning (note, 2026-12-24).
6. **Stock-bond hedge broke in 2021.** Daily SPY–TLT correlation −0.42 (2003–2020) → +0.05
   (2021 – Mar 2025). On VIX shock days TLT +1.0% / 10y −6.0 bp before, +0.2% / −0.8 bp after.
   In SPY's worst 10% of months TLT +4.1% before, −5.2% after (7 months). Consistent with
   IDEA-001 (stock-bond correlation as a regime).
7. **Gold.** Flat on VIX shock days in both eras (−0.1%). In worst equity months +2.3% before,
   −1.9% after.
8. **Other vol.** Daily % changes of VIX correlate 0.27 with MOVE and 0.40 with GVZ.
9. **By VIX regime** (next-day returns, prior-close quintile, annualised): SPY vol 8% → 34% from
   calmest to most stressed fifth; TLT vol 10% → 21%; GLD vol 15% → 23%.

**Caveats:** overlapping windows (effective samples far smaller than day counts); no significance
tests; the 2021 break is one regime over ~4 years; yfinance vol indices unverified.

**Follow-ups worth a card (owner's call):** stock-bond correlation regime as a sizing input for the
duration track (Track C); VIX/VIX3M inversion as a risk gate for the equity sleeve (Track D) —
both would need the formal screen with the embargo intact.

## 2026-10-18 — report: data sources and method notes

- Added a "Where the data come from" table (series, origin, check status, use) and a
  "Formulas and assumptions" drop-down to every section of the report.
- Found while documenting: samples that need SPY, TLT and GLD on the same day (shock days,
  era correlations, VIX quintiles) actually start 2004-11-19, GLD's first day, not 2003.
  None of SPY's worst months fall before 2005, so the worst-month table is unaffected.
- No CME data in this study yet. ES options (Databento, in the lake) are a candidate for a
  verified implied-vol series.
- Formulas in the report are now LaTeX, pre-rendered to SVG with MathJax 3 (the dashboard cannot
  load a CDN). Source: `report/formulas.html`; renderer: `knowledge/shared/study_dashboard/render_formulas.js`.

## 2026-10-19 — Is log VIX an OU process? (FIRV ch.2 test, `vix_drift.py`)

Method from FIRV ch.2 (Huggins & Schaller; notes in
`knowledge/books/2026-03-26_fixed_income_relative_value_analysis_2e/notes/ch02_notes.md`): fit a
constant-parameter OU as the baseline (same mapping as `fit_ou` in that book's notebook), then test
whether drift and diffusion depend on the state. Every estimator is also run on 200 Gaussian OU paths
simulated from the fit, to guard against the false tail nonlinearity that Chapman & Pearson (2000)
documented.

1. **OU baseline.** b = 0.9808 per session → κ = 0.0194, half-life 35.7 sessions, long-run level
   e^μ = 18.3. The kernel drift's equilibrium is at the same level, 18.2.
2. **Drift by level is close to linear.** The local-linear kernel drift stays inside the OU null band
   on 87% of the VIX grid. There is no clear "reverts faster when high" effect at a one-session
   horizon. The diffusion does depend on the level: the daily sd of log VIX goes from about 5.3% at
   VIX 10 to 8–9% at VIX 40+, against the OU constant of 6.7%.
3. **Half-life by horizon rejects one OU.** The implied half-life (h·ln2 / −ln b_h) is 36 sessions at
   h=1, 67 at 21 and 170 at 252. Under the simulated OU it stays at 28–87 at every horizon. The data
   leave the band from h ≈ 5.
4. **Two speeds.** Fitting the autocorrelation gives ρ(h) ≈ 0.27·b₁^h + 0.73·b₂^h, with a fast
   half-life of 17 sessions and a slow one of 270 sessions. It still misses the first days (it
   implies 53 at h=1 against 36 measured), so there is probably a third, jump-like fast part. That
   matches the spike table, where the largest spikes retrace half in 2–6 sessions.
5. **Observed half-life by starting level** is far slower than OU at both ends: 186–239 sessions from
   VIX below 14 and 64–112 from VIX 25–90. The kernel Monte Carlo, which depends on the level only,
   stays at about 32–46. So the slowness is memory, not a level effect.

**Reading:** the 36-session "half-life" is a blend. A spike's first leg fades in days to weeks, but
the regime (calm or stressed) persists for about a year. For FIRV-style trade sizing on VIX, use a
horizon-matched half-life, or a two-factor model, not ln2/κ.

**Caveats:** overlapping long-horizon regressions; about 35 years hold few independent slow cycles;
the Gaussian null has no jumps or volatility clustering (too narrow, but the horizon result clears
it by a wide margin); Silverman bandwidth on dependent data.

## 2026-10-19 — report made reproducible; template extracted

- `export_report.py` now rebuilds every CSV the dashboard attaches (`data/report/`) from
  `results.json` and `drift.json`, through the shared `ReportWriter`. It reproduces the published
  files except for one fix: the last weekly label was 2025-03-28 (a `W-FRI` period end, after the
  cutoff, though the data stop on 25 Mar). It is now clipped to 2025-03-25.
- This dashboard's layout, helpers and formula pipeline are now the shared template:
  `knowledge/shared/study_dashboard/TEMPLATE.md`.
