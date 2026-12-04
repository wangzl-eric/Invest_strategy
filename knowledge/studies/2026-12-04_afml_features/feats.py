"""G52 data, features and event tables (plan.md s.1-s.3). Reuses G49's walk.py; no shared module is changed."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "2026-12-04_afml_walkthrough"))

import walk  # noqa: E402

CLOCK_TRAIN = "2021-12-31"
D_FFD = 0.4  # G49 data/counts.json, chosen on data to 2021-12-31
FRED = {
    "vix": "VIXCLS",
    "curve": "T10Y2Y",
    "baa": "BAA10Y",
    "usd": "DTWEXBGS",
}
FAMILIES = {
    "a": ["vix", "dvix", "curve", "baa", "dbaa"],  # HY and IG OAS: blocked by FRED-KI-1
    "b": ["vsurp", "amihud", "cs_spread"],
    "c1": ["rank21", "beta63", "corr63"],
    "c2": ["breadth", "dispersion"],
}
USD = ["dusd"]
MAIN = [f for v in FAMILIES.values() for f in v]
PRIMARIES = ("trend", "reversion", "tsmom", "vbreak")
HORIZON = {"trend": 21, "reversion": 5, "tsmom": 21, "vbreak": 21}


def g49_features(primary: str) -> list:
    return walk.FEATURES["reversion" if primary == "reversion" else "trend"]


def load(clock: str = CLOCK_TRAIN) -> dict:
    """Panel and macro series cut at ``clock`` by the loader; nothing later enters memory."""
    from alpha_research.signals.bundle import load_bundle
    from alpha_research.signals.spec import SignalInput

    tickers = walk.core_tickers()
    b = load_bundle(
        [
            SignalInput(kind="etf_bars", ids=tickers),
            SignalInput(kind="fred", ids=["DTB3", *FRED.values()]),
        ],
        research_clock=clock,
    )
    tr = b.etf("tr_index")[tickers].sort_index().dropna(how="all")
    raw = {
        k: b.etf(k)[tickers].reindex(tr.index)
        for k in ("close", "high", "low", "volume")
    }
    for day in walk.CPER_BAD:
        i = tr.index.get_loc(pd.Timestamp(day))
        j = tr.columns.get_loc("CPER")
        tr.iloc[i, j] = tr["CPER"].iloc[i - 1]
        raw["close"].iloc[i, j] = raw["close"]["CPER"].iloc[i - 1]
        for k in ("high", "low", "volume"):
            raw[k].iloc[i, j] = np.nan
    tr = tr.ffill().where(tr.bfill().notna())
    raw["close"] = raw["close"].ffill().where(tr.notna())
    macro = b.macro()
    assert max(tr.index.max(), macro.index.max()) <= pd.Timestamp(clock)
    union = tr.index.union(macro.index)
    aligned = macro.reindex(union).ffill().reindex(tr.index)
    return {
        "tr": tr,
        **raw,
        "macro": aligned,
        "macro_raw": macro,
        "rf": walk.risk_free(aligned["DTB3"]),
    }


# core_etfs.yaml holds one ETF per bucket (theme), so "peers" are these asset classes (plan.md s.12)
CLASSES = {
    "us_style": "us_equity_large us_equity_small us_quality us_min_vol us_value us_small_value us_growth "
    "us_momentum us_dividend us_midcap us_equal_weight",
    "us_industry": "tech financials energy health_care industrials consumer_discretionary consumer_staples "
    "utilities materials real_estate communication semiconductors software internet cybersecurity cloud "
    "robotics_ai banks regional_banks insurance biotech medical_devices homebuilders retail "
    "aerospace_defense transports oil_gas_ep oil_services midstream_mlp gold_miners junior_gold_miners "
    "silver_miners copper_miners metals_mining uranium_nuclear clean_energy lithium_battery "
    "infrastructure agribusiness",
    "country": "dev_ex_us_equity em_equity japan_equity europe_equity india_equity china taiwan korea "
    "brazil mexico canada uk germany france switzerland australia hong_kong south_africa singapore italy "
    "spain latin_america asia_ex_japan vietnam saudi_arabia indonesia china_internet",
    "bond": "ust_short ust_belly ust_intermediate ust_long ust_strips tips ig_credit hy_credit em_debt_usd "
    "em_local_debt mbs munis floating_rate bank_loans convertibles preferreds us_aggregate",
    "commodity": "gold silver crude_oil copper agriculture broad_commodity natural_gas wheat platinum "
    "palladium",
}


def peer_classes() -> dict:
    path = HERE.parents[2] / "config" / "universe" / "core_etfs.yaml"
    doc = yaml.safe_load(path.read_text())
    cls = {b: name for name, names in CLASSES.items() for b in names.split()}
    return {e["ticker"]: cls[e["bucket"]] for e in doc["etfs"] if e["role"] == "core"}


def coverage(data: dict) -> dict:
    out = {}
    for key, sid in FRED.items():
        s = data["macro_raw"][sid].dropna()
        gaps = s.index.to_series().diff().dt.days
        out[sid] = {
            "first": str(s.index.min().date()),
            "last": str(s.index.max().date()),
            "n": int(len(s)),
            "max_gap_days": int(gaps.max()),
        }
    return out


def date_features(data: dict) -> pd.DataFrame:
    """One row per session (plan s.2 a, a$, c2)."""
    tr, m = data["tr"], data["macro"]
    out = pd.DataFrame(index=tr.index)
    for key in ("vix", "baa"):
        level = np.log(m[FRED[key]].where(m[FRED[key]] > 0))
        out[key] = level
        out["d" + key] = level - level.shift(21)
    out["curve"] = m[FRED["curve"]]
    usd = np.log(m[FRED["usd"]])
    out["dusd"] = usd - usd.shift(21)
    sma = tr.rolling(200, min_periods=200).mean()
    above = (tr > sma).where(sma.notna() & tr.notna())
    out["breadth"] = above.astype(float).mean(axis=1)
    r21 = np.log(tr / tr.shift(21))
    out["dispersion"] = np.log(r21.std(axis=1).where(r21.count(axis=1) >= 10))
    return out


def corwin_schultz(high: pd.Series, low: pd.Series, close: pd.Series) -> pd.Series:
    prev = close.shift(1)
    up = (low - prev).clip(lower=0).fillna(0)
    down = (prev - high).clip(lower=0).fillna(0)
    h, lo = high - up + down, low - up + down
    h1, l1 = high.shift(1), low.shift(1)
    beta = np.log(h1 / l1) ** 2 + np.log(h / lo) ** 2
    gamma = np.log(np.maximum(h, h1) / np.minimum(lo, l1)) ** 2
    k = 3 - 2 * np.sqrt(2)
    alpha = (np.sqrt(2 * beta) - np.sqrt(beta)) / k - np.sqrt(gamma / k)
    return (2 * np.expm1(alpha) / (1 + np.exp(alpha))).clip(lower=0)


def z252(x: pd.Series) -> pd.Series:
    roll = x.rolling(252, min_periods=200)
    return ((x - roll.mean()) / roll.std().where(roll.std() > 0)).clip(-10, 10)


def etf_features(data: dict) -> dict:
    """date x ticker frames (plan s.2 b, c1)."""
    tr = data["tr"]
    out = {
        k: pd.DataFrame(np.nan, index=tr.index, columns=tr.columns)
        for k in FAMILIES["b"] + FAMILIES["c1"]
    }
    spy = np.log(tr["SPY"]).diff()
    for t in tr.columns:
        s = tr[t].dropna()
        high, low, close, vol = (
            data[k][t].reindex(s.index) for k in ("high", "low", "close", "volume")
        )
        vol = vol.where(vol > 0)
        out["vsurp"].loc[s.index, t] = np.log(
            vol / vol.rolling(20, min_periods=15).mean()
        )
        illiq = (
            (s.pct_change().abs() / (close * vol)).rolling(20, min_periods=15).mean()
        )
        out["amihud"].loc[s.index, t] = z252(np.log(illiq.where(illiq > 0)))
        high, low = high.where((high >= low) & (low > 0)), low.where(
            (high >= low) & (low > 0)
        )
        cs = corwin_schultz(high, low, close).rolling(20, min_periods=15).mean()
        out["cs_spread"].loc[s.index, t] = z252(cs)
        r = np.log(s).diff()
        m = spy.reindex(s.index)
        out["beta63"].loc[s.index, t] = r.rolling(63).cov(m) / m.rolling(63).var()
        out["corr63"].loc[s.index, t] = r.rolling(63).corr(m)
    r21 = np.log(tr / tr.shift(21))
    groups = pd.Series(peer_classes()).reindex(tr.columns)
    assert groups.notna().all()
    for _, names in groups.groupby(groups):
        cols = list(names.index)
        block = r21[cols]
        n = block.count(axis=1)
        rank = (block.rank(axis=1) - 1).div((n - 1).where(n > 1), axis=0) - 0.5
        out["rank21"][cols] = rank.where(n > 1, 0.0).where(block.notna())
    return out


def new_side(primary: str, s: pd.Series, st: pd.DataFrame, rf: pd.Series) -> pd.Series:
    if primary == "tsmom":
        cash = np.log1p(rf.reindex(s.index).fillna(0)).cumsum()
        excess = (s / s.shift(252) - 1) - np.expm1(cash - cash.shift(252))
        return np.sign(excess)
    if primary == "vbreak":
        z = np.log(s / s.shift(55)) / (st["sigma"] * np.sqrt(55))
        return pd.Series(
            np.where(z > 1, 1.0, np.where(z < -1, -1.0, np.nan)), index=s.index
        )
    return st["trend_side" if primary == "trend" else "rev_side"]


def trend_set_events(data: dict, primary: str) -> pd.DataFrame:
    """Events with the trend feature set for a new primary (same construction as walk.build_events)."""
    cal = data["tr"].index
    rows = []
    for k, ticker in enumerate(data["tr"].columns):
        s = data["tr"][ticker].dropna()
        st = walk.series_state(s, D_FFD)
        ok = st[walk.ELIGIBLE_COLS].notna().all(axis=1) & np.isfinite(
            st[walk.ELIGIBLE_COLS]
        ).all(axis=1)
        pos, direction, size = walk.cusum_events(
            st["r"].to_numpy(), st["sigma"].to_numpy()
        )
        side = new_side(primary, s, st, data["rf"]).to_numpy(float)[pos]
        m = ok.to_numpy()[pos] & np.isfinite(side) & (side != 0)
        if not m.any():
            continue
        ev, sd, dr, mg = st.iloc[pos[m]], side[m], direction[m], size[m]
        f = pd.DataFrame(
            {
                "ticker": ticker,
                "col": k,
                "t0": ev.index,
                "p0": cal.get_indexer(ev.index),
                "side": sd.astype(int),
                "trend_age": ev["trend_age"].to_numpy(),
                "stretch": sd * ev["stretch_u"].to_numpy(),
                "mom21": sd * ev["mom21_u"].to_numpy(),
                "vol": ev["vol"].to_numpy(),
                "vol_chg": ev["vol_chg"].to_numpy(),
                "event_move": sd * dr * mg,
                "fracdiff": sd * ev["fd_z"].to_numpy(),
            }
        )
        lab = walk.side_labels(s, st["sigma"], ev.index, sd, HORIZON[primary])
        f["t1"] = lab["t1"].to_numpy()
        f["p1"] = cal.get_indexer(pd.DatetimeIndex(lab["t1"]))
        for c in ("barrier", "ret", "meta", "censored"):
            f[c] = lab[c].to_numpy()
        rows.append(f)
    return pd.concat(rows, ignore_index=True).sort_values(
        ["p0", "col"], ignore_index=True
    )


def build(data: dict, primaries=PRIMARIES) -> dict:
    """Event tables per primary with every family column attached; censored (unlabelled) events dropped."""
    base = walk.build_events(data, D_FFD)["events"]
    dates, panels = date_features(data), etf_features(data)
    out = {}
    for p in primaries:
        ev = base[p] if p in base else trend_set_events(data, p)
        ev = ev[~ev["censored"].astype(bool)].copy()
        i, j = ev["p0"].to_numpy(), ev["col"].to_numpy()
        for name in FAMILIES["a"] + FAMILIES["c2"] + USD:
            ev[name] = dates[name].to_numpy()[i]
        for name, frame in panels.items():
            ev[name] = frame.to_numpy()[i, j]
        ev["meta"] = ev["meta"].astype(int)
        assert ev["t1"].max() <= data["tr"].index.max()
        out[p] = ev.reset_index(drop=True)
    return out


def common(ev: pd.DataFrame, extra=()) -> pd.DataFrame:
    """The sample every feature set shares: all main family features present (plan s.1)."""
    cols = MAIN + list(extra)
    return ev[np.isfinite(ev[cols].to_numpy(float)).all(axis=1)].reset_index(drop=True)
