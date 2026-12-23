"""Does a second strategy help the base book, and does an optimizer beat equal volatility? (G281, 2026-12-23)

Everything the page shows, from SAVED daily series: no strategy is run, no recorded screen is read again, nothing after
2025-09-30. Writes ``results.json`` (aggregates, and the daily returns above cash of four of our own books; no vendor
price). Usage (repo root, data under ``IBKR_SHARED_ROOT``)::

    python knowledge/studies/2026-12-23_combination_and_optimizers/study.py

Two ways of sizing are used, and each number says which:

* ``fixed``: each book is brought to 10% volatility a year by one number from its whole record. For reading only.
* ``past``: the volatility known at the previous month end (all past years, 3 years, 1 year or 36 months), moves between
  books cost 5 bp of what is traded, and the finished mix is scaled once to 10% so that drawdowns compare.

Books that rest on exchange data are left out everywhere (licence). Three saved books read the VIX as an input (one of
IDEA-047, two of IDEA-052): they are in the count of 45 and are not written to ``results.json`` one by one.
"""

from __future__ import annotations

import json
import math
import os
import sys
import tempfile
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import optimizers as op  # noqa: E402
from optimizers import END, drawdown, sharpe, ten  # noqa: E402

SHARED = Path(os.environ.get("IBKR_SHARED_ROOT") or op.ROOT)
CACHE = Path(
    os.environ.get("G281_CACHE") or Path(tempfile.gettempdir()) / "g281_optimizers"
)
SHARES = [round(0.05 * i, 2) for i in range(11)]
GROSS = {
    "M-010": 0.485,
    "M-020": 1.152,
}  # average dollars held per dollar, for the cost of moving between books
PERIODS = {
    "2006-09–2010": ("2006-09", "2010-12"),
    "2011–2015": ("2011-01", "2015-12"),
    "2016–2020": ("2016-01", "2020-12"),
    "2021–2025-09": ("2021-01", "2025-09"),
}

