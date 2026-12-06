# 2026-12-04: created by researcher afml-etf-meta, assignment G55 (owner decisions DX72-DX74).
"""Families (D) structural breaks and entropy (G52's fam_d, every session) and (H) the ETF effect.

plan.md s.3. (H) reads labels, only those that ended before t.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/features_d.py selftest
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/features_d.py check    # real features
"""

from __future__ import annotations

import json
import sys

import base  # first: it puts the G49 and G52 study folders on the path
import fam_d
import features_a
import features_c
import numpy as np
import pandas as pd
import walk

K_LABELS = 300.0  # shrinkage of the ETF effect, in uniqueness-weighted (about independent) labels
RETURN_LIKE = ("csw",)


def breaks(tr: pd.DataFrame) -> dict:
    """(D) sadf, csw, entropy at every close."""
    out = {n: pd.DataFrame(np.nan, index=tr.index, columns=tr.columns) for n in fam_d.D}
    for t in tr.columns:
        s = tr[t].dropna()
        y = np.log(s.to_numpy(float))
        r = np.diff(y, prepend=y[0])
        var = np.cumsum(r**2) / np.maximum(np.arange(len(r)), 1)
        at = range(len(y))
        out["sadf"].loc[s.index, t] = [fam_d.sadf(y, i) for i in at]
        out["csw"].loc[s.index, t] = [fam_d.csw(y, var, i) for i in at]
        out["entropy"].loc[s.index, t] = [fam_d.entropy(r, i) for i in at]
    # csw failed (G) as fam_d builds it: its own expanding z-score (plan s.12, lead 2026-12-04)
    out["csw"] = features_a.own_z(out["csw"])
    return out


def etf_effect(ev: pd.DataFrame, tr: pd.DataFrame, classes: dict) -> pd.DataFrame:
    """(H) up rate minus down rate of the ETF's labels that ended before t, shrunk to the class value."""
    shape = tr.shape
    num, den = np.zeros(shape), np.zeros(shape)
    known = ev["p1"].to_numpy() + 1  # first session after the label's last
    keep = known < shape[0]
    where = (known[keep], ev["col"].to_numpy()[keep])
    u = ev["uniq"].to_numpy()[keep]
    np.add.at(num, where, u * ev["y"].to_numpy()[keep])
    np.add.at(den, where, u)
    num, den = num.cumsum(axis=0), den.cumsum(axis=0)
    with np.errstate(invalid="ignore"):
        raw = pd.DataFrame(
            num / np.where(den > 0, den, np.nan), index=tr.index, columns=tr.columns
        )
    weight = pd.DataFrame(den / (den + K_LABELS), index=tr.index, columns=tr.columns)
    out = pd.DataFrame(np.nan, index=tr.index, columns=tr.columns)
    for cols in features_c.by_class(raw, classes):
        mean = raw[cols].mean(axis=1)
        out[cols] = (weight[cols] * raw[cols].fillna(0.0)) + (1 - weight[cols]).mul(
            mean, axis=0
        )
    return out.where(tr.notna())


def selftest() -> None:
    """(H) against a plain loop; later labels cannot move earlier values; (D) uses data to t only."""
    data, classes = features_c.made_up(n=1600, k=9)
    tr = data["tr"]
    ev = base.events(data, "cash", classes)
    eff = etf_effect(ev, tr, classes)
    for t in (400, 900, 1599):
        for name in ("E00", "E05"):
            mates = [c for c in tr.columns if classes[c] == classes[name]]
            rates, n = {}, {}
            for c in mates:
                g = ev[(ev["ticker"] == c) & (ev["p1"] < t)]
                n[c] = g["uniq"].sum()
                if n[c] > 0:
                    rates[c] = (g["uniq"] * g["y"]).sum() / n[c]
            if not rates or not np.isfinite(tr[name].iloc[t]):
                continue
            w = n[name] / (n[name] + K_LABELS)
            want = w * rates.get(name, 0.0) + (1 - w) * np.mean(list(rates.values()))
            assert abs(eff[name].iloc[t] - want) < 1e-10, (t, name)
    changed = ev.copy()
    changed.loc[changed["p1"] >= 1000, "y"] = 1
    assert np.allclose(
        etf_effect(changed, tr, classes).iloc[:1001], eff.iloc[:1001], equal_nan=True
    )
    full = breaks(tr[["E01", "E02"]])
    cut = breaks(tr[["E01", "E02"]].iloc[:1200])
    for name in fam_d.D:
        assert np.allclose(cut[name], full[name].iloc[:1200], equal_nan=True), name
    wide, _ = features_c.made_up()
    made = {"csw": breaks(wide["tr"])["csw"].iloc[2000:]}
    ratio = features_a.scale_check(
        made, wide["sigma"].iloc[2000:], wide["eligible"].iloc[2000:], RETURN_LIKE
    )
    assert not features_a.stops(ratio, {}), ratio
    print("selftest ok; converted csw (G) on made-up data", round(ratio["csw"], 3))


def check() -> None:
    """Real (D) and (H) to the train clock; (G) for csw, (K) for all, dates 2006-2021."""
    data = base.load(base.CLOCK_TRAIN)
    classes = base.feats.peer_classes()
    full = breaks(data["tr"])
    for kind in base.LABELS:
        full[f"etf_effect_{kind}"] = etf_effect(
            base.events(data, kind, classes), data["tr"], classes
        )
    full["mom252_mean"] = (
        features_a.panels(data["tr"])["mom252"]
        .expanding(min_periods=walk.VOL_MIN)
        .mean()
        .where(data["tr"].notna())
    )
    eligible = data["eligible"].loc[base.FIRST_STUDY :]
    full = {n: x.loc[base.FIRST_STUDY :] for n, x in full.items()}
    scale = features_a.scale_check(
        full, data["sigma"].loc[base.FIRST_STUDY :], eligible, RETURN_LIKE
    )
    change = features_a.change_share(full, eligible)
    total = eligible.to_numpy().sum()
    out = {
        "family": "D, H (ETF effect per label; mean of 252-day momentum)",
        "dates": [base.FIRST_STUDY, base.CLOCK_TRAIN],
        "scale_ratio": {n: round(v, 4) for n, v in scale.items()},
        "change_share": {n: round(v, 4) for n, v in change.items()},
        "missing_share": {
            n: round(float((x.isna() & eligible).to_numpy().sum() / total), 4)
            for n, x in full.items()
        },
        "etf_effect_spread": {
            kind: round(
                float(full[f"etf_effect_{kind}"].where(eligible).std(axis=1).mean()), 4
            )
            for kind in base.LABELS
        },
        "stops": features_a.stops(scale, change),
    }
    (base.HERE / "data" / "checks_d.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out))
    if out["stops"]:
        sys.exit("stop (plan.md s.3): " + "; ".join(out["stops"]))


if __name__ == "__main__":
    {"selftest": selftest, "check": check}[sys.argv[1]]()
