# 2026-12-13: created by researcher event-flows (lead goal G119, theme rate-shock).
"""What a gate with no information scores on the two metrics of a recorded condition test.

    PYTHONPATH=. python knowledge/studies/2026-12-13_rate_shock_episodes/metric_null.py --root <checkout with data/>

A method check, not a test of an idea: the gate is a random number generator. It switches the plain book between its
recorded weights and cash, 1,000 times per setting. Both metrics are read as ``alpha_research/signals/condition.py``
reads them: the gated and ungated books at matched volatility, then (a) the mean difference in the worst tenth of the
60/40's months, or (b) the difference in Sharpe. A fair metric would average t = 0 and pass 1.7% of the time (the line
of a family of four looks). Writes ``data/metric_null.json``.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from episodes import DATA, REPO, SEED, benchmark, load_core
from scipy import stats as sps

DRAWS = 1000
LOOKS = 4
SETTINGS = (
    (0.12, 25),
    (0.30, 40),
    (0.50, 60),
)  # share of days out, mean length of a spell in sessions


def random_gate(
    rng: np.random.Generator, days: int, share: float, spell: int
) -> np.ndarray:
    """A two-state chain: out of the market ``share`` of the time, in spells of ``spell`` sessions on average."""
    back, leave = 1 / spell, (1 / spell) * share / (1 - share)
    out, draw = np.zeros(days, bool), rng.random(days)
    out[0] = draw[0] < share
    for i in range(1, days):
        out[i] = draw[i] > back if out[i - 1] else draw[i] < leave
    return out


def newey_west_t(x: np.ndarray, lags: int = 5) -> float:
    e, n = x - x.mean(), len(x)
    v = e @ e / n + sum(
        2 * (1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n for k in range(1, lags + 1)
    )
    return float(x.mean() / np.sqrt(v / n))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "--root", type=Path, default=REPO, help="checkout that holds data/signal_runs"
    )
    core, _ = load_core(parser.parse_args().root)
    net, cash = core.net, core.cash_rate.reindex(core.net.index).ffill().fillna(0.0)
    mix = benchmark(core.prices, net.index, {"SPY": 0.6, "IEF": 0.4}, monthly=True)

    def monthly(x: pd.Series) -> pd.Series:
        return (1 + x).groupby(x.index.to_period("M")).prod() - 1

    crisis = monthly(mix)
    crisis = crisis.index[crisis <= crisis.quantile(0.10)]
    line = float(sps.t.ppf(1 - 0.067 / LOOKS, len(crisis) - 1))
    rng = np.random.default_rng(SEED)
    rows = []
    for share, spell in SETTINGS:
        t_crisis, t_sharpe = [], []
        for _ in range(DRAWS):
            gated = net.where(~random_gate(rng, len(net), share, spell), cash)
            # the calmer of the two is the yardstick: the other one is mixed with cash down to its volatility
            k = float((gated - cash).std() / (net - cash).std())
            plain, held = (
                (cash + k * (net - cash), gated)
                if k <= 1
                else (net, cash + (gated - cash) / k)
            )
            gap = (monthly(held) - monthly(plain)).loc[crisis]
            t_crisis.append(float(gap.mean() / gap.std(ddof=1) * np.sqrt(len(gap))))
            a, b = held - cash, plain - cash
            t_sharpe.append(newey_west_t((a / a.std() - b / b.std()).to_numpy()))
        for metric, values in (("crisis months", t_crisis), ("sharpe", t_sharpe)):
            v = np.array(values)
            rows.append(
                {
                    "share_out": share,
                    "spell": spell,
                    "metric": metric,
                    "mean_t": round(float(v.mean()), 2),
                    "pass_share": round(float((v > line).mean()), 3),
                }
            )
    out = {
        "draws": DRAWS,
        "line_t": round(line, 2),
        "nominal": round(0.067 / LOOKS, 4),
        "crisis_months": len(crisis),
    }
    (DATA / "metric_null.json").write_text(
        json.dumps({**out, "rows": rows}, indent=1) + "\n"
    )
    print(pd.DataFrame(rows).to_string(index=False), out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
