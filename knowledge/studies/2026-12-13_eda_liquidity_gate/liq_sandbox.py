# 2026-12-13, night: written by researcher etf-pairs-rv (goal G131/G134) on sandbox_plan.md, committed before it.
"""The sandbox of sandbox_plan.md, sections 1 to 3: other times to buy back, other things to sell and hold, other alarms.

    python liq_sandbox.py          # data/sandbox.json, and one line per option in sandbox_log.jsonl

Training years only. No look, no trial. Written and tested on made-up data before any of its numbers was read."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import liq_looks as lk  # noqa: E402
import liq_rules as sq  # noqa: E402
import sandbox_log  # noqa: E402

LONGEST, WAIT, APART, LEFT, CLOSE = 40, 10, 42, 10, 0.05
WORLDS, SEED = 500, 131
CREDIT, FOUR = sq.CREDIT, sq.FUNDS
BACK = [
    "recorded",
    "5 sessions",
    "10 sessions",
    "20 sessions",
    "curve",
    "no new low",
    "above the alarm",
]
SOLD = {
    "whole": list(sq.UNIVERSE),
    "all but Treasuries": [c for c in sq.UNIVERSE if c not in sq.SLEEVES["treasuries"]],
    "four funds": FOUR,
    "credit": CREDIT,
    "LQD and HYG": ["LQD", "HYG"],
}
INTO = {"cash": None, "Treasuries": "IEF", "gold": "GLD"}
SWAP = [("whole", "cash"), ("all but Treasuries", "cash")] + [
    (s, i) for s in ("four funds", "credit", "LQD and HYG") for i in INTO
]
ACT = ["recorded", "new low", "credit reading", "1.10"]


# --------------------------------------------------------------------------------- the gate, one close after the other
def gate(
    s: SimpleNamespace, back: str = "recorded", act: str = "recorded"
) -> np.ndarray:
    """True at each close from which the book is out. ``s`` holds one value per session: go, both, curve, credit
    (signals) and value (the mix by closes)."""
    n = len(s.go)
    low21 = s.value <= pd.Series(s.value).rolling(21, min_periods=1).min().to_numpy()
    ready = {
        "new low": low21,
        "credit reading": s.credit >= 0.80,
        "1.10": s.curve >= 1.10,
    }.get(act)
    out = np.zeros(n, bool)
    j = armed = -1  # row of the exit; row of an alarm that waits to be confirmed
    lowest = calm = 0
    for i in range(n):
        calm = calm + 1 if s.curve[i] < 1 else 0
        if j >= 0:
            if s.value[i] < s.value[lowest]:
                lowest = i
            if back == "recorded":
                home = s.both[i] < sq.BACK_AT
            elif back == "curve":
                home = calm >= 5
            elif back == "no new low":
                home = i - lowest >= 5
            elif back == "above the alarm":
                home = s.value[i] > s.value[j] or i - j >= LONGEST
            else:
                home = i - j >= int(back.split()[0])
            if home:
                j = -1
            out[i] = not home
            continue
        if armed < 0 and s.go[i]:
            armed = i
        if armed < 0:
            continue
        if ready is None or ready[i]:
            j, lowest, armed, out[i] = i, i, -1, True
        elif (s.both[i] < sq.BACK_AT) if act == "1.10" else i - armed >= WAIT:
            armed = -1
    return out


# --------------------------------------------------------------------------------- what an exit pays
def market(
    moves: pd.DataFrame, weights: pd.DataFrame, ex: pd.DataFrame, cost: pd.Series
) -> SimpleNamespace:
    """Arrays of everything the payoffs read: open-to-open returns over cash, weights, cost at three times, and the
    close-to-close returns over cash of the last 63 sessions for the size of a purchase.
    """
    names = list(weights.columns)
    w = weights.fillna(0.0).to_numpy(float)
    each = (weights.shift(1) * moves[names]).fillna(0.0).to_numpy(float)
    bp = cost.reindex(names).fillna(0.0).to_numpy(float) * lk.HARD / 1e4
    return SimpleNamespace(
        days=weights.index,
        at={c: i for i, c in enumerate(names)},
        w=w,
        each=each,
        book=lk.held(weights, moves).to_numpy(float),
        moves=moves[names].to_numpy(float),
        ex=ex[names].to_numpy(float),
        bp=bp,
    )


def size_of(m: SimpleNamespace, j: int, cols: list[int], buy: int) -> float:
    """Amount of ``buy`` with the volatility of what is sold, from the 63 sessions to the close of row ``j``."""
    past = slice(max(0, j - sq.VOL + 1), j + 1)
    sold = np.nan_to_num(m.ex[past][:, cols]) @ m.w[j, cols]
    return float(np.std(sold) / np.nanstd(m.ex[past][:, buy]))


def pays(
    out: np.ndarray, m: SimpleNamespace, sold: list[str], into: str | None = None
) -> pd.DataFrame:
    """One row per exit: selling ``sold`` at the next open after the alarm and buying it back after the spell, holding
    cash or ``into`` meanwhile. In shares of the whole mix, after three times the cost.
    """
    cols = [m.at[c] for c in sold]
    rows = []
    for s in sq.spells(pd.Series(out, index=m.days)).itertuples():
        back = s.off if s.off >= 0 else len(out) - 2
        r = m.book[s.on + 1 : back + 1]
        if not len(r) or np.isnan(r).any():
            continue
        before = np.concatenate([[1.0], np.cumprod(1 + r)[:-1]])
        paid = (
            -(before @ m.each[s.on + 1 : back + 1][:, cols].sum(axis=1))
            - (m.w[s.on, cols] + m.w[back, cols]) @ m.bp[cols]
        )
        if into:
            b = m.at[into]
            g = np.prod(1 + m.moves[s.on + 1 : back + 1, b])
            paid += size_of(m, s.on, cols, b) * (g - 1 - (1 + g) * m.bp[b])
        rows.append((m.days[s.on], m.days[back], back - s.on, s.on, back, paid))
    return pd.DataFrame(rows, columns=["on", "back", "sessions", "row", "end", "paid"])


def after_days(m: SimpleNamespace, rows: list[int], sold: list[str]) -> np.ndarray:
    """Payoff of every alarm when it is bought back after 1, 2, ... 40 sessions. One line per alarm."""
    cols = [m.at[c] for c in sold]
    res = np.full((len(rows), LONGEST), np.nan)
    for a, j in enumerate(rows):
        r = m.book[j + 1 : j + 1 + LONGEST]
        before = np.concatenate([[1.0], np.cumprod(1 + r)[:-1]])
        lost = np.cumsum(before * m.each[j + 1 : j + 1 + LONGEST][:, cols].sum(axis=1))
        trades = (m.w[j, cols] + m.w[j + 1 : j + 1 + LONGEST][:, cols]) @ m.bp[cols]
        res[a, : len(r)] = -lost - trades
    return res


# --------------------------------------------------------------------------------- the number and the pick
def without_the_best(p: pd.DataFrame) -> tuple[float, int, str]:
    """F of the plan: gains over losses once the episode that paid most is gone; the exits left; that episode's start."""
    if not len(p):
        return 0.0, 0, ""
    chain = (p["row"].diff() > APART).cumsum()
    total = p.groupby(chain)["paid"].sum()
    left = p.loc[chain != total.idxmax(), "paid"]
    lost = -left[left < 0].sum()
    f = (
        float(left[left > 0].sum() / lost)
        if lost > 0
        else (np.inf if len(left) else 0.0)
    )
    return f, len(left), str(p.loc[chain == total.idxmax(), "on"].iloc[0].date())


