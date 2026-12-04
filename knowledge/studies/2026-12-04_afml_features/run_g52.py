"""G52 runs (plan.md s.6-s.7). Each real read is logged in data/looks.json and refuses to overwrite."""

import argparse
import json
import subprocess
from datetime import datetime
from pathlib import Path

import control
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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["counts", "control"])
    {"counts": counts, "control": run_control}[ap.parse_args().step]()


if __name__ == "__main__":
    main()
