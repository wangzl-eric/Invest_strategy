"""The reads of plan.md s.5 for one (primary, side), on train only."""

import json

import fam_d
import feats
import numpy as np
import pandas as pd
import reads
import walk
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform

LAST_YEAR = 2021


def feature_sets(primary: str, variant: str) -> tuple:
    """(families, sets) for a variant: main (a, b, c1, c2), usd (a$), d."""
    base = feats.g49_features(primary)
    if variant == "main":
        fams = dict(feats.FAMILIES)
    elif variant == "etf":  # amendment 4: ETF-level families only
        fams = {"b": feats.FAMILIES["b"], "c1": feats.FAMILIES["c1"], "d": fam_d.D}
    elif variant == "usd":
        fams = {"a$": feats.USD}
    else:
        fams = {"d": fam_d.D}
    sets = {"g49": base, **{f"g49+{k}": base + v for k, v in fams.items()}}
    if variant == "main":
        sets["all"] = base + feats.MAIN
    if variant == "etf":
        sets["all"] = base + [c for v in fams.values() for c in v]
    if variant == "d":
        sets["all+d"] = base + feats.MAIN + fam_d.D
    return fams, sets


def walk_forward(frame: pd.DataFrame, cal, sets: dict, y0: int) -> pd.DataFrame:
    """Yearly refits on an expanding window; out-of-sample p per (model, set)."""
    test = (frame["t0"].dt.year >= y0) & (frame["t0"].dt.year <= LAST_YEAR)
    oos = frame[test].copy()
    p = {f"p_{m}_{s}": np.full(len(oos), np.nan) for m in walk.MODELS for s in sets}
    for year in range(y0, LAST_YEAR + 1):
        train = walk.training_set(frame, cal, year)
        te = (oos["t0"].dt.year == year).to_numpy()
        for name, cols in sets.items():
            x = train[cols].to_numpy(float)
            for kind in walk.MODELS:
                m = walk.MetaModel(kind).fit(
                    x, train["meta"].to_numpy(int), train["w"].to_numpy()
                )
                if te.any():
                    p[f"p_{kind}_{name}"][te] = m.predict(
                        oos.loc[te, cols].to_numpy(float)
                    )
    return oos.assign(**p)


def auc_rows(oos: pd.DataFrame, sets: dict, fit: str, reference: str = "g49") -> list:
    months = reads.Months(oos["t0"])
    y, w = oos["meta"].to_numpy(float), oos["u"].to_numpy(float)
    rows = []
    for kind in walk.MODELS:
        got = {s: months.auc(y, oos[f"p_{kind}_{s}"].to_numpy(), w) for s in sets}
        for name, (value, boot) in got.items():
            lo, hi = np.quantile(boot, [0.025, 0.975])
            diff = boot - got[reference][1]
            dlo, dhi = np.quantile(diff, [0.025, 0.975])
            rows.append(
                {
                    "fit": fit,
                    "model": kind,
                    "set": name,
                    "n": len(oos),
                    "base_rate": float(np.average(y, weights=w)),
                    "auc": value,
                    "lo": lo,
                    "hi": hi,
                    "d_auc": value - got[reference][0],
                    "d_lo": dlo,
                    "d_hi": dhi,
                }
            )
    return rows


def clusters(frame: pd.DataFrame, cols: list) -> dict:
    """Features grouped by |correlation| >= 0.5 (average linkage on sqrt(1 - |rho|))."""
    rho = np.nan_to_num(np.corrcoef(frame[cols].to_numpy(float), rowvar=False))
    dist = np.sqrt(np.clip(1 - np.abs(rho), 0, 1))
    np.fill_diagonal(dist, 0)
    ids = fcluster(
        linkage(squareform(dist, checks=False), "average"), np.sqrt(0.5), "distance"
    )
    out = {}
    for c, i in zip(cols, ids):
        out.setdefault(int(i), []).append(c)
    return {"+".join(v): v for v in out.values()}


def mdi(frame: pd.DataFrame, cols: list) -> list:
    x, y, w = (
        frame[cols].to_numpy(float),
        frame["meta"].to_numpy(int),
        frame["w"].to_numpy(),
    )
    hgb = walk.MetaModel("hgb").fit(x, y, w).model
    gain = np.zeros(len(cols))
    for stage in hgb._predictors:
        nodes = stage[0].nodes
        split = nodes[nodes["is_leaf"] == 0]
        np.add.at(gain, split["feature_idx"].astype(int), split["gain"])
    coef = walk.MetaModel("logistic").fit(x, y, w).model.coef_[0]
    rows = []
    for c, g, b in zip(cols, gain / gain.sum(), coef):
        rows.append({"model": "hgb", "read": "mdi_gain_share", "name": c, "value": g})
        rows.append({"model": "logistic", "read": "std_coef", "name": c, "value": b})
    return rows