def choose(options: dict[str, pd.DataFrame], recorded: str) -> str:
    """The option with the highest F among those with ten exits left; a lead under 0.05 goes to the recorded way."""
    f = {k: without_the_best(p)[:2] for k, p in options.items()}
    able = {k: v for k, (v, n) in f.items() if n >= LEFT}
    if not able:
        return recorded
    best = max(able, key=able.get)
    return recorded if able[best] - f[recorded][0] < CLOSE else best


def three_steps(s: SimpleNamespace, m: SimpleNamespace) -> dict:
    """The plan's pick: when to buy back, then what to sell and hold, then which alarms to act on."""
    one = {b: pays(gate(s, b), m, SOLD["whole"]) for b in BACK}
    back = choose(one, "recorded")
    out = gate(s, back)
    two = {f"{a}, {i}": pays(out, m, SOLD[a], INTO[i]) for a, i in SWAP}
    swap = choose(two, "whole, cash")
    a, i = swap.split(", ")
    three = {c: pays(gate(s, back, c), m, SOLD[a], INTO[i]) for c in ACT}
    act = choose(three, "recorded")
    return {
        "steps": {"back": one, "swap": two, "act": three},
        "pick": {"back": back, "swap": swap, "act": act},
        "paid": three[act],
    }


def luck(
    s: SimpleNamespace, m: SimpleNamespace, f: float, worlds: int = WORLDS
) -> dict:
    """The three steps in worlds where the signals are moved against the returns: how often does F end as high?"""
    rng = np.random.default_rng(SEED)
    n, got = len(s.go), []
    for k in rng.integers(sq.VOL, n - sq.VOL, size=worlds):
        moved = {
            x: np.roll(getattr(s, x), k) for x in ("go", "both", "curve", "credit")
        }
        w = SimpleNamespace(**moved, value=s.value)
        got.append(without_the_best(three_steps(w, m)["paid"])[0])
    got = np.array(got)
    return {
        "worlds": worlds,
        "as_high": float((got >= f).mean()),
        "median": float(np.median(got)),
        "highest_tenth": float(np.quantile(got, 0.9)),
    }


