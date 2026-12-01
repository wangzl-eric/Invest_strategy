# UP-26 — Values for gate settings 1, 2 and 5 (owner decision DX50)

> **SIMULATED DATA.** Every pass rate here comes from simulated markets with signals we planted
> ourselves (the UP-8 harness, `alpha_research/planted/`). None of it is a research result, a
> trial, a ledger row or a pool entry, and this file is outside the research index.
> **Nothing in `factory_config.yaml` has changed.** The values below are a proposal for the owner.
> The candidate block is [UP-26_candidate_gate_rules.yaml](UP-26_candidate_gate_rules.yaml) (not in
> force). Generated tables: [UP-26_tables/](UP-26_tables/README.md). Written 2026-12-01.

> **Added later on 2026-12-01: the owner confirmed the proposed values (decision DX51).** The
> "Proposed rule set 2" column of the table below is rule set 2 in `factory_config.yaml`
> (`gate_rules`), and set 2 is the one a new spec declares, from the merge of the config pull
> request. The alternatives were not taken. As section "What is proposed" says, the config
> differs from the frozen candidate file in one line: the drawdown reference is the manifest's
> `benchmark`. The rest of this report is unchanged: it is the proposal as the owner read it.
> Pass probabilities of a quick screen under rule set 2, for the research lead's prior:
> [UP-26_rule_set_2_screen_power.md](UP-26_rule_set_2_screen_power.md).

## The question

UP-8 found two faults in our tests. The quick screen is close to blind on timing (time-series)
signals, and the review's −30 % drawdown kill ends almost every long-only equity book whatever its
signal. On 2026-12-01 the owner agreed (DX50) to change three settings, with the exact values to be
calibrated first and brought back before any config change:

1. **Setting 1(b).** Judge a time-series signal against its baselines by spanning alpha, and
   tighten the test so that false passes return to about 5 %.
2. **Setting 2(b) and (c).** Let the Newey-West lag of the IC t-stat follow the IC's own
   persistence, and add the non-overlapping t as a second gate.
3. **Setting 5(b).** Judge the drawdown of a long-only book against a reference. The absolute
   drawdown stays in every report.

Settings 3 and 4 stay as they are. This report gives the values, the evidence behind them, the
choices that are the owner's, and what was not checked.

## Answer in one paragraph

With the proposed values a real timing signal passes the screen about ten times as often as today,
and noise still passes less than 3 % of the time. On fresh simulated markets a planted IC of 0.03
passes 58 % of the time (today 0 %) and an IC of 0.05 passes 88 % (today 6 %). A score with no edge
passes 1.8 % of the time, and a score with no edge that is simply long its market passes 1.7–2.6 %. One
finding changed the plan: **tightening the p-value limit cannot control false passes.** A
long-biased score with no skill clears the IC test 79–98 % of the time at today's limit and still
49–89 % at a limit of 0.01, so the bar has to sit on the spanning alpha itself. The new lag rule and
the non-overlapping check change almost nothing in time series; they are cheap safety belts. For
the drawdown kill, the relative rule cuts the kill rate of unlevered no-edge books from 65 % to
34–40 % and of the strongest planted books from 38 % to 8–20 %. It still ends 70–100 % of the same
books held at 1.5× and 95–100 % at 2×. The review then passes a planted IC of 0.05 in 40–45 % of
runs instead of 30 %. It also passes a no-edge book in 2.0 % of runs instead of 0.7 %, and no
no-edge idea passed both the screen and the review.
For cross-sectional signals the baseline rule and the p limit stay as they are; the lag rule and the
non-overlapping gate cut the false pass from 3.8 % to 2.0 % at a cost of at most 3 points of power.

## What is proposed

