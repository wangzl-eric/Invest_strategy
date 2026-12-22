# EDA plan — IDEA-077 month-end cash needs and turn-of-month inflows

*Written 2026-12-07 (researcher event-flows, plan goal G73). Committed and pushed **before** any data
run (DX42, design §3a step 3). Anything added after the first data run goes into `eda.md` marked post
hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7
predictive look reads the training period only, to 2021-12-31 (DX52).*

*Inputs.* (1) ETF daily bars, lake yfinance `etf_bars` (open, close, total-return index, volume) for
the 104 core ETFs (`config/universe/core_etfs.yaml`, role core: 77 equity, 10 commodity, 9 rates, 8
credit; classes as in IDEA-075's and IDEA-076's EDAs). (2) FRED `DFF` (effective federal funds rate),
`DGS10` (10-year Treasury yield) and `VIXCLS`, all PIT. (3) The macro release calendar, lake
`official/events/us_macro` (scheduled FOMC, CPI, payrolls), for P8 only. (4) The Treasury auction
calendar, lake `official/auctions/us_treasury/native`, through IDEA-074's EDA code, for P8 only. (5)
IDEA-076's option-expiration states, through IDEA-076's EDA code, for P8 only. (6) Regime states from
`alpha_research/signals/regimes.py`. (7) Measured one-way costs per ETF and year from G70 (PR #237,
`etf_year_costs.csv`, column `cost_bp`), read from IDEA-076's copy
(`../2026-12-07_eda_idea076_option_expiry_week/data/g70_costs_core.csv`); a year before an ETF's first
G70 year takes its first year's value.

The return, vol-scaling, open-to-open and cost helpers are IDEA-076's (`checks.py` of that folder),
loaded by path, so the two cards use the same definitions.

*What was already seen before this plan:* the session dates and each ETF's first date, to count the
breadth on the card (264 month turns to 2021-12-31, 20,719 ETF-turn pairs), the first and last dates
of the FRED series named above (to know they are in the lake), the count of core ETFs by class that
trade freely (counts only, DX38), and the `flow_positioning` rows of the signal ledger (10). No ETF
return, volume, rate, yield, VIX value or event-calendar date has been read for this card. IDEA-076's
EDA (same day, same researcher) read VIX and ETF volume around the third Friday, not around month
ends, and its P8 counted the share of its own windows that fall in the last three and first two
sessions of a month.

**Fixed definitions (used by every row below).**

- *Month turn $m$.* The last session $L_m$ of calendar month $m$. For a session in month $m$, $k$ is
  its position counted from $L_m$ ($k = 0$ on $L_m$, $-1$ the session before, ...); the first three
  sessions of month $m+1$ are $k = +1, +2, +3$ of turn $m$. From the turn of 2000-01.
