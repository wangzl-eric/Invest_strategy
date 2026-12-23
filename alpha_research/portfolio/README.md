# Portfolio

`portfolio/` contains allocation logic that sits between alpha generation and order execution.

Use this directory for:

- signal blending
- optimization and risk models
- rebalancing logic
- portfolio-level analytics

Key modules: `allocator.py` (WP-5.1: sleeves → ERC on a Ledoit-Wolf covariance with a
risk-contribution cap → netting → vol target and gross cap → conditioner → drawdown tiers; limits
from `factory_config.yaml`; a newly listed ETF is left out until it has 126 returns, see section 8 of
`docs/guides/portfolio_construction.md`), `construct.py` / `combine.py` (composite runner, WP-2.3) and
`sizing.py` (integer shares and the no-trade band, WP-3.1). `basket.py` (G278) puts saved strategies together in sample for the
home page's 策略篮子: common years, four weightings, correlations with intervals, and whether one more strategy is worth
adding to the pool (`docs/guides/strategy_pool_workflow.md`, section 3). It reads no file and decides nothing.

It is a shared library, not an app. Keep transport concerns in `backend/` and raw signal research in `backtests/`.
