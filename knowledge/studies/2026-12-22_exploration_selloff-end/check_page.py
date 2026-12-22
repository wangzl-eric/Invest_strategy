"""Check the built G248 page and recount its falls, false lows and widenings. Exit 1 on any mismatch.

(1) each tagged number on the page equals the value in data/results.json; (2) the falls, the false lows and the
credit widenings are counted again here, from the price and yield series, with their own loops; (3) the counts the
conclusion box rests on are counted again from the per-fall records. Shares no code with selloff_end.py.

Usage (repo root): PYTHONPATH=. python knowledge/studies/2026-12-22_exploration_selloff-end/check_page.py
"""

from __future__ import annotations

import json
import sys
from html.parser import HTMLParser
from pathlib import Path

import pandas as pd

from core.paths import shared_root

HERE = Path(__file__).resolve().parent
PAGE = HERE / "data" / "2026-12-22_抛售何时结束_数据探索.html"
J = json.loads((HERE / "data" / "results.json").read_text())
LAKE = Path(shared_root()) / "data_lake" / "clean"
LAST = pd.Timestamp("2025-09-30")
bad: list[str] = []


def expect(cond: bool, words: str) -> None:
    if not cond:
        bad.append(words)


class Tagged(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found: list = []
        self.open = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "span" and "data-src" in a:
            self.open = [a, ""]

    def handle_endtag(self, tag):
        if tag == "span" and self.open is not None:
            self.found.append(self.open)
            self.open = None

    def handle_data(self, data):
        if self.open is not None:
            self.open[1] += data


def saved(path: str):
    x = J
    for k in path.split("/"):
        x = x[int(k)] if isinstance(x, list) else x[k]
    return x


def series(pattern: str, column: str, **where) -> pd.Series:
    files = sorted(LAKE.glob(pattern))
    frame = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    for k, v in where.items():
        frame = frame[frame[k] == v]
    day = "session_date" if "session_date" in frame else "date"
    s = frame.set_index(pd.to_datetime(frame[day]))[column].sort_index()
    return s[~s.index.duplicated(keep="last")].loc["1993-01-01":LAST].dropna()


def recount_falls(p: pd.Series) -> list[dict]:
    """A fall: from the last one-year-high day before a 10% drop, to the next one-year-high day."""
    top = p.rolling(252, min_periods=1).max()
    out, peak, low, inside = [], p.index[0], p.index[0], False
    for day, v in p.items():
        new_high = v >= top[day] and (inside or abs(v - p[peak]) > 1e-9)
        if new_high:
            if inside:
                out.append({"high": peak, "low": low})
            peak, low, inside = day, day, False
            continue
        if v < p[low]:
            low = day
        if v <= p[peak] * 0.9:
            inside = True
    if inside:
        out.append({"high": peak, "low": low})
    return out


def recount_false(p: pd.Series, high: pd.Timestamp, low: pd.Timestamp) -> list[str]:
    """Lows before the final one from which the index rose 10% or more and later fell below them again."""
    seg = p[high:low]
    found, i = [], 0
    while i < len(seg) - 1:
        floor, at = seg.iloc[i], i
        j = i + 1
        while j < len(seg):
            if seg.iloc[j] < floor:
                if seg.iloc[at : j + 1].max() >= floor * 1.1:
                    break
                floor, at = seg.iloc[j], j
            j += 1
        if j >= len(seg):
            break
        found.append(str(seg.index[at].date()))
        i = j
    return found


def recount_wide(s: pd.Series) -> list[str]:
    """Months (from, peak) of the widenings: 1.00 point above the lowest of the last year or since the last one."""
    out, start, open_, low, peak = [], s.index[0], False, None, None
    for i, (day, v) in enumerate(s.items()):
        if not open_:
            window = s.iloc[max(0, i - 251) : i + 1]
            window = window[window.index >= start]
            if v - window.min() >= 1.0 - 1e-9:
                open_, low, peak = True, window.idxmin(), day
        else:
            if v > s[peak]:
                peak = day
            if s[peak] - v >= (s[peak] - s[low]) / 2 - 1e-9:
                out.append(f"{low:%Y-%m} {peak:%Y-%m}")
                open_, start = False, day
    if open_:
        out.append(f"{low:%Y-%m} {peak:%Y-%m}")
    return out


def main() -> None:
    page = PAGE.read_text()
    t = Tagged()
    t.feed(page)
    expect(len(t.found) > 300, f"only {len(t.found)} tagged numbers found")
    for a, shown in t.found:
        v = saved(a["data-src"])
        want = (
            "—"
            if v is None
            else (
                str(v)
                if a["data-fmt"] == "s"
                else format(v, a["data-fmt"]).replace("-", "−")
            )
        )
        expect(shown == want, f"{a['data-src']}: page {shown}, saved {want}")

    price = series("yfinance/bars/etf_us/1d/symbol=SPY/*.parquet", "tr_index")
    falls = recount_falls(price)
    mine = [(str(f["high"].date()), str(f["low"].date())) for f in falls]
    theirs = [(f["high"], f["low"]) for f in J["falls"]]
    expect(mine == theirs, f"falls differ: {sorted(set(mine) ^ set(theirs))}")
    for f, g in zip(falls, J["falls"]):
        again = recount_false(price, f["high"], f["low"])
        kept = [x["date"] for x in g["false_lows"]]
        expect(
            again == kept, f"false lows of {g['high']}: recount {again}, page {kept}"
        )

    spread = series("fred/macro/global/native/series_id=BAA10Y/*.parquet", "value")
    wide = recount_wide(spread)
    kept = [f"{w['low_day'][:7]} {w['peak_day'][:7]}" for w in J["widenings"]]
    expect(wide == kept, f"widenings differ: recount {wide}, page {kept}")

    for k, row in J["summary"]["signs"].items():
        have = [f for f in J["falls"] if f["signs"][k] is not None]
        early = sum(any(x["from_low"] < 0 for x in f["signs"][k]) for f in have)
        right = sum(any(0 <= x["from_low"] <= 10 for x in f["signs"][k]) for f in have)
        expect(
            (len(have), early, right)
            == (row["falls"], row["early_falls"], row["within10"]),
            f"counts of {k}",
        )
        expect(
            row["within10"] + row["standing"] + row["later"] + row["never"]
            == row["falls"],
            f"split of {k}",
        )
        fired = sum(
            any(
                0
                <= (
                    price.index.get_loc(pd.Timestamp(x["date"]))
                    - price.index.get_loc(low)
                )
                <= 10
                for x in v
            )
            for f in have
            for v in [f["signs"][k]]
            for low in [pd.Timestamp(y["date"]) for y in f["false_lows"]]
        )
        expect(
            fired == row["false"]["fired"],
            f"{k} after false lows: recount {fired}, page {row['false']['fired']}",
        )

    # the clue read on the day (table 8), and the purchase announcements (table 4)
    sectors = "XLB XLE XLF XLI XLK XLP XLU XLV XLY".split()
    count = pd.Series(0, index=price.index)
    for s in sectors:
        x = series(f"yfinance/bars/etf_us/1d/symbol={s}/*.parquet", "tr_index")
        x = x.reindex(price.index)
        count += (x == x.rolling(63).min()).astype(int)
    legs = []
    for g in J["falls"]:
        lows = [pd.Timestamp(x["date"]) for x in g["false_lows"]]
        for a, b in zip(lows, lows[1:] + [pd.Timestamp(g["low"])]):
            floor, seen = price[a], []
            for day, v in price[a:b].iloc[1:].items():
                if v < floor:
                    floor = v
                    if count[day] < count[a]:
                        seen.append(str(day.date()))
            legs.append(seen)
    kept = [[x["date"] for x in g["seen"]] for g in J["clue"]["legs"]]
    expect(legs == kept, f"days with the clue: recount {legs}, page {kept}")
    for x in J["purchases"]:
        i = price.index.searchsorted(pd.Timestamp(x["announced"]))
        g = next(g for g in J["falls"] if g["low"] == x["low"])
        away = i - price.index.get_loc(pd.Timestamp(x["low"]))
        later = price[i + 1 :][: pd.Timestamp(g["end"])].min()
        expect(away == x["from_low"], f"sessions of {x['announced']}")
        if away < -1:
            so_far = price[pd.Timestamp(g["high"]) : price.index[i]].min()
            expect(
                (later < so_far) == x["lower_followed"],
                f"lower low after {x['announced']}",
            )

    print(f"{len(t.found)} tagged numbers, {len(mine)} falls, {sum(len(g['false_lows']) for g in J['falls'])} false lows,"
          f" {len(wide)} widenings")  # fmt: skip
    if bad:
        print("\n".join(bad[:30]))
        sys.exit(1)
    print("all match")


if __name__ == "__main__":
    main()
