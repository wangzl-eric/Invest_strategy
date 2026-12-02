# EDA plan — IDEA-065 basis momentum across commodity curves

*Written 2026-12-01 (research team, researcher `futures-roots-xs`). Committed **before** any data
run (DX42, design §3a step 3). Anything added after the first data run goes into `eda.md` marked
post hoc, never back into this plan.*
*Data: lake only, cut at the exploratory cutoff 2025-09-30. CME daily futures chain
(`databento/futures_chain/cme/1d`, from 2010-06-07; verification WARN, signed off 2026-10-28),
read point in time. Roots: the 8 commodity roots with a CME chain, CL, NG, GC, SI, HG, ZC, ZS, ZW.
HO and RB have EIA history only (frozen 2024-04-05) and are left out. Regime states from
`alpha_research/signals/regimes.py`. No look at the training or later period is needed beyond
this: the plan has no predictive look (§4).*
*What was already seen before this plan: no data. No series of this chain was loaded and no
statistic of this score computed in writing the card or this plan. Earlier work on the same chain
that is known: the card [IDEA-053](../../reports/IDEAS.md#idea-053) note on curve carry in five
roots (gold and silver almost never backwardated, natural gas seasonal).*
*Seen between this plan and its amendment of 2026-12-02: the live-source check
([note](../../../docs/data/history/2026-12-02_futures_live_source_check.md)) listed, for
2026-07-23 to 2026-10-23 (after the exploratory cutoff), which contracts were the front and next
legs and on how many sessions the next leg was missing or a serial month. It computed no return,
no score and no statistic of a price.*

**Definitions fixed here.**

- *Legs (one definition; amended 2026-12-02, before any data run).* On each session $s-1$, per
  root, the **first** and **second** contracts are the `front` and `next` legs of
  `alpha_research/quant_data/futures/curve_features.py`, exactly as the code gives them, the same
  for all 8 roots. The first leg is the nearest eligible month among the root's active months
  (`contracts.yaml`): settled that session at a positive price and not past its roll deadline. The
  second is the next active month after it and, when the chain holds none, the next listed month (a
  serial month). When the chain holds no listed month after the first leg, the root has no second
  leg that session.
  *Why this amendment:* the first version also said "the first two eligible contracts in the
  active months", which is not the same thing for the metals. The chain keeps only the nearest four
  listed expiries of GC, SI and HG (and of the grains; six for CL and NG), and metals list serial
  months, so the second active month is often not among them. In the window listed above, active
  months only would have given silver and copper no second leg on any session. The code's legs are
  the ones the `carry` column uses, so the redundancy rows compare like with like, and they are
  already point in time and tested. *Its cost:* for the metals the second leg is often a thinly
  traded serial month, so their score and their open-interest share may describe serial months
  rather than contract-month demand. P1 reports, per root, the share of sessions with a second leg
  and the share where it is a serial month.
- *Months and coverage (fixed 2026-12-02, before any data run).* Month ends are the last session
  of each calendar month. A monthly leg or spread return needs at least 15 usable days in the month
  (spread: days with both legs); it compounds a leg's daily returns and sums $d$. A month is in a
  regime state when more than half of its sessions are. A root scored in fewer than half of the
  month ends counted from the first month end at which any root is scored is **unscored**: it is
  left out of the cross-sectional rows (`score_is_not_momentum_or_carry`,
  `ranks_move_between_roots`, `score_lasts_a_month`, `vol_spike_reshuffles_ranks`, the score half
  of `imbalance_shrinks_after_2021`), which use the scored roots on month ends with at least 4 of
  them. Counts stated out of 8 stay out of 8, so an unscored root counts against them. The rows
  from returns alone (`eight_roots_are_enough_bets`, `equity_bear_joins_the_roots`) use all 8.
  For `eight_roots_are_enough_bets` the months are those where all 8 roots have a return. For
  `spread_months_move_open_interest` the two contracts held at the previous month end are followed:
  the change is the first one's share of their open interest at this month end minus that share at
  the previous one.
- *Leg return.* $r_{k,s} = F_{k,s} / F_{k,s-1} - 1$ for the contract that was leg $k$ at $s-1$, the
  same contract on both days, so a roll adds no jump. Back-adjusted levels are never read. A day
  whose earlier settle is zero or negative, or whose contract has no settle, is left out and counted.
- *Score.* $B_{i,t} = \prod_{s=t-251}^{t} (1 + r_{1,i,s}) - \prod_{s=t-251}^{t} (1 + r_{2,i,s})$, 252
  sessions, valued at month ends. A month end with fewer than 230 usable days is missing.
- *Spread return.* $d_{i,s} = r_{1,i,s} - r_{2,i,s}$.
- *Momentum* is $\prod(1 + r_1) - 1$ over the same 252 sessions. *Carry* is the `carry` column of
  the curve features at the month end.

## 1. Economic chain

- **Who:** traders who must hold or move a particular contract month (producers and consumers
  hedging a delivery date, index funds rolling on a calendar). Speculators and intermediaries take
  the other side and are paid for it. The source paper does not identify one payer class and says
  storage, inventory and hedging-pressure accounts do not explain the effect (abstract), so this
  link is the weakest.
- **Pressure:** their demand is not the same at the first and second month. When those who clear it
  are short of capacity, the two months are pushed apart.
- **Trace:** the two months' returns drift apart over a year (the score), the drift comes with open
  interest moving between the two months, it is not momentum or carry read again, and the roots that
  rank high change over time.
- **Returns:** the next month of first-contract returns, ranked across the 8 roots. That needs the
  8 roots to move independently enough and the score to last as long as the holding period.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `roll_demand_is_concentrated` | who | Some holders must leave the front month on a calendar: open interest leaves it in a short window | Per root and contract that served as first leg: open interest on its last day as first leg against its open interest 20 sessions earlier (point-in-time OI, publication lag kept); median over contracts, per root | half or more of the open interest leaves in those 20 sessions, in most roots | fewer than 5 of 8 roots reach one half. Even if it holds, it shows that calendar trading exists, not who is paid or who pays | descriptive |
| `spread_moves_more_in_high_vol` | pressure | The two months are pushed further apart when risk capacity is strained | Per root, mean $\lvert$21-session spread return$\rvert$ (non-overlapping months) inside `high_vol` months over the mean outside; median ratio over roots | median ratio 1.2 or more | median ratio 1.0 or less | descriptive |
| `spread_months_move_open_interest` | trace | A large first-against-second move comes with open interest moving between the two months | Per root, monthly change of the first leg's share of the two legs' open interest, minus that calendar month's median (to remove the roll calendar); mean $\lvert$change$\rvert$ in the root's top fifth of $\lvert$monthly spread return$\rvert$ months over the mean in the rest; median ratio over roots | median ratio 1.1 or more | median ratio 1.0 or less | descriptive |
| `score_is_not_momentum_or_carry` | trace | The score carries something that momentum and carry do not | Month-end cross-sectional rank correlation of $B$ with momentum, and with carry; median over months | each near 0.4 or lower (a later paper on 24 commodities, 1979–2019, reports 0.36 against each) | either median is 0.7 or more | descriptive |
| `ranks_move_between_roots` | trace | The imbalance moves from market to market, so the sort is not a fixed ordering | Share of month ends each root is in the top two or bottom two of $B$; mean rank autocorrelation of $B$ at 12 months | at least 6 of 8 roots spend 10% or more of months at an end; 12-month rank autocorrelation under 0.5 | fewer than 5 roots reach 10%, or the 12-month rank autocorrelation is 0.7 or more | descriptive |
| `eight_roots_are_enough_bets` | returns | The returns the score must rank are independent enough across roots | Correlation matrix of monthly first-contract returns of the 8 roots; effective number of bets $(\sum \lambda)^2 / \sum \lambda^2$; no score used | 4 or more | under 4 | descriptive |
| `score_lasts_a_month` | returns | The score is slow enough for a 21-session holding period | Month-end cross-sectional rank autocorrelation of $B$ at 1 month; mean over months (the score against itself, no return) | 0.7 or more | under 0.5 | descriptive |
| `vol_spike_reshuffles_ranks` | failure:vol_spike | A volatility spike breaks the ordering, so a monthly book holds stale ranks | Mean 1-month rank autocorrelation of $B$ for month pairs containing a `vol_spike` day against all other pairs | lower by 0.10 or more with a spike | no lower (difference 0 or above): spikes do not disturb the ordering | descriptive |
| `equity_bear_joins_the_roots` | failure:equity_bear | In an equity bear market the roots fall together and the cross-section shrinks | Mean pairwise correlation of daily first-contract returns inside `equity_bear` against outside; no score used | higher by 0.10 or more inside | difference under 0.05 | descriptive |
| `imbalance_shrinks_after_2021` | failure:post_2021 | More capital and a known effect leave smaller imbalances | Median cross-sectional standard deviation of $B$, and mean $\lvert$monthly spread return$\rvert$, `post_2021` months (to 2025-09-30) over earlier months | one or both ratios under 1.0 | both ratios 1.0 or more: no sign in the input that the imbalances are being cleared away | descriptive |
| `score_is_not_a_few_days` | failure:delivery_squeeze | A one-off squeeze in one contract month can dominate a 12-month score | Per root and month end, the share of $\sum \lvert d \rvert$ over the 252 sessions that comes from the 5 largest days; median per root | under 0.25 in most roots | 3 or more roots have a median of one half or more | descriptive |

How the EDA's verdict on the card is read (fixed here): the mechanism is **supported** if the
pressure row and at least two of the three trace rows hold; **not supported** if the pressure row
and `spread_months_move_open_interest` are both refuted, or if `score_is_not_momentum_or_carry` is
refuted (the card would then be a repeat of momentum or of carry); the cross-section is **too thin**
if `eight_roots_are_enough_bets` or `ranks_move_between_roots` is refuted, whatever the rest says.
A supported mechanism still goes to the card's pass probability before any spec; this EDA writes and
runs none.

## 3. Standard panels

- **P1 signal and input audit** — required: coverage, missing structure, duplicates and sentinels of
  the first and second leg settles, volume and open interest per root; days left out of the leg
  returns; known issues FUT-KI-2, FUT-KI-3, VA-001 and VA-003 read against these legs; a second
  source check of the first-leg return against `futures_returns` (the platform's held-contract
  series; a gap is expected only on roll days); distribution, ACF, ADF and calendar effects of $B$
  and $d$.
- **P4 events, regimes and change over time** — required: the owner's event list (anchors verified
  first); the cross-sectional standard deviation of $B$ and $\lvert d \rvert$ by regime; 252-session
  rolling mean, CUSUM and mean breaks of both.
