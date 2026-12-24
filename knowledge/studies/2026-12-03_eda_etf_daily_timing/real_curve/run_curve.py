# 2026-12-03: created by researcher ml-signal-demo, plan G41 (RF-TEAM, owner request DX62).
"""G41: the real-data curve of G39's book (IDEA-071), for viewing only.

Note, 2026-12-24: the texts below and in look.json call the curve "not evidence" because the pipeline found nothing in
made-up worlds (0/20 at IC 0.01). That reason no longer counts (DX155): the curve is the real-data evidence, see report.md.

One counted look, the plan's P7-3 (eda_plan.md §7), on data to 2021-12-31 only (DX52). The panel is
loaded with clock 2021-12-31, so nothing later is read. P7-1 and P7-2 are not computed.

    python knowledge/studies/2026-12-03_eda_etf_daily_timing/real_curve/run_curve.py

Steps: mask the CPER round trips (ETF-KI-2, PP-082); run the pipeline as the plan fixed it (no setting
chosen on real data); take its final daily weights (30-day hold, equal sleeves); replay the book and B1
in backtrader at $100k with integer shares, orders filled at the next open, under four cost settings
(gross, flat 5 bp, ibkr_tiered, ibkr_fixed); reconcile against the vectorized pipeline.
"""

from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
EDA = HERE.parent
REPO = EDA.parents[2]
sys.path.insert(0, str(EDA))
import pipeline as PL  # noqa: E402

CLOCK = "2021-12-31"
NAV = 100_000.0
COSTS = ("gross", "flat5", "ibkr_tiered", "ibkr_fixed")
# CPER bad prints (ETF-KI-2 and the 2015 one; PP-082): each is a -x% day undone the next session
CPER_MASK = (("2014-12-04", "2014-12-05"), ("2015-02-02", "2015-02-03"))
NOT_EVIDENCE = (
    "Not evidence: synthetic power of this pipeline was 0/20 at the plausible IC 0.01 "
    "(G39, theme stop condition 2). One counted look (P7-3), data to 2021-12-31."
)


def mask_cper(ret: pd.DataFrame) -> pd.DataFrame:
    ret = ret.copy()
    for d1, d2 in CPER_MASK:
        r1, r2 = ret.at[pd.Timestamp(d1), "CPER"], ret.at[pd.Timestamp(d2), "CPER"]
        ret.at[pd.Timestamp(d1), "CPER"] = 0.0
        ret.at[pd.Timestamp(d2), "CPER"] = (1 + r1) * (1 + r2) - 1
    return ret


def load():
    from checks import build_context
    from power import hold_map

    from knowledge.shared.eda.data import load_etf_panel

    ctx = build_context(clock=CLOCK)
    ret = mask_cper(ctx.ret)
    cash = (ctx.fred["DTB3"] / 100 / 252).reindex(ret.index).ffill()
    ex = ret.sub(cash, axis=0)
    pan = load_etf_panel(list(ret.columns), start="2005-01-01", clock=CLOCK)
    tr = (1 + ret.fillna(0)).cumprod().where(ret.notna() | ret.shift(-1).notna())
    close = pan["close"].reindex_like(ret)
    # Dollar scale: anchor each total-return index to the real close on its last day (the
    # adjusted-close convention), so integer shares and per-share fees see dollar prices.
    # Earlier prices sit below the real ones by the dividends paid since (more shares, so
    # per-share fees are slightly overstated, never understated).
    last = tr.apply(lambda c: c.last_valid_index())
    tr = tr * pd.Series({tk: close.at[d, tk] / tr.at[d, tk] for tk, d in last.items()})
    open_tr = (
        pan["open"].reindex_like(ret) * tr / close
    )  # open on the total-return scale
    for (
        d1,
        d2,
    ) in CPER_MASK:  # the bad closes would distort the open scaling on those days
        for d in (d1, d2):
            open_tr.at[pd.Timestamp(d), "CPER"] = (
                tr["CPER"].shift(1).at[pd.Timestamp(d)]
            )
    return {
        "ret": ret,
        "ex": ex,
        "cash": cash,
        "tr": tr,
        "open_tr": open_tr,
        "vix": ctx.fred["VIXCLS"],
        "vix3m": ctx.fred["VXVCLS"],
        "classes": ctx.classes,
        "hold": hold_map(list(ret.columns)),
    }


