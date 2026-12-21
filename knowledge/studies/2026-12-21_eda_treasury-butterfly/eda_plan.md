# EDA plan — IDEA-109 Treasury futures 2s5s10s butterfly, level- and slope-neutral (G228)

*Written 2026-12-21 by researcher session rf-team-g160-bond-state, before any data run (DX42). Anything added
after the first data run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7 look reads the
training period only, to 2021-12-31 (DX52). The CME chains end 2026-10-23, so the holdout after 2025-09-30 is about
13 months.*

## 0. Known before any run, disclosed

- **The FIRV book study (2026-03-27, `FINDINGS_LOG.md`).**
  - It read the cash fly $2\,y_5 - y_2 - y_{10}$ on FRED DGS2/5/10 over **2024-02-26 to 2026-02-25** and its
    PCA residuals.
  - It found a half-life of about 28 trading days, and the 5-year point cheap on 2026-03-27 (residual $z$ about
    −2.5).
  - That window covers part of the exploratory period (2024-02 to 2025-09) and **five months of the holdout**
    (2025-10 to 2026-02), in cash yields, not futures. The holdout's first months are therefore not unseen.
  - **Lead decision, 2026-12-21, added before any data run (see §9).**
- **IDEA-097's EDA** read ZT and ZN returns for the 2s10s slope over the same training years. The fly in this card
  has not been read.
- **Published, checked against the papers (card IDEA-109, evidence table).**
  - Duarte, Longstaff & Yu: the swap-curve butterfly earned 0.4 to 0.6% a month at 10% volatility, **positively
    skewed**. My harvest note had assumed the opposite (a negative-skew tail). This EDA reads the skew on futures and
    does not assume either.

## 1. Objects and definitions

- **Futures returns.** ZT and ZF from `databento/futures_chain/cme_ext/1d`, ZN from `databento/futures_chain/cme/1d`.
  - Each is a continuous front-contract excess return from `alpha_research.quant_data.futures.returns.futures_returns`,
    settle to settle, per unit of notional.
  - The module's roll rule is used and stated in P1.
- **Factors.** Over the trailing 252 sessions through $t-1$, the first two principal components (level, slope) of
  the covariance of the three daily return series.
- **The fly.** One unit long ZF, and amounts $a_t$ of ZT and $b_t$ of ZN (both negative in normal curves), chosen
  so the fly's loadings on both components are zero.
  - Weights are fixed at $t-1$: $r^{\text{fly}}_t = r^{ZF}_t + a_{t-1} r^{ZT}_t + b_{t-1} r^{ZN}_t$.
  - The fly is then scaled by $k_{t-1}$ so its trailing 63-session volatility is 5% a year:
    $\tilde r_t = k_{t-1}\, r^{\text{fly}}_t$.
  - **符号说明:** $r^{X}_t$ is contract $X$'s return from settle $t-1$ to $t$; $a$, $b$, $k$ are known the session
    before they are used.
- **Score.** $P_t = \sum_{s \le t} \tilde r_s$, the fly's cumulative return. $z_t$ is $(P_t - \bar P)/\sigma_P$
  over the trailing 252 sessions.
  - A high $z$ is a rich belly.
- **Position.** $q_t = -\text{clip}(z_{t-1}, -2, 2)/2$, held over the session from settle $t$ to $t+1$: one session
  between the last price the score sees and the trade.
- **Training sample.** The first fly return is about 2011-06 (two 252-session windows after 2010-06). Training runs
  to 2021-12, about 10.5 years.
- **Costs.**
  - 1x: half a tick per contract traded (ZT 1/256, ZF 1/128, ZN 1/64 of a point) plus $1.50 a contract.
  - Turnover comes from the daily change of $q$, $a$, $b$, $k$, and the quarterly roll of all three legs.
  - 2x is shown, not judged.
