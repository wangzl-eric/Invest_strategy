# 2026-12-07: created by researcher afml-etf-meta, goal G48 (RF-TEAM build, non-trial; DX67).
"""The AFML meta-labeling pipeline as one shared, tested package (G48).

Pieces, in pipeline order, each with its AFML section:

==================  ==========================================================================  ==========
module              pieces                                                                      AFML
==================  ==========================================================================  ==========
``bars``            ``ewma_vol`` (past-only), ``cusum_events`` (threshold in units of past        2.3.1,
                    volatility), ``dollar_bars`` (any input frequency)                            2.5.2.1, 3.1
``labels``          ``SideBarrierLabeler`` (extends ``strategies/labeling.py``), ``side_labels``  3.1-3.6
``weights``         ``concurrency``, ``average_uniqueness``, ``sequential_bootstrap``            4.2-4.5
``cv``              ``purged_date_folds`` (``purged_kfold_split`` on whole dates), ``year_start``,  7.4, 12
                    ``first_oos_year``, ``yearly_walk_forward``
``model``           ``MetaModel`` (logistic, HGB at G49's fixed settings)                         3.6
``fracdiff``        ``ffd_weights``, ``ffd`` (fixed-width window)                                 5.5
``sizing``          ``bet_size``, ``quantile_keep``, ``past_quantile_keep``                       10.3
``nulls``           ``SideRotation`` (side-matched null, G46 rule 2), ``shuffle_within``          --
``power``           ``wilson``, ``above_nominal``, ``centred_power``, ``probit_min_effect``       --
==================  ==========================================================================  ==========

Usage on one daily series (``tr`` total-return prices of one ETF, ``side`` +1/-1 per event from a primary)::

    import numpy as np
    from alpha_research.backtests import afml

    r = np.log(tr).diff()
    sigma = afml.ewma_vol(r)
    pos, direction, size = afml.cusum_events(r.to_numpy(), sigma.to_numpy())
    lab = afml.side_labels(tr, sigma, tr.index[pos], side, horizon=21)
    lab = lab[~lab["censored"]]

Pooled over ETFs, the label table carries ``col``, ``p0``, ``pe``, ``p1``, ``meta`` and the features; then
``afml.first_oos_year`` and ``afml.yearly_walk_forward`` give out-of-sample probabilities, ``afml.past_quantile_keep``
or ``afml.bet_size`` turn them into trades, and ``afml.SideRotation`` is the null that keeps every ETF x side's keep
count. Guide: ``docs/guides/afml_pipeline.md``. The arithmetic is G49's and G46's, unchanged; G48's re-run of G46's
seeded worlds reproduces their rows bit for bit (``alpha_research/research/themes/afml-etf-meta/build_g48.md``).
"""

from .bars import cusum_events, dollar_bars, ewma_vol
from .cv import first_oos_year, purged_date_folds, year_start, yearly_walk_forward
from .fracdiff import ffd, ffd_weights
from .labels import SideBarrierLabeler, side_labels
from .model import MODELS, MetaModel
from .nulls import SideRotation, shuffle_within
from .power import above_nominal, centred_power, probit_min_effect, wilson
from .sizing import bet_size, past_quantile_keep, quantile_keep
from .weights import (
    average_uniqueness,
    bootstrap_probabilities,
    concurrency,
    indicator_matrix,
    sequential_bootstrap,
)

__all__ = [
    "MODELS",
    "MetaModel",
    "SideBarrierLabeler",
    "SideRotation",
    "above_nominal",
    "average_uniqueness",
    "bet_size",
    "bootstrap_probabilities",
    "centred_power",
    "concurrency",
    "cusum_events",
    "dollar_bars",
    "ewma_vol",
    "ffd",
    "ffd_weights",
    "first_oos_year",
    "indicator_matrix",
    "past_quantile_keep",
    "probit_min_effect",
    "purged_date_folds",
    "quantile_keep",
    "sequential_bootstrap",
    "shuffle_within",
    "side_labels",
    "wilson",
    "year_start",
    "yearly_walk_forward",
]
