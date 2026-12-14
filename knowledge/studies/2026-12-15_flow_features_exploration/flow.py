# 2026-12-15: created by researcher base-book-components (lead goal G136). Plan: plan.md (committed first).
"""The six flow features, the cases they are read on, and the shifted-date reference. Pure functions, no file is read here.

Conventions (plan.md, sections 2 to 4): row *t* of the flow table is first used at the close of session *t+1* and traded at
the next open; high always means pressure against the asset; nothing missing is filled in.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import rankdata

FEATURES = ["sell5", "vpin", "hour5", "rvjump", "day5", "flight5"]
EXPECTED = {  # sign with the asset's next return, written before any of them was read
    "sell5": -1,
    "vpin": -1,
    "hour5": 1,
    "rvjump": -1,
    "day5": -1,
    "flight5": -1,
}
GROUPS = {
    "stocks": ["SPY", "IWM", "EFA", "EEM", "EWJ"],
    "treasuries": ["IEF", "TLT"],
    "gold": ["GLD"],
    "oil": ["USO"],
}
ROOT = {"stocks": "ES", "treasuries": "ZN", "gold": "GC", "oil": "CL"}
MAPPED = [c for names in GROUPS.values() for c in names]
ROWS, VALID = 5, 3
PAST, PAST_MIN = 252, 126
DAYS, NORMAL, SHARP = 3, 63, 1.5
HOLD, GATE_HOLD, WAIT, APART = 10, 20, 10, 42
EDGE = 126  # shifts run from EDGE to n - EDGE
PURGE = HOLD + 1
BINS = np.round(
    np.arange(0, 0.4001, 0.005), 3
)  # of the best of six in the shifted worlds, for the page


# ------------------------------------------------------------------------------------------------ features
def raw_features(rows: pd.DataFrame, sessions: pd.DatetimeIndex) -> pd.DataFrame:
    """Five features of one root (``rows``: its table, one row per trade date) on its rows and the ETF sessions together.

    A session without a row counts as a missing one of the last five.
    """
    t = rows.set_index("date").sort_index()
    t = t.reindex(t.index.union(sessions))
    traded = t["volume"].where(t["signed_volume"].notna())

    def last(x: pd.Series, how: str = "mean") -> pd.Series:
        return getattr(x.rolling(ROWS, min_periods=VALID), how)()

    both = t["day_return"].notna() & t["overnight_return"].notna()
    return pd.DataFrame(
        {
            "sell5": -last(t["signed_volume"], "sum") / last(traded, "sum"),
            "vpin": t["vpin"],
            "hour5": -last(t["last_hour_return"]),
            "rvjump": last(t["realized_vol_ratio"]),
            "day5": -last((t["day_return"] - t["overnight_return"]).where(both)),
        }
    )


def against_own_past(x: pd.DataFrame) -> pd.DataFrame:
    """(Value minus mean) over standard deviation of the 252 rows before it, at least 126 of them with a value."""
    before = x.shift(1).rolling(PAST, min_periods=PAST_MIN)
    return (x - before.mean()) / before.std()


def known_at(x: pd.DataFrame, sessions: pd.DatetimeIndex) -> pd.DataFrame:
    """What the close of each session may use: the row before it."""
    return x.shift(1).reindex(sessions)


def panel(
    tables: dict[str, pd.DataFrame], sessions: pd.DatetimeIndex
) -> dict[str, pd.DataFrame]:
    """Group -> session x feature, as known at each close. ``flight5`` is turned around for the Treasury funds."""
    z = {r: against_own_past(raw_features(t, sessions)) for r, t in tables.items()}
    days = z["ES"].index.union(z["ZN"].index)
    flight = (
        z["ES"]["sell5"].reindex(days) - z["ZN"]["sell5"].reindex(days)
    ) / np.sqrt(2)
    out = {}
    for g, root in ROOT.items():
        x = known_at(z[root], sessions)
        side = -1.0 if g == "treasuries" else 1.0
        x["flight5"] = side * known_at(flight.to_frame("f"), sessions)["f"]
        out[g] = x[FEATURES]
    return out


# ------------------------------------------------------------------------------------------------ cases
def fall_days(close: pd.DataFrame, sharp: float = SHARP) -> tuple[pd.DataFrame, ...]:
    """(is it a fall day, depth in normal three-session standard deviations, normal daily volatility)."""
    r = np.log(close.ffill()).diff()
    normal = r.rolling(NORMAL, min_periods=NORMAL).std().shift(DAYS)
    depth = -r.rolling(DAYS).sum() / (normal * np.sqrt(DAYS))
    return depth >= sharp, depth, normal


def traded_return(opens: pd.DataFrame, rf: pd.Series, hold: int) -> pd.DataFrame:
    """Return over cash from the next open to the open ``hold`` sessions after it, on the row of the decision."""
    gain = opens.shift(-(hold + 1)) / opens.shift(-1) - 1
    cash = (1 + rf).cumprod()
    return gain.sub(cash.shift(-(hold + 1)) / cash.shift(-1) - 1, axis=0)


@dataclass(frozen=True)
class Cases:
    """One row per case: session number inside the sample, group, fund, outcome in normal units, outcome in percent."""

    at: np.ndarray
    group: np.ndarray
    fund: np.ndarray
    y: np.ndarray
    pct: np.ndarray
    days: pd.DatetimeIndex  # every session of the sample

    def pick(self, keep: np.ndarray) -> "Cases":
        return Cases(*(getattr(self, k)[keep] for k in ("at", "group", "fund", "y", "pct")), self.days)  # fmt: skip

    @property
    def date(self) -> pd.DatetimeIndex:
        return self.days[self.at]


def cases(on: pd.DataFrame, y: pd.DataFrame, pct: pd.DataFrame, groups: dict[str, list[str]]) -> Cases:  # fmt: skip
    """Every (session, fund) where ``on`` holds and the outcome is known."""
    got = []
    for g, names in groups.items():
        for c in names:
            at = np.flatnonzero((on[c] & y[c].notna()).to_numpy())
            got.append(pd.DataFrame({"at": at, "group": g, "fund": c, "y": y[c].to_numpy()[at], "pct": 100 * pct[c].to_numpy()[at]}))  # fmt: skip
    d = pd.concat(got, ignore_index=True)
    return Cases(
        d["at"].to_numpy(int),
        d["group"].to_numpy(str),
        d["fund"].to_numpy(str),
        d["y"].to_numpy(float),
        d["pct"].to_numpy(float),
        on.index,
    )


def separate(at: np.ndarray, gap: int = HOLD) -> int:
    """Number of falls among the case days: a new one starts more than ``gap`` sessions after the day before."""
    a = np.unique(at)
    return int(len(a) and 1 + (np.diff(a) > gap).sum())


# ------------------------------------------------------------------------------------------------ the number
def rank_corr(x: np.ndarray, y: np.ndarray) -> float:
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 10:
        return np.nan
    a, b = rankdata(x[ok]), rankdata(y[ok])
    a, b = a - a.mean(), b - b.mean()
    size = np.sqrt((a @ a) * (b @ b))
    return float(a @ b / size) if size > 0 else np.nan


def values(x: dict[str, np.ndarray], c: Cases, shift: int = 0) -> np.ndarray:
    """Case x feature. ``x``: fund -> session x feature, moved ``shift`` sessions later, around the end of the sample."""
    out = np.empty((len(c.at), next(iter(x.values())).shape[1]))
    for f in np.unique(c.fund):
        m = c.fund == f
        out[m] = x[f][(c.at[m] - shift) % len(c.days)]
    return out


def read(v: np.ndarray, c: Cases) -> np.ndarray:
    """Group x feature rank correlations with the outcome."""
    masks = [c.group == g for g in dict.fromkeys(c.group)]
    return np.array([[rank_corr(v[m, j], c.y[m]) for j in range(v.shape[1])] for m in masks])  # fmt: skip


def shifts(n: int, step: int = 1) -> np.ndarray:
    return np.arange(EDGE, n - EDGE + 1, step)


def luck(x: dict[str, np.ndarray], c: Cases, step: int = 1) -> dict:
    """The mean over groups for every feature, the largest in absolute size, and how often shifted dates do as well."""
    own = read(values(x, c), c)
    mean = own.mean(axis=0)
    worlds = np.array([read(values(x, c, int(k)), c).mean(axis=0) for k in shifts(len(c.days), step)])  # fmt: skip
    top, best = np.abs(worlds).max(axis=1), int(np.argmax(np.abs(mean)))
    return {
        "groups": own,
        "mean": mean,
        "best": best,
        "luck": float((top >= np.abs(mean[best]) - 1e-12).mean()),
        "line_95": float(np.quantile(top, 0.95)),
        "line_975": float(np.quantile(top, 0.975)),
        "each_luck": (np.abs(worlds) >= np.abs(mean) - 1e-12).mean(axis=0),
        "band": np.quantile(worlds, [0.025, 0.975], axis=0),
        "spread": worlds.std(axis=0),
        "worlds": len(worlds),
        "tops": np.histogram(top, BINS)[0],
    }


# ------------------------------------------------------------------------------------------------ one feature as a yes or no
def medians(v: np.ndarray, c: Cases, j: int) -> dict[str, float]:
    """Each group's median of feature ``j`` on its cases."""
    return {g: float(np.nanmedian(v[c.group == g, j])) for g in dict.fromkeys(c.group)}


