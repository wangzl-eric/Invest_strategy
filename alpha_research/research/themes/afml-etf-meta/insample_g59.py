# 2026-12-07: created by researcher afml-etf-meta, goal G59 (diagnostic, not a trial). Plan: insample_g59.md.
"""G59: in-sample against out-of-sample fit of G49's two meta-models, a noise floor and a capacity curve.

Owner question (2026-12-07): too little capacity, overfit, or too little signal? G49's events and walk-forward are
rebuilt on the shared package ``alpha_research.backtests.afml`` with the data cut at 2021-12-31; every yearly model
then scores the rows it was fit on (in sample) and the next year's events (out of sample), on real labels, on
shuffled labels (the noise floor) and along a capacity axis. Run from the repo root with PYTHONPATH=.:

    python alpha_research/research/themes/afml-etf-meta/insample_g59.py selftest   # synthetic panel, no real data
    python alpha_research/research/themes/afml-etf-meta/insample_g59.py run        # real data to 2021-12-31, once
    python alpha_research/research/themes/afml-etf-meta/insample_g59.py page       # Plotly page from saved outputs

No spec, precheck, ledger row or screen. ``run`` records its looks before it fits anything, refuses when its outputs
exist or the theme folder has uncommitted changes, and prints only file paths and progress counts.
"""

from __future__ import annotations

import os

for _v in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
):
    os.environ.setdefault(_v, "1")

import argparse  # noqa: E402
import functools  # noqa: E402
import gzip  # noqa: E402
import json  # noqa: E402
import platform  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from concurrent.futures import ProcessPoolExecutor, as_completed  # noqa: E402
from datetime import datetime, timedelta, timezone  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
G49_DIR = ROOT / "knowledge" / "studies" / "2026-12-04_afml_walkthrough"
sys.path.insert(0, str(G49_DIR))

import walk  # noqa: E402  (G49, unchanged: the feature state and the event build)

from alpha_research.backtests import afml  # noqa: E402
from alpha_research.backtests.afml import bars, cv, fracdiff, model  # noqa: E402

CLOCK = "2021-12-31"
D = 0.4  # G49's fracdiff d, chosen on data to 2021-12-31
SEED = 20261207
PRIMARIES = walk.PRIMARIES
SCHEMES = ("real", "rotation", "permutation")
N_DRAWS_G49 = 20
N_DRAWS_OTHER = 5
U_RANGE = (0.1, 0.9)  # rotation offset as a share of each ETF x side's events
WORKERS = 4
FAR, SAME, NEAR_HALF, MIN_GAIN = (
    0.05,
    0.02,
    0.52,
    0.01,
)  # plan s.8, fixed before any run

OUT = ROOT / "data" / "ml_deliverables" / "g59"
SUMMARY = HERE / "insample_g59.json"
ROWS = HERE / "insample_g59_rows.csv.gz"
PAGE = HERE / "insample_g59.html"
LOOKS = HERE / "looks.json"

HGB_POINTS = {
    "d1": dict(max_depth=1, min_samples_leaf=200, max_iter=50),
    "d2": dict(max_depth=2, min_samples_leaf=200, max_iter=100),
    "d3": None,  # G49's own dict, unchanged
    "d5": dict(max_depth=5, min_samples_leaf=50, max_iter=500, max_leaf_nodes=None),
    "d8": dict(max_depth=8, min_samples_leaf=20, max_iter=1000, max_leaf_nodes=None),
}
LOGISTIC_POINTS = {"C0.01": 0.01, "C1": 1.0, "C100": 100.0}
G49_POINT = {"hgb": "d3", "logistic": "C1"}
POINTS = {"hgb": list(HGB_POINTS), "logistic": list(LOGISTIC_POINTS)}
COST = {
    "d1": 1,
    "d2": 2,
    "d3": 4,
    "d5": 15,
    "d8": 60,
    "C0.01": 1,
    "C1": 1,
    "C100": 1,
}  # rough, for ordering


# ----------------------------------------------------------------------------- the package in place of G49's code
def bind() -> None:
    """G49's event build runs through the package (plan s.2); the package's defaults must equal G49's settings."""
    assert (bars.VOL_SPAN, bars.VOL_MIN, bars.CUSUM_MULT) == (
        walk.VOL_SPAN,
        walk.VOL_MIN,
        walk.CUSUM_MULT,
    )
    assert fracdiff.FFD_THRES == walk.FFD_THRES
    assert model.HGB_PARAMS == walk.HGB_PARAMS and model.MODELS == walk.MODELS
    assert (cv.EMBARGO, cv.MIN_TRAIN) == (walk.EMBARGO, walk.MIN_TRAIN)
    walk.daily_vol = afml.ewma_vol
    walk.cusum_events = afml.cusum_events
    walk.ffd = afml.ffd
    walk.side_labels = functools.partial(
        afml.side_labels,
        pt_mult=walk.BARRIER_MULT,
        sl_mult=walk.BARRIER_MULT,
        unit="horizon",
    )


