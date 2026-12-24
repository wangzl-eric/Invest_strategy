# EDA plan — IDEA-116 hold foreign instead of US shares after a dollar fall (G297)

*Written 2026-12-24 by a workflow agent for the research lead. Commit and push this file **before** any data run (DX42).
Nothing in it changes later except the release lines of section 9; what is added after a run goes into `eda.md`, marked post hoc.*
*No return was computed, printed or plotted to write it. The code was run on made-up numbers only.*

## 0. Why this is done, and what was known before

- **The lead advised against it; the owner asked for it to be done once** (24 December 2026: "做一次"). The lead's reason was
  that nobody could say who pays in the countries and years that can still be read. That is still so (section 2). The owner
  knows it and wants the answer.
- **Where the idea comes from.** IDEA-051 (screened FAIL: rank correlation -0.038, t -0.64) held foreign funds after a dollar
  fall and cash otherwise. This rule never leaves the stock market: it chooses foreign or US shares. It is a new idea. It was
  thought of because IDEA-051's saved book was one of 20 and later one of 45 old books looked at again, so it is a picked one.
- **Where each choice comes from.** The 13 weeks come from IDEA-051, whose spec was fixed before its run; the idea came back only
  because that book looked good on 2006 to 2025. The ten days come from the release calendar, the five countries from the short
  rates that exist without gaps since 1978-12, the 2.4 points from the weight of shares in the base book. The months 1985-03 to
  1987-12 are named because the dollar's long fall then is common knowledge; taking them out can only make a yes harder.
- **Known about the price rule.** On 11 country funds in the seen years, in dollars, the dollar's fall and the funds' lead over SPY in
  the same months agreed in direction 69% of the time (correlation 0.59). So the second condition of look 1 compares two rules that are often the same.
- **Seen already: the years of look 1.** 2006 to 2021 were read by IDEA-051 and by several studies of country funds. Look 1
  can stop the work. It cannot support the idea.
- **Seen in part: 1993-01 to 1996-03.** IDEA-093 read dollar index futures from 1993. That is 39 of the 207 months of look 2.
- **Known from books, not from our data.** The dollar rose from 1980 to early 1985 and fell to the end of 1987. The page on who
  pays holds published facts on German shares in 1986. None of this changed the rule, the countries or the dates.

## 1. The rule, fixed (nothing was searched)

| Choice | Fixed as |
|---|---|
| Dollar index | Look 1: `DTWEXBGS`. Look 2: `TWEX`, the Fed's ten-currency index, weekly, Wednesday |
| When | Last New York trading day of each month $t$ |
| What is read | The last Wednesday at least 10 days old, against the value 91 days (13 weeks) before it. No value on such a day: the nearest one up to 6 days before. Still none: **no switch**, the position stays |
| Released? | The value read must have been released by day $t$ (`quant_data.pit`: H.10 on the next Monday, usable the day after); otherwise the code stops. Point 4 below says what this rule cannot show |
| Switch $S_t$ | 1 if the index fell, 0 if it rose or did not move |
| Position in month $t+1$ | $S_t=1$: five countries, one fifth each, reset monthly. $S_t=0$: US shares. Always fully in shares |
| The five | Australia, Canada, Germany, France, Britain. Look 1: EWA, EWC, EWG, EWQ, EWU against SPY, dollar total returns. Look 2: Ken French's country file, local money, with dividends, all firms with book-to-market data |
| Short rates (look 2) | `IR3TIB01AUM156N`, `CAM`, `DEM`, `FRM`, `GBM` of the same name; the value of month $t$ is deducted from the return of $t+1$, divided by 12 |
| US (look 2) | Ken French `Mkt-RF`; bills `RF` |

$$D_{t+1}=a+bS_t+cU_{t+1}+e_{t+1}\qquad(1)$$

$$D_{t+1}=a+bS_t+cU_{t+1}+d_1M^{3}_t+d_2M^{12}_t+d_3U_t+d_4C_t+e_{t+1}\qquad(2)$$

- $D$: foreign minus US. Look 1: mean of the five funds minus SPY. Look 2: mean of (local return minus own short rate) minus `Mkt-RF`.
- $U$: US shares minus bills in the same month. $M^{3}$: sum of $D$ over the last 3 months.
- $M^{12}$: sum of $D$ over the last 12 months without the latest one (11 terms).
- $C$: mean short rate of the five minus US bills, yearly, both of month $t$. All controls are numbers, not yes or no.
- **Errors:** Newey-West with 6 and with 19 lags; the **smaller t** counts.
- **Gain a year:** $G = 12w(1-w)b$, $w$ the share of months abroad, $b$ from (1). It is measured against a fixed mix with the same
  average foreign share and already has the same month's US market taken out. No other gain is computed.
