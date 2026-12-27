"""Ways of setting the weights, walked forward against equal volatility (G281, 2026-12-23).

``study.py`` calls :func:`run`. Saved monthly returns of our own books only, above cash, to 2025-09-30: no strategy is
run, no price is written. At each month end every method sees returns up to that day only (1, 3 or 5 years), its weights
earn from the next month, and every change of weight, drift included, costs 5 bp of what is traded. For the comparison
each result is scaled to 10% volatility over its whole life, which leaves its Sharpe ratio unchanged.

Five member sets: ``a`` the two strategies that got through their tests, in both forms of IDEA-070, and the base book
without gates; ``a3`` the same without the long-short book; ``b`` 37 saved books (20 cards and both base books), each joining after three
years (most of these cards failed: read it for the methods, not for the level; four of the books read the VIX as an
input: IDEA-047, both of IDEA-052, IDEA-096); ``b1`` the same, one book per card; ``c``
the five sleeves of the base book. Left out: every card on exchange data, IDEA-074 (reading restriction), IDEA-095 (45
months saved, a spent holdout).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
import yaml
from scipy.cluster.hierarchy import leaves_list, linkage
from scipy.optimize import nnls
from scipy.spatial.distance import squareform

from alpha_research.portfolio.allocator import (
    erc_weights,
    inverse_vol_sleeve,
    sleeve_returns,
)

ROOT = Path(__file__).resolve().parents[3]
END = pd.Timestamp("2025-09-30")
COST, NEED, YR = 5e-4, 36, 252**0.5
BASE = ROOT / "knowledge/studies/2026-12-12_base_book_components/results/daily.csv.gz"
LADDER = (
    ROOT / "knowledge/studies/2026-12-16_ladder-r1-r2-r4/results/ladder_daily.csv.gz"
)

#: card -> (signal, spec hash, the saved long-only book); a gated book has no long-only twin.
SCREENS = {
    "IDEA-070": ("momentum_after_gain_xs_idea070", "5841d4e5e602", "top_25"),
    "IDEA-001": ("stock_bond_corr_regime_idea001", "def9b1063282", "long_flat"),
    "IDEA-005": ("issuance_mix_xs_idea005", "992ae1dec907", "top_1"),
    "IDEA-006": ("rebalance_flow_6040_idea006", "aabd065043f8", "long_flat"),
    "IDEA-008": ("bab_equity_xs_idea008", "156a510dfa6a", "top_4"),
    "IDEA-016": ("reserve_drain_idea016", "260533001efe", "long_flat"),
    "IDEA-017": ("credit_equity_wedge_idea017", "6b4613fc0728", "top_1"),
    "IDEA-040": ("trend_saturation_track_a_idea040", "7287dfd45279", "long_flat"),
    "IDEA-049": ("duration_carry_ts_idea049", "ac9aa96981da", "long_flat"),
    "IDEA-051": ("dollar_trend_idea051", "7c5b5f792e13", "long_flat"),
    "IDEA-052": ("vol_spike_idea052", "c99db7a6f16b", "long_flat"),
    "IDEA-054": ("oil_shock_idea054", "667a0b7472e2", "long_flat"),
    "IDEA-055": ("oil_beta_diffusion_idea055", "689f35810c6c", "top_4"),
    "IDEA-056": ("seasonality_xs_idea056", "9a7add103cfe", "top_4"),
    "IDEA-062": ("lt_reversal_country_idea062", "f656fc18204e", "top_7"),
}
GATES = {
    "IDEA-036": ("cond_thresh_disp_gate_track_a_rp", "2e0d50340751"),
    "IDEA-047": ("cond_vix_term_gate_equity_rp", "75f68e9a2edb"),
    "IDEA-048": ("cond_vol_blend_track_a_rp", "1615ca1adcc4"),
    "IDEA-086": ("cond_trend_gate_6040_equity_leg", "b536673e126e"),
}
#: saved books with a known fault -> the same rule booked again with the fault mended (G302, 2026-12-27). IDEA-017: tied
#: funds share the place (correct_017.py). IDEA-051: the dollar index is read from its weekly release on (correct_051.py).
_AGAIN = ROOT / "knowledge/studies/2026-12-24_what_gets_in/results"
MENDED = {
    ("credit_equity_wedge_idea017", "top_1"): _AGAIN / "idea017_corrected.csv.gz",
    ("dollar_trend_idea051", "long_flat"): _AGAIN / "idea051_corrected.csv.gz",
    ("dollar_trend_idea051", "signal"): _AGAIN / "idea051_corrected_long_short.csv.gz",
}
A = ["M-010", "IDEA-070.long", "IDEA-070.ls", "M-020"]
NAMES = {
    "EV": "同样波动",
    "EC": "同样的钱",
    "ERC": "同样的风险贡献",
    "MINV": "波动最小",
    "MAXD": "最分散",
    "HRP": "分层平价（按钱）",
    "HRPu": "分层平价（先调到同样波动）",
    "MV": "按过去的收益优化",
}
METHODS = ["EC", "ERC", "MINV", "MAXD", "HRP", "HRPu", "MV"]
CONF = (
    [("EV", "units"), ("EC", "money"), ("EC", "units")]
    + [(m, "units") for m in METHODS[1:]]
    + [(m, "target") for m in ["EV", *METHODS]]
)
LOOK, EVERY = (1, 3, 5), {"monthly": 1, "quarterly": 3}
FEWEST = {"a": 4, "a3": 3, "b": 5, "b1": 5, "c": 5}
#: Most cards' files stop on 2025-03-25, so sets b and b1 end with the last full month they share.
LAST = {
    "a": "2025-09",
    "a3": "2025-09",
    "b": "2025-02",
    "b1": "2025-02",
    "c": "2025-09",
}


# ------------------------------------------------------------------------------------------------------- saved series
def folder(shared: Path, signal: str, short: str) -> Path:
    return next((shared / "data/signal_runs" / signal).glob(short + "*"))


def gated(f: Path) -> pd.Series:
    """A condition test's gated book above cash, with the bill rate the run itself saved (paid per session)."""
    s = pd.read_parquet(f / "stages/05_portfolio/returns_gated.parquet")["value"]
    rate = pd.read_parquet(f / "stages/01_data/fred.value.parquet")["DTB3"]
    rate = rate.reindex(s.index.union(rate.index)).ffill().reindex(s.index)
    return (s - (rate / 100 / 252).fillna(0.0)).dropna()


