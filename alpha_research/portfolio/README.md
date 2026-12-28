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

Bad times (G309): `bad_times.py` holds the rules for the stretches (recessions, volatility storms, stock market falls
of 10%, months in which shares, Treasuries and the dollar fell together) and the total over one; it is pure, and a
stretch a book does not cover in full is missing, never cut. `held.py` reads the holdings of a saved book from what its
run saved and splits a stretch by holding. It hands holdings out only when they give the saved daily series back to
1e-9, and it runs no recorded test again.

Every day ends at the close (DX218): `at_close.py` marks a screen's trades there for the pages, and `held.held` hands
out the same book (`held.at_open` is the open-to-open rebuild that proves it). Two things a caller must keep. A row of
weights is what was held over that day, or the position at that day's close (`Held.over_the_day` says which): ask
`Held.around` what was held before a stretch. A holding with no return that day is booked at 0 and still proves: name it
(`Held.without_a_price`). The bars a book is marked with must give the run's own saved open-to-open returns back,
on every day the run has one, and hold every open and close inside that day's low and high
(`at_close.check_bars`), and a book a study booked again must be handed the study's days (`corrected=`), or
`corrected.NeedsCorrectedDays` is raised.

It is a shared library, not an app. Keep transport concerns in `backend/` and raw signal research in `backtests/`.