- **Cost:** what the switches and the monthly reset would cost today: measured one-way cost of each fund (table of
  2026-12-07, floor 2 basis points, orders at the design capital). The first purchase is free; the fixed mix gets no credit for its own costs.

**Three points the memo left open, settled here before any number:**

1. Look 1 can only start with the return of **2006-05**, not 2006-04. `DTWEXBGS` starts on 2006-01-02, and the switch of March
   2006 needs a value of December 2005. It has **188** months, to 2021-12.
2. Equation (2) has **195** months, 1980-01 to 1996-03, not 207. $M^{12}$ needs eleven months of $D$, and $D$ cannot be formed before
   1979-01 (the short rates start in 1978-12, and the US return is released to this study from 1979-01). Condition 4 compares with $b$ of equation
   (1) on all 207 months, as the memo says; $b$ of (1) on the 195 months is printed beside it.
3. "Better than the simple rule" means a larger $G$ after costs on the same months, both computed the same way.

**Two points about dates, added by the second reader on 2026-12-24, before any number:**

4. **Was the dollar value really known?** *Look 1:* only from February 2019. `DTWEXBGS` was first published then; its values of 2006 to 2018
   were computed later, with trade weights that nobody had at the time. A trader of 2010 had an older broad index (goods only), which is close but not the
   same. The ten days cover the weekly delay, not this. It is one more reason why look 1 can stop the work and never support it.
   *Look 2:* the weights of the ten-currency index were published in August 1978 and never changed, so no later knowledge is in it. In the 1980s the
   weekly release also came out on Tuesdays, Wednesdays and Fridays. The value used is 12 to 16 days old at the trade: even
   if it came out only on the Friday of the following week, it was public at least two days before. Not proven: that this index stood in every weekly release from 1978 on. The ten exchange rates
   were public every day, so the direction could be worked out.
5. `TWEX` may be the value of the Wednesday or the average of the week that ends on it. Both were complete that Wednesday. The file's own description is read before look 2.

**Look 1 and look 2 are not the same measurement.** The rule, the five countries, the 13 weeks, the ten days, $G$ and the costs are the same. These things differ:

| | Look 1 | Look 2 | What it can do |
|---|---|---|---|
| Money | Dollars, currency not hedged | Local money above own short rate, close to hedged | **The largest difference.** Look 1 holds the currency move of the next month as well. If a dollar fall goes on, look 1 gains with no effect in shares; if it turns, look 1 can stop the work although the share effect is there |
| Dollar index | Broad: about 26 currencies, emerging markets included, weights that change every year | Ten rich currencies, weights of 1972 to 1976 | Other months get the switch; emerging currencies fall hardest in crises |
| Index value | One day | Perhaps a week's average | Differs only when the 13-week change is near zero |
| Holding | Funds: fees, New York close, limits on the largest shares | Paper portfolios at local closes, before New York closes | Look 2 is too good by fees and taxes. A US move on the last afternoon reaches the five a month late; $U_t$ in (2) takes out part of it |
| US side | SPY; large firms | The whole US market | Small |
| Short rates | None needed | Interbank abroad, Treasury bills in the US | Interbank rates hold bank risk, bills do not: $D$ is a little too low when banks are under stress |
| What is asked | $G$ after costs, against the price rule | Four conditions | Look 1 needs no t value and can go on by luck |
| Years | Rates near zero, US shares ahead most of the time | High rates, one long rise and one long fall of the dollar | A result of one does not carry over to the other |

So "go on" is not a first half of a yes, and "stop" says that the rule did not pay on funds in dollars, not that the share effect is absent.

## 2. Economic chain

- **Who:** nobody steady was found. The best of four stories: US and other foreign funds buy after foreign shares gave them a
  good dollar return, and some central banks ease to slow the rise of their currency. One episode is documented: Germany,
  1985 to early 1986.
- **Pressure:** this money arrives over months, because funds decide slowly and rates move in steps.
- **Trace:** purchases by foreigners and lower short rates abroad in the months after a dollar fall.
- **Returns:** the five beat the US in the next month, in local money and above their own short rates.

