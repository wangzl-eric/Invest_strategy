"""G164: the G157 duration-trend insurance overlay at daily decisions (DX136 train sandbox, data to 2021-12-31).

Reuses G157's loaders, FRED 10-year sleeve, 60/40 proxy (monthly reset, holiday-join fix 9228d09a), bear groups and
costs from ``knowledge/studies/2026-12-16_eda_duration-insurance`` (imported, not copied). Only the overlay's decision
frequency, its no-trade filter and its signal form change. Every run appends a line to ``sandbox_log.jsonl``.

Run: ``PYTHONPATH=. python knowledge/studies/2026-12-17_sandbox_daily-insurance/run_daily.py``.
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
G157 = HERE.parent / "2026-12-16_eda_duration-insurance"
OUT = HERE / "results"
LOG = HERE / "sandbox_log.jsonl"


def _load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


R = _load("g157_run_rest", G157 / "run_rest.py")
C = R.C
TD = 252
WIN = R.WIN
SWITCH_BP = (
    R.FLIP_BP
)  # 2 bp of the sleeve's notional per unit of position changed (G157 plan: ZN ~1.4 bp, rounded up)
SHORT_FEE = R.SHORT_FEE  # 0.50% a year on a short position
COSTS = {
    "gross": (0.0, 0.0),
    "net": (SWITCH_BP, SHORT_FEE),
    "net2x": (2 * SWITCH_BP, 2 * SHORT_FEE),
}
PERIODS = {
    "1963-81": ("1963-01-01", "1981-12-31"),
    "1982-2021": ("1982-01-01", "2021-12-31"),
}
WINDOWS = dict(R.WINDOWS_6040, **{"2008-09..2009-03": ("2008-09-01", "2009-03-31")})
DEAD_ZONES = (
    0.0025,
    0.005,
    0.01,
)  # on the 21-session excess return of the unscaled sleeve
CONFIRM = (3, 5, 10)
DRAWS, SEED = 400, 164


def log(event: str, **kw):
    rec = {"time": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "goal": "G164", "event": event,
           "trial": False, "counted_look": False}  # fmt: skip
    rec.update(kw)
    with LOG.open("a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


# ---------------------------------------------------------------- daily scores (on FRED availability dates)


def _sgn(x: pd.Series) -> pd.Series:
    return np.sign(x).where(x.notna())


def score_returns(
    r: pd.Series, long_n: int | None, short_n: int | None, dead: float = 0.0
) -> pd.Series:
    """S_t = 1/2 sign(R over long_n sessions) + 1/2 sign(R over short_n sessions); one vote alone if the other is None.

    ``dead`` > 0: the short vote keeps its last sign until the short return leaves [-dead, +dead] (hysteresis).
    """
    lr = np.log1p(r)
    parts = []
    if long_n:
        parts.append(_sgn(lr.rolling(long_n).sum()))
    if short_n:
        cs = np.expm1(lr.rolling(short_n).sum())
        if dead > 0:
            v = pd.Series(
                np.where(cs > dead, 1.0, np.where(cs < -dead, -1.0, np.nan)),
                index=cs.index,
            )
            v = v.ffill().where(cs.notna())
            parts.append(v)
        else:
            parts.append(_sgn(cs))
    s = sum(parts) / len(parts)
    return s.dropna()


def score_ma(r: pd.Series, long_n=200, short_n=20) -> pd.Series:
    """Moving-average analogue: P the sleeve's excess-return index; 1/2 sign(P - MA200) + 1/2 sign(P - MA20)."""
    p = np.exp(np.log1p(r).cumsum())
    s = 0.5 * _sgn(p - p.rolling(long_n).mean()) + 0.5 * _sgn(
        p - p.rolling(short_n).mean()
    )
    return s.dropna()


def sample(s: pd.Series, freq: str) -> pd.Series:
    """Keep the score only on the last availability date of each week or month (decided then, held until the next)."""
    per = s.index.to_period(freq)
    return s.groupby(per).tail(1)


# ---------------------------------------------------------------- positions on market dates (G157 timing)


