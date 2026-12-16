# EDA plan — IDEA-100 duration-hedged credit spread premium

*Written 2026-12-16 by researcher session spare-4 (lead goal G149; the owner by voice the same day: "我不太想在国债那部分去拿这个
outright risk…要不我们就拿这个 spread"). Commit this file **before** running any data (DX42). Anything added after the first data
run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only, and **nothing after 2021-12-31 for any purpose** (training sandbox, DX136), stricter than the template's
2025-09-30. Every run is logged in `sandbox_log.jsonl`. The card says `confirmation: holdout_only`. A P7 look reads the
training period only (DX52) and is counted in the signal ledger, family `credit`.*

Every rule below (hedge, sizing, windows, lines) is fixed here, before any data is read. None was chosen on our data.

## 0. Objects and definitions

**Data**
- ETF daily total returns of LQD, HYG, IEF and SPY (`yfinance/bars/etf_us/1d`) and cash (FRED DTB3, point in time).
- LQD and IEF start 2002-07-30, HYG 2007-04-11. Excess return $x_{f,t} = r_{f,t} - r^{cash}_t$.

**Hedge** (one rule, fixed here)
- At each month-end $m$, per fund $f \in \{LQD, HYG\}$: $h_{f,m}$ = the OLS slope of daily $x_f$ on $x_{IEF}$ over the
  252 sessions ending at $m$, held through month $m+1$.
- Hedged leg: $u_{f,t} = x_{f,t} - h_{f,m}\,x_{IEF,t}$.
- Hedged series start 2003-08 for LQD and 2008-04 for HYG (one year of history needed). Before 2008-04 the module is LQD
  alone.

**Module HC** (hedged credit)
- The two hedged legs at equal risk ($1/\hat\sigma_{63}$ of each, normalised); the pair then scaled by
  $0.10/\hat\sigma_{63}$.
- Both set at month-end and held the next month (ex ante).
- Its holdings: LQD and HYG long, IEF short by $\sum_f w_f h_f$.

**Futures hedge** (a check, not the module): the same with ZN held-contract returns
(`futures_returns("ZN")`) in place of IEF, from 2010-06 (beta on 252 sessions of ZN, so from 2011-06).

**Credit spreads for the looks**
- ICE BofA option-adjusted spreads BAMLC0A0CM (investment grade) and BAMLH0A0HYM2 (high yield), FRED, point in time.
- If P1 shows either does not start by 2003-08, both looks use Moody's BAA10Y instead (from 1986), and `eda.md` says so.
  This is a coverage rule fixed now, not a choice made on values.

**Book swap** (descriptive, not a trial)
- R1 of the allocator ladder (M-070), exactly as G144 ran it ([run_note.md](../2026-12-16_ladder-r1-r2-r4/run_note.md)):
  - five modules EQ, DURATION, CREDIT, COMMOD, GOLD, weighted by inverse volatility over the trailing 252 sessions,
    refit yearly;
  - then the trend score, the 1.5x gross limit and STRESS;
  - test years 2010-2021, plus G144's separate run 2008-01-02 to 2009-12-31 for the episode table.
- Arm A: R1 recomputed through G144's `ladder.py` code. It must reproduce G144's saved R1 daily series
  (`results/ladder_daily.csv.gz`, 2010-2021) to 1e-8 a day. **If it does not, stop and report; no swap is read.**
- Arm B: the same code with the DURATION module's stream and holdings replaced by HC. Nothing else changes.
- **The trend score acts on HC's long legs as on any ETF, and the IEF hedge always scales with the leg it hedges.** So
  the hedge never stands alone as a short-duration bet.
- **STRESS acts on CREDIT as recorded. On HC it closes the hedged pair to cash for its 20 sessions** (a long credit leg
  moved into IEF against a short IEF would net to nothing useful).

**Crash windows** (the lead's list, fixed now)

| # | window | event |
|---|---|---|
| 1 | 2008-09-01 to 2009-03-09 | 2008 crisis |
| 2 | 2011-07-22 to 2011-10-03 | US downgrade and euro crisis |
| 3 | 2015-08-17 to 2016-02-11 | China devaluation and oil |
| 4 | 2018-10-01 to 2018-12-24 | 2018-Q4 |
| 5 | 2020-02-19 to 2020-03-23 | Covid crash |

## 1. Economic chain

- **Who:** holders of corporate bonds bear default and liquidity risk that peaks in crashes. Investors bound to safe
  assets crowd into Treasuries. Ratings-bound holders are forced to sell downgrades.
- **Pressure:** spreads are set wider than expected defaults, and widen most when equities fall.
- **Trace:** the corporate funds' excess return over rate-matched Treasuries is positive on average and negative in
  equity falls. A beta hedge removes most of their exposure to the level of rates.
- **Returns:** the hedged module pays a premium over months and years. In a book it replaces a crash hedge (outright
  duration) with crash risk, so the book's drawdowns in the five windows should deepen.

## 2. Implications

All descriptive except §4. Monthly statistics use Newey-West (3 lags). Every count is reported with its denominator.

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `spread_premium_exists` | who | the hedged legs earn a premium | mean annualised $u_f$ per fund and for HC, NW t, monthly, from each start to 2021 | positive, Sharpe 0.2-0.5 for HC | HC's mean ≤ 0 | descriptive |
| `spread_widens_in_falls` | pressure | the premium is paid for crash risk | HC's mean monthly return in SPY's worst 10% months vs the rest; tail beta on SPY in those months (P3) | negative in the worst months | not negative | descriptive |
| `hedge_removes_level` | trace | the hedge takes out the level of rates | monthly betas on IEF: unhedged LQD and HYG vs HC, NW SE (P2) | HC's beta within ±0.2, LQD unhedged near 1 | HC's \|beta\| > 0.4 | descriptive |
| `hedge_ratio_path` | failure:hedge_beta_moves | HYG's rate beta moves in stress | $h_{LQD}$ and $h_{HYG}$ at each month-end; their values at the start and end of each crash window | $h_{HYG}$ falls in falls, $h_{LQD}$ stable near 0.8-1.1 | none (a description) | descriptive |
| `overlap_with_credit` | returns | HC is not just the CREDIT module again | daily and monthly correlation of HC with G143's CREDIT (M-062), DURATION (M-061), EQ and SPY (P8) | with CREDIT 0.5-0.8 | ≥ 0.9 with CREDIT | descriptive |
| `crash_both_legs` | failure:equity_drawdown | both legs lose together in crashes | HC and each leg (long fund, IEF short) on `equity_drawdown` days vs others, annualised; each window's return | HC negative in drawdowns; the IEF short negative too | HC not lower in drawdowns | descriptive |
| `etf_basis_stress` | failure:high_vol | the fund price overshoots in a run | each hedged leg's return 2020-03-09 to 03-23 and its rebound 03-24 to 04-30; HC on `high_vol` days vs others | a loss then a partial rebound (a basis that closes) | no rebound | descriptive |
| `futures_vs_etf_hedge` | failure:funding | the futures hedge gives the same module | daily correlation of HC (IEF hedge) and HC (ZN hedge), 2011-06 to 2021 | ≥ 0.95 | < 0.85 | descriptive |
| `level_leaks_when_rising` | failure:rates_rising | a correct hedge leaves no level in | HC's mean on `rates_rising` days vs others, annualised | small gap (< 2% a year) | gap ≥ 4% a year | descriptive |
| `book_crash_windows` | failure:equity_drawdown (book) | removing duration removes the crash hedge | arm A vs arm B: max drawdown and return in each of the five windows | B worse in at least 4 of 5 | B no worse in 4 or more of 5 (the concern is unfounded) | descriptive |
| `book_down_months` | returns (book) | the swapped book co-moves with stocks when stocks fall | correlation and beta of each arm's monthly return with SPY, in SPY's down months and in all months, 2010-2021 | B's down-month beta higher than A's | B's not higher | descriptive |
| `book_whole` | returns (book) | what the swap does to the book | each arm's Sharpe, volatility, max drawdown, Calmar, skew, 2010-2021 and 2008-2021; daily correlation A vs B | (reported) | none (a description) | descriptive |

## 3. Standard panels

- **P1 signal and input audit** — required:
  - first and last dates and gaps of LQD, HYG, IEF, SPY, ZN and the three spread series;
  - the reproduction of R1 (arm A);
  - the share of months HC is LQD only;
  - the hedge ratios' range.
- **P4 events, regimes and change over time** — required:
  - HC's return in the five windows and by year;
  - its cumulative curve with the windows marked;
  - the failure rows above.
- **P8 redundancy** — required, in `overlap_with_credit`; plus HC's correlation with the STRESS stream (M-066).
- **P2 linear relation** — used, in `hedge_removes_level`.
- **P3 tails** — used, in `spread_widens_in_falls`.
- **P5 multi-asset rotation** — not used: one module, no cross-section.
- **P6 futures curve** — not used. ZN enters only as a hedge instrument (`futures_vs_etf_hedge`), not as a curve.

## 4. P7 predictive looks (counted; at most 3)

Family `credit`, evidence `novel`. Time series: score at each month-end against HC's return over the next 21 sessions
(HC at 10% volatility, ex ante), from the first month with every input to 2021-12-31.

- **P7-1:** does a wide credit spread predict a higher premium (value)? Score = the average of the investment-grade and
  high-yield spreads' z-scores against their expanding mean and standard deviation (at least 252 observations; BAA10Y
  alone under the coverage rule of §0). Horizon 21 sessions, time_series.
- **P7-2:** does a recent widening predict a higher premium (Asvanunt and Richardson 2017: the premium is largest after
  spreads widen)? Score = the same average spread's change over the last 63 sessions. Horizon 21 sessions, time_series.
- **P7-3:** does the hedged premium trend? Score = sign of HC's own excess return over the past 252 sessions (12-month
  time-series momentum). Horizon 21 sessions, time_series.

