# 2026-12-16: created by researcher session spare-4 (lead goal G141). Plan: eda_plan.md (committed first, 405a6601).
"""The base book split into ten signals, and whether they rebuild it. Training years only, G134's bench and its clock.

    DATA_LAKE_ROOT=<main checkout>/data_lake PYTHONPATH=. python <this folder>/signals.py

Writes ``results/daily.csv.gz`` (every signal, both books, both rebuilds), ``results/positions.csv.gz`` (month-end targets
of every signal) and ``results/decomposition.json``; one line per run in ``sandbox_log.jsonl``. No trial, no ledger row.
Nothing after the bench's CLOCK (2021-12-31) is read.

Correction 2026-12-16, before any page: the first run charged VOLT's leverage the engine's 1.5% borrowing spread, which
section 3 of the plan excludes from the common form (logged as the first "rebuild" lines); VOLT now pays cash only.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT, LOG = HERE / "results", HERE / "sandbox_log.jsonl"
STUDIES = HERE.parent
BENCH = STUDIES / "2026-12-13_train_bench" / "bench.py"
BEST = STUDIES / "2026-12-15_eda_best-book"
TD, UNIT = 252, 0.10

PREMIA = {  # section 2 of the plan, in its order
    "EQ": ["SPY", "IWM", "EFA", "EEM", "EWJ"],
    "TERM": ["SHY", "IEF", "TLT"],
    "TIPS": ["TIP"],
    "CREDIT": ["LQD", "HYG", "EMB"],
    "COMMOD": ["USO", "CPER", "DBA", "GSG"],
    "GOLD": ["GLD", "SLV"],
}
OVERLAYS = ["TREND", "STRESS", "VOLT", "DD"]
ORDER = [*PREMIA, *OVERLAYS]
EPISODES = {
    "2008": ("2008-01-01", "2008-12-31"),
    "2008-09 to 2008-11": ("2008-09-01", "2008-11-30"),
    "2015-08": ("2015-08-01", "2015-08-31"),
    "2018 Q4": ("2018-10-01", "2018-12-31"),
    "2020-03": ("2020-03-01", "2020-03-31"),
}
PASS_R2, PASS_MEAN = 0.90, 0.25  # plan section 5, fixed before the run


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def clean(v):
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple, np.ndarray)):
        return [clean(x) for x in v]
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    if isinstance(v, (np.integer, int)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return None if not np.isfinite(v) else round(float(v), 6)
    return v


def record(run: str, changed: str, read: str, number) -> None:
    """One line per run; the same run with the same number is not written twice."""
    past = [json.loads(x) for x in LOG.read_text().splitlines()] if LOG.exists() else []
    line = json.loads(json.dumps(clean({"run": run, "changed": changed, "read": read, "data_to": "2021-12-31", "number": number})))  # fmt: skip
    if any({k: x.get(k) for k in line} == line for x in past):
        return
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"time": now, **line}, ensure_ascii=False) + "\n")


# ------------------------------------------------------------------------------------------------ set-up
def setup() -> SimpleNamespace:
    from alpha_research.backtests.runners.allocator_book import trend_gate
    from alpha_research.backtests.strategies.manifest import load_manifest
    from alpha_research.portfolio import allocator as al

    b = load_module(BENCH, "g134_bench")
    ctx = b.load()
    man = load_manifest(b.module(b.G120, "variants").MANIFEST)
    p = man.params
    tradables = ctx.universe.drop(columns=ctx.cash)
    members = sorted({t for ts in p["sleeves"].values() for t in ts})
    if sorted(t for ts in PREMIA.values() for t in ts) != members:
        raise SystemExit("the six premia do not cover the book's 18 ETFs exactly")
    gate = b.locked(trend_gate(tradables[members], None, p["gate"]))
    unit = {s: al.inverse_vol_sleeve(tradables, ts, int(p["vol_window"])) for s, ts in PREMIA.items()}  # fmt: skip
    saved = b.locked(pd.read_csv(BENCH.parent / "results" / "daily.csv.gz", index_col="date", parse_dates=True))  # fmt: skip
    cand = b.locked(pd.read_csv(BEST / "results" / "candidate.csv.gz", index_col="date", parse_dates=True))  # fmt: skip
    ret = ctx.universe.ffill().pct_change(fill_method=None)
    return SimpleNamespace(
        b=b, ctx=ctx, params=p, gate=gate, unit=unit, saved=saved, cand=cand, ret=ret
    )


def engine(s, w: pd.DataFrame, borrow: bool = True) -> pd.Series:
    """Net daily return of month-end targets ``w`` (rows on issue dates), the bench's costs, fills at the next open.

    ``borrow=False``: leverage pays cash only, no spread (plan section 3: the common form charges no extra borrowing).
    """
    from alpha_research.review.engine import run_weights_backtest

    full = w.reindex(s.ctx.universe.index)
    issued = full.notna().any(axis=1)
    full.loc[issued] = full.loc[issued].fillna(0.0)
    kw = {**s.ctx.engine_kw(1.0), **({} if borrow else {"financing_spread": 0.0})}
    return run_weights_backtest(full, s.ctx.universe, **kw).daily_returns


def passed(s, w: pd.DataFrame, tiers: tuple, row) -> pd.Series:
    """Net return of targets through the bench's daily loop (alarm action and drawdown tiers inside it)."""
    from alpha_research.review.engine import run_weights_backtest

    t, _ = s.b.daily_pass(s.ctx, w.reindex(columns=s.ctx.risky).fillna(0.0), tiers, row)
    t = t.reindex(columns=s.ctx.universe.columns)
    issued = t.notna().any(axis=1)
    t.loc[issued] = t.loc[issued].fillna(0.0)
    return run_weights_backtest(t, s.ctx.universe, **s.ctx.engine_kw(1.0)).daily_returns


