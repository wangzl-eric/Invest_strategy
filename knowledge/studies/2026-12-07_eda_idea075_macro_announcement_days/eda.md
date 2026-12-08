# EDA — IDEA-075 macro-announcement days across the core ETFs

*2026-12-07 · researcher afml-etf-meta, plan goal G67 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) (committed 91d13a6 before any data run) · checks: [checks.py](checks.py) (committed 11d3674 before the looks) · looks: [run_looks.py](run_looks.py), [p7_looks.json](p7_looks.json) · panels: [run_panels.py](run_panels.py), [data/panels.json](data/panels.json) · notebook: [eda.ipynb](eda.ipynb)*

## 1. Economic logic

A scheduled FOMC decision, CPI release or payroll report resolves a block of macro uncertainty in
one session, at a time everyone knows. Investors who will not carry that jump cut exposure or buy
protection before it; whoever holds the asset through the session bears it and is paid. It is a
**risk premium** for carrying scheduled macro-news risk, and it lasts because the risk is real and
the dates are public: there is nothing to arbitrage, only a risk to bear.

What the data added. The premium is there in the training years and has not gone after 2015:
announcement sessions return 0.07 of a daily standard deviation more than other sessions within the
same ETF (P7-1, $t$ 2.36), FOMC sessions 0.18 (P7-2, $t$ 2.86), and 2015–2021 alone 0.09 (P7-3, $t$
1.87). The resolution of uncertainty shows directly: VIX falls over every kind of announcement
session (−2.2% on FOMC days, $t$ −3.6; −1.2% CPI; −1.7% payrolls) and does not rise measurably the
session before. But the risk itself is less special than the theory needs: in vol-scaled terms an
equity ETF's announcement session is only 1.04 times as volatile as its other sessions (band 0.98 to
1.09); the jump shows clearly only in rates ETFs (1.2 to 1.4 times), and the ETFs move together only a
little more on announcement days (first component 0.596 against 0.577, below the plan's 0.03 line).
So the return is paid on days that are not much riskier for equities, which reads more like the
uncertainty-resolution account (Hu, Pan, Wang & Zhu 2022) than like a premium for a larger jump.

## 2. Implications: results

<!-- eda-checks:start -->
(filled by `python -m knowledge.shared.eda run <folder>`)
<!-- eda-checks:end -->

In one line each (DX85 intuition, real numbers):
- `announcement_risk_is_large` holds on its line, weakly for equity: a payroll morning makes a rates
  ETF's day 1.42 times as volatile as an ordinary day, an equity ETF's only 1.04 times (band 0.95 to
  1.15), so for most of the pool the "jump" is barely visible in daily closes.
- `news_is_systematic` undecided: on announcement sessions the first component explains 59.6% of the
  variance of 50 ETFs against 57.7% on other sessions (+0.02, band −0.011 to +0.05); the effective
  number of independent ETFs drops from 2.9 to 2.7. Same direction as the chain, smaller than the line.
- `vix_builds_and_resolves` holds: on an FOMC session VIX falls 2.2% on average ($t$ −3.6), against
  +0.2% ($t$ 0.4) over the session before; CPI −1.2% ($t$ −2.9), payrolls −1.7% ($t$ −4.1).
- `score_shape_and_costs` holds: the score is 1 on 12.4% of sessions, 31 round trips a year; at the
  prior (0.04 sd) the break-even cost is 2.4 bp a side for the median equity ETF and 0.45 bp for the
  median rates ETF, so only equity and commodity ETFs clear 1 bp a side (77 of 77 and 10 of 10;
  rates 2 of 9, credit 2 of 8).
- `power_at_prior` undecided: with the real score and real dates reshuffled, a planted 0.04 sd effect
  is detected in 33% of 200 draws (median $t$ 1.29); the null rejects 6.5%. The observed effect, 0.07
  sd, is about 1.7 times the prior.

## 3. Standard panels

- **P1 signal and input audit:** the calendar has no duplicate dates; 205 scheduled FOMC decisions
  (6 to 8 a year), 309 CPI and 309 payroll releases (9 to 12 a year in the partial first and last
  years, 12 otherwise) to 2025-09-30; 16 unscheduled FOMC actions are left out. Every FOMC decision
  is stamped 14:00 ET and every CPI and payroll release 08:30 ET, so all fall inside the session's
  close-to-close return. 8 releases (2 CPI, 6 payrolls) fell on a day the panel lacks and moved to
  the next session (shutdown-delayed and holiday releases). The 104 ETFs' returns have no interior
  gaps and no duplicate columns; zero-return days are under 100 for most ETFs and up to about 700 for
  the floating-rate, loan and short-Treasury ETFs, whose prices rarely move, and no ETF has an
  unchanged run longer than 8 sessions (none stale). The score is 1 on 12.4% of sessions; its autocorrelation is −0.11 at one session (one
  announcement session rarely follows another: 24 back-to-back pairs); 45% of announcement sessions
  are Fridays (payrolls) and 30% Wednesdays (FOMC).
- **P4 events, regimes and change over time:** the calendar is independent of the regimes, as it
  should be: the share of announcement sessions inside each regime equals the regime's share of all
  sessions to within 0.01 (`high_vol` 0.20, `zero_rates` 0.35, `equity_bear` 0.09, `qe_expanding`
  0.35, `hiking_cycle` 0.13). Each of the owner's 20 anchor events has 0 to 3 announcement sessions
  within a week. The equity sd ratio (announcement over other sessions) moves between 0.76 (2020) and
  1.15 (2012) in the training years, and is 1.15 to 1.36 in 2022–2025: equity announcement days became
  riskier after 2021, when inflation releases started to matter.
- **P8 redundancy:** the announcement score is not a relabelled calendar effect: $R^2$ 0.16 on the
  month-end, option-expiry, Monday, Friday and IDEA-074 auction-window flags together (0.05 for the
  FOMC score). Overlaps that a spec must handle: 16.7% of announcement sessions fall in the month-end
  window (base rate 23.9%), but 34.6% of FOMC sessions do (the late-month FOMC meetings); 35% of
  announcement sessions fall in TLT's and 33% in IEF's pre-auction window (base rates 18% and 17%),
  because 10- and 30-year auctions often sit in CPI week. IDEA-074 reads lower returns in those
  windows and this card higher returns on announcement days, so in the Treasury ETFs the two cards
  partly offset and must be read jointly. FOMC never coincides with payrolls; 16 FOMC sessions share
  the day with CPI.

## 4. Failure conditions

- *Published and faded since 2015* · proxy `post_2021`: inside the training period the 2015–2021
  read (P7-3) is 0.09 sd, $t$ 1.87, one-sided $p$ 0.031 (BH 0.051), the same size as the full-sample
  0.07: no fade in 2015–2021 in this pool. The `post_2021` proxy itself lies in the holdout.
- *High volatility swamps the premium* · proxy `high_vol`: announcement sessions inside `high_vol`
  are 1.97 times as volatile for equity ETFs (276 against 140 bp), 2.65 for credit, so the prior
  effect falls from 3.6% to 1.8% of one session's sd for equity; 20.6% of announcement sessions sit
  in the state.
- *Less FOMC news at the zero bound* · proxy `zero_rates`: the median 2-year yield move on FOMC
  sessions is 2 bp against 2 bp on quiet sessions inside `zero_rates` (ratio 1.0) and 5 bp against 3
  bp outside (ratio 1.67, band 1.33 to 1.67): FOMC days carry no extra short-rate news at the zero
  bound. 35% of announcement sessions sit in the state.
- *Bear markets resolve against the holder* · proxy `equity_bear`: 9.9% of announcement sessions to
  2021 fall in it (9.7% of all sessions), just under the plan's 10% line; a small part of P7-1.
- *Equity-only premium* · not measurable by a proxy: the risk is largest in rates ETFs (1.2 to 1.4
  times) and smallest in equity and commodity ETFs (about 1.0), while equity ETFs carry 76.5% of the
  announcement-day × ETF pairs; so P7-1 is mostly an equity read, and the looks cannot say which
  class earns it (none was split by class, to keep to three looks).

## 5. Spec choices

Scope time series, read within each ETF (fixed effects), horizon one session, daily rebalance, the
score as carded (1 on the session before an announcement session). For a spec, four questions the
EDA leaves to the lead:
1. **Universe.** 60 of the 104 carry the 30-day hold (DX38; counts only, totals only), so a
   one-session book can hold 44, 30 of them among the 87 equity and commodity ETFs. Costs leave
   equity and commodity (break-even 1.3 to 5.5 bp a side); rates and credit mostly below 1 bp. A
   spec on the 30 free equity and commodity ETFs is the tradable form.
2. **Kinds.** FOMC sessions carry 2.6 times the all-announcement effect (0.18 against 0.07 sd); a
   spec on FOMC alone has 8 sessions a year (175 in training).
3. **Month-end.** 35% of FOMC sessions sit in the turn-of-month window; a spec should read the score
   with the month-end flag as a control, so the turn-of-month effect cannot pass for it.
4. **Machinery.** The screen's monthly machinery may not take a one-session score (IDEA-074 has the
   same question).