class Model(afml.MetaModel):
    """The package's meta-model; logistic C other than 1 is the one addition (C 1 runs the package's own path)."""

    def __init__(self, kind: str, point: str):
        params = None
        if kind == "hgb" and HGB_POINTS[point] is not None:
            params = {**model.HGB_PARAMS, **HGB_POINTS[point]}
        super().__init__(kind, params)
        self.C = LOGISTIC_POINTS[point] if kind == "logistic" else None

    def fit(self, x: np.ndarray, y: np.ndarray, w: np.ndarray) -> "Model":
        if self.kind == "logistic" and self.C != 1.0:
            self.scaler = StandardScaler().fit(x)
            self.model = LogisticRegression(C=self.C, max_iter=1000)
            self.model.fit(self.scaler.transform(x), y, sample_weight=w)
            return self
        super().fit(x, y, w)
        return self


# ----------------------------------------------------------------------------- events
def build(synthetic: bool) -> tuple[dict, pd.DatetimeIndex, dict]:
    """Labelled events per primary (censored dropped), the calendar and the counts."""
    bind()
    if synthetic:
        data = walk.synthetic_panel(seed=1, n_names=24, n_days=4500)
    else:
        walk.CLOCK = CLOCK  # the loader cuts every read at the research clock
        data = walk.load_real()
        assert data["tr"].index.max() <= pd.Timestamp(CLOCK)
    cal = data["tr"].index
    events = walk.build_events(data, D)["events"]
    y0, _ = afml.first_oos_year(events, cal, walk.MIN_TRAIN, horizon=walk.HORIZON)
    assert y0 == walk.first_oos_year(events, cal)[0]
    lab = {
        p: events[p][~events[p]["censored"].astype(bool)].reset_index(drop=True)
        for p in PRIMARIES
    }
    counts = {
        "first_oos_year": int(y0),
        "calendar": [str(cal[0].date()), str(cal[-1].date())],
        "events": {p: int(len(events[p])) for p in PRIMARIES},
        "censored": {
            p: int(events[p]["censored"].astype(bool).sum()) for p in PRIMARIES
        },
        "labelled": {p: int(len(lab[p])) for p in PRIMARIES},
    }
    return lab, cal, counts


def arrays(t: pd.DataFrame, primary: str, cal: pd.DatetimeIndex, y0: int) -> dict:
    """Everything a task needs, as arrays; the training rows and weights per year are fixed by the spans alone."""
    p0, p1, col = (t[c].to_numpy(int) for c in ("p0", "p1", "col"))
    years = list(range(y0, cal[-1].year + 1))
    year = pd.DatetimeIndex(t["t0"]).year.to_numpy()
    train, weight, n_eff = {}, {}, {}
    for yr in years:
        i = np.flatnonzero(p1 < afml.year_start(cal, yr) - walk.EMBARGO)
        u = afml.average_uniqueness(col[i], p0[i], p1[i])
        train[yr], weight[yr], n_eff[yr] = i, u / np.nanmean(u), float(np.nansum(u))
    return {
        "x": t[walk.FEATURES[primary]].to_numpy(float),
        "y": t["meta"].to_numpy(int),
        "side": t["side"].to_numpy(int),
        "col": col,
        "p0": p0,
        "year": year,
        "years": years,
        "train": train,
        "weight": weight,
        "n_eff": n_eff,
    }


# ----------------------------------------------------------------------------- statistics
def auc(y: np.ndarray, p: np.ndarray) -> float:
    return (
        float(roc_auc_score(y, p))
        if len(y) and len(np.unique(y)) == 2
        else float("nan")
    )


def within(y: np.ndarray, p: np.ndarray, side: np.ndarray) -> dict:
    """Within-side AUC: the mean of the long and the short trades' AUC (G46, G52), unweighted like G49's read."""
    a_l, a_s = auc(y[side > 0], p[side > 0]), auc(y[side < 0], p[side < 0])
    ok = [a for a in (a_l, a_s) if np.isfinite(a)]
    return {
        "auc": float(np.mean(ok)) if ok else float("nan"),
        "auc_L": a_l,
        "auc_S": a_s,
    }


def log_loss(y: np.ndarray, p: np.ndarray) -> float:
    p = np.clip(p, 1e-12, 1 - 1e-12)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def reads(
    y: np.ndarray, p: np.ndarray, side: np.ndarray, base: float, tag: str
) -> dict:
    r = within(y, p, side)
    out = {f"{tag}_{k}": v for k, v in r.items()}
    out[f"{tag}_ll"] = log_loss(y, p)
    out[f"{tag}_ll_const"] = log_loss(y, np.full(len(y), base))
    return out


