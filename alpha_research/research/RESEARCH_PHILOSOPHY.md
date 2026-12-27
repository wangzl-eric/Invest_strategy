# Investment Research Philosophy & Methodology
# 2026-10-01: pointer to EXECUTION_PLAN v2 (decisions, tracks and gates revised)
# 2026-10-23: WP-0.6 — gate tables replaced by a pointer to factory_config.yaml; agent team retired
# 2026-12-20: pointer line on the tradable universe — new specs follow universe version 2 (RF-TEAM G184, DX144/DX159/DX163)
# 2026-12-13: §3a — the research loop for one idea (owner decisions DX136, DX137): failure review, fit on the training years, compare in the book, confirm once out of sample

> **2026-10-01 — read with `EXECUTION_PLAN.md` v2.** v2 (owner-approved) revises the strategy
> mix (§1), the gate values (§4) and the division of labour (§8): tradable = personal-trading
> compliance list (superseded for new specs by DX144, 2026-12-16: `factory_config.yaml` →
> `universe_rules`), ETFs long-only; tracks A cross-asset trend / C Treasury duration / B
> commodity-ETF carry / D equity sleeve; spanning-alpha-led gates with evidence-tiered DSR; persona
> agents retired. Where this file and v2 or `factory_config.yaml` disagree, those win. This file is
> folded into `PLAYBOOK.md` in WP-2.6.

> Created 2026-06-12 (Zelin, with Claude). Canonical statement of how research is done on
> this platform — synthesized from `next_gen_investment_plan.md` (the brief),
> `EXECUTION_PLAN.md` (locked decisions D1–D8), the 2026-03 PM review cycle, and the
> lessons earned from seven reviewed strategy proposals (4 rejected). Operative docs:
> `docs/guides/strategy_pool_workflow.md` (how), the research tracker (history: `make tracker`; one entry
> file per PR under `tracker/`, the old `STRATEGY_TRACKER.md` frozen on 2026-12-21, G220).
> Update this file when a principle changes — and log why in the tracker.

---

## 0. Document canon — this is the single source of truth

**This document is the constitution for how we invest** (the *why* — the science and the
art). It does not restate the logistics or the numbers; it **points** to them. When in
doubt, start here, then follow the map. One subject, one owning document — no duplicated
specs.

| Layer | Question it answers | Owning document |
|---|---|---|
| **Why / principles** (science + art) | *Why this edge, what rigor, what discipline* | **this file** — the constitution |
| **How it's orchestrated** (logistics) | *Which idea to work, stage flow, WIP, factory rigor* | `docs/guides/alpha_factory_workflow.md` |
| **Team collaboration & feedback** | *The adversarial challenge loop, hard-stops, who-challenges-whom, knowledge capture* | `docs/guides/alpha_factory_workflow.md` §7 + `docs/archive/agent_team/claude_agents/*.md` (per-role protocols) |
| **The numbers** (tunables) | *Every threshold, limit, weight, gate value* | `alpha_research/research/factory/factory_config.yaml` |
| **The commands** (hands-on) | *How to actually run manifest → review → pool* | `docs/guides/strategy_pool_workflow.md` |
| **The build plan** | *Locked decisions D1–D8, work packages, phase gates* | `EXECUTION_PLAN.md` |
| **The history** | *What was decided/changed and why, dated* | `alpha_research/research/tracker/` (one entry file per PR, since 2026-12-21) + the frozen `STRATEGY_TRACKER.md`; one view: `make tracker` (`docs/guides/research_tracker.md`) |
| **The origin brief** *(historical)* | *The original goal statement* | `next_gen_investment_plan.md` |

**Precedence when documents disagree:** numbers → `factory_config.yaml` wins (fix the
prose); locked decisions → `EXECUTION_PLAN.md` (D1–D8) wins; everything else →
**this file** wins. Any change to a principle, gate, or tunable requires a
tracker entry (an entry file under `alpha_research/research/tracker/`).

*Superseded docs are archived under `docs/archive/` with tombstones — they are history,
not live specs: `QUANT_PLATFORM_VISION.md` (Mar-2026 platform essay) and
`RESEARCH_COLLABORATION_MODEL.md` (pre-factory, notebook-era; its 11-gate checklist and
capital policy were absorbed here and into `factory_config.yaml`).*

---

## 1. What we are building, in one paragraph

A solo-operated, milestone-gated multi-asset platform on IBKR targeting **3–4 genuinely
uncorrelated return streams** (ETF rotation, CTA futures trend/carry, factor-ETF rotation)
blended to **~10% portfolio volatility**, with per-strategy net Sharpe expectations of
**0.4–0.8** and a blended target of **0.8–1.2**. Capital is $25k–$100k. Anything claiming
more than ~1.5 net Sharpe for retail systematic trading is treated as evidence of
overfitting, not of skill.

## 2. First principles

1. **The backtest is the null hypothesis, not the evidence.** Every attractive result is
   assumed overfit until it survives the rigor battery (§4). We deflate for the trials we
   ran, not the trials we remember running.
