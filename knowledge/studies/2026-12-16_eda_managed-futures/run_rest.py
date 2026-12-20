"""IDEA-102 EDA, the rest (G161): the DX148 hedge rule (§5), the reported rows (b)-(e), §2b data quality, §2c commodity
side by side, panels, leverage list, the parameter neighbourhood (sandbox, uncounted) and the page series.

Run after run_looks.py and `eda run`: PYTHONPATH=. python knowledge/studies/2026-12-16_eda_managed-futures/run_rest.py
Writes results/rest.json and results/daily.csv.gz. Nothing after 2021-12-31.
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cta  # noqa: E402

spec = importlib.util.spec_from_file_location("idea102_checks", HERE / "checks.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
spec = importlib.util.spec_from_file_location(
    "idea102_power", HERE / "hedge_rule_power.py"
)
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)

OUT = HERE / "results"
LOG = HERE / "sandbox_log.jsonl"
PST = {"US2": "ZT", "US5": "ZF", "US10": "ZN", "US20": "ZB", "SP500": "ES", "NASDAQ": "NQ", "GOLD": "GC",
       "SILVER": "SI", "COPPER": "HG", "CRUDE_W": "CL", "GAS_US": "NG", "EUR": "6E", "JPY": "6J", "CORN": "ZC",
       "SOYBEAN": "ZS", "WHEAT": "ZW"}  # fmt: skip
OIL = ("2014-06-01", "2016-02-29")


def log(event: str, **kw) -> None:
    rec = {
        "time": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "goal": "G161",
        "event": event,
        **kw,
    }
    with LOG.open("a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


def r(x, n=4):
    return None if x is None or not np.isfinite(x) else round(float(x), n)


def hedge_rule(cta_m: pd.Series, r1_m: pd.Series) -> dict:
    """§5: mean CTA month in R1's down months, one-sided circular block bootstrap of the month pairs (block 5,
    2,000 draws, seed 20261216); plus (e) the up-month mean and the down-minus-up difference.
    """
    j = pd.concat([cta_m.rename("c"), r1_m.rename("r")], axis=1).dropna()
    c, r1 = j["c"].to_numpy(), j["r"].to_numpy()
    rng = np.random.default_rng(P.SEED)
    idx = P.blocks(len(j), rng)
    down = r1[idx] < 0
    m_dn = (c[idx] * down).sum(1) / down.sum(1)
    m_up = (c[idx] * ~down).sum(1) / (~down).sum(1)
    diff = m_dn - m_up
    return {
        "months": len(j),
        "from": str(j.index[0].date()),
        "to": str(j.index[-1].date()),
        "r1_down_months": int((r1 < 0).sum()),
        "mean_down_pct": r(100 * c[r1 < 0].mean(), 3),
        "p_one_sided": r(float((m_dn <= 0).mean()), 4),
        "pass": bool((m_dn <= 0).mean() <= 0.10),
        "mean_up_pct": r(100 * c[r1 >= 0].mean(), 3),
        "down_minus_up_pct": r(100 * (c[r1 < 0].mean() - c[r1 >= 0].mean()), 3),
        "down_minus_up_90ci_pct": [
            r(100 * np.quantile(diff, 0.05), 3),
            r(100 * np.quantile(diff, 0.95), 3),
        ],
        "block": P.BLOCK,
        "draws": P.DRAWS,
        "seed": P.SEED,
    }


def stats_m(m: pd.Series) -> dict:
    g = (1 + m).cumprod()
    return {
        "mean_pct": r(100 * m.mean(), 3),
        "sharpe": r(m.mean() / m.std() * np.sqrt(12), 3),
        "maxdd_pct": r(100 * float((g / g.cummax() - 1).min()), 2),
        "months": int(m.count()),
    }


def pst_quality(ctx) -> dict:
    import duckdb

    from alpha_research.quant_data.qconfig import QuantDataSettings

    root = (
        Path(QuantDataSettings.from_env().data_lake_root)
        / "clean/pysystemtrade/futures_chain/pst/native"
    )
    out = {}
    for code, cme in PST.items():
        q = (
            f"select session_date, price, price_contract from read_parquet('{root}/table=multiple/**/*.parquet', "
            f"hive_partitioning=1) where instrument='{code}' order by ts"
        )
        try:
            mul = duckdb.sql(q).df()
            adj = duckdb.sql(
                q.replace("table=multiple", "table=adjusted").replace(
                    ", price_contract", ""
                )
            ).df()
        except Exception as e:  # noqa: BLE001
            out[code] = {"cme": cme, "error": str(e)[:120]}
            continue
        mul = mul.groupby("session_date").last()
        adj = adj.groupby("session_date").last()["price"]
        ret = (adj.diff() / mul["price"].shift(1)).loc["2010-06-01" : cta.END]
        rolls_p = set(
            mul.index[mul["price_contract"] != mul["price_contract"].shift(1)][1:]
        )
        cr = ctx.d.ret[cme].dropna()
        j = pd.concat([ret.rename("p"), cr.rename("c")], axis=1).dropna()
        zc, zp = j["c"] / j["c"].std(), j["p"] / j["p"].std()
        rolls_c = set(ctx.d.rolls[cme])
        span = (j.index[0], j.index[-1])
        rp = {x for x in rolls_p if span[0] <= x <= span[1]}
        rc = {x for x in rolls_c if span[0] <= x <= span[1]}
        out[code] = {
            "cme": cme,
            "days": len(j),
            "corr_lag_-1_0_+1": [
                r(j["p"].corr(j["c"].shift(1)), 3),
                r(j["p"].corr(j["c"]), 3),
                r(j["p"].corr(j["c"].shift(-1)), 3),
            ],
            "mean_abs_diff_bp": r(1e4 * float((j["p"] - j["c"]).abs().mean()), 2),
            "rolls_pst": len(rp),
            "rolls_cme": len(rc),
            "roll_dates_matched": len(rp & rc),
            "bad_prints_pst_only": int(((zp.abs() > 10) & (zc.abs() <= 10)).sum()),
            "bad_prints_cme_only": int(((zc.abs() > 10) & (zp.abs() <= 10)).sum()),
        }
    return out


def commodity_side(ctx) -> dict:
    """§2c: the CTA commodity sub-book beside the base book's COMMOD module, never merged (DX146)."""
    com = C.month(ctx.scaled["commodity"])
    raw = ctx.streams["COMMOD"].dropna()
    k = C.scale_ex_ante(raw)
    sc = C.month((k * raw).dropna())
    rec = C.month(raw)
    first = com.index[0]
    rows = {}
    for name, m in (
        ("cta_commodity_10pct", com),
        ("commod_module_10pct", sc),
        ("commod_module_recorded", rec),
    ):
        m = m.loc[first:]
        dn = m.reindex(ctx.r1.index)[ctx.r1 < 0].dropna()
        oil = m.loc[OIL[0] : OIL[1]]
        g = (1 + oil).cumprod()
        rows[name] = {
            **stats_m(m),
            "mean_in_r1_down_pct": r(100 * dn.mean(), 3),
            "r1_down_months": len(dn),
            "oil_2014_06_2016_02_return_pct": r(100 * (g.iloc[-1] - 1), 2),
            "oil_maxdd_pct": r(
                100 * float((g / g.cummax().clip(lower=1) - 1).min()), 2
            ),
        }
    j = pd.concat([com, sc], axis=1).dropna()
    sl = pd.read_csv(
        C.STUDIES
        / "2026-12-12_base_book_components/results/sleeve_contributions.csv.gz",
        index_col=0,
        parse_dates=True,
    )["none|commodity"].loc[: cta.END]
    slm = C.month(sl)
    x = pd.concat([slm, rec], axis=1).dropna()
    return {
        "rows": rows,
        "corr_cta_vs_commod": r(j.iloc[:, 0].corr(j.iloc[:, 1]), 3),
        "months": len(j),
        "crosscheck_g120_sleeve": {
            "corr": r(x.iloc[:, 0].corr(x.iloc[:, 1]), 3),
            "same_sign_share": r(
                float((np.sign(x.iloc[:, 0]) == np.sign(x.iloc[:, 1])).mean()), 3
            ),
            "months": len(x),
        },
    }


