# EDA — IDEA-109 Treasury futures 2s5s10s butterfly, level- and slope-neutral

*2026-12-21 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) (committed a4afd2ae, §9 in 144b568f, before any data) · owner page (Chinese): [2026-12-21_IDEA-109_国债期货蝶式_数据探索.html](2026-12-21_IDEA-109_国债期货蝶式_数据探索.html) · code: [flydata.py](flydata.py) (series), [checks.py](checks.py), [run_looks.py](run_looks.py), [run_panels.py](run_panels.py), [run_events.py](run_events.py), [build_page.py](build_page.py) · saved: [eda_results.json](eda_results.json), [p7_looks.json](p7_looks.json), [data/](data/)*

*Run 2026-12-21 by researcher session rf-team-g160-bond-state (G228, the lead's go of 2026-12-21). Order: series code;
a dry run of the looks that printed only sample sizes; the three looks recorded once (ledger rows 85, 86, 87); then
the descriptive checks, panels, the post-hoc scope comparison and the event study. The descriptive checks ran after
the looks because the episode and failure rows read the book's training return, which is P7-3's content (plan §4:
"that column after P7-3"). No change to the plan after any data run.*

**Two windows (disclosed choice, within the plan).** Rows that read the fly's structure (auctions, supply,
neutrality, the cash match, dislocation size, the steps at rolls; P1, P6) read to 2025-09-30, as the plan says.
Everything that reads the book's return or how strongly the fly reverts (reversion_speed, the episodes, the failure
rows, P2-P4, P8, the scope table, the event study, the page's curve) stops at 2021-12-31. Plan §9 keeps 2022-01 to
2024-01 unseen for the final run's verdict; `policy_turns_up` already said "2022 not read".

