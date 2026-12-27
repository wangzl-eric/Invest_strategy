"""G250: split each recorded book's gross return into a fixed tilt and the changes.

Reads only what the recorded runs saved (data/signal_runs, data/backtest_runs) and, to pick the worst stock months,
SPY's daily total return from the lake. Writes data/results.json beside this file (git-ignored). A diagnostic of
recorded runs: no screen, no trial, no counted look, no date after a run's own clock.

The split and the reading of a run's stages (book, split, t_month, half_life) are the research lead's first-pass code
(plan G250); the rest is added here. Run from the repository root with PYTHONPATH=. and, from a worktree,
IBKR_SHARED_ROOT set to the main checkout.
"""

import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from alpha_research.signals.evaluate import (
    band_width,
    banded_held,
    hac_mean_test,
    held,
    positions,
    screen_rules_for,
)
from alpha_research.signals.spec import load_signal_manifest
from core.paths import shared_root

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SPECS = REPO / "alpha_research/research/signals"
ROOT = Path(shared_root())
RUNS = ROOT / "data/signal_runs"
POOL_RUNS = ROOT / "data/backtest_runs"
SPY_FILE = ROOT / "data_lake/clean/yfinance/bars/etf_us/1d/symbol=SPY/part-000.parquet"
#: IDEA-051 read the weekly dollar index before its release; its scores and book with the right days (G302, 2026-12-27).
#: The gross return of the rebuilt book is held against the corrected file, as every other book against its saved one.
MENDED = {"dollar_trend_idea051": "2026-12-24_what_gets_in"}
#: screened after this study was made: left out, so that a second run reads the same 22 books
LATER = {"currency_carry_xs_idea067", "momentum_after_gain_xs_idea070"}

EPISODES = {
    "2008-06..2009-02": ("2008-06-01", "2009-02-28"),
    "2011-07..09": ("2011-07-01", "2011-09-30"),
    "2018-10..12": ("2018-10-01", "2018-12-31"),
    "2020-02-20..04": ("2020-02-20", "2020-04-30"),
    "2022-01..10": ("2022-01-01", "2022-10-31"),
}
CRISES = [EPISODES["2008-06..2009-02"], EPISODES["2020-02-20..04"]]
# pool manifest -> its latest saved run that holds daily positions (nothing is re-run)
POOL = {
    "rp_trend_book_v1": "d8cba4eb",
    "sector_rotation_v1": "dbc75d7c",
    "vol_conditioned_reversal_v1": "20d2ae78",
}
LEFT_OUT = [
    ("base_book_v1", "没有保存的评审运行，没有每日仓位"),
    ("基础账本的各个分仓（2026-12-12 研究）", "只存了平均权重，没有每日仓位"),
]


def book(name):
    """The lead's rebuild of one recorded screen: daily positions, the returns they earn, the error against the record."""
    run = Path(sorted(glob.glob(str(RUNS / name / "*" / "scores.parquet")))[0]).parent
    m = load_signal_manifest(SPECS / name / "signal.yaml")
    assert run.name == m.spec_hash(), f"{name}: spec changed since the run"
    r = pd.read_parquet(run / "stages/04_eval/open_to_open.parquet")
    rf = pd.read_parquet(run / "stages/04_eval/risk_free_daily.parquet").iloc[:, 0]
    sc = pd.read_parquet(run / "scores.parquet")
    rec = pd.read_parquet(run / "stages/05_portfolio/portfolio_signal.parquet")
    if name in MENDED:
        folder = REPO / "knowledge/studies" / MENDED[name]
        sys.path.insert(0, str(folder))
        import correct_051

        sc = correct_051.scores_twice(run)[1]
        rec = pd.read_csv(
            folder / correct_051.OUT["signal"], index_col=0, parse_dates=True
        )
    sc = sc.reindex(columns=list(m.target_universe))
    rules = screen_rules_for(m)
    w0 = positions(sc, m.scope, m.kind).reindex(columns=r.columns).fillna(0.0)
    if rules.no_trade_band:
        w = banded_held(w0, m.rebalance_days, band_width(r, rules.no_trade_band))
    else:
        w = held(w0, m.rebalance_days)
    ret = r if m.scope == "cross_sectional" else r.sub(rf, axis=0)
    W, R = w.shift(2).loc[rec.index], ret.loc[rec.index]
    err = float(((W * R).sum(axis=1) - rec["gross"]).abs().max())
    start = W.abs().sum(axis=1).gt(1e-12).idxmax()
    cost = (rec.gross - rec.net).loc[start:]
    return m, run, W.loc[start:], R.loc[start:], err, cost