| Setting | Rule set 1 (in force) | Proposed rule set 2 | Alternative (owner's choice) |
|---|---|---|---|
| Screen, time series: how the baselines are judged | Against each of the three baselines: a higher mean IC, and a spanning alpha above zero | One regression of the signal's book on the three baseline books together; the alpha's t must be above **1.645** (`spanning_joint`) | Each baseline on its own, alpha t above 1.0 (`spanning_only`) |
| Screen: p limit (BH-adjusted, one-sided) | 0.067 | **unchanged, 0.067** | — |
| Screen: lag of the IC t-stat | Newey-West, lag = horizon | Newey-West, lag from the IC series' own persistence, never below the horizon (`newey_west_andrews`) | — |
| Screen: non-overlapping t | shown, not a gate | a gate: t at least **1.282** | — |
| Screen, cross-sectional: baselines and p | — | **unchanged** (the lag rule and the non-overlapping gate apply) | — |
| Review: max-drawdown kill | below −30 % | a never-short book is killed only when it is below −30 % **and** has lost more than **10 points** beyond its reference since the same peak (`relative_long_only`) | limit −0.15 |
| Review: the reference | — | **the manifest's benchmark, buy and hold** (`benchmark`) | the equal-weight book of the spec's own universe (`equal_weight_baseline`) |

Three points need the owner's eye, because they change what a result means:

- **The p limit does not move.** DX50 said "tighten p". The data say the tightening must sit on
  the alpha (section 1.1). The goal of DX50, false passes back near 5 %, is met: 1.8–2.6 %.
- **Joint or each (section 1.3).** The rule proposed here was added after a first look at the
  data. By the selection criterion written beforehand, the alternative wins. Both pass the
  fresh-seed check.
- **Which reference (section 3.4).** DX50's wording names the benchmark. The simulation slightly
  favours the equal-weight book. The candidate file and the recorded fresh-seed reviews use the
  equal-weight book, and the file is kept as it was frozen; the proposal differs from it in that
  one line. The benchmark numbers are rebuilt from the same saved series and checked against 84
  reviews run through the real path (section 3.6).

## How it was done (short)

- **Markets and signals.** The UP-8 harness, unchanged: simulated price panels shaped like the
  18-ETF Track A set, the 12 core equity ETFs and the 104-theme pool, with a planted
  expected-return tilt worth an IC of 0.02, 0.03, 0.05 or 0.08 at the 21-day horizon (63-day
  half-life), and no-edge scores for the false-pass rate. Each planted idea is one trial
  (`n_trials` = 1).
- **Two kinds of "no edge" for timing signals.** A zero-mean score, and a score with no skill that
  is long on average (`--score-bias 1` and `2`: the mean score is one or two standard deviations
  above zero). The second one earns the market's drift, so a test that only reads raw IC passes
  it. A cross-sectional score is ranked across names each day, so a common long bias drops out and
  one null is enough.
- **Calibration, then a fresh seed.** Values were chosen on studies with the default seed
  (`up26_cal`, `up26_cal_b10`, `up26_cal_b20`: 5,520 screens). The candidate file was then written
  and the same studies were run again with a seed never used before (25261116), through the real
  `screen` and `review run` code paths under the candidate rules (`up26_confirm_*`). Each study
  keeps a copy of the rules it ran with; every copy is byte-identical to the committed candidate
  file, except in the 84-review study of section 3.6, whose copy differs in the one line that
  names the reference.
- **Counts.** Per universe and scope: 300 no-edge runs and 40 runs per planted strength. In the
  fresh-seed studies the first 100 no-edge runs and all planted runs also went through the review
  (integer-share replay included): 780 reviews per study. The bias-2 study ran screens only.
- **Offline judge.** Alternatives are judged from each run's saved IC series and spanning
  statistics by `python -m alpha_research.planted.gate_calibration`. It reproduces the recorded
  verdict of every screen it reads (0 of 5,520 differ on the calibration seed, 0 of
  5,520 on the fresh seed) and the recorded drawdown kill of every review
  (0 of 2,421 differ).
- **Monte-Carlo error.** A pooled false-pass rate rests on 900 runs: one standard error is about
  0.5 points at 2 %. A power figure rests on 120 runs: up to 4.6 points.

## 1. Time-series screen (settings 1 and 2)

### 1.1 Why the bar sits on the alpha, not on p

Under a zero-mean null the IC t-test is a little too generous with lag = horizon: 8–13 % of
no-edge scores have p ≤ 0.067, by universe. A lag that follows the IC's own persistence brings
that to 6–10 %. That is setting 2, and it works as expected.

Under a long-biased null the same test is useless at any p limit. With a mean score one standard
deviation above zero, 79–98 % of no-edge scores have p ≤ 0.067 and 49–89 % still have p ≤ 0.01,
even with the longer lag (calibration seed, by universe; with lag = horizon 83–99 % and 62–95 %).
The time-series IC is not centred: a score that is always long "predicts" the positive drift of
its assets. So once the baselines are judged on spanning alpha alone, the alpha is the only thing
that can stop a long-biased score with no skill, and a p limit of any size cannot.

### 1.2 One setting at a time

Calibration seed, pooled over the three universes. "Long-biased" is the bias-1 study; the bias-2
study is in the tables.

| Step | False pass, zero-mean | False pass, long-biased | Power at IC 0.02 / 0.03 / 0.05 / 0.08 |
|---|---|---|---|
| Rule set 1 | 0.0 % | 0.3 % | 1 % / 2 % / 6 % / 21 % |
| + baselines judged on spanning alpha alone (alpha > 0) | 8.8 % | **36.0 %** | 58 % / 75 % / 93 % / 97 % |
| + the alpha's t above 1.645 | 2.0 % | 2.1 % | 39 % / 59 % / 83 % / 97 % |
| + lag from the IC's own persistence | 1.7 % | 2.1 % | 38 % / 58 % / 83 % / 97 % |
| + non-overlapping t at least 1.282 (the candidate) | 1.6 % | 2.1 % | 38 % / 58 % / 83 % / 97 % |

Spanning alpha alone, with no bar on its t, would pass more than a third of long-biased noise. The
bar on the alpha's t removes that. The last two steps move false passes by 0.4 points and power by
under 2 points: in time series they are safety belts, not the fix. The fresh seed shows the same
shape (spanning alone 9.9 % and 32.8 %; with the bar 2.1 % and 2.6 %).

### 1.3 Joint or each: what was decided beforehand, and what was done

Before the long-biased studies were read, a selection criterion was written down (appendix A). It
named one family of candidates: each baseline judged on its own spanning alpha, with a minimum t.
It asked for a pooled false pass of at most 5 % under each null and at most 7.5 % in any single
universe, and then for the highest mean power on zero-mean planted signals.

By that criterion **"each baseline, alpha t above 1.0" wins** (calibration seed: false pass
3.0 % / 1.7 % / 0.4 % under the three nulls, mean power 74 %). The whole family is in
[the family table](UP-26_tables/prestated_family_calibration_seed.md): 16 of its 20 members are
accepted, and the winner keeps p at 0.067. The criterion's tie-break (fewer settings changed) would
also drop the non-overlapping gate, which changes no pass rate here; it is kept because DX50 names
it.

After the long-biased studies were read, a rule outside that family was added: one regression on
all three baselines together, alpha t above 1.645. This is the rule proposed here.

| Calibration seed | False pass: zero-mean / bias 1 / bias 2 | Power, zero-mean signal, IC 0.02 / 0.03 / 0.05 / 0.08 | Power, long-biased signal (bias 1) |
|---|---|---|---|
| Each baseline, t > 1.0 | 3.0 % / 1.7 % / 0.4 % | 49 % / 64 % / 88 % / 97 % | 17 % / 34 % / 67 % / 98 % |
| Joint, t > 1.645 (proposed) | 1.6 % / 2.1 % / 1.6 % | 38 % / 58 % / 83 % / 97 % | 52 % / 69 % / 93 % / 100 % |

There are two reasons for the joint rule, and they have one cause
([table](UP-26_tables/each_or_joint_calibration_seed.md)).

- **Power on a signal that has skill and a long bias**, which is what most timing ideas on equity
  and bond ETFs look like (trend, carry). "Each" is a little stronger on zero-mean signals and
  much weaker on long-biased ones.
- **What keeps long-biased noise out.** Under "each" it is the inverse-vol baseline alone. A
  long-biased score with no skill has an alpha t above 1.0 against the momentum baseline in 86 %
  of runs (a momentum book does not span a book that is simply long) and against the equal-weight
  baseline in 9 %. Only against the inverse-vol baseline is it rare (2.4 %). Read on the other two
  baselines only, the same rule would pass 6–11 % of long-biased noise, by universe.

The cause: in these markets the inverse-vol book earns more per unit of risk than the equal-weight
basket (median Sharpe 0.52 against 0.47 for the 12 equity ETFs, 0.80 against 0.62 for the theme
pool, 0.69 against 0.47 for Track A; higher in 91–98 % of simulated paths). A book that looks like
the equal-weight basket therefore has a negative alpha against it (median t −1.2 with no skill).
That charge falls on noise and on skill alike, so it is also where "each" loses power on skilled
long-biased signals (IC 0.05: 67 %, against 97 % without the inverse-vol test). It is a property
of the baseline books, not of the signal: in a universe where inverse vol does not beat equal
weight, "each" would let through about 8 % of long-biased noise. Under the joint rule the
equal-weight baseline absorbs the charge and the bar on the joint alpha does the work directly: a
joint t above 1.645 occurs in 1.7–2.8 % of no-edge runs under all three nulls.

This choice was made after seeing the data, so the calibration-seed numbers of the joint rule
flatter it. The guard is the fresh seed: the candidate was fixed before those studies ran.

### 1.4 Fresh-seed check

Fresh seed, real `screen` code path, candidate rules. Acceptance was fixed beforehand: pooled false
pass under each null at most 5 % plus two standard errors (about 6.5 %), and at most 7.5 % in any
single universe.

| Null | 12 equity ETFs | Theme pool | Track A | Pooled (900 runs) |
|---|---|---|---|---|
| Zero-mean | 3.3 % | 1.0 % | 1.0 % | **1.8 %** |
| Long-biased (bias 1) | 4.7 % | 1.3 % | 1.7 % | **2.6 %** |
| Long-biased (bias 2) | 2.3 % | 0.7 % | 2.0 % | **1.7 %** |

| Power at IC | 0.02 | 0.03 | 0.05 | 0.08 |
|---|---|---|---|---|
| Zero-mean signal, candidate | 33 % | 58 % | 88 % | 100 % |
| Zero-mean signal, rule set 1 on the same runs | 0 % | 0 % | 6 % | 13 % |
| Long-biased signal (bias 1), candidate | 45 % | 71 % | 94 % | 99 % |
| Long-biased signal (bias 1), rule set 1 | 3 % | 8 % | 43 % | 93 % |
| Long-biased signal (bias 2), candidate | 47 % | 73 % | 96 % | 98 % |
| Long-biased signal (bias 2), rule set 1 | 10 % | 25 % | 58 % | 91 % |

The candidate passes the check under all three nulls: pooled false pass 1.8 %, 2.6 % and 1.7 %,
worst single universe 4.7 %. The alternative "each baseline, t > 1.0" also passes it on the same
runs (false pass 4.1 %, 2.6 % and 0.8 %, worst universe 5.3 %). Its power on zero-mean signals is
43 % / 70 % / 95 % / 100 %. On long-biased signals it is 17 % / 38 % / 75 % / 98 % at a bias of 1
and 6 % / 13 % / 37 % / 65 % at a bias of 2, which is below rule set 1 on the same runs
(10 % / 25 % / 58 % / 91 %). The fresh seed also shows the same mechanism as section 1.3
([table](UP-26_tables/each_or_joint_fresh_seed.md)): read without the inverse-vol baseline, "each"
passes 5–11 % of long-biased noise by universe (9 % and 8 % pooled), and the inverse-vol book has
the higher Sharpe in 89–99 % of paths. The fresh-seed
tables list many other candidates; choosing among them now would spend the fresh seed, so they are
for the record only.

## 2. Cross-sectional screen (setting 2 only)

DX50 changes nothing in how a cross-sectional signal is judged against its baselines, and the p
limit stays. Only the lag rule and the non-overlapping gate apply.

| Cross-sectional | False pass: 12 equity / theme / Track A / pooled | Power at IC 0.02 / 0.03 / 0.05 / 0.08 |
|---|---|---|
| Calibration seed, rule set 1 | 3.3 % / 1.7 % / 6.3 % / 3.8 % | 33 % / 58 % / 80 % / 99 % |
| Calibration seed, candidate | 2.3 % / 1.0 % / 3.0 % / 2.1 % | 32 % / 56 % / 79 % / 99 % |
| Fresh seed, rule set 1 on the same runs | 4.0 % / 1.3 % / 6.0 % / 3.8 % | 26 % / 55 % / 81 % / 94 % |
| Fresh seed, candidate (real code path) | 1.0 % / 0.7 % / 4.3 % / 2.0 % | 23 % / 53 % / 81 % / 94 % |

The candidate passes the fresh-seed check: pooled false pass 2.0 %, worst universe 4.3 %, against
limits of about 6.5 % and 7.5 %. The lag rule takes the pooled false pass from 3.8 % to 3.1 % and
the non-overlapping gate takes it to 2.0 %. The cost is at most 3 points of power (26 % to 23 % at
IC 0.02, nothing at IC 0.05 and above). Rule set 1 was already close to its target here: its one
weak cell is Track A, at 6 % on both seeds, which the candidate brings to 3.0 % and 4.3 %. The
offline judge reproduces all 1,380 recorded verdicts.

## 3. Review: the drawdown kill (setting 5)

### 3.1 The rule as built

Rule set 1 kills any book whose max drawdown is below −30 %. Under `relative_long_only` a book that
never holds a short is killed only when, on some day, both hold:

- it is below −30 % from its running peak, and
- it has lost more than the limit (proposed: 10 points) beyond what its reference returned since
  that same peak.

So the rule can only spare a book the old rule would end; it never ends one the old rule would
spare. A book with any short target weight, and a book whose reference returns are missing, keep
the absolute rule. The absolute max drawdown stays in every report.

One property to know: the gap is read on **every day the book is below −30 %**, not only on the
day of its max drawdown. A book that sat 35 % down and 15 points behind its reference is killed,
even if its deepest fall came in another episode when the reference fell just as far. A reading on
the day of the max drawdown alone would make only 53–69 % of the kills in these simulations. The
others are books that were within the limit on that one day and beyond it on another day below
−30 %: in another deep drawdown, earlier in the same fall, or later while the reference recovered.
The effect on the review's pass rate is small: up to 2 points with the equal-weight reference and
up to 4 with the benchmark.

### 3.2 Kill rates

Fresh seed, time series, zero-mean study, 779 reviews: the books as the review built them
(unlevered), and the same books held at a multiple of their weights. Limit −0.10.

| Kill rate | Absolute rule | Relative, equal-weight reference | Relative, benchmark reference |
|---|---|---|---|
| 12 equity ETFs | 91.5 % | 43.1 % | 66.5 % |
| Theme pool | 44.8 % | 13.1 % | 13.1 % |
| Track A | 22.3 % | 13.1 % | 15.8 % |
| All, no-edge books | 64.9 % | 34.4 % | 39.8 % |
| All, planted IC 0.08 | 37.5 % | 8.3 % | 20.0 % |
| 12 equity ETFs, held at 1.25× | 99.6 % | 87.3 % | 91.2 % |
| Theme pool, held at 1.5× | 89.6 % | 82.6 % | 72.2 % |
| Track A, held at 2× | 99.6 % | 99.6 % | 95.4 % |

The relative rule spares most books that only shared their market's fall, and it still ends
levered books. Against the equal-weight reference the kill rate falls four-fold from no-edge books
to the strongest planted books (34 % to 8 %); against the benchmark it halves (40 % to 20 %).

### 3.3 What the review passes

Fresh seed, time series, candidate rules. The gates and the other kills are as each run recorded
them; only the max-drawdown kill is swapped.

| Review PASS at planted IC | 0 (no edge) | 0.02 | 0.03 | 0.05 | 0.08 |
|---|---|---|---|---|---|
| Absolute rule (rule set 1) | 0.7 % | 8 % | 14 % | 30 % | 47 % |
| Relative, equal-weight reference, −0.10 (as recorded) | 2.0 % | 15 % | 23 % | 45 % | 66 % |
| Relative, benchmark reference, −0.10 | 2.0 % | 14 % | 21 % | 40 % | 59 % |
| Relative, benchmark reference, −0.15 | 2.0 % | 14 % | 22 % | 42 % | 63 % |
| No drawdown kill at all | 2.0 % | 15 % | 23 % | 48 % | 72 % |

With a long-biased score (bias 1) the same rows read 1.7 % / 6 % / 10 % / 18 % / 30 % under the
absolute rule, 3.3 % / 12 % / 18 % / 28 % / 46 % with the equal-weight reference and
3.0 % / 9 % / 15 % / 23 % / 39 % with the benchmark.

**More no-edge books pass the review.** The absolute rule was stopping some of them by accident:
2 of 299 zero-mean no-edge books pass under it and 6 under the relative rule (long-biased: 5 and
9–10 of 299). The review's own gates set that rate, and it is highest in the theme pool (4 of 99
and 8 of 99). The gates are settings 3 and 4, which stay unchanged.

