# 2026-12-12: created by researcher ml-lit-basis (lead goal G101, theme base-book, DX107). Re-read of two recorded
# review runs of rp_trend_book_v1 (pool runs d8cba4eb = spec v1, gross 1.5; cc1feaca = spec v2, gross 1.0).
# No new trial: it reads the saved daily returns of those runs and the lake's SPY, IEF and DTB3 for the same dates.
# 2026-12-12: G101 follow-up: the recorded walk-forward split, and the Sharpe-difference test behind the owner note.
"""Re-read of a recorded run: rp_trend_book_v1 against 60/40 on the owner's four measures (DX107/DX108).

    PYTHONPATH=. python alpha_research/research/strategies/base_book_v1/reread/reread_rp_trend_book.py \
        --runs-dir <data/backtest_runs of the main checkout>

Writes reread.json beside this file. Every number in it is a re-read of a recorded run.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RUNS = {"d8cba4eb": "spec v1 (gross 1.5)", "cc1feaca": "spec v2 (gross 1.0)"}
TD = 252
DD_LINES = {
    "0%": 0.10,
    "20%": 0.08,
    "33%": 0.067,
}  # owner's 10% max drawdown (DX108) with margins 0, 20, 33%
CRASH_DEPTH = -0.10


def max_dd(r: pd.Series) -> float:
    eq = (1 + r).cumprod()
    return float((eq / eq.cummax() - 1).min())


def stats(r: pd.Series, rf: pd.Series, spy: pd.Series) -> dict:
    ex = r - rf
    eq = (1 + r).cumprod()
    years = len(r) / TD
    cagr = float(eq.iloc[-1] ** (1 / years) - 1)
    mdd = max_dd(r)
    m = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    sx = spy - rf
    beta = float(np.cov(ex, sx)[0, 1] / np.var(sx, ddof=1))
    return {
        "vol": float(r.std() * np.sqrt(TD)),
        "sharpe": float(ex.mean() / ex.std() * np.sqrt(TD)),
        "excess_return_ann": float(ex.mean() * TD),
        "cagr": cagr,
        "max_drawdown": mdd,
        "calmar": float(cagr / abs(mdd)) if mdd < 0 else None,
        "calmar_excess": float(ex.mean() * TD / abs(mdd)) if mdd < 0 else None,
        "skew_daily": float(ex.skew()),
        "skew_monthly": float(m.skew()),
        "worst_month": float(m.min()),
        "spy_beta": beta,
    }


def scaled(r: pd.Series, rf: pd.Series, k: float) -> pd.Series:
    """Excess return scaled by k, financed (or parked) at the cash rate: rf + k (r - rf)."""
    return rf + k * (r - rf)


def scale_for(r: pd.Series, rf: pd.Series, target: float) -> float:
    lo, hi = 0.01, 20.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if abs(max_dd(scaled(r, rf, mid))) > target:
            hi = mid
        else:
            lo = mid
    return lo


def catalogue(tr: pd.Series, depth: float = CRASH_DEPTH) -> list:
    rows, peak_d, peak_v, trough_d, trough_v, in_dd = (
        [],
        tr.index[0],
        tr.iloc[0],
        None,
        None,
        False,
    )
    for d, v in tr.items():
        if v >= peak_v:
            if in_dd:
                rows.append((peak_d, trough_d, trough_v / peak_v - 1))
            peak_d, peak_v, in_dd, trough_d, trough_v = d, v, False, None, None
        else:
            if not in_dd or v < trough_v:
                trough_d, trough_v = d, v
            in_dd = True
    if in_dd:
        rows.append((peak_d, trough_d, trough_v / peak_v - 1))
    return [r for r in rows if r[2] <= depth]


BOOT_PATHS, BOOT_BLOCK, BOOT_SEED, BOOT_VOL = 10_000, 63, 20261212, 0.03
LEVELS = (0.50, 0.80, 0.95)


def _maxdd_paths(paths: np.ndarray) -> np.ndarray:
    """Max drawdown (positive) of each row of simple returns."""
    eq = np.cumprod(1.0 + paths, axis=1)
    return 1.0 - (eq / np.maximum.accumulate(eq, axis=1)).min(axis=1)


def _sb_index(rng: np.random.Generator, m: int, n: int) -> np.ndarray:
    """m stationary-bootstrap paths of n dates: blocks of geometric length, mean BOOT_BLOCK."""
    idx = np.empty((m, n), dtype=np.int64)
    idx[:, 0] = rng.integers(0, n, m)
    new = rng.random((m, n)) < 1.0 / BOOT_BLOCK
    jump = rng.integers(0, n, (m, n))
    for t in range(1, n):
        idx[:, t] = np.where(new[:, t], jump[:, t], (idx[:, t - 1] + 1) % n)
    return idx


def stationary_bootstrap_rho(
    r: pd.Series, rf: pd.Series, seed: int = BOOT_SEED
) -> dict:
    """Max drawdown / vol of rf + k (r - rf) at a 3% vol, on stationary-bootstrap paths.

    Politis-Romano (1994) stationary bootstrap: blocks of geometric length, mean
    BOOT_BLOCK sessions, dates resampled jointly for the book and the cash rate; each
    path has the history's length. rho = max drawdown / annual vol; the target vol that
    holds the q-quantile drawdown to 10% is 0.10 / rho_q.
    """
    ex = (r - rf).values
    cash = rf.values
    n = len(ex)
    k = BOOT_VOL / (ex.std() * np.sqrt(TD))
    rng = np.random.default_rng(seed)
    rhos = []
    for _ in range(BOOT_PATHS // 500):
        idx = _sb_index(rng, 500, n)
        paths = cash[idx] + k * ex[idx]
        rhos.append(_maxdd_paths(paths) / BOOT_VOL)
    rho = np.concatenate(rhos)
    hist = abs(max_dd(rf + k * (r - rf))) / BOOT_VOL
    out = {
        "rho_hist": float(hist),
        "paths": BOOT_PATHS,
        "mean_block": BOOT_BLOCK,
        "seed": seed,
    }
    for q in LEVELS:
        rq = float(np.quantile(rho, q))
        out[f"rho_q{int(q * 100)}"] = rq
        out[f"target_vol_q{int(q * 100)}"] = 0.10 / rq
        out[f"margin_q{int(q * 100)}"] = 1.0 - hist / rq
    return out


def gaussian_rho(sharpe: float, n: int, seed: int = BOOT_SEED) -> dict:
    """The same ratio for i.i.d. normal daily returns at a given annual Sharpe (no fat tails)."""
    rng = np.random.default_rng(seed)
    sd = BOOT_VOL / np.sqrt(TD)
    rhos = []
    for _ in range(BOOT_PATHS // 1000):
        paths = rng.normal(sharpe * BOOT_VOL / TD, sd, (1000, n))
        rhos.append(_maxdd_paths(paths) / BOOT_VOL)
    rho = np.concatenate(rhos)
    return {f"rho_q{int(q * 100)}": float(np.quantile(rho, q)) for q in LEVELS}


def _memmel(x1: np.ndarray, x2: np.ndarray, per_year: int) -> dict:
    """Memmel (2003): Jobson-Korkie test of a Sharpe difference with the corrected variance."""
    n = len(x1)
    s1, s2 = x1.mean() / x1.std(ddof=1), x2.mean() / x2.std(ddof=1)
    rho = float(np.corrcoef(x1, x2)[0, 1])
    var = (2 - 2 * rho + 0.5 * (s1**2 + s2**2 - 2 * s1 * s2 * rho**2)) / n
    se = float(np.sqrt(var * per_year))
    diff = float((s1 - s2) * np.sqrt(per_year))
    return {"diff": diff, "se": se, "t": diff / se, "corr": rho, "n": n}


def sharpe_difference(
    r1: pd.Series, r2: pd.Series, rf: pd.Series, seed: int = BOOT_SEED
) -> dict:
    """Annual Sharpe of r1 minus r2 (excess of cash), with three standard errors.

    Memmel (2003) on daily and on monthly excess returns (normal returns assumed), and the
    spread of the difference over stationary-bootstrap paths that draw the same dates for
    both books, which keeps fat tails, serial dependence and the books' co-movement.
    """
    x1, x2 = (r1 - rf).values, (r2 - rf).values

    def monthly(s: pd.Series) -> pd.Series:
        return (1 + s).groupby(s.index.to_period("M")).prod() - 1

    m1, m2, mf = monthly(r1), monthly(r2), monthly(rf)
    out = {
        "daily_memmel": _memmel(x1, x2, TD),
        "monthly_memmel": _memmel((m1 - mf).values, (m2 - mf).values, 12),
    }
    rng = np.random.default_rng(seed)
    diffs = []
    for _ in range(BOOT_PATHS // 500):
        idx = _sb_index(rng, 500, len(x1))
        a, c = x1[idx], x2[idx]
        sa = a.mean(axis=1) / a.std(axis=1, ddof=1)
        sc = c.mean(axis=1) / c.std(axis=1, ddof=1)
        diffs.append((sa - sc) * np.sqrt(TD))
    d = np.concatenate(diffs)
    out["bootstrap"] = {
        "se": float(d.std(ddof=1)),
        "paths": BOOT_PATHS,
        "mean_block": BOOT_BLOCK,
        "seed": seed,
    }
    return out


def main(runs_dir: Path) -> dict:
    from knowledge.shared.eda.data import load_etf_panel, load_fred

    panel = load_etf_panel(["SPY", "IEF"], clock="2025-09-30")
    ret = panel["ret"]
    fred = load_fred(["DTB3"], clock="2025-09-30")
    out = {"label": "re-read of a recorded run", "runs": {}}
    for run, desc in RUNS.items():
        book = pd.read_parquet(runs_dir / run / "daily_returns.parquet")["returns"]
        idx = book.index.intersection(ret.dropna().index)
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
        bk = stats(book, rf, spy)
        beta_hold = rf + bk["spy_beta"] * (spy - rf)
        res = {
            "description": desc,
            "window": [str(idx[0].date()), str(idx[-1].date())],
            "sessions": int(len(idx)),
            "book": bk,
            "sixty_forty": stats(b6040, rf, spy),
            "spy_hold_at_book_beta": stats(beta_hold, rf, spy),
            "scale_to_drawdown": {},
            "crash_legs": [],
        }
        for name, line in DD_LINES.items():
            row = {}
            for label, series in (("book", book), ("sixty_forty", b6040)):
                k = scale_for(series, rf, line)
                s = scaled(series, rf, k)
                st = stats(s, rf, spy)
                row[label] = {
                    "k": k,
                    "vol": st["vol"],
                    "excess_return_ann": st["excess_return_ann"],
                    "cagr": st["cagr"],
                    "max_drawdown": st["max_drawdown"],
                }
            row["cash_cagr"] = float((1 + rf).prod() ** (TD / len(rf)) - 1)
            res["scale_to_drawdown"][f"maxdd_{line:.3f}_margin_{name}"] = row
        kv = res["sixty_forty"]["vol"] / bk["vol"]
        vm = stats(scaled(book, rf, kv), rf, spy)
        res["book_at_6040_vol"] = {
            "k": kv,
            **{
                x: vm[x]
                for x in ("vol", "excess_return_ann", "max_drawdown", "calmar_excess")
            },
        }
        k10 = {
            lab: res["scale_to_drawdown"]["maxdd_0.100_margin_0%"][lab]["k"]
            for lab in ("book", "sixty_forty")
        }
        s10 = {
            "book": scaled(book, rf, k10["book"]),
            "sixty_forty": scaled(b6040, rf, k10["sixty_forty"]),
        }
        res["bootstrap"] = {
            "book": stationary_bootstrap_rho(book, rf),
            "sixty_forty": stationary_bootstrap_rho(b6040, rf),
        }
        tr = (1 + spy).cumprod()
        for p, t, depth in catalogue(tr):
            w = slice(p + pd.Timedelta(days=1), t)
            res["crash_legs"].append(
                {
                    "spy_peak": str(p.date()),
                    "spy_trough": str(t.date()),
                    "spy": float(depth),
                    "sixty_forty": float((1 + b6040.loc[w]).prod() - 1),
                    "book": float((1 + book.loc[w]).prod() - 1),
                    "book_at_10pct_dd": float((1 + s10["book"].loc[w]).prod() - 1),
                    "sixty_forty_at_10pct_dd": float(
                        (1 + s10["sixty_forty"].loc[w]).prod() - 1
                    ),
                }
            )
        mb = (1 + b6040).groupby(b6040.index.to_period("M")).prod() - 1
        bb = (1 + book).groupby(book.index.to_period("M")).prod() - 1
        worst = mb.nsmallest(int(round(len(mb) * 0.10)))
        res["sixty_forty_worst_decile_months"] = {
            "n": int(len(worst)),
            "sixty_forty_mean": float(worst.mean()),
            "book_mean": float(bb.reindex(worst.index).mean()),
        }
        res["sharpe_difference_vs_6040"] = sharpe_difference(book, b6040, rf)
        sb_path = runs_dir / run / "stats_battery.json"
        if sb_path.exists():
            battery = json.loads(sb_path.read_text())
            segs = battery.get("walkforward_segments") or []
            res["walkforward"] = {
                "method": battery.get("walkforward_method"),
                "oos_start": battery.get("walkforward_oos_start"),
                "oos_end": battery.get("walkforward_oos_end"),
                "oos_sharpe_mean": battery.get("walkforward_oos_sharpe_mean"),
                "segment_sharpes": [float(x["sharpe"]) for x in segs],
                "first_train_days": int(segs[0]["train_days"]) if segs else None,
            }
            # the same split read on both books as recorded (display): before and inside the out-of-sample span
            oos = slice(
                pd.Timestamp(battery["walkforward_oos_start"]),
                pd.Timestamp(battery["walkforward_oos_end"]),
            )
            pre = slice(
                None,
                pd.Timestamp(battery["walkforward_oos_start"]) - pd.Timedelta(days=1),
            )
            for part, sl in (("first_train_block", pre), ("out_of_sample", oos)):
                res["walkforward"][part] = {
                    lab: {
                        x: stats(ser.loc[sl], rf.loc[sl], spy.loc[sl])[x]
                        for x in ("sharpe", "vol", "excess_return_ann", "max_drawdown")
                    }
                    for lab, ser in (("book", book), ("sixty_forty", b6040))
                }
        out["runs"][run] = res
    n = max(r["sessions"] for r in out["runs"].values())
    out["gaussian_reference"] = {
        f"sharpe_{sr}": gaussian_rho(sr, n) for sr in (0.3, 0.5, 0.7, 1.0)
    }
    (HERE / "reread.json").write_text(json.dumps(out, indent=1) + "\n")
    return out


def _pct(x, d=1):
    return "—" if x is None else f"{100 * x:.{d}f}%"


def _gauss_at(o: dict, sharpe: float) -> float:
    """Gaussian rho_q95 at a Sharpe, linear between the simulated grid points."""
    grid = sorted(
        (float(k.split("_")[1]), v["rho_q95"])
        for k, v in o["gaussian_reference"].items()
    )
    xs, ys = [g[0] for g in grid], [g[1] for g in grid]
    return float(np.interp(sharpe, xs, ys))


def render(o: dict) -> str:
    """reread.md: the tables, every number a re-read of a recorded run."""
    runs = o["runs"]
    a, b = runs["d8cba4eb"], runs["cc1feaca"]
    L = [
        "# Re-read of a recorded run: rp_trend_book_v1 against 60/40",
        "",
        "Lead goal G101 (theme base-book, DX107). **Every number below is a re-read of a recorded run**: the saved",
        "daily returns of pool runs `d8cba4eb` (spec v1, gross 1.5, the primary) and `cc1feaca` (spec v2, gross 1.0),",
        "the executable replay at USD 100,000, net of costs. 60/40 = SPY 0.6 / IEF 0.4 rebalanced at each month's first",
        "session, from the lake's total-return closes, no costs. Cash = DTB3 (PIT) as a daily rate. Scaling a series by",
        "k means cash + k x (return - cash): leverage financed, or idle money parked, at the T-bill rate. No new trial;",
        f"replay with `python {Path(__file__).name} --runs-dir <data/backtest_runs>`.",
        "",
        f"Window {a['window'][0]} to {a['window'][1]} ({a['sessions']} sessions).",
        "",
        "## 1. At the recorded scale",
        "",
        "| | book v1 (gross 1.5) | book v2 (gross 1.0) | 60/40 |",
        "|---|---|---|---|",
    ]
    rows = [
        ("volatility", "vol", _pct),
        ("Sharpe (excess of cash)", "sharpe", lambda x: f"{x:.2f}"),
        ("excess return a year", "excess_return_ann", _pct),
        ("CAGR", "cagr", _pct),
        ("max drawdown", "max_drawdown", _pct),
        ("Calmar (CAGR / max drawdown)", "calmar", lambda x: f"{x:.2f}"),
        ("Calmar on excess return", "calmar_excess", lambda x: f"{x:.2f}"),
        ("skew, daily", "skew_daily", lambda x: f"{x:+.2f}"),
        ("skew, monthly", "skew_monthly", lambda x: f"{x:+.2f}"),
        ("worst month", "worst_month", _pct),
        ("SPY beta (daily, excess)", "spy_beta", lambda x: f"{x:.2f}"),
    ]
    for name, key, f in rows:
        L.append(
            f"| {name} | {f(a['book'][key])} | {f(b['book'][key])} | {f(a['sixty_forty'][key])} |"
        )
    vm = a["book_at_6040_vol"]
    sd = a["sharpe_difference_vs_6040"]
    dm, mm, bs = sd["daily_memmel"], sd["monthly_memmel"], sd["bootstrap"]
    L += [
        "",
        f"Book v1 scaled to the 60/40's volatility (k = {vm['k']:.2f}): excess return {_pct(vm['excess_return_ann'])} a year,",
        f"max drawdown {_pct(vm['max_drawdown'])}, Calmar on excess {vm['calmar_excess']:.2f}"
        f" (60/40: {_pct(a['sixty_forty']['excess_return_ann'])}, {_pct(a['sixty_forty']['max_drawdown'])},"
        f" {a['sixty_forty']['calmar_excess']:.2f}).",
        "",
        f"Sharpe of book v1 minus 60/40: {dm['diff']:+.2f}. Its standard error is {dm['se']:.2f} by Memmel (2003) on daily",
        f"excess returns (correlation {dm['corr']:.2f}), t {dm['t']:+.2f}; {mm['se']:.2f} on monthly returns (t {mm['t']:+.2f});"
        f" {bs['se']:.2f} over {bs['paths']:,} stationary-bootstrap",
        f"paths (mean block {bs['mean_block']} sessions). A difference would need to be about {2 * dm['se']:.2f} to show"
        " at t = 2 in this window.",
        "",
        "## 2. Scaled to the owner's drawdown line (DX108: 10%; margins 0, 20 and 33%)",
        "",
        "| max drawdown held to | book v1: k · vol · excess · CAGR | book v2: k · vol · excess · CAGR | 60/40: k · vol · excess · CAGR |",
        "|---|---|---|---|",
    ]
    for key, row in a["scale_to_drawdown"].items():
        line = float(key.split("_")[1])
        cells = []
        for src in (
            a["scale_to_drawdown"][key]["book"],
            b["scale_to_drawdown"][key]["book"],
            row["sixty_forty"],
        ):
            cells.append(
                f"{src['k']:.2f} · {_pct(src['vol'])} · {_pct(src['excess_return_ann'], 2)} · {_pct(src['cagr'], 2)}"
            )
        L.append(f"| {_pct(line)} | " + " | ".join(cells) + " |")
    L += [
        "",
        f"Cash alone compounded at {_pct(row['cash_cagr'], 2)} a year over the window.",
        "",
        "## 3. Crash legs: every SPY drawdown of 10% or more, peak to trough",
        "",
        "| SPY peak | trough | SPY | 60/40 | book v1 | book v2 | 60/40 at the 10% line | book v1 at the 10% line |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for c1, c2 in zip(a["crash_legs"], b["crash_legs"]):
        L.append(
            f"| {c1['spy_peak']} | {c1['spy_trough']} | {_pct(c1['spy'])} | {_pct(c1['sixty_forty'])} | {_pct(c1['book'])}"
            f" | {_pct(c2['book'])} | {_pct(c1['sixty_forty_at_10pct_dd'])} | {_pct(c1['book_at_10pct_dd'])} |"
        )
    wd = a["sixty_forty_worst_decile_months"]
    L += [
        "",
        f"The 60/40's worst {wd['n']} months (its worst decile): 60/40 mean {_pct(wd['sixty_forty_mean'], 2)},"
        f" book v1 mean {_pct(wd['book_mean'], 2)}, book v2 {_pct(b['sixty_forty_worst_decile_months']['book_mean'], 2)}"
        " (recorded scale).",
        "",
        "## 4. The target-volatility rule, applied to the recorded returns (illustration only)",
        "",
        "rho = max drawdown / volatility. The rule (proposal section 5) takes the 95th percentile of rho over a history",
        "as long as this one, from two estimates, and uses the larger: a stationary block bootstrap of the series' own",
        f"days (mean block {a['bootstrap']['book']['mean_block']} sessions, {a['bootstrap']['book']['paths']:,} paths,"
        f" seed {a['bootstrap']['book']['seed']}) and a normal random walk at the series' Sharpe.",
        "Target volatility = 10% / rho.",
        "",
        "| | rho, history | bootstrap rho 50 / 80 / 95% | normal walk rho 95% at its Sharpe | rule rho | target vol | margin | excess a year at the target |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for lab, src, st in (
        ("book v1", a["bootstrap"]["book"], a["book"]),
        ("book v2", b["bootstrap"]["book"], b["book"]),
        ("60/40", a["bootstrap"]["sixty_forty"], a["sixty_forty"]),
    ):
        g = _gauss_at(o, st["sharpe"])
        rho = max(src["rho_q95"], g)
        L.append(
            f"| {lab} | {src['rho_hist']:.2f} | {src['rho_q50']:.2f} / {src['rho_q80']:.2f} / {src['rho_q95']:.2f}"
            f" | {g:.2f} | {rho:.2f} | {_pct(0.10 / rho, 2)} | {_pct(1 - src['rho_hist'] / rho, 0)}"
            f" | {_pct(st['sharpe'] * 0.10 / rho, 2)} |"
        )
    gr = o["gaussian_reference"]
    L += [
        "",
        "Normal-walk reference, rho at the 50 / 80 / 95% levels over the same length of history: "
        + "; ".join(
            f"Sharpe {k.split('_')[1]}: {v['rho_q50']:.2f} / {v['rho_q80']:.2f} / {v['rho_q95']:.2f}"
            for k, v in gr.items()
        )
        + ".",
        "",
        "![book v1 and 60/40 at the 10% line](reread.png)",
        "",
    ]
    wf = o["runs"]["d8cba4eb"].get("walkforward")
    if wf:
        L += [
            f"Shaded in the figure: the recorded review's walk-forward out-of-sample segments ({wf['method']}, "
            f"{wf['oos_start']} to {wf['oos_end']}, {len(wf['segment_sharpes'])} segments, mean segment Sharpe "
            f"{wf['oos_sharpe_mean']:.2f}: "
            + ", ".join(f"{x:.2f}" for x in wf["segment_sharpes"])
            + "); before it, "
            "the first training block. The book has no fitted parameters, so 'training' is where the review's "
            "expanding window starts, not a period the rule was tuned on.",
            "",
            "| part (as recorded, not scaled) | book Sharpe | 60/40 Sharpe | book vol | book max drawdown | "
            "60/40 max drawdown |",
            "|---|---|---|---|---|---|",
        ]
        for part, name in (
            ("first_train_block", "first training block"),
            ("out_of_sample", "walk-forward out of sample"),
        ):
            x = wf[part]
            L.append(
                f"| {name} | {x['book']['sharpe']:.2f} | {x['sixty_forty']['sharpe']:.2f} | {_pct(x['book']['vol'])} | "
                f"{_pct(x['book']['max_drawdown'])} | {_pct(x['sixty_forty']['max_drawdown'])} |"
            )
        L.append("")
    return "\n".join(L)


def figure(runs_dir: Path, o: dict) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.gridspec import GridSpec

    from knowledge.shared.eda.data import load_etf_panel, load_fred

    a = o["runs"]["d8cba4eb"]
    book = pd.read_parquet(runs_dir / "d8cba4eb" / "daily_returns.parquet")["returns"]
    ret = load_etf_panel(["SPY", "IEF"], clock="2025-09-30")["ret"]
    idx = book.index.intersection(ret.dropna().index)
    book = book.loc[idx]
    fred = load_fred(["DTB3"], clock="2025-09-30")
    rf = (
        (fred["DTB3"].reindex(ret.index, method="ffill") / 100 / TD)
        .reindex(idx)
        .fillna(0.0)
    )
    parts = []
    for _, g in ret.loc[idx, ["SPY", "IEF"]].groupby(idx.to_period("M")):
        grow = (1 + g).cumprod()
        v = 0.6 * grow["SPY"] + 0.4 * grow["IEF"]
        parts.append(v / v.shift(1).fillna(1.0) - 1)
    b6040 = pd.concat(parts)
    key = "maxdd_0.100_margin_0%"
    sb = scaled(book, rf, a["scale_to_drawdown"][key]["book"]["k"])
    s6 = scaled(b6040, rf, a["scale_to_drawdown"][key]["sixty_forty"]["k"])
    ink, muted, grid = "#1f1f1f", "#6b6b6b", "#e3e3e3"
    colors = {
        "book": "#257de0",
        "sixty_forty": "#f47230",
    }  # dataviz reference slots 1 and 2
    plt.rcParams.update(
        {
            "font.size": 9,
            "axes.edgecolor": grid,
            "axes.labelcolor": muted,
            "xtick.color": muted,
            "ytick.color": muted,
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
    wf = a.get("walkforward") or {}
    if wf.get("oos_start"):
        for ax in (ax0, ax1):
            ax.axvspan(
                pd.Timestamp(wf["oos_start"]),
                pd.Timestamp(wf["oos_end"]),
                color="#f2f2f2",
                zorder=0,
            )
        ax0.text(
            pd.Timestamp(wf["oos_start"]) + pd.Timedelta(days=60),
            2.05,
            "walk-forward out of sample (recorded review)",
            fontsize=8,
            color=muted,
        )
        ax0.text(
            idx[0] + pd.Timedelta(days=1000),
            2.05,
            "first training block",
            fontsize=8,
            color=muted,
        )
    series = (("book", sb, "book v1"), ("sixty_forty", s6, "60/40"))
    for key_, ser, lab in series:
        eq = (1 + ser).cumprod()
        ax0.plot(
            eq.index,
            eq.values,
            color=colors[key_],
            lw=1.6,
            label=f"{lab} at the 10% line",
        )
        ax0.plot(eq.index[-1], eq.iloc[-1], "o", ms=4, color=colors[key_])
        dy = 7 if key_ == "sixty_forty" else -7
        ax0.annotate(
            f"{lab}  {eq.iloc[-1]:.2f}x",
            xy=(eq.index[-1], eq.iloc[-1]),
            xytext=(6, dy),
            textcoords="offset points",
            va="center",
            fontsize=8,
            color=ink,
        )
        ax1.plot(eq.index, 100 * (eq / eq.cummax() - 1), color=colors[key_], lw=1.1)
    eqc = (1 + rf).cumprod()
    ax0.plot(
        eqc.index, eqc.values, color="#9a9a9a", lw=1.0, ls="--", label="cash (DTB3)"
    )
    for ax in (ax0, ax1):
        ax.grid(axis="y", color=grid, lw=0.6)
        ax.spines[["top", "right"]].set_visible(False)
    ax0.set_ylim(0.95, 2.1)
    ax0.set_ylabel("growth of 1")
    ax0.legend(frameon=False, loc="upper left", bbox_to_anchor=(0, 0.92), fontsize=8)
    ax0.tick_params(labelbottom=False)
    ax0.set_xlim(idx[0], idx[-1] + pd.Timedelta(days=1500))
    ax1.axhline(-10, color=muted, lw=0.6, ls=":")
    ax1.set_ylabel("drawdown, %")
    ax1.set_xticks([pd.Timestamp(f"{y}-01-01") for y in range(2006, 2026, 4)])
    ax1.set_xticklabels([str(y) for y in range(2006, 2026, 4)])
    fig.suptitle(
        "Re-read of a recorded run: rp_trend_book_v1 (d8cba4eb) and 60/40, each scaled to a 10% max drawdown",
        x=0.01,
        ha="left",
        fontsize=10.5,
        color=ink,
    )

    def st(r: pd.Series) -> dict:
        x = stats(r, rf, ret.loc[idx, "SPY"])
        return x

    tb_stats = {"book": st(sb), "sixty_forty": st(s6)}
    mb = (1 + b6040).groupby(b6040.index.to_period("M")).prod() - 1
    worst = mb.nsmallest(int(round(len(mb) * 0.10))).index
    wd = {
        k: float(
            ((1 + v).groupby(v.index.to_period("M")).prod() - 1).reindex(worst).mean()
        )
        for k, v in (("book", sb), ("sixty_forty", s6))
    }

    def leg(month: str) -> dict:
        return next(x for x in a["crash_legs"] if x["spy_peak"].startswith(month))

    rows = [
        ("Sharpe", lambda k: f"{tb_stats[k]['sharpe']:.2f}"),
        ("vol", lambda k: f"{100 * tb_stats[k]['vol']:.1f}%"),
        ("excess return", lambda k: f"{100 * tb_stats[k]['excess_return_ann']:.2f}%"),
        ("CAGR", lambda k: f"{100 * tb_stats[k]['cagr']:.2f}%"),
        ("max drawdown", lambda k: f"{100 * tb_stats[k]['max_drawdown']:.1f}%"),
        ("Calmar", lambda k: f"{tb_stats[k]['calmar']:.2f}"),
        ("worst 10% of 60/40 months", lambda k: f"{100 * wd[k]:+.2f}%"),
        (
            "leg: GFC 2007-09",
            lambda k: f"{100 * leg('2007-10')[k + '_at_10pct_dd']:+.1f}%",
        ),
        (
            "leg: Feb 2018",
            lambda k: f"{100 * leg('2018-01')[k + '_at_10pct_dd']:+.1f}%",
        ),
        ("leg: Q4 2018", lambda k: f"{100 * leg('2018-09')[k + '_at_10pct_dd']:+.1f}%"),
        (
            "leg: Covid 2020",
            lambda k: f"{100 * leg('2020-02')[k + '_at_10pct_dd']:+.1f}%",
        ),
        ("leg: 2022", lambda k: f"{100 * leg('2022-01')[k + '_at_10pct_dd']:+.1f}%"),
    ]
    axt = fig.add_subplot(gs[:, 1])
    axt.axis("off")
    cell = [[f(k) for k in ("book", "sixty_forty")] for _, f in rows]
    tb = axt.table(
        cellText=cell,
        rowLabels=[r for r, _ in rows],
        colLabels=["book v1", "60/40"],
        loc="upper center",
        cellLoc="right",
        rowLoc="left",
        bbox=[0.42, 0.20, 0.58, 0.76],
    )
    tb.auto_set_font_size(False)
    tb.set_fontsize(8.5)
    for (r, c), cl in tb.get_celld().items():
        cl.set_edgecolor(grid)
        cl.set_linewidth(0.5)
        if r == 0:
            cl.set_text_props(color=ink, weight="bold")
    axt.text(
        0.42,
        0.975,
        f"Both at the 10% line, {a['window'][0]} to {a['window'][1]}",
        fontsize=8.5,
        color=ink,
        transform=axt.transAxes,
    )
    note = (
        "From the run's saved daily returns (pool run d8cba4eb, spec v1,\n"
        f"gross 1.5): book k {a['scale_to_drawdown'][key]['book']['k']:.2f}, "
        f"60/40 k {a['scale_to_drawdown'][key]['sixty_forty']['k']:.2f} (scale on excess\n"
        "returns, the rest in cash). Crash legs: SPY peak to trough, 10% or\n"
        "deeper."
    )
    if wf.get("oos_sharpe_mean") is not None:
        note += (
            f" Recorded walk-forward: {len(wf['segment_sharpes'])} out-of-sample\n"
            f"segments, mean Sharpe {wf['oos_sharpe_mean']:.2f} (full window {a['book']['sharpe']:.2f})."
        )
    axt.text(0.0, 0.02, note, fontsize=7.5, color=muted, transform=axt.transAxes)
    fig.savefig(HERE / "reread.png", dpi=120, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs-dir", required=True, type=Path)
    a = ap.parse_args()
    o = main(a.runs_dir)
    (HERE / "reread.md").write_text(render(o))
    figure(a.runs_dir, o)
    for run, r in o["runs"].items():
        print(
            run,
            r["window"],
            {k: round(v, 4) for k, v in r["book"].items() if v is not None},
        )
        print(
            "  60/40",
            {k: round(v, 4) for k, v in r["sixty_forty"].items() if v is not None},
        )
