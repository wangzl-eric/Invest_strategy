"""G145: the commodity futures curve and what it did to USO, CPER, DBA and GSG, 2010-06 to 2021-12.

Descriptive (plan.md, committed before this ran): no trial, nothing fitted for a decision. Every run
appends one line to looks.jsonl. Nothing after 2021-12-31 is read.

    python knowledge/studies/2026-12-16_commodity-curves/curves.py

Writes results/curve_daily.csv.gz (carry per root), results/parts_daily.csv.gz (each ETF's daily
log return split into front-month price, roll, bills, fees and other) and results/summary.json.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import nnls

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
START, END = (
    "2010-06-07",
    "2021-12-31",
)  # first CME chain session; end of the training years
CME = {
    "CL": "WTI 原油",
    "BZ": "布伦特原油",
    "HO": "取暖油（柴油）",
    "RB": "汽油",
    "NG": "天然气",
    "HG": "铜",
    "GC": "黄金",
    "SI": "白银",
    "ZC": "玉米",
    "ZS": "大豆",
    "ZW": "芝加哥小麦",
    "KE": "堪萨斯小麦",
    "LE": "活牛",
    "GF": "育肥牛",
    "HE": "瘦肉猪",
}
PST = {"SUGAR11": "原糖", "COFFEE": "咖啡", "COCOA": "可可", "COTTON2": "棉花"}
ETF = {
    "USO": ["CL"],
    "CPER": ["HG"],
    "DBA": [
        "ZC",
        "ZS",
        "ZW",
        "KE",
        "LE",
        "GF",
        "HE",
        "SUGAR11",
        "COFFEE",
        "COCOA",
        "COTTON2",
    ],
    "GSG": [
        "CL",
        "BZ",
        "HO",
        "RB",
        "NG",
        "HG",
        "GC",
        "SI",
        "ZC",
        "ZS",
        "ZW",
        "KE",
        "LE",
        "GF",
        "HE",
    ],
}
PERIODS = {
    "全部 2010-06 到 2021-12": ("2010-06-07", END),
    "2010-2014": ("2010-06-07", "2014-12-31"),
    "2015-2016": ("2015-01-01", "2016-12-31"),
    "2017-2019": ("2017-01-01", "2019-12-31"),
    "2020-2021": ("2020-01-01", END),
}


def cme_root(root: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Daily log parts of holding the front contract, and the curve (carry front-next, front-third)."""
    from alpha_research.quant_data.futures.continuous import by_session, continuous
    from alpha_research.quant_data.futures.curve_features import futures_curve

    s = by_session(continuous(root, "2010-01-01", END)).series
    s = s.loc[(s.index >= START) & (s.index <= END)]
    if (s["unadjusted"] <= 0).any() or (s["ratio"] <= 0).any():
        raise SystemExit(f"{root}: a non-positive price in the held series")
    ex = np.log(s["ratio"]).diff()
    spot = np.log(s["unadjusted"]).diff()
    parts = pd.DataFrame({"ex": ex, "spot": spot, "roll": ex - spot}).iloc[1:]

    c = futures_curve(root, "2010-01-01", END)
    c = c.set_index(pd.DatetimeIndex(c["reference_date"])).sort_index()
    c = c[~c.index.duplicated(keep="last")]
    c = c.loc[(c.index >= START) & (c.index <= END)]
    t1, t2, t3 = c["tenor_front"], c["tenor_next"], c["tenor_third"]
    c23 = c["carry"] - c["curvature"]
    c13 = (c["carry"] * (t2 - t1) + c23 * (t3 - t2)) / (t3 - t1)
    curve = pd.DataFrame({"carry": c["carry"], "carry13": c13})
    return parts, curve


