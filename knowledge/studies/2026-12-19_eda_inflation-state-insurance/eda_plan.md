# EDA plan — IDEA-104 inflation-state-insurance (G168)

*Written 2026-12-19 by researcher session rf-team-g160-bond-state, before any data run (DX42; DX106, a risk card).
Anything added after the first data run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30 at most. This plan
reads to 2021-12-31 everywhere, the train end, so that nothing of the 2022 bond crash enters before IDEA-104's
single 2022+ run. A P7 look reads the training period only, to 2021-12-31 (DX52).*

## Known facts, disclosed before any run

- **The card is derived after results.** H1 was written after G160's failure review
  (`knowledge/studies/2026-12-19_sandbox_bond-state/`). Already read there:
  - the US 1963–2021 60/40 proxy with H1, `D_12_A` and plain
  - the 36-month correlation by decade, and the overlay gains by state, for Germany, the UK and Japan
- So **US, DE, UK and JP numbers in this EDA are description only.** They are re-reads or new cuts of data already
  summarised; none of them is independent evidence.
- **The independent evidence is the P7 looks** on markets not read before (§4).
- **2022 is not read.** It is a positive-correlation inflation year with a bond crash everyone knows about (card
  IDEA-104, "The 2022 caveat").

## 0. Objects and definitions

Unchanged from G160; the code is imported, not copied.

- **US sleeve:** G157's 10-year constant-maturity excess return from FRED DGS10, DTB3 (daily, point in time).
- **US equity:** Ken French daily Mkt−RF.
- **Foreign sleeve:** carry over the local 3-month rate, minus par duration times the yield change. Inputs:
  - monthly OECD MEI via FRED: `IRLTLT01` long yield and `IR3TIB01` 3-month rate;
  - equity: `SPASTT01` share price index minus the 3-month rate.
  - These are monthly averages, and the share prices have no dividends: a coarse view.
  - A value for reference month m is used from month m+2.
- **State:** $I = \mathbb 1[\rho > 0]$, where $\rho$ is the correlation of equity and sleeve excess returns. The
  window is 252 sessions for the US (daily) and 36 months abroad (monthly).
- **Votes:** $L = \operatorname{sign}$(12-month sleeve excess return); $V = \operatorname{sign}$(1-month).
- **H1, the card's rule:**
  - state 0: hold the sleeve (position 1);
  - state 1: A holds the sleeve if the score > 0, else nothing; B holds the score;
  - two versions of the score in state 1, compared first (the card): **H1-12**, score $L$; **H1-2v**, score $\tfrac12 L + \tfrac12 V$.
- **Baselines:** the 12-month vote alone in every state (`D_12_A`), and plain 60/40 (sleeve always held).

## 1. Economic chain

- **Who:**
  - Holders who keep long duration as a hedge: balanced funds and liability-driven investors.
  - In the inflation state their bonds fall with their stocks, so they lose on both legs and sell late.
- **Pressure:**
  - In the inflation state, inflation and policy-rate surprises come in sequences.
  - Yields reprice in steps, and bond sell-offs last longer.
- **Trace:**
  - In the inflation state, the bond sleeve's excess return trends: variance ratio above 1, and a negative 12-month sign is followed by further losses.
  - In the hedging state it does not, and bonds rally in equity sell-offs.
- **Returns:**
  - The trend sign predicts the sleeve's next months in state 1, not in state 0.
  - So insurance switched on only in state 1 lowers a 60/40's drawdown at less cost than insurance in every state.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `both_legs_lose` | who | In state 1 a 60/40's bad months are bad on both legs | Share of the 60/40's worst 10% of months in which the sleeve's excess return is also negative, by state; US, DE, UK, JP | clearly higher in state 1 (≥ 60%) than in state 0 (≤ 40%) | the shares are within 10 points of each other in 2 of 3 markets with state-1 data | descriptive |
