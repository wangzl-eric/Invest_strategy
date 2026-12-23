# EDA plan — IDEA-060 in contango the crude holder pays

*Written 2026-12-23. Committed before any data run (DX42, design §3a step 3). Anything added after the
first data run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. Nothing here
pairs the curve with a later price: no predictive look (P7) is released for this EDA.*

## 0. What was already known before this plan

- **The recorded replication** (`2026-11-17_crude_curve_sign_replication`, 2026-11-18, eight variants
  counted): crude 1985 to 2024, after a backwardated month-end a rolled long earned about 2.5% a month
  more than after contango; the front price did not differ by state; the continuous slope said nothing;
  2010 to 2024 alone gave about 1.1% a month, $t$ 0.8. It is cited, not run again. So the crude sample
  is **seen**: nothing below is fresh evidence for the returns link.
- **The commodity-curve study** (`2026-12-16_commodity-curves`): 2010-06 to 2021-12, USO −13.6% a year,
  of which front price +0.4% and roll −11.6%; contango on 72% of sessions.
- **The first triage:** one-year crude slope backwardated at 52% of month-ends from 2010 to 2025, with
  about seven spells of each state.

Two things are therefore new here: 1993 to 2009 and 2022 to 2024 described the same way, and the split
of the fund's lag into an arithmetic part and an economic part.

## 1. Economic chain

- **Who:** two groups hold crude forward. Producers and stockholders sell futures to fix a price. Fund
  investors (USO and the like) buy the nearest futures because they cannot store barrels. When stocks
  are ample somebody must be paid to store the surplus oil, and the fund investor pays that bill.
- **Pressure:** a glut pushes the near contract below the far one until the gap covers tank rent plus
  interest (contango). Arbitrage caps that gap while tanks are free. A shortage has no such cap: nobody
  can borrow barrels from the future, so the near contract can stand far above the far one
  (backwardation).
- **Trace:** the sign of the curve, which should move slowly because stocks move slowly; a contango that
  is shallow and capped except when tanks fill; a backwardation that has a longer tail.
- **Returns:** a holder who rolls gets the front price change **plus** the slope. The second part is
  arithmetic, not a discovery. The economic claim is only this: the front price does not move against
  the holder by the same amount. That claim needs prices after the sign was known, so it is **not**
  tested here (§4).

## 2. Implications

"Same month" means the state and the return are read over the same month: the state of a month is the
sign of its own average slope. It describes; it cannot be traded.

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `holders_stay_in_contango` | who | If fund investors hold crude for access and do not watch the curve, trading in USO does not dry up in contango months | USO dollar volume, median month by same-month sign; also within calendar years | contango months at least as busy | median contango-month volume under half the backwardated one | descriptive |
| `contango_is_capped` | pressure | If storage caps contango and nothing caps backwardation, the slope has its longer tail on the backwardated side, and extreme contango sits in glut episodes | C1 against C2, daily from 1993; 1st and 99th percentile, skew, dates of the deepest contango | skew above 0; the deepest 1% of contango in 2008-12 to 2009-03 and 2020-03 to 2020-05 | skew below 0 without those two episodes | descriptive |
| `interest_is_part_of_contango` | pressure | If the slope is storage plus interest minus scarcity, bill rates enter it: contango of the same storage cost is deeper when bills pay 5% | annualised slope plus the 3-month bill rate, by year and by bill level | the slope plus interest is above 0 more often than the slope | the correction changes the sign on under 5% of days | descriptive |
| `sign_persists` | trace | If stocks move slowly, the sign lasts for months | spells of month-end sign, transition share, autocorrelation of the slope | sign unchanged from one month-end to the next at least 80% of the time | unchanged under 65% of the time | descriptive |
| `month_end_is_typical` | trace | If the sign is a state and not a print, the month-end read agrees with the rest of the month | month-end sign against the majority of days in the same month, and against reads on day 5, 10 and 15; C1/C2 against C1/C4 and C2/C4 | agreement at least 85% | agreement under 75% | descriptive |
| `lag_is_the_roll` | returns | If the lag is arithmetic, USO minus the front price change in a month equals the roll part plus bill interest minus fees | monthly regression of the USO lag on roll plus interest, same month, 2006 to 2024-03 | slope near 1, $R^2$ above 0.8 | slope outside 0.8 to 1.2 or $R^2$ under 0.5 | descriptive |
| `spot_is_the_noise` | returns | If the roll is a slow bill and the front price is the risk, most of the month-to-month movement is front price, while the roll adds up over years | variance shares of the monthly hold-contract-2 return; yearly sums of each part | roll under 15% of monthly variance; roll of one sign in most years of one state | roll above 40% of monthly variance | descriptive |
| `holder_paid_after_the_sign` | returns | If the thesis is more than the identity, crude held after a backwardated month-end beats crude held after contango by about the slope | P7 looks, §4 | declared, **not released** | not run | predictive |
| `equity_bear_hits_while_paid` | failure:equity_bear | If scarcity ends in a demand collapse, the curve is still backwardated when a stock bear market starts and the front price falls more than a year of roll pays | same-month front change and roll inside `equity_bear`; the state at the first day of each bear spell | front fall larger than the roll | front price up on average inside bear markets | descriptive |
| `dollar_rally_hits_while_paid` | failure:dollar_rally | If a rising dollar lowers dollar oil, the front price falls in dollar rallies whatever the curve says | same-month front change and roll inside `dollar_rally`, by same-month sign | front price down in both states | front price up in dollar rallies | descriptive |
| `supply_shock_in_contango` | failure:supply_shock | If a supply shock can come while stocks are high, large price jumps also happen in contango months | months with the front price up 10% or more; their share in contango against the base share | share near the base share | no such month in contango | descriptive |
| `contango_as_a_forecast` | failure:contango_forecast | If contango forecasts a recovering price, the sign alone cannot separate cost from forecast | same-month front change by sign, by period; how the slope sits with the 12-month price change so far | steep contango after large price falls | slope unrelated to the past 12-month price change | descriptive |

