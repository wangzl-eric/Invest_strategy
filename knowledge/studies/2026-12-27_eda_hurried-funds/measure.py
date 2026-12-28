"""IDEA-117: the formulas of eda_plan.md section 5, as functions on small tables.

Written 2026-12-27 (goal G304) before any data run. Nothing here opens a file. Every number is
computed per class first; ``class_mean`` then gives each class the same weight, and a class with
fewer than 20 pairs is named and left out.
"""

from __future__ import annotations

from typing import Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

MIN_PAIRS = 20  # a class with fewer pairs in a period is named and left out of its mean
MIN_MARKETS = 3
OTHERS = ("PM", "SD", "OR", "NR")  # everybody but the funds

# ------------------------------------------------------------------ the legs of a pair


def legs(pair_table: pd.DataFrame) -> pd.DataFrame:
    """Two rows per pair: ``week, cls, market, z, sign``. The leg we buy is the market the funds
    sold (sign -1), the leg we sell the one they bought (sign +1)."""
    parts = [
        pair_table[["week", "cls", side, f"score_{side}"]].set_axis(
            ["week", "cls", "market", "z"], axis=1
        )
        for side in ("buy", "sell")
    ]
    out = pd.concat(parts, ignore_index=True)
    out["sign"] = np.sign(out["z"].astype(float))
    return out.sort_values(["week", "cls"], kind="stable").reset_index(drop=True)


def clear_market_weeks(
    z: pd.DataFrame, classes: Mapping[str, Sequence[str]], at: float = 1.0
):
    """Every market-week with a clear change, in the form of ``legs``: shown beside the legs,
    decides nothing."""
    rows = []
    for c, ms in classes.items():
        for m in ms:
            if m in z:
                part = z[m][z[m].abs() >= at]
                rows += [(w, c, m, v, np.sign(v)) for w, v in part.items()]
    return pd.DataFrame(rows, columns=["week", "cls", "market", "z", "sign"])


def at_legs(leg_table: pd.DataFrame, wide: pd.DataFrame) -> pd.Series:
    """The value of a wide table at every leg (its week, its market); NaN where there is none."""
    r = wide.index.get_indexer(leg_table["week"])
    k = wide.columns.get_indexer(leg_table["market"])
    values = wide.to_numpy(dtype=float)
    got = np.where((r >= 0) & (k >= 0), values[r, k], np.nan)
    return pd.Series(got, index=leg_table.index, dtype=float)


def pairs_per_class(leg_table: pd.DataFrame) -> pd.Series:
    """Class-weeks behind a number: the pairs of which at least one leg is in the table."""
    return leg_table.drop_duplicates(["week", "cls"]).groupby("cls", sort=False).size()


def class_mean(values: pd.Series, n_pairs: pd.Series) -> Tuple[float, List[str]]:
    """The mean of the classes, each with the same weight, and the names of the classes left out
    because they have fewer than 20 pairs (or no value)."""
    n = n_pairs.reindex(values.index).fillna(0)
    keep = (n >= MIN_PAIRS) & values.notna()
    left_out = [str(c) for c in values.index[~keep]]
    return (float(values[keep].mean()) if keep.any() else float("nan")), left_out


# ---------------------------------------------------- who takes the other side (5.3)


def taker_shares(
    leg_table: pd.DataFrame, xhat: Mapping[str, pd.DataFrame]
) -> pd.DataFrame:
    """$a_k$ per class (rows) for each trader class k (columns): minus the sum of sign(z) times
    that class's change in the funds' usual weeks, over the sum of |z|."""
    out: Dict[str, Dict[str, float]] = {}
    got = {k: at_legs(leg_table, x) for k, x in xhat.items()}
    whole = pd.DataFrame(got).notna().all(axis=1)
    for c, part in leg_table[whole].groupby("cls", sort=False):
        total = part["z"].abs().sum()
        out[c] = {
            k: -float((part["sign"] * v[part.index]).sum() / total)
            for k, v in got.items()
        }
    return pd.DataFrame(out).T.reindex(columns=list(xhat))


# --------------------------------------------------------- is the hurry over (5.4)


def weeks_ahead(x: pd.DataFrame, h: int) -> pd.DataFrame:
    """$x_{w+h}$ in row w, only where every report from w+1 to w+h follows without a gap."""
    out = x.shift(-h)
    for step in range(1, h):
        out = out.where(x.shift(-step).notna())
    return out


