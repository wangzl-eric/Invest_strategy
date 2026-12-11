# 2026-12-12: created by researcher ml-lit-basis (lead goal G105, DX112). Display reads of the ONE recorded condition
# test of cond_trend_gate_6040_equity_leg (spec b536673e126e): every number is derived from that run's saved stages
# (the gated and ungated daily returns, the weights, the crisis benchmark) plus the lake's SPY / IEF / DTB3 for the
# same dates. Not gating: the verdict is the recorded one (vol-matched crisis-month mean, one-sided paired t, BH in the
# balanced_6040 family). Nothing here is a trial; the reads were chosen in the lead's G105 brief before the run.
"""Reads of the recorded IDEA-086 condition test: vol- and beta-matched 60/40, static SPY, four measures, curves.

    PYTHONPATH=. python alpha_research/research/conditions/cond_trend_gate_6040_equity_leg/reads/reads_g105.py \
        --run <data/signal_runs/cond_trend_gate_6040_equity_leg/<spec hash>> \
        [--book-run <data/backtest_runs/d8cba4eb>]

Writes reads.json, reads.md and curves.png beside this file. ``--book-run`` adds a read against the recorded base
book (pool run of rp_trend_book_v1), marked observed, not tested.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
TD = 252
TRAIN_END = pd.Timestamp("2021-12-31")  # end of the EDA's P7 look window (DX52)
BOOK_RUN = (
    "d8cba4eb"  # rp_trend_book_v1, spec v1: the recorded base book of G101's re-read
)


def max_dd(r: pd.Series) -> float:
    eq = (1 + r).cumprod()
    return float((eq / eq.cummax() - 1).min())


def monthly(r: pd.Series) -> pd.Series:
    """Month-end compounded returns, as the condition test's own ``_monthly``."""
    return (1 + r).resample(pd.offsets.MonthEnd()).prod() - 1


def stats(r: pd.Series, rf: pd.Series, spy: pd.Series, crisis) -> dict:
    ex = r - rf
    years = len(r) / TD
    cagr = float((1 + r).prod() ** (1 / years) - 1)
    mdd = max_dd(r)
    m, ms = monthly(r), monthly(spy)
    worst = ms.nsmallest(int(round(len(ms) * 0.10))).index
    x, y = ms.reindex(worst).values, m.reindex(worst).values
    sx = (spy - rf).values
    return {
        "sharpe": float(ex.mean() / ex.std() * np.sqrt(TD)),
        "vol": float(r.std() * np.sqrt(TD)),
        "cagr": cagr,
        "excess_return_ann": float(ex.mean() * TD),
        "max_drawdown": mdd,
        "calmar": float(cagr / abs(mdd)),
        "calmar_excess": float(ex.mean() * TD / abs(mdd)),
        "skew_monthly": float(m.skew()),
        "spy_beta": float(np.cov(ex.values, sx)[0, 1] / np.var(sx, ddof=1)),
        "tail_beta": float(np.polyfit(x, y, 1)[0]),
        "crisis_month_mean": float(m.reindex(crisis).mean()),
    }


def paired(a: pd.Series, b: pd.Series, crisis) -> dict:
    """Mean of a minus b over the crisis months, with the paired t (the test's own statistic, unadjusted)."""
    d = (monthly(a) - monthly(b)).reindex(crisis).dropna()
    return {
        "delta": float(d.mean()),
        "tstat": float(d.mean() / (d.std(ddof=1) / np.sqrt(len(d)))),
        "n": int(len(d)),
    }


def crash_legs(spy: pd.Series, books: dict, depth: float = -0.10) -> list:
    """SPY peak-to-trough legs of ``depth`` or deeper; a leg ends when SPY makes a new high (total return)."""
    tr = (1 + spy).cumprod()
    peak_d, peak_v, trough_d, trough_v, in_dd = (
        tr.index[0],
        tr.iloc[0],
        None,
        None,
        False,
    )
    legs = []
    for d, v in tr.items():
        if v >= peak_v:
            if in_dd:
                legs.append((peak_d, trough_d, trough_v / peak_v - 1))
            peak_d, peak_v, in_dd, trough_d, trough_v = d, v, False, None, None
        else:
            if not in_dd or v < trough_v:
                trough_d, trough_v = d, v
            in_dd = True
    if in_dd:
        legs.append((peak_d, trough_d, trough_v / peak_v - 1))
    out = []
    for p, t, dep in legs:
        if dep > depth:
            continue
        w = slice(p + pd.Timedelta(days=1), t)
        row = {
            "spy_peak": str(p.date()),
            "spy_trough": str(t.date()),
            "spy": float(dep),
        }
        row.update({k: float((1 + s.loc[w]).prod() - 1) for k, s in books.items()})
        out.append(row)
    return out