def on_any_day(
    m: SimpleNamespace, sold: list[str], into: str | None, sessions: int
) -> dict:
    """The same trade begun at every close outside the two known runs, alarm or not: what the years alone gave it."""
    rows = []
    for j in range(sq.VOL, len(m.days) - sessions - 1):
        if lk.known_rows(m.days[j : j + sessions + 1]).any():
            continue
        out = np.zeros(len(m.days), bool)
        out[j : j + sessions] = True
        rows.append(pays(out, m, sold, into)["paid"].iloc[0])
    return {"starts": len(rows), "mean_pct": round(100 * float(np.mean(rows)), 3)}


# --------------------------------------------------------------------------------- the seen years
def load(ctx) -> tuple[SimpleNamespace, SimpleNamespace]:
    """Signals at each close and the market, on the sessions of the gates' window."""
    import checks as ck

    win, b = ctx.win, ctx.bars
    _, weights, cost = lk.read_books(ctx)
    moves = lk.open_to_open(
        *(b.panel[k][sq.UNIVERSE] for k in ("ret", "open", "close")), b.cash
    )
    curve, pct = ctx.one["vix_curve"].loc[win], ctx.pct.loc[win]
    signals = SimpleNamespace(
        go=((curve >= 1) & (pct["dollar"] >= sq.OUT_AT)).to_numpy(bool),
        both=pct[["vix_curve", "dollar"]].mean(axis=1, skipna=False).to_numpy(float),
        curve=curve.to_numpy(float),
        credit=ctx.five["credit"].loc[win].to_numpy(float),
        value=(1 + ck.mix_daily(ctx).fillna(0.0)).cumprod().loc[win].to_numpy(float),
    )
    full = market(moves, weights["mix"], b.ex, cost)
    at = b.days.get_indexer(win)
    m = SimpleNamespace(
        **{k: getattr(full, k)[at] for k in ("w", "each", "book", "moves", "ex")},
        days=win,
        at=full.at,
        bp=full.bp,
    )
    return signals, m


def told(p: pd.DataFrame) -> dict:
    """One option in numbers, in percent of the mix."""
    known = np.array(
        [
            bool(lk.known_rows(pd.date_range(a, b)).any())
            for a, b in zip(p["on"], p["back"])
        ]
    )
    f, left, gone = without_the_best(p)
    runs = {
        f"run_{a[:4]}": round(
            100 * p.loc[(p["on"] <= b) & (p["back"] >= a), "paid"].sum(), 2
        )
        for a, b in lk.KNOWN
    }
    rest = p.loc[~known, "paid"]
    return {
        "exits": len(p),
        "outside": int((~known).sum()),
        "mean_outside": round(100 * rest.mean(), 3) if len(rest) else None,
        "gained_outside": int((rest > 0).sum()),
        **runs,
        "all": round(100 * p["paid"].sum(), 2),
        "median_sessions": float(p["sessions"].median()) if len(p) else None,
        "F": round(f, 3) if np.isfinite(f) else None,
        "left": left,
        "best_episode_from": gone,
    }


