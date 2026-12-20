"""G160: a literature state rule for the duration insurance's one-month vote (DX136 train sandbox, data to 2021-12-31).

The rule and the test are frozen in ``plan.md`` (pushed before this file first ran). Everything else is G164's
``run_daily.py`` (imported, not copied): the 10-year FRED sleeve, the 60/40 proxy, timing, costs, statistics.
Only the score changes: the one-month vote counts only while the trailing stock-bond correlation is positive.
Every run appends a line to ``sandbox_log.jsonl``.

Run: ``PYTHONPATH=. python knowledge/studies/2026-12-19_sandbox_bond-state/run_state.py``.
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
G164 = HERE.parent / "2026-12-17_sandbox_daily-insurance"
OUT = HERE / "results"
LOG = HERE / "sandbox_log.jsonl"


def _load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


D = _load("g164_run_daily", G164 / "run_daily.py")
R, C, TD = D.R, D.C, D.TD
NET = D.COSTS["net"]
TESTS = {  # plan.md §3, fixed before any data
    "T1 1968-74": ("1968-01-01", "1974-12-31"),
    "T2 2000-09": ("2000-01-01", "2009-12-31"),
    "T3 2008": ("2008-01-01", "2008-12-31"),
    "2008-09..2009-03": ("2008-09-01", "2009-03-31"),
}
DRAWS, SEED = 400, 160


def log(event: str, **kw):
    rec = {"time": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "goal": "G160", "event": event,
           "trial": False, "counted_look": False}  # fmt: skip
    rec.update(kw)
    with LOG.open("a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


# ---------------------------------------------------------------- state indicators (on FRED availability dates)


def full_frame(ctx) -> pd.DataFrame:
    """G164's market_frame without the window cut, so a trailing correlation has history before 1963."""
    bd = ctx.r10.copy()
    bd.index = bd.index - pd.Timedelta(days=1)
    j = pd.concat([ctx.mkt.rename("eq"), bd.rename("bd")], axis=1, join="inner")
    return j.loc[: C.TRAIN_END]


def on_avail(x: pd.Series, score_idx: pd.DatetimeIndex) -> pd.Series:
    """A value measured on market date t (it uses the bond return FRED publishes on t+1) is known from t+1."""
    x = x.copy()
    x.index = x.index + pd.Timedelta(days=1)
    u = score_idx.union(x.index)
    return x.reindex(u).ffill().reindex(score_idx)


def rho_daily(f: pd.DataFrame, n: int) -> pd.Series:
    return f["eq"].rolling(n, min_periods=n).corr(f["bd"])


def rho_monthly(f: pd.DataFrame, n_months: int = 36) -> pd.Series:
    per = f.index.to_period("M")
    m = (1 + f).groupby(per).prod() - 1
    last = pd.Series(f.index, index=f.index).groupby(per).max()
    rho = m["eq"].rolling(n_months, min_periods=n_months).corr(m["bd"])
    rho.index = pd.DatetimeIndex(last.reindex(rho.index).to_numpy())
    return rho


def cpi_yoy(score_idx) -> pd.Series:
    from knowledge.shared.eda.data import load_fred

    c = load_fred(["CPIAUCSL"], start="1947-01-01", clock=C.TRAIN_END)[
        "CPIAUCSL"
    ].dropna()
    yoy = c / c.shift(12) - 1  # 12 releases apart, each on its availability date (PIT)
    u = score_idx.union(yoy.index)
    return yoy.reindex(u).ffill().reindex(score_idx)


# ---------------------------------------------------------------- votes and the gated score


def votes(r: pd.Series, form: str = "ret"):
    lr = np.log1p(r)
    if form == "ret":
        lv = D._sgn(lr.rolling(252).sum())
        sv = D._sgn(np.expm1(lr.rolling(21).sum()))
    else:  # moving-average analogue (G164 D_ma)
        p = np.exp(lr.cumsum())
        lv = D._sgn(p - p.rolling(200).mean())
        sv = D._sgn(p - p.rolling(20).mean())
    return lv, sv


def gated(lv, sv, state: pd.Series) -> pd.Series:
    """state 1 (or unknown, before the window fills): both votes, as G164 D; state 0: the long vote alone."""
    st = state.reindex(lv.index)
    both = 0.5 * lv + 0.5 * sv
    s = both.where(st.isna() | (st > 0), lv)
    return s.where(lv.notna() & sv.notna()).dropna()


