# 2026-12-14: created by researcher base-book-components (lead goal G134). Plan: plan.md (committed first).
"""Base book plus an action when the alarm rings, on the training period only (DX136).

    DATA_LAKE_ROOT=<main checkout>/data_lake PYTHONPATH=. python <this folder>/bench.py --runs-dir <data/backtest_runs>

A row = an alarm (1/0 at each close, from what was public then) and an action (``Action``: the targets to hold while it is
on, and a hedge bought at its start). Trades are at the next open. Writes ``results/daily.csv.gz``, ``results/run.json`` and
one line per new run in ``sandbox_log.jsonl``. No trial, no ledger row. Nothing after :data:`CLOCK` is read.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Callable, Optional, Sequence

import numpy as np
import pandas as pd

from knowledge.shared.eda.data import train_end

HERE = Path(__file__).resolve().parent
OUT, LOG = HERE / "results", HERE / "sandbox_log.jsonl"
CLOCK = train_end()  # 2021-12-31; on purpose there is no argument that moves it
G120 = HERE.parent / "2026-12-12_base_book_components"
BOOKS = {"trend": "TD", "core": "none"}  # G120's names
CREDIT, FUNDS = ["LQD", "HYG", "EMB"], ["LQD", "HYG", "EMB", "TIP"]
HEDGE_BP = {"VIXY": 10.0}  # one way, ASSUMED: nobody has measured it
DEEP, WAIT, APART, HOLD = 1.10, 10, 21, 20
FROM = "2008-06-06"  # first close of the studies behind A and deep


def module(folder: Path, name: str):
    spec = importlib.util.spec_from_file_location(
        f"{folder.name[11:]}_{name}", folder / f"{name}.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def locked(frame):
    """``frame`` itself, or an error when it holds a row after the training period."""
    if len(frame) and pd.DatetimeIndex(frame.index).max() > CLOCK:
        raise ValueError(
            f"a row of {frame.index.max()}: the bench reads to {CLOCK.date()} only"
        )
    return frame


# ------------------------------------------------------------------------------------------------ actions
@dataclass(frozen=True)
class Day:
    """What an action may look at: one close while the alarm is on."""

    date: pd.Timestamp
    start: pd.Timestamp  # the close at which this alarm went on
    base: pd.Series  # the book's own risky targets now
    base_at_start: pd.Series
    past: Callable[[pd.Timestamp], pd.DataFrame]  # daily returns over cash to a close
    ratio: pd.Series  # VIX / VIX3M as known, from the alarm's first close to this one


def credit_to_treasuries(day: Day) -> pd.Series:
    """Sell LQD, HYG, EMB; hold more IEF, with the 63-session volatility of what was sold at the alarm."""
    last = day.past(day.start).tail(63)
    sold = last[CREDIT].fillna(0.0) @ day.base_at_start[CREDIT]
    row = day.base.copy()
    row[CREDIT] = 0.0
    row["IEF"] += float(sold.std(ddof=0) / last["IEF"].std(ddof=0))
    return row


def two_steps(day: Day) -> pd.Series:
    """Half of the four funds at the alarm, none once the ratio has reached 1.10 in this alarm."""
    row = day.base.copy()
    row[FUNDS] *= 0.0 if day.ratio.max() >= DEEP else 0.5
    return row


def untouched(day: Day) -> pd.Series:
    return day.base


@dataclass(frozen=True)
class Row:
    key: str
    alarm: str  # name in ``alarms``
    action: Callable[[Day], pd.Series]
    hedge: Optional[str] = None
    size: float = 0.0  # of NAV at the purchase, then held in shares
    reference: bool = False  # shown beside, cannot be picked
    definition: str = ""


ROWS = (
    Row(
        "A",
        "pair_new_low",
        credit_to_treasuries,
        definition="PR 307 candidate.json dates; credit sold, IEF of the same 63-session volatility; 20 sessions",
    ),
    Row(
        "B",
        "curve",
        untouched,
        "VIXY",
        0.01,
        definition="PR 309 vixy_1pct: two closes inverted, off after five; VIXY 1% of NAV at 10 bp one way",
    ),
    Row(
        "two_steps",
        "curve",
        two_steps,
        reference=True,
        definition="PR 309 two_steps: keep 50% of LQD HYG EMB TIP, 0% from a ratio of 1.10",
    ),
    Row(
        "deep",
        "deep",
        credit_to_treasuries,
        reference=True,
        definition="PR 310 deep_rule: first 1.10 within ten sessions of an alarm, 20 sessions, action of A",
    ),
)


# ------------------------------------------------------------------------------------------------ alarms
def from_dates(spells: Sequence[Sequence[str]], days: pd.DatetimeIndex) -> pd.Series:
    """1 from the close ``on`` to the close before ``back``."""
    out = pd.Series(0, index=days)
    for on, back in spells:
        if pd.Timestamp(on) not in days or pd.Timestamp(back) not in days:
            raise ValueError(f"{on} or {back} is not a session to {CLOCK.date()}")
        out.loc[pd.Timestamp(on) : pd.Timestamp(back)] = 1
        out.loc[pd.Timestamp(back)] = 0
    return out


def deep_alarm(ratio: pd.Series) -> pd.Series:
    """Alarms: closes at 1 or above, 21 sessions apart. On at the first 1.10 within ten sessions, for 20."""
    r = ratio.loc[FROM:].to_numpy(float)
    rows: list[int] = []
    for i in np.flatnonzero(r >= 1.0):
        if (not rows or i - rows[-1] >= APART) and i + APART < len(r):
            rows.append(int(i))
    out, free = np.zeros(len(r), int), 0
    for i in rows:
        for t in range(max(i, free), min(i + WAIT + 1, len(r) - HOLD - 1)):
            if r[t] >= DEEP:
                out[t : t + HOLD], free = 1, t + HOLD + 1
                break
    return pd.Series(out, index=ratio.loc[FROM:].index).reindex(
        ratio.index, fill_value=0
    )


def spells(on: pd.Series) -> list[tuple[int, int]]:
    """(row of the first close on, row of the first close off) of each alarm; the end may be len(on)."""
    f = on.to_numpy().astype(int)
    a = np.flatnonzero(np.diff(np.r_[0, f]) == 1)
    b = np.flatnonzero(np.diff(np.r_[f, 0]) == -1) + 1
    return list(zip(a.tolist(), b.tolist()))


# ------------------------------------------------------------------------------------------------ the book
def daily_pass(ctx, base: pd.DataFrame, tiers: tuple, row: Optional[Row]):
    """The allocator's daily loop with the alarm inside it (``variants.daily_pass`` with a general action).

    Returns the targets (cash leg added; a hedge is paid from it) and the decision dates of the row's own trades.
    """
    px, cash, names = ctx.universe, ctx.cash, list(base.columns)
    rets = px.ffill().pct_change(fill_method=None)[names + cash].fillna(0.0)
    on = ctx.alarms[row.alarm] if row else None
    state, held, own, was, nav = ctx.tier_state(tiers, ctx.rules), None, None, None, 1.0
    issued, paid, trades, start, at_start = {}, {}, [], None, None
    for d in px.index[px.index >= base.index[0]]:
        event = None
        if held is not None:
            nav *= 1.0 + float((held * rets.loc[d, held.index]).sum())
            event = state.step(nav)
        new = d in base.index
        if new:
            own = base.loc[d]
        live = bool(on.loc[d]) if on is not None else False
        target = own
        if live:
            if start is None:
                start, at_start = d, own
            target = row.action(
                Day(d, start, own, at_start, ctx.past, ctx.ratio.loc[start:d])
            )
        else:
            start = None
        hedge = row.size if live and row.hedge and ctx.trades(row.hedge, d) else 0.0
        now = (live, hedge, tuple(target - own))
        acted = now != was and (live or (was is not None and was[0]))
        if new or event or acted:
            full = target * state.mult
            issued[d], paid[d], held = full, hedge, ctx.with_cash(full, d, px, cash)
        if acted:
            trades.append(d)
        was = now
    targets = ctx.add_cash(
        pd.DataFrame(issued).T.reindex(columns=names).fillna(0.0), px, cash
    )
    for d, h in paid.items():  # the hedge is bought with the money in the cash ETF
        for c in cash:
            take = min(h, float(targets.at[d, c]) if c in targets else 0.0)
            if take > 0:
                targets.at[d, c] -= take
                h -= take
    return targets.reindex(px.index), trades


def add_hedge(
    net: pd.Series,
    weights: pd.Series,
    orders: Sequence[tuple[int, int]],
    size: float,
    bars: pd.DataFrame,
    fee: Callable[[float, float], float],
    rf: pd.Series,
    spread: float,
) -> tuple[pd.Series, pd.Series]:
    """The book's net return with a hedge held in shares on top: (return, the hedge's own part).

    ``weights``: sum of the book's weights. ``orders``: positions (in ``net``) of the opens that buy and sell.
    ``bars``: ``open``, ``close`` as traded, ``ret`` total return. ``fee(share of NAV, price)`` one way.
    """
    buys, sells = {a for a, _ in orders}, {b for _, b in orders}
    intra = bars["close"] / bars["open"] - 1.0
    gap = (1.0 + bars["ret"]) / (1.0 + intra) - 1.0
    total, part, h = net.copy(), pd.Series(0.0, index=net.index), 0.0
    for t, d in enumerate(net.index):
        if h == 0.0 and t not in buys:
            continue
        gain = cost = 0.0
        if t in sells:
            gain = h * gap.loc[d]
            cost, h = fee(h + gain, bars.at[d, "open"]), 0.0
        if t in buys:
            cost += fee(size, bars.at[d, "open"])
            gain += size * intra.loc[d]
            value = size * (1 + intra.loc[d])
        elif h:
            gain, value = h * bars.at[d, "ret"], h * (1 + bars.at[d, "ret"])
        else:
            value = 0.0
        held = size if t in buys else h
        idle = 1.0 - float(weights.loc[d])
        borrowed = max(0.0, held - max(idle, 0.0))
        part.loc[d] = gain - cost - held * rf.loc[d] - borrowed * spread / 252
        total.loc[d] = net.loc[d] + part.loc[d]
        h = value / (1 + total.loc[d])
    return total, part


def run_row(ctx, book: str, row: Optional[Row]) -> SimpleNamespace:
    """Daily net returns of one row on one baseline (``row=None``: the baseline)."""
    from alpha_research.review.engine import run_weights_backtest

    base = ctx.base[book]
    w, trades = daily_pass(ctx, base, ctx.tiers if book == "trend" else (), row)
    w = w.reindex(columns=ctx.universe.columns)
    issued = w.notna().any(axis=1)
    w.loc[issued] = w.loc[issued].fillna(0.0)
    res = {
        m: run_weights_backtest(w, ctx.universe, **ctx.engine_kw(m)) for m in (1.0, 3.0)
    }
    net, dear = res[1.0].daily_returns, res[3.0].daily_returns
    at = ctx.universe.index.get_indexer(trades) + 1
    fills = ctx.universe.index[at[at < len(ctx.universe)]]
    net_3x = net.where(~net.index.isin(fills), dear)
    part = pd.Series(0.0, index=net.index)
    if row and row.hedge:
        first = net.index[0]
        orders = []
        for a, b in spells(ctx.alarms[row.alarm]):
            day = ctx.universe.index
            if not ctx.trades(row.hedge, day[a]) or day[a] < first:
                continue
            orders.append(
                (
                    net.index.get_loc(day[a + 1]),
                    net.index.get_loc(day[b + 1]) if b + 1 < len(day) else len(net),
                )
            )
        gross = res[1.0].weights.sum(axis=1)
        out = []
        for mult, series in ((1.0, net), (3.0, net_3x)):
            fee = ctx.hedge_fee(row.hedge, mult)
            out.append(
                add_hedge(
                    series,
                    gross,
                    orders,
                    row.size,
                    ctx.hedge[row.hedge],
                    fee,
                    ctx.rf,
                    ctx.spread,
                )
            )
        (net, part), (net_3x, _) = out
    return SimpleNamespace(
        net=net,
        net_3x=net_3x,
        part=part,
        weights=res[1.0].weights,
        trades=trades,
        turnover=res[1.0].metrics["annual_turnover"],
    )


# ------------------------------------------------------------------------------------------------ data
def vix_etp(ticker: str) -> pd.DataFrame:
    """Daily bars of a VIX ETP from the lake (signed off WARN, DX135; its loader is in PR 280, not merged)."""
    from alpha_research.quant_data.qconfig import QuantDataSettings

    root = QuantDataSettings.from_env().data_lake_root
    path = root / "clean/yfinance/bars/vix_etp/1d" / f"symbol={ticker}"
    x = pd.read_parquet(path, filters=[("session_date", "<=", CLOCK)])
    x = x.set_index(pd.DatetimeIndex(x["session_date"])).sort_index()
    return locked(
        x[["open", "close", "ret_total"]].rename(columns={"ret_total": "ret"})
    )


def load() -> SimpleNamespace:
    """Prices, signals, the two baselines' targets and the alarms, all cut at the clock."""
    from alpha_research.backtests.runners.allocator_book import trend_gate
    from alpha_research.backtests.strategies.manifest import load_manifest
    from alpha_research.factory.config import load_factory_config
    from alpha_research.portfolio import allocator as al
    from alpha_research.portfolio.construct import add_cash
    from alpha_research.review import pipeline as pl
    from alpha_research.review.engine import rebalance_dates
    from knowledge.shared.eda.data import load_cash, load_fred

    var = module(G120, "variants")
    man, cfg = load_manifest(var.MANIFEST), load_factory_config()
    end = str(CLOCK.date())
    data = pl.load_review_data(
        man,
        cfg,
        start=var.START,
        end=end,
        price_loader=pl.default_price_loader,
        macro_loader=pl.default_macro_loader,
    )
    prices, rf = locked(data["prices"]), locked(data["rf_daily"])
    universe, p = prices[list(man.universe)], man.params
    cash = [c for c in p["cash_instruments"] if c in universe]
    tradables = universe.drop(columns=cash)
    spread = cfg.financing_spread()
    _, mode, open_px, engine_kw = pl.execution_setup(
        man, cfg, prices, universe, {"cash_rate": rf, "financing_spread": spread}
    )
    locked(open_px)
    sleeves = {
        n: al.inverse_vol_sleeve(tradables, t, int(p["vol_window"]))
        for n, t in p["sleeves"].items()
    }
    rebal = rebalance_dates(tradables.index, "monthly")
    gate = trend_gate(
        tradables[sorted({t for ts in p["sleeves"].values() for t in ts})],
        None,
        p["gate"],
    )
    alive = pd.concat(sleeves.values(), axis=1).reindex(rebal).notna()
    ok = ~(alive & gate.reindex(index=rebal, columns=alive.columns).isna()).any(axis=1)
    for w in sleeves.values():
        ok &= w.reindex(rebal).notna().any(axis=1).values
    start, full = ok[ok].index[0], al.AllocatorLimits.from_factory_config()
    rules = al.DrawdownRules.from_dict(p["drawdown_rules"])
    risky, base = sorted(tradables.columns), {}
    for book in BOOKS:
        res = al.allocate(
            sleeves,
            universe,
            rebal,
            replace(
                al.AllocatorLimits.from_factory_config(vol_target=None),
                drawdown_tiers=(),
            ),
            cov_window=int(p["cov_window"]),
            max_weight=float(p["max_weight"]),
            conditioner=gate if book == "trend" else None,
            cash_instruments=cash,
            rules=rules,
            start=start,
            short_history="skip_rebalance",  # the recorded run's rule
        )
        base[book] = res.weights[risky].dropna(how="all")

    vix = load_fred(["VIXCLS", "VXVCLS"], on=universe.index, clock=end, start=var.START)
    over_cash = (
        tradables.ffill()
        .pct_change(fill_method=None)
        .sub(load_cash(universe.index, clock=end), axis=0)
    )
    hedge = {t: vix_etp(t).reindex(universe.index) for t in HEDGE_BP}
    stored = json.loads((HERE / "alarms.json").read_text())
    ratio = vix["VIXCLS"] / vix["VXVCLS"]
    raw = load_fred(["VIXCLS", "VXVCLS"], clock=end, start=var.START)
    alarms = {
        "pair_new_low": from_dates(stored["A"]["spells"], universe.index),
        "curve": var.on_calendar(
            var.stress_state(raw["VIXCLS"], raw["VXVCLS"]), universe.index
        ),
        "deep": deep_alarm(ratio),
    }

    def hedge_fee(ticker: str, mult: float) -> Callable[[float, float], float]:
        model = replace(engine_kw(mult)["cost_fn"], slippage_bps=HEDGE_BP[ticker])

        def fee(share: float, price: float) -> float:
            cell = pd.DataFrame({ticker: [share]})
            return float(model(cell, pd.DataFrame({ticker: [price]})).iloc[0])

        return fee

    return SimpleNamespace(
        universe=universe,
        open=open_px,
        cash=cash,
        risky=risky,
        rf=rf.reindex(universe.index).ffill().fillna(0.0),
        spread=spread,
        engine_kw=engine_kw,
        mode=mode,
        base=base,
        tiers=full.drawdown_tiers,
        rules=rules,
        tier_state=al._TierState,
        with_cash=al._with_cash,
        add_cash=add_cash,
        rebal=rebal,
        ratio=ratio,
        alarms={k: locked(v) for k, v in alarms.items()},
        stored=stored,
        past=lambda d: over_cash.loc[:d],
        hedge=hedge,
        trades=lambda t, d: bool(pd.notna(hedge[t].at[d, "close"])),
        hedge_fee=hedge_fee,
    )