def continuation(leg_table: pd.DataFrame, x: pd.DataFrame, size: pd.DataFrame, h: int):
    """$C_h$ per class: what the funds do in week w+h in the direction of week w, in units of the
    usual week *of week w*, over the sum of |z|. Second answer: the pairs behind it."""
    later = at_legs(leg_table, weeks_ahead(x, h) / size)
    use = leg_table[later.notna()]
    top = (use["sign"] * later[use.index]).groupby(use["cls"], sort=False).sum()
    all_of_it = use["z"].abs().groupby(use["cls"], sort=False).sum()
    return top / all_of_it, pairs_per_class(use)


def same_way_share(
    leg_table: pd.DataFrame, x: pd.DataFrame, weeks: Sequence[int] = (3, 4)
):
    """Share of legs, per class, whose changes of these later weeks add up to the direction of
    z_w. Exactly zero is not the same direction. Second answer: the pairs behind it."""
    total = sum(weeks_ahead(x, h) for h in weeks)
    later = at_legs(leg_table, total)
    use = leg_table[later.notna()]
    same = np.sign(later[use.index]) == use["sign"]
    return same.groupby(use["cls"], sort=False).mean(), pairs_per_class(use)


# --------------------------------------------------------- likeness of two orders (3)


def _long(
    tables: Sequence[pd.DataFrame], classes: Mapping[str, Sequence[str]]
) -> pd.DataFrame:
    """One row per (class, week, market) in which every table has a value, only for class-weeks
    with at least three such markets. Columns 0, 1, ... are the tables in their order.
    """
    parts = []
    for c, ms in classes.items():
        cols = [m for m in ms if all(m in t for t in tables)]
        one = pd.concat(
            {i: t[cols].stack() for i, t in enumerate(tables)}, axis=1
        ).dropna()
        one.index = one.index.set_names(["week", "market"])
        parts.append(one.reset_index().assign(cls=c))
    out = pd.concat(parts, ignore_index=True)
    n = out.groupby(["cls", "week"])["market"].transform("size")
    return out[n >= MIN_MARKETS].reset_index(drop=True)


def rank_products(
    a: pd.DataFrame, b: pd.DataFrame, classes: Mapping[str, Sequence[str]]
) -> pd.DataFrame:
    """What $L$ adds up, one row per class-week (``cls, week, ab, aa, bb``): rank both orders
    within class and week, subtract the class mean of the ranks, multiply."""
    both, names = _long([a, b], classes), ["ab", "aa", "bb"]
    if both.empty:
        return pd.DataFrame(columns=["cls", "week", *names])
    groups = both.groupby(["cls", "week"])
    ranks = pd.DataFrame({i: groups[i].rank() for i in (0, 1)})
    ranks -= ranks.groupby([both["cls"], both["week"]]).transform("mean")
    both["ab"] = ranks[0] * ranks[1]
    both["aa"], both["bb"] = ranks[0] ** 2, ranks[1] ** 2
    return both.groupby(["cls", "week"], sort=False)[names].sum().reset_index()


def same_order(products: pd.DataFrame) -> float:
    """$L$ over the class-weeks handed in: one ordinary correlation of the ranks, all these weeks
    together. 1 is the same order, 0 none."""
    top, a, b = (float(products[k].sum()) for k in ("ab", "aa", "bb"))
    return top / np.sqrt(a * b) if a * b > 0 else float("nan")


def likeness(
    a: pd.DataFrame, b: pd.DataFrame, classes: Mapping[str, Sequence[str]]
) -> float:
    """$L(a, b)$ over every class-week in which both orders are there."""
    return same_order(rank_products(a, b, classes))


# --------------------------------------------------------- the explained share (5.5)