def split(W, R, total=None):
    """total = fixed + change; fixed = each asset's average weight over the days it can be held, times its return."""
    ok = R.notna()
    X = W.where(ok)
    wbar = X.mean()
    total = (W * R).sum(axis=1) if total is None else total
    fixed = (R * wbar).sum(axis=1)
    known = X.expanding(min_periods=252).mean().shift(1)
    kn = (R * known).sum(axis=1).where(known.notna().any(axis=1))
    return (
        pd.DataFrame(
            {"total": total, "fixed": fixed, "change": total - fixed, "known": kn}
        ),
        wbar,
    )


def slot_tilts(W, R):
    """The tilt spread over the assets of the day.

    share: each position against an equal slot of the day's gross, averaged, applied to that day's gross and count.
    full:  the same direction scaled so that the tilt's gross equals the book's gross that day (the plan's wording).
    """
    ok = R.notna()
    n = ok.sum(axis=1).replace(0, np.nan)
    gross = W.where(ok).abs().sum(axis=1)
    x = W.where(ok).div(gross.where(gross > 1e-12), axis=0).mul(n, axis=0)
    xbar = x.mean()
    direction = ok.astype(float).mul(xbar, axis=1)
    share = direction.div(n, axis=0).mul(gross, axis=0)
    size = direction.abs().sum(axis=1)
    full = direction.div(size.where(size > 1e-12), axis=0).mul(gross, axis=0)
    return (share * R).sum(axis=1), (full * R).sum(axis=1)


def t_month(x):
    x = x.dropna()
    x = x.groupby(x.index.to_period("M")).sum()
    lags = max(1, int(4 * (len(x) / 100) ** (2 / 9)))
    return float(hac_mean_test(x.reset_index(drop=True), lags)["tstat"])


def half_life(W):
    d = (W - W.mean()).fillna(0.0)
    v = (d**2).sum().sum()
    for k in list(range(1, 64)) + list(range(63, 1600, 21)):
        if (d * d.shift(k)).sum().sum() / v < 0.5:
            return k
    return None


def month_sum(x):
    return x.groupby(x.index.to_period("M")).sum()


def worst_months(s, spy, drop=()):
    """Mean monthly % of each part in the worst 10% of SPY months of the book's span, and in the other months."""
    keep = pd.Series(True, index=s.index)
    for a, b in drop:
        keep[a:b] = False
    s = s[keep]
    mon = s.groupby(s.index.to_period("M")).sum()
    r = spy.reindex(s.index).fillna(0)
    sm = (1 + r).groupby(s.index.to_period("M")).prod() - 1
    bad = sm <= sm.quantile(0.10)
    out = {
        "n_bad": int(bad.sum()),
        "n_other": int((~bad).sum()),
        "threshold": float(sm.quantile(0.10) * 100),
    }
    for c in ("total", "fixed", "change"):
        b = mon.loc[bad, c]
        cut = b.drop(b.idxmax() if b.mean() > 0 else b.idxmin())
        out[c] = {
            "bad": float(b.mean() * 100),
            "other": float(mon.loc[~bad, c].mean() * 100),
            "bad_without_largest": float(cut.mean() * 100),
            "largest_month": str(b.idxmax() if b.mean() > 0 else b.idxmin()),
            "positive_share": float((b > 0).mean()),
        }
    return out


def episodes(s):
    out = {}
    for name, (a, b) in EPISODES.items():
        part = s[a:b]
        if len(part) <= 20:
            continue
        full = s.index[0] <= pd.Timestamp(a) + pd.Timedelta(days=7) and s.index[
            -1
        ] >= pd.Timestamp(b) - pd.Timedelta(days=7)
        out[name] = {
            c: float(part[c].sum() * 100) for c in ("total", "fixed", "change")
        }
        out[name]["full"] = bool(full)
    return out


def big_months(change, vol):
    """The changes without their best five months, and without the best and the worst five."""
    mon = month_sum(change)
    order = mon.sort_values()
    years = len(change) / 252
    total = float(mon.sum())
    return {
        "change_sharpe": total / years / vol,
        "without_best5": float((total - order.iloc[-5:].sum()) / years / vol),
        "without_best_worst5": float(order.iloc[5:-5].sum() / years / vol),
        "best5": [[str(i), float(v * 100)] for i, v in order.iloc[-5:][::-1].items()],
        "months": int(len(mon)),
        "positive_share": float((mon > 0).mean()),
    }


