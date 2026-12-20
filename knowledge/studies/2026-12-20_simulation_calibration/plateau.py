# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G177, plan_d.md). Committed plan first.
"""Does rp_trend_book_v1 depend on its tuning, in and out of sample? Real ETF returns to 2021-12-31, real splits, nothing drawn at random.

The weights check comes first and stops the run before a return is computed. Train sandbox (DX136): no trial.
Run: PYTHONPATH=. python knowledge/studies/2026-12-20_simulation_calibration/plateau.py <run folder of d8cba4eb>
"""

from __future__ import annotations

import copy
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from alpha_research.backtests.stats.sharpe_tests import (
    deflated_sharpe_ratio,
    expected_max_z,
    probabilistic_sharpe_ratio,
)
from alpha_research.backtests.strategies.manifest import load_manifest
from alpha_research.factory.config import load_factory_config
from alpha_research.review import pipeline as P
from alpha_research.review.engine import run_weights_backtest
from alpha_research.signals.library import trend

HERE = Path(__file__).resolve().parent
STOP, TOLERANCE, YEAR = "2021-12-31", 0.002, 252
BASE = "trend x1"
FOLDS = ((2009, 2012), (2012, 2015), (2015, 2018), (2018, 2021))


def settings(params: dict) -> dict:
    """Name -> params, the 17 of plan_d.md."""

    def speeds(scale: float, keep: tuple = ("ewmac_multi", "breakout_multi")) -> dict:
        p = copy.deepcopy(params)
        p["gate"]["signals"] = [s for s in p["gate"]["signals"] if s["signal"] in keep]
        for s in p["gate"]["signals"]:
            for k in ("speeds", "lookbacks"):
                if k in s["params"]:
                    s["params"][k] = [int(round(v * scale)) for v in s["params"][k]]
        return p

    out = {f"trend x{v:g}": speeds(v) for v in (0.5, 0.6, 0.8, 1, 1.2, 1.4, 2)}
    for name in ("vol_window", "cov_window"):
        for v in (0.6, 0.8, 1.2, 1.4):
            out[f"{name} x{v:g}"] = {
                **copy.deepcopy(params),
                name: int(round(params[name] * v)),
            }
    out["EWMAC only"] = speeds(1, ("ewmac_multi",))
    out["breakout only"] = speeds(1, ("breakout_multi",))
    assert len(out) == 17
    return out


class Between(dict):
    """Carver's printed scalars; other speeds on the straight line in logs through the two nearest (plan_d.md, amendment 1)."""

    def __missing__(self, speed: int) -> float:
        k = np.array(sorted(self))
        i = int(np.clip(np.searchsorted(k, speed), 1, len(k) - 1))
        a, b = k[i - 1], k[i]
        slope = np.log(self[b] / self[a]) / np.log(b / a)
        return float(self[a] * (speed / a) ** slope)


def weigh(task: tuple) -> tuple:
    name, fn, px, macro, params = task
    trend.EWMAC_SCALARS = Between(trend.EWMAC_SCALARS)
    trend.BREAKOUT_SCALARS = Between(trend.BREAKOUT_SCALARS)
    w = fn(px, macro, params)
    w.attrs = {}
    return name, w


def sharpe(x) -> np.ndarray:
    return np.asarray(x.mean(axis=0) / x.std(axis=0, ddof=1) * np.sqrt(YEAR))


def flat(r: pd.DataFrame, centre: str, near: list) -> dict:
    """The chosen setting against its two 20% neighbours."""
    avg = r[near].mean(axis=1)
    rho = float(r[centre].corr(avg))
    se = float(np.sqrt(2 * (1 - rho) / (len(r) / YEAR)))
    s = dict(zip(r.columns, sharpe(r)))
    lead = s[centre] - float(np.mean([s[n] for n in near]))
    low = min(s[n] for n in near)
    return {
        "chosen": s[centre],
        "neighbours": [s[n] for n in near],
        "kept": low / s[centre],
        "lead": lead,
        "rho": rho,
        "se": se,
        "lead_in_se": lead / se,
    }