def screened(f: Path, book: str) -> pd.Series:
    mended = MENDED.get((f.parent.name, book))
    if mended:
        return pd.read_csv(mended, index_col=0, parse_dates=True)["net"].dropna()
    return pd.read_parquet(f / f"stages/05_portfolio/portfolio_{book}.parquet")[
        "net"
    ].dropna()


def members(shared: Path) -> Dict[str, pd.Series]:
    """The 37 saved books, daily and above cash, each from its first position on."""
    base = pd.read_csv(BASE, index_col=0, parse_dates=True)
    out = {"M-010": base["TD"] - base["cash"]}
    for card, (sig, short, long_only) in SCREENS.items():
        f = folder(shared, sig, short)
        out[card + ".long"], out[card + ".ls"] = screened(f, long_only), screened(
            f, "signal"
        )
        if card == "IDEA-070":
            out["M-020"] = base["none"] - base["cash"]
    for card, (sig, short) in GATES.items():
        out[card] = gated(folder(shared, sig, short))
    lad = pd.read_csv(LADDER, index_col=0, parse_dates=True)["R5"].dropna()
    out["IDEA-096"] = lad  # ladder.py saved it above cash already
    order = A + sorted(
        k for k in out if k not in A
    )  # a fixed order: the tree method depends on it where distances tie
    out = {k: out[k][out[k].index <= END].astype(float) for k in order}
    return {k: v.loc[v[v.abs() > 1e-9].index[0] :] for k, v in out.items()}


