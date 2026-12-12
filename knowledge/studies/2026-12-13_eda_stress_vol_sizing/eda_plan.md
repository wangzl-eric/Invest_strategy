# EDA plan — IDEA-090 sizing credit, EM debt and TIPS on a stress volatility

*Design only, not run. Written 2026-12-13 by researcher ml-lit-basis (lead goal G114, theme base-book). G114 asks for
the card and this plan; the EDA itself waits for its own goal.*
*Commit this file **before** running any data (DX42, design §3a step 3). Anything added after the first data run goes
into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. No P7 look is planned (§4);
if one were added it would read the training period only, to 2021-12-31 (DX52).*

No value of this card's stress volatility, and no return of a book sized on it, was computed before this commit. What
was already known is listed in §7.

## 1. Economic chain

- **Who:** funds that promise cash every day against bonds that take days to sell (investment-grade, high-yield,
  EM-debt and TIPS funds), and borrowers who must meet margin calls. In calm months few of them need to sell.
- **Pressure:** when many want cash at once there is no bid, and the price falls until somebody with spare cash buys.
  The funds' volatility jumps to several times its recent level.
- **Trace:**
  - (a) The recent number cannot show it. The jump comes after calm, so a book that sizes on the last 63 sessions owns
    the most just before it.
  - (b) The fund's own worst stretch so far is a better guide: most later months stay below it.
  - (c) A rule built on that worst stretch is a standing cut of the four funds, not a timing rule.
- **Returns:** for the stress they carry, the four do not pay more than stocks or Treasuries. A book that sizes them on
  the stress therefore gives up little.

## 2. Implications

The four funds are LQD, HYG, EMB and TIP. The liquid comparison is SPY, IEF and GLD. $J$, $\sigma$, $S$ and $g$ are
defined in §5. February to April 2020 is left out of every check and shown beside it.

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `who_trade_in_stress` | who | Holders rush to trade the four when the jump comes | For each fund, the 5% of months with the largest $J$: mean daily dollar volume in that month over its median of the 63 sessions before; the same ratio in all other months. Volume has a buyer for every seller, so this is weak evidence of forced selling | at least 1.5 in three of the four; about 1 in other months | under 1.2 in two or more | descriptive |
| `pressure_jump_is_theirs` | pressure | The volatility of the four jumps by more than that of liquid assets | 95th percentile of $J$ over all month-ends, per fund; median of the four against median of SPY, IEF and GLD. Volatility only, no return | the four at least 1.25 times the liquid three | the four at or below the liquid three | descriptive |
| `trace_calm_hides_it` | trace | The calmer the last quarter, the larger the surprise, and more so for the four | Rank correlation across month-ends between $\sigma_t$ over its own expanding median and $J_t$, per fund. Every asset's volatility pulls back to normal, so the liquid three are the yardstick | negative in all four, and more negative than the median of the liquid three in three of them | not more negative than the liquid three in two or more | descriptive |
| `trace_peak_covers` | trace | The worst stretch so far covers most later months | Month-ends from 2009-01: share at which the volatility of the next 21 sessions stays at or below $S_t$; the same share for $\sigma_t$ beside it; every exceedance listed with its date | 98% or more, against 50 to 65% for $\sigma_t$ | under 95% | descriptive |
| `trace_longer_memory` | trace | Autumn 2008 was not beyond memory for credit; only the funds were too young to remember | Baa yield (FRED BAA10Y plus DGS10, daily from 1986): highest 63-session volatility of its daily change up to 2008-08-29, over its volatility from 2008-09-15 to 2008-10-31. The same ratio on LQD's own record (from 2002). No such series exists in the lake for EM debt or TIPS | at least 0.5 on the long record, under 0.5 on LQD's own | under 0.5 on the long record: no memory would have helped | descriptive |
| `trace_standing_cut` | trace | The rule is a standing cut, not a timing rule | $g$ per fund at month-ends from 2008-12: mean, quartiles, share of months below 0.5; share of its variance that a constant explains | mean at or below 0.5 | mean at or above 0.8: the rule does almost nothing | descriptive |
| `returns_paid_for_stress` | returns | For the stress they carry the four pay no more than stocks or Treasuries | Mean excess return 2008-01 to 2025-09 over $S$ at the end of the window, one number per fund, beside the usual Sharpe ratio. An average over all months, not grouped by the rule | the median of the four below SPY | the median of the four above SPY by a quarter or more: then the calm size was paid for | descriptive |
| `fail_first_run` | failure:`vol_spike` | A fund's first run finds nothing in its memory | Per fund: age on 2008-09-15, $S$ known on 2008-08-29, and the volatility of 2008-09-15 to 2008-10-31 | $S$ far below what came | — (reported) | descriptive |
| `fail_rate_shock` | failure:`rates_rising` | In a rate shock volatility does not jump, so a stress volatility measures the wrong thing | Median $J$ of the four at month-ends inside `rates_rising` and outside it | about the same inside and outside | — (reported) | descriptive |
| `fail_long_calm` | failure:`low_vol` | In long calm markets the rule holds the least and gives up the carry for years | Mean $g$ inside and outside `low_vol`; the longest run of months with $g$ below 0.5 in all four | lowest inside `low_vol`; runs of years | — (reported) | descriptive |
| `fail_backstop` | failure:`qe_expanding` | When the central bank buys, a run ends sooner and the old peak overstates the risk | After each jump ($J$ at or above 2): sessions until the 10-session volatility is back under 1.5 times $\sigma_t$, inside and outside `qe_expanding` | shorter inside | — (reported) | descriptive |

