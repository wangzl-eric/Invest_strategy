# EDA plan — IDEA-105 commodity-trend-carry

*Written 2026-12-19 (G163, researcher session spare-4). Committed **before** any data run (DX42). Anything added after
the first data run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only. A P7 predictive look reads the training period only, to 2021-12-31 (DX52). Nothing after 2021-12-31
is read for any purpose (DX136).*

**Read before this plan, and so not evidence.** G161 (#338) read the CME settles 2011-06..2021-12 and found:
- the trend-plus-carry commodity sub-book (M-109): −0.52% a month in R1's 56 down months, Sharpe 0.00, +34.1% in the
  2014-06..2016-02 oil collapse;
- the base book's long-only ETF commodity module (M-063, scaled to 10%): −1.77%, Sharpe −0.39, −34.1%.

On that window, the answer to this card's question is therefore largely known. **The counted rule uses data no one
has read for this question:** pysystemtrade's own futures, 1993-01..2011-05. The CME window is reported apart as the
seen window (§5). The window, the entry rule and the 2008 rule below were set with the lead (G163 answer "B", with
amendments) before any data was read.

Before this plan, only the dates and the carry-column fill of the pysystemtrade roots were read (no price, no return).

## 0. Objects and definitions

**Vendor and window of the rule (one vendor end to end, DX146):**
- pysystemtrade `pysystemtrade/futures_chain/pst/native`, signed off WARN (DX120);
- tables `adjusted` (back-adjusted price) and `multiple` (current contract `price`, `carry` contract, contract ids);
- one row per session: the last snapshot of the day;
- **nothing before 1993-01-01 is read, for any instrument.** 1970-1992 is reserved, unread, for G127 (the base book's
  frozen one-run test on old data, which has a commodity module). Every warm-up (volatility, the 256 sessions of
  history, the carry average) starts from 1993-01;
- window end **2011-05-31**, the month before G161's seen CME window (2011-06 on), so every unseen month is used;
- **root entry:** a root is live from the first month-end at which it has (i) 256 sessions of returns from 1993-01 on
  and (ii) a carry price on at least 20 of the last 63 sessions, so both its trend and its carry inputs exist. Once
  live, a carry gap is carried forward at most 5 sessions, and after that the forecast is trend alone until carry
  returns (G161's rule). P1 reports the carry fill by root and the share of live root-days on trend alone;
- **a month counts** (in the rule, the looks and every check) only if every class has at least 2 live roots at the
  previous month-end. The first such month-end is expected about 1993-12, so the rule's months run from about
  1994-02 (the first month with an ex-ante scale) to 2011-05, about 208 months;
- **LO and TC hold the same live roots** at every date, so the arms differ only in the forecast.

**Roots, 21, in three classes (each class at equal risk, each live root at equal risk inside its class):**
| class | pysystemtrade codes |
|---|---|
| energy | CRUDE_W, BRENT_W, GAS_US, HEATOIL, GASOILINE |
| metals | GOLD, SILVER, COPPER, PLAT, PALLAD |
| agriculture | CORN, SOYBEAN, WHEAT, KR_WHEAT, SOYMEAL, SOYOIL, OATS, RICE, LIVECOW, LEANHOG, FEEDCOW |

A root joins its class by the entry rule above. Codes not present under these names are listed in P1 and left out.

**Returns and prices:**
- $r_{i,t} = (A_{i,t} - A_{i,t-1}) / P_{i,t-1}$, where $A$ is the adjusted price and $P$ the current contract's price;
- a roll is a day the current contract id changes.

**Volatility and forecasts:** G161's definitions, unchanged (`../2026-12-16_eda_managed-futures/cta.py`).
- $\sigma$: EW span 35 × 16.
- Trend: EWMAC (16,64), (32,128), (64,256) with scalars 7.5, 5.3, 3.75, mean, capped at ±20.
- Carry: the log roll yield between the current and the carry contract, annualised over the months between them,
  $C = (\ln P_{near} - \ln P_{far}) / \Delta T$, with the earlier contract as "near". Then $30 \cdot \text{EMA}_{90}(C/\sigma)$,
  capped. A missing carry price is carried forward at most 5 sessions; with no carry, the forecast is trend alone.
- Combined: $F = 1.2\,(0.6\,F^{trend} + 0.4\,F^{carry})$, capped at ±20.

**Two arms, identical except the forecast:**
- **LO (long-only):** $F = +10$ on every live root.
- **TC (trend plus carry):** $F$ above.
- Positions $w = (F/10)\, b_i / \sigma_i$, with $b_i = 0.10$ / live classes / live roots in the class, and a 10% buffer.
- Costs: one tick of slippage plus the IBKR fee per contract, with each roll traded twice. The tick, fee and
  multiplier come from the matching CME root's `FuturesTerms` (cost parameters, not prices).
- Each arm is scaled ex ante to 10% volatility: $0.10 / \hat\sigma_{63}$ of the arm's own net return, set at each
  month-end (at least 21 sessions in the first months), held the next month.
- $D_m = TC_m - LO_m$, calendar months.

**Stress label:** the months a **60/40 futures proxy from the same vendor** lost money: $0.6\,r^{SP500} + 0.4\,r^{US10}$,
daily from 1993-01, compounded to months. It has no commodity in it, so the label cannot favour TC by construction.
R1 does not exist before 2006. The proxy's worst 10% of months are reported too.

**Seen window (reported, never counted):** CME settles 2011-06..2021-12, G161's 23 commodity roots and engine, with LO
built the same way.
- D in R1's down months, and in the months a CME 60/40 proxy (ES, ZN) lost money.
- The R1 label contains the commodity module, so it partly favours TC by construction; that is said beside the number.

## 1. Economic chain

- **Who:** commodity producers hedge by selling futures and pay for it. Index and long-only holders roll on a calendar
  and pay the contango. Traders and inventories adjust slowly to supply and demand shocks.
- **Pressure:** hedging demand lowers futures below the expected spot (backwardation) where hedgers are net short.
  Slow adjustment makes price moves continue for months.
- **Trace:** the roll yield is a slow, persistent state, related to the hedgers' net position. Monthly returns of
  commodity futures continue (variance ratios above 1). The long-only arm pays the roll where the curve is in contango.
- **Returns:** TC beats LO, most of all in the months a stock-bond book loses money. TC can be short a falling, contango
  market, which LO must hold.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `hedgers_short_backwardation` | who | where commercials are more net short, the curve is more backwardated | legacy COT commercial net % OI (7-day lag), monthly, against the carry $C$, per root, 1986-2009 | median correlation < 0 | median ≥ 0 | descriptive |
| `roll_cost_of_long_only` | pressure | LO pays the roll in contango | LO's return split into roll yield (the carry earned) and spot, per class | roll share negative when the median carry is negative | roll share ≥ 0 in contango years | descriptive |
| `carry_persists` | trace | the roll yield is a slow state | AR1 of the month-end carry forecast per root | most roots above 0.5 | most below 0.5 | descriptive |
| `slow_reaction` | trace | commodity returns continue over months | monthly variance ratios VR(3), VR(6), VR(12) per root, median per class | median VR > 1 in 2 of 3 classes | median ≤ 1 in 2 or more classes | descriptive |
| `costs_and_turnover` | trace | both arms tradable at our costs | cost per year of each scaled arm, turnover by class | TC cost < 2% a year | TC cost above 2% | descriptive |
| `d_in_stress_months` | returns | TC beats LO when the stock-bond book loses | the §5 rule | mean D > 0, p ≤ 0.10 | p > 0.10 | descriptive (the rule) |
| `d_whole_window` | returns | TC beats LO over the whole window too | mean D, Sharpe, max drawdown and Calmar of each arm | TC Sharpe above LO's | TC Sharpe below LO's | descriptive |
| `reversals` | failure:vol_spike | sharp reversals hurt TC against LO | D summed over the 10 sessions after each `vol_spike` onset, against all 10-session windows | lower after onsets | not lower | descriptive |
| `inflation_boom` | failure:high_inflation | LO beats TC when inflation is high | D annualised in `high_inflation` against outside | lower in the state | not lower | descriptive |
| `risk_off_crash` | failure:equity_drawdown | a broad sell-off with TC still long | D annualised in `equity_drawdown` against outside | lower in the state | not lower | descriptive |
| `trendless_years` | failure:trendless | ranges weaken TC | per year, the mean absolute trend forecast against TC's return; the third of years with the weakest trend against the rest | TC lower in weak years | not lower | descriptive |
| `dollar_rally` | failure:dollar_rally | a dollar rally breaks the link | D annualised in `dollar_rally` against outside | lower in the state | not lower | descriptive |

The regime proxies come from `knowledge.shared.eda.data.load_regimes`, read 1993-01..2011-05 for the rule window. COT
is read from 1993-01.

## 2b. Data quality (reported apart, never counted)

- pysystemtrade rows are intraday snapshots, not settles (G161 §2b). The daily return is taken from the last snapshot
  of each session. P1 reports the share of sessions whose last snapshot is not at 23:00 UTC, the carry-column fill per
  root, and return outliers beyond 10 standard deviations.
- No CME price enters the rule window.

## 3. Standard panels

- **P1 signal and input audit** — required:
  - roots with first and last dates and the book start;
  - carry fill per root;
  - the share of forecasts at the ±20 cap;
  - each arm's realised volatility before and after scaling.
- **P4 events, regimes and change over time** — required:
  - growth curves of LO and TC, 1993-2011-05, on one chart; the seen CME window on its own chart;
  - D by year and by class;
  - the episodes 1997-98 (Asia, oil at $11), 2000-02 (equity bear), 2003-07 (commodity boom), 2008 H2, 2010-11;
  - the failure rows.
- **P8 redundancy** — required: monthly correlations of TC and LO with the 60/40 proxy, SP500 and US10, and with each
  other.
- **P2 linear relation** — used: betas of D on SP500 and US10 futures, monthly, Newey-West (3 lags).
- **P3 tails** — used: mean D in the proxy's worst 10% months.
- **P5 multi-asset rotation** — not used: the forecasts are per root, not ranks.
- **P6 futures curve** — used: the carry definition, `carry_persists` and `roll_cost_of_long_only`.

Reported as a book, not a rule: a pysystemtrade-only base-book proxy, with SP500, US10 and the commodity sleeve at
equal risk. It is built once with LO and once with TC, and the report shows Sharpe, max drawdown, Calmar and worst
month for each (the owner: not Sharpe only).

## 4. P7 predictive looks (counted; at most 3)

Each look is one row in the signal ledger, family `ts_momentum`, evidence `documented`. pysystemtrade only, the 21
commodity roots, from the book start (data from 1993-01). Month-end scores against the
next 21 sessions' returns, each daily return scaled by $0.10/\sigma$ at the month-end, pooled within roots.
Window: the rule's counted months, to **2011-05-31** (inside the training period).

- P7-1: does the trend forecast predict the next month's risk-scaled return of commodity futures? horizon 21 sessions, time_series
- P7-2: does the carry forecast predict it? horizon 21 sessions, time_series
- P7-3: does the combined forecast predict it? horizon 21 sessions, time_series

## 5. What the EDA will recommend (fixed now; the lead decides)

**The rule:**
- **Statistic:** $\bar D_{down}$, the mean of $D_m$ in the months the pysystemtrade 60/40 proxy lost money, from the
  first counted, scaled month (about 1994-02) to 2011-05.
- **Test:** one-sided, $H_0: \bar D_{down} \le 0$. Circular moving-block bootstrap of the (label, D) month pairs:
  - block 6 months (about $n^{1/3}$ for $n \approx 208$);
  - 2,000 draws, seed 20261219;
  - each draw recomputes the proxy's down months and the mean of D in them;
  - p = the share of draws with a mean ≤ 0.
- **The 2008 rule, fixed now: a full-window pass carried by 2008 alone counts as no pass.** Operationally, the same
  test is run on the window without the 12 months of 2008, and **`spec` needs p ≤ 0.10 on both**. A full-window pass
  with p > 0.10 without 2008 is recorded as no pass.
- **`spec`** if both p ≤ 0.10. The spec is the card's sketch: TC as a candidate commodity module. Its later use in the base
  book needs the whole book on one vendor, which is the lead's design question. The carry leg is kept only if P7-2's
  slope is positive.
- **`close`** otherwise, through the failure review (G132) first.

**Reported, each with its own numbers; none is part of the rule:**
- (a) the three looks, with slope, t and IC;
- (a2) **pre-registered sub-windows:** the rule without 2008 (also part of the decision above), and the rule on
  1993-2005 alone (the months before the base book's ETF commodity module has a known path, R1 from 2006);
- (a3) mean D in the 60/40 proxy's worst 10% of months;
- (b) mean D in the proxy's up months, and down minus up with its bootstrap interval, to tell a hedge from a plain
  premium;
- (c) D over the whole window, and each arm's Sharpe, max drawdown and Calmar;
- (d) the episodes of §3;
- (e) the seen CME window: D in R1's down months and in the CME 60/40 proxy's down months, labelled "seen in G161";
- (f) the base-book proxy with LO and with TC;
- every §2 check.

## 6. Prior and power

Simulated in `rule_power.py` → `rule_power.json`, before any data:
- 208 months (1994-02..2011-05, 2008 as months 168-179), the proxy down in 38% of them (an assumption, not read);
- D normal with a monthly sd of 3.4% (two 10%-volatility books with correlation 0.3);
- 2,000 simulations, each through the rule's bootstrap, on the full window and without 2008.

| simulated D | full window passes | full and without 2008 pass (the decision) |
|---|---|---|
| D = 0 (the null) | 9.7% | **8.1%** (the false-pass rate) |
| +0.25% every month, a plain premium | 29.7% | 26.3% |
| +0.25% in down months only | 28.9% | 24.8% |
| +0.50% in down months only | 52.0% | **47.6%** (the power at the planning size) |
| +0.75% in down months only | 76.6% | 73.0% |
| +1.00% in down months only | 90.6% | 87.8% |
| +0.50% in down months, −0.25% in up months | 50.3% | 45.8% |

**Planning size: +0.5% a month in the proxy's down months.**
- G161's seen difference was about +1.25% a month (two vendors, 2011-2021, R1's down months).
- Before 2008, commodities were barely correlated with stocks and bonds, so the stress-month gap should be smaller
  there. +0.5% is my reading of that, fixed before data, not a number from the papers.

**What the rule cannot tell:**
- A plain premium of +0.25% a month passes about one time in three, because a positive mean in down months can come
  from the premium alone. (b) separates the two.
- The power at the planning size is about one half: a real +0.5% gap is missed about half the time. 208 months is all
  the unseen data there is (1970-1992 is reserved for G127, 2011-06 on was seen in G161).

**Prior.** Published commodity time-series momentum and carry were strong before 2009 (Moskowitz, Ooi and Pedersen
2012; Koijen et al. 2018), and long-only commodity returns over 1993-2011 were positive, mostly from the 2003-08 boom. So I expect TC to
beat LO over the whole window. A stress-month gap from a hedge is less certain: the proxy's down months before 2008
were mostly equity months with little commodity link.