def leverage(ctx) -> dict:
    w = (
        ctx.books["book"]
        .weights.loc[ctx.first :]
        .mul(ctx.k["book"].loc[ctx.first :], axis=0)
        .abs()
    )
    t = (
        pd.DataFrame({"median": w.median(), "max": w.max()})
        .round(2)
        .sort_values("max", ascending=False)
    )
    gross = w.sum(axis=1)
    return {
        "per_root": t.to_dict("index"),
        "above_10x": t.index[t["max"] > 10].tolist(),
        "gross_median": r(gross.median(), 2),
        "gross_max": r(gross.max(), 2),
    }


def panels(ctx) -> dict:
    from knowledge.shared.eda.data import load_etf_panel

    b = ctx.mon["book"]
    etf = load_etf_panel(["SPY", "IEF"], start="2011-01-01", clock=cta.END)["ret"]
    em = pd.DataFrame({c: C.month(etf[c].dropna()) for c in etf})
    st = ctx.streams
    j = pd.concat(
        [
            b.rename("cta"),
            ctx.r1.rename("R1"),
            em["SPY"],
            em["IEF"],
            C.month(st["TREND"]).rename("TREND"),
        ],
        axis=1,
    ).dropna()
    import statsmodels.api as sm

    X = sm.add_constant(j[["SPY", "IEF"]])
    fit = sm.OLS(j["cta"], X).fit(cov_type="HAC", cov_kwds={"maxlags": 3})
    worst = j["SPY"] <= j["SPY"].quantile(0.10)
    unscaled = ctx.books["book"].net.loc[ctx.first :]
    F = ctx.F.where(cta.live(ctx.d)).loc[ctx.first :]
    by_class = ctx.books["book"].contrib.mul(ctx.k["book"], axis=0).loc[ctx.first :]
    cls = pd.Series(cta.CLASS_OF)[by_class.columns]
    cy = by_class.T.groupby(cls).sum().T
    return {
        "P1": {
            "roots": {
                c: [
                    str(ctx.d.ret[c].first_valid_index().date()),
                    str(ctx.d.ret[c].last_valid_index().date()),
                ]
                for c in ctx.d.ret
            },
            "book_start": str(ctx.start.date()),
            "first_scaled_day": str(ctx.first.date()),
            "share_no_rank2": {
                c: r(float(ctx.carry[c].loc[ctx.first :].isna().mean()), 3)
                for c in ctx.carry
            },
            "share_at_cap": r(
                float((F.abs() >= 19.999).sum().sum() / F.notna().sum().sum()), 4
            ),
            "unscaled_book_vol_pct": r(100 * unscaled.std() * np.sqrt(252), 2),
            "scaled_book_vol_pct": r(100 * ctx.scaled["book"].std() * np.sqrt(252), 2),
        },
        "P2": {
            "beta_spy": r(fit.params["SPY"], 3),
            "t_spy": r(fit.tvalues["SPY"], 2),
            "beta_ief": r(fit.params["IEF"], 3),
            "t_ief": r(fit.tvalues["IEF"], 2),
            "months": len(j),
        },
        "P3": {
            "mean_in_spy_worst_10pct_months_pct": r(
                100 * j.loc[worst, "cta"].mean(), 3
            ),
            "months": int(worst.sum()),
            "spy_mean_those_months_pct": r(100 * j.loc[worst, "SPY"].mean(), 2),
        },
        "P4": {
            "return_by_year_pct": {
                str(y): r(100 * float((1 + x).prod() - 1), 2)
                for y, x in ctx.scaled["book"].groupby(ctx.scaled["book"].index.year)
            },
            "class_sum_by_year_pct": {
                str(y): {c: r(100 * float(v), 2) for c, v in x.sum().items()}
                for y, x in cy.groupby(cy.index.year)
            },
            "variants": {
                n: stats_m(ctx.mon[n]) for n in ("book", "trend", "carry", "commodity")
            },
        },
        "P8": {
            "corr": {
                c: r(j["cta"].corr(j[c]), 3) for c in ("R1", "SPY", "IEF", "TREND")
            },
            "idea067": "no saved series of IDEA-067's carry ranking for 2011-2021 was found; not compared",
        },
    }