**Points the card must settle** (descriptive):

| check | question | method | what decides |
|---|---|---|---|
| `coverage` | Do the inputs cover the window? | First and last date of the seven ETFs, SGOV, BIL, BAA10Y, DGS10, DTB3; the first month-end with $S$ for each fund | reported |
| `rest_of_book` | What fills the space the four leave? | Risk-parity weights of the core (§5) before and after the rule, and each sleeve's share of the book's forecast risk. Weights and trailing covariances only, no return | reported: if the stock sleeve goes from a fifth to more than a third of the risk, the card says so |
| `overlap_with_gate` | Is anything left for the VIX-curve gate on the same four funds (goal G118)? | Weight of the four after the rule, median over months | reported |
| `power_measured` | Pass probability at the unit of analysis | §6 | §6 |

## 3. Standard panels

- **P1 signal and input audit** — required. Coverage; the distribution of $\sigma$, $S$, $J$ and $g$ per fund.
- **P4 events, regimes and change over time** — required. $\sigma$ and $S$ per fund over time, with every month of
  $J \ge 2$ marked and named where a cause can be named; mean $g$ by year.
- **P8 redundancy** — required. Correlation of $g$ with the recorded two-speed volatility ratio (`vol_blend_ratio`,
  IDEA-048), the realised-volatility stress state (`rv_stress`), VIX, and the recorded book's trend gate on the same
  funds. Levels only, no return.
- **P3 tails** — used. Exceedance correlation and tail beta of the four with SPY and with IEF. The claim is about what
  happens in the tail, and these say whether the four add a bet there or repeat one.
- **P2 linear relation** — not used. The card makes no claim that the rule forecasts a return.
- **P5 multi-asset rotation, P6 futures curve** — not used. Nothing is ranked and there is no curve.

## 4. P7 predictive looks (counted; at most 3)

- none

The claim is about risk, which the checks above read without any return after the signal. The return of the resized
book belongs to one recorded test; a look here would raise `n_trials` and lower the pass probability of that test.

## 5. Fixed definitions (before any data)

- **Volatility the book sizes on:** $\sigma_{i,t}$, the annualised standard deviation of fund $i$'s daily total return
  over the 63 sessions to $t$, as `inverse_vol_sleeve` computes it.
- **Stress volatility:** $S_{i,t} = \max_{s \le t} \sigma_{i,s}$, from the fund's first full 63 sessions. It uses the
  book's own window and no new number, and it can only rise. It is the sizing version of what the Basel
  rules of 2009 ask of banks: risk measured on a year of stress beside risk measured on the last year.
- **The rule:** at each monthly rebalance, for the four funds only,
  $$w'_{i,t} = g_{i,t} \cdot w_{i,t}, \qquad g_{i,t} = \frac{\sigma_{i,t}}{S_{i,t}} \le 1 .$$
  The money taken out goes to SGOV or BIL. Nothing else is raised and nothing is borrowed.
  - *In plain words:* each of the four is held as if it were always as volatile as in its own worst quarter so far.
  - *Why the cut is applied to the final weight:* TIP is alone in its sleeve, so a different volatility inside the
    sleeve would change nothing, and the split across sleeves uses a separate 252-session covariance.
- **Jump ratio:** $J_{i,t}$, the volatility of the 21 sessions after $t$ over $\sigma_{i,t}$. 1 means the last quarter
  was a good guide.
- **Months:** month-ends from the first with 63 sessions of EMB (March 2008) to the last with 21 sessions before the
  cutoff.
- **Discovery window:** February to April 2020. The idea came from it, so it supports nothing.
- **Core for `rest_of_book` and for a later test:** the recorded risk-parity core of `cond_vol_blend_track_a_rp` (18
  ETFs, five sleeves, 63 and 252 sessions) without CPER. CPER starts in November 2011, and the conditional test opens
  its window only when every ETF is held, which would cut it to 2012 onward.
- **Data:** `yfinance/bars/etf_us/1d` and FRED (BAA10Y, DGS10, DTB3, VIXCLS) through
  `alpha_research.quant_data.research.check_verified` and the point-in-time layer; regimes from
  `alpha_research/signals/regimes.py`.

