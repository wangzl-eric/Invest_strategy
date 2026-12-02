# 2026-12-03: created by researcher trend-meta-ts, plan G31 (RF-TEAM triage). No card, no trial.
# 2026-12-03: G35 — (d) confirm-group line corrected: (e) read the confirm side's unconditional moments (review theme_stop-5 F5).

# G31 triage: trend meta-labeling on the core ETFs

The theme's lens is to skip a long trend trade when the trend's own state, the cross-asset
state or a filtered market state says a turn is near. This triage is done before any card, scan
or fit. It covers the data (a), the market-group split (b), the economic chain (c), the draft
scan design (d) and a hand power read (e).

In this assignment no score, feature or label is paired with a forward return, on either side.
Every number comes from [`triage_g31.py`](triage_g31.py):

- The split run (`--sims 0`) writes [`triage_g31_split.json`](triage_g31_split.json) and the data
  table [`triage_g31_split_data_table.csv`](triage_g31_split_data_table.csv). It was committed and
  pushed before (d) was written.
- The full run (`--sims 300`) writes [`triage_g31.json`](triage_g31.json) after (d) was written.

Run it from the repo root with `DATA_LAKE_ROOT` set:
`PYTHONPATH=. python alpha_research/research/themes/trend-meta-ts/triage_g31.py <out.json> --sims N`

## (a) Data

- **Universe:** the 104 names with role `core` in `config/universe/core_etfs.yaml` (version 2). The
  2 cash names are cash.
- **Source:** the lake's yfinance daily bars, `tr_index` field (total return), read through
  `load_bundle` at research clock 2025-09-30. Cash is DTB3 through the bundle (PIT).
- **Per-name table:** [`triage_g31_split_data_table.csv`](triage_g31_split_data_table.csv) gives each
  name's bucket, asset class, first total-return date, years of history to 2021-12-31, whether the
  scan can use it, and known issues.

| Asset class (from the bucket) | Names | First TR date, earliest to latest |
|---|---|---|
| US equity (broad, style, size) | 11 | 1993-01-29 to 2013-07-18 |
| International equity (regions, countries) | 26 | 1996-03-18 to 2015-09-17 |
| Sectors and themes | 40 | 1998-12-22 to 2016-09-13 |
| Rates (Treasuries, TIPS, MBS, munis, aggregate) | 9 | 2002-07-30 to 2009-11-04 |
| Credit (IG, HY, EM debt, loans, converts, preferreds) | 8 | 2002-07-30 to 2011-06-17 |
| Commodities | 10 | 2004-11-18 to 2011-11-15 |

- **What the scan can use: 103 of 104 names.** The rule is a first total-return date on or before
  2015-12-31. That leaves one year of warm-up for the 12-1 trend rule and at least five years of
  labels to 2021-12-31: five purged folds of about a year each, against a 63-session embargo. BOTZ
  (first date 2016-09-13) is out. 40 names start by 2003-01-02 and 77 by 2008-12-31, so the early
  panel is thin and mostly equity.
- **Known issues:**
  - **ETF-KI-2:** CPER's bad print on 2014-12-04 is in the total-return index too. It moves any
    trend or volatility feature of CPER for up to a year. The scan masks that day and the next
    one before computing features (a written choice, not tuned).
  - **ETF-KI-3:** 35 names have 1 to 4 days where the as-traded close jumps on a split. Features
    and labels use the total-return index only, so these days do not touch them. No price-level
    feature on `close` is allowed.
- **Minimum hold.** The config's minimum hold for names off the local exempt list is 30 calendar
  days. Per the theme scope, it is treated as binding for every name: barriers become active
  only after it. No list of names is used or written.

## (b) Market-group split (rule 3)

**Rule, written before the split was computed:**

- **Returns:** non-overlapping 21-session total returns of the 103 usable names, to 2021-12-31.
- **Clustering:** single linkage on 1 − correlation, cut at a correlation of 0.80. Any two names
  whose 21-session returns correlate above 0.80 end up in one cluster. Each cluster goes wholly to
  one side, so every cross-side pair correlates at or below 0.80.
- **Placement:** clusters in descending size. Each cluster goes to the side holding fewer names of
  its dominant asset class, then to the side with fewer names, then to discovery.
- This step pairs returns only with returns. It is not a P7 look.