def month_ends(s, frame: pd.DataFrame) -> pd.DataFrame:
    """Rows of ``frame`` on the book's month-end dates from the first row with a full sleeve."""
    rows = frame.reindex(s.ctx.rebal)
    rows = rows[rows.notna().any(axis=1)]
    return rows.fillna(0.0)


# ------------------------------------------------------------------------------------------------ the ten signals
def build_signals(s) -> tuple[pd.DataFrame, dict, dict]:
    cash = s.ctx.rf
    ex, info, pos = {}, {"c": {}, "m_max": {}, "m_min": {}}, {}
    unit_net, gated_net = {}, {}
    vt = {}
    for name, tickers in PREMIA.items():
        u = month_ends(s, s.unit[name])
        g = s.gate[tickers].reindex(u.index).fillna(0.0)
        pos[name] = u
        unit_net[name] = engine(s, u)
        e = (unit_net[name] - cash.reindex(unit_net[name].index)).dropna()
        ex[name] = e
        gated_net[name] = engine(s, u * g).reindex(e.index)
        # volatility timing: 1 / sleeve volatility over 252 sessions, divided by its mean over the training month-ends
        daily = (
            u.reindex(s.ret.index).ffill().shift(1) * s.ret[tickers].fillna(0.0)
        ).sum(axis=1)
        daily = daily[daily.index > u.index[0]]
        sig = daily.rolling(TD, min_periods=126).std().reindex(u.index)
        m = (1.0 / sig).dropna()
        m = m / m.mean()
        info["m_max"][name], info["m_min"][name] = float(m.max()), float(m.min())
        uv = u.loc[m.index].mul(m, axis=0)
        vt[name] = (
            (engine(s, uv, borrow=False) - engine(s, u.loc[m.index]))
            .reindex(e.index)
            .fillna(0.0)
        )
        pos[f"{name}|gate"] = g
        pos[f"{name}|m"] = m.to_frame("m")
    first = max(x.index[0] for x in ex.values())
    out = {}
    for name in PREMIA:
        e = ex[name].loc[first:]
        c = UNIT / (e.std() * np.sqrt(TD))
        info["c"][name] = float(c)
        out[name] = c * ex[name]
        out[f"T|{name}"] = c * (
            gated_net[name] - unit_net[name].reindex(ex[name].index)
        )
        out[f"V|{name}"] = c * vt[name]
    f = pd.DataFrame(out).loc[first:]
    f["TREND"] = f[[f"T|{n}" for n in PREMIA]].mean(axis=1)
    f["VOLT"] = f[[f"V|{n}" for n in PREMIA]].mean(axis=1)

    # stress switch: the bench's `deep` row acting on the credit sleeve at 10% volatility
    deep = next(r for r in s.b.ROWS if r.key == "deep")
    u = pos["CREDIT"]
    switched, held = passed(s, u, (), deep), passed(s, u, (), None)
    f["STRESS"] = (info["c"]["CREDIT"] * (switched - held)).reindex(f.index).fillna(0.0)
    info["stress_days"] = int((s.ctx.alarms["deep"].reindex(f.index) > 0).sum())

    # drawdown rule: tiers on the equal-weight bundle of the six gated premia, scaled to 10% volatility
    bundle = sum(info["c"][n] / 6 * (pos[n] * pos[f"{n}|gate"]).reindex(columns=s.ctx.risky).fillna(0.0) for n in PREMIA)  # fmt: skip
    bundle = bundle.loc[bundle.index >= f.index[0] - pd.Timedelta(days=40)]
    plain = passed(s, bundle, (), None)
    k = UNIT / ((plain - cash.reindex(plain.index)).loc[first:].std() * np.sqrt(TD))
    info["dd_bundle_k"], info["dd_bundle_gross"] = float(k), float(
        k * bundle.sum(axis=1).mean()
    )
    with_tiers, without = passed(s, k * bundle, s.ctx.tiers, None), passed(
        s, k * bundle, (), None
    )
    f["DD"] = (with_tiers - without).reindex(f.index).fillna(0.0)
    info["bundle_excess"] = (without - cash.reindex(without.index)).reindex(f.index)
    if f[ORDER].isna().any().any():
        raise SystemExit("a signal has a hole")
    return s.b.locked(f), info, pos


