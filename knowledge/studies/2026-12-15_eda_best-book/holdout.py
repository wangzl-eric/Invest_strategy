# 2026-12-15: created by researcher base-book-components (lead goal G138). Plan: holdout_plan.md (a8b1796d), pushed first.
"""The top five books of G137 and the candidate on 2022-01 to 2025-09: one run, a trial (owner's word, 2026-12-15).

    PYTHONPATH=. python <this folder>/holdout.py --check     # clock 2021-12-31: must give back G137's saved curves
    PYTHONPATH=. python <this folder>/holdout.py --go        # clock 2025-09-30: the one run; refuses a second

Every constant that G137 set from the whole sample is set here from rows up to 2021-12-31 only (plan, section 2).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT, LOG, TD = HERE / "results", HERE / "sandbox_log.jsonl", 252
TRAIN, LAST, OOS = pd.Timestamp("2021-12-31"), pd.Timestamp("2025-09-30"), "2022-01-01"
IN_END = (
    TRAIN  # where the picture splits; only --dry moves it, inside the training years
)
EVENTS = ROOT / "data/event_studies/g138_candidate"
START = "2005-09-01"
FIVE = [
    "10|fixed|all|on",
    "20|fixed|all|on",
    "10|stocks|all|on",
    "10|stocks|rest|on",
    "10|book|all|on",
]
IN_ORDER = [1.0, 2.0, 3.0, 4.5, 4.5]  # the plan's ranks; 4 and 5 tie
K_CAND, LOYO = 3.660399, 0.582  # candidate.md; picked again without each year
REFS = ["recorded", "60/40", "SPY"]
TIERS = {"documented": 0.80, "novel": 0.95}
COUNTS = (1, 14, 18, 29)
RECORD = ("novel", 18)
DAILY, RESULT = OUT / "holdout_daily.csv.gz", OUT / "holdout.json"
WEIGHTS, SLEEVES = OUT / "holdout_weights.csv.gz", OUT / "holdout_sleeves.json"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


bk = _load(HERE / "books.py", "g137_books")
rc = bk.rc


# ------------------------------------------------------------------------------------------------ books, constants frozen
def setup(clock: pd.Timestamp) -> SimpleNamespace:
    b = rc.load_module(rc.BENCH, "g138_bench")
    b.CLOCK = clock  # the bench's only clock; everything it loads is cut there
    ctx = b.load()
    ret = ctx.universe.ffill().pct_change(fill_method=None)
    return SimpleNamespace(b=b, ctx=ctx, ret=ret)


def parts(s) -> dict:
    """``books.parts`` with its averages taken on rows to 2021-12-31."""
    from dataclasses import replace

    from alpha_research.backtests.runners.allocator_book import trend_gate
    from alpha_research.backtests.strategies.manifest import load_manifest
    from alpha_research.portfolio import allocator as al

    ctx = s.ctx
    p = load_manifest(s.b.module(s.b.G120, "variants").MANIFEST).params
    s.sleeves = p["sleeves"]
    px = ctx.universe.drop(columns=ctx.cash)
    sleeves = {
        n: al.inverse_vol_sleeve(px, t, int(p["vol_window"]))
        for n, t in p["sleeves"].items()
    }
    gate = trend_gate(
        px[sorted({t for ts in p["sleeves"].values() for t in ts})], None, p["gate"]
    )
    limits = replace(
        al.AllocatorLimits.from_factory_config(vol_target=None), drawdown_tiers=()
    )
    start = ctx.base["trend"].index[0]
    book = {}
    for k, cond in (("cut", gate), ("uncut", None)):
        res = al.allocate(
            sleeves,
            ctx.universe,
            ctx.rebal,
            limits,
            cov_window=int(p["cov_window"]),
            max_weight=float(p["max_weight"]),
            conditioner=cond,
            cash_instruments=ctx.cash,
            rules=ctx.rules,
            start=start,
            short_history="leave_out",
        )
        book[k] = res.weights[ctx.risky].dropna(how="all").fillna(0.0)
    rest = {k: w.drop(columns=bk.STOCKS) for k, w in book.items()}
    u = sleeves["equity"].reindex(rest["cut"].index)
    cut = (u * gate[bk.STOCKS].reindex(u.index)).fillna(0.0)
    mean = lambda x: float(x.loc[:TRAIN].sum(axis=1).mean())  # noqa: E731
    ratio = mean(rest["cut"]) / mean(rest["uncut"])
    return {
        "rest_full": rest["uncut"].copy(),
        "rest": {"cut": rest["cut"], "uncut": rest["uncut"] * ratio},
        "stocks": {"uncut": u, "cut": cut / mean(cut)},
        "scale": {"rest": ratio, "stocks": mean(cut)},
    }


def stock_legs(s, raw: dict, size: float, sizing: str, trend: str):
    u = raw["stocks"]["uncut"]
    held = size * raw["stocks"]["cut" if trend == "all" else "uncut"]
    before = size * u / (raw["scale"]["stocks"] if trend == "all" else 1.0)
    if sizing == "stocks":
        by = 1 / bk.past_vol(u, s.ret)
        plain = bk.simple(held, s.ret, last=TRAIN)
        moved = bk.simple(held.mul(by, axis=0), s.ret, last=TRAIN)
        by *= plain.std() / moved.std()
        before, held = before.mul(by, axis=0), held.mul(by, axis=0)
    return before, held


def sized(
    weights: pd.DataFrame, forecast: pd.Series, ret: pd.DataFrame
) -> pd.DataFrame:
    w = weights.div(forecast.reindex(weights.index), axis=0)
    return w * (
        bk.simple(weights, ret, last=TRAIN).std() / bk.simple(w, ret, last=TRAIN).std()
    )


def grid_book(s, raw: dict, key: str) -> pd.Series:
    """One of G137's 54 as in its grid: no limits, the line as an action, daily net returns."""
    size, sizing, trend, line = key.split("|")
    rest = raw["rest"]["uncut" if trend == "none" else "cut"]
    base = bk.together(
        stock_legs(s, raw, int(size) / 100, sizing, trend)[1], rest, s.ctx.risky
    )
    if sizing == "book":
        base = sized(base, bk.past_vol(base, s.ret), s.ret)
    return bk.run(s, base, line == "on").net