def main(run: Path, book_run: Path | None = None) -> dict:
    from alpha_research.signals.condition import _monthly, vol_match
    from knowledge.shared.eda.data import load_etf_panel, load_fred

    ev = json.loads((run / "condition_eval.json").read_text())
    st = run / "stages"
    g = pd.read_parquet(st / "05_portfolio" / "returns_gated.parquet")["value"]
    u = pd.read_parquet(st / "05_portfolio" / "returns_ungated.parquet")["value"]
    idx = g.index.intersection(u.index)
    g, u = g.loc[idx], u.loc[idx]
    ret = load_etf_panel(["SPY", "IEF"], clock="2025-09-30")["ret"].reindex(idx)
    spy = ret["SPY"].fillna(0.0)
    fred = load_fred(["DTB3"], clock="2025-09-30")["DTB3"]
    rf = (fred.reindex(idx.union(fred.index)).ffill().reindex(idx) / 100 / TD).fillna(
        0.0
    )

    bench = pd.read_parquet(st / "04_eval" / "crisis_benchmark.parquet")["value"]
    mb = _monthly(bench.reindex(idx).fillna(0.0))
    crisis = mb[mb <= mb.quantile(ev["crisis_months"]["quantile"])].index
    vm = vol_match(
        u, g, rf
    )  # the test's own matching: a = ungated, b = gated, at one volatility
    replay = paired(vm["b"], vm["a"], crisis)
    rec = ev["primary"]
    if (
        abs(replay["delta"] - rec["delta"]) > 1e-9
        or abs(replay["tstat"] - rec["tstat"]) > 1e-6
    ):
        raise SystemExit(
            f"replay {replay} does not match the recorded primary {rec}: stop, the reads would drift"
        )
    u_vol = rf + (g.std() / u.std()) * (
        u - rf
    )  # the ungated book at the gated book's volatility (= vm["a"])
    b_g = stats(g, rf, spy, crisis)["spy_beta"]
    b_u = stats(u, rf, spy, crisis)["spy_beta"]
    u_beta = rf + (b_g / b_u) * (
        u - rf
    )  # the ungated book at the gated book's full-sample SPY beta

    # Static SPY at the gated book's mean SPY weight over the window (IEF 0.4, the rest in cash): the gate's average
    # de-risking with no timing (the pre-check's read-only control). ev["gate"]["mean"] averages the SPY and IEF gates
    # (IEF's is 1), so the SPY weight is read from the weights stage. The static book and its 60/40 yardstick are both
    # built the same way (lake total returns, rebalanced on the first session of each month, cash at DTB3), so the
    # control compares like with like; the replica 60/40 is checked against the recorded ungated returns.
    w_g = pd.read_parquet(st / "03_scores" / "weights_gated.parquet")
    w_spy = float(w_g["SPY"].reindex(idx).mean())
    legs = ret[["SPY", "IEF"]].fillna(0.0)

    def fixed(w_s: float) -> pd.Series:
        parts = []
        for _, blk in legs.groupby(idx.to_period("M")):
            grow = (1 + blk).cumprod()
            cash = (1 + rf.loc[blk.index]).cumprod()
            v = w_s * grow["SPY"] + 0.4 * grow["IEF"] + (0.6 - w_s) * cash
            parts.append(v / v.shift(1).fillna(1.0) - 1)
        return pd.concat(parts)

    static, replica = fixed(w_spy), fixed(0.6)
    static_vm = rf + (g.std() / static.std()) * (
        static - rf
    )  # the static book at the gated book's volatility
    replica_at_static = rf + (static.std() / replica.std()) * (replica - rf)
    fidelity = {
        "daily_corr_with_recorded_ungated": float(replica.corr(u)),
        "ann_mean_minus_recorded_pct": float(100 * TD * (replica - u).mean()),
        "crisis_month_mean_replica": float(monthly(replica).reindex(crisis).mean()),
        "crisis_month_mean_recorded": float(monthly(u).reindex(crisis).mean()),
    }
    books = {
        "gated": g,
        "ungated_6040": u,
        "ungated_vol_matched": u_vol,
        "ungated_beta_matched": u_beta,
        "static_spy_at_mean_gate": static,
    }
    out = {
        "label": "derived from the recorded run's saved returns (display, not gating)",
        "run": run.name[:12],
        "window": [str(idx[0].date()), str(idx[-1].date())],
        "recorded_verdict": ev["verdict"],
        "recorded_primary": rec,
        "recorded_fdr": ev.get("fdr"),
        "recorded_checks": ev.get("checks"),
        "recorded_worst_5": ev["crisis_months"].get("worst_5"),
        "n_episodes": ev["crisis_months"].get("n_episodes"),
        "vol_match_k": ev.get("vol_match", {}).get("k"),
        "turnover_annual": ev.get("turnover_annual"),
        "sharpe_difference_test": ev.get("sharpe_difference_test"),
        "replayed_primary": replay,
        "n_crisis_months": int(len(crisis)),
        "crisis_months": [str(m.date()) for m in crisis],
        "books": {k: stats(v, rf, spy, crisis) for k, v in books.items()},
        "paired_crisis_months": {
            "gated_vs_vol_matched": paired(g, u_vol, crisis),
            "gated_vs_beta_matched": paired(g, u_beta, crisis),
            "gated_vs_ungated": paired(g, u, crisis),
            "static_vs_vol_matched_replica_6040": paired(
                static, replica_at_static, crisis
            ),
            "gated_vs_static_vol_matched": paired(g, static_vm, crisis),
        },
        "static_spy_weight": w_spy,
        "replica_6040_fidelity": fidelity,
        "crash_legs": crash_legs(spy, books),
        "train_end": str(TRAIN_END.date()),
    }
    for part in ("to_2021", "from_2022"):
        early = part == "to_2021"
        sl = (
            slice(None, TRAIN_END)
            if early
            else slice(TRAIN_END + pd.Timedelta(days=1), None)
        )
        cm = crisis[(crisis <= TRAIN_END) if early else (crisis > TRAIN_END)]
        out[f"paired_{part}"] = (
            paired(g.loc[sl], u_vol.loc[sl], cm) if len(cm) > 2 else {"n": int(len(cm))}
        )
        out[f"months_{part}"] = [str(m.date()) for m in cm]
    if book_run is not None:
        out["base_book"] = base_book_read(book_run, g, u, u_vol, static_vm, crisis, rf)
    (HERE / "reads.json").write_text(json.dumps(out, indent=1) + "\n")
    figure(books, out)
    (HERE / "reads.md").write_text(render(out))
    return out