# ------------------------------------------------------------------------------------------------ statistics
def fall(x: pd.Series) -> float:
    level = (1 + x).cumprod()
    return float((level / np.maximum(level.cummax(), 1.0) - 1).min())


def stats(x: pd.Series, spy: pd.Series, mix: pd.Series) -> dict:
    a = x.mean() * TD
    v = x.std() * np.sqrt(TD)
    dd = fall(x)
    month = (1 + x).groupby(x.index.to_period("M")).prod() - 1
    out = {
        "excess": a,
        "vol": v,
        "sharpe": a / v if v > 0 else None,
        "max_dd": dd,
        "calmar": a / abs(dd) if dd < 0 else None,
        "skew_daily": float(x.skew()),
        "skew_monthly": float(month.skew()),
        "worst_month": float(month.min()),
        "beta_spy": float(x.cov(spy) / spy.var()),
        "beta_6040": float(x.cov(mix) / mix.var()),
        "active_days": float((x != 0).mean()),
    }
    for n, (a_, b_) in EPISODES.items():
        out[n] = float((1 + x.loc[a_:b_]).prod() - 1)
    return out


def eig_view(c: pd.DataFrame) -> dict:
    lam, vec = np.linalg.eigh(c.to_numpy())
    order = np.argsort(lam)[::-1]
    lam, vec = lam[order], vec[:, order]
    for j in range(vec.shape[1]):  # sign: largest loading positive
        if vec[np.argmax(np.abs(vec[:, j])), j] < 0:
            vec[:, j] *= -1
    p = lam / lam.sum()
    cum = np.cumsum(p)
    w = np.ones(len(lam)) / len(lam)  # equal risk: every signal at 10% volatility
    z = vec.T @ w
    v = z**2 * lam
    q = v / v.sum()
    return {
        "share": p,
        "cumulative": cum,
        "for_80": int(np.searchsorted(cum, 0.80) + 1),
        "for_90": int(np.searchsorted(cum, 0.90) + 1),
        "entropy_bets": float(np.exp(-np.sum(p * np.log(p)))),
        "participation": float(lam.sum() ** 2 / np.sum(lam**2)),
        "meucci_equal_risk": float(np.exp(-np.sum(q[q > 0] * np.log(q[q > 0])))),
        "loadings": pd.DataFrame(
            vec, index=c.index, columns=[f"PC{i + 1}" for i in range(len(lam))]
        ),
    }


def ols(y: pd.Series, x: pd.DataFrame, const: bool) -> dict:
    a = np.c_[np.ones(len(x)), x.to_numpy()] if const else x.to_numpy()
    coef, *_ = np.linalg.lstsq(a, y.to_numpy(), rcond=None)
    fit = a @ coef
    resid = y.to_numpy() - fit
    sst = np.sum((y - y.mean()) ** 2)
    out = {"r2": float(1 - np.sum(resid**2) / sst)}
    names = (["const"] if const else []) + list(x.columns)
    out["coef"] = dict(zip(names, coef.tolist()))
    if const:
        n, k = a.shape
        s2 = np.sum(resid**2) / (n - k)
        se = np.sqrt(np.diag(s2 * np.linalg.inv(a.T @ a)))
        out["t"] = dict(zip(names, (coef / se).tolist()))
        unexplained = pd.Series(resid + coef[0], index=y.index)
    else:
        unexplained = pd.Series(resid, index=y.index)
    out["unexplained"] = {
        "excess": float(unexplained.mean() * TD),
        "vol": float(unexplained.std() * np.sqrt(TD)),
        "sharpe": float(unexplained.mean() / unexplained.std() * np.sqrt(TD)),
        "max_dd": fall(unexplained),
    }
    return out


