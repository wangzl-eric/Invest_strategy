# 2026-12-04: created by researcher afml-etf-meta, assignment G55 (owner decisions DX72-DX74).
"""Family (B), carry and value, and the carry mean of (H).

plan.md s.3. One carry column per ETF, divided by annualised sigma: dividends paid for equities and
others, the Treasury yield over bills for bonds, the futures curve for commodities. No label is read.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/features_b.py selftest
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/features_b.py check    # real features
"""

from __future__ import annotations

import json
import sys

import base  # first: it puts the G49 and G52 study folders on the path
import features_a
import features_c
import loader
import numpy as np
import pandas as pd
import walk

BOND_YIELD = {
    "DGS2": ["SHY"],
    "DGS5": ["IEI", "HYG", "EMLC", "CWB"],
    "DGS7": ["TIP", "AGG", "MBB", "MUB"],
    "DGS10": ["IEF", "LQD", "EMB"],
    "DGS30": ["TLT", "ZROZ", "PFF"],
    "DGS3MO": ["FLOT", "BKLN"],
}
ROOTS = {
    "GLD": "GC",
    "SLV": "SI",
    "CPER": "HG",
    "PPLT": "PL",
    "PALL": "PA",
    "USO": "CL",
    "UNG": "NG",
    "WEAT": "ZW",
}
SPREAD12 = ("USO", "UNG", "WEAT")
EIA_BEFORE = (
    "2010-06-07"  # the CME chain starts here; before it only CL and NG, from EIA
)
VALUE_DAYS = 1260
RETURN_LIKE = (
    "value",
    "carry_rank",
)  # spread12 has three ETFs: no cross-section to compare


def dividend_yield(close: pd.DataFrame, actions: pd.DataFrame) -> pd.DataFrame:
    """Dividends with an ex-date in (t - 365 days, t], over the close at t."""
    out = pd.DataFrame(np.nan, index=close.index, columns=close.columns)
    for t in close.columns:
        rows = actions[
            (actions["symbol"] == t) & (actions["dividend"] > 0)
        ].sort_values("ex_date")
        days = rows["ex_date"].to_numpy()
        total = np.concatenate([[0.0], np.cumsum(rows["dividend"].to_numpy())])
        hi = np.searchsorted(days, close.index.to_numpy(), side="right")
        lo = np.searchsorted(
            days, (close.index - pd.Timedelta(days=365)).to_numpy(), side="right"
        )
        out[t] = (total[hi] - total[lo]) / close[t]
        # the close is not split-adjusted: no yield while a split sits inside the window (nothing restated)
        split = actions[
            (actions["symbol"] == t)
            & ~actions.get("split_ratio", pd.Series(1.0, actions.index)).isin([0, 1])
        ]
        for day in split["ex_date"]:
            out.loc[
                (out.index >= day) & (out.index < day + pd.Timedelta(days=365)), t
            ] = np.nan
    return out


def dividend_check(
    tr: pd.DataFrame, close: pd.DataFrame, actions: pd.DataFrame, since: str
) -> dict:
    """Compare the recorded dividends with the gap between the total-return index and the close."""
    implied = close.shift(1) * (tr / tr.shift(1)) - close
    recorded = pd.DataFrame(0.0, index=tr.index, columns=tr.columns)
    for row in actions[actions["dividend"] > 0].itertuples():
        if row.symbol in recorded.columns and row.ex_date in recorded.index:
            recorded.loc[row.ex_date, row.symbol] += row.dividend
    gap = (implied - recorded).loc[since:]
    limit = np.maximum(0.002 * close.shift(1), 0.01).loc[since:]  # 20 bp of the price
    bad = gap.abs() > limit
    paid = (recorded.loc[since:] > 0).to_numpy()
    counts = bad.sum()
    return {
        "since": since,
        "etf_days": int(implied.loc[since:].notna().to_numpy().sum()),
        "ex_dates": int(paid.sum()),
        "mismatch_on_ex_date": int((bad.to_numpy() & paid).sum()),
        "mismatch_without_record": int((bad.to_numpy() & ~paid).sum()),
        "etfs_with_a_mismatch": int((counts > 0).sum()),
        "worst": {
            t: int(n)
            for t, n in counts[counts > 0].sort_values(ascending=False).head(8).items()
        },
    }


