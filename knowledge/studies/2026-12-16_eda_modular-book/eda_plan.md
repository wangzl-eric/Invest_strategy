# EDA plan — IDEA-096 the base book as orthogonal modules: the signal set, the allocator ladder, and rung R0

*Written 2026-12-16 by researcher session spare-4 (lead goal G142, the lead's decision under DX104 after the owner's
silence on starting R0 and the ladder; the owner's decision DX141). Committed and pushed before any of these runs (DX42).
Anything added after the first run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only, through the G134 bench, and **nothing after 2021-12-31 for any purpose** (training sandbox, DX136). Every
run is logged in `sandbox_log.jsonl`; none is a look or a trial. The card says `confirmation: holdout_only`.*

This plan covers three things: the economic chain of IDEA-096 and its five failure conditions, the final signal set in its
orthogonal form, and the allocator ladder of G140 with its decision rules. **Only R0 is run under this plan**: the exact
rebuild of both books from the module set. Rungs R1 to R5 are fixed here and run later; each of them is one trial.

The source of the module definitions is G141 (`../2026-12-16_eda_signal-decomposition/`). Its numbers quoted below were
read from training data before this plan; they set the pass line and the decisions, and they are not new evidence.

## 1. Economic chain, one row per signal family

| family | who bears the risk, who pays | pressure | trace | returns |
|---|---|---|---|---|
| EQ (SPY IWM EFA EEM EWJ) | holders who cannot sit through recessions and crashes pay those who can | forced selling in bear markets by leveraged and risk-limited holders | deep losses in the crises, recovered over years | equity premium, a few % a year over cash |
| DURATION = TERM (SHY IEF TLT) + TIPS (TIP) | borrowers and hedgers who want fixed nominal or real rates pay the holder who carries rate and inflation risk | rate shocks and inflation surprises; flight to quality in equity crises | losses when rates rise; gains in flight-to-quality | term and real-rate premium; 2006-2021 a tailwind (rates fell) |
| CREDIT (LQD HYG EMB) | lenders bear default and liquidity risk; capital-constrained banks and insurers sell at the worst time | spreads widen in recessions, funds meet redemptions | losses in 2008 and 2020-03, alongside equities | credit premium over Treasuries |
| COMMOD (USO CPER DBA GSG) | producers hedge prices and pay speculators who take the other side | hedging pressure, inventories, roll | long drawdowns when supply gluts | roll and insurance premium; weak in the training years (G141: negative) |
| GOLD (GLD SLV) | no cash-flow payer: a hedge against debasement and system stress | real rates falling, dollar weakness, crises | rises with falling real rates | hedge value, not a premium |
| TREND (overlay) | the trend rule sells what forced sellers have been selling for months; it pays for this in missed rebounds | slow bear markets with persistent selling | the trend score falls during long drawdowns | insurance: about zero on average, positive in long falls |
| STRESS (overlay) | in a deep VIX-curve inversion credit and Treasuries part ways; the rule sells credit to the forced sellers' buyers | flight to quality over weeks | credit loses, IEF gains after alarms | insurance on the credit sleeve |
| DD (overlay) | the book cuts risk after its own losses; it pays when losses reverse | drawdowns that keep going | the multiplier drops in long drawdowns | insurance on the left tail, paid in rebounds |

## 2. Implications (tests on training years)

All rows read G141's saved daily streams (`../2026-12-16_eda_signal-decomposition/results/daily.csv.gz`, 2006-08-01 to
2021-12-31, ten signals at 10% volatility) and the regime proxies of `alpha_research/signals/regimes.py` at clock
2021-12-31. They are descriptive (same-day states), not predictive looks. The premia bundle is the equal-weight mean of the
six premia streams.

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| C1 | who | EQ, CREDIT and COMMOD bear the crash risk; DURATION is on the paying side | each stream's return 2008-09-01 to 2008-11-30 | EQ, CREDIT, COMMOD < 0; TERM > 0 | EQ or CREDIT ≥ 0 in that window | descriptive |
| C2 | pressure | forced selling shows as losses for the risky premia and gains for duration in equity drawdowns | mean daily return on `equity_drawdown` days vs other days, per family | EQ, CREDIT lower on drawdown days; TERM higher | EQ not lower on drawdown days | descriptive |
| C3 | trace | the trend score falls during long drawdowns | mean trend score of the 18 ETFs (book's gate) on `equity_drawdown` month-ends vs others | lower on drawdown month-ends | not lower | descriptive |
| C4 | returns | the premia are paid over the training years | each premium's mean excess (annualised) and the bundle's, with a Newey-West t | bundle > 0; at least four of six premia > 0 | bundle ≤ 0 | descriptive |
| F1 | failure: stocks and bonds fall together | when the stock-bond correlation is positive, the premia stop diversifying | average pairwise correlation of the six premia and the bundle's Sharpe, `stock_bond_corr_positive` days vs other days | correlation higher and bundle Sharpe lower on those days | correlation not higher | descriptive |
| F2 | failure: rates rise across the curve | the duration-heavy modules lose at once | mean daily return of TERM, TIPS, CREDIT on `rates_rising` days vs other days | TERM and TIPS < 0 on those days | TERM and TIPS both ≥ 0 on those days | descriptive |
| F3 | failure: sharp rebound after a bear market | the trend module loses: it is out when prices turn | TREND's mean daily return on `bear_rebound` days vs other days | negative on those days | ≥ 0 on those days | descriptive |
| F4 | failure: fast crash shorter than the trend's lookback | the trend module does not protect in fast shocks | TREND's mean daily return on `vol_spike` days, against its mean on `equity_drawdown` days without a spike | not positive on spike days (t < 2) | positive with t ≥ 2 on spike days | descriptive |
| F5 | failure: an allocator that times modules on too few crises fits noise (not measurable as a market state) | the training years hold only a handful of independent stress episodes | count spells of `equity_drawdown` separated by at least 63 sessions in 2006-08 to 2021-12 | about five | more than ten (then timing has more to learn from than assumed) | count |

What each failure row changes: F1 and F2 say the premia families are not independent in the states that matter, which is
why R2 uses correlations (ERC) and why DURATION is one family. F3 and F4 bound what TREND can do and why it stays an overlay
with fixed rules. F5 is the reason every dynamic rung needs a placebo and a 2-standard-error bar.

Standard panels: **P1** (each stream's growth and drawdown) and **P4** (regimes and crisis windows) are the rows above
and the page's growth charts; **P8** (redundancy) is G141's correlation and PCA, re-read for the TERM-TIPS decision below.
**P2 linear relation** — used: the statistical cross-check of R0 regresses each book's daily return on the modules (OLS,
Newey-West). **P3 tails** — not used: the failure rows read means by state, not tail counts. **P5 multi-asset rotation** —
not used: nothing is ranked against anything else. **P6 futures curve** — not used: the VIX-curve alarm is taken from the
bench as built, not re-read.

**P7 predictive looks: none planned.** Nothing here predicts a later return; no look is spent.

## 3. The final signal set in orthogonal form

Modules are month-end ETF weights, decided at the close, filled at the next open, held to the next month-end, with the
bench's costs (as in G141).

- **Six premia modules, five families.** Each premium holds its ETFs at 63-day inverse volatility (sum 1):
  EQ; TERM and TIPS in one family **DURATION**; CREDIT; COMMOD; GOLD.
- **TERM and TIPS are merged into one family, not orthogonalised** (decision). Reasons: (1) their training correlation is
  0.70 (G141), above the 0.5 line, and both are the same economic bet, holding rate duration; (2) residualising TIPS on
  TERM turns TIP into a long TIP / short Treasuries position whose meaning (the breakeven) is a different idea, which G140
  §6.2 warns against for economically defined signals; (3) merging changes nothing in R0 (the books hold TIP as its own
  sleeve) and gives the allocator one duration family with two members at equal risk inside it.
- **TREND as an overlay, written as level plus timing.** The book multiplies each ETF by its trend score $g_{i,t}$ (the
  recorded manifest's gate). In orthogonal form a premium is held at its average score $\bar g_i$ (the mean over the
  training month-ends of $g_{i,t}$; no return is used) and **TREND timing** is the rest, $g_{i,t}-\bar g_i$. The sum is
  the book's position exactly.
- **STRESS as an overlay on the credit the book holds after the score**: the bench's `deep` row (VIX/VIX3M first ≥ 1.10
  within 10 sessions of a close ≥ 1, credit to IEF for 20 sessions, alarms 21 apart, from 2008-06-06). Candidate only.
