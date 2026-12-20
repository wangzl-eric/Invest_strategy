# G160 plan: a state rule for the duration insurance's one-month vote (IDEA-103)

Written 2026-12-19 by researcher session rf-team-g160-bond-state, **before any data run**. It is committed and
pushed first; every number comes after the push. Train sandbox (DX136): data to 2021-12-31, every run is logged in
`sandbox_log.jsonl`, nothing is counted as a trial. Nothing after 2025-09-30 is read, and nothing after 2021-12-31.

## 0. Where the hypothesis comes from (disclosed)

The hypothesis comes **from G164's data**, not from a fresh look. G164 (PR #339, M-110/M-111) decided G157's bond
overlay every day. Against plain 60/40, the score $S = \tfrac12\operatorname{sign}(R^{12m}) + \tfrac12\operatorname{sign}(R^{1m})$
cut the 1968–74 drawdown (−41.1% → −37.0%). It deepened the 2000-03..2009-03 one (−33.6% → −37.3%) and lost more in
2008 (−22.3% vs −18.6%). Dropping the one-month vote (G164 variant `D_12`) fixed 2008. The reading: the one-month
vote sells bonds in short sell-offs. That helps when stocks and bonds fall together (inflation). It hurts when bonds
are hedging stocks (a flight to safety).

So this sandbox **cannot confirm the rule**. On US 1963–2021 the rule is close to "G164 `D` in the inflation years,
`D_12` after", and G164 already showed that split looks good. There are three things that do not come from G164:
(a) the state indicator and its cut are fixed here from the literature, before any data; (b) the independent check
on Germany, the UK and Japan (§5); (c) the single 2022+ run later.

## 1. Literature: what sets the state, with sign and timing

| Paper | What it shows | Sign for our state | Timing |
|---|---|---|---|
| Campbell, Sunderam & Viceira (2017, *Critical Finance Review*) "Inflation Bets or Deflation Hedges?" | The bond's stock beta swings with the covariance of inflation and the real economy. It was positive in the inflation era and turned negative around 2000. | positive stock–bond covariance → bonds are an inflation bet, not a hedge | the state is persistent (modelled as a slow-moving process) |
| Campbell, Pflueger & Viceira (2020, *JPE*) "Macroeconomic Dynamics and Monetary Policy Regimes" | The sign of the stock–bond correlation changes with monetary-policy regimes and supply shocks. It was positive 1977–2000ish and negative after. | same | regime-level, years long |
| Ilmanen (2003, *Journal of Fixed Income*) "Stock-Bond Correlations" | The correlation is higher when inflation is high and lower when equity volatility is high (flight to quality), and it moves in long regimes. | positive correlation ↔ inflation-driven | slow; equity-stress days pull it down |
| Baele, Bekaert & Inghelbrecht (2010, *RFS*) "Determinants of Stock and Bond Return Comovements" | Macro fundamentals explain little of the daily comovement; liquidity and flight-to-safety factors matter more. | warns against a macro-variable gate | — |
| Baele, Bekaert, Inghelbrecht & Wei (2020, *RFS*) "Flights to Safety" | Flight-to-safety (FTS) days: bonds up, stocks down, high equity vol. They are under 2% of days, with a 2.7% average bond-minus-stock gap and fund flows into Treasuries. The 2014 working paper adds that the VIX rises and the yen, the Swiss franc and the US dollar gain. | FTS days push the trailing correlation negative → our "hedge" state | same-day; they mark the state, not a forecast |
| Ranaldo & Söderlind (2010, *Review of Finance*) "Safe Haven Currencies" | CHF and JPY (EUR less) gain on the dollar when US stocks fall, Treasuries rally and FX vol rises (data from 1993). | yen up ↔ flight to safety | same-day |
| Brixton, Brooks, Hecht, Ilmanen, Maloney & McQuinn (2023, *JPM*) "A Changing Stock-Bond Correlation" | Long-run correlation is set by inflation uncertainty relative to growth uncertainty, not by the inflation level. About 70% of long-run variation is explained, with similar results abroad; short-run swings are not explained. | positive when inflation uncertainty dominates | long-run only |
| Molenaar, Sénéchal, Swinkels & Wang (2024, *FAJ*) "Empirical Evidence on the Stock-Bond Correlation" | Data from 1875. Inflation, real rates and creditworthiness explain the correlation, which shifts abruptly after long stable periods. Since the 1960s, positive correlation goes with high inflation; low inflation with loose policy gives negative. | same; no numeric inflation threshold given | regimes last years; switches are abrupt |
| Pagan & Sossounov (2003, *J. Applied Econometrics*); Bry & Boschan (1971) | Dating of bull and bear markets: turning points, a minimum phase length and a minimum amplitude. | — | G157's bear dating (zigzag 0.75 pp, ≥ 9 months, ≥ 1.25 pp) follows this design; kept as is |

