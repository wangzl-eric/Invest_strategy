# 2026-12-12: created by researcher base-book-components (lead goal G120). Plan: plan.md (committed first).
"""The 16 variants of the base book: four switches on one fixed five-sleeve core.

    DATA_LAKE_ROOT=<main checkout>/data_lake PYTHONPATH=. python <this folder>/variants.py --runs-dir <data/backtest_runs>

Writes ``results/daily.csv.gz`` (daily net returns, benchmarks, cash), ``results/weights.csv.gz`` (held weights in the
episode windows), ``results/run.json`` (engine numbers, gate episodes, tier events, self-checks). Nothing is registered.
"""

from __future__ import annotations

import argparse
import gzip
import io
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_research.backtests.runners.allocator_book import trend_gate
from alpha_research.backtests.strategies.manifest import load_manifest
from alpha_research.factory.config import load_factory_config
from alpha_research.portfolio.allocator import (
    AllocatorLimits,
    DrawdownRules,
    _TierState,
    _with_cash,
    allocate,
    inverse_vol_sleeve,
)
from alpha_research.portfolio.construct import add_cash
from alpha_research.review.engine import rebalance_dates, run_weights_backtest
from alpha_research.review.pipeline import (
    default_macro_loader,
    default_price_loader,
    execution_setup,
    load_review_data,
)

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
MANIFEST = "alpha_research/research/pool/rp_trend_book_v1/manifest.yaml"
START, CUTOFF, RECORDED_END = "2004-01-01", "2025-09-30", "2025-03-25"
RECORDED_RUN = "d8cba4eb"
SWITCHES = "TVDS"  # trend gate, target volatility, drawdown tiers, stress gate
VOL_TARGET_V1 = 0.021  # pool/base_book_v1/manifest.yaml
STRESS_ETFS = ("LQD", "HYG", "EMB", "TIP")
ON_AFTER, OFF_AFTER = 2, 5
EPISODES = {
    "2020-02/03": ("2020-02-19", "2020-03-31"),
    "2008-09/10": ("2008-09-01", "2008-10-31"),
    "2013-05/06": ("2013-05-01", "2013-06-30"),
    "2015-08": ("2015-08-01", "2015-08-31"),
    "2018-02": ("2018-02-01", "2018-02-28"),
    "2022": ("2022-01-01", "2022-12-31"),
}


def codes() -> list[str]:
    """none, then every set of switches, fewest first."""
    out = []
    for k in range(len(SWITCHES) + 1):
        out += ["".join(c) or "none" for c in itertools.combinations(SWITCHES, k)]
    return out


def stress_state(
    vix: pd.Series,
    vix3m: pd.Series,
    on_after: int = ON_AFTER,
    off_after: int = OFF_AFTER,
) -> pd.Series:
    """1/0 after each session that has both indices: ON after ``on_after`` closes in a row with
    VIX above VIX3M, OFF after ``off_after`` in a row below. A tie breaks both streaks.
    """
    both = pd.concat([vix, vix3m], axis=1, keys=["v", "v3"]).dropna()
    on, above, below, state = False, 0, 0, []
    for v, v3 in both.itertuples(index=False):
        above = above + 1 if v > v3 else 0
        below = below + 1 if v < v3 else 0
        if not on and above >= on_after:
            on = True
        elif on and below >= off_after:
            on = False
        state.append(int(on))
    return pd.Series(state, index=both.index, dtype=int)


def on_calendar(state: pd.Series, calendar: pd.DatetimeIndex) -> pd.Series:
    """State known at each session: join both calendars, fill forward, then keep the sessions.

    FRED rows are dated when they become usable, so a Friday close sits on a Saturday. Taking the
    sessions first (``reindex(calendar).ffill()``) would drop it and leave Monday on Thursday's close.
    """
    both = state.reindex(calendar.union(state.index)).ffill()
    return both.reindex(calendar).fillna(0).astype(int)


