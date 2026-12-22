# EDA plan — IDEA-070 Basket momentum pauses after a losing month

*Written 2026-12-02 (researcher etf-theme-xs, plan goal G19). Committed and pushed **before** any
data run (DX42, design §3a step 3). Anything added after the first data run goes into `eda.md`
marked post hoc, never back into this plan.*
*Not run under G20: the condition test's power at the card's prior is about 0.07, under the lead's
0.10 line, so the EDA waits for the lead (it would run only on the lead's word).*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7
predictive look reads the training period only, to 2021-12-31 (DX52).*
*Inputs: ETF bars (`ret` daily total return, `close` and `volume`) for the 77 equity ETFs of the
theme pool (the same set as IDEA-064, IDEA-066, IDEA-068 and IDEA-069), SPY among them; regime
states from `alpha_research/signals/regimes.py`. Sample: month-ends from 2001-02.*
*What was already seen before this plan (all on the card): the gate's states, runs and state
changes by period, its overlap with IDEA-066's bear state, and — disclosed as an uncounted look —
the lag-1 autocorrelation of the monthly momentum spread in training (0.14). IDEA-066's looks
(ledger rows 30 and 31) paired Y with forward returns in and out of the bear state.*

**Signals under study.**

- *Base Y:* the 12-1 momentum rank (`P.momentum_12_1` on the total-return index) across the 77
  names at each month-end.
- *Momentum spread* $F_t$: the equal-weight total return over the 21 sessions to $t$ of the top
  third by the previous month-end's Y minus the bottom third.
- *Gate* $G_t$: 1 if $F_t > 0$, else 0; one state for every name.
- *Comparison state:* IDEA-066's bear state (SPY's 504-session total return below zero).

## 1. Economic chain

- **Who:** trend-following flows into last year's winners move in waves; after a losing month
  for the spread they ease off, and the winners' trading volume falls back relative to the losers'.
- **Pressure:** a losing month for the spread often marks a turn in market leadership: it clusters
  after sharp moves in the market as a whole.
- **Trace:** the gate is its own state, not the bear state, and not a coin flip: off months come
  in runs.
