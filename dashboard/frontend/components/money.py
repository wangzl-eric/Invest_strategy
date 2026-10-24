"""Money formatting with an explicit currency (no hard-coded "$").

Every amount on screen is labelled with its currency: ``HK$ 1,234.56``, ``US$ 158.21``;
other currencies fall back to their ISO code (``EUR 12.00``).
"""

from typing import Optional

DISPLAY_CURRENCIES = ("HKD", "USD")
DEFAULT_DISPLAY_CURRENCY = "HKD"

_SYMBOLS = {"HKD": "HK$", "USD": "US$"}


def currency_symbol(ccy: Optional[str]) -> str:
    """``HK$`` / ``US$`` for the display currencies, else the ISO code itself."""
    if not ccy:
        return ""
    return _SYMBOLS.get(ccy.upper(), ccy.upper())


def fmt_money(
    value, ccy: Optional[str], decimals: int = 2, signed: bool = False
) -> str:
    """``HK$ 1,234.56`` (``-HK$ 12.00`` for negatives); ``N/A`` when missing."""
    if value is None:
        return "N/A"
    try:
        value = float(value)
    except (TypeError, ValueError):
        return "N/A"
    if value != value:  # NaN
        return "N/A"
    sign = "-" if value < 0 else ("+" if signed and value > 0 else "")
    symbol = currency_symbol(ccy)
    body = f"{abs(value):,.{decimals}f}"
    return f"{sign}{symbol} {body}" if symbol else f"{sign}{body}"