# ----------------------------------------------------------------------------- shuffles
def labels_for(d: dict, primary: str, scheme: str, draw: int) -> np.ndarray:
    """Real labels, or one shuffled draw; the same draw at every capacity point (common random numbers)."""
    if scheme == "real":
        return d["y"]
    rng = np.random.default_rng(
        [SEED, PRIMARIES.index(primary), SCHEMES.index(scheme), draw]
    )
    group = d["col"] * 2 + (d["side"] > 0)
    if scheme == "rotation":
        return afml.SideRotation(group, d["p0"]).draw(
            d["y"], float(rng.uniform(*U_RANGE))
        )
    out = afml.shuffle_within(d["y"], group, rng)
    assert np.array_equal(
        np.bincount(group, out.astype(float)), np.bincount(group, d["y"].astype(float))
    )
    return out


# ----------------------------------------------------------------------------- one task: a walk-forward
_D: dict = {}


def _init(paths: dict, cal_path: str, y0: int) -> None:
    cal = pd.DatetimeIndex(pd.read_parquet(cal_path)["date"])
    for p, path in paths.items():
        _D[p] = arrays(pd.read_parquet(path), p, cal, y0)


def task(spec: tuple) -> dict:
    """One walk-forward (plan s.2-3): per year, in-sample and out-of-sample reads of the same model."""
    primary, kind, point, scheme, draw = spec
    d = _D[primary]
    y = labels_for(d, primary, scheme, draw)
    rows, oos = [], np.full(len(y), np.nan)
    t0 = time.time()
    for yr in d["years"]:
        tr, w = d["train"][yr], d["weight"][yr]
        te = np.flatnonzero(d["year"] == yr)
        m = Model(kind, point).fit(d["x"][tr], y[tr], w)
        p_in, p_out = m.predict(d["x"][tr]), m.predict(d["x"][te])
        base = float(np.average(y[tr], weights=w))
        row = {
            "year": yr,
            "n_train": int(len(tr)),
            "n_eff": float(d["n_eff"][yr]),
            "n_test": int(len(te)),
        }
        row |= {
            "train_base": base,
            "test_base": float(y[te].mean()) if len(te) else float("nan"),
        }
        row |= reads(y[tr], p_in, d["side"][tr], base, "is")
        row |= reads(y[te], p_out, d["side"][te], base, "oos")
        rows.append(row)
        oos[te] = p_out
    m = np.isfinite(oos)
    pooled = within(y[m], oos[m], d["side"][m])
    return {
        "spec": spec,
        "rows": rows,
        "pooled": pooled,
        "oos": oos if scheme == "real" else None,
        "seconds": time.time() - t0,
    }


def task_list(n_g49: int, n_other: int) -> list:
    specs = []
    for p in PRIMARIES:
        for kind in ("hgb", "logistic"):
            for point in POINTS[kind]:
                g49 = point == G49_POINT[kind]
                specs.append((p, kind, point, "real", 0))
                specs += [
                    (p, kind, point, "rotation", k)
                    for k in range(n_g49 if g49 else n_other)
                ]
                if g49:
                    specs += [(p, kind, point, "permutation", k) for k in range(n_g49)]
    return specs


def run_tasks(
    specs: list, paths: dict, cal_path: Path, y0: int, workers: int, log=print
) -> list:
    specs = sorted(specs, key=lambda s: -COST[s[2]])
    out, t0 = [], time.time()
    with ProcessPoolExecutor(
        workers, initializer=_init, initargs=(paths, str(cal_path), y0)
    ) as ex:
        futures = [ex.submit(task, s) for s in specs]
        for k, f in enumerate(as_completed(futures), 1):
            out.append(f.result())
            if k % 10 == 0 or k == len(specs):
                log(f"  tasks {k}/{len(specs)} done, {time.time() - t0:.0f} s")
    return out


# ----------------------------------------------------------------------------- summaries and reading rules
def rows_frame(results: list) -> pd.DataFrame:
    recs = []
    for r in results:
        p, kind, point, scheme, draw = r["spec"]
        key = {
            "primary": p,
            "model": kind,
            "point": point,
            "scheme": scheme,
            "draw": draw,
        }
        recs += [{**key, **row} for row in r["rows"]]
        recs.append(
            {**key, "year": "pooled", **{f"oos_{k}": v for k, v in r["pooled"].items()}}
        )
    return pd.DataFrame(recs)


