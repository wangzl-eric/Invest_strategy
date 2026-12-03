# 2026-12-04: created by researcher afml-etf-meta, assignment G49 (owner decision DX68). Settings are fixed in plan.md.
"""Run the walkthrough. From the repository root, with PYTHONPATH=.:

    python <study>/run_walkthrough.py --synthetic --out <scratch dir>   # code dry run, random walks
    python <study>/run_walkthrough.py --counts                          # event counts only: fixes the first OOS year
    python <study>/run_walkthrough.py --primary trend                   # one real-data run; refused a second time
    python <study>/run_walkthrough.py --primary reversion

Results are written step by step. No signal ledger, no trial, no verdict: this is a walkthrough (DX68).
"""

from __future__ import annotations

import os

for _v in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[_v] = "1"

import argparse  # noqa: E402
import json  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import walk  # noqa: E402

DATA = HERE / "data"
SCOPES = {"all": None, "long": 1, "short": -1}
MODEL_BOOKS = [f"{kind}_{m}" for kind in ("gate", "sized") for m in walk.MODELS]


def say(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, default=_plain) + "\n")


def _plain(x):
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        return float(x)
    if isinstance(x, np.bool_):
        return bool(x)
    return str(x)


def table(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    kw = {}
    if path.suffix == ".gz":
        kw["compression"] = {"method": "gzip", "mtime": 0}
    df.to_csv(path, index=False, float_format="%.8g", **kw)


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=HERE, capture_output=True, text=True, check=True
    ).stdout.strip()


def log_look(entry: dict) -> None:
    path = DATA / "looks.json"
    looks = json.loads(path.read_text()) if path.exists() else []
    looks.append(
        {
            "utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
            "research_clock": walk.CLOCK,
            "commit": git("rev-parse", "--short", "HEAD"),
            **entry,
        }
    )
    dump(path, looks)


def require_committed() -> None:
    dirty = git(
        "status", "--porcelain", "--", "plan.md", "walk.py", "run_walkthrough.py"
    )
    if dirty:
        sys.exit(
            f"refused: commit the plan and the code before a real-data run\n{dirty}"
        )


# ----------------------------------------------------------------------------- counts
def counts() -> None:
    require_committed()
    log_look({"kind": "event counts only (no labels, no model)"})
    data = walk.load_real()
    say(f"data {data['tr'].shape}, carried missing sessions: {data['n_filled']}")
    d = walk.choose_d(data["tr"])
    say(f"fracdiff d = {d['d']}")
    built = walk.build_events(data, d["d"], labels=False)
    cal, eligible = data["tr"].index, built["eligible"]
    y0, per_year = walk.first_oos_year(built["events"], cal)
    etf_years = float(eligible.to_numpy().sum() / 252)
    out = {
        "fracdiff": d,
        "first_oos_year": y0,
        "events_with_finished_label_before_year": per_year,
        "eligible_etf_years": etf_years,
        "first_eligible_session": str(cal[eligible.any(axis=1)][0].date()),
        "eligible_etfs_last_session": int(eligible.iloc[-1].sum()),
        "sessions": [str(cal[0].date()), str(cal[-1].date()), len(cal)],
        "carried_missing_sessions": data["n_filled"],
        "events": {
            p: {"n": int(len(e)), "per_etf_year": len(e) / etf_years}
            for p, e in built["events"].items()
        },
    }
    dump(DATA / "counts.json", out)
    say(json.dumps({k: out[k] for k in ("first_oos_year", "events")}, indent=1))


# ----------------------------------------------------------------------------- run
def event_summary(ev: pd.DataFrame, eligible: pd.DataFrame) -> dict:
    lab = ev[~ev["censored"]]
    u = walk.uniqueness(
        lab["col"].to_numpy(), lab["p0"].to_numpy(), lab["p1"].to_numpy()
    )
    etf_years = eligible.to_numpy().sum() / 252
    by_side = {}
    for name, s in (("long", 1), ("short", -1)):
        x = lab[lab["side"] == s]
        by_side[name] = {
            "n": int(len(x)),
            "profit_take": float((x["barrier"] == 1).mean()),
            "stop": float((x["barrier"] == -1).mean()),
            "time": float((x["barrier"] == 0).mean()),
            "meta_share": float(x["meta"].mean()),
            "mean_return": float(x["ret"].mean()),
            "mean_sessions_held": float((x["p1"] - x["p0"]).mean()),
        }
    return {
        "events": int(len(ev)),
        "labelled": int(len(lab)),
        "censored": int(ev["censored"].sum()),
        "per_etf_year": float(len(ev) / etf_years),
        "mean_uniqueness": float(np.nanmean(u)),
        "effective_n": float(np.nansum(u)),
        "by_side": by_side,
    }