**Expected before any look:** a small number of uncertain sign. Two stories push it up, one (exporters lose when their money
rises) pushes it down. The rule bets on plus. It is never turned round.

## 3. Implications (signs fixed before any look)

$b$ is the coefficient of the switch.

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `foreign_buyers` | who | Foreign funds are net buyers of the five markets after a dollar fall | Not tested: no flows by country in the lake | + | purchases do not rise | descriptive |
| `money_eases` | pressure | Short rates of the five fall against the US rate after a dollar fall | Not computed: outside the outputs allowed in the reserved years | gap narrows | gap unchanged or wider | descriptive |
| `buying_lasts` | trace | The buying lasts for months | Not tested: no flows; known only for 1994 to 1998 from papers | + | it stops in the same month | descriptive |
| `history_complete` | trace | The files hold every month the rule needs | Count of missing months and of months without a fresh switch, 1979-01 to 1996-03 | 0 | any month missing | descriptive |
| `index_matches_monthly` | trace | `TWEX` is the weekly form of the Fed's ten-currency index | Monthly mean of `TWEX` against `TWEXMTHY`, 1978-09 to 1996-03 | within 1% every month | 1% or more in any month | descriptive |
| `direction_counts` | trace | The switch takes both sides often enough to compare them | Share of months after a fall, number of switches, spells; both windows | between 0.1 and 0.9 | outside; said on the page, stops nothing | descriptive |
| `seen_years` | returns | The rule beats a fixed mix after costs and beats the three-month price rule | P7-1, look 1 | + | zero or below, or not better than the price rule | predictive |
| `early_years` | returns | The five beat the US next month, local money, above own short rates | P7-2, look 2 | $b$ + | one of the four conditions fails | predictive |
| `fast_dollar_rise` | failure:dollar_rally | A fast dollar rise helps foreign exporters while the rule holds US shares | Months with the proxy on, and the side held; 2006 to 2021, no return | loses then | the state never came | descriptive |
| `bear_market` | failure:equity_bear | A bear market moves all shares together and leaves nothing to choose | Same count | no gain then | the state never came | descriptive |
| `no_room_to_ease` | failure:zero_rates | Rates near zero leave no room for easier money | Same count | no gain then | the state never came | descriptive |
| `exporters_profits` | failure:exporters_profits | Exporters' profits suffer more than the buying helps | Not measurable: no profit forecasts by country; only the sign of $b$ | $b$ − | $b$ clearly above zero in look 2 | descriptive |
| `funds_take_gains` | failure:funds_take_gains | Foreign funds cash in their currency gains and sell | Not measurable: no flows by country | − | flows show no such sales | descriptive |
| `money_does_not_follow` | failure:money_does_not_follow | A country's money does not follow the dollar index (Canada, Australia in 1985 and 1986) | Not computed: outside the outputs allowed | − | its short rate falls after every fall of the index | descriptive |
| `own_price_trend` | failure:own_price_trend | It is the markets' own price trend under another name | Condition 4 of look 2 and the price rule of look 1 | $b$ shrinks by more than half | at least half of $b$ is left, and look 1 beats the price rule | descriptive |

The checks open the reserved years only after look 1 has said go on.

## 4. P7 predictive looks (counted; two at most)

- P7-1: After a 13-week fall of the broad dollar, do EWA, EWC, EWG, EWQ and EWU beat SPY over the next month, 2006-05 to 2021-12, after costs and by more than a three-month price rule does, horizon 21 sessions, time_series
- P7-2: After a 13-week fall of the Fed's ten-currency dollar index, do shares of five rich countries in local money above their own short rate beat US shares above bills over the next month, 1979-01 to 1996-03, horizon 21 sessions, time_series

**Look 1 is a veto, not evidence.** It says **go on** only if both hold:

1. $G$ after costs is above zero;
2. it is larger than $G$ after costs of the simple rule, where $S_t$ is replaced by "did the five funds beat SPY over the last 3
   months" (sum of $D$ above zero).

If either fails, the work ends there: look 2 is not opened, no file is downloaded, and the reserved years stay unread.

**What the t line means.** 1.65 is the one-sided 5% line of a single test; a rule without any effect passes it about once in twenty. It
is not raised for the 16 tries of section 6, because the earlier ones read other years. Conditions 2 to 4 are computed from the same months, so they are not
three more proofs.

**Look 2 is the one that counts.** It says **yes** only if all four hold:

