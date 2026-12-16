# EDA plan — IDEA-103 duration trend as insurance against persistent bond bears

*Written 2026-12-16 by researcher session base-book-components on the lead's goal G157, after the owner chose "Run the long
history" on reading G156. Committed and pushed **before any data is read** (DX42). Anything added after the first data run
goes into `eda.md`, marked post hoc, never back into this plan.*

*Data: lake only, and **nothing after 2021-12-31 for any purpose** (training sandbox, DX136). Every run is logged in
`sandbox_log.jsonl`. The card says `confirmation: holdout_only`. The P7 looks are counted in the signal ledger.*

## Known facts, disclosed before any run

- **1977-81 is not an independent test.** G156's descriptive pre-2008 table (`../2026-12-16_eda_duration-direction/`)
  already showed that the trend score's money before 2008 came from the 1977-81 bear: the score gained +71% there, and its
  Sharpe over 1962-2007 was 0.68 against −0.05 for always long. This card was written after that table. Every reading below
  is therefore also shown with 1965-1981 left out.
- **2022 cannot be independent evidence.** 2022 is a famous bond bear, the worst year for long Treasuries in decades. A
  frozen design run on 2022 onward would "pay out" for reasons everyone already knows, so it cannot confirm an insurance
  claim on its own.
- **So the decision rests on 1962-2021,** and on the number of independent bear episodes in it, which is small (§5).

## 0. Objects and definitions

**The sleeve: a 10-year constant-maturity Treasury**, built from FRED only (one vendor, DX146), as G148 and §4b of G150.
- DGS10 daily (from 1962-01-02) and DTB3 (bills) through `knowledge.shared.eda.data.load_fred`, point in time (the PIT lag
  of the lake).
- Daily excess return: $r_t = \dfrac{y_{t-1} - b_{t-1}}{252} - D(10, y_{t-1})\,\Delta y_t$, with $y$ = DGS10 and $b$ = DTB3
  as decimals, and $D(n, y) = \frac1y\big(1-(1+y/2)^{-2n}\big)$ a par bond's duration.
- **Check:** DGS5 (daily from 1962) builds a 5-year sleeve the same way; the 10-year and 5-year sleeves should correlate
  above 0.90 daily.
- **Scaling:** the sleeve traded alone is scaled to 10% a year ex ante ($0.10/\hat\sigma_{63}$ set at each month-end, held
  the next month), as G148.
- $R_m$ compounds the unscaled daily excess return over month $m$.