def base_book_read(book_run: Path, g, u, u_vol, static_vm, crisis, rf) -> dict:
    """The gate's streams against the recorded base book's daily returns (observed, not tested)."""
    book = pd.read_parquet(book_run / "daily_returns.parquet")["returns"]
    common = book.index.intersection(g.index)
    b = book.loc[common]
    r = rf.loc[common]
    b_at_g = r + (g.loc[common].std() / b.std()) * (
        b - r
    )  # the book scaled to the gated book's volatility
    test_stream = (g - u_vol).loc[
        common
    ]  # what the test scored: gated minus the vol-matched 60/40
    timing = (g - static_vm).loc[
        common
    ]  # the gate's timing net of its average de-risking
    cm = crisis[(crisis >= common[0]) & (crisis <= common[-1])]
    return {
        "run": book_run.name,
        "window": [str(common[0].date()), str(common[-1].date())],
        "corr_daily_book_vs_test_stream": float(b.corr(test_stream)),
        "corr_daily_book_vs_timing": float(b.corr(timing)),
        "corr_monthly_book_vs_test_stream": float(
            monthly(b).corr(monthly(test_stream))
        ),
        "n_crisis_months": int(len(cm)),
        "crisis_month_mean_book": float(monthly(b).reindex(cm).mean()),
        "crisis_month_mean_test_stream": float(monthly(test_stream).reindex(cm).mean()),
        "book_vol": float(b.std() * np.sqrt(TD)),
        "crisis_month_mean_book_at_gated_vol": float(
            monthly(b_at_g).reindex(cm).mean()
        ),
        "crisis_month_mean_gated": float(monthly(g.loc[common]).reindex(cm).mean()),
        "crisis_month_mean_ungated_6040": float(
            monthly(u.loc[common]).reindex(cm).mean()
        ),
        "crisis_month_mean_ungated_vol_matched": float(
            monthly(u_vol.loc[common]).reindex(cm).mean()
        ),
        "corr_crisis_months_book_vs_test_stream": float(
            monthly(b).reindex(cm).corr(monthly(test_stream).reindex(cm))
        ),
    }


