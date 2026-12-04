# 2026-12-04: created by researcher afml-etf-meta, assignment G55 (owner decisions DX72-DX74).
"""Model two (bet size) and its step 8 controls (plan.md s.4, s.8, s.12 R).

Model one of each kind is walked forward on the real labels from 2003; its signals and their meta labels
are model two's sample. Nothing about how good those signals are is printed or written: the controls
write only the synthetic column's importance.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/model_two.py smoke
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/model_two.py signals <cache.pkl> <label> <out.pkl>
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/model_two.py planted <out.pkl> <label> [workers]
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/model_two.py summary
"""

from __future__ import annotations

import pickle
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed

import base  # first: it puts the G49 and G52 study folders on the path
import control
import controls
import controls_items
import features_e
import loader
import numpy as np
import pandas as pd
import panel
import reads
import walk

FIRST_ONE = 2003  # model one's first out-of-sample year (plan s.7)
WINDOW = 63
FAR = 63  # sessions to the next event, capped
OUT = base.HERE / "data" / "controls_planted_m2.csv"
_STATE = {}


def attribution(ev: pd.DataFrame, data: dict) -> np.ndarray:
    """|sum over the label's life of (x - mu) / sigma at t0 / concurrency of the ETF| (AFML 4.5), mean 1."""
    x = data["excess"].to_numpy()
    p0, p1, col = ev["p0"].to_numpy(), ev["p1"].to_numpy(), ev["col"].to_numpy()
    live = np.zeros((len(x) + 1, x.shape[1]))
    np.add.at(live, (p0 + 1, col), 1)
    np.add.at(live, (p1 + 1, col), -1)
    live = live.cumsum(axis=0)[: len(x)]
    with np.errstate(invalid="ignore", divide="ignore"):
        share = np.where(live > 0, np.nan_to_num(x) / np.where(live > 0, live, 1), 0.0)
        drag = np.where(live > 0, 1 / np.where(live > 0, live, 1), 0.0)
    share, drag = share.cumsum(axis=0), drag.cumsum(axis=0)
    total = (
        share[p1, col]
        - share[p0, col]
        - ev["mu"].to_numpy() * (drag[p1, col] - drag[p0, col])
    )
    w = np.abs(total / ev["sigma"].to_numpy())
    return w / w.mean()


def trailing(signals: pd.DataFrame, shape: tuple, groups: list) -> tuple:
    """Hit rate and mean return (path value in sigma units) of the signals that exited in (t - 63, t],
    for the ETF and for its class; NaN with none."""
    n, hit, pnl = np.zeros(shape), np.zeros(shape), np.zeros(shape)
    at = (signals["p1"].to_numpy(), signals["col"].to_numpy())
    np.add.at(n, at, 1)
    np.add.at(hit, at, signals["meta"].to_numpy())
    np.add.at(pnl, at, signals["gain"].to_numpy())
    roll = [
        pd.DataFrame(v).rolling(WINDOW, min_periods=1).sum().to_numpy()
        for v in (n, hit, pnl)
    ]
    wide = [v.copy() for v in roll]
    for cols in groups:
        for k in range(3):
            wide[k][:, cols] = roll[k][:, cols].sum(axis=1, keepdims=True)
    out = []
    for count, h, g in (roll, wide):
        with np.errstate(invalid="ignore", divide="ignore"):
            out += [
                np.where(count > 0, h / count, np.nan),
                np.where(count > 0, g / count, np.nan),
            ]
    return tuple(out)


def to_next(cal: pd.DatetimeIndex, events: pd.DataFrame) -> pd.DataFrame:
    """Sessions from t to the next scheduled event after t, capped at 63."""
    out = {}
    for name in features_e.EVENTS:
        days = events.loc[
            (events["id"] == name) & events["scheduled"].astype(bool), "day"
        ]
        at = np.unique(cal.searchsorted(np.sort(days.to_numpy()), side="left"))
        at = at[at < len(cal)]
        k = np.searchsorted(at, np.arange(len(cal)), side="right")
        gap = np.full(len(cal), float(FAR))
        gap[k < len(at)] = np.minimum(
            at[k[k < len(at)]] - np.arange(len(cal))[k < len(at)], FAR
        )
        out[f"to_{name.lower()}"] = gap
    return pd.DataFrame(out, index=cal)