def months(x: pd.Series) -> pd.Series:
    x = x.astype("Int64")
    return (x // 10000) * 12 + (x // 100) % 100


def pst_root(name: str) -> tuple[pd.DataFrame, pd.DataFrame, int]:
    """The same from pysystemtrade's held / next contract table (softs)."""
    from alpha_research.quant_data.qconfig import QuantDataSettings

    lake = QuantDataSettings.from_env().data_lake_root
    f = pd.read_parquet(
        lake
        / "clean/pysystemtrade/futures_chain/pst/native/table=multiple"
        / f"instrument={name}"
    )
    f = f.set_index(pd.DatetimeIndex(f["session_date"])).sort_index()
    f = f[~f.index.duplicated(keep="last")]
    f = f.loc[(f.index >= "2010-01-01") & (f.index <= END)].dropna(subset=["price"])
    p, pc = f["price"], f["price_contract"]
    same = pc.eq(pc.shift())
    into_fwd = pc.eq(f["forward_contract"].shift())
    into_car = pc.eq(f["carry_contract"].shift())
    prev_new = f["forward"].shift().where(into_fwd, f["carry"].shift().where(into_car))
    ex = np.log(p / p.shift()).where(same, np.log(p / prev_new))
    roll = pd.Series(0.0, index=f.index).where(same, np.log(p.shift() / prev_new))
    bad = int((~same & prev_new.isna()).iloc[1:].sum())
    parts = pd.DataFrame({"ex": ex, "spot": ex - roll, "roll": roll}).iloc[1:]
    parts = parts.loc[parts.index >= START].fillna(0.0)
    mp, mc = months(pc), months(f["carry_contract"])
    gap = (mc - mp).astype(float)
    lnp, lnc = np.log(p), np.log(f["carry"])
    carry = ((lnp - lnc) * 12 / gap).where(
        gap > 0, ((lnc - lnp) * 12 / -gap).where(gap < 0)
    )
    curve = pd.DataFrame({"carry": carry, "carry13": np.nan}).loc[START:]
    return parts, curve, bad


def on_days(daily: pd.DataFrame, days: pd.DatetimeIndex) -> pd.DataFrame:
    """Move daily log parts onto other days by their running sums (a missing day folds into the next)."""
    cum = (
        daily.cumsum()
        .reindex(daily.index.union(days))
        .ffill()
        .reindex(days)
        .fillna(0.0)
    )
    return cum.diff().fillna(cum.iloc[0])


def log_look(what: str) -> None:
    line = {
        "look": None,
        "at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "what": what,
        "data_to": END,
    }
    path = HERE / "looks.jsonl"
    rows = [json.loads(x) for x in path.read_text().splitlines() if x.strip()]
    line["look"] = max(r["look"] for r in rows) + 1
    path.write_text(path.read_text() + json.dumps(line, ensure_ascii=False) + "\n")


def main() -> None:
    from knowledge.shared.eda.data import load_cash, load_etf_panel

    OUT.mkdir(exist_ok=True)
    parts, curves, notes = {}, {}, {}
    for r in CME:
        parts[r], curves[r] = cme_root(r)
    for r in PST:
        parts[r], curves[r], bad = pst_root(r)
        notes[
            r
        ] = f"{bad} roll days without the new contract's price the day before (roll part set to 0)"

    px = load_etf_panel(list(ETF), start="2005-01-01", clock=END)["ret"]
    px = px.loc[px.index <= END]
    cash = load_cash(px.index, clock=END)
    first = {t: str(px[t].first_valid_index().date()) for t in ETF}

    daily, fits = {}, {}
    for t, roots in ETF.items():
        r = px[t].dropna()
        r = r.loc[r.index >= max(pd.Timestamp(START), r.index[0])]
        days = r.index
        on = {k: on_days(parts[k], days) for k in roots}
        total, bill = np.log1p(r), np.log1p(cash.reindex(days).fillna(0.0))
        if len(roots) == 1:
            w = pd.Series({roots[0]: 1.0})
            r2 = None
        else:  # return-based style weights on weekly excess returns (approximates the index weights)
            wk = lambda s: s.groupby(s.index.to_period("W-FRI")).sum()  # noqa: E731
            y = np.expm1(wk(total - bill))
            X = pd.DataFrame({k: np.expm1(wk(on[k]["ex"])) for k in roots})
            coef, _ = nnls(X.to_numpy(), y.to_numpy())
            w = pd.Series(coef, index=roots)
            fit = X.to_numpy() @ coef
            r2 = float(1 - ((y - fit) ** 2).sum() / ((y - y.mean()) ** 2).sum())
        spot = sum(w[k] * on[k]["spot"] for k in roots)
        roll = sum(w[k] * on[k]["roll"] for k in roots)
        d = pd.DataFrame({"total": total, "spot": spot, "roll": roll, "bill": bill})
        d["other"] = d["total"] - d["spot"] - d["roll"] - d["bill"]
        daily[t] = d
        fits[t] = {
            "weights": {k: round(float(v), 4) for k, v in w.items()},
            "r2_weekly": r2,
            "sum": round(float(w.sum()), 4),
        }

    table = {}
    for t, d in daily.items():
        table[t] = {}
        for name, (a, b) in PERIODS.items():
            x = d.loc[a:b]
            yrs = (x.index[-1] - x.index[0]).days / 365.25 if len(x) > 1 else np.nan
            table[t][name] = {
                k: round(100 * float(x[k].sum()) / yrs, 2) for k in d.columns
            } | {"from": str(x.index[0].date())}
        all_ = np.log1p(px[t].dropna())
        yrs = (all_.index[-1] - all_.index[0]).days / 365.25
        table[t]["自成立起"] = {
            "total": round(100 * float(all_.sum()) / yrs, 2),
            "from": first[t],
        }

    carry = pd.DataFrame({r: c["carry"] for r, c in curves.items()})
    carry13 = pd.DataFrame({r: c["carry13"] for r, c in curves.items()})
    yearly = {
        r: {
            str(y): {
                "carry": round(100 * float(g.mean()), 2),
                "contango_share": round(float((g < 0).mean()), 3),
                "carry13": round(100 * float(carry13.loc[g.index, r].mean()), 2)
                if carry13[r].notna().any()
                else None,
            }
            for y, g in carry[r].dropna().groupby(carry[r].dropna().index.year)
        }
        for r in carry
    }
    root_parts = {
        r: {
            name: {
                k: round(
                    100
                    * float(p.loc[a:b, k].sum())
                    / ((pd.Timestamp(b) - pd.Timestamp(a)).days / 365.25),
                    2,
                )
                for k in ("ex", "spot", "roll")
            }
            for name, (a, b) in PERIODS.items()
        }
        for r, p in parts.items()
    }
    weighted_carry = {
        t: (
            sum(
                f["weights"][k] * carry[k].reindex(daily[t].index).ffill()
                for k in f["weights"]
            )
            / max(f["sum"], 1e-9)
        )
        for t, f in fits.items()
    }

    bdays = pd.bdate_range("2000-01-03", END)
    bills = load_cash(bdays, clock=END)
    bill_rate = {
        k: round(
            100
            * float(np.log1p(bills.loc[a:b]).sum())
            / ((pd.Timestamp(b) - pd.Timestamp(a)).days / 365.25),
            2,
        )
        for k, (a, b) in {
            "2000-2007": ("2000-01-03", "2007-12-31"),
            "2010-06 到 2021-12": (START, END),
        }.items()
    }
    summary = {
        "window": [START, END],
        "bill_rate": bill_rate,
        "etf_first_day": first,
        "fits": fits,
        "table": table,
        "root_parts": root_parts,
        "yearly_curve": yearly,
        "contango_share_all": {
            r: round(float((carry[r].dropna() < 0).mean()), 3) for r in carry
        },
        "notes": notes,
        "names": CME | PST,
    }
    (OUT / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1) + "\n"
    )
    c = carry.round(5)
    c.index.name = "date"
    c.to_csv(OUT / "curve_daily.csv.gz", float_format="%.5g")
    pd.DataFrame(weighted_carry).rename(columns=lambda t: f"{t}_carry").round(5).to_csv(
        OUT / "etf_carry_daily.csv.gz", float_format="%.5g"
    )
    p = pd.concat({t: d for t, d in daily.items()}, axis=1)
    p.columns = [f"{a}_{b}" for a, b in p.columns]
    p.index.name = "date"
    p.to_csv(OUT / "parts_daily.csv.gz", float_format="%.8g")
    if max(c.index.max(), p.index.max()) > pd.Timestamp(END):
        raise SystemExit("a row after 2021-12-31")
    log_look(
        "decomposition run: carry per root (15 CME + 4 pysystemtrade softs), each ETF's daily log return split into front-month price, roll, bills, fees and other; DBA/GSG style weights by NNLS on weekly excess returns; bill income a year 2000-2007 against 2010-06..2021-12"
    )
    print(
        json.dumps(
            {t: table[t]["全部 2010-06 到 2021-12"] for t in table},
            ensure_ascii=False,
            indent=1,
        )
    )
    print(json.dumps(fits, indent=1))
    print(notes)


if __name__ == "__main__":
    main()