def sleeves(shared: Path) -> Dict[str, pd.Series]:
    """The five sleeves of the base book at unit size, above cash, by the book's own functions on its saved prices."""
    p = yaml.safe_load(
        (
            ROOT / "alpha_research/research/pool/rp_trend_book_v1/manifest.yaml"
        ).read_text()
    )["params"]
    saved = pd.read_parquet(
        shared / "data/backtest_runs/d8cba4eb/stages/01_data/prices.parquet"
    )
    tick = [t for s in p["sleeves"].values() for t in s]
    lake = {}
    for t in tick:
        d = pd.read_parquet(
            shared
            / f"data_lake/clean/yfinance/bars/etf_us/1d/symbol={t}/part-000.parquet",
            columns=["session_date", "ret_total"],
        )
        s = pd.Series(d["ret_total"].to_numpy(float), pd.to_datetime(d["session_date"]))
        lake[t] = s[s.index <= END]
    more = pd.DataFrame(lake)
    more = more.loc[more.index > saved.index[-1], tick]
    prices = pd.concat([saved[tick], saved[tick].iloc[-1] * (1 + more).cumprod()])
    parts = {
        n: inverse_vol_sleeve(prices, t, int(p["vol_window"]))
        for n, t in p["sleeves"].items()
    }
    base = pd.read_csv(BASE, index_col=0, parse_dates=True)
    unit = (
        sleeve_returns(parts, prices)
        .reindex(base.index)
        .sub(base["cash"], axis=0)
        .dropna()
    )
    return {c: unit[c] for c in unit}


def full_months(s: pd.Series) -> pd.Series:
    """Full calendar months only, compounded."""
    g = (1 + s).groupby(s.index.to_period("M")).prod() - 1
    first, last = s.index[0], s.index[-1]
    if first.day > 7:
        g = g.iloc[1:]
    if (last + pd.offsets.BDay(3)).month == last.month and last < pd.Timestamp(
        "2025-09-29"
    ):
        g = g.iloc[:-1]
    return g


# ------------------------------------------------------------------------------------------------------------ methods
def tangent(C, m):
    """Weights >= 0 with the highest m'x / sqrt(x'Cx) (exact, by non-negative least squares); None if no m is above 0."""
    if not (m > 0).any():
        return None
    L = np.linalg.cholesky(C + 1e-10 * np.eye(len(C)))
    y, _ = nnls(L.T, np.linalg.solve(L, m), maxiter=50 * len(C))
    return y / y.sum()


def units(w, s):
    p = w * s
    return p / p.sum()


