"""Instrument layer: contract details by IBKR conid and multiplier-aware valuation.

Valuation conventions (owner decisions, dashboard plan A4, 2026-10-18), in the
instrument's own currency (convert with core.fx afterwards):

* **market value** = qty x price x multiplier — what the position is quoted at
  (for futures that is the notional, which is also what IBKR reports);
* **NAV value** — what the position contributes to account NAV, used for totals and
  allocation: the market value, except **futures** (FUT), which are margined, not
  owned, and contribute only their unrealized P&L;
* **exposure** = economic notional: qty x price x multiplier for stocks/ETFs and
  futures; for options (OPT, FOP) qty x multiplier x *underlying* price (not
  delta-adjusted yet) — None when the underlying price is unknown.

A missing multiplier is 1 for cash-like and stock categories; for derivatives it is
unknown (None) rather than guessed.
"""

from datetime import datetime
from typing import Dict, Iterable, Optional

from core.models import Instrument

FUTURES = {"FUT"}
OPTIONS = {"OPT", "FOP", "FSFOP", "WAR"}
UNIT_MULTIPLIER = {
    "STK",
    "ETF",
    "CASH",
    "FUND",
    "BOND",
    "BILL",
    "CFD",
    "CMDTY",
    "CRYPTO",
}


def effective_multiplier(asset_category: Optional[str], multiplier) -> Optional[float]:
    """The multiplier to value with: the stated one, 1 for unit categories, else None."""
    try:
        m = float(multiplier) if multiplier not in (None, "") else 0.0
    except (TypeError, ValueError):
        m = 0.0
    if m > 0:
        return m
    if (asset_category or "STK").upper() in UNIT_MULTIPLIER:
        return 1.0
    return None


def position_values(
    quantity,
    price,
    asset_category: Optional[str],
    multiplier=None,
    unrealized_pnl=None,
    underlying_price=None,
) -> Dict[str, Optional[float]]:
    """market_value / nav_value / exposure (instrument currency) for one position."""
    cat = (asset_category or "STK").upper()
    mult = effective_multiplier(cat, multiplier)
    out = {
        "multiplier": mult,
        "market_value": None,
        "nav_value": None,
        "exposure": None,
    }
    if quantity is None or mult is None:
        return out
    qty = float(quantity)
    if price is not None:
        out["market_value"] = qty * float(price) * mult
    if cat in FUTURES:
        out["nav_value"] = float(unrealized_pnl) if unrealized_pnl is not None else None
        out["exposure"] = out["market_value"]
    elif cat in OPTIONS:
        out["nav_value"] = out["market_value"]
        if underlying_price is not None:
            out["exposure"] = qty * mult * float(underlying_price)
    else:
        out["nav_value"] = out["market_value"]
        out["exposure"] = out["market_value"]
    return out


_FIELDS = (
    "symbol",
    "description",
    "asset_category",
    "currency",
    "multiplier",
    "underlying_conid",
    "underlying_symbol",
    "strike",
    "expiry",
    "put_call",
    "listing_exchange",
    "isin",
)


def upsert_instruments(db, rows: Iterable, source: str = "flex") -> Dict[str, int]:
    """Insert or update instruments by conid from objects with the ``_FIELDS`` attrs.

    Flex rows always win (insert or update). TWS rows only insert contracts that
    are not stored yet and never overwrite a Flex row.
    """
    stats = {"inserted": 0, "updated": 0}
    seen = set()
    for row in rows:
        conid = str(getattr(row, "conid", "") or "")
        if not conid or conid in seen:
            continue
        seen.add(conid)
        values = {f: getattr(row, f, None) for f in _FIELDS}
        values = {k: v for k, v in values.items() if v not in (None, "")}
        existing = db.query(Instrument).filter(Instrument.conid == conid).first()
        if existing is None:
            db.add(Instrument(conid=conid, source=source, **values))
            stats["inserted"] += 1
        elif source == "flex":
            for key, value in values.items():
                setattr(existing, key, value)
            existing.source = "flex"
            existing.updated_at = datetime.utcnow()
            stats["updated"] += 1
    db.flush()
    return stats


def instruments_by_conid(db, conids: Iterable[str]) -> Dict[str, Instrument]:
    conids = [c for c in set(conids) if c]
    if not conids:
        return {}
    return {
        i.conid: i
        for i in db.query(Instrument).filter(Instrument.conid.in_(conids)).all()
    }
