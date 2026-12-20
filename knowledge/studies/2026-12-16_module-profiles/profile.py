# 2026-12-16: created by researcher session spare-4 (lead goal G143). Descriptive only; training years only; no trial.
"""Module profiles of the base book (IDEA-096) and the rules that size the modules today. Writes ``results/``.

    DATA_LAKE_ROOT=<main checkout>/data_lake PYTHONPATH=. python <this folder>/profile.py

Re-reads G141's ten streams and G142's R0 steps; computes only what they did not save: the DURATION family stream, TREND
as timing only (premia at the score minus premia at the average score), features, turnover, the books' holdings and
return and risk shares by module, and two gross comparisons for the rules (inverse volatility against equal money inside a
module; risk parity against equal money across modules). Every run is logged in ``sandbox_log.jsonl`` (DX136).
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
STUDIES = HERE.parent
G141 = STUDIES / "2026-12-16_eda_signal-decomposition"
G142 = STUDIES / "2026-12-16_eda_modular-book"
OUT, LOG = HERE / "results", HERE / "sandbox_log.jsonl"
TD = 252
UNIT = 0.10
MODULES = {
    "EQ": ["SPY", "IWM", "EFA", "EEM", "EWJ"],
    "DURATION": ["SHY", "IEF", "TLT", "TIP"],
    "CREDIT": ["LQD", "HYG", "EMB"],
    "COMMOD": ["USO", "CPER", "DBA", "GSG"],
    "GOLD": ["GLD", "SLV"],
}
EPISODES = {
    "2008": ("2008-01-01", "2008-12-31"),
    "2008-09 到 11 月": ("2008-09-01", "2008-11-30"),
    "2013 缩减恐慌": ("2013-05-22", "2013-06-24"),
    "2015-08": ("2015-08-01", "2015-08-31"),
    "2018 Q4": ("2018-10-01", "2018-12-31"),
    "2020-03": ("2020-03-01", "2020-03-31"),
}


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


sg = load(G141 / "signals.py", "g141_signals")


def record(run: str, kind: str, number) -> None:
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    line = {
        "time": now,
        "run": run,
        "kind": kind,
        "read": "2006-08-01 to 2021-12-31",
        "data_to": "2021-12-31",
    }
    line["number"] = sg.clean(number)
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(line, ensure_ascii=False) + "\n")


def monthly(x: pd.Series) -> pd.Series:
    return (1 + x).groupby([x.index.year, x.index.month]).prod() - 1


def features(x: pd.Series, spy: pd.Series, mix: pd.Series) -> dict:
    x = x.dropna()
    g = (1 + x).cumprod()
    dd = float((g / g.cummax() - 1).min())
    ann = float(g.iloc[-1] ** (TD / len(x)) - 1)
    m = monthly(x)
    out = {
        "excess": float(x.mean() * TD),
        "cagr": ann,
        "vol": float(x.std() * np.sqrt(TD)),
        "sharpe": float(x.mean() / x.std() * np.sqrt(TD)) if x.std() > 0 else None,
        "max_dd": dd,
        "calmar": ann / abs(dd) if dd < 0 else None,
        "skew_monthly": float(m.skew()),
        "worst_month": float(m.min()),
        "up_months": float((m > 0).mean()),
        "beta_spy": float(
            np.cov(x, spy.reindex(x.index))[0, 1] / spy.reindex(x.index).var()
        ),
        "beta_6040": float(
            np.cov(x, mix.reindex(x.index))[0, 1] / mix.reindex(x.index).var()
        ),
    }
    for name, (a, b) in EPISODES.items():
        out[name] = float((1 + x.loc[a:b]).prod() - 1)
    return out


def turnover(w: pd.DataFrame) -> float:
    """Mean one-way turnover a month of month-end weights."""
    return float(w.diff().abs().sum(axis=1).iloc[1:].mean() / 2)


def held(s, w: pd.DataFrame, index: pd.DatetimeIndex) -> pd.DataFrame:
    """Month-end targets as held from the next session (filled at that open; the fill day itself is approximated)."""
    return w.reindex(s.ctx.universe.index).ffill().shift(1).reindex(index).fillna(0.0)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    s = sg.setup()
    sg.notionals(s)
    f = pd.read_csv(
        G141 / "results" / "daily.csv.gz", index_col="date", parse_dates=True
    )
    dec = json.loads((G141 / "results" / "decomposition.json").read_text())
    r0 = json.loads((G142 / "results" / "r0.json").read_text())
    d0 = pd.read_csv(
        G142 / "results" / "r0_daily.csv.gz", index_col=0, parse_dates=True
    )
    bw = pd.read_csv(
        G141 / "results" / "book_weights.csv.gz", index_col=[0, 1], parse_dates=["date"]
    )
    c = dec["info"]["c"]
    idx = f.index
    cash = s.ctx.rf.reindex(idx)
    spy, mix = f["SPY"], f["60/40"]
    units = {k: sg.month_ends(s, s.unit[k]) for k in sg.PREMIA}
    first = idx[0] - pd.Timedelta(days=40)
    gate = s.gate
    res: dict = {"window": [str(idx[0].date()), str(idx[-1].date())], "c": c}

    # ---------------------------------------------------------------- streams at 10% volatility, scaled EX ANTE
    # Owner and lead, 2026-12-16 ~11:20: a multiplier fixed on the whole training period hid how each module's size
    # moves and used later volatility. Each module is now scaled at each month-end by 0.10 / its trailing 63-session
    # volatility (the books' own within-sleeve window), from data up to that close only. No borrowing spread
    # (G141's common form). The fixed-multiplier streams of G141 are kept for comparison only.
    univ = s.ctx.universe.index

    def exante(w: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
        w = w.loc[w.index >= first - pd.Timedelta(days=200)]
        path = (
            w.reindex(univ).ffill().shift(1) * s.ret.reindex(columns=w.columns)
        ).sum(axis=1, min_count=1)
        sig = path.rolling(63, min_periods=42).std() * np.sqrt(TD)
        m = (UNIT / sig).reindex(w.index)
        return w.mul(m, axis=0).dropna(how="all").loc[lambda x: x.index >= first], m

    def excess(w: pd.DataFrame) -> pd.Series:
        return (sg.engine(s, w, borrow=False) - s.ctx.rf).reindex(idx)

    scaled, mult = {}, {}
    for k in sg.PREMIA:
        scaled[k], mult[k] = exante(units[k])
    dur_w, mult["DURATION"] = exante(
        pd.concat([0.5 * scaled["TERM"], 0.5 * scaled["TIPS"]], axis=1).fillna(0.0)
    )
    scaled["DURATION"] = dur_w
    streams = {
        k: excess(scaled[k])
        for k in ("EQ", "CREDIT", "COMMOD", "GOLD", "DURATION", "TERM", "TIPS")
    }
    streams["VOLT"] = f["VOLT"]
    fixed = {
        k: f[k]
        for k in ("EQ", "CREDIT", "COMMOD", "GOLD", "TERM", "TIPS", "STRESS", "DD")
    }
    old = excess(
        pd.concat(
            [0.5 * c["TERM"] * units["TERM"], 0.5 * c["TIPS"] * units["TIPS"]], axis=1
        ).fillna(0.0)
    )
    fixed["DURATION"] = (
        UNIT / float(old.std() * np.sqrt(TD)) * old
    )  # the full-period multiplier, comparison only
    record("premia modules ex ante", "new runs: unit sleeve x 0.10 / trailing 63-session vol at each month-end", {k: float(streams[k].std() * np.sqrt(TD)) for k in streams if k != "VOLT"})  # fmt: skip
    timing, cut_hold, gbar_all, gated_all = [], [], {}, []
    for k, ts in sg.PREMIA.items():
        w = scaled[k]
        g = gate[ts].reindex(w.index).fillna(0.0)
        gbar = g.mean()
        gbar_all.update(gbar.to_dict())
        timing.append(excess(w * g) - excess(w * gbar))
        cut_hold.append(w * (g - gbar) / 6)
        gated_all.append(w * g / 6)
    streams["TREND"] = pd.concat(timing, axis=1).mean(axis=1)
    deep = next(r for r in s.b.ROWS if r.key == "deep")
    cw = scaled["CREDIT"]
    streams["STRESS"] = (
        (sg.passed(s, cw, (), deep) - sg.passed(s, cw, (), None))
        .reindex(idx)
        .fillna(0.0)
    )
    bundle = pd.concat(gated_all, axis=1).T.groupby(level=0).sum().T.fillna(0.0)
    streams["DD"] = (
        (sg.passed(s, bundle, s.ctx.tiers, None) - sg.passed(s, bundle, (), None))
        .reindex(idx)
        .fillna(0.0)
    )
    record("overlays ex ante", "TREND timing, STRESS and DD on the ex-ante premia (gbar = training mean score, descriptive)", {k: float(streams[k].mean() * TD) for k in ("TREND", "STRESS", "DD")})  # fmt: skip
    res["fixed_features"] = {}
    lim = {b: d0[f"{b}|A3"] - d0[f"{b}|A2"] for b in ("recorded", "candidate")}

    # ---------------------------------------------------------------- features
    feats = {k: features(v, spy, mix) for k, v in streams.items()}
    for b in ("recorded", "candidate"):
        feats[f"LIMITS|{b}"] = features(lim[b], spy, mix)
    res["features"] = feats
    from alpha_research.signals.regimes import regime_frame

    reg = regime_frame(
        ["high_vol", "equity_drawdown"], research_clock="2021-12-31", start="2005-01-01"
    ).reindex(idx)
    stress = (reg["high_vol"] == 1) | (reg["equity_drawdown"] == 1)
    order = ["EQ", "DURATION", "CREDIT", "COMMOD", "GOLD", "TREND", "STRESS", "DD"]
    frame = pd.DataFrame({k: streams[k] for k in order})
    res["corr"] = {
        "all": frame.corr().round(3).to_dict(),
        "stress": frame[stress].corr().round(3).to_dict(),
        "calm": frame[~stress].corr().round(3).to_dict(),
        "stress_days": int(stress.sum()),
    }
    # turnover inside each module (month-end unit weights) and of the trend score
    unit_mod = {
        "EQ": units["EQ"],
        "DURATION": dur_w,
        "CREDIT": units["CREDIT"],
        "COMMOD": units["COMMOD"],
        "GOLD": units["GOLD"],
    }
    res["turnover"] = {}
    for k, w in unit_mod.items():
        w = w.loc[w.index >= first]
        w = w.div(w.sum(axis=1), axis=0)
        t = turnover(w)
        res["turnover"][k] = {"monthly": t, "holding_months": 1 / t if t > 0 else None}
    members = [t for ts in MODULES.values() for t in ts]
    gm = gate.reindex(s.ctx.rebal)[members].loc[first : idx[-1]].dropna(how="all")
    t = float(gm.diff().abs().mean(axis=1).iloc[1:].mean())
    res["turnover"]["TREND"] = {"monthly_score_change": t}

    # ---------------------------------------------------------------- overlays: how often on, how much, cost and saving
    calm_years = [
        y
        for y in range(2007, 2022)
        if (reg["equity_drawdown"][reg.index.year == y] == 1).sum() == 0
    ]
    falls = [EPISODES[e] for e in ("2008-09 到 11 月", "2015-08", "2018 Q4", "2020-03")]

    def cost_save(x: pd.Series) -> dict:
        calm = x[x.index.year.isin(calm_years)]
        saved = sum(float((1 + x.loc[a:b]).prod() - 1) for a, b in falls)
        return {"calm_years_mean": float(calm.mean() * TD), "falls_sum": saved}

    alarm = s.ctx.alarms["deep"].reindex(idx).fillna(0)
    res["overlays"] = {
        "calm_years": calm_years,
        "TREND": {
            "score_mean": float(gm.mean().mean()),
            "zero_share": float((gm == 0).mean().mean()),
            "full_share": float((gm >= 1).mean().mean()),
            "cut_mean": float(1 - gm.mean().mean()),
            "gbar": gbar_all,
            **cost_save(streams["TREND"]),
        },
        "STRESS": {
            "on_share": float((alarm > 0).mean()),
            "on_days": int((alarm > 0).sum()),
            "credit_score_on_alarm_days": json.loads((G141 / "results" / "diagnosis.json").read_text())["credit_score_on_alarm_days"],  # fmt: skip
            **cost_save(streams["STRESS"]),
        },
        "DD": {
            "on_share": float((streams["DD"].abs() > 1e-10).mean()),
            **cost_save(streams["DD"]),
        },
    }
    for b in ("recorded", "candidate"):
        res["overlays"][f"LIMITS|{b}"] = cost_save(lim[b])
    # how often the limits bind on each book's targets after (candidate) or before (recorded) the score
    bind = {}
    for b in ("recorded", "candidate"):
        path = s.paths[b]
        dates = path.index[path.index.isin(s.ctx.rebal) & (path.index >= first)]
        pre = pd.concat([units[k].reindex(dates).fillna(0.0).mul(path.loc[dates, k], axis=0) for k in sg.PREMIA], axis=1)  # fmt: skip
        g = gate.reindex(dates)[pre.columns].fillna(0.0)
        x = pre if b == "recorded" else pre * g
        bind[b] = {
            "etf_cap_share": float((x.max(axis=1) > 0.25 + 1e-9).mean()),
            "gross_cap_share": float((x.sum(axis=1) > 1.5 + 1e-9).mean())
            if b == "candidate"
            else 0.0,
            "gross_before_score": float(pre.sum(axis=1).mean()),
            "gross_after_score": float((pre * g).sum(axis=1).mean()),
        }
    res["limits_bind"] = bind

    # ---------------------------------------------------------------- the two books by module: capital, return, risk
    ret = s.ret.reindex(idx).fillna(0.0)
    roles, by_module = {}, {}
    for b in ("recorded", "candidate"):
        w = bw.loc[b]
        w = w[w.index >= first]
        mod_w = pd.DataFrame(
            {
                k: w.reindex(columns=ts).fillna(0.0).sum(axis=1)
                for k, ts in MODULES.items()
            }
        )
        by_module[b] = mod_w
        h = held(s, w, idx)
        contrib = pd.DataFrame({k: (h.reindex(columns=ts).fillna(0.0) * ret.reindex(columns=ts).fillna(0.0)).sum(axis=1) for k, ts in MODULES.items()})  # fmt: skip
        tot = contrib.sum(axis=1)
        roles[b] = {
            k: {
                "capital_mean": float(mod_w[k].mean()),
                "capital_min": float(mod_w[k].min()),
                "capital_max": float(mod_w[k].max()),
                "return_gross": float(contrib[k].mean() * TD),
                "risk_share": float(contrib[k].cov(tot) / tot.var()),
            }
            for k in MODULES
        }
        roles[b]["_total"] = {
            "capital_mean": float(mod_w.sum(axis=1).mean()),
            "return_gross": float(tot.mean() * TD),
        }
        roles[b]["_attribution_r0"] = r0[b]["attribution"]
    res["roles"] = roles
    pd.concat(by_module, names=["book", "date"]).round(5).to_csv(OUT / "book_modules.csv.gz", compression={"method": "gzip", "mtime": 0})  # fmt: skip
    record("books by module", "re-read of G141 book weights; gross daily contributions from month-end targets", {b: {k: roles[b][k]["risk_share"] for k in MODULES} for b in roles})  # fmt: skip

    # ---------------------------------------------------------------- the rules, gross evidence (no costs, no score)
    ev: dict = {"inverse_vol_vs_equal_inside": {}}
    for k, ts in sg.PREMIA.items():
        u = units[k].loc[units[k].index >= first]
        eqw = pd.DataFrame(1.0 / len(ts), index=u.index, columns=ts)
        a = (held(s, u, idx) * ret[ts]).sum(axis=1)
        e = (held(s, eqw, idx) * ret[ts]).sum(axis=1)
        ev["inverse_vol_vs_equal_inside"][k] = {
            "iv": features(a - cash, spy, mix),
            "equal": features(e - cash, spy, mix),
        }
    path = s.paths["recorded"]
    dates = path.index[path.index.isin(s.ctx.rebal) & (path.index >= first)]
    rp = pd.concat(
        [
            units[k].reindex(dates).fillna(0.0).mul(path.loc[dates, k], axis=0)
            for k in sg.PREMIA
        ],
        axis=1,
    )
    gross = path.loc[dates].sum(axis=1)
    eq = pd.concat(
        [units[k].reindex(dates).fillna(0.0).mul(gross / 6, axis=0) for k in sg.PREMIA],
        axis=1,
    )
    rp_r = (held(s, rp, idx) * ret.reindex(columns=rp.columns).fillna(0.0)).sum(axis=1)
    eq_r = (held(s, eq, idx) * ret.reindex(columns=eq.columns).fillna(0.0)).sum(axis=1)
    lev_rp, lev_eq = held(s, rp, idx).sum(axis=1), held(s, eq, idx).sum(axis=1)
    ev["risk_parity_vs_equal_money"] = {
        "rp": features(rp_r - cash * lev_rp, spy, mix),
        "equal": features(eq_r - cash * lev_eq, spy, mix),
        "gross_mean": float(gross.mean()),
        "note": "both hold the same gross each month; neither has the score, limits or tiers; no costs",
    }
    ev["candidate_stock_factor_mean"] = dec["notionals"].get("stock_share_factor_mean")
    ev["candidate_K"] = dec["notionals"].get("K")
    res["rule_evidence"] = ev
    record("rule evidence", "gross comparisons: inverse vol vs equal inside each premium; risk parity vs equal money across", {"rp_sharpe": ev["risk_parity_vs_equal_money"]["rp"]["sharpe"], "eq_sharpe": ev["risk_parity_vs_equal_money"]["equal"]["sharpe"]})  # fmt: skip

    # ---------------------------------------------------------------- save streams and holdings for the page
    st = pd.DataFrame(streams)
    for b in ("recorded", "candidate"):
        st[f"LIMITS|{b}"] = lim[b]
        st[b] = d0[b]
    st["SPY"], st["60/40"] = spy, mix
    s.b.locked(st)
    st.round(8).to_csv(
        OUT / "streams.csv.gz", compression={"method": "gzip", "mtime": 0}
    )
    hold = {k: scaled[k] for k in ("EQ", "CREDIT", "COMMOD", "GOLD", "DURATION")}
    hold["TREND"] = pd.concat(cut_hold, axis=1).T.groupby(level=0).sum().T
    pd.concat(hold, names=["module", "date"]).round(5).to_csv(OUT / "module_holdings.csv.gz", compression={"method": "gzip", "mtime": 0})  # fmt: skip
    res["multiplier"] = {k: {"min": float(v.min()), "median": float(v.median()), "max": float(v.max())} for k, v in mult.items() if k in ("EQ", "CREDIT", "COMMOD", "GOLD", "DURATION")}  # fmt: skip
    res["fixed_features"] = {k: features(v, spy, mix) for k, v in fixed.items()}
    (OUT / "profile.json").write_text(
        json.dumps(sg.clean(res), indent=1, ensure_ascii=False)
    )
    for k in order + ["LIMITS|recorded", "LIMITS|candidate"]:
        x = feats[k]
        print(f"{k:18s} SR {x['sharpe'] or 0:5.2f} ex {x['excess']:+.3f} vol {x['vol']:.3f} dd {x['max_dd']:+.3f} 2008 {x['2008']:+.3f}")  # fmt: skip
    print(json.dumps(sg.clean({"overlays": res["overlays"], "bind": bind, "turnover": res["turnover"]}), ensure_ascii=False)[:2500])  # fmt: skip
    print(json.dumps(sg.clean({b: {k: (round(v['capital_mean'], 3), round(v['risk_share'], 3)) for k, v in roles[b].items() if not k.startswith('_')} for b in roles})))  # fmt: skip
    rpv = ev["risk_parity_vs_equal_money"]
    print("RP", {k: round(rpv["rp"][k], 3) for k in ("sharpe", "excess", "vol", "max_dd")}, "EQ", {k: round(rpv["equal"][k], 3) for k in ("sharpe", "excess", "vol", "max_dd")})  # fmt: skip
    for k, v in ev["inverse_vol_vs_equal_inside"].items():
        print("IV", k, round(v["iv"]["sharpe"], 2), round(v["equal"]["sharpe"], 2), round(v["iv"]["max_dd"], 3), round(v["equal"]["max_dd"], 3))  # fmt: skip


if __name__ == "__main__":
    main()
