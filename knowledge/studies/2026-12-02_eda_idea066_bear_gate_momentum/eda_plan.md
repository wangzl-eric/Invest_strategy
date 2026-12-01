# EDA plan — IDEA-066 A bear-state gate on basket momentum

*Written 2026-12-02 (researcher etf-theme-xs, plan goal G11). Committed and pushed **before** any
data run (DX42, design §3a step 3). Anything added after the first data run goes into `eda.md`
marked post hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7
predictive look reads the training period only, to 2021-12-31 (DX52).*
*Inputs: ETF bars (`close` as traded, `ret` daily total return) for the 77 equity ETFs of the theme
pool (`config/universe/core_etfs.yaml`: every pick outside the 17 bond and 10 commodity buckets and
the two cash ETFs, the same set as IDEA-064), SPY among them; regime states from
`alpha_research/signals/regimes.py`. Sample: from the first month-end at which a name has 252
sessions of prices (22 names in 2001, 32 in 2002, 59 in 2010, all 77 from 2018), and for the gate
from the first month-end with 504 sessions of SPY (2002-01).*
*What was already seen before this plan (all on the card, none paired with a return ahead): the
month-end rank correlation of 12-1 momentum with inverse volatility (mean 0.097 to 2021-12-31), and
the gate's off months (46 of 240 to 2021-12-31: 2002-01 to 2003-09, 2003-11, 2008-09 to 2010-08;
2023-10 later). The IDEA-064 EDA read the same ETFs' nearness rank, its betas by regime and two P7
looks of nearness (ledger rows 28 and 29); no momentum score has been paired with a forward return.*

**Signals under study.**

- *Momentum* (the base Y): $M_{i,t} = TR_{i,t-21} / TR_{i,t-252} - 1$, with $TR$ the total-return
  index built from the daily total return (`P.momentum_12_1`, as the screen's baseline builds it),
  ranked across the names alive at each month-end (last session of the month) and scaled to
  $[0, 1]$. Top third and bottom third are the winners and the losers.
- *The gate* (the conditioner X): the bear state of Daniel & Moskowitz, $B_t = 1$ when SPY's total
  return over the prior 504 sessions, $TR_{SPY,t} / TR_{SPY,t-504} - 1$, is below zero, read at the
  close of month-end $t$; the gate is $1 - B_t$, one value for every name.
- *Comparison scores:* inverse 63-session volatility and the trailing 252-session beta to SPY
  (as in IDEA-064's checks).

## 1. Economic chain

- **Who:** momentum followers hold last year's winners and avoid last year's losers in every
  state; in a bear state the winners are the baskets that fell least (defensive, low beta) and the
  losers the ones that fell most (high beta). They pay in the rebound; the holder of the beaten-down
  baskets is paid.
- **Pressure:** in a bear state the momentum rank therefore carries a large negative bet on the
  market: the winners' beta sits well below the losers', much more so than outside the bear state.
- **Trace:** the gate is a slow, ex-ante state (spells of many months, read from past prices only),
  and the momentum rank itself is slow enough for a monthly rebalance and the 30-day hold, so a
  monthly gate on a monthly rank is a coherent design.
- **Returns:** inside the bear state the momentum rank's IC over the next month is negative (the
  rebound hurts it); outside, the rank earns a positive IC that the gate keeps.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `winners_defensive_in_the_bear_state` | who | In a bear state last year's winners are the low-beta baskets and the losers the high-beta ones | Month-end mean trailing 252-session beta to SPY of the momentum top third and bottom third, inside the bear state ($B_t = 1$) and outside | top third's beta below the bottom third's inside the bear state | the top third's beta is not below the bottom third's inside (gap $\ge 0$) | descriptive |
| `bet_on_the_market_turns_in_the_bear_state` | pressure | The rank's market bet is much more negative inside the bear state than outside | Month-end top-third-minus-bottom-third beta gap, inside minus outside, with a Newey-West $t$ (lag 6) on the monthly gap series regressed on $B_t$ | the gap inside lower than outside by 0.2 or more, $t \le -2$ | the difference is above $-0.1$ (the bet does not turn) | descriptive |
| `gate_is_slow_and_ex_ante` | trace | The gate is a slow state, not a flicker | Number of gate-off spells, their lengths in month-ends, and the share of month-ends where the state changes; to 2021-12-31 and to 2025-09-30 | spells of 6 month-ends or more hold 90% or more of the off months | under half of the off months sit in spells of 6 or more | descriptive |
| `momentum_rank_persists` | trace | The base rank is slow enough for a monthly rebalance and the 30-day hold | Month-end rank autocorrelation of $M$ at 1, 3 and 6 months; share of the top third still in it a month later (P5 `rank_persistence`) | 1-month autocorrelation 0.7 or more; 70% or more of the top third kept | 1-month autocorrelation below 0.4, or under half of the top third kept | descriptive |
| `p7_rank_ic_in_the_bear_state` | returns | Inside the bear state the momentum rank predicts the next month's return with the wrong sign (P7-1) | `predictive.run_look`: the month-end momentum rank on bear-state month-ends only (other month-ends left out), against the next 21-session total return, cross-sectional rank IC, training period only (to 2021-12-31) | mean rank IC negative, about −0.04 | mean rank IC $\ge 0$: the gate would switch off a rank that still works | predictive |
| `p7_rank_ic_outside` | returns | Outside the bear state the rank earns something the gate keeps (P7-2) | `predictive.run_look`: the same rank on month-ends outside the bear state only, same target, training period only | mean rank IC positive | mean rank IC $\le 0$: a gate on a rank that earns nothing outside the bear state is not worth a trial | predictive |
| `fast_crash_escapes_the_gate` | failure:vol_spike | A fast crash inside two years leaves the gate on | Share of `vol_spike` month-ends at which the gate is on; dates listed; the top-minus-bottom beta gap in those month-ends | the gate is on in most `vol_spike` month-ends (2020-03 among them) | the gate is off in most `vol_spike` month-ends (the condition does not bite here) | descriptive |
| `gate_gives_up_the_down_leg` | failure:equity_drawdown | Part of the off months fall while the market is still falling, where momentum pays | Share of gate-off month-ends inside `equity_drawdown` at which SPY's trailing 63-session total return is negative (the down leg, read from past prices only) | a quarter or more of the off months | under a tenth (the gate turns off only after the trough) | descriptive |
| `losers_beta_balloons` | failure:not measurable | The losers' beta rises in a bear state (the mechanism needs it; for baskets it may not) | Month-end mean trailing beta of the bottom third, inside the bear state against outside | higher inside by 0.2 or more | not higher by 0.1 (diversified baskets do not lever up) | descriptive |
| `crash_pattern_after_2021` | failure:post_2021 | After 2021 the turn may be traded away | Count of gate-off month-ends inside `post_2021` to 2025-09-30, and the top-minus-bottom beta gap in them | few months (1 expected: 2023-10); the condition cannot be read from so few | — (with fewer than 6 off months the row is reported as undecided by construction) | descriptive |

How the EDA's verdict on the card is read (fixed here): the mechanism is **supported** if the who
row and the pressure row hold; **not supported** if both are refuted. The card is **settled
without a trial** if P7-1 is $\ge 0$ (the rank does not turn in the bear state, so the gate can only
cost) or P7-2 is $\le 0$ (the base rank earns nothing to keep). A supported card still goes to
`lead prior` with honest `n_trials` before any spec runs (the family `xs_momentum` then holds
IDEA-064's two looks, this EDA's two and the conditional test: 5), and only on a trial slot from the
research lead; this EDA writes and runs no spec. The conditional test's delta IC is about the share
of off dates times minus P7-1; the EDA reports that product next to the card's prior (0.008).

## 3. Standard panels

- **P1 signal and input audit** — required: coverage and survivorship of the 77 ETFs and of SPY's
  total-return index (first and last price, interior gaps, duplicates); the distribution and ACF of
  the cross-sectional dispersion of $M$; the gate's month-ends listed.
- **P4 events, regimes and change over time** — required: the owner's event list (anchors verified
  first); the top-minus-bottom beta gap and the dispersion of $M$ by regime (`equity_bear`,
  `bear_rebound`, `equity_drawdown`, `vol_spike`, `high_vol`, `low_vol`, `post_2021`) and by gate
  state; 252-session rolling mean of the beta gap with CUSUM.
