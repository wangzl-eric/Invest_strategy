# The AFML pipeline package (`alpha_research/backtests/afml/`)

<!-- 2026-12-07: written by researcher afml-etf-meta, goal G48 (RF-TEAM build, non-trial; DX67). -->

G48 (DX67: "the foundation does not depend on the market") turned the meta-labeling pipeline of G49 (`knowledge/studies/2026-12-04_afml_walkthrough/walk.py`) and G46's harness (`alpha_research/research/themes/afml-etf-meta/triage_g46.py`) into one shared, tested package. Single stocks (DX65), intraday bars and later markets use the same code. The arithmetic is unchanged: G48 re-ran G46's seeded worlds on the package and got G46's rows bit for bit (`alpha_research/research/themes/afml-etf-meta/build_g48.md`).

## Pieces

| Module | Function | What it does | AFML | Intuition |
|---|---|---|---|---|
| `bars` | `ewma_vol` | Past-only EWMA standard deviation of log returns (span 100, 60 observations first) | 3.1 | Span 100 halves a weight every 35 bars |
| `bars` | `cusum_events` | Symmetric CUSUM filter; threshold `mult` x the volatility of the bar before | 2.5.2.1 | At 1% daily volatility and `mult` 3, an event fires once the running sum passes +3% or -3% |
| `bars` | `dollar_bars` | Positions where a dollar-value bar closes; fixed threshold or `mult` x the trailing mean (any input frequency) | 2.3.1 | Defaults: a bar holds ten average days of trading |
| `labels` | `SideBarrierLabeler` | Extends `strategies/labeling.py`'s `TripleBarrierLabeler`: external volatility, barrier unit (`daily` or `horizon` = sigma x sqrt(H)), side | 3.1-3.6 | At sigma 1% and H 21, a `horizon` barrier sits 4.6% away |
| `labels` | `side_labels` | t1, held, barrier, ret, meta-label and censored flag per event, long or short; shorts swap the two multipliers | 3.6 | A short with profit take 2 and stop 1 needs a 2% fall to win |
| `weights` | `concurrency`, `average_uniqueness` | Labels covering each bar; mean of 1 / concurrency over a label's bars, per ETF | 4.2-4.4 | A label that shares every bar with one other counts as half an observation |
| `weights` | `sequential_bootstrap`, `bootstrap_probabilities`, `indicator_matrix` | Draws that favour labels overlapping little with those already drawn | 4.5 | AFML's example: 5/14, 3/14, 6/14 after the middle label, against 1/3 each |
| `cv` | `purged_date_folds` | `stats/cross_validation.py`'s `purged_kfold_split` on whole dates of a pooled panel, embargo in sessions | 7.4 | Folds split sessions, never one date's labels |
| `cv` | `year_start`, `first_oos_year`, `yearly_walk_forward` | Yearly refits on an expanding window; training labels end before the year start less the embargo; uniqueness weights | 12 | G49: 2,000 ended labels per primary before the first test year |
| `model` | `MetaModel` | Logistic regression (C 1) or HGB at G49's fixed settings | 3.6 | Neither is random; HGB moves across scikit-learn versions |
| `fracdiff` | `ffd_weights`, `ffd` | Fixed-width-window fractional differencing | 5.5 | At d 0.4, 55 weights above 1e-3: each value looks back 54 bars |
| `sizing` | `bet_size` | 2 N(z) - 1 from the predicted probability, floored at 0 | 10.3 | p 0.55 gives 0.08; p 0.70 gives 0.34 |
| `sizing` | `past_quantile_keep`, `quantile_keep` | Take a trade at or above the 30% quantile of earlier probabilities of its ETF x side (past only); the whole-window cut is a read, not a rule | -- | About 70% of trades pass |
| `nulls` | `SideRotation`, `shuffle_within` | Side-matched nulls: keep flags rotated in time within each ETF x side, keep counts asserted | -- | 35 keeps of 50 stay 35 in every draw |
| `power` | `centred_power`, `wilson`, `above_nominal`, `probit_min_effect` | Centred bar (mean + z* x sd of strength-0 Z), power with Wilson intervals, binomial check, probit for the smallest effect | -- | 3 passes in 40: Wilson 0.026 to 0.199 |

## Use

One daily series (`tr`: total-return prices of one ETF; `side`: +1 or -1 per event from a primary rule):

```python
import numpy as np
from alpha_research.backtests import afml

r = np.log(tr).diff()
sigma = afml.ewma_vol(r)                                   # data <= t at each t
pos, direction, size = afml.cusum_events(r.to_numpy(), sigma.to_numpy())
lab = afml.side_labels(tr, sigma, tr.index[pos], side, horizon=21)
lab = lab[~lab["censored"]]                                # no label yet near the end
```

A pooled panel: one row per labelled trade, with `col` (the ETF), `p0` (event close), `pe` (entry), `p1` (label end) as positions on a shared calendar `cal`, `meta` and the features. Then:

```python
y0, _ = afml.first_oos_year(events, cal, 2000, horizon={"trend": 21, "reversion": 5})
probs = afml.yearly_walk_forward(lab, cal, features, y0)   # {"logistic": p, "hgb": p, "n_train_first": n}
oos = (lab["p0"] >= afml.year_start(cal, y0)).to_numpy()   # trades before y0 have no probability
t = lab[oos]
group = t["col"].to_numpy() * 2 + (t["side"].to_numpy() > 0)
keep = afml.past_quantile_keep(probs["hgb"][oos], group, t["side"].to_numpy(), t["p0"].to_numpy())
null = afml.SideRotation(group, t["p0"].to_numpy())        # null.draw(keep, u) keeps every group's count
```

Other bars: `ewma_vol`, `cusum_events` and `dollar_bars` take any bar series (intraday, one stock's trades); `side_labels` needs a close series with a sorted `DatetimeIndex`, and the vertical barrier counts bars of that series.

## Conventions

- **Past only.** Volatility at t uses returns up to t; the CUSUM threshold at t uses the volatility of t - 1; the past-only cutoff uses trades at strictly earlier times. `quantile_keep` sees the whole window and is for reads only.
- **Spans.** A label spans the bars (start, end]: it earns the returns of bars start + 1 to end. Concurrency and uniqueness count labels of the same ETF only.
- **Defaults are G49's and G46's settings** (span 100, CUSUM 3, embargo 21, HGB parameters, keep share 0.7, warm-up 20). A study that changes one says so in its plan.

## Checks

- `tests/unit/test_afml_pipeline.py`: hand-checked small series for every piece, a first-touch case for each barrier on both sides (asymmetric multipliers, both units), AFML's sequential-bootstrap example, the past-only cutoff against brute force, Wilson at 3/40. The HGB known answer runs on scikit-learn 1.9.1 only.
- G48's re-run (`rerun_g48.py`): six of G46's 220 seeded tasks, row for row against the stored rows, the null draws and the committed worlds CSV; G46's reads rebuilt on the package; pieces the tasks do not reach compared directly with the study code.

## Limits

- The sequential bootstrap is O(draws x label bars): fine for a few thousand labels, slow for G46's 50,000.
- The feature state (`walk.series_state`), the world generator and the triage's scoring stay in the study files: they are G49- and G46-specific.
- No book or backtest code: positions and P&L go through the review engine (`alpha_research/review/`) as before.