- **DD as an overlay on the book's own NAV**: the bench's tiers (−10% half, −20% flat; back above −5%, 21 flat, 21
  probation), inside the bench's daily loop.
- **VOLT is a separate module at weight zero** in both books and in R0. It stays defined (G141) for a later rung.

## 4. R0 — the exact rebuild (run under this plan)

Each book is rebuilt from the modules with its own construction. No weight is fitted to returns.

- **Recorded base book (rp_trend_book_v1).** Sleeve notional before the score $N_{k,t}$ = the sum over the sleeve of the
  book's own core allocation (`ctx.base["core"]`: ERC across sleeves on the 252-day Ledoit-Wolf covariance, the scale
  $k=\min(0.10/\sigma, 1.5/\text{gross})$), at each month-end. Targets $W_t = \mathrm{cap}_{25\%}\left(\sum_k N_{k,t}\,u_{k,t}\right)\odot g_t$:
  the 25% per-ETF cap before the trend score, as the book does, the cut going to cash. Then the bench's daily loop with the
  tiers and no alarm row (`daily_pass`).
- **G137 candidate (`10|fixed|all|on`).** $N_{k,t}$ = the candidate's own sleeve notionals before the score
  (G141 `notionals()`: $K=3.66$ times the rest of the allocator, the stock leg $0.2427/\sigma$ times its 40% risk-share
  factor). Targets $W_t=\left(\sum_k N_{k,t}\,u_{k,t}\right)\odot g_t$, then the candidate's own run (`books.real_run` with
  the `deep` line, the 25% per-ETF and 1.5x gross limits applied after the score and inside the alarm action, and the
  tiers).
