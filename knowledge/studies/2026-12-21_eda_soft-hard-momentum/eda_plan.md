# EDA plan — IDEA-106 soft-hard-momentum

*Written 2026-12-21 by researcher session rf-team-g162-credit-hedge (goal G206). Commit this file **before** running
any data (DX42, design §3a step 3). Anything added after the first data run goes into `eda.md` marked post hoc, never
back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7 predictive look reads
the training period only, to 2021-12-31 (DX52).*

**Nothing runs until the owner signs off `fred/macro/alfred_us/native`** (report:
`docs/data/history/2026-12-21_alfred_soft_hard_verification.md`, WARN). Until then no check, panel or look is run, and
no survey or activity series is read against a return. Only the economic case was judged before this plan (DX165): no
pass-chance or power number is written here or used anywhere.

## 0. What is tested, what it conditions, what it must beat

**The state.** Each month end, business and household surveys are losing momentum relative to activity data, both read
as they were published by that day. In the state, the book holds half of its stock and credit exposure next month.

**What it conditions** (the card's *applies to*): the risk a book holds in stocks and credit. Two carriers are named:
the stock leg of a 60/40 (SPY), and the base book's credit sleeve (LQD, HYG, EMB). It sizes a holding and is not a
position of its own.

**What it must beat:** holding less all the time. A book that cuts half its exposure in a share $q$ of months holds on
average $1 - q/2$ of it. The comparison is the same carrier held at that constant fraction, and the two compared at the
same volatility (DX162). Holding less earns less in a rising market whatever the timing, so beating full exposure proves
nothing; beating the constant fraction is the claim. The EDA does not run this comparison: it is the spec's test. The
EDA's looks read the part of it that matters, whether the months cut earn less than the months held.

## 1. Economic chain

From the card's thesis:

- **Who:** purchasing managers and households, who see orders, hours and job prospects first and report them in surveys
  published before the month's activity data; and investors and forecasters, who discount surveys as noisy and wait for
  the activity data, published weeks later and revised.
- **Pressure:** slow repricing. Earnings forecasts and risk budgets are cut only when the activity data turn, so stocks
  and credit stay priced on the activity data while the surveys already report a slowdown.
- **Trace:** survey momentum below activity momentum, followed by a fall in activity momentum one to six months later,
  in data as published at the time.
- **Returns:** stocks and credit earn less over bills in the month after the state is on than in months it is off,
  enough to pay for the premium given up by holding less.

## 2. The rule, fixed before any data

### 2a. Inputs (all monthly, from `fred/macro/alfred_us/native`)

| Side | Series | Momentum | Why this version |
|---|---|---|---|
| soft | `UMCSENT` Michigan sentiment, final | 12-month change in the level | hardly revised (0.1% of spread); ALFRED dates are Michigan's own release days |
| soft | `GACDFNA066MNFRBPHI`, `NOCDFNA066MNFRBPHI` Philadelphia Fed, general activity and new orders, **not seasonally adjusted** | 12-month change in the level | the adjusted versions are revised by 21-23% of spread; a 12-month change needs no adjustment |
| soft | `GACDINA066MNFRBNY`, `NOCDINA066MNFRBNY` Empire State, the same two items, not seasonally adjusted | 12-month change in the level | as above (adjusted: 29-32%) |
| hard | `PAYEMS` payrolls, `INDPRO` industrial production, `RSAFS` retail sales, `HOUST` housing starts, `DGORDER` durable goods orders | 12-month log change | revised by 18-41% of spread: read as published at the time |

The Dallas Fed survey (`BACTUAMFRBDAL`) is verified but stays out of the rule, as the card's sketch has it; it is read
only in P8 as a cross-check of the soft side. The seasonally adjusted surveys are read only in P1, to show their revisions.

### 2b. Construction

At each month end $t$, from the vintage of each series that was public on day $t$ (ALFRED: the latest publication on or
before $t$; a value not yet published does not exist; a value withdrawn by then does not exist either). The reader is
`ingest_alfred.as_of(rows, t)` on the lake's ALFRED rows. **The hard side is read as first published from the ALFRED
vintages only, never through `get_data`** or any reader of `fred/macro/global/native`, which serve today's revised
values with a fixed lag. The day each value counts as public is fixed in §2d.

1. Momentum $m_{i,t}$ of series $i$: its 12-month change (levels for the surveys, logs for activity), from its latest
   published month.
2. Standardise against the series' own past in that same vintage: $z_{i,t} = (m_{i,t} - \bar m_{i}) / s_{i}$, with the
   mean $\bar m_i$ and standard deviation $s_i$ of its 12-month changes over the 120 months before its latest published
   month. A series enters once it has 36 months of momentum in the vintage.
3. Side scores: $S_t$ is the average of the soft $z_{i,t}$, $H_t$ the average of the hard $z_{i,t}$.
4. Gap $G_t = S_t - H_t$. **State on when $G_t < 0$.** Exposure next month: 50% of the carrier in the state, 100%
   otherwise.

| Symbol | Read as | Meaning | Unit | Example (illustration, not data) |
|---|---|---|---|---|
| $m_{i,t}$ | momentum | 12-month change of series $i$ as published by day $t$ | index points (surveys), log change (activity) | Philadelphia Fed up from 5 to 15: $m = 10$ |
| $z_{i,t}$ | z-score | that change measured in its own past standard deviations | none | $m = 10$, past mean 0, past s.d. 20: $z = 0.5$ |
| $S_t$, $H_t$ | soft, hard score | average z of the survey side and of the activity side | none | $S = -0.4$, $H = 0.3$ |
| $G_t$ | gap | soft minus hard | none | $G = -0.7$: state on, half exposure next month |
| $q$ | share of months cut | fraction of months with the state on | share | $q = 0.45$: constant comparison holds 77.5% |

**Real-time window.** The hard side is in real time from 2001-06 (retail sales, the last series with vintages), so the
first state is at month end 2001-06 and the first held month is 2001-07. Before their ALFRED start (2014-04, 2015-05)
the regional surveys have a single vintage; the not seasonally adjusted versions have not been revised since, and the
plan takes those values as known at the time, on the day §2d fixes. That assumption is the owner's to accept with the
sign-off.

### 2d. The day a value counts as public (amended before any data run, G207; see §7)

Decisions are taken at the close of the last trading day of each month, which is never before the 26th.

| Series | From ALFRED's start | Before ALFRED's start | Source of the calendar |
|---|---|---|---|
| hard side (5 series) | its ALFRED publication day | (not needed: every hard series has vintages from 2001-06 on) | ALFRED |
| Philadelphia Fed (2 items) | its ALFRED publication day (from 2015-04-16) | the month-end of the reference month itself. The survey is released on the third Thursday of the reference month, so on the 21st at the latest; that leaves at least five days to the decision | Philadelphia Fed, Manufacturing Business Outlook Survey page (release on the third Thursday; 8:30 a.m. since 2015-11-19, earlier at 10 a.m. or noon, the same day) |
| Empire State (2 items) | its ALFRED publication day (from 2014-03-17) | the month-end of the reference month. Released around the 15th, the next business day when the 15th is a weekend or holiday, so by the 18th at the latest | New York Fed, Empire State Manufacturing Survey page and its release-schedule notices; in ALFRED's real-time months every first print fell on day 14-18 of the reference month |
| Dallas Fed (P8 only) | its ALFRED publication day (from 2016-01-25); ALFRED dates run one release late in 8 months (2018-08 to 2019-02, 2021-05), which only makes them staler | the month-end of the month **after** the reference month. The survey is released on the last Monday of the reference month (a Tuesday after a holiday), which can fall on the month's last days; one month of lag is the conservative choice | Dallas Fed, Texas Manufacturing Outlook Survey release calendar |
| Michigan sentiment | **FRED's posting, not Michigan's release** (see below): the first month-end on or after the later of its ALFRED date + 35 days and Michigan's next release (the next month's ALFRED date) | (not needed: real time from 1998-08) | FRED's series note ("delayed by 1 month at the request of the source"); one observed posting: November 2026, released by Michigan 2026-11-20, posted by FRED 2026-12-18 (28 days) |

