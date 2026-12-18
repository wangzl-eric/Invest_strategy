"""G165: triple-barrier meta-labelling on G164's daily duration insurance (DX136 train sandbox, data to 2021-12-31).

Follows ``plan.md`` (committed and pushed before this script first ran). Reuses G164's code by import (sleeve, daily
score, 60/40 proxy, timing, costs) and the shared AFML package (``alpha_research.backtests.afml``).
Stages: A labels and features, B purged CV and controls, C strategy layer; ``--stage all`` runs them in order.

Run: ``PYTHONPATH=. python knowledge/studies/2026-12-19_sandbox_triple-barrier-insurance/run_ml.py --stage all``.
"""

from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, f1_score, roc_auc_score

from alpha_research.backtests import afml

HERE = Path(__file__).resolve().parent
G164 = HERE.parent / "2026-12-17_sandbox_daily-insurance"
OUT = HERE / "results"
LOG = HERE / "sandbox_log.jsonl"


def _load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


D = _load("g164_run_daily", G164 / "run_daily.py")
C = D.C
TD = 252
CUSUM = 2.0
BASE = (1.0, 21)
CELLS = [(m, h) for m in (0.5, 1.0, 2.0) for h in (10, 21, 63)]
CORE = ["corr_sb", "eq_dd", "eq_vol", "z12", "z1", "y10", "dy63", "slope"]
EXT = CORE + ["usdjpy63", "jgb_d3"]
MODELS = ("logistic", "hgb")
N_SHUFFLE, N_RANDOM, N_ROT = 50, 20, 200
SEED = 165
DD_6874 = ("1968-11-29", "1974-10-03")
DD_0009 = ("2000-03-24", "2009-03-09")