def main(run: Path) -> None:
    root = Path(__file__).resolve().parents[3]
    manifest = load_manifest(
        root / "alpha_research/research/pool/rp_trend_book_v1/manifest.yaml"
    )
    config = load_factory_config()
    d = P.load_review_data(
        manifest,
        config,
        start="2004-01-01",
        end=STOP,
        price_loader=P.default_price_loader,
        macro_loader=P.default_macro_loader,
    )
    px, macro = d["prices"], d["macro"]
    assert px.index.max() <= pd.Timestamp(STOP) and not d["missing_inputs"]
    uni = px[[t for t in manifest.universe if t in px.columns]].copy()
    opens = px.attrs["open"].reindex(columns=uni.columns).loc[:STOP]
    uni.attrs = {}
    fn = manifest.resolve_entrypoint()
    every = settings(manifest.runner_params())
    with ProcessPoolExecutor(4) as ex:
        w = dict(ex.map(weigh, [(k, fn, uni, macro, p) for k, p in every.items()]))

    # the check, before any return is read
    old = pd.read_parquet(run / "weights.parquet").set_index("date").loc[:STOP]
    issued = w[BASE].dropna(how="all")
    # the saved file holds the effective weights (one bar later, held between dates)
    new = w[BASE].ffill().shift(1).reindex(old.index).fillna(0.0)[list(old.columns)]
    off = (new - old.fillna(0.0)).abs().max(axis=1)
    check = {
        "issue_dates": len(issued),
        "largest_difference": float(off.max()),
        "on": str(off.idxmax().date()),
        "days_over_tolerance": int((off > TOLERANCE).sum()),
        "days": len(off),
    }
    print("weights check", check)
    if check["days_over_tolerance"]:
        raise SystemExit("the recorded weights are not reproduced: the example stops")

    kw = P._engine_kwargs(
        manifest,
        config,
        1,
        {"cash_rate": d["rf_daily"], "financing_spread": config.financing_spread()},
        opens,
        None,
    )(1.0)
    start = max(v.dropna(how="all").index[0] for v in w.values())
    net, ex_ = {}, {}
    for k, v in w.items():
        res = run_weights_backtest(v, uni, **kw)
        net[k], ex_[k] = res.daily_returns, res.excess_returns
    r = pd.DataFrame(ex_).loc[lambda f: f.index > start].loc[:STOP]
    assert not r.isna().any().any()
    half = len(r) // 2
    parts = {"whole": r, "first half": r.iloc[:half], "second half": r.iloc[half:]}

    groups = {g: [f"{g} x0.8", f"{g} x1.2"] for g in ("trend", "vol_window", "cov_window")}  # fmt: skip
    flatness = {
        g: {p: flat(x, BASE, near) for p, x in parts.items()}
        for g, near in groups.items()
    }
    # is any setting further than 2 SE from the chosen one?
    years = len(r) / YEAR
    s = dict(zip(r.columns, sharpe(r)))
    far = {}
    for k in r.columns:
        if k != BASE:
            se = float(np.sqrt(2 * (1 - r[k].corr(r[BASE])) / years))
            far[k] = {"difference": s[k] - s[BASE], "se": se, "in_se": (s[k] - s[BASE]) / se, "rho": float(r[k].corr(r[BASE]))}  # fmt: skip
    surface_flat = all(abs(v["in_se"]) <= 2 for v in far.values())

    folds = []
    for end, last in FOLDS:
        a, b = r.loc[:f"{end}-12-31"], r.loc[f"{end + 1}-01-01":f"{last}-12-31"]
        si, so = pd.Series(sharpe(a), r.columns), pd.Series(sharpe(b), r.columns)
        win = si.idxmax()
        folds.append(
            {
                "choose_on": [str(a.index[0].date()), str(a.index[-1].date())],
                "score_on": [str(b.index[0].date()), str(b.index[-1].date())],
                "rank_correlation": float(si.corr(so, method="spearman")),
                "winner": win,
                "winner_place_out": int(so.rank(ascending=False)[win]),
                "winner_in_out": [float(si[win]), float(so[win])],
                "chosen_place_in_out": [int(x.rank(ascending=False)[BASE]) for x in (si, so)],
                "chosen_in_out": [float(si[BASE]), float(so[BASE])],
                "spread_in_out": [float(si.max() - si.min()), float(so.max() - so.min())],
            }
        )  # fmt: skip
    below = sum(f["winner_place_out"] > 9 for f in folds)  # 9 is the middle of 17

    blocks = np.array_split(np.arange(len(r)), 8)
    x, lost, where = r.to_numpy(), 0, []
    for pick in combinations(range(8), 4):
        i = np.concatenate([blocks[j] for j in pick])
        o = np.concatenate([blocks[j] for j in range(8) if j not in pick])
        so = sharpe(x[o])
        place = stats.rankdata(so)[int(np.argmax(sharpe(x[i])))] / (x.shape[1] + 1)
        where.append(float(place))
        lost += place < 0.5
    cscv = {"halves": len(where), "share_below_middle": lost / len(where), "median_place": float(np.median(where))}  # fmt: skip

    b = r[BASE].to_numpy()
    n, daily = r.shape[1], np.array(list(s.values())) / np.sqrt(YEAR)
    published = expected_max_z(n) * float(daily.std(ddof=1)) * np.sqrt(YEAR)
    ours = expected_max_z(n) * float(np.sqrt(1 / (len(b) - 1))) * np.sqrt(YEAR)
    dsr = {
        "n": n,
        "ours": float(deflated_sharpe_ratio(b, n)),
        "ours_luck_bar": ours,
        "published": float(probabilistic_sharpe_ratio(b, benchmark_sharpe=published)),
        "published_luck_bar": published,
    }
    read = s[BASE] >= 0.2
    flag1 = {g: bool(v["whole"]["kept"] < 0.5) for g, v in flatness.items()}
    spike = {g: bool(v["whole"]["lead_in_se"] > 2) for g, v in flatness.items()}
    out = {
        "made": pd.Timestamp.now(tz="Asia/Singapore").isoformat(timespec="seconds"),
        "weights_check": check,
        "window": [str(r.index[0].date()), str(r.index[-1].date()), len(r)],
        "halves_split": str(parts["second half"].index[0].date()),
        "sharpe": {p: dict(zip(v.columns, map(float, sharpe(v)))) for p, v in parts.items()},
        "max_drawdown": {k: float(((1 + net[k].loc[r.index]).cumprod() / (1 + net[k].loc[r.index]).cumprod().cummax() - 1).min()) for k in r},
        "flatness": flatness,
        "against_chosen": far,
        "surface_flat": surface_flat,
        "walk_forward": folds,
        "cscv": cscv,
        "dsr": dsr,
        "flags": {"ratio_is_read": bool(read), "flag1": flag1, "spike": spike, "winner_below_middle": below,
                  "flag2": bool(any(spike.values()) and below >= 3)},
    }  # fmt: skip
    (HERE / "results/plateau.json").write_text(json.dumps(out, indent=1) + "\n")
    keep = [BASE, "trend x0.5", "trend x2"]
    c = pd.DataFrame({k: net[k].loc[r.index] for k in keep})
    c["cash"] = d["rf_daily"].reindex(r.index)
    c.round(8).to_csv(
        HERE / "results/plateau_daily.csv.gz",
        compression={"method": "gzip", "mtime": 0},
    )
    held = 100 * new.loc[c.index]
    moved = held.diff().abs().sum(axis=1).ne(0)
    moved.iloc[0] = True
    held = held.loc[moved, held.abs().max() > 0]
    held.round(3).to_csv(
        HERE / "results/plateau_holdings.csv.gz",
        compression={"method": "gzip", "mtime": 0},
    )
    with open(HERE / "sandbox_log.jsonl", "a") as f:
        f.write(json.dumps({"when": out["made"], "event": "plan D, plateau.py: 17 settings of rp_trend_book_v1", "data_to": STOP, "trial": False}) + "\n")  # fmt: skip
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
