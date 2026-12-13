# 2026-12-13: researcher etf-pairs-rv, goal G131 (IDEA-093)
"""Step 4 of the plan: the looks P7-1 (the owner's pair) and P7-2 (the five signs), §4, §5.8 and §5.9.

Written and tested on made-up data before any return after an alarm was read. It runs only on the lead's word:

    python liq_looks.py "<the lead's words, with the date>"

One look is one ledger row (`run_look`, data to 2021-12-31, run once). It has three readings, and the conclusion uses
the weakest: the recorded t, the squeezes caught in time against the same alarms on random dates, and the mean payoff
of stepping out after three times the measured cost. All three leave out the two squeezes known day by day before the
plan; the numbers with them are shown beside. The tree model has no look: it failed its controls (controls.md).

Choices the plan left open, fixed here before the run:
- an alarm belongs to a known squeeze when any session it is out lies in that squeeze's dates;
- an alarm still on at the end of 2021 is valued at the last open of 2021;
- the cost is charged on the weights held at the close of the alarm and of the buy-back.
- the recorded books are read on the 17 ETFs of the mix; their small CPER position is left out (plan §5.1).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import liq_rules as sq  # noqa: E402

PLAN = HERE / "eda_plan.md"
KNOWN = [("2008-09-02", "2008-12-31"), ("2020-02-20", "2020-05-29")]  # plan §4
LOOKS = {"P7-1": "pair", "P7-2": "five"}
HARD = 3.0  # times the measured cost, plan §5.9
LINE = 0.10
YEAR = 252


# --------------------------------------------------------------------------------- returns a gate can trade
def open_to_open(
    ret: pd.DataFrame, open_: pd.DataFrame, close: pd.DataFrame, cash: pd.Series
) -> pd.DataFrame:
    """Row s: return over cash from the open of session s to the open of the next one, dividends included."""
    day = close / open_ - 1
    night = (1 + ret) / (1 + day) - 1
    return ((1 + day) * (1 + night.shift(-1)) - 1).sub(cash.shift(-1), axis=0)


def held(weights: pd.DataFrame, moves: pd.DataFrame) -> pd.Series:
    """Return of a book whose weights are decided at each close and traded at the next open. Row s as in ``moves``."""
    w = weights.reindex(moves.index)
    r = (w.shift(1) * moves[w.columns]).sum(axis=1, min_count=1)
    return r.where(w.shift(1).notna().any(axis=1))


def known_rows(days: pd.DatetimeIndex) -> np.ndarray:
    """Sessions inside the two squeezes known before the plan."""
    return np.any([(days >= a) & (days <= b) for a, b in KNOWN], axis=0)


# --------------------------------------------------------------------------------- one payoff per alarm
def payoffs(
    out: pd.Series,
    book: pd.Series,
    weights: pd.DataFrame,
    cost_bp: pd.Series,
    times: float = HARD,
) -> pd.DataFrame:
    """Stepping out of ``book`` at each alarm: minus what it earned over cash from the next open after the alarm to the
    next open after the buy-back, less two one-way trades in everything held. Alarms before the book exists are left
    out."""
    days = out.index
    r = book.reindex(days)
    w = weights.reindex(days).fillna(0.0)
    c = cost_bp.reindex(w.columns).fillna(0.0) * times / 1e4
    trade = (w.abs() * c).sum(axis=1).to_numpy()
    known = known_rows(days)
    rows = []
    for s in sq.spells(out).itertuples():
        back = s.off if s.off >= 0 else len(days) - 2
        path = r.iloc[s.on + 1 : back + 1]
        if not len(path) or path.isna().any():
            continue
        missed = float((1 + path).prod() - 1)
        cost = float(trade[s.on] + trade[back])
        rows.append(
            dict(
                on=days[s.on],
                back=days[back],
                sessions=s.sessions,
                missed=missed,
                cost=cost,
                payoff=-missed - cost,
                known=bool(known[s.on : back].any()),
            )
        )
    return pd.DataFrame(
        rows, columns=["on", "back", "sessions", "missed", "cost", "payoff", "known"]
    )


def insurance(p: pd.DataFrame, days: pd.DatetimeIndex) -> dict[str, float]:
    """Premium (yearly result of stepping out, outside the known squeezes), payout (mean gain in the known squeezes the
    book lived through) and the years between squeezes at which the gate costs what it saves. ``days``: the book's.
    """
    years = float((~known_rows(days)).sum()) / YEAR
    premium = float(p.loc[~p["known"], "payoff"].sum()) / years
    gains = [
        p.loc[p["known"] & (p["on"] <= b) & (p["back"] >= a), "payoff"].sum()
        for a, b in KNOWN
        if days[0] <= pd.Timestamp(a)
    ]
    payout = float(np.mean(gains))
    if premium >= 0:
        even = float("inf") if payout > 0 else 0.0
    else:
        even = max(payout, 0.0) / -premium
    return {
        "premium_a_year": premium,
        "payout": payout,
        "break_even_years": even,
        "mean_payoff_outside": float(p.loc[~p["known"], "payoff"].mean()),
        "share_that_paid_outside": float((p.loc[~p["known"], "payoff"] > 0).mean()),
        "alarms_outside": int((~p["known"]).sum()),
        "mean_payoff_all": float(p["payoff"].mean()),
    }


# --------------------------------------------------------------------------------- squeezes caught in time
def catches(out: pd.Series, falls: list, runs: int = 2000) -> dict[str, object]:
    """Alarms in time, late and false; squeezes caught against the same alarms on random dates, with and without the two
    known squeezes."""
    known = known_rows(out.index)
    other = [f for f in falls if not known[f.first]]
    res = {}
    for name, some in (("outside", other), ("all", list(falls))):
        hit = int(sq.caught(out.to_numpy(bool), some).sum()) if some else 0
        rest = sq.shifted_counts(out.to_numpy(bool), some, runs=runs)
        res[name] = {
            "squeezes": len(some),
            "caught": hit,
            "by_luck": float(rest.mean()),
            "p": float((rest >= hit).mean()) if hit else 1.0,
        }
    j = sq.judge(out, falls)
    years = len(out) / YEAR
    lead = [int(falls[r.squeeze].low - r.on) for r in j.itertuples() if r.squeeze >= 0]
    res["alarms"] = {
        k: int((j["kind"] == k).sum()) for k in ("in time", "late", "false")
    }
    res["false_a_year"] = float((j["kind"] == "false").sum() / years)
    res["sessions_from_alarm_to_low"] = lead
    return res


def word(slope: float, p: float, c: dict, mean_payoff: float) -> str:
    """The plan's words (§4), read outside the two known squeezes."""
    o = c["outside"]
    if slope <= 0 or o["caught"] <= o["by_luck"]:
        return "refuted"
    if p <= LINE and o["p"] <= LINE and mean_payoff > 0:
        return "holds"
    return "undecided"


