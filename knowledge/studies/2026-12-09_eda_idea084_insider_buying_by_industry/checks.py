# 2026-12-12: written by Claude (researcher event-flows, G90 preparation) on the plan committed in 953597f before any
# data. Written while the owner's sign-off of the SEC data was pending: no SEC table and no return series of this
# card was read to write it, and it was tested on small synthetic fixtures only (tests/unit/test_eda_idea084_checks.py).
# 2026-12-12 evening (REPORT_STYLE rules of 01:07 and 19:33 SGT): the baseline books gained a 60/40, the Sharpe against
# T-bills, three crash legs and the two common scales. Display only: no check, score or definition changed.
"""IDEA-084 EDA: the card's own analyses (design §3a), one @eda_check per row of eda_plan.md §2.

    PYTHONPATH=. python -m knowledge.shared.eda run knowledge/studies/2026-12-09_eda_idea084_insider_buying_by_industry
    PYTHONPATH=. python knowledge/studies/2026-12-09_eda_idea084_insider_buying_by_industry/checks.py panels

``build_context`` reads nothing until the SEC data set is signed off in the data ledger: it calls
``research.check_verified`` first, which refuses a dataset without a PASS or WARN sign-off. The descriptive rows read
to the exploratory cutoff 2025-09-30 (DX42). The three P7 rows run through ``predictive.run_look`` on the training
period only (to 2021-12-31, DX52), and only if ``effective_breadth_and_power`` reads at least 0.20 (plan §4). A look
is run once; a later run reads the recorded result back from ``p7_looks.json``.

Where the plan's words leave a choice, the reading below was fixed before the EDA run. None of them changes a
definition, a threshold or a look.

1. The filing rules of "Filings counted" apply to the denominator as well. An active issuer is one with a Form 4
   original by an officer or director in the 12 months, so the buying issuers are a subset of the active ones.
2. Both windows end at L, the session before t: purchase events filed in (L - 3 months, L], active issuers in
   (L - 12 months, L]. The score starts at the first month-end whose 12-month window lies inside the data. The
   data begin with filings of 2006-01-01, so the first month-end is January 2007.
3. Issuers join on the integer CIK, because the SEC writes a CIK both with and without leading zeros. An issuer is in
   no group when it has no SIC, when no sector row holds its code, or when its code is excluded.
4. The score ranks only the ETFs that trade at t (a close at t) and have a value of b.
5. Momentum, reversal and trailing returns are total returns, like the P7 returns. Restricted to these 23 ETFs,
   IDEA-072's within-class momentum rank orders them exactly as 12-1 momentum does (all 23 sit in its one class
   equity_us_sector_theme), so P8 reads the 12-1 rank for both.
6. "Pooled Spearman" means two things. In ``buying_follows_falls`` it is the rank correlation of b and the trailing
   return after each ETF's own mean is removed, pooled over ETF-months. In ``not_reversal_not_momentum`` it is the
   correlation of the within-month centred ranks of the score and of each baseline, pooled over ETF-months.
7. A row whose expected cell is "described", or that has no refutation cell, reports ``undecided`` unless its
   expected cell is met. "Near zero" in ``selling_is_routine`` means above -0.10, the line ``buying_follows_falls``
   uses for "negative". P7-1 holds at the written prior (IC >= 0.03). "IC about 0" in P7-2 means under half the
   prior (0.015) in size.
8. ``planned_trades_share`` divides by the purchase events whose filing reports the 10b5-1 box (1 or 0); the box
   exists only from April 2023. The share over every purchase event of 2023-01 to 2025-09 is shown beside it. The
   G89 verification report already showed a related number (code-P rows flagged since 2023, every owner).
9. ``small_firm_concentration`` summarises the group-months with at least 10 buying issuers, so that the top 10% is
   at least one issuer in ten. It also shows the figure without the rows priced above 100,000 a share, the
   verifier's line for an absurd price.
"""

from __future__ import annotations

import json
import math
import sys
import textwrap
from pathlib import Path
from types import SimpleNamespace
from typing import Dict, Optional, Sequence

import numpy as np
import pandas as pd
import yaml

from knowledge.shared.eda import panels as P
from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.predictive import LOOKS_FILE, Look, declared_looks, run_look
from knowledge.shared.eda.stats import row_spearman

HERE = Path(__file__).resolve().parent
PLAN = HERE / "eda_plan.md"
SIC_MAP = HERE / "sic_map.yaml"
CARD = "IDEA-084"
FAMILY = "value"
TIER = "novel"

SECTORS = ("XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB", "IYR", "VOX")
INDUSTRIES = (
    "SMH",
    "IGV",
    "KBE",
    "KIE",
    "XBI",
    "IHI",
    "XHB",
    "XRT",
    "ITA",
    "IYT",
    "XOP",
    "OIH",
)
UNIVERSE = SECTORS + INDUSTRIES
MARKET = "SPY"
ALL = "ALL"  # every mapped issuer: the aggregate breadth of P7-3
GROUPS = UNIVERSE + (ALL,)

SEC_DATASET = "official/positions/sec_insider/native"
ETF_DATASET = "yfinance/bars/etf_us/1d"
FILINGS_START = pd.Timestamp("2006-01-01")
CUTOFF = pd.Timestamp("2025-09-30")  # exploratory cutoff (DX42)
TRAIN_END = pd.Timestamp(
    "2021-12-31"
)  # P7 looks read to here (DX52); run_look cuts there itself
BUY_MONTHS = 3
ACTIVE_MONTHS = 12
MIN_ACTIVE = 10
HORIZON = 21
MARKET_HORIZON = 63
TRAILING = 63
PRIOR_IC = 0.03
N_TRIALS = 6
GATE_RULES = 3
POWER_LINE = 0.20
TRACK_A_BREADTH = 18.0
ABSURD_PRICE = 100_000.0
TOP_SHARE = 0.10
MIN_BUYERS = 10
FLAG_START = pd.Timestamp("2023-01-01")
REGIMES = ("equity_bear", "vol_spike", "high_vol", "post_2021")
BOND = "IEF"  # the bond leg of the 60/40 benchmark
CASH_SERIES = "DTB3"  # 3-month T-bill yield: what "cash" earns in the Sharpe and the common scales
SIXTY_FORTY = "60/40"
SCALE_VOL = 0.10  # REPORT_STYLE: every book is compared at 10% volatility ...
SCALE_DRAWDOWN = 0.10  # ... and at a 10% max drawdown
CRASH_LEGS = ("GFC", "COVID crash", "2022 rate hikes")  # of review/crisis_windows.py
BOOK_LABELS = {
    "equal_weight": "equal weight, 23 funds",
    "inverse_vol": "inverse volatility, 23 funds",
    "momentum_12_1_top7": "12-1 momentum, top 7 funds",
    MARKET: "SPY buy and hold",
    SIXTY_FORTY: "60/40 (SPY 60 / IEF 40)",
}
BOOK_ASSUMPTIONS = (
    "Gross of costs for all five lines: no commission, no slippage. Dividends reinvested. Bought at the month-end "
    "close, on weights that use prices up to that close, and held to the next month-end (SPY: bought once)."
)

SUB_COLS = [
    "accession_number",
    "filing_date",
    "document_type",
    "issuercik",
    "aff10b5one",
]
OWN_COLS = ["accession_number", "rptowner_relationship"]
TRANS_COLS = [
    "accession_number",
    "trans_date",
    "trans_code",
    "trans_shares",
    "trans_pricepershare",
    "trans_acquired_disp_cd",
]


# ----------------------------------------------------------------------------- issuer to group (sic_map.yaml)
def load_sic_map(path: Path = SIC_MAP) -> dict:
    raw = yaml.safe_load(Path(path).read_text())
    return {"sectors": raw["sectors"], "industries": raw["industries"]}


def map_code(sic, rows) -> Optional[str]:
    """The ETF of the first row whose inclusive range holds the code (first match wins); None when no row does."""
    if sic is None or pd.isna(sic):
        return None
    code = int(sic)
    for row in rows:
        for lo, hi in row["ranges"]:
            if lo <= code <= hi:
                return row["etf"]
    return None


def issuer_groups(issuer_sic: pd.DataFrame, sic_map: dict) -> pd.DataFrame:
    """One row per issuer (integer CIK): its SIC, sector ETF, industry ETF, and why it is in no group (``reason``)."""
    df = issuer_sic.copy()
    df["cik"] = pd.to_numeric(df["cik"], errors="coerce")
    df = df.dropna(subset=["cik"])
    df["cik"] = df["cik"].astype("int64")
    df = df.drop_duplicates("cik", keep="last").set_index("cik")
    sic = pd.to_numeric(df["sic"], errors="coerce")
    codes = sic.dropna().unique()
    sec = {c: map_code(c, sic_map["sectors"]) for c in codes}
    ind = {c: map_code(c, sic_map["industries"]) for c in codes}
    sector = sic.map(sec)
    industry = sic.map(ind)
    ok = sector.isin(SECTORS)
    reason = np.select(
        [sic.isna().to_numpy(), sector.eq("exclude").to_numpy(), (~ok).to_numpy()],
        ["no_sic", "excluded", "unmapped"],
        default="",
    )
    return pd.DataFrame(
        {
            "sic": sic,
            "sector": sector.where(ok),
            "industry": industry.where(ok & industry.isin(INDUSTRIES)),
            "reason": reason,
        },
        index=df.index,
    )