def carry(
    tr: pd.DataFrame,
    close: pd.DataFrame,
    actions: pd.DataFrame,
    yields: pd.DataFrame,
    curve: dict,
    eia: pd.DataFrame,
) -> tuple:
    """(annual carry per ETF, 12-month spread per ETF). ``yields`` in percent with DTB3; ``curve`` holds
    date x root frames ``carry`` and ``slope``; ``eia`` date x root (ln F1/F2) * 12, by session.
    """
    cal = tr.index
    out = dividend_yield(close, actions)
    for series, names in BOND_YIELD.items():
        spread = (yields[series] - yields["DTB3"]) / 100.0
        for t in names:
            if t in out.columns:
                out[t] = spread
    spread12 = pd.DataFrame(np.nan, index=cal, columns=tr.columns)
    commodity = [
        t
        for t, c in base.feats.peer_classes().items()
        if c == "commodity" and t in out.columns
    ]
    for t in commodity:
        root = ROOTS.get(t)
        if root is None:
            out[t] = np.nan  # a basket: no curve
            continue
        series = (
            curve["carry"][root].reindex(cal)
            if root in curve["carry"]
            else pd.Series(np.nan, index=cal)
        )
        if root in eia:
            series = series.where(
                cal >= pd.Timestamp(EIA_BEFORE), eia[root].reindex(cal)
            )
        out[t] = series
        if t in SPREAD12 and root in curve["slope"]:
            spread12[t] = curve["slope"][root].reindex(cal)
    return out.where(tr.notna()), spread12.where(tr.notna())


def panels(
    tr: pd.DataFrame,
    sigma: pd.DataFrame,
    raw: pd.DataFrame,
    spread12: pd.DataFrame,
    classes: dict,
) -> dict:
    annual = sigma * np.sqrt(base.YEAR)
    scaled = raw / annual
    # carry/sigma failed (G) as built (1.37) and as an own z-score (1.30). The family was chosen by the
    # owner, so it gets one more form, the rank within the class on each date (plan s.12 N)
    rank = features_c.class_rank(scaled.where(tr.notna()), classes)
    log = np.log(tr)
    raw_value = -(log - log.shift(VALUE_DAYS)) / (sigma * np.sqrt(VALUE_DAYS))
    # value failed (G) as first built: each ETF's own expanding z-score (plan s.12, standing rule)
    return {
        "carry_rank": rank,
        "spread12": spread12 / annual,
        "value": features_a.own_z(raw_value),
        # the Mundlak partner of carry_rank: kept or left out together
        "carry_mean": rank.expanding(min_periods=walk.VOL_MIN).mean().where(tr.notna()),
    }


def made_up_carry() -> tuple:
    """(data, classes, raw carry): carry that has nothing to do with the ETF's volatility."""
    data, classes = features_c.made_up()
    tr = data["tr"]
    rng = np.random.default_rng(7)
    level = rng.normal(0.02, 0.02, tr.shape[1])
    noise = rng.normal(0.0, 0.002, tr.shape)
    return (
        data,
        classes,
        pd.DataFrame(level + noise, index=tr.index, columns=tr.columns),
    )


def made_up_ratios() -> dict:
    """(G) of the three forms of carry on made-up data where carry is unrelated to volatility."""
    data, classes, raw = made_up_carry()
    scaled = raw / (data["sigma"] * np.sqrt(base.YEAR))
    forms = {
        "as_built": scaled,
        "own_z": features_a.own_z(scaled),
        "class_rank": features_c.class_rank(scaled, classes),
    }
    sigma, eligible = data["sigma"].iloc[1000:], data["eligible"].iloc[1000:]
    return {
        name: round(
            features_a.scale_check({name: x.iloc[1000:]}, sigma, eligible, (name,))[
                name
            ],
            4,
        )
        for name, x in forms.items()
    }


