# EDA plan — IDEA-068 Linked baskets lead the laggard

*Written 2026-12-02 (researcher etf-theme-xs, plan goal G14). Committed and pushed **before** any
data run (DX42, design §3a step 3). Anything added after the first data run goes into `eda.md`
marked post hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7
predictive look reads the training period only, to 2021-12-31 (DX52).*
*Inputs: ETF bars (`ret` daily total return, `close` as traded and `volume`) for the 77 equity ETFs
of the theme pool (`config/universe/core_etfs.yaml`: every pick outside the 17 bond and 10 commodity
buckets and the two cash ETFs, the same set as IDEA-064 and IDEA-066), SPY among them; regime
states from `alpha_research/signals/regimes.py`. Sample: month-ends from 2001-01 at which a name
has 200 or more daily returns in the prior 252 sessions.*
*What was already seen before this plan (all on the card, none paired with a return ahead): the
month-end rank correlations of $S$ and of the score with 12-1 momentum, inverse volatility and the
own 21-session return, and the cross-sectional spread of $S$ by period (45 fresh month-ends from
2022-01 with an interquartile range of at least 1 pp). IDEA-066's two looks (ledger rows 30 and
31) paired 12-1 momentum, not this score, with forward returns.*

**Signals under study.**

- *Linked set* $L_{i,t}$: the 5 other baskets whose daily total returns over the 252 sessions to
  month-end $t$ correlate most with basket $i$'s (both with 200 or more returns in the window),
  leaving out any with a correlation of 0.95 or above (near-copies holding the same stocks).
- *Linked return* $S_{i,t}$: the mean over $L_{i,t}$ of the total return over the 21 sessions to $t$
  (at least 3 members with a return).
- *The score* $Z_{i,t}$: per month-end, the residual of a cross-sectional OLS of the rank of $S$ on
  the rank of the basket's own 21-session total return (5 or more names).
- *Dollar volume* $DV_{i,t}$: the mean over the 63 sessions to $t$ of close times volume. The
  *less-traded half* at $t$ is the names below the cross-sectional median of $DV$.
- *Comparison scores:* 12-1 momentum (`P.momentum_12_1` on the total-return index), inverse
  63-session volatility, the own 21-session return.

## 1. Economic chain

- **Who:** specialist holders of a single-country or single-sector basket react to shared news only
  when it shows in their own basket, so a basket absorbs news that reaches its linked baskets
  first with a delay of days to weeks.
- **Pressure:** the basket's own return and its linked set's return part ways often enough, and by
  enough, to leave a gap worth ranking.
- **Trace:** the links are a stable economic structure rather than noise: a basket's linked set
  changes slowly from one month-end to the next.
- **Returns:** the score ranks next month's returns, and more so among the less-traded baskets.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `weekly_correlation_exceeds_daily` | who | A delayed reaction makes the correlation of a basket with its linked set build up over a week: the correlation of 5-session returns is above that of daily returns | Per name and month-end, over the prior 252 sessions: correlation of the name's daily return with its linked set's mean daily return, and the same for non-overlapping 5-session returns; the cross-sectional mean of the weekly-minus-daily gap per month-end, then its mean over month-ends with a Newey-West $t$ (lag 12) | gap 0.02 or more, $t \ge 2$ | gap $\le 0$ | descriptive |
| `own_and_linked_part_ways` | pressure | The gap between the linked set's month and the basket's own month is large enough to rank on | Per month-end, the cross-sectional interquartile range of $S_{i,t} - R^{21}_{i,t}$ (own 21-session total return); its median over month-ends, and the share of month-ends with a range of 2 pp or more | median range 2 pp or more | median range under 1 pp | descriptive |
| `links_are_stable` | trace | A basket's linked set reflects a lasting economic link, not noise | Share of $L_{i,t}$ members still in $L_{i,t+1}$, pooled over names and month-ends; also at 12 months | 60% or more kept at one month | under 40% kept at one month | descriptive |
| `p7_score_rank_ic` | returns | The score ranks next month's total return (P7-1) | `predictive.run_look`: the month-end score $Z$ against the next 21-session total return, cross-sectional rank IC, training period only (to 2021-12-31) | mean rank IC positive, about 0.015 | mean rank IC $\le 0$ | predictive |
| `p7_score_rank_ic_less_traded` | returns | The lead is stronger where fewer traders carry the news across (P7-2) | `predictive.run_look`: the same score on the less-traded half of the names at each month-end only (the other half left out), same target, training period only | mean rank IC positive and above P7-1 | mean rank IC $\le 0$ | predictive |
| `everything_moves_together_in_a_spike` | failure:vol_spike | In a market-wide shock every basket moves on the same news, so there is little left to diffuse | Mean pairwise correlation of the 77 baskets' daily returns over the 63 sessions to the month-end, at `vol_spike` month-ends against the others; and the interquartile range of $S - R^{21}$ in the same split | mean correlation higher inside by 0.1 or more | not higher inside (difference $\le 0$) | descriptive |
| `linked_set_is_the_market_in_high_vol` | failure:high_vol | When correlations are high everywhere the linked set is close to the market and the score carries little that is specific | Correlation over the prior 63 sessions of the linked set's mean daily return with SPY's, averaged over names, inside `high_vol` against outside | higher inside by 0.05 or more | not higher inside (difference $\le 0$) | descriptive |
| `liquid_baskets_have_no_lag` | failure:not measurable | For the most-traded baskets the delay is gone before the month ends | The weekly-minus-daily correlation gap of the first row, for the most-traded third of names (by $DV$) against the least-traded third | the most-traded third's gap smaller by 0.02 or more | the most-traded third's gap not smaller (difference $\le 0$): the condition does not bite here | descriptive |
| `lag_shrinks_after_2021` | failure:post_2021 | Since the effect was published and fast money trades it, the lag has shrunk | The weekly-minus-daily gap of the first row, mean over `post_2021` month-ends to 2025-09-30 against the month-ends before | smaller after by 0.01 or more | not smaller after (difference $\ge 0$): the condition does not bite here | descriptive |

