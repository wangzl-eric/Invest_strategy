"""F4 on the day of the jump: the trend module on the days whose own VIX close jumps (G280, 2026-12-23).

``r0.py`` split the trend module's same-day return by ``vol_spike``, which carries the VIX from its publication date, the
next trading day. That is right for a decision and a day late for "what did the module do on the day of the jump". Same
saved daily series, same window, same rule (VIX at least 1.5x its 21-day low), VIX on its own date. A description, not a
trial; no engine run. The published-date split must reproduce r0.json before the other is written.

    PYTHONPATH=. python knowledge/studies/2026-12-16_eda_modular-book/f4_own_date.py   # writes results/f4_own_date.json
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

HERE = Path(__file__).resolve().parent
TD = 252


def nw_t(x: pd.Series) -> float:
    fit = sm.OLS(x.to_numpy(), np.ones(len(x))).fit(
        cov_type="HAC", cov_kwds={"maxlags": 5}
    )
    return float(fit.tvalues[0])


def split(trend: pd.Series, spike: pd.Series, drawdown: pd.Series) -> dict:
    on, slow = trend[spike == 1], trend[(drawdown == 1) & (spike == 0)]
    return {
        "n_spike": int(len(on)),
        "spike_mean": round(float(on.mean() * TD), 4),
        "spike_t": round(nw_t(on), 2),
        "slow_drawdown_mean": round(float(slow.mean() * TD), 4),
        "slow_t": round(nw_t(slow), 2),
    }


def main() -> None:
    from alpha_research.quant_data.pit import get_publication_lag
    from alpha_research.signals.regimes import regime_frame
    from knowledge.shared.eda.data import load_fred

    daily = HERE.parent / "2026-12-16_eda_signal-decomposition/results/daily.csv.gz"
    trend = pd.read_csv(daily, index_col="date", parse_dates=True)["TREND"]
    reg = regime_frame(
        ["vol_spike", "equity_drawdown"],
        research_clock="2021-12-31",
        start="2005-01-01",
    ).reindex(trend.index)
    v = load_fred(["VIXCLS"], start="2002-01-01")["VIXCLS"].dropna()
    v.index = v.index - pd.Timedelta(days=get_publication_lag("VIXCLS"))
    own = (v / v.rolling(21, min_periods=15).min() > 1.5).astype(float)
    out = {
        "published_date": split(trend, reg["vol_spike"], reg["equity_drawdown"]),
        "own_date": split(trend, own.reindex(trend.index), reg["equity_drawdown"]),
    }
    was = json.loads((HERE / "results" / "r0.json").read_text())["chain"]["F4"]
    if abs(was["spike_mean"] - out["published_date"]["spike_mean"]) > 1e-3:
        raise SystemExit("the recorded F4 is not reproduced")
    (HERE / "results" / "f4_own_date.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