def frame(
    built: dict,
    ev: pd.DataFrame,
    p: np.ndarray,
    calendar: pd.DataFrame,
    spy: str = "SPY",
) -> tuple:
    """(signals, HGB features, logistic features) of one kind of model one. ``p``: events x 3, NaN before 2003."""
    data, tr = built["data"], built["data"]["tr"]
    score = p[:, 2] - p[:, 0]
    side = np.sign(np.nan_to_num(score))
    keep = side != 0
    s = ev[keep].assign(side=side[keep])
    s["gain"] = s["side"] * s["value"] / (s["sigma"] * np.sqrt(base.HOLD))
    s["meta"] = (s["side"] * s["value"] > 0).astype(int)
    s = s.reset_index(drop=True)
    p0, col = s["p0"].to_numpy(), s["col"].to_numpy()
    classes = pd.Series(built["classes"]).reindex(tr.columns)
    groups = [
        np.flatnonzero((classes == c).to_numpy()) for c in sorted(classes.unique())
    ]
    past = trailing(s, tr.shape, groups)
    sides = np.full(tr.shape, np.nan)
    sides[p0, col] = s["side"]
    with np.errstate(invalid="ignore"):
        agree = {
            k: np.nansum(sides == k, axis=1)
            / np.maximum(np.isfinite(sides).sum(axis=1), 1)
            for k in (-1, 1)
        }
    sigma = data["sigma"]
    beta = built["own"]["corr63"] * sigma.div(sigma[spy], axis=0)
    book = (
        pd.DataFrame(sides, index=tr.index, columns=tr.columns)
        .mul(beta)
        .mean(axis=1)
        .to_numpy()
    )
    lnsig = np.log(sigma)
    drawdown = np.log(tr / tr.rolling(base.YEAR, min_periods=base.YEAR).max()) / (
        sigma * np.sqrt(base.YEAR)
    )
    columns = {
        "p_down": p[keep, 0],
        "p_flat": p[keep, 1],
        "p_up": p[keep, 2],
        "margin": np.abs(score[keep]),
        "hit_etf": past[0][p0, col],
        "gain_etf": past[1][p0, col],
        "hit_class": past[2][p0, col],
        "gain_class": past[3][p0, col],
        "sigma": sigma.to_numpy()[p0, col],
        "sigma_chg": (lnsig - lnsig.shift(21)).to_numpy()[p0, col],
        "drawdown": drawdown.to_numpy()[p0, col],
        "crowd": np.where(s["side"] > 0, agree[1][p0], agree[-1][p0]),
        "net_beta": book[p0],
    }
    columns |= {n: x.to_numpy()[p0] for n, x in built["market"].items()}
    columns |= {
        n: x.to_numpy()[p0, col]
        for n, x in built["own"].items()
        if n.startswith("class_")
    }
    columns |= {n: x.to_numpy()[p0] for n, x in calendar.items()}
    trees = pd.DataFrame(columns).astype(np.float32)
    linear = trees.fillna(0.0)
    extra = {
        f"{n}_missing": trees[n].isna().astype(np.float32)
        for n in trees
        if trees[n].isna().any()
    }
    s["w"] = attribution(s, data)
    return s, trees, pd.concat([linear, pd.DataFrame(extra)], axis=1)


def make(
    built: dict, label: str, calendar: pd.DataFrame, first: int, spy: str = "SPY"
) -> dict:
    """kind -> (signals, features) from model one of that kind."""
    ev = base.events(built["data"], label, built["classes"])
    trees, linear = panel.matrices(built, ev)
    probs = controls_items.walk_forward(
        {"logistic": linear, "hgb": trees}, ev, built["data"]["tr"].index, first
    )
    out = {}
    for kind, p in probs.items():
        s, t, lin = frame(built, ev, p, calendar, spy)
        out[kind] = (s, lin if kind == "logistic" else t)
    return out


def signals(cache: str, label: str, out: str) -> None:
    with open(cache, "rb") as f:
        built = pickle.load(f)
    cal = built["data"]["tr"].index
    clock = str(cal[-1].date())
    events = loader.events(clock, features_e.EVENTS, "1999-01-01")
    events = events.assign(day=pd.to_datetime(events["reference_date"]))
    made = make(built, label, to_next(cal, events), FIRST_ONE)
    with open(out, "wb") as f:
        pickle.dump(
            {
                "cal": cal,
                "shape": built["data"]["tr"].shape,
                "label": label,
                "made": made,
            },
            f,
        )
    print("saved", {k: (len(s), x.shape[1]) for k, (s, x) in made.items()})