def book_weights(weight: pd.DataFrame, ex: pd.DataFrame, hold) -> dict:
    """The pipeline's own final book weights (PL.book): hold applied, equal sleeves 1/N_t."""
    from alpha_research.backtests.hold import apply_min_hold

    w = weight.fillna(0.0)
    trade_dates = list(w.index[1:]) + [w.index[-1] + pd.offsets.BDay(1)]
    w = apply_min_hold(w, hold, trade_dates)
    r = ex.reindex_like(w).shift(-1)
    live = weight.notna() & r.notna()
    n = live.sum(axis=1).replace(0, np.nan)
    avg_w = w.where(live).mean()
    bw = w.where(live, 0.0).div(n, axis=0).fillna(0.0)
    b1 = live.astype(float).mul(avg_w, axis=1).div(n, axis=0).fillna(0.0)
    # the last session has no next return, so the pipeline holds nothing from it
    return {"book": bw, "b1": b1, "avg_w": avg_w}


def replay(args):
    """One backtrader run: target book weights -> integer-share orders at the next open."""
    import backtrader as bt

    from alpha_research.backtests.costs.ibkr import ibkr_cost

    name, cost, bw, tr, open_tr = args
    model = ibkr_cost(cost, NAV) if cost.startswith("ibkr") else None

    class Comm(bt.CommInfoBase):
        params = (("stocklike", True), ("commtype", bt.CommInfoBase.COMM_FIXED))

        def _getcommission(self, size, price, pseudoexec):
            if model is not None:
                return model.commission(size, price)
            if cost == "flat5":
                return abs(size) * price * PL.COST_BP / 1e4
            return 0.0

    tickers = list(bw.columns)
    idx = bw.index

    class Book(bt.Strategy):
        def __init__(self):
            self.rows, self.orders, self.prev = [], [], pd.Series(0.0, index=tickers)

        def notify_order(self, o):
            if o.status == o.Completed:
                ex_ = o.executed
                self.orders.append(
                    (bt.num2date(ex_.dt), abs(ex_.size), ex_.price, ex_.comm)
                )

        def next(self):
            t = pd.Timestamp(self.datas[0].datetime.date(0))
            v = self.broker.getvalue()
            self.rows.append((t, v, self.broker.getcash()))
            if t not in idx:
                return
            tgt = bw.loc[t]
            change = (tgt - self.prev).abs() > 1e-12
            self.prev = tgt
            sells, buys = [], []
            for i, tk in enumerate(tickers):
                if not change[tk]:
                    continue
                d = self.datas[i]
                px = d.close[0]
                want = int(np.floor(v * tgt[tk] / px)) if px > 0 else 0
                diff = want - self.getposition(d).size
                if diff < 0:
                    sells.append((d, diff))
                elif diff > 0:
                    buys.append((d, diff))
            for d, q in (
                sells + buys
            ):  # sells first, so their cash is there for the buys
                (self.sell if q < 0 else self.buy)(data=d, size=abs(q))

    cer = bt.Cerebro(stdstats=False)
    cer.broker.setcash(NAV)
    cer.broker.set_checksubmit(False)
    cer.broker.addcommissioninfo(Comm())
    for tk in tickers:
        c = tr[tk].loc[idx[0] : idx[-1]]
        c = c.ffill().bfill()  # before inception: a flat price never traded (weight 0)
        o = open_tr[tk].reindex(c.index).fillna(c.shift(1)).fillna(c)
        df = pd.DataFrame(
            {"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c}
        )
        df["volume"], df["openinterest"] = 1e9, 0.0
        cer.adddata(bt.feeds.PandasData(dataname=df), name=tk)
    cer.addstrategy(Book)
    st = cer.run()[0]
    daily = pd.DataFrame(st.rows, columns=["date", "value", "cash"]).set_index("date")
    orders = pd.DataFrame(st.orders, columns=["date", "shares", "price", "comm"])
    return name, cost, daily, orders


def daily_returns(daily: pd.DataFrame, cash_rate: pd.Series) -> pd.Series:
    """Backtrader holds idle cash at 0; add the T-bill rate on the previous day's cash share."""
    v, c = daily["value"], daily["cash"]
    r = v.pct_change()
    rf = cash_rate.reindex(v.index).fillna(0.0)
    return (r + (c.shift(1) / v.shift(1)) * rf).dropna()


def stats(r: pd.Series) -> dict:
    yrs = len(r) / 252
    g = (1 + r).prod()
    dd = (1 + r).cumprod()
    return {
        "cagr": float(g ** (1 / yrs) - 1),
        "vol": float(r.std() * np.sqrt(252)),
        "sharpe_rf0": float(r.mean() / r.std() * np.sqrt(252)),
        "max_dd": float((dd / dd.cummax() - 1).min()),
    }


def main():
    from knowledge.shared.eda.predictive import pooled_within

    out = HERE
    import pickle

    D = load()
    cache = (
        out / "_look_cache.pkl"
    )  # the look is computed once; a later crash re-reads it (not committed)
    if cache.exists():
        wf, vec, sa, p73 = pickle.loads(cache.read_bytes())
    else:
        wf = PL.walk_forward(D["ex"], D["vix"], D["vix3m"], D["classes"])
        # vectorized pipeline, exactly as power.world reads a synthetic world
        vec = PL.book(wf["weight"], D["ex"], D["hold"])
        sa = PL.spanning_alpha(vec["net"], vec["b1"])
        p73 = pooled_within(wf["weight"], wf["fwd"], PL.H)
        cache.write_bytes(pickle.dumps((wf, vec, sa, p73)))
    W = book_weights(wf["weight"], D["ex"], D["hold"])
    prev = (
        json.loads((out / "look.json").read_text())
        if (out / "look.json").exists()
        else {}
    )
    look = {
        "look": "P7-3",
        "look_number": "1 of 3 (P7-1 and P7-2 unspent)",
        "family": "ts_momentum",
        "kind": "EDA predictive look, counted; non-trial (no screen); the signal ledger cannot log it (PP-077)",
        # the look's own time and sha stay those of the first run; a replay re-run is logged below
        "time": prev.get(
            "time", datetime.now(timezone.utc).isoformat(timespec="seconds")
        ),
        "git_sha": prev.get(
            "git_sha",
            subprocess.run(
                ["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=REPO
            ).stdout.strip(),
        ),
        "data_end": CLOCK,
        "test_years": [PL.FIRST_TEST_YEAR, PL.LAST_TEST_YEAR],
        "settings": {
            "H": PL.H,
            "purge": PL.PURGE,
            "embargo": PL.EMBARGO,
            "dir_params": PL.DIR_PARAMS,
            "size_params": PL.SIZE_PARAMS,
            "cost_bp_vectorized": PL.COST_BP,
            "hold": "30-day per-lot FIFO from the run-time hold map (counts only)",
            "cper_mask": CPER_MASK,
        },
        "p7_3_pooled_within": {k: float(v) for k, v in p73.items() if np.isscalar(v)},
        "c3_null_critical": 1.78,
        "vectorized_alpha_vs_b1": {k: float(v) for k, v in sa.items()},
        "vectorized_turnover_ann": float(vec["turnover"].mean() * 252),
        "note": NOT_EVIDENCE,
    }
    W["book"].to_csv(out / "book_weights.csv.gz", float_format="%.6g")
    jobs = [
        (nm, c, W[nm], D["tr"], D["open_tr"]) for nm in ("book", "b1") for c in COSTS
    ]
    with ProcessPoolExecutor(len(jobs)) as pool:
        res = list(pool.map(replay, jobs))
    rets, cost_rows = {}, []
    for nm, c, daily, orders in res:
        rets[f"{nm}_{c}"] = daily_returns(daily, D["cash"])
        yrs = len(daily) / 252
        row = {"run": nm, "cost": c, "orders_per_year": len(orders) / yrs}
        row["commission_usd_per_year"] = float(orders["comm"].sum() / yrs)
        row["commission_pct_nav_per_year"] = float(
            (
                orders["comm"]
                / daily["value"]
                .reindex(orders["date"].dt.normalize())
                .ffill()
                .to_numpy()
            ).sum()
            / yrs
        )
        notional = orders["shares"] * orders["price"]
        row["traded_usd_per_year"] = float(notional.sum() / yrs)
        row["median_order_usd"] = float(notional.median())
        row["effective_bp_per_traded_usd"] = float(
            orders["comm"].sum() / notional.sum() * 1e4
        )
        if c.startswith("ibkr"):
            from alpha_research.backtests.costs.ibkr import ibkr_cost

            m = ibkr_cost(c, NAV)
            _, drag = m.order_fees(
                orders["shares"].to_numpy(), orders["price"].to_numpy()
            )
            row["share_at_minimum"] = float(
                (orders["shares"] * m.per_share < m.min_per_order).mean()
            )
            row["minimum_fee_usd_per_year"] = float(
                drag.sum() / yrs
            )  # what the per-order minimum adds
            row["minimum_fee_share_of_commission"] = float(
                drag.sum() / orders["comm"].sum()
            )
        cost_rows.append(row)
    R = pd.DataFrame(rets)
    R.to_csv(out / "daily_returns.csv", float_format="%.8g")
    cols = [  # the per-order minimum's effect first (the lead, G41)
        "run",
        "cost",
        "commission_pct_nav_per_year",
        "minimum_fee_share_of_commission",
        "share_at_minimum",
        "minimum_fee_usd_per_year",
        "commission_usd_per_year",
        "effective_bp_per_traded_usd",
        "orders_per_year",
        "median_order_usd",
        "traded_usd_per_year",
    ]
    pd.DataFrame(cost_rows).reindex(columns=cols).to_csv(
        out / "costs.csv", index=False, float_format="%.6g"
    )
    cash = D["cash"].reindex(R.index).fillna(0.0)
    summary = {}
    for c in COSTS:
        b = R[f"book_{c}"]
        s = stats(b)
        s["alpha_vs_b1_gross"] = PL.spanning_alpha(b - cash, R["b1_gross"] - cash)
        s["alpha_vs_b1_same_cost"] = PL.spanning_alpha(b - cash, R[f"b1_{c}"] - cash)
        summary[f"book_{c}"] = s
        summary[f"b1_{c}"] = stats(R[f"b1_{c}"])
    # reconcile: backtrader book at flat 5 bp / gross against the vectorized pipeline (cash + excess)
    vec_net = (vec["net"] + D["cash"].shift(-1).reindex(vec["net"].index)).dropna()
    vec_gross = (
        vec["gross"] + D["cash"].shift(-1).reindex(vec["gross"].index)
    ).dropna()
    rec = {}
    for tag, v, c in (
        ("flat5", vec_net, "book_flat5"),
        ("gross", vec_gross, "book_gross"),
    ):
        a = R[c]
        v = v.copy()
        v.index = v.index.map(
            lambda d, ix=R.index: ix[min(ix.searchsorted(d) + 1, len(ix) - 1)]
        )
        common = a.index.intersection(v.index)
        rec[tag] = {
            "backtrader_ann": float(a.loc[common].mean() * 252),
            "vectorized_ann": float(v.loc[common].mean() * 252),
            "gap_ann": float((a.loc[common] - v.loc[common]).mean() * 252),
            "daily_corr": float(a.loc[common].corr(v.loc[common])),
        }
    first = (
        [{"time": prev["time"], "why": "first replay, with the look"}] if prev else []
    )
    look["replay_runs"] = prev.get("replay_runs", first) + [
        {
            "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "why": "first replay"
            if not prev
            else "replay fix: prices on the dollar scale (the first replay used a total-return index starting at 1,"
            " so integer shares and per-share fees were on the wrong scale); the look itself is read from the"
            " cache, not recomputed",
        }
    ]
    look["backtrader"] = summary
    look["reconcile"] = rec
    (out / "look.json").write_text(json.dumps(look, indent=2, default=str) + "\n")
    print(
        json.dumps(
            {
                "p7_3": look["p7_3_pooled_within"],
                "vec_alpha": look["vectorized_alpha_vs_b1"],
            },
            indent=1,
        )
    )
    print(json.dumps(rec, indent=1))
    print(pd.DataFrame(cost_rows).round(4).to_string())
    print(
        pd.DataFrame(
            {
                k: {
                    kk: (vv if not isinstance(vv, dict) else vv.get("t"))
                    for kk, vv in s.items()
                }
                for k, s in summary.items()
            }
        )
        .round(4)
        .to_string()
    )


if __name__ == "__main__":
    main()
