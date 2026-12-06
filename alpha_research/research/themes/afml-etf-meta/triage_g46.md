# 2026-12-06: created by researcher afml-etf-meta, goal G46 (RF-TEAM triage, non-trial). No card, no trial slot.
# 2026-12-07: amended before run 3 on the lead's call of 2026-12-06: walk-forward by year, cutoff from the past only,
# side reads, the F2 wording, PP-130 source labels, the timing outcome (sections 2, 3, 4, 7, 8, 9, 10).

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
(PP-130): real data to 2021-12-31 for (a) and (d), synthetic worlds for (b), (c) and (e).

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
| 3 | Pilot: $\kappa$ for each grid AUC | synthetic | after the lead's call B, 2026-12-07 | |
| 4 | Power runs (b) and (c) | synthetic | after 3 | |
| 5 | Reads (a) to (e) filled in here; tracker; pre-commit | none | after 4 | |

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

*To be filled after run 4.*

## (c) Old design against new, trend · 合成世界 (synthetic worlds)

*To be filled after run 4.*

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

*To be filled after run 4.*

## Conclusion

*To be filled after run 5.*