def spearman_with_sigma(
    x: pd.DataFrame, sigma: pd.DataFrame, eligible: pd.DataFrame
) -> dict:
    """Cross-sectional rank correlation of a feature with sigma: mean and spread over dates.

    A description, no threshold (lead 2026-12-05).
    """
    both = eligible & x.notna()
    corr = (
        x.where(both)
        .rank(axis=1)
        .corrwith(sigma.where(both).rank(axis=1), axis=1)[both.sum(axis=1) >= 10]
        .dropna()
    )
    return {
        "mean": round(float(corr.mean()), 4),
        "p10": round(float(corr.quantile(0.1)), 4),
        "p90": round(float(corr.quantile(0.9)), 4),
        "dates": int(len(corr)),
    }


def load_real(data: dict) -> tuple:
    """Dividends, yields and curves to the clock of ``data``, all through loader.py."""
    tr = data["tr"]
    clock = str(tr.index.max().date())
    actions = loader.lake_rows(
        clock,
        "ex_date",
        "1990-01-01",
        kind="corporate_actions",
        universe="etf_us",
        provider="yfinance",
        filters={"symbol": list(tr.columns)},
    )
    actions = actions.assign(ex_date=pd.to_datetime(actions["ex_date"]))
    series = ["DTB3", *BOND_YIELD]
    yields = loader.macro(clock, series)
    # a series the lake does not hold stays empty: its ETFs have no carry, nothing is substituted
    yields = yields.reindex(columns=series)
    yields = (
        yields.reindex(tr.index.union(yields.index)).ffill(limit=10).reindex(tr.index)
    )
    parts = {}
    for root in sorted(set(ROOTS.values())):
        try:
            parts[root] = loader.wide(
                clock, "futures_curve", [root], "2010-01-01", ("carry", "slope")
            )
        except (
            KeyError
        ):  # no contract spec: not in the chain, so the ETF's carry is missing
            continue
    curve = {
        f: pd.concat([part[f] for part in parts.values()], axis=1)
        for f in ("carry", "slope")
    }
    old = loader.lake_rows(
        min(clock, EIA_BEFORE),
        "date",
        "1999-01-01",
        kind="futures_chain",
        universe="nymex_energy_nearby",
        provider="eia",
        filters={"product": ["CL", "NG"]},
    )
    near = old[old["contract"].isin([1, 2])].pivot_table(
        index="date", columns=["product", "contract"], values="settle"
    )
    near.index = pd.to_datetime(near.index)
    eia = pd.DataFrame(
        {
            p: np.log(
                near[p][1].where(near[p][1] > 0) / near[p][2].where(near[p][2] > 0)
            )
            * 12
            for p in near.columns.get_level_values(0).unique()
        }
    )
    # EIA settlements are published after the US close: usable from the next session
    eia = (
        eia.reindex(tr.index.union(eia.index)).ffill(limit=5).reindex(tr.index).shift(1)
    )
    return actions, yields, curve, eia


