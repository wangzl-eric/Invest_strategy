# 2026-12-13: created by researcher etf-pairs-rv (lead goal G123). Diagnostic re-read of the ONE recorded condition test of
# cond_vix_term_gate_equity_rp (spec 75f68e9a2edb) after the stale-Friday fix in signals/library/stress.py. Same spec,
# same clock, same saved inputs; only the date on which a Friday VIX close reaches the gate differs. Not a trial: no
# ledger row, no stage written, and the recorded verdict stays (DX52).
"""How far does the stale Friday close move the recorded IDEA-047 condition test?

    PYTHONPATH=. python alpha_research/research/conditions/cond_vix_term_gate_equity_rp/reads/reads_g123.py \
        --run <data/signal_runs/cond_vix_term_gate_equity_rp/<spec hash>>

The recorded code took the trading sessions first and filled after, so a Friday close (dated Saturday, the day it is
available) was lost. Blanking VIXCLS and VXVCLS on every non-session date gives the fixed code that same input: that
read ("as recorded") must equal the saved stages before anything is compared. "Corrected" is the same replay on the
full saved inputs. Writes reads_g123.json and reads_g123.md beside this file.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_research.research_pack import StageStore
from alpha_research.research_pack.condition_pack import battery_of, replay_condition
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.condition import load_condition_spec

HERE = Path(__file__).resolve().parent
VIX = ["VIXCLS", "VXVCLS"]
FAMILY_SPECS = 3  # the recorded Benjamini-Hochberg family: two ledger rows, one padding


def saved_data(store: StageStore) -> dict:
    """The run's own inputs, kind -> field -> frame."""
    out: dict = {}
    for e in store.entries("01_data"):
        kind, field = e["name"].split(".", 1)
        out.setdefault(kind, {})[field] = store.get("01_data", e["name"])
    return out


def stale_fridays(data: dict) -> dict:
    """The input as the recorded code saw it: no VIX or VIX3M value on a closed day."""
    fred = data["fred"]["value"].copy()
    sessions = data["etf_bars"]["tr_index"].index
    fred.loc[~fred.index.isin(sessions), VIX] = np.nan
    return {**data, "fred": {"value": fred}}


def read(spec, clock: str, data: dict):
    return replay_condition(spec, clock, bundle=SignalBundle(pd.Timestamp(clock), data))


def check_against_record(store: StageStore, rep) -> list:
    """Every saved stage the replay rebuilds, compared with the record; raises on a difference."""
    lines = []
    for name, value in rep.traced.items():
        if name.startswith("weights_"):
            stage = "03_scores"
        elif name.startswith("returns_"):
            stage = "05_portfolio"
        else:
            stage = "04_eval" if name == "crisis_benchmark" else "02_features"
        lines.append(store.check(stage, name, value))
    lines.append(store.check("04_eval", "battery", battery_of(rep.result)))
    return lines


def numbers(rep) -> dict:
    r = rep.result
    p = r["primary"]["p_one_sided"]
    vm, months = r["vol_matched"], r["crisis_months"]
    return {
        "delta_crisis_month": r["primary"]["delta"],
        "t": r["primary"]["tstat"],
        "p_one_sided": p,
        "bh_p_rank_2_of_3": min(1.0, p * FAMILY_SPECS / 2),
        "crisis_months": months["n_months"],
        "crisis_mean_ungated": months["mean_vol_matched"]["ungated"],
        "crisis_mean_gated": months["mean_vol_matched"]["gated"],
        "sharpe_ungated": vm["ungated"]["sharpe"],
        "sharpe_gated": vm["gated"]["sharpe"],
        "max_drawdown_ungated": vm["ungated"]["max_drawdown"],
        "max_drawdown_gated": vm["gated"]["max_drawdown"],
        "gate_mean": r["gate"]["mean"],
        "turnover_gated": r["turnover_annual"]["gated"],
        "window": r["window"],
    }