def log(event: str, **kw):
    rec = {"time": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "goal": "G165", "event": event,
           "trial": False, "counted_look": False}  # fmt: skip
    rec.update(kw)
    with LOG.open("a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


# ---------------------------------------------------------------- stage A: data, primary, events, labels, features


def base_data(ctx):
    """Everything on the sleeve's FRED availability dates (PIT index); stocks moved to the same dating."""
    r = ctx.r10.loc[: C.TRAIN_END]
    eq = (1 + ctx.mkt).cumprod()
    eq.index = eq.index + pd.Timedelta(
        days=1
    )  # market date d -> known with the bond of d (dated d + 1)
    u = r.index.union(eq.index)
    E = eq.reindex(u).ffill().reindex(r.index)
    from knowledge.shared.eda.data import load_fred

    ext = load_fred(
        ["DEXJPUS", "IRLTLT01JPM156N"], on=r.index, start=C.START, clock=C.TRAIN_END
    )
    return r, E, ctx.fred.reindex(r.index), ext.reindex(r.index).ffill()


def features(
    r: pd.Series, E: pd.Series, fred: pd.DataFrame, ext: pd.DataFrame
) -> pd.DataFrame:
    lr = np.log1p(r)
    sig = afml.ewma_vol(lr)
    er = E.pct_change()
    f = pd.DataFrame(index=r.index)
    f["corr_sb"] = r.rolling(63).corr(er)
    f["eq_dd"] = E / E.rolling(252, min_periods=126).max() - 1
    f["eq_vol"] = er.rolling(21).std() * np.sqrt(TD)
    f["z12"] = lr.rolling(252).sum() / (sig * np.sqrt(252))
    f["z1"] = lr.rolling(21).sum() / (sig * np.sqrt(21))
    f["y10"] = fred["DGS10"]
    f["dy63"] = fred["DGS10"] - fred["DGS10"].shift(63)
    f["slope"] = fred["DGS10"] - fred["DTB3"]
    f["usdjpy63"] = np.log(ext["DEXJPUS"]).diff(63)
    f["jgb_d3"] = ext["IRLTLT01JPM156N"] - ext["IRLTLT01JPM156N"].shift(63)
    return f


def primary(r: pd.Series) -> pd.Series:
    """G164 daily A on the PIT index: 1 when S_t = +1."""
    s = D.score_returns(r, 252, 21)
    return (s > 0).astype(float).reindex(r.index)


def events(r: pd.Series, a: pd.Series) -> pd.DatetimeIndex:
    lr = np.log1p(r)
    sig = afml.ewma_vol(lr)
    pos, _, _ = afml.cusum_events(lr.to_numpy(), sig.to_numpy(), mult=CUSUM)
    cus = r.index[pos]
    entry = a.index[(a == 1) & (a.shift(1) == 0)]
    ev = cus.union(entry)
    return ev[(a.reindex(ev) == 1).to_numpy()]


def labels(r: pd.Series, ev: pd.DatetimeIndex, mult: float, h: int) -> pd.DataFrame:
    lr = np.log1p(r)
    close = np.exp(lr.cumsum())
    sig = afml.ewma_vol(lr)
    lab = afml.side_labels(
        close, sig, ev, np.ones(len(ev)), horizon=h, pt_mult=mult, sl_mult=mult
    )
    lab = lab[~lab["censored"]].copy()
    cal = close.index
    lab["p0"] = cal.get_indexer(lab.index)
    lab["p1"] = cal.get_indexer(pd.DatetimeIndex(lab["t1"]))
    lab["w"] = afml.average_uniqueness(
        np.zeros(len(lab), int), lab["p0"].to_numpy(), lab["p1"].to_numpy()
    )
    return lab


def panel(r, f, a, mult, h, cols=CORE, start=None):
    ev = events(r, a)
    lab = labels(r, ev, mult, h)
    x = f.reindex(lab.index)[cols]
    ok = x.notna().all(axis=1)
    if start:
        ok &= lab.index >= start
    return lab[ok], x[ok]


# ---------------------------------------------------------------- stage B: purged CV and controls


def oos_probs(lab, x, cal, kind, y=None):
    y = lab["meta"].to_numpy() if y is None else y
    w = lab["w"].to_numpy() / lab["w"].mean()
    p = np.full(len(lab), np.nan)
    X = x.to_numpy()
    for tr, te in afml.purged_date_folds(lab[["p0", "p1"]], cal, n_folds=5, embargo=21):
        if len(np.unique(y[tr])) < 2:
            continue
        p[te] = afml.MetaModel(kind).fit(X[tr], y[tr], w[tr]).predict(X[te])
    return p


def auc(y, p):
    ok = np.isfinite(p)
    return float(roc_auc_score(y[ok], p[ok])) if len(np.unique(y[ok])) == 2 else np.nan


def model_layer(lab, x, cal, rng, controls=True):
    y = lab["meta"].to_numpy()
    w = lab["w"].to_numpy()
    ess = float(w.sum())
    n1 = ess * y.mean()
    n0 = ess - n1
    out = {"events": len(lab), "ess": round(ess, 1), "base_rate": round(float(y.mean()), 3),
           "first": str(lab.index[0].date())}  # fmt: skip
    a_ = 0.5  # Hanley-McNeil SE at AUC 0.5 with the effective counts
    q1, q2 = a_ / (2 - a_), 2 * a_**2 / (1 + a_)
    out["auc_se_at_0.5"] = round(
        float(
            np.sqrt(
                (a_ * (1 - a_) + (n1 - 1) * (q1 - a_**2) + (n0 - 1) * (q2 - a_**2))
                / (n1 * n0)
            )
        ),
        4,
    )
    probs = {}
    for kind in MODELS:
        p = oos_probs(lab, x, cal, kind)
        pin = (
            afml.MetaModel(kind)
            .fit(x.to_numpy(), y, w / w.mean())
            .predict(x.to_numpy())
        )
        probs[kind] = p
        m = {"auc_oos": round(auc(y, p), 4), "auc_in": round(auc(y, pin), 4),
             "oos_missing": int((~np.isfinite(p)).sum()),
             "f1_oos": round(float(f1_score(y[np.isfinite(p)], (p[np.isfinite(p)] >= 0.5).astype(int))), 4),
             "f1_always_1": round(float(f1_score(y, np.ones_like(y))), 4),
             "brier_oos": round(float(brier_score_loss(y[np.isfinite(p)], p[np.isfinite(p)])), 4),
             "brier_base_rate": round(float(np.mean((y - y.mean()) ** 2)), 4)}  # fmt: skip
        if controls:
            sh = [
                auc(y, oos_probs(lab, x, cal, kind, y=rng.permutation(y)))
                for _ in range(N_SHUFFLE)
            ]
            m["shuffle_mean"], m["shuffle_q025"], m["shuffle_q975"] = (round(float(v), 4) for v in (np.mean(sh), *np.quantile(sh, [0.025, 0.975])))  # fmt: skip
        out[kind] = m
    return out, probs


def importance(lab, x, cal, rng, kind, y=None, reps=5):
    """Out-of-sample permutation importance: AUC drop when one feature is shuffled in each test fold."""
    y = lab["meta"].to_numpy() if y is None else y
    w = lab["w"].to_numpy() / lab["w"].mean()
    X = x.to_numpy()
    drop = {c: [] for c in x.columns}
    for tr, te in afml.purged_date_folds(lab[["p0", "p1"]], cal, n_folds=5, embargo=21):
        m = afml.MetaModel(kind).fit(X[tr], y[tr], w[tr])
        base = auc(y[te], m.predict(X[te]))
        for k, c in enumerate(x.columns):
            for _ in range(reps):
                Xp = X[te].copy()
                Xp[:, k] = rng.permutation(Xp[:, k])
                drop[c].append(base - auc(y[te], m.predict(Xp)))
    return {c: round(float(np.nanmean(v)), 4) for c, v in drop.items()}


def random_price(r, E, fred, ext, rng):
    """DX87: the sleeve's daily returns reshuffled in time; primary, events, labels and sleeve features rebuilt."""
    out = {k: [] for k in MODELS}
    for _ in range(N_RANDOM):
        rr = pd.Series(rng.permutation(r.to_numpy()), index=r.index)
        f = features(rr, E, fred, ext)
        a = primary(rr)
        lab, x = panel(rr, f, a, *BASE)
        for kind in MODELS:
            out[kind].append(
                auc(lab["meta"].to_numpy(), oos_probs(lab, x, rr.index, kind))
            )
    return {k: {"mean": round(float(np.mean(v)), 4), "q025": round(float(np.quantile(v, 0.025)), 4),
                "q975": round(float(np.quantile(v, 0.975)), 4), "draws": N_RANDOM} for k, v in out.items()}  # fmt: skip


# ---------------------------------------------------------------- stage C: strategy layer


def multiplier(lab, p, rule, r_index):
    """m at each event from its probability, held until the next event (x = A x m, so A flat means flat).

    An event without an out-of-sample probability (the purged split leaves the last session of the span out: one
    event, 2021-02-11, in the base cell) makes no decision."""
    ok = np.isfinite(p)
    lab, p = lab[ok], p[ok]
    if rule == "filter":
        m = afml.past_quantile_keep(
            p, np.zeros(len(p), int), np.ones(len(p)), lab["p0"].to_numpy()
        ).astype(float)
    elif rule == "size":
        m = afml.bet_size(p)
    else:
        raise ValueError(rule)
    return pd.Series(m, index=lab.index).reindex(r_index).ffill().fillna(1.0)


def book(j, a, m, start, bp, fee):
    x = a * m
    pos = D.held(x, j.index)
    return D.book_6040(j, pos.loc[start:], bp, fee), pos.loc[start:]


def strat_stats(b, plain, pos):
    s = D.summarize(b, plain)
    s["dd_1968_74"] = D.window(b, *DD_6874)["dd"]
    s["dd_2000_09"] = D.window(b, *DD_0009)["dd"]
    s["trading"] = D.trading(pos)
    return s


def rotation_null(lab, p, a, r_index, j, start, plain, rng):
    ok = np.isfinite(p)
    lab, p = lab[ok], p[ok]
    keep = afml.past_quantile_keep(
        p, np.zeros(len(p), int), np.ones(len(p)), lab["p0"].to_numpy()
    ).astype(float)
    out = []
    for _ in range(N_ROT):
        k = np.roll(keep, rng.integers(1, len(keep)))
        m = pd.Series(k, index=lab.index).reindex(r_index).ffill().fillna(1.0)
        b, _ = book(j, a, m, start, *D.COSTS["net"])
        mt = D.R.metrics(b)
        out.append(
            (mt["calmar"], D.window(b, *DD_6874)["dd"], D.window(b, *DD_0009)["dd"])
        )
    return np.array(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="all", choices=["A", "B", "C", "all"])
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    rng = np.random.default_rng(SEED)
    ctx = C.build_context()
    r, E, fred, ext = base_data(ctx)
    f = features(r, E, fred, ext)
    a = primary(r)
    cal = r.index
    res = (
        json.loads((OUT / "ml.json").read_text()) if (OUT / "ml.json").exists() else {}
    )

    if args.stage in ("A", "all"):
        lab, x = panel(r, f, a, *BASE)
        A = {"events_total": len(events(r, a)), "labelled": len(lab), "first": str(lab.index[0].date()),
             "per_decade": lab.groupby(lab.index.year // 10 * 10).size().to_dict(),
             "barrier_share": lab["barrier"].value_counts(normalize=True).round(3).to_dict(),
             "meta_by_decade": lab.groupby(lab.index.year // 10 * 10)["meta"].mean().round(3).to_dict(),
             "held_median": float(lab["held"].median()), "uniqueness_mean": round(float(lab["w"].mean()), 3),
             "ess": round(float(lab["w"].sum()), 1),
             "feature_corr": x.corr(method="spearman").round(2).to_dict(),
             "feature_vs_meta_spearman": {c: round(float(x[c].corr(lab["meta"], method="spearman")), 3) for c in x},
             "feature_first_date": {c: str(f[c].first_valid_index().date()) for c in f},
             "cells": {}}  # fmt: skip
        for mult, h in CELLS:
            lb, _ = panel(r, f, a, mult, h)
            A["cells"][f"{mult}x{h}"] = {
                "labelled": len(lb),
                "base_rate": round(float(lb["meta"].mean()), 3),
                "ess": round(float(lb["w"].sum()), 1),
                "barrier_share": lb["barrier"]
                .value_counts(normalize=True)
                .round(3)
                .to_dict(),
            }
        res["A"] = A
        lab.join(x).to_csv(OUT / "panel_base.csv.gz")
        log("stage_A", what="events, labels (9 cells), feature table and Spearman with the meta-label (descriptive)",
            labelled=len(lab), ess=A["ess"])  # fmt: skip
        print(
            json.dumps(
                {
                    k: A[k]
                    for k in (
                        "events_total",
                        "labelled",
                        "first",
                        "barrier_share",
                        "ess",
                        "feature_vs_meta_spearman",
                    )
                },
                indent=0,
            )
        )

    if args.stage in ("B", "all"):
        lab, x = panel(r, f, a, *BASE)
        B, probs = model_layer(lab, x, cal, rng)
        B["random_price"] = random_price(r, E, fred, ext, rng)
        B["importance"] = {k: importance(lab, x, cal, rng, k) for k in MODELS}
        B["importance_shuffled"] = {k: importance(lab, x, cal, rng, k, y=rng.permutation(lab["meta"].to_numpy()), reps=2)
                                    for k in MODELS}  # fmt: skip
        # 1990+: core against core + USDJPY and JGB on the same events
        sub = {}
        for name, cols in (("core", CORE), ("ext", EXT)):
            lb, xb = panel(r, f, a, *BASE, cols=EXT, start="1990-01-01")
            m, _ = model_layer(lb, xb[cols], cal, rng, controls=False)
            sub[name] = m
        B["sub_1990"] = sub
        cells = {}
        for mult, h in CELLS:
            lb, xb = panel(r, f, a, mult, h)
            cells[f"{mult}x{h}"], _ = model_layer(lb, xb, cal, rng, controls=False)
        B["cells"] = cells
        res["B"] = B
        pd.DataFrame(
            {
                "meta": lab["meta"],
                "p0": lab["p0"],
                "logistic": probs["logistic"],
                "hgb": probs["hgb"],
            }
        ).to_csv(OUT / "oos_probs_base.csv.gz")
        log("stage_B", what="purged 5-fold CV (embargo 21), in vs out of sample, 50 shuffled-label draws, 20 random-price "
            "draws, permutation importance, 1990+ extension, 9 label cells", auc={k: B[k]["auc_oos"] for k in MODELS})  # fmt: skip
        print(json.dumps({k: B[k] for k in MODELS}, indent=0), json.dumps(B["random_price"]), json.dumps(B["sub_1990"]["core"]["logistic"]),
              json.dumps(B["sub_1990"]["ext"]["logistic"]))  # fmt: skip

    if args.stage in ("C", "all"):
        j = D.market_frame(ctx)
        start = pd.Timestamp("1963-02-01")
        plain = D.book_6040(j, None, 0, 0).loc[start:]
        g164, gpos = book(j, a, pd.Series(1.0, index=r.index), start, *D.COSTS["net"])
        Cres = {"plain": strat_stats(plain, plain, pd.Series(1.0, index=plain.index)), "M110": strat_stats(g164, plain, gpos),
                "cells": {}}  # fmt: skip
        daily = {"plain": plain, "M110": g164}
        poss = {"M110": gpos}
        for mult, h in CELLS:
            lb, xb = panel(r, f, a, mult, h)
            key = f"{mult}x{h}"
            Cres["cells"][key] = {}
            for kind in MODELS:
                p = oos_probs(lb, xb, cal, kind)
                for rule in ("filter", "size"):
                    row = {}
                    for ck, (bp, fee) in D.COSTS.items():
                        b, pos = book(
                            j, a, multiplier(lb, p, rule, r.index), start, bp, fee
                        )
                        row[ck] = strat_stats(b, plain, pos)
                        if ck == "net" and (mult, h) == BASE:
                            daily[f"{kind}_{rule}"] = b
                            poss[f"{kind}_{rule}"] = pos
                    Cres["cells"][key][f"{kind}_{rule}"] = row
                if kind == "logistic":
                    null = rotation_null(lb, p, a, r.index, j, start, plain, rng)
                    Cres["cells"][key]["rotation_null"] = {
                        "calmar_q95": round(float(np.quantile(null[:, 0], 0.95)), 4),
                        "calmar_median": round(float(np.median(null[:, 0])), 4),
                        "dd_6874_median": round(float(np.median(null[:, 1])), 4),
                        "dd_0009_median": round(float(np.median(null[:, 2])), 4),
                    }
                    Cres["cells"][key]["_null_calmar"] = null[:, 0].round(5).tolist()
            print(key, {k: (v["net"]["calmar"], v["net"]["dd_1968_74"], v["net"]["dd_2000_09"], v["net"]["windows"]["2008"]["ret"])
                        for k, v in Cres["cells"][key].items() if not k.startswith(("rotation", "_"))})  # fmt: skip
        best_null = np.max(
            np.array([Cres["cells"][k]["_null_calmar"] for k in Cres["cells"]]), axis=0
        )
        Cres["luck_best_of_9"] = {"q95": round(float(np.quantile(best_null, 0.95)), 4), "median": round(float(np.median(best_null)), 4),
                                  "draws": N_ROT, "statistic": "best 60/40 Calmar over the 9 label cells, logistic filter's keep flags rotated in time"}  # fmt: skip
        for k in Cres["cells"]:
            Cres["cells"][k].pop("_null_calmar")
        res["C"] = Cres
        pd.DataFrame(daily).round(8).to_csv(OUT / "proxy_daily.csv.gz")
        pd.DataFrame(poss).round(4).to_csv(OUT / "positions_daily.csv.gz")
        log("stage_C", what="strategy layer: 9 cells x 2 models x filter/size x 3 cost levels on the 60/40 proxy, rotation null 200",
            luck=Cres["luck_best_of_9"])  # fmt: skip
        print(json.dumps(Cres["M110"]["calmar"]), json.dumps(Cres["luck_best_of_9"]))

    (OUT / "ml.json").write_text(json.dumps(res, indent=1, default=str) + "\n")


if __name__ == "__main__":
    main()