def daily_pass(
    base: pd.DataFrame,
    prices: pd.DataFrame,
    cash: list[str],
    tiers: tuple,
    rules: DrawdownRules,
    stress: pd.Series | None,
) -> tuple[pd.DataFrame, list, list]:
    """The allocator's daily loop with the stress gate inside it.

    ``base``: risky targets on rebalance dates, before tiers. Each close: mark the simulated value,
    step the drawdown tiers, read the stress state; issue a target row when any of them changed.
    Returns the targets (cash leg added), the tier events and the dates of stress switches.
    """
    instruments = list(base.columns)
    rets = prices.ffill().pct_change(fill_method=None)[instruments + cash].fillna(0.0)
    state, held, row0 = _TierState(tiers, rules), None, None
    nav, was_on, issued, events, switches = 1.0, False, {}, [], []
    for d in prices.index[prices.index >= base.index[0]]:
        event = None
        if held is not None:
            nav *= 1.0 + float((held * rets.loc[d, held.index]).sum())
            event = state.step(nav)
            if event:
                events.append({"date": str(d.date()), "event": event})
        new = d in base.index
        if new:
            row0 = base.loc[d]
        on = bool(stress.get(d, 0)) if stress is not None else False
        if new or event or on != was_on:
            row = row0.copy()
            if on:
                row[[c for c in STRESS_ETFS if c in row.index]] = 0.0
            row = row * state.mult
            issued[d], held = row, _with_cash(row, d, prices, cash)
            if on != was_on:
                switches.append(d)
        was_on = on
    targets = pd.DataFrame(issued).T.reindex(columns=instruments).fillna(0.0)
    targets = add_cash(targets, prices, cash)
    return targets.reindex(prices.index), events, switches


def episodes_of(stress: pd.Series) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """(first ON row, last ON row) of each run of the state on the trading calendar."""
    s = stress.astype(int)
    run = (s != s.shift()).cumsum()
    return [(g.index[0], g.index[-1]) for _, g in s.groupby(run) if g.iloc[0] == 1]


def contributions(
    w: pd.DataFrame, prices: pd.DataFrame, opens: pd.DataFrame
) -> pd.DataFrame:
    """Gross return by holding, as the engine earns it: yesterday's weight over the gap, today's from the open."""
    px = prices[w.columns]
    op = opens.reindex(index=px.index, columns=w.columns)
    gap = (op / px.shift(1) - 1.0).loc[w.index]
    day = (px / op - 1.0).loc[w.index]
    return (w.shift(1).fillna(0.0) * gap).fillna(0.0) + (w * day).fillna(0.0)


def write_gz(df: pd.DataFrame, path: Path) -> None:
    buf = io.StringIO()
    df.to_csv(buf, float_format="%.8g", date_format="%Y-%m-%d")
    with open(path, "wb") as fh, gzip.GzipFile(
        fileobj=fh, mode="wb", mtime=0, filename=""
    ) as gz:
        gz.write(buf.getvalue().encode())


