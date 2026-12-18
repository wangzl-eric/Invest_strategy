# G165 plan: triple-barrier meta-labelling on the daily duration insurance (train sandbox)

<!-- 2026-12-19: written by researcher session rf-team-g164-daily-insurance (lead goal G165), committed and pushed before any model run. -->

Owner, 2026-12-17 (voice): "你先做日频吧，然后之后优化可以用那个 Triple Bar 去做优化". Lead assignment G165, 2026-12-19.
DX136 train sandbox: data to 2021-12-31 only, nothing after, no 2022+ run; uncounted; every run in `sandbox_log.jsonl`.
Process: RESEARCHER.md ML section (DX80 stages A/B/C, DX97 two layers, DX87 random-price reference, DX89 tuning only by
nested purged CV). Disclosed before any data: the primary rule (G164 daily A, M-110) and the windows that matter
(1968-74, 2000-09, 2008) were chosen after seeing G157 and G164 on the same 1963-2021 data, so this study can find a
filter that fits them; nothing here is evidence, and every read says so.

## The question

G164: daily A keeps G157's 1968-74 gain (60/40 drawdown −41.1% → −37.0%) but deepens 2000-09 (−33.6% → −37.3%) and
2008 (−18.6% → −22.3%). Does a secondary model, which predicts whether a "hold the 10-year" signal of daily A pays off,
keep the first and remove the second two?

## 0. Fixed before data

**Sleeve and primary (from G164, imported, unchanged).** 10-year FRED sleeve excess return $r_t$ (PIT dated);
$S_t=\tfrac12\operatorname{sign}(R_{t-251:t})+\tfrac12\operatorname{sign}(R_{t-20:t})$; primary A holds when $S_t=+1$.

**Events.** Inside the primary's hold days only: (i) every entry (A goes 0 → 1) and (ii) every symmetric CUSUM event
(`afml.cusum_events`, threshold 2 x the EWMA daily vol of the day before, span 100) on the sleeve's log excess-return
index. Side +1 always (A is long or flat).

**Labels (AFML 3.4-3.6).** `afml.side_labels` on the sleeve's excess-return index, `ewma_vol` span 100, unit
`horizon` (barrier = mult x sigma x sqrt(H)). Base: profit-take = stop-loss = 1, horizon H = 21 sessions. Meta-label
1 when the label return is positive (upper barrier, or the vertical barrier above zero). Censored labels at the end are
dropped. Neighbourhood (§5): mult in {0.5, 1, 2} x H in {10, 21, 63}, nine cells, the base cell fixed as above.

**Features (fixed list; each with its literature reason and expected sign of its effect on P(meta = 1)).** All known at
the event date: built from data on market dates up to the day before the FRED availability date, as the sleeve is.