def neighbours(ctx, base_rule: dict) -> dict:
    """RESEARCHER.md parameter neighbourhood: each EWMAC speed alone, one faster and one slower pair. Sandbox,
    logged, uncounted: the pooled slope t of the trend forecast (no ledger row) and the hedge rule of the book.
    """
    from knowledge.shared.eda.predictive import Look, statistic

    sys.path.insert(0, str(HERE))
    import run_looks as RL

    d, sig = ctx.d, ctx.sig
    sets = {f"({f},{s}) alone": ((f, s, k),) for f, s, k in cta.SPEEDS}
    sets.update({k: (v,) for k, v in cta.NEIGHBOUR_SPEEDS.items()})
    scores, ret, start = RL.inputs(d)
    ok = cta.live(d) & sig.notna()
    look = Look(
        card="IDEA-102",
        look_id="sandbox",
        family="ts_momentum",
        evidence_tier="documented",
        horizon=21,
        question="sandbox neighbour",
        scope="time_series",
        pooling="pooled_within",
    )
    out = {}
    for name, sp in sets.items():
        tr = cta.trend_forecast(d, sig, sp)
        st = statistic(look, tr.where(ok).loc[scores["P7-1"].index], ret)
        bk = cta.run_book(d, cta.combined(tr, ctx.carry), sig, start=ctx.start)
        s = (
            C.scale_ex_ante(bk.net.loc[ctx.start :]) * bk.net.loc[ctx.start :]
        ).dropna()
        m = C.month(s)
        hr = hedge_rule(m, ctx.r1)
        out[name] = {
            "trend_t": r(st["t"], 2),
            "trend_ic": r(st["ic_mean"], 3),
            "book_sharpe": stats_m(m)["sharpe"],
            "hedge_mean_down_pct": hr["mean_down_pct"],
            "hedge_p": hr["p_one_sided"],
        }
        log(
            "sandbox_neighbour",
            trial=False,
            counted_look=False,
            variant=name,
            **out[name],
        )
    out["plan (16/64, 32/128, 64/256)"] = {
        "hedge_mean_down_pct": base_rule["mean_down_pct"],
        "hedge_p": base_rule["p_one_sided"],
        "book_sharpe": stats_m(ctx.mon["book"])["sharpe"],
    }
    return out