**Disclosed, post hoc (none changed the plan or a look):**
- The book starts on 2012-08-31, not "about 2011-06": the first weights are on 2011-06-02, the 63-session vol scale
  adds about three months, and the 252-session z another year. Training months of the book: **112** (2012-09 to
  2021-12; P7-3's n).
- P7-2's weekly sample: US2 starts only on 2000-03-02, so the three series overlap from 2000-03-10 to 2010-05-28
  (10.2 years, which meets the plan's "at least 10 years"). After the 156-week factor window and the 104-week z, the
  scored sample is **247 weeks** (2005-09 to 2010-05), about 4.8 years.
- F1 (2011-08) falls before the first vol-scaled fly return (2011-09-01): nothing to size. A first version of the
  check printed "+0.00%" for it; fixed before the results were saved, numbers otherwise unchanged.
- `hiking_cycle` (funds rate up more than 75 bp in 126 sessions) is never on in the book's training window: the
  2015-2018 hikes came at 25 bp a quarter. The row has no "in" sample.

## 1. Economic logic

The card: maturity clienteles (index extensions, liability buyers, the Treasury's issuance mix, Fed buying by bucket,
delivery demand) push the 5-year belly rich or cheap against the 2- and 10-year wings. Balance-sheet-limited
arbitrageurs absorb it at a price, so a fly hedged to the level and the slope should mean-revert. Fading its z should
earn a return with no level, slope, stock or duration beta.

What the data say, link by link:

- **Who: undecided.** Around 168 five-year auctions the long fly rose +4.8 bp into the auction (se 4.6), the opposite
  sign. But it also rose into the 2-year auctions (+6.4 bp) and fell into the 10-year ones (−7.1 bp). The 2-, 5- and
  7-year notes are auctioned in the same week, so this design cannot tell the tenors apart.
- **Pressure: undecided.** The 5-year share of offerings against the fly's z at month end: Spearman −0.29 (the
  expected sign; year-block 95% −0.53 to +0.03; 158 months), but −0.09 in the training years.
  - Dislocations in `high_vol`: the unscaled fly's volatility is higher (0.57% against 0.44% a year), but |z| is lower
    (1.16 against 1.30).
- **Trace: mixed.**
  - The fly does mean-revert: VR(20) 0.79, VR(60) 0.75; half-life 10 to 60 sessions in 6 of 10 years.
  - The weights only partly remove the level and the slope: R² on ZN and ZN−ZT is under 10% in 3 of 11 training
    years, over 30% in 4.
  - **The futures fly is not the cash curve's curvature** (refuted). Correlation with minus the change of
    2y5 − y2 − y10 is 0.24 (weekly 0.30). Post hoc, even free weights on the three yield changes explain only 16% of
    the futures fly's daily variance.
- **Returns: refuted.**
  - Fading z earned nothing before costs: P7-1 slope t 0.35; the book gross +0.03% a month (t 0.25).
  - It lost 0.47% a month after 1x costs (P7-3, t −4.51). Costs were 6.0% a year, on a turnover of about 246 times
    the book. The spread is counted twice in these costs, see the correction in section 8; the book still loses without that.
  - The weekly sample agrees in sign and says as little (P7-2 t 0.32).
- **Corrected thesis.**
  - What a level- and slope-neutral futures fly isolates is the third principal component of three futures returns:
    0.14% of their variance. Most of it is not cash-curve curvature but futures-specific noise. The cheapest-to-deliver
    note is usually the shortest deliverable: about 6.5 to 7 years for ZN, about 4.2 for ZF, under 2 for ZT. So the
    futures fly is closer to a 2s4s7s fly, and each contract's basis moves on its own.
  - At 5% volatility that component needs about 13 times the 5-year notional, so every tick charged is paid 13 times.
  - The pressure the card describes may exist in cash bonds. This instrument measures it badly and pays too much to
    trade it.

## 2. Implications: results

> Which day: `high_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Chain links refuted:** futures_vs_cash (trace).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `auction_cheapening` | who | Supply in one tenor moves its price: the belly cheapens into 5-year auctions and recovers after | the path stays within one standard error of zero for the 5-year auctions | undecided — long fly from session -4 to the 5-year auction: +4.8 bp (se 4.6, 168 auctions), after to +5: +10.7 bp; into 2-year auctions +6.4 bp, 10-year -7.1 bp (fly at 5% vol, 2011-09 to 2025-09) | 5Y {'auctions': 168, 'offsets': [-4, -3, -2, -1, 0, 1, 2, 3, 4, 5], 'mean_bp': [-1.2890864474598382, 0.7626921730716598, 0.16302403060648807, 3.7153377616346077, 4.844016919005362, 7.126571826830222, 8.921906311841948, 7.112626389969546, 12.51067950844337, 15.508517186584434], 'se_bp': [2.2285142049717237, 3.3121895609406016, 3.8310745869917793, 4.2106451891204815, 4.588079511102579, 5.438980494319617, 6.218630894805432, 6.424546493870571, 6.707480433269235, 7.057582136898277], 'into_bp': 4.8440169190053615, 'into_se_bp': 4.588079511102578, 'after_bp': 10.664500267579074, 'after_se_bp': 5.629484148358221, 'within_one_se_everywhere': False}, 2Y {'auctions': 169, 'offsets': [-4, -3, -2, -1, 0, 1, 2, 3, 4, 5], 'mean_bp': [1.4640272030503578, -1.3800417739190602, 3.054309893611009, 3.0666679920257107, 6.449234523759486, 7.203862755035872, 9.278756473467968, 7.237852306472734, 9.107116454744538, 15.34395329108629], 'se_bp': [2.0769604585885486, 2.7760366515122565, 3.4353998163446193, 3.986408408988576, 4.310900027470601, 4.81234707380839, 5.672799448289196, 6.587294159658979, 6.691582541732979, 6.86768561645397], 'into_bp': 6.4492345237594835, 'into_se_bp': 4.310900027470601, 'after_bp': 8.894718767326799, 'after_se_bp': 5.58756231277033, 'within_one_se_everywhere': False}, 10Y {'auctions': 170, 'offsets': [-4, -3, -2, -1, 0, 1, 2, 3, 4, 5], 'mean_bp': [-1.774021157571521, -6.766435556771181, -6.6530188760696625, -2.9484374609305566, -7.069654383762181, -9.880647701853423, -11.704206205822816, -11.895066489577692, -8.307737676697673, -7.666295093099301], 'se_bp': [2.581925473030134, 4.393032420717551, 5.599970407556902, 5.484693116600994, 6.44589954525877, 6.780657516950067, 7.083271844437715, 8.099210411911884, 8.34262597480265, 8.722441059797468], 'into_bp': -7.069654383762179, 'into_se_bp': 6.445899545258769, 'after_bp': -0.5966407093371279, 'after_se_bp': 6.604766148882093, 'within_one_se_everywhere': False} |
| `supply_tilt` | pressure | More 5-year supply leaves the belly cheaper (Greenwood & Vayanos, by tenor) | positive, with the interval above zero | undecided — Spearman of the 5-year share of 2/5/10-year offerings (trailing 3 months) with the fly's z at month end: -0.29 (year-block 95% -0.53 to +0.03, 158 months; descriptive interval) | months 158, spearman -0.292, year_block_95 [-0.5255669247549312, 0.03490485469263032], share_5y_mean 0.393, share_5y_range [0.36363636363636365, 0.47085201793721976], spearman_train -0.0861 |
| `reversion_speed` | trace | The fly mean-reverts over weeks (training period only; plan §9 keeps 2022-01 to 2024-01 unseen) | VR(60) >= 1 over the training period | holds — VR(5) 0.89, VR(20) 0.79, VR(60) 0.75 (2011-09 to 2021-12); AR(1) half-life 10 to 60 sessions in 6 of 10 years | VR5 0.888, VR20 0.791, VR60 0.754, half_life_by_year {2012: 21.300188122563355, 2013: 87.71044834808954, 2014: 74.47230122181949, 2015: 12.200787181674304, 2016: 45.21170776965321, 2017: None, 2018: 33.758207296911394, 2019: 5.235933139410478, 2020: 15.334875322263269, 2021: 54.06207221326249}, years_with_half_life_10_60 6, years 10 |
| `neutrality` | trace | The weights remove the level and the slope | R^2 over 30% in most years | undecided — R^2 of the fly on ZN and ZN-ZT, per year: under 10% in 3 of 11 training years, over 30% in 4; median 19.4% over 2011-2025 | r2_by_year {2011: 0.0364590672751276, 2012: 0.21167403026283904, 2013: 0.5164446475321864, 2014: 0.461935297289493, 2015: 0.3473516485894439, 2016: 0.19369157953122185, 2017: 0.06888414457379233, 2018: 0.2697408333680732, 2019: 0.11386892372186086, 2020: 0.07598005433082111, 2021: 0.30342150312583693, 2022: 0.2201447030361946, 2023: 0.11498255941376634, 2024: 0.09972480898811531, 2025: 0.011218301023647959}, training_years 11, years_r2_under_10pct 3, years_r2_over_30pct 4 |
| `futures_vs_cash` | trace | The futures fly is the cash curve's curvature, not delivery noise | correlation below 0.3 | **refuted** — correlation of the daily futures fly with minus the change of the cash fly 2y5-y2-y10: 0.24 (training 0.20; weekly sums 0.30; 3576 sessions) | corr_daily 0.24, corr_daily_train 0.198, corr_weekly 0.295, sessions 3576, roll_sessions 72, abs_step_a {'near_roll': 0.008140138706655933, 'rest': 0.008635777703667417}, abs_step_b {'near_roll': 0.0009433390719382051, 'rest': 0.001026960817087407}, abs_step_vol63_ZT_bp {'near_roll': 1.3529518958642772, 'rest': 1.3403469271633774}, abs_step_vol63_ZF_bp {'near_roll': 3.6198728094318415, 'rest': 3.616775044582468}, abs_step_vol63_ZN_bp {'near_roll': 5.431674678201431, 'rest': 5.650028808462506} |
| `dislocation_by_capital` | pressure | Dislocations are larger when arbitrage capital is scarce (Hu, Pan & Wang) | smaller in high_vol | undecided — in high_vol sessions the unscaled fly's 21-session vol 0.57% a year vs 0.44%; mean |z| 1.16 vs 1.30 | vol21_unscaled_pct {'in': 0.5693953766522123, 'out': 0.4416859876913566}, mean_abs_z {'in': 1.1575811375282856, 'out': 1.2976089184207111}, sessions {'in': 373, 'out': 2921} |
| `episodes` | failure:vol_spike | De-leveraging widens dislocations before they close: the episodes sized at the fixed risk unit (5% vol) | any one episode's loss at the fixed size is more than 10% of the book (fails the 10% line) | holds — book troughs at 5% vol, net 1x: F1 (before the series starts), F2 -6.16%, F3 -1.48%, F4 -3.90%, F5 -0.86%; training mean -5.64% a year (not worth a sleeve: True) | month_mean_net1_train_pct -0.472, first_book_session 2012-08-31, F1 {'window': ['2011-08-01', '2011-08-31'], 'book': None, 'note': 'before the first vol-scaled fly return (2011-09-01): nothing to size', 'fly_long_full': None, 'fly_short_full': None, 'max_abs_z': None}, F2 {'window': ['2013-05-01', '2013-07-31'], 'book': {'end_pct': -6.161186932861362, 'trough_pct': -6.161186932861362, 'sessions': 64, 'months_of_mean': None}, 'mean_abs_q': 0.8639153036071953, 'fly_long_full': {'end_pct': -6.134253189497729, 'trough_pct': -6.134253189497729, 'sessions': 64}, 'fly_short_full': {'end_pct': 6.4136393924997925, 'trough_pct': -0.02232097372649733, 'sessions': 64}, 'max_abs_z': 3.8707857785168236}, F3 {'window': ['2014-10-14', '2014-10-17'], 'book': {'end_pct': -0.2686467216831412, 'trough_pct': -1.479313169755736, 'sessions': 4, 'months_of_mean': None}, 'mean_abs_q': 1.0, 'fly_long_full': {'end_pct': -0.2446233566326228, 'trough_pct': -1.4628549328265184, 'sessions': 4}, 'fly_short_full': {'end_pct': 0.22398550531983474, 'trough_pct': 0.22398550531983474, 'sessions': 4}, 'max_abs_z': 2.5430850389959065}, F4 {'window': ['2016-11-08', '2016-12-15'], 'book': {'end_pct': -3.900476386059337, 'trough_pct': -3.900476386059337, 'sessions': 27, 'months_of_mean': None}, 'mean_abs_q': 0.9369832756400724, 'fly_long_full': {'end_pct': -4.495117490916067, 'trough_pct': -4.495117490916067, 'sessions': 27}, 'fly_short_full': {'end_pct': 4.613045683266659, 'trough_pct': -0.31422080724391455, 'sessions': 27}, 'max_abs_z': 4.96925203062508}, F5 {'window': ['2020-03-02', '2020-04-09'], 'book': {'end_pct': 3.9183569388209216, 'trough_pct': -0.8628934956112277, 'sessions': 29, 'months_of_mean': None}, 'mean_abs_q': 0.6369058688235962, 'fly_long_full': {'end_pct': -2.088165252405172, 'trough_pct': -5.703237348141677, 'sessions': 29}, 'fly_short_full': {'end_pct': 1.9243893640258358, 'trough_pct': -1.2367037453594465, 'sessions': 29}, 'max_abs_z': 4.8047695405116375}, worst_episode_loss_pct -6.16, fails_10pct_line False, year_mean_net1_train_pct -5.64, not_worth_a_sleeve True, skew_daily_train 1.38, skew_monthly_train 0.546, worst5_months {'2021-10': -4.559850694770307, '2013-06': -2.8970566208134283, '2014-10': -2.5674064046278504, '2017-02': -2.463302892718127, '2016-11': -2.2959970880512874} |
| `policy_turns_up` | failure:hiking_cycle | A tightening turn moves the shape for a reason that lasts: the book does worse in hiking_cycle | it sizes the failure (training only, 2022 not read) | undecided — no hiking_cycle session in the book's training window | in {'sessions': 0, 'sum_pct': 0.0, 'mean_year_pct': None, 'max_drawdown_pct': None}, out {'sessions': 2353, 'sum_pct': -52.70185659809478, 'mean_year_pct': -5.644227735962551, 'max_drawdown_pct': -42.46655457549817} |
| `policy_turns_down` | failure:rates_falling | An easing turn does the same from the other side: the book does worse in rates_falling | it sizes the failure (training only) | undecided — book net 1x in rates_falling: +5.94% a year over 139 sessions (max drawdown -2.19%), rest -6.37% | in {'sessions': 139, 'sum_pct': 3.2752185150329827, 'mean_year_pct': 5.93780622869289, 'max_drawdown_pct': -2.1880322844011757}, out {'sessions': 2214, 'sum_pct': -55.97707511312776, 'mean_year_pct': -6.371374403120233, 'max_drawdown_pct': -44.292402790966094} |
| `qe_buckets` | failure:qe_expanding | Fed buying by bucket holds a dislocation in place: longer |z| > 1.5 spells and a lower return | it sizes the failure (training only) | undecided — |z| > 1.5 spells: 27 in qe_expanding (mean 12.6 sessions) vs 49 outside (mean 8.8); book -4.30% a year in vs -6.57% out | in {'spells': 27, 'mean_spell_sessions': 12.592592592592593}, out {'spells': 49, 'mean_spell_sessions': 8.795918367346939}, book {'in': {'sessions': 961, 'sum_pct': -16.40181927917902, 'mean_year_pct': -4.300997355206152, 'max_drawdown_pct': -17.37557081614446}, 'out': {'sessions': 1392, 'sum_pct': -36.30003731891575, 'mean_year_pct': -6.571558480148541, 'max_drawdown_pct': -30.755756202590955}} |
| `zero_rates` | failure:zero_rates | At zero rates the 2-year is pinned: ZT's weight near zero in the state | it sizes the failure; a power warning if most training sessions are in it | undecided — 60% of training sessions in zero_rates; ZT weight a -2.44 in vs -1.35 out; book -4.78% a year in vs -6.68% out; power warning: most training sessions are in the state | share_training_sessions 0.6, a_mean {'in': -2.4406907570548215, 'out': -1.3522937968202582}, a_sd {'in': 0.9079573978614314, 'out': 0.18125987290956017}, book {'in': {'sessions': 1285, 'sum_pct': -24.399519852442157, 'mean_year_pct': -4.784964204525622, 'max_drawdown_pct': -23.429647253523456}, 'out': {'sessions': 1068, 'sum_pct': -28.30233674565261, 'mean_year_pct': -6.678079456839381, 'max_drawdown_pct': -28.19407920480417}}, power_warning True |
| `ctd_steps` | failure:not measurable (cheapest-to-deliver switches) | A delivery switch changes a contract's sensitivity in a step: larger steps of a, b around rolls | descriptive; it only shows what can be seen of the unmeasurable condition | undecided — mean |daily step| of a 0.0081 within 5 sessions of a roll vs 0.0086 elsewhere; of b 0.0009 vs 0.0010 (72 roll sessions) | roll_sessions 72, abs_step_a {'near_roll': 0.008140138706655933, 'rest': 0.008635777703667417}, abs_step_b {'near_roll': 0.0009433390719382051, 'rest': 0.001026960817087407}, abs_step_vol63_ZT_bp {'near_roll': 1.3529518958642772, 'rest': 1.3403469271633774}, abs_step_vol63_ZF_bp {'near_roll': 3.6198728094318415, 'rest': 3.616775044582468}, abs_step_vol63_ZN_bp {'near_roll': 5.431674678201431, 'rest': 5.650028808462506} |
<!-- eda-checks:end -->

## 3. Standard panels

- **P1 signal and input audit** (`data/panels.json`, P1):
  - The legs:
    - ZT and ZF come from the `cme_ext` chain, ZN from `cme`.
    - Each has 3,861 sessions from 2010-06-07 to 2025-09-30, with one missing return (the first).
    - 3,860 sessions have all three.
  - Rolls: 61 per leg, by the continuous module's rule. ZT rolled on open interest 46 times and on the deadline 15;
    ZF 42 and 19; ZN 41 and 20.
  - Weights:
    - Averages: $a$ −1.73 (ZT notional per unit of ZF), $b$ −0.36 (ZN), scale $k$ 12.8 (3.7 to 27.6).
    - $a$ was largest at the zero bound: −3.76 in 2013 and −2.64 in 2021, against −0.84 to −1.20 in 2022 to 2025.
  - The three principal components carry 98.3%, 1.6% and **0.14%** of the variance; the fly is the third.
  - pysystemtrade:
    - US10 and US5 from 1993-01-04, US2 from 2000-03-02, all to 2010-05-28 (cut at SL-001).
    - Weekly weights: $a$ −1.11, $b$ −0.39.
  - Auctions counted: 2-year 169, 5-year 168, 10-year 170 (10-year reopenings included).
- **P2 linear relation** (training, per year): the fly's beta to ZN ran from −0.56 (2014) to +0.19 (2021) and to SPY
  from −0.04 to +0.12. `neutrality` has the R² per year.
- **P3 tails** (training, the book net 1x):
  - Skew: daily +1.38 (gross +2.37), monthly +0.55. The book is **positively skewed**, as Duarte, Longstaff & Yu
    found for the swap fly.
  - Worst months: 2021-10 −4.6%, 2013-06 −2.9%, 2014-10 −2.6%.
  - On ZN's worst 10% of days the book averaged −1.4 bp, on its best 10% +0.6 bp; on SPY's worst 10% +0.6 bp.
  - Correlation with ZN 0.01, with SPY −0.04.
  - Maximum drawdown: −42.5% net, −17.0% gross.
- **P4 events, regimes and change over time** (training):
  - Sessions per state in the book's window (2,353 sessions): `vol_spike` 190, `high_vol` 218, `hiking_cycle` 0,
    `rates_falling` 139, `qe_expanding` 961, `zero_rates` 1,285.
  - By year: the gross book lost in 2013, 2014, 2017 and 2018 (−4.1%, −5.6%, −3.3%, −3.3%) and gained in 2019 to 2021
    (+4.9%, +6.2%, +6.0%). Costs were 2.1% (2012) to 10.2% (2019) a year. Net it was negative in every year but 2021
    (+0.1%).
  - The gross book by state, % a year: `high_vol` +10.0 (rest −0.6), `vol_spike` +7.2 (rest −0.2), `rates_falling`
    +14.1 (rest −0.5), `qe_expanding` +1.5 (rest −0.4), `zero_rates` +0.04 (rest +0.73).
  - Episodes: section 4.
- **P6 futures curve:**
  - Mean front-to-next spread at the roll: ZT −0.02 points (mean absolute 0.21), ZF −0.22 (0.43), ZN −0.38 (0.56).
  - `futures_vs_cash`, and the post-hoc free-weight fit: R² 0.16 over 3,576 sessions.
- **P8 redundancy** (112 training months of the book net 1x), correlation with:
  - ZN: 0.20;
  - IDEA-097's futures steepener: −0.01;
  - SPY: −0.16.

  IDEA-049 has no saved return series, so it is not shown.

## 4. Failure conditions

| condition | proxy | what the data show |
|---|---|---|
| de-leveraging widens dislocations | `vol_spike` | `episodes`: book troughs at 5% vol, net 1x: F2 (taper, 2013-05 to 07) −6.2%, F3 (flash rally) −1.5%, F4 (election) −3.9%, F5 (dash for cash) −0.9%, ending +3.9%. F1 is before the series. **No episode crosses the 10% line.** But the training mean is −5.64% a year, so **not worth a sleeve** at any size |
| a tightening turn | `hiking_cycle` | never on in the book's training window (2015-2018 hikes were 25 bp a quarter). The three worst gross legs (section 9) were all repricings of the policy path at the zero bound, which a realised-rate proxy cannot see |
| an easing turn | `rates_falling` | the opposite of the failure: the book earned +5.9% a year net in 139 sessions, against −6.4% in the rest |
| Fed buying by bucket | `qe_expanding` | \|z\| > 1.5 spells lasted longer in QE (12.6 sessions against 8.8), but the book lost less there (−4.3% against −6.6% a year) |
| zero rates | `zero_rates` | **power warning**: 60% of training sessions. ZT's weight was *larger* in the state (−2.44 against −1.35) and less stable (sd 0.91 against 0.18): with the 2-year pinned, the hedge leans on it more, not less |
| cheapest-to-deliver switches | not measurable | the daily steps of $a$, $b$ and of each leg's 63-session volatility were no larger within 5 sessions of a roll (\|Δa\| 0.0081 against 0.0086) |

## 5. Spec choices

None: the recommendation is close (section 8). Section 9's scope comparison shows the neighbours of each choice the
plan fixed: z window, factor window, rebalancing, a no-trade band, and leaving out the zero bound. None earns a gross
return with t above 0.6.

## 6. Economic case

The fly mean-reverts a little (VR(60) 0.75), but the 252-session z does not pick it up before costs (P7-1 t 0.35;
the slope is negative at 20 and 60 sessions). A three-leg position scaled to 5% volatility then pays 6% a year to
trade it, as first printed (the spread is counted twice in every cost on this page, see the correction in section 8). An informed sceptic would say that a futures fly neutral to level and slope is mostly delivery-basis
noise, and that a retail-size account cannot harvest curvature pressure across three futures legs. The data agree on
both points: free weights on cash yields explain only 16% of the fly, and costs are many times the gross return (first printed as 6.0% against 0.34% a year, eighteen times; roughly a third lower with the spread counted once, which changes nothing here).

## 7. Predictive looks

Predictive looks: 3

| look | question | statistic (training) | ledger |
|---|---|---|---|
| P7-1 | −z (252 sessions) predicts the next 5 sessions of the daily CME fly | slope +0.000077, NW t 0.35 (lag 5), 2,349 sessions, p 0.36, BH 0.58 (family `rates_curve`) | row 85 |
| P7-2 | the same on the weekly pysystemtrade fly, one week skipped | slope +0.000109, NW t 0.32 (lag 2), 247 weeks, p 0.38, BH 0.56 | row 86 |
| P7-3 | the fixed daily book earns a positive mean monthly return net of 1x | mean −0.47% a month, NW t −4.51, 112 months, p 1.00, BH 1.00 | row 87 |

Detail (`data/p7_detail.json`, shown, not judged):
- **P7-3:**
  - The book: gross +0.03% a month (t 0.25); net 2x −0.97%.
  - Halves, net 1x: −0.50% (to 2016-06) and −0.45%. Halves, gross: −0.14% and +0.14%.
  - Without F5: −0.51%.
  - Cost +0.50% a month. Turnover about 246 times the book a year, mean |q| 0.58.
- **P7-1:**
  - By half: t −0.48 to 2016-06, t +1.94 from 2016-07.
  - By horizon: t +0.54 at 1 session, +0.34 at 5, −0.06 at 20, −0.73 at 60.

Clock: each look reads data that ended by 2021-12-31 (DX52); P7-2's data end on 2010-05-28 (SL-001).

## 8. Conclusion

Recommendation: close
Reason: The fly mean-reverts a little (VR(60) 0.75), but fading its z earned nothing before costs (P7-1 t 0.35, weekly P7-2 t 0.32, gross book +0.03% a month) and lost 0.47% a month after them (P7-3 t −4.51). The high costs (printed as 6% a year with the spread counted twice, see the correction below) come from scaling a component that carries 0.14% of the legs' variance to 5% volatility, and the futures fly is mostly not the cash curve's curvature (correlation 0.24).
Concluded: 2026-12-21
Lead decision: close (lead, 2026-12-21). Checked from the committed book series (data/book_daily.csv.gz, 2012-08-31 to 2021-12-31): gross +0.029% a month (t 0.27), net of 1x costs −0.466% a month (t −4.65), 113 months (one more than P7-3's 112: the first, partial month is in; that is why t is −4.65 here and −4.51 there), gross volatility 3.9% a year against costs of 6.0% a year; the same verdict as P7-3. The section 9 stress-only fade (high_vol, 218 sessions) is a post hoc reading of the same training sessions and is not carded now: it would need its own card, tested on stress episodes outside these, and the gross edge must first clear costs that are larger than the book's whole volatility.

Plan §6 close triggers met: P7-1's t < 1.0; P7-3's mean ≤ 0 net of 1x costs; §4 "not worth a sleeve". `neutrality`
was not refuted (undecided), and no episode crossed the 10% line.

*Correction, 2026-12-23: the cost model charges a full tick per contract and calls it half a tick (`HALF_TICK` in
`flydata.py` equals `tick_size` in `contracts.yaml`; for ZT it is right only before its tick was halved in 2019). Every cost
and net figure on this page is therefore too large: with real half ticks the costs are roughly a third lower (the
exact share depends on ZT's older, larger tick), about as large as the book's own volatility, and the book still loses. The close stands on the
gross result, about zero before any cost. The stress-only version was set aside partly on this cost, so that sentence has to be
read again.*

## 9. Failure review

### Where it failed

The **returns** link, first before costs. P7-1's slope of the next 5 sessions on −z had t 0.35 over 2,349 training
sessions, against the plan's spec line of t ≥ 2.0. Then after costs: P7-3's mean was −0.47% a month (t −4.51)
against the line of a positive mean with t ≥ 1.65. The book is therefore not worth a sleeve: −5.64% a year at the
fixed 5% volatility, against the 0.5% line.

The trace link failed as well: the futures fly is not the cash curvature (correlation 0.24, against the 0.3 line).

What decided it: there is no gross edge to pay for the costs, and the costs are large.

### Why, in the data

Case by case: the three worst 21-session legs of the gross book (event study, `data/events.json`; pages in the
git-ignored `data/event_studies/idea109/`). The net book has a single drawdown stretch, 2012-08 to 2021-02 (−42.5%),
which is the cost bleed.

| leg | the book (gross / cost) | the fly's own move | z | state | what happened |
|---|---|---|---|---|---|
| 2013-05-21 to 2013-06-19 | −4.0% / 0.7% | −4.4% (long belly) | −1.35 → −3.87 | zero rates, QE | the taper tantrum: the 5-year sector cheapened and kept cheapening; the book was long the belly (mean q +0.92) the whole way |
| 2014-09-17 to 2014-10-15 | −4.0% / 0.2% | −4.4% | −1.44 → −2.54 | zero rates, 19% vol_spike | the September repricing of the first hike, then 15 October: again long a belly that kept cheapening |
| 2021-10-04 to 2021-11-01 | −4.6% / 0.4% | +6.4% | +0.40 → +3.34 | zero rates, QE | the market priced 2022 hikes into the front end; the book faded the move (mean q −0.79) as it ran to z 3.3 |

All three are repricings of the policy path while the funds rate sat at zero. The fly trended for a month, which a
fade at the 252-session z loses on.

Across the sample:
- The gross book earned +10% a year in `high_vol` (218 sessions), +7% in `vol_spike` (190) and +14% in
  `rates_falling` (139). It earned −0.6% outside `high_vol`. In stress, dislocations closed. In calm repricings, they ran on.
- The cost side: the fly's own volatility is 0.4% a year (third component, 0.14% of the variance), so $k$ averaged
  12.8. Daily changes in $k$, $a$, $b$ and $q$ turned over about 246 times the book a year, at 6.0% a year.
- The weekly sample says the same with much older data (P7-2 t 0.32), so this is not a feature of 2012-2021 alone.

### Scope comparison

Training months from 2012-09, monthly means; each row changes one choice the plan fixed (post hoc, descriptive, train
sandbox DX136; adds no look, decides nothing; `data/panels.json` "scope"):

| choice | alternative | gross / month | t | net 1x / month | t | cost % a year | turnover a year |
|---|---|---|---|---|---|---|---|
| z window | **252 sessions (the plan)** | **+0.03%** | 0.25 | **−0.47%** | −4.51 | 6.0 | 246 |
| z window | 63 | +0.03% | 0.32 | −0.88% | −9.00 | 10.9 | 500 |
| z window | 126 | +0.00% | 0.03 | −0.66% | −6.35 | 8.0 | 347 |
| z window | 504 | +0.00% | 0.01 | −0.39% | −3.40 | 4.7 | 179 |
| factor window | 126 | −0.02% | −0.20 | −0.51% | −5.80 | 6.0 | 233 |
| factor window | 504 | +0.05% | 0.49 | −0.40% | −4.34 | 5.4 | 221 |
| rebalancing | weekly | +0.04% | 0.42 | −0.24% | −2.40 | 3.4 | 116 |
| rebalancing | weekly, no-trade band 0.25 | +0.03% | 0.23 | −0.22% | −2.16 | 3.0 | 89 |
| both | z 63, weekly, band 0.25 | +0.05% | 0.53 | −0.33% | −3.71 | 4.6 | 183 |
| sample | outside `zero_rates` | +0.06% | 0.39 | −0.54% | −3.91 | 7.4 | 315 |

No row earns a gross return with t above 0.6. Slower trading cuts the cost by half and still loses. Leaving out the
zero bound does not help.

### What to add

1. **Fade the fly only in stress** (role `conditioner`, family `rates_curve`; a new card, derived after results).
   - Mechanism: when arbitrage capital is scarce (`high_vol`), curvature dislocations open and close within weeks. In
     calm repricings of the policy path they trend.
   - What it changes: the fly is held only in `high_vol` or `vol_spike` sessions, rebalanced weekly.
   - Who pays: the forced sellers in the dash for cash and similar unwinds, who pay the arbitrageurs' price for
     balance sheet (Hu, Pan & Wang).
   - Data: in the lake.
   - Caveats: the gross +10% a year rests on 218 sessions, and costs are not yet netted in that state. It must be
     tested on its own windows; 2022 to 2024 holds the 2022 and 2023 stress months unseen.
2. **Trade the curvature in cash, or with the cash fly's own weights** (role `alpha`, family `rates_curve`).
   - Mechanism: the clientele pressure the card describes is in cash bonds (on-the-run 5-year notes after auctions).
     The futures fly measures it through three delivery options.
   - Data: daily cash yields exist (FRED DGS2/5/10), but a traded cash fly needs repo and bond-level prices we do not
     have. This is a `blocked by:` data line, not a test.
3. **No parameter left to try for the always-on futures fly.** The scope table covers the z window, the factor window
   and the rebalancing; costs eat everything at every neighbour.
