# 2026-12-04: created by researcher afml-etf-meta, assignment G49 (owner decision DX68). Settings are fixed in plan.md.
"""AFML meta-labeling, end to end, on a panel of daily ETF series.

Steps, in the order of plan.md: data, volatility, CUSUM events, two primary sides, triple-barrier labels,
uniqueness weights, features, meta-models, walk-forward, bet size, book, side-matched null. One code path for
the synthetic dry run and the two real-data runs. Study code: G48 moves the wrappers into a shared module.
"""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
import yaml
from scipy import sparse
from scipy.stats import norm
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler

from alpha_research.backtests.costs.ibkr import ibkr_cost
from alpha_research.backtests.hold import apply_min_hold
from alpha_research.backtests.stats.cross_validation import purged_kfold_split
from alpha_research.backtests.strategies.labeling import TripleBarrierLabeler

CLOCK = "2025-09-30"
D_CLOCK = "2021-12-31"  # fracdiff d is chosen on data to here only (DX52)
SEEN_FROM = "2022-01-01"  # seen data after this run, by the owner's choice (DX68)

VOL_SPAN, VOL_MIN = 100, 60
CUSUM_MULT = 3.0
PRIMARIES = ("trend", "reversion")
HORIZON = {"trend": 21, "reversion": 5}
BARRIER_MULT = 1.0  # profit take and stop, in units of sigma * sqrt(H)
FEATURES = {
    "trend": [
        "trend_age",
        "stretch",
        "mom21",
        "vol",
        "vol_chg",
        "event_move",
        "fracdiff",
    ],
    "reversion": [
        "band_excess",
        "speed5",
        "trend_with",
        "vol",
        "vol_chg",
        "event_move",
        "fracdiff",
    ],
}
FFD_THRES = 1e-3
D_GRID = [round(0.1 * k, 1) for k in range(11)]
MODELS = ("logistic", "hgb")
HGB_PARAMS = dict(
    learning_rate=0.03,
    max_iter=200,
    max_depth=3,
    min_samples_leaf=200,
    l2_regularization=0.0,
    early_stopping=False,
    random_state=0,
)
EMBARGO = 21
MIN_TRAIN = 2000
N_FOLDS = 5
NAV = 100_000
SLIPPAGE_BPS = 5.0
BORROW = 0.005  # per year on short notional
N_NULL = 500
SEED = 20261204
P_EDGES = [0.0, 0.40, 0.45, 0.50, 0.55, 0.60, 1.0]
CPER_BAD = ["2014-12-04", "2015-02-02"]  # ETF-KI-1, ETF-KI-2


# ----------------------------------------------------------------------------- data
def core_tickers() -> list:
    u = yaml.safe_load(open("config/universe/core_etfs.yaml"))
    return [e["ticker"] for e in u["etfs"] if e["role"] == "core"]


def load_real() -> dict:
    """Total-return index, as-traded close and the daily risk-free rate, cut at CLOCK by the loader."""
    from alpha_research.signals.bundle import load_bundle
    from alpha_research.signals.spec import SignalInput

    tickers = core_tickers()
    b = load_bundle(
        [
            SignalInput(kind="etf_bars", ids=tickers),
            SignalInput(kind="fred", ids=["DTB3"]),
        ],
        research_clock=CLOCK,
    )
    tr = b.etf("tr_index")[tickers].sort_index().dropna(how="all")
    close = b.etf("close")[tickers].reindex(tr.index)
    for day in CPER_BAD:
        if "CPER" in tr:
            i = tr.index.get_loc(pd.Timestamp(day))
            tr.iloc[i, tr.columns.get_loc("CPER")] = tr["CPER"].iloc[i - 1]
            close.iloc[i, close.columns.get_loc("CPER")] = close["CPER"].iloc[i - 1]
    # a missing session inside a listed series is carried (zero return that day)
    inside = tr.ffill().where(tr.bfill().notna())
    n_filled = int((inside.notna() & tr.isna()).sum().sum())
    tr = inside
    close = close.ffill().where(tr.notna())
    assert tr.index.max() <= pd.Timestamp(CLOCK)
    macro = b.macro()
    assert macro.index.max() <= pd.Timestamp(CLOCK)
    dtb3 = macro["DTB3"].reindex(tr.index.union(macro.index)).ffill().reindex(tr.index)
    return {"tr": tr, "close": close, "rf": risk_free(dtb3), "n_filled": n_filled}