def curve(rows: pd.DataFrame) -> dict:
    """Per primary x model x point: IS, OOS, pooled OOS, the shuffled floor, the paired SE against G49's point."""
    yearly = rows[rows["year"] != "pooled"].copy()
    yearly["year"] = yearly["year"].astype(int)
    pooled = rows[rows["year"] == "pooled"]
    out = {}
    for p in PRIMARIES:
        for kind in ("hgb", "logistic"):
            real = yearly[
                (yearly.primary == p)
                & (yearly.model == kind)
                & (yearly.scheme == "real")
            ]
            ref = real[real.point == G49_POINT[kind]].set_index("year")["oos_auc"]
            pts = {}
            for point in POINTS[kind]:
                r = real[real.point == point].set_index("year")
                rot = yearly[
                    (yearly.primary == p)
                    & (yearly.model == kind)
                    & (yearly.point == point)
                    & (yearly.scheme == "rotation")
                ]
                by_draw = rot.groupby("draw")[["is_auc", "oos_auc"]].mean()
                diff = (r["oos_auc"] - ref).dropna()
                pr = pooled[
                    (pooled.primary == p)
                    & (pooled.model == kind)
                    & (pooled.point == point)
                ]
                pts[point] = {
                    "is": float(r["is_auc"].mean()),
                    "oos": float(r["oos_auc"].mean()),
                    "gap": float(r["is_auc"].mean() - r["oos_auc"].mean()),
                    "oos_pooled": float(pr[pr.scheme == "real"]["oos_auc"].iloc[0]),
                    "is_ll_gain": float((r["is_ll_const"] - r["is_ll"]).mean()),
                    "oos_ll_gain": float((r["oos_ll_const"] - r["oos_ll"]).mean()),
                    "oos_minus_g49": float(diff.mean()),
                    "se_vs_g49": float(diff.std(ddof=1) / np.sqrt(len(diff)))
                    if len(diff) > 1
                    else float("nan"),
                    "rotation_draws": int(len(by_draw)),
                    "rotation_is_mean": float(by_draw["is_auc"].mean()),
                    "rotation_is_min": float(by_draw["is_auc"].min()),
                    "rotation_is_max": float(by_draw["is_auc"].max()),
                    "rotation_is_sd": float(by_draw["is_auc"].std(ddof=1))
                    if len(by_draw) > 1
                    else float("nan"),
                    "rotation_oos_mean": float(by_draw["oos_auc"].mean()),
                    "rotation_oos_min": float(by_draw["oos_auc"].min()),
                    "rotation_oos_max": float(by_draw["oos_auc"].max()),
                }
                if point == G49_POINT[kind]:
                    perm = (
                        yearly[
                            (yearly.primary == p)
                            & (yearly.model == kind)
                            & (yearly.point == point)
                            & (yearly.scheme == "permutation")
                        ]
                        .groupby("draw")[["is_auc", "oos_auc"]]
                        .mean()
                    )
                    pts[point] |= {
                        "permutation_draws": int(len(perm)),
                        "permutation_is_mean": float(perm["is_auc"].mean()),
                        "permutation_is_min": float(perm["is_auc"].min()),
                        "permutation_is_max": float(perm["is_auc"].max()),
                        "permutation_oos_mean": float(perm["oos_auc"].mean()),
                    }
            out[f"{p}/{kind}"] = pts
    return out


def rules(cv_: dict) -> dict:
    """Plan s.8, per primary x model family."""
    out = {}
    for key, pts in cv_.items():
        kind = key.split("/")[1]
        names = POINTS[kind]
        g = G49_POINT[kind]
        higher = names[names.index(g) + 1 :]
        top = names[-1]
        a = any(
            pts[n]["oos_minus_g49"] > max(2 * pts[n]["se_vs_g49"], MIN_GAIN)
            for n in higher
        )
        b = (
            pts[g]["gap"] >= FAR
            and pts[top]["oos_minus_g49"] < -2 * pts[top]["se_vs_g49"]
        )
        c = abs(pts[g]["is"] - pts[g]["rotation_is_mean"]) <= SAME and all(
            pts[n]["oos"] < NEAR_HALF for n in names
        )
        out[key] = {
            "a_underfit": bool(a),
            "b_overfit": bool(b),
            "c_too_little_signal": bool(c),
            "verdict": "c" if c else "a" if a else "b" if b else "none",
            "inputs": {
                "higher_points": higher,
                "oos_gain_vs_g49_over_2se": {
                    n: [pts[n]["oos_minus_g49"], 2 * pts[n]["se_vs_g49"]]
                    for n in higher
                },
                "gap_at_g49": pts[g]["gap"],
                "top_point": top,
                "is_minus_rotation_floor_at_g49": pts[g]["is"]
                - pts[g]["rotation_is_mean"],
                "max_oos_over_points": max(pts[n]["oos"] for n in names),
            },
        }
    return out


