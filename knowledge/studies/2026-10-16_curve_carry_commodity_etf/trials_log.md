# Trials log — curve carry vs commodity ETFs

Created 2026-10-16. Running list of **every** signal variant, parameter and test
specification scored against outcome data in this study. If the idea moves to
`alpha_research/`, this list is the honest basis for the manifest's `n_trials` and
the DSR gate.

Data window for every trial: futures sessions 2010-06-07 → 2025-03-25, ETF closes
≤ 2025-03-25, rebalance dates 2010-06-30 → 2025-01-31 (last outcome month Feb 2025).
Nothing after 2025-03-25 was loaded.

## Pre-declared before any signal-conditional statistic

These were fixed on 2026-10-16 after building the curve picker. At that point only selection
mechanics had been looked at, plus the unconditional mean return of each ETF (printed while
debugging the panel).

| Item | Primary choice | Why |
|---|---|---|
| Signal | $C_t = (\ln F_1 - \ln F_2)\cdot 365/(T_2-T_1)$, positive = backwardation | Standard annualised front carry |
| F1 / F2 | nearest *active* eligible contract / next active after it. Fallback: next eligible; if F1 is the last loaded contract, the eligible one before it | FUT-KI-4: rank alone picks illiquid serials |
| Active | lagged OI $\ge 10\%$ of the root's max lagged OI that session | OI publishes T+1, so it is joined as of availability |
| Eligible | settle > 0, not theoretical, days to expiry > MIN_DTE: CL/NG 7, ZC/ZS/ZW 20, HG/GC 35 | FUT-KI-3 (roll before expiry), and keeps delivery-period months out |
| Signal timing | last session whose settles were all known **strictly before** the rebalance day | ETF trades at the close of $M$, before $M$'s settle is published |
| Horizon | month-end to month-end, non-overlapping | task spec |
| Primary target | ETF excess log return $xr_{t+1} = r^{ETF}_{t+1} - r^f_{t+1}$ | "does carry predict next-month returns" |
| Mechanism target | roll component $R_{t+1} = r^{ETF}_{t+1} - \Delta\ln F^{CM30}_{t+1} - r^f_{t+1}$ (no $r^f$ for GLD) | "does carry explain roll drag" |
| Tests | Pearson IC, Spearman rank IC, OLS $\beta$ with Newey–West HAC t (lag $\lfloor 4(n/100)^{2/9}\rfloor$), sub-period rank-IC sign | task spec |
| Timing rule | long next month if $C_t > 0$, else T-bills, gross | task spec |

## Trial register

Each row is a distinct signal × parameter set scored against returns. The
mechanism checks (carry → roll) are listed too, because they ran on the same outcome
data. Results are the HAC t on `xr` unless stated.

| # | Family | Signal / spec | Scored on | Outcome (xr) |
|---|---|---|---|---|
| 1 | primary | `carry` — nearest-active, α = 0.10, MIN_DTE table | xr, r_fut, spot, roll, roll_fut | all 8 \|t\| < 1.6 |
| 2 | primary | `d_carry` — 1-month change of #1 | xr, roll | USL 4.9, USO 3.1 (both 1.6 ex-2020H1), UNG −2.8 |
| 3 | variant | `carry_maxoi` — F1 = max-OI, F2 = max-OI after F1 | xr, roll | UNG −2.3, rest \|t\| < 1.6 |
| 4 | variant | `carry_rank` — naive rank 0 vs rank 1 (FUT-KI-4 illustration) | xr, roll | GLD −2.5, rest \|t\| < 1.6 |
| 5 | variant | `carry_slope` — −OLS slope of ln F on tenor, all eligible contracts | xr, roll | UNG −3.6, rest \|t\| < 1.7 |
| 6 | variant | `carry_sa` — #1 minus prior-years mean of the same calendar month (≥ 3 yrs) | xr, roll | all \|t\| < 1.7 |
| 7 | robustness | #1 with α = 0.25 | xr, roll | all \|t\| < 1.6 |
| 8 | robustness | #1 with MIN_DTE + 10 days on every root | xr, roll | identical to #1 at month-end |
| 9 | robustness | decomposition with a 60-day CM spot proxy (`roll60`) | roll60 | mechanism only (t 4.0–16.6) |
| 10a | pooled | #1 pooled across USO, UNG, CPER, CORN, SOYB, WEAT, no fixed effects, month-clustered SE | xr, roll | β −0.07, t −0.3 |
| 10b | pooled | as 10a with ETF fixed effects | xr, roll | β −0.18, t −0.6, CI −0.73…0.38 |
| 11 | cross-section | long-only top-2 of the 6 by #1, equal weight, vs equal-weight all 6; monthly cross-sectional rank IC | xr | IC 0.014 (t 0.36); spread t −0.24 |
| 12 | timing | long if $C_t > 0$ else T-bills, per ETF (plus exposure-matched benchmark and Welch long-vs-flat test as diagnostics) | xr | Welch t −1.8…+1.5 |
| 13 | timing | long if $C_t >$ trailing 36-month median of own $C$ (min 12 obs) | xr | beats B&H CAGR on 4 of 8 (USO, UNG, SOYB, WEAT), no pattern |
| — | diagnostic | 2020 H1 exclusion (rebalance 2020-02 → 2020-06) for #1 and #2 | xr | see #2 |

## Count for `n_trials`

- **Specification families:** 14 (rows 1–13, with 10 split into a and b).
- **Return-target evaluations:**
  - per-ETF signal grid: 6 × 8 = 48
  - picker robustness: 2 × 8 = 16
  - pooled: 2
  - cross-section: 2
  - timing rules: 2 × 8 = 16
  - **total ≈ 84**

**Recommendation.** If any follow-up picks one ETF / signal combination *out of this grid*,
declare `n_trials ≥ 84`. If it is a newly designed, pre-registered test (e.g. a broad-universe
cross-sectional carry on futures, ETF as the execution leg), declare at least the 14 families
explored here plus its own variants.

## Not tried (and why)

- 12-month (F1 vs F13) seasonal-neutral carry: the lake holds only 6 CL/NG and 4 grain/metal
  ranks, so F13 is not available.
- Cross-sectional long/short: the compliance setup is long/flat ETFs only.
- Any net-of-cost version: gross only, by task scope.
- Horizons other than one month: task scope. Adding them would add trials.