def main() -> None:
    ctx = C.build_context()
    rule = hedge_rule(ctx.mon["book"], ctx.r1)
    log("hedge_rule", trial=False, counted_look=False, **rule)
    dur = C.month(ctx.streams["DURATION"].dropna())
    b = ctx.mon["book"]
    dd = b.reindex(dur.index)[dur < 0].dropna()
    res = {
        "hedge_rule": rule,
        "power_from_plan": json.loads((HERE / "hedge_rule_power.json").read_text()),
        "b_duration_down": {
            "months": len(dd),
            "mean_pct": r(100 * dd.mean(), 3),
            "mean_other_pct": r(
                100 * b.reindex(dur.index)[dur >= 0].dropna().mean(), 3
            ),
        },
        "looks": json.loads((HERE / "p7_looks.json").read_text()),
        "data_quality_pst": pst_quality(ctx),
        "commodity_side_by_side": commodity_side(ctx),
        "leverage": leverage(ctx),
        "panels": panels(ctx),
    }
    # the trend look failed (t < 0), so the neighbourhood is required (RESEARCHER.md) whatever the hedge rule says
    res["neighbours"] = neighbours(ctx, rule)
    OUT.mkdir(exist_ok=True)
    (OUT / "rest.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    daily = pd.DataFrame({n: s for n, s in ctx.scaled.items()})
    com = ctx.streams["COMMOD"].dropna()
    daily["COMMOD_10pct"] = (C.scale_ex_ante(com) * com).loc[ctx.first :]
    daily["R1"] = pd.read_csv(
        C.STUDIES / "2026-12-16_ladder-r1-r2-r4/results/ladder_daily.csv.gz",
        index_col=0,
        parse_dates=True,
    )["R1"]
    daily = daily.loc[ctx.first : cta.END]
    daily.round(8).to_csv(
        OUT / "daily.csv.gz", compression={"method": "gzip", "mtime": 0}
    )
    pos = ctx.books["book"].weights.mul(ctx.k["book"], axis=0).loc[ctx.first :]
    wk = pos.resample("W-FRI").last()
    (100 * wk).round(3).to_csv(
        OUT / "positions_weekly.csv.gz", compression={"method": "gzip", "mtime": 0}
    )
    log(
        "rest_and_page_series",
        trial=False,
        counted_look=False,
        note="hedge rule, reported rows, 2b, 2c, panels",
    )
    print(json.dumps({k: res[k] for k in ("hedge_rule", "b_duration_down")}, indent=1))


if __name__ == "__main__":
    main()
