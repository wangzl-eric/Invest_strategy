# Portfolio construction: what we use, how it works, what is open

Status as of 2026-11-04; sections 6 to 8 updated 2026-12-13 (the WP-5.1 allocator is in use). This
guide covers how signals become a book of target weights, and how a book becomes orders. It sorts
what is **adopted** (in code and used by a recorded result) from what is **in code but unused**.
Each technique links to its code, and the last section lists questions for finer studies.

Related: `docs/guides/strategy_pool_workflow.md` (the review path),
`docs/guides/backtest_output_reference.md` (review artifacts), `EXECUTION_PLAN.md` §4 Phase 5.

---

## 1. The pipeline at a glance

```
signals (registry)          alpha_research/signals/library/*        score per ETF per day
   │  combine               alpha_research/portfolio/combine.py     ew_z | ic_weighted
   ▼
forecast in [-2, 2]
   │  construct             alpha_research/portfolio/construct.py   ts_vol_target | risk_parity
   ▼                                                                | xs_rank_topk | fixed_weights
target weights (unshifted, rebalance dates only)
   │  condition / gate      alpha_research/signals/condition.py     gate in [0, 1] × weights
   ▼
gated targets (+ idle weight to SGOV/BIL)
   │  review engine         alpha_research/review/engine.py         t+1 open, costs, vectorized
   │  replay                alpha_research/review/replay.py         integer shares, no-trade band
   ▼
orders (WP-5.2, not built)  alpha_research/execution/
```

The composite runner (`alpha_research/backtests/runners/composite.py`) runs the combine and
construct steps for a v2 manifest: its `signals`, `combine` and `construct` blocks plus a
`rebalance` frequency. Every step uses only rows up to date $t$, and the runner returns
**unshifted** targets; the review engine applies the execution shift (weights contract).

---

## 2. Signal combination (adopted)

Code: `alpha_research/portfolio/combine.py`. The combination is part of the strategy spec and counts
toward the manifest's `n_trials`.

**Normalisation.** Each signal $s_{k}$ is divided by its expanding mean absolute value, pooled across
instruments (rows $\le t$, after 63 days):

$$\tilde s_{k,i,t} = \frac{s_{k,i,t}}{\frac{1}{t}\sum_{u \le t} \overline{|s_{k,\cdot,u}|}}$$

This makes signals in different units comparable without using future data.

**`ew_z` (default).** The equal-weight mean of the normalised signals, clipped to $[-2, 2]$.

**`ic_weighted`.** The normalised signals weighted by their trailing information coefficient. At
date $t$, $\mathrm{IC}_k$ is the pooled correlation of $\tilde s_k$ at $t-h$ with the realised return
over $(t-h, t]$, averaged over `lookback` dates. Negative ICs are set to zero, then the weights are
shrunk toward equal:

$$w_k = (1-\lambda)\,\frac{\mathrm{IC}_k^+}{\sum_j \mathrm{IC}_j^+} + \frac{\lambda}{K}, \qquad \lambda = \texttt{shrink} = 0.5$$

Status: `ew_z` combines the trend signals (`ewmac_multi`, `breakout_multi`) in the overlay and
every trend gate tested so far. `ic_weighted` is implemented and
tested but no recorded result uses it.

---

## 3. Construction methods (adopted)

Code: `alpha_research/portfolio/construct.py`, chosen by `construct.method`. Defaults are in
`CONSTRUCT_DEFAULTS` in the composite runner.

| Method | What it builds | Used by |
|---|---|---|
| `ts_vol_target` | forecast-driven, vol-scaled, class risk parity, portfolio vol target | unit tests only; Track A's signals failed the IC screen before a book was built |
| `risk_parity` | the same with a constant long forecast (no signals) | the core in the trend overlay study and every equity-RP gate test |
| `xs_rank_topk` | equal weight on the top-$k$ positive scores, then the vol target | unit tests only |
| `fixed_weights` | constant targets, e.g. 60/40 | the 60/40 base in the IDEA-001 hedge test |

The `ts_vol_target` / `risk_parity` chain has six steps.

1. **Vol-scaled position per asset** (`vol_scaled_positions`):
   $$p_{i,t} = \frac{\mathrm{clip}(f_{i,t}, -2, 2)}{2}\cdot\frac{\sigma^{*}}{\hat\sigma_{i,t}}$$
   where $\hat\sigma_{i,t}$ is the trailing 63-day realised vol and $\sigma^{*}$ = `vol_target`
   (10%). At full forecast, each asset alone would run at 10% vol.
2. **Asset-class risk parity** (`class_risk_parity`): each class gets an equal budget
   $1/N_{\text{classes}}$, split equally across its live assets. Combined with step 1 this is
   **inverse-vol weighting with equal class budgets**. It ignores correlations, so it is naive risk
   parity, not ERC. An asset with no price yet does not dilute its class.
