# IDEAS — the accumulating pool

> **This file is the `mechanism` layer of the [research second brain](../brain/README.md)** — it
> stays here rather than under `brain/` because 105 digest back-links point at it and the IDs are
> permanent. Its companions: [`brain/concepts/`](../brain/concepts/) holds the machinery these
> mechanisms are built from, [`brain/VERDICTS.md`](../brain/VERDICTS.md) holds what we actually tried,
> and [`brain/INBOX.md`](../brain/INBOX.md) is where an unclassified thought goes. Historical naming:
> `IDEA-NNN` means *mechanism*.

> **Stage 1 of 3. Nothing here is validated.** This file accumulates ideas and methodologies that
> make *initial* sense, harvested from the report digests in this library. Selection on economic
> merit is **stage 2**; validation, backtesting and rigor gates are **stage 3**
> (`alpha_research/research/`). See the purpose statement in [`INDEX.md`](INDEX.md).

> **Testability is a score, never a gate.** Ideas that cannot be tested on this platform today are
> kept, with the gap recorded. **Every entry is a transferable mechanism, not a house call** — if it
> could not be applied to a different market next year, it does not belong here.

*46 ideas from 10 reports, pooled from 57 raw candidates after 10 merges. Generated 2026-08-04; last pass 2026-08-15 (re-digest of `flows_gs_cta-bond-futures_2026-06-09` — one candidate merged into [IDEA-028](#idea-028) as a third source, one refinement recorded on [IDEA-010](#idea-010); **no new IDs, no renumbering, no score changes**, so the summary table below is unchanged). Interconnection pass 2026-08-17 — the citation network was made navigable (idea-to-idea, entry-to-digest, digest-to-pool, plus outward links to papers, studies and platform code) and nine mis-pointed cross-references were repaired; again **no score, wording or ranking changes**. See [How the pool interconnects](#how-the-pool-interconnects) to navigate it and the Calibration record for the repair list. Study pass 2026-10-24 — the first entries sourced from a platform study rather than a report: [IDEA-047](#idea-047) and [IDEA-048](#idea-048) from the [VIX cross-asset study](../studies/2026-10-18_vix_cross_asset/FINDINGS_LOG.md), and new evidence on [IDEA-001](#idea-001) (owner decision KNOW-5); no existing score changed. Track C pass 2026-10-28 — two entries for the Treasury duration track of EXECUTION_PLAN v2 §4: [IDEA-049](#idea-049) (duration carry + roll-down) and [IDEA-050](#idea-050) (the priced policy path); no existing score changed. Autopilot pass 2026-11-08 — two entries written from the research brief's themes in our own words: [IDEA-051](#idea-051) (dollar trend as a state for non-US assets) and [IDEA-052](#idea-052) (forced selling after vol spikes); no existing score changed. Autopilot pm pass 2026-11-08 — two more from the brief's themes, in our own words: [IDEA-053](#idea-053) (commodity curve carry) and [IDEA-054](#idea-054) (oil shocks reach equities slowly); no existing score changed. Autopilot pass 2026-11-10 — one entry from a recorded lesson (SCREEN-054) in our own words: [IDEA-055](#idea-055) (oil exposure diffuses across markets, the cross-sectional form); no existing score changed. Autopilot pm pass 2026-11-10 — one entry from recorded lessons (VERDICT-014/015) and the published seasonality literature, in our own words: [IDEA-056](#idea-056) (same-window returns repeat across years); no existing score changed. Re-triage pass 2026-11-11 (owner decision DX28, autopilot run 9 am, no trials) — each of the 39 unvalidated cards gained a dated `*triage:*` line naming its class and blocker: 18 testable now (14 of them process cards, which are studies rather than screens, plus IDEA-009, IDEA-044, IDEA-047 and IDEA-048), 9 waiting on a named dataset, 6 waiting on a named instrument, 6 not testable; IDEA-007, IDEA-014, IDEA-015 and IDEA-044 closed at triage (no trial); no score, status or wording changed. Autopilot pass 2026-11-13 (run 12 am, non-trial cards goal) — two entries from recorded lessons and the published literature, in our own words: [IDEA-057](#idea-057) (scale a fixed-weight book by its own variance) and [IDEA-058](#idea-058) (negative skew is paid across asset classes); no existing score changed. Interactive pass 2026-11-13 (research walkthrough with the owner) — one entry from the research brief, in our own words: [IDEA-059](#idea-059) (a lagging index catches up to its twin), closed at triage with a written prior; no existing score changed. Autopilot pass 2026-11-14 (run 14 am, non-trial cards goal, first use of the idea feed) — one entry from the research brief and the published literature, in our own words: [IDEA-060](#idea-060) (in contango the commodity holder is the payer: the curve state as a gate on a book's commodity sleeve), and a dated triage note on [IDEA-053](#idea-053); no existing score changed. Autopilot pass 2026-11-16 (run 17 pm, non-trial data goal) — the EIA history of NYMEX energy futures was ingested and verified, so [IDEA-060](#idea-060)'s data field moved to `in_lake` and its Testability was re-scored from 3 to 4 (total 11 to 12); no other score changed. Autopilot pass 2026-11-17 (run 18 pm, cards goal) — one entry from the research brief and the published literature, in our own words: [IDEA-061](#idea-061) (short hedgers pay the speculator), closed at triage with a written prior; a dated theme-pool triage note on [IDEA-058](#idea-058); no existing score changed. Autopilot pass 2026-11-19 (run 20 am, card goal) — one entry from the research brief and the published literature, in our own words: [IDEA-062](#idea-062) (long-run losers recover across national equity markets), selected for one screen with a written prior; no existing score changed. Autopilot pass 2026-11-25 (run 21 am, cards goal) — one entry from the published literature, in our own words: [IDEA-063](#idea-063) (the TIPS liquidity premium reverts), closed at triage with a written prior and a signal-alone check; no existing score changed. Researcher pass 2026-12-01 (etf-theme-xs, plan G2, card goal) — one entry from the published literature, in our own words: [IDEA-064](#idea-064) (equity baskets near their 52-week high keep rising, ranked across the theme pool), with a written prior, a `lead power` number and an EDA plan; reciprocal edges added on [IDEA-058](#idea-058) and [IDEA-062](#idea-062); no existing score changed. Research team pass 2026-12-01 (researcher futures-roots-xs) — one entry from the published literature, in our own words: [IDEA-065](#idea-065) (basis momentum across commodity curves), with a written prior and an EDA plan committed before any data run; edges added back on IDEA-053, IDEA-060 and IDEA-061; no existing score changed.*

---

## How to read a score

| | 5 | 3 | 1 |
|---|---|---|---|
| **Economic rationale** | names a counterparty who *must* trade, or a clearly compensated risk | plausible story, no identified payer | pattern with no mechanism |
| **Durability** | structural — mandates, regulation, plumbing on decade clocks; or an arithmetic identity | holds within a policy regime | likely arbitraged, or regime-bound with no way to detect the regime ending |
| **Testability** | data already in the lake | reachable public source | needs proprietary data (swaption vols, dealer inventory, OIS strips) |

`Total` is the unweighted sum (3–15) and is a **sorting convenience, not a verdict** — at stage 2 you
will weight these deliberately. An idea scoring 5/5/1 is not worse than one scoring 4/4/3.

**`IDEA-0NN` is a permanent handle, not a rank.** Digests cite these IDs, so an idea keeps its number
for life; re-scoring changes where it *sorts*, never what it is called. New ideas take the next unused
number wherever they land. Run `python3 scripts/check_ideas_integrity.py` after any pass that edits
this file — it verifies IDs are unique and anchored, the table matches and is sorted, scores sum to
their stated totals, and every cross-reference in the library resolves. Since 2026-08-17 it also
verifies that a cited ID **matches the slug the sentence describes** (a resolving ID pointing at the
wrong entry is the failure that survived two earlier passes), that anchor links point at their own id,
that `*related:*` edges are reciprocal, and that every relative link in the library is live.

---

## Card fields and lifecycle (WP-2.4, 2026-10-24)

Every entry carries a machine-read card under its edge block, so the funnel can queue it:

```
*card:* tradable via `etf` · evidence `novel` · family `ts_momentum` · data `in_lake` · role `alpha`
*role:* 2026-10-24 · only on a non-alpha card, right under *card:*: the evidence it is still useful (required once screened out)
*sketch:* one line — the signal you would code
```

| Field | Values | Meaning |
|---|---|---|
| tradable via | `etf` · `futures` · `options` · `signal_only` · `process` | how it would be traded today; `process` = a method that changes research or sizing, never queued as a trade |
| evidence | `documented` · `novel` | the DSR tier; `novel` (stricter) until the owner sets it — the signal ledger fixes it on the first screen |
| family | `ts_momentum` · `xs_momentum` · `carry` · `value` · `defensive_vol` · `macro_regime` · `flow_positioning` · `rates_curve` · `credit` · `mean_reversion` · `process` | the predicted correlation family — screens are counted and FDR-corrected per family |
| data | `in_lake` · `reachable` · `gap` | read off Testability (≥4 / 3 / ≤2) and checked against it |
| role | `alpha` · `conditioner` · `risk` · `method` | what the idea is *for* (owner decision 2026-10-24): `alpha` a standalone return stream; `conditioner` a state variable or gate that improves another signal or strategy; `risk` sizing, hedging or drawdown control; `method` a process — only on `tradable via process`, and a `process` card is never `alpha` |

**Status** is the lifecycle: `unvalidated` (in the pool) → `selected` → `screening` → `screened-pass` /
`screened-fail` → `proposal` → `formal-review` → `pooled`, or `graveyard` on a KILL. Each screen adds a
`*screen:*` line (date, verdict, signal spec, key numbers); a `screened-*` status without one fails the
integrity check. A card can carry several specs, so a verdict only moves status forward: a PASS sets
`screened-pass` (also from `screened-fail`), a FAIL never takes a card off `screened-pass`, and a card at
`proposal` or later, or in `graveyard`, keeps its status and only gains the line. The queue (`python -m alpha_research.ideas queue`) ranks `unvalidated` cards with role
`alpha` by the `queue_scoring` weights in `factory_config.yaml`; at most three cards are in
`selected`/`screening` at once.

**Role is not status.** Status says where an idea stands in the *alpha* funnel; role says what it is
for. A factor that fails the screen as standalone alpha can still help research indirectly — as a
conditioner, a risk input, or replicated in another market — so a `screened-fail` (or `graveyard`) card
with role `conditioner` / `risk` is a **research input, not dead**: it must carry a `*role:*` line (date
· the evidence it is still useful, with a link), and `python -m alpha_research.ideas inputs` lists every
conditioner / risk card with that evidence. Set it with
`python -m alpha_research.ideas role IDEA-0NN conditioner --date YYYY-MM-DD --note "..."`.

## Thesis (DX16, 2026-11-08)

Every card that could become a strategy (role `alpha`, `conditioner` or `risk`) states its economics
in a **Thesis** block, right after the *Statement* — the owner's three questions: why it should work
(信号的经济学原理), what money it earns (信号赚的是什么钱), and when it fails (信号什么情况下会失效).
Cards with role `method` change how research is done, not what is traded, and carry none.

```
**Thesis.**
- *Economic rationale:* why the signal should predict returns — the behaviour, constraint or risk behind it
- *What it earns:* **risk premium** — which risk the holder bears and who pays to shed it
  (or **mispricing** — who misprices which exposure, over- or under-priced, and why it persists;
  or **both**)
- *When it fails:*
  - a condition under which it should stop working · proxy `stock_bond_corr_positive`
  - a condition no proxy measures · not measurable: why
```

Each proxy is a named regime in `alpha_research/signals/regimes.py` (VIX levels and spikes, equity
drawdowns, rate moves, curve inversion, inflation, QE, hiking cycles, the zero bound, dollar rallies,
stock-bond correlation, post-2021). Specs copy the block into a `thesis:` field (outside the spec
hash); the adversarial review splits the recorded test by each proxy with
`python -m alpha_research.signals failtest <spec>`. `scripts/check_ideas_integrity.py` enforces the
grammar. Guide: [`docs/guides/strategy_thesis.md`](../../docs/guides/strategy_thesis.md).

---

## The pool at a glance

| # | Type | Idea | Econ | Dur | Test | Total |
|---|---|---|:--:|:--:|:--:|:--:|
| [001](#idea-001) | `regime` | **stock-bond-correlation-is-the-position-and-the-regime** | 5 | 5 | 5 | **15** |
| [002](#idea-002) | `structure` | **structure-geometry-vs-stated-view** | 5 | 5 | 4 | **14** |
| [003](#idea-003) | `method` | **moments-must-match-the-premium** | 4 | 5 | 5 | **14** |
| [004](#idea-004) | `method` | **risk-contribution-vs-capital-weights** | 4 | 5 | 5 | **14** |
| [005](#idea-005) | `signal` | **issuance-mix-taper-sector-loser** | 5 | 5 | 3 | **13** |
| [006](#idea-006) | `signal` | **mandate-rebalancing-is-contrarian-flow** | 5 | 5 | 3 | **13** |
| [007](#idea-007) | `regime` | **term-premium-not-risk-neutral-transmission** | 5 | 5 | 3 | **13** |
| [008](#idea-008) | `structure` | **leverage-aversion-premium** | 5 | 4 | 4 | **13** |
| [009](#idea-009) | `regime` | **hedge-efficacy-scales-with-crash-duration** | 4 | 5 | 4 | **13** |
| [010](#idea-010) | `risk` | **publication-date-ends-the-in-sample** | 4 | 5 | 4 | **13** |
| [011](#idea-011) | `risk` | **official-fx-reaction-function-overlay** | 4 | 4 | 5 | **13** |
| [012](#idea-012) | `risk` | **trailing-window-buffer-undersizing** | 4 | 4 | 5 | **13** |
| [048](#idea-048) | `method` | **vol-memory-has-two-speeds** | 3 | 5 | 5 | **13** |
| [049](#idea-049) | `signal` | **duration-carry-is-the-visible-term-premium** | 4 | 4 | 5 | **13** |
| [013](#idea-013) | `method` | **mechanical-replicant-as-fee-and-skill-audit** | 5 | 4 | 3 | **12** |
| [014](#idea-014) | `signal` | **reserve-satiation-crossing** | 5 | 4 | 3 | **12** |
| [015](#idea-015) | `signal` | **effective-vs-marginal-rate-refi-runway** | 4 | 5 | 3 | **12** |
| [016](#idea-016) | `regime` | **flat-balance-sheet-is-tightening** | 4 | 5 | 3 | **12** |
| [018](#idea-018) | `method` | **effective-breadth-discount-for-self-correlated-strategies** | 3 | 5 | 4 | **12** |
| [019](#idea-019) | `method` | **selector-must-span-total-expected-return** | 2 | 5 | 5 | **12** |
| [052](#idea-052) | `signal` | **vol-spike-sellers-overshoot** | 4 | 3 | 5 | **12** |
| [053](#idea-053) | `signal` | **commodity-curve-carry-pays-the-hedger** | 4 | 4 | 4 | **12** |
| [030](#idea-030) | `signal` | **wam-drift-reveals-tenor-demand** | 4 | 4 | 4 | **12** |
| [060](#idea-060) | `regime` | **contango-makes-the-commodity-holder-the-payer** | 4 | 4 | 4 | **12** |
| [061](#idea-061) | `signal` | **short-hedgers-pay-the-speculator** | 5 | 4 | 3 | **12** |
| [062](#idea-062) | `signal` | **long-run-losers-recover-across-markets** | 4 | 3 | 5 | **12** |
| [064](#idea-064) | `signal` | **baskets-near-their-high-keep-rising** | 4 | 3 | 5 | **12** |
| [066](#idea-066) | `regime` | **basket-momentum-goes-flat-after-a-two-year-loss** | 4 | 4 | 4 | **12** |
| [017](#idea-017) | `signal` | **capital-structure-valuation-wedge** | 4 | 4 | 3 | **11** |
| [063](#idea-063) | `signal` | **tips-liquidity-premium-reverts** | 4 | 4 | 3 | **11** |
| [065](#idea-065) | `signal` | **basis-momentum-pays-for-clearing-the-curve** | 4 | 3 | 4 | **11** |
| [067](#idea-067) | `signal` | **high-carry-futures-pay-the-risk-taker** | 4 | 3 | 4 | **11** |
| [068](#idea-068) | `signal` | **linked-baskets-lead-the-laggard** | 4 | 3 | 4 | **11** |
| [020](#idea-020) | `structure` | **buy-convexity-back-inside-the-risk-factor** | 5 | 4 | 2 | **11** |
| [021](#idea-021) | `signal` | **administered-price-cpi-wedge** | 4 | 4 | 3 | **11** |
| [022](#idea-022) | `method` | **forced-flow-response-function** | 4 | 4 | 3 | **11** |
| [023](#idea-023) | `structure` | **funding-leg-as-first-order-choice** | 4 | 4 | 3 | **11** |
| [024](#idea-024) | `method` | **horizon-match-regressors-to-instrument** | 3 | 5 | 3 | **11** |
| [025](#idea-025) | `method` | **sharpe-gain-is-diversification-not-leverage** | 3 | 5 | 3 | **11** |
| [026](#idea-026) | `risk` | **annualise-the-level-claim-against-the-competing-rate** | 3 | 4 | 4 | **11** |
| [027](#idea-027) | `method` | **risk-attribution-selects-hedge-instrument** | 3 | 4 | 4 | **11** |
| [028](#idea-028) | `method` | **decompose-the-headline-aggregate** | 2 | 5 | 4 | **11** |
| [047](#idea-047) | `regime` | **vix-term-inversion-depth-is-the-stress-state** | 3 | 4 | 4 | **11** |
| [051](#idea-051) | `signal` | **dollar-tightens-the-rest-of-the-world** | 4 | 3 | 4 | **11** |
| [054](#idea-054) | `signal` | **oil-shocks-reach-equities-slowly** | 3 | 3 | 5 | **11** |
| [055](#idea-055) | `signal` | **oil-exposure-diffuses-across-markets** | 3 | 3 | 5 | **11** |
| [056](#idea-056) | `signal` | **same-window-returns-repeat-across-years** | 3 | 3 | 5 | **11** |
| [057](#idea-057) | `risk` | **scale-the-book-by-its-own-variance** | 3 | 3 | 5 | **11** |
| [058](#idea-058) | `signal` | **negative-skew-is-paid-across-asset-classes** | 4 | 3 | 4 | **11** |
| [072](#idea-072) | `signal` | **momentum-ranked-within-each-asset-class** | 4 | 3 | 4 | **11** |
| [074](#idea-074) | `signal` | **treasury-auction-supply-pays-the-liquidity-provider** | 4 | 3 | 4 | **11** |
| [075](#idea-075) | `signal` | **macro-announcement-days-pay-the-risk-bearer** | 4 | 3 | 4 | **11** |
| [079](#idea-079) | `signal` | **index-hedgers-overpay-sell-the-straddle-when-vol-is-rich** | 4 | 3 | 4 | **11** |
| [081](#idea-081) | `signal` | **only-front-month-variance-is-paid-sell-the-calendar** | 4 | 3 | 4 | **11** |
| [029](#idea-029) | `regime` | **real-rate-buffer-supply-shock-reaction** | 4 | 4 | 2 | **10** |
| [031](#idea-031) | `regime` | **direction-of-travel-conditioning** | 4 | 3 | 3 | **10** |
| [032](#idea-032) | `method` | **base-rate-override-tell** | 3 | 4 | 3 | **10** |
| [033](#idea-033) | `method` | **fair-value-residual-not-level-zscore** | 3 | 4 | 3 | **10** |
| [034](#idea-034) | `structure` | **positive-carry-hedges-survive-the-committee** | 3 | 4 | 3 | **10** |
| [035](#idea-035) | `method` | **retail-access-revealed-preference-test** | 3 | 4 | 3 | **10** |
| [036](#idea-036) | `signal` | **threshold-proximity-dispersion** | 3 | 3 | 4 | **10** |
| [037](#idea-037) | `signal` | **tsmom-12m-sign-vol-scaled-cross-asset** | 3 | 3 | 4 | **10** |
| [038](#idea-038) | `method` | **ois-strip-level-vs-pace** | 2 | 5 | 3 | **10** |
| [050](#idea-050) | `signal` | **priced-policy-path-underestimates-the-cycle** | 3 | 3 | 4 | **10** |
| [069](#idea-069) | `signal` | **calendar-seasons-repeat-across-baskets** | 3 | 3 | 4 | **10** |
| [070](#idea-070) | `regime` | **basket-momentum-pauses-after-a-losing-month** | 3 | 3 | 4 | **10** |
| [071](#idea-071) | `signal` | **daily-trend-direction-with-vol-sizing-per-etf** | 3 | 3 | 4 | **10** |
| [073](#idea-073) | `signal` | **hedgers-pay-across-commodity-and-treasury-etfs** | 4 | 3 | 3 | **10** |
| [039](#idea-039) | `method` | **backstop-censors-the-tail** | 3 | 4 | 2 | **9** |
| [040](#idea-040) | `regime` | **positioning-saturation-one-sided-flow** | 3 | 3 | 3 | **9** |
| [041](#idea-041) | `risk` | **count-independent-estimates-not-outputs** | 2 | 5 | 2 | **9** |
| [059](#idea-059) | `signal` | **lagging-index-catches-up-to-its-twin** | 3 | 3 | 3 | **9** |
| [076](#idea-076) | `signal` | **option-expiry-hedge-unwind-lifts-the-expiry-week** | 3 | 2 | 4 | **9** |
| [077](#idea-077) | `signal` | **month-end-cash-needs-pay-the-turn-of-month-buyer** | 3 | 2 | 4 | **9** |
| [042](#idea-042) | `method` | **free-float-denominator-and-market-specific-beta** | 3 | 3 | 2 | **8** |
| [043](#idea-043) | `method` | **publisher-credibility-ledger** | 2 | 3 | 3 | **8** |
| [044](#idea-044) | `regime` | **sentiment-extreme-needs-driver-check** | 2 | 3 | 3 | **8** |
| [045](#idea-045) | `regime` | **premium-scales-with-priced-dispersion** | 2 | 1 | 3 | **6** |
| [046](#idea-046) | `structure` | **calendar-clustered-trigger-resolution** | 1 | 2 | 2 | **5** |

**Composition:** 9 signal · 17 method · 9 regime · 5 risk · 6 structure

---

<a id="how-the-pool-interconnects"></a>
## How the pool interconnects

*Every entry carries an edge block under its `*applies to:*` line — `*related:*` to other ideas,
and where they exist `*literature:*` (paper notes), `*study:*` (book studies) and `*platform:*`
(the code or strategy the idea bears on). The relations are read off the merge record, the
deliberate non-merges and the entries' own reasoning; they are not topic similarity.*

**Shape.** 83 reciprocal relations across the 46 ideas — every edge navigable from both ends, every
idea connected (degree 2–6), and the pool is **one single component**, not clusters of unrelated
readings. Six hubs carry degree 6: [IDEA-003](#idea-003) (moment matching),
[IDEA-018](#idea-018) (effective breadth), [IDEA-020](#idea-020) (convexity inside the factor),
[IDEA-026](#idea-026) (annualise the level claim), [IDEA-031](#idea-031) (direction of travel),
[IDEA-042](#idea-042) (free float). That these six are all *methods* rather than signals is the same
finding the calibration record reaches from the score distribution — this pool is long durable
method and short durable signal.

**Edge kinds.** `contrast` / `not merged` marks ideas deliberately kept apart, and those are the
load-bearing ones — they record a distinction someone already had to think through
([IDEA-005](#idea-005) vs [IDEA-006](#idea-006) carry opposite flow signs and must never be
aggregated; [IDEA-018](#idea-018) vs [IDEA-041](#idea-041) differ by having a code path).
`tension` marks pairs that discipline each other ([IDEA-042](#idea-042) shrinks
[IDEA-005](#idea-005)'s own 3–6bp claim to ~1.2bp). Everything else names the direction of
dependence in plain words.

**The six families.** A reading order for anyone entering the pool cold:

| Family | Ideas | What holds it together |
|---|---|---|
| Balanced-portfolio construction | [001](#idea-001) [004](#idea-004) [008](#idea-008) [025](#idea-025) [022](#idea-022) [009](#idea-009) [034](#idea-034) | Every diversification claim is an unpriced correlation position, and the financing leg is where the claimed edge is not |
| Evaluation statistics & research epistemics | [003](#idea-003) [018](#idea-018) [010](#idea-010) [013](#idea-013) [041](#idea-041) [019](#idea-019) [043](#idea-043) [032](#idea-032) [037](#idea-037) [028](#idea-028) | What a statistic can and cannot see, and how many independent estimates sit behind a number |
| Central-bank plumbing & free float | [014](#idea-014) [016](#idea-016) [042](#idea-042) [005](#idea-005) [030](#idea-030) [007](#idea-007) [039](#idea-039) [012](#idea-012) | Reserves, issuance calendars and price-insensitive holders — measured in the unit that binds |
| Carry, convexity & direction of travel | [020](#idea-020) [031](#idea-031) [033](#idea-033) [045](#idea-045) [024](#idea-024) [023](#idea-023) [026](#idea-026) [011](#idea-011) [002](#idea-002) | The same level is two states depending on how you got there, and the tail is bought back inside the factor |
| Positioning & forced flow | [006](#idea-006) [022](#idea-022) [036](#idea-036) [040](#idea-040) [046](#idea-046) [035](#idea-035) | Who must trade, in which direction, and whether they have room left |
| Macro measurement wedges | [015](#idea-015) [021](#idea-021) [028](#idea-028) [038](#idea-038) [029](#idea-029) [017](#idea-017) [027](#idea-027) [044](#idea-044) | Split the arithmetic part from the behavioural part before treating a print as information |

*Families are a reading aid, not a partition. [022](#idea-022) (forced flow) and
[028](#idea-028) (decompose the aggregate) each sit in two, and the `*related:*` edges cross family
lines freely — which is why the graph is one component rather than six.*

---

## Essence of each report

*What the report fundamentally says once the house view is stripped out, and the lesson that outlives the call.*

### 2012 · factor_bridgewater_risk-parity_2012

- **In one line:** A 60/40 portfolio is not a diversified portfolio but a levered equity bet in disguise — roughly 90% of its risk is equities — so balance must be defined on risk contribution across macro environments and reached with leverage, not on capital weights.
- **Core mechanism:** Because equity volatility is about 3x bond volatility, capital weights systematically misdescribe risk weights; equalizing risk contribution across the growth x inflation quadrants and levering the low-vol sleeves removes the single-regime concentration that makes 60/40 fragile. The entire construction is collateralized by one unstated assumption — that the stock-bond correlation stays near its historically negative value.
- **Market:** Cross-asset / multi-asset allocation: US equities, nominal government bonds, inflation-linked bonds, commodities
- **Load-bearing number:** Equity volatility is approximately 3x bond volatility, which implies approximately 90% of a 60/40 portfolio's risk sits in equities
- **What it teaches:** Measure the exposure you actually hold, not the one your weights are labelled with — and recognize that every diversification claim is an implicit correlation position. Name that position, name the macro state that flips its sign, and you have converted a framework argument into a testable, stress-able construction. Also: a note that presents only descriptive statistics (vol ratios, taxonomies, quadrant maps) and no inferential ones is telling you where its author declined to look.

### 2013 · factor_aqr_managed-futures_2013

- **In one line:** Nearly all managed-futures returns are one mechanical rule — long/short each market on the sign of its trailing 12-month return, sized to constant volatility, aggregated across four asset classes — and that rule paid across 67 markets and 135 years while doing best in the deepest equity drawdowns.
- **Core mechanism:** A deliberately slow signal only flips after a move has already persisted for months, so the same latency that bleeds money in choppy markets converts protracted repricings into profit; volatility scaling makes ~67 weakly-related versions of that same bet combinable into one portfolio, and the resulting ensemble — not manager skill — is what the CTA industry sells at hedge-fund fees.
- **Market:** Cross-asset futures (equity index, government bond, FX, commodity) and the managed-futures / CTA industry as an asset class
- **Load-bearing number:** R^2 > 0.9 from regressing CTA index monthly returns on the synthetic vol-scaled 12-month TSMOM strategy (dimensionless); the supporting numbers are Sharpe ~0.7 over 1880-2012 and ~0.9 post-1985, net of estimated transaction costs.
- **What it teaches:** When a strategy has no identifiable counterparty paying for it, its credibility has to be bought two ways: with sample breadth (independent markets and regimes) and with a mechanism deducible from the rule's own construction. The deeper lesson is that both are double-edged here — the slow signal that gives trend its crisis hedge value also makes that hedge conditional on crash *duration*, and the correlated cross-market positioning that produces crisis alpha is exactly what shrinks 67 markets x 135 years to far fewer effective independent observations. Separately: always price an active industry against the cheapest mechanical replicant of it, and read a vendor's publication date as the end of the in-sample period.

### 2025/11 · rates_gs_vol-strategies_2025-11-13

- **In one line:** Selling rates volatility harvests a real 10-20% implied-over-realized premium, but it cannot be timed off how cheap or rich implied vol looks against its own history — only against a fundamentals-implied fair value, and only when vol is both rich and already falling; and the resulting short-convexity payoff must be paired with long convexity and judged on its tail rather than its Sharpe.
- **Core mechanism:** End users structurally overpay for crash protection, so implied vol exceeds subsequently-realized vol by 10-20%; but the *level* of implied vol is itself 70-85% explained by observable macro fundamentals (consensus forecast dispersion for growth/inflation/policy, plus distance from the neutral policy rate), so a level-based valuation signal is mostly measuring fundamentals and only faintly measuring the premium. The harvestable edge is the residual from that fair value, and its size is state-dependent on how much path uncertainty the forward curve is currently pricing.
- **Market:** Rates volatility — USD/EUR/GBP/JPY swaptions (delta-hedged ATM straddles, 1m-10y expiries x 2y-30y tails), 2003-2025 sample; plus vol-carry as a multi-asset overlay benchmarked against equities, Treasuries and 60/40.
- **Load-bearing number:** Return-to-vol ratio ~1.9 in the richest-and-falling quintile vs ~0.2 in the cheapest quintile (Exhibit 13; delta-hedged straddle selling, subsequent 3-month returns, 2003-2025). Everything the report recommends over a naive always-on vol-selling program rests on this ~9x spread. Runner-up: adj. R^2 of 0.7-0.85 for the macro fair-value regression at short expiries.
- **What it teaches:** A valuation signal is only as good as the fair-value model sitting behind it. Z-scoring a level against its own history silently assumes fair value is constant — false whenever the level is driven by observable, slow-moving fundamentals, in which case the z-score measures the fundamentals and not the premium. Second lesson: derive the strategy's P&L identity before choosing its evaluation statistic; a payoff quadratic in a state variable is mechanically asymmetric, and mean-variance statistics are structurally blind to exactly the risk that differentiates it.

### 2026/01 · economics_gs_japan-outlook_2026-01-06

- **In one line:** Stripped of the house call, this is a note about mechanically-driven numbers masquerading as fundamentals: a fiscal ratio improving on legacy coupon arithmetic, a growth rate 'decelerating' on base effects, and an inflation path bent below target by legislated price cuts — none of which say what they appear to say.
- **Core mechanism:** The debt-dynamics identity D_t/Y_t − D_{t-1}/Y_{t-1} ≈ (r−g)·D/Y − PB/Y, where r is the *effective* rate on outstanding debt (interest paid ÷ debt stock), not the marginal market rate. A large stock of long-dated ultra-low-coupon JGBs keeps r far below both nominal growth and current market yields, so debt/GDP falls automatically and independently of the primary balance — until that stock refinances at today's rates over the next 10–15 years, at which point the 'natural decline' disappears with no policy change at all.
- **Market:** Japan macro — JGBs, USD/JPY, BOJ policy path. The transferable machinery applies to any post-ZIRP sovereign and to any corporate issuer that termed out debt at 2020–21 coupons.
- **Load-bearing number:** r − g = 3.1pp (FY2025 effective government interest rate 0.8% vs nominal GDP growth 3.9%, the widest gap since 1980), which mechanically delivers ≈ −7pp/year of debt/GDP decline and is the sole support for the 'fiscal soundness holds' headline.
- **What it teaches:** Before treating any macro or fiscal ratio as information, split it into the arithmetic part (stock/coupon effects, statistical carryover, legislated one-offs, survey methodology changes) and the behavioural part. The arithmetic part is forecastable from public calendars and carries zero information about the future — yet it is what headlines and reaction functions respond to. Second lesson: count the *estimated* nodes in a forecast tree, not the conclusions. A note with three pillars resting on one regression has one pillar, and positions expressing those three pillars are one position.

### 2026/04 · macro_gs_jpy-macro-trading_2026-04-07

- **In one line:** When a central bank tapers its bond purchases while the sovereign changes its issuance mix, the publicly announced calendar tells you which specific curve sector loses its price-insensitive buyer — and that sector-level supply/absorption arithmetic out-forecast a demand-side macro model by 67bp of 10y yield over seven months.
- **Core mechanism:** Sector-specific supply/absorption imbalance rather than a level view: cutting ultra-long issuance by more than mandated life-insurer buying capacity structurally over-bids the 40y, while rinban tapering and liquidity-tap reallocation push net supply into the 10y, which unlike the 2y has no already-priced hike cushion — so the 10y must cheapen against both neighbours regardless of where the policy rate ends up. Everything else in the note (swap spreads, meeting-OIS steepeners, payer structures, short JPY) is the same short-belly position re-expressed, levered to an asserted equilibrium real rate.
- **Market:** JGBs and JPY rates/FX — 10y cash and swap sector, 10s40s and 2s10s40s curve, 5y/10y asset swap spreads, BoJ meeting-dated OIS, USD/JPY spot and JPY swaptions
- **Load-bearing number:** 43bp — the gap between the desks' 1.75% BoJ terminal rate (an asserted r* of -0.25%) and the ~1.32% implied by the Jan-2027 meeting-dated OIS, i.e. ~1.7 unpriced hikes. Seven of the twelve trades are levered to this one unestimated parameter. The auditable counterpart is the supply arithmetic: a 0.75trn JPY/month ultra-long issuance cut against a 0.6trn JPY/month maximum lifer absorption pace.
- **What it teaches:** Score a sell-side note's direction and its packaging separately — the direction call is free for the dealer to publish and was right twice, while the structures (zero-cost payer ladder capped at 10bp, delta-exchanged receivers with a breakeven above two of the three realized-vol regimes the desk itself measured, a range-accrual citing 'competitive GS funding level') are inventory and at least one caps the very view it claims to express. Second: public plumbing quantities — issuance calendars, taper schedules, mandated-buyer capacity — can beat a demand-side macro forecast on RELATIVE sector performance even when nobody can forecast the level. Third: a clean mechanism that has not moved the price for ten months is evidence the mechanism is not the marginal driver, and restating it is not analysis.

### 2026/05 · rates_gs_fed-balance-sheet_2026-05-21

- **In one line:** A central bank's monetary stance is set by reserves relative to *bank* balance sheets, not by the size of its own — and because currency, the Treasury's cash account and the banking system all grow with nominal GDP, the balance sheet must expand ~\$25bn/month just to hold reserves constant, so 'flat' is a tightening and the shrink debate is really a one-time level question dressed up as a flow question.
- **Core mechanism:** Reserves are the residual claim on the central bank's asset side after autonomous, nominal-GDP-linked liabilities (currency in circulation, the government's cash account) are satisfied, while regulated banks' demand for reserves scales with their own assets and turns inelastic near satiation. The price of overnight secured funding relative to the policy floor (tri-party GC repo minus IORB) is the observable that reveals where that satiation point sits — which is why the whole analytical edifice rests on one regression of that spread on reserve supply.
- **Market:** US rates — front-end funding (tri-party GC repo vs IORB), T-bills, Treasury duration and 2s10s; generalizes to any central-bank reserve system (ECB, BoJ, EM central banks with fast currency growth).
- **Load-bearing number:** \$25bn/month (\$300bn/yr) of steady-state Fed asset growth required merely to hold reserves at 11% of bank assets — independently reconciled at \$24.2bn/mo on live FRED inputs (\$9.06bn currency + \$10.59bn bank-asset matching + \$4.55bn TGA).
- **What it teaches:** Measure policy in the units of the constraint that actually binds (reserves ÷ bank assets), not the units of the press release (total assets) — the two are near-uncorrelated week to week. And when a stress spread normalizes in the same window that a backstop facility was widened, the parameter is unidentified: 'how much room is there' silently becomes 'how far can we lean on a facility never tested at scale.' The corollary is that any estimate of resilience, or any tail hedge priced off history, must be dated against the backstop regime that generated the sample.

### 2026/06 · flows_gs_cta-bond-futures_2026-06-09

- **In one line:** Stripped of the call, this note says the useful object in a positioning read is not the estimated position level but the shape of the conditional flow response — how much a rule-bound cohort must buy or sell under each price path — and that shape just collapsed from one-sided to two-sided.
- **Core mechanism:** Trend-following funds trade by pre-committed rules on price versus momentum thresholds under a volatility target, so given an estimate of their current position their future flow is a near-deterministic function of the price path; when the position sits at its risk-budget bound and a market sits close to its threshold, the forward flow distribution becomes one-sided and the resolution of that state is clustered on the public macro calendar.
- **Market:** Global government bond futures — UST (TU/FV/TY/US), Bund/Bobl/Schatz (RX/OE/DU), long Gilt, JGB; systematic positioning and flow, not fundamental rates valuation
- **Load-bearing number:** 1-month base-case projected CTA flow: +\$36.7m DV01 → −\$3.8m DV01 week-over-week (a ~\$40.5m DV01 swing, and a sign flip). Every conclusion in the note is that sign flip; the −\$128.9m DV01 net position level is only the stock it is measured against. ⚠️ **This number does not reconcile to its own components — flagged 2026-08-11, resolved 2026-08-15.** The nine per-contract figures the note publishes for that same 1-month base case (TU −1.0, FV +0.0, TY +3.0, US +2.7, RX −2.2, OE −2.2, DU −1.9, Gilt −2.1, JGB +3.5) sum to **−\$0.2m**, not −\$3.8m. Extending the check to all four published scenario cells settles what kind of gap it is: residuals of +\$0.4m (1wk base, 9% of headline), +\$10.3m (1wk Up, 50%), −\$3.6m (1mo base, 95%) and +\$24.5m (1mo Up, 18%) — **every one sign-matched to its headline and scaling with the scenario**, which is the signature of an omitted market set rather than an arithmetic error (Figure 1 is captioned "by Country/Region" while the prose names only nine contracts). So the note is internally consistent and *less* usable than that sounds: in the only cell where the full named set is published it sums to flat, and **≈95% of the load-bearing −\$3.8m is supplied by markets never identified.** The 1-week figure (+\$11.9m → +\$4.5m, 91% attributed) is the better-supported half.
- **What it teaches:** Three things outlive the call. First: for any cohort whose trading rule you can approximate and whose capacity is bounded, model the flow response function (∂position/∂price across scenarios and horizons), not the position — the level is a stock that tells you nothing about what happens next, the derivative is the tradable object. Second: this note reports six scenario numbers descending from one undisclosed model, so it contains one piece of evidence, not six. Count independent models, never numbers. Third *(added 2026-08-11)*: **conditional flow is convex in distance-to-trigger.** The note's own grid shows the US leg contributing ~nothing in the base case yet supplying the single largest Up-scenario flow (US +29.6m, above every European contract) — because the distance a laggard must traverse to reach its trigger is also the size of the position that must be covered when it does. The modal path and the tail rank the same markets in opposite order, so "quiet" and "low risk" are not the same statement. The desk never draws this out; it is the most reusable thing in the note. Standing corollary, sharpened 2026-08-15: **always sum a published breakdown against its own headline, then test the residual.** Summing is the free integrity check; the residual's *sign coherence across cells* is what tells you whether you are looking at an error (discard) or an omitted component set (keep the claim, discount it by the unattributed fraction). Here it is the latter, and the unattributed fraction of the note's conclusion is ~95%.

### 2026/07 · crossasset_gs_goal-kickstart_2026-07-27

- **In one line:** When the identified source of drawdown risk is valuation rather than deteriorating growth, and when compensation for corporate risk is unevenly distributed across the capital structure, the right response is to change the *instrument* of risk-taking (convexity, uncapped claims, non-bond diversifiers) rather than the *level* of it.
- **Core mechanism:** Risk-taking capacity is high and fundamentally supported (growth factor elevated, policy/dollar factors neutral), while the price of bearing corporate risk is asymmetric across the capital structure: credit spreads sit in their richest decile because mandate-constrained buyers must own them, while equity multiples sit near their median. Because the flagged drawdown risk attributes to valuation — a persistent level with no timing content and an exogenous trigger — a linear short bleeds and time-limited convexity is the efficient expression, whereas growth-attributed risk would trend and justify simply cutting exposure.
- **Market:** Cross-asset tactical allocation — global equities, US/EUR IG and HY credit, government bonds, USD/JPY, oil; expressed via index options and FX options.
- **Load-bearing number:** The capital-structure valuation wedge: IG/HY spreads at the 91st-98th historical percentile (US HY 279bp, EUR HY 256bp) against S&P 500 12m forward P/E at the 58th percentile (19.8x) — roughly a 35-40 percentile-point gap, on which the entire underweight-credit / equity-via-convexity stance rests. Second load-bearing item: the ~20-25% probability of a >20% 12m S&P drawdown attributed almost wholly to the valuations bucket.
- **What it teaches:** Two things outlive the call. First: the *attribution* of a risk estimate, not its level, determines the correct hedging instrument — a 20% drawdown probability sourced from valuation and one sourced from a growth downturn call for opposite trades (convexity vs beta reduction). Second: when two claims on the same underlying cash flows are priced at very different percentiles of their own histories, the gap is usually manufactured by buyers who are mandated into one of them and cannot substitute — so take the risk in the instrument where you are actually paid for it.

### 2026/07 · flows_gs_japan-savings-jgb-demand_2026-07-20

- **In one line:** Japan's two savings-repatriation measures cannot reprice the JGB curve, because the mechanical rebalancing flow GPIF already runs (~JPY17tn/yr) exceeds the entire discretionary room the policy would unlock, and whatever price effect exists is delivered over 2-4 years at a rate hundreds of times smaller than the market's weekly noise.
- **Core mechanism:** A benchmark-band-constrained asset owner's flow is a mechanical function of relative sleeve returns, not of policy intent, so an announced 'reallocation' supplies signalling rather than new quantity; the price effect is then just (incremental purchase / free float) x an estimated supply-sensitivity beta, spread over the horizon implied by the observed 1-2ppt/yr adjustment speed — which collapses it to 0.014-0.058bp/week against 8bp/week of realised movement.
- **Market:** JGBs / JPY rates — 30y JGB swap spreads (asset swaps), 20y/30y cash JGBs, USD/JPY; generalises to any sovereign bond market with a large statutorily benchmarked domestic asset owner (NBIM, NPS, Dutch pensions, SOMA-adjacent free-float questions).
- **Load-bearing number:** USD 75bn of incremental GPIF JGB purchases (4ppt of a USD 2.8tn portfolio) mapped to 3-6bp on 30y JGB swap spreads, against an 8bp round trip in that same spread inside one week. The USD 75bn is the weakest link: the note's own AUM x band x 80-90% JGB share gives USD 90-101bn (USD 112bn gross), so 75bn implies a 67% JGB share and an AUM of USD 1.88tn; run honestly (Q=112bn, beta=1, free float ~USD 6.4tn) the answer is ~1.75bp.
- **What it teaches:** How to convert a flow narrative into a price effect and then into a per-unit-time signal-to-noise ratio before trading it — and that 'flow' without a sign convention is not a signal at all: mandate-driven rebalancing is contrarian and stabilising (cannot trend), momentum-driven CTA flow is destabilising (can trend), and the two must never be aggregated. Secondarily: a headline quantity that is a product of two independently estimated inputs must have each input verified separately, because errors in opposite directions (understated quantity, overstated sensitivity) produce a plausible-looking product that is not a base case.

### 2026/07 · macro_gs_em-trader_2026-07-30

- **In one line:** A common macro shock prices the EM cross-section almost entirely through a handful of global factors, so the tradable content sits in construction — which statistic you rank on and which leg you fund in — and in the residual, not in the direction of the shock itself.
- **Core mechanism:** EM FX returns are dominated by a small common factor set (equities, oil, copper, US 10y real yields) with the USD as the single largest common volatility factor, so the risk-adjusted return of a carry book is set more by the funding leg and the ranking statistic than by which long you pick (switching funder USD to EUR raises MXN carry-to-vol by 2.07x on the note's own numbers, more than the spread between any two longs in the same carry cohort). The selection statistic itself, carry divided by 3m realised vol, is a first-two-moment ratio built on only the carry half of expected return, applied to the canonical negatively-skewed premium — so it discards the spot forecast printed twenty pages later in the same document and is blind to the crash risk that is the premium's entire economic justification.
- **Market:** EM FX spot and 12m carry (COP, BRL, MXN, INR, ZAR, IDR, THB, PLN, ILS, CLP vs USD and EUR), with secondary reads on EM local 10y rates, EM sovereign USD credit supply, and MSCI EM equities
- **Load-bearing number:** +0.90% per 3 months (+3.6% annualised) — the entire recommended long/funder book marked to the firm's own 3-month forecast table, before transaction cost, against constituent implied 3m vols of 5-14% (i.e. an ex-ante Sharpe well under 0.5 on the author's own inputs). Secondary: the 2.07x MXN carry-to-vol uplift from funding in EUR rather than USD (= 1.49x carry x 1.39x less vol, implied by a 12m USD-EUR differential of 1.46pp).
- **What it teaches:** A ranking statistic must span both the components and the moments of the payoff it is meant to proxy. If a selector uses one component of expected return (carry) while a forecast of the other (spot) exists, rank-correlate them before trusting it — here that correlation is Spearman +0.19 across 21 currencies. If the premium exists to compensate crash risk, a mean-variance ratio is the statistic least able to separate a well-paid tail from an unpaid one. Both failures are invisible to the author because the selector is chosen for observability, not for fidelity to the payoff — and they recur across desks and years, so treat them as a standing audit rather than a one-off critique.

---

## The ideas

<a id="idea-001"></a>
### IDEA-001 · stock-bond-correlation-is-the-position-and-the-regime

`regime` · **status: screened-fail** · **15/15**
*source:* [2012 · factor_bridgewater_risk-parity_2012](2012/factor_bridgewater_risk-parity_2012.md) , [2026/07 · crossasset_gs_goal-kickstart_2026-07-27](private/2026/07/crossasset_gs_goal-kickstart_2026-07-27.md) **← independent arrival in 2+ reports**
*applies to:* Any multi-asset portfolio; SPY vs TLT/DGS10 directly, and the same growth-vs-inflation shock test on Bunds/Euro Stoxx, JGBs/TOPIX, Gilts/FTSE. Actionable decision is the CTA/real-asset allocation size.
<!-- edges -->
*related:* [IDEA-004](#idea-004) measures it · [IDEA-008](#idea-008) supplies the premium · [IDEA-025](#idea-025) prices the financing leg · [IDEA-009](#idea-009) picks the diversifier when the sign flips · [IDEA-022](#idea-022) who is forced to rebalance · [IDEA-047](#idea-047) the other stress-state variable · [IDEA-049](#idea-049) decides whether duration is paid as a hedge or as a premium
*literature:* [bridgewater2012](../papers/paper_notes_bridgewater2012.md) · [campbell_shiller_1988](../papers/paper_notes_campbell_shiller_1988.md)
*study:* [2026-03-29_expected_returns_ilmanen](../books/2026-03-29_expected_returns_ilmanen/er_book_briefing.md) · [2026-10-18_vix_cross_asset](../studies/2026-10-18_vix_cross_asset/FINDINGS_LOG.md)
*card:* tradable via `etf` · evidence `novel` · family `macro_regime` · data `in_lake` · role `conditioner`
*role:* 2026-10-27 · fails as alpha (rolling-ρ and HMM quick screens, IC ≈ 0) and as a standalone gate (ρ > 0 → 60/40 bond leg to cash: +0.15% in the worst 10% of 60/40 months at matched vol, t 1.55, BH p 0.80 with 12 trials), but the hedge failure shows up with the right sign in the one positive-ρ crisis (Sep 2022: −5.8% vs −7.4%) — kept as an input for the Phase 5 allocator; see `alpha_research/research/conditions/cond_sbcorr_gate_6040_bond_leg/results.md`
*sketch:* rolling 63/126d SPY–TLT correlation sign (growth vs inflation shock mix) sets the bond weight and switches the diversifier to trend/real assets when positive
*screen:* 2026-10-26 · **FAIL** · [`stock_bond_corr_regime_idea001`](../../alpha_research/research/signals/stock_bond_corr_regime_idea001/signal.yaml) · spec `def9b1063282` · IC 0.002 (NW t 0.08, BH p 1.0); loses to equal_weight, inverse_vol, momentum_12_1
*screen:* 2026-10-26 · **FAIL** · [`stock_bond_hmm_regime_idea001`](../../alpha_research/research/signals/stock_bond_hmm_regime_idea001/signal.yaml) · spec `db0b9ffbc9de` · IC -0.001 (NW t -0.02, BH p 1.0); loses to equal_weight, inverse_vol, momentum_12_1; half-life below the rebalance period

**Statement.** The stock-bond correlation sign is both a position you implicitly hold and the regime variable that selects your diversifier. Growth shocks make bonds hedge equities; inflation/discount-rate shocks make them fall together. Any risk-balanced or levered balanced portfolio is economically short that correlation, so size on the prevailing shock mix rather than the historical average, and when the sign turns positive buy diversification elsewhere (trend, real assets, options) instead of rebalancing into bonds.
**Thesis.**
- *Economic rationale:* Which shock dominates sets the stock-bond correlation: growth shocks make bonds hedge equities, inflation and discount-rate shocks make them fall together. Benchmark allocators rebalance into bonds whatever the sign, so a book sized on the prevailing sign stops paying for a hedge that no longer hedges.
- *What it earns:* **risk premium** — the diversification premium for holding the state in which stocks and bonds fall together; as a conditioner it earns by timing that risk — holding duration while it insures equities and real assets when it does not.
- *When it fails:*
  - an inflation shock flips the correlation faster than a 63–126 day window can see · proxy `rates_rising`
  - central-bank buying lifts stocks and bonds together, so leaving bonds gives up their rally · proxy `qe_expanding`
  - a deep equity crash turns the correlation negative again within weeks · proxy `equity_bear`

**Mechanism — who pays, why it persists.** This is the compensated risk itself, not an anomaly — someone must hold the state where everything falls at once, and you are paid a diversification premium for being that holder. The sign is set by a discount-rate identity: under growth shocks cash-flow and discount-rate news oppose; under inflation shocks the discount-rate channel dominates both. Constrained counterparty: benchmark-mandated 60/40 allocators, target-date glidepaths and LDI schemes mechanically rebalance into bonds regardless of whether the correlation still makes them a hedge, and have no permission to change diversifier.

| | | |
|---|:--:|---|
| Economic rationale | **5/5** | Cleanly identified compensated risk with an economic account of the sign flip, plus a named mandated counterparty who eats the diversification shortfall. Independent arrival from a 2012 risk-parity note and a 2026 cross-asset note. |
| Durability | **5/5** | Rooted in monetary-policy regime and inflation anchoring — the 1970s-80s positive era and 1998-2020 negative era each ran ~two decades. Supplies the mechanism for the switch, so it survives the switch. |
| Testability | **5/5** | Verified: SPY, TLT, DGS10, T10YIE, CPIAUCSL all resolve through get_data. T5YIE and DFII10 sit in treasury_yields.parquet but raise ValueError — one registry line each, not a data gap. |

**Evidence so far.** Descriptive and partly self-contradictory. GOAL Exhibit 49 documents the +0.4 to +0.7 correlation shift since 2024; the risk-parity note cites 2022 as a single ex-post counterexample. No systematic regime classification, no count of prior positive-correlation episodes, no ex-ante test. GOAL Exhibits 21-22 show vol-target and momentum overlays recently underperforming static 60/40, cutting against the naive prescription — worth keeping. *Added 2026-10-24 from the [VIX cross-asset study](../studies/2026-10-18_vix_cross_asset/FINDINGS_LOG.md):* daily SPY–TLT correlation went from −0.42 (2003–2020) to +0.05 (2021 – Mar 2025); in SPY's worst 10% of months TLT returned +4.1% before 2021 and −5.2% after (only 7 post-2021 months), and on VIX shock days TLT's +1.0% cushion shrank to +0.2%. One regime over ~4 years, overlapping windows, no significance test — descriptive support for the sign flip, still no ex-ante classification. *Added 2026-10-26 from the quick screens:* as a return predictor the regime fails — trailing 126d ρ (which turned positive May 2021) and a 2-state HMM both give 21d IC ≈ 0 on TLT/IEF (−ρ) and TIP/GLD/GSG (+ρ), below every baseline; the HMM's states split by volatility after 2016 and missed the switch ([results](../../alpha_research/research/signals/stock_bond_hmm_regime_idea001/results.md)). The hedging reading (bond leg of a balanced book) is still untested.

**To test later.** SPY and TLT/IEF daily returns (in lake); FRED CPIAUCSL, T10YIE, T5YIE, DGS10, DFII10, INDPRO/PAYEMS for the growth leg; rolling 60d/126d correlation plus a shock decomposition labelling each month growth- or inflation-dominated; a self-built TSMOM composite for the trend-diversifier leg.

<a id="idea-002"></a>
### IDEA-002 · structure-geometry-vs-stated-view

`structure` · **status: unvalidated** · **14/15**
*source:* [2026/04 · macro_gs_jpy-macro-trading_2026-04-07](private/2026/04/macro_gs_jpy-macro-trading_2026-04-07.md)
*applies to:* Any packaged derivative sold alongside a directional view: swaption ladders and 1x2s in rates, structured notes and autocallables in equities, range accruals and dual-currency deposits in FX, accumulators in commodities.
<!-- edges -->
*related:* [IDEA-020](#idea-020) same convexity geometry, sell side · [IDEA-043](#idea-043) score direction and packaging apart · [IDEA-026](#idea-026) a target with no horizon
*card:* tradable via `process` · evidence `novel` · family `process` · data `in_lake` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **testable now** · blocked by: none · process card: a geometry audit of a structure needs no data; a study or a review checklist item, never a screen

**Statement.** Compute a packaged trade's payoff geometry independently of its label before accepting it: maximum profit, the point at which being right stops paying, and the breakeven expressed in the same units as the seller's own volatility statistics. A direction call and the structure sold alongside it are two different products deserving two different credibility scores — the direction is free to publish, the structure is inventory.

**Mechanism — who pays, why it persists.** The dealer is the named counterparty and is explicitly compensated: the structurer sets the strikes, monetises skew, and in one case cites its own funding level as the product's selling point. The asymmetry persists because the client evaluates the narrative header while the dealer prices the geometry. It is not a mispricing to be arbitraged — it is a distribution-of-payoff choice most readers never compute.

| | | |
|---|:--:|---|
| Economic rationale | **5/5** | Named counterparty with a disclosed incentive; the conflict is visible in strike placement and reproducible with arithmetic alone, not inferred from tone. |
| Durability | **5/5** | Permanent — follows from the dealer business model, not a market regime. Regulation may change disclosure but not the fact that the seller chooses the strikes. |
| Testability | **4/5** | The geometry audit needs no data at all. The breakeven-vs-realized-vol half needs the underlying's daily level — available for anything in the lake, absent for JPY swaption forwards. |

**Evidence so far.** Analytic plus one live mark. Zero-cost 3m10y payer ladder at strikes {2.361, 2.461, 2.561} maxes at 10bp, decays to zero at +40bp, unbounded loss beyond — sold under a bearish header. Delta-exchanged receivers quote 4.32bp/day breakeven against the desk's own realized vol of 2.75/3.65/4.81, clearing one of three regimes by 11%. Live: cash 10y +32bp Apr-Jun landed inside the capped zone; an outright short paid ~3x the 'leveraged' structure. n=1.

**To test later.** Nothing beyond the term sheet's strikes and premium for the audit. For the breakeven test: the underlying's daily level to compute regime-conditioned realized vol (in-lake for FX/equities/UST). For a systematic study: historical structured-product term sheets plus subsequent underlying paths.

<a id="idea-003"></a>
### IDEA-003 · moments-must-match-the-premium

`method` · **status: unvalidated** · **14/15**
*source:* [2025/11 · rates_gs_vol-strategies_2025-11-13](private/2025/11/rates_gs_vol-strategies_2025-11-13.md) , [2026/07 · macro_gs_em-trader_2026-07-30](private/2026/07/macro_gs_em-trader_2026-07-30.md) **← independent arrival in 2+ reports**
*applies to:* Universal to option-like, convexity and carry structures: rates and equity vol selling, FX and credit carry, EM local receivers, commodity roll. Immediately applicable to this repo's vol_conditioned_reversal_v1 and fx_carry proposals.
<!-- edges -->
*related:* [IDEA-014](#idea-014) contrast: stops overpaying vs literal transfer · [IDEA-018](#idea-018) compounds: both inflate the same t-stat · [IDEA-027](#idea-027) when to pay for convexity · [IDEA-020](#idea-020) the payoff it mis-scores · [IDEA-019](#idea-019) the moments a selector must span · [IDEA-034](#idea-034) score the hedge on its tail, not Sharpe · [IDEA-058](#idea-058) the third moment used as a signal
*literature:* [carr_wu_vrp_2009](../papers/paper_notes_carr_wu_vrp_2009.md) · [cremers_halling_weinbaum_2015](../papers/paper_notes_cremers_halling_weinbaum_2015.md) · [rates_vrp](../papers/paper_notes_rates_vrp.md)
*study:* [2026-03-29_expected_returns_ilmanen](../books/2026-03-29_expected_returns_ilmanen/er_book_briefing.md) · [2026-06-24_volatility_workstation](../studies/2026-06-24_volatility_workstation/README.md)
*platform:* [vol_conditioned_reversal_v1 manifest](../../alpha_research/research/pool/vol_conditioned_reversal_v1/manifest.yaml) · [fx_carry proposal](../../alpha_research/research/strategies/fx_carry_2026-03-13_blocked/proposal.md)
*card:* tradable via `process` · evidence `novel` · family `process` · data `in_lake` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **testable now** · blocked by: none · process card: skew and kurtosis are already computed in every review's performance suite; what is left is a gate choice for the owner, not a test

**Statement.** A selection or evaluation statistic must span the moments the premium actually lives in. Where the P&L identity is quadratic in a state variable (P&L ~ 0.5*Gamma*S^2*(sigma_IV^2 - sigma_RV^2)*dt) or the premium exists to compensate crash risk, a Sharpe- or carry-to-vol ranking is a category error: it loads onto the very risk being paid for and reports it as skill. Skew, kurtosis and max drawdown become mandatory columns, and the selector itself should be penalised by the higher moments rather than reported next to them.

**Mechanism — who pays, why it persists.** If an excess return compensates crash risk, the names with the best mean-variance ratio are best precisely because their third moment is worst. The carry/vol seller is the insurer; the buyer is the leveraged or hedging agent who must unwind in funding stress and pays to avoid doing so at a random time. It persists because a negatively-skewed payoff looks like alpha over every sample without an unwind, and because performance is evaluated on Sharpe — the metric itself creates the incentive to sell the tail.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | Both the compensated risk and the counterparty are named, and the persistence has an incentive account. Held at 4 not 5 because it prevents mis-selection rather than capturing a transfer — contrast [IDEA-014](#idea-014), where the fee is literal money you can stop paying. |
| Durability | **5/5** | A property of the premium plus an algebraic identity. Cannot be arbitraged; the reporting incentive it guards against is equally permanent. |
| Testability | **5/5** | Verified present: performance.py computes skew and excess kurtosis; report.py and professional_report.py render them; stats/ ships bootstrap, cross_validation, minimum_backtest, multiple_testing, sharpe_tests. Implementation is a gate, not a data problem. |

**Evidence so far.** No quantitative test; the claim is algebraic plus literature (Brunnermeier-Nagel-Pedersen 2008, already cited in this repo's fx_carry proposal). Supporting observation is anecdotal, n=2: two GS notes nine months apart and one desk over characterise every return series by return, vol and return-to-vol only — Exhibits 5, 12, 13, 16, 17 in the rates-vol note, Exhibits 7-8 in the EM note — with no third or fourth moment anywhere. Independent arrival argues house methodology, not oversight.

**To test later.** Nothing beyond a return series. To operationalise: add a short_convexity / carry_like flag to alpha_research/backtests/strategies/manifest.py and extend the review rigor battery to block Sharpe-only benchmark comparisons for flagged strategies.

<a id="idea-004"></a>
### IDEA-004 · risk-contribution-vs-capital-weights

`method` · **status: unvalidated** · **14/15**
*source:* [2012 · factor_bridgewater_risk-parity_2012](2012/factor_bridgewater_risk-parity_2012.md)
*applies to:* Any multi-asset portfolio; equally within-sleeve to sector, country or factor weight sets in any market.
<!-- edges -->
*related:* [IDEA-001](#idea-001) the correlation it is short · [IDEA-008](#idea-008) the premium for levering it · [IDEA-025](#idea-025) where the Sharpe gain is not
*literature:* [bridgewater2012](../papers/paper_notes_bridgewater2012.md)
*platform:* [advanced_analytics.py](../../alpha_research/portfolio/advanced_analytics.py)
*card:* tradable via `process` · evidence `novel` · family `process` · data `in_lake` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **testable now** · blocked by: none · process card: risk contributions run on the core pool today (TIP now in the lake; GSG stands in for DBC)

**Statement.** Restate any allocation in risk-contribution space before calling it diversified. When two sleeves differ in volatility by a factor k, capital weights understate the high-vol sleeve's variance share by roughly k-squared; at k=3 a 60/40 split is ~90% equity risk. Applies within sleeves too — sector, country and factor weights lie the same way.

**Mechanism — who pays, why it persists.** Nobody is on the other side of an accounting identity; what persists is the mis-labelling. Institutional policy portfolios, IPS documents and peer-group benchmarks are written in capital terms, so the benchmark-relative allocator is mandated to a number that does not describe the risk held and is not permitted to restate it. The constraint is documentary and slow-moving, which is why an arithmetic point public for decades still describes how most money is allocated.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | The arithmetic is an identity and the persistence has a named institutional cause. Not 5 because the identity is a measurement correction, not an edge — the premium for exploiting it is a separate claim ([IDEA-008](#idea-008)). |
| Durability | **5/5** | Variance arithmetic does not decay. IPS and policy-portfolio conventions move on decade timescales; the 60/40 label survived both 2008 and 2022 intact. |
| Testability | **5/5** | Verified: risk_parity_optimize and risk_contribution exist in alpha_research/portfolio/advanced_analytics.py; SPY, TLT, IEF, GLD all resolve through get_data. TIP and DBC do not resolve — substitute or add one registry line. |

**Evidence so far.** In-sample and descriptive only. The 3x vol ratio and ~90% risk share are asserted by the originator of the product with no out-of-sample check, no other market and no other period. The note presents only descriptive statistics — vol ratios, taxonomies, quadrant maps — and no inferential ones.

**To test later.** Daily total returns for SPY, TLT/IEF, TIP, DBC/PDBC/DJP from the Parquet price lake; rolling 60d and 252d covariance matrices; marginal-risk-contribution decomposition per sleeve.

<a id="idea-005"></a>
### IDEA-005 · issuance-mix-taper-sector-loser

`signal` · **status: screened-fail** · **13/15**
*source:* [2026/04 · macro_gs_jpy-macro-trading_2026-04-07](private/2026/04/macro_gs_jpy-macro-trading_2026-04-07.md)
*applies to:* Any sovereign curve with a tapering central bank and tenor-clustered domestic ALM buyers: JGBs, USTs vs QT redemption caps plus quarterly refunding, Gilts vs LDI at the long end, Bunds vs PEPP/APP reinvestment.
<!-- edges -->
*related:* [IDEA-006](#idea-006) contrast: OPPOSITE sign, never aggregate · [IDEA-042](#idea-042) tension: sizes the effect down · [IDEA-030](#idea-030) reads the same tenor demand · [IDEA-007](#idea-007) supplies the global duration channel · [IDEA-074](#idea-074) the same auction data and Treasury ETFs, read inside each auction cycle (days) rather than as a monthly issuance mix
*literature:* [litterman1991](../papers/paper_notes_litterman1991.md) · [bernanke2020](../papers/paper_notes_bernanke2020.md)
*study:* [2026-03-26_fixed_income_relative_value_analysis_2e](../books/2026-03-26_fixed_income_relative_value_analysis_2e/firv_book_briefing.md)
*card:* tradable via `etf` · evidence `novel` · family `rates_curve` · data `reachable` · role `alpha`
*sketch:* issuance share minus purchase share by tenor bucket → underweight the duration ETF (SHY/IEF/TLT) in the losing sector
*screen:* 2026-11-04 · **FAIL** · [`issuance_mix_xs_idea005`](../../alpha_research/research/signals/issuance_mix_xs_idea005/signal.yaml) · spec `992ae1dec907` · RANK_IC -0.073 (NW t -1.51, BH p 1.0); loses to inverse_vol, momentum_12_1; half-life below the rebalance period

**Statement.** The published sovereign issuance calendar combined with the central bank's purchase-taper schedule identifies WHICH curve sector underperforms, independent of the level view: the loser is the tenor that simultaneously loses the central bank's price-insensitive bid and lacks a natural mandated buyer, while the tenor whose supply is cut below mandated-buyer absorption capacity gets structurally over-bid. Express as a curve fly shorting the squeezed body, not as an outright duration short.
**Thesis.**
- *Economic rationale:* Issuance and the central bank's purchase taper decide which curve sector loses its price-insensitive bid; a tenor whose supply outruns what its mandated buyers can absorb must cheapen until price-sensitive investors take it.
- *What it earns:* **mispricing** — the losing sector is overpriced while demand-side models ignore issuance mix and the price-insensitive holders (central bank, LDI) set its price; the correction needs balance sheet, negative carry and a multi-quarter horizon, which keeps it unarbitraged.
- *When it fails:*
  - the central bank resumes purchases and absorbs the supply · proxy `qe_expanding`
  - a large level move in rates swamps relative-supply effects · proxy `rates_rising`
  - mandated buyers change how much duration they absorb (a liability or regulatory change) · not measurable: no insurer or pension demand series in the lake

**Mechanism — who pays, why it persists.** Two named constrained counterparties. Life insurers and pensions must buy ultra-long duration to match liabilities whose duration is fixed by solvency regulation — price-insensitive, with a slow-moving and roughly knowable maximum absorption pace (0.6trn JPY/month here). The central bank was the belly's price-insensitive buyer and is withdrawing on an announced schedule. Persists despite public calendars because the relative-sector claim requires balance sheet, negative carry and a multi-quarter horizon, and because demand-side macro models have no channel for issuance mix at all — the information is genuinely unpriced, not merely slow.

| | | |
|---|:--:|---|
| Economic rationale | **5/5** | Two price-insensitive counterparties plus a public, falsifiable quantity comparison (0.75trn/month issuance cut vs 0.6trn/month absorption). The only pillar in the note built on auditable quantities rather than a decoded press-conference adjective. |
| Durability | **5/5** | Solvency regulation, liability structure and announced QT/rinban paths change on multi-year timescales. The squeezed sector rotates as calendars change; the method of locating it does not. |
| Testability | **3/5** | Untestable as stated — no JGB curve points anywhere; only IRLTLT01JPM156N (monthly, 45-day PIT lag) resolves. US transposition is reachable: DGS2/DGS5/DGS10/DGS30 resolve; WSHOMCB/TREAST are in fed_liquidity.parquet but raise ValueError (registry gap); Treasury QRA tables need scraping. |

**Evidence so far.** Ex-ante and directionally confirmed out-of-sample, n=1: published 26-Dec-2025 with 10y JGB at 2.060%; actual 2.670% by Jun-2026 (+61bp) while the same firm's demand-side base case had it flat near 2.0%. Caveat — only the outright level is observable; the actual claim is relative (10s40s 148bp to a 100bp target, 2s10s40s body short) and remains unverified. No controls, one episode.

**To test later.** MoF JGB issuance calendar by tenor bucket; BoJ rinban plan and actuals by maturity bucket; JGB par yields at 2y/5y/10y/20y/40y; life-insurer net purchases by maturity (JSDA/BoJ flow-of-funds). US analogue: Treasury QRA issuance tables, SOMA redemption caps, FRED DGS series.

<a id="idea-006"></a>
### IDEA-006 · mandate-rebalancing-is-contrarian-flow

`signal` · **status: screened-fail** · **13/15**
*source:* [2026/07 · flows_gs_japan-savings-jgb-demand_2026-07-20](private/2026/07/flows_gs_japan-savings-jgb-demand_2026-07-20.md)
*applies to:* JGBs and JPY rates in the source instance; generalises to NBIM, Korean NPS, Dutch/Danish pensions in the EUR long end, and month/quarter-end rebalancing of US 60/40 and target-date mandates.
<!-- edges -->
*related:* [IDEA-005](#idea-005) contrast: OPPOSITE sign, never aggregate · [IDEA-022](#idea-022) contrast: forced but trend-following · [IDEA-030](#idea-030) the same holder's tenor drift · [IDEA-035](#idea-035) the demand-side falsification · [IDEA-056](#idea-056) a calendar pattern at a monthly horizon · [IDEA-074](#idea-074) another forced, price-insensitive flow into bond ETFs: Treasury auction supply, on the auction calendar · [IDEA-075](#idea-075) a scheduled-release calendar whose payroll days often fall in the month-end window · [IDEA-076](#idea-076) another forced flow on a fixed calendar: option market makers' hedges around the mid-month expiration, not month-end rebalancing · [IDEA-077](#idea-077) holds equities through the whole turn of the month whichever leg drifted; this card's window (last 3 and first 2 sessions) lies inside its turn window
*card:* tradable via `etf` · evidence `novel` · family `flow_positioning` · data `reachable` · role `alpha`
*sketch:* drift of a 60/40 book from its band near month/quarter end → lean with the rebalancing flow into the leg that fell (SPY vs TLT)
*screen:* 2026-11-03 · **FAIL** · [`rebalance_flow_6040_idea006`](../../alpha_research/research/signals/rebalance_flow_6040_idea006/signal.yaml) · spec `aabd065043f8` · IC 0.052 (NW t 1.39, BH p 0.495); loses to equal_weight, inverse_vol, momentum_12_1; half-life below the rebalance period

**Statement.** A large asset owner held to a benchmark band rebalances into whatever fell, so its flow is a decreasing function of the asset's own return — stabilising by construction and mechanically incapable of generating a trend. Sign and rough size are computable ex ante from public target weights, band limits, AUM and observable sleeve returns. Treat it as forecastable liquidity supply, and never aggregate it with momentum-driven flow, which carries the opposite sign convention.
**Thesis.**
- *Economic rationale:* Asset owners held to benchmark bands must buy the sleeve that fell and sell the one that rose near rebalancing dates, regardless of view, so their flow is forecastable, price-insensitive liquidity demand.
- *What it earns:* **risk premium** — a liquidity-provision premium: you take the other side of forced rebalancing and are paid for warehousing the leg that has just fallen until the mandated flow arrives.
- *When it fails:*
  - momentum and vol-targeting flows outweigh rebalancing in a persistent sell-off · proxy `equity_drawdown`
  - a volatility shock delays rebalancing or makes owners widen their bands · proxy `vol_spike`
  - the flow is front-run, so prices move before the rebalancing window · not measurable: front-running and band changes are not observable in our data

**Mechanism — who pays, why it persists.** GPIF and any statutorily benchmarked pool must trade to hold weights inside a legislated band — buying the sleeve that fell, selling the one that rose, regardless of view, and unable to decline. Named, price-insensitive, threshold-driven; you are the liquidity provider. Persists because the policy asset mix is governance-set on a ~5-year cycle (next review 2030), the band is regulatory, and holdings disclose with a lag. It runs in reverse too: a currency rally lifts the domestic-bond share toward the ceiling and turns the same buyer into a seller.

| | | |
|---|:--:|---|
| Economic rationale | **5/5** | THE ANCHOR FOR 5. A single named entity with a legally defined +/-6ppt band around a 25% target, a statutory mandate, and no discretion to abstain. Nothing else in the pool has a counterparty this literally forced. |
| Durability | **5/5** | Market plumbing on a multi-year legislated cycle; the band has only narrowed over time. Mandated rebalancing is universal to benchmarked pools, not a Japan artefact. |
| Testability | **3/5** | Verified: USDJPY=X resolves; ^N225 is physically in equities.parquet from 2005 but raises ValueError through get_data (registry gap), and ^TOPIX is absent entirely. GPIF quarterly composition needs a scraper. Flow is computable; whether it moves JGB prices is not testable here (no JGB curve). |

**Evidence so far.** Descriptive. Exhibit 6 (GPIF annual 2016-2026) shows a clearly negative slope of JGB rebalancing flow against combined FX-and-bond returns; the digest fits b = -0.65 to -0.72 JPYtn per 1% off the chart axes (+/-1.5 JPYtn endpoint resolution, so the sign is the finding, not the magnitude). Exhibit 5: 2026 mechanical domestic-bond flow ~+17 JPYtn vs discretionary capacity ~+11.5 JPYtn = 1.48x. Partially ex-ante: USD/JPY -3.15% in the 13 days post-publication lifts the domestic-bond share ~27.00% to ~27.41%, consuming ~10% of the 4ppt room with no policy — price consequence unobserved.

**To test later.** GPIF quarterly composition and annual ISIN-level holdings (gpif.go.jp, no connector); TOPIX total return; MSCI ACWI ex-Japan in JPY; a JGB total-return index (Nomura BPI); USDJPY=X (in lake). For generalisation: NBIM quarterly holdings, NPS monthly asset mix.

<a id="idea-007"></a>
### IDEA-007 · term-premium-not-risk-neutral-transmission

`regime` · **status: unvalidated** · **13/15**
*source:* [2026/07 · macro_gs_em-trader_2026-07-30](private/2026/07/macro_gs_em-trader_2026-07-30.md)
*applies to:* EM local 10y, JGBs, Bunds, Gilts, long-dated credit; by extension long-duration equity and infrastructure.
<!-- edges -->
*related:* [IDEA-042](#idea-042) free float sets the local beta · [IDEA-005](#idea-005) who withdraws from which sector · [IDEA-024](#idea-024) horizon of the explaining variables · [IDEA-049](#idea-049) the visible part of the premium
*literature:* [cochrane_piazzesi_2005](../papers/paper_notes_cochrane_piazzesi_2005.md) · [kimwright2005](../papers/paper_notes_kimwright2005.md) · [duffee2002](../papers/paper_notes_duffee2002.md) · [litterman1991](../papers/paper_notes_litterman1991.md)
*study:* [2026-03-26_fixed_income_relative_value_analysis_2e](../books/2026-03-26_fixed_income_relative_value_analysis_2e/firv_book_briefing.md)
*platform:* [yield_curve proposal](../../alpha_research/research/strategies/yield_curve_2026-03-13_rejected/proposal.md)
*card:* tradable via `etf` · evidence `novel` · family `rates_curve` · data `reachable` · role `alpha`
*sketch:* split a 10y move into term premium vs expected path (ACM) → size the long-duration response only to the term-premium part
*triage:* 2026-11-11 (DX28 re-triage) · **waiting on instrument** · blocked by: instrument: international government-bond ETFs (UP-5); dataset: FRED THREEFYTP10 (free, not ingested) · the claim is about foreign long ends, which the core pool does not hold; the US-only form is long-only TLT timing, which VERDICT-014 settles. Closed at triage, no trial, until UP-5 · **lead power (2026-12-01, autopilot run 25 pm, plan G1; `python -m alpha_research.lead power`, UP-8 screen table):** test `screen`, universe `equity12` (the US form, long-duration timing), scope `time_series`, IC 0.03 (no published estimate on the card, so the lead's reference IC 0.03 is used as a placeholder), n_trials 5 → **0.00**; the card's claim is about foreign long ends (UP-5) · **waits for DX50** (owner 2026-12-01: time-series screens will be judged against the baselines by spanning alpha; the current table gives time-series tests almost no chance, so this number will change) · call: **keep**

**Statement.** When transmitting a global rate move to any long-dated risky duration, decompose the driver before sizing the response: foreign and EM 10y local yields load on the US term-premium component roughly 3x more strongly than on the risk-neutral expected-policy-path component (median t of 6-8 vs about 2 across 16 EMs). A 25bp UST selloff driven by term premium is a materially different event for foreign long ends than the same 25bp driven by repricing the Fed path.
**Thesis.**
- *Economic rationale:* The term premium is the price of duration risk, set in one global pool of duration-bearing capacity, so it transmits across borders, while the expected-policy-path part of a yield move is offset by each country's own reaction function.
- *What it earns:* **risk premium** — the global term premium for bearing duration risk: issuers wanting long fixed-rate funding pay it, and it widens when price-insensitive buyers step back (QT, issuance waves).
- *When it fails:*
  - central banks buy duration and suppress the term premium · proxy `qe_expanding`
  - yield moves are driven by the policy path, as in a hiking cycle · proxy `hiking_cycle`
  - the term-premium split itself is mis-estimated · not measurable: the ACM decomposition is not in the lake

**Mechanism — who pays, why it persists.** Term premium is the price of duration risk, set globally by supply and demand for long-dated bonds — net issuance, defence and AI-capex fiscal expansion, QT, and mandated buyers stepping back or forward. Every long-dated claim competes in one global pool of duration-bearing capacity, so this component transmits mechanically across borders. The risk-neutral component is one country's expected policy path, which each local reaction function partially offsets. Constrained parties: benchmark-following local-rate investors and liability-driven buyers who must hold duration regardless of price and cannot reprice global duration risk.

| | | |
|---|:--:|---|
| Economic rationale | **5/5** | Global duration supply/demand is a genuine compensated risk with identifiable mandated participants on both sides, and the asymmetry follows directly from what each component prices. Strongest mechanism in the EM note. |
| Durability | **5/5** | Plumbing-level, with the supply driver visible on a public fiscal and QT calendar. Weakens only if capital controls or a domestic mandated-buyer backstop segments a local market from the global pool — itself observable. |
| Testability | **3/5** | US side near-reachable: NY Fed ACM (public daily) or FRED THREEFYTP10, unregistered; DGS10 resolves. Dependent variable is the gap — no EM local 10y anywhere. DM version viable via the existing stooq connector; DFII10 is in treasury_yields.parquet but raises ValueError. |

**Evidence so far.** In-sample and thinly reported: 3-year rolling weekly OLS across 16 EMs, median t of 6-8 on the term-premium beta vs about 2 on the risk-neutral beta, with no R2, no standard errors and no residual distribution published — so sign and rough ratio only. Rolling 3-year windows on weekly data make the t-statistics heavily overlapping and overstated. Corroborated anecdotally by the JGB 2.06%-to-2.67% move and CTA net-short JGB positioning recorded in two other digests in this library.

**To test later.** ACM term premium or FRED THREEFYTP10; DGS10 (registered); local 10y government yields — hard gap for EM, reachable for DM (JGB/Bund/Gilt via stooq). Add DFII10 to _FRED_ENTRIES to replace the DGS10-minus-T10YIE real-yield proxy.

<a id="idea-008"></a>
### IDEA-008 · leverage-aversion-premium

`structure` · **status: screened-fail** · **13/15**
*source:* [2012 · factor_bridgewater_risk-parity_2012](2012/factor_bridgewater_risk-parity_2012.md)
*applies to:* Cross-asset (levered bonds vs equities) and the within-equity low-beta version; generalizes to any market with a structurally leverage-constrained investor base.
<!-- edges -->
*related:* [IDEA-004](#idea-004) the risk-weight identity · [IDEA-025](#idea-025) not merged: return source vs diagnostic · [IDEA-001](#idea-001) the correlation the leverage rides on · [IDEA-058](#idea-058) the same kind of premium read from skewness, across asset classes
*literature:* [frazzini_pedersen_bab_2014](../papers/paper_notes_frazzini_pedersen_bab_2014.md)
*study:* [2026-03-29_expected_returns_ilmanen](../books/2026-03-29_expected_returns_ilmanen/er_book_briefing.md)
*card:* tradable via `etf` · evidence `novel` · family `defensive_vol` · data `in_lake` · role `risk`
*role:* 2026-11-18 · owner re-role (2026-11-18) under the pre-registered SCREEN-008 rule: fails as alpha on the 12 equity ETFs (rank IC −0.018, NW t −0.78) and the beta-neutral FP BAB diagnostic D2 is not alive (CAPM α 1.45%/yr, t 0.81 < 2), so leverage aversion is kept as a construction rule — inverse-vol / risk-parity sizing, levering the low-vol sleeve to target vol — not a return stream; see `alpha_research/research/signals/bab_equity_xs_idea008/preregistration.md`
*sketch:* hold the low-vol, high-Sharpe sleeve vol-targeted up rather than the high-vol sleeve at 1x
*screen:* 2026-11-03 · **FAIL** · [`bab_equity_xs_idea008`](../../alpha_research/research/signals/bab_equity_xs_idea008/signal.yaml) · spec `156a510dfa6a` · RANK_IC -0.018 (NW t -0.78, BH p 1.0); loses to inverse_vol, momentum_12_1; half-life below the rebalance period

**Statement.** Prefer levering a high-Sharpe low-volatility asset up to your target volatility over holding a lower-Sharpe high-volatility asset at 1x. The compensation is not for bearing volatility, it is for being willing and able to borrow — so how you reach target vol is a return source, not plumbing.
**Thesis.**
- *Economic rationale:* Investors barred from leverage reach for return through high-beta assets, bidding them up and lowering their forward Sharpe; an investor who can borrow earns more by levering low-volatility assets to the same risk.
- *What it earns:* **both** — a risk premium for bearing the funding and margin-call risk constrained investors cannot bear, and a mispricing: high-beta assets are overpriced by leverage-constrained buyers.
- *When it fails:*
  - funding tightens and levered holders are forced to de-lever · proxy `hiking_cycle`
  - a calm, high-beta melt-up, when the reach for beta is strongest · proxy `low_vol`
  - high-beta assets rebound sharply after a bear market · proxy `bear_rebound`

**Mechanism — who pays, why it persists.** Named constrained counterparty: investors barred from leverage by mandate or regulation — mutual funds under borrowing limits, retail, pensions without derivative authority, insurers facing capital charges — must hit a return target through asset selection rather than gearing. That bids up high-beta assets and depresses their forward Sharpe relative to low-vol assets. The levered holder is paid for bearing funding and margin-call risk. Persists because the constraints are legal and mandate-based, and they bind hardest in a downturn, precisely when the premium is widest.

| | | |
|---|:--:|---|
| Economic rationale | **5/5** | Explicitly names a price-insensitive constrained party and a genuinely compensated risk (funding, margin). This is the real mechanism underneath the note's loose 'leverage improves Sharpe' claim, which the note never articulates. |
| Durability | **4/5** | Structural and regulatory, but among the most heavily traded published anomalies since ~2011: crowding and higher policy rates compress it, and the levered expression is path-fragile even where the average edge survives. |
| Testability | **4/5** | Verified: SPY, TLT, IEF, GLD and DFF all resolve. The honest version needs an achievable financing cost — futures-implied rate or PB spread; SOFR sits in treasury_yields.parquet but raises ValueError, and CME calendar spreads are absent. That gap is the difference between 4 and 5. |

**Evidence so far.** None. The digest asserts 'leverage improves Sharpe, not merely return' with no derivation, no cost accounting, and no citation to the betting-against-beta literature that supplies the mechanism.

**To test later.** SPY, TLT/IEF, TIP and a commodity ETF daily returns; FRED SOFR/EFFR/DTB3 for the cash leg; ideally CME ZN and ES roll/basis for true implied financing (not ingested).

<a id="idea-009"></a>
### IDEA-009 · hedge-efficacy-scales-with-crash-duration

`regime` · **status: unvalidated** · **13/15**
*source:* [2013 · factor_aqr_managed-futures_2013](2013/factor_aqr_managed-futures_2013.md)
*applies to:* Any trend or MA overlay used as a portfolio hedge; equally applicable to vol-targeting and risk-parity de-risking rules, which share the latency property.
<!-- edges -->
*related:* [IDEA-034](#idea-034) why a bleeding hedge gets cut · [IDEA-037](#idea-037) the rule whose latency this bounds · [IDEA-018](#idea-018) hedge value and independence in tension · [IDEA-001](#idea-001) the correlation regime that makes a diversifier necessary · [IDEA-047](#idea-047) an ex-ante read of crash duration · [IDEA-066](#idea-066) a momentum gate that helps only if the bear state lasts longer than the two-year window takes to turn
*literature:* [hurst2013](../papers/paper_notes_hurst2013.md) · [daniel_moskowitz_crashes_2016](../papers/paper_notes_daniel_moskowitz_crashes_2016.md)
*study:* [2026-03-29_expected_returns_ilmanen](../books/2026-03-29_expected_returns_ilmanen/er_book_briefing.md)
*platform:* [vol_scaled_momentum proposal](../../alpha_research/research/strategies/vol_scaled_momentum_2026-03-13_rejected/proposal.md)
*card:* tradable via `process` · evidence `novel` · family `process` · data `in_lake` · role `risk`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **testable now** · blocked by: none · risk card: SPY drawdowns from 2005 and the trend sleeve are in the lake; only about 6 drawdowns over 15% since 2005, so a study, not a trial (power too low for a screen)

**Statement.** A trend or moving-average rule hedges only those drawdowns lasting longer than its signal latency. All three canonical crisis wins (1929-32, 2000-02, 2008) are multi-month-to-multi-year declines; a 12-month lookback cannot flip short inside a one-month crash. The right question about any trend allocation is not 'does it have crisis alpha' but 'does its lookback match the duration of the crisis I am hedging' — a design parameter, not an empirical discovery.
**Thesis.**
- *Economic rationale:* A trend rule cannot turn short until a decline fills a material share of its lookback, so it hedges slow, multi-month declines and misses fast crashes; the hedge works only when its lookback matches the crash it is meant to cover.
- *What it earns:* **both** — trend's payoff is a premium for bearing whipsaw risk, paid in persistent moves; and buyers who treat trend as generic tail insurance misprice which crashes it covers.
- *When it fails:*
  - a crash that runs its course inside a month · proxy `vol_spike`
  - a sharp rebound after a bear market whipsaws the trend short · proxy `bear_rebound`

**Mechanism — who pays, why it persists.** Mechanical rather than counterparty-driven, which is why it is durable: the signal is a moving function of the past N months, so the position cannot be adverse-to-the-crash until the crash occupies a material fraction of the window. The corollary is a genuine risk transfer — trend sellers of crash protection are selling protection only against slow repricings, and buyers who believe they own generic tail protection are mispricing what they hold. Not arbitraged because it is not an anomaly; it is the arithmetic of the estimator.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | Not a payer story, but the mechanism is fully deducible from the rule's construction and predicts a specific failure mode ex ante — stronger than most plausible-story cases. Below 5 because it describes a hedge property, not an alpha source. |
| Durability | **5/5** | Follows from the definition of the signal, so it survives crowding, regime change and fee compression alike. Only the market's mix of fast versus slow crashes varies. |
| Testability | **4/5** | Verified: SPY resolves and equities.parquet holds ^GSPC and SPY from 2005; VIXCLS resolves. Classify drawdowns by peak-to-trough duration, then measure the trend sleeve conditional on duration bucket. ^GSPC back to 1927 needs yfinance plus a registry line. |

**Evidence so far.** Anecdotal and in-sample. Three cited crisis wins, all long-duration, no counter-example offered; no test conditioning payoff on drawdown length appears anywhere, and 1987 / Feb-2018 / Mar-2020 style fast crashes are absent from the discussion entirely.

**To test later.** Daily ^GSPC back to 1927 and SPY since 1993 to build a drawdown catalogue with peak-to-trough durations; the trend sleeve's monthly returns; optionally VIXCLS to separate vol-spike crashes from grinding declines.

<a id="idea-010"></a>
### IDEA-010 · publication-date-ends-the-in-sample

`risk` · **status: unvalidated** · **13/15**
*source:* [2013 · factor_aqr_managed-futures_2013](2013/factor_aqr_managed-futures_2013.md)
*applies to:* Every externally sourced strategy — sell-side, academic, asset-manager — and by extension every internal backtest with full-sample parameter choice.
<!-- edges -->
*related:* [IDEA-013](#idea-013) same note, fee side · [IDEA-043](#idea-043) publisher-level version · [IDEA-037](#idea-037) the strategy it dates · [IDEA-018](#idea-018) the other inflator of the same statistic
*literature:* [baltussen2021](../papers/paper_notes_baltussen2021.md) · [geczy2017](../papers/paper_notes_geczy2017.md)
*study:* [2026-06-17_advances_financial_ml](../books/2026-06-17_advances_financial_ml/study_hypotheses.md)
*platform:* [manifest.py — no publication_date field](../../alpha_research/backtests/strategies/manifest.py) · [pit.py — the series-level analogue](../../alpha_research/quant_data/pit.py)
*card:* tradable via `process` · evidence `novel` · family `process` · data `in_lake` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **testable now** · blocked by: none · process card: needs a publication_date field in the manifest schema, a code change for the owner (DX21 freeze), not a test

**Statement.** Treat the publication date of any vendor-authored strategy note as the exact end of its in-sample period, and size on post-publication evidence only — or, absent enough post-publication history, haircut the reported Sharpe by roughly a third to a half before it enters any allocation. Extend the same rule to internal backtests whose parameters were chosen while looking at the full sample.

**Mechanism — who pays, why it persists.** Publication is asymmetrically selected: a firm that sells the strategy publishes when the backtest looks good and never publishes the version that failed, so the reported statistic is the maximum of an unobserved set of trials. Post-publication decay is then reinforced by real capital arriving on the trade. The constrained party is the allocator who cannot see the unpublished trials; the selection happens before anything reaches the reader, so no amount of rigour applied to the published sample can undo it.

**Practical note added 2026-08-15 — the artifact's date is not the claim's date, and the error runs one way.** This idea is only as good as the date you write down, and the file will lie to you. Re-digesting `flows_gs_cta-bond-futures_2026-06-09` surfaced a PDF carrying **two** dates: the note's dateline (9 June 2026) and a portal sidebar stamped **Jul 30, 2026** — rendered when the page was exported, ~7 weeks later. Filesystem mtimes are worse still. The bias is **always in the same direction** (artifacts are created at or after the claim), so dating from the file systematically ends the in-sample period *late* and quietly counts genuinely out-of-sample months as in-sample — the precise error this idea exists to prevent, injected by the archivist rather than the vendor. Rule: date from the dateline in the document body; treat every other timestamp as rendering furniture. No source line and no score change — this came from handling the artifact, not from any report's argument. It is the document-level analogue of what `alpha_research/quant_data/pit.py` already enforces for series (information date vs availability date), which is exactly the field `manifest.py` is missing below.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | Named mechanism (publication selection plus capital arrival), a documented effect size in the McLean-Pontiff literature, and a live instance in this very note. Held at 4 rather than 5 because it is a haircut discipline: you avoid overpaying rather than capture a transfer. |
| Durability | **5/5** | Structural feature of how research is produced and marketed. Holds as long as firms publish research about products they sell. |
| Testability | **4/5** | Verified: alpha_research/backtests/strategies/manifest.py has n_trials but NO publication_date field — this is a schema addition plus a pre/post split in the review performance output, a process gap not a data gap. Extending a TSMOM proxy from 2013 to today needs only a yfinance backfill of sleeves that already resolve. |

**Evidence so far.** Ex-ante and adverse: the digest notes post-2013 trend underperformance the 2012-vintage note could not address — one true out-of-sample observation pointing the wrong way against a reported ~0.9 modern-era Sharpe. No formal decay test anywhere.

**To test later.** A publication_date field in alpha_research/research/pool/<id>/manifest.yaml plus pre/post reporting in the review output; for the specific case, monthly returns for a four-sleeve TSMOM proxy 2013-2026 and a listed trend proxy (DBMF, KMLM — neither currently resolves) as a live-capital cross-check.

<a id="idea-011"></a>
### IDEA-011 · official-fx-reaction-function-overlay

`risk` · **status: unvalidated** · **13/15**
*source:* [2026/04 · macro_gs_jpy-macro-trading_2026-04-07](private/2026/04/macro_gs_jpy-macro-trading_2026-04-07.md)
*applies to:* Any managed or defended currency with a published or inferable official reaction function — USD/JPY (MoF), CHF (SNB), CNH (PBoC fixing band), EM carry pairs with reserve-financed defence; transposable to commodity price bands and circuit-breaker markets.
<!-- edges -->
*related:* [IDEA-031](#idea-031) trigger is direction of travel, not level · [IDEA-023](#idea-023) the funder whose vol it manages
*literature:* [fama1984](../papers/paper_notes_fama1984.md) · [obstfeld2005](../papers/paper_notes_obstfeld2005.md) · [gopinath2021](../papers/paper_notes_gopinath2021.md)
*study:* [2026-03-27_global_macro_trading_gliner](../books/2026-03-27_global_macro_trading_gliner/gmt_book_briefing.md)
*card:* tradable via `signal_only` · evidence `novel` · family `macro_regime` · data `in_lake` · role `risk`
*sketch:* realised FX vol and level vs the authority's past intervention triggers → intervention-risk state (FX not in the ETF list)
*triage:* 2026-11-11 (DX28 re-triage) · **waiting on instrument** · blocked by: instrument: JPY futures 6J (UP-6) or a yen ETF (UP-5); dataset: MoF monthly intervention disclosures (free, not ingested) · USDJPY prices are in the lake, but nothing in the core pool trades the yen

**Statement.** Where an official body defends a currency, the tradable edge is not direction but the authority's reaction function, which is triggered by realized volatility and momentum extremes rather than by a price level. Convert it into a position-management overlay on the carry trade: cut or flatten at a momentum extreme (14-day RSI > 80), exit on the shock day (a daily range several times normal), and re-enter roughly one month after the intervention once the pair has bottomed and rebounded.
**Thesis.**
- *Economic rationale:* An authority defending its currency acts on disorder — realised-vol and momentum extremes — not on a level, and its reaction function is public and price-insensitive, so a carry position can be cut before intervention and re-entered after it.
- *What it earns:* **risk premium** — carry earns the rate differential for bearing crash risk; the overlay sidesteps the intervention-driven crash and re-enters once the deterrence premium decays.
- *When it fails:*
  - global risk-off unwinds carry whatever the authority does · proxy `vol_spike`
  - the rate differential itself closes as US yields fall · proxy `rates_falling`
  - the authority changes its framework or acts without the usual triggers · not measurable: intervention dates are not in the lake

**Mechanism — who pays, why it persists.** The counterparty is the finance ministry or central bank — price-insensitive, mandate-driven, not maximising P&L, and therefore unable to arbitrage away its own reaction function. The G7 formulation ('when volatility increases') publicly commits the authority to target disorder rather than level, so the trigger set is observable. The post-intervention rebound persists because intervention removes vol but not the rate differential: the structural sellers (outward FDI, retail overseas allocation, a services deficit) are unchanged, so carry re-asserts once the deterrence premium decays.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | A named, constrained, non-profit-maximising counterparty with a publicly stated trigger. Not 5 because the ~1-month rebound timing is folklore in the source — 'past intervention cases' with no episode list, no n, no dispersion — so the entry half is weaker than the exit half. |
| Durability | **4/5** | Structural while the policy regime holds, and regime-conditional in a knowable way: a change of finance minister, a shift from smoothing to level-defence, or deliberate unpredictability would break it — all observable events rather than silent decay. |
| Testability | **5/5** | Verified: USDJPY=X resolves through get_data and has a dedicated USDJPY_X.parquet plus coverage in fx.parquet. Daily range and RSI(14) derive from it. Only extra input is MoF's public monthly intervention disclosure. Multiple episodes: Sep/Oct-2022, Apr-May and Jul-2024, 30-Jul-2026. The single most implementable idea in the pool. |

**Evidence so far.** Ex-ante against the Dec-2025 rule set, one live event 2026-07-30, mixed on precision: the 161.96 prior high was breached (peak close 163.86); first-day range 5.74 yen vs the stated ~4 yen estimate; day-2 range 2.17, consistent with the 'about three days' claim; spot closed 160.18 on 31-Jul, parked on the stated 160 line. RSI>80 fired 2026-07-01, a full month early — correct as a stand-aside signal, not sharp as timing. The rebound rule is entirely untested; its window is late Aug/early Sep 2026.

**To test later.** USDJPY=X daily OHLC (in lake); MoF monthly intervention disclosure for episode dates; ideally JPY 1m implied vol and risk reversal to separate the vol trigger from the momentum trigger (no FX options data on the platform). Cross-market: SNB sight deposits, PBoC fixing deviations.

<a id="idea-012"></a>
### IDEA-012 · trailing-window-buffer-undersizing

`risk` · **status: unvalidated** · **13/15**
*source:* [2026/05 · rates_gs_fed-balance-sheet_2026-05-21](private/2026/05/rates_gs_fed-balance-sheet_2026-05-21.md)
*applies to:* Universal — any buffer, margin, VaR limit, stop-loss or 'excess capacity' claim; any sell-side or regulatory estimate of how much a system can absorb.
<!-- edges -->
*related:* [IDEA-039](#idea-039) the backstop that censored the window · [IDEA-014](#idea-014) the crossing the buffer must survive · [IDEA-057](#idea-057) a scale that leans on a trailing variance window
*study:* [2026-06-17_advances_financial_ml](../books/2026-06-17_advances_financial_ml/study_hypotheses.md)
*card:* tradable via `process` · evidence `novel` · family `process` · data `in_lake` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **testable now** · blocked by: none · process card: trailing vs full-sample percentiles run on any lake series; WTREGEN is now in the lake (2026-11-06 FRED re-ingest), so the TGA instance runs too

**Statement.** A tail buffer calibrated on a trailing window that excludes the regime it must survive is systematically undersized — here a buffer matched the trailing-12-month 95th percentile (\$211bn) rather than the full post-2019 p95 (\$290bn, +45%), with p99 at \$414bn and observed max \$568bn. Second and less obvious: the sign of the correction flips with an unstated framing choice — a buffer read as releasable capacity adds headroom, read as a floor that must survive a shock it subtracts. Force the framing to be stated before accepting any capacity number.

**Mechanism — who pays, why it persists.** Trailing-window risk calibration is structurally procyclical, and that procyclicality is embedded in regulation and plumbing — VaR limits, initial-margin models and liquidity buffers all loosen after calm and tighten after stress, forcing leveraged holders to delever exactly when spreads widen. Genuine constrained-counterparty mechanism with a compensated risk opposite (being the buyer when margin models force sales). Layered on top: the party arguing for capacity release chooses the calm window, and here the evidence came from the firm's own trading franchise, a direct beneficiary.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | Procyclical trailing-window calibration is documented, regulated and repeatedly observed with identifiable forced sellers. Not 5 because as written it protects you from a bad number; the tradeable version (own convexity when trailing models say it is unnecessary) needs its own instrument. |
| Durability | **4/5** | The procyclicality survives each cycle, but the magnitude of the undersizing oscillates — largest right after a calm stretch, mechanically shrinking once stress observations enter the window. |
| Testability | **5/5** | Testable today with no new data: trailing-window vs full-sample percentiles are computable on any series in the lake, and the general claim (trailing-p95 buffers breach more often than nominal across regimes) can be run cross-sectionally over every price and macro series held. Only the specific TGA instance needs WTREGEN promoted into the research registry — it is in fed_liquidity.parquet but raises ValueError. |

**Evidence so far.** In-sample distributional arithmetic on live data, no ex-ante test: 4-week increases in the Treasury cash account, 2019-present, give p95 = +\$290.1bn, p99 = +\$413.7bn, max = +\$568.2bn against a trailing-12m p95 of \$211.1bn and a stated \$200bn buffer. The framing ambiguity is demonstrated rather than tested — reading the buffer as a credit lifts aggregate capacity to \$1,140bn, as a floor cuts it to \$960bn, from the identical correction.

**To test later.** General test: any long price/macro history in the lake — rolling-12m p95 vs expanding-window p95, breach rates by regime. Specific: FRED WTREGEN 4-week changes and WRESBAL. Margin extension: CME/ICE initial-margin history (vendor).

<a id="idea-013"></a>
### IDEA-013 · mechanical-replicant-as-fee-and-skill-audit

`method` · **status: unvalidated** · **12/15**
*source:* [2013 · factor_aqr_managed-futures_2013](2013/factor_aqr_managed-futures_2013.md)
*applies to:* Any active manager, hedge-fund index, smart-beta product or internal strategy: CTA/managed futures, equity long-short vs market/value/momentum, risk premia products, multi-strategy vehicles.
<!-- edges -->
*related:* [IDEA-037](#idea-037) the replicant itself · [IDEA-010](#idea-010) date the R-squared · [IDEA-018](#idea-018) discount its breadth
*literature:* [funghsieh2004](../papers/paper_notes_funghsieh2004.md) · [hurst2013](../papers/paper_notes_hurst2013.md)
*card:* tradable via `process` · evidence `novel` · family `process` · data `reachable` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **waiting on dataset** · blocked by: dataset: DBMF and KMLM daily bars (yfinance, free); SG Trend / BarclayHedge indices are licensed · the replicant side is buildable; the fee-audit comparison needs the two managed-futures ETF histories

**Statement.** Before paying for any active manager or manager index, regress its returns on the cheapest mechanical rule that could plausibly generate them. The R^2 is the share of the product you can buy for near-zero cost; only the residual justifies a fee. Here a single vol-scaled 12-month sign rule explained a CTA index with R^2 > 0.9 — roughly 90% of the managed-futures industry is a replicable factor wearing a 2-and-20 wrapper.

**Mechanism — who pays, why it persists.** The payer is identified and constrained: allocators buying through consultants and mandate buckets, who receive monthly, aggregated, opaque return streams and are institutionally rewarded for hiring 'skill' rather than for cheap beta. It persists because the agency structure is stable — nobody's career is advanced by concluding that a whole industry is one regression — and because managers control the disclosure granularity needed to run the test. A genuine, nameable transfer of money.

| | | |
|---|:--:|---|
| Economic rationale | **5/5** | Named constrained counterparty under agency and disclosure constraints, and a documented persistent transfer. The most economically grounded idea in that note, and the one its author has least incentive to overstate. |
| Durability | **4/5** | Agency and disclosure structure change very slowly, so the method keeps working. Marked down because the specific CTA-fee arbitrage has partly closed since 2013 via cheap trend ETFs and managed-futures mutual funds — this idea has been acted on. |
| Testability | **3/5** | Upgraded from the extractor's 2: the replicant side is fully buildable (SPY, QQQ, TLT, IEF, GLD, USO and all seven G10 crosses resolve). Listed proxies DBMF and KMLM raise ValueError but are free via yfinance behind one registry line. SG Trend / BarclayHedge / HFRI remain licensed — that is the residual gap, not the whole test. |

**Evidence so far.** In-sample: a single reported R^2 > 0.9 over the modern sample, with no out-of-sample or rolling-window version, no sub-period stability, and no reporting of how many candidate replicants were tried before this one.

**To test later.** Monthly returns for SG Trend and/or BarclayHedge CTA index, or listed proxies DBMF/KMLM/WTMF post-2019 via yfinance, regressed on the in-house TSMOM sleeve; rolling 36-month R^2 and residual alpha net of stated fees.

<a id="idea-014"></a>
### IDEA-014 · reserve-satiation-crossing

`signal` · **status: unvalidated** · **12/15**
*source:* [2026/05 · rates_gs_fed-balance-sheet_2026-05-21](private/2026/05/rates_gs_fed-balance-sheet_2026-05-21.md)
*applies to:* Repo-IORB / SOFR-IORB spreads and their tails; front-end bills; by extension 2s10s and any levered position whose funding leg reprices. Same convex-demand-near-satiation structure applies to collateral specials.
<!-- edges -->
*related:* [IDEA-016](#idea-016) the drain that brings the crossing · [IDEA-039](#idea-039) confounds the same tail · [IDEA-012](#idea-012) trailing buffers undersize it · [IDEA-003](#idea-003) contrast: this one is literal money
*literature:* [bernanke2020](../papers/paper_notes_bernanke2020.md)
*card:* tradable via `etf` · evidence `novel` · family `rates_curve` · data `reachable` · role `alpha`
*sketch:* SOFR minus IORB crossing zero as reserves fall → front-end / duration tilt
*triage:* 2026-11-11 (DX28 re-triage) · **waiting on dataset** · blocked by: dataset: FRED SOFR (free, not ingested; IORB and WRESBAL are in the lake) · SOFR starts 2018-04, so the clock 2025-03-25 leaves about two crossing episodes; expected t well under 1.5. Closed at triage, no trial, even once SOFR is ingested · **lead power (2026-12-01, autopilot run 25 pm, plan G1; `python -m alpha_research.lead power`, UP-8 screen table):** test `screen`, universe `equity12` (front-end / duration tilt on SHY, IEF, TLT), scope `time_series`, IC 0.03 (no published estimate on the card, so the lead's reference IC 0.03 is used as a placeholder), n_trials 5 → **0.00**; about two crossing episodes since 2018 keep it closed even after DX50 · **waits for DX50** (owner 2026-12-01: time-series screens will be judged against the baselines by spanning alpha; the current table gives time-series tests almost no chance, so this number will change) · call: **keep**

**Statement.** The tradeable variable is not the level of reserves but the crossing point: the reserve share at which secured overnight funding crosses from below to above the policy floor. Because reserve demand is convex — flat when abundant, steep near satiation — a slope fitted across the abundant regime understates the near-satiation slope by several multiples, so a planned linear drain overshoots its funding-cost target and funding-stress hedges are systematically underpriced as the crossing approaches.
**Thesis.**
- *Economic rationale:* Reserve demand is convex: flat when reserves are abundant, steep near satiation, where they are the only intraday-settling, LCR-certain asset; as a drain nears the crossing point, funding costs jump by more than a linear model fitted on the abundant regime predicts.
- *What it earns:* **both** — a mispricing — funding-stress hedges are underpriced by linear extrapolation from the abundant regime — and a risk premium for providing or hedging funding when the system is short of cash.
- *When it fails:*
  - the Fed adds reserves and moves the system away from the crossing · proxy `qe_expanding`
  - reserves are so abundant at the zero bound that the convex part is never reached · proxy `zero_rates`
  - standing repo facilities cap funding spikes · not measurable: facility usage is not in the lake

**Mechanism — who pays, why it persists.** Near satiation reserves stop being substitutable: they are the only asset that settles intraday and the only same-day-certain LCR liquidity, so below the satiation point banks bid for cash rather than lend it and the marginal reserve is worth far more than its interest rate. Constrained parties are named and regulated — LCR-bound and intraday-overdraft-capped banks, plus money funds whose alternative parking has been drained — and the compensated risk is real: providing funding when the system is short is precisely when you cannot exit.

| | | |
|---|:--:|---|
| Economic rationale | **5/5** | A named regulatory constraint creating inelastic demand, a genuinely compensated risk, a breaking point observed twice, and a publicly scheduled supply path. You can name who must pay and why they cannot opt out. |
| Durability | **4/5** | Convexity is rooted in liquidity regulation and settlement plumbing, but the LOCATION of the crossing is policy-adjustable — a standing repo redesign, eSLR change or GSIB recalibration moves it, so the threshold must be re-estimated after each regulatory change. |
| Testability | **3/5** | Verified: IORB resolves; SOFR is in treasury_yields.parquet but raises ValueError; TGCRRATE and TGCR99THPERCENTILE are in neither registry nor lake (public FRED, direct REST only); WRESBAL confirmed unresolvable. Binding gap is instruments, not series — no repo/OIS data, so the spread is testable as a conditioning variable but not as a P&L. |

**Evidence so far.** Weakly in-sample plus one quasi-ex-ante window. Base rate: 2 aggregate funding events in 28 quarters (Sep-2019 at rho = 7.99%; late-2025 at 11.65%). Realized slope estimates from 2026 span -11.6 to -21.5bp per pp of reserve share (OLS on four monthly means: -13.6, R2 = 0.50, n = 4) against the report's implied -3.0bp/pp — every internally consistent pairing is steeper, none identified at that sample size. Post-publication: rho fell 12.276% to 11.625% while the spread moved -7.9bp to -2.0bp — right direction, magnitude ~5x the assumed slope.

**To test later.** FRED TGCRRATE, TGCR99THPERCENTILE, SOFR, SOFR99, IORB, EFFR, WRESBAL, RRPONTSYD, TLAACBW027SBOG (in no registry). Tradeable leg: DGS2/DGS10 plus SHY/IEF/TLT (all resolve). Missing: any repo or OIS instrument series, and money-fund balances (OFR/ICI).

<a id="idea-015"></a>
### IDEA-015 · effective-vs-marginal-rate-refi-runway

`signal` · **status: unvalidated** · **12/15**
*source:* [2026/01 · economics_gs_japan-outlook_2026-01-06](private/2026/01/economics_gs_japan-outlook_2026-01-06.md)
*applies to:* Sovereign bonds/CDS of post-ZIRP issuers (JGBs, Bunds, Gilts, USTs); corporate credit of 2020-21 termed-out issuers; equity of levered names carrying legacy low-coupon debt.
<!-- edges -->
*related:* [IDEA-028](#idea-028) recompute the ratio first · [IDEA-032](#idea-032) the override that explains it away · [IDEA-021](#idea-021) the other arithmetic-not-behaviour wedge
*card:* tradable via `etf` · evidence `novel` · family `credit` · data `reachable` · role `alpha`
*sketch:* gap between effective and marginal corporate borrowing rates → cut HYG/LQD as the refinancing runway shortens
*triage:* 2026-11-11 (DX28 re-triage) · **not testable** · blocked by: dataset: corporate debt maturity schedules (paid, no free source) · the signal is the refinancing calendar; the sovereign version needs DMO scrapers and does not trade HYG/LQD. Closed at triage, no trial · **lead power (2026-12-01, autopilot run 25 pm, plan G1; `python -m alpha_research.lead power`, UP-8 screen table):** test `screen`, universe `equity12` (HYG/LQD timing, nearest studied breadth), scope `time_series`, IC 0.03 (no published estimate on the card, so the lead's reference IC 0.03 is used as a placeholder), n_trials 1 (family `credit` has no spec yet) → **0.00**; the data blocker (maturity schedules, paid) stands either way · **waits for DX50** (owner 2026-12-01: time-series screens will be judged against the baselines by spanning alpha; the current table gives time-series tests almost no chance, so this number will change) · call: **keep**

**Statement.** An issuer's effective interest cost (interest paid divided by debt outstanding) can sit far below the marginal market rate for a decade after rates rise, because the legacy low-coupon stock only reprices as it matures. The spread between marginal and effective rate, combined with the maturity schedule, is a public dated calendar of when reported leverage and coverage must deteriorate regardless of any policy or management decision. Rank issuers by (marginal - effective) x (share of debt maturing within N years).
**Thesis.**
- *Economic rationale:* An issuer's effective interest cost lags market rates for years because low-coupon debt reprices only as it matures; the maturity schedule dates when coverage must deteriorate, and credit priced on trailing debt-service metrics does not see it.
- *What it earns:* **mispricing** — credit is overpriced by ratings methodologies, index weights and screens anchored on trailing interest expense, while the refinancing wall is a public, dated calendar; a horizon mismatch, not hidden information, keeps it unpriced.
- *When it fails:*
  - rates fall and the refinancing wall reprices at lower coupons · proxy `rates_falling`
  - central-bank support refinances weak issuers · proxy `qe_expanding`
  - strong nominal growth lifts earnings faster than interest costs · proxy `high_inflation`

**Mechanism — who pays, why it persists.** The other side is everyone pricing off trailing debt-service metrics: ratings methodologies, fiscal rules, passive credit indices weighted by face value, screens reading current interest expense. It persists not because the information is hidden — issuance calendars are published — but because of a horizon mismatch: the deterioration is arithmetically certain and precisely dated, yet arrives quarter by quarter over 10-15 years, outside the window over which any participant is compensated. The compensated risk is duration of conviction, not information.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | Grounded in an accounting identity, stated explicitly in the digest. But the payer is diffuse — short-horizon metric-readers in aggregate — rather than a mandated price-insensitive buyer. Real mechanism, no named forced counterparty. |
| Durability | **5/5** | Rooted in debt maturity structure and sovereign issuance calendars, which change over decades. The runway is literally a published schedule; nothing here can be arbitraged away faster than the bonds mature. |
| Testability | **3/5** | Verified: IRLTLT01JPM156N resolves (monthly). FYOINT, GFDEBTN and the nominal GDP series needed for r_effective are public FRED but unregistered — GDP resolves, GDPC1 does not. Binding gap is the debt maturity profile: public via national DMOs, requires a scraper. Corporate version needs proprietary schedules. |

**Evidence so far.** In-sample, one country, one date: FY2025 effective rate 0.8% vs nominal growth 3.9%, the widest gap since 1980, producing ~-7pp/year of debt/GDP decline, with an asserted 10-15 year refinancing runway. One genuinely out-of-sample observation cuts against the benign reading: the note was written at a 10Y JGB of 2.0% in Jan 2026, and the platform's live pull shows 2.65% by the April 2026 reference month — the marginal rate is rising faster than assumed, shortening the runway. One observation, not a test.

*2026-11-09 (research autopilot run 6 pm):* left untested this run — the card's signal is the maturity calendar (debt maturing within N years), and no free source in reach has it (sovereign DMO calendars need a scraper; corporate schedules are proprietary); a timing version on HYG/LQD without it would also be the long-only state that VERDICT-014 already rejects. **To test later.** FRED FYOINT, GFDEBTN, nominal GDP to build r_effective; the IRLTLT01*M156N long-yield family for the marginal rate; national DMO issuance/maturity calendars for the redemption profile (public, not in lake). Corporate: issuer interest expense plus maturity schedules from Compustat/CapIQ.

<a id="idea-016"></a>
### IDEA-016 · flat-balance-sheet-is-tightening

`regime` · **status: screened-fail** · **12/15**
*source:* [2026/05 · rates_gs_fed-balance-sheet_2026-05-21](private/2026/05/rates_gs_fed-balance-sheet_2026-05-21.md)
*applies to:* Front-end rates and funding spreads in any reserve system; sharpest where currency growth is fast — an EM central bank with 8-12%/yr currency growth has a far larger neutral expansion rate and a much faster passive drain.
<!-- edges -->
*related:* [IDEA-014](#idea-014) where the drain is heading · [IDEA-028](#idea-028) measure in the binding unit · [IDEA-042](#idea-042) free float as the denominator
*literature:* [bernanke2020](../papers/paper_notes_bernanke2020.md)
*card:* tradable via `etf` · evidence `novel` · family `macro_regime` · data `reachable` · role `alpha`
*sketch:* Fed asset growth vs its neutral growth identity → liquidity regime for duration and equity sizing
*screen:* 2026-11-05 · **FAIL** · [`reserve_drain_idea016`](../../alpha_research/research/signals/reserve_drain_idea016/signal.yaml) · spec `260533001efe` · IC 0.148 (NW t 2.30, BH p 0.173); loses to equal_weight, inverse_vol · PROVISIONAL data: WRESBAL and TLAACBW027SBOG ingested 2026-11-06, awaiting owner sign-off

**Statement.** A central bank's neutral asset growth rate is strictly positive and computable from an identity: dA = g_C*C + g_T*TGA + rho*g_B*B. Holding the balance sheet flat therefore drains reserves at (g_C*C + g_T*TGA)/B + rho*g_B per year — 1.16pp of bank assets per year in the US today. 'No change to the balance sheet' is a tightening announcement, and the true policy axis is grow-at-neutral vs grow-below-neutral vs flat, only the first of which is neutral.
**Thesis.**
- *Economic rationale:* Currency and the Treasury's cash balance grow with the economy and are senior claims on the Fed's assets, so a flat balance sheet drains reserves by identity, and banks' reserve needs grow with their assets; 'no change' is a tightening of liquidity.
- *What it earns:* **mispricing** — liquidity conditions are mispriced by a market that reads policy in balance-sheet-size units, where a flat print looks neutral although reserves per unit of bank assets are falling.
- *When it fails:*
  - the Fed grows its balance sheet again · proxy `qe_expanding`
  - policy-rate moves dominate liquidity effects · proxy `hiking_cycle`
  - Treasury cash-balance swings add or drain reserves faster than the identity's trend · not measurable: no Treasury-cash-balance regime proxy; its effect is inside the identity

**Mechanism — who pays, why it persists.** Currency in circulation is a non-interest-bearing liability growing with nominal GDP, and the government's cash balance is set by fiscal cash management — both are senior claims on the asset side, leaving reserves as the residual. On the other side the constrained party is the regulated banking system: LCR and intraday-settlement requirements make reserve demand scale mechanically with bank assets, so banks cannot choose to need proportionally fewer reserves as they grow. The mispricing persists because policy is communicated, headlined and traded in balance-sheet-size units, in which a flat print reads as neutral.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | An identity plus a named constrained counterparty (banks whose regulatory liquidity requirement scales with their own assets). Not 5 because rho* — the level banks actually need — is a demand parameter, not an accounting one, and it is exactly the parameter the note cannot identify. |
| Durability | **5/5** | Pure balance-sheet plumbing. Currency demand and government cash management change over years; the identity never does. Only a structural collapse in cash demand (CBDC) would lower the neutral rate — which would not break the framework. |
| Testability | **3/5** | Downgraded from the extractor's 4. Verified: WALCL resolves, but WRESBAL and WTREGEN are in fed_liquidity.parquet yet raise ValueError, CURRCIR is in neither registry nor lake (and is ~10 months stale on FRED), and TLAACBW027SBOG is in neither. Three of four inputs are unreachable through get_data. |

**Evidence so far.** Arithmetic reconciliation against live FRED, not a return test: the identity gives \$24.2bn/mo vs the printed \$25bn (3.2% gap), component-by-component \$9.06/\$10.59/\$4.55bn vs \$9/\$11/\$5; the drift identity gives -1.16pp/yr vs the note's 1.2pp/yr; and 'about 4pp, back to the 2019 lows, by end of the decade' reconciles exactly to the 18-Sep-2019 trough of 7.99% arriving in 3.37 years. In-sample verification of the accounting; no evidence on what it earns.

**To test later.** FRED CURRCIR (prefer the H.4.1 currency line given staleness), WTREGEN, TLAACBW027SBOG, WALCL, WRESBAL, WLRRAL. Cross-country: ECB weekly financial statement banknote and government-deposit lines; BoJ current-account balances.

<a id="idea-017"></a>
### IDEA-017 · capital-structure-valuation-wedge

`signal` · **status: screened-fail** · **11/15**
*source:* [2026/07 · crossasset_gs_goal-kickstart_2026-07-27](private/2026/07/crossasset_gs_goal-kickstart_2026-07-27.md)
*applies to:* US/EUR IG and HY credit vs equity of the same issuer universe. Generalizes wherever a capped and an uncapped claim on the same cash flows are separately benchmarked (preferreds vs common, mezzanine vs equity tranche, sub debt vs equity).
<!-- edges -->
*related:* [IDEA-027](#idea-027) attribution picks the instrument · [IDEA-044](#idea-044) is the extreme growth-carried?
*literature:* [fama_french_1993](../papers/paper_notes_fama_french_1993.md) · [ivashina2015](../papers/paper_notes_ivashina2015.md)
*study:* [2026-03-29_expected_returns_ilmanen](../books/2026-03-29_expected_returns_ilmanen/er_book_briefing.md)
*card:* tradable via `etf` · evidence `novel` · family `value` · data `reachable` · role `alpha`
*sketch:* HY OAS percentile vs equity valuation percentile → rotate corporate risk between HYG and SPY
*screen:* 2026-11-09 · **FAIL** · [`credit_equity_wedge_idea017`](../../alpha_research/research/signals/credit_equity_wedge_idea017/signal.yaml) · spec `6b4613fc0728` · RANK_IC -0.104 (NW t -1.60, BH p 1.0); loses to momentum_12_1; half-life below the rebalance period · PROVISIONAL data: BAA10Y and NCBEILQ027S ingested 2026-11-09, awaiting owner sign-off

**Statement.** When credit spreads sit in their richest decile while equity multiples sit near their historical median, allocate corporate risk to equity rather than credit: both are claims on the same firms' cash flows, but the capped instrument offers historically thin compensation while the uncapped one does not. The percentile SPREAD between the two, not either level in isolation, is the signal.
**Thesis.**
- *Economic rationale:* Credit's marginal buyers — insurers, pensions, ratings-bucketed and index funds — must own credit regardless of spread and cannot substitute equity, so reach-for-yield compresses spreads without compressing equity multiples; when spreads are rich relative to equity valuations, equity pays more per unit of the same firms' risk.
- *What it earns:* **mispricing** — credit is overpriced relative to equity by mandate-constrained buyers when spreads sit in their richest decile; the wedge closes as spreads normalise.
- *When it fails:*
  - a recession hits equity harder than credit · proxy `equity_bear`
  - central-bank credit buying holds spreads tight for longer · proxy `qe_expanding`
  - equity multiples are themselves stretched · not measurable: no equity valuation series in the lake

**Mechanism — who pays, why it persists.** Credit's marginal buyer is mandate-constrained: insurers and pensions matching liabilities, ratings-bucketed portfolios, and IG/HY index funds must own the asset class regardless of spread and are structurally forbidden from substituting equity. Equity buyers face no such constraint. A reach-for-yield bid compresses spreads without compressing equity multiples, and persists because the constraint is regulatory and mandate-based. Not free — you accept more idiosyncratic and drawdown risk; the claim is only that you are paid more per unit of it.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | Named genuinely constrained counterparty. Docked from 5 because forward-P/E percentiles and OAS percentiles are not on a common risk-premium scale — the comparison is percentile-to-percentile, a convenience; a cleaner version compares equity risk premium to spread-implied default compensation net of expected loss. |
| Durability | **4/5** | Mandates, ratings buckets and LDI reach-for-yield change on a decade timescale. Docked because the percentile mapping is contaminated by index composition drift — post-2009 HY quality improved and duration shortened, so a given spread percentile no longer represents the same risk. |
| Testability | **3/5** | Verified directly: BAMLH0A0HYM2 returns data through get_data (154 rows on test) and BAMLC0A0CM is registered — the credit leg is NOT a gap, contrary to the source digest. HYG and LQD resolve. Genuine gap is the equity leg: 12m forward P/E needs consensus EPS. Substitutes: Shiller CAPE, trailing earnings, earnings yield minus real yield. *Re-scored 2026-10-25 (4 → 3):* the ICE BofA OAS series in the lake start 2023-10-18 — FRED keeps only three years under the ICE licence — leaving ~18 months before the embargo cutoff, one regime. A testable history needs Moody's Baa − 10y (FRED BAA10Y, 1986+) and Shiller CAPE, both public, neither in the lake: reachable, not in the lake. |

**Evidence so far.** Anecdotal, single cross-sectional snapshot: US HY 279bp at the 95th percentile, EUR HY 256bp at the 98th, IG at the 91st, S&P 12m forward P/E 19.8x at the 58th. No ex-ante test of the wedge as a predictor of subsequent credit-vs-equity relative returns appears anywhere — the wedge justifies a current stance, it is not a validated signal.

**To test later.** FRED BAMLH0A0HYM2, BAMLC0A0CM, BAMLHE00EHYIOAS (EUR HY, unregistered); DFII10; Shiller CAPE monthly; ^GSPC, HYG, LQD total returns for the forward-return leg. Gap: consensus 12m forward EPS; issuer-matched credit/equity pairs for the clean same-cash-flow version.

<a id="idea-018"></a>
### IDEA-018 · effective-breadth-discount-for-self-correlated-strategies

`method` · **status: unvalidated** · **12/15**
*source:* [2013 · factor_aqr_managed-futures_2013](2013/factor_aqr_managed-futures_2013.md)
*applies to:* Any multi-market strategy whose credibility rests on breadth: cross-asset trend, cross-asset carry, global value, multi-country macro signals.
<!-- edges -->
*related:* [IDEA-041](#idea-041) not merged: this one has a code path · [IDEA-037](#idea-037) the breadth claim it discounts · [IDEA-013](#idea-013) same note · [IDEA-010](#idea-010) same inflated statistic · [IDEA-003](#idea-003) compounds: both inflate the same t-stat · [IDEA-009](#idea-009) hedge value and independence in tension
*literature:* [baltussen2021](../papers/paper_notes_baltussen2021.md)
*study:* [2026-06-17_advances_financial_ml](../books/2026-06-17_advances_financial_ml/study_hypotheses.md)
*platform:* [cross_validation.py](../../alpha_research/backtests/stats/cross_validation.py)
*card:* tradable via `process` · evidence `novel` · family `process` · data `in_lake` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **testable now** · blocked by: none · process card: the breadth discount runs on any recorded strategy with the existing stats modules

**Statement.** When breadth is offered in place of a mechanism, discount it by the strategy's own cross-market position correlation. 67 markets x 135 years is not 9,000 independent observations if the strategy systematically holds the same directional bet in every market at once. And the property that most compresses effective breadth is precisely the property being sold: crisis alpha exists because all sleeves go short together.

**Mechanism — who pays, why it persists.** Not a market edge but a research-epistemics correction with a real cost of being wrong: over-stated effective sample size inflates t-stats, deflated-Sharpe and MinBTL calculations, and therefore capital allocation. It persists as an error because breadth is rhetorically persuasive and computing effective breadth requires the strategy's position matrix, which readers of a published note never receive. The sharp version: a strategy's hedge value and its statistical independence are in direct tension — you cannot claim both at full strength.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | No counterparty — an evaluation technique, scored on soundness rather than on who pays. The logic is exact (effective N falls with average pairwise position correlation) and it makes a falsifiable prediction about the note's own numbers, but it corrects a claim rather than generating one. |
| Durability | **5/5** | A statistical identity. Applies unchanged to any future strategy, market or dataset. |
| Testability | **4/5** | Upgraded from 3: verified that alpha_research/backtests/stats ships cross_validation.py, minimum_backtest.py and multiple_testing.py, and runners/ contains working position-producing entrypoints. Fully computable on any strategy we build; not verifiable against the source note's 67-market result, whose position data is unpublished. |

**Evidence so far.** None. The digest asserts 67 markets x 135 years as the anti-data-mining defence and reports no effective-sample or cross-market position-correlation adjustment. This is a critique of the note's inference, not a finding taken from it.

**To test later.** The strategy's own signed-position matrix over time from any runner in alpha_research/backtests/runners/; average pairwise position correlation by period; a modification to the deflated-Sharpe / MinBTL inputs in alpha_research/backtests/stats/cross_validation.py to consume effective rather than nominal sample size.

<a id="idea-019"></a>
### IDEA-019 · selector-must-span-total-expected-return

`method` · **status: unvalidated** · **12/15**
*source:* [2026/07 · macro_gs_em-trader_2026-07-30](private/2026/07/macro_gs_em-trader_2026-07-30.md)
*applies to:* Any cross-sectional ranking — FX carry, equity factor scores, credit relative value, commodity roll yield, and in-house signal construction generally.
<!-- edges -->
*related:* [IDEA-003](#idea-003) the moments a selector must span · [IDEA-023](#idea-023) the funder leg it misses · [IDEA-026](#idea-026) the horizon it misses
*literature:* [koijen_carry_2018](../papers/paper_notes_koijen_carry_2018.md)
*platform:* [fx_carry proposal — ranks on raw rate diffs](../../alpha_research/research/strategies/fx_carry_2026-03-13_blocked/proposal.md) · [sector_rotation_v1 manifest](../../alpha_research/research/pool/sector_rotation_v1/manifest.yaml)
*card:* tradable via `process` · evidence `novel` · family `process` · data `in_lake` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **testable now** · blocked by: none · process card: needs only a selector score and an expected-return proxy from existing runners

**Statement.** Before trusting any cross-sectional ranking statistic, rank-correlate it against the total expected return it is meant to proxy, computed on the same author's own inputs. A selector built from one component of expected return while a forecast of the other exists will systematically misselect: here carry vs the firm's own 12m forecast total return has Spearman +0.19 across 21 currencies (+0.47 dropping two capital-controlled names), and the resulting book picks a leg forecast to lose 2.33% over one forecast to make 6.11%.

**Mechanism — who pays, why it persists.** A research-process control, not a market edge, and scored as such. Its value comes from a structural asymmetry in how selectors are chosen: carry, roll, book yield and spread are observable today at zero cost, while the drift/spot/default component requires a forecast — so selection metrics gravitate to the observable half and the omission is systematic rather than random. Nobody is on the other side; the payer is the analyst's own future P&L. The check is a two-line rank correlation that detects the failure before any backtest.

| | | |
|---|:--:|---|
| Economic rationale | **2/5** | Mechanically true and useful, but no compensated risk and no constrained counterparty — it prevents a loss rather than earning a premium. Scoring it higher would misrepresent what kind of claim it is. |
| Durability | **5/5** | A consistency check on a selector; cannot be arbitraged and does not decay with regime. The specific failure recurs — this repo's own fx_carry_2026-03-13_blocked proposal ranks on raw rate differentials with no drift term (verified present). |
| Testability | **5/5** | Requires only two vectors: selector score and any expected-return proxy. Verified runnable today against every runner in alpha_research/backtests/runners/ (sector_rotation.py, vol_conditioned_reversal.py) with no new data at all. |

**Evidence so far.** In-sample, single vintage, and against a forecast rather than realised returns. The +0.19/+0.47 Spearman is computed on one forecast table dated 29 Jul 2026, so it demonstrates that two rankings disagree — it does not establish that the carry-only ranking loses money. No historical version exists.

**To test later.** Nothing new for the audit. For a historical version: cross-sectional signal scores per date from any existing runner, plus realised forward returns at the matching horizon from data/market_data/prices/. Reporting the time series of that rank correlation is a natural addition to the review pipeline.

<a id="idea-020"></a>
### IDEA-020 · buy-convexity-back-inside-the-risk-factor

`structure` · **status: unvalidated** · **11/15**
*source:* [2025/11 · rates_gs_vol-strategies_2025-11-13](private/2025/11/rates_gs_vol-strategies_2025-11-13.md) , [2026/07 · crossasset_gs_goal-kickstart_2026-07-27](private/2026/07/crossasset_gs_goal-kickstart_2026-07-27.md) **← independent arrival in 2+ reports**
*applies to:* Rates vol (short gamma vs long vega), equity vol (front-month vs back-month), FX (short JPY/CHF carry vs long its convexity), credit (near-dated tranche risk vs far-dated protection); any premium-harvesting sleeve with a term structure of convexity.
<!-- edges -->
*related:* [IDEA-003](#idea-003) why Sharpe cannot score it · [IDEA-034](#idea-034) carry-positive alternative · [IDEA-046](#idea-046) the event-dated version · [IDEA-031](#idea-031) when convexity is cheap · [IDEA-002](#idea-002) the same geometry from the buy side · [IDEA-023](#idea-023) the funding leg's convexity
*literature:* [carr_wu_vrp_2009](../papers/paper_notes_carr_wu_vrp_2009.md) · [rates_vrp](../papers/paper_notes_rates_vrp.md)
*study:* [2026-06-24_volatility_workstation](../studies/2026-06-24_volatility_workstation/README.md)
*card:* tradable via `options` · evidence `novel` · family `carry` · data `gap` · role `alpha`
*sketch:* pair the short-convexity carry leg with long convexity at the same factor's tail
*triage:* 2026-11-11 (DX28 re-triage) · **waiting on instrument** · blocked by: instrument: an options P&L model in the native engine (no work package plans one); dataset: FX implied vol and risk reversals · the question 'is the convexity cheap?' needs option prices and P&L we do not model · **lead power (2026-12-01, autopilot run 25 pm, plan G1; `python -m alpha_research.lead power`, UP-8 screen table):** test `screen`, universe `equity12`, scope `time_series` (an options carry-plus-tail book), IC 0.03 (no published estimate on the card, so the lead's reference IC 0.03 is used as a placeholder), n_trials 2 (family `carry` holds 1 spec) → **0.00**; blocked by an options P&L model either way · **waits for DX50** (owner 2026-12-01: time-series screens will be judged against the baselines by spanning alpha; the current table gives time-series tests almost no chance, so this number will change) · call: **keep**

**Statement.** Manufacture a carry sleeve's diversification inside the sleeve by pairing the short-convexity leg with long convexity bought at the point of the same risk factor where mandated protection demand is NOT concentrated — short front gamma against long back-dated vega, or short a funding currency for carry while long its calls. Paying away part of the carry to buy the tail back from the same market converts a procyclical strategy into a near-zero-correlation one, and that convexity is cheapest exactly when carry is widest and short positioning most crowded.
**Thesis.**
- *Economic rationale:* Near-dated protection is rich because hedgers concentrate their buying where their accounting and mandate windows sit, while far-dated convexity has few natural buyers; pairing a carry sleeve's short near convexity with long far convexity keeps most of the carry and cuts its crash exposure.
- *What it earns:* **both** — a risk premium on the carry leg's short-convexity crash risk, and a mispricing between tenors: near-dated protection is overpriced relative to far-dated.
- *When it fails:*
  - a volatility shock lifts near and far implied vol together · proxy `vol_spike`
  - long calm spells in which the long-dated leg decays · proxy `low_vol`

**Mechanism — who pays, why it persists.** Two funders at two horizons. Near-dated gamma and near-term protection are rich because end users concentrate crash-protection buying where their accounting and mandate windows sit; far convexity is comparatively cheap because far fewer natural buyers extend out the curve. In FX the same shape appears as the carry-crash asymmetry: carry earns the differential because it is short a negatively skewed payoff, and the crash IS the price of the carry — yet implied vol is lowest in calm wide-carry regimes when leveraged short positioning is most crowded and the unwind most self-reinforcing. Both are segmentation effects driven by where hedging mandates live, and mandates move on regulatory timescales.

| | | |
|---|:--:|---|
| Economic rationale | **5/5** | The FX half names both sides explicitly — carry sellers paid to bear a negatively skewed crash payoff, vol sellers underpricing the tail in quiet regimes — and the rates half names where protection demand concentrates. Independent arrival from a rates-vol note and a cross-asset note, neither of which states the reconciliation itself. |
| Durability | **4/5** | UIP failure and carry-crash dynamics are documented across decades and pairs; the identity of the funding currency rotates but the structure does not. Docked because the vol term-structure slope that funds the long-vega leg is compressible by crowding — the payoff shape survives, the return may not. |
| Testability | **2/5** | Verified: there is NO options pricing or P&L module anywhere in alpha_research/backtests — only the exploratory knowledge/studies/_legacy/vix_futures_options_research.ipynb. FX implied vol and 25-delta risk reversals are absent. Spot-side proxies (USDJPY=X, CFTC positioning) test whether drawdown scales with carry width, but 'is the convexity cheap?' cannot be answered here. The polygon connector exists but implements equity aggregates only. |

**Evidence so far.** Rates half, in-sample portfolio statistics (Exhibits 16-17, 2003+): short gamma ~6.7% return / ~11.2% vol; long vega ~2% / ~4%; vol-weighted blend ~6.4% / ~6.7%, with blend correlation near zero across stocks, bonds and 60/40 — but no skew, kurtosis or max drawdown reported for any of the three, and the vol weights appear chosen with full-sample knowledge. FX half: no evidence at all — it is an inference from the cross-asset note's internal inconsistency (a 165 weaker-yen 12m base case alongside a long-JPY-call tail hedge, never reconciled), with strong prior-literature support.

**To test later.** A swaption vol surface by expiry x tenor (proprietary), or a listed proxy: CBOE VIX futures curve (free settlements) plus SPX option chains; JPY/CHF 1m-3m ATM implied vol and 25-delta risk reversals (dealer data). Plus an options pricing / delta-hedging P&L engine built inside alpha_research/backtests — a larger undertaking than any registry addition in this pool.

<a id="idea-021"></a>
### IDEA-021 · administered-price-cpi-wedge

`signal` · **status: unvalidated** · **11/15**
*source:* [2026/01 · economics_gs_japan-outlook_2026-01-06](private/2026/01/economics_gs_japan-outlook_2026-01-06.md)
*applies to:* Inflation swaps, linkers and front-end rates in any jurisdiction with active fiscal price intervention: Japan now, Euro-area energy caps 2022-23, UK energy price guarantee, US ACA/health-CPI methodology shifts.
<!-- edges -->
*related:* [IDEA-028](#idea-028) decompose the print · [IDEA-015](#idea-015) the other arithmetic-not-behaviour wedge
*card:* tradable via `signal_only` · evidence `novel` · family `macro_regime` · data `reachable` · role `conditioner`
*sketch:* legislated share of a CPI print → strip it from inflation surprises before they drive rates signals
*triage:* 2026-11-11 (DX28 re-triage) · **waiting on dataset** · blocked by: dataset: BLS CPI component indices and relative-importance weights, FRED T5YIE (free, not ingested) · conditioner on rates signals; TIP/IEF are tradable in the core pool, so it becomes testable once the components are ingested

**Statement.** A measurable share of any CPI print is set by legislation rather than markets — fuel-tax changes, tuition waivers, capped utilities, administered health prices. These enter the index with a magnitude and a date that are public in advance and exit exactly 12 months later. Forecast the legislated wedge separately from the market-priced core, and trade the divergence between the mechanical path of the published fixing and the smoothed path priced by inflation markets and embedded in backward-looking policy reaction functions.
**Thesis.**
- *Economic rationale:* A known share of CPI is set by legislation with a public magnitude and date and drops out twelve months later; stripping it from inflation surprises keeps rates signals from reacting to fixings whose path is already known.
- *What it earns:* **mispricing** — inflation markets and backward-looking reaction functions price a smoothed path, while the legislated wedge makes the published fixing mechanically predictable around its start and anniversary dates.
- *When it fails:*
  - market-driven inflation swamps the administered share · proxy `high_inflation`
  - legislation is changed or reversed after it is announced · not measurable: no legislation calendar in the lake

**Mechanism — who pays, why it persists.** Inflation swaps and linkers settle on the published fixing, so a mechanically known distortion in the fixing is a cash-settled near-certainty. The constrained parties are LDI and pension hedgers who must hold index-linked exposure regardless of what drives the index, and dealers who hedge fixings on smoothed seasonal assumptions. A second layer sits at the central bank: a reaction function anchored on realised core eases into a legislated disinflation and then meets the base-effect reversal on the anniversary. Persists because capturing it requires reading budget legislation against basket weights — unglamorous, jurisdiction-specific work.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | Names a genuinely price-insensitive counterparty — mandated linker holders settling on a fixing they do not choose — and a mechanically knowable input. Short of 5 only because the wedge is often partially priced by specialist inflation desks who do exactly this work. |
| Durability | **4/5** | The plumbing (legislated prices entering and exiting on a public calendar with published weights) is structural. What varies is whether governments are actively intervening: high in a cost-of-living-politics regime, near zero otherwise. Episodic rather than always-on. |
| Testability | **3/5** | Verified: CPIAUCSL and T10YIE resolve; T5YIE is in treasury_yields.parquet but raises ValueError. US/EA component indices plus BLS relative-importance weights or Eurostat HICP components are free and directly pullable — that version is a 5. Japan specifically is a 1: every FRED-mirrored OECD Japan CPI series died in June 2021, leaving only the annual World Bank proxy. |

**Evidence so far.** Anecdotal, single instance: ~-0.5pp of 2026 Japan core CPI attributed to two legislated measures (gasoline tax rate elimination, free high-school tuition), and this wedge is what pulls core below 2% by mid-2026, which in turn licenses the semiannual rather than accelerated BOJ hiking path. No backtest, no historical wedge series.

**To test later.** CPI component indices with basket weights (FRED subindices + BLS relative importance; Eurostat HICP; Japan via e-Stat — gap); a hand-built calendar of legislated price measures with effective dates and estimated pp contributions from budget documents; inflation breakevens (T5YIE, T10YIE) as free proxies for dealer fixings.

<a id="idea-022"></a>
### IDEA-022 · forced-flow-response-function

`method` · **status: unvalidated** · **11/15**
*source:* [2012 · factor_bridgewater_risk-parity_2012](2012/factor_bridgewater_risk-parity_2012.md) , [2026/06 · flows_gs_cta-bond-futures_2026-06-09](private/2026/06/flows_gs_cta-bond-futures_2026-06-09.md) **← independent arrival in 2+ reports**
*applies to:* Levered risk-parity, vol-target and managed-volatility portfolios cross-asset; the flow lands in equity index and government bond futures. Applies wherever CTA/vol-target AUM is material relative to depth.
<!-- edges -->
*related:* [IDEA-006](#idea-006) not merged: OPPOSITE sign · [IDEA-040](#idea-040) when the cohort has no room left · [IDEA-036](#idea-036) how synchronised the triggers are · [IDEA-001](#idea-001) the portfolio that forces it · [IDEA-052](#idea-052) being paid to take the other side · [IDEA-057](#idea-057) the book-level scaling rule whose users create this flow · [IDEA-059](#idea-059) a relative gap between two indices this flow would have to open · [IDEA-074](#idea-074) a rule-bound flow with a published schedule: the Treasury's auction calendar
*literature:* [bridgewater2012](../papers/paper_notes_bridgewater2012.md)
*card:* tradable via `process` · evidence `novel` · family `process` · data `reachable` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **testable now** · blocked by: none · process card: the trigger runs from SPY/TLT vol and VIX in the lake; ZN is in the frozen CME chain (DX5) for the futures side

**Statement.** For any cohort that trades by a replicable rule under a capacity or volatility constraint, the research deliverable is the conditional flow response function — projected net flow under up/base/down price paths at multiple horizons — not the estimated position level. The level is a stock; the derivative with respect to price is the tradable object. Any inverse-volatility sizing rule carrying leverage converts a volatility spike into a mechanical, calendar-predictable sale, so build the deleveraging schedule explicitly and choose to pre-empt it or supply liquidity into it.

**Mechanism — who pays, why it persists.** The constrained party is the fund itself: its trades are pre-committed by a published rule, a volatility target and a margin agreement, so at execution it is price-insensitive — it must trade whether or not the price is attractive, and cannot wait for a better one. The other side is dealers and liquidity providers warehousing that flow and charging for immediacy. It persists because the rules are written into risk mandates and margin documents that cannot be suspended mid-shock — the same reason it is exploitable is the reason it cannot be fixed — and because threshold-crossing timing is uncertain, so front-running means holding an unhedged position through what may be a false breakout.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | A genuinely forced, price-insensitive seller with a documented trigger, arrived at independently from a 2012 risk-parity note and a 2026 CTA flow note. Not 5 because the flow only moves price if dealer capacity is finite at that moment — that intermediate link is asserted in both sources, never measured — and the counter-trade is widely watched. |
| Durability | **4/5** | Margin rules and vol-target mandates are structural and have grown. But crowding decays the timing edge specifically as more participants model the same trigger. |
| Testability | **3/5** | Corrected downward. The trigger is computable from prices (SPY/TLT realized vol, VIXCLS, a rebalance calendar — all resolve). But ZB/ZN/ZF/ZT exist ONLY as IBKR live-feed definitions in core/market_data_service.py; ZN raises ValueError and no bond-futures series is in the lake, so even the US panel must be ETF-proxied (TLT/IEF/SHY resolve). European contracts absent entirely. Aggregate flow sizing needs CFTC COT (public, no connector anywhere in the repo) and fund AUM (proprietary). |

**Evidence so far.** Near-zero. The CTA note reports one week of model output vs the prior week — 1-month projected flow +\$36.7m DV01 to -\$3.8m DV01, a sign flip — with no hit rate, no out-of-sample record, and a source disclaimer stating the simulated backtest carries 'no assurance'. The risk-parity note offers only that risk parity 'drew down hard' in 2022 and prescribes 2-3x bond leverage with monthly rebalancing, which is the trigger machinery, not evidence. No flow, positioning or AUM data in either.

**To test later.** Continuous front-month settles for ZN/ZB/ZF/ZT (gap — IBKR live only), Bund RX, Bobl OE, Schatz DU, long Gilt (vendor gap); rolling realized vol per contract; DV01 per contract; SPY/TLT realized vol and ^VIX for the ETF-proxy version; CFTC COT for the positioning leg.

<a id="idea-023"></a>
### IDEA-023 · funding-leg-as-first-order-choice

`structure` · **status: unvalidated** · **11/15**
*source:* [2026/07 · macro_gs_em-trader_2026-07-30](private/2026/07/macro_gs_em-trader_2026-07-30.md)
*applies to:* Any carry book: EM FX, G10 FX, and by extension cross-currency-funded credit, rates or commodity carry.
<!-- edges -->
*related:* [IDEA-019](#idea-019) selector must span the funder · [IDEA-020](#idea-020) the convexity of the funding leg · [IDEA-026](#idea-026) annualise the carry pickup · [IDEA-011](#idea-011) the official reaction on the funding leg · [IDEA-051](#idea-051) the same dollar factor as a timing signal
*literature:* [asness2013_fx](../papers/paper_notes_asness2013_fx.md) · [koijen_carry_2018](../papers/paper_notes_koijen_carry_2018.md) · [du_tepper_verdelhan2018](../papers/paper_notes_du_tepper_verdelhan2018.md)
*study:* [2026-03-27_global_macro_trading_gliner](../books/2026-03-27_global_macro_trading_gliner/gmt_book_briefing.md)
*platform:* [fx_carry proposal](../../alpha_research/research/strategies/fx_carry_2026-03-13_blocked/proposal.md)
*card:* tradable via `process` · evidence `novel` · family `process` · data `reachable` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **waiting on instrument** · blocked by: instrument: G10 FX futures (UP-6); dataset: long FX history (FRED DEX* beyond DEXJPUS/DEXUSEU) · FX is not tradable in the core pool and fx.parquet starts 2024-02

**Statement.** In any carry book the short (funding) leg is a first-order decision, not a residual: switching funder changes the carry numerator and the volatility denominator simultaneously, and because the USD is the dominant common factor in EM FX volatility, funding in a non-USD currency can raise carry and lower cross volatility at once. For an identical MXN long, carry-to-vol is 2.07x higher funded in EUR than USD (1.49x more carry x 1.39x less vol), and EUR-funded vol is lower for 8 of 9 legible crosses.

**Mechanism — who pays, why it persists.** The dollar is the global invoicing, funding and reserve numeraire, so a large share of every EM cross's variance is common dollar-factor variance rather than idiosyncratic; expressing the same long against a different funder nets part of that factor out. Not an arbitrage — a construction choice most books never make because the constraint is institutional: mandates and total-return benchmarks are USD-denominated, prime-broker margining and NDF liquidity are USD-centric, and internal risk systems report vs USD. The constrained party is the USD-benchmarked investor who cannot express a non-USD funder even when it dominates ex ante, and knowing this does not let a benchmarked account act on it.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | Names a genuinely constrained counterparty (USD-benchmarked mandates and USD-centric margining plumbing) and the vol effect follows from a documented common dollar factor. Not 5 because it is a construction improvement, not a compensated risk — nobody pays you for it; you remove an uncompensated common exposure. |
| Durability | **4/5** | Downgraded from the extractor's 5 on its own counterexample: TWD's EUR-funded vol was 36% HIGHER, so this is a strong prior, not a law — it fails where the local currency is itself managed against the dollar. Dollar dominance in invoicing and benchmark convention is decade-scale, so the sign is anchored; the magnitude is not. |
| Testability | **3/5** | Verified: all seven G10 crosses plus DX-Y.NYB resolve or sit in fx.parquet, so the G10 version runs today (though fx.parquet starts 2024-02 — dedicated EURUSD_X/USDJPY_X/USDCAD_X/USDCHF_X/NZDUSD_X parquets and yfinance fallback extend it). EM version blocked twice: USDBRL=X confirmed raising ValueError despite being defined in core/market_data_service.py FX_TICKERS (~15-line registry fix), and 12m forward points or NDF quotes are nowhere on the platform. COP, CLP, PEN, CZK, ILS, RON absent from both registries. |

**Evidence so far.** In-sample, single snapshot. The 2.07x decomposition is an arithmetic identity from one date's carry column and ratio table; the 8-of-9 count is a one-date cross-section with no time series and no return test. The internal cross-check is real but limited: five currencies quoted against both funders imply the same USD-EUR differential (CZK 1.5, HUF 1.4, PLN 1.4, RON 1.4, RUB 1.6pp; mean 1.46, dispersion 0.2), validating the arithmetic, not the trade.

**To test later.** Spot for 13 EM crosses plus EURUSD=X to construct EUR-funded crosses; 12m outright forwards or NDF points per currency (or 12m money-market rates) — vendor or central-bank published, currently absent. Registry additions to alpha_research/quant_data/ticker_map.py for the crosses already defined in core/market_data_service.py. Minimum viable test: G10 only, rebuilding each long against USD, EUR, JPY and CHF funders and comparing realised Sharpe.

<a id="idea-024"></a>
### IDEA-024 · horizon-match-regressors-to-instrument

`method` · **status: unvalidated** · **11/15**
*source:* [2025/11 · rates_gs_vol-strategies_2025-11-13](private/2025/11/rates_gs_vol-strategies_2025-11-13.md)
*applies to:* Any term structure explained by a factor model: implied vol surfaces, the yield curve, credit spread curves by maturity bucket, commodity forward curves.
<!-- edges -->
*related:* [IDEA-033](#idea-033) residual is model error at the long end · [IDEA-045](#idea-045) the state variable it scopes · [IDEA-007](#idea-007) the term-premium component it scopes · [IDEA-048](#idea-048) the volatility case of horizon matching
*literature:* [diebold2006](../papers/paper_notes_diebold2006.md) · [nelson1987](../papers/paper_notes_nelson1987.md) · [svensson1994](../papers/paper_notes_svensson1994.md)
*study:* [2026-03-26_fixed_income_relative_value_analysis_2e](../books/2026-03-26_fixed_income_relative_value_analysis_2e/firv_book_briefing.md)
*card:* tradable via `process` · evidence `novel` · family `process` · data `reachable` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **waiting on dataset** · blocked by: dataset: Philadelphia Fed SPF dispersion and NY Fed HLW r* (free, not ingested); DGS1 and DGS20 · process card; the yield-curve replication needs the forecast-dispersion regressors

**Statement.** A factor model's explanatory power is not uniform across a term structure — it holds only where the horizon of the explanatory variables spans the horizon of the instrument. Cyclical macro variables explain short-dated implied vol well (adj. R^2 ~0.7-0.85) and long-dated poorly (~0.3-0.4), because long-dated instruments price regime-change risk beyond any forecast panel's reach. Report fit across the whole grid, and refuse to let a short-horizon result be generalised in prose to 'the surface'.

**Mechanism — who pays, why it persists.** Structural rather than behavioural: consensus forecast panels extend only one to two years, so by construction they contain zero information about states ten to thirty years out. What remains in the long-dated instrument is the price of regime uncertainty — a different risk, plausibly bearing a different premium and facing different buyers, since pension and insurance ALM hedging is the natural long-dated bid and is price-insensitive in a way no cyclical macro variable can proxy. Consequence: the residual from a cyclical fair-value model is a meaningful premium estimate at the short end and mostly model error at the long end.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | The information-horizon argument is structural and near-tautological, and it names a plausible long-dated counterparty (ALM hedgers). But it is a specification rule that scopes other people's signals rather than an edge with a payer — and the source note does not make this argument; it is the reader's inference from the R^2 grid against the prose. |
| Durability | **5/5** | A property of what forecast data exists, not of any market regime. Forecast panels will keep ending at one to two years, and long-dated instruments will keep pricing beyond that. |
| Testability | **3/5** | Verified: DGS2, DGS5, DGS10, DGS30 resolve, but DGS1 and DGS20 sit in treasury_yields.parquet and raise ValueError. The yield-curve replication (adj. R^2 decaying with maturity) needs SPF dispersion and NY Fed HLW r* — both public, both unregistered. The vol-surface version needs swaption grids and is out of reach. |

**Evidence so far.** In-sample, full-sample adj. R^2 across the expiry x tenor grid (Exhibit 11): roughly 0.7-0.85 for 1m-1y expiries across most tenors, degrading to 0.3-0.4 at 30y tenor and 10y+ expiry. The decay is in the exhibit; the scope-limitation reading is inference, since the prose generalises the strong fit to 'the surface' more broadly than the exhibit supports.

**To test later.** Yield-curve replication: DGS1/2/5/10/30, Philly Fed SPF forecast dispersion (public, unregistered), NY Fed HLW r* (public, unregistered). Vol-surface version: swaption ATM vol grid by expiry x tenor (proprietary).

<a id="idea-025"></a>
### IDEA-025 · sharpe-gain-is-diversification-not-leverage

`method` · **status: unvalidated** · **11/15**
*source:* [2012 · factor_bridgewater_risk-parity_2012](2012/factor_bridgewater_risk-parity_2012.md)
*applies to:* Any levered vol-targeted or risk-budgeted portfolio, in any market or currency where the financing leg is priced separately from the asset leg.
<!-- edges -->
*related:* [IDEA-008](#idea-008) not merged: diagnostic vs return source · [IDEA-001](#idea-001) the correlation that fails with financing · [IDEA-004](#idea-004) the identity it corrects
*literature:* [frazzini_pedersen_bab_2014](../papers/paper_notes_frazzini_pedersen_bab_2014.md)
*card:* tradable via `process` · evidence `novel` · family `process` · data `reachable` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **testable now** · blocked by: none · process card: the financing break-even can use SR3/ZQ from the frozen CME chain (DX5) plus DFF, both in the lake

**Statement.** Leverage is Sharpe-neutral before financing costs and Sharpe-negative after, so none of a levered balanced portfolio's claimed improvement comes from leverage itself — all of it comes from the correlation matrix. The right diagnostic is the break-even financing spread at which the levered balanced portfolio stops beating the unlevered concentrated one; that spread is the actual margin of safety.

**Mechanism — who pays, why it persists.** The financing counterparty — prime broker, repo desk, or the futures basis — extracts a spread that is the mirror of the leverage-aversion premium; the levered holder keeps the difference. The trap is correlated failure: financing spreads widen and stock-bond correlation turns positive in the SAME inflation or liquidity shock, so the cost leg and the diversification leg break together. Unlevered summary statistics hide this convexity, which is why framework notes that never price the financing leg systematically overstate the edge.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | Downgraded from the extractor's 4. A named cost-payer and a real correlated-failure channel, but it identifies where the edge is NOT — derivative of [IDEA-008](#idea-008) and [IDEA-001](#idea-001) rather than a source of return in its own right. |
| Durability | **5/5** | Scale-invariance of the Sharpe ratio is algebra. The joint blow-out of financing spreads and cross-asset correlation in stress is a structural feature of funding markets, repeatedly observed. |
| Testability | **3/5** | DFF resolves; SOFR is in treasury_yields.parquet but raises ValueError. The achievable financing cost — futures-implied rate, PB spread, ETF borrow — is not in the lake at all. A public proxy exists via ES and ZN calendar spreads but is not ingested, so the honest break-even is one data source away. |

**Evidence so far.** None. The digest reports the 'leverage improves Sharpe' claim without derivation or cost accounting; this idea is a correction to it, not a finding from it.

**To test later.** Asset returns as in [IDEA-004](#idea-004); FRED SOFR, EFFR, DTB3; ES and ZN front/back calendar spreads to back out implied financing (gap); FRED NFCI (present in macro_indicators.parquet but unregistered) or a TED-style spread as a funding-stress conditioner.

<a id="idea-026"></a>
### IDEA-026 · annualise-the-level-claim-against-the-competing-rate

`risk` · **status: unvalidated** · **11/15**
*source:* [2026/04 · macro_gs_jpy-macro-trading_2026-04-07](private/2026/04/macro_gs_jpy-macro-trading_2026-04-07.md) , [2026/07 · flows_gs_japan-savings-jgb-demand_2026-07-20](private/2026/07/flows_gs_japan-savings-jgb-demand_2026-07-20.md) , [2026/07 · macro_gs_em-trader_2026-07-30](private/2026/07/macro_gs_em-trader_2026-07-30.md) **← independent arrival in 2+ reports**
*applies to:* Any negative-carry RV position (curve trades, cash-futures basis, credit curves, commodity calendars); any carry-vs-value ranking (FX, credit spread vs expected default drift, commodity roll vs inventory normalisation); any government bond, FX or equity market on official-flow, SWF-reallocation or QT/issuance-remit headlines.
<!-- edges -->
*related:* [IDEA-019](#idea-019) same class of selector error · [IDEA-023](#idea-023) carry net of the funder · [IDEA-038](#idea-038) level vs pace is the same split · [IDEA-042](#idea-042) size the flow per unit time · [IDEA-002](#idea-002) a target published with no horizon · [IDEA-029](#idea-029) annualise before trading it
*literature:* [koijen_carry_2018](../papers/paper_notes_koijen_carry_2018.md) · [asness_value_momentum_2013](../papers/paper_notes_asness_value_momentum_2013.md)
*study:* [2026-03-26_fixed_income_relative_value_analysis_2e](../books/2026-03-26_fixed_income_relative_value_analysis_2e/firv_book_briefing.md)
*platform:* [fx_carry proposal](../../alpha_research/research/strategies/fx_carry_2026-03-13_blocked/proposal.md)
*card:* tradable via `process` · evidence `novel` · family `process` · data `in_lake` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **testable now** · blocked by: none · process card: the annualising rule runs on the UST curve (DGS2/5/10/30 in the lake)

**Statement.** Every level claim must be converted to a per-unit-time rate through its delivery or reversion horizon and compared against the competing rate over the same period, before it becomes a position. Three forms: target divided by carry defines an implicit maximum holding period and therefore an implicit stop; a valuation gap becomes an annual drag of gap x (1 - 2^(-1/h)) that must be netted against carry pickup before ranking; and an announced flow effect delivered over years must be divided by that horizon and set against the instrument's realised weekly volatility. A published target with no horizon has not specified a trade.

**Mechanism — who pays, why it persists.** Different counterparty in each form, same arithmetic. The carry receiver is paid to be patient and is compensated precisely for the convergence not happening on schedule — a negative-carry convergence trade is economically a long option on FAST convergence with the carry as premium, so expected return depends on the SPEED of the move, not just its size. In the valuation form the payer is the horizon mismatch itself: the trade is evaluated over 3-12 months while reversion has a 3-5 year half-life, so the drag never appears inside the evaluation window. In the flow form the payer is discretionary, event-driven money pricing a stock effect within hours while the quantity arrives as a rate over years — you are compensated for supplying liquidity to headline demand.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | Three independent arrivals of one operation, which is itself evidence the omission is systematic. But in all three forms nobody is forced onto the other side — headline chasers can decline to chase, and the carry receiver is fairly compensated rather than mispricing. It corrects your own expected return; it does not extract one. |
| Durability | **4/5** | The arithmetic is timeless and the horizon-mismatch cause is structural, but the fade version is competable — nothing stops more macro funds running the same three lines — and the half-life parameter h is unstable enough (the PPP puzzle) that the specific drag number never transfers. |
| Testability | **4/5** | General rule testable on any spread in the lake with a computable roll/carry: DGS2/DGS5/DGS10/DGS30 all resolve for a UST curve-trade test bed. BIS REER is public for the valuation-gap version, with half-life estimable per currency from an AR(1) on the REER itself. Specific instances blocked: 10s40s JGB carry needs a JGB curve and repo; 30y JGB asset-swap spreads have no public feed at all. |

**Evidence so far.** Arithmetic on single instances, no tested version. Carry form: 0.83bp/month against a 148bp-to-100bp target burns ~10bp/year, 21% of total target P&L per year — net of carry the flattener returns 38bp at 12 months and 28bp at 24; neither the December nor the April note states a horizon anywhere. Valuation form: long-COP/short-CLP earns 9.6pp carry against a 37.1pp valuation spread running the wrong way, netting ~-5%/yr at h=4 (7.65/5.90/4.80pp at h=3/4/5 — the parameter is doing the work), while the same book's other legs were valuation-neutral at -0.21pp, so the effect is pair-specific. Flow form: 3-6bp over 2-4 years = 0.014-0.058bp/week against an 8bp one-week realised round trip, a 0.2-0.7% signal-to-noise ratio, with the spread at its richest print in the Jan-25 to Jul-26 window; the fade was never tracked to resolution.

**To test later.** UST curve via FRED DGS2/5/10/30 with roll-down carry for the general test; BIS broad REER monthly (public) plus AR(1) half-lives for the valuation form; announcement date/time series (hand-collected) plus trailing realised weekly vol for the flow form. Blocked specifics: JGB par curve, GC repo, 30y JGB ASW, EM forward points.

<a id="idea-027"></a>
### IDEA-027 · risk-attribution-selects-hedge-instrument

`method` · **status: unvalidated** · **11/15**
*source:* [2026/07 · crossasset_gs_goal-kickstart_2026-07-27](private/2026/07/crossasset_gs_goal-kickstart_2026-07-27.md)
*applies to:* Any asset with a listed options market and a decomposable risk model — S&P puts vs cutting equity beta, CDX payers vs spread-duration cuts, FX equivalents.
<!-- edges -->
*related:* [IDEA-003](#idea-003) moments the hedge choice depends on · [IDEA-044](#idea-044) same decompose-before-acting move · [IDEA-017](#idea-017) the wedge it instruments · [IDEA-034](#idea-034) whether the hedge survives
*literature:* [ang_hodrick_xing_zhang_2006](../papers/paper_notes_ang_hodrick_xing_zhang_2006.md)
*card:* tradable via `process` · evidence `novel` · family `process` · data `in_lake` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **testable now** · blocked by: none · process card: macro features and drawdown labels are in the lake; ES options (frozen, DX5) cover a put-hedge proxy

**Statement.** The level of a drawdown-probability estimate tells you nothing about how to hedge; its attribution does. Risk attributed to valuation carries no timing content — the level is highly persistent and the trigger exogenous — so the efficient response is time-limited convexity. Risk attributed to deteriorating growth is trending and serially correlated, so the efficient response is simply reducing exposure. Decompose the model output before choosing the instrument.

**Mechanism — who pays, why it persists.** A statistical property of the signals rather than a market inefficiency, and labelled as such. Valuation is near-unit-root and weakly informative at short horizons — rich markets stay rich for years — so a linear short bleeds carry waiting for an exogenous trigger; an option caps that bleed and pays only if the trigger arrives. Growth deterioration is serially correlated in changes, giving persistence a linear position captures without paying the variance risk premium. On the other side of the convexity leg: option sellers harvesting the VRP. The claim is only about WHEN paying that premium is efficient.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | An honest 3. A real statistical argument about the differing autocorrelation of valuation vs growth signals, but no constrained counterparty is named and the convexity leg pays a well-documented risk premium — a plausible story with no identified payer. |
| Durability | **4/5** | A property of the signals themselves, so not competed away like a price anomaly. Docked because VRP level and the implied-vol term structure vary enough across regimes to move the crossover point at which convexity beats beta reduction. |
| Testability | **4/5** | Verified: BAMLH0A0HYM2, VIXCLS, DGS10, T10YIE, UNRATE all resolve, and vix3m_daily.parquet plus equities.parquet from 2005 support the drawdown-label side; shap is pip-installable. Gap: SPX option chains for realistic put-hedge P&L. Also worth replicating the note's weakest link — Shapley over correlated macro features is attribution-order-sensitive. |

**Evidence so far.** None ex-ante. A single dated snapshot (~20-25% probability of a >20% 12m drawdown, attributed almost entirely to the valuations bucket) with no out-of-sample validation, and the digest itself names this Shapley attribution as the note's weakest link — the most load-bearing inferential claim and the least interrogated.

**To test later.** FRED ISM/USSLIND, BAMLH0A0HYM2, DGS10, T10YIE, UMCSENT; Shiller CAPE; ^GSPC daily for drawdown labels; VIX and VIX3M as a crude convexity-cost proxy; Python shap. Gap: SPX option-chain history.

<a id="idea-028"></a>
### IDEA-028 · decompose-the-headline-aggregate

`method` · **status: unvalidated** · **11/15**
*source:* [2026/01 · economics_gs_japan-outlook_2026-01-06](private/2026/01/economics_gs_japan-outlook_2026-01-06.md) , [2026/05 · rates_gs_fed-balance-sheet_2026-05-21](private/2026/05/rates_gs_fed-balance-sheet_2026-05-21.md) , [2026/06 · flows_gs_cta-bond-futures_2026-06-09](private/2026/06/flows_gs_cta-bond-futures_2026-06-09.md) **← independent arrival in 3 reports**
*applies to:* Any macro series where an annual average is the headline (GDP, IP, retail sales, credit growth), and any central-bank reserve system used as a conditioning variable for duration, credit or risk-asset exposure — US, ECB (banknotes + government deposits), BoJ (current-account balances). Extended 2026-08-15 to **any published figure accompanied by a breakdown** — scenario grids, sector attributions, flow decompositions, P&L attributions, index contributions.
<!-- edges -->
*related:* [IDEA-041](#idea-041) not merged: arithmetic vs dependency · [IDEA-016](#idea-016) the reserves half · [IDEA-015](#idea-015) the growth-arithmetic half · [IDEA-042](#idea-042) the denominator version · [IDEA-021](#idea-021) recompute the print first
*platform:* [professional_report.py — no contribution table](../../alpha_research/backtests/reporting/professional_report.py) · [report.py](../../alpha_research/backtests/reporting/report.py)
*card:* tradable via `process` · evidence `novel` · family `process` · data `in_lake` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **testable now** · blocked by: none · process card: GDPC1, WRESBAL and WTREGEN are now in the lake, so both halves run

**Statement.** Recompute every headline aggregate from its components before treating it as information, and measure in the units of the constraint that actually binds. Annual-average growth mechanically embeds the prior year's within-year path, so a series can print decelerating annual growth while quarter-on-quarter momentum accelerates — report carryover, Q4/Q4 and annual-average together. Central-bank liquidity is reserves divided by commercial-bank assets, never headline balance-sheet size, whose week-to-week momentum is near-uncorrelated with the liquidity that prices the front end.

**Extension added 2026-08-15 (third source) — when the recomputation leaves a residual, the residual is itself the measurement.** The original statement says *recompute*; it does not say what to do when the sum misses. Test the residual across every cell of the breakdown you are given:

- **Sign-coherent with the headline across independent cells, scaling with the scenario** → an *omitted component set*, not an error. The claim is internally consistent, but you have lost **attribution** — and the unattributed fraction is the honest discount to apply to it.
- **Small and sign-random** → transcription or rounding. Ignore.
- **Large and sign-incoherent** → aggregate and breakdown come from different runs or vintages. Discard the headline.

Two cells suffice to run the test, and it costs nothing. The live instance: the GS CTA note publishes four scenario cells; every one leaves a residual, and every residual matches its headline's sign (+/+, +/+, −/−, +/+) while scaling with the scenario — so the model's universe is wider than its prose (Figure 1 is captioned "by Country/Region"; the commentary names nine contracts). The consequence is the point: in the one cell where all nine named contracts are given, they sum to **−\$0.2m** against a **−\$3.8m** headline, so **≈95% of the number the note's conclusion rests on comes from markets the reader is never shown.** Attribution failure, not arithmetic failure — and the distinction is only visible because the residual was tested rather than just noticed. *(Prior passes had flagged the single-cell mismatch as "unresolvable from the text"; the four-cell sign test is what resolved it.)*

**Mechanism — who pays, why it persists.** No compensated risk and no constrained counterparty — a measurement fix, and it should be scored as one. What gives it structure is that the informative component is systematically diluted by mechanical ones the publisher does not control: statistical carryover and base-year one-offs in the growth case; currency demand and fiscal cash management in the reserves case. The correct series sit in lower-profile releases than the headline that wire services quote and vendor dashboards carry. The distortion is not concealed, merely unrecomputed — which also means it decays if the better series become standard.

| | | |
|---|:--:|---|
| Economic rationale | **2/5** | **Held at 2 despite a third independent arrival.** Three arrivals of the same correction, still no payer in any of them. Professional macro desks run the growth decomposition routinely, so its value is defensive rather than positive-expectancy; the reserves version is better because the wedge has an exogenous cause, but it is still measurement quality, not risk premium. The 2026-08-15 residual extension is a sharper diagnostic, not a mechanism — a method that tells you how much of a claim is unattributable does not create a transfer. |
| Durability | **5/5** | Arithmetic properties of how statistics are published plus a balance-sheet identity. Cannot decay while agencies publish annual averages and autonomous factors absorb the difference between assets and reserves. The residual test inherits this: it is addition. |
| Testability | **4/5** | Growth half is a 5: quarterly real GDP levels give carryover, Q4/Q4 and annual-average from one series, with PIT shifting default-on for revisions — though GDP resolves while GDPC1 raises ValueError despite sitting in macro_indicators.parquet. Reserves half is a 3: WRESBAL and WTREGEN confirmed unresolvable, TLAACBW027SBOG in no registry, and fed_liquidity.parquet only covers 2024-02 onward. Residual half is a 5 and needs no market data at all — it runs on any document with a breakdown, and was executed in full on the CTA note. |

**Evidence so far.** Residual half: fully worked, four cells, on the GS CTA note (see the extension above) — the only part of this idea that has been run end-to-end rather than proposed. Growth: one instance — Japan 2026E annual-average real GDP 0.8% vs 1.2% in 2025 (reads as deceleration) while Q4/Q4 accelerates from 0.7% to 1.1%, with base-year one-offs named (auto-production stoppage, a services-survey methodology change in 2025Q1). Reserves: weekly since Jan-2024, n=134, corr(dWALCL, dWRESBAL) = 0.189, sd \$17.3bn vs \$73.5bn, while net liquidity reaches corr 0.72-0.73 — ~3.8x better; plus one ex-post episode where WALCL rose \$24.5bn (a momentum filter says LONG DURATION) while reserves fell \$145bn and DGS10 sold off +11bp. No ex-ante test either side, no return series attached.

**To test later.** Quarterly real GDP levels (FRED GDPC1 and the OECD quarterly family) plus optional SPF individual responses to size the wedge markets trade against; FRED WRESBAL, TLAACBW027SBOG, WTREGEN, RRPONTSYD, WALCL, TREAST, WSHOMCB with DGS2/DGS10 and IEF/TLT as the validation dependent. For the residual half there is nothing to test — it is a standing audit to run on every future digest, and the natural place to institutionalise it is our own output: `alpha_research/backtests/reporting/professional_report.py` and `report.py` currently emit **no per-ticker or per-sleeve contribution at all** (verified 2026-08-15), so our own reports cannot be residual-tested. A contribution table that sums to the headline, with the residual flagged when it does not, would close that.

<a id="idea-029"></a>
### IDEA-029 · real-rate-buffer-supply-shock-reaction

`regime` · **status: unvalidated** · **10/15**
*source:* [2026/07 · macro_gs_em-trader_2026-07-30](private/2026/07/macro_gs_em-trader_2026-07-30.md)
*applies to:* EM local front-ends and EM FX under a commodity/supply shock; generalises to any inflation-targeting complex facing a common shock, with the DM vs EM split of 2021-22 as the natural out-of-sample analogue.
<!-- edges -->
*related:* [IDEA-038](#idea-038) reaction function vs priced path · [IDEA-026](#idea-026) annualise before trading it
*literature:* [obstfeld2005](../papers/paper_notes_obstfeld2005.md)
*study:* [2026-03-27_global_macro_trading_gliner](../books/2026-03-27_global_macro_trading_gliner/gmt_book_briefing.md)
*card:* tradable via `signal_only` · evidence `novel` · family `rates_curve` · data `gap` · role `alpha`
*sketch:* ex-ante real policy rate buffer across central banks → sort front-end reaction to a supply shock (non-US futures)
*triage:* 2026-11-11 (DX28 re-triage) · **not testable** · blocked by: dataset: point-in-time inflation-forecast vintages for many central banks (none at event frequency) · the PIT problem binds, not the data, and non-US front ends are not tradable · **lead power (2026-12-01, autopilot run 25 pm, plan G1; `python -m alpha_research.lead power`, UP-8 screen table):** test `screen`, universe `equity12` (about ten central banks' front ends, nearest studied breadth), scope `cross_sectional`, IC 0.03 (no published estimate on the card, so the lead's reference IC 0.03 is used as a placeholder), n_trials 5 (`rates_curve`) → **0.30** on the placeholder IC only · call: **keep, still not testable** — the number says a cross-central-bank sort would be worth a trial if the point-in-time forecast vintages and tradable non-US front ends existed; neither does, so no trial

**Statement.** Under a supply-driven inflation shock, the cross-section of central-bank reaction — and therefore local front-end direction — sorts on the ex-ante real policy rate buffer (policy rate minus forward-looking CPI), not on the country's exposure to the shock. Large restrictive buffers look through the shock or even cut; negative buffers must hike to rebuild regardless of oil exposure. Critically, the buffer is convention-sensitive: India swings 2.7pp purely on which fiscal-year CPI forecast is used, so the sort key must be convention-standardised before it is a signal.
**Thesis.**
- *Economic rationale:* Under a supply shock, a central bank with a restrictive real policy rate can look through it, while one with a negative real buffer must hike whatever its exposure; the response is set by the framework, so it is forecastable before the meeting.
- *What it earns:* **mispricing** — front-end positioning set off headline commodity beta misprices the reaction: markets price exposure to the shock rather than the policy buffer.
- *When it fails:*
  - a broad inflation surge forces every bank to hike whatever its buffer · proxy `high_inflation`
  - a global crisis forces every bank to ease · proxy `equity_bear`
  - CPI-forecast conventions change the buffer ranking · not measurable: forecasts by convention are not in the lake

**Mechanism — who pays, why it persists.** An inflation-targeting central bank with an already-restrictive real stance has bought insurance against second-round effects and can treat a relative-price shock as transitory without risking expectations; one running an accommodative real stance would ratify the shock into expectations, so it must act. The behaviour is largely mandated by the framework rather than discretionary, which is why it is forecastable ahead of the meeting. The other side is flow positioned off headline commodity beta — payers and receivers set by the size of the shock rather than the reaction function.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | The reaction function is mandate-driven and the constrained party identifiable — inflation targeters with credibility at stake. Not 5 because the buffer is not a compensated risk: you are forecasting a policy decision, and payment arrives only if the market has priced the shock rather than the reaction. |
| Durability | **4/5** | Holds while independent inflation targeting is the dominant framework. Breaks under fiscal dominance, an FX anchor, or overt political pressure — and it would break SILENTLY, since the buffer would still compute. Turkey is the standing counterexample in the same table. |
| Testability | **2/5** | EM policy rates have no source on this platform, and forward-looking CPI forecast vintages are harder still — using realised CPI introduces look-ahead. Public routes exist (BIS policy rate database free CSV; IMF WEO / OECD forecasts) but are semi-annual, too coarse for a 13-day event window. The PIT problem, not the data, is the binding constraint. |

**Evidence so far.** Descriptive and anecdotal, one episode. Six to eight country-decisions in July 2026 (SARB held against full hike pricing, Bank Indonesia held, Hungary/Brazil/Mexico cut, NBP signalled September) are consistent with the buffer ordering, but this is a single shock with no formal test, no base rate, and no count of countries where the ordering failed. The buffer numbers are the digest author's recomputation, and they disagree with the note's own Exhibit 14 placement of India — which is how the convention sensitivity was found.

**To test later.** BIS policy rate database or per-country CB rate series; forward-looking CPI forecasts WITH vintage dates (IMF WEO semi-annual; Consensus Economics paid/monthly is the only one fine enough for event studies); market-implied policy paths from OIS/FRA per country (hard gap). Minimum viable: US, EA, UK, JP, CA, AU, SE, NO across the 2021-22 energy shock using FRED policy rates and SPF/ECB SPF vintages.

<a id="idea-030"></a>
### IDEA-030 · wam-drift-reveals-tenor-demand

`signal` · **status: unvalidated** · **12/15**
*source:* [2026/07 · flows_gs_japan-savings-jgb-demand_2026-07-20](private/2026/07/flows_gs_japan-savings-jgb-demand_2026-07-20.md)
*applies to:* Long-end government curves wherever a large mandated holder's maturity profile is disclosed — JGB 20s/30s, USTs via SOMA's maturity ladder, gilts via the APF, EUR long end via insurer regulatory filings.
<!-- edges -->
*related:* [IDEA-042](#idea-042) free float the WAM drift implies · [IDEA-005](#idea-005) which sector loses its buyer · [IDEA-006](#idea-006) the same mandated holder
*literature:* [litterman1991](../papers/paper_notes_litterman1991.md)
*study:* [2026-03-26_fixed_income_relative_value_analysis_2e](../books/2026-03-26_fixed_income_relative_value_analysis_2e/firv_book_briefing.md)
*card:* tradable via `etf` · evidence `novel` · family `rates_curve` · data `in_lake` · role `alpha`
*sketch:* drift in a mandated holder's portfolio WAM → its true duration demand, tilt IEF/TLT
*triage:* 2026-11-12 (triage goal, autopilot run 11) · **US leg closed at triage, no trial** · blocked by: holdings files of a non-policy mandated holder (GPIF, APF, insurer filings) and long-end curve points or instruments outside the US · **Written prior (DX23).** (1) *Expected effect:* if the thesis held on SOMA, a small slow effect on TLT against duration-matched IEF, monthly IC about 0.03–0.05 (our estimate: published supply effects on bond returns show up over years, not months (Greenwood–Vayanos 2014), purchase effects are priced at announcement (D'Amico–King 2013), and our nearest test, the reserve-drain state of IDEA-016, had IC 0.04 outside the QE era). (2) *Power:* 249 months to the 2025-03-25 clock (2004-07 →) give $t \approx IC\sqrt{T} \approx 0.5$–$0.8$; the signal has only 12 sign runs of its 12-month change (autocorrelation 0.99 at one month), so about a dozen independent episodes. As the fifth `rates_curve` spec the screen needs roughly $t \ge 2.2$ (IC about 0.14): chance of clearing it under 10% even with the thesis true. (3) *One-sign check:* the test would be one spread series (TLT minus duration-matched IEF), so drift is small and always-long is not the bar, but two names leave no cross-section (SCREEN-053). (4) *Prior art:* IDEA-016 and SCREEN-055 (Fed balance-sheet states earn their IC inside QE and fade or invert outside it), IDEA-005 (duration control), VERDICT-014. **Why closed, beyond power:** on SOMA the WAM does not measure duration demand, because the portfolio's size moves far more than its mix. Described on the holdings alone (no returns looked at): the 12-month change in WAM and the 12-month change in maturity-weighted par agree in sign in only 53% of months (correlation 0.00). In 2020, the largest absorption of duration on record, WAM fell (bills and short notes were bought too); in 2023–24, while runoff handed duration back to the market, WAM rose (short paper matured first). The card's rule (falling WAM = net supplier of duration) assumes a holder of roughly constant size and reads these episodes with the wrong sign. The measure that is right for the Fed, maturity-weighted holdings against the float, is the announced QE/QT stock itself: it is [IDEA-042](#idea-042)'s object, public in advance, and covered by the thesis's own failure condition `qe_expanding`. The card's claim is about holders whose drift is not headlined (a pension fund replacing 83% of its roll-down); SOMA is the opposite case. The US leg is settled without a trial; the card stays `unvalidated` for its other legs. The SOMA dataset stays useful for IDEA-042 and as the regime series for rates tests. The `ideas queue` command still lists this card as dispatchable (it ranks on card fields only; the blocked-by field is UP-14) · **lead power (2026-12-01, autopilot run 25 pm, plan G1; `python -m alpha_research.lead power`, UP-8 screen table):** test `screen`, universe `equity12` (TLT against duration-matched IEF), scope `time_series`, IC 0.04 (the card's written prior, 0.03–0.05: Greenwood & Vayanos 2014, IDEA-016's 0.04 outside QE), n_trials 5 (the fifth `rates_curve` spec) → **0.013**; the US leg stays settled on the WAM measurement problem whatever the bar · **waits for DX50** (owner 2026-12-01: time-series screens will be judged against the baselines by spanning alpha; the current table gives time-series tests almost no chance, so this number will change) · call: **keep**

**Statement.** Read a large mandated holder's duration demand from the drift in its portfolio weighted-average maturity, not from its stated policy or notional purchases: a holder whose WAM is falling replaces less than 100% of annual maturity decay and is therefore a net supplier of duration to the market even while it is a net buyer of bonds. It is the cleanest available falsification of any 'constrained buyer supports the long end' story.
**Thesis.**
- *Economic rationale:* Roll-down shortens a static portfolio by a year every year, so a mandated holder's weighted-average-maturity drift shows how much long-end duration it really replaces; a falling WAM makes it a net supplier of duration even while it buys bonds.
- *What it earns:* **mispricing** — long-end prices assume a mandated buyer's support that its WAM drift shows is decaying; the long end is overpriced while the drift goes unreported.
- *When it fails:*
  - the central bank buys the long end · proxy `qe_expanding`
  - a flight-to-quality rally in duration · proxy `equity_bear`
  - the holder changes its policy asset mix · not measurable: the holder's policy mix is not in the lake

**Mechanism — who pays, why it persists.** Roll-down mechanically shortens a static portfolio by one year per year, so holding WAM flat requires continuously buying longer maturities; observed WAM drift is a direct read on the replacement rate of the holder's long-end bid. GPIF's JGB WAM fell 10.7y (2020) to 9.7y (2026) — a ~83% replacement rate — so the long-end tilt used to justify 'most bang for the buck at the long end' is real but incomplete and decaying, and the market must absorb the duration the holder declines to replace. Persists because holdings files are published while WAM drift is never headlined, and because tenor demand is set by liability structure and internal risk limits moving on multi-year timescales.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | Roll-down arithmetic is an identity and the holders are named and liability-constrained, so the duration-supply channel is mechanical rather than statistical. Docked because the link from a slowly drifting replacement rate to realised curve shape is established nowhere — many other duration suppliers and demanders sit in between. |
| Durability | **4/5** | Liability structures, internal risk limits and disclosure regimes all move slowly, so both the signal and its observability persist. Not 5 because a mandate review or ALM regime change can reset a holder's tenor demand discontinuously. |
| Testability | **4/5** | Re-scored 2026-11-12 (was 2): the cleanest test bed, NY Fed SOMA holdings by security, is now ingested and verified (weekly from 2003, WAM reproduced against the API's own figure on 60 sampled dates, totals against the H.4.1), and TLT/IEF are in the core pool. Not 5: one holder and one curve only; GPIF, the APF and insurer files have no connector, and the JPY long-end points are missing, so the cross-holder claim stays untested. Earlier note: Computable in principle from public files but every one needs a new connector and non-trivial parsing. NY Fed SOMA holdings by maturity (weekly, public) is the cleanest test bed; GPIF annual ISIN-level holdings exist since 2019. Nothing relevant is in the lake — no JGB 20y/30y cash points, no maturity-bucket holdings feed anywhere — and the dependent variable, long-end curve shape, is also missing on the JPY side. |

**Evidence so far.** In-sample descriptive, one holder, no link tested. Exhibit 4 shows GPIF JGB WAM 10.7y to ~9.7y while the exhibit's own title calls it 'relatively steady'; gilts 21y to ~12.3y, EGBs 10.5 to ~9.3, USTs flat at ~7.5-8y. The supporting curve-flow evidence is asymmetric: the sub-2y selling used to argue a long-end tilt is clear in USTs (~-15 to -22bn/yr) but near zero in JGBs, while the text claims it shows 'this for both'.

**To test later.** GPIF annual ISIN-level holdings files (public since 2019, no connector); NY Fed SOMA holdings by maturity bucket (weekly, public); BoE APF maturity ladder; matched long-end curve points (JGB 20y/30y, UST 10s30s, gilt 10s30s) to test the link.

<a id="idea-031"></a>
### IDEA-031 · direction-of-travel-conditioning

`regime` · **status: unvalidated** · **10/15**
*source:* [2025/11 · rates_gs_vol-strategies_2025-11-13](private/2025/11/rates_gs_vol-strategies_2025-11-13.md) , [2026/04 · macro_gs_jpy-macro-trading_2026-04-07](private/2026/04/macro_gs_jpy-macro-trading_2026-04-07.md) **← independent arrival in 2+ reports**
*applies to:* Any carry or mean-reversion sleeve: equity and rates vol selling, credit spread carry, FX carry, commodity calendar carry, cross-sectional value overlays. For the vol half, any market with an options skew and a measurable positioning imbalance — the direction of the asymmetry flips with positioning and must be re-measured per market and regime.
<!-- edges -->
*related:* [IDEA-033](#idea-033) residual, then direction · [IDEA-011](#idea-011) the official-flow instance · [IDEA-045](#idea-045) the competing read of flat regimes · [IDEA-036](#idea-036) distance as the state variable · [IDEA-020](#idea-020) when the convexity is cheapest · [IDEA-044](#idea-044) confirmed or unconfirmed extreme
*literature:* [asness_value_momentum_2013](../papers/paper_notes_asness_value_momentum_2013.md) · [moskowitz_tsmom_2012](../papers/paper_notes_moskowitz_tsmom_2012.md)
*study:* [2026-06-24_volatility_workstation](../studies/2026-06-24_volatility_workstation/README.md)
*card:* tradable via `process` · evidence `novel` · family `process` · data `reachable` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **testable now** · blocked by: none · process card: the realised half runs on lake series; the skew half needs option surfaces we do not have

**Statement.** The same level is two different states depending on how you got there, so condition on the direction of travel rather than the level. Take a valuation or mean-reversion entry only when the variable is both stretched AND already moving back toward fair value — 'rich and falling' and 'rich and rising' are different states at identical levels, and only the first is paid. The same discipline applies to the vol estimate: realized volatility is directionally asymmetric (here 4.81bp/day in a rally regime vs 3.65 in a sell-off vs 2.75 unconditional) and frequently points opposite to option skew, so measure it conditionally and treat the cheap side that realizes faster as systematically under-priced gamma.

**Mechanism — who pays, why it persists.** In the adverse phase the constrained flow has not finished executing: hedgers under margin or mandate and dealers covering short gamma are still buying regardless of price, so supplying liquidity into it is standing in front of an unfinished order. Once the variable turns, that flow has exhausted and the liquidity provider collects both the premium and the reversion. The persistence is real because the counterparty's constraint is an obligation, not a view. The vol-asymmetry half rests on a weaker footing — positioning, not structure: when the consensus POSITION is already short, rallies are stop-out driven and fast while sell-offs grind along the crowd. Real payer (the crowded short covering), but no mandate holds it in place.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | Scored on the stronger half. Named constrained counterparty in the flow-exhaustion mechanism (forced hedgers, short-gamma dealers during the widening phase), and the value-plus-momentum interaction is documented across asset classes independently. The positioning half would be a 3 alone — a measured statistical asymmetry with no positioning data to support its cause. |
| Durability | **3/5** | The merge exposes a split: the flow-exhaustion half is plumbing-rooted (4-5), but the vol-asymmetry half lasts only as long as the positioning imbalance, which is unobservable without CFTC/CTA proxies, and a crowd that has already been squeezed leaves no trace in the price series. The blend cannot honestly clear 3. |
| Testability | **3/5** | Realized half fully testable: regime-conditioned realized vol on any daily series that resolves (USDJPY=X, SPY, DGS10, HYG), and a double-sort on level-richness x 20/60d change using VIXCLS minus 21d realized SPX vol or HYG-LQD carry. Skew half is not: no swaption vols, no FX risk reversals, no options surface anywhere on the platform. You can measure the asymmetry but not the mispricing it implies. |

**Evidence so far.** In-sample quintile sort (Exhibit 13): return-to-vol rising from ~0.2 in the cheapest quintile to ~1.9 in the richest-and-falling quintile — but buckets are double-sorted on a proprietary fair-value model, so the ~9x spread is a fitted, full-sample, model-dependent number with no count of independent episodes per bucket. Vol half: desk-computed with no disclosed sample period, no n, no dispersion, and the desk's own trade built on it fails its breakeven in two of the three states it measured. Crowding premise corroborated only anecdotally, from a separate CTA positioning note.

**To test later.** Proxy double-sort: VIXCLS + SPY realized vol, or HYG-LQD spread carry, or FX rate differentials, all with 20/60d change buckets and forward return-to-vol by bucket. Skew half (gap): swaption vol and skew by expiry/tenor, FX 25-delta risk reversals, or equity index skew. Positioning input to make the mechanism testable rather than assumed: CFTC COT (public, free, no connector).

<a id="idea-032"></a>
### IDEA-032 · base-rate-override-tell

`method` · **status: unvalidated** · **10/15**
*source:* [2026/01 · economics_gs_japan-outlook_2026-01-06](private/2026/01/economics_gs_japan-outlook_2026-01-06.md)
*applies to:* Capex-sensitive equities (industrials, capital goods, semis) across countries; extends to credit and housing cycles wherever a datable cycle-length distribution exists.
<!-- edges -->
*related:* [IDEA-041](#idea-041) count the nodes behind the override · [IDEA-043](#idea-043) the publisher who writes it · [IDEA-015](#idea-015) the runway an override explains away
*card:* tradable via `process` · evidence `novel` · family `process` · data `reachable` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **waiting on dataset** · blocked by: dataset: FRED PNFIC1 (free, not ingested); instrument: sector ETFs (XL*) are in the lake but not in the core pool (UP-5) · process card; hazard-rate study once PNFIC1 is in

**Statement.** When a forecast explicitly cites a base rate and then overrides it with qualitative differentiators — 'this cycle is different because X, Y, Z' — treat the override itself as a marker of elevated reversion risk rather than as evidence against it. Quantitative form: cycle age relative to the empirical distribution of historical cycle lengths gives a hazard rate; use that hazard as a conditioning variable on cyclical exposure, and treat the narrative case for extension as a contrarian input.

**Mechanism — who pays, why it persists.** Forecasters are constrained by house-view continuity and by the fact that clients are already positioned in the prevailing cycle. Calling a turn is asymmetrically costly — early is indistinguishable from wrong, and the entire client book is on the other side — so extension arguments are manufactured at precisely the point in the cycle where the base rate has turned against them. That is a named constrained party. The base rate itself persists because capital-stock adjustment and financing-cycle physics are indifferent to the narrative.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | The incentive mechanism for why extension narratives cluster at cycle-ends is coherent and names who produces them, but nobody is mandated to hold the losing side, and the hazard-rate claim (older cycles are riskier) is only weakly supported — some cycles genuinely are structurally longer. |
| Durability | **4/5** | Both legs move slowly: sell-side incentive structure and the physics of investment cycles. Erodes only if forecasting incentives change or a structural break genuinely lengthens investment cycles — which is exactly what the override claims, and that is the uncomfortable part. |
| Testability | **3/5** | Hazard-rate version testable with real private non-residential fixed investment (FRED PNFIC1 plus OECD equivalents, public, unregistered): date peaks/troughs, fit a duration model, test whether downturn hazard rises with cycle age, then overlay on cyclical equity via the XL* sector ETFs (which resolve). The narrative-override half needs a hand-labelled report corpus — no dataset exists. |

**Evidence so far.** Anecdotal, one instance: Japan's capex cycle placed in year 5 against a post-1990s average length of 4.5 years, then exactly three qualitative differentiators supplied (software rather than machinery, growing order backlogs, record-high free cash flow). The digest flags this as 'the textbook shape of an argument built to explain away mean reversion rather than test for it'. No hazard model was fit by anyone.

**To test later.** Real private non-residential fixed investment, quarterly, multi-country (FRED PNFIC1 plus OECD) for cycle dating and duration modelling; machinery-orders and capital-goods-shipment series for a higher-frequency version (Japan via e-Stat — gap); a labelled corpus of research notes for the narrative half (does not exist).

<a id="idea-033"></a>
### IDEA-033 · fair-value-residual-not-level-zscore

`method` · **status: unvalidated** · **10/15**
*source:* [2025/11 · rates_gs_vol-strategies_2025-11-13](private/2025/11/rates_gs_vol-strategies_2025-11-13.md)
*applies to:* Any market where an insurance-like premium is embedded in a price with identifiable fundamental drivers: equity vol vs macro dispersion, rates vol, credit spreads vs default fundamentals, FX carry vs rate differentials and terms of trade.
<!-- edges -->
*related:* [IDEA-024](#idea-024) where the residual stops meaning anything · [IDEA-031](#idea-031) rich AND falling · [IDEA-045](#idea-045) what the residual scales with
*literature:* [campbell_shiller_1988](../papers/paper_notes_campbell_shiller_1988.md)
*study:* [2026-06-24_volatility_workstation](../studies/2026-06-24_volatility_workstation/README.md)
*card:* tradable via `process` · evidence `novel` · family `process` · data `reachable` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **waiting on dataset** · blocked by: dataset: Philadelphia Fed SPF dispersion and NY Fed HLW r* (free, not ingested) · process card; the rates version needs MOVE/swaption data (no free source); the equity analogue waits on these two

**Statement.** For any premium-harvesting trade whose price level is itself driven by observable fundamentals, build the timing signal on the residual from a fundamentals fair-value model, not on a z-score of the level against its own history. Where fundamentals explain 70-85% of the level, a level z-score is predominantly a fundamentals reading with the premium buried inside its noise.

**Mechanism — who pays, why it persists.** No new counterparty — the payer is the same structural buyer of crash protection who funds the volatility risk premium. What changes is measurement: a level signal conflates 'implied vol is high because macro uncertainty is genuinely high' (no edge, the vol will realize) with 'implied vol is high relative to what fundamentals justify' (edge). It persists not because the inputs are secret — forecast dispersion and distance from neutral are public and slow-moving — but because the intuitive level signal is what practitioners reach for. Honest weakness: the residual borrows all its credibility from the specification, so a mis-specified model manufactures a spurious premium out of omitted fundamentals.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | Downgraded from the extractor's 4. The underlying premium has a named payer, but the residual construction does not create the edge — it isolates it, and nobody is forced to mis-price the residual. Scored as the specification technique it is, not as the premium it measures. |
| Durability | **4/5** | Demand for downside protection is mandate- and risk-limit-driven and changes slowly, and the specification insight (fair value is not constant) is permanent. Marked down because the specific fair-value drivers are regime-dependent — the neutral-rate anchor is itself an unstable estimate. |
| Testability | **3/5** | Rates version out of reach: no MOVE-equivalent anywhere in the platform, swaption grids proprietary. Equity analogue reachable — VIXCLS resolves and SPY/equities.parquet gives realized vol from 2005; SPF forecast dispersion and NY Fed HLW r* are free but unregistered. |

**Evidence so far.** In-sample and descriptive. Exhibits 6-7 show near-flat scatters for the raw IV/realized ratio and the 1y IV z-score against subsequent realized-vs-implied; Exhibit 12 shows a noisy but upward-sloping scatter for richness-vs-fair-value (subsequent 3m return-to-vol roughly -6 to +12). No ex-ante or out-of-sample split, and the fair-value model is proprietary and not reproducible.

**To test later.** Dependent: rates implied vol (MOVE or a swaption ATM grid) — absent. Regressors: SPF/Consensus dispersion for GDP, CPI and the policy rate; a neutral-rate estimate (HLW, public); forward curve from DGS1/DGS2/DGS10. Equity substitute testable now: VIXCLS + SPX realized vol + SPF dispersion + EPU.

<a id="idea-034"></a>
### IDEA-034 · positive-carry-hedges-survive-the-committee

`structure` · **status: unvalidated** · **10/15**
*source:* [2013 · factor_aqr_managed-futures_2013](2013/factor_aqr_managed-futures_2013.md)
*applies to:* Portfolio hedge construction generally: trend overlays vs long puts vs long vol vs gold vs long duration, in any book with an equity or credit core.
<!-- edges -->
*related:* [IDEA-009](#idea-009) the duration its payoff depends on · [IDEA-020](#idea-020) buy the tail inside the factor instead · [IDEA-003](#idea-003) score it on the tail, not Sharpe · [IDEA-027](#idea-027) whether the hedge survives the committee
*literature:* [hurst2013](../papers/paper_notes_hurst2013.md)
*card:* tradable via `process` · evidence `novel` · family `process` · data `reachable` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **waiting on dataset** · blocked by: dataset: CBOE PPUT/PUTW index history (free, not ingested) · process card; ES options are frozen at 2026-10-23 (DX5), so the index history is the cleaner put-cost source

**Statement.** Prefer crisis hedges whose expected carry is positive or zero over hedges that bleed, even at the cost of a weaker or slower payoff. A negative-carry hedge (option premium, or a fee-laden fund) must be timed, and timing failures are governance failures rather than market failures: the position gets cut after a few quiet quarters, precisely before it would have paid. A positive-expected-return hedge can be held permanently, so its realized hedge value is far closer to its theoretical hedge value.

**Mechanism — who pays, why it persists.** The constrained party is the allocator's own governance process — quarterly review cycles, drag attribution, career risk on visible bleed. That constraint is real, price-insensitive and does not arbitrage away, which is exactly the point: the market prices the hedge's payoff, not the holder's ability to keep holding it. The trade-off must be stated honestly — the positive-carry hedge is paid for in a different currency, reversal risk and duration-dependence (see [IDEA-009](#idea-009)) instead of premium outlay.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | Downgraded from the extractor's 4. The constrained party is your own investment committee — a self-inflicted constraint — and the cost differential it exploits (option buyers pay the VRP) is well known and priced. The source's own 'cheap' comparison is against CTA fees, not option premium; the carry framing is an extension, defensible but unevidenced here. |
| Durability | **4/5** | Governance and behavioural constraints change slowly, so the asymmetry between holdable and un-holdable hedges persists. Marked down because the underlying cost gap (VRP size, option liquidity, fee levels) varies materially across regimes and can compress. |
| Testability | **3/5** | Partially buildable: VIXCLS resolves and vix3m_daily.parquet is in the lake, giving a crude rolling put-cost proxy, with SPY/equities.parquet supporting the crisis-payoff side. The clean version needs CBOE PPUT/PUTW/CLL index history (public, unregistered) or an SPX chain. Realized 'hedge fatigue' — when allocators actually cut hedges — is not observable in any dataset we can reach. |

**Evidence so far.** None from the digest, which argues only that trend is cheap relative to CTA fees. The comparison against explicit option convexity is a proposed extension, not a reported result.

**To test later.** CBOE PPUT / PUTW / CLL index history as the explicit-convexity leg; the TSMOM sleeve returns as the implicit-convexity leg; VIXCLS and vix3m_daily for carry-cost context; cost per unit of crisis payoff computed over the drawdown catalogue from [IDEA-009](#idea-009).

<a id="idea-035"></a>
### IDEA-035 · retail-access-revealed-preference-test

`method` · **status: unvalidated** · **10/15**
*source:* [2026/07 · flows_gs_japan-savings-jgb-demand_2026-07-20](private/2026/07/flows_gs_japan-savings-jgb-demand_2026-07-20.md)
*applies to:* Government bonds and retail savings instruments under any retail-access policy — Japan NISA, UK ISA and retail gilts, Italy BTP Italia, US TreasuryDirect / I-bonds, India retail G-sec.
<!-- edges -->
*related:* [IDEA-006](#idea-006) the flow it falsifies · [IDEA-043](#idea-043) the house that published it
*card:* tradable via `process` · evidence `novel` · family `process` · data `reachable` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **waiting on dataset** · blocked by: dataset: TreasuryDirect I-bond sales or JSDA NISA statistics (free, not ingested) · process card; needs a new connector

**Statement.** A policy that widens retail access to an asset — a tax wrapper, a retail bond programme, app distribution — moves nothing if a near-substitute is already accessible and unbought; that is a revealed-preference falsification available before any post-policy flow data arrives. Household participation is set by a reservation yield, not by tax status, so causality runs yield to retail ownership, not ownership to yield: rising retail ownership is a symptom of cheapening, not a cause of richening.

**Mechanism — who pays, why it persists.** The tax wrapper shifts after-tax yield by a small fraction of the gap between the asset's yield and the household's reservation yield, so it cannot bind when the yield gap is the binding constraint. The falsification is clean and cheap: JGB funds were already eligible inside NISA's growth quota and evidently unbought, while households put 93% of growth-quota equity money into domestic equities — access was never the constraint. Honest weakness: no constrained counterparty is created by the policy; the edge is fading unconstrained narrative demand, so there is no forced payer, only a mis-sized story.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | The reservation-yield mechanism and the already-eligible-and-unbought test are strong as evidence, but the trade is fading a narrative whose counterparty is unconstrained discretionary money. Plausible story, no forced payer — a 3 even though the underlying claim is well supported. |
| Durability | **4/5** | The behavioural constraint is structural and slow-moving. What would break it is a policy that removes optionality rather than widening access — mandated default enrolment, auto-allocation, or a tax differential large enough to close the yield gap itself. |
| Testability | **3/5** | Reachable from public sources, none in the lake. JSDA NISA traded-value statistics and BoJ Flow of Funds need connectors; the Italy analogue needs Banca d'Italia / MEF retail BTP placements; a US test bed exists in TreasuryDirect I-bond sales against CPI and Treasury yields. Yield side partially covered — IRLTLT01JPM156N resolves but is monthly with a 45-day PIT lag. |

**Evidence so far.** In-sample descriptive plus one uncited cross-country anecdote. Exhibit 10 fully reconciles on independent re-derivation — growth quota 75% of JPY71tn, equities 59% of that, domestic 93% of those gives 41.2% vs a printed 41%, every cell tying to <=0.2pp, which is a real credibility mark on the one auditable table in the note. Sized properly the incremental demand is JPY2.13tn (~USD 13bn), 18% of the GPIF lever, 0.21ppt of free float, 0.21-0.83bp. The Italy result is cited as 'as we have shown' with no coefficient, sample or period.

**To test later.** JSDA NISA statistics (quarterly); BoJ Flow of Funds household financial assets; Banca d'Italia / MEF retail BTP placements and BTP yields; TreasuryDirect savings-bond sales; matched sovereign yield series per market.

<a id="idea-036"></a>
### IDEA-036 · threshold-proximity-dispersion

`signal` · **status: screened-fail** · **10/15**
*source:* [2026/06 · flows_gs_cta-bond-futures_2026-06-09](private/2026/06/flows_gs_cta-bond-futures_2026-06-09.md)
*applies to:* Panels of correlated futures: global bond futures, global equity index futures, the G10 FX complex, the energy strip.
<!-- edges -->
*related:* [IDEA-040](#idea-040) saturation is the other half · [IDEA-046](#idea-046) when the trigger resolves · [IDEA-022](#idea-022) the flow the trigger produces · [IDEA-031](#idea-031) distance as the state variable
*literature:* [moskowitz_tsmom_2012](../papers/paper_notes_moskowitz_tsmom_2012.md)
*platform:* [sector_rotation_v1 manifest](../../alpha_research/research/pool/sector_rotation_v1/manifest.yaml)
*card:* tradable via `etf` · evidence `novel` · family `flow_positioning` · data `in_lake` · role `alpha`
*sketch:* cross-sectional dispersion of distance-to-trend-trigger (vol units) across the Track A ETFs → crowding / synchronised-flow state
*screen:* 2026-11-05 · **PROVISIONAL** · [`cond_thresh_disp_gate_track_a_rp`](../../alpha_research/research/conditions/cond_thresh_disp_gate_track_a_rp/condition.yaml) · spec `2e0d50340751` · conditional FAIL as gate on `multi_asset_risk_parity` (cond_thresh_disp_gate_track_a_rp): Δsharpe -0.32% (t -0.04, BH p 1.000)

**Statement.** Across a panel of correlated markets, measure each one's distance to its trend trigger in volatility units and take the cross-sectional dispersion. Low dispersion — everything sitting near its threshold at once — means a common shock triggers synchronized same-direction flow and amplifies; high dispersion means the shock is absorbed by whichever market is closest and the panel diverges rather than moves together.
**Thesis.**
- *Economic rationale:* Dealer balance sheets are shared across correlated markets; when trend triggers line up across the panel, a common shock forces same-direction flow everywhere at once and the price impact per unit of flow rises.
- *What it earns:* **risk premium** — a premium for warehousing the risk of a synchronised trigger cascade through thin dealer books — earned by those who supply liquidity into it, and avoided by stepping back when triggers align.
- *When it fails:*
  - calm markets with abundant dealer capacity absorb aligned triggers · proxy `low_vol`
  - a shock big enough to move every market whatever its distance to trigger · proxy `vol_spike`
  - trend-follower assets are too small to move prices · not measurable: no trend-follower AUM series in the lake

**Refinement added 2026-08-11 (re-read of the source note) — the measurement splits in two, and only the first half was originally captured.** Distance-to-trigger carries two separable pieces of information and they answer different questions:
- **Proximity → synchronization.** How *near* the panel sits to its triggers, measured by cross-sectional dispersion of the normalized distance. This is the original statement: low dispersion means one shock fires everything at once.
- **Distance → conditional magnitude.** How *far below* a given market sits, taken as a level rather than a dispersion. This proxies accumulated latent position: a market far from its trigger contributes nothing on the modal path but the most in the tail, because the traverse to the trigger is exactly the position that must be unwound when it arrives.

The source note evidences the second half without stating it: in its 1-month grid the US complex is inert in the base case (net +\$4.7m) yet supplies the single largest Up-scenario contributor (US +29.6m, above every European contract, with TY +11.5m behind). **The practical consequence is that the modal path and the tail rank the same panel in opposite order** — so a screen ranking on proximity alone will systematically flag the wrong markets when the question is "where is the tail risk", and vice versa. Build both statistics; they are the same measurement read two ways and cost nothing extra.

**Mechanism — who pays, why it persists.** Dealer inventory capacity is finite and shared across correlated markets on one balance sheet. When triggers align, the same direction is demanded simultaneously across the panel, so price impact per unit of flow rises. When distances are dispersed — Europe at its threshold, US and JGB far below theirs — the near market absorbs the shock and the far ones are pushed further offside, producing divergence instead of amplification. Persists because intermediary capacity is regulated by capital and leverage rules and moves on a slow structural clock.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | Mechanically coherent, but the dealer-capacity link is asserted, not observed — no named payer and no visible inventory data to confirm the channel. Good story, unidentified counterparty. |
| Durability | **3/5** | Intermediation capacity is durable, but the threshold conventions defining 'distance' are guesses, and the relationship is regime-conditional on how concentrated trend AUM is in the panel at the time. |
| Testability | **4/5** | Pure price mathematics — rolling N-day high/low or MA distance normalized by ATR, then cross-sectional dispersion, tested against subsequent realized vol and release-day gaps. Verified runnable today on registered panels: SPY/QQQ/IWM/DIA, all eleven XL* sector ETFs (XLB and XLI confirmed resolving via the US_ETFS expansion), and the seven G10 crosses. The specific bond-futures panel is blocked — ZN raises ValueError and no European contracts exist. |

**Evidence so far.** In-sample and anecdotal only — one week's regional split described qualitatively. No numbers on distance-to-threshold are disclosed anywhere in the note; Figure 7 is referenced but its construction is never stated. The 2026-08-11 re-read adds *indirect* support for the distance→magnitude half — the scenario grid's US +29.6m vs inert-base-case pattern is what the mechanism predicts — but this is the note's model output, not an observation, so it corroborates the logic without evidencing the effect. **Scores unchanged: a mechanism sharpened is not a mechanism evidenced.**

**To test later.** Daily settles for the futures panel; rolling 20/50/100-day high/low and moving averages; ATR or 20d realized vol for normalization; **two state variables, not one** — (a) cross-sectional std-dev of normalized distance (proximity/synchronization), (b) per-market signed normalized distance level (latent-magnitude); outcomes = forward realized vol and absolute daily range for (a), forward conditional move size given a trigger crossing for (b). Re-verified 2026-08-11 that `DGS2`/`DGS10`/`DGS30` resolve daily through `get_data` (145 obs YTD) alongside the previously confirmed SPY/QQQ/IWM/DIA, `XL*` and G10 panels — so a rates-proxy version is buildable on cash yields even though the futures panel is not.

<a id="idea-037"></a>
### IDEA-037 · tsmom-12m-sign-vol-scaled-cross-asset

`signal` · **status: screened-fail** · **10/15**
*source:* [2013 · factor_aqr_managed-futures_2013](2013/factor_aqr_managed-futures_2013.md)
*applies to:* Any liquid market with a continuous price history; applied to 67 equity index / bond / FX / commodity markets, and transfers to single names, crypto and rates without modification.
<!-- edges -->
*related:* [IDEA-013](#idea-013) the fee audit built on it · [IDEA-009](#idea-009) its hedge value is duration-bounded · [IDEA-010](#idea-010) its sample ends at publication · [IDEA-018](#idea-018) its breadth is self-correlated · [IDEA-048](#idea-048) the vol estimate it scales by · [IDEA-071](#idea-071) daily single-ETF timing with an ML trend model and an ML vol-sizing model on the 104 core ETFs
*literature:* [moskowitz_tsmom_2012](../papers/paper_notes_moskowitz_tsmom_2012.md) · [hurst2013](../papers/paper_notes_hurst2013.md) · [geczy2017](../papers/paper_notes_geczy2017.md) · [asness_momentum_fact_fiction_2014](../papers/paper_notes_asness_momentum_fact_fiction_2014.md) · [daniel_moskowitz_crashes_2016](../papers/paper_notes_daniel_moskowitz_crashes_2016.md)
*study:* [2026-03-27_global_macro_trading_gliner](../books/2026-03-27_global_macro_trading_gliner/gmt_book_briefing.md) · [2026-03-29_expected_returns_ilmanen](../books/2026-03-29_expected_returns_ilmanen/er_book_briefing.md)
*platform:* [equity_momentum proposal](../../alpha_research/research/strategies/equity_momentum_2026-03-13_blocked/proposal.md) · [vol_scaled_momentum proposal](../../alpha_research/research/strategies/vol_scaled_momentum_2026-03-13_rejected/proposal.md)
*card:* tradable via `etf` · evidence `novel` · family `ts_momentum` · data `in_lake` · role `conditioner`
*role:* 2026-10-24 · the 12-month trend sign as an overlay on a risk-parity core passed its pre-registered criteria, and its crisis-month benefit survived risk-matching (−0.17% vs −0.75% for a vol-matched core in the worst 10% of 60/40 months; 25 months, ~3 episodes) — crisis insurance, parked as an input for the Phase 5 allocator; see `alpha_research/research/strategies/track_a_trend_overlay_2026-10-24/results.md` (PR #55)
*sketch:* sign of each ETF's trailing 12-month excess return, sized to constant ex-ante vol
*screen:* 2026-10-24 · **FAIL** · [`tsmom_12_1_track_a`](../../alpha_research/research/signals/tsmom_12_1_track_a/signal.yaml) · spec `f2314dd5bfc8` · IC 0.037 (NW t 1.55, BH p 0.060 — passes FDR alone) but loses to equal-weight and inverse-vol; rank IC −0.007, joint spanning α 0.3%/yr (t 0.55): the edge is drift, not timing
*screen:* 2026-10-24 · **FAIL** · [`ewmac_multi_track_a`](../../alpha_research/research/signals/ewmac_multi_track_a/signal.yaml) · spec `95a8b25d070c` · IC 0.053 (NW t 2.14, BH p 0.033); loses to equal_weight, inverse_vol
*screen:* 2026-10-24 · **FAIL** · [`breakout_multi_track_a`](../../alpha_research/research/signals/breakout_multi_track_a/signal.yaml) · spec `8ac04a8d79cb` · IC 0.060 (NW t 2.52, BH p 0.018); loses to equal_weight, inverse_vol

**Statement.** Take the sign of each market's trailing 12-month excess return as a directional signal, size every position to a constant ex-ante volatility target, rebalance monthly, and aggregate across equity index, bond, FX and commodity markets. Refinements to the signal add little; breadth and risk-equalized sizing do the work.
**Thesis.**
- *Economic rationale:* Investors under-react to slow news and then herd late, and hedgers who trade on mandate rather than price let moves persist; a twelve-month sign rule sized to constant risk follows those persistent moves across many markets.
- *What it earns:* **risk premium** — trend is short reversals: it pays an insurance-like premium in whipsaw markets and is paid in persistent moves, which gives its convex, crisis-friendly payoff.
- *When it fails:*
  - a sharp rebound after a bear market (a momentum crash) · proxy `bear_rebound`
  - a crash shorter than the lookback · proxy `vol_spike`
  - choppy, trendless markets · not measurable: no trend-strength proxy that does not reuse the signal itself

**Mechanism — who pays, why it persists.** The source does NOT name a payer — its entire defence is sample breadth plus crisis behaviour, so on its own terms this is a well-travelled pattern rather than an identified transfer of money. Candidate payers imported from the surrounding literature are real but unverified here: commodity producers and FX-intervening central banks transacting on mandate rather than price, and investors who under-react to slow news then herd late. The honest compensated-risk story is that trend is short reversals — it pays an insurance-like premium in whipsaw markets and is compensated in persistent ones, which is why the payoff is convex rather than smooth.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | Plausible story, no payer identified in the source itself. Breadth and crisis timing are offered in place of a mechanism — 135 years rules out narrow data mining but does not establish who loses the money. |
| Durability | **3/5** | Structural in principle across many policy regimes, but the sample ends in 2012 and the following decade of weaker trend returns is uncovered. The rule is public, cheap and heavily traded, and the note's own transaction-cost and capacity assumptions are flagged as the vulnerable point. Cannot honestly clear 3 until post-2013 is checked. |
| Testability | **4/5** | Better than the source digest implies. Verified: SPY, QQQ, TLT, IEF, SHY, GLD, USO and all seven G10 crosses resolve through get_data with yfinance fallback for full history, so a four-sleeve proxy is buildable today. DBC, UUP, EFA, EEM, TIP do not resolve (registry lines). fx/commodities/rates_yf bundles start 2024-02 — confirmed — so history must come from the fallback. The 67-market / 135-year claim itself is a 1-2 (needs GFD or Bloomberg continuous futures). |

**Evidence so far.** In-sample only. Sharpe ~0.7 (1880-2012) and ~0.9 (post-1985) net of estimated costs, plus three crisis episodes selected after the fact, and R^2 > 0.9 regressing a CTA index on the synthetic rule. Everything predates the 2013 publication; the digest explicitly flags that the one genuinely out-of-sample decade is missing.

**To test later.** Continuous front-month futures excess returns for ~40-70 markets across four asset classes (Norgate/CSI/Bloomberg) for the real test; as a proxy, monthly total returns for SPY, EFA, EEM, TLT, IEF, GLD, DBC, USO, UUP and the six major USD crosses back to at least 1990, plus DFF (resolves) to convert to excess returns.

<a id="idea-038"></a>
### IDEA-038 · ois-strip-level-vs-pace

`method` · **status: unvalidated** · **10/15**
*source:* [2026/04 · macro_gs_jpy-macro-trading_2026-04-07](private/2026/04/macro_gs_jpy-macro-trading_2026-04-07.md)
*applies to:* Any policy rate with a liquid meeting-dated OIS or futures strip — Fed (fed funds futures / SOFR), ECB (ESTR), BoE (SONIA), BoJ (TONA/JSCC), plus EM CBs with liquid meeting swaps.
<!-- edges -->
*related:* [IDEA-026](#idea-026) level vs rate, same discipline · [IDEA-029](#idea-029) the reaction function it prices · [IDEA-050](#idea-050) the trade built on the strip's direction
*card:* tradable via `process` · evidence `novel` · family `process` · data `reachable` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **testable now** · blocked by: none · process card: the USD version runs on ZQ (frozen CME chain, DX5) plus DFF; the JPY version is not testable (no TONA or BoJ OIS)

**Statement.** Invert a meeting-dated OIS strip into cumulative and marginal hike probabilities — P_i = (OIS_i - r_0)/step, marginal = jump/step — to separate whether your disagreement with the market is about the terminal LEVEL or about the PACE. The distinction determines the correct expression: a pure level disagreement is a far-forward or terminal-sector trade, a pace disagreement is a calendar/meeting-dated steepener, and mis-diagnosing it means being right on the view and losing on the structure.

**Mechanism — who pays, why it persists.** There is no counterparty and no edge of its own — an arithmetic identity, scored honestly as such. Its value is diagnostic: it exposes when a note frames a disagreement as being about both level and tempo when the strip shows the market already agrees on tempo. Here the inversion shows the market pricing a smeared ~30% per meeting after April — the same cadence the desks assume — leaving the terminal rate as the only real disagreement. What persists is the tendency of published macro views to be vague about which dimension they are betting on.

| | | |
|---|:--:|---|
| Economic rationale | **2/5** | Downgraded from the extractor's 3. Exactly reproducible arithmetic — the digest re-derived the desk's entire printed probability table to within 1.2pp — but a decomposition, not an edge. No constrained counterparty, no compensated risk; it prevents a construction error and nothing more. |
| Durability | **5/5** | Arithmetic. Holds anywhere a meeting-dated strip exists. The only failure mode is a non-standard hike increment or an inter-meeting move, both handled by changing the step size. |
| Testability | **3/5** | No BoJ meeting-dated OIS, no TONA, no BoJ policy rate anywhere — the JPY version is a hard gap. The Fed version is fully reachable for free: CME 30-day fed funds futures settlements plus DFF (resolves) and EFFR. Verifiable end-to-end in USD today. |

**Evidence so far.** None as an edge — the only evidence is a successful arithmetic reconstruction (every row of the desk's printed table reproduced to within 1.2pp with r_0 = 72.7bp), which validates the formula, not the trade. Explicitly in-sample and non-predictive.

**To test later.** JSCC BoJ meeting-dated OIS fixings (gap, likely paid). Reachable USD version: CME 30-day fed funds futures daily settlements, the FOMC calendar, FRED EFFR/DFF. ECB/BoE: ESTR and SONIA meeting-dated OIS via vendor (partial gap).

<a id="idea-039"></a>
### IDEA-039 · backstop-censors-the-tail

`method` · **status: unvalidated** · **9/15**
*source:* [2026/05 · rates_gs_fed-balance-sheet_2026-05-21](private/2026/05/rates_gs_fed-balance-sheet_2026-05-21.md)
*applies to:* Any market with an official or quasi-official backstop: repo/funding after a standing-facility redesign, peripheral euro sovereign spreads after OMT/TPI, bank funding under deposit insurance, cleared-derivative tails after a default-fund top-up, equity vol under a perceived central-bank put.
<!-- edges -->
*related:* [IDEA-012](#idea-012) the buffer it silently inflates · [IDEA-014](#idea-014) the crossing it may be masking
*literature:* [bernanke2020](../papers/paper_notes_bernanke2020.md) · [ivashina2015](../papers/paper_notes_ivashina2015.md)
*card:* tradable via `process` · evidence `novel` · family `process` · data `gap` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **not testable** · blocked by: none: the discriminating experiment (an unbackstopped quarter-end) will not happen · non-identified; only a bound is possible

**Statement.** Any estimate of system resilience — or of a tail hedge's payoff — computed from data after a backstop facility was widened is measuring the backstop, not the system. The private-demand story and the facility-subsidy story generate identical observables, so 'how much room is there' silently becomes 'how far can we lean on a facility never tested at scale.' Date every facility change, split the sample there, and if the discriminating event will never be run, report the parameter as unidentified rather than as an estimate. Trading corollary: after a backstop is strengthened, the historical tail both overstates the payoff and invalidates the base rate used to price it.

**Mechanism — who pays, why it persists.** The backstop provider truncates the right tail of the price distribution at the facility rate, so what you observe is a censored distribution, not the underlying demand curve — and the censoring counterparty is mandated and price-insensitive, which is exactly why the truncation is reliable and exactly why it tells you nothing about private behaviour. It persists as an error because the censoring is invisible in the series (both hypotheses fit), and because every institution with an interest in claiming capacity has an incentive to book a quiet tail as resilience rather than as subsidy.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | Downgraded from the extractor's 4. Censoring by a mandated price-insensitive provider is a real specific mechanism naming who is on the other side of the tail — but as stated it is an inference rule that improves estimates rather than an edge someone pays you to bear. It earns its keep by stopping you selling cheap convexity, not by generating carry. |
| Durability | **4/5** | Backstops proliferate and are almost never withdrawn, and every new facility recreates the censoring problem in a new market. Held below 5 because a genuine regime change — a formalized, stigma-free standing facility — would alter the censoring pattern rather than merely relocate it. |
| Testability | **2/5** | Fundamentally non-identified: the discriminating experiment (a quarter-end with the facility deliberately not backstopping) will not be run. You can bound it — NY Fed standing repo operation volumes and discount-window usage are public but stigma-distorted, low-frequency and lagged — and pre/post split around a dated design change, but the confound cannot be cleanly resolved. Recording the honest 2. |

**Evidence so far.** Anecdotal and non-identified by construction, one episode. The 99th-percentile repo tail vs IORB collapsed from a 2025Q4 max of +38bp to a July-2026 mean of -0.9bp across the mid-Dec-2025 removal of the facility's aggregate operation limit and the dropping of the 'backstop' label, while the reserve share fell to 11.625% — BELOW the 11.65% at which repo broke on 29-Oct-2025. Both the reserve-demand story and the facility-subsidy story predict exactly that. The report concedes the confound in one sentence and never returns to it.

**To test later.** NY Fed standing repo facility operation results (daily volumes, dated); Fed discount-window usage (quarterly, ~2-year lag); FRED TGCRRATE, TGCR99THPERCENTILE, SOFR99, IORB; a dated event log of facility design changes to define the sample split.

<a id="idea-040"></a>
### IDEA-040 · positioning-saturation-one-sided-flow

`regime` · **status: screened-fail** · **9/15**
*source:* [2026/06 · flows_gs_cta-bond-futures_2026-06-09](private/2026/06/flows_gs_cta-bond-futures_2026-06-09.md)
*applies to:* Bond futures in the source; generalizes to any market with a measurable positioning proxy — equity index futures, FX, energy. The state variable is 'position relative to own capacity bound', not the position sign.
<!-- edges -->
*related:* [IDEA-036](#idea-036) proximity is the other half · [IDEA-022](#idea-022) the flow function it bounds · [IDEA-046](#idea-046) the date it resolves on · [IDEA-053](#idea-053) the carry side of the same commodity markets
*card:* tradable via `etf` · evidence `novel` · family `flow_positioning` · data `reachable` · role `alpha`
*sketch:* replicated trend-follower position at the extreme of its trailing range → one-sided forward flow, trim with it
*screen:* 2026-11-05 · **FAIL** · [`trend_saturation_track_a_idea040`](../../alpha_research/research/signals/trend_saturation_track_a_idea040/signal.yaml) · spec `7287dfd45279` · IC -0.044 (NW t -1.63, BH p 1.0); loses to equal_weight, inverse_vol, momentum_12_1; half-life below the rebalance period · run at the CLI default clock 2025-05-06, not the DX2 cutoff 2025-03-25 (protocol deviation, logged; not re-run)

**Statement.** When a rule-based cohort's replicated position sits at the extreme of its own trailing range, the forward flow distribution becomes one-sided — it can buy on a rally and also buy on a selloff, because it has no room to add. The disappearance of that asymmetry, the down-scenario flow flipping from positive to negative, is the signal that the crowded state has normalized, and it is more informative than the position level itself.
**Thesis.**
- *Economic rationale:* A rule-based cohort at its risk-budget bound cannot add, so its forward flow becomes one-sided; when that asymmetry disappears, the crowded state has normalised.
- *What it earns:* **risk premium** — a liquidity-provision premium against mandate-truncated flow: trimming with the cohort's one-sided flow and supplying liquidity into its squeezes.
- *When it fails:*
  - a volatility shock de-levers the whole cohort at once · proxy `vol_spike`
  - a persistent trend keeps the cohort saturated for months · not measurable: no trend-persistence proxy independent of the signal
  - the replicated position drifts from what trend followers actually hold · not measurable: no trend-follower holdings in the lake

**Mechanism — who pays, why it persists.** The constrained party is a fund at its risk-budget bound: a vol target plus a maximum gross/net risk allocation means it literally cannot get shorter regardless of conviction, so the left tail of its flow distribution is truncated by mandate, not by view. The other side is whoever supplies covering liquidity into a squeeze. It persists because the bound is a governance artifact changing on a committee cycle, not a price signal that can be arbitraged.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | Downgraded from the extractor's 4. Capacity truncation is a real nameable constraint, but the bound is never observed — it is inferred from a trailing 1-year range, a statistical artifact that drifts with realized vol rather than a disclosed mandate limit. That gap between the claimed constraint and the measured one keeps it out of the 4s. |
| Durability | **3/5** | Holds within a regime of stable trend AUM and stable vol targets. The reference range itself moves: a vol spike mechanically shrinks position sizes and makes an old extreme look extreme when it no longer is. |
| Testability | **3/5** | Needs a positioning proxy. CFTC Commitments of Traders managed-money net positions for 2Y/5Y/10Y/30Y UST futures are free and weekly via the public CFTC API — verified that no CFTC connector exists anywhere in this repo, so it is a known public source, not a local one — and it is a noisy stand-in (managed money is broader than CTAs, Tuesday-dated with a Friday release lag). A self-built trend proxy on ETF sleeves is the cleaner test. |

**Evidence so far.** Anecdotal and single-observation: one week where the down-scenario flow flipped from +\$3.3m to -\$1.1m (1w) and +\$7.6m to -\$4.5m (1m). The note makes no claim that this transition has predictive value — that inference is the digest reader's, not the desk's.

**To test later.** CFTC CoT Financial Futures managed-money net positions for CBOT UST contracts; own breakout+vol-target position proxy; trailing 1-year percentile of that proxy per market; forward 1w/1m returns as the outcome variable.

<a id="idea-041"></a>
### IDEA-041 · count-independent-estimates-not-outputs

`risk` · **status: unvalidated** · **9/15**
*source:* [2026/01 · economics_gs_japan-outlook_2026-01-06](private/2026/01/economics_gs_japan-outlook_2026-01-06.md) , [2026/06 · flows_gs_cta-bond-futures_2026-06-09](private/2026/06/flows_gs_cta-bond-futures_2026-06-09.md) **← independent arrival in 2+ reports**
*applies to:* Not market-specific. Applies to every external research digest, every vendor signal, every multi-scenario table, and most acutely to rates + FX + cyclical-equity packages sold as one theme.
<!-- edges -->
*related:* [IDEA-018](#idea-018) contrast: this one is prose-level only · [IDEA-028](#idea-028) not merged: dependency vs arithmetic · [IDEA-032](#idea-032) the override it audits · [IDEA-043](#idea-043) same publisher-quality family
*study:* [2026-06-17_advances_financial_ml](../books/2026-06-17_advances_financial_ml/study_hypotheses.md)
*platform:* [cross_validation.py](../../alpha_research/backtests/stats/cross_validation.py)
*card:* tradable via `process` · evidence `novel` · family `process` · data `gap` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **not testable** · blocked by: dataset: a labelled archive of dated desk calls (does not exist) · the report library is far too small; SPF microdata is only a proxy

**Statement.** Count the number of independent models behind a claim, not the number of numbers in front of it, and size positions to independent estimated nodes rather than to conclusions. Six scenario figures from one undisclosed model corroborate each other by construction and constitute one piece of evidence; several apparently separate conclusions descending from a single fitted regression have perfectly correlated forecast errors, so the trades expressing them are one trade and any scenario analysis built on them overstates diversification.

**Mechanism — who pays, why it persists.** No counterparty and no economic edge — a discipline against over-counting evidence, stated plainly rather than dressed as an anomaly. It survives because the incentive structure is stable: desk notes are rewarded for looking precise and multi-pillar, a single model emitting many numbers is the cheapest way to look precise, and the dependency graph is never published alongside the conclusions. The failure mode it prevents is real — treating internally consistent output as external validation, and being unable to distinguish genuine week-over-week change from silent model recalibration.

| | | |
|---|:--:|---|
| Economic rationale | **2/5** | Deliberately low, and independent arrival from two digests does not change it. This is bias avoidance, not an edge with a payer. Its value is defensive: it stops you sizing on evidence you do not have. Contrast [IDEA-018](#idea-018), which turns the same intuition into a specific statistical adjustment with a code path. |
| Durability | **5/5** | Permanent — a property of how desk research is constructed and incentivized, not of any market regime. As true in 2036 as in 2026. |
| Testability | **2/5** | Barely testable as a market claim. The only real test needs a labelled archive of dated desk calls scored on outcome, split by whether corroborating figures came from independent models — requiring the archive first. knowledge/reports/ is the natural seed (10 digests, verified) but nowhere near large enough. A reachable proxy: Philadelphia Fed SPF individual-forecaster microdata (free) to measure within-forecaster vs across-forecaster cross-variable error correlation, which quantifies how little diversification a single house view provides — adjacent to, not identical with, the claim. |

**Evidence so far.** Anecdotal from the digests' own critiques. Japan note: one corporate wage-response regression (R^2 = 0.88, coefficients significant at 99%) is asked to carry the 2026 shunto settlement forecast, the consumption recovery, the sub-2% core CPI path AND the entire BOJ 1.5%-by-July-2027 rate path — on a single out-of-sample forecast with no confidence interval. CTA note: six scenario numbers that 'corroborate each other by construction rather than serving as independent confirmations'. No test in either.

**To test later.** A structured archive of external research claims with issue date, explicit falsifiable claim, horizon, number of independent models cited, and realized outcome — built forward from the existing reports library. Philadelphia Fed SPF and ECB SPF individual responses (free) for the proxy. Published forecast dependency structures exist in no dataset — permanent gap.

<a id="idea-042"></a>
### IDEA-042 · free-float-denominator-and-market-specific-beta

`method` · **status: unvalidated** · **8/15**
*source:* [2026/07 · flows_gs_japan-savings-jgb-demand_2026-07-20](private/2026/07/flows_gs_japan-savings-jgb-demand_2026-07-20.md)
*applies to:* Government bond swap spreads, asset swaps and cash-futures bases in any QE-affected market — JGB, UST, Bund, Gilt — and any market where an official holder owns a large disclosed non-trading stock.
<!-- edges -->
*related:* [IDEA-005](#idea-005) tension: shrinks its 3-6bp to ~1.2bp · [IDEA-030](#idea-030) WAM drift reads the same float · [IDEA-016](#idea-016) reserves as the same denominator · [IDEA-007](#idea-007) beta into the global duration pool · [IDEA-026](#idea-026) flow converted to a rate · [IDEA-028](#idea-028) the denominator version
*literature:* [bernanke2020](../papers/paper_notes_bernanke2020.md) · [du_tepper_verdelhan2018](../papers/paper_notes_du_tepper_verdelhan2018.md)
*study:* [2026-03-26_fixed_income_relative_value_analysis_2e](../books/2026-03-26_fixed_income_relative_value_analysis_2e/firv_book_briefing.md)
*card:* tradable via `process` · evidence `novel` · family `process` · data `gap` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **not testable** · blocked by: dataset: a free swap-rate curve (none) and JGB holdings data · the swap-spread leg has no free source

**Statement.** Size official-sector flow as a change in free float — outstanding minus price-insensitive holders, above all the central bank — never in absolute terms or as a share of gross outstanding; and estimate the ppt-to-basis-point coefficient in the target market and regime rather than transplanting it, because post-2008 the basis is set by intermediary balance-sheet capacity at least as much as by supply. Corollary: when a headline result is the product of two independently estimated inputs, verify each separately, because errors in opposite directions are invisible in the product.

**Mechanism — who pays, why it persists.** Price-insensitive holders — central-bank QE stock, mandated pensions, liability-matching lifers — remove the elastic part of supply; residual private holders face a downward-sloping demand curve and must be paid inventory risk to absorb flow, so the same absolute quantity moves price more the smaller the free float. The constrained parties are named (BoJ holding ~50% of JGBs, GPIF ~5%, lifers at the ultra-long). Persists because the denominator requires netting officially-disclosed-with-lag holdings and almost nobody rebuilds it. The coefficient caveat has its own mechanism: post-2008 basis deviations are set by dealer balance sheets and G-SIB surcharges, so a free-float-only model omits the dominant variable.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | Downgraded from the extractor's 4. The inelastic-residual-demand mechanism is well founded and the price-insensitive holders individually nameable, but this is a denominator and modelling discipline — it improves the sizing of other people's claims rather than generating a position of its own. |
| Durability | **3/5** | The denominator logic is structural, but the mapping coefficient is not: beta is set by intermediary balance-sheet capacity, which is regulation- and cycle-dependent, so a beta estimated in one regime cannot be carried into another — and it is the parameter that carries the number. |
| Testability | **2/5** | US leg only, and incompletely. WSHOMCB and TREAST are in fed_liquidity.parquet but raise ValueError; Treasury Fiscal Data and GFDEBTN are public and unregistered; and the swap-rate leg needed to form a swap spread has no clean public feed. JGB side entirely missing: no MoF outstanding-debt series, no BoJ holdings, no JPY swap curve — the claim that GPIF is '~5% of the market' implies a JPY2,060tn market that cannot be checked here at all. |

**Evidence so far.** Arithmetic only, no estimation evidence. Re-deriving the free-float step from the note's own statistics: GPIF JGB holdings ~USD 643bn at '~5% of the market' implies USD 12.9tn, less a ~50% BoJ holding gives free float ~USD 6.4tn, so USD 75bn is 1.17ppt, worth 1.2bp at the stated beta = 1 versus the printed 3-6bp, requiring beta_eff = 2.6-5.1. The beta is invoked twice with no sample period, estimation window, functional form, standard error or citation, and is transplanted from UST/Bund/Gilt against the note's own written concession that JGB supply sensitivity is historically lower.

**To test later.** Outstanding marketable government debt by market (MoF Japan — gap; US Treasury Fiscal Data / FRED GFDEBTN); central-bank holdings (WSHOMCB / TREAST for SOMA, BoJ balance-sheet statistics — gap, ECB PSPP/PEPP public); a swap curve per market for asset swaps (JPY entirely absent); a dealer-capacity proxy such as NY Fed FR2004 primary-dealer positions or cross-currency basis.

<a id="idea-043"></a>
### IDEA-043 · publisher-credibility-ledger

`method` · **status: unvalidated** · **8/15**
*source:* [2026/05 · rates_gs_fed-balance-sheet_2026-05-21](private/2026/05/rates_gs_fed-balance-sheet_2026-05-21.md) , [2026/07 · flows_gs_japan-savings-jgb-demand_2026-07-20](private/2026/07/flows_gs_japan-savings-jgb-demand_2026-07-20.md) **← independent arrival in 2+ reports**
*applies to:* Sell-side, broker and consulting research inputs across all asset classes; any publisher maintaining both a narrative product and a tracked idea list.
<!-- edges -->
*related:* [IDEA-010](#idea-010) publication-date discipline, per-house · [IDEA-032](#idea-032) the override as a tell · [IDEA-041](#idea-041) count the models behind the call · [IDEA-002](#idea-002) score the packaging apart from the call · [IDEA-035](#idea-035) the house that published it
*card:* tradable via `process` · evidence `novel` · family `process` · data `reachable` · role `method`
*sketch:* — method: changes how we research or size, not a trade on its own
*triage:* 2026-11-11 (DX28 re-triage) · **not testable** · blocked by: dataset: about 30 scorable dated calls; the library has 3 to 5 · waits on the archive growing, a logging habit rather than a dataset

**Statement.** Score the publisher, not the prose. Archive every dated forecast alongside a falsifiable pace number and the same publisher's contemporaneous trade book, then score realized-vs-forecast pace and carry the resulting bias forward as an explicit prior. Two tells: a published institutional central path is the SLOW end of the distribution rather than its centre (direction repeatedly right, pace repeatedly understated in the same direction), and a directional conclusion argued at length but absent from the same house's idea list is prose, not a position. Discount any printed reward:risk whose stop has been revised into profit.

**Mechanism — who pays, why it persists.** Research output and recommended risk are produced under different incentives. Writing a directional conclusion is free and generates client engagement; printing it with an entry, target and stop creates a tracked, attributable record — so the book is the revealed preference. Separately, a path that overshoots and reverses is more career-damaging than one that undershoots, and forecasts are further shrunk toward consensus by herding, so pace is systematically understated. Both constraints sit in the information-production market, not the asset market: nobody pays you for holding the debiased view unless the market itself prices off the published path.

| | | |
|---|:--:|---|
| Economic rationale | **2/5** | Two independent arrivals of an input-quality filter with a coherent incentive story, but no compensated risk and no market counterparty at all. It improves what enters the funnel; it earns nothing on its own. |
| Durability | **3/5** | The general anchoring/smoothing bias is one of the more replicated findings in forecast evaluation. The desk-and-genre-specific version scored here is far weaker: personnel change (the lead author differs across this library's own comparisons), house style changes, and n = 3-5 cannot distinguish a bias from a run. |
| Testability | **3/5** | Verified: knowledge/reports/ exists and holds 10 digests (2 factor classics, 8 GS notes, 2012-2026) plus an INDEX.md — the archive seed is real but roughly 3-5 entries are scorable today against a ~30-entry minimum. No proprietary data required; the constraint is sample size and disciplined logging, a fixable process gap. |

**Evidence so far.** Anecdotal, n = 3 on pace and n = 1 publisher on the book tell. Pace: JGB 10y forecast 'flat ~2.0%' against a 2.670% June-2026 print; USD/JPY to 152 against a 163.86 peak; Fed total assets running +\$10.67bn/mo against a \$5bn/mo forecast (2.1x) — direction correct each time, pace wrong in the same direction each time. Book: five pages concluding 20s/30s should richen, then a 13-idea book with zero Japan trades, while the same house ran a CAD 2s10s steepener at a printed 3.86:1. Book quality checks: 12 of 13 carry entry/target/stop, median reward:risk 1.50 but mean 2.16 (skewed by a 5.0:1 EM basket), three carry a revised stop sitting in profit, and of 11 markable, 7 are in profit but median progress to target is only 17%.

**To test later.** A forecast ledger keyed by (publication date, desk, market, horizon, pace/level claim, falsification threshold), joined to the publisher's contemporaneous trade-idea list with entry/target/stop and stop revisions, and to realized FRED/price series for the same identifiers. Partially self-generated by knowledge/reports/; needs ~30+ scorable entries before any inference.

<a id="idea-044"></a>
### IDEA-044 · sentiment-extreme-needs-driver-check

`regime` · **status: unvalidated** · **8/15**
*source:* [2026/07 · crossasset_gs_goal-kickstart_2026-07-27](private/2026/07/crossasset_gs_goal-kickstart_2026-07-27.md)
*applies to:* Any market with a cross-asset risk-appetite composite — equity index timing, credit beta sizing, cross-asset risk budgeting; maps directly onto the entry filter for this repo's vol_conditioned_reversal_v1.
<!-- edges -->
*related:* [IDEA-027](#idea-027) attribution decides the response · [IDEA-017](#idea-017) the risk-appetite wedge · [IDEA-031](#idea-031) confirmed or unconfirmed extreme
*literature:* [hong_stein_disagreement_2007](../papers/paper_notes_hong_stein_disagreement_2007.md)
*platform:* [vol_conditioned_reversal_v1 manifest](../../alpha_research/research/pool/vol_conditioned_reversal_v1/manifest.yaml)
*card:* tradable via `etf` · evidence `novel` · family `macro_regime` · data `reachable` · role `alpha`
*sketch:* positioning / risk-appetite extreme not confirmed by the growth factor → contrarian SPY tilt
*triage:* 2026-11-11 (DX28 re-triage) · **testable now** · blocked by: none (proxy from VIXCLS, HY spread, HG/GC in the lake; SPY tradable) · a contrarian SPY tilt on sentiment extremes is the same long-only single-asset timing that VERDICT-014 settles (SCREEN-052, buying after VIX spikes, FAIL); the proxy is not the proprietary index the card reads. Closed at triage, no trial · **lead power (2026-12-01, autopilot run 25 pm, plan G1; `python -m alpha_research.lead power`, UP-8 screen table):** test `screen`, universe `equity12` (a contrarian SPY tilt), scope `time_series`, IC 0.03 (no published estimate on the card, so the lead's reference IC 0.03 is used as a placeholder), n_trials 7 (family `macro_regime` holds 6 specs) → **0.00** · **waits for DX50** (owner 2026-12-01: time-series screens will be judged against the baselines by spanning alpha; the current table gives time-series tests almost no chance, so this number will change) · call: **keep**

**Statement.** A positioning or risk-appetite extreme is only a contrarian signal when it is not confirmed by the underlying growth factor. Decompose the composite into orthogonal drivers — growth, policy/liquidity, currency — and read which one carries the extreme: an extreme carried by the growth component tends to persist and should be held through, while one carried by the policy/liquidity component with growth neutral is a melt-up and is fragile.
**Thesis.**
- *Economic rationale:* Risk appetite backed by growth keeps being validated by cash flows, while risk appetite carried by policy or liquidity rests on a flow with no fundamental anchor and stops when the flow stops; only the second kind of extreme is a contrarian signal.
- *What it earns:* **mispricing** — liquidity-driven melt-ups overprice risk assets relative to the growth that would validate them; the contrarian tilt earns when the flow stops.
- *When it fails:*
  - liquidity keeps flowing and the melt-up continues · proxy `qe_expanding`
  - calm rallies in which extremes persist · proxy `low_vol`
  - the growth / liquidity split is mis-estimated in real time · not measurable: the decomposition is not in the lake

**Mechanism — who pays, why it persists.** Weak on counterparty, and worth saying so plainly. This is a false-positive filter on a notoriously unreliable contrarian signal, not an edge with an identifiable payer. The nearest thing to a mechanism: growth-driven risk appetite is continuously validated by realized cash flows, so the marginal buyer keeps being proved right, whereas liquidity- or policy-driven risk appetite depends on a flow with no fundamental anchor and stops when the flow stops. No mandate, regulation or compensated risk is identified on the other side.

| | | |
|---|:--:|---|
| Economic rationale | **2/5** | Downgraded from the extractor's 3. The 'flow without a fundamental anchor' argument is genuine but nothing names a constrained counterparty or compensated risk, and the underlying contrarian sentiment signal is weak enough standalone that essentially all claimed value comes from the filter rather than any edge. |
| Durability | **3/5** | Methodological rather than exploitable, so not arbitraged away, but PC identification is unstable: loadings rotate across samples and the labelling of PC2 as 'monetary policy' or PC3 as 'dollar' is an interpretive choice, not an estimated fact. The component-to-prescription mapping must be re-verified in each sample. |
| Testability | **3/5** | The specific object — GSRAI and its PCA decomposition — is proprietary, cited to 2016 and 2019 editions and never restated, so it is not replicable at all. A public proxy is buildable from series that resolve today (VIXCLS, BAMLH0A0HYM2, HYG, the XL* sector pairs, T10YIE) plus HG=F and GC=F which sit in commodities.parquet but raise ValueError. The proxy is not the thing being read, so any result is a statement about the proxy. |

**Evidence so far.** In-sample descriptive only. A single reading (composite around +1 on a 1y z-score at the upper edge of its band, PC1 growth elevated, PC2 policy and PC3 dollar near neutral) with the 'hedge, don't de-risk' prescription inferred from it. No historical test of whether growth-confirmed extremes actually persist longer than policy-driven ones appears anywhere in the note.

**To test later.** VIXCLS, VIX3M; BAMLH0A0HYM2; HG=F and GC=F for the growth/defensive ratio; XLY/XLP and XLI/XLU for cyclicals-vs-defensives; DXY and an EM FX basket; T5YIE/T10YIE; ISM or USSLIND to validate the growth PC. Gap: the proprietary composite and its published construction; institutional positioning (CFTC COT the free partial substitute).

<a id="idea-045"></a>
### IDEA-045 · premium-scales-with-priced-dispersion

`regime` · **status: unvalidated** · **6/15**
*source:* [2025/11 · rates_gs_vol-strategies_2025-11-13](private/2025/11/rates_gs_vol-strategies_2025-11-13.md)
*applies to:* Vol-carry in rates first, but the general form — scale carry to the dispersion embedded in the relevant term structure — transfers to FX carry, credit, and commodity carry.
<!-- edges -->
*related:* [IDEA-033](#idea-033) the fair-value model it needs · [IDEA-031](#idea-031) flat regimes read the other way · [IDEA-024](#idea-024) horizon scoping of the same fit · [IDEA-079](#idea-079) the same short-insurance P&L on the S&P, gated on implied against realised vol; its EDA builds the hedged straddle series this card needs
*literature:* [rates_vrp](../papers/paper_notes_rates_vrp.md)
*study:* [2026-06-24_volatility_workstation](../studies/2026-06-24_volatility_workstation/README.md) · [2026-03-29_expected_returns_ilmanen](../books/2026-03-29_expected_returns_ilmanen/er_book_briefing.md)
*card:* tradable via `options` · evidence `novel` · family `carry` · data `reachable` · role `alpha`
*sketch:* sell index insurance only when the vol term structure prices dispersion (steep, not flat)
*triage:* 2026-11-11 (DX28 re-triage) · **waiting on instrument** · blocked by: instrument: VIX futures or an options P&L model (UP-6 covers futures only) · the conditioning variable (2s10s) is in the lake; the vol-selling P&L is not modelled · **lead power (2026-12-01, autopilot run 25 pm, plan G1; `python -m alpha_research.lead power`, UP-8 screen table):** test `screen`, universe `equity12`, scope `time_series` (a gated index-insurance seller), IC 0.03 (no published estimate on the card, so the lead's reference IC 0.03 is used as a placeholder), n_trials 2 → **0.00**; blocked by VIX futures or an options P&L model either way · **waits for DX50** (owner 2026-12-01: time-series screens will be judged against the baselines by spanning alpha; the current table gives time-series tests almost no chance, so this number will change) · call: **keep**

**Statement.** The compensation for selling insurance scales with how much dispersion the underlying term structure is actually pricing. When the forward curve is compressed near perceived neutral, the market prices little uncertainty about the path, implied vol trades close to its fundamental fair value, and the risk-premium buffer thins — so the same strategy earns a fraction of its unconditional return-to-vol. Size the sleeve off that state variable, not off trailing P&L.
**Thesis.**
- *Economic rationale:* Insurance sellers are paid in proportion to the uncertainty the curve prices; when the forward curve is compressed, implied vol sits near fair value and the premium buffer thins.
- *What it earns:* **risk premium** — the variance risk premium for selling index insurance: hedgers pay it, and it is larger when the term structure prices dispersion.
- *When it fails:*
  - flat curves cluster at turning points where realised vol then spikes · proxy `vol_spike`
  - the zero bound compresses the curve mechanically · proxy `zero_rates`
  - an inverted curve near a cycle turn · proxy `curve_inverted`

**Mechanism — who pays, why it persists.** Honest read: no constrained counterparty is identified, and the mechanism is partly definitional — a compressed curve implies low implied vol, so the absolute premium in vol points shrinks with it. The behavioural half (less disagreement about the policy path means fewer hedgers bidding for protection, hence less premium paid) is plausible but unevidenced. A competing and equally consistent reading is that flat curves cluster near turning points where realized vol subsequently spikes, in which case there is no missing premium at all — there is an unmeasured risk being correctly priced.

| | | |
|---|:--:|---|
| Economic rationale | **2/5** | Plausible story, no identified payer, and partly circular: curve flatness drives implied vol which drives the measured premium. Cannot be distinguished from 'flat curves precede vol spikes, so the low return-to-vol is fair compensation for a real risk' with the evidence shown. |
| Durability | **1/5** | THE LOW ANCHOR ON DURABILITY. Thresholds (+/-50bp, >100bp) are ex-post fitted; flat-curve regimes are highly autocorrelated so the effective sample is a handful of episodes; the curve-to-vol link depends on a reaction function that has changed materially since 2003; and there is no way to detect that the regime has ended. Regime-specific with no regime detector is exactly the rubric's 1. |
| Testability | **3/5** | Conditioning variable is free and immediate — DGS2 and DGS10 resolve, T10Y2Y resolves, though DGS1 raises ValueError despite being in treasury_yields.parquet. Dependent side (rates vol-selling P&L) needs both a rates-vol series and options P&L infrastructure, neither of which exists. Testable now only in an equity analogue: condition a VIX-carry proxy on 2s10s distance from flat. |

**Evidence so far.** In-sample bucket statistic (Exhibit 15): return-to-vol ~0.1-0.3 when the curve is within +/-50bp of flat vs ~1.1 when more than 100bp from flat. Single sample, thresholds chosen ex-post, no count of independent flat-curve episodes given.

**To test later.** Available: DGS1, DGS2, DGS10, DFF/SOFR for slope and distance-from-neutral (the 1y/2y1y forward construction is not computed anywhere on the platform and would need building). Missing for the dependent variable: MOVE or a swaption vol series.

<a id="idea-046"></a>
### IDEA-046 · calendar-clustered-trigger-resolution

`structure` · **status: unvalidated** · **5/15**
*source:* [2026/06 · flows_gs_cta-bond-futures_2026-06-09](private/2026/06/flows_gs_cta-bond-futures_2026-06-09.md)
*applies to:* Rates futures options and swaptions around NFP/CPI/central-bank dates; equally applicable to equity index options around CPI/FOMC.
<!-- edges -->
*related:* [IDEA-036](#idea-036) proximity conditions it · [IDEA-040](#idea-040) saturation conditions it · [IDEA-020](#idea-020) the convexity it would buy · [IDEA-074](#idea-074) supplies liquidity through scheduled Treasury auctions instead of buying convexity into a release · [IDEA-075](#idea-075) holds the asset through the same scheduled releases instead of buying convexity into them
*card:* tradable via `options` · evidence `novel` · family `defensive_vol` · data `gap` · role `alpha`
*sketch:* buy convexity into scheduled releases when the trend panel is saturated and near its triggers
*triage:* 2026-11-11 (DX28 re-triage) · **waiting on instrument** · blocked by: instrument: bond-future implied vol and an options P&L model (none planned) · the realised half is a study; the tradable half is blocked · **lead power (2026-12-01, autopilot run 25 pm, plan G1; `python -m alpha_research.lead power`, UP-8 screen table):** test `screen`, universe `equity12`, scope `time_series` (event-dated convexity purchases), IC 0.03 (no published estimate on the card, so the lead's reference IC 0.03 is used as a placeholder), n_trials 2 (family `defensive_vol` holds 1 spec) → **0.00**; blocked by bond-future implied vol and an options P&L model · **waits for DX50** (owner 2026-12-01: time-series screens will be judged against the baselines by spanning alpha; the current table gives time-series tests almost no chance, so this number will change) · call: **keep**

**Statement.** Trend-threshold crossings are not uniformly distributed in time — they cluster on scheduled macro releases, because that is when enough information arrives at once to gap price through a trigger. So when a panel is both positioning-saturated and sitting close to its thresholds, the right expression is convexity into the known release date rather than a directional position: the timing is public, the direction is not.
**Thesis.**
- *Economic rationale:* Trend-threshold crossings cluster on scheduled macro releases, when enough information arrives at once to gap through triggers; when positioning is saturated near its thresholds, convexity into the release pays.
- *What it earns:* **mispricing** — event-vol sellers price the calendar but not how close the systematic complex sits to its triggers, so release-date convexity is underpriced in the saturated state.
- *When it fails:*
  - calm regimes in which releases do not move markets · proxy `low_vol`
  - event vol already priced high after a shock · proxy `vol_spike`
  - distance-to-trigger is mis-estimated · not measurable: no options or event-vol data in the lake

**Mechanism — who pays, why it persists.** The compensated risk is gap risk created by forced flow. Options sellers harvesting the event-volatility premium price the calendar itself — everyone knows the release date — but generally do not condition on how close the systematic complex is to its triggers or how saturated its positioning is. The buyer of convexity is paid for warehousing the risk that a release pushes price through a threshold and forces synchronized flow through thin books. Genuinely the weakest idea in the pool: event vol premium is heavily traded, so the entire edge lives in the conditioning variable, not the calendar, and that conditioning value is assumed rather than shown.

| | | |
|---|:--:|---|
| Economic rationale | **1/5** | THE ANCHOR FOR 1. The payer is explicitly NOT identified — event vol is already bid into release dates — the premium is among the most competitively traded structures in rates, and the residual edge exists only if the positioning-and-proximity state adds information beyond the calendar, which the source concedes is an assumption rather than a finding. Zero quantitative evidence. A plausible-sounding pattern with no identified transfer. |
| Durability | **2/5** | The calendar half is permanent; the profitable half is not. Any edge compresses as soon as the conditioning variable becomes common knowledge, and there is no mandate or regulation holding it in place. |
| Testability | **2/5** | Split and mostly blocked. The realized half (do saturated-and-near-threshold states produce larger release-day moves?) is testable from prices plus a release calendar. The tradable half needs bond-future implied vol or swaption grids — verified absent: no options data in the lake, no options P&L module in alpha_research/backtests, and the polygon connector implements equity aggregates only. |

**Evidence so far.** None quantitative. One instance — a stronger-than-expected NFP reversing Europe's incipient breakout — described narratively. An anecdote consistent with the idea, not evidence for it.

**To test later.** BLS/FRED-ALFRED release calendar for NFP, CPI and FOMC dates; daily and intraday futures returns to isolate release-day moves; the threshold-proximity and saturation state variables from [IDEA-036](#idea-036) and [IDEA-040](#idea-040); for the structure itself, CME bond-future option implied vols or USD swaption surfaces (gap).

<a id="idea-047"></a>
### IDEA-047 · vix-term-inversion-depth-is-the-stress-state

`regime` · **status: unvalidated** · **11/15**
*source:* [study · 2026-10-18_vix_cross_asset](../studies/2026-10-18_vix_cross_asset/FINDINGS_LOG.md)
*applies to:* Any equity sleeve that can be cut or hedged on a daily clock — SPY/QQQ/IWM and the sector ETFs here; the same read from VSTOXX term structure on Euro Stoxx, and from front-vs-second-month implied vol on any index option market with a listed curve.
<!-- edges -->
*related:* [IDEA-001](#idea-001) the other stress-state variable · [IDEA-009](#idea-009) an ex-ante read of crash duration · [IDEA-052](#idea-052) the opposite use of the same stress read · [IDEA-057](#idea-057) the continuous, book-level form of the realised-vol comparator · [IDEA-071](#idea-071) uses VIX/VIX3M as a feature of a daily sizing model per ETF · [IDEA-079](#idea-079) reads the VIX-term inversion only as a failure state of a short-straddle P&L · [IDEA-081](#idea-081) trades the two ends of the implied curve (a vega-neutral calendar); reads the inversion only as a failure state
*card:* tradable via `etf` · evidence `novel` · family `defensive_vol` · data `in_lake` · role `conditioner`
*sketch:* VIX/VIX3M above ~1.10 → cut the equity sleeve; shallow inversion is not a signal
*triage:* 2026-11-11 (DX28 re-triage) · **testable now** · blocked by: none · already tested as a conditional gate on the equity sleeve, with a realised-vol comparator (Experiments, 2026-10-25, FAIL: the failure is timing, not the indicator); no further trial · **2026-12-02 (researcher etf-theme-xs, plan G21, theme-pool triage; no new data read)** · as a gate on the 12-1 momentum rank of the 77 equity ETFs (flat in VIX term inversion) it is a rare-state gate like IDEA-066's: few spells, the same crisis months, and few state changes after 2021, so the condition test would re-read the same episodes; pass probability about 0.1, not carded for the theme pool

**Statement.** The VIX/VIX3M ratio measures how much more the market pays for one month of protection than for three; a ratio above 1 says near-term stress is priced above the medium-term level. The information is in the *depth* of the inversion, not its sign: shallow inversion has historically been followed by rebounds, deep inversion by further losses. A gate for the equity sleeve should therefore key on a high threshold (around 1.10) and be tested as a state variable, not wired in at 1.0.
**Thesis.**
- *Economic rationale:* Front-month index protection is bought by forced hedgers — vol targeters, risk-parity books, short-gamma dealers — who must hedge now; a deep VIX/VIX3M inversion means forced demand is still arriving faster than it is absorbed, so deleveraging has not finished.
- *What it earns:* **risk premium** — the equity risk premium is paid for bearing crash risk; the gate earns by stepping aside while forced deleveraging is still under way and the premium is being realised as losses.
- *When it fails:*
  - a V-shaped rebound right after the deepest inversion · proxy `bear_rebound`
  - a policy backstop cuts the stress short · proxy `qe_expanding`
  - short, sharp spikes that reverse before the gate re-enters · proxy `vol_spike`

**Mechanism — who pays, why it persists.** Front-month index protection is bought by holders who must hedge now — vol-targeting and risk-parity books de-risking on realised-vol triggers, dealers short gamma, mandated hedgers ahead of reporting dates — and they pay up for the next 30 days regardless of the 3-month view. A deep inversion means that forced demand is still arriving faster than it is absorbed, the state in which deleveraging has not finished; a shallow inversion is typically the end of a short shock, when buyers of protection are about to become sellers of it. Plausible, with named forced buyers, but the split between "not finished" and "about to rebound" is read off one study, not a modelled flow.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | Forced hedgers are identified, but no study has measured their flow against the ratio; the non-monotone result (rebound at 1.00–1.10, losses above 1.10) is an observation the mechanism accommodates rather than predicts. |
| Durability | **4/5** | Listed VIX futures and the vol-target/risk-parity complex that buys near-dated protection are structural since 2006; the threshold level itself may drift with the size of that complex. |
| Testability | **4/5** | VIX and VIX3M are in the lake via yfinance (unverified vendor series); a CBOE-sourced or ES-options-derived term structure (WP-1.2 IV features) would make it a verified input. |

**Evidence so far.** From the [VIX cross-asset study](../studies/2026-10-18_vix_cross_asset/FINDINGS_LOG.md) (data to 2025-03-25): VIX > VIX3M on 11% of days since 2006. Mean next-21-session SPY return by VIX/VIX3M bucket: below 0.85 → +0.6%, 1.00–1.10 → +2.7%, above 1.10 → −1.8% (127 overlapping days, so the effective sample is a handful of episodes). No significance test; one study; the deep-inversion bucket is dominated by 2008 and 2020. *Conditional test 2026-10-25 (pre-registered, [results](../../alpha_research/research/conditions/cond_vix_term_gate_equity_rp/results.md)):* gating an equity risk-parity book to cash when VIX/VIX3M > 1.10 **failed** the primary crisis-month test (+0.27%/month at matched vol, t 0.48, 21 months / 14 episodes), though it beat the trailing realised-vol comparator on drawdown (−18.5% vs −27.6%) and Sharpe (0.28 vs 0.24) — untested secondary numbers, with an in-sample 1.10 threshold.

**To test later.** VIX, VIX3M (lake), SPY/QQQ/IWM; count independent episodes rather than days; test the gate as a sizing state in the Track D sleeve through the WP-2.2 screen with the embargo intact; compare against a realised-vol gate to see whether the term structure adds anything beyond trailing vol.

<a id="idea-048"></a>
### IDEA-048 · vol-memory-has-two-speeds

`method` · **status: unvalidated** · **13/15**
*source:* [study · 2026-10-18_vix_cross_asset](../studies/2026-10-18_vix_cross_asset/FINDINGS_LOG.md)
*applies to:* Every volatility estimate the platform sizes with — the vol scaling in trend (TSMOM) and risk-parity sleeves, vol-targeted overlays, stop and buffer calibration — on any asset whose volatility clusters: equity indices, rates, FX, commodities.
<!-- edges -->
*related:* [IDEA-024](#idea-024) the volatility case of horizon matching · [IDEA-037](#idea-037) the vol estimate it scales by · [IDEA-057](#idea-057) scaling the whole book instead of each asset · [IDEA-071](#idea-071) uses fast and slow realised vol as features of a daily sizing model per ETF · [IDEA-079](#idea-079) uses trailing realised vol as an input to an option-carry score, not as a sizing method
*card:* tradable via `process` · evidence `novel` · family `process` · data `in_lake` · role `risk`
*sketch:* — method: changes how we research or size, not a trade on its own
*screen:* 2026-11-07 · **PROVISIONAL** · [`cond_vol_blend_track_a_rp`](../../alpha_research/research/conditions/cond_vol_blend_track_a_rp/condition.yaml) · spec `1615ca1adcc4` · conditional FAIL as gate on `multi_asset_risk_parity` (cond_vol_blend_track_a_rp): Δsharpe -8.17% (t -1.64, BH p 1.000)
*triage:* 2026-11-11 (DX28 re-triage) · **testable now** · blocked by: none · already tested: SCREEN-048 conditional FAIL (2026-11-08); no further trial

**Statement.** Volatility does not mean-revert at one speed. A shock's first leg fades in days to a few weeks, but the calm or stressed regime it belongs to persists for about a year. A single half-life — one EWMA span, one OU κ — blends the two, so it is too slow to follow a spike and too fast to remember the regime. Size with a two-factor estimate (fast + slow component), or at minimum a half-life matched to the holding horizon, instead of ln2/κ from a one-session fit.
**Thesis.**
- *Economic rationale:* Volatility decays fast after liquidity shocks but the regime persists for about a year; a single half-life is too slow for spikes and too fast for regimes, so a two-speed estimate sizes a vol-targeted book closer to its true risk.
- *What it earns:* **risk premium** — no premium of its own: it harvests the book's existing premia at steadier risk, by not re-levering into a stressed regime or de-levering late into a calm one.
- *When it fails:*
  - a structural break moves the regime faster than the slow component · proxy `post_2021`
  - repeated short spikes in a calm regime that the fast leg chases · proxy `vol_spike`
  - long calm spells in which both components agree · proxy `low_vol`

**Mechanism — who pays, why it persists.** This is a statistical property, not a premium: fast decay comes from liquidity shocks and forced flow clearing within days; the slow component is the macro and policy regime, which changes on business-cycle clocks. The payoff is avoided mis-sizing — a vol-targeter on one short span re-levers into a regime that is still stressed and de-levers late into a calm one — so the "counterparty" is our own sizing error, which is why the economic score is modest.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | No payer: the gain is better risk estimation, not a transfer. The two-speed structure has a clear economic reading (liquidity shocks vs regimes), which keeps it above a pure pattern. |
| Durability | **5/5** | Long memory in volatility is one of the most stable stylised facts in finance, documented across asset classes and decades; it does not depend on anyone failing to notice it. |
| Testability | **5/5** | Everything needed is in the lake (VIX, ETF returns); the study's `vix_drift.py` already fits the horizon half-lives and the two-component autocorrelation. |

**Evidence so far.** From the [VIX cross-asset study](../studies/2026-10-18_vix_cross_asset/FINDINGS_LOG.md), log VIX 1990–2025: a constant OU fit gives a 36-session half-life, but the half-life implied at horizon h is 36 sessions at h=1, 67 at h=21 and 170 at h=252, outside the band of 200 simulated OU paths from h ≈ 5. The autocorrelation fits ρ(h) ≈ 0.27·b₁ʰ + 0.73·b₂ʰ with half-lives of 17 and 270 sessions; the largest spikes retrace half in 2–6 sessions, so there is likely a third, jump-like fast part. Caveats: overlapping long-horizon regressions, few independent slow cycles in 35 years, a Gaussian null without jumps. Shown on implied vol (VIX), not yet on the realised-vol estimates the sleeves actually use.

**To test later.** Repeat the horizon half-life test on realised vol of SPY, TLT, GLD and the futures roots; compare a one-span EWMA against a two-component estimate as the vol scaler in the Track A TSMOM signal ([IDEA-037](#idea-037)) on forecast error and on turnover; the gain must survive the WP-2.2 screen, since a better vol estimate often only changes turnover.

<a id="idea-049"></a>
### IDEA-049 · duration-carry-is-the-visible-term-premium

`signal` · **status: screened-pass** · **13/15**
*source:* [plan · EXECUTION_PLAN v2 §4, Track C Treasury duration](../../EXECUTION_PLAN.md)
*applies to:* Any government curve traded as a ladder of duration buckets — the US Treasury ETFs SHY/IEI/IEF/TLT/ZROZ here; Bund, Gilt and JGB futures by tenor; the same arithmetic on swap curves.
<!-- edges -->
*related:* [IDEA-001](#idea-001) decides whether duration is paid as a hedge or as a premium · [IDEA-007](#idea-007) the premium it makes visible · [IDEA-050](#idea-050) the expected-path half of the same yield · [IDEA-053](#idea-053) the same carry logic on commodity curves · [IDEA-060](#idea-060) the same carry read used as a gate on a commodity sleeve · [IDEA-063](#idea-063) the other Treasury-sleeve premium (TIPS liquidity) · [IDEA-067](#idea-067) carry ranked across futures classes, with the ten-year note in it
*literature:* [koijen_carry_2018](../papers/paper_notes_koijen_carry_2018.md) · [campbell_shiller_1988](../papers/paper_notes_campbell_shiller_1988.md) · [cochrane_piazzesi_2005](../papers/paper_notes_cochrane_piazzesi_2005.md)
*study:* [2026-10-18_vix_cross_asset](../studies/2026-10-18_vix_cross_asset/FINDINGS_LOG.md) · [2026-03-26_fixed_income_relative_value_analysis_2e](../books/2026-03-26_fixed_income_relative_value_analysis_2e/firv_book_briefing.md)
*platform:* [yield_curve proposal](../../alpha_research/research/strategies/yield_curve_2026-03-13_rejected/proposal.md)
*card:* tradable via `etf` · evidence `novel` · family `rates_curve` · data `in_lake` · role `alpha`
*sketch:* FRED curve knots (DTB3, DGS2/5/10/30, PIT) → per duration ETF at its maturity M and duration D: carry y(M) − y(3m) plus roll-down D·(y(M) − y(M−1)), divided by D → hold duration in proportion to it over time, or rank the buckets by it, monthly
*screen:* 2026-10-28 · **PASS** · [`duration_carry_ts_idea049`](../../alpha_research/research/signals/duration_carry_ts_idea049/signal.yaml) · spec `ac9aa96981da` · IC 0.223 (NW t 2.64, BH p 0.021)
*screen:* 2026-10-28 · **FAIL** · [`duration_carry_xs_idea049`](../../alpha_research/research/signals/duration_carry_xs_idea049/signal.yaml) · spec `7b57ae7e7e19` · RANK_IC -0.064 (NW t -1.76, BH p 1.0); loses to inverse_vol, momentum_12_1; half-life below the rebalance period

**Statement.** A duration bucket earns, if the curve does not move, its yield over the funding rate plus the price gain from rolling down the curve for a year. That number — carry plus roll-down — is the part of the term premium you can read off today's curve without a model. Divided by duration it is the yield rise the bucket can absorb before it loses money against cash, which makes it comparable across the ladder. It answers two questions at once: whether to hold duration at all (positive, large carry → long; negative carry on an inverted curve → you are paying for a hedge), and which bucket pays most per unit of rate risk.
**Thesis.**
- *Economic rationale:* Holding duration bears the risk of rate rises and inflation surprises; carry plus roll-down is the part of that compensation readable off today's curve, so duration should earn more when carry per unit of duration is high.
- *What it earns:* **risk premium** — the term premium for bearing rate and inflation risk: borrowers who want long fixed-rate funding pay it, and price-insensitive buyers (LDI, reserve managers, the Fed under QE) accept less than fair.
- *When it fails:*
  - bonds stop hedging equities and duration loses its insurance value · proxy `stock_bond_corr_positive`
  - an inflation shock moves rates faster than carry can absorb · proxy `rates_rising`
  - central-bank buying pins the premium near zero · proxy `qe_expanding`

**Mechanism — who pays, why it persists.** Holding duration bears the risk of rate rises and inflation surprises, and the term premium is the compensation; carry is its observable proxy (expected return if the curve is unchanged). Who pays it: the Treasury and other borrowers who want fixed-rate funding for longer than savers want to lend. Who accepts less than fair: price-insensitive duration buyers — LDI and pension schemes matching liabilities, banks holding HQLA, reserve managers, and the Fed under QE (2009–2021), which compressed the premium for a decade. The premium's sign is set by whether bonds hedge equities ([IDEA-001](#idea-001)): while stock–bond correlation was negative investors accepted a low premium for the hedge; after the 2021 break (VIX study: TLT's cushion in SPY's worst months went from +4.1% to −5.2%) duration lost that value, so the premium it must pay should rise.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | A compensated risk with a named payer and named price-insensitive buyers, and carry predicts bond returns across countries in published work. Not 5: the counterparty is diffuse and the premium was near zero or negative for a decade under QE. |
| Durability | **4/5** | Carry and slope predictability recur across decades and markets; the risk is a policy regime (QE, yield-curve control) that pins the premium, and the 2021 break shows its hedge-value sign can switch. |
| Testability | **5/5** | Every input is in the lake: FRED DTB3/DGS2/DGS5/DGS10/DGS30 from 1990 (DGS30 has values through the 2002–06 suspension, provenance unchecked), SHY/IEF/TLT from 2002, IEI 2007, ZROZ 2009. No real curve (DFII5/10) yet, so TIP is left out. |

**Evidence so far.** Published, not yet ours: Koijen, Moskowitz, Pedersen & Vrugt (2018) find carry predicts government bond returns across countries; Campbell & Shiller (1991) and Fama & Bliss (1987) find the slope predicts US excess bond returns over time. The platform's only earlier attempt, the [yield_curve proposal](../../alpha_research/research/strategies/yield_curve_2026-03-13_rejected/proposal.md) (T10Y2Y z-score + WALCL, March 2026), was rejected unrun for two years of history and no futures; both gaps are now closed. The [VIX cross-asset study](../studies/2026-10-18_vix_cross_asset/FINDINGS_LOG.md)'s 2021 break means any result must be read before and after 2021. *Added 2026-11-01 from the quick screens and the [adversarial review](../../alpha_research/research/strategies/track_c_duration_2026-10-28/proposal.md):* the time-series spec passed (IC 0.223, t 2.64, BH p 0.021, n_trials 5) but **no-go for a formal review**: an always-long score already gets IC 0.180, the edge over it is 0.043 (t 0.74), and the tradable long/flat book nets Sharpe 0.361 against 0.365 for IEF (α t 0.53). IC 0.410 in the first half, 0.036 in the second; a 38-month half-life means a handful of cycles. Since 2021 it did better than always long (IC −0.156 vs −0.325, rank IC +0.279, t 1.22), but long/flat lost like IEF. The cross-sectional spec failed with the wrong sign in all five folds (rank IC −0.064). Real, small, and not tradable long-only on these ETFs.

**To test later.** Time-series and cross-sectional quick screens on SHY/IEI/IEF/TLT/ZROZ from 2003 to the embargo clock, with the IC split at 2021; ZN futures carry (2010+, 2-deep chain) as a cross-check; DFII5/DFII10 in the lake to bring TIP in on real carry.

<a id="idea-050"></a>
### IDEA-050 · priced-policy-path-underestimates-the-cycle

`signal` · **status: screened-fail** · **10/15**
*source:* [plan · EXECUTION_PLAN v2 §4, Track C Treasury duration](../../EXECUTION_PLAN.md)
*applies to:* Any policy rate with a listed monthly or meeting-dated strip — fed funds (ZQ) and three-month SOFR (SR3) futures here; ESTR, SONIA and TONA strips abroad — and the duration buckets that load on the front end.
<!-- edges -->
*related:* [IDEA-049](#idea-049) the term-premium half of the same yield · [IDEA-038](#idea-038) the strip arithmetic it reads
*card:* tradable via `etf` · evidence `novel` · family `rates_curve` · data `in_lake` · role `alpha`
*sketch:* ZQ curve slope (front → furthest active month within a year, PIT) = the priced 12-month policy change → long duration when cuts are priced, underweight when hikes are, quarterly horizon
*screen:* 2026-10-28 · **FAIL** · [`policy_path_zq_idea050`](../../alpha_research/research/signals/policy_path_zq_idea050/signal.yaml) · spec `5baf309c2999` · IC 0.069 (NW t 0.58, BH p 0.704); loses to equal_weight, inverse_vol, momentum_12_1

**Statement.** The fed funds strip prices the path of the policy rate. Fed cycles are persistent — the reaction function is smoothed, and easing runs fastest in recessions nobody forecast — and both markets and surveys have systematically under-predicted how far a cycle runs, most of all in easing cycles. If the priced path underestimates persistence, the *direction* of the priced change is itself a signal: when cuts are priced, more come than priced and duration earns more than its carry; when hikes are priced, more come and duration loses.
**Thesis.**
- *Economic rationale:* Fed cycles are persistent while forecasters extrapolate mean reversion and under-forecast recessions, so the priced direction of the policy path under-predicts how far a cycle runs; when cuts are priced, duration earns more than its carry.
- *What it earns:* **mispricing** — an expectation error: the priced path under-predicts cycle persistence, most of all in easing cycles, and whoever hedges at priced levels loses.
- *When it fails:*
  - a hiking cycle, when part of a priced hike is risk premium rather than expectation · proxy `hiking_cycle`
  - the zero bound, when the strip cannot price cuts · proxy `zero_rates`
  - an inflation regime in which the Fed moves faster than its smoothed history · proxy `high_inflation`

**Mechanism — who pays, why it persists.** Not a compensated risk: an expectation error. Cieslak (2018, RFS) traces much of the predictability of bond excess returns to errors in short-rate expectations concentrated in easing cycles. It persists because the Fed itself moves gradually while forecasters extrapolate a mean-reverting path, and because recessions are under-forecast. No constrained counterparty is identified — whoever hedges at priced levels (mortgage servicers, banks) loses on it, but nothing forces them to. Piazzesi & Swanson (2008) cut the other way: futures rates carry a time-varying risk premium, so part of a priced hike is premium, not expectation.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | A documented expectation error with a plausible persistence story, but no payer who must trade, and the risk-premium reading of the same strip argues the opposite sign in part. |
| Durability | **3/5** | Bound to the policy regime: gradualism and forward guidance produce it; a Fed that front-loads, or a market that learns, removes it. The 2022 hiking cycle was under-priced, which fits. |
| Testability | **4/5** | ZQ (from 2010-06) and SR3 (from 2018-05) chains are in the lake and signed off WARN, but CME history is frozen at the 2026-10-23 session: a live version needs a new source (e.g. FRED DGS2 − DFF as a proxy). |

**Evidence so far.** Published, not ours: Cieslak (2018); Piazzesi & Swanson (2008) as the counterweight. *Added 2026-11-01:* the ZQ quick screen **failed** (IC 0.069, t 0.58, BH p 0.70, below every baseline, folds positive 2/5, IC −0.110 in the first half and +0.248 in the second); priced cuts did not predict duration returns over 2010-06 to 2025-04 ([review](../../alpha_research/research/strategies/track_c_duration_2026-10-28/proposal.md)).

**To test later.** The ZQ quick screen on SHY/IEI/IEF/TLT/ZROZ from 2010-06 to the embargo clock; an SR3 version (better one-year coverage, 2018+); FRED DGS2 − DFF as a live-feasible proxy if either passes.

<a id="idea-051"></a>
### IDEA-051 · dollar-tightens-the-rest-of-the-world

`signal` · **status: screened-fail** · **11/15**
*source:* research brief, 2026-11-04 to 2026-11-06 (EM currency and dollar-index commentary; mechanism restated in our own words)
*applies to:* Non-US equity and EM debt held through US-listed ETFs — EFA, VGK, EWJ, EEM, INDA, EMB here; the same read for any asset whose issuers or local banks fund in dollars.
<!-- edges -->
*related:* [IDEA-023](#idea-023) the construction view of the same dollar factor · [IDEA-054](#idea-054) another slow macro state for non-US equities
*card:* tradable via `etf` · evidence `novel` · family `macro_regime` · data `in_lake` · role `alpha`
*sketch:* minus the 63-session log change of the broad trade-weighted dollar (FRED DTWEXBGS, PIT) → the same score on EFA, VGK, EWJ, EEM, INDA, EMB; 21-session horizon, monthly rebalance
*screen:* 2026-11-08 · **FAIL** · [`dollar_trend_idea051`](../../alpha_research/research/signals/dollar_trend_idea051/signal.yaml) · spec `7c5b5f792e13` · IC -0.038 (NW t -0.64, BH p 1.0); loses to equal_weight, inverse_vol; half-life below the rebalance period

**Statement.** A falling dollar loosens financial conditions everywhere outside the US, and the loosening is slow, so the dollar's recent trend is a state variable for non-US assets: after the broad dollar has weakened over a quarter, non-US equities and EM debt earn more over the next month than after it has strengthened.
**Thesis.**
- *Economic rationale:* Much of the world's non-US debt and bank funding is in dollars, so a rising dollar tightens credit to dollar borrowers and a falling one loosens it; because dollar moves are slow, the dollar's recent trend sets financial conditions for non-US assets over the following month.
- *What it earns:* **both** — a risk premium for holding non-US assets through the global dollar-funding cycle, paid by dollar-indebted borrowers and dollar-funded banks who must cut risk when the dollar rises; and a mispricing, because USD-benchmarked investors treat the currency leg as noise rather than as the funding state it is.
- *When it fails:*
  - the dollar falls on US-specific bad news while global risk assets fall with it · proxy `equity_bear`
  - the dollar's move reflects Fed hikes rather than global funding · proxy `hiking_cycle`
  - borrowers shift to local-currency debt and the funding channel weakens · not measurable: no currency composition of non-US debt in the lake

**Mechanism — who pays, why it persists.** Much of the world's non-US corporate and sovereign debt, and much of global bank funding, is in dollars. When the dollar rises, those borrowers' debt grows against their local-currency income and the dollar balance sheets of the banks that lend to them shrink, so credit to them tightens; when it falls, the reverse. The constrained party is the dollar-indebted borrower and the dollar-funded lender, who must cut risk when the dollar rises whatever the price. It persists because dollar moves are themselves slow and trend-like (reserve managers and policy smooth them), and because USD-benchmarked investors treat the currency leg as noise rather than as the funding state it is.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | A named constrained party (dollar borrowers and dollar-funded banks) and a published risk-taking channel. Not 5: the same dollar move is also an outcome of global growth news, so cause and effect are mixed. |
| Durability | **3/5** | Dollar dominance in debt and funding is decade-scale, but the link weakens when EM borrowers shift to local-currency debt, and a well-known factor can be priced in quickly. |
| Testability | **4/5** | DTWEXBGS is in the lake from 2006-01 (verified FRED ingest, PIT lag 1 day) and all six ETFs are in the core pool, giving about 19 years to the embargo clock. Not 5: one broad index, no EM-only dollar series. |

**Evidence so far.** Published, not ours: the BIS line of work on the dollar as a global risk factor — Bruno & Shin (2015) on the risk-taking channel of currency appreciation, and Avdjiev, Du, Koch & Shin (2019) on dollar strength, bank leverage and cross-border lending. The recent brief notes only pair a flat dollar index with calls for EM currency strength; anecdotal. Nothing tested here yet. The obvious risk is that the score is EM price momentum under another name; the 12-1 momentum baseline in the screen checks that.

**To test later.** The quick screen above to the 2025-03-25 clock; an EM-minus-DM spread version (EEM/EMB vs EFA/VGK) as a cross-section; whether the effect sits in dollar-strengthening months only (asymmetry).

<a id="idea-052"></a>
### IDEA-052 · vol-spike-sellers-overshoot

`signal` · **status: screened-fail** · **12/15**
*source:* research brief, 2026-11-02 and 2026-11-06 (risk-off sessions with systematic de-leveraging; mechanism restated in our own words)
*applies to:* US and non-US equity index ETFs — SPY, IWM, EFA, EEM here; any index where vol-target, risk-parity and trend AUM is large against market depth.
<!-- edges -->
*related:* [IDEA-022](#idea-022) the forced flow it is paid to absorb · [IDEA-047](#idea-047) the opposite use of the same stress read · [IDEA-059](#idea-059) the relative version: a lag between two indices instead of a market-wide sell-off · [IDEA-063](#idea-063) forced selling in stress, in the less liquid Treasury · [IDEA-079](#idea-079) a delta-hedged option P&L, not an equity-direction bet after spikes · [IDEA-081](#idea-081) a delta-hedged, vega-matched option calendar, not an equity-direction bet
*card:* tradable via `etf` · evidence `novel` · family `flow_positioning` · data `in_lake` · role `alpha`
*sketch:* log(VIX / its trailing 252-session median) (FRED VIXCLS, PIT) → the same score on SPY, IWM, EFA, EEM; long more after spikes; 21-session horizon, weekly rebalance
*screen:* 2026-11-08 · **FAIL** · [`vol_spike_idea052`](../../alpha_research/research/signals/vol_spike_idea052/signal.yaml) · spec `c99db7a6f16b` · IC 0.076 (NW t 1.22, BH p 0.447); loses to equal_weight, inverse_vol
*triage:* 2026-12-02 (researcher etf-macro-vol-ts, plan G25, theme-pool triage; scores only, no forward return read) · **pick-level form closed at triage, no trial** · blocked by: none (power) · the same spike state times each pick's trailing market beta minus the pool's average beta (spike = log(VIX / 252-session median) above 0.2, zero otherwise; on 18% of sessions in 2012–2021) has a cross-pick moment of 0.04 on 97 picks, but its sign splits the pool into the same high-beta and low-beta groups on every spike, and those groups are the ones whose returns move together, so it counts as about 8 independent picks (pairwise breadth, review theme_stop-3 F1; the theme rule's 39 was overstated, corrected 2026-12-03, plan G27), and it carries information on under a fifth of the sessions; at a prior IC of 0.02–0.03 inside the spikes the joint pass probability under rule set 2 (BH at `flow_positioning` n 15, spanning $t \ge 1.645$, non-overlap $t \ge 1.282$) is about 0.01 (0.01–0.02 if counted in `defensive_vol` at n 8); it needs about 0.11 to reach 0.20, or 12–15 times the 2012–2021 spike sample at 0.03, and no paper or ledger row gives that; no conditioner role. Its long-only form (long the high-beta picks after a spike, cash otherwise) is this card's market timing again

**Statement.** When implied volatility jumps well above its normal level, rule-based sellers cut equity exposure regardless of value, so prices fall past what the news justifies and recover over the following weeks. Forward one-month equity returns should rise with how far VIX sits above its own trailing median.
**Thesis.**
- *Economic rationale:* When implied volatility jumps, vol-target funds, levered risk parity, trend followers and short-gamma dealers must cut equity exposure whatever the price, so prices fall past what the news justifies and recover over the following weeks.
- *What it earns:* **risk premium** — a liquidity-provision and crash-risk premium for buying from forced sellers at the worst moment, when natural liquidity providers' risk budgets shrink; the forced de-leveragers pay it.
- *When it fails:*
  - the spike opens a long bear market rather than a forced-flow overshoot (2008) · proxy `equity_bear`
  - policy backstops and dip-buying close the overshoot before the signal can earn it · proxy `qe_expanding`
  - the spike reprices genuine credit stress rather than forced selling · not measurable: the lake's credit-spread history starts in 2023

**Mechanism — who pays, why it persists.** Vol-target funds, levered risk parity, trend followers and short-gamma dealers all reduce equity exposure mechanically when volatility rises ([IDEA-022](#idea-022)); they are price-insensitive and bound by risk limits and margin. Whoever buys from them provides liquidity at the worst moment and is paid a premium for it — the same premium that makes the variance risk premium largest right after spikes. It persists because the natural liquidity providers' own risk budgets shrink at exactly that moment (limits to arbitrage), and because the buyer carries real crash risk: in 2008 a spike kept going for months. It is a compensated risk, not free money.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | Names the forced sellers and why they must sell; the premium is compensation for crash risk. Not 5: part of a high VIX is genuine bad news, and the signal cannot tell forced selling from repricing. |
| Durability | **3/5** | Vol-target and risk-parity AUM keeps the forced flow alive, but backstops and buy-the-dip retail flow have shortened the overshoots since 2010, which may shrink the premium. |
| Testability | **5/5** | VIXCLS is in the lake from 1990 (verified FRED ingest, PIT lag 1 day) and all four ETFs are in the core pool. |

**Evidence so far.** Published, not ours: Bollerslev, Tauchen & Zhou (2009) find the variance risk premium predicts equity returns at monthly to quarterly horizons; Nagel (2012) shows short-term reversal profits — the return to liquidity provision — rise with VIX. Ours, indirect: the VIX/VIX3M inversion gate ([IDEA-047](#idea-047)) cut exposure in stress and failed on the equity risk-parity book, consistent with selling after spikes being the paid side's counterparty.

**To test later.** The quick screen above to the 2025-03-25 clock; a conditional version that sizes an equity sleeve up after spikes; a split by whether the spike came with a credit-spread blowout (repricing) or not (forced flow).

<a id="idea-053"></a>
### IDEA-053 · commodity-curve-carry-pays-the-hedger

`signal` · **status: screened-fail** · **12/15**
*source:* research brief, 2026-11-05 (commodity positioning and de-risking commentary; mechanism restated in our own words)
*applies to:* Single-commodity ETFs that hold futures — USO, UNG, GLD, SLV, CPER here, each read off its own CME futures curve; the same read for any futures-backed commodity sleeve.
<!-- edges -->
*related:* [IDEA-049](#idea-049) the same carry logic on the Treasury curve · [IDEA-040](#idea-040) positioning, the flow side of the same market · [IDEA-054](#idea-054) what the oil price does to equities · [IDEA-055](#idea-055) oil exposure across equity markets · [IDEA-060](#idea-060) the time-series form: each curve's own state as a gate on a book's commodity sleeve · [IDEA-061](#idea-061) the hedger read from positions rather than from the curve · [IDEA-065](#idea-065) the one-year drift between two contract months of the same curves, ranked across commodity futures · [IDEA-067](#idea-067) the same carry on futures, across four asset classes · [IDEA-073](#idea-073) the hedging-pressure rank whose redundancy row reads it against this curve carry
*card:* tradable via `etf` · evidence `novel` · family `carry` · data `in_lake` · role `alpha`
*sketch:* annualised front-to-next log carry of each underlying CME curve (CL→USO, NG→UNG, GC→GLD, SI→SLV, HG→CPER; lake `futures_curve`) → cross-sectional rank across the five ETFs; 21-session horizon, monthly rebalance
*screen:* 2026-11-08 · **FAIL** · [`commodity_carry_xs_idea053`](../../alpha_research/research/signals/commodity_carry_xs_idea053/signal.yaml) · spec `b2237c6708d3` · RANK_IC 0.003 (NW t 0.10, BH p 1.0); loses to inverse_vol, momentum_12_1
*triage:* 2026-11-14 (cards goal, autopilot run 14 am; a note after the result, not a re-test) · **ETF rank tested and failed; the futures form is waiting on instrument** · blocked by: instrument: commodity futures as tradable legs, including calendar spreads within one curve (UP-6) — would let us test carry the way the literature earns it, across 20 or more commodities and hedged against the level of the curve · **Why the five-ETF rank had little to measure (seen on the score alone, 2010-06 to 2025-03-25, no return paired with it):** the gold curve was never backwardated at a month-end and the silver curve in 1% of them, because for a metal held as a store of value the curve is the interest rate, not a scarcity read; the natural-gas front-to-next carry changed sign 44 times, which is its winter-summer shape, not scarcity; only crude (backwardated at 39% of month-ends on the front pair, 52% on the one-year slope) and, rarely, copper (11%) carried the state the thesis names. So the rank was close to a fixed ordering — metals in the middle, natural gas at the bottom — and that ordering is what the screen measured. Two practices would have to change in any later carry test: measure carry over a full year of the curve or adjust it for the season, and expect only part of a measured carry to be earned (a research brief of 2026-11-13 puts the earned share of commodity carry at about a quarter; a ceiling, the bank's own in-sample figure). The time-series form is now its own card, [IDEA-060](#idea-060). This card's FAIL stands and its 8 trials count toward any later spec in family `carry`.

**Statement.** A commodity whose futures curve is in backwardation (front above next) pays a long holder to roll, and the steepness of that backwardation measures how scarce the commodity is now relative to later. Across the commodity ETFs, the ones whose underlying curves are most backwardated should earn more over the next month than the ones in steep contango.
**Thesis.**
- *Economic rationale:* Producers who hedge sell futures, and when inventories are low the spot price must rise above the futures price to ration the scarce stock; the long futures holder who takes the other side of the hedge, or who simply holds when stocks are scarce, is paid through the roll.
- *What it earns:* **risk premium** — an insurance premium paid by hedging producers and a scarcity premium for bearing the price risk of a commodity whose inventories are thin; the long holder bears the risk that a supply glut or demand collapse ends the scarcity.
- *When it fails:*
  - a demand collapse floods every market at once and backwardated curves flip to contango (2008, 2020) · proxy `equity_bear`
  - a dollar rally pushes all dollar-priced commodities down together, swamping the cross-section · proxy `dollar_rally`
  - the backwardation reflects a one-off delivery squeeze in the front month rather than scarcity · not measurable: no inventory or delivery data in the lake

**Mechanism — who pays, why it persists.** Commodity producers are naturally long the commodity and hedge by selling futures; speculators who buy those futures demand a premium for the price risk (the hedging-pressure view). Separately, when inventories are thin the convenience of holding the physical commodity is high, the spot price trades above the futures price and the curve backwardates (the theory of storage). Either way the long side of a backwardated curve earns the roll and the long side of a contango curve pays it. It persists because the hedgers' need to hedge does not go away, and because the premium is a payment for real risk: carry strategies crash when the scarcity ends abruptly.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | A named payer (hedging producers) and a storage-theory link from inventories to curve shape. Not 5: the ETFs' own roll schedules differ from the front-next pair the score reads. |
| Durability | **4/5** | Hedging demand and storage economics are structural; well-known since the 1930s, yet still paid in the published samples. |
| Testability | **4/5** | The CME futures chain is in the lake from 2010-06 (owner-signed-off WARN, frozen at 2026-10-23), with PIT curve features for CL, NG, GC, SI, HG; all five ETFs are in the core pool. Not 5: five assets is a thin cross-section and the sample starts in 2010. |

**Evidence so far.** Published, not ours: Gorton & Rouwenhorst (2006) and Gorton, Hayashi & Rouwenhorst (2013) on futures returns and inventories; Koijen, Moskowitz, Pedersen & Vrugt (2018) find commodity carry earns a positive premium across 24 commodities. Nothing tested here yet. The obvious risk is that, with five ETFs, the score is mostly the gold-and-silver versus natural-gas split (metals rarely backwardate, natural gas usually sits in contango); the screen's baselines and fold stability check that.

**To test later.** The quick screen above to the 2025-03-25 clock; a time-series version (long a commodity only when its own curve is backwardated); adding the grain ETFs (ZC/ZS/ZW → CORN/SOYB/WEAT) once they are in the core pool.

<a id="idea-054"></a>
### IDEA-054 · oil-shocks-reach-equities-slowly

`signal` · **status: screened-fail** · **11/15**
*source:* research brief, 2026-11-05 (oil sell-off and energy de-risking commentary; mechanism restated in our own words)
*applies to:* Broad equity index ETFs of oil-consuming economies — SPY, EFA, VGK, EWJ, INDA, EEM here; any equity market whose earnings are taxed by the oil price more than they are paid by it.
<!-- edges -->
*related:* [IDEA-051](#idea-051) another slow macro state for non-US assets · [IDEA-053](#idea-053) the oil curve itself · [IDEA-055](#idea-055) the cross-sectional form of the same slow reaction
*card:* tradable via `etf` · evidence `novel` · family `macro_regime` · data `in_lake` · role `alpha`
*sketch:* minus the 21-session log change of USO (front-month crude oil, lake ETF bars) → the same score on SPY, EFA, VGK, EWJ, INDA, EEM; 21-session horizon, monthly rebalance
*screen:* 2026-11-09 · **FAIL** · [`oil_shock_idea054`](../../alpha_research/research/signals/oil_shock_idea054/signal.yaml) · spec `667a0b7472e2` · IC 0.050 (NW t 0.74, BH p 0.914); loses to equal_weight, inverse_vol, momentum_12_1; half-life below the rebalance period

**Statement.** A rise in the oil price is a tax on the earnings of oil-consuming economies, but equity investors absorb it only gradually. After oil has risen over a month, broad equity markets of oil importers should earn less over the next month than after oil has fallen.
**Thesis.**
- *Economic rationale:* An oil price change moves the costs of most firms and the spending power of households, but its effect on each firm's earnings is indirect and spread over many links of the supply chain, so investors who focus on their own sector take weeks to price it in.
- *What it earns:* **mispricing** — equity investors under-react to oil price news for non-energy earnings; the exposure to oil is underpriced at first and corrected over the next month, because the information diffuses slowly and arbitraging a market-wide index on a macro signal carries index-level risk.
- *When it fails:*
  - oil rises because global demand is strong, so earnings rise with it and the tax is outweighed · not measurable: no demand-versus-supply decomposition of oil shocks in the lake
  - a market-wide crash dominates every macro input · proxy `equity_bear`
  - the market has learned the effect and prices oil news at once (post-publication decay) · proxy `post_2021`

**Mechanism — who pays, why it persists.** Oil feeds into transport, chemicals, power and consumer spending, so its effect on any one firm's earnings is real but indirect. Investors who follow sectors and firms react to direct news quickly and to indirect macro news slowly (limited attention, gradual information diffusion), so the market as a whole under-reacts to oil moves and corrects over the following weeks. The paying side is the investor who ignores the oil leg and holds the index through the correction. It persists because a whole-index position on a macro signal carries the full market's risk, which limits the arbitrage, and because most oil shocks mix supply and demand news, which makes the signal noisy month to month.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | A behavioural under-reaction with a plausible channel, but no forced party; the sign depends on whether oil moves on supply or on demand. |
| Durability | **3/5** | Published in 2008; the US is now a net oil exporter, which weakens the tax for SPY, and post-publication decay is likely. |
| Testability | **5/5** | USO and all six equity ETFs are in the lake and the core pool from 2006 to the clock (about 19 years). |

**Evidence so far.** Published, not ours: Driesprong, Jacobsen & Maat (2008) find monthly oil price changes predict lower stock returns the next month in most developed markets, which they attribute to slow reaction; Hong, Torous & Valkanov (2007) find industry returns, including petroleum, lead the market. Nothing tested here yet. The main risks are decay since publication and USO's roll costs (small over one month against oil's own moves).

**To test later.** The quick screen above to the 2025-03-25 clock; an importer-minus-exporter cross-section (EWJ, INDA, VGK against an energy-heavy market) once one is in the core pool; whether the effect sits in large oil moves only.

---

<a id="idea-055"></a>
### IDEA-055 · oil-exposure-diffuses-across-markets

`signal` · **status: screened-fail** · **11/15**
*source:* platform lesson, 2026-11-09 (SCREEN-054 on [IDEA-054](#idea-054): the time-series form lost to the equity drift; its card named a cross-sectional form as the honest next test) · research brief, 2026-11-09 (oil surplus theme)
*applies to:* The equity ETFs of the core pool — SPY, IWM, EFA, EEM, EWJ, VGK, INDA, QUAL, USMV, IWD, IWN, IWO — ranked against each other, so the equity premium they share cancels.
<!-- edges -->
*related:* [IDEA-054](#idea-054) the time-series form of the same slow reaction · [IDEA-053](#idea-053) the oil curve itself · [IDEA-056](#idea-056) the next cross-sectional test on the same 12 ETFs · [IDEA-062](#idea-062) a cross-market rank on 22 country markets · [IDEA-068](#idea-068) a wider link: each of 77 baskets to the five baskets it moves with
*card:* tradable via `etf` · evidence `novel` · family `macro_regime` · data `in_lake` · role `alpha`
*sketch:* each ETF's partial oil beta (252-session OLS of its daily log return on SPY's and USO's) times USO's 21-session log change → cross-sectional score across the 12 core equity ETFs; 21-session horizon, monthly rebalance
*screen:* 2026-11-09 · **FAIL** · [`oil_beta_diffusion_idea055`](../../alpha_research/research/signals/oil_beta_diffusion_idea055/signal.yaml) · spec `689f35810c6c` · RANK_IC -0.013 (NW t -0.63, BH p 1.0); loses to inverse_vol, momentum_12_1; half-life below the rebalance period

**Statement.** Equity markets differ in how much an oil move changes their earnings beyond what it does to the market as a whole: value and emerging-market books hold more energy producers, Japan and India import their oil. If investors price a market's own oil exposure slowly, then after oil has moved, the markets most exposed to that move (net of the market) should keep drifting the same way relative to the others over the next month.
**Thesis.**
- *Economic rationale:* An oil move changes the earnings of producers and consumers in opposite directions, but the split across whole markets runs through their sector mix and trade balance, which investors who watch their own market price in only gradually.
- *What it earns:* **mispricing** — each market's oil exposure beyond the market factor is underpriced right after an oil move and corrected over the next weeks, because attention to a second-order macro channel is limited and a relative bet across whole markets carries country and style risk that limits the arbitrage.
- *When it fails:*
  - oil moves on global demand news that lifts every market together, so the relative exposure is small against the shared move · not measurable: no demand-versus-supply decomposition of oil shocks in the lake
  - a market-wide crash makes every market's moves dominated by the common factor · proxy `equity_bear`
  - the effect was published and is now priced at once (post-publication decay) · proxy `post_2021`

**Mechanism — who pays, why it persists.** Partial oil betas differ across markets because of sector mix (energy weight in value and EM indices) and trade position (oil importers). When oil moves, the direct effect on energy shares is priced at once, but the knock-on effect on a whole market's earnings is spread across many firms and supply-chain links, and investors who follow one market or style under-react to it (limited attention; gradual diffusion across markets, as in the industry lead-lag literature). The payer is the investor who holds a market through the correction without weighing its oil leg. It persists because the relative bet is noisy month to month and carries the full idiosyncratic risk of each market, and because the betas themselves drift.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | A behavioural under-reaction with a named channel (sector mix, trade balance), but no forced party. |
| Durability | **3/5** | The lead-lag of oil into stocks is published (2007–2008); decay likely, and the US turning net exporter shifts the betas. |
| Testability | **5/5** | USO and all 12 equity ETFs are in the lake and the core pool; 2007 to the clock once the 252-session beta is formed. |

**Evidence so far.** Published, not ours: Hong, Torous & Valkanov (2007) find industry returns, including petroleum, lead the market; Driesprong, Jacobsen & Maat (2008) find oil changes predict next-month returns across countries. Ours: [IDEA-054](#idea-054)'s time-series form failed (SCREEN-054) because the equal-weight drift beat it ([VERDICT-014](../brain/VERDICTS.md#verdict-014)); this card tests the cross-sectional form, where that drift cancels.

**To test later.** The quick screen above to the 2025-03-25 clock; a true exporter market (Canada, Norway, Brazil) once one is in the core pool.

---

<a id="idea-056"></a>
### IDEA-056 · same-window-returns-repeat-across-years

`signal` · **status: screened-fail** · **11/15**
*source:* platform lesson, 2026-11-10 (VERDICT-014 and VERDICT-015: slow macro states fail on long-only ETFs, and their cross-sectional rewrites found no effect; a signal built from each market's own return history, ranked across markets, has not been tested here) · Keloharju, Linnainmaa & Nyberg (2016), Heston & Sadka (2008)
*applies to:* The equity ETFs of the core pool — SPY, IWM, EFA, EEM, EWJ, VGK, INDA, QUAL, USMV, IWD, IWN, IWO — ranked against each other, so the equity premium they share cancels.
<!-- edges -->
*related:* [IDEA-006](#idea-006) a calendar flow at a much shorter horizon · [IDEA-055](#idea-055) the last cross-sectional test on the same 12 ETFs · [IDEA-058](#idea-058) the next own-history cross-sectional signal, on the multi-asset set · [IDEA-062](#idea-062) a long-run own-history rank across 22 country markets · [IDEA-069](#idea-069) the same score on the 77 equity ETFs of the theme pool, carded with a written prior · [IDEA-077](#idea-077) the day of the month, not the month of the year: the turn-of-month window on the core ETFs
*card:* tradable via `etf` · evidence `documented` · family `flow_positioning` · data `in_lake` · role `alpha`
*sketch:* each ETF's mean log return over the 21 sessions that followed today's date in each of up to 20 earlier years (lags of 252 sessions, at least 5), minus its own average 21-session return over the same years → cross-sectional score across the 12 core equity ETFs; 21-session horizon, monthly rebalance
*screen:* 2026-11-10 · **FAIL** · [`seasonality_xs_idea056`](../../alpha_research/research/signals/seasonality_xs_idea056/signal.yaml) · spec `9a7add103cfe` · RANK_IC 0.016 (NW t 0.85, BH p 0.923); loses to inverse_vol, momentum_12_1; half-life below the rebalance period

**Statement.** A market's return over a given stretch of the calendar tends to repeat in the same stretch of later years, beyond what its average return would predict. If so, the equity ETFs whose same-month returns were best in past years, net of their own average, should beat the others over the coming month.
**Thesis.**
- *Economic rationale:* Some risks are concentrated at fixed points of the calendar (earnings and dividend seasons, fiscal year ends, tax dates, index and mandate reviews), and markets differ in how exposed they are to each one, so the premium a market pays is not spread evenly through the year.
- *What it earns:* **risk premium** — the holder bears each market's calendar-concentrated risk (announcement-season news, year-end funding and tax selling) in the months it falls, and is paid by investors who want to be out of those months; the recurring part is compensation, not a forecasting error, which is why it repeats.
- *When it fails:*
  - a market-wide crash, when the common factor swamps any seasonal difference · proxy `equity_bear`
  - high volatility, when a month's noise dwarfs a seasonal spread of a fraction of a percent · proxy `high_vol`
  - the effect was published and is now traded away (post-publication decay) · proxy `post_2021`

**Mechanism — who pays, why it persists.** Calendar-concentrated events are not spread evenly across markets: Japan's fiscal year ends in March, European dividends cluster in spring, US small caps carry the year-end tax-loss cycle. A market's same-month return in earlier years measures how much risk it has carried in that month, net of its average. The payer is the investor who wants out of a market in its risky month (or rebalances by the calendar regardless of price). It persists because the spread is small next to monthly noise, so few investors hold a seasonal book long enough to collect it, and because the cross-sectional bet carries each market's full idiosyncratic risk.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | Seasonal risk premia are a named channel, but which risk drives each month is not pinned down. |
| Durability | **3/5** | Published 2008 and 2016; the cross-country result held out of sample in the 2016 paper, decay likely since. |
| Testability | **5/5** | All 12 equity ETFs are in the lake and the core pool; scores start once 5 years of history exist (2006 for the oldest, later for INDA, QUAL, USMV). |

**Evidence so far.** Published, not ours: Heston & Sadka (2008) find a stock's return in a calendar month predicts its return in the same month for up to 20 years; Keloharju, Linnainmaa & Nyberg (2016) find the same pattern across country indices, commodities and asset classes and read it as seasonal variation in risk premia. Ours: SCREEN-057 (2026-11-10) FAIL on the 12 core equity ETFs — rank IC 0.016, NW t 0.85, BH p 0.92; fails significantly in high volatility as the thesis predicted (IC −0.064 vs 0.032, t −2.27); the cross-section itself has little room ([VERDICT-016](../brain/VERDICTS.md#verdict-016)). Before it, the nearest tests were calendar flows at a few-day horizon ([IDEA-006](#idea-006), FAIL) and slow macro states on these ETFs ([VERDICT-014](../brain/VERDICTS.md#verdict-014), [VERDICT-015](../brain/VERDICTS.md#verdict-015)).

**To test later.** The quick screen to the 2025-03-25 clock; the full core pool across asset classes (bonds, credit, commodities) as its own card if this passes.

---

<a id="idea-057"></a>
### IDEA-057 · scale-the-book-by-its-own-variance

`risk` · **status: unvalidated** · **11/15**
*source:* platform lesson, 2026-11-13 (the realised-vol stress gate of [IDEA-047](#idea-047) and the per-asset re-sizing of [IDEA-048](#idea-048) both failed; a continuous scale of a whole book by its own variance, judged on Sharpe, has not been tested here) · Moreira & Muir (2017), Harvey et al. (2018), Cederburg, O'Doherty, Wang & Yan (2020)
*applies to:* A whole book held at fixed weights with no volatility target of its own — the 60/40 comparison book (SPY/IEF) and the equity sleeve. The Track A risk-parity core already carries a 63-day volatility target, so on that book the idea would only change a window.
<!-- edges -->
*related:* [IDEA-047](#idea-047) the binary stress gate this replaces with a continuous scale · [IDEA-048](#idea-048) the per-asset vol estimate, tested and failed · [IDEA-022](#idea-022) the forced de-leveraging flow that funds scaling this way create · [IDEA-012](#idea-012) a trailing window undersizes the buffer the scale relies on
*card:* tradable via `etf` · evidence `novel` · family `defensive_vol` · data `in_lake` · role `risk`
*sketch:* the 60/40 book's own realised variance over the last 21 sessions → multiply next month's weights by (its long-run median variance / that variance), capped at 1, the rest in cash; conditional mode on the 60/40 book, Sharpe at matched volatility against the unscaled book, monthly rebalance
*triage:* 2026-11-13 (triage goal, autopilot run 13 pm) · **closed at triage, no trial** · blocked by: none (power) · **Written prior (DX23).** (1) *Expected effect:* Moreira & Muir's appraisal ratio of 0.33 a year is for the equity market factor with leverage of up to several times in calm months; Harvey et al. (2018) find a smaller gain for a balanced equity-bond book than for equity alone, and Cederburg et al. (2020) none on average in real time. The sketch caps the scale at 1, which gives up the levered calm months, where much of the published gain is earned. Our estimate for the capped 60/40 form: an appraisal ratio of 0.10–0.20 a year over the unscaled book. (2) *Power:* about 21 years to the 2025-03-25 clock give $t \approx AR\sqrt{21} \approx 0.5$–$0.9$, and 1.5 at the paper's full levered strength. The bar: the card's variants (variance or volatility, the cap and its reference level, the book: 8) plus the family's earlier trials (12 declared on the 60/40 bond-leg gate, the three gates on the equity risk-parity book) make an honest `n_trials` of 23, and the family adjustment pads to that number, so the screen needs $p \le 0.067/23$, about $t \ge 2.8$. Chance of clearing it under 5% on our estimate and about 10% at full published strength. (3) *One-sign check:* not a return-direction score; the scale only takes risk down, so the comparison is Sharpe at matched volatility against the unscaled book, and equal weight is not the bar. (4) *Prior art:* the IDEA-047 comparator (trailing realised-vol gate cut too late), SCREEN-048 and SCREEN-036 (sizing refinements did not improve a book), WP-5.1 (a risk-reducing sleeve fails Sharpe-based gates by design). **Decision:** no trial. It stays on record as a risk-management rule (role `risk`): if the owner wants it judged on tail loss rather than Sharpe, that is a different pre-stated criterion and a new card.

**Statement.** A book's risk next month can be forecast from its risk last month; its return cannot be forecast nearly as well. So the return earned per unit of risk is lower after volatile months than after calm ones. Holding less of the book after a volatile month and the full book after a calm one should give a higher Sharpe ratio than holding it at constant weights, at the same average risk.
**Thesis.**
- *Economic rationale:* Volatility clusters, so last month's realised variance is a good forecast of next month's, while expected returns do not rise in step with variance over the same month. Risk carried through a volatile month is therefore paid less per unit, and a holder who takes risk down then, and back up in calm, keeps most of the return for less average risk.
- *What it earns:* **mispricing** — exposure held through high-volatility months is under-compensated, because most holders do not cut it: fixed-weight mandates rebalance into the falling asset, benchmarked managers cannot sit in cash, and slow-moving capital reprices risk over months rather than days. It persists because the rule sells after losses and buys back after calm, which is hard to hold to, and because the gain is small for a book that is already diversified.
- *When it fails:*
  - a sharp rebound right after a sell-off, when the scale is still low and the recovery is missed · proxy `bear_rebound`
  - a volatility spike that is over within days, so a monthly scale cuts risk after the loss and before nothing · proxy `vol_spike`
  - a slow loss in both legs without a variance spike, as when yields grind higher · proxy `rates_rising`
  - many funds scaling the same way, so their selling deepens the move the rule reacts to · not measurable: no series of aggregate volatility-targeting assets in the lake

**Mechanism — who pays, why it persists.** The payer is the fixed-weight holder who carries full risk through volatile months and is not paid more for it. Volatility is persistent because shocks to liquidity and leverage take weeks to clear; the equity premium over the next month does not rise by the same factor, because the investors who would demand it (those able to add risk in a spike) are few and often constrained at that moment. The scaled book earns the same premia with less time spent in the months where they are cheapest per unit of risk. The catch is in the same place: the months after a spike also hold the rebounds, so the gain depends on volatility staying high longer than prices take to recover.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | A clear channel (risk is forecastable, the reward for it is not) but no single named payer, and risk-based theories predict the opposite sign, so the published gain is still debated. |
| Durability | **3/5** | Published 2017 on 90 years of factor data; the gain holds for equity and credit risk, not for bonds or commodities, and real-time versions with costs are weaker. Volatility targeting is now widely run, which can crowd it. |
| Testability | **5/5** | Needs only daily returns of SPY and IEF (or any book already in the lake) and the conditional screen in `scale` mode; sample from 2003. |

**Evidence so far.** Published, not ours: Moreira & Muir (2017) scale the US market factor by the inverse of last month's realised variance and report an alpha of about 4.9% a year over the unscaled factor (appraisal ratio about 0.33, 1926–2015), with gains for most equity factors and currency carry. Harvey et al. (2018) find that volatility scaling raises the Sharpe ratio for equity and credit and for a balanced equity-bond portfolio, but not for bonds, currencies or commodities, and that it cuts tail losses everywhere. Cederburg, O'Doherty, Wang & Yan (2020) find that real-time versions across 103 equity strategies do not beat the unscaled ones systematically out of sample. Ours: the trailing realised-vol stress gate on the equity risk-parity book (comparator of [IDEA-047](#idea-047), 2026-10-25) FAIL — a binary gate judged on crisis months, cut too late; the two-speed vol re-sizing of each asset in the Track A core ([IDEA-048](#idea-048), SCREEN-048) FAIL. Neither is this test (one continuous scale on a whole fixed-weight book, judged on Sharpe at matched volatility). Power, stated before any prior is written: at the paper's full strength, an appraisal ratio of 0.33 a year gives $t \approx 0.33\sqrt{21} \approx 1.5$ on the 2004–2025 sample; at half strength it is below 1, so the written prior may well close this without a trial.

**To test later.** One conditional screen in `scale` mode on the 60/40 book to the 2025-03-25 clock. Choices that each count as a variant: variance or volatility in the denominator, the 21-session window, the cap at 1 (no leverage) and its reference level, the book (60/40 or the equity sleeve). The family's earlier specs (the three gates on the equity risk-parity book, the gate on the 60/40 bond leg) count in the honest trial number.

---

<a id="idea-058"></a>
### IDEA-058 · negative-skew-is-paid-across-asset-classes

`signal` · **status: unvalidated** · **11/15**
*source:* platform lesson, 2026-11-13 ([VERDICT-016](../brain/VERDICTS.md#verdict-016): a cross-sectional idea is better tested where the names differ in their drivers, across asset classes; no signal built from the shape of each asset's own return distribution has been tested here) · Baltas & Salinas (2019), Fernandez-Perez, Frijns, Fuertes & Miffre (2018), Barberis & Huang (2008)
*applies to:* The 18 ETFs of the Track A core across five asset classes — equity (SPY, IWM, EFA, EEM, EWJ), rates (SHY, IEF, TLT), inflation (TIP), credit (LQD, HYG, EMB) and commodities (GLD, SLV, USO, CPER, DBA, GSG) — ranked against each other. In the literature: equity index, bond, currency and commodity futures.
<!-- edges -->
*related:* [IDEA-008](#idea-008) the other premium paid for an unpopular payoff shape, which could not be harvested long-only · [IDEA-003](#idea-003) the process rule this turns into a signal: the third moment is where the premium lives · [IDEA-056](#idea-056) the last own-history cross-sectional signal, tested on equity ETFs only · [IDEA-064](#idea-064) another own-history rank on the theme pool (nearness to the 52-week high), whose volume trace faces the same test · [IDEA-072](#idea-072) the same within-class ranking on the same six classes, with 12-1 momentum as the score (G43 scout power 0.205) · [IDEA-079](#idea-079) sells at-the-money variance on the S&P, not the skew across assets
*card:* tradable via `etf` · evidence `novel` · family `defensive_vol` · data `in_lake` · role `alpha`
*sketch:* minus the skewness of each ETF's daily log returns over the trailing 252 sessions → cross-sectional rank across the 18 Track A core ETFs; 21-session horizon, monthly rebalance
*eda:* 2026-11-30 · UP-21 pilot (DX42), descriptive only, no P7 look · [EDA folder](../studies/2026-11-30_eda_idea058_neg_skew/) · the ordering is stable and its own trait, but the pressure link (volume after up-jumps) and the returns link (same-window skew vs Sharpe) are refuted; card stays closed
*triage:* 2026-11-13 (triage goal, autopilot run 13 pm) · **ETF form closed at triage, no trial** · blocked by: a futures cross-section wide enough to sort within each asset class (UP-6) · **Written prior (DX23).** (1) *Expected effect:* the published premium is a sort *within* each asset class on futures, not a rank across classes: Baltas & Salinas (2019; 19 equity index, 9 bond, 9 currency, 24 commodity series, 1990–2017) report gross long-short Sharpe ratios of 0.39, 0.44, 0.00 and 0.57 (figures as reported in secondary summaries of the paper), and Fernandez-Perez et al. (2018) about 8% a year in commodities. By $SR \approx IC\sqrt{12N}$ these are a monthly IC of about 0.03 per class at full, in-sample, gross strength. Ranked across our 18 ETFs, where 36% of the rank's variance is the asset-class average (which the papers do not test), and after the usual fade outside the published sample, our estimate is an IC of 0.012–0.02; 0.03 only if the cross-class part pays as much as the within-class part and nothing has decayed. (2) *Power:* 214 rebalance dates from 2007-05 to the 2025-03-25 clock. Placebo scores with the skew rank's persistence (0.88 from one rebalance to the next) put the standard error of the mean rank IC on this set at 0.017, so the expected $t$ is 0.7–1.2, and 1.7 at full published strength. The bar: the card's own variants (window, raw or volatility-scaled returns, across names or within class: 8) plus the 7 of SCREEN-008 in family `defensive_vol` make an honest `n_trials` of 15, and the family adjustment pads to that number, so the screen needs $p \le 0.067/15$, about $t \ge 2.6$ (an IC of 0.045). Chance of clearing it about 5% on our estimate and under 20% at full published strength, before the baselines. (3) *One-sign check:* a cross-sectional rank, so the shared drift cancels; but the rank leans to equities (top third in 43% of rebalances) and away from rates (16%), so part of any IC would be the equity-over-bond return of the sample, which none of the three baselines removes. (4) *Prior art:* VERDICT-016 and SCREEN-053 (small ETF cross-sections leave a rank little room), IDEA-008 (the nearest premium on an unpopular payoff shape failed long-only), run 11 (check the signal alone first). **Signal-alone check (no forward return paired with the score):** the rank is *not* a fixed ordering of asset classes — a fixed per-asset effect is 12–14% of the rank's variance, the time-varying class average 36%, and the rank's autocorrelation falls from 0.87 at one rebalance to 0.19 at twelve; its overlap with the baselines' own scores is small (rank correlation 0.09 with 12-1 momentum, −0.19 with inverse volatility). So the card's fourth failure condition does not bite; the test fails on power, not on the signal. **Decision:** no trial on the ETF form. The card stays unvalidated for the form the papers test — a within-class sort on about 20 or more futures per class — which waits on UP-6. The conditional form (a skew tilt on the Track A core) stays its own later card and would face the same arithmetic. · **Theme-pool form, 2026-11-17 (autopilot run 18 pm; closed at triage, no trial).** Two things changed since the first triage: the theme pool (DX38, 104 ETFs plus cash) replaced the 18-ETF set as the core pool, and UP-6 put futures in the research engine. *Futures form:* the contract table has 10 commodity roots (energy 4, metals 3, grains 3), 4 equity index roots and 3 rate roots, all CME and from 2010-06; the papers sort about 20 or more series within each class, so the within-class futures form is still not testable here. *Theme-pool form, signal alone (no forward return paired with the score; 2007-05 to the 2025-03-25 clock):* 54 names at 2007-05, 89 by 2012, 101 by 2016, 95 on average over 215 monthly rebalances; 77 equity, 17 bond and 10 commodity ETFs. The rank is again not a fixed ordering: a fixed per-ETF effect is 13% of the rank's variance and the time-varying asset-class average only 8%; autocorrelation 0.89 at one rebalance and 0.16 at twelve; equity ETFs fill 76% of the top third (their share of names is 74%); rank correlation 0.08 with 12-1 momentum and 0.14 with inverse volatility. Most of the cross-section is now a sort *within* equities (countries, sectors, themes), which is closer to the papers' within-class design. *Prior (DX23):* (1) expected rank IC 0.012–0.02 as before (published within-class strength about 0.026 for equity index futures, Baltas & Salinas' Sharpe 0.39 on 19 series by $IC \approx SR/\sqrt{12N}$, less the usual fade and the long-only shortfall). (2) *Power:* a placebo (random scores with the rank's persistence, paired with the real forward returns of the same ETFs so that their correlation is kept) puts the standard error of the mean rank IC at 0.0079, so the expected $t$ is 1.5–2.5 (central 2.0) and 3.3 at full published strength. The bar: the card's 8 variants on each of two universes (18-ETF set and theme pool, both considered) plus SCREEN-008's 7 in family `defensive_vol` make an honest `n_trials` of 23, so $p \le 0.067/23$, about $t \ge 3.0$ (IC 0.024). Chance of clearing about 15% on our estimate and about 60% at full published strength, before the baselines. (3) *One-sign check:* cross-sectional, drift cancels; the equity tilt of the rank matches the equity share of names. (4) *Prior art:* as above, plus the 2026-11-13 triage on the 18-ETF set. **Decision:** no trial — most likely to fail even if the thesis holds at our estimated strength; the breadth gain of the theme pool (standard error 0.017 → 0.008) is eaten by the doubled variant count. Lesson for later cards: on the theme pool a monthly rank IC has a standard error of about 0.008, so a first single-variant spec needs IC about 0.012 for $t$ 1.5. blocked by: dataset: futures chains for 20 or more series per asset class beyond CME, from about 1990 (paid, vendor not known) — would let us test the published within-class form · **lead power (2026-12-01, autopilot run 25 pm, plan G1; `python -m alpha_research.lead power`, UP-8 screen table):** test `screen`, universe `theme104` (a skew rank across the theme pool's ETFs, the widest form), scope `cross_sectional`, IC 0.015 (the card's own written prior: Baltas & Salinas 2019 and Fernandez-Perez et al. 2018 at about 0.03 per class in-sample, faded and diluted across classes), n_trials 15 → **0.34**, overstated (the table stops at 7 trials); futures form on `track_a` at the full published 0.03 → 0.35, same caveat · call: **close** — not on power but on the EDA (2026-11-30): its pressure and returns links were refuted, so the number rests on an effect our data did not show

**Statement.** Across asset classes, the assets whose recent returns were most negatively skewed (small steady gains, occasional sharp drops) go on to earn more than the assets whose returns were most positively skewed (occasional sharp jumps). Ranking a multi-asset set by minus its realised skewness should therefore rank next month's returns.
**Thesis.**
- *Economic rationale:* Investors pay up for payoffs that can jump (the lottery preference) and want to be paid for holding assets that can drop suddenly, so positively skewed assets are priced to earn less and negatively skewed ones more. Across asset classes the gap is not competed away, because most capital is run by asset-class mandate and does not compare the payoff shape of copper with that of high-yield credit.
- *What it earns:* **both** — a risk premium on the negatively skewed side (the holder bears sudden-drop risk and is paid by investors who shed it, such as hedgers and holders with drawdown limits), and a mispricing on the positively skewed side (lottery-seeking buyers overpay for jump potential, so those assets are over-priced; a long-only book can only avoid them, not short them).
- *When it fails:*
  - the drop risk is realised: negatively skewed assets fall together in a market-wide crash · proxy `equity_bear`
  - a volatility shock under way, when one extreme day sets the trailing skewness and the ranking is noise · proxy `vol_spike`
  - the effect was published and is now traded away · proxy `post_2021`
  - the ranking only re-sorts asset classes by a fixed trait, so the return is a static allocation and not a skew premium · not measurable: a property of the signal, to be checked on the signal alone before a trial

**Mechanism — who pays, why it persists.** Two payers. Buyers who like a small chance of a large gain (retail in silver or oil after a run, tactical buyers of whatever has just jumped) overpay for positively skewed assets. Holders who cannot sit through a sudden drop (drawdown-limited funds, hedgers) underpay for negatively skewed ones. The spread survives because realised skewness is a noisy estimate, because the long side loses most exactly in crashes, and because few mandates span asset classes. On ETFs the short side is closed, so the test is whether tilting a long-only multi-asset book away from the lottery-like names and toward the unloved ones ranks returns at all.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | Both sides are named and the theory (lottery preference, compensation for drop risk) predicts the sign; the weak point is that skewness also proxies for carry and crash exposure. |
| Durability | **3/5** | Published 2018–2019 on samples from the late 1980s; a behavioural preference is slow to change, but the factor is small and there is little evidence after publication. |
| Testability | **4/5** | All 18 ETFs are in the lake and the core pool and the score needs only daily returns; but 18 names in five clusters leave a modest cross-section, and the full set starts only in 2012 (CPER). |

**Evidence so far.** Published, not ours: Fernandez-Perez, Frijns, Fuertes & Miffre (2018) sort commodity futures on realised skewness and report about 8% a year for buying the most negatively skewed and selling the most positively skewed, not explained by momentum, carry or basis factors. Baltas & Salinas (2019) build the same factor across equity index, government bond, currency and commodity futures and find a premium that value, momentum and carry do not span. Barberis & Huang (2008) give the lottery-preference pricing argument. Ours: nothing tested. The nearest results are [IDEA-008](#idea-008) (low beta across equity ETFs, FAIL: the premium needed shorts and leverage) and [VERDICT-016](../brain/VERDICTS.md#verdict-016) (no slow signal ranks the 12 equity ETFs, so this card uses the multi-asset set). The published premia are long-short on futures; the long-only ETF form keeps at most the long leg, which the written prior must size honestly.

**To test later.** One quick screen to the 2025-03-25 clock on the 18-ETF set. Before it, on the signal alone: how often each asset class sits at the top or bottom of the rank (a fixed ordering would make this a static allocation). Choices that each count as a variant: the 252-session window, raw returns or returns scaled by each ETF's volatility, ranking across all names or within asset class. The conditional form (a skew tilt on the Track A risk-parity core) would be its own card.

---

<a id="idea-059"></a>
### IDEA-059 · lagging-index-catches-up-to-its-twin

`signal` · **status: unvalidated** · **9/15**
*source:* research brief, 2026-11-13
*applies to:* Pairs of US equity indices whose daily returns move together (correlation 0.8–0.9): Nasdaq-100 against S&P 500, Russell 2000 against S&P 500, Nasdaq-100 against Russell 2000. Traded as an index-futures spread (NQ, ES, RTY; both legs, beta-matched) or, long-only, as a tilt between QQQ, SPY and IWM.
<!-- edges -->
*related:* [IDEA-052](#idea-052) the market-wide version: paid to buy after forced selling, tested and failed · [IDEA-022](#idea-022) the forced flow that would have to cause the lag · [IDEA-076](#idea-076) one of the forced-flow calendars named here, option expiration (with the quarterly index rebalance), read on the ETFs over time rather than as the index pair
*card:* tradable via `futures` · evidence `novel` · family `flow_positioning` · data `reachable` · role `alpha`
*sketch:* 21-session log return of index A minus that of index B, z-scored on its own trailing 504 sessions → long the laggard and short the leader (beta-matched futures spread) when |z| ≥ 1, held up to 21 sessions; primary horizon 21
*triage:* 2026-11-13 (interactive research walkthrough with the owner) · **closed at triage, no trial** · blocked by: none (power and prior) · **Written prior (DX23).** (1) *Expected effect:* the published one-month reversal is a single-stock effect (Jegadeesh 1990, Lehmann 1990) read as the return to liquidity provision (Campbell, Grossman & Wang 1993; Nagel 2012); at the level of industries and styles the same literature finds one-month *continuation*, not reversal (Moskowitz & Grinblatt 1999), and the stock-level reversal sits almost entirely in the within-industry part (Da, Liu & Schaumburg 2014; Hameed & Mian 2015). An index pair is an industry or style spread, so the thesis has to beat that evidence. If true, our estimate is a first-order monthly reversal of the spread of 0.05 (half the size of single-stock reversal), 0.10 at most; a figure in the research brief is a ceiling only, gross and in-sample, on a sample where the Nasdaq leg also out-drifted the S&P. (2) *Power:* on the signal alone, |z| ≥ 1 fires on about 30% of days per pair (about 15% each side), in 120–150 independent episodes per pair from 2001/2002 to the 2025-03-25 clock (runs of trigger days more than 21 sessions apart); the average trigger lags by about 1.5 standard deviations of the 21-session spread. Expected $t \approx \rho \times 1.5 \times \sqrt{N}$: 0.8 at $\rho = 0.05$, 1.7 at $\rho = 0.10$; |z| ≥ 2 gives the same (fewer events, larger lags). The futures form has 15 years (2010 on; RTY 2017), so $t$ is about 20% lower. The bar: the variants considered (three pairs × four trigger forms — continuous, 1, 1.5, 2 — × ETF tilt or futures spread = 24) make an honest `n_trials` of 24, so the screen needs $p \le 0.067/24$, about $t \ge 2.8$. Chance of clearing it about 1% at $\rho = 0.05$ and 15% at $\rho = 0.10$, before the probability that the effect exists at index level at all, which the literature puts well below one half. (3) *One-sign check:* the pair score is two-sided and balanced (the Nasdaq leg lags on 14% of days, the S&P leg on 15%); but the long-only ETF tilt would buy the higher-drift leg when it lags, so its baseline is "always hold the Nasdaq leg", not equal weight (the asymmetry in the brief — the Nasdaq leg catches up, the S&P leg does not — is what that drift would produce). (4) *Prior art:* [IDEA-052](#idea-052) / SCREEN-052 (paid liquidity provision after market-wide forced selling, FAIL, IC 0.076 vs equal weight), [VERDICT-014](../brain/VERDICTS.md#verdict-014) (long-only scores inherit drift), [VERDICT-016](../brain/VERDICTS.md#verdict-016) (US equity style spreads leave a signal little room). **Signal-alone check:** the triggers are spread evenly, two to five episodes a year per side, not concentrated in moments of identifiable forced selling; many of the largest (|z| ≥ 2) start in information events — the 2008 crisis, the 2022 rate shock for the Nasdaq leg, the March 2023 regional-bank failures for the Russell leg — and only a few in forced-selling moments (March 2020), which leans to the information reading, not the pressure reading. **Data:** QQQ is not in the verified lake (XLK is, but is not in the tradable list); SPY and IWM are; NQ, ES and RTY daily settles are verified from 2010 (RTY 2017) but the screen has no loader for futures prices. **Process note:** during the signal-alone check the lag-21 autocorrelation of the z-score was printed, which is in effect the in-sample one-month reversal itself: +0.01 for Nasdaq–S&P, −0.11 for Russell–S&P, −0.06 for Nasdaq–Russell (negative = reversal). It was seen after the prior above was set from the literature and does not change the decision (even −0.11 gives $t \approx 1.8$ against a bar of 2.8), but any later test of the Russell–S&P pair on 2002–2025 is contaminated; only data after the 2025-03-25 clock or another market would be clean. **Decision:** no trial. Reopen only as a new card keyed to an identified forced flow (index reconstitution or leveraged-ETF rebalancing days) rather than to the size of the lag. · **lead power (2026-12-01, autopilot run 25 pm, plan G1; `python -m alpha_research.lead power`, UP-8 screen table):** test `screen`, universe `equity12` (three index-pair spreads), scope `time_series`, IC 0.05 (the card's written prior: half of single-stock one-month reversal, Jegadeesh 1990, Lehmann 1990), n_trials 24 → **0.025**, overstated (the table stops at 7 trials) · **waits for DX50** (owner 2026-12-01: time-series screens will be judged against the baselines by spanning alpha; the current table gives time-series tests almost no chance, so this number will change) · call: **keep**

**Statement.** When one of two highly correlated equity indices lags the other by an unusually large amount over a month, the laggard tends to recover part of the gap over the following month. Long the laggard, short the leader, should earn a positive return in the month after an extreme lag.
**Thesis.**
- *Economic rationale:* A large one-month gap between two indices that normally move together can be opened by selling that does not care about price — redemptions from a theme or style fund, leveraged and volatility-targeting funds cutting one exposure, an index reweighting — rather than by news; whoever buys the laggard and sells the leader provides the liquidity and is paid when the pressure fades.
- *What it earns:* **both** — a mispricing (the laggard is under-priced by price-insensitive sellers, and the gap survives because the convergence date is uncertain and relative-value capital is limited) and a risk premium (the provider bears the risk that the lag is a regime break that never closes, a fat left tail such as the Nasdaq's two-year underperformance from 2000).
- *When it fails:*
  - the lag is news, not pressure, as when a rate shock reprices long-duration growth stocks against the rest · proxy `rates_rising`
  - a market-wide crash, when the laggard's higher beta keeps it falling and the spread widens instead · proxy `equity_bear`
  - a structural break in one index's earnings (a sector bust) that the trailing z-score treats as a temporary gap · not measurable: no series separating information from flow in the lake

**Mechanism — who pays, why it persists.** The payer would be the price-insensitive seller of one index: a fund meeting redemptions in a theme, a leveraged or volatility-targeting product cutting exposure, an index or mandate rebalance. The provider is a relative-value desk that holds the spread until the pressure fades. It would persist because the spread can keep widening for months when the lag is fundamental, so the provider carries a crash-shaped tail and needs capital that can wait. The weak link is the first one: the four index products involved are the most liquid instruments in the world, so a month-long gap built by flows alone is hard to sustain, and the literature finds that industry- and style-level gaps continue rather than reverse.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | A plausible paid-liquidity story with candidate forced sellers, but none is identified at index level, and the published evidence at this level points the other way (continuation). |
| Durability | **3/5** | Pairs-style reversion profits have declined since publication (Gatev, Goetzmann & Rouwenhorst 2006; Do & Faff 2010); index relative-value capital is plentiful. |
| Testability | **3/5** | SPY and IWM are in the lake; QQQ is a free source not yet ingested and verified; NQ/ES/RTY settles are verified from 2010 but the screen cannot load futures prices yet. |

**Evidence so far.** Published, not ours: single-stock one-month reversal (Jegadeesh 1990; Lehmann 1990), explained as liquidity provision (Campbell, Grossman & Wang 1993; Nagel 2012, profits rise with VIX); price pressure from index reweighting that reverses (Greenwood 2005). Against it at this level: industry momentum is strongest at the one-month lag (Moskowitz & Grinblatt 1999); stock reversal is a within-industry effect (Da, Liu & Schaumburg 2014; Hameed & Mian 2015); pairs divergences driven by news do not converge (Engelberg, Gao & Jagannathan 2009); style investing predicts short-run continuation and long-run reversal (Barberis & Shleifer 2003). Ours: the market-wide forced-selling version failed ([IDEA-052](#idea-052), SCREEN-052); this card closed at triage on power.

**To test later.** Only as a different object: the spread around identified forced-flow dates (index reconstitutions, special rebalances, estimated leveraged-ETF rebalancing on large days), with QQQ ingested and verified first or a futures-price loader for NQ/ES/RTY; tested out of sample or in another index pair, never on the Russell–S&P pair over 2002–2025 (seen, see the process note).
*data needs:* 2026-11-13 (DX37) · the forced-selling form ("does a lag caused by identified price-insensitive selling close?") is a different test and is **not carded yet**; it would be blocked by:
  - dataset: index reconstitution and special-rebalance dates for the Russell indices and the Nasdaq-100 (free, index providers' public announcements) — marks the days index funds must trade, so a lag can be tied to a known forced flow
  - dataset: QQQ daily bars, ingested and verified (free, yfinance) — the Nasdaq leg on the ETF side, which the verified lake does not hold
  - dataset: daily shares-outstanding history of the leveraged and inverse ETFs on these indices — TQQQ/SQQQ, UPRO/SPXU, TNA/TZA (paid, vendor not chosen; price not checked) — sizes the end-of-day rebalancing these funds must do each day, the most frequent forced flow on these indices
  - dataset: weekly fund flows of technology and small-cap style funds (paid, e.g. EPFR; price not checked) — shows whether a lag came with redemptions, i.e. pressure rather than news
  - (not a dataset) a futures-price loader for NQ/ES/RTY in the signal bundle, for the two-sided spread form

---

<a id="idea-060"></a>
### IDEA-060 · contango-makes-the-commodity-holder-the-payer

`regime` · **status: unvalidated** · **12/15**
*source:* research brief, 2026-11-13 · Gorton, Hayashi & Rouwenhorst (2013), Erb & Harvey (2006), Fama & French (1987), Koijen, Moskowitz, Pedersen & Vrugt (2018); against: Bessembinder (2018)
*applies to:* The futures-backed commodity holdings of a long-only multi-asset book whose underlying curve carries a scarcity read: crude oil (USO, and GSG, which is mostly energy) and, more weakly, copper (CPER). Not gold or silver, whose curves are the interest rate. In the literature: single-commodity futures positions and long-only commodity indices.
<!-- edges -->
*related:* [IDEA-053](#idea-053) the cross-sectional form of the same carry, tested on five ETFs and failed · [IDEA-049](#idea-049) the same carry read on the Treasury curve · [IDEA-061](#idea-061) who pays in backwardation, read from positions instead of the curve · [IDEA-063](#idea-063) a state that gates one sleeve of a book, on the bond sleeve · [IDEA-065](#idea-065) the change along the same curve, ranked across commodities · [IDEA-067](#idea-067) the curve's level ranked across roots rather than used as a gate · [IDEA-073](#idea-073) the hedger side of the same markets read from COT positions, ranked across ETFs
*study:* [2026-11-17_crude_curve_sign_replication](../studies/2026-11-17_crude_curve_sign_replication/README.md)
*card:* tradable via `etf` · evidence `novel` · family `carry` · data `in_lake` · role `conditioner`
*sketch:* sign of the CME crude curve's one-year slope (front contract against the furthest within a year; lake `futures_curve`, field `slope`) at each month-end → the energy holdings of a multi-asset book (USO, GSG): keep them at book weight while the curve is backwardated, move their weight to the short Treasury leg (SHY) while it is in contango; conditional mode on the Track A risk-parity core, Sharpe at matched vol and crisis-month loss against the ungated book
*triage:* 2026-11-14 (cards goal, autopilot run 14 am; the written prior is still owed) · **waiting on dataset** · blocked by: dataset: NYMEX crude oil futures settlement prices for the first four contracts, daily, from the 1980s (free, EIA; start date to be confirmed at ingest) — would let us check, as a replication on about 40 years instead of 15, whether the sign of the crude curve separates the months in which a rolled long position earned from the months in which it paid, before any trial is spent on the gate; dataset: the same four-contract history for heating oil, gasoline and natural gas (free, EIA) — the rest of the energy share of GSG · **Signal alone (2010-06 to 2025-03-25, no return paired with the state):** the crude one-year slope was backwardated at 52% of month-ends and changed sign 13 times, so the lake holds about seven spells of each state; the state repeats from one month-end to the next with a correlation of 0.85. The front-to-next pair is noisier (39% backwardated, 21 changes). Copper was backwardated at 11% of month-ends with 26 changes (short, scattered spells); gold never and silver at 1%. So in the lake the gate is, in practice, a crude-oil gate with about seven independent episodes — too few to carry a trial on their own, which is why the replication on the longer history comes first. · **Source check, 2026-11-15 (data goal, autopilot run 15 am; nothing ingested yet, no return paired with any state):** the EIA files are free and need no key, but EIA stopped publishing these series: every one ends on 2024-04-05, so this is a frozen history, not a live source. Crude contract 1 runs from 1983-04-04 and contracts 2 to 4 from 1985-01-02 (about 10,200 and 9,550 sessions); natural gas contracts 1 to 4 from 1994-01; heating oil contract 1 from 1980-01 with thin early years (90 gaps of more than five days) and contract 4 from 1994; RBOB gasoline from 2005-10. On a scratch sample of nine of the sixteen files, checked against the owner-signed CME chain in the lake over 2010-06 to 2024-04: EIA's contract k is the chain's k-th nearest contract; crude agrees to the cent on 99.94% to 100% of about 3,470 common sessions; natural gas agrees once EIA's two-decimal rounding of its earlier years is allowed for; the five crude settlements already held as known answers (2020-04-16 to 04-21, including −37.63, and the 2008-07-03 record of 145.29) are reproduced. Two things the verifier must report: EIA carries rows on a few exchange holidays (for example 2018-01-01, 2018-01-15, 2018-02-19), and it lacks about 21 to 28 sessions the chain has. So the replication sample is 1983-04 to 2024-04 for crude: about 41 years, against 15 in the lake. The ingest and its verifier are the next step of the same goal. · **Ingested and verified, 2026-11-16 (data goal, autopilot run 17 pm; no return paired with any curve state):** all sixteen EIA files are in the lake as `eia/futures_chain/nymex_energy_nearby/1d` (121,719 rows, 1980-01-02 to 2024-04-05). Verification under the SOP: **WARN, no FAIL**, with the thresholds fixed on 2026-11-15. The five known crude settlements are reproduced; against the owner-signed CME chain over 2010-06 to 2024-04 crude contract 1 agrees on 99.94% of 3,466 common sessions and every other crude and natural-gas series on 100%; EIA has 16 to 24 dates per series that the chain does not have and lacks 21 to 28 that it has (both under 1%). Listed as warnings: 316 gaps of more than five days, 261 of them in heating oil's thin years; 24 daily moves above 25% (January 1991, April 2020, natural-gas winters); heating oil and gasoline have no second source; the source is frozen. Heating oil contracts 2 and 4 start in 1994, not 1980. The data field is now `in_lake` and Testability is re-scored from 3 to 4 (total 11 to 12), as the card rules require when a dataset is verified; the dataset awaits the owner's sign-off, so anything built on it is PROVISIONAL until then. The `blocked by: dataset` items above are met. Next, still without a trial: the replication study on the crude history, then the written prior.
*triage:* 2026-11-18 (replication goal, autopilot run 19 pm; no trial) · **replicated on 40 years of crude, card stays unvalidated** · the [EIA replication study](../studies/2026-11-17_crude_curve_sign_replication/FINDINGS_LOG.md), design committed before it ran: after a backwardated month-end a rolled long crude position earned 2.5% a month more than after contango (NW t 3.15 on the front pair, 2.75 on contract 1 against 4; 470 months, 1985–2024, gross, 8 variants); the spot proxy does not differ by state, so the gap is the roll the curve shows in advance; the continuous slope predicts nothing (t 0.1–0.4) because prices fall after deep backwardation (t −2.7, the first failure condition); 2010–2024 alone gives 1.1% a month, t 0.8. For the next trial: the prior for the ETF form starts from the 2010–2024 figure, the crude 1985–2024 sample is now seen and its 8 variants count in `n_trials`, and the untouched checks are the EIA heating-oil and gasoline histories and the UP-6 commodity roots.

**Statement.** A long-only investor who holds a commodity through rolled futures is on the paying side of the roll while the curve is in contango and on the receiving side while it is backwardated. A book that holds its energy commodities only while the crude curve is backwardated, and parks that weight in short Treasuries otherwise, should earn a higher risk-adjusted return than the same book holding them all the time.
**Thesis.**
- *Economic rationale:* When stocks of a storable commodity are plentiful, someone has to store and finance them, and the futures curve rises with maturity by about that cost; the holder of a rolled long position sells the cheaper near contract and buys the dearer far one each month, so the cost of carrying the inventory is passed to them. When stocks are scarce, users who need the commodity now bid the near price above the far one and producers still sell forward to hedge, so the same roll pays the holder. The buyer of a commodity ETF for diversification or inflation protection holds it whatever the curve says, which is why the cost is not competed away.
- *What it earns:* **risk premium** — in backwardation the holder is paid by hedging producers and by users short of inventory for bearing the risk that the scarcity ends in a glut; the gate's gain in contango is not a premium earned but a cost avoided, the storage and financing bill that the always-invested holder pays to whoever owns the inventory.
- *When it fails:*
  - a demand collapse ends the scarcity while the gate is invested, and a backwardated curve falls hardest (2008, 2014) · proxy `equity_bear`
  - a dollar rally pushes dollar-priced commodities down whatever the curve says · proxy `dollar_rally`
  - a supply shock lifts the spot price while the curve is still in contango, so the gate sits out the rally and the inflation hedge is missing when it is needed · not measurable: no supply-shock series in the lake
  - the contango is a forecast of rising spot prices rather than a storage cost, so the holder is made whole by the price rise and there is no cost to avoid · not measurable: no inventory data in the lake to separate the two

**Mechanism — who pays, why it persists.** Two groups pay. In contango it is the always-invested allocator: index and ETF holders who own commodities for what they do to a portfolio, not for the curve, and who roll on a published schedule; the receiver is whoever stores the physical commodity and sells it forward. In backwardation it is the producer who hedges and the user who must have the commodity now; the receiver is the long futures holder. It persists because storage capacity is finite, because hedging is done for business reasons, and because the premium in backwardation is pay for a real risk: scarce markets fall hardest when demand breaks. The strongest objection is that the slope of the curve is partly a forecast of the spot price (Fama & French 1987), so a contango need not cost the holder anything; Bessembinder (2018) argues the roll itself is not a return at all. The evidence that the slope also carries a premium is Gorton, Hayashi & Rouwenhorst (2013), who tie it to inventory levels.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | Named payers on both sides and a storage-theory link from inventories to the curve. Not 5: part of the slope is an expected price change, and the ETF's own roll schedule differs from the slope the gate reads. |
| Durability | **4/5** | Storage costs and hedging needs are structural and the horizon is months to years; known since the 1930s and still present in the published samples. |
| Testability | **4/5** | Re-scored 2026-11-16 from 3 after the longer history was ingested and verified (WARN, no FAIL): crude contracts 1 to 4 from the 1980s are in the lake beside the 2010 curve and all the ETFs, so the replication no longer waits on data. Not 5: the history is frozen at 2024-04-05 and awaits the owner's sign-off, the ETF era still holds only about seven spells of each crude state, and inventories are not observed. |

**Evidence so far.** Published, not ours: Erb & Harvey (2006) find that the long-run return of a commodity futures position lines up with its average roll, not with the spot price change; Gorton, Hayashi & Rouwenhorst (2013) find that low inventories go with backwardation and with higher later futures returns; Koijen, Moskowitz, Pedersen & Vrugt (2018) find that carry predicts returns in the time series of each asset as well as across assets, commodities included. Figures are left to the written prior, to be read from the papers. Ours: the cross-sectional form on five ETFs failed ([IDEA-053](#idea-053), SCREEN-053; see its triage note for why the rank had little to measure). Two earlier refinements of the same book's sizing did not improve it (SCREEN-036, SCREEN-048), and the energy holdings are a small share of a risk-parity book's risk, so even a real effect moves the book's Sharpe ratio little; the written prior must size that honestly.

**To test later.** First, without a trial: a replication on the longer free crude history — does the month-end sign of the curve separate the following month's return of a rolled front position — registered as a study, with every variant it looks at counted in the `n_trials` of any later spec. Then, if it holds, one conditional screen to the 2025-03-25 clock. Choices that each count as a variant: the one-year slope or the front pair; crude alone or each holding on its own curve; a sign rule or a threshold; where the gated weight goes. IDEA-053's 8 trials in family `carry` count as well.

---

<a id="idea-061"></a>
### IDEA-061 · short-hedgers-pay-the-speculator

`signal` · **status: unvalidated** · **12/15**
*source:* research brief, 2026-11-12 · Keynes (1930), Hicks (1939), de Roon, Nijman & Veld (2000), Basu & Miffre (2013); against: Gorton, Hayashi & Rouwenhorst (2013)
*applies to:* Commodity futures, sorted against each other by how heavily their hedgers lean to one side: in the lake, the 10 CME commodity roots of the UP-6 contract table (crude, natural gas, heating oil, gasoline, gold, silver, copper, corn, soybeans, wheat) and the commodity ETFs of the theme pool that hold them. In the literature: 25 to 30 commodity futures, 1990s to 2010s.
<!-- edges -->
*related:* [IDEA-060](#idea-060) the same payer, read from the curve instead of from positions · [IDEA-053](#idea-053) the curve-carry rank this sort is meant to explain · [IDEA-065](#idea-065) the contract-month demand that speculators must clear, read from returns · [IDEA-073](#idea-073) the same payer ranked across 14 commodity and Treasury ETFs, with the COT data ingested (G61)
*card:* tradable via `futures` · evidence `novel` · family `carry` · data `reachable` · role `alpha`
*sketch:* hedging pressure = commercial (producer and merchant) short minus long open interest over their total, from the weekly CFTC Commitments of Traders report, dated at its Friday release; trailing 52-week average; rank across the commodity roots, long the most net-short-hedged; 21-session horizon, monthly rebalance
*triage:* 2026-11-17 (cards goal, autopilot run 18 pm; written before any data was pulled, no return looked at) · **closed at triage, no trial** · blocked by: dataset: CFTC Commitments of Traders, legacy and disaggregated futures-only reports, weekly from 1986 (free, CFTC) — would give the hedger's position for each root; dataset: daily futures chains for 25 or more commodities from about 1990, including ICE softs and energy and LME-style metals (paid, vendor not known) — would give the cross-section the published sort needs · **Written prior (DX23).** (1) *Expected effect:* the published long-short sorts on hedging pressure earn a Sharpe ratio of roughly 0.5 to 0.8 on 25 to 30 commodities before the papers' end dates (Basu & Miffre 2013; figures as we recall them, to be read from the paper before any spec). By $IC \approx SR/\sqrt{12N}$ that is a monthly rank IC of about 0.03 at full, in-sample, gross strength. Gorton, Hayashi & Rouwenhorst (2013) find that positions add little once inventories are known, and almost all of our sample (2010-06 onward) lies after the publication date, so our estimate is 0.01–0.02. (2) *Power:* 10 commodity roots and about 178 monthly rebalances to the 2025-03-25 clock; with ten names the cross-sectional rank IC has a standard error near $1/\sqrt{9}$ per date, so the mean has a standard error of about 0.025 (more, since the four energy roots move together). Expected $t$ 0.4–0.8, and 1.3 at full published strength. The bar: IDEA-053's 8 trials in family `carry` plus this card's own variants (commercials or managed money as the side read, level or change of the pressure: 4) make an honest `n_trials` of 12, about $t \ge 2.8$. Chance of clearing under 5% even at full strength. (3) *One-sign check:* cross-sectional, so the shared commodity drift cancels; on a long-only ETF form the short leg is lost and only ten commodity ETFs remain, which is no better. (4) *Prior art:* SCREEN-053 and its triage note (five commodity ETFs leave a rank nothing to measure; gold and silver curves are the interest rate), VERDICT-016 (small cross-sections), [IDEA-060](#idea-060) (the time-series form of the same payer, waiting on its replication). **Decision:** no trial and no ingest now: the free COT data alone would not lift the test above the bar; the binding gap is breadth across commodities. If a wider futures dataset is ever bought, this card and IDEA-058's futures form share it. · **lead power (2026-12-01, autopilot run 25 pm, plan G1; `python -m alpha_research.lead power`, UP-8 screen table):** test `screen`, universe `equity12` (the 10 commodity roots in the lake, nearest studied breadth), scope `cross_sectional`, IC 0.015 (the card's written prior: Basu & Miffre 2013 at about 0.03 in-sample, faded for a sample almost entirely after publication), n_trials 12 → **0.115**, overstated (the table stops at 7 trials) · call: **close** (below 0.20; the binding gap is breadth across commodities, as the triage says)

**Statement.** In commodity futures the side that must hedge pays the side that need not. When producers and merchants are heavily net short (they are selling their future output forward), the long side earns a premium; when consumers are the heavier hedgers, the short side does. Sorting commodities by how one-sided their hedgers are should therefore rank their next futures returns.
**Thesis.**
- *Economic rationale:* A producer who has to lock in the price of next season's output sells futures whatever the expected return, because the business cannot carry the price risk; a speculator takes the other side only if paid. The more one-sided the hedging demand is in a market, the larger the payment, so the futures price is set below the expected future spot price by more in the markets where hedgers lean hardest.
- *What it earns:* **risk premium** — the speculator bears the price risk the hedger sheds and is paid by the hedger, in the form of a futures price below the expected spot; the size of the payment moves with how much hedging has to be absorbed.
- *When it fails:*
  - a demand collapse sends all commodities down together and the long side of the sort loses with the rest · proxy `equity_bear`
  - a dollar rally lowers dollar-priced commodities whatever the hedging balance · proxy `dollar_rally`
  - the premium is published and speculative capital (index funds, managed money) grows until the hedgers' demand is absorbed cheaply · proxy `post_2021`
  - the commercial category mixes hedgers with swap dealers who lay off index investors' longs, so the measured pressure is not the hedgers' · not measurable: the legacy report does not split them before 2006

**Mechanism — who pays, why it persists.** The payer is the commercial hedger: a miner, farmer or refiner with output to sell, or a manufacturer with input to buy, whose lender or board requires the price to be fixed. The receiver is whoever holds the other side and carries the price risk. It persists because the hedgers' need comes from their balance sheets, not from a forecast, and because the capital willing to take the other side is limited and leaves in crashes. Its weak point is that the same scarcity that drives backwardation also drives hedging, so part of the sort may be the curve carry already tested in [IDEA-053](#idea-053).

| | | |
|---|:--:|---|
| Economic rationale | **5/5** | Names a counterparty who must trade (the commercial hedger, for business reasons) and the risk that is paid for; the oldest account of a futures premium. |
| Durability | **4/5** | Hedging needs are structural; but speculative capital has grown since the papers' samples, which can shrink the payment. |
| Testability | **3/5** | Positions are free (CFTC) but not in the lake and need a connector; the price side has only 10 commodity roots from 2010, against 25 to 30 in the papers. |

**Evidence so far.** Published, not ours: Keynes (1930) and Hicks (1939) give the normal-backwardation argument; de Roon, Nijman & Veld (2000) find that hedging pressure moves futures risk premia across 20 markets; Basu & Miffre (2013) build long-short hedging-pressure factors on commodity futures and find a premium separate from momentum and the curve; Gorton, Hayashi & Rouwenhorst (2013) find positions add little once inventories are known. Ours: nothing tested. The nearest results are SCREEN-053 (the curve-carry rank on five commodity ETFs, FAIL) and [IDEA-060](#idea-060) (the time-series form, awaiting its replication).

**To test later.** Only if a futures dataset of 25 or more commodities is bought: ingest CFTC COT (free) with release-date timing, then one quick screen of the hedging-pressure rank to the 2025-03-25 clock, with the curve carry of [IDEA-053](#idea-053) as a baseline so the sort has to add something beyond the basis.

---

<a id="idea-062"></a>
### IDEA-062 · long-run-losers-recover-across-markets

`signal` · **status: screened-fail** · **12/15**
*source:* research brief, 2026-10-25 · De Bondt & Thaler (1985), Richards (1997), Balvers, Wu & Gilliland (2000), Asness, Moskowitz & Pedersen (2013)
*applies to:* Whole national equity markets ranked against each other on their own long-run past return: in the lake, the single-country equity ETFs of the theme pool plus SPY for the US (22 markets; 13 with five years of history by 2001, all 22 by 2020). In the literature: 16 to 18 developed-market indices, 1970s to 1990s.
<!-- edges -->
*related:* [IDEA-056](#idea-056) another signal built from each market's own return history, ranked across markets (FAIL on the 12 core equity ETFs) · [IDEA-055](#idea-055) the last cross-market rank, on oil exposure (FAIL) · [IDEA-064](#idea-064) another rank of whole equity markets on their own price history, at the one-year horizon (nearness to the 52-week high)
*card:* tradable via `etf` · evidence `documented` · family `value` · data `in_lake` · role `alpha`
*sketch:* each market's total return from 60 to 12 months ago (sessions t-1260 to t-252), sign flipped, ranked across the 22 country ETFs; 21-session horizon, monthly rebalance; the most recent year is skipped so the score is not 12-1 momentum read backwards
*screen:* 2026-11-18 · **FAIL** · [`lt_reversal_country_idea062`](../../alpha_research/research/signals/lt_reversal_country_idea062/signal.yaml) · spec `f656fc18204e` · RANK_IC -0.047 (NW t -3.13, BH p 1.0); loses to inverse_vol, momentum_12_1; half-life below the rebalance period
*triage:* 2026-11-19 (autopilot run 20 am, card goal; written before any score was paired with a forward return) · **selected for one screen** · **Written prior (DX23).** (1) *Expected effect:* the published contrarian sorts on national indices earn roughly 5 to 8% a year between past-loser and past-winner groups over the following years (Richards 1997; Balvers, Wu & Gilliland 2000; figures as we recall them, read as a ceiling). With a cross-sectional monthly standard deviation of country returns near 5.5%, a top-minus-bottom-third spread of 0.5% a month is a monthly rank IC of about $0.5 / (5.5 \times 2.18) \approx 0.04$ at full in-sample strength. Our sample (2001-03 to 2025-03) lies almost wholly after the papers, so our estimate is IC 0.02–0.03. (2) *Power:* 13 to 22 markets and about 288 monthly rebalances; a monthly rank IC on about 18 names has a standard deviation near $1/\sqrt{17} \approx 0.24$, so the mean has a standard error of about 0.015 (the 18-ETF placebo of run 19 pm gave 0.017 on 214 dates). Expected $t$ 1.4–2.1, and about 2.8 at full published strength. The bar: family `value` holds IDEA-017's 16 trials; this card's own variants are 4 (window 60 vs 36 months × skip the last year or not), so the honest `n_trials` is 20 and the family adjustment asks for about $t \ge 2.7$. Chance of clearing about 25% at our central estimate, about 55% at full strength: most likely a FAIL, but the only documented cross-sectional premium on hand with this much breadth. The spec must also beat the momentum_12_1 and inverse-vol baselines. (3) *One-sign check:* the score is ranked across markets, so the shared equity drift cancels (VERDICT-014 does not bite); the bar is the baselines, not zero. (4) *Prior art:* VERDICT-016 (small cross-sections leave no room: this uses 22 markets, not the 12 correlated US styles), IDEA-056 (own-history rank, FAIL), IDEA-017 (a slow valuation state, FAIL; its trials count here).

**Statement.** National equity markets that have done worst over the past several years, leaving out the most recent one, tend to beat those that have done best over the next months and years. Ranking whole country markets on their long-run past return, losers first, should therefore rank their next returns.
**Thesis.**
- *Economic rationale:* After years of poor returns, investors who judge managers and allocations over three- to five-year windows cut the losing market: benchmark-relative funds underweight it, foreign investors withdraw, and domestic savers move abroad. The selling is driven by the past return, not by a new view of value, so the market ends up priced below its cash flows; it recovers as the cash flows arrive and patient buyers return.
- *What it earns:* **both** — a **mispricing** (the long-run loser is under-priced because career and redemption pressure push holders out regardless of value, and the winner over-priced as inflows chase it) and a **risk premium** (the buyer of a long-run loser holds a market in distress, with weak currency, bank and political risk, and is paid for bearing it when others cannot).
- *When it fails:*
  - a global equity bear market hits every market together and the distressed losers fall furthest · proxy `equity_bear`
  - a dollar rally pushes emerging-market losers lower still, through their currencies and dollar debt · proxy `dollar_rally`
  - the loser is a market in lasting decline (a structural break such as a banking collapse or capital controls), so the low price is the right price · not measurable: no regime proxy separates a structural break from an overshoot ex ante
  - the effect is published and allocators now buy long-run losers at once · proxy `post_2021`

**Mechanism — who pays, why it persists.** The payer is the holder who sells a market because of how it has done over the past several years: a fund manager judged on three- to five-year records, a consultant-advised pension rebalancing toward recent winners, a foreign investor leaving after a long loss. The receiver is the patient buyer who holds the loser through its recovery. It persists because the sellers act on career and redemption pressure, not on value, and because buying a five-year loser means years of looking wrong against a benchmark, which few institutions can bear (limits to arbitrage). Its weak point is that some long-run losers lose for good reasons, and a country rank cannot tell which.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | Names who sells (managers and allocators judged on multi-year records) and why the buyer is paid (distress risk and career risk); not 5 because the seller is a class of investors, not a single forced party. |
| Durability | **3/5** | The career-risk horizon is structural, but the effect has been public since the 1980s and post-publication samples are weaker. |
| Testability | **5/5** | Every input is the ETF total-return index already in the lake; 22 tradable country ETFs. |

**Evidence so far.** Published, not ours: De Bondt & Thaler (1985) find three- to five-year losers beat winners among US stocks; Richards (1997) finds the same reversal among 16 national market indices and that it is not explained by risk; Balvers, Wu & Gilliland (2000) estimate mean reversion of national indices relative to the world index with a half-life of about three years and profit from a contrarian rule; Asness, Moskowitz & Pedersen (2013) use the five-year past return as the value measure outside single stocks and find a value premium in every asset class. Ours: nothing tested on this mechanism. The nearest results are IDEA-056 (own-history seasonality rank, FAIL) and IDEA-017 (a slow valuation state, FAIL).

**To test later.** One quick screen of the sketch above to the 2025-03-25 clock (this goal). If it fails, the country-level form is settled for this universe; a valuation form (cyclically adjusted earnings yield by country) would need a paid dataset and is not carded.

<a id="idea-063"></a>
### IDEA-063 · tips-liquidity-premium-reverts

`signal` · **status: unvalidated** · **11/15**
*source:* Fleckenstein, Longstaff & Lustig (2014, Journal of Finance); Pflueger & Viceira (2016, NBER / Handbook of Fixed-Income Securities); D'Amico, Kim & Wei (2018, Journal of Financial and Quantitative Analysis)
*applies to:* US inflation-linked Treasuries against nominal Treasuries of similar duration: in the core pool, TIP against IEF (both held since 2003-12); the signal is the 10-year breakeven (FRED T10YIE, in the lake). In the literature: TIPS against nominal Treasuries and inflation swaps, 1999 to 2014.
<!-- edges -->
*related:* [IDEA-049](#idea-049) the other Treasury-sleeve premium (duration carry) · [IDEA-052](#idea-052) forced selling in stress, here in the less liquid bond · [IDEA-060](#idea-060) a state that gates one sleeve of a book
*card:* tradable via `etf` · evidence `documented` · family `rates_curve` · data `reachable` · role `alpha`
*sketch:* within the bond sleeve, hold TIP instead of IEF when the 10-year breakeven is more than 0.30 pp below its own 5-year median (TIPS cheap against nominals), otherwise IEF; month-end signal, one-month to twelve-month horizon; judged as a gate on the bond sleeve of a book (conditional mode), not as a cross-sectional rank, because the sleeve holds two bonds
*eda:* 2026-12-01 (autopilot run 24 am) · plan committed before any data run (DX42), descriptive only, no P7 look · [EDA folder](../studies/2026-12-01_eda_idea063_tips_liquidity/) · provisional (DFII10 and EXPINF10YR await sign-off) · the liquidity discount is real but rare: the TIPS real yield rose while the breakeven fell in only 2 of 6 cheap episodes (2008-09 and 2020-03); the other 30 of 48 cheap months are falling nominal yields, 23 of them the 2014-16 oil slide in calm markets; TIP against IEF does carry the liquidity part ($-6.8$% per pp, $R^2$ 0.76) and the duration mismatch is small · who, pressure and trace all undecided, so the mechanism is neither supported nor refuted; two episodes cannot carry a trial · **card stays closed at triage, no trial** · blocked by: dataset: TIPS trading volume or dealer positions against nominal Treasuries (free, New York Fed primary-dealer statistics) — would date forced selling directly and allow a squeeze-only trigger
*triage:* 2026-11-25 (autopilot run 21 am, cards goal; written before any score was paired with a forward return) · **closed at triage, no trial** · blocked by: dataset: FRED DFII10 real yield (free, FRED; listed in the service but not ingested), dataset: a survey or model inflation expectation to split the breakeven into expectation and liquidity (free, Philadelphia Fed SPF or Cleveland Fed expected inflation), dataset: TIPS trading volume relative to nominal Treasuries (free, New York Fed primary-dealer statistics) · with these the liquidity part of the breakeven could be measured on its own, which is the link the thesis names. **Signal-alone check** (the breakeven only, no forward return): from 2004 to 2025-03 the breakeven sat more than 0.30 pp below its 5-year median in 7 runs (2008-09 for 14 months, deepest −2.3 pp; 2010-05; 2011-09; 2014-11; 2015-05; 2015-07 for 16 months; 2020-02 for 5 months), autocorrelation 0.91 at one month and 0.23 at twelve. Four of the seven runs (2008, 2014-15 twice, 2020) are oil collapses, when the breakeven fell because expected inflation fell, not because TIPS were illiquid. **Written prior (DX23).** (1) *Expected effect:* the published liquidity premium in TIPS is large only in stress, about 1 pp at the 2008 peak and near zero in calm years (D'Amico, Kim & Wei 2018; Pflueger & Viceira 2016 find that liquidity proxies predict TIPS-minus-nominal excess returns, much of it from 2008-09). We expect TIP to beat IEF by about 1.5% on average over the twelve months after a cheap month, with an episode-to-episode spread near 3%. (2) *Power:* about six independent episodes, so the standard error of the mean episode payoff is about $3/\sqrt{6} \approx 1.2\%$ and the expected $t$ is about 1.2; monthly overlapping data do not add information. Family `rates_curve` already holds the specs of IDEA-005, IDEA-049 and IDEA-050 and the IDEA-030 triage, so the bar is near $t \ge 2.5$. Chance of clearing under 10%, and a pass would rest on 2008 alone. (3) *One-sign check:* the gate switches between two bonds of similar duration, so the shared duration drift cancels (VERDICT-014 does not bite); the bar is always-IEF and always-TIP, not zero. (4) *Prior art:* VERDICT-014 (long-only timing is drift), VERDICT-016 (narrow sets leave no room; here only two assets), IDEA-005 lesson (control duration before reading a Treasury cross-section: TIP and IEF durations are close but not equal). **Not run, and not run until DX42's EDA step is live:** the card is new, and the owner's decision DX42 (2026-11-19) puts an EDA step between a new card and its spec. **Data, 2026-11-30 (autopilot runs 22 am and 23 pm, data goal):** two of the three blockers are now in the lake: FRED DFII10 (10-year TIPS real yield, daily from 2003, publication lag 1 day) and EXPINF10YR (Cleveland Fed model 10-year expected inflation, monthly from 1982, lag 30 days; latest model vintage, not real-time vintages). FRED re-ingest of 45 series verified WARN, no FAIL; both new series clean; known-answer check T10YIE = DGS10 − DFII10 holds on all 5,979 common dates. Awaiting the owner's sign-off. Still blocked by: dataset: TIPS trading volume relative to nominal Treasuries (free, New York Fed primary-dealer statistics). Card data stays `reachable` until the sign-off and the third dataset; no forward return was looked at. · **lead power (2026-12-01, autopilot run 25 pm, plan G1; `python -m alpha_research.lead power`, UP-8 screen table):** test `screen`, universe `equity12` (a TIP/IEF switch), scope `time_series`, IC 0.05 (from the card's written prior: an expected $t$ near 1.2 over about six episodes; D'Amico, Kim & Wei 2018; Pflueger & Viceira 2016), n_trials 5 → **0.025**; the EDA (2026-12-01) found the discount in only 2 of 6 cheap episodes, so a pass would rest on 2008 and 2020 · **waits for DX50** (owner 2026-12-01: time-series screens will be judged against the baselines by spanning alpha; the current table gives time-series tests almost no chance, so this number will change) · call: **keep**

**Statement.** In stress, inflation-linked Treasuries become cheap against nominal Treasuries for reasons that have nothing to do with inflation: they are harder to sell, so holders who need cash sell them at a discount, and dealers with full balance sheets will only take them at one. The breakeven inflation rate then falls below what inflation expectations justify, and the gap closes over the following months as markets calm. Holding the inflation-linked bond instead of the nominal one when the breakeven is unusually low should earn that gap.
**Thesis.**
- *Economic rationale:* TIPS are a smaller, less traded market than nominal Treasuries. When funding is scarce, leveraged holders and funds facing redemptions sell what they must, and dealers price the less liquid bond lower to hold it on a constrained balance sheet. The price falls below the value of the inflation-protected cash flows; a patient holder who can wait for funding to ease earns the difference.
- *What it earns:* **both** — a **risk premium** (the buyer supplies liquidity in a funding squeeze and bears the risk that it lasts) and a **mispricing** (the breakeven understates expected inflation while forced sellers set the price, documented as an arbitrage gap between TIPS, nominals and inflation swaps that persisted for months).
- *When it fails:*
  - the breakeven falls because expected inflation truly falls, as in an oil collapse or a deflation scare, so TIPS are not cheap and realised inflation is low · not measurable: the clean split needs a survey inflation expectation (blocked by); the oil-collapse months in the signal-alone check mark it only roughly
  - the funding squeeze deepens and the gap widens before it closes, as in late 2008 · proxy `vol_spike`
  - rising real yields hit TIP harder than IEF when their durations differ · proxy `rates_rising`
  - the Fed buys TIPS (QE) and removes the discount from outside · proxy `qe_expanding`

**Mechanism — who pays, why it persists.** The payer is the holder who must raise cash in a squeeze and sells the bond that is harder to sell at a discount: leveraged relative-value funds cutting positions, funds meeting redemptions, and dealers who demand a concession to warehouse it. The receiver is the unlevered holder who can wait. It persists because the discount appears exactly when balance sheets are scarce, so the arbitrageurs who would close it are the ones forced to sell (limits to arbitrage); Fleckenstein, Longstaff & Lustig document gaps of tens of basis points to several percent that lasted for months. Its weak point is that the same breakeven also moves with honest inflation news, so a cheap breakeven is often not a liquidity discount at all.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | Names who sells (funding-constrained holders, dealers with full balance sheets) and why the buyer is paid (liquidity provision in a squeeze); not 5 because the free signal cannot isolate the liquidity part from inflation news. |
| Durability | **4/5** | The size gap between the TIPS and nominal markets and dealer balance-sheet limits are structural; the premium shrinks in calm years and when the Fed buys TIPS. |
| Testability | **3/5** | The breakeven is in the lake and both ETFs are in the core pool, but the clean liquidity split needs the real-yield series and a survey expectation (free, not ingested), and only about six episodes exist. |

**Evidence so far.** Published, not ours: Fleckenstein, Longstaff & Lustig (2014) show TIPS were priced below the value of a nominal bond plus an inflation swap, by up to several percent in 2008-09, with the gap tied to supply and to arbitrage capital; Pflueger & Viceira (2016) separate the breakeven into an expectation part and a liquidity part and find the liquidity part predicts excess returns of TIPS over nominals; D'Amico, Kim & Wei (2018) estimate the TIPS liquidity premium with a term-structure model, small in calm years and about 1 pp at the 2008 peak. Ours: the signal-alone check above; no forward return looked at.

**To test later.** After DX42's EDA step goes live and the three free datasets are ingested: an EDA on the liquidity split (does the liquidity part, not the raw breakeven, mark the cheap months; do the oil-collapse months separate), then at most one conditional spec on the bond sleeve, with the six episodes named and the power stated. If the EDA shows the cheap months are mostly oil news, the card is settled without a trial.

<a id="idea-064"></a>
### IDEA-064 · baskets-near-their-high-keep-rising

`signal` · **status: unvalidated** · **12/15**
*source:* George & Hwang (2004, Journal of Finance); Grinblatt & Han (2005, Journal of Financial Economics); Huddart, Lang & Yetman (2009, Management Science); Li & Yu (2012, Journal of Financial Economics); Hong, Jordan & Liu (2015, Pacific-Basin Finance Journal); McLean & Pontiff (2016, Journal of Finance) for the post-publication fade
*applies to:* The equity ETFs of the theme pool (DX38) ranked against each other on how close each one's price is to its own 52-week high: 77 equity ETFs (US sectors, industries and themes, single countries and regions, size and style), of which 32 have a full year of history by 2002, 45 by 2007, 59 by 2010, 74 by 2015 and all 77 by 2018 (count of first prices in the lake, no return looked at). The 17 bond and 10 commodity ETFs are left out: the anchoring story is about equity holders, and a low-volatility bond sits near its high by construction. In the literature: individual US stocks 1963–2001 (George & Hwang), 20 US industry indices 1963–2009 (Hong, Jordan & Liu), the Dow and G7 indices (Li & Yu).
<!-- edges -->
*related:* [IDEA-062](#idea-062) another rank of whole equity markets on their own price history, at the long horizon and with the opposite sign (FAIL) · [IDEA-058](#idea-058) another own-history rank on the theme pool, whose EDA refuted the volume trace this card also relies on · [IDEA-066](#idea-066) the gate its EDA proposed: 12-1 momentum on the same 77 ETFs, switched off after a two-year market loss · [IDEA-068](#idea-068) a rank on the same 77 ETFs built to be neither momentum nor low volatility · [IDEA-069](#idea-069) a calendar score on the same 77 ETFs, nearly orthogonal to 12-1 momentum · [IDEA-070](#idea-070) a fast gate on the 12-1 rank over the same 77 ETFs · [IDEA-072](#idea-072) 12-1 momentum ranked within each of the six core classes; in the same scout (G43) this card's score ranked within the equity classes reached 0.170
*card:* tradable via `etf` · evidence `novel` · family `xs_momentum` · data `in_lake` · role `alpha`
*sketch:* nearness = as-traded close divided by the highest close of the trailing 252 sessions (inclusive) → cross-sectional rank across the theme pool's equity ETFs at each month-end; 21-session horizon, monthly rebalance; long-only form holds the top third
*eda:* 2026-12-02 (researcher etf-theme-xs, plan G3) · plan committed and pushed before any data run (DX42), amended 2026-12-02 before the rerun and before either look (nearness on a split-adjusted price: the lake close is not split-adjusted, 35 split days) · [EDA folder](../studies/2026-12-01_eda_idea064_52w_high/) · two P7 looks, training period to 2021-12-31 (ledger rows 28, 29) · **who holds** (dollar volume +15% on a fresh 52-week high, $t$ 10.5; a fresh low draws +18%), **pressure holds** (+4.2% just below the high against 0.90–0.98, $t$ 10.0; −16% under 0.80), **trace undecided** (month-end rank correlation 0.49 with 12-1 momentum and 0.53 with inverse volatility; the two plus beta explain 60% of the rank), **returns: P7-1 rank IC +0.0228** ($t$ 1.23, $p$ 0.11, inside the prior) **but P7-2, the part beyond 12-1, +0.0041** ($t$ 0.24, $p$ 0.41) · all four failure conditions show in the data · plan's reading: mechanism unclear, not settled by its rule (P7-2 > 0, correlation with 12-1 below 0.85) · measured breadth: equity picks with 252 sessions, lowest count in the year 22 (2001), 32 (2002), 45 (2007), 59 (2010), 74 (2015), 77 (2018 →); mean 59.6 over 2001–2021 and 62.2 over 2001–2025-09 · `lead power --test screen --scope cross_sectional --n-trials 3` (rule set 2): IC 0.018 (prior) → 0.226 `theme104` / 0.182 `track_a`; IC 0.023 (P7-1) → 0.370 / 0.275; IC 0.004 (the increment over 12-1, which the momentum baseline makes binding) → **0.056 / 0.054** · **recommendation: close** (stop the card, no spec: the screen must beat the 12-1 momentum baseline and nearness adds almost nothing to it); the research lead decides
*triage:* 2026-12-01 (researcher etf-theme-xs, plan G2, card goal; written before any score was paired with a forward return, and before any data run beyond counting first prices) · **written prior; EDA done 2026-12-02, recommend close (lead decides)** · blocked by: none · **Live source:** every input (as-traded close, volume and total return of the 77 equity ETFs) is yfinance daily bars (`config/universe/etf_lake.yaml`, the `theme_pool` and older ETF groups), free and still published, so the lake extends past its last date with the same source; no input is a frozen history. The IBKR cross-check of these bars (L5) is not done yet. · **Written prior (DX23).** (1) *Expected effect:* Hong, Jordan & Liu report that buying the 6 of 20 US industries nearest their 52-week high and selling the 6 furthest from it earned 0.60% a month gross over 1963–2009 with a 6-month hold (figure as given in a summary of the 2011 working paper; the published abstract gives no number), robust to the market, size, value and momentum factors. With a cross-sectional monthly standard deviation of industry returns near 4–5% (our assumption, not the paper's), a top-minus-bottom-30% spread of 0.60% is a monthly rank IC of about $0.60 / (4.5 \times 2.32) \approx 0.057$; through the Sharpe route ($IC \approx SR / \sqrt{12N}$, $N = 20$, spread volatility near 4% a month, again our assumption) it is about 0.035. So full in-sample published strength is 0.035–0.06. Our sample (2002 on) lies wholly after George & Hwang (2004), and McLean & Pontiff (2016) find anomaly returns about 58% lower after publication; our set also mixes countries and thematic funds, where the basket-level evidence is thinner (Li & Yu: time series of G7 indices only). Our estimate is a rank IC of 0.015–0.025, central **0.018**. (2) *Power:* `python -m alpha_research.lead power --test screen --scope cross_sectional` (UP-26 rule set 2 screen table, 2026-12-01): at IC 0.018 → **0.226** on `theme104` (the nearest studied breadth: the equity set averages about 63 names over 2002–2025 and holds 77 from 2018; 104 is nearer than 18), with `--n-trials` 1 and 3 alike; on `track_a` (18 names, the conservative floor) → 0.229 at 1 trial and **0.182** at 3. At full published strength (IC 0.035): 0.725 on `theme104`, 0.537 on `track_a` at 3 trials. The honest `n_trials` for the later spec is 3: the spec itself plus the two P7 looks the EDA plan declares; family `xs_momentum` has no earlier ledger row, so the BH bar is the card's own. The table does not model the baseline rule (a cross-sectional spec must beat each baseline's mean IC and show a positive spanning alpha, rule set 1 kept by rule set 2): the real chance is lower, because the nearness rank overlaps 12-1 momentum (George & Hwang find it subsumes momentum among stocks; untested on ETFs). (3) *One-sign check:* a cross-sectional rank, so the shared equity drift cancels; the bond and commodity ETFs are excluded so the rank is not an asset-class or low-volatility sort. (4) *Prior art:* VERDICT-016 (12 core equity ETFs leave a rank little room: here 77 names that differ in sector, theme and country), IDEA-062 (country long-run reversal FAIL with RANK_IC −0.047: long-run winners kept winning, which is consistent with, but is not evidence for, this card), IDEA-058 (its EDA refuted a volume trace: this card's volume trace is declared with its own refutation line), VERDICT-006 (cross-sectional momentum conditional, never failed). Not a repeat: family `xs_momentum` has no card, screen or verdict yet. What could raise the power: more names (the bond and commodity ETFs, at the cost of the mechanism), a longer sample, or a conditional test of the rank as a tilt inside the equity sleeve of a book. · **2026-12-02 (researcher etf-theme-xs, plan G21, theme-pool triage; no new data read)** · as a screen on the 77 equity ETFs it faces the momentum_12_1 baseline (mean IC about 0.024) and BH within `xs_momentum` at n_trials 7; its EDA put the part beyond 12-1 at IC 0.004, so the pass probability is about 0.05 · stays as its EDA left it (recommendation close)

**Statement.** An equity basket whose price sits close to its own 52-week high tends to keep beating baskets whose price sits far below theirs over the next months. Ranking the theme pool's equity ETFs on that nearness should therefore rank their next-month returns, and should do so beyond what their 12-1 past return already says.

**Thesis.**
- *Economic rationale:* Investors judge a price against a reference point that everyone can see, the 52-week high. When good news for a sector, theme or country pushes its price toward that high, holders who bought lower sell into the rise to lock in gains, and buyers hesitate to pay a new high, so the price moves less than the news justifies. Far below the high the reverse holds: holders sit on losses and do not sell, so bad news is priced in slowly. The price catches up as the news is confirmed, and the patient holder of the basket near its high collects the rest of the move.
- *What it earns:* **mispricing** — the basket near its high is under-priced and the basket far below it over-priced, because anchored and disposition-prone holders set the marginal price around the reference point; the effect sits in the common, industry- or country-wide part of the news (Hong, Jordan & Liu), which is what an ETF carries. It persists because each basket's drift is small and slow, betting on it carries the crash risk of momentum, and the anchored holders are replaced by new ones every cycle.
- *When it fails:*
  - after a bear market the baskets near their highs are the defensive ones, and when the market rebounds the beaten-down high-beta baskets jump first (the momentum crash) · proxy `bear_rebound`
  - in a broad, calm bull market almost every basket sits at its high, so nearness hardly separates them and the rank is noise · proxy `low_vol`
  - in a volatility shock every basket falls together and nearness becomes a measure of each basket's beta, not of its news · proxy `high_vol`
  - a theme lifted to its high by a speculative rush (attention-driven buying of a hot theme) is at its peak, not under-priced, and the high is where it reverses · not measurable: no regime proxy marks a mania ex ante; the EDA reads the thematic funds' share of the top third over time instead

**Mechanism — who pays, why it persists.** The payer is the anchored holder: the investor who sells a sector or country fund as it nears its 52-week high to take a gain, and the one who will not sell a fund far below its high because that would realise a loss (the disposition effect, Grinblatt & Han 2005). Both slow the price's response to news about the whole basket. The receiver is the holder who keeps the basket near its high while the price catches up. Huddart, Lang & Yetman (2009) find trading volume jumps when a price crosses its 52-week high or low, which is the visible trace of these holders acting at the reference point. It persists because the reference point is behavioural and renews every year, and because the trade looks like momentum and shares its crash risk, which limits the arbitrage capital that would remove it. Its weak points are that an ETF's price is pinned to its holdings by creation and redemption, so the anchoring has to act on the basket's common component rather than on the fund itself, and that most of what nearness ranks may already be in the 12-1 past return.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | Names who pays (holders anchored to the 52-week high and disposition-prone sellers) and why the receiver is paid; not 5 because the payer is a class of investors, not a single forced party. |
| Durability | **3/5** | The reference point is behavioural and renews every year, but the effect has been public since 2004 and post-publication returns are weaker. |
| Testability | **5/5** | Every input is the as-traded close of the ETFs already in the lake; 77 tradable equity ETFs. |

**Evidence so far.** Published, not ours: George & Hwang (2004) find that among US stocks nearness to the 52-week high predicts returns better than past return does, and that its profits do not reverse in later years; Hong, Jordan & Liu (2015) find the effect is stronger for industries than for the firm-specific part, and read it as under-reaction to industry news; Li & Yu (2012) find nearness of the Dow to its 52-week high predicts the index's own return, and the same in most G7 markets; Huddart, Lang & Yetman (2009) find volume spikes when a stock crosses its 52-week high or low. Ours (EDA 2026-12-02, 77 equity ETFs): trading does cluster at the 52-week high and low (volume +15% and +18% on a fresh crossing), and turnover falls the further a fund sits under its high, so the reference point is real for ETF holders; but across these baskets nearness is half 12-1 momentum and half low volatility, and its predictive part beyond 12-1 momentum is a rank IC of +0.004 in the training period (P7-1, the raw rank, +0.023). Among stocks nearness subsumes momentum (George & Hwang); among sector, theme and country ETFs momentum subsumes nearness. Earlier, nearest results: IDEA-062 (FAIL, wrong sign for reversal at the long horizon) and IDEA-058 (EDA refuted its links).

**To test later.** Nothing on this form: the EDA recommends no spec (power 0.06 against the momentum baseline). Reopen only for a different question: nearness as a crash filter on a momentum book (a conditional test), or with ETF flow data (shares outstanding) that would show the anchored selling directly.

---

<a id="idea-065"></a>
### IDEA-065 · basis-momentum-pays-for-clearing-the-curve

`signal` · **status: unvalidated** · **11/15**
*source:* Boons & Porras Prado (2019, Journal of Finance, "Basis-Momentum"; abstract read); Jiang, Liu & Qian (draft of 2024-01-15, "Factor Momentum in Commodity Futures Markets"); Gu, Kang, Lou & Tang (draft of August 2024, "Relative Basis and the Expected Returns of Commodity Futures")
*applies to:* Commodity futures ranked against each other on how far the first and second contract months have drifted apart over the past year: in the lake, the 8 CME commodity roots with a chain (CL, NG, GC, SI, HG, ZC, ZS, ZW; daily from 2010-06-07 to 2026-10-23). In the literature: 24 to 36 commodity futures, from 1979 or 1985 to 2019 or 2022.
<!-- edges -->
*related:* [IDEA-053](#idea-053) the level of the same curve, ranked on five commodity ETFs and failed · [IDEA-060](#idea-060) the curve's level as a gate on the commodity sleeve · [IDEA-061](#idea-061) the hedger side of the same markets, read from positions · [IDEA-067](#idea-067) the level of the same curves, ranked across asset classes
*card:* tradable via `futures` · evidence `novel` · family `carry` · data `in_lake` · role `conditioner`
*role:* 2026-12-02 · lead decision: close (lead, 2026-12-02), no spec and no screen follow. Kept as a **conditioner candidate** for the ETF commodity sleeve: the basis-momentum score (first-minus-second contract drift) and its two measured links, the wider spread in high-volatility months and the open-interest share that moves with it, are research inputs there, not a signal of their own. It cannot be used until a live futures source is verified (the CME history ends at the 2026-10-23 session; IBKR read-only history is the only candidate, on the Saturday data-needs list). Carries with it: 6 of the 8 roots can be scored (4.20 effective bets), the high-volatility ratio is 1.48 without March to May 2020, and a spec must say which first leg it trades; see `alpha_research/research/themes/futures-roots-xs/close_memo.md`
*sketch:* per root, the return of the first active contract month compounded over the past 252 sessions minus that of the second (same contract on both days, point-in-time chain, never back-adjusted levels); ranked across the 8 roots, long the high ranks and short the low; 21-session horizon, monthly rebalance. One variant, as in the source; neither the window nor the horizon is searched. Needs a second-month return series as a signal input, which the signal bundle does not have today (it is computable from the chain already in the lake).
*eda:* 2026-12-02 (research team, researcher futures-roots-xs) · descriptive only, no P7 look, no trial · researcher's **recommend `conditioner`** · **lead decision: close (lead, 2026-12-02)**; kept as a conditioner candidate for the ETF commodity sleeve, blocked by a live futures source · the 8 roots give **4.81 effective bets** (monthly first-contract returns, 2010-06 to 2025-09), but the score can be computed for only **6** of them (silver and copper never reach 230 usable days in 252): 4.20 bets (post hoc) · mechanism supported on the plan's rule: 60–82% of front open interest leaves in 20 sessions, the first-second spread is 1.61 times larger in high-volatility months, large spread months move open interest (1.29 times), rank correlation 0.26 with momentum and 0.14 with carry; nothing here reads returns after the score, and no row names the payer · failures: roots move together in equity bear markets (0.36 against 0.21, 56 sessions), imbalances not smaller since 2021 · [EDA folder](../studies/2026-12-01_eda_idea065_basis_momentum/)
*triage:* 2026-12-01 (research team, plan goal G2; written before any data of this score was loaded) · **no trial asked: pass probability reads below 20% once its overstatements are counted** · blocked by: dataset: daily settlements by contract month for CL, NG, GC, SI, HG, ZC, ZS, ZW after 2026-10-23 (free, IBKR API under the owner's account, untested; no source open without an account qualifies, checked 2026-12-02) — would feed the live signal; dataset: daily futures chains for 20 or more commodities (paid, vendor not known) — would give the cross-section the published sorts use; dataset: CFTC Commitments of Traders (free, CFTC) — would show who is on which side · **Written prior (DX23).** (1) *Expected effect:* a monthly cross-sectional rank IC of **0.025** (range 0.02 to 0.03), fixed before any look at our data and converted by us from published portfolio results; no source read states an IC. Jiang, Liu & Qian report a basis-momentum quintile spread of 8.19% a year (t 2.63, Sharpe 0.43) on 36 commodities, 1985-01 to 2022-05. By $IC \approx SR / \sqrt{12N}$, which treats the 36 as independent, that is $0.43 / \sqrt{432} \approx 0.021$. From the spread itself, with a quintile gap of 2.80 standard scores and an average monthly commodity volatility of 8.13% (Gu et al., 24 commodities, 1979–2019, a different universe), it is $0.68 / (2.80 \times 8.13) \approx 0.030$. Search-result excerpts of the original paper show a larger effect; we did not verify them and do not use them. The second conversion assumes one unit long and one unit short, and much of both later samples predates publication. (2) *Power:* `python -m alpha_research.lead power --test screen --universe equity12 --scope cross_sectional --ic 0.025 --n-trials 9` → **0.212** (rule set 2 screen table; the command's detail line prints 0.213). The 9 are IDEA-053's 8 trials in family `carry` plus this card's one spec. Four things make 0.212 too high: the table stops at 7 trials (the command says so); `equity12` is the nearest studied breadth but has 12 names against our 8; the table's runs on `equity12` realised a larger IC than the one planted (0.028 for 0.020); and by hand, 8 names give a per-date rank-IC standard deviation near $1/\sqrt{7}$, so about 165 months (2011-06 to the 2025-03-25 screen clock) give a standard error near 0.029 and an expected $t$ near 0.85, a chance of about 0.26 of reaching even $t = 1.5$ and 0.05 of reaching 2.5, before the baseline checks. Read as **below 0.20** (the research lead ruled on 2026-12-02 that the printed 0.212 does not count for the 0.20 line). (3) *What could raise it:* more commodity roots. At 18 names the same table reads about 0.28 at this IC and 7 trials (between its 0.175 at IC 0.02 and 0.375 at 0.03), and 18 or more commodity chains would need a paid dataset (no new Databento pulls, DX30). A longer history exists free only for energy (EIA), which adds no breadth. (4) *Not a repeat:* the nearest earlier card is [IDEA-053](#idea-053) (screen `commodity_carry_xs_idea053`, FAIL), which ranked the level of the curve on five commodity ETFs; this score is the one-year gap between two contract months' returns on 8 futures roots. Checked 2026-12-02: no basis-momentum entry in VERDICTS or the signal ledger. [IDEA-061](#idea-061), closed on the same breadth, reads positions, not returns. Lessons carried over: SCREEN-053 and VERDICT-016 (small cross-sections leave a rank little to measure; gold and silver curves are mostly the interest rate).

**Statement.** In commodity futures, the markets where the first contract month has beaten the second by the most over the past year go on to beat the markets where it has lagged the most. Ranking commodities on that gap should therefore rank their next futures returns.
**Thesis.**
- *Economic rationale:* Demand for a particular contract month comes from traders who need that month: a producer or consumer hedging a delivery date, an index fund rolling on a calendar. Speculators and intermediaries take the other side with limited capital; when they cannot clear the demand, the two months are pushed apart, and whoever holds the strained side from then on carries a risk others will not and is paid for it.
- *What it earns:* **risk premium** — bearing the risk that the capital which clears contract-month demand runs short, paid by the traders who must be in a given month; the source paper reads the premium as compensation for priced risk.
- *When it fails:*
  - a volatility spike is the risk being paid for: intermediaries cut positions, the ordering breaks and the long side loses · proxy `vol_spike`
  - a demand collapse moves all commodities down together and the common move swamps the differences between them · proxy `equity_bear`
  - the effect is published and more capital stands ready to clear the curve, so the payment shrinks · proxy `post_2021`
  - a one-off delivery squeeze in one contract month fills the one-year window and is read as a lasting imbalance · not measurable: no regime proxy dates a delivery squeeze ahead of time

**Mechanism — who pays, why it persists.** The payer is the trader tied to a contract month; the receiver is the speculator or intermediary who takes the other side when few others will. It persists because the need for a month comes from physical delivery dates and index rules, not from a view on price, and because the capital that offsets it is limited and retreats when volatility rises. Its weak point is that the payer is not pinned down: the source finds that storage, inventory and hedging-pressure accounts do not explain the effect, and which traders create the imbalance is our reading, not a measured fact.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | Names a risk that is paid for and a class of traders who must be in a given month; not 5 because no source pins the payer to one party. |
| Durability | **3/5** | Contract-month demand is structural, but the effect has been public since 2019 and the later samples read here are mostly older than that. |
| Testability | **4/5** | Every price input is the signed-off CME chain in the lake; the second-month return must still be built as a signal input, and 8 roots over about 15 years give little statistical room. |

**Evidence so far.** Published, not ours: Boons & Porras Prado (2019) report that basis-momentum predicts commodity spot and term premiums in the time series and the cross section, outperforms basis and momentum, and fits compensation for priced risk when speculators and intermediaries cannot clear the market (abstract only; the full text was not obtained). Jiang, Liu & Qian find the factor at Sharpe 0.43 on 36 commodities, 1985–2022. Gu et al. find a positive next-month slope on basis-momentum among 24 commodities, 1979–2019, with t between 1.87 and 2.54 in the regressions that set it beside momentum and a basis measure, and a correlation of 0.36 with both momentum and the basis; they also report it among 19 financial futures. Ours: nothing tested; no data of this score has been loaded.

**Data and live source.** CME daily chain of the 8 roots: lake, verification WARN, signed off 2026-10-28 (known issues FUT-KI-2, FUT-KI-3, VA-001, VA-003). Live status: **`frozen`** — history ends 2026-10-23 and no free source for later contract-month settlements is verified. Checked 2026-12-02 ([note](../../docs/data/history/2026-12-02_futures_live_source_check.md)): none of the free sources found qualifies (the terms of CME's pages and of Yahoo bar automated collection, EIA ends 2024-04-05); the broker API (IBKR) needs the owner's account and is untested. The chain keeps the nearest four listed expiries for the metals, so from 2026-07-23 to 2026-10-23 silver and copper have no second active month in it (a serial month stands in, or nothing) and gold's next leg is a serial month on 40 of 64 sessions: for the metals, the first two active months and the `curve_features` legs are not the same contracts, and the EDA plan names both. The book would be research-only on futures (DX40).

**To test later.** The committed EDA plan was run on 2026-12-02 (`*eda:*` line). A screen would need, in this order: a second-month return as a signal input, a verified free live source, and either more roots or an owner-or-lead call that a test with this little power is worth a trial. The financial futures (equity index, rates) are a different mechanism and a new variant that would count.

---

<a id="idea-067"></a>
### IDEA-067 · high-carry-futures-pay-the-risk-taker

`signal` · **status: unvalidated** · **11/15**
*source:* Koijen, Moskowitz, Pedersen & Vrugt (2018, Journal of Financial Economics 127(2), 197–225, "Carry"; accepted manuscript, abstract and Tables 2 and 4 read)
*applies to:* CME futures roots ranked on carry **inside their own asset class** (narrowed 2026-12-07, goal G66): the 31 roots of G56's 39 that can be scored and share a class with another scored root, in six classes (energy CL, NG, HO, RB, BZ; metals GC, SI, HG; agriculture ZC, ZS, ZW, ZM, ZL, ZO, ZR; livestock LE, HE, GF; equity index ES, NQ, YM, EMD, NKD; currencies 6E, 6J, 6B, 6A, 6C, 6S, 6N, 6M), daily from 2010-06-07 at the earliest to 2026-10-23, not every root over the whole span. The rate roots drop out: only ZQ can be scored, so its class has no second name. In the literature: nine asset classes across many countries, each sorted within itself.
<!-- edges -->
*related:* [IDEA-053](#idea-053) the commodity form of the same carry, ranked on five ETFs and failed · [IDEA-049](#idea-049) carry on the Treasury curve alone, a recorded pass on ETFs · [IDEA-065](#idea-065) the same commodity curves read as a one-year change instead of a level · [IDEA-060](#idea-060) the curve's level as a gate on a commodity holding · [IDEA-073](#idea-073) the hedgers who pay the carry, read from COT positions and traded through ETFs
*card:* tradable via `futures` · evidence `novel` · family `carry` · data `in_lake` · role `alpha`
*sketch:* per root, carry = the annualised log gap between the front and the next contract month (point-in-time chain, field `carry` of `curve_features`, positive when the front is above the next), averaged over the past 12 month-ends to take out seasonal curves, divided by the root's trailing 252-session volatility of held-contract returns; ranked **inside its asset class** among the roots of that class that have both at the month-end (a class needs two), as the centred within-class rank $(r - (n_c+1)/2)/(n_c-1)$, so each class is long its high-carry roots and short its low-carry roots and holds no net class bet; 21-session horizon, monthly rebalance. One variant: neither the windows, the classes nor the ranking set is searched. Until 2026-12-07 the sketch ranked across all roots; that pooled score was 78% a ranking of classes (EDA of G64), so the card was narrowed to the within-class score, a new score definition (G66). Needs held-contract returns for roots with no EIA series, which `futures_returns` cannot produce today (it raises `TypeError`; found in the IDEA-065 EDA).
*eda:* 2026-12-07 (researcher ml-lit-basis, goal G66, the within-class score; plan addendum §2c pushed in 44c46f3 before any value of it was computed) · descriptive only, no P7 look, no trial · researcher's **recommend `close`** (lead decides) · on 31 roots in six classes (rates drop out) the trace holds: 26 roots reach an end of the ranking, 12-month rank autocorrelation 0.63, within-class momentum overlap 0.25, 13.44 weekly within-class bets · **power**: no table matches; scaled to the tables' 257 periods (173 months here) the bets are 9.05, under `theme104`'s 10.49, so the read is `equity12`'s **0.175**, under 0.20, and G64's 0.250 does not count · earlier, G64 (2026-12-07, the pooled score on 39 roots): chain held on 32 scoreable roots, read 0.175, only 22% of the pooled score within class; the lead ruled it narrowed to this score · [EDA folder](../studies/2026-12-02_eda_cross_asset_carry/)
*triage:* 2026-12-02 (research team, plan goal G13; the prior and the plan were committed before any data of this score was loaded, the breadth was counted after) · **no trial asked: pass probability 0.175, below the 0.20 line** · blocked by: dataset: daily chains of index, government-bond and currency futures outside the United States (paid, vendor not known) — would give the cross-sections the source paper sorts and a wider table than 12 names; dataset: daily settlements by contract month after 2026-10-23 for the 15 roots (free source not found for the 8 commodity roots, not checked for the other 7) — would feed the live signal · **Written prior (DX23).** (1) *Expected effect:* a monthly cross-sectional rank IC of **0.020** (range 0.01 to 0.03), fixed before any look at our data; no source reports an IC, so it is converted by us. From Table 2's class Sharpe ratios of 0.5 to 0.9 (about 0.65 for the classes our roots belong to), dividing by the square root of 12 times 14 gives about 0.05 for a 15-name sort; halved for the time since publication to 0.025; cut to 0.020 because our equity and rate roots are one country, and the 8 commodity roots, more than half, show no significant slope in Table 4 and gave 0.003 in IDEA-053. The cuts are judgement. The power table had been read before this number was written. (2) *Power:* `python -m alpha_research.lead power --test screen --universe equity12 --scope cross_sectional --ic 0.020 --n-trials 9` → **0.175** (rule set 2 screen table; the 9 are IDEA-053's 8 trials in family `carry` plus this card's one spec, past the table's last column of 7, which the command says overstates). *Measured breadth* (commit bd084f1 fixed the rules, then names were counted; no score value or return statistic was printed): the ten-year note never has 10 carry month-ends in 12, so 14 roots at most; to 2021-12 the median scored month has **11** names (128 months from 2011-05, 63 of them with 12 or more), to 2025-09 it has 13 (173 months, range 11 to 14). The training breadth is below the table's smallest universe, so `equity12` is used outside the table too: nothing is rounded up and 0.175 is an upper reading. At 0.025 the command prints 0.212, which carries both overstatements and would not count. (3) *What could raise it:* more names from index, bond and currency futures outside the United States (the 18-name table), or published evidence on a United States-only set large enough to support a prior of 0.025 or more; neither is in hand.

**Statement.** Inside one asset class, a futures contract with high carry, the return it earns if the price curve does not move, goes on to return more than a contract with low carry. Ranking the CME roots of each class on carry per unit of volatility should therefore rank their next-month returns against the other roots of the same class. *(Narrowed 2026-12-07, G66: the earlier statement also ranked across classes.)*

**Thesis.**
- *Economic rationale:* Someone holds the other side of each curve slope: a producer who sells forward and pays to shed price risk, a holder of equity exposure who wants it financed or hedged, a dealer left long dividends by structured products, a borrower in a low-rate currency. Inside one class these hedgers face the same broad risk, so the root whose curve they push hardest pays the most; the investor who takes the high-carry side of the class against its low-carry side is paid to hold what they want to pass on, without a bet on the class itself, and loses when many risk takers must cut at once.
- *What it earns:* **risk premium** — exposure to global recessions, liquidity squeezes and volatility shocks, paid by hedgers and by users of the futures who must hold the other side; the source paper reports these exposures and says they do not explain the whole return.
- *When it fails:*
  - a volatility spike forces risk takers to cut the same positions and high carry falls against low carry · proxy `vol_spike`
  - a long equity bear market, the recession the premium is paid for, hits the high-carry side of a class hardest (the backwardated, tight-inventory commodity roots and the high-rate currencies) · proxy `equity_bear`
  - the policy rate rises fast and moves the rate gaps between currencies, so the currency ranking turns over before its carry is earned (the rate roots themselves are not scored) · proxy `hiking_cycle`
  - the effect is published and more capital holds the same ranking, so the payment shrinks · proxy `post_2021`

**Mechanism — who pays, why it persists.** The payer is whoever must hold the unattractive side of a curve for a reason other than return (a hedge, a funding need, a product book); the receiver takes it and bears the crash exposure. It persists while the hedging and funding needs persist and while capital that can bear the loss is limited.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | A named risk and classes of traders who pay to shed it; not 5 because the payer differs by asset class and is not identified in any of our data. |
| Durability | **3/5** | Hedging and funding needs are structural, but the effect has been public since at least 2013 and is a standard style premium. |
| Testability | **4/5** | Every price input is the signed-off CME chain in the lake; held-contract returns for the non-EIA roots need a code fix, four roots start late or trade thinly, and the cross-section is small and mostly United States risk. |

**Evidence so far.** Published, not ours (accepted manuscript): cross-sectional carry portfolios earn annualised Sharpe ratios of 0.91 in global equity indices, 0.52 in ten-year government bonds, 0.68 across US Treasury maturities and 0.60 in commodities, and 1.20 diversified over all asset classes (Table 2). Against, for our case: in the same paper's panel regressions the commodity slope on carry is 0.01 to 0.07 with t-statistics of 0.1 to 0.9, while equity and ten-year bond slopes have t-statistics of about 3 to 4 (Table 4); those cross-sections are international and ours are not. Ours: [IDEA-053](#idea-053) found a rank IC of 0.003 for commodity carry on five ETFs.

**Data and live source.** CME daily chain: lake, verification WARN, signed off 2026-10-28 (known issues FUT-KI-2, FUT-KI-3, VA-001, VA-003). Live status: **`frozen`** — history ends 2026-10-23; no free source open without an account qualifies for the 8 commodity roots (checked 2026-12-02, `docs/data/history/2026-12-02_futures_live_source_check.md`), and none was checked for the other 7.

**Not a repeat:** the nearest earlier card is [IDEA-053](#idea-053) (commodity carry on five ETFs, screened FAIL). This card trades futures, ranks up to 15 roots in four asset classes, and scores a 12-month average of carry per unit of volatility; its 8 commodity roots contain 053's five markets, so that part is not new evidence. It also overlaps [IDEA-049](#idea-049) (Treasury duration carry, recorded PASS; not re-screened here) through ZN, and the failed rate-path screen [IDEA-050](#idea-050) through ZQ. [IDEA-065](#idea-065) uses the one-year change between the two months, whose median rank correlation with carry was 0.14 on six commodity roots. [VERDICT-005](../brain/VERDICTS.md#verdict-005) concerns currency carry with momentum, with no CME root in common.

**To test later.** The within-class score has its own EDA (G66, addendum §2c of the EDA plan, committed before its data run); the pooled EDA of G64 stays as recorded. A screen would then need, in this order: held-contract returns for the non-EIA roots, a verified free live source, and a pass probability that clears the line.

---

<a id="idea-066"></a>
### IDEA-066 · basket-momentum-goes-flat-after-a-two-year-loss

`regime` · **status: unvalidated** · **12/15**
*source:* Daniel & Moskowitz (2016, Journal of Financial Economics, "Momentum Crashes"); Moskowitz & Grinblatt (1999, Journal of Finance) for momentum across industries; the IDEA-064 EDA (this repo, 2026-12-02) for what a rank on the theme pool's equity ETFs is made of
*applies to:* The 12-1 momentum rank across the theme pool's equity ETFs (DX38): the same 77 equity ETFs as IDEA-064 (US sectors, industries and themes, single countries and regions, size and style), of which 22 have a full year of history in 2001, 32 in 2002, 40 in 2005, 59 in 2010, 74 in 2015 and all 77 from 2018 (measured in the IDEA-064 EDA, mean 59.6 over 2001–2021). The gate is one state for the whole market. In the literature: US stocks 1927–2013 sorted into deciles, and the same in Europe, Japan and the UK.
<!-- edges -->
*related:* [IDEA-064](#idea-064) the same 77 ETFs; its EDA found the nearness rank is half 12-1 momentum and proposed this gate · [IDEA-009](#idea-009) the same latency argument: a hedge or a gate only helps if the bad state lasts longer than the signal takes to react · [IDEA-070](#idea-070) the same base Y with a fast gate, the momentum spread's own last month · [IDEA-072](#idea-072) the same 12-1 score as an alpha, ranked within each of the six core asset classes
*literature:* [daniel_moskowitz_crashes_2016](../papers/paper_notes_daniel_moskowitz_crashes_2016.md)
*card:* tradable via `etf` · evidence `novel` · family `xs_momentum` · data `in_lake` · role `conditioner`
*sketch:* base Y = the 12-1 momentum rank (total return from 252 to 21 sessions back) across the 77 equity ETFs at each month-end, 21-session horizon; conditioner X = the bear state of Daniel & Moskowitz, SPY's total return over the prior 504 sessions below zero, read at the close → gate 0 (Y flat) in the bear state and 1 elsewhere, one state broadcast to every name; conditional mode, primary metric delta IC. One variant, the source's two-year window; neither the window nor the level is searched.
*eda:* 2026-12-02 (researcher etf-theme-xs, plan G11, run G12) · plan committed and pushed before any data run (DX42) · **recommendation: conditioner** (lead decides) · in training the 12-1 momentum rank's IC over the next month was −0.053 ($t$ −2.15, 46 bear-state month-ends; P7-1, ledger row 30) and +0.043 ($t$ 2.26, 193 other month-ends; P7-2, row 31), an implied delta IC of about 0.010 (prior 0.008); the winners' beta sits only 0.12 below the losers' in the bear state (pressure row undecided, −0.13, $t$ −1.66) and the losers' beta does not rise (+0.03); evidence is two bear spells (2002–03, 2008–10) and the holdout after the cutoff has none; power about 0.2 to 0.45 at n_trials 5 · [EDA folder](../studies/2026-12-02_eda_idea066_bear_gate_momentum/) · [eda.md](../studies/2026-12-02_eda_idea066_bear_gate_momentum/eda.md)
*triage:* 2026-12-02 (researcher etf-theme-xs, plan G11, card goal; written before any momentum score was paired with a forward return: the only numbers read from data are the rank correlation with inverse volatility and how often the gate is off, both without returns ahead) · **written prior; EDA done (G12), recommends conditioner; lead decides** · blocked by: none · **Live source:** every input (as-traded close and total return of the 77 equity ETFs and SPY) is yfinance daily bars (`config/universe/etf_lake.yaml`), free and still published, so the lake extends past its last date with the same source; no input is a frozen history. The IBKR cross-check of these bars (L5) is not done yet. · **What the trait is made of (IDEA-064's lesson).** The gated score is 12-1 momentum itself, so its rank correlation with the `momentum_12_1` screen baseline is 1 by construction: as a standalone screen it could not beat that baseline, which is why this card is a conditioner and its test is the gated-minus-ungated IC. Its month-end rank correlation with inverse volatility (1 / 63-session standard deviation) is small: mean 0.097, median 0.156 over 252 month-ends to 2021-12-31 (0.100 over 297 to 2025-09-30). The gate is one value per date, so it has no cross-sectional correlation with any trait; it is off at 46 of 240 month-ends to 2021-12-31 (19.2%), in two spells, 2002-01 to 2003-09 and 2008-09 to 2010-08, plus 2003-11 alone (one more month, 2023-10, to 2025-09-30). **Written prior (DX23).** (1) *Expected effect:* in the bear state the momentum rank IC turns negative, central **−0.04** (range −0.02 to −0.06); outside it the gate leaves the rank as it is. Daniel & Moskowitz find momentum's beta falls to about −1.5 to −2 in bear markets, so it loses in the rebound that follows, and that its crashes (2009: about −73% in three months for US stock deciles) sit in the bear state; the paper note we hold gives no bear-state mean in a form we can convert to an IC, so −0.04 is our assumption, set below the size of the published crashes because the ETFs are diversified baskets with no short leg of levered losers. The gate's delta IC is the share of dates switched off times the in-state IC: $0.192 \times 0.04 \approx 0.008$. (2) *Power:* `python -m alpha_research.lead power --test condition --scope cross_sectional --n-trials 3` at IC 0.015, the in-regime IC whose delta IC matches ours (see below) → **0.364** on `theme104`, 0.163 on `track_a` (UP-8 conditional table; n_trials 3 = IDEA-064's two P7 looks already in family `xs_momentum` plus this test). The table plants a score that is right in one regime and wrong in the other, with regime spells of about 126 sessions filling half the days, and its delta IC is about half the in-regime IC. At the raw in-regime IC 0.04 it reads 0.925 `theme104` / 0.575 `track_a`, which overstates: our gate is off on 19% of dates, not half. The IC with the same delta as ours is $2 \times 0.008 \approx 0.015$, read above; `theme104` is the nearest studied breadth for 77 names (59.6 on average). By hand the reading is lower again: with a monthly IC standard deviation near 0.29 (from IDEA-064's P7-1: standard error 0.0185 over 252 months), the delta IC has a standard error near $\sqrt{0.192} \times 0.29 / \sqrt{240} \approx 0.008$, an expected $t$ near 0.95 against the one-sided bar near 1.5 (BH-adjusted $p \le 0.067$), a pass probability near 0.29, and nearer 0.2 once the months inside the two spells are counted as correlated. Read as **about 0.2 to 0.36**; the EDA's own P7 looks will add up to two more rows to the family, which lowers it further. (3) *What could raise it:* nothing in this universe adds bear spells before 2022; a longer history of the same baskets (country and sector indices before the ETFs listed) would, and none is in the lake. (4) *Not a repeat:* checked 2026-12-02 against VERDICTS, closed cards and the signal ledger. [VERDICT-001](../brain/VERDICTS.md#verdict-001) (vol-scaled momentum, rejected) scaled a long-only stock book by trailing volatility and was judged on drawdown, which a cash allocation reproduces; this gate is a discrete ex-ante state judged on IC, which exposure does not change. The ledger's conditional tests (`cond_trend_gate_equity_rp`, `cond_vix_term_gate_equity_rp`, `cond_rv_stress_gate_equity_rp`, `cond_sbcorr_gate_6040_bond_leg`, `cond_thresh_disp_gate_track_a_rp`, `cond_vol_blend_track_a_rp`) all gate risk-parity or 60/40 books, none a momentum rank; family `xs_momentum` holds only IDEA-064's two P7 looks. · **2026-12-02 (researcher etf-theme-xs, plan G21, theme-pool triage; no new data read)** · the condition test at n_trials 5 reads 0.2–0.45 in the table, but the evidence is two bear spells and the window after 2021 holds one bear month-end, so a test would re-read the same two spells (the lead's close stands)

**Statement.** Ranking baskets on their past year's return works in normal markets and fails after a long market fall, when the baskets that fell most rebound first. Switching the momentum rank off whenever the market's own two-year return is negative should therefore raise the rank's average information about next month's returns across the theme pool's equity ETFs.

**Thesis.**
- *Economic rationale:* After a long fall the past losers are the high-beta baskets that fell most, and the past winners are the defensive ones that fell least. The momentum rank then holds a large negative bet on the market's next move: when the rebound comes, the losers jump and the winners lag. Daniel & Moskowitz show this state can be read ahead of time from the market's two-year return, and that the momentum premium is not paid for the risk taken in it.
- *What it earns:* **mispricing** — in a bear state the baskets that fell most are under-priced relative to the rank's view, because momentum followers keep shunning them while their rebound is worth most; the gate earns by not holding the rank's view in that state, not by bearing a risk.
- *When it fails:*
  - a fast crash and rebound inside two years leaves the two-year return positive, so the gate never turns off (2020) · proxy `vol_spike`
  - a long fall without a rebound is when momentum pays most, and the gate gives that part up (2008-09 to 2009-02) · proxy `equity_drawdown`
  - the theme pool's losers are diversified baskets, not levered firms, so their beta may not balloon in a bear market and the rebound may not hit the rank · not measurable: no regime proxy marks it; the EDA measures the winners-minus-losers beta inside and outside the bear state instead
  - the crash pattern has been public since 2016 and crash-aware money now trims momentum in bear states, so the rank no longer turns · proxy `post_2021`

**Mechanism — who pays, why it persists.** The payer is the momentum follower who keeps holding last year's winners and avoiding last year's losers through a bear market, and so sells the rebound cheaply to whoever holds the beaten-down baskets. It persists because the bad state is rare (two spells in twenty years here), because a rule that works most of the time is hard to switch off in the one state where it fails, and because the rebound is fast. The gate does not earn a premium of its own: it only stops the base rank from paying in that state.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | Names the state, why the rank's bet turns against it, and who loses in it; not 5 because the mechanism is about levered stocks and the baskets here are not. |
| Durability | **4/5** | Bear markets and rebounds recur, and the paper finds the pattern in every market it reads; not 5 because the effect has been public since 2016. |
| Testability | **4/5** | Every input is in the lake; the gate is off in only two spells before 2022, so one episode can decide the test. |

**Evidence so far.** Published, not ours: Daniel & Moskowitz (2016) find US stock momentum loses heavily in bear-market rebounds (about −91.6% in August–September 1932 and about −73% in March–May 2009 for decile portfolios), its beta falls to about −1.5 to −2 in bear markets, and a rule that cuts it ahead of these states roughly doubles its Sharpe ratio; Moskowitz & Grinblatt (1999) find momentum across industries, the kind of basket the theme pool holds. Ours: IDEA-064's EDA found the theme pool's nearness rank is half 12-1 momentum and half a low-volatility sort, and that after a fall its top is held by defensive baskets (the top third's trailing beta 0.33 below the bottom third's inside the `equity_bear` or `bear_rebound` states, 36 month-ends, against 0.16 below outside); no momentum score has been paired with a forward return for this card.

**To test later.** The EDA (G12) with its plan committed first: whether the winners-minus-losers beta spread widens inside the bear state, and at most two P7 looks, training period only. A conditional test would need a base `signal.yaml` of the 12-1 rank on the 77 ETFs, a registered input for SPY's two-year return, a prior.json and a clear pre-check.

---

<a id="idea-068"></a>
### IDEA-068 · linked-baskets-lead-the-laggard

`signal` · **status: unvalidated** · **11/15**
*source:* Menzly & Ozbas (2010, Journal of Finance, "Market Segmentation and Cross-predictability of Returns"): an industry's return is predicted by the past returns of its supplier and customer industries; Hong, Torous & Valkanov (2007, Journal of Financial Economics, "Do Industries Lead Stock Markets?"); the theme's own thesis (news that crosses industry and country lines is processed slowly)
*applies to:* The same 77 equity ETFs of the theme pool as IDEA-064 (US sectors, industries and themes, single countries and regions, size and style): 22 names with a year of history in 2001, 60.1 on average over 2001–2021, all 77 from 2018. In the literature: US industries linked by input-output tables, 1963–2005.
<!-- edges -->
*related:* [IDEA-055](#idea-055) a narrower link (each market's oil beta times the oil move) that failed its screen on 12 ETFs; this card links every basket to the baskets it moves with · [IDEA-064](#idea-064) the same 77 ETFs; its EDA showed a rank there must not be half momentum or low volatility, which this trait is not
*card:* tradable via `etf` · evidence `novel` · family `xs_momentum` · data `in_lake` · role `alpha`
*sketch:* at each month-end $t$, each basket's linked set is the 5 other baskets whose daily total returns over the prior 252 sessions correlate most with its own, leaving out near-copies (correlation 0.95 or above); $S_{i,t}$ = the mean total return of the linked set over the past 21 sessions; the score is the part of $S$'s cross-sectional rank not explained by the basket's own 21-session return rank (residual of a per-date rank regression), so the basket's own short-term momentum or reversal is not the trait; cross-sectional, 21-session horizon, monthly rebalance. One variant: $k$ = 5, the 0.95 cap and the 252-session window are fixed here and not searched.
*eda:* 2026-12-02 (researcher etf-theme-xs, plan G14) · plan committed and pushed before any data run (DX42), not yet run; two P7 looks planned, training period to 2021-12-31: the score's rank IC, and the same in the less-traded half of the names · [EDA folder](../studies/2026-12-02_eda_idea068_linked_baskets/)
*triage:* 2026-12-02 (researcher etf-theme-xs, plan G14, card goal; written before any score was paired with a forward return: the numbers read from data are rank correlations between month-end traits and the spread of $S$, none with returns ahead) · **written prior; EDA waits on the lead** · blocked by: none · **Live source:** every input is the daily total return of the 77 equity ETFs, yfinance daily bars (`config/universe/etf_lake.yaml`), free and still published, so the lake extends past its last date with the same source; no input is a frozen history. The IBKR cross-check of these bars (L5) is not done yet. · **What the trait is made of (IDEA-064's lesson).** Month-end rank correlations over 252 month-ends to 2021-12-31: the raw linked return $S$ has 0.054 with 12-1 momentum (median 0.037), 0.024 with inverse volatility (1 / 63-session standard deviation; median 0.035), and **0.509 with the basket's own 21-session return** (median 0.531): linked baskets move together, so half of $S$ is the basket's own last month. That is why the score is the residual: its rank correlation is 0.035 with 12-1 momentum, −0.002 with inverse volatility and 0.054 with the own 21-session return. Residual share of $S$ after momentum, inverse volatility and own return: 0.63. The linked set holds 5 names at the median; 0.56 near-copies per name are left out on average. **Fresh window (PP-048):** from 2022-01 to 2025-09-30, 45 month-ends, all with 77 names and a real spread across them: the cross-sectional interquartile range of $S$ is at least 1 percentage point at all 45 (median 2.5 pp, 10th percentile 1.5 pp); before 2022 it is at least 1 pp at 228 of 252 month-ends. **Written prior (DX23).** (1) *Expected effect:* rank IC of the score over the next 21 sessions, central **0.015** (range 0.005 to 0.03). Menzly & Ozbas find a monthly spread of roughly 1% between industries whose linked industries rose and fell most, in US data to 2005 and strongest among stocks few analysts follow; these baskets are liquid ETFs held by arbitrageurs, the links here are statistical rather than input-output, and the effect has been public since 2010, so we take an effect several times smaller; the number is our assumption. (2) *Power:* `python -m alpha_research.lead power --test screen --scope cross_sectional --n-trials 3` at IC 0.015 → **0.189** on `theme104`, 0.154 on `track_a` (UP-26 rule set 2 screen table, IC gate only). The family `xs_momentum` already holds 4 rows (IDEA-064's and IDEA-066's looks), so with this card's two looks the screen would be the 7th row and these numbers overstate. *Beyond the momentum_12_1 baseline:* the score is nearly orthogonal to 12-1 momentum (0.035), so its IC beyond momentum is about its raw IC, 0.015, and the same table reads 0.189 / 0.154. But a cross-sectional screen keeps the rule set 1 baseline rule, a **higher mean IC than each baseline**: in the training data 12-1 momentum's own rank IC on these ETFs is about +0.024 (from the IDEA-066 looks, ledger rows 30 and 31: −0.053 on 46 month-ends, +0.043 on 193). At the central prior the score's IC is below momentum's, so the baseline rule fails whatever the IC gate's power; to pass both, the true IC must be above about 0.025, where the table reads 0.450 / 0.325. Read the chance of a pass as **well under 0.10 at the prior**, about 0.3 only if the effect is at the top of the range. (3) *What could raise it:* a link that is economic rather than statistical (input-output tables, a country trade map) would be closer to the source and less shared with the basket's own return; none is in the lake. A test of the score as an addition to the momentum rank, rather than against it, would face a different bar; that is a design question for the lead. (4) *Not a repeat:* checked 2026-12-02 against VERDICTS, closed cards and the signal ledger. [IDEA-055](#idea-055) (screened FAIL 2026-11-09, rank IC −0.013) linked 12 equity ETFs to one commodity through their oil betas; this card links each basket to its five most co-moving baskets and covers 77 names; the ledger holds no lead-lag or linked-return score on these ETFs, and family `xs_momentum` holds only the four looks of IDEA-064 and IDEA-066. · **2026-12-02 (researcher etf-theme-xs, plan G21, theme-pool triage; no new data read)** · screen against the momentum baseline (about 0.024) with BH within `xs_momentum`: the family's look row 31 (p 0.012) makes BH lenient (a $t$ of about 2.1 passes), but at the prior IC 0.015 the score must also beat momentum's mean IC, so the pass probability is about 0.08 by hand

**Statement.** When the baskets a fund moves with have risen over the past month and the fund itself has not followed, it tends to catch up over the next month. Ranking the theme pool's equity ETFs on the past-month return of their linked baskets, net of their own past-month return, should therefore rank next month's returns.

**Thesis.**
- *Economic rationale:* News that matters to several markets or industries shows up first in the most-watched of them and reaches the others with a delay, because investors specialise: country-fund and sector-fund holders watch their own basket, and the trading that carries the news across is limited. A basket whose linked baskets rose while it did not is priced as if the shared news had not reached it yet.
- *What it earns:* **mispricing** — the lagging basket is under-priced relative to the news already in its linked baskets, because segmented attention delays the adjustment; the score earns that delay, not a risk premium.
- *When it fails:*
  - in a market-wide shock every basket moves on the same news at once, so there is nothing left to diffuse · proxy `vol_spike`
  - when correlations are high across the board the linked set is close to the whole market and the score carries little that is specific · proxy `high_vol`
  - for liquid baskets that arbitrageurs trade against their linked baskets every day, the delay is gone before month-end · not measurable: no regime proxy marks it; the EDA compares the less-traded half of the names (63-session dollar volume) with the rest instead
  - the effect has been public since 2007–2010 and lead-lag trading by fast money has grown · proxy `post_2021`

**Mechanism — who pays, why it persists.** The payer is the holder of a single-country or single-sector basket who reacts to news only when it shows in that basket's own price, and so sells late to (or buys late from) whoever reads the linked baskets first. It persists because tracking every link across 77 baskets is costly, because the move to be captured is small next to each basket's own volatility, and because a relative bet across countries and sectors carries risks a specialist does not want.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | Names who reacts late and why; not 5 because the links here are statistical, not the input-output links of the source. |
| Durability | **3/5** | Attention stays limited, but the effect is published and ETFs are among the most arbitraged instruments. |
| Testability | **4/5** | Every input is in the lake and 45 fresh month-ends carry a real spread; not 5 because the screen's baseline rule is hard to meet at the prior. |

**Evidence so far.** Published, not ours: Menzly & Ozbas (2010) find that linked industries' past returns predict an industry's next-month return, more so where analyst coverage and institutional ownership are low; Hong, Torous & Valkanov (2007) find several US industries lead the market by up to two months. Ours: [IDEA-055](#idea-055) failed its screen with a single oil link on 12 ETFs (rank IC −0.013); no linked-return score has been paired with a forward return on the theme pool.

**To test later.** The EDA (G15) with its plan committed first, if the lead sends it: whether the linked set's return leads the basket's own at daily and weekly lags (cross-autocorrelation), whether the lead is longer for less-traded baskets, and at most two P7 looks, training period only. A screen would need a `signal.yaml` of the score, a prior.json, a clear pre-check and a trial slot, and must beat the momentum_12_1 baseline's mean IC.

---

<a id="idea-069"></a>
### IDEA-069 · calendar-seasons-repeat-across-baskets

`signal` · **status: unvalidated** · **10/15**
*source:* Keloharju, Linnainmaa & Nyberg (2016, Journal of Finance, "Return Seasonalities"; NBER w20815): across 15 developed-country MSCI indexes, 1975–2011, a monthly strategy long the three countries with the highest average same-calendar-month return in earlier years and short the three lowest earned 0.48% a month ($t$ 2.20; same minus other months 0.84%, $t$ 2.76); Heston & Sadka (2008) for single stocks; the research lead's suggestion for this theme
*applies to:* The same 77 equity ETFs of the theme pool as IDEA-064 and IDEA-068 (US sectors, industries and themes, single countries and regions, size and style). The score needs 5 earlier years, so the sample starts 2005-01 with 32 names: 55.5 names on average over the 204 training month-ends to 2021-12-31, all 77 from 2021.
<!-- edges -->
*related:* [IDEA-056](#idea-056) the same score on the 12 core equity ETFs, screened FAIL (rank IC 0.016); this card asks whether the 65 country and industry baskets that test never saw change the answer · [IDEA-064](#idea-064) the same 77 ETFs, where 12-1 momentum sets the bar any rank must clear · [IDEA-074](#idea-074) event dates from the Treasury's announced auctions, not the month of the year · [IDEA-075](#idea-075) event dates from scheduled macro releases, not the month of the year · [IDEA-076](#idea-076) event dates from the monthly option-expiration rule, not the month of the year · [IDEA-077](#idea-077) event dates from the month's turn (its last four and first three sessions), not the month of the year
*card:* tradable via `etf` · evidence `documented` · family `flow_positioning` · data `in_lake` · role `alpha`
*sketch:* IDEA-056's construction unchanged, so nothing is tuned on this pool: at each month-end, each ETF's mean log total return over the 21 sessions that followed the same date in each of up to 20 earlier years (lags of 252 sessions, at least 5), minus its own average 21-session log return over the same years → cross-sectional score across the 77 equity ETFs; 21-session horizon, monthly rebalance; one variant
*eda:* 2026-12-02 (researcher etf-theme-xs, plan G17) · plan committed and pushed before any data run (DX42), not run: the pass probability under the screen's actual rule is under 0.10, so G18 stops here (lead's rule) · [EDA folder](../studies/2026-12-02_eda_idea069_calendar_seasonality/)
*triage:* 2026-12-02 (researcher etf-theme-xs, plan G17, card goal; written before any score was paired with a forward return: the numbers read from data are rank correlations between month-end traits, the breadth and the spread of the score, none with returns ahead) · **written prior; EDA not started (pass probability under the actual rule about 0.04)** · blocked by: none · **Live source:** every input is the daily total return of the 77 equity ETFs, yfinance daily bars (`config/universe/etf_lake.yaml`), free and still published, so the lake extends past its last date with the same source; no input is a frozen history. The IBKR cross-check of these bars (L5) is not done yet. · **What the trait is made of.** Month-end rank correlations over the 204 training month-ends (2005-01 to 2021-12): **−0.019 with 12-1 momentum** (median −0.013) and **0.014 with inverse volatility** (1 / 63-session standard deviation; median 0.030); from 2022 0.007 and 0.012. Residual share after the two: 0.90. The score is its own trait, neither momentum nor low volatility. It turns over fast from one month to the next (rank persistence −0.10 at one month) and repeats at twelve (0.88), as a calendar score should. The cross-sectional interquartile range of the score is 1.7 pp of log return over 21 sessions at the median in training and 1.3 pp from 2022. **Fresh window (PP-048):** from 2022-01 to 2025-09-30, 45 month-ends carry the signal, all with 77 names, averaging 17.1 earlier years each (11.6 in training). **Breadth after the history it needs:** 5 earlier years, so the first scored month-end is 2005-01 (32 names); 36–39 in 2008, 55–57 in 2012, 71–74 in 2018, 77 from 2021; 204 of the 252 training month-ends are scored. **Written prior (DX23).** (1) *Expected effect:* rank IC of the score over the next 21 sessions, central **0.012** (range 0 to 0.025). The source's country result, 0.48% a month with $t$ 2.20 over 433 months on 15 indexes, is roughly a mean rank IC of 0.03 (a $t$ of 2.2 on 433 months with an IC standard deviation of about 0.27 for 15 names). Three things pull it down. The source's own sub-periods show the effect fading: its industry-portfolio seasonality is −0.49% a month ($t$ −1.00) in 2003–2011 and its single-stock seasonality 0.40% ($t$ 1.35), against 0.7–1.9% before. The paper has been public since 2014. And our own test of this exact score on 12 ETFs found 0.016 ($t$ 0.85). The central value is our assumption. (2) *Pass probability under the actual rule (by hand, rule set 2 cross-sectional = the rule set 1 baseline rule):* the screen passes only if (a) the BH-adjusted $p$ across family `flow_positioning` is at most 0.067, (b) its mean IC is above each baseline's, among them momentum_12_1's (about **0.024** in training on these ETFs, from the IDEA-066 looks: −0.053 on 46 month-ends and +0.043 on 193, weighted), and (c) its spanning alpha against each baseline is above zero. The family holds four screens (ledger rows 13, 17, 21, 26; $p$ 0.082, 0.949, 0.112, 0.198) and an honest `n_trials` of 15 (IDEA-056's 14 plus this universe). So with the BH adjustment ($p \times 15$ when this spec ranks first) the one-sided $p$ must be about 0.0045 or lower, a $t$ of about 2.6. Simulated with 249 month-ends (2005-01 to 2025-09) and an IC standard deviation of 0.22 (from the IDEA-066 looks), counting (a) and (b) only, so an upper bound: **0.036 at the central 0.012**, 0.107 at 0.02 and 0.185 at 0.025. Read the chance as **about 0.04**, under 0.10, so the EDA (G18) does not start. `python -m alpha_research.lead power --test screen --universe theme104 --scope cross_sectional --n-trials 15` (IC gate only, table stops at 7 trials, overstates) at IC 0.012 → **0.151** (0.450 at 0.025). (3) *What could raise it:* a longer history of the same baskets (the underlying indexes go back decades; the ETFs start 1996–2011) would add month-ends and years per score, but no index history is in the lake; a family of its own (seasonal risk premia, as the source reads it) would drop the BH multiplier from 15 to 1, but IDEA-056 put this mechanism in `flow_positioning` and moving it now would be family shopping, so it is not done here. (4) *Not a repeat:* checked 2026-12-02 against VERDICTS, closed cards and the signal ledger. The mechanism is IDEA-056's (screened FAIL 2026-11-10, rank IC 0.016, $t$ 0.85, [VERDICT-016](../brain/VERDICTS.md#verdict-016): "the cross-section itself has little room"). That test ranked 12 ETFs (US size and style, five broad regions); its counted variants were 12 equity ETFs or the 30-ETF core pool of the time, never this 77-name pool. This card would rank 77, of which 65 that test never saw, among them about 26 single countries and regions, the asset class the source found the effect in. The ledger holds no other calendar score. · **2026-12-02 (lead): closed at triage, no trial**: pass probability about 0.04 under the cross-sectional rule (BH within `flow_positioning` plus mean IC above momentum's); the family and the bar are owner questions

**Statement.** A basket that has done well in the coming month of the year in earlier years, relative to its own average, tends to do well in that month again. Ranking the theme pool's equity ETFs on their same-window return in up to 20 earlier years, net of their own average, should rank next month's returns.

**Thesis.**
- *Economic rationale:* Some risks are concentrated at fixed points of the calendar (fiscal year ends, dividend and earnings seasons, tax dates, index and mandate reviews), and countries and industries differ in how exposed they are to each, so the premium a basket pays is not spread evenly through the year.
- *What it earns:* **risk premium** — a seasonal premium for carrying a basket through the months when its own calendar risks fall, paid by holders who want out of it then.
- *When it fails:*
  - a market-wide crash, when the common factor swamps any seasonal difference · proxy `equity_bear`
  - high volatility, when a month's noise dwarfs a seasonal spread of a fraction of a percent · proxy `high_vol`
  - US sector, style and theme baskets share one calendar (one fiscal year, one tax year), so their seasonal differences are small · not measurable: no regime proxy marks it; the EDA compares the country and region baskets with the US baskets instead
  - the effect fades once published (the source's 2003–2011 sub-period already shows it) · proxy `post_2021`

**Mechanism — who pays, why it persists.** The payer is the investor who leaves a market in its risky stretch of the year, or rebalances by the calendar whatever the price: a Japanese fiscal-year end in March, the spring dividend season in Europe, US year-end tax selling. It persists because the spread is small next to monthly noise, so few investors hold a seasonal book long enough to collect it, and because the cross-sectional bet carries each basket's full idiosyncratic risk.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | Seasonal risk premia are a named channel, but which risk drives each month is not pinned down. |
| Durability | **3/5** | Calendar risks stay, but the source's own last sub-period shows the effect fading after publication. |
| Testability | **4/5** | Every input is in the lake and 45 fresh month-ends carry it; not 5 because the screen's bar (BH over 15 trials and the momentum baseline) leaves a pass chance of about 0.04 at the prior. |

**Evidence so far.** Published, not ours: Keloharju, Linnainmaa & Nyberg (2016) find same-calendar-month seasonality across 15 country indexes (0.48% a month, $t$ 2.20, 1975–2011) and commodities, but not in industry portfolios after 2003; Heston & Sadka (2008) find it in US single stocks for up to 20 annual lags. Ours: [IDEA-056](#idea-056) screened this score on 12 core equity ETFs, FAIL (rank IC 0.016, $t$ 0.85, BH $p$ 0.92), where the baselines were also about zero; no seasonal score has been paired with a forward return on the theme pool.

**To test later.** Only if the lead finds a different bar or more history: the EDA plan is committed (who, pressure, trace, two P7 looks on training data, four failure rows). A screen would need a `signal.yaml` of IDEA-056's function on the 77 names with `n_trials` 15, a prior.json, a clear pre-check and a trial slot.

---

<a id="idea-070"></a>
### IDEA-070 · basket-momentum-pauses-after-a-losing-month

`regime` · **status: unvalidated** · **10/15**
*source:* Ehsani & Linnainmaa (2022, Journal of Finance, "Factor Momentum and the Momentum Factor"); Gupta & Kelly (2019, Journal of Portfolio Management, "Factor Momentum Everywhere"): a factor's return over the past month predicts its return over the next, most strongly at the one-month lookback; the research lead's suggestion for this theme
*applies to:* The 12-1 momentum rank across the theme pool's 77 equity ETFs (the same base Y as IDEA-066's proposed condition spec). The gate is one state for the whole market, read from the momentum spread itself; it is scored from 2001-02.
<!-- edges -->
*related:* [IDEA-066](#idea-066) the same base Y with a slow gate (the two-year bear state, two spells) that the lead closed; this gate changes state every 2.4 months on average · [IDEA-064](#idea-064) the same 77 ETFs, whose EDA showed 12-1 momentum is the rank to beat there
*card:* tradable via `etf` · evidence `novel` · family `xs_momentum` · data `in_lake` · role `conditioner`
*sketch:* base Y = the 12-1 momentum rank (total return from 252 to 21 sessions back) across the 77 equity ETFs at each month-end, 21-session horizon; conditioner X = the momentum spread over the past 21 sessions: the equal-weight total return of the top third by the previous month-end's 12-1 rank minus the bottom third → gate 1 (Y on) when the spread is positive, 0 (Y flat) when it is negative, one state broadcast to every name; conditional mode, primary metric delta IC. One variant: the one-month lookback (the source's strongest), the third cut and the zero threshold are fixed here, not searched.
*eda:* 2026-12-02 (researcher etf-theme-xs, plan G19) · plan committed and pushed before any data run (DX42), not run: the condition test's power at the prior is under 0.10, so G20 stops here (lead's rule) · [EDA folder](../studies/2026-12-02_eda_idea070_factor_momentum_gate/)
*triage:* 2026-12-02 (researcher etf-theme-xs, plan G19, card goal) · **written prior; EDA not started (condition-test power about 0.07 at the prior)** · blocked by: none · **Live source:** every input is the daily total return of the 77 equity ETFs, yfinance daily bars (`config/universe/etf_lake.yaml`), free and still published; no input is a frozen history. The IBKR cross-check (L5) is not done yet. · **Gate states (descriptive).** Training, 2001-02 to 2021-12: 251 month-ends, 137 on and 114 off, **102 state changes**, mean run 2.4 months, longest off run 9. Fresh window (PP-048), 2022-01 to 2025-09-30: 45 month-ends, 25 on and 20 off, **20 state changes** (the lead's line is 12), mean run 2.1, longest off run 5. **Overlap with IDEA-066's gate:** in training the gate is off at 26 of the 46 bear-state month-ends (57%) and at 84 of the 194 others (43%); 84 of its 114 off months lie outside the bear state; in the fresh window the bear state holds one month-end. The two gates are close to independent. **Disclosed before the prior:** while counting states, the descriptive script also printed the lag-1 autocorrelation of the monthly momentum spread in training, **0.14**. That pairs the gate's input with the next month's spread, so it is in effect an uncounted look at this card's effect; it is reported here and was in view when the prior below was written. Lead's ruling (2026-12-02): it pairs the gate's input with next month's spread, so it counts as one look in the `xs_momentum` family for any later spec that uses a factor-momentum gate on 12-1 momentum. **Written prior (DX23).** (1) *Expected effect:* delta IC of the gated Y over the ungated Y at 21 sessions, central **0.002** (range −0.004 to 0.008). The arithmetic: a month the gate is off counts as IC 0 (the book is flat), so delta IC = −(share of off months) × (Y's mean IC in off months). With Y's mean IC about 0.024 on these ETFs (the IDEA-066 looks), an IC standard deviation about 0.22, and the spread's sign carrying an autocorrelation $\rho$, Y's IC in off months is about $0.024 - 0.8 \times 0.22\rho$; it turns negative only for $\rho$ above about 0.14. The sources' one-month factor autocorrelations are of the order of 0.1 (Gupta & Kelly, across many factors), which gives a delta IC slightly below zero; the 0.14 seen here gives about zero. The central value is our assumption. (2) *Power:* `python -m alpha_research.lead power --test condition --universe theme104 --scope cross_sectional --n-trials 7` (honest n_trials 7: the four `xs_momentum` looks of IDEA-064 and IDEA-066, two for this EDA and the test; the table runs out at 3 trials, so it overstates) at IC 0.002 → **0.074**; at 0.005 → 0.141, at 0.01 → 0.253. Under 0.10 at the prior, so the EDA (G20) does not start. (3) *What could raise it:* a gate that is off when momentum reverses rather than when it merely pauses: a flat book gains only from months where Y's IC is negative. A scaled position (half size off) would not raise delta IC either. A gate built on a state where momentum crashes and that also changes often is not in the literature this card read; it is a question for the lead. (4) *Not a repeat:* checked 2026-12-02 against VERDICTS, closed cards and the signal ledger. [IDEA-066](#idea-066) gated the same Y on SPY's two-year return (closed by the lead: two bear spells); this gate is the momentum spread's own last month and overlaps that state only weakly; the ledger holds no factor-momentum gate and no condition test on these ETFs. · **2026-12-02 (lead): closed at triage, no trial**: condition-test power about 0.07 at the prior

**Statement.** When the momentum spread across the theme pool's equity ETFs lost money over the past month, the 12-1 momentum rank is less useful over the next month, so switching it off for that month should raise its average information.

**Thesis.**
- *Economic rationale:* Momentum profits come in streaks: the flows and slow reaction that drive basket momentum move in waves, so a losing month for the spread often marks a turn in leadership, when last year's winners stop leading for a while.
- *What it earns:* **mispricing** — the gate avoids months when the 12-1 rank points the wrong way after a turn; it adds no premium of its own.
- *When it fails:*
  - in choppy markets the spread's sign flips at random and the gate only adds turnover · proxy `high_vol`
  - after a bear market the rebound turns the spread negative for months, a state IDEA-066 already covers · proxy `equity_bear`
  - factor momentum has been public since 2019 and is traded by factor-timing funds · proxy `post_2021`

**Mechanism — who pays, why it persists.** The payer is the momentum holder who keeps the full rank through a turn in leadership and gives back part of the year's gain to traders who rotate early. It persists because a one-month signal is noisy, so few hold a timing rule long enough to trust it, and because switching off costs the months when the pause is only noise.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | Streaks in factor returns are documented, but why a losing month should make the next one negative for basket momentum is not pinned down. |
| Durability | **3/5** | Published since 2019 and cheap to trade; the state is common, so it is not a rare-event effect that survives by being rare. |
| Testability | **4/5** | Every input is in the lake and the gate changes state 20 times in the fresh window; not 5 because a flat gate gains little unless momentum reverses in the off months. |

**Evidence so far.** Published, not ours: Ehsani & Linnainmaa (2022) find factors' own past returns predict their next returns and that momentum in single stocks partly reflects factor momentum; Gupta & Kelly (2019) find the one-month lookback strongest across 65 factors. Ours: the IDEA-066 looks put Y's training IC at −0.053 in the bear state and +0.043 outside; the momentum spread's lag-1 autocorrelation in training is 0.14 (seen while counting gate states, disclosed above).

**To test later.** Only if the lead finds the arithmetic wrong or a reversal gate: the EDA plan is committed (who, pressure, trace, two P7 looks on training data, three failure rows). A condition test would need a `condition.yaml`, a prior.json, a clear pre-check and a trial slot.

---

<a id="idea-071"></a>
### IDEA-071 · daily-trend-direction-with-vol-sizing-per-etf

`signal` · **status: graveyard** · **10/15**
*source:* the owner's direction for theme etf-daily-timing (DX61, 2026-12-03): fast and slow trend as the features of one ML model, and a second ML model on volatility features for the size; Moskowitz, Ooi & Pedersen (2012, Journal of Financial Economics, "Time Series Momentum"); Levine & Pedersen (2016, Financial Analysts Journal, "Which Trend Is Your Friend?"); Garg, Goulding, Harvey & Mazzoleni (2021, Financial Analysts Journal, "Momentum Turning Points"); Moreira & Muir (2017, Journal of Finance, "Volatility-Managed Portfolios"); Cederburg, O'Doherty, Wang & Yan (2020, Journal of Financial Economics, "On the Performance of Volatility-Managed Portfolios")
*applies to:* each of the 104 core ETFs (`config/universe/core_etfs.yaml`, the universe's core list) timed on its own, daily: long or cash, size between 0 and 1, decided after the close. 44 of the 104 trade freely; 60 carry the 30-day per-lot hold (DX38), which the engine applies (counts only). Model data from 2008-01 (VIX3M starts 2007-12).
<!-- edges -->
*related:* [IDEA-037](#idea-037) monthly trend rules on Track A: positive IC, lost to equal weight and inverse vol, the edge was drift · [IDEA-047](#idea-047) a VIX/VIX3M gate on a book, FAIL, kept as a conditioner · [IDEA-048](#idea-048) fast and slow vol memory, FAIL; the sizing model uses both speeds as features, not as a rule · G38 (`knowledge/studies/2026-12-03_ml_signal_demo/`) monthly ML on this panel, one counted look where features overlap
*card:* tradable via `etf` · evidence `novel` · family `ts_momentum` · data `in_lake` · role `alpha`
*sketch:* per ETF $i$ and day $t$: direction model = LightGBM classifier trained on all 104 ETFs together (owner 2026-12-03, via the lead), with a six-class asset tag and no ticker feature, on fast and slow trend features only (returns over 5 to 252 sessions, EWMAC 8/32 to 64/256 over vol, distance from the 50- and 200-session averages, 20- and 120-session breakout position, fast/slow disagreement), label = sign of the next-10-session excess return over cash, $d_{i,t} = 1$ if $p_{i,t} > 0.5$; sizing model = LightGBM regressor, same pooling, on log VIX, VIX/VIX3M and the ETF's realised vol at 5, 21, 63 and 252 sessions, label = log realised vol over the next 10 sessions, $s_{i,t} = \min(1, \sigma^{*}_i / \hat\sigma_{i,t})$; weight $w_{i,t} = d_{i,t}\, s_{i,t}$, unshifted. Walk-forward with yearly refits, purge and embargo of 10 sessions, sample-uniqueness weights (AFML ch. 4 and 7). Settings fixed in the EDA plan, no tuning on real data. Read against: the same average exposure held all the time, the plain fast and slow trend rules, a plain vol target, and the drift-only null.
*eda:* 2026-12-03 (researcher ml-signal-demo, plan G39) · recommends: `close` · input links hold (trend agreement 62%, vol persistence 0.60, short VIX bursts), but synthetic power at the plausible IC 0.01 is 0/20 through the exact pipeline (stop line 0.20, theme stop condition 2), and an oracle trading the planted signal shows no book alpha after costs; no P7 look spent (3 unused) · **lead decision: close (lead, 2026-12-03)** · theme etf-daily-timing closed 2026-12-03 (G40, [VERDICT-019](../brain/VERDICTS.md#verdict-019)): stop condition 2 cleared by review theme_stop-7; the test's own null is off-centre (oracle gross alpha −0.89% a year at no edge), so costs eat the edge for the ML book only (turnover 18) · [EDA folder](../studies/2026-12-03_eda_etf_daily_timing/)
*triage:* 2026-12-03 (researcher ml-signal-demo, plan G39, card goal; written before any score of this card was paired with a forward return) · **written prior; EDA concluded (recommendation spec)** · blocked by: none · **Live source:** every input is free and still published: the ETFs' daily total returns from yfinance (lake `tr_index`), and FRED VIXCLS, VXVCLS and DTB3 through `get_data` with `pit=True`; no input is a frozen history. · **Written prior (DX23).** (1) *Expected effect:* the timing part beyond each ETF's drift, as a pooled within-ETF IC of the direction score against the next-10-session excess return: central **0.01** (range 0 to 0.02). Basis: G38 found the timing part of monthly ML scores on this panel at IC 0.015–0.030 ($t$ 0.8–1.9), with the models only about 0.009 above plain 12-1 momentum and at the 80th–100th percentile of a drift-only null; VERDICT-014 says time-series IC on long-only ETFs is mostly drift. The central value is our assumption. The sizing model is expected to add return per unit of risk, not return: its slope on forward returns is expected near zero (VERDICT-001: the drawdown cut from vol scaling is mostly lower exposure). (2) *Power:* `python -m alpha_research.lead power --test screen --universe theme104 --scope time_series --ic 0.01 --n-trials 8` (honest n_trials 8: three IDEA-037 rows in `ts_momentum`, G38's look, three P7 looks, the screen; the table stops at 7 trials, so it overstates) → **0.287**; at 0.005 → 0.144, at 0.015 → 0.431. Two more reasons it overstates: the table plants zero-mean scores, while a long-or-cash score is long-biased, so the binding test is the spanning alpha against the same exposure held all the time ($t \ge 1.645$, UP-26 calibration §1.1); and the 30-day hold slows 60 of the 104 names. The EDA's own synthetic power check through the exact pipeline (plan §8) replaces this number before any real look; under 0.20 at IC 0.01 stops the theme. (3) *What could raise it:* restricting the book to the 44 names without the hold (cheaper daily trading); a longer label horizon if the synthetic check shows 10 sessions too noisy (decided on synthetic data only); the drift break-even of VERDICT-017 still applies to any long-or-cash rule. (4) *Not a repeat:* checked 2026-12-03 against VERDICTS, closed cards and the signal ledger. The ledger's `ts_momentum` rows are IDEA-037's three monthly rules on Track A; no spec on origin/main times single ETFs daily (19 rebalance every 21 days, one every 5, one daily, the 60/40 rebalance flow). VERDICT-017 (theme trend-meta-ts) closed a meta-label on a trend rule at triage (power 0.03) and released this card number unused; this card is a direction model plus a separate sizing model, read against the same-exposure baseline from the start. G38 was monthly and cross-sectional.

**Statement.** Timing each core ETF daily, long when an ML model of fast and slow trend says the next two weeks should beat cash and sized down when a second ML model predicts high volatility, earns more per unit of risk than holding the ETF all the time at the same average exposure.

**Thesis.**
- *Economic rationale:* Prices move on for weeks after news because many investors react slowly, and volatility-targeting, risk-parity and drawdown-limited books must sell after volatility rises and buy back after it falls, whatever the price. Volatility clusters, while expected returns over the next days do not rise with it, so less exposure in high-vol spells costs little return and removes much risk.
- *What it earns:* **both** — a mispricing (slow reaction leaves the trend in prices for weeks) and a risk premium (the timer provides liquidity to forced sellers late in a move and bears the risk of trend reversals).
- *When it fails:*
  - V-shaped turns, when the trend is still down as prices rebound · proxy `bear_rebound`
  - volatility spikes that reverse at once, so the sizing model sells the low · proxy `vol_spike`
  - choppy, trendless stretches, where the fast rule flips often and pays costs for nothing · not measurable: no regime proxy marks trendless markets; the EDA measures the fast rule's 63-session flip count instead
  - trend following and vol targeting are public and crowded, so the effect may have weakened · proxy `post_2021`
  - daily turnover costs, and the 30-day hold on 60 names, eat the edge · not measurable: it is a cost, not a market state; the EDA measures the cost drag at 1x to 3x costs instead

**Mechanism — who pays, why it persists.** The payer is the investor who sells late into a fall or is forced to cut at the low by a volatility or drawdown limit, and the one who buys late into a rise. It persists because the forced sellers' rules are mandated (risk budgets, leverage limits), and because daily timing costs money and gives up drift in cash days, so few hold it long enough to collect a small edge.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | Slow reaction and forced de-levering are named channels for time-series trend and vol management; how much survives beyond each ETF's drift is not pinned down. |
| Durability | **3/5** | The forced flows are mandated and stay, but trend and vol-target trading are public and crowded since the 2010s. |
| Testability | **4/5** | Every input is free and in the lake, with ten test years of daily data on 104 ETFs; not 5 because the screen's power at the prior is about 0.29 and overstated (long bias, the hold). |

**Evidence so far.** Published, not ours: Moskowitz, Ooi & Pedersen (2012) find time-series momentum in 58 futures and forwards; Levine & Pedersen (2016) show trend rules of different speeds are close relatives; Garg et al. (2021) find that blending fast and slow trend helps at turning points; Moreira & Muir (2017) find vol-managed factor portfolios raise Sharpe ratios, while Cederburg et al. (2020) find the gain does not hold out of sample for many portfolios. Ours: IDEA-037's monthly trend rules had positive IC on Track A but lost to equal weight and inverse vol; G38's monthly ML timing part was small beyond drift and momentum; VERDICT-001 and VERDICT-002 found vol scaling's drawdown cut was lower exposure.

**To test later.** The EDA (G39 part 2): descriptive checks, the synthetic power check through the exact pipeline, then three P7 looks on training data. A screen would need a `signal.yaml` with `gate_rules: 2` and `n_trials` 8, a prior.json, a clear pre-check and a trial slot, and only after the lead's EDA decision.

---

<a id="idea-072"></a>
### IDEA-072 · momentum-ranked-within-each-asset-class

`signal` · **status: unvalidated** · **11/15**
*source:* Asness, Moskowitz & Pedersen (2013, Journal of Finance 68(3), "Value and Momentum Everywhere"): 12-1 momentum ranked within each asset class, Table I Panel B (pp. 942–943), read from the paper; the G43 power scout ([study](../studies/2026-12-03_power_scout_within_class/)), where this lens is the one of two that reached the scout's 0.20 line; the research lead reserved the number for G43
*applies to:* The 104 core ETFs (`config/universe/core_etfs.yaml`) ranked within each of their six asset classes — US sectors and themes (39), international equity (27), US broad and style (11), commodities (10), rates (9), credit (8) — and pooled. 44 of the 104 trade freely; 60 carry the 30-day per-lot hold (DX38), which a monthly book may meet on some lots (counts only). In the literature: country equity indices, government bonds, currencies and commodity futures, 1972–2011.
<!-- edges -->
*related:* [IDEA-058](#idea-058) the same within-class ranking on the same six classes, with minus skewness as the score; the G42 scout put that lens at 0.175 · [IDEA-064](#idea-064) the other own-history momentum rank; ranked within the three equity classes it reached 0.170 in the same scout (G43), below the line · [IDEA-066](#idea-066) the same 12-1 score ranked across the 77 equity ETFs only, used as the base of a gate (closed); this card ranks inside each class and is the alpha itself
*card:* tradable via `etf` · evidence `novel` · family `xs_momentum` · data `in_lake` · role `alpha`
*sketch:* at each month-end, each ETF's total return from 252 to 21 sessions back → rank-z within its asset class (classes with at least 3 live names) → pooled; 21-session horizon, monthly rebalance; the book is the top third of each class, equal weight, read against the equal-weight book of the same names and against the screen's universe-wide `momentum_12_1` baseline. One variant, fixed here, not searched.
*eda:* 2026-12-03 (researcher ml-signal-demo, plan G43) · plan committed before any data run (DX42), not run · **held: owner decision on the screen's baseline comparison (PP-090)** (lead, 2026-12-03 16:38 SGT): no data run and no P7 look until the owner decides how the baseline comparison treats drift · [EDA folder](../studies/2026-12-03_eda_idea072_momentum_within_class/)
*triage:* 2026-12-03 (researcher ml-signal-demo, plan G43, card goal; written before any score of this card was paired with a real forward return: the only real data read were the shapes of the simulated worlds, to 2021-12-31) · **written prior; EDA plan committed, held (PP-090)** · blocked by: none · **Live source:** every input is the daily total return of the 104 core ETFs, yfinance daily bars (lake `tr_index`), free and still published; no input is a frozen history. The IBKR cross-check is not done. · **Written prior (DX23).** (1) *Expected effect:* pooled within-class rank IC at 21 sessions, central **0.0185** (range 0.008 to 0.03). Read from AMP (2013) Table I Panel B, the momentum Factor portfolio's Sharpe ratio per class, with $IC = SR/\sqrt{12N}$ and halved for the time since publication (McLean & Pontiff 2016): country indices SR 0.63, N 18 → 0.0429 → **0.0214** (our three equity classes); fixed income SR 0.17, N 10 → 0.0155 → **0.0078** (rates, credit); commodities SR 0.51, N 27 → 0.0283 → **0.0142**; name-weighted over the 104 → 0.0185. (2) *Power:* G43 simulated worlds, 200 per strength, bars at the 95th percentile of 200 strength-0 worlds, power = both the IC NW $t$ and the book's spanning-alpha $t$ over their bars: **0.205** [0.155, 0.266] at the calibrated strength (realised IC increment 0.018), 0.605 at twice. **Under the screen's actual cross-sectional rule it is about 0.035:** rule set 1's `ic_and_spanning`, kept by rule set 2, also asks the spec's mean raw IC to beat the universe-wide `momentum_12_1` baseline. In the same worlds that baseline's raw IC is higher than this card's even with no effect planted (0.031 against 0.023), because ranking across classes picks up the classes' different average returns (the drift seen in G42); the card beats it in 32% of calibrated worlds. That rule is a gate matter for the owner, not for this card; it is reported, not changed. (3) *What could raise it:* a baseline rule for within-class specs that does not reward the classes' different average returns (owner's gate decision; not computed here); twice the IC (0.605); more names per class. (4) *Not a repeat:* checked 2026-12-03 against VERDICTS, closed cards and the signal ledger. [VERDICT-016](../brain/VERDICTS.md#verdict-016) ranked 12 core equity ETFs, 7 of them US styles, in one cross-section; this card ranks 104 names inside six classes, where the G42 scout put the effective breadth at about 48 bets against about 14 across classes. [VERDICT-014](../brain/VERDICTS.md#verdict-014) is time-series timing whose IC was drift; ranking within class removes each class's drift and the null-centred bar handles what is left. IDEA-066 and IDEA-070 are gates on a 12-1 rank across 77 equity ETFs. The US broad and style class (11 names) is kept: AMP rank in every class, and dropping it would choose by an earlier result. · n_trials for any spec to be counted from the `xs_momentum` rows of the signal ledger before a spec is written.

**Statement.** Within each asset class, the ETFs with the highest return over the past year, skipping the last month, go on to beat the class's laggards over the next month. Ranking the 104 core ETFs on 12-1 momentum inside their own class, and pooling the six classes, should rank next month's returns.

**Thesis.**
- *Economic rationale:* Money moves into last year's winning funds inside an asset class months after the news (delegated managers chase performance; Vayanos & Woolley, cited by AMP p. 933), so prices under-react to class-relative news and catch up. Momentum also loads on funding liquidity risk (AMP p. 931): it loses when leveraged capital must cut at once.
- *What it earns:* **both** — a mispricing (slow-moving capital under-prices the class's recent winners relative to its losers) and a risk premium (the holder bears the crash risk of a funding-liquidity shock, paid by the investors who sell into it).
- *When it fails:*
  - after a bear market the rebound lifts the class's losers first, so the rank points the wrong way · proxy `bear_rebound`
  - a funding-liquidity shock unwinds momentum books together · proxy `vol_spike`
  - in high volatility names inside a class move together and the class-relative rank has little to sort · proxy `high_vol`
  - momentum across asset classes is published and traded by many managed-futures and factor funds · proxy `post_2021`

**Mechanism — who pays, why it persists.** The payer is the slow allocator who moves into a class's winning fund after the gain and out of its loser after the loss, and the leveraged holder forced to sell in a funding shock. It persists because the class-relative spread is small next to each class's own move, so few hold it long enough to collect, and because its crash risk arrives exactly when capital is scarce.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | Slow-moving capital and funding liquidity are named channels with evidence in every asset class AMP test; how much survives in ETFs of the same class is not pinned down. |
| Durability | **3/5** | The flows are mandated and stay, but the effect is published since 2013 and widely traded. |
| Testability | **4/5** | Every input is free and in the lake; not 5 because the scout's power is at the 0.20 line and the screen's baseline rule cuts it to about 0.035. |

**Evidence so far.** Published, not ours: AMP (2013) find the momentum Factor portfolio's Sharpe ratio is 0.63 in country indices, 0.51 in commodities, 0.32 in currencies and 0.17 in government bonds (Table I Panel B), and 0.62 for the other asset classes combined. Ours: none on real returns. G42 put the same score ranked across 114 ETFs at power 0.105 (its effective breadth about 14); G43 ranked within class reaches 0.205.

**To test later.** Only on the lead's decision, given the baseline-rule finding: the EDA plan is committed (who, pressure, trace, three failure rows, two P7 looks on training data, the second against the universe-wide 12-1 rank). A screen would need a `signal.yaml` with `gate_rules: 2`, an honest `n_trials`, a prior.json, a clear pre-check and a trial slot.

---

<a id="idea-073"></a>
### IDEA-073 · hedgers-pay-across-commodity-and-treasury-etfs

`signal` · **status: unvalidated** · **10/15**
*source:* the research lead's theme seed (theme futures-premia, 2026-12-07, owner direction DX92 "期货持仓 → ETF"); Keynes (1930), Bessembinder (1992), de Roon, Nijman & Veld (2000), Basu & Miffre (2013); against: Gorton, Hayashi & Rouwenhorst (2013); the lead reserved the number for G61
*applies to:* The CFTC markets that have a single-market long ETF in the lake, one ETF per market: 10 commodity futures (gold GLD, silver SLV, copper CPER, platinum PPLT, palladium PALL, WTI crude USO, natural gas UNG, corn CORN, soybeans SOYB, wheat WEAT) and 4 Treasury futures (2-year SHY, 5-year IEI, 10-year IEF, bond TLT): 14 markets. Left out: basket ETFs (DBA, GSG, DBO), second ETFs on a market already covered, and the six currency futures, which have no currency ETF in the lake. Which of the 14 carry the DX38 30-day hold is worked out at run time (counts only). In the literature: 20 to 30 commodity and financial futures, 1986 to the 2010s.
<!-- edges -->
*related:* [IDEA-061](#idea-061) the same payer sorted across 10 commodity futures, closed at triage for breadth (power 0.115) · [IDEA-060](#idea-060) the same payer read from the curve, as a gate on one sleeve · [IDEA-053](#idea-053) curve carry ranked on five commodity ETFs (FAIL), the curve side this score must add to · [IDEA-067](#idea-067) carry ranked across the 39 CME roots, the futures form of the same payment
*card:* tradable via `etf` · evidence `novel` · family `carry` · data `reachable` · role `alpha`
*sketch:* weekly CFTC legacy futures-only report: commercial short minus commercial long over their sum, per market, dated at its Friday release and used from the next session; trailing 52-week mean; at each month end rank the 14 markets, map each to its ETF; long the top third (hedgers most net short) at equal weight, read against the equal-weight hold of the 14; 21-session horizon, monthly rebalance. One variant, fixed here, not searched.
*eda:* 2026-12-07 (researcher ml-lit-basis, goal G61) · plan committed and pushed before any data run (DX42), descriptive only, no P7 look, no trial · COT ingested from the CFTC history files and verified WARN, 0 FAIL (owner sign-off pending) · researcher's **recommend `conditioner`** (lead decides) · the chain holds (commercials net short in 7 of 10 commodities, speculators mirror them at −0.93, link to carry 0.12, ETFs track their futures at 0.90 to 0.99), but the 14-market ranking is nearly a fixed tilt (rank autocorrelation 0.99 at 1 month, 0.85 at 12; 72% of its ranks explained by beta, momentum, carry, volatility and a Treasury dummy) on **5.78 effective bets**; in Treasuries commercials are net long most weeks, and in crude and gas the legacy commercial line is not the producers · [EDA folder](../studies/2026-12-07_eda_idea073_cot_hedging_pressure/)
*triage:* 2026-12-07 (researcher ml-lit-basis, goal G61, card goal; written before any COT record or ETF return of this card was loaded) · **written prior; EDA next** · blocked by: none (the COT reports are free; their ingest is part of G61) · **Live source:** the COT reports are published by the CFTC every Friday, free, and the same files carry the history from 1986 (live source); the 14 ETFs' daily bars come from yfinance (lake `tr_index`), free and still published; no input is a frozen history. · **Written prior (DX23).** (1) *Expected effect:* monthly rank IC at 21 sessions, central **0.015** (range 0.005 to 0.03). Source: [IDEA-061](#idea-061)'s prior from Basu & Miffre (2013): long-short hedging-pressure sorts on 25 to 30 commodities earn a Sharpe ratio of roughly 0.5 to 0.8 in sample (figures as recalled there, to be read from the paper before any spec), so $IC \approx SR/\sqrt{12N} \approx 0.03$; halved for a sample after publication and for ETFs that drift from the futures (rolls and fees in the commodity ETFs, cash bonds in the Treasury ETFs) → 0.015. The Treasury half carries the weaker prior: in financial futures the legacy commercial class holds dealers and asset managers, not only hedgers. (2) *Power:* lead power (2026-12-07, `python -m alpha_research.lead power`, UP-26 rule set 2 screen table): test `screen`, universe `track_a` (18 names, the nearest studied breadth to these 14), scope `cross_sectional`, IC 0.015, n_trials 12 → **0.134**, overstated (the table stops at 7 trials); at IC 0.03 it is 0.375. (3) *What could raise it:* breadth: the six currency futures traded through currency ETFs (free yfinance bars, not in the lake; an ingest the lead decides) take the cross-section to 20 markets; the effective breadth the EDA measures decides whether the 14 names are 14 bets (metals, grains and the four Treasuries move in clusters); an effect at full published strength (0.375 at IC 0.03). n_trials: [IDEA-061](#idea-061)'s honest count of 12 in family `carry` (IDEA-053's 8 plus four variants), recounted from the ledger before any spec. (4) *Not a repeat:* checked 2026-12-07 against VERDICTS, closed cards and the signal ledger. Nearest: [IDEA-061](#idea-061), the same payer sorted across 10 commodity futures, closed at triage for breadth and for want of the COT data; this card adds the four Treasury markets, trades through ETFs with live sources, and ingests the COT data. [IDEA-040](#idea-040) (FAIL) used a replicated trend-follower position, not the COT, and read crowding, not a hedging premium. SCREEN-053 (FAIL) ranked curve carry on five commodity ETFs; the EDA's redundancy panel puts this score against carry and momentum.

**Statement.** In a futures market, the side that must hedge pays the side that need not. Where commercial hedgers are heavily net short, the long side earns a premium, and an ETF that holds the long futures (or the bonds behind them) collects part of it. Ranking the 14 markets by how one-sided their hedgers have been over the past year should rank the next month's returns of their ETFs.

**Thesis.**
- *Economic rationale:* A producer, merchant or bond holder who must fix a price sells futures whatever the expected return, because the business or mandate cannot carry the price risk; a speculator takes the other side only if paid, through a futures price set below the expected spot. The more one-sided the hedging, the larger the payment, so markets ranked by net hedger shortness should rank next returns.
- *What it earns:* **risk premium** — the holder bears the price risk the hedgers shed and is paid by them; the payment grows with the hedging that has to be absorbed.
- *When it fails:*
  - index and trend capital, not hedgers, sets the marginal price, so the hedgers' demand is absorbed cheaply · proxy `post_2021`
  - a demand collapse takes every commodity down together and the long side loses with the rest · proxy `equity_bear`
  - a dollar rally lowers dollar-priced commodities whatever the hedging balance · proxy `dollar_rally`
  - a volatility spike forces speculators to cut, so the premium is paid out as a loss · proxy `vol_spike`
  - the commercial class mixes hedgers with swap dealers and, in Treasuries, with dealers and asset managers · not measurable: the legacy report does not split them (the disaggregated and financial reports do from 2006; the EDA reads them as a check, not as a proxy)

**Mechanism — who pays, why it persists.** The payer is the commercial hedger: a miner, farmer or refiner with output to sell forward, a consumer locking in an input, a dealer or bond holder hedging inventory. The receiver is whoever holds the other side. It persists because the hedgers' need comes from balance sheets, not forecasts, and because risk capital on the other side is limited and leaves in crashes. Two weak points: the same scarcity that drives backwardation also drives hedging, so the score may be curve carry read again, and an ETF collects the futures premium only net of its own roll and fees.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | The oldest account of a futures premium, with a named payer; one below IDEA-061 because the Treasury half's "commercials" are not clearly hedgers. |
| Durability | **3/5** | Hedging needs are structural, but speculative and index capital has grown since the papers' samples, and ETFs lose part of the premium to rolls and fees. |
| Testability | **3/5** | Positions are free but not yet in the lake (G61 ingests them); prices are in the lake; 14 markets is a thin cross-section (power 0.134). |

**Evidence so far.** Published, not ours: de Roon, Nijman & Veld (2000) find hedging pressure moves futures risk premia across 20 commodity and financial markets; Basu & Miffre (2013) build hedging-pressure factors on commodity futures with a premium separate from momentum and the curve; Bessembinder (1992) finds the premia move with net hedging; Gorton, Hayashi & Rouwenhorst (2013) find positions add little once inventories are known. Ours: nothing tested. SCREEN-053 (curve carry on five commodity ETFs) failed; IDEA-061 was closed untested.

**To test later.** G61: ingest the legacy, disaggregated and financial COT reports with release-date timing, then the EDA (plan committed first): who and pressure from positions, the trace in returns, redundancy against carry and momentum, and the effective breadth of the 14 markets. A screen needs a `signal.yaml` with `gate_rules: 2`, an honest `n_trials`, a prior.json, a clear pre-check and a trial slot from the lead.
<a id="idea-074"></a>
### IDEA-074 · treasury-auction-supply-pays-the-liquidity-provider

`signal` · **status: unvalidated** · **11/15**
*source:* Lou, Yan & Zhang (2013, Review of Financial Studies 26(8), 1891–1912, "Anticipated and Repeated Shocks in Liquid Markets"): Treasury prices fall in the days before an auction and recover after it, 1980–2008, larger when dealers' risk-bearing capacity is low and the auction is large; Fleming, Liu & Nguyen (2026, New York Fed Staff Report 1188, "Intraday Price Pressure and Order Flow Around U.S. Treasury Auctions"): the same inverted V in intraday data 1991–2024, 0.7 to 1.2 bp of yield across maturities, smaller in 2015–2024 than 2007–2014 as investment funds buy more at auction; the research lead's theme seed for event-flows (G62, DX92)
*applies to:* The five US Treasury ETFs in the lake, each matched to the auctions of its maturity bucket: SHY (2Y, 3Y notes), IEI (5Y, 7Y), IEF (10Y), TLT (20Y, 30Y bonds) and TIP (all TIPS auctions). ZROZ is left out: it holds the same long bonds as TLT, so its events are not new. The hold rule of each ETF (DX38) is counted in the EDA, never named.
<!-- edges -->
*related:* [IDEA-005](#idea-005) the same auction data and the same Treasury ETFs, but a slow monthly rank of each bucket's issuance share, screened FAIL (rank IC −0.073); this card reads the transient concession inside each auction cycle, days long, not the supply stock · [IDEA-006](#idea-006) another forced, price-insensitive flow into bond ETFs (month-end 60/40 rebalancing, screened FAIL); a different payer and a different calendar · [IDEA-022](#idea-022) the method card: model the flow response of a rule-bound trader, here the Treasury's fixed issuance schedule · [IDEA-046](#idea-046) a scheduled-release card on rates that buys convexity into the date; this one supplies liquidity through it · [IDEA-069](#idea-069) a calendar card whose dates come from the month of the year, not from an announced supply event · [IDEA-075](#idea-075) the sibling event-flow card: scheduled FOMC, CPI and payroll days across the core ETFs · [IDEA-076](#idea-076) the third event-flow card: option-expiration weeks on the equity ETFs; its EDA measures the overlap with these windows · [IDEA-077](#idea-077) the fourth event-flow card: the turn of the month on the equity ETFs; its EDA measures the overlap with these windows
*card:* tradable via `etf` · evidence `novel` · family `flow_positioning` · data `in_lake` · role `alpha`
*sketch:* lake Treasury auction calendar (dated by its announcement, available 16:00 ET) → per ETF a daily cycle score: −1 when the next return falls in the last 5 sessions up to and including an announced auction of the ETF's bucket, +1 when it falls in the 5 sessions after the auction, 0 otherwise (several auctions add, clipped to ±1) → hold the ETF at an 8% annual vol target when +1, out when −1; one-session horizon, daily rebalance; read within each ETF (fixed effects remove its drift) and, level-neutral, against the other Treasury ETFs. One construction, fixed here, not searched.
*eda:* 2026-12-07 (researcher event-flows, plan G62) · plan committed and pushed before any data run (DX42) · concluded 2026-12-07 · **recommendation: spec** (lead decides) · every chain link held (dealer share 23%-39% by bucket, auctions clear 0.7-1.1 bp cheap in 3 of 4 tenors, ETF R² 0.81-0.92 on its maturity's yield); P7-1 within-ETF $t$ 6.71, P7-2 level-neutral $t$ 6.14, P7-3 2015-2021 $t$ 2.57 (ledger rows 32-34, training data to 2021-12-31); open design questions for a spec: month-end and payroll overlaps (P8) and SHY's costs · [EDA folder](../studies/2026-12-07_eda_idea074_treasury_auction_cycle/)
*triage:* 2026-12-07 (researcher event-flows, plan G62, card goal; written before any ETF return was read: the only data read were the auction calendar's dates, to count events) · **written prior; EDA concluded (recommendation spec)** · blocked by: none · **Live source:** the auction calendar is Treasury Fiscal Data `auctions_query` (lake `official/auctions/us_treasury/native`, owner sign-off WARN 2026-11-04, VA-008), free and published after every auction, so it extends past the lake's last date from the same source; the ETF returns are yfinance daily bars (lake `tr_index`), free and still published; no input is a frozen history. · **Breadth (measured 2026-12-07 from the calendar alone):** coupon auctions above $100mn, from each ETF's first date: training period to 2021-12-31 **1,322 auctions** (SHY 408, IEI 338, IEF 205, TLT 184, TIP 187) on 1,290 distinct days in 591 distinct weeks, **1,165 distinct ETF-weeks**; to the exploratory cutoff 2025-09-30, 1,682 auctions and 1,480 ETF-weeks. For comparison IDEA-006 had about 230 month-ends on one pair and IDEA-069 204 month-ends. Auctions are announced a median 4 business days ahead (5th percentile 2, minimum 0), so the pre-auction window is often shorter than 5 sessions. · **Written prior (DX23).** (1) *Expected effect:* a daily within-ETF IC between the cycle score and the next session's vol-scaled return, central **0.03** (range 0.015 to 0.055). Source: Lou, Yan & Zhang (2013) report the 2-year note's 5-day pre-auction return 8.89 bp below its 5-day post-auction return ($t$ 2.93), read from the working-paper text through a search snippet, not from the published table, so the number is marked unverified; that is about 0.9 bp a day each way, about 0.08 of a daily standard deviation of a 2-year bucket; halved for the post-2008 decline Fleming, Liu & Nguyen (2026) report and for the dilution of an on-the-run concession across a whole-bucket ETF → 0.04 of a standard deviation; with about a quarter of sessions in each window, $IC \approx \sqrt{2p}\,\mu/\sigma = \sqrt{0.5}\times0.04 \approx 0.03$. (2) *Power:* **lead power (2026-12-07, researcher event-flows, G62; `python -m alpha_research.lead power --test screen --universe track_a --scope time_series --ic 0.03 --n-trials 8`, UP-26 rule set 2 screen table):** n_trials 8 = the 4 recorded `flow_positioning` specs + this card's 3 P7 looks + 1 spec → **0.325** (the table's largest studied count is 7, so it overstates slightly); at IC 0.02 it is 0.125. What could raise it: the table's planted score is slow (half-life 63 sessions) while this score turns over within days, so the table does not credit the 1,165 ETF-weeks; the level-neutral read (P7-2) removes the common rate move, most of each ETF's daily variance; the EDA's own planted-effect check gives the power at this score's own turnover. (3) *One-sign check (VERDICT-014):* the score is −1, 0 or +1 with about equal −1 and +1 shares and is read within each ETF, so an ETF's drift cannot pass for timing. (4) *Prior art:* IDEA-005 (FAIL, slow issuance mix on the same ETFs), IDEA-006 (FAIL, month-end flow), VERDICT-014, VERDICT-018 (a switch between similar ETFs is limited by breadth; here the breadth is the point). · **Not a repeat:** no verdict, closed card or ledger row reads the auction cycle. IDEA-005 is the nearest (same data, same ETFs) but tests where supply builds up over months, read monthly across buckets; this card tests the concession that builds up and reverses within each auction's ten sessions. IDEA-006 is a different payer (pension rebalancing) on a different calendar (month-end).

**Statement.** The Treasury sells a fixed amount of each note and bond at whatever price clears, on dates it announces days ahead. Dealers must absorb the part end investors do not take at once, so they cheapen the bucket before the auction and the price recovers after it. A Treasury ETF of the auctioned maturity should return less in the sessions up to its auction than in the sessions after it.

**Thesis.**
- *Economic rationale:* Auction supply is forced and price-insensitive: the amount and date are fixed in advance and the Treasury sells whatever the price. Dealers with limited balance sheet must hold the new paper until end investors arrive, and they ask a concession for it, built in the days before the auction and paid back after it.
- *What it earns:* **risk premium** — a liquidity-provision premium for holding duration through the auction window, paid by the Treasury (through a higher clearing yield) and by investors who need the new issue at once.
- *When it fails:*
  - investment funds and other non-dealers buy more of each auction directly, so dealers need less concession · not measurable: no regime proxy marks it; the EDA reads the primary-dealer share of each auction from the lake (2008 on)
  - the Fed buys Treasuries in the secondary market and absorbs the supply · proxy `qe_expanding`
  - rate news swamps a concession of one or two basis points in daily closes · proxy `high_vol`
  - at the zero lower bound front-end yields barely move, so the short buckets carry no concession · proxy `zero_rates`
  - the concession sits in the on-the-run issue and an ETF holds the whole bucket, so the trace is diluted · not measurable: daily ETF closes cannot separate the on-the-run issue from the rest of the bucket

**Mechanism — who pays, why it persists.** The payer is the issuer, whose fixed calendar makes it a seller that cannot wait, and the investor who wants the new issue on the day. The dealer who carries the inventory in between is paid. It persists because the calendar is set by funding needs, not by price, because dealer balance sheets are capped by leverage rules, and because the concession is small next to daily rate moves, so few hold a book that collects it every cycle.

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | A forced, price-insensitive seller and a capacity-limited intermediary, found in daily data (1980–2008) and again in intraday data (1991–2024). Not 5 because the second paper shows the pressure shrinking as funds buy at auction. |
| Durability | **3/5** | Issuance grows and dealer capacity does not, but non-dealer buyers now absorb more, and the pattern is published. |
| Testability | **4/5** | The calendar (signed off) and the ETFs are in the lake, with 1,165 ETF-weeks to 2021; not 5 because daily closes blur a 13:00 auction and an ETF dilutes the on-the-run issue. |

**Evidence so far.** Published, not ours: Lou, Yan & Zhang (2013) find the pre/post-auction price pattern in daily Treasury data 1980–2008 (2-year note 8.89 bp, $t$ 2.93, unverified here) and estimate the cost to the Treasury at 9 to 18 bp of the auction size; Fleming, Liu & Nguyen (2026) find 0.7 to 1.2 bp of yield inside the auction day, 1991–2024, and a 0.75 bp smaller average pressure in 2015–2024 than 2007–2014; Beetsma et al. (2016, 2018) find the same in euro-area sovereign auctions (cited by Fleming et al., not read here). Ours: none on returns.

**To test later.** The EDA plan is committed (who, pressure, trace, five failure rows, three P7 looks on training data: within-ETF timing, level-neutral timing, and the 2015–2021 sub-period). A screen would need a `signal.yaml` with `gate_rules: 2`, `n_trials` counting the three looks, a prior.json, a clear pre-check and a trial slot; the screen's monthly machinery may not take a one-session score, which the EDA notes.

---

<a id="idea-075"></a>
### IDEA-075 · macro-announcement-days-pay-the-risk-bearer

`signal` · **status: unvalidated** · **11/15**
*source:* Savor & Wilson (2013, Journal of Financial and Quantitative Analysis 48(2), 343–375, "How Much Do Investors Care About Macroeconomic Risk? Evidence from Scheduled Economic Announcements"): US stock-market average returns and Sharpe ratios are much higher on days with scheduled inflation, unemployment or FOMC news, 1958–2009 (the 2011 working draft gives 11.4 bp of excess return on announcement days against 1.1 bp on other days; the published tables were not read here); Lucca & Moench (2015, Journal of Finance 70(1), 329–371, "The Pre-FOMC Announcement Drift"): large US equity excess returns in the hours before scheduled FOMC announcements, 1994–2011, not in Treasuries or other assets in the same way; Kurov, Wolfe & Gilbert (2021, Finance Research Letters 40, "The Disappearing Pre-FOMC Announcement Drift"): the drift has weakened since 2015; the research lead's theme candidate (a) for event-flows (G67, DX92)
*applies to:* The 104 core ETFs (`config/universe/core_etfs.yaml`: 77 equity, 10 commodity, 9 rates, 8 credit), each read on its own announcement days: scheduled FOMC decisions, CPI and payroll releases. 44 of the 104 trade freely; 60 carry the 30-day per-lot hold (DX38), which a one-session book cannot meet, so a book could hold only the first group (counts only). In the literature: the US stock market, with weaker or no evidence in bonds.
<!-- edges -->
*related:* [IDEA-074](#idea-074) the sibling event-flow card on a different calendar (Treasury auctions, five sessions either side); the EDA measures how much of this card's event days fall inside its windows · [IDEA-046](#idea-046) the same release calendar, but buying convexity into the date when trend positioning is saturated (options, blocked); this card holds the asset through the date · [IDEA-006](#idea-006) a calendar flow at month-end (screened FAIL); payroll days often fall in its window, so the EDA measures the overlap · [IDEA-069](#idea-069) a calendar score from the month of the year, not from an announced event · [IDEA-076](#idea-076) the third event-flow card: option-expiration weeks, where CPI often falls; its EDA measures the overlap · [IDEA-077](#idea-077) the fourth event-flow card: the turn of the month, which holds the payroll release in its first days; its EDA measures the overlap
*card:* tradable via `etf` · evidence `novel` · family `flow_positioning` · data `in_lake` · role `alpha`
*sketch:* lake macro calendar (scheduled FOMC decisions, CPI and payroll releases, dated and published in advance) → per ETF and session $t$ a score $s_t = 1$ when session $t+1$ is an announcement day, 0 otherwise → hold the ETF at an 8% annual vol target over announcement sessions, out otherwise; one-session horizon, daily rebalance; read within each ETF (fixed effects remove its drift), pooled across the 104 core ETFs. One construction, fixed here, not searched.
*eda:* 2026-12-07 (researcher afml-etf-meta, plan G67) · plan committed and pushed before any data run (DX42) · concluded 2026-12-07 · **recommendation: spec** (lead decides) · inconclusive by the plan's rule (the pressure link reached +0.02 of its +0.03 line; equity announcement days only 1.04 times as volatile), but VIX falls over every kind of announcement session (FOMC $t$ −3.6) and the three looks are positive: P7-1 all announcements 0.07 sd, $t$ 2.36; P7-2 FOMC 0.18 sd, $t$ 2.86; P7-3 2015–2021 $t$ 1.87 (ledger rows 35-37, training data to 2021-12-31); open design questions for a spec: the 30 hold-free equity and commodity ETFs (costs and DX38), a month-end control (35% of FOMC sessions), the overlap with IDEA-074's auction windows · [EDA folder](../studies/2026-12-07_eda_idea075_macro_announcement_days/)
*triage:* 2026-12-07 (researcher afml-etf-meta, plan G67, card goal; written before any ETF return was read: the data read were the event calendar's dates and each ETF's first trading date, to count events) · **written prior; EDA concluded (recommendation spec)** · blocked by: none · **Live source:** the event calendar is the Federal Reserve's FOMC calendar pages and the FRED release calendar (CPI release 10, payrolls release 50), lake `official/events/us_macro/native` (owner sign-off WARN 2026-11-03), free and published ahead of every event, so it extends past the lake's last date from the same sources; the ETF returns are yfinance daily bars, free and still published; no input is a frozen history. · **Breadth (measured 2026-12-07 from the calendar and coverage dates alone):** the calendar starts 2000-01; training period 2000-01-03 to 2021-12-31: **688 distinct announcement sessions** (175 scheduled FOMC decisions, 264 CPI, 264 payrolls; 16 unscheduled FOMC actions left out; no CPI and payroll release on the same day; 15 FOMC days share the day with a CPI or payroll release), 12.4% of the 5,536 sessions, 29 to 32 a year; **53,740 announcement-day × ETF pairs** (equity 41,372, rates 4,704, commodity 4,293, credit 3,371), 78 live ETFs on the average announcement day (22 ETFs live in 2000-01, 52 by 2006). To the exploratory cutoff 2025-09-30: 807 sessions and 66,116 pairs. Every ETF sees the same dates, so the independent events are the 688 dates, not the pairs; the pairs average away each ETF's own noise. For comparison IDEA-006 had about 230 month-ends on one pair and IDEA-074 1,165 ETF-weeks. · **Written prior (DX23).** (1) *Expected effect:* the mean vol-scaled return on announcement sessions above the ETF's other sessions, central **0.04 of a daily standard deviation** (range 0.02 to 0.10), so a within-ETF IC of $0.04\sqrt{p(1-p)} \approx$ **0.013** with $p = 0.124$ (range 0.007 to 0.033). Source: Savor & Wilson's 11.4 against 1.1 bp is about 10 bp a day, about 0.10 of a daily standard deviation of the stock market; halved for the decay since publication and since 2015 (Kurov, Wolfe & Gilbert) → 0.05 for equity ETFs; 0.02 for rates, credit and commodity ETFs, our assumption, since neither source finds the premium outside equities with the same strength; weighted by announcement-day pairs (77% equity) → 0.04. The central value is our assumption. (2) *Power:* **lead power (2026-12-07, researcher afml-etf-meta, G67; `python -m alpha_research.lead power --test screen --universe theme104 --scope time_series --ic 0.013 --n-trials 11`, UP-26 rule set 2 screen table):** n_trials 11 = the 7 recorded `flow_positioning` rows (4 screens and IDEA-074's 3 looks) + this card's 3 P7 looks + 1 spec → **0.374** (the table stops at 7 trials, so it overstates); 0.575 at IC 0.02. A rough count of our own: the pooled read is close to a date-level test of 688 announcement days against 4,848 others; with the cross-ETF average of vol-scaled returns carrying about 0.7 of one ETF's standard deviation, $t \approx (0.04/0.7)\sqrt{1/(1/688+1/4848)} \approx 1.4$ at the prior and about 3.5 at the undecayed 0.10. What could raise it: the table's planted score is slow (half-life 63 sessions) while this one is a one-day switch; the EDA's planted-effect check gives the power at this score's own shape. (3) *One-sign check (VERDICT-014):* the score is 1 on one session in eight and is read within each ETF (fixed effects), so an ETF's drift cannot pass for the announcement effect; but a long-only book that holds only on announcement days is long the market 12% of the time, and must beat the same exposure held on random days. (4) *Prior art:* IDEA-046 (same calendar, options, blocked), IDEA-006 (FAIL, month-end flow), IDEA-074 (auction windows, EDA concluded spec), VERDICT-014. · **Not a repeat:** checked 2026-12-07 against VERDICTS, closed cards and the signal ledger. No verdict, closed card or ledger row reads announcement days. IDEA-046 uses the same calendar but buys options conditioned on trend positioning and has never been tested; IDEA-006 and IDEA-069 are calendar cards whose dates come from the month, not from a scheduled release; IDEA-074 reads Treasury auction windows, a different event set whose overlap with this one the EDA measures (P8).

**Statement.** On days when the FOMC, CPI or payroll numbers are scheduled, a large share of the year's macro risk is resolved at once, and investors are paid for holding risky assets through it. An ETF should return more, per unit of risk, on the session that contains a scheduled macro announcement than on its other sessions.

**Thesis.**
- *Economic rationale:* Scheduled macro announcements resolve uncertainty about growth, inflation and policy that every risky asset is exposed to, at known times. Investors who cannot or will not bear that jump risk step out or hedge before the date; those who hold through it bear a systematic, non-diversifiable risk and are paid for it on the day.
- *What it earns:* **risk premium** — compensation for bearing scheduled macro-news risk through the announcement, paid by investors who reduce exposure or buy protection ahead of the release.
- *When it fails:*
  - the premium has been published since 2013 and the pre-FOMC drift has faded since 2015, so investors may now hold through announcements (the EDA's third look reads 2015–2021 inside the training period) · proxy `post_2021`
  - in high volatility the day's news noise swamps a premium of a few hundredths of a standard deviation · proxy `high_vol`
  - at the zero lower bound with forward guidance, FOMC decisions carry less news · proxy `zero_rates`
  - in equity bear markets the news resolves more often against the holder, so the premium is realised as a loss · proxy `equity_bear`
  - the premium is a stock-market result and may not reach bonds, credit or commodities · not measurable: no regime proxy marks an asset class; the EDA reads announcement-day risk by asset class instead

**Mechanism — who pays, why it persists.** The payer is the investor who de-risks into the release (cuts exposure, buys index puts or rate options); the holder of the ETF through the session is paid for carrying the jump. It persists because the risk is real and systematic: an announcement day concentrates several weeks of macro news into one session, so holding through it cannot be diversified away, and the dates are public, so the premium is a price of risk, not an information edge. Theory: Ai & Bansal (2018, Econometrica) derive an announcement premium from investors' aversion to news about future growth; Hu, Pan, Wang & Zhu (2022, Journal of Financial Economics) relate the pre-announcement return to the build-up and resolution of uncertainty (VIX rises into the release and falls after it).

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | A systematic risk resolved at known times, with a published theory of why it is priced and evidence over five decades of US equities. Not 5 because outside equities the evidence is weak. |
| Durability | **3/5** | The risk is permanent, but the premium is published and the best-known part (pre-FOMC drift) has faded since 2015. |
| Testability | **4/5** | The calendar (signed off) and 104 ETFs are in the lake, 688 announcement days in training; not 5 because every ETF shares the same dates, so the breadth is the dates, and 60 of the 104 cannot be traded one session at a time. |

**Evidence so far.** Published, not ours: Savor & Wilson (2013) find US stock-market returns and Sharpe ratios much higher on scheduled announcement days, 1958–2009 (about ten times the other days' Sharpe ratio); Lucca & Moench (2015) find most of the 1994–2011 US equity premium earned in the hours before scheduled FOMC announcements; Kurov, Wolfe & Gilbert (2021) find that drift weaker since 2015. Ours: none on returns.

**To test later.** The EDA plan (who, pressure, trace, failure rows, three P7 looks on training data: all announcements, FOMC alone, and 2015–2021). A screen would need a `signal.yaml` with `gate_rules: 2`, `n_trials` 11, a prior.json, a clear pre-check and a trial slot; the screen's monthly machinery may not take a one-session score, which the EDA notes.

---

<a id="idea-076"></a>
### IDEA-076 · option-expiry-hedge-unwind-lifts-the-expiry-week

`signal` · **status: graveyard** · **9/15**
*source:* Stivers & Sun (2013, Journal of Banking & Finance 37(11), 4226–4240, "Returns and option activity over the option-expiration week for S&P 100 stocks"): weekly returns over the week of a month's third Friday are high for stocks with heavy option activity, against the same stocks' other weeks and against risk-based alphas, the following week's returns modestly low, and implied volatility falls over the expiration week; the authors read part of it as option market makers unwinding short-stock delta hedges as the month's options expire (abstract and secondary summaries read, not the tables); Ni, Pearson & Poteshman (2005, Journal of Financial Economics 78(1), 49–87, "Stock price clustering on option expiration dates"): hedge rebalancing by option market makers moves stock prices on expiration dates; Barbon, Beckmeyer, Buraschi & Moerke (Swiss Finance Institute research paper 22-40, "Liquidity provision to leveraged ETFs and equity options rebalancing flows"): option-hedging and leveraged-ETF rebalancing flows move prices into the close and revert at the next day's open (read for the choice below); the research lead's theme candidate (d), event-flows, goal G72, 2026-12-07
*applies to:* The 104 core ETFs (`config/universe/core_etfs.yaml`: 77 equity, 10 commodity, 9 rates, 8 credit), primary read on the 77 equity ETFs, where listed option hedging is largest; every ETF sees the same monthly expiration dates. 44 of the 104 trade freely (20 of the 77 equity ETFs); the others carry the 30-day per-lot hold (DX38), which a one-week book cannot meet (counts only).
<!-- edges -->
*related:* [IDEA-075](#idea-075) the sibling event-flow card on scheduled macro releases; CPI often falls in the expiration week, so the EDA measures the overlap · [IDEA-074](#idea-074) the first event-flow card, Treasury auction windows on the rates ETFs; the EDA measures the overlap · [IDEA-006](#idea-006) a calendar flow at month-end (screened FAIL); the expiration week sits mid-month, and the EDA measures how little the windows share · [IDEA-059](#idea-059) named index reconstitutions and leveraged-ETF rebalancing as forced-flow dates; this card takes the expiration calendar (the quarterly expirations carry the S&P index rebalance) and leaves the Russell–S&P pair alone · [IDEA-069](#idea-069) a calendar score from the month of the year, not from the expiration cycle · [IDEA-077](#idea-077) the fourth event-flow card: the turn of the month, whose pre-turn window often meets this card's week after; its EDA measures the overlap · [IDEA-079](#idea-079) an option P&L on the same E-mini chain, not ETF returns around expiration
*card:* tradable via `etf` · evidence `novel` · family `flow_positioning` · data `in_lake` · role `alpha`
*sketch:* monthly equity-option expiration dates (the third Friday, the session before when it is a holiday; computed from the rule) → per ETF and session $t$ a score $s_t = +1$ when the next holding session (the screen's open $t+1$ to open $t+2$) lies in the expiration week (Monday to the expiration day), $-1$ when it lies in the five sessions after the expiration day, 0 otherwise → long the ETF at an 8% annual vol target in the expiration week, out otherwise; read within each ETF (fixed effects), pooled over the 77 equity ETFs. One construction, fixed here, not searched.
*eda:* 2026-12-07 (researcher event-flows, plan G72) · plan committed and pushed before any data run (DX42) · concluded 2026-12-07 · **recommendation: close** (lead decides) · the pressure link holds (expiration week trades 1.06 times the week after) but neither trace link does (VIX falls 0.75% more over the expiration week, $t$ −0.66; realised volatility ratio 1.02); no powered read in reach: P7-1 detects the prior 0.13 of the time (0.35 at the high end), the quarterly design 0.12 (0.17), below the theme's 0.20 line after two attempts; the score's trading costs more than its prior gap at the flat 5 bp and at G70's measured costs; no P7 look spent · **lead decision: close (lead, 2026-12-07)** · [EDA folder](../studies/2026-12-07_eda_idea076_option_expiry_week/)
*triage:* 2026-12-07 (researcher event-flows, plan G72, card goal; written before any ETF return was read: the only data read were the session dates and each ETF's first date, to count events) · **written prior; EDA concluded (recommendation close)** · blocked by: none · **Why (d) and not (c).** (c) leveraged and inverse ETF rebalancing: the flow is sized by the leveraged funds' assets, and their daily shares-outstanding history is paid (no vendor chosen; it is listed on IDEA-059's data needs), so without it the score is only the day's own return, a one-day reversal factor; and the trace is at the close of the rebalancing day: Barbon et al. report it reverts at the next day's open, so the screen, which fills at the next open, cannot trade it. (d) the expiration calendar is a rule, known years ahead, and the published effect spans a week, so a position can be open at the week's first open; the next-open fill costs at most the overnight part of one session in five, which the EDA measures (close-to-close against open-to-open). Index reconstitutions inside (d): the S&P quarterly rebalance falls on the March, June, September and December expirations (a subset, read apart in the EDA); the Russell reconstitution is one date a year (about 20 in training) and its pair was seen in IDEA-059, so it is left out. · **Live source:** the expiration dates follow from the listed-option rule (third Friday) and the exchange calendar, known in advance and extending without any feed; the ETF returns are yfinance daily bars (lake), free and still published; no input is a frozen history. · **Breadth (measured 2026-12-07 from the session dates alone):** monthly expirations from 2000-01: training period to 2021-12-31 **264 expirations** (88 quarterly; 7 moved to a Thursday by a holiday over 2000-2025), **20,690 ETF-expiration pairs** (equity 15,917, rates 1,811, commodity 1,659, credit 1,303); to the exploratory cutoff 2025-09-30, 309 expirations and 25,370 pairs. Every ETF sees the same dates, so the independent events are the 264 expiration weeks (and 264 weeks after), not the pairs; the pairs average away each ETF's own noise. For comparison IDEA-075 had 688 announcement sessions and IDEA-074 1,165 ETF-weeks. · **Written prior (DX23).** (1) *Expected effect:* the mean vol-scaled daily return in the expiration week above the week after, $\delta$, central **0.017 of a daily standard deviation** (range 0 to 0.05), so a within-ETF IC of $\delta \cdot p/\sqrt{2p} \approx 0.34\,\delta \approx$ **0.006** with $p \approx 0.235$ of sessions in each state (range 0 to 0.017). Source: the stock-level effect in Stivers & Sun is for stocks with heavy option activity; at index level practitioner tallies (CXO Advisory; ChartingLens, 1990–2026) put the gap between the expiration week and the week after at about 0.1 to 0.2 percentage points a week in the 1990s and 2000s, with the sign turned in the 2020s and weekly noise near 2%; we take 10 bp a week, 2 bp a day, about 0.017 of an equity ETF's 1.2% daily standard deviation. The central value is our assumption and is small. (2) *Power:* **lead power (2026-12-07, researcher event-flows, G72; `python -m alpha_research.lead power --test screen --universe theme104 --scope time_series --ic 0.006 --n-trials 14`, UP-26 rule set 2 screen table):** n_trials 14 = the 10 recorded `flow_positioning` rows (4 screens and the 3 looks each of IDEA-074 and IDEA-075) + this card's 3 P7 looks + 1 spec → **0.172** (the table stops at 7 trials, so it overstates); 0.431 at IC 0.015. A rough count of our own: a date-level test of 264 expiration weeks against 264 weeks after, with the cross-ETF average week carrying about 2% standard deviation, needs a gap near 0.29 percentage points a week for $t = 1.645$; the prior's 0.10 gives $t \approx 0.6$. Below the 0.20 line at the prior. What could raise it: a larger true gap than the prior (the stock-level effect is several times the index-level one); the quarterly expirations alone, where index funds add their rebalance; a measured flow in place of the calendar dummy (option open interest by holder type, not free). The EDA's planted-effect check gives the power at this score's own shape and at both cost rules, and the theme's stop rule applies after two attempts. (3) *One-sign check (VERDICT-014):* the score is $+1$, $-1$ or 0 with equal $+1$ and $-1$ shares and is read within each ETF, so an ETF's drift cannot pass for the expiration effect; a long-only book holds the ETF one week in four and must beat the same exposure held on other weeks. (4) *Prior art:* IDEA-006 (FAIL, month-end flow), IDEA-059 (closed, index pair), IDEA-074 and IDEA-075 (event-flow EDAs), VERDICT-014. · **Not a repeat:** checked 2026-12-07 against VERDICTS, closed cards and the signal ledger: no verdict, closed card or ledger row reads the option-expiration calendar.

**Statement.** In the week of the monthly equity-option expiration, option market makers unwind the stock hedges of expiring options and implied volatility falls; equity ETFs should return more, per unit of risk, in the expiration week than in the week after it.

**Thesis.**
- *Economic rationale:* End users are net buyers of index and equity puts, so option market makers are net short puts and hedge by holding short positions in the underlying. As the month's options approach expiry out of the money their deltas fall to zero, and the market makers must buy back the hedges whatever the price; after expiry, new positions for the next month are hedged again with sales. A rule-bound, price-insensitive flow on a known calendar: buying in the expiration week, selling in the week after.
- *What it earns:* **both** — a mispricing (the expiration week's hedge unwinding pushes prices up and the week after's re-hedging pushes them down; it survives because the flow is small next to the market and its size, the dealers' net position, is not public) and a risk premium (the holder through the expiration week bears the expiring jump risk that implied volatility prices; Stivers & Sun read part of the week's return as falling risk perceptions).
- *When it fails:*
  - in high volatility, market makers can be short gamma and the hedge flow then runs with the move, and the day's noise swamps a gap of a few hundredths of a standard deviation · proxy `high_vol`
  - in equity bear markets put demand surges and puts expire in the money, so the hedges are not bought back · proxy `equity_bear`
  - weekly and same-day options spread expiries across every week, so the monthly expiration carries less of the hedge book (weeklies grew through the 2010s, read by the EDA's third look on 2012–2021; daily expiries from 2022) · proxy `post_2021`
  - the dealers' net position can change sign (end users net sellers of calls and puts, as with option-income funds), which reverses the flow · not measurable: no free history of option open interest by holder type
  - outside equities option hedging is small next to the market · not measurable: no regime proxy marks an asset class; the EDA reads the equity ETFs as the primary and the others apart

**Mechanism — who pays, why it persists.** The payer is the option user who buys protection and the market maker whose hedge book forces trades at expiry: the market maker buys back short-stock hedges in the expiration week at whatever price clears, and re-sells after it. The holder of the ETF in the expiration week rides that buying and carries the week's expiring jump risk; the holder who stands aside in the week after avoids the re-hedging sales. It would persist because the flow is set by contract dates, not by price, and its size is not public. It may not persist: published since 2013, and practitioner tallies find the sign turned in the 2020s as weekly and daily options spread the hedging over every week.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | A named, rule-bound hedging flow on a contract calendar with a published stock-level effect; not higher because its direction depends on the dealers' net position, which no free source shows, and the ETF-level evidence is practitioner tallies. |
| Durability | **2/5** | Published since 2013, and weekly and daily options dilute the monthly expiry; practitioner tallies show the sign turning in the 2020s. |
| Testability | **4/5** | The calendar follows from a rule and the 104 ETFs are in the lake, 264 expirations in training; not 5 because every ETF shares the same dates, so the breadth is the 264 weeks, and 60 of the 104 cannot be traded a week at a time. |

**Evidence so far.** Published, not ours: Stivers & Sun (2013) find high expiration-week returns and modestly low following-week returns for S&P 100 stocks with heavy option activity, with implied volatility falling over the week; Ni, Pearson & Poteshman (2005) find hedge rebalancing moves prices on expiration dates; at index level practitioner tallies find the expiration-week edge small and recently reversed. Ours: the EDA (2026-12-07) found more volume in the expiration week (1.06 times the week after) but no fall in VIX ($t$ −0.66) and no calmer week (ratio 1.02); no look on returns was spent.

**To test later.** The EDA plan (who, pressure, trace, failure rows; three P7 looks on training data: the expiration cycle on the equity ETFs at the screen's open-to-open fill, the same at close-to-close, and 2012–2021). A screen would need a `signal.yaml` with `gate_rules: 2`, `n_trials` 14, a prior.json, a clear pre-check and a trial slot.

---

<a id="idea-077"></a>
### IDEA-077 · month-end-cash-needs-pay-the-turn-of-month-buyer

`signal` · **status: graveyard** · **9/15**
*source:* Etula, Rinne, Suominen & Vaittinen (2020, Review of Financial Studies 33(1), 75–111, "Dash for Cash: Monthly Market Impact of Institutional Liquidity Needs"): institutions that must pay cash at month-end sell securities before the settlement deadline, so short-term funding rates and stock and bond yields rise just before month-end and returns turn up around the turn (abstract and the authors' slides read, not the tables); Ariel (1987, Journal of Financial Economics 18(1), "A monthly effect in stock returns"), Lakonishok & Smidt (1988, Review of Financial Studies 1(4), "Are seasonal anomalies real? A ninety-year perspective") and McConnell & Xu (2008, Financial Analysts Journal 64(2), "Equity returns at the turn of the month"): US equity returns concentrate in the last session of a month and the first three of the next; Han, Han & Tian (2025, Finance Research Letters 71, "The disappearing turn-of-month effect"): the classic window's effect disappears after 2001 (abstract read); QuantSeeker (2025-02-09, "Turn-of-the-month strategies: do they still work?", practitioner note): the wider window from three sessions before the last to three after still beats other days in most equity ETFs over their histories, by about 5 to 12 bp a day, and has shrunk over the last decade (text read, tables not); the research lead's theme candidate (b1), event-flows, goal G73, 2026-12-07
*applies to:* The 104 core ETFs (`config/universe/core_etfs.yaml`: 77 equity, 10 commodity, 9 rates, 8 credit), primary read on the 77 equity ETFs; every ETF sees the same month turns. 44 of the 104 trade freely (20 of the 77 equity ETFs); the others carry the 30-day per-lot hold (DX38), which a seven-session book cannot meet (counts only).
<!-- edges -->
*related:* [IDEA-006](#idea-006) the month-end 60/40 rebalancing flow (screened FAIL): a direction bet on which leg drifted, read from the drift's sign; this card holds equities through the turn whatever drifted, and IDEA-006's window (last 3 and first 2 sessions) lies inside this card's turn window, which the EDA measures · [IDEA-056](#idea-056) a calendar score from the same window in earlier years across ETFs (screened FAIL), not the day of the month · [IDEA-069](#idea-069) the same seasonal score on 77 baskets, not the day of the month · [IDEA-074](#idea-074) the first event-flow card; its spec drops month-end sessions as a control, and the EDA measures the overlap with each auction bucket's window · [IDEA-075](#idea-075) scheduled macro releases; the payroll release falls in the first days of the month, inside the turn window, which the EDA measures · [IDEA-076](#idea-076) the option-expiration cycle (closed); its week after often meets this card's pre-turn window, which the EDA measures
*card:* tradable via `etf` · evidence `novel` · family `flow_positioning` · data `in_lake` · role `alpha`
*sketch:* month turns from the session calendar (the last session of each month) → per ETF and session $t$ a score $s_t = +1$ when the next holding session (the screen's open $t+1$ to open $t+2$) lies in the turn window (the last four sessions of a month and the first three of the next), $-1$ when it lies in the four sessions before the turn window, 0 otherwise → long the ETF at an 8% annual vol target in the turn window, out otherwise; read within each ETF (fixed effects), pooled over the 77 equity ETFs. One construction, fixed here, not searched.
*eda:* 2026-12-07 (researcher event-flows, plan G73) · plan committed and pushed before any data run (DX42) · concluded 2026-12-07 · **recommendation: close** (lead decides) · no chain link holds on free data (month-end funding rate +1.5 bp, $t$ 1.09; equity ETFs trade no more in the turn window, 0.998; the 10-year yield rises before the turn and falls in it by 0.2 bp a session, $t$ 1.16; VIX flat, $t$ −0.19); P7-1 detects the decayed prior 0.185 of the time and the turn window alone 0.17, below the plan's 0.20 line; the score's prior gap covers its costs at the flat 5 bp, at G70's measured costs and at rule set 3's measured cost with a 2 bp floor (+25, +37 and +36 bp a year net), so the effect's size, not cost, stops it; P8: the score is IDEA-006's month-end window widened (correlation 0.68), and its pre-turn window is mostly IDEA-076's week after; no P7 look spent · **lead decision: close (lead, 2026-12-07)** · [EDA folder](../studies/2026-12-07_eda_idea077_turn_of_month/)
*triage:* 2026-12-07 (researcher event-flows, plan G73, card goal; written before any ETF return was read: the only data read were the session dates and each ETF's first date, to count events, and the first and last dates of DFF, DGS10 and VIXCLS) · **written prior; EDA concluded (recommendation close)** · blocked by: none · **Why (b1) and not (b2).** (b2) a quarter-end trace other than IDEA-006's 60/40 band drift: the candidates are fund window dressing (managers buy the quarter's winners and sell its losers before the report date; Lakonishok, Shleifer, Thaler & Vishny 1991), a stock-level cross-section that averages out inside ETF baskets, and bank balance-sheet window dressing at quarter-end, which shows in repo rates, not ETF returns (IDEA-039 found the discriminating test cannot be run); and quarter-ends give 88 events in training against 264 month turns. (b1) uses every month, names the payer (institutions that must raise cash by a settlement date) and the buyer of last resort, is published in a top journal with a settlement-date mechanism, and leaves traces in free data (the overnight funding rate, the 10-year yield, VIX and ETF volume) that the EDA can read before any return. · **Survives next-open fills?** By construction mostly: the turn calendar is a rule known years ahead and the window is seven sessions long, so the screen's book is open from the open of the window's first session; the open-to-open label loses the overnight into that first session and gains the one after the last, one overnight in seven; the EDA compares close-to-close with open-to-open (P7-1 against P7-2) if the looks are powered. The risk is not the fill but decay: Han, Han & Tian find the classic last-plus-three window gone after 2001, our whole ETF sample. · **Live source:** the turn dates follow from the exchange calendar, known in advance and extending without any feed; the ETF returns are yfinance daily bars (lake), free and still published; DFF, DGS10 and VIXCLS are free FRED series read PIT; no input is a frozen history. · **Breadth (measured 2026-12-07 from the session dates alone):** month turns from 2000-01: training period to 2021-12-31 **264 turns**, **20,719 ETF-turn pairs** (equity 15,939, rates 1,815, commodity 1,660, credit 1,305); 2006-2021, the fixed set of 45 equity ETFs with full history used for power, 192 turns; to the exploratory cutoff 2025-09-30, 309 turns and 25,399 pairs. Every ETF sees the same dates, so the independent events are the 264 turn windows (and 264 pre-turn windows), not the pairs; but each window is seven sessions, so the read uses about a third of all sessions (IDEA-076's expiration week used a quarter). · **Written prior (DX23).** (1) *Expected effect:* the mean vol-scaled daily return in the turn window above the pre-turn window, $\delta$, central **0.03 of a daily standard deviation** (range 0 to 0.08), so a within-ETF IC of $\delta \cdot \mathrm{sd}(s)/2 \approx 0.354\,\delta \approx$ **0.011** with $\frac{1}{3}$ of sessions at $+1$ and $\frac{4}{21}$ at $-1$ (range 0 to 0.028). Source: QuantSeeker's 5 to 12 bp a day of the wide window over other days, over each ETF's history and shrinking in the last decade; Han, Han & Tian's zero after 2001 for the classic window; Etula et al.'s low returns before the turn. We take 3 bp a day in the turn window over other days and 1 bp a day below them in the pre-turn window, a 4 bp gap, about 0.03 of an equity ETF's 1.2% daily standard deviation; the high end, 0.08, is about 10 bp a day, the middle of the practitioner range over the ETFs' full histories. The central value is our assumption and sits below every published full-sample number because of the documented decay. (2) *Power:* **lead power (2026-12-07, researcher event-flows, G73; `python -m alpha_research.lead power --test screen --universe theme104 --scope time_series --ic 0.011 --n-trials 14`, UP-26 rule set 2 screen table):** n_trials 14 = the 10 recorded `flow_positioning` rows (4 screens and the 3 looks each of IDEA-074 and IDEA-075; IDEA-076 spent none) + this card's 3 P7 looks + 1 spec → **0.316** (the table stops at 7 trials, so it overstates); 0.855 at IC 0.028. A rough count of our own: a date-level test with about 4,000 training sessions, the cross-ETF average carrying about 0.85 of one ETF's standard deviation, gives $t \approx 0.354 \cdot (0.03/0.85) \cdot \sqrt{4000} \approx 0.8$ at the prior and about 2.1 at the high end. So the prior sits near the 0.20 line, the high end well above it; the EDA's planted-effect check gives the power at this score's own shape and at both cost rules, and the looks run only if it clears 0.20. (3) *One-sign check (VERDICT-014):* the score is $+1$, $-1$ or 0 and is read within each ETF, and its mean is not zero ($+1$ a third of sessions, $-1$ a fifth), so an ETF's own drift could leak into the slope; P7-3 reads the turn window against all other sessions, and the long-only book must beat a baseline holding the same ETFs at the same average exposure every session. (4) *Prior art:* IDEA-006 (FAIL, month-end rebalancing direction), IDEA-056 and IDEA-069 (same-window seasonality across years), IDEA-074, IDEA-075 and IDEA-076 (event-flow EDAs), VERDICT-014. · **Not a repeat:** checked 2026-12-07 against VERDICTS, closed cards and the signal ledger (10 `flow_positioning` rows): no verdict, card or ledger row reads the day of the month. IDEA-006's screen read the 60/40 band drift near month-end, a bet on which leg the rebalancer buys, with SPY against TLT; this card is long equities through the turn whichever leg drifted, so the two scores can disagree in half the months by construction; IDEA-056 and IDEA-069 rank ETFs on the return of the same calendar window in earlier years, a cross-sectional score that is the same for every day of a month.

**Statement.** Institutions that must pay cash at the turn of the month sell securities in the days before it, and contributions and income are invested in the first days of the next month; equity ETFs should return more, per unit of risk, over the last four sessions of a month and the first three of the next than in the four sessions before.

**Thesis.**
- *Economic rationale:* Pension and benefit payers, funds meeting redemptions and companies paying coupons, dividends and wages need cash on fixed dates at month-end, and must sell securities before the settlement deadline to have it; payroll deductions and plan contributions arrive at the turn and are invested in its first days. Neither side chooses the date, so the selling and the buying are rule-bound and price-insensitive, on a calendar anyone can read.
- *What it earns:* **risk premium** — a liquidity-provision premium: the holder who buys or keeps holding while the cash-needers sell before the turn bears the inventory risk of the dip and is paid when the turn's inflows lift prices; the payer is the institution whose payment date forces it to sell whatever the price.
- *When it fails:*
  - in high volatility the daily noise swamps a gap of a few hundredths of a standard deviation · proxy `high_vol`
  - in bear markets redemptions and deleveraging overwhelm the turn's inflows · proxy `equity_bear`
  - at zero rates cash is cheap to borrow, so payers borrow over the turn instead of selling · proxy `zero_rates`
  - cheaper trading and publication let arbitrage take the pattern (Han, Han & Tian date it to 2001; the practitioner tally sees the wide window shrink over the last decade) · proxy `post_2021`
  - biweekly pay and automatic investing spread contributions across the month · not measurable: no free history of retirement-plan contribution dates

**Mechanism — who pays, why it persists.** The payer is the institution with a cash date at month-end: it sells before the settlement deadline, into whoever will buy, and buys back or is replaced by contributions after the turn. The holder of the ETF from the turn window's first session rides the inflows; the holder who stands aside in the pre-turn window avoids the selling. It would persist because payment dates are set by contracts, payroll and plan rules, not by price, and the sellers' cost of timing better is small next to their payments. It may not persist: published since 1987, and the classic window's effect is reported gone after 2001.

| | | |
|---|:--:|---|
| Economic rationale | **3/5** | A named, rule-bound cash cycle with a settlement-date mechanism in a top journal; not higher because the payer is a mix of institutions whose size no free source shows, and the buyer side (contributions) is not dated in our data. |
| Durability | **2/5** | Published since 1987 and reported gone after 2001 for the classic window; the wider window is reported shrinking in the last decade. |
| Testability | **4/5** | The calendar follows from a rule and the 104 ETFs are in the lake, 264 turns in training, a third of all sessions inside a window; not 5 because every ETF shares the same dates, so the breadth is the 264 turns, and 60 of the 104 cannot be traded a week at a time. |

**Evidence so far.** Published, not ours: Etula et al. (2020) find month-end cash needs lift funding rates and stock and bond yields just before month-end; Ariel (1987), Lakonishok & Smidt (1988) and McConnell & Xu (2008) find US equity returns concentrated at the turn of the month; Han, Han & Tian (2025) find the classic window's effect gone after 2001; a practitioner tally (QuantSeeker 2025) finds the wider window still ahead in most equity ETFs but shrinking. Ours: none yet; no score of this card has been paired with a forward return.

**To test later.** The EDA plan (who, pressure, trace, failure rows; three P7 looks on training data: the turn score on the equity ETFs at the screen's open-to-open fill, the same at close-to-close, and the turn window alone against all other sessions). A screen would need a `signal.yaml` with `gate_rules: 2`, `n_trials` 14, a prior.json, a clear pre-check and a trial slot.

<a id="idea-079"></a>
### IDEA-079 · index-hedgers-overpay-sell-the-straddle-when-vol-is-rich

`signal` · **status: graveyard** · **11/15**
*source:* Coval & Shumway (2001, Journal of Finance 56(3), "Expected option returns"): zero-beta S&P 500 straddles lose about 3% a week; Bakshi & Kapadia (2003, Review of Financial Studies 16(2), "Delta-hedged gains and the negative market volatility risk premium"): delta-hedged S&P 500 options lose money on average, more so at the money and when volatility is high, a negative price of volatility risk; Carr & Wu (2009, Review of Financial Studies 22(3), "Variance risk premiums"): S&P 500 variance swaps pay a large negative premium; Goyal & Saretto (2009, Journal of Financial Economics 94(2), "Cross-section of option returns and volatility"): equity options whose implied vol is high against their historical vol earn lower delta-hedged and straddle returns; Cheng (2019, Review of Financial Studies 32(1), 180–227, "The VIX premium"): the VIX-futures premium falls or stays flat when risk measures rise (abstract read), a warning against selling more when vol is high; the owner's ask, 2026-12-08 ("看看有没有 IV carry trade"); the research lead's goal G76, event-flows researcher, 2026-12-08
*applies to:* E-mini S&P 500 options in the lake (`databento/options_chain/cme_*`, owner sign-off WARN 2026-10-02, from 2010-06): the end-of-month European parent EW, one at-the-money straddle a month on the quarterly future it settles into, delta-hedged daily with that future at the settle. Tradable form: S&P 500 index options (ES, SPX or XSP) with the future or SPY as the hedge; whether a given product is on the compliance list is not written here (DX38). Rates form: options on TLT (the owner holds duration through TLT and IEF); OZB/ZB options are a signal only unless compliance says otherwise.
<!-- edges -->
*related:* [IDEA-045](#idea-045) the same short-insurance P&L, gated on the rates curve's dispersion (2s10s), not on implied against realised vol · [IDEA-047](#idea-047) VIX term inversion as a gate on the equity sleeve (ETF weights, no option P&L); this card reads the same inversion only as a failure state · [IDEA-048](#idea-048) volatility memory as a sizing method; this card's realised-vol input is the trailing 21-session vol, not a forecast model · [IDEA-052](#idea-052) VIX spikes as a buy signal for equity ETFs (screened FAIL): a bet on the index's direction after a spike, while this card is delta-hedged and earns the gap between implied and realised vol · [IDEA-058](#idea-058) negative skew as a cross-asset ETF sort; this card sells at-the-money variance, not the skew · [IDEA-076](#idea-076) option-expiration weeks in ETF returns (closed), a flow read with no option P&L · [IDEA-081](#idea-081) the calendar form: the same front premium with next month's vol bought back at the same vega, tested on its alpha after the ES return
*card:* tradable via `options` · evidence `novel` · family `carry` · data `in_lake` · role `alpha`
*sketch:* at the first session of each month, score $s$ = 30-day at-the-money implied vol minus trailing 21-session realised vol of the ES future (`vrp` in the WP-1.2 features, vol points, known that day) → sell one at-the-money end-of-month straddle (EW) when $s$ is above its expanding median to date (known that day; the first 12 months only seed it), otherwise stay out; delta-hedge daily with the future at the settle; close at the second-to-last session of the month (the last one settles against a fixing). Measured as the hedged P&L per unit of the future's notional. One construction, fixed here, not searched.
*eda:* 2026-12-08 (researcher event-flows, plan G76) · plan committed and pushed before any data run (DX42) · concluded 2026-12-08 · **recommendation: close** · **lead decision: close (lead, 2026-12-08)** · the protection bid holds (puts 1.9 times calls in open interest, 25-delta risk reversal negative on every session) but at the money implied stands only 0.9 vol points above trailing realised; the delta-hedged short one-month ATM E-mini straddle earns +17.8 bp of notional a month gross and +10.9 net of 1x costs (P7-1 $t$ 1.15, 2010-07 to 2021-12), +17.7 in 2010–2016 and +0.2 in 2017–2021, March 2020 = 55 months of carry; post hoc its alpha after the ES return is −0.4 bp gross (beta 0.145); timing by implied minus realised refuted (P7-2 slope $t$ −1.29, P7-3 −7.7 bp $t$ −1.45; ledger rows 38-40) · [EDA folder](../studies/2026-12-08_eda_idea079_iv_carry/)
*triage:* 2026-12-08 (researcher event-flows, plan G76, card goal; written before any option price was read: the only data read were the row counts of the built IV feature tables and the parents table) · **written prior; EDA concluded (recommendation close)** · blocked by: instrument: an options P&L model in the native engine (none exists; IDEA-020 and IDEA-045 wait on the same); the EDA builds a research P&L series from the settles, a screen would need the engine model · **Why form (a) and not (b) or (c).** (b) term-structure carry (implied vol rolls down a rising curve; Johnson 2017 reads the VIX term slope as a premium signal) needs a calendar spread of two expiries on every date, so its P&L carries two sets of roll and fill assumptions; it is kept as a P8 input and a failure state (the inverted curve), not the primary score. (c) equity against Treasury implied vol (ES against ZB) needs the OZB chain, verified 2026-12-08 but not signed off by the owner (DATA-4): design only until then. (a) is the form the literature measures directly (delta-hedged at-the-money index options), uses one expiry, and its timing score is an already-built PIT feature. · **Survives next-open fills?** Not the question here: option settles are end-of-day prices and the straddle is entered and hedged at the settle of the scoring session; the fill risk is the spread, priced below (ticks, with a 2x line). · **Live source:** the chain is Databento's CME options (paid vendor, the owner's credits; the history in the lake is signed off WARN to 2025-09), so a live run needs a continuing feed or IBKR's option quotes; the score's realised vol comes from the ES future in the lake. · **Breadth (from the calendar alone, 2026-12-08):** one straddle a month, 2010-07 to 2021-12: **138 monthly trades in training**; to the exploratory cutoff 2025-09-30, 183. Each trade is held about 21 sessions, so the independent observations are the 138 months, not the sessions; the timing read halves them (the score sells in about half the months, from 2011-07). · **Written prior (DX23).** (1) *Expected effect:* the always-on short straddle earns the premium: the 30-day implied vol of the S&P has exceeded the realised vol that followed by about 3 to 4 vol points on average since 1990, about a fifth of the implied level; for a delta-hedged at-the-money straddle this is roughly $\frac{\sigma_I - \sigma_R}{\sigma_I}$ of its premium, about 20% of the premium a month, or 1% of notional at 16% vol, before costs and before the crash months. The timing score: our central prior is a correlation of **0.10** between the entry score and the month's hedged P&L (range 0 to 0.25): Goyal & Saretto find a strong cross-sectional version on single stocks, but Cheng finds the index-level premium does not rise with risk, and Bakshi & Kapadia find the losses larger in high-vol months, so the time-series sign is not settled. (2) *Power:* the lead's table has no single-instrument options universe, so the planted-effect check in the EDA gives the power at this P&L's own shape; a rough count: 138 months, a correlation of 0.10 gives $t \approx 0.10\sqrt{138} \approx 1.2$, about 0.22 detection at the 5% level before the trial count, so the prior sits near the 0.20 line; the always-on premium at a monthly Sharpe of 0.2 (0.7 a year) gives $t \approx 2.3$. **Lead power (2026-12-08, researcher event-flows, G76; `python -m alpha_research.lead power --test screen --universe equity12 --scope time_series --ic 0.10 --n-trials 5`, UP-26 rule set 2 screen table) → **1.00**, not usable here:** the table's IC is a daily IC on 12 ETFs, ours is a monthly correlation on one instrument with 138 observations, so the table overstates by far; the rough count above and the EDA's planted check are the power reads. The looks run only if the planted check clears 0.20. n_trials for a spec: the 1 recorded `carry` row (IDEA-053) + this card's 3 looks + 1 spec = **5**. (3) *One-sign check (VERDICT-014):* the always-on book is short volatility every month, so a positive mean could be beta to a calm sample; the EDA reports the book's correlation with the S&P's own return, the crash legs and the tail, and the timed book must beat the always-on book at the same average exposure, not cash. (4) *Prior art:* IDEA-020 and IDEA-045 (blocked on the same P&L model), IDEA-047, IDEA-052, the 2026-06 volatility workstation study. · **Not a repeat:** checked 2026-12-08 against VERDICTS, closed cards and the signal ledger: no ledger row has an option P&L (the two IDEA-047 rows are ETF-weight gates; IDEA-052's screen is an equity-direction bet; IDEA-076 read ETF returns). IDEA-045 is the closest card: the same short-insurance P&L under a different gate (the rates curve), never built; its P&L series is what this EDA builds first.

**Statement.** Index-option buyers pay more for protection than the volatility that follows: a delta-hedged short at-the-money S&P straddle earns that gap on average, and earns more of it in the months when implied vol stands high against realised vol.

**Thesis.**
- *Economic rationale:* Pension plans, insurers, structured-product desks and funds with drawdown limits must buy index protection whatever its price, while option dealers who sell it hold inventory risk they cannot hedge away (jumps and volatility moves) and charge for carrying it. Selling the straddle and hedging its delta takes the dealers' side.
- *What it earns:* **risk premium** — the variance risk premium: the seller bears the risk that realised volatility jumps above implied, which happens in crashes, when everything else loses too; the hedgers pay it to shed that risk.
- *When it fails:*
  - a volatility shock: realised vol jumps far above the implied vol sold, the crash legs of 2018-02-05 and 2020-03 · proxy `vol_spike`
  - a sustained high-volatility regime, where Bakshi & Kapadia's losses concentrate and Cheng finds the premium does not widen · proxy `high_vol`
  - an equity bear market, where realised vol stays high for months and hedgers stay paid · proxy `equity_bear`
  - crowding: short-vol products and dealers' supply compress the premium (the 2017 short-vol boom before 2018-02-05) · proxy `post_2021`
  - the implied-vol term structure inverts (stress priced at the front) · not measurable: no regimes.py proxy reads the implied-vol curve (`curve_inverted` is the Treasury 2s10s curve); the EDA reads the inversion from the IV features' `term_slope` below zero

**Mechanism — who pays, why it persists.** The payer is the natural buyer of index protection: institutions with drawdown limits or guarantees to hedge, who need the put more than they mind its price. The dealer who sells it must hold capital against jump and vega risk that delta hedging does not remove, and charges for it. The premium persists because the risk is real and arrives at the worst time: a seller loses most of a year's carry in a week of crash, so capital that could arbitrage it away is limited exactly when it would be needed. It may shrink when sellers crowd in (short-vol products before 2018).

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | A named payer (protection buyers), a named risk (jumps and vol moves the dealer cannot hedge) and decades of evidence on the S&P; not 5 because the timing half (more premium when implied is rich) has mixed evidence at the index level. |
| Durability | **3/5** | Published since 2001 and still positive on average, but crowding (2017) and crash years take years of carry back; the timing half has no stable sign in the literature. |
| Testability | **4/5** | The chain is in the lake and signed off, and the IV features are built; not 5 because the native engine has no options P&L, so the EDA builds a research series, and a screen would need the engine model. |

**Evidence so far.** Published, not ours: Coval & Shumway (2001) and Bakshi & Kapadia (2003) find hedged and zero-beta S&P option positions lose money for the buyer; Carr & Wu (2009) find a large negative variance risk premium on the S&P; Goyal & Saretto (2009) find options rich against historical vol earn less (single stocks, cross-section); Cheng (2019) finds the VIX-futures premium does not rise with risk. Ours: none yet; no option P&L in this repo has been paired with a score.

**To test later.** The EDA plan (who, pressure, trace, failure rows; three P7 looks on training data: the always-on hedged straddle, the timing score, and the timed book against the always-on book at the same exposure). Forms (b) term-structure carry and (c) ES against ZB implied vol after DATA-4 is signed off. A screen would need an options P&L model in the native engine, an option `signal.yaml` path, a prior.json, a clear pre-check and a trial slot.

<a id="idea-081"></a>
### IDEA-081 · only-front-month-variance-is-paid-sell-the-calendar

`signal` · **status: unvalidated** · **11/15**
*source:* Dew-Becker, Giglio, Le & Rodriguez (2017, Journal of Financial Economics 123(2), 225-250, "The price of variance risk"): S&P 500 variance claims pay a large premium for realised variance over the next weeks and almost none for news about variance further out; Andries, Eisenbach, Schmalz & Wang (2015, SSRN working paper, "The term structure of the price of variance risk"): the price of variance risk is most negative at the shortest maturities and shrinks with maturity; Johnson (2017, Journal of Financial and Quantitative Analysis 52(6), 2461-2490, "Risk premia and the VIX term structure"): the slope of the VIX curve carries the variance premium; Eraker & Wu (2017, Journal of Financial Economics 125(1), 72-98, "Explaining the negative returns to volatility claims: an equilibrium approach"). Our own: IDEA-079's EDA (2026-12-08): the hedged short front straddle's carry was the equity beta (alpha after the ES return −0.4 bp a month); the owner's ask of 2026-12-08 ("看看有没有 IV carry trade"); lead goal G79.
*applies to:* E-mini S&P 500 options in the lake (`databento/options_chain/cme_*`, owner sign-off WARN 2026-10-02, from 2010-06): the end-of-month European parent EW, a calendar of this month's and next month's at-the-money straddles at one strike, each delta-hedged daily with the future it settles into. Tradable form: S&P 500 index options (ES, SPX or XSP) with the future or SPY as the hedge; whether a given product is on the compliance list is not written here (DX38). The same split (front against back) on any index with two listed monthly expiries.
<!-- edges -->
*related:* [IDEA-079](#idea-079) the same front premium sold outright, closed (its carry was the equity beta); this card buys the next month's vol back so the bet is the front premium, not the vol level or the market · [IDEA-047](#idea-047) the VIX curve's inversion as a gate on ETF weights (no option P&L); this card trades the two ends of the implied curve and reads the inversion only as a failure state · [IDEA-052](#idea-052) a bet on the index's direction after a VIX spike (screened FAIL); this card is delta-hedged and vega-matched, with no view on direction or on the vol level
*card:* tradable via `options` · evidence `novel` · family `carry` · data `in_lake` · role `alpha`
*sketch:* at the first session of each month, sell the at-the-money end-of-month straddle (EW) expiring this month and buy $k$ of next month's EW straddle at the same strike, $k$ = the front straddle's vega over the back straddle's vega at entry (vega-neutral at entry, fixed for the month); delta-hedge each leg daily at the settle with the future it settles into; close both legs at the second-to-last session of the month. Measured as the hedged P&L per unit of the future's notional, and as its alpha after the ES future's return over the same hold. Every month, no score. One construction, fixed here, not searched.
*eda:* 2026-12-08 (researcher event-flows, plan G79) · plan committed and pushed before any data run (DX42) · concluded 2026-12-08 · **recommendation: close** (lead decides) · the who link holds (puts within 35 days carry 2.2 times the next month's open interest, every year 2010-2025) but the front premium is thin: front implied +0.9 vol points above the vol just realised (65% of months; −0.3 since 2022); one vega-neutral calendar costs 10.2 bp of notional a month at 1x over training, above the literature's best-case gross alpha (+5 bp); at the card's prior (alpha after the ES return −3 bp net) the look detects 0 times in 500 and at the high end (+2 bp) 0.12, below the 0.20 line, so P7-1 stays unspent (no look, no ledger row) · [EDA folder](../studies/2026-12-08_eda_idea081_iv_calendar/)
*triage:* 2026-12-08 (researcher event-flows, plan G79, card goal; written before any option price of the back month was read: the only data read for this card were the counts of listed EW expiry months with a settle on six dates; IDEA-079's front-month results are known and used below) · **written prior; EDA concluded (recommendation close)** · blocked by: instrument: an options P&L model in the native engine (none exists; IDEA-020, IDEA-045 and IDEA-079 wait on the same); the EDA builds a research P&L series from the settles, a screen would need the engine model · **Why (b1) and not (b2) or (w).** (b2) the VIX futures curve is not in the lake: CBOE's free daily settlement files would need a download (the owner's word first) and a verification under the data SOP before any research read, and a short front VIX future is a levered short on the vol level, the exposure IDEA-079 showed to be the equity beta. (w) the delta-hedged out-of-the-money put is the crash leg itself: the put skew is the price of the ES crash beta, so its alpha after the ES return is the hardest case. (b1) is the form the literature separates from the vol level (front variance paid, forward variance not), uses the chain already built and checked for IDEA-079, and is the one whose alpha after the ES return has a reason to differ from IDEA-079's. · **Not a re-screen:** IDEA-079 sold the front straddle outright (net short vega and gamma); this card holds no vega at entry and half the front's gamma, so its P&L is the front premium over the back's, a different series; IDEA-047 gates ETF weights on the VIX curve and IDEA-052 bets on the index after spikes, neither has an option P&L. The reversed timing rule of IDEA-079's close memo is not used (designed after its result). · **Survives next-open fills?** Not the question here: option settles are end-of-day prices and every trade is at the settle; the fill risk is the spread, priced below (ticks, with a 2x line). · **Live source:** the chain is Databento's CME options (paid vendor; the history in the lake is signed off WARN to 2025-09), so a live run needs a continuing feed or IBKR's option quotes. · **Breadth (from the calendar alone):** one calendar a month, 2010-07 to 2021-12: **138 monthly trades in training**; 183 to 2025-09-30; the six dates checked list the next month's EW with a settle on 310 to 682 strikes. · **Written prior (DX23).** (1) *Expected effect:* IDEA-079 measured the front straddle at +17.8 bp of notional a month gross over training, beta 0.145 to the ES return, alpha −0.4 bp. The back leg, bought $k \approx 0.7$ times, holds about half the front's gamma and all its vega; if forward variance is unpaid (Dew-Becker et al.), the calendar keeps about half the front's carry (about +9 bp gross) and halves its beta (about 0.07), and the long back leg's crash payoff at no premium lifts the alpha after the ES return to about **+5 bp a month gross** (range 0 to +10). Costs: 1 tick per option per trade on $4(1+k) \approx 7$ options, about 1.7 index points (about 6.5 bp of notional at the training mean forward) plus the hedge's half ticks (about 1.5 bp), about **8 bp a month at 1x**. The central prior for the look's statistic, **alpha after the ES return net of 1x costs, is −3 bp a month** (range −8 to +2). (2) *Power:* at a monthly sd of about 55 bp (half the front straddle's 104), 138 months give $t \approx -3/(55/\sqrt{138}) \approx -0.6$ at the prior and $t \approx 0.4$ at the high end: detection near 0 at the prior and about 0.10 at the high end, so the prior sits below the 0.20 line; the EDA's planted check on this series' own shape is the power read, and the look runs only if it clears 0.20 at the prior. **Lead power (2026-12-08, researcher event-flows, G79; `python -m alpha_research.lead power --test screen --universe equity12 --scope time_series --ic 0.04 --n-trials 6`, UP-26 rule set 2 screen table) → **0.41**, not usable here:** the table's IC is a daily IC on 12 ETFs, ours is a monthly mean on one instrument with 138 observations; the rough count above and the EDA's planted check are the power reads. n_trials for a spec: the 4 recorded `carry` rows (IDEA-053, IDEA-079's three looks) + this card's 1 look + 1 spec = **6**. (3) *One-sign check (VERDICT-014):* the calendar is short the front premium every month, so a positive mean could be beta to a calm sample; the look's statistic is the alpha after the ES return, with the raw mean, the crash legs and the tail reported beside it. (4) *Prior art:* IDEA-079 (front straddle, closed), IDEA-020 and IDEA-045 (blocked on the same P&L model), IDEA-047, IDEA-052. · **Not a repeat:** checked 2026-12-08 against VERDICTS, closed cards and the signal ledger: the only option P&L rows are IDEA-079's three looks (front straddle, outright).

**Statement.** Index-option buyers pay for protection against the volatility of the next few weeks, not for exposure to volatility further out: selling this month's at-the-money S&P straddle and buying next month's at the same vega earns the front month's premium without the vol-level bet, and should earn it after the market's return.

**Thesis.**
- *Economic rationale:* Hedgers who must hold protection (pension plans, insurers, structured-product desks, funds with drawdown limits) buy mostly short-dated puts and roll them, so dealers carry the short-dated gamma and jump risk they cannot hedge and charge most for it at the front of the curve. Volatility further out is a smoother, more hedgeable exposure, and the literature finds it priced near zero. Selling the front and buying the back at the same vega takes the dealers' side of the expensive end and hedges the vol level with the cheap end.
- *What it earns:* **risk premium** — the premium for short-dated realised variance (the gamma and jump risk of the next weeks): the seller bears the risk that the index moves far more this month than the front implied vol priced, and the hedgers pay it to shed that risk; the vega-matched back leg sheds the vol-level risk that the literature finds unpaid.
- *When it fails:*
  - a volatility shock: realised vol this month jumps far above the front implied vol, and the back leg's vega gain covers only part of the front's gamma loss, the crash legs of 2018-02-05 and 2020-03 · proxy `vol_spike`
  - a sustained high-volatility regime, where the front implied vol rises above the back (an inverted curve) and the calendar buys back vol at a level that falls as the stress fades · proxy `high_vol`
  - an equity bear market, where realised vol stays high for months and the front premium is realised, not earned · proxy `equity_bear`
  - crowding at the front: short-dated option selling (weekly and zero-day options, short-vol products) compresses the front premium against the back · proxy `post_2021`
  - the implied-vol curve inverts at entry (stress priced at the front) · not measurable: no regimes.py proxy reads the implied-vol curve (`curve_inverted` is the Treasury 2s10s curve); the EDA reads the inversion from the two legs' implied vols at entry

**Mechanism — who pays, why it persists.** The payer is the protection buyer who rolls short-dated puts: the cheapest way to cap a month's drawdown is a one-month put, so demand concentrates at the front. The dealer short that gamma must rebalance into every move and cannot hedge a jump, and prices that risk at the front; the vol of the next months, which moves slowly and can be offset with longer options, is priced near fair. The premium persists because the front gamma risk arrives as crashes, when capital to sell it is scarcest. It shrinks if short-dated selling crowds in (weekly and zero-day options after 2021).

| | | |
|---|:--:|---|
| Economic rationale | **4/5** | A named payer (rolling protection buyers), a named risk (short-dated gamma and jumps) and a published split of the premium by maturity (Dew-Becker et al. 2017; Andries et al. 2015); not 5 because IDEA-079 found the front premium on ES options since 2010 small and mostly beta. |
| Durability | **3/5** | Published since 2015, and the post-2021 flood of short-dated option selling may compress exactly the front premium this card sells. |
| Testability | **4/5** | The chain is in the lake and signed off, the front leg is built and checked for IDEA-079, and the next month's EW is listed with settles; not 5 because the native engine has no options P&L, so the EDA builds a research series, and a screen would need the engine model. |

**Evidence so far.** Published, not ours: Dew-Becker et al. (2017) find the S&P variance premium concentrated in realised variance over the next weeks, with forward variance claims earning about nothing; Andries et al. (2015) find the price of variance risk most negative at short maturities; Johnson (2017) finds the VIX curve's slope carries the premium. Ours: IDEA-079's front straddle (+17.8 bp a month gross, +10.9 net, alpha after the ES return −0.4 bp gross; closed). No calendar P&L in this repo yet.

**To test later.** The EDA plan (who, pressure, trace, failure rows; one P7 look on training data: the alpha after the ES return of the always-on calendar, net of 1x costs, with the raw mean beside it), run only if the planted check clears 0.20 at the prior. A screen would need an options P&L model in the native engine, an option `signal.yaml` path, a prior.json, a clear pre-check and a trial slot.

---

## Merges and independent arrivals

*The same mechanism reached from two unrelated reports is one idea with two sources — and the
independent arrival is itself evidence. Deliberate non-merges are recorded too.*

- [IDEA-001](#idea-001) = 'stock-bond-correlation-is-the-position' (Bridgewater 2012 risk-parity) + 'correlation-sign-selects-diversifier' (GS GOAL 2026-07). Same discount-rate mechanism reached from opposite ends: the 2012 note's construction is short the correlation, the 2026 note uses the correlation sign to pick the diversifier. Independent arrival 14 years apart across a product note and an allocation note is strong evidence the mechanism is real, not a narrative. Kept the 2012 'you are the holder of the everything-falls state' compensated-risk framing plus the 2026 mandated-allocator counterparty.

- [IDEA-003](#idea-003) = 'payoff-identity-dictates-the-statistic' (GS rates-vol 2025-11) + 'moment-match-selector-to-premium' (GS EM trader 2026-07). Identical failure: a two-moment statistic applied to a premium that exists to compensate the third moment. Kept the EM note's stronger mechanism (the evaluation metric itself creates the incentive to sell the tail; the hedger buying the insurance is the counterparty) and the rates note's algebraic derivation (the gamma P&L identity). Two GS desks nine months apart making the identical omission argues house methodology, which is itself the finding.

- [IDEA-020](#idea-020) = 'convexity-barbell-inside-the-sleeve' (rates-vol 2025-11) + 'funding-currency-carry-crash-asymmetry' (GOAL 2026-07). One construction principle: buy the tail back inside the same risk factor, at the point of the term or skew structure where mandated protection demand is NOT concentrated. Rates version is horizon segmentation (near gamma rich, far vega cheap); FX version is the carry-crash asymmetry (cheapest convexity exactly when carry is widest and shorts most crowded). Kept both instances; the FX half supplies the named compensated risk the rates half only implies.

- [IDEA-022](#idea-022) = 'vol-target-deleveraging-flow' (Bridgewater 2012) + 'flow-response-function-not-position-level' (GS CTA 2026-06). Same price-insensitive party (a fund executing a pre-committed rule under a vol target and margin agreement) and the same tradable object. Kept the CTA note's general formulation (model the derivative of position with respect to price) and the 2012 note's specific calendar-predictable vol-spike trigger. NOT merged with [IDEA-006](#idea-006) despite superficial similarity: mandate rebalancing carries the OPPOSITE sign (contrarian, cannot trend) and the GPIF digest is explicit that the two must never be aggregated — that sign-convention warning is carried in [IDEA-006](#idea-006)'s statement.

- [IDEA-026](#idea-026) = 'negative-carry-implies-max-holding-period' (JPY desk 2026-04) + 'amortize-valuation-gap-against-carry' (EM trader 2026-07) + 'flow-headline-signal-to-noise-triage' (GPIF flows 2026-07). Three digests independently arrived at one operation: convert a level claim into a per-unit-time rate through its delivery or reversion horizon, then compare it to the competing rate over the same period — carry, valuation drag, or realised noise. Triple independent arrival is the strongest such signal in the pool. Kept all three counterparty accounts (carry receiver paid for patience; horizon mismatch in evaluation windows; headline-chasing liquidity demand).

- [IDEA-031](#idea-031) = 'stretched-and-already-reverting' (rates-vol 2025-11) + 'directional-realized-vol-asymmetry-vs-skew' (JPY desk 2026-04). This is the near-duplicate the calibration brief flagged. Both say the same level is two different states depending on direction of travel — the rates note applies it to the entry filter, the JPY note to the vol estimate. Kept the rates note's flow-exhaustion mechanism (forced hedgers and short-gamma dealers still executing in the widening phase) as the scored mechanism, and demoted the JPY note's positioning-based asymmetry to an explicitly weaker second half. The merge is scored on the stronger half for economic rationale and penalised on the weaker half for durability — it must not launder the weak idea.

- [IDEA-043](#idea-043) = 'gradualist-forecast-prior' (Fed balance sheet 2026-05) + 'publisher-trade-book-conviction-tell' (GPIF flows 2026-07). Two facets of one thing: research output is a reputational product, so its stated conviction and pace are systematically biased, and both debias through the same artefact — an archive of dated claims with falsifiable pace numbers, joined to the publisher's contemporaneous tracked book and to realized outcomes. Same data requirement, same remedy.

- [IDEA-028](#idea-028) = 'annual-average-growth-artifact' (GS Japan 2026-01) + 'reserve-share-not-balance-sheet-size' (GS Fed balance sheet 2026-05) + **'residual-attribution test' (GS CTA 2026-06, added 2026-08-15)**. The third arrival is the same operation carried one step further: the first two say *recompute the headline from its components*, the third says *and when the recomputation misses, read the residual*. Sign-coherent residuals across independent cells mean an omitted component set (keep the claim, discount by the unattributed fraction); sign-random residuals mean transcription noise; large sign-incoherent residuals mean aggregate and breakdown came from different runs. Kept the reserves version's stronger causal account (currency demand and fiscal cash management are exogenous to the asset side) alongside the growth version's cleaner arithmetic, and persisting because the correct series is less convenient than the headline. Kept the growth and reserves halves as the scored content and added the residual test as an extension — **no score change**: three arrivals of a measurement discipline still name no counterparty, and economic rationale stays at 2. NOT merged with [IDEA-041](#idea-041) (count independent estimates, not outputs), which is adjacent but distinct: [IDEA-041](#idea-041) asks *how many models produced these numbers*, [IDEA-028](#idea-028) asks *do these numbers add up and what does the gap mean* — one is about dependency structure, the other about arithmetic completeness, and the CTA note fails both independently.

- [IDEA-041](#idea-041) = 'forecast-tree-node-concentration' (GS Japan 2026-01) + 'count-models-not-numbers' (GS CTA 2026-06). Identical root principle — count independent sources of variation, not outputs — applied to position sizing and to note auditing respectively. NOT merged with [IDEA-018](#idea-018) (effective-breadth discount), which is kept separate because it converts the same intuition into a specific implementable adjustment to the deflated-Sharpe / MinBTL inputs in alpha_research/backtests/stats/cross_validation.py, applied to our own strategies rather than to external prose. The kinship is real and worth noting; the implementable version deserves its own entry and a higher score.

- NOT MERGED, deliberately: [IDEA-008](#idea-008) (leverage-aversion-premium) and [IDEA-025](#idea-025) (sharpe-gain-is-diversification-not-leverage) both concern the financing leg of the same 2012 note, but one is a compensated-risk return source and the other is a diagnostic showing where the return is not. Also not merged: [IDEA-005](#idea-005) (issuance-mix locates the squeezed sector) and [IDEA-042](#idea-042) (free-float denominator sizes the effect) — they are in productive tension, since [IDEA-042](#idea-042)'s discipline is what would have shrunk the GPIF note's own 3-6bp claim to ~1.2bp.

---

## Thin yield — reports that produced little, and why that is the right outcome

- No report yielded zero transferable ideas, but two came close for opposite reasons and should be treated as thin. (1) GS CTA bond-futures flow monitor (2026-06-09, flows_gs_cta-bond-futures_2026-06-09.md). Five raw candidates, and after merging its flow-response method into [IDEA-022](#idea-022) and its 'count models not numbers' into [IDEA-041](#idea-041), only three survive as its own contribution — [IDEA-036](#idea-036) (threshold dispersion, eco 3), [IDEA-040](#idea-040) (positioning saturation, eco 3) and [IDEA-046](#idea-046) (calendar convexity, eco 1, the lowest-scoring idea in the entire pool). The digest's own essence concedes the note contains six scenario numbers descending from one undisclosed model, i.e. one piece of evidence, and the source disclaimer states the simulated backtest carries 'no assurance'. A weekly positioning monitor is a data product, not an idea product; the transferable content was the reader's critique of it rather than its analysis. That is the right outcome, not a harvesting failure. **Update 2026-08-15 (third pass):** it contributed a fourth time, as a third source on [IDEA-028](#idea-028) (the residual-attribution test) — and note *how*: again as a critique, this time of its own arithmetic, not as an argument it makes. Three passes have now produced the same pattern, which upgrades the thin-yield diagnosis from an observation to a settled property of this source. Its own analysis has yielded one buildable mechanism ([IDEA-036](#idea-036)) across three readings; everything else it has given the pool is a rule for auditing documents like it.

- (2) Bridgewater risk-parity note (2012, factor_bridgewater_risk-parity_2012.md). Superficially productive — it contributed to [IDEA-001](#idea-001), [IDEA-004](#idea-004), [IDEA-008](#idea-008), [IDEA-022](#idea-022) and [IDEA-025](#idea-025) — but note what actually happened: its own thesis (equalize risk contribution and lever the low-vol sleeves) survives only as a measurement correction ([IDEA-004](#idea-004), eco 4) and a diagnostic showing the claimed Sharpe gain does not come from leverage ([IDEA-025](#idea-025), eco 3). The two highest-scoring ideas traced to it, [IDEA-001](#idea-001) (the correlation position) and [IDEA-008](#idea-008) (leverage aversion), arrive as CRITIQUES of the note rather than as its argument — the note never articulates the betting-against-beta mechanism that supplies its premium, and never names the correlation assumption its whole construction is collateralized by. A note whose best transferable content is the thing it declined to say is thin in a specific and diagnosable way: it presents only descriptive statistics (vol ratios, quadrant maps, taxonomies) and no inferential ones anywhere.

- Two further observations on yield concentration. The GS Japan macro outlook (2026-01) produced one genuinely strong signal ([IDEA-015](#idea-015), effective-vs-marginal refi runway, eco 4 / dur 5) and then three research-hygiene rules, which is what happens when a note's three pillars rest on a single wage regression — the methodology critique out-yields the content. Conversely the GS JPY desk note (2026-04) was the richest single source in the pool by economic rationale, contributing two 5s ([IDEA-005](#idea-005) issuance-mix, [IDEA-002](#idea-002) structure geometry) plus [IDEA-011](#idea-011) which has the highest testability of any signal here; the sell-side note with the most conflicted incentives produced the most auditable ideas, precisely because its claims rest on public quantities (issuance calendars, absorption capacity, strike placement) that a reader can check.

---

## Calibration record

*Ten agents read one digest each in isolation, so their 1–5 scales drifted. A single pass re-scored
the pool against fixed anchors. Every changed score is listed.*

**Distribution.** 46 ideas from 56 raw candidates after 8 pairwise merges and 1 triple merge. FINAL DISTRIBUTIONS. Economic rationale — 5: 9 ideas (20%), 4: 15 (33%), 3: 14 (30%), 2: 7 (15%), 1: 1 (2%). Discriminating: the 5s are exactly the ideas that name a counterparty who must trade (GPIF's statutory band, LCR-bound banks, solvency-regulated lifers, leverage-barred mandates, the fee-paying allocator, the dealer who sets the strikes, the global duration pool, the crash-insurance buyer), and everything below 4 explicitly lacks one. Durability — 5: 18 (39%), 4: 19 (41%), 3: 7 (15%), 2: 1, 1: 1. Deliberately top-heavy and I am not flattening it: this skew is a real finding, not a calibration failure. Durability 5 was earned two ways — arithmetic identities that cannot decay (variance algebra, roll-down, statistical carryover, the reserve identity, Sharpe scale-invariance, effective-N) and mandate/regulation plumbing on decade clocks. The composition tells you something uncomfortable about the pool: it is long durable METHODS and short durable SIGNALS. Of the 18 durability-5s only 5 are signals or regimes; the rest are methods and risk rules. Testability — 5: 6 (13%), 4: 11 (24%), 3: 22 (48%), 2: 7 (15%), 1: 0. The modal 3 is honest and informative: the binding constraint on this pool is not proprietary data but registry wiring plus a handful of free public connectors (SPF dispersion, HLW r*, CFTC COT, ACM term premium, BIS REER, BIS policy rates, Treasury QRA, NY Fed SOMA maturity ladder, CBOE PPUT/PUTW). Live checks confirmed that WRESBAL, SOFR, T5YIE, DFII10, DGS1, GDPC1, ^N225 and 13 EM FX crosses are physically present in the lake or defined in core/market_data_service.py yet raise ValueError through alpha_research.quant_data.api.get_data — each is one line in ticker_map.py. No idea scored testability 1, and that is itself worth recording: every surviving idea has at least a public-proxy route, which says something about how much sell-side 'proprietary' analysis rests on free data. The two genuine infrastructure walls, not data walls, are the absence of any options pricing/P&L module in alpha_research/backtests (blocks [IDEA-020](#idea-020) and [IDEA-046](#idea-046)) and the absence of any repo/OIS instrument series (blocks the tradeable leg of [IDEA-013](#idea-013)). Totals run 5 to 15 with a median of 11; the top decile ([IDEA-001](#idea-001) through [IDEA-004](#idea-004)) are all either merged-from-two-sources or identity-grade, which is the pattern you would want.

**Housekeeping pass, 2026-08-11 (cross-reference IDs repaired).** During the re-digest of
`flows_gs_cta-bond-futures_2026-06-09` it was confirmed that the prose sections below — the merge
record, the thin-yield notes and this Changes list — still carried **pre-renumbering idea IDs**, so
grepping the pool for an idea landed on an entry belonging to a different report. Sixteen references
were corrected against the canonical `### IDEA-NNN · slug` headings; each was verified mechanically
by slug, so these are transcription repairs, **no score, wording or ranking was altered**. The
corrected pairs: mechanical-replicant 014→013, funding-leg-as-first-order-choice 043→023,
horizon-match-regressors 023→024, sharpe-gain-is-diversification 024→025, fair-value-residual
028→033, positive-carry-hedges 036→034, threshold-proximity-dispersion 033→036, tsmom 032→037,
ois-strip-level-vs-pace 037→038, backstop-censors-the-tail 042→039, positioning-saturation 038→040,
free-float-denominator 039→042, publisher-credibility-ledger 040→043. A slug-vs-ID consistency check
now reports zero mismatches. *If a future pass renumbers the pool again, re-run that check — the
headings are canonical and the prose is not.*

**Interconnection pass, 2026-08-17 (link layer added; nine mis-pointed cross-references repaired).**
The library's citation network was already dense — 105 `IDEA-NNN` citations across the ten digests and
~40 idea-to-idea references in the prose — but stored entirely as plain text, so none of it was
navigable and no backlink existed anywhere. This pass made the existing network clickable and added
the outward edges: 85 idea-to-idea anchor links, 57 `*source:*` links from each entry to its digest,
105 digest back-links to the pool, and per-entry `*literature:*` / `*study:*` / `*platform:*` lines
pointing into `../papers/`, `../studies/` and `alpha_research/`. 588 relative links now resolve, zero
broken. **No score, wording or ranking of any entry's analysis was altered.**

**Re-score, 2026-10-25 (owner decision).** [IDEA-017](#idea-017) Testability 4 → 3 (total 12 → 11, card data `reachable`, status back to `unvalidated`): its credit-spread series only reach back to 2023-10 in the lake (FRED's three-year ICE limit), which the original "verified directly" check — rows resolve, not how far back — missed. No other score changed.

**Track C pass, 2026-10-28 (two entries from the execution plan).** EXECUTION_PLAN v2 §4 names Track C's inputs; two of them are distinct mechanisms with no entry yet and took the next unused IDs: [IDEA-049](#idea-049) (duration carry + roll-down, 4/4/5) and [IDEA-050](#idea-050) (the priced policy path, 3/3/4). The third input, ZN trend, is the Treasury slice of the trend family already screened in Track A ([IDEA-037](#idea-037)) and got no entry. Three reciprocal edges were added (049–001, 049–007, 050–038). No existing score changed.

**Study pass, 2026-10-24 (two entries from a platform study; owner decision KNOW-5).** The [VIX cross-asset study](../studies/2026-10-18_vix_cross_asset/FINDINGS_LOG.md) produced three leads. Two are new mechanisms and took the next unused IDs: [IDEA-047](#idea-047) (inversion depth as the stress state, 3/4/4) and [IDEA-048](#idea-048) (two-speed volatility memory, 3/5/5). The third — the 2021 stock–bond break — is the mechanism [IDEA-001](#idea-001) already states, so it was recorded as evidence on that entry rather than minted as a duplicate. Four reciprocal edges were added (047–001, 047–009, 048–024, 048–037); the Shape counts in *How the pool interconnects* describe the 46-idea pool of 2026-08-17. No existing score changed.

Repairing the references came first, because linkifying a wrong ID only makes it wrong and clickable.
Nine references pointed at the wrong entry — the 2026-08-11 pass above fixed thirteen and left these,
and its claim that "a slug-vs-ID consistency check now reports zero mismatches" did not hold. The
reason it survived two passes is worth recording: `check_ideas_integrity.py` verified only that a
cited ID *exists*, never that it matches the slug the sentence describes, so every one of these passed
a green check. The corrected pairs, each verified by slug against the canonical `### IDEA-NNN ·`
headings: the merge record's `IDEA-027` entry was a pre-renumbering duplicate of the `IDEA-028`
entry below it and was folded into it; direction-of-travel merge 029→031; sharpe-gain-is-diversification
024→025 (twice, in the not-merged note and the thin-yield note); issuance-mix 006→005 (twice, in the
not-merged note and the thin-yield note); free-float-denominator 039→042 (twice); mandate-rebalancing
005→006 (twice, in IDEA-022's non-merge note and as the economic-rationale-5 anchor). Note the
direction of the error: `IDEA-005` and `IDEA-006` were transposed throughout the prose while the
digests carried them correctly, so the digests — not this file — were the reliable copy.
The checker was extended in the same pass to close that blind spot.

**Changes:**

- ANCHORS SET FIRST. Economic rationale 5 = [IDEA-006](#idea-006) (mandate-rebalancing-is-contrarian-flow): a single named entity with a legally defined +/-6ppt band around a 25% target, a statutory mandate, no discretion to abstain, and a sign computable ex ante from public disclosures. Nothing else in the pool has a counterparty this literally forced. Economic rationale 1 = [IDEA-046](#idea-046) (calendar-clustered-trigger-resolution): the payer is explicitly not identified, the event-vol premium is already competitively traded, the residual edge is conceded to be an assumption, and there is zero quantitative evidence. Every other score was set by asking 'is this closer to GPIF's statutory band or to the NFP-convexity assumption?'
- Durability 1 anchor = [IDEA-045](#idea-045) (premium-scales-with-priced-dispersion): ex-post fitted thresholds, highly autocorrelated flat-curve regimes so the effective sample is a handful of episodes, a curve-to-vol link resting on a reaction function that has changed since 2003, and no way to detect regime end. That is the rubric's 1 exactly. Durability 5s were reserved for arithmetic identities and mandate/regulation plumbing.
- Ten extractors ran a compressed 3-5 scale — 47 of 56 raw scores sat at 3 or 4. Twenty-two scores were changed, listed below.
- [IDEA-001](#idea-001) stock-bond-correlation: economic rationale 4 -> 5 for the GOAL half. The extractor docked it because the flexible investor 'avoids a loss rather than monetises a premium', but the merged idea's core claim is a genuine compensated risk (someone must hold the everything-falls state), which the 2012 half states correctly.
- [IDEA-003](#idea-003) moments-must-match-the-premium: economic rationale 5 -> 4. The EM extractor gave 5 for naming the crash-risk counterparty. Downgraded to preserve the distinction between methods that stop you overpaying (this) and methods that capture a literal transfer ([IDEA-014](#idea-014), the fee audit, kept at 5). Testability confirmed at 5 by inspection: performance.py computes skew and excess kurtosis, report.py and professional_report.py render them, and stats/ ships bootstrap, cross_validation, minimum_backtest, multiple_testing, sharpe_tests.
- [IDEA-013](#idea-013) mechanical-replicant: testability 2 -> 3. The extractor scored the manager-index side only. Verified the replicant side is fully buildable (SPY, QQQ, TLT, IEF, GLD, USO and all seven G10 crosses resolve), and DBMF/KMLM are free via yfinance behind one registry line — the licensed index is the residual gap, not the whole test.
- [IDEA-016](#idea-016) flat-balance-sheet-is-tightening: testability 4 -> 3. Verified WRESBAL and WTREGEN raise ValueError through get_data despite sitting in fed_liquidity.parquet, CURRCIR is in neither registry nor lake, and TLAACBW027SBOG is in neither. Three of four inputs are unreachable from the research API — that is a 3, not a 4.
- [IDEA-017](#idea-017) capital-structure-valuation-wedge: testability held at 4 but for a corrected reason. The source digest listed the credit leg as a gap; a live call confirmed BAMLH0A0HYM2 returns data through get_data and BAMLC0A0CM is registered. The credit leg is NOT a gap; the equity forward-P/E leg is.
- [IDEA-018](#idea-018) effective-breadth-discount: testability 3 -> 4. Verified alpha_research/backtests/stats ships cross_validation.py, minimum_backtest.py and multiple_testing.py, and runners/ contains working position-producing entrypoints — the adjustment is implementable against existing code, not merely conceivable.
- [IDEA-022](#idea-022) forced-flow-response-function: testability 4 -> 3. The CTA extractor claimed 'data in the lake covers US Treasury futures (IBKR_RATES_FUTURES: ZB/ZN/ZF/ZT)'. Verified false: those are IBKR live-feed definitions in core/market_data_service.py, ZN raises ValueError through get_data, and no bond-futures price series exists in the Parquet lake. Even the US panel must be ETF-proxied.
- [IDEA-025](#idea-025) sharpe-gain-is-diversification-not-leverage: economic rationale 4 -> 3. It identifies where the edge is NOT — derivative of [IDEA-008](#idea-008) and [IDEA-001](#idea-001) rather than a source of return.
- [IDEA-033](#idea-033) fair-value-residual: economic rationale 4 -> 3. The extractor scored the underlying premium; the idea is the specification technique, and nobody is forced to mis-price a residual.
- [IDEA-024](#idea-024) horizon-match-regressors: economic rationale 4 -> 3, for the same reason — a scoping rule for other people's signals, and the source note does not even make the argument.
- [IDEA-037](#idea-037) tsmom: testability held at 4 with a corrected basis. Verified SPY, QQQ, TLT, IEF, SHY, GLD, USO and all seven G10 crosses resolve with yfinance fallback, so a four-sleeve proxy is buildable today; DBC, UUP, EFA, EEM, TIP do not resolve. Also verified the extractor's claim that fx/commodities/rates_yf bundles start 2024-02 — correct.
- [IDEA-036](#idea-036) threshold-proximity-dispersion: testability 4 held, basis corrected — XLB and XLI were confirmed resolving through the US_ETFS expansion in ticker_map, so the sector panel is live even though those tickers are absent from _ETF_ENTRIES.
- [IDEA-034](#idea-034) positive-carry-hedges: economic rationale 4 -> 3. The named constrained party is your own investment committee — a self-inflicted constraint — and the cost gap it exploits (the VRP) is well known and priced.
- [IDEA-038](#idea-038) ois-strip-level-vs-pace: economic rationale 3 -> 2. An arithmetic decomposition with no counterparty and no compensated risk; the extractor's 3 was generous relative to the anchors.
- [IDEA-040](#idea-040) positioning-saturation: economic rationale 4 -> 3. The capacity bound is never observed — it is inferred from a trailing 1-year range that drifts with realized vol, which is a statistical artifact rather than the disclosed mandate limit the mechanism requires.
- [IDEA-042](#idea-042) free-float-denominator: economic rationale 4 -> 3. A denominator discipline that improves the sizing of other people's claims, not a position.
- [IDEA-043](#idea-043) publisher-credibility-ledger: economic rationale 3 -> 2 (merged). No market counterparty at all. Testability held at 3 on verification that knowledge/reports/ holds 10 digests — the archive seed is real but only ~3-5 entries are scorable against a ~30-entry minimum.
- [IDEA-039](#idea-039) backstop-censors-the-tail: economic rationale 4 -> 3, durability 5 -> 4. It is an inference rule that improves estimates rather than an edge anyone pays you to bear, and a formalized stigma-free standing facility would alter rather than merely relocate the censoring.
- [IDEA-023](#idea-023) funding-leg-as-first-order-choice: durability 5 -> 4, on the idea's own counterexample — TWD's EUR-funded vol was 36% HIGHER, so it is a strong prior, not a law.
- [IDEA-044](#idea-044) sentiment-extreme-needs-driver-check: economic rationale 3 -> 2. Nothing names a constrained counterparty or compensated risk, and the underlying contrarian signal is weak enough standalone that the whole claim rests on the filter.
- [IDEA-045](#idea-045) premium-scales-with-priced-dispersion: durability 3 -> 1 (the new low anchor) and economic rationale 3 -> 2. The extractor's own note conceded it is partly circular and indistinguishable from correct compensation for a real risk; that plus ex-post thresholds and undetectable regime end is the rubric's durability 1.
- [IDEA-046](#idea-046) calendar-clustered-trigger-resolution: economic rationale 3 -> 1 (the new low anchor), durability 3 -> 2.
- Testability corrections applied pool-wide from live checks against get_data: WRESBAL, DFII10, SOFR, T5YIE, DGS1, GDPC1, ^N225, ZN, DBMF, USDBRL=X, TIP, DBC, UUP, EFA and EEM all raise ValueError even where the data physically sits in the Parquet lake — a registry gap, not a data gap, and I scored it as a 1-line fix rather than a hard blocker. Confirmed working: BAMLH0A0HYM2, BAMLC0A0CM, TLT, IEF, SHY, GLD, USO, SPY, QQQ, XLB, XLI, DGS2/5/10/30, T10YIE, VIXCLS, IORB, DFF, GDP, CPIAUCSL, all seven G10 FX crosses. Confirmed absent with no substitute: any options pricing or P&L module in alpha_research/backtests (only a VIX notebook), any CFTC connector, any JGB curve, any repo/OIS instrument series.