2. **Costs and data realism come before alpha.** A strategy is its *net* return stream
   under honest costs, point-in-time data, and executable position sizes at our capital.
   This is why single-name equity L/S was cut (IBKR per-order minimums ≈ 4–5%/yr drag at
   our size) and why CTA waits for a real futures cost/roll model.
3. **Beat the dumbest credible alternative or don't ship.** Every review runs an
   equal-weight baseline automatically. Sector rotation's first honest run: Sharpe 0.84 vs
   EW 0.83, cash included (over cash 0.747 vs 0.707, run dbc75d7c, or 0.727 when a fund not yet listed takes no slot, the
   rule of review set 5; retired 2026-10-02) — that gap, not the 0.84, is the finding.
4. **Pre-commit, then measure.** Signal rules, parameter choices, and promotion/demotion
   thresholds are written down *before* the backtest (in the proposal and the manifest).
   Changing them afterward requires bumping `n_trials` — the deflation follows you.
5. **Economic rationale is a hard requirement.** Every proposal must explain *why the edge
   exists and who is on the other side* (risk premium, behavioral, structural/flows) with
   literature support — and literature briefings must include *contradicting* evidence, not
   just confirmation.
6. **Process over outcome.** A REVISE verdict on a marginal strategy is the system working,
   not failing. We promote on rule satisfaction, demote on rule violation, and treat
   gate overrides as audited, written exceptions — never silent ones.
7. **The researcher is the scarcest resource and the biggest risk.** The agent team
   amplifies throughput, but the solo decision-maker's discretion is where overfitting,
   goalpost-moving, and narrative-fitting enter. The machinery (manifests, gates, audited
   state history) exists chiefly to constrain *us*, not the market.

## 3. The lifecycle

```
Data ──► Research ──► Registration ──► Portfolio ──► Paper ──► Live ──► Monitoring
 ▲         (idea → proposal →           (manifest →   (vol-      (ops    (rule-based
 │          weights entrypoint)          review →      budgeted   gate)   health checks,
 │                                       pool)         blend)             decay stats)
 └──────────────────────────── feedback: realized PnL, decay, regime drift ─────────┘
```

Phase status lives in `EXECUTION_PLAN.md`. Phase 1 (reproducible research loop + pool) is
implemented; Phases 2–4 (futures data + CTA/factor tracks, paper deployment, go-live +
refinement) are gated on it.

## 3a. The research loop for one idea

*Owner decisions DX136 and DX137, 2026-12-13.* An idea is worked on until it is understood, not
tried once and dropped. The loop has three steps and one habit.

**The habit: a failure is traced, not filed.** Start from the idea and why it could work (who,
pressure, trace, returns). When a check, look, screen or review fails, go into the data and find
which link missed its line and why, case by case; compare the choices the hypothesis fixed by
assumption (what is protected, which assets, which action) on the same events; then back out what
logic is missing and state it as a refined hypothesis. "This signal does not work, next signal" is
not a result. Procedure: the `failure-review` skill; from IDEA-094 on `eda check` refuses a close
recommendation without it.

**Step 1 — fit on the training years.** On data up to 2021-12-31 an idea may be refined and
re-tried as often as the failure review needs. These runs are not trials. Every one is logged
(`sandbox_log.jsonl` in the study folder) and the report lists all of them, the bad with the good.
The rule that picks the variant to carry forward is written before the returns are read.

**Step 2 — put it back into the book, on one level.** The chosen variant is run inside the base
book on the training years and set beside the books it has to beat (the recorded book without it,
plus 60/40 and SPY), scaled to the same volatility and to the same maximum drawdown. Judged on
Sharpe together with maximum drawdown, Calmar, the worst month, skew, beta and the crisis months,
with an interval on the difference. Still no trial.

**Step 3 — confirm once, out of sample.** Only if step 2 shows an improvement: one design is
frozen and committed, and it is run once on the untouched years (from 2022-01-01). That run is the trial and the only verdict. One design, not several; the
untouched years can be opened once for a family of ideas, and nothing from them is read before.

**What does not change.** Thresholds are not loosened. A recorded verdict is never re-run (DX52).
An idea that used step 1 cannot take its verdict from a test that includes the training years.
The counting rule and its checks for step 1 and step 3 land as a new versioned rule set (lead goal
G133) that needs the owner's word; until it is merged, such an idea is not screened.

## 4. Methodology: the rigor battery

Every strategy enters the pool through one door —
`python -m alpha_research.review run <manifest>` — which enforces, in order:

| Layer | Discipline | Why it exists |
|---|---|---|
| **Data** | PIT-shifted macro (publication lags, default-on); QC preflight (missing bars, stale prices, extreme returns, coverage) | CPI look-ahead and silently stale caches are the two data failures we've actually caught here |
| **Engine** | Vectorized weights-contract backtest; weights at *t* use data ≤ *t*; execution shift applied by the engine, never by the strategy | One canonical engine, one place to audit look-ahead |
| **Baseline** | Equal-weight buy-and-rebalance over the same universe, same costs | Lesson L1/L6: most "alpha" is beta plus complexity |
| **Significance** | PSR (vs SR\*=0), DSR (deflated by declared `n_trials`), MinBTL vs sample length, block-bootstrap CI | Multiple-testing honesty; a 14-year monthly strategy with 10 trials is *marginal*, and the numbers should say so |
| **Robustness** | Cost sensitivity 1×/2×/3×; every numeric parameter ±20%/±40%; walk-forward segment Sharpes | Edges that die at 2× costs or ±20% parameters are noise |
| **Portfolio fit** | Pairwise correlation and spanning alpha vs every active pool strategy | We are buying diversification, not collecting strategies |
| **Regime honesty** | Regime-conditional Sharpe (vol terciles) | A strategy that only works in low-vol is a different product |

