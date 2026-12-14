# 2026-12-15: created by researcher base-book-components (lead goal G136). Plan: plan.md, section 5 (committed first).
"""The rules of plan.md section 5 on the G134 bench: same book, costs and next-open fills. Training years only.

    DATA_LAKE_ROOT=<main checkout>/data_lake PYTHONPATH=. python <this folder>/books.py      # after looks.py

Writes ``results/daily.csv.gz`` (daily net returns of every row) and ``results/books.json``. No trial, no ledger row.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("g136_looks", HERE / "looks.py")
lk = importlib.util.module_from_spec(spec)
sys.modules["g136_looks"] = lk
spec.loader.exec_module(lk)
fl = lk.fl
OUT = HERE / "results"
SAVED = lk.BENCH.parent / "results" / "daily.csv.gz"
HALF = 0.5


# ------------------------------------------------------------------------------------------------ which fund, which day
def on_sessions(c, keep: np.ndarray, days: pd.DatetimeIndex) -> pd.DataFrame:
    """Session x fund, True on the case days kept."""
    out = pd.DataFrame(False, index=days, columns=fl.MAPPED)
    for f in fl.MAPPED:
        out.loc[c.days[c.at[keep & (c.fund == f)]], f] = True
    return out


def for_ten(on: pd.DataFrame) -> pd.DataFrame:
    """Out from each day kept, for ten closes: sold at the next open, bought back at the open ten sessions later."""
    return on.rolling(fl.HOLD, min_periods=1).max().astype(bool)


def sold(off: pd.DataFrame):
    def act(day):
        row = day.base.copy()
        names = off.columns[off.loc[day.date].to_numpy()]
        row[names] = 0.0
        return row

    return act


def at_half(on: pd.DataFrame, core: pd.DataFrame):
    """Half the core weight of the last month-end where ``on``; never less than the book holds anyway."""

    def act(day):
        row = day.base.copy()
        names = on.columns[on.loc[day.date].to_numpy()]
        row[names] = np.maximum(row[names], HALF * core.loc[day.date, names])
        return row

    return act


def read_again(s) -> pd.DataFrame:
    """Share of the book's own weight left: the daily score of the latest fall day since the month-end over the month-end's."""
    days = s.close.index
    month = pd.Series(np.searchsorted(s.core.index, days, side="right"), index=days)
    fall = s.on[fl.MAPPED] & (days >= s.window[0])[:, None]
    seen = s.daily[fl.MAPPED].where(fall).groupby(month).ffill()
    share = (seen / s.month_score[fl.MAPPED].where(s.month_score[fl.MAPPED] > 0)).clip(
        upper=1
    )
    return share.fillna(1.0)


def scaled(share: pd.DataFrame):
    def act(day):
        row = day.base.copy()
        row[share.columns] *= share.loc[day.date]
        return row

    return act


# ------------------------------------------------------------------------------------------------ rows
def rows(s, looks: dict) -> list[tuple[str, str, object, pd.Series, str]]:
    """(key, book, action, alarm, definition) of every row."""
    days, b = s.close.index, s.bench
    fall, out = lk.fall_cases(s), lk.out_cases(s)
    core = s.core.reindex(days, method="ffill")

    def flags(c, name):
        j, sign = fl.FEATURES.index(looks[name]["best"]), looks[name]["sign"]
        v = fl.values(s.by_fund, c)
        return (
            fl.bad_side(v, c, j, sign, fl.medians(v, c, j)),
            fl.years_left_out(s.by_fund, c)[0],
        )

    bad, bad_oy = flags(fall, "leave")
    low, low_oy = flags(out, "return")
    share = read_again(s)
    always = pd.DataFrame(False, index=days, columns=fl.MAPPED)
    always.loc[s.window] = True
    x = looks["gate"]
    side = x["sign"] * s.x["stocks"][x["best"]].to_numpy()
    _, acts = fl.same_number(
        side, s.alarm_rows, len(looks["alarms"]["1.10 line"]["list"])
    )
    gate = pd.Series(0, index=days)
    for t, _ in acts:
        gate.loc[s.window[t : t + fl.GATE_HOLD]] = 1

    def any_of(frame):
        return frame.any(axis=1).astype(int)

    res = []
    for key, keep, text in (
        (
            "leave",
            bad == 1,
            f"sell on a fall day with {looks['leave']['best']} on the bad side, ten sessions",
        ),
        (
            "leave_oy",
            bad_oy == 1,
            "the same, feature and line from the other ten years",
        ),
        (
            "every_fall",
            np.ones(len(bad), bool),
            "reference: sell on every fall day, ten sessions",
        ),
        (
            "known",
            fall.pct < 0,
            "ceiling: sell only when the next ten sessions do lose (uses the future)",
        ),
    ):
        off = for_ten(on_sessions(fall, keep, days))
        res.append((key, "trend", sold(off), any_of(off), text))
    for key, keep, text in (
        (
            "return",
            low == 0,
            f"half the core weight on an out day with {looks['return']['best']} on the good side",
        ),
        (
            "return_oy",
            low_oy == 0,
            "the same, feature and line from the other ten years",
        ),
    ):
        on = on_sessions(out, keep, days)
        res.append((key, "trend", at_half(on, core), any_of(on), text))
    res.append(
        (
            "half_always",
            "trend",
            at_half(always, core),
            any_of(always),
            "reference: never below half",
        )
    )
    res.append(
        (
            "reread",
            "trend",
            scaled(share),
            any_of(share < 1),
            "reference: the score read again on fall days",
        )
    )
    for book in ("trend", "core"):
        text = f"look 4's rule with {x['best']}, credit into IEF, 20 sessions"
        res.append(("gate", book, b.credit_to_treasuries, gate, text))
        deep = s.ctx.alarms["deep"].where(days >= s.window[0], 0)
        res.append(
            (
                "deep",
                book,
                b.credit_to_treasuries,
                deep,
                "reference: the 1.10 line of G134, from 2011",
            )
        )
    return res


def main() -> None:
    looks = json.loads((OUT / "looks.json").read_text())
    s = lk.setup()
    b, ctx = s.bench, s.ctx
    var = b.module(b.G120, "variants")
    runs = {k: b.run_row(ctx, k, None) for k in ("trend", "core")}
    saved = pd.read_csv(SAVED, index_col="date", parse_dates=True)
    b.locked(saved)
    gaps = {k: float((runs[k].net - saved[k]).abs().max()) for k in runs}
    for k in ("trend", "core"):
        row = b.run_row(ctx, k, next(r for r in b.ROWS if r.key == "deep"))
        gaps[f"deep|{k}"] = float((row.net - saved[f"deep|{k}"]).abs().max())
    if max(gaps.values()) > 1e-9:
        raise SystemExit(f"the bench is not reproduced: {gaps}")
    info = {}
    for key, book, act, alarm, text in rows(s, looks):
        ctx.alarms[key] = alarm.reindex(ctx.universe.index).fillna(0).astype(int)
        runs[f"{key}|{book}"] = b.run_row(
            ctx, book, b.Row(key, key, act, definition=text)
        )
        info[f"{key}|{book}"] = text
    f = pd.DataFrame({k: r.net for k, r in runs.items()})
    for k in info:
        f[k + "|3x"] = runs[k].net_3x
    for c in ("60/40", "SPY", "cash"):
        f[c] = saved[c]
    f = b.locked(f.loc[s.window[0] :])
    f.index.name = "date"
    var.write_gz(f, OUT / "daily.csv.gz")

    sc = b.module(b.HERE, "score")
    base = {k: k.split("|")[1] for k in info}
    pairs = list(base.items()) + [(k + "|3x", v) for k, v in base.items()]
    more = [
        ("leave_oy|trend", "every_fall|trend"),
        ("leave_oy|trend", "reread|trend"),
        ("return_oy|trend", "half_always|trend"),
    ]
    res = {
        "checks": gaps,
        "rows": info,
        "window": [str(f.index[0].date()), str(f.index[-1].date())],
        "samples": {},
    }
    for sample in ("all", "no_2020"):
        g = sc.cut_out(f, sample)
        seen, drawn = sc.score(
            g, ["trend", "core", "60/40", "SPY", *[a for a, _ in pairs]]
        )
        res["samples"][sample] = {
            "sessions": len(g),
            "curves": seen,
            "minus_book": sc.differences(seen, drawn, pairs),
            "minus_reference": {
                f"{a} - {r}": sc.differences(seen, drawn, [(a, r)])[a] for a, r in more
            },
        }
    res["fall_dates"] = {
        k: sc.fall_dates(f, k) for k in ["trend", "core", "60/40", "SPY", *info]
    }
    log = np.log1p(f[[*info, "trend", "core", "SPY"]])
    falls = lk.named_falls(s)
    res["named"] = {
        k: {
            c: float(100 * np.expm1(log[c].loc[v["high"] : v["low"]].iloc[1:].sum()))
            for c in log
        }
        for k, v in falls.items()
    }
    res["by_year"] = {
        k: {
            int(y): float(v)
            for y, v in (100 * (f[k] - f[base[k]])).groupby(f.index.year).sum().items()
        }
        for k in info
    }
    res["turnover"] = {k: float(runs[k].turnover) for k in runs}
    res["trades"] = {k: len(runs[k].trades) for k in info}
    w = {k: runs[k].weights.loc[s.window[0] :] for k in ("trend", "core")}
    held = {k: v[ctx.risky].sum(axis=1).mean() for k, v in w.items()}
    res["gross"] = {k: float(v) for k, v in held.items()}
    (OUT / "books.json").write_text(json.dumps(lk.clean(res), indent=1) + "\n")
    for k, text in info.items():
        one = res["samples"]["all"]["minus_book"][k]["vol10"]["excess"]
        none = res["samples"]["no_2020"]["minus_book"][k]["vol10"]["excess"]
        lk.record(
            f"book {k}",
            text,
            "bench 2011-2021, difference in excess return at 10% volatility",
            {
                "diff": round(one[0], 4),
                "from": round(one[1], 4),
                "to": round(one[2], 4),
                "no_2020": round(none[0], 4),
            },
        )
        print(
            f"{k:20s} {100 * one[0]:+.2f} [{100 * one[1]:+.2f}, {100 * one[2]:+.2f}] no 2020 {100 * none[0]:+.2f}  trades {res['trades'][k]}"
        )


if __name__ == "__main__":
    main()
