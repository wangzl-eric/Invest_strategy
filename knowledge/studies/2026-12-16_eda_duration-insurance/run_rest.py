"""IDEA-103 EDA (G157): counted looks (plan §4), sleeve, premium and payout, 60/40 proxy, neighbourhood (plan §6).

Reads ``results/regimes.json`` (dated from yields first, ``date_regimes.py``). Data to 2021-12-31 only (DX136).
Run: ``PYTHONPATH=. python <folder>/run_rest.py [--looks]``; ``--looks`` records the three P7 looks and stops.
"""

from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("idea103_checks", HERE / "checks.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)

LOG = HERE / "sandbox_log.jsonl"
OUT = HERE / "results"
TD = 252
FLIP_BP = 0.0002
SHORT_FEE, STRESS_FEE = 0.005, 0.010
GRID = (3, 6, 9, 12, 15, 18, 24)
WIN = ("1963-01-01", "2021-12-31")
EX = ("1982-01-01", "2021-12-31")
WINDOWS_6040 = {
    "1973-74": ("1973-01-01", "1974-12-31"),
    "1977-81": ("1977-01-01", "1981-09-30"),
    "1987": ("1987-08-01", "1987-11-30"),
    "2000-02": ("2000-09-01", "2002-10-31"),
    "2008": ("2008-01-01", "2008-12-31"),
    "2020-03": ("2020-02-19", "2020-03-23"),
}
QUESTIONS = {
    "P7-1": (
        "does $S_m$ predict the 10-year sleeve's excess return over the next month",
        21,
    ),
    "P7-2": (
        "does $S_m$ predict the 10-year sleeve's excess return over the next 3 months",
        63,
    ),
    "P7-3": (
        "does $S_m$ predict the 10-year sleeve's excess return over the next 6 months",
        126,
    ),
}


def log(event: str, **kw):
    rec = {
        "time": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "goal": "G157",
        "event": event,
    }
    rec.update(kw)
    with LOG.open("a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


def run_looks(ctx):
    from knowledge.shared.eda.predictive import Look, run_look

    sc = ctx.sc.loc["1963-01-01":"2021-11-30"].to_frame("UST10")
    ret = ctx.st.loc["1963-01-01":].to_frame("UST10")
    out = {}
    for lid, (q, h) in QUESTIONS.items():
        look = Look(card="IDEA-103", look_id=lid, family="ts_momentum", evidence_tier="novel", horizon=h, question=q, scope="time_series")  # fmt: skip
        r = run_look(look, sc, ret, plan_path=HERE / "eda_plan.md")
        keys = (
            "ic_mean",
            "slope",
            "t",
            "n",
            "p_value",
            "bh_adjusted_p",
            "n_family_specs",
            "ledger_id",
        )
        out[lid] = {k: r.get(k) for k in keys}
        log("p7_look", look=lid, trial=False, counted_look=True, **out[lid])
    (OUT / "p7_looks.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    return out


# ---------------------------------------------------------------- overlays


def daily_pos(score: pd.Series, idx: pd.DatetimeIndex, rule: str) -> pd.Series:
    """Score set at month-end m, held from the next session through month m+1."""
    s = score.reindex(idx).ffill().shift(1)
    if rule == "L":
        return pd.Series(1.0, index=idx)
    if rule == "A":
        return (s > 0).astype(float).where(s.notna())
    if rule == "B":
        return s
    if rule == "A0":
        return (s >= 0).astype(float).where(s.notna())
    if rule == "B0":
        return np.sign(s).where(s != 0, 1.0).where(s.notna())
    raise ValueError(rule)


def overlay_returns(
    r: pd.Series, lev: pd.Series, pos: pd.Series, fee: float
) -> pd.Series:
    """Sleeve return times position, less 2 bp per unit of notional changed and the short's yearly fee."""
    notional = (pos * lev).fillna(0.0)
    cost = (
        FLIP_BP * (pos.diff().abs() * lev).fillna(0.0)
        + fee / TD * (notional < 0) * notional.abs()
    )
    return (notional * r - cost).where(pos.notna()).dropna()


def metrics(r: pd.Series) -> dict:
    r = r.dropna()
    yrs = len(r) / TD
    sh = r.mean() / r.std() * np.sqrt(TD)
    eq = (1 + r).cumprod()
    dd = float((eq / eq.cummax() - 1).min())
    cagr = float(eq.iloc[-1] ** (1 / yrs) - 1)
    m = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    q = r.quantile(0.01)
    return {
        "sharpe": round(float(sh), 3),
        "t": round(float(sh * np.sqrt(yrs)), 2),
        "ann_return": round(cagr, 4),
        "ann_vol": round(float(r.std() * np.sqrt(TD)), 4),
        "max_dd": round(dd, 4),
        "calmar": round(cagr / abs(dd), 3) if dd < 0 else None,
        "worst_month": round(float(m.min()), 4),
        "skew_monthly": round(float(m.skew()), 2),
        "worst_1pct_day_mean": round(float(r[r <= q].mean()), 4),
        "years": round(yrs, 1),
    }


def sleeve_books(ctx, long_months=12):
    sc = C.trend_score(ctx.mret, long_months)
    r, lev = ctx.r10, ctx.k
    idx = r.loc[WIN[0] : WIN[1]].index
    books = {}
    for name, rule, fee in (("L", "L", 0), ("A", "A", 0), ("B", "B", SHORT_FEE), ("B_stress", "B", STRESS_FEE), ("A0", "A0", 0), ("B0", "B0", SHORT_FEE)):  # fmt: skip
        books[name] = overlay_returns(
            r.loc[idx], lev.loc[idx], daily_pos(sc, idx, rule), fee
        )
    return pd.DataFrame(books).dropna(), sc


# ---------------------------------------------------------------- premium and payout


def premium_payout(ctx, books: pd.DataFrame) -> dict:
    lab = ctx.lab.copy()
    lab.index = lab.index.to_period("M")
    per = books.index.to_period("M")
    mlab = pd.Series(lab.reindex(per).to_numpy(), index=books.index)
    bears = {x["start"]: x for x in ctx.reg["bears"]}
    sec = (books.index >= "1965-01-01") & (books.index <= "1981-09-30")
    out = {}
    for b in [c for c in books.columns if c != "L"]:
        d = books[b] - books["L"]
        in_bear = mlab != "bull_or_chop"
        yrs_out = (~in_bear).sum() / TD
        ep = {}
        for s, x in bears.items():
            ep[s] = {
                "group": x["group"],
                "end": x["end"],
                "payout": round(float(d[mlab == s].sum()), 4),
            }
        grp = {}
        for v in ep.values():
            grp[v["group"]] = round(grp.get(v["group"], 0.0) + v["payout"], 4)
        pay, prem = float(d[in_bear].sum()), float(d[~in_bear].sum())
        pay_x, prem_x = float(d[in_bear & ~sec].sum()), float(d[~in_bear & ~sec].sum())
        out[b] = {
            "payout_total": round(pay, 4),
            "premium_total": round(prem, 4),
            "premium_per_year_outside_bears": round(prem / yrs_out, 4),
            "ratio": round(pay / -prem, 2) if prem < 0 else None,
            "payout_ex_secular": round(pay_x, 4),
            "premium_ex_secular": round(prem_x, 4),
            "ratio_ex_secular": round(pay_x / -prem_x, 2) if prem_x < 0 else None,
            "episodes": ep,
            "groups": grp,
            "groups_positive": int(sum(v > 0 for v in grp.values())),
            "n_groups": len(grp),
        }
    return out


# ---------------------------------------------------------------- 60/40 proxy


def book_6040(ctx, sc: pd.Series, rule: str, fee: float) -> pd.Series:
    """60% Mkt-RF and 40% the unscaled 10-year sleeve (times the overlay), weights reset at each month start."""
    # the PIT layer dates a yield one calendar day after its close (pit.py lag 1): put each bond return back on its
    # market date so it pairs with the same day's stock return; the score keeps its availability date (below)
    bd = ctx.r10.copy()
    bd.index = bd.index - pd.Timedelta(days=1)
    # union of stock and bond days: on a day one market is closed (Columbus Day, Veterans Day) that asset earns 0 and
    # the other keeps its return (an inner join dropped e.g. the +11% stock day of 2008-10-13, a bond holiday)
    j = pd.concat([ctx.mkt.rename("eq"), bd.rename("bd")], axis=1, join="outer").fillna(
        0.0
    )
    j = j.loc[WIN[0] : WIN[1]]
    if rule == "L":
        pos = pd.Series(1.0, index=j.index)
    else:  # a score available on date a is used from the first trading day after a
        u = j.index.union(sc.index)
        s = sc.reindex(u).ffill().shift(1).reindex(j.index)
        pos = {"A": (s > 0).astype(float).where(s.notna()), "B": s}[rule]
    bond = overlay_returns(j["bd"], pd.Series(1.0, index=j.index), pos, fee).reindex(
        j.index
    )
    j = j.assign(bd=bond).dropna()
    out = []
    for _, g in j.groupby(j.index.to_period("M")):
        v = 0.6 * (1 + g["eq"]).cumprod() + 0.4 * (1 + g["bd"]).cumprod()
        out.append(v / v.shift(1).fillna(1.0) - 1)
    return pd.concat(out)


def proxy_tables(ctx, sc: pd.Series) -> tuple:
    bk = pd.DataFrame({"plain": book_6040(ctx, sc, "L", 0), "A": book_6040(ctx, sc, "A", 0), "B": book_6040(ctx, sc, "B", SHORT_FEE)}).dropna()  # fmt: skip
    tab = {c: metrics(bk[c]) for c in bk}
    win = {}
    for w, (a, b) in WINDOWS_6040.items():
        s = bk.loc[a:b]
        win[w] = {c: round(float((1 + s[c]).prod() - 1), 4) for c in bk}
        win[w].update({f"dd_{c}": round(float(((1 + s[c]).cumprod() / (1 + s[c]).cumprod().cummax() - 1).min()), 4) for c in bk})  # fmt: skip
    return bk, tab, win


# ---------------------------------------------------------------- neighbourhood and luck line


def monthly_parts(ctx):
    idx = ctx.r10.loc[WIN[0] : WIN[1]].index
    st = (ctx.k * ctx.r10).loc[idx].dropna()
    per = st.index.to_period("M")
    s1 = st.groupby(per).sum()
    s2 = (st**2).groupby(per).sum()
    n = st.groupby(per).size()
    kk = ctx.k.loc[st.index].groupby(per).first()
    return s1, s2, n, kk


def fast_sharpe(pos: np.ndarray, s1, s2, n, kk, fee: float) -> np.ndarray:
    """Sharpe of monthly-constant positions on the daily scaled sleeve; pos is (draws, months)."""
    dpos = np.abs(np.diff(pos, axis=-1, prepend=pos[..., :1]))
    cost = FLIP_BP * dpos * kk + fee / TD * n * kk * np.clip(-pos, 0, None)
    N = n.sum()
    mu = ((pos * s1) - cost).sum(-1) / N
    m2 = ((pos**2) * s2).sum(-1) / N
    return mu / np.sqrt(m2 - mu**2) * np.sqrt(TD)


def neighbourhood(ctx, draws=1000, seed=157):
    s1, s2, n, kk = (x.to_numpy() for x in monthly_parts(ctx))
    months = monthly_parts(ctx)[0].index
    base = fast_sharpe(np.ones((1, len(months))), s1, s2, n, kk, 0)[0]
    real, flips, shares = {}, {}, {}
    for L in GRID:
        sc = C.trend_score(ctx.mret, L)
        sc.index = sc.index.to_period("M")
        s = sc.shift(1).reindex(months)  # held in month m
        s = s.fillna(1.0).to_numpy()  # before the first score: long (as L)
        a = (s > 0).astype(float)
        real[L] = {
            "A_gain": round(float(fast_sharpe(a[None], s1, s2, n, kk, 0)[0] - base), 3),
            "B_gain": round(
                float(fast_sharpe(s[None], s1, s2, n, kk, SHORT_FEE)[0] - base), 3
            ),
        }
        flips[L] = float(np.mean(s[1:] != s[:-1]))
        shares[L] = [float(np.mean(s == v)) for v in (-1.0, 0.0, 1.0)]
    rng = np.random.default_rng(seed)
    states = np.array([-1.0, 0.0, 1.0])
    best_a, best_b = np.full(draws, -np.inf), np.full(draws, -np.inf)
    T = len(months)
    for L in GRID:
        p, w = flips[L], np.array(shares[L])
        x = np.empty((draws, T))
        x[:, 0] = rng.choice(states, size=draws, p=w)
        for t in range(1, T):
            cur = x[:, t - 1]
            ci = (cur + 1).astype(int)  # index of the current state
            o1, o2 = (ci + 1) % 3, (ci + 2) % 3  # the two other states
            p1 = w[o1] / np.maximum(w[o1] + w[o2], 1e-12)
            pick = np.where(rng.random(draws) < p1, o1, o2)
            sw = rng.random(draws) < p
            x[:, t] = np.where(sw, states[pick], cur)
        best_a = np.maximum(
            best_a, fast_sharpe((x > 0).astype(float), s1, s2, n, kk, 0) - base
        )
        best_b = np.maximum(best_b, fast_sharpe(x, s1, s2, n, kk, SHORT_FEE) - base)
    luck = {
        "A_q95": round(float(np.quantile(best_a, 0.95)), 3),
        "A_median": round(float(np.median(best_a)), 3),
        "B_q95": round(float(np.quantile(best_b, 0.95)), 3),
        "B_median": round(float(np.median(best_b)), 3),
        "draws": draws,
        "seed": seed,
        "statistic": "best Sharpe gain over always long across the seven lookbacks, random three-state signs with each lookback's flip rate and state shares",  # noqa: E501
    }
    return {"always_long_sharpe_fast": round(float(base), 3), "real": real, "flip_rate": {k: round(v, 3) for k, v in flips.items()}, "luck": luck}  # fmt: skip


def grid_proxy(ctx):
    out = {}
    for L in GRID:
        sc = C.trend_score(ctx.mret, L)
        books, _ = sleeve_books(ctx, L)
        bk = pd.DataFrame(
            {"A": book_6040(ctx, sc, "A", 0), "B": book_6040(ctx, sc, "B", SHORT_FEE)}
        ).dropna()
        out[L] = {
            "sleeve_sharpe": {c: metrics(books[c])["sharpe"] for c in ("L", "A", "B")},
            "proxy": {
                c: {k: metrics(bk[c])[k] for k in ("sharpe", "max_dd", "calmar")}
                for c in bk
            },
        }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--looks", action="store_true")
    args = ap.parse_args()
    ctx = C.build_context()
    OUT.mkdir(exist_ok=True)
    if args.looks:
        print(json.dumps(run_looks(ctx), indent=1, default=str))
        return
    books, sc = sleeve_books(ctx)
    res = {
        "sleeve": {c: metrics(books[c]) for c in books},
        "sleeve_1982_2021": {c: metrics(books[c].loc[EX[0] :]) for c in books},
        "premium_payout": premium_payout(ctx, books),
    }
    bk, tab, win = proxy_tables(ctx, sc)
    res["proxy_6040"] = tab
    res["proxy_6040_1982_2021"] = {c: metrics(bk[c].loc[EX[0] :]) for c in bk}
    res["proxy_windows"] = win
    res["corr"] = {
        "A_vs_mkt": round(float(books["A"].corr(ctx.mkt.reindex(books.index))), 3),
        "B_vs_mkt": round(float(books["B"].corr(ctx.mkt.reindex(books.index))), 3),
        "A_vs_L": round(float(books["A"].corr(books["L"])), 3),
        "B_vs_L": round(float(books["B"].corr(books["L"])), 3),
    }
    res["score_shares"] = {
        str(v): round(float((sc.loc[WIN[0] :] == v).mean()), 3)
        for v in (-1.0, 0.0, 1.0)
    }
    res["grid"] = grid_proxy(ctx)
    res["neighbourhood"] = neighbourhood(ctx)
    (OUT / "rest.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    books.round(8).to_csv(OUT / "sleeve_daily.csv.gz")
    bk.round(8).to_csv(OUT / "proxy_daily.csv.gz")
    log("sandbox_run", trial=False, counted_look=False, what="sleeve, premium/payout, 60/40 proxy, grid 3-24, luck line 1000 draws seed 157")  # fmt: skip
    print(
        json.dumps(
            {k: res[k] for k in ("sleeve", "proxy_6040", "proxy_windows", "corr")},
            indent=0,
        )[:6000]
    )
    for b, v in res["premium_payout"].items():
        print(b, {k: v[k] for k in v if k not in ("episodes",)})
    print(json.dumps(res["neighbourhood"], indent=0))


if __name__ == "__main__":
    main()
