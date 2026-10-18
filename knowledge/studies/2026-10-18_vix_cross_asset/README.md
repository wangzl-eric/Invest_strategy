# VIX and cross-asset volatility (2026-10-18)

Exploratory study (knowledge space, no rigor gates), requested by the owner: how VIX behaves, and how
Treasuries, gold and equities behave around it. The study was extended on 2026-10-19 with the FIRV
ch.2 mean-reversion test: is log VIX a single OU process?

> **Data stop at 2025-03-25.** Owner rule for exploratory work: the last 18 months stay untouched for
> any strategy's final run. `export_report.py` enforces it on everything the report shows.

- **Report**: a private claude.ai Dashboard artifact (https://claude.ai/artifact/GGRDXVAFBLHJcBpvArtXRC).
  It is built with the study-dashboard template, `knowledge/shared/study_dashboard/TEMPLATE.md`, and
  this study is that template's worked example.
- **Findings**: `FINDINGS_LOG.md`

## Pipeline

```bash
PYTHONPATH=. python knowledge/studies/2026-10-18_vix_cross_asset/vix_study.py     # pulls data → data/inputs.parquet, data/results.json
PYTHONPATH=. python knowledge/studies/2026-10-18_vix_cross_asset/vix_drift.py     # OU / kernel drift / horizon tests → data/drift.json
PYTHONPATH=. python knowledge/studies/2026-10-18_vix_cross_asset/export_report.py # → data/report/*.csv + report_manifest.json
```

`vix_study.py` pulls the vol indices from yfinance on every run, so a rerun can move the numbers
slightly. `vix_drift.py` and `export_report.py` only read the saved files.

Report page: `report/index.html` (the dashboard's `files/index.html`). Its formula drop-downs come
from `report/formulas.html`; render them with the shared renderer (this page's root is `.vx`):

```bash
cd knowledge/shared/study_dashboard && npm install
node render_formulas.js ../../studies/2026-10-18_vix_cross_asset/report/formulas.html ../../studies/2026-10-18_vix_cross_asset/report/index.html math.js .vx
```

`math.js` is generated and not committed. Publish it as the dashboard's `files/math.js`.

## Data

| Input | Source | Status |
|---|---|---|
| SPY, TLT, IEF, GLD total returns | lake `yfinance/bars/etf_us/1d` | verified, signed off 2026-10-18 |
| DGS10, T10YIE | lake `fred/macro/global/native` | verified, signed off 2026-10-18 |
| ^VIX, ^VIX3M, ^MOVE, ^GVZ | yfinance index closes | unverified, signal-only |

No CME data is used yet. ES options (Databento, in the lake) are the candidate for a verified
implied-vol series.

## Definitions

- Half-life of a VIX shock: from the AR(1) fit $\ln V_t = a + b \ln V_{t-1} + \varepsilon_t$,
  $h = \ln 0.5 / \ln b = \ln 2/\kappa$ trading days. The OU mapping follows FIRV ch.2:
  $\kappa = -\ln b$, $\mu = a/(1-b)$, $\sigma = \sigma_\varepsilon\sqrt{2\kappa/(1-b^2)}$.
- Implied half-life at horizon $h$: $h\ln 2 / (-\ln b_h)$ from regressing $x_{t+h}$ on $x_t$.
  Under OU it is the same at every $h$.
- Variance risk premium (VRP): $\mathrm{VIX}_t - \sigma^{\text{real}}_{t+1:t+21}$, where the realised
  vol is SPY's daily return standard deviation over the next 21 sessions, $\times\sqrt{252}\times 100$.
- VIX shock day: daily $\Delta\mathrm{VIX}$ in the top 5%. The sample starts on 2004-11-19 (GLD's
  first day), because each day needs SPY, TLT and GLD.
- Eras: 2003–2020 and 2021 – 2025-03-25. The split was chosen by eye.

Every formula is written out in the report's "Formulas and assumptions" drop-downs.