# ----------------------------------------------------------------------------- Form 4 filings and events
def officer_director(own: pd.DataFrame) -> pd.Series:
    """Accession -> True when at least one reporting owner's relationship names an officer or a director."""
    rel = own["rptowner_relationship"].fillna("").astype(str).str.lower()
    od = rel.str.contains("officer", regex=False) | rel.str.contains(
        "director", regex=False
    )
    return od.groupby(own["accession_number"].to_numpy()).any()


def qualifying(trans: pd.DataFrame, code: str, acq_disp: str) -> pd.Series:
    """Rows of an event: the code, the acquired/disposed flag, shares above 0 and price above 0 (plan)."""
    return (
        trans["trans_code"].astype(str).eq(code)
        & trans["trans_acquired_disp_cd"].astype(str).eq(acq_disp)
        & trans["trans_shares"].gt(0)
        & trans["trans_pricepershare"].gt(0)
    )


def form4_rows(sub: pd.DataFrame, trans: pd.DataFrame) -> pd.DataFrame:
    """The non-derivative rows of Form 4 originals, with the filing date beside each."""
    f4 = sub.loc[
        sub["document_type"].astype(str).eq("4"), ["accession_number", "filing_date"]
    ]
    return trans.merge(f4, on="accession_number", how="inner")


def form4_filings(
    sub: pd.DataFrame, own: pd.DataFrame, rows: pd.DataFrame
) -> pd.DataFrame:
    """One row per Form 4 original: filing date, integer CIK, officer or director (``od``), whether it holds a
    purchase (``buy``) or a sale (``sell``) row, the purchase value, and the 10b5-1 box. An event is ``od`` and
    ``buy`` (or ``sell``)."""
    cols = ["accession_number", "filing_date", "issuercik"]
    f4 = sub.loc[sub["document_type"].astype(str).eq("4"), cols].copy()
    f4["aff10b5one"] = (
        sub.loc[f4.index, "aff10b5one"].fillna("").astype(str)
        if "aff10b5one" in sub
        else ""
    )
    f4["cik"] = pd.to_numeric(f4["issuercik"], errors="coerce")
    f4["od"] = f4["accession_number"].map(officer_director(own)).eq(True)
    buy, sell = qualifying(rows, "P", "A"), qualifying(rows, "S", "D")
    value = rows["trans_shares"] * rows["trans_pricepershare"]
    per = pd.DataFrame(
        {
            "accession_number": rows["accession_number"].to_numpy(),
            "buy": buy.to_numpy(),
            "sell": sell.to_numpy(),
            "buy_value": value.where(buy).to_numpy(),
            "buy_value_ex": value.where(
                buy & rows["trans_pricepershare"].le(ABSURD_PRICE)
            ).to_numpy(),
        }
    ).groupby("accession_number")
    flags = per[["buy", "sell"]].any()
    values = per[["buy_value", "buy_value_ex"]].sum(min_count=1)
    f4 = f4.merge(flags, left_on="accession_number", right_index=True, how="left")
    f4 = f4.merge(values, left_on="accession_number", right_index=True, how="left")
    f4["buy"] = f4["buy"].eq(True)
    f4["sell"] = f4["sell"].eq(True)
    return f4.drop(columns="issuercik").reset_index(drop=True)


# ----------------------------------------------------------------------------- month-end sessions and breadth
def month_end_sessions(sessions: pd.DatetimeIndex) -> pd.DatetimeIndex:
    s = pd.Series(sessions, index=sessions)
    return pd.DatetimeIndex(s.groupby(sessions.to_period("M")).max().to_numpy())


def score_dates(sessions: Sequence, start=FILINGS_START, end=CUTOFF) -> pd.DataFrame:
    """Month-end sessions t (index) with L, the session before t (``prev``), from the first t whose 12-month window
    lies inside the data."""
    sessions = pd.DatetimeIndex(sessions).sort_values()
    sessions = sessions[sessions <= pd.Timestamp(end)]
    me = month_end_sessions(sessions)
    pos = sessions.get_indexer(me)
    keep = pos > 0
    me, prev = me[keep], sessions[pos[keep] - 1]
    floor = pd.Timestamp(start) - pd.Timedelta(days=1)
    ok = np.array(
        [(p - pd.DateOffset(months=ACTIVE_MONTHS)) >= floor for p in prev], dtype=bool
    )
    return pd.DataFrame({"prev": prev[ok]}, index=pd.DatetimeIndex(me[ok], name="date"))


def membership(groups: pd.DataFrame, cols: Sequence[str] = GROUPS):
    """Issuer x group 0/1 matrix: a mapped issuer sits in its sector, its industry (if any) and ALL."""
    mapped = groups[groups["sector"].notna()]
    idx = pd.Index(mapped.index.astype("int64"))
    pos = {c: i for i, c in enumerate(cols)}
    M = np.zeros((len(idx), len(cols)), dtype=np.int64)
    for col in ("sector", "industry"):
        for i, g in enumerate(mapped[col].to_numpy()):
            if isinstance(g, str) and g in pos:
                M[i, pos[g]] = 1
    if ALL in pos:
        M[:, pos[ALL]] = 1
    return idx, M


def _ns(x) -> np.datetime64:
    return pd.Timestamp(x).to_datetime64().astype("datetime64[ns]")


def _present(
    fd: np.ndarray, code: np.ndarray, n: int, M: np.ndarray, lo, hi
) -> np.ndarray:
    """Issuers with a filing dated in (lo, hi], counted per group."""
    a = np.searchsorted(fd, _ns(lo), side="right")
    b = np.searchsorted(fd, _ns(hi), side="right")
    present = np.zeros(n, dtype=np.int64)
    present[code[a:b]] = 1
    return present @ M


def breadth(
    filings: pd.DataFrame,
    groups: pd.DataFrame,
    dates: pd.DataFrame,
    cols: Sequence[str] = GROUPS,
) -> SimpleNamespace:
    """Buying breadth b, selling breadth q and their counts at each month-end session (plan, fixed definitions)."""
    idx, M = membership(groups, cols)
    f = filings[filings["od"] & filings["cik"].notna()]
    code = idx.get_indexer(f["cik"].astype("int64"))
    f, code = f[code >= 0], code[code >= 0]
    order = np.argsort(f["filing_date"].to_numpy(dtype="datetime64[ns]"), kind="stable")
    fd = f["filing_date"].to_numpy(dtype="datetime64[ns]")[order]
    cd = code[order]
    ev = {k: f[k].to_numpy()[order] for k in ("buy", "sell")}
    n = len(idx)
    shape = (len(dates), len(cols))
    active, nb, ns = (
        np.zeros(shape, np.int64),
        np.zeros(shape, np.int64),
        np.zeros(shape, np.int64),
    )
    for i, prev in enumerate(dates["prev"]):
        lo_a = prev - pd.DateOffset(months=ACTIVE_MONTHS)
        lo_b = prev - pd.DateOffset(months=BUY_MONTHS)
        active[i] = _present(fd, cd, n, M, lo_a, prev)
        nb[i] = _present(fd[ev["buy"]], cd[ev["buy"]], n, M, lo_b, prev)
        ns[i] = _present(fd[ev["sell"]], cd[ev["sell"]], n, M, lo_b, prev)

    def frame(a: np.ndarray) -> pd.DataFrame:
        return pd.DataFrame(a, index=dates.index, columns=list(cols))

    n_active, n_buy, n_sell = frame(active), frame(nb), frame(ns)
    ok = n_active >= MIN_ACTIVE
    den = n_active.where(ok).astype(float)
    return SimpleNamespace(
        b=n_buy / den, q=n_sell / den, n_buy=n_buy, n_sell=n_sell, n_active=n_active
    )


def centred_rank(
    frame: pd.DataFrame, live: Optional[pd.DataFrame] = None
) -> pd.DataFrame:
    """(rank - (n+1)/2) / (n-1) across the names with a value (and trading, if ``live`` is given), per date."""
    x = frame if live is None else frame.where(live.reindex_like(frame).eq(True))
    r = x.rank(axis=1)
    n = x.notna().sum(axis=1)
    return r.sub((n + 1) / 2, axis=0).div((n - 1).where(n > 1), axis=0)


def own_level(b: pd.DataFrame) -> pd.Series:
    """Each group's usual gap to the month's average group, over the whole sample: the part of b that never moves.
    It looks ahead, so it describes the past and can never be a score."""
    return b.sub(b.mean(axis=1), axis=0).mean()


def dispersion_ratio(
    n_buy: pd.DataFrame,
    n_active: pd.DataFrame,
    cols: Sequence[str] = SECTORS,
    less_own_level: bool = False,
) -> pd.Series:
    """Per month: the sd of b over the groups against the sd a binomial draw at the pooled rate gives with each
    group's denominator, sqrt(mean_g p(1-p)/n_g). One is what independent firms give. ``less_own_level`` first
    takes out each group's usual gap (``own_level``)."""
    nb, na = n_buy[list(cols)].astype(float), n_active[list(cols)].astype(float)
    ok = na >= MIN_ACTIVE
    nb, na = nb.where(ok), na.where(ok)
    b = nb / na
    p = nb.sum(axis=1) / na.sum(axis=1)
    expected = np.sqrt((1.0 / na).mul(p * (1 - p), axis=0).mean(axis=1))
    if less_own_level:
        b = b - own_level(b)
    observed = b.std(axis=1, ddof=1)
    return (observed / expected).where((ok.sum(axis=1) >= 3) & (expected > 0))