- **P8 redundancy** — required: `redundancy` of $B$ against 12-month momentum, 12-1 momentum, carry,
  252-session volatility and the root's beta to SPY.
- **P2 linear relation** — not used: a same-window regression of returns on $B$ is mechanical
  ($B$ is built from those returns) and a forward one is a predictive look.
- **P3 tails** — not used: with 8 roots and about 15 years the failure rows above read the stress
  states directly.
- **P5 multi-asset rotation** — used (cross-sectional card): roots ranked by their past 21-session
  return, never by $B$; PCA stability of the 8 return series.
- **P6 futures curve** — used (futures card): curve features of the 8 roots, curve PCA and snapshots
  at the event dates; natural gas and grain seasonality in the first-second slope.

## 4. P7 predictive looks (counted; at most 3)

- none

Reason, from numbers fixed before any data: a look reads 2011-06 to 2021-12 (about 126 month ends
once the 252-session score has started). A rank correlation across 8 names has a standard deviation
near $1/\sqrt{7} = 0.38$ per date, so the mean has a standard error near $0.38/\sqrt{126} = 0.034$,
larger than the expected IC of 0.025. The look could not tell the expected effect from zero, and it
would add a trial to family `carry`.

## 5. Not covered

- Who is on which side (CFTC Commitments of Traders, free) is not in the lake, so the **who** link
  is read only from the roll calendar.
- Speculator and dealer capital is not in the lake; `high_vol` stands in for strained capacity.
- Equity, rate and dividend futures are outside this card: the mechanism is argued for commodity
  curves.
