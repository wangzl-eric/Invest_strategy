"""IDEA-068: linked sets, the score, and the same-window measures of eda_plan.md (and its amendment of 2026-12-22).

2026-12-22: researcher session rf-team-g160-bond-state (G266). Everything here is known at the month-end it is
keyed to; no function reads a return after that date (the forward return of the two looks is run_look's own).
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda.data import load_etf_panel

START, SAMPLE_START = "2000-01-01", "2001-01-01"
WINDOW, MIN_OBS, K, COPY, MONTH = 252, 200, 5, 0.95, 21

US_STYLE = "SPY IWM QUAL USMV IWD IWN IWO IJH RSP MTUM SCHD".split()
US_SECTOR = "XLK XLF XLE XLV XLI XLY XLP XLU XLB IYR VOX".split()
US_INDUSTRY = (
    "SMH IGV FDN CIBR SKYY KBE KRE KIE XBI IHI XHB XRT ITA IYT XOP OIH AMLP XME".split()
)
COUNTRY_NO_OVERLAP = "EEM EWJ INDA FXI EWT EWY EWA EWH EWS AAXJ VNM KSA EIDO".split()
COUNTRY_PART = "EFA VGK EWU EWG EWQ EWL EWI EWP EZA".split()
COUNTRY_SAME = "EWC EWZ EWW ILF".split()
GLOBAL_THEME = "MOO KWEB GDX GDXJ SILJ COPX URA ICLN LIT IGF BOTZ".split()

US = US_STYLE + US_SECTOR + US_INDUSTRY
COUNTRY = COUNTRY_NO_OVERLAP + COUNTRY_PART + COUNTRY_SAME
UNIVERSE = US + COUNTRY + GLOBAL_THEME

GROUPS = {  # the five groups of the descriptive part
    "US style": US_STYLE,
    "US sectors": US_SECTOR,
    "US industries": US_INDUSTRY,
    "Countries": COUNTRY,
    "Global themes": GLOBAL_THEME,
}
SPLIT = {  # the split of the first row (amendment item 5)
    "all": UNIVERSE,
    "us": US,
    "country": COUNTRY,
    "country_no_overlap": COUNTRY_NO_OVERLAP,
    "country_part_overlap": COUNTRY_PART,
    "country_same_hours": COUNTRY_SAME,
    "global_theme": GLOBAL_THEME,
}


def total_return(ret: pd.DataFrame, n: int) -> pd.DataFrame:
    """Compounded return over the n sessions to t."""
    return np.expm1(np.log1p(ret).rolling(n, min_periods=n).sum())


def month_ends(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    s = index.to_series()
    return pd.DatetimeIndex(s.groupby(index.to_period("M")).max().values)


def linked_set(window: pd.DataFrame) -> dict:
    """{name: [up to K names]}: the highest daily correlations in the window, near-copies left out."""
    ok = window.columns[window.notna().sum() >= MIN_OBS]
    c = window[ok].corr(min_periods=MIN_OBS)
    out, copies = {}, {}
    for name in ok:
        row = c[name].drop(name).dropna()
        copies[name] = int((row >= COPY).sum())
        out[name] = list(row[row < COPY].nlargest(K).index)
    return {"links": out, "copies": copies}


def corr_cols(x: np.ndarray, y: np.ndarray, min_n: int) -> np.ndarray:
    """Column-by-column correlation of two arrays of the same shape, pairs with a NaN left out."""
    m = ~(np.isnan(x) | np.isnan(y))
    n = m.sum(axis=0).astype(float)
    x0, y0 = np.where(m, x, 0.0), np.where(m, y, 0.0)
    with np.errstate(invalid="ignore", divide="ignore"):
        mx, my = x0.sum(0) / n, y0.sum(0) / n
        dx, dy = np.where(m, x - mx, 0.0), np.where(m, y - my, 0.0)
        r = (dx * dy).sum(0) / np.sqrt((dx**2).sum(0) * (dy**2).sum(0))
    r[n < min_n] = np.nan
    return r


def blocks(x: np.ndarray, k: int) -> np.ndarray:
    """Non-overlapping k-session compounded returns, the last block ending on the last row."""
    n = len(x) // k
    cut = np.log1p(x[len(x) - n * k :])
    return np.expm1(cut.reshape(n, k, x.shape[1]).sum(axis=1))


def linked_mean(r: np.ndarray, cols: list, links: dict) -> np.ndarray:
    """Days × names: the mean daily return of each name's linked set (NaN with no link)."""
    at = {c: j for j, c in enumerate(cols)}
    out = np.full_like(r, np.nan)
    for name, members in links.items():
        if len(members) < 3:
            continue
        sub = r[:, [at[m] for m in members]]
        have = (~np.isnan(sub)).sum(axis=1)
        with np.errstate(invalid="ignore"):
            out[:, at[name]] = np.where(
                have > 0, np.nansum(sub, axis=1) / np.maximum(have, 1), np.nan
            )
    return out


