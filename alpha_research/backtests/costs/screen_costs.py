"""Measured one-way trading cost per ETF for the quick screen (UP-29, owner decision DX95).

Screen rule set 3 (``cost_model: etf_measured``) charges each ETF its own one-way cost
instead of the flat 5 bp of sets 1 and 2. The cost has two parts:

* **half the spread**, read from a committed, dated table
  (``tables/etf_screen_costs_<YYYYMMDD>.csv``): the issuer's latest published 30-day median
  bid-ask spread where one is published, else the G70 regression's spread (estimated from
  daily bars; ``alpha_research/research/themes/event-flows/g70_costs/``). Never below one
  tick (one cent over the price);
* **IBKR Pro tiered fees** (``COST_MODELS["ibkr_tiered"]``) on one order of the design
  capital split equally over the spec's instruments, at the table's reference price, in bp
  of the order. That is G70's order size rule (``ORDER_USD`` = design capital 100,000 over
  the four ETFs of IDEA-074's book); here the divisor is the spec's own instrument count.

The sum is floored at the rule set's ``cost_floor_bps`` (2 bp: the screen fills at the
opening auction, the published medians are intraday, and crises widen spreads). An ETF
missing from the table pays ``cost_missing_bps`` (5 bp, the old flat cost) and is listed.

The table is refreshed once a year from the issuers' pages, as a dated data-tracker event
(``python -m alpha_research.quant_data.tracker note costs/etf_screen_costs ...``): a new
file with the new date, the old one kept. A screen uses the latest table and records its
file name and sha256 beside the per-ETF costs it charged.

    python -m alpha_research.backtests.costs.screen_costs build --year-costs <etf_year_costs.csv> \
        --published <issuer_spreads_YYYYMMDD.csv> --as-of YYYY-MM-DD
    python -m alpha_research.backtests.costs.screen_costs show [--n 4]
"""

from __future__ import annotations

import argparse
import hashlib
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

TABLE_DIR = Path(__file__).resolve().parent / "tables"
TABLE_RE = re.compile(r"^etf_screen_costs_(\d{8})\.csv$")
COLUMNS = (
    "ticker",
    "spread_bp",
    "spread_source",
    "published_as_of",
    "price",
    "price_year",
)


class CostTableError(ValueError):
    """No usable cost table."""


def commission_bp(price: np.ndarray, order_usd: float) -> np.ndarray:
    """IBKR Pro tiered fees on one order of ``order_usd``, in bp of the order (one way).

    The same arithmetic as G70's ``costs_g70.commission_bp``: whole shares at ``price``,
    the per-share broker fee within its per-order minimum and its percentage cap, plus the
    pass-through fees per share and the regulatory fee in bp.
    """
    from alpha_research.backtests.costs.ibkr import COST_MODELS

    c = COST_MODELS["ibkr_tiered"]
    price = np.asarray(price, dtype=float)
    shares = np.floor(order_usd / price)
    broker = np.minimum(
        np.maximum(shares * c["per_share"], c["min_per_order"]),
        order_usd * c["max_pct"],
    )
    fee = broker + shares * c["pass_through_per_share"]
    return fee / order_usd * 1e4 + c["regulatory_bps"]


# ---------------------------------------------------------------------------
# The dated table
# ---------------------------------------------------------------------------


def tables(directory: Optional[Path] = None) -> List[Path]:
    """Every dated cost table, oldest first."""
    d = Path(directory) if directory is not None else TABLE_DIR
    return sorted(p for p in d.glob("etf_screen_costs_*.csv") if TABLE_RE.match(p.name))


def latest_table(directory: Optional[Path] = None) -> Path:
    found = tables(directory)
    if not found:
        raise CostTableError(
            f"no etf_screen_costs_<YYYYMMDD>.csv under {directory or TABLE_DIR}"
        )
    return found[-1]


def table_date(path: Path) -> str:
    m = TABLE_RE.match(Path(path).name)
    if m is None:
        raise CostTableError(f"{path}: not a dated cost table")
    d = m.group(1)
    return f"{d[:4]}-{d[4:6]}-{d[6:]}"


