# EDA plan — IDEA-111 One credit-cycle rule: spread level, run trace, safe rungs

*Written 2026-12-21 (goal G226, researcher session rf-team-g162-credit-hedge). This file is committed **before** any data
is run (DX42, design §3a step 3). Anything added after the first data run goes into `eda.md` marked post hoc, never back
into this plan.*
*Data: lake only. The descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7 predictive look reads
the training period only, to 2021-12-31 (DX52).*
*The citations behind every number in this plan were checked against the papers: `citations.md` in this folder.*

## 0. What this EDA has to separate

The card puts five harvest candidates into one rule and one trial family. Each has its own reading, and each can be
true while the others are false. The EDA reads them as separate links, so that a failure names the part that failed.

| Part | Claim | Data | Can it run now? |
|---|---|---|---|
| A. Spread level | Wide spreads (in their own 10-year history) are followed by higher duration-hedged credit returns, tight spreads by lower | BAA10Y, LQD, HYG, IEF (all signed off) | **yes** |
| B. Run trace | While forced selling is on (weekly bond-fund outflows far below normal, LQD well below NAV), credit keeps falling; once it stops, credit pays | ICI weekly flows, iShares daily NAV | **no**: neither is in the lake; both need a hand download (ici.org and the iShares file refuse scripts, 2026-12-21) |
| C. Safe rungs | At tight spreads, the short and BB rungs pay more per unit of risk than LQD and HYG | VCSH, IGSB, HYBB | **after the owner signs off the six ETFs** (verified in G225, PR #403) |
| Rival: volatility | Sizing credit on its own volatility does as well as sizing on the spread (Harvey and others 2018 found volatility targeting slightly *improved* hedged credit) | LQD, HYG | yes (P8, not a look) |

**Two things fixed now because the papers changed them.** (1) The run exit goes to **bills**, not Treasuries: mutual
funds sold $236bn of Treasuries in 2020Q1 (Ma, Xiao and Zeng). (2) The run trace is read on **LQD** first: in March 2020
LQD traded about 5% below its NAV while the high-yield ETF showed no large discount (Haddad, Moreira and Muir); an
HYG-discount trigger may never fire, and that is reported, not fixed by moving a threshold.

## 1. Economic chain

- **Who:** open-end bond funds that promise daily liquidity on illiquid bonds (outflows react more to bad returns than
  inflows to good: Goldstein, Jiang and Ng 2017); insurers and banks under rating-based capital rules; dealers with a
  limited balance sheet. On the other side, whoever holds credit through the drawdown is paid the premium.
- **Pressure:** after a bad month the funds face redemptions and sell; they sell their most liquid holdings first
  (Treasuries, then the best credits: Ma, Xiao and Zeng); dealers cannot absorb all of it.
- **Trace:** the Baa-Treasury spread widens past what expected default losses justify (over 150 years spreads ran about
  twice later default losses: Giesecke and others, abstract only); credit ETFs trade below their NAV; weekly fund flows
  turn sharply negative.
- **Returns:** duration-hedged credit (LQD, HYG against IEF) earns more in the quarter after wide spreads than after tight
  ones; tight spreads are followed by widening (López-Salido, Stein and Zakrajšek 2017, 1929-2015).
- **Failure conditions (from the card):** a default wave (`equity_bear`); a central-bank backstop that ends the run before
  the selling runs out (`qe_expanding`); Treasuries sold in the same run (`vol_spike`); slow, rate-driven outflows with no
  fire sale, 2022 (`rates_rising`); poor issuance quality at any spread (Greenwood and Hanson 2013; **not measurable**:
  no free issuer-quality series in the lake).

## 2. The state variables and the controls, fixed before any data

- **Hedged credit return.** Monthly total returns from the lake's forward total-return index (`load_etf_panel`), over
  3-month bills (DTB3, `load_cash`). The hedged return is
  $h^{k}_t = r^{k}_t - \beta^{k}_I\, r^{IEF}_t$ for $k \in \{LQD, HYG\}$, with $\beta^k_I$ one OLS slope of the fund's
  monthly excess return on IEF's, fit **to 2021-12 only** and then applied unchanged. LQD from 2002-08 (its first full
  month in the lake; checked in P1), HYG from 2007-05.
- **Spread state.** $p_t$ = the percentile of BAA10Y's month-end value within its own previous 120 month-ends (at least
  60). BAA10Y is the Moody's Baa yield less the 10-year Treasury, daily on FRED from 1986 (the lake's first date is
  checked in P1), read point in time with the lake's one-day publication lag. "Wide" = $p_t \ge 0.8$, "tight" =
  $p_t \le 0.2$. The fifths are the conventional split and are not searched; no other cut is read.
