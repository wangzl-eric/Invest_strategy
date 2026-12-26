# EDA — IDEA-058 negative skew is paid across asset classes

*2026-11-30 · data to 2025-09-30 (lake only, 18 Track A core ETFs, daily, 2006-01 →) · plan:
[eda_plan.md](eda_plan.md) (committed first, e740c2a) · notebook: [eda.ipynb](eda.ipynb) ·
results: [eda_results.json](eda_results.json) · UP-21 pilot (DX42), owner skipped the pilot review.*

**In one line.** The skew ordering is real, persistent and mostly its own trait, but the two links
that would make anyone *pay* for it are not in the data. Lottery buying does not show in volume,
and same-window skew does not go with Sharpe. On 18 ETFs the mechanism does not stand. This agrees
with the card's triage (closed on power), and adds a reason beyond power.

## 1. Economic logic

The card says two groups pay. Lottery-seeking buyers overpay for assets that can jump up, and
holders who cannot sit through a sudden drop underpay for assets that can fall. For that to be a
premium on this set, three things must hold. The skew ordering must be stable enough to be known
(**who**). The buying pressure must leave a trace in trading (**pressure**). And over a window, the
negatively skewed assets must earn more per unit of risk than the positively skewed ones
(**returns**).

The data give the first link and the trace (skew is its own trait), and withhold the other two:

- **Stable:** the ordering persists, with rank correlation 0.70 at 63 sessions against a placebo of 0.00.
- **Its own trait:** it is not volatility, beta or momentum relabelled; 41% of its cross-sectional
  variance is left after those and the asset classes.
- **No pressure:** volume does not swell more after up-jumps than after down-jumps. It is the other
  way round: abnormal volume over the next 5 sessions is 1.84 after up-jumps and 2.02 after
  down-jumps ($t = -2.8$). Down-jumps draw panic selling, not lottery buying.
- **No returns:** in each calendar year, the cross-sectional rank correlation of skew with Sharpe
  averages +0.04 ($t = 0.6$, 19 years, negative in 9).

**Reading:** on 18 diversified ETFs, skewness sorts assets by their crash shape (EMB, USO, SLV,
GSG, IWM and LQD at the negative end), and that shape is borne by the holder in crashes (see
`crash_comovement`). But nothing in this set shows anyone paying a premium for it. The published
premium is a sort *within* asset classes on futures; the card's within-class form still waits on
data (UP-6).

## 2. Implications: results

