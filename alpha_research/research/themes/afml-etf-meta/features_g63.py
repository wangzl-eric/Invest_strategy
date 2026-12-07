# 2026-12-07: created by researcher afml-etf-meta, goal G63 (diagnostic study, not a trial; DX92). Plan: features_g63.md.
"""G63: features, not models. G49's meta-models, settings, label and walk-forward held fixed; one feature family added.

Families (plan s.3): A cross-asset state, B macro state and surprise; C (COT) left out until G61 verifies the data.
Inputs come from the research lake only (``load_bundle``: PIT, availability-dated, no network). Run from the repo
root with PYTHONPATH=.:

    python alpha_research/research/themes/afml-etf-meta/features_g63.py build   # family columns, no fit
    python alpha_research/research/themes/afml-etf-meta/features_g63.py run     # looks, baseline check, fits
    python alpha_research/research/themes/afml-etf-meta/features_g63.py page    # the figure, from saved outputs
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

import json  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from concurrent.futures import ProcessPoolExecutor, as_completed  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import yaml  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import insample_g59 as G  # noqa: E402  (G59: models, walk-forward arrays, reads, shuffles)

walk = G.walk
ROOT = G.ROOT
CLOCK = G.CLOCK
OUT = ROOT / "data" / "ml_deliverables" / "g63"
SUMMARY = HERE / "features_g63.json"
ROWS = HERE / "features_g63_rows.csv.gz"
PAGE = HERE / "features_g63.html"
LOOKS = HERE / "looks.json"
G59_LABELS = HERE / "insample_g59_labels.json"
N_DRAWS = 20
MIN_GAIN = 0.01
ROWS_PRECISION = 5.0e-11 * (1 + 1e-6)  # G59's rows file keeps 10 significant digits
POINT = {"hgb": "d3", "logistic": "C1"}  # G49's settings
BASE = {p: list(walk.FEATURES[p]) for p in G.PRIMARIES}
FAMILIES = {
    "A": [
        "class_mom63",
        "class_vol_ratio",
        "usdjpy_chg63",
        "dgs10_chg63",
        "slope_2s10s",
        "credit_chg63",
        "vix_log",
    ],
    "B": [
        "unrate_chg3",
        "payems_surprise",
        "claims_ratio",
        "core_cpi_impulse",
        "indpro_yoy",
        "dff_chg126",
    ],
}
FAMILY_NAME = {"base": "G49 基线", "A": "A 跨资产状态", "B": "B 宏观状态与意外"}
FRED_IDS = [
    "DEXJPUS",
    "DGS10",
    "T10Y2Y",
    "BAA10Y",
    "VIXCLS",
    "UNRATE",
    "PAYEMS",
    "ICSA",
    "CPILFESL",
    "INDPRO",
    "DFF",
]
CLASS = {
    **dict.fromkeys(
        "ust_short ust_belly ust_intermediate ust_long ust_strips tips mbs munis us_aggregate".split(),
        "rates",
    ),
    **dict.fromkeys(
        "ig_credit hy_credit em_debt_usd em_local_debt floating_rate bank_loans convertibles preferreds".split(),
        "credit",
    ),
    **dict.fromkeys(
        "gold silver crude_oil copper agriculture broad_commodity natural_gas wheat platinum palladium".split(),
        "commodity",
    ),
}


# ----------------------------------------------------------------------------- family columns (plan s.3)
def class_of() -> dict:
    u = yaml.safe_load(open(ROOT / "config" / "universe" / "core_etfs.yaml"))
    return {
        e["ticker"]: CLASS.get(e["bucket"], "equity")
        for e in u["etfs"]
        if e["role"] == "core"
    }


def class_state(tr: pd.DataFrame) -> tuple[dict, dict]:
    """Per asset class and for all ETFs: mean 63-session log return, log(mean vol 21 / mean vol 252)."""
    cls = class_of()
    lt = np.log(tr)
    r = lt.diff()
    mom = lt - lt.shift(63)
    v21 = r.rolling(21, min_periods=21).std()
    v252 = r.rolling(252, min_periods=126).std()
    both = v21.notna() & v252.notna()
    groups = {c: [t for t in tr.columns if cls.get(t) == c] for c in set(cls.values())}
    groups["all"] = list(tr.columns)
    m_out, v_out = {}, {}
    for c, members in groups.items():
        m_out[c] = mom[members].mean(axis=1)
        v_out[c] = np.log(
            v21[members].where(both[members]).mean(axis=1)
            / v252[members].where(both[members]).mean(axis=1)
        )
    return m_out, v_out


def daily(s: pd.Series, cal: pd.DatetimeIndex) -> pd.Series:
    """An availability-dated series carried to each session: the last value available on or before it."""
    return s.reindex(cal.union(s.index)).ffill().reindex(cal)


def macro_state(cal: pd.DatetimeIndex) -> tuple[pd.DataFrame, dict]:
    from alpha_research.signals.bundle import load_bundle
    from alpha_research.signals.spec import SignalInput

    b = load_bundle(
        [SignalInput(kind="fred", ids=FRED_IDS)],
        research_clock=CLOCK,
        start="1990-01-01",
    )
    m = b.macro()
    assert m.index.max() <= pd.Timestamp(CLOCK)
    s = {}
    for i in FRED_IDS:
        x = m[i].dropna().sort_index()
        assert x.index.is_unique, i
        s[i] = x
    d = {
        i: daily(s[i], cal)
        for i in ("DEXJPUS", "DGS10", "T10Y2Y", "BAA10Y", "VIXCLS", "DFF")
    }
    f = pd.DataFrame(index=cal)
    f["usdjpy_chg63"] = np.log(d["DEXJPUS"]) - np.log(d["DEXJPUS"].shift(63))
    f["dgs10_chg63"] = d["DGS10"] - d["DGS10"].shift(63)
    f["slope_2s10s"] = d["T10Y2Y"]
    f["credit_chg63"] = d["BAA10Y"] - d["BAA10Y"].shift(63)
    f["vix_log"] = np.log(d["VIXCLS"])
    u = s["UNRATE"]
    f["unrate_chg3"] = daily(u - u.shift(3), cal)
    dp = s["PAYEMS"].diff()
    prior = dp.shift(1).rolling(12, min_periods=12)
    f["payems_surprise"] = daily(((dp - prior.mean()) / prior.std()).clip(-5, 5), cal)
    c = s["ICSA"]
    f["claims_ratio"] = daily(np.log(c.rolling(4).mean() / c.rolling(52).mean()), cal)
    y = np.log(s["CPILFESL"]) - np.log(s["CPILFESL"].shift(12))
    f["core_cpi_impulse"] = daily(y - y.shift(3), cal)
    f["indpro_yoy"] = daily(np.log(s["INDPRO"]) - np.log(s["INDPRO"].shift(12)), cal)
    f["dff_chg126"] = d["DFF"] - d["DFF"].shift(126)
    first = {i: str(s[i].index[0].date()) for i in FRED_IDS}
    return f, first


def cmd_build(_args=None) -> dict:
    """Family columns joined to G59's saved event tables (same rows, same order); no label is read, no fit."""
    walk.CLOCK = CLOCK
    data = walk.load_real()
    tr = data["tr"]
    cal = tr.index
    assert cal[-1] <= pd.Timestamp(CLOCK)
    saved_cal = pd.DatetimeIndex(pd.read_parquet(G.OUT / "calendar.parquet")["date"])
    assert cal.equals(saved_cal), "the calendar differs from G59's"
    mom, vol = class_state(tr)
    macro, first = macro_state(cal)
    cls = class_of()
    OUT.mkdir(parents=True, exist_ok=True)
    stats = {"fred_first_available": first, "fallback": {}, "events": {}}
    for p in G.PRIMARIES:
        ev = pd.read_parquet(G.OUT / f"events_{p}.parquet")
        t0 = pd.DatetimeIndex(ev["t0"])
        assert t0.isin(cal).all() and t0.max() <= pd.Timestamp(CLOCK)
        own = ev["ticker"].map(cls).to_numpy()
        steps = {}
        for name, frame in (("class_mom63", mom), ("class_vol_ratio", vol)):
            wide = pd.DataFrame(frame)
            ci = wide.columns.get_indexer(own)
            assert (ci >= 0).all(), "an event's ETF has no asset class"
            val = wide.to_numpy()[wide.index.get_indexer(t0), ci]
            n_class = int(np.isfinite(val).sum())
            fill = frame["all"].reindex(t0).to_numpy()
            val = np.where(np.isfinite(val), val, fill)
            n_all = int(np.isfinite(val).sum()) - n_class
            n_zero = int((~np.isfinite(val)).sum())
            ev[name] = np.where(np.isfinite(val), val, 0.0)
            steps[name] = {"class": n_class, "all_etfs": n_all, "zero": n_zero}
        for col in FAMILIES["A"][2:] + FAMILIES["B"]:
            ev[col] = macro[col].reindex(t0).to_numpy()
        cols = FAMILIES["A"] + FAMILIES["B"]
        bad = {c: int((~np.isfinite(ev[c].to_numpy(float))).sum()) for c in cols}
        assert not any(bad.values()), f"{p}: missing family values {bad}"
        ev.to_parquet(OUT / f"events_{p}.parquet")
        stats["fallback"][p] = steps
        stats["events"][p] = {
            "n": int(len(ev)),
            "first_t0": str(t0.min().date()),
            "describe": {
                c: {
                    k: round(float(v), 4)
                    for k, v in ev[c].describe(percentiles=[0.05, 0.5, 0.95]).items()
                    if k != "count"
                }
                for c in cols
            },
        }
    pd.DataFrame({"date": cal}).to_parquet(OUT / "calendar.parquet")
    (OUT / "build.json").write_text(json.dumps(stats, indent=1) + "\n")
    print(json.dumps({p: stats["fallback"][p] for p in G.PRIMARIES}))
    return stats


