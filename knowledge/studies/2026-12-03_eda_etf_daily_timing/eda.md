# EDA — IDEA-071 daily-trend-direction-with-vol-sizing-per-etf

*2026-12-03 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) · notebook: [eda.ipynb](eda.ipynb)*

> **Note 2026-12-24:** the pass chance and power numbers here were abolished on 2026-12-21 (DX165) and are history, not a reason. Made-up markets are no evidence (DX155). IDEA-071, reason in force: the one look, read after the close, had the wrong sign (t -2.28), and after commissions the timing book earned 4.2% a year against 7.3% for holding the same ETFs.

## 1. Economic logic

The card's thesis, in short. Slow reaction to news makes prices keep drifting for weeks in the
direction of the news. Volatility-targeting books, and holders with drawdown limits, must sell after vol
rises and buy back after it falls. Both kinds of flow continue after the first move, so an ETF's next
10 sessions should, on average, beat its own drift after an up-trend. Expected returns do not rise with
vol, so cutting size when the predicted vol is high should raise return per unit of risk. The payer
is whoever sells late into a move or is forced to cut at the low.

What the inputs showed (no forward return read):
- The **who** and **pressure** links hold. Fast and slow trend agree on 62.1% of days. Vol clusters:
  the median month-to-month Spearman of realised vol is 0.604.
- The **trace** link holds for vol and VIX and is undecided for trend. The VIX curve inverts in
  short bursts (median 2 sessions), and equity ETFs' realised vol tracks VIX (median correlation
  0.81). But the plain slow rule (sign of the 252-session return) flips 5.7 times a year, more often
  than the fast EWMAC 16/64 (4.4). A slow sign sitting near zero whipsaws. That is a cost concern, not
  a refutation.
- The **returns** bar is high. The median ETF had a positive 10-session excess return in 56.3% of
  windows (2008–2021). A long-or-cash timer gives up that drift every time it steps out.
- The planted-signal simulation turned up a feature of the method: a persistent past-return score has
  a negative within-ETF IC with forward returns even when there is no timing at all (Stambaugh bias,
  about −0.036 on synthetic paths). Section 6 reads every strength above that floor.

## 2. Implications: results

