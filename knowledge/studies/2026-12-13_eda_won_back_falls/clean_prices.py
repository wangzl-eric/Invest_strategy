# 2026-12-13: written AFTER the first data run (post hoc), by researcher ml-lit-basis, goal IDEA-091.
"""The same fifteen checks with untraded closes left out of the prices. Post hoc, beside the planned run.

    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_won_back_falls/clean_prices.py   # data/clean/

The planned run showed the core cut by half for the whole of 2015. The cause is no fall in any market: on 4 December 2014
the copper fund CPER has a close 33% under the day before, on no volume, and is back the next day. The issue is on record
(ETF-KI-1 and ETF-KI-2 in docs/data/DATA_TRACKER.md) with its rule: a close on a session without a trade is not a price,
carry the last one forward. The plan did not say so. The planned run therefore stays as it is, in ``eda_results.json`` and
``data/``, and this one stands beside it in ``data/clean/``. Checks, definitions and refutation lines are the same.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Tuple

import pandas as pd

HERE = Path(__file__).resolve().parent
CLEAN = HERE / "data" / "clean"


def load_checks() -> Any:
    """The study's checks.py, once per process."""
    if "won_back_checks" in sys.modules:
        return sys.modules["won_back_checks"]
    spec = importlib.util.spec_from_file_location("won_back_checks", HERE / "checks.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["won_back_checks"] = mod
    spec.loader.exec_module(mod)
    return mod


def traded_only(
    ret: pd.DataFrame, volume: pd.DataFrame
) -> Tuple[pd.DataFrame, pd.Series]:
    """Daily returns with every untraded close carried forward; the move lands on the next session that traded."""
    untraded = (volume.reindex(index=ret.index, columns=ret.columns) == 0) & ret.notna()
    out = ret.copy()
    for c in ret.columns[untraded.any()]:
        r = ret[c].dropna()
        level = (1.0 + r).cumprod().where(~untraded[c]).ffill().fillna(1.0)
        out.loc[r.index, c] = level / level.shift(1).fillna(1.0) - 1.0
    return out, untraded.sum()


def frames(m: Any) -> Tuple[dict, pd.DataFrame, pd.DataFrame]:
    """The planned run's inputs, unchanged."""
    from knowledge.shared.eda.data import load_etf_panel, load_fred, load_regimes

    at = {"clock": str(m.CUTOFF.date()), "start": "2002-01-01"}
    return (
        load_etf_panel([*m.CORE, *m.CASH], **at),
        load_fred(["DTB3", "VIXCLS", "VXVCLS", "DGS10"], **at),
        load_regimes(list(m.REGIMES), **at),
    )


def context(m: Any) -> Any:
    """What the checks read, on prices without untraded closes."""
    panel, fred, reg = frames(m)
    clean, _ = traded_only(panel["ret"], panel["volume"])
    return m.assemble({**panel, "ret": clean}, fred, reg)


def main() -> None:
    from knowledge.shared.eda.checks import run_checks

    m = load_checks()
    panel, fred, reg = frames(m)
    clean, count = traded_only(panel["ret"], panel["volume"])
    ctx = m.assemble({**panel, "ret": clean}, fred, reg)
    CLEAN.mkdir(parents=True, exist_ok=True)
    moved = (clean - panel["ret"]).abs().stack().nlargest(4).index
    zero = panel["volume"]["CPER"]
    prices = {
        "untraded_sessions": {k: int(v) for k, v in count.items() if v},
        "last_untraded_session_of_CPER": str(zero[zero == 0].index[-1].date()),
        "largest_changes": [
            {
                "fund": c,
                "day": str(d.date()),
                "return_as_recorded": round(float(panel["ret"].at[d, c]), 4),
                "return_carried_forward": round(float(clean.at[d, c]), 4),
            }
            for d, c in sorted(moved)
        ],
    }
    (CLEAN / "prices.json").write_text(json.dumps(prices, indent=1) + "\n")
    planned = {
        r["check"]: r["status"]
        for r in json.loads((HERE / "eda_results.json").read_text())
    }
    out = []
    for r in run_checks(m, ctx):
        if r.outcome is None:
            raise RuntimeError(f"{r.check.name}: {r.error}")
        out.append(
            {
                "check": r.check.name,
                "status": r.status,
                "status_in_the_planned_run": planned[r.check.name],
                "numbers": r.outcome.numbers,
            }
        )
        print(
            f"{r.check.name:28s} planned {planned[r.check.name]:10s} clean {r.status}"
        )
    (CLEAN / "results.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    m.write_panels(ctx, CLEAN)


if __name__ == "__main__":
    main()