def weekly_minus_daily(own: np.ndarray, other: np.ndarray):
    """(daily corr, 5-session corr) per name over one window."""
    return corr_cols(own, other, MIN_OBS), corr_cols(
        blocks(own, 5), blocks(other, 5), 40
    )


def build(panel: dict) -> SimpleNamespace:
    """Month-end tables from a panel with ``ret``, ``close``, ``volume`` (date × ticker)."""
    ret = panel["ret"]
    cols = list(ret.columns)
    r21 = total_return(ret, MONTH)
    dv = (panel["close"] * panel["volume"]).rolling(63, min_periods=42).mean()
    ends = month_ends(ret.index)
    rows = {
        k: {}
        for k in ("S", "own", "Z", "DV", "d1", "d5", "old1", "old5", "linked_spy63")
    }
    links, copies = {}, {}
    arr = ret.to_numpy(dtype=float)
    pos = ret.index.get_indexer(ends)
    spy = cols.index("SPY") if "SPY" in cols else None
    for t, p in zip(ends, pos):
        if t < pd.Timestamp(SAMPLE_START) or p + 1 < WINDOW:
            continue
        win = arr[p + 1 - WINDOW : p + 1]
        ls = linked_set(pd.DataFrame(win, columns=cols))
        links[t], copies[t] = ls["links"], ls["copies"]
        mine = r21.loc[t]
        s = pd.Series(
            {
                n: mine[m].mean() if mine[m].notna().sum() >= 3 else np.nan
                for n, m in ls["links"].items()
            },
            dtype=float,
        ).reindex(cols)
        s = s.where(mine.notna())
        both = s.notna() & mine.notna()
        z = pd.Series(np.nan, index=cols)
        if both.sum() >= 5:
            y, x = s[both].rank(), mine[both].rank()
            beta = np.cov(x, y, ddof=1)[0, 1] / x.var(ddof=1)
            z[both] = y - y.mean() - beta * (x - x.mean())
        lm = linked_mean(win, cols, ls["links"])
        d1, d5 = weekly_minus_daily(win, lm)
        old1 = old5 = np.full(len(cols), np.nan)
        if p + 1 >= 2 * WINDOW:
            prev = linked_set(
                pd.DataFrame(arr[p + 1 - 2 * WINDOW : p + 1 - WINDOW], columns=cols)
            )
            old1, old5 = weekly_minus_daily(win, linked_mean(win, cols, prev["links"]))
        if spy is not None:
            last = win[-63:]
            to_spy = corr_cols(
                lm[-63:], np.repeat(last[:, [spy]], len(cols), axis=1), 50
            )
        else:
            to_spy = np.full(len(cols), np.nan)
        rows["S"][t], rows["own"][t], rows["Z"][t] = s, mine, z
        rows["DV"][t] = dv.loc[t].where(mine.notna())
        for key, val in (
            ("d1", d1),
            ("d5", d5),
            ("old1", old1),
            ("old5", old5),
            ("linked_spy63", to_spy),
        ):
            rows[key][t] = pd.Series(val, index=cols)
    tables = {k: pd.DataFrame(v).T.reindex(columns=cols) for k, v in rows.items()}
    return SimpleNamespace(ret=ret, r21=r21, links=links, copies=copies, **tables)


def load(clock=None, start: str = START) -> SimpleNamespace:
    panel = load_etf_panel(UNIVERSE, start=start, clock=clock)
    keep = panel["ret"]["SPY"].notna()
    panel = {k: v.loc[keep] for k, v in panel.items()}
    m = build(panel)
    m.panel = panel
    return m


def less_traded(m: SimpleNamespace) -> pd.DataFrame:
    """The score on the names below each month-end's median dollar volume (the rest left blank)."""
    dv = m.DV.where(m.Z.notna())
    return m.Z.where(dv.lt(dv.median(axis=1), axis=0))


def thirds(m: SimpleNamespace):
    """(most-traded third, least-traded third) as boolean month-end × name frames."""
    rank = m.DV.where(m.d5.notna()).rank(axis=1, pct=True)
    return rank > 2 / 3, rank <= 1 / 3
