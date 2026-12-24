"""Say how two books were compared, from the numbers themselves; the checks in compare.py ask pages for these sentences.

``rival_line``  (E-09, E-18)  who the rival is. It refuses a rival with other days, other costs, other cash or another
volatility, because each of these has made a rival look weaker than it was.
``flat_line``   (E-16)  how much a book still held on the days its rule said "hold nothing".

Both return the sentence a page prints, so what the page says is what the numbers were.
"""

from __future__ import annotations

import math
from typing import Dict, List, Union

import pandas as pd

SESSIONS = 252
VOL_APART = 0.05  # one twentieth: more than that and the higher line may only be the riskier one
HELD = 0.01  # less than 1% of the money left counts as sold


def _vol(r: pd.Series, per_year: int) -> float:
    return float(r.std(ddof=1) * math.sqrt(per_year))


def _clean(words: str, name: str) -> str:
    said = " ".join(words.split()).strip("；;。 ")
    if len(said) < 4 or "；" in said or ";" in said:
        raise ValueError(f"{name}: say it in one short phrase without a semicolon")
    return said


def rival_line(
    book: pd.Series,
    rival: pd.Series,
    *,
    who: str,
    why: str,
    cost: str,
    rival_cost: str,
    cash: str,
    rival_cash: str,
    per_year: int = SESSIONS,
) -> str:
    """The sentence that declares a fair rival, or a ``ValueError`` that says what is unfair.

    ``book`` and ``rival`` are the returns the page compares, above cash, after costs, already at one volatility. ``who``
    is the rival in words ("60/40, rebalanced monthly"), ``why`` the reason it is the best simple alternative somebody
    would really hold. ``cost`` and ``cash`` are written once for each side on purpose: IDEA-086 was drawn against a
    rival whose idle money earned nothing, and led by 22 points instead of 1.9.
    """
    a, b = book.dropna().astype(float), rival.dropna().astype(float)
    if not a.index.equals(b.index):
        only = len(a.index.symmetric_difference(b.index))
        raise ValueError(
            f"{only} days are in one book only: compare the two on the same days"
        )
    if len(a) < 24:
        raise ValueError("fewer than 24 returns: too short to compare two books")
    if cost != rival_cost:
        raise ValueError(
            f"costs differ ({cost!r} and {rival_cost!r}): charge both the same way"
        )
    if cash != rival_cash:
        raise ValueError(
            f"cash differs ({cash!r} and {rival_cash!r}): pay both the same rate"
        )
    va, vb = _vol(a, per_year), _vol(b, per_year)
    if min(va, vb) <= 0 or abs(va / vb - 1) > VOL_APART:
        raise ValueError(
            f"volatility {va:.1%} and {vb:.1%} a year: bring both to one volatility first"
        )
    return (
        f"对手：{_clean(who, 'who')}；"
        f"同样的日子：{a.index[0]:%Y-%m-%d} 到 {a.index[-1]:%Y-%m-%d}，{len(a)} 期；"
        f"同样的成本：{_clean(cost, 'cost')}；"
        f"同样的现金利息：{_clean(cash, 'cash')}；"
        f"同样的波动：一年 {100 * va:.1f}% 和 {100 * vb:.1f}%；"
        f"为什么拿它来比：{_clean(why, 'why')}。"
    )


def still_held(
    target: pd.DataFrame, held: pd.DataFrame
) -> Dict[str, Union[int, float]]:
    """How much of the money stood in positions on the days the target was empty.

    ``target``: what the rule asked for, ``held``: what the book had in force, both one row a session and one column an
    instrument, on the same clock (shift both or neither). Cash funds are left out by the caller. Days before the first
    position are not counted: a book that has not begun is not switched off.
    """
    if not target.index.equals(held.index):
        raise ValueError("target and held need the same days")
    asked, has = target.abs().sum(axis=1), held.abs().sum(axis=1)
    live = (asked > 0) | (has > 0)
    if not live.any():
        raise ValueError("the book never held anything")
    first = live.to_numpy().argmax()
    asked, has = asked.iloc[first:], has.iloc[first:]
    off = asked <= 1e-12
    n = int(off.sum())
    return {
        "days": len(asked),
        "flat_days": n,
        "flat_days_still_invested": int((has[off] > HELD).sum()),
        "held_when_flat": float(has[off].mean()) if n else 0.0,
    }


def flat_line(target: pd.DataFrame, held: pd.DataFrame) -> List[str]:
    """[Chinese, English]: the sentence for the page and the one for report.md or verdict.md."""
    s = still_held(target, held)
    n, still = s["flat_days"], s["flat_days_still_invested"]
    if not n:
        return [
            f"规则从来没有要求空仓（{s['days']} 天里 0 天）。",
            f"The rule never asked for an empty book (0 of {s['days']} days).",
        ]
    return [
        f"规则要求空仓的 {n} 天里，有 {still} 天还拿着仓位，平均是本金的 {s['held_when_flat']:.0%}。",
        f"Of the {n} days with a zero target, the book was still invested on {still}, with {s['held_when_flat']:.0%} "
        "of its money on average.",
    ]