def one(task: tuple) -> list:
    kind, ic, draw = task
    rows = []
    for m, (s, x) in _STATE["made"].items():
        seed = [
            walk.SEED,
            base.LABELS.index(_STATE["label"]),
            30 + list(control.KINDS).index(kind),
            int(ic * 1000),
            draw,
        ]
        rng = np.random.default_rng(seed)
        syn = control.synthetic(s, *_STATE["shape"], kind, ic, rng)
        f = pd.concat([x, s[["meta", "w", "p0", "p1"]]], axis=1).assign(
            syn=syn.astype(np.float32)
        )
        splits = reads.folds(f, _STATE["cal"])
        _, delta, w = reads.cv(
            f, splits, m, [*x.columns, "syn"], {"syn": ["syn"]}, seed
        )
        value, lo, hi = reads.Months(s["t0"]).ratio(w * delta["syn"], w)
        corr = float(np.corrcoef(syn, s["meta"])[0, 1])
        rows.append(
            {
                "label": _STATE["label"],
                "kind": kind,
                "ic": ic,
                "draw": draw,
                "model": m,
                "value": value,
                "lo": lo,
                "hi": hi,
                "realized_corr": corr,
            }
        )
    return rows


def _init(path: str) -> None:
    with open(path, "rb") as f:
        _STATE.update(pickle.load(f))


def planted(path: str, label: str, workers: str = "5") -> None:
    done = set()
    if OUT.exists():
        done = {
            tuple(r)
            for r in loader.results(OUT.name)[["label", "kind", "ic", "draw"]]
            .to_numpy()
            .tolist()
        }
    tasks = [
        (k, ic, d)
        for k, ic in controls.PLANTED
        for d in range(controls.DRAWS)
        if (label, k, ic, d) not in done
    ]
    with ProcessPoolExecutor(int(workers), initializer=_init, initargs=(path,)) as pool:
        futures = [pool.submit(one, t) for t in tasks]
        for n, future in enumerate(as_completed(futures), 1):
            pd.DataFrame(future.result()).to_csv(
                OUT, mode="a", header=not OUT.exists(), index=False, float_format="%.8g"
            )
            print(label, f"{n}/{len(tasks)}", flush=True)


def summary() -> None:
    controls.summary(OUT.name, "controls_planted_m2_summary.csv")


def smoke() -> None:
    """Every path on small made-up data, both labels."""
    built = controls_items.made_up_built()
    data, cal = built["data"], built["data"]["tr"].index
    days = pd.date_range(cal[0], cal[-1], freq="28D")
    events = pd.DataFrame(
        {"id": np.resize(features_e.EVENTS, len(days)), "scheduled": True, "day": days}
    )
    calendar = to_next(cal, events)
    d = events.loc[events["id"] == "CPI", "day"]
    assert calendar["to_cpi"].iloc[300] == min(
        cal.searchsorted(d[d > cal[300]].iloc[0]) - 300, FAR
    )
    for label in base.LABELS:
        ev = base.events(data, label, built["classes"])
        some = ev.sample(40, random_state=0)
        w = attribution(ev, data)[some.index]
        raw = []
        for r in some.itertuples():
            mates = ev[ev["col"] == r.col]
            total = sum(
                (data["excess"].iat[u, r.col] - r.mu)
                / max(((mates["p0"] < u) & (mates["p1"] >= u)).sum(), 1)
                for u in range(r.p0 + 1, r.p1 + 1)
            )
            raw.append(abs(total / r.sigma))
        assert np.corrcoef(w, raw)[0, 1] > 0.999999, np.corrcoef(w, raw)
        made = make(built, label, calendar, cal[-1].year - 2, spy="E00")
        s, x = made["hgb"]
        # the trailing hit rate against a plain filter, on signals that have a past
        checked = 0
        for i in range(len(s) // 3, len(s), len(s) // 7):
            row = s.iloc[i]
            past = s[
                (s["col"] == row["col"])
                & (s["p1"] <= row["p0"])
                & (s["p1"] > row["p0"] - WINDOW)
            ]
            got = x["hit_etf"].iloc[i]
            assert (np.isnan(got) and past.empty) or abs(
                got - past["meta"].mean()
            ) < 1e-6, (i, got, past["meta"].mean())
            checked += len(past) > 0
        assert checked >= 3
        _STATE.update(cal=cal, shape=data["tr"].shape, label=label, made=made)
        rows = one(("etf", 0.3, 0))
        assert all(r["lo"] > 0 for r in rows), rows
        print(label, "smoke ok", len(s), "signals", x.shape[1], "columns", flush=True)
    print("smoke ok")


if __name__ == "__main__":
    {"smoke": smoke, "signals": signals, "planted": planted, "summary": summary}[
        sys.argv[1]
    ](*sys.argv[2:])
