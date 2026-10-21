# Curve carry vs commodity-ETF returns

> **EMBARGO — no data after 2025-03-25.** Futures and ETFs are both truncated at load time,
> on the session date *and* the availability date (`curve_carry.CUTOFF`), and every frame is
> asserted in the notebook. The formal review holds out the last 18 months for a single final
> run; this study must not look at that window. Rebalance dates run 2010-06-30 → 2025-01-31,
> the last outcome month is February 2025, and the partial March 2025 is dropped.

## Study Information

- **Date**: 2026-10-16
- **Topic**: Does CME futures curve carry predict the next-month return, or the roll drag, of
  the matching commodity ETF?
- **Hypothesis**: An informal pre-test of Track B's core hypothesis (commodity-ETF carry).
  Backwardated curves (positive carry) precede better ETF returns; contango precedes roll drag.
- **Status**: Complete (exploratory, no rigor gates)
- **Notebook**: [`notebooks/01_curve_carry_vs_etf.ipynb`](notebooks/01_curve_carry_vs_etf.ipynb) (executed, Plotly)
- **Verdict**: see the end of [`FINDINGS_LOG.md`](FINDINGS_LOG.md). Short version: carry
  explains roll drag almost mechanically, but it does **not** predict ETF excess returns.
  No Track B idea card as posed.

## Motivation

The owner's compliance setup trades commodities only through ETFs, long/flat, with CME futures
as signal inputs. The signed-off Databento daily chain gives the curve shape the ETFs roll
through. Before Track B gets a formal manifest, it is worth a day to check whether the curve
says anything about the ETF beyond the cost of rolling. This runs beside the main line (Phase 0
PR stack → WP-1.3) and depends on neither.

## Question

For each pair below, at a monthly horizon:

1. Does the annualised front carry $C_t$ (or its one-month change) predict the ETF's next-month
   excess return?
2. Splitting the ETF's return into spot change and roll, does $C_t$ explain the roll part?
3. Does a naive long/flat rule ($C_t > 0$) do anything beyond holding less of a falling asset?

| ETF | Root | Inception | Holds |
|---|---|---|---|
| USO | CL | 2006-04 | front month; spread across several months from Apr-2020 |
| USL | CL | 2007-12 | 12 consecutive months, equal weight |
| UNG | NG | 2007-04 | front month, rolled ~2 weeks before expiry |
| CPER | HG | 2011-11 | SummerHaven copper index (curve-shape contract picks) |
| CORN | ZC | 2010-06 | 35% 2nd / 30% 3rd / 35% Dec after the 3rd |
| SOYB | ZS | 2011-09 | 35% 2nd / 30% 3rd / 35% Nov after the 3rd |
| WEAT | ZW | 2011-09 | 35% 2nd / 30% 3rd / 35% Dec after the 3rd |
| GLD | GC | 2004-11 | physical bullion, no roll (**low-carry control**) |

ZS → SOYB and ZW → WEAT were included because both roots are already in the lake.

## Data

- **Futures**: `alpha_research.quant_data.lake.get_futures_chain(roots, "2010-06-01", "2025-03-25", pit=True)`,
  the signed-off Databento daily chain (`databento/futures_chain/cme/1d`, WARN sign-off
  2026-10-02). CL/NG carry 6 ranks; HG/GC/ZC/ZS/ZW carry 4.
  - Settles are keyed to the date they became known (PIT). Open interest publishes a day later,
    so it is read with `pit_anchor="open_interest"` and joined as of its own availability date.
    On session $t$ the contract picker sees the OI of session $t-1$.
  - **FUT-KI-4**: front and next are picked by OI (nearest contract with ≥ 10% of the root's
    max lagged OI), not by rank.
  - **FUT-KI-3**: contracts within `MIN_DTE` calendar days of expiry are off the curve: CL/NG 7,
    ZC/ZS/ZW 20, HG/GC 35. The longer buffers also keep delivery-period months out.
  - **VA-003**: on the six vendor-degraded dates there are no settles. Month-end 2020-06-30 is
    one of them; the outcome falls back to the previous session.
  - **VA-001**: the CLK0 −37.63 settle sits on its correct session and is already off the
    curve. Non-positive settles are never logged.
- **ETFs**: yfinance adjusted closes, `end` = cutoff + 1 day, then truncated ≤ 2025-03-25 and
  cached in `data/etf_adjclose_yf.csv`. There is no verified ETF ingest yet. Two one-day print
  errors in CPER (2014-12-04, 2015-02-02: a ±40% move reversed the next day) are nulled.