def loud_months(change, R):
    """The changes in the 10% of months in which the book's own assets moved most (read in the same month)."""
    size = month_sum(R).abs().mean(axis=1)
    mon = month_sum(change)
    loud = size.reindex(mon.index) >= size.quantile(0.90)
    return {
        "n_loud": int(loud.sum()),
        "loud_mean": float(mon[loud].mean() * 100),
        "quiet_mean": float(mon[~loud].mean() * 100),
        "loud_share": float(mon[loud].sum() / mon.sum()),
    }


def measures(W, R, s, wbar, cost, spy):
    vol = float(s.total.std() * np.sqrt(252))
    ann = s[["total", "fixed", "change"]].mean() * 252
    h = len(s) // 2
    T = len(s)
    Ti = R.notna().sum()
    X = W.where(R.notna())
    mean_r = R.mean()
    contrib = (Ti / T * wbar * mean_r * 252).fillna(0.0)
    fixed_alg = float(contrib.sum())
    cov = ((X - X.mean()) * (R.where(X.notna()) - mean_r)).mean()
    change_alg = float((Ti / T * cov * 252).fillna(0.0).sum())
    share_fixed, full_fixed = slot_tilts(W, R)
    k = s.dropna()
    top = wbar.abs().sort_values(ascending=False).index[:4]
    cost_ann = float(cost.mean() * 252)
    gross = W.where(R.notna()).abs().sum(axis=1)
    out = {
        "start": str(s.index[0].date()),
        "end": str(s.index[-1].date()),
        "days": int(T),
        "assets": int(R.shape[1]),
        "vol": vol * 100,
        "sharpe": float(ann.total / vol),
        "fixed": float(ann.fixed / vol),
        "change": float(ann.change / vol),
        "total_pct": float(ann.total * 100),
        "fixed_pct": float(ann.fixed * 100),
        "change_pct": float(ann.change * 100),
        "t_total": t_month(s.total),
        "t_fixed": t_month(s.fixed),
        "t_change": t_month(s.change),
        "cost_pct": cost_ann * 100,
        "left_pct": float((ann.change - cost_ann) * 100),
        "left": float((ann.change - cost_ann) / vol),
        "half_life": half_life(W),
        "halves": {
            c: [
                float(s[c].iloc[:h].mean() * 252 / vol),
                float(s[c].iloc[h:].mean() * 252 / vol),
            ]
            for c in ("fixed", "change")
        },
        "half_split": str(s.index[h].date()),
        "net_weight": float(W.sum(axis=1).mean()),
        "gross_weight": float(gross.mean()),
        "tilt_size": float((Ti / T * wbar.abs()).sum() / gross.mean()),
        "top": [
            {
                "asset": a,
                "weight": float(wbar[a]),
                "asset_return": float(mean_r[a] * 252 * 100),
                "contribution": float(contrib[a] * 100),
            }
            for a in top
        ],
        "wbar": {a: float(v) for a, v in wbar.dropna().items()},
        "by_asset": {a: float(v * 100) for a, v in contrib.items()},
        "known": {
            "from": str(k.index[0].date()),
            "total": float(k.total.mean() * 252 / vol),
            "fixed_full": float(k.fixed.mean() * 252 / vol),
            "fixed_known": float(k.known.mean() * 252 / vol),
        },
        "slot": {
            "share_fixed": float(share_fixed.mean() * 252 / vol),
            "share_change": float((s.total - share_fixed).mean() * 252 / vol),
            "full_fixed": float(full_fixed.mean() * 252 / vol),
            "full_change": float((s.total - full_fixed).mean() * 252 / vol),
        },
        "worst": worst_months(s, spy),
        "worst_slot": {
            kind: worst_months(s.assign(fixed=tilt, change=s.total - tilt), spy)
            for kind, tilt in (("share", share_fixed), ("full", full_fixed))
        },
        "worst_ex_crisis": worst_months(s, spy, CRISES),
        "episodes": episodes(s),
        "big": big_months(s.change, vol),
        "loud": loud_months(s.change, R),
        "yearly": {
            str(y): {
                "change": float(g.change.sum() * 100),
                "fixed": float(g.fixed.sum() * 100),
                "days": int(len(g)),
            }
            for y, g in s.groupby(s.index.year)
        },
        "check": {
            "fixed_alg_diff": abs(fixed_alg - float(ann.fixed)),
            "change_alg_diff": abs(change_alg - float(ann.change)),
        },
    }
    for kind in ("share", "full"):
        f, c = out["slot"][f"{kind}_fixed"], out["slot"][f"{kind}_change"]
        out["slot"][f"{kind}_sign_flip"] = bool(np.sign(c) != np.sign(out["change"]))
        out["slot"][f"{kind}_lead_flip"] = bool(
            (abs(c) > abs(f)) != (abs(out["change"]) > abs(out["fixed"]))
        )
    return out