def pooled_within_spearman(
    x: pd.DataFrame, y: pd.DataFrame, min_obs: int = 12
) -> Dict[str, float]:
    """Rank correlation of x and y after each column's own mean is removed, pooled over (date, column)."""
    x, y = x.align(y, join="inner")
    m = x.notna() & y.notna()
    xd, yd = x.where(m), y.where(m)
    xd, yd = xd - xd.mean(), yd - yd.mean()
    mask = m.to_numpy()
    a, b = pd.Series(xd.to_numpy()[mask]), pd.Series(yd.to_numpy()[mask])
    per = [
        x.loc[m[c], c].corr(y.loc[m[c], c], method="spearman")
        for c in x.columns
        if m[c].sum() >= min_obs
    ]
    per = [v for v in per if np.isfinite(v)]
    return {
        "rho": float(a.rank().corr(b.rank())) if len(a) > 2 else float("nan"),
        "n": int(len(a)),
        "median_per_etf": float(np.median(per)) if per else float("nan"),
        "etfs": int(len(per)),
    }


def pooled_rank_corr(score: pd.DataFrame, other: pd.DataFrame) -> float:
    """Correlation of the within-date centred ranks of two frames, pooled over (date, name), on common names."""
    score, other = score.align(other, join="inner")
    m = score.notna() & other.notna()
    ra, rb = centred_rank(score.where(m)), centred_rank(other.where(m))
    ok = (m & ra.notna() & rb.notna()).to_numpy()
    a, b = ra.to_numpy()[ok], rb.to_numpy()[ok]
    return float(np.corrcoef(a, b)[0, 1]) if len(a) > 2 else float("nan")


def total_return_index(ret: pd.DataFrame) -> pd.DataFrame:
    tr = (1 + ret.fillna(0.0)).cumprod()
    return tr.where(ret.notna().cumsum() > 0)


def monthly_returns(ret: pd.DataFrame) -> pd.DataFrame:
    """Compounded total return per calendar month; NaN for a month an ETF did not trade in full."""
    per = ret.index.to_period("M")
    total = np.log1p(ret).groupby(per).sum(min_count=1)
    sessions = pd.Series(1, index=ret.index).groupby(per).sum()
    full = ret.notna().groupby(per).sum().eq(sessions, axis=0)
    return np.expm1(total).where(full)


def effective_bets(monthly: pd.DataFrame) -> Dict[str, object]:
    """N_eff = (sum of eigenvalues)^2 / sum of squared eigenvalues of the correlation matrix, on the months where
    every column has a return. N names moving independently give N; names moving as one give 1.
    """
    x = monthly.dropna(how="any")
    if len(x) < 24 or x.shape[1] < 2:
        return {
            "n_eff": float("nan"),
            "months": int(len(x)),
            "first": None,
            "last": None,
            "top_share": None,
        }
    lam = np.clip(np.linalg.eigvalsh(np.corrcoef(x.to_numpy().T)), 0.0, None)
    return {
        "n_eff": float(lam.sum() ** 2 / (lam**2).sum()),
        "months": int(len(x)),
        "first": str(x.index[0]),
        "last": str(x.index[-1]),
        "top_share": float(lam.max() / lam.sum()),
    }


def value_concentration(
    filings: pd.DataFrame,
    groups: pd.DataFrame,
    dates: pd.DataFrame,
    col: str = "buy_value",
    top: float = TOP_SHARE,
) -> pd.DataFrame:
    """Per month-end and group: buying issuers in the 3-month window, the share of purchase value from the top
    ``top`` of them by value, and the median issuer's purchase value."""
    mapped = groups.index[groups["sector"].notna()]
    ev = filings[filings["od"] & filings["buy"] & filings["cik"].notna()].copy()
    ev["cik"] = ev["cik"].astype("int64")
    ev = ev[ev["cik"].isin(mapped)].sort_values("filing_date", kind="stable")
    fd = ev["filing_date"].to_numpy(dtype="datetime64[ns]")
    rows = []
    for t, prev in zip(dates.index, dates["prev"]):
        a = np.searchsorted(
            fd, _ns(prev - pd.DateOffset(months=BUY_MONTHS)), side="right"
        )
        b = np.searchsorted(fd, _ns(prev), side="right")
        w = ev.iloc[a:b]
        if not len(w):
            continue
        v = w.groupby("cik")[col].sum(min_count=1).dropna()
        v = v[v > 0]
        for gcol in ("sector", "industry"):
            key = groups[gcol].reindex(v.index)
            for g, vals in v.groupby(key):
                s = np.sort(vals.to_numpy())[::-1]
                k = max(1, math.ceil(top * len(s)))
                rows.append(
                    {
                        "date": t,
                        "group": g,
                        "buyers": int(len(s)),
                        "top_share": float(s[:k].sum() / s.sum()),
                        "median_value": float(np.median(s)),
                    }
                )
    return pd.DataFrame(
        rows, columns=["date", "group", "buyers", "top_share", "median_value"]
    )


# ----------------------------------------------------------------------------- audit tables (P1)
def audit_tables(
    sub: pd.DataFrame, rows: pd.DataFrame, filings: pd.DataFrame
) -> Dict[str, object]:
    q_sub = sub["filing_date"].dt.to_period("Q")
    ev = filings[filings["od"]]
    q_f = filings["filing_date"].dt.to_period("Q")
    q_ev = ev["filing_date"].dt.to_period("Q")
    per_quarter = (
        pd.DataFrame(
            {
                "filings": sub.groupby(q_sub).size(),
                "form4_originals": filings.groupby(q_f).size(),
                "officer_director_form4": ev.groupby(q_ev).size(),
                "purchase_events": ev[ev["buy"]].groupby(q_ev[ev["buy"]]).size(),
                "sale_events": ev[ev["sell"]].groupby(q_ev[ev["sell"]]).size(),
                "issuers": pd.to_numeric(sub["issuercik"], errors="coerce")
                .groupby(q_sub)
                .nunique(),
                "form4_rows": rows.groupby(
                    rows["filing_date"].dt.to_period("Q")
                ).size(),
            }
        )
        .fillna(0)
        .astype(int)
    )
    ps = rows[rows["trans_code"].astype(str).isin(["P", "S"])]
    dated = ps.dropna(subset=["trans_date", "filing_date"])
    lag = pd.Series(
        np.busday_count(
            dated["trans_date"].to_numpy(dtype="datetime64[D]"),
            dated["filing_date"].to_numpy(dtype="datetime64[D]"),
        ),
        index=dated.index,
    )
    year = dated["filing_date"].dt.year
    lag_by_year = pd.DataFrame(
        {
            "rows": lag.groupby(year).size(),
            "median_bdays": lag.groupby(year).median(),
            "p90_bdays": lag.groupby(year).quantile(0.9),
            "share_over_2_bdays": lag.gt(2).groupby(year).mean(),
            "dated_after_filing": lag.lt(0).groupby(year).sum(),
        }
    )
    price, shares = ps["trans_pricepershare"], ps["trans_shares"]
    sentinels = {
        "ps_rows": int(len(ps)),
        "price_missing_or_not_above_0": int((price.isna() | price.le(0)).sum()),
        "shares_missing_or_not_above_0": int((shares.isna() | shares.le(0)).sum()),
        "price_above_100k": int(price.gt(ABSURD_PRICE).sum()),
    }
    return {
        "document_types": sub["document_type"].astype(str).value_counts().to_dict(),
        "per_quarter": per_quarter,
        "lag_by_year": lag_by_year,
        "sentinels": sentinels,
    }


def rows_by_year(rows: pd.DataFrame) -> pd.DataFrame:
    year = rows["filing_date"].dt.year
    code = rows["trans_code"].astype(str)
    return pd.DataFrame(
        {"rows": rows.groupby(year).size(), "p_rows": code.eq("P").groupby(year).sum()}
    )


# ----------------------------------------------------------------------------- context
def assemble(
    sub: pd.DataFrame,
    own: pd.DataFrame,
    trans: pd.DataFrame,
    codes: pd.DataFrame,
    close: pd.DataFrame,
    ret: pd.DataFrame,
    regimes: pd.DataFrame,
    *,
    bond: pd.Series,
    bills: pd.Series,
    end=CUTOFF,
    used: Sequence[str] = (),
    sic_map: Optional[dict] = None,
) -> SimpleNamespace:
    """The context from in-memory tables (the lake's in ``build_context``, synthetic ones in the tests)."""
    end = pd.Timestamp(end)
    sub = sub[sub["filing_date"].ge(FILINGS_START) & sub["filing_date"].le(end)]
    rows = form4_rows(sub, trans)
    filings = form4_filings(sub, own, rows)
    audit = audit_tables(sub, rows, filings)
    by_year = rows_by_year(rows)
    del rows
    groups = issuer_groups(codes, sic_map or load_sic_map())
    sessions = (
        close[MARKET].dropna().index
        if MARKET in close
        else close.dropna(how="all").index
    )
    sessions = sessions[sessions <= end]
    dates = score_dates(sessions, end=end)
    br = breadth(filings, groups, dates)
    me = dates.index
    live = close.reindex(me).reindex(columns=list(UNIVERSE)).notna()
    b, q = br.b[list(UNIVERSE)], br.q[list(UNIVERSE)]
    tr = total_return_index(ret.loc[ret.index <= end])
    state = regimes.reindex(sessions).ffill().reindex(me).fillna(0).astype(int)
    return SimpleNamespace(
        used=list(used),
        end=end,
        audit=audit,
        rows_by_year=by_year,
        filings=filings,
        groups=groups,
        sessions=sessions,
        dates=dates,
        breadth=br,
        b=b,
        q=q,
        score=centred_rank(b, live),
        score_q=centred_rank(q, live),
        live=live,
        ret=ret.loc[ret.index <= end],
        bond=bond.loc[bond.index <= end],
        bills=bills.loc[bills.index <= end],
        r63=(tr / tr.shift(TRAILING) - 1).reindex(me),
        rev=-(tr / tr.shift(21) - 1).reindex(me),
        mom=(tr.shift(21) / tr.shift(252) - 1).reindex(me),
        state=state,
        detail={},
        power=None,
    )


