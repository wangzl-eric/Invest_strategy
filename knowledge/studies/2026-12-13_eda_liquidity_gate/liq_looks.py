# 2026-12-13: researcher etf-pairs-rv, goal G131 (IDEA-093)
"""Step 4 of the plan: the looks P7-1 (the owner's pair) and P7-2 (the five signs), §4, §5.8 and §5.9.

Written and tested on made-up data before any return after an alarm was read. It runs only on the lead's word:

    python liq_looks.py "<the lead's words, with the date>"     # once: two ledger rows (done 2026-12-13, rows 57 and 58)
    python liq_looks.py show                                     # the same tables again, nothing recorded
    python liq_looks.py split                                    # added after the looks: what each timely exit kept

One look is one ledger row (`run_look`, data to 2021-12-31, run once). It has three readings, and the conclusion uses
the weakest: the recorded t, the squeezes caught in time against the same alarms on random dates, and the mean payoff
of stepping out after three times the measured cost. All three leave out the two squeezes known day by day before the
plan; the numbers with them are shown beside. The tree model has no look: it failed its controls (controls.md).

Choices the plan left open, fixed here before the run:
- an alarm belongs to a known squeeze when any session it is out lies in that squeeze's dates;
- an alarm still on at the end of 2021 is valued at the last open of 2021;
- the cost is charged on the weights held at the close of the alarm and of the buy-back.
- the recorded books are read on the 17 ETFs of the mix; their small CPER position is left out (plan §5.1);
- the best gate (§6) is chosen on the squeezes outside the two known ones, like the three readings, and its break-even
  is the mix's. The recorded books stand beside it.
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


def per_alarm(
    out: pd.Series,
    falls: list,
    books: dict[str, pd.Series],
    weights: dict[str, pd.DataFrame],
    cost: pd.Series,
) -> list[dict]:
    """One row per alarm: in time, late or false (§5.8), the squeeze it met, and what stepping out of each book paid.

    ``missed`` is what the book earned over cash while the gate was out; payoffs are after three times the cost, the
    mix's also after the cost itself. A book that did not exist yet has no number."""
    days = out.index
    three = {k: payoffs(out, books[k], weights[k], cost).set_index("on") for k in books}
    one = payoffs(out, books["mix"], weights["mix"], cost, times=1.0).set_index("on")
    rows = []
    for a in sq.judge(out, falls).itertuples():
        d = days[a.on]
        if d not in one.index:
            continue
        row = {
            "on": str(d.date()),
            "back": str(one.loc[d, "back"].date()),
            "sessions": int(a.sessions),
            "kind": a.kind,
            "squeeze": str(days[falls[a.squeeze].first].date()) if a.squeeze >= 0 else None,
            "known": bool(one.loc[d, "known"]),
            "mix_missed": float(one.loc[d, "missed"]),
            "mix_after_cost": float(one.loc[d, "payoff"]),
        }  # fmt: skip
        for k, v in three.items():
            row[f"{k}_after_3x_cost"] = (
                float(v.loc[d, "payoff"]) if d in v.index else None
            )
        rows.append(row)
    return rows


def kept(out: pd.Series, falls: list, books: dict[str, pd.Series]) -> list[dict]:
    """Added after the looks, to read them: what each alarm that met a squeeze did for each book, before cost. ``fell``
    is the loss from the exit to the book's low, ``rose`` the way back from that low to the buy-back, ``kept`` both
    together (minus what was missed), ``before`` the move from the first squeeze day's close to the exit.
    """
    days = out.index
    rows = []
    for a in sq.judge(out, falls).itertuples():
        if a.squeeze < 0:
            continue
        first = falls[a.squeeze].first
        back = a.off if a.off >= 0 else len(days) - 2
        for k, r in books.items():
            r = r.reindex(days)
            away = (1 + r.iloc[a.on + 1 : back + 1]).cumprod()
            if not len(away) or away.isna().any():
                continue
            low = min(1.0, float(away.min()))
            rows.append(
                {
                    "on": str(days[a.on].date()),
                    "back": str(days[back].date()),
                    "kind": a.kind,
                    "squeeze": str(days[first].date()),
                    "book": k,
                    "before": float((1 + r.iloc[first + 1 : a.on + 1]).prod() - 1),
                    "fell": low - 1,
                    "rose": float(away.iloc[-1]) / low - 1,
                    "kept": 1 - float(away.iloc[-1]),
                }
            )
    return rows