| `bond_bear_persistence` | pressure | Bond sell-offs started in state 1 last longer and go further | Bond drawdown legs (zigzag on month-end yields, G157's 0.75 pp rule) by the state at their start; months and yield rise | state-1 legs longer and larger | state-1 legs no longer than state-0 legs | descriptive |
| `trend_by_state` | trace | The sleeve trends in state 1, not in state 0 | Variance ratio VR12 of the monthly sleeve excess return within each state; the mean next-3-month return after $L=-1$ vs $L=+1$, by state | VR12 > 1 and a gap < 0 in state 1; VR12 ≤ 1 and gap ≈ 0 in state 0 | VR12 in state 1 ≤ VR12 in state 0 in 2 of 3 markets | descriptive |
| `book_by_state` | returns | Insurance in state 1 pays, and in state 0 it only costs | 60/40 + H1-12 / H1-2v / `D_12_A` / plain: Calmar, max drawdown, and the gain over plain summed by state | H1 ≥ `D_12_A` in Calmar; its state-0 cost is 0 by construction; its state-1 gain is > 0 | H1's state-1 gain ≤ 0 in 2 of 3 markets with state-1 data | descriptive |
| `vote_choice_state1` | returns | Inside state 1, the 12-month vote alone is enough | H1-12 vs H1-2v: gain over plain in state-1 months; switches a year | H1-12 ≥ H1-2v (G160 table 13 said so in DE and UK) | H1-2v better in 2 of 3 markets | descriptive |
| P7-1 | returns | The trend sign predicts the sleeve in state 1 | §4 | slope > 0 | §5 | predictive |
| P7-2 | returns | The trend sign does not predict the sleeve in state 0 | §4 | slope ≈ 0 | §5 | predictive |
| `switch_lag` | failure: `stock_bond_corr_positive` | The state turns on before most of a bear's loss | For each persistent bond bear (G157 dating, US; same rule abroad): the share of the sleeve's peak-to-trough loss suffered before $\rho$ turned positive | under one third on average | two thirds or more of the loss before the switch in most bears | descriptive |
| `whipsaw_state1` | failure: `rates_falling` | The cost of insurance in state-1 bull years | H1-12's gain over plain in state-1 months with falling 12-month yields (1980s–90s), per year | small cost, under 0.5% a year on the 60/40 | over 1% a year | descriptive |
| `crash_while_flat` | failure: `equity_drawdown` | An equity crash while the sleeve is flat in state 1 | 60/40 + H1 vs plain in the worst 5% equity months that fall in state 1 (1987-type) | small give-up | H1 loses more than 2% of the 60/40 summed over those months | descriptive |
| `short_bears_missed` | failure: `rates_rising` | Short bears pass before the 12-month vote turns | Share of each short sell-off's loss (G157's short legs; 1994) that H1 avoided | some of it | none avoided in any short sell-off | descriptive |

## 3. Standard panels

- **P1 signal and input audit**, required:
  - coverage, missing months, jumps and start dates of every series (US daily, foreign monthly);
  - the share of time in state 1 and the number of switches.
- **P4 events, regimes and change over time**, required:
  - the state timeline per market;
  - $\rho$ by decade;
  - the books in named windows (1973–74, 1977–81, 1987, 1994, 2000–02, 2008, 2020-03).
- **P8 redundancy**, required: the correlation of H1's monthly gain over plain with:
  - `D_12_A`'s gain;
  - IDEA-103's M-110 gain;
  - equity excess returns.
- **P2, P3, P5, P6:** not used. One sleeve per market, the tails are in `crash_while_flat`, and there is no futures curve.

## 4. P7 predictive looks (counted; at most 3)

The looks are spent on six markets **not read before**: Canada, Australia, France, the Netherlands, Sweden and
Switzerland (lead's go, 2026-12-19). US, DE, UK and JP stay descriptive.

**The counted looks wait for the owner's sign-off of the 18 new series** (lead's condition). Until then:
- only data-quality checks run on the six markets: coverage, start dates, gaps, jumps;
- no returns by state, no trend-versus-return view, nothing else is read;
- the look code is written but not run.