- **Collateral**: FRED `DTB3` (3-month T-bill), cached in `data/fred_DTB3.csv`, truncated at the
  cutoff.
- **Period used**: signals 2010-06-30 → 2025-01-31 (176 months; 159–161 for CPER/SOYB/WEAT),
  outcomes through 2025-02-28.
- **PIT**: the signal at rebalance date $M$ uses the last session whose settles were all known
  strictly before $M$. The ETF trades at $M$'s close.

## Methodology

1. **Curve features per session**: picked $F_1$/$F_2$, the carry variants, and 30- and 60-day
   constant-maturity log prices (`curve_carry.session_features`).
2. **Carry**: $C_t = (\ln F_1 - \ln F_2)\cdot 365/(T_2 - T_1)$, positive = backwardation.
   Variants: max-OI picks, naive rank 0/1, the curve regression slope, and a seasonally adjusted
   version (minus the mean of the same calendar month in prior years). Plus the one-month change
   $\Delta C_t$.
3. **Decomposition** (an identity, which defines $R$):
   $$r^{ETF}_{t+1} = \Delta\ln F^{CM30}_{t+1} + r^f_{t+1} + R_{t+1}$$
   The terms are spot proxy, collateral and roll (incl. fees and tracking). GLD has no
   collateral term.
4. **Tests**: Pearson IC, Spearman rank IC, and OLS with Newey–West HAC t (lag
   $\lfloor 4(n/100)^{2/9}\rfloor = 4$). Regressions use $C_t/12$, so slopes read as pass-through
   ratios. Also: Stambaugh bias, sub-period rank-IC signs (2010–14, 2015–19, 2020–25Q1), a
   2020 H1 influence check, picker robustness ($\alpha = 0.25$, `MIN_DTE + 10`), a pooled panel
   with month-clustered SE (with and without ETF fixed effects), and a long-only cross-section
   (top-2 of six).
5. **Illustration**: long if $C_t > 0$ else T-bills, gross, against buy-and-hold and an
   exposure-matched benchmark.

Every signal and parameter tried is in [`trials_log.md`](trials_log.md). The primary spec was
fixed there before any signal-conditional statistic was computed.

## Observations

1. **Carry explains the roll component.** HAC t is 4.7–18.6 for all seven futures ETFs. Rank IC
   is positive in every sub-period. Pooled ETF-FE pass-through is 1.07 (95% CI 0.84–1.31). GLD
   shows t = −0.5, so the control behaves.
2. **Carry does not predict ETF excess returns.** Every one of the eight ETFs has |t| < 1.6,
   with IC between −0.12 and +0.07. Pooled ETF-FE slope is −0.18 (95% CI −0.73 to 0.38), which
   rejects full pass-through. The predictable roll is offset by spot drift: the curve behaves
   like a forecast of the spot path, close to the expectations hypothesis.
3. **No variant rescues it.** 6 of 48 return tests reach |t| > 2, against ≈ 2.4 expected by
   chance. The USO/USL $\Delta C$ hits are an April–May 2020 artefact. The UNG hits have the
   wrong sign: more backwardation is followed by a worse next month.
4. **The cross-section is flat.** Monthly rank IC is 0.014 (t = 0.36). Top-2 minus equal weight
   is −1.0% p.a. (t = −0.24).
5. **The timing rule "beats" buy-and-hold by sitting in T-bills** through a commodity bear
   market. Against exposure-matched benchmarks the gap is mixed in sign and not significant.
6. **The level effect is large**, and it is a holding cost, not a signal. Average roll is
   UNG −2.2%/mo, WEAT −1.0%/mo, USO −0.8%/mo, close to average $C/12$.

**Surprise**: UNG's relationship is *negative* and fairly robust (`carry_slope` t = −3.6,
$\Delta C$ t = −2.8, unchanged ex-2020). NG backwardation tends to follow price spikes, which
then mean-revert. That is the opposite of a carry premium.

## Visualizations (in the notebook)

- Annualised front carry by root, weekly (CL clipped; Apr-2020 reaches −515% p.a.)
- FUT-KI-4 illustration: naive rank carry vs the OI picker, GC and HG
- Cumulative spot / roll / collateral decomposition per ETF
- Next-month roll vs $C/12$ scatter, with OLS fit and 45° line
- HAC-t heatmaps (every signal × ETF, for `xr` and `roll`)
- Sub-period rank-IC heatmaps
- Timing rule vs buy-and-hold (log growth of 100)
- Cross-sectional top-2 vs equal weight