def bad_side(v: np.ndarray, c: Cases, j: int, sign: float, mid: dict[str, float]) -> np.ndarray:  # fmt: skip
    """1 where the feature points to a lower outcome, 0 where it points to a higher one, NaN without a value."""
    line = np.array([mid[g] for g in c.group])
    side = (v[:, j] > line) if sign < 0 else (v[:, j] <= line)
    return np.where(np.isfinite(v[:, j]), side, np.nan)


def by_group_mean(value: np.ndarray, c: Cases, keep: np.ndarray) -> float:
    """Mean of the groups' means, so that the five stock funds count once."""
    got = [value[keep & (c.group == g)] for g in dict.fromkeys(c.group)]
    return float(np.mean([v.mean() for v in got if len(v)]))


def hits(flag: np.ndarray, c: Cases) -> dict:
    """What followed on the two sides: share that kept falling (a normal ten-session deviation or more), mean return in %."""
    fell, res = (c.y <= -1).astype(float), {}
    for k, keep in (("bad", flag == 1), ("good", flag == 0), ("all", np.isfinite(flag))):  # fmt: skip
        res[k] = {
            "cases": int(keep.sum()),
            "falls": sum(separate(c.at[keep & (c.fund == f)]) for f in np.unique(c.fund)),  # fmt: skip
            "kept_falling": 100 * by_group_mean(fell, c, keep),
            "lost": 100 * by_group_mean((c.pct < 0).astype(float), c, keep),
            "mean_pct": by_group_mean(c.pct, c, keep),
            "mean_y": by_group_mean(c.y, c, keep),
        }
    return res


