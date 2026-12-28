"""IDEA-120: a fast and a slow state for shares and for Treasuries, read at every close (goal G317, 2026-12-28).

First of two programs written apart from eda_plan.md. Section numbers below are those of the plan. ``--table`` writes
``table.json``: how often the switches turn and how often the books trade. It holds no return.

    python knowledge/studies/2026-12-28_eda_market-state/market_state.py --table
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, Mapping, Sequence, Tuple

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
FIRST, LAST = pd.Timestamp("1993-01-01"), pd.Timestamp("2025-09-30")
START, END = "2006-08-01", "2021-12-31"
SHARES = {"SPY": 1, "HYG": 1, "GSG": 1}
TREASURIES = {"IEF": 1, "GLD": 1, "GSG": -1}
CLOCKS = {"fast": (15, 1.79), "slow": (87, 0.60)}
MIX = np.array([0.6, 0.4])  # SPY, IEF
VOL_SPAN, NEEDED, WINDOW = 36, 120, 250
TARGET_VOL, CAP, SIZE_DAYS = 0.10, 1.5, 252
BAND, COST, LOAN = 0.125, 0.0002, 0.015


# ---------------------------------------------------------------- data
def load(end: str = END, start: str = "1993-01-01") -> Dict[str, pd.DataFrame]:
    """Closes and opens on the total-return scale, and the bill rate of a day; sessions are SPY's."""
    a, b = pd.Timestamp(start), pd.Timestamp(end)
    if a < FIRST or b > LAST:
        raise ValueError(
            f"only {FIRST.date()} to {LAST.date()} may be read, not {start} to {end}"
        )
    from knowledge.shared.eda.data import load_cash, load_etf_panel

    names = list(dict.fromkeys([*SHARES, *TREASURIES]))
    p = load_etf_panel(names, start=start, clock=end)
    days = p["close"]["SPY"].dropna().index
    raw, op = p["close"].reindex(days), p["open"].reindex(days)
    for n in names:
        have = raw[n].notna() & op[n].notna()
        if not have[have.idxmax() :].all():
            gap = have[have.idxmax() :]
            raise ValueError(f"{n} has no price on {gap.index[~gap][0].date()}")
    ret = p["ret"].reindex(days)
    # total return of the session, split at the open: open x tr_index / close
    level = (1 + ret.fillna(0)).cumprod().where(raw.notna())
    return {
        "close": level,
        "open": op * level / raw,
        "ret": level.pct_change(fill_method=None),
        "cash": load_cash(days, clock=end),
    }


# ---------------------------------------------------------------- section 3: the state
def readings(ret: pd.DataFrame, cash: pd.Series) -> pd.DataFrame:
    """Step A: the day's return above bills in units of the volatility known the session before."""
    vol = ret.ewm(span=VOL_SPAN, min_periods=VOL_SPAN).std().shift(1)
    return ret.sub(cash, axis=0) / vol


def gain(half_life: float) -> float:
    return 1 - 2 ** (-1 / half_life)


def unit(half_life: float) -> float:
    """What pure noise gives an average with this memory (one witness)."""
    k = gain(half_life)
    return float(np.sqrt(k / (2 - k)))


def clock(y: pd.DataFrame, half_life: float) -> pd.DataFrame:
    """Step B: the running average of the readings; it starts from zero at the first reading."""
    k, out = gain(half_life), np.full(y.shape, np.nan)
    m = np.zeros(y.shape[1])
    seen = np.zeros(y.shape[1], bool)
    for t, row in enumerate(y.to_numpy(float)):
        now = np.isfinite(row)
        m = np.where(now, (1 - k) * m + k * np.nan_to_num(row), m)
        seen |= now
        out[t] = np.where(seen, m, np.nan)
    return pd.DataFrame(out, y.index, y.columns)


def score(m: np.ndarray, sign: np.ndarray, corr: np.ndarray, half_life: float) -> float:
    """Step C for one session: the signed average in units of what noise would give."""
    n = len(m)
    spread = float(np.sqrt((np.outer(sign, sign) * corr).sum())) / n
    return float(sign @ m) / n / (unit(half_life) * spread)


def state(y: pd.DataFrame, witnesses: Mapping[str, int], half_life: float) -> pd.Series:
    """Step C for every session; a witness votes from the session after its 120th reading."""
    names = list(witnesses)
    sign = np.array([witnesses[n] for n in names], float)
    y = y[names]
    m, v = clock(y, half_life).to_numpy(), y.to_numpy(float)
    votes = np.isfinite(v).cumsum(axis=0) > NEEDED
    out = np.full(len(y), np.nan)
    for t in range(len(y)):
        i = np.flatnonzero(votes[t])
        if len(i) == 0:
            continue
        corr = np.eye(len(i))
        if len(i) > 1:
            past = v[max(0, t - WINDOW) : t][:, i]
            corr = pd.DataFrame(past).corr(min_periods=NEEDED).to_numpy(copy=True)
            np.fill_diagonal(corr, 1.0)
        out[t] = score(m[t, i], sign[i], corr, half_life)
    return pd.Series(out, y.index)


