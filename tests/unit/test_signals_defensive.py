"""fp_beta / betting_against_beta (IDEA-008): the estimator recovers a known beta."""

import numpy as np
import pandas as pd
import pytest

from alpha_research.signals.library.defensive import fp_beta


@pytest.mark.unit
def test_fp_beta_recovers_known_betas():
    rng = np.random.default_rng(3)
    n = 900
    idx = pd.bdate_range("2015-01-02", periods=n)
    m = rng.normal(0.0003, 0.01, n)
    rets = pd.DataFrame(
        {
            "MKT": m,
            "HI": 1.5 * m + rng.normal(0, 0.002, n),
            "LO": 0.5 * m + rng.normal(0, 0.002, n),
        },
        index=idx,
    )
    tr = 100 * np.exp(rets.cumsum())
    beta = fp_beta(tr, "MKT", corr_window=750, corr_min=750, shrink=1.0).iloc[-1]
    assert beta["MKT"] == pytest.approx(1.0)
    assert beta["HI"] == pytest.approx(1.5, abs=0.05)
    assert beta["LO"] == pytest.approx(0.5, abs=0.05)
    shrunk = fp_beta(tr, "MKT", corr_window=750, corr_min=750).iloc[-1]
    assert shrunk["HI"] == pytest.approx(0.6 * beta["HI"] + 0.4)
    assert fp_beta(tr, "MKT").iloc[:749].isna().all().all()  # corr needs 750 + 3 rows
