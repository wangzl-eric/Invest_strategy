# EDA plan — IDEA-101 duration direction, long or short: trend plus the policy path

*Written 2026-12-16 by researcher session base-book-components (lead goal G150; the owner by voice on 2026-12-16).
Commit this file **before** running any data (DX42). Anything added after the first data run goes into `eda.md` marked
post hoc, never back into this plan.*
*Data: lake only, and **nothing after 2021-12-31 for any purpose** (training sandbox, DX136). This is stricter than the
template's 2025-09-30 cutoff for descriptive panels. Every run is logged in `sandbox_log.jsonl`. The card says
`confirmation: holdout_only`. A P7 look reads the training period only (DX52) and is counted in the signal ledger.*

The literature behind this plan is [../2026-12-16_duration_strategies/review.md](../2026-12-16_duration_strategies/review.md).
Every rule below (lookbacks, thresholds, sizing, periods, lines) is fixed here, before any data is read; none was chosen
on our data.

## Guard (from the lead, G150; binding on every reading below)

A rule designed because it would have made money in 2022 is fitted to a known event. So:

- the rules are designed and judged on the training years only, to 2021-12-31; nothing from 2022 on is read;
- a score counts as working only if it works across the training years' **six rising-rate periods** (§0), not by being
  short in one of them: the line is in §5;
- 2022 onward is the single final run of a frozen design, on the owner's word (DX136), and is not part of this EDA.

## 0. Objects and definitions

**Yields.** FRED DGS10, DGS2, DTB3, DFF and CPIAUCSL, read point in time through `knowledge.shared.eda.data.load_fred`
(the `pit=True` default). If a series starts later than stated here, every window is cut to the data, and `eda.md` says
so.

**Duration of a par bond.** For maturity $n$ years and yield $y$ (decimal, semi-annual coupons):
$$D(n, y) = \frac{1}{y}\Big(1 - (1 + y/2)^{-2n}\Big),$$
and $D(n, y) = n$ in the limit $y \to 0$.

**The test bond: a 10-year constant-maturity excess return** on day $t$ (FRED form, 1962 to 2021):
$$r_t = \frac{y^{10}_{t-1} - y^{3m}_{t-1}}{252} - D(10, y^{10}_{t-1})\,\Delta y^{10}_t ,$$
with yields in decimals. This is the carry plus the price change; roll-down and convexity are left out (an approximation,
checked against futures in `fred_vs_futures`). Before DTB3 starts, $y^{3m}$ is DFF. Monthly excess returns $R_m$
compound $r_t$ over the month's sessions.

**Volatility scaling.** Every stream that is compared or traded is scaled to 10% a year by $0.10/\hat\sigma_{63}$. Here
$\hat\sigma_{63}$ is the bond's trailing 63-session volatility, set at each month-end and held for the next month (ex
ante).