3. **Portfolio vol target** (`scale_to_portfolio_vol`): one scalar per rebalance date,
   $$k_t = \min\!\left(\frac{\sigma^{*}}{\sqrt{w_t^\top \hat\Sigma_t w_t}},\; \frac{G_{\max}}{\lVert w_t\rVert_1}\right)$$
   with $\hat\Sigma_t$ the **sample** covariance of the last 252 daily returns (at least 60), annualised.
   This scalar is the diversification multiplier. The gross cap $G_{\max}$ is `gross_max`
   (default 1.0), and the code refuses anything above 1.5 (`GROSS_MAX_LIMIT`).
4. **Caps** (`cap_weights`): long-only clip, per-asset cap `max_weight` (default 0.25; 0.40 in the
   equity-RP gate tests).
5. **Idle cash** (`add_cash`): $1 - \sum w$ goes to the first cash ETF already trading (SGOV, then
   BIL); otherwise it earns the engine's risk-free leg (DTB3).
6. **No-trade band on targets** (`apply_no_trade_band`): on rebalance rows, an asset whose target
   moved less than the band keeps its previous weight. Defaults to 0; the band that matters for
   promotion numbers is the share-level one in §5.

Targets are issued on rebalance dates only (all-NaN rows elsewhere: the engine holds the last
target). Every recorded book so far rebalances **monthly**.

---

## 4. Conditioners and gates (adopted, the main integration technique so far)

Code: `alpha_research/signals/condition.py`, CLI `python -m alpha_research.signals condition <condition.yaml>`.
Owner decision 2026-10-24: a factor that fails as a return predictor can still earn its place as a
**gate on a book**. That is how every component that passed so far is integrated.

**Gate rules** (`GateRule`): a conditioner forecast $x$ (registered signals, `ew_z` or `raw`) becomes
a gate $g \in [0, 1]$:

- `scale`: $g = \dfrac{\mathrm{clip}(x, a, b) - a}{b - a}$. Trend uses $a = 0$, $b = 2$, so the gate
  is $\mathrm{clip}(f, 0, 2)/2$ per ETF.
- `threshold`: $g$ = `when_true` where $x >$ (or $<$) `level`, `when_false` elsewhere.

The gated book holds $g_{i,t}\, w_{i,t}$. The gated-out weight is parked in SGOV/BIL.
`gated_instruments` limits the gate to some legs (for example only the bond leg of a 60/40).

**How a gate is judged (the evaluation convention).**

- **Primary metric for books:** `crisis_month_mean`, the gated minus ungated mean return over the
  worst 10% of **60/40 months**, at **matched volatility** (one-sided paired t). `sharpe` is the
  alternative primary. Max drawdown is always reported but never primary.
- **Vol matching:** the riskier book is de-levered into cash, $r^{\text{matched}} = k\,r + (1-k)\,r_f$,
  with $k = \sigma_{\text{gated}}/\sigma_{\text{ungated}} \le 1$ (full-sample vols). Without this, a
  gate that is mostly in cash looks like a drawdown cure when the improvement is just less exposure.
  This was the Track A lesson.
- **Multiplicity:** each test is one trial in its base book's family in the signal ledger (IDs start
  `cond_`); PASS needs a Benjamini–Hochberg adjusted $p \le$ `quick_screen.bh_adjusted_p_max` and a
  positive delta.
- **Pre-registration:** the spec must be committed and unmodified before the run. Its sha256 and
  commit are stored with the result.

**Results so far** (research clock at the embargo, IBKR Tiered + 5 bps, t+1 open fills):

| Test | Base book | Gate | Δ crisis-month mean, vol-matched | Verdict | Where |
|---|---|---|---|---|---|
| Trend overlay (IDEA-037) | multi-asset risk parity (core) | trend, `scale` 0–2 per ETF | −0.17% vs −0.75% | PASS 3/3 pre-registered; less stock exposure in downtrends (Sharpe 0.33 vs 0.37); not read at equal stock exposure | `strategies/track_a_trend_overlay_2026-10-24/` |
| Trend gate (IDEA-037) | equity RP (SPY/EFA/EEM/EWJ/IWM) | same | −0.89% vs −1.59%, t 2.53, BH p 0.027 | PASS; Sharpe unchanged 0.28; at equal stock exposure the gain is about zero (see below) | `conditions/cond_trend_gate_equity_rp/` |
| VIX/VIX3M > 1.10 (IDEA-047) | equity RP | `threshold` → whole book to cash | +0.27%, t 0.48 | FAIL (month-end read: 5 of 209 month-ends off) | `conditions/cond_vix_term_gate_equity_rp/` |
| SPY RV21 > 97.5th pct (comparator) | equity RP | `threshold` → cash | +0.11%, t 0.40 | FAIL | `conditions/cond_rv_stress_gate_equity_rp/` |
| Stock–bond ρ > 0 (IDEA-001) | 60/40, bond leg only | `threshold` on the bond leg | +0.15%, BH p 0.80 | FAIL; kept as a WP-5.1 input | `conditions/cond_sbcorr_gate_6040_bond_leg/` |