#: The 45 saved books of 19 other cards: card, signal, spec hash, books, VIX as an input, what it does (for the hover).
#: The recorded screens and condition tests with a verdict on 2026-12-23, without the cards on exchange data, IDEA-074
#: (reading restriction) and IDEA-070 itself.
SAVED = [
    ("IDEA-037", "tsmom_12_1_track_a", "f2314dd5bfc8", "long_flat", False, "12 个月趋势"),
    ("IDEA-037", "ewmac_multi_track_a", "95a8b25d070c", "long_flat", False, "均线趋势"),
    ("IDEA-037", "breakout_multi_track_a", "8ac04a8d79cb", "long_flat", False, "突破趋势"),
    (
        "IDEA-037",
        "cond_trend_gate_equity_rp",
        "1466c375f901",
        None,
        False,
        "风险平价，趋势转坏时离场",
    ),
    ("IDEA-047", "cond_vix_term_gate_equity_rp", "75f68e9a2edb", None, True, ""),
    (
        "IDEA-047",
        "cond_rv_stress_gate_equity_rp",
        "c761ce2f5f43",
        None,
        False,
        "股票组合，波动大时离场",
    ),
    (
        "IDEA-001",
        "stock_bond_corr_regime_idea001",
        "def9b1063282",
        "long_flat",
        False,
        "股票和债券同涨还是反着走",
    ),
    (
        "IDEA-001",
        "stock_bond_hmm_regime_idea001",
        "db0b9ffbc9de",
        "long_flat",
        False,
        "股债状态模型",
    ),
    (
        "IDEA-001",
        "cond_sbcorr_gate_6040_bond_leg",
        "a03fd002a0e9",
        None,
        False,
        "60/40，债券对冲失灵时卖掉债券",
    ),
    (
        "IDEA-049",
        "duration_carry_ts_idea049",
        "ac9aa96981da",
        "long_flat",
        False,
        "债券持有收益，决定何时拿",
    ),
    (
        "IDEA-049",
        "duration_carry_xs_idea049",
        "7b57ae7e7e19",
        "top_1",
        False,
        "债券持有收益，挑期限",
    ),
    (
        "IDEA-006",
        "rebalance_flow_6040_idea006",
        "aabd065043f8",
        "long_flat",
        False,
        "月底再平衡资金流",
    ),
    ("IDEA-008", "bab_equity_xs_idea008", "156a510dfa6a", "top_4", False, "低贝塔股票"),
    ("IDEA-005", "issuance_mix_xs_idea005", "992ae1dec907", "top_1", False, "国债发行结构"),
    (
        "IDEA-036",
        "cond_thresh_disp_gate_track_a_rp",
        "2e0d50340751",
        None,
        False,
        "离趋势触发点的距离",
    ),
    (
        "IDEA-040",
        "trend_saturation_track_a_idea040",
        "7287dfd45279",
        "long_flat",
        False,
        "趋势资金过满",
    ),
    (
        "IDEA-016",
        "reserve_drain_idea016",
        "260533001efe",
        "long_flat",
        False,
        "央行准备金减少",
    ),
    ("IDEA-048", "cond_vol_blend_track_a_rp", "1615ca1adcc4", None, False, "快慢两种波动"),
    ("IDEA-051", "dollar_trend_idea051", "7c5b5f792e13", "long_flat", False, "美元趋势"),
    ("IDEA-052", "vol_spike_idea052", "c99db7a6f16b", "long_flat", True, ""),
    ("IDEA-054", "oil_shock_idea054", "667a0b7472e2", "long_flat", False, "油价冲击"),
    (
        "IDEA-017",
        "credit_equity_wedge_idea017",
        "6b4613fc0728",
        "top_1",
        False,
        "信用债对股票",
    ),
    (
        "IDEA-055",
        "oil_beta_diffusion_idea055",
        "689f35810c6c",
        "top_4",
        False,
        "各国股市对油价的反应",
    ),
    ("IDEA-056", "seasonality_xs_idea056", "9a7add103cfe", "top_4", False, "同一月份的季节性"),
    (
        "IDEA-062",
        "lt_reversal_country_idea062",
        "f656fc18204e",
        "top_7",
        False,
        "跌得久的国家股市反转",
    ),
    (
        "IDEA-086",
        "cond_trend_gate_6040_equity_leg",
        "b536673e126e",
        None,
        False,
        "60/40，趋势转坏时卖掉股票",
    ),
]


# ------------------------------------------------------------------------------------------------------- saved series
def above_cash(s: pd.Series) -> pd.Series:
    """Less the 3-month bill rate of the day before, over the calendar days in between (FRED DTB3)."""
    f = (
        SHARED
        / "data_lake/clean/fred/macro/global/native/series_id=DTB3/part-000.parquet"
    )
    r = pd.read_parquet(f).set_index("date")["value"].astype(float).dropna()
    days = s.index.to_series().diff().dt.days.fillna(1).values
    return (
        s
        - r.reindex(s.index, method="ffill").shift(1).fillna(0).values
        / 100
        / 360
        * days
    )


def months(s: pd.Series) -> pd.Series:
    return (1 + s).groupby(s.index.to_period("M")).prod() - 1


def series() -> Dict[str, pd.Series]:
    """Daily, above cash, cut at 2025-09-30. ``recorded`` is M-010's whole-share replay at $100,000, as its review saved it
    (it stops on 2025-03-25); ``recorded paper`` is the paper series of the same review; ``M-010`` is the paper book
    carried on to 2025-09-30 by the base-book study."""
    f = op.folder(SHARED, *op.SCREENS["IDEA-070"][:2])
    run = SHARED / "data/backtest_runs/d8cba4eb"
    rec = pd.read_parquet(run / "daily_returns.parquet")["returns"]
    on_paper = pd.read_parquet(run / "stages/05_portfolio/vectorized_returns.parquet")
    rep = pd.read_parquet(f / "stages/05b_native/native_returns_top_25.parquet")["net"]
    spy = pd.read_parquet(
        SHARED / "data_lake/clean/yfinance/bars/etf_us/1d/symbol=SPY/part-000.parquet"
    )
    spy = (
        spy.set_index(pd.to_datetime(spy["session_date"]))["ret_total"]
        .astype(float)
        .dropna()
    )
    base = pd.read_csv(op.BASE, index_col=0, parse_dates=True)
    out = {
        "recorded": above_cash(rec),
        "recorded paper": above_cash(on_paper["net"]),
        "paper": op.screened(f, "top_25"),
        "replay": above_cash(rep),
        "SPY": above_cash(spy[spy.index <= END]),
        "M-010": base["TD"] - base["cash"],
        "M-020": base["none"] - base["cash"],
        "SPY study": base["SPY"] - base["cash"],
        "60/40": base["60/40"] - base["cash"],
        "long short": op.screened(f, "signal"),
        "all equal": op.screened(f, "equal_weight"),
    }
    return {k: v[v.index <= END].dropna().astype(float) for k, v in out.items()}