def build_context(clock=None):
    """Everything the checks read, from the lake, cut at the exploratory cutoff. Refuses before the data sign-off."""
    from alpha_research.quant_data import research
    from alpha_research.quant_data.pipelines.ingest_sec_insider import load_insider
    from knowledge.shared.eda.data import load_etf_panel, load_fred, load_regimes

    end = CUTOFF if clock is None else min(CUTOFF, pd.Timestamp(clock).normalize())
    used, _ = research.check_verified(
        [SEC_DATASET, ETF_DATASET]
    )  # raises until the owner signs the data off
    sub = load_insider("submission", columns=SUB_COLS)
    own = load_insider("reportingowner", columns=OWN_COLS)
    trans = load_insider("nonderiv_trans", columns=TRANS_COLS)
    for c in ("trans_code", "trans_acquired_disp_cd"):
        trans[c] = trans[c].astype("category")
    codes = load_insider("issuer_sic")
    panel = load_etf_panel(
        list(UNIVERSE) + [MARKET], start="2005-01-01", clock=str(end.date())
    )
    regimes = load_regimes(list(REGIMES), start="2005-01-01", clock=str(end.date()))
    # for the baseline books only; loaded apart so that no check's input changes
    span = dict(start="2005-01-01", clock=str(end.date()))
    bond = load_etf_panel([BOND], **span)["ret"][BOND]
    bills = load_fred([CASH_SERIES], **span)[CASH_SERIES]
    return assemble(
        sub,
        own,
        trans,
        codes,
        panel["close"],
        panel["ret"],
        regimes,
        bond=bond,
        bills=bills,
        end=end,
        used=[str(u) for u in used],
    )


# ----------------------------------------------------------------------------- who
@eda_check(
    link="who",
    implication="If the buying is insiders' informed bet, officers and directors file most open-market purchases",
    refuted_if="under 40% of purchase accessions (code P, Form 4) have an officer or director among the owners",
)
def buyers_are_officers_directors(ctx):
    p = ctx.filings[ctx.filings["buy"]]
    if not len(p):
        return Outcome("undecided", {"purchase_accessions": 0}, "no purchase filings")
    by_year = p.groupby(p["filing_date"].dt.year)["od"].mean()
    share = float(p["od"].mean()) if len(p) else float("nan")
    ctx.detail["buyers_are_officers_directors"] = by_year.round(4).to_dict()
    nums = {
        "share": round(share, 4),
        "min_year_share": round(float(by_year.min()), 4),
        "min_year": int(by_year.idxmin()),
        "purchase_accessions": int(len(p)),
    }
    if share >= 0.60:
        return Outcome(
            "holds",
            nums,
            f"{share:.1%} of purchase filings name an officer or director",
        )
    if share < 0.40:
        return Outcome("refuted", nums, f"only {share:.1%} name an officer or director")
    return Outcome("undecided", nums, f"{share:.1%}: between 40% and 60%")


@eda_check(
    link="who",
    implication="Open-market purchases are rare next to grants, exercises and sales",
    refuted_if="P over 25% of Form 4 non-derivative rows",
)
def purchases_are_deliberate(ctx):
    rows = ctx.rows_by_year
    p_share = float(rows["p_rows"].sum() / rows["rows"].sum())
    ev = ctx.filings[ctx.filings["od"]]
    n_buy, n_sell = int(ev["buy"].sum()), int(ev["sell"].sum())
    year = ev["filing_date"].dt.year
    ratio_year = ev["buy"].groupby(year).sum() / ev["sell"].groupby(year).sum().replace(
        0, np.nan
    )
    ctx.detail["purchases_are_deliberate"] = {
        "p_share_by_year": (rows["p_rows"] / rows["rows"]).round(4).to_dict(),
        "purchase_to_sale_events_by_year": ratio_year.round(3).to_dict(),
    }
    nums = {
        "p_share_of_rows": round(p_share, 4),
        "purchase_events": n_buy,
        "sale_events": n_sell,
        "purchase_to_sale": round(n_buy / n_sell, 3) if n_sell else None,
        "years_purchases_outnumber_sales": int(ratio_year.gt(1).sum()),
    }
    if p_share > 0.25:
        return Outcome("refuted", nums, f"P is {p_share:.1%} of rows")
    if p_share < 0.10 and n_sell > n_buy:
        return Outcome(
            "holds",
            nums,
            f"P {p_share:.1%} of rows; {n_sell:,} sale events vs {n_buy:,} purchases",
        )
    return Outcome(
        "undecided",
        nums,
        f"P {p_share:.1%} of rows; purchases {n_buy:,} vs sales {n_sell:,}",
    )


# ----------------------------------------------------------------------------- pressure
@eda_check(
    link="pressure",
    implication="Insider buying clusters by industry rather than falling on firms at random",
    refuted_if="median ratio of the sectors' sd of b to the binomial sd under 1.1",
)
def breadth_beyond_chance(ctx):
    ratio = dispersion_ratio(ctx.breadth.n_buy, ctx.breadth.n_active).dropna()
    med = float(ratio.median()) if len(ratio) else float("nan")
    ctx.detail["breadth_beyond_chance"] = (
        ratio.groupby(ratio.index.year).median().round(3).to_dict()
    )
    nums = {
        "median_ratio": round(med, 3),
        "share_months_over_1_5": round(float(ratio.gt(1.5).mean()), 3),
        "months": int(len(ratio)),
    }
    if med >= 1.5:
        return Outcome(
            "holds",
            nums,
            f"sector breadth is {med:.2f}x as dispersed as independent firms give",
        )
    if med < 1.1:
        return Outcome(
            "refuted", nums, f"median ratio {med:.2f}: no more dispersion than chance"
        )
    return Outcome("undecided", nums, f"median ratio {med:.2f}")


# ----------------------------------------------------------------------------- trace
@eda_check(
    link="trace",
    implication="Insiders buy after the industry falls (contrarian)",
    refuted_if="pooled within-ETF Spearman of b with the trailing 63-session return at or above 0",
)
def buying_follows_falls(ctx):
    r = pooled_within_spearman(ctx.b, ctx.r63)
    ctx.detail["buying_follows_falls"] = r
    nums = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()}
    rho = r["rho"]
    if rho <= -0.10:
        return Outcome("holds", nums, f"rho {rho:+.3f}: more buying after falls")
    if rho >= 0:
        return Outcome("refuted", nums, f"rho {rho:+.3f}: buying does not follow falls")
    return Outcome("undecided", nums, f"rho {rho:+.3f}: negative but above -0.10")


@eda_check(
    link="trace",
    implication="Sales are frequent and less tied to prices",
    refuted_if="— (description)",
)
def selling_is_routine(ctx):
    rq = pooled_within_spearman(ctx.q, ctx.r63)["rho"]
    ac_b = float(P.rank_persistence(ctx.b, lags=(1,)).loc[1, "mean_rank_corr"])
    ac_q = float(P.rank_persistence(ctx.q, lags=(1,)).loc[1, "mean_rank_corr"])
    nums = {
        "rho_q_trailing_63": round(rq, 4),
        "rank_autocorr_b": round(ac_b, 4),
        "rank_autocorr_q": round(ac_q, 4),
    }
    ok = rq > -0.10 and ac_q > ac_b
    return Outcome(
        "holds" if ok else "undecided",
        nums,
        f"q vs past return {rq:+.3f}; month-to-month rank correlation q {ac_q:.2f} vs b {ac_b:.2f}",
    )


# ----------------------------------------------------------------------------- returns: redundancy and power
@eda_check(
    link="returns",
    implication="The score is not one-month reversal or 12-1 momentum renamed (redundancy)",
    refuted_if="either correlation over 0.7 in size (then the card is the baseline renamed: recommend close or narrow)",
)
def not_reversal_not_momentum(ctx):
    rho_rev = pooled_rank_corr(ctx.score, ctx.rev)
    rho_mom = pooled_rank_corr(ctx.score, ctx.mom)
    nums = {
        "rho_reversal_1m": round(rho_rev, 4),
        "rho_momentum_12_1": round(rho_mom, 4),
    }
    worst = max(abs(rho_rev), abs(rho_mom))
    if worst > 0.7:
        return Outcome(
            "refuted",
            nums,
            f"a correlation of {worst:.2f} in size, over 0.7: the score is a baseline renamed",
        )
    if worst <= 0.5:
        return Outcome(
            "holds", nums, f"both correlations within 0.5 in size (largest {worst:.2f})"
        )
    return Outcome(
        "undecided",
        nums,
        f"largest correlation {worst:.2f} in size, between 0.5 and 0.7",
    )


