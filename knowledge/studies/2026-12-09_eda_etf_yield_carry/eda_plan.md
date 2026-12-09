# EDA plan — IDEA-083 ETF distribution-yield carry within asset class

*Written 2026-12-09 by researcher ml-lit-basis (lead goal G86, theme etf-yield-carry, DX99). Commit this file
**before** running any data (DX42, design §3a step 3). Anything added after the first data run goes into `eda.md`
marked post hoc, never back into this plan.*
*Amended 2026-12-09 (goal G87), before any data run: row `fail_measurement` added, so the plan tests the thesis's
seventh failure condition (the EDA gate counts one failure row per condition). No data had been read.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7 predictive look
reads the training period only, to 2021-12-31 (DX52).*
*What was read before this plan: the configs (`config/universe/core_etfs.yaml`, `config/universe/etf_lake.yaml`),
the data tracker's rows for the two yfinance datasets, the power table of rule set 3 and the signal ledger's rows
in family `carry`. No price, distribution or return of any ETF was loaded.*

## 1. Economic chain

From the card's thesis (KMPV 2018: carry is the return an asset earns if its price does not move), in four links:

- **Who:** inside one asset class, investors who want safety, liquidity, tax exemption or growth hold the low-yield
  funds (short Treasuries, floating-rate notes, municipal bonds, growth sectors) and accept less income. The holder
  of the high-yield funds (high-yield and emerging-market debt, preferreds, high-dividend sectors and countries)
  bears credit, term, currency or equity-distress risk and is paid the income gap for it.
- **Pressure:** the required compensation holds the high-yield fund's price down against its income; the income gap
  is the price of a risk that does not go away, so it is persistent and is not arbitraged.
- **Trace:** (a) the within-class yield rank is persistent from month to month; (b) the high-yield side carries more
  of the risk it is paid for, measured on trailing data only: more downside beta to the market, more co-movement
  in a volatility spike; (c) the yield gap widens in risk-off states, when the price of the risk rises.
- **Returns:** inside each class, the high-yield funds return more than the low-yield ones over the next 21
  sessions, by more than the screen's baselines (universe-wide 12-1 momentum and inverse volatility) already give.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `who_downside_beta` | who | The high-yield side of each class bears more market risk | Month-ends to 2025-09-30. Within each class, rank correlation of the yield score with the trailing 252-session downside beta to SPY (daily total returns on days SPY falls); by class and pooled, mean over month-ends with NW $t$ | positive in credit and in the two US equity classes; sign in rates set by the curve (row `fail_curve_inverted`) | ≤ 0 pooled, or $t$ < 1 | descriptive |
| `pressure_rank_persistence` | pressure | The income gap is persistent | Spearman correlation of the within-class yield rank at month-end $t$ and $t+1$, and at $t$ and $t+12$, by class and pooled | ≥ 0.8 at one month, ≥ 0.5 at twelve | < 0.6 at one month | descriptive |
| `trace_gap_widens_risk_off` | trace | The yield gap widens when the price of risk rises | Within-class spread of the yield score (top third mean minus bottom third mean, in yield points) in `vol_spike` and `equity_bear` month-ends against the others; by class | wider in risk-off | no difference or narrower | descriptive |
| P7-1 | returns | Inside each class, the yield ranks the next 21 sessions | Pooled within-class rank IC (forward 21-session total returns demeaned within class), month-ends to 2021-12-31 | > 0, near the written 0.015 | ≤ 0 | predictive |
| P7-2 | returns | It beats the screen's baselines | Mean of the month-end difference between the yield score's rank IC against raw forward returns and the universe-wide 12-1 rank's rank IC, same month-ends, to 2021-12-31; NW $t$ | > 0 | ≤ 0 | predictive |
| `fail_vol_spike` | failure:`vol_spike` | A volatility spike hits the high-yield side together | Share of month-ends in `vol_spike`; within-class average pairwise correlation of daily returns in the trailing 63 sessions, `vol_spike` against the others (no forward return) | higher correlation in `vol_spike` | no difference | descriptive |
| `fail_equity_bear` | failure:`equity_bear` | In a long bear market the high-yield side is the distressed side | Share of month-ends in `equity_bear`; in the two US equity classes and credit, the yield score's rank correlation with the trailing 252-session drawdown of each fund, `equity_bear` against the others | more negative in `equity_bear` (high yield = fallen price) | no difference | descriptive |
| `fail_dollar_rally` | failure:`dollar_rally` | High-yield countries and local-currency debt carry currency carry and lose in a dollar rally | International equity class and EMLC within credit: rank correlation of the yield score with the trailing 252-session beta of daily returns to the broad dollar index (FRED `DTWEXBGS`, PIT) | negative (high yield = more short-dollar exposure) | ≥ 0 | descriptive |
| `fail_rates_rising` | failure:`rates_rising` | High-dividend equity funds are bond proxies and lose when yields rise | The two US equity classes: rank correlation of the yield score with the trailing 252-session beta of daily returns to daily changes in `DGS10` (PIT) | negative | ≥ 0 | descriptive |
| `fail_curve_inverted` | failure:`curve_inverted` | With an inverted curve the short funds yield more, so the rates rank stops being a term-premium rank | Rates class: rank correlation of the yield score with trailing 252-session volatility (a duration proxy), `curve_inverted` month-ends against the others | positive outside, lower or negative inside | no difference | descriptive |
| `fail_post_2021` | failure:`post_2021` | Crowding into dividend and income funds after publication; only the count is read | Month-ends in `post_2021` to 2025-09-30; names per class over time (no return) | — (count only) | — | descriptive |
| `fail_measurement` | failure:measurement | The yield misreads the carry: specials, capital-gains distributions, TIPS accruals, tax-exempt coupons (return of capital is not measurable) | The points-to-settle checks below (`noise_specials`, `noise_capital_gains`, `noise_tips_accrual`, `noise_frequency`); summarised here as the share of ranked fund-months whose 12-month yield holds a special, by class | under 10% of fund-months in every class | over 10% in a class: a measurement warning on that class, reported, the score unchanged | descriptive |