> Which day: `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Chain links refuted:** volume_after_jumps (pressure), same_window_skew_vs_sharpe (returns).
> **Failure rows refuted by their own line (read each row for which way it was asked):** single_day_dominance (vol_spike).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `skew_rank_persistence` | who | The skew ranking is stable enough to be priced | 63-session rank correlation not above placebo (t < 2) | holds — the ranking persists for months | rho_21 0.875, rho_63 0.696, rho_126 0.484, rho_252 0.197, t_63 29.2, placebo_63 -0.00242 |
| `volume_after_jumps` | pressure | Volume swells after up-jumps more than after down-jumps | no difference (|t| < 2) or the opposite sign | **refuted** — down-jumps draw as much or more volume than up-jumps (no sign of lottery buying) | n_up 548, n_down 749, abn_vol_up 1.84, abn_vol_down 2.02, diff -0.18, t -2.77, day0_up 2.9, day0_down 2.85 |
| `skew_not_relabelled` | trace | Skew is not volatility, beta, momentum or asset class in disguise | residual share < 0.30 (70% or more explained) | holds — most of the ranking is its own | rho_vol_252 0.177, rho_beta_spy_252 0.16, rho_mom_12_1 0.0918, residual_share 0.414 |
| `same_window_skew_vs_sharpe` | returns | In each calendar year, assets with more negative realised skew had higher realised Sharpe | mean Spearman >= 0 | **refuted** — positively skewed assets did as well or better | mean_spearman 0.043, t 0.637, years 19, share_negative 0.474 |
| `crash_comovement` | failure:equity_bear | In crashes the negatively skewed assets fall together | the correlation rise in equity_bear is no larger for the negative-skew third | holds — the negative-skew third locks together in crashes | neg_corr_in 0.337, neg_corr_out 0.288, neg_rise 0.0485, pos_corr_in 0.176, pos_corr_out 0.177, pos_rise -0.000401, neg_third EMB, USO, SLV, GSG, IWM, LQD, pos_third EEM, IEF, TIP, CPER, HYG, SHY |
| `single_day_dominance` | failure:vol_spike | In a vol shock one day dominates the trailing skew, so the ranking is noise | no difference in the single-day share (ratio < 1.1) | **refuted** — single days do not dominate more in spikes | share_in 0.179, share_out 0.164, ratio 1.09, rho21_in 0.72, rho21_out 0.888, days_in 383 |
| `post_publication` | failure:post_2021 | After publication the effect is traded away: dispersion or persistence of the score falls | no fall in either | holds — the score flattened or churned more after 2021 | disp_pre 0.497, disp_post 0.414, rho63_pre 0.683, rho63_post 0.713, disp_ratio 0.832 |
| `not_a_fixed_ordering` | failure:fixed_trait | The ranking is not a fixed ordering of assets or classes | fixed per-ETF effect >= 50% of the rank's variance | holds — the ranking moves; it is not a static allocation | fixed_etf_share 0.113, class_by_date_share 0.39 |
<!-- eda-checks:end -->

**Post hoc (seen after the plan; not primary evidence).** The score's cross-sectional dispersion
sits on a plateau from 2020-03 to 2021-04 (mean breaks 2020-03-09 and 2021-04-21). That plateau is
one week of EMB returns (−8.1% on 2020-03-09, then −4.5% and −4.9%) held inside the 252-session
window for exactly a year. So the `vol_spike` failure is real, but it shows up as a **one-year
echo after the spike**, not during it: that is why the planned check, which looked only at spike
days, fell short of its bar (share ratio 1.09 < 1.1, though 21-session rank persistence did fall
from 0.89 to 0.72 inside spikes). A later card built on a trailing higher moment should state its
failure proxy as "within 252 sessions after a spike".

## 3. Standard panels

- **P1 signal and input audit:**
  - *Coverage and missing data:* all 18 ETFs are present to the cutoff with no interior gaps. Seven
    enter late (HYG 2007-04, EMB 2007-12, CPER 2011-11, DBA, GSG, SLV and USO in 2006–07), and none
    exits.
  - *Data error found (logged as ETF-KI-2):* **CPER 2014-12-04 is a bad print.** The close is 13.05
    between 19.52 and 19.56, on zero volume, so the series shows −33% then +50% and the score jumps
    to 13 that day. CPER also has 329 zero-volume days and 373 zero returns, so treat it as thin
    before about 2016. The lake is not patched; the issue is logged in the data tracker with a fix.
  - *Score distribution:* the score's scale differs across ETFs (largest sd / smallest sd = 4.5),
    so compare ranks, not levels. Its daily change has lag-1 autocorrelation of −0.08 on average and
    nothing beyond. The level is stationary for 17 of 18 ETFs (ADF $p<0.05$). There is no weekday,
    month-end or quarter-end effect in the dispersion ($|t| < 1.6$).
  - *Dispersion collapses:* the score's cross-sectional dispersion is in a "collapse" (63-session
    mean below its own 20th percentile) on 19% of dates. These are mostly 2007, 2014–2016 and
    2023–2025, the calm stretches.
- **P4 events, regimes and change over time:**
  - *Event dates:* 19 of the owner's 20 anchors match a large move in SPY, TLT or USO. The miss is
    the yuan devaluation (2015-08-11): its policy date moved none of the three, and the market's
    drop came on 2015-08-24. I kept the owner's date and noted the gap here.
  - *By regime:* dispersion is higher in `equity_bear` (0.57 vs 0.46) and in `vol_spike` (0.55 vs
    0.46), and lower after 2021 (0.41 vs 0.49).
  - *Breaks:* CUSUM rejects a constant mean ($p = 0.006$, peak 2016-09). Mean breaks are at
    2016-09-07, 2020-03-09 and 2021-04-21; the last two are the EMB echo above.
  - Chart: ![dispersion](eda_assets/p4_dispersion.png)
- **P5 multi-asset rotation** (on a trailing 21-session return ranking, not the score):
  - *Return dispersion:* double in `equity_bear` (0.019 vs 0.009).
  - *Short-horizon ranking:* the 21-session return ranking reshuffles fully within a month (rank
    correlation −0.01 at 21 sessions), and leaders stay 3 sessions at the median. There is no
    rotation cycle worth trading at monthly frequency.
  - *Return panel PCA:* PC1 explains 39% of the 18-ETF return panel (30–48%), with stable loadings
    (|cos| 0.995 on average).
  - Chart: ![who and P5](eda_assets/who_p5.png)
- **P8 redundancy:** the score's mean rank correlation is 0.18 with 252-session volatility, 0.16
  with beta to SPY and 0.09 with 12-1 momentum. The residual share after those plus asset-class
  dummies is 0.41, so skew is its own trait (also the `trace` row).
- **P2, P3, P6:** not used (reasons in the plan).

## 4. Failure conditions

| condition | proxy | found? | evidence |
|---|---|---|---|
| crash: negatively skewed assets fall together | `equity_bear` | **yes** | average pairwise correlation within the negative-skew third rises from 0.29 to 0.34 in `equity_bear`; the positive-skew third's does not move (0.18 → 0.18) |
| vol shock makes the ranking noise | `vol_spike` | **yes, with a lag** (post hoc) | below the plan's bar on spike days (1.09 < 1.1), but rank persistence falls inside spikes (0.89 → 0.72), and one spike sets the ranking for the next 252 sessions (EMB, 2020-03 → 2021-04) |
| published and traded away | `post_2021` | **partly** | dispersion of the score fell by 17% after 2021; persistence did not (0.68 → 0.71). That is no evidence of arbitrage, and no proof the premium survives |
| only a fixed ordering of classes | signal alone | **no** | a fixed per-ETF effect is 11% of the rank's variance and the time-varying class average 39%, matching the card's triage (12–14% / 36%) |

## 5. Spec choices

None: this EDA does not lead to a screen. Both of the card's forms stay closed at triage. If the
within-class futures form ever becomes testable (UP-6 data):

- start the window *after* a spike has left it, or use a robust skew measure (quantile-based, such
  as Bowley's) so that one day cannot set the score for a year;
- drop or forward-fill CPER 2014-12-04.

## 6. Prior and power

Unchanged from the card's written prior: rank IC 0.012–0.02, expected $t$ 0.7–1.2 on the 18-ETF
set. This EDA lowers the prior's credibility rather than its size. The pressure link points the
wrong way, and the same-window skew–Sharpe relation is flat, so the case for even the low end now
rests on the published futures evidence alone.

## 7. Predictive looks

Predictive looks: 0

(None declared: a counted look in family `defensive_vol` would spend a trial for no decision.)
