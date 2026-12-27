"""G109 / G113: recorded strategies with saved daily returns, re-read on the owner's two scales.

2026-12-12: written by Claude (researcher afml-etf-meta, goal G109; team REPORT_STYLE "Two common scales").
2026-12-12 evening: G113 (owner's correction): one chart per scale with its own table under it; every book against
the 60/40 and SPY on exactly its own days; the G41, G49 and G52 books and the recorded screens added.
A re-read of saved returns: no model is re-run, no parameter is new, nothing here is a trial. Data stop at 2025-09-30.

Two scales. A book r with cash c becomes c + k (r - c): k of the book, the rest in T-bills.
- 10% max drawdown: k makes the book's own worst fall exactly 10% (bisection);
- 10% volatility: k makes the volatility of r - c equal 10% a year.
Excess return a year: CAGR of the scaled book minus CAGR of cash over the same days. Cash: FRED DTB3, point in time.
Peak gross: k times the largest sum of absolute weights the book ever held (T-bill ETFs left out); above 1 borrows.

Where the returns come from (the source table in report.md says when each was made):
- pool runs: data/backtest_runs of the main checkout, the newest recorded run of each strategy;
- G41, G49, G52: daily files committed in their study folders;
- G55: data/ml_deliverables/g55 (git-ignored; found in whichever worktree holds it);
- recorded screens and condition tests: data/signal_runs of the main checkout.

Usage (repo root, inside a worktree of this repo):
    python knowledge/studies/2026-12-12_two_scales_reread/two_scales.py
writes both charts, data/two_scales.json, data/streams.csv.gz and the tables between the markers in report.md;
    ... two_scales.py --renew dollar_trend_idea051
reads one recorded test again (after its book was mended) and changes its row only
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from knowledge.shared.eda import data as D  # noqa: E402

HERE = Path(__file__).resolve().parent
STUDIES = HERE.parent
DATA = HERE / "data"
CUT = pd.Timestamp("2025-09-30")
TRAIN_END = pd.Timestamp("2021-12-31")
TARGET = 0.10
REBALANCE_BPS = 5.0  # charged on the 60/40's month-end trades
CASH_ETFS = ["SGOV", "BIL"]
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
FIGURES = {
    "dd10": HERE / "scale_10pct_max_drawdown.png",
    "vol10": HERE / "scale_10pct_volatility.png",
}
TESTS = {
    "tsmom_12_1_track_a": "12-month momentum, 18 ETFs",
    "ewmac_multi_track_a": "Moving-average trend, 18 ETFs",
    "breakout_multi_track_a": "Breakout trend, 18 ETFs",
    "trend_saturation_track_a_idea040": "Trend saturation, 18 ETFs",
    "stock_bond_corr_regime_idea001": "Stock-bond correlation regime",
    "stock_bond_hmm_regime_idea001": "Stock-bond regime, hidden Markov model",
    "duration_carry_ts_idea049": "Duration carry, each Treasury ETF on its own",
    "duration_carry_xs_idea049": "Duration carry, Treasury ETFs against each other",
    "policy_path_zq_idea050": "Repricing of the Fed path",
    "rebalance_flow_6040_idea006": "60/40 rebalancing flow",
    "bab_equity_xs_idea008": "Betting against beta, equity ETFs",
    "issuance_mix_xs_idea005": "Treasury issuance mix",
    "reserve_drain_idea016": "Bank-reserve drain",
    "dollar_trend_idea051": "Dollar trend",
    "vol_spike_idea052": "Volatility spike",
    "commodity_carry_xs_idea053": "Commodity carry, 5 futures",
    "oil_shock_idea054": "Oil shock",
    "credit_equity_wedge_idea017": "Credit-equity wedge",
    "oil_beta_diffusion_idea055": "Oil-beta diffusion",
    "seasonality_xs_idea056": "Same-month seasonality",
    "lt_reversal_country_idea062": "Long-term reversal, country ETFs",
    "auction_cycle_ts_idea074_rs3": "Treasury auction cycle",
    "cond_trend_gate_equity_rp": "Trend gate on the equity risk-parity book",
    "cond_vix_term_gate_equity_rp": "VIX term-structure gate on the equity risk-parity book",
    "cond_rv_stress_gate_equity_rp": "Realized-vol stress gate on the equity risk-parity book",
    "cond_sbcorr_gate_6040_bond_leg": "Stock-bond correlation gate on a 60/40's bond part",
    "cond_thresh_disp_gate_track_a_rp": "Dispersion gate on the 18-ETF risk-parity book",
    "cond_vol_blend_track_a_rp": "Volatility-blend gate on the 18-ETF risk-parity book",
    "cond_trend_gate_6040_equity_leg": "Trend gate on a 60/40's stock part (IDEA-086)",
}


#: IDEA-051's recorded book read the weekly dollar index a few days before its release: its corrected days are read
#: (2026-12-27, G302; made by correct_051.py of the study named here)
MENDED = {
    "dollar_trend_idea051": STUDIES
    / "2026-12-24_what_gets_in"
    / "results"
    / "idea051_corrected_long_short.csv.gz"
}


# --- where the saved returns are ---


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=HERE, capture_output=True, text=True, check=True
    ).stdout


def _main_checkout() -> Path:
    common = Path(_git("rev-parse", "--git-common-dir").strip())
    return (common if common.is_absolute() else (HERE / common).resolve()).parent


def _g55_dir() -> Path:
    for line in _git("worktree", "list", "--porcelain").splitlines():
        if line.startswith("worktree "):
            p = Path(line[9:]) / "data" / "ml_deliverables" / "g55"
            if (p / "l_cash" / "daily.csv.gz").exists():
                return p
    raise SystemExit("G55's saved daily files are in no worktree of this repo")


def _daily(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, parse_dates=["date"]).set_index("date")


def load_groups() -> list[dict]:
    """The charted books, one group a study: where its run is, when it was made, its costs and fills, and
    books: {name: (daily return, largest gross weight)}. In the ML groups the first book is the one without ML, so one
    colour means the same thing in every block."""
    runs = _main_checkout() / "data" / "backtest_runs"

    def run(rid: str) -> tuple[pd.Series, float]:
        w = pd.read_parquet(runs / rid / "weights.parquet").set_index("date")
        gross = w.drop(columns=CASH_ETFS, errors="ignore").abs().sum(axis=1).max()
        r = pd.read_parquet(runs / rid / "daily_returns.parquet").iloc[:, 0]
        return r, float(gross)

    def ml(path: Path, names: dict[str, str]) -> dict:
        f = _daily(path)
        return {
            nm: (f[f"{c}__total"], float(f[f"{c}__gross"].max()))
            for c, nm in names.items()
        }

    g49 = {
        "primary": "the rule, no ML",
        "gate_logistic": "ML gate, logistic",
        "gate_hgb": "ML gate, trees",
        "sized_logistic": "ML bet size, logistic",
        "sized_hgb": "ML bet size, trees",
    }
    g52 = {
        "primary": "the rule, no ML",
        "gate_logistic": "ML gate, new features, logistic",
        "gate_hgb": "ML gate, new features, trees",
        "g49_logistic": "ML gate, old features, logistic",
        "g49_hgb": "ML gate, old features, trees",
    }
    g55 = {
        "tsmom": "12-month trend rule, no ML",
        "m1_logistic": "ML direction, logistic",
        "m1_hgb": "ML direction, trees",
        "m1m2_logistic": "ML direction + size, logistic",
        "m1m2_hgb": "ML direction + size, trees",
    }
    walk = STUDIES / "2026-12-04_afml_walkthrough" / "deliverable"
    feats = STUDIES / "2026-12-04_afml_features" / "deliverable"
    curve = STUDIES / "2026-12-03_eda_etf_daily_timing" / "real_curve"
    timing = _daily(curve / "daily_returns.csv")
    tw = _daily(curve / "book_weights.csv.gz").sum(axis=1)
    two = _g55_dir()
    event = "IBKR Tiered fees + 5 bp, 0.5% a year to short; trades on events, at the same close"
    weekly = "IBKR Tiered fees + 5 bp, 0.5% a year to short; trades weekly, at the same close"
    return [
        {
            "title": "Base book: risk parity with a trend gate",
            "source": "pool runs `d8cba4eb`, `cc1feaca`",
            "kind": "recorded review run",
            "made": "2026-11-04",
            "terms": "IBKR Tiered fees + 5 bp; trades monthly, at the next open",
            "books": {
                "gross cap 1.5 (run d8cba4eb)": run("d8cba4eb"),
                "gross cap 1.0 (run cc1feaca)": run("cc1feaca"),
            },
        },
        {
            "title": "Sector rotation by momentum",
            "source": "pool run `dbc75d7c`",
            "kind": "recorded review run",
            "made": "2026-11-07",
            "terms": "5 bp; trades monthly, at the same close",
            "books": {"the strategy (run dbc75d7c)": run("dbc75d7c")},
        },
        {
            "title": "Weekly reversal, on only when VIX is high",
            "source": "review run `20d2ae78`",
            "kind": "recorded review run",
            "made": "2026-11-07",
            "terms": "8 bp; trades weekly, at the next open",
            "books": {"the strategy (run 20d2ae78)": run("20d2ae78")},
        },
        {
            "title": "ML daily timing of 104 ETFs (G41)",
            "source": "`2026-12-03_eda_etf_daily_timing/real_curve`, commit `c61a401`",
            "kind": "study run, not a trial",
            "made": "2026-12-03",
            "terms": "IBKR Tiered fees, no slippage; trades daily, at the next open",
            "books": {
                "same ETFs held, no ML": (timing["b1_ibkr_tiered"], float(tw.mean())),
                "ML timing": (timing["book_ibkr_tiered"], float(tw.max())),
            },
        },
        {
            "title": "50/200-day trend rule and ML on top (G49)",
            "source": "`2026-12-04_afml_walkthrough/deliverable/trend`, commit `6ecf7d0`",
            "kind": "study run, not a trial",
            "made": "2026-12-04",
            "terms": event,
            "books": ml(walk / "trend" / "daily_actual.csv.gz", g49),
        },
        {
            "title": "Bollinger reversion rule and ML on top (G49)",
            "source": "`2026-12-04_afml_walkthrough/deliverable/reversion`, commit `6ecf7d0`",
            "kind": "study run, not a trial",
            "made": "2026-12-04",
            "terms": event,
            "books": ml(walk / "reversion" / "daily_actual.csv.gz", g49),
        },
        {
            "title": "50/200-day trend rule, ML with more features (G52)",
            "source": "`2026-12-04_afml_features/deliverable/trend`, commit `7186e9b`",
            "kind": "study run, not a trial",
            "made": "2026-12-04",
            "terms": event,
            "books": ml(feats / "trend" / "daily_actual.csv.gz", g52),
        },
        {
            "title": "12-month trend rule, ML with more features (G52)",
            "source": "`2026-12-04_afml_features/deliverable/tsmom`, commit `7186e9b`",
            "kind": "study run, not a trial",
            "made": "2026-12-04",
            "terms": event,
            "books": ml(feats / "tsmom" / "daily_actual.csv.gz", g52),
        },
        {
            "title": "ML picks the direction, trained on return over cash (G55)",
            "source": "`2026-12-04_afml_two_model`, files `g55/l_cash`, commit `85073b4`",
            "kind": "study run, not a trial",
            "made": "2026-12-06",
            "terms": weekly,
            "books": ml(two / "l_cash" / "daily.csv.gz", g55),
        },
        {
            "title": "ML picks the direction, trained on return over own drift (G55)",
            "source": "`2026-12-04_afml_two_model`, files `g55/l_drift`, commit `85073b4`",
            "kind": "study run, not a trial",
            "made": "2026-12-06",
            "terms": weekly,
            "books": ml(two / "l_drift" / "daily.csv.gz", g55),
        },
    ]


def load_tests(cash: pd.Series, mended: dict[str, Path] = MENDED) -> list[dict]:
    """The recorded screens' own books (net excess return plus cash) and the condition tests' gated and ungated
    books (native replay, net). ``made`` is when the files on disk were written, ``recorded`` the ledger's date.
    """
    root = _main_checkout() / "data" / "signal_runs"
    out = []
    for sid in TESTS:
        (d,) = sorted((root / sid).iterdir())
        if sid.startswith("cond_"):
            ev = json.loads((d / "condition_eval.json").read_text())
            f = d / "stages" / "05b_native"
            it = pd.read_parquet(f / "native_returns_gated.parquet")["net"]
            un = pd.read_parquet(f / "native_returns_ungated.parquet")["net"]
        else:
            ev = json.loads((d / "signal_eval.json").read_text())
            x = pd.read_parquet(
                d / "stages" / "05_portfolio" / "portfolio_signal.parquet"
            )["net"].dropna()
            if sid in mended:
                x = pd.read_csv(mended[sid], index_col=0, parse_dates=True)["net"]
            it, un = x + cash.reindex(x.index, method="ffill").fillna(0.0), None
        out.append(
            {"id": sid, "hash": d.name[:8], "made": ev["screened_at"], "it": it}
            | ({"ungated": un} if un is not None else {})
        )
    return out


def baselines() -> pd.DataFrame:
    """Daily total returns. 60/40: 60% SPY, 40% IEF, reset at each month's last close, the trade charged
    ``REBALANCE_BPS``. SPY: bought and held, no cost. Days start where both exist (IEF's first full month).
    """
    ret = D.load_etf_panel(["SPY", "IEF"], start="1998-01-01", clock=CUT)["ret"]
    ret = ret[["SPY", "IEF"]].dropna()
    per, target = ret.index.to_period("M"), np.array([0.6, 0.4])
    lv = (1 + ret).cumprod()
    start = lv.groupby(per).last().shift(1).reindex(per)
    start.index = lv.index
    legs = lv / start * target
    growth, end = legs.sum(axis=1, min_count=2), legs.groupby(per).last()
    check = ((1 + ret).groupby(per).prod() * target).sum(axis=1)
    assert np.allclose(end.sum(axis=1)[1:], check[1:]), "60/40 months do not add up"
    drift = (end.div(end.sum(axis=1), axis=0) - target).abs().sum(axis=1)
    month = growth.groupby(per).last() * (1 - drift * REBALANCE_BPS / 1e4)
    value = month.cumprod().shift(1).fillna(1.0).reindex(per)
    value.index = lv.index
    r6040 = (value * growth).dropna().pct_change()
    return pd.DataFrame({"60/40": r6040, "SPY": ret["SPY"]}).dropna().loc[:CUT]


# --- the two scales ---


def scaled(r: pd.Series, c: pd.Series, k: float) -> pd.Series:
    return c + k * (r - c)


def cagr(r: pd.Series) -> float:
    return float(np.prod(1 + r.values) ** (252 / len(r)) - 1)


def fall(r: pd.Series) -> tuple[float, str, str]:
    """Worst peak-to-trough fall, and its dates; the start counts as a peak."""
    v = np.concatenate([[1.0], np.cumprod(1 + r.values)])
    dd = v / np.maximum.accumulate(v) - 1
    low = int(dd.argmin())
    top = int(v[: low + 1].argmax())
    day = [r.index[0], *r.index]
    return float(dd[low]), str(day[top].date()), str(day[low].date())


def k_for_drawdown(r: pd.Series, c: pd.Series) -> float:
    lo, hi = 1e-3, 50.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if -fall(scaled(r, c, mid))[0] > TARGET else (mid, hi)
    return (lo + hi) / 2


def sharpe(x: pd.Series) -> float | None:
    """Annual Sharpe of a daily excess return; None under half a year of days."""
    return float(x.mean() / x.std() * np.sqrt(252)) if len(x) > 126 else None


def read(r: pd.Series, c: pd.Series, spy: pd.Series, gross: float = np.nan) -> dict:
    x = r - c
    vol = float(x.std() * np.sqrt(252))
    out = {
        "sharpe": sharpe(x),
        "sharpe_to_2021": sharpe(x[:TRAIN_END]),
        "sharpe_after_2021": sharpe(x[x.index > TRAIN_END]),
        "vol": vol,
        "spy_beta": float(np.polyfit(spy.values, r.values, 1)[0]),
    }
    for scale, k in (("dd10", k_for_drawdown(r, c)), ("vol10", TARGET / vol)):
        s = scaled(r, c, k)
        worst, top, low = fall(s)
        out[scale] = {
            "k": k,
            "excess": cagr(s) - cagr(c),
            "worst": worst,
            "from": top,
            "to": low,
            "calmar": cagr(s) / -worst,
            "peak_gross": k * gross,
        }
    assert abs(out["dd10"]["worst"] + TARGET) < 1e-6, "not at the drawdown line"
    assert abs((scaled(r, c, out["vol10"]["k"]) - c).std() * 252**0.5 - TARGET) < 1e-9
    return out


def base_book_reads(g: dict) -> dict:
    """What the text says of the base book (gross cap 1.5) beside the 60/40: how sure the tie is, how they move
    together, and their paths when each is sized to a 10% worst fall."""
    book, mix, c = next(iter(g["books"].values())), g["60/40"], g["cash"]
    x = pd.DataFrame({"book": book["r"] - c, "60/40": mix["r"] - c})
    months = [m.to_numpy() for _, m in x.groupby(x.index.to_period("M"))]
    rng, gaps = np.random.default_rng(0), []
    for _ in range(4000):
        z = np.concatenate(
            [months[i] for i in rng.integers(0, len(months), len(months))]
        )
        s = z.mean(axis=0) / z.std(axis=0) * np.sqrt(252)
        gaps.append(s[0] - s[1])
    lo, hi = np.percentile(gaps, [2.5, 97.5])
    paths = {}
    for nm, v in (("book", book), ("60/40", mix)):
        s = scaled(v["r"], c, v["dd10"]["k"])
        paths[nm] = {
            "return 2008-05-19 to 2009-03-09": float(
                (1 + s["2008-05-20":"2009-03-09"]).prod() - 1
            ),
            "return 2022": float((1 + s["2022"]).prod() - 1),
            "worst fall up to 2020-03-06": fall(s[:"2020-03-06"])[0],
            "worst fall from 2020-08": fall(s["2020-08":])[0],
        }
    return {
        "sharpe_gap": book["sharpe"] - mix["sharpe"],
        "sharpe_gap_95pct_interval": [float(lo), float(hi)],
        "correlation_daily": float(x.corr().iloc[0, 1]),
        "correlation_monthly": float(
            x.groupby(x.index.to_period("M")).sum().corr().iloc[0, 1]
        ),
        "sized_to_a_10pct_worst_fall": paths,
    }


def on_shared_days(r: pd.Series, base: pd.DataFrame) -> pd.Series:
    """The book on exactly the days the baselines also have; a book day inside their span may not go missing."""
    r = r.dropna().sort_index().loc[:CUT]
    inside = r.index[r.index >= base.index[0]]
    shared = inside.intersection(base.index)
    assert len(inside) - len(shared) <= 2, f"{len(inside) - len(shared)} days lost"
    return r.reindex(shared)


# --- output ---


def pct(x: float) -> str:
    return f"{round(100 * x, 1) + 0.0:+.1f}%".replace("+0.0%", "0.0%").replace("-", "−")


def num(x: float) -> str:
    return f"{x:.2f}".replace("-", "−")


def span(days: dict) -> str:
    return f"{days['from'][:7]} to {days['to'][:7]}"


def table_sources(groups: list[dict], tests: list[dict]) -> str:
    lines = [
        "| What | Run id, or study folder and commit | Kind | Run made on | Days read here | Net of, and when it trades |",
        "|---|---|---|---|---|---|",
    ]
    for g in groups:
        lines.append(
            f"| {g['title']} | {g['source']} | re-read of a {g['kind']} | {g['made']} "
            f"| {g['days']['from']} to {g['days']['to']} | {g['terms']} |"
        )
    made = sorted(t["made"] for t in tests)
    last = max(t["days"]["to"] for t in tests)
    lines.append(
        f"| {len(tests)} recorded screens and condition tests | spec hash of each in their tables below "
        f"| re-read of recorded tests | {made[0]} to {made[-1]}, date of each in their tables "
        f"| to {last} at the latest | screens: 5 bp (the auction test: each ETF's measured cost); "
        "gates: IBKR Tiered fees + 5 bp; all trade at the next open |"
    )
    lines.append(
        "| 60/40 and SPY | the lake's daily prices with dividends | built for this page | 2026-12-12 "
        "| the same days as each book | 60/40: 5 bp on each month-end trade; SPY: no cost |"
    )
    return "\n".join(lines)


def table_dd(groups: list[dict]) -> str:
    lines = [
        "| Book | k | Peak gross | Excess a year | 60/40, same days | SPY, same days | Its 10% fall |",
        "|---|---|---|---|---|---|---|",
    ]
    for g in groups:
        a, b = g["60/40"]["dd10"], g["SPY"]["dd10"]
        lines.append(
            f"| **{g['title']}**<br>{span(g['days'])} | | | | k {num(a['k'])} | k {num(b['k'])} | |"
        )
        for nm, v in g["books"].items():
            s = v["dd10"]
            lines.append(
                f"| {nm} | {num(s['k'])} | {num(s['peak_gross'])} | {pct(s['excess'])} | {pct(a['excess'])} "
                f"| {pct(b['excess'])} | {s['from']} to {s['to']} |"
            )
    return "\n".join(lines)


def table_vol(groups: list[dict]) -> str:
    lines = [
        "| Book | Sharpe | Excess a year | Worst fall | Calmar | k | Peak gross | SPY beta |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for g in groups:
        lines.append(f"| **{g['title']}**<br>{span(g['days'])} | | | | | | | |")
        rows = [*g["books"].items(), ("*60/40, same days*", g["60/40"])]
        for nm, v in [*rows, ("*SPY, same days*", g["SPY"])]:
            s = v["vol10"]
            lines.append(
                f"| {nm} | {num(v['sharpe'])} | {pct(s['excess'])} | {pct(s['worst'])} | {num(s['calmar'])} "
                f"| {num(s['k'])} | {num(s['peak_gross'])} | {num(v['spy_beta'])} |"
            )
    return "\n".join(lines)


def table_tests(tests: list[dict], gates: bool) -> str:
    more = ["Without the gate"] if gates else []
    head = [
        "Recorded test",
        "Spec hash",
        "Made on",
        "Days",
        "k",
        "Excess a year",
        *more,
    ]
    head.append("60/40, same days")
    lines = ["| " + " | ".join(head) + " |", "|---" * len(head) + "|"]
    for t in sorted(tests, key=lambda t: -t["it"]["dd10"]["excess"]):
        if ("ungated" in t) != gates:
            continue
        s = t["it"]["dd10"]
        row = [
            f"{TESTS[t['id']]}<br>`{t['id']}`",
            f"`{t['hash']}`",
            t["made"],
            span(t["days"]),
        ]
        row += [num(s["k"]), pct(s["excess"])]
        row += [pct(t["ungated"]["dd10"]["excess"])] if gates else []
        lines.append(
            "| " + " | ".join([*row, pct(t["60/40"]["dd10"]["excess"])]) + " |"
        )
    return "\n".join(lines)


def fill_report(tables: dict[str, str]) -> None:
    path = HERE / "report.md"
    text = path.read_text()
    for name, body in tables.items():
        pat = rf"(<!-- BEGIN {name} -->\n).*?(<!-- END {name} -->)"
        text, n = re.subn(pat, lambda m: f"{m[1]}\n{body}\n\n{m[2]}", text, flags=re.S)
        assert n == 1, f"report.md needs the markers of {name} exactly once"
    path.write_text(text)


HEAD = {
    "dd10": (
        "10% MAX DRAWDOWN SCALE: every line is sized so that its worst fall is exactly 10%",
        "k = how much of the book is held, the rest in T-bills (above 1 may borrow). Excess = return a year over "
        "T-bills. At the same worst fall, more is better.",
    ),
    "vol10": (
        "10% VOLATILITY SCALE: every line is sized to move 10% a year; worst falls differ",
        "k = how much of the book is held, the rest in T-bills (above 1 may borrow). Excess = return a year over "
        "T-bills. Grey line: a 10% fall.",
    ),
}
ASSUMPTIONS = (
    "Daily returns saved by earlier runs, read again on 2026-12-12; no new backtest. Each book is net of the costs "
    "written beside it.",
    "60/40: 60% SPY and 40% IEF, reset at each month's last close, 5 bp a trade. SPY: buy and hold, no cost. "
    "Both with dividends, on exactly the book's days.",
    "Weights use data up to that day's close; 'at the same close' trades at that close, which flatters a book a "
    "little. ML models are fitted on earlier years only.",
    "Training and validation: the team's split at 2021-12-31, set on 2026-12-01, after the runs of the first three "
    "blocks were made.",
)


def figure(groups: list[dict], scale: str) -> None:
    """One block a row: growth above, fall from the peak under it, and the block's numbers on the right."""
    width, high, head = 11.6, 2.6, 1.54
    tall = high * len(groups) + head
    fig = plt.figure(figsize=(width, tall))

    def put(x: float, y: float, s: str, **kw) -> None:
        fig.text(x / width, y / tall, s, va="center", **({"color": INK} | kw))

    title, how = HEAD[scale]
    put(0.12, tall - 0.25, title, fontsize=14.5, weight="bold")
    for i, line in enumerate((how, *ASSUMPTIONS)):
        put(
            0.12,
            tall - 0.55 - 0.195 * i,
            line,
            fontsize=9,
            color=INK if i == 0 else INK2,
        )
    key, right = 6.62, [9.62, 10.55, 11.42]
    third = "vs 60/40" if scale == "dd10" else "worst fall"
    for n, g in enumerate(groups):
        base = tall - head - high * (n + 1)
        up = fig.add_axes(
            (0.78 / width, (base + 1.08) / tall, 5.62 / width, 1.22 / tall)
        )
        down = fig.add_axes(
            (0.78 / width, (base + 0.42) / tall, 5.62 / width, 0.6 / tall), sharex=up
        )
        put(
            0.78,
            base + 2.42,
            f"{g['title']}, {span(g['days'])}",
            fontsize=11,
            weight="bold",
        )
        lines = [
            (nm, v, SERIES[i], "-") for i, (nm, v) in enumerate(g["books"].items())
        ]
        lines += [
            ("60/40", g["60/40"], INK2, "--"),
            ("SPY buy and hold", g["SPY"], INK, ":"),
        ]
        for x, s in zip(right, ("k", "excess a year", third)):
            put(x, base + 2.17, s, fontsize=8.4, color=INK2, ha="right")
        for i, (nm, v, color, ls) in enumerate(lines):
            s = v[scale]
            level = np.cumprod(1 + scaled(v["r"], g["cash"], s["k"]))
            peak = np.maximum(level.cummax(), 1.0)
            kw = {"color": color, "ls": ls, "zorder": 3 if ls == "-" else 2}
            up.plot(level.index, level, lw=1.4, **kw)
            down.plot(level.index, 100 * (level / peak - 1), lw=0.9, **kw)
            y = base + 1.97 - 0.19 * i
            fig.add_artist(
                plt.Line2D(
                    [key / width, (key + 0.3) / width],
                    [y / tall] * 2,
                    color=color,
                    ls=ls,
                    lw=2,
                )
            )
            put(key + 0.38, y, nm, fontsize=8.8)
            over = (
                "" if nm == "60/40" else pct(s["excess"] - g["60/40"][scale]["excess"])
            )
            last = over if scale == "dd10" else pct(s["worst"])
            for x, cell in zip(right, (num(s["k"]), pct(s["excess"]), last)):
                put(x, y, cell, fontsize=8.8, ha="right")
        note = y - 0.27
        put(
            key,
            note,
            f"Run made {g['made']}. Net of {g['terms'].split(';')[0]};",
            fontsize=7.6,
            color=INK2,
        )
        put(
            key, note - 0.155, g["terms"].split("; ")[1] + ".", fontsize=7.6, color=INK2
        )
        up.set_ylabel("growth of 1\n(linear scale)", fontsize=8, color=INK2)
        down.set_ylabel("fall from\npeak, %", fontsize=8, color=INK2)
        down.axhline(-10, color=INK2, lw=0.8)
        if scale == "dd10":
            down.set_ylim(-11.5, 0.4)
            down.set_yticks([0, -5, -10])
        else:
            down.set_ylim(top=0.5)
            down.yaxis.set_major_locator(plt.MaxNLocator(4, steps=[1, 2, 5, 10]))
        split = g["cash"].index[-1] > TRAIN_END + pd.Timedelta(days=30)
        for ax in (up, down):
            ax.grid(True, color=GRID, lw=0.7)
            ax.set_axisbelow(True)
            ax.spines[["top", "right"]].set_visible(False)
            ax.spines[["left", "bottom"]].set_color(INK2)
            ax.tick_params(colors=INK2, labelsize=8)
            ax.margins(x=0.01)
            if split:
                ax.axvline(TRAIN_END, color=INK2, lw=0.9, ls=(0, (2, 2)), zorder=1)
        for text, ha, dx in (
            ("training", "right", -4),
            ("validation", "left", 4),
        ) * split:
            up.annotate(
                text,
                (TRAIN_END, 1.0),
                xycoords=("data", "axes fraction"),
                xytext=(dx, -6),
                textcoords="offset points",
                fontsize=7.8,
                color=INK2,
                ha=ha,
                va="center",
            )
        up.tick_params(labelbottom=False)
    fig.savefig(FIGURES[scale], dpi=110)
    plt.close(fig)


def _plain(v):
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items() if k not in ("r", "cash")}
    if isinstance(v, list):
        return [_plain(x) for x in v]
    return round(v, 6) if isinstance(v, float) else v