def book_weights(inc: walk.Incidence, oos: pd.DataFrame) -> tuple[dict, dict]:
    """Unscaled weights and the per-event size of each of the five books."""
    side = oos["side"].to_numpy(float)
    sizes = {"primary": np.ones(len(oos))}
    for m in walk.MODELS:
        p = oos[f"p_{m}"].to_numpy(float)
        sizes[f"gate_{m}"] = (p > 0.5).astype(float)
        sizes[f"sized_{m}"] = walk.bet_size(p)
    return {k: inc.weights(side * v) for k, v in sizes.items()}, sizes


def periods(mkt: walk.Market) -> dict:
    seen = np.asarray(mkt.earn_dates >= pd.Timestamp(walk.SEEN_FROM))
    out = {"all": np.ones(len(seen), bool)}
    if seen.any():
        out["to_2021"] = ~seen
        out["seen_2022on"] = seen
    return out


def scoped(mkt: walk.Market, data: dict, oos: pd.DataFrame, scope: str) -> dict:
    """The books of one scope (all events, long only, short only): unscaled and at the primary's gross."""
    sub = oos if SCOPES[scope] is None else oos[oos["side"] == SCOPES[scope]]
    inc = mkt.incidence(sub)
    raw, sizes = book_weights(inc, sub)
    if scope != "short":
        raw.update(walk.baselines(mkt, data))
    target = raw["primary"]
    scaled, factor = {}, {}
    for name, w in raw.items():
        if name == "primary":
            scaled[name], factor[name] = w, 1.0
        else:
            scaled[name], factor[name] = walk.scale_to(w, target)
    return {
        "events": sub,
        "inc": inc,
        "raw": raw,
        "scaled": scaled,
        "factor": factor,
        "sizes": sizes,
    }


def stats_rows(mkt: walk.Market, books: dict, scope: str) -> tuple[list, dict]:
    rows, pnl = [], {}
    for scaling in ("equal_gross", "unscaled"):
        key = "scaled" if scaling == "equal_gross" else "raw"
        for name, w in books[key].items():
            p = mkt.pnl(w)
            if scaling == "equal_gross":
                pnl[name] = p
            for period, mask in periods(mkt).items():
                rows.append(
                    {
                        "scope": scope,
                        "book": name,
                        "scaling": scaling,
                        "period": period,
                        "factor": books["factor"][name] if key == "scaled" else 1.0,
                        "max_exposure": float(p["exposure"][mask].max()),
                        **walk.stats(p, mask),
                    }
                )
    return rows, pnl


def cost_check(mkt: walk.Market, w: np.ndarray) -> float:
    """The array cost equals the repository model's own call."""
    frame = pd.DataFrame(w, index=mkt.dates, columns=mkt.columns)
    dw = frame.diff()
    dw.iloc[0] = frame.iloc[0]
    price = pd.DataFrame(mkt.price, index=mkt.dates, columns=mkt.columns)
    return float(np.abs(mkt.cost_model(dw, price).to_numpy() - mkt.costs(w)).max())


def yearly_rows(mkt: walk.Market, pnl: dict, scope: str) -> list:
    rows = []
    years = mkt.earn_dates.year
    for name, p in pnl.items():
        for y in np.unique(years):
            m = np.asarray(years == y)
            rows.append(
                {
                    "scope": scope,
                    "book": name,
                    "year": int(y),
                    "sessions": int(m.sum()),
                    "total_return": float(np.prod(1 + p["total"][m]) - 1),
                    "net_excess_return": float(p["net_excess"][m].sum()),
                    "cost": float(p["cost"][m].sum()),
                    "sharpe_net": walk.sharpe(p["net_excess"][m]),
                    "avg_exposure": float(p["exposure"][m].mean()),
                }
            )
    return rows


NULLS = ("side_asset_shuffle", "calendar_shift")