# ------------------------------------------------------------------------------------------------ log and main
def record(line: dict) -> None:
    """Append a run. The same run with the same number is not written twice; a key keeps its definition."""
    past = [json.loads(x) for x in LOG.read_text().splitlines()] if LOG.exists() else []
    for x in past:
        if x["run"] == line["run"] and x["changed"] != line["changed"]:
            raise ValueError(f"{line['run']} is in the log with another definition")
        if x["run"] == line["run"] and x["number"] == line["number"]:
            return
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"time": now, **line}, ensure_ascii=False) + "\n")


def logged_runs() -> list[dict]:
    return [json.loads(x) for x in LOG.read_text().splitlines()] if LOG.exists() else []


def checks(ctx, runs: dict, runs_dir: Path) -> dict:
    """Every reproduction the plan asks for, as the largest daily gap or the dates that differ."""
    var, out = module(G120, "variants"), {}
    rec = pd.read_parquet(
        runs_dir / var.RECORDED_RUN / "stages/05_portfolio/vectorized_returns.parquet",
        filters=[("__index_level_0__", "<=", CLOCK)],
    )["net"]
    rec = locked(rec)
    out["trend_vs_recorded_run"] = float(
        (runs["trend"].net.reindex(rec.index) - rec).abs().max()
    )
    out["recorded_sessions"] = len(rec)
    rows = []
    with __import__("gzip").open(G120 / "results/daily.csv.gz", "rt") as fh:
        head = fh.readline().strip().split(",")
        for text in fh:  # stop at the first later row: nothing after it is read
            if text[:10] > str(CLOCK.date()):
                break
            rows.append(text.strip().split(","))
    old = pd.DataFrame(rows, columns=head).set_index("date").astype(float)
    old.index = pd.to_datetime(old.index)

    def to_cash(day: Day) -> pd.Series:
        row = day.base.copy()
        row[FUNDS] = 0.0
        return row

    gate = run_row(ctx, "trend", Row("gate", "curve", to_cash)).net
    for name, mine, theirs in (
        ("trend", runs["trend"].net, "TD"),
        ("core", runs["core"].net, "none"),
        ("stress_gate_on_trend", gate, "TDS"),
    ):
        out[f"{name}_vs_G120"] = float((mine - old[theirs]).abs().max())
    for name, key in (("curve", "B"), ("deep", "deep")):
        got = [str(ctx.universe.index[a].date()) for a, _ in spells(ctx.alarms[name])]
        want = ctx.stored[key]["on"]
        out[f"{key}_alarm_dates_differ"] = sorted(set(got) ^ set(want))
        out[f"{key}_alarms"] = len(got)
    return out