def risk_free(dtb3: pd.Series) -> pd.Series:
    """rf earned from session t-1 to t: DTB3 known at t-1, over the calendar days between them."""
    days = dtb3.index.to_series().diff().dt.days
    return (dtb3.shift(1) / 100.0 * days / 360.0).fillna(0.0)


def synthetic_panel(seed: int = 1, n_names: int = 24, n_days: int = 4500) -> dict:
    """Random walks with a common factor and staggered listings; for the code dry run only."""
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("1996-01-02", periods=n_days)
    common = rng.standard_normal(n_days) * 0.007
    cols = {}
    for k in range(n_names):
        vol = rng.uniform(0.003, 0.012)
        r = 0.0002 + rng.uniform(0.2, 1.0) * common + vol * rng.standard_normal(n_days)
        s = pd.Series(100 * np.exp(np.cumsum(r)), index=idx)
        s.iloc[: int(rng.integers(0, n_days // 5))] = np.nan
        cols[f"S{k:02d}"] = s
    tr = pd.DataFrame(cols)
    dtb3 = pd.Series(2.0, index=idx)
    return {"tr": tr, "close": tr.copy(), "rf": risk_free(dtb3), "n_filled": 0}


# ----------------------------------------------------------------------------- series
def daily_vol(r: pd.Series) -> pd.Series:
    return r.ewm(span=VOL_SPAN, min_periods=VOL_MIN).std()


def cusum_events(r: np.ndarray, sigma: np.ndarray, mult: float = CUSUM_MULT):
    """Symmetric CUSUM on log returns (AFML 2.5.2.1); threshold mult * sigma of the day before.

    Returns (positions, direction +1/-1, |S| / threshold at the trigger).
    """
    up = down = 0.0
    pos, direction, size = [], [], []
    for t in range(1, len(r)):
        h = mult * sigma[t - 1]
        if not (np.isfinite(h) and h > 0 and np.isfinite(r[t])):
            continue
        up = max(0.0, up + r[t])
        down = min(0.0, down + r[t])
        if up > h:
            pos.append(t)
            direction.append(1)
            size.append(up / h)
            up = 0.0
        elif down < -h:
            pos.append(t)
            direction.append(-1)
            size.append(-down / h)
            down = 0.0
    return np.array(pos, int), np.array(direction, int), np.array(size, float)


def ffd_weights(d: float, thres: float = FFD_THRES) -> np.ndarray:
    """Fixed-width-window fractional differencing weights (AFML 5.5), lag 0 first."""
    w = [1.0]
    k = 1
    while True:
        wk = -w[-1] * (d - k + 1) / k
        if abs(wk) < thres:
            return np.array(w)
        w.append(wk)
        k += 1


def ffd(x: pd.Series, d: float) -> pd.Series:
    w = ffd_weights(d)
    n = len(w)
    out = np.full(len(x), np.nan)
    if len(x) >= n:
        out[n - 1 :] = np.convolve(x.to_numpy(float), w, mode="valid")
    return pd.Series(out, index=x.index)


def choose_d(tr: pd.DataFrame) -> dict:
    """Smallest d at which ADF (constant, 1 lag) rejects a unit root at 5% on >= 90% of ETFs, to D_CLOCK."""
    from statsmodels.tsa.stattools import adfuller

    warnings.filterwarnings(
        "ignore", message="adfuller currently returns", category=FutureWarning
    )

    logs = [np.log(tr[c].loc[:D_CLOCK].dropna()) for c in tr]
    logs = [x for x in logs if len(x) >= 750]
    table = []
    chosen = None
    for d in D_GRID:
        ps = [
            adfuller(ffd(x, d).dropna(), maxlag=1, regression="c", autolag=None)[1]
            for x in logs
        ]
        share = float(np.mean(np.array(ps) < 0.05))
        table.append({"d": d, "share_rejecting": share, "n_etfs": len(ps)})
        if share >= 0.9:
            chosen = d
            break
    return {"d": chosen if chosen is not None else 1.0, "table": table}


def series_state(tr: pd.Series, d: float) -> pd.DataFrame:
    """Everything one ETF knows at each close (data <= t only)."""
    r = np.log(tr).diff()
    sigma = daily_vol(r)
    s20, s50, s200 = (tr.rolling(n, min_periods=n).mean() for n in (20, 50, 200))
    sd20 = tr.rolling(20, min_periods=20).std(ddof=0)
    gap = s50 - s200
    sign = np.sign(gap)
    flips = (sign != sign.shift(1)) & sign.notna()
    age = sign.groupby(flips.cumsum()).cumcount().where(sign.notna())
    fd = ffd(np.log(tr), d)
    z = (fd - fd.rolling(252, min_periods=252).mean()) / fd.rolling(
        252, min_periods=252
    ).std()
    root = np.sqrt(21)
    return pd.DataFrame(
        {
            "r": r,
            "sigma": sigma,
            "tr": tr,
            "trend_side": sign,
            "rev_side": np.where(
                tr > s20 + 2 * sd20, -1.0, np.where(tr < s20 - 2 * sd20, 1.0, np.nan)
            ),
            "trend_age": np.log1p(age),
            "stretch_u": (tr / s200 - 1) / (sigma * root),
            "mom21_u": np.log(tr / tr.shift(21)) / (sigma * root),
            "vol": np.log(sigma * np.sqrt(252)),
            "vol_chg": np.log(r.rolling(21, min_periods=21).std() / sigma),
            "fd_z": z,
            "band_excess": (tr - s20).abs() / sd20 - 2,
            "speed5_u": np.log(tr / tr.shift(5)) / (sigma * np.sqrt(5)),
            "trend_gap_u": (s50 / s200 - 1) / (sigma * root),
        },
        index=tr.index,
    )


ELIGIBLE_COLS = [
    "sigma",
    "trend_side",
    "trend_age",
    "stretch_u",
    "mom21_u",
    "vol",
    "vol_chg",
    "fd_z",
    "speed5_u",
    "trend_gap_u",
]


class HorizonVolLabeler(TripleBarrierLabeler):
    """TripleBarrierLabeler with the barrier unit sigma_t * sqrt(H), sigma an EWMA (AFML 3.1)."""

    def __init__(self, horizon: int, sigma: pd.Series, mult: float = BARRIER_MULT):
        super().__init__(
            profit_take_mult=mult, stop_loss_mult=mult, vertical_barrier_days=horizon
        )
        self._sigma = sigma

    def get_daily_vol(self, close: pd.Series) -> pd.Series:
        return self._sigma.reindex(close.index) * np.sqrt(self.vertical_barrier_days)


def side_labels(
    tr: pd.Series, sigma: pd.Series, events: pd.DatetimeIndex, side: np.ndarray, h: int
) -> pd.DataFrame:
    """Triple-barrier meta-labels for a long or short side (AFML 3.6).

    The barriers are symmetric, so the side flips the outcome: touch = side * label of the long labeler.
    ``censored``: no touch and fewer than H sessions left in the data, so no label yet.
    """
    close = tr.dropna()
    lab = HorizonVolLabeler(h, sigma).label(close, events=events)
    lab = lab.reindex(events)
    p0 = close.index.get_indexer(events)
    p1 = close.index.get_indexer(pd.DatetimeIndex(lab["t1"]))
    censored = (lab["label"].to_numpy() == 0) & (len(close) - 1 - p0 < h)
    ret = side * lab["ret"].to_numpy(float)
    return pd.DataFrame(
        {
            "t1": lab["t1"].to_numpy(),
            "held": p1 - p0,
            "barrier": (side * lab["label"].to_numpy(float)).astype(int),
            "ret": ret,
            "meta": (ret > 0).astype(int),
            "censored": censored,
        },
        index=events,
    )


def build_events(data: dict, d: float, labels: bool = True) -> dict:
    """Event tables per primary and the eligibility mask. With ``labels=False`` only counts are possible."""
    tr = data["tr"]
    cal = tr.index
    eligible = pd.DataFrame(False, index=cal, columns=tr.columns)
    rows = {p: [] for p in PRIMARIES}
    for k, ticker in enumerate(tr.columns):
        s = tr[ticker].dropna()
        st = series_state(s, d)
        ok = st[ELIGIBLE_COLS].notna().all(axis=1) & np.isfinite(st[ELIGIBLE_COLS]).all(
            axis=1
        )
        eligible.loc[st.index[ok], ticker] = True
        pos, direction, size = cusum_events(st["r"].to_numpy(), st["sigma"].to_numpy())
        keep = ok.to_numpy()[pos]
        pos, direction, size = pos[keep], direction[keep], size[keep]
        e = st.iloc[pos]
        for p in PRIMARIES:
            side = e["trend_side" if p == "trend" else "rev_side"].to_numpy(float)
            m = np.isfinite(side) & (side != 0)
            sd, ev, dr, mg = side[m], e[m], direction[m], size[m]
            if p == "trend":
                x = {
                    "trend_age": ev["trend_age"].to_numpy(),
                    "stretch": sd * ev["stretch_u"].to_numpy(),
                    "mom21": sd * ev["mom21_u"].to_numpy(),
                    "event_move": sd * dr * mg,
                }
            else:
                x = {
                    "band_excess": ev["band_excess"].to_numpy(),
                    "speed5": -sd * ev["speed5_u"].to_numpy(),
                    "trend_with": sd * ev["trend_gap_u"].to_numpy(),
                    "event_move": -sd * dr * mg,
                }
            x["vol"] = ev["vol"].to_numpy()
            x["vol_chg"] = ev["vol_chg"].to_numpy()
            x["fracdiff"] = sd * ev["fd_z"].to_numpy()
            f = pd.DataFrame(x)[FEATURES[p]]
            f.insert(0, "ticker", ticker)
            f.insert(1, "col", k)
            f.insert(2, "t0", ev.index)
            f.insert(3, "p0", cal.get_indexer(ev.index))
            f.insert(4, "side", sd.astype(int))
            if labels and len(f):
                lab = side_labels(s, st["sigma"], ev.index, sd, HORIZON[p])
                f["t1"] = lab["t1"].to_numpy()
                f["p1"] = cal.get_indexer(pd.DatetimeIndex(lab["t1"]))
                for c in ("barrier", "ret", "meta", "censored"):
                    f[c] = lab[c].to_numpy()
            rows[p].append(f)
    events = {
        p: pd.concat(v, ignore_index=True).sort_values(["p0", "col"], ignore_index=True)
        for p, v in rows.items()
    }
    return {"events": events, "eligible": eligible}


# ----------------------------------------------------------------------------- weights, walk-forward
def uniqueness(col: np.ndarray, p0: np.ndarray, p1: np.ndarray) -> np.ndarray:
    """Average uniqueness per event (AFML 4.2), concurrency counted among the given events of one ETF."""
    out = np.full(len(p0), np.nan)
    for c in np.unique(col):
        i = np.flatnonzero(col == c)
        lo = p0[i].min()
        conc = np.zeros(p1[i].max() - lo + 1)
        for j in i:
            conc[p0[j] - lo + 1 : p1[j] - lo + 1] += 1
        for j in i:
            span = conc[p0[j] - lo + 1 : p1[j] - lo + 1]
            if len(span):
                out[j] = float(np.mean(1.0 / span))
    return out


def year_start(cal: pd.DatetimeIndex, year: int) -> int:
    return int(cal.searchsorted(pd.Timestamp(f"{year}-01-01")))


def first_oos_year(events: dict, cal: pd.DatetimeIndex, minimum: int = MIN_TRAIN):
    """First year before which both primaries have ``minimum`` events whose label must have ended (counts only)."""
    table = []
    for y in range(cal[0].year + 1, cal[-1].year + 1):
        cut = year_start(cal, y) - EMBARGO
        n = {p: int((events[p]["p0"] + HORIZON[p] < cut).sum()) for p in PRIMARIES}
        table.append({"year": y, **n})
        if all(v >= minimum for v in n.values()):
            return y, table
    return None, table


def train_mask(ev: pd.DataFrame, cal: pd.DatetimeIndex, year: int) -> np.ndarray:
    return ((~ev["censored"]) & (ev["p1"] < year_start(cal, year) - EMBARGO)).to_numpy()


class MetaModel:
    def __init__(self, kind: str):
        self.kind = kind

    def fit(self, x: np.ndarray, y: np.ndarray, w: np.ndarray) -> "MetaModel":
        if self.kind == "logistic":
            self.scaler = StandardScaler().fit(x)
            self.model = LogisticRegression(C=1.0, max_iter=1000)
            self.model.fit(self.scaler.transform(x), y, sample_weight=w)
        else:
            self.model = HistGradientBoostingClassifier(**HGB_PARAMS)
            self.model.fit(x, y, sample_weight=w)
        return self

    def predict(self, x: np.ndarray) -> np.ndarray:
        if self.kind == "logistic":
            x = self.scaler.transform(x)
        return self.model.predict_proba(x)[:, 1]


def log_loss(y: np.ndarray, p: np.ndarray, w: np.ndarray) -> float:
    p = np.clip(p, 1e-12, 1 - 1e-12)
    return float(-np.average(y * np.log(p) + (1 - y) * np.log(1 - p), weights=w))


def purged_folds(train: pd.DataFrame, cal: pd.DatetimeIndex):
    """``purged_kfold_split`` on whole dates for a pooled panel (review F5).

    One row per session of the training span; a session's label end is the latest end among its events;
    the embargo is EMBARGO sessions.
    """
    lo, hi = int(train["p0"].min()), int(train["p0"].max())
    sessions = pd.DatetimeIndex(cal[lo : hi + 1]).as_unit("ns")
    ends = train.groupby("p0")["p1"].max()
    t1 = pd.Series(
        pd.DatetimeIndex(cal[ends.to_numpy()]).as_unit("ns"),
        index=sessions[ends.index.to_numpy() - lo],
    )
    pct = (EMBARGO + 0.5) / len(sessions)
    day = train["p0"].to_numpy() - lo
    for tr_idx, te_idx in purged_kfold_split(sessions, N_FOLDS, pct, t1):
        yield np.flatnonzero(np.isin(day, tr_idx)), np.flatnonzero(np.isin(day, te_idx))


def mda(train: pd.DataFrame, cal: pd.DatetimeIndex, kind: str, features: list, seed):
    """Mean decrease in accuracy by weighted log loss over purged folds (AFML 8.3)."""
    rng = np.random.default_rng(seed)
    x = train[features].to_numpy(float)
    y = train["meta"].to_numpy(int)
    w = train["w"].to_numpy(float)
    total = np.zeros(len(features))
    weight = 0.0
    for i, j in purged_folds(train, cal):
        m = MetaModel(kind).fit(x[i], y[i], w[i])
        base = log_loss(y[j], m.predict(x[j]), w[j])
        for k in range(len(features)):
            z = x[j].copy()
            z[:, k] = z[rng.permutation(len(j)), k]
            total[k] += (log_loss(y[j], m.predict(z), w[j]) - base) * w[j].sum()
        weight += w[j].sum()
    return dict(zip(features, total / weight))


def training_set(ev: pd.DataFrame, cal: pd.DatetimeIndex, year: int) -> pd.DataFrame:
    train = ev[train_mask(ev, cal, year)].copy()
    u = uniqueness(
        train["col"].to_numpy(), train["p0"].to_numpy(), train["p1"].to_numpy()
    )
    train["u"] = u
    train["w"] = u / np.nanmean(u)
    return train


def walk_forward(
    ev: pd.DataFrame,
    cal: pd.DatetimeIndex,
    primary: str,
    y0: int,
    importance: bool = True,
    on_year=None,
) -> dict:
    """Yearly refits on an expanding window; returns the out-of-sample events with p per model."""
    features = FEATURES[primary]
    years = range(y0, cal[-1].year + 1)
    oos = ev[ev["p0"] >= year_start(cal, y0)].copy()
    for kind in MODELS:
        oos[f"p_{kind}"] = np.nan
    imp, coefs, fits = [], [], []
    for year in years:
        train = training_set(ev, cal, year)
        te = (oos["t0"].dt.year == year).to_numpy()
        fit = {
            "year": year,
            "n_train": int(len(train)),
            "effective_n": float(train["u"].sum()),
            "train_base_rate": float(np.average(train["meta"], weights=train["w"])),
            "last_train_label_end": str(cal[int(train["p1"].max())].date()),
            "n_test": int(te.sum()),
        }
        x = train[features].to_numpy(float)
        for kind in MODELS:
            m = MetaModel(kind).fit(
                x, train["meta"].to_numpy(int), train["w"].to_numpy()
            )
            if te.any():
                oos.loc[te, f"p_{kind}"] = m.predict(
                    oos.loc[te, features].to_numpy(float)
                )
            if kind == "logistic":
                coefs.append({"year": year, **dict(zip(features, m.model.coef_[0]))})
            if importance:
                imp.append(
                    {
                        "year": year,
                        "model": kind,
                        **mda(train, cal, kind, features, [SEED, year]),
                    }
                )
        fits.append(fit)
        if on_year is not None:
            on_year(year, fit, imp, coefs)
    return {
        "oos": oos,
        "importance": pd.DataFrame(imp),
        "coefficients": pd.DataFrame(coefs),
        "fits": pd.DataFrame(fits),
    }


# ----------------------------------------------------------------------------- bet size, book
def bet_size(p: np.ndarray) -> np.ndarray:
    """AFML 10.3 for a take-or-skip meta-label: 2 N(z) - 1, floored at 0 (the side is never flipped)."""
    q = np.clip(p, 1e-6, 1 - 1e-6)
    z = (q - 0.5) / np.sqrt(q * (1 - q))
    return np.maximum(2 * norm.cdf(z) - 1, 0.0)


class Market:
    """Panel arrays on the return days of the out-of-sample span (row t: held after close t, earns t+1)."""

    def __init__(
        self, data: dict, eligible: pd.DataFrame, y0: int, columns: list | None = None
    ):
        tr = data["tr"] if columns is None else data["tr"][columns]
        close = data["close"] if columns is None else data["close"][columns]
        eligible = eligible if columns is None else eligible[columns]
        cal = tr.index
        self.start = year_start(cal, y0)
        self.end = len(cal) - 1  # last row with a next close
        rows = slice(self.start, self.end)
        self.cal = cal
        self.columns = list(tr.columns)
        self.dates = cal[rows]
        self.earn_dates = cal[self.start + 1 : self.end + 1]
        fwd = (tr.shift(-1) / tr - 1).iloc[rows].to_numpy(float)
        rf = data["rf"].shift(-1).iloc[rows].to_numpy(float)
        self.rf = rf
        self.excess = np.nan_to_num(fwd - rf[:, None])
        self.price = close.ffill().iloc[rows].to_numpy(float)
        self.days = (self.earn_dates - self.dates).days.to_numpy(float)
        self.eligible = eligible.iloc[rows].to_numpy(bool)
        self.n_eligible = self.eligible.sum(axis=1).astype(float)
        self.cost_model = ibkr_cost("ibkr_tiered", nav=NAV, slippage_bps=SLIPPAGE_BPS)

    def incidence(self, ev: pd.DataFrame) -> "Incidence":
        return Incidence(self, ev)

    def costs(self, w: np.ndarray) -> np.ndarray:
        """``IBKRFixedCost.__call__`` on arrays (checked equal in the run): fraction of NAV per day."""
        c = self.cost_model
        dw = np.abs(np.diff(w, axis=0, prepend=0.0))
        notional = dw * c.nav
        with np.errstate(invalid="ignore", divide="ignore"):
            shares = np.where(notional > 0, notional / self.price, 0.0)
        shares = np.nan_to_num(shares)
        fee = np.maximum(shares * c.per_share, c.min_per_order)
        fee = np.minimum(fee, notional * c.max_pct)
        fee = fee + shares * c.pass_through_per_share
        fee = fee + notional * c.regulatory_bps / 1e4
        fee = np.where(notional > 0, fee, 0.0)
        slip = notional * c.slippage_bps / 1e4
        return (fee + slip).sum(axis=1) / c.nav * c.scale

    def pnl(self, w: np.ndarray) -> dict:
        gross = (w * self.excess).sum(axis=1)
        borrow = BORROW * np.clip(-w, 0, None).sum(axis=1) * self.days / 360.0
        cost = self.costs(w)
        net = gross - borrow - cost
        return {
            "gross_excess": gross,
            "borrow": borrow,
            "cost": cost,
            "net_excess": net,
            "total": net + self.rf,
            "exposure": np.abs(w).sum(axis=1),
            "turnover": np.abs(np.diff(w, axis=0, prepend=0.0)).sum(axis=1),
        }


class Incidence:
    """Which (day, ETF) cells each event holds: from the close of t0 to the close of t1."""

    def __init__(self, mkt: Market, ev: pd.DataFrame):
        t, n = len(mkt.dates), len(mkt.columns)
        col = np.array([mkt.columns.index(c) for c in ev["ticker"]], int)
        lo = np.clip(ev["p0"].to_numpy() - mkt.start, 0, t)
        hi = np.clip(ev["p1"].to_numpy() - mkt.start, 0, t)
        length = hi - lo
        who = np.repeat(np.arange(len(ev)), length)
        offset = np.arange(length.sum()) - np.repeat(np.cumsum(length) - length, length)
        cell = (np.repeat(lo, length) + offset) * n + np.repeat(col, length)
        self.m = sparse.csr_matrix(
            (np.ones(len(who)), (cell, who)), shape=(t * n, len(ev))
        )
        self.count = np.asarray(self.m.sum(axis=1)).ravel()
        self.shape = (t, n)
        self.n_eligible = mkt.n_eligible

    def signal(self, value: np.ndarray) -> np.ndarray:
        """Average over the active events of side * size (AFML 10.4), per day and ETF."""
        a = self.m @ value
        return np.divide(
            a, self.count, out=np.zeros_like(a), where=self.count > 0
        ).reshape(self.shape)

    def weights(self, value: np.ndarray) -> np.ndarray:
        n = np.where(self.n_eligible > 0, self.n_eligible, 1.0)
        return self.signal(value) / n[:, None]


def stats(p: dict, mask: np.ndarray) -> dict:
    x = {k: v[mask] for k, v in p.items()}
    n = int(mask.sum())
    if n < 2:
        return {}
    equity = np.cumprod(1 + x["total"])
    dd = equity / np.maximum.accumulate(np.maximum(equity, 1.0)) - 1
    sd = x["net_excess"].std(ddof=1)
    sg = x["gross_excess"].std(ddof=1)
    years = n / 252
    return {
        "cagr": float(equity[-1] ** (1 / years) - 1),
        "vol": float(sd * np.sqrt(252)),
        "sharpe_net": float(x["net_excess"].mean() / sd * np.sqrt(252))
        if sd > 0
        else 0.0,
        "sharpe_gross": float(x["gross_excess"].mean() / sg * np.sqrt(252))
        if sg > 0
        else 0.0,
        "max_drawdown": float(dd.min()),
        "avg_exposure": float(x["exposure"].mean()),
        "turnover_per_year": float(x["turnover"].sum() / years),
        "cost_per_year": float(x["cost"].sum() / years),
        "borrow_per_year": float(x["borrow"].sum() / years),
        "final_equity": float(equity[-1]),
    }


def sharpe(x: np.ndarray) -> float:
    sd = x.std(ddof=1)
    return float(x.mean() / sd * np.sqrt(252)) if sd > 0 else 0.0


def scale_to(w: np.ndarray, target: np.ndarray) -> tuple[np.ndarray, float]:
    """Scale a whole weight series so its average gross exposure equals the target book's."""
    own = np.abs(w).sum(axis=1).mean()
    k = np.abs(target).sum(axis=1).mean() / own if own > 0 else 0.0
    return w * k, float(k)


def shuffle_within(value: np.ndarray, group: np.ndarray, rng) -> np.ndarray:
    """Permute values inside each group (ETF x side): the group keeps its own keep share or sizes."""
    slots = np.argsort(group, kind="stable")
    picks = np.lexsort((rng.random(len(group)), group))
    out = np.empty_like(value)
    out[slots] = value[picks]
    return out


def within_shuffle(size: np.ndarray, group: np.ndarray):
    """The plan's side-matched null: shuffle keep flags or sizes inside each ETF x side."""
    return lambda rng: shuffle_within(size, group, rng)


def calendar_shift(
    size: np.ndarray, group: np.ndarray, day: np.ndarray, n_days: int, edge: int = 252
):
    """Second null (plan.md s.17): move every ETF x side's decision path by one common calendar offset.

    Each group's decision on a day is that of its latest event (back-filled before the first). One offset
    per draw for the whole panel, so decisions stay clustered in time and across ETFs as the model's are.

    Found after the real-data runs (plan.md s.19b): filling across long gaps without an event of that side
    makes the drawn share time-weighted, so it does NOT keep each side's keep share. Not a side-matched null.
    """
    groups, gi = np.unique(group, return_inverse=True)
    day = np.minimum(day, n_days - 1)
    path = np.full((n_days, len(groups)), np.nan)
    path[day, gi] = size
    path = pd.DataFrame(path).ffill().bfill().to_numpy()
    return lambda rng: path[(day + int(rng.integers(edge, n_days - edge))) % n_days, gi]


def null_books(
    mkt: Market,
    inc: Incidence,
    side: np.ndarray,
    draw,
    target: np.ndarray,
    n_draws: int,
    seed,
    mask_seen: np.ndarray,
) -> dict:
    """Random gates or sizes (``draw(rng)``), same book rule, costs and equal-gross scaling."""
    rng = np.random.default_rng(seed)
    periods = {"all": np.ones(len(mkt.dates), bool)}
    if mask_seen.any():
        periods["to_2021"] = ~mask_seen
        periods["seen_2022on"] = mask_seen
    by = {k: {"net": [], "gross": []} for k in periods}
    equity = []
    for _ in range(n_draws):
        w, _k = scale_to(inc.weights(side * draw(rng)), target)
        p = mkt.pnl(w)
        for name, m in periods.items():
            by[name]["net"].append(sharpe(p["net_excess"][m]))
            by[name]["gross"].append(sharpe(p["gross_excess"][m]))
        equity.append(np.cumprod(1 + p["total"]))
    return {
        "sharpe": {
            k: {kk: np.array(vv) for kk, vv in v.items()} for k, v in by.items()
        },
        "equity_q": np.percentile(np.array(equity), [5, 50, 95], axis=0),
    }


def hold_weights(w: np.ndarray, mkt: Market, hold_map: dict) -> np.ndarray:
    """The DX38 minimum hold on a weight book; trade date = the next session. Never written per name."""
    frame = pd.DataFrame(w, index=mkt.dates, columns=mkt.columns)
    return apply_min_hold(frame, hold_map, mkt.earn_dates).to_numpy(float)


def baselines(mkt: Market, data: dict) -> dict:
    """Equal weight and inverse volatility, long only, on the eligible set; gross exposure 1."""
    n = np.where(mkt.n_eligible > 0, mkt.n_eligible, 1.0)
    ew = mkt.eligible / n[:, None]
    tr = data["tr"][mkt.columns]
    sig = pd.DataFrame({c: daily_vol(np.log(tr[c]).diff()) for c in mkt.columns})
    eligible = pd.DataFrame(mkt.eligible, index=mkt.dates, columns=mkt.columns)
    inv = (1.0 / sig).reindex(mkt.dates).where(eligible)
    inv = inv.div(inv.sum(axis=1), axis=0).fillna(0.0)
    # rebalance at the close of each month's last session (and on the first day)
    month = mkt.cal.to_period("M")
    month_end = np.append(month[:-1] != month[1:], True)[mkt.start : mkt.end]
    month_end[0] = True
    iv = inv[month_end].reindex(inv.index).ffill()
    return {"equal_weight": ew.astype(float), "inverse_vol": iv.to_numpy(float)}


def auc(y: np.ndarray, p: np.ndarray) -> float:
    return float(roc_auc_score(y, p)) if len(np.unique(y)) == 2 else float("nan")