**Screen and review of the same idea.** No no-edge idea passed both stages (0 of 299, and 0 of 299
with a long bias). A planted idea passes both in 11 % / 19 % / 45 % / 66 % of runs at IC 0.02 /
0.03 / 0.05 / 0.08 (long-biased: 9 % / 17 % / 28 % / 46 %).

**Cross-sectional books.** The fresh-seed cross-sectional study (779 reviews, recorded with the
equal-weight reference) reads the same way. The drawdown kill falls from 70 % to 49 % for no-edge
books and from 46 % to 20 % at IC 0.08 (benchmark reference: 50 % and 27 %). The review passes a
planted IC of 0.05 in 39 % of runs instead of 28 %, and an IC of 0.08 in 54 % instead of 38 %
(benchmark: 37 % and 50 %). A no-edge book passes in 1.3 % of runs instead of 0.3 %, and no
no-edge idea passed both stages (0 of 299). Held at 1.5× the same books are killed in 78–100 % of
runs, at 2× in 97–100 %.

### 3.4 Which reference

| | Benchmark, buy and hold | Equal-weight book of the spec's universe |
|---|---|---|
| What the gap means | lost more than the market since the book's own peak | lost more than holding the same universe passively |
| DX50's wording | named ("the book's benchmark or the 60/40 book") | added during the build |
| Who sets the yardstick | the manifest's `benchmark` field (SPY in all three pool manifests) | the manifest's universe, mechanically |
| A book that picks among very risky ETFs | judged against the market: the kill keeps its bite | judged against an equally risky basket: mostly spared |
| Review PASS at IC 0.05 / 0.08 (simulated) | 40 % / 59 % | 45 % / 66 % |
| Review PASS, no edge | 2.0 % | 2.0 % |
| Run through the real review path | 84 reviews (section 3.6) | 2,337 reviews |