**The three scores** (the card's sketch), each set at month-end $m$ and held over the next month:

1. **Trend:** $S^{\text{tr}}_m = \tfrac12\operatorname{sign}(R_{m-11:m}) + \tfrac12\operatorname{sign}(R_m)$, the signs of
   the bond's 12-month and 1-month excess returns (Moskowitz, Ooi and Pedersen 2012; Sihvonen 2024). Values $-1, 0, +1$.
   The lookbacks are the papers'; they are not searched.
2. **Policy path:** with $g_m = y^2_m - \text{DFF}_m$ in percent, $S^{\text{pp}}_m = -1$ if $g_m > 0.50$ (the 2-year
   prices about two hikes or more), $+1$ if $g_m < -0.25$ (it prices at least one cut), else $0$. The thresholds are a
   number of 25 bp moves, fixed now; P1 reports how often each state occurs, and that report is not used to change them.
3. **Inflation:** with $\pi_m$ the CPI's 12-month change (PIT), $S^{\text{inf}}_m = -1$ if $\pi_m > 4\%$ and
   $\pi_m > \pi_{m-6}$, else $0$. The 4% is the `high_inflation` line of `regimes.py`.

**Combined direction:** $D_m = \tfrac13(S^{\text{tr}}_m + S^{\text{pp}}_m + S^{\text{inf}}_m)$, in $[-1, +\tfrac23]$:
the share of the scaled bond held, long when positive, short when negative. Equal weights, fixed now.

**Futures and ETF forms (checks).** CME ZN (`cme`, 2010-06 to 2021), with ZF and ZB as checks, using the held-contract
returns of the signed-off settle chain; IEF and TLT total returns (2002-07 to 2021).

**States.** From `alpha_research/signals/regimes.py` at clock 2021-12-31: `rates_rising`, `hiking_cycle`, `zero_rates`,
`high_inflation`, `equity_drawdown`, `stock_bond_corr_positive`.

**The six rising-rate periods** (named by the lead; month bounds fixed now from the published record of each episode,
not from our data):

| period | from | to | what it was |
|---|---|---|---|
| R-1 | 1977-01 | 1981-09 | the Great Inflation's last leg and the Volcker hikes |
| R-2 | 1993-10 | 1994-11 | the 1994 bond rout |
| R-3 | 1998-10 | 2000-01 | the recovery after LTCM and the 1999-2000 hikes |
| R-4 | 2004-06 | 2006-06 | 17 hikes; the 10-year barely rose (the "conundrum") |
| R-5 | 2013-05 | 2013-12 | the taper tantrum |
| R-6 | 2015-12 | 2018-12 | nine hikes, with the 10-year rising mostly from 2016-07 |

**Falling and flat years** are the training months outside these periods; they carry the whipsaw and carry costs of a
short side and are read beside them.

## 1. Economic chain

- **Who.** Holders who roll at the priced rate and forecasters anchored on today's policy rate (Cieslak 2018); pension
  and insurance holders of long bonds who keep them for liability matching and sell late; when inflation is high and
  rising, all holders lose the hedge that made a low term premium worth taking.
- **Pressure.** News about the policy path and inflation is priced over weeks, not at once; the 2-year moves before the
  Fed and the 10-year follows; selling for lost hedge value comes in waves.
- **Trace.** Bond excess returns are positively autocorrelated at 1 to 12 months; a wide 2-year over fed funds comes
  before hikes and before rising 10-year yields; the stock-bond correlation is positive in high and rising inflation.
- **Returns.** A position long or short the scaled 10-year by each score earns more than always long over the next
  month, and does so in most of the six rising-rate periods, not in one.

## 2. Implications

All rows read data to 2021-12-31 only. Descriptive rows describe yields, the policy rate and the unsigned bond; they do
not use a score's forward returns. Rows of tier `predictive` are the P7 looks (§4).

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `fred_vs_futures` | trace (input audit) | the FRED-built bond tracks the traded ones | daily correlation of $r_t$ with ZN's held-contract return (2010-06 to 2021) and with IEF's excess return (2002-07 to 2021) | ≥ 0.90 with both | below 0.80 with ZN (then the pre-2002 history is not usable as the bond) | descriptive |
| `return_autocorrelation` | trace | bond excess returns trend over months | variance ratios $VR_k = \operatorname{Var}(R_{m-k+1:m}) / k\operatorname{Var}(R_m)$ for $k$ = 3, 6, 12, monthly, 1962 to 2021, with the Lo-MacKinlay heteroskedasticity-robust z; also by decade | $VR_{12} > 1$ | $VR_{12} \le 1$ in the full sample and in most decades | descriptive |
| `two_year_leads_hikes` | pressure | a wide 2-year over fed funds comes before hikes | at each month-end with $g_m > 0.50$, the change in DFF over the next 12 months; at the first hike of each cycle (§3, P4), $g$ in the 6 months before | DFF rises in most months with $g > 0.50$; $g$ above 0.50 before most first hikes | DFF falls on average after $g > 0.50$ | descriptive |
| `ten_year_follows_two` | trace | the 10-year keeps repricing after the 2-year has moved | correlation of the 3-month change in $g$ with the next 3-month change in DGS10, non-overlapping, Newey-West SE | positive | ≤ 0 | descriptive |
| `inflation_turns_correlation` | who | in high and rising inflation duration stops hedging stocks (the holders lose the hedge) | 63-session correlation of the bond's excess return with SPY's, 1993-02 to 2021, on months with $S^{\text{inf}} = -1$ and on others; the 1970s are out, since no daily equity series before 1993 is signed off on main (Ken French daily waits on PR #298) | positive in those months, negative in the others after 2000 | not higher in those months | descriptive |
| `rising_periods_unsigned` | returns (context) | always long loses in the six periods | the scaled bond's return in each period of §0, and in the falling and flat months | negative in most of the six; positive outside | — (context for the per-period table) | descriptive |
| `whipsaw_years` | failure: range-bound years | the trend loses in trendless years | sign changes of $S^{\text{tr}}$ a year; the unsigned bond's absolute 12-month return in those years | more flips where the absolute 12-month return is small | — (a count) | descriptive |
| `policy_turns` | failure: policy reversal (not in `regimes.py`) | the trend score lags the turns | turns of the sign of the 126-session DFF change (ignoring changes within ±0.25), 1962 to 2021; months until $S^{\text{tr}}$ changes sign after each | about 15 to 20 turns; a lag of 1 to 6 months | — (a count) | descriptive |
| `zlb_silences_policy` | failure: `zero_rates` | at the zero bound the policy score is mostly 0 | share of `zero_rates` months with $S^{\text{pp}} = 0$ | above 0.8 | below 0.5 | descriptive |
| `crash_cost_of_short` | failure: `equity_drawdown` | a short side loses in equity crashes | the unsigned bond's mean daily return on `equity_drawdown` days, by decade; how often each score is short on those days | positive bond return on those days after 2000; the scores short on few of them | — (a cost to state) | descriptive |
| `conundrum` | failure: `hiking_cycle` | in a hiking cycle the 10-year may not follow | the 10-year's yield change over each `hiking_cycle` stretch against DFF's change | ratio well below 1 in R-4 | — (context) | descriptive |
| P7-1 | returns | the trend score predicts the next month | §4 | IC > 0 | IC ≤ 0 | predictive |
| P7-2 | returns | the policy-path score predicts the next month | §4 | IC > 0 | IC ≤ 0 | predictive |
| P7-3 | returns | the inflation score predicts the next month | §4 | IC > 0 | IC ≤ 0 | predictive |

## 3. Standard panels

- **P1 signal and input audit**, required:
  - coverage and gaps of DGS10, DGS2, DTB3, DFF and CPIAUCSL; the PIT shift applied (CPI's publication lag);
  - ZN, ZF and ZB held-contract roll dates and settle gaps (known issues of the dataset); IEF and TLT gaps;
  - each score's history: share long, short and flat; sign changes a year; longest run; the share of months with
    $D_m < 0$.
- **P4 events, regimes and change over time**, required:
  - the 10-year yield, DFF, $g_m$ and each score through the six rising-rate periods and the first hike of each cycle
    (dated by DFF: the first month its 126-session change turns above +0.25 after a fall);
  - the failure rows above;
  - **the per-period table** (§4a);
  - the scaled bond and each score's stream, cumulative, by decade.
- **P8 redundancy**, required:
  - correlation of $S^{\text{tr}}$ with the base book's trend score on IEF (G143 streams), and of each score with the
    others;
  - correlation of each score's stream with IDEA-049's duration-carry score and with the always-long bond;
  - correlation of $D_m$'s stream with SPY (from 1993).
- **P2 linear relation (beta ± NW SE)**: used, in `ten_year_follows_two` and for each score's stream on SPY and on the
  always-long bond.
- **P3 tails**: used. Each score's stream in the worst 10% of equity months against the rest: what a short side costs
  as a hedge (the `crash_cost_of_short` row).
- **P5 multi-asset rotation**: not used. One bond, a time-series card.
- **P6 futures curve**: used. ZN's calendar spread as its roll yield, beside the FRED carry $(y^{10} - y^{3m})/252$, to
  state the carry a short side pays.

## 4. P7 predictive looks (counted; at most 3)

Each look is one signal-ledger row in family `ts_momentum` (the seventh to the ninth rows of that family). The returns
are the FRED-built 10-year excess return scaled to 10% volatility, from the first month each score can be computed
(DGS2 from 1976-06 for P7-2) to 2021-12-31. The score is set at month-end $m$; the return is the next 21 sessions.

- P7-1: does $S^{\text{tr}}_m$ predict the scaled bond's next-month excess return, horizon 21 sessions, time_series
- P7-2: does $S^{\text{pp}}_m$ predict the scaled bond's next-month excess return, horizon 21 sessions, time_series
- P7-3: does $S^{\text{inf}}_m$ predict the scaled bond's next-month excess return, horizon 21 sessions, time_series

The policy-path look reads the same forecast error as IDEA-050's recorded FAIL (rates_curve, the ZQ strip, 2010 on);
it is counted here as a new look, and `eda.md` reports both families' counts beside it.

### 4a. The per-period table (part of each look; adds no look)

Each look's own stream $S_m R_{m+1}$, and the combined $D_m R_{m+1}$, is split by the six rising-rate periods and the
falling and flat months: per period, the stream's return, always long's return, the difference, and the share of the
period's months that the score was short. This splits returns the looks already read; it is not a further look.

## 5. What the EDA will recommend (fixed now; the lead decides)

**The guard's line, per score:** a score *works across the rising periods* only if (a) its stream beats always long in
at least 4 of the 6 periods, and (b) the sum of its gains over always long across the six stays positive with its best
period left out. A score that passes only through one period is reported as "one event" and does not count.

- **`spec`**: P7-1 has IC > 0 with a Newey-West t of at least 1.0, $S^{\text{tr}}$ passes the guard's line, and
  `fred_vs_futures` ≥ 0.90. The spec is then the card's sketch, unchanged: $D_m$ if P7-2 and P7-3 each have IC > 0 and
  pass the guard's line; otherwise the trend score alone (the others dropped, not re-tuned).
- **`narrow`**: P7-1 fails but P7-2 or P7-3 has IC > 0 with a Newey-West t of at least 1.0 and passes the guard's line;
  the spec is that score alone.
- **`close`**: no score has IC > 0 with a Newey-West t of at least 1.0 and passes the guard's line. A close goes through
  the failure review (G132) before the card is closed.
- With six rising periods, every count is a description, not a test; `eda.md` reports the number of periods (6) next to
  every count.

## 6. The book-level check (sandbox, train only; run once after the looks, whatever they show)

The DURATION family of IDEA-096's **R1** book (inverse volatility per family over five families, as built in
`../2026-12-16_ladder-r1-r2-r4/ladder.py`, walk-forward test years 2010 to 2021), in three forms:

- **(a) long only, as recorded:** the family at its inverse-volatility weight with the book's trend gate (cuts to zero);
- **(b) trend, long or short:** the family's weight multiplied by $S^{\text{tr}}_m$ instead of the gate;
- **(c) combined, long or short:** the family's weight multiplied by $D_m$ instead of the gate.

Everything else in the book is unchanged: the other families, the overlays, the 1.5x gross limit and the volatility
target. The scores are read on the FRED bond and applied to the family's ETFs (SHY, IEF, TLT, TIP) with the book's
next-open execution. Reported, for each form, in 2010 to 2021: Sharpe, CAGR, max drawdown, Calmar, monthly skew, beta to
SPY; the family's return in R-5 (2013) and R-6 (2015-18); and the book's return in March 2020 and in its three worst
drawdowns (the event-study skill), where a short duration family loses its hedge. Each form is one sandbox entry, not
counted as a trial (DX136); none is chosen for 2022 on by this check.

## 7. What is not done here

No 2022-or-later data for any purpose. No search over lookbacks, thresholds or weights. No new data. No spec, screen or
review. No subagents.
