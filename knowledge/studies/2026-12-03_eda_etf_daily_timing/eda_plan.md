# EDA plan — IDEA-071 etf daily timing

*Written 2026-12-03 by researcher ml-signal-demo (plan G39, owner decision DX61). Commit this file **before** running any data (DX42, design §3a step 3). Anything
added after the first data run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7
predictive look reads the training period only, to 2021-12-31 (DX52).*

**What is tested.** Each of the 104 core ETFs (`config/universe/core_etfs.yaml`, role `core`) is timed
on its own, every day: long or cash, with a size between 0 and 1, decided after the close of day $t$
(unshifted weights; the engine applies the execution shift). Two models, as the owner set them (DX61):
a **direction model** whose features are fast and slow trend measures, and a separate **sizing model**
whose features are volatility measures. Final weight $w_{i,t} = d_{i,t} \cdot s_{i,t}$, with
$d_{i,t} \in \{0, 1\}$ from the direction model and $s_{i,t} \in [0, 1]$ from the sizing model.

## 1. Economic chain

From the card's thesis, in four links:

- **Who:** two groups. (a) Investors who react slowly to news, so prices drift on in the direction of
  the news for weeks to months (slow trend). (b) Volatility-targeting and risk-parity books, and
  investors with drawdown limits, who must sell after volatility rises and buy back after it falls,
  whatever the price (fast trend and the sizing side). The payer is the investor who sells late into a
  move or is forced to cut at the low.
- **Pressure:** same-direction trading that continues after the first move: slow reaction keeps
  buying or selling for weeks; forced de-levering after a volatility rise adds selling for days.
- **Trace:** volatility clusters (today's realised vol says much about the next weeks' vol); the VIX
  term structure inverts (VIX/VIX3M above 1) in bursts; trend features change sign only a few times a
  year for slow measures and more often for fast ones.
- **Returns:** each ETF's own next-10-session excess return over cash should be higher, on average,
  after an up-trend than after a down-trend, beyond the ETF's normal drift; and expected returns should
  not rise with predicted volatility, so cutting size when predicted vol is high should raise return
  per unit of risk at the same average exposure.

## 2. Implications

