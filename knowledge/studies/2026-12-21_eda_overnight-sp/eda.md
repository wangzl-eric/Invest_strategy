# EDA — IDEA-113 hold the S&P 500 only overnight, from the close to the next open

*2026-12-22 · researcher bond-state (G231) · SPY read to 2025-09-30; P7 looks to 2021-12-31 · plan: [eda_plan.md](eda_plan.md) (committed 8135d085 before any data run; §3a amended 0edf8cc7 on the lead's word, before any return was read) · owner page: [2026-12-22_IDEA-113_只隔夜持有标普_数据探索.html](2026-12-22_IDEA-113_只隔夜持有标普_数据探索.html)*

## 1. Economic logic

The card: two payers make the S&P earn its return overnight. Holders who will not carry stocks through the closed
market pay a premium for gap risk, and attention-driven buying at the open and selling into the close push the open
up and the day down. Holding SPY only from the close to the next open, at the all-day hold's volatility, should beat
the all-day hold net of two auction fills a day.

What the data say: the night did beat the day in SPY, by a wide margin in the 1990s (night +20.2% a year, day
+0.3%), less in the 2000s (+5.0% against −3.5%) and little since (+10.0% against +5.4% in 2010 to 2021). None of the
named payers leaves the trace the card expected. The nights after volatile stretches, after attention-drawing days
and after selloffs earn less, not more. And at the all-day hold's volatility the book needs about 1.8 times leverage,
so two fills a day cost 4 to 5% a year even at 0.5 bp a side.

## 2. Implications: results

*How to read the line on failure conditions below (note, 2026-12-23): "refuted" means the row's own line was crossed, and
some rows were asked the other way round. `gap_crashes` was refuted because the overnight book did lose more than the line: this failure is in the data.*

> Which day: `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Chain links refuted:** gap_risk_paid (who), attention_at_open (pressure), close_selling (pressure).
> **Failure rows refuted by their own line (read each row for which way it was asked):** gap_crashes (vol_spike).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `night_and_day` | who | Most of the S&P's return comes overnight | day mean above overnight mean in 1993 to 2009 | holds — a year, simple means: 1993-1999 night +20.2% day +0.3%; 2000-2009 night +5.0% day -3.5%; 2010-2019 night +8.7% day +5.0%; 2020-2025-09 night +8.7% day +7.7%; 1993-2009 night +11.2%, day -1.9%; night above day in 70% of years | 1993-1999 {'night_pct_yr': 20.17248748245295, 'day_pct_yr': 0.3466223727330661, 'night_vol': 7.8666203796141305, 'day_vol': 14.040896175323718}, 2000-2009 {'night_pct_yr': 4.95671376320523, 'day_pct_yr': -3.486410233325523, 'night_vol': 11.670329856459217, 'day_vol': 19.00682338775948}, 2010-2019 {'night_pct_yr': 8.650014216393796, 'day_pct_yr': 5.025096254795383, 'night_vol': 8.930272943914632, 'day_vol': 11.398567331518564}, 2020-2025-09 {'night_pct_yr': 8.659841751355739, 'day_pct_yr': 7.668022468762986, 'night_vol': 13.868028718798994, 'day_vol': 15.431116599574604}, 1993-2009 {'night_pct_yr': 11.193681545355808, 'day_pct_yr': -1.91524459212788}, years_night_above_day 0.697 |
| `gap_risk_paid` | who | The overnight return is a premium for gap risk | lower in the top fifth of trailing overnight volatility than the bottom | **refuted** — night mean a year by fifth of trailing overnight vol, low to high: +9.9%, +8.5%, +10.5%, +14.7%, +6.0%; per unit of night sd: +0.136, +0.077, +0.071, +0.089, +0.022 | by_fifth_pct_yr [9.878992757380448, 8.483331258402, 10.526117528933021, 14.726720185281378, 6.035823524751528], per_sd [0.13626484481077047, 0.07697132218820799, 0.07090968473409623, 0.0889299054390644, 0.021830106331724934] |
| `attention_at_open` | pressure | Buying at the open after attention-drawing days lifts the night and costs the day | night lower after them | **refuted** — after the top tenth of days by |r^A| (823): night +2.4 bp vs +4.1, day +7.8 vs -0.0; by volume: night +3.2 vs +4.0, day +0.3 vs +0.8 | abs_return {'night_after_bp': 2.421176955158295, 'night_rest_bp': 4.127235868735524, 'day_after_bp': 7.849264436327235, 'day_rest_bp': -0.03894060651993518, 'n': 823}, volume {'night_after_bp': 3.2009966077360854, 'night_rest_bp': 4.039702078714121, 'day_after_bp': 0.329816730133787, 'day_rest_bp': 0.7970149381133058, 'n': 816}, night_gap_by_decade_bp {'1993-1999': 0.6672417483407982, '2000-2009': 3.9646524916406234, '2010-2019': 0.2682025481420938, '2020-2025-09': -15.998317124071782} |
| `close_selling` | pressure | Dealers who absorb selling into the close are paid overnight, more after selloffs | lower after selloffs in most decades | **refuted** — next night after the bottom vs top tenth of day returns, and Spearman: 1993-1999 +7.3 vs +12.6 bp (-0.02); 2000-2009 +0.9 vs +1.5 bp (-0.05); 2010-2019 +6.2 vs +7.1 bp (-0.03); 2020-2025-09 +0.5 vs -16.1 bp (-0.02) | 1993-1999 {'after_selloff_bp': 7.251229949778606, 'after_rally_bp': 12.559462392538887, 'spearman': -0.015985472895270893}, 2000-2009 {'after_selloff_bp': 0.8657888886418186, 'after_rally_bp': 1.4692204437208707, 'spearman': -0.04667288789620282}, 2010-2019 {'after_selloff_bp': 6.21080001463322, 'after_rally_bp': 7.117236316617829, 'spearman': -0.0311125316560776}, 2020-2025-09 {'after_selloff_bp': 0.4654567448898625, 'after_rally_bp': -16.063232707634196, 'spearman': -0.017461467881656003} |
| `open_print_quality` | trace | The open prices are real prints (rule amended in plan §3a, 2026-12-22) | over 1% of a year's sessions with a missing open or an open outside the day's range (that year dropped) | holds — no year dropped (opens outside the range 0, missing 0); opens equal to the previous close, observed vs expected from the tick: 1993 14.2% vs 10.5% (tick 1/32); years flagged above twice the expected share: [1994, 1996, 2001, 2006, 2007, 2016, 2017, 2024] | years {1993: {'sessions': 232.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 33.0, 'tick': '1/32', 'sd_gap_dollars': 0.11870346275257644, 'observed_share': 0.14224137931034483, 'expected_share': 0.10530442592104323, 'dropped': 0.0, 'flagged': 0.0}, 1994: {'sessions': 252.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 24.0, 'tick': '1/64', 'sd_gap_dollars': 0.1636205366724712, 'observed_share': 0.09523809523809523, 'expected_share': 0.0381981389812392, 'dropped': 0.0, 'flagged': 1.0}, 1995: {'sessions': 252.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 12.0, 'tick': '1/64', 'sd_gap_dollars': 0.15319180794798015, 'observed_share': 0.047619047619047616, 'expected_share': 0.0407985262640306, 'dropped': 0.0, 'flagged': 0.0}, 1996: {'sessions': 254.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 10.0, 'tick': '1/64', 'sd_gap_dollars': 0.33297068501181687, 'observed_share': 0.03937007874015748, 'expected_share': 0.018770421185210922, 'dropped': 0.0, 'flagged': 1.0}, 1997: {'sessions': 253.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 10.0, 'tick': '1/32', 'sd_gap_dollars': 0.5381968430115807, 'observed_share': 0.039525691699604744, 'expected_share': 0.023225702941797134, 'dropped': 0.0, 'flagged': 0.0}, 1998: {'sessions': 252.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 5.0, 'tick': '1/32', 'sd_gap_dollars': 0.7379478931173256, 'observed_share': 0.01984126984126984, 'expected_share': 0.016938865354294924, 'dropped': 0.0, 'flagged': 0.0}, 1999: {'sessions': 252.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 3.0, 'tick': '1/32', 'sd_gap_dollars': 0.764369200145877, 'observed_share': 0.011904761904761904, 'expected_share': 0.016353353847348144, 'dropped': 0.0, 'flagged': 0.0}, 2000: {'sessions': 252.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 4.0, 'tick': '1/32', 'sd_gap_dollars': 0.9540571246283921, 'observed_share': 0.015873015873015872, 'expected_share': 0.013101940834904183, 'dropped': 0.0, 'flagged': 0.0}, 2001: {'sessions': 248.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 3.0, 'tick': '1 cent', 'sd_gap_dollars': 0.9900026327223629, 'observed_share': 0.012096774193548387, 'expected_share': 0.004040393295723451, 'dropped': 0.0, 'flagged': 1.0}, 2002: {'sessions': 252.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 2.0, 'tick': '1 cent', 'sd_gap_dollars': 0.7105764868717117, 'observed_share': 0.007936507936507936, 'expected_share': 0.005629232143058746, 'dropped': 0.0, 'flagged': 0.0}, 2003: {'sessions': 252.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 3.0, 'tick': '1 cent', 'sd_gap_dollars': 0.4659462829424625, 'observed_share': 0.011904761904761904, 'expected_share': 0.008584680566051306, 'dropped': 0.0, 'flagged': 0.0}, 2004: {'sessions': 252.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 1.0, 'tick': '1 cent', 'sd_gap_dollars': 0.3717213797203372, 'observed_share': 0.003968253968253968, 'expected_share': 0.010760747748782653, 'dropped': 0.0, 'flagged': 0.0}, 2005: {'sessions': 252.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 0.0, 'tick': '1 cent', 'sd_gap_dollars': 0.2870166542376717, 'observed_share': 0.0, 'expected_share': 0.013936473514487053, 'dropped': 0.0, 'flagged': 0.0}, 2006: {'sessions': 251.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 8.0, 'tick': '1 cent', 'sd_gap_dollars': 0.33822939247180034, 'observed_share': 0.03187250996015936, 'expected_share': 0.011826293305758451, 'dropped': 0.0, 'flagged': 1.0}, 2007: {'sessions': 251.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 4.0, 'tick': '1 cent', 'sd_gap_dollars': 0.721459840946549, 'observed_share': 0.01593625498007968, 'expected_share': 0.005544314143323674, 'dropped': 0.0, 'flagged': 1.0}, 2008: {'sessions': 253.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 1.0, 'tick': '1 cent', 'sd_gap_dollars': 1.4767719538377484, 'observed_share': 0.003952569169960474, 'expected_share': 0.002708610486273818, 'dropped': 0.0, 'flagged': 0.0}, 2009: {'sessions': 252.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 0.0, 'tick': '1 cent', 'sd_gap_dollars': 0.8197592763465621, 'observed_share': 0.0, 'expected_share': 0.004879481227497518, 'dropped': 0.0, 'flagged': 0.0}, 2010: {'sessions': 252.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 1.0, 'tick': '1 cent', 'sd_gap_dollars': 0.7753548547160883, 'observed_share': 0.003968253968253968, 'expected_share': 0.005158928167754467, 'dropped': 0.0, 'flagged': 0.0}, 2011: {'sessions': 252.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 2.0, 'tick': '1 cent', 'sd_gap_dollars': 1.0779354514999702, 'observed_share': 0.007936507936507936, 'expected_share': 0.003710797334324532, 'dropped': 0.0, 'flagged': 0.0}, 2012: {'sessions': 250.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 0.0, 'tick': '1 cent', 'sd_gap_dollars': 0.7088527805825965, 'observed_share': 0.0, 'expected_share': 0.00564292065936802, 'dropped': 0.0, 'flagged': 0.0}, 2013: {'sessions': 252.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 2.0, 'tick': '1 cent', 'sd_gap_dollars': 0.6653956229248562, 'observed_share': 0.007936507936507936, 'expected_share': 0.006011461245292448, 'dropped': 0.0, 'flagged': 0.0}, 2014: {'sessions': 252.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 2.0, 'tick': '1 cent', 'sd_gap_dollars': 0.7540916464916062, 'observed_share': 0.007936507936507936, 'expected_share': 0.005304395054115646, 'dropped': 0.0, 'flagged': 0.0}, 2015: {'sessions': 252.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 1.0, 'tick': '1 cent', 'sd_gap_dollars': 1.3296932664939396, 'observed_share': 0.003968253968253968, 'expected_share': 0.0030082125711194847, 'dropped': 0.0, 'flagged': 0.0}, 2016: {'sessions': 252.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 10.0, 'tick': '1 cent', 'sd_gap_dollars': 1.103286414411866, 'observed_share': 0.03968253968253968, 'expected_share': 0.003625531818165548, 'dropped': 0.0, 'flagged': 1.0}, 2017: {'sessions': 251.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 13.0, 'tick': '1 cent', 'sd_gap_dollars': 0.6254484661177072, 'observed_share': 0.05179282868525897, 'expected_share': 0.006395410999772464, 'dropped': 0.0, 'flagged': 1.0}, 2018: {'sessions': 251.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 0.0, 'tick': '1 cent', 'sd_gap_dollars': 1.4252036000821628, 'observed_share': 0.0, 'expected_share': 0.002806616542204496, 'dropped': 0.0, 'flagged': 0.0}, 2019: {'sessions': 252.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 1.0, 'tick': '1 cent', 'sd_gap_dollars': 1.4230110579293753, 'observed_share': 0.003968253968253968, 'expected_share': 0.00281094091132391, 'dropped': 0.0, 'flagged': 0.0}, 2020: {'sessions': 253.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 0.0, 'tick': '1 cent', 'sd_gap_dollars': 4.416174088167057, 'observed_share': 0.0, 'expected_share': 0.0009057613943974317, 'dropped': 0.0, 'flagged': 0.0}, 2021: {'sessions': 252.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 0.0, 'tick': '1 cent', 'sd_gap_dollars': 2.0119856889062326, 'observed_share': 0.0, 'expected_share': 0.0019880857115710912, 'dropped': 0.0, 'flagged': 0.0}, 2022: {'sessions': 251.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 0.0, 'tick': '1 cent', 'sd_gap_dollars': 3.4667569345463116, 'observed_share': 0.0, 'expected_share': 0.0011538161098460379, 'dropped': 0.0, 'flagged': 0.0}, 2023: {'sessions': 250.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 1.0, 'tick': '1 cent', 'sd_gap_dollars': 2.00667350622115, 'observed_share': 0.004, 'expected_share': 0.0019933486875663028, 'dropped': 0.0, 'flagged': 0.0}, 2024: {'sessions': 252.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 3.0, 'tick': '1 cent', 'sd_gap_dollars': 2.85562300648531, 'observed_share': 0.011904761904761904, 'expected_share': 0.001400745123188787, 'dropped': 0.0, 'flagged': 1.0}, 2025: {'sessions': 186.0, 'outside': 0.0, 'missing': 0.0, 'equal_prev_close': 0.0, 'tick': '1 cent', 'sd_gap_dollars': 4.541057482136369, 'observed_share': 0.0, 'expected_share': 0.0008808520957365583, 'dropped': 0.0, 'flagged': 0.0}}, dropped [], flagged [1994, 1996, 2001, 2006, 2007, 2016, 2017, 2024] |
| `es_check` | trace | The SPY split is not a vendor artefact | correlation under 0.8 overnight | holds — ES vs SPY, 2,854 sessions 2010-06-08 to 2021-12-31: overnight correlation 1.00, day 1.00; mean gap SPY minus ES night +0.30 bp, day -0.02 bp (ES's night starts at the 16:00 day-session close, SPY's at its close; ES's day ends 16:00) | corr_night 0.997, corr_day 0.997, gap_night_bp 0.3, gap_day_bp -0.0181, n 2854 |
| `gap_crashes` | failure:vol_spike | Gap risk is realised: nights of crashes | any episode's loss at the equal-vol weight above 10% of the book and above the all-day hold's loss | **refuted** — episodes, overnight book (equal vol, net 1x) vs all-day hold: G1 -4.3% vs -3.1% (w 1.97); G2 -23.1% vs -10.2% (w 1.55); G3 -25.1% vs -34.2% (w 1.73); G4 -1.9% vs -8.7% (w 1.77); G5 -3.5% vs -6.7% (w 1.50); G6 -3.2% vs -7.3% (w 1.79); G7 -38.3% vs -33.5% (w 1.38); failing the 10% line beyond the hold: ['G2', 'G7'] | G1 {'night_pct': -4.332103238574079, 'hold_pct': -3.144971440597889, 'w_mean': 1.970494073739774, 'sessions': 6}, G2 {'night_pct': -23.126526939744473, 'hold_pct': -10.23771772423551, 'w_mean': 1.5537177168508522, 'sessions': 6}, G3 {'night_pct': -25.066457044136747, 'hold_pct': -34.22487631849206, 'w_mean': 1.7273524721471498, 'sessions': 41}, G4 {'night_pct': -1.9145194304507225, 'hold_pct': -8.669352222258272, 'w_mean': 1.7723355697744978, 'sessions': 10}, G5 {'night_pct': -3.5039196100391723, 'hold_pct': -6.654082030531508, 'w_mean': 1.5024182211170294, 'sessions': 5}, G6 {'night_pct': -3.1729346057105907, 'hold_pct': -7.275340388243606, 'w_mean': 1.789601422860375, 'sessions': 7}, G7 {'night_pct': -38.31216263124952, 'hold_pct': -33.4702089587324, 'w_mean': 1.3848304134219633, 'sessions': 22}, fail ['G2', 'G7'] |
| `bear_nights` | failure:equity_bear | In a long fall the nights stop paying | (it sizes the failure) | undecided — sessions starting in equity_bear (538): edge net 1x -38.4% a year (book -23.8%, hold +14.5%); rest (6681): +3.8% (book +13.0%, hold +9.3%) | in {'sessions': 538, 'edge_1x_pct_yr': -38.36827026032675, 'night_1x_pct_yr': -23.81884301813195, 'hold_pct_yr': 14.549427242194811}, out {'sessions': 6681, 'edge_1x_pct_yr': 3.7631900200057777, 'night_1x_pct_yr': 13.027327776510129, 'hold_pct_yr': 9.264137756504352} |
| `crowded_now` | failure:post_2021 | Published and traded, the overnight premium shrinks | (descriptive) | undecided — 2022-01 to 2025-09 against 1993 to 2021: night +4.4% vs +10.7% a year, day +7.8% vs +1.1%; edge net 1x -12.1% vs +0.6%, at the 2 bp floor -24.8% vs -13.0% (descriptive, no look) | night_pct_yr {'pre': 10.68445568964191, 'post': 4.431125895685731}, day_pct_yr {'pre': 1.1260545771340058, 'post': 7.829540665647439}, edge_1x_pct_yr {'pre': 0.6233194519466432, 'post': -12.144048264585425}, edge_floor_pct_yr {'pre': -13.007622415510776, 'post': -24.794105039813964} |
| `retail_attention` | failure:not measurable (who buys at the open) | If the payer is the attention-driven buyer, the night pays only while attention lasts | (descriptive) | undecided — after the top tenth of |r^A| days, night and day minus the rest, by decade: 1993-1999 night +0.7 bp, day +23.6 bp; 2000-2009 night +4.0 bp, day +9.3 bp; 2010-2019 night +0.3 bp, day +5.9 bp; 2020-2025-09 night -16.0 bp, day -3.9 bp | 1993-1999 {'night_gap_bp': 0.6672417483407982, 'day_gap_bp': 23.552652590820376}, 2000-2009 {'night_gap_bp': 3.9646524916406234, 'day_gap_bp': 9.324232991681361}, 2010-2019 {'night_gap_bp': 0.2682025481420938, 'day_gap_bp': 5.907276233545219}, 2020-2025-09 {'night_gap_bp': -15.998317124071782, 'day_gap_bp': -3.8874602060372787} |

*Post hoc (added after the plan; not primary evidence):*

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `closing_imbalance` | failure:not measurable (closing imbalance) | If the closing order imbalance is small, dealers need little pay and the night stops paying (plan §3b, post hoc) | (descriptive; repeats close_selling) | undecided — no imbalance data in the lake; the only trace, the next night after the bottom vs top tenth of day returns: 1993-1999 +7.3 vs +12.6 bp; 2000-2009 +0.9 vs +1.5 bp; 2010-2019 +6.2 vs +7.1 bp; 2020-2025-09 +0.5 vs -16.1 bp (lower after selloffs in every decade: no sign that dealers absorbing selling are paid) | 1993-1999 {'after_selloff_bp': 7.251229949778606, 'after_rally_bp': 12.559462392538887, 'spearman': -0.015985472895270893}, 2000-2009 {'after_selloff_bp': 0.8657888886418186, 'after_rally_bp': 1.4692204437208707, 'spearman': -0.04667288789620282}, 2010-2019 {'after_selloff_bp': 6.21080001463322, 'after_rally_bp': 7.117236316617829, 'spearman': -0.0311125316560776}, 2020-2025-09 {'after_selloff_bp': 0.4654567448898625, 'after_rally_bp': -16.063232707634196, 'spearman': -0.017461467881656003} |
<!-- eda-checks:end -->

Notes on the table:
- `open_print_quality` (amended rule, plan §3a): no year is dropped. Opens equal to the previous close are within
  about twice the share the tick would give in most years: 1993 14.2% observed against 10.5% expected at a 1/32-dollar
  tick. Flagged above twice the expected share: 1994, 1996, 2001, 2006, 2007, 2016, 2017 and 2024. 2016 and 2017
  stand out (4.0% and 5.2% against about 0.5%): 23 sessions whose night is set to zero. That biases the test against
  the night (plan §3a). The ES check, from another vendor, matches SPY's night at a correlation of 0.997 over
  2010-06 to 2021.
- `closing_imbalance` (post hoc, plan §3b): the thesis names five failure conditions and the committed plan tested
  four. The gate found the missing one after the run. The row repeats `close_selling` as the only trace of the
  closing imbalance, reads no new data and decides nothing. The research lead may revert it.
- `gap_crashes`: G2 (the reopening after 11 September 2001, w 1.55) lost 23.1% against the hold's 10.2%. G7 (Covid,
  w 1.38) lost 38.3% against 33.5%. Both fail the 10% line beyond the hold.

## 3. Standard panels

All in `data/panels.json` (`run_panels.py`).

- **P1 signal and input audit:**
  - 8,222 sessions from 1993-02-02 to 2025-09-30. Three to five dividend sessions a year. The identity
    $(1+r^N)(1+r^D) = 1+r^A$ holds to 0.03% at worst (rounding of the dividend).
  - The equal-volatility weight $w$ averages 1.80 in training (1.9 before 2010, 1.7 after) and sits at the cap of 2 on 40% of sessions: the
    night is much calmer than the whole day.
  - Opens: see `open_print_quality`.
- **P2 linear relation:** the book's beta to SPY's all-day return on the same session is 0.56, and −0.07 to the next
  session's return.
- **P3 tails:** the worst nights are 2020-03-16 (−10.4%), 2008-10-24 (−8.3%) and 2001-09-17 (−8.2%, after the
  closure). The worst days are 2008-10-09 (−9.0%) and 2008-10-15 (−7.6%). Skew: night −1.26, day +0.10, all day
  −0.01. Over training (1993-05 to 2021-12) the book net of 1x earned 10.3% a year in excess of cash, with vol 18.6%
  and largest fall −60.5%. The hold earned 9.7%, with vol 18.8% and largest fall −60.1%.
- **P4 events, regimes and change over time:** sessions in each state in training (7,219): `vol_spike` 403,
  `equity_bear` 538, `post_2021` 251 (the proxy turns on in 2021). The edge by year is on the page (figure 3).
- **P8 redundancy:** the monthly edge (net 1x) correlates −0.43 with SPY's excess return, −0.08 with the recorded
  base book M-010 (196 months), and +0.21 with the month's change in VIX. It is not a short-volatility return: it
  does better in months when VIX rises, because the all-day hold does worse.

## 4. Failure conditions

- `vol_spike` (gap crashes): fails the 10% line beyond the hold in 2001 and 2020. In 2008 (G3) the book lost 25.1%
  against the hold's 34.2%; in 2011, 2015 and 2018 it lost less than the hold.
- `equity_bear`: in sessions that start in a bear market the edge is −38.4% a year (the book −23.8%, the hold
  +14.5%). Rebounds come in the day session; outside the state the edge is +3.8% a year.
- `post_2021` (crowded now, descriptive): 2022-01 to 2025-09 the night earned 4.4% a year against the day's 7.8%,
  and the edge was −12.1% a year at 1x. This matches the published fade in futures.
- Who buys at the open (not measurable): the night after the top tenth of days by |r^A| is no higher in any decade
  (+0.7, +4.0, +0.3 and −16.0 bp against the rest). The day after them is higher.

## 5. Spec choices

No spec is written (see 8). A spec would also need two owner decisions the card names: a close fill in the review
engine, and an auction fill costed below the screen's 2 bp floor. The lead puts them to the owner only if an EDA
recommends a spec; this one does not.

## 6. Economic case

The trace the card rests on, the S&P earning its return overnight, is real in SPY's history, but it is a 1990s
fact more than a standing premium. Neither named payer shows. Gap risk is not paid: the nights after the most
volatile stretches earn the least per unit of risk. Attention and closing pressure point the wrong way: the nights
after big days and after selloffs earn less. What is left is a gross edge that has shrunk from 12.8% a year in the
1990s to 5.6% in the 2000s and 0.5% in 2010 to 2021. The book has to run at about 1.8 times leverage and trade
twice a day, and that takes almost all of the edge in 2000 to 2009 and more than all of it from 2010. An informed sceptic would call the overnight drift a
fact of the past with no named payer today. The sign the thesis predicts is positive; it was positive in the
window not read before, and negative in the seen one.

## 7. Predictive looks

Predictive looks: 2

Both through `run_look`, training only, family `flow_positioning`, evidence `novel`. The statistic is the monthly
mean of the edge with a Newey-West $t$ at lag 1. No year was dropped (plan §3a).

| look | window | mean edge a month, net 0.5 bp a side | one-sided p / BH within family | ledger |
|---|---|---|---|---|
| P7-1 | 1993-05 to 2009-12 (not read before) | +0.310%, NW t 0.91, 200 months | 0.182 / 0.216 | row 90 |
| P7-2 | 2010-01 to 2021-12 (seen) | −0.307%, NW t −1.05, 144 months | 0.852 / 0.923 | row 91 |

Detail (shown, not judged; `data/p7_detail.json`). Each figure is a year's worth of the monthly mean, with its t:

| | P7-1 | P7-2 |
|---|---|---|
| gross | +8.5% (2.07) | +0.5% (0.15) |
| net 0.5 bp a side | +3.7% (0.91) | −3.7% (−1.05) |
| at the 2 bp floor | −10.6% (−2.61) | −16.3% (−4.67) |
| equal beta, net 0.5 bp | −0.7% (−0.21) | −8.0% (−2.83) |
| to 1999 / from 2000 | +8.1% (1.26) / +0.8% (0.15) | |
| without 2020 | | −3.8% (−1.14) |

P7-1 starts in 1993-05: the weight needs 63 sessions of volatility.

## 8. Conclusion

Recommendation: narrow
Reason: by the plan's §6, P7-1's edge is positive at 0.5 bp a side (+3.7% a year, t 0.91) and negative at the 2 bp
floor (−10.6%), which is the narrow case. That narrow waits on the owner's word on auction costs. No close line is
met: P7-1's mean is above zero; the signs are opposite but P7-1's |t| is 0.91, under 1; and the training mean edge of
+0.62% a year is above the 0.5% line. My reading for the lead is close. The edge after 1999 is +0.8% a year (2000s),
−3.7% (2010 to 2021) and −12.1% (2022 to 2025-09, descriptive), all at 0.5 bp. None of the card's payers leaves its
trace. The gap nights of 2001 and 2020 fail the 10% line beyond the hold. Even a zero-cost fill would not make a
sleeve of what is left since 2000, so I would not take the auction-cost question to the owner.
Concluded: 2026-12-22
Lead decision: close (lead, 2026-12-22). The one unseen look (P7-1, 1993–2009) is +3.7% a year over the all-day hold at equal volatility, net of 0.5 bp (t 0.91). The edge is the 1990s (+8.1% to 1999, +0.8% from 2000), the seen 2010–2021 look is −3.7%, and three of the four payer rows are refuted, so no fill or cost ruling could rescue it. The §3b row added after the run is disclosed and decides nothing.

## 9. Failure review

### Where it failed

The returns link, after costs and after the 1990s. P7-1 has t 0.91 against the plan's 1.65 for a spec, and its
edge is negative at the 2 bp floor (−10.6% a year). P7-2, on seen data, is negative at 0.5 bp (t −1.05). The
trace link failed too: of the four rows on who pays and how, three are refuted (`gap_risk_paid`,
`attention_at_open`, `close_selling`).

### Why, in the data

- **The night's lead over the day is mostly the 1990s.** Night +20.2% a year against the day's +0.3% (1993-1999);
  +5.0% against −3.5% (2000-2009); +10.0% against +5.4% (2010-2021); +4.4% against +7.8% (2022-2025-09). The gross
  edge at equal vol: 12.8%, 5.6% and 0.5% a year in the three training periods.
- **Equal volatility needs leverage, and leverage multiplies the fills.** The night's volatility is about half of
  the whole day's, so $w$ averages 1.8 and is capped at 2 on 40% of sessions. Two fills a day at 0.5 bp cost
  $2 \times w \times 0.5 \text{ bp} \times 252$: 4.2% to 4.8% a year by period, and 17% to 19% at the 2 bp floor. In 2000 to
  2009 that leaves +0.8% a year; from 2010 it is more than the gross edge.
- **Gap risk is realised, not paid.** At $w$ near 2, the closure of September 2001 (−8.2% on the reopening night)
  and the nights of March 2020 (−10.4% on 16 March) cost the book 23% and 38%. The hold lost 10% and 34% over the
  same windows. Across fifths of trailing overnight volatility, the calmest fifth earns the most per unit of risk
  (+0.136 per sd) and the most volatile the least (+0.022).
- **In bear markets the rebounds come by day.** In sessions that start in `equity_bear` the hold gained +14.5% a
  year and the book lost 23.8%. The nights after selloff days are lower than after rallies in every decade.
- **Stale opens are not the cause.** 23 sessions in 2016 and 2017 open at the previous close, so their nights are
  zero. If those nights had earned the 2016-17 average night (+2.2 bp), P7-2's edge would be about 0.07% a year
  higher ($1.7 \times 2.2 \text{ bp} \times 23 / 12$ years): far too little to change its sign. ES, from another
  vendor, matches SPY's night at 0.997.
- What tells the good stretch from the bad: the 1990s (nights +20%, days flat), against everything after. There
  is one such stretch, so this is a description of time, not of a state that could be traded.

### Scope comparison

The choices the card fixed by assumption, on the same sessions (from the recorded looks and their detail):

| choice | the card's pick | alternative | P7-1 (1993-2009) | P7-2 (2010-2021) |
|---|---|---|---|---|
| size | equal volatility ($w \le 2$) | equal beta ($w = 1$) | +3.7% vs −0.7% a year | −3.7% vs −8.0% |
| cost | 0.5 bp a side | none | +3.7% vs +8.5% | −3.7% vs +0.5% |
| cost | 0.5 bp a side | 2 bp floor | +3.7% vs −10.6% | −3.7% vs −16.3% |
| window | 1993-2009 | 2000-2009 only | +3.7% vs +0.8% | — |

Net of cost the edge is about zero in 2000-2009 (+0.8% a year) and negative from 2010. Equal beta (no leverage) is worse, because then the
book gives up the whole day's return.

### What to add

Derived after results; each would be a new card in family `flow_positioning`, linked to IDEA-113:
1. **Overnight only outside bear markets** (`equity_bear` off). Outside the state the training edge is +3.8% a year
   at 1x. But that figure is mostly the 1990s, and the state split was read here, so the only fair test is the
   unseen months. Who would pay is not named, which is why I rank it low.
2. **The night as a conditioner, not a book.** The night's share of the return could tell the base book when
   attention-driven buying is crowded. This needs flow data the lake does not have (retail order flow at the open),
   so it is a `blocked by:` line, not a test.
3. **No next hypothesis for the book itself.** The published record (the futures drift near zero in 2021-25, the
   overnight ETFs closed) and SPY's own 2022-2025 agree with this EDA.