def market_frame(ctx) -> pd.DataFrame:
    """G157's join: bond back on its market date, union of stock and bond days, a closed market earns 0."""
    bd = ctx.r10.copy()
    bd.index = bd.index - pd.Timedelta(days=1)
    j = pd.concat([ctx.mkt.rename("eq"), bd.rename("bd")], axis=1, join="outer")
    j["bond_open"] = j["bd"].notna()
    j = j.fillna({"eq": 0.0, "bd": 0.0})
    k = ctx.k.copy()
    k.index = k.index - pd.Timedelta(days=1)
    j["k"] = k.reindex(j.index).ffill()
    return j.loc[WIN[0] : WIN[1]]


def held(sc: pd.Series, idx: pd.DatetimeIndex) -> pd.Series:
    """A score available on date a is used from the first trading day after a (G157 book_6040)."""
    u = idx.union(sc.index)
    return sc.reindex(u).ffill().shift(1).reindex(idx)


def confirm(pos: pd.Series, k: int) -> pd.Series:
    """Trade to a new position only after the rule has asked for it on k sessions in a row."""
    x = pos.to_numpy()
    out = np.full(len(x), np.nan)
    cur, cand, run = np.nan, np.nan, 0
    for i, v in enumerate(x):
        if np.isnan(v):
            continue
        if np.isnan(cur):
            cur = v
        elif v == cur:
            cand, run = np.nan, 0
        else:
            run = run + 1 if v == cand else 1
            cand = v
            if run >= k:
                cur, cand, run = v, np.nan, 0
        out[i] = cur
    return pd.Series(out, index=pos.index)


def positions(sc: pd.Series, idx, k_confirm: int = 0) -> dict:
    s = held(sc, idx)
    a = (s > 0).astype(float).where(s.notna())
    b = s.copy()
    if k_confirm:
        a, b = confirm(a, k_confirm), confirm(b, k_confirm)
    return {"A": a, "B": b}


# ---------------------------------------------------------------- books


def bond_side(
    q: pd.Series, pos: pd.Series, lev: pd.Series, bp: float, fee: float
) -> pd.Series:
    notional = (pos * lev).fillna(0.0)
    cost = (
        bp * (pos.diff().abs() * lev).fillna(0.0)
        + fee / TD * (notional < 0) * notional.abs()
    )
    return (notional * q - cost).where(pos.notna())


def book_6040(
    j: pd.DataFrame, pos: pd.Series | None, bp: float, fee: float
) -> pd.Series:
    one = pd.Series(1.0, index=j.index)
    bd = j["bd"] if pos is None else bond_side(j["bd"], pos, one, bp, fee)
    x = pd.DataFrame({"eq": j["eq"], "bd": bd}).dropna()
    per = x.index.to_period("M")
    ce = (1 + x["eq"]).groupby(per).cumprod()
    cb = (1 + x["bd"]).groupby(per).cumprod()
    v = 0.6 * ce + 0.4 * cb
    prev = v.groupby(per).shift(1).fillna(1.0)
    return v / prev - 1


def sleeve_book(
    j: pd.DataFrame, pos: pd.Series | None, bp: float, fee: float
) -> pd.Series:
    """The 10% vol-scaled sleeve (G157 M-100..M-102) on bond market days, with the same timing as the 60/40."""
    b = j[j["bond_open"]]
    p = pd.Series(1.0, index=b.index) if pos is None else pos.reindex(b.index)
    return bond_side(b["bd"], p, b["k"], bp if pos is not None else 0.0, fee).dropna()


# ---------------------------------------------------------------- statistics


def nw_t(d: pd.Series, lags: int = 10) -> float:
    if not d.abs().sum():
        return 0.0
    x = d.dropna().to_numpy() - d.mean()
    n = len(x)
    g = (x @ x) / n
    for L in range(1, lags + 1):
        g += 2 * (1 - L / (lags + 1)) * (x[L:] @ x[:-L]) / n
    return float(d.mean() / np.sqrt(g / n))


def window(r: pd.Series, a, b) -> dict:
    s = r.loc[a:b]
    eq = (1 + s).cumprod()
    return {
        "ret": round(float(eq.iloc[-1] - 1), 4),
        "dd": round(float((eq / eq.cummax() - 1).min()), 4),
    }


def trading(pos: pd.Series) -> dict:
    p = pos.dropna()
    yrs = len(p) / TD
    d = p.diff().abs().fillna(0.0)
    return {"switches_per_year": round(float((d > 0).sum() / yrs), 2), "turnover_per_year": round(float(d.sum() / yrs), 2),
            "share_long": round(float((p > 0).mean()), 3), "share_flat": round(float((p == 0).mean()), 3),
            "share_short": round(float((p < 0).mean()), 3)}  # fmt: skip