def power_read(ctx) -> Dict[str, object]:
    """Effective breadth of the 23 ETFs over training and the pass probability on the table it picks (plan)."""
    from alpha_research.lead.prior import pass_probability

    ret = ctx.ret.reindex(columns=list(UNIVERSE))
    ret = ret.loc[(ret.index >= FILINGS_START) & (ret.index <= TRAIN_END)]
    eb = effective_bets(monthly_returns(ret))
    n_eff = eb["n_eff"]
    table = (
        "track_a" if (np.isfinite(n_eff) and n_eff >= TRACK_A_BREADTH) else "equity12"
    )
    p, method = pass_probability(
        "screen",
        table,
        "cross_sectional",
        PRIOR_IC,
        n_trials=N_TRIALS,
        gate_rules=GATE_RULES,
    )
    return {
        **eb,
        "table": table,
        "pass_probability": round(float(p), 3),
        "method": method,
        "runs_looks": bool(np.isfinite(n_eff) and p >= POWER_LINE),
    }


def _power(ctx) -> Dict[str, object]:
    if getattr(ctx, "power", None) is None:
        ctx.power = power_read(ctx)
    return ctx.power


@eda_check(
    link="returns",
    implication="The test can tell the prior from noise (power at the effective breadth)",
    refuted_if="power under 0.20 at IC 0.03, n_trials 6, rule set 3 (no look is run; second attempt or close)",
)
def effective_breadth_and_power(ctx):
    pw = _power(ctx)
    nums = {
        "n_eff": round(pw["n_eff"], 2) if np.isfinite(pw["n_eff"]) else None,
        "months": pw["months"],
        "first_month": pw["first"],
        "last_month": pw["last"],
        "table": pw["table"],
        "pass_probability": pw["pass_probability"],
    }
    text = f"N_eff {nums['n_eff']} -> {pw['table']} table, power {pw['pass_probability']:.3f}"
    return Outcome("holds" if pw["runs_looks"] else "refuted", nums, text)


# ----------------------------------------------------------------------------- returns: the three P7 looks
def _look(look_id: str) -> Look:
    q = declared_looks(PLAN)[look_id]
    if look_id == "P7-3":
        return Look(CARD, look_id, FAMILY, TIER, MARKET_HORIZON, q, "time_series")
    return Look(CARD, look_id, FAMILY, TIER, HORIZON, q, "cross_sectional")


def _recorded(look: Look) -> Optional[dict]:
    f = PLAN.parent / LOOKS_FILE
    if f.exists():
        for rec in json.loads(f.read_text()):
            if rec.get("spec_hash") == look.spec_hash() and rec.get("recorded"):
                return rec
    return None


def _run_once(look: Look, score, returns) -> dict:
    """Run a declared look once; afterwards read the recorded result (a look is never repeated)."""
    return _recorded(look) or run_look(look, score, returns, plan_path=PLAN)


def _look_nums(rec: dict) -> dict:
    keys = (
        "ic_mean",
        "slope",
        "t",
        "n",
        "p_value",
        "bh_adjusted_p",
        "research_clock",
        "ledger_id",
    )
    return {k: rec.get(k) for k in keys if k in rec}


def _not_run(ctx) -> Outcome:
    pw = _power(ctx)
    return Outcome(
        "undecided",
        {
            "run": False,
            "pass_probability": pw["pass_probability"],
            "table": pw["table"],
        },
        f"not run: power {pw['pass_probability']:.3f} under {POWER_LINE} (plan §4); no look spent",
    )


def _finite(x) -> bool:
    return x is not None and np.isfinite(x)


@eda_check(
    link="returns",
    implication="Broad insider buying ranks next-month ETF returns (P7-1)",
    refuted_if="mean rank IC <= 0",
    tier="predictive",
)
def p7_1_buying_ranks_returns(ctx):
    if not _power(ctx)["runs_looks"]:
        return _not_run(ctx)
    rec = _run_once(_look("P7-1"), ctx.score, ctx.ret.reindex(columns=list(UNIVERSE)))
    ctx.p7_1 = rec
    ic, nums = rec.get("ic_mean"), _look_nums(rec)
    if not _finite(ic):
        return Outcome("undecided", nums, "no IC")
    text = (
        f"mean rank IC {ic:+.4f} (t {rec['t']:.2f}), train to {rec['research_clock']}"
    )
    if ic <= 0:
        return Outcome("refuted", nums, text)
    return Outcome("holds" if ic >= PRIOR_IC else "undecided", nums, text)


@eda_check(
    link="returns",
    implication="Selling breadth carries little (P7-2): IC about 0, smaller than P7-1's",
    refuted_if="— (description)",
    tier="predictive",
)
def p7_2_selling_carries_little(ctx):
    if not _power(ctx)["runs_looks"]:
        return _not_run(ctx)
    rec = _run_once(_look("P7-2"), ctx.score_q, ctx.ret.reindex(columns=list(UNIVERSE)))
    ic, nums = rec.get("ic_mean"), _look_nums(rec)
    p1 = getattr(ctx, "p7_1", None) or _recorded(_look("P7-1"))
    p1_ic = None if p1 is None else p1.get("ic_mean")
    nums["p7_1_ic"] = p1_ic
    if not (_finite(ic) and _finite(p1_ic)):
        return Outcome("undecided", nums, "P7-1 or P7-2 has no IC")
    ok = abs(ic) < PRIOR_IC / 2 and ic < p1_ic
    return Outcome(
        "holds" if ok else "undecided",
        nums,
        f"selling IC {ic:+.4f} vs buying {p1_ic:+.4f}",
    )


@eda_check(
    link="returns",
    implication="Aggregate insider buying predicts the broad market (P7-3, secondary, market level)",
    refuted_if="slope of SPY's next 63-session return on aggregate breadth <= 0",
    tier="predictive",
)
def p7_3_aggregate_buying_market(ctx):
    if not _power(ctx)["runs_looks"]:
        return _not_run(ctx)
    rec = _run_once(
        _look("P7-3"), ctx.breadth.b[[ALL]], ctx.ret.reindex(columns=[MARKET])
    )
    slope, nums = rec.get("slope"), _look_nums(rec)
    if not _finite(slope):
        return Outcome("undecided", nums, "no slope")
    text = f"slope {slope:+.4f} (t {rec['t']:.2f}), train to {rec['research_clock']}"
    return Outcome("holds" if slope > 0 else "refuted", nums, text)


# ----------------------------------------------------------------------------- failure conditions
def _in_out(series: pd.Series, state: pd.Series) -> Dict[str, object]:
    st = state.reindex(series.index).fillna(0).astype(bool)
    a, b = series[st].dropna(), series[~st].dropna()
    return {
        "in": float(a.mean()) if len(a) else float("nan"),
        "out": float(b.mean()) if len(b) else float("nan"),
        "n_in": int(len(a)),
        "n_out": int(len(b)),
    }


@eda_check(
    link="failure:equity_bear",
    implication="In bear markets insiders buy everywhere, early",
    refuted_if="— (description; the return side is not read outside P7)",
)
def bear_buying(ctx):
    level = _in_out(ctx.b.mean(axis=1), ctx.state["equity_bear"])
    spread = _in_out(ctx.b.std(axis=1), ctx.state["equity_bear"])
    nums = {
        "mean_b_bear": round(level["in"], 4),
        "mean_b_rest": round(level["out"], 4),
        "sd_b_bear": round(spread["in"], 4),
        "sd_b_rest": round(spread["out"], 4),
        "bear_months": level["n_in"],
    }
    ok = level["in"] > level["out"] and spread["in"] <= spread["out"]
    text = (
        f"breadth {level['in']:.3f} in bears vs {level['out']:.3f}; "
        f"spread across industries {spread['in']:.3f} vs {spread['out']:.3f}"
    )
    return Outcome("holds" if ok else "undecided", nums, text)


@eda_check(
    link="failure:vol_spike",
    implication="A crash makes every industry buy, so the rank loses its spread",
    refuted_if="— (description)",
)
def spike_collapses_spread(ctx):
    cv = ctx.b.std(axis=1) / ctx.b.mean(axis=1)
    r = _in_out(cv.replace([np.inf, -np.inf], np.nan), ctx.state["vol_spike"])
    nums = {
        "cv_spike": round(r["in"], 4),
        "cv_rest": round(r["out"], 4),
        "spike_months": r["n_in"],
    }
    ok = r["n_in"] > 0 and r["in"] < r["out"]
    text = f"spread relative to its mean {r['in']:.3f} in spikes vs {r['out']:.3f}"
    return Outcome("holds" if ok else "undecided", nums, text)


