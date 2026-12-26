# 结题书 — theme afml-etf-meta (AFML meta-labels on the core ETFs, time series)

<!-- 2026-12-07: written by researcher afml-etf-meta, plan G57 (RF-TEAM, level final). The strategy track stopped at G46 under stop condition 1 for both primaries (lead's close, 2026-12-07 04:58 SGT; DX54). G48, the foundation build, still runs (DX67). No new run, look or trial for this memo; every number is quoted from the committed file named beside it. -->

*Note, 2026-12-24: the 0.20 line and the made-up markets behind G46 are history (DX165, DX155, both 2026-12-21). They say that a
screen could hardly have seen the skill, not that the skill is absent. The runs on real data (G49, G52) were descriptive; no counted
test was made.*

Outcome: **closed** (the strategy track). The theme wrote no card. Its five goals were a real-data walkthrough and its deliverable pack (G49, G50), a feature study (G52), a two-model ML study (G55) and the triage (G46). None was a trial and none wrote a ledger row. G46 (PR #219) asked, on synthetic worlds, whether a screen could see the meta-label's skill at a believable size. At half of G49's measured lift it would see it 0-2.5% of the time on trend and 7.5% on the Bollinger fade, under the 0.20 line fixed before the runs. Both primaries met stop condition 1, so G47 was dropped and IDEA-073 and IDEA-074 were released. That line and those made-up worlds are history, not a reason (abolished 2026-12-21, DX165; no evidence, DX155): no screen ever tested the strategy.

**The economic reading.**

- **What the meta-label was meant to earn.** A fixed rule picks the side and the meta-label only decides take or skip (AFML ch. 3).
  - On trend, it was to keep the premium that slow adjustment pays (investors under-react, hedgers pay to lay off risk) and skip the trades that die at a turn.
  - On the Bollinger fade, it was to keep the fee for supplying liquidity (redemptions, stop-outs and forced de-risking push a price past value) and skip the fades that are really news.
  - Either way the edge had to be timing within a side. A gate that only skips shorts earns drift with no skill.
- **Why it did not show on these ETFs.**
  1. *The state at the event does not sort winners from losers within a side.* On real data the within-side AUC was 0.50-0.52 for trend (G49) and 0.47-0.52 for trend and tsmom in G52, with or without the new features. Only the fade stood out: 0.53-0.56 in G49 and 0.54-0.55 on its longs in G52. Where a model found something real, it was volatility: G55's direction model learned whether a barrier is hit at all, not which way.
  2. *What looked like gate skill was mostly a change in the side mix.* The features reveal the side (G49: the model's probability predicts it with AUC 0.73-0.77). G52's gates turned two hedge-like primaries (SPY beta −0.12 and −0.26) into long-equity books (+0.12 to +0.25), and their alpha went from about +3% a year to about 0. On synthetic worlds with drift, the recorded test passes a no-skill tilt in 33 of 60 trend worlds (PP-132; made-up worlds say how the test behaves, they are no evidence about a market, DX155).
  3. *History, not a reason: the made-up worlds.* On them a screen needed a within-side AUC of 0.521 on trend and about
     0.53 on the fade to pass one time in five, against 0.508 and 0.527 for half of G49's measured lift, and 104
     correlated ETFs looked like too few independent bets. Made-up worlds are no evidence (DX155), and a computed pass
     chance or a count of bets is no reason (abolished 2026-12-21, DX165). What the real data showed is in 1 and 2.
- **What is kept.** The G48 foundation (the pipeline as a shared, tested module, DX67), the centred bar and the side-matched null with their measured limits, PP-132, and G46's grid and per-world rows (table below).

## Question and thesis

The question (owner DX66, DX67): rebuild low-frequency research from the bar up with AFML's method, on the 104 core ETFs' daily total-return prices.

- Events come from a CUSUM filter in each ETF's own volatility units, and each event gets a triple-barrier label.
- Two fixed primaries pick the side: trend (vertical barrier 21 sessions) and a Bollinger-band fade (5 sessions).
- A meta-model (logistic regression and HGB) decides take or skip.
- Can that meta-label time trades within a side, and could a screen see it? Time series first; cross-sectional strategies on the same foundation come later (DX67).

The thesis, per primary (theme file, "Why it can pay"; `triage_g46.md` s.1):

- **Trend.** Prices adjust slowly, so a trend follower is paid by under-reacting investors and by hedgers laying off risk; it loses at turns.
  - The meta-label bets that a turn shows beforehand in the state at the event: trend age and stretch, fast-slow disagreement, volatility and its change.
  - It fails when turns come from news with no warning, in years when trend earns nothing, and when the short side bleeds drift through long bull markets (equities 2010-2021).
- **Bollinger fade.** Traders who need liquidity now push a price past value. Whoever takes the other side is paid when the price comes back, and bears the risk that the move keeps going.
  - The meta-label bets that a news move shows beforehand in the size and speed of the move, the trend it runs against, and volatility.
  - It fails when the move is news, in strong trends, in crashes when liquidity dries up, and through drift (fading rises in a bull market is a short on the drift).
- **Drift is not the edge** (review roster_change-5 F1). A skipped long gives up drift and a skipped short saves it, so a gate that only shifts the side mix changes the book's drift with no timing skill. Every read is within side and against a side-matched null; the primary's side is never a feature.

The path, in the order it ran:

| Goal | Owner decision | What it was | Data | Where |
|---|---|---|---|---|
| G49 | DX68 | Walkthrough: the whole pipeline once, fixed settings, one run per primary | real, 2006-01 to 2025-09 (2022 on is seen data); descriptive | `knowledge/studies/2026-12-04_afml_walkthrough/` (`report.md`, `walkthrough.ipynb`, `plan.md` s.19) |
| G50 | DX69 | G49 redrawn at actual positions: stacked chart, statistics, the 10 SPY falls of 15% or more | real, the same run, no refit | same folder, `deliverable/` |
| G52 | DX70 | Four new feature families and two new primaries (tsmom, vbreak); positive control; one train-fixed backtest | control (planted features) and real, training to 2021-12-31; seen data shown once | `knowledge/studies/2026-12-04_afml_features/` (`report.md`) |
| G55 | DX72-DX74, DX87 | Two independent ML models: direction (triple-barrier side) and bet size (return-weighted meta-label) | controls; real, training 2006-01 to 2021-12 (looks 27-30); seen 2022-01 to 2025-09 (looks 31-33) | `knowledge/studies/2026-12-04_afml_two_model/` (`report.md`, `controls.md`) |
| G46 | DX66, DX67 | Triage: could a screen see the meta-label at a believable size? | synthetic worlds; real data to 2021-12-31 only for unconditional statistics | this folder: `triage_g46.md`, `triage_g46.py`, `triage_g46.json`, `triage_g46_worlds.csv.gz` |

## Cards

The theme wrote no card (theme.yaml `cards: []`). Two numbers were reserved for G47 and released when both primaries stopped at G46.

| Card | Final state | Its own read (G46, synthetic worlds) |
|---|---|---|
| IDEA-073, reserved for the trend meta-label | **Released unused.** Never written in `knowledge/reports/IDEAS.md`, so no card note is needed. A later theme that writes it copies this row | Centred power at the halved prior (within-side AUC 0.508): 0/40 logistic, 1/40 HGB. At G49's own prior (0.5165): 0/40 and 5/40. Minimum effect for 0.20: 0.521 (HGB), 0.532 (logistic). Stop condition 1 |
| IDEA-074, reserved for the Bollinger-fade meta-label | **Released unused.** As above | Centred power at the halved prior (0.527): 3/40 and 3/40 (Wilson upper 0.199). One grid step up (planted 0.562): 39/40 and 40/40. Minimum effect for 0.20: about 0.53 (0.528-0.532 by method). Stop condition 1 |

## What the data said

Source tags (PP-130), one on every line:

- **[real · train]**: real ETF data, training period to 2021-12-31, out of sample by yearly walk-forward inside it.
- **[real · seen]**: real data to 2025-09-30, including 2022-01 to 2025-09, which earlier studies had already seen; descriptive.
- **[real · uncond]**: real data to 2021-12-31, unconditional statistics only; no score paired with a return.
- **[control]**: a yardstick built from real data with the signal taken out or planted (shuffled labels, random-sign price worlds, planted features).
- **[synthetic]**: synthetic worlds shaped on real data to 2021-12-31; no real return enters the read.

**The economic chain, link by link.**

- **[real · seen] [real · train]** Trend, "the state sorts trades that reach the take-profit from those that stop out": **refuted** at the size this panel can show. Within-side AUC 0.50-0.52 (G49) and 0.47-0.52 (G52).
- **[real · seen]** Trend, "skipping the bad trades keeps the premium": **refuted.** The HGB gate's gross Sharpe equals the median random gate's (0.286 against 0.281), and on the long side every gate sits below most random gates (G49).
- **[real · seen] [real · train]** Fade, "the state sorts fades that come back from moves that are news": **undecided, weakly for.** Within-side AUC 0.53-0.56 (G49, detection and fill on the same close) and 0.54-0.55 on the long side (G52). Next-day fills were never tested.
- **[real · train] [synthetic]** "The gate earns by timing, not by the side mix": **refuted for what was seen.** G52's gains came mostly from taking fewer shorts; a no-skill tilt passes the recorded test in 33/60 trend worlds (G46).
- **[synthetic]** "A screen can see the lift at a believable size": **refuted** for both primaries. Centred power at the halved prior is 0-0.025 on trend and 0.075 on the fade, against 0.20 (G46).
- **[real · train] [real · seen]** "Who pays" (under-reacting investors, liquidity demanders): **not measured.** No real-data read split returns by counterparty or flow.

**G49 walkthrough** (2026-12-04; `knowledge/studies/2026-12-04_afml_walkthrough/report.md`)

- **[real · seen]** One run per primary at fixed settings: 49,829 out-of-sample trend events and 17,990 fade events, 2006-01 to 2025-09; descriptive, no trial.
- **[real · seen]** Trend: within-side AUC 0.502-0.522. Net Sharpe at equal gross: primary 0.07, logistic gate 0.08, HGB gate 0.19; equal-weight hold 0.39 (share report, figure 1).
- **[real · seen]** Fade: within-side AUC 0.530-0.558; kept events earn more than skipped ones on both sides. Net Sharpe at equal gross: primary 0.00, gates 0.31 and 0.27, above all or nearly all of 500 shuffled gates; max drawdown −27% and −29%, against −9% for the equal-weight hold (figure 2).
- **[real · seen]** The side leaks through the features: the model's probability predicts the side with AUC 0.73-0.77, and on trend a side-only guess scores 0.561 pooled, above both models.
- **[real · seen]** The calendar-shift null did not keep each side's keep share (trend HGB short side: model 0.527, control 0.325), so it was not read; G46 built a side-matched null instead.
- **[real · seen]** The HGB replay matches to 5e-9 under scikit-learn 1.9.1 and differs by up to 0.18 on single events under 1.7.2.

**G50 deliverable pack** (2026-12-04; same folder, `deliverable/`)

- **[real · seen]** At actual positions (no leverage, cash earns T-bills), net Sharpe 2006-01 to 2025-09: trend primary 0.07, gates 0.07 / 0.17, sized −0.60 / −0.26; fade primary 0.00, gates 0.29 / 0.25, sized 0.15 / 0.15; SPY 0.54; equal-weight hold 0.39. No book beats the hold.
- **[real · seen]** At $100k over 104 ETFs, 96-100% of orders pay the minimum fee, which eats the sized books.
- **[real · seen]** In the 10 SPY falls of 15% or more, the trend HGB gate earned less than the primary in every fall and more in every recovery: lower gross, no sign of timing.

**G52 features and primaries** (2026-12-04; `knowledge/studies/2026-12-04_afml_features/report.md`)

- **[control]** A planted feature of known within-side IC on real labels (20 draws a cell, line 16/20 at IC 0.05) is found for trend (both sides), the fade's longs and tsmom (both sides), not for the fade's shorts or vbreak.
- **[control]** Market-state (date-level) features reach the line in 1 of 8 cells even at IC 0.10, so they are untestable here, not shown useless.
- **[real · train]** 3 of 15 family reads pass where about 0.7 are expected with no effect, and two of them are the same trades (77% of trend-short events are also tsmom-short events). In the passing cells, within-side AUC moves from about 0.47-0.51 to 0.49-0.52 (figure 3).
- **[real · train]** Books with per-side fits at actual positions, net Sharpe: trend primary 0.12, gates 0.22 / 0.29 against G49-feature gates 0.24 / 0.33; tsmom primary 0.04, gates 0.19 / 0.22 against 0.17 / 0.23; SPY 0.57; equal-weight hold 0.41. Every Sharpe difference against the G49-feature gate includes 0 (figure 4).
- **[real · train]** Tails: the gates turn the primaries' SPY beta from −0.12 / −0.26 into +0.12 to +0.25, and alpha from about +3% a year to about 0 (gap 1.2-2.0 standard errors). They trail SPY plus cash at the same beta on Sharpe, max drawdown and Calmar.
- **[real · seen]** The headline logistic gate did worse than the full-size primary in all 10 SPY falls of 15% or more, 2007 to 2025 (the last three in seen data).

**G55 two models** (2026-12-04 to 12-06; `knowledge/studies/2026-12-04_afml_two_model/report.md`, `controls.md`)

- **[control]** Before any real fit, the DX82 negative control (60 shuffled-label draws a cell) passed under both labels: AUC within ETF × year 0.495-0.498, band half-width 3.4-3.7 standard errors.
- **[real · train]** Main read (DX87), 2006-01 to 2021-12: the direction model's timing Sharpe is negative in all four cells, −0.27 / −0.10 (L-cash, logistic / HGB) and −0.08 / −0.13 (L-drift). Every month-block interval crosses 0.
- **[control]** All four cells sit inside the spread of 60 shuffled-label runs (42-52 of 60 at or above the real value). G52's ungated tsmom reads −0.11 on the same function.
- **[real · train]** What the models learned is whether a volatility-scaled barrier is hit at all: F1 0.68-0.69 on the no-hit class against 0.17-0.28 on up and down, and `vol_rel` leads the features clear of their noise bands. That is a volatility forecast, not a direction forecast.
- **[real · train] [control]** AUC within ETF × year is 0.510-0.564, 0.02-0.045 above the random-price reference (0.8-1.8 single-world SDs; a description, no line).
- **[real · train]** Net of costs the direction books lose: Sharpe −0.26 to −0.58, max drawdown −50% to −71%, alpha −4.5% to −6.7% a year. They fall with SPY in 2008 and 2020, where ungated tsmom gains +33% and +11%.
- **[real · train]** The bet-size model cuts exposure to about a tenth and adds no timing: its interval crosses 0 and its Brier score is above 0.25.
- **[real · train] [control]** Both matched baselines (SPY plus cash at the book's beta; equal exposure plus SPY at the same beta) beat all 8 model books on Sharpe and max drawdown.
- **[real · seen]** 2022-01 to 2025-09, read once (looks 31-33), gives the same answer: timing Sharpe −1.10 to +0.64 with three of four intervals across 0; direction books net −1.52 to +0.18, against SPY 0.43 and G52's tsmom −0.27.

**G46 triage** (2026-12-06 to 12-07; `triage_g46.md`, `triage_g46.json`, `triage_g46_worlds.csv.gz`)

- **[real · uncond]** Real data to 2021-12-31 shaped the worlds (each ETF's drift, volatility and correlation) and gave the side mix: long share 0.669 on trend and 0.536 on the fade. The worlds carry 0.567 and 0.442.
- **[synthetic]** Each world runs G49's pipeline unchanged: yearly walk-forward from the first year with 2,000 labels, a past-only quantile gate (keep 0.7 per ETF × side), and a side-matched rotation null (100 draws). Median out-of-sample trades per world: 50,806 trend and 18,461 fade.
- **[synthetic]** At strength 0 (60 worlds), the recorded test (delta IC) passes a no-skill side tilt (keep 80% of longs and 40% of shorts) in 33/60 trend and 16/60 fade worlds, against nominal 3.35% and 0.96% (PP-132).
- **[synthetic]** The models' quantile gate passes the recorded test in 4/60 and 3/60 trend worlds (binomial p 0.14 and 0.33) and 0/60 on the fade, so rule 2's hold did not fire.
- **[synthetic]** The rotation null is calibrated for a gate that does not cluster (Z sd 0.98). It is 1.7-3.0 times too narrow for clustered gates and the models (Z sd 1.66-3.02). So every read uses the bar centred on the pipeline's own strength-0 worlds.
- **[synthetic]** Centred power at the halved prior, 40 worlds a step: trend 0/40 and 1/40 at AUC 0.508; fade 3/40 and 3/40 at 0.527 (Wilson upper 0.199). Both primaries meet stop condition 1.
- **[synthetic]** Minimum effect for 0.20: trend 0.521 (HGB), fade about 0.53. The fade's curve is steep: one grid step up (planted 0.562), 39 and 40 of 40 worlds pass.
- **[synthetic]** Old design against new on trend at AUC 0.55 (part (c)): adding shorts on daily cells raises power from 0.475 to 0.875 (logistic) and from 0.425 to 0.850 (HGB). Event sampling and the triple barrier change it little: the intervals overlap in every case, for HGB on longs only just (0.425 to 0.700).
- **[synthetic]** Why the daily cells do not win: 452,806 long/short cells (median) share 20 of 21 days with their neighbours, so they are worth about 21,700 independent outcomes, fewer than the 27,300 of the 50,761 event trades.
- **[synthetic]** A reads-only fix after run 4: the stop rule had read the fade at grid step 1 (0.515), not the plan's halved prior (step 2, 0.527). It now reads each primary's own step, with asserts against plan s.5. The verdict is the same (1/40 and 0/40 before, 3/40 and 3/40 after).

## What is kept

| Item | Where | Use |
|---|---|---|
| **The AFML pipeline as a shared, tested module** (G48, next) | G49's `walk.py` (events, labels, uniqueness weights, walk-forward, books) and G46's harness (`triage_g46.py`). G48 moves them into `alpha_research/` with tests and reproduces G46 from a seeded subset | Single stocks (DX65) and later markets reuse it; DX67: the foundation does not depend on the market |
| **The centred bar, measured on this pipeline** | `triage_g46.md` (b); `triage_g46.json`, null checks | A rotation null is 1.7-3.0 times too narrow for clustered gates and models (synthetic). Any gate or meta-label read on a pooled ETF panel sets its bar on its own strength-0 worlds (VERDICT-019 lesson 1, measured again here) |
| **The side-matched null** | `triage_g46.py` (rotation within ETF × side, keep share asserted) | It takes the side tilt out: the no-skill tilt that passes the recorded test in 33/60 worlds passes the centred read in 0/60 (synthetic). Use it, centred, for any gate on a signed primary |
| **PP-132: delta IC counts a side tilt as skill** | Lead's pain-point log; `triage_g46.md` (b) | Lead's interim rule: a conditional screen of a signed primary reads delta IC only for a gate that keeps each side at the same share, or against a side-matched null centred on the pipeline's own strength-0 runs. A change to the recorded test itself is the owner's (DX50) |
| **Power grid and minimum effects** | `triage_g46.json` (power, (e)); per-world rows in `triage_g46_worlds.csv.gz` | The re-open bar (within-side AUC 0.521 on trend, about 0.53 on the fade, for 0.20), and G48's reproduction target |
| **What sampling buys** | `triage_g46.md` (c) | Shorts raised power more than event sampling or the triple barrier did (synthetic). On a bigger universe the gain is in breadth and in the side, not in the sampling |
| **Real-data outputs, all now seen** | G49 `data/`; G50 `deliverable/`; G52 `data/`, `deliverable/`; G55 `data/stage_c/`, `data/stage_c_add/`, `data/stage_s/` and its page (fitted models outside git, listed in its inputs manifest, G51b) | A later card on these primaries or features treats 2022-01 to 2025-09 as seen data and counts G49's, G52's and G55's looks in its honest n |
| **A reproducibility note** | G49 `report.md`; theme file, "Carried from G49" | HGB results move across scikit-learn versions (1.7.2 against 1.9.1, up to 0.18 on single events). G48 pins the version in its tests |

The four figures in `share_report.md` are the notebooks' own saved outputs, copied byte for byte (`walkthrough.ipynb` cells 27 and 44; `features.ipynb` cells 15 and 17); nothing was redrawn (DX21).

## Next

- **G48 runs next (DX67).** The foundation is built whatever G46 found. The G49 pipeline and G46's harness become a shared, tested module. A seeded subset of G46 (every part, both primaries, both models, every grid step) must match `triage_g46_worlds.csv.gz` row for row, and the reads rebuilt from the stored rows must match `triage_g46.json`.
- **Re-open routes, in order of cost.**
  1. **The fade, with an outside prior.** The fade is the near case: the test sees it one time in five at a within-side AUC of about 0.53, and almost always at 0.562 (synthetic).
     - The theme's own reads cannot be the prior. G49's 0.53-0.56 are on seen data with same-close fills, and G52's 0.54-0.55 come from the training period a screen would use.
     - A re-open needs a checked source that puts the fade's within-side AUC at about 0.56 or more before halving. Nagel 2012 (reversal as liquidity provision) is named in the theme file but has no note in the repo.
     - The re-opened design takes next-day-close fills as its main setting, checks prices first, and lets the DX38 hold set the usable names (44 of the 104, by count).
  2. **Single stocks on the G48 foundation (DX65).** Breadth is the limit here: G42 counted about 14 independent bets across classes and 48 within, and G46 (c) found daily cells worth far fewer outcomes than their count. Thousands of names raise the effective count. The same rules carry over: within-side reads, the side-matched null, the centred bar and PP-132's interim rule. Which data to buy is the owner's.
  3. **Market-state features need a test that can see them.** G52's control could not find date-level features at IC 0.10 in 7 of 8 cells, so "market state does not help" was never tested. A theme that wants them needs a design whose control passes first.
- **Not a re-open: trend on these ETFs.** At G49's own prior (0.5165) the centred power is 0/40 and 5/40, and the minimum effect (0.521) is about the best trend cell G49 measured (0.522, on seen data).
- **For the lead.** The theme record has no card, so `lead deliverable --level final` reads MISSING on "theme record: 0 card(s)" until G58 lands (PP-133); every other item reads ok. PP-132's change to the recorded test waits for the owner through the lead's digest.