**The score (IDEA-101's trend score, fixed):** $S_m = \tfrac12\operatorname{sign}(R_{m-11:m}) + \tfrac12\operatorname{sign}(R_m)$,
in $\{-1, 0, +1\}$, set at month-end $m$ and held over the next month.

**The overlays** multiply the sleeve's position:
- **Always long (L):** 1.
- **A (long/flat):** 1 if $S_m > 0$, else 0. This is the same rule as G156's A.
- **B (long/short):** $S_m$, i.e. +1, 0 or −1.
- **Split vote held (sandbox variants A0 and B0):** keep the long when $S_m = 0$. A0 = 1 unless $S_m < 0$, then 0; B0 = 1
  unless $S_m < 0$, then −1. These are cheaper insurance; they are logged and uncounted, and shown beside A and B.

**Costs.**
- **Each change of position** pays 2 bp of the sleeve's notional per unit changed. ZN costs about 1.4 bp a unit (the
  repo's `FuturesTerms`: a fee of 2.25 dollars plus one tick of 1/64 at a price of 125). 2 bp rounds that up.
- **The short** pays a further 0.50% a year of its notional while held (borrow and roll, stated, not fitted). A stress
  rerun uses 1.00% a year.
- The short's return is $-r_t$ minus that cost. $r_t$ is already an excess return over bills, and a short in futures earns
  no bill twice.

**The test book: a 60/40 proxy**, monthly rebalanced, from two sources over the same period. This is not a splice: each
asset comes from one vendor end to end.
- **Stock side:** 60% the Ken French daily US market excess return (Mkt−RF).
- **Bond side:** 40% the unscaled FRED 10-year sleeve.
- **Overlays:** the book is run plain, and with A or B on the bond side (its 40% multiplied by the overlay). Nothing is
  re-levered.
- **Window:** 1963-01 (the first month with a score) to 2021-12.

**States.** From `alpha_research/signals/regimes.py` at clock 2021-12-31: `equity_drawdown` and `rates_rising`, where the
history allows.

## 1. Regime labels, dated from the yield path before any strategy P&L is read

The labels are descriptive. They split each overlay's P&L into the premium paid and the payout received. They are built
from month-end DGS10 only, by a rule fixed now, and written to `results/regimes.json` before any overlay P&L is computed.

- **Zigzag on month-end DGS10** with a reversal threshold of 0.75 percentage points:
  - a leg ends at the extreme from which yields reverse by at least 0.75 pp;
  - up legs are yield rises (bond bears), down legs are falls (bulls).
- **Persistent bear:** an up leg that lasts at least 9 months and rises at least 1.25 pp.
- **Short sell-off:** any other up leg.
- **Bulls and chop:** every month not inside a persistent bear (down legs and short sell-offs together).
- **The secular regime 1965-01 to 1981-09**, named from the published record (the long rise of yields that ended at the
  1981 peak), is a separate label. Its persistent bears are counted as **one** independent group.
- **Independent bear groups:** the 1965-81 regime is one group, and each persistent bear after 1981-09 is one group.
  Before 1965-01 there is no expected bear.
- **Known in advance:** the record names 1994 (Feb to Nov) as a bear. If the zigzag rule does not date it, the rule is
  still kept, and `eda.md` says so.

## 2. Economic chain

- **Who.** Bond holders who anchor on the current policy rate, and liability matchers who sell late. In inflationary bears,
  holders whose stock hedge stopped working.
- **Pressure.** In a persistent bear, inflation and the policy rate surprise upward for months, and yields reprice in steps.
- **Trace.** The sleeve's excess returns are autocorrelated over months in persistent bears, and the 12-month trend turns
  down early in a bear and stays down.
- **Returns.** A and B lose a little in bulls (the premium) and gain more in persistent bears (the payout). On the bond
  side of a 60/40, they cut the book's worst drawdowns.

## 3. Implications

All rows read 1963-01 to 2021-12 unless a row says otherwise. Descriptive rows describe yields and the unsigned sleeve.
Rows of tier `predictive` are the P7 looks.

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `sleeve_check` | trace | the 10-year and 5-year sleeves agree | daily correlation of the two FRED sleeves | ≥ 0.90 | below 0.80 | descriptive |
| `hedge_lost_in_bears` | who | in persistent bears, holders lose the bond's hedge of stocks | 63-session correlation of Mkt−RF with the sleeve at month-ends, inside persistent bears and outside | higher inside | not higher inside | descriptive |
| `bear_episodes` | pressure | persistent bears exist in the record and are few | the zigzag rule of §1: count, dates, length, rise in yield; independent groups | at least 4 independent groups | fewer than 3 | descriptive |
| `trend_in_bears` | trace | the sleeve trends in persistent bears and not in bulls | variance ratio $VR_{12}$ of monthly $R_m$, inside persistent bears and outside them (Lo-MacKinlay z) | above 1 inside, near or below 1 outside | not higher inside than outside | descriptive |
| `score_short_in_bears` | trace | the score turns down early in a bear and stays down | share of persistent-bear months with $S_m < 0$, and months from each bear's start to the first $S_m < 0$ | above 0.5; under 4 months | below 0.3 | descriptive |
| `whipsaw_in_bulls` | failure: choppy bulls | the score flips in bulls and ranges | sign changes of $S_m$ a year, in bulls and in bears | more flips in bulls | — (a count) | descriptive |
| `bear_end_reversal` | failure: policy reversal | the score stays short past a bear's peak | months after each persistent bear's end with $S_m < 0$, and the sleeve's return over them | short for 1 to 6 months | — (a count) | descriptive |
| `crash_cost` | failure: equity crash | a short side loses in equity crashes | in the worst 10% of Mkt−RF months: the sleeve's mean return, and how often B is short | sleeve positive; B short in few | — (a cost to state) | descriptive |
| `short_bears_missed` | failure: short bears | the 12-month trend misses short sell-offs | the score's share of short sell-off months with $S_m < 0$, against persistent bears | lower in short sell-offs | — (context) | descriptive |
| P7-1 | returns | the score predicts the sleeve over the next month | §4 | IC > 0 | IC ≤ 0 | predictive |
| P7-2 | returns | the score predicts the sleeve over the next 3 months | §4 | IC > 0 | IC ≤ 0 | predictive |
| P7-3 | returns | the score predicts the sleeve over the next 6 months | §4 | IC > 0 | IC ≤ 0 | predictive |

## 3a. Standard panels

- **P1 signal and input audit**, required:
  - coverage of DGS10, DGS5, DTB3 and the Ken French daily file, and the PIT shift;
  - the score's shares long, flat and short; sign changes a year; longest run.
- **P4 events, regimes and change over time**, required:
  - the yield path with the dated bears;
  - the sleeve table (§6);
  - the premium and payout table (§6);
  - the 60/40 proxy table (§6), and its windows.
- **P8 redundancy**, required: the correlation of the overlays' streams with Mkt−RF and with the always-long sleeve.
- **P3 tails:** used (`crash_cost`).
- **P2, P5, P6:** not used. One sleeve, no futures curve.

## 4. P7 predictive looks (counted; at most 3)

Each look is one signal-ledger row in family `ts_momentum`.
- **Score:** $S_m$ at month-ends, 1963-01 to 2021-11.
- **Returns:** the sleeve's excess return at 10% volatility, to 2021-12-31.
- **Horizons:** the three looks differ only in horizon. The insurance claim says the score should predict better over the
  months a persistent bear lasts than over one month.

- P7-1: does $S_m$ predict the 10-year sleeve's excess return over the next month, horizon 21 sessions, time_series
- P7-2: does $S_m$ predict the 10-year sleeve's excess return over the next 3 months, horizon 63 sessions, time_series
- P7-3: does $S_m$ predict the 10-year sleeve's excess return over the next 6 months, horizon 126 sessions, time_series

**Power.** Over 707 months, a true IC of 0.05 gives an expected t of about $0.05\sqrt{707} \approx 1.3$ at the one-month
horizon. Overlap reduces the effective sample at 3 and 6 months, roughly by the horizon in months. The looks are not
independent of 1977-81 (disclosed above).

## 5. What the EDA will recommend (fixed now; the lead decides)

**Spec as an insurance module candidate**, when all hold for A or for B (at the fixed lookback, the base cost):
1. **The 60/40 proxy.** With the overlay on the bond side, both the max drawdown and the Calmar ratio over 1963-2021 are
   better than the plain 60/40.
2. **Payouts from more than one regime.** The overlay's payout over always long is positive in at least 3 independent bear
   groups (§1).
3. **Not only 1965-81.** With 1965-01 to 1981-09 left out, the overlay's payout-to-premium ratio is at least 0.5, so
   outside the secular bear it does not merely bleed. The ratio is the sum of gains over always long in persistent bears,
   divided by the sum of losses over always long elsewhere.
4. **P7-3** has IC > 0.

**Otherwise: close**, after the failure review (G132).

**Power, stated now.**
- The number of independent bear groups is expected to be small, about 4 to 7.
- Every per-episode count is a description of a handful of cases, not a test.
- The 60/40 drawdown comparison rests on a few drawdowns, and the deepest of them may fall in 1973-74 and 2008, where a bond
  short is not what helped.

## 6. Measures (all sandbox, not counted, except the looks)

- **Sleeve, L against A and B** (and B at the stress cost, and the split-vote variants), at 10% volatility:
  - Sharpe and $t$, annual return, max drawdown, Calmar, worst month, monthly skew, and the mean of the worst 1% of days;
  - over 1963-2021, and over 1982-2021 (1965-81 left out; 1963-64 kept is negligible).
- **Premium and payout:**
  - each overlay's return minus always long's;
  - summed per year in bulls and chop (the premium);
  - per persistent-bear episode (the payout);
  - the payout-to-premium ratio, over the whole span and with 1965-81 left out.
- **60/40 proxy, plain against bond-side A and B:**
  - max drawdown and Calmar over 1963-2021;
  - the return in the windows 1973-01..1974-12, 1977-01..1981-09, 1987-08..1987-11, 2000-09..2002-10, 2008-01..2008-12
    and 2020-02-19..2020-03-23.
- **Crash hedge given up:** in the worst 10% of Mkt−RF months, the share in which B is short, and the sleeve's mean return.
- **Lookback neighbourhood:**
  - Grid: the long lookback is 3, 6, 9, 12, 15, 18 or 24 months; the 1-month part is fixed.
  - A and B on the sleeve and in the 60/40, sandbox, logged, uncounted.
  - **Luck line:** random three-state signs with each lookback's flip rate replace $S$, 1,000 draws, seed 157. The
    statistic is the best Sharpe gain over always long across the seven lookbacks; the line is its 95th percentile.
  - The reading is a plateau, a spike or nothing.

## 7. What is not done here

- No data from 2022 or later, for any purpose.
- No ETF, futures or splice in the sleeve. The sleeve is FRED only.
- No search outside the stated grid.
- No spec, screen or review.
- No subagents.