def reproduction(results: list, root: Path = G49_DIR) -> dict:
    """G59's real run at G49's points against G49's saved yearly long and short AUCs, 2006-2020 (plan s.7)."""
    out = {}
    for r in results:
        p, kind, point, scheme, _ = r["spec"]
        if scheme != "real" or point != G49_POINT[kind]:
            continue
        saved = pd.read_csv(root / "data" / p / "auc.csv")
        saved = saved[(saved["model"] == kind) & saved["side"].isin(["long", "short"])]
        saved = saved[saved["span"].str.fullmatch(r"\d{4}")]
        saved = saved[saved["span"].astype(int) <= 2020]
        mine = {row["year"]: row for row in r["rows"]}
        gaps = []
        for _, s in saved.iterrows():
            row = mine[int(s["span"])]
            gaps.append(
                abs(row["oos_auc_L" if s["side"] == "long" else "oos_auc_S"] - s["auc"])
            )
        out[f"{p}/{kind}"] = {
            "rows_compared": len(gaps),
            "rows_not_bit_equal": int(np.sum(np.array(gaps) > 0)),
            "max_abs_gap": float(max(gaps)),
        }
    return out


def learning(root: Path = G49_DIR) -> dict:
    """OOS within-side AUC by walk-forward year against n_train, from G49's saved files, 2006-2020 (plan s.6)."""
    out = {}
    for p in PRIMARIES:
        fits = pd.read_csv(root / "data" / p / "fits.csv").set_index("year")["n_train"]
        a = pd.read_csv(root / "data" / p / "auc.csv")
        a = a[a["span"].str.fullmatch(r"\d{4}") & a["side"].isin(["long", "short"])]
        a = a[a["span"].astype(int) <= 2020]
        for kind in walk.MODELS:
            w = a[a["model"] == kind].pivot(index="span", columns="side", values="auc")
            w.index = w.index.astype(int)
            ws = w[["long", "short"]].mean(axis=1)
            n = fits.reindex(ws.index)
            rho = spearmanr(n, ws)
            slope = np.polyfit(n / 1e4, ws, 1)[0]
            out[f"{p}/{kind}"] = {
                "years": [int(y) for y in ws.index],
                "n_train": [int(v) for v in n],
                "oos_within_auc": [float(v) for v in ws],
                "spearman_rho": float(rho.statistic),
                "spearman_p": float(rho.pvalue),
                "slope_per_10k": float(slope),
            }
    return out


# ----------------------------------------------------------------------------- run bookkeeping
def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()


def sgt() -> str:
    return datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")


def record_looks(commit: str) -> list:
    """Plan s.9: one row for the re-read at G49's settings (not a look), one diagnostic look per new setting."""
    rows = json.loads(LOOKS.read_text()) if LOOKS.exists() else []
    n0 = len(rows)
    new = [
        {
            "n": n0 + 1,
            "time_sgt": sgt(),
            "goal": "G59",
            "kind": "re-read, not a look",
            "what": "G49's meta-models at G49's settings (HGB d3, logistic C 1), both primaries: out of sample "
            "2006-2021 as recorded by G49, plus in-sample and shuffled-label reads",
            "data_to": CLOCK,
            "commit": commit,
        }
    ]
    for p in PRIMARIES:
        for kind in ("hgb", "logistic"):
            for point in POINTS[kind]:
                if point == G49_POINT[kind]:
                    continue
                new.append(
                    {
                        "n": n0 + len(new) + 1,
                        "time_sgt": sgt(),
                        "goal": "G59",
                        "kind": "diagnostic look",
                        "what": f"{p}, {kind} {point}: out-of-sample within-side AUC 2006-2021 (yearly walk-forward); "
                        "changes no verdict, no card may cite it",
                        "data_to": CLOCK,
                        "commit": commit,
                    }
                )
    LOOKS.write_text(json.dumps(rows + new, indent=1, ensure_ascii=False) + "\n")
    return new


def write_rows(rows: pd.DataFrame, path: Path) -> None:
    with open(path, "wb") as raw, gzip.GzipFile(
        fileobj=raw, mode="wb", mtime=0, filename=""
    ) as gz:
        gz.write(rows.to_csv(index=False, float_format="%.10g").encode())


def env() -> dict:
    import sklearn

    return {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "scikit_learn": sklearn.__version__,
    }