**Gates and kill thresholds** (promotion gates, evidence-tiered DSR, spanning alpha, kill
thresholds, paper→live checks) live in one place only:
`alpha_research/research/factory/factory_config.yaml` (`gates:`), read by the review through
`alpha_research.factory`. Manifests may tighten them, never loosen them. This file does not
restate the numbers.

## 5. Lessons we paid for (from rejected strategies — full detail in the tracker)

- **L1** Benchmark vs equal-weight from Round 1 — Vol-Scaled Momentum had *negative* alpha vs EW.
- **L2** Mean-variance optimization with tight constraints adds noise, not alpha; prefer ranking-based allocation.
- **L3** Vol targeting does not fix crash risk for long-only equity (backward-looking vol can't see shocks coming).
- **L4** VRP is a crisis indicator, not an alpha signal, once you control for market/momentum.
- **L5** Position-sizing overlays face a structural headwind — they must *add* Sharpe (≥ +0.15), not merely reduce drawdown.
- **L6** Always compare against the simplest alternative (VRP lost to trailing vol on every metric).
- **L7** Daily rebalancing of regime signals generates catastrophic turnover (2,430%/yr observed).
- **L8** Short-term reversal is dead at the liquid sector-ETF layer — negative *even gross* (the premium lives in illiquid single names; the liquid cross-section shows short-horizon continuation). A VIX/regime gate adds nothing over a cheaper trailing-vol gate (re-confirms L4/L6). [`vol_conditioned_reversal`, 2026-06-14]

These are now structural where possible: L1/L6 are automated in the review pipeline; L7 is
why rebalance frequency is a manifest field reviewed against turnover; L2/L5 are PM-review
checks.

## 6. Portfolio construction & risk philosophy

- **Strategies are the assets.** Allocation happens over strategy return streams
  (risk-parity baseline with shrinkage, vol-targeted to ~10%), not over tickers. Capital
  fractions, not fully-invested weights — futures margin makes `Σw=1` the wrong constraint.
- **Designed for 15–20% max drawdown, survivable to 25–30%.** The vol target is the budget
  the optimizer manages to; drawdown is the constraint we size capital around.
- **Diversification is counted in correlations, not strategy count.** Three streams at
  pairwise ρ < 0.4 beat five at 0.7 — "done" is blended-portfolio behavior, not a number
  of pool entries.
- **Tax-aware tilt (taxable account):** futures get 60/40 treatment; monthly-turnover ETF
  strategies generate short-term gains — a structural argument for weighting the CTA track
  up at equal expected Sharpe.

## 7. Deployment & promotion philosophy

- **Paper trading validates operations and consistency, not performance.** 3–6 months of
  daily returns cannot statistically separate Sharpe 0.8 from 0. The `paper → live` gate is
  therefore: a clean unattended-ops record, returns within the backtest's PSR confidence
  band, realized vol within ±25% of design, zero unexplained reconciliation breaks.
- **Capital ramps 25% → 50% → 100%**; live capital touches only promoted strategies.
- **Demotion is mechanical.** Retire/refit rules are written in the manifest at
  registration; monthly health reports (decay rate, half-life, tracking error) trigger
  them. Overrides require a written, audited reason in the pool's state history.

## 8. Division of labor

| Who | Owns |
|---|---|
| **Zelin (solo PM/owner)** | All go/no-go decisions: promotion, demotion, capital, data spend, design changes (D1–D8) |
| **Claude sessions** | Proposals, adversarial review, implementation and tests, under EXECUTION_PLAN.md v2 (the persona agent team and Cerebro were retired in WP-0.5b/0.6; definitions archived under `docs/archive/agent_team/`) |

The review pipeline renders verdicts; **only the human promotes.**

## 9. Standing red flags

Treat any of these as a stop-and-investigate, regardless of how good the headline looks:

- Net Sharpe > 1.5 on a daily/monthly retail strategy → assume overfitting or a data bug.
- Backtest improves when costs are added, or is insensitive to 3× costs → engine bug.
- Strategy Sharpe ≫ equal-weight baseline with long-only construction → check for a
  hidden beta or look-ahead.
- Macro signal that "works" with raw FRED reference dates but dies PIT-shifted → it was
  never real.
- A trend strategy uncorrelated (< 0.3) with the SG Trend index → broken data or broken
  signal, not originality (Phase 2 check).
- The urge to relax a gate *after* seeing the result it blocks — that urge is the
  documented failure mode this entire document exists to prevent.