def build() -> dict:
    import checks as ck

    ctx = ck.build_context()
    s, m = load(ctx)
    recorded = {g: ctx.gates[g].to_numpy(bool) for g in ("pair", "vix")}
    assert (gate(s) == recorded["pair"]).all()
    res = {"data_to": str(ctx.win[-1].date()), "days": {}, "pair": {}, "vix": {}}
    for name, g, sold in (
        ("pair, whole mix", "pair", "whole"),
        ("pair, four funds", "pair", "four funds"),
        ("VIX, four funds", "vix", "four funds"),
    ):
        p = pays(recorded[g], m, SOLD[sold])
        table = after_days(m, list(p["row"]), SOLD[sold])
        for a, (k, v) in enumerate(zip(p["sessions"], p["paid"])):
            assert k > LONGEST or abs(table[a, k - 1] - v) < 1e-9
        known = np.array(
            [
                bool(lk.known_rows(pd.date_range(a, b)).any())
                for a, b in zip(p["on"], p["back"])
            ]
        )
        cut = {"known": table[known], "others": table[~known]}
        res["days"][name] = {
            k: {
                "exits": len(t),
                "mean": [round(100 * x, 3) for x in t.mean(axis=0)],
                "gained": [int(x) for x in (t > 0).sum(axis=0)],
                "recorded_sessions": [
                    int(x) for x in p.loc[known == (k == "known"), "sessions"]
                ],
                "recorded_mean": round(
                    100 * p.loc[known == (k == "known"), "paid"].mean(), 3
                ),
            }
            for k, t in cut.items()
        }
        best = int(np.argmax(res["days"][name]["others"]["mean"]))
        sandbox_log.write(
            f"{name}: bought back after 1 to {LONGEST} sessions",
            "payoff of every recorded alarm, 3x cost",
            {
                "best_number_of_sessions_for_the_others": best + 1,
                "their_mean_pct": res["days"][name]["others"]["mean"][best],
                "known_runs_mean_pct": res["days"][name]["known"]["mean"][best],
            },
        )
    got = three_steps(s, m)
    for step, options in got["steps"].items():
        res["pair"][step] = {k: told(p) for k, p in options.items()}
        for k, v in res["pair"][step].items():
            before = {
                "back": "",
                "swap": got["pick"]["back"],
                "act": f"{got['pick']['back']}; {got['pick']['swap']}",
            }[step]
            sandbox_log.write(
                f"pair, step {step}: {k}" + (f" (after {before})" if before else ""),
                "payoff of every exit, 3x cost",
                v,
            )
    for a, i in SWAP:
        v = told(pays(recorded["vix"], m, SOLD[a], INTO[i]))
        res["vix"][f"{a}, {i}"] = v
        sandbox_log.write(
            f"VIX alone, recorded buy-back: {a}, {i}",
            "payoff of every exit, 3x cost",
            v,
        )
    f = without_the_best(got["paid"])[0]
    res["pick"] = {**got["pick"], "F": round(f, 3), "luck": luck(s, m, f)}
    res["pick"]["passes"] = bool(f >= 1 and res["pick"]["luck"]["as_high"] <= 0.10)
    res["pick"]["exits"] = [
        {
            "on": str(x.on.date()),
            "back": str(x.back.date()),
            "sessions": int(x.sessions),
            "paid": round(100 * x.paid, 2),
        }
        for x in got["paid"].itertuples()
    ]
    sandbox_log.write(
        "pair: the pick of the three steps",
        f"F, and F in {WORLDS} worlds with moved signals",
        {k: res["pick"][k] for k in ("back", "swap", "act", "F", "luck", "passes")},
    )
    (HERE / "data" / "sandbox.json").write_text(json.dumps(res, indent=1) + "\n")
    return res


def afterwards() -> dict:
    """Added after the results were read, to read them; nothing here changes the pick or its verdict: the same trades on
    any day, and the luck of the pick with ten times as many worlds."""
    import checks as ck

    s, m = load(ck.build_context())
    res = json.loads((HERE / "data" / "sandbox.json").read_text())
    any_day = {
        f"{a}, {i}": on_any_day(m, SOLD[a], INTO[i], 20)
        for a, i in SWAP
        if a in ("credit", "four funds", "LQD and HYG", "whole")
    }
    more = luck(s, m, without_the_best(three_steps(s, m)["paid"])[0], worlds=5000)
    res["afterwards"] = {"any_day_20_sessions": any_day, "luck_5000_worlds": more}
    for k, v in any_day.items():
        sandbox_log.write(
            f"{k}, 20 sessions, begun on any day (afterwards)",
            "mean payoff, 3x cost",
            v,
        )
    sandbox_log.write("the pick again (afterwards)", "F in 5,000 worlds", more)
    (HERE / "data" / "sandbox.json").write_text(json.dumps(res, indent=1) + "\n")
    return res


if __name__ == "__main__":
    afterwards() if sys.argv[1:] == ["afterwards"] else build()
