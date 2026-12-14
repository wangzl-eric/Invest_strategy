# 2026-12-15: created by researcher base-book-components (lead goal G136). Plan: plan.md (committed first).
"""Looks 1 to 4 of plan.md, the features on their own, and the five named falls. Training years only (DX136).

    DATA_LAKE_ROOT=<main checkout>/data_lake PYTHONPATH=. python <this folder>/looks.py

Writes ``results/looks.json``, ``results/cases.csv.gz``, ``results/falls.csv.gz`` and a line per look in
``sandbox_log.jsonl``. The flow table is read only through ``flow_features.read_table(end=2021-12-31)``.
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
BENCH = HERE.parent / "2026-12-13_train_bench" / "bench.py"
ALARMS = HERE.parent / "2026-12-14_false_alarm_model" / "data" / "model.json"
FIRST = "2011-01-03"
CREDIT = ["LQD", "HYG", "EMB"]
MATTERED = ("2011-07-28", "2020-02-27")  # paid more than 3% of the mix (plan, look 4)
COST = 3 * 6e-4  # three times (5 bp + about 1 bp commission), one side
NAMED = {  # SPY's high and low are looked for inside these dates
    "2011-08": ("2011-07-01", "2011-08-31"),
    "2015-08": ("2015-07-15", "2015-08-31"),
    "2018-02": ("2018-01-15", "2018-02-28"),
    "2018-Q4": ("2018-09-15", "2018-12-31"),
    "2020-03": ("2020-02-01", "2020-03-31"),
}
STANDS_OUT = 2.0


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


fl = load_module(HERE / "flow.py", "g136_flow")


def record(run: str, changed: str, read: str, number) -> None:
    """One line per look. The same look with the same number is not written twice."""
    past = [json.loads(x) for x in LOG.read_text().splitlines()] if LOG.exists() else []
    line = {
        "run": run,
        "changed": changed,
        "read": read,
        "data_to": "2021-12-31",
        "number": number,
    }
    line = json.loads(json.dumps(line))
    if any({k: x[k] for k in line} == line for x in past):
        return
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"time": now, **line}, ensure_ascii=False) + "\n")


# ------------------------------------------------------------------------------------------------ data
def daily_score(ctx) -> pd.DataFrame:
    """The book's recorded trend score on every session (the book reads it at month-ends)."""
    from alpha_research.backtests.runners.allocator_book import trend_gate
    from alpha_research.backtests.strategies.manifest import load_manifest

    path = "alpha_research/research/pool/rp_trend_book_v1/manifest.yaml"
    p = load_manifest(path).params
    names = sorted({t for ts in p["sleeves"].values() for t in ts})
    return trend_gate(ctx.universe[names], None, p["gate"])