- **Weekly sample (P7-2 only).** pysystemtrade US2, US5, US10 from `pysystemtrade/futures_chain/pst/native`.
  - Weekly returns, from 1993-01 (RES-001 reserves Treasury yields to 1992) to 2010-05-31 (SL-001: weekly and
    monthly only, before our CME data).
  - The weekly return is the change of the back-adjusted price over the held contract's price.
  - Construction: the same, with 156-week factor windows, a 104-week $z$, and 5% volatility on a 26-week window.
  - **Timing:** the score at week $w$ pairs with the return of week $w+2$, one week skipped, because a weekly close
    cannot be traded on its own price.
  - If the three series do not all exist from 1995-01 or earlier, the weekly look runs on what exists, provided it
    is at least 10 years; otherwise it is not run and not counted. Nothing stands in (DX146).

## 2. Economic chain

- **Who:** maturity clienteles trade one tenor for their own reasons:
  - index extensions;
  - long-liability buyers;
  - the Treasury's issuance mix by tenor;
  - the Fed buying by bucket;
  - delivery demand in the futures.
- **Pressure:** that demand pushes the belly rich or cheap against the wings. Risk-averse, balance-sheet-limited
  arbitrageurs absorb it at a price.
- **Trace:**
  - The fly mean-reverts over weeks, not days.
  - Its dislocations are larger when arbitrage capital is scarce.
  - The belly cheapens around heavy 5-year supply.
- **Returns:** fading the fly's $z$ earns a return near zero beta to the level, the slope, stocks and duration,
  after costs.

## 3. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `auction_cheapening` | who | Supply in one tenor moves its price: the belly cheapens into 5-year auctions and recovers after | Mean cumulative $\tilde r$ (long belly) from 5 sessions before to 5 after each 5-year note auction, 2011-06 to 2025-09, with a standard error across auctions; the 2- and 10-year auctions as the mirror (the fly should rise into them) | negative into the 5-year auction, partly back after | the path stays within one standard error of zero for the 5-year auctions | descriptive |
| `supply_tilt` | pressure | More 5-year supply leaves the belly cheaper (Greenwood & Vayanos, by tenor) | Monthly: the 5-year share of 2-, 5- and 10-year coupon issuance over the trailing 3 months against the fly's $z$ at month end; Spearman correlation and its year-block bootstrap interval | negative | positive, with the interval above zero | descriptive |
| `reversion_speed` | trace | The fly mean-reverts over weeks | Variance ratios VR(5), VR(20), VR(60) of $\tilde r$, and the half-life of an AR(1) fitted to $P_t - \bar P$ per year | VR(20) and VR(60) below 1; half-life of 10 to 60 sessions in most years | VR(60) ≥ 1 over the training period | descriptive |
| `neutrality` | trace | The weights remove the level and the slope | Regression of $\tilde r$ on the ZN return and on the ZN−ZT return, per year | $R^2$ under 10% | $R^2$ over 30% in most years | descriptive |
| `futures_vs_cash` | trace | The futures fly is the cash curve's curvature, not delivery noise | Correlation of $r^{\text{fly}}$ with the change of $-(2y_5 - y_2 - y_{10})$ (FRED DGS, same dates); the steps in $a$, $b$ around quarterly rolls | correlation above 0.6 | correlation below 0.3 | descriptive |
| `dislocation_by_capital` | pressure | Dislocations are larger when arbitrage capital is scarce (Hu, Pan & Wang) | The fly's 21-session volatility and mean $\lvert z\rvert$ in `high_vol` sessions against the rest | larger in `high_vol` | smaller in `high_vol` | descriptive |
| P7-1 | returns | Fading $z$ predicts the fly's next week, on daily CME futures | §5 | slope > 0 | §6 | predictive |
| P7-2 | returns | The same, on the earlier weekly sample no one has read | §5 | slope > 0 | §6 | predictive |
| P7-3 | returns | The fixed daily book earns more than its costs | §5 | mean > 0 | §6 | predictive |
| `episodes` | failure: `vol_spike` | De-leveraging widens dislocations before they close | §4 | — | §4 | descriptive |
| `policy_turns_up` | failure: `hiking_cycle` | A tightening turn moves the shape for a reason that lasts | Book's summed return and drawdown in `hiking_cycle` sessions against the rest, to 2021-12 (2022 not read) | worse in `hiking_cycle` | (it sizes the failure) | descriptive |
| `policy_turns_down` | failure: `rates_falling` | An easing turn does the same from the other side | As above, in `rates_falling` sessions | worse in `rates_falling` | (it sizes the failure) | descriptive |
| `qe_buckets` | failure: `qe_expanding` | Fed buying by bucket holds a dislocation in place | Mean $\lvert z\rvert$ duration of spells beyond 1.5 and the book's return in `qe_expanding` sessions against the rest | longer spells, lower return | (it sizes the failure) | descriptive |
| `zero_bound` | failure: `zero_rates` | At zero rates the 2-year is pinned and the slope hedge loses its meaning | Share of training sessions in `zero_rates`; the ZT weight's stability and the book's return in and out of the state | ZT's loading near zero in the state | (it sizes the failure; a power warning if most training sessions are in it) | descriptive |
| `ctd_steps` | failure: not measurable (cheapest-to-deliver switches) | A delivery switch changes a contract's sensitivity in a step | The day-to-day change of $a$, $b$ and of each contract's 63-session volatility, in the 10 sessions around each roll against the rest | larger steps around rolls | (it only shows what can be seen of the unmeasurable condition) | descriptive |

