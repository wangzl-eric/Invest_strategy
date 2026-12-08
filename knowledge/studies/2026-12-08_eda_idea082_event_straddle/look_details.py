"""IDEA-082 EDA: the figures each P7 look reports beside its recorded statistic (eda_plan.md §4).

2026-12-08: written by Claude (researcher event-flows, plan G80). Run after both looks were
recorded; it reads the training period only (to 2021-12-31) and records nothing in the ledger.
Gross, 1x and 2x means; the alpha after the ES return and beta; the in-sample (2010-07 to 2016-12)
and out-of-sample (2017 to 2021) halves; by release type; the tail measures (max drawdown, Calmar,
skew, the five worst events, the crash months 2018-02 and 2020-03).

Usage (repo root): python knowledge/studies/2026-12-08_eda_idea082_event_straddle/look_details.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from knowledge.shared.eda.data import train_end  # noqa: E402

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("idea082_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)


def _per_year(d: pd.DataFrame) -> float:
    years = (pd.Timestamp(d["t"].max()) - pd.Timestamp(d["t"].min())).days / 365.25
    return len(d) / years if years > 0 else float("nan")


def _block(d: pd.DataFrame, per_year: float) -> dict:
    out = {}
    for col, name in (
        ("pi_gross_bp", "gross"),
        ("pi_net1_bp", "net1"),
        ("pi_net2_bp", "net2"),
    ):
        out[name] = checks.book_stats(d[col], per_year)
    out["alpha_net1"] = checks.alpha_fit(d["pi_net1_bp"], d["es_ret_bp"])
    out["corr_es"] = float(d["pi_net1_bp"].corr(d["es_ret_bp"])) if len(d) > 5 else None
    return out


def _halves(d: pd.DataFrame, per_year: float) -> dict:
    t = pd.to_datetime(d["t"])
    return {
        "in_sample": _block(d[(t >= checks.IS[0]) & (t <= checks.IS[1])], per_year),
        "out_of_sample": _block(
            d[(t >= checks.OOS[0]) & (t <= checks.OOS[1])], per_year
        ),
    }


def _tails(d: pd.DataFrame) -> dict:
    worst = d.nsmallest(5, "pi_net1_bp")[
        ["t", "event_type", "implied_move_bp", "pi_net1_bp", "es_ret_bp"]
    ]
    month = pd.to_datetime(d["t"]).dt.strftime("%Y-%m")
    crash = d[month.isin(list(checks.CRASH_MONTHS))][
        ["t", "event_type", "implied_move_bp", "pi_net1_bp", "es_ret_bp"]
    ]
    return {
        "five_worst": worst.round(1).to_dict("records"),
        "crash_months": crash.round(1).to_dict("records"),
    }


def main() -> None:
    ctx = checks.build_context()
    clock = train_end()
    ev = checks.events(ctx, clock).copy()
    od = checks.ordinary(ctx, clock).copy()
    for x in (ev, od):
        x["t"] = pd.to_datetime(x["t"]).dt.strftime("%Y-%m-%d")
    ev_rate, od_rate = _per_year(ev), _per_year(od)
    out = {
        "clock": str(pd.Timestamp(clock).date()),
        "P7-1": {
            "events_per_year": ev_rate,
            "all": _block(ev, ev_rate),
            **_halves(ev, ev_rate),
            "by_type": {k: _block(g, ev_rate) for k, g in ev.groupby("event_type")},
            "tails": _tails(ev),
        },
        "P7-2": {
            "ordinary_per_year": od_rate,
            "ordinary_all": _block(od, od_rate),
            "ordinary_halves": _halves(od, od_rate),
            "difference_net1_bp": {
                "all": float(ev["pi_net1_bp"].mean() - od["pi_net1_bp"].mean()),
                "in_sample": float(
                    ev.loc[ev["t"] <= checks.IS[1], "pi_net1_bp"].mean()
                    - od.loc[od["t"] <= checks.IS[1], "pi_net1_bp"].mean()
                ),
                "out_of_sample": float(
                    ev.loc[ev["t"] >= checks.OOS[0], "pi_net1_bp"].mean()
                    - od.loc[od["t"] >= checks.OOS[0], "pi_net1_bp"].mean()
                ),
            },
            "ordinary_tails": _tails(od.assign(event_type="ordinary")),
        },
    }
    (HERE / "data" / "look_details.json").write_text(
        json.dumps(out, indent=1, default=str) + "\n"
    )

    fig, ax = plt.subplots(figsize=(8, 3.6))
    for d, lab, c in (
        (ev, "release-day straddle (P7-1)", "tab:red"),
        (od, "ordinary expiry straddle", "0.5"),
    ):
        s = d.set_index(pd.to_datetime(d["t"]))["pi_net1_bp"].cumsum()
        ax.plot(s.index, s.values, color=c, lw=1.2, label=f"{lab}, n={len(d)}")
    ax.axvline(pd.Timestamp(checks.OOS[0]), color="k", lw=0.6, ls="--")
    ax.text(
        pd.Timestamp(checks.OOS[0]),
        ax.get_ylim()[1] * 0.9,
        " out-of-sample",
        fontsize=7,
    )
    ax.axhline(0, color="k", lw=0.4)
    ax.set_ylabel("cumulative P&L, bp of the forward, net 1x")
    ax.set_title(
        "Short ES straddle held one session to expiry, delta-hedged (training, 2010-07 to 2021-12)",
        fontsize=9,
    )
    ax.legend(fontsize=7)
    fig.tight_layout()
    (HERE / "eda_assets").mkdir(exist_ok=True)
    fig.savefig(HERE / "eda_assets" / "p7_cumulative.png", dpi=120)
    plt.close(fig)
    print("wrote data/look_details.json and eda_assets/p7_cumulative.png")


if __name__ == "__main__":
    main()