1. $b$ of (1) is above zero and the smaller t is at least 1.65.
2. $G$ minus today's costs is at least **2.4 points a year**. At 10% volatility shares are about 21% of the base book, so 2.4 points
   are 0.5 point for the book; the lead accepted this line on 24 December 2026.
3. With any 24 calendar months in a row taken out, and with 1985-03 to 1987-12 alone taken out, $b$ stays above zero and keeps at
   least half its size.
4. $b$ of (2) is above zero and at least half of $b$ of (1).

Anything else is **no**.

**Order.** Look 1 → the two checks `history_complete` and `index_matches_monthly` → look 2. `run_looks.py` keeps this order. Look 2 also
needs the owner's yes for three free downloads (the country file, `TWEX`, `TWEXMTHY`) and their sign-off of the verification report.

**In the ledger** both looks stand in the family `macro_regime`, with the smaller t, a one-sided p, and $b$ in the column for the rank
correlation, because no rank correlation is declared.

## 5. What is printed, and what never is

**Printed and saved, look 1:** first and last month; for the rule and for the price rule: $b$, the slope of $U$, both t values, months, share of months abroad,
switches, spells, $G$, cost, $G$ after costs; the two conditions.

**Printed and saved, look 2:** first and last month, the slopes of (1) and (2), the t values of $b$ and the one-sided p, $b$ of (1) on the 195 months, months, share of months abroad, switches, spells, $G$, cost, $G$ after
costs, the smallest $b$ with 24 months taken out (without saying which), $b$ without 1985-03 to 1987-12, the four conditions.

**Never printed, saved or drawn, look 2:** the mean return of US shares or any trend in them; the constant $a$; the return of any one country; any single
currency; the return or the level of the dollar; a list of months; a curve; the difference $D$ by year or by state. A second
version, another length, another country list or another window is not run.

## 6. How many tries

At least **16** if it goes to the end: 12 versions declared by IDEA-051, its corrected re-read (1), look 1 (1), look 2 (1), and the one screen on
funds that would follow a yes (1). Any later spec reports them, and says that the idea was picked out of 20 and later 45 saved books.

## 7. What the answer means

- **Look 1 says stop:** on five funds, 2006 to 2021, the rule was not worth its costs or was no better than following prices. It says nothing about
  emerging markets, and nothing about 1979 to 1996.
- **Look 2 says yes:** in five rich countries, 1979 to 1996, shares did better after a dollar fall. **It does not say who pays**, and it cannot
  tell late fund buying from easier money. It allows one screen on real funds, then one final run on data after 2025-09-30.
- **Can the common stock market make a yes?** Not by a plain rise or fall: $U$ of the same month is in both equations. But both give $U$ one slope for all months. If the five follow the US
  less closely after a dollar fall, that shows up in $b$: a slope that differs by 0.4 and a US gain of 0.5% a month above bills give $12 \times 0.25 \times 0.4 \times 0.5\% = 0.6$ point a year. That is a quarter of the line: not enough
  alone, enough to tip a close case. A yes says so, and the later screen on funds must control for it.
- **Look 2 says no:** it holds for rich countries only, **not for emerging markets**. It does not prove that the rule has no value: a gain of one point a year would
  most likely not be seen in 207 months.
- **A clear minus** fits the exporters' story. The rule is not turned round and used the other way.
- **A gain only in 1985 to 1987** is the German story of those years and not a rule; condition 3 turns it into a no.
- A fund holder pays fees that the country file does not hold (about 0.4 point a year more for the five funds than for SPY, from memory, not
  checked). The line of 2.4 points does not include them; a yes would say so.

## 8. Standard panels

- **P1 signal and input audit** — used: `history_complete`, `index_matches_monthly`.
- **P4 events, regimes and change over time** — used only as counts of states; no return by state.
- **P8 redundancy** — used inside the looks: the price rule of look 1 and equation (2).
- **P2 linear relation** — used: the two equations are the test.
- **P3 tails** — not used: it would show returns by state, which section 5 forbids.
- **P5 multi-asset rotation** — not used: one switch between two blocks, nothing is ranked.
- **P6 futures curve** — not used: no futures.

## 9. Releases (written by the research lead only)

A look runs only when this section holds a line of this form, and the named commit is on the remote:
`RELEASE <look>: lead, <date>, plan commit <commit>`. One line opens one look, once.

RELEASE P7-1: lead, 2026-12-24, plan commit c95eb1b7