def signal_books(spy):
    names = sorted(
        {Path(p).parts[-3] for p in glob.glob(str(RUNS / "*/*/scores.parquet"))} - LATER
    )
    out = []
    for name in names:
        m, run, W, R, err, cost = book(name)
        s, wbar = split(W, R)
        row = measures(W, R, s, wbar, cost, spy)
        ev = json.loads((run / "signal_eval.json").read_text())["primary"]
        verdict = json.loads((run / "stages/06_verdict/verdict.json").read_text())
        spec = yaml.safe_load((SPECS / name / "signal.yaml").read_text())
        row.update(
            name=name,
            card=", ".join(spec.get("idea_ids") or []),
            scope=m.scope,
            recorded={
                "verdict": verdict["verdict"],
                "ic": ev["mean"],
                "ic_t": ev["tstat"],
                "failed": [k for k, v in verdict["checks"].items() if not v["passed"]],
            },
        )
        row["check"]["gross_error"] = err
        out.append(row)
        print(
            f"{name[:34]:35} Sharpe {row['sharpe']:5.2f} = {row['fixed']:5.2f} + {row['change']:5.2f} err {err:.0e}"
        )
    return out


def pool_books(spy):
    out = []
    for name, run_id in POOL.items():
        run = POOL_RUNS / run_id
        stage = run / "stages"
        w = pd.read_parquet(stage / "05_portfolio/effective_weights.parquet")
        net = pd.read_parquet(stage / "05_portfolio/vectorized_returns.parquet")["net"]
        px = pd.read_parquet(stage / "01_data/prices.parquet").sort_index()
        rf = pd.read_parquet(stage / "01_data/rf_daily.parquet")["rf"]
        rf = rf.reindex(w.index).ffill().fillna(0.0)
        cols = list(w.columns)
        px = px[cols]
        text = (run / "manifest_snapshot.yaml").read_text()
        if "execution_convention: t+1_open" in text:
            op = pd.read_parquet(stage / "01_data/opens.parquet").reindex(
                index=px.index, columns=cols
            )
            gap = (op / px.shift(1) - 1.0).reindex(w.index)
            intra = (px / op - 1.0).reindex(w.index)
            gross = (w.shift(1).fillna(0.0) * gap).fillna(0.0).sum(axis=1) + (
                w * intra
            ).fillna(0.0).sum(axis=1)
            ret = gap.fillna(0.0).where(intra.notna()) + intra
        else:
            ret = px.ffill().pct_change(fill_method=None).reindex(w.index)
            gross = (w * ret).sum(axis=1)
        invested = w.sum(axis=1)
        # costs (and any borrowing spread) = what the record lost against weights x returns plus interest on spare cash
        cost = gross + (1.0 - invested) * rf - net.reindex(w.index)
        start = w.abs().sum(axis=1).gt(1e-12).idxmax()
        R = ret.sub(rf, axis=0).loc[start:]
        W = w.loc[start:]
        total = gross.loc[start:] - (invested * rf).loc[start:]
        s, wbar = split(W, R, total=total)
        row = measures(W, R, s, wbar, cost.loc[start:], spy)
        # the second method uses weights x returns; the recorded total also holds the overnight leg
        row["check"]["gross_error"] = None
        row["check"]["min_cost_day"] = float(cost.min())
        row["check"]["second_method_applies"] = bool(
            float(((W * R).sum(axis=1) - total).abs().max()) < 1e-10
        )
        row.update(name=name, run_id=run_id, card="", scope="pool")
        out.append(row)
        print(
            f"{name[:34]:35} Sharpe {row['sharpe']:5.2f} = {row['fixed']:5.2f} + {row['change']:5.2f} min cost {cost.min():.1e}"
        )
    return out


#: books whose signal reads CME futures curves: their numbers stay on this Mac (page and data/ only)
LOCAL = {"commodity_carry_xs_idea053", "policy_path_zq_idea050"}
TRIO = ("tsmom_12_1_track_a", "ewmac_multi_track_a", "breakout_multi_track_a")
#: the two classes the page's words name for the trend books; every asset they hold is in one of them
CLASSES = {
    "stock_bond": "SPY IWM EFA EEM EWJ SHY IEF TLT TIP LQD HYG EMB".split(),
    "metal_commodity": "GLD SLV DBO USO CPER DBA GSG".split(),
}


