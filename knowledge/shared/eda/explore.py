"""Exploration-report helpers: distribution, tails, drawdowns, business-cycle alignment, macro regressions (G245).

Written for the first stand-alone exploration report (探索分析报告, IDEA-110, 2026-12-22) and kept here so the next
card gets the same panels cheaply. Description only: nothing here pairs a state with a LATER return of a tradable asset
(that would be a counted P7 look, ``predictive.run_look``). Lead-lag here is between macro series and spreads.

The NBER chronology (peaks, troughs and the committee's announcement dates) is in ``nber_cycles.yaml`` beside this
file, copied from nber.org on 2026-12-22 with its links; ``nber_cycles()`` reads it.

The page shell (``page_head``, ``PAGE_CSS``, ``PLOTLY_CONFIG``) carries the viewport line and lets wide tables scroll
inside their own box on a phone; the numbers of a page's reading lines are checked by ``number_check``.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, Iterable, Optional, Sequence

import numpy as np
import pandas as pd

from knowledge.shared.eda.stats import ols_hac

HERE = Path(__file__).resolve().parent
PERIODS_PER_YEAR = {"D": 252, "M": 12, "Q": 4}


# ----------------------------------------------------------------------------------------------- distribution and tails
def distribution_summary(returns: pd.DataFrame | pd.Series) -> pd.DataFrame:
    """Per column: n, mean, sd, skew, excess kurtosis, Jarque-Bera statistic, min, max.

    Skew and kurtosis are the plain sample moments (pandas' bias-corrected ones). Jarque-Bera is
    ``n/6 (S^2 + K^2/4)``; under normal returns it is about chi-square with 2 degrees of freedom (5% line 5.99).
    """
    df = returns.to_frame() if isinstance(returns, pd.Series) else returns
    rows = {}
    for c in df:
        x = df[c].dropna()
        n = len(x)
        s, k = float(x.skew()), float(x.kurt())
        rows[c] = {
            "n": n,
            "mean": float(x.mean()),
            "sd": float(x.std()),
            "skew": s,
            "excess_kurtosis": k,
            "jarque_bera": n / 6.0 * (s**2 + k**2 / 4.0),
            "min": float(x.min()),
            "max": float(x.max()),
        }
    return pd.DataFrame(rows).T


def scale_to_vol(
    returns: pd.DataFrame | pd.Series, target: float = 0.10, freq: str = "D"
) -> pd.DataFrame | pd.Series:
    """Each column times a constant so its full-sample volatility is ``target`` a year (after the fact, not a rule)."""
    ann = math.sqrt(PERIODS_PER_YEAR[freq])
    return returns * (target / (returns.std() * ann))


def tail_table(
    returns: pd.DataFrame,
    qs: Sequence[float] = (0.01, 0.05),
    freq: str = "D",
    target_vol: Optional[float] = 0.10,
) -> pd.DataFrame:
    """Historical tail loss per column: the q-quantile (VaR, as a loss > 0) and the mean beyond it (expected shortfall).

    With ``target_vol`` each column is first scaled to that volatility, so a fund with fatter tails shows a larger
    loss at the same volatility. Columns are read on their own dates (no common sample is forced).
    """
    r = scale_to_vol(returns, target_vol, freq) if target_vol else returns
    rows = {}
    for c in r:
        x = r[c].dropna()
        row = {"n": len(x)}
        for q in qs:
            v = float(x.quantile(q))
            row[f"var_{q:g}"] = -v
            row[f"es_{q:g}"] = -float(x[x <= v].mean())
        rows[c] = row
    return pd.DataFrame(rows).T


def worst_periods(series: pd.Series, n: int = 10) -> pd.DataFrame:
    """The ``n`` lowest values with their dates, worst first."""
    x = series.dropna().sort_values().head(n)
    return pd.DataFrame({"date": x.index, "return": x.to_numpy()})


def acf_table(
    returns: pd.DataFrame, lags: Iterable[int] = (1, 2, 3, 4, 5), squared: bool = False
) -> pd.DataFrame:
    """Autocorrelation of returns (or of squared returns, for volatility clustering) at each lag, per column.

    A positive lag-1 autocorrelation of returns in a bond fund is the usual sign of stale prices: the quoted price
    catches up over several days. The band for no autocorrelation is about ±2/√n."""
    out = {}
    for c in returns:
        x = returns[c].dropna()
        if squared:
            x = (x - x.mean()) ** 2
        out[c] = {f"lag{k}": float(x.autocorr(k)) for k in lags}
        out[c]["band"] = 2.0 / math.sqrt(max(len(x), 1))
    return pd.DataFrame(out).T


def drawdown_table(returns: pd.Series, n: int = 5) -> pd.DataFrame:
    """The ``n`` deepest drawdowns of a compounded return series: peak, trough, recovery (NaT if none), depth, and the number of periods (rows) from peak to trough and trough to recovery.

    Episodes do not overlap: each runs from a high-water mark to the next time that mark is regained.
    """
    r = returns.dropna()
    if r.empty:
        return pd.DataFrame(
            columns=[
                "peak",
                "trough",
                "recovery",
                "depth",
                "periods_to_trough",
                "periods_to_recover",
            ]
        )
    wealth = (1 + r).cumprod()
    hwm = wealth.cummax()
    dd = wealth / hwm - 1
    episodes = []
    in_dd, start = False, None
    for t, v in dd.items():
        if v < 0 and not in_dd:
            in_dd, start = True, t
        elif v >= 0 and in_dd:
            episodes.append((start, t))
            in_dd = False
    if in_dd:
        episodes.append((start, None))
    rows = []
    idx = list(dd.index)
    for s, e in episodes:
        seg = dd.loc[s:e] if e is not None else dd.loc[s:]
        trough = seg.idxmin()
        peak = idx[max(idx.index(s) - 1, 0)]
        rows.append(
            {
                "peak": peak,
                "trough": trough,
                "recovery": e if e is not None else pd.NaT,
                "depth": float(seg.min()),
                "periods_to_trough": idx.index(trough) - idx.index(peak),
                "periods_to_recover": (idx.index(e) - idx.index(trough))
                if e is not None
                else np.nan,
            }
        )
    out = pd.DataFrame(rows).sort_values("depth").head(n).reset_index(drop=True)
    return out


# ----------------------------------------------------------------------------------------------- regressions
def ols_nw(
    y: pd.Series, X: pd.DataFrame, lags: int, mask: Optional[pd.Series] = None
) -> Dict[str, object]:
    """OLS of ``y`` on ``X`` plus a constant, Newey-West standard errors with ``lags``; rows with a NaN dropped.

    Returns coefficients, t-statistics, R², n, the sample dates, and each regressor's share of the fitted variance
    (``beta_j * cov(x_j, fitted) / var(y)``, which sums to R²)."""
    d = pd.concat([y.rename("_y"), X], axis=1).dropna()
    if mask is not None:
        d = d[mask.reindex(d.index).fillna(False).astype(bool)]
    if len(d) < X.shape[1] + 3:
        return {"n": len(d), "coef": {}, "t": {}, "r2": float("nan")}
    Z = np.column_stack([np.ones(len(d))] + [d[c].to_numpy() for c in X.columns])
    fit = ols_hac(d["_y"].to_numpy(), Z, lags=lags)
    names = ["const"] + list(X.columns)
    b, se = fit["beta"], fit["se"]
    fitted = Z @ b
    vy = float(np.var(d["_y"].to_numpy()))
    share = {
        c: float(b[i + 1] * np.cov(d[c].to_numpy(), fitted, bias=True)[0, 1] / vy)
        if vy > 0
        else float("nan")
        for i, c in enumerate(X.columns)
    }
    return {
        "n": int(len(d)),
        "start": str(d.index.min()),
        "end": str(d.index.max()),
        "coef": dict(zip(names, map(float, b))),
        "t": {
            k: float(v / s) if s > 0 else float("nan") for k, v, s in zip(names, b, se)
        },
        "r2": float(fit["r2"]),
        "share": share,
        "lags": int(fit["lags"]),
    }


def rolling_betas(y: pd.Series, X: pd.DataFrame, window: int) -> pd.DataFrame:
    """Rolling OLS slopes of ``y`` on the columns of ``X`` (with a constant), each window ending at its date."""
    d = pd.concat([y.rename("_y"), X], axis=1).dropna()
    out = []
    for i in range(window, len(d) + 1):
        w = d.iloc[i - window : i]
        Z = np.column_stack([np.ones(window)] + [w[c].to_numpy() for c in X.columns])
        b = np.linalg.lstsq(Z, w["_y"].to_numpy(), rcond=None)[0]
        out.append(pd.Series(b[1:], index=X.columns, name=w.index[-1]))
    return pd.DataFrame(out)


def lead_lag_corr(
    x: pd.Series, y: pd.Series, lags: Iterable[int] = range(-24, 25)
) -> pd.DataFrame:
    """corr(x_t, y_{t+k}) for each k, on the common dates. k > 0: x leads y by k periods; k < 0: x lags y.

    Both series are on the same calendar (for example month-ends). Only for series that are not returns of a traded
    asset read after the state (that would be a look)."""
    rows = []
    for k in lags:
        d = pd.concat([x.rename("x"), y.shift(-k).rename("y")], axis=1).dropna()
        rows.append(
            {
                "lag": k,
                "corr": float(d["x"].corr(d["y"])) if len(d) > 2 else float("nan"),
                "n": len(d),
            }
        )
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------------------------- business cycle
def nber_cycles(path: Optional[Path] = None) -> pd.DataFrame:
    """NBER peaks and troughs with announcement dates (``nber_cycles.yaml``): one row per recession."""
    import yaml

    raw = yaml.safe_load((path or HERE / "nber_cycles.yaml").read_text())
    df = pd.DataFrame(raw["recessions"])
    for c in ("peak", "trough"):
        df[c] = pd.PeriodIndex(df[c], freq="M")
    for c in ("peak_announced", "trough_announced"):
        df[c] = pd.to_datetime(df[c])
    return df


def recession_months(cycles: pd.DataFrame, index: pd.PeriodIndex) -> pd.Series:
    """1 in the months after a peak through the trough (NBER's convention), else 0, on ``index``."""
    flag = pd.Series(0, index=index)
    for _, r in cycles.iterrows():
        flag[(index > r["peak"]) & (index <= r["trough"])] = 1
    return flag


def align_on_events(
    series: pd.Series, events: Sequence[pd.Period], before: int = 36, after: int = 36
) -> pd.DataFrame:
    """The series from ``-before`` to ``+after`` periods around each event, one column per event (index = offset)."""
    out = {}
    s = series.copy()
    for e in events:
        offs = range(-before, after + 1)
        out[str(e)] = pd.Series([s.get(e + k, np.nan) for k in offs], index=list(offs))
    return pd.DataFrame(out)


def recession_table(
    spread: pd.Series, cycles: pd.DataFrame, lookback: int = 36
) -> pd.DataFrame:
    """Per recession: the spread's low in the ``lookback`` months up to the peak and how many months before the peak it
    came, the level at the peak, the widest month from the peak to the trough + 6 months and its offset from the
    trough, the level at the trough, and NBER's announcement dates. A spread missing at a date gives NaN there.
    """
    s = spread.dropna()
    rows = []
    for _, r in cycles.iterrows():
        p, t = r["peak"], r["trough"]
        pre = s[(s.index > p - lookback - 1) & (s.index <= p)]
        win = s[(s.index >= p) & (s.index <= t + 6)]
        row = {"peak": str(p), "trough": str(t)}
        if len(pre) and p in s.index:
            lo = pre.idxmin()
            row.update(
                low_month=str(lo),
                low=float(pre.min()),
                low_months_before_peak=(p - lo).n,
            )
        if p in s.index:
            row["at_peak"] = float(s[p])
        if len(win):
            w = win.idxmax()
            row.update(
                widest_month=str(w), widest=float(win.max()), widest_vs_trough=(w - t).n
            )
        if t in s.index:
            row["at_trough"] = float(s[t])
        row["peak_announced"] = r["peak_announced"]
        row["trough_announced"] = r["trough_announced"]
        rows.append(row)
    return pd.DataFrame(rows)


def widening_episodes(
    spread: pd.Series,
    rise: float,
    window: int = 12,
    exclude: Optional[pd.Series] = None,
) -> pd.DataFrame:
    """Months where the spread rose by at least ``rise`` over the previous ``window`` months, grouped into episodes
    (a gap of more than ``window`` months starts a new one). ``exclude`` (1 = recession) marks episodes that touch a
    recession month so the table can show the ones with none. Columns: first and last flagged month, the low before,
    the peak level and month, the rise."""
    s = spread.dropna()
    chg = s - s.rolling(window + 1, min_periods=window + 1).min()
    hit = chg[chg >= rise].index
    if not len(hit):
        return pd.DataFrame()
    groups, cur = [], [hit[0]]
    for m in hit[1:]:
        if (m - cur[-1]).n > window:
            groups.append(cur)
            cur = [m]
        else:
            cur.append(m)
    groups.append(cur)
    rows = []
    for g in groups:
        a, b = g[0], g[-1]
        seg = s[(s.index >= a - window) & (s.index <= b)]
        lo_m = seg[seg.index <= a].idxmin()
        hi_m = seg.idxmax()
        row = {
            "first": str(a),
            "last": str(b),
            "low_month": str(lo_m),
            "low": float(s[lo_m]),
            "peak_month": str(hi_m),
            "peak": float(s[hi_m]),
            "rise": float(s[hi_m] - s[lo_m]),
        }
        if exclude is not None:
            ex = exclude.reindex(seg.index).fillna(0)
            row["recession"] = bool(ex.max() > 0)
        rows.append(row)
    return pd.DataFrame(rows)


def recession_lead_table(
    spread: pd.Series, cycles: pd.DataFrame, window: int = 12
) -> pd.DataFrame:
    """Per recession, two readings of how early the spread turned, neither tied to a fixed look-back (G245):

    * the low since the previous recession ended (its trough; the series' start for the first one) and how many months
      before the peak it came;
    * the start of the final widening: the first month of the last unbroken run, ending at the peak, in which the
      spread stood above its level ``window`` months earlier (months before the peak; 0 when the spread was not above
      it at the peak).
    """
    s = spread.dropna()
    rows = []
    prev_trough = None
    for _, r in cycles.iterrows():
        p = r["peak"]
        row = {"peak": str(p), "trough": str(r["trough"])}
        lo_from = prev_trough if prev_trough is not None else s.index.min()
        pre = (
            s[(s.index > lo_from) & (s.index <= p)]
            if prev_trough is not None
            else s[s.index <= p]
        )
        if len(pre) and p in s.index:
            lo = pre.idxmin()
            row.update(
                low_since=str(lo_from if prev_trough is not None else s.index.min()),
                low_month=str(lo),
                low=float(pre.min()),
                low_months_before_peak=(p - lo).n,
                at_peak=float(s[p]),
            )
            up = (s - s.shift(window)).reindex(pre.index) > 0
            k = 0
            while k < len(up) and bool(up.iloc[len(up) - 1 - k]):
                k += 1
            row["final_widening_months_before_peak"] = max(k - 1, 0) if k else 0
            row["final_widening_start"] = str(p - max(k - 1, 0)) if k else None
        rows.append(row)
        prev_trough = r["trough"]
    return pd.DataFrame(rows)


def nber_timing_table(
    spread: pd.Series, cycles: pd.DataFrame, after: int = 24
) -> pd.DataFrame:
    """Per recession: the widest month from the peak to the trough, the month NBER announced the start, and
    ``announced_minus_widest`` = announcement month minus widest month (> 0: the spread had peaked before the recession
    became official). ``later_higher`` is the first month within ``after`` months of the trough (and before the next
    peak) at which the spread went above that in-recession high, if any; ``later_high_month`` the highest month there. Description only.
    """
    s = spread.dropna()
    rows = []
    peaks = list(cycles["peak"])
    for i, r in cycles.reset_index(drop=True).iterrows():
        p, t, ann = r["peak"], r["trough"], r["peak_announced"]
        win = s[(s.index >= p) & (s.index <= t)]
        row = {"peak": str(p), "trough": str(t)}
        if not len(win):
            rows.append(row)
            continue
        w = win.idxmax()
        row.update(widest_month=str(w), widest=float(win.max()))
        if pd.notna(ann):
            am = pd.Period(ann, "M")
            row.update(
                peak_announced=str(pd.Timestamp(ann).date()),
                announced_minus_widest=(am - w).n,
            )
            if am in s.index:
                row["at_announcement"] = float(s[am])
        nxt = peaks[i + 1] if i + 1 < len(peaks) else None
        later = s[(s.index > t) & (s.index <= t + after)]
        if nxt is not None:
            later = later[later.index < nxt]
        above = later[later > win.max()]
        row["later_higher"] = str(above.index[0]) if len(above) else None
        row["later_high"] = float(later.max()) if len(above) else None
        row["later_high_month"] = str(later.idxmax()) if len(above) else None
        rows.append(row)
    return pd.DataFrame(rows)


def widening_by_quantile(
    spread: pd.Series,
    cycles: pd.DataFrame,
    q: float = 0.90,
    window: int = 12,
    before: int = 12,
) -> tuple[float, pd.DataFrame]:
    """Widening episodes on each series' own scale: a month counts when the spread's rise from its low of the previous
    ``window`` months is in the top ``1 - q`` of such rises over the sample. Each episode is classed ``in recession``
    (a flagged month is a recession month), ``before recession`` (a peak within ``before`` months after its last
    flagged month), ``after recession`` (it starts within ``before`` months after a trough) or ``none``. Returns the threshold and the episodes. The cut is a convention chosen after the episodes were known.
    """
    s = spread.dropna()
    rise = s - s.rolling(window + 1, min_periods=window + 1).min()
    thr = float(rise.dropna().quantile(q))
    rec = recession_months(cycles, s.index)
    ep = widening_episodes(s, thr, window, rec)
    if ep.empty:
        return thr, ep
    cls = []
    for _, e in ep.iterrows():
        first, last = pd.Period(e["first"], "M"), pd.Period(e["last"], "M")
        span = rec[(rec.index >= first) & (rec.index <= last)]
        if span.max() > 0:
            cls.append("in recession")
        elif any(0 <= (pk - last).n <= before for pk in cycles["peak"]):
            cls.append("before recession")
        elif any(0 < (first - tr).n <= before for tr in cycles["trough"]):
            cls.append("after recession")
        else:
            cls.append("none")
    return thr, ep.assign(kind=cls)


# ----------------------------------------------------------------------------------------------- the page shell
#: Without it a phone draws the page 980 px wide and shrinks it (G245 lead review, 2026-12-22).
VIEWPORT = '<meta name="viewport" content="width=device-width, initial-scale=1">'
#: The exploration page's look. On a narrow screen a wide table scrolls inside its own box instead of widening the page.
PAGE_CSS = (
    "body{font-family:-apple-system,'PingFang SC',sans-serif;max-width:1080px;margin:24px auto;padding:0 16px;"
    "color:#1f2328;line-height:1.65}"
    "h1{font-size:1.45em}h2{font-size:1.18em;margin-top:1.8em;border-bottom:1px solid #d0d7de;padding-bottom:4px}"
    "h3{font-size:1.05em;margin-top:1.4em}"
    "table{border-collapse:collapse;width:100%;margin:6px 0;font-size:.9em}"
    "th,td{border:1px solid #d0d7de;padding:4px 8px;text-align:left;vertical-align:top}"
    "th{background:#f6f8fa}.cap{font-weight:600;margin:16px 0 2px}.kind{color:#57606a;font-size:.85em;margin:0 0 4px}"
    ".how,.means{font-size:.92em;margin:3px 0}.box{border-left:4px solid #0969da;background:#f0f6ff;padding:8px 14px;margin:12px 0}"
    ".toc{background:#f6f8fa;border:1px solid #d0d7de;padding:6px 16px;border-radius:6px}"
    ".warn{border-left:4px solid #bf8700;background:#fff8c5;padding:8px 14px}"
    "code{overflow-wrap:anywhere}img,svg{max-width:100%}.plotly-graph-div{max-width:100%}"
    "@media (max-width:760px){body{margin:10px auto;padding:0 10px;font-size:15px;line-height:1.6}"
    "table{display:block;width:auto;max-width:100%;overflow-x:auto;-webkit-overflow-scrolling:touch;font-size:.82em}"
    "th,td{min-width:4.5em;padding:3px 6px}.box,.warn{padding:6px 10px}}"
)
#: plotly ``to_html`` config: charts follow the width of the screen.
PLOTLY_CONFIG = {"displaylogo": False, "responsive": True}


def page_head(
    title: str, head_extra: str = "", css: str = "", lang: str = "zh-CN"
) -> str:
    """``<!DOCTYPE html>`` through ``<body>`` of an exploration page: charset, the viewport line, the title, the page
    CSS (plus ``css``) and ``head_extra`` (for example the plotly script)."""
    return (
        f'<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8">{VIEWPORT}<title>{title}</title>'
        f"<style>{PAGE_CSS}{css}</style>{head_extra}</head><body>"
    )