Real ETF history, 2005-01-01 to 2025-09-30, passive books only (no signal, no trial; appendix B).
"Worst gap" is what the rule reads, with SPY as the reference:

| Passive book | Max drawdown | Worst gap vs SPY | At a −0.10 limit |
|---|---|---|---|
| Equal weight of the 12 equity ETFs | −57.6 % | −5.7 points (2020-03-18) | spared |
| Equal weight of the theme pool | −48.0 % | −4.2 points | spared |
| Equal weight of Track A | −32.5 % | +8.0 points | spared |
| SPY held at 1.25× | −64.5 % | −9.3 points | spared, narrowly |
| SPY held at 1.5× | −72.2 % | −17.6 points | killed |
| SPY held at 2× | −83.7 % | −34.0 points | killed |

So on real history a −0.10 limit against SPY spares the passive baskets and ends a book run at
1.5× the market, and a −0.05 limit would end the passive basket of the 12 equity ETFs. Single
holdings that fell far behind the market for years are killed, as they are today (EEM, XLF, XLE,
USO, TLT, and by a smaller gap IWM and INDA). HYG, which fell 34 % in 2008 but less than SPY,
would be spared.

The simulation is harsher on the benchmark reference than history is. The passive equal-weight
basket of the 12 equity ETFs breaches −0.10 against the simulated benchmark in 43 % of simulated
paths (theme pool 11 %, Track A 7 %), while its worst real gap in twenty years is −5.7 points. The
simulated markets keep the correlation between ETFs constant; in real crashes correlations rise and
ETFs fall together. So the simulated kill rates of the relative rule are an upper bound, and the
5–7 points by which the equal-weight reference leads in section 3.3 are probably smaller on real
data.