# --------------------------------------------------------------------------------- the run
def score(out: pd.Series, without_known: bool = True) -> pd.Series:
    """−1 while the gate is out, 0 while it is in; missing inside the two known squeezes."""
    s = -out.astype(float)
    return s.mask(known_rows(out.index)) if without_known else s


def main(words: str) -> None:
    import checks as ck

    from alpha_research.backtests.costs.screen_costs import etf_costs
    from knowledge.shared.eda.predictive import (
        Look,
        declared_looks,
        run_look,
        statistic,
    )

    ctx = ck.build_context()
    b, win = ctx.bars, ctx.win
    moves = open_to_open(
        b.panel["ret"][sq.UNIVERSE], b.panel["open"][sq.UNIVERSE], b.panel["close"][sq.UNIVERSE], b.cash
    )  # fmt: skip
    held_books = {"mix": sq.mix_weights(b.ex[sq.UNIVERSE], sq.SLEEVES)}
    for k, v in ck.books(ctx).items():
        held_books[k] = v.weights[[c for c in v.weights.columns if c in moves.columns]]
    names = sorted({c for w in held_books.values() for c in w.columns})
    cost = pd.Series(
        etf_costs(names, capital=100_000, floor_bps=2.0, missing_bps=5.0)[0]
    )
    books = {k: held(w, moves).loc[win[0] :] for k, w in held_books.items()}
    falls = ck.falls(ctx)

    res: dict[str, object] = {
        "lead": words,
        "data_to": str(win[-1].date()),
        "gates": {},
    }
    for gate in (
        "pair",
        "five",
        "vix",
    ):  # the VIX curve alone is a reference, not a look
        out = ctx.gates[gate].astype(bool)
        c = catches(out, falls)
        p = {k: payoffs(out, books[k], held_books[k], cost) for k in books}
        res["gates"][gate] = {
            "label": c,
            "books": {k: insurance(v, books[k].dropna().index) for k, v in p.items() if len(v)},
            "alarms": json.loads(
                p["mix"].assign(on=p["mix"]["on"].dt.strftime("%Y-%m-%d"), back=p["mix"]["back"].dt.strftime("%Y-%m-%d"))
                .round(5).to_json(orient="records")
            ),
        }  # fmt: skip
    declared = declared_looks(PLAN)
    r = books["mix"].to_frame("mix")
    for look_id, gate in LOOKS.items():
        out = ctx.gates[gate].astype(bool)
        look = Look(
            ck.CARD,
            look_id,
            "defensive_vol",
            "novel",
            1,
            declared[look_id],
            "time_series",
        )
        rec = run_look(look, score(out).to_frame("mix"), r, plan_path=PLAN)
        full = statistic(look, score(out, False).to_frame("mix"), r)
        g = res["gates"][gate]
        g["recorded"] = {k: rec[k] for k in ("slope", "t", "p_value", "n", "ledger_id")}
        g["with_the_known"] = {k: full[k] for k in ("slope", "t", "n")}
        g["word"] = word(
            rec["slope"], rec["p_value"], g["label"], g["books"]["mix"]["mean_payoff_outside"]
        )  # fmt: skip
    (HERE / "data" / "looks.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1)[:6000])


if __name__ == "__main__":
    if len(sys.argv) != 2 or len(sys.argv[1]) < 10:
        sys.exit(
            "Step 4 needs the lead's word (plan, stop 2). Usage: python liq_looks.py \"<the lead's words, date>\""
        )
    main(sys.argv[1])