def hrp(V):
    """Lopez de Prado (2016): single linkage on the correlation distance, then bisection by inverse cluster variance."""
    s = np.sqrt(np.diag(V))
    n = len(V)
    D = np.sqrt(np.clip((1 - V / np.outer(s, s)) / 2, 0, None))
    np.fill_diagonal(D, 0)
    E = np.sqrt(((D[:, :, None] - D[:, None, :]) ** 2).sum(0))
    np.fill_diagonal(E, 0)
    order = leaves_list(linkage(squareform((E + E.T) / 2, checks=False), "single"))
    w, todo = np.ones(n), [list(order)]

    def var(c):
        sub = V[np.ix_(c, c)]
        iv = 1 / np.diag(sub)
        iv = iv / iv.sum()
        return iv @ sub @ iv

    while todo:
        c = todo.pop()
        if len(c) < 2:
            continue
        a, b = c[: len(c) // 2], c[len(c) // 2 :]
        va, vb = var(a), var(b)
        w[a] *= 1 - va / (va + vb)
        w[b] *= va / (va + vb)
        todo += [a, b]
    return w / w.sum()


def parts(name, C, s, sr, T):
    """Shares of stand-alone risk, sum 1. C: correlation (shrunk), s: volatilities, sr: past Sharpe a month, T: months."""
    n = len(s)
    one = np.ones(n)
    if name == "EV":
        return one / n
    if name == "EC":
        return units(one, s)
    if name == "ERC":
        return erc_weights(C)
    if name == "MINV":
        return units(tangent(C * np.outer(s, s) / s.mean() ** 2, one), s)
    if name == "MAXD":
        return tangent(C, one)
    if name == "HRP":
        return units(hrp(C * np.outer(s, s)), s)
    if name == "HRPu":
        return hrp(C)
    # MV: past Sharpe ratios pulled towards their average (Bayes-Stein, Jorion 1986), then the best mix of them
    d = sr - sr.mean()
    k = (n + 2) / (n + 2 + T * d @ np.linalg.solve(C, d))
    p = tangent(C, (1 - k) * sr + k * sr.mean())
    return one / n if p is None else p


def shrunk_cov(Z):
    """Ledoit-Wolf (2004) covariance, pulled towards a multiple of the identity."""
    X = Z - Z.mean(0)
    n, p = X.shape
    S = X.T @ X / n
    mu = np.trace(S) / p
    d2 = ((S - mu * np.eye(p)) ** 2).sum() / p
    b2 = (((X**2).T @ (X**2)).sum() / n - (S**2).sum()) / n / p
    k = min(b2, d2) / d2 if d2 > 0 else 0.0
    return (1 - k) * S + k * mu * np.eye(p)


# ------------------------------------------------------------------------------------------------------- walk forward
class MemberSet:
    def __init__(self, name: str, daily: Dict[str, pd.Series]):
        self.name, self.keys = name, list(daily)
        self.M = pd.DataFrame({k: full_months(v) for k, v in daily.items()}).loc[
            : LAST[name]
        ]
        self.one_clock = (
            name == "c"
        )  # the screens run open to open, the reviews close to close: months there
        have = self.M.notna()
        self.hist = have.cumsum()
        self.next = have.shift(-1).fillna(False).astype(bool)
        ok = ((self.hist >= NEED) & self.next).sum(axis=1) >= FEWEST[name]
        self.t0 = ok.idxmax()
        self.resets = self.M.index[self.M.index >= self.t0][:-1]
        self.F = pd.DataFrame(daily)
        by = self.F.index.to_period("M")
        self.cum = []
        for q in (
            self.F.groupby(by).count(),
            self.F.groupby(by).sum(),
            (self.F**2).groupby(by).sum(),
        ):
            q = q.reindex(self.M.index).fillna(0).cumsum().to_numpy()
            self.cum.append(np.vstack([np.zeros(len(self.keys)), q]))
        self.pos = {q: i for i, q in enumerate(self.M.index)}
        self.F = self.F.fillna(0.0)
        self.mem = [
            [k for k in self.keys if self.hist.at[t, k] >= NEED and self.next.at[t, k]]
            for t in self.resets
        ]
        self.cache: dict = {}
        self.fits: dict = {}

    def inputs(self, mem: List[str], a, b):
        """Volatility, shrunk correlation and Sharpe a month of ``mem`` over months a..b."""
        key = (tuple(mem), a, b)
        if key in self.cache:
            return self.cache[key]
        ia, ib = self.pos[a], self.pos[b] + 1
        ix = [self.keys.index(k) for k in mem]

        def sd(i0):
            n, x, xx = (c[ib, ix] - c[i0, ix] for c in self.cum)
            return np.sqrt(np.maximum(xx - x * x / n, 0) / (n - 1)) * YR

        vol = np.maximum(
            sd(ia), sd(0) / 4
        )  # a book that sat in cash for a year is not taken for riskless
        X = (
            self.F.loc[a.start_time : b.end_time, mem]
            if self.one_clock
            else self.M.loc[a:b, mem]
        )
        s = X.std()
        Z = ((X - X.mean()) / s.where(s > 1e-9)).fillna(0.0).to_numpy()
        V = shrunk_cov(Z)
        g = np.sqrt(np.diag(V))
        sr = self.M.loc[a:b, mem].mean().to_numpy() * 12 / vol / 12**0.5
        self.cache[key] = (vol, V / np.outer(g, g), sr, len(self.M.loc[a:b]))
        return self.cache[key]

    def window(self, t, look: int, sample: str):
        if sample == "out":
            return max(t - 12 * look + 1, self.M.index[0]), t
        i = (t - self.t0).n // (
            12 * look
        )  # in sample: the block of years that holds the month earned
        a = self.t0 + 1 + i * 12 * look
        b = min(a + 12 * look - 1, self.M.index[-1])
        return max(b - 12 * look + 1, self.t0 + 1), b

    def walk(
        self, method: str, size: str, look: int, every: int, sample: str = "out"
    ) -> pd.Series:
        """Monthly return after costs. size: parts of risk, of money, or the whole book sized to 10% by its estimate."""
        w = np.zeros(len(self.keys))
        out = []
        for n, t in enumerate(self.resets):
            mem = self.mem[n]
            ix = [self.keys.index(k) for k in mem]
            inn = np.isin(np.arange(len(self.keys)), ix)
            new = None
            if n % every == 0:
                key = (method, tuple(mem), t, look, sample)
                vol, C, sr, T = self.inputs(mem, *self.window(t, look, sample))
                if key not in self.fits:
                    p = parts(method, C, vol, sr, T)
                    self.fits[key] = (p, float(np.sqrt(p @ C @ p)))
                p, together = self.fits[key]
                x = (
                    np.full(len(mem), 1 / len(mem))
                    if size == "money"
                    else p * 0.10 / vol
                )
                new = np.zeros(len(w))
                new[ix] = x / together if size == "target" else x
            elif w[~inn].any():
                new = np.where(inn, w, 0.0)
            cost = 0.0
            if new is not None:
                cost, w = COST * np.abs(new - w).sum(), new
            r = np.where(inn, self.M.loc[t + 1].to_numpy(), 0.0)
            g = float(w @ r)
            out.append(g - cost)
            w = w * (1 + r) / (1 + g)
        return pd.Series(out, index=self.resets + 1)


