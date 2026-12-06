# 2026-12-06: created by researcher afml-etf-meta, goal G46 (RF-TEAM triage, non-trial). No card, no trial slot.
# 2026-12-07: amended before run 3 on the lead's call of 2026-12-06: walk-forward by year, cutoff from the past only,
# side reads, the F2 wording, PP-130 source labels, the timing outcome (sections 2, 3, 4, 7, 8, 9, 10).
# 2026-12-07: results (b), (c), (e) and the conclusion after runs 3 to 5 (lead's call B); stop rule 1's step fixed per
# primary after run 4, reads only (section 9). Both primaries meet stop condition 1: no card.

# G46 triage: AFML meta-labels on the core ETFs, two time-series primaries

**Question.** Two fixed rules on the 104 core ETFs set the side of each trade: a trend rule with a
21-session vertical barrier (DX66) and a Bollinger-band fade with 5 sessions (DX67). A meta-model only
decides take or skip (AFML ch. 3). Can the test a card would use tell a real take/skip skill from noise on
this panel, once drift is taken out, at the effect the house record makes plausible? A primary whose
centred power stays below 0.20 meets stop condition 1 and gets no card (G47).

**What this triage does not do.** It pairs no real forward return with a score, a feature or a gate
(rule 6). Real data to 2021-12-31 gives two things only: the unconditional bar statistics of (a), and the
shape of the synthetic worlds (each ETF's start date, volatility and drift, and the correlation matrix).
Every power number comes from synthetic worlds run through the exact pipeline. No real data after
2021-12-31 is read. Nothing here is a look, a screen or a trial.

**Status.** Sections 0 to 10 are the plan, committed and pushed before any run (run log, section 9). The
lead approved run 2 on 2026-12-06 and changed the gate's reading in two ways; the plan was amended and pushed
before run 3 (section 9, row 2b). Sections (a) to (e) after the plan are filled from
[`triage_g46.json`](triage_g46.json) written by [`triage_g46.py`](triage_g46.py). Each states its source
(PP-130): real data to 2021-12-31 for (a) and (d), synthetic worlds for (b), (c) and (e). Runs 3 to 5 ran on
2026-12-07. Both primaries meet stop condition 1 and get no card (Conclusion, at the end).

## 0. Known before this plan was written

- **G49** (`knowledge/studies/2026-12-04_afml_walkthrough/`, seen data, DX68). Its plan fixed every pipeline
  setting in section 2 before its real runs. Its report gives the prior of section 5. Its event summary (to
  2025-09-30) gives a preview of the scale, which (a) recomputes to 2021-12-31:
  - events per ETF-year 27.5 (trend), 9.9 (reversion);
  - mean label uniqueness 0.543 and 0.997, effective sample 30,473 of 56,228 and 20,187 of 20,269;
  - long share of trades 0.652 and 0.531.
- **G52** (`2026-12-04_afml_features/`): three new feature families raised no within-side AUC (section 5).
- **The signal ledger's family p-values** (section 6), read as metadata.
- No synthetic world, no real-data statistic and no code of this triage had run when this plan was committed.

## 1. Data and clock

- **Universe:** the 104 names with role `core` in `config/universe/core_etfs.yaml` (version 2). The 2 cash
  names are cash.
- **One loader** in `triage_g46.py`, which cuts at the clock and asserts before it returns anything (the ML
  guide's "one loader that cuts at the clock"):
  - `load_bundle(..., research_clock="2021-12-31")`;
  - the total-return index `tr_index` (ETF-KI-3) for every return, with CPER's 2014-12-04 and 2015-02-02
    prints masked as in G49 (ETF-KI-1, ETF-KI-2, PP-082);
  - close × volume for the dollar-value bars only;
  - DTB3 through the bundle with the default `pit=True`, for excess returns.
- **Real data is used for:** (a), the shape facts of section 4 and the long/short mix of (d). Nothing else.
- **The synthetic calendar** has the real sessions to 2021-12-31. After that it continues with weekdays,
  less US federal holidays, to 2025-09-30. These are dates, not data. The sample then matches a screen run
  to the exploratory cutoff (DX42). The window to 2021-12-31 is also read alone, as a diagnostic.

## 2. Pipeline: the exact G49 code, and what the plan settles

The triage imports G49's `walk.py` unchanged: `series_state`, `cusum_events`, `HorizonVolLabeler`,
`side_labels`, `uniqueness`, `purged_folds` and `MetaModel`. Every setting below is G49's (its plan
sections 2 to 8), fixed before G49's real run and not changed after it. G48 later moves this code into a
shared module and re-runs this triage to the same numbers.

- **Volatility.** $\sigma_t$ is the EWMA standard deviation of daily log total returns (span 100, at least
  60 observations), including $r_t$.
- **Events (bars, main route (a)).** A symmetric CUSUM filter on daily log total returns (AFML 2.5.2.1), with
  threshold $h_t = 3.0\,\sigma_{t-1}$, from past data only. Both primaries read the same events. The plan does
  not use band-cross events for the reversion rule.
  - *In plain words:* the filter waits until the price has drifted three daily sigmas in one direction
    since its last reset, then marks an event. A quiet market gives few events and a busy one many. G49 found
    27.5 events per ETF-year.
- **Trend side** at the event close: $\mathrm{sign}(SMA_{50}(TR) - SMA_{200}(TR))$.
- **Reversion side** (Bollinger, window 20, $k = 2$): side $-1$ when $TR > SMA_{20} + 2\,sd_{20}$ (ddof 0) and
  $+1$ when $TR < SMA_{20} - 2\,sd_{20}$. Inside the band there is no trade.
- **Entry.**
  - Trend enters at the event close, as in G49.
  - Reversion enters at the next session's close, the main setting carried from G49 (it traded at the close
    that spotted the event).
  - Features are always read at the event close.
- **Labels (triple barrier, AFML 3.4).**
  - The barrier unit is $\sigma_t\sqrt{H}$: the volatility over the vertical barrier's horizon, not daily
    $\sigma$.
  - Profit-take and stop are both 1.0 unit, for both primaries.
  - The vertical barrier is $H = 21$ sessions for trend and 5 for reversion, counted from entry.
  - Barriers are checked on closes. The trade exits at the first close that touches one.
  - With no touch and fewer than $H$ sessions of data left, the event has no label (censored).
- **How the side enters the labels.**
  - The barriers are symmetric, so the long labeler serves both sides: touch = side × long label.
  - Trade return = side × $(TR_{t_1}/TR_{\text{entry}} - 1)$.
  - **Meta-label = 1 when the trade return is positive** (AFML 3.6).
  - G49's `HorizonVolLabeler` subclasses `TripleBarrierLabeler`, which has no side argument (review F5).
- **Sample weights** (AFML 4.2 to 4.4).
  - Concurrency is counted among one primary's events of one ETF.
  - The weight is average uniqueness divided by its mean.
  - The effective sample is the sum of uniqueness.
  - *In plain words:* two trend trades that share their 21 days are close to one trade, not two. G49's mean
    uniqueness of 0.54 means a trend trade shares its days with about one other trade. Reversion's 0.997 means
    its trades almost never overlap.
- **Features.** G49's 7 per primary, plus the planted column of section 4.
  - Data up to $t$ only. Directional features are multiplied by the side. The side is never a feature.
  - Trend: `trend_age`, `stretch`, `mom21`, `vol`, `vol_chg`, `event_move`, `fracdiff`.
  - Reversion: `band_excess`, `speed5`, `trend_with`, `vol`, `vol_chg`, `event_move`, `fracdiff`.
  - Fractional differencing uses $d = 0.4$. G49 chose it on real data to 2021-12-31 (99% of ETFs reject a unit
    root at $d = 0.4$, 75% at 0.3). It stays fixed in every world.
    - *In plain words:* $d = 0.4$ keeps most of the price's memory while making the series steady enough for a
      model.
- **Models.** Both are always reported. Sample weight = uniqueness weight.
  - Logistic regression: standardised on the training fold, $C = 1$, `max_iter` 1000.
  - `HistGradientBoostingClassifier`: learning rate 0.03, 200 iterations, depth 3, min leaf 200, l2 0, no early
    stopping, `random_state` 0.
  - Env: conda `ibkr-analytics`, Python 3.12.16, scikit-learn 1.9.1, numpy 2.5.5, pandas 3.1.2, scipy 1.18.1.
    BLAS and OpenMP threads are 1 in every worker.
- **CV (rule 1), amended 2026-12-07 on the lead's call: walk-forward by year,** the out-of-sample reading of
  G49 and G55. The first plan's purged 5-fold is now a side read.
  - At each year start from $y_0$, both models are refitted on the trades whose labels ended before the year
    start less the 21-session embargo. The weights are uniqueness over that training set. The refit scores
    that year's trades (by event close).
  - This is G49's `walk_forward` / `train_mask` / `training_set` rule. The triage runs its own loop because
    G49's helper takes the uniqueness span from the event close, and reversion enters a session later.
  - $y_0$ is G49's `first_oos_year` rule, per world: the first year before which both primaries have 2,000
    labels that must have ended. Trades before $y_0$ get no probability. The test, the null and the bar run
    on the trades and dates from $y_0$ only: the out-of-sample span.
  - *In plain words:* each year's take/skip calls come from a model that saw only trades whose outcome was
    known a month before that year began. With a 21-session label, a trade that opened in late November is
    still running on 1 January, so it waits for the next refit.
  - **Side read: purged 5-fold,** as first planned, only if the timing rule leaves room (section 4). It is
    read on the same out-of-sample span, with the whole-window cutoff.
    - It splits the pooled panel on whole dates through G49's `purged_folds`.
    - The row-share embargo (line 48): one row per session and a share of $21.5/n_{\text{sessions}}$, so
      the embargo is exactly 21 sessions for both primaries.
    - Date-keyed label ends (lines 52 to 62): a session is purged on its last label.
    - `purged_kfold_split` never tests the last $n \bmod 5$ sessions. The last fold's model scores them;
      they follow its test block, so it never trained on them.
