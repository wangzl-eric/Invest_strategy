"""G109: recorded strategies with saved daily returns, re-read on the owner's two scales.

2026-12-12: written by Claude (researcher afml-etf-meta, goal G109; team REPORT_STYLE "Two common scales").
A re-read of recorded runs: no model is re-run, no parameter is new, nothing here is a trial.
Streams, each cut at 2025-09-30 (DX42):
- pool runs (data/backtest_runs, daily net returns as saved): rp_trend_book_v1 d8cba4eb (the pool's latest
  run, gross up to 1.5) and cc1feaca (the declared gross-1.0 variant); sector_rotation_v1 0f63c0e1 (the
  pool's latest run); vol_conditioned_reversal_v1 20d2ae78 (the newest recorded run; no pool entry);
- G55 (data/ml_deliverables/g55, the walk-forward out-of-sample days 2006-2021; the `__total` column is the
  daily book return, `__gross` and `__net` are exposures): the primary
  (tsmom) and its four model gates for each label (cash, drift). G52, G59 and G63 saved no daily strategy
  returns (their folders hold model fits, calendars and event files), so they are not here;
- baselines over each stream's own days: SPY and a 60/40 (SPY 60%, IEF 40%, month-end rebalance), total
  return, no costs.
Two scales: a stream r with cash c becomes c + k (r - c).
- same volatility: k makes the excess return's volatility 10% a year;
- same max drawdown: k makes the stream's historical max drawdown 10% (bisection).
Excess return a year: CAGR of the scaled stream minus CAGR of cash over the same days. Calmar: CAGR of the
scaled stream over its max drawdown. Cash: FRED DTB3, point in time.

Usage (repo root, inside a worktree of this repo):
    python knowledge/studies/2026-12-12_two_scales_reread/two_scales.py
writes data/streams.csv.gz, data/two_scales.json, two_scales_table.md and two_scales.png
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from knowledge.shared.eda import data as D  # noqa: E402

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
CUT = pd.Timestamp("2025-09-30")
TRAIN_END = pd.Timestamp("2021-12-31")
POOL_RUNS = {
    "rp_trend_book_v1, gross up to 1.5 (current manifest)": (
        "d8cba4eb",
        "the pool's latest run",
    ),
    "rp_trend_book_v1, gross up to 1.0 (declared variant)": (
        "cc1feaca",
        "recorded run",
    ),
    "sector_rotation_v1": ("0f63c0e1", "the pool's latest run"),
    "vol_conditioned_reversal_v1": ("20d2ae78", "newest recorded run; no pool entry"),
}
G55_MODELS = {
    "m1_logistic": "M1 logistic",
    "m1m2_logistic": "M1+M2 logistic",
    "m1_hgb": "M1 HGB",
    "m1m2_hgb": "M1+M2 HGB",
}
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=HERE, capture_output=True, text=True, check=True
    ).stdout


def _main_checkout() -> Path:
    common = Path(_git("rev-parse", "--git-common-dir").strip())
    return (common if common.is_absolute() else (HERE / common).resolve()).parent


def _g55_dir() -> Path | None:
    for line in _git("worktree", "list", "--porcelain").splitlines():
        if line.startswith("worktree "):
            p = Path(line[9:]) / "data" / "ml_deliverables" / "g55"
            if (p / "l_cash" / "daily.csv.gz").exists():
                return p
    return None


def load_streams() -> tuple[dict[str, pd.Series], dict[str, str]]:
    runs = _main_checkout() / "data" / "backtest_runs"
    out, src = {}, {}
    for name, (rid, why) in POOL_RUNS.items():
        out[name] = pd.read_parquet(runs / rid / "daily_returns.parquet").iloc[:, 0]
        src[name] = f"run {rid} ({why}), net"
    g55 = _g55_dir()
    for lab in ("cash", "drift"):
        f = pd.read_csv(
            g55 / f"l_{lab}" / "daily.csv.gz", parse_dates=["date"]
        ).set_index("date")
        if lab == "cash":
            out["G55 primary: tsmom at full size"] = f["tsmom__total"]
            src[
                "G55 primary: tsmom at full size"
            ] = "G55 daily file (l_cash), book return"
        for col, nm in G55_MODELS.items():
            key = f"G55 {lab} label: {nm}"
            out[key] = f[f"{col}__total"]
            src[key] = f"G55 daily file (l_{lab}), book return"
    out = {k: v.dropna().sort_index().loc[:CUT] for k, v in out.items()}
    return out, src


def baselines() -> pd.DataFrame:
    ret = D.load_etf_panel(["SPY", "IEF"], start="1998-01-01", clock=CUT)["ret"][
        ["SPY", "IEF"]
    ].dropna()
    lv = (1 + ret).cumprod()
    per = lv.index.to_period("M")
    base = lv.groupby(per).last().shift(1).reindex(per)
    base.index = lv.index
    growth = 0.6 * lv["SPY"] / base["SPY"] + 0.4 * lv["IEF"] / base["IEF"]
    m_ret = growth.groupby(per).last() - 1
    v_prev = (1 + m_ret).cumprod().shift(1).fillna(1.0).reindex(per)
    v_prev.index = lv.index
    s6040 = (v_prev * growth).dropna().pct_change()
    return pd.DataFrame({"60/40": s6040, "SPY": ret["SPY"]}).loc[:CUT]


def scaled(r: pd.Series, c: pd.Series, k: float) -> pd.Series:
    return c + k * (r - c)


def cagr(r: pd.Series) -> float:
    return float(np.prod(1 + r.values) ** (252 / len(r)) - 1)


def mdd(r: pd.Series) -> float:
    v = np.concatenate([[1.0], np.cumprod(1 + r.values)])
    return float((v / np.maximum.accumulate(v) - 1).min())


def k_for_dd(r: pd.Series, c: pd.Series, target: float = 0.10) -> float:
    lo, hi = 1e-3, 50.0
    for _ in range(70):
        mid = (lo + hi) / 2
        if -mdd(scaled(r, c, mid)) > target:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def read(r: pd.Series, cash: pd.Series, spy: pd.Series) -> dict:
    r = r.dropna()
    c = cash.reindex(r.index).ffill().fillna(0.0)
    x = r - c
    kv = 0.10 / (x.std() * np.sqrt(252))
    kd = k_for_dd(r, c)
    rv, rd = scaled(r, c, kv), scaled(r, c, kd)
    s = spy.reindex(r.index)
    ok = s.notna()
    cash_cagr = cagr(c)
    return {
        "from": str(r.index[0].date()),
        "to": str(r.index[-1].date()),
        "days": int(len(r)),
        "vol": round(float(x.std() * np.sqrt(252)), 4),
        "sharpe": round(float(x.mean() / x.std() * np.sqrt(252)), 2),
        "spy_beta": round(float(np.polyfit(s[ok].values, r[ok].values, 1)[0]), 2),
        "vol10_k": round(float(kv), 2),
        "vol10_excess": round(cagr(rv) - cash_cagr, 4),
        "vol10_maxdd": round(mdd(rv), 4),
        "vol10_calmar": round(cagr(rv) / abs(mdd(rv)), 2),
        "dd10_k": round(float(kd), 2),
        "dd10_excess": round(cagr(rd) - cash_cagr, 4),
    }


def pct(x: float) -> str:
    return f"{100 * x:+.1f}%"


def table(rows: dict, src: dict) -> str:
    head = (
        "| Stream | Source | Days | Sharpe | SPY beta | 10% vol: k | excess/yr | max DD | Calmar "
        "| 10% max DD: k | excess/yr | same days, 10% max DD: 60/40 | SPY |\n"
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|\n"
    )
    lines = []
    for name, v in rows.items():
        b = v.get("same_days", {})
        lev = " (leverage)" if v["dd10_k"] > 1 else ""
        lines.append(
            f"| {name} | {src.get(name, 'baseline, no costs')} | {v['from']} to {v['to']} | {v['sharpe']:.2f} "
            f"| {v['spy_beta']:.2f} | {v['vol10_k']:.2f} | {pct(v['vol10_excess'])} | {pct(v['vol10_maxdd'])} "
            f"| {v['vol10_calmar']:.2f} | {v['dd10_k']:.2f}{lev} | {pct(v['dd10_excess'])} "
            f"| {pct(b['60/40']) if b else '—'} | {pct(b['SPY']) if b else '—'} |"
        )
    return head + "\n".join(lines) + "\n"


def _style(ax):
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(INK2)
    ax.tick_params(colors=INK2, labelsize=7.5)


def figure(streams: dict, base: pd.DataFrame, cash: pd.Series, rows: dict) -> None:
    left = [k for k in streams if not k.startswith("G55")]
    right = ["G55 primary: tsmom at full size"] + [
        f"G55 cash label: {nm}" for nm in G55_MODELS.values()
    ]
    fig, ax = plt.subplots(
        2, 2, figsize=(13, 7.4), sharex="col", gridspec_kw={"height_ratios": [2, 1]}
    )
    for col, keys, title in (
        (0, left, "Pool runs (re-read of recorded runs), at 10% volatility"),
        (
            1,
            right,
            "G55 ML, cash label (walk-forward out-of-sample, 2006-2021), at 10% volatility",
        ),
    ):
        lo = min(streams[k].index[0] for k in keys)
        hi = max(streams[k].index[-1] for k in keys)
        named = [(k, streams[k], SERIES[i], "-") for i, k in enumerate(keys)]
        named += [
            ("60/40", base["60/40"].loc[lo:hi], INK2, "--"),
            ("SPY", base["SPY"].loc[lo:hi], INK, ":"),
        ]
        for k, r, color, ls in named:
            r = r.dropna()
            c = cash.reindex(r.index).ffill().fillna(0.0)
            kv = (
                rows[k]["vol10_k"]
                if k in rows
                else 0.10 / ((r - c).std() * np.sqrt(252))
            )
            v = (1 + scaled(r, c, kv)).cumprod()
            ax[0, col].plot(v.index, v.values, color=color, ls=ls, lw=1.3, label=k)
            ax[1, col].plot(
                v.index, (v / v.cummax() - 1).values * 100, color=color, ls=ls, lw=1.1
            )
        ax[0, col].set_title(title, color=INK, fontsize=9, loc="left")
        ax[0, col].legend(fontsize=7, frameon=False, loc="upper left")
        ax[0, col].set_ylabel("growth of 1", color=INK2, fontsize=8)
        ax[1, col].set_ylabel("drawdown, %", color=INK2, fontsize=8)
        for a in ax[:, col]:
            _style(a)
    for a in ax[:, 0]:
        a.axvline(TRAIN_END, color=INK2, lw=0.9, ls="--")
    ax[0, 0].text(
        TRAIN_END,
        ax[0, 0].get_ylim()[1],
        " train | out of sample ",
        color=INK2,
        fontsize=7,
        va="top",
        ha="center",
    )
    fig.tight_layout()
    fig.savefig(HERE / "two_scales.png", dpi=140)
    plt.close(fig)


def main() -> int:
    streams, src = load_streams()
    base = baselines()
    cash = D.load_fred(["DTB3"], start="1998-01-01", clock=CUT)["DTB3"] / 100 / 252
    spy = base["SPY"]
    rows = {}
    for k, r in streams.items():
        v = read(r, cash, spy)
        v["same_days"] = {
            b: read(base[b].reindex(r.index).dropna(), cash, spy)["dd10_excess"]
            for b in ("60/40", "SPY")
        }
        rows[k] = v
    lo = min(s.index[0] for s in streams.values())
    for b in ("60/40", "SPY"):
        rows[f"{b} (baseline)"] = read(base[b].loc[lo:].dropna(), cash, spy)
        rows[b] = rows[f"{b} (baseline)"]
    wide = (
        pd.DataFrame(streams)
        .join(base, how="outer")
        .join(cash.rename("cash_daily"), how="left")
        .loc[:CUT]
    )
    wide.to_csv(
        DATA / "streams.csv.gz",
        float_format="%.8f",
        compression={"method": "gzip", "mtime": 0},
    )
    shown = {k: v for k, v in rows.items() if k not in ("60/40", "SPY")}
    (DATA / "two_scales.json").write_text(
        json.dumps({"sources": src, "rows": shown}, indent=1) + "\n"
    )
    (HERE / "two_scales_table.md").write_text(table(shown, src))
    figure(streams, base, cash, rows)
    print(table(shown, src))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