# --------------------------------------------------------------------------------------------- 1. 070 or SPY beside M-010
def beside(S: Dict[str, pd.Series]) -> dict:
    names = {
        "recorded": "M-010",
        "paper": "paper",
        "replay": "replay",
        "SPY": "SPY",
        "long short": "ls",
    }
    D = (
        pd.concat({n: months(S[k]) for k, n in names.items()}, axis=1)
        .dropna()
        .iloc[1:-1]
    )  # full months only
    Z = D / D.std() * 0.10 / 12**0.5
    bad = D["SPY"].nsmallest(round(len(D) / 10)).index
    out = dict(
        first=str(D.index[0]),
        last=str(D.index[-1]),
        months=len(D),
        bad_months=len(bad),
        shares=SHARES,
    )
    out["alone"] = {
        c: dict(
            sharpe=sharpe(D[c]),
            corr=float(D[c].corr(D["M-010"])),
            dd=drawdown(Z[c]),
            bad=float(Z.loc[bad, c].mean()),
            needs=float(D[c].corr(D["M-010"])) * sharpe(D["M-010"]),
        )
        for c in D
    }
    out["alone"]["60/40"] = dict(
        zip(
            ("sharpe", "dd", "bad"),
            (lambda x: (sharpe(x), drawdown(ten(x)), float(ten(x)[bad].mean())))(
                months(S["60/40"]).loc[D.index]
            ),
        )
    )
    known = D.rolling(36).std().shift(1).dropna()
    Y = D.loc[known.index] / known * 0.10 / 12**0.5
    out["past36"] = dict(first=str(Y.index[0]), last=str(Y.index[-1]), months=len(Y))
    for c in ("paper", "replay", "SPY"):
        mix = {w: (1 - w) * Z["M-010"] + w * Z[c] for w in SHARES}
        out[c] = dict(
            sharpe=[sharpe(x) for x in mix.values()],
            dd=[drawdown(ten(x)) for x in mix.values()],
            bad=[float(ten(x)[bad].mean()) for x in mix.values()],
        )
        out["past36"][c] = [sharpe((1 - w) * Y["M-010"] + w * Y[c]) for w in SHARES]
    out["past36"]["dd"] = drawdown(ten(Y["M-010"]))
    # the same months with M-010's paper series in place of its whole-share replay
    q = months(S["recorded paper"]).loc[D.index]
    q = q / q.std() * 0.10 / 12**0.5
    out["paper_base"] = dict(alone=sharpe(q)) | {
        c: sharpe(0.9 * q + 0.1 * Z[c]) for c in ("paper", "replay")
    }
    # the same mixes day by day, for the growth chart: the monthly multiples, held constant
    k = 0.10 / 12**0.5 / D.std()
    d = pd.concat(
        {n: S[key] for key, n in names.items() if n not in ("SPY", "ls")}
        | {"60/40": S["60/40"]},
        axis=1,
        sort=True,
    )
    d = d.loc[str(D.index[0]) : str(D.index[-1])].dropna()
    a = d["M-010"] * k["M-010"]
    day = pd.DataFrame(
        {
            "M-010": a,
            "M-230": 0.9 * a + 0.1 * k["paper"] * d["paper"],
            "M-231": 0.9 * a + 0.1 * k["replay"] * d["replay"],
            "M-001": d["60/40"],
        }
    )
    day = day * (0.10 / (day.std() * 252**0.5))
    out["days"] = {}
    for c in day:
        g = (1 + day[c]).cumprod()
        fall = g / np.maximum(g.cummax(), 1) - 1
        out["days"][c] = dict(
            sharpe=float(day[c].mean() / day[c].std() * 252**0.5),
            dd=float(fall.min()),
            trough=str(fall.idxmin().date()),
        )
    # the same four from 2010 on, each brought to 10% again: a later start can turn the order round
    late = day.loc["2010-01-01":]
    late = late * (0.10 / (late.std() * 252**0.5))
    out["days_2010"] = {}
    for c in late:
        g = (1 + late[c]).cumprod()
        out["days_2010"][c] = dict(
            sharpe=float(late[c].mean() / late[c].std() * 252**0.5),
            dd=float((g / np.maximum(g.cummax(), 1) - 1).min()),
        )
    # full calendar years: how much more a mix earned than M-010 alone
    full = day.loc["2006-01-01":"2024-12-31"]
    y = (1 + full).groupby(full.index.year).prod() - 1
    out["years"] = dict(
        year=[int(v) for v in y.index],
        paper=[float(v) for v in y["M-230"] - y["M-010"]],
        replay=[float(v) for v in y["M-231"] - y["M-010"]],
    )
    return out, day


