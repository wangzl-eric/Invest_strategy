"""When is a sell-off over (G248, DX181): the falls, the false ends, the credit widenings and each sign's firing dates.

Every rule here is the lead's plan of 2026-12-22 15:35, fixed before any sign was looked at (``exploration_plan.md``).
Description only: no later return after a sign is averaged or sorted by it. Nothing before 1993, nothing after
2025-09-30. ``python knowledge/studies/2026-12-22_exploration_selloff-end/selloff_end.py`` writes ``data/results.json``.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from core.paths import shared_root

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
LAKE = shared_root() / "data_lake/clean"
START, CUT = pd.Timestamp("1993-01-29"), pd.Timestamp("2025-09-30")

FALL = 0.10  # a fall: close this far below the 252-session high
REBOUND = 0.10  # a false end: a low the index leaves by this much and later breaks
FRAC = 1 / 3  # "past its peak": this share of the rise given back
WIDEN = 1.00  # a credit widening: BAA10Y up by this many percentage points

SECTORS = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]

#: the sign's key, its Chinese name, whether it is a "past its peak" sign
SIGNS = {
    "vix": "VIX 过顶",
    "term": "VIX 跌回 VIX3M 之下",
    "rv": "实际波动过顶",
    "sector": "行业不再创新低",
    "volume": "成交额过顶",
    "spread": "信用利差过顶",
    "cut": "第一次降息",
    "facility": "第一个应急措施",
    "insider": "内部人买入一年最多",
}
PEAK_SIGNS = ["vix", "rv", "volume", "spread"]

#: FOMC target cuts, on the day announced (federalreserve.gov/monetarypolicy/openmarket.htm and its archive)
CUTS = [
    "1998-09-29", "1998-10-15", "1998-11-17", "2001-01-03", "2007-09-18", "2007-10-31", "2019-07-31",
    "2019-09-18", "2019-10-30", "2020-03-03", "2024-09-18", "2024-11-07", "2024-12-18", "2025-09-17",
]  # fmt: skip
CUT_SOURCE = "https://www.federalreserve.gov/monetarypolicy/openmarket.htm"

_PR = "https://www.federalreserve.gov/newsevents/pressreleases/monetary"
#: liquidity facilities, swap lines and market-wide operations outside the ordinary rate tool
FACILITIES = [
    ("2001-09-17", "911 之后“按需大量供应流动性”", "https://www.federalreserve.gov/boarddocs/press/general/2001/20010917/"),
    ("2007-12-12", "定期拍卖工具 TAF 与央行互换", _PR + "20071212a.htm"),
    ("2010-05-09", "重开美元互换额度", _PR + "20100509a.htm"),
    ("2011-11-30", "下调美元互换价格", _PR + "20111130a.htm"),
    ("2020-03-15", "央行联合加量美元互换", _PR + "20200315c.htm"),
    ("2023-03-12", "银行定期融资计划 BTFP", _PR + "20230312a.htm"),
]  # fmt: skip
#: the Fed's announcements of new asset purchases; FACILITIES holds only the first measure of a fall, these are larger
PURCHASES = [
    ("2008-11-25", "最多 6000 亿美元机构债和房贷债", _PR + "20081125b.htm"),
    ("2009-03-18", "再买最多 8500 亿美元机构债和房贷债、3000 亿美元长期国债", _PR + "20090318a.htm"),
    ("2010-11-03", "再买 6000 亿美元长期国债", _PR + "20101103a.htm"),
    ("2011-09-21", "买 4000 亿美元长期国债，卖掉同样多的短期国债", _PR + "20110921a.htm"),
    ("2020-03-15", "至少 5000 亿美元国债和 2000 亿美元房贷债，利率降到零", _PR + "20200315a.htm"),
    ("2020-03-23", "国债和房贷债按需要的数量买，并设立两个买公司债的工具", _PR + "20200323b.htm"),
]  # fmt: skip

#: one sentence on what set each fall off, keyed by the month of the price high
TRIGGERS = {
    "1997-02": ("联储 3 月加息，担心通胀", "https://www.federalreserve.gov/boarddocs/press/general/1997/19970325/"),
    "1997-10": ("亚洲货币危机传到香港股市", "https://www.federalreserve.gov/fomc/minutes/19971112.htm"),
    "1998-07": ("俄罗斯违约，随后 LTCM 濒临倒闭", "https://www.federalreserve.gov/fomc/minutes/19980818.htm"),
    "1999-07": ("联储连续加息", "https://www.federalreserve.gov/boarddocs/press/general/1999/19990824/"),
    "2000-03": ("科技股泡沫破裂，随后衰退和 911", "https://www.federalreserve.gov/boarddocs/press/general/2001/20010103/"),
    "2007-10": ("房贷危机，随后金融危机", _PR + "20070817b.htm"),
    "2010-04": ("欧洲主权债务危机（希腊）", _PR + "20100509a.htm"),
    "2011-04": ("欧债危机扩散，美国主权评级下调", _PR + "20110921a.htm"),
    "2015-07": ("人民币贬值、油价和新兴市场", _PR + "20150917a.htm"),
    "2018-01": ("波动率一天翻倍，做空波动的产品清盘", "https://www.bis.org/publ/qtrpdf/r_qt1803a.htm"),
    "2018-09": ("联储加息和中美贸易战", "https://www.federalreserve.gov/monetarypolicy/fomcminutes20181219.htm"),
    "2020-02": ("新冠疫情", _PR + "20200303a.htm"),
    "2022-01": ("高通胀和快速加息", _PR + "20220615a.htm"),
    "2025-02": ("对等关税", "https://www.federalreserve.gov/monetarypolicy/fomcminutes20250507.htm"),
}  # fmt: skip


# ------------------------------------------------------------------------------------------------------------ inputs
def _bars(symbol: str) -> pd.DataFrame:
    f = pd.read_parquet(
        LAKE / f"yfinance/bars/etf_us/1d/symbol={symbol}/part-000.parquet"
    )
    f.index = pd.DatetimeIndex(f["session_date"])
    f = f.sort_index()
    return f[(f.index >= START) & (f.index <= CUT)]


def _fred(series: str) -> pd.Series:
    f = pd.read_parquet(
        LAKE / f"fred/macro/global/native/series_id={series}/part-000.parquet"
    )
    x = (
        f.set_index(pd.DatetimeIndex(f["date"]))["value"]
        .astype(float)
        .dropna()
        .sort_index()
    )
    return x[(x.index >= "1993-01-01") & (x.index <= CUT)]


def _vol(symbol: str) -> pd.Series:
    import pyarrow.parquet as pq

    root = LAKE / "cboe/bars/vol_indices/1d/table=daily"
    files = [
        p
        for p in root.rglob("*.parquet")
        if f"symbol={symbol}" in p.as_posix().split("/")
    ]
    f = pd.concat([pq.ParquetFile(p).read().to_pandas() for p in files])
    x = (
        f.set_index(pd.DatetimeIndex(f["session_date"]))["close"]
        .astype(float)
        .dropna()
        .sort_index()
    )
    return x[(x.index >= START) & (x.index <= CUT)]


def insider_breadth(sessions: pd.DatetimeIndex) -> pd.Series:
    """IDEA-112's monthly series: the share of active firms whose officers or directors bought, by filing date."""
    cache = DATA / "insider_breadth.csv"
    if cache.exists():
        return pd.read_csv(cache, index_col=0, parse_dates=True).iloc[:, 0]
    folder = HERE.parent / "2026-12-21_eda_insider-market-tilt"
    spec = importlib.util.spec_from_file_location(
        "insiderdata", folder / "insiderdata.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["insiderdata"] = mod
    spec.loader.exec_module(mod)
    b = mod.breadth(mod.filings(), sessions)["b"].dropna()
    DATA.mkdir(exist_ok=True)
    b.to_csv(cache)
    return b


def load() -> dict:
    spy = _bars("SPY")
    days = spy.index
    close = spy["tr_index"].astype(float)
    dollar = spy["close"] * spy["volume"]
    lows, funds = {}, {}
    for s in SECTORS:
        x = funds[s] = _bars(s)["tr_index"].astype(float).reindex(days)
        lows[s] = (x <= x.rolling(63, min_periods=63).min()).where(
            x.rolling(63, min_periods=63).min().notna()
        )
    n_low = pd.DataFrame(lows).sum(axis=1, min_count=len(SECTORS))
    baa = _fred("BAA10Y")
    out = {
        "close": close,
        "vix": _vol("VIX").reindex(days).ffill(limit=3),
        "vix3m": _fred("VXVCLS").reindex(
            days
        ),  # Cboe's three-month index as FRED carries it, from 2007-12
        "rv": close.pct_change().rolling(21, min_periods=21).std() * np.sqrt(252) * 100,
        "volume": dollar.rolling(5, min_periods=5).mean()
        / dollar.rolling(252, min_periods=252).median(),
        "n_low": n_low,
        "funds": pd.DataFrame(funds),
        # a day's spread is published the next day
        "spread": baa.reindex(days.union(baa.index)).ffill().reindex(days).shift(1),
        "spread_dated": baa,
        "dff": _fred("DFF"),
        "insider": insider_breadth(days),
        "IEF": _bars("IEF")["tr_index"].astype(float),
        "TLT": _bars("TLT")["tr_index"].astype(float),
        "USD": _fred("DTWEXBGS"),
    }
    return out


# ------------------------------------------------------------------------------------------------- falls and lows
def falls(close: pd.Series, size: float | None = None) -> list:
    """From a 252-session high, counted once ``size`` below it, over at the next 252-session high."""
    size = FALL if size is None else size
    high = close.rolling(252, min_periods=1).max()
    out, peak, counted = [], close.index[0], False
    for day, value in close.items():
        # an equal close does not move the high: a fall starts on the first day at that level
        if value >= high[day] and (counted or abs(value - close[peak]) > 1e-9):
            if counted:
                seg = close[peak:day]
                low = seg.idxmin()
                out.append(
                    {
                        "high": peak,
                        "low": low,
                        "end": day,
                        "depth": seg[low] / close[peak] - 1,
                    }
                )
                counted = False
            peak = day
        elif value / close[peak] - 1 <= -size:
            counted = True
    if counted:
        seg = close[peak:]
        low = seg.idxmin()
        out.append(
            {"high": peak, "low": low, "end": None, "depth": seg[low] / close[peak] - 1}
        )
    return out


def false_ends(close: pd.Series, fall: dict, rebound: float | None = None) -> list:
    """Lows of the fall that the index left by ``rebound`` and broke afterwards."""
    rebound = REBOUND if rebound is None else rebound
    seg = close[fall["high"] : fall["low"]]
    running = seg.cummin()
    out = []
    for i in range(1, len(seg) - 1):
        level = seg.iloc[i]
        if level > running.iloc[i]:
            continue
        later = seg.iloc[i + 1 :]
        broke = np.flatnonzero(later.to_numpy() < level)
        if len(broke) and later.iloc[: broke[0]].max() >= level * (1 + rebound):
            out.append(seg.index[i])
    return out


def widenings(baa: pd.Series, size: float | None = None) -> list:
    """BAA10Y up ``size`` from its lowest value of the last 12 months or since the last widening ended."""
    size = WIDEN if size is None else size
    out, since, state = [], baa.index[0], None
    for day, value in baa.items():
        if state is None:
            window = baa[max(since, day - pd.DateOffset(months=12)) : day]
            if value - window.min() >= size - 1e-9:
                state = {
                    "low_day": window.idxmin(),
                    "low": window.min(),
                    "from": day,
                    "peak_day": day,
                    "peak": value,
                }
        else:
            if value > state["peak"]:
                state["peak"], state["peak_day"] = value, day
            elif value <= state["peak"] - 0.5 * (state["peak"] - state["low"]):
                out.append({**state, "end": day})
                state, since = None, day
    if state is not None:
        out.append({**state, "end": None})
    return out


# ------------------------------------------------------------------------------------------------------------- signs
def past_peak(m: pd.Series, start, end, frac: float | None = None) -> list:
    """Fires when the measure has given back ``frac`` of its rise from the episode's first day; a new high re-arms it."""
    frac = FRAC if frac is None else frac
    seg = m[start:end].dropna()
    if seg.empty or seg.index[0] > start + pd.Timedelta(days=10):
        return []
    base, top, on, out = seg.iloc[0], seg.iloc[0], False, []
    for day, value in seg.items():
        if value > top:
            top, on = value, False
        elif not on and top > base and (top - value) >= frac * (top - base) - 1e-12:
            out.append(day)
            on = True
    return out


def term_cross(vix: pd.Series, vix3m: pd.Series, start, end) -> list:
    """VIX below VIX3M two sessions running after having been above."""
    d = pd.DataFrame({"v": vix, "w": vix3m})[start:end].dropna()
    above, below, out = False, 0, []
    for day, row in d.iterrows():
        if row.v >= row.w:
            above, below = True, 0
        else:
            below += 1
            if above and below == 2:
                out.append(day)
                above = False
    return out


def sector_washout(n_low: pd.Series, start, end) -> list:
    """Five or more of nine sector funds at a 63-session low, then none for five sessions."""
    armed, quiet, out = False, 0, []
    for day, n in n_low[start:end].dropna().items():
        if n >= 5:
            armed, quiet = True, 0
        elif n == 0:
            quiet += 1
            if armed and quiet == 5:
                out.append(day)
                armed = False
        else:
            quiet = 0
    return out


def first_on(dates: list, days: pd.DatetimeIndex, start, end) -> list:
    for d in dates:
        i = days.searchsorted(pd.Timestamp(d))
        if i < len(days) and start < days[i] <= end:
            return [days[i]]
    return []


def insider_high(b: pd.Series, start, end) -> list:
    """Month-ends at which the insider breadth is the highest of the last twelve month-ends."""
    top = b.rolling(12, min_periods=12).max()
    return list(b[(b >= top) & (b.index > start) & (b.index <= end)].index)


def first_available(d: dict) -> dict:
    """The first day each sign could have fired."""
    days = d["close"].index
    return {
        "vix": days[0],
        "term": d["vix3m"].first_valid_index(),
        "rv": d["rv"].first_valid_index(),
        "sector": d["n_low"].first_valid_index(),
        "volume": d["volume"].first_valid_index(),
        "spread": d["spread"].first_valid_index(),
        "cut": days[0],
        "facility": days[0],
        "insider": d["insider"].rolling(12).max().first_valid_index(),
    }


def firings(d: dict, start, end, frac: float | None = None) -> dict:
    """Every firing of every sign in (start, end]; None where the sign has no data for the episode."""
    frac = FRAC if frac is None else frac
    days = d["close"].index
    end = end or days[-1]
    have = first_available(d)
    partial = {"term", "insider"}  # state signs: they can start inside an episode
    out = {}
    for k in SIGNS:
        if have[k] > (end if k in partial else start):
            out[k] = None
        elif k in PEAK_SIGNS:
            out[k] = past_peak(d[k], start, end, frac)
        elif k == "term":
            out[k] = term_cross(d["vix"], d["vix3m"], start, end)
        elif k == "sector":
            out[k] = sector_washout(d["n_low"], start, end)
        elif k == "cut":
            out[k] = first_on(CUTS, days, start, end)
        elif k == "facility":
            out[k] = first_on([f[0] for f in FACILITIES], days, start, end)
        else:
            out[k] = insider_high(d["insider"], start, end)
    return out


def standing(d: dict, sign: str, fired: list, start, day) -> bool:
    """Is a sign that fired earlier still on at ``day`` (not withdrawn since)?"""
    before = [f for f in fired if f <= day]
    if not before:
        return False
    last = before[-1]
    if sign in PEAK_SIGNS:
        m = d[sign]
        return not m[last:day].max() > m[start:last].max()
    if sign == "term":
        x = d["vix"][last:day] - d["vix3m"][last:day]
        return not (x >= 0).any()
    if sign == "sector":
        return not (d["n_low"][last:day] >= 5).any()
    return True  # an event or a month-end reading stays


def score(close: pd.Series, fall: dict, fired: list) -> list:
    """Each firing against the fall's final low: sessions from it, price above it, whether a lower low followed."""
    days = close.index
    low = days.get_loc(fall["low"])
    out = []
    for f in fired:
        i = days.get_loc(f)
        so_far = close[fall["high"] : f].min()
        after = close[f : fall["end"] or days[-1]].iloc[1:]
        out.append(
            {
                "date": f,
                "from_low": int(i - low),
                "above_pct": float((close.iloc[i] / close[fall["low"]] - 1) * 100),
                "lower_followed": bool((after < so_far).any()),
                "down_pct": float((close.iloc[i] / close[fall["high"]] - 1) * 100),
            }
        )
    return out


# ------------------------------------------------------------------------------------------------------------ report
def cause(d: dict, cycles: pd.DataFrame, fall: dict) -> dict:
    """Recession: an NBER recession month between high and low. Tightening: DFF 50 bp up into the high or over the fall."""
    from knowledge.shared.eda.explore import recession_months

    months = pd.period_range(fall["high"], fall["low"], freq="M")
    rec = bool(recession_months(cycles, months).any())
    dff = d["dff"]
    at_high = dff.asof(fall["high"])
    before = dff.asof(fall["high"] - pd.DateOffset(months=6))
    tight = bool(
        at_high - before >= 0.5 - 1e-9 or dff.asof(fall["low"]) - at_high >= 0.5 - 1e-9
    )
    name = "、".join([n for n, on in (("衰退", rec), ("紧缩", tight)) if on]) or "冲击"
    return {
        "recession": rec,
        "tightening": tight,
        "name": name,
        "dff_into": float(at_high - before),
        "dff_over": float(dff.asof(fall["low"]) - at_high),
    }


def move(x: pd.Series, a, b):
    s, e = x[:a], x[:b]
    if s.empty or e.empty or x.index[0] > a:
        return None
    return float((e.iloc[-1] / s.iloc[-1] - 1) * 100)


def reading(d: dict, fall: dict, fired: dict, day) -> dict:
    """What a sign and its measure showed around a low: fired within 10 sessions, standing, and the measure's level."""
    days = d["close"].index
    after = days[min(days.get_loc(day) + 10, len(days) - 1)]
    out = {}
    for k, f in fired.items():
        if f is None or first_available(d)[k] > day:
            out[k] = None
        elif any(day <= x <= after for x in f):
            out[k] = "fired"
        elif standing(d, k, f, fall["high"], after):
            out[k] = "standing"
        else:
            out[k] = "none"
    levels = {}
    for k, series in (
        ("vix", "vix"),
        ("rv", "rv"),
        ("sector", "n_low"),
        ("volume", "volume"),
        ("spread", "spread"),
    ):
        v = d[series][day:after]
        levels[k] = None if pd.isna(d[series].get(day, np.nan)) else float(v.iloc[0])
    return {
        "date": day,
        "state": out,
        "level": levels,
        "down_pct": float((d["close"][day] / d["close"][fall["high"]] - 1) * 100),
    }


# ------------------------------------------------------------- how far the one clue goes, and the large purchases
def clue(d: dict) -> dict:
    """The sector count at a new low against the low before it: measured in other ways, then read day by day.

    Added by the research lead on 2026-12-22 after the count itself was known. It asks how much the count depends on the
    63-session window and what a reader would have seen at the time. No return after a day enters.
    """
    close, funds = d["close"], d["funds"]
    days = close.index

    def at_low(w: int, near: float = 0.0) -> pd.Series:
        m = funds.rolling(w, min_periods=w).min()
        return (funds <= m * (1 + near)).sum(axis=1).where(m.notna().all(axis=1))

    count = at_low(63)
    under_high = 1 - funds / funds.rolling(63, min_periods=63).max()
    ways = [
        ("近一个月（21 天）最低的只数", at_low(21)),
        ("近两个月（42 天）最低的只数", at_low(42)),
        ("近三个月（63 天）最低的只数：本页用的", count),
        ("近半年（126 天）最低的只数", at_low(126)),
        ("近一年（252 天）最低的只数", at_low(252)),
        ("近三个月最低，取最近五天里最多的一天", count.rolling(5).max()),
        ("离近三个月最低不到 2% 的只数", at_low(63, 0.02)),
        ("九只基金离各自三个月高点平均多深", under_high.mean(axis=1, skipna=False)),
    ]
    legs = []
    for f in falls(close):
        lows = false_ends(close, f)
        legs += [
            {"from": a, "to": b, "final": b == f["low"], "low": f["low"]}
            for a, b in zip(lows, lows[1:] + [f["low"]])
        ]
    out = {"ways": [], "legs": []}
    for words, x in ways:
        got = {True: [0, 0], False: [0, 0]}
        for g in legs:
            if pd.notna(x[g["from"]]) and pd.notna(x[g["to"]]):
                got[g["final"]][0] += bool(x[g["to"]] < x[g["from"]])
                got[g["final"]][1] += 1
        out["ways"].append({"name": words, "true": got[True], "false": got[False]})
    for g in legs:
        seg = close[g["from"] : g["to"]]
        new_low = seg.index[1:][
            seg.iloc[1:].to_numpy() < seg.cummin().shift(1).iloc[1:].to_numpy()
        ]
        seen = [x for x in new_low if count[x] < count[g["from"]]]
        out["legs"].append(
            {
                **g,
                "new_lows": len(new_low),
                "seen": [
                    {
                        "date": x,
                        "to_final": int(days.get_loc(g["low"]) - days.get_loc(x)),
                        "still_to_fall": float((1 - close[g["low"]] / close[x]) * 100),
                    }
                    for x in seen
                ],
            }
        )
    out["seen"] = {
        k: [
            sum(bool(g["seen"]) for g in out["legs"] if g["final"] == final),
            sum(g["final"] == final for g in out["legs"]),
        ]
        for k, final in (("true", True), ("false", False))
    }
    return out


def purchases(close: pd.Series) -> list:
    """Each purchase announcement inside a fall: sessions from its final low, and whether a lower low followed."""
    out = []
    for f in falls(close):
        end = f["end"] or close.index[-1]
        inside = [
            p for p in PURCHASES if f["high"] < pd.Timestamp(p[0]) <= end
        ]  # the high's own day excluded, as for the other events
        for day, words, url in inside:
            at = close.index[close.index.searchsorted(pd.Timestamp(day))]
            lows = [x for x in false_ends(close, f) + [f["low"]] if x <= at]
            out.append(
                {
                    **score(close, f, [at])[0],
                    "announced": day,
                    "words": words,
                    "url": url,
                    "low": f["low"],
                    "after_low": lows[-1] if lows else None,
                    "sessions_after": (
                        int(close.index.get_loc(at) - close.index.get_loc(lows[-1]))
                        if lows
                        else None
                    ),
                }
            )
    return out


def results() -> dict:
    from knowledge.shared.eda.explore import nber_cycles

    d = load()
    close, days, cycles = d["close"], d["close"].index, nber_cycles()
    out = {"falls": [], "widenings": [], "available": first_available(d)}
    out["clue"], out["purchases"] = clue(d), purchases(close)
    for f in falls(close):
        fired = firings(d, f["high"], f["end"])
        key = f["high"].strftime("%Y-%m")
        out["falls"].append(
            {
                **f,
                "key": key,
                "length": int(days.get_loc(f["low"]) - days.get_loc(f["high"])),
                "cause": cause(d, cycles, f),
                "trigger": TRIGGERS.get(key),
                "IEF": move(d["IEF"], f["high"], f["low"]),
                "TLT": move(d["TLT"], f["high"], f["low"]),
                "USD": move(d["USD"], f["high"], f["low"]),
                "signs": {
                    k: None if v is None else score(close, f, v)
                    for k, v in fired.items()
                },
                "other_fracs": {
                    str(q): {
                        k: score(
                            close,
                            f,
                            past_peak(d[k], f["high"], f["end"] or days[-1], q),
                        )
                        for k in PEAK_SIGNS
                    }
                    for q in (0.2, 0.5)
                },
                "false_lows": [reading(d, f, fired, x) for x in false_ends(close, f)],
                "true_low": reading(d, f, fired, f["low"]),
            }
        )
    for w in widenings(d["spread_dated"]):
        start = days[days.searchsorted(w["low_day"])]
        end = (
            days[min(days.searchsorted(w["end"]), len(days) - 1)]
            if w["end"] is not None
            else days[-1]
        )
        peak = days[min(days.searchsorted(w["peak_day"]), len(days) - 1)]
        fired = firings(d, start, end)
        x = d["spread_dated"]
        rows = {}
        for k, v in fired.items():
            rows[k] = (
                None
                if v is None
                else [
                    {
                        "date": day,
                        "from_peak": int(days.get_loc(day) - days.get_loc(peak)),
                        "wider_followed": bool(
                            (
                                x[day : w["end"] or days[-1]].iloc[1:]
                                > x[w["low_day"] : day].max()
                            ).any()
                        ),
                    }
                    for day in v
                ]
            )
        out["widenings"].append({**w, "signs": rows})
    return out


# ------------------------------------------------------------------------------------------------------------ counts
TREND = {
    "tsmom_12_1_track_a": "12-1 动量",
    "ewmac_multi_track_a": "均线趋势",
    "breakout_multi_track_a": "突破趋势",
}
GIVE_BACK = {"2009": ("2009-03-09", "2009-12-31"), "2023": ("2023-01-01", "2025-04-30")}


def trend_books() -> dict:
    """The three recorded trend books over the two stretches in which they gave back (gross, from their saved runs)."""
    folder = HERE.parent / "2026-12-22_exploration_change-not-level"
    sys.path.insert(0, str(folder))
    import change_not_level as c  # G250's reading of a recorded run

    out = {}
    for name, words in TREND.items():
        _, _, w, r, _, _ = c.book(name)
        total = c.split(w, r)[0]["total"]
        out[name] = {"name": words}
        for k, (a, b) in GIVE_BACK.items():
            part = total[a : min(pd.Timestamp(b), CUT)]
            out[name][k] = float(((1 + part).prod() - 1) * 100) if len(part) else None
    return out


def summary(r: dict) -> dict:
    """Counts over the falls and the lows. No return after a sign enters any of them."""
    signs = {}
    false_lows = [x for f in r["falls"] for x in f["false_lows"]]
    true_lows = [f["true_low"] for f in r["falls"]]
    for k in SIGNS:
        have = [f for f in r["falls"] if f["signs"][k] is not None]
        early = [[x for x in f["signs"][k] if x["from_low"] < 0] for f in have]
        row = {
            "falls": len(have),
            "early_falls": sum(bool(e) for e in early),
            "early_firings": sum(len(e) for e in early),
            "early_before_10": sum(
                x["down_pct"] > -FALL * 100 for e in early for x in e
            ),
            "within10": sum(f["true_low"]["state"][k] == "fired" for f in have),
            "standing": sum(f["true_low"]["state"][k] == "standing" for f in have),
            "later": sum(
                f["true_low"]["state"][k] == "none"
                and any(x["from_low"] > 10 for x in f["signs"][k])
                for f in have
            ),
        }
        row["never"] = row["falls"] - row["within10"] - row["standing"] - row["later"]
        for label, lows in (("false", false_lows), ("true", true_lows)):
            got = [x["state"][k] for x in lows if x["state"][k] is not None]
            row[label] = {
                "n": len(got),
                **{s: got.count(s) for s in ("fired", "standing", "none")},
            }
        signs[k] = row
    # a new low against the low before it: how many readings were lower, at lows that failed and at lows that held
    pairs = {
        k: {"false": [0, 0], "true": [0, 0]}
        for k in ("vix", "rv", "sector", "volume", "spread")
    }
    for f in r["falls"]:
        seq = f["false_lows"] + ([f["true_low"]] if f["false_lows"] else [])
        for i in range(1, len(seq)):
            kind = "true" if i == len(seq) - 1 else "false"
            for k, got in pairs.items():
                a, b = seq[i - 1]["level"][k], seq[i]["level"][k]
                if a is not None and b is not None:
                    got[kind][0] += b < a
                    got[kind][1] += 1
    fracs = {}
    for q in ("0.2", "0.333", "0.5"):
        fracs[q] = {}
        for k in PEAK_SIGNS:
            lists = [
                (f["signs"][k] if q == "0.333" else f["other_fracs"][q][k])
                for f in r["falls"]
                if f["signs"][k] is not None
            ]
            fracs[q][k] = {
                "early_falls": sum(any(x["from_low"] < 0 for x in v) for v in lists),
                "early_firings": sum(x["from_low"] < 0 for v in lists for x in v),
                "within10": sum(
                    any(0 <= x["from_low"] <= 10 for x in v) for v in lists
                ),
            }
    causes = {}
    for group in ("recession", "tightening", "shock"):
        sel = [
            f
            for f in r["falls"]
            if (
                f["cause"][group]
                if group != "shock"
                else not (f["cause"]["recession"] or f["cause"]["tightening"])
            )
        ]
        causes[group] = {"n": len(sel)}
        for k in SIGNS:
            have = [f for f in sel if f["signs"][k] is not None]
            causes[group][k] = {
                "n": len(have),
                "within10": sum(f["true_low"]["state"][k] == "fired" for f in have),
                "early_falls": sum(
                    any(x["from_low"] < 0 for x in f["signs"][k]) for f in have
                ),
            }
    counts = {
        "falls": len(r["falls"]),
        "false_lows": len(false_lows),
        "falls_with_false": sum(bool(f["false_lows"]) for f in r["falls"]),
        "widenings": len(r["widenings"]),
        "recession": causes["recession"]["n"],
        "tightening": causes["tightening"]["n"],
        "shock": causes["shock"]["n"],
    }
    return {
        "signs": signs,
        "pairs": pairs,
        "fracs": fracs,
        "causes": causes,
        "counts": counts,
    }


def _plain(x):
    if isinstance(x, pd.Timestamp):
        return x.strftime("%Y-%m-%d")
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        return float(x)
    raise TypeError(type(x))


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    r = results()
    r = json.loads(json.dumps(r, default=_plain))
    r["summary"] = summary(r)
    r["trend"] = trend_books()
    (DATA / "results.json").write_text(json.dumps(r, ensure_ascii=False, indent=1))
    print("falls", len(r["falls"]))
    for f in r["falls"]:
        print(
            f"{f['high']} {f['low']} {f['depth'] * 100:6.1f} {f['cause']['name']:8} "
            f"false={[x['date'] for x in f['false_lows']]}"
        )
    print("widenings", [(w["low_day"], w["peak_day"]) for w in r["widenings"]])
    print("available", r["available"])