**Why single linkage.** The first draft used average linkage at the same cut. It gave 48 clusters,
but the highest cross-side correlation was 0.90 (XLK and IGV; IWD and EFA 0.89). With pairs that
close, the confirm side is not untouched. Single linkage gives up balance to keep every
cross-side pair at or below 0.80. Equities form one block in 21-session returns: single linkage
puts 63 names in one cluster at 0.80 and 48 at 0.85. So an equity-balanced split cannot have a
low cross-side correlation.

**Result: 26 clusters.**

- Discovery has 69 names: the 63-name equity cluster, plus USO and GSG, TIP, MUB, WEAT, PPLT.
- Confirm has 34 names:
  - the Treasury and IG cluster: SHY, IEI, IEF, TLT, ZROZ, LQD, MBB, AGG;
  - the gold and silver cluster: GLD, SLV, GDX, GDXJ, SILJ;
  - the energy cluster: XLE, XOP, OIH, AMLP;
  - single names: INDA, DBA, UNG, XLU, VOX, XBI, URA, ICLN, LIT, KWEB, VNM, KSA, EIDO, FLOT, BKLN,
    PFF, PALL.

| | Discovery | Confirm |
|---|---|---|
| Names | 69 | 34 |
| US equity / intl equity / sectors and themes | 11 / 22 / 25 | 0 / 4 / 14 |
| Rates / credit / commodities | 2 / 4 / 5 | 7 / 4 / 5 |
| Highest cross-side corr of 21-session returns | 0.798 (SPY and VOX) | |
| Mean cross-side corr | 0.277 | |

So the per-asset confirmation tests the lens on different markets from those it was found on:
bonds, precious metals, energy and single country or theme names. Rule 3 states this as the
purpose of the split ("the same lens in more than one market").

**Equal-date breadth, pairwise rule.**

- $N_{\text{eff},t} = N_t / (1 + (N_t - 1)\,\bar\rho_t)$.
- $\bar\rho_t$ is the mean over the pairs alive at $t$ of the product of two moments: the score
  moment of Y's 1/0 form and the return moment of the forward excess total return at the horizon.
  Both are uncentred, and each series is scaled by its own RMS.
- $B = T^2 / (252 \sum_t 1/N_{\text{eff},t})$, in asset-years.
- The moments are computed one at a time, so no score is paired with a return.

| Window | h | T (years) | mean pair product | $N_\text{eff}$ mean / last | B |
|---|---|---|---|---|---|
| Discovery side, to 2021-12-31 | 63 | 27.8 | 0.519 | 1.68 / 1.90 | 44.9 |
| Confirm side, to 2025-09-30 (per-asset route) | 63 | 25.4 | 0.173 | 4.16 / 5.06 | 88.6 |
| Confirm side, 2022-01-01 to 2025-09-30 (time row) | 63 | 3.5 | 0.138 | 6.13 | 21.3 |
| Discovery side, to 2021-12-31 | 21 | 27.8 | 0.510 | 1.71 / 1.93 | 45.7 |
| Confirm side, to 2025-09-30 | 21 | 25.6 | 0.183 | 3.98 / 4.83 | 86.9 |
| Confirm side, time row | 21 | 3.6 | 0.162 | 5.35 | 19.5 |

The discovery side is broad in names but narrow in bets: 69 names give about 2 independent picks a
date, because the 1/0 trend scores and the equity returns move together. The confirm side has
half the names and about 2.5 times the independent picks.

## (c) Economic chain

**Lens.** A trend follower holding a long is paid for carrying the trend. At a turning point it
pays the contrarian rebalancer and the liquidity provider who take the other side. The meta-label
bets that a turn shows in the trend's own state, and in the market's state, before the slow rule
flips. Skipping the long cells in that state keeps the premium with fewer losses.