LABELS = {
    "gated": "gated 60/40",
    "ungated_6040": "60/40",
    "ungated_vol_matched": "60/40 at the gated vol",
    "ungated_beta_matched": "60/40 at the gated beta",
    "static_spy_at_mean_gate": "static SPY at the mean gate",
}
COLORS = {
    "gated": "#257de0",
    "ungated_6040": "#f47230",
    "ungated_vol_matched": "#00b894",
}  # dataviz slots 1-3
INK, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e3e3e3"


def figure(books: dict, out: dict) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.gridspec import GridSpec

    plt.rcParams.update(
        {
            "font.size": 9,
            "axes.edgecolor": GRID,
            "axes.labelcolor": MUTED,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "axes.titlecolor": INK,
        }
    )
    fig = plt.figure(figsize=(13, 6.6))
    gs = GridSpec(
        2,
        2,
        width_ratios=[2.3, 1],
        height_ratios=[2, 1],
        wspace=0.10,
        hspace=0.08,
        figure=fig,
    )
    ax0, ax1 = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[1, 0])
    ax1.sharex(ax0)
    after = (TRAIN_END + pd.Timedelta(days=1), pd.Timestamp(out["window"][1]))
    for k, col in COLORS.items():
        eq = (1 + books[k]).cumprod()
        ax0.plot(eq.index, eq.values, color=col, lw=1.6, label=LABELS[k])
        ax1.plot(eq.index, 100 * (eq / eq.cummax() - 1), color=col, lw=1.1)
        dy = {"gated": 7, "ungated_6040": 0, "ungated_vol_matched": -7}[
            k
        ]  # the two lower lines end close together
        short = {
            "gated": "gated",
            "ungated_6040": "60/40",
            "ungated_vol_matched": "vol-matched",
        }[k]
        ax0.annotate(
            f"{short}  {eq.iloc[-1]:.1f}x",
            xy=(eq.index[-1], eq.iloc[-1]),
            xytext=(6, dy),
            textcoords="offset points",
            va="center",
            fontsize=8,
            color=INK,
        )
        ax0.plot(eq.index[-1], eq.iloc[-1], "o", ms=4, color=col)
    for a in (ax0, ax1):
        a.axvspan(*after, color="#f2f2f2", zorder=0)
        a.grid(axis="y", color=GRID, lw=0.6)
        a.spines[["top", "right"]].set_visible(False)
    ax0.set_yscale("log")
    ax0.set_ylim(0.92, 7.4)
    ax0.set_yticks([1, 1.5, 2, 3, 4, 6])
    ax0.set_yticklabels(["1", "1.5", "2", "3", "4", "6"])
    ax0.set_ylabel("growth of 1 (log scale)")
    ax0.text(
        pd.Timestamp("2008-06-01"),
        6.6,
        "2003-05 to 2021-12: the EDA's look window (training)",
        fontsize=8,
        color=MUTED,
    )
    ax0.text(
        after[0] + pd.Timedelta(days=40),
        1.02,
        "2022-01 on:\nafter the look\nwindow",
        fontsize=8,
        color=MUTED,
    )
    ax0.legend(frameon=False, loc="upper left", fontsize=8)
    ax0.tick_params(labelbottom=False)
    ax0.set_xlim(
        pd.Timestamp(out["window"][0]),
        pd.Timestamp(out["window"][1]) + pd.Timedelta(days=1900),
    )
    ax1.set_xticks([pd.Timestamp(f"{y}-01-01") for y in range(2004, 2026, 4)])
    ax1.set_xticklabels([str(y) for y in range(2004, 2026, 4)])
    ax1.set_ylabel("drawdown, %")
    v = out["paired_crisis_months"]["gated_vs_vol_matched"]
    fig.suptitle(
        "Recorded condition test (one run, FAIL): trend gate on the SPY leg of a 60/40. "
        f"Crisis months at matched vol {100 * v['delta']:+.2f}%/month, t {v['tstat']:.2f}, "
        f"BH p {out['recorded_fdr']['bh_adjusted_p']:.3f}",
        x=0.01,
        ha="left",
        fontsize=10.5,
        color=INK,
    )

    axt = fig.add_subplot(gs[:, 1])
    axt.axis("off")
    bk = out["books"]
    keys = ["gated", "ungated_6040", "ungated_vol_matched"]

    def leg(
        peak_month: str,
    ) -> dict:  # the SPY crash leg whose peak falls in this month
        return next(
            lg for lg in out["crash_legs"] if lg["spy_peak"].startswith(peak_month)
        )

    rows = [
        ("Sharpe", lambda k: f"{bk[k]['sharpe']:.2f}"),
        ("vol", lambda k: f"{100 * bk[k]['vol']:.1f}%"),
        ("CAGR", lambda k: f"{100 * bk[k]['cagr']:.1f}%"),
        ("max drawdown", lambda k: f"{100 * bk[k]['max_drawdown']:.1f}%"),
        ("Calmar", lambda k: f"{bk[k]['calmar']:.2f}"),
        ("crisis-month mean", lambda k: f"{100 * bk[k]['crisis_month_mean']:.2f}%"),
        ("monthly skew", lambda k: f"{bk[k]['skew_monthly']:.2f}"),
        ("SPY beta", lambda k: f"{bk[k]['spy_beta']:.2f}"),
        ("leg: GFC 2007-09", lambda k: f"{100 * leg('2007-10')[k]:+.1f}%"),
        ("leg: Feb 2018", lambda k: f"{100 * leg('2018-01')[k]:+.1f}%"),
        ("leg: Q4 2018", lambda k: f"{100 * leg('2018-09')[k]:+.1f}%"),
        ("leg: Covid 2020", lambda k: f"{100 * leg('2020-02')[k]:+.1f}%"),
        ("leg: 2022", lambda k: f"{100 * leg('2022-01')[k]:+.1f}%"),
        ("leg: 2025", lambda k: f"{100 * leg('2025-02')[k]:+.1f}%"),
    ]
    cell = [[f(k) for k in keys] for _, f in rows]
    tb = axt.table(
        cellText=cell,
        rowLabels=[r for r, _ in rows],
        colLabels=["gated", "60/40", "60/40 at\ngated vol"],
        loc="upper center",
        cellLoc="right",
        rowLoc="left",
        bbox=[0.30, 0.18, 0.70, 0.78],
    )
    tb.auto_set_font_size(False)
    tb.set_fontsize(8.5)
    for (r, c), cl in tb.get_celld().items():
        cl.set_edgecolor(GRID)
        cl.set_linewidth(0.5)
        if r == 0:
            cl.set_text_props(color=INK, weight="bold")
            cl.set_height(cl.get_height() * 1.6)
    axt.text(
        0.30,
        0.985,
        f"Window {out['window'][0]} to {out['window'][1]}",
        fontsize=8.5,
        color=INK,
        transform=axt.transAxes,
    )
    axt.text(
        0.0,
        0.02,
        "All series from the recorded run's saved daily returns; the 60/40 at the gated\n"
        "book's vol (k 0.456) is the verdict's yardstick. Crash legs: SPY peak to trough,\n"
        "10% or deeper. Crisis months: the 27 worst 60/40 months. Shaded: after the EDA's\n"
        "look window (the descriptive panels read it, no predictive look did).",
        fontsize=7.5,
        color=MUTED,
        transform=axt.transAxes,
    )
    fig.savefig(HERE / "curves.png", dpi=120, bbox_inches="tight")
    plt.close(fig)