def r2(y: pd.Series, yhat: pd.Series) -> float:
    return float(1 - np.sum((y - yhat) ** 2) / np.sum((y - y.mean()) ** 2))


# ------------------------------------------------------------------------------------------------ the two books
def notionals(s) -> dict:
    """Average month-end notional of each premium before the trend score, from each book's own targets."""
    books = load_module(BEST / "books.py", "g137_books")
    out = {}
    core = s.ctx.base["core"]  # recorded allocation without the score: k, ERC, 25% cap
    core = core[core.index >= s.saved.index[0] - pd.Timedelta(days=40)]
    out["recorded"] = {
        n: float(core[ts].sum(axis=1).mean()) for n, ts in PREMIA.items()
    }
    paths = {
        "recorded": pd.DataFrame({n: core[ts].sum(axis=1) for n, ts in PREMIA.items()})
    }
    ns = SimpleNamespace(b=s.b, ctx=s.ctx, ret=s.ret)
    raw = books.parts(ns)
    cand_json = json.loads((BEST / "results" / "candidate.json").read_text())
    K = float(cand_json["k"]["and half at -10%, out at -20%"])
    before, held = books.stock_legs(ns, raw, 0.10, "fixed", "all")
    full = raw["rest_full"]
    f = pd.Series(
        {
            d: books.shrink_to_share(before.loc[d], full.loc[d], s.ret, d)
            for d in held.index
        }
    )
    stocks = K * before.mul(f, axis=0)
    rest = K * full
    out["candidate"] = {n: float((stocks if n == "EQ" else rest)[ts].sum(axis=1).mean()) for n, ts in PREMIA.items()}  # fmt: skip
    out["K"], out["stock_share_factor_mean"] = K, float(f.mean())
    paths["candidate"] = pd.DataFrame(
        {n: (stocks if n == "EQ" else rest)[ts].sum(axis=1) for n, ts in PREMIA.items()}
    )
    s.paths = paths  # month-end notional of each premium before the score: used by diagnose.py only
    return out


def tiers_on(s, excess_pre: pd.Series) -> tuple[pd.Series, pd.Series]:
    """The book's drawdown tiers applied to a rebuilt book's own NAV; the multiplier acts from the next session."""
    state = s.ctx.tier_state(s.ctx.tiers, s.ctx.rules)
    cash = s.ctx.rf.reindex(excess_pre.index)
    nav, mult, out, ms = 1.0, 1.0, {}, {}
    for d, x in excess_pre.items():
        r = cash.loc[d] + mult * x
        nav *= 1 + r
        out[d], ms[d] = r, mult
        state.step(nav)
        mult = state.mult
    return pd.Series(out) - cash, pd.Series(ms)


def rebuild(
    s, sig: pd.DataFrame, n: dict, book: str, stress: bool
) -> tuple[pd.Series, dict]:
    """Structural rebuild: N_s / c_s times (premium + trend + volatility timing) per sleeve, STRESS, then the tiers."""
    parts = {}
    for name in PREMIA:
        k = n[book][name] / s.info["c"][name]
        parts[name] = k * sig[name]
        parts[f"TREND|{name}"] = k * sig[f"T|{name}"]
        parts[f"VOLT|{name}"] = k * sig[f"V|{name}"]
    if stress:
        parts["STRESS"] = n[book]["CREDIT"] / s.info["c"]["CREDIT"] * sig["STRESS"]
    parts = pd.DataFrame(parts)
    pre = parts.sum(axis=1)
    hat, mult = tiers_on(s, pre)
    parts["DD"] = hat - pre
    return hat, {"parts": parts, "mult": mult}


