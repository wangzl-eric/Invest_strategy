# Tutorials

Numbered, progressive walkthroughs of the platform. Run them in order the first
time; after that they work standalone.

| # | Notebook | Teaches |
|---|---|---|
| 00 | `00_getting_started.ipynb` | Data access — `alpha_research.quant_data.api`, long vs. wide, plotting |
| 04 | `04_signal_research.ipynb` | Signal development (`alpha_research.backtests.strategies.signals`) |
| 07 | `07_pnl_query.ipynb` | Querying PnL history with filters and charts |
| 08 | `08_verdict_example.ipynb` | A worked LLM verdict |

`_legacy/` holds tutorials 01–03, 05 and 06. They were written for the Backtrader engine,
builder and walk-forward modules removed in WP-0.5a and no longer run; kept for reference
until they are rewritten on the review pipeline and native engine
(`docs/guides/strategy_pool_workflow.md`, `docs/guides/native_engine_user_guide.md`).

## Before you start

```bash
conda activate ibkr-analytics
export PYTHONPATH=.
jupyter lab
```

All data pulls return **long** format — `(date, ticker, …)` for prices,
`(date, series_id, value, …)` for FRED. Pivot to wide for anything
cross-sectional. Tutorial 00 covers this.

## Related

- [`../GET_STARTED_QUICK.md`](../GET_STARTED_QUICK.md) — how to run your own study
- [`../QUICK_REFERENCE.md`](../QUICK_REFERENCE.md) — data/plotting cheat sheet
- [`../studies/TEMPLATE.md`](../studies/TEMPLATE.md) — the study template
- `knowledge/shared/` — notebook templates and `viz_helpers` for studies