def state_variants(ctx, f) -> dict:
    idx = ctx.r10.index
    out = {}
    for n in (126, 252, 504, 756):
        rho = on_avail(rho_daily(f, n), idx)
        for cut in (0.0, 0.1, -0.1):
            if n != 252 and cut != 0.0:
                continue
            key = f"corr{n}" + ("" if cut == 0 else f"_c{int(cut * 100):+d}")
            out[key] = (
                f"过去 {n} 个交易日股债相关 > {cut:g}",
                (rho > cut).astype(float).where(rho.notna()),
                "ret",
            )
    rm = on_avail(rho_monthly(f, 36), idx)
    out["corr36m"] = (
        "过去 36 个月股债相关（月度）> 0",
        (rm > 0).astype(float).where(rm.notna()),
        "ret",
    )
    out["corr252_ma"] = ("同主规则，信号改均线 200/20", out["corr252"][1], "ma")
    infl = cpi_yoy(idx)
    for th in (0.03, 0.04):
        out[f"cpi{int(th * 100)}"] = (
            f"CPI 同比 > {th:.0%}",
            (infl > th).astype(float).where(infl.notna()),
            "ret",
        )
    return out


# ---------------------------------------------------------------- statistics


def window_dd(r: pd.Series) -> dict:
    return {k: D.window(r, a, b) for k, (a, b) in TESTS.items()}


def verdict(w: dict, plain_w: dict) -> dict:
    t1 = w["T1 1968-74"]["dd"] > plain_w["T1 1968-74"]["dd"]
    t2 = w["T2 2000-09"]["dd"] > plain_w["T2 2000-09"]["dd"]
    t3 = (w["T3 2008"]["ret"] >= plain_w["T3 2008"]["ret"]) and (
        w["2008-09..2009-03"]["dd"] >= plain_w["2008-09..2009-03"]["dd"]
    )
    return {
        "T1": bool(t1),
        "T2": bool(t2),
        "T3": bool(t3),
        "all": bool(t1 and t2 and t3),
    }


def state_stats(st: pd.Series, start) -> dict:
    s = st.loc[start:].dropna()
    ch = s[s.diff().fillna(0) != 0]
    return {"share_state1": round(float(s.mean()), 3), "n_switches": int(len(ch)),
            "switches": [(str(d.date()), int(v)) for d, v in ch.items()]}  # fmt: skip


def luck_line(j, lv_h, sv_h, states: dict, plain_calmar: float) -> dict:
    """Best-of-N Calmar gain over plain when each variant's state is replaced by a random two-state chain."""
    rng = np.random.default_rng(SEED)
    eq, bd = j["eq"].to_numpy(), j["bd"].to_numpy()
    month_id = j.index.year.to_numpy() * 12 + j.index.month.to_numpy()
    T = len(j)
    L = lv_h.reindex(j.index).fillna(1.0).to_numpy()
    S = sv_h.reindex(j.index).fillna(1.0).to_numpy()
    out = {}
    for rule in ("A", "B"):
        best = np.full(DRAWS, -np.inf)
        for st in states.values():
            p = st.reindex(j.index).fillna(1.0).to_numpy()
            p_sw = max(float(np.mean(p[1:] != p[:-1])), 1e-6)
            share = float(np.mean(p))
            for c0 in range(0, DRAWS, 100):
                n = min(100, DRAWS - c0)
                z = (
                    D._random_positions(rng, n, T, p_sw, (0.0, 1.0), (1 - share, share))
                    > 0.5
                )
                if rule == "A":
                    x = np.where(z, (L > 0) & (S > 0), L > 0).astype(float)
                else:
                    x = np.where(z, 0.5 * L + 0.5 * S, L)
                cal = D._calmar_batch(x, eq, bd, month_id, *NET)
                best[c0 : c0 + n] = np.maximum(best[c0 : c0 + n], cal - plain_calmar)
        out[rule] = {
            "q95": round(float(np.quantile(best, 0.95)), 4),
            "median": round(float(np.median(best)), 4),
        }
    out.update({"draws": DRAWS, "seed": SEED, "n_variants": len(states),
                "statistic": "best 60/40 Calmar gain over plain across the N state variants; each variant's state replaced "
                             "by a random two-state chain with its daily switch rate and share of time in state 1; the "
                             "votes are the real ones; net costs"})  # fmt: skip
    return out


# ---------------------------------------------------------------- main