def setup() -> SimpleNamespace:
    """Prices, the recorded score, the features as known at each close, and the outcomes. Everything ends at the clock."""
    from alpha_research.portfolio.allocator import inverse_vol_sleeve
    from alpha_research.quant_data.futures import flow_features as ff

    bench = load_module(BENCH, "g134_bench")
    ctx = bench.load()
    tables = ff.read_table(sorted(set(fl.ROOT.values())), end=bench.CLOCK)
    bench.locked(tables.set_index("date"))
    tables = {r: g.reset_index(drop=True) for r, g in tables.groupby("root")}
    days = ctx.universe.index
    window = days[days >= pd.Timestamp(FIRST)]
    x_all = fl.panel(tables, days[days >= tables["ES"]["date"].min()])
    x = {g: v.reindex(window) for g, v in x_all.items()}

    close, opens = ctx.universe, ctx.open
    r = np.log(close.ffill()).diff()
    on, depth, normal = fl.fall_days(close[fl.MAPPED])
    now = r[fl.MAPPED].rolling(fl.NORMAL, min_periods=fl.NORMAL).std()
    jump = np.sqrt((r**2).rolling(5).mean()) / r.rolling(
        fl.NORMAL, min_periods=fl.NORMAL
    ).std().shift(5)
    core, trend = ctx.base["core"], ctx.base["trend"]
    month_score = (trend / core.where(core > 0)).reindex(days, method="ffill")

    # the credit basket: the sleeve's own weights, set at the close before
    w = inverse_vol_sleeve(close[CREDIT], CREDIT, 63)
    basket = (w.shift(1) * close[CREDIT].ffill().pct_change(fill_method=None)).sum(
        axis=1, min_count=3
    )
    basket = basket.to_frame("credit")
    b_log = np.log1p(basket)
    b_normal = b_log.rolling(fl.NORMAL, min_periods=fl.NORMAL).std().shift(fl.DAYS)
    b_depth = -b_log.rolling(fl.DAYS).sum() / (b_normal * np.sqrt(fl.DAYS))
    b_jump = np.sqrt((b_log**2).rolling(5).mean()) / b_log.rolling(
        fl.NORMAL, min_periods=fl.NORMAL
    ).std().shift(5)
    held = fl.traded_return(opens[CREDIT + ["IEF"]], ctx.rf, fl.GATE_HOLD)
    over = close[CREDIT + ["IEF"]].ffill().pct_change(fill_method=None)
    size = pd.Series(np.nan, index=days)
    for i in range(days.get_loc(window[0]), len(days)):
        past = over.iloc[i - 62 : i + 1]
        size.iloc[i] = (past[CREDIT] @ w.iloc[i]).std(ddof=0) / past["IEF"].std(ddof=0)
    swap = size * held["IEF"] - (held[CREDIT] * w).sum(axis=1, min_count=3)

    model = json.loads(ALARMS.read_text())
    alarms = [a for a in model["alarms"] if a["on"] >= FIRST]
    return SimpleNamespace(
        bench=bench,
        ctx=ctx,
        tables=tables,
        window=window,
        x=x,
        by_fund={c: x[g].to_numpy() for g, names in fl.GROUPS.items() for c in names},
        close=close,
        opens=opens,
        r=r,
        on=on,
        depth=depth,
        normal=normal,
        now=now,
        jump=jump,
        ratio=ctx.ratio,
        month_score=month_score,
        daily=daily_score(ctx),
        core=core,
        basket=SimpleNamespace(
            on=b_depth >= fl.SHARP,
            depth=b_depth,
            normal=b_normal,
            jump=b_jump,
            ret=basket,
        ),
        swap=swap.to_frame("credit"),
        size=size,
        alarms=alarms,
        alarm_rows=np.array([window.get_loc(pd.Timestamp(a["on"])) for a in alarms]),
        real=np.array([a["real"] for a in alarms]),
        recorded_110=model["afterwards"]["at_1.10_exits"],
    )


def fall_cases(s, hold: int = fl.HOLD, sharp: float = fl.SHARP):
    on = (s.depth >= sharp).loc[s.window]
    pct = fl.traded_return(s.opens[fl.MAPPED], s.ctx.rf, hold)
    y = pct / (s.normal * np.sqrt(hold))
    return fl.cases(on, y.loc[s.window], pct.loc[s.window], fl.GROUPS)


def out_days(s) -> pd.DataFrame:
    """The book's last month-end score is 0 while the core does hold the fund."""
    return (s.month_score[fl.MAPPED] == 0).loc[s.window]


def out_cases(s, hold: int = fl.HOLD):
    pct = fl.traded_return(s.opens[fl.MAPPED], s.ctx.rf, hold)
    y = pct / (s.now * np.sqrt(hold))
    return fl.cases(out_days(s), y.loc[s.window], pct.loc[s.window], fl.GROUPS)


def credit_cases(s, sharp: float = fl.SHARP):
    y = s.swap["credit"] / (s.basket.normal["credit"] * np.sqrt(fl.GATE_HOLD))
    on = (s.basket.depth >= sharp).loc[s.window]
    return fl.cases(
        on,
        y.to_frame("credit").loc[s.window],
        s.swap.loc[s.window],
        {"credit": ["credit"]},
    )


REFS = ["depth", "daily_vol", "vix_curve"]


def references(s) -> dict[str, np.ndarray]:
    """Depth of the fall, jump of daily volatility, VIX over VIX3M: known without the futures."""
    ratio = s.ratio.loc[s.window].to_numpy()
    out = {
        c: np.column_stack([s.depth[c].loc[s.window], s.jump[c].loc[s.window], ratio])
        for c in fl.MAPPED
    }
    b = s.basket
    out["credit"] = np.column_stack(
        [b.depth["credit"].loc[s.window], b.jump["credit"].loc[s.window], ratio]
    )
    return out


# ------------------------------------------------------------------------------------------------ looks 1 to 3
def named_falls(s) -> dict[str, dict]:
    spy, out = s.close["SPY"], {}
    for k, (a, b) in NAMED.items():
        part = spy.loc[a:b]
        low = part.idxmin()
        high = part.loc[:low].idxmax()
        out[k] = {
            "high": high,
            "low": low,
            "until": s.window[min(s.window.get_loc(low) + 21, len(s.window) - 1)],
        }
    return out


