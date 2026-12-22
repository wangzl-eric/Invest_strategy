# EDA plan — IDEA-076 option-expiry hedge unwinding lifts the expiration week

*Written 2026-12-07 (researcher event-flows, plan goal G72). Committed and pushed **before** any data
run (DX42, design §3a step 3). Anything added after the first data run goes into `eda.md` marked post
hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7
predictive look reads the training period only, to 2021-12-31 (DX52).*

*Inputs.* (1) ETF daily bars, lake yfinance `etf_bars` (open, close, total-return index, volume) for
the 104 core ETFs (`config/universe/core_etfs.yaml`, role core: 77 equity, 10 commodity, 9 rates, 8
credit; classes as in IDEA-075's EDA). (2) FRED `VIXCLS` (PIT). (3) The macro release calendar, lake
`official/events/us_macro` (scheduled FOMC, CPI, payrolls), for P8 only. (4) The Treasury auction
calendar, lake `official/auctions/us_treasury/native`, through IDEA-074's EDA code, for P8 only. (5)
Regime states from `alpha_research/signals/regimes.py`. (6) Measured one-way costs per ETF and year
from G70 (PR #237, commit 72393af, `etf_year_costs.csv`, column `cost_bp`: half the spread plus IBKR
tiered fees on USD 25,000), copied to `data/g70_costs_core.csv`; a year before an ETF's first G70 year
takes its first year's value.

*What was already seen before this plan:* the session dates and each ETF's first date, to count the
breadth on the card (264 expirations to 2021-12-31, 20,690 ETF-expiration pairs), the count of core
ETFs by class that trade freely (counts only, DX38), and G70's cost table's coverage of the 104 ETFs.
No ETF return, volume, VIX value or event-calendar date has been read.

**Fixed definitions (used by every row below).**

- *Expiration day $E_m$.* The third Friday of month $m$; when it is not a session, the last session
  before it. From 2000-01 (the first year of the macro calendar).
- *Expiration week $W_m$.* The sessions from the Monday of $E_m$'s calendar week through $E_m$
  (normally five). *Week after $A_m$.* The five sessions after $E_m$. Quarterly: $m$ in March, June,
  September, December (the S&P index rebalance falls on these expirations).
- *Cycle score.* For ETF $i$ and session $t$: $s_{i,t} = +1$ if session $t+1 \in W_m$ for some $m$;
  $-1$ if $t+1 \in A_m$; 0 otherwise; missing when ETF $i$ has no bar at $t+1$. Known at $t$ (the
  calendar is a rule).
- *Returns.* Close-to-close: $r^{cc}_{i,t+1}$, the total return of session $t+1$ (close $t$ to close
  $t+1$). Open-to-open (the screen's fill, D11): $r^{oo}_{i,t+1}$, from the open of $t+1$ to the open
  of $t+2$ on the total-return adjusted open (open × tr_index / close). So the score at $t$ is paired
  with session $t+1$'s close-to-close return, or with the screen's open $t+1$ → open $t+2$ holding.
- *Vol-scaled.* Each return times $(0.08/\sqrt{252})/\hat\sigma$, with $\hat\sigma$ the standard
  deviation of the previous 63 returns of the same kind known at $t$ (an 8% annual vol target).
- *Equity set.* The 77 core equity ETFs: the primary read. The other 27 are read apart.
- *Prior effect, for the power row.* $\delta = 0.017$ daily sd (expiration week minus week after,
  card prior), planted as $+\delta/2$ in $W$ and $-\delta/2$ in $A$; high end $\delta = 0.05$.
- *Costs, for the power row.* One way per trade: the flat 5 bp (the screen's rule set 2, in force)
  and each ETF's G70 measured cost for that year (rule set 3 proposed, not decided by the owner).

## 1. Economic chain

- **Who:** option market makers, net short the puts end users buy, hold short delta hedges in the
  underlying; index funds trade the quarterly rebalance at the expiration close. Both trade on the
  contract calendar whatever the price.
- **Pressure:** as the month's options expire, the hedges are bought back over the expiration week
  and rebuilt (sold) for the next month after it; the expiration day concentrates the trading.
- **Trace:** volume concentrates on expiration days (more at the quarterly ones); implied volatility
  falls over the expiration week (Stivers & Sun); realised volatility is damped in the expiration week
  when market makers are long gamma (pinning).
- **Returns:** equity ETFs return more, per unit of risk, in the expiration week than in the week
  after; the screen fills at the next open, so the effect must survive in the open-to-open label.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `expiry_day_volume` | who | Market makers and index funds trade on the expiration day, so volume concentrates there | Per equity ETF: median share volume on expiration days over the median on other Fridays (both relative to the ETF's 63-session median volume), 2000 to 2025-09; median across ETFs, by year, monthly and quarterly apart | median ratio 1.1 or more; quarterly above monthly | median ratio below 1.0 | descriptive |
| `expiry_week_volume` | pressure | The hedges are traded over the expiration week, so its volume is above the week after's | Per equity ETF: mean relative volume (to the 63-session median) on $W$ sessions over $A$ sessions; median across ETFs; by period (2000-2011, 2012-2021, 2022-2025-09) | ratio 1.02 or more | ratio below 0.97 | descriptive |
| `vix_falls_in_expiry_week` | trace | Implied volatility falls over the expiration week (the expiring risk is released) | VIXCLS: log change over each $W_m$ (close before $W_m$ to $E_m$) against over each $A_m$; date-level means, the difference with NW $t$ (lag 1); by period | difference below 0 with $t \le -2$ | difference above 0 with $t \ge 1$ | descriptive |
| `vol_damped_in_expiry_week` | trace | Realised volatility is lower in the expiration week (market makers long gamma pin prices) | Equity ETFs: standard deviation of vol-scaled close-to-close returns on $W$ sessions over that on $A$ sessions, pooled and per ETF (median); bootstrap over months for a 90% band | ratio 0.85 to 0.98 | ratio above 1.05 | descriptive |
| `p7_1_cycle_open_to_open` | returns | The cycle score predicts the equity ETFs' next holding return at the screen's fill | P7-1 (§4) | slope > 0, IC about 0.006 | slope ≤ 0 | predictive |
| `p7_2_cycle_close_to_close` | returns | The same at close-to-close: the published convention; the gap to P7-1 is the part the next-open fill loses | P7-2 (§4) | slope > 0, near P7-1's | slope ≤ 0 | predictive |
| `p7_3_weekly_options_era` | failure:post_2021 | P7-1 in 2012-2021, when weekly options spread expiries over every week | P7-3 (§4) | slope > 0, smaller than P7-1's | — (a smaller or zero slope here is the failure condition, not a refutation of the chain) | predictive |
| `score_shape_and_costs` | returns | The score is tradable at both cost rules | Share of sessions at $-1$, 0, $+1$; position changes a year for a book long in $W$ and flat otherwise; the cost a year of those changes at the flat 5 bp and at the G70 measured cost (median equity ETF), against the prior gap a year ($\delta/2$ a session over five $W$ sessions a month, at the 8% vol target, in bp) | $+1$ and $-1$ shares each 20% to 26%; measured cost under the prior gap | cost above the prior gap at both rules (the score cannot pay its trading) | descriptive |
| `power_at_prior` | returns | The P7 reads and a cost-aware book can detect the prior effect | Synthetic: the real score; equity ETF returns are whole real dates of the training period drawn at random (cross-ETF correlation kept, link to the score broken), plus the planted $\pm\delta/2$; 200 draws at $\delta$ = 0, 0.017 and 0.05. (a) Detection rate of P7-1's statistic at one-sided $p \le 0.05$. (b) A cost-aware book: equal weight over the live equity ETFs at the 8% vol target, long in $W$, flat otherwise, against a baseline holding the same ETFs at the same average exposure every session; detection rate of a positive net gap (one-sided NW $t \ge 1.645$) and its median net gap a year, at the flat 5 bp and at the measured costs | (a) 0.05 or less at $\delta = 0$; (b) detection at 5 bp below the measured-cost rate | (a) detection below 0.2 at $\delta = 0.05$ (the looks cannot see even the high end) | descriptive |
| `noise_to_gap` | failure:high_vol | Daily noise swamps the gap in high volatility | Equity ETFs' daily return sd inside and outside `high_vol`; the prior gap (bp a day at the 8% target and unscaled) as a share of one daily sd inside and outside | sd 1.5 to 2.5 times higher inside | — (descriptive) | descriptive |
| `bear_share_of_weeks` | failure:equity_bear | Puts expire in the money in bear markets, so the hedges are not bought back | Share of $W$ sessions inside `equity_bear`, training period; VIX change difference (`vix_falls_in_expiry_week`) inside and outside `equity_bear` | share 10% to 30%; VIX difference smaller inside | — (descriptive) | descriptive |
| `post_2021_share` | failure:post_2021 | Daily-expiry options (from 2022) dilute the monthly expiration | Count of expirations after 2021 to the cutoff; `expiry_day_volume` and `expiry_week_volume` for 2022-2025-09 against 2012-2021 | the expiry-day volume ratio lower after 2021 | — (descriptive) | descriptive |
| `dealer_sign_unobserved` | failure:dealer_sign | The dealers' net position can change sign | Not measurable from free data (no option open-interest history by holder type); the check reports the expiry-day volume ratio by terciles of each ETF's median dollar volume, as a rough bound on where hedging trades concentrate | — | — (descriptive) | descriptive |
| `non_equity_classes` | failure:non_equity | Option hedging is small outside equities | `expiry_day_volume` and `vol_damped_in_expiry_week` for the rates, credit and commodity ETFs apart | ratios nearer 1 than for equity | — (descriptive) | descriptive |

How the EDA's verdict on the card is read (fixed here): the mechanism is **supported** if the who,
pressure and both trace rows hold and P7-1 has slope > 0 with one-sided $p \le 0.05$; **not
supported** if `vix_falls_in_expiry_week` is refuted and P7-1's slope is ≤ 0; otherwise
**inconclusive at this power**, read with `power_at_prior`. The trace survives the next-open fill if
P7-1's slope is at least half P7-2's. The recommendation (spec, conditioner, narrow or close) follows
in `eda.md` §8; the lead decides. The theme's stop rule: the card closes with a memo when no powered
read is in reach (power below 0.20 after two attempts). This EDA writes and runs no spec.

## 3. Standard panels

- **P1 signal and input audit** — required: coverage, duplicates and sentinels of the 104 ETFs'
  returns and VIXCLS; the expiration calendar's own audit (one per month, the weekday, the holiday
  moves, the length of each $W$ and $A$); the score's distribution, its ACF and the days of the month
  on which $+1$ and $-1$ fall.
- **P4 events, regimes and change over time** — required: the owner's event list (anchors verified
  first) with the expirations inside each event window counted; the $+1$ and $-1$ shares by regime
  (`high_vol`, `equity_bear`, `zero_rates`, `post_2021`); expiry-day volume ratio by year.
- **P8 redundancy** — required: `redundancy_ts` of the equity score against a month-end flag (last 3
  and first 2 sessions of each month: the IDEA-006 window), IDEA-075's announcement score (the next
  session is a scheduled FOMC, CPI or payroll session) and IDEA-074's auction-cycle score (any of the
  five Treasury buckets' windows, as a market-wide indicator); the share of $+1$ and $-1$ sessions
  that are also month-end, announcement or auction-window sessions, by kind (FOMC, CPI, payrolls).
- **P2 linear relation (beta ± NW SE)** — not used: the card is a calendar timing card, with no
  driver series to regress on.
- **P3 tails (exceedance correlation, tail beta)** — not used: the card is about a small mean shift
  inside a calendar window.
- **P5 multi-asset rotation** — not used: a time-series timing card read within each ETF.
- **P6 futures curve** — not used: no futures in this card.

## 4. P7 predictive looks (counted; at most 3)

Each look is one signal-ledger row in family `flow_positioning` (evidence `novel`), run through
`knowledge.shared.eda.predictive.run_look` on the training period only (to 2021-12-31), with
`scope="time_series"`, `pooling="pooled_within"` (fixed effects per ETF, Driscoll-Kraay $t$), horizon
1 session, on the 77 core equity ETFs. Each is run once.

- P7-1: does the option-expiration cycle score predict each equity ETF's vol-scaled open-to-open return over the screen's next holding session (open t+1 to open t+2) within the ETF, horizon 1 sessions, time_series
- P7-2: does the option-expiration cycle score predict each equity ETF's vol-scaled close-to-close return of the next session within the ETF, horizon 1 sessions, time_series
- P7-3: does P7-1 hold in the weekly-options era alone (score and returns from 2012-01-03 to 2021-12-31), horizon 1 sessions, time_series

## Addendum 2026-12-22 (G242): the training-only look and book, written before any return was read

- **What changes.** This plan has no "run only if" sentence, but its stop rule (line 84: the card closes with a memo when power is below 0.20 after two attempts) and the §7 of `eda.md` (the three looks left unrun because `power_at_prior` read 0.13) both rest on the pass-chance line the owner abolished (DX165, 2026-12-21). It no longer keeps a look from running. The owner answered "按建议" on 2026-12-22 to: one training-period curve for IDEA-076 and one for IDEA-077, each counted as one look, not a trial.
- **The look.** P7-1 only, run once through `run_look` on the training period (to 2021-12-31), as §4 wrote it; the other two declared looks stay unrun and unspent. It is a counted P7 look in family `flow_positioning`, not a trial. t-values use the Newey-West lag for rows, not sessions (`nw_lag`, `knowledge/shared/eda/predictive.py`).
- **The book.** The one `power_at_prior` (b) already defines: equal weight over the live 77 equity ETFs at the 8% vol target, long in the expiration week W, flat otherwise, against a baseline holding the same ETFs at the same average exposure every session (not a full 8% hold). Fill at the next open as in P7-1; G70 measured cost per ETF and year (`data/g70_costs_core.csv`); no no-trade band; no leverage cap. The largest single weight is reported, and the lead is told if any goes above 1.5. No second variant.
- **Where it shows.** On this card's existing page, labelled 探索里的示意组合，不是回测报告 (DX178): an illustration inside the exploration, not the card's backtest report. The recorded close does not change by itself; the lead decides.
- **Data.** ETF bars only (`yfinance/bars/etf_us/1d`, owner sign-off WARN); `SIGNOFF_LIMITS.yaml` limits only six credit ETFs, none of the 77 equity ETFs. No CME data.