| Link | Claim | Trace in our data (read only in the scan, discovery side) |
|---|---|---|
| Who pays | **Turning points:** the slow trend holder, still long when the turn begins. It pays the contrarian who sells strength and the dealer who absorbs the unwind. **Elsewhere:** the hedger who lays off risk pays the trend holder (Moskowitz, Ooi & Pedersen 2012; Hurst 2013, notes held) | Long cells of Y split by the gate: kept against skipped |
| Pressure | Slow capital exits only when its slow signal flips, so a turn is first a fall in the short-horizon trend, then a rise in volatility, then the slow flip | Fast-slow disagreement and the vol change lead the slow flip (a descriptive panel, scores only) |
| Trace | In that state the asset's next 63 sessions earn less than an average long cell | The scan's out-of-fold delta IC at h 63, discovery side only |
| Return | Skipped cells must earn at most $1/(1+\sqrt{p})$ of the average long cell's return: 0.54 at a keep share of 0.7. Otherwise the drift given up (VERDICT-014) outweighs the losses avoided | The confirm-side screen's delta_ic (rule 5) |

**Failure conditions, with a regime proxy from `alpha_research/signals/regimes.py`:**

1. **Turns from news with no warning:** the trend's state is calm right up to the turn.
   **Proxy:** `vol_spike` (VIX at least 1.5 times its 21-day low). Turns that start inside a
   vol_spike with no prior disagreement or vol rise are the gate's blind spot. The scan reports
   the lift outside vol_spike dates.
2. **Trend earns nothing for years (a drought).** If the long cells earn only drift, a skip gate
   gives up drift and loses. **Proxy:** none in regimes.py. A drought shows only in the ungated
   book's own return, which cannot be read ahead. Unmeasurable ex ante; the failtest reads it
   after the screen as Y's ungated IC on the screen window.
3. **Strong drift regimes:** calm, QE-supported rallies, where every skipped cell gives up
   drift. **Proxies:** `low_vol` (VIX below 15) and `qe_expanding`.
4. **Bear-market rebounds:** the slow rule is in cash, so no long cell exists and the gate can do
   nothing. This is a missed rally, not a loss a skip gate can avoid. **Proxy:** `bear_rebound`.
   The gate is not expected to help there and is not judged there.
5. **The confirm side is bond-heavy, so rate turns matter.** A trend turn in duration comes from
   the policy path. **Proxies:** `rates_rising` and `hiking_cycle`. 2022 is in the confirm window
   and is a turn of exactly this kind.

**Not a repeat:**

- **IDEA-037** screened the trend rules themselves (TSMOM 12-1, EWMAC, breakout) as signals
  against equal-weight and inverse-vol baselines, and lost under rule set 1. Here the trend rule
  is Y and is held fixed. The test is only whether a skip gate adds to the same ungated trend
  book (delta_ic). Equal-weight is not the bar.
- **cond_trend_gate_equity_rp** (PASS, now the FORCED candidate rp_trend_book_v1) used trend as
  the gate X on an equity risk-parity book, with a crisis-month metric. Here trend is the base,
  the gate sits on top of it, and the metric is delta_ic on a signal base, because rule 5 rules
  out a book base.
- **VERDICT-014:** on a long-only ETF book a slow state's IC is mostly the assets' drift. This
  design measures the gate against the ungated trend book, not against zero. The break-even above
  carries the drift term: a gate that skips 30% of long cells and knows nothing has a negative
  delta of about $(\sqrt{0.7}-1)\,IC_u$.
- **IDEA-001:** the HMM stock-bond state failed as alpha (IC −0.001) and as a single gate (BH p
  0.80). Here a filtered Kalman state is one feature family inside a per-asset take-or-skip model,
  and its stock-bond input is left out. A candidate whose lift comes from it is date-level and is
  confirmed on the time row (rule 4), with episodes counted.
- **IDEA-040:** a trend follower's position at the extreme of its own range was trimmed, and the
  IC was −0.044, the wrong sign: stretched trends kept going. That is prior evidence against a
  stretch feature. Here stretch is one input to a skip decision inside a fixed trend book, never
  a traded trim. The scan reports stretch's own out-of-fold sign, and the prior for it is zero or
  negative.
- **IDEA-066** (bear gate on 12-1 momentum, delta IC about 0.010 from two bear spells, closed) and
  **IDEA-009** (a trend rule hedges only crashes longer than its lookback). Turns shorter than the
  lookback are this gate's target, and date-level evidence comes in few episodes. This is why rule
  4 routes date-level candidates to the time row.
- **IDEA-057** and **VERDICT-001** (volatility scaling closed or rejected): the vol-change feature
  is near them. A skip is all-or-none per cell, not a scale, but the prior for it is weak.