def summarize(r: pd.Series, plain: pd.Series) -> dict:
    m = R.metrics(r)
    out = {
        k: m[k]
        for k in (
            "sharpe",
            "t",
            "ann_return",
            "ann_vol",
            "max_dd",
            "calmar",
            "worst_month",
        )
    }
    d = (r - plain).dropna()
    out["diff_ann"] = round(float(d.mean() * TD), 4)
    out["diff_t_nw10"] = round(nw_t(d), 2)
    for p, (a, b) in PERIODS.items():
        mp = R.metrics(r.loc[a:b])
        out[p] = {k: mp[k] for k in ("sharpe", "max_dd", "calmar", "ann_return")}
    out["windows"] = {w: window(r, a, b) for w, (a, b) in WINDOWS.items()}
    return out


def payouts(ctx, j, pos: pd.Series, bp, fee) -> dict:
    """G157's premium/payout split on the scaled sleeve: overlay minus always-long, summed by bear and group."""
    L = sleeve_book(j, None, 0.0, 0.0)
    d = (sleeve_book(j, pos, bp, fee) - L).dropna()
    lab = ctx.lab.copy()
    lab.index = lab.index.to_period("M")
    mlab = pd.Series(lab.reindex(d.index.to_period("M")).to_numpy(), index=d.index)
    grp = {}
    for x in ctx.reg["bears"]:
        grp[x["group"]] = grp.get(x["group"], 0.0) + float(d[mlab == x["start"]].sum())
    inb = mlab != "bull_or_chop"
    pay, prem = float(d[inb].sum()), float(d[~inb].sum())
    return {"groups": {k: round(v, 4) for k, v in grp.items()}, "groups_positive": int(sum(v > 0 for v in grp.values())),
            "payout_total": round(pay, 4), "premium_total": round(prem, 4),
            "ratio": round(pay / -prem, 2) if prem < 0 else None}  # fmt: skip


# ---------------------------------------------------------------- variants


def variants(ctx, idx) -> dict:
    r = ctx.r10
    d0 = score_returns(r, 252, 21)
    v = {
        "M": ("月度（G157 原样）", positions(ctx.sc, idx)),
        "Md": ("月度，用日度分数", positions(sample(d0, "M"), idx)),
        "W": ("每周", positions(sample(d0, "W-FRI"), idx)),
        "D": ("每日，不过滤", positions(d0, idx)),
    }
    for k in CONFIRM:
        v[f"D_c{k}"] = (f"每日，连续 {k} 天确认", positions(d0, idx, k_confirm=k))
    for z in DEAD_ZONES:
        v[f"D_z{int(z * 1e4)}"] = (
            f"每日，短票死区 ±{z * 100:.2f}%",
            positions(score_returns(r, 252, 21, dead=z), idx),
        )
    v["D_ma"] = ("每日，均线 200 日 / 20 日", positions(score_ma(r), idx))
    v["D_6_1"] = ("每日，6 个月 / 1 个月", positions(score_returns(r, 126, 21), idx))
    v["D_12_2w"] = ("每日，12 个月 / 2 周", positions(score_returns(r, 252, 10), idx))
    v["D_12"] = ("每日，只用 12 个月", positions(score_returns(r, 252, None), idx))
    return v


# ---------------------------------------------------------------- luck line (best of N on random positions)


def _random_positions(rng, draws, T, p_switch, states, shares):
    states = np.asarray(states, float)
    w = np.asarray(shares, float)
    w = w / w.sum()
    x = np.empty((draws, T))
    cur = rng.choice(len(states), size=draws, p=w)
    sw = rng.random((draws, T)) < p_switch
    u = rng.random((draws, T))
    n = len(states)
    for t in range(T):
        if t:
            if n == 2:
                cur = np.where(sw[:, t], 1 - cur, cur)
            else:
                o1, o2 = (cur + 1) % 3, (cur + 2) % 3
                p1 = w[o1] / np.maximum(w[o1] + w[o2], 1e-12)
                pick = np.where(u[:, t] < p1, o1, o2)
                cur = np.where(sw[:, t], pick, cur)
        x[:, t] = states[cur]
    return x