# ------------------------------------------------------------------------- 2. sizes known beforehand, 2006-09 to 2025-09
class Past:
    """Monthly mixes whose sizes come from the volatility known at the previous month end."""

    def __init__(self, S: Dict[str, pd.Series]):
        self.S = {
            "M-010": S["M-010"],
            "M-020": S["M-020"],
            "paper": S["paper"],
            "ls": S["long short"],
            "SPY": S["SPY study"],
            "all equal": S["all equal"],
        }
        self.M = pd.DataFrame({k: months(v) for k, v in self.S.items()})
        self.tried: set = set()

    def vol(self, window: Optional[int]) -> pd.DataFrame:
        out = {}
        for k, s in self.S.items():
            r = (
                s.expanding(252)
                if window is None
                else s.rolling(window, min_periods=min(252, window))
            )
            v = (r.std() * 252**0.5).groupby(s.index.to_period("M")).last()
            seen = s.expanding(252).std().groupby(s.index.to_period("M")).last().notna()
            out[k] = v.where(seen)
        return pd.DataFrame(out)

    def sizes(self, way: str) -> pd.DataFrame:
        if way == "fixed":
            idx = pd.period_range("2005-08", "2025-09", freq="M")
            return pd.DataFrame(
                {
                    k: pd.Series(s["2005-09":].std() * 252**0.5, index=idx)
                    for k, s in self.S.items()
                }
            )
        return self.vol({"all past": None, "3 years": 756, "1 year": 252}[way])

    def mix(
        self,
        shares: Dict[str, float],
        way: str = "all past",
        vol: Optional[pd.DataFrame] = None,
    ) -> pd.Series:
        shares = {k: w for k, w in shares.items() if w > 0}
        self.tried.add((tuple(sorted(shares.items())), way))
        v = self.sizes(way) if vol is None else vol
        ks = list(shares)
        g = np.array([GROSS.get(k, 1.0) for k in ks])
        idx = pd.period_range("2006-09", "2025-09", freq="M")
        held, out = None, []
        for t in idx:
            w = np.array([shares[k] * 0.10 / v.at[t - 1, k] for k in ks])
            r = self.M.loc[t, ks].to_numpy()
            cost = (
                0.0 if held is None else float((np.abs(w - held) * g).sum()) * 5 / 1e4
            )
            x = float(w @ r) - cost
            held = w * (1 + r) / (1 + x)
            out.append(x)
        return pd.Series(out, idx)


def influence(r):
    z = (r - r.mean()) / r.std(ddof=0)
    return z - r.mean() / r.std(ddof=0) / 2 * (z**2 - 1)