@eda_check(
    link="failure:10b5-1",
    implication="Scheduled trades are not views (10b5-1, not measurable in training)",
    refuted_if="— (description; no flag before 2023)",
)
def planned_trades_share(ctx):
    f = ctx.filings
    win = f["filing_date"].ge(FLAG_START) & f["filing_date"].le(ctx.end) & f["od"]
    out = {}
    for kind in ("buy", "sell"):
        ev = f[win & f[kind]]
        flag = ev["aff10b5one"].astype(str)
        reported = flag.isin(["1", "0"])
        out[kind] = {
            "events": int(len(ev)),
            "reported": int(reported.sum()),
            "flagged": int(flag.eq("1").sum()),
        }
    b, s = out["buy"], out["sell"]
    share = b["flagged"] / b["reported"] if b["reported"] else float("nan")
    nums = {
        "purchase_share_flagged": round(share, 4),
        "purchase_share_of_all_events": round(b["flagged"] / b["events"], 4)
        if b["events"]
        else None,
        "purchase_events_reported": b["reported"],
        "sale_share_flagged": round(s["flagged"] / s["reported"], 4)
        if s["reported"]
        else None,
    }
    ok = np.isfinite(share) and share < 0.20
    return Outcome(
        "holds" if ok else "undecided",
        nums,
        f"{share:.1%} of purchase events flagged 10b5-1",
    )


@eda_check(
    link="failure:small_firms",
    implication="Industry buying sits in small firms (small firms vs cap-weighted ETF, not measurable as a regime)",
    refuted_if="— (description)",
)
def small_firm_concentration(ctx):
    out = {}
    for col in ("buy_value", "buy_value_ex"):
        vc = value_concentration(ctx.filings, ctx.groups, ctx.dates, col=col)
        vc = vc[vc["buyers"] >= MIN_BUYERS]
        out[col] = vc
    vc, ex = out["buy_value"], out["buy_value_ex"]
    ctx.detail["small_firm_concentration"] = (
        vc.groupby("group")[["top_share", "median_value"]].median().round(3).to_dict()
        if len(vc)
        else {}
    )
    nums = {
        "median_top10_share": round(float(vc["top_share"].median()), 4)
        if len(vc)
        else None,
        "median_top10_share_ex_absurd": round(float(ex["top_share"].median()), 4)
        if len(ex)
        else None,
        "median_issuer_purchase_value": round(float(vc["median_value"].median()), 0)
        if len(vc)
        else None,
        "group_months": int(len(vc)),
    }
    return Outcome("undecided", nums, "described (the plan sets no expected value)")


@eda_check(
    link="failure:post_2021",
    implication="The effect fades once crowded (P1 counts only)",
    refuted_if="— (return side outside training is not read)",
)
def published_fade(ctx):
    ev = ctx.filings[ctx.filings["od"] & ctx.filings["buy"]]
    month = ev["filing_date"].dt.to_period("M")
    per_month = ev.groupby(month).size()
    span = pd.period_range(FILINGS_START, ctx.end, freq="M")
    per_month = per_month.reindex(span, fill_value=0)
    post = per_month.index >= pd.Period("2022-01", "M")
    mb = ctx.b.mean(axis=1)
    b_post = mb.index >= pd.Timestamp("2022-01-01")
    ctx.detail["published_fade"] = {
        "purchase_events_by_year": ev.groupby(ev["filing_date"].dt.year)
        .size()
        .to_dict(),
        "mean_b_by_year": mb.groupby(mb.index.year).mean().round(4).to_dict(),
    }
    nums = {
        "events_per_month_to_2021": round(float(per_month[~post].mean()), 1),
        "events_per_month_2022_on": round(float(per_month[post].mean()), 1),
        "mean_b_to_2021": round(float(mb[~b_post].mean()), 4),
        "mean_b_2022_on": round(float(mb[b_post].mean()), 4),
    }
    return Outcome("undecided", nums, "described (P1 counts; no return read)")


# ----------------------------------------------------------------------------- post hoc, 2026-12-12 (after the data run)
# Written after the first data run (f23649e) and its panels: the plan is unchanged and these two checks decide no row
# of it. Neither reads a forward return.
def between_share(frame: pd.DataFrame) -> float:
    """Share of a panel's variation that is each column's own average: 1 when a column never moves, 0 when every
    column averages the same."""
    v = frame.to_numpy(dtype=float)
    ok = np.isfinite(v)
    n = ok.sum(axis=0)
    if ok.sum() < 2 or (n == 0).any():
        return float("nan")
    means = np.where(ok, v, 0.0).sum(axis=0) / n
    grand = v[ok].mean()
    total = float(((v[ok] - grand) ** 2).sum())
    return (
        float((n * (means - grand) ** 2).sum() / total) if total > 0 else float("nan")
    )


@eda_check(
    link="pressure",
    implication="The score ranks industries by their changing insider buying, not by a fixed level per industry",
    refuted_if="over half of the score's variation is each ETF's own average rank",
    post_hoc=True,
)
def score_is_not_a_fixed_tilt(ctx):
    score = ctx.score.reindex(columns=list(UNIVERSE))
    share = between_share(score)
    pct = score.rank(axis=1, pct=True)
    live = pct.notna().sum()
    top, bottom = pct.ge(2 / 3).sum() / live, pct.le(1 / 3).sum() / live
    nums = {
        "fixed_share": round(share, 3) if np.isfinite(share) else None,
        "etfs_top_third_90pct": int((top >= 0.9).sum()),
        "etfs_bottom_third_75pct": int((bottom >= 0.75).sum()),
    }
    if not np.isfinite(share):
        return Outcome("undecided", nums, "no score")
    status = "refuted" if share > 0.5 else "holds" if share < 0.25 else "undecided"
    return Outcome(
        status,
        nums,
        f"{share:.0%} of the score's variation is each ETF's own average rank",
    )


@eda_check(
    link="pressure",
    implication="Insider buying still clusters by industry once each sector's usual level is taken out",
    refuted_if="median ratio under 1.1 after taking out each sector's own average (breadth_beyond_chance's line)",
    post_hoc=True,
)
def clustering_beyond_usual_level(ctx):
    nb, na = ctx.breadth.n_buy, ctx.breadth.n_active
    raw = dispersion_ratio(nb, na).dropna()
    ratio = dispersion_ratio(nb, na, less_own_level=True).dropna()
    med = float(ratio.median()) if len(ratio) else float("nan")
    b = (nb[list(SECTORS)] / na[list(SECTORS)]).reindex(raw.index)
    gap = b.sub(b.mean(axis=1), axis=0)
    spread = float((gap**2).mean().mean())
    share = float((own_level(b) ** 2).mean()) / spread if spread > 0 else float("nan")
    nums = {
        "median_ratio_less_own_level": round(med, 3) if np.isfinite(med) else None,
        "median_ratio_raw": round(float(raw.median()), 3) if len(raw) else None,
        "permanent_share_of_spread": round(share, 3) if np.isfinite(share) else None,
        "months": int(len(ratio)),
    }
    if not np.isfinite(med):
        return Outcome("undecided", nums, "no months with enough active firms")
    status = "holds" if med >= 1.5 else "refuted" if med < 1.1 else "undecided"
    return Outcome(
        status,
        nums,
        f"{med:.2f}x chance without each sector's usual level; that level is {share:.0%} of the spread",
    )


@eda_check(
    link="returns",
    implication="Removing the common market move leaves under 18 independent bets, so the power table is the same",
    refuted_if="N_eff of returns less the 23-ETF mean at or above 18 (the plan's table would change)",
    post_hoc=True,
)
def power_table_holds_market_relative(ctx):
    ret = ctx.ret.reindex(columns=list(UNIVERSE))
    ret = ret.loc[(ret.index >= FILINGS_START) & (ret.index <= TRAIN_END)]
    mr = monthly_returns(ret)
    eb = effective_bets(mr.sub(mr.mean(axis=1), axis=0))
    n_eff = eb["n_eff"]
    nums = {
        "n_eff_market_relative": round(n_eff, 2) if np.isfinite(n_eff) else None,
        "n_eff_raw": round(_power(ctx)["n_eff"], 2)
        if np.isfinite(_power(ctx)["n_eff"])
        else None,
        "months": eb["months"],
    }
    if not np.isfinite(n_eff):
        return Outcome("undecided", nums, "too few months")
    same = n_eff < TRACK_A_BREADTH
    text = f"N_eff {n_eff:.1f} after removing the market move: the {'same' if same else 'track_a'} table"
    return Outcome("holds" if same else "refuted", nums, text)


# ----------------------------------------------------------------------------- panels P1, P4, P5, P8 (plan §3)
def event_breadth(
    ctx, events: Optional[pd.DataFrame] = None, before: int = 6, after: int = 6
) -> pd.DataFrame:
    """Mean b over the 23 groups at the month-ends around each event (months from the event's month-end)."""
    if events is None:
        from knowledge.shared.eda.events import load_events

        events = load_events()
    m = ctx.b.mean(axis=1)
    out = {}
    for _, e in events.iterrows():
        pos = int(m.index.searchsorted(pd.Timestamp(e["date"])))
        if pos - before < 0 or pos + after >= len(m):
            continue
        out[e["name"]] = m.iloc[pos - before : pos + after + 1].to_numpy()
    return pd.DataFrame(out, index=range(-before, after + 1)).T


def groups_rising(b: pd.DataFrame, first: str, last: str) -> Dict[str, int]:
    """In how many groups b is higher at the end of month ``last`` than at the end of month ``first``."""
    d = b.loc[last].iloc[-1] - b.loc[first].iloc[-1]
    return {"rose": int(d.gt(0).sum()), "of": int(d.notna().sum())}


