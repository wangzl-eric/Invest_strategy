# ML research process and deliverables

<!-- 2026-12-05: created by the research lead (owner decisions DX69, DX79, DX80, DX81). -->
<!-- 2026-12-05: AUC is read within ETF and test year; label-built features in a negative control (DX82). -->
<!-- 2026-12-05: pointer to the literature basis, docs/guides/ml_research_literature.md (DX83). -->
<!-- 2026-12-06: pointer to the shared deliverable builder, docs/guides/ml_deliverable_builder.md (G51). -->
<!-- 2026-12-06: large inputs outside git with a manifest (G51b, the lead's decision). -->
<!-- 2026-12-06: timing skill is read on the book's timing term; AUC is a description with a random-price reference (DX87). -->
<!-- 2026-12-07: every page says real run or made-up data, and every table real or control (G51e, the lead's request). -->

How a machine-learning study is run and handed over in this repo: the three research stages (ML EDA, model
validation, result evaluation; DX80) and the deliverable (the results page, DX79, which contains the DX69 pack).
It applies to ML work under `knowledge/studies/` and to ML strategies on the formal path. It adds to, and never
replaces, the gates, the EDA step (DX42), the pre-check and the look-ahead rules in `CLAUDE.md`.

The research team's own manual carries the same text. When the process changes, this guide and that manual change
in the same piece of work (`CLAUDE.md`, "Workflow Changes: Keep Docs and Files in Step").

Worked examples in the repo: `knowledge/studies/2026-12-03_ml_signal_demo/` (noise world, planted signal, fixed
tilt against timing), `knowledge/studies/2026-12-04_afml_walkthrough/` (the full chain and the DX69 pack),
`knowledge/studies/2026-12-04_afml_features/` (family reads, matched baselines).

Order of work: plan before data, then stages A, B and C of "ML research process", then the results page.

Literature basis (DX83): `docs/guides/ml_research_literature.md` gives the checked sources behind each step, the
numbers that are this repo's own choices, and the known weaknesses.

Shared builder (G51): `alpha_research/backtests/reporting/ml_deliverable/` builds the DX69 pack and the DX79
results page from a folder of saved outputs and refits nothing. The folder schema (`ml_deliverable/1`: files,
columns, units), the rules it enforces and the commands are in `docs/guides/ml_deliverable_builder.md`;
`python -m alpha_research.lead deliverable --level backtest --folder <study>/deliverable` checks a finished page.
Large inputs stay out of git (G51b, lead 2026-12-06): each run's `inputs_dir` under the git-ignored
`data/ml_deliverables/` of the main checkout holds them, and the study commits the page with `inputs_manifest.json`
(file, rows, SHA-256); the lead's check says whether it read the full files or the manifest only.
Real run or made-up data (G51e, lead 2026-12-07): every page states `data_source` in `deliverable.json`. A real page
cites the rows of the study's `data/looks.json` it shows (`look`); a page on made-up data (a self-test, a smoke run, a
size check) is `synthetic`, and its title, a red banner and every chart say 【假数据·不是研究结果】. Each section,
table and chart is labelled 真实运行 or 模拟对照（尺子，不是结果）, and a study declares the basis of its own tables in
the spec (`docs/guides/ml_deliverable_builder.md`, "Real run or made-up data"). G49's and G50's pages of 2026-12-04
and G50's two tear sheets, made before the builder, keep every byte and gain the real-run mark as added lines (same
guide, "Older studies").

## Backtest deliverables (owner decision DX69, 2026-12-04)
Owner, 2026-12-04: "机器学习的回测deliverable需要有以下几个：1.  Stacked Chart showing 1）Return overlaying over benchmark like SPY 2）持仓action overtime for each asset over time 3）key event vertical band for indications 2. Statistics like SR， MDD 3. key event case studies before and after。可以用backtrader的plot或者quantstats的plot"; answers "SPY + 同一批 ETF 等权持有 (Recommended)", "按实际仓位，不加杠杆 (Recommended)", "按规则：SPY 从高点跌超 15% 的每一段 (Recommended)".

Every machine-learning backtest you hand over ships three things:
1. One stacked chart per strategy, all panels on one shared time axis:
   - cumulative returns of the strategy's books against SPY and the equal-weight hold of the same universe, at the
     actual positions: no leverage and no rescaling, cash earns the risk-free rate, costs as in the run;
   - positions over time for every asset: a heatmap with one row per asset, grouped by asset class; long and short
     in a colour-blind-safe diverging pair (blue long, orange short), flat in light gray, with a legend;
   - a drawdown panel;
   - the key-event bands across all panels.