def day_by_day(out: pd.Series, book: pd.Series) -> dict[str, float]:
    """Mean next-session return of the book while the gate is out and while it is in, outside the known squeezes."""
    nxt = book.reindex(out.index).shift(-1)[~known_rows(out.index)].dropna()
    gone = out.reindex(nxt.index).astype(bool)
    return {
        "bp_a_day_out": float(1e4 * nxt[gone].mean()),
        "bp_a_day_in": float(1e4 * nxt[~gone].mean()),
        "sessions_out": int(gone.sum()),
        "sessions_in": int((~gone).sum()),
    }


def recommend(gates: dict, final_run: dict[str, float]) -> dict[str, str]:
    """The rule of plan §6. The trees are out of it: they failed their controls."""
    caught = {k: gates[k]["label"]["outside"]["caught"] for k in ("pair", "five")}
    false = {k: gates[k]["label"]["false_a_year"] for k in ("pair", "five")}
    best = "pair"
    if (caught["five"] >= caught["pair"] and false["five"] <= 0.75 * false["pair"]) or (
        caught["five"] > caught["pair"] and false["five"] <= false["pair"]
    ):
        best = "five"
    years = gates[best]["books"]["mix"]["break_even_years"]
    if all(gates[k]["word"] == "refuted" for k in ("pair", "five")):
        return {"best": best, "word": "close", "why": "every gate is refuted"}
    if years < 10:
        return {"best": best, "word": "close", "why": "break-even under ten years"}
    if gates[best]["word"] == "holds" and final_run[best] >= LINE:
        return {"best": best, "word": "spec", "why": "holds, and the run can tell"}
    return {"best": best, "word": "conditioner", "why": "neither refuted nor provable"}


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


def read_books(ctx) -> tuple[dict, dict, pd.Series]:
    """Daily open-to-open returns and weights of the mix and the two recorded books, and each ETF's measured cost."""
    import checks as ck

    from alpha_research.backtests.costs.screen_costs import etf_costs

    b, win = ctx.bars, ctx.win
    moves = open_to_open(
        b.panel["ret"][sq.UNIVERSE], b.panel["open"][sq.UNIVERSE], b.panel["close"][sq.UNIVERSE], b.cash
    )  # fmt: skip
    weights = {"mix": sq.mix_weights(b.ex[sq.UNIVERSE], sq.SLEEVES)}
    for k, v in ck.books(ctx).items():
        weights[k] = v.weights[[c for c in v.weights.columns if c in moves.columns]]
    names = sorted({c for w in weights.values() for c in w.columns})
    cost = pd.Series(
        etf_costs(names, capital=100_000, floor_bps=2.0, missing_bps=5.0)[0]
    )
    books = {k: held(w, moves).loc[win[0] :] for k, w in weights.items()}
    return books, weights, cost


def measure(ctx) -> tuple[dict, pd.Series]:
    """Every table of step 4 except the recorded statistic, and the daily return of the mix the looks read."""
    import checks as ck

    books, weights, cost = read_books(ctx)
    falls = ck.falls(ctx)
    gates = {}
    for gate in (
        "pair",
        "five",
        "vix",
    ):  # the VIX curve alone is a reference, not a look
        out = ctx.gates[gate].astype(bool)
        paid = {
            n: {k: payoffs(out, books[k], weights[k], cost, times=x) for k in books}
            for n, x in (("books", HARD), ("books_after_plain_cost", 1.0))
        }
        gates[gate] = {
            "label": catches(out, falls),
            "day_by_day": day_by_day(out, books["mix"]),
            **{
                n: {k: insurance(v, books[k].dropna().index) for k, v in p.items() if len(v)}
                for n, p in paid.items()
            },
            "alarms": per_alarm(out, falls, books, weights, cost),
        }  # fmt: skip
    return gates, books["mix"]