def candidate(s, raw: dict, mult: float = 1.0):
    """candidate.md at its real size: K fixed, 40% of the risk, 25% per ETF, 1.5 times, tiers, VIX line."""
    before, held = stock_legs(s, raw, 0.10, "fixed", "all")
    full = raw["rest_full"]
    f = {
        d: bk.shrink_to_share(before.loc[d], full.loc[d], s.ret, d) for d in held.index
    }
    held = held.mul(pd.Series(f), axis=0)
    base = bk.together(held, raw["rest"]["cut"], s.ctx.risky)
    r = bk.simple(base, s.ret).loc[base.index[0] :].iloc[1:].loc[:TRAIN]
    k = bk.TARGET / float(
        r.std() * np.sqrt(TD)
    )  # books.shaped on the training rows: 3.660399 to 7 digits
    if abs(k - K_CAND) > 5e-7:
        raise SystemExit(f"K is {k}, not the frozen {K_CAND}")
    return bk.real_run(s, k * base, True, True, True, True, mult)


def references(s) -> pd.DataFrame:
    from alpha_research.review.engine import run_weights_backtest

    ctx = s.ctx
    rec = s.b.run_row(ctx, "trend", None).net
    out = pd.DataFrame({"recorded": rec})
    first = ctx.universe.index[ctx.universe.index.get_loc(rec.index[0]) - 1]
    for name, mix, dates in (
        ("60/40", {"SPY": 0.6, "IEF": 0.4}, ctx.rebal[ctx.rebal >= first]),
        ("SPY", {"SPY": 1.0}, pd.DatetimeIndex([first])),
    ):
        t = pd.DataFrame(mix, index=dates).reindex(ctx.universe.index)
        kw = {**ctx.engine_kw(1.0), "open_prices": ctx.open[list(mix)]}
        out[name] = run_weights_backtest(t, ctx.universe[list(mix)], **kw).daily_returns
    out["cash"] = ctx.rf.reindex(out.index)
    return out


