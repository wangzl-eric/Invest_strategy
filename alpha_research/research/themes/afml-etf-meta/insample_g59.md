# G59: in-sample against out-of-sample fit of G49's meta-models (plan and run log)

<!-- 2026-12-07: written by researcher afml-etf-meta, goal G59 (diagnostic, not a trial). Plan committed and pushed
before any real-data run; results are added below the line "Run log" after the run, and the plan above it is not
changed after any read. -->

**Owner, 2026-12-07 08:45 SGT, verbatim:** "关于ML研究，你还没有汇报样本内表现，我需要知道是不是模型能力不够还是完全过拟合".
Brief: lead's theme file, section "G59" (assigned 08:45 SGT).

**Nature.** A diagnostic: no trial, no screen, condition test or review, no spec, precheck or ledger row, nothing
under gates, `factory_config`, `signals` or audit. It changes no verdict of G46, G49, G52 or G55, and no card may
cite its numbers as evidence. Real data to **2021-12-31 only**: the loader is cut there (`research_clock`), and
nothing from 2022-01 on is loaded, labelled or read.

## 1. The question and the three cases (lead's definitions)

Every ML number the theme reported (G49, G52, G55, G46) is out of sample. Which case holds?
- **(a) too little capacity (underfit):** more capacity raises the out-of-sample AUC.
- **(b) overfit:** in-sample far above out-of-sample, and more capacity lowers out-of-sample.
- **(c) too little signal:** in-sample on real labels is about what the same model reaches on shuffled labels, and
  out-of-sample sits near 0.5 at every capacity.

## 2. Data and events (G49's, rebuilt on the G48 package)

- G49's 104 core ETFs, daily total-return index, DTB3; `walk.load_real` with the research clock set to
  2021-12-31 (asserted on the loaded index). G49's fixes (CPER days, carried missing sessions) unchanged.
- Fracdiff d = 0.4, G49's, chosen on data to 2021-12-31 (`walk.D_CLOCK`).
- Events, sides, features and labels: `walk.build_events` (G49's feature state stays in the study, as the G48 guide
  says), with the G48 package bound in place of G49's functions: `afml.ewma_vol`, `afml.cusum_events`, `afml.ffd`,
  `afml.side_labels` (pt = sl = 1, unit "horizon"). G48 showed each equal to G49's; the defaults are asserted.
- A label is used only if it ended by 2021-12-31. An event without a barrier touch and fewer than H sessions left
  is censored and dropped, as in G49. So late-2021 events whose label would end in 2022 are out; late-2021 events
  that touched a barrier before the cut stay in (at most the last 21 sessions are affected).
