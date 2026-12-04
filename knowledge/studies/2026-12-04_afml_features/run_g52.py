"""G52 runs (plan.md s.6-s.7). Each real read is logged in data/looks.json and refuses to overwrite."""

import argparse
import json
import subprocess
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

import control
import evaluate
import fam_d
import feats
import numpy as np
import pandas as pd
import reads
import walk

DATA = Path(__file__).resolve().parent / "data"
SIDES = {"long": 1, "short": -1}


def commit() -> str:
    out = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        capture_output=True,
        text=True,
        cwd=DATA.parent,
    )
    return out.stdout.strip()


def log_look(step: str, read: str, data_to: str) -> None:
    path = DATA / "looks.json"
    looks = json.loads(path.read_text()) if path.exists() else []
    looks.append(
        {
            "n": len(looks) + 1,
            "at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "step": step,
            "read": read,
            "data_to": data_to,
            "code_commit": commit(),
        }
    )
    path.write_text(json.dumps(looks, indent=1) + "\n")


def side_frame(ev: pd.DataFrame, sign: int) -> pd.DataFrame:
    """One side's events with their average-uniqueness weights."""
    f = ev[ev["side"] == sign].reset_index(drop=True)
    u = walk.uniqueness(f["col"].to_numpy(), f["p0"].to_numpy(), f["p1"].to_numpy())
    f["u"] = u
    f["w"] = u / np.nanmean(u)
    return f


def first_year(
    ev: pd.DataFrame, cal: pd.DatetimeIndex, primary: str, minimum: int = 500
) -> int:
    for year in range(2006, 2022):
        cut = walk.year_start(cal, year) - walk.EMBARGO
        done = ev["p0"] + feats.HORIZON[primary] < cut
        if all(int((done & (ev["side"] == s)).sum()) >= minimum for s in (1, -1)):
            return year
    raise SystemExit(f"{primary}: no year with {minimum} training events per side")


def counts() -> None:
    path = DATA / "counts.json"
    if path.exists():
        raise SystemExit("counts.json exists")
    data = feats.load()
    cal = data["tr"].index
    events = feats.build(data)
    out = {
        "calendar": [str(cal[0].date()), str(cal[-1].date())],
        "fred": feats.coverage(data),
        "primaries": {},
    }
    for p, ev in events.items():
        c, d = feats.common(ev), feats.common(ev, feats.USD)
        row = {
            "g49_eligible": len(ev),
            "common": len(c),
            "common_first": str(c["t0"].min().date()),
            "common_last_label_end": str(c["t1"].max().date()),
            "usd_sample": len(d),
            "usd_first": str(d["t0"].min().date()),
            "first_oos_year": first_year(c, cal, p),
            "first_oos_year_usd": first_year(d, cal, p),
            "missing_share": {
                k: round(float((~np.isfinite(ev[k])).mean()), 3) for k in feats.MAIN
            },
        }
        for name, s in SIDES.items():
            f = side_frame(c, s)
            row[name] = {"events": len(f), "effective_n": round(float(f["u"].sum()))}
        out["primaries"][p] = row
    DATA.mkdir(exist_ok=True)
    path.write_text(json.dumps(out, indent=1) + "\n")
    log_look(
        "counts",
        "event counts, uniqueness, series coverage; no feature paired with an outcome",
        feats.CLOCK_TRAIN,
    )
    print(json.dumps(out, indent=1))


def samples(primaries, usd: bool = False) -> tuple:
    data = feats.load()
    events = feats.build(data, primaries)
    return data, {
        p: feats.common(ev, feats.USD if usd else ()) for p, ev in events.items()
    }


def run_control() -> None:
    path = DATA / "control.csv"
    summary = DATA / "control_summary.csv"
    if summary.exists():
        raise SystemExit("control_summary.csv exists")
    data, events = samples(control.PRIMARIES)
    state = {"n_days": len(data["tr"]), "n_cols": data["tr"].shape[1]}
    for p, ev in events.items():
        for s in (1, -1):
            f = side_frame(ev, s)
            state[(p, s)] = (f, reads.folds(f, data["tr"].index), reads.Months(f["t0"]))
    if not path.exists():
        log_look(
            "control",
            "real labels with a synthetic feature; only the synthetic feature's importance read",
            feats.CLOCK_TRAIN,
        )
    control.run(state, path)
    table = control.summary(path)
    table.to_csv(summary, index=False)
    print(table.to_string(index=False))


def control_gate() -> pd.DataFrame:
    """Plan s.6: etf-shaped IC 0.05 found >= 16/20 and IC 0 falsely found <= 2/20, both primaries and sides."""
    table = pd.read_csv(DATA / "control_summary.csv")
    t = table[table["kind"] == "etf"].set_index(["primary", "side", "ic"])["sum"]
    for p in control.PRIMARIES:
        for s in (1, -1):
            if t[(p, s, 0.05)] < 16 or t[(p, s, 0.0)] > 2:
                raise SystemExit(
                    f"positive control failed for {p} side {s}: no real read"
                )
    return table