def regime_table(ctx) -> pd.DataFrame:
    mean_b, sd_b = ctx.b.mean(axis=1), ctx.b.std(axis=1)
    rows = {}
    for name in ctx.state.columns:
        lv, sp = _in_out(mean_b, ctx.state[name]), _in_out(sd_b, ctx.state[name])
        rows[name] = {
            "mean_b_in": lv["in"],
            "mean_b_out": lv["out"],
            "sd_b_in": sp["in"],
            "sd_b_out": sp["out"],
            "months_in": lv["n_in"],
        }
    return pd.DataFrame(rows).T


def panels(ctx, events: Optional[pd.DataFrame] = None) -> Dict[str, object]:
    """The plan's standard panels as plain tables. Descriptive: no forward return is read."""
    active = ctx.breadth.n_active[list(UNIVERSE)]
    g = ctx.groups
    ev = ctx.filings[ctx.filings["od"] & ctx.filings["buy"]].dropna(subset=["cik"])
    reason = (
        g["reason"].reindex(ev["cik"].astype("int64")).fillna("not_in_issuer_table")
    )
    score = ctx.score
    top = score.rank(axis=1, pct=True)
    p1 = {
        "document_types": ctx.audit["document_types"],
        "per_quarter": ctx.audit["per_quarter"],
        "lag_by_year": ctx.audit["lag_by_year"],
        "sentinels": ctx.audit["sentinels"],
        "issuers_by_reason": g["reason"].replace("", "mapped").value_counts(),
        "purchase_events_by_reason": reason.replace("", "mapped").value_counts(),
        "unmapped_top_codes": g.loc[g["reason"].eq("unmapped"), "sic"]
        .value_counts()
        .head(15),
        "active_issuers": pd.DataFrame(
            {
                "min": active.min(),
                "median": active.median(),
                "months_under_10": active.lt(MIN_ACTIVE).sum(),
            }
        ),
        "score_months": score.notna().sum(),
        "score_rank_persistence": P.rank_persistence(score, lags=(1, 3, 12)),
    }
    p4 = {
        "breadth_by_year": pd.DataFrame(
            {"buying": ctx.b.mean(axis=1), "selling": ctx.q.mean(axis=1)}
        )
        .groupby(ctx.b.index.year)
        .mean(),
        "events": event_breadth(ctx, events),
        "groups_rising": {
            f"{a} to {z}": groups_rising(ctx.b, a, z)
            for a, z in (("2008-09", "2008-12"), ("2020-02", "2020-03"))
        },
        "by_regime": regime_table(ctx),
        "effective_breadth": {k: v for k, v in _power(ctx).items() if k != "method"},
    }
    red = P.redundancy(score, {"momentum_12_1": ctx.mom, "reversal_1m": ctx.rev})
    p8 = {
        "redundancy": red["table"],
        "residual_share_mean": red["residual_share_mean"],
        "selling_vs_buying_rank_corr": float(
            row_spearman(ctx.q, ctx.b, min_names=5).mean()
        ),
        "idea072_within_class_momentum": "same order as momentum_12_1 on these 23 ETFs (one class)",
    }
    p5 = {
        "share_of_months_in_top_third": top.ge(2 / 3).sum().div(top.notna().sum()),
        "share_of_months_in_bottom_third": top.le(1 / 3).sum().div(top.notna().sum()),
        "top_third_tenure_months": {
            k: v for k, v in P.leader_tenure(score).items() if k != "spells"
        },
    }
    books = baseline_books(ctx)
    return {
        "P1": p1,
        "P4": p4,
        "P5": p5,
        "P8": p8,
        "baselines": {
            "assumptions": BOOK_ASSUMPTIONS,
            "stats": books["stats"],
            "crash_legs": books["crash_legs"],
            "scales": books["scales"],
            "holdings": books["holdings"],
            "levels": books["levels"],
            "month_end_levels": books["levels"]
            .groupby(books["levels"].index.to_period("M"))
            .last(),
        },
    }


# ----------------------------------------------------------------------------- baseline books (REPORT_STYLE, DX113)
def baseline_weights(ctx) -> Dict[str, pd.DataFrame]:
    """Month-end weights of the screen's three baseline books on the 23 ETFs (factory_config.yaml
    quick_screen.must_beat_baselines), over the ETFs that trade at t: equal weight, inverse 63-session volatility,
    and the top third by 12-1 momentum (7 of 23, the screen's long-only book). They are what a screen of this card
    would be judged against. Display only: the idea's own curve comes with its recorded test.
    """
    me = ctx.dates.index
    ret = ctx.ret.reindex(columns=list(UNIVERSE))
    live = ctx.live.reindex(index=me, columns=list(UNIVERSE)).eq(True)
    vol = ret.rolling(63, min_periods=63).std().reindex(me)
    k = max(1, len(UNIVERSE) // 3)
    mom = ctx.mom.reindex(index=me, columns=list(UNIVERSE)).where(live)
    top = (mom.rank(axis=1, ascending=False) <= k).astype(float).where(mom.notna())

    def norm(w: pd.DataFrame) -> pd.DataFrame:
        return w.div(w.sum(axis=1).replace(0.0, np.nan), axis=0)

    return {
        "equal_weight": norm(live.astype(float).where(live)),
        "inverse_vol": norm((1.0 / vol).where(live)),
        f"momentum_12_1_top{k}": norm(top),
    }


def book_levels(weights: pd.DataFrame, ret: pd.DataFrame) -> pd.Series:
    """Daily value of a book bought at each month-end close with ``weights`` and held to the next month-end (buy
    and hold inside the month, total returns, no costs), 1 at the first month-end."""
    me = weights.index
    ret = ret.reindex(columns=weights.columns)
    parts = [pd.Series([1.0], index=me[:1])]
    level = 1.0
    for t0, t1 in zip(me[:-1], me[1:]):
        w = weights.loc[t0].dropna()
        w = w[w > 0]
        seg = ret.loc[(ret.index > t0) & (ret.index <= t1), list(w.index)].fillna(0.0)
        if not len(seg):
            continue
        if not len(w):
            val = pd.Series(1.0, index=seg.index)
        else:
            val = (1 + seg).cumprod().mul(w / w.sum(), axis=1).sum(axis=1)
        parts.append(level * val)
        level = float(level * val.iloc[-1])
    return pd.concat(parts)


def max_drawdown(level: pd.Series) -> float:
    """The deepest fall from a running peak; the start value 1 counts as a peak."""
    return float((level / level.cummax().clip(lower=1.0) - 1).min())


def common_scales(ret: pd.Series, cash: pd.Series) -> Dict[str, float]:
    """REPORT_STYLE's two scales for one book. A scaled book holds k times the book and the rest in T-bills, so its
    daily return is cash + k x (return - cash). ``k_vol`` gives 10% annualised volatility of the excess return;
    ``k_drawdown`` makes the deepest fall of the scaled book 10%. Excess return a year = 252 x the mean daily excess
    return x k. Both multiples are chosen after the fact: they compare books, they do not size one.
    """
    ex = (ret - cash.reindex(ret.index)).dropna()
    c = cash.reindex(ex.index)

    def level(k: float) -> pd.Series:
        return (1.0 + c + k * ex).cumprod()

    vol, mean = float(ex.std() * np.sqrt(252)), float(ex.mean() * 252)
    k_vol = SCALE_VOL / vol
    at_vol = level(k_vol)
    fall = max_drawdown(at_vol)
    growth = float(at_vol.iloc[-1] ** (252 / len(at_vol)) - 1)
    lo, hi = 0.0, 1.0
    while -max_drawdown(level(hi)) < SCALE_DRAWDOWN and hi < 32:
        hi *= 2
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if -max_drawdown(level(mid)) < SCALE_DRAWDOWN else (lo, mid)
    return {
        "sharpe": mean / vol,
        "k_vol": k_vol,
        "excess_at_vol": k_vol * mean,
        "drawdown_at_vol": fall,
        "calmar_at_vol": growth / abs(fall) if fall < 0 else float("nan"),
        "k_drawdown": hi,
        "excess_at_drawdown": hi * mean,
    }


def crash_legs(levels: pd.DataFrame) -> pd.DataFrame:
    """Return of each book from the close of a crash window's first date to the close of its last one (the review's
    own windows)."""
    from alpha_research.review.crisis_windows import CRISIS_WINDOWS

    return pd.DataFrame(
        {
            name: levels.asof(pd.Timestamp(b)) / levels.asof(pd.Timestamp(a)) - 1
            for name, a, b in CRISIS_WINDOWS
            if name in CRASH_LEGS
        }
    )


def book_stats(
    level: pd.Series, market: pd.Series, cash: pd.Series
) -> Dict[str, float]:
    """CAGR, volatility, Sharpe against T-bills (DX93), max drawdown, Calmar, skew, beta to the market, worst month."""
    level = level.dropna()
    r = level.pct_change().dropna()
    if len(r) < 60:
        return {}
    years = len(r) / 252.0
    cagr = float((level.iloc[-1] / level.iloc[0]) ** (1 / years) - 1)
    vol = float(r.std() * np.sqrt(252))
    ex = r - cash.reindex(r.index)
    mdd = float((level / level.cummax() - 1).min())
    m = market.pct_change().reindex(r.index)
    ok = m.notna()
    beta = (
        float(np.cov(r[ok], m[ok])[0, 1] / m[ok].var())
        if ok.sum() > 60
        else float("nan")
    )
    monthly = level.groupby(level.index.to_period("M")).last().pct_change().dropna()
    return {
        "cagr": cagr,
        "vol": vol,
        "sharpe": float(ex.mean() / ex.std() * np.sqrt(252))
        if ex.std() > 0
        else float("nan"),
        "max_drawdown": mdd,
        "calmar": cagr / abs(mdd) if mdd < 0 else float("nan"),
        "skew_daily": float(r.skew()),
        "beta_to_spy": beta,
        "worst_month": float(monthly.min()) if len(monthly) else float("nan"),
        "worst_month_end": str(monthly.idxmin()) if len(monthly) else None,
    }


def baseline_books(ctx) -> Dict[str, object]:
    """The baseline books beside SPY and a monthly 60/40 as daily levels, gross of costs (``BOOK_ASSUMPTIONS``), with
    their statistics on the training period (to 2021-12-31), the later exploratory years (2022 to the cutoff) and the
    whole span, their crash legs, and the two common scales over the whole span."""
    from alpha_research.backtests.reporting.raw_sharpe import cash_per_session

    ret, me = ctx.ret, ctx.dates.index
    weights = baseline_weights(ctx)
    levels = {name: book_levels(w, ret) for name, w in weights.items()}
    levels[MARKET] = book_levels(pd.DataFrame({MARKET: 1.0}, index=me), ret)
    levels[SIXTY_FORTY] = book_levels(
        pd.DataFrame({MARKET: 0.6, BOND: 0.4}, index=me),
        ret[[MARKET]].join(ctx.bond.rename(BOND)),
    )
    lv = pd.DataFrame(levels)
    market = lv[MARKET]
    cash = cash_per_session(ctx.bills, lv.index)
    spans = {
        "train": (lv.index.min(), TRAIN_END),
        "2022_to_cutoff": (pd.Timestamp("2021-12-31"), ctx.end),
        "full": (lv.index.min(), ctx.end),
    }
    stats = {}
    for span, (a, b) in spans.items():
        part = lv.loc[(lv.index >= a) & (lv.index <= b)]
        for name in lv.columns:
            stats[(name, span)] = book_stats(part[name], part[MARKET], cash)
    table = pd.DataFrame(stats).T
    table.index = [f"{book} | {span}" for book, span in table.index]
    daily = lv.pct_change().iloc[1:]
    return {
        "levels": lv,
        "stats": table,
        "market": market,
        "crash_legs": crash_legs(lv),
        "holdings": {
            "inverse_vol_mean_weight": weights["inverse_vol"].mean(),
            "momentum_share_of_months_held_2021-12_to_2022-09": weights[
                "momentum_12_1_top7"
            ]
            .loc["2021-12":"2022-09"]
            .gt(0)
            .mean(),
        },
        "scales": pd.DataFrame(
            {name: common_scales(daily[name], cash) for name in lv.columns}
        ).T,
    }


def _jsonable(x):
    if isinstance(x, pd.DataFrame):
        return {str(k): _jsonable(v) for k, v in x.to_dict(orient="index").items()}
    if isinstance(x, pd.Series):
        return {str(k): _jsonable(v) for k, v in x.to_dict().items()}
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 6)
    return x


