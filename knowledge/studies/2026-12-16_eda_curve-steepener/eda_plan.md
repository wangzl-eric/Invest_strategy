# EDA plan — IDEA-097 Treasury curve steepener momentum, DV01-neutral

*Written 2026-12-16 by researcher session spare-4 (lead goal G147; the owner by voice on 2026-12-16). Commit this file
**before** running any data (DX42). Anything added after the first data run goes into `eda.md` marked post hoc, never
back into this plan.*
*Data: lake only, and **nothing after 2021-12-31 for any purpose** (training sandbox, DX136). This is stricter than the
template's 2025-09-30 cutoff for descriptive panels. Every run is logged in `sandbox_log.jsonl`. The card says
`confirmation: holdout_only`. A P7 look reads the training period only (DX52) and is counted in the signal ledger.*

The literature behind this plan is [../2026-12-16_duration_strategies/review.md](../2026-12-16_duration_strategies/review.md).
Every rule below (lookback, sizing, states, lines) is fixed here, before any data is read; none was chosen on our data.

## 0. Objects and definitions

**Yields.** FRED DGS2, DGS5, DGS10, DTB3 and DFF, read point in time through `knowledge.shared.eda.data.load_fred`, which
uses the `pit=True` default. The slope is $s_t = y^{10}_t - y^{2}_t$ in percent.

**Duration of a par bond.** For maturity $n$ years and yield $y$ (decimal, semi-annual coupons):
$$D(n, y) = \frac{1}{y}\Big(1 - (1 + y/2)^{-2n}\Big),$$
and $D(n, y) = n$ in the limit $y \to 0$.

**Constant-maturity excess return** of a par bond of maturity $n$ on day $t$ (FRED form, 1976-06 to 2021):
$$r^{n}_t = \frac{y^{n}_{t-1} - y^{3m}_{t-1}}{252} - D(n, y^{n}_{t-1})\,\Delta y^{n}_t ,$$
with yields in decimals. This is the carry plus the price change; roll-down and convexity are left out (an approximation,
checked against futures in `fred_vs_futures`).

**Steepener, one unit of DV01.** Long the 2-year with notional $1/D_2$ and short the 10-year with notional $1/D_{10}$:
$$r^{\text{st}}_t = \frac{r^{2}_t}{D(2, y^2_{t-1})} - \frac{r^{10}_t}{D(10, y^{10}_{t-1})} \approx (\Delta y^{10}_t - \Delta y^{2}_t) + c_t ,$$
where the steepener's carry per unit of DV01 is
$$c_t = \frac{y^2_{t-1} - y^{3m}_{t-1}}{252\,D_2} - \frac{y^{10}_{t-1} - y^{3m}_{t-1}}{252\,D_{10}} .$$

**Futures form (2010-06 to 2021).** CME ZT (`cme_ext`) and ZN (`cme`), using the held-contract returns of the signed-off
settle chain. Each leg's DV01 per unit of price is the par duration at the contract's notional maturity:
- ZT at 2 years on DGS2;
- ZN at 7 years, on the yield interpolated linearly between DGS5 and DGS10.

The ZT leg is weighted $1/D_{ZT}$ and the ZN leg $-1/D_{ZN}$. This sizing rule is fixed now; no CTD model is used.

**Volatility scaling.** Any stream that is compared or traded is scaled to 10% a year by $0.10/\hat\sigma_{63}$. Here
$\hat\sigma_{63}$ is its trailing 63-session volatility, set at each month-end and held for the next month (ex ante).