## 4. Episodes: sized at the fixed risk unit

The fly runs at 5% a year volatility (fixed in §1, before any data). Each episode is read at that size, as a
percentage of the book and as a number of months of the training-average monthly return (that column after P7-3):

| episode | window | why |
|---|---|---|
| F1 | 2011-08-01 to 2011-08-31 | US downgrade, flight to quality |
| F2 | 2013-05-01 to 2013-07-31 | taper tantrum: the 5-year sector cheapened |
| F3 | 2014-10-14 to 2014-10-17 | the flash rally |
| F4 | 2016-11-08 to 2016-12-15 | election repricing |
| F5 | 2020-03-02 to 2020-04-09 | dash for cash: relative-value unwinds, Fed buying |

What decides (fixed now):
- **Fails the 10% line:** any one episode's loss at the fixed size is more than 10% of the book (DX160). Then the
  size must fall, and the yearly return at the smaller size is judged by the line below.
- **Not worth a sleeve:** the training mean return net of 1x costs is under 0.5% of the book a year at the size
  that passes the line above.
- **Skew** (Duarte, Longstaff & Yu): daily and monthly skewness of $\tilde r \cdot q$ over the training period, and
  the five worst months. Shown; it decides nothing alone.

## 5. P7 predictive looks (counted; at most 3)

**Setup for every look:**
- One signal-ledger row each, family `rates_curve`, evidence `novel`, card IDEA-109.
- Run through `knowledge.shared.eda.predictive.run_look` on the training period only (to 2021-12-31),
  `scope="time_series"`, `pooling="single"`.

**The looks:**
- **P7-1:** the tool's own slope of the next 5 sessions' $\tilde r$ (sum) on $-z$.
  - $-z_{t-1}$ is placed at $t$, so the forward sum starts at the session after $t$'s settle (§1, Position).
  - Newey-West $t$ with 5 lags covers the overlap.
- **P7-2:** the same slope on the weekly pysystemtrade sample, 1993 to 2010-05. One week forward, with the week
  skipped (§1); Newey-West $t$ with 2 lags.
- **P7-3:** the mean daily return of the fixed book $q_t \tilde r_{t+1}$ net of 1x costs, summed by month.
  - It goes through `run_look` with the statistic replaced for that call only by the monthly mean and its
    Newey-West $t$ (lag 1), as in IDEA-079's and IDEA-108's plans.
  - It also reports gross and 2x costs, the two halves (to 2016-06, from 2016-07), and the period without F5.

- P7-1: does minus the trailing 252-session z-score of the level- and slope-neutral ZT/ZF/ZN butterfly predict the butterfly's summed return over the next 5 sessions, on daily CME futures, horizon 5 sessions, time_series
- P7-2: does minus the 104-week z-score of the same level- and slope-neutral butterfly built from the weekly pysystemtrade US2/US5/US10 series (1993 to 2010-05) predict its return one week ahead after a skipped week, horizon 1 sessions, time_series
- P7-3: does the fixed daily butterfly book (position minus z clipped at two, halved) earn a positive mean monthly return net of 1x costs over the training months, horizon 1 sessions, time_series