def load_table(path: Optional[Path] = None) -> pd.DataFrame:
    """The table indexed by ticker; refused when a column is missing or a value is bad."""
    path = Path(path) if path is not None else latest_table()
    t = pd.read_csv(path, dtype={"ticker": str, "published_as_of": str})
    missing = [c for c in COLUMNS if c not in t.columns]
    if missing:
        raise CostTableError(f"{path}: missing columns {missing}")
    if t["ticker"].duplicated().any():
        raise CostTableError(f"{path}: a ticker appears twice")
    for col in ("spread_bp", "price"):
        v = pd.to_numeric(t[col], errors="coerce")
        if v.isna().any() or (v <= 0).any():
            raise CostTableError(
                f"{path}: {col} must be a positive number on every row"
            )
    if not set(t["spread_source"]) <= {"published", "model"}:
        raise CostTableError(f"{path}: spread_source is published or model")
    return t.set_index("ticker")


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def etf_costs(
    tickers: Sequence[str],
    *,
    capital: float,
    floor_bps: float,
    missing_bps: float,
    table: Optional[Path] = None,
) -> Tuple[Dict[str, float], Dict[str, Any]]:
    """One-way cost in bp per ticker, and what it was built from.

    ``capital`` is split equally over ``tickers`` for the order size the fees are read
    at. Returns ``(costs, info)``; ``info`` names the table (file, date, sha256), the order
    size, the floor, the tickers that paid ``missing_bps`` and how many sat on the floor.
    """
    path = Path(table) if table is not None else latest_table()
    t = load_table(path)
    tickers = list(tickers)
    if not tickers:
        raise CostTableError("no tickers")
    order_usd = float(capital) / len(tickers)
    known = [x for x in tickers if x in t.index]
    missing = [x for x in tickers if x not in t.index]
    costs: Dict[str, float] = {}
    n_floor = 0
    if known:
        rows = t.loc[known]
        measured = rows["spread_bp"].to_numpy(float) / 2.0 + commission_bp(
            rows["price"].to_numpy(float), order_usd
        )
        n_floor = int((measured < floor_bps).sum())
        for x, c in zip(known, np.maximum(measured, floor_bps)):
            costs[x] = round(float(c), 4)
    for x in missing:
        costs[x] = float(missing_bps)
    info = {
        "model": "etf_measured",
        "table": path.name,
        "table_date": table_date(path),
        "table_sha256": _sha256(path),
        "order_usd": round(order_usd, 2),
        "order_rule": (
            f"design capital {float(capital):,.0f} over the spec's {len(tickers)} "
            "instruments (G70's order size rule)"
        ),
        "floor_bps": float(floor_bps),
        "missing_bps": float(missing_bps),
        "n_on_floor": n_floor,
        "n_published": int((t.loc[known, "spread_source"] == "published").sum()),
        "n_model": int((t.loc[known, "spread_source"] == "model").sum()),
        "missing": missing,
    }
    return {x: costs[x] for x in tickers}, info


# ---------------------------------------------------------------------------
# Building a table from G70's outputs
# ---------------------------------------------------------------------------


def build_table(
    year_costs: Path, published: Path, as_of: str, out_dir: Optional[Path] = None
) -> Path:
    """Write ``etf_screen_costs_<as_of>.csv`` from G70's per-ETF-year table.

    Per ETF, the latest year's row: ``spread_bp`` is the spread G70 uses for the cost
    (the published median where the issuer publishes one, else the regression's spread,
    never below one tick), ``price`` that year's mean close (what the fees are read at).
    ``spread_source`` says which it is; ``published_as_of`` is the issuer's date.
    """
    y = pd.read_csv(year_costs)
    pub = pd.read_csv(published, dtype={"as_of": str})
    pub = pub[pub["status"] == "ok"].set_index("ticker")
    last = y.loc[y.groupby("ticker")["year"].idxmax()].set_index("ticker").sort_index()
    out = pd.DataFrame(
        {
            "spread_bp": last["spread_bp"].round(4),
            "spread_source": np.where(last.index.isin(pub.index), "published", "model"),
            "published_as_of": [
                pub["as_of"].get(t, "") if t in pub.index else "" for t in last.index
            ],
            "price": last["price"].round(4),
            "price_year": last["year"].astype(int),
        }
    )
    out.index.name = "ticker"
    d = (Path(out_dir) if out_dir is not None else TABLE_DIR) / (
        f"etf_screen_costs_{pd.Timestamp(as_of):%Y%m%d}.csv"
    )
    d.parent.mkdir(parents=True, exist_ok=True)
    out.reset_index().to_csv(d, index=False)
    load_table(d)  # what is written must load
    return d


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m alpha_research.backtests.costs.screen_costs"
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="write a dated table from G70's outputs")
    b.add_argument("--year-costs", required=True)
    b.add_argument("--published", required=True)
    b.add_argument("--as-of", required=True)
    s = sub.add_parser("show", help="the latest table's costs at an order size")
    s.add_argument(
        "--n", type=int, default=4, help="instruments the capital is split over"
    )
    s.add_argument("--floor", type=float, default=2.0)
    a = ap.parse_args(argv)
    if a.cmd == "build":
        print(build_table(Path(a.year_costs), Path(a.published), a.as_of))
        return 0
    from alpha_research.factory.config import load_factory_config

    t = load_table()
    costs, info = etf_costs(
        list(t.index),  # capital scaled so the order is design capital / n
        capital=load_factory_config().design_capital() * len(t) / a.n,
        floor_bps=a.floor,
        missing_bps=5.0,
    )
    v = pd.Series(costs)
    print(
        f"{info['table']}: {len(v)} ETFs at an order of {info['order_usd']:,.0f} USD; "
        f"median {v.median():.2f} bp, {info['n_on_floor']} on the {a.floor:g} bp floor"
    )
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())


__all__ = [
    "CostTableError",
    "TABLE_DIR",
    "build_table",
    "commission_bp",
    "etf_costs",
    "latest_table",
    "load_table",
    "table_date",
    "tables",
]