def switch(z: pd.Series, c: float) -> pd.Series:
    """Step D: 1 while good, 0 while bad. Bad at -c or below, good again at zero or above; it starts good."""
    good, out = 1.0, []
    for x in z.to_numpy(float):
        if np.isnan(x):
            out.append(np.nan)
            continue
        good = 0.0 if x <= -c else 1.0 if x >= 0 else good
        out.append(good)
    return pd.Series(out, z.index)


def switches(y: pd.DataFrame, many: bool, clocks=CLOCKS) -> pd.DataFrame:
    """The four switches of step 2 (own trend) or step 3 (many assets)."""
    legs = {
        "shares": SHARES if many else {"SPY": 1},
        "treasuries": TREASURIES if many else {"IEF": 1},
    }
    return pd.DataFrame(
        {
            f"{leg} {name}": switch(state(y, w, h), c)
            for leg, w in legs.items()
            for name, (h, c) in clocks.items()
        }
    )


# ---------------------------------------------------------------- section 4: from state to holdings
def fractions(sw: pd.DataFrame) -> pd.DataFrame:
    """f of each leg: half the money per clock."""
    return pd.DataFrame(
        {
            leg: sw[[f"{leg} fast", f"{leg} slow"]].mean(axis=1, skipna=False)
            for leg in ("shares", "treasuries")
        }
    )


def month_ends(days: pd.DatetimeIndex) -> np.ndarray:
    """True on the last session of a month by the exchange calendar, whatever the last row loaded is."""
    from exchange_calendars import get_calendar

    # without a start the calendar silently begins twenty years ago
    after = days[-1] + pd.offsets.MonthEnd(1)
    cal = get_calendar("XNYS", start=days[0], end=after).sessions
    month = cal.to_period("M")
    return days.isin(cal[:-1][month[1:] != month[:-1]].append(cal[-1:]))


def at_month_ends(x):
    """A daily series as it stood at the last month end, held until the next one."""
    return x.where(pd.Series(month_ends(x.index), x.index), axis=0).ffill()


def size(ret: pd.DataFrame) -> pd.Series:
    """L: 10% over the volatility of plain 60/40, read at each month's last close, at most 1.5."""
    plain = (ret[["SPY", "IEF"]] * MIX).sum(axis=1, skipna=False)
    vol = plain.rolling(SIZE_DAYS).std() * np.sqrt(252)
    return at_month_ends((TARGET_VOL / vol).clip(upper=CAP))


def one_session(
    w, target, trade, up_night, up_day, cash_rate, cost=COST
) -> Tuple[float, np.ndarray, np.ndarray]:
    """Book value at the close (1 at the close before), the new weights, and what was traded at the open."""
    held, bills = w * up_night, 1 - w.sum()
    at_open = held.sum() + bills
    new = np.where(trade, target * at_open, held)
    traded = np.abs(new - held)
    interest = bills * (cash_rate + (LOAN / 252 if bills < 0 else 0.0))
    value = (new * up_day).sum() + at_open - new.sum() - cost * traded.sum() + interest
    return value, new * up_day / value, traded


def book(
    data, f: pd.DataFrame, lever: pd.Series, start=START, end=END, cost=COST, into=False
) -> pd.DataFrame:
    """The daily book: decided at a close, traded at the next open, marked at every close.

    A leg trades to its target in full when L was read (month end) and when its f changed; else only beyond the band.
    ``into``: the shares that are cut go into IEF and not into bills (shown beside, decides nothing).
    """
    days = data["close"].index
    legs = ["SPY", "IEF"]
    c, o = data["close"][legs].to_numpy(), data["open"][legs].to_numpy()
    frac = f.to_numpy(float)
    share = MIX * frac
    if into:
        share[:, 1] += MIX[0] * (1 - frac[:, 0])
    target = lever.to_numpy()[:, None] * share
    rate, reads = data["cash"].to_numpy(), month_ends(days)
    a = days.searchsorted(pd.Timestamp(start))
    b = days.searchsorted(pd.Timestamp(end), side="right")
    w, rows = np.zeros(2), []
    for t in range(a, b):
        full = (share[t - 1] != share[t - 2]) | reads[t - 1] | (t == a)
        trade = full | (np.abs(w - target[t - 1]) > BAND)
        value, w, traded = one_session(
            w, target[t - 1], trade, o[t] / c[t - 1], c[t] / o[t], rate[t], cost
        )
        rows.append((value - 1, *w, *traded, *(traded > 0), cost * traded.sum()))
    names = [
        "ret",
        "SPY",
        "IEF",
        "sold or bought SPY",
        "sold or bought IEF",
        "trade SPY",
        "trade IEF",
        "cost",
    ]
    return pd.DataFrame(rows, days[a:b], names)


