# 2026-12-19: created by researcher session spare-4 (lead goal G171). Design: holdout_plan.md. --go has NOT been run.
"""IDEA-105's one counted test: TC against LO on CME settles, 2022-01 onward. Frozen; one run.

    PYTHONPATH=. python <this folder>/holdout.py --check   # clock 2021-12-31: must give back G163's saved CME curves
    PYTHONPATH=. python <this folder>/holdout.py --go      # the one run; refuses without a clear holdout_precheck.json

``--check`` reads nothing after 2021-12-31. ``--go`` is the counted trial and refuses a second time.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path

import checks as C  # this folder (scale_ex_ante, month, rule, stats_m)
import numpy as np
import pandas as pd
import pst
import yaml

cta = pst.cta  # G161's engine, loaded by path
HERE = Path(__file__).resolve().parent
SPEC, RESULT = HERE / "holdout_spec.yaml", HERE / "results/holdout.json"
PRECHECK, LOG = HERE / "holdout_precheck.json", HERE / "sandbox_log.jsonl"
TRAIN = "2021-12-31"


def log(event: str, **kw) -> None:
    row = {
        "time": datetime.now().astimezone().isoformat(timespec="seconds"),
        "goal": "G171",
        "event": event,
        **kw,
    }
    with LOG.open("a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def arms(clock: str, floor_bps: float, multiple: float = 1.0) -> dict:
    """LO and TC (daily, scaled to 10%) and the ES/ZN 60/40 proxy, on CME settles up to ``clock``."""
    cta.END = clock  # cta.load reads the module's END; nothing later is loaded
    d = cta.load()
    d.cost_rate = d.cost_rate.clip(lower=floor_bps / 1e4) * multiple
    sig = cta.ann_vol(d.ret)
    F = cta.combined(cta.trend_forecast(d, sig), cta.carry_forecast(d, sig))
    start = cta.book_start(d)
    ten = pd.DataFrame(10.0, index=sig.index, columns=sig.columns)
    out = {}
    for n, f in (("LO", ten), ("TC", F)):
        b = cta.run_book(d, f, sig, classes=cta.COMMODITY, start=start)
        net = b.net.loc[start:]
        out[n] = (C.scale_ex_ante(net) * net).dropna()
    out["P6040"] = d.ret["ES"].fillna(0.0) * 0.6 + d.ret["ZN"].fillna(0.0) * 0.4
    return out


def check() -> None:
    a = arms(TRAIN, 0.0)
    saved = pd.read_csv(
        HERE / "results/seen_cme_daily.csv.gz", index_col=0, parse_dates=True
    )
    gap = max(
        float((a[n].reindex(saved.index) - saved[n]).abs().max()) for n in ("LO", "TC")
    )
    lab = a["P6040"].loc["2011-06-01":].rename("P6040")
    lab.round(8).rename_axis("date").to_csv(HERE / "results/seen_cme_label.csv")
    res = {"largest_daily_gap": gap}
    for name, floor, mult in (
        ("per_contract", 0.0, 1),
        ("5bp_floor", 5.0, 1),
        ("5bp_floor_2x", 5.0, 2),
    ):
        b = a if floor == 0 else arms(TRAIN, floor, mult)
        m = {n: C.month(b[n].loc["2011-06-01":]) for n in ("LO", "TC")}
        pm = C.month(b["P6040"].loc["2011-06-01":]).reindex(m["TC"].index)
        r = C.rule(m["TC"] - m["LO"], pm)
        res[name] = {k: r[k] for k in ("months", "down_months", "mean_down_pct", "p")}
    (HERE / "results/holdout_check.json").write_text(json.dumps(res, indent=1) + "\n")
    log("holdout_check", trial=False, clock=TRAIN, **res)
    print(json.dumps(res, indent=1))
    if gap > 1e-6:
        raise SystemExit("the frozen script does not give back G163's saved curves")


def bh(family: str, p: float) -> float:
    from alpha_research.signals.ledger import SignalLedger

    v = np.sort(np.append(SignalLedger().family_pvalues(family).fillna(1.0), p))
    adj = np.minimum.accumulate((v * len(v) / np.arange(1, len(v) + 1))[::-1])[::-1]
    return float(adj[np.searchsorted(v, p)])


def go() -> None:
    sha = hashlib.sha256(SPEC.read_bytes()).hexdigest()
    ok = json.loads(PRECHECK.read_text()) if PRECHECK.exists() else {}
    if ok.get("verdict") != "clear" or ok.get("spec_sha256") != sha:
        raise SystemExit("refused: no clear holdout_precheck.json for this exact spec")
    if RESULT.exists():
        raise SystemExit("refused: the one run has been made")
    s = yaml.safe_load(SPEC.read_text())
    w0, w1 = s["window"]["first_month"], s["window"]["last_month"]
    clock = str(pd.Period(w1, "M").end_time.date())
    log("holdout_go_start", trial=True, spec_sha256=sha)
    out = {"spec_sha256": sha, "window": [w0, w1]}
    for name, mult in (("primary", 1), ("cost_2x", 2)):
        a = arms(clock, s["costs"]["floor_bps_one_way"], mult)
        m = {n: C.month(a[n]).loc[w0:w1] for n in ("LO", "TC")}
        pm = C.month(a["P6040"]).reindex(m["TC"].index)
        D = m["TC"] - m["LO"]
        ex = D.index.year != s["rule"]["excluded_year"]
        legs = {"full": C.rule(D, pm), "without_2022": C.rule(D[ex], pm[ex])}
        for leg in legs.values():
            leg["bh_p"] = round(bh(s["family"], leg["p"]), 4)
        out[name] = {**legs, "LO": C.stats_m(m["LO"]), "TC": C.stats_m(m["TC"])}
        if name == "primary":
            pd.DataFrame(a).loc[w0:w1].to_csv(HERE / "results/holdout_daily.csv.gz")
    f, x = out["primary"]["full"], out["primary"]["without_2022"]
    lim, few = s["rule"]["bh_adjusted_p_max"], s["rule"]["min_down_months_without_2022"]
    if f["bh_p"] <= lim and x["bh_p"] <= lim:
        out["verdict"] = "PASS" if x["down_months"] >= few else "CANNOT TELL"
    else:
        out["verdict"] = "FAIL"
    RESULT.write_text(json.dumps(out, indent=1) + "\n")
    log("holdout_go_done", trial=True, verdict=out["verdict"])
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true")
    g.add_argument("--go", action="store_true")
    check() if ap.parse_args().check else go()
