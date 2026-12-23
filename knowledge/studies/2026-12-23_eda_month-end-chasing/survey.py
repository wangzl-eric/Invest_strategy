"""IDEA-114 EDA: the standard panels (P1, P4, P8) and the wider description for the page (goal G290, 2026-12-24).

Run after both looks were recorded. The panels are the ones of eda_plan.md section 7, from checks.py. Everything under
"post_hoc" was not in the plan: the factor's own distribution, years and falls, and same-month facts against the
business cycle, inflation, the Fed, the real rate and the credit spread. No return is put after a month-end or a mid-month
reading here, no autocorrelation is taken, and the looks are not computed again. ``Mom`` 1963-01-02 to 2000-12-29 only.
Writes results.json. Usage (repo root): python knowledge/studies/2026-12-23_eda_month-end-chasing/survey.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.eda import explore as X

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("idea114_checks", HERE / "checks.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)

EXAMPLE = pd.Timestamp("2000-11-15")  # a mid-month day, to show what is in 21 sessions
DECADES = {
    "1963-1969": (1963, 1969),
    "1970-1979": (1970, 1979),
    "1980-1989": (1980, 1989),
    "1990-2000": (1990, 2000),
    "1963-2000": (1963, 2000),
}


def f(x, k=4):
    return None if x is None or not np.isfinite(x) else round(float(x), k)


def fred_months(series: str, start: str) -> pd.Series:
    """Monthly average by the month the value is ABOUT: same-month description, never a signal."""
    from alpha_research.quant_data import research
    from knowledge.shared.eda.data import cutoff

    long = research.load("fred", [series], start, C.END, cutoff())
    s = long.set_index("reference_date")["value"].astype(float).sort_index()
    s = s.loc[: C.END]
    return s.groupby(s.index.to_period("M")).mean().rename(series)


def fall(r: pd.Series) -> float:
    w = np.concatenate([[1.0], (1 + r).cumprod()])
    return float((w / np.maximum.accumulate(w) - 1).min())


def group(r: pd.Series, mask: pd.Series) -> dict:
    x = r[mask.reindex(r.index).fillna(False).astype(bool)]
    return {
        "n": int(len(x)),
        "mean": f(x.mean()),
        "se": f(x.std() / np.sqrt(len(x))),
        "median": f(x.median()),
        "negative": f((x < 0).mean()),
        "worst": f(x.min()),
    }


def macro(m10: pd.Series) -> dict:
    cpi = fred_months("CPIAUCSL", "1961-12-01")
    infl = (cpi / cpi.shift(12) - 1) * 100
    dff = fred_months("DFF", "1962-01-01")
    move = dff - dff.shift(6)
    real = dff - infl
    gap = fred_months("BAA", "1962-11-01") - fred_months("AAA", "1962-11-01")
    dgap = gap.diff().reindex(m10.index)
    rec = X.recession_months(X.nber_cycles(), m10.index)
    wide = dgap >= dgap.nlargest(46).min()
    states = {
        "recession": rec.astype(bool),
        "expansion": ~rec.astype(bool),
        "cpi_below_3": infl < 3,
        "cpi_3_to_6": (infl >= 3) & (infl < 6),
        "cpi_6_up": infl >= 6,
        "fed_easing": move <= -0.5,
        "fed_quiet": move.abs() < 0.5,
        "fed_hiking": move >= 0.5,
        "real_below_0": real < 0,
        "real_0_to_3": (real >= 0) & (real < 3),
        "real_3_up": real >= 3,
        "credit_widest": wide,
        "credit_other": ~wide,
    }
    same = pd.DataFrame(
        {
            "d_funds_rate": dff.diff(),
            "d_bill": fred_months("DTB3", "1962-12-01").diff(),
            "inflation": infl,
            "real_rate": real,
            "d_credit_gap": gap.diff(),
            "credit_gap": gap,
        }
    ).reindex(m10.index)
    halves = {
        k: same.loc[f"{a}-01":f"{b}-12"].corrwith(m10.loc[f"{a}-01":f"{b}-12"])
        for k, (a, b) in {"all": (1963, 2000), "early": C.EARLY, "late": C.LATE}.items()
    }
    return {
        "states": {k: group(m10, v) for k, v in states.items()},
        "correlation": {k: {i: f(v, 2) for i, v in s.items()} for k, s in halves.items()},
        "months": int(len(m10)),
        "missing": {k: int(v.isna().sum()) for k, v in same.items()},
        "recession_months": [str(p) for p in m10.index[rec.astype(bool)]],
    }  # fmt: skip


def main() -> None:
    ctx = C.build_context()
    ret, past = ctx.ret, ctx.past
    p1 = C.panel_p1(ctx)
    p4 = C.panel_p4(ctx)
    month = (1 + ret).groupby(ret.index.to_period("M")).prod() - 1
    scale = 0.10 / (month.std() * np.sqrt(12))
    m10 = month * scale
    yearly = (1 + m10).groupby(m10.index.year).prod() - 1
    vol = ret.groupby(ret.index.year).std() * np.sqrt(252)
    eras = {}
    for name, (a, b) in DECADES.items():
        x = m10[(m10.index.year >= a) & (m10.index.year <= b)]
        eras[name] = {
            "n": len(x),
            "mean_a_year": f(x.mean() * 12),
            "vol": f(x.std() * np.sqrt(12)),
            "sharpe": f(x.mean() / x.std() * np.sqrt(12), 2),
            "largest_fall": f(fall(x)),
            "worst_month": f(x.min()),
            "worst_month_when": str(x.idxmin()),
            "negative_months": f((x < 0).mean()),
            "skew": f(x.skew(), 2),
            "kurt": f(x.kurt(), 2),
        }
    dd = X.drawdown_table(m10.to_timestamp(how="end").rename("Mom"), 5)
    row = past.loc[EXAMPLE]
    window = ret.loc[:EXAMPLE].iloc[-C.W :]
    inside = window.index.to_period("M") == EXAMPLE.to_period("M")
    out = {
        "window": [str(ret.index[0].date()), str(ret.index[-1].date())],
        "sessions": len(ret),
        "P1": {
            "sessions_per_month": {
                int(k): int(v) for k, v in p1["sessions_per_month"].sort_index().items()
            },
            "sessions_per_year": [
                int(p1["sessions_per_year"].min()),
                int(p1["sessions_per_year"].max()),
            ],
            "fewest_year": int(p1["sessions_per_year"].idxmin()),
            "weekdays_absent_per_year": [
                int(p1["weekdays_absent_per_year"].min()),
                int(p1["weekdays_absent_per_year"].max()),
            ],
            "most_absent_year": int(p1["weekdays_absent_per_year"].idxmax()),
            "longest_gap_days": int(ret.index.to_series().diff().dt.days.max()),
            "largest_days": {str(d.date()): f(v) for d, v in p1["largest_days"].items()},
            "readings": p1["readings"],
        },
        "P4": {
            str(int(i)): {
                "months": int(r["months"]),
                "mean_past_month": f(r["mean_past_month"]),
                "winning_share": f(r["winning_share"], 3),
            }
            for i, r in p4.iterrows()
        },
        "P8": {k: f(v, 3) for k, v in C.panel_p8(ctx).items()},
        "post_hoc": {
            "scale": f(scale),
            "daily": {
                "mean_a_year": f(ret.mean() * 252),
                "vol": f(ret.std() * np.sqrt(252)),
                "skew": f(ret.skew(), 2),
                "kurt": f(ret.kurt(), 1),
                "sd": f(ret.std(), 5),
                "beyond_4sd": int((ret.abs() > 4 * ret.std()).sum()),
                "worst": {str(d.date()): f(v) for d, v in ret.nsmallest(10).items()},
                "best": {str(d.date()): f(v) for d, v in ret.nlargest(10).items()},
            },
            "monthly": {
                "vol": f(month.std() * np.sqrt(12)),
                "mean_a_year": f(month.mean() * 12),
                "worst": {str(d): f(v) for d, v in m10.nsmallest(10).items()},
                "best": {str(d): f(v) for d, v in m10.nlargest(10).items()},
                "values": [f(v) for v in m10],
            },
            "yearly": {int(k): f(v) for k, v in yearly.items()},
            "volatility_by_year": {int(k): f(v) for k, v in vol.items()},
            "eras": eras,
            "falls": json.loads(dd.to_json(orient="records", date_format="iso")),
            "by_calendar_month": {
                int(k): {"mean": f(g.mean()), "se": f(g.std() / np.sqrt(len(g))), "negative": f((g < 0).mean()), "n": len(g)}
                for k, g in m10.groupby(m10.index.month)
            },
            "macro": macro(m10),
            "example": {
                "date": str(EXAMPLE.date()),
                "k": int(row["k"]),
                "first": str(window.index[0].date()),
                "sessions_before": int((~inside).sum()),
                "sessions_running": int(inside.sum()),
                "past21": f(np.expm1(row["P"])),
                "completed": f(np.expm1(row["C"])),
                "running": f(np.expm1(row["B"])),
            },
        },
    }  # fmt: skip
    (HERE / "results.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False) + "\n"
    )
    show = json.loads(json.dumps(out))
    show["post_hoc"]["monthly"].pop("values")
    show["post_hoc"]["macro"].pop("recession_months")
    print(json.dumps(show, ensure_ascii=False))


if __name__ == "__main__":
    main()
