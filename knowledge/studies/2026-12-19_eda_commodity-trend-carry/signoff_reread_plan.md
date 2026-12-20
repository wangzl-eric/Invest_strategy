# Plan — IDEA-105 re-read inside the data sign-off (G197)

*Written 2026-12-21 (researcher session spare-4), committed before any price is read for it. A re-read of recorded analyses (G163, G178) on
monthly data: no trial, no spec, no counted look, nothing written to the signal ledger, nothing resampled or made up (DX155, DX156).
Anything added after the run is marked post hoc in `signoff_reread.md`, never added here.*

## 1. The sign-off, and what went beyond it

`pysystemtrade/futures_chain/pst/native`, WARN, 2026-12-12, by the lead by default under DX104 (no answer from the owner in five hours; the owner
may overturn it). The data ledger (`docs/data/ledger.jsonl`, 2026-12-12T01:03:32Z) and the DX120 row say the same:

> "Use is limited to weekly and monthly returns and to the history before our own CME data starts (2010-06); not for daily signals, not as a
> replacement for our CME settles (daily-change correlation 0.75-0.92, monthly 0.987-0.991)."

| what G163 (2026-12-19) and G178 (2026-12-20) read | inside? |
|---|---|
| returns to 2011-05-31 | **no**: 12 months past the limit, 2010-06 to 2011-05 |
| daily returns: volatility, the trend signal, the arms' 63-session scaling, daily positions, daily growth, the three looks, daily state splits | **no**: daily |
| `unit_factor`: pysystemtrade's daily prices against CME settles, 2010-06 to 2010-12, for the cost unit | **no**: daily and past the limit |
| SP500 and US10 for the 60/40 label, daily, to 2011-05 | **no**: both |
| the carry signal: two contracts' prices on the same day | **not named**: a price ratio, not a return |
| monthly returns of the same roots to 2010-05 | yes |

`eda_plan.md` cites the sign-off but neither limit. My mistake, in both studies.

## 2. What is read now

- `pysystemtrade/futures_chain/pst/native`, the 19 commodity roots of `eda.md` section 3, SP500 and US10; tables `adjusted` and `multiple`.
- **One row a month and root:** the last snapshot of the month's last session, 1993-01 to **2010-05**. A carry price missing on that session is
  taken from the last of the five sessions before it that has one, with that session's own price (G163's five-session tolerance).
- Nothing before 1993-01-01 (RES-001), nothing after 2010-05-31, so RES-004 is untouched.
- COT positions, FRED and SPY regime states: as in G163, signed off separately.
- Saved results of G163 and G178 (`results/*.json`, `daily.csv.gz`, `less_exposure_daily.csv.gz`), only to place old numbers beside new ones.

## 3. Stand-ins, chosen before any number

"Same" means G163's definition with nothing changed.

| item | G163 and G178 | here |
|---|---|---|
| return | daily back-adjusted change over yesterday's price | month-end back-adjusted change over last month-end's price |
| root enters | 256 sessions, carry on 20 of the last 63 | 12 monthly returns, carry at one of the last 3 month-ends |
| volatility | EW, span 35 sessions | **EW, span 12 months**, at least 12 returns. A span of 35 sessions is under two months and cannot be estimated |
| trend | EWMAC (16,64), (32,128), (64,256) sessions | the same three on month-end levels, each average's decay raised to the power 21; same scalars and cap |
| carry | roll yield over volatility, EW span 90 sessions | the same, decay raised to the power 21 |
| combination, class and root risk, 10% buffer | $F = 1.2\,(0.6\,F^{trend} + 0.4\,F^{carry})$ | same |
| trading | daily | at month-end, held the next month |
| scaling to 10% | trailing 63 sessions, at least 21 | **trailing 12 months, at least 6** |
| cost | CME tick and fee in pysystemtrade's unit | same, unit factor 1 (the recorded ones are 0.99 to 1.11); a roll is counted when the contract differs between month-ends |
| 60/40 label | daily mix, compounded to months | 60% and 40% of the two monthly returns |
| errors | bootstrap (G163), formula (G178) | formula only: G178's `less_exposure_formula.test`, Newey-West 5 lags, one-sided normal p |

Expected window: first scaled month about 1994-08, last 2010-05, about 190 months. The base-book proxy scales a second time and starts about six
months later.

**Two forms of the new arm.** TC, trend plus carry, is the like-for-like one. **Trend alone** uses monthly returns only and is the one the sign-off's
words plainly allow. Both are shown; where they disagree, the trend-alone one is the reading inside the sign-off.

**Sensitivity, fixed now:** volatility span 6, 12, 24 months; scaling window 12 or 24 months. Six settings, shown for the headline figures. The one in
the table decides nothing by being better than another.

## 4. What cannot be re-read

Said in advance. Each such claim rests on data outside the sign-off.

- Anything in days: D over the 10 sessions after a `vol_spike`, the share of days TC is net short, turnover and cost of daily trading.
- The recorded looks P7-1 to P7-3: their returns are 21 daily returns scaled by a daily volatility. A monthly version is shown as a check, uncounted.
- The rule's recorded bootstrap p, the shifted-signal placebo and the shares of draws (not a basis since DX155).
- 2010-06 to 2011-05.
- `inflation_boom`, `risk_off_crash`, `dollar_rally` were daily splits. The stand-in calls a month "in the state" when more than half its sessions are.

## 5. What is shown

1. **G163:** the rule (mean of D in the 60/40's down months, full, without 2008, to 2005); both arms' mean, Sharpe, max drawdown and Calmar; D in all
   months; trend alone and carry alone; by class; P2, P3, P8; the episodes; leave one year out; the base-book proxy; every row of plan section 2.
2. **G178:** versions A (beta-matched) and B (bills) on the same windows: down months, all months, the extra in down months, curvature, quintiles, months
   needed; exposure; the fake hedges; the book with A and B.
3. **What moved it:** recorded → the recorded arms cut at 2010-05 → the same cut to the new first month → the monthly arms. The second and third rows
   use saved series and the new monthly label; no daily price is read again. They belong to the old data and only explain the gap.
4. The correlation of each monthly arm with its recorded daily arm.

## 6. How a figure is judged (fixed now)

- **Stays:** same sign, and the same side of the one-sided 10% line by formula, on the same window.
- **Changes:** otherwise.
- **Cannot be re-read:** section 4.

G163's rule is read again with formula p: passes if p ≤ 0.10 on the full window and without 2008. G178's reading is read again by its plan's section 6,
conditions (a), (c) and (d); (b) stays unread. A weaker number is expected: fewer months, a slower signal and a cruder volatility all take power away, so
"changes" does not by itself say that the old number was wrong.

No card verdict is edited. Both owner pages get a dated box at the top; their old text stays.