- **Run trace (part B, blocked).** Fixed now for when the data arrive: (i) ICI's weekly estimated flow into taxable bond
  funds as a share of assets, as a z-score against its own previous 156 weeks; "on" when below −2, dated to the **release
  Wednesday**, not the week end (point in time); (ii) LQD's close over its NAV minus 1; "on" when below −2% on a month-end
  or on the last of five consecutive sessions. The trace is "off" again when both are back above their lines for four
  weeks. These lines are the conventional two-sigma and a round number; they are not searched and not moved.
- **Safe rungs (part C).** VCSH and IGSB (short investment grade) against LQD; HYBB (BB only) against HYG. Compared per
  unit of volatility, months in the tightest fifth against all months.
- **Episodes named now** (from public history, not from our data): 2008-09 to 2009-03 (Lehman and after), 2011-08 to
  2011-10 (US downgrade, euro crisis), 2015-12 to 2016-02 (energy and high-yield funds; the Third Avenue fund closed
  2015-12-10), 2020-02-24 to 2020-04-09 (the run for cash; the Fed's corporate facilities announced 2020-03-23 and
  widened 2020-04-09), 2022 (rate-driven outflows).

## 3. Implications

`check` is the function name in `checks.py`; `tier` is `descriptive` or `predictive` (a predictive row is a P7 look, §5).

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `spread_state_audit` | who | The state is defined month by month without look-ahead | BAA10Y month-ends, $p_t$, its first date, gaps, publication lag | defined from 1991 (1986 + 60 months) | a month-end value revised after the fact, or gaps longer than five sessions | descriptive |
| `wide_after_selloffs` | pressure | Wide spreads follow selling, not calm repricing | share of wide months ($p_t \ge 0.8$) within 12 months after a hedged-LQD or hedged-HYG three-month loss of 5% or more, 2002-08 to 2025-09 | most wide months (two-thirds or more) | fewer than half of wide months follow such a loss | descriptive |
| `run_trace_flows` | trace | Fund outflows mark the named runs | ICI z-score below −2 in the episodes of §2 and rarely elsewhere | on in 2008, 2015-12, 2020-03; on in 2022 too (the failure row) | **blocked**: not in the lake | descriptive |
| `run_trace_discount` | trace | LQD's discount marks the same runs; HYG's may not | LQD and HYG close over NAV minus 1 in the episodes | LQD below −2% in 2008 and 2020-03; HYG near zero in 2020 | LQD never below −2% outside 2020 (then part B rests on one episode); **blocked**: no NAV in the lake | descriptive |
| `wide_spreads_pay` | returns | Hedged credit earns more after wide spreads | P7-1, P7-2 (§5) | positive slope of next-quarter hedged return on $p_t$ | slope ≤ 0 for both LQD and HYG | predictive |
| `run_exit_then_reentry` | returns | Waiting while the trace is on avoids the loss and the re-entry catches most of the rebound | P7-3 (§5), and the path of hedged LQD in each episode of §2 | negative hedged return while the trace is on | hedged return while the trace is on ≥ 0, or the re-entry comes after most of the rebound in every episode; **blocked** | predictive |
| `tight_spreads_widen` | returns | Tight spreads are followed by widening | mean 24-month change in BAA10Y after tight months against after all months, 1991 to 2021-12 (a mechanism check on the spread, not a return; it stops at the training end so it cannot touch the holdout) | widening after tight months | narrowing or no change after tight months | descriptive |
| `safe_rungs_at_tight` | returns | At tight spreads the short and BB rungs pay more per unit of risk | VCSH, IGSB vs LQD; HYBB vs HYG; excess return over volatility in tight months vs all months, each fund's first full month to 2025-09 | the ratio higher for the safe rungs in tight months | the safe rungs no better in tight months than in others; **waits for the sign-off** | descriptive |
| `failure_default_wave` | failure:`equity_bear` | Buying when wide loses first in a default wave | hedged LQD and HYG over the next three months, wide months inside and outside `equity_bear` | negative inside (2008-10 to 2009-02), positive outside | no difference (the failure condition is then not a failure) | descriptive |
| `failure_backstop` | failure:`qe_expanding` | A backstop ends the run before the selling runs out, so the trace-based re-entry is late | in 2020, the hedged-LQD return from 2020-03-23 to the first month-end with the trace off, against the whole rebound to 2020-12 | most of the rebound before the trace turns off | the trace turns off before 2020-03-23; **blocked** | descriptive |
| `failure_treasuries_sold` | failure:`vol_spike` | Treasuries fall with credit in a run, so the exit goes to bills | IEF's return over bills on `vol_spike` days, 2002-08 to 2025-09, and in 2020-03-09 to 2020-03-18 | IEF negative in a part of the spikes, including 2020-03 | IEF positive on spikes as reliably as on other days (then Treasuries are a fine exit) | descriptive |
| `failure_slow_outflows` | failure:`rates_rising` | In 2022 the trace fires with no fire sale and the step-out costs carry | trace state and hedged credit in 2022; `rates_rising` months | trace on, hedged credit flat or positive | — (a description of the cost); **blocked** | descriptive |
| `failure_issuer_quality` | failure: not measurable | Frothy issuance lowers returns at any spread | — | — | not measurable: no free series of issuer quality or the high-yield share of issuance in the lake | descriptive |