def build(clock: pd.Timestamp) -> tuple[SimpleNamespace, pd.DataFrame, dict]:
    s = setup(clock)
    raw = parts(s)
    f = references(s)
    for key in FIVE:
        f[key] = grid_book(s, raw, key)
    x = candidate(s, raw)
    f["candidate"] = x.daily_returns
    f["candidate_3x"] = candidate(s, raw, 3.0).daily_returns
    f = f.loc[START:clock]
    f.index.name = "date"
    if f.isna().any().any() or f.index.max() > clock:
        raise SystemExit("a curve has a hole or a row after the clock")
    return s, f, {"run": x, "scale": raw["scale"]}


# ------------------------------------------------------------------------------------------------ numbers
def stats(r: pd.Series, cash: pd.Series, k: float = 1.0) -> dict:
    ex = (r - cash) * k
    total = cash + ex
    level = (1 + total).cumprod()
    dd = float((level / np.maximum(level.cummax(), 1.0) - 1).min())
    month = (1 + total).groupby(total.index.to_period("M")).prod() - 1
    a = float(ex.mean() * TD)
    return {
        "sharpe": float(ex.mean() / ex.std() * np.sqrt(TD)),
        "excess": a,
        "vol": float(ex.std() * np.sqrt(TD)),
        "max_dd": dd,
        "calmar": a / -dd if dd < 0 else float("nan"),
        "worst_month": float(month.min()),
    }


def at_dd10(r: pd.Series, cash: pd.Series) -> float:
    """Return a year over cash once the curve is scaled so that its deepest fall is 10%."""
    lo, hi = 0.0, 20.0
    for _ in range(60):
        k = (lo + hi) / 2
        lo, hi = (k, hi) if stats(r, cash, k)["max_dd"] > -0.10 else (lo, k)
    return stats(r, cash, lo)["excess"]


def factors() -> dict:
    grid = json.loads((OUT / "grid.json").read_text())
    cand = json.loads((OUT / "candidate.json").read_text())
    k = {c: grid["numbers"][c]["vol10"]["k"] for c in FIVE + REFS}
    k["candidate"] = cand["numbers"]["candidate"]["vol10"]["k"]
    return k


def spans(f: pd.DataFrame) -> dict:
    return {"in": f.loc[:IN_END], "out": f.loc[OOS:]}


def mean_rank(numbers: dict) -> pd.Series:
    t = pd.DataFrame(
        {
            c: {n: numbers[c][n] for n in ("sharpe", "max_dd", "calmar", "worst_month")}
            for c in numbers
        }
    ).T
    return t.rank(ascending=False).mean(axis=1)