2. A statistics table for every book and both benchmarks: Sharpe, annual return, volatility, maximum drawdown,
   Calmar, Sortino, hit rate, average gross exposure. Use quantstats from a project env that already has it, plus
   its tear sheet; install nothing.
3. Key-event case studies: for each event, from 63 sessions before the swing peak to 126 sessions after the trough
   (clipped to the data, and say where): rebased returns of every book and both benchmarks, the positions in the
   window, a table of return and maximum drawdown before, during and after, and a few plain sentences on what the
   strategy did.

Key events: every SPY down leg of 15% or more on adjusted closes, swing peak to trough (a zigzag with a 15% threshold
both ways), each with a plain name. Compute them from SPY alone and commit `events.json` before you draw any strategy
chart around them.
Charts: Plotly for the stacked chart, in one self-contained page of at most 10,000 KB. backtrader's own plot gives
each asset its own panel, which is unreadable at this many assets.
Labels: "backtest, not holdings, not advice". Say so when a read is descriptive or uses data already seen. Never
mark which names the DX38 hold binds; give counts only.
Build the pack and the ML results page with the shared builder (G51, merged 2026-12-06):
`python -m alpha_research.backtests.reporting.ml_deliverable build <study>/deliverable` from a folder of saved outputs
(schema `ml_deliverable/1`, files and commands in `docs/guides/ml_deliverable_builder.md`), then
`python -m alpha_research.lead deliverable --level backtest --folder <study>/deliverable`. Write no page code in a
study folder; a need the builder does not cover goes to the lead as a change to the builder. For ML backtest
deliverables, DX69 lifts DX21's reporting freeze.

## ML results page (owner decision DX79, 2026-12-05; adds to DX69)
Owner, 2026-12-05: "后面再会跑 ML模型，然后做出网页给我看AUC，F1-score， feature importance。详细介绍怎么从ML到目标仓位的推倒，然后画stacked chart of cum return，drawdown和仓位图（可互动per underlying ）… 如果好请更新deliverable format，请适当使用合适package来做图". The lead's additions are marked (lead).

Every ML backtest now ships one results page, `deliverable/deliverable.html` in the study folder, in this order.
The DX69 pack (stacked chart, statistics table, key-event case studies) is sections 3 and 4 of this page.

1. **Model quality, out of sample only.** One table per model and label, by walk-forward year and pooled:
   - AUC: pooled, and within ETF and test year (one stratum is one ETF's events in one test year; uniqueness-weighted
     mean over strata; strata lacking a class are skipped and counted). An AUC that pools an ETF's test years reads
     below 0.5 with no leak when the score absorbs earlier years (0.44 in G55), so it is never the headline. For a
     three-class model the AUC of P(+1) minus P(-1) between the +1 and -1 events, plus the one-vs-rest macro AUC.
     Each AUC sits next to the base-rate reference and the shuffled-label value computed the same way (DX82).
     An AUC within ETF and test year compares an ETF's earlier and later events, and the earlier event's label
     window is the later event's feature window: on random-walk prices a 63-day momentum score reads 0.365 and its
     reverse 0.635 (G55). So AUC is a description, never the read of timing skill, and it also sits next to a
     random-price reference (DX87; stage C2).
   - F1 with precision and recall: macro-F1 and per-class values with the confusion matrix for a multi-class model; for
     a meta-label (bet or no bet) model, F1 at the threshold the plan fixed. (lead) F1 has no natural zero, so each F1
     sits next to two references: the same model on the shuffled labels of the negative control, and a predictor that
     knows only each ETF's past class shares.
   - (lead) Calibration wherever a probability sets the bet size: a reliability curve, the Brier score and the log loss.
     A size rule that turns p into a position needs p to be right, which AUC does not test.
   - Feature importance: out-of-sample permutation importance with a 95% interval from a month-block bootstrap, by
     feature family first, then by feature, both models side by side. No in-sample or impurity importance as a
     headline. Items the controls marked "below detection power" are drawn in gray and labelled. Where two features
     move together (say so with the number), the importance is read for the pair, not for either one.
