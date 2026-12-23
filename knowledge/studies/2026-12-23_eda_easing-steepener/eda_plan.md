# EDA plan — IDEA-099 Easing-state steepener, 3 months against 10 years

*Written 2026-12-23 (goal G279, exploration agent idea099). Committed **before** any series is loaded (DX42, design §3a
step 3). Anything added after the first data run goes into `eda.md` marked post hoc, never back into this plan.*

## 0. What is read, what is not, and what was seen before

**The trade.** Long the 3-month rate, short the 10-year, both legs with the same dollar value of one basis point (DV01), held
only while the Fed has eased by more than 0.75 points over 126 sessions. Results are written in **points of slope**: a gain
of 1.00 means what a one-point steepening pays.

**Inputs (FRED only, lake).**

| series | from | to | used for |
|---|---|---|---|
| DFF | 1954-07 | 2021-12-31 | dating the state and counting cycles; the only series opened before 1993 |
| DTB3, DGS10, DGS2 (and T10Y2Y inside `regimes.py`) | 1993-01 | 2021-12-31 | the legs; bill rates turned from discount to bond-equivalent yield |
| CPIAUCSL | 1992-01 | 2021-12-31 | inflation over 12 months, above or below 3 percent |
| BAA10Y | 1993-01 | 2021-12-31 | months of credit stress (Moody's spread, never the yields) |
| NBER dates | `knowledge/shared/eda/nber_cycles.yaml` | | recessions and their announcement dates |

SPY's trading days enter only as the calendar of `regimes.py`. CME settles (ZQ, SR3, ZN) are exchange data: not read.

**Which years are clean for this card.**

| years | state |
|---|---|
| 1962-1969 | the 10-year is not reserved, but IDEA-103 read its level and returns (1963 on). Nobody here has read the 3m10y slope in easings. **Not opened**; the easing after the 1966 squeeze is the one early case left. Which years the state is on is read from DFF only |
| 1970-1992 | Treasury yields **reserved** (RES-001, G127). Not opened. The card's "about 7 cycles, 118 months" counted these years |
| 1993-2021 | **used**: IDEA-097 read the 2s10s steepener in this same state (ledger row 60) and the average steepening of 3m10y after seven first cuts (+1.35), and this card was written from those results. This EDA describes these years; nothing found in them confirms the card |
| 2022-01 to 2025-09 | the card's own holdout ("data to 2021 only", DX136). **Not opened here.** No longer unread: the Treasury exploration of 2026-12-22 (`2026-12-22_exploration_treasuries`) drew the monthly 10-year minus 3-month spread to 2025-09. Two of the card's three pass conditions for those years can be read off that chart |
| from 2025-10 | closed for everybody (research cutoff) |

**Seen before this plan was written:** all of IDEA-097's `eda.md`; the saved section 4 of the Treasury exploration, with its
list of inversions (2000-08 to 2000-12, 2006-08 to 2007-04, 2019-06 to 2019-09, 2022-11 to 2024-11); the public record of the
Fed's moves. From that record: the cuts of 1995-07 to 1996-01 and of 1998-09 to 1998-11 add up to 0.75 each, exactly the
card's threshold, so I expect the state to miss them or to catch them by noise in the daily funds rate.

**The line that is not crossed.** No return or slope change after a month-end on which the state is on is computed, printed or
drawn by that state. The state is described by itself. Slope paths in event time stop on the day the state becomes known.
The question "how much of each steepening came before the state could be known" needs a whole: it is the distance from
the slope's low to its high, both picked with hindsight. What is left after the state is known is then positive by construction:
a ceiling, never a result of the rule.

## 1. Economic chain

- **Who:** money-market funds and banks that hold bills and term deposits, and borrowers and lenders who set front-end rates on
  the path the Fed has announced. The long end belongs to pensions, insurers and reserve managers, who trade on term premium
  and inflation.
- **Pressure:** they price too few cuts. A 3-month bill bought before a cut then yields more than overnight money turns out to
  cost.
- **Trace:** the short rate falls with the policy rate and the 10-year hardly does; the slope steepens; enough of that is still
  ahead once 0.75 points of cuts have been seen, and the 0.75-point rule sees the cycles.
- **Returns:** the steepening comes from the short leg (the mispricing), not from a fall in long bonds, and is larger than what the
  position costs to hold.

**What it costs to hold.** With funds rate $f$, bill yield $y_{3m}$, 10-year yield $y_{10}$ and durations $D_{3m}$ and $D_{10}$, one
year of holding with nothing moving pays, in points of slope,

$$c = \frac{y_{3m} - f}{D_{3m}} - \frac{y_{10} - f}{D_{10}}$$

$D_{3m}$ is about a quarter of a year, so a bill yielding 0.25 points less than overnight money costs one full point of slope a
year. Roll-down is left out of $c$ and stated beside it as a rough figure from the 2-year and the 10-year.

## 2. Implications

Dates of first and last cuts (public record, each checked against a fall in DFF): 1995-07-06 to 1996-01-31, 1998-09-29 to
1998-11-17, 2001-01-03 to 2003-06-25, 2007-09-18 to 2008-12-16, 2019-07-31 to 2020-03-15. "The state" is the card's: at a
month-end, DFF (point in time) 126 sessions earlier minus now above 0.75.

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `front_follows_policy` | who | the 3-month rate moves with the policy rate, the 10-year much less | monthly changes 1993-2021 on the same month's change in DFF (5-session means), NW errors | 0.6 or more against 0.3 or less | the 10-year's slope coefficient is at least the 3-month's | descriptive |
| `bill_prices_too_few_cuts` | pressure | in quarters when the Fed cut, the bill bought at the start yielded more than overnight money cost | calendar quarters 1993-2021: bill yield at the start minus the average DFF of the quarter; quarters with a fall in DFF of 0.20 or more against quiet quarters (change below 0.10). A same-quarter fact, sorted by what the Fed did in it | positive in cut quarters, slightly negative in quiet ones | the median in cut quarters is zero or less | descriptive |
| `state_sees_the_cycles` | trace | the 0.75-point rule switches on in the easing cycles | the state at month-ends in the five cycles since 1993; the same for 0.50 and 1.00, for daily and 5-session DFF; the state alone | 3 of 5, by the arithmetic above | on in 3 or fewer of the 5 | descriptive |
| `steepening_left_when_known` | trace | at least half of the low-to-high steepening is still ahead when the state is known | slope low: lowest 5-session mean from 12 months before the first cut to 3 months after it; high: highest from the first cut to 12 months after the last; share done at the first month-end with the state on | under half done | more than half done in most of the cycles the state saw | descriptive |
| `short_leg_does_it` | returns | the steepening is the short rate falling, not the 10-year rising | the same low and high dates: change of each leg | short leg more than half in every cycle | the 10-year's rise is the larger part in 3 or more of 5 | descriptive |
| `cost_below_the_steepening` | returns | holding costs less than the steepening usually brings | $c$ at the first month-end of each spell of the state, and its median over all month-ends with the state on, known on the day | under 1 point a year | the median cost is above 1.35 points a year (the average steepening of 3m10y in the 12 months after a first cut, recorded by IDEA-097) | descriptive |
| `p7_steepener_in_state` | returns | the steepener earns after its cost in the months after the state is known | P7-1 of section 4, not released | positive, in most cycles | section 4 | predictive |
| `zero_bound_pins_front` | failure:zero_rates | at the zero bound the slope moves with the 10-year only | R² of the 3-month's monthly change in the slope's change, inside and outside `zero_rates` | near 0 against 0.4 or more | not lower inside | descriptive |
| `long_end_rallies_more` | failure:flight to quality | the steepener is partly a short position in bonds | beta of the steepener's monthly result on the 10-year's, both at the same volatility; share of cut months in which the 10-year fell more than the 3-month | beta about -0.4 | beta above -0.2 and share below 10% | descriptive |
| `cuts_already_priced` | failure:cuts priced | the slope gains little when the bill had priced the cuts | funds rate minus bill yield on the last session before each first cut, against the fall in DFF over the next 12 months | 1998 the case | no cycle in which less came than was priced | descriptive |
| `state_ends_late` | failure:hiking_cycle | the state stays on after the last cut and may meet the first hike | months from the last cut to the state's end; hikes inside the state; all spells 1954-2021 from DFF | up to 6 months late | no hike of 0.20 or more inside any spell | descriptive |
| `inflation_lifts_long_end` | failure:high_inflation | with inflation above 3 percent the 10-year rises or falls less in cut months | cut months split by CPI over 12 months above or below 3 percent: same-month change of each leg | 10-year higher by 0.05 points or more | not higher | descriptive |

**How the recommendation is read (fixed here).**
- `proceed`: who, pressure and both trace rows hold and the cost row is not refuted.
- `narrow`: who and pressure hold, and what fails is a choice of this card (the 3-month bill as the short leg, or the 0.75-point
  trigger). The narrower question must follow from the numbers.
- `conditioner`: the state describes something useful for another book while this trade does not pay for itself.
- `close`: the pressure link is refuted, or the trade fails on more than one link and no choice of instrument or trigger repairs it.
The number of cycles is stated as a fact and decides nothing by itself.

## 3. Standard panels

- **P1 signal and input audit** — required: coverage and gaps of each series; distribution of monthly changes; the state read at
  month-end against other days of the month; the daily funds rate against its 5-session mean.
- **P4 events, regimes and change over time** — required: slope, cost and state on the event list (values on the day and the
  month's change, same month only); monthly slope changes by `hiking_cycle`, `curve_inverted`, `high_inflation`, `zero_rates`; CUSUM.
- **P8 redundancy** — required: the state against IDEA-097's (the same rule), the regimes, NBER months; the monthly steepener against
  2s10s, the 10-year alone and the credit spread.
- **P2 linear relation (beta ± NW SE)** — used: in `front_follows_policy` and `long_end_rallies_more`.
- **P3 tails** — used: the steepener in the tenth of months with the largest widening of the credit spread. Stocks are not on FRED for
  these years, so IDEA-097's recorded figure for 2s10s is quoted instead.
- **P5 multi-asset rotation** — not used: one spread, no cross-section.
- **P6 futures curve** — not used: it needs CME settles.

**Wider than the card (description only).** Distribution of the slope's monthly changes against a normal curve; worst and best months;
by decade at 10% volatility: the steepener **always held** with its cost, 2s10s always held, the 10-year short (largest fall and credit-stress
months beside the Sharpe); recessions: months from the slope's low, first cut and known state to the NBER peak and its announcement;
inflation; which leg moved in every month the slope steepened. "Always held" is an asset, not the card's rule. No growth curve is drawn.

## 4. P7 predictive looks (counted; at most 3)

Declared, **not released**: none is run in this EDA. They are released, if at all, by the lead.

- P7-1: does the DV01-neutral 3m10y steepener, with its cost of holding, earn over the next 21 sessions when the easing state is on at the month-end, horizon 21 sessions, time_series
- P7-2: does the short leg alone (3-month bill against overnight funds) earn over the next 21 sessions when the state is on, horizon 21 sessions, time_series
- P7-3: does the same steepener earn when the state starts at the first cut (a fall of more than 0.20 points over 21 sessions) instead of after 0.75 points, horizon 21 sessions, time_series

**How they would be made.** Entry at the next session after the month-end; returns from yields with the cost of holding included,
not slope changes; both legs' notional traded at a cost of half a basis point of yield each way; 10% volatility set from the 63 sessions
before. Results listed cycle by cycle beside: always held, IDEA-097's 2s10s in the same state, and an outright short in the
10-year of the same volatility. On 1993-2021 this would only repeat used years. It says something new only on 1970-1992 (after RES-001 is
released) and on the late 1960s.

**What would refute the idea.** Any one of: P7-1 zero or less after costs; the whole gain from one cycle; no gain beyond the outright short in
the 10-year; P7-2 zero or less (then there is no mispricing in the short leg, whatever the steepener did).