def renew(ids: list[str]) -> int:
    """Reads these recorded tests again and puts only their rows into data/two_scales.json and the report's tables.
    With the saved book each must give its old row back first, so nothing but the mended book can move a number.
    """
    path = DATA / "two_scales.json"
    doc = json.loads(path.read_text())
    base = baselines()
    rate = D.load_fred(["DTB3"], start="1990-01-01", clock=CUT)["DTB3"] / 100 / 252
    rows = {t["id"]: t for t in doc["recorded_tests"]}
    for mended in ({}, MENDED):
        for t in load_tests(rate, mended):
            if t["id"] not in ids:
                continue
            it = on_shared_days(t["it"], base)
            cash = rate.reindex(it.index, method="ffill")
            got = _plain(read(it, cash, base["SPY"].reindex(it.index)))
            old = rows[t["id"]]["it"]
            if not mended:
                far = max(
                    abs(got[a] - old[a]) for a in ("sharpe", "vol", "spy_beta")
                ) + sum(
                    abs(got[a][b] - old[a][b])
                    for a in ("dd10", "vol10")
                    for b in ("k", "excess", "worst")
                )
                print(f"{t['id']}: saved book against the old row, furthest {far:.1e}")
                assert far < 2e-5, "the old row does not come back"
            else:
                print(f"{t['id']}: {old['dd10']} -> {got['dd10']}")
                days = rows[t["id"]]["days"]
                assert days["n"] == len(it), "not the same days"
                rows[t["id"]]["it"] = got
    path.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    fill_report({"screens": table_tests(doc["recorded_tests"], gates=False)})
    return 0


