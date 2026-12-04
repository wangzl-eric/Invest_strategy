# 2026-12-04: created by researcher afml-etf-meta, assignment G50 (owner decision DX69). Definitions: plan.md s.20.
"""G49's books at their actual positions: checks, statistics, event case studies and tear sheets.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_walkthrough/deliverable/build.py

Reads the saved run (../data/<primary>/), SPY and the panel G49 read (same loader, same clock); no refit.
Writes the result tables beside this file. The page is built by page.py from those tables.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
sys.path.insert(0, str(STUDY))

import run_walkthrough as run  # noqa: E402  (G49's own book and cost functions)
import walk  # noqa: E402

PRIMARIES = walk.PRIMARIES
BOOKS = ["primary", "gate_logistic", "gate_hgb", "sized_logistic", "sized_hgb"]
SERIES = BOOKS + ["spy", "equal_weight"]
BEST_GATE = {"trend": "gate_hgb", "reversion": "gate_logistic"}  # as G49 reported
NAME = {
    "primary": "主信号本身",
    "gate_logistic": "门控·逻辑回归",
    "gate_hgb": "门控·HGB",
    "sized_logistic": "按概率定大小·逻辑",
    "sized_hgb": "按概率定大小·HGB",
    "spy": "SPY（一直持有）",
    "equal_weight": "等权持有（104 只）",
}
PRIMARY_NAME = {"trend": "趋势主信号（SMA50/200）", "reversion": "均值回归主信号（布林带）"}
TOL = 1e-6

GROUPS = {
    "美股大盘与风格": (
        "us_equity_large us_equity_small us_quality us_min_vol us_value us_small_value us_growth "
        "us_momentum us_dividend us_midcap us_equal_weight"
    ),
    "国家与地区股票": (
        "dev_ex_us_equity em_equity japan_equity europe_equity india_equity china taiwan korea brazil mexico "
        "canada uk germany france switzerland australia hong_kong south_africa singapore italy spain "
        "latin_america asia_ex_japan vietnam saudi_arabia indonesia china_internet"
    ),
    "债券": (
        "ust_short ust_belly ust_intermediate ust_long ust_strips tips ig_credit hy_credit em_debt_usd "
        "em_local_debt mbs munis floating_rate bank_loans convertibles preferreds us_aggregate"
    ),
    "商品": "gold silver crude_oil copper agriculture broad_commodity natural_gas wheat platinum palladium",
}
SECTORS = "美股行业与主题"  # every other bucket
GROUP_ORDER = ["美股大盘与风格", SECTORS, "国家与地区股票", "债券", "商品"]


def ticker_groups() -> list:
    """[(group, [tickers in alphabetical order])] for the 104 core ETFs."""
    u = yaml.safe_load(open("config/universe/core_etfs.yaml"))
    core = [e for e in u["etfs"] if e["role"] == "core"]
    lookup = {b: g for g, text in GROUPS.items() for b in text.split()}
    unknown = set(lookup) - {e["bucket"] for e in core}
    assert not unknown, unknown
    found = {g: [] for g in GROUP_ORDER}
    for e in core:
        found[lookup.get(e["bucket"], SECTORS)].append(e["ticker"])
    return [(g, sorted(found[g])) for g in GROUP_ORDER]


def load_panel() -> dict:
    data = walk.load_real()
    metrics = {
        p: json.loads((STUDY / "data" / p / "metrics.json").read_text())
        for p in PRIMARIES
    }
    d = {m["fracdiff_d"] for m in metrics.values()}
    y0 = {m["first_oos_year"] for m in metrics.values()}
    assert len(d) == 1 and len(y0) == 1
    d, y0 = d.pop(), y0.pop()
    eligible = walk.build_events(data, d, labels=False)["eligible"]  # features only
    return {"data": data, "eligible": eligible, "mkt": walk.Market(data, eligible, y0)}


def saved_events(folder: Path, mkt: walk.Market) -> pd.DataFrame:
    """The out-of-sample events as saved, with their calendar positions."""
    t = pd.read_csv(folder / "trades.csv.gz", parse_dates=["t0", "t1"])
    t["p0"] = mkt.cal.get_indexer(t["t0"])
    t["p1"] = mkt.cal.get_indexer(t["t1"])
    assert (t["p0"] >= 0).all() and (t["p1"] >= 0).all()
    return t


def rebuild(panel: dict, primary: str) -> dict:
    """Rebuild every book from the saved events and prove it is the run's own (plan.md s.20.3)."""
    mkt, data = panel["mkt"], panel["data"]
    folder = STUDY / "data" / primary
    z = np.load(folder / "positions.npz")
    assert list(z["dates"]) == list(mkt.dates.strftime("%Y-%m-%d"))
    assert list(z["tickers"]) == mkt.columns
    assert np.array_equal(z["n_eligible"], mkt.n_eligible.astype(np.int16))
    daily = pd.read_csv(folder / "daily.csv.gz")
    assert list(daily["date"]) == list(mkt.earn_dates.strftime("%Y-%m-%d"))
    saved = pd.read_csv(folder / "books.csv")
    oos = saved_events(folder, mkt)

    checks = {}
    worst_series = worst_stats = 0.0
    for scope in run.SCOPES:
        books = run.scoped(mkt, data, oos, scope)
        for name, w in books["scaled"].items():
            p = mkt.pnl(w)
            for key in ("total", "exposure"):
                gap = np.abs(p[key] - daily[f"{scope}__{name}__{key}"].to_numpy()).max()
                worst_series = max(worst_series, float(gap))
        for name, w in books["raw"].items():
            s = walk.stats(mkt.pnl(w), np.ones(len(mkt.dates), bool))
            row = saved[
                (saved["scope"] == scope)
                & (saved["book"] == name)
                & (saved["scaling"] == "unscaled")
                & (saved["period"] == "all")
            ]
            assert len(row) == 1, (scope, name)
            for key in ("sharpe_net", "cagr", "max_drawdown", "avg_exposure"):
                worst_stats = max(worst_stats, abs(s[key] - float(row[key].iloc[0])))
        if scope == "all":
            everything = books
    side = oos["side"].to_numpy(float)
    mismatched = 0
    for name in BOOKS:
        a = everything["inc"].signal(side * everything["sizes"][name])
        mismatched += int((np.round(100 * a).astype(np.int8) != z[name]).sum())
    primary_gap = float(
        np.abs(
            mkt.pnl(everything["raw"]["primary"])["total"]
            - daily["all__primary__total"].to_numpy()
        ).max()
    )
    checks = {
        "positions_cells_differing": mismatched,
        "positions_cells_compared": int(len(BOOKS) * len(mkt.dates) * len(mkt.columns)),
        "equal_gross_series_max_abs_gap": worst_series,
        "unscaled_stats_max_abs_gap": worst_stats,
        "primary_actual_vs_saved_max_abs_gap": primary_gap,
    }
    print(primary, checks)
    assert mismatched == 0, checks
    assert max(worst_series, worst_stats, primary_gap) < TOL, checks
    weights = {n: everything["raw"][n] for n in BOOKS}
    weights["equal_weight"] = everything["raw"]["equal_weight"]
    return {"weights": weights, "positions": {n: z[n] for n in BOOKS}, "checks": checks}


