"""IDEA-108 EDA — the daily series of eda_plan.md §1, built once from the lake.

The short constant-30-day VIX futures position (CM30), the ES excess return, the two-session trailing beta,
the residual, the basis and SVXY. Lake only, cut at the clock (the exploratory cutoff 2025-09-30 unless an
earlier one is given). Cboe's terms: the daily frame holds values derived from single settles, so it is
written only to a git-ignored cache (``CACHE``); committed files hold summary statistics and monthly sums.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.eda.data import check_clock, cut

ROOT = Path(__file__).resolve().parents[3]
CACHE = (
    ROOT / "data" / "signal_runs" / "_eda" / "IDEA-108"
)  # git-ignored (data/signal_runs/)

#: §1 costs, 1x.
VX_COST_PTS = 0.03  # index points per contract traded (half a tick plus fees)
ES_COST = 1e-4  # of notional traded
BETA_WINDOW, BETA_MIN = 252, 126
#: §4 stress weight: a one-session doubling of CM30 costs 10% of the book.
W_STAR = 0.10
SVXY_HALF = pd.Timestamp(
    "2018-02-28"
)  # first session at -0.5x (the change took effect after 2018-02-27)


def _settings():
    from alpha_research.quant_data.qconfig import QuantDataSettings

    return QuantDataSettings.from_env()


def load_vx_monthly(clock: pd.Timestamp) -> pd.DataFrame:
    """Monthly VX contracts only (weeklies dropped by ``duration_type``), sessions to the clock."""
    from alpha_research.quant_data.pipelines.ingest_cboe import load_vx

    vx = load_vx(_settings())
    vx = vx[(vx["duration_type"] == "M") & (vx["trade_date"] <= clock)]
    return vx


def cm30(vx: pd.DataFrame, sessions: pd.DatetimeIndex) -> pd.DataFrame:
    """Per session: front and second expiries, T1, T2, the weights, the CM30 level and the short's return.

    The weights of t-1 are applied to the settle change of the same two contracts from t-1 to t. A session
    missing a settle of a held contract carries no return (NaN), never a filled value.
    """
    from alpha_research.quant_data.vix_term import monthly_settles

    wide = monthly_settles(vx, sessions)
    expiries = wide.columns
    vals = wide.to_numpy(dtype="float64")
    oi = (
        vx.pivot(index="trade_date", columns="expiry", values="open_interest")
        .reindex(index=sessions, columns=expiries)
        .to_numpy(dtype="float64")
    )
    # front: nearest expiry with T1 >= 1 calendar day, i.e. strictly after the session
    first = expiries.searchsorted(sessions, side="right")
    ok = first + 1 < len(expiries)
    i1 = np.where(ok, first, 0)
    i2 = np.where(ok, first + 1, 0)
    e1 = expiries[i1].to_numpy()
    e2 = expiries[i2].to_numpy()
    T1 = (e1 - sessions.to_numpy()) / np.timedelta64(1, "D")
    T2 = (e2 - sessions.to_numpy()) / np.timedelta64(1, "D")
    w1 = np.clip((T2 - 30.0) / (T2 - T1), 0.0, 1.0)
    w1 = np.where(ok, w1, np.nan)
    rows = np.arange(len(sessions))
    F1 = np.where(ok, vals[rows, i1], np.nan)
    F2 = np.where(ok, vals[rows, i2], np.nan)
    level = w1 * F1 + (1 - w1) * F2
    # return at t: weights and contracts of t-1, settles of t-1 and t
    r = np.full(len(sessions), np.nan)
    cost = np.full(len(sessions), np.nan)
    for t in range(1, len(sessions)):
        if not ok[t - 1]:
            continue
        a, b = i1[t - 1], i2[t - 1]
        wa, wb = w1[t - 1], 1 - w1[t - 1]
        pa0, pb0, pa1, pb1 = vals[t - 1, a], vals[t - 1, b], vals[t, a], vals[t, b]
        need_a, need_b = wa > 0, wb > 0
        if (need_a and (np.isnan(pa0) or np.isnan(pa1))) or (
            need_b and (np.isnan(pb0) or np.isnan(pb1))
        ):
            continue
        den = (wa * pa0 if need_a else 0.0) + (wb * pb0 if need_b else 0.0)
        num = (wa * (pa1 - pa0) if need_a else 0.0) + (
            wb * (pb1 - pb0) if need_b else 0.0
        )
        r[t] = num / den
    # turnover cost: hold n_i = w_i / level contracts-per-index-point (notional 1), rebalanced daily
    held = {}
    for t in range(len(sessions)):
        if not ok[t] or np.isnan(level[t]):
            continue
        now = {i1[t]: w1[t] / level[t], i2[t]: (1 - w1[t]) / level[t]}
        if held:
            keys = set(now) | set(held)
            cost[t] = VX_COST_PTS * sum(
                abs(now.get(k, 0.0) - held.get(k, 0.0)) for k in keys
            )
        held = now
    oi_sum = np.nansum(np.where(np.isnan(oi), 0.0, oi), axis=1)
    out = pd.DataFrame(
        {
            "T1": T1,
            "T2": T2,
            "w1": w1,
            "cm30": level,
            "f1": F1,
            "f2": F2,
            "long_ret": r,
            "short_ret": -r,
            "vx_cost": cost,
            "oi_monthly": np.where(oi_sum > 0, oi_sum, np.nan),
        },
        index=sessions,
    )
    out.index.name = "date"
    return out


def cm_k(vx: pd.DataFrame, sessions: pd.DatetimeIndex, k: float) -> pd.DataFrame:
    """Scope comparison only (failure review, post hoc): the constant-k-day short, interpolated between the two
    monthly contracts that bracket k days (the same rule as CM30 at k = 30), its return and turnover cost.
    """
    from alpha_research.quant_data.vix_term import monthly_settles

    wide = monthly_settles(vx, sessions)
    ex = wide.columns
    vals = wide.to_numpy(dtype="float64")
    s = sessions.to_numpy()
    days = (ex.to_numpy()[None, :] - s[:, None]) / np.timedelta64(1, "D")
    lv, held, r, cost = (
        np.full(len(s), np.nan),
        {},
        np.full(len(s), np.nan),
        np.full(len(s), np.nan),
    )
    pos = []
    for t in range(len(s)):
        live = np.flatnonzero(days[t] >= 1)
        if len(live) < 2:
            pos.append(None)
            continue
        q = int(
            np.searchsorted(days[t, live], k)
        )  # first live contract at or beyond k days
        q = min(max(q, 1), len(live) - 1)
        i, j = live[q - 1], live[q]
        wi = float(np.clip((days[t, j] - k) / (days[t, j] - days[t, i]), 0, 1))
        pos.append({i: wi, j: 1 - wi})
        lv[t] = wi * vals[t, i] + (1 - wi) * vals[t, j]
    for t in range(1, len(s)):
        p0 = pos[t - 1]
        if p0 is None:
            continue
        den = sum(w * vals[t - 1, c] for c, w in p0.items() if w > 0)
        num = sum(w * (vals[t, c] - vals[t - 1, c]) for c, w in p0.items() if w > 0)
        r[t] = num / den if np.isfinite(num) and den > 0 else np.nan
    for t in range(len(s)):
        if pos[t] is None or not np.isfinite(lv[t]):
            continue
        now = {c: w / lv[t] for c, w in pos[t].items()}
        if held:
            cost[t] = VX_COST_PTS * sum(
                abs(now.get(c, 0.0) - held.get(c, 0.0)) for c in set(now) | set(held)
            )
        held = now
    return pd.DataFrame({"short_ret": -r, "vx_cost": cost}, index=sessions)


def es_returns(start, clock: pd.Timestamp) -> pd.DataFrame:
    """ES continuous front-contract excess return by session (the module's roll rule), and its roll days."""
    from alpha_research.quant_data.futures.continuous import by_session, continuous
    from alpha_research.quant_data.futures.returns import continuous_returns

    cs = continuous("ES", start, clock, settings=_settings())
    ret = continuous_returns(cs).rename("es_ret")
    rolls = by_session(cs).rolls
    roll_days = pd.DatetimeIndex(
        pd.to_datetime(
            rolls["reference_date"] if "reference_date" in rolls else rolls.index
        )
    )
    out = ret.to_frame()
    out["es_roll"] = out.index.isin(roll_days)
    return cut(out, clock)


def trailing_beta(
    y: pd.Series, x: pd.Series, window: int = BETA_WINDOW, min_periods: int = BETA_MIN
) -> pd.Series:
    """OLS slope of two-session sums of y on two-session sums of x, trailing 252 sessions (min 126), through t."""
    y2 = y.rolling(2, min_periods=2).sum()
    x2 = x.rolling(2, min_periods=2).sum()
    both = pd.concat([y2, x2], axis=1).dropna()
    yy, xx = both.iloc[:, 0], both.iloc[:, 1]
    roll = lambda z: z.rolling(window, min_periods=min_periods)  # noqa: E731
    cov = roll(yy * xx).mean() - roll(yy).mean() * roll(xx).mean()
    var = roll(xx).var(ddof=0)
    return (cov / var).reindex(y.index)


def same_day_beta(y: pd.Series, x: pd.Series) -> pd.Series:
    both = pd.concat([y, x], axis=1).dropna()
    yy, xx = both.iloc[:, 0], both.iloc[:, 1]
    roll = lambda s: s.rolling(BETA_WINDOW, min_periods=BETA_MIN)  # noqa: E731
    cov = roll(yy * xx).mean() - roll(yy).mean() * roll(xx).mean()
    return (cov / roll(xx).var(ddof=0)).reindex(y.index)


def svxy_returns(clock: pd.Timestamp) -> pd.Series:
    from alpha_research.quant_data import research

    bars = research.load("vix_etp_bars", ["SVXY"], "2011-10-01", research_clock=clock)
    return research.wide(bars, "ret_total")["SVXY"].rename("svxy_ret")


def vix_close(clock: pd.Timestamp) -> pd.Series:
    """VIX close by the session it describes (the facade keys it on the next session; we pair it on its own)."""
    from alpha_research.quant_data.pipelines.ingest_cboe import load_cboe_index

    v = load_cboe_index(["VIX"], settings=_settings())
    v = v[v["close"].notna()].set_index("session_date")["close"].sort_index()
    v.index = pd.DatetimeIndex(v.index)
    return cut(v, clock).rename("vix")


def build(clock=None, use_cache: bool = True) -> pd.DataFrame:
    """The daily frame of §1, to the clock. Cached (git-ignored) by clock."""
    from alpha_research.quant_data.vix_term import cfe_sessions

    when = check_clock(clock)
    path = CACHE / f"daily_{when.date()}.parquet"
    if use_cache and path.exists():
        return pd.read_parquet(path)
    from alpha_research.quant_data.research import VX_RANKS_FROM

    vx = load_vx_monthly(when)
    # the lake holds no 2012 contract: before VX_RANKS_FROM the nearest listed expiry is not the front month
    sessions = cfe_sessions(VX_RANKS_FROM, when)
    d = cm30(vx, sessions)
    es = es_returns("2011-06-01", when)
    # an ES session on a day the CFE is closed: its return joins the next CFE session (compounded)
    nxt = sessions.searchsorted(es.index, side="left")
    inside = nxt < len(sessions)
    es = es[inside].assign(cfe=sessions[nxt[inside]])
    es_by = es.groupby("cfe").agg(
        es_ret=(
            "es_ret",
            lambda x: (1 + x).prod(min_count=1) - 1 if x.notna().any() else np.nan,
        ),
        es_roll=("es_roll", "any"),
        es_moved=("es_ret", "size"),
    )
    d = d.join(es_by, how="left")
    d["vix"] = vix_close(when).reindex(d.index)
    d["basis"] = d["cm30"] / d["vix"] - 1.0
    d["svxy_ret"] = svxy_returns(when).reindex(d.index)
    # hedge: beta known through t-1
    # a session without an ES or VX return (P1 counts them) keeps the last estimate; its residual stays blank
    d["beta2"] = trailing_beta(d["short_ret"], d["es_ret"]).ffill()
    d["beta1"] = same_day_beta(d["short_ret"], d["es_ret"]).ffill()
    b = d["beta2"].shift(1)
    d["alpha_gross"] = d["short_ret"] - b * d["es_ret"]
    # costs of the hedge: daily change of the hedge notional, plus both legs at an ES roll
    es_cost = ES_COST * (
        b.diff().abs().fillna(0.0)
        + 2 * b.abs() * d["es_roll"].fillna(False).astype(float)
    )
    d["es_cost"] = es_cost
    vxc = d["vx_cost"].fillna(0.0)
    d["short_net1"] = d["short_ret"] - vxc
    d["short_net2"] = d["short_ret"] - 2 * vxc
    d["alpha_net1"] = d["alpha_gross"] - vxc - es_cost
    d["alpha_net2"] = d["alpha_gross"] - 2 * (vxc + es_cost)
    # SVXY judged the same way, gross (a held ETF)
    d["svxy_beta2"] = trailing_beta(d["svxy_ret"], d["es_ret"]).ffill()
    d["svxy_alpha"] = d["svxy_ret"] - d["svxy_beta2"].shift(1) * d["es_ret"]
    CACHE.mkdir(parents=True, exist_ok=True)
    d.to_parquet(path)
    return d


def monthly(d: pd.DataFrame, cols) -> pd.DataFrame:
    """Sums of daily returns per calendar month, indexed on the month's last session in the frame."""
    g = d[cols].groupby(d.index.to_period("M"))
    out = g.sum(min_count=1)
    out.index = g.apply(lambda x: x.index.max())
    out["n"] = g.size().to_numpy()
    return out


def month_end_basis(d: pd.DataFrame) -> pd.Series:
    """§1 Timing: the basis on the second-to-last session of each month (NaN if missing there), indexed on the
    month's last session."""
    vals = {}
    for _, x in d.groupby(d.index.to_period("M")):
        if len(x) >= 2:
            vals[x.index[-1]] = x["basis"].iloc[-2]
    return pd.Series(vals, name="basis_me").sort_index()


__all__ = ["build", "monthly", "month_end_basis", "W_STAR", "SVXY_HALF", "CACHE"]