**Proposed: the benchmark.** It is what DX50 names, it asks the question the owner's own headline
asks (is this book worse than holding the market), it loosens the kill less, and it behaves
sensibly on real history. The equal-weight book is the alternative: it separates skill from no
skill more sharply in the simulation, and it leaves the spec's author one choice fewer. Three
things to know about the benchmark:

- The manifest's author picks it, so the spec check has to read it.
- A manifest with no benchmark, or with benchmark data missing on more than 1 % of the book's
  days, keeps the absolute rule.
- A 60/40 reference is not built. Where a universe holds both legs (theme pool and Track A) the
  tables show what it would do: it would spare few books (43 % of no-edge books killed, against
  50 % under the absolute rule), because a 60/40 book falls much less than an equity book.

### 3.5 The limit

−0.10 sits between the worst gap of a passive basket in real history (−5.7 points) and a book run
at 1.5× its market (−17.6 points). −0.15 is the looser alternative: it adds 2–3 points to the
review's pass rate at IC 0.05–0.08 (benchmark reference: 40.0 % to 41.7 % and 59.2 % to 62.5 %).
−0.05 is too tight: it would end the passive basket of the 12 equity ETFs.

### 3.6 The benchmark reference through the real review path

The fresh-seed reviews were recorded with the equal-weight reference. To check that the benchmark
numbers above, rebuilt offline from their saved series, are what the real review would record, 84
of the same simulated runs (28 per universe, same seed) were reviewed again with
`reference: benchmark` and nothing else changed.

