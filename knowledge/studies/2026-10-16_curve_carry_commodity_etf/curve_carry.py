"""Curve carry vs commodity-ETF returns — data and signal helpers for the study.

Created 2026-10-16 (exploratory study, knowledge/ space, no rigor gates).

EMBARGO: every loader truncates at ``CUTOFF`` (2025-03-25) on *both* the session
date and the availability date, and asserts it. The formal review holds out the
last 18 months for a single final run; nothing after the cutoff may be read here.

Conventions
-----------
* Carry is signed so that **positive = backwardation** (front above next):
  ``C = (ln F1 - ln F2) * 365 / (T2 - T1)`` with ``T`` in calendar days.
* Futures data come from the signed-off Databento daily chain through
  :func:`alpha_research.quant_data.lake.get_futures_chain` (PIT). Open interest
  publishes the day after the settle, so it is joined *as of* its own
  availability date — on session ``t`` the selector sees OI of session ``t-1``.
* Front / next are picked by open interest (FUT-KI-4: expiry rank alone can put
  an illiquid serial month at rank 0) and only among contracts more than
  ``MIN_DTE[root]`` calendar days from expiry (FUT-KI-3: roll before expiry;
  the larger grain/metal values keep delivery-period contracts out).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

CUTOFF = pd.Timestamp("2025-03-25")
CHAIN_START = "2010-06-01"
STUDY_DIR = Path(__file__).resolve().parent
DATA_DIR = STUDY_DIR / "data"

#: ETF -> (futures root, ETF inception, how the ETF holds the commodity).
PAIRS: dict[str, tuple[str, str, str]] = {
    "USO": ("CL", "2006-04-10", "front month (multi-month mix from Apr-2020)"),
    "USL": ("CL", "2007-12-06", "12 consecutive months, equal weight"),
    "UNG": ("NG", "2007-04-18", "front month, rolled ~2 weeks before expiry"),
    "CPER": ("HG", "2011-11-15", "SummerHaven copper index (curve-shape picks)"),
    "CORN": ("ZC", "2010-06-09", "35% 2nd / 30% 3rd / 35% Dec after 3rd"),
    "SOYB": ("ZS", "2011-09-19", "35% 2nd / 30% 3rd / 35% Nov after 3rd"),
    "WEAT": ("ZW", "2011-09-19", "35% 2nd / 30% 3rd / 35% Dec after 3rd"),
    "GLD": ("GC", "2004-11-18", "physical gold — no futures roll (control)"),
}
ROOTS = sorted({root for root, _, _ in PAIRS.values()})
#: ETFs that hold futures (collateral earns T-bills); GLD holds bullion.
FUTURES_ETFS = [e for e in PAIRS if e != "GLD"]

#: Minimum calendar days to expiry for a contract to sit on the research curve.
MIN_DTE = {"CL": 7, "NG": 7, "ZC": 20, "ZS": 20, "ZW": 20, "HG": 35, "GC": 35}
#: A contract is "active" when its lagged OI is at least this share of the max.
ACTIVE_FRAC = 0.10

SUBPERIODS = {
    "2010–14": ("2010-01-01", "2014-12-31"),
    "2015–19": ("2015-01-01", "2019-12-31"),
    "2020–25Q1": ("2020-01-01", "2025-03-25"),
}


def assert_embargo(
    *frames: pd.DataFrame | pd.Series, cols=("date", "reference_date")
) -> None:
    """Fail loudly if any frame carries a date after ``CUTOFF``."""
    for obj in frames:
        stamps = []
        if isinstance(obj, pd.DataFrame):
            stamps += [obj[c].max() for c in cols if c in obj.columns]
        if isinstance(obj.index, pd.DatetimeIndex) and len(obj.index):
            stamps.append(obj.index.max())
        for stamp in stamps:
            if pd.notna(stamp):
                assert (
                    pd.Timestamp(stamp) <= CUTOFF
                ), f"embargo breached: {stamp} > {CUTOFF.date()}"


# ---------------------------------------------------------------------------
# Loading (truncated at CUTOFF)
# ---------------------------------------------------------------------------


def load_chain(
    roots=ROOTS, start: str = CHAIN_START, cutoff: pd.Timestamp = CUTOFF
) -> pd.DataFrame:
    """Settle-anchored PIT chain with the latest *known* OI attached to each row.

    One row per (session, contract). ``avail_date`` is when that settle became
    known; ``oi_lag`` is the most recent OI whose own availability date is on or
    before ``avail_date`` (normally the previous session's OI).
    """
    from alpha_research.quant_data.lake import get_futures_chain

    keep = [
        "root",
        "rank",
        "raw_symbol",
        "expiration",
        "settle",
        "settle_theoretical",
        "open_interest",
    ]
    settles = get_futures_chain(list(roots), start, cutoff, columns=keep)
    ois = get_futures_chain(
        list(roots), start, cutoff, columns=keep, pit_anchor="open_interest"
    )
    # start/end bound the *session*; the availability tail can run past it.
    settles = settles[
        (settles["date"] <= cutoff) & (settles["reference_date"] <= cutoff)
    ]
    ois = ois[(ois["date"] <= cutoff) & (ois["reference_date"] <= cutoff)]
    assert_embargo(settles, ois)

    for df in (settles, ois):
        df["contract"] = df["raw_symbol"] + "_" + df["expiration"].dt.strftime("%Y%m%d")
        df["expiry"] = (
            df["expiration"]
            .dt.tz_convert("America/Chicago")
            .dt.tz_localize(None)
            .dt.normalize()
        )

    oi = (
        ois.dropna(subset=["open_interest"])[
            ["root", "contract", "date", "open_interest"]
        ]
        .rename(columns={"date": "oi_date", "open_interest": "oi_lag"})
        .sort_values("oi_date")
    )
    oi["oi_lag"] = oi["oi_lag"].astype(float)
    chain = settles.drop(columns=["open_interest"]).rename(
        columns={"date": "avail_date"}
    )
    chain = pd.merge_asof(
        chain.sort_values("avail_date"),
        oi,
        left_on="avail_date",
        right_on="oi_date",
        by=["root", "contract"],
        direction="backward",
        allow_exact_matches=True,
    )
    chain["dte"] = (chain["expiry"] - chain["reference_date"]).dt.days
    chain = chain.rename(columns={"reference_date": "session"})
    cols = [
        "root",
        "session",
        "avail_date",
        "rank",
        "contract",
        "expiry",
        "dte",
        "settle",
        "settle_theoretical",
        "oi_lag",
        "oi_date",
    ]
    return chain[cols].sort_values(["root", "session", "expiry"]).reset_index(drop=True)


def load_etfs(
    tickers=tuple(PAIRS), cutoff: pd.Timestamp = CUTOFF, refresh: bool = False
) -> pd.DataFrame:
    """yfinance adjusted closes, cached under ``data/`` and truncated at ``cutoff``."""
    path = DATA_DIR / "etf_adjclose_yf.csv"
    if refresh or not path.exists():
        import yfinance as yf

        raw = yf.download(
            list(tickers),
            start="2006-01-01",
            end=(cutoff + pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
            auto_adjust=True,
            progress=False,
        )["Close"]
        raw = raw[raw.index <= cutoff]
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        raw.to_csv(path)
    px = pd.read_csv(path, index_col=0, parse_dates=True)
    px = px.loc[px.index <= cutoff, list(tickers)]
    assert_embargo(px)
    return clean_spikes(px)


def clean_spikes(
    px: pd.DataFrame, jump: float = 0.20, back: float = 0.05
) -> pd.DataFrame:
    """Null one-day print errors: a >20% log move fully reversed the next day.

    yfinance has two such prints in CPER (2014-12-04, 2015-02-02); real moves
    (USO/UNG in 2020) do not reverse within 5%, so they survive.
    """
    out = px.copy()
    r = np.log(out).diff()
    bad = (r.abs() > jump) & ((r + r.shift(-1)).abs() < back)
    out = out.mask(bad).ffill().where(px.notna())
    out.attrs["spikes_removed"] = {
        c: list(r.index[bad[c]].strftime("%Y-%m-%d")) for c in px if bad[c].any()
    }
    return out


def load_tbill(cutoff: pd.Timestamp = CUTOFF, refresh: bool = False) -> pd.Series:
    """FRED DTB3 (3-month T-bill, % discount basis), cached and truncated."""
    path = DATA_DIR / "fred_DTB3.csv"
    if refresh or not path.exists():
        url = (
            "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3"
            f"&cosd=2006-01-01&coed={cutoff:%Y-%m-%d}"
        )
        raw = pd.read_csv(url, index_col=0, parse_dates=True, na_values=".")
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        raw.to_csv(path)
    s = pd.read_csv(path, index_col=0, parse_dates=True, na_values=".").iloc[:, 0]
    s = s[s.index <= cutoff].ffill()
    assert_embargo(s)
    return s.rename("DTB3")


# ---------------------------------------------------------------------------
# Curve features per session
# ---------------------------------------------------------------------------


def _log_interp(tau: np.ndarray, lnf: np.ndarray, target: float) -> float:
    """ln F at ``target`` days by linear interpolation in tenor; ends extrapolate."""
    if len(tau) < 2:
        return np.nan
    i = np.searchsorted(tau, target)
    i = min(max(i, 1), len(tau) - 1)
    t0, t1 = tau[i - 1], tau[i]
    return lnf[i - 1] + (lnf[i] - lnf[i - 1]) * (target - t0) / (t1 - t0)


def _carry(f1: float, f2: float, t1: float, t2: float) -> float:
    if not (np.isfinite(f1) and np.isfinite(f2)) or t2 <= t1:
        return np.nan
    return (np.log(f1) - np.log(f2)) * 365.0 / (t2 - t1)


def session_features(
    chain: pd.DataFrame, min_dte=None, active_frac: float = ACTIVE_FRAC
) -> pd.DataFrame:
    """One row per (root, session): picked contracts, carry variants, CM prices.

    Carry variants (all annualised, positive = backwardation):

    * ``carry``       — nearest *active* eligible contract vs the next active one
      after it (fallback: next eligible). **Primary signal.**
    * ``carry_maxoi`` — F1 = max-OI eligible contract, F2 = max-OI contract after it.
    * ``carry_rank``  — naive ranks 0 and 1 (no OI, no expiry filter): what
      FUT-KI-4 warns about.
    * ``carry_slope`` — minus the OLS slope of ln F on tenor (years) across all
      eligible contracts.

    ``ln_cm30`` / ``ln_cm60`` are constant-maturity log prices (30 / 60 days),
    the roll-free spot proxy used in the return decomposition.
    """
    min_dte = min_dte or MIN_DTE
    rows = []
    for (root, session), g in chain.groupby(["root", "session"], sort=True):
        g = g.sort_values("expiry")
        ok = (g["settle"] > 0) & ~g["settle_theoretical"].fillna(False).astype(bool)
        elig = g[ok & (g["dte"] > min_dte[root])]
        out = {"root": root, "session": session, "n_elig": len(elig)}
        if len(elig) >= 2:
            out["avail_date"] = elig["avail_date"].max()
            tau = elig["dte"].to_numpy(float)
            lnf = np.log(elig["settle"].to_numpy(float))
            oi = elig["oi_lag"].to_numpy(float)
            oimax = np.nanmax(oi) if np.isfinite(oi).any() else np.nan
            active = (
                oi >= active_frac * oimax
                if np.isfinite(oimax)
                else np.zeros(len(oi), bool)
            )

            # primary: nearest active, next active (fallback: next eligible; if the
            # active contract is the last one loaded — 4 ranks for GC/HG — the
            # eligible contract before it, so the pair still brackets F1)
            if active.any():
                i1 = int(np.argmax(active))
                later = np.where(active & (np.arange(len(oi)) > i1))[0]
                fallback = len(later) == 0
                i2 = i1 + 1 if fallback else int(later[0])
                a, b = (i1, i2) if i2 < len(elig) else (i1 - 1, i1)
                out.update(
                    f1=elig["contract"].iat[i1],
                    f2=elig["contract"].iat[i2] if i2 < len(elig) else None,
                    dte1=tau[i1],
                    dte2=tau[i2] if i2 < len(elig) else np.nan,
                    f2_fallback=fallback,
                    carry=_carry(np.exp(lnf[a]), np.exp(lnf[b]), tau[a], tau[b]),
                )
            # max-OI variant (same edge rule)
            if np.isfinite(oimax):
                j1 = int(np.nanargmax(oi))
                rest = np.where(np.arange(len(oi)) > j1)[0]
                j2 = (
                    int(rest[np.nanargmax(np.nan_to_num(oi[rest], nan=-1))])
                    if len(rest)
                    else None
                )
                a, b = (j1, j2) if j2 is not None else (j1 - 1, j1)
                out["f1_maxoi"] = elig["contract"].iat[j1]
                out["carry_maxoi"] = _carry(
                    np.exp(lnf[a]), np.exp(lnf[b]), tau[a], tau[b]
                )
            # regression slope across the eligible curve
            if len(elig) >= 3:
                slope = np.polyfit(tau / 365.0, lnf, 1)[0]
                out["carry_slope"] = -slope
            else:
                out["carry_slope"] = out.get("carry", np.nan)
            out["ln_cm30"] = _log_interp(tau, lnf, 30.0)
            out["ln_cm60"] = _log_interp(tau, lnf, 60.0)
        # naive rank 0 / rank 1, any settle > 0
        r = g[ok & (g["dte"] >= 0)].set_index("rank")
        if {0, 1}.issubset(r.index):
            out["carry_rank"] = _carry(
                r.at[0, "settle"], r.at[1, "settle"], r.at[0, "dte"], r.at[1, "dte"]
            )
            out["f1_rank"] = r.at[0, "contract"]
        rows.append(out)
    feats = pd.DataFrame(rows)
    feats["f2_fallback"] = feats["f2_fallback"].astype("boolean")
    return feats


def futures_index(chain: pd.DataFrame, feats: pd.DataFrame) -> pd.DataFrame:
    """Daily log excess return of holding the primary F1 contract, per root.

    The contract held from session ``t`` to the next session is ``f1`` chosen
    at ``t`` (OI known at ``t``); the return is that same contract's settle change.
    """
    out = []
    for root, f in feats.dropna(subset=["f1"]).groupby("root"):
        settle = chain[chain.root == root].pivot_table(
            index="session", columns="contract", values="settle"
        )
        p = np.log(
            settle.where(settle > 0)
        )  # CLK0 -37.63 (2020-04-20) has no log price
        f = f.set_index("session").reindex(p.index)
        held = f["f1"].shift(1)  # contract chosen on the previous session
        nxt = p.to_numpy()
        prev = p.shift(1).to_numpy()
        cols = {c: i for i, c in enumerate(p.columns)}
        r = np.full(len(p), np.nan)
        for k, c in enumerate(held.to_numpy()):
            if isinstance(c, str) and c in cols:
                r[k] = nxt[k, cols[c]] - prev[k, cols[c]]
        out.append(
            pd.DataFrame(
                {"root": root, "session": p.index, "r_fut": r, "held": held.to_numpy()}
            )
        )
    return pd.concat(out, ignore_index=True)


# ---------------------------------------------------------------------------
# Monthly panel
# ---------------------------------------------------------------------------


def month_ends(px: pd.DataFrame) -> pd.DatetimeIndex:
    """Last trading day of each month on the ETF calendar."""
    idx = px.dropna(how="all").index
    return pd.DatetimeIndex(
        pd.Series(idx, index=idx).groupby(idx.to_period("M")).max().to_numpy()
    )


def signal_asof(feats: pd.DataFrame, dates: pd.DatetimeIndex, cols) -> pd.DataFrame:
    """Signal value at each rebalance date ``M`` from the last session whose
    settles were all known *strictly before* ``M`` (one-day safety lag: the ETF
    trades at the close of ``M``, before ``M``'s settles are published)."""
    out = []
    for root, f in feats.dropna(subset=["avail_date"]).groupby("root"):
        # Late (legacy) publications can make an older session known after a
        # newer one, so take the *latest session* among those already known.
        f = f.sort_values(["avail_date", "session"])
        known = f[["avail_date"]].assign(session=f["session"].cummax())
        left = pd.DataFrame({"rebal": dates, "key": dates - pd.Timedelta(days=1)})
        m = pd.merge_asof(
            left, known, left_on="key", right_on="avail_date", direction="backward"
        )
        m = m.drop(columns=["key", "avail_date"]).merge(
            f[["session", "avail_date", *cols]], on="session", how="left"
        )
        m["root"] = root
        out.append(m)
    return pd.concat(out, ignore_index=True)


def outcome_asof(
    feats: pd.DataFrame, fidx: pd.DataFrame, dates: pd.DatetimeIndex
) -> pd.DataFrame:
    """Realised futures-side outcomes between consecutive rebalance dates.

    Outcomes are measured on session dates (last session on or before each
    rebalance date) — they are what happened, so no availability lag applies.
    """
    out = []
    for root, f in feats.groupby("root"):
        f = f.set_index("session").sort_index()
        r = fidx[fidx.root == root].set_index("session")["r_fut"].sort_index()
        sess = f.index
        pos = sess.searchsorted(dates, side="right") - 1
        valid = pos >= 0
        s_end = pd.Series(pd.NaT, index=dates)
        s_end[valid] = sess[pos[valid]]
        cm30 = f["ln_cm30"].reindex(s_end.to_numpy()).to_numpy()
        cm60 = f["ln_cm60"].reindex(s_end.to_numpy()).to_numpy()
        cum = r.fillna(0).cumsum()
        cumv = cum.reindex(s_end.to_numpy()).to_numpy()
        df = pd.DataFrame(
            {
                "rebal": dates,
                "session_end": s_end.to_numpy(),
                "root": root,
                "ln_cm30": cm30,
                "ln_cm60": cm60,
                "cum_fut": cumv,
            }
        )
        # forward one-month changes, aligned on the start date
        df["spot"] = df["ln_cm30"].shift(-1) - df["ln_cm30"]
        df["spot60"] = df["ln_cm60"].shift(-1) - df["ln_cm60"]
        df["r_fut"] = df["cum_fut"].shift(-1) - df["cum_fut"]
        df["roll_fut"] = df["r_fut"] - df["spot"]
        out.append(df)
    return pd.concat(out, ignore_index=True)


def build_panel(
    px: pd.DataFrame,
    tbill: pd.Series,
    feats: pd.DataFrame,
    fidx: pd.DataFrame,
    signal_cols=("carry", "carry_maxoi", "carry_rank", "carry_slope"),
) -> pd.DataFrame:
    """Monthly (ETF, rebalance date) panel: signal at ``M``, outcomes over (M, M+1]."""
    dates = month_ends(px)
    # the cutoff month is partial (2025-03-25 is not a month-end): never a rebalance date
    dates = dates[dates.to_period("M") < CUTOFF.to_period("M")]
    sig = signal_asof(feats, dates, list(signal_cols))
    sig = sig.sort_values(["root", "rebal"]).reset_index(drop=True)
    sig["carry_sa"] = seasonal_adjust(sig, "carry")
    outc = outcome_asof(feats, fidx, dates)
    rows = []
    rf_daily = tbill.reindex(px.index).ffill()
    for etf, (root, _, _) in PAIRS.items():
        p = px[etf].reindex(dates)
        r_etf = np.log(p.shift(-1) / p)
        gap = pd.Series(dates, index=dates).diff().shift(-1).dt.days
        rf = np.log1p(rf_daily.reindex(dates) / 100.0 * gap / 360.0)
        df = pd.DataFrame(
            {
                "etf": etf,
                "root": root,
                "rebal": dates,
                "r_etf": r_etf.to_numpy(),
                "rf": rf.to_numpy(),
            }
        )
        df = df.merge(
            sig[sig.root == root].drop(columns="root"), on="rebal", how="left"
        )
        df = df.merge(
            outc[outc.root == root].drop(columns="root"), on="rebal", how="left"
        )
        rows.append(df)
    panel = pd.concat(rows, ignore_index=True)
    first_signal = sig.dropna(subset=["carry"])["rebal"].min()
    panel = panel[
        panel["rebal"] >= first_signal
    ]  # no ETF month before the chain starts
    panel["xr"] = panel["r_etf"] - panel["rf"]
    collateral = np.where(
        panel["etf"] == "GLD", 0.0, panel["rf"]
    )  # bullion earns no T-bill
    panel["roll"] = panel["r_etf"] - panel["spot"] - collateral
    panel["roll60"] = panel["r_etf"] - panel["spot60"] - collateral
    panel = panel.sort_values(["etf", "rebal"]).reset_index(drop=True)
    for c in (*signal_cols, "carry_sa"):
        panel[f"d_{c}"] = panel.groupby("etf")[c].diff()
    # outcome month must end on or before the cutoff — drops the partial March 2025
    nxt = panel.groupby("etf")["rebal"].shift(-1)
    panel = panel[nxt.notna() & (nxt <= CUTOFF)].copy()  # last outcome month: Feb 2025
    panel["next_rebal"] = nxt[panel.index]
    return panel.dropna(subset=["r_etf"]).reset_index(drop=True)


def seasonal_adjust(
    frame: pd.DataFrame, col: str = "carry", min_years: int = 3, by: str = "root"
) -> pd.Series:
    """Carry minus the mean carry of the same calendar month in *prior* years only."""
    out = pd.Series(np.nan, index=frame.index)
    for _, g in frame.groupby(by):
        g = g.sort_values("rebal")
        month = g["rebal"].dt.month
        prior_mean = g.groupby(month)[col].transform(
            lambda s: s.shift(1).expanding(min_years).mean()
        )
        out[g.index] = g[col] - prior_mean
    return out


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------


def nw_lags(n: int) -> int:
    """Newey–West rule-of-thumb lag: floor(4 (n/100)^(2/9))."""
    return int(np.floor(4 * (n / 100.0) ** (2.0 / 9.0)))


def predictive_stats(x: pd.Series, y: pd.Series) -> dict:
    """IC, rank IC and the HAC-t of ``y_{t+1} = a + b x_t`` (already aligned)."""
    import statsmodels.api as sm

    d = pd.concat([x.rename("x"), y.rename("y")], axis=1).dropna()
    n = len(d)
    if n < 24 or d["x"].std() == 0:
        return {"n": n}
    ic = d["x"].corr(d["y"])
    ric = d["x"].corr(d["y"], method="spearman")
    lags = nw_lags(n)
    fit = sm.OLS(d["y"], sm.add_constant(d["x"])).fit(
        cov_type="HAC", cov_kwds={"maxlags": lags}
    )
    # Stambaugh (1999) small-sample bias of b for a persistent AR(1) regressor
    xa = d["x"].to_numpy()
    rho = np.corrcoef(xa[1:], xa[:-1])[0, 1]
    ar = sm.OLS(xa[1:], sm.add_constant(xa[:-1])).fit()
    u = fit.resid.to_numpy()[:-1]  # return shock over (t, t+1] ...
    v = ar.resid  # ... pairs with the signal shock at t+1
    bias = -(np.cov(u, v)[0, 1] / np.var(v, ddof=1)) * (1 + 3 * rho) / n
    return {
        "n": n,
        "ic": ic,
        "rank_ic": ric,
        "beta": fit.params["x"],
        "t_hac": fit.tvalues["x"],
        "r2": fit.rsquared,
        "alpha": fit.params["const"],
        "ar1_x": rho,
        "stambaugh_bias": bias,
        "nw_lags": lags,
    }


def subperiod_stats(panel: pd.DataFrame, sig: str, target: str) -> pd.DataFrame:
    rows = []
    for etf, g in panel.groupby("etf", sort=False):
        for name, (a, b) in SUBPERIODS.items():
            h = g[(g["rebal"] >= a) & (g["rebal"] <= b)]
            d = h[[sig, target]].dropna()
            rows.append(
                {
                    "etf": etf,
                    "period": name,
                    "n": len(d),
                    "ic": d[sig].corr(d[target]) if len(d) > 10 else np.nan,
                    "rank_ic": d[sig].corr(d[target], method="spearman")
                    if len(d) > 10
                    else np.nan,
                }
            )
    return pd.DataFrame(rows)


def perf_stats(r: pd.Series, periods: int = 12) -> dict:
    """Gross summary of a monthly log-return series."""
    r = r.dropna()
    if r.empty:
        return {}
    simple = np.expm1(r)
    eq = np.exp(r.cumsum())
    dd = eq / eq.cummax() - 1
    years = len(r) / periods
    return {
        "months": len(r),
        "cagr": np.exp(r.sum() / years) - 1,
        "vol": simple.std() * np.sqrt(periods),
        "sharpe_gross": simple.mean() / simple.std() * np.sqrt(periods)
        if simple.std() > 0
        else np.nan,
        "max_dd": dd.min(),
        "hit": (r > 0).mean(),
    }