- **P8 redundancy** — required: `redundancy` of the momentum rank against inverse volatility and
  beta (the screen's other baselines plus beta), and the overlap of the gate with `equity_bear`,
  `equity_drawdown` and `bear_rebound` (share of month-ends in each pair of states).
- **P2 linear relation** — not used: the card is a gate on a cross-sectional rank; its relation to
  the market is read through the winners' and losers' betas (rows 1, 2 and 9).
- **P3 tails** — not used: the tail named by the thesis (the rebound) is read through the beta gap
  by state; a tail beta of returns ahead would be a predictive look beyond the two declared.
- **P5 multi-asset rotation** — used: rank persistence of $M$ (`momentum_rank_persists`).
  `tercile_spread` is not used on forward returns: that would be a predictive look beyond the two
  declared.
- **P6 futures curve** — not used: ETFs only.

## 4. P7 predictive looks (counted; at most 3)

- P7-1: does the month-end 12-1 momentum rank across the theme pool's equity ETFs predict the next month's total return with a negative sign inside the bear state (SPY's 504-session total return below zero), mean rank IC on bear-state month-ends only, horizon 21 sessions, cross_sectional
- P7-2: does the same rank predict the next month's total return outside the bear state, mean rank IC on the other month-ends only, horizon 21 sessions, cross_sectional

Two looks, not three: each is a row in family `xs_momentum`, which already holds IDEA-064's two
looks, and each lowers the conditional test's power (read at `n_trials` 3 on the card; the family
would hold five rows with the test). A third look (the delta IC itself) is the product of the two
and adds nothing a decision needs.

## 5. Not covered

- The paper's other half, scaling by the momentum book's own forecast variance, is a second gate and
  a new variant; it is not read here.
- Whether the turn sits in the rank's beta (the rebound) or in something else cannot be split with
  two looks; the beta rows describe the bet, the looks only its sign.
- A longer history of the same baskets (country and sector indices before the ETFs listed) would add
  bear spells; none is in the lake.
