# EDA — IDEA-085 the crash speed picks the hedge (tail-hedge)

*2026-12-11 · researcher ml-lit-basis, goal G93 · descriptive data to 2025-09-30, no P7 look (lake only) · plan:
[eda_plan.md](eda_plan.md), committed and pushed in f36d25c (goal G92) before any data run · checks:
[checks.py](checks.py) · results: [eda_results.json](eda_results.json), [data/panels.json](data/panels.json)*

> **Correction, 2026-12-23 (G280).** The share of the worst months in fast crashes is too low as written. The list of
> falls starts only from all-time highs, so SPY's fall of 2010 (−15.7% in 49 sessions, 23 April to 2 July) is missing: May
> 2010 is one of the 28 worst months. With it **18%** (5 of 28) sit in fast crashes, and 21% (6 of 28) if the fall of 2011 is
> counted from its July high. The rows below keep the first count. The close rests on the cost: the put returned 0.34 of
> its premium and did worse than holding less at the same volatility.

## 1. Economic logic

The card has two parts. The first is that index puts are crash insurance that sellers get paid for. The data agree
strongly. A monthly 95% ES put, bought at the CME settle and held to expiry, returned 0.34 of its premium over 182
rolls from 2010-07 to 2025-09. That is a net cost of 5.0% a year on the hedged notional. In rolls that overlap no
crash it lost 97% of the time, and its price tracks VIX at the roll (rank correlation 0.95).

The second part is that the 60/40's tail is a mix of fast and slow equity crashes, so a blend sized to that mix
covers both. The data do not agree:

- **Where the 60/40's worst months fall.** Of its 28 worst months (2002-08 to 2025-09), 43% fall inside slow equity
  bears and 36% inside no equity episode at all. Only 14% fall in fast crashes (18% with the fall of 2010, see the correction above). The months outside any equity
  episode are mostly 2022–2025, after the stock-bond correlation turned positive, and there the bond leg carries
  27% of the month's loss.
- **What the puts are worth on the owner's yardstick.** On the 60/40 the put leg alone (no signal, so descriptive)
  did worse than simply holding less of the book. Against the book de-levered to the same volatility, its crisis
  months were 0.24% a month worse (t −2.32 over 19 months). Its max drawdown was −20.8% against −18.2%, and its
  Calmar 0.41 against 0.49. Only the skew improved (−0.27 against −0.38).

So the convexity the puts buy is real, but the 60/40 mostly does not need it in the crash months it actually has. It
needs cover for slow bears and for months when bonds fall with stocks.

## 2. Implications: results

*How to read the line on failure conditions below (note, 2026-12-23): "refuted" means the row's own line was crossed, and
some rows were asked the other way round. `put_pricing` was refuted because too many settles were off: this problem is in the data. `power_measured` was refuted because the power was under 0.20 (history: that line was abolished on 2026-12-21, DX165).*