def look_of(look_id: str):
    import checks as ck

    from knowledge.shared.eda.predictive import Look, declared_looks

    return Look(
        ck.CARD,
        look_id,
        "defensive_vol",
        "novel",
        1,
        declared_looks(PLAN)[look_id],
        "time_series",
    )


def final_run_chance() -> dict[str, float]:
    """Pass probability of a final run on 2022 to 2025 for each gate, as the check ``power_measured`` saved it."""
    saved = json.loads((HERE / "eda_results.json").read_text())
    n = next(r["numbers"] for r in saved if r["check"] == "power_measured")
    return {k: n[f"pass_2022_2025_{k}"] for k in ("pair", "five")}


def clean(x):
    """JSON without NaN and infinity: both become null."""
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (float, np.floating)):
        return round(float(x), 8) if np.isfinite(x) else None
    return x


def split() -> None:
    """What the timely and late exits kept, gate by gate. Reads no day that the recorded looks did not."""
    import checks as ck

    ctx = ck.build_context()
    books, falls = read_books(ctx)[0], ck.falls(ctx)
    res = {g: kept(ctx.gates[g].astype(bool), falls, books) for g in ctx.gates}
    path = HERE / "data" / "looks_split.json"
    path.write_text(json.dumps(clean(res), indent=1) + "\n")
    print(pd.concat({g: pd.DataFrame(r) for g, r in res.items()}).round(4).to_string())


def main(words: str) -> None:
    """With the lead's words: run and record the two looks, once. With ``show``: rebuild the tables and check that the
    statistic still equals the recorded one."""
    import checks as ck

    from knowledge.shared.eda.predictive import run_look, statistic

    ctx = ck.build_context()
    gates, mix = measure(ctx)
    r = mix.to_frame("mix")
    old = HERE / "data" / "looks.json"
    before = json.loads(old.read_text()) if words == "show" else None
    for look_id, gate in LOOKS.items():
        out, look, g = ctx.gates[gate].astype(bool), look_of(look_id), gates[gate]
        if before:
            rec = before["gates"][gate]["recorded"]
            again = statistic(look, score(out).to_frame("mix"), r)
            assert abs(again["t"] - rec["t"]) < 1e-6, (look_id, again["t"], rec["t"])
        else:
            rec = run_look(look, score(out).to_frame("mix"), r, plan_path=PLAN)
        full = statistic(look, score(out, False).to_frame("mix"), r)
        g["recorded"] = {k: rec[k] for k in ("slope", "t", "p_value", "n", "ledger_id")}
        g["with_the_known"] = {k: full[k] for k in ("slope", "t", "n")}
        g["word"] = word(
            rec["slope"], rec["p_value"], g["label"], g["books"]["mix"]["mean_payoff_outside"]
        )  # fmt: skip
    res = {
        "lead": before["lead"] if before else words,
        "data_to": str(ctx.win[-1].date()),
        "recommendation": recommend(gates, final_run_chance()),
        "gates": gates,
    }
    old.write_text(json.dumps(clean(res), indent=1) + "\n")
    for g, v in gates.items():
        print(g, json.dumps(clean({k: x for k, x in v.items() if k != "alarms"})))
    print(json.dumps(res["recommendation"]))


if __name__ == "__main__":
    said = sys.argv[1] if len(sys.argv) == 2 else ""
    if len(said) < 10 and said not in ("show", "split"):
        sys.exit(
            "Step 4 needs the lead's word (plan, stop 2). Usage: python liq_looks.py \"<the lead's words, date>\""
        )
    split() if said == "split" else main(said)