def derived(books, pool):
    """The figures the page's sentences quote that sit across books, computed once here."""
    by = {b["name"]: b for b in books + pool}
    out = {"n_books": len(books), "n_pool": len(pool)}

    def span(key, get):
        v = [get(by[n]) for n in TRIO]
        out[f"trio_{key}_min"], out[f"trio_{key}_max"] = min(v), max(v)

    span("change", lambda b: b["change"])
    span("fixed", lambda b: b["fixed"])
    span("sharpe", lambda b: b["sharpe"])
    span("known", lambda b: b["known"]["fixed_known"])
    span("known_full", lambda b: b["known"]["fixed_full"])
    span("bad_change", lambda b: b["worst"]["change"]["bad"])
    span("other_change", lambda b: b["worst"]["change"]["other"])
    span("bad_total", lambda b: b["worst"]["total"]["bad"])
    span("bad_wo1", lambda b: b["worst"]["change"]["bad_without_largest"])
    span("exc_change", lambda b: b["worst_ex_crisis"]["change"]["bad"])
    span("exc_total", lambda b: b["worst_ex_crisis"]["total"]["bad"])
    span("full_change", lambda b: b["slot"]["full_change"])
    span("share_change", lambda b: b["slot"]["share_change"])
    span("full_bad_change", lambda b: b["worst_slot"]["full"]["change"]["bad"])
    span("left", lambda b: b["left"])
    span("y2009", lambda b: b["yearly"]["2009"]["change"])
    # of the three books' average return together: the constant positions, and those in each class
    total = sum(by[n]["total_pct"] for n in TRIO)
    out["trio_share_fixed"] = sum(by[n]["fixed_pct"] for n in TRIO) / total
    held_assets = {a for n in TRIO for a in by[n]["by_asset"]}
    assert held_assets <= {a for c in CLASSES.values() for a in c}, held_assets
    for key, assets in CLASSES.items():
        part = sum(by[n]["by_asset"].get(a, 0.0) for n in TRIO for a in assets)
        out[f"trio_share_{key}"] = part / total
    out["n_change_t2"] = sum(b["t_change"] >= 1.96 for b in books)
    out["n_change_positive"] = sum(b["change"] > 0 for b in books)
    out["n_change_above_fixed"] = sum(abs(b["change"]) > abs(b["fixed"]) for b in books)
    out["largest_gross_error"] = max(b["check"]["gross_error"] for b in books)
    out["largest_method_diff"] = max(
        max(b["check"]["fixed_alg_diff"], b["check"]["change_alg_diff"]) for b in books
    )
    rest = [b for b in books if b["name"] not in LOCAL]
    out["n20_books"] = len(rest)
    out["n20_change_t2"] = sum(b["t_change"] >= 1.96 for b in rest)
    out["n20_change_positive"] = sum(b["change"] > 0 for b in rest)
    out["n20_change_above_fixed"] = sum(
        abs(b["change"]) > abs(b["fixed"]) for b in rest
    )
    d = by["dollar_trend_idea051"]["big"]
    out["dollar_best5_share"] = 1 - d["without_best5"] / d["change_sharpe"]
    out["dollar_best5_sum"] = sum(v for _, v in d["best5"])
    return out


def main():
    spy = pd.read_parquet(SPY_FILE).set_index("session_date")["ret_total"]
    spy.index = pd.to_datetime(spy.index)
    books = signal_books(spy)
    pool = pool_books(spy)
    for b in books + pool:
        change = [e["change"] for e in b["episodes"].values()]
        b["sell_offs"] = {
            "n": len(change),
            "positive": sum(v > 0 for v in change),
            "sum": sum(change),
            "without_best": sum(change) - max(change) if change else 0.0,
        }
    results = {
        "made": str(pd.Timestamp.now(tz="Asia/Singapore").date()),
        "books": books,
        "pool": pool,
        "by": {b["name"]: b for b in books + pool},
        "d": derived(books, pool),
        "left_out": LEFT_OUT,
    }
    (HERE / "data").mkdir(exist_ok=True)
    (HERE / "data/results.json").write_text(json.dumps(results, indent=1))
    worst = {
        k: max(b["check"][k] for b in books)
        for k in ("gross_error", "fixed_alg_diff", "change_alg_diff")
    }
    print("largest differences over the screen books:", worst)


if __name__ == "__main__":
    main()