Paths are under `alpha_research/research/`. The reading so far: **the trend gate cuts stock exposure in
downtrends, and its crisis gain comes from that. It does not add return.** At equal volatility, Sharpe stays the same or
slightly lower, and the worst months get much better. The other gates in the table failed. Note, 2026-12-23: matching volatility does not match stock exposure. In the trend gate's test on the equity book the
gated book has a beta of 0.19 to the 60/40 against 0.32, and at equal beta its crisis-month gain is about zero (−0.04% a month,
$t$ −0.2). Note, 2026-12-24: the recorded book `rp_trend_book_v1` says the same against a 60/40, −0.13 points a month ($t$ −1.0) at equal beta.

---

## 5. From weights to shares (adopted in the review's replay)

Code: `alpha_research/portfolio/sizing.py` (`ShareSizer`, `size_book`, `granularity_report`), used
by `alpha_research/review/replay.py`. The replay runs on the native engine at design capital
($100k) and first-live capital ($50k) and produces the promotion numbers (`replay.json`).

1. **Integer shares**, rounded toward zero by default, so a long-only book never spends more than
   its NAV. **One-lot hysteresis:** an open position already at one of the two whole-lot
   neighbours of the raw target is kept, so one share is not sold one day and bought back the next.
2. **No-trade band:** a held or targeted name whose current weight is within the band of its target
   keeps its shares. Outside the band it trades fully back to target, not to the band edge. A
   target of exactly zero always closes the position. The width is
   `execution.no_trade_band_weight` in `factory_config.yaml` (owner-only): **1%**, set by the owner
   on 2026-11-06 (DX12). The replay records `band_source="factory_config"`; runs before that used the
   same 1% as `provisional_default`.
3. **Costs:** IBKR fixed/tiered schedule with the per-order minimum, reported as the
   minimum-commission drag, plus slippage. The review also runs costs at 1×, 2× and 3×.
4. **Granularity report:** how far integer shares drift from the targets at $25k / $50k / $100k
   (`capital.report_levels`).

The execution convention (`factory_config.yaml` → `execution`) is: signals after the close, MOO
fills at the next open, daily check, no-trade band on.

---

## 6. Risk limits (owner-only)

`factory_config.yaml` → `risk_limits`:

| Limit | Value | Enforced today? |
|---|---|---|
| `max_gross_leverage` | 1.5 | yes, as a hard cap in `scale_to_portfolio_vol` and in the allocator (§8) |
| `max_risk_contribution` (per strategy) | 0.40 | in allocator books (§8): per sleeve, before the gate |
| `drawdown_tiers` | −10% → halve gross; −20% → flatten and review | in allocator books (§8), on the book's simulated value; live orders wait for WP-5.2 |
| `strategy_drawdown_review` | −15% | no |
| `capital_ramp` | 25% → 50% → 100% | no (Phase 6.3) |

These are encoded in `execution/risk.py` (WP-5.2), never in memory or a strategy's own code.

---

## 7. In code but unused

| Module | What it does | Why unused |
|---|---|---|
| `portfolio/optimizer.py` | CVXPY mean-variance with risk aversion, L1 turnover penalty, weight bounds, gross target | needs expected returns; no signal has a reliable one yet |
| `portfolio/blend.py` | z-score blend of per-asset signal scores (single date) | superseded by `combine.py` (time series, no look-ahead) |
| `portfolio/risk.py` | sample and **Ledoit-Wolf** covariance; single-period stress P&L | `construct.py` uses its own sample covariance; the allocator (§8) calls the same Ledoit-Wolf estimator itself |
| `portfolio/risk_analytics.py`, `advanced_analytics.py` | VaR/CVaR and account-level analytics | serve the dashboard, not research |

---

## 8. The cross-sleeve allocator (WP-5.1, adopted 2026-11-04, decision DX9)

Code: `alpha_research/portfolio/allocator.py`, called by `backtests/runners/allocator_book.py`. A
**sleeve** is a set of unit weights, today one asset class. Once a month, on data up to the close:

