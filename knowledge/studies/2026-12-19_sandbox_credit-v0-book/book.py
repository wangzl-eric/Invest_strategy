# 2026-12-19: created for G170 (IDEA-100, V0 in the book). Plan: plan.md (57d46ab1), committed before any run.
"""Plan §2: R1 (arm A) against R1 with DURATION replaced by HC, V0 or V3 (arms B), train only.

    DATA_LAKE_ROOT=... PYTHONPATH=. python <this folder>/book.py

G162's swap (``../2026-12-16_eda_credit-spread-hedged/swap.py``) with the module as the only change. Arm A must
reproduce G144's saved R1 and arm B-HC G162's saved arm B to 1e-8 a day, or nothing is read. Nothing after 2021-12-31
is read. Uncounted; every run appends to sandbox_log.jsonl. Writes results/book_daily.csv.gz, results/book_holdings.csv.gz (target weights before
the gate tiers and STRESS) and results/book.json.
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
G162 = STUDIES / "2026-12-16_eda_credit-spread-hedged"
G169 = STUDIES / "2026-12-19_sandbox_credit-vol-scaling"
OUT, LOG = HERE / "results", HERE / "sandbox_log.jsonl"
FUNDS = ["LQD", "HYG"]
CRASH = {
    "2008": ("2008-09-01", "2009-03-09"),
    "2011": ("2011-07-22", "2011-10-03"),
    "2015-16": ("2015-08-17", "2016-02-11"),
    "2018Q4": ("2018-10-01", "2018-12-24"),
    "2020": ("2020-02-19", "2020-03-23"),
}
MODULES = {  # G169's variants, plan §2
    "V0": dict(weights="equal", est=None, scale=False),
    "V3": dict(weights="risk", est=63, scale=True, cap=1.0),
}


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def log(event: str, **kw) -> None:
    rec = {
        "time": datetime.now().astimezone().isoformat(timespec="seconds"),
        "goal": "G170",
        "event": event,
        "trial": False,
        "data_to": "2021-12-31",
        **kw,
    }
    with LOG.open("a") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False, default=float) + "\n")


def main() -> None:
    L = load(G144 / "ladder.py", "g144_ladder")
    C = load(G162 / "checks.py", "idea100_checks")
    R = load(G169 / "run.py", "g169_run")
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
    cash = rf.reindex(s.ret.index).fillna(0.0)

    # the modules on the bench's own prices and cash (same vendor as the book)
    hc = C.build_hc(s.ret, cash)
    pair = R.Pair(s.ret, cash)
    mods = {"HC": (hc.legs, hc.h, hc.daily)}
    for k, v in MODULES.items():
        d, W, _ = pair.run(**v)
        mods[k] = (W[FUNDS], pair.h, d)
    # V1 of G169 is HC: check the Pair path still equals build_hc here
    d1, _, _ = pair.run(weights="risk", est=63, scale=True)
    v1_diff = float((d1 - hc.daily.reindex(d1.index)).abs().max())
    log("V1 (Pair) vs HC on the bench prices", max_abs_daily_diff=v1_diff)

    def targets(fw: dict, start: str, end: str, legs_m, ratio_m):
        if legs_m is not None:
            legs = legs_m.reindex(dates, method="ffill").fillna(0.0)
            ratio = ratio_m.reindex(dates, method="ffill").fillna(0.0)

        def leg(f: str, d) -> pd.Series:
            v = pd.Series(0.0, index=tick_u)
            v[f] = legs.at[d, f]
            v["IEF"] -= legs.at[d, f] * ratio.at[d, f]
            return v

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
            if legs_m is None:
                x = sum(w[k] * H[k].loc[d] for k in FAM)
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
            if legs_m is None:
                xs = xs * (L.GROSS_CAP / g if g > L.GROSS_CAP else 1.0) * sc
            else:
                other = (x - hl - hh) * fac * sc
                hx = fac * (
                    sc["LQD"] * hl + sc["HYG"] * hh
                )  # hedge scales with its leg
                xs = other + hx
                hcp[d] = hx
            rows[d] = xs
        w = pd.DataFrame(rows).T
        w = w.loc[: pd.Timestamp(end)]
        w = w.loc[w.index >= pd.Timestamp(start) - pd.Timedelta(days=10)]
        return w, (pd.DataFrame(hcp).T if hcp else None)

    def pair_row(hcp: pd.DataFrame):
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
            definition="deep alarm; CREDIT as recorded, hedged pair closed",
        )

    saved_A = pd.read_csv(
        G144 / "results" / "ladder_daily.csv.gz", index_col=0, parse_dates=True
    )["R1"]
    saved_B = pd.read_csv(
        G162 / "results" / "swap_daily.csv.gz", index_col=0, parse_dates=True
    )
    arms = {"A": (st[FAM], None, None)}
    for k, (legs_m, ratio_m, daily) in mods.items():
        strm = st[FAM].copy()
        strm["DURATION"] = daily.reindex(st.index)
        arms[f"B-{k}"] = (strm, legs_m, ratio_m)
    out, fws, hold = {}, {}, {}
    for arm, (strm, legs_m, ratio_m) in arms.items():
        fw = L.family_weights(strm, "R1")
        fws[arm] = {
            int(y): {k: round(float(v), 4) for k, v in fw[y].items()} for y in fw
        }
        for tag, (a, b) in (("", L.TEST), ("|early", L.EARLY)):
            w, hcp = targets(fw, a, b, legs_m, ratio_m)
            row = deep if legs_m is None else pair_row(hcp)
            r = sg.passed(s, w, s.ctx.tiers, row).loc[a:b]
            out[arm + tag] = r - rf.reindex(r.index)
            hold[arm + tag] = w
        ref = {"A": saved_A, "B-HC": saved_B.get("B")}.get(arm)
        if ref is not None:
            diff = float((out[arm] - ref.reindex(out[arm].index)).abs().max())
            log(f"{arm} reproduction", max_abs_daily_diff=diff, days=int(len(out[arm])))
            print(f"{arm} vs saved: max |diff| = {diff:.2e}")
            if not diff <= 1e-8:
                raise SystemExit(
                    f"{arm} does not reproduce the saved run to 1e-8: stop (plan §2)"
                )
    daily = pd.DataFrame(out)
    OUT.mkdir(exist_ok=True)
    daily.round(10).to_csv(OUT / "book_daily.csv.gz")
    pd.concat(hold, names=["arm", "date"]).round(8).to_csv(OUT / "book_holdings.csv.gz")

    res = {"v1_pair_vs_hc_max_diff": v1_diff, "family_weights": fws, "arms": {}}
    A = daily["A"].dropna()
    T = len(A) / L.TD
    for arm in arms:
        x = daily[arm].dropna()
        st_ = L.stats(x)
        st_["crash"] = {
            k: L.window(pd.concat([daily[arm + "|early"], x]).dropna(), a, b)
            for k, (a, b) in CRASH.items()
        }
        if arm != "A":
            rho = float(np.corrcoef(A, x.reindex(A.index))[0, 1])
            se = float(np.sqrt(2 * (1 - rho) / T))
            st_.update(
                gain=st_["sharpe"] - L.stats(A)["sharpe"],
                rho=rho,
                se=se,
                line=2 * se,
            )
        st_["early"] = L.stats(daily[arm + "|early"])
        res["arms"][arm] = st_
        log(
            f"arm {arm} 2010-2021",
            **{k: v for k, v in st_.items() if not isinstance(v, dict)},
        )
    res["years"] = T
    (OUT / "book.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    for arm, v in res["arms"].items():
        print(
            arm,
            {
                k: round(v[k], 4)
                for k in ("sharpe", "max_dd", "calmar", "gain", "line")
                if k in v and v[k] is not None
            },
            {k: round(c, 4) for k, c in v["crash"].items()},
        )


if __name__ == "__main__":
    main()
