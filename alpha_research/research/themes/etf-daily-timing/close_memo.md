# Close memo — theme etf-daily-timing (daily ML timing per core ETF)

<!-- 2026-12-03: written by researcher ml-signal-demo, plan G40 (RF-TEAM). The theme met its stop condition 2 after G39 (wangzl-eric/Invest_strategy#195, merged as a0a90e7); the reviewer cleared the stop (theme_stop-7, advice F1-F7; F1-F4 and F7 are carried here). -->

Outcome: **closed**. One card (IDEA-071), one EDA, no spec, no screen and no recorded trial. The EDA stopped
on its synthetic power check before the first P7 look
(history: a made-up check is no evidence; see the correction below), so at the close all three P7 looks were unspent.

**Correction, 2026-12-23.** One look was read after the close (P7-3, training data to 2021-12-31, $t$ −2.28, against the
idea). Synthetic runs no longer count as evidence (DX155, DX156), so the power numbers below are history. The close rests on
real data: that look, and the timed book earning 4.2% a year against 7.3% for the same ETFs held at its average weights
(2012 to 2021, after IBKR Tiered commissions; alpha $t$ −1.13, so the shortfall itself is not significant).

G40 added two synthetic runs (`g40_synthetic.py`): one to find the cause of the
off-centre null, one to set the re-open bar. Neither reads a real forward return or any data after
2025-09-30.

## Question and thesis

Can each of the 104 core ETFs be timed on its own, daily, long or cash, with one ML model of fast and
slow trend for the direction and a second ML model of volatility for the size, so that the timed book
beats holding the ETF all the time at the same average exposure? The owner set the direction (DX61,
2026-12-03). The test was the EDA's pooled within-ETF look (P7-1, Driscoll–Kraay $t$ above the null
critical value $c_1$ 1.99) together with spanning alpha against B1, the same ETF held at the book's
average weight ($t \ge 1.645$).

Thesis (from the card): **both** a mispricing and a risk premium. Investors react slowly to news, so a
trend stays in prices for weeks. Volatility-targeting, risk-parity and drawdown-limited books must sell
after volatility rises and buy back after it falls, whatever the price. The timer earns the slow trend
and is paid for providing liquidity to those forced sellers. It fails when:

1. a V-shaped turn comes while the trend still says down (proxy `bear_rebound`);
2. a volatility spike reverses at once, so the sizing model sells the low (proxy `vol_spike`);
3. markets chop without a trend and the fast rule flips for nothing (no proxy; measured as flips);
4. trend and vol targeting are crowded and the effect has weakened (proxy `post_2021`);
5. daily turnover and the 30-day hold on 60 of the names eat the edge (a cost; measured on the path).

## Cards