> Which day: `high_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `who_trend_agreement` | who | fast and slow trend agree most days and disagree around turns | agreement under 50% of days | holds — sign of the 21- and 252-session total return, 2008-01 to the cutoff | agreement_share 0.621, by_year {2008: 0.629, 2009: 0.47, 2010: 0.647, 2011: 0.606, 2012: 0.626, 2013: 0.678, 2014: 0.632, 2015: 0.636, 2016: 0.555, 2017: 0.688, 2018: 0.585, 2019: 0.633, 2020: 0.639, 2021: 0.606, 2022: 0.602, 2023: 0.586, 2024: 0.652, 2025: 0.688} |
| `vol_clusters` | pressure | high realised vol now means high vol over the next weeks | median Spearman across ETFs under 0.3 | holds — month-end 21-session vol vs the next month's, non-overlapping; future vol, not mean returns | median 0.604, p10 0.52, n_etfs 104 |
| `vix_term_bursts` | trace | the VIX curve inverts in short bursts and equity ETF vol moves with VIX | no bursts, or median equity-ETF correlation with VIX under 0.2 | holds — VIX/VIX3M above 1; correlation of 21-session realised vol with VIX, equity classes | inverted_share 0.105, bursts 105, burst_len_median 2, burst_len_p90 8.6, equity_rv_vix_corr_median 0.812 |
| `trend_flip_rates` | trace | slow trend flips 1-3 times a year, fast 4-12; turnover sets the cost bar | median fast flips above 20 a year | undecided — flips per year of sign(EWMAC 16/64) and sign(252-session return), 2008-01 to the cutoff | fast_median 4.4, slow_median 5.7, fast_p90 5.6, fast_cost_drag_bp_per_year_at_5bp 22.2 |
| `drift_bar` | returns | the share of up 10-session windows sets the bar a long-only timer must beat | cannot refute: sets the bar | holds — unconditional, not grouped by any signal; 2008-01 to 2021-12-31 | up_share_median 0.563, up_share_p10 0.504, up_share_p90 0.624, mean_excess_bp_per_day_median 2.78, by_class_up_share {'commodities': 0.501, 'credit': 0.61, 'equity_international': 0.553, 'equity_us_broad_style': 0.615, 'equity_us_sector_theme': 0.574, 'rates': 0.564} |
| `failure_bear_rebound` | failure:bear_rebound | trend rules flip more in V-shaped turns | cannot refute: describes exposure | holds — flips only, no returns | days_share 0.043, fast_flip_share_in_state 0.054, slow_flip_share_in_state 0.033 |
| `failure_vol_spike` | failure:vol_spike | vol sizing about halves the size in spikes | cannot refute: the return side is P7-2 | holds — plain vol target size (B3) with trailing 63-session vol; no returns ahead | days_share 0.077, b3_size_in_state 0.801, b3_size_out_of_state 0.864 |
| `failure_choppy` | failure:choppy | choppy stretches cluster in a few years | cannot refute: describes exposure | holds — 63-session flip count of the plain fast rule, averaged over ETFs; top fifth of days | top3_years {2025: 0.608, 2023: 0.516, 2022: 0.506}, base 0.208 |
| `failure_post_2021` | failure:post_2021 | feature behaviour after 2021 is like 2008-2021 | flip rates or vol persistence move by more than half | holds — inputs only; 2022-01 to the cutoff against 2008-2021 | pre {'fast_flips': 4.288, 'slow_flips': 5.198, 'vol_persistence': 0.591, 'vix_inverted_share': 0.118}, post {'fast_flips': 5.099, 'slow_flips': 6.978, 'vol_persistence': 0.523, 'vix_inverted_share': 0.058}, relative_change {'fast_flips': 0.189, 'slow_flips': 0.342, 'vol_persistence': -0.115} |

*Post hoc (added after the plan; not primary evidence):*

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `failure_costs` | failure:costs | daily turnover costs and the hold eat a plausible timing edge | an oracle trading the planted signal at IC 0.01 keeps alpha t >= 1.645 after 1x costs | holds — post-hoc; synthetic worlds at planted IC 0.01 (5 bp, the hold) and the plain fast rule's flips | fast_rule_flips_per_year 4.29, ml_turnover_per_year 18.1, ml_alpha_pct_per_year_net -0.75, oracle_alpha_pct_per_year_gross -0.03, oracle_alpha_pct_per_year_net -0.25, oracle_pass_share_net 0.05 |
<!-- eda-checks:end -->

> **Note 2026-12-24 on `vix_term_bursts`:** VIX and VIX3M carried an older value than the one then known on about a fifth of the sessions (rows lost when the series were joined). Read without that gap: share inverted 0.104, 123 bursts, 90th percentile length 7.0 sessions, correlation 0.809. "Short bursts" stands.

## 3. Standard panels

Numbers in `data/panels.json` (`panels.py`, inputs only).

- **P1 signal and input audit:**
  - 104 ETFs. First prices run from 2005-01-04 to 2016-09-14. 75 are live at the model start
    (2008-01-02) and 96 at the first test year (2012). No interior missing returns after any ETF's
    first price.
  - VIXCLS from 2005-01-04, VXVCLS (VIX3M) from 2007-12-05, with no missing day after 2008-01.
  - Each of the 24 features of the two models (16 trend, 8 vol) covers at least 98.1% of live ETF-days from 2008.
    Pooled robust $z$ above 8 is at most 0.023% of values for any continuous feature. `disagree` is
    0/1, so the outlier test does not apply to it.
  - **Known issue not masked:** the copper ETF's bad print (ETF-KI-2, 2014-12-04) is in the lake
    panel: −33.2% on 2014-12-04, then +49.9% the next session. The loader does not mask it. It
    changes the descriptive medians very little (one ETF of 104). Any real look must set those two
    returns to missing first. No real look was run (section 7).
- **P4 events, regimes and change over time:**
  - The VIX burst list, using the G31 rule (VIXCLS closes above 30), 2003-01 to 2025-09-30: 20 bursts
    at a 21-session merge gap and 12 at 63. The long ones are 2008-09-16 to 2009-07-09
    (205 sessions), 2011-08-05 to 2011-12-12 (90), 2020-02-28 to 2020-07-14 (95), and 2010-05 (41).
    Four fall after 2021: 2022-01, 2022-04, 2022-09 and 2025-04.
  - Regime shares of days, 2008-01 to 2025-09: `bear_rebound` 4.3%, `vol_spike` 7.7%, `high_vol`
    18.7%, `equity_bear` 6.6%.
  - Trend flips on `bear_rebound` days: 5.4% of fast flips against 4.3% of days, so V-turns cost
    the fast rule more flips. In `vol_spike` the plain vol-target size is 0.80 against 0.86
    outside: it does not halve.
  - Choppy stretches (the top fifth of the fast rule's 63-session flip count) cluster in 2025 (61%
    of days), 2023 (52%) and 2022 (51%), against 21% overall. This is after the training period.
  - Change after 2021: fast flips +19%, slow flips +34%, vol persistence −12% (0.591 to 0.523),
    and VIX inversion days roughly halve (11.8% to 5.8%). All are inside the plan's "moves by more
    than half" line.
- **P8 redundancy** (pooled Spearman, 213 month-ends, 2008-01 to 2025-09):
  - The trend features overlap heavily. The median absolute correlation inside the set is 0.53,
    and 8 pairs are above 0.9: `ewmac_8_32`–`ma_50` 0.97, `ret_252`–`ret_252_21` 0.96,
    `ewmac_32_128`–`ma_200` 0.96, and so on. The direction model has about 6–8 distinct trend
    inputs, not 16.
  - The vol features: median absolute correlation 0.42, max 0.95.
  - Between the two sets the median is 0.26 and the max 0.48 (fast trend against 21-session
    downside semivol, negative). An up-trend is also a calm market, so the direction and sizing
    models share part of their information.
  - Against G38's features where they overlap: 12-1 momentum has a correlation of −0.39 with
    63-session realised vol and −0.22 with log VIX. The direction score itself was not computed on
    real data, because no real look was run.
- **P2, P3, P5, P6:** not used (reasons in the plan).

## 4. Failure conditions

- `bear_rebound` (V-turns whipsaw trend): present but small. 4.3% of days, with fast flips a
  little over-represented (5.4%).
- `vol_spike` (sizing sells the low): the plain vol target cuts size only from 0.86 to 0.80 in
  spikes. The return side would have been P7-2, which was not run.
- Choppy markets (no proxy): measured by the fast rule's 63-session flip count. Choppiness
  clusters in 2022–2025, outside the training window, which is a risk for the holdout.
- `post_2021` (crowding changes the inputs): flips up 19–34%, vol persistence down 12%. The inputs
  still mean roughly the same thing.
- Costs at daily turnover (not measurable from inputs alone; **the plan's table had no row for this
  fifth failure condition, so `failure_costs` was added after the power check, marked post-hoc in
  the plan and in the table above. It reads flips and synthetic worlds only**): the plain fast rule's flips imply
  about 22 bp a year at 5 bp a side. The ML book turns over 12–17 times a year in the synthetic
  worlds (section 6).

## 5. Spec choices

Fixed in the plan before any data, not searched. No spec is proposed (section 8), so these are
the plan's settings, recorded:
- Scope: time series, one shared model on all 104 ETFs (owner, 2026-12-03), with a six-class
  asset tag and no ticker feature.
- Horizon: 10 sessions. Purge 10 plus embargo 10. Yearly expanding refits, test years 2012–2021.
- Rebalance: daily. Weights are set after the close and earned over the next session, and the
  30-day hold applies to the 60 ETFs that carry it.
- Universe: the 104 core ETFs (44 trade freely, 60 carry the hold; counts only).

## 6. Prior and power

**Prior (card, written before any data):** timing IC 0.01 at 10 sessions beyond drift (range
0–0.02). Honest `n_trials` 8. The table power from `lead power` was 0.287 at 0.01; the card said this
overstates it (the table stops at $n$ 7, the score is long-biased, and 60 of 104 names carry the hold).

**Critical values, fixed before any real look** (`null.py`, 1,000 null panels, seeds
500000–500999, `data/null_critical_values.json`). Score persistence and cross-ETF correlation come
from the 20 strength-0 worlds: direction score ac1 0.90 and xcorr 0.25, size 0.96 and 0.27, weight
0.73 and 0.17.

| look | $c_k$ (95th pct of null $t$) | 5th pct | share of null $t$ above 1.645 |
|---|---|---|---|
| P7-1 direction score | **1.99** | −1.81 | 8.7% |
| P7-2 size | 2.03 | **−1.79** (the low side is used) | 9.4% |
| P7-3 combined weight | **1.78** | −1.78 | 6.9% |

**Synthetic power through the exact pipeline** (`power.py`, 80 worlds, seeds `10000·strength·1000 +
0..19`, `data/power_runs.csv`). Pass in a world = P7-1 $t > c_1$ **and** spanning alpha vs B1 with
$t \ge 1.645$ after 5 bp and the hold.

| planted IC beyond drift | 0 | 0.005 | **0.01** | 0.02 |
|---|---|---|---|---|
| P7-1 $t$, mean (sd) | 0.76 (1.17) | 0.47 (1.13) | 0.38 (1.11) | 0.67 (1.18) |
| P7-1 $t > c_1$ | 20% | 15% | 10% | 15% |
| P7-3 $t > c_3$ | 10% | 5% | 10% | 0% |
| spanning alpha $t$, mean | −0.99 | −1.03 | −1.10 | −1.16 |
| alpha, % a year, mean | −0.8 | −0.8 | −0.7 | −0.9 |
| **power (both)** | **0/20** | **0/20** | **0/20** | **0/20** |
| turnover, one-way a year | 18.1 | 18.4 | 18.1 | 17.4 |
| average weight | 0.74 | 0.71 | 0.73 | 0.72 |

- **Power at the plausible strength 0.01 is 0/20** (one-sided 95% upper bound about 0.14). That is
  below 0.20: theme stop condition 2.
- The false-positive rate of the pass rule at strength 0 is 0/20, inside the 0.10 line. P7-1 alone
  clears $c_1$ in 20% of strength-0 worlds (mean $t$ 0.76, not 0). The fitted direction score picks up
  a small-sample artefact of the within-ETF test even with no timing. The AR(1) null behind $c_1$ does
  not reproduce it, so $c_1$ is too low for this pipeline. A real P7-1 look would have needed a higher
  bar. This is recorded here and was not acted on, because no real look is run.
- The model does not recover the planted signal: the direction score's IC does not rise with the
  planted strength (0.014, 0.010, 0.010, 0.012). The settings did not break (trees split), so the
  plan's one allowed retune does not apply. And the next check shows a retune could not help.
- **Oracle diagnostic** (`oracle.py`, same 80 worlds, synthetic only, not a look). The book trades
  the planted signal itself (long when the planted $z > 0$, size 1) with the same hold, costs and
  test. Gross alpha vs B1: −0.89%, +0.06%, −0.03% and +0.29% a year at strengths 0, 0.005, 0.01
  and 0.02 ($t$ −0.67, 0.00, −0.11, 0.13). After 5 bp: −1.11%, −0.16%, −0.25% and +0.08%. The pass
  rate on alpha is 1/80. At turnover 4.3 a year, an edge of IC 0.01–0.02 at 10 sessions is worth at
  most about 0.3% a year to an equal-sleeve book. With 104 ETFs correlated at 0.51 (the real median),
  10 years cannot show that apart from noise. The ML book trades 18 times a year: about 0.9% a year
  at 5 bp, more than the whole edge.

**Correction, 2026-12-03 (G40, review theme_stop-7 F1).** The numbers recorded above stay as they
are. Three readings change:
- *Turnover.* Section 4 says the ML book turns over "12–17 times a year". The per-world means are
  17.4–18.4 (range 11.1–23.4), so section 6's 18 is the right figure.
- *The oracle is read against zero above, but the test's own null is off-centre.* At strength 0, with
  no edge at all, the oracle's gross alpha against B1 is −0.89% a year (mean $t$ −0.67) and the ML
  book's alpha $t$ averages −0.99. Read against the strength-0 worlds instead, the planted edge adds
  about +0.86% a year gross at IC 0.01 and +1.18% at 0.02. The oracle's costs are only about 0.22% a
  year (turnover about 4.3). So "costs eat the edge" holds for the ML book only (turnover about 18,
  about 0.9% a year at 5 bp), not for the oracle. The oracle fails on noise, not on costs. The stop
  holds against a null-centred bar too: the ML book's P7-1 share is 0.05 at every strength and its
  alpha share is 0.05 / 0.05 / 0.00.
- *The `failure_costs` row (section 2) reads "holds".* That over-states the cost part, for the same
  reason.
- *The cause of the off-centre null, from a synthetic check in G40*
  (`alpha_research/research/themes/etf-daily-timing/g40_synthetic.py bias`, 20 worlds, no hold). B1
  uses the book's in-sample average weight, and a trend weight correlates with past returns. That
  accounts for about half of the bias: the oracle's gross alpha at strength 0 moves from −0.92% a year
  to −0.49% with a past-only expanding weight in B1, and to −0.43% with the 2008–2011 weight. The
  other half is unverified. The P7-1 side (20% of noise worlds above $c_1$) is also unverified.
- The lesson for any later timing EDA: centre the pass rule on the pipeline's own strength-0 runs
  (or give B1 an out-of-sample weight) before reading power.

## 7. Predictive looks

Predictive looks: 1

*(0 when this section was written. Set to 1 on 2026-12-21, goal G200: the look of the 2026-12-03 addendum below now has its ledger row.)*

None was run. The synthetic power check (section 6) stopped the EDA before the first look, as plan
§8 and §10 step 3 say, so P7-1, P7-2 and P7-3 stay unspent. The plan's critical values are in
section 6. The copper ETF's unmasked bad print (P1) would have had to be masked first.

A look reads the training period only, to 2021-12-31 (DX52). For each look: the question, its
clock, the statistic and the ledger row.

**2026-12-03 addendum (G41, owner request DX62, after the close).** One look was spent after this
section was written: P7-3 on data to 2021-12-31, for the owner's out-of-sample curve. The count is now
one in fact, P7-1 and P7-2 still unspent. The count line above stays as recorded, because the signal
ledger cannot hold a non-trial look (PP-077) and `eda check` compares the two. P7-3 pooled
within-ETF t = −2.28 (104 ETFs, 2,507 dates), below the one-sided bar 1.78, so it does not pass; the
negative side was not planned and is not read as a result. Record, curve and costs:
[real_curve/report.md](real_curve/report.md), [real_curve/look.json](real_curve/look.json). The
numbers and the recommendation above stay. *Corrected 2026-12-24:* this line first called the curve no evidence, because the
method found nothing in made-up worlds (0/20); made-up worlds no longer count (DX155). The curve is the real-data evidence,
2012 to 2021 after IBKR's tiered commissions: the timing book earned 4.2% a year against 7.3% for simply holding the same
ETFs, and per unit of volatility 0.50 against 0.67.

**2026-12-21 addendum (G200).** The look above is now in the signal ledger as a late row, `eda:IDEA-071:P7-3`
(`EDA_LOOK`, family `ts_momentum`, one-sided p 0.99), and in [p7_looks.json](p7_looks.json). The reason given above for
leaving it out did not hold: a look of a card has had its own ledger verdict since 2026-11-30. Nothing was run again. The
row has no family-adjusted p, because none was computed at the time.

## 8. Conclusion

Recommendation: close
Reason: The input links hold (trend states agree 62% of days, vol clusters at 0.60, VIX bursts are short), but on real data the timing does not pay: the one look, read after the close (P7-3, $t$ -2.28), points against the idea, and in 2012-2021 the timing book earned 4.2% a year after commissions against 7.3% for holding the same ETFs (0.50 against 0.67 per unit of volatility; both added 2026-12-24). History, the reason of 2026-12-03: at the plausible timing IC of 0.01 the pass rule fired in 0/20 synthetic worlds, below the 0.20 stop line, and even an oracle on the planted signal showed no book alpha after costs, so no real look was spent before the close; made-up worlds and that line no longer count (DX155, DX165).
Concluded: 2026-12-03
Lead decision: close (lead, 2026-12-03)

The researcher writes the first three lines: exactly one recommendation (a spec as carded; the
card kept as a conditioner of a book; a narrower scope or universe; or close the card), one or
two sentences of reason, and the date. The research lead writes the decision at the next shift
(owner decision DX54), as `Lead decision: <one of the four> (lead, YYYY-MM-DD)`; a `close` or
`conditioner` decision goes in the daily digest, and the owner can overrule it.