def daily_actual(panel: dict, built: dict) -> pd.DataFrame:
    """Return-day table: total return and exposures of every book at actual positions, plus the benchmarks."""
    mkt, data = panel["mkt"], panel["data"]
    out = {
        "date": mkt.earn_dates.strftime("%Y-%m-%d"),
        "position_date": mkt.dates.strftime("%Y-%m-%d"),
        "rf": mkt.rf,
    }
    spy = data["tr"]["SPY"]
    fwd = (spy.shift(-1) / spy - 1).iloc[mkt.start : mkt.end].to_numpy(float)
    assert np.isfinite(fwd).all()
    out["spy__total"] = fwd
    out["spy__gross"] = np.ones(len(fwd))
    out["spy__net"] = np.ones(len(fwd))
    for name, w in built["weights"].items():
        out[f"{name}__total"] = mkt.pnl(w)["total"]
        out[f"{name}__gross"] = np.abs(w).sum(axis=1)
        out[f"{name}__net"] = w.sum(axis=1)
    return pd.DataFrame(out)


def equity(total: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Growth of 1 and the drawdown from the running peak (the start counts as a peak)."""
    e = np.cumprod(1 + total)
    return e, e / np.maximum.accumulate(np.maximum(e, 1.0)) - 1


def order_costs(mkt: walk.Market, w: np.ndarray) -> dict:
    """Why a small book pays much: the same cost model, split into orders at the per-order minimum or not."""
    p = mkt.pnl(w)
    notional = np.abs(np.diff(w, axis=0, prepend=0.0)) * mkt.cost_model.nav
    with np.errstate(invalid="ignore", divide="ignore"):
        shares = np.nan_to_num(np.where(notional > 0, notional / mkt.price, 0.0))
    traded = notional > 0
    at_minimum = traded & (
        shares * mkt.cost_model.per_share <= mkt.cost_model.min_per_order
    )
    years = len(mkt.dates) / 252
    x = p["gross_excess"]
    return {
        "sharpe_before_costs": float(x.mean() / x.std(ddof=1) * np.sqrt(252)),
        "cost_per_year": float(p["cost"].sum() / years),
        "borrow_per_year": float(p["borrow"].sum() / years),
        "orders_per_year": float(traded.sum() / years),
        "median_order_usd": float(np.median(notional[traded])),
        "orders_at_minimum_fee": float(at_minimum.sum() / traded.sum()),
    }


def statistics(frame: pd.DataFrame, trades: pd.DataFrame) -> pd.DataFrame:
    """quantstats on actual-position returns, each checked against the plain formula (plan.md s.20.6)."""
    import quantstats as qs

    index = pd.DatetimeIndex(frame["date"])
    rf = frame["rf"].to_numpy()
    rows = []
    for name in SERIES:
        total = pd.Series(frame[f"{name}__total"].to_numpy(), index=index)
        excess = total - rf
        # a flat day earns exactly rf: round the float noise away before counting hits
        excess = excess.where(excess.abs() > 1e-12, 0.0)
        row = {
            "book": name,
            "sharpe": qs.stats.sharpe(excess),
            "sortino": qs.stats.sortino(excess),
            "annual_return": qs.stats.cagr(total),
            "volatility": qs.stats.volatility(total),
            "max_drawdown": qs.stats.max_drawdown(total),
            "calmar": qs.stats.calmar(total),
            "hit_rate_days": qs.stats.win_rate(excess),
            "avg_gross": float(frame[f"{name}__gross"].mean()),
            "avg_net": float(frame[f"{name}__net"].mean()),
            "final_equity": float(np.prod(1 + total)),
            "total_return": float(np.prod(1 + total) - 1),
        }
        e, dd = equity(total.to_numpy())
        x = excess.to_numpy()
        plain = {
            "sharpe": x.mean() / x.std(ddof=1) * np.sqrt(252),
            "sortino": x.mean()
            / np.sqrt((x[x < 0] ** 2).sum() / len(x))
            * np.sqrt(252),
            "annual_return": e[-1] ** (252 / len(e)) - 1,
            "volatility": total.std(ddof=1) * np.sqrt(252),
            "max_drawdown": dd.min(),
            "hit_rate_days": (x > 0).sum() / (x != 0).sum(),
        }
        for key, value in plain.items():
            assert abs(row[key] - value) < 1e-9, (name, key, row[key], value)
        if name in BOOKS:
            size = trades[f"size_{name[6:]}"] if name.startswith("sized_") else None
            if name == "primary":
                size = pd.Series(1.0, index=trades.index)
            elif name.startswith("gate_"):
                size = (trades[f"p_{name[5:]}"] > 0.5).astype(float)
            taken = trades[size > 0]
            row["trades_taken"] = int(len(taken))
            row["trade_hit_rate"] = float((taken["ret"] > 0).mean())
        rows.append(row)
    return pd.DataFrame(rows)


def cases(frame: pd.DataFrame, events: dict, gate: str) -> tuple[pd.DataFrame, list]:
    """Per event: returns and drawdowns before, during and after, and the pre-listed position facts."""
    spy_dates = list(frame["position_date"])  # closes the events were found on
    close = np.concatenate([[1.0], np.cumprod(1 + frame["spy__total"].to_numpy())])
    closes = spy_dates + [frame["date"].iloc[-1]]
    rows, facts = [], []
    for e in events["events"]:
        i, j = closes.index(e["peak"]), closes.index(e["trough"])
        lo, hi = closes.index(e["window_start"]), closes.index(e["window_end"])
        assert abs(close[j] / close[i] - 1 - e["spy_return"]) < 2e-6
        # return row k is earned from close k to close k + 1
        segments = {"before": (lo, i), "during": (i, j), "after": (j, hi)}
        for name in SERIES:
            row = {"event": e["id"], "book": name}
            for label, (a, b) in segments.items():
                path = np.concatenate(
                    [[1.0], np.cumprod(1 + frame[f"{name}__total"].to_numpy()[a:b])]
                )
                row[f"{label}_return"] = float(path[-1] - 1)
                row[f"{label}_max_drawdown"] = float(
                    (path / np.maximum.accumulate(path) - 1).min()
                )
                row[f"{label}_sessions"] = int(b - a)
            rows.append(row)
        fact = {"event": e["id"], "segments": segments, "window": [lo, hi]}
        for book in ("primary", gate):
            net = frame[f"{book}__net"].to_numpy()
            gross = frame[f"{book}__gross"].to_numpy()
            fact[book] = {
                "net_at_peak": float(net[i]),
                "gross_at_peak": float(gross[i]),
                "net_during": float(net[i:j].mean()),
                "gross_during": float(gross[i:j].mean()),
                "net_at_trough": float(net[min(j, len(net) - 1)]),
                "gross_at_trough": float(gross[min(j, len(gross) - 1)]),
                "gross_before": float(gross[lo:i].mean()),
            }
        net = frame["primary__net"].to_numpy()
        short = [k for k in range(i + 1, j + 1) if k < len(net) and net[k] < 0]
        if net[i] < 0:
            fact["first_net_short"] = {"state": "at_peak"}
        elif short:
            k = short[0]
            done = (close[k] / close[i] - 1) / (close[j] / close[i] - 1)
            fact["first_net_short"] = {
                "state": "later",
                "date": closes[k],
                "sessions_after_peak": int(k - i),
                "spy_fall_done": float(done),
            }
        else:
            fact["first_net_short"] = {"state": "never"}
        facts.append(fact)
    return pd.DataFrame(rows), facts


def sentences(event: dict, fact: dict, table: pd.DataFrame, gate: str) -> list:
    """The same three plain sentences for every event, from the facts listed in plan.md s.20.7."""
    t = table[table["event"] == event["id"]].set_index("book")["during_return"]
    p, g = fact["primary"], fact[gate]
    first = fact["first_net_short"]
    one = (
        f"主信号在高点当天净敞口 {p['net_at_peak']:+.0%}（总敞口 {p['gross_at_peak']:.0%}），"
        f"下跌期间平均净 {p['net_during']:+.0%}，低点当天净 {p['net_at_trough']:+.0%}。"
    )
    if first["state"] == "at_peak":
        two = "它在高点当天就已经是净空。"
    elif first["state"] == "never":
        two = "从高点到低点，它一天都没有转为净空。"
    else:
        two = (
            f"它在高点后第 {first['sessions_after_peak']} 个交易日（{first['date']}）第一次转为净空，"
            f"那时 SPY 已经走完整段跌幅的 {first['spy_fall_done']:.0%}。"
        )
    share = g["gross_during"] / p["gross_during"] if p["gross_during"] > 0 else np.nan
    three = (
        f"{NAME[gate]}下跌期间平均总敞口 {g['gross_during']:.0%}，是主信号（{p['gross_during']:.0%}）的 {share:.0%}；"
        f"期间收益：门控 {t[gate]:+.1%}，主信号 {t['primary']:+.1%}，SPY {t['spy']:+.1%}，等权持有 {t['equal_weight']:+.1%}。"
    )
    return [one, two, three]


def tear_sheet(frame: pd.DataFrame, primary: str, out: Path) -> None:
    """quantstats HTML tear sheet of the best gate against SPY, actual positions (constant average rf)."""
    import quantstats as qs

    gate = BEST_GATE[primary]
    index = pd.DatetimeIndex(frame["date"])
    book = pd.Series(frame[f"{gate}__total"].to_numpy(), index=index, name=gate)
    spy = pd.Series(frame["spy__total"].to_numpy(), index=index, name="SPY")
    rf = float(np.prod(1 + frame["rf"]) ** (252 / len(frame)) - 1)
    label = "趋势" if primary == "trend" else "均值回归"
    qs.reports.html(
        book,
        benchmark=spy,
        rf=rf,
        title=f"回测，不是持仓，不是建议 | {label} · {NAME[gate]} 对 SPY（实际仓位）",
        output=str(out),
        periods_per_year=252,
        match_dates=False,
    )
    text = out.read_text(encoding="utf-8")
    out.write_text(
        "\n".join(line.rstrip() for line in text.rstrip().split("\n")) + "\n",
        encoding="utf-8",
    )


def main(tear: bool = True) -> dict:
    events = json.loads((HERE / "events.json").read_text(encoding="utf-8"))
    panel = load_panel()
    summary = {
        "rf_annual": None,
        "tickers": panel["mkt"].columns,
        "primaries": {},
    }
    for primary in PRIMARIES:
        folder = HERE / primary
        folder.mkdir(exist_ok=True)
        built = rebuild(panel, primary)
        frame = daily_actual(panel, built)
        run.table(folder / "daily_actual.csv.gz", frame)
        trades = pd.read_csv(STUDY / "data" / primary / "trades.csv.gz")
        stats = statistics(frame, trades)
        costs = {n: order_costs(panel["mkt"], w) for n, w in built["weights"].items()}
        stats = stats.join(pd.DataFrame(costs).T, on="book")
        run.table(folder / "stats.csv", stats)
        gate = BEST_GATE[primary]
        table, facts = cases(frame, events, gate)
        run.table(folder / "cases.csv", table)
        for e, fact in zip(events["events"], facts):
            fact["sentences"] = sentences(e, fact, table, gate)
        run.dump(
            folder / "case_facts.json",
            {"best_gate": gate, "checks": built["checks"], "events": facts},
        )
        if tear:
            tear_sheet(frame, primary, HERE / f"tearsheet_{primary}_{gate}.html")
        summary["rf_annual"] = float(np.prod(1 + frame["rf"]) ** (252 / len(frame)) - 1)
        summary["primaries"][primary] = {"stats": stats, "cases": table, "facts": facts}
        print(stats.drop(columns=["final_equity"]).round(3).to_string(index=False))
        for e, fact in zip(events["events"], facts):
            print(e["id"], e["name"], "|", " ".join(fact["sentences"]))
    return summary


if __name__ == "__main__":
    import matplotlib

    matplotlib.use(
        "Agg"
    )  # here, not in tear_sheet: the notebook keeps its inline backend
    main(tear="--no-tear" not in sys.argv)