**Signal (the card's sketch).** At each month-end $m$,
$$S_m = \operatorname{sign}(s_m - s_{m-6}),$$
the sign of the slope's change over the past 6 months (126 sessions). The position over the next month is $S_m$ units of
the scaled steepener: $+1$ is a steepener, $-1$ a flattener. The lookback of 6 months is fixed from the middle of the
4-8 months reported by Hoffstein (2019); it is not searched.

**States.** These come from `alpha_research/signals/regimes.py` at clock 2021-12-31: `hiking_cycle`, `curve_inverted`,
`high_inflation`, `zero_rates`, `equity_drawdown`. An easing state, used only in `easing_underpriced`,
`steepening_in_easing` and P7-2, is defined here as: the 126-session change in DFF is below −0.75 (the mirror of
`hiking_cycle`).

**Episodes for the chain** (dated by DFF, fixed now). These are the first cuts after a hiking cycle: 1984-09, 1989-06,
1995-07, 1998-09, 2001-01, 2007-09 and 2019-07. The last hikes before them are 1984-08, 1989-05, 1995-02, 1997-03,
2000-05, 2006-06 and 2018-12. That is seven turns before 2022, one of them (2019) inside the futures years. If DFF shows a
different first cut or last hike, the dates DFF shows are used, and `eda.md` says so.

## 1. Economic chain

- **Who.** The 2-year follows the policy rate. Holders and forecasters of the front end price the policy path, and
  under-predict how far a cycle runs, most of all in easing (Cieslak 2018). The 10-year is held by pensions, insurers
  and reserve managers who trade on term premium and inflation, not on the cycle.
- **Pressure.** Once the Fed turns, the realised cuts exceed what the 2-year priced. The 2-year keeps falling and the
  10-year falls less.
- **Trace.** The slope trends for months after a turn: positive autocorrelation of 6-month slope changes, and steepening
  in most easing cycles. The steepener's carry is negative while the curve is inverted.
- **Returns.** A DV01-neutral steepener held in the direction of the slope's past 6 months earns a positive return over
  the next month, with little loading on the level of rates or on equities.

## 2. Implications

All rows read data to 2021-12-31 only. Descriptive rows describe the slope, the policy rate and the unsigned steepener;
they do not use the signal's forward returns. Rows of tier `predictive` are P7 looks (§4).

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `front_end_follows_policy` | who | the 2-year moves with the policy rate, the 10-year much less | OLS of 6-month (non-overlapping) changes in DGS2 and in DGS10 on the 6-month change in DFF, 1976-06 to 2021, Newey-West SE | beta of 2y in 0.6 to 1.1; beta of 10y below half of the 2y's | the 10y's beta ≥ the 2y's | descriptive |
| `easing_underpriced` | pressure | at each first cut, the 2-year prices less easing than comes | at each first cut of §0: the realised change in DFF over the next 12 months, against $y^2 - \text{DFF}$ at the cut (the priced 12-month change if the priced path is a straight line over two years, so its 2-year average is $y^2$; term premium ignored) | realised cut larger than priced in at least 5 of 7 | larger in 3 or fewer | descriptive |
| `slope_trend_persistence` | trace | slope changes trend over months | variance ratio of slope changes, 6-month against 1-month ($VR_6 = \operatorname{Var}(\Delta_6 s) / 6\,\operatorname{Var}(\Delta_1 s)$, monthly data), 1976-06 to 2021, with the Lo-MacKinlay heteroskedasticity-robust z | $VR_6 > 1$ | $VR_6 \le 1$ | descriptive |
| `steepening_in_easing` | trace | the curve steepens after the first cut | slope change from each first cut of §0 to 12 months later | positive in at least 5 of 7 | positive in 3 or fewer | descriptive |
| `carry_when_inverted` | failure:`curve_inverted` | the steepener pays carry while the curve is inverted | mean of $c_t$ (annualised, per unit DV01 scaled to 10% volatility) on `curve_inverted` days and on other days | negative when inverted, positive otherwise | not negative when inverted (the failure condition is then not active) | descriptive |
| `hiking_flattens` | failure:`hiking_cycle` | the slope flattens in hiking cycles, so the momentum is a flattener when the turn comes | mean 6-month slope change on `hiking_cycle` month-ends; share of the 6 months after each last hike of §0 in which $\operatorname{sign}(s_m - s_{m-6}) < 0$ | flattening in hiking months; the signal still says flattener in more than half of those 6 months | slope not falling in hiking months | descriptive |
| `policy_turns` | failure:policy reversal (not in `regimes.py`) | the slope trend breaks at policy turns | turns of the sign of the 126-session DFF change (ignoring changes within ±0.25), 1976-06 to 2021; for each turn, whether $\operatorname{sign}(s_m - s_{m-6})$ flips within 3 months after it | about 10 to 15 turns; the signal lags by 1 to 3 months | — (a count, nothing to refute) | descriptive |
| `bear_steepening` | failure:`high_inflation` | in high inflation the slope rises with the level (bear steepening) | correlation of monthly $\Delta s$ with monthly $\Delta y^{10}$, on `high_inflation` months and on others | positive when inflation is high, negative otherwise (bull steepening) | not higher in high-inflation months | descriptive |
| `zlb_pins_front` | failure:`zero_rates` | at the zero bound the slope moves only with the 10-year | share of monthly $\operatorname{Var}(\Delta s)$ explained by $\Delta y^{2}$ (R² of $\Delta s$ on $-\Delta y^2$) on `zero_rates` months and on others | below 0.1 at the zero bound, above 0.3 otherwise | not lower at the zero bound | descriptive |
| `fred_vs_futures` | trace (input audit) | the FRED-built steepener tracks the futures steepener | daily correlation of $r^{\text{st}}$ (FRED) with the ZT/ZN DV01-neutral futures return, 2010-06 to 2021; the ETF pair SHY/IEF, 2002-07 to 2021, as a second check | correlation ≥ 0.90 with futures | below 0.80 (then the pre-2010 history is not usable as the steepener) | descriptive |
| `level_neutral` | returns (exposure) | the scaled steepener carries little level or equity risk | beta (Newey-West SE) of the unsigned scaled steepener's monthly return on the monthly return of IEF and of SPY, 2002-07 to 2021 | both betas within ±0.3 | either beyond ±0.5 | descriptive |
| P7-1 | returns | the 6-month slope change predicts the next month's steepener return | §4 | IC > 0 | IC ≤ 0 | predictive |
| P7-2 | returns | the owner's literal form: hold the steepener in easing cycles | §4 | IC > 0 | IC ≤ 0 | predictive |
| P7-3 | returns | the slope carry's sign predicts it (KMPV's alternative) | §4 | IC > 0, and below P7-1's | — | predictive |

