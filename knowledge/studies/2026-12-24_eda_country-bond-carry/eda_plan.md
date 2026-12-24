# EDA plan — IDEA-098 Bonds of different countries against each other, no net duration

*Written 2026-12-24 (goal G288, exploration agent). Committed **before** any value is loaded (DX42, design §3a step 3): only the
first and last dates of the series were read so far. Anything added after the first data run goes into `eda.md` marked post hoc, never back
into this plan.*

## 0. What is read, what is not, and what was seen before

**The trade, narrowed.** The card ranks countries on carry and on 12-month trend. A sceptic's advice is taken: **carry alone** first. Trend and
value are not looked at here. Carry = 10-year yield minus 3-month rate. Long the steep countries, short the flat ones, every leg with the
same interest-rate risk (same duration in money), so the level of world rates drops out.

**Inputs (lake only, no download).**

| series | from | to | used for |
|---|---|---|---|
| `IRLTLT01xxM156N`, 10-year yield, monthly **average**, xx = AU CA CH DE FR GB JP SE | first month (1955-01 to 1989-01) | reference month 2025-08 | carry, returns |
| `IR3TIB01xxM156N`, 3-month interbank rate, monthly average, same eight | first month (1956-01 to 2002-04) | same | carry, own policy cycle |
| DGS10, DTB3 (daily, averaged by month here) | **1993-01** | same | the ninth country. US yields 1970-1992 are reserved (RES-001); 1955-1969 are not opened either |
| DGS7 | 1993-01 | same | how much roll-down a straight line overstates |
| `SPASTT01xxM661N`, share price index, monthly average, same eight | 1986-12 | same | stock months; equal mean of the eight, US stocks not needed |
| BAA10Y (Moody's spread, never a yield), DTWEXBGS, VIXCLS (inside `regimes.py`), CPIAUCSL, DFF | 1993-01, 2006, 1993, 1992, 1993 | same | states of the world. VIX only as a monthly state, never drawn |
| NBER dates | `knowledge/shared/eda/nber_cycles.yaml` | | US recessions |
| pysystemtrade bond futures US10 GILT CAD10 JGB BUND, last price of each week | all read from 1993-01; first prices US10 1993-01, GILT 1983-03, CAD10 1993-05, JGB 2001-12, BUND 2006-12 (order as listed) | **2010-05-31** (SL-001) | test of the approximation; weekly prices only |

- Two prints count as missing, a condition of the owner's sign-off: `IR3TIB01AUM156N` 1969-11 and `SPASTT01FRM661N` 1982-03.
- **First month with six countries: 1986-12** (AU, CA, DE, FR, GB, SE). US joins 1993-01, CH 1999-07, JP 2002-04 (nine). Everything about ranks starts at
  1986-12. Longer history is used only for single-country levels.
- The card's nine are US, DE, FR, **IT, ES**, GB, JP, CA, **KR**. The yields in the lake have AU, SE, CH in place of IT, ES, KR. So the euro
  crisis can be read only on France against Germany. That gap is named, not filled.
- No foreign CPI, no foreign policy rate, no foreign real yield in the lake: the 3-month rate stands for the central bank. Exchange rates are reserved
  to 2009 (RES-003): no currency result is computed.

**Comparability.** The US 3-month is a Treasury bill, the others are interbank rates, which pay more by the banks' credit premium. That makes the
US look steeper than it is, most of all in 2007-08. Read as it is, and once with 0.5 points taken off the US slope, to see whether ranks change.

**Monthly averages.** Daily yields averaged by month. (1) A change between two averages is smoother than a month-end change and correlated with the
next one by construction, so volatility is understated: the understatement is measured on DGS10. (2) A rank computed from the average of month *m* is known around the
15th of *m+1* (45-day lag). The month *m+1* is left out in full; what is earned is the change from the average of *m+1* to the average of
*m+2*. (3) A state cannot be read on other days of the month for the eight foreign countries; it is for the US.

**What was already read here, exactly.**

| who | countries, years | what was read |
|---|---|---|
| ledger row 77 (IDEA-104, P7-1) | CA AU FR SE, months with a positive 36-month stock-bond correlation, to 2021-12 | sign of the 12-month trend of each 10-year bond against its own next 3 months: 1,499 market-months, slope 0.00225, t 1.03, IC 0.036 |
| ledger row 78 (IDEA-104, P7-2) | the same four, months with a negative correlation, to 2021-12 | the same: 762 market-months, slope -0.00179, t -0.87, IC -0.059 |
| `2026-12-19_sandbox_bond-state` (G160) | DE, GB 1963-03 to 2021-11, JP 2005-06 to 2021-11 (and the US) | bond returns approximated from these yields; 36-month correlation; 12-month and 1-month trend votes; 60/40 books with and without them |
| `2026-12-19_eda_inflation-state-insurance` | DE, GB, JP description; CA, AU, FR, SE levels in the data check | yield bears, trend by state |
| `2026-12-19_sandbox_triple-barrier-insurance`, `2026-12-22_exploration_currency-carry` | DE GB JP; 3-month rates of AU CA CH DE GB JP 2010-2025 | bond sleeve; money-rate gaps for currencies |
| the Treasury explorations | US10 and other US futures 1993-2010, US yields 1993-2025 | US curve only |

In all of these each bond is judged against itself over time. **None compares countries with each other, none reads the slope as a rank.** So the
cross-country reading of carry is new, while the overall ups and downs of these bonds are known.

**The line that is not crossed.** No return after a month is computed, printed or drawn by the carry known at that month. Three things that come close are
left out on purpose: (1) no table of each country's average return, since next to its average slope it would show the answer; (2) in the stress months the
countries are listed alphabetically and never split by their slope; (3) countries' returns stop at 2021-12 wherever they are shown one by one; 2022-01 to
2025-08 (the holdout of any later test) appears only as slopes and ranks, common share, size of the remainder and same-month averages over
all pairs.

## 1. Economic chain

- **Who:** pension funds, insurers and banks whose debts are in their own currency hold their own government's bonds whatever a foreign curve pays.
  Governments and mortgage borrowers who want fixed long money pay the slope. Leveraged investors are the only ones who bridge markets.
- **Pressure:** each central bank sits at its own point of the cycle. One that has cut makes short money cheap while the long yield falls less: its curve is steep
  and its long bond is the one local money does not want at that price. Slopes differ between countries because short rates do.
- **Trace:** wide gaps between the steepest and the flattest curves, a ranking that lasts months (so it can be used) but turns over with the cycles (so it is
  a premium that moves and not one country's permanent feature).
- **Returns:** with the common move of world rates taken out, a remainder is left that is large enough to be worth a position at a leverage a private
  account can carry, that is not a stock position in disguise, and that costs less than the carry it collects.

**What a holder earns.** For a bond with 10-year yield $y$, 3-month rate $s$ and duration $D$, over one month,

$$r \approx \frac{y - s}{12} + \frac{D\,\rho}{12} - D\,\Delta y$$

where $\rho$ is the roll-down, the fall in yield as the bond ages one year on an unchanged curve. With two points only, a straight line gives
$\rho \le (y-s)/9.75$; real curves are flatter at the long end, so the US 7-to-10-year piece shows how much too large that is. A futures holder pays no money
up front, so the exchange rate touches only the gain or loss and the margin.

**The duration-neutral return.** Per unit of duration, in points of yield:

$$q_i = \frac{y_i - s_i}{12\,D_i} - \Delta y_i ,\qquad x_i = q_i - \frac{1}{N}\sum_j q_j$$

$D$ is the modified duration of a 10-year par bond at the previous month's yield. **Roll-down is left out of $q$**: it is proportional to the slope, so
it changes no rank, but leaving it out understates steep countries. Results in percent multiply $x$ by 8 years.

## 2. Implications

Ranks use 1986-12 to 2021-12 unless a row says otherwise; 2022-01 to 2025-08 is shown beside it for slopes only.

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `slopes_differ` | who | local money does not close the gaps between curves | mean slope of the steepest third minus the flattest third, each month | 1.5 to 2 points | median gap below 0.75 points | descriptive |
| `own_central_bank` | pressure | a country moves up the ranking because its own short rate fell | 12-month change of the slope relative to the mean of the countries, on the 12-month change of the relative 3-month rate and of the relative 10-year yield; share of the variance each explains | short rate two thirds or more | the short rate explains less than half | descriptive |
| `ranks_last_and_turn` | trace | a ranking lasts for months and still turns over | mean rank correlation of slopes 1, 3, 6, 12, 24, 36 months apart; share of rank variance that is each country's fixed average | 0.9 at 1 month, about 0.5 at 12 | below 0.8 at 1 month (too quick to use), or above 0.8 at 12 months, or fixed averages explain more than half (the ranks never change) | descriptive |
| `not_one_country` | trace | the steep end is not one or two countries | share of its own months each country is in the steepest and in the flattest third; longest stay | nobody above 60% | two or more countries spend over 70% of their months at the same end | descriptive |
| `not_2011_12` | trace | the gap is not a euro-crisis event | gap of `slopes_differ` by calendar period, 2011-12 beside the rest; France's rank in those years | 2011-12 ordinary | median gap outside 2011-12 below 0.75, or the 2011-12 gap more than twice the rest | descriptive |
| `remainder_is_big_enough` | returns | after duration is out enough is left for a position | share of the nine yields' variance in the common mean; volatility of a one-third against one-third book averaged over **every possible split** of the nine (exact count, no draw), corrected for monthly averaging; gross size for 10% a year | half is common; gross 6 to 8 times capital | gross size above 10 times capital | descriptive |
| `approximation_matches_futures` | returns | the return built from yields is the return of the futures | US, GB, CA from 1993-05 (JP, DE from their start) to 2010-05: mean of the week-end prices inside each month against $q$ from the monthly average yields; for the US also $q$ from DGS10 on **the same week-ends**; each alone, then the difference between two countries | correlation 0.95 alone, 0.85 for differences | correlation of the differences below 0.7, or size off by more than 30% | descriptive |
| `slope_is_futures_carry` | returns | the slope says what the futures curve says | gap between the two listed contracts, annualised, against the slope, same months to 2010-05 | correlation above 0.8 | below 0.6 in two or more of the countries with 5 years of data | descriptive |
| `carry_above_cost` | returns | carry collected at 10% volatility is well above what trading costs | gap of `slopes_differ` at that size; places that change hands each month; one price step per round trip in each contract, plus four rolls a year | cost a tenth to a fifth of the carry | cost above half of the carry | descriptive |
| `not_stocks_in_disguise` | returns | the remainder does not lose when stocks lose | same month: $x$ of each country on the mean share index; mean $x$ in the worst tenth of stock months, and in the months when Treasuries and stocks both fell | small, mixed signs | the average absolute stock beta explains more than a quarter of the variance in most countries | descriptive |
| `p7_carry_rank` | returns | steep countries earn more than flat ones, duration out | P7-1 of section 4, not run | positive | section 4 | predictive |
| `rate_shock_splits` | failure:rates_rising | a world rate shock moves the countries apart, so losses can be large when it comes | tenth of months with the largest rise of the mean 10-year yield (and months in `rates_rising`): spread of $x$ across countries against other months; beta of each country on the mean move | wider by a third | not wider | descriptive |
| `dollar_rally_hits_foreign` | failure:dollar_rally | in dollar rallies foreign bonds fall against Treasuries together | months in `dollar_rally`, 2006 on, same month: mean $x$ of the eight foreign bonds minus the US | negative | not below other months | descriptive |
| `vol_spike_synchronises` | failure:vol_spike | in volatility spikes the bond markets move as one | mean correlation of yield changes across pairs, months in `vol_spike` against others (1993 on) | higher | not higher | descriptive |
| `euro_split_uncovered` | failure:euro default risk, no proxy | taking duration out does not cover default risk inside the euro | France against Germany: yield gap 2010-2013, and France's return against Germany's, month by month, against its own size in other years | a loss of 2 usual months or more in 2011 | the worst three months of 2011-12 no larger than those of other years | descriptive |

**How the recommendation is read (fixed here).** On economic sense and on what the rows show, never on a pass chance.
- `proceed`: who, pressure and trace rows hold, the size row and the cost row are not refuted, and the approximation holds.
- `narrow`: the chain holds but one of this card's choices fails: the set of countries, the rank of raw slopes (where a fixed country average does the work, the slope
  against the country's own history is the narrower question), or the approximation for some countries.
- `conditioner`: the ranking says something useful about when to hold which country's duration in another book while the neutral book is too small to trade.
- `close`: ranks never change and one or two countries make the gap, or the size needed is above 10 times capital, or cost takes most of the carry, and no choice of
  countries repairs it.

## 3. Standard panels

- **P1 signal and input audit** — required: coverage, gaps, outliers, repeated prints; the slope's distribution per country; US slope from averages against
  month-end days.
- **P4 events, regimes and change over time** — required: slopes and gap at dated events (1992-09 ERM, 1994 rate shock, 1998, 2008, 2011-12, 2013 taper, 2015 Bund
  sell-off, 2020-03, 2022); gap and size of the remainder by regime, same month; by period; breaks.
- **P5 multi-asset rotation** — required for a cross-section: rank persistence, who leads and for how long, common factors and their stability.
- **P8 redundancy** — required: carry rank against the level of the short rate, against the level of the 10-year, against the 12-month yield change
  (states only, no return); the remainder against the world bond move, stocks and the credit spread.
- **P2 linear relation (beta ± NW SE)** — used: stocks, common move, approximation.
- **P3 tails** — used: worst tenth of stock months and of rate months.
- **P6 futures curve** — the card is a futures card, but signed-off foreign contracts end in 2010-05 and start as late as 2006. Used only in `slope_is_futures_carry`.

**Wider than the card (description only).** One worked example per country at one dated month; distribution of monthly returns of an equal-duration holding of
**all** countries against a normal curve; the same holding by decade, above cash, at 10% volatility, with largest fall and stock-crash months (all countries together, always held:
an asset and not the rule); how steepness goes with the own rate cycle, US inflation, NBER recessions, credit spread; inverted curves country by country. No growth curve is
drawn.

## 4. P7 predictive looks (counted; at most 3)

Declared, **not run in this EDA**. One look; the data are monthly, so one row is one month.

- P7-1: does a country's carry rank (10-year minus 3-month, known one full month earlier) relate to its duration-neutral return in the next month, horizon 1 sessions, cross_sectional

**How it is made.** Every month from the first with six countries (carry of 1986-12) to 2021-12. Score: rank of $y_i - s_i$ from the averages of month *m*, stored on row *m+1*.
Return: $x_i$ of row *m+2*, that is the change from the average of *m+1* to that of *m+2* plus $(y_i-s_i)$ of *m+1* over $12 D_i$, minus the mean over the countries present, without
roll-down. Statistic: mean of the monthly rank correlations with Newey-West errors. Missing prints stay missing. Beside it, never instead of it: the same number
without each country in turn, without 2011-12, by decade, and the split into the carry collected and the yield change that followed.

**What would refute the idea.** Any one of: the statistic is zero or negative; leaving out one country or 2011-12 takes it to zero; the yield change gives back all of the carry
collected; or the ranks never change, so that the result is one standing position whatever its sign.

### 4a. Change of 2026-12-24 (lead), after the exploration, before any later return was seen

**Why.** The plan above declared nine countries. The exploration showed that the ten-year yields of Switzerland and Japan are readings of one day at the end of the
month, while the other seven are averages of the whole month (own one-month lag of the changes, 2008-2021: CH -0.03, JP 0.00, the seven 0.26 to 0.38). The nine cannot be ranked
against each other on that basis, and Japan's yield does not track its future (0.68). The lead narrows the look to the seven with one definition. This change was made after
seeing the inputs, the slopes, the ranks and same-month moves, and before anybody computed a return that comes after a slope. Section 4 stays as written; where the two
differ, this section holds.

#### P7 as released (one look, once)

- P7-1: among AU CA DE FR GB SE US, does a country's carry rank (10-year minus 3-month, known one full month earlier) relate to its duration-neutral return in the next month, horizon 1 sessions, cross_sectional

**Countries.** AU, CA, DE, FR, GB, SE, US: the seven whose ten-year yield is an average of the month. US yields are read from 1993-01 only (1970-1992 are reserved, the earlier years are not opened).

**Months.** Every month from the first with at least six of the seven, which is **the carry of 1986-12** (AU, CA, DE, FR, GB, SE), so the first return is that of 1987-02. The US carry of 1993-01 is its
first, with the return of 1993-03. The last return is that of 2021-12, on the carry of 2021-10. Expected: 419 months. A month with fewer than six countries is not used.

**Score, return, gap, statistic: exactly section 4.** Score: rank of $y_i-s_i$ of month *m*, stored on row *m+1*. Return: $q_i$ of row *m+2*, that is $(y_i-s_i)$ of *m+1* over $12D_i$ minus the change of the
yield from the average of *m+1* to that of *m+2*, minus the mean over the countries present, without roll-down. Month *m+1* is the gap. Statistic: the mean of the monthly
rank correlations, Newey-West errors. Sections 3 and 4 name no lag, so the rule of the ledger holds: horizon over the gap between scored months, which is **one month**. The p-value is one-sided.

**Reported with it, never instead of it.** For each line: the same statistic, its t, the number of months, and the money line below as a mean per year.

1. **Without the US, first of all**; then without each of the other six in turn. Where a country is left out, five are enough before 1993.
2. Without the returns of 2011-01 to 2012-12.
3. By decade of the return: 1987-1989, 1990-1999, 2000-2009, 2010-2019, 2020-2021.
4. The months split three ways by the score of month *m*: the US present and not the steepest; the US the steepest; before the US enters.
5. The split of the return into the **carry collected**, $(y_i-s_i)/12D_i$, and the **yield change that followed**, $-\Delta y_i$: each part of the money line, and the rank correlation of the score with the yield change alone.

**One line in money.** The steepest two minus the flattest two by the score, half and half on each side, equal duration: points of yield, which is percent of capital per year of duration on each side, before costs, at original size (no
scaling to a volatility). Its mean a year, volatility a year, Sharpe, largest fall of the running sum, mean in the worst tenth of stock months (same month, mean of the eight share indices), and its five worst months with the country that
caused each: the one whose position lost most against the mean of the countries present. The same mean, volatility and Sharpe without the US. Monthly averages make the volatility too small by about a sixth and the Sharpe too high by as much (section 0; measured 1.18 on US yields).

The monthly series of the statistic and of the money line are saved, for a chart by year.

**Refutation. Any one is enough to close.**

- R1 the statistic is zero or negative;
- R2 it is zero or negative without the US;
- R3 leaving out any other single country, or 2011-12, takes it to zero or below;
- R4 the yield change gives back all of the carry collected: the mean of the money line is zero or below.

A positive statistic with t below 1.65 supports nothing and closes too, unless the exploration already gives a different, named reason to keep the card. (Section 4's last condition, ranks that never change, was
read in the exploration: they do change, 0.63 after twelve months; the standing position it feared is what R2 tests.)

**Not looked at.** No trend, no value, no other maturity, no other horizon, no other gap, no other weights, no scaling, no slope against a country's own history, no Switzerland, no Japan, nothing after 2021-12, no second version. The
code is tested on made-up numbers only. Once a result is on the screen it is not run again with other settings.