## 6. Prior and power

The card's prior was 0.04 sd per announcement session (IC 0.013), from Savor & Wilson's 10 bp a day
halved for decay. The looks read 0.07 sd (IC 0.022) for all announcements and 0.18 sd for FOMC: the
halving was too deep for FOMC days and about right for CPI and payrolls together. The reshuffle
check detects the prior in 33% of draws (the `lead power` table said 0.374 at 11 trials), so the
three looks had about a one-in-three chance at the prior and better at what they found. One-sign
check: the score is read within each ETF, so an ETF's drift cannot pass for the effect; a long-only
book that holds only on announcement days is long the market 12% of the time and must beat the same
exposure on random days. A spec's honest `n_trials` is 11: the 4 recorded `flow_positioning` screens,
IDEA-074's 3 looks, these 3 looks and the spec.

## 7. Predictive looks

Predictive looks: 3

All three read the training period only, to 2021-12-31 (DX52), through `run_look`, in family
`flow_positioning`, evidence `novel`, horizon 1 session, time series pooled within the 104 core ETFs
(Driscoll–Kraay $t$). The slope is in units of the vol-scaled return (daily sd about 0.005, the 8%
annual target), so 0.000347 is 3.5 bp at the target, 0.07 of a daily sd.

| look | question | sample | slope | Driscoll-Kraay $t$ | one-sided p | BH p | mean IC | ETF-days / dates | ledger row |
|---|---|---|---|---|---|---|---|---|---|
| P7-1 | announcement score → next-session vol-scaled return, within ETF | 2000-01 to 2021-12 | 0.000347 | 2.36 | 0.0092 | 0.018 | 0.022 | 428,625 / 5,536 | 35 |
| P7-2 | FOMC sessions against no-announcement sessions | 2000-01 to 2021-12 | 0.000896 | 2.86 | 0.0021 | 0.0063 | 0.025 | 389,092 / 5,023 | 36 |
| P7-3 | P7-1 in 2015-01-02 to 2021-12-31 | 2015-01 to 2021-12 | 0.000450 | 1.87 | 0.031 | 0.051 | 0.029 | 182,327 / 1,762 | 37 |