def _p(x: float, nd: int = 2) -> str:
    return f"{100 * x:+.{nd}f}%"


def render(o: dict) -> str:
    pc, bk, f = o["paired_crisis_months"], o["books"], o["recorded_fdr"]
    lines = [
        "<!-- generated by reads_g105.py from the recorded run; do not edit by hand -->",
        f"# Reads of the recorded condition test `cond_trend_gate_6040_equity_leg` (spec `{o['run']}`)",
        "",
        "Display reads, derived from the recorded run's saved daily returns, weights and crisis benchmark plus the lake's",
        "SPY, IEF and DTB3 for the same dates. **The verdict is the recorded one; nothing here gates, and nothing here is",
        "a trial.** The reads were named in the lead's G105 brief before the run.",
        "",
        "![gated vs ungated 60/40](curves.png)",
        "",
        "## Recorded verdict",
        "",
        "| item | value |",
        "|---|---|",
        f"| window | {o['window'][0]} to {o['window'][1]} |",
        f"| primary | gated minus the 60/40 de-levered to the same vol (k {o['vol_match_k']:.3f}), mean over the "
        f"{o['n_crisis_months']} worst 60/40 months ({o['n_episodes']} episodes): **{_p(o['recorded_primary']['delta'])}"
        " a month** |",
        f"| one-sided paired t, p | {o['recorded_primary']['tstat']:.2f}, {o['recorded_primary']['p_one_sided']:.3f} |",
        f"| BH-adjusted p (balanced_6040 family, {f['n_family_specs']} specs: {f['n_ledger_specs']} recorded + "
        f"{f['n_declared_padding']} declared) | {f['bh_adjusted_p']:.3f} against the line "
        f"{o['recorded_checks']['fdr']['threshold']} |",
        f"| verdict | **{o['recorded_verdict']}** |",
        f"| replay from the saved returns | {_p(o['replayed_primary']['delta'])}, t {o['replayed_primary']['tstat']:.2f}"
        " (equal to the recorded primary) |",
        f"| Sharpe difference at matched vol (HAC t) | t {o['sharpe_difference_test']['tstat']:.2f} |",
        f"| turnover of the gated book | {o['turnover_annual']['gated']:.2f} a year (one-way, the test's measure) |",
        "",
        f"## Five comparisons over the same {o['n_crisis_months']} crisis months",
        "",
        "| comparison | difference a month | paired t | what it asks |",
        "|---|---|---|---|",
        f"| gated vs 60/40 at the gated vol (**the verdict**) | {_p(pc['gated_vs_vol_matched']['delta'])} | "
        f"{pc['gated_vs_vol_matched']['tstat']:.2f} | does the gate beat holding less 60/40 at the same risk? |",
        f"| gated vs 60/40 at the gated SPY beta ({bk['gated']['spy_beta']:.2f}) | "
        f"{_p(pc['gated_vs_beta_matched']['delta'])} | {pc['gated_vs_beta_matched']['tstat']:.2f} | does it beat a "
        "60/40 with the same full-sample equity beta? |",
        f"| gated vs 60/40 as held | {_p(pc['gated_vs_ungated']['delta'])} | {pc['gated_vs_ungated']['tstat']:.2f} | "
        "the raw difference, mostly less exposure |",
        f"| static SPY {o['static_spy_weight']:.3f} + IEF 0.4 vs a replica 60/40 at its vol | "
        f"{_p(pc['static_vs_vol_matched_replica_6040']['delta'])} | "
        f"{pc['static_vs_vol_matched_replica_6040']['tstat']:.2f} | does the gate's average de-risking alone help? |",
        f"| gated vs that static book at the gated vol | {_p(pc['gated_vs_static_vol_matched']['delta'])} | "
        f"{pc['gated_vs_static_vol_matched']['tstat']:.2f} | the timing part (observed, not tested) |",
        "",
        "The t values are the unadjusted paired t over the 27 months; only the first row is the pre-registered test.",
        "",
        "## Books over the window",
        "",
        "| book | Sharpe | vol | CAGR | max drawdown | Calmar | excess Calmar | monthly skew | SPY beta | tail beta |"
        " crisis-month mean |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for k, s in bk.items():
        lines.append(
            f"| {LABELS[k]} | {s['sharpe']:.2f} | {100 * s['vol']:.1f}% | {100 * s['cagr']:.2f}% | "
            f"{100 * s['max_drawdown']:.1f}% | {s['calmar']:.2f} | {s['calmar_excess']:.2f} | {s['skew_monthly']:.2f} | "
            f"{s['spy_beta']:.2f} | {s['tail_beta']:.2f} | {_p(s['crisis_month_mean'])} |"
        )
    lines += [
        "",
        "Tail beta: slope of the book's monthly return on SPY's in SPY's worst 10% of months. Excess Calmar: excess "
        "return over cash divided by the max drawdown.",
        "",
        "## SPY crash legs (peak to trough, 10% or deeper; a leg ends at a new SPY high)",
        "",
        "| SPY peak to trough | SPY | gated | 60/40 | 60/40 at gated vol | 60/40 at gated beta | static |",
        "|---|---|---|---|---|---|---|",
    ]
    for lg in o["crash_legs"]:
        lines.append(
            f"| {lg['spy_peak']} to {lg['spy_trough']} | {_p(lg['spy'], 1)} | {_p(lg['gated'], 1)} | "
            f"{_p(lg['ungated_6040'], 1)} | {_p(lg['ungated_vol_matched'], 1)} | {_p(lg['ungated_beta_matched'], 1)} | "
            f"{_p(lg['static_spy_at_mean_gate'], 1)} |"
        )
    a, b = o["paired_to_2021"], o["paired_from_2022"]
    fid = o["replica_6040_fidelity"]
    lines += [
        "",
        "2010 and 2011 sit inside the 2007 to 2012 underwater stretch of SPY's total return, so they are not separate "
        "legs here.",
        "",
        "## Inside and after the EDA's look window (descriptive split, same yardstick)",
        "",
        "| part | crisis months | gated vs 60/40 at the gated vol | paired t |",
        "|---|---|---|---|",
        f"| 2003-05 to 2021-12 (look window) | {a['n']} | {_p(a['delta'])} | {a['tstat']:.2f} |",
        f"| 2022-01 to 2025-09 (after it) | {b['n']} | {_p(b['delta'])} | {b['tstat']:.2f} |",
        "",
        "## Static control: how it is built",
        "",
        f"SPY at the gated book's mean SPY weight over the window ({o['static_spy_weight']:.3f}; the run's `gate.mean` "
        "of 0.753 averages the SPY gate with IEF's, which is 1), IEF 0.4, the rest in cash at DTB3, rebalanced on the "
        "first session of each month from the lake's total returns. Its yardstick is a 60/40 built the same way, "
        f"which tracks the recorded ungated book with a daily correlation of {fid['daily_corr_with_recorded_ungated']:.4f}"
        f" ({fid['ann_mean_minus_recorded_pct']:+.2f} points a year; crisis-month mean "
        f"{_p(fid['crisis_month_mean_replica'])} against {_p(fid['crisis_month_mean_recorded'])}). The pre-check's own "
        "read of the same control (gate mean 0.49, its construction) was -0.08% a month, t -0.74: same sign, smaller.",
        "",
    ]
    if "base_book" in o:
        bb = o["base_book"]
        lines += [
            f"## Against the recorded base book (pool run `{bb['run']}`, observed, not tested)",
            "",
            f"Common window {bb['window'][0]} to {bb['window'][1]}, {bb['n_crisis_months']} of the crisis months.",
            "",
            "| read | value |",
            "|---|---|",
            f"| daily correlation, book vs the test's stream (gated minus 60/40 at the gated vol) | "
            f"{bb['corr_daily_book_vs_test_stream']:.2f} |",
            f"| monthly correlation, same pair | {bb['corr_monthly_book_vs_test_stream']:.2f} |",
            f"| daily correlation, book vs the timing stream (gated minus static at the gated vol) | "
            f"{bb['corr_daily_book_vs_timing']:.2f} |",
            f"| crisis-month mean: base book as recorded (vol {100 * bb['book_vol']:.1f}%) / scaled to the gated "
            f"book's vol | {_p(bb['crisis_month_mean_book'])} / {_p(bb['crisis_month_mean_book_at_gated_vol'])} |",
            f"| crisis-month mean: the test's stream | {_p(bb['crisis_month_mean_test_stream'])} |",
            f"| crisis-month mean, same months: gated / 60/40 / 60/40 at the gated vol | "
            f"{_p(bb['crisis_month_mean_gated'])} / {_p(bb['crisis_month_mean_ungated_6040'])} / "
            f"{_p(bb['crisis_month_mean_ungated_vol_matched'])} |",
            f"| correlation over those crisis months | {bb['corr_crisis_months_book_vs_test_stream']:.2f} |",
            "",
        ]
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, type=Path)
    ap.add_argument("--book-run", type=Path, default=None)
    args = ap.parse_args()
    o = main(args.run, args.book_run)
    print(
        json.dumps(
            {
                k: o[k]
                for k in (
                    "recorded_verdict",
                    "recorded_primary",
                    "paired_crisis_months",
                )
            },
            indent=1,
        )
    )