2. **From the model to the target position.** Every step as a formula with its fixed numbers, then one worked example
   with real values for one ETF on one date: features, model-one probabilities, direction, model-two probability, z,
   bet size, the risk scaling and its floor, the trade date, the exit rule, the resulting target weight. Add a table of
   how much gross exposure each step removes or adds on average. Formulas in LaTeX in report.md and as MathML or
   pre-rendered math on the page (no network call). State the timing: a weight at date t uses data up to t only.
3. **The stacked chart, interactive per underlying.** Plotly, panels on one shared time axis with a range slider:
   cumulative return against SPY and the equal-weight hold; drawdown; positions; key-event bands across all panels.
   - Default view: the whole book, positions as the DX69 heatmap grouped by asset class.
   - A selector (asset class, then ETF) switches the panels to one underlying: its rebased price, its cumulative
     contribution to the book's return (contributions add up to the book), its target weight with entries and exits
     marked, and the model-one probability and model-two size behind that weight. Hover shows date and values.
   - Book-level series are daily. Per-underlying series may be sampled at the trading frequency of the book to keep
     the page under 10,000 KB; say on the page what was sampled.
4. **Statistics and key-event case studies** as DX69 has them. (lead) The statistics table also carries the
   exposure- and beta-matched baseline, and reads Sharpe together with maximum drawdown, Calmar and the tail (owner,
   2026-12-04).

Rules for the page:
- Built from saved outputs only; building the page refits nothing. Each first view of a real result is a look and goes
  in the look log. No page with real results before the controls pass and the lead confirms.
- Every panel names its label, model, window and book. A read the controls marked "below detection power" says so
  where it is shown.
- Packages: Plotly for the page (one copy of plotly.js inside the file), scikit-learn for AUC, F1, calibration and
  permutation importance, quantstats for the statistics table, matplotlib for the static figures in report.md. Install
  nothing; if a package is missing from the env, stop and say which.
- Labels as in DX69: "backtest, not holdings, not advice". The lead publishes the page as a private artifact and sends
  the owner the link; you only write the file.
- Intuition with every method (owner decision DX85, 2026-12-05: "这些方法论，应该每次都附上直觉型的理解"). A method,
  statistic or control never stands alone as a name or a formula. Where it first appears on the page, and in
  `eda_ml.md`, `controls.md`, the report and the share report, give one or two plain sentences before the technical
  text: what it measures, why it is done this way, and one number from this study that shows it. An everyday
  comparison is welcome when it is accurate. The standing list is in `docs/guides/ml_research_literature.md`
  (section 直觉理解); reuse it and add to it when a study brings a new method.

## ML research process (owner decision DX80, 2026-12-05)
Owner, 2026-12-05: "请学习参照其他几个机器学习notebook，完善机器学习的EDA和模型检验和结果评估的research流程". Drawn from the
repo's own ML work: `knowledge/studies/2026-12-03_ml_signal_demo/` (notebooks 01-03 and FINDINGS_LOG),
`2026-12-04_afml_walkthrough/walkthrough.ipynb`, `2026-12-04_afml_features/` (G52) and G55. Every ML study follows
three stages in this order. Each stage ends in a file; the next stage starts when the lead has read it. The plan
(fixed numbers, look log, one loader that cuts at the clock) comes first, as before.

**Stage A. ML EDA** (train window only; no feature is paired with a label). File: `eda_ml.md` plus `data/checks_*.json`.
- A1 Sample: events per year and per ETF, concurrency, and the effective sample size (the sum of uniqueness).
- A2 Labels: class shares per ETF and per year, barrier shares, duration, overlap. Base rates that differ across ETFs
  (39% to 63% in G55) mean a pooled metric rewards telling ETFs apart, so every metric is also read within ETF.
- A3 Each feature alone: missing share and first date, update frequency against the prediction frequency, the scale
  check across high- and low-vol ETFs, drift by year. A return-like feature that fails the scale check gets one
  conversion to its own expanding z-score, then is dropped; an owner-named feature goes to the lead.
- A4 Features together: rank correlations grouped into families; each feature's correlation with sigma, with the side
  (long or short) and with ETF identity (share of its variance that is between ETFs). A feature that is mostly
  between-ETF is a fixed tilt, not timing. A feature that reveals the side can lift a pooled AUC with no skill.