def main() -> int:
    if sys.argv[1:2] == ["--renew"]:
        return renew(sys.argv[2:])
    base = baselines()
    rate = D.load_fred(["DTB3"], start="1990-01-01", clock=CUT)["DTB3"] / 100 / 252

    def group(days: pd.DatetimeIndex) -> dict:
        cash = rate.reindex(days, method="ffill")
        assert cash.notna().all()
        out = {
            "days": {
                "from": str(days[0].date()),
                "to": str(days[-1].date()),
                "n": len(days),
            },
            "cash": cash,
        }
        for b in ("60/40", "SPY"):
            r = base[b].reindex(days)
            out[b] = read(r, cash, base["SPY"].reindex(days), 1.0) | {"r": r}
        return out

    groups, wide = [], {}
    for i, g in enumerate(load_groups()):
        books = {nm: (on_shared_days(r, base), q) for nm, (r, q) in g["books"].items()}
        days = next(iter(books.values()))[0].index
        assert all(r.index.equals(days) for r, _ in books.values()), g["title"]
        row = {**g, **group(days), "books": {}}
        for nm, (r, q) in books.items():
            row["books"][nm] = read(r, row["cash"], row["SPY"]["r"], q) | {"r": r}
            wide[f"{i + 1}. {g['title']} | {nm}"] = r
        groups.append(row)

    tests = []
    for t in load_tests(rate):
        it = on_shared_days(t["it"], base)
        row = {"id": t["id"], "hash": t["hash"], **group(it.index)}
        row["made"] = (
            pd.Timestamp(t["made"]).tz_convert("Asia/Singapore").strftime("%Y-%m-%d")
        )
        row["it"] = read(it, row["cash"], row["SPY"]["r"])
        if "ungated" in t:
            un = on_shared_days(t["ungated"], base).reindex(it.index)
            assert un.notna().all(), t["id"]
            row["ungated"] = read(un, row["cash"], row["SPY"]["r"])
        tests.append(row)

    DATA.mkdir(exist_ok=True)
    out = pd.DataFrame(wide).join(base, how="outer")
    out["cash"] = rate.reindex(out.index, method="ffill")
    out.to_csv(
        DATA / "streams.csv.gz",
        float_format="%.7f",
        compression={"method": "gzip", "mtime": 0},
    )
    (DATA / "two_scales.json").write_text(
        json.dumps(
            {
                "what": "re-read of saved daily returns on 2026-12-12; no new backtest",
                "groups": [_plain(g) for g in groups],
                "base_book_beside_the_60_40": _plain(base_book_reads(groups[0])),
                "recorded_tests": [_plain(t) for t in tests],
            },
            indent=1,
            ensure_ascii=False,
        )
        + "\n"
    )
    for scale in FIGURES:
        figure(groups, scale)
    fill_report(
        {
            "sources": table_sources(groups, tests),
            "dd10": table_dd(groups),
            "vol10": table_vol(groups),
            "screens": table_tests(tests, gates=False),
            "gates": table_tests(tests, gates=True),
        }
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