# ----------------------------------------------------------------------------- tasks
_X: dict = {}


def _init(paths: dict, cal_path: str, y0: int) -> None:
    cal = pd.DatetimeIndex(pd.read_parquet(cal_path)["date"])
    for p, path in paths.items():
        t = pd.read_parquet(path)
        for fam in ("base", "A", "B"):
            walk.FEATURES[p] = BASE[p] + ([] if fam == "base" else FAMILIES[fam])
            _X[(p, fam)] = G.arrays(t, p, cal, y0)
        walk.FEATURES[p] = list(BASE[p])


def task(spec: tuple) -> dict:
    """spec = (family, primary, model, point, scheme, draw): G59's walk-forward on that family's features."""
    fam, rest = spec[0], tuple(spec[1:])
    G._D[rest[0]] = _X[(rest[0], fam)]
    r = G.task(rest)
    r["spec"] = spec
    r.pop("oos", None)
    return r


def run_tasks(specs, paths, cal_path, y0, log) -> list:
    res, t0 = [], time.time()
    with ProcessPoolExecutor(
        G.WORKERS, initializer=_init, initargs=(paths, str(cal_path), y0)
    ) as ex:
        futures = [
            ex.submit(task, s) for s in sorted(specs, key=lambda s: s[2] != "hgb")
        ]
        for k, f in enumerate(as_completed(futures), 1):
            res.append(f.result())
            if k % 20 == 0 or k == len(specs):
                log(f"  tasks {k}/{len(specs)} done, {time.time() - t0:.0f} s")
    return res