def importance(
    frame: pd.DataFrame, cal, fams: dict, sets: dict, variant: str, seed
) -> tuple:
    """Purged-CV family-block MDA (the read), feature and cluster MDA, SFI, log-loss gain, MDI."""
    splits = reads.folds(frame, cal)
    months = reads.Months(frame["t0"])
    top = {"main": "all", "etf": "all", "d": "all+d"}.get(variant)
    groups = clusters(frame, sets[top]) if top else {}
    y = frame["meta"].to_numpy(float)
    rows = []

    def add(model, read, name, values, w):
        value, lo, hi = months.ratio(w * values, w)
        rows.append(
            {
                "model": model,
                "read": read,
                "name": name,
                "value": value,
                "lo": lo,
                "hi": hi,
            }
        )

    for kind in walk.MODELS:
        base, delta, w = reads.cv(
            frame, splits, kind, sets["g49"], {c: [c] for c in sets["g49"]}, seed
        )
        for c, v in delta.items():
            add(kind, "feature_in_g49", c, v, w)
        for fam, cols in fams.items():
            loss, delta, w = reads.cv(
                frame, splits, kind, sets[f"g49+{fam}"], {fam: cols}, seed
            )
            add(kind, "family_read", fam, delta[fam], w)
            add(kind, "loss_gain_vs_g49", fam, base - loss, w)
        if not top:
            continue
        cols = sets[top]
        blocks = {f"fam:{k}": v for k, v in fams.items()}
        if variant in ("main", "etf"):
            blocks["fam:g49"] = sets["g49"]
        blocks.update({f"clu:{k}": v for k, v in groups.items()})
        blocks.update({f"one:{c}": [c] for c in cols})
        loss, delta, w = reads.cv(frame, splits, kind, cols, blocks, seed)
        add(kind, "loss_gain_vs_g49", top, base - loss, w)
        read = {
            "fam": "family_in_all",
            "clu": "cluster_in_all",
            "one": "feature_in_all",
        }
        for key, v in delta.items():
            prefix, name = key.split(":", 1)
            add(kind, read[prefix], name, v, w)
        # single-feature importance: gain over predicting the training base rate
        null = np.zeros(len(frame))
        for i, j in splits:
            rate = np.average(y[i], weights=frame["w"].to_numpy()[i])
            null[j] = reads.loss(y[j], np.full(len(j), rate))
        single = cols if variant in ("main", "etf") else fam_d.D
        for c in single:
            loss, _, w = reads.cv(frame, splits, kind, [c], {}, seed)
            add(kind, "sfi", c, np.where(w > 0, null - loss, 0), w)
    if top:
        rows += mdi(frame, sets[top])
    return rows, groups


def one(task: tuple) -> str:
    """Run one (primary, side, variant) and write its files. ``task`` carries the prepared inputs."""
    primary, side, variant, ev, cal, y0, out = task
    fams, sets = feature_sets(primary, variant)
    sign = {"long": 1, "short": -1}[side]
    f = ev[ev["side"] == sign].reset_index(drop=True)
    u = walk.uniqueness(f["col"].to_numpy(), f["p0"].to_numpy(), f["p1"].to_numpy())
    f["u"], f["w"] = u, u / np.nanmean(u)
    seed = [walk.SEED, feats.PRIMARIES.index(primary), sign + 1]
    stem = f"{side}_{variant}"

    oos = walk_forward(f, cal, sets, y0)
    rows = auc_rows(oos, sets, "per_side")
    if variant in ("main", "etf"):
        # G49's own design (one model for both sides), read within this side
        pooled = ev.copy()
        both = {k: sets[k] for k in ("g49", "all")}
        po = walk_forward(pooled, cal, both, y0)
        po = po[po["side"] == sign].reset_index(drop=True)
        assert (po[["col", "p0"]].to_numpy() == oos[["col", "p0"]].to_numpy()).all()
        po["u"] = oos["u"].to_numpy()
        rows += auc_rows(po, both, "pooled")
    pd.DataFrame(rows).to_csv(out / f"{stem}_auc.csv", index=False, float_format="%.8g")
    keep = ["t0", "side", "meta", "u"] + [c for c in oos if c.startswith("p_")]
    oos[keep].to_csv(
        out / f"{stem}_oos.csv.gz",
        index=False,
        float_format="%.5g",
        compression={"method": "gzip", "mtime": 0},
    )

    imp, groups = importance(f, cal, fams, sets, variant, seed)
    pd.DataFrame(imp).to_csv(
        out / f"{stem}_importance.csv", index=False, float_format="%.8g"
    )
    if groups:
        (out / f"{stem}_clusters.json").write_text(
            json.dumps(list(groups.values())) + "\n"
        )
    return f"{primary} {stem} done"


N_NULL = 20


def null_read(task: tuple) -> str:
    """The family read on circularly shifted labels (plan.md s.12): label clusters kept, feature link broken."""
    primary, side, variant, ev, cal, out = task
    fams, sets = feature_sets(primary, variant)
    sign = {"long": 1, "short": -1}[side]
    f = ev[ev["side"] == sign].reset_index(drop=True)
    u = walk.uniqueness(f["col"].to_numpy(), f["p0"].to_numpy(), f["p1"].to_numpy())
    f["w"] = u / np.nanmean(u)
    splits, months = reads.folds(f, cal), reads.Months(f["t0"])
    path = out / f"{side}_{variant}_null.csv"
    done = set(pd.read_csv(path)["draw"]) if path.exists() else set()
    for draw in range(N_NULL):
        if draw in done:
            continue
        seed = [walk.SEED, feats.PRIMARIES.index(primary), sign + 1, draw, 7]
        shift = int(
            np.random.default_rng(seed).integers(len(f) // 10, len(f) - len(f) // 10)
        )
        g = f.assign(meta=np.roll(f["meta"].to_numpy(), shift))
        rows = []
        for kind in walk.MODELS:
            for fam, cols in fams.items():
                _, delta, w = reads.cv(
                    g, splits, kind, sets[f"g49+{fam}"], {fam: cols}, seed
                )
                value, lo, hi = months.ratio(w * delta[fam], w)
                rows.append(
                    {
                        "draw": draw,
                        "model": kind,
                        "name": fam,
                        "value": value,
                        "lo": lo,
                        "hi": hi,
                    }
                )
        pd.DataFrame(rows).to_csv(
            path, mode="a", header=not path.exists(), index=False, float_format="%.8g"
        )
    return f"{primary} {side}_{variant} null done"
