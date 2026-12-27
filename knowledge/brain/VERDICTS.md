# VERDICTS — what we tried and what happened

*Append-only record of tested outcomes. Rescued 2026-08-18 from
`knowledge/domains/KNOWLEDGE_{EQUITY,FX,MACRO,VOL}.md` (41 failure-mode lines, 22 verdict lines,
heavily duplicated) and reconciled against `alpha_research/research/STRATEGY_TRACKER.md` and the live
pool (`python -m alpha_research.pool list`), which are the authorities where they disagree.*

> **Why this file is the most valuable layer in the brain.** A mechanism is a hypothesis; a verdict is
> a receipt. These 13 records cost multi-round PM reviews to obtain and were sitting in a knowledge base
> whose intake had never been installed. `VERDICT-NNN` IDs are permanent.

---

## The two patterns

Compressing 13 verdicts loses almost nothing, because they fail in only two ways:

**1. Five of thirteen never got tested at all — they died on data access, not on economics.**
[VERDICT-003](#verdict-003), [VERDICT-004](#verdict-004), [VERDICT-008](#verdict-008),
[VERDICT-009](#verdict-009), [VERDICT-010](#verdict-010). Not one was rejected because its idea was
bad; each was rejected because a series, a sector classification, a fundamentals pipeline or an account
permission was missing. **The binding constraint on this platform's research has been data reach, not
idea quality** — which is the same conclusion the mechanism pool's calibration record reaches from the
other direction (no idea scored testability 1; the modal 3 is registry wiring, not proprietary data).
The operational read: *cost the data before costing the research*, and treat a registry gap as a
one-line fix rather than a rejection.

**2. Of the two that were properly tested, both died the same death — a risk-reduction mechanism
mistaken for an alpha source.** [VERDICT-001](#verdict-001) and [VERDICT-002](#verdict-002). Vol
targeting and a VIX regime overlay both reduced drawdown, and in both cases the reduction was
mechanical from lower average exposure — reproducible with a cash allocation and worth no fee. The rule
extracted: **an overlay must be shown to add alpha, not to subtract risk**, benchmarked from round one
against both equal-weight and a trailing-vol baseline. See [[CONCEPT-002-volatility-risk-premium]] and
[[CONCEPT-009-time-series-momentum]] for the machinery each was built on.

---

## The record

<a id="verdict-001"></a>
### VERDICT-001 · vol_scaled_momentum — REJECTED

`equity` · 2026-03-15 · rejected after **3 rounds** · [`vol_scaled_momentum_2026-03-13_rejected`](../../alpha_research/research/strategies/vol_scaled_momentum_2026-03-13_rejected/proposal.md)

**Numbers.** −3.32% alpha vs equal-weight · IS/OOS ratio 0.35 · max drawdown −32%.

**Why it failed.** Vol scaling did not fix crash risk for a long-only equity book, because a
backward-looking vol estimate cannot react to a sudden shock — it begins cutting exposure only after
the drawdown is underway. The drawdown reduction it did deliver was mechanical from lower average
exposure. Separately, mean-variance optimisation under tight constraints added noise rather than alpha;
ranking-based allocation dominated it.

**Transferable lesson.** Benchmark against equal-weight from round one — this was missed until round
three, and it was decisive. Drawdown reduction is not alpha: if a cash allocation reproduces the
effect, there is no edge to pay for.

**Bears on.** [[CONCEPT-009-time-series-momentum]] · [IDEA-009](../reports/IDEAS.md#idea-009)
(hedge efficacy scales with crash duration — the same latency argument, reached from a book)
· [IDEA-037](../reports/IDEAS.md#idea-037)

<a id="verdict-002"></a>
### VERDICT-002 · vix_regime (VRP + term structure) — REJECTED

`vol` · 2026-03-15 · rejected after **2 rounds** · [`vix_regime_2026-03-15_rejected`](../../alpha_research/research/strategies/vix_regime_2026-03-15_rejected/pm_review.md)

**Numbers.** MinBTL = **3,968 years** — statistically indistinguishable from chance · spanning alpha
t = −0.18 after controlling for market beta and momentum · VIX overlay cut Sharpe 0.503 → 0.206
(−59%) · signal *did* have predictive content (Q5 t = 9.45; crisis interaction t = −3.77).

**Why it failed.** The strongest single lesson in the file: **predictive signal content did not
translate into tradeable alpha.** The signal genuinely forecast crisis, and the strategy still had no
incremental alpha, because beta reduction is not alpha generation. It was also dominated on *every*
metric by a simple trailing-volatility baseline, so even the risk-management case did not survive.

**Transferable lesson.** Always run the regime signal against a trailing-vol baseline before believing
it. Require a minimum improvement (+0.15 Sharpe was the standard set) from any overlay. Position-sizing
overlays carry a structural headwind in a secular bull market — being out of the market has a cost that
is invisible in drawdown statistics.

**Do not confuse this with the cross-sectional sort.** A VIX-*level* regime overlay (rejected here) and
a VIX-*beta* cross-sectional sort ([[CONCEPT-008-idiosyncratic-volatility-puzzle]]) are different
constructs; the KB flagged this explicitly and it remains the live confusion risk.

**Bears on.** [[CONCEPT-002-volatility-risk-premium]] · [IDEA-003](../reports/IDEAS.md#idea-003) ·
[IDEA-031](../reports/IDEAS.md#idea-031) · [IDEA-045](../reports/IDEAS.md#idea-045)

<a id="verdict-003"></a>
### VERDICT-003 · yield_curve steepener/flattener — REJECTED

`rates` · 2026-03-13 · [`yield_curve_2026-03-13_rejected`](../../alpha_research/research/strategies/yield_curve_2026-03-13_rejected/proposal.md)

**Why it failed.** Insufficient data depth, and no alpha source identifiable beyond macro timing.
A data-reach rejection, not an economic one.

**Standing note.** The mechanism pool has since produced curve ideas with named counterparties that
this verdict did not consider — [IDEA-005](../reports/IDEAS.md#idea-005) (issuance mix plus taper
locates the squeezed sector from public calendars) and [IDEA-007](../reports/IDEAS.md#idea-007) (term
premium vs risk-neutral transmission). **Neither is testable on JGBs here, but the US transposition
is reachable.** If curve work is revisited, it should start from those rather than from macro timing.

**Bears on.** [[CONCEPT-001-term-premium]] · [[CONCEPT-010-free-float-and-price-insensitive-holders]]

<a id="verdict-004"></a>
### VERDICT-004 · commodity_momentum + inflation — REJECTED

`commodities` · 2026-03-13 · [`commodity_momentum_2026-03-13_rejected`](../../alpha_research/research/strategies/commodity_momentum_2026-03-13_rejected/proposal.md)

**Why it failed.** Insufficient data and implementation complexity. Again data reach, not economics.

**Standing note.** `DBC`, `UUP`, `EFA`, `EEM` and `TIP` are confirmed *physically present or definable*
yet raising `ValueError` through `get_data` — a registry gap of roughly one line each in
[`ticker_map.py`](../../alpha_research/quant_data/ticker_map.py), not a data gap. The commodity
literature is also unusually strong ([[CONCEPT-009-time-series-momentum]]).

**Bears on.** [IDEA-037](../reports/IDEAS.md#idea-037) · [IDEA-013](../reports/IDEAS.md#idea-013)

<a id="verdict-005"></a>
### VERDICT-005 · fx_carry + momentum — CONDITIONAL

`fx` · 2026-03-13 · conditional after **1 round** · [`fx_carry_2026-03-13_blocked`](../../alpha_research/research/strategies/fx_carry_2026-03-13_blocked/proposal.md)

**Numbers.** Pure carry, unhedged: Sharpe ≈ 0.3, dominated by crash events.

**Condition.** Pure carry with no momentum filter is exposed to crash risk and was not approvable
standalone.

**Live defect found later, from the reports lane.** The proposal ranks on raw rate differentials —
`carry_rank = rate_diffs.rank(axis=1, pct=True)` — which is exactly the construction
[IDEA-019](../reports/IDEAS.md#idea-019) identifies as a selector that fails to span total expected
return, and [IDEA-023](../reports/IDEAS.md#idea-023) shows the funding leg is a first-order choice the
signal does not expose at all. **This verdict is the clearest case in the brain of a report idea
landing directly on committed code.**

**Bears on.** [[CONCEPT-007-carry-crash-asymmetry]] · [IDEA-003](../reports/IDEAS.md#idea-003) ·
[IDEA-019](../reports/IDEAS.md#idea-019) · [IDEA-023](../reports/IDEAS.md#idea-023) ·
[IDEA-026](../reports/IDEAS.md#idea-026)

<a id="verdict-006"></a>
### VERDICT-006 · equity_momentum (cross-sectional) — CONDITIONAL

`equity` · 2026-03-13 · conditional after **3 rounds** · [`equity_momentum_2026-03-13_blocked`](../../alpha_research/research/strategies/equity_momentum_2026-03-13_blocked/proposal.md)

**Status.** Conditional, awaiting a full round-one with proper factor analysis (alphalens-reloaded was
installed for this). Cross-sectional 12−1 momentum is among the most replicated factors, so the open
question was never existence but implementation in a highly efficient large-cap universe.

**Standing caution.** US large-cap is efficient enough that any claimed Sharpe above 1.0 requires
extraordinary evidence.

**Bears on.** [[CONCEPT-009-time-series-momentum]] · [[CONCEPT-005-effective-sample-size]] ·
[IDEA-018](../reports/IDEAS.md#idea-018)

<a id="verdict-007"></a>
### VERDICT-007 · sector_rotation (macro-linked) — CONDITIONAL

`equity/macro` · 2026-03-13 · conditional after **4 rounds** — the most-reviewed strategy on record ·
[`sector_rotation_2026-03-13_conditional`](../../alpha_research/research/strategies/sector_rotation_2026-03-13_conditional/proposal.md)

**Status.** Four rounds without resolution. Its successor is registered in the pool as
[VERDICT-012](#verdict-012).

**Bears on.** [IDEA-036](../reports/IDEAS.md#idea-036) · [IDEA-019](../reports/IDEAS.md#idea-019) ·
[[CONCEPT-003-risk-contribution-vs-capital-weight]]

<a id="verdict-008"></a>
### VERDICT-008 · GS Defensive Sector Rotation — REJECTED (data)

`equity` · 2026-03-17 · from [`goldman_sachs_strategy_assessment_2026-03-17.md`](../../alpha_research/research/goldman_sachs_strategy_assessment_2026-03-17.md)

**Why it failed.** No sector-classification data pipeline. The alternatives priced at the time were a
Norgate subscription at \$5K+/yr or a ~6-month valuation-pipeline build. Rejected on cost, never on
merit.

<a id="verdict-009"></a>
### VERDICT-009 · GS HALO factor (High Asset, Low Obsolescence) — REJECTED

`equity` · 2026-03-17

**Why it failed.** Two independent reasons: no fundamental-data pipeline, **and** the factor definition
itself was too vague to implement. The only verdict in the file rejected partly for
under-specification — worth remembering as its own failure mode, since a vague factor cannot be
falsified and will absorb unlimited research time.

<a id="verdict-010"></a>
### VERDICT-010 · GS Geographic Rotation — REJECTED (access)

`equity` · 2026-03-17

**Why it failed.** No international equity data, and the IBKR account lacks international permissions.
An account-permission constraint, which is the cheapest of all constraints to check first and was
checked last.

<a id="verdict-011"></a>
### VERDICT-011 · GS Quality + Safe-Haven overlay — APPROVED for research

`equity` · 2026-03-17 · priority 2

**Why it passed.** The only one of the four GS ideas that was implementable with instruments already
reachable: `QUAL`/`USMV` for the quality sleeve, `GLD`/`USO` and `JPY`/`CHF` for the safe-haven leg.
Approved *for research*, not for capital — the distinction matters and this is not a pool entry.

**Open.** Whether it was ever taken up is not recorded anywhere I can find; there is no
`quality_safe_haven` strategy folder. **Treat as an unclosed loop.**

<a id="verdict-012"></a>
### VERDICT-012 · sector_rotation_v1 — REVISE (pool), retired 2026-10-02

`etf_rotation` · 2026-06-12 · pool state **retired** · run `0f63c0e1`

**Status.** Retired. The first run printed a Sharpe of 0.841 with cash included; over cash the re-test (run
`dbc75d7c`) gives 0.747 against 0.707 for equal weight (0.727 when a fund not yet listed takes no slot, the rule of
review set 5), and it fails three gates (deflated Sharpe, history length, alpha over the benchmarks). One of its three
macro rules, the high-yield spread, had no data before November 2023, so
neither the strategy as written nor that rule was tested. The pool also holds `rp_trend_book_v1` (candidate, run
`d8cba4eb`). *(Corrected 2026-12-23.)*

**Bears on.** [VERDICT-007](#verdict-007) (its predecessor) · [IDEA-036](../reports/IDEAS.md#idea-036)

<a id="verdict-013"></a>
### VERDICT-013 · vol_conditioned_reversal — REJECTED, with a state discrepancy

`vol` · 2026-06-13 · [`vol_conditioned_reversal_2026-06-13_rejected`](../../alpha_research/research/strategies/vol_conditioned_reversal_2026-06-13_rejected/proposal.md)

**Status.** The strategy folder is marked `_rejected`, and it is the most heavily documented strategy
in the repo (hypothesis, three proposal drafts, PM review, preliminary results, owner decisions, a
sample professional report).

**Discrepancy to reconcile — flagged, not resolved.** A manifest exists at
`alpha_research/research/pool/vol_conditioned_reversal_v1/manifest.yaml`, but the strategy does **not
appear in the pool database** (`python -m alpha_research.pool list` returned only `sector_rotation_v1` then, and also `rp_trend_book_v1` since 2026-11-04).
So a rejected strategy carries a pool manifest while not being registered. Either the manifest is a
leftover from an intended registration, or a registration was lost. **Recorded here rather than
guessed at.**

**Bears on.** [[CONCEPT-002-volatility-risk-premium]] · [IDEA-003](../reports/IDEAS.md#idea-003) ·
[IDEA-044](../reports/IDEAS.md#idea-044)

<a id="verdict-014"></a>
### VERDICT-014 · time-series timing of long-only ETFs — REJECTED (pattern)

`macro` · 2026-11-09 · **REJECTED** (five quick screens, one lesson)

**What happened.** Five time-series timing signals, each a single macro or positioning state applied to
a long-only ETF book, failed the quick screen the same way: the equal-weight baseline's IC was larger
than the signal's, so the signal added no information beyond holding the book.
IDEA-016 reserve drain (IC 0.148 vs equal-weight 0.182, [Experiments](https://app.notion.com/p/41004b45ecf3819bbf10d563148a1d4a)),
IDEA-040 trend saturation (IC −0.044, wrong sign, [Experiments](https://app.notion.com/p/41004b45ecf381c9acd1e0b6b36946cd)),
IDEA-051 dollar trend (IC −0.038 vs 0.081, [Experiments](https://app.notion.com/p/41104b45ecf381b9bbe2dca2a615d428)),
IDEA-052 VIX spike (IC 0.076 vs 0.121, [Experiments](https://app.notion.com/p/41104b45ecf381d38beffde58f3f16da)),
IDEA-054 oil shock, added 2026-11-09 pm (IC 0.050 vs equal-weight 0.095, [Experiments](https://app.notion.com/p/41204b45ecf38114b048d55c8134c357)).

**Transferable lesson.** On a long-only ETF book, the time-series IC of a slow state is dominated by
the assets' own drift: any score that is positive most of the time inherits the equity premium, and the
equal-weight baseline already owns it. A timing idea has to beat equal-weight's IC, not zero, and the
quickest pre-check is whether the score is mostly one sign. Cross-sectional or market-neutral forms
(where drift cancels) are the honest test of a state variable. Cheap to know before spending trials.

**Bears on.** [VERDICT-001](#verdict-001) · [VERDICT-002](#verdict-002) ·
[IDEA-016](../reports/IDEAS.md#idea-016) · [IDEA-040](../reports/IDEAS.md#idea-040) ·
[IDEA-051](../reports/IDEAS.md#idea-051) · [IDEA-052](../reports/IDEAS.md#idea-052) ·
[IDEA-054](../reports/IDEAS.md#idea-054)

---

<a id="verdict-015"></a>
### VERDICT-015 · oil-to-equity slow reaction on ETFs — REJECTED (pattern)

`macro` · 2026-11-10 · **REJECTED** (two quick screens, one mechanism in two forms)

**What happened.** The published claim that equity markets price oil moves in slowly was tested twice
on the core-pool ETFs, at a one-month horizon. As a time-series state (IDEA-054, minus the 21-day USO
change on six broad equity ETFs) it lost to the equal-weight drift (IC 0.050 vs 0.095,
[Experiments](https://app.notion.com/p/41204b45ecf38114b048d55c8134c357)); in the cross-sectional form
that cancels the drift (IDEA-055, each ETF's partial oil beta net of SPY times the USO move, ranked across
12 equity ETFs) it was zero and slightly wrong-signed (rank IC −0.013, NW t −0.63, folds 2/5 positive,
[Experiments](https://app.notion.com/p/41304b45ecf38136ae31c0654dab4dca)).

**Transferable lesson.** Removing the drift did not uncover an effect: at the ETF and monthly level the
oil leg of each market is already in its price. The published under-reaction (2007–2008 papers, country
indices and industries) does not survive as a tradable ETF signal after 2007. A third oil-diffusion card
needs a genuinely different object (true exporter markets, industries, large-move events only), not
another horizon or window.

**Bears on.** [VERDICT-014](#verdict-014) ·
[IDEA-054](../reports/IDEAS.md#idea-054) · [IDEA-055](../reports/IDEAS.md#idea-055)

---

<a id="verdict-016"></a>
### VERDICT-016 · slow signals across the 12 core equity ETFs — REJECTED (pattern)

`equity` · 2026-11-10 · **REJECTED** (two quick screens, two unrelated mechanisms, one cross-section)

**What happened.** Two cross-sectional quick screens on the same 12 core-pool equity ETFs (SPY, IWM, EFA,
EEM, EWJ, VGK, INDA, QUAL, USMV, IWD, IWN, IWO), each ranked at a one-month horizon, found nothing:
oil exposure net of the market (IDEA-055, rank IC −0.013, NW t −0.63,
[Experiments](https://app.notion.com/p/41304b45ecf38136ae31c0654dab4dca)) and same-window seasonality net of
each ETF's own average (IDEA-056, rank IC 0.016, NW t 0.85, folds 3/5, BH p 0.92,
[Experiments](https://app.notion.com/p/41404b45ecf381a387a4c14b945ac1e2)). In both runs the standard
baselines were about zero on this cross-section too (inverse-vol −0.009 / −0.001, 12-1 momentum −0.008 /
0.004).

**Transferable lesson.** This cross-section has little room for any slow signal: seven of its twelve
names are US equity styles that move together, so most of the month-to-month dispersion is a few
style and region spreads, and even momentum, the most robust cross-sectional factor, does not rank it.
A cross-sectional idea is better tested where the names differ in their drivers (across asset classes,
or across countries once more country ETFs are in the core pool), or on a book the idea can gate. A
signal that fails here is not evidence against its mechanism elsewhere; one that passes here would
need a strong reason.

**Bears on.** [VERDICT-014](#verdict-014) · [VERDICT-015](#verdict-015) ·
[IDEA-055](../reports/IDEAS.md#idea-055) · [IDEA-056](../reports/IDEAS.md#idea-056)

---

<a id="verdict-017"></a>
### VERDICT-017 · skip gates on a long-only trend book — REJECTED at triage (drift break-even)

`macro` · 2026-12-03 · **REJECTED at triage** (no card, no trial; power read 0.03 against 0.20, a reason abolished on
2026-12-21, DX165; its standard error came from made-up paths, no evidence, DX155)

*2026-12-24: the label records the triage of that day. Its only ground is gone, so nothing was refuted: the idea is
not tested. The arithmetic of the drift break-even below still holds.*

**What happened.** Theme trend-meta-ts (G31, PR #189) planned a meta-label that skips the long cells of
a fixed 12-1 trend rule on the core ETFs. The skip would fire when the fast trend, volatility or a
Kalman-filtered market state signalled a turn. A hand power read, from scores and unconditional moments
only, gave a pass probability of 0.031 per-asset, 0.029 date-level and 0.025 on the 2022–2025 time row.
Inputs: drift-only $IC_u$ 0.126 (1/0, h 63), true SE 0.0139 from synthetic paths (no evidence, DX155), BH z 2.008 at honest
n 9, prior lift $L$ 0.214 (the strongest literature reading, 0.43, halved). The theme closed under its
stop condition 1, and the reserved card IDEA-071 was released (its own read: keep share 0.604, below 0.20
on every route). Record: `alpha_research/research/themes/trend-meta-ts/` (`triage_g31.md`,
`close_memo.md`).

**Transferable lesson: the drift break-even rule.** On a long-only book a skip gate gives up the drift
of every cell it skips, so it starts below zero ([VERDICT-014](#verdict-014)'s drift, read as a
break-even):

$$\Delta IC = IC_u\,(\sqrt{p}\,(1+L) - 1), \qquad L_{\text{break-even}} = 1/\sqrt{p} - 1$$

Here $p$ is the keep share and $L$ the lift of kept long cells over the average long cell. The
break-even is **0.195 at $p$ 0.7** and 0.287 at $p$ 0.604. Skipped cells may earn at most
$1/(1+\sqrt{p})$ of the average long cell (0.54 at $p$ 0.7). A gate that knows nothing scores
$(\sqrt{p}-1)\,IC_u$, not zero. Before any skip, trim or cash gate on a long-only book:

1. compute its break-even at its own keep share;
2. compare the halved prior $L$ with it;
3. say on economic grounds why the skipped cells should do worse (a computed pass probability no longer decides,
   abolished 2026-12-21, DX165).

"Skipped trades earn nothing" ($L = 1/p - 1$) barely clears the break-even. Under the old
0.20 line (history, DX165) the per-asset route needed skipped cells to *lose* about 0.63× the average long cell (un-halved $L$ ≈ 0.70).

Routes that remove the drift term are a short leg (futures) or a switch between two similar assets.
The switch is a spread idea, not a meta-label on one asset's trend.

**Bears on.** [VERDICT-014](#verdict-014) · [VERDICT-001](#verdict-001) ·
[IDEA-040](../reports/IDEAS.md#idea-040) · [IDEA-066](../reports/IDEAS.md#idea-066)

---

<a id="verdict-018"></a>
### VERDICT-018 · long-only switch between similar ETFs — REJECTED at triage (one held-back pair)

`macro` · 2026-12-03 · **REJECTED at triage** (no card, no trial; power 0.025–0.085 against 0.20, a reason abolished on
2026-12-21, DX165; the paths were made up, no evidence, DX155)

*2026-12-24: the label records the triage of that day. Its only ground is gone, so nothing was refuted: the switch is
not tested. The pass rates below are history.*

**What happened.** Theme etf-pairs-rv (G36, PR #192; final G37) tested whether a long-only switch between
two similar ETFs (hold the leg below its 126-day trailing mean of the log ratio, rebalance every 22
sessions) could pass rule set 2's time-series screen on pairs nobody had read against each other. Groups
and the split were pushed before any data read. After the review's correction (theme_stop-6 F1: the
IDEA-064/066 EDAs had ranked GDX, GDXJ and SILJ), only **HYG–BKLN** is a clean held-back pair. The
screen's own `evaluate()` + `screen_checks()` on synthetic paths gives a joint pass rate of 0.025–0.085
over the literature spread IC range 0–0.06 (Gatev et al. 2006, Do & Faff 2010, Avellaneda & Lee 2010);
the two-pair book had 0.05–0.10. These rates come from made-up paths (no evidence, DX155). Under the old line (history,
DX165) a 0.20 rate needed a spread IC of about 0.12 with reversion near the 22-session hold (between run points 0.10 and 0.14); at half-life 63 or 126 the model cannot reach 0.20. Record: `alpha_research/research/themes/etf-pairs-rv/`
(`triage_g36.md`, `close_memo.md`).

**Transferable lessons.**

1. **A pair is one asset-year per year.** One pair over about 15 years is about 170 decisions at a
   22-session hold, overlapping under a 126-session lookback. The spanning alpha bar, the only one that
   cancels the legs' shared drift, moves too slowly with the IC. A pair or switch lens needs several clean
   held-back pairs before its test can tell an effect from noise.
2. **Check every cross-sectional EDA before calling a group unread.** A wide panel that ranks the legs
   against each other is a relative read. Here it cut the held-back side from two pairs to one.
3. **The IC-side bars of rule set 2 pass on drift for a long-flat switch (PP-074).** Implied by the
   priors on synthetic paths (the held-back legs' moments were never read): the undemeaned IC sits at
   0.03–0.07 with no effect, the BH bar passes on 0.33–0.47 of null paths and the half-life bar on
   0.72–0.83. Only the joint null rate (0.05 for two pairs, 0.025 for one) is free of the priors. Judge such specs by the
   spanning $t$. (The made-up paths show how the code behaves; they are no evidence about a market, DX155.)

Unlike a skip gate on one asset ([VERDICT-017](#verdict-017)), a switch removes most of the drift term
$(2q-1)(\mu_A-\mu_B)/2$ (about −0.02% a year for credit under the priors); its limit is breadth, not drift.

**Bears on.** [VERDICT-017](#verdict-017) · [VERDICT-014](#verdict-014) · [VERDICT-016](#verdict-016) ·
[IDEA-049](../reports/IDEAS.md#idea-049) · [IDEA-017](../reports/IDEAS.md#idea-017)

---

<a id="verdict-019"></a>
### VERDICT-019 · daily ML timing per core ETF — REJECTED at EDA (real data: the timed book trails holding the same ETFs)

`macro` · 2026-12-03 · **REJECTED at EDA** (card IDEA-071, no trial; one real-data look, read after the close, $t$ −2.28 against the idea)

**Which IDEA-071.** The number was reserved and released three times before: by G21/G22 (theme
etf-theme-xs), by G25/G26 (theme etf-macro-vol-ts) and by G31/G32/G35 (theme trend-meta-ts, the skip
gate of [VERDICT-017](#verdict-017)). None of those drafts became a card. This verdict is the card
written in theme etf-daily-timing (G39, owner direction DX61): **daily trend direction model + vol
sizing model per core ETF**.

**What happened.** Each of the 104 core ETFs is timed on its own, daily, long or cash. One LightGBM
model, trained on all 104 together, reads fast and slow trend features for the direction; a second one
reads volatility features (realised vol at two speeds, VIX, VIX/VIX3M) for the size. The EDA
(`knowledge/studies/2026-12-03_eda_etf_daily_timing/`, PR #195) found the input links hold: fast and
slow trend agree on 62% of days, vol persistence 0.604, VIX bursts last a median 2 sessions. The test
could not see the edge the card expects. Through the exact pipeline (features, yearly retraining, both
models, the 30-day hold, 5 bp), the pass rule fired in 0/20 synthetic worlds at a planted IC of 0, 0.005,
0.01 and 0.02 (stop line 0.20, theme stop condition 2). The ML book turns over about 18 times a year,
about 0.9% a year at 5 bp. At the close no P7 look had been spent. The lead decided close; review
theme_stop-7 cleared the stop. Record: `alpha_research/research/themes/etf-daily-timing/`
(`close_memo.md`, `share_report.md`).

**Correction, 2026-12-23 (G280).** One real-data look was read after the close, on 2026-12-03: P7-3, training data to
2021-12-31, $t$ −2.28, against the idea. The synthetic worlds are no longer evidence for a decision (DX155, DX156). What
the verdict rests on now is real data: that look, and the book trailing the same ETFs held at its own average weights once
order commissions are paid (2012 to 2021, IBKR Tiered: 4.2% a year against 7.3%; alpha $t$ −1.13, so the shortfall itself is not significant). The 0/20 above and the power numbers in the
lessons below are history.

**Transferable lessons.**

1. **Centre the pass rule on the pipeline's own strength-0 runs.** The null was off-centre on both
   legs. At strength 0 an oracle that trades the planted trend has gross alpha −0.89% a year against
   B1, the ML book's alpha $t$ averages −0.99, and P7-1 crosses its AR(1)-null critical value in 4 of
   20 noise worlds. About half the alpha bias comes from B1's in-sample average weight: a trend weight
   correlates with past returns. With a past-only weight the oracle's strength-0 alpha moves from
   −0.92% to −0.49% a year (2008–2011 weight: −0.43%). The rest, and the P7-1 side, is unverified.
   Before reading power, either centre the bar on the pipeline's own strength-0 runs or give B1 an
   out-of-sample weight.
2. **"Costs eat the edge" holds for the ML book only.** Read against the strength-0 worlds, the
   planted edge adds about +0.86% a year gross to the oracle at IC 0.01 and +1.18% at 0.02, while the
   oracle's costs are about 0.22% a year (turnover 4.3). The oracle fails on noise, not on costs. The
   ML book's turnover of 18 is what costs eat. Priced per order with the IBKR model at the $100k design capital, the
   ML book's many small daily orders (median $35) cost 14.7 bp per unit traded on Tiered and 26 bp on
   Fixed, not the flat 5 bp the pipeline charged: per-order minimums set the cost of daily sizing.
3. **A card's hand power read is not the pipeline's power.** The card's `lead power` read of 0.287
   (PP-059) did not survive the exact pipeline (0/20). Power for a multi-stage ML spec comes from planted
   runs through the spec's own code (PP-083).
4. **Re-open bar.** The exact pipeline's pass rule, read against a null-centred bar, fires in 0.10
   of synthetic worlds at a planted IC of 0.06 and 0.60 at 0.09 (G40). The bar is about 0.07, between
   the two runs, six to nine times the plausible 0.01. A re-open needs a named source that makes that IC
   plausible for single-ETF daily timing.

**Bears on.** [VERDICT-014](#verdict-014) · [VERDICT-017](#verdict-017) · [VERDICT-018](#verdict-018) ·
[IDEA-037](../reports/IDEAS.md#idea-037) · [IDEA-048](../reports/IDEAS.md#idea-048) ·
[IDEA-071](../reports/IDEAS.md#idea-071)

---

## Open loops

| Loop | Why it is open |
|---|---|
| `quality_safe_haven` | [VERDICT-011](#verdict-011) approved it for research 2026-03-17; no strategy folder exists |
| `vol_conditioned_reversal_v1` | pool manifest present, not registered in the pool DB — see [VERDICT-013](#verdict-013) |
| `fx_carry` selector defect | [VERDICT-005](#verdict-005) — the raw-rate-differential ranking is still in committed code |
| Registry gaps | ~15 series physically present yet unreachable through `get_data`; blocked [VERDICT-004](#verdict-004) and constrains most of the mechanism pool |