| Feature | Definition | Why (literature) | Expected sign |
|---|---|---|---|
| `corr_sb` | 63-session correlation of the sleeve with Ken French Mkt-RF | Campbell, Sunderam & Viceira (2017): the stock-bond correlation is negative when bonds hedge (demand shocks) and positive in inflation regimes, when bonds are a risky asset | − |
| `eq_dd` | Mkt-RF index drawdown from its 252-session peak | Baele, Bekaert, Inghelbrecht & Wei (2020): flights to safety, bonds rally when stocks fall hard | − (deeper drawdown, more often pays) |
| `eq_vol` | 21-session realised vol of Mkt-RF, annualised | same; Connolly, Stivers & Sun (2005): high equity uncertainty lowers stock-bond correlation | + |
| `z12`, `z1` | the 12m and 1m votes as strengths: $R_{t-251:t}/(\sigma\sqrt{252})$ and $R_{t-20:t}/(\sigma\sqrt{21})$ (the signs are always +1 on hold days) | Moskowitz, Ooi & Pedersen (2012): time-series momentum strength | + |
| `y10` | DGS10 level | carry cushion: a higher yield absorbs more of a rise before a loss | + |
| `dy63` | 63-session change in DGS10 | a rising yield over a quarter is the start of a bear (G157's bear dating) | − |
| `slope` | DGS10 − DTB3 | term premium / carry (Fama & Bliss 1987; Cochrane & Piazzesi 2005) | + |
| `usdjpy63` | 63-session log change of DEXJPUS (1990+ model only) | the yen as a safe haven (Ranaldo & Söderlind 2010): yen up (DEXJPUS down) in risk-off, when Treasuries rally | − |
| `jgb_d3` | 3-month change in the JGB 10-year (IRLTLT01JPM156N, monthly, 45-day PIT lag; 1990+ model only) | global yield co-movement: a rising JGB yield goes with rising US yields | − |

Gold and oil: no long single-vendor FRED series is in the lake (FRED's LBMA gold and WTI series are not ingested), so they
are left out; adding them would be a data ingest, which needs the owner. USDJPY starts 1971 and the JGB series 1989:
they enter only a second model fitted and read on events from 1990-01 on, compared with the core model on the same
1990+ events. One vendor per series end to end (DX146): FRED for yields, bills and FX; Ken French for stocks.

**Models (B6: two types; a read counts only when both agree).** Logistic regression (standardised features, C = 1)
and HGB at `afml.MetaModel`'s fixed settings. Sample weights = average uniqueness (`afml.average_uniqueness`).
No tuning (DX89: tuning only by nested purged CV, and only if the capacity read shows room; it is not planned here).

**Validation.** Purged k-fold over 1963-2021, 5 folds on whole dates, embargo 21 sessions (`afml.purged_date_folds`).
Each event's out-of-sample probability comes from the fold model that did not train on it. In-sample AUC beside
out-of-sample (owner, 2026-12-07). References next to every AUC (DX82, DX87): the base rate; 50 shuffled-label draws
through the same folds; and the random-price reference: 20 draws where the sleeve's daily returns are reshuffled in
time (the stocks keep their own), and the primary, events, labels and every feature built from the sleeve are rebuilt.
F1 at p = 0.5 beside a predictor that always says 1. Permutation importance out of sample, by feature, against the
shuffled-label band. Power: effective sample size (sum of uniqueness) and the AUC standard error it implies.

**Stop rules (B7).** If the out-of-sample AUC of both models sits inside the shuffled-label 95% band, the model layer
says "no skill"; the strategy layer is still run and read only as a control. No redesign within this study.

## Strategy layer (DX97 layer 2; costs as G164)

Bond-side position $x_t = x^A_t\cdot m_t$, where $m_t$ is set at each event from its out-of-sample probability $p$ and
held until the next event or until A goes flat:
- **filter**: $m = 1$ when $p$ is at or above the past-only 30% quantile of earlier probabilities (`afml.past_quantile_keep`,
  keep share 0.7), else 0;
- **size**: $m = $ `afml.bet_size(p)` ($2N(z)-1$, floored at 0).
Positions are applied with G164's timing (from the first trading day after availability); 60/40 base rebalanced monthly;
2 bp per unit switched, 4 bp at 2x. Read against M-110 (G164 daily A) and plain 60/40 (M-103): Sharpe, Calmar, max
drawdown, return difference t; the 1968-74 (1968-11 to 1974-10) and 2000-09 (2000-03 to 2009-03) drawdowns; 2008;
1963-81 and 1982-2021. Control: the filter's keep flags rotated in time (`afml.SideRotation`), 200 draws, give the
luck band for a filter that keeps as often but at random. The strategy curve uses k-fold predictions, so it is a
description of fit, not a walk-forward; the page says so.

## 5. Neighbourhood

Nine label cells (mult x H) x two models x two strategy rules. Table of out-of-sample AUC and 60/40 Calmar and the two
drawdowns per cell, plateau or spike, with a luck line for the best of the nine cells from the rotation null.

## Deliverable

Chinese owner page in the ML format (DX69/DX79) built with `knowledge.shared.book_chart`: AUC (in and out of sample,
with references), F1, permutation importance, the derivation from model to position with a worked example, the stacked
chart, statistics, event case studies 1968-74, 2000-09, 2008; notation table under every formula; time and kind on
every number. Lineage ids for every curve.