def years_left_out(x: dict[str, np.ndarray], c: Cases) -> tuple[np.ndarray, list[dict]]:
    """Each year's cases judged with feature, side and medians of the other years (11 sessions cut at each edge)."""
    year, v = c.date.year.to_numpy(), values(x, c)
    flag, used = np.full(len(c.at), np.nan), []
    for y in np.unique(year):
        inside = np.flatnonzero(c.days.year == y)
        away = (c.at < inside[0] - PURGE) | (c.at > inside[-1] + PURGE)
        fit, seen = c.pick(away), v[away]
        mean = read(seen, fit).mean(axis=0)
        j = int(np.argmax(np.abs(mean)))
        mid = medians(seen, fit, j)
        here = year == y
        flag[here] = bad_side(v, c, j, np.sign(mean[j]), mid)[here]
        used.append({"year": int(y), "feature": j, "sign": float(np.sign(mean[j])), "mean": float(mean[j]), "medians": mid})  # fmt: skip
    return flag, used


# ------------------------------------------------------------------------------------------------ the gate
def act_on(value: np.ndarray, line: float, alarms: np.ndarray, first_free: int = 0) -> list[tuple[int, int]]:  # fmt: skip
    """(row of the action, number of its alarm): the recorded waiting rule of IDEA-094 with ``line`` in place of 1.10.

    At the first close within ten sessions of an alarm at or above the line; then 20 sessions; one at a time.
    """
    out, free, n = [], first_free, len(value)
    for a, i in enumerate(alarms):
        for t in range(max(int(i), free), min(int(i) + WAIT + 1, n - GATE_HOLD - 1)):
            if value[t] >= line:
                out.append((t, a))
                free = t + GATE_HOLD + 1
                break
    return out


def same_number(value: np.ndarray, alarms: np.ndarray, number: int) -> tuple[float, list[tuple[int, int]]]:  # fmt: skip
    """The highest line that gives ``number`` actions (the nearest larger number when none gives it exactly)."""
    near = np.unique(np.concatenate([np.arange(i, min(i + WAIT + 1, len(value))) for i in alarms]))  # fmt: skip
    levels = np.unique(value[near][np.isfinite(value[near])])[::-1]
    over = None
    for line in levels:
        got = act_on(value, line, alarms)
        if len(got) == number:
            return float(line), got
        if over is None and len(got) > number:
            over = (float(line), got)
    return over or (float(levels[-1]), act_on(value, levels[-1], alarms))


def without_the_best(rows: np.ndarray, paid: np.ndarray) -> float:
    """F of IDEA-093: gains over losses once the episode that paid most is gone (42 sessions apart = another episode)."""
    if not len(rows):
        return 0.0
    order = np.argsort(rows)
    rows, paid = np.asarray(rows)[order], np.asarray(paid)[order]
    chain = np.r_[0, np.cumsum(np.diff(rows) > APART)]
    total = np.bincount(chain, weights=paid)
    left = paid[chain != int(np.argmax(total))]
    lost = -left[left < 0].sum()
    return float(left[left > 0].sum() / lost) if lost > 0 else float("inf")