def look(s, name: str, c, x: dict[str, np.ndarray], wide: dict) -> dict:
    """One look: the six features, the luck of the best, the references, and the cuts the plan asks for."""
    v = fl.values(x, c)
    got = fl.luck(x, c)
    j, best = got["best"], fl.FEATURES[got["best"]]
    sign = float(np.sign(got["mean"][j]))
    ref_x = references(s)
    ref = fl.luck({f: ref_x[f] for f in np.unique(c.fund)}, c, step=5)
    year = c.date.year.to_numpy()

    def mean_of(keep):
        return fl.read(v[keep], c.pick(keep)).mean(axis=0)

    no_2020 = year != 2020
    without = {"2020": mean_of(no_2020)}
    for k, f in named_falls(s).items():
        without[k] = mean_of(~((c.date >= f["high"]) & (c.date <= f["until"])))
    quiet = fl.luck(x, c.pick(no_2020), step=5)
    mid = fl.medians(v, c, j)
    flag = fl.bad_side(v, c, j, sign, mid)
    other, used = fl.years_left_out(x, c)
    fell = (c.y <= -1).astype(float)
    worlds = []
    for k in fl.shifts(len(c.days), 5):  # the same yes or no on shifted dates
        w = fl.values(x, c, int(k))
        g = fl.bad_side(w, c, j, sign, fl.medians(w, c, j))
        worlds.append(
            [
                100 * fl.by_group_mean(fell, c, g == 1),
                fl.by_group_mean(c.pct, c, g == 1) - fl.by_group_mean(c.pct, c, g == 0),
            ]
        )
    band = np.quantile(np.array(worlds), [0.025, 0.975], axis=0)
    names = list(dict.fromkeys(c.group))
    wider = {k: fl.read(fl.values(x, w), w).mean(axis=0) for k, w in wide.items()}
    each = {}
    for i, f in enumerate(fl.FEATURES):
        each[f] = {
            "mean": got["mean"][i],
            "expected_sign": fl.EXPECTED[f],
            "groups": dict(zip(names, got["groups"][:, i])),
            "band": got["band"][:, i],
            "alone": got["each_luck"][i],
            "without": {k: m[i] for k, m in without.items()},
            "wide": {k: m[i] for k, m in wider.items()},
        }
    res = {
        "cases": len(c.at),
        "by_group": {
            g: {
                "cases": int((c.group == g).sum()),
                "falls": {
                    f: fl.separate(c.at[(c.group == g) & (c.fund == f)])
                    for f in np.unique(c.fund[c.group == g])
                },
            }
            for g in names
        },
        "features": each,
        "best": best,
        "sign": sign,
        "luck": got["luck"],
        "lines": {"95": got["line_95"], "97.5": got["line_975"]},
        "worlds": got["worlds"],
        "would_see": got["line_975"] + 0.84 * float(got["spread"].mean()),
        "luck_without_2020": quiet["luck"],
        "best_without_2020": fl.FEATURES[quiet["best"]],
        "references": {
            f: {
                "mean": ref["mean"][i],
                "alone": ref["each_luck"][i],
                "groups": dict(zip(names, ref["groups"][:, i])),
            }
            for i, f in enumerate(REFS)
        },
        "medians": mid,
        "sides": fl.hits(flag, c),
        "sides_band": {"kept_falling": band[:, 0], "gap_pct": band[:, 1]},
        "other_years": {
            "sides": fl.hits(other, c),
            "used": [{**u, "feature": fl.FEATURES[u["feature"]]} for u in used],
        },
        "by_year": {
            int(y): {
                "cases": int((year == y).sum()),
                "mean": float(fl.rank_corr(v[year == y, j], c.y[year == y])),
            }
            for y in np.unique(year)
        },
    }
    record(
        name,
        f"six flow features, rank correlation with the next {'20' if 'gate' in name else '10'} sessions, mean of {len(names)} group(s)",
        f"{len(c.at)} case days",
        {
            "best": best,
            "mean": round(float(got["mean"][j]), 4),
            "luck": round(got["luck"], 4),
            "all": {f: round(float(m), 3) for f, m in zip(fl.FEATURES, got["mean"])},
        },
    )
    return res, flag, other


def table_of(c, v, flag, other, name: str) -> pd.DataFrame:
    d = pd.DataFrame(
        {
            "look": name,
            "date": c.date,
            "group": c.group,
            "fund": c.fund,
            "y": c.y,
            "pct": c.pct,
            "flag": flag,
            "flag_other_years": other,
        }
    )
    return pd.concat([d, pd.DataFrame(v, columns=fl.FEATURES)], axis=1)