**The owner's candidates (12-17, voice)**, checked against the same bar (a paper for the sign and the timing):

| Indicator | Paper | Verdict |
|---|---|---|
| USDJPY | Ranaldo & Söderlind 2010; Baele et al. 2014 WP | sign supported (yen up in a flight to safety), but **same-day**, and the yen was pegged at 360 until 1971, so it cannot cover the 1968–74 test. **Not in the rule.** |
| Japanese government bond yields (yen funding) | carry-trade crash risk (Brunnermeier, Nagel & Pedersen 2008): Japanese rates set the yen funding cost, not the USDJPY level | no paper gives a sign or timing for **US** stock–bond state from JGB yields. **Not in the rule.** Japan's own 10-year yield is used in §5 as an independent market. The Aug 2024 carry unwind is after the exploratory cutoff and is not read. |
| Gold | Baur & Lucey (2010, *Financial Review*); Baur & McDermott (2010, *JBF*): a short-lived safe haven in equity crashes; Erb & Harvey (2013): weak inflation hedge at practical horizons | gold rises in **both** states (inflation and flight to safety), so its sign does not separate them; the official price was fixed until 1968/71. **Not in the rule.** |
| Oil | Kilian (2009, *AER*); Kilian & Park (2009, *IER*): supply-driven oil rises hurt stocks, demand-driven rises do not | the sign of a raw oil move is ambiguous without the supply/demand split. **Not in the rule** (the split is a possible later card). |
| Money fleeing into Treasuries | Baele et al. 2020 (FTS) | sign supported; FTS days are exactly what makes the trailing stock–bond correlation negative. **Enters through the correlation**, not as a separate same-day trigger. |
| CPI inflation level | Ilmanen 2003; Molenaar et al. 2024 (high inflation ↔ positive correlation); Brixton et al. 2023 (uncertainty matters more than level) | sign supported, but **no paper gives a cut**. **Neighbour only** (§4), at 3% and 4% a year, both named here before any data. |

**Choice.** The state is read from the trailing stock–bond correlation itself. It is the quantity every paper above
explains. Its sign has a natural cut at zero, so no parameter is fitted. Its persistence (CSV 2017, CPV 2020,
Molenaar et al. 2024) is the timing support: a regime measured over the past year is likely to be the regime next
month. The known weakness is that it lags at a switch (Molenaar et al.: switches are abrupt).

## 2. The rule (frozen)

On each US market date $t$ that both markets are open:

$$\rho_t = \operatorname{corr}\big(r^{eq}_{t-251..t},\ r^{bd}_{t-251..t}\big)$$

- $r^{eq}$: Ken French daily Mkt-RF
- $r^{bd}$: G157's 10-year FRED sleeve excess return, on its market date, i.e. G164's `market_frame`, bond-open days
  only, 252 such days

$$I_t = \mathbb 1[\rho_t > 0] \qquad\text{(1 = inflation state: stocks and bonds move together)}$$

$$S_t = \begin{cases} \tfrac12\operatorname{sign}(R^{252}_t) + \tfrac12\operatorname{sign}(R^{21}_t) & I_t = 1 \\ \operatorname{sign}(R^{252}_t) & I_t = 0\end{cases}$$

- $R^{n}_t$: the sleeve's excess return over the last $n$ FRED availability dates, as in G164's `score_returns`.
- $\rho_t$ uses the bond return of market date $t$, which FRED publishes on $t+1$. So $\rho_t$ is put on availability
  date $t+1$, like the score. Then G164's `held()` applies both from the next trading day after availability.
  Nothing is used before it is published.