def run_eval(primaries, variants) -> None:
    control_gate()
    todo, nulls = [], []
    for variant in variants:
        prepared = []
        data, events = samples(primaries, usd=variant == "usd")
        cal = data["tr"].index
        for p, ev in events.items():
            out = DATA / p
            out.mkdir(parents=True, exist_ok=True)
            if variant == "d":
                n = len(ev)
                ev = fam_d.attach(data, ev)
                ev = ev[
                    np.isfinite(ev[fam_d.D].to_numpy(float)).all(axis=1)
                ].reset_index(drop=True)
                print(p, "events without family d:", n - len(ev))
            y0 = first_year(ev, cal, p)
            pending = [
                s for s in SIDES if not (out / f"{s}_{variant}_importance.csv").exists()
            ]
            if pending:
                log_look(
                    f"eval {p} {variant}",
                    f"features paired with meta-labels, sides {pending}, OOS from {y0}",
                    feats.CLOCK_TRAIN,
                )
            todo += [(p, s, variant, ev, cal, y0, out) for s in pending]
            prepared.append((p, ev, cal, out))
        nulls += [
            (p, s, variant, ev, cal, out) for p, ev, cal, out in prepared for s in SIDES
        ]
    with ProcessPoolExecutor(4) as pool:
        for fn, tasks in ((evaluate.one, todo), (evaluate.null_read, nulls)):
            for fut in as_completed([pool.submit(fn, t) for t in tasks]):
                print(fut.result(), flush=True)


NEW = ("tsmom", "vbreak")


def run_control_new() -> None:
    """Amendment 4 s.2: the same control for the new primaries, ETF-level shape only."""
    path, done = DATA / "control_new.csv", DATA / "control_new_summary.csv"
    if done.exists():
        raise SystemExit("control_new_summary.csv exists")
    data, events = samples(NEW)
    state = {"n_days": len(data["tr"]), "n_cols": data["tr"].shape[1]}
    for p, ev in events.items():
        for s in (1, -1):
            f = side_frame(ev, s)
            state[(p, s)] = (f, reads.folds(f, data["tr"].index), reads.Months(f["t0"]))
    if not path.exists():
        log_look(
            "control new primaries",
            "real labels with a synthetic feature; only its importance read",
            feats.CLOCK_TRAIN,
        )
    control.run(state, path, primaries=NEW, kinds=("etf",))
    table = control.summary(path)
    table.to_csv(done, index=False)
    print(table.to_string(index=False))


def passing_cells(primaries) -> list:
    """Amendment 4: cells whose ETF-level control found IC 0.05 >= 16/20 with <= 2/20 false passes at IC 0."""
    name = (
        "control_new_summary.csv"
        if set(primaries) <= set(NEW)
        else "control_summary.csv"
    )
    table = pd.read_csv(DATA / name)
    t = table[table["kind"] == "etf"].set_index(["primary", "side", "ic"])["sum"]
    return [
        (p, side)
        for p in primaries
        for side, s in SIDES.items()
        if t[(p, s, 0.05)] >= 16 and t[(p, s, 0.0)] <= 2
    ]


def run_etf(primaries) -> None:
    cells = passing_cells(primaries)
    print("cells read:", cells, flush=True)
    data, events = samples(primaries)
    cal = data["tr"].index
    todo, nulls = [], []
    for p, ev in events.items():
        sides = [s for q, s in cells if q == p]
        if not sides:
            continue
        out = DATA / p
        out.mkdir(parents=True, exist_ok=True)
        n = len(ev)
        ev = fam_d.attach(data, ev)
        ev = ev[np.isfinite(ev[fam_d.D].to_numpy(float)).all(axis=1)].reset_index(
            drop=True
        )
        print(p, "events without family d:", n - len(ev), flush=True)
        y0 = first_year(ev, cal, p)
        pending = [s for s in sides if not (out / f"{s}_etf_importance.csv").exists()]
        if pending:
            log_look(
                f"eval {p} etf",
                f"families b, c1, d paired with meta-labels, sides {pending}, OOS from {y0}",
                feats.CLOCK_TRAIN,
            )
        todo += [(p, s, "etf", ev, cal, y0, out) for s in pending]
        nulls += [(p, s, "etf", ev, cal, out) for s in sides]
    with ProcessPoolExecutor(4) as pool:
        for fn, tasks in ((evaluate.one, todo), (evaluate.null_read, nulls)):
            for fut in as_completed([pool.submit(fn, t) for t in tasks]):
                print(fut.result(), flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["counts", "control", "eval", "control-new", "etf"])
    ap.add_argument("--primaries", nargs="+", default=list(control.PRIMARIES))
    ap.add_argument("--variants", nargs="+", default=["main", "usd"])
    args = ap.parse_args()
    if args.step == "eval":
        run_eval(tuple(args.primaries), args.variants)
    elif args.step == "etf":
        run_etf(tuple(args.primaries))
    else:
        {"counts": counts, "control": run_control, "control-new": run_control_new}[
            args.step
        ]()


if __name__ == "__main__":
    main()