- **Daily-cell weights (part (c) only).** A vectorised uniqueness is used: concurrency by difference arrays,
  then the mean of $1/c$ by prefix sums. The selftest asserts that it equals G49's `uniqueness` on events.

## 3. The gate and the test

**Gate: keep share $q = 0.7$ per ETF × side, cutoff from the past only** (amended 2026-12-07 on the lead's
call; the first plan used the window's quantile). A trade is taken when its out-of-sample probability is at
or above the 30% quantile of the earlier out-of-sample probabilities of the same ETF and side (event closes
strictly before its own). The quantile uses no label.

- **Warm-up (fixed now).** With fewer than 20 earlier probabilities in its ETF × side, the cutoff is the same
  quantile of the earlier probabilities of that side across all ETFs. With fewer than 20 there too, the trade
  is taken.
  - *In plain words:* the gate knows only what it would have known that day. An ETF's 25th trend short
    is judged against its own 24 earlier shorts; its 5th, against every earlier trend short in the panel.
- **The selftest** checks the fast code against a brute-force loop over each trade's earlier trades.
- **Side read: the whole-window quantile** (the first plan's gate), on the same walk-forward probabilities,
  pooled scope, with its own strength-0 bar.
- Why not G49's $p > 0.5$: with drift, a fitted model learns that longs win more often than shorts and keeps
  more longs (review F1). That tilt earns drift, not timing.
  - G49's trend HGB gate kept 84% of longs and 53% of shorts (G49 plan section 19b).
- The quantile gate keeps close to the same share of every ETF and side. So it can score only by choosing
  well within an ETF and side, which is what rule 2 judges.
- The past-only cutoff is the one a live gate could use. Its keep share moves around 0.7 rather than sitting
  on it; (b) reports the keep share per side. The rotation null keeps each ETF × side's own keep count, so
  that movement needs no correction.
- No sizing is tested, and no book is built (rule 5), so the leverage cap of the G49 lesson does not arise.

**The primary as a score.**
- $Y_{i,t}$ is the mean side of the primary's trades in force after the close of $t$ (entry $\le t <$ exit).
- It is 0 on eligible ETF-days with no trade, and missing where the ETF is not eligible (G49's rule: every
  feature defined).
- The gated score $G_{i,t}$ is the same mean with each trade's side multiplied by its keep flag. A skipped
  trade counts as 0 in the mean (AFML 10.4, as G49).

**The recorded test (rule 5): `signals condition`'s signal-base metric, with its own functions.**
- It uses `daily_ic` (time-series scope) and `hac_mean_test` from `alpha_research.signals.evaluate`.
- Forward excess return at Y's horizon $h = H$, from the close of $t$. The synthetic world has no overnight
  gap, so this is the condition test's next-open convention.
- $IC_t = \mathrm{mean}_i\,(Y_{i,t}/\mathrm{rms}_i Y)\,(f_{i,t}/\mathrm{rms}_i f)$, and $\Delta_t = IC_t(G) - IC_t(Y)$.
  A date where $G$ is all zero counts 0.
- $S = \overline{\Delta_t}$, with a Newey-West $t$ at lag $h$ and a one-sided $p$.
- Pass: BH-adjusted $p \le 0.067$ and $S > 0$, with BH over the family at the honest n (section 6). That is
  $p \le p^*$.
- *In plain words:* delta IC asks whether the gated primary lines up with the next $H$ days' returns better
  than the ungated primary, date by date.
  - Dividing by each ETF's RMS puts both at the same size per ETF, which is equal gross exposure in the RMS
    sense.
  - It has no drift control. A gate that keeps longs and drops shorts in a rising market lifts it with no
    skill: review F1 passed such a gate in 19 of 20 drifting worlds.

**Rule 2: the side-matched null, chosen over drift-net returns.** Four reasons:
1. stop condition 1 names it;
2. it needs no drift estimate. A 20%-vol ETF's drift over 16 years has a standard error near 5% a year, the
   size of the drift itself (G55 (H));
3. with the quantile gate it removes side and ETF tilts exactly;
4. it can keep the gate's clusters (the G49 lesson).

*Construction (rotation null).*
- For draw $b$, draw $u_b \sim U(0.1, 0.9)$ once.
- For every ETF × side with $n$ trades in time order, the null keep flags are the model's flags rotated by
  $\mathrm{round}(u_b n)$ places (mod $n$).
- So each ETF-side keeps exactly the model's keep count, whatever the past-only cutoff made it; the code
  asserts it.
- Runs of taken or skipped trades stay together, so clusters are kept.
- One $u_b$ for every ETF-side keeps the alignment across ETFs roughly: the same fraction of each history.
- $B = 100$ draws per run.
- *In plain words:* the null asks what the same gate would score if its decisions were the same in number and
  lumpiness but out of step with the trades' outcomes.

**The centred read (rule 6).**
- For each world: $Z = (S_{\text{model}} - \overline{S_{\text{null}}})/\mathrm{sd}(S_{\text{null}})$.
- Over the $N_0$ strength-0 worlds, the bar is $\bar Z_0 + z^*\,\mathrm{sd}(Z_0)$, with $z^*$ from section 6.
  So strength-0 runs pass at the nominal rate $p^*$ in the normal approximation.
- Reported beside the bar: the empirical strength-0 pass rate against it, and the skew and kurtosis of $Z_0$.
- **Power** at a strength is the share of its worlds with $Z$ above the bar, with a 95% Wilson interval. The
  normal approximation $\Phi((\bar Z_k - \text{bar})/\mathrm{sd}(Z_k))$ is reported beside it.
- Each is computed per primary × model × scope. The scopes are pooled, longs only, shorts only, and the
  subsets of section 7.
- *In plain words:* the bar is set on worlds where the gate knows nothing. Whatever the pipeline produces by
  itself (drift, overlap, the model's habits) is already inside the bar, so only a planted skill can clear
  it. The lesson of VERDICT-019: "Centre the pass rule on the pipeline's own strength-0 runs".

## 4. The synthetic worlds

**Shaped by real data to 2021-12-31** (G38 block 1 and G39 generators):
- **Calendar and listings:** section 1. Each ETF starts at its real first total-return date.
- **Daily log returns, in excess of cash:**
  $$r_{i,t} = \mu_i + \sigma_i\sqrt{h_{i,t}}\,e_{i,t} + \text{planted push}.$$
  - $\mu_i$ is the ETF's own mean daily log excess return to 2021-12-31: each asset carries its drift (G38's
    drift world).
  - $\sigma_i$ is its daily standard deviation.
  - $e_t = L z_t$, where $L$ is the Cholesky factor of the real daily correlation matrix (pairs with at least
    252 common days; eigenvalues floored at $10^{-6}$; G38).
  - $z$ is i.i.d. Student-$t$(5), scaled to unit variance (G39).
  - $h_{i,t}$ is a GARCH(1,1) multiplier with $\alpha = 0.08$, $\beta = 0.90$ and unconditional value 1 (G39).
  - $TR = 100\,e^{\sum r}$. Cash earns 0 in the world, so returns are excess returns.

**The planted effect, one per primary.**
- **The state.** A state $g_{i,t}$ per ETF and primary: AR(1) with unit variance and a 21-session half-life
  ($\phi = 0.5^{1/21}$), independent across ETFs and of the shocks. It is observed at the close; the planted
  feature column is $g$ at the event close.
- **Trend:** $r_{i,t+1} \mathrel{+}= \kappa_T\,\sigma_i\sqrt{h_{i,t+1}}\,g^T_{i,t}\,s^T_{i,t}$, where $s^T$ is
  the trend side at $t$.
- **Reversion:** $r_{i,t+1} \mathrel{+}= \kappa_R\,\sigma_i\sqrt{h_{i,t+1}}\,g^R_{i,t}\,s^R_{i,t}$, where $s^R$
  is the band side at $t$ (0 inside the band).
- Each world carries both effects, with independent states.
- At strength 0 both $\kappa$ are 0 and the planted column is pure noise, so the model has 8 features at every
  strength.
- *In plain words:* when $g$ is high, the move the rule bets on continues (trend) or comes back (fade) a little
  faster, so trades taken in a high-$g$ state reach the profit-take more often. That is a meta-label effect
  with no side tilt: it helps longs and shorts alike.

**The strength unit** is the within-side AUC of $g$ at the event close against the meta-label, pooled over
ETFs, averaged over the two sides.
- This is the statistic G49 reported, so the prior (section 5) and the planted strength are in one unit.
- A pilot sets $\kappa$ for each target before the power runs:
  - 4 worlds for each $\kappa$ on a grid, with their own seeds;
  - $\kappa$ is interpolated linearly in $AUC - 0.5$;
  - the pilot fits no model.

**Seeds and counts.**
- **Common random numbers:** world $w$ uses the same shocks and states at every strength, so strengths differ
  only by $\kappa$.
- **Seeds:** `SEED = 20261206`. Shocks and states come from (SEED, $w$); null draws from (SEED, $w$, $k$,
  primary, model).
- **Counts:** $N_0 = 60$ worlds at strength 0, which set the bar, and $N = 40$ at each other strength
  ($w = 0..39$, shared with strength 0).
- **Timing rule (fixed now; amended 2026-12-07 for the walk-forward design, lead 2026-12-06).**
  - The code is first timed on a made-up random-walk panel of full size (no real data): 6 tasks in parallel at
    strength 0, with every part on. Each part is timed apart and the full set is projected part by part.
  - **The main set** is (b) with its null checks, the window to 2021-12-31, and (c).
  - If it projects to more than 90 minutes of wall time on 6 workers, $N_0$, $N$ and (c) are cut in
    proportion, to no fewer than 40, 30 and 30.
  - If the main set still projects above 90 minutes at those floors, the run stops and the projection is
    reported (lead).
  - **The side reads** are then added at the chosen counts, the whole-window cutoff first and purged 5-fold
    second, each only while the projection stays within 90 minutes.
  - The outcome is written in section 9 before run 3.
  - Outcome, 2026-12-07: the main set did not fit at the floors, so the run stopped. The lead lifted the line for
    this run only and chose the full counts with the whole-window side read (section 9).

## 5. Prior, halved (stop condition 1)

The only checked source with a number for this pipeline is the house record. AFML ch. 3 gives the method and
no ETF number. Joubert 2022 is not in the repo and is unverified.

| G49 within-side out-of-sample AUC (2006 to 2025-09, seen data) | Logistic | HGB |
|---|---|---|
| Trend, longs / shorts | 0.502 / 0.510 | 0.511 / 0.522 |
| Reversion, longs / shorts | 0.558 / 0.550 | 0.550 / 0.530 |

- **G52** (train, walk-forward inside 2006-2021) added three feature families. Its passing cells moved trend
  within-side AUCs only from about 0.47-0.51 to about 0.49-0.52. The best cell stayed G49-feature reversion
  longs (0.54-0.55).
- **Source value:** the better model's mean over the two sides in G49. That is HGB for trend, **0.5165**, and
  logistic for reversion, **0.554**.
- **Halved** (the excess over 0.5): **trend 0.508, reversion 0.527.**
- **Why even the halved prior may be generous:**
  - It is pooled over ETFs. A fixed ETF base-rate tilt lifts a pooled within-side AUC with no timing, and G55
    found base rates from 39% to 63% across ETFs.
  - It was read on seen data.
  - G52's richer features did not raise it.
- **Strength grid** (planted within-side AUC, steps $k = 0..4$):
  - trend: 0.500, 0.508, 0.5165, 0.530, 0.550;
  - reversion: 0.500, 0.515, 0.527, 0.554, 0.580.

## 6. Honest n and the nominal level (rule 5)

Counted from the ledger and the looks already spent on this panel. Each past look is padded at $p = 1$, as
in G31. $p^*$ is the largest one-sided $p$ that the ledger's own `fdr_correction` passes at BH-adjusted
$p \le 0.067$.

| Primary | Family | Recorded specs (one-sided p) | Past looks counted | m | $p^*$ | $z^*$ |
|---|---|---|---|---|---|---|
| Trend | `ts_momentum` | tsmom_12_1 0.0604, ewmac_multi 0.0164, breakout_multi 0.0059 (IDEA-037) | G41 P7-3, G38 | 6 | 0.0335 | 1.832 |
| Reversion | `flow_positioning` | rebalance_flow_6040 0.0824, vol_spike 0.1116, seasonality_xs 0.1978, trend_saturation (IDEA-040) 0.9487 | G41 P7-3, G38 | 7 | 0.00957 | 2.343 |

- **Why both looks count for both primaries.** Rule 5 counts a look when a card uses its features. The test
  here is close kinship, so the count is honest rather than lenient.
  - **G41's P7-3 look** on IDEA-071 (commit c61a401, PP-077) counts for both:
    - trend `mom21` and `stretch` are IDEA-071's 21-day return and distance from the 200-day mean, both in
      sigma units;
    - reversion `speed5` is its 5-day return and `trend_with` its moving-average gap.
  - **G38's look** counts for both: `vol` is G38's `vol_1m`/`vol_6m` in another form, and `mom21` its `mom_1m`.
- **Why `flow_positioning` for reversion.** The fade earns from flows that demand liquidity now
  (redemptions, stop-outs, rebalancing), which is that family's mechanism. IDEA-040, a fade of stretched
  trends, sits there. The theme calls IDEA-062 a value signal.
  - In family `value` instead: m 5, $z^*$ 2.214.
- **Future EDA looks.** A card's EDA could add up to 3 looks (DX42), which would raise the bar to $z^*$ 2.008
  (trend) and 2.473 (reversion). These are reported and not used.
- *In plain words:* with six tries already in the trend family, a new spec has to reach a one-sided $p$ of
  0.0335, not 0.067. Every earlier try makes the next pass a little harder.

## 7. What is measured, and the stop rules

**(a) Bars, real data to 2021-12-31, unconditional only.** No label value, barrier type or trade return is read
or written. Label end dates are used for uniqueness only.
1. Events per ETF-year at the CUSUM threshold, in total and per primary (trades with a side), on eligible
   ETF-days.
2. Mean uniqueness at $H = 21$ (trend) and $H = 5$ (reversion, next-day entry), and the effective sample size,
   per primary.
3. The long share $\pi_L$ of each primary's trades. The side comes from past prices only.
4. AFML ch. 2 bar statistics, per ETF, then the median with the 10th and 90th percentiles across ETFs: bars,
   lag-1 autocorrelation of bar log returns, skew, excess kurtosis, and Jarque-Bera. Three bar types:
   - daily time bars;
   - CUSUM event bars (the log total-return change between consecutive events);
   - dollar-value bars. A bar closes when close × volume summed since the last bar reaches 10 × the ETF's
     trailing 252-session mean daily dollar value (data $\le t$). That gives about 25 bars a year, near the
     CUSUM rate.
   - *In plain words:* Jarque-Bera measures how far returns are from a bell curve. AFML's claim is that bars
     cut by activity look more normal and less autocorrelated than calendar bars.

**(b) Synthetic power, through the exact pipeline.** These reads come per primary and model, at every
strength.
1. **Strength 0 first.**
   - The recorded test: its false-pass rate against $p^*$, and the distribution of its $t$ and $S$.
   - $Z_0$ and the centred bar.
2. **Null checks at strength 0**, pooled scope. Each is also scored against its own side-matched null.
   - **Tilt gate.** It keeps longs at 0.8 and shorts at 0.4, at random per trade (review F1). It has two pass
     rates: on the recorded test, and on the centred test.
   - **Clustered gate.** It is uninformative and side-neutral. Its keep flag ranks a common date-level AR(1)
     state (21-session half-life) within ETF × side at $q = 0.7$. The spread of its $Z$ calibrates the
     rotation null for gates that cluster in time and across ETFs; a well-calibrated null gives an sd near 1.
3. **Power** at each planted strength: pooled, and within each side (longs only, shorts only). Beside it:
   - the per-trade lift (the mean trade return of taken trades minus all trades, per side);
   - the model's within-side AUC;
   - the direction-only control (the side alone predicting the meta-label, pooled AUC; the G49 lesson).
4. **Subsets, counts only.**
   - **Short leg limited to instruments with a permitted short route (F2).** `core/universe.py` gives 0
     short routes for the core ETFs. So the count is 0 and this read is the long-side read (section 10,
     item 1; wording shortened 2026-12-07 at the lead's request).
   - **Reversion on the names the DX38 hold does not bind (F7).** The set comes from
     `TradableRegistry.hold_map` at run time and is written as a count only. Y, G, the null and the bar are
     all restricted to it. If the local list is unavailable, the run stops and reports; nothing is
     substituted.
5. **The window to 2021-12-31 alone**, as a diagnostic: pooled scope, the same world cut at 2021-12-31, the
   same $y_0$.
6. **Side reads** (added 2026-12-07), pooled scope, each with its own strength-0 bar: the whole-window
   cutoff, and purged 5-fold with the whole-window cutoff if the timing rule leaves room. They are reported
   beside the main read and never replace it in a stop rule.

**(c) Trend only: the old design, on the same worlds.**
- **Settings:** strengths $k \in \{0, 2, 4\}$ (0, the prior 0.5165, 0.550); worlds $w = 0..39$; the bar comes
  from its own strength-0 runs, with $z^*$ 1.832.
- **C1, the old design** (trend-meta-ts form).
  - Every eligible session with trend side +1 is a cell: long or cash.
  - The label is 1 when the 21-session return from that close is positive: a fixed horizon with no barriers.
  - Weights come from uniqueness over the 21-session windows.
  - Features are the same, less `event_move` (there is no event), plus the planted column.
  - The gate is the past-only quantile gate on longs per ETF, and the statistic is the same.
  - The fits are the same walk-forward by year, from the same $y_0$, on the same out-of-sample span.
- **C2:** C1 with shorts. Every eligible session with side ±1 is a cell, the label is signed by the side, and
  the gate works per ETF × side.
- **C3:** (b)'s trend run (events, triple barrier, long/short). **C4:** (b)'s trend run read on longs only.
- **Reads:**
  - power of C1 to C4 at $k = 2$ and 4;
  - shorts' contribution: C1 → C2 on daily cells and C4 → C3 on events;
  - event sampling and barriers' contribution: C1 → C4 for longs and C2 → C3 for long/short.

**(d) Break-even with both drift terms (rule 3), written now; the numbers come from (a).**
- **Setup.**
  - A primary's trades are long with share $\pi_L$ and short with $\pi_S = 1 - \pi_L$.
  - $\mu_H$ is the drift over the horizon: the trade-weighted mean of $\mu_i H$.
  - A gate keeps shares $q_L, q_S$ and lifts the taken trades' mean side-signed return by $\delta_L, \delta_S$.
  - The primary's own timing edge is never read on real data (rule 6), so it is 0 here.
- **Delta IC then has the sign of**
  $$\frac{q_L\pi_L(\mu_H + \delta_L) + q_S\pi_S(\delta_S - \mu_H)}{\sqrt{q_L\pi_L + q_S\pi_S}} - (\pi_L - \pi_S)\,\mu_H .$$
  A skipped long gives up $\mu_H$ and a skipped short gives it back: these are the two drift terms.
- **At the planned gate** ($q_L = q_S = 0.7$), the gate must lift trades by
  $$\pi_L\delta_L + \pi_S\delta_S > (1/\sqrt{0.7} - 1)(\pi_L - \pi_S)\,\mu_H = 0.195\,(\pi_L - \pi_S)\,\mu_H .$$
- **The tilt gate** ($q_L = 0.8$, $q_S = 0.4$, $\delta = 0$) clears the recorded test on drift alone whenever
  $\pi_L > \pi_S$ and $\mu_H > 0$.
- **The long-only old design** keeps VERDICT-017's $L^* = 1/\sqrt{0.7} - 1 = 0.195$.
- **Preview from G49's counts:**
  - trend: $\pi_L - \pi_S \approx 0.30$ and $\mu_H \approx 0.42\%$ at 5% a year, so the gate must add about
    0.025% a trade;
  - reversion: $0.06$ and $0.10\%$, so about 0.001%.
- *In plain words:* the trend book is two-thirds long, so skipping trades at random gives up a little drift,
  and the gate must earn that back before delta IC turns positive. The fade's mix is nearly even, so its drift
  terms almost cancel.

**(e) Minimum effect for 0.20 centred power**, per primary, pooled, for the better model.
- It is the planted within-side AUC at which a probit fit of the world-level pass indicator on $AUC - 0.5$
  crosses 0.20. The fit uses every strength's worlds, strength 0 included.
- It is also given per side.
- It is reported whatever the stop read says (stop condition 2). If the curve stays below 0.20 inside the grid,
  the value is labelled as an extrapolation.

**Stop rules, written before any run.**
1. **Stop condition 1.** A primary whose centred power at the halved prior (pooled, against the side-matched
   null, at the honest n) is below 0.20 for both models gets no card. There is no re-run with new settings.
   - Near the line: if 0.20 lies inside the read's 95% Wilson interval, 40 more worlds run once at that
     strength (the bar stays), and that read is final.
2. **Hold (rule 5).** If the recorded test's strength-0 false-pass rate is above nominal for either model,
   that primary's card is held until the lead settles a drift-free screen form.
   - "Above nominal" means a one-sided exact binomial $p < 0.05$ against $p^*$.
3. **The null check fails.** If the tilt gate's centred pass rate is above nominal (the same binomial test),
   the centred instrument is not trusted. The run stops and reports before any power read. Fixing it is the
   lead's call (guide B7).
4. **Leakage.** Leakage found in the real-data part makes the run void; report it.
5. **Pilot.** If the pilot cannot reach a grid AUC with $\kappa \le 0.5$, that grid point is dropped and
   reported. No new design.

**Item 2 (G48) runs whatever this finds (DX67).**

## 8. Outputs (PP-124)

- **In git:**
  - this file;
  - `triage_g46.py`;
  - `triage_g46.json` (every number in (a) to (e), the run log, the env);
  - `triage_g46_worlds.csv.gz`: one row per world, strength, primary, model and scope, with $S$, $t$, $p$,
    $Z$, the null mean and sd, the keep shares, AUCs and per-trade lifts (written with `mtime=0`).
- **Outside git**, under the git-ignored `data/planted_runs/g46/`:
  - per-draw null statistics;
  - event tables and the pilot's raw tables.
- No ETF name appears in any committed DX38 or short-route output. Counts only.
- **Sources (PP-130, added 2026-12-07).** Every block of the JSON, every row of the CSV and every results
  section title below states its source:
  - (a), (d) and the shape facts: "真实数据到 2021-12-31，只有无条件统计" (real data to 2021-12-31,
    unconditional statistics only);
  - (b), (c), (e), the pilot and the stop reads: "合成世界" (synthetic worlds);
  - the timing rule: a made-up random-walk panel, no real data.
  - Any page or figure drawn from the synthetic blocks, or from a selftest, has a title that starts with
    "【假数据·不是研究结果】" and the same text at its top (G51e).

## 9. Run order and run log

These are runs, not looks. No real forward return is paired with a score.

| # | Run | Data read | When | Commit |
|---|---|---|---|---|
| 0 | This plan committed and pushed | none | 2026-12-06 | 9143941 |
| 1 | Selftest on a made-up random-walk panel (first design, purged 5-fold): pipeline, vectorised uniqueness = G49's, rotation keep share, recorded-test functions. Passed. Its timing batch was stopped when the lead changed the design | none | 2026-12-06 | 8e1f539 |
| 2 | (a) and the shape facts, real data to 2021-12-31 (the lead's go) | lake to 2021-12-31 | 2026-12-06 23:57 SGT | 8e1f539 (clean tree) |
| 2b | Plan amended on the lead's call: walk-forward by year, cutoff from the past only, side reads, F2 wording, PP-130 sources | none | 2026-12-07 | this commit |
| 1b | Selftest of the amended code (the past-only cutoff equals its brute-force loop; every main gate, null check and side read runs; the window run is pooled only) and section 4's timing batch. Outcome: the timing rule stopped the run at the floors; the lead chose option B (below) | none (made-up panel) | 2026-12-07 00:08-00:17 SGT | 193354b |
| 3 | Pilot: $\kappa$ for each grid AUC (every grid point reached with $\kappa \le 0.5$; stop rule 5 did not fire) | synthetic | 2026-12-07 00:25-00:26 SGT | 9ebfc70 |
| 4 | Power runs (b) and (c): 220 tasks, 6 workers, under `caffeinate -i`; exit 0 | synthetic | 2026-12-07 00:26-04:23 SGT (237 min; 238 min from the start of run 3, inside the 240-minute hard stop) | 9ebfc70 (one uncommitted file: this table's rows 3 and 4) |
| 5 | Reads (a) to (e) filled in here; tracker; pre-commit. Read at 04:23, then again at 04:26 after the step fix below | none | 2026-12-07 04:23-04:26 SGT | this commit |

- **Format fix after run 2 (no rerun).** The shape-facts file stored the ETF list as Python objects and the
  calendar in microseconds. It was re-saved with the list as text and the calendar in nanoseconds; the
  values were asserted unchanged, and `real.json`'s first-session date was re-derived (1993-01-29).
- **Timing outcome (row 1b): the run stops at the floors (section 4).** Six full-size made-up tasks ran in
  parallel in 446 s, a mean of 436 s a task. The parts, in seconds per task:

  | Part | Seconds per task | Runs in |
  |---|---|---|
  | (b): world, events, walk-forward fits, main null | 100 | every task |
  | Null checks (tilt, clustered gate) | 13 | strength-0 tasks |
  | The window to 2021-12-31 (pooled) | 56 | every task |
  | (c): walk-forward fits on the daily cells (202) and null (20) | 222 | $n_c$ worlds × 3 strengths |
  | Side read: whole-window cutoff | 11 | every task, if added |
  | Side read: purged 5-fold (fits 23, null 11) | 33 | every task, if added |

  - The main set projects to **176 minutes** on 6 workers at 60 / 40 / 40, and to **129 minutes at the
    floors 40 / 30 / 30**, so it does not fit in 90 minutes at the floors. As the lead set, the run stops
    here and the projection goes to the lead; nothing after row 1b has run.
  - *In plain words:* the daily-cell design of (c) refits two models at every year start on every eligible
    ETF-day so far (about half a million by 2025: 1,658 eligible ETF-years to 2021 in (a), plus the
    synthetic years), and that alone is 55 of the 129 minutes at the floors.
- **The lead's call after the stop (2026-12-07): option B.** The 90-minute line is lifted for this run only.
  The full counts run: $N_0 = 60$, $N = 40$, (c) 40, plus the whole-window side read, about 183 minutes on 6
  workers. Purged 5-fold stays out; (c) stays in. The lead's reasons:
  - the floors exist only to fit 90 minutes, and the planned counts were set for precision;
  - $N_0$ sets the bar. The bar $\bar Z_0 + z^*\,\mathrm{sd}(Z_0)$ has a standard error of about
    $\mathrm{sd}(Z_0)\sqrt{1/n + z^{*2}/(2(n-1))}$: $0.31\,\mathrm{sd}(Z_0)$ at 40 worlds and 0.25 at 60
    ($z^* = 2.343$).
  - *In plain words:* near a power of 0.20, a bar that is off by 0.31 sd moves the power read by about 0.09,
    against 0.07 at 60 worlds. That comes on top of the Wilson interval, and the read sits on the 0.20 line.
  - No synthetic result had been seen when the call was made, so the counts are still fixed before any
    result (C7).
- **Run notes from the call.** The runs go under `caffeinate -i`. Stop rule 1's extra step runs if it fires
  (about 13 minutes). Hard stop: if the wall time of runs 3 and 4 passes 240 minutes, the run stops and is
  reported. The lead starts nothing heavy beside it.
- **After run 4.** Stop rule 1's extra step did not fire for either primary: 0.20 lies outside every interval at the
  halved prior. Had it fired, it would have started past the 240-minute hard stop (238 minutes had passed), so it
  would have gone to the lead first. Purged 5-fold did not run (call B).
- **Step fix after run 4 (reads only; no run repeated).**
  - The code read stop rule 1 at grid step 1 for both primaries. Section 5 puts the halved prior at step 1 for trend
    (0.508) but at step 2 for reversion (0.527).
  - The code now takes the step per primary and asserts both steps against section 5's values (`HALVED`, `PRIOR`).
  - The reads ran again (3 seconds). Only the stop block changed; the rest of the JSON was checked to be the same,
    byte for byte.
  - The first read, at reversion's step 1 (0.515), gave 1 and 0 of 40 worlds. The corrected read at 0.527 gives 3
    and 3 of 40. Both meet stop condition 1, and neither is near the line.
- **Planted AUC off target (found in the reads, no rule touched).** Reversion's steps 1, 3 and 4 landed at 0.512,
  0.562 and 0.602 against 0.515, 0.554 and 0.580; its halved prior landed on target. (b) and (e) report both values.
  (e) is coded on the targets, and two checks added after the run give it on the measured values.

## 10. Defaults the lead can change before run 2

1. **F2 short route.** The count is 0, so the short-limited read equals the long-only read. If the lead names
   a rule that maps an ETF to a permitted route, the code applies it at run time and writes counts only.
2. **Reversion family.** `flow_positioning` ($z^*$ 2.343). The alternative is `value` ($z^*$ 2.214).
3. **Gate.** The quantile gate at $q = 0.7$ per ETF × side, not G49's $p > 0.5$.
4. **Window.** The synthetic sample runs to 2025-09-30, the size of a screen at the exploratory cutoff. The
   window to 2021-12-31 is read beside it.

**The lead's answers (2026-12-06, with the go for run 2).**
- Item 1 agreed; its reason in section 7 shortened to the count.
- Item 2 agreed: `flow_positioning`, $z^*$ 2.343.
- Item 3 agreed with two changes, written into sections 2 to 4 before run 3:
  - (a) walk-forward by year in place of purged 5-fold, which becomes a side read if time allows;
  - (b) the cutoff from the past only, with a warm-up rule of the researcher's choosing; the whole-window
    quantile becomes a side read;
  - if the walk-forward pushes the timing projection past 90 minutes, worlds are cut per section 4, and the
    run stops at the floors.
- Item 4 agreed.
- Every output states its source (PP-130, section 8). Item 2 of the theme (G48) runs whatever this finds.

---

## (a) Bars · 真实数据到 2021-12-31，只有无条件统计 (real data to 2021-12-31, unconditional statistics only)

Run 2 (commit 8e1f539, 2026-12-06). It read 104 ETFs from 1993-01-29 to 2021-12-31: 7,285 sessions and
1,657.7 eligible ETF-years. No label value, barrier type or trade return was read; label ends were used for
uniqueness only.

**Events and trades.**

| | Trend ($H = 21$) | Reversion ($H = 5$, next-day entry) |
|---|---|---|
| Trades per ETF-year (CUSUM events: 27.36) | 27.36 | 9.91 |
| Trades | 45,346 | 16,422 |
| Mean uniqueness | 0.547 | 0.982 |
| Effective sample (sum of uniqueness) | 24,655 | 16,122 |
| Long share $\pi_L$ | 0.669 | 0.536 |
| Drift over the horizon $\mu_H$ (trade-weighted) | 0.352% | 0.083% |

- Every event gets a trend side, since the two moving averages almost never tie. Only events outside the band
  get a fade side, about one in three.
- These match G49's preview to 2025-09-30 (27.5 and 9.9 events per ETF-year; uniqueness 0.543 and 0.997;
  long share 0.652 and 0.531). The fade's uniqueness is a little lower here, 0.982.
- *In plain words:* the 45,346 trend trades are worth about 24,655 independent ones. Two trend trades in one
  ETF share about half of their 21 days, so half of each trade's outcome is already in its neighbour's.

**AFML ch. 2 bar statistics,** per ETF, then the median across ETFs with the 10th and 90th percentiles.

| Bar type | Bars per ETF-year | Lag-1 autocorrelation | Skew | Excess kurtosis | Jarque-Bera | JB per bar |
|---|---|---|---|---|---|---|
| Daily time | 251.9 | −0.061 [−0.131, 0.017] | −0.43 [−1.19, 0.09] | 9.20 [4.64, 33.6] | 15,941 [3,085; 105,619] | 3.55 [0.90, 48.0] |
| CUSUM event | 27.5 [26.2, 28.6] | −0.031 [−0.118, 0.098] | −0.21 [−0.46, 0.03] | 0.36 [−0.75, 4.34] | 13.7 [3.2, 259] | 0.032 [0.009, 0.81] |
| Dollar value | 26.2 [24.5, 28.5] | −0.027 [−0.099, 0.087] | −0.68 [−1.50, −0.16] | 4.34 [1.23, 14.9] | 379 [34; 3,957] | 0.84 [0.09, 9.63] |

- **Jarque-Bera grows with the number of bars**, $JB = \frac{n}{6}\left(S^2 + K^2/4\right)$, so JB per bar is the
  fair comparison across bar types.
  - *In plain words:* a normal sample gives a JB near 2 whatever its size. The median ETF has about 4,000
    daily bars with excess kurtosis 9.2, so $4000/24 \times 9.2^2 \approx 14{,}000$: daily returns are far from
    a bell curve.
- **AFML's claim holds on this panel, with a caveat.** Event bars are about 100 times closer to normal per bar
  than daily bars (0.032 against 3.55), and dollar bars sit between (0.84).
  - The caveat: a CUSUM bar closes after a move of about $3\sigma$, with $\sigma$ the ETF's current daily
    volatility. Its size is set by the rule, so volatility clustering, the main source of fat tails, is
    largely sampled out. Normal-looking bars say nothing yet about predictability.
- **Lag-1 autocorrelation** is small for every bar type (medians −0.06 to −0.03).
- **Shape facts for the synthetic worlds.** Median drift 4.8% a year; median volatility 24.2% a year (10th to
  90th percentile 10.6% to 35.1%); highest pairwise correlation 0.965. The pairwise correlation matrix (pairs
  with at least 252 common days) had a smallest eigenvalue of −1.32 before the planned floor at $10^{-6}$ (G38's
  method), so the worlds' correlations are the nearest valid matrix rather than the raw pairs.

## (b) Synthetic power · 合成世界 (synthetic worlds)

Run 4 (2026-12-07 00:26 to 04:23 SGT, commit 9ebfc70) ran 220 tasks on 6 workers under `caffeinate -i`. It ran
$N_0 = 60$ worlds at strength 0, $N = 40$ at each other strength, and (c) on worlds 0 to 39. Every world runs both
primaries through the exact pipeline, and run 5 read them (section 9). The worlds are simulated: none of these numbers
is a result on real data.

- **Out-of-sample span.** $y_0$ is 2006 in the median world (2005 to 2006), so the test, the null and the bar cover
  2006 to 2025-09-30. The first training set holds a median of 6,510 trend trades and 2,366 reversion trades:
  reversion's 2,000 labels set $y_0$.
- **Trades scored per world** (median, out of sample): 50,806 trend and 18,461 reversion. Their mean uniqueness is
  0.54 and 0.98, as in (a).
- **The worlds' side mix is not the real one.** Out of sample, the trend book is 57% long (67% on real data, (a)) and
  the fade is 44% long (54% on real data).
  - The worlds carry each ETF's real drift and volatility, but not the long trends of real markets.
  - The centred read does not depend on the mix: the null keeps every ETF × side's keep count, so it earns the same
    drift as the gate.
  - The recorded test does depend on it: its drift term scales with $\pi_L - \pi_S$, which is 0.13 in the worlds and
    0.34 on real data ((d)).
- **Pilot (run 3).** $\kappa$ per grid step, in daily $\sigma$ per unit of $g$:
  - trend 0.0057, 0.0117, 0.0217 and 0.0361;
  - reversion 0.049, 0.111, 0.251 and 0.404.
  - Every step was reached with $\kappa \le 0.5$, so stop rule 5 did not fire.
  - *In plain words:* the fade needs about ten times the push. Its push acts only on the days of a trade when the
    price is still outside the band; the trend push acts on every day of a 21-day trade.
- **The planted AUC the runs measured** (out of sample, mean over worlds):
  - Trend's steps landed within 0.001 of the grid.
  - Reversion's halved prior landed on target (0.5269).
  - Reversion's other steps did not: step 1 at 0.512 (target 0.515), step 3 at 0.562 (target 0.554, the prior) and
    step 4 at 0.602 (target 0.580).
  - The pilot draws a straight line in $AUC - 0.5$ through 4 worlds per $\kappa$, and the fade's curve bends. The
    tables below give both values.

**Stop reads (section 7).** Centred power at the halved prior, pooled, with the 95% Wilson interval.

| Primary | Halved prior: planted AUC (grid step) | Logistic | HGB | Stop condition 1 | Near the line | Hold (rule 2) | Null check fails (rule 3) |
|---|---|---|---|---|---|---|---|
| Trend | 0.508 (1) | 0.000 [0.000, 0.088] (0/40) | 0.025 [0.004, 0.129] (1/40) | yes | no | no | no |
| Reversion | 0.527 (2) | 0.075 [0.026, 0.199] (3/40) | 0.075 [0.026, 0.199] (3/40) | yes | no | no | no |

- **Stop condition 1 holds for both primaries.** Power is below 0.20 for both models. 0.20 lies outside every
  interval, so no extra worlds ran. Reversion's upper bound, 0.199, misses the line by 0.001.
- The step of the halved prior was fixed in the code after run 4, for the reads only (section 9). The first read took
  reversion at step 1 (0.515) and got 1 and 0 of 40 worlds. Both reads meet stop condition 1.
- *In plain words:* if a true effect were the size of the halved prior, a screen would find it about once in 13 tries
  on reversion, and almost never on trend.

**Strength 0: the recorded test and the centred bar** (pooled; 60 worlds with no planted skill)

| Primary | Model | Recorded test: false passes | Binomial $p$ vs $p^*$ | $S$ mean (sd) | $t$ mean (sd) | $Z_0$ mean (sd) | $Z_0$ skew, excess kurtosis | Bar | Worlds above the bar |
|---|---|---|---|---|---|---|---|---|---|
| Trend ($p^*$ 0.0335) | Logistic | 4/60 | 0.142 | −0.0031 (0.0122) | −0.41 (1.36) | −0.11 (3.02) | −0.64, 0.91 | 5.42 | 1/60 |
| | HGB | 3/60 | 0.326 | −0.0027 (0.0091) | −0.41 (1.21) | −0.25 (2.24) | −0.43, 0.12 | 3.84 | 3/60 |
| Reversion ($p^*$ 0.00957) | Logistic | 0/60 | 1.000 | −0.0001 (0.0043) | −0.13 (1.13) | −0.29 (2.21) | −0.02, 0.04 | 4.89 | 1/60 |
| | HGB | 0/60 | 1.000 | −0.0001 (0.0030) | −0.12 (1.10) | −0.24 (1.66) | 0.29, 0.09 | 3.65 | 1/60 |

- **Rule 2 (hold) does not fire.** With the quantile gate, the recorded test passes no-skill worlds near its nominal
  rate.
  - Trend: 4 and 3 of 60, against 2.0 expected (binomial $p$ 0.14 and 0.33).
  - Reversion: none, against 0.6 expected.
  - On trend, two things roughly cancel. Skipping trades at random gives up drift, so $S$ leans negative ($t$ mean
    −0.41). The Newey-West $t$ is also wider than a normal (sd 1.36).
- **$Z_0$ spreads 1.7 to 3.0 times as wide as the null predicts.** So the bar sits at 3.6 to 5.4 rather than at
  $z^*$, and 1 to 3 of 60 no-skill worlds clear it, near the nominal rate.
  - *In plain words:* with no skill, the trend logistic gate's score lands 3.0 null-widths from the null's centre,
    where the null expects 1.0.
  - The model's take/skip calls move together across ETFs and weeks, because its features are volatility and trend
    states that markets share. A null that rotates each ETF's history keeps only part of that.
  - The Newey-West $t$ of the same score is much closer to calibrated (sd 1.1 to 1.4).

**Null checks at strength 0** (pooled; each gate against its own side-matched null)

| Primary | Gate | Keep L / S | Recorded test passes (binomial $p$) | $Z$ mean (sd) | Above the logistic bar (binomial $p$) | Above the HGB bar (binomial $p$) |
|---|---|---|---|---|---|---|
| Trend | Tilt | 0.80 / 0.40 | 33/60 ($8 \times 10^{-33}$) | 0.03 (0.98) | 0/60 (1.00) | 0/60 (1.00) |
| Trend | Clustered | 0.70 / 0.70 | 2/60 (0.60) | −0.37 (2.51) | 1/60 (0.87) | 3/60 (0.33) |
| Reversion | Tilt | 0.80 / 0.40 | 16/60 ($5 \times 10^{-19}$) | 0.27 (0.97) | 0/60 (1.00) | 0/60 (1.00) |
| Reversion | Clustered | 0.70 / 0.70 | 0/60 (1.00) | −0.92 (2.25) | 0/60 (1.00) | 2/60 (0.11) |

- **Rule 3 does not fire.** The tilt gate clears neither centred bar in any world.
- **The recorded test cannot be read on a gate that keeps sides unevenly.** A no-skill gate that keeps 80% of longs
  and 40% of shorts passes it in 33 of 60 trend worlds and 16 of 60 fade worlds. The nominal rates are 3.35% and
  0.96%. This is (d)'s drift term at work: the tilt earns drift, and delta IC counts it as skill.
- **The rotation null is exact for gates that do not cluster, and too narrow for gates that do.**
  - The tilt gate keeps or skips each trade at random; its $Z$ has sd 0.98 and 0.97.
  - The clustered gate follows one common slow state, ranked per ETF × side; its $Z$ has sd 2.51 and 2.25.
  - Against $z^*$ alone, the clustered gate would pass about one trend world in five
    ($P(Z > 1.83) = 0.19$ at mean −0.37 and sd 2.51). Against the centred bars it passes at chance (binomial $p$ 0.11
    to 1.00).
  - *In plain words:* rotating each ETF's history keeps a gate's runs together inside one ETF. But it puts different
    ETFs' runs on different dates, so the null forgets that one common state switches many ETFs at once. The centred
    bar, set on the pipeline's own no-skill worlds, carries that spread (VERDICT-019).

**Centred power:** the share of worlds above the bar, with the 95% Wilson interval and passes of 40. The header gives
the planted within-side AUC.

*Trend*

| Model | Scope | 0.508 (halved prior) | 0.5165 (prior) | 0.530 | 0.550 |
|---|---|---|---|---|---|
| Logistic | pooled | 0.000 [0.000, 0.088] (0/40) | 0.000 [0.000, 0.088] (0/40) | 0.175 [0.087, 0.320] (7/40) | 0.650 [0.495, 0.779] (26/40) |
| Logistic | longs | 0.050 [0.014, 0.165] (2/40) | 0.050 [0.014, 0.165] (2/40) | 0.150 [0.071, 0.291] (6/40) | 0.500 [0.352, 0.648] (20/40) |
| Logistic | shorts | 0.050 [0.014, 0.165] (2/40) | 0.050 [0.014, 0.165] (2/40) | 0.075 [0.026, 0.199] (3/40) | 0.300 [0.181, 0.454] (12/40) |
| HGB | pooled | 0.025 [0.004, 0.129] (1/40) | 0.125 [0.055, 0.261] (5/40) | 0.275 [0.161, 0.428] (11/40) | 0.900 [0.769, 0.960] (36/40) |
| HGB | longs | 0.075 [0.026, 0.199] (3/40) | 0.125 [0.055, 0.261] (5/40) | 0.225 [0.123, 0.375] (9/40) | 0.775 [0.625, 0.877] (31/40) |
| HGB | shorts | 0.075 [0.026, 0.199] (3/40) | 0.100 [0.040, 0.231] (4/40) | 0.125 [0.055, 0.261] (5/40) | 0.475 [0.329, 0.625] (19/40) |

*Reversion*

| Model | Scope | 0.515 (planted 0.512) | 0.527 (halved prior; planted 0.527) | 0.554 (prior; planted 0.562) | 0.580 (planted 0.602) |
|---|---|---|---|---|---|
| Logistic | pooled | 0.025 [0.004, 0.129] (1/40) | 0.075 [0.026, 0.199] (3/40) | 0.975 [0.871, 0.996] (39/40) | 1.000 [0.912, 1.000] (40/40) |
| Logistic | longs | 0.050 [0.014, 0.165] (2/40) | 0.050 [0.014, 0.165] (2/40) | 0.650 [0.495, 0.779] (26/40) | 1.000 [0.912, 1.000] (40/40) |
| Logistic | shorts | 0.025 [0.004, 0.129] (1/40) | 0.025 [0.004, 0.129] (1/40) | 0.900 [0.769, 0.960] (36/40) | 1.000 [0.912, 1.000] (40/40) |
| Logistic | hold-free names | 0.025 [0.004, 0.129] (1/40) | 0.100 [0.040, 0.231] (4/40) | 0.900 [0.769, 0.960] (36/40) | 1.000 [0.912, 1.000] (40/40) |
| HGB | pooled | 0.000 [0.000, 0.088] (0/40) | 0.075 [0.026, 0.199] (3/40) | 1.000 [0.912, 1.000] (40/40) | 1.000 [0.912, 1.000] (40/40) |
| HGB | longs | 0.025 [0.004, 0.129] (1/40) | 0.025 [0.004, 0.129] (1/40) | 0.575 [0.422, 0.715] (23/40) | 1.000 [0.912, 1.000] (40/40) |
| HGB | shorts | 0.025 [0.004, 0.129] (1/40) | 0.075 [0.026, 0.199] (3/40) | 0.800 [0.652, 0.895] (32/40) | 1.000 [0.912, 1.000] (40/40) |
| HGB | hold-free names | 0.000 [0.000, 0.088] (0/40) | 0.000 [0.000, 0.088] (0/40) | 0.900 [0.769, 0.960] (36/40) | 1.000 [0.912, 1.000] (40/40) |

*Normal approximation, pooled* (the four strengths in the order above)

| Primary | Logistic | HGB |
|---|---|---|
| Trend | 0.031, 0.055, 0.190, 0.684 | 0.063, 0.118, 0.283, 0.908 |
| Reversion | 0.028, 0.076, 0.982, 1.000 | 0.009, 0.107, 0.990, 1.000 |

- **Trend** stays below 0.20 up to the prior for both models (0.000 and 0.125 at 0.5165). It reaches 0.65 and 0.90
  only at 0.550. Within one side, power is lower: the short side, 43% of the worlds' trades, reaches 0.30 and 0.48 at
  0.550.
- **Reversion** is flat to the halved prior (0.075 for both models), then steep: 0.975 and 1.000 at step 3. That step
  was meant for the prior (0.554) and landed at a planted 0.562, so power at 0.554 itself is somewhat lower.
  - *In plain words:* measured in the score's no-skill spread, the average world moves 1.1 at the halved prior and
    4.1 to 4.8 at step 3. The bar asks for 2.34.
  - Two things set that bar: the score's own no-skill spread, and the fade family's earlier tries. With them, $z^*$ is
    2.343 at $m = 7$, against 1.50 for a lone test at the ledger's 0.067.
- **F2 (short route):** 0 routes, so the short-limited read is the longs read.
- **Reversion on the names the DX38 hold does not bind** (44 of 104, a count only): 0.100 and 0.000 at the halved
  prior, and 0.900 at step 3 for both models.
- **The normal approximation** agrees with the counts within their intervals.
- **The recorded test's own pass rate** (last column below) is higher at reversion's halved prior: 11 and 5 of 40
  worlds.
  - Its no-skill $t$ is wider than a normal (sd 1.13), so its real size is above nominal: about 1.4% against 0.96%
    by the normal approximation. Part of the 11 is size, not power.
  - Centred on its own strength-0 runs, the same $t$ passes 7 and 4 of 40, still below 0.20 (0.175 and 0.100).
  - This centred-$t$ figure is a check added after the run. It is not a plan read and changes no rule.

**What the models recover** (pooled, means over worlds; the model's AUC is out of sample and within side; lift is the
mean trade return of taken trades minus all trades, in %)

*Trend*

| Model | Step | Planted AUC | Model AUC L / S | Direction AUC | Lift L / S (%) | Keep L / S | Recorded pass rate |
|---|---|---|---|---|---|---|---|
| Logistic | 0 | 0.5001 | 0.4991 / 0.4968 | 0.530 | −0.047 / 0.012 | 0.720 / 0.706 | 0.067 |
| Logistic | 1 | 0.5079 | 0.5002 / 0.4964 | 0.531 | −0.037 / 0.004 | 0.724 / 0.709 | 0.050 |
| Logistic | 2 | 0.5164 | 0.5062 / 0.5022 | 0.531 | −0.005 / 0.035 | 0.719 / 0.707 | 0.075 |
| Logistic | 3 | 0.5306 | 0.5206 / 0.5171 | 0.532 | 0.079 / 0.122 | 0.713 / 0.701 | 0.250 |
| Logistic | 4 | 0.5509 | 0.5454 / 0.5416 | 0.533 | 0.236 / 0.270 | 0.704 / 0.695 | 0.750 |
| HGB | 0 | 0.5001 | 0.4995 / 0.4992 | 0.530 | −0.028 / 0.015 | 0.727 / 0.715 | 0.050 |
| HGB | 1 | 0.5079 | 0.5002 / 0.4999 | 0.531 | −0.029 / 0.021 | 0.731 / 0.716 | 0.025 |
| HGB | 2 | 0.5164 | 0.5041 / 0.5032 | 0.531 | −0.006 / 0.038 | 0.728 / 0.715 | 0.075 |
| HGB | 3 | 0.5306 | 0.5164 / 0.5151 | 0.532 | 0.069 / 0.106 | 0.721 / 0.707 | 0.150 |
| HGB | 4 | 0.5509 | 0.5418 / 0.5384 | 0.533 | 0.221 / 0.251 | 0.710 / 0.698 | 0.800 |

*Reversion*

| Model | Step | Planted AUC | Model AUC L / S | Direction AUC | Lift L / S (%) | Keep L / S | Recorded pass rate |
|---|---|---|---|---|---|---|---|
| Logistic | 0 | 0.5000 | 0.4940 / 0.4973 | 0.516 | −0.010 / −0.004 | 0.729 / 0.723 | 0.000 |
| Logistic | 1 | 0.5121 | 0.4984 / 0.5017 | 0.516 | 0.009 / 0.014 | 0.722 / 0.711 | 0.025 |
| Logistic | 2 | 0.5269 | 0.5137 / 0.5155 | 0.516 | 0.058 / 0.053 | 0.713 / 0.707 | 0.275 |
| Logistic | 3 | 0.5622 | 0.5523 / 0.5548 | 0.516 | 0.194 / 0.199 | 0.702 / 0.702 | 0.975 |
| Logistic | 4 | 0.6016 | 0.5929 / 0.5989 | 0.517 | 0.374 / 0.390 | 0.697 / 0.697 | 1.000 |
| HGB | 0 | 0.5000 | 0.4962 / 0.4980 | 0.516 | 0.002 / −0.002 | 0.737 / 0.733 | 0.000 |
| HGB | 1 | 0.5121 | 0.5000 / 0.5012 | 0.516 | 0.009 / 0.006 | 0.735 / 0.726 | 0.000 |
| HGB | 2 | 0.5269 | 0.5089 / 0.5110 | 0.516 | 0.039 / 0.039 | 0.731 / 0.725 | 0.125 |
| HGB | 3 | 0.5622 | 0.5451 / 0.5493 | 0.516 | 0.172 / 0.183 | 0.713 / 0.712 | 1.000 |
| HGB | 4 | 0.6016 | 0.5888 / 0.5948 | 0.517 | 0.360 / 0.378 | 0.705 / 0.704 | 1.000 |

- **The models recover less than the planted effect, and almost none of a small one.** The model sees the planted
  state directly as one of its 8 features.
  - At trend's halved prior (planted 0.508), its out-of-sample AUC is 0.500 on longs and 0.496 to 0.500 on shorts.
  - At 0.550 it recovers about 85% of the excess over 0.5 (logistic 0.545 / 0.542).
  - A model fitted on noise scores a little below 0.5 out of sample (0.494 to 0.500 at strength 0).
- **Direction alone has a pooled AUC of 0.530 to 0.533 (trend) and 0.516 to 0.517 (fade) at every strength.** In a
  drifting world, longs win more often than shorts. A pooled AUC, as in G49's $p > 0.5$ gate, would count this as
  skill. The within-side read and the quantile gate leave it out.
- **Keep shares run from 0.70 to 0.74 per side** (0.695 at the lowest). The past-only cutoff and its warm-up take a
  few more trades than 0.7 with no skill, and a little fewer as skill grows.
- **The planted AUC column** is the mean of the long and short within-side AUCs, measured out of sample (see the
  pilot bullet above for reversion's offsets from the grid).

**The window to 2021-12-31 alone** (pooled, each with its own bar from strength 0)

| Primary | Model | Bar | Step 1 | Step 2 | Step 3 | Step 4 |
|---|---|---|---|---|---|---|
| Trend | Logistic | 5.11 | 0.000 [0.000, 0.088] (0/40) | 0.025 [0.004, 0.129] (1/40) | 0.200 [0.105, 0.348] (8/40) | 0.625 [0.470, 0.758] (25/40) |
| Trend | HGB | 3.87 | 0.025 [0.004, 0.129] (1/40) | 0.125 [0.055, 0.261] (5/40) | 0.225 [0.123, 0.375] (9/40) | 0.825 [0.680, 0.913] (33/40) |
| Reversion | Logistic | 4.82 | 0.050 [0.014, 0.165] (2/40) | 0.075 [0.026, 0.199] (3/40) | 0.900 [0.769, 0.960] (36/40) | 1.000 [0.912, 1.000] (40/40) |
| Reversion | HGB | 3.77 | 0.000 [0.000, 0.088] (0/40) | 0.025 [0.004, 0.129] (1/40) | 0.950 [0.835, 0.986] (38/40) | 1.000 [0.912, 1.000] (40/40) |

- The same verdict holds on 2006 to 2021.
  - At the halved prior: 0.000 and 0.025 (trend), 0.075 and 0.025 (reversion).
  - One step up: 0.025 and 0.125 (trend, the prior), 0.900 and 0.950 (reversion, step 3).
- With about 16 years instead of 20, power is a little lower where it rises (trend step 4, reversion step 3).

**Side read: the whole-window cutoff** (pooled, its own bar; the first plan's gate on the same walk-forward
probabilities)

| Primary | Model | Recorded test: false passes (binomial $p$) | Bar | Step 1 | Step 2 | Step 3 | Step 4 |
|---|---|---|---|---|---|---|---|
| Trend | Logistic | 2/60 (0.60) | 4.82 | 0.000 [0.000, 0.088] (0/40) | 0.025 [0.004, 0.129] (1/40) | 0.175 [0.087, 0.320] (7/40) | 0.575 [0.422, 0.715] (23/40) |
| Trend | HGB | 2/60 (0.60) | 3.67 | 0.025 [0.004, 0.129] (1/40) | 0.025 [0.004, 0.129] (1/40) | 0.175 [0.087, 0.320] (7/40) | 0.825 [0.680, 0.913] (33/40) |
| Reversion | Logistic | 0/60 (1.00) | 4.08 | 0.025 [0.004, 0.129] (1/40) | 0.125 [0.055, 0.261] (5/40) | 1.000 [0.912, 1.000] (40/40) | 1.000 [0.912, 1.000] (40/40) |
| Reversion | HGB | 0/60 (1.00) | 3.39 | 0.000 [0.000, 0.088] (0/40) | 0.075 [0.026, 0.199] (3/40) | 1.000 [0.912, 1.000] (40/40) | 1.000 [0.912, 1.000] (40/40) |

- The past-only cutoff costs nothing the intervals can see.
  - At the halved prior, the whole-window cutoff reads 0.000 and 0.025 (trend) and 0.125 and 0.075 (reversion).
  - At trend's 0.550, the past-only cutoff reads 0.650 and 0.900 against 0.575 and 0.825.
- So a live gate can use the past-only cutoff. As section 7 set, the side read stays beside the main read and does
  not enter a stop rule.
- Purged 5-fold did not run (the lead's call B).

**Reading `triage_g46_worlds.csv.gz`.**
- Some columns are per world and primary (out of sample, pooled) and repeat on every scope row of that world: the
  planted AUC, the direction AUC, the long share and `n_eff`.
- On the hold-free rows, only $S$, $t$, $p$ and $Z$ are restricted to the 44 names. Their trade count, keep shares
  and lifts are the pooled ones.

## (c) Old design against new, trend · 合成世界 (synthetic worlds)

All arms use the same 40 worlds ($w = 0..39$) at strengths 0, 2 and 4. Each arm's bar comes from its own 40
strength-0 runs, with $z^*$ 1.832. C3 and C4 are (b)'s trend runs, so their bars differ a little from (b)'s, which
use 60 worlds.

| Arm | Model | Bar | 0.5165 (prior) | 0.550 |
|---|---|---|---|---|
| C1: daily cells, longs | Logistic | 4.00 | 0.050 [0.014, 0.165] (2/40) | 0.475 [0.329, 0.625] (19/40) |
| | HGB | 3.14 | 0.050 [0.014, 0.165] (2/40) | 0.425 [0.285, 0.578] (17/40) |
| C2: daily cells, long/short | Logistic | 4.01 | 0.050 [0.014, 0.165] (2/40) | 0.875 [0.739, 0.945] (35/40) |
| | HGB | 3.90 | 0.075 [0.026, 0.199] (3/40) | 0.850 [0.709, 0.929] (34/40) |
| C3: events, long/short ((b)) | Logistic | 5.27 | 0.025 [0.004, 0.129] (1/40) | 0.750 [0.598, 0.858] (30/40) |
| | HGB | 4.12 | 0.125 [0.055, 0.261] (5/40) | 0.875 [0.739, 0.945] (35/40) |
| C4: events, longs ((b)) | Logistic | 5.04 | 0.050 [0.014, 0.165] (2/40) | 0.475 [0.329, 0.625] (19/40) |
| | HGB | 3.76 | 0.125 [0.055, 0.261] (5/40) | 0.700 [0.546, 0.819] (28/40) |

- **At the prior, no design reaches 0.20.** Every arm reads from 0.025 to 0.125.
- **Shorts carry real power.** Adding the short side lifts power at 0.550 in both designs:
  - on daily cells (C1 → C2), from 0.475 to 0.875 (logistic) and from 0.425 to 0.850 (HGB); the intervals do not
    overlap;
  - on events (C4 → C3), from 0.475 to 0.750 and from 0.700 to 0.875.
  - *In plain words:* the planted state helps longs and shorts alike. Adding the shorts adds trades on which the same
    skill can show.
- **Events and barriers change little.**
  - On longs (C1 → C4): 0.475 to 0.475 (logistic) and 0.425 to 0.700 (HGB).
  - On long/short (C2 → C3): 0.875 to 0.750 and 0.850 to 0.875.
  - In every case the two intervals overlap; for HGB on longs only just (0.546 against 0.578).
  - *In plain words:* daily cells look like nine times the data: 452,806 long/short cells against 50,761 event trades
    (medians, out of sample). But neighbouring cells share 20 of their 21 days. The cells are worth about 21,700
    independent outcomes, fewer than the 27,300 of the event trades.

## (d) Break-even with both drift terms · 真实数据到 2021-12-31，只有无条件统计 (arithmetic on (a))

The formula of section 7 (d) with the counts of (a). No return of any trade was read: $\mu_H$ is each ETF's
mean daily log excess return to 2021-12-31 times $H$, weighted by its number of trades.

| | Trend | Reversion |
|---|---|---|
| $\pi_L - \pi_S$ | 0.339 | 0.072 |
| $\mu_H$ | 0.352% | 0.083% |
| Lift a gate keeping 0.7 of each side must add per trade, $0.195\,(\pi_L - \pi_S)\,\mu_H$ | 0.0233% | 0.0012% |
| The tilt gate's drift term (keeps longs 0.8, shorts 0.4, no skill) | +0.0545% | +0.0197% |

- **Trend.** A gate that keeps 70% of each side at random gives up a little of the long-heavy book's drift.
  It must lift its taken trades by 0.023% each, about one-sixtieth of a typical day's move at 24% a year
  ($0.24/\sqrt{252} = 1.5\%$), just to break even on delta IC. A tilt gate with no skill gains 0.054% a trade
  from drift alone, 2.3 times that bar. That is why the recorded test cannot be read without the side-matched
  null.
- **Reversion.** The fade's mix is close to even, so its two drift terms almost cancel: the break-even lift
  is 0.001% a trade. The tilt gate's drift term is still positive (0.020%), so the null matters here too.

## (e) Minimum effect for 0.20 centred power · 合成世界 (synthetic worlds)

This is the planted within-side AUC at which a probit of the world-level pass on $AUC - 0.5$ crosses 0.20. The fit
uses every strength's worlds, strength 0 included, and none of the values is an extrapolation. The code fits on the
grid's target AUCs.

| Primary | Model | Pooled | Longs | Shorts |
|---|---|---|---|---|
| Trend | Logistic | 0.5317 | 0.5309 | 0.5420 |
| Trend | **HGB (better)** | **0.5209** | 0.5232 | 0.5302 |
| Reversion | **Logistic (better)** | **0.5279** | 0.5324 | 0.5306 |
| Reversion | HGB | 0.5285 | 0.5359 | 0.5305 |

- **Trend needs 0.521** (HGB). Its excess over 0.5 is 0.021: 1.3 times the G49 prior's 0.0165, and 2.6 times the
  halved prior's 0.008.
- **Reversion needs about 0.53.** The plan's fit gives 0.528 (logistic) and 0.529 (HGB), next to the halved prior
  (0.527). Two checks, added after the run, put it a little higher:
  - The probit is generous at the halved prior. It fits 0.18 at 0.527, where 3 of 40 worlds passed (0.075). One
    slope cannot follow a curve that is flat to 0.527 and then rises to 0.975 one step later.
  - Fitted on the planted AUCs the runs measured, the probit gives 0.529 and 0.530. A straight line between the
    measured 0.527 and 0.562 crosses 0.20 at 0.532.
- For trend, the probit stays within the intervals: 0.13 and 0.39 at 0.5165 and 0.530 (HGB), against 0.125 and 0.275
  seen. On the measured AUCs it moves by less than 0.001.
- *In plain words:* a trend meta-label would need a within-side AUC of at least 0.52 to be worth a screen.
  - That matches G49's best trend cell (HGB shorts, 0.522) and is above both of G49's trend averages (0.506 and
    0.5165). It is at the top of G52's range (0.49 to 0.52).
  - A fade meta-label would need about 0.53. That is near the low end of G49's fade cells (0.530 to 0.558), which
    section 5 halves for the reasons given there.

## Conclusion · 合成世界 (synthetic worlds) for the power reads; 真实数据到 2021-12-31，只有无条件统计 for (a) and (d)

1. **Trend gets no card (stop condition 1).**
   - Centred power at the halved prior (0.508) is 0.000 for logistic and 0.025 for HGB. At G49's own prior (0.5165)
     it is 0.000 and 0.125.
   - The models recover nothing of a 0.508 effect out of sample, even with the planted state as a feature: their
     within-side AUC is 0.496 to 0.500.
   - Power reaches 0.20 at 0.521, which is G49's best trend cell.
2. **Reversion gets no card (stop condition 1), close to the line.**
   - At the halved prior (0.527), 3 of 40 worlds pass for each model: 0.075, upper bound 0.199. One step up, at a
     planted 0.562, 39 and 40 of 40 pass.
   - Power reaches 0.20 near 0.53.
   - The bar is high for two reasons: the score's no-skill spread (bar 4.89 for logistic), and the fade family's
     earlier tries ($z^*$ 2.343 at $m = 7$).
   - Section 5's halving stands, for the reasons it gives. The plan allows no re-run with new settings.
3. **Nothing undermines the instrument.**
   - The tilt null check passes: 0 of 60 tilt worlds clear a centred bar.
   - The recorded test is near nominal with the quantile gate, so there is no hold.
   - The past-only cutoff and the window to 2021 give the same verdicts.
   - Two things were caught and are on record (section 9). The step of reversion's halved prior was fixed for the
     reads only. Reversion's steps 1, 3 and 4 landed off their targets.
4. **What the runs showed about the tools, for G48 and any later meta-label card:**
   - Read delta IC only for a gate that keeps each side at the same share, or against a side-matched null. A
     no-skill long tilt passes the recorded test in 55% of trend worlds.
   - Centre every rotation-null read on the pipeline's own no-skill runs. The null is exact for gates that do not
     cluster ($Z$ sd 0.98), but 1.7 to 3.0 times too narrow for clustered gates and for the models. The Newey-West
     $t$ of the same score is closer (sd 1.1 to 1.4).
   - The short side carries power. Adding it takes the old daily design from 0.475 to 0.875 at 0.550 ((c)). Events
     and barriers change little.
5. **Next.**
   - G47 gets no card from this triage, for either primary.
   - G48 (DX67) moves the G49 code into a shared module and re-runs this triage to these numbers, whatever it found.
     Its target is this `triage_g46.json`, read after the step fix.