The looks decide a later timing card, not this spec: a premium module is held all the time.

## 5. What the EDA will recommend (fixed now; the lead decides)

- **`spec`** (HC as a base-book module) if all of these hold:
  1. `spread_premium_exists` holds;
  2. `hedge_removes_level` holds;
  3. `overlap_with_credit` is below 0.9;
  4. the book-level line: arm B's max drawdown 2008-2021 stays within the owner's 10% (DX108);
  5. arm B's worst crash-window drawdown is no more than 1.5 times arm A's.

  The spec is the sketch above, unchanged.
- **`narrow`** if the chain holds (1-3) but the book-level line fails, i.e. the swap costs too much in crashes. The
  narrower spec is a rates relative-value module of HC together with a crash payer, not HC alone:
  - the easing-state steepener (on PR #326), since a bull steepener paid +0.95% a month in SPY's worst 10% months in
    IDEA-097's EDA (P3);
  - or a remaining sliver of outright duration.

  Both forms are read on the same five windows in the next step, as a new spec.
- **`close`** if any of these happen:
  - `spread_premium_exists` is refuted;
  - `hedge_removes_level` is refuted;
  - `overlap_with_credit` is 0.9 or more, so HC adds nothing to CREDIT.

  A close goes through the failure review (G132) first.
- Whatever the outcome, `eda.md` reports the number of crash windows (5) next to every count. With 5 windows, a count is a
  description, not a test.