def period(days: pd.DatetimeIndex, start=START, end=END) -> np.ndarray:
    return (days >= start) & (days <= end)


def fixed_mix(f: pd.DataFrame, inside: np.ndarray) -> pd.DataFrame:
    """The step's average f over the period's closes, held all the time."""
    return pd.DataFrame(
        np.tile(f[inside].mean().to_numpy(), (len(f), 1)), f.index, f.columns
    )


def noisy(ret: pd.DataFrame) -> pd.DataFrame:
    """Is the asset's own volatility at the close above its median of the last 250 sessions, that close included?"""
    vol = ret[["SPY", "IEF"]].ewm(span=VOL_SPAN, min_periods=VOL_SPAN).std()
    mid = vol.rolling(WINDOW, min_periods=NEEDED).median()
    return (vol > mid).where(mid.notna()).set_axis(["shares", "treasuries"], axis=1)


def noise_mix(f: pd.DataFrame, storm: pd.DataFrame, inside: np.ndarray) -> pd.DataFrame:
    """Two fixed amounts per leg: the step's average f over the period's noisy closes, and over its calm ones."""
    out = pd.DataFrame(np.nan, f.index, f.columns)
    for leg in f:
        for state in (0.0, 1.0):
            here = storm[leg] == state
            out.loc[here, leg] = f.loc[here & inside, leg].mean()
    return out


def books(data, clocks=CLOCKS) -> Tuple[pd.DataFrame, Dict[str, pd.DataFrame]]:
    """The eight switches and f of every book of section 4."""
    y, days = readings(data["ret"], data["cash"]), data["close"].index
    inside, storm = period(days), noisy(data["ret"])
    f = {"step 1": pd.DataFrame(1.0, days, ["shares", "treasuries"])}
    sw = {
        step: switches(y, many, clocks)
        for step, many in (("step 2", False), ("step 3", True))
    }
    f["step 2"], f["step 3"] = fractions(sw["step 2"]), fractions(sw["step 3"])
    f["step 2m"] = at_month_ends(f["step 2"])
    for step in ("step 2", "step 2m", "step 3"):
        f[f"fixed mix of {step}"] = fixed_mix(f[step], inside)
        f[f"noise mix of {step}"] = noise_mix(f[step], storm, inside)
    eight = pd.concat([x.add_prefix(f"{step}, ") for step, x in sw.items()], axis=1)
    return eight, f


def save(data, path) -> None:
    """Every number the second program must match, one row per session; nothing is printed."""
    eight, f = books(data)
    lever = size(data["ret"])
    inside = period(data["close"].index)
    out = eight[inside].assign(L=lever[inside])
    for name, frac in f.items():
        b = book(data, frac, lever)
        for col in ("ret", "SPY", "IEF", "trade SPY", "trade IEF"):
            out[f"{col} {name}"] = b[col].astype(float)
    out.to_parquet(path)


# ---------------------------------------------------------------- section 8, part 3: one table without returns
def table(data) -> dict:
    days = data["close"].index
    inside = period(days)
    years = inside.sum() / 252
    eight, f = books(data)
    lever = size(data["ret"])
    out: dict = {
        "sessions": int(inside.sum()),
        "years": round(years, 2),
        "switches": {},
        "trades a year": {},
    }
    for name, s in eight.items():
        turned = (s == 0) & (s.shift(1) == 1)
        out["switches"][name] = {
            "bad turns a year": round(float(turned[inside].sum() / years), 2),
            "share of days bad, %": round(float((s[inside] == 0).mean() * 100), 1),
        }
    differ = (f["step 2"] != f["step 3"])[inside]
    out["sessions on which steps 2 and 3 differ"] = {
        "shares": int(differ["shares"].sum()),
        "treasuries": int(differ["treasuries"].sum()),
        "either": int(differ.any(axis=1).sum()),
    }
    out["average money out, %"] = {
        step: round(float((1 - f[step][inside] @ MIX).mean() * 100), 2)
        for step in ("step 2", "step 2m", "step 3")
    }
    for step in ("step 2", "step 2m", "step 3"):
        b = book(data, f[step], lever)
        out["trades a year"][step] = {
            leg: round(float(b[f"trade {leg}"].sum() / years), 1)
            for leg in ("SPY", "IEF")
        }
    return out


def main(argv: Sequence[str] = ()) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", action="store_true")
    ap.add_argument("--save", metavar="PARQUET")
    a = ap.parse_args(list(argv) or None)
    data = load()
    if a.save:
        save(data, a.save)
    if a.table:
        t = table(data)
        (HERE / "table.json").write_text(json.dumps(t, indent=1) + "\n")
        print(json.dumps(t, indent=1))


if __name__ == "__main__":
    main()