def _calmar_batch(x, eq, bd, month_id, bp, fee):
    """60/40 with the bond side times x (draws x days), monthly reset; returns Calmar per draw."""
    dpos = np.abs(np.diff(x, axis=1, prepend=x[:, :1]))
    br = x * bd - bp * dpos - fee / TD * np.clip(-x, 0, None)
    lb = np.log1p(br)
    cs = np.cumsum(lb, axis=1)
    starts = np.r_[0, np.flatnonzero(np.diff(month_id)) + 1]
    seg = np.repeat(np.arange(len(starts)), np.diff(np.r_[starts, len(month_id)]))
    base = np.concatenate([np.zeros((cs.shape[0], 1)), cs[:, starts[1:] - 1]], axis=1)[
        :, seg
    ]
    cb = np.exp(cs - base)
    le = np.log1p(eq)
    ce_all = np.cumsum(le)
    ce = np.exp(ce_all - np.r_[0.0, ce_all[starts[1:] - 1]][seg])
    v = 0.6 * ce + 0.4 * cb
    first = np.zeros(len(month_id), bool)
    first[starts] = True
    vprev = np.where(first, 1.0, np.roll(v, 1, axis=1))
    ret = v / vprev - 1
    ec = np.exp(np.cumsum(np.log1p(ret), axis=1))
    dd = (ec / np.maximum.accumulate(ec, axis=1) - 1).min(axis=1)
    cagr = ec[:, -1] ** (TD / ec.shape[1]) - 1
    return cagr / np.abs(dd)


def luck_line(j, pos_by_variant: dict, plain_calmar: float, bp, fee) -> dict:
    rng = np.random.default_rng(SEED)
    eq, bd = j["eq"].to_numpy(), j["bd"].to_numpy()
    month_id = j.index.year.to_numpy() * 12 + j.index.month.to_numpy()
    T = len(j)
    out = {}
    for rule, states in (("A", (0.0, 1.0)), ("B", (-1.0, 0.0, 1.0))):
        best = np.full(DRAWS, -np.inf)
        for name, pos in pos_by_variant.items():
            p = pos[rule].reindex(j.index).fillna(1.0).to_numpy()
            p_sw = float(np.mean(p[1:] != p[:-1]))
            shares = [max(float(np.mean(p == s)), 1e-9) for s in states]
            for c0 in range(0, DRAWS, 100):
                n = min(100, DRAWS - c0)
                x = _random_positions(rng, n, T, p_sw, states, shares)
                cal = _calmar_batch(x, eq, bd, month_id, bp, fee)
                best[c0 : c0 + n] = np.maximum(best[c0 : c0 + n], cal - plain_calmar)
        out[rule] = {
            "q95": round(float(np.quantile(best, 0.95)), 4),
            "median": round(float(np.median(best)), 4),
        }
    out.update({"draws": DRAWS, "seed": SEED, "n_variants": len(pos_by_variant),
                "statistic": "best 60/40 Calmar gain over plain across the N variants; each variant's position replaced by a "
                             "random chain with its daily switch rate and its shares of time in each state; net costs"})  # fmt: skip
    return out


# ---------------------------------------------------------------- main