How the EDA's verdict on the card is read (fixed here): the mechanism is **supported** if the who
row and the pressure row hold; **not supported** if both are refuted. The card is **settled without
a trial** if P7-1 is $\le 0$. A supported card still goes to `lead prior` with honest `n_trials`
before any spec runs (the family `xs_momentum` then holds four earlier looks, this EDA's two and
the screen: 7), and only on a trial slot from the research lead; the screen must also beat the
momentum_12_1 baseline's mean IC, so the EDA reports P7-1 next to 12-1 momentum's training IC on
these ETFs from the recorded looks (about 0.024). This EDA writes and runs no spec.

## 3. Standard panels

- **P1 signal and input audit** — required: coverage, interior gaps and duplicates of the 77 ETFs'
  returns and volumes; zero-volume days; the distribution and ACF of the cross-sectional
  interquartile range of $S$ and of $Z$; the size of the linked sets and the near-copies left out.
- **P4 events, regimes and change over time** — required: the owner's event list (anchors verified
  first); the weekly-minus-daily gap and the spread of $S - R^{21}$ by regime (`vol_spike`,
  `high_vol`, `low_vol`, `equity_bear`, `post_2021`); 12-month rolling mean of the gap with CUSUM.
- **P8 redundancy** — required: `redundancy` of $Z$ against 12-1 momentum, inverse volatility,
  the own 21-session return and 252-session beta to SPY.
- **P2 linear relation** — not used: the card is a cross-sectional rank; its relation to the
  market is read through the linked set's correlation with SPY (row 7).
- **P3 tails** — not used: the thesis names no tail.
- **P5 multi-asset rotation** — used: `rank_persistence` of $Z$ at 1 and 3 months, to show how fast
  the score turns over against the monthly rebalance and the 30-day hold. `tercile_spread` is not
  used on forward returns: that would be a predictive look beyond the two declared.
- **P6 futures curve** — not used: ETFs only.

## 4. P7 predictive looks (counted; at most 3)

- P7-1: does the month-end linked-basket score (the 21-session return of each basket's five most correlated baskets, net of its own 21-session return by a per-date rank regression) across the theme pool's equity ETFs predict the next month's total return, mean rank IC, horizon 21 sessions, cross_sectional
- P7-2: does the same score predict the next month's total return among the less-traded half of the names (below the month-end median of 63-session dollar volume), mean rank IC, horizon 21 sessions, cross_sectional

Two looks, not three: each is a row in family `xs_momentum`, which already holds four looks, and
each lowers a later screen's power.

## 5. Not covered

- Links from input-output tables or trade maps (the source's own links) are not in the lake; the
  statistical links here may pick up shared exposures rather than customer and supplier ties.
- Whether part of the weekly-minus-daily gap comes from stale prices inside the baskets (country
  funds whose home markets close before New York) rather than slow reaction cannot be split with
  ETF closes alone.
- The score as an addition to the momentum rank, rather than as a standalone rank, is a different
  test and is not read here.