> Which day: `low_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. That is the right day here, because the option is bought after it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Chain links refuted:** trace_crash_mix (trace).
> **Failure rows refuted by their own line (read each row for which way it was asked):** fail_middle_speed (equity_drawdown), fail_low_vol_bleed (low_vol), put_pricing (put_pricing), power_measured (power_measured).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `who_put_premium` | who | Put buyers pay sellers a premium for crash cover: mean payoff over mean premium of the rolled 95% put | payoff / premium >= 1 over 2010-06 to 2025-09 | holds — per unit of the ES futures settle at the roll; net per year = 12 x mean net per roll | rolls 182, mean_premium_pct 0.00637, mean_payoff_pct 0.00218, payoff_over_premium 0.342, net_per_roll_pct -0.00419, net_per_year_pct -0.0503, share_paying 0.093 |
| `pressure_put_cost_normal` | pressure | The put leg loses in normal months, and costs more when VIX is high at the roll | net >= 0 outside crash windows, or rank corr of premium with VIX < 0.2 | holds — normal = the roll's holding period overlaps no episode's peak-to-trough window | normal_rolls 153, crash_rolls 29, normal_net_per_roll_pct -0.00552, normal_net_per_year_pct -0.0663, normal_losing_share 0.967, crash_net_per_roll_pct 0.00283, rank_corr_premium_vix 0.947 |
| `trace_crash_mix` | trace | Both fast and slow crashes occur, each a material share (episodes and the 60/40's crisis months) | a bucket with under 2 episodes or under 15% of the crisis months | **refuted** — crisis months = worst 10% of 60/40 months 2002-08 to 2025-09; a month is in an episode if it overlaps its peak-to-trough window | episodes 12, episodes_by_bucket {'fast': 6, 'middle': 2, 'slow': 4}, deep15_by_bucket {'fast': 3, 'slow': 3, 'middle': 1}, crisis_months 28, crisis_month_window 2002-09 to 2025-03, crisis_month_share_by_bucket {'fast': 0.143, 'middle': 0.071, 'slow': 0.429, 'none': 0.357} |
| `trace_trend_latency` | trace | The 126-session trend state turns negative before the trough in slow crashes and after it in fast ones | in time for fast and slow alike, or for neither (majority of episodes) | undecided — lag = sessions from the peak to the first session the state is negative; no return read | in_time_share_63_fast 0.833, median_lag_63_fast 9, in_time_share_63_middle 1, median_lag_63_middle 9, in_time_share_63_slow 1, median_lag_63_slow 8, in_time_share_126_fast 0.5, median_lag_126_fast 46.5, in_time_share_126_middle 1, median_lag_126_middle 33, in_time_share_126_slow 1, median_lag_126_slow 19, in_time_share_252_fast 0.333, median_lag_252_fast 136, in_time_share_252_middle 0.5, median_lag_252_middle 131, in_time_share_252_slow 1, median_lag_252_slow 30.5 |
| `returns_put_by_speed` | returns | The rolled put pays most per unit of premium in fast crashes | pooled payoff / premium no higher in fast than in slow episodes (from 2010-06) | holds — rolls whose holding period overlaps the peak-to-trough window; payoff and premium per unit of the futures settle | episodes [{'peak': '2015-07-20', 'bucket': 'slow', 'depth': -0.13, 'rolls': 8, 'payoff_over_premium': 0.34, 'net_pct': -0.0374}, {'peak': '2018-01-26', 'bucket': 'fast', 'depth': -0.101, 'rolls': 2, 'payoff_over_premium': 0.0, 'net_pct': -0.0049}, {'peak': '2018-09-20', 'bucket': 'middle', 'depth': -0.193, 'rolls': 4, 'payoff_over_premium': 3.54, 'net_pct': 0.0468}, {'peak': '2020-02-19', 'bucket': 'fast', 'depth': -0.337, 'rolls': 2, 'payoff_over_premium': 3.22, 'net_pct': 0.0783}, {'peak': '2022-01-03', 'bucket': 'slow', 'depth': -0.245, 'rolls': 10, 'payoff_over_premium': 1.04, 'net_pct': 0.0045}, {'peak': '2025-02-19', 'bucket': 'fast', 'depth': -0.188, 'rolls': 3, 'payoff_over_premium': 0.69, 'net_pct': -0.0053}], pooled_ratio_by_bucket {'fast': 2.19, 'middle': 3.54, 'slow': 0.81} |
| `returns_static_by_crash` | returns | Treasuries, gold and the dollar pay by crash type (peak-to-trough excess returns) | - (reported, no single expectation) | holds — excess of cash over the peak-to-trough window; the dollar is DTWEXBGS (PIT), a reference only | episodes [{'peak': '1997-02-18', 'bucket': 'fast', 'spy': -0.1, 'tlt': None, 'gld': None, 'dollar': None}, {'peak': '1997-10-07', 'bucket': 'fast', 'spy': -0.112, 'tlt': None, 'gld': None, 'dollar': None}, {'peak': '1998-07-20', 'bucket': 'fast', 'spy': -0.19, 'tlt': None, 'gld': None, 'dollar': None}, {'peak': '1999-07-16', 'bucket': 'middle', 'spy': -0.117, 'tlt': None, 'gld': None, 'dollar': None}, {'peak': '2000-03-24', 'bucket': 'slow', 'spy': -0.475, 'tlt': None, 'gld': None, 'dollar': None}, {'peak': '2007-10-09', 'bucket': 'slow', 'spy': -0.552, 'tlt': 0.229, 'gld': 0.218, 'dollar': 0.161}, {'peak': '2015-07-20', 'bucket': 'slow', 'spy': -0.13, 'tlt': 0.147, 'gld': 0.126, 'dollar': 0.053}, {'peak': '2018-01-26', 'bucket': 'fast', 'spy': -0.101, 'tlt': -0.038, 'gld': -0.025, 'dollar': 0.011}, {'peak': '2018-09-20', 'bucket': 'middle', 'spy': -0.193, 'tlt': 0.04, 'gld': 0.045, 'dollar': 0.023}, {'peak': '2020-02-19', 'bucket': 'fast', 'spy': -0.337, 'tlt': 0.142, 'gld': -0.037, 'dollar': 0.071}, {'peak': '2022-01-03', 'bucket': 'slow', 'spy': -0.245, 'tlt': -0.304, 'gld': -0.084, 'dollar': 0.107}, {'peak': '2025-02-19', 'bucket': 'fast', 'spy': -0.188, 'tlt': 0.003, 'gld': 0.01, 'dollar': -0.004}], tlt_positive_share_pre2022 0.8, gld_positive_share 0.571, dollar_up_share 0.857 |
| `fail_middle_speed` | failure:equity_drawdown | A decline of middling speed (64-126 sessions) falls between the legs | cover in the middle bucket no worse than in both other buckets | **refuted** — holds = the middle bucket is covered worse than the better of the other two by trend and worse than both by puts | middle_episodes 2, put_ratio_by_bucket {'fast': 2.19, 'middle': 3.54, 'slow': 0.81}, trend126_in_time_by_bucket {'fast': 0.5, 'middle': 1.0, 'slow': 1.0}, share_month_ends_drawdown_no_spike 0.158 |
| `fail_bear_rebound` | failure:bear_rebound | After the trough the 126-session state turns back only months later (the whipsaw setting) | - (reported; the cost is a return grouped by the state, not read here) | holds | share_month_ends_bear_rebound 0.041, median_sessions_trough_to_back126 28.5, by_bucket {'fast': 23.0, 'middle': 44.0, 'slow': 28.5} |
| `fail_vol_spike` | failure:vol_spike | Puts bought inside a volatility spike cost the most | premium at rolls inside vol_spike no higher than at other rolls | holds | rolls_inside 13, rolls_share_inside 0.071, premium_inside_pct 0.0138, premium_outside_pct 0.00579, net_inside_pct -0.00782, net_outside_pct -0.00392 |
| `fail_stock_bond_corr` | failure:stock_bond_corr_positive | When stocks and bonds fall together the 60/40's crash months take more of their loss from bonds | no larger IEF share of the crisis-month loss inside the regime | holds — regime read at the prior month-end; bond share = 0.4 x IEF's month / the book's month (negative = IEF gained) | crisis_months_inside 7, crisis_months_outside 21, bond_share_of_loss_inside 0.265, bond_share_of_loss_outside -0.048, inside_months ['2022-08', '2022-09', '2022-12', '2023-02', '2023-09', '2024-04', '2025-03'] |
| `fail_low_vol_bleed` | failure:low_vol | Long calm spells bleed the put premium: the worst cumulative put losses sit in runs of low_vol rolls | the run with the largest cumulative loss is not a low_vol run | **refuted** — runs = consecutive rolls with the same low_vol state at the roll | rolls_in_low_vol_share 0.379, net_per_roll_low_vol_pct -0.00194, net_per_roll_other_pct -0.00556, longest_low_vol_run_rolls 15, worst_runs [{'start': '2020-01-31', 'low_vol': False, 'rolls': 41, 'cum_net_pct': -0.2004}, {'start': '2011-05-31', 'low_vol': False, 'rolls': 16, 'cum_net_pct': -0.1131}, {'start': '2010-06-30', 'low_vol': False, 'rolls': 10, 'cum_net_pct': -0.0927}] |
| `catalogue_table` | failure:catalogue_table | The crash catalogue by the fixed rule | - (fixed by rule) | holds — SPY total-return index 1993-01-29 to 2025-09-30 | episodes [{'peak': '1997-02-18', 'trough': '1997-04-11', 'recovery': '1997-05-05', 'depth': -0.1, 'sessions': 37, 'bucket': 'fast', 'fastest21': -0.085}, {'peak': '1997-10-07', 'trough': '1997-10-27', 'recovery': '1997-12-05', 'depth': -0.112, 'sessions': 14, 'bucket': 'fast', 'fastest21': -0.077}, {'peak': '1998-07-20', 'trough': '1998-08-31', 'recovery': '1998-11-23', 'depth': -0.19, 'sessions': 30, 'bucket': 'fast', 'fastest21': -0.141}, {'peak': '1999-07-16', 'trough': '1999-10-15', 'recovery': '1999-11-17', 'depth': -0.117, 'sessions': 64, 'bucket': 'middle', 'fastest21': -0.08}, {'peak': '2000-03-24', 'trough': '2002-10-09', 'recovery': '2006-10-26', 'depth': -0.475, 'sessions': 637, 'bucket': 'slow', 'fastest21': -0.195}, {'peak': '2007-10-09', 'trough': '2009-03-09', 'recovery': '2012-08-16', 'depth': -0.552, 'sessions': 355, 'bucket': 'slow', 'fastest21': -0.305}, {'peak': '2015-07-20', 'trough': '2016-02-11', 'recovery': '2016-04-18', 'depth': -0.13, 'sessions': 143, 'bucket': 'slow', 'fastest21': -0.094}, {'peak': '2018-01-26', 'trough': '2018-02-08', 'recovery': '2018-08-06', 'depth': -0.101, 'sessions': 9, 'bucket': 'fast', 'fastest21': -0.062}, {'peak': '2018-09-20', 'trough': '2018-12-24', 'recovery': '2019-04-12', 'depth': -0.193, 'sessions': 65, 'bucket': 'middle', 'fastest21': -0.11}, {'peak': '2020-02-19', 'trough': '2020-03-23', 'recovery': '2020-08-10', 'depth': -0.337, 'sessions': 23, 'bucket': 'fast', 'fastest21': -0.327}, {'peak': '2022-01-03', 'trough': '2022-10-12', 'recovery': '2023-12-13', 'depth': -0.245, 'sessions': 195, 'bucket': 'slow', 'fastest21': -0.128}, {'peak': '2025-02-19', 'trough': '2025-04-08', 'recovery': '2025-06-26', 'depth': -0.188, 'sessions': 34, 'bucket': 'fast', 'fastest21': -0.122}] |
| `coverage` | failure:coverage | The inputs cover the window | - (missing rolls reported, never filled) | undecided | etf_first {'SPY': '1993-02-01', 'IEF': '2002-07-31', 'TLT': '2002-07-31', 'GLD': '2004-11-19'}, fred_first {'DTB3': '1990-01-03', 'DTWEXBGS': '2006-01-03', 'VIXCLS': '1990-01-03'}, rolls 184, rolls_missing 1, first_roll 2010-06-30, last_expiry 2025-10-31, quarterly_fallback_rolls 0, verified [Verification(dataset='yfinance/bars/etf_us/1d', status='WARN', ts='2026-11-18T15:01:37+00:00', ref='data/verification/yfinance/bars/etf_us/2026-11-18/ibkr_crosscheck.json'), Verification(dataset='fred/macro/global/native', status='WARN', ts='2026-12-01T01:21:57+00:00', ref='data/verification/fred/macro/global/2026-11-30/report.json'), Verification(dataset='databento/futures_chain/cme/1d', status='WARN', ts='2026-10-28T00:48:24+00:00', ref='data/verification/databento/futures_chain/cme/2026-10-26/report.json'), Verification(dataset='databento/options_chain/cme_ew/1d', status='WARN', ts='2026-10-28T00:48:26+00:00', ref='data/verification/databento/options_chain/cme/2026-10-27/report.json'), Verification(dataset='databento/options_chain/cme_es/1d', status='WARN', ts='2026-10-28T00:48:26+00:00', ref='data/verification/databento/options_chain/cme/2026-10-27/report.json')] |
| `put_pricing` | failure:put_pricing | The option settles are usable | 2% or more of rolls off | **refuted** — payoff at expiry = intrinsic against the ES settle on the expiry session | share_last_settle_below_intrinsic 0.0546, share_strike_off_over_1pct 0.0492, share_no_settle_on_expiry 0, median_marks_per_roll 22, max_abs_last_minus_intrinsic_pct 0.00062 |
| `book_yardstick` | failure:book_yardstick | The static put hedge on the owner's yardstick (Sharpe, drawdown, Calmar, skew, beta, crisis months) | - (reported, not a test) | holds — puts on 0.30 of the book (half the equity notional); no trend half (a signal) | book {'sharpe': 0.8916, 'cagr': 0.1011, 'vol': 0.0983, 'max_dd': -0.2128, 'calmar': 0.4748, 'skew_monthly': -0.3795, 'beta_spy': 0.5522, 'crisis_month_mean': -0.0416, 'normal_day_mean_ann': 0.1713}, hedged {'sharpe': 0.8677, 'cagr': 0.0861, 'vol': 0.0837, 'max_dd': -0.208, 'calmar': 0.4139, 'skew_monthly': -0.268, 'beta_spy': 0.4521, 'crisis_month_mean': -0.0375, 'normal_day_mean_ann': 0.1445}, book_vol_matched {'sharpe': 0.8916, 'cagr': 0.0883, 'vol': 0.0837, 'max_dd': -0.182, 'calmar': 0.485, 'skew_monthly': -0.3776, 'beta_spy': 0.4702, 'crisis_month_mean': -0.0351, 'normal_day_mean_ann': 0.1478}, book_beta_matched {'sharpe': 0.8916, 'cagr': 0.0854, 'vol': 0.0805, 'max_dd': -0.1751, 'calmar': 0.4879, 'skew_monthly': -0.3768, 'beta_spy': 0.4521, 'crisis_month_mean': -0.0337, 'normal_day_mean_ann': 0.1427}, k_vol 0.851, k_beta 0.819, crisis_delta_vs_vol_matched -0.0024, crisis_t_vs_vol_matched -2.32, crisis_months 19, window 2010-07-01 to 2025-09-30 |
| `power_measured` | failure:power_measured | Pass probability at the measured count of crisis months | under 0.20 | **refuted** — upper reading: months in one episode are not independent; the episode count is shown beside it | crisis_months 23, episodes 17, t_crit 2.13, power_months 0.194, power_if_episodes_were_the_sample 0.149, prior_d 0.25, n_trials 3 |
<!-- eda-checks:end -->

Correction after the first run (2026-12-11, before this summary): `trace_trend_latency` first scored a 3-of-6 tie in
the fast bucket as "in time" and so returned *refuted*. The plan's rule says "in most", which a 50% share is not, so
the check now returns *undecided*. No threshold moved, and no other row changed. The first run's output was overwritten in
`eda_results.json`; the table above is the second run.

**Reading the rows:**

- **who, pressure: hold.**
  - Mean premium 0.64% of the futures settle per month, mean payoff 0.22%; 9.3% of rolls paid anything.
  - Outside crash windows: −0.55% a roll, −6.6% a year.
  - Inside crash windows: +0.28% a roll.
- **trace, crash mix: refuted by its rule.** The market delivers both speeds: 12 episodes of −10% or worse since
  1993 (6 fast, 2 middle, 4 slow; at −15% or worse, 3 fast and 3 slow). But the fast share of the 60/40's crisis
  months is 14.3%, under the plan's 15% line.
- **trace, trend latency: undecided.**
  - The 126-session state turned negative before the trough in all 4 slow episodes (median 19 sessions after the
    peak) and in 3 of the 6 fast ones (median 46.5 sessions).
  - The 63-session state was quick everywhere: in time in 5 of 6 fast episodes, median 9 sessions.
  - "In time" means only that it turned before the trough. Most of a fast fall can already be over by then.
- **returns, puts by speed: holds, on thin data.**
  - Payoff over premium, pooled: fast 2.19, middle 3.54, slow 0.81.
  - Fast rests on 2020 (3.22); 2018-02 paid 0.0 and 2025-04 paid 0.69.
  - Only 6 episodes have option data.
- **returns, static legs.**
  - TLT beat cash in 4 of 5 episodes before 2022 (+23% in 2007–09, +14% in 2020) and lost 30% in 2022.
  - Gold was mixed (4 of 7).
  - The broad dollar rose in 6 of 7 (+16% in 2007–09).

## 3. Standard panels

- **P1 signal and input audit:**
  - 184 monthly rolls from 2010-06-30, 183 priced. The 2015-02-27 roll has no listed put at the roll settle and is
    left empty, not filled.
  - Median premium 0.50% of the futures settle.
  - 9 rolls (6 in 2014, 3 in 2015) had no strike within 1% of 95%: the nearest strike with a settle sat up to 14%
    lower. Their combined net is −2.6% of notional, against −0.42% a roll on average.
  - 5.5% of rolls end with a last settle below intrinsic. Every one of those differences is under 0.062% of the
    futures price, a settle rounding. The payoff uses intrinsic against the ES settle.
  - All five datasets are signed off WARN (ETF bars 2026-11-18, FRED 2026-12-01, CME futures and options
    2026-10-28).
- **P2 / P3 betas and tails (daily, to SPY):**

  | leg | beta, all days | beta, crash windows | beta, normal days | tail beta (SPY's worst 5% of days) | exceedance corr (same days) |
  |---|---|---|---|---|---|
  | monthly 95% put | −0.34 | −0.47 | −0.27 | −0.74 | −0.84 |
  | TLT | −0.24 | −0.21 | −0.26 | −0.26 | −0.25 |
  | GLD | +0.05 | −0.00 | +0.09 | −0.03 | −0.02 |

  The put's beta steepens in the tail: that is the convexity. TLT's is about flat. Gold does not hedge on a daily
  clock.
- **P4 events, regimes and change over time:** the catalogue is in [figures/crash_catalogue.png](figures/crash_catalogue.png).
  `stock_bond_corr_positive` held at 42% to 67% of month-ends in each year from 2021 to 2024, after near zero from
  2008 to 2020. `vol_spike` held at 7% of rolls. Shares by year are in `data/panels.json`.
- **P8 redundancy:** the put leg's monthly net correlates −0.64 with the 60/40, −0.67 with SPY and +0.68 with the
  VIX change. It correlates +0.14 with the prior month's 126-session trend level, +0.06 with TLT and −0.08 with GLD.
  It is mostly short SPY beta plus long VIX, which is why the yardstick de-levers before comparing.

![crash catalogue](figures/crash_catalogue.png)
![trend latency](figures/trend_latency.png)
![put leg](figures/put_leg.png)

## 4. Failure conditions

| condition | proxy | found? | numbers |
|---|---|---|---|
| a middle-speed decline falls between the legs | `equity_drawdown` (without `vol_spike`) | **no** | Only 2 middle episodes. The puts paid best there (3.54, driven by 2018-Q4) and the 126-session state was in time in both. 15.8% of month-ends are in a drawdown without a spike |
| a sharp rebound whipsaws the trend half | `bear_rebound` | yes (timing only) | the 126-session state turned back a median 28.5 sessions after the trough; `bear_rebound` held at 4.1% of month-ends |
| puts bought after a spike cost the most | `vol_spike` | **yes** | premium 1.38% inside (13 rolls) against 0.58% outside; net −0.78% against −0.39% a roll |
| stocks and bonds fall together; the loss comes from bonds | `stock_bond_corr_positive` | **yes** | 7 of 28 crisis months inside, all from 2022-08 on. The bond leg carried 27% of the loss inside, against −5% outside (where it gained) |
| calm spells bleed the put premium | `low_vol` | **no** | the bleed is smaller in calm spells (−0.19% a roll inside `low_vol`, −0.56% outside). The worst run, 41 rolls from 2020-01 (−20% of notional), was not a calm run: puts cost most when they are dear, not when they are cheap |

## 5. Spec choices

None proposed (section 8). Had the chain held, the spec would have been a book-based conditional test on the 60/40
with crisis months as the primary metric. That test cannot hold an option leg today.

## 6. Prior and power

- **Prior** (card, before any data): standardised crisis-month effect $d$ = 0.25.
- **Power at the measured sample** (plan §6): 23 crisis months from 2003-08 to 2021-12, in 17 episodes. The
  one-sided paired $t$ needs $t \ge 2.13$ (BH $p \le 0.067$ with `n_trials` 3). That gives **0.194**, under 0.20,
  and 0.149 if the 17 episodes were the sample. This is the first of the theme's two attempts.
- **One-sign check:** the descriptive static-put book went the other way, −0.24% a month against the
  volatility-matched book over 19 crisis months from 2010-07. That window overlaps the power window, and it has no
  trend half, so it does not test the blend.

## 7. Predictive looks

Predictive looks: 0

None was planned (plan §4). The trend leg's return grouped by its state is already recorded (IDEA-037,
`cond_trend_gate_equity_rp`), and every row here reads fixed positions or the session the trend state turns.

## 8. Conclusion

Recommendation: close
Reason: The who and pressure links hold strongly: the monthly 95% put returned 0.34 of its premium and lost in 97% of normal rolls. But the book's own tail refutes the trace that a blend needs: only 14% of the 60/40's worst months fall in fast crashes (18% with the fall of 2010, corrected 2026-12-23), 43% in slow bears and 36% outside any listed SPY fall (first called bond-led here, superseded: only 4 of 27 months are bond-led, the rest are mostly equity losses). On the owner's yardstick the put leg alone was worse than de-levering (crisis months −0.24% a month, t −2.32; drawdown −20.8% vs −18.2%), and the power at the measured sample is 0.194, under 0.20. A hedge for this book's crash months is a different card (slow bears and bond-led months), not a narrower one.
Concluded: 2026-12-11
Lead decision: close (lead, 2026-12-11). Only 14% (corrected to 18% on 2026-12-23) of the book's worst months fall in fast crashes and 43% in slow bears, so a put leg answers the wrong crash, and on the owner's yardstick it lost to plain de-levering at the same volatility (crisis months −0.24% a month, t −2.32; max drawdown −20.8% against −18.2%). The follow-up is a new card, not a narrower one: a trend gate on both legs of the 60/40 (IDEA-086, goal G94). Correction (lead, 2026-12-11, from G95): the first version of this line called the other 36% bond-led; they are months outside any SPY drawdown of 10% or more, mostly still equity losses, and only 4 of 27 crisis months are bond-led. The decision stands.