# ------------------------------------------------------------------------------------------------ look 4
def paid_by(s, rows) -> np.ndarray:
    """Payoff of the swap from each row (number in the window), in % of the credit sleeve, after three times the cost."""
    swap, size = (
        s.swap["credit"].loc[s.window].to_numpy(),
        s.size.loc[s.window].to_numpy(),
    )
    rows = np.asarray(rows, int)
    return 100 * (swap[rows] - 2 * COST * (1 + size[rows]))


def recorded_alarms(s, best: str, sign: float) -> dict:
    n_real, rows = int(s.real.sum()), s.alarm_rows
    ratio = s.ratio.loc[s.window].to_numpy()
    line = fl.act_on(ratio, 1.10, rows)
    want = [x["on"] for x in s.recorded_110 if x["on"] >= FIRST]
    got = [str(s.window[t].date()) for t, _ in line]
    if got != want:
        raise SystemExit(f"the 1.10 line gives {got}, recorded {want}")
    mattered = [i for i, a in enumerate(s.alarms) if a["on"] in MATTERED]
    assert len(mattered) == 2

    def told(acts, level):
        t, a = np.array([x[0] for x in acts]), [x[1] for x in acts]
        paid = paid_by(s, t)
        return {
            "line": level,
            "exits": len(acts),
            "true": int(s.real[a].sum()),
            "F": fl.without_the_best(t, paid),
            "paid": float(paid.sum()),
            "kept": [bool(i in a) for i in mattered],
            "list": [
                {
                    "on": str(s.window[i].date()),
                    "alarm": s.alarms[k]["on"],
                    "true": bool(s.real[k]),
                    "paid": float(p),
                }
                for i, k, p in zip(t, a, paid)
            ],
        }

    old = np.array([s.window.get_loc(pd.Timestamp(d)) for d in want])
    res = {
        "alarms": len(rows),
        "true": n_real,
        "every alarm": told([(int(t), i) for i, t in enumerate(rows)], None),
        "1.10 line": told(line, 1.10),
        "recorded_F_2008_2021": 1.60,
        "recorded_F_same_exits": fl.without_the_best(
            old, np.array([x["paid_pct"] for x in s.recorded_110 if x["on"] >= FIRST])
        ),
        "features": {},
    }
    x = s.x["stocks"].to_numpy()
    worlds = {f: [] for f in fl.FEATURES}
    for j, f in enumerate(fl.FEATURES):
        side = (
            sign if f == best else 1.0
        )  # pressure high, unless look 3 says the other side
        level, acts = fl.same_number(side * x[:, j], rows, len(line))
        res["features"][f] = told(acts, side * level)
        for k in fl.shifts(len(s.window), 10):
            moved = np.roll(side * x[:, j], int(k))
            _, w = fl.same_number(moved, rows, len(line))
            a = [i for _, i in w]
            worlds[f].append(s.real[a].sum())
        res["features"][f]["as_many_true_by_luck"] = float(
            np.mean(np.array(worlds[f]) >= res["features"][f]["true"])
        )
    most = np.max(np.array([worlds[f] for f in fl.FEATURES]), axis=0)
    res["best_of_six"] = {
        "true": max(v["true"] for v in res["features"].values()),
        "by_luck": float(
            np.mean(most >= max(v["true"] for v in res["features"].values()))
        ),
        "mean_by_luck": float(np.mean(most)),
    }
    record(
        "look 4, recorded alarms",
        "the 1.10 line's waiting rule and number of exits, with each feature in its place",
        f"{len(rows)} alarms, {n_real} true",
        {
            k: [v["true"], v["exits"], round(v["F"], 2), v["kept"]]
            for k, v in {"1.10 line": res["1.10 line"], **res["features"]}.items()
        },
    )
    return res


# ------------------------------------------------------------------------------------------------ features by themselves
def features_alone(s) -> dict:
    """Sizes on all days and on fall days, how much a feature repeats the price, and how the six hang together."""
    res = {}
    own5 = {
        g: s.r[names[0]].rolling(5).sum().shift(1).loc[s.window]
        for g, names in fl.GROUPS.items()
    }
    for g, names in fl.GROUPS.items():
        x, c = s.x[g], names[0]
        fall = s.on[c].loc[s.window].to_numpy()
        res[g] = {
            f: {
                "share": float(x[f].notna().mean()),
                "all": np.nanquantile(x[f], [0.05, 0.25, 0.5, 0.75, 0.95]),
                "fall": np.nanquantile(x[f][fall], [0.05, 0.25, 0.5, 0.75, 0.95]),
                "stands_out": 100 * float((x[f].dropna() >= STANDS_OUT).mean()),
                "stands_out_on_fall_days": 100
                * float((x[f][fall].dropna() >= STANDS_OUT).mean()),
                "with_own_5_day_return": fl.rank_corr(
                    x[f].to_numpy(), own5[g].to_numpy()
                ),
                "with_vix_curve": fl.rank_corr(
                    x[f].to_numpy(), s.ratio.loc[s.window].to_numpy()
                ),
            }
            for f in fl.FEATURES
        }
    res["together"] = {
        g: s.x[g].corr(method="spearman").round(3).values.tolist() for g in fl.GROUPS
    }
    return res


