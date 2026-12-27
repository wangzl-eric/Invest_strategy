"""The steps from the June 2026 review's number to the number of today's rerun, with the repo's own engine.

    PYTHONPATH=. python knowledge/studies/2026-12-27_rerun_all/june_steps.py            # compare with june_steps.json
    PYTHONPATH=. python knowledge/studies/2026-12-27_rerun_all/june_steps.py --write    # write june_steps.json again

One change at a time, in the order in which the page tells them: today's prices, the longer price history, cash, fills at
the next open, whole shares with a band, a minimum holding rule that has been withdrawn since (DX144, DX163). The longer
history is also read in two parts, before and from the first day of the record, because the page says what the added years
did. Needs the saved review 611aceeb and the lake, so it runs on the research machine only; it writes one file, june_steps.json, and only
with --write. causes.yaml holds the rounded numbers and a unit test keeps the two files equal.
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

import pandas as pd

REVIEW = "611aceeb"
OUT = Path(__file__).with_name("june_steps.json")
COST_BPS = 8


def sharpe(returns: pd.Series) -> float:
    """Yearly Sharpe ratio of daily returns, no cash rate taken off (none was saved with the review)."""
    return float(returns.mean() / returns.std() * 252**0.5)


def compute() -> dict:
    from alpha_research.factory.config import load_factory_config
    from alpha_research.research_pack import rerun_all as R
    from alpha_research.review import pipeline as P
    from alpha_research.review.engine import run_weights_backtest as run
    from alpha_research.review.replay import run_replays

    roots, config = R.Roots.default(), load_factory_config()
    case = R._select(R.list_cases(roots)[0], [REVIEW])[0]
    test = R.ReviewTest(case, roots)
    manifest, (start, end) = test.manifest, test._window()
    saved = test._saved_inputs()[0]
    record = R._indexed(pd.read_parquet(case.folder / "daily_returns.parquet")).iloc[
        :, 0
    ]

    data = P.load_review_data(
        manifest,
        config,
        start=start,
        end=end,
        price_loader=P.default_price_loader,
        macro_loader=P.default_macro_loader,
    )
    prices, cash = data["prices"], data["rf_daily"]
    first = saved.index[0]
    short = P.review_weights(
        manifest,
        prices.loc[first:],
        {k: v.loc[first:] for k, v in data["macro"].items()},
    )
    target, universe, _ = P.review_weights(manifest, prices, data["macro"])
    opens = prices.attrs["open"].reindex(columns=universe.columns)
    money = dict(cash_rate=cash, financing_spread=config.financing_spread())
    old = dict(cost_bps=COST_BPS, shift_bars=2)

    steps = [("the record", sharpe(record), len(record))]

    def step(name, result):
        steps.append(
            (name, float(result.metrics["sharpe_ratio"]), len(result.daily_returns))
        )

    def whole_shares(book, **more):
        return run_replays(
            target,
            universe,
            book,
            config=config,
            cost_id="proportional",
            bps=COST_BPS,
            shift_bars=1,
            open_prices=opens,
            rf_daily=cash,
            **more,
        )[0]

    step("today's prices, from the first saved day", run(short[0], short[1], **old))
    longer = run(target, universe, **old)
    step("the full price history", longer)
    step("excess over cash", run(target, universe, **old, **money))
    book = run(
        target, universe, cost_bps=COST_BPS, shift_bars=1, open_prices=opens, **money
    )
    step("fills at the next open", book)
    step("whole shares with a band", whole_shares(book))
    hold = P.review_registry(manifest, config).hold_map(universe.columns)
    held = run(
        target,
        universe,
        cost_bps=COST_BPS,
        shift_bars=1,
        open_prices=opens,
        hold_days=hold,
        **money,
    )
    step(
        "the minimum holding rule, withdrawn since", whole_shares(held, hold_days=hold)
    )

    begin = record.index[0]
    before, after = (
        longer.daily_returns[:f"{begin.year - 1}-12-31"],
        longer.daily_returns[begin:],
    )
    return {
        "review": REVIEW,
        "steps": [
            {"step": n, "net_sharpe": round(s, 4), "days": d} for n, s, d in steps
        ],
        "longer_history": {
            "from": str(longer.daily_returns.index[0].date()),
            "before": {
                "to": str(before.index[-1].date()),
                "net_sharpe": round(sharpe(before), 4),
                "days": len(before),
            },
            "since": {
                "from": str(begin.date()),
                "net_sharpe": round(sharpe(after), 4),
                "days": len(after),
            },
        },
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write", action="store_true", help="write june_steps.json")
    args = ap.parse_args(argv)
    warnings.filterwarnings("ignore")
    new = compute()
    print(json.dumps(new, indent=1))
    if args.write:
        OUT.write_text(json.dumps(new, indent=1) + "\n", encoding="utf-8")
        return 0
    same = OUT.exists() and json.loads(OUT.read_text(encoding="utf-8")) == new
    print("same as june_steps.json" if same else "NOT the same as june_steps.json")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