- *Turn window $T_m$.* $k \in \{-3, \dots, +3\}$: the last four sessions of month $m$ and the first
  three of month $m+1$ (seven sessions; the window of Etula, Rinne, Suominen & Vaittinen 2020 and
  QuantSeeker's $[-3, 3]$).
- *Pre-turn window $P_m$.* $k \in \{-7, \dots, -4\}$: the four sessions before $T_m$, when an
  institution that needs cash on the last day of the month must sell under T+3 settlement (T+2 from
  2017-09-05, T+1 from 2024-05-28; the windows are not moved with the settlement cycle, the move is a
  failure row).
- *Other.* Every session in neither window (about ten a month).
- *Turn score.* For ETF $i$ and session $t$: $s_{i,t} = +1$ if session $t+1 \in T_m$ for some $m$;
  $-1$ if $t+1 \in P_m$; 0 otherwise; missing when ETF $i$ has no bar at $t+1$. Known at $t$ (the
  calendar is a rule). *One-sided score* (P7-3 only): $+1$ if $t+1 \in T_m$, 0 otherwise.
- *Returns.* Close-to-close: $r^{cc}_{i,t+1}$, the total return of session $t+1$. Open-to-open (the
  screen's fill, D11): $r^{oo}_{i,t+1}$, from the open of $t+1$ to the open of $t+2$ on the
  total-return adjusted open (open × tr_index / close). So the score at $t$ is paired with session
  $t+1$'s close-to-close return, or with the screen's open $t+1$ → open $t+2$ holding.
- *Vol-scaled.* Each return times $(0.08/\sqrt{252})/\hat\sigma$, with $\hat\sigma$ the standard
  deviation of the previous 63 returns of the same kind known at $t$ (an 8% annual vol target).
- *Equity set.* The 77 core equity ETFs: the primary read. The other 27 are read apart.
- *Prior effect, for the power row.* $\delta = 0.03$ daily sd (turn window minus pre-turn window,
  card prior), planted as $+\delta/2$ in $T$ and $-\delta/2$ in $P$; high end $\delta = 0.08$.
- *Costs, for the power row.* One way per trade: the flat 5 bp (the screen's rule set 2, in force)
  and each ETF's G70 measured cost for that year (rule set 3 proposed, not decided by the owner).

## 1. Economic chain

- **Who:** institutions that must pay cash at the turn of the month (pension and benefit payments,
  fund redemptions, coupon and dividend payouts, payroll) and the households and plans whose wages
  and contributions are invested when they arrive (401(k) and pension contributions credited at the
  turn of the month).
- **Pressure:** the payers raise the cash by selling securities before the settlement deadline, in
  the days before the month's last days; the cash comes back as contributions and reinvested income
  are invested in the first days of the next month. Short-term funding is dearest at month-end.
- **Trace:** the overnight funding rate is higher on the last sessions of a month; ETF volume is
  higher in the turn window; Treasury yields rise in the pre-turn window and fall back in the turn
  window (Etula et al.: bond yields up just before month-end); implied volatility rises in the
  pre-turn window and falls in the turn window.
- **Returns:** equity ETFs return more, per unit of risk, in the turn window than in the pre-turn
  window; the screen fills at the next open, so the effect must survive in the open-to-open label.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `funding_rate_at_month_end` | who | Cash demand at month-end lifts the overnight funding rate on the month's last sessions | DFF (PIT, moved back to the day observed): per turn, the mean on $k \in [-3, 0]$ minus the mean on the same month's other sessions, in bp; date-level mean with NW $t$ (lag 1); outside `zero_rates` (the read) and inside apart; by period (2000-2011, 2012-2021, 2022-2025-09) | above 0 with $t \ge 2$ outside `zero_rates` | below 0 with $t \le -2$ outside `zero_rates` | descriptive |
| `turn_volume` | pressure | The selling and the investing are traded around the turn, so volume is higher in the turn window | Per equity ETF: mean relative volume (to the ETF's trailing 63-session median, known the session before) on $T$ sessions over other sessions, and on $P$ sessions over other sessions; median across ETFs; by period | $T$ / other 1.02 or more | $T$ / other below 0.97 | descriptive |
| `yields_rise_before_turn` | trace | Selling to raise cash lifts Treasury yields before the turn; they fall back in the turn window | DGS10: per turn, change per session over $P_m$ (close before $P_m$ to its last session) minus change per session over $T_m$ (last $P_m$ session to last $T_m$ session), in bp; date-level mean with NW $t$ (lag 1); by period | difference above 0 with $t \ge 2$ | difference below 0 with $t \le -1$ | descriptive |
| `vix_falls_at_turn` | trace | Implied volatility rises under the selling and falls when the inflows arrive | VIXCLS: per turn, log change per session over $T_m$ minus over $P_m$ (as above); date-level mean with NW $t$ (lag 1); by period | difference below 0 with $t \le -2$ | difference above 0 with $t \ge 1$ | descriptive |
| `p7_1_turn_open_to_open` | returns | The turn score predicts the equity ETFs' next holding return at the screen's fill | P7-1 (§4) | slope > 0, IC about 0.011 | slope ≤ 0 | predictive |
| `p7_2_turn_close_to_close` | returns | The same at close-to-close: the published convention; the gap to P7-1 is the part the next-open fill loses | P7-2 (§4) | slope > 0, near P7-1's | slope ≤ 0 | predictive |
| `p7_3_turn_window_alone` | returns | The inflow side alone: the turn window against every other session, at the screen's fill (the contrast a long-only book trades) | P7-3 (§4) | slope > 0 | slope ≤ 0 | predictive |
| `score_shape_and_costs` | returns | The score is tradable at both cost rules | Share of sessions at $-1$, 0, $+1$; position changes a year for a book long in $T$ and flat otherwise; the cost a year of those changes at the flat 5 bp and at the G70 measured cost (median equity ETF), at the 8% vol target, against the prior gap a year of that book over a baseline at the same average exposure every session (in bp) | $+1$ share 30% to 36%, $-1$ share 16% to 22%; measured cost under the prior gap | cost above the prior gap at both rules (the score cannot pay its trading) | descriptive |
| `power_at_prior` | returns | The P7 reads and a cost-aware book can detect the prior effect | Synthetic: the real score; equity ETF returns are whole real dates of the training period drawn at random (cross-ETF correlation kept, link to the score broken), plus the planted $\pm\delta/2$; 200 draws at $\delta$ = 0, 0.03 and 0.08. (a) Detection rate of P7-1's statistic at one-sided $p \le 0.05$. (b) A cost-aware book: equal weight over the live equity ETFs at the 8% vol target, long in $T$, flat otherwise, against a baseline holding the same ETFs at the same average exposure every session; detection rate of a positive net gap (one-sided NW $t \ge 1.645$) and its median net gap a year, at the flat 5 bp and at the measured costs | (a) 0.05 or less at $\delta = 0$; (b) detection at 5 bp below the measured-cost rate | (a) detection below 0.2 at $\delta = 0.08$ (the looks cannot see even the high end) | descriptive |
| `noise_to_gap` | failure:high_vol | Daily noise swamps the gap in high volatility | Equity ETFs' daily return sd inside and outside `high_vol`; the prior gap (bp a day at the 8% target and unscaled) as a share of one daily sd inside and outside | sd 1.5 to 2.5 times higher inside | — (descriptive) | descriptive |
| `bear_share_of_turns` | failure:equity_bear | In bear markets redemptions and deleveraging swamp the inflows | Share of $T$ sessions inside `equity_bear`, training period; the VIX difference (`vix_falls_at_turn`) inside and outside `equity_bear` | share 5% to 20%; VIX difference less negative inside | — (descriptive) | descriptive |
| `zero_rates_funding` | failure:zero_rates | At zero rates cash is cheap to borrow, so payers borrow instead of selling | Share of turns inside `zero_rates`; the month-end funding difference (`funding_rate_at_month_end`) and the yield difference (`yields_rise_before_turn`) inside and outside `zero_rates` | both differences smaller inside | — (descriptive) | descriptive |
| `settlement_and_era` | failure:post_2021 | Cheaper trading and publication let arbitrage take the pattern (QuantSeeker: the last decade), and the settlement cycle moved the selling deadline | Turns per settlement era (T+3 to 2017-09-04, T+2 to 2024-05-27, T+1 after); the volume, yield and VIX rows per era and per period | the yield and VIX differences smaller after 2012 | — (descriptive) | descriptive |
| `contribution_timing_unobserved` | failure:pay_timing | Biweekly pay and automatic investing spread inflows across the month | Not measurable from free data (no history of retirement-plan contribution dates); the check reports the turn volume ratio of `turn_volume` for the 2000-2011 and 2012-2025 halves, as a rough bound | — | — (descriptive; not measurable) | descriptive |
| `non_equity_classes` | failure:non_equity | The cash cycle should also show in bond ETFs, less in commodities | `turn_volume` for the rates, credit and commodity ETFs apart | rates and credit ratios above 1 | — (descriptive) | descriptive |

How the EDA's verdict on the card is read (fixed here): the mechanism is **supported** if the who,
pressure and both trace rows hold and P7-1 has slope > 0 with one-sided $p \le 0.05$; **not
supported** if both trace rows are refuted and P7-1's slope is ≤ 0; otherwise **inconclusive at
this power**, read with `power_at_prior`. The trace survives the next-open fill if P7-1's slope is
at least half P7-2's. The looks are run only if `power_at_prior` shows P7-1 detecting the prior
effect at least 0.20 of the time (the theme's stop line); otherwise the card closes with a memo and
the looks stay unspent. The recommendation (spec, conditioner, narrow or close) follows in `eda.md`
§8; the lead decides. This EDA writes and runs no spec.

## 3. Standard panels

- **P1 signal and input audit** — required: coverage, duplicates and sentinels of the 104 ETFs'
  returns, DFF, DGS10 and VIXCLS; the turn calendar's own audit (turns per year, sessions per month,
  the lengths of $T$ and $P$, the days of the month on which $+1$ and $-1$ fall); the score's
  distribution and its ACF.
- **P4 events, regimes and change over time** — required: the owner's event list (anchors verified
  first) with the turns inside each event window counted; the $+1$ and $-1$ shares by regime
  (`high_vol`, `equity_bear`, `zero_rates`, `post_2021`); the turn volume ratio by year.
- **P8 redundancy** — required: `redundancy_ts` of the equity score against IDEA-006's month-end
  window (last 3 and first 2 sessions of each month; it lies inside $T$ by construction, so this
  row measures how much of $T$ IDEA-006's window is), IDEA-075's announcement score (the next session
  is a scheduled FOMC, CPI or payroll session), IDEA-074's auction windows (each of the five Treasury
  buckets apart, and any bucket), and IDEA-076's expiration states (expiration week $+1$, week after
  $-1$); the share of $+1$ and $-1$ sessions that are also month-end, announcement, auction-window,
  expiration-week or week-after sessions.
- **P2 linear relation (beta ± NW SE)** — not used: a calendar timing card, with no driver series to
  regress on.
- **P3 tails (exceedance correlation, tail beta)** — not used: the card is about a small mean shift
  inside a calendar window.
- **P5 multi-asset rotation** — not used: a time-series timing card read within each ETF.
- **P6 futures curve** — not used: no futures in this card.

## 4. P7 predictive looks (counted; at most 3)

Each look is one signal-ledger row in family `flow_positioning` (evidence `novel`), run through
`knowledge.shared.eda.predictive.run_look` on the training period only (to 2021-12-31), with
`scope="time_series"`, `pooling="pooled_within"` (fixed effects per ETF, Driscoll-Kraay $t$), horizon
1 session, on the 77 core equity ETFs. Each is run once, and only under the power rule of §2.

- P7-1: does the turn-of-month score predict each equity ETF's vol-scaled open-to-open return over the screen's next holding session (open t+1 to open t+2) within the ETF, horizon 1 sessions, time_series
- P7-2: does the turn-of-month score predict each equity ETF's vol-scaled close-to-close return of the next session within the ETF, horizon 1 sessions, time_series
- P7-3: does the one-sided turn-window score (+1 in the turn window, 0 otherwise) predict each equity ETF's vol-scaled open-to-open return over the screen's next holding session within the ETF, horizon 1 sessions, time_series

## Addendum 2026-12-22 (G242): the training-only look and book, written before any return was read

- **What changes.** The condition of this plan that the looks run only if `power_at_prior` shows detection of at least 0.20 (lines 101-103 and §2) is the pass-chance line the owner abolished (DX165, 2026-12-21). It no longer stops a look. The owner answered "按建议" on 2026-12-22 to: one training-period curve for IDEA-076 and one for IDEA-077, each counted as one look, not a trial.
- **The look.** P7-1 only, run once through `run_look` on the training period (to 2021-12-31), as §4 wrote it; the other two declared looks stay unrun and unspent. It is a counted P7 look in family `flow_positioning`, not a trial. t-values use the Newey-West lag for rows, not sessions (`nw_lag`, `knowledge/shared/eda/predictive.py`).
- **The book.** The one `power_at_prior` (b) already defines: equal weight over the live 77 equity ETFs at the 8% vol target, long in the turn window T, flat otherwise, against a baseline holding the same ETFs at the same average exposure every session (not a full 8% hold). Fill at the next open as in P7-1; G70 measured cost per ETF and year (`data/g70_costs_core.csv`); no no-trade band; no leverage cap. The largest single weight is reported, and the lead is told if any goes above 1.5. No second variant.
- **Where it shows.** On this card's existing page, labelled 探索里的示意组合，不是回测报告 (DX178): an illustration inside the exploration, not the card's backtest report. The recorded close does not change by itself; the lead decides.
- **Data.** ETF bars only (`yfinance/bars/etf_us/1d`, owner sign-off WARN); `SIGNOFF_LIMITS.yaml` limits only six credit ETFs, none of the 77 equity ETFs. No CME data.
