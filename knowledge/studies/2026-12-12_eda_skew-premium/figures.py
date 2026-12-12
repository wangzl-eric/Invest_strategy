# 2026-12-12: created by researcher etf-pairs-rv, plan G104 (IDEA-058 EDA, futures form).
"""Two figures for eda.md and the report (team REPORT_STYLE, DX113). Neither is a predictive look.

1. figures/power.png: the screen's pass probability against the true IC, on today's breadth and on the breadth
   lever, with the written prior and the P7-1 training look's 95% interval. Reads the rule-set-3 power table
   through `alpha_research.lead.prior.pass_probability` and p7_looks.json; nothing else.
2. figures/baseline_curve.png: the curve a skew addition would be judged against (DX107): the recorded base
   book (pool run d8cba4eb, rp_trend_book_v1, spec v1, net of costs) and 60/40, with drawdowns. A re-read of a
   recorded run plus a lake benchmark; the skew idea's own curve comes with its recorded test.

    PYTHONPATH=. DATA_LAKE_ROOT=<lake> python knowledge/studies/2026-12-12_eda_skew-premium/figures.py \
        --runs-dir <data/backtest_runs of the main checkout>

Writes figures/power.png, figures/baseline_curve.png and figures.json beside this file.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.lines  # noqa: E402,F401
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "figures"
RUN, RUN_DESC = "d8cba4eb", "rp_trend_book_v1, spec v1 (gross 1.5)"
TD = 252
TRAIN_START, TRAIN_END = pd.Timestamp("2011-05-31"), pd.Timestamp("2021-12-31")
CRASH_DEPTH = -0.10
STUDIED = (0.0, 0.02, 0.03, 0.05)
PRIOR, PRIOR_LO, PRIOR_HI = 0.015, 0.010, 0.020
N_TRIALS = 4
BETS = {"equity12": 9.66, "theme104": 10.49}

# dataviz reference palette, light mode (validated: slots 1-2 pass; orange < 3:1, so direct labels + tables)
S1, S2 = "#257de0", "#f47230"
INK, INK2, GRID, AXIS, SURF, WASH = (
    "#191919",
    "#666666",
    "#e7e7e7",
    "#c2c2c2",
    "#ffffff",
    "#f2f2f2",
)
PX = (
    72 / 200
)  # one CSS pixel in points: 1360-px-wide PNG shown at 680 px (dpi 200, 6.8 in)
plt.rcParams.update(
    {
        "figure.facecolor": SURF,
        "axes.facecolor": SURF,
        "axes.edgecolor": AXIS,
        "axes.linewidth": 2 * PX,
        "text.color": INK,
        "axes.labelcolor": INK2,
        "xtick.color": INK2,
        "ytick.color": INK2,
        "xtick.major.width": 2 * PX,
        "ytick.major.width": 0,
        "axes.grid": True,
        "axes.grid.axis": "y",
        "grid.color": GRID,
        "grid.linewidth": 2 * PX,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "font.size": 13 * PX * 2,
        "font.family": "sans-serif",
        "font.sans-serif": ["Helvetica", "Arial", "DejaVu Sans"],
        "axes.unicode_minus": False,
        "lines.solid_capstyle": "round",
        "lines.solid_joinstyle": "round",
    }
)
LINE = 4 * PX  # 2 CSS px at 2x
DOT = dict(markersize=16 * PX, markeredgecolor=SURF, markeredgewidth=4 * PX)
REF = dict(color=INK2, linewidth=3 * PX, linestyle=(0, (6, 4)))


def power_figure() -> dict:
    from alpha_research.factory import load_factory_config
    from alpha_research.lead.prior import pass_probability

    rules = load_factory_config().screen_rules_version()
    looks = json.loads((HERE / "p7_looks.json").read_text())
    p1 = next(lk for lk in looks if lk["look_id"] == "P7-1")
    ic, t = float(p1["ic_mean"]), float(p1["t"])
    se = ic / t
    lo, hi = ic - 1.96 * se, ic + 1.96 * se
    read = {}
    for u in BETS:
        read[u] = {
            "studied": [
                (
                    x,
                    pass_probability(
                        "screen", u, "cross_sectional", x, N_TRIALS, gate_rules=rules
                    )[0],
                )
                for x in STUDIED
            ],
            "at_prior": pass_probability(
                "screen", u, "cross_sectional", PRIOR, N_TRIALS, gate_rules=rules
            )[0],
            "at_prior_lo": pass_probability(
                "screen", u, "cross_sectional", PRIOR_LO, N_TRIALS, gate_rules=rules
            )[0],
            "at_prior_hi": pass_probability(
                "screen", u, "cross_sectional", PRIOR_HI, N_TRIALS, gate_rules=rules
            )[0],
            "at_p7_1": pass_probability(
                "screen", u, "cross_sectional", ic, N_TRIALS, gate_rules=rules
            )[0],
        }

    fig, (ax, ax2) = plt.subplots(
        2,
        1,
        figsize=(6.8, 4.9),
        dpi=200,
        sharex=True,
        gridspec_kw={"height_ratios": [5, 1.15], "hspace": 0.08},
    )
    for a in (ax, ax2):
        a.axvspan(PRIOR_LO, PRIOR_HI, color=WASH, zorder=0, linewidth=0)
    ax.axhline(0.20, zorder=1, **REF)
    ax.text(
        0.0645,
        0.215,
        "pass-probability line 0.20",
        ha="right",
        va="bottom",
        color=INK2,
        fontsize=11 * PX * 2,
    )
    names = {
        "equity12": f"Today: 38 CME roots\nB_eq {BETS['equity12']:.2f}, equity12 table",
        "theme104": f"Breadth lever\nB_eq at least {BETS['theme104']:.2f},\ntheme104 table",
    }
    for u, col in (("equity12", S1), ("theme104", S2)):
        xs, ys = zip(*read[u]["studied"])
        ax.plot(xs, ys, color=col, linewidth=LINE, zorder=3)
        ax.plot(xs, ys, "o", color=col, zorder=4, **DOT)
        ax.plot(
            [PRIOR],
            [read[u]["at_prior"]],
            "o",
            color=SURF,
            zorder=5,
            markersize=16 * PX,
            markeredgecolor=col,
            markeredgewidth=4 * PX,
        )
        ax.annotate(
            f"{read[u]['at_prior']:.3f}",
            (PRIOR, read[u]["at_prior"]),
            xytext=(-9, 7 if u == "theme104" else 8),
            textcoords="offset points",
            ha="right",
            fontsize=12 * PX * 2,
            color=INK,
        )
        ax.annotate(
            names[u],
            (0.05, ys[-1]),
            xytext=(8, 0),
            textcoords="offset points",
            ha="left",
            va="center",
            fontsize=11 * PX * 2,
            color=INK,
        )
    ax.text(
        0.015,
        1.03,
        "written prior\n0.010 to 0.020",
        ha="center",
        va="bottom",
        color=INK2,
        fontsize=11 * PX * 2,
    )
    ax.set_ylim(0, 1.0)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_ylabel("Pass probability of the screen")
    ax.tick_params(axis="x", length=0)
    ax.set_title(
        "On today's 38 roots the screen would rarely see the premium at the written prior",
        loc="left",
        fontsize=14 * PX * 2,
        color=INK,
        pad=36,
    )
    ax2.grid(False)
    ax2.set_yticks([])
    ax2.set_ylim(-1, 1)
    ax2.plot([lo, hi], [0, 0], color=INK2, linewidth=LINE, solid_capstyle="butt")
    for x in (lo, hi):
        ax2.plot(
            [x, x], [-0.35, 0.35], color=INK2, linewidth=LINE, solid_capstyle="butt"
        )
    ax2.plot([ic], [0], "o", color=INK, zorder=4, **DOT)
    ax2.text(
        hi + 0.0008,
        0,
        f"P7-1 training look: IC {ic:.3f},\n95% interval {lo:.3f} to {hi:.3f}",
        va="center",
        ha="left",
        fontsize=11 * PX * 2,
        color=INK,
    )
    ax2.set_xlim(-0.001, 0.087)
    ax2.set_xticks([0, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06])
    ax2.set_xlabel("True within-class rank IC (21-session forward, monthly)")
    fig.savefig(OUT / "power.png", bbox_inches="tight", facecolor=SURF)
    plt.close(fig)
    return {
        "gate_rules": rules,
        "n_trials": N_TRIALS,
        "column_rule": "pass_probability picks the power column for n_trials; linear between studied ICs",
        "bets_equivalent": BETS,
        "read": {u: {k: v for k, v in r.items()} for u, r in read.items()},
        "p7_1": {"ic": ic, "t": t, "se": se, "ci95": [lo, hi]},
    }


def _max_dd(r: pd.Series) -> float:
    eq = (1 + r).cumprod()
    return float((eq / eq.cummax() - 1).min())


def _stats(r: pd.Series, rf: pd.Series, spy: pd.Series) -> dict:
    ex = r - rf
    years = len(r) / TD
    cagr = float((1 + r).prod() ** (1 / years) - 1)
    mdd = _max_dd(r)
    sx = spy - rf
    return {
        "vol": float(r.std() * np.sqrt(TD)),
        "sharpe": float(ex.mean() / ex.std() * np.sqrt(TD)),
        "cagr": cagr,
        "max_drawdown": mdd,
        "calmar": float(cagr / abs(mdd)) if mdd < 0 else None,
        "spy_beta": float(np.cov(ex, sx)[0, 1] / np.var(sx, ddof=1)),
    }


def _crash_legs(level: pd.Series) -> list:
    rows, peak_d, peak_v, trough_d, trough_v = (
        [],
        level.index[0],
        level.iloc[0],
        None,
        None,
    )
    for d, v in level.items():
        if v >= peak_v:
            if trough_d is not None:
                rows.append((peak_d, trough_d, trough_v / peak_v - 1))
            peak_d, peak_v, trough_d, trough_v = d, v, None, None
        elif trough_d is None or v < trough_v:
            trough_d, trough_v = d, v
    if trough_d is not None:
        rows.append((peak_d, trough_d, trough_v / peak_v - 1))
    return [r for r in rows if r[2] <= CRASH_DEPTH]


def baseline_figure(runs_dir: Path) -> dict:
    from knowledge.shared.eda.data import load_etf_panel, load_fred

    panel = load_etf_panel(["SPY", "IEF"], clock="2025-09-30")
    ret = panel["ret"]
    fred = load_fred(["DTB3"], clock="2025-09-30")
    book = pd.read_parquet(runs_dir / RUN / "daily_returns.parquet")["returns"]
    idx = book.index.intersection(ret[["SPY", "IEF"]].dropna().index)
    book = book.loc[idx]
    rf = (
        (fred["DTB3"].reindex(ret.index, method="ffill") / 100 / TD)
        .reindex(idx)
        .fillna(0.0)
    )
    r = ret.loc[idx, ["SPY", "IEF"]]
    parts = []
    for _, g in r.groupby(r.index.to_period("M")):
        grow = (1 + g).cumprod()
        v = 0.6 * grow["SPY"] + 0.4 * grow["IEF"]
        parts.append(v / v.shift(1).fillna(1.0) - 1)
    b6040 = pd.concat(parts)
    spy = r["SPY"]
    windows = {
        "full": (idx[0], idx[-1]),
        "to_2021_12_31": (idx[0], TRAIN_END),
        "from_2022": (TRAIN_END + pd.Timedelta(days=1), idx[-1]),
    }
    table = {}
    for w, (a, b) in windows.items():
        m = (idx >= a) & (idx <= b)
        table[w] = {
            "window": [str(idx[m][0].date()), str(idx[m][-1].date())],
            "base_book": _stats(book[m], rf[m], spy[m]),
            "sixty_forty": _stats(b6040[m], rf[m], spy[m]),
        }
    legs = []
    for p, t, depth in _crash_legs((1 + spy).cumprod()):
        w = (idx > p) & (idx <= t)
        legs.append(
            {
                "spy_peak": str(p.date()),
                "spy_trough": str(t.date()),
                "spy": float(depth),
                "base_book": float((1 + book[w]).prod() - 1),
                "sixty_forty": float((1 + b6040[w]).prod() - 1),
            }
        )

    eq_b, eq_s = (1 + book).cumprod(), (1 + b6040).cumprod()
    dd_b, dd_s = eq_b / eq_b.cummax() - 1, eq_s / eq_s.cummax() - 1
    fig, (ax, ax2) = plt.subplots(
        2,
        1,
        figsize=(6.8, 5.0),
        dpi=200,
        sharex=True,
        gridspec_kw={"height_ratios": [3, 1.6], "hspace": 0.1},
    )
    for a in (ax, ax2):
        a.axvspan(TRAIN_START, TRAIN_END, color=WASH, zorder=0, linewidth=0)
        a.axvline(TRAIN_END, zorder=1, **REF)
    ax.plot(eq_s.index, eq_s.values, color=S2, linewidth=LINE, zorder=3)
    ax.plot(eq_b.index, eq_b.values, color=S1, linewidth=LINE, zorder=3)
    for eq, col in ((eq_s, S2), (eq_b, S1)):
        ax.plot([eq.index[-1]], [eq.iloc[-1]], "o", color=col, zorder=4, **DOT)
    ax.annotate(
        f"60/40\n{eq_s.iloc[-1]:.2f}",
        (eq_s.index[-1], eq_s.iloc[-1]),
        xytext=(8, 0),
        textcoords="offset points",
        ha="left",
        va="center",
        fontsize=12 * PX * 2,
        color=INK,
    )
    ax.annotate(
        f"Base book\n{eq_b.iloc[-1]:.2f}",
        (eq_b.index[-1], eq_b.iloc[-1]),
        xytext=(8, 0),
        textcoords="offset points",
        ha="left",
        va="center",
        fontsize=12 * PX * 2,
        color=INK,
    )
    mid = TRAIN_START + (TRAIN_END - TRAIN_START) / 2
    ax.text(
        mid,
        0.03,
        "the skew looks' training window",
        transform=ax.get_xaxis_transform(),
        ha="center",
        va="bottom",
        color=INK2,
        fontsize=11 * PX * 2,
    )
    ax.text(
        TRAIN_END + pd.Timedelta(days=40),
        0.03,
        "after training",
        transform=ax.get_xaxis_transform(),
        ha="left",
        va="bottom",
        color=INK2,
        fontsize=11 * PX * 2,
    )
    keys = [
        matplotlib.lines.Line2D([], [], color=S1, linewidth=LINE),
        matplotlib.lines.Line2D([], [], color=S2, linewidth=LINE),
    ]
    ax.legend(
        keys,
        [
            "Base book: recorded run d8cba4eb (rp_trend_book_v1), net of costs",
            "60/40: SPY 0.6 / IEF 0.4, monthly rebalance, no costs",
        ],
        loc="upper left",
        frameon=False,
        fontsize=11 * PX * 2,
        handlelength=1.6,
        borderaxespad=0.2,
    )
    ax.set_xlim(
        eq_b.index[0] - pd.Timedelta(days=120), eq_b.index[-1] + pd.Timedelta(days=900)
    )
    ax.set_ylabel("Growth of 1 (recorded scale)")
    ax.set_ylim(0.8, None)
    ax.set_title(
        "The baseline a skew addition would be judged against (re-read of a recorded run)",
        loc="left",
        fontsize=14 * PX * 2,
        color=INK,
        pad=10,
    )
    ax2.plot(dd_s.index, 100 * dd_s.values, color=S2, linewidth=LINE, zorder=3)
    ax2.plot(dd_b.index, 100 * dd_b.values, color=S1, linewidth=LINE, zorder=3)
    ax2.set_ylabel("Drawdown, %")
    lo_dd = 100 * min(dd_s.min(), dd_b.min())
    ax2.set_ylim(np.floor(lo_dd / 10) * 10, 2)
    k_s = int(np.argmin(dd_s.values))
    ax2.annotate(
        f"60/40 {100 * dd_s.min():.1f}%",
        (dd_s.index[k_s], 100 * dd_s.min()),
        xytext=(8, 0),
        textcoords="offset points",
        va="center",
        fontsize=11 * PX * 2,
        color=INK,
    )
    k_b = int(np.argmin(dd_b.values))
    ax2.annotate(
        f"base book worst {100 * dd_b.min():.1f}% ({dd_b.index[k_b]:%Y-%m})",
        (dd_b.index[k_b], 100 * dd_b.min()),
        xytext=(pd.Timestamp("2012-03-01"), np.floor(lo_dd / 10) * 10 * 0.72),
        textcoords="data",
        ha="left",
        va="center",
        fontsize=11 * PX * 2,
        color=INK,
        arrowprops=dict(
            arrowstyle="-", color=INK2, linewidth=2 * PX, shrinkA=2, shrinkB=4
        ),
    )
    ax2.xaxis.set_major_locator(mdates.YearLocator(4))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax2.tick_params(axis="x", length=4 * PX * 2)
    fig.savefig(OUT / "baseline_curve.png", bbox_inches="tight", facecolor=SURF)
    plt.close(fig)
    return {
        "label": "re-read of a recorded run (base book) and a lake benchmark (60/40); not a look at the skew score",
        "base_book": {"run": RUN, "description": RUN_DESC, "net_of_costs": True},
        "sixty_forty": "SPY 0.6 / IEF 0.4 rebalanced at each month's first session, lake total-return closes, no costs",
        "cash": "DTB3 (PIT) as a daily rate",
        "sessions": int(len(idx)),
        "table": table,
        "crash_legs": legs,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs-dir", type=Path, required=True)
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    out = {"power": power_figure(), "baseline": baseline_figure(a.runs_dir)}
    (HERE / "figures.json").write_text(json.dumps(out, indent=1, default=float) + "\n")
    print(json.dumps(out, indent=1, default=float)[:6000])


if __name__ == "__main__":
    main()