1. inside a sleeve, equal risk per ETF: weight proportional to $1/\sigma$ over 63 days;
2. across sleeves, **ERC** (equal risk contribution) on a **Ledoit-Wolf** covariance of the
   sleeves' returns over 252 days: solve for $w$ such that
   $w_j (\Sigma w)_j = \frac{1}{J} w^\top \Sigma w$ for every sleeve $j$, each share at most 40%;
3. the sleeves are netted into one book, scaled to a volatility target of 10% on the ETFs' own
   Ledoit-Wolf covariance, with gross at most 1.5 and a cap of 25% per ETF. The cap acts after the equal-risk step, so the
   real shares are not equal (M-020, the same five sleeves without the volatility target and steps 4 and 5: stocks 30%, credit 25%, commodities 22%,
   inflation bonds 14%, Treasuries 9%);
4. the trend gate (§4) multiplies each weight; what it cuts goes to SGOV or BIL;
5. the drawdown tiers (§6) are checked every day on the book's simulated value.

Whole shares come after that (§5). The review replays the book beside a 60/40 at the same volatility
and writes `allocator.json` and `correlation_matrix.json`. The one recorded book is
`rp_trend_book_v1` (runs `d8cba4eb` and `cc1feaca`,
[results](../../alpha_research/research/strategies/rp_trend_book_2026-11-04/results.md)).

**A newly listed ETF (G126, 2026-12-13).** Its sleeve wants it after 63 returns; the covariance in
step 3 needs 126, about half a year. `short_history` says what a rebalance does in between:

| `short_history` | what happens | used by |
|---|---|---|
| `leave_out` | the book rebalances without the new ETF, and the other ETFs of its sleeve carry its weight until it has 126 returns | the default of `allocate()`; a new `allocator_book` spec must set it (`tests/unit/test_allocator.py` checks every manifest in the pool) |
| `skip_rebalance` | the whole book skips the month and keeps every old target, the trend gate's included | the default of the `allocator_book` runner, only so that the two recorded runs replay unchanged |

Intuition: EMB listed in December 2007 and had 68, 90 and 111 returns at the ends of March, April
and May 2008. Under `skip_rebalance` that one new fund kept the whole book at its February weights
until July: at the end of May it still held 22% in SHY, where the rule asked for 2%. Under
`leave_out`, `allocator.json` lists each such date with the ETF and its number of returns. A skipped
rebalance is logged as a warning under both.

---

## 9. Known gaps and questions for finer studies

Each item is a self-contained study. An exploratory study goes under `knowledge/studies/` (no gates,
data ≤ 2025-09-30, DX42). A test that will decide what goes into a book is a pre-registered trial and
counts toward `n_trials`.

| # | Question | Why it matters | Suggested method |
|---|---|---|---|
| 1 | Naive risk parity (inverse vol, equal class budgets) vs true ERC within the core | step 2 ignores correlations: e.g. IEF/TLT/TIP may share one risk factor but get separate budgets | risk-contribution decomposition of the current core over time; ERC vs naive at matched vol |
| 2 | Sample vs Ledoit-Wolf vs EWMA covariance in the vol target | the 252-day sample covariance lags regime shifts and is noisy for 20+ ETFs | realised vs ex-ante vol tracking error; vol-target hit rate by regime |
| 3 | Vol estimator for position sizing (63-day realised vs EWMA vs blended) | sizing reacts slowly into crises, exactly when the gate matters | forecast-vs-realised vol regression; crisis-month entry exposure |
| 4 | Gate shape: `scale` vs `threshold`, floor and cap | the trend gate is 62% idle on average; a softer floor may keep more carry | gate-shape sweep on the equity RP book (each shape a trial) |
| 5 | Where gated-out weight goes: cash vs short bonds vs redistribution to un-gated sleeves | parking in SGOV costs return in calm periods | compare at matched vol on the overlay book |
| 6 | Rebalance cadence (monthly vs weekly vs daily check + band) and band width | turnover 3–4×/yr for gated books; cost vs tracking | replay at $50k / $100k with band 0.5 / 1 / 2%; cost drag vs tracking error |
| 7 | Gross 1.5× core variant | the overlay study declared it up front; vol target at 10% with gross 1.0 often binds | portfolio vol hit rate and crisis months with gross 1.0 vs 1.5 |
| 8 | Combining several conditioners (trend + stock–bond ρ + VIX term) | each alone is weak or fails; together they may cover different crises | pre-registered joint gate; watch multiplicity |
| 9 | Drawdown tiers: path effects of halve-at-−10%, flatten-at-−20% | tiers can lock in losses and miss rebounds | simulate the tiers on the core and the overlay; time to recover |
| 10 | Sleeve-level risk contribution through time | the 40% cap may bind for equity in calm markets | rolling risk-contribution chart of the WP-5.1 book |

When a study answers one of these, add its folder (and IDEAS card, if any) to this table.
