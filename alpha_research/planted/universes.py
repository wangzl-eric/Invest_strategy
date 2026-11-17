"""The three universes the harness simulates (UP-8), and the lake ETF each one is fitted to.

* ``track_a`` — the 18 Track A ETFs (the ``tsmom_12_1_track_a`` spec's universe);
* ``equity12`` — the 12 core equity ETFs (the ``bab_equity_xs_idea008`` spec's universe);
* ``theme104`` — the theme pool of the core rule version 2 (UP-5, DX38). Once
  ``scripts/select_core_etfs.py`` has written a version-2 ``config/universe/core_etfs.yaml``,
  its tickers are used. Until then a placeholder of the same size (104) is built from the
  rule's buckets: the 28 frozen picks, then the first candidate of each further bucket in
  rule order. Only the size and the asset-class mix matter to the harness.

Every theme is simulated from a **proxy** ETF in the verified lake: its own history when it
is in the lake, else the lake ETF closest to its asset class (``PROXY``), scaled by a
volatility multiplier (``VOL_MULT``, a rough prior: a single theme is less diversified than
a sector fund) and tied to the proxy with a within-proxy correlation (``WITHIN_CORR``). The
proxy table is an approximation, stated as such in the report; it does not use returns.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import yaml

from core.paths import repo_root

TRACK_A = [
    "SPY", "IWM", "EFA", "EEM", "EWJ", "SHY", "IEF", "TLT", "TIP",
    "LQD", "HYG", "EMB", "GLD", "SLV", "DBO", "CPER", "DBA", "GSG",
]  # fmt: skip
EQUITY12 = [
    "SPY", "IWM", "IWD", "IWN", "IWO", "QUAL", "USMV", "EFA", "VGK", "EWJ", "EEM", "INDA",
]  # fmt: skip
THEME_POOL_SIZE = 104

#: Every ETF of the verified lake (config/universe/etf_lake.yaml) that a fit may read.
LAKE = set(TRACK_A + EQUITY12) | {
    "IEI", "ZROZ", "USO", "USL", "UNG", "CORN", "SOYB", "WEAT", "IAU", "BNO",
    "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY",
}  # fmt: skip

#: bucket -> lake proxy, for themes whose own ETF is not in the lake.
PROXY: Dict[str, str] = {
    # US equity themes -> sector SPDRs / SPY
    "tech": "XLK", "semiconductors": "XLK", "software": "XLK", "internet": "XLK",
    "cybersecurity": "XLK", "cloud": "XLK", "robotics_ai": "XLK", "communication": "XLK",
    "financials": "XLF", "banks": "XLF", "regional_banks": "XLF", "insurance": "XLF",
    "energy": "XLE", "oil_gas_ep": "XLE", "oil_services": "XLE", "midstream_mlp": "XLE",
    "uranium_nuclear": "XLE",
    "health_care": "XLV", "biotech": "XLV", "pharma": "XLV", "medical_devices": "XLV",
    "industrials": "XLI", "aerospace_defense": "XLI", "transports": "XLI",
    "infrastructure": "XLI",
    "consumer_discretionary": "XLY", "homebuilders": "XLY", "retail": "XLY",
    "consumer_staples": "XLP", "agribusiness": "XLP",
    "utilities": "XLU", "water": "XLU", "clean_energy": "XLU",
    "materials": "XLB", "metals_mining": "XLB", "steel": "XLB", "lithium_battery": "XLB",
    "copper_miners": "XLB", "real_estate": "XLY",
    "gold_miners": "GLD", "junior_gold_miners": "GLD", "silver_miners": "SLV",
    "us_momentum": "SPY", "us_dividend": "SPY", "us_midcap": "SPY", "us_equal_weight": "SPY",
    # country / region equity
    "china": "EEM", "china_internet": "EEM", "taiwan": "EEM", "korea": "EEM", "brazil": "EEM",
    "mexico": "EEM", "south_africa": "EEM", "latin_america": "EEM", "asia_ex_japan": "EEM",
    "vietnam": "EEM", "turkey": "EEM", "saudi_arabia": "EEM", "indonesia": "EEM",
    "canada": "EFA", "australia": "EFA", "hong_kong": "EFA", "singapore": "EFA",
    "uk": "VGK", "germany": "VGK", "france": "VGK", "switzerland": "VGK", "italy": "VGK",
    "spain": "VGK",
    # bonds
    "intl_treasury": "IEF", "mbs": "IEF", "munis": "IEF", "us_aggregate": "IEF",
    "floating_rate": "SHY", "em_local_debt": "EMB", "bank_loans": "HYG",
    "convertibles": "HYG", "preferreds": "HYG",
    # commodities
    "platinum": "SLV", "palladium": "SLV", "base_metals": "CPER", "energy_basket": "DBO",
}  # fmt: skip

#: Volatility of a theme relative to its proxy (rough priors; 1.0 when the ETF is its own proxy).
VOL_MULT: Dict[str, float] = {
    "semiconductors": 1.45, "software": 1.25, "internet": 1.35, "cybersecurity": 1.3,
    "cloud": 1.35, "robotics_ai": 1.25, "banks": 1.2, "regional_banks": 1.35,
    "oil_gas_ep": 1.45, "oil_services": 1.6, "midstream_mlp": 1.2, "uranium_nuclear": 1.5,
    "biotech": 1.6, "pharma": 1.15, "homebuilders": 1.5, "retail": 1.2,
    "metals_mining": 1.4, "steel": 1.5, "lithium_battery": 1.5, "copper_miners": 1.7,
    "gold_miners": 2.0, "junior_gold_miners": 2.4, "silver_miners": 1.4, "clean_energy": 1.8,
    "china_internet": 1.7, "turkey": 1.8, "brazil": 1.5, "south_africa": 1.4, "vietnam": 1.3,
    "korea": 1.2, "taiwan": 1.1, "saudi_arabia": 1.0, "mbs": 0.6, "munis": 0.6,
    "intl_treasury": 1.0, "floating_rate": 0.3, "bank_loans": 0.9, "convertibles": 1.6,
    "preferreds": 1.1, "us_aggregate": 0.65, "platinum": 0.9, "palladium": 1.2,
    "us_midcap": 1.1, "us_dividend": 0.9, "us_momentum": 1.05,
}  # fmt: skip
DEFAULT_THEME_VOL_MULT = 1.15
WITHIN_CORR = 0.75  # correlation of a theme with its proxy's common part


@dataclass(frozen=True)
class Member:
    """One simulated instrument: its name, the lake ETF it is fitted to and how."""

    ticker: str  # the real ticker the slot stands for (simulated as SIM_<ticker>)
    proxy: str  # lake ETF whose fitted moments drive it
    vol_mult: float = 1.0
    own: bool = True  # True: the ticker is its own proxy (in the lake)
    bucket: Optional[str] = None


def _rule_buckets() -> Tuple[Dict[str, List[str]], Dict[str, str]]:
    rule = yaml.safe_load((repo_root() / "config/universe/core_rule.yaml").read_text())
    return {k: list(v) for k, v in rule["buckets"].items()}, dict(
        rule.get("frozen_picks") or {}
    )


def _v2_selection() -> Optional[Dict[str, str]]:
    """ticker -> bucket from a version-2 core_etfs.yaml, else None (not generated yet)."""
    path = repo_root() / "config/universe/core_etfs.yaml"
    data = yaml.safe_load(path.read_text())
    if int(data.get("version", 1)) < 2:
        return None
    return {e["ticker"]: e.get("bucket") for e in data.get("etfs", [])}


def theme_members(size: int = THEME_POOL_SIZE) -> List[Member]:
    buckets, frozen = _rule_buckets()
    picks = _v2_selection()
    if picks is None:  # placeholder until UP-5's selection lands
        order = list(frozen) + [b for b in buckets if b not in frozen]
        picks = {}
        for b in order[:size]:
            picks[frozen.get(b, buckets[b][0])] = b
    out = []
    for ticker, bucket in picks.items():
        if ticker in LAKE:
            out.append(Member(ticker, ticker, 1.0, True, bucket))
            continue
        proxy = PROXY.get(bucket or "")
        if proxy is None:  # a bucket the table does not know: equity default
            proxy = "SPY"
        mult = VOL_MULT.get(bucket or "", DEFAULT_THEME_VOL_MULT)
        out.append(Member(ticker, proxy, mult, False, bucket))
    return out


def members(universe: str) -> List[Member]:
    if universe == "track_a":
        return [Member(t, t) for t in TRACK_A]
    if universe == "equity12":
        return [Member(t, t) for t in EQUITY12]
    if universe == "theme104":
        return theme_members()
    raise KeyError(f"unknown universe '{universe}' (track_a | equity12 | theme104)")


UNIVERSES = ("track_a", "equity12", "theme104")


def fit_tickers() -> List[str]:
    """Every lake ETF any universe needs a fit for."""
    need = set()
    for u in UNIVERSES:
        need |= {m.proxy for m in members(u)}
    return sorted(need)


__all__ = [
    "EQUITY12",
    "LAKE",
    "Member",
    "TRACK_A",
    "UNIVERSES",
    "fit_tickers",
    "members",
    "theme_members",
]