def explained_share(
    y: pd.DataFrame,
    xs: Sequence[pd.DataFrame],
    classes: Mapping[str, Sequence[str]],
    only: Optional[pd.DataFrame] = None,
    ranks: bool = False,
) -> dict:
    """$V = 1 - \\sum \\omega \\varepsilon^2 / \\sum \\omega \\tilde z^2$ of one regression over all
    complete class-weeks. Every variable is taken less its class mean of the week; every class
    has the same total weight. ``ranks`` first ranks each variable within class and week.
    ``only`` (columns week, market) adds up the squares of those rows alone: the regression, its
    class means and coefficients, stays the one over all complete class-weeks.

    Returns ``V``, the coefficients ``b``, ``rows`` (cls, week, market, z, eps) and ``n`` per class.
    """
    tables = [y, *xs]
    data = _long(tables, classes)
    if data.empty:
        raise ValueError("no complete class-week for the explained share")
    cols = list(range(len(tables)))
    groups = data.groupby(["cls", "week"])
    values = groups[cols].rank() if ranks else data[cols].astype(float)
    values = values - values.groupby([data["cls"], data["week"]]).transform("mean")
    z, side = values[0].to_numpy(), values[cols[1:]].to_numpy()
    root = np.sqrt(_equal_classes(data["cls"]))
    b, *_ = np.linalg.lstsq(side * root[:, None], z * root, rcond=None)
    rows = data[["cls", "week", "market"]].assign(z=z, eps=z - side @ b)
    if only is not None:
        wanted = pd.MultiIndex.from_frame(only[["week", "market"]])
        rows = rows[pd.MultiIndex.from_frame(rows[["week", "market"]]).isin(wanted)]
    if rows.empty:
        raise ValueError("none of the rows asked for lies in a complete class-week")
    weight = _equal_classes(rows["cls"])
    left, all_of_it = (float((weight * rows[k] ** 2).sum()) for k in ("eps", "z"))
    return {
        "V": 1.0 - left / all_of_it,
        "b": [float(k) for k in b],
        "rows": rows.reset_index(drop=True),
        "n": rows.groupby("cls", sort=False).size(),
    }


def _equal_classes(cls: pd.Series) -> np.ndarray:
    """One over the rows of its class: every class adds up to the same total weight."""
    return 1.0 / cls.map(cls.value_counts()).to_numpy(dtype=float)


def moved_with_funds(pair_table: pd.DataFrame, rho: pd.DataFrame) -> pd.DataFrame:
    """Per pair (only where both markets have a price move of that week): did the market the funds
    bought most rise more, in its own usual weeks, than the one they sold most?"""
    side = {
        s: at_legs(pair_table.rename(columns={s: "market"}), rho)
        for s in ("buy", "sell")
    }
    both = side["buy"].notna() & side["sell"].notna()
    out = pair_table[both].copy()
    out["agrees"] = (side["sell"] > side["buy"])[both]
    return out.reset_index(drop=True)


# ----------------------------------------------------------------- heavy side (5.6)


def heavy_side(lean: pd.DataFrame) -> pd.DataFrame:
    """1 when a market's slow lean is above the median of *all* markets of that week, else 0."""
    above = lean.gt(lean.median(axis=1), axis=0).astype(float)
    return above.where(lean.notna())


def legs_on_heavy_side(pair_table: pd.DataFrame, heavy: pd.DataFrame) -> pd.Series:
    """0, 1 or 2 legs on the heavy side, per pair; NaN when a leg has no slow lean."""
    side = [
        at_legs(pair_table.rename(columns={s: "market"}), heavy)
        for s in ("buy", "sell")
    ]
    return side[0] + side[1]


# ---------------------------------------------------------------- the cost (5.7)


def one_way_cost(
    tick_usd: float, fee: float, price: float, multiplier: float, ticks=1.0
):
    """$c = (mQ + f) / (P M)$: one trade in one contract over the money it moves."""
    if not price > 0:
        raise ValueError(f"no cost at a price of {price}")
    return (ticks * tick_usd + fee) / (price * multiplier)


def equal_risk(vol_1, vol_2):
    """Weights in proportion to 1/vol that add up to 2."""
    total = 1.0 / vol_1 + 1.0 / vol_2
    return 2.0 / vol_1 / total, 2.0 / vol_2 / total


def round_trip(c_1, c_2, w_1=1.0, w_2=1.0, roll_1=0, roll_2=0):
    """$K$: in and out on both legs, and two more trades on a leg that must change its contract
    between the entry and day 10."""
    return 2.0 * (w_1 * c_1 + w_2 * c_2) + 2.0 * (
        w_1 * c_1 * roll_1 + w_2 * c_2 * roll_2
    )