**Michigan's live source is FRED** (G207 hold 3). The study and any live rule read one vendor for this series, the one
already ingested and checked; reading Michigan's own release would be a new source with its own check, and it is not
chosen. ALFRED dates Michigan's value to Michigan's release day, which FRED posts about four weeks later, so the
backtest must not use the ALFRED date. FRED's posting days are not stored anywhere we can read, so the plan fixes a
conservative proxy: a value counts as public on the later of 35 days after its ALFRED date (28 days in the one posting
observed) and Michigan's next release day (the next month's ALFRED date), at the first month-end on or after that day.
The one observed posting fits "FRED posts month m on Michigan's next release day" (November 2026, released 2026-11-20,
posted 2026-12-18, Michigan's next Friday release); the second term covers the December values that Michigan's next
release brings only in early February (9 of 339 months since 1998, found by G207's re-check). In 88% of months Michigan releases inside the reference month (G207's count), so
its value enters one month later than the regional surveys. The grid's "without Michigan" cell (§2c) shows what that
costs.

### 2c. Parameters and the sensitivity grid, named before any data

Three parameters, two values each: **8 cells**. Fixed outside the grid: the 120-month standardisation window (36-month
minimum), the 50% cut, monthly decisions, the five hard series, first-published hard data.

| Parameter | Base | Alternative | Why these two |
|---|---|---|---|
| momentum window | 12 months | 6 months | the card's 12; 6 is the faster reading the data change indexes are usually compared with |
| threshold on $G_t$ | 0 | $-0.5$ | 0 cuts about half the months; $-0.5$ cuts only clear gaps, roughly a third |
| soft set | Michigan + the four regional items | the four regional items only | link 7: the business surveys without household sentiment, whose published sign is the opposite |

How the grid is read (DX155: overfitting is judged by sensitivity, in and out of sample):

- **In this EDA**, the 8 cells are read on links 1-3 only (survey lead over activity, real time, how the state behaves).
  None of them is read against a return.
- **Returns** are read in the EDA only at the base cell, in the three counted looks below.
- **At the spec**, the single run reports all 8 cells in the training years and in the holdout. The reading proposed now
  (the gate is the spec's rule set; the lead decides): the base cell counts only if at least 6 of the 8 cells cut months
  that earn less than the months held, in the training years; and the holdout is read cell by cell, never only at the
  best cell.

## 3. Implications

`check` is the function name in `checks.py` (written after the sign-off, before any run); `tier` is `descriptive` or
`predictive` (a predictive row is a P7 look, §5). Descriptive rows read to 2025-09-30; none reads a return of stocks or
credit except three failure rows, which describe returns to 2021-12-31 only, after the looks are run. No stock or credit
return after 2021-12-31 is read anywhere in this EDA (amended before any data run, G207; see §7).

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `surveys_lead_activity` | who | if managers and households see the turn first, the gap today predicts the change in hard momentum one to six months ahead, beyond hard momentum's own past | regress $H_{t+k} - H_t$ ($k$ = 1, 3, 6) on $G_t$ and $H_t - H_{t-3}$, Newey-West t with lag $k$; 2001-06 to 2025-09; all 8 cells | coefficient on $G_t$ > 0 at 3 and 6 months, t > 2 at the base cell | coefficient ≤ 0, or activity leads: $-G_t$ predicts $S_{t+k} - S_t$ more strongly than $G_t$ predicts $H_{t+k} - H_t$ | descriptive |
| `lead_in_real_time` | trace | the lead is not an artefact of revisions: built from first-published hard data it stays | the same regression with the hard side from the latest vintage instead of the vintage of day $t$ | the real-time coefficient is at least half the revised one | the lead with first-published data is under half the revised one, or its sign flips | descriptive |
| `release_order` | trace | surveys are public before the same month's activity data | for each month, days from month start to first publication, per series (from the verification) | every survey before every activity series in at least 90% of months since 2014 | an activity series is out before the surveys in most months | descriptive |
| `state_persistence` | pressure | slow repricing needs a state that lasts: the gap should open for several months, not flip | share of months in the state, median and longest spell, flips per year; all 8 cells | state on 35-60% of months at threshold 0; median spell ≥ 3 months | median spell 1 month: the state is noise, and its cost in turnover is all the cutting buys | descriptive |
| `gap_vs_both_weak` | trace | the gap itself matters: surveys weak with activity firm is followed by a larger fall in activity than both weak | mean of $H_{t+6} - H_t$ in the four quadrants of ($S_t$ < 0, $H_t$ < 0) | larger fall in the quadrant soft weak and hard firm than in both weak | both weak is followed by the larger fall: plain weak growth is the signal and the gap is noise | descriptive |
| P7-1 | returns | stocks earn less over bills in the month after the state is on | §5 | slope > 0 | slope ≤ 0 | predictive |
| P7-2 | returns | the credit sleeve earns less over bills in the month after the state is on | §5 | slope > 0 | slope ≤ 0 | predictive |
| P7-3 | failure: old price news | the state is not a delayed price trend: the result holds in months where the 10-month price trend still says hold | §5 | slope > 0 | slope ≤ 0 | predictive |
| `onset_after_price_fall` | failure:`equity_drawdown` | surveys fall because stocks fell: state onsets follow a stock drawdown | share of state onsets with SPY 10% or more below its high in the 3 months before | under half of onsets | most onsets follow a drawdown: the state repeats an old price move | descriptive |
| `state_in_rebounds` | failure:`bear_rebound` | the cut misses the rebound from a bear market, when surveys are still weak | share of `bear_rebound` months with the state on, to 2021-12-31 only (the proxy is defined by SPY's own monthly return, so counting it later reads returns in the holdout); SPY return in those months to 2021-12-31 only, described after the looks | state on in under half of rebound months | state on in most rebound months | descriptive |
| `state_in_inflation` | failure:`high_inflation` | an inflation surge depresses households while activity holds | months with CPI above 4%: state on with and without Michigan in the soft set | the state turns on mainly through Michigan in those months | the business surveys alone turn the state on as often as with Michigan: then inflation is not what drives it | descriptive |
| `state_in_qe` | failure:`qe_expanding` | central-bank buying lifts stocks whatever the data say | share of `qe_expanding` months with the state on, to 2025-09; returns there to 2021-12-31 only, described after the looks | (describes the failure) | n/a: a description, not a test | descriptive |
| `false_alarms` | failure: surveys fall for other reasons, not measurable | in 2022-2025 surveys were weak and activity steady; the cut then missed gains | months in the state from 2022-01 to 2025-09 and what hard momentum did six months later. **No stock or credit return after 2021-12-31 is read here**: pairing the state with those returns is a look into the holdout (GL-8); its cost is read only in the spec's single run | in most of those state months hard momentum did not fall six months later (the false alarm the card expects) | (a description of the state and of activity, not of returns) | descriptive |

## 4. Standard panels

- **P1 signal and input audit** — required. Coverage, start, gaps and publication days per series; first-published
  against latest value for every series (the revision table of the verification, as a picture); the seasonally adjusted
  against the unadjusted surveys; $S_t$, $H_t$, $G_t$ through time with the state shaded.
- **P4 events, regimes and change over time** — required. The state against the shared event list (`events.yaml`) and the
  regime proxies `equity_drawdown`, `bear_rebound`, `high_inflation`, `qe_expanding`; the state's share by period
  (2001-2007, 2008-2013, 2014-2019, 2020-2021, 2022-2025-09). The `bear_rebound` overlay stops at 2021-12-31: the proxy is
  SPY's own return in the month, so pairing it with the state in force that month reads a return. The other proxies are
  paired with the state at the same month end only (prices up to that day, no later return); the 2022-2025-09 shares
  count the state alone.
- **P8 redundancy** — required. Overlap of the state with conditioners already held or tested: the 10-month price trend
  on SPY (IDEA-086, IDEA-037), the VIX-curve inversion (IDEA-094), `curve_inverted`; and the gap with Dallas added to the
  soft side. Measured as the share of months both are on and the correlation of the two 0/1 series.
- **P2 linear relation** — not used: the conditioner is a 0/1 state on exposure; its relation to returns is the looks.
- **P3 tails** — not used: the card's claim is about average monthly returns, not tail dependence.
- **P5 multi-asset rotation** — not used: not a cross-sectional card.
- **P6 futures curve** — not used: no futures.

## 5. P7 predictive looks (counted; at most 3)

Each look is one signal-ledger row in the card's family `macro_regime`. A look reads the training period only: the tool
cuts the score and the returns at 2021-12-31 and refuses a later clock (DX52). Base cell only.

**Score.** One row per month: the last trading day of month $t$ carries $+1$ if the state is off ($G_t \ge 0$, hold all)
and $-1$ if it is on (hold half); other days are blank. The forward return is the next 21 sessions, so the slope is half
the difference in mean return between months held and months cut, with a Newey-West t (lag 21).

- P7-1: does the month after the state earn less on US stocks, SPY total return over 3-month bills (DTB3), month ends 2001-06 to 2021-11, horizon 21 sessions, time_series
- P7-2: does the month after the state earn less on the base book's credit sleeve, LQD HYG EMB equal weight, total return over bills, month ends 2008-01 to 2021-11 (EMB from 2007-12), horizon 21 sessions, time_series
- P7-3: does P7-1 hold in months where SPY's 10-month price trend still says hold (close above its 10-month average at month end), the score blank otherwise, horizon 21 sessions, time_series

Order: P7-1 first. If its slope is ≤ 0, P7-2 and P7-3 are still run (each tests a different carrier or failure), and
the result is reported for all three. No further look is added after a result.

## 6. Data windows (declared in `study.yaml`)

| Input | Frequency | Read from | Read to | Status |
|---|---|---|---|---|
| `fred/macro/alfred_us/native`: the 11 rule series, the Dallas survey and the five adjusted surveys | monthly | observations from 1985-01-01 (the 120-month window before the first state in 2001-06, plus the 12-month change), vintages from each series' first | 2025-09-30 (descriptive), 2021-12-31 (looks) | unverified: waits for the owner's sign-off |
| `yfinance/bars/etf_us/1d`: SPY, LQD, HYG, EMB | daily | 2000-08-01 (SPY's 10-month average at 2001-06) | same | signed off |
| `fred/macro/global/native`: DTB3, CPIAUCSL, WALCL (cash, two regime proxies) | daily / monthly / weekly | 2000-08-01 | same | signed off |

None of these reads a reserved window (`RESERVATIONS.yaml`: US stocks and Treasury yields are reserved 1970-1992; this
study reads stocks from 2000-08).

## 7. Amendments before any data run

The plan was first committed in `1d2edf06` (2026-12-21 06:55 SGT), after the data were ingested and verified and before
any check, panel or look ran: `checks.py` is still the template, the notebook is empty, no return has been read. The
independent check G207 (researcher session spare-4, PR #390) held it on three points, and the amendments below were made
in the commit that follows `602c291a`, still before any data run:

1. §2b: a value withdrawn by day $t$ does not exist on day $t$; the reader is `ingest_alfred.as_of`, fixed so that it
   no longer brings withdrawn values back (G207 hold 1); the hard side is read from ALFRED vintages only, never through
   `get_data`.
2. §3: the rows `state_in_rebounds`, `state_in_qe` and `false_alarms` read no stock or credit return after 2021-12-31
   (G207 hold 2a). The state itself, with activity data and no return, is still described to 2025-09.
3. §2d (new): the day each value counts as public, including survey values from before ALFRED's start, with the source
   of each calendar (G207 hold 2b); and Michigan's live source, FRED, with a conservative posting rule (G207 hold 3).
4. After G207's re-check (spare-4, PR #390 at `8b58f4ea`), still before any data run: `state_in_rebounds` counts the
   state in rebound months to 2021-12-31 only, since `bear_rebound` is defined by SPY's own monthly return; and
   Michigan's public day is also no earlier than Michigan's next release, which changes 9 December values. And P4's
   `bear_rebound` overlay stops at 2021-12-31, the other overlays pair the state and the proxy at the same month end
   (PR #390 at `f83a1aa4`).

No parameter, grid cell, look or comparison was changed.
