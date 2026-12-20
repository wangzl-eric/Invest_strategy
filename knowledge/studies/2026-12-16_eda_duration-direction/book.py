"""IDEA-101 §8 (G156): the direction overlay on R1's DURATION module, sandbox (DX136), nothing counted.

R1 is rebuilt on G144's code path and must match its saved daily returns before any overlay runs. Design A (long/flat)
and B (long/short) replace R1's trend gate on SHY, IEF, TLT and TIP by the direction of D_m (plan §0). A short is held
as synthetic -1x funds built from the same vendor's IEF and TLT series (DX146). Writes results/book.json and
results/book_daily.csv.gz and logs each run in sandbox_log.jsonl.

    PYTHONPATH=. python knowledge/studies/2026-12-16_eda_duration-direction/book.py
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
STUDIES = HERE.parent
LADDER = STUDIES / "2026-12-16_ladder-r1-r2-r4"
OUT = HERE / "results"
LOG = HERE / "sandbox_log.jsonl"
TD = 252
DUR = ["SHY", "IEF", "TLT", "TIP"]
INV = {"IEF": "IEF_INV", "TLT": "TLT_INV"}
FEE, STRESS_FEE = 0.0095, 0.0145
LOOKBACKS = [6, 9, 12, 15, 18]
BULL = {"2010-04..2010-08": ("2010-04", "2010-08"), "2011-04..2012-07": ("2011-04", "2012-07"), "2014-01..2016-07": ("2014-01", "2016-07"), "2018-11..2020-07": ("2018-11", "2020-07")}  # fmt: skip
DRAWS, SEED = 500, 156


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def log(event: str, **kw):
    rec = {"time": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "goal": "G156", "event": event, "trial": False, "counted_look": False, **kw}  # fmt: skip
    with LOG.open("a") as f:
        f.write(json.dumps(rec, default=float) + "\n")


def stats(x: pd.Series) -> dict:
    x = x.dropna()
    w = (1 + x).cumprod()
    dd = float((w / w.cummax() - 1).min())
    yrs = len(x) / TD
    cagr = float(w.iloc[-1] ** (1 / yrs) - 1)
    m = (1 + x).groupby(x.index.to_period("M")).prod() - 1
    sr = float(x.mean() / x.std() * np.sqrt(TD))
    q = x.quantile(0.01)
    return {
        "sharpe": sr,
        "t": sr * np.sqrt(yrs),
        "annual": cagr,
        "vol": float(x.std() * np.sqrt(TD)),
        "max_dd": dd,
        "calmar": cagr / abs(dd) if dd < 0 else None,
        "worst_month": float(m.min()),
        "skew_monthly": float(m.skew()),
        "worst_1pct_days": float(x[x <= q].mean()),
    }


def comp(x: pd.Series) -> float:
    return float((1 + x).prod() - 1)


def main() -> None:
    C = load(HERE / "checks.py", "idea101_checks")
    lad = load(LADDER / "ladder.py", "g144_ladder")
    sg = load(lad.G141 / "signals.py", "g141_signals")
    s = sg.setup()
    rf = s.ctx.rf
    deep = next(r for r in s.b.ROWS if r.key == "deep")
    st = pd.read_csv(
        lad.G143 / "results" / "streams.csv.gz", index_col=0, parse_dates=True
    )
    mh = pd.read_csv(
        lad.G143 / "results" / "module_holdings.csv.gz",
        index_col=[0, 1],
        parse_dates=["date"],
    )
    s.b.locked(st)
    streams = st[lad.FAM]
    H = {k: mh.loc[k].fillna(0.0) for k in lad.FAM}
    dates = sorted(set().union(*[h.index for h in H.values()]))
    tickers = [t for k in lad.FAM for t in lad.MODULES[k]]
    H = {
        k: h.reindex(index=dates, columns=tickers).ffill().fillna(0.0)
        for k, h in H.items()
    }
    gate = s.gate.reindex(columns=tickers)
    ret = s.ret.reindex(columns=tickers)
    fw = lad.family_weights(streams, "R1")

    # synthetic -1x funds from the same series (plan §0 formula), closes and opens
    px, op = s.ctx.universe, s.ctx.open
    base_px, base_op = px.copy(), op.copy()

    def with_inverse(fee: float):
        cl, opn = base_px.copy(), base_op.copy()
        for long, inv in INV.items():
            r = base_px[long].pct_change(fill_method=None)
            ri = (-r + 2 * rf.reindex(r.index) - fee / TD).where(r.notna())
            p = (
                1 + ri.fillna(0.0)
            ).cumprod() * 100.0  # flat at 100 before the long fund's first return
            gap = base_op[long] / base_px[long].shift(1) - 1
            cl[inv], opn[inv] = p, p.shift(1) * (1 - gap)
        return cl, opn

    risky_ext = list(s.ctx.risky) + list(INV.values())

    def passed(w: pd.DataFrame) -> pd.Series:
        from alpha_research.review.engine import run_weights_backtest

        t, _ = s.b.daily_pass(
            s.ctx, w.reindex(columns=risky_ext).fillna(0.0), s.ctx.tiers, deep
        )
        t = t.reindex(columns=s.ctx.universe.columns)
        issued = t.notna().any(axis=1)
        t.loc[issued] = t.loc[issued].fillna(0.0)
        kw = {**s.ctx.engine_kw(1.0), "open_prices": s.ctx.open}
        return run_weights_backtest(t, s.ctx.universe, **kw).daily_returns

    def targets(start: str, end: str, mult=None) -> pd.DataFrame:
        """ladder.py's month-end targets for R1; ``mult(d)`` replaces the gate on the DURATION ETFs (A/B)."""
        rows = {}
        for d in dates:
            if d < pd.Timestamp(start) - pd.Timedelta(days=10) or d > pd.Timestamp(end):
                continue
            y = d.year + 1 if d.month == 12 else d.year
            if y not in fw:
                continue
            w = fw[y]
            x = sum(w[k] * H[k].loc[d] for k in lad.FAM)
            past = ret.loc[:d].iloc[-63:].fillna(0.0)
            sig = float((past @ x).std() * np.sqrt(TD))
            xs = (0.10 / sig if sig > 0 else 0.0) * x
            g = float(xs.abs().sum())
            if g > lad.GROSS_CAP:
                xs = xs * lad.GROSS_CAP / g
            sc = gate.loc[:d].iloc[-1].fillna(0.0)
            out = (xs * sc).reindex(tickers + list(INV.values())).fillna(0.0)
            if mult is not None:
                m = mult(d)
                if m > 0:
                    out[DUR] = xs[DUR] * m
                else:
                    out[DUR] = 0.0
                    if m < 0:
                        for long, inv in INV.items():
                            out[inv] = abs(float(xs[long])) * abs(m)
            rows[d] = out
        return pd.DataFrame(rows).T

    def run(w: pd.DataFrame, a: str, b: str) -> pd.Series:
        w = w.loc[: pd.Timestamp(b)]
        w = w.loc[w.index >= pd.Timestamp(a) - pd.Timedelta(days=10)]
        tot = passed(w).loc[a:b]
        return tot - rf.reindex(tot.index)

    ctx = C.build_context()

    def mult_from(sc: pd.DataFrame, design: str):
        dsign = np.sign(sc["D"])

        def mult(d):
            v = float(dsign.loc[:d].iloc[-1])
            return max(v, 0.0) if design == "A" else v

        return mult

    # ------------------------------------------------------------------ identity check (before any overlay)
    s.ctx.universe, s.ctx.open = with_inverse(FEE)
    saved = pd.read_csv(
        LADDER / "results" / "ladder_daily.csv.gz", index_col=0, parse_dates=True
    )["R1"]
    r1 = run(targets(*lad.TEST), *lad.TEST)
    # ladder_daily is saved to 8 decimals, so the plan's 1e-10 is finer than the file: compare at the saved precision
    # (deviation, stated in eda.md); the unrounded difference is logged beside it
    raw = float((r1 - saved.reindex(r1.index)).abs().max())
    diff = float((r1.round(8) - saved.reindex(r1.index)).abs().max())
    log(
        "identity_check",
        max_abs_daily_diff_raw=raw,
        max_abs_daily_diff_at_8_decimals=diff,
    )
    if not diff < 1e-12:
        raise SystemExit(f"R1 rebuild differs from ladder_daily by {diff}")
    print("identity check", diff)

    daily, early, res = (
        {"R1": r1},
        {},
        {"identity_max_abs_diff": diff, "fee": FEE, "stress_fee": STRESS_FEE},
    )
    early["R1"] = run(targets(*lad.EARLY), *lad.EARLY)
    sc12 = ctx.sc
    for design in ("A", "B"):
        m = mult_from(sc12, design)
        daily[design] = run(targets(*lad.TEST, m), *lad.TEST)
        early[design] = run(targets(*lad.EARLY, m), *lad.EARLY)
        log("book_run", design=design, lookback=12, fee=FEE, stats=stats(daily[design]))
    s.ctx.universe, s.ctx.open = with_inverse(STRESS_FEE)
    daily["B stress"] = run(targets(*lad.TEST, mult_from(sc12, "B")), *lad.TEST)
    early["B stress"] = run(targets(*lad.EARLY, mult_from(sc12, "B")), *lad.EARLY)
    log(
        "book_run",
        design="B",
        lookback=12,
        fee=STRESS_FEE,
        stats=stats(daily["B stress"]),
    )
    s.ctx.universe, s.ctx.open = with_inverse(FEE)

    # neighbourhood of the trend lookback (full book, sandbox)
    neigh, scs = {}, {}
    for L in LOOKBACKS:
        scL = sc12 if L == 12 else C.scores(ctx, L)
        scs[L] = scL
        for design in ("A", "B"):
            x = (
                daily[design]
                if L == 12
                else run(targets(*lad.TEST, mult_from(scL, design)), *lad.TEST)
            )
            if L != 12:
                log("neighbourhood_run", design=design, lookback=L, stats=stats(x))
            neigh[f"{design}{L}"] = stats(x)
            daily[f"{design}|L{L}"] = x

    # ------------------------------------------------------------------ reading
    base = daily["R1"]
    books = ["R1", "A", "B", "B stress"]
    res["stats"] = {k: stats(daily[k]) for k in books}
    vol1 = base.std()
    res["stats_vol_matched"] = {
        k: stats(daily[k] * vol1 / daily[k].std()) for k in books
    }
    res["vol_scale"] = {k: float(vol1 / daily[k].std()) for k in books}
    res["paired"] = {}
    for k in ("A", "B", "B stress"):
        rho = float(base.corr(daily[k]))
        res["paired"][k] = {"rho": rho, "se": float(np.sqrt(2 * (1 - rho) / 12)), "d_sharpe": res["stats"][k]["sharpe"] - res["stats"]["R1"]["sharpe"]}  # fmt: skip
    # rising periods: R-1 from the 2008-09 run, the rest from the test years
    per = {}
    for p, (a, b) in C.PERIODS.items():
        src = early if p == "R-1" else daily
        per[p] = {k: comp(src[k].loc[a:b]) for k in books}
    res["rising"] = per
    res["guard"] = {}
    for k in ("A", "B", "B stress"):
        d = [per[p][k] - per[p]["R1"] for p in C.PERIODS]
        res["guard"][k] = {
            "beats_in": int(sum(x > 0 for x in d)),
            "sum_without_best": float(sum(d) - max(d)),
            "diffs": d,
        }
    # months R1's DURATION ETFs lost money (fast path: month-end weights held a month)
    w1 = targets(*lad.TEST)
    hw = w1[DUR].reindex(px.index).ffill().shift(1).loc[lad.TEST[0] : lad.TEST[1]]
    exr = base_px[DUR].pct_change(fill_method=None).sub(rf, axis=0).reindex(hw.index)
    dur_d = (hw * exr).sum(axis=1)
    dur_m = dur_d.groupby(dur_d.index.to_period("M")).sum()
    lose = dur_m[dur_m < 0].index
    res["dur_losing_months"] = {
        "months": int(len(lose)),
        "of": int(len(dur_m)),
        "dur_module_sum": float(dur_m[dur_m < 0].sum()),
        **{k: float(sum(comp(g) for p_, g in daily[k].groupby(daily[k].index.to_period("M")) if p_ in set(lose))) for k in books},  # fmt: skip
    }
    res["bull"] = {
        p: {k: comp(daily[k].loc[a:b]) for k in books} for p, (a, b) in BULL.items()
    }
    res["neighbourhood"] = neigh
    # luck line on the fast path: random direction series with each lookback's flip rate, best of five
    ef = base_px.pct_change(fill_method=None).sub(rf, axis=0)
    for long, inv in INV.items():
        ef[inv] = (
            -ef[long] - FEE / TD
        )  # synthetic -1x excess over bills: -(long excess) - fee (plan §0)

    def fast(w: pd.DataFrame) -> pd.Series:
        hw_ = w.reindex(px.index).ffill().shift(1).loc[lad.TEST[0] : lad.TEST[1]]
        return (hw_.fillna(0.0) * ef.reindex(hw_.index)[hw_.columns].fillna(0.0)).sum(
            axis=1
        )

    def sharpe(x):
        return float(x.mean() / x.std() * np.sqrt(TD))

    f1 = fast(w1)
    # the duration part as a function of the multiplier, per month-end: R1's pre-gate duration weights
    pre = {}
    for d in w1.index:
        y = d.year + 1 if d.month == 12 else d.year
        w = fw[y]
        x = sum(w[k] * H[k].loc[d] for k in lad.FAM)
        past = ret.loc[:d].iloc[-63:].fillna(0.0)
        sig = float((past @ x).std() * np.sqrt(TD))
        xs = (0.10 / sig if sig > 0 else 0.0) * x
        g = float(xs.abs().sum())
        if g > lad.GROSS_CAP:
            xs = xs * lad.GROSS_CAP / g
        pre[d] = xs[DUR]
    pre = pd.DataFrame(pre).T
    rest_w = w1.copy()
    rest_w[DUR] = 0.0
    f_rest = fast(rest_w)
    long_part = fast(pre)
    short_w = pd.DataFrame({inv: pre[long].abs() for long, inv in INV.items()})
    short_part = fast(short_w)
    me_idx = pre.index

    def fast_book(mvec: pd.Series, design: str) -> pd.Series:
        m = mvec.reindex(me_idx).fillna(0.0)
        if design == "A":
            m = m.clip(lower=0.0)
        md = m.reindex(px.index).ffill().shift(1).loc[lad.TEST[0] : lad.TEST[1]]
        return f_rest + long_part * md.clip(lower=0) + short_part * (-md).clip(lower=0)

    real, flips = {}, {}
    for L in LOOKBACKS:
        mv = pd.Series(
            [float(np.sign(scs[L]["D"]).loc[:d].iloc[-1]) for d in me_idx], index=me_idx
        )
        flips[L] = float((mv != mv.shift()).iloc[1:].mean())
        for design in ("A", "B"):
            real[f"{design}{L}"] = sharpe(fast_book(mv, design)) - sharpe(f1)
    rng = np.random.default_rng(SEED)
    line = {}
    for design in ("A", "B"):
        best = []
        for _ in range(DRAWS):
            gains = []
            for L in LOOKBACKS:
                n = len(me_idx)
                fl = rng.random(n) < flips[L]
                fl[0] = False
                states = np.array([-1.0, 0.0, 1.0])
                cur = rng.choice(states)
                path = []
                for f_ in fl:
                    if f_:
                        cur = rng.choice(states[states != cur])
                    path.append(cur)
                gains.append(
                    sharpe(fast_book(pd.Series(path, index=me_idx), design))
                    - sharpe(f1)
                )
            best.append(max(gains))
        line[design] = {
            "q95": float(np.quantile(best, 0.95)),
            "q50": float(np.quantile(best, 0.5)),
        }
    res["luck"] = {
        "fast_r1_sharpe": sharpe(f1),
        "real_gain": real,
        "flip_rate": flips,
        "line": line,
        "draws": DRAWS,
    }
    log("luck_line", line=line, real_gain=real)

    OUT.mkdir(exist_ok=True)
    (OUT / "book.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    dd = pd.DataFrame(daily).loc[lad.TEST[0] : lad.TEST[1]]
    dd.to_csv(OUT / "book_daily.csv.gz", float_format="%.7g", date_format="%Y-%m-%d")
    pd.DataFrame(early).to_csv(
        OUT / "book_early_daily.csv.gz", float_format="%.7g", date_format="%Y-%m-%d"
    )
    print(json.dumps({k: res[k] for k in ("stats", "paired", "rising", "guard", "dur_losing_months", "bull")}, indent=1, default=lambda v: round(v, 4)))  # fmt: skip
    print(json.dumps(res["stats_vol_matched"], default=lambda v: round(v, 4)))
    print(json.dumps(res["neighbourhood"], default=lambda v: round(v, 4))[:3000])
    print(json.dumps(res["luck"], default=lambda v: round(v, 4)))


if __name__ == "__main__":
    main()
