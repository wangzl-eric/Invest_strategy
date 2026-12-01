# EDA plan — IDEA-064 Equity baskets near their 52-week high keep rising

*Written 2026-12-01 (researcher etf-theme-xs, plan goal G2). Committed and pushed **before** any
data run (DX42, design §3a step 3). Anything added after the first data run goes into `eda.md`
marked post hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7
predictive look reads the training period only, to 2021-12-31 (DX52).*
*Inputs: ETF bars (`close` as traded, `ret` daily total return, `volume`) for the 77 equity ETFs of
the theme pool (`config/universe/core_etfs.yaml`: every pick outside the 17 bond and 10 commodity
buckets and the two cash ETFs), SPY among them; regime states from
`alpha_research/signals/regimes.py`. Sample: from the first month-end at which a name has 252
sessions of prices; 32 names qualify by 2002, 45 by 2007, 59 by 2010, 74 by 2015, all 77 by 2018.*
*What was already seen before this plan: only the date of each ETF's first price (to count the
breadth above). No score has been computed, and no return or volume has been looked at.*

**Signals under study.**

- *Nearness* (the card's sketch): $N_{i,t} = P_{i,t} / \max_{t-251 \le s \le t} P_{i,s}$, with $P$
  the as-traded close (the price holders see and anchor on, not the total-return index). It is
  in $(0, 1]$ and equals 1 on a day that sets a new 52-week high.
- *The rank*: the cross-sectional rank of $N_{i,t}$ across the names alive at each month-end (last
  session of the month), scaled to $[0, 1]$. The top third is the long-only book of the sketch.
- *A fresh crossing*: a day on which the close exceeds the highest close of the previous 252
  sessions after at least 21 sessions without doing so (a fresh 52-week high); the mirror image
  for a fresh 52-week low.
- *Abnormal volume*: $\log$ of the day's dollar volume ($P \times$ volume) over the median dollar
  volume of the previous 63 sessions.
- *Comparison scores* (as the screen builds them): 12-1 momentum (total return from $t-252$ to
  $t-21$), inverse 63-session volatility, and the trailing 252-session beta to SPY.
- *Fixed thematic group* (for the mania condition, fixed here): SMH, IGV, FDN, CIBR, SKYY, BOTZ,
  XBI, ICLN, LIT, URA, KWEB, GDXJ, SILJ (13 funds built around a story rather than a broad sector,
  country or style).

## 1. Economic chain

- **Who:** holders who use the 52-week high as a reference point: those who sell a sector, theme or
  country fund as it nears the high to lock in a gain, and those who will not sell far below it
  because that would realise a loss (disposition effect). They pay; the holder who keeps the
  basket near its high while the price catches up is paid. If they exist, they act *at* the
  reference point, so trading should jump when the price crosses it.
- **Pressure:** near the high, their selling meets the buying that the news brings, so turnover is
  high while the price sits just below the high; far below the high, the reluctant losers hold.
  The price therefore moves less than the news on both sides.
- **Trace:** the nearness rank is a trait of its own: not the 12-1 past return relabelled and not a
  volatility or beta sort; it persists from month to month (slow enough for a monthly rebalance
  and the 30-day hold of off-list names); and it spreads the names, so the rank says something
  most of the time.
- **Returns:** the baskets nearest their high beat the ones furthest from it over the next month,
  and part of that is not explained by their 12-1 past return.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `volume_jumps_at_the_high` | who | Holders act at the reference point: trading jumps on the day a basket sets a fresh 52-week high or low, more than its price move alone explains | Pooled ETF-days, 2002 to 2025-09-30: regression of abnormal volume on a fresh-high dummy and a fresh-low dummy (days 0 and +1), with dummies for the decile of $\lvert r \rvert$ (the day's absolute total return, deciles within each ETF) and ETF fixed effects; standard errors clustered by date | fresh-high coefficient $\ge +0.05$ (5% more dollar volume) with $t \ge 2$; fresh-low coefficient positive too | fresh-high coefficient $\le 0$, or $t < 1$, after the $\lvert r \rvert$ control (IDEA-058's volume trace failed this way) | descriptive |
| `turnover_high_just_below_the_high` | pressure | Disposition sellers meet buyers just below the high, so turnover is higher there than in the middle of the range | Same pooled regression, days that are not fresh crossings: abnormal volume on band dummies for nearness in $[0.98, 1)$, $[0.90, 0.98)$, $[0.80, 0.90)$ and below 0.80 (base: $[0.90, 0.98)$), with the $\lvert r \rvert$-decile dummies and ETF fixed effects, clustered by date | $[0.98, 1)$ band above the base by 0.02 or more, $t \ge 2$ | the $[0.98, 1)$ band not above the base ($\le 0$) | descriptive |
| `nearness_is_its_own_trait` | trace | The nearness rank is not 12-1 momentum relabelled and not a volatility or beta sort | Month-end mean (and 10th/90th percentile) of the cross-sectional Spearman correlation of the nearness rank with the 12-1 momentum rank, the inverse-volatility rank and the beta rank; P8 `redundancy` on the same scores | correlation with 12-1 momentum 0.5–0.75; with inverse volatility and with minus beta below 0.4 | mean correlation with 12-1 momentum 0.85 or more (the baseline relabelled), or with inverse volatility 0.6 or more | descriptive |
| `rank_persists_past_the_hold` | trace | The rank is slow enough for a monthly rebalance and the 30-day hold | Month-end rank autocorrelation at 1, 3, 6 and 12 months; share of the top third that is still in it one month later; mean months in the top third (P5 `rank_persistence`, `leader_tenure`) | 1-month autocorrelation 0.7 or more; 70% or more of the top third still in it a month later | 1-month autocorrelation below 0.4, or under half of the top third still in it a month later | descriptive |
| `nearness_spreads_the_names` | trace | Nearness separates the names most of the time | Month-end interquartile range of $N_{i,t}$ across names, and the share of names within 2% of their high | median interquartile range of 5 percentage points or more | interquartile range below 3 percentage points on more than half of the month-ends | descriptive |
| `p7_rank_ic_next_month` | returns | Baskets nearer their high earn more over the next month (P7-1) | `predictive.run_look`: month-end nearness rank against the next 21-session total return, cross-sectional rank IC, training period only (to 2021-12-31) | mean rank IC 0.015–0.025, positive | mean rank IC $\le 0$ | predictive |
| `p7_beyond_momentum` | returns | Part of it is not in the 12-1 past return (P7-2) | `predictive.run_look`: the residual of a month-end cross-sectional OLS of the nearness rank on the 12-1 momentum rank, against the next 21-session total return, cross-sectional rank IC, training period only | mean rank IC positive, about half of P7-1's or more | mean rank IC $\le 0$: nearness adds nothing to 12-1, so the screen's momentum baseline cannot be beaten | predictive |
| `defensive_at_the_top_after_a_fall` | failure:bear_rebound | After a fall the baskets near their high are the low-beta ones, so a rebound hurts the top third | Month-end mean trailing 252-session beta to SPY of the top third minus the bottom third of the nearness rank, inside `equity_bear` and inside `bear_rebound` against outside both | top third's beta lower by 0.2 or more inside `equity_bear` / `bear_rebound`, near zero outside | the gap inside is within $\pm 0.1$ (the crash exposure is not there) | descriptive |
| `calm_markets_flatten_the_rank` | failure:low_vol | In calm bull markets most baskets sit near their highs and the rank says little | Interquartile range of $N_{i,t}$ and share of names within 2% of their high, inside `low_vol` against outside | interquartile range a quarter smaller or more inside `low_vol` | interquartile range not smaller inside `low_vol` | descriptive |
| `shocks_turn_nearness_into_beta` | failure:high_vol | In a volatility shock nearness becomes a beta read | Month-end cross-sectional Spearman correlation of nearness with beta, inside `high_vol` against outside | more negative inside by 0.2 or more | not more negative inside (difference above $-0.1$) | descriptive |
| `themes_crowd_the_top_in_a_rush` | failure:mania | A theme lifted to its high by a speculative rush is at its peak | Share of the 13 fixed thematic funds in the top third each month-end, divided by their share of names alive; months above 2 listed with dates | the ratio rises above 2 in a few bursts (2020–21 expected) and is near 1 otherwise | the ratio never exceeds 1.5 (no rush shows in the rank, the condition does not bite here) | descriptive |

How the EDA's verdict on the card is read (fixed here): the mechanism is **supported** if the who
row holds and `nearness_is_its_own_trait` holds; **not supported** if two of the three rows who,
pressure and `nearness_is_its_own_trait` are refuted. The card is **settled without a trial** if
`nearness_is_its_own_trait` finds a mean correlation with 12-1 momentum of 0.85 or more, or if
P7-2 is $\le 0$ (nearness adds nothing that the momentum baseline does not already hold), or if
P7-1 is $\le 0$. A supported card still goes to `lead prior` with honest `n_trials` 3 (two looks
plus the spec) before any spec runs, and only on a trial slot from the research lead; this EDA
writes and runs no spec.

## 3. Standard panels

- **P1 signal and input audit** — required: coverage and survivorship of the 77 ETFs (first and
  last price, gaps), missing structure, duplicates and sentinels of `close` and `volume`; a check
  that the as-traded close and the total-return index agree on price moves outside distribution
  days; the distribution, ACF and ADF of the cross-sectional mean of $N_{i,t}$; calendar effects of
  abnormal volume (month-end, index rebalancing days).
- **P4 events, regimes and change over time** — required: the owner's event list (anchors verified
  first); mean $N$, its interquartile range and the share of names at a fresh high by regime
  (`equity_bear`, `bear_rebound`, `low_vol`, `high_vol`, `vol_spike`, `rates_rising`,
  `post_2021`); 252-session rolling mean with CUSUM and mean breaks of the cross-sectional
  interquartile range.