def figures(tables: Dict[str, object], out_dir: Path) -> list:
    """PNGs for eda.md: breadth per year, breadth around the 2008 and 2020 crises, and the baseline books
    (value and drawdown, train end marked)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter, LogLocator, MaxNLocator, NullFormatter

    blue, orange = "#257de0", "#f47230"
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    by_year = tables["P4"]["breadth_by_year"]
    fig, ax = plt.subplots(figsize=(7, 3.2))
    ax.plot(
        by_year.index, by_year["buying"], color=blue, lw=2, label="buying breadth b"
    )
    ax.plot(
        by_year.index, by_year["selling"], color=orange, lw=2, label="selling breadth q"
    )
    ax.set_ylabel("share of active issuers")
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    paths.append(out_dir / "breadth_by_year.png")
    fig.savefig(paths[-1], dpi=110)
    plt.close(fig)
    ev = tables["P4"]["events"]
    keep = [n for n in ("lehman", "covid_bottom") if n in ev.index]
    if keep:
        fig, ax = plt.subplots(figsize=(7, 3.2))
        for name, color in zip(keep, (blue, orange)):
            ax.plot(
                ev.columns,
                ev.loc[name],
                color=color,
                lw=2,
                marker="o",
                ms=4,
                label=name,
            )
        ax.axvline(0, color="#888888", lw=1)
        ax.set_xlabel("months from the event's month-end")
        ax.set_ylabel("mean buying breadth b")
        ax.legend(frameon=False)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", alpha=0.3)
        fig.tight_layout()
        paths.append(out_dir / "breadth_around_crises.png")
        fig.savefig(paths[-1], dpi=110)
        plt.close(fig)
    p5 = tables.get("P5", {})
    top3 = p5.get("share_of_months_in_top_third")
    bottom3 = p5.get("share_of_months_in_bottom_third")
    if top3 is not None and len(top3):
        order = (top3 - bottom3).sort_values().index
        fig, ax = plt.subplots(figsize=(7, 5.6))
        y = np.arange(len(order))
        ax.barh(
            y,
            top3.reindex(order),
            height=0.7,
            color=blue,
            label="top third (broadest buying)",
        )
        ax.barh(
            y,
            -bottom3.reindex(order),
            height=0.7,
            color=orange,
            label="bottom third (narrowest)",
        )
        ax.axvline(0, color="#888888", lw=1)
        ax.set_yticks(y)
        ax.set_yticklabels(list(order), fontsize=8)
        ax.set_xlim(-1.02, 1.02)
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{abs(v):.0%}"))
        ax.set_xlabel("share of months the ETF ranks in each third, 2007-01 to 2025-09")
        ax.legend(frameon=False, fontsize=8, loc="lower right")
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="x", alpha=0.3)
        fig.tight_layout()
        paths.append(out_dir / "industry_tilt.png")
        fig.savefig(paths[-1], dpi=110)
        plt.close(fig)
    lv = tables.get("baselines", {}).get("levels")
    if lv is not None and len(lv):
        # the three baselines in colour, on top of the two benchmarks in grey (SPY dark, the 60/40 light)
        grey = {MARKET: "#555555", SIXTY_FORTY: "#aaaaaa"}
        hues = iter(("#257de0", "#f47230", "#00b894"))
        fig, (top, bottom) = plt.subplots(
            2, 1, figsize=(8, 6), sharex=True, gridspec_kw={"height_ratios": [3, 1.4]}
        )
        ends = []
        for name in lv.columns:
            s = lv[name].dropna()
            color = grey.get(name) or next(hues)
            over = 2 if name in grey else 3
            label = BOOK_LABELS.get(name, name)
            top.plot(s.index, s, color=color, lw=1.3, zorder=over, label=label)
            bottom.plot(s.index, s / s.cummax() - 1, color=color, lw=0.9, zorder=over)
            ends.append((label.split(",")[0].split(" (")[0], s.index[-1], s.iloc[-1]))
        top.set_yscale("log")
        top.yaxis.set_major_locator(LogLocator(base=10, subs=(1.0, 2.0, 5.0)))
        top.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
        top.yaxis.set_minor_formatter(NullFormatter())
        lo, hi = np.log(top.get_ylim())
        gap, ceiling = 0.04 * (hi - lo), np.inf
        for name, x, y in sorted(
            ends, key=lambda e: -e[2]
        ):  # top end first, the others stacked below it
            ly = min(np.log(y), ceiling - gap)
            ceiling = ly
            top.annotate(
                name,
                (x, y),
                xytext=(1.01, float(np.exp(ly))),
                textcoords=("axes fraction", "data"),
                va="center",
                fontsize=7,
                color="#333333",
                annotation_clip=False,
            )
        for ax in (top, bottom):
            ax.axvline(TRAIN_END, color="#888888", lw=1, ls="--")
            ax.spines[["top", "right"]].set_visible(False)
            ax.grid(axis="y", alpha=0.3)
        top.set_ylabel("growth of 1 (log scale)")
        top.text(
            TRAIN_END,
            top.get_ylim()[1],
            " training years | later years ",
            ha="center",
            va="top",
            fontsize=7,
        )
        top.legend(frameon=False, fontsize=7, loc="upper left")
        bottom.set_ylabel("fall from the peak (linear)")
        bottom.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0%}"))
        fig.text(
            0.01, 0.01, textwrap.fill(BOOK_ASSUMPTIONS, 130), fontsize=7, va="bottom"
        )
        fig.tight_layout(rect=(0, 0.06, 1, 1))
        fig.subplots_adjust(right=0.8)  # room for the end labels
        paths.append(out_dir / "baseline_books.png")
        fig.savefig(paths[-1], dpi=110)
        plt.close(fig)
    return paths


def write_panels(
    ctx, folder: Path = HERE, events: Optional[pd.DataFrame] = None
) -> Path:
    tables = panels(ctx, events)
    Path(folder).mkdir(parents=True, exist_ok=True)
    out = Path(folder) / "panels.json"
    saved = {
        **tables,
        "baselines": {k: v for k, v in tables["baselines"].items() if k != "levels"},
    }
    out.write_text(json.dumps(_jsonable(saved), indent=2, default=str) + "\n")
    figures(tables, Path(folder) / "figures")
    return out


if __name__ == "__main__":
    if sys.argv[1:2] != ["panels"]:
        sys.exit("usage: checks.py panels")
    print(write_panels(build_context()))