- Walk-forward exactly as G49: first out-of-sample year from `afml.first_oos_year` (2,000 ended labels per primary;
  asserted equal to G49's 2006); a yearly refit for each year 2006-2021 on the labels that ended before the year
  start less 21 sessions; sample weights = average uniqueness over that training set (`afml.average_uniqueness`,
  spans (p0, p1]) over its mean; `afml.MetaModel`. Features: G49's seven per primary.

## 3. Statistics (the same for in-sample and out-of-sample)

- **Within-side AUC:** the mean of the AUC on long trades and the AUC on short trades (G46, G52), unweighted
  `roc_auc_score`, as G49's out-of-sample read was unweighted. Also the long and short AUCs alone.
- **In-sample (IS), year Y:** the year-Y model scores the rows it was fit on. **Out-of-sample (OOS), year Y:** the
  same model scores year Y's labelled events.
- **Log loss**, unweighted mean on the same rows, and the log loss of a constant at the training set's weighted base
  rate. Gain = constant minus model (above 0: the model beats a constant).
- **Summaries:** IS and OOS as the mean over the 16 yearly fits (used for the curve and the rules, so the two sides
  are read the same way); also the pooled OOS within-side AUC over all 2006-2021 test events (G49's way).
- **Paired standard error** of an OOS difference between two settings: SD over the 16 years of the yearly
  difference, over sqrt(16).

## 4. Noise floor

Labels are shuffled once per draw over all labelled events to 2021-12-31, then the same walk-forward runs on them.
- **Main scheme, rotation within ETF x side** (`afml.SideRotation`, the G46 null): each ETF x side's labels, in
  time order, rotated by round(u n) places, u uniform in [0.1, 0.9], one u per draw. It keeps each ETF x side's base
  rate and the clustering of overlapping labels (neighbouring events share outcomes), and breaks the link between a
  label and its own features. Clustered labels are easier to memorise than independent ones, so this is the fair floor.
- **Comparison, permutation within ETF x side** (`afml.shuffle_within`): keeps base rates, breaks the clustering.
- Draws: 20 of each at G49's settings (HGB depth 3, logistic C 1); 5 rotation draws at every other capacity point.
  Seeds [20261207, primary, scheme, draw]: draw k is the same shuffled label set at every capacity point (common
  random numbers, so points differ by the model only).

## 5. Capacity curve

- **HGB**, one axis, learning rate 0.03, no early stopping, no L2, `random_state` 0:

  | Point | max_depth | min_samples_leaf | max_iter | max_leaf_nodes |
  |---|---|---|---|---|
  | d1 | 1 | 200 | 50 | default |
  | d2 | 2 | 200 | 100 | default |
  | **d3 (G49)** | 3 | 200 | 200 | default (G49's dict, unchanged) |
  | d5 | 5 | 50 | 500 | None |
  | d8 | 8 | 20 | 1,000 | None |

  At depth 3 or less the default cap of 31 leaves never binds; at depth 5 and 8 it would, so it is lifted there.
- **Logistic**, standardised features, lbfgs, max_iter 1,000: C = 0.01, **1 (G49)**, 100.
- At each point: IS, OOS (walk-forward inside 2006-2021) and rotation-shuffled IS (and OOS), per primary.

## 6. Learning curve (saved files, no refit)

From G49's saved `fits.csv` (n_train per year) and `auc.csv` (yearly long and short AUC), years 2006-2020 only:
G49's 2021 row used labels that resolved in January 2022. OOS within-side AUC against n_train per primary and
model; Spearman correlation and the OLS slope per 10,000 training labels.

## 7. Checks

- **Reproduction:** G59's real-label run at G49's settings must give G49's saved yearly long and short AUCs for
  2006-2020 (same environment as G49: Python 3.12.16, scikit-learn 1.9.1), for both models. G49 weighted with its
  loop uniqueness, the package with prefix sums; the two differ by up to 3.0e-13 (G48), which can reorder a near-tie
  of two predictions, and one reordered pair moves a yearly AUC by 1e-6 to 2e-5. So: every gap at most 1e-4, and
  the number of rows that are not bit-equal is reported. A larger gap stops the run before any further fit and goes
  to the lead.
- The shuffles keep every ETF x side's label count (asserted in `SideRotation`; asserted for the permutation).
- The loaded index ends on or before 2021-12-31 (asserted).

## 8. Reading rules (fixed before any run; per primary, per model family)

SE = the paired standard error of section 3. "G49's point" = d3 for HGB, C 1 for logistic.
- **(a) holds** if some point with more capacity than G49's (d5, d8; C 100) has OOS more than 2 SE above G49's point,
  and by at least 0.01.
- **(b) holds** if at G49's point IS minus OOS is at least 0.05 ("far") and OOS at the highest capacity point is more
  than 2 SE below G49's point.
- **(c) holds** if at G49's point real-label IS is within 0.02 of the rotation floor's mean IS, and OOS is below
  0.52 at every capacity point (G46's re-open bar for trend is 0.521).
- The verdict names the case whose rule holds, per primary and model family, in this order: (c) first, then (a),
  then (b). A model with nothing to learn fits noise in sample, so (b)'s gap can hold under (c); the rotation floor
  then shows the same gap, and the verdict is (c) with the gap reported as noise fitting. All three rule results are
  reported. If none holds, the report says so and gives the numbers. Thresholds 0.05, 0.02, 0.52 and 0.01 are fixed
  here and do not move after the run.
- **Amendment after the synthetic self-test, before any real data** (`selftest`: G49's random-walk panel, 24 names,
  7 test years; 2 draws at G49's points, 1 elsewhere). Real-label in-sample equalled the rotation floor (trend HGB d3
  0.614 against 0.615; reversion 0.660 against 0.667), so the floor measures noise fitting as intended. Rule (a)
  fired on noise for trend HGB (d8 +0.029 at 2.0 SE): hence the 0.01 floor (a gain under 0.01 changes no
  conclusion; G46's re-open bar is 0.021 above 0.5). (b) and (c) both held for reversion HGB on noise: hence the
  order above. With 104 ETFs and 16 test years the real SE is several times smaller, but a 2-SE rule over two higher
  points still fires on noise about 5% of the time; the report says so.

## 9. Looks

- The real-label run at G49's settings re-reads G49's recorded out-of-sample setting: not a new look (logged).
- Each new setting's out-of-sample read is a **diagnostic look** on training data: d1, d2, d5, d8, C 0.01, C 100 for
  each primary = 12. In-sample and shuffled-label reads are not looks. The script writes the rows to the theme's look
  accounting, `alpha_research/research/themes/afml-etf-meta/looks.json` (G49's, G52's and G55's looks stay in their
  studies' `data/looks.json`), before it fits anything. They change no verdict; no card may cite them.
- The run refuses if its outputs exist or the theme folder has uncommitted changes. It prints only file paths.

## 10. Outputs and compute

- Outside git: `data/ml_deliverables/g59/` (the event tables). In the theme folder: `insample_g59.py`,
  `insample_g59.json`, `insample_g59_rows.csv.gz` (one row per task x year), `insample_g59.html` (Plotly page),
  `report_g59.md` (Chinese report, a source tag on every line, an intuition with a number for every statistic).
- 4 worker processes, BLAS and OpenMP threads 1. Wall time at most 60 minutes; the usage lines apply.
- G55's direction model (lead item 5): only if cheap after the above; the report says what was done or why not.

## 11. Item 5, G55's direction model (written before it runs)

Cheap, so done: no refit. G55's yearly model-one fits on the training period (looks 23-24, data to 2021-12-31) are
loaded from the git-ignored `data/ml_deliverables/g55/fit/models_m1.pkl`. G55's feature state is rebuilt with G55's
own code at the clock 2021-12-31 (`panel.build`, `base.events`, `panel.matrices`, `real.m1_state`), and must match
the hashes G55 recorded (prices; events: p0, col, p1, y, uniqueness) and reproduce G55's recorded pooled
out-of-sample AUC (`data/stage_c/m1_quality.csv`) within 1e-6, else it stops. Each year's model (2006-2021) scores
the rows it was fit on and that year's events. Statistic: G55's own (DX82), the AUC of P(+1) - P(-1) between +1 and
-1 events within ETF x year, uniqueness-weighted mean over strata (in sample, a row's stratum year is its own year);
F1 per class of the arg-max class (unweighted) and the uniqueness-weighted macro F1. Both labels, both models.
Not a look: the out-of-sample setting is G55's recorded one; in-sample reads are not looks. Script:
`insample_g59_g55.py run`, after the main run (nothing CPU-heavy beside it).

## 12. Addendum (owner 09:00 SGT, lead 09:00): every score on the model's own label (written before it runs)

Owner, verbatim: "在反思一下，我们用了triple bar labelling，对于一个sample我们根据未来1-21天的实际涨跌幅去标定。在模型评估的时候我们也应该用这个label而不是实际涨跌幅".
- Every G59 metric is against the model's own label: the meta-label for G49's primaries (AUC and log loss above
  already are), the three-class triple-barrier label for G55. No return-based metric is in G59.
- **Label pass** (`insample_g59_labels.py run`), at G49's settings (HGB d3, logistic C 1), both primaries, on the
  main run's saved event tables (no data loaded again), real labels and the main run's 20 rotation draws (same
  seeds). Per yearly fit, in sample and out of sample, per side and both sides: the confusion matrix of G49's plain
  gate (take when p > 0.5); precision of each class against its base rate and recall against the share predicted in
  that class (what a coin with the same take share would score); log loss and Brier of the model against two
  base-rate predictors from the training rows (uniqueness-weighted): the side's rate, and each ETF x side's rate
  shrunk to the side's rate with 20 pseudo-labels (as G55 s.3's per-ETF past shares, given the side). Summaries: mean
  over fits (in sample, out of sample) and pooled out of sample. Check: the per-side AUCs equal the main run's.
- **Two references, not 0.5.** (1) The shuffled-label floor (rotation; the permutation beside it for AUC). (2) The
  random-price reference: for the meta-labels, G46's saved strength-0 worlds, window to 2021-12-31 (part
  `b_to2021`, 60 worlds per primary x model, G49's pipeline and settings): their out-of-sample within-side AUC,
  quoted beside the real out-of-sample numbers; for G55, its saved 127-world reference (`reference/worlds.csv`).
  The barrier width comes from trailing volatility and one label window overlaps the next event's features, so a
  label can be partly predictable with no direction in it; these references measure that.
- An in-sample random-price read is run only if it fits the 60 minutes after the above; item 5 (G55) is dropped
  before any of the above.

## Run log

| SGT 2026-12-07 | Step | Result |
|---|---|---|
| 08:59:55-09:09:21 | `insample_g59.py run` at 6e72144 (looks.json written before the first fit) | exit 0, 563 s; G49's `auc.csv` 2006-2020 reproduced: 120 rows, max gap 5e-9 (CSV rounding) |
| 09:09:24-09:11:54 | `insample_g59_labels.py run`, first attempt | stopped at its own check: AUC gaps up to 4.9998e-11 against the main run's rows file, which keeps 10 significant digits; the 1e-12 tolerance ignored that rounding. Nothing written. |
| 09:11:54-09:14:14 | `insample_g59_g55.py run` | exit 0, 138 s; data and event hashes equal G55's fit; pooled out-of-sample scores reproduce `m1_quality.csv` (AUC gap <= 3.6e-9) |
| 09:14 | 3466b9a: the label pass checks its real-label predictions against the main run's saved, unrounded ones (exact) and the per-year AUCs to the rows file's precision (5e-11) | committed before the rerun; no label-pass result had been read |
| 09:14:32-09:16:41 | `insample_g59_labels.py run`, rerun | exit 0, 127 s; predictions equal bit for bit (gap 0); 1,344 per-year AUCs within 5.0e-11 |
| 09:18 | `insample_g59.py page` | `insample_g59.html`, Plotly inlined (the repo's convention for pages); renders 3 figures with G46's reference at G49's points |

Compute: 978 s of the 60-minute cap. The in-sample random-price read (s.12, optional) was not run: G46 saved only
out-of-sample AUCs, so it needs new code around G46's world generator, with its own plan and selftest; the (c) rule
reads in sample against the shuffled-label floor, which is measured. Item 5 (G55) ran.

### Results (the full report, in Chinese: `report_g59.md`)

- Rules (s.8): trend/hgb none; trend/logistic (c); reversion/hgb (b); reversion/logistic none. (a) holds nowhere.
- G49's point (in sample / out of sample, mean of 16 fits / pooled / rotation in sample / rotation out of sample):
  trend hgb .6185 / .5152 / .5122 / .5651 / .5072; trend logistic .5209 / .5028 / .4982 / .5095 / .5059;
  reversion hgb .6431 / .5502 / .5431 / .6169 / .5060; reversion logistic .5710 / .5710 / .5574 / .5154 / .5113.
- Capacity: out of sample never rises with capacity; reversion hgb d8 is .031 below d3 (SE .0116); at d8 real-label
  in sample equals shuffled (.968 trend, .997 reversion); logistic C 1 and C 100 agree to four decimals.
- G46 strength-0 reference (pooled out-of-sample within-side AUC, 60 worlds, synthetic): trend hgb .4997 +- .0110;
  trend logistic .4977 +- .0130; reversion hgb .4965 +- .0082; reversion logistic .4950 +- .0126. Real reversion sits
  4.9-5.7 world SDs above; trend inside the 5-95% band.
- Label pass (pooled out of sample, per side): precision over the side's base rate, trend within +-0.01 (shuffled the
  same), reversion +0.021 to +0.064 (shuffled +0.003 to +0.005). Log loss: only reversion logistic beats both
  base-rate predictors out of sample (by 0.004 and 0.006).
- G55 (item 5): in-sample AUC within ETF x year .835 / .627 / .840 / .637 (cash hgb, cash logistic, drift hgb, drift
  logistic) against pooled out of sample .5435 / .5100 / .5640 / .5346; random-price worlds reaching the real value:
  16, 26, 3 and 9 of 127.
- Learning curve (G49 saved, 15 years): Spearman rho +0.06 (trend logistic), -0.28 (the other three), p >= 0.32.
- Reading: no capacity limit; HGB overfits at G49's depth and more so with depth; trend carries no out-of-sample
  signal on its own label; reversion carries a small one, which logistic holds without overfitting.