def execute(
    synthetic: bool, out_dir: Path, workers: int, n_g49: int, n_other: int, log=print
) -> dict:
    t_start = time.time()
    lab, cal, counts = build(synthetic)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for p in PRIMARIES:
        paths[p] = str(out_dir / f"events_{p}.parquet")
        lab[p].to_parquet(paths[p])
    cal_path = out_dir / "calendar.parquet"
    pd.DataFrame({"date": cal}).to_parquet(cal_path)
    y0 = counts["first_oos_year"]
    log(f"events built ({time.time() - t_start:.0f} s); first out-of-sample year {y0}")
    specs = task_list(n_g49, n_other)
    first = [s for s in specs if s[3] == "real" and s[2] == G49_POINT[s[1]]]
    res = run_tasks(first, paths, cal_path, y0, workers, log)
    repro = None if synthetic else reproduction(res)
    if repro is not None and max(v["max_abs_gap"] for v in repro.values()) > 1e-4:
        (out_dir / "reproduction.json").write_text(json.dumps(repro, indent=1))
        raise SystemExit(
            f"stopped: G49's yearly AUCs not reproduced, see {out_dir / 'reproduction.json'}"
        )
    res += run_tasks(
        [s for s in specs if s not in first], paths, cal_path, y0, workers, log
    )
    rows = rows_frame(res)
    cv_ = curve(rows)
    for r in res:
        if r["oos"] is not None:
            p, kind, point, _, _ = r["spec"]
            np.save(out_dir / f"oos_{p}_{kind}_{point}.npy", r["oos"])
    return {
        "rows": rows,
        "summary": {
            "goal": "G59",
            "nature": "diagnostic: no trial, no spec, precheck or ledger row; training data to 2021-12-31 only",
            "data": "synthetic random-walk panel (selftest)"
            if synthetic
            else "real: G49's 104 core ETFs to 2021-12-31",
            "counts": counts,
            "settings": {
                "hgb_points": {
                    k: (v if v is not None else "G49") for k, v in HGB_POINTS.items()
                },
                "hgb_base": model.HGB_PARAMS,
                "logistic_points": LOGISTIC_POINTS,
                "draws": {"g49_points": n_g49, "other_points": n_other},
                "rotation_u_range": list(U_RANGE),
                "seed": SEED,
                "rules": {
                    "far": FAR,
                    "same": SAME,
                    "near_half": NEAR_HALF,
                    "min_gain": MIN_GAIN,
                },
            },
            "reproduction": repro,
            "curve": cv_,
            "rules": rules(cv_),
            "learning": learning() if not synthetic else None,
            "env": env(),
            "seconds": round(time.time() - t_start, 1),
            "task_seconds": {
                k: round(
                    float(np.sum([r["seconds"] for r in res if r["spec"][2] == k])), 1
                )
                for k in COST
            },
        },
    }