def main(runs_dir: Path) -> None:
    from alpha_research.quant_data import research

    man, cfg = load_manifest(MANIFEST), load_factory_config()
    data = load_review_data(
        man,
        cfg,
        start=START,
        end=CUTOFF,
        price_loader=default_price_loader,
        macro_loader=default_macro_loader,
    )
    prices, rf = data["prices"], data["rf_daily"]
    universe = prices[list(man.universe)]
    p = man.params
    cash = [c for c in p["cash_instruments"] if c in universe]
    tradables = universe.drop(columns=cash)
    cash_kw = {"cash_rate": rf, "financing_spread": cfg.financing_spread()}
    _, mode, open_px, engine_kw = execution_setup(man, cfg, prices, universe, cash_kw)

    # stress state on the trading calendar: a close is usable from its availability date
    fred = research.load(
        "fred", ["VIXCLS", "VXVCLS"], START, CUTOFF, research_clock=CUTOFF
    )
    wide = fred.pivot_table(index="date", columns="id", values="value")
    state = stress_state(wide["VIXCLS"], wide["VXVCLS"])
    stress = on_calendar(state, universe.index)

    sleeves = {
        n: inverse_vol_sleeve(tradables, t, int(p["vol_window"]))
        for n, t in p["sleeves"].items()
    }
    rebal = rebalance_dates(tradables.index, "monthly")
    gate = trend_gate(
        tradables[sorted({t for ts in p["sleeves"].values() for t in ts})],
        None,
        p["gate"],
    )
    live = pd.concat(sleeves.values(), axis=1).reindex(rebal).notna()
    ok = ~(live & gate.reindex(index=rebal, columns=live.columns).isna()).any(axis=1)
    for w in sleeves.values():
        ok &= w.reindex(rebal).notna().any(axis=1).values
    start = ok[ok].index[0]  # the gated book's start, used for every variant

    full = AllocatorLimits.from_factory_config()
    rules = DrawdownRules.from_dict(p["drawdown_rules"])

    def limits(vol: bool, tiers: bool) -> AllocatorLimits:
        lim = AllocatorLimits.from_factory_config(
            vol_target=VOL_TARGET_V1 if vol else None
        )
        return AllocatorLimits(
            lim.vol_target,
            lim.max_risk_contribution,
            lim.gross_max,
            lim.drawdown_tiers if tiers else (),
            lim.sources,
        )

    def alloc(trend: bool, vol: bool, tiers: bool):
        return allocate(
            sleeves,
            universe,
            rebal,
            limits(vol, tiers),
            cov_window=int(p["cov_window"]),
            max_weight=float(p["max_weight"]),
            conditioner=gate if trend else None,
            cash_instruments=cash,
            rules=rules,
            start=start,
            # the recorded rule (run d8cba4eb): a month-end with an ETF short of covariance history is
            # skipped for the whole book. The default since G126 (PR 290) rebalances and leaves it out.
            short_history="skip_rebalance",
        )

    risky = sorted(tradables.columns)
    daily, held, contrib, info, checks = {}, {}, {}, {}, {}
    for trend, vol in itertools.product((False, True), repeat=2):
        res = alloc(trend, vol, False)
        base = res.weights[risky].dropna(how="all")
        # self-check: the loop here, without the stress gate, equals the allocator's own daily loop
        mine, _, _ = daily_pass(base, universe, cash, full.drawdown_tiers, rules, None)
        ref = alloc(trend, vol, True).weights
        gap = float(
            (mine[ref.columns].fillna(-9.0) - ref.fillna(-9.0)).abs().max().max()
        )
        checks[f"loop_equals_allocator_T{int(trend)}V{int(vol)}"] = gap
        for tiers, st in itertools.product((False, True), repeat=2):
            on = dict(zip(SWITCHES, (trend, vol, tiers, st)))
            code = "".join(s for s in SWITCHES if on[s]) or "none"
            w, events, switches = daily_pass(
                base,
                universe,
                cash,
                full.drawdown_tiers if tiers else (),
                rules,
                stress if st else None,
            )
            w = w.reindex(columns=universe.columns)
            w.loc[w.notna().any(axis=1)] = w.loc[w.notna().any(axis=1)].fillna(0.0)
            r0, r1, r3 = (
                run_weights_backtest(w, universe, **engine_kw(m))
                for m in (0.0, 1.0, 3.0)
            )
            # the fill is the next session's open; that whole day's cost is charged three times
            pos = universe.index.get_indexer(switches) + 1
            fills = universe.index[pos[pos < len(universe.index)]]
            net = r1.daily_returns
            stressed = net.where(~net.index.isin(fills), r3.daily_returns)
            daily[code] = net
            if st:
                daily[code + "|3x"] = stressed
            held[code] = r1.weights
            contrib[code] = contributions(r1.weights, universe, open_px)
            cash_leg = (1 - r1.weights.sum(axis=1)) * rf.reindex(net.index)
            borrow = (
                np.minimum(1 - r1.weights.sum(axis=1), 0) * cfg.financing_spread() / 252
            )
            gap_c = contrib[code].sum(axis=1) + cash_leg + borrow - r0.daily_returns
            checks["holdings_add_up_to_gross_return"] = max(
                checks.get("holdings_add_up_to_gross_return", 0.0),
                float(gap_c.abs().max()),
            )
            gross = r1.weights[risky].abs().sum(axis=1)
            info[code] = {
                "turnover": r1.metrics["annual_turnover"],
                "cost_drag": float((r0.daily_returns - net).mean() * 252),
                "cost_drag_3x_days": float((r0.daily_returns - stressed).mean() * 252),
                "sharpe_engine": r1.metrics["sharpe_ratio"],
                "gross_mean": float(gross.mean()),
                "gross_max": float(gross.max()),
                "tier_events": events,
                "stress_switches": len(switches),
                "stress_trade_days": [str(x.date()) for x in fills],
            }
    frame = pd.DataFrame(daily).dropna(how="any")
    checks["same_window_for_all"] = bool(
        all(len(v) == len(frame) for v in daily.values())
    )

    rec = pd.read_parquet(
        runs_dir / RECORDED_RUN / "stages/05_portfolio/vectorized_returns.parquet"
    )["net"]
    checks["TD_equals_recorded_run_to_2025-03-25"] = float(
        (frame["TD"].reindex(rec.index) - rec).abs().max()
    )
    checks["TD_recorded_sessions"] = int(len(rec))

    # benchmarks through the same engine and cost model, from the same first session
    first_target = universe.index[universe.index.get_loc(frame.index[0]) - 1]
    for name, mix, dates in (
        ("60/40", {"SPY": 0.6, "IEF": 0.4}, rebal[rebal >= first_target]),
        ("SPY", {"SPY": 1.0}, pd.DatetimeIndex([first_target])),
    ):
        t = pd.DataFrame(mix, index=dates).reindex(universe.index)
        kw = engine_kw(1.0)
        kw["open_prices"] = open_px[list(mix)]
        b = run_weights_backtest(t, universe[list(mix)], **kw)
        b0 = run_weights_backtest(
            t, universe[list(mix)], **{**kw, "cost_fn": None, "cost_bps": 0.0}
        )
        frame[name] = b.daily_returns
        info[name] = {
            "turnover": b.metrics["annual_turnover"],
            "cost_drag": float((b0.daily_returns - b.daily_returns).mean() * 252),
            "gross_mean": 1.0,
            "gross_max": 1.0,
        }
    # the engine holds constant weights, so the mix's monthly rebalancing trades are not charged: how much that is
    mix_r = universe[["SPY", "IEF"]].pct_change(fill_method=None).loc[frame.index]
    drift = []
    for _, g in mix_r.groupby(mix_r.index.to_period("M")):
        v = (1 + g).prod() * [0.6, 0.4]
        drift.append(float((v / v.sum() - [0.6, 0.4]).abs().sum()))
    info["60/40"]["uncharged_rebalancing_turnover"] = float(np.mean(drift) * 12)
    frame["cash"] = rf.reindex(frame.index)
    frame["stress_on"] = stress.reindex(frame.index)  # state known at that close
    frame.index.name = "date"

    OUT.mkdir(exist_ok=True)
    write_gz(frame, OUT / "daily.csv.gz")
    rows = []
    for code in codes():
        for ep, (a, b) in EPISODES.items():
            x = held[code].loc[a:b, risky]
            rows.append(x.assign(variant=code, episode=ep, what="weight"))
            c = contrib[code].loc[a:b, risky]
            rows.append(c.assign(variant=code, episode=ep, what="contribution"))
    w = pd.concat(rows)
    w.index.name = "date"
    write_gz(
        w.set_index(["what", "variant", "episode"], append=True),
        OUT / "episode_holdings.csv.gz",
    )
    sleeve_of = {t: n for n, ts in p["sleeves"].items() for t in ts}
    by_sleeve = {}
    for code in ("none", "T", "S", "TS", "V", "TV"):
        g = (
            contrib[code]
            .rename(columns=lambda t: sleeve_of.get(t, "cash_etf"))
            .T.groupby(level=0)
            .sum()
            .T
        )
        for n in g:
            by_sleeve[f"{code}|{n}"] = g[n]
    by_sleeve = pd.DataFrame(by_sleeve)
    by_sleeve.index.name = "date"
    write_gz(by_sleeve, OUT / "sleeve_contributions.csv.gz")
    avg = pd.DataFrame({c: held[c][risky].mean() for c in codes()}).T
    avg.round(6).to_csv(OUT / "mean_weights.csv", index_label="variant")

    # total-return prices and the two indices for the episode panels (observation dates for the indices)
    ep_px = []
    obs = fred.pivot_table(index="reference_date", columns="id", values="value")
    for ep, (a, b) in EPISODES.items():
        x = (
            universe[risky]
            .ffill()
            .pct_change(fill_method=None)
            .loc[a:b]
            .join(obs[["VIXCLS", "VXVCLS"]])
        )
        ep_px.append(x.assign(episode=ep))
    ep_px = pd.concat(ep_px)
    ep_px.index.name = "date"
    write_gz(ep_px, OUT / "episode_market.csv.gz")

    def following(d: pd.Timestamp, k: int) -> str | None:
        i = universe.index.get_loc(d) + k
        return str(universe.index[i].date()) if i < len(universe.index) else None

    gate_eps = [
        {
            "decided_on": str(a.date()),
            "cash_from_open_of": following(a, 1),
            "last_on_close": str(b.date()),
            "back_from_open_of": following(b, 2),
            "sessions": int(stress.loc[a:b].sum()),
        }
        for a, b in episodes_of(stress)
        if a >= first_target
    ]
    meta = {
        "made_on": pd.Timestamp.now().strftime("%Y-%m-%d"),
        "window": [str(frame.index[0].date()), str(frame.index[-1].date())],
        "sessions": len(frame),
        "execution": mode,
        "costs": "IBKR Tiered commissions at USD 100,000 + 5 bps slippage a side",
        "factory_tiers": [list(t) for t in full.drawdown_tiers],
        "verification": sorted(
            set(prices.attrs.get("verification", []) + fred.attrs["verification"])
        ),
        "checks": checks,
        "variants": info,
        "stress_episodes": gate_eps,
        # what the cash ETFs earn against the T-bill rate the Sharpe ratios subtract
        "cash_etf_minus_tbill_a_year": float(
            (universe["BIL"].pct_change(fill_method=None) - rf).dropna().mean() * 252
        ),
        "stress_share_of_sessions": float(frame["stress_on"].mean()),
    }
    (OUT / "run.json").write_text(json.dumps(meta, indent=1) + "\n")
    print(json.dumps(checks, indent=1), meta["window"], meta["sessions"], len(gate_eps))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs-dir", type=Path, required=True)
    main(ap.parse_args().runs_dir)