## (d) Draft scan design

This is a draft. It becomes `scan_plan.md` once the scan toolkit (G5) is merged. Nothing is fitted
in G31. Every choice below is written before any run that pairs a feature or label with forward
returns.

**Data and window**

- **Discovery group:** the 69 names of (b), to 2021-12-31 only (Scope; review round 2 F8).
- **Labels:** any label whose window passes 2021-12-31 is dropped.
- **Confirm group:** the 34 names of (b). No score, feature or label of theirs is paired with a return
  before the screen. *Corrected 2026-12-03 (G35, review theme_stop-5 F5):* part (e) did read the
  confirm side's unconditional moments (breadth from return moments, the drift-only $IC_u$ from each
  name's mean and RMS of forward returns, and the synthetic paths' daily means, volatilities and
  correlations). That is not leakage, but a re-open counts it as a look at the confirm side.
- **Final-run data:** from 2025-10-01 on, for the final run only.
- **Cleaning:** CPER's 2014-12-04 print and the session after it are masked before any feature is
  computed (ETF-KI-2). Features and labels use `tr_index` only (ETF-KI-3).

**Primary rule (Y), one rule, not searched**

- **Rule:** long when the 12-1 total return in excess of cash is positive (252 sessions ending 21
  sessions ago, cash = DTB3); otherwise cash. It scores 1 when long and 0 in cash.
- **Why this rule:**
  - It is the rule of Moskowitz, Ooi & Pedersen 2012 and Hurst 2013 (notes held).
  - The same rule is already recorded in the ledger (`tsmom_12_1_track_a`), so $IC_u$ has a
    recorded reference.
  - The skip leaves out the one-month reversal.

**Label: triple barrier on each long cell of Y**

- **Volatility:** $\sigma_t$ is the EWMA daily excess-return volatility at $t$ (half-life 21
  sessions).
- **Horizontal barriers:** $\pm 1.0\,\sigma_t\sqrt{63}$ around the total-return index at $t$,
  symmetric. These are the owner's "点位" in volatility units.
- **Why 1.0 and symmetric:** the base rate stays near the drift's sign rate; the width is not
  searched.
- **Vertical barrier:** 63 sessions.
- **Hold:** barriers become active only from the first session at least 30 calendar days after $t$
  (the minimum hold, binding for every name).
- **Value:** 1 if the upper barrier is hit first, 0 if the lower barrier is hit first. At the
  vertical barrier, 1 if the excess return is positive, else 0.

**Features, by family; every one is causal and comes from `tr_index`**

- **(a) Trend-own, per asset:**
  1. fast-slow disagreement: the 21-session excess return is at or below 0 while Y is long (the
     IDEA-071 feature);
  2. trend age: log sessions since Y last turned long;
  3. stretch: the 12-1 excess return over $\sigma_{252}\sqrt{252}$;
  4. the 63-session excess return over $\sigma_{63}\sqrt{63}$;
  5. vol change: $\log(\sigma_{21,t}/\sigma_{21,t-21})$;
  6. vol ratio: $\sigma_{21}/\sigma_{252}$;
  7. drawdown from the 252-session high of the TR index.
- **(b) Cross-asset, per date, from the side's own names only (review F2):**
  1. the share of the side's names with Y long;
  2. the share of the side's long names in fast-slow disagreement;
  3. the side's mean vol change;
  4. the cross-sectional dispersion of the side's 21-session returns.
- **(c) Market state from a Kalman filter.** The model is below.

**Kalman model (family c)**