def frame(res: list) -> pd.DataFrame:
    keys = ("family", "primary", "model", "point", "scheme", "draw")
    out = []
    for r in res:
        key = dict(zip(keys, r["spec"]))
        out += [{**key, **row} for row in r["rows"]]
        out.append(
            {
                **key,
                "year": "pooled",
                "oos_auc": r["pooled"]["auc"],
                "oos_auc_L": r["pooled"]["auc_L"],
                "oos_auc_S": r["pooled"]["auc_S"],
            }
        )
    return pd.DataFrame(out)


# ----------------------------------------------------------------------------- reads and the rule (plan s.5)
def baseline_check(rows: pd.DataFrame) -> dict:
    g59 = pd.read_csv(G.ROWS)
    g59 = g59[(g59["scheme"] == "real") & (g59["year"] != "pooled")]
    g59 = g59[g59["point"].isin(POINT.values())].copy()
    g59["year"] = g59["year"].astype(int)
    mine = rows[(rows["family"] == "base") & (rows["year"] != "pooled")].copy()
    mine["year"] = mine["year"].astype(int)
    both = mine.merge(
        g59, on=["primary", "model", "point", "year"], suffixes=("", "_g59")
    )
    gaps = {
        c: float(np.nanmax(np.abs(both[c] - both[f"{c}_g59"])))
        for c in ("is_auc", "oos_auc", "is_ll", "oos_ll")
    }
    return {"rows": int(len(both)), "expected": 4 * 16, "max_gap": gaps}


