# Sandbox plan — G170: the unscaled hedged credit pair (V0) inside the book, and an honest prior (IDEA-100)

*Written 2026-12-19 by the researcher session of G162/G169/G170 (lead goal G170), **before any run of this sandbox**.
Committed and pushed before the first data read; anything added later goes into the results marked post hoc.*

## 0. What is already known (disclosed)

- G162 (PR #341): module HC (M-116) swapped into the book R1 (M-070) in place of DURATION: Sharpe 0.56 → 0.67, max
  drawdown −5.8% → −4.4%, 2010-2021. Gain 0.11 against the ladder's promotion line of 0.31 (2 SE of a Sharpe
  difference, $\rho$ 0.86, 12 years).
- G169 (PR #345): as a stand-alone module on 2008-05..2021-12 the unscaled pair V0 (M-122) has Sharpe 0.547, NW t 2.31;
  the leverage-capped V3 (M-124) 0.437. Both numbers were formed on these data (the hypothesis came from G162's post-hoc
  neighbourhood), so the train Sharpe is not a prior.
- The lead (box on 411d0f18) did not approve a counted V0 run. It asked for: the book view, the standard spec path,
  and a prior from documented evidence with power over the real holdout length.

## 1. Data and rules

- Same as G162 and G169: yfinance daily total returns (`yfinance/bars/etf_us/1d`), cash FRED DTB3 point in time,
  one vendor per series (DX146). The book uses G141's bench (`signals.setup()`), its prices and its cash.
- **Nothing after 2021-12-31 is read for any return, signal or statistic** (DX136). For the power calculation only the
  holdout's length is read: the lake's last session date for LQD, HYG and IEF and the count of sessions from
  2022-01-03 (read 2026-12-19 before this plan was written: last session 2026-11-27, 1,231 sessions, 4.89 years; no
  price or return was read).
- Every run appends one line to `sandbox_log.jsonl` (time, what changed, data to 2021-12-31, `trial: false`).

## 2. Step 1, the book view (fixed now)

Exactly G162's swap (`../2026-12-16_eda_credit-spread-hedged/swap.py`), with the module as the only change:

| arm | DURATION slot | lineage |
|---|---|---|
| A | as recorded (R1) | M-070 |
| B-HC | module HC (re-run; must equal G162's arm B to 1e-8) | M-117 |
| B-V0 | module V0: $w_{LQD}=w_{HYG}=\tfrac12$, IEF short $-\sum_f w_f h_{f,m}$ | new id |
| B-V3 | module V3: risk-weighted, 10% target, long notional $\le 1$ | new id |

- V0 and V3 come from G169's `Pair.run` on the bench's own prices and cash; their month-end holdings replace HC's
  `legs` and their daily return replaces HC's stream in the yearly inverse-volatility fit. Everything else (10% level,
  1.5x gross cap, trend gate on the long legs with the IEF hedge scaled with its leg, STRESS closing the pair to cash,
  drawdown tiers, costs) is G144's R1 code path, unchanged.
- **Check first:** arm A must reproduce G144's saved R1 to 1e-8 a day, and B-HC G162's saved arm B; otherwise stop and
  read nothing.
- Window 2010-01-01..2021-12-31 (G144's test window), and 2008-2009 shown apart (G144's early window).
- Reported for each arm: Sharpe, max drawdown, Calmar, and the return in the crash legs 2011 (2011-07-22..10-03),
  2015-16 (2015-08-17..2016-02-11) and 2020 (2020-02-19..03-23), plus 2008 and 2018 Q4 for completeness. Each B arm's
  gain against A, the daily correlation $\rho$ of A and B, and the ladder's line $2\sqrt{2(1-\rho)/12}$.

## 3. Step 3, the prior (fixed now)

- **Source:** Asvanunt and Richardson (2017), "The Credit Risk Premium", *Journal of Fixed Income*, Winter 2017,
  Exhibit 3 (credit excess return over duration-matched Treasuries). The investable-index period 1988-08..2014-12
  (Barclays indices, key-rate-duration-matched Treasuries) is the reference, because V0 holds the two investable funds;
  the 1936-2014 investment-grade Sharpe from Ibbotson's long-bond data is the optimistic bound. Their IG and HY Sharpe
  ratios are combined at V0's ½/½ notional with their implied volatilities, for a correlation of 0.6 to 0.8 between the
  two (stated; the paper gives none).
- Net of the funds' costs: the ETF returns are net of expense ratios while the index returns are not, so the prior is
  also shown less V0's average expense drag (LQD 0.14%, HYG 0.49% a year, half each, on its volatility).
- Shown beside it, not used: the train Sharpe 0.55 (formed on these data) and the LQD-only stretch 2003-08..2008-04
  (V0 Sharpe −0.07).
- **Power** over the holdout $T=1231/252=4.89$ years: $P=\Phi(S\sqrt{T}-2)$ for the module's t; for the book,
  $P=\Phi(g/SE-2)$ with $SE=\sqrt{2(1-\rho)/T}$, $g$ = the documented prior scaled to the book (stated how).
- **Rule (the lead's):** if the central prior gives $P\ge 10\%$, stop and report; nothing counted runs here. Otherwise
  recommend closing the card: "premium real, too small for the holdout".

## 4. Step 2, the spec path

Write down which standard spec type fits V0 (a constant-weight module with no score; a module swapped into a book),
with `gate_rules: 3` and costs, and what each one would need. The custom "NW t ≥ 2 gross" criterion of G169 is dropped:
gates are the owner's. No spec is run here.

## 5. Output

`results/book_daily.csv.gz`, `results/book.json`, `results/prior.json` (the prior and power, with its source; a
`lead prior` file needs a spec, so it is written there only if a spec is written), `results.md`, a page in Chinese
(`2026-12-19_IDEA-100_久期对冲信用利差_回测.html`) with `book_chart`, a 符号说明 table for every formula and a time label on every number, lineage ids for
the new curves, the card and the tracker.