def read(s, f: pd.DataFrame, extra: dict) -> dict:
    pr = _load(
        ROOT / "alpha_research/research/strategies/base_book_v1/prior/prior.py",
        "g138_prior",
    )
    k = factors()
    books = ["candidate", *FIVE, *REFS]
    res: dict = {
        "window": [str(f.index[0].date()), str(f.index[-1].date())],
        "factors": k,
        "frozen_scale": extra["scale"],
    }
    res["numbers"] = {}
    for side, g in spans(f).items():
        res["numbers"][side] = {
            c: {
                "raw": stats(g[c], g["cash"]),
                "vol10": stats(g[c], g["cash"], k[c]),
                "dd10_excess": at_dd10(g[c], g["cash"]),
            }
            for c in books
        }
    o, i = spans(f)["out"], spans(f)["in"]
    t_out, t_in = len(o) / TD, len(i) / TD
    se_out = 1 / np.sqrt(t_out)
    S = lambda side, c: res["numbers"][side][c]["raw"]["sharpe"]  # noqa: E731
    sym = {
        "standard_error_out": se_out,
        "standard_error_in": 1 / np.sqrt(t_in),
        "years_out": t_out,
    }
    sym["a"] = {}
    for ref in ("60/40", "recorded"):
        ex = lambda g, c: g[c] - g["cash"]  # noqa: E731
        rho_o, rho_i = ex(o, "candidate").corr(ex(o, ref)), ex(i, "candidate").corr(
            ex(i, ref)
        )
        d = (S("out", "candidate") - S("in", "candidate")) - (
            S("out", ref) - S("in", ref)
        )
        se = float(np.sqrt(2 * (1 - rho_o) / t_out + 2 * (1 - rho_i) / t_in))
        sym["a"][ref] = {
            "difference": d,
            "standard_error": se,
            "rho_out": rho_o,
            "rho_in": rho_i,
            "symptom": bool(d < -1.96 * se),
        }
    out_rank = mean_rank({c: res["numbers"]["out"][c]["vol10"] for c in FIVE})
    sym["b"] = {
        "out_mean_rank": out_rank.to_dict(),
        "spearman": float(
            pd.Series(IN_ORDER, index=FIVE).corr(out_rank.rank(), method="spearman")
        ),
    }
    sym["c"] = {
        "line": LOYO - se_out,
        "out": S("out", "candidate"),
        "symptom": bool(S("out", "candidate") < LOYO - se_out),
    }
    a_hit = any(x["symptom"] for x in sym["a"].values())
    sym["reading"] = (
        "symptom"
        if a_hit or sym["c"]["symptom"]
        else "no symptom"
        if S("out", "candidate") >= LOYO
        else "cannot tell"
    )
    res["symptoms"] = sym
    # the verdict of record: G137's written pass rule (plan, section 5)
    y = (o["candidate"] - o["cash"]).to_numpy()
    ew = (s.ret[s.ctx.risky].mean(axis=1) - s.ctx.rf).reindex(o.index).to_numpy()
    X = np.column_stack([ew, (o["SPY"] - o["cash"]).to_numpy()])
    a, se = pr.alpha_fit(y, X)
    sharpe = S("out", "candidate")
    verdict = {"alpha_a_year": a * TD, "alpha_t": a / se, "sharpe": sharpe, "bars": {}}
    for tier, level in TIERS.items():
        for n in COUNTS:
            bar = max(pr.bar(t_out, n, level), 0.30)
            verdict["bars"][f"{tier}|{n}"] = {
                "bar": bar,
                "pass": bool(sharpe >= bar and a / se >= 1.96),
            }
    verdict["of_record"] = {
        "tier": RECORD[0],
        "tests": RECORD[1],
        **verdict["bars"][f"{RECORD[0]}|{RECORD[1]}"],
    }
    verdict["cost_3x_sharpe"] = stats(o["candidate_3x"], o["cash"])["sharpe"]
    res["verdict"] = verdict
    c10, m10 = (
        res["numbers"]["out"]["candidate"]["vol10"],
        res["numbers"]["out"]["60/40"]["vol10"],
    )
    res["against_6040_out"] = {
        n: c10[n] - m10[n]
        for n in ("sharpe", "excess", "max_dd", "calmar", "worst_month")
    }
    res["worst_out"] = episode(s, f, extra["run"])
    return res


def episode(s, f: pd.DataFrame, x) -> dict:
    """The candidate's worst stretch from 2022 on: loss by holding, and the event-study page (git-ignored)."""
    from alpha_research.backtests.reporting.event_study import book as eb
    from alpha_research.backtests.reporting.event_study.panels import build as panels
    from alpha_research.backtests.reporting.event_study.render import write

    b = eb.Book(
        name="Candidate of IDEA-095 on 2022 to 2025-09 (G138, holdout trial)",
        net=x.daily_returns.loc[START:],
        weights=x.weights.loc[START:],
        prices=s.ctx.universe,
        opens=s.ctx.open,
        cash_rate=s.ctx.rf,
        sleeves=s.sleeves,
        cash=tuple(s.ctx.cash),
        about="The candidate of candidate.md at its real size. One run on the holdout years, a trial.",
        run="g138_candidate",
        made="2026-12-15",
        saved="2026-12-15",
        costs="IBKR Tiered commission + 5 bps slippage, borrowing at bills + 1.5%",
        trading="monthly rebalance, decided at the close, filled at the next open",
    )
    w = eb.worst_stretches(b.net.loc[OOS:], 1).iloc[0]
    a, z = pd.Timestamp(w["peak"]), pd.Timestamp(w["trough"])
    window = eb.Window.of(b, str(a.date()), str(z.date()))
    profit = eb.profit_by_holding(b, window)
    groups = {g: float(profit[ts].iloc[-1].sum()) for g, ts in b.groups().items()}
    groups["cash and costs"] = float(profit[[*b.cash, eb.RESIDUAL]].iloc[-1].sum())
    single = profit.drop(columns=[eb.RESIDUAL, *b.cash]).iloc[-1].sort_values()
    held = b.weights.loc[a:z]
    days = s.ctx.universe.index
    lo, hi = (
        days[max(days.get_loc(a) - 3, 0)],
        days[min(days.get_loc(z) + 5, len(days) - 1)],
    )
    page = write(
        panels(b, str(lo.date()), str(hi.date())),
        EVENTS,
        pictures=False,
    )
    return {
        "peak": str(a.date()),
        "trough": str(z.date()),
        "regained": str(w["regained"]),
        "depth": float(w["depth %"]),
        "sessions": int(len(window.sessions) - 1),
        "by_sleeve": groups,
        "largest_losses": single.head(4).to_dict(),
        "largest_gains": single.tail(2)[::-1].to_dict(),
        "stocks": [
            float(held[bk.STOCKS].sum(axis=1).iloc[0]),
            float(held[bk.STOCKS].sum(axis=1).iloc[-1]),
        ],
        "gross": [
            float(held.drop(columns=list(b.cash)).sum(axis=1).iloc[0]),
            float(held.drop(columns=list(b.cash)).sum(axis=1).iloc[-1]),
        ],
        "spy": float(s.ctx.universe["SPY"].loc[z] / s.ctx.universe["SPY"].loc[a] - 1),
        "ief": float(s.ctx.universe["IEF"].loc[z] / s.ctx.universe["IEF"].loc[a] - 1),
        "page": page["page"].name,
    }