def summarise(rows: pd.DataFrame) -> dict:
    ref = json.loads(G59_LABELS.read_text())["random_price_reference_g46"]
    yearly = rows[rows["year"] != "pooled"].copy()
    yearly["year"] = yearly["year"].astype(int)
    pooled = rows[rows["year"] == "pooled"]

    def real(fam, p, kind):
        y = yearly[
            (yearly.family == fam)
            & (yearly.primary == p)
            & (yearly.model == kind)
            & (yearly.scheme == "real")
        ].set_index("year")
        po = pooled[
            (pooled.family == fam)
            & (pooled.primary == p)
            & (pooled.model == kind)
            & (pooled.scheme == "real")
        ]["oos_auc"].iloc[0]
        return y, float(po)

    out = {}
    for p in G.PRIMARIES:
        for kind in ("hgb", "logistic"):
            yb, pb = real("base", p, kind)
            cell = {
                "base": {
                    "is": float(yb["is_auc"].mean()),
                    "oos": float(yb["oos_auc"].mean()),
                    "oos_pooled": pb,
                    "is_ll_gain": float((yb["is_ll_const"] - yb["is_ll"]).mean()),
                    "oos_ll_gain": float((yb["oos_ll_const"] - yb["oos_ll"]).mean()),
                }
            }
            r46 = ref[f"{p}/{kind}"]
            for fam in FAMILIES:
                yf, pf = real(fam, p, kind)
                diff = (yf["oos_auc"] - yb["oos_auc"]).dropna()
                se = float(diff.std(ddof=1) / np.sqrt(len(diff)))
                rot_y = yearly[
                    (yearly.family == fam)
                    & (yearly.primary == p)
                    & (yearly.model == kind)
                    & (yearly.scheme == "rotation")
                ]
                rot_is = rot_y.groupby("draw")["is_auc"].mean()
                rot_po = pooled[
                    (pooled.family == fam)
                    & (pooled.primary == p)
                    & (pooled.model == kind)
                    & (pooled.scheme == "rotation")
                ]["oos_auc"]
                gain = float(diff.mean())
                c1 = gain > max(2 * se, MIN_GAIN)
                c2 = pf > float(rot_po.max())
                c3 = pf > r46["within_auc_q95"]
                cell[fam] = {
                    "is": float(yf["is_auc"].mean()),
                    "oos": float(yf["oos_auc"].mean()),
                    "oos_pooled": pf,
                    "gap": float(yf["is_auc"].mean() - yf["oos_auc"].mean()),
                    "is_ll_gain": float((yf["is_ll_const"] - yf["is_ll"]).mean()),
                    "oos_ll_gain": float((yf["oos_ll_const"] - yf["oos_ll"]).mean()),
                    "oos_gain_vs_base": gain,
                    "se": se,
                    "threshold": max(2 * se, MIN_GAIN),
                    "years_better": int((diff > 0).sum()),
                    "years": int(len(diff)),
                    "rotation_draws": int(len(rot_po)),
                    "rotation_is_mean": float(rot_is.mean()),
                    "rotation_is_max": float(rot_is.max()),
                    "rotation_oos_pooled_mean": float(rot_po.mean()),
                    "rotation_oos_pooled_max": float(rot_po.max()),
                    "g46_mean": r46["within_auc_mean"],
                    "g46_q95": r46["within_auc_q95"],
                    "c1_gain": bool(c1),
                    "c2_above_shuffled": bool(c2),
                    "c3_above_random_price": bool(c3),
                    "adds": bool(c1 and c2 and c3),
                }
            out[f"{p}/{kind}"] = cell
    verdict = {
        fam: {
            p: any(out[f"{p}/{k}"][fam]["adds"] for k in ("hgb", "logistic"))
            for p in G.PRIMARIES
        }
        for fam in FAMILIES
    }
    return {"cells": out, "family_verdict": verdict}


