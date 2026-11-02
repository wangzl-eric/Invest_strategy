"""Strategy tags carried on IBKR orders (dashboard plan B1).

The execution runner stamps every order's IBKR ``orderRef`` with
``"<strategy_id>|<run_id>"``. IBKR returns it unchanged as ``orderReference`` in
the Flex Trades section, so each executed trade can be attributed to the strategy
that sent it. Trades with no parseable tag stay untagged (``strategy_id`` NULL) and
read as ``discretionary`` (B2), so every trade has exactly one strategy. NULL is kept
rather than written as ``discretionary`` so a later statement can still tag the
trade: only an explicit tag is ever protected from an import.
"""

from typing import Optional, Tuple

ORDER_REF_SEPARATOR = "|"

# Strategy of trades nobody tagged: placed by hand in TWS or before tagging existed
DISCRETIONARY = "discretionary"

# Where a trade's strategy comes from
SOURCE_ORDER_REF = "order_ref"  # the order carried it
SOURCE_MANUAL = "manual"  # tagged by hand (B2)
SOURCE_DEFAULT = "default"  # untagged, reads as discretionary


def validate_strategy_id(strategy_id: Optional[str]) -> str:
    """``strategy_id`` stripped; ValueError if it is blank or breaks the tag format."""
    cleaned = (strategy_id or "").strip()
    if not cleaned:
        raise ValueError("strategy_id must not be blank")
    if ORDER_REF_SEPARATOR in cleaned:
        raise ValueError(f"strategy_id must not contain {ORDER_REF_SEPARATOR!r}")
    return cleaned


def effective_strategy(strategy_id: Optional[str]) -> str:
    """The strategy a trade belongs to: its tag, else ``discretionary``."""
    return strategy_id or DISCRETIONARY


def strategy_source(strategy_id: Optional[str], order_ref: Optional[str]) -> str:
    """Where a stored ``strategy_id`` came from, given the trade's order reference."""
    if not strategy_id:
        return SOURCE_DEFAULT
    if parse_order_ref(order_ref)[0] == strategy_id:
        return SOURCE_ORDER_REF
    return SOURCE_MANUAL


def format_order_ref(strategy_id: str, run_id: str = "") -> str:
    """The IBKR ``orderRef`` for an order sent by ``strategy_id`` in run ``run_id``."""
    strategy_id = (strategy_id or "").strip()
    run_id = (run_id or "").strip()
    if not strategy_id:
        raise ValueError("strategy_id is required for an order tag")
    if ORDER_REF_SEPARATOR in strategy_id or ORDER_REF_SEPARATOR in run_id:
        raise ValueError(
            f"strategy_id and run_id must not contain {ORDER_REF_SEPARATOR!r}"
        )
    return f"{strategy_id}{ORDER_REF_SEPARATOR}{run_id}"


def parse_order_ref(order_ref: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    """``(strategy_id, run_id)`` from an IBKR order reference; ``(None, None)`` if untagged.

    A reference without the separator (e.g. typed by hand in TWS) is read as a bare
    strategy id with no run. Blank values, and the ``"nan"`` a CSV reader produces
    for an empty cell, count as untagged.
    """
    ref = (order_ref or "").strip()
    if not ref or ref.lower() == "nan":
        return None, None
    strategy_id, _, run_id = ref.partition(ORDER_REF_SEPARATOR)
    strategy_id = strategy_id.strip()
    if not strategy_id:
        return None, None
    return strategy_id, (run_id.strip() or None)
