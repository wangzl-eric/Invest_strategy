# 2026-12-13: researcher etf-pairs-rv, goal G131 (IDEA-093)
"""The same alarms, other things protected: every recorded exit split by asset class. Added after the looks.

The owner asked on 2026-12-13 (by voice, passed on by the lead) why IDEA-089 protected four bond funds, and what the same
alarms would have done for the whole book or for another part of it. This file answers with the exits already on record
and nothing else: the two looks (ledger rows 57 and 58) and the VIX curve alone, which the plan shows beside every look.
Same alarms, same days, same yardstick, same cost. No new rule, no threshold, no day after 2021-12-31.

    python liq_scopes.py          # data/scopes.json; records nothing
    python liq_scopes.py table    # the two tables of eda.md, from the saved file

Written and tested on made-up data, and committed, before any of its numbers was read.

**How an exit is split.** Stepping out pays minus what the mix earned over cash from the next open after the alarm to the
next open after the buy-back, less the cost. An ETF's part of that is the sum over those days of (value of the mix the
evening before, 1 at the exit) x (its weight) x (its return over cash), with a minus sign, less its own two trades. The
parts add up to the recorded payoff exactly, so the five classes are the whole book cut in five, and any other group is
the sum of its members.

**The ledger.** No new row. The payoffs are those of rows 57 and 58 and of their reference, cut by asset. There is no t,
no p and no claim about any part. The plan cannot hold this as its third look either: that place belongs to the tree
model, which failed its controls, and the plan may not change after the first data run. The price is paid later: a spec
that fixes what it protects because of this table has picked it out of the seven choices shown here and counts all seven.

**How it will be read, written before the numbers.** The four funds were the right part to protect if both hold: (a) they
carry more of what the two known runs paid than their share of the mix's ordinary risk, and (b) protecting only them pays
for itself with runs further apart than protecting the whole book does. (a) says where the loss sits, (b) whether these
alarms avoid it at a better price. I expect (a) to hold, partly by construction, because a squeeze day asks for a wider
Baa spread, and (b) to come out close to the whole book.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import liq_looks as lk  # noqa: E402
import liq_rules as sq  # noqa: E402

#: What is protected. The five classes make up the mix; credit with TIPS are the four funds of IDEA-089.
SCOPES = {
    "whole": list(sq.UNIVERSE),
    **{k: list(v) for k, v in sq.SLEEVES.items()},
    "credit_tips": [*sq.SLEEVES["credit"], *sq.SLEEVES["inflation"]],
}


def exit_parts(
    out: pd.Series,
    moves: pd.DataFrame,
    weights: pd.DataFrame,
    cost_bp: pd.Series,
    times: float = lk.HARD,
) -> pd.DataFrame:
    """One row per exit, one column per ETF: its part of what stepping out paid. The row sum is ``liq_looks.payoffs``.

    ``moves`` and ``weights`` as in ``liq_looks.held``. Exits of a book that did not exist yet are left out.
    """
    days = out.index
    names = list(weights.columns)
    book = lk.held(weights, moves).reindex(days).to_numpy(float)
    each = (weights.shift(1) * moves[names]).reindex(days).fillna(0.0).to_numpy(float)
    w = weights.reindex(days).fillna(0.0).abs().to_numpy(float)
    bp = cost_bp.reindex(names).fillna(0.0).to_numpy(float) * times / 1e4
    rows, dates = [], []
    for s in sq.spells(out).itertuples():
        back = s.off if s.off >= 0 else len(days) - 2
        r = book[s.on + 1 : back + 1]
        if not len(r) or np.isnan(r).any():
            continue
        before = np.concatenate([[1.0], np.cumprod(1 + r)[:-1]])
        rows.append(-(before @ each[s.on + 1 : back + 1]) - (w[s.on] + w[back]) * bp)
        dates.append(days[s.on])
    return pd.DataFrame(rows, columns=names, index=pd.DatetimeIndex(dates, name="on"))


def by_scope(parts: pd.DataFrame) -> pd.DataFrame:
    """What each exit paid on each part of the book, in percent of the whole book."""
    return pd.DataFrame(
        {k: parts[[c for c in v if c in parts]].sum(axis=1) for k, v in SCOPES.items()}
    )


def cell(
    paid: pd.Series, whole: pd.DataFrame, days: pd.DatetimeIndex
) -> dict[str, float]:
    """One rule, one scope. Outside the two known runs: the average exit, the exits that gained, the cost a year. Then
    what each known run paid, and how far apart runs may lie before the gate costs what it saves. ``whole``: the recorded
    exits (``liq_looks.payoffs``, by date); ``days``: the life of the book."""
    p = whole.assign(payoff=paid).reset_index()
    r = lk.insurance(p, days)
    runs = {
        f"run_{a[:4]}": (
            float(p.loc[p["known"] & (p["on"] <= b) & (p["back"] >= a), "payoff"].sum())
            if days[0] <= pd.Timestamp(a)
            else None
        )
        for a, b in lk.KNOWN
    }
    return {
        "exits_outside": r["alarms_outside"],
        "average_exit_outside": r["mean_payoff_outside"],
        "gained_outside": int((p.loc[~p["known"], "payoff"] > 0).sum()),
        "a_year_outside": r["premium_a_year"],
        **runs,
        "pays_with_one_run_every_years": r["break_even_years"],
        "all_exits": float(paid.sum()),
    }


def way_of(
    out: pd.Series, falls: list, book: pd.Series, value: pd.Series
) -> pd.DataFrame:
    """The path of the book around each exit, before cost. ``behind``: how far it was under its high of the last 63
    sessions at the exit. ``fell``: how much further it went down while out. ``rose``: from that low to the buy-back.
    ``to_low``: sessions from the exit to that low. ``value``: the book's value at each close.
    """
    days = out.index
    r = book.reindex(days)
    under = (value / value.rolling(sq.VOL, min_periods=1).max() - 1).reindex(days)
    rows = []
    for a in sq.judge(out, falls).itertuples():
        back = a.off if a.off >= 0 else len(days) - 2
        path = (1 + r.iloc[a.on + 1 : back + 1]).cumprod()
        if not len(path) or path.isna().any():
            continue
        low = min(1.0, float(path.min()))
        rows.append(
            {
                "on": days[a.on],
                "kind": a.kind,
                "behind": float(under.iloc[a.on]),
                "fell": low - 1,
                "rose": float(path.iloc[-1]) / low - 1,
                "to_low": int(np.argmin(path.to_numpy())) + 1 if low < 1 else 0,
            }
        )
    return pd.DataFrame(rows).set_index("on")


def class_days(ctx) -> pd.DataFrame:
    """What each ETF added to the mix from the open of a session to the open of the next, in shares of its value."""
    b = ctx.bars
    moves = lk.open_to_open(
        *(b.panel[k][sq.UNIVERSE] for k in ("ret", "open", "close")), b.cash
    )
    weights = sq.mix_weights(b.ex[sq.UNIVERSE], sq.SLEEVES)
    return (weights.shift(1) * moves).loc[ctx.win[0] :].iloc[:-1]


def funds(ctx, falls: list, each: pd.DataFrame) -> dict:
    """No alarm is used here. Added after the first table, to answer why these four funds. Per squeeze and ETF: its
    weight in the mix and its volatility over the last 63 sessions on the first squeeze day, how far it then fell to the
    lowest close of the mix, and what that cost the mix. ``everyday``: its share of the mix's risk and what it earned the
    mix a year, the two known runs left out."""
    b, win = ctx.bars, ctx.win
    ex = b.ex[sq.UNIVERSE]
    w = sq.mix_weights(ex, sq.SLEEVES).reindex(win)
    level = sq.growth(ex).reindex(win)
    wild = (ex.rolling(sq.VOL, min_periods=sq.VOL).std() * np.sqrt(lk.YEAR)).reindex(
        win
    )
    res = {}
    for f in falls:
        fell = level.iloc[f.low] / level.iloc[f.first] - 1
        rows = {
            "weight": w.iloc[f.first],
            "volatility": wild.iloc[f.first],
            "fell": fell,
            "lost": w.iloc[f.first] * fell,
        }
        assert abs(rows["lost"].sum() + f.depth) < 1e-9
        res[str(win[f.first].date())] = pd.DataFrame(rows).T.to_dict()
    calm = each[~lk.known_rows(each.index)]
    whole = calm.sum(axis=1)
    every = {
        "share_of_risk": calm.apply(lambda c: c.cov(whole)) / whole.var(),
        "earned_a_year": calm.mean() * lk.YEAR,
    }
    return {"squeezes": res, "everyday": pd.DataFrame(every).T.to_dict()}


def before_alarms(ctx) -> pd.DataFrame:
    """Added with the failure review: what moved over the ten sessions up to each close, as a gate sees it (exchange
    rates one session late). A plus for the yen or the euro means it rose against the dollar. Description only: it was
    read to see whether anything tells a timely alarm from a false one on the day it rings.
    """
    import liq_inputs as li

    days = ctx.bars.days
    fx = li.described(["DEXJPUS", "DEXUSEU"], li.SEEN_END)
    rate = {c: np.log(sq.on_sessions(fx[c].dropna(), days).shift(1)) for c in fx}
    log = np.log1p(ctx.bars.panel["ret"][["SPY", "IEF", "GLD"]]).rolling(sq.H).sum()
    return pd.DataFrame(
        {
            "dollar": ctx.one["dollar"],
            "euro": rate["DEXUSEU"].diff(sq.H),
            "yen": -rate["DEXJPUS"].diff(sq.H),
            "gold": log["GLD"],
            "treasuries": log["IEF"],
            "stocks": log["SPY"],
        }
    )


def measure(ctx) -> dict:
    """Every number of the comparison: the mix at three times the cost and at the cost itself, the recorded books at
    three times, and one row per exit of the mix with the five readings at the alarm."""
    import checks as ck

    books, weights, cost = lk.read_books(ctx)
    panel = ctx.bars.panel
    moves = lk.open_to_open(
        *(panel[k][sq.UNIVERSE] for k in ("ret", "open", "close")), ctx.bars.cash
    )
    falls = ck.falls(ctx)
    value = (1 + ck.mix_daily(ctx).fillna(0.0)).cumprod()
    ten = before_alarms(ctx)
    each = class_days(ctx)
    calm = each[~lk.known_rows(each.index)]  # the mix day by day, the two runs left out

    def split(out: pd.Series, book: str, times: float):
        whole = lk.payoffs(out, books[book], weights[book], cost, times).set_index("on")
        parts = exit_parts(out, moves, weights[book], cost, times)
        off = float((parts.sum(axis=1) - whole["payoff"]).abs().max())
        assert parts.index.equals(whole.index) and off < 1e-9, (book, off)
        paid, life = by_scope(parts), books[book].dropna().index
        return whole, paid, {k: cell(paid[k], whole, life) for k in paid}

    res = {
        "data_to": str(ctx.win[-1].date()),
        "scopes": SCOPES,
        "share_of_ordinary_risk": {
            k: float(calm[v].sum(axis=1).cov(calm.sum(axis=1)) / calm.sum(axis=1).var())
            for k, v in SCOPES.items()
        },
        "funds": funds(ctx, falls, each),
        "rules": {},
    }
    for rule in ("pair", "five", "vix"):
        out = ctx.gates[rule].astype(bool)
        whole, paid, mix = split(out, "mix", lk.HARD)
        way = way_of(out, falls, books["mix"], value)
        res["rules"][rule] = {
            "mix": mix,
            "mix_after_plain_cost": split(out, "mix", 1.0)[2],
            **{k: split(out, k, lk.HARD)[2] for k in ("core", "trend")},
            "exits": [
                {
                    "on": str(d.date()),
                    "back": str(whole.loc[d, "back"].date()),
                    "known": bool(whole.loc[d, "known"]),
                    "sessions": int(whole.loc[d, "sessions"]),
                    "cost": float(whole.loc[d, "cost"]),
                    **way.loc[d].to_dict(),
                    "paid": paid.loc[d].to_dict(),
                    "readings": {
                        **ctx.five.loc[d].to_dict(),
                        **ctx.pct.loc[d, ["vix_curve", "dollar"]].to_dict(),
                    },
                    "ten_sessions_before": ten.loc[d].to_dict(),
                }
                for d in whole.index
            ],
        }
    return res


#: What was in the news at each of the pair's alarms. My own attribution.
EVENTS = {
    "2008-08-01": "Fannie Mae and Freddie Mac",
    "2008-09-10": "five days before Lehman",
    "2008-10-03": "rescue bill passed, markets still falling",
    "2008-11-13": "Citigroup in trouble",
    "2009-01-21": "fear of bank nationalisation, UK and US",
    "2009-02-03": "fear of bank nationalisation",
    "2009-02-18": "US stocks on the way to the March low",
    "2009-10-29": "a setback after six months of recovery",
    "2010-01-26": "Volcker rule, China tightens, Greece",
    "2010-04-28": "Greece cut to junk",
    "2010-05-07": "the day after the flash crash",
    "2010-11-29": "Ireland asks for help",
    "2011-06-17": "second rescue of Greece",
    "2011-08-05": "US downgrade, euro crisis",
    "2013-02-26": "Italian election",
    "2013-06-21": "the Fed plans to buy fewer bonds",
    "2014-01-28": "emerging-market currencies fall",
    "2014-08-01": "Argentina defaults, high-yield outflows",
    "2014-12-15": "oil and the rouble collapse",
    "2015-01-15": "Swiss franc floor removed",
    "2015-07-09": "Greek referendum, Chinese stocks fall",
    "2015-08-27": "after the yuan devaluation",
    "2016-01-08": "Chinese trading halts, oil falls",
    "2016-06-27": "Brexit vote",
    "2018-02-09": "short-volatility funds collapse",
    "2018-10-26": "sell-off of the fourth quarter of 2018",
    "2019-08-06": "US tariffs, the yuan passes 7",
    "2020-02-27": "COVID, dash for cash",
}


def said(x: float, n: int = 2) -> str:
    """A share as a signed percentage, with a real minus sign and no sign on a zero."""
    text = f"{100 * x:+.{n}f}"
    return text[1:] if float(text) == 0 else text.replace("-", "\u2212")


def markdown(res: dict) -> str:
    """The comparison as eda.md prints it: rules below each other, what is protected side by side."""
    order = [
        "whole",
        "credit_tips",
        "stocks",
        "treasuries",
        "inflation",
        "credit",
        "commodities",
    ]
    names = [
        "whole mix",
        "four funds: credit + TIPS",
        "stocks",
        "Treasuries",
        "TIPS",
        "credit",
        "commodities",
    ]
    years = (
        lambda v: "never" if not v else f"{v:.1f}" if v < 10 else f"{v:.0f}"
    )  # noqa: E731
    lines = {
        "average exit": lambda c: said(c["average_exit_outside"]),
        "exits that gained": lambda c: str(c["gained_outside"]),
        "cost a year": lambda c: f"{-100 * c['a_year_outside']:.2f}",
        "autumn 2008 paid": lambda c: said(c["run_2008"]),
        "March 2020 paid": lambda c: said(c["run_2020"]),
        "years between runs to break even": lambda c: years(
            c["pays_with_one_run_every_years"]
        ),
        "all exits added up": lambda c: said(c["all_exits"], 1),
    }
    rules = {
        "pair": "VIX and dollar (the owner's pair)",
        "five": "Five signs",
        "vix": "VIX alone (IDEA-089)",
    }
    rows = [
        ["% of the whole mix, after three times the cost", *names],
        ["---"] * (len(order) + 1),
    ]
    for rule, name in rules.items():
        cells = res["rules"][rule]["mix"]
        rows.append(
            [
                f"**{name}, {cells['whole']['exits_outside']} exits outside the two runs**",
                *[""] * len(order),
            ]
        )
        rows += [[k, *[show(cells[s]) for s in order]] for k, show in lines.items()]
    return "\n".join("| " + " | ".join(r) + " |" for r in rows)


def markdown_exits(res: dict) -> str:
    """Every exit of the pair as eda.md prints it."""
    kind = {"in time": "**in time**"}
    head = [
        "alarm at the close of",
        "news",
        "alarm",
        "sessions out",
        "under its 63-day high",
        "fell further",
    ]
    head += ["low after, sessions", "rose by the buy-back", "whole mix", "four funds"]
    rows = [head, ["---"] * len(head)]
    for x in res["rules"]["pair"]["exits"]:
        rows.append(
            [
                x["on"],
                EVENTS[x["on"]],
                kind.get(x["kind"], x["kind"]),
                str(x["sessions"]),
            ]
            + [
                f"{abs(100 * x['behind']):.1f}%",
                f"{abs(100 * x['fell']):.1f}%",
                str(x["to_low"]),
            ]
            + [
                f"{100 * x['rose']:.1f}%",
                *[f"{said(x['paid'][k], 1)}%" for k in ("whole", "credit_tips")],
            ]
        )
    return "\n".join("| " + " | ".join(r) + " |" for r in rows)


def main() -> None:
    import checks as ck

    if "table" in sys.argv[1:]:
        res = json.loads((HERE / "data" / "scopes.json").read_text())
        print(markdown(res), markdown_exits(res), sep="\n\n")
        return
    res = lk.clean(measure(ck.build_context()))
    recorded = json.loads((HERE / "data" / "looks.json").read_text())["gates"]
    for rule, entry in res["rules"].items():  # the recorded exits, to the last digit
        for x, y in zip(entry["exits"], recorded[rule]["alarms"], strict=True):
            assert (x["on"], x["back"], x["kind"]) == (y["on"], y["back"], y["kind"])
            assert abs(x["paid"]["whole"] - y["mix_after_3x_cost"]) < 2e-8, x
    (HERE / "data" / "scopes.json").write_text(json.dumps(res, indent=1) + "\n")
    for rule, entry in res["rules"].items():
        print(rule, "\n", pd.DataFrame(entry["mix"]).T.round(4).to_string())


if __name__ == "__main__":
    main()