One row at least per link and per failure condition of the thesis. `check` is the function name in
`checks.py`; `tier` is `descriptive` or `predictive` (a predictive row is a P7 look, §4).

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `who_trend_agreement` | who | If many holders react slowly, fast and slow trend agree most of the time and disagree around turns | per ETF and day, the sign of the 21-session and 252-session total return; share of days they agree, by year, 2008-01 to 2025-09-30 | agreement 60–75% of days | agreement under 50% (trend states as random as coin flips) | descriptive |
| `vol_clusters` | pressure | If vol targeters de-lever after vol rises, the rise persists: high vol now means high vol over the next weeks | per ETF, Spearman correlation of 21-session realised vol at $t$ with realised vol over $t+1 \dots t+21$, non-overlapping monthly samples, to 2025-09-30 (future vol, not future mean returns: see note below the table) | median across ETFs at least 0.5 | median under 0.3 | descriptive |
| `vix_term_bursts` | trace | Forced selling shows as short bursts of an inverted VIX curve, and the ETFs' own vol moves with VIX | days with VIX/VIX3M above 1, burst count and lengths; correlation of each ETF's 21-session realised vol with VIX, 2008-01 to 2025-09-30 | bursts mostly under 15 sessions; correlation above 0.5 for equity ETFs | no bursts, or ETF vol unrelated to VIX for equity ETFs (correlation under 0.2) | descriptive |
| `trend_flip_rates` | trace | Slow trend changes sign a few times a year, fast trend more often; the plain rules' turnover sets the cost bar | flips per year of the plain fast rule (EWMAC 16/64) and the plain slow rule (252-session return), per ETF; implied cost drag at 1x costs from turnover only (no returns) | slow 1–3 flips a year; fast 4–12 | fast flips above 20 a year in most ETFs (daily trend is noise) | descriptive |
| `drift_bar` | returns | A long-only timer must beat each ETF's own drift: the share of up 10-session windows is the bar | per ETF, mean daily excess return over DTB3 and the share of positive 10-session excess returns, unconditional (not grouped by any signal), 2008-01 to 2021-12-31 | share 0.52–0.60; a long book earns most of the return | — (sets the bar, cannot refute) | descriptive |
| `p7_direction_timing` | returns | After an up-trend reading, the ETF's next 10 sessions beat its drift | P7-1 (§4) | pooled within-ETF slope $t$ above $c_1$ (§4), timing IC about 0.01 | slope $t$ at or below 0, or inside the drift-only null's 90% band | predictive |
| `p7_sizing_slope` | returns | Returns do not rise with predicted vol, so a smaller size when predicted vol is high costs no return | P7-2 (§4) | slope of forward return on size about 0 or positive | slope $t$ below the 5th percentile of its null (§4) (returns are high exactly when the model cuts size: spikes followed at once by rebounds) | predictive |
| `p7_strategy_after_costs` | returns | The combined book beats the same average exposure held all the time, after 1x costs at daily turnover with the 30-day hold applied | P7-3 (§4) | spanning alpha versus baseline B1 with $t$ above 1.645 after 1x costs | alpha $t$ at or below 0 after 1x costs (theme stop condition 3) | predictive |
| `failure_bear_rebound` | failure:`bear_rebound` | Trend rules are whipsawed at V-shaped turns | share of the plain fast and slow rules' flips that fall on `bear_rebound` days against the share of all days in that state; flips only, no returns | flips over-represented in `bear_rebound` | — (describes exposure) | descriptive |
| `failure_vol_spike` | failure:`vol_spike` | Vol sizing cuts size in spikes; if spikes reverse at once, the cut sells the low | days in `vol_spike`; the plain vol-target size (B3) in and after them; no returns | size about halves in spikes | — (the return side is P7-2) | descriptive |
| `failure_choppy` | failure:choppy, no proxy | Trendless, choppy stretches make the fast rule flip often and pay costs for nothing | rolling 63-session flip count of the plain fast rule; share of days in the top fifth of flip counts, by year | choppy stretches cluster in a few years | — (describes exposure) | descriptive |
| `failure_post_2021` | failure:`post_2021` | Trend and vol-target trading is crowded and public; feature behaviour may have changed after 2021 | flip rates, realised vol persistence and VIX bursts, 2022-01 to 2025-09-30 against 2008–2021 (inputs only, no returns) | similar | flip rates or vol persistence move by more than half (the model's inputs mean something else now) | descriptive |
| `failure_costs` | failure:costs | Daily turnover costs and the 30-day hold eat a plausible timing edge | **row added 2026-12-03 after the synthetic power check (post-hoc): the card's fifth failure condition had no row.** The plain fast rule's flips (as in `trend_flip_rates`) and the after-cost spanning alpha of the synthetic worlds of §8, including an oracle that trades the planted signal; no real return | an edge of IC 0.01 does not survive 1x costs | the oracle at IC 0.01 keeps alpha $t \ge 1.645$ after 1x costs in at least half the worlds | descriptive (post-hoc) |

*Note on `vol_clusters`.* It reads future volatility, not future mean returns, and it is the premise of
every volatility-managed portfolio (Moreira & Muir 2017), so it is kept descriptive. If the lead reads it
as a look, it is folded into P7-2 and no fourth look is added.

## 3. Standard panels

- **P1 signal and input audit** — required: every feature of both models, per ETF: coverage, start
  date, missing days, outliers, the masked CPER days (ETF-KI-2), and VIX/VIX3M coverage (VXVCLS starts
  2007-12).
- **P4 events, regimes and change over time** — required: the VIX burst list from the trend-meta-ts
  close memo (G31) and the regime proxies `bear_rebound`, `vol_spike`, `high_vol`, `equity_bear`,
  `post_2021`; inputs only.
- **P8 redundancy** — required: correlation of the trend features with each other, of the vol features
  with each other, and between the two sets; correlation of the direction score with G38's 22 features
  where they overlap (12-1 momentum, realised vol, VIX).
- **P2 linear relation (beta ± NW SE)** — not used: the card's relation is the P7 slope itself.
- **P3 tails (exceedance correlation, tail beta)** — not used: long or cash per ETF, no hedge leg.
- **P5 multi-asset rotation** — not used: a time-series card; each ETF is timed on its own.
- **P6 futures curve** — not used: ETFs only.

## 4. P7 predictive looks (counted; at most 3)

Each look is one signal-ledger row in the card's family (BH and n_trials). A look reads the
training period only: the tool cuts the score and the returns at 2021-12-31 and refuses a later
clock (DX52). A card whose data start after that date has no look to run. Write each as
`- P7-<n>: <question>, horizon <h> sessions, <cross_sectional | time_series>`, or write `none`.

- P7-1: does the direction model's out-of-sample score, less its ETF's training base rate, predict the ETF's next-10-session excess return over cash, pooled within ETF, 2012-01 to 2021-12-31, horizon 10 sessions, time_series (pooled_within)
- P7-2: does the sizing model's out-of-sample size $s_{i,t}$ predict the ETF's next-10-session excess return (expected about zero or positive), pooled within ETF, 2012-01 to 2021-12-31, horizon 10 sessions, time_series (pooled_within)
- P7-3: does the combined weight $w_{i,t} = d_{i,t} s_{i,t}$ predict the ETF's next-10-session excess return, pooled within ETF, with the book's spanning alpha against the baselines after 1x costs and the 30-day hold reported from the same weights, 2012-01 to 2021-12-31, horizon 10 sessions, time_series (pooled_within)

**Family and counting.** All three looks go to family `ts_momentum`. The family already holds three
rows (IDEA-037's `tsmom_12_1`, `ewmac_multi`, `breakout_multi`), and G38's one real-data look
(2026-12-03, `knowledge/studies/2026-12-03_ml_signal_demo/`) counts here because its 22 features
overlap this card's (12-1 momentum, realised vol, VIX). A later screen of this card therefore declares
`n_trials` 8: three IDEA-037 rows, G38, these three looks, the screen.

**What else each look reports (same weights, same data, no extra trial).** Pooled timing IC
(Spearman), per-ETF slope $t$ (median and the share above 0), the result for the exempt group and the
held group separately (counts only), and the real statistic's percentile in the drift-only null (§7).

**Mode (settled 2026-12-03 12:52 SGT, before any data run).** All three looks run through
`predictive.run_look` with `scope="time_series"` and `pooling="pooled_within"` (added in commit c4bfc78,
lead's go 12:50): score and forward return demeaned within each ETF, so each ETF's drift and any
static tilt between ETFs stay out (they belong to the baselines); pooled slope over all ETF-dates;
Driscoll–Kraay $t$ (moments summed across ETFs per date, Newey–West lag = 10). The ledger row carries
the tool's normal-tail $p$-value, unchanged.

**Reading rule: the critical value comes from our own null, not 1.645 (lead's instruction 2026-12-03).**
On synthetic panels (cross-ETF correlation 0.6, horizon 10, score persistence 0.95, 1,000 dates, 20
ETFs, 200 seeds) the Driscoll–Kraay $t$ rejected 7.5% at a nominal 5%. So each look is read against
$c_k$, the 95th percentile of its own null $t$ at the real setup, fixed before any real look:
- **Null panels:** 1,000 seeds, the real panel shape of the test window (each ETF's real dates,
  2012-01 to 2021-12-31, daily), horizon 10, returns with no timing: each ETF's real mean daily excess
  return, a GARCH(1,1) volatility path as in §8, and a common factor set so the median pairwise
  correlation of daily returns equals the real one (2008–2021, an unconditional statistic of returns
  alone, read in the descriptive step).
- **Null scores:** for look $k$, a score with the persistence (median lag-1 autocorrelation within ETF)
  and the median cross-ETF correlation of that look's score in the §8 strength-0 synthetic worlds,
  which run through the exact pipeline before any real look. P7-1 uses the direction score, P7-2 the
  size, P7-3 the combined weight.
- **Rule:** $c_k$ = the 95th percentile of the 1,000 null $t$ (for P7-2, whose refutation is on the low
  side, also the 5th percentile). A look's result "passes" only if its $t$ is above $c_k$; if $c_k$ is
  below 1.645, 1.645 is used. $c_1, c_2, c_3$ go into `eda.md` with the seeds before the first look.
  The spanning-alpha $t$ of P7-3 (one book return series, Newey–West) keeps 1.645 and is read with the
  B4 drift-only null percentile beside it.

## 5. Labels, overlap and the split

- **Label horizon:** 10 sessions. Direction label $y_{i,t} = 1$ if the ETF's compounded total return
  over sessions $t+1 \dots t+10$ exceeds the compounded DTB3 return over the same days, else 0. Sizing
  label: log realised vol of daily returns over $t+1 \dots t+10$ (annualised). Fixed, not searched.
- **Walk-forward split:** model data start 2008-01-02 (VXVCLS starts 2007-12; slow features need 252
  sessions of history, so each ETF enters when it has them). First fit on 2008-01 to 2011-12; test
  2012-01 onward; refit at the start of every calendar year on all data before it (expanding). Test years
  2012–2021: ten refits per model.
- **Purge and embargo (AFML ch. 7):** at each refit, training rows whose label window reaches the test
  start are dropped (purge, 10 sessions), and a further 10 sessions before the test start are dropped
  (embargo, equal to the horizon). The last training label ends 20 sessions before the first test day.
- **Sample-uniqueness weights (AFML ch. 4):** with daily rows and a 10-session label, each row's label
  overlaps its neighbours'. Each row gets its average uniqueness (the mean over its label window of
  1 / the number of that ETF's labels covering each day: about 0.1 inside a series), times $1/N_t$ so each
  date carries the same total weight however many ETFs exist. Tree bagging draws a fraction of rows
  equal to the mean uniqueness (AFML 4.5).
- **Clock:** no row, label or test day after 2021-12-31 enters a model or a look. Descriptive checks read
  to 2025-09-30 and never use the models' output.

## 6. The two models, fixed now

**Pooling, settled by the owner (2026-12-03, through the lead: "G39 也用 104 只一起训练吗？推荐：一起训练。"
→ "好的"; amended before any data run).** One shared direction model and one shared sizing model,
trained on all 104 ETFs together; trend features scaled by each ETF's own volatility; an asset-class tag
as one input; each ETF still gets its own daily signal and size.

**The asset-class tag.** The `bucket` field of `config/universe/core_etfs.yaml` holds one ETF per bucket
(104 buckets), so as a feature it would be a ticker identifier and would let the trees learn each ETF's
drift. The tag is therefore a fixed grouping of the buckets into six classes, written here before any
data: `rates` (9: ust_short, ust_belly, ust_intermediate, ust_long, ust_strips, tips, mbs, munis,
us_aggregate), `credit` (8: ig_credit, hy_credit, em_debt_usd, em_local_debt, bank_loans, convertibles,
preferreds, floating_rate), `commodities` (10: gold, silver, crude_oil, copper, agriculture,
broad_commodity, natural_gas, wheat, platinum, palladium), `equity_us_broad_style` (11: us_equity_large,
us_equity_small, us_quality, us_min_vol, us_value, us_small_value, us_growth, us_momentum, us_dividend,
us_midcap, us_equal_weight), `equity_international` (27: the country and region buckets, with
china_internet), `equity_us_sector_theme` (39: every other bucket, the US sectors, industries and
themes). It enters both models as a categorical feature.

**Direction model.** LightGBM classifier, one model pooled over all ETFs, no ticker feature, the asset-class tag as an input. Features
(all from total-return closes up to $t$, trend measures divided by the ETF's trailing 63-session vol where
they are price differences):

- returns over 5, 10, 21, 63, 126 and 252 sessions, and 252 skipping the last 21;
- EWMAC crossovers $(\mathrm{EMA}_f - \mathrm{EMA}_s)/\sigma$ at 8/32, 16/64, 32/128, 64/256;
- distance of the close from its 50- and 200-session moving averages, over $\sigma$;
- breakout position $(P_t - \min_N)/(\max_N - \min_N)$ at $N$ = 20 and 120;
- fast/slow disagreement: 1 if the 21-session and 252-session returns have opposite signs.

Apart from the asset-class tag, no volatility, VIX or macro feature enters the direction model. Settings: 300 trees, learning rate
0.03, 7 leaves, at least 500 rows per leaf, feature fraction 0.8, bagging fraction = mean uniqueness,
seed 0. Output $p_{i,t}$; $d_{i,t} = 1$ if $p_{i,t} > 0.5$ (expected excess return above zero), else 0.

**Sizing model.** LightGBM regressor, pooled over all ETFs, no ticker feature, the asset-class tag as an input, predicting the sizing label (log
realised vol over the next 10 sessions). Features: log VIX, VIX/VIX3M (FRED VIXCLS and VXVCLS through
`get_data` with the default `pit=True`), the ETF's log realised vol over 5, 21, 63 and 252 sessions,
the ratio of 5- to 63-session vol, and 21-session downside semivol. Settings as the direction model
except 7 leaves, 300 trees, learning rate 0.03, objective L2. Output $\hat\sigma_{i,t}$.

**From predicted vol to a size.** $s_{i,t} = \min\left(1, \; \sigma^{*}_{i} / \hat\sigma_{i,t}\right)$,
where $\sigma^{*}_{i}$ is the median of the ETF's own predictions over its training window at the last
refit. Size is about 1 at the ETF's typical vol, falls when predicted vol is above it, and never exceeds
1 (no leverage).

**Tuning.** None on real data. The settings above are fixed here. If the synthetic power check (§8)
shows a setting breaks the pipeline (for example no tree splits), one change may be made on synthetic
seeds only, recorded in `eda.md` before the first real look.

## 7. Baselines every number is read against

- **B1 same exposure, always long:** each ETF held at a constant weight equal to the strategy's own
  average weight on it over the test period. The binding comparison (VERDICT-001: a sizing rule has to
  beat the same average exposure, not only cut drawdown).
- **B2 plain trend rules, no ML:** fast, long if EWMAC 16/64 is positive; slow, long if the 252-session
  return is positive (Moskowitz, Ooi & Pedersen 2012); weight 1 when long.
- **B3 plain vol target, no ML:** always long, $s = \min(1, \sigma^{*}_{i} / \sigma^{63}_{i,t})$ with
  trailing 63-session vol and the same $\sigma^{*}$ rule.
- **B4 drift-only null (PP-076):** 20 synthetic worlds where each ETF's returns keep its real mean daily
  excess return (2008–2021) and real volatility path but carry no timing; the exact pipeline is run on
  each, and every real statistic is given as a percentile of this null.

Each look reports the strategy against B1, B2 (both), B3 and B4.

## 8. Synthetic power check (before any real look)

Modelled on G38 block 1, through the exact pipeline of §5–7 (same features, settings, split, weights,
costs and hold), on the real calendar and the real panel shape (each ETF's real start date).

- **World:** daily excess return $r_{i,t+1} = \mu_i + \sigma_{i,t}\,(\kappa\, z_{i,t} + \varepsilon_{i,t+1})$,
  with $\mu_i$ the ETF's real mean, $\sigma_{i,t}$ a GARCH(1,1) path (persistence 0.98, so vol clusters
  and expected return does not rise with vol), $\varepsilon$ Student-$t$ with 5 degrees of freedom,
  and $z_{i,t}$ the standardised EWMAC 16/64 of the synthetic prices (a planted trend).
- **Planted strengths:** $\kappa$ set so the timing IC at 10 sessions, beyond drift, is **0, 0.005, 0.01
  and 0.02** (calibrated once on a long pilot path). 0 is the drift-only null; **0.01 is the plausible
  strength** (the card's written prior); 20 seeds each.
- **Pass in a world:** P7-1 slope $t$ above $c_1$ (§4: the strength-0 worlds run first, give the score's persistence and cross-ETF correlation, the 1,000 null panels then give $c_1$, and every strength is read against it) and P7-3 spanning alpha against B1 with $t \ge 1.645$
  after 1x costs and the hold.
- **Readouts:** power at each strength (share of seeds passing), the false-positive rate at strength 0
  (must be at most 0.10, or the standard errors are fixed before any real look), and turnover and cost
  drag.
- **Stop:** power below 0.20 at strength 0.01 is the theme's stop condition 2: no real look is run and
  the EDA closes with that number.

## 9. Costs, turnover and the 30-day hold

- **Costs:** the factory's default model (`costs.default_model: ibkr_tiered`,
  `alpha_research/backtests/costs/ibkr.py`) at the factory design capital, on every change of weight,
  reported at 1x, 2x and 3x. Turnover: annual one-way, per ETF and for the book.
- **Hold:** the 30-day per-lot FIFO hold (DX38) is applied by `alpha_research/backtests/hold.py`
  (`apply_min_hold`) with the run-time hold map (`core.universe.TradableRegistry.hold_map`). 44 of the
  104 ETFs trade freely and 60 carry the hold; results are reported for the book and for the two groups,
  counts only, never names.
- **Theme stop condition 3:** if P7-3's alpha against B1 is not positive with $t$ above 1.645 after 1x
  costs and the hold, the edge does not survive daily turnover and the theme stops.

## 10. Order of work

1. This plan, committed and pushed.
2. Descriptive checks and P1/P4/P8 (inputs only).
3. The synthetic power check (§8). Stop if power at 0.01 is below 0.20.
4. The tool change for pooled time-series looks (§4), its own commit with tests, unless the lead says no.
5. P7-1, P7-2, P7-3 in that order, each once.
6. `eda.md` with the recommendation in section 8.
