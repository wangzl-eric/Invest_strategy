# 2026-12-15: created by researcher base-book-components (lead goal G137). Plan: eda_plan.md, sections 5D, 5E and 6.
"""What the books teach: the odds on 2022 to 2025-09, the candidate's three worst stretches, why sizing by volatility lost,
and two descriptive tables of the futures table. Training years only.

    DATA_LAKE_ROOT=<main checkout>/data_lake PYTHONPATH=. python <this folder>/reads.py      # after books.py

Rows marked "post hoc" in eda.md were not in the plan. Sandbox (DX136): logged, no trial.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
spec = importlib.util.spec_from_file_location("g137_books", HERE / "books.py")
bk = importlib.util.module_from_spec(spec)
sys.modules["g137_books"] = bk
spec.loader.exec_module(bk)
rc, OUT, TD = bk.rc, HERE / "results", 252
PRIOR = ROOT / "alpha_research/research/strategies/base_book_v1/prior/prior.py"
FLOW = HERE.parent / "2026-12-15_flow_features_exploration" / "flow.py"
MONTHS, SESSIONS = 45, 942  # January 2022 to September 2025
TRUE = (0.0, 0.2, 0.4, 0.6, 0.8, 1.0, 1.2)
COUNTS = (
    1,
    14,
    29,
)  # one test · the base book's 13 and this one · with G120's 16 variants
TIERS = {"documented": 0.80, "novel": 0.95}


# ------------------------------------------------------------------------------------------------ 2022 to 2025-09
def chances(f: pd.DataFrame, ew: pd.Series, curve: str, paths: int = 2000) -> dict:
    """How often 45 new months would clear the review's bars, and beat 60/40 at equal volatility, by true Sharpe ratio.

    Paths are blocks of 21 days of the training years, all books drawn together; the candidate's mean is moved so that its
    true Sharpe ratio is the chosen one. 60/40 keeps its own mean.
    """
    pr = rc.load_module(PRIOR, "base_book_prior")
    ex = f.sub(f["cash"], axis=0)
    data = np.column_stack([ex[curve], ew.reindex(f.index), ex["SPY"], ex["60/40"]])
    n, mean, sd = len(data), data[:, 0].mean(), data[:, 0].std(ddof=1)
    years = SESSIONS / TD
    need = {
        (t, k): pr.bar(years, k, level) for t, level in TIERS.items() for k in COUNTS
    }
    rng = np.random.default_rng(20261215)
    hits = {
        (s, *key, c): 0 for s in TRUE for key in need for c in ("luck", "alpha", "all")
    }
    beats = dict.fromkeys(TRUE, 0)
    for _ in range(paths):
        start = rng.integers(0, n, size=SESSIONS // 21 + 1)
        d = data[((start[:, None] + np.arange(21)) % n).ravel()[:SESSIONS]]
        y = d[:, 0] - mean
        a, se = pr.alpha_fit(y, d[:, 1:3])
        mix = pr.sharpe(d[:, 3])
        for s in TRUE:
            shift = s * sd / np.sqrt(TD)
            own = pr.sharpe(y + shift)
            alpha = (a + shift) / se >= pr.ALPHA_T
            beats[s] += own > mix
            for key, bar in need.items():
                luck = own >= max(bar, 0.3)
                hits[(s, *key, "luck")] += luck
                hits[(s, *key, "alpha")] += alpha
                hits[(s, *key, "all")] += luck and alpha
    out = {
        "bars": {f"{t}|{k}": v for (t, k), v in need.items()},
        "by_true_sharpe": {
            str(s): {
                "beats_6040": beats[s] / paths,
                **{f"{t}|{k}": hits[(s, t, k, "all")] / paths for t, k in need},
                "luck_documented_1": hits[(s, "documented", 1, "luck")] / paths,
                "alpha": hits[(s, "documented", 1, "alpha")] / paths,
            }
            for s in TRUE
        },
    }
    return out


def averaged(rows: dict, mean: float, sd: float) -> dict:
    """The chances averaged over what the true Sharpe ratio may be."""
    draws = np.random.default_rng(1).normal(mean, sd, 20000)
    grid = [float(x) for x in rows]
    names = next(iter(rows.values()))
    return {c: float(np.interp(draws, grid, [rows[x][c] for x in rows]).mean()) for c in names}  # fmt: skip


def holdout(s) -> dict:
    f = pd.read_csv(OUT / "candidate.csv.gz", index_col="date", parse_dates=True)
    s.b.locked(f)
    ew = s.ret[s.ctx.risky].mean(axis=1) - s.ctx.rf
    years = len(f) / TD
    res = {"months": MONTHS, "standard_error": float(1 / np.sqrt(years))}
    ex = f.sub(f["cash"], axis=0)
    for c in ("candidate", "candidate_out_of_year"):
        x = chances(f, ew, c)
        own = float(ex[c].mean() / ex[c].std() * np.sqrt(TD))
        x["assumed"] = {"mean": own, "sd": res["standard_error"]}
        x["averaged"] = averaged(x["by_true_sharpe"], own, res["standard_error"])
        res[c] = x
    c = float(ex["candidate_out_of_year"].corr(ex["60/40"]))
    res["gap_error"] = float(np.sqrt(2 * (1 - c) / (SESSIONS / TD)))
    res[
        "years_for"
    ] = {  # years a true Sharpe ratio of 0.58 needs to show t >= 1.96 with 80% power
        str(a): float(((1.96 + 0.8416) / a) ** 2) for a in (0.4, 0.58, 0.63)
    }
    # post hoc: the same odds if the book without more stocks (``steps``) is as good as it looks in sample
    res["if_075"] = averaged(
        res["candidate"]["by_true_sharpe"], 0.75, res["standard_error"]
    )
    return res


# ------------------------------------------------------------------------------------------------ episodes
def episodes(s) -> dict:
    """The three worst stretches of the candidate, through the event-study module: loss by holding, and its pages."""
    from alpha_research.backtests.reporting.event_study import book as eb
    from alpha_research.backtests.reporting.event_study.panels import build
    from alpha_research.backtests.reporting.event_study.render import write

    raw = bk.parts(s)
    key = json.loads((OUT / "grid.json").read_text())["picked"]
    base, k = bk.shaped(s, raw, key, True)
    x = bk.real_run(s, k * base, key.endswith("|on"), True, True, True)
    b = eb.Book(
        name="Candidate of IDEA-095 (training years, G137)",
        net=x.daily_returns,
        weights=x.weights,
        prices=s.ctx.universe,
        opens=s.ctx.open,
        cash_rate=s.ctx.rf,
        sleeves=s.sleeves,
        cash=tuple(s.ctx.cash),
        about="The picked book at its real size, all limits on. Sandbox run, not a trial.",
        run="idea095_candidate",
        made="2026-12-15",
        saved="2026-12-15",
        costs="IBKR Tiered commission + 5 bps slippage, borrowing at bills + 1.5%",
        trading="monthly rebalance, decided at the close, filled at the next open",
    )
    worst = eb.worst_stretches(b.net, 3)
    out, days = [], b.net.index
    for _, w in worst.iterrows():
        a, z = pd.Timestamp(w["peak"]), pd.Timestamp(w["trough"])
        window = eb.Window.of(b, str(a.date()), str(z.date()))
        profit = eb.profit_by_holding(b, window)
        groups = {g: float(profit[ts].iloc[-1].sum()) for g, ts in b.groups().items()}
        groups["cash and costs"] = float(profit[[*b.cash, eb.RESIDUAL]].iloc[-1].sum())
        single = profit.drop(columns=[eb.RESIDUAL, *b.cash]).iloc[-1].sort_values()
        held = b.weights.loc[a:z]
        # the steepest 30 sessions of the slide: what the daily page shows
        level = (1 + b.net.loc[a:z]).cumprod()
        span = min(30, len(level) - 1)
        drop = level / level.shift(span) - 1
        end = drop.idxmin() if drop.notna().any() else z
        start = level.index[level.index.get_loc(end) - span]
        lo = days[max(days.get_loc(start) - 3, 0)]
        hi = days[min(days.get_loc(end) + 5, len(days) - 1)]
        study = build(b, str(lo.date()), str(hi.date()))
        files = write(
            study, ROOT / "data/event_studies/idea095_candidate", pictures=False
        )  # git-ignored, 2 MB each  # fmt: skip
        out.append(
            {
                "peak": str(a.date()),
                "trough": str(z.date()),
                "regained": str(w["regained"]),
                "depth": float(w["depth %"]),
                "sessions": int(len(window.sessions) - 1),
                "by_sleeve": groups,
                "largest_losses": single.head(3).to_dict(),
                "largest_gains": single.tail(2)[::-1].to_dict(),
                "gross": [
                    float(held.drop(columns=list(b.cash)).sum(axis=1).iloc[0]),
                    float(held.drop(columns=list(b.cash)).sum(axis=1).iloc[-1]),
                ],
                "stocks": [
                    float(held[bk.STOCKS].sum(axis=1).iloc[0]),
                    float(held[bk.STOCKS].sum(axis=1).iloc[-1]),
                ],
                "steepest": [str(start.date()), str(end.date()), float(drop.min())],
                "page": files["page"].name,
                "spy": float(
                    s.ctx.universe["SPY"].loc[z] / s.ctx.universe["SPY"].loc[a] - 1
                ),
                "ief": float(
                    s.ctx.universe["IEF"].loc[z] / s.ctx.universe["IEF"].loc[a] - 1
                ),
            }
        )
    return {"worst": out}


# ------------------------------------------------------------------------------------------------ why sizing lost
def annual(x: pd.Series) -> dict:
    return {
        "mean": float(x.mean() * TD),
        "vol": float(x.std() * np.sqrt(TD)),
        "sharpe": float(x.mean() / x.std() * np.sqrt(TD)),
        "days": int(len(x)),
    }


def sizing(s) -> dict:
    """Post hoc: what stocks paid after quiet and loud months, and the same sizing on SPY alone, where the papers read it."""
    from knowledge.shared.eda.data import load_cash, load_etf_panel

    raw, ret, rf = bk.parts(s), s.ret, s.ctx.rf
    u = raw["stocks"]["uncut"]
    seen = bk.past_vol(u, ret)
    r = bk.simple(u, ret, u.index[0]).iloc[1:] - rf.reindex(ret.index)
    r = r.dropna()
    third = pd.Series(pd.qcut(seen, 3, labels=["quiet", "middle", "loud"]).astype(str), index=seen.index)  # fmt: skip
    state = third.reindex(ret.index).ffill().shift(1).reindex(r.index)
    out = {"by_state": {}, "line": [float(x) for x in seen.quantile([1 / 3, 2 / 3])]}
    for span, (a, b) in {**bk.HALVES, "2005-2021": ("2005", "2021-12-31")}.items():
        part, st = r.loc[a:b], state.loc[a:b]
        out["by_state"][span] = {g: annual(part[st == g]) for g in ("quiet", "middle", "loud")}  # fmt: skip
        out["by_state"][span]["all"] = annual(part)
    rc.record("stock sleeve by state", "month-ends split in thirds by the sleeve's 63-session volatility", "the sleeve's daily return over cash in the month after, 2005-09 to 2021", {k: v["mean"] for k, v in out["by_state"]["2005-2021"].items()})  # fmt: skip

    end = str(s.b.CLOCK.date())
    spy = load_etf_panel(["SPY"], start="1993-01-01", clock=end)["ret"]["SPY"].dropna()
    ex = spy - load_cash(spy.index, clock=end)
    v = {
        "63 sessions, equal weights": ex.rolling(63).std(),
        "half-life 20": np.sqrt((ex**2).ewm(halflife=20, min_periods=63).mean()),
    }
    last = pd.Series(spy.index, index=spy.index).groupby(spy.index.to_period("M")).max()
    spans = {"1993-2021": ("1993-06-01", end), "2005-2021": ("2005-09-01", end), "2011-2021": ("2011-01-03", end)}  # fmt: skip
    out["spy_alone"] = {}
    for label, vol in v.items():
        for pace in ("daily", "month-end"):
            size = 1 / vol
            if pace == "month-end":
                size = size.reindex(last.to_numpy()).reindex(spy.index).ffill()
            held = size.shift(1) * ex
            out["spy_alone"][f"{label}, {pace}"] = {
                k: [annual(ex.loc[a:b])["sharpe"], annual(held.loc[a:b])["sharpe"]]
                for k, (a, b) in spans.items()
            }
            rc.record(f"SPY alone, sized by {label}, {pace}", "one over the forecast, no costs", "Sharpe ratio fixed and sized, 1993 on", out["spy_alone"][f"{label}, {pace}"])  # fmt: skip

    # what each stock ETF paid, and SPY alone as the sleeve (hindsight)
    out["stock_etfs"] = {}
    for t in [*bk.STOCKS]:
        e = (ret[t] - rf).loc["2005-09-01":]
        out["stock_etfs"][t] = {h: annual(e.loc[a:b])["sharpe"] for h, (a, b) in {**bk.HALVES, "2005-2021": ("2005", end)}.items()}  # fmt: skip
    out["stock_etfs"]["sleeve"] = {h: out["by_state"][h]["all"]["sharpe"] for h in out["by_state"]}  # fmt: skip
    f = s.saved[["cash", "SPY", "60/40"]].copy()
    rest = raw["rest"]["cut"]
    out["spy_sleeve"] = {}
    for size in bk.SIZES:
        only = pd.DataFrame(0.0, index=u.index, columns=bk.STOCKS)
        only["SPY"] = size
        f["x"] = bk.run(s, bk.together(only, rest, s.ctx.risky)).net
        x = bk.one_path(s.sc, f, ["x"]).loc["x"].to_dict()
        x["2011-2021"] = bk.one_path(s.sc, f.loc["2011":], ["x"]).loc["x", "sharpe"]
        out["spy_sleeve"][f"{int(100 * size)}"] = x
        rc.record(f"SPY as the only stock ETF, {int(100 * size)}%", "hindsight: not a candidate", "Sharpe, deepest fall at 10% volatility, 2005-09 to 2021", {n: round(x[n], 4) for n in bk.FOUR})  # fmt: skip
    return out


# ------------------------------------------------------------------------------------------------ the futures table
def es_nights(s) -> dict:
    """ES: overnight against day session, by what was known the day before."""
    from knowledge.shared.eda.data import load_regimes

    t = s.tables["ES"].set_index("date")
    t = t[["overnight_return", "day_return", "rolled"]].dropna()
    names = ["low_vol", "high_vol", "equity_bear"]
    known = load_regimes(names, clock=str(s.b.CLOCK.date())).reindex(t.index).shift(1)
    cases = {"all days": pd.Series(True, index=t.index)}
    cases["VIX under 15"] = known["low_vol"] == 1
    cases["VIX 15 to 25"] = (known["low_vol"] == 0) & (known["high_vol"] == 0)
    cases["VIX over 25"] = known["high_vol"] == 1
    cases["SPY over 20% down"] = known["equity_bear"] == 1
    out = {}
    for k, on in cases.items():
        row = {"days": int(on.sum())}
        for c, tag in (("overnight_return", "night"), ("day_return", "day")):
            x = t.loc[on, c]
            row[tag] = {
                **annual(x),
                "t": float(x.mean() / x.std() * np.sqrt(len(x))),
                "total": float(x.sum()),
            }
        out[k] = row
        rc.record(f"ES nights and days, {k}", "the state known the day before", "mean log return a year, overnight and in the day session, 2010-06 to 2021", {z: row[z]["mean"] for z in ("night", "day")})  # fmt: skip
    return {
        "from": str(t.index[0].date()),
        "rolled_days": int(t["rolled"].sum()),
        "cases": out,
    }


def uso_after(s) -> dict:
    """USO over cash after a sharp three-session fall or rise, from the next open; against any day; two halves."""
    fl = rc.load_module(FLOW, "g136_flow")
    close, opens = s.ctx.universe[["USO"]], s.ctx.open[["USO"]]
    sides = {"fall": fl.fall_days(close)[0]["USO"], "rise": fl.fall_days(1 / close)[0]["USO"]}  # fmt: skip
    first = close["USO"].first_valid_index()
    spans = {"2007-2010": ("2007-01-01", "2010-12-31"), "2011-2021": ("2011-01-01", "2021-12-31")}  # fmt: skip
    spans["2007-2021"] = ("2007-01-01", "2021-12-31")
    out = {"first_price": str(first.date()), "rows": []}
    for side, on in sides.items():
        for h in (5, 10, 21):
            y = fl.traded_return(opens, s.ctx.rf, h)["USO"]
            for span, (a, b) in spans.items():
                z = y.loc[a:b].dropna()
                flag = on.reindex(z.index).fillna(False).to_numpy(bool)
                v = z.to_numpy()
                gap = v[flag].mean() - v.mean()
                same_year = z - z.groupby(z.index.year).transform("mean")
                moved = np.array([v[np.roll(flag, k)].mean() for k in range(126, len(v) - 126)])  # fmt: skip
                worlds = moved - v.mean()
                luck = (
                    float((worlds <= gap).mean())
                    if side == "fall"
                    else float((worlds >= gap).mean())
                )
                row = {
                    "side": side,
                    "sessions": h,
                    "years": span,
                    "days": int(flag.sum()),
                    "separate": fl.separate(np.flatnonzero(flag), h),
                    "after": float(v[flag].mean()),
                    "any_day": float(v.mean()),
                    "over_same_year": float(same_year.to_numpy()[flag].mean()),
                    "lost": float((v[flag] < 0).mean()),
                    "lost_any_day": float((v < 0).mean()),
                    "shifted_worlds_as_far": luck,
                }
                out["rows"].append(row)
                rc.record(f"USO after a sharp {side}, {h} sessions, {span}", "three-session move of 1.5 normal ones", "mean return over cash from the next open, and any day's", [row["after"], row["any_day"]])  # fmt: skip
    return out


# ------------------------------------------------------------------------------------------------ where the candidate's return comes from
def steps(s) -> dict:
    """Post hoc: from the recorded book to the candidate, one change at a time, all at the real size with every limit on."""
    raw, key = bk.parts(s), json.loads((OUT / "grid.json").read_text())["picked"]
    f = s.saved[["cash", "SPY", "60/40"]].copy()
    f["recorded"] = s.saved["trend"]
    own = s.ctx.base["trend"]
    r = bk.simple(own, s.ret).loc[own.index[0] :].iloc[1:]
    k = bk.TARGET / float(r.std() * np.sqrt(TD))
    runs = {
        "recorded, capital used": (k * own, False),
        "and the VIX line": (k * own, True),
    }
    base, k2 = bk.shaped(s, raw, key, True)
    runs["and 10% in stocks, no line"] = (k2 * base, False)
    runs["candidate"] = (k2 * base, True)
    out = {"factor": k, "rows": {}}
    for label, (w, line) in runs.items():
        x = bk.real_run(s, w, line, True, True, True)
        f[label] = x.daily_returns
        g = x.weights[s.ctx.risky].sum(axis=1)
        out["rows"][label] = {
            "gross": float(g.mean()),
            "stocks": float(x.weights[bk.STOCKS].sum(axis=1).mean()),
        }
    labels = ["recorded", *runs]
    seen, drawn = s.sc.score(f, labels)
    out["rows"]["recorded"] = {
        "gross": 0.494,
        "stocks": 0.054,
    }  # grid.json, the recorded run
    for c in labels:
        out["rows"][c] |= {"raw": seen[c]["raw"], "vol10": seen[c]["vol10"]}
        if c in list(runs)[:-1]:
            rc.record(f"step: {c}", "from the recorded book to the candidate, real size, every limit on", "Sharpe, deepest fall, Calmar, worst month, volatility, 2005-09 to 2021", {n: round(seen[c]["raw"][n], 4) for n in [*bk.FOUR, "vol"]})  # fmt: skip
    plain, simple_book, _, last = runs
    pairs = [(plain, "recorded"), (simple_book, plain), (last, simple_book), (simple_book, "60/40")]  # fmt: skip
    seen2, drawn2 = s.sc.score(f, ["60/40"])
    out["change"] = {}
    for a, b in pairs:
        d = s.sc.differences(seen | seen2, drawn | drawn2, [(a, b)])[a]
        out["change"][f"{a} - {b}"] = {z: d[z] for z in ("raw", "vol10")}
    out["samples"] = {n: bk.one_path(s.sc, s.sc.cut_out(f, n), labels).T.to_dict() for n in ("no_2020", "neither")}  # fmt: skip
    out["halves"] = {h: bk.one_path(s.sc, f.loc[a:b], labels).T.to_dict() for h, (a, b) in bk.HALVES.items()}  # fmt: skip
    g = f[["cash", "SPY", "60/40", "recorded", simple_book]]
    s.b.module(s.b.G120, "variants").write_gz(g.rename(columns={simple_book: "recorded_at_size_with_line"}).rename_axis("date"), OUT / "steps.csv.gz")  # fmt: skip
    # the raw line of DX93: the candidate beside SPY and cash with its beta
    from alpha_research.backtests.reporting.raw_sharpe import raw_stats

    out["raw_line"] = {}
    for c in ("candidate", "recorded"):
        ex, m = f[c] - f["cash"], f["SPY"] - f["cash"]
        beta = float(ex.cov(m) / m.var())
        out["raw_line"][c] = {
            "beta": beta,
            "book": raw_stats(f[c], f["cash"]),
            "same_beta_spy": raw_stats(f["cash"] + beta * m, f["cash"]),
        }
    # a share of the year spent borrowing, and what it costs
    g = runs_gross(s, k2 * base)
    out["borrowed"] = {"mean": float((g - 1).clip(lower=0).mean()), "cost": float((g - 1).clip(lower=0).mean() * s.ctx.spread)}  # fmt: skip
    return out


def runs_gross(s, w: pd.DataFrame) -> pd.Series:
    x = bk.real_run(s, w, True, True, True, True)
    return x.weights[s.ctx.risky].sum(axis=1)


def main() -> None:
    s = bk.load_all()
    res = {}
    for label, fn in (
        ("sizing", sizing),
        ("steps", steps),
        ("holdout", holdout),
        ("episodes", episodes),
        ("es_nights", es_nights),
        ("uso_after", uso_after),
    ):
        if len(sys.argv) > 1 and label not in sys.argv[1:]:
            continue
        res[label] = fn(s)
    path = OUT / "reads.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    path.write_text(json.dumps(rc.clean({**old, **res}), indent=1) + "\n")


if __name__ == "__main__":
    main()