def null_rows(mkt, books, scope, primary_index, n_draws) -> tuple[list, dict]:
    sub = books["events"]
    side = sub["side"].to_numpy(float)
    group = sub["col"].to_numpy() * 2 + (sub["side"].to_numpy() > 0)
    day = sub["p0"].to_numpy() - mkt.start
    target = books["raw"]["primary"]
    mask = periods(mkt)
    seen = mask.get("seen_2022on", np.zeros(len(mkt.dates), bool))
    rows, draws = [], {}
    base = mkt.pnl(target)
    for b, name in enumerate(MODEL_BOOKS):
        own = mkt.pnl(books["scaled"][name])
        for k, kind_of_null in enumerate(NULLS):
            size = books["sizes"][name]
            if kind_of_null == "side_asset_shuffle":
                draw = walk.within_shuffle(size, group)
            else:
                draw = walk.calendar_shift(size, group, day, len(mkt.dates))
            seed = [walk.SEED, primary_index, list(SCOPES).index(scope), b, k]
            res = walk.null_books(
                mkt, books["inc"], side, draw, target, n_draws, seed, seen
            )
            for period, m in mask.items():
                for returns in ("net", "gross"):
                    null = res["sharpe"][period][returns]
                    s = walk.sharpe(own[f"{returns}_excess"][m])
                    s0 = walk.sharpe(base[f"{returns}_excess"][m])
                    q5, q50, q95 = np.percentile(null, [5, 50, 95])
                    rows.append(
                        {
                            "scope": scope,
                            "book": name,
                            "null": kind_of_null,
                            "period": period,
                            "returns": returns,
                            "sharpe_book": s,
                            "sharpe_primary": s0,
                            "lift_vs_primary": s - s0,
                            "null_p5": q5,
                            "null_p50": q50,
                            "null_p95": q95,
                            "lift_vs_null_median": s - q50,
                            "share_of_null_below": float(np.mean(null < s)),
                            "draws": n_draws,
                        }
                    )
            draws[f"{name}__{kind_of_null}__equity_q"] = res["equity_q"].astype(
                np.float32
            )
            draws[f"{name}__{kind_of_null}__sharpe_net"] = res["sharpe"]["all"][
                "net"
            ].astype(np.float32)
            say(f"  null {scope} {name} {kind_of_null}: {n_draws} draws")
    return rows, draws