(The look line format says "sessions": for P7-2 one session is one weekly row; for P7-3 the statistic is the monthly
mean of a daily book.)

## 6. What the EDA will recommend (fixed now; the lead decides)

**spec**, when all hold:
- P7-1's slope > 0 with $t \ge 2.0$ after the family's BH adjustment;
- P7-2's slope > 0 (any $t$; it is a different, weekly sample, but its sign must agree);
- P7-3's mean > 0 with $t \ge 1.65$;
- §4 passes both lines;
- `neutrality` not refuted.

**close** when any of:
- P7-1's $t < 1.0$;
- P7-1 and P7-2 have opposite signs with both $\lvert t\rvert \ge 1$;
- P7-3's mean ≤ 0 net of 1x costs (the reversion is real but costs eat it);
- §4 "not worth a sleeve".

**narrow** when:
- P7-1 has $1.65 \le t < 2.0$; or
- the edge lives in one state that a failure row names (for example outside `zero_rates`, or only in `high_vol`
  dislocations). The narrowing is a new card.

**Otherwise** ($1.0 \le t < 1.65$): narrow, with a failure review before any close (G132).

## 7. Standard panels

- **P1 signal and input audit** (required):
  - the three continuous series and their roll dates;
  - missing settles;
  - the weights $a$, $b$, $k$ over time and their steps at rolls;
  - the pysystemtrade start dates of US2, US5, US10;
  - auction dates per tenor.
- **P2 linear relation** (used): `neutrality`, and the fly's beta to SPY and to ZN per year.
- **P3 tails** (used): skew, the worst 10 sessions and months, the exceedance correlation with ZN and SPY.
- **P4 events, regimes and change over time** (required):
  - $z$ over time;
  - the episodes of §4;
  - every proxy of the thesis with sessions per state;
  - half-life per year (`reversion_speed`).
- **P5 multi-asset rotation:** not used, a single position.
- **P6 futures curve** (required, a futures card):
  - the three contracts' roll calendars;
  - the front-to-next spread of each at the roll, a calendar-spread and delivery-noise view;
  - `futures_vs_cash`.
- **P8 redundancy** (required): the correlation of the book's monthly return with:
  - ZN (duration);
  - the 2s10s steepener return (IDEA-097's construction);
  - SPY;
  - IDEA-049's duration carry, if its saved series covers the months.

## 8. Output and what is not done here

- **Output:**
  - `eda.md` (sections 1–8, and the close memo if the recommendation is close), `eda_results.json`, `p7_looks.json`
    if a look runs;
  - the owner's page: ONE HTML report in Chinese (DX167, DX173).
- **Not done here:**
  - no spec, no screen, no trial beyond the counted looks;
  - nothing after 2025-09-30 is read;
  - no pysystemtrade daily return is used (SL-001).

## 9. The final run's verdict window (lead decision, 2026-12-21, added before any data run)

**Decision (lead, 2026-12-21).** The cash fly the FIRV book notebooks read over 2024-02-26 to 2026-02-25 counts as
seen data for this card.

**What the single final run counts:**
- **The verdict** counts only the unseen months of the final run's window:
  - **2022-01 to 2024-01**;
  - **2026-03 to the end of the futures data** (2026-10-23).
- **The full window** is shown beside the verdict, marked **"partly seen"**. It is not the verdict.

**Why.** The notebooks read the shape and the dislocations of the same 2s5s10s curvature this card trades, over
2024-02 to 2026-02. They read it in cash yields, not futures, but the thing traded is the same. The futures fly
follows the cash fly (`futures_vs_cash` expects a correlation above 0.6), so a final run that counted those months
would partly re-score what was already seen. Months no one has read for this question keep the verdict honest. The
cost is a smaller verdict sample: about 25 months plus about 8.

This section changes nothing in the EDA itself: the descriptive panels still read to 2025-09-30 and the looks to
2021-12-31.