The last two failure conditions have no regime in `regimes.py`. The card calls them not measurable; the
two checks describe what can be described and say that they do not decide.

## 3. Standard panels

- **P1 signal and input audit** — required. EIA contracts 1 to 4 (missing days, the negative settle of
  2020-04-20, days with fewer than four contracts), USO and the other energy funds (zero-volume days,
  first day), FRED series.
- **P4 events, regimes and change over time** — required. Slope only around 2008-09-15, 2014-11-27,
  2020-04-20 and 2022-02-24; share of contango by year, NBER recession, CPI level and direction, Fed
  easing and hiking, bill rate, dollar; CUSUM and breaks of the slope.
- **P8 redundancy** — required. Slope against the trailing 12-month oil return (trend), oil volatility,
  the dollar, SPY's 12-month return and inflation, all known on the same day.
- **P2 linear relation (beta ± NW SE)** — used, same month only: the USO lag on the roll part.
- **P3 tails** — used: worst stock months by same-month sign, for crude and USO.
- **P5 multi-asset rotation** — not used: one asset and one state, no cross-section.
- **P6 futures curve** — used: level, slope and curvature of contracts 1 to 4, spells, snapshots; the
  share of contango in heating oil, gasoline and natural gas. **No return of heating oil or gasoline is
  computed:** they are the untouched data of this card.

**Sources and windows.**

- EIA `nymex_energy_nearby`, daily settles, signed off WARN 2026-11-16, history only, ends 2024-04-05.
  Read from 1993-01-01: the years 1970 to 1992 are reserved (RES-001). Heating oil and gasoline have no
  second source.
- The card's sketch uses the slope over one year. EIA has four contracts, so C1 against C4 (three
  months) is the longest slope possible here. The CME chain, which has the year, is not used: nothing
  computed from it may be committed.
- No oil inventories and no physical spot price are in the lake. The front contract stands for the spot
  price; inventories are a named gap, not filled from another source.
- Funds: USO, USL, DBO, BNO, GSG, UNG, XLE, XOP and SPY, IEF, GLD total returns, `yfinance/bars/etf_us/1d`,
  each from its first day, to 2025-09-30.
- FRED: USREC, CPIAUCSL, DTB3, DFF, DTWEXBGS, DFII10, BAA and AAA, INDPRO.

**Definitions.** Slope of a day: $s_t = C1_t/C2_t - 1$; above zero is backwardation. It is one month of
slope. For C1 against C4 it is divided by three. A simple ratio is used because one settle is negative.
The rolled holder owns contract 2 and moves one contract out after contract 1 stops trading
(`futures/returns.py`, the repo's shared rule). Roll part = rolled return − front price change, same days.

**Choices the thesis takes for granted, compared here without returns:** C1/C2, C1/C4 or C2/C4; month-end
or another day; sign or sign after interest; USO or a longer-dated fund (USL).

## 4. P7 predictive looks (declared; none released)

- P7-1: does USO earn more over cash after a month-end in backwardation than after one in contango, horizon 21 sessions, time_series
- P7-2: does the front price move against the holder by the size of the slope after the month-end, horizon 21 sessions, time_series

Neither runs in this EDA. Crude 1985 to 2024 was read by the recorded replication, so both would be
second reads of a seen sample.

## 5. What would change the recommendation

- **Conditioner:** the sign lasts for months, the lag is the roll, and the state says something that the
  trend, the dollar and stocks do not already say.
- **Narrow:** the arithmetic holds for crude and USO and not for a broad fund, or the useful part is
  *which oil fund* to hold and not *whether* to hold oil.
- **Close:** the state is another name for the trailing price change, or the thesis has no content
  beyond the identity.