# ------------------------------------------------------------------------------------------------------------ numbers
def nw(x, lag: int = 6) -> float:
    """Mean over its Newey-West standard error."""
    x = np.asarray(x, float)
    n, e = len(x), x - x.mean()
    v = e @ e / n
    for j in range(1, min(lag, n - 1) + 1):
        v += 2 * (1 - j / (lag + 1)) * (e[j:] @ e[:-j]) / n
    return float(x.mean() / np.sqrt(v / n)) if v > 1e-20 else 0.0


def sharpe(r) -> float:
    return float(r.mean() / r.std() * 12**0.5)


def drawdown(r) -> float:
    g = np.cumprod(np.r_[1.0, 1 + np.asarray(r)])
    return float((g / np.maximum.accumulate(g) - 1).min())


def ten(r):
    return r * (0.10 / (r.std() * 12**0.5))


def compare(
    s: MemberSet, stocks: pd.Series
) -> Tuple[List[dict], Dict[Tuple, pd.Series]]:
    """Every method and setting out of sample, plus the in-sample twin at the reference setting (monthly, 3 years).

    ``bad``: the average month in the worst tenth of the S&P 500's months, where ``stocks`` covers the whole walk.
    """
    rows, kept = [], {}
    for every, step in EVERY.items():
        for look in LOOK:
            for sample in ("out", "in"):
                if sample == "in" and (every, look) != ("monthly", 3):
                    continue
                base = None
                for method, size in CONF:
                    if size == "money" and look != 3 and sample == "out":
                        continue  # equal money needs no estimate: one variant a reset, not three
                    if base is None:
                        base = ten(s.walk("EV", "units", look, step, sample))
                    x = ten(s.walk(method, size, look, step, sample))
                    d = x - base
                    m = stocks.reindex(x.index)
                    bad = m.nsmallest(round(len(m) / 10)).index
                    rows.append(
                        dict(
                            set=s.name,
                            reset=every,
                            look=look,
                            sample=sample,
                            method=method,
                            size=size,
                            sharpe=sharpe(x),
                            dd=drawdown(x),
                            bad=None if m.isna().any() else float(x[bad].mean()),
                            diff=float(d.mean() * 12),
                            t=nw(d),
                        )
                    )
                    if (every, look, sample) == ("monthly", 3, "out"):
                        kept[(method, size)] = x
    return rows, kept


