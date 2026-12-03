"""Price frames carry tables in ``attrs``; a book that concatenates them runs on pandas 2 and 3."""

from __future__ import annotations

import copy
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_research.backtests.strategies.manifest import StrategyManifest
from alpha_research.factory.config import load_factory_config
from alpha_research.pool.registry import PoolRegistry
from alpha_research.review import pipeline as P
from alpha_research.review.frame_attrs import SharedFrame, shared_attrs

pytestmark = pytest.mark.unit

SLEEVES = {"eq": ["E1", "E2"], "bd": ["B1", "B2"], "cm": ["C1"]}
UNIVERSE = ["E1", "E2", "B1", "B2", "C1", "CASH"]


def _loader(tickers, start, end):
    """Synthetic prices shaped like the lake loader's: the opens table on ``attrs``."""
    rng = np.random.default_rng(7)
    idx = pd.bdate_range("2019-01-01", periods=1100)
    px = pd.DataFrame(
        {
            t: 100.0 * np.cumprod(1 + rng.normal(0.0003, 0.008, len(idx)))
            for t in tickers
        },
        index=idx,
    )
    px.attrs = {"open": px.shift(1).bfill(), "verification": ["TEST"]}
    return px


def _macro(series_ids, start, end, index):
    return {sid: pd.Series(1.0, index=index) for sid in series_ids}


def _manifest() -> StrategyManifest:
    """An allocator book with a trend gate, the shape of ``rp_trend_book_v1``."""
    return StrategyManifest.model_validate(
        {
            "strategy_id": "attrs_book_test",
            "name": "Attrs book test",
            "track": "etf_rotation",
            "universe": UNIVERSE,
            "entrypoint": "alpha_research.backtests.runners.allocator_book:build_weights",
            "params": {
                "sleeves": SLEEVES,
                "cash_instruments": ["CASH"],
                "gate": {
                    "signals": [
                        {
                            "signal": "ewmac_multi",
                            "params": {"speeds": [8, 16], "vol_span": 36},
                        },
                        {"signal": "breakout_multi", "params": {"lookbacks": [20, 40]}},
                    ],
                    "cap": 2.0,
                },
            },
            "rebalance": {"frequency": "monthly", "execution_convention": "t+1_open"},
            "benchmark": "E1",
            "n_trials": 5,
            "description": "synthetic attrs test",
        }
    )


def test_derived_frames_share_the_table_and_concat():
    prices = _loader(["A", "B"], None, None)
    prices.attrs = shared_attrs(prices.attrs)
    left, right = prices[["A"]] * 2.0, prices[["B"]] * 2.0
    joined = pd.concat([left, right], axis=1)  # raised on pandas 3 without sharing
    assert list(joined.columns) == ["A", "B"]
    assert prices.loc[prices.index[5] :].attrs["open"] is prices.attrs["open"]
    opens = prices.attrs["open"]
    assert isinstance(opens, SharedFrame) and copy.deepcopy(opens) is opens
    assert type(opens * 1.0) is pd.DataFrame


def test_a_custom_loader_is_wrapped_by_load_review_data():
    data = P.load_review_data(
        _manifest(),
        load_factory_config(),
        start="2019-01-01",
        end="2022-06-30",
        price_loader=_loader,
        macro_loader=_macro,
    )
    assert isinstance(data["prices"].attrs["open"], SharedFrame)
    weights, universe_prices, allocator = P.review_weights(
        _manifest(), data["prices"], data["macro"]
    )
    assert list(weights.columns) == list(universe_prices.columns)
    assert allocator["diagnostics"]["gated"] is True


def test_a_gated_book_goes_through_the_whole_review(tmp_path, test_db):
    result = P.run_review(
        _manifest(),
        output_dir=str(tmp_path),
        price_loader=_loader,
        macro_loader=_macro,
        pool=PoolRegistry(session=test_db),
        tearsheet=False,
    )
    run_dir = Path(result["artifacts"]["run_dir"])
    assert (run_dir / "weights.parquet").exists()
    assert (run_dir / "replay.json").exists()
    assert (run_dir / "03_PROFESSIONAL_REPORT.md").exists()