## 6. Power at the unit of analysis

**Unit:** the 60/40's crisis months (the worst tenth of its calendar months), one paired difference per month: the
core with the rule minus the core without it, both at the same volatility. This is what `signals condition` reads.

**Count.** The list of G95 has 27 such months from 2003-08 to 2025-09. From November 2008, when the four first have a
stress to remember, it has 23, and 21 without February and March 2020, in 15 episodes. Drawn again on a window from
2009-01 to 2025-03 the worst tenth is 20 months, 18 without those two. The plan uses 18.

**Pass probability.** One-sided paired $t$, pass at BH $p \le 0.067$ with `n_trials` 2 (the spec, and the reading of
the eleven stretches that suggested it), so $p \le 0.0335$ and $t \ge 1.96$ at $n = 18$:

| true $d$ (mean over standard deviation of the monthly difference) | 0.05 | 0.10 | **0.15** | 0.20 | 0.30 | 0.35 |
|---|---|---|---|---|---|---|
| pass probability, 18 months | 0.052 | 0.077 | **0.110** | 0.153 | 0.267 | 0.337 |
| pass probability, 21 months | 0.053 | 0.082 | **0.120** | 0.170 | 0.303 | 0.384 |

The prior is $d = 0.15$ (the card gives the sources), so **0.11**: just above the line of 0.10 that holds since
2026-12-13 (DX130). At $d = 0.10$ it is below. My judgment of $d$, not any data, puts it on one side or the other.

`power_measured` recomputes the same formula with the counted $n$.

**What this test cannot show.** The four have lived through two runs for cash. March 2020 is where the idea comes from.
In autumn 2008 the funds were nine months (EMB) to six years (LQD) old and had no run behind them, so the rule would
have changed little. Crisis months other than these tell us whether holding less of the four is a better book in
ordinary bad months. They do not tell us whether the rule works in a run.

**Recommendation rule, fixed now:**

1. `close` if `pressure_jump_is_theirs` or `trace_peak_covers` is refuted: then the stress volatility is not a better
   number than the recent one.
2. No `spec` while the measured pass probability is under 0.10.
3. `conditioner` if both checks hold and the probability is under 0.10. The rule then stays on the card. Whether the
   base book uses it would be a design choice, made on the economic argument before the book's first run and counted
   as a trial of the book, not a result of a test.

## 7. What was known before this plan (prior looks)

- **The eleven stretches of the recorded base book** (`alpha_research/research/strategies/base_book_v1/episodes/`,
  goal G114), which I read and charted: the volatility the book sized on against what came, for its largest losers.
  - 2 March 2020 against 9 to 18 March: TIP 3.9% to 19.3%, LQD 4.6% to 47.4%, EMB 4.6% to 67.5%. TLT, a liquid fund,
    went from 13.5% to 73.0%, so the jump was not only theirs.
  - 2 September 2008 against 15 September to 31 October: TIP 8.0% to 17.1%, LQD 6.6% to 51.2%, EMB 3.6% to 43.7%, and
    IEF 7.3% to 13.2%.
  - In the five rate shocks the volatility of the holdings was 0.8 to 1.3 times the number used.
  - TIP was the largest loser in 7 of the 11, at 14 to 23% of the book.
- **The four funds' weights in the new book's core** (no trend gate, 2.1% volatility target; weights only, computed
  around the two runs for the plan of IDEA-091): TIP 15.6%, LQD 4.4%, EMB 4.5% and HYG 3.8% at the end of February 2020,
  28% of the book together. One month later they were at 11% together, because the one-year risk window had cut the
  whole core from 71% to 31% invested.
- **The lead's notes of 2026-12-12** on March 2020 day by day, on VIX and the Baa spread in nine named episodes, and on
  which assets fall together on the book's worst days.
- **Recorded trials nearby, all FAIL:** the two-speed volatility estimate on this same core (Sharpe, $t$ −1.64), the
  realised-volatility gate and the VIX-curve gate on an equity book (crisis-month $t$ 0.40 and 0.48).
- **Goal G118's three counted looks** on the VIX-curve gate for the same four funds (ledger rows 52 to 54): undecided,
  refuted, undecided.
- **Start dates only** (no values read): BAA10Y 1986-01-02, DGS10 1962-01-02; the ICE BofA spread series in the lake
  start on 2023-11-28 and cannot be used.

## 8. Not in this EDA

- **Another stress number** (a long-run average volatility, a worst month, a liquidity horizon from bank rules). Each
  would be its own variant and its own trial.
- **The resized book's own return curve.** It comes with a recorded test, not before.
- **Whether TIPS belong in the Treasury sleeve.** That is a separate design question of the base book.
- **Older histories.** Credit, EM debt and TIPS returns through a run before 2007 are what a test of the claim itself
  needs. They are not in the lake and the card names them on its `blocked by:` line. Nothing is substituted here.