def falls_table(s) -> tuple[dict, pd.DataFrame]:
    """The five named falls: what stood out when, and what SPY had lost by then."""
    spy, x, days = s.close["SPY"], s.x["stocks"], s.window
    daily, month = s.daily["SPY"].loc[days], s.month_score["SPY"].loc[days]
    res, frames = {}, []
    for k, f in named_falls(s).items():
        high, low = f["high"], f["low"]
        after = days[(days > high) & (days <= f["until"])]

        def told(d):
            if d is None or pd.isna(d):
                return None
            n = days.get_loc(d) - days.get_loc(high)
            return {
                "date": str(d.date()),
                "sessions": int(n),
                "lost": 100 * float(spy[d] / spy[high] - 1),
                "before_low": bool(d < low),
            }

        def first(mask):
            m = mask.reindex(after).fillna(False)
            return m.index[m.to_numpy()][0] if m.any() else None

        before = float(month[high])
        res[k] = {
            "high": str(high.date()),
            "low": told(low),
            "fall_day": told(first(s.on["SPY"])),
            "score_at_high": before,
            "month_end_cut": told(first(month < 0.5 * before)),
            "daily_cut": told(first(daily < 0.5 * daily[high])),
            "vix_110": told(first(s.ratio >= 1.10)),
            "features": {c: told(first(x[c] >= STANDS_OUT)) for c in fl.FEATURES},
            "most": {
                c: float(x[c].reindex(days[(days > high) & (days <= low)]).max())
                for c in fl.FEATURES
            },
        }
        i, j = days.get_loc(high) - 10, days.get_loc(f["until"])
        d = days[i : j + 1]
        frames.append(
            x.loc[d].assign(
                fall=k,
                spy=100 * spy[d] / spy[high],
                month_score=month[d],
                daily_score=daily[d],
                vix_curve=s.ratio[d],
                fall_day=s.on["SPY"][d].astype(int),
            )
        )
    return res, pd.concat(frames)


def clean(v):
    """Plain numbers for json."""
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


def main() -> None:
    s = setup()
    OUT.mkdir(exist_ok=True)
    res: dict = {
        "made_on": f"{datetime.now():%Y-%m-%d %H:%M}",
        "window": [str(s.window[0].date()), str(s.window[-1].date())],
        "sessions": len(s.window),
    }
    res["alone"] = features_alone(s)
    tables = []
    fall, out, credit = fall_cases(s), out_cases(s), credit_cases(s)
    es = {"credit": s.x["stocks"].to_numpy()}
    wide = {
        "21 sessions": fall_cases(s, hold=21),
        "2 deviations": fall_cases(s, sharp=2.0),
    }
    for key, name, c, x, w in (
        ("leave", "look 1, leave faster", fall, s.by_fund, wide),
        (
            "return",
            "look 2, return faster",
            out,
            s.by_fund,
            {"21 sessions": out_cases(s, hold=21)},
        ),
        (
            "gate",
            "look 3, gate, many cases",
            credit,
            es,
            {"2 deviations": credit_cases(s, sharp=2.0)},
        ),
    ):
        res[key], flag, other = look(s, name, c, x, w)
        tables.append(table_of(c, fl.values(x, c), flag, other, key))
        print(
            key,
            res[key]["best"],
            round(res[key]["features"][res[key]["best"]]["mean"], 3),
            "luck",
            res[key]["luck"],
        )
    res["alarms"] = recorded_alarms(s, res["gate"]["best"], res["gate"]["sign"])
    res["falls"], paths = falls_table(s)
    record(
        "named falls",
        "dates on which a feature first stood at 2 or more",
        "five falls of SPY, description",
        {
            k: v["fall_day"]["date"] if v["fall_day"] else None
            for k, v in res["falls"].items()
        },
    )
    var = s.bench.module(s.bench.G120, "variants")
    d = pd.concat(tables).set_index("date")
    var.write_gz(d, OUT / "cases.csv.gz")
    paths.index.name = "date"
    var.write_gz(paths, OUT / "falls.csv.gz")
    (OUT / "looks.json").write_text(json.dumps(clean(res), indent=1) + "\n")


if __name__ == "__main__":
    main()
