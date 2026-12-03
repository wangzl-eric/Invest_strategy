# 2026-12-04: created by researcher afml-etf-meta, assignment G49. Synthetic random walks only, no real data.
"""How does a gate with no information sit in the two nulls? (plan.md s.17)

Eight random-walk worlds, trend primary. Two gates that know nothing: an independent coin per event, and one
coin per calendar month (clustered in time, as a model's decisions are). For a calibrated null the share of
draws below the gate should look uniform on [0, 1] across worlds.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_walkthrough/probe_null.py
"""

from __future__ import annotations

import os

for _v in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
):
    os.environ[_v] = "1"

import json  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import walk  # noqa: E402

WORLDS, DRAWS, Y0 = 8, 100, 2001


def main() -> None:
    res = {}
    for world in range(WORLDS):
        data = walk.synthetic_panel(seed=100 + world, n_names=40)
        built = walk.build_events(data, 0.4)
        ev = built["events"]["trend"]
        ev = ev[ev["p0"] >= walk.year_start(data["tr"].index, Y0)].reset_index(
            drop=True
        )
        mkt = walk.Market(data, built["eligible"], Y0)
        side = ev["side"].to_numpy(float)
        group = ev["col"].to_numpy() * 2 + (side > 0)
        rng = np.random.default_rng(world)
        months, month = np.unique(
            ev["t0"].dt.to_period("M").astype(str).to_numpy(), return_inverse=True
        )
        gates = {
            "coin_per_event": rng.random(len(ev)) < 0.6,
            "coin_per_month": (rng.random(len(months)) < 0.6)[month],
        }
        for scope, m in (("all", np.ones(len(ev), bool)), ("long", side > 0)):
            sub, s = ev[m], side[m]
            inc = mkt.incidence(sub)
            target = inc.weights(s)
            day = sub["p0"].to_numpy() - mkt.start
            for gate, g in gates.items():
                size = g[m].astype(float)
                own = walk.sharpe(
                    mkt.pnl(walk.scale_to(inc.weights(s * size), target)[0])[
                        "gross_excess"
                    ]
                )
                draws = {
                    "side_asset_shuffle": walk.within_shuffle(size, group[m]),
                    "calendar_shift": walk.calendar_shift(
                        size, group[m], day, len(mkt.dates)
                    ),
                }
                for name, draw in draws.items():
                    none_seen = np.zeros(len(mkt.dates), bool)
                    out = walk.null_books(
                        mkt, inc, s, draw, target, DRAWS, [world, 7], none_seen
                    )
                    null = out["sharpe"]["all"]["gross"]
                    res.setdefault((name, scope, gate), []).append(
                        (
                            own - float(np.median(null)),
                            float(null.std()),
                            float(np.mean(null < own)),
                        )
                    )
        print(f"world {world} done", flush=True)
    rows = []
    for (null, scope, gate), v in res.items():
        a = np.array(v)
        rows.append(
            {
                "null": null,
                "scope": scope,
                "gate": gate,
                "sd_of_gate_minus_null_median": round(float(a[:, 0].std()), 3),
                "mean_null_sd": round(float(a[:, 1].mean()), 3),
                "share_of_null_below_by_world": [round(float(x), 2) for x in a[:, 2]],
            }
        )
        print(rows[-1])
    out = HERE / "data" / "synthetic_null_probe.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(
        json.dumps(
            {"worlds": WORLDS, "draws": DRAWS, "returns": "gross", "rows": rows},
            indent=1,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