def main():
    OUT.mkdir(exist_ok=True)
    ctx = C.build_context()
    j = D.market_frame(ctx)
    idx = j.index
    bk, _, _ = R.proxy_tables(ctx, ctx.sc)
    start = bk.index[0]
    plain = D.book_6040(j, None, 0, 0).loc[start:]
    jj = j.loc[start:]

    # reproduce G164 daily A/B (its saved returns) before anything new
    g = pd.read_csv(
        G164 / "results" / "proxy_daily.csv.gz", index_col=0, parse_dates=True
    )
    d0 = D.score_returns(ctx.r10, 252, 21)
    base = {}
    for name, sc in (("D", d0), ("D_12", D.score_returns(ctx.r10, 252, None))):
        pos = D.positions(sc, idx)
        for rule in "AB":
            base[f"{name}_{rule}"] = D.book_6040(jj, pos[rule].loc[start:], *NET)
    ok = all(
        np.allclose(
            base[k].to_numpy(), g[k].reindex(base[k].index).to_numpy(), atol=1e-8
        )
        for k in base
    )  # saved at 8 decimals
    ok = ok and np.allclose(
        plain.to_numpy(), g["plain"].reindex(plain.index).to_numpy(), atol=1e-8
    )
    log(
        "reproduce_g164",
        ok=bool(ok),
        what="G164 plain, D_A, D_B, D_12_A, D_12_B vs its saved proxy_daily.csv.gz",
    )
    if not ok:
        raise SystemExit("G164 does not reproduce")

    f = full_frame(ctx)
    sv_all = state_variants(ctx, f)
    res = {"plain": D.summarize(plain, plain), "baselines": {}, "variants": {}}
    res["plain"]["tests"] = pw = window_dd(plain)
    daily = {"plain": plain}
    for k, b in base.items():
        s = D.summarize(b, plain)
        s["tests"] = window_dd(b)
        s["verdict"] = verdict(s["tests"], pw)
        res["baselines"][k] = s
        daily[k] = b
    states_main_form = {}
    for key, (label, st, form) in sv_all.items():
        lv, sv = votes(ctx.r10, form)
        sc = gated(lv, sv, st)
        pos = D.positions(sc, idx)
        row = {
            "label": label,
            "form": form,
            "state": state_stats(st, start - pd.Timedelta(days=1)),
        }
        for rule in "AB":
            b = D.book_6040(jj, pos[rule].loc[start:], *NET)
            s = D.summarize(b, plain)
            s["tests"] = window_dd(b)
            s["verdict"] = verdict(s["tests"], pw)
            s["trading"] = D.trading(pos[rule].loc[start:])
            s["gross"] = {k: v for k, v in D.summarize(D.book_6040(jj, pos[rule].loc[start:], 0, 0), plain).items()
                          if k in ("calmar", "max_dd")}  # fmt: skip
            s["net2x"] = {k: v for k, v in D.summarize(D.book_6040(jj, pos[rule].loc[start:], *D.COSTS["net2x"]), plain).items()
                          if k in ("calmar", "max_dd")}  # fmt: skip
            row[rule] = s
            daily[f"{key}_{rule}"] = b
        res["variants"][key] = row
        if form == "ret":
            states_main_form[key] = st
        print(
            key,
            label,
            {
                r: (row[r]["max_dd"], row[r]["calmar"], row[r]["verdict"]["all"])
                for r in "AB"
            },
        )

    lv, sv = votes(ctx.r10, "ret")
    res["luck"] = luck_line(
        jj,
        D.held(lv.dropna(), idx),
        D.held(sv.dropna(), idx),
        states_main_form,
        res["plain"]["calmar"],
    )
    print(json.dumps(res["luck"]))

    # page inputs: daily books, the main state on market dates, its correlation, positions of the main rule
    pd.DataFrame(daily).round(8).to_csv(OUT / "state_daily.csv.gz")
    rho = rho_daily(f, 252)
    rho_m = rho_monthly(f, 36)
    pd.DataFrame({"rho252": rho.loc["1962-12-01":]}).resample("W-FRI").last().round(
        4
    ).to_csv(OUT / "rho252_weekly.csv")
    rho_m.loc["1962":].round(4).rename("rho36m").to_csv(OUT / "rho36m_monthly.csv")
    main_pos = D.positions(gated(lv, sv, sv_all["corr252"][1]), idx)["A"].loc[start:]
    main_pos[main_pos.diff() != 0].rename("corr252_A").to_csv(
        OUT / "positions_main_A.csv"
    )
    (OUT / "state.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    log("sandbox_run", what=f"{len(sv_all)} state variants (plan.md §4) x A/B, net, gross and 2x costs, on the 60/40 "
        f"proxy; G164 D and D_12 as baselines; luck line {DRAWS} draws seed {SEED}",
        main={r: {k: res['variants']['corr252'][r][k] for k in ('max_dd', 'calmar')} | {"verdict": res['variants']['corr252'][r]['verdict']} for r in "AB"},
        luck=res["luck"])  # fmt: skip


if __name__ == "__main__":
    main()