# ----------------------------------------------------------------------------- looks, run, page
def record_looks(commit: str) -> list:
    rows = json.loads(LOOKS.read_text()) if LOOKS.exists() else []
    n0 = len(rows)
    new = [
        {
            "n": n0 + 1,
            "time_sgt": G.sgt(),
            "goal": "G63",
            "kind": "re-read, not a look",
            "what": "G49's 7 features at G49's settings, both primaries and models: re-fit as G63's baseline, "
            "checked against G59's rows",
            "data_to": CLOCK,
            "commit": commit,
        }
    ]
    for fam in FAMILIES:
        for p in G.PRIMARIES:
            for kind in ("hgb", "logistic"):
                new.append(
                    {
                        "n": n0 + len(new) + 1,
                        "time_sgt": G.sgt(),
                        "goal": "G63",
                        "kind": "diagnostic look",
                        "what": f"{p}, {kind} {POINT[kind]} + family {fam} ({len(FAMILIES[fam])} features): "
                        "out-of-sample within-side AUC 2006-2021 (yearly walk-forward); changes no verdict, "
                        "no card may cite it",
                        "data_to": CLOCK,
                        "commit": commit,
                    }
                )
    LOOKS.write_text(json.dumps(rows + new, indent=1, ensure_ascii=False) + "\n")
    return new


def cmd_run(_args=None) -> None:
    if SUMMARY.exists() or ROWS.exists():
        raise SystemExit(f"refused: G63 has run ({SUMMARY.name} exists); plan: one run")
    dirty = G.git("status", "--porcelain", "--", str(HERE.relative_to(ROOT)))
    if dirty:
        raise SystemExit(f"refused: uncommitted changes in the theme folder:\n{dirty}")
    t_start = time.time()
    commit = G.git("rev-parse", "HEAD")

    def log(msg):
        print(msg, flush=True)

    stats = cmd_build()
    log(f"family columns built ({time.time() - t_start:.0f} s)")
    record_looks(commit)  # before the first fit (plan s.7)
    paths = {p: str(OUT / f"events_{p}.parquet") for p in G.PRIMARIES}
    cal_path = OUT / "calendar.parquet"
    y0 = json.loads(G.SUMMARY.read_text())["counts"]["first_oos_year"]
    base = [("base", p, k, POINT[k], "real", 0) for p in G.PRIMARIES for k in POINT]
    res = run_tasks(base, paths, cal_path, y0, log)
    check = baseline_check(frame(res))
    log(f"baseline check: {check}")
    if (
        check["rows"] != check["expected"]
        or max(check["max_gap"].values()) > ROWS_PRECISION
    ):
        (OUT / "baseline_check.json").write_text(json.dumps(check, indent=1))
        raise SystemExit(
            "stopped: the baseline re-fit differs from G59's rows; no family was read"
        )
    specs = [
        (fam, p, k, POINT[k], scheme, draw)
        for fam in FAMILIES
        for p in G.PRIMARIES
        for k in POINT
        for scheme, draw in [("real", 0)] + [("rotation", d) for d in range(N_DRAWS)]
    ]
    res += run_tasks(specs, paths, cal_path, y0, log)
    rows = frame(res)
    G.write_rows(rows, ROWS)
    summary = {
        "goal": "G63",
        "nature": "diagnostic study, not a trial; training data to 2021-12-31 only",
        "commit": commit,
        "run_sgt": G.sgt(),
        "families": FAMILIES,
        "build": stats,
        "baseline_check": check,
        **summarise(rows),
        "env": G.env(),
        "seconds": round(time.time() - t_start, 1),
    }
    SUMMARY.write_text(json.dumps(summary, indent=1, default=str) + "\n")
    print(SUMMARY)