def classifier_tables(oos: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    lab = oos[~oos["censored"]].copy()
    year = lab["t0"].dt.year
    hit, aucs = [], []
    sides = {
        "both": np.ones(len(lab), bool),
        "long": lab["side"] == 1,
        "short": lab["side"] == -1,
    }
    spans = {"pooled": np.ones(len(lab), bool)}
    seen = lab["t0"] >= pd.Timestamp(walk.SEEN_FROM)
    if seen.any():
        spans["pooled_to_2021"] = ~seen
        spans["pooled_seen_2022on"] = seen
    for y in sorted(year.unique()):
        spans[str(y)] = year == y
    for model in walk.MODELS:
        p = lab[f"p_{model}"].to_numpy()
        bucket = np.digitize(p, walk.P_EDGES[1:-1], right=True)
        for sname, sm in sides.items():
            sm = np.asarray(sm)
            for k in range(len(walk.P_EDGES) - 1):
                m = sm & (bucket == k)
                x = lab[m]
                hit.append(
                    {
                        "model": model,
                        "side": sname,
                        "p_from": walk.P_EDGES[k],
                        "p_to": walk.P_EDGES[k + 1],
                        "n": int(m.sum()),
                        "mean_p": float(p[m].mean()) if m.any() else np.nan,
                        "hit_rate": float(x["meta"].mean()) if m.any() else np.nan,
                        "mean_return": float(x["ret"].mean()) if m.any() else np.nan,
                    }
                )
            for span, mm in spans.items():
                m = sm & np.asarray(mm)
                if not m.any():
                    continue
                y_true = lab["meta"].to_numpy()[m]
                aucs.append(
                    {
                        "model": model,
                        "side": sname,
                        "span": span,
                        "n": int(m.sum()),
                        "base_rate": float(y_true.mean()),
                        "auc": walk.auc(y_true, p[m]),
                        "share_taken": float((p[m] > 0.5).mean()),
                    }
                )
    return pd.DataFrame(hit), pd.DataFrame(aucs)


def hold_summary(data, eligible, y0, oos, mkt, books, hold_map, primary) -> dict:
    """The DX38 minimum hold: whole-sample and sub-period figures and counts only.

    No daily or yearly series is written for a book the hold has touched: with the per-ETF positions
    published, such a series could be solved back for which names carry the hold.
    """
    keys = ("cagr", "sharpe_net", "max_drawdown", "avg_exposure", "turnover_per_year")

    def short(m, w):
        p = m.pnl(w)
        out = {}
        for period, mask in periods(m).items():
            s = walk.stats(p, mask)
            out[period] = {k: round(s[k], 2) for k in keys}
        return out

    names = ["primary", *MODEL_BOOKS]
    out = {
        "panel_etfs": len(mkt.columns),
        "panel_etfs_with_hold": int(sum(c in hold_map for c in mkt.columns)),
        "with_hold": {
            n: short(mkt, walk.hold_weights(books["scaled"][n], mkt, hold_map))
            for n in names
        },
    }
    if primary == "reversion":
        free = [c for c in mkt.columns if c not in hold_map]
        sub_mkt = walk.Market(data, eligible, y0, columns=free)
        sub = scoped(sub_mkt, data, oos[oos["ticker"].isin(free)].copy(), "all")
        out["etfs_without_hold"] = len(free)
        out["only_etfs_without_hold"] = {
            n: short(sub_mkt, sub["scaled"][n]) for n in names
        }
    return out


def positions(path: Path, mkt: walk.Market, books: dict) -> None:
    """Signal positions per ETF before any minimum hold: a = mean over active events of side x size."""
    side = books["events"]["side"].to_numpy(float)
    arrays = {
        name: np.round(100 * books["inc"].signal(side * size)).astype(np.int8)
        for name, size in books["sizes"].items()
    }
    np.savez_compressed(
        path,
        dates=mkt.dates.strftime("%Y-%m-%d").to_numpy(str),
        tickers=np.array(mkt.columns),
        n_eligible=mkt.n_eligible.astype(np.int16),
        **arrays,
    )


def run(
    primary: str, data: dict, d: float, y0: int, out: Path, hold_map: dict, n_draws: int
) -> None:
    started = time.time()
    built = walk.build_events(data, d)
    ev, eligible = built["events"][primary], built["eligible"]
    cal = data["tr"].index
    summary = event_summary(ev, eligible)
    dump(out / "events_summary.json", summary)
    say(
        f"{primary}: {summary['events']} events, mean uniqueness {summary['mean_uniqueness']:.3f}"
    )

    def on_year(year, fit, imp, coefs):
        table(out / "importance.csv", pd.DataFrame(imp))
        table(out / "coefficients.csv", pd.DataFrame(coefs))
        say(f"  {year}: trained on {fit['n_train']}, scored {fit['n_test']}")

    wf = walk.walk_forward(ev, cal, primary, y0, importance=True, on_year=on_year)
    table(out / "fits.csv", wf["fits"])
    oos = wf["oos"].reset_index(drop=True)
    cols = ["ticker", "t0", "t1", "side", "held", "barrier", "censored", "ret", "meta"]
    trades = oos.assign(held=oos["p1"] - oos["p0"])[
        cols + [f"p_{m}" for m in walk.MODELS]
    ].copy()
    for m in walk.MODELS:
        trades[f"size_{m}"] = walk.bet_size(oos[f"p_{m}"].to_numpy())
    table(out / "trades.csv.gz", trades)
    hit, aucs = classifier_tables(oos)
    table(out / "hit_rate.csv", hit)
    table(out / "auc.csv", aucs)
    say("walk-forward, trade list and classifier tables written")

    mkt = walk.Market(data, eligible, y0)
    rows, yearly, daily, all_books = (
        [],
        [],
        {"date": mkt.earn_dates.strftime("%Y-%m-%d")},
        {},
    )
    for scope in SCOPES:
        books = scoped(mkt, data, oos, scope)
        all_books[scope] = books
        r, pnl = stats_rows(mkt, books, scope)
        rows += r
        yearly += yearly_rows(mkt, pnl, scope)
        for name, p in pnl.items():
            daily[f"{scope}__{name}__total"] = p["total"]
            daily[f"{scope}__{name}__exposure"] = p["exposure"]
    daily["rf"] = mkt.rf
    table(out / "books.csv", pd.DataFrame(rows))
    table(out / "yearly.csv", pd.DataFrame(yearly))
    table(out / "daily.csv.gz", pd.DataFrame(daily))
    positions(out / "positions.npz", mkt, all_books["all"])
    checks = {
        "cost_vs_repo_model_max_abs_diff": max(
            cost_check(mkt, all_books["all"]["raw"][n])
            for n in ("primary", "sized_logistic")
        ),
        "max_gross_exposure_unscaled": max(
            float(np.abs(w).sum(axis=1).max()) for w in all_books["all"]["raw"].values()
        ),
    }
    assert checks["cost_vs_repo_model_max_abs_diff"] < 1e-10, checks
    assert checks["max_gross_exposure_unscaled"] <= 1 + 1e-9, checks
    say("books written")

    dump(
        out / "hold.json",
        hold_summary(data, eligible, y0, oos, mkt, all_books["all"], hold_map, primary),
    )
    say("minimum-hold summary written")

    null, draws = [], {}
    for scope in SCOPES:
        r, dr = null_rows(
            mkt, all_books[scope], scope, walk.PRIMARIES.index(primary), n_draws
        )
        null += r
        draws.update({f"{scope}__{k}": v for k, v in dr.items()})
        table(out / "null.csv", pd.DataFrame(null))
        np.savez_compressed(out / "null_draws.npz", **draws)

    dump(
        out / "metrics.json",
        {
            "primary": primary,
            "first_oos_year": y0,
            "fracdiff_d": d,
            "return_days": [
                str(mkt.earn_dates[0].date()),
                str(mkt.earn_dates[-1].date()),
                len(mkt.dates),
            ],
            "oos_events": int(len(oos)),
            "checks": checks,
            "versions": versions(),
            "seconds": round(time.time() - started),
        },
    )
    say(f"{primary} finished in {time.time() - started:.0f}s")


def versions() -> dict:
    import sklearn

    return {
        "python": sys.version.split()[0],
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "sklearn": sklearn.__version__,
    }


def real(primary: str) -> None:
    require_committed()
    out = DATA / primary
    if (out / "metrics.json").exists():
        sys.exit(
            f"refused: {primary} has already been run (one run per primary, plan.md)"
        )
    if primary == "reversion" and not (DATA / "trend" / "metrics.json").exists():
        sys.exit("refused: trend runs first (plan.md)")
    fixed = json.loads((DATA / "counts.json").read_text())
    from core.universe import TradableRegistry

    registry = TradableRegistry.load()
    if not registry.available:
        sys.exit(
            "refused: the local tradable list is not available, the minimum hold cannot be applied"
        )
    log_look({"kind": "real-data run", "primary": primary})
    data = walk.load_real()
    hold_map = registry.hold_map(data["tr"].columns)
    run(
        primary,
        data,
        fixed["fracdiff"]["d"],
        fixed["first_oos_year"],
        out,
        hold_map,
        walk.N_NULL,
    )


def synthetic(out: Path, n_draws: int) -> None:
    data = walk.synthetic_panel(n_names=40)
    d = walk.choose_d(data["tr"])["d"]
    built = walk.build_events(data, d, labels=False)
    y0, _ = walk.first_oos_year(built["events"], data["tr"].index, minimum=500)
    say(f"synthetic: d = {d}, first OOS year {y0}")
    hold_map = {c: 30 for c in data["tr"].columns[:10]}
    for primary in walk.PRIMARIES:
        run(primary, data, d, y0, out / primary, hold_map, n_draws)


def main() -> None:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--synthetic", action="store_true")
    g.add_argument("--counts", action="store_true")
    g.add_argument("--primary", choices=walk.PRIMARIES)
    ap.add_argument("--out", type=Path, help="output folder of the synthetic dry run")
    ap.add_argument(
        "--draws", type=int, default=50, help="null draws of the synthetic dry run"
    )
    a = ap.parse_args()
    if a.synthetic:
        if a.out is None:
            ap.error("--synthetic needs --out (a scratch folder)")
        synthetic(a.out, a.draws)
    elif a.counts:
        counts()
    else:
        real(a.primary)


if __name__ == "__main__":
    main()