## 4. Standard panels

- **P1 signal and input audit** — required: BAA10Y first date, gaps, publication lag; LQD's and HYG's first full months;
  $\beta^k_I$ with its NW t; the share of months in each fifth.
- **P4 events, regimes and change over time** — required: $p_t$ and hedged LQD and HYG through the episodes of §2; the
  card's four regime proxies; the hedged return by fifth before and after 2012 (two halves of the training period).
- **P8 redundancy** — required: correlation of $p_t$ with IDEA-094's VIX-curve alarm, with IDEA-090's ratio of 63-session
  volatility to its own running maximum for LQD and HYG, with 63-session volatility itself (the rival of §0), and with
  the base book's credit weight. A correlation above 0.7 with any of them is reported as "the same state".
- **P2 linear relation (beta ± NW SE)** — used: $\beta^k_I$ (§2) and the hedged return's beta to SPY by fifth.
- **P3 tails** — used: the worst 5% of hedged-credit months by fifth, the place the rule is meant to act.
- **P5 multi-asset rotation** — not used: one sleeve against bills and Treasuries, not a cross-section.
- **P6 futures curve** — not used: no futures.

## 5. P7 predictive looks (counted; family `credit`; training period only)

Each look is one signal-ledger row in family `credit` (the same family as IDEA-100 and IDEA-110: the same economics, the
credit premium). Horizon 63 sessions, month-end clock, so the overlapping windows are handled by the NW standard error.

- P7-1: does $p_t$ (BAA10Y's 10-year percentile) predict hedged LQD over the next quarter, 2002-08 to 2021-11, horizon 63 sessions, time_series
- P7-2: does $p_t$ predict hedged HYG over the next quarter, 2007-05 to 2021-11, horizon 63 sessions, time_series
- P7-3: does the run-trace state (§2, on = 1) predict hedged LQD over the next month, horizon 21 sessions, time_series — **runs only after the ICI flows and the LQD NAV are ingested, verified and signed off; if they are not by the EDA's run, this look is not run and is not counted**

The spread looks run on 20 and 15 years of month-ends with three or four wide episodes each; a positive slope is "consistent
with" the card, not proof, and that is written before the run.

## 6. Data windows (declared in `study.yaml`)

| Input | Frequency | Read from | Read to | Status | Live / frozen |
|---|---|---|---|---|---|
| `fred/macro/global/native`: BAA10Y | daily | 1986-01-01 | 2025-09-30 (descriptive), 2021-12-31 (looks) | signed off | live on FRED |
| `fred/macro/global/native`: DTB3 (cash), DGS10, VIXCLS, WALCL (regime proxies) | daily / weekly | 2001-01-01 | same | signed off | live on FRED |
| `yfinance/bars/etf_us/1d`: LQD, HYG, IEF, SPY | daily | 2002-07-01 | same | signed off | live on yfinance |
| `yfinance/bars/etf_us/1d`: VCSH, IGSB, HYBB | daily | each fund's first session | 2025-09-30 | unverified: ingested and verified in G225, waits for the owner's sign-off | live on yfinance |
| ICI weekly estimated mutual-fund flows | weekly | 2009 (start not confirmed) | 2021-12-31 | **not in the lake**: hand download on the owner's yes, then an ingest and a verifier | live (released each Wednesday) |
| iShares LQD and HYG daily NAV | daily | 2002 / 2007 | 2021-12-31 | **not in the lake**: hand download on the owner's yes, then an ingest and a verifier | live |

One vendor per series end to end (DX146): every fund from yfinance alone; NAV only from the issuer.

**Reservations.** RES-001 (G127) holds 1970-1992 for US stocks, the Treasury yields (DGS10 among them) and commodity
futures. DGS10 is read here only from 2001. BAA10Y is read from 1986, because the 10-year percentile at the first LQD
month (2002-08) needs 120 month-ends back to 1992-08. BAA10Y is not on RES-001's list, and it is the Baa yield *less*
the 10-year, so it does not give the 10-year level. Still, it is a credit spread over the reserved Treasury yield in the
reserved years, so the call is the lead's: if the lead says the spread falls under RES-001, BAA10Y is read from 1993
only; the percentile then uses the month-ends since 1993 (at least 60, so fewer than 120 until 2002-12), the looks keep
their start dates, and `tight_spreads_widen` starts in 1998. No other change. Parts A and the rival run first; part C after the sign-off; part B only if its data arrive.