- The first attempt failed in all 84 reviews. With the benchmark as reference the review computed
  its kill and then stopped while saving the reference series: the benchmark's return series
  carried the price panel's metadata, which the file writer cannot store. A real review under
  `reference: benchmark` would have stopped the same way. The fix is in this pull request, with a
  test that fails without it. The failed study is kept, not deleted.
- The second attempt ran clean: 84 reviews, no error. The kill each one recorded equals the
  offline rebuild in 84 of 84, and so does the verdict. The saved reference series is identical
  to the benchmark's, and the recorded gap differs from the rebuilt one by less than 1e-7.

## 4. Limits, and things found on the way

- **Simulated markets.** One signal shape (63-day half-life, 21-day horizon), three universes,
  constant correlations. Simulated drawdown gaps are too large (section 3.4).
- **One trial per idea.** With `n_trials` = 1 the BH-adjusted p is the raw p. An idea from a
  family with many specs faces a harder p under either rule set.
- **The time-series IC test stays uncentred.** It still gates, but for a long-biased score it
  mostly measures drift, and a skilled score with a *short* bias would fail it. Short-biased
  scores were not studied.
- **Three places still use lag = horizon:** the paper-style table (`signals/paper_table.py`), the
  shifted-window diagnostics and the conditional test. None of them gates a screen. The
  conditional test is outside DX50.