- **A** holds the sleeve (40% of the 60/40) when $S_t > 0$, else cash. **B** holds $S_t$ times the sleeve (short at
  0.50% a year).
- Costs: G164 `net`, 2 bp of notional per unit of position changed. 60/40 resets each month, as G157/G164 do.
- Daily decisions, no filter. The baseline is G164 daily A (`D_A`, M-110) and B (`D_B`, M-111).

## 3. The test (fixed now)

Drawdown is measured **inside** each fixed calendar window: equal start at the window's first day, deepest
peak-to-trough fall within it. Net costs.

| # | Check | Pass if |
|---|---|---|
| T1 | 1968-01-01 .. 1974-12-31 (inflation sell-off, stocks and bonds fell together) | rule A drawdown shallower than plain 60/40 |
| T2 | 2000-01-01 .. 2009-12-31 (two equity bears with bonds hedging) | rule A drawdown shallower than plain 60/40 |
| T3 | 2008 calendar year | rule A return ≥ plain 60/40 return (and 2008-09..2009-03 drawdown no worse) |

The verdict is on **A**, the main rule; B is reported beside it. A pass means "consistent with the hypothesis in the
train sandbox". It does not mean evidence, because of §0. Reported for every book, beside plain, G164 daily A/B and
G164 `D_12`:

- Calmar and max drawdown, 1963–2021 and 1982–2021
- Sharpe
- the return gap vs plain, with a Newey-West t
- share of days in state 1 and the dates the state switches
- G164's six episode windows

## 4. Neighbourhood (listed now, run in the same sandbox, all logged)

- **Correlation window:** 126, 252 (main), 504, 756 sessions; and 36 months of monthly returns (the classic
  long-run measure).
- **Cut:** $\rho > 0$ (main), $\rho > 0.1$, $\rho > -0.1$.
- **Signal form** (G164's neighbour): MA analogue, $\tfrac12\operatorname{sign}(P-MA_{200}) + \tfrac12\operatorname{sign}(P-MA_{20})$
  in state 1 and $\operatorname{sign}(P-MA_{200})$ in state 0, with the main window and cut.
- **Alternative state, CPI:** CPI 12-month inflation (FRED CPIAUCSL, point in time) above 3%, or above 4%; same score
  rule. Neighbour only, since no paper gives the cut.
- **Luck line:** best of the N state variants against random two-state chains. Each chain has the main state's daily
  switch rate and its share of time in state 1, and is put through the same rule. 400 draws, seed 160. Statistic:
  best 60/40 Calmar gain over plain, net. A state that only beats random states by luck says nothing about the
  literature's state.

Reading: a plateau across windows and cuts, a single spike, or nothing. A negative is stated only if nothing clears
the luck line.

## 5. Independent check abroad (one vendor per series, FRED/OECD monthly)

Germany `IRLTLT01DEM156N`, UK `IRLTLT01GBM156N` and Japan `IRLTLT01JPM156N` long-term yields build a monthly 10-year
sleeve: carry over the local 3-month rate, minus par duration times the yield change. The 3-month rates are
`IR3TIB01{DEM,GBM,JPM}156N`.

**Equity pair:** the OECD share price index for the same country (FRED `SPASTT01{DEM,GBM,JPM}661N`). Why:
- it is the same vendor and the same monthly calendar as the yields (DX146: no splicing of vendors);
- it is local currency, so the correlation is not an FX effect;
- it covers the 1970s;
- the cost is that it is a price index without dividends, which leaves the correlation sign unchanged and lowers
  equity returns about equally in both books.

The rule runs monthly abroad: $\rho$ over 36 months, 12-month and 1-month votes. The questions:
1. Is the 36-month correlation positive in each country's 1970s and negative after ~2000, as the papers say?
2. Does the gated score beat both "always both votes" and "always 12-month only" on the local 60/40's drawdown and
   Calmar?

The lake holds only the Japan yield today. The other series need a lake write, which waits for the lead's go
(asked 2026-12-19). Without it, §5 is reported as blocked, with only what Japan's yield alone allows.

## 6. What is not done

- No trial and no recorded screen. The card stays `confirmation: holdout_only`.
- The verdict is read once, on 2022+, on the owner's word, with the rule as frozen here.
- G165's outputs (triple-barrier meta-labelling, running in parallel) are not read before this file is pushed.