def gap_t(a, b, lag: int = 4) -> float:
    """t value of the difference of two Sharpe ratios, months allowed to depend on each other (Ledoit-Wolf 2008)."""
    e = (influence(a) - influence(b)).to_numpy()
    n = len(e)
    v = e @ e / n + 2 * sum(
        (1 - j / (lag + 1)) * (e[j:] @ e[:-j]) / n for j in range(1, lag + 1)
    )
    return float((sharpe(a) - sharpe(b)) / np.sqrt(v / n * 12))


def known_before(S: Dict[str, pd.Series]) -> dict:
    P = Past(S)
    sizes = {w: P.sizes(w) for w in ("all past", "3 years", "1 year", "fixed")}

    def m(shares, way="all past"):
        return P.mix(shares, way, sizes[way])

    out: dict = dict(first="2006-09", last="2025-09", months=229, equal={}, chosen={})
    for way in sizes:
        base = m({"M-010": 1.0}, way)
        rows = {"M-010": base}
        rows["paper"] = m({"M-010": 0.5, "paper": 0.5}, way)
        rows["ls"] = m({"M-010": 0.5, "ls": 0.5}, way)
        rows["both"] = m({"M-010": 1 / 3, "paper": 1 / 3, "ls": 1 / 3}, way)
        out["equal"][way] = {
            k: dict(sharpe=sharpe(x), dd=drawdown(ten(x))) for k, x in rows.items()
        }
        for k in ("paper", "ls", "both"):
            out["equal"][way][k]["t"] = gap_t(rows[k], base)
        spy = {w: m({"M-010": 1 - w, "SPY": w}, way) for w in SHARES}
        picks, got = {}, []
        for y in range(2010, 2026):
            w = max(SHARES, key=lambda q: sharpe(spy[q][:f"{y - 1}-12"]))
            picks[y] = w
            got.append(spy[w][f"{y}-01":f"{y}-12"])
        got = pd.concat(got)
        out["chosen"][way] = dict(
            sharpe=sharpe(got),
            alone=sharpe(base["2010-01":]),
            t=gap_t(got, base["2010-01":]),
            shares=picks,
        )
    base = m({"M-010": 1.0})
    q = {k: m({"M-010": 0.75, k: 0.25}) for k in ("paper", "ls", "SPY")}
    out["by_period"] = {
        p: dict(
            ls_less_paper=sharpe(q["ls"][a:b]) - sharpe(q["paper"][a:b]),
            spy_less_alone=sharpe(q["SPY"][a:b]) - sharpe(base[a:b]),
        )
        for p, (a, b) in PERIODS.items()
    }
    # what the long-only book is
    M = P.M.loc["2006-09":"2025-09"]
    worst = M["SPY"].nsmallest(round(len(M) / 10)).index
    one = {k: ten(m({k: 1.0})) for k in ("M-010", "paper", "ls", "SPY")}
    out["stock"] = dict(
        corr_spy=float(M["paper"].corr(M["SPY"])),
        corr_all_equal=float(M["paper"].corr(M["all equal"])),
        worst=len(worst),
        lost={k: int((x[worst] < 0).sum()) for k, x in one.items()},
        mean={k: float(x[worst].mean()) for k, x in one.items()},
        median={k: float(x[worst].median()) for k, x in one.items()},
        best3={k: float(x[worst].nlargest(3).sum()) for k, x in one.items()},
    )
    # the same months in the whole-share replay, at 10% by its own volatility over the 229 months
    rep = ten(months(S["replay"]).loc[M.index])
    out["stock"]["replay"] = dict(
        lost=int((rep[worst] < 0).sum()), mean=float(rep[worst].mean())
    )
    # M-010 on days, with the sizes known at each month start
    s = P.S["M-010"].loc["2006-09":"2025-09"]
    k = (
        (0.10 / sizes["all past"]["M-010"].shift(1))
        .reindex(s.index.to_period("M"))
        .to_numpy()
    )
    r = s * k
    r = r * 0.10 / (r.std() * 252**0.5)
    g = (1 + r).cumprod()
    fall = g / g.cummax() - 1
    # the same series looked at on month ends only; ``monthly`` is the mix sized to 10% by its monthly volatility
    ends = g.groupby(g.index.to_period("M")).last()
    out["daily_dd"] = dict(
        dd=float(fall.min()),
        trough=str(fall.idxmin().date()),
        month_end=float((ends / np.maximum(ends.cummax(), 1) - 1).min()),
        sharpe=float(r.mean() / r.std() * 252**0.5),
        monthly=drawdown(ten(base)),
        monthly_sharpe=sharpe(base),
    )
    # 070 beside the base book without gates, same months for both
    C = P.M.loc["2005-09":"2025-09"]
    own, held, rho = (
        sharpe(C["paper"]),
        sharpe(C["M-020"]),
        float(C["paper"].corr(C["M-020"])),
    )
    out["over_m020"] = dict(
        first="2005-09",
        last="2025-09",
        months=len(C),
        own=own,
        held=held,
        corr=rho,
        most=own / held,
        most_halved=own / 2 / held,
    )
    out["mixes"] = len(P.tried)
    return out


