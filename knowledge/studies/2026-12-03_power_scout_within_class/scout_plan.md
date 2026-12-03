<!-- 2026-12-03: created by researcher ml-signal-demo, plan G43 (RF-TEAM power scout, round 2). Committed before any run. -->
# Power scout round 2 (G43): momentum and the 52-week high, ranked within asset class. Plan, fixed before any run

Kind: study, non-trial. No real-data predictive look: no score is ever paired with a real forward return.
Real data to 2021-12-31 only shapes the simulated worlds, exactly as in G42
([../2026-12-03_power_scout/scout_plan.md](../2026-12-03_power_scout/scout_plan.md)).

**Why this round.**
- G42 found that ranking within asset class gives about 48 effective bets a period, against about 14 across classes.
- G42's L1 and L6 were ranked across classes. This round ranks them within class.
- L2 and L3 stay out (the lead's decision on G42).

## 1. The two lenses

| id | lens | universe | classes ranked within | horizon |
|---|---|---|---|---|
| W1 | 12-1 momentum | 104 core ETFs (`checks.core_universe()`) | all six | 21 sessions, monthly |
| W6 | nearness to the 52-week high | the 77 equity ETFs of the core | the three equity classes | 21 sessions, monthly |

The six core classes (names in each): US sectors and themes 39, international equity 27, US broad and style 11,
commodities 10, rates 9, credit 8.

## 2. Plausible IC, read from the source

**W1.** Source: Asness, Moskowitz & Pedersen (2013), *Value and Momentum Everywhere*, Journal of Finance 68(3).

- **Construction.** Momentum is the past 12-month return skipping the most recent month, the same measure in every
  asset class (pp. 936–937). Securities are ranked within each asset class (p. 938, section I.C). The "Factor"
  portfolio weights each security by its cross-sectional rank minus the average rank (eq. 1, p. 938).
- **Which number.** I use the Factor Sharpe ratio, not the P3−P1 one: a rank-weighted portfolio's return is the rank
  IC times the cross-sectional spread, so it is the portfolio a rank IC belongs to.
- **Momentum Factor, Table I Panel B** (pp. 942–943; gross, excess of T-bills; read from the page image of the
  authors' PDF):

  | AMP class | sample | mean | $t$ | stdev | Sharpe | N (page) | $IC = SR/\sqrt{12N}$ | halved |
  |---|---|---|---|---|---|---|---|---|
  | country equity indices | 1978-01 to 2011-07 | 7.4% | 3.57 | 11.8% | 0.63 | 18 (p. 934) | 0.0429 | **0.0214** |
  | currencies | 1979-01 to 2011-07 | 3.0% | 1.77 | 9.6% | 0.32 | 10 (p. 935) | 0.0292 | (not used) |
  | fixed income | 1982-01 to 2011-07 | 1.0% | 0.88 | 5.8% | 0.17 | 10 (p. 935) | 0.0155 | **0.0078** |
  | commodities | 1972-01 to 2011-07 | 11.5% | 3.14 | 22.8% | 0.51 | 27 (p. 935) | 0.0283 | **0.0142** |

- **Conversion and halving, exactly as in G42.** $IC \approx SR/\sqrt{12N}$ with the paper's N for that class, then
  halved for the time since publication (McLean & Pontiff 2016).
- **Matching our classes to AMP's.** AMP has no sector, style or credit class, so I map each to the nearest:
  - the three equity classes → country indices, 0.0214;
  - rates and credit → fixed income, 0.0078;
  - commodities → commodities, 0.0142.
- **Pooled.** The name-weighted pooled plausible IC over the 104 names is
  $(77 \times 0.0214 + 17 \times 0.0078 + 10 \times 0.0142)/104 = 0.0185$.
- **Planting.** Each class is planted at its own IC (the per-name strength is the class's IC). The pass rule reads
  the pooled IC.
- **Reading caveat.** The numbers were read from a rotated, low-resolution page image. If the lead wants a second
  check, the table is Table I Panel B on pp. 942–943.

**W6.** Source: IDEA-064's written prior, **0.018** (as the lead directs).

- The card's triage line converts Hong, Jordan & Liu's industry figure to a full-strength 0.035–0.06, applies the
  post-publication fade and sets 0.015–0.025, central 0.018.
- As in G42, it is used as written and not halved again: the fade is already in it.
- **Caveat.** The card says its 0.60% a month comes "as given in a summary of the 2011 working paper". It was not
  read from a table of the published paper, and I could not read that paper here. This is the one input of this
  round that is not read from a page.
- **Universe.** W6 is ranked within the three equity classes only, not all six.
  - IDEA-064 excludes bonds and commodities: the anchoring story is about equity holders, and a low-volatility bond
    sits near its high by construction.
  - The card gives no prior outside equity. Ranking those 27 names at an IC of zero would only add noise to the
    pooled test.
  - This departs from the lead's "six classes" wording and is written here, before any run. If the lead wants the
    six-class form, it is one flag (`--w6-all-classes`, IC 0 outside equity).

## 3. Not a repeat

- **VERDICT-016** (slow signals across the 12 core equity ETFs, rejected as a pattern). That cross-section was one
  set of 12 equity ETFs, 7 of them US styles that move together. Even 12-1 momentum did not rank it (baseline IC
  about 0).
  - This lens ranks within each class: 104 names in six classes, equity split into 39 / 27 / 11.
  - The US broad and style class (11 names) is close to VERDICT-016's set and will add few independent bets. It is
    **kept**:
    - AMP rank within every class;
    - dropping it because of VERDICT-016 would choose the universe by an earlier result;
    - the harness reads its breadth from the real correlation, so its small contribution is priced in.
- **VERDICT-014** (time-series timing of long-only ETFs, beaten by equal weight because the score inherits the
  drift). This lens is cross-sectional within class, so the shared class drift cancels in the rank. What can remain
  is static drift differences inside a class. The null-centred bar measures that (G42: within-class L3 null IC t
  −0.41; cross-class L1 +1.62).
- **Existing cards.** IDEA-066 and IDEA-070 are gates on a 12-1 rank (conditioners), not alpha cards for it.
  VERDICT-006 is the stock-level 12-1 (conditional). IDEA-064 is W6's own card. If W1 reaches 0.20, I search
  IDEAS.md again before drafting IDEA-072.

## 4. Harness and pass rule (unchanged from G42, with one change)

- Worlds, scores, IC test, book test (top-third long-only against equal weight of the same names) and bars are
  exactly as in G42. The bars are the 95th percentile of each lens's own **200** strength-0 worlds.
- **Change from G42:** the calibration increment comes from **200** worlds at planted $k$ = the plausible IC, not 20.
  - $k_{cal} = k \cdot IC / \text{increment}$, where the increment is the pooled realised IC at $k$ minus that at 0.
  - W1 scales its per-class vector by one common factor.
- **Pass:** calibrated power (200 worlds, both tests above their bars) ≥ 0.20 at the sourced IC. The Wilson 95%
  interval is reported.
- Seeds:
  - strength 0: 1000–1199;
  - planted at the plausible IC: 5000–5199;
  - calibrated: 9000–9199;
  - calibrated twice: 10000–10199 (reported, not a pass row).

## 5. What follows the result

- **W1 ≥ 0.20:** search IDEAS.md for a cross-sectional 12-1 card. If none, draft IDEA-072 with /idea-card and its
  EDA plan (`python -m knowledge.shared.eda new`). No data run.
- **W6 ≥ 0.20:** report to the lead before any card work.
- **Neither:** say what breadth or horizon would get there, and release IDEA-072.

## 6. Not done

- No real forward return paired with a score.
- No data after 2021-12-31.
- No screen, condition or review.
- No pool, factory_config or gate change.
- No paid data. No Notion.