**Points the card must settle** (the theme's questions; each is a descriptive check):

| check | question | method | what decides |
|---|---|---|---|
| `coverage_by_year_class` | Does the distribution data cover the theme pool? | Per year-end and class, names with ≥ 12 months of price history and a yield; the share of the 94 ranked names; the share of the 104 | The theme's stop condition: under half of the 104 with 12 months of history in the train window (to 2021-12-31) closes the theme, and the memo names the missing data |
| `pit_ex_date` | Are the action dates ex-dates (known at $t$)? | For every cash distribution, the as-traded close-to-close return on its date against the payment over the prior close: the mean should be near minus the payment, and the day before near zero | mean ratio on the date between −1.5 and −0.5 of the payment, and on the day before within ±0.3; otherwise the dates are not ex-dates and the score is shifted by one session |
| `noise_capital_gains` | How much of the trailing distributions are capital-gains distributions? | Share of the 12-month sum that the vendor marks as capital gains, per class and year | Reported; the score excludes them by definition (§5) |
| `noise_specials` | How often does one payment dominate the trailing sum? | A payment more than 3 times the median of the same fund's previous 8 payments; count per class and year, and the share of month-ends where such a payment sits in the 12-month window | Reported; the score keeps it (one variant, §5). Over 10% of fund-months in a class is a measurement warning on that class |
| `noise_frequency` | Payment frequency | Payments per 12 months per fund (monthly, quarterly, semiannual, annual, none) | Reported; a trailing 12-month sum handles every frequency if payments are regular |
| `noise_tips_accrual` | TIP's inflation accrual | TIP's 12-month yield by year against the rates class median | Reported; TIP stays in (§5) |
| `split_check` | Per-share amounts across splits | Each split in the actions data: the distributions before it divided by the ratio give a continuous series | Any jump over 50% at a split day is a data issue to report |
| `power_measured` | Pass probability at the measured breadth | §6 | §6 |

Return of capital is not marked in the vendor's data, so its share is **not measurable** here; the EDA names the
funds whose structure makes it likely (MLPs, some preferred and covered-call funds) without a number.

## 3. Standard panels

- **P1 signal and input audit** — required. Lake coverage of the 104 theme ETFs (bars and distributions), first
  price and first distribution by class, distributions per fund per year, the share of fund-months with a yield of
  zero, the as-traded close against the total-return index on split days, and the yield score's availability by
  month.
- **P4 events, regimes and change over time** — required. Names per class by year; the share of month-ends in each
  failure proxy; the within-class yield spread over time.
- **P8 redundancy** — required. Rank correlation of the within-class yield score with:
  - the universe-wide 12-1 rank (the screen's `momentum_12_1` baseline);
  - the universe-wide inverse-volatility rank (the screen's `inverse_vol` baseline; high-dividend equity funds are
    low-volatility funds);
  - within-class 12-1 momentum (IDEA-072's score);
  - the within-class five-year past return (IDEA-062's long-run reversal, family `value`).
- **P2 linear relation (beta ± NW SE)** — not used. There is no single driver series; the score is a rank.
- **P3 tails (exceedance correlation, tail beta)** — used, on trailing data only: the downside beta in
  `who_downside_beta` is the card's risk link.
- **P5 multi-asset rotation** — used (cross-sectional card). The bucket composition of each class's top and bottom
  thirds over time (which sectors, countries and bond types the score holds), and the score's month-to-month
  turnover by class.
- **P6 futures curve** — not used (ETFs; futures are out of the theme's scope).

## 4. P7 predictive looks (counted; at most 3)

Family `carry`. Each look is one signal-ledger row (verdict `EDA_LOOK`) and counts in the family's BH and in a later
spec's `n_trials`.

- P7-1: within-class pooled rank IC of the distribution-yield score on the 94 ranked theme ETFs, horizon 21 sessions,
  cross_sectional
- P7-2: the yield score's rank IC minus the universe-wide 12-1 rank's rank IC on the same month-ends, horizon 21
  sessions, cross_sectional

**Run rule, fixed now:** neither look runs unless `power_measured` (§6) reaches 0.20. The written prior (0.015) is
below the baselines' mean IC (about 0.024), so a look would spend a counted trial on a card whose screen is expected
to fail on the baseline comparison. If `power_measured` is under 0.20, section 8 says so and no look is run. If it
reaches 0.20, P7-1 runs first and P7-2 only if P7-1 is positive.

## 5. Fixed definitions (before any data)

- **Universe:** the 104 theme ETFs of `config/universe/core_etfs.yaml` (version 2, role `core`).
- **Asset classes:** the six-class map of the IDEA-072 / daily-timing EDAs (fixed 2026-12-03, before their data;
  `knowledge/studies/2026-12-03_eda_etf_daily_timing/checks.py`, `asset_class`): US sectors and themes 39,
  international equity 27, US broad and style 11, rates 9, credit 8, commodities 10.
- **Commodities are not ranked.** A commodity ETF's cash distribution is its collateral's bill interest or nothing;
  it does not measure the futures carry the source paper means, and futures are out of the theme's scope. The score
  ranks 94 names in five classes. Decided by definition, before any data.
- **Score:** at each month-end $t$, for each fund,
  $$y_{i,t} = \frac{\sum_{\text{ex-date } s \in (t-365\text{d},\, t]} D_{i,s}}{P_{i,t}}$$
  with $D$ the cash dividends per current share (split-adjusted to the share count at $t$; capital-gains
  distributions excluded) and $P$ the as-traded close at $t$. A fund needs a first close at least 365 days before
  $t$; a fund with that history and no payment has $y = 0$. Inside each class with at least 3 scored funds, the
  centred rank $(r - (n_c+1)/2)/(n_c-1)$, so each class is long its high-yield funds and short its low-yield funds
  and holds no net class bet.
- **Horizon and rebalance:** 21 sessions, monthly. One variant: neither the window, the classes nor the ranking set
  is searched.
- **Data:** `yfinance/bars/etf_us/1d` (as-traded close, total-return index) and
  `yfinance/corporate_actions/etf_us/1d` (dividends, capital gains, splits), both read through
  `alpha_research.quant_data.research.check_verified`; FRED `DGS10`, `DTWEXBGS` through the PIT layer; regime proxies
  from `alpha_research/signals/regimes.py`.

## 6. Power at the measured breadth

`python -m alpha_research.lead power --test screen --universe theme104 --scope cross_sectional --ic 0.015
--n-trials 10 --gate-rules 3`, as the assignment names, at the card's written prior. The table's universe has 104
names ranked in one cross-section with a planted score whose baselines carry no edge; this card ranks at most 94 in
five classes, so the table reading is an upper reading, stated as such, and the median number of scored names per
month to 2021-12-31 is reported next to it.

**Against the baselines (the read the screen applies):** rule set 3 keeps `ic_and_spanning` for cross-sectional
specs: the spec's mean rank IC must exceed each baseline's. The baselines' mean IC on the theme pool is about 0.024
(12-1 momentum, theme file; inverse volatility reads about 0.024 from volatility drag in the drift study of
2026-12-03). Fixed rule: with $\sigma$ the table's across-run standard deviation of the mean IC (theme104,
cross-sectional),
$$P_{\text{base}} = \Phi\!\left(\frac{IC_{\text{prior}} - 0.024}{\sigma}\right), \qquad
P_{\text{measured}} = \min\left(P_{\text{table}},\; P_{\text{base}}\right).$$
No baseline IC is computed from our data for this read (that would pair a score with forward returns). The read is
`power_measured` in `eda_results.json` and decides §4's run rule.