- **Returns:** Y's IC is lower (negative) in the month after a losing spread month and higher after
  a winning one.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `winners_volume_eases_when_off` | who | Flows into winners ease after a losing spread month | Per month-end, the ratio of the top third's to the bottom third's mean 21-session dollar volume (by the previous month-end's Y), relative to its own 12-month average; mean at off month-ends against on month-ends, Newey-West $t$ (lag 12) | lower when off by 3% or more, $t \le -2$ | not lower when off (difference $\ge 0$) | descriptive |
| `off_months_follow_market_turns` | pressure | Losing spread months cluster at turns of the market | Share of off month-ends at which SPY's 21-session total return and its 63-session total return before that have opposite signs, against the same share at on month-ends | share higher when off by 10 points or more | share not higher when off | descriptive |
| `gate_is_its_own_state` | trace | The gate is neither the bear state nor noise | The phi coefficient of the off state with IDEA-066's bear state, and the mean run length of the off state against the 2.0 of a fair coin, to 2025-09-30 | phi below 0.3 and mean off run 1.5 or more | phi 0.6 or more (it is the bear state) | descriptive |
| `p7_y_ic_gate_off` | returns | Y ranks the next month's returns badly after a losing spread month (P7-1) | `predictive.run_look`: Y at off month-ends against the next 21-session total return, cross-sectional rank IC, training period only (to 2021-12-31) | mean rank IC below 0 | mean rank IC at or above Y's on-state IC | predictive |
| `p7_y_ic_gate_on` | returns | Y ranks well after a winning spread month (P7-2) | `predictive.run_look`: Y at on month-ends, same target, training period only | mean rank IC above 0.024 | mean rank IC $\le 0$ | predictive |
| `gate_flips_more_in_high_vol` | failure:high_vol | In choppy markets the sign flips at random | State changes per month-end inside `high_vol` against outside | more changes inside by 0.1 per month or more | not more inside (difference $\le 0$) | descriptive |
| `off_in_the_bear_rebound` | failure:equity_bear | After a bear market the rebound keeps the gate off, the state IDEA-066 covers | Share of `equity_bear` month-ends with the gate off against the share outside | higher inside by 10 points or more | not higher inside (difference $\le 0$): the condition does not bite here | descriptive |
| `gate_flips_more_after_2021` | failure:post_2021 | Factor-timing trade makes the state noisier since publication | State changes per month-end over `post_2021` month-ends to 2025-09-30 against before | more changes after by 0.05 per month or more | not more after (difference $\le 0$): the condition does not bite here | descriptive |

How the EDA's verdict on the card is read (fixed here): the mechanism is **supported** if the who
row and the pressure row hold; **not supported** if both are refuted. The card is **settled without
a trial** if P7-1 is at or above P7-2. A supported card goes to `lead prior` with `n_trials` 7 (the
four `xs_momentum` looks, this EDA's two and the test) before any condition spec, and only on a
trial slot from the research lead. This EDA writes and runs no spec.

## 3. Standard panels

- **P1 signal and input audit** — required: coverage, interior gaps and duplicates of the 77 ETFs'
  returns and volumes; names per month-end; the distribution and ACF of $F_t$ (the ACF of the
  spread is the uncounted value already disclosed on the card, shown, not tested).
- **P4 events, regimes and change over time** — required: the owner's event list (anchors verified
  first); gate states by regime (`equity_bear`, `high_vol`, `low_vol`, `vol_spike`, `post_2021`);
  12-month rolling share of off months with CUSUM.
- **P8 redundancy** — required: `redundancy` of the gate against the bear state, `high_vol` and
  SPY's 21-session return sign.
- **P2 linear relation** — not used: the gate is a state, read through the P7 looks only.
- **P3 tails** — not used: the thesis names no tail.
- **P5 multi-asset rotation** — not used: the gate is one state for the market; the base Y is
  12-1 momentum, already studied in IDEA-064.
- **P6 futures curve** — not used: ETFs only.

## 4. P7 predictive looks (counted; at most 3)

- P7-1: does the 12-1 momentum rank across the theme pool's 77 equity ETFs predict the next month's total return at month-ends when the momentum spread (top third minus bottom third) lost over the past 21 sessions, mean rank IC, horizon 21 sessions, cross_sectional
- P7-2: does the same rank predict the next month's total return at month-ends when the momentum spread gained over the past 21 sessions, mean rank IC, horizon 21 sessions, cross_sectional

Two looks, not three: each is a row in family `xs_momentum`, which already holds four looks.

## 5. Not covered

- A gate that scales Y rather than switching it off, and other lookbacks of the spread (3 or 12
  months), are not read: each would be another variant.
- Whether the turn in leadership is driven by flows or by news cannot be split with prices and
  volumes alone.

## Amendment 2026-12-23 (before any data run)

*Researcher session rf-team-g160-bond-state (G270, lead's plan of 2026-12-22). Committed and pushed before any data was
read for this EDA.*

1. **No longer apply (DX165):** the "not run under G20" lines at the top, the power figures and the `lead prior` step.
   A supported card goes to the research lead, who decides on a trial by its economic sense. Rows, looks, order and the
   reading rule are unchanged.
2. **Family count.** `xs_momentum` holds eight recorded looks, not four. The two looks here use the ledger as it is.
3. **t-values** of month-end series use the lag in rows (`nw_lag`, G238): 1 for a 21-session label.
4. **Each look is read once.** The difference between on and off is the number that matters. It is computed from the two
   recorded monthly IC series only: one regression of the month's IC on an off indicator over all training month-ends
   that have an IC, Newey-West lag 1, with the two group means checked to equal the recorded ones. No other read of a
   later return, and no curve of a gated book.
5. **P1's autocorrelation of $F_t$ is not computed.** It pairs the gate's input with a later month. The page quotes the
   value already on the card (0.14, training, counted as one look by the lead's ruling).

**Definitions fixed now** (the plan left them open):

- *Universe:* the 77 tickers of IDEA-068's theme pool (`linked.UNIVERSE`), the set IDEA-069 used.
- *Month-end:* the last session of each calendar month, from 2001-02 to 2025-09.
- *Thirds at month-end m:* names that have $Y$ at $m-1$ and 21 sessions of returns to $m$, at least 15 of them; top and
  bottom are $\lfloor n/3 \rfloor$ names by $Y_{m-1}$. $F_m$ is the difference of the two equal-weight means of the
  21-session total return to $m$. $G_m = 1$ if $F_m > 0$.
- *The market's past year* (first chart): SPY's total return over the window that formed the thirds (12-1 at $m-1$),
  up if above zero. The month is SPY's 21-session total return to $m$.
- *Volume row:* each name's 21-session mean of close × volume; the ratio of the top third's mean to the bottom third's
  mean, divided by the mean of that ratio over the 12 earlier month-ends, minus 1.
- *Turn row:* SPY's 21-session return to $m$ against its return over the 63 sessions before those 21.
- *State changes:* $G_m \ne G_{m-1}$, counted at $m$ and assigned to the regime state at $m$.