# ------------------------------------------------------------------------------------------------ main
def check() -> None:
    """Clock 2021-12-31: the frozen constants equal G137's, so its saved curves must come back."""
    _, f, _ = build(TRAIN)
    bench = pd.read_csv(
        rc.BENCH.parent / "results" / "daily.csv.gz", index_col="date", parse_dates=True
    )
    daily = pd.read_csv(OUT / "daily.csv.gz", index_col="date", parse_dates=True)
    cand = pd.read_csv(OUT / "candidate.csv.gz", index_col="date", parse_dates=True)
    pairs = {
        "cash": bench["cash"],
        "recorded": bench["trend"],
        "60/40": bench["60/40"],
        "SPY": bench["SPY"],
        "10|fixed|all|on": daily["10|fixed|all|on"],
        "candidate": cand["candidate"],
    }
    # the saved files keep 8 significant digits (%.8g): a day passes when it is within half its last stored digit
    gaps, over = {}, {}
    for c, v in pairs.items():
        gap = (f[c].reindex(v.index) - v).abs()
        unit = 10.0 ** (np.floor(np.log10(v.abs().where(v != 0, 1e-12))) - 7)
        gaps[c] = float(gap.max())
        over[c] = int((gap > unit / 2 + 1e-15).sum())
    print("days over half the last stored digit", over)
    holes = {c: int(f[c].reindex(v.index).isna().sum()) for c, v in pairs.items()}
    print("holes", holes, "rows", len(f), f.index[0].date(), f.index[-1].date())
    if any(holes.values()):
        raise SystemExit("a day of G137 is missing: no run")
    print(json.dumps(gaps, indent=1))
    if any(over.values()):
        raise SystemExit("the train-only pass does not give back G137's curves: no run")
    print("check passed")


def go() -> None:
    if DAILY.exists() or RESULT.exists():
        raise SystemExit("the holdout was run already; it is never run twice")
    s, f, extra = build(LAST)
    var = s.b.module(s.b.G120, "variants")
    var.write_gz(
        f, DAILY
    )  # saved first: if anything below stops, the run is not repeated
    res = read(s, f, extra)
    res["run_at"] = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")
    RESULT.write_text(json.dumps(rc.clean(res), indent=1) + "\n")
    v, c = res["verdict"]["of_record"], res["numbers"]
    line = {
        "time": datetime.now().astimezone().isoformat(timespec="seconds"),
        "run": "G138 holdout trial: the top five of G137 and the candidate, one run",
        "changed": "nothing; plan holdout_plan.md (a8b1796d)",
        "read": "2022-01-03 to 2025-09-30, the holdout; a trial",
        "data_to": str(LAST.date()),
        "kind": "holdout trial",
        "number": rc.clean(
            {
                "candidate_sharpe_out": c["out"]["candidate"]["raw"]["sharpe"],
                "candidate_sharpe_in": c["in"]["candidate"]["raw"]["sharpe"],
                "verdict": "PASS" if v["pass"] else "FAIL",
                "reading": res["symptoms"]["reading"],
            }
        ),
    }
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(line, ensure_ascii=False) + "\n")
    print(json.dumps({"of_record": v, "reading": res["symptoms"]["reading"]}, indent=1))


