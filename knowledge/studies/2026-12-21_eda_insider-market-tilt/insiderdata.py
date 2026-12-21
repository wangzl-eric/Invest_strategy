"""IDEA-112 EDA: the market-wide insider buying breadth, its score, the tilt and the returns (eda_plan.md §1).

2026-12-21: written by researcher session rf-team-g160-bond-state (G229) on the lead's go, by the plan committed in
23cca333. The Form 4 filters are IDEA-084's, imported from its checks.py unchanged (plan §1).

- Filings: Form 4 originals, non-derivative rows; purchase = code P, acquired, shares > 0, price > 0; sale = code S,
  disposed; an event counts when an officer or a director is among the reporting owners.
- Dating: a filing counts at month end t when its filing date is on or before the session before t (= filing date
  plus one session), as IDEA-084's ``score_dates``/``prev``.
- b_t: issuers with >= 1 officer/director purchase filing in (prev - 3 months, prev], over issuers with any Form 4
  (any filer) in (prev - 12 months, prev]. The sale breadth bS_t the same with sales.
- s_t = clip((b_t - mean of the 36 month-end b up to t) / their std, -2, 2); m_t = 1 + s_t / 4.
- Holding: the weight set at month end t is held from the close of session t+1 to the close of the session after
  the next month end (one session skipped).
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
_084 = HERE.parent / "2026-12-09_eda_idea084_insider_buying_by_industry" / "checks.py"
_spec = importlib.util.spec_from_file_location("idea084_checks", _084)
c084 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(c084)

SEC_DATASET = c084.SEC_DATASET
ETF_DATASET = c084.ETF_DATASET
FILINGS_START = pd.Timestamp("2006-01-01")
CUTOFF = pd.Timestamp("2025-09-30")
TRAIN_END = pd.Timestamp("2021-12-31")
SLEEVE = ["SPY", "IWM", "EFA", "EEM", "EWJ"]
BUY_MONTHS, ACTIVE_MONTHS, Z_MONTHS = 3, 12, 36
COST_SIDE = 0.0002  # 2 bp a side per unit of weight traded (screen rule set 3 floor)
EPISODES = {
    "E1": ("2011-07-22", "2011-10-03"),
    "E2": ("2015-08-17", "2016-02-11"),
    "E3": ("2018-09-20", "2018-12-24"),
    "E4": ("2020-02-19", "2020-03-23"),
}
COVID = ("2020-02-01", "2020-06-30")


def _present(fd, code, n, lo, hi) -> int:
    a = np.searchsorted(fd, c084._ns(lo), side="right")
    b = np.searchsorted(fd, c084._ns(hi), side="right")
    present = np.zeros(n, dtype=bool)
    present[code[a:b]] = True
    return int(present.sum())


def filings() -> pd.DataFrame:
    """One row per Form 4 original (IDEA-084's ``form4_filings``)."""
    from alpha_research.quant_data import research
    from alpha_research.quant_data.pipelines.ingest_sec_insider import load_insider

    research.check_verified([SEC_DATASET, ETF_DATASET])
    sub = load_insider("submission", columns=c084.SUB_COLS)
    own = load_insider("reportingowner", columns=c084.OWN_COLS)
    trans = load_insider("nonderiv_trans", columns=c084.TRANS_COLS)
    for col in ("trans_code", "trans_acquired_disp_cd"):
        trans[col] = trans[col].astype("category")
    rows = c084.form4_rows(sub, trans)
    f4 = c084.form4_filings(sub, own, rows)
    f4["filing_date"] = pd.to_datetime(f4["filing_date"])
    f4 = f4[f4["cik"].notna() & (f4["filing_date"] <= CUTOFF)]
    f4["cik"] = f4["cik"].astype("int64")
    f4["plan"] = (
        f4["aff10b5one"]
        .astype(str)
        .str.strip()
        .str.lower()
        .isin({"1", "true", "y", "yes", "x"})
    )
    return f4.reset_index(drop=True)


def breadth(f4: pd.DataFrame, sessions: pd.DatetimeIndex) -> pd.DataFrame:
    """Counts, b, bS and the score at each month-end session t."""
    dates = c084.score_dates(sessions, start=FILINGS_START, end=CUTOFF)
    f = f4.sort_values("filing_date", kind="stable")
    codes, uniq = pd.factorize(f["cik"])
    fd = f["filing_date"].to_numpy(dtype="datetime64[ns]")
    n = len(uniq)
    sel = {
        "active": np.ones(len(f), bool),
        "buy": (f["od"] & f["buy"]).to_numpy(),
        "sell": (f["od"] & f["sell"]).to_numpy(),
        "buy_plan": (f["od"] & f["buy"] & f["plan"]).to_numpy(),
    }
    out = {k: [] for k in sel}
    out["buy_filings"] = []
    for prev in dates["prev"]:
        for k, m in sel.items():
            months = ACTIVE_MONTHS if k == "active" else BUY_MONTHS
            out[k].append(
                _present(fd[m], codes[m], n, prev - pd.DateOffset(months=months), prev)
            )
        a = np.searchsorted(fd, c084._ns(prev - pd.DateOffset(months=1)), side="right")
        b = np.searchsorted(fd, c084._ns(prev), side="right")
        out["buy_filings"].append(int(sel["buy"][a:b].sum()))
    d = pd.DataFrame(out, index=dates.index)
    d["prev"] = dates["prev"]
    d["b"] = d["buy"] / d["active"]
    d["bS"] = d["sell"] / d["active"]
    d["s"] = zscore(d["b"]).clip(-2, 2)
    d["s_num"] = zscore(d["buy"].astype(float)).clip(-2, 2)
    d["m"] = 1 + d["s"] / 4
    return d


def zscore(x: pd.Series) -> pd.Series:
    r = x.rolling(Z_MONTHS, min_periods=Z_MONTHS)
    return (x - r.mean()) / r.std()


def market(clock=CUTOFF) -> SimpleNamespace:
    from knowledge.shared.eda.data import load_cash, load_etf_panel

    panel = load_etf_panel(
        SLEEVE, start="2004-01-01", clock=str(pd.Timestamp(clock).date())
    )
    ret = panel["ret"]
    days = ret.index
    cash = load_cash(days, clock=str(pd.Timestamp(clock).date()))
    ex = ret.sub(cash, axis=0)
    return SimpleNamespace(ret=ret, cash=cash, ex=ex, close=panel["close"], days=days)


def sleeve_excess(mk: SimpleNamespace) -> pd.Series:
    """M-010's equity sleeve shape: the five ETFs in proportion to 1/(63-session vol), weights from t-1."""
    vol = mk.ret.rolling(63, min_periods=63).std()
    w = (1 / vol).div((1 / vol).sum(axis=1), axis=0).shift(1)
    return (w * mk.ex).sum(axis=1, min_count=5)


def period_table(
    d: pd.DataFrame, mk: SimpleNamespace, sleeve: pd.Series
) -> pd.DataFrame:
    """Per month end t: the holding period (t+1, next month end + 1], SPY's and the sleeve's excess return over it."""
    days = mk.days
    pos = days.get_indexer(d.index)
    rows = []
    for i, t in enumerate(d.index):
        p = pos[i]
        if i + 1 >= len(d.index) or p + 1 >= len(days):
            break
        q = days.get_indexer([d.index[i + 1]])[0]
        if q + 1 >= len(days):
            break
        start, end = days[p + 1], days[q + 1]
        win = (days > start) & (days <= end)
        rows.append(
            {
                "t": t,
                "start": start,
                "end": end,
                "spy": float(np.expm1(np.log1p(mk.ex["SPY"][win]).sum())),
                "iwm": float(np.expm1(np.log1p(mk.ex["IWM"][win]).sum())),
                "sleeve": float(np.expm1(np.log1p(sleeve[win].fillna(0)).sum())),
            }
        )
    return pd.DataFrame(rows).set_index("t")


def books(d: pd.DataFrame, per: pd.DataFrame) -> pd.DataFrame:
    """Monthly rows: constant hold, tilt book, the tilt's own return, gross and net of 1x / 2x costs."""
    x = per.join(d[["s", "m"]], how="inner").dropna(subset=["m"])
    dm = x["m"].diff().abs()
    dm.iloc[0] = abs(x["m"].iloc[0] - 1.0)
    x["tilt_gross"] = (x["m"] - 1) * x["spy"]
    x["cost1"] = dm * COST_SIDE
    x["tilt_net1"] = x["tilt_gross"] - x["cost1"]
    x["tilt_net2"] = x["tilt_gross"] - 2 * x["cost1"]
    x["book"] = x["m"] * x["spy"] - x["cost1"]
    x["sleeve_tilt"] = (x["m"] - 1) * x["sleeve"]
    return x


def train(x: pd.DataFrame, col: str = "end") -> pd.DataFrame:
    return x[x[col] <= TRAIN_END] if col in x else x[x.index <= TRAIN_END]