*Post hoc notes (after the first data run, 2026-12-07; none changes a look's input).* (1) The first
run of `announcement_risk_is_large` and `risk_by_class` stopped on a pandas indexing error in the
date bootstrap (positions used as labels); fixed before any number of those two rows was read, and
both re-run. (2) `fomc_news_at_zlb` reads medians of 2-year yield moves, and FRED quotes the yield to
1 bp, so inside `zero_rates` both medians are 2 bp and the ratio is exactly 1.0; the plan's median is
kept, read as "no extra news". (3) By the plan's rule the verdict is **inconclusive at this power**,
not supported: `news_is_systematic` reached +0.02 of its +0.03 line (undecided, not refuted), though
the trace and every return read hold. (4) The VIX figure (`eda_assets/vix_around_announcements.png`)
shows the build-up before FOMC decisions two sessions out, about +1.6% from session −3 to −2, outside
the plan's one-session pre window, which is why `pre_t` is near zero; read as description only.

## 8. Conclusion

Recommendation: spec
Reason: The trace holds (VIX falls over every kind of announcement session, FOMC $t$ −3.6) and all three training-period looks are positive and significant (P7-1 $t$ 2.36, P7-2 FOMC $t$ 2.86, P7-3 2015–2021 $t$ 1.87), while the pressure link only reached two thirds of its line (first-component share +0.02 against +0.03) and equity announcement days are barely riskier than other days, so by the plan's rule the chain is inconclusive but the premium itself is there; one pre-registered spec on the 30 hold-free equity and commodity ETFs, with the month-end flag as a control and FOMC sessions as its own variant, is the test that settles it.
Concluded: 2026-12-07
Lead decision: spec (lead, 2026-12-07)
Lead decision after the spec's power read (G83): close (lead, 2026-12-08). The cost-aware pass probability is 0.00 at the prior under screen rule sets 2 and 3 (0 of 200 paths; at most 0.025 at any premium tried), so the spec stays unrun.

The researcher writes the first three lines: exactly one recommendation (a spec as carded; the
card kept as a conditioner of a book; a narrower scope or universe; or close the card), one or
two sentences of reason, and the date. The research lead writes the decision at the next shift
(owner decision DX54), as `Lead decision: <one of the four> (lead, YYYY-MM-DD)`; a `close` or
`conditioner` decision goes in the daily digest, and the owner can overrule it.