def main():
    OUT.mkdir(exist_ok=True)
    ctx = C.build_context()
    j = market_frame(ctx)
    idx = j.index

    # step 1: reproduce G157 (its own functions, its own numbers)
    bk, tab, win = R.proxy_tables(ctx, ctx.sc)
    old = json.loads((G157 / "results" / "rest.json").read_text())
    repro = {}
    for c in ("plain", "A", "B"):
        repro[c] = {"max_dd": [tab[c]["max_dd"], old["proxy_6040"][c]["max_dd"]],
                    "calmar": [tab[c]["calmar"], old["proxy_6040"][c]["calmar"]],
                    "calmar_1982_2021": [R.metrics(bk[c].loc["1982":])["calmar"], old["proxy_6040_1982_2021"][c]["calmar"]],
                    "ret_2008": [win["2008"][c], old["proxy_windows"]["2008"][c]],
                    "calmar_1963_81_new": R.metrics(bk[c].loc[:"1981"])["calmar"]}  # fmt: skip
    ok = all(
        v[0] == v[1]
        for c in repro.values()
        for k, v in c.items()
        if isinstance(v, list)
    )
    log("reproduce_g157", ok=ok, what="G157 proxy_tables re-run vs its rest.json")
    if not ok:
        raise SystemExit(f"G157 does not reproduce: {repro}")

    start = bk.index[
        0
    ]  # 1963-02-01: G157's first day with a score; every book here starts on it
    plain = book_6040(j, None, 0, 0).loc[start:]
    assert np.allclose(
        plain.to_numpy(), bk["plain"].reindex(plain.index).to_numpy(), atol=1e-12
    ), "own 60/40 != G157"
    var = variants(ctx, idx)
    j = j.loc[start:]
    res = {"reproduce_g157": repro, "plain": summarize(plain, plain), "variants": {}}
    daily = {"plain": plain}
    for name, (label, pos) in var.items():
        row = {"label": label}
        for rule in ("A", "B"):
            p = pos[rule]
            rr = {}
            for ck, (bp, fee) in COSTS.items():
                b = book_6040(j, p.loc[start:], bp, fee)
                rr[ck] = summarize(b, plain)
                if ck == "net":
                    daily[f"{name}_{rule}"] = b
            rr["trading"] = trading(p.loc[start:])
            rr["payouts"] = payouts(ctx, j, p.loc[start:], *COSTS["net"])
            row[rule] = rr
        res["variants"][name] = row
        print(
            name,
            label,
            {
                r: (
                    row[r]["net"]["max_dd"],
                    row[r]["net"]["calmar"],
                    row[r]["trading"]["switches_per_year"],
                )
                for r in "AB"
            },
        )
    pc = res["plain"]["calmar"]
    res["luck"] = luck_line(j, {k: v[1] for k, v in var.items()}, pc, *COSTS["net"])
    m_pay = res["variants"]["M"]["A"]["payouts"]["groups"]
    res["payout_timing_note"] = {
        "M_A_groups_here": m_pay,
        "M_A_groups_g157": old["premium_payout"]["A"]["groups"],
    }
    pd.DataFrame(daily).round(8).to_csv(OUT / "proxy_daily.csv.gz")
    pos_out = {
        f"{k}_{r}": v[1][r]
        for k, v in var.items()
        for r in "AB"
        if k in ("M", "D", "D_c5", "W")
    }
    pd.DataFrame(pos_out).loc["2007-06-01":"2009-12-31"].to_csv(
        OUT / "positions_2007_2009.csv"
    )
    da = var["D"][1]["A"].loc[start:]
    da[da.diff() != 0].rename("D_A").to_csv(
        OUT / "positions_daily_A.csv"
    )  # change days only (holdings panel of 图 1)
    # page inputs: the episode's yields on market dates and worked examples of the score (saved values, no new statistic)
    y = ctx.fred["DGS10"].copy()
    y.index = y.index - pd.Timedelta(days=1)
    y.loc["2008-08-01":"2009-04-30"].to_csv(OUT / "dgs10_2008_2009.csv")
    lr = np.log1p(ctx.r10)
    ex = {}
    for d in ("2008-10-10", "2008-11-04", "1994-03-01"):
        t = ctx.r10.index[ctx.r10.index.get_indexer([pd.Timestamp(d)], method="pad")[0]]
        p_ = np.exp(lr.cumsum())
        ex[d] = {"pit_date": str(t.date()), "R252": round(float(np.expm1(lr.rolling(252).sum()).loc[t]), 4),
                 "R21": round(float(np.expm1(lr.rolling(21).sum()).loc[t]), 4),
                 "S": float(score_returns(ctx.r10, 252, 21).loc[t]),
                 "P_over_MA200": round(float((p_ / p_.rolling(200).mean() - 1).loc[t]), 4),
                 "P_over_MA20": round(float((p_ / p_.rolling(20).mean() - 1).loc[t]), 4)}  # fmt: skip
    res["examples"] = ex
    (OUT / "daily.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    log("sandbox_run", what=f"{len(var)} variants x A/B x 3 cost levels on the 60/40 proxy and the scaled sleeve; "
        f"luck line {DRAWS} draws seed {SEED}", luck=res["luck"])  # fmt: skip
    print(json.dumps(res["luck"], indent=0))


if __name__ == "__main__":
    main()