- **Books with shorts are not helped.** The relative rule reads never-short books only.
- **The review's other kills.** The in-sample versus out-of-sample Sharpe kill fires on 26–39 % of
  the simulated books at every planted strength, with or without an edge. It is outside DX50 and
  unchanged; it now caps the review's power more than the drawdown kill does.
- **A crash in the review, found and not fixed here.** When the integer-share replay loses more
  than the whole account (one simulated ETF decayed to a price near zero and commissions did the
  rest), the review stops with a `TypeError` instead of recording a KILL: the annualised return
  takes a fractional power of a negative number. It hit 1 review in 780 in each of the three
  fresh-seed studies with reviews (the same simulated price panel each time); those rows are
  counted in no table. The code is in the native engine
  and in the review engine, which every strategy runs through, so the fix is a work item of its
  own.
- **A bug in this build, found by the real-path check and fixed** (section 3.6).

## 5. What happens next

This pull request holds the build only: rule sets behind the config, the calibration tool, this
report. With no `gate_rules` block in `factory_config.yaml` every screen and review runs under rule
set 1, and its output is unchanged.

After the owner confirms the values, a second pull request adds them as rule set 2 and makes set 2
the one a new spec must declare: the `gate_rules` block in `factory_config.yaml`, the pinned copy in
the tests, the `/quick-screen` and `/spec-check` texts and the guides, and a set-2 power table for
the research lead's prior. **The owner merges that one.**

A run recorded under rule set 1 is replayed under rule set 1. Screening an earlier idea again
under set 2 means declaring `gate_rules: 2`, which is a new spec and a new trial. Whether to do
that for the time-series ideas that failed under rule set 1 is not decided here.

## Reproduce