- **Model:** statsmodels `DynamicFactor`, one factor, AR(1). It is fit to four daily inputs, each
  standardised on the fit window:
  - log VIXCLS;
  - BAA10Y (Moody's Baa minus the 10-year yield). The lake's HY OAS (BAMLH0A0HYM2) starts only on
    2023-11-28, so it cannot be used;
  - T10Y2Y;
  - the log of the side's equal-weight 21-session realised volatility, computed from that side's
    names only (review F2).
- **Data rules:** the three FRED series go through `quant_data.api.get_data` with `pit=True`. The
  stock-bond correlation is left out (IDEA-001).
- **Estimation (rule 1):**
  - The window expands from 2003-01-02.
  - The model is re-fit each January on data to the prior 31 December; the first fit is at
    2005-12-31.
  - Only `filtered_state` is used, never the smoothed state.
- **Features:** the filtered factor; its 21-session change; the largest absolute standardised
  innovation across the four inputs; and the 5-session sum of squared standardised innovations
  (the "regime change" read).
- **Every family (c) feature is date-level.**

**Model classes and grids (fixed; no search beyond them)**

- **Logistic regression** (L2, standardised features): C in {0.01, 0.1, 1}.
- **HistGradientBoostingClassifier:**
  - max_depth in {2, 3};
  - max_iter in {100, 300};
  - learning_rate 0.05, min_samples_leaf 500, l2_regularization 1.0;
  - no early stopping.
- **Feature sets:** (a); (a)+(b); (a)+(b)+(c). That makes 7 configurations × 3 sets = 21 fits.
- **Unfitted rule:** the single pre-registered feature (a1, IDEA-071) runs as a rule with no
  fitting.
- **Within a set:** the configuration with the best out-of-fold log-loss is kept. The choice uses
  log-loss, not the screen metric.
- **XGBoost:** runs beside HGB only after the owner's environment switch (DX58). Pick rule, fixed
  now: HGB unless XGBoost's out-of-fold delta IC beats it by more than one out-of-fold standard
  error.

**Gate**

- Keep a long cell when the predicted probability is at or above that asset's training-fold
  quantile for a keep share of 0.7. The keep share is fixed by design and not tuned.
- This is a per-instrument threshold gate, rule 5's X.

**CV**

- Purged k-fold, k = 5, on date blocks (`purged_kfold_split`).
- Purging uses the label end times (the barrier-hit dates).
- The embargo is at least 63 sessions.
- Sample weights by label uniqueness (AFML ch. 4).
- Fits use the discovery group to 2021-12-31 only.

**Ranking: at most 3 candidates (rule 6)**

A candidate is one of the three feature sets' kept fits, or the IDEA-071 rule. Each must pass all
of these:

1. its out-of-fold delta IC (uncentred time-series IC at h 63, gated minus ungated, keep share
   0.7) is positive. Positive delta already means the skipped cells beat the break-even;
2. it holds in both halves of the discovery window (before and from 2010-01-01);
3. the lift survives a cost of 10 bp a side for each gate switch.

Those that pass are ranked by the Newey-West t of the out-of-fold delta IC, and the top 3 are
kept. Each must state who pays (DX16); without a story a candidate goes to
`knowledge/brain/INBOX.md` only.

**Date share and confirm route (rule 4; review round 2 F9)**

- **Measure:** for each candidate, refit the same configuration fold by fold with every feature
  demeaned by date across the discovery side, and compute its out-of-fold delta IC. The date
  share is 1 − (demeaned lift / full lift). Family (c) features demean to zero.
- **Per-asset candidate:** keeps at least half of its lift after demeaning. It is confirmed on the
  confirm group to 2025-09-30, with the model pinned by sha256.
- **Date-level candidate:** keeps less than half. It goes to the time row: fit on the discovery
  group to 2021-12-31, confirm on the confirm group from 2022-01-01 to 2025-09-30, with episodes
  counted. Its card counts evidence in stress episodes, not asset-years. A power read below 0.20 on
  the time row sends it to `knowledge/brain/INBOX.md` only.

**Burst rule and macro-event list (rule 4; review F4), fixed now**

- **Burst:** VIXCLS (PIT) close above 30, with spells merged when the gap is at most 63 sessions.
  A burst that crosses 2021-12-31 counts on neither side.
- **VIX bursts, 2003-01-01 to 2025-09-30:**
  - 14 bursts: 10 wholly in discovery, 3 wholly in confirm, 1 crossing the cut and dropped.
  - The 3 confirm bursts start on 2022-09-27, 2024-08-06 and 2025-04-04 (one session after the
    raw-date count in the theme file, because of the PIT lag).
  - At a 5-session gap there are 30 bursts.
  - From `triage_g31.json`.
- **Macro events** (dates from the public record, written before any run; "macro event" means a
  dated turn in rates, credit or risk):

| Side | Events |
|---|---|
| Discovery (10) | 2007-08-09 BNP fund freeze · 2008-09-15 Lehman · 2010-05-06 flash crash · 2011-08-05 US downgrade · 2013-05-22 taper testimony · 2015-08-11 CNY devaluation · 2016-06-23 Brexit vote · 2018-02-05 volatility ETP blow-up · 2018-10-10 Q4 sell-off · 2020-02-24 COVID sell-off |
| Confirm (5) | 2022-03-16 first hike of the cycle · 2022-09-23 UK mini-budget · 2023-03-10 SVB · 2024-08-05 yen carry unwind · 2025-04-02 US tariff announcement |

**Screen (rule 5)**

- **Horizon:** h = 63, because the vertical barrier is 63 sessions.
- **Form:** `signals condition` on a signal base, with metric `delta_ic`, one trial in family
  `ts_momentum`.
- **PASS:** BH-adjusted p ≤ 0.067 and a positive delta.

## (e) Power read (rule 5, by hand)

All inputs come from `triage_g31.json` (full run, 300 synthetic paths, seed 20261203).

**The statistic.** $\Delta IC = IC_u\,(\sqrt{p}\,(1+L) - 1)$, read at the screen horizon h 63 in Y's
1/0 form, with keep share $p = 0.7$.

**Break-even and drift term.**

- A gate that knows nothing ($L = 0$) gives $\Delta IC = (\sqrt{0.7} - 1)\,IC_u = -0.163\,IC_u$.
  That is the drift given up.
- Break-even is $L = 1/\sqrt{p} - 1 = 0.195$: skipped cells must earn at most 0.54 of the average
  long cell.
- The IDEA-071 feature skips more. Its keep share on the discovery side, from scores only, is
  0.604, so its break-even is $L = 0.287$ (skipped cells at most 0.56 of average).

**$IC_u$, bracketed (review round 2 F10).** No recorded result is in Y's form.

| Source | Value | Form and horizon | Direction of the error |
|---|---|---|---|
| Ledger, ts_momentum rows (track_a) | 0.0373 / 0.0535 / 0.0595 | continuous scores, h 21, 18 names | understates the 1/0 form at h 63 (drift IC grows with $\sqrt{h}$ and is fully harvested by a 1/0 score) |
| Drift-only, confirm side to 2025-09-30 | **0.126** | 1/0, h 63; $\sqrt{q_i}\,\bar f_i/\mathrm{rms}(f_i)$ from scores and unconditional returns, never paired | understates if trend timing works (long cells earn more than average); overstates in a trend drought |
| Drift-only, confirm time row 2022 to 2025-09 | 0.080 | 1/0, h 63 | as above; long share only 0.45 |
| Drift-only, discovery side to 2021 | 0.183 | 1/0, h 63 | (for scale only) |
| Synthetic paths (drift only, confirm side) | 0.112 | 1/0, h 63 | agrees with the drift-only read |

**SE, checked on synthetic returns.**

- **Method:** Gaussian daily returns with the confirm side's measured daily means, volatilities and
  correlations, and each name's real start date. Y is rebuilt on the synthetic prices. The gate is
  independent of returns: a persistent 1/0 chain with keep share 0.7 and mean skip spell 21
  sessions, drawn per asset or shared by date. No real forward return is used.

| | h 63, confirm to 2025-09 (B 88.6) | h 63, time row (B 21.3) | h 21, confirm to 2025-09 (B 86.9) |
|---|---|---|---|
| $c$ implied, SE($IC_u$)·$\sqrt{B}$ | **0.49** | 0.49 | 0.287 |
| True SE of $\Delta IC$, per-asset gate | **0.0139** | 0.0223 | 0.0093 |
| True SE of $\Delta IC$, date-level gate | 0.0187 | **0.0368** | 0.0143 |
| Newey-West SE the test would use, per-asset / date | 0.0112 / 0.0162 | 0.0177 / 0.0305 | 0.0079 / 0.0119 |
| True SE / SE($IC_u$), per-asset / date (rule 5's factor 0.572) | 0.27 / 0.36 | 0.21 / 0.35 | 0.30 / 0.47 |

**What the check shows:**

1. At h 21 the implied $c$ is 0.287, the planted constant. At h 63 in the 1/0 form it is
   **0.49**. Mixing the two is the 1.7-times error F10 warned of.
2. Rule 5's factor $\sqrt{2(1-\sqrt{p})} = 0.572$ is too large in this setting.
   - SE($IC_u$) carries the sampling noise of each asset's realised drift. Most of that noise
     cancels in gated minus ungated.
   - So the formula with $c = 0.49$ gives an SE of 0.030 against a true 0.0139. With $c = 0.28$
     to 0.30 it gives 0.017 to 0.018.
   - The read uses the true SE from the paths. That is lower than the formula, so it raises the
     pass probability.
3. The Newey-West SE runs about 20% below the true SE (0.0112 against 0.0139), as the theme
   expects. The read uses the true SE, the conservative choice.
4. A date-level gate's SE is a third larger on the full window and two thirds larger on the
   time row than a per-asset gate's.

**Bar.**

- Family `ts_momentum` holds the recorded one-sided p of 0.0059, 0.0164 and 0.0604.
- The honest n is 9: 3 recorded, up to 3 G32 P7 looks, and up to 3 candidate screens. The looks and
  screens are padded at p = 1.
- With the ledger's own BH (`fdr_correction`), a new spec passes at BH-adjusted p ≤ 0.067 when its
  one-sided p ≤ 0.0223, so **z = 2.008**. Rank 1 of 9 alone would need z = 2.435.

**Prior lift L (from the literature, halved).**

- No note in the repo gives L for a long-only skip gate. The momentum-crash evidence (Daniel &
  Moskowitz 2016) is about a short leg. Goulding, Harvey & Mazzoleni is not in the repo and is
  unverified.
- Read at its strongest plausible form, the turning-point claim is that skipped long trades
  earn nothing: $L = 1/p - 1 = 0.43$. Halved, that gives **L = 0.21**, just above the 0.195
  break-even.
- The record points no higher. IDEA-040 (stretch) had the wrong sign. IDEA-066's bear gate gave
  about 0.010 from two spells. Under VERDICT-014 the long cells earn mostly drift.

**Pass probability, $\Phi(\Delta IC/SE - z)$, at L = 0.21:**

| Route | $IC_u$ 0.037 | $IC_u$ 0.060 | $IC_u$ 0.126 (drift-only, 1/0, h 63) |
|---|---|---|---|
| Per-asset gate, confirm group to 2025-09-30 (SE 0.0139) | 0.025 | 0.026 | **0.031** |
| Date-level gate, same window (SE 0.0187) | 0.024 | 0.025 | 0.029 |
| Date-level gate, time row 2022 to 2025-09 (SE 0.0368, 3 VIX bursts, 5 events) | 0.023 | 0.024 | 0.025 |

At rank-1 z (2.435) every cell is 0.008 to 0.011.

**What 0.20 would take:** $\Delta IC = (z - 0.84)\,SE$.

| Route | $IC_u$ | L needed | Skipped cells may earn at most | Un-halved literature L |
|---|---|---|---|---|
| Per-asset | 0.126 | 0.35 | 0.19 × the average long cell | 0.70 (skipped cells lose 0.63 × average) |
| Per-asset | 0.060 / 0.037 | 0.52 / 0.72 | −0.22 / −0.67 × average | 1.04 / 1.43 |
| Time row, date-level | 0.080 | 0.84 | −0.96 × average | 1.68 |

## Conclusion: stop condition 1

The triage power read for the confirm side is **0.03** at the halved prior lift, on the
best-bracketed $IC_u$. It is 0.02 to 0.03 on every route and every $IC_u$ in the bracket, below
0.20. By stop condition 1 the queue stops here: no card, no G33 build, no scan run, and no
re-split to raise the read.

What would change the read, for the lead:

- **Per-asset route.** At the drift-only $IC_u$ it reaches 0.20 if the halved prior lift is about
  0.35. Before halving, the literature would have to show that the skipped long trades lose about
  0.6 times what an average long trade gains. A verified paper note giving that number for
  long-only trend at turning points (for example Goulding, Harvey & Mazzoleni) would be the
  evidence to re-open on.
- **Date-level route.** The time row has 3 VIX bursts and 5 dated events. It needs skipped cells
  to lose about as much as an average long cell gains, so it stays closed on any prior.
- **Lifting the cap.** Futures shorts (blocked on FUT-KI-5 and a live source) would turn a skip
  into a short. That changes the break-even, because a short earns on the turn instead of only
  giving up drift.