- **P8 redundancy** — required: `redundancy` of the nearness rank against 12-1 momentum, inverse
  volatility and beta (the screen's baselines plus beta).
- **P2 linear relation** — not used: the card is a cross-sectional rank; its relation to the
  baselines is read by rank correlation (P8, `nearness_is_its_own_trait`).
- **P3 tails** — not used: the tail risk named by the thesis (the momentum crash) is read by regime
  in `defensive_at_the_top_after_a_fall`.
- **P5 multi-asset rotation** — used: rank persistence and leader tenure of the nearness rank
  (`rank_persists_past_the_hold`). `tercile_spread` is not used on forward returns: that would be
  a predictive look beyond the two declared.
- **P6 futures curve** — not used: ETFs only.

## 4. P7 predictive looks (counted; at most 3)

- P7-1: does the month-end nearness rank across the theme pool's equity ETFs predict the next month's total return (mean rank IC), horizon 21 sessions, cross_sectional
- P7-2: does the part of the nearness rank not explained by the 12-1 momentum rank predict the next month's total return (mean rank IC), horizon 21 sessions, cross_sectional

Two looks, not three: each is a trial in family `xs_momentum` and enters the later spec's
`n_trials` (here 3 with the spec). A third look (a long horizon, for George & Hwang's "no reversal")
would lower the power on the conservative breadth (`lead power` on `track_a` at IC 0.018: 0.182 at
3 trials, 0.150 at 4) and could not change the decision on a screen at the 21-session horizon.

## 5. Not covered

- Fund flows (ETF creations and redemptions, from shares outstanding) would show the pressure link
  directly; they are not in the lake (yfinance bars carry no shares outstanding). Volume stands in
  for them, and ETF volume also carries market-maker and arbitrage trading that has nothing to do
  with anchored holders.
- Whether the anchoring sits in the ETF's own holders or in the holders of its stocks cannot be
  split with ETF data: creation and redemption pin the fund's price to its holdings.
- The bond and commodity ETFs of the theme pool are left out by design (the card's scope).

## 6. Amendments (dated; each committed before the run that uses it)

**2026-12-02 — the price behind nearness is split-adjusted (before any P7 look).** The first
descriptive run (2026-12-02, the nine descriptive rows only, no P7 look) used the lake's `close`
as stored. The P1 check named above (as-traded close against the total-return index) then
showed that `close` is not split-adjusted: on 35 ETF-days the close moved by a factor outside
$[0.70, 1.40]$ of the day's total return (splits and reverse splits, for example the iShares
splits of 2005-06-09 and a 1:20 reverse split of OIH in 2020). Each would put a name 50% or more
below its "high" for a year. The gap in that ratio is wide: no day falls between 0.60 and 0.70 or
between 1.03 and 1.50, and every distribution day sits at 0.77 or above.

- $P$ in the nearness formula is therefore a split-adjusted as-traded price index: its daily
  change is the change of `close`, except on days where `close`'s change divided by the day's
  total return is outside $[0.70, 1.40]$, where it is the total return (no ETF in the pool paid a
  distribution on a split day). Distributions stay in $P$: a holder sees the price fall on an
  ex-date, as the plan intends.
- Fresh crossings use the same $P$. Dollar volume keeps the stored `close` times `volume` (the
  traded value, unaffected by a split).
- Nothing else changes: the rows, their thresholds and the two P7 looks are as above. The first
  run's numbers are superseded and are reported in `eda.md` as such, next to the rerun.