# --------------------------------------------------------------------------------- 3. what a newcomer needs, saved books
def needed(pool: float, rho, lift: float, share: float = 0.25):
    """Own Sharpe at which ``share`` of the risk raises the pool's Sharpe by ``lift`` (closed formula, equal volatility)."""
    size = np.sqrt((1 - share) ** 2 + share**2 + 2 * share * (1 - share) * rho)
    return ((pool + lift) * size - (1 - share) * pool) / share


def alpha_t(y: pd.Series, X: pd.DataFrame) -> float:
    """t value of what is left of ``y`` after the columns of ``X`` (Newey-West)."""
    A = np.column_stack([np.ones(len(y)), X.to_numpy()])
    b, *_ = np.linalg.lstsq(A, y.to_numpy(), rcond=None)
    u = A * (y.to_numpy() - A @ b)[:, None]
    n = len(y)
    S = u.T @ u
    lag = int(4 * (n / 100) ** (2 / 9))
    for j in range(1, lag + 1):
        G = u[j:].T @ u[:-j]
        S += (1 - j / (lag + 1)) * (G + G.T)
    inv = np.linalg.inv(A.T @ A)
    return float(b[0] / np.sqrt((inv @ S @ inv)[0, 0]))


def saved_books(S: Dict[str, pd.Series], pool: float) -> dict:
    pm, sm = (months(S[k]).loc["2005-09":"2025-09"] for k in ("M-010", "SPY study"))
    rows = []
    for card, sig, short, long_only, vix, what in SAVED:
        f = op.folder(SHARED, sig, short)
        verdict = json.loads(
            next(
                f / n
                for n in ("signal_eval.json", "condition_eval.json")
                if (f / n).exists()
            ).read_text()
        ).get("verdict")
        books = {"带开关": op.gated(f)} if long_only is None else {}
        if long_only:
            books = {"多空": op.screened(f, "signal"), "只做多": op.screened(f, long_only)}
        for form, s in books.items():
            s = s[s.index <= END]
            m = months(s)
            m = m[(m.abs() > 1e-12).cummax()]
            x = pd.DataFrame({"y": m, "p": pm, "s": sm}).dropna()
            if s.index[-1] < END and x.index[-1] == s.index[-1].to_period("M"):
                x = x.iloc[:-1]  # the month in which the file stops is cut short
            rows.append(
                dict(
                    card=card,
                    what=what,
                    form=form,
                    verdict=verdict,
                    vix=vix,
                    first=str(x.index[0]),
                    last=str(x.index[-1]),
                    months=len(x),
                    sharpe=sharpe(x["y"]),
                    corr=float(x["y"].corr(x["p"])),
                    corr_spy=float(x["y"].corr(x["s"])),
                    pool=sharpe(x["p"]),
                    t=alpha_t(x["y"], x[["p"]]),
                    t_spy=alpha_t(x["y"], x[["p", "s"]]),
                )
            )
    best = max(rows, key=lambda r: r["t_spy"])
    two_sided = math.erfc(best["t_spy"] / 2**0.5)
    grid = [round(-0.4 + 0.05 * i, 2) for i in range(27)]
    return dict(
        pool=pool,
        grid=grid,
        enter=[pool * r for r in grid],
        lift=[float(needed(pool, r, 0.05)) for r in grid],
        lift_at={str(r): float(needed(pool, r, 0.05)) for r in (0.0, 0.2, 0.5)},
        count=len(rows),
        cards=len({r["card"] for r in rows}),
        own_card=sum(r["card"] == "IDEA-037" for r in rows),
        vix_books=sum(r["vix"] for r in rows),
        above_own_line=sum(r["sharpe"] > r["corr"] * r["pool"] for r in rows),
        above_lift_line=sum(
            r["sharpe"] > needed(r["pool"], r["corr"], 0.05) for r in rows
        ),
        t2=sum(r["t"] >= 2 for r in rows),
        t2_with_spy=sum(r["t_spy"] >= 2 for r in rows),
        best=dict(
            card=best["card"],
            form=best["form"],
            t=best["t_spy"],
            p=two_sided,
            p_times=two_sided * len(rows),
        ),
        books=[
            {k: v for k, v in r.items() if k != "vix"} for r in rows if not r["vix"]
        ],
    )