**Series.** All are FRED copies of OECD MEI, monthly. They are ingested with `ingest_fred` under a 45-day lag
registered in-process (as for G160's 8 series); `pit.py` is unchanged.

| Market | Long yield | 3-month rate | Share price index |
|---|---|---|---|
| Canada | `IRLTLT01CAM156N` | `IR3TIB01CAM156N` | `SPASTT01CAM661N` |
| Australia | `IRLTLT01AUM156N` | `IR3TIB01AUM156N` | `SPASTT01AUM661N` |
| France | `IRLTLT01FRM156N` | `IR3TIB01FRM156N` | `SPASTT01FRM661N` |
| Netherlands | `IRLTLT01NLM156N` | `IR3TIB01NLM156N` | `SPASTT01NLM661N` |
| Sweden | `IRLTLT01SEM156N` | `IR3TIB01SEM156N` | `SPASTT01SEM661N` |
| Switzerland | `IRLTLT01CHM156N` | `IR3TIB01CHM156N` | `SPASTT01CHM661N` |

**When a market drops out.** A market whose three series do not all exist, or whose common start is after
1995-01, drops out of the looks. No substitute series is used (DX146).

**Sleeve and equity returns, reference month m.**
- $y$ is the long yield, $s$ the 3-month rate, $P$ the share price index; all in decimals.
- Sleeve: $r^{bd}_m = (y_{m-1}-s_{m-1})/12 - D(y_{m-1})\,(y_m-y_{m-1})$, with $D$ the par duration of a 10-year bond.
- Equity: $r^{eq}_m = P_m/P_{m-1} - 1 - s_{m-1}/12$.

**State.** $\rho_m$ is the correlation of $r^{eq}$ and $r^{bd}$ over months $m-35..m$; $I_m = \mathbb 1[\rho_m > 0]$.
- Monthly averages smooth returns. Averaging within the month makes consecutive monthly returns positively
  correlated (an MA(1) effect, at most one month apart).
- The looks therefore skip a month: data for reference month m first acts on month m+2 (also the publication
  lag). The forward return never shares a month's average with the score.

**Score panel** (rows = the month before the first held month; columns = markets).
- The row for month m+1 carries data of reference month m.
- P7-1 score: $L_m = \operatorname{sign}(\sum_{k=0}^{11}\log(1+r^{bd}_{m-k}))$ where $I_m = 1$, else blank.
- P7-2 score: the same $L_m$ where $I_m = 0$, else blank.

**Returns panel and horizon.**
- Returns: $r^{bd}$ by reference month.
- Horizon 3 rows = 3 months, so `forward_returns` sums months m+2..m+4.
- The horizon field counts rows, here months, not sessions.

**Statistic.**
- `scope="time_series"`, `pooling="pooled_within"`: the slope of the forward return on the score, pooled over
  market-months after demeaning within each market.
- Driscoll–Kraay t with Bartlett lags = 3, which covers same-month correlation across markets and the overlap.
- Also `ic_mean`, the mean of the markets' own Spearman correlations.
- Family `ts_momentum`, tier `novel`, card IDEA-104. Training rows to 2021-12 only (DX52).

- P7-1: in the positive stock-bond correlation state, does the 12-month trend sign of the 10-year sleeve predict its excess return over the next 3 months, pooled within six unseen markets, horizon 3 sessions, time_series
- P7-2: in the negative stock-bond correlation state, does the same 12-month trend sign predict the sleeve's excess return over the next 3 months, pooled within the same markets, horizon 3 sessions, time_series

(The tool's line format says "sessions"; for these monthly panels one session is one month row.)

**What refutes H1 on the looks:**
- (a) P7-1 slope ≤ 0, or its t < 1.0; or
- (b) P7-2's t at least as large as P7-1's: the state then adds nothing, and the question is IDEA-103's
  always-on insurance.

A third look is not spent.


## 5. What the EDA will recommend (fixed now; the lead decides)

- **spec**, all three needed:
  - P7-1's slope > 0 with t ≥ 2.0 after the family's BH adjustment, or t ≥ 1.65 if the BH-adjusted p is ≤ 0.10;
  - P7-2's slope not significantly positive (t < 2.0);
  - no failure condition marked dominant by its "refuted if" column.
- **narrow:** P7-1 t ≥ 1.65 but a failure condition dominant, or the H1-12 vs H1-2v choice reverses.
- **close:** P7-1 t < 1.0, or P7-2 as strong as P7-1 (then the state does not matter and IDEA-103's always-on
  insurance is the question).
- **Otherwise** (1.0 ≤ t < 1.65): **narrow**, with a failure review before any close (G132).

## 6. Measures

- All descriptive measures are sandbox runs: not counted, every run logged in `sandbox_log.jsonl`.
- Costs: 2 bp per unit change of the sleeve; 0.50% a year on a short.
- The US reuses G160's saved daily returns (re-read, no new backtest) and its functions.

## 7. What is not done here

- No spec, no screen, no trial.
- Nothing after 2021-12-31 is read.
- `p7_looks.json` is written only by `run_look`.
