# 2026-12-07: created by Claude (researcher event-flows, plan G70) — snapshot of the issuers'
# published 30-day median bid/ask spreads for the lake's ETFs (free fund pages), to check the
# OHLC spread estimators at today's level.
"""Fetch the issuers' published 30-day median bid/ask spreads for the lake ETFs.

Every US ETF issuer posts, each business day, the median of the NBBO spread over the
last 30 calendar days (sampled every 10 seconds, as a share of the NBBO midpoint;
SEC rule 6c-11). Three issuers' fund pages are read here, all free:

* iShares: the fund page's ``thirtyDayMedianBidAskSpread`` (rounded to 0.01%), page
  URLs from the iShares product screener;
* SPDR (State Street): the fund page's "30-Day Median Bid/Ask Spread" (0.01%), page
  URLs from the SSGA fund finder;
* Vanguard: the profile page's ``thirtyDayMedianBidAskSpread`` (0.001%).

Other issuers of lake ETFs are not read; their tickers are listed as ``not_fetched``.
The pages are untrusted text: only the numbers are parsed out, nothing else is kept.

    python alpha_research/research/themes/event-flows/g70_costs/issuer_spreads.py

writes ``issuer_spreads_<YYYYMMDD>.csv`` beside this file.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import re
import sys
import time
import urllib.request
from pathlib import Path
from typing import Dict, Optional, Tuple

import pandas as pd
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
UA = {"User-Agent": "Mozilla/5.0 (research script)"}
ISHARES_SCREENER = (
    "https://www.ishares.com/us/product-screener/product-screener-v3.1.jsn?dcrPath=/templatedata/"
    "config/product-screener-v3/data/en/us-ishares/ishares-product-screener-backend-config"
    "&siteEntryPassthrough=true"
)
SSGA_FINDER = (
    "https://www.ssga.com/bin/v1/ssmp/fund/fundfinder?country=us&language=en&role=intermediary"
    "&product=etfs&ui=fund-finder"
)
VANGUARD = "https://investor.vanguard.com/investment-products/etfs/profile/{t}"
PCT = r"(-?\d+(?:\.\d+)?)%"


def get(url: str) -> str:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=40) as r:  # noqa: S310 (fixed https hosts)
        return r.read().decode("utf-8", errors="replace")


def lake_tickers() -> list[str]:
    cfg = yaml.safe_load((ROOT / "config/universe/etf_lake.yaml").read_text())
    out: list[str] = []

    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            out.extend(str(t) for t in x)

    walk(cfg)
    return sorted(set(out))


def ishares_urls() -> Dict[str, str]:
    data = json.loads(get(ISHARES_SCREENER))
    return {
        v["localExchangeTicker"]: "https://www.ishares.com" + v["productPageUrl"]
        for v in data.values()
        if v.get("localExchangeTicker") and v.get("productPageUrl")
    }


def ssga_urls() -> Dict[str, str]:
    s = get(SSGA_FINDER)
    out = {}
    for m in re.finditer(r'"fundTicker"\s*:\s*"([A-Z]+)"', s):
        u = re.search(r'"fundUri"\s*:\s*"([^"]+)"', s[m.start() : m.start() + 3000])
        if u and m.group(1) not in out:
            out[m.group(1)] = "https://www.ssga.com" + u.group(1)
    return out


def parse_ishares(page: str) -> Tuple[Optional[float], Optional[str], Optional[float]]:
    s = html.unescape(page)
    m = re.search(
        r'"thirtyDayMedianBidAskSpread":\{[^{}]*?"formattedValue":"' + PCT + r'"[^{}]*?'
        r'"formattedAsOfDate":"([^"]+)"',
        s,
    )
    p = re.search(r'"closingPrice":\{[^{}]*?"formattedValue":"([\d.,]+)"', s)
    if not m:
        return None, None, None
    asof = dt.datetime.strptime(m.group(2), "%b %d, %Y").date().isoformat()
    return float(m.group(1)), asof, float(p.group(1).replace(",", "")) if p else None


def parse_ssga(page: str) -> Tuple[Optional[float], Optional[str], Optional[float]]:
    s = html.unescape(page)
    i = s.find("30-Day Median Bid/Ask Spread")
    if i < 0:
        return None, None, None
    text = re.sub(r"<[^>]+>", " ", s[i : i + 3000])
    m = re.search(r"NBBO.*?business day\.\s*" + PCT, text, flags=re.S)
    p = re.search(
        r"Closing Price.*?\$([\d,]+\.\d+)", re.sub(r"<[^>]+>", " ", s), flags=re.S
    )
    d = re.search(r'"asOfDate":"as of ([A-Z][a-z]{2} \d{2} \d{4})"', s)
    asof = (
        dt.datetime.strptime(d.group(1), "%b %d %Y").date().isoformat() if d else None
    )
    if not m:
        return None, asof, None
    return float(m.group(1)), asof, float(p.group(1).replace(",", "")) if p else None


def parse_vanguard(page: str) -> Tuple[Optional[float], Optional[str], Optional[float]]:
    s = html.unescape(page)
    m = re.search(r'"thirtyDayMedianBidAskSpread":"' + PCT + '"', s)
    p = re.search(r'"marketPrice":"\$([\d,]+\.\d+)"', s)
    d = re.search(r'"marketPriceAsOfDate":"(\d{2}/\d{2}/\d{4})"', s)
    asof = (
        dt.datetime.strptime(d.group(1), "%m/%d/%Y").date().isoformat() if d else None
    )
    if not m:
        return None, asof, None
    return float(m.group(1)), asof, float(p.group(1).replace(",", "")) if p else None


def main() -> int:
    tickers = lake_tickers()
    ish, ssga = ishares_urls(), ssga_urls()
    rows = []
    for t in tickers:
        if t in ish:
            issuer, url, parse = "iShares", ish[t], parse_ishares
        elif t in ssga:
            issuer, url, parse = "SPDR", ssga[t], parse_ssga
        elif t in ("VGK",):
            issuer, url, parse = (
                "Vanguard",
                VANGUARD.format(t=t.lower()),
                parse_vanguard,
            )
        else:
            rows.append({"ticker": t, "issuer": "other", "status": "not_fetched"})
            continue
        try:
            spread, asof, price = parse(get(url))
            status = "ok" if spread is not None else "no_value"
        except Exception as exc:  # network: keep the row, say why
            spread, asof, price, status = (
                None,
                None,
                None,
                f"error: {type(exc).__name__}",
            )
        rows.append(
            {
                "ticker": t,
                "issuer": issuer,
                "status": status,
                "median_spread_pct": spread,
                "as_of": asof,
                "closing_price": price,
                "url": url,
            }
        )
        print(t, issuer, status, spread, asof, price, flush=True)
        time.sleep(1.0)
    out = pd.DataFrame(rows)
    path = HERE / f"issuer_spreads_{dt.date.today():%Y%m%d}.csv"
    out.to_csv(path, index=False)
    print(
        f"wrote {path.name}: {int((out.status == 'ok').sum())} of {len(out)} with a value"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
