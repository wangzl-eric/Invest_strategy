"""Analyst consensus from Yahoo Finance: today's revenue and EPS estimates for one company (DATA-5).

Source: the ``earningsTrend`` module of Yahoo's quote summary, read through ``yfinance`` (unofficial, free, no key;
personal research use only). It gives today's consensus and nothing older, so history exists only from the day a
snapshot is first stored.

One request returns three versions of the module:

- ``earningsTrend``: Yahoo's headline version. Its EPS basis differs by company (``defaultMethodology``): GAAP for
  some (GOOGL, AMZN, META), adjusted for most. It also carries the revenue estimates;
- ``earningsTrendGaap`` and ``earningsTrendNonGaap``: the same EPS tables on each basis, for every company.

Both bases are kept, as ``eps_gaap_*`` and ``eps_norm_*``, because the headline basis is not comparable across
companies and a basis not stored today cannot be recovered. ``default_basis`` records Yahoo's choice on the day.

Periods are ``0q``, ``+1q``, ``0y``, ``+1y``. **Follow a forecast through time by ``period_end``, never by the
label**: Yahoo moves the labels some days or weeks after a company reports (on 2026-12-19 AVGO's ``0q`` was still the
quarter it had reported on 2026-12-09), so one label covers two different quarters over time.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

URL = "https://query2.finance.yahoo.com/v10/finance/quoteSummary/{ticker}"
MODULES = ("earningsTrend", "earningsTrendGaap", "earningsTrendNonGaap")
PERIODS = ("0q", "+1q", "0y", "+1y")
BASIS = {"gaap": "gaap", "nongaap": "norm"}  # Yahoo's name -> ours

_EPS_ESTIMATE = {
    "avg": "avg",
    "low": "low",
    "high": "high",
    "yearAgoEps": "year_ago",
    "numberOfAnalysts": "analysts",
    "growth": "growth",
}
_REVENUE = {
    "avg": "avg",
    "low": "low",
    "high": "high",
    "yearAgoRevenue": "year_ago",
    "numberOfAnalysts": "analysts",
    "growth": "growth",
}
_TREND = {
    "current": "trend_current",
    "7daysAgo": "trend_7d_ago",
    "30daysAgo": "trend_30d_ago",
    "60daysAgo": "trend_60d_ago",
    "90daysAgo": "trend_90d_ago",
}
_REVISIONS = {
    "upLast7days": "up_7d",
    "upLast30days": "up_30d",
    "downLast7Days": "down_7d",
    "downLast30days": "down_30d",
}
#: (module, block, currency key, prefix of our field name, Yahoo name -> our name)
BLOCKS = [("earningsTrend", "revenueEstimate", "revenueCurrency", "revenue", _REVENUE)]
for _module, _prefix in (
    ("earningsTrendGaap", "eps_gaap"),
    ("earningsTrendNonGaap", "eps_norm"),
):
    BLOCKS += [
        (_module, "earningsEstimate", "earningsCurrency", _prefix, _EPS_ESTIMATE),
        (_module, "epsTrend", "epsTrendCurrency", _prefix, _TREND),
        (_module, "epsRevisions", "epsRevisionsCurrency", _prefix, _REVISIONS),
    ]
#: Yahoo's fields never filled for any company in the P0 test (2026-12-19), so not kept in the clean rows.
NOT_KEPT = ("downLast90days",)
FIELDS = tuple(
    f"{prefix}_{name}" for _, _, _, prefix, names in BLOCKS for name in names.values()
)
#: fields that are counts or ratios, not money
UNITLESS = tuple(
    f for f in FIELDS if f.endswith(("_analysts", "_growth", "_7d", "_30d"))
)
ROWS_PER_TICKER = len(FIELDS) * len(PERIODS)
COLUMNS = (
    "as_of",
    "fetched_at",
    "ticker",
    "period",
    "period_end",
    "field",
    "value",
    "currency",
    "default_basis",
)
KEY = ["as_of", "ticker", "period", "field"]


class NoEstimates(RuntimeError):
    """Yahoo does not know the symbol (HTTP 404): retrying the same day will not help."""


def fetch(ticker: str) -> dict[str, Any]:
    """One company's three modules, as received. Raises on any failure; never returns an empty answer."""
    from yfinance.data import YfData  # holds Yahoo's cookie and crumb for the process

    params = {
        "modules": ",".join(MODULES),
        "corsDomain": "finance.yahoo.com",
        "formatted": "false",
        "symbol": ticker,
    }
    try:
        body = YfData().get_raw_json(URL.format(ticker=ticker), params=params)
    except Exception as e:
        if getattr(getattr(e, "response", None), "status_code", None) == 404:
            raise NoEstimates(f"Yahoo has no estimates for {ticker} (404)") from e
        raise
    result = (body.get("quoteSummary") or {}).get("result") or []
    if not result or not set(MODULES) <= set(result[0]):
        got = sorted(result[0]) if result else []
        raise ValueError(f"{ticker}: expected modules {MODULES}, got {got}")
    return {m: result[0][m] for m in MODULES}


def parse(
    ticker: str,
    modules: dict[str, Any],
    *,
    as_of: pd.Timestamp,
    fetched_at: pd.Timestamp,
) -> pd.DataFrame:
    """One row per period and field. A field Yahoo leaves empty keeps its row with a null value.

    Raises if a period is absent or a block is not there: a changed format must show up as a failure, not as nulls.
    """
    default = modules["earningsTrend"].get("defaultMethodology")
    if default not in BASIS:
        raise ValueError(f"{ticker}: unknown default EPS basis {default!r}")
    rows = []
    for module, block, currency_key, prefix, names in BLOCKS:
        items = {x["period"]: x for x in modules[module]["trend"]}
        for period in PERIODS:
            if period not in items or block not in items[period]:
                raise ValueError(f"{ticker}: {module}.{block} has no {period}")
            data = items[period][block]
            for theirs, ours in names.items():
                if theirs not in data:
                    raise ValueError(f"{ticker}: {module}.{block} has no {theirs}")
                field = f"{prefix}_{ours}"
                rows.append(
                    {
                        "period": period,
                        "period_end": items[period].get("endDate"),
                        "field": field,
                        "value": (data[theirs] or {}).get("raw"),
                        "currency": None
                        if field in UNITLESS
                        else data.get(currency_key),
                    }
                )
    out = pd.DataFrame(rows)
    out["period_end"] = pd.to_datetime(out["period_end"])
    out["value"] = pd.to_numeric(out["value"]).astype(float)
    out["as_of"] = pd.Timestamp(as_of)
    out["fetched_at"] = pd.Timestamp(fetched_at)
    out["ticker"] = ticker
    out["default_basis"] = BASIS[default]
    return out[list(COLUMNS)]


__all__ = [
    "COLUMNS",
    "FIELDS",
    "KEY",
    "MODULES",
    "NoEstimates",
    "PERIODS",
    "ROWS_PER_TICKER",
    "fetch",
    "parse",
]