- **The reference** (plumbing): each book's own saved targets through the same engine (G141's L0), to split the residual
  into plumbing and module form.

**Read:** daily $R^2$ of rebuilt vs recorded daily returns, tracking error (annualised standard deviation of the daily
difference), correlation, the residual's mean a year, and what the residual is: (rebuilt − reference) is the module form,
(reference − recorded) is the plumbing (cash in BIL against the cash rate, fills).

**Attribution in the orthogonal labels** (one engine run per step; each step's increment is that module's
contribution; the order is fixed here): A1 the five families at their average score → A2 + TREND timing → A3 + the
limits (recorded: the 25% cap; candidate: 25% per ETF and 1.5x gross) → A4 + STRESS (candidate) → A5 + DD tiers = R0.

**Pass line (decided before computing), for each book: daily $R^2 \ge 0.95$ and |residual mean| ≤ 25% of the book's
mean excess.** Why 0.95: G141's plumbing check (the recorded book's own targets through this engine) gave 0.987, so a
rebuild that composes the same positions should land near 0.98; the line leaves room for the within-sleeve split
(inverse volatility against the book's capped split) and nothing else. A rebuild below 0.95 means a link is missing.

**If R0 fails**: diagnose link by link, in `eda.md`, marked post hoc. Do not change a module, a notional or an order to
raise $R^2$. The ladder does not start until R0 passes.

## 5. The allocator ladder (fixed here, run later; G140 §3.1 and §7)

The allocator weighs the five premia families (six modules); the overlays TREND, STRESS and DD stay rules with fixed
parameters on top. $K$ = 5 families.

| rung | rule | estimated from data | fixed in advance | dynamic? |
|---|---|---|---|---|
| R0 | exact rebuild: the book's own allocator (§4) | 0 new | everything | no (a check, not a trial) |
| R1 | inverse volatility per family, $w_j\propto 1/\hat\sigma_j$ | 5 volatilities | window 252 sessions | no |
| R2 (default) | equal risk contribution by family on the shrunk covariance, equal risk inside DURATION | 5 volatilities + 10 correlations | window 252, Ledoit-Wolf to constant correlation | no |
| R3 | R2 tilted by shrunk Sharpe: $w_j=w^{(2)}_j[1+s(\widehat{SR}_j-\overline{SR})]$ | 5 Sharpes | $s$ = 10% of the raw tilt (Carver's 90% shrink to equal), expanding window | no |
| R4 | R2 with a book volatility target and a continuous drawdown floor $w_t\propto (W_t-\alpha M_t)/W_t$ | 1 volatility window | target = R2's training volatility; $\alpha$ = 0.90 (the owner's 10% line) | yes |
| R5 | R2 with return timing per family $w_{j,t}=w_j\,g_j(z_t;\theta_j)$ | 2-3 per family: 10 to 15 | the state variables named before the run (the five regime proxies above) | yes |

- **Walk-forward on train only.** Outer loop: expanding window, refit every year, test the next year, **2010 to 2021**
  (twelve outer years; 2006-08 to 2009 is the first estimation window, so the first estimates have seen 2008). Inner loop:
  any parameter a rung estimates is chosen only on data before the outer test year. All rungs' outer results are kept.
- **Promotion rule.** A rung is promoted over the rung below only with a paired Sharpe gain in the outer walk-forward of at
  least **2 standard errors** of the paired difference ($\mathrm{SE}\approx\sqrt{2(1-\rho)/T}$, $\rho$ the two rungs'
  daily return correlation, $T$ = 12 years) **and** a maximum drawdown and a Calmar ratio no worse than the rung below.
- **Placebo for each dynamic rung (R4, R5).** The same rule with its conditioning variable replaced by a block-bootstrap
  copy (blocks of 63 sessions, 200 copies). The real rung's gain must exceed the placebo's 95th percentile as well.
- **Counting.** One trial per rung, R1 to R5 (R0 is a check). Every variant run on train is a sandbox entry. The chosen
  rung's deflated Sharpe uses the total count.
- **The later single run, 2022-01 to 2025-09**: the chosen rung against R1, one run, on the owner's word. It is **a second
  look at a seen period** (DX141: those years were already read for the G137 candidate), so it is stated in advance as a
  check against a breakdown (a drawdown past the owner's 10% line, a sign flip), not as confirmation. At $\rho$ = 0.9 its
  paired standard error is 0.23 Sharpe.

## 6. What is not done under this plan

R1 to R5; any fitting of family weights; anything after 2021-12-31; new data. No subagents.

## 7. Amendment 2026-12-16, before any rung runs (G143 fix 2, research lead on the owner's question)

**What was wrong.** The ladder's inputs (§2: G141's `daily.csv.gz`, "ten signals at 10% volatility") scale each module by
one multiplier, $c_k = 0.10/\hat\sigma_k$, where $\hat\sigma_k$ is the module's volatility over the whole training period
(`../2026-12-16_eda_signal-decomposition/signals.py`, `c = UNIT / (e.std() * sqrt(TD))`). That is look-ahead inside train.
It cancels from the *relative* weights of the risk-based rungs (R1, R2, R3 and R5 hold $w_j c_j$, and $w_j \propto
1/(c_j\hat\sigma_j)$ removes $c_j$). It does not cancel from the *level* of the book: the sum of weights carries every
$c_j$. The promotion rule reads maximum drawdown and Calmar, and R4's volatility target is "R2's training volatility";
both depend on that level.

**Amended inputs, fixed now.**
1. Module streams are scaled ex ante. At each month-end the scale is $0.10/\hat\sigma_{k,t}$, where $\hat\sigma_{k,t}$ is
   the annualised volatility of the module's 1-dollar weights over the trailing 63 sessions, using data to that close only.
   The streams are those of `../2026-12-16_module-profiles/` (`results/streams.csv.gz`: EQ, DURATION, TERM, TIPS, CREDIT,
   COMMOD, GOLD; built by `profile.py`). G141's full-period streams are not a rung input.
2. **R4's target** is 10% a year, fixed in advance (the owner's book volatility), not "R2's training volatility".
3. **Every rung is compared at a common level set ex ante.** Each rung's book is scaled to 10% a year by its own trailing
   63-session volatility before the promotion rule reads Sharpe, maximum drawdown and Calmar.

Nothing else in §5 changes. No rung has run.