def persistence(s: MemberSet, look: int, ahead: int) -> dict:
    """Rank correlation, across members or pairs, of the past window with the next one; blocks that do not overlap."""
    M, got = s.M, {"volatility": [], "correlation": [], "sharpe": []}
    for i in range(M.index.get_loc(s.t0), len(M) - ahead, ahead):
        P, F = M.iloc[i - look + 1 : i + 1], M.iloc[i + 1 : i + 1 + ahead]
        k = [
            c
            for c in M
            if P[c].notna().all()
            and F[c].notna().all()
            and P[c].std() > 1e-6
            and F[c].std() > 1e-6
        ]
        if len(k) < 5 or len(P) < look:
            continue
        a, b = P[k], F[k]
        up = np.triu_indices(len(k), 1)
        for q, x, y in (
            ("volatility", a.std(), b.std()),
            ("sharpe", a.mean() / a.std(), b.mean() / b.std()),
            ("correlation", a.corr().to_numpy()[up], b.corr().to_numpy()[up]),
        ):
            x, y = pd.Series(np.asarray(x)), pd.Series(np.asarray(y))
            got[q].append(float(x.corr(y, method="spearman")))
    first = str(M.index[M.index.get_loc(s.t0) - look + 1])
    return {q: dict(mean=float(np.mean(v)), blocks=v) for q, v in got.items()} | {
        "first": first,
        "last": str(M.index[-1]),
    }


def persistence_all_starts(s: MemberSet, span: int) -> dict:
    """:func:`persistence` from every possible start month: where the blocks begin is arbitrary and moves the result."""
    first, runs = s.t0, []
    at = s.M.index.get_loc(first)
    for k in range(span):
        s.t0 = s.M.index[at + k]
        runs.append(persistence(s, span, span))
    s.t0 = first
    out: dict = {
        q: dict(
            mean=float(np.mean([r[q]["mean"] for r in runs])),
            low=min(r[q]["mean"] for r in runs),
            high=max(r[q]["mean"] for r in runs),
            starts=[r[q]["mean"] for r in runs],
        )
        for q in ("volatility", "correlation", "sharpe")
    }
    pairs = [len(r["sharpe"]["blocks"]) for r in runs]
    return out | dict(
        first=runs[0]["first"],
        last=runs[0]["last"],
        fewest=min(pairs),
        most=max(pairs),
    )


def run(shared: Path, cache: Path) -> dict:
    """Everything the page says about optimizers. One set at a time, kept in ``cache`` so that a stop loses little."""
    cache.mkdir(parents=True, exist_ok=True)
    books = members(shared)
    base = pd.read_csv(BASE, index_col=0, parse_dates=True)
    stocks = full_months((base["SPY"] - base["cash"]).dropna())
    one = [k for k in books if not k.endswith(".ls")]
    sets = {
        "a": {k: books[k] for k in A},
        "a3": {k: books[k] for k in A if k != "IDEA-070.ls"},
        "b": books,
        "b1": {k: books[k] for k in one},
        "c": sleeves(shared),
    }
    out: dict = {"rows": [], "sets": {}}
    for name, daily in sets.items():
        f = cache / f"set_{name}.json"
        if not f.exists():
            s = MemberSet(name, daily)
            rows, kept = compare(s, stocks)
            n = [len(m) for m in s.mem]
            got = dict(
                rows=rows,
                about=dict(
                    first=str(s.resets[0] + 1),
                    last=str(s.resets[-1] + 1),
                    months=len(s.resets),
                    fewest=min(n),
                    most=max(n),
                ),
            )
            if name == "b":
                late = {
                    m: (kept[(m, "units")] - kept[("EV", "units")]).loc["2011-01":]
                    for m in ("ERC", "MINV", "MAXD")
                }
                got["from_2011"] = {
                    m: dict(diff=float(d.mean() * 12), t=nw(d), months=len(d))
                    for m, d in late.items()
                }
                got["persistence"] = persistence_all_starts(s, 36)
            f.write_text(json.dumps(got))
        got = json.loads(f.read_text())
        out["rows"] += got["rows"]
        out["sets"][name] = got["about"]
        out |= {k: v for k, v in got.items() if k in ("from_2011", "persistence")}
    return out
