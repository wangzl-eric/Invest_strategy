# 2026-12-19: created by researcher session for G162 (IDEA-100 EDA). Book swap of eda_plan.md §0, descriptive, not a trial.
"""Arm A (R1 recomputed through G144's code path) and arm B (DURATION replaced by module HC), train only.

    DATA_LAKE_ROOT=... PYTHONPATH=. python <this folder>/swap.py

Arm A must reproduce G144's saved R1 (``../2026-12-16_ladder-r1-r2-r4/results/ladder_daily.csv.gz``) to 1e-8 a day;
otherwise the script stops and no swap is read (plan §0). Writes ``results/swap_daily.csv.gz`` and
``results/swap_holdings.csv.gz``; one line per run in ``sandbox_log.jsonl``. Nothing after 2021-12-31 is read.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
STUDIES = HERE.parent
G144 = STUDIES / "2026-12-16_ladder-r1-r2-r4"
OUT, LOG = HERE / "results", HERE / "sandbox_log.jsonl"


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def log(event: str, **kw) -> None:
    rec = {"time": datetime.now().astimezone().isoformat(timespec="seconds"), "goal": "G162", "event": event, "trial": False, "data_to": "2021-12-31", **kw}  # fmt: skip
    with LOG.open("a") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def main() -> None:
    L = load(G144 / "ladder.py", "g144_ladder")
    C = load(HERE / "checks.py", "idea100_checks")
    sg = load(L.G141 / "signals.py", "g141_signals")
    s = sg.setup()
    rf = s.ctx.rf
    deep = next(r for r in s.b.ROWS if r.key == "deep")
    st = pd.read_csv(
        L.G143 / "results" / "streams.csv.gz", index_col=0, parse_dates=True
    )
    mh = pd.read_csv(
        L.G143 / "results" / "module_holdings.csv.gz",
        index_col=[0, 1],
        parse_dates=["date"],
    )
    s.b.locked(st)
    FAM, MOD = L.FAM, L.MODULES
    H = {k: mh.loc[k].fillna(0.0) for k in FAM}
    dates = sorted(set().union(*[h.index for h in H.values()]))
    tickers = [t for k in FAM for t in MOD[k]]
    tick_u = list(dict.fromkeys(tickers))
    H = {
        k: h.reindex(index=dates, columns=tickers).ffill().fillna(0.0)
        for k, h in H.items()
    }
    H = {k: h.T.groupby(level=0).sum().T.reindex(columns=tick_u) for k, h in H.items()}
    gate = s.gate.reindex(columns=tick_u)
    ret = s.ret.reindex(columns=tick_u)

    # module HC on the bench's own prices (same vendor as the book) and the bench's cash
    hc = C.build_hc(s.ret, rf.reindex(s.ret.index).fillna(0.0))
    legs = hc.legs.reindex(dates, method="ffill").fillna(0.0)
    ratio = hc.h.reindex(dates, method="ffill").fillna(0.0)

    def leg(f: str, d) -> pd.Series:
        v = pd.Series(0.0, index=tick_u)
        v[f] = legs.at[d, f]
        v["IEF"] -= legs.at[d, f] * ratio.at[d, f]
        return v

    def targets(fw: dict, start: str, end: str, arm: str):
        rows, hcp = {}, {}
        for d in dates:
            if d < pd.Timestamp(start) - pd.Timedelta(days=10) or d > pd.Timestamp(
                L.TEST[1]
            ):
                continue
            y = d.year + 1 if d.month == 12 else d.year
            if y not in fw:
                continue
            w = fw[y]
            if arm == "A":
                x = sum(w[k] * H[k].loc[d] for k in FAM)
                hx = None
            else:
                x = sum(w[k] * H[k].loc[d] for k in FAM if k != "DURATION")
                hl, hh = w["DURATION"] * leg("LQD", d), w["DURATION"] * leg("HYG", d)
                x = x + hl + hh
            past = ret.loc[:d].iloc[-63:].fillna(0.0)
            sig = float((past @ x).std() * np.sqrt(L.TD))
            k_t = 0.10 / sig if sig > 0 else 0.0
            xs = k_t * x
            g = float(xs.abs().sum())
            fac = k_t * (L.GROSS_CAP / g if g > L.GROSS_CAP else 1.0)
            sc = gate.loc[:d].iloc[-1].fillna(0.0)
            if arm == "A":
                xs = xs * (L.GROSS_CAP / g if g > L.GROSS_CAP else 1.0) * sc
            else:
                other = (x - hl - hh) * fac * sc
                hx = fac * (
                    sc["LQD"] * hl + sc["HYG"] * hh
                )  # the IEF hedge scales with the leg it hedges
                xs = other + hx
                hcp[d] = hx
            rows[d] = xs
        w = pd.DataFrame(rows).T
        w = w.loc[: pd.Timestamp(end)]
        w = w.loc[w.index >= pd.Timestamp(start) - pd.Timedelta(days=10)]
        return w, (pd.DataFrame(hcp).T if hcp else None)

    def hc_row(hcp: pd.DataFrame):
        def act(day):
            def at(t):
                return hcp.loc[:t].iloc[-1].reindex(day.base.index).fillna(0.0)

            base = day.base - at(
                day.date
            )  # the hedged pair closed to cash for the alarm
            b0 = day.base_at_start - at(day.start)
            return s.b.credit_to_treasuries(
                s.b.Day(day.date, day.start, base, b0, day.past, day.ratio)
            )

        return s.b.Row(
            "deep_hc",
            deep.alarm,
            act,
            reference=True,
            definition="deep alarm; CREDIT as recorded, HC closed",
        )

    saved = pd.read_csv(
        G144 / "results" / "ladder_daily.csv.gz", index_col=0, parse_dates=True
    )["R1"]
    streams_A = st[FAM]
    streams_B = streams_A.copy()
    streams_B["DURATION"] = hc.daily.reindex(st.index)
    out, hold = {}, {}
    for arm, strm in (("A", streams_A), ("B", streams_B)):
        fw = L.family_weights(strm, "R1")
        for tag, (a, b) in (("", L.TEST), ("|early", L.EARLY)):
            w, hcp = targets(fw, a, b, arm)
            row = deep if arm == "A" else hc_row(hcp)
            r = sg.passed(s, w, s.ctx.tiers, row).loc[a:b]
            out[arm + tag] = r - rf.reindex(r.index)
            hold[arm + tag] = w
            if arm == "A" and tag == "":
                diff = float((out["A"] - saved.reindex(out["A"].index)).abs().max())
                log(
                    "arm A reproduction",
                    max_abs_daily_diff=diff,
                    days=int(len(out["A"])),
                )
                print("arm A vs G144 R1: max |diff| =", diff)
                if not diff <= 1e-8:
                    raise SystemExit(
                        "arm A does not reproduce G144's R1 to 1e-8: stop, no swap is read (plan §0)"
                    )
        log(
            f"arm {arm} family weights",
            weights={y: {k: round(float(v), 4) for k, v in fw[y].items()} for y in fw},
        )
    daily = pd.DataFrame(out)
    OUT.mkdir(exist_ok=True)
    daily.round(10).to_csv(OUT / "swap_daily.csv.gz")
    pd.concat(hold, names=["arm", "date"]).round(8).to_csv(OUT / "swap_holdings.csv.gz")
    for k in ("A", "B"):
        log(
            f"arm {k} 2010-2021",
            **{
                m: round(float(v), 4)
                for m, v in L.stats(daily[k]).items()
                if v is not None
            },
        )


if __name__ == "__main__":
    main()