# ----------------------------------------------------------------------------- page
def page(summary: dict, rows: pd.DataFrame, path: Path) -> None:
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots

    names = {"trend": "趋势主信号", "reversion": "布林回归主信号"}
    labels_json = HERE / "insample_g59_labels.json"
    ref_g46 = (
        json.loads(labels_json.read_text())["random_price_reference_g46"]
        if labels_json.exists()
        else None
    )
    fig = make_subplots(
        rows=2,
        cols=2,
        subplot_titles=[
            f"{names[p]} · {m}" for p in PRIMARIES for m in ("HGB（深度轴）", "逻辑回归（C 轴）")
        ],
        horizontal_spacing=0.08,
        vertical_spacing=0.14,
    )
    colours = {
        "is": "#c0392b",
        "oos": "#1f6feb",
        "floor": "#7f8c8d",
        "floor_oos": "#b0b7bf",
    }
    for i, p in enumerate(PRIMARIES, 1):
        for j, kind in enumerate(("hgb", "logistic"), 1):
            pts = summary["curve"][f"{p}/{kind}"]
            xs = [n + (" (G49)" if n == G49_POINT[kind] else "") for n in POINTS[kind]]
            get = lambda k: [pts[n][k] for n in POINTS[kind]]  # noqa: E731
            show = i == 1 and j == 1
            fig.add_trace(
                go.Scatter(
                    x=xs,
                    y=get("is"),
                    name="样本内 · 真实标签",
                    mode="lines+markers",
                    line=dict(color=colours["is"]),
                    showlegend=show,
                    legendgroup="is",
                ),
                row=i,
                col=j,
            )
            fig.add_trace(
                go.Scatter(
                    x=xs,
                    y=get("oos"),
                    name="样本外 · 真实标签（按年前推）",
                    mode="lines+markers",
                    line=dict(color=colours["oos"]),
                    showlegend=show,
                    legendgroup="oos",
                ),
                row=i,
                col=j,
            )
            lo, hi, mid = (
                get("rotation_is_min"),
                get("rotation_is_max"),
                get("rotation_is_mean"),
            )
            fig.add_trace(
                go.Scatter(
                    x=xs,
                    y=mid,
                    name="样本内 · 打乱标签（对照，均值与最小–最大）",
                    mode="lines+markers",
                    line=dict(color=colours["floor"], dash="dash"),
                    showlegend=show,
                    legendgroup="floor",
                    error_y=dict(
                        type="data",
                        symmetric=False,
                        array=np.subtract(hi, mid),
                        arrayminus=np.subtract(mid, lo),
                    ),
                ),
                row=i,
                col=j,
            )
            fig.add_trace(
                go.Scatter(
                    x=xs,
                    y=get("rotation_oos_mean"),
                    name="样本外 · 打乱标签（对照）",
                    mode="lines",
                    line=dict(color=colours["floor_oos"], dash="dot"),
                    showlegend=show,
                    legendgroup="floor_oos",
                ),
                row=i,
                col=j,
            )
            fig.add_hline(
                y=0.5, line=dict(color="#444", width=1, dash="dot"), row=i, col=j
            )
            ref = (ref_g46 or {}).get(f"{p}/{kind}")
            if ref:
                g = POINTS[kind].index(G49_POINT[kind])
                fig.add_trace(
                    go.Scatter(
                        x=[xs[g]],
                        y=[ref["within_auc_mean"]],
                        mode="markers",
                        marker=dict(symbol="diamond", size=11, color="#8e44ad"),
                        name="样本外 · 随机价格世界（合成，G46 强度 0，60 个，均值与 5%–95%）",
                        showlegend=show,
                        legendgroup="g46",
                        error_y=dict(
                            type="data",
                            symmetric=False,
                            array=[ref["within_auc_q95"] - ref["within_auc_mean"]],
                            arrayminus=[ref["within_auc_mean"] - ref["within_auc_q05"]],
                        ),
                    ),
                    row=i,
                    col=j,
                )
    fig.update_yaxes(title_text="同侧 AUC（多空各算再平均）")
    fig.update_layout(
        height=820,
        template="plotly_white",
        title=dict(text="G59 容量曲线：样本内、样本外与打乱标签（诊断，非试验；真实数据训练段 2006–2021）", x=0.01),
        legend=dict(orientation="h", y=-0.08),
        margin=dict(t=90, l=60, r=20, b=80),
    )
    yearly = rows[(rows["year"] != "pooled") & (rows["scheme"] == "real")].copy()
    yearly["year"] = yearly["year"].astype(int)
    rot = rows[(rows["year"] != "pooled") & (rows["scheme"] == "rotation")].copy()
    rot["year"] = rot["year"].astype(int)
    fig2 = make_subplots(
        rows=2,
        cols=2,
        subplot_titles=[
            f"{names[p]} · {k}" for p in PRIMARIES for k in ("HGB d3", "逻辑回归 C 1")
        ],
        vertical_spacing=0.14,
        specs=[[{"secondary_y": True}] * 2] * 2,
    )
    for i, p in enumerate(PRIMARIES, 1):
        for j, kind in enumerate(("hgb", "logistic"), 1):
            g = G49_POINT[kind]
            r = yearly[
                (yearly.primary == p) & (yearly.model == kind) & (yearly.point == g)
            ].sort_values("year")
            f = (
                rot[(rot.primary == p) & (rot.model == kind) & (rot.point == g)]
                .groupby("year")["is_auc"]
                .mean()
            )
            show = i == 1 and j == 1
            fig2.add_trace(
                go.Scatter(
                    x=r["year"],
                    y=r["is_auc"],
                    name="样本内 · 真实",
                    line=dict(color=colours["is"]),
                    showlegend=show,
                    legendgroup="is",
                ),
                row=i,
                col=j,
            )
            fig2.add_trace(
                go.Scatter(
                    x=r["year"],
                    y=r["oos_auc"],
                    name="样本外 · 真实",
                    line=dict(color=colours["oos"]),
                    showlegend=show,
                    legendgroup="oos",
                ),
                row=i,
                col=j,
            )
            fig2.add_trace(
                go.Scatter(
                    x=f.index,
                    y=f.values,
                    name="样本内 · 打乱（20 次均值）",
                    line=dict(color=colours["floor"], dash="dash"),
                    showlegend=show,
                    legendgroup="floor",
                ),
                row=i,
                col=j,
            )
            fig2.add_trace(
                go.Bar(
                    x=r["year"],
                    y=r["n_train"],
                    name="训练标签数（右轴）",
                    marker_color="rgba(0,0,0,0.08)",
                    showlegend=show,
                    legendgroup="n",
                ),
                row=i,
                col=j,
                secondary_y=True,
            )
    fig2.update_layout(
        height=760,
        template="plotly_white",
        legend=dict(orientation="h", y=-0.08),
        title=dict(text="G49 设定下逐年：每年的模型在自己训练过的行上（样本内）与下一年（样本外）", x=0.01),
        margin=dict(t=90, l=60, r=20, b=80),
    )
    lc = summary["learning"] or {}
    fig3 = make_subplots(rows=1, cols=2, subplot_titles=[names[p] for p in PRIMARIES])
    for j, p in enumerate(PRIMARIES, 1):
        for kind, colour in (("logistic", "#1f6feb"), ("hgb", "#c0392b")):
            v = lc.get(f"{p}/{kind}")
            if not v:
                continue
            fig3.add_trace(
                go.Scatter(
                    x=v["n_train"],
                    y=v["oos_within_auc"],
                    mode="markers+text",
                    text=[str(y)[2:] for y in v["years"]],
                    textposition="top center",
                    name=f"{kind}（ρ {v['spearman_rho']:+.2f}）",
                    marker=dict(color=colour),
                ),
                row=1,
                col=j,
            )
    fig3.update_xaxes(title_text="训练标签数")
    fig3.update_yaxes(title_text="样本外同侧 AUC")
    fig3.update_layout(
        height=430,
        template="plotly_white",
        title=dict(text="学习曲线（G49 存档，2006–2020，不重拟合）", x=0.01),
        margin=dict(t=80, l=60, r=20, b=60),
    )
    head = (
        "<p style='font:14px sans-serif;max-width:1100px'>【真实数据 · 训练段到 2021-12-31】诊断，不是试验；不改任何结论，"
        "任何卡片不得引用。打乱标签的线是对照（同一 ETF × 方向内把标签按时间整体轮转），不是研究结果。"
        "来源：<code>insample_g59.json</code>、<code>insample_g59_rows.csv.gz</code>（G59）；学习曲线来自 G49 存档。</p>"
        "<p style='font:14px sans-serif;max-width:1100px'>读法：红线（样本内）高出灰虚线（同一模型在打乱标签上的样本内）的部分，"
        "才是模型从真实标签里学到的东西；蓝线（样本外）高出灰点线（打乱标签的样本外）的部分，才是能带到下一年的东西。"
        "紫色菱形【合成 · 随机价格】是 G46 存档的强度 0 世界（价格是随机游走，没有任何可学的规律，训练段到 2021，60 个世界）"
        "上同一设定的样本外 AUC，均值与 5%–95%：真实的蓝点要高出它才算有东西。注意 G46 的回归主信号在下一个收盘进场，"
        "G49/G59 在事件当天收盘进场，两者不完全相同。来源：<code>insample_g59_labels.json</code>。</p>"
    )
    parts = [
        fig.to_html(full_html=False, include_plotlyjs=True, div_id="g59-capacity"),
        fig2.to_html(full_html=False, include_plotlyjs=False, div_id="g59-yearly"),
        fig3.to_html(full_html=False, include_plotlyjs=False, div_id="g59-learning"),
    ]
    html = (
        "<!DOCTYPE html><html lang='zh'><head><meta charset='utf-8'><title>G59 样本内与样本外</title></head><body>"
        + head
        + "".join(parts)
        + "</body></html>"
    )
    # the repo's hooks strip trailing whitespace (some sits inside plotly.js) and want a final newline: write it so
    path.write_text("\n".join(line.rstrip() for line in html.split("\n")) + "\n")


