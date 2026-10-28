"""Strategy tags carried on IBKR orders (dashboard plan B1).

The execution runner stamps every order's IBKR ``orderRef`` with
``"<strategy_id>|<run_id>"``. IBKR returns it unchanged as ``orderReference`` in
the Flex Trades section, so each executed trade can be attributed to the strategy
that sent it. Trades with no parseable tag stay untagged (``strategy_id`` NULL);
manual tagging (B2) assigns those.
"""

from typing import Optional, Tuple

ORDER_REF_SEPARATOR = "|"

# Strategy of trades nobody tagged: placed by hand in TWS or before tagging existed
DISCRETIONARY = "discretionary"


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