## Caveats

- **Survivorship and selection**: these are surviving, liquid funds chosen today; closed or
  merged commodity ETFs are absent.
- **ETF holdings ≠ $F_1$/$F_2$**: USO changed its contract mix in Apr-2020, the Teucrium funds
  hold deferred months, and CPER follows an index that picks contracts on curve shape. $R$
  absorbs fees, tracking and that mismatch, so pass-through ≠ 1 is expected.
- **The spot proxy is an interpolation.** It is often an extrapolation for grains, where the
  nearest eligible contract can sit beyond 30 days. The spot/roll split depends on it (the
  60-day version gives the same picture).
- **Thin curves**: only 4 ranks for HG/GC/grains. HG's $F_2$ is an adjacent serial month 78% of
  the time. No 12-month seasonal-neutral carry is possible for NG or grains; `carry_sa` is a
  partial substitute.
- **Statistics**: persistent regressors (AR(1) up to 0.98 for GC), 159–176 months per ETF, and
  ≈ 84 return-target evaluations. Per-ETF SE(IC) ≈ 0.077, so small per-ETF effects cannot be
  ruled out; the pooled CI is the strongest statement.
- **2020 H1** dominates the CL results; see the influence check.
- **Data**: yfinance prices are unverified. Month-end 2020-06-30 is a vendor-degraded futures
  date.
- **Scope**: gross only, flat = T-bills, no costs, no taxes. Sample is 2010-06 → 2025-02 only.

## Files

```
2026-10-16_curve_carry_commodity_etf/
├── README.md            # this file
├── FINDINGS_LOG.md      # dated entry + verdict
├── trials_log.md        # every signal / parameter tried (feeds n_trials)
├── curve_carry.py       # loaders (embargo-truncated), curve picker, panel, stats helpers
├── notebooks/
│   └── 01_curve_carry_vs_etf.ipynb   # executed, Plotly
└── data/
    ├── etf_adjclose_yf.csv   # yfinance adjusted closes ≤ 2025-03-25
    └── fred_DTB3.csv         # 3-month T-bill ≤ 2025-03-25
```

Re-run: `conda activate ibkr-analytics && cd notebooks && jupyter nbconvert --to notebook --execute --inplace 01_curve_carry_vs_etf.ipynb`
(about 90 s; reads the lake and the cached CSVs, no network needed once `data/` exists).
`knowledge.shared.viz_helpers` is matplotlib-based, so the notebook uses Plotly directly with
the repo's validated chart palette.

## Next Steps

- [ ] Do **not** open a Track B idea card for time-series carry timing (see verdict).
- [ ] Optional spin-off for Track A / cost modelling: use $C_t/12$ (pass-through 0.8–1.6 by
  ETF) as an expected roll-drag input when a commodity-ETF position is held, e.g. for vehicle
  choice (USO vs USL) or for haircutting trend signals in steep contango.
- [ ] If carry is revisited, it has to be cross-sectional on a broad futures universe (20+
  roots), with the ETF only as the execution leg. Six single-commodity ETFs give too little
  power.
- [ ] Log this study in the strategy tracker (`alpha_research/research/STRATEGY_TRACKER.md`).
  It was left untouched here because this session was not allowed to modify `alpha_research/`.

## References

- Koijen, Moskowitz, Pedersen & Vrugt (2018), "Carry", *JFE* — carry as a predictor across
  asset classes (commodities mostly cross-sectional).
- Erb & Harvey (2006), "The Strategic and Tactical Value of Commodity Futures", *FAJ* — the
  roll-return decomposition.
- Gorton & Rouwenhorst (2006), "Facts and Fantasies about Commodity Futures", *FAJ*.
- Stambaugh (1999), "Predictive Regressions", *JFE* — persistent-regressor bias.
- Data: `docs/data/DATA_TRACKER.md` (FUT-KI-3, FUT-KI-4, VA-001, VA-003),
  `alpha_research/quant_data/lake.py`.

## Notes

- The time-series result looks like the expectations hypothesis. Commodity curves forecast
  the spot path well enough that steeper contango does not mean worse next-month ETF returns.
  It does mean a known, persistent cost.
- The "carry premium" in the literature is mostly a cross-sectional ranking across a broad
  futures universe. A long/flat ETF book with six instruments cannot reproduce it.