## 3. Standard panels

- **P1 signal and input audit**, required:
  - coverage and gaps of DGS2, DGS5, DGS10, DTB3 and DFF;
  - the PIT shift applied;
  - the ZT and ZN held-contract roll dates and any settle gaps (known issues of both datasets);
  - the signal's history: share long, number of sign changes, longest run.
- **P4 events, regimes and change over time**, required:
  - the slope, the signal and the unsigned steepener through the seven turns of §0;
  - the failure rows above;
  - the steepener's cumulative return by decade.
- **P8 redundancy**, required:
  - correlation of the signal $S_m$ with IDEA-049's duration-carry score;
  - correlation of $S_m$ with the base book's trend score on IEF (G143 streams);
  - correlation of the unsigned steepener stream with G143's TERM module and with SPY.
- **P2 linear relation (beta ± NW SE)**: used, in `level_neutral` (exposure to rates and to stocks).
- **P3 tails**: used. The unsigned steepener's mean return in the worst 10% of SPY months against the rest: the bull
  steepener as a recession hedge, the reason it may carry no premium.
- **P5 multi-asset rotation**: not used. One spread, a time-series card.
- **P6 futures curve**: used. The ZT and ZN calendar spreads as each leg's roll yield, set beside the FRED carry $c_t$.

## 4. P7 predictive looks (counted; at most 3)

Each look is one signal-ledger row in family `rates_curve` (the fifth to the seventh specs of that family). The returns
are the FRED-built steepener scaled to 10% volatility, from 1976-06 (the first DGS2 value plus 6 months of lookback) to
2021-12-31. The score is set at month-end $m$; the return is the next 21 sessions.

- P7-1: does $\operatorname{sign}(s_m - s_{m-6})$ predict the steepener's next-month return? Horizon 21 sessions,
  time_series.
- P7-2: does the easing state of §0 (the 126-session DFF change below −0.75, as $+1$, else $0$) predict the steepener's
  next-month return? Horizon 21 sessions, time_series.
- P7-3: does the sign of the steepener's carry $c_m$ predict its next-month return? Horizon 21 sessions, time_series.

## 5. What the EDA will recommend (fixed now; the lead decides)

- **`spec`**: all of these hold.
  - `front_end_follows_policy`, `slope_trend_persistence` and `steepening_in_easing` hold.
  - `fred_vs_futures` ≥ 0.90.
  - P7-1 has IC > 0 with a Newey-West t of at least 1.0.

  The spec would then be IDEA-097's sketch, unchanged, on the futures (2010-06 on) and the FRED form (before).
- **`narrow`**: the chain holds but P7-1 does not, while P7-2 does. The spec is then the easing-state form, with the
  carry of `carry_when_inverted` stated as its cost.
- **`close`**: `slope_trend_persistence` or `steepening_in_easing` is refuted, or both P7-1 and P7-2 have IC ≤ 0. A
  close goes through the failure review (G132) before the card is closed.
- Whatever the outcome, `eda.md` reports the number of independent turns (7) next to every count. With 7 episodes, a
  count is a description, not a test.
