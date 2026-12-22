"""G268, the descriptive part of the IDEA-063 exploration (lead's plan of 2026-12-22, amendment in eda_plan.md).

No fund's return AFTER a signal or a cheap month is computed anywhere here. Every number is same-day, same-month,
a distribution, or about yields and published inflation. Data end 2025-09-30.

Yields and inflation are placed on the day they describe (observation day), recovered from the point-in-time layer by
taking its publication lag off again, so that a yield change and a fund return of the same day sit together. This is a
description, not a signal: nothing here is what an investor knew on the day.

    python knowledge/studies/2026-12-01_eda_idea063_tips_liquidity/survey.py    # writes survey_results.json
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_research.quant_data.pit import PUBLICATION_LAG_DAYS
from knowledge.shared.eda.data import load_etf_panel, load_fred
from knowledge.shared.eda.panels import exceedance_corr, tail_beta
from knowledge.shared.eda.stats import ols_hac

HERE = Path(__file__).resolve().parent
CLOCK = "2025-09-30"
FUNDS = ["TIP", "IEF", "SPY", "TLT", "GLD", "HYG", "EEM", "USO"]
SERIES = ["T10YIE", "DFII10", "DGS10", "EXPINF10YR", "CPIAUCSL", "CPILFESL"]
PERIODS = {
    "2005-2013": ("2005-01", "2013-12"),
    "2014-2021": ("2014-01", "2021-12"),
    "2022-2025": ("2022-01", "2025-09"),
}
STRESS_OUT = [("2008-09-01", "2008-12-31"), ("2020-03-01", "2020-03-31")]
SQUEEZES = {
    "2008-2009": ("2008-09-01", "2009-06-30"),
    "2020": ("2020-02-03", "2020-06-30"),
}
# NBER peak and trough months with their announcement dates (knowledge/shared/eda/nber_cycles.yaml)
CYCLES = [
    ("2007-12 衰退开始", "2007-12", "2008-12-01"),
    ("2009-06 衰退结束", "2009-06", "2010-09-20"),
    ("2020-02 衰退开始", "2020-02", "2020-06-08"),
    ("2020-04 衰退结束", "2020-04", "2021-07-19"),
]


def obs_dated(frame: pd.DataFrame) -> dict:
    """Each series back on the day (or reference month) it describes."""
    out = {}
    for name in frame.columns:
        s = frame[name].dropna()
        s.index = s.index - pd.Timedelta(days=PUBLICATION_LAG_DAYS[name])
        out[name] = s
    return out


def calendar_days(kind: str) -> pd.DatetimeIndex:
    from alpha_research.quant_data.paths import DataLakeConfig
    from alpha_research.quant_data.qconfig import QuantDataSettings

    root = Path(DataLakeConfig(root=QuantDataSettings.from_env().data_lake_root).root)
    files = sorted(
        (root / "clean/official/events/us_macro/native" / f"event={kind}").rglob(
            "*.parquet"
        )
    )
    d = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    if kind == "FOMC":
        d = d[d["scheduled"].astype(bool)]
    days = pd.to_datetime(d["date"]).dt.tz_localize(None).dt.normalize()
    return pd.DatetimeIndex(days[days <= pd.Timestamp(CLOCK)]).unique().sort_values()


def const(x: pd.DataFrame) -> np.ndarray:
    """``ols_hac`` adds no intercept of its own."""
    return np.column_stack([np.ones(len(x)), x.to_numpy()])


def monthly_reg(y: pd.Series, x: pd.DataFrame) -> dict:
    d = pd.concat([y.rename("y"), x], axis=1).dropna()
    fit = ols_hac(d["y"].to_numpy(), const(d[list(x.columns)]), lags=3)
    b = np.asarray(fit["beta"])
    t = b / np.asarray(fit["se"])
    return {
        "n": int(len(d)),
        "b_real": float(b[1]),
        "t_real": float(t[1]),
        "b_be": float(b[2]),
        "t_be": float(t[2]),
        "r2": float(fit["r2"]),
    }


def stats(r: pd.Series) -> dict:
    return {
        "n": int(r.count()),
        "sd": float(r.std()),
        "skew": float(r.skew()),
        "kurt": float(r.kurt()),
        "worst": [[str(d.date()), float(v)] for d, v in r.nsmallest(5).items()],
    }


def rec(frame: pd.DataFrame, fmt: str = "%Y-%m-%d") -> dict:
    """A frame as {'dates': [...], column: [...]}, NaN as None."""
    out = {"dates": [d.strftime(fmt) for d in frame.index]}
    for c in frame.columns:
        out[c] = [None if pd.isna(v) else round(float(v), 6) for v in frame[c]]
    return out


def main() -> None:
    res: dict = {"clock": CLOCK}
    panel = load_etf_panel(FUNDS, start="2003-12-01", clock=CLOCK)
    ret, close = panel["ret"], panel["close"]
    days = ret["TIP"].dropna().index
    ret, close = ret.reindex(days), close.reindex(days)
    s = obs_dated(load_fred(SERIES, start="2001-01-01", clock=CLOCK))

    daily_y = pd.DataFrame(
        {"nom": s["DGS10"], "real": s["DFII10"], "be": s["T10YIE"]}
    ).dropna()
    res["identity_max_abs_gap"] = float(
        (daily_y["nom"] - daily_y["real"] - daily_y["be"]).abs().max()
    )
    y_on_days = daily_y.reindex(daily_y.index.union(days)).ffill().reindex(days)

    # month-end frame: yields, fund total and price returns
    last = days.to_series().groupby(days.to_period("M")).max()
    ym = y_on_days.reindex(last.values)
    ym.index = last.index
    dy = ym.diff()
    total = (1 + ret.fillna(0)).groupby(days.to_period("M")).prod() - 1
    total = total.where(ret.groupby(days.to_period("M")).count() > 10)
    px = close.reindex(last.values)
    px.index = last.index
    price = px.pct_change()
    pair = (total["TIP"] - total["IEF"]).rename("PAIR")

    # 1 the three yields, the cheap month-ends of the recorded definition
    spec = importlib.util.spec_from_file_location("old_checks", HERE / "checks.py")
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    ctx = old.build_context()
    cheap = [d.strftime("%Y-%m") for d in ctx.cheap_m.index[ctx.cheap_m.fillna(False)]]
    res["yields_month"] = rec(
        ym.loc["2004-01":].set_axis(ym.loc["2004-01":].index.to_timestamp("M"))
    )
    res["cheap_months"] = cheap

    # 2 calendar years
    full = monthly_reg(total["TIP"].loc["2004-01":], dy.loc["2004-01":, ["real", "be"]])
    cpi = s["CPIAUCSL"]
    cpi.index = cpi.index.to_period("M")
    core = s["CPILFESL"]
    core.index = core.index.to_period("M")
    years = []
    for year in range(2004, 2026):
        months = total.loc[f"{year}-01":f"{year}-12"]
        if months.empty:
            continue
        end = ym.loc[f"{year}-01":f"{year}-12"].index[-1]
        start = pd.Period(f"{year - 1}-12", "M")
        d_real = (
            float(ym.loc[end, "real"] - ym.loc[start, "real"])
            if start in ym.index
            else np.nan
        )
        d_be = (
            float(ym.loc[end, "be"] - ym.loc[start, "be"])
            if start in ym.index
            else np.nan
        )
        tip = float((1 + months["TIP"]).prod() - 1)
        cpi_end = cpi.loc[:f"{year}-12"].index[-1]
        years.append(
            {
                "year": year,
                "tip": tip,
                "ief": float((1 + months["IEF"]).prod() - 1),
                "cpi": float(
                    cpi.loc[cpi_end] / cpi.loc[pd.Period(f"{year - 1}-12", "M")] - 1
                ),
                "cpi_to": str(cpi_end),
                "d_real": d_real,
                "d_be": d_be,
                "from_real": full["b_real"] * d_real,
                "rest": tip - full["b_real"] * d_real,
            }
        )
    res["years"] = years
    whole = pd.DataFrame([y for y in years if y["year"] < 2025]).set_index("year")
    gap = whole["tip"] - whole["ief"]
    res["year_corr"] = {
        "n": int(len(whole)),
        "cpi": float(whole["tip"].corr(whole["cpi"])),
        "d_real": float(whole["tip"].corr(whole["d_real"])),
        # added by the lead on 2026-12-22: one year moves "cpi", and what follows inflation is the gap to IEF
        "cpi_without_2022": float(
            whole["tip"].drop(2022).corr(whole["cpi"].drop(2022))
        ),
        "gap_cpi": float(gap.corr(whole["cpi"])),
        "gap_cpi_without_2008": float(gap.drop(2008).corr(whole["cpi"].drop(2008))),
        "years_below_cpi": int((whole["tip"] < whole["cpi"]).sum()),
    }
    res["slope_full"] = full

    # 3 payout against the CPI change
    payout = (total["TIP"] - price["TIP"]).loc["2004-01":]
    payout_ief = (total["IEF"] - price["IEF"]).loc["2004-01":]
    infl = cpi.pct_change()
    lags = []
    for k in range(5):
        d = pd.concat([payout, infl.shift(k)], axis=1).dropna()
        d_i = pd.concat([payout_ief, infl.shift(k)], axis=1).dropna()
        lags.append(
            {
                "lag": k,
                "corr": float(d.corr().iloc[0, 1]),
                "corr_ief": float(d_i.corr().iloc[0, 1]),
                "n": int(len(d)),
            }
        )
    res["payout_lags"] = lags
    res["payout_zero_months"] = [str(m) for m in payout.index[payout < 0.0002]]
    pm = pd.DataFrame(
        {
            "tip_payout_12m": payout.rolling(12).sum(),
            "ief_payout_12m": payout_ief.rolling(12).sum(),
            "cpi_12m_lag3": (cpi.pct_change(12)).shift(3).reindex(payout.index),
        }
    ).loc["2004-12":]
    zero = pd.PeriodIndex(res["payout_zero_months"], freq="M")
    res["payout_zero_by_month"] = [int((zero.month == k).sum()) for k in range(1, 13)]
    res["payout_month"] = rec(pm.set_axis(pm.index.to_timestamp("M")))

    # 4 distributions
    daily = pd.DataFrame(
        {"TIP": ret["TIP"], "IEF": ret["IEF"], "TIP-IEF": ret["TIP"] - ret["IEF"]}
    ).loc["2004-01-01":]
    month = pd.DataFrame(
        {"TIP": total["TIP"], "IEF": total["IEF"], "TIP-IEF": pair}
    ).loc["2004-01":]
    month.index = month.index.to_timestamp("M")
    keep_d, keep_m = pd.Series(True, index=daily.index), pd.Series(
        True, index=month.index
    )
    for a, b in STRESS_OUT:
        keep_d.loc[a:b] = False
        keep_m.loc[a:b] = False
    res["dist"] = {
        f"{freq}|{name}|{label}": stats(frame.loc[mask, name])
        for freq, frame, keep in (("daily", daily, keep_d), ("monthly", month, keep_m))
        for name in frame.columns
        for label, mask in (("all", keep | ~keep), ("ex_stress", keep))
    }
    res["month_returns"] = rec(month)

    # 5 against shares
    tails = {}
    for name in ("TIP", "IEF"):
        x, y = ret["SPY"].loc["2004-01-01":], ret[name].loc["2004-01-01":]
        tb = tail_beta(y, x, k=2.0)
        ex = exceedance_corr(x, y)
        tails[name] = {
            "beta": {
                k: {
                    "beta": float(v["beta"]),
                    "t": float(v.get("t", np.nan)),
                    "n": int(v.get("n", 0)),
                }
                for k, v in tb.items()
            },
            "corr": float(x.corr(y)),
            "exceed": [
                {"q": float(q), **{k: float(v) for k, v in row.items()}}
                for q, row in ex.iterrows()
            ],
        }
        down = y[x < -2 * x.std()]
        tails[name]["down_days"] = {
            "n": int(len(down)),
            "mean": float(down.mean()),
            "share_up": float((down > 0).mean()),
        }
    res["tails"] = tails
    res["year_2022"] = {
        f: float((1 + total[f].loc["2022"]).prod() - 1)
        for f in ("SPY", "HYG", "IEF", "TIP", "GLD")
    }
    res["crash_months"] = {
        m: {f: float(total[f].loc[m]) for f in ("SPY", "TIP", "IEF")}
        for m in ("2008-10", "2020-03", "2022-09")
    }

    # 6 the two squeezes day by day, with SPY's 21-session realised volatility
    rv = ret["SPY"].rolling(21).std() * np.sqrt(252)
    res["squeezes"] = {}
    for name, (a, b) in SQUEEZES.items():
        w = y_on_days.loc[a:b]
        out = (w - w.iloc[0]).assign(spy_vol=rv.loc[a:b])
        res["squeezes"][name] = rec(out)
        res["squeezes"][name]["start_levels"] = {
            k: float(v) for k, v in w.iloc[0].items()
        }

    # 7 the six cheap stretches, the recorded table of 2026-12-01
    t = ctx.ep_table
    res["episodes"] = [
        {
            "first": str(r["first"]),
            "last": str(r["last"]),
            "cheap_months": int(r["cheap_months"]),
            "d_be": float(r["d21_be"]),
            "d_nom": float(r["d21_nom"]),
            "d_real": float(r["d21_real"]),
            "window_end": str(r["worst_window_end"]),
            "label": r["label"],
        }
        for _, r in t.iterrows()
    ]

    # 8 around the two recessions
    cyc = []
    for title, month_s, announced in CYCLES:
        m = pd.Period(month_s, "M")
        idx = [m + k for k in range(-12, 13)]
        w = ym.reindex(idx)
        cyc.append(
            {
                "title": title,
                "month": month_s,
                "announced": announced,
                "announced_k": (pd.Period(announced, "M") - m).n,
                "k": list(range(-12, 13)),
                **{
                    c: [None if pd.isna(v) else float(v - w.loc[m, c]) for v in w[c]]
                    for c in ("nom", "real", "be")
                },
                "level_at": {c: float(w.loc[m, c]) for c in ("nom", "real", "be")},
            }
        )
    res["cycles"] = cyc

    # 9 breakeven against CPI inflation and the model expectation
    yoy, core_yoy = cpi.pct_change(12) * 100, core.pct_change(12) * 100
    exp = s["EXPINF10YR"]
    exp.index = exp.index.to_period("M")
    nine = pd.DataFrame(
        {
            "be": ym["be"],
            "cpi_yoy": yoy.reindex(ym.index),
            "core_yoy": core_yoy.reindex(ym.index),
            "expected": exp.reindex(ym.index),
        }
    ).loc["2004-01":]
    slopes = []
    for name, (a, b) in {"2004-2025": ("2004-01", "2025-09"), **PERIODS}.items():
        d = nine.loc[a:b, ["be", "cpi_yoy"]].dropna()
        lv = ols_hac(d["be"].to_numpy(), const(d[["cpi_yoy"]]), lags=12)
        ch = (
            (nine[["be", "cpi_yoy"]] - nine[["be", "cpi_yoy"]].shift(12))
            .loc[a:b]
            .dropna()
        )
        cf = ols_hac(ch["be"].to_numpy(), const(ch[["cpi_yoy"]]), lags=12)
        slopes.append(
            {
                "period": name,
                "n": int(len(d)),
                "level_bp": float(np.asarray(lv["beta"])[1] * 100),
                "level_r2": float(lv["r2"]),
                "change_bp": float(cf["beta"][1] * 100),
                "change_r2": float(cf["r2"]),
            }
        )
    res["breakeven_cpi"] = slopes
    res["breakeven_month"] = rec(nine.set_axis(nine.index.to_timestamp("M")))

    # 10 sizes of yield moves on announcement days (no direction, no fund's return)
    moves = daily_y.loc["2003-01-01":, ["real", "be"]].diff().dropna().abs() * 100
    kinds = {k: calendar_days(k) for k in ("CPI", "NFP", "FOMC")}
    any_day = kinds["CPI"].union(kinds["NFP"]).union(kinds["FOMC"])
    groups = {
        **{k: moves.index.isin(v) for k, v in kinds.items()},
        "other": ~moves.index.isin(any_day),
    }
    res["announce"] = [
        {
            "kind": k,
            "n": int(m.sum()),
            **{c: float(moves.loc[m, c].mean()) for c in ("real", "be")},
            **{
                f"{c}_se": float(moves.loc[m, c].std() / np.sqrt(m.sum()))
                for c in ("real", "be")
            },
        }
        for k, m in groups.items()
    ]

    # 11 who else moves with the two yields
    loads = []
    for fund in ("GLD", "SPY", "TLT", "HYG", "EEM", "USO"):
        for name, (a, b) in PERIODS.items():
            loads.append(
                {
                    "fund": fund,
                    "period": name,
                    **monthly_reg(
                        total[fund].loc[a:b] * 100, dy.loc[a:b, ["real", "be"]]
                    ),
                }
            )
    for fund in ("TIP", "IEF"):
        for name, (a, b) in PERIODS.items():
            loads.append(
                {
                    "fund": fund,
                    "period": name,
                    **monthly_reg(
                        total[fund].loc[a:b] * 100, dy.loc[a:b, ["real", "be"]]
                    ),
                }
            )
    res["loadings"] = loads
    # is the 2022-on picture only the year 2022? the same regression without it
    res["loadings_2023"] = [
        {
            "fund": f,
            **monthly_reg(
                total[f].loc["2023-01":] * 100, dy.loc["2023-01":, ["real", "be"]]
            ),
        }
        for f in ("TIP", "IEF", "TLT", "SPY", "HYG", "EEM", "GLD", "USO")
    ]

    (HERE / "survey_results.json").write_text(
        json.dumps(res, ensure_ascii=False, separators=(",", ":")) + "\n"
    )


if __name__ == "__main__":
    main()