```bash
# calibration seed (5,520 screens)
python -m alpha_research.planted run --name up26_cal --scopes time_series cross_sectional --stages screen --reps 40 --null-reps 300 --review-reps 0 --save-series
python -m alpha_research.planted run --name up26_cal_b10 --scopes time_series --stages screen --reps 40 --null-reps 300 --review-reps 0 --save-series --score-bias 1.0
python -m alpha_research.planted run --name up26_cal_b20 --scopes time_series --stages screen --reps 40 --null-reps 300 --review-reps 0 --save-series --score-bias 2.0
python -m alpha_research.planted.gate_calibration screen --name up26_cal --with up26_cal_b10 up26_cal_b20 --rules docs/calibration/UP-26_candidate_gate_rules.yaml

# fresh seed, candidate rules, real screen and review paths
RULES=docs/calibration/UP-26_candidate_gate_rules.yaml
python -m alpha_research.planted run --name up26_confirm_ts --seed 25261116 --rules $RULES --save-series --scopes time_series --stages screen review --reps 40 --null-reps 300 --review-reps 100
python -m alpha_research.planted run --name up26_confirm_ts_b10 --seed 25261116 --rules $RULES --save-series --scopes time_series --stages screen review --reps 40 --null-reps 300 --review-reps 100 --score-bias 1.0
python -m alpha_research.planted run --name up26_confirm_ts_b20 --seed 25261116 --rules $RULES --save-series --scopes time_series --stages screen --reps 40 --null-reps 300 --review-reps 0 --score-bias 2.0
python -m alpha_research.planted run --name up26_confirm_xs --seed 25261116 --rules $RULES --save-series --scopes cross_sectional --stages screen review --reps 40 --null-reps 300 --review-reps 100
python -m alpha_research.planted.gate_calibration screen --name up26_confirm_ts --with up26_confirm_ts_b10 up26_confirm_ts_b20 --rules $RULES
python -m alpha_research.planted.gate_calibration screen --name up26_confirm_xs --rules $RULES
python -m alpha_research.planted.gate_calibration drawdown --name up26_confirm_ts      # also _ts_b10, _xs

# the benchmark reference through the real review path: the candidate file with
# `reference: benchmark`, 84 reviews of the same simulated runs
python -m alpha_research.planted run --name up26_confirm_ts_bench2 --seed 25261116 --rules <that file> --save-series --scopes time_series --stages review --reps 4 --null-reps 12 --review-reps 12
python -m alpha_research.planted.gate_calibration drawdown --name up26_confirm_ts_bench2

# the two tables the tool does not print (sections 1.3 and appendix A)
python docs/calibration/UP-26_tables/make_extra_tables.py family up26_cal up26_cal_b10 up26_cal_b20
python docs/calibration/UP-26_tables/make_extra_tables.py stops-noise up26_cal up26_cal_b10 up26_cal_b20
```

Each study copies `calibration.json` from `data/planted_runs/up8_v2/` (the planted strengths of
UP-8) before it starts. Study outputs live under `data/planted_runs/` (git-ignored).

## Appendix A — the selection criterion, as written before the long-biased studies were read

A session note of 2026-12-01, about 11:25 SGT. It was not committed at the time, so its timestamp
rests on this report.

> Seen so far: the zero-mean calibration study up26_cal (complete) and a 12-run probe of a bias-1.0
> score (2 of 12 passed under spanning-only with minimum t 0).
>
> Candidates (time series): Andrews lag; baselines judged on each baseline's spanning alpha t > x,
> x in {0, 1.0, 1.282, 1.645, 1.96}; p limit in {0.067, 0.05}; non-overlap minimum in {none, 1.282}.
>
> Acceptance: false pass <= 5% pooled over universes under EACH null (zero-mean, bias 1, bias 2),
> and <= 7.5% in every single universe-by-null cell (5% + 2 standard errors of a 300-run cell).
>
> Choice among accepted candidates: highest mean power over the planted ICs (zero-mean plants);
> candidates within 2 points of power count as tied, and the tie goes to the one with fewer
> settings changed from rule set 1 and rounder thresholds (p stays 0.067 unless tightening is
> needed for acceptance).
>
> Confirmation (fresh seed 25261116, real code path): passes if pooled false pass under each null
> is <= 5% + 2 standard errors of the pooled estimate, i.e. about 6.5% for 900 runs.

## Appendix B — the real-history table

Descriptive only: buy-and-hold baskets from the verified ETF lake, total-return index, to the
exploratory cutoff. No signal, no screen, no trial. A book "held at k×" is k times the daily
return, with no financing cost.

```python
from alpha_research.planted.market import FIT_START, MarketModel
from alpha_research.quant_data import research
from alpha_research.review.drawdown import drawdown_curves
from alpha_research.signals.screen import embargo_cutoff

end = str(embargo_cutoff().date())
tickers = [t.replace("SIM_", "") for t in MarketModel.for_universe("equity12").tickers]
bars = research.load("etf_bars", tickers, FIT_START, end, research_clock=end)
ret = research.wide(bars, "tr_index").pct_change()
book = ret.mean(axis=1, skipna=True).dropna()  # or 1.5 * ret["SPY"] for a levered book
curves = drawdown_curves(book, ret["SPY"].reindex(book.index).fillna(0.0))
below = curves[curves["drawdown"] < -0.30]
print(curves["drawdown"].min(), below["excess"].min(), below["excess"].idxmin())
```