# ------------------------------------------------------------------------------------- 4. measured Sharpe ratios as weights
def true_gap(rho: float = 0.2, years: float = 20, mean: float = 0.4) -> dict:
    """How far apart two true Sharpe ratios must be before weights from the measured ones beat equal volatility.

    Closed numerical integration over the error of the two measured ratios (normal, known correlation); no draws.
    """
    x, w = np.polynomial.hermite_e.hermegauss(161)
    p = np.outer(w, w).ravel() / w.sum() ** 2
    a, b = (q.ravel() for q in np.meshgrid(x, x, indexing="ij"))
    R = np.array([[1, rho], [rho, 1]])
    err = np.column_stack([a, b]) @ np.linalg.cholesky(R / years).T

    def measured(gap):
        true = np.array([mean - gap / 2, mean + gap / 2])
        q = np.clip(np.linalg.solve(R, (true + err).T).T, 0, None)
        q[q.sum(1) <= 0] = 1.0
        return float(p @ ((q @ true) / np.sqrt(np.einsum("ij,jk,ik->i", q, R, q))))

    even = 2 * mean / math.sqrt(2 + 2 * rho)
    lo, hi = 0.0, 2 * mean
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if measured(mid) < even else (lo, mid)
    return dict(
        rho=rho, years=years, mean=mean, gap=hi, se=math.sqrt(2 * (1 - rho) / years)
    )


def tidy(o):
    if isinstance(o, dict):
        return {str(k): tidy(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [tidy(v) for v in o]
    if isinstance(o, (float, np.floating)):
        return round(float(o), 8)
    return int(o) if isinstance(o, np.integer) else o


def build() -> dict:
    S = series()
    one, day = beside(S)
    R = dict(
        made="2026-12-23",
        beside=one,
        known_before=known_before(S),
        newcomer=saved_books(S, one["alone"]["M-010"]["sharpe"]),
        optimizers=op.run(SHARED, CACHE),
        true_gap=true_gap(),
        # counted by the first study of the same day; this file repeats part of them
        tried=dict(combinations=751, optimizers=1005, checker=375),
    )
    R = tidy(R)
    R["daily"] = dict(
        dates=[f"{d:%Y-%m-%d}" for d in day.index],
        books={
            c: [round(1e6 * float(v)) for v in day[c]] for c in day
        },  # millionths, above cash, at 10% volatility
    )
    return R


if __name__ == "__main__":
    results = build()
    (HERE / "results.json").write_text(
        json.dumps(results, ensure_ascii=False, separators=(",", ":")) + "\n"
    )
    print({k: v for k, v in results["beside"]["alone"].items()})
    print((HERE / "results.json").stat().st_size // 1024, "KB")