def cmd_page(_args=None) -> None:
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots

    s = json.loads(SUMMARY.read_text())
    names = {"trend": "趋势主信号", "reversion": "布林回归主信号"}
    fams = ["base", *FAMILIES]
    xs = [FAMILY_NAME[f] for f in fams]
    fig = make_subplots(
        rows=2,
        cols=2,
        subplot_titles=[
            f"{names[p]} · {'HGB 深度 3' if k == 'hgb' else '逻辑回归 C=1'}"
            for p in G.PRIMARIES
            for k in POINT
        ],
        horizontal_spacing=0.08,
        vertical_spacing=0.16,
    )
    for i, p in enumerate(G.PRIMARIES, 1):
        for j, kind in enumerate(POINT, 1):
            c = s["cells"][f"{p}/{kind}"]
            show = i == 1 and j == 1
            get = lambda k: [c[f].get(k) for f in fams]  # noqa: E731
            series = (
                ("is", "样本内 · 真实标签", "#c0392b", "circle"),
                ("oos", "样本外 · 真实标签（16 年均值）", "#1f6feb", "circle"),
                ("rotation_is_mean", "样本内 · 打乱标签（对照，20 次均值）", "#7f8c8d", "x"),
                (
                    "rotation_oos_pooled_max",
                    "样本外 · 打乱标签 20 次的最高值（对照）",
                    "#b0b7bf",
                    "triangle-down",
                ),
            )
            for key, label, colour, symbol in series:
                fig.add_trace(
                    go.Scatter(
                        x=xs,
                        y=get(key),
                        mode="markers",
                        marker=dict(color=colour, size=11, symbol=symbol),
                        name=label,
                        showlegend=show,
                        legendgroup=key,
                    ),
                    row=i,
                    col=j,
                )
            need = [None] + [c["base"]["oos"] + c[f]["threshold"] for f in FAMILIES]
            fig.add_trace(
                go.Scatter(
                    x=xs,
                    y=need,
                    mode="markers",
                    marker=dict(
                        color="#1f6feb",
                        size=12,
                        symbol="line-ew-open",
                        line=dict(width=2),
                    ),
                    name="样本外要越过的线：基线 + max(2 个标准误, 0.01)",
                    showlegend=show,
                    legendgroup="need",
                ),
                row=i,
                col=j,
            )
            q95 = c["A"]["g46_q95"]
            fig.add_hline(
                y=q95,
                line=dict(color="#8e44ad", width=1, dash="dash"),
                row=i,
                col=j,
                annotation_text="随机价格世界 95% 分位（合成，G46）",
                annotation_font_size=10,
            )
            fig.add_hline(
                y=0.5, line=dict(color="#444", width=1, dash="dot"), row=i, col=j
            )
    fig.update_yaxes(title_text="同侧 AUC（元标签）")
    fig.update_layout(
        height=820,
        template="plotly_white",
        title=dict(text="G63 换特征不换模型：加一组特征后样本内与样本外（诊断，非试验；真实数据训练段 2006–2021）", x=0.01),
        legend=dict(orientation="h", y=-0.1),
        margin=dict(t=90, l=60, r=20, b=90),
    )
    head = (
        "<p style='font:14px sans-serif;max-width:1100px'>【真实数据 · 训练段到 2021-12-31】诊断，不是试验；"
        "不改任何结论，任何卡片不得引用。模型、设定、标签和逐年前推都与 G49 相同，只多一组特征。灰色是对照（同一 ETF × 方向内"
        "把标签按时间整体轮转），紫色虚线是合成的随机价格世界，都不是研究结果。读法：蓝点要越过同色的短横线（基线 + max(2 个"
        "标准误, 0.01)），并且高过浅灰三角和紫色虚线，才算这组特征带来了能延续到下一年的信号。来源：<code>features_g63.json</code>。</p>"
    )
    html = (
        "<!DOCTYPE html><html lang='zh'><head><meta charset='utf-8'><title>G63 换特征不换模型</title></head><body>"
        + head
        + fig.to_html(full_html=False, include_plotlyjs=True, div_id="g63-families")
        + "</body></html>"
    )
    PAGE.write_text("\n".join(line.rstrip() for line in html.split("\n")) + "\n")
    print(PAGE)


if __name__ == "__main__":
    cmds = {"build": cmd_build, "run": cmd_run, "page": cmd_page}
    if len(sys.argv) != 2 or sys.argv[1] not in cmds:
        raise SystemExit(__doc__)
    cmds[sys.argv[1]]()