def selftest() -> None:
    """Dividend yield against a plain loop; the check finds a dropped dividend; no look-ahead."""
    cal = pd.bdate_range("2012-01-02", periods=900)
    rng = np.random.default_rng(2)
    close = pd.DataFrame(
        {"AAA": 50 * np.exp(np.cumsum(0.001 * rng.standard_normal(900)))}, index=cal
    )
    ex = cal[40::63]
    actions = pd.DataFrame({"symbol": "AAA", "ex_date": ex, "dividend": 0.4})
    got = dividend_yield(close, actions)
    for t in (39, 40, 600, 899):
        paid = sum(0.4 for d in ex if cal[t] - pd.Timedelta(days=365) < d <= cal[t])
        assert abs(got["AAA"].iloc[t] - paid / close["AAA"].iloc[t]) < 1e-12
    assert np.allclose(
        dividend_yield(close.iloc[:500], actions)["AAA"], got["AAA"].iloc[:500]
    )
    d = pd.Series(0.0, index=cal)
    d[ex] = 0.4
    tr = pd.DataFrame(
        {"AAA": ((close["AAA"] + d) / close["AAA"].shift(1)).fillna(1.0).cumprod()},
        index=cal,
    )
    clean = dividend_check(tr, close, actions, "2012-02-01")
    assert (
        clean["mismatch_on_ex_date"] == 0 and clean["mismatch_without_record"] == 0
    ), clean
    assert (
        dividend_check(tr, close, actions.iloc[1:], "2012-02-01")[
            "mismatch_without_record"
        ]
        == 1
    )
    sigma = base.derive(tr, pd.Series(0.0, index=cal))["sigma"]
    out = panels(tr, sigma, got, got * np.nan, {"AAA": "x"})
    assert (
        out["value"]["AAA"].notna().sum() == 0
    )  # 900 sessions: no five-year value yet
    data, classes, raw = made_up_carry()
    made = panels(data["tr"], data["sigma"], raw, raw * np.nan, classes)
    short = panels(
        data["tr"].iloc[:1800],
        data["sigma"].iloc[:1800],
        raw.iloc[:1800],
        raw.iloc[:1800] * np.nan,
        classes,
    )
    for name in ("carry_rank", "carry_mean"):
        assert np.allclose(short[name], made[name].iloc[:1800], equal_nan=True), name
    got = spearman_with_sigma(raw, data["sigma"], data["eligible"])
    t = data["eligible"].index[2000]
    use = data["eligible"].loc[t]
    want = raw.loc[t][use].corr(data["sigma"].loc[t][use], method="spearman")
    one = spearman_with_sigma(
        raw.loc[[t]], data["sigma"].loc[[t]], data["eligible"].loc[[t]]
    )
    assert abs(one["mean"] - want) < 1e-3 and got["dates"] > 0
    print("selftest ok; carry (G) on made-up data", made_up_ratios())


def check() -> None:
    """Real (B) to the train clock: the dividend comparison, then (G) and (K) on dates 2006-2021."""
    data = base.load(base.CLOCK_TRAIN)
    actions, yields, curve, eia = load_real(data)
    assert actions["ex_date"].max() <= pd.Timestamp(base.CLOCK_TRAIN)
    dividends = dividend_check(data["tr"], data["close"], actions, base.FIRST_STUDY)
    raw, spread12 = carry(data["tr"], data["close"], actions, yields, curve, eia)
    full = panels(data["tr"], data["sigma"], raw, spread12, base.feats.peer_classes())
    eligible = data["eligible"].loc[base.FIRST_STUDY :]
    full = {n: x.loc[base.FIRST_STUDY :] for n, x in full.items()}
    scale = features_a.scale_check(
        full, data["sigma"].loc[base.FIRST_STUDY :], eligible, RETURN_LIKE
    )
    change = features_a.change_share({n: x for n, x in full.items()}, eligible)
    total = eligible.to_numpy().sum()
    out = {
        "family": "B, carry and value; the carry mean of H",
        "dates": [base.FIRST_STUDY, base.CLOCK_TRAIN],
        "scale_ratio": {n: round(v, 4) for n, v in scale.items()},
        "change_share": {n: round(v, 4) for n, v in change.items()},
        "missing_share": {
            n: round(float((x.isna() & eligible).to_numpy().sum() / total), 4)
            for n, x in full.items()
        },
        "carry_scale_ratio_made_up": made_up_ratios(),
        "carry_rank_vs_sigma_spearman": spearman_with_sigma(
            full["carry_rank"], data["sigma"].loc[base.FIRST_STUDY :], eligible
        ),
        "no_yield_series": sorted(c for c in BOND_YIELD if yields[c].isna().all()),
        "dividends": dividends,
        "curve_first_value": {
            r: str(x.first_valid_index().date()) for r, x in curve["carry"].items()
        },
        "no_curve": sorted(set(ROOTS.values()) - set(curve["carry"].columns)),
        "stops": features_a.stops(scale, change),
    }
    (base.HERE / "data" / "checks_b.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out))
    if out["stops"]:
        sys.exit("stop (plan.md s.3): " + "; ".join(out["stops"]))


if __name__ == "__main__":
    {"selftest": selftest, "check": check}[sys.argv[1]]()