- **[IDEA-071](../../../../knowledge/reports/IDEAS.md#idea-071)** · daily trend direction with vol
  sizing per ETF · status **graveyard** (G40). EDA
  `knowledge/studies/2026-12-03_eda_etf_daily_timing/` (G39, PR #195): recommendation close; lead
  decision close (2026-12-03). Verdict: [VERDICT-019](../../../../knowledge/brain/VERDICTS.md#verdict-019).
- **Which IDEA-071.** The number was reserved and released three times before this card: by G21/G22
  (theme etf-theme-xs), G25/G26 (theme etf-macro-vol-ts) and G31/G32/G35 (theme trend-meta-ts, the
  skip-gate feature of VERDICT-017). None of those became a card. This card is the first written under
  the number.
- I set the status to `graveyard`, not `unvalidated`, so the card leaves the alpha queue. The earlier
  closed card IDEA-065 kept `unvalidated`; the lead may prefer that form.

Related records read, none re-tested: IDEA-037 (monthly trend rules, positive IC, lost to equal weight;
the edge was drift), IDEA-047 (VIX/VIX3M gate, FAIL, kept as a conditioner), IDEA-048 (fast and slow vol
memory, FAIL), G38 (`knowledge/studies/2026-12-03_ml_signal_demo/`, monthly ML demo), VERDICT-014,
VERDICT-017.

## What the data said

At the close, nothing about real returns: no score had been paired with a real forward return (the look read later is in the
correction at the top). What was measured is that
the input links hold, and whether the pipeline can tell a real edge from noise.

**Inputs** (eda.md section 4, `data/panels.json`, `eda_results.json`; to 2025-09-30). Fast and slow
trend agree on 62.1% of days. Vol persistence is 0.604. VIX bursts above 30 last a median 2 sessions.
The slow trend flips 5.7 times a year. The drift bar is 0.563: the median ETF beats cash in 56.3% of
10-session windows, and every cash day gives that up.

**Power through the exact pipeline** (eda.md section 6, `data/power_runs.csv`). Features, yearly
retraining, both LightGBM models, the 30-day hold and 5 bp, on 20 synthetic worlds per planted strength.
The pass rule fired **0/20 at IC 0, 0.005, 0.01 and 0.02** (0/80; one-sided 95% upper bound about 0.14,
below the 0.20 stop line). The ML book turns over about 18 times a year, about 0.9% a year at 5 bp.

**The null is off-centre on both legs (review F1).** With no edge at all (strength 0):

| | Mean at strength 0 | Expected under a centred null |
|---|---|---|
| Oracle gross alpha against B1 (long when the planted trend z > 0, with the hold) | −0.89% a year (mean $t$ −0.67) | 0 |
| ML book spanning alpha $t$ | −0.99 | 0 |
| P7-1 $t$ | 0.75; 4 of 20 worlds above $c_1$ | 0.03; 5% above $c_1$ (AR(1) null, `null_t.csv`) |

Read against the strength-0 worlds instead of zero, the planted edge adds about **+0.86% a year gross
to the oracle at IC 0.01** and **+1.18% at 0.02**. The oracle's costs are only about 0.22% a year
(turnover about 4.3). So **"costs eat the edge" holds for the ML book only** (turnover about 18), not for
the oracle: the oracle fails on noise. The stop holds against a null-centred bar too (95th percentile of
the strength-0 worlds): the ML book's P7-1 share is 0.05 at every strength and its alpha share
0.05 / 0.05 / 0.00.

**Where the alpha bias comes from** (G40, `g40_synthetic.py bias`, `g40_output/bias_oracle.csv`; 20
worlds, oracle, no hold, gross). B1 uses the book's in-sample average weight, and a trend weight
correlates with past returns. Built three ways:

| B1 weight | Oracle alpha, strength 0 | Oracle alpha, IC 0.01 |
|---|---|---|
| in-sample average (the pipeline's B1) | −0.92% a year ($t$ −0.68) | +0.02% |
| past-only expanding average | −0.49% ($t$ −0.41) | +0.35% |
| 2008–2011 average, before the test window | −0.43% ($t$ −0.35) | +0.43% |

So the in-sample weight accounts for about half of the bias (paired over the same worlds, the past-only
weight moves the strength-0 alpha by +0.43 points a year, $t$ 11.8). **The other half is unverified**, and so
is the P7-1 side (the AR(1) null does not reproduce the small-sample bias of a fitted direction score).

**The re-open run** (G40, `g40_synthetic.py reopen`, `g40_output/reopen_runs.csv`,
`reopen_summary.json`). The exact pipeline at planted IC 0.04, 0.06 and 0.09 beyond
drift, 20 worlds each ($\kappa$ interpolated on the pilot grid). The null-centred bars are the 95th
percentiles of the 20 strength-0 worlds in `power_runs.csv`: P7-1 $t$ above 2.48 and alpha $t$ above
0.88.

| Planted IC | 0.04 | 0.06 | 0.09 |
|---|---|---|---|
| Pass share, null-centred bar | 0.00 | 0.10 | 0.60 |
| Pass share, recorded rule | 0.00 | 0.05 | 0.30 |
| P7-1 $t$ mean | 0.99 | 1.55 | 2.79 |
| ML book alpha $t$ mean | −0.66 | −0.17 | 1.27 |
| ML book alpha, % a year | −0.53 | −0.06 | +1.43 |
| Turnover a year | 17.7 | 15.7 | 14.9 |

Caveats: each point has 20 worlds, and the null-centred bars rest on 20 more (the 95th percentile is
close to the top world). The planted strengths are differences from the $\kappa = 0$ world and are
reliable as differences; the calibration's absolute IC level is not (5 pilot seeds).

**Corrections recorded in eda.md** (dated 2026-12-03, end of section 6; the recorded numbers stay):
turnover "12–17" in section 4 is 18; the oracle is read against the strength-0 worlds; the
`failure_costs` row's "holds" over-states the cost part.

**Plan edit after the first data run (review F2, PP-081).** The `failure_costs` row went into
`eda_plan.md` at 13:30 (ef8e90f), after the first data commit (8fa9f79, 12:54). Before it the plan had 4
failure rows against 5 failure conditions in the thesis. The EDA passes the gate's failure-coverage item
only through that row. It is labelled post-hoc and reads only flip counts and synthetic worlds; no
decision rests on it.

**CPER not masked (review F3, PP-082).** The copper ETF's bad prints (2014-12-04/05, ETF-KI-2;
2015-02-02/03, ETF-KI-1) were not masked: `load_etf_panel` applies no known-issue mask. P1 shows them as
−33.2% and +49.9%. No number behind the stop depends on them (synthetic power check, no P7 look at the close, CPER is 1
of 104 in the medians). Both round trips must be masked before any real look on the ETF panel.

**Costs: a deviation from the plan.** Plan section 9 (`eda_plan.md`, Costs) named the factory default
`ibkr_tiered` (`alpha_research/backtests/costs/ibkr.py`) at the design capital. `pipeline.py` (line 21,
`COST_BP`) charged a flat 5 bp per unit of weight traded instead. The owner's cost line (2026-12-03,
14:16, via the lead) is USD 0.005 a share. From price levels at 2025-09-30 (no returns; the lead's
numbers): at the median price of the 104 ($76), $0.005 a share is 0.66 bp of trade value (10th–90th
percentile 0.24–1.86 bp). At the $100k design capital each equal slot is $962, so per-order minimums
dominate small daily size changes: a 20%-of-slot order costs about 52 bp on IBKR Fixed ($1 minimum) or
about 18 bp on Tiered ($0.35 minimum plus fees); a full slot costs 10.4 bp Fixed or 3.9 bp Tiered.
Priced per order in G40 (`g40_synthetic.py costs`, `g40_output/costs_ibkr.csv`): the ML book's daily
orders in the same 5 synthetic worlds as `power_runs.csv` at IC 0.01 (seeds 100000–100004), each ETF at
its close on 2025-09-30, held fixed (price levels only, no return read). The flat-5 bp column reproduces
the recorded alpha (mean $t$ −0.72 here against −0.72 in `power_runs.csv` for the same seeds). The book
places about 40 orders a day, with a median order of $35 at $100k ($17 at $50k), because the sizing model
moves every weight a little each day.

| Cost model | Effective bp per unit traded | Cost, % of NAV a year | ML book alpha $t$ (mean) |
|---|---|---|---|
| flat 5 bp (`pipeline.py`) | 5.0 | 0.91 | −0.72 |
| `ibkr_tiered`, $100k (factory default) | 14.7 (10.1–20.2) | 2.58 | −2.75 |
| `ibkr_fixed`, $100k | 26.1 (19.1–33.6) | 4.60 | −5.20 |
| `ibkr_tiered`, $50k first live | 22.2 (15.7–29.3) | 3.89 | −4.34 |
| `ibkr_fixed`, $50k | 37.3 (30.3–44.5) | 6.63 | −7.70 |

Ranges are over the 5 worlds; turnover is about 18 a year in each. So the flat 5 bp understated the ML
book's cost about threefold at the design capital: per-order minimums on many small orders, not the
$0.005 a share, set the cost. A no-trade band on small size changes was not part of the plan and was not
tested.
**The stop does not depend on costs.** P7-1, the direction model's pooled look, is cost-free, and it
alone fails at every strength up to 0.02 (0.05 share against a null-centred bar).

**`lead power` against the pipeline.** 2026-12-03, on PP-059: the card's `lead power` read (theme104,
time series, n_trials 8) gave 0.287 at IC 0.01; the exact pipeline gave 0/20. Logged as PP-083, refining
PP-059. For a multi-stage timing spec, the power that counts is a planted run through its own pipeline.

## What is kept

All on origin/main after this PR:

- the pooled within-ETF look with a Driscoll–Kraay $t$: `knowledge/shared/eda/predictive.py`, tests
  `tests/unit/test_eda_pooled_look.py`;
- the synthetic harness in `knowledge/studies/2026-12-03_eda_etf_daily_timing/`: `pipeline.py`,
  `power.py`, `null.py`, `oracle.py`, `data/null_critical_values.json` (c1 1.99, c2 −1.79, c3 1.78 from
  1,000 AR(1) null panels), `data/power_runs.csv`, `data/oracle_runs.csv`;
- the G40 runs: `g40_synthetic.py`, `g40_output/bias_oracle.csv`, `g40_output/reopen_runs.csv`,
  `g40_output/reopen_summary.json`, `g40_output/costs_ibkr.csv`;
- the input-link numbers: trend agreement 0.621, vol persistence 0.604 (also a side input for vol-target
  cards such as IDEA-048 and IDEA-057, no new card), VIX bursts median 2 sessions, slow-trend flips 5.7 a
  year, drift bar 0.563;
- the lesson on `lead power` against the pipeline: PP-083 (refines PP-059);
- VERDICT-019 in `knowledge/brain/VERDICTS.md`.

Nothing is kept as a conditioner: neither model was ever fitted against real forward returns.

## Next

- **The re-open bar.** A planted IC beyond drift of about **0.07**: the exact pipeline's pass
  rule, read against the null-centred bar, fires in 0.10 of synthetic worlds at 0.06 and 0.60 at 0.09,
  and a straight line between them crosses 0.20 at about 0.066. Under the recorded rule the crossing is
  about 0.08. With 20 worlds a point, the bar is between 0.06 and 0.09, six to nine times the plausible
  0.01 the card wrote.
  A named source must also make that IC plausible for single-ETF daily timing. Before any real look on
  the ETF panel, mask both CPER round trips (PP-082).
- **The lesson for any later timing EDA.** Centre the pass rule on the pipeline's own strength-0 runs, or
  give B1 an out-of-sample weight, before reading power.
- **A weekly or monthly follow-up (review F7).** Same two models at a slower step, so turnover falls by
  an order of magnitude. No card unless the lead asks. It sits in family `ts_momentum`, which holds
  negative records. Its bar:
  1. the not-a-repeat check names IDEA-037, G38, VERDICT-014, VERDICT-017 and this EDA
     (`knowledge/studies/2026-12-03_eda_etf_daily_timing/`);
  2. the recorded rows of the family are counted in its n_trials;
  3. a planted-run power of at least 0.20 at a written plausible IC, through its own pipeline, read
     against a null-centred bar.
  4. costs priced per order with `ibkr_tiered` at the design capital (the owner's $0.005 a share and
     the per-order minimums), not a flat bp charge.
- **G41, outside this close.** The owner asked (2026-12-03, via the lead, DX62) for the real-data curve of
  G39's book as G41: one counted look (P7-3) on data to 2021-12-31, the book in backtrader against B1. It
  is its own item and does not reopen the theme.
- The roster fields for this theme are the lead's file; I did not edit them.