def main(runs_dir: Path) -> None:
    from alpha_research.review.engine import run_weights_backtest

    var, ctx = module(G120, "variants"), load()
    runs = {b: run_row(ctx, b, None) for b in BOOKS}
    test = checks(ctx, runs, runs_dir)
    print(json.dumps(test, indent=1))
    gaps = [v for k, v in test.items() if "_vs_" in k]
    if max(gaps) > 1e-7 or any(v for k, v in test.items() if k.endswith("differ")):
        raise SystemExit("a check failed: no row is run")
    for row in ROWS:
        for b in BOOKS:
            runs[f"{row.key}|{b}"] = run_row(ctx, b, row)
    frame = pd.DataFrame({k: r.net for k, r in runs.items()})
    for k, r in runs.items():
        if "|" in k:
            frame[k + "|3x"] = r.net_3x
    frame["hedge_part|B|trend"] = runs["B|trend"].part
    first = ctx.universe.index[ctx.universe.index.get_loc(frame.index[0]) - 1]
    for name, mix, dates in (
        ("60/40", {"SPY": 0.6, "IEF": 0.4}, ctx.rebal[ctx.rebal >= first]),
        ("SPY", {"SPY": 1.0}, pd.DatetimeIndex([first])),
    ):
        t = pd.DataFrame(mix, index=dates).reindex(ctx.universe.index)
        kw = {**ctx.engine_kw(1.0), "open_prices": ctx.open[list(mix)]}
        frame[name] = run_weights_backtest(
            t, ctx.universe[list(mix)], **kw
        ).daily_returns
    frame["cash"] = ctx.rf.reindex(frame.index)
    frame.index.name = "date"
    locked(frame)
    if frame.isna().any().any():
        raise SystemExit("a curve has a hole")
    OUT.mkdir(exist_ok=True)
    var.write_gz(frame, OUT / "daily.csv.gz")

    days = ctx.universe.index
    info = {"alarms": {}, "books": {}}
    for row in ROWS:
        info["alarms"][row.key] = [
            {
                "on": str(days[a].date()),
                "back": str(days[b].date()) if b < len(days) else None,
                "sessions": b - a,
                "acted": not row.hedge or ctx.trades(row.hedge, days[a]),
            }
            for a, b in spells(ctx.alarms[row.alarm])
        ]
    for k, r in runs.items():
        w = r.weights[ctx.risky]
        info["books"][k] = {
            "turnover": float(r.turnover),
            "gross_mean": float(w.sum(axis=1).mean()),
            "gross_max": float(w.sum(axis=1).max()),
            "IEF_max": float(w["IEF"].max()),
            "credit_mean": float(w[CREDIT].sum(axis=1).mean()),
            "funds_at_alarm": {
                x: float(
                    w[FUNDS]
                    .sum(axis=1)
                    .reindex([days[a] for a, _ in spells(ctx.alarms[x])])
                    .mean()
                )
                for x in ctx.alarms
            }
            if "|" not in k
            else None,
        }
    meta = {
        "made_on": f"{datetime.now():%Y-%m-%d}",
        "window": [str(frame.index[0].date()), str(frame.index[-1].date())],
        "sessions": len(frame),
        "clock": str(CLOCK.date()),
        "execution": ctx.mode,
        "hedge_bp_assumed": HEDGE_BP,
        "checks": test,
        **info,
    }
    (OUT / "run.json").write_text(json.dumps(meta, indent=1) + "\n")
    for row in ROWS:
        for b in BOOKS:
            x = frame[f"{row.key}|{b}"] - frame[b]
            record(
                {
                    "run": f"{row.key}|{b}",
                    "changed": row.definition,
                    "read": f"{meta['window'][0]} to {meta['window'][1]}, {len(info['alarms'][row.key])} alarms",
                    "number": f"mean minus {b} {x.mean() * 252:+.4%} a year, raw size, net",
                    "reference": row.reference,
                }
            )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs-dir", type=Path, required=True)
    main(ap.parse_args().runs_dir)