- A5 Known premia and no-model baselines: name the premia the universe carries (equity over short bonds, drift) and fix
  the baselines that capture them: each ETF's past mean, buy and hold, equal weight, the primary rule alone. They are
  mandatory references in stage C. (In the 12-03 demo a no-model baseline beat every model: IC 0.073.)
- A6 Power: from the effective sample size, the smallest edge the study can detect. If a plausible effect is below it,
  say so before spending a look.

**Stage B. Model validation** (before any real read). File: `controls.md` plus the control tables.
- B1 Leak checks in code: the clock assert; purge at least the label horizon plus the embargo; features from data up to
  t; scalers fit on train only; a date-level feature stays date-level when shuffled; versions pinned and predictions
  saved (gradient-boosted trees differ across library versions).
- B2 Noise world: the whole pipeline on pure noise. Report the out-of-sample noise band and, next to it, the in-sample
  number on the same noise (trees reached IC 0.24 in sample on noise). In-sample numbers are never evidence.
- B3 Planted signal: the detection rate at a strength fixed in advance, per-ETF and date-level separately. A kind of
  read below its line is marked "below detection power" wherever it later appears; the per-ETF line stops the run.
- B4 Negative control: shuffled labels through the full walk-forward. Check the instrument first: a predictor that
  knows only each ETF's past class shares must read the null centre on the same shuffles (0.495 to 0.505 for AUC). The
  line applies to the metric within ETF and test year (DX82). A feature built from past labels that updates inside a
  stratum (a running hit rate) pulls the null centre down by itself: leave it out of the control's model, cover it
  with a code check (every label it uses ended before t; changing later labels changes no earlier value), and report
  the full model's shuffled-label value as a reference without a line. Before redesigning a failed control, separate
  the candidate causes on synthetic data. Use enough draws that each side of the band (from the null centre to the line) is at least 2.5 standard errors of the
  mean across draws (DX84).
  A shuffled-label control cuts the link between labels and the price path, so it checks for leaks and cannot see an
  offset that comes from overlapping label and feature windows: passing it does not make 0.5 the zero point of the
  real AUC. Before a line is drawn on a statistic, test the statistic itself on random-walk prices with fixed scores
  (DX87).
- B5 Importance on noise: permutation importance on shuffled labels gives the noise band; importance is read against it.
- B6 Two model types, one linear and one tree. A read counts only when both agree.
- B7 Stop rules are written before the run. A failed control stops the run: no retuning. Fixing an instrument once
  needs the lead; a second redesign needs the owner. A relaxed self-check goes into the plan with its numbers.

**Stage C. Result evaluation** (the one real read). Files: the result tables, `report.md`, the DX79 page.
- C1 Fixed reading order: model quality (AUC within ETF and test year and pooled, F1 with its references, calibration), importance by
  family against the noise band, positions, then the book. Whether the model can time is read on the book's timing
  term (Lo's split of the mean return: the part earned by positions moving over time, weights at t against returns
  at t+1), with its interval and its shuffled-label value; AUC is a description (DX87).
- C2 Every number sits next to its references: its percentile in the noise world, the shuffled-label value, the
  no-model baselines of A5, and a random gate with the same keep ratio per side. An AUC also sits next to its
  random-price reference: the fitted model, unchanged, scores worlds in which each day's returns keep their size and
  get one random sign shared by all instruments. The design, the code and the rule for the number of worlds are
  fixed before the real fit; the reference runs after it (DX87).
- C3 Decompose before concluding: fixed tilt against timing (the ETF's mean past score against the rest); long and
  short separately; by year; by asset class.
- C4 Exposure: compare books at equal gross exposure and at actual positions; a sizing rule is compared
  leverage-neutral (the 2p weights in the demo carried 12% to 17% more exposure); report the beta shift and the
  exposure- and beta-matched baseline.
- C5 Sharpe is read with maximum drawdown, Calmar and the tail; costs before and after; turnover.
- C6 Stability: the per-year table, the thesis's failure conditions checked against the named years, and the gap
  between in-sample and out-of-sample.
- C7 Anything outside the plan is labelled post hoc with its date and changes no verdict. No new control is designed
  after a result is seen.
- C8 One real read per plan; data after it counts as seen; every look is in the look log.
- C9 The notebook replays from saved outputs and checks them against the committed tables.
- C10 Close with what the study can and cannot say, given B3, and the next card or the close.