def stored_gap(new: pd.Series, saved: pd.Series) -> tuple[float, int, int]:
    """Largest gap, days over half the last stored digit (%.8g), and days missing."""
    got = new.reindex(saved.index)
    gap = (got - saved).abs()
    unit = 10.0 ** (np.floor(np.log10(saved.abs().where(saved != 0, 1e-12))) - 7)
    return float(gap.max()), int((gap > unit / 2 + 1e-15).sum()), int(got.isna().sum())


def export_weights() -> None:
    """A re-read of the recorded run, for the page: the candidate's holdings each day, 2005-09 to 2025-09-30.

    Same frozen code and data path as ``go``; no parameter touched, nothing after 2025-09-30. Saved only if the rebuilt daily
    returns equal the saved ``candidate`` column at its stored digits. Not a look, not a trial: no number of the run changes.
    """
    if not DAILY.exists() or not RESULT.exists():
        raise SystemExit("no recorded run to re-read")
    if WEIGHTS.exists():
        raise SystemExit("the positions were exported already")
    s = setup(LAST)
    x = candidate(s, parts(s))
    saved = pd.read_csv(DAILY, index_col=0, parse_dates=True)["candidate"]
    gap, over, holes = stored_gap(x.daily_returns, saved)
    print(
        json.dumps(
            {
                "largest_gap": gap,
                "days_over_stored_digit": over,
                "days_missing": holes,
                "days": len(saved),
            }
        )
    )
    if over or holes:
        raise SystemExit(
            "the re-read does not give back the recorded returns: nothing saved"
        )
    w = x.weights.loc[START:LAST]
    w.index.name = "date"
    if w.index.max() > LAST or w.index.min() != saved.index.min():
        raise SystemExit("the positions do not span the run")
    s.b.module(s.b.G120, "variants").write_gz(w, WEIGHTS)
    SLEEVES.write_text(
        json.dumps({"sleeves": s.sleeves, "cash": list(s.ctx.cash)}, indent=1) + "\n"
    )
    line = {
        "time": datetime.now().astimezone().isoformat(timespec="seconds"),
        "run": "G138 re-read: the candidate's daily positions of the recorded holdout run, for the page",
        "changed": "nothing; same code and data path as the run; returns match the saved column at its stored digits",
        "read": "2005-09-01 to 2025-09-30, positions only; a re-read, not a look, not a trial",
        "data_to": str(LAST.date()),
        "kind": "re-read",
        "number": rc.clean(
            {"largest_gap": gap, "days_over_stored_digit": over, "days": len(saved)}
        ),
    }
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(line, ensure_ascii=False) + "\n")


def dry(folder: Path) -> None:
    """Every step of the reading on the training years only: split at 2018, nothing logged, files to ``folder``."""
    global IN_END, OOS, DAILY, RESULT, EVENTS
    IN_END, OOS = pd.Timestamp("2017-12-31"), "2018-01-01"
    DAILY, RESULT, EVENTS = (
        folder / "holdout_daily.csv.gz",
        folder / "holdout.json",
        folder / "events",
    )
    s, f, extra = build(TRAIN)
    s.b.module(s.b.G120, "variants").write_gz(f, DAILY)
    res = read(s, f, extra)
    res["run_at"] = "dry"
    RESULT.write_text(json.dumps(rc.clean(res), indent=1) + "\n")
    print(
        json.dumps(
            {"of_record": res["verdict"]["of_record"], "symptoms": res["symptoms"]},
            indent=1,
        )
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--go", action="store_true")
    ap.add_argument(
        "--weights",
        action="store_true",
        help="re-read the recorded run: the candidate's positions",
    )
    ap.add_argument(
        "--dry",
        type=Path,
        help="a folder outside the study: the reading on training years only",
    )
    args = ap.parse_args()
    if args.dry:
        dry(args.dry)
        raise SystemExit
    if args.weights:
        export_weights()
        raise SystemExit
    check() if args.check else go() if args.go else ap.print_help()