def note(out: dict) -> str:
    a, b, days = out["as_recorded"], out["corrected"], out["by_weekday"]
    above, cash = out["sessions_above_the_threshold"], out["month_ends_in_cash"]
    same = a == b and not out["month_ends_with_another_gate"]
    rows = [
        ("sessions with VIX/VIX3M above 1.10", f"{above['old']}", f"{above['new']}"),
        (
            f"month-ends in cash (of {out['month_ends']})",
            f"{cash['old']}",
            f"{cash['new']}",
        ),
        *(
            (label, fmt.format(a[key]), fmt.format(b[key]))
            for label, key, fmt in (
                (
                    "gated minus ungated, mean of the 21 crisis months",
                    "delta_crisis_month",
                    "{:+.4%}",
                ),
                ("paired t", "t", "{:.4f}"),
                ("one-sided p", "p_one_sided", "{:.4f}"),
                ("BH p in the recorded family", "bh_p_rank_2_of_3", "{:.4f}"),
                ("Sharpe, gated book", "sharpe_gated", "{:.4f}"),
                ("max drawdown, gated book", "max_drawdown_gated", "{:.2%}"),
            )
        ),
    ]
    table = "\n".join(f"| {x} | {y} | {z} |" for x, y, z in rows)
    return f"""<!-- generated by reads_g123.py from the recorded run's saved stages; do not edit by hand -->
# 2026-12-13, G123: the VIX input of this test was one session old on Mondays. {"No recorded number moves." if same else "Recorded numbers move."}

A diagnostic re-read of the recorded test (spec `{out["spec_hash"][:12]}`, clock {out["research_clock"]}) on the run's own
saved inputs. It is not a trial: no ledger row, and the recorded verdict, **{out["recorded_verdict"]}**, stays.

**What was wrong.** FRED values are kept by the day they become available, so a Friday close is dated Saturday.
`vix_term_ratio` took the trading sessions first and filled the gaps after, which dropped the Saturday row. On Monday
the gate still read Thursday's VIX and VIX3M. The input was late, never early: the test did not look ahead.

**What it changes.** The ratio differs on {out["sessions_with_another_ratio"]} of {out["sessions"]:,} sessions
({days["Monday"]} of them Mondays, {days["Tuesday"]} Tuesdays, most after a Monday holiday), and on
{len(out["sessions_across_the_threshold"])} it falls on the other side of 1.10. The book reads the gate only at its
{out["month_ends"]} month-end rebalances, and {"there the two versions agree every time" if same else "they disagree on some of them"}.

| | as recorded | corrected |
|---|---|---|
{table}

"As recorded" is the fixed code fed the old input (no VIX value on a closed day). It rebuilds
{out["stages_rebuilt_equal"]} saved stages of the run, from the ratio to the test statistics, before anything is compared.

**Replay.** `notebook.ipynb` checks every step against its saved stage, so on code after this fix it stops in section 3,
where the ratio differs. It runs through at commit `9d1fba17`, the last `main` before the fix.
`python -m alpha_research.research_pack check` compares files and still passes.
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", type=Path, required=True)
    store = StageStore(ap.parse_args().run)
    spec = load_condition_spec(HERE.parent / "condition.yaml")
    rec = store.manifest()
    assert (
        spec.spec_hash() == rec["spec_hash"]
    ), "condition.yaml is not the recorded spec"
    clock, data = rec["research_clock"], saved_data(store)

    old, new = read(spec, clock, stale_fridays(data)), read(spec, clock, data)
    checks = check_against_record(store, old)
    start = old.parts["books"]["start"]
    assert start == new.parts["books"]["start"]

    ratio = {
        k: v.traced["conditioner_forecast"].iloc[:, 0].loc[start:]
        for k, v in {"old": old, "new": new}.items()
    }
    level = spec.conditioner.rule.level
    differs = ~np.isclose(ratio["old"], ratio["new"])
    crossed = (ratio["old"] > level) != (ratio["new"] > level)
    month_end = {
        k: v.parts["books"]["gate"].loc[start:, "SPY"]
        for k, v in {"old": old, "new": new}.items()
    }
    moved = month_end["old"].index[month_end["old"] != month_end["new"]]
    out = {
        "what": "diagnostic re-read of a recorded condition test; not a trial, no ledger row, verdict unchanged",
        "condition_id": spec.condition_id,
        "spec_hash": spec.spec_hash(),
        "research_clock": clock,
        "recorded_verdict": store.get("06_verdict", "verdict")["verdict"],
        "recorded_bh_p": store.get("06_verdict", "verdict")["fdr"]["bh_adjusted_p"],
        "stages_rebuilt_equal": len(checks),
        "sessions": int(len(differs)),
        "sessions_with_another_ratio": int(differs.sum()),
        "by_weekday": {
            d: int(n)
            for d, n in pd.Series(ratio["old"].index[differs].day_name())
            .value_counts()
            .items()
        },
        "sessions_above_the_threshold": {
            k: int((v > level).sum()) for k, v in ratio.items()
        },
        "sessions_across_the_threshold": [
            {
                "date": str(d.date()),
                "ratio_as_recorded": round(float(ratio["old"][d]), 4),
                "ratio_corrected": round(float(ratio["new"][d]), 4),
            }
            for d in ratio["old"].index[crossed]
        ],
        "month_ends": int(len(month_end["old"])),
        "month_ends_with_another_gate": [
            {
                "date": str(d.date()),
                "ratio_as_recorded": round(float(ratio["old"][d]), 4),
                "ratio_corrected": round(float(ratio["new"][d]), 4),
                "gate_as_recorded": float(month_end["old"][d]),
                "gate_corrected": float(month_end["new"][d]),
            }
            for d in moved
        ],
        "month_ends_in_cash": {k: int((v == 0).sum()) for k, v in month_end.items()},
        "as_recorded": numbers(old),
        "corrected": numbers(new),
    }
    (HERE / "reads_g123.json").write_text(json.dumps(out, indent=1) + "\n")
    (HERE / "reads_g123.md").write_text(note(out))
    print("\n".join(checks))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