# ----------------------------------------------------------------------------- commands
def cmd_selftest(args) -> None:
    out = Path(args.out)
    res = execute(True, out, args.workers, 2, 1)
    res["rows"].to_csv(out / "rows.csv", index=False)
    (out / "summary.json").write_text(json.dumps(res["summary"], indent=1, default=str))
    page(res["summary"], res["rows"], out / "page.html")
    # timing of the costliest fit on a training-set-sized random frame (no real data)
    rng = np.random.default_rng(0)
    x, y = rng.standard_normal((42_000, 7)), rng.integers(0, 2, 42_000)
    for point in ("d3", "d5", "d8"):
        t0 = time.time()
        Model("hgb", point).fit(x, y, np.ones(len(y)))
        print(f"timing {point}: {time.time() - t0:.1f} s for 42,000 rows")
    print(out / "summary.json")


def cmd_run(args) -> None:
    if SUMMARY.exists() or ROWS.exists():
        raise SystemExit(
            f"refused: G59 has run (outputs exist: {SUMMARY.name}); plan s.9: one run"
        )
    dirty = git("status", "--porcelain", "--", str(HERE.relative_to(ROOT)))
    if dirty:
        raise SystemExit(f"refused: uncommitted changes in the theme folder:\n{dirty}")
    commit = git("rev-parse", "HEAD")
    record_looks(commit)  # before any fit (plan s.9)
    res = execute(False, OUT, args.workers, N_DRAWS_G49, N_DRAWS_OTHER)
    res["summary"]["commit"] = commit
    res["summary"]["run_sgt"] = sgt()
    write_rows(res["rows"], ROWS)
    SUMMARY.write_text(json.dumps(res["summary"], indent=1, default=str) + "\n")
    print(SUMMARY)
    print(ROWS)
    print(LOOKS)


def cmd_page(args) -> None:
    summary = json.loads(SUMMARY.read_text())
    rows = pd.read_csv(ROWS)
    page(summary, rows, PAGE)
    print(PAGE)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("selftest")
    s.add_argument("--out", default=str(OUT.parent / "g59_selftest"))
    s.add_argument("-w", "--workers", type=int, default=WORKERS)
    r = sub.add_parser("run")
    r.add_argument("-w", "--workers", type=int, default=WORKERS)
    sub.add_parser("page")
    args = ap.parse_args()
    {"selftest": cmd_selftest, "run": cmd_run, "page": cmd_page}[args.cmd](args)


if __name__ == "__main__":
    main()
