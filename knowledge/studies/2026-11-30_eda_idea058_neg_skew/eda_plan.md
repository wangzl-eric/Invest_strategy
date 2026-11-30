# EDA plan — IDEA-058 negative skew is paid across asset classes

*Written 2026-11-30. Committed **before** any data run (DX42, design §3a step 3). Anything added
after the first data run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only, cut at the exploratory cutoff 2025-09-30. Universe: the 18 Track A core ETFs
(SPY, IWM, EFA, EEM, EWJ · SHY, IEF, TLT · TIP · LQD, HYG, EMB · GLD, SLV, USO, CPER, DBA, GSG),
daily total returns from 2006-01.*
*Pilot of the EDA step (UP-21). The card predates the step (IDEA-058 < IDEA-063) and both of its
forms were closed at triage on power, so this EDA tests the toolkit and whether the mechanism
stands in the data; it does not lead to a screen. The owner skipped the pilot review
(2026-11-30, "Skip it, go live").*

**Signal under study** (the card's sketch): minus the skewness of each ETF's daily log returns over
the trailing 252 sessions, ranked across the 18 ETFs. Called *the score* below.

## 1. Economic chain

- **Who:** lottery-seeking buyers overpay for assets that can jump up; holders who cannot sit
  through a sudden drop (drawdown-limited funds, hedgers) underpay for assets that can drop. For
  anyone to price the gap, the skew ordering must be stable enough to be known.
- **Pressure:** buying chases sharp rises (volume swells after up-jumps), while sharp drops in
  negatively skewed assets meet no matching buying.
- **Trace:** skewness is its own trait, not a relabelled volatility, beta, momentum or asset-class
  ordering.
- **Returns:** over the same window, assets with more negative realised skew earn more per unit of
  risk than assets with positive skew (the cross-sectional shape the theory predicts).

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `skew_rank_persistence` | who | The skew ranking is stable enough to be priced | Cross-sectional Spearman of the score with itself 21, 63, 126, 252 sessions earlier (NW t), against a placebo of the same score with names permuted each month | 63-session rank correlation 0.5–0.8, far above placebo | 63-session rank correlation not above placebo (t < 2) | descriptive |
| `volume_after_jumps` | pressure | Volume swells after up-jumps more than after down-jumps | ±3σ daily moves (σ = trailing 252-session sd, known on the day); abnormal volume = volume / trailing 63-session median, mean over the 5 sessions after; up vs down jumps, pooled across ETFs, NW t on the difference | up-jump abnormal volume higher by 5–20% | no difference (|t| < 2) or the opposite sign | descriptive |
| `skew_not_relabelled` | trace | Skew is not volatility, beta, momentum or asset class in disguise | P8 `redundancy`: daily rank correlations of the score with 252d vol, 252d beta to SPY, 12-1 momentum; residual share after those plus class dummies | residual share 0.4–0.7 | residual share < 0.30 (70% or more explained) | descriptive |
| `same_window_skew_vs_sharpe` | returns | In each calendar year, assets with more negative realised skew had higher realised Sharpe | Per year: cross-sectional Spearman of that year's skew with that year's Sharpe (same window, no forward pairing, the score is not used); mean over years with NW t | mean Spearman −0.1 to −0.3 | mean Spearman ≥ 0 | descriptive |
| `crash_comovement` | failure:equity_bear | In crashes the negatively skewed assets fall together | Average pairwise correlation of daily returns within the most negatively skewed third and within the most positively skewed third (thirds by full-sample skew), inside vs outside `equity_bear` | the negative-skew third's correlation rises more in `equity_bear` than the positive-skew third's | the rise is no larger for the negative-skew third | descriptive |
| `single_day_dominance` | failure:vol_spike | In a vol shock one day dominates the trailing skew, so the ranking is noise | Per ETF and date: largest single-day share of Σ|r − r̄|³ over the trailing 252 sessions; mean inside vs outside `vol_spike`; rank persistence of the score inside vs outside | share higher inside `vol_spike`, persistence lower | no difference in the share (ratio < 1.1) | descriptive |
| `post_publication` | failure:post_2021 | After publication the effect is traded away: dispersion or persistence of the score falls | Cross-sectional dispersion of the score and its 63-session rank persistence, 2008–2020 vs 2021–2025-09 | a fall in either | no fall in either (this only means no evidence of arbitrage, not that the premium survives) | descriptive |
| `not_a_fixed_ordering` | failure:fixed_trait | The ranking is not a fixed ordering of assets or classes | Variance of the daily rank decomposed into a fixed per-ETF effect, the time-varying class average, and the rest | fixed per-ETF effect < 25% | fixed per-ETF effect ≥ 50% of the rank's variance | descriptive |

## 3. Standard panels

- **P1 signal and input audit** — required: coverage and survivorship of the 18 ETFs (CPER from
  2011), missing structure, sentinels, duplicates, the score's distribution, its cross-sectional
  dispersion, ACF of its daily change, ADF, calendar effects.
- **P4 events, regimes and change over time** — required: the owner's event list (anchors verified
  against SPY / TLT / USO first); the score's cross-sectional dispersion by regime; 252-session
  rolling mean of the dispersion with CUSUM and mean breaks.
- **P8 redundancy** — required: the `skew_not_relabelled` row above.
- **P2 linear relation** — not used: the card is a cross-sectional rank, with no single pair of
  series whose beta is the mechanism.
- **P3 tails** — not used: the crash link is tested by in-regime co-movement (`crash_comovement`).
- **P5 multi-asset rotation** — used (cross-sectional card): return dispersion over time, PCA
  stability of the 18-ETF return panel, leader tenure and the rotation cycle of a ranking by
  trailing 21-session **return** (never by the score: a spread sorted on the score is a forward
  return grouped by the signal, a P7 look).
- **P6 futures curve** — not used: ETFs only.

## 4. P7 predictive looks (counted; at most 3)

- none

Reason: both forms of the card were closed at triage on power (expected $t$ 0.7–1.2 on this set),
so a counted look would spend a trial in family `defensive_vol` for no decision. The returns link
is checked descriptively above (same-window skew vs Sharpe), which is weak evidence by design.