def main() -> None:
    OUT.mkdir(exist_ok=True)
    s = setup()
    sig, info, pos = build_signals(s)
    s.info = info
    cash = s.ctx.rf
    bench = s.saved
    spy = (bench["SPY"] - bench["cash"]).reindex(sig.index)
    mix = (bench["60/40"] - bench["cash"]).reindex(sig.index)
    res: dict = {
        "made_on": f"{datetime.now():%Y-%m-%d}",
        "window": [str(sig.index[0].date()), str(sig.index[-1].date())],
    }
    res["sessions"] = len(sig)
    res["info"] = {k: v for k, v in info.items() if k != "bundle_excess"}

    # 10%-volatility versions of the overlays for the correlation matrix and the PCA
    ten = sig[ORDER].copy()
    for o in OVERLAYS:
        ten[o] = sig[o] * UNIT / (sig[o].std() * np.sqrt(TD))
    res["signals"] = {c: stats(sig[c], spy, mix) for c in [*ORDER, *[f"T|{n}" for n in PREMIA], *[f"V|{n}" for n in PREMIA]]}  # fmt: skip
    res["overlay_own_vol"] = {o: float(sig[o].std() * np.sqrt(TD)) for o in OVERLAYS}
    for c in ORDER:
        x = res["signals"][c]
        record(f"signal {c}", "plan section 2 definition, common form of section 3", f"{res['window'][0]} to 2021-12-31, daily", {k: x[k] for k in ("sharpe", "excess", "max_dd")})  # fmt: skip

    # correlations: whole period, stress and calm
    from alpha_research.signals.regimes import regime_frame

    reg = regime_frame(
        ["high_vol", "equity_drawdown"], research_clock="2021-12-31"
    ).reindex(sig.index)
    res["corr"] = {"all": ten.corr()}
    for r in ("high_vol", "equity_drawdown"):
        on = reg[r] == 1
        res["corr"][f"{r}|on"] = ten[on].corr()
        res["corr"][f"{r}|off"] = ten[reg[r] == 0].corr()
        res.setdefault("regime_days", {})[r] = int(on.sum())
    res["corr_weekly"] = ten.resample("W-FRI").sum().corr()
    pca = eig_view(res["corr"]["all"])
    res["pca"] = pca
    res["pca_premia_only"] = {k: v for k, v in eig_view(res["corr"]["all"].loc[list(PREMIA), list(PREMIA)]).items() if k != "loadings"}  # fmt: skip
    record("PCA of the ten signals", "correlation matrix, daily", res["window"][0] + " to 2021-12-31", {"for_80": pca["for_80"], "for_90": pca["for_90"], "entropy_bets": pca["entropy_bets"]})  # fmt: skip

    # pairs above 0.5: the later one orthogonalised on the earlier one
    c = res["corr"]["all"]
    pairs = []
    for i, a in enumerate(ORDER):
        for bname in ORDER[i + 1 :]:
            if abs(c.loc[a, bname]) > 0.5:
                beta = float(ten[bname].cov(ten[a]) / ten[a].var())
                rest = ten[bname] - beta * ten[a]
                pairs.append({"first": a, "second": bname, "corr": float(c.loc[a, bname]), "beta": beta, "orthogonal": stats(rest, spy, mix)})  # fmt: skip
    res["pairs"] = pairs

    # the two books and their rebuilds
    n = notionals(s)
    res["notionals"] = n
    books = {
        "recorded": (bench["trend"] - bench["cash"]).reindex(sig.index),
        "candidate": (s.cand["candidate"] - s.cand["cash"]).reindex(sig.index),
    }
    daily = sig.copy()
    res["books"], res["rebuild"], res["regression"], res["pc_regression"] = (
        {},
        {},
        {},
        {},
    )
    scores = (ten - ten.mean()) / ten.std() @ pca["loadings"]
    for book, y in books.items():
        y = y.dropna()
        hat, parts = rebuild(s, sig.loc[y.index], n, book, stress=book == "candidate")
        daily[book], daily[f"{book}_rebuilt"] = y, hat
        diff = y - hat
        mo = lambda x: x.groupby(x.index.to_period("M")).sum()  # noqa: E731
        p = parts["parts"]
        grouped = pd.DataFrame(
            {
                **{k: p[k] for k in PREMIA},
                "TREND": p[[f"TREND|{k}" for k in PREMIA]].sum(axis=1),
                "VOLT": p[[f"VOLT|{k}" for k in PREMIA]].sum(axis=1),
                "STRESS": p["STRESS"] if "STRESS" in p else 0.0 * hat,
                "DD": p["DD"],
            }
        )
        mean_book = y.mean() * TD
        attr = {}
        for k in grouped:
            attr[k] = {
                "mean": float(grouped[k].mean() * TD),
                "share_of_mean": float(grouped[k].mean() * TD / mean_book),
                "share_of_variance": float(grouped[k].cov(y) / y.var()),
            }
        attr["residual"] = {
            "mean": float(diff.mean() * TD),
            "share_of_mean": float(diff.mean() * TD / mean_book),
            "share_of_variance": float(diff.cov(y) / y.var()),
        }
        rb = {
            "r2_daily": r2(y, hat),
            "r2_monthly": r2(mo(y), mo(hat)),
            "corr_daily": float(y.corr(hat)),
            "tracking_error": float(diff.std() * np.sqrt(TD)),
            "book_vol": float(y.std() * np.sqrt(TD)),
            "book_mean": float(mean_book),
            "rebuilt_mean": float(hat.mean() * TD),
            "residual_mean": float(diff.mean() * TD),
            "tier_days_rebuilt": float((parts["mult"] < 1).mean()),
            "attribution": attr,
            "residual_by_year": diff.groupby(diff.index.year).sum().to_dict(),
            "residual_corr": {k: float(diff.corr(sig[k].loc[y.index])) for k in ORDER},
        }
        rb["pass"] = {
            "r2": rb["r2_daily"] >= PASS_R2,
            "mean": abs(rb["residual_mean"]) <= PASS_MEAN * abs(mean_book),
        }
        res["rebuild"][book] = rb
        res["books"][book] = stats(y, spy.reindex(y.index), mix.reindex(y.index))
        daily[f"{book}_resid"] = diff
        for k in grouped:
            daily[f"{book}|{k}"] = grouped[k]
        x = ten.loc[y.index]
        res["regression"][book] = {
            "no_const": ols(y, x, False),
            "const": ols(y, x, True),
        }
        sc = scores.loc[y.index]
        res["pc_regression"][book] = {
            "r2_cumulative": [
                ols(y, sc.iloc[:, : j + 1], True)["r2"] for j in range(sc.shape[1])
            ],
            "coef": ols(y, sc, True)["coef"],
        }
        record(f"rebuild {book}", "structural constants of plan 4.5a", f"{y.index[0].date()} to 2021-12-31, daily", {"r2_daily": rb["r2_daily"], "residual_mean": rb["residual_mean"], "pass": rb["pass"]})  # fmt: skip
        record(f"regression {book}", "OLS on the ten signals, no constant and with one", "same window", {"r2": res["regression"][book]["no_const"]["r2"], "r2_const": res["regression"][book]["const"]["r2"]})  # fmt: skip

    daily["SPY"], daily["60/40"], daily["cash"] = spy, mix, cash.reindex(sig.index)
    s.b.locked(daily)
    daily.index.name = "date"
    s.b.module(s.b.G120, "variants").write_gz(daily.round(8), OUT / "daily.csv.gz")
    rows = []
    for k, v in pos.items():
        v = v.copy()
        v.index.name = "date"
        rows.append(
            v.stack()
            .rename("value")
            .reset_index()
            .rename(columns={"level_1": "ticker"})
            .assign(what=k)
        )
    p = pd.concat(rows)
    p["ticker"] = p["ticker"].where(p["ticker"] != 0, "m")
    s.b.module(s.b.G120, "variants").write_gz(
        p.set_index("date").round(6), OUT / "positions.csv.gz"
    )
    res["corr"] = {k: v.round(4).to_dict() for k, v in res["corr"].items()}
    res["corr_weekly"] = res["corr_weekly"].round(4).to_dict()
    res["pca"]["loadings"] = res["pca"]["loadings"].round(4).to_dict()
    (OUT / "decomposition.json").write_text(json.dumps(clean(res), indent=1) + "\n")
    print(json.dumps(clean({b: {k: res["rebuild"][b][k] for k in ("r2_daily", "r2_monthly", "tracking_error", "residual_mean", "book_mean", "pass")} for b in books}), indent=1))  # fmt: skip
    print("PCA", pca["for_80"], pca["for_90"], round(pca["entropy_bets"], 2), round(pca["participation"], 2), round(pca["meucci_equal_risk"], 2))  # fmt: skip


if __name__ == "__main__":
    main()
