# 2026-12-16: created by researcher session spare-4 (lead goal G144). Rungs R1, R2, R4 of IDEA-096's ladder, train only.
"""Run rungs R1, R2 and R4 exactly as run_note.md fixes them (walk-forward, test years 2010-2021).

    DATA_LAKE_ROOT=... PYTHONPATH=. python <this folder>/ladder.py

Three trials (R1, R2, R4), each logged in sandbox_log.jsonl. Nothing after 2021-12-31 is read.
"""

from __future__ import annotations

import importlib.util
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_research.backtests.stats.sharpe_tests import deflated_sharpe_ratio
from alpha_research.portfolio.allocator import erc_weights

HERE = Path(__file__).resolve().parent
STUDIES = HERE.parent
G141 = STUDIES / "2026-12-16_eda_signal-decomposition"
G142 = STUDIES / "2026-12-16_eda_modular-book"
G143 = STUDIES / "2026-12-16_module-profiles"
OUT = HERE / "results"
LOG = HERE / "sandbox_log.jsonl"
TD = 252
FAM = ["EQ", "DURATION", "CREDIT", "COMMOD", "GOLD"]
MODULES = {
    "EQ": ["SPY", "IWM", "EFA", "EEM", "EWJ"],
    "DURATION": ["SHY", "IEF", "TLT", "TIP"],
    "CREDIT": ["LQD", "HYG", "EMB"],
    "COMMOD": ["USO", "CPER", "DBA", "GSG"],
    "GOLD": ["GLD", "SLV"],
}
TEST = ("2010-01-01", "2021-12-31")
EARLY = ("2008-01-01", "2009-12-31")
GROSS_CAP = 1.5
FLOOR_ALPHA = 0.90
FLOOR_COST = 0.0006
STATES = {
    "EQ": ("equity_drawdown", "vol_spike"),
    "DURATION": ("rates_rising", "stock_bond_corr_positive"),
    "CREDIT": ("equity_drawdown", "vol_spike"),
    "COMMOD": ("equity_drawdown", "bear_rebound"),
    "GOLD": ("rates_rising", "stock_bond_corr_positive"),
}
GRID = [(a, b) for a in (-0.5, 0.0, 0.5) for b in (-0.5, 0.0, 0.5)]
TILT = 0.1
EPISODES = {
    "2008": ("2008-01-01", "2008-12-31"),
    "2013 缩减恐慌": ("2013-05-22", "2013-06-24"),
    "2015-08": ("2015-08-01", "2015-08-31"),
    "2018 Q4": ("2018-10-01", "2018-12-31"),
    "2020-03": ("2020-03-01", "2020-03-31"),
}


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def record(run: str, kind: str, number, trial: bool = False) -> None:
    line = {
        "time": datetime.now(timezone(timedelta(hours=8))).isoformat(
            timespec="seconds"
        ),
        "run": run,
        "kind": kind,
        "read": "2006-08-01 to 2021-12-31",
        "data_to": "2021-12-31",
        "trial": trial,
        "number": number,
    }
    with LOG.open("a") as fh:
        fh.write(json.dumps(line, ensure_ascii=False) + "\n")


def lw_constant_corr(x: np.ndarray) -> np.ndarray:
    """Ledoit-Wolf (2003) shrinkage of the sample covariance toward constant correlation (daily units)."""
    t, n = x.shape
    x = x - x.mean(axis=0)
    s = x.T @ x / t
    sd = np.sqrt(np.diag(s))
    corr = s / np.outer(sd, sd)
    rbar = (corr.sum() - n) / (n * (n - 1))
    f = rbar * np.outer(sd, sd)
    np.fill_diagonal(f, np.diag(s))
    y = x**2
    pi_mat = y.T @ y / t - s**2
    pi_hat = pi_mat.sum()
    theta_ii = (x**3).T @ x / t - np.diag(s)[
        :, None
    ] * s  # theta[i, j] = E[(x_i^2 - s_ii)(x_i x_j - s_ij)]
    rho = np.diag(pi_mat).sum()
    for i in range(n):
        for j in range(n):
            if i != j:
                rho += (
                    rbar
                    / 2
                    * (sd[j] / sd[i] * theta_ii[i, j] + sd[i] / sd[j] * theta_ii[j, i])
                )
    gamma = ((f - s) ** 2).sum()
    delta = max(0.0, min(1.0, (pi_hat - rho) / gamma / t))
    return delta * f + (1 - delta) * s


def family_weights(streams: pd.DataFrame, rung: str) -> dict:
    """Weights per test year, fitted on the trailing 252 sessions to the last session of the year before."""
    out = {}
    for y in range(2008, 2022):
        win = streams.loc[:f"{y - 1}-12-31"].dropna().iloc[-252:]
        if len(win) < 252:
            raise SystemExit(f"fewer than 252 sessions before {y}")
        if rung == "R1":
            w = 1.0 / win.std().to_numpy()
        else:
            w = erc_weights(lw_constant_corr(win.to_numpy()))
        if (
            rung == "R3"
        ):  # R2 tilted by the expanding-window Sharpe, 90% shrunk (s = 0.1)
            exp_ = streams.loc[:f"{y - 1}-12-31"]
            sr = np.array(
                [
                    exp_[k].dropna().mean() / exp_[k].dropna().std() * np.sqrt(TD)
                    for k in FAM
                ]
            )
            w = np.clip(w / w.sum() * (1 + TILT * (sr - sr.mean())), 0.0, None)
        out[y] = pd.Series(w / w.sum(), index=FAM)
    return out


def fit_timing(monthly: pd.DataFrame, states: pd.DataFrame, years) -> dict:
    """R5 inner loop: per year and family, the grid point with the best Sharpe of the timed monthly return to Dec y-1."""
    out = {}
    lagged = states.shift(1)  # the state at month-end m sizes month m+1
    for y in years:
        m = monthly.loc[:f"{y - 1}-12-31"]
        s_ = lagged.reindex(m.index).fillna(0.0)
        out[y] = {}
        for k in FAM:
            a, b = STATES[k]
            r = m[k]
            best, best_sr = (0.0, 0.0), -np.inf
            for th in sorted(GRID, key=lambda z: abs(z[0]) + abs(z[1])):
                g = (1 + th[0] * s_[a] + th[1] * s_[b]).clip(0, 2)
                x = (g * r).dropna()
                sr = x.mean() / x.std() if x.std() > 0 else -np.inf
                if sr > best_sr + 1e-12:
                    best, best_sr = th, sr
            out[y][k] = best
    return out


def stats(x: pd.Series) -> dict:
    x = x.dropna()
    w = (1 + x).cumprod()
    dd = float((w / w.cummax() - 1).min())
    ann = float(x.mean() * TD)
    return {
        "excess": ann,
        "vol": float(x.std() * np.sqrt(TD)),
        "sharpe": float(x.mean() / x.std() * np.sqrt(TD)),
        "max_dd": dd,
        "calmar": ann / abs(dd) if dd < 0 else None,
    }


def window(x: pd.Series, a: str, b: str) -> float:
    return float((1 + x.loc[a:b]).prod() - 1)


def main() -> None:
    sg = load(G141 / "signals.py", "g141_signals")
    s = sg.setup()
    rf = s.ctx.rf
    univ = s.ctx.universe.index
    deep = next(r for r in s.b.ROWS if r.key == "deep")
    st = pd.read_csv(G143 / "results" / "streams.csv.gz", index_col=0, parse_dates=True)
    mh = pd.read_csv(
        G143 / "results" / "module_holdings.csv.gz",
        index_col=[0, 1],
        parse_dates=["date"],
    )
    s.b.locked(st)
    streams = st[FAM]
    H = {k: mh.loc[k].fillna(0.0) for k in FAM}
    dates = sorted(set().union(*[h.index for h in H.values()]))
    tickers = [t for k in FAM for t in MODULES[k]]
    H = {
        k: h.reindex(index=dates, columns=tickers).ffill().fillna(0.0)
        for k, h in H.items()
    }
    gate = s.gate.reindex(columns=tickers)
    ret = s.ret.reindex(columns=tickers)
    r0 = pd.read_csv(
        G142 / "results" / "r0_daily.csv.gz", index_col=0, parse_dates=True
    )
    spy = (s.ret["SPY"] - rf).reindex(univ)
    mix = (0.6 * s.ret["SPY"] + 0.4 * s.ret["IEF"] - rf).reindex(univ)
    from alpha_research.signals.regimes import regime_frame

    names = sorted({x for v in STATES.values() for x in v})
    reg = (
        regime_frame(names, research_clock="2021-12-31", start="2005-01-01")
        .reindex(univ)
        .fillna(0.0)
    )
    monthly = (1 + streams).groupby(streams.index.to_period("M")).prod() - 1
    monthly.index = monthly.index.to_timestamp("M")
    exr = ret.sub(rf.reindex(ret.index), axis=0)

    def make_timing(rg: pd.DataFrame):
        me = rg.groupby(rg.index.to_period("M")).last()
        me.index = me.index.to_timestamp("M")
        th = fit_timing(monthly, me, range(2008, 2022))

        def timing(d, y):
            row = rg.loc[:d].iloc[-1]
            return {k: float(np.clip(1 + th[y][k][0] * row[STATES[k][0]] + th[y][k][1] * row[STATES[k][1]], 0, 2)) for k in FAM}  # fmt: skip

        return timing, th

    def fast(w: pd.DataFrame) -> pd.Series:
        """Gross fast path for placebos: month-end weights held one month times ETF excess returns."""
        hw = w.reindex(univ).ffill().shift(1).loc[TEST[0] : TEST[1]]
        return (hw.fillna(0.0) * exr.reindex(hw.index).fillna(0.0)).sum(axis=1)

    def sharpe(x: pd.Series) -> float:
        return float(x.mean() / x.std() * np.sqrt(TD))

    def targets(fw: dict, start: str, timing=None):
        """Month-end targets after level, gross limit and trend score; with the family weights and gross binds."""
        rows, binds, fam_cap = {}, {}, {}
        for d in dates:
            if d < pd.Timestamp(start) - pd.Timedelta(days=10) or d > pd.Timestamp(
                TEST[1]
            ):
                continue
            y = (
                d.year + 1 if d.month == 12 else d.year
            )  # the December close decides for the next year
            if y not in fw:
                continue
            w = fw[y]
            g5 = timing(d, y) if timing else {k: 1.0 for k in FAM}
            x = sum(w[k] * g5[k] * H[k].loc[d] for k in FAM)
            past = ret.loc[:d].iloc[-63:].fillna(0.0)
            sig = float((past @ x).std() * np.sqrt(TD))
            k_t = 0.10 / sig if sig > 0 else 0.0
            xs = k_t * x
            g = float(xs.abs().sum())
            binds[d] = g > GROSS_CAP
            if g > GROSS_CAP:
                xs = xs * GROSS_CAP / g
            sc = gate.loc[:d].iloc[-1].fillna(0.0)
            xs = xs * sc
            rows[d] = xs
            fam_cap[d] = {k: float(xs[MODULES[k]].sum()) for k in FAM}
        return pd.DataFrame(rows).T, pd.Series(binds), pd.DataFrame(fam_cap).T

    def floor(base_total: pd.Series, gross: pd.Series, a: str, b: str):
        """R4: the continuous floor on the R2 book (without tiers): exposure m from the R4 book's own NAV."""
        r = base_total.loc[a:b]
        c = rf.reindex(r.index).fillna(0.0)
        gr = gross.reindex(r.index).ffill().fillna(0.0)
        nav, peak, m_prev, m_prev2 = 1.0, 1.0, 1.0, 1.0
        out, ms = [], []
        for i in range(len(r)):
            day = (
                m_prev * r.iloc[i]
                + (1 - m_prev) * c.iloc[i]
                - FLOOR_COST * abs(m_prev - m_prev2) * gr.iloc[i]
            )
            nav *= 1 + day
            peak = max(peak, nav)
            m = min(
                1.0, max(0.0, (nav - FLOOR_ALPHA * peak) / ((1 - FLOOR_ALPHA) * nav))
            )
            out.append(day)
            ms.append(m_prev)
            m_prev2, m_prev = m_prev, m
        return pd.Series(out, index=r.index), pd.Series(ms, index=r.index)

    res = {"run_note": "run_note.md", "test": TEST, "gross_cap": GROSS_CAP}
    daily, early, fws, binds_all, famcap, gross_m = {}, {}, {}, {}, {}, {}
    timing5, theta5 = make_timing(reg)
    wtest = {}
    for rung in ("R1", "R2", "R3", "R5"):
        fw = family_weights(streams, "R2" if rung == "R5" else rung)
        fws[rung] = fw
        tm = timing5 if rung == "R5" else None
        for tag, (a, b) in (("test", TEST), ("early", EARLY)):
            w, bnd, fc = targets(fw, a, tm)
            w = w.loc[: pd.Timestamp(b)]
            w = w.loc[w.index >= pd.Timestamp(a) - pd.Timedelta(days=10)]
            tiers = sg.passed(s, w, s.ctx.tiers, deep).loc[a:b]
            if tag == "test":
                daily[rung] = tiers - rf.reindex(tiers.index)
                daily[f"{rung}|no tiers"] = sg.passed(s, w, (), deep).loc[
                    a:b
                ]  # total return, for R4
                binds_all[rung] = bnd.loc[a:b]
                famcap[rung] = fc.loc[a:b]
                gross_m[rung] = w.abs().sum(axis=1)
                wtest[rung] = w
            else:
                early[rung] = tiers - rf.reindex(tiers.index)
                if rung == "R2":
                    early["R2|no tiers"] = sg.passed(s, w, (), deep).loc[a:b]
                    gross_m["R2|early"] = w.abs().sum(axis=1)
        new = rung in ("R3", "R5")
        kind = "trial: rung of IDEA-096's ladder, walk-forward 2010-2021 (and 2008-09 descriptive)" if new else "re-run of the 11:21 trial in the same script (identical code path), not a new trial"  # fmt: skip
        record(f"{rung} test years", kind, stats(daily[rung]), trial=new)
    r4, m4 = floor(daily["R2|no tiers"], gross_m["R2"], *TEST)
    daily["R4"] = r4 - rf.reindex(r4.index)
    e4, _ = floor(early["R2|no tiers"], gross_m["R2|early"], *EARLY)
    early["R4"] = e4 - rf.reindex(e4.index)
    binds_all["R4"], famcap["R4"] = binds_all["R2"], famcap["R2"].mul(m4.reindex(famcap["R2"].index, method="ffill").fillna(1.0), axis=0)  # fmt: skip
    record("R4 test years", "re-run of the 11:21 trial (R2 + floor), not a new trial", stats(daily["R4"]), trial=False)  # fmt: skip

    # ---------------------------------------------------------------- reading
    idx = daily["R1"].index
    book = pd.DataFrame(
        {
            "R0": r0["recorded|R0"].reindex(idx),
            "R0 candidate": r0["candidate|R0"].reindex(idx),
            "R1": daily["R1"],
            "R2": daily["R2"],
            "R3": daily["R3"],
            "R4": daily["R4"],
            "R5": daily["R5"],
            "SPY": spy.reindex(idx),
            "60/40": mix.reindex(idx),
        }
    )
    res["stats"] = {k: stats(book[k]) for k in book}
    t_years = 12

    def paired(a: str, b: str) -> dict:
        rho = float(book[a].corr(book[b]))
        se = float(np.sqrt(2 * (1 - rho) / t_years))
        sa, sb = res["stats"][a], res["stats"][b]
        gain = sa["sharpe"] - sb["sharpe"]
        dd_ok = sa["max_dd"] >= sb["max_dd"]
        cal_ok = (sa["calmar"] or -9) >= (sb["calmar"] or -9)
        return {
            "upper": a,
            "lower": b,
            "rho": rho,
            "se": se,
            "gain": gain,
            "gain_in_se": gain / se if se > 0 else None,
            "dd_ok": dd_ok,
            "calmar_ok": cal_ok,
            "pass": bool(gain >= 2 * se and dd_ok and cal_ok),
        }

    pairs = [
        ("R1", "R0"),
        ("R2", "R1"),
        ("R3", "R2"),
        ("R4", "R3"),
        ("R5", "R4"),
        ("R4", "R2"),
        ("R5", "R2"),
    ]
    pairs += [(u, "R1") for u in ("R3", "R4", "R5")]
    res["promotion"] = [paired(a, b) for a, b in pairs]
    # placebo for R4: block-bootstrap copies of the exposure series applied to R2 (no tiers)
    rng = np.random.default_rng(0)
    base = daily["R2|no tiers"].loc[TEST[0] : TEST[1]]
    c = rf.reindex(base.index).fillna(0.0)
    gr = gross_m["R2"].reindex(base.index).ffill().fillna(0.0)
    mv = m4.to_numpy()
    n = len(mv)
    sr_r2 = res["stats"]["R2"]["sharpe"]
    gains = []
    for _ in range(200):
        starts = rng.integers(0, n - 63, size=n // 63 + 1)
        mb = np.concatenate([mv[a : a + 63] for a in starts])[:n]
        prev2 = np.r_[mb[0], mb[:-1]]
        r = (
            mb * base.to_numpy()
            + (1 - mb) * c.to_numpy()
            - FLOOR_COST * np.abs(mb - prev2) * gr.to_numpy()
        )
        ex = r - c.to_numpy()
        gains.append(float(ex.mean() / ex.std() * np.sqrt(TD)) - sr_r2)
    real = res["stats"]["R4"]["sharpe"] - sr_r2
    res["placebo_R4"] = {
        "real_gain": real,
        "p95": float(np.percentile(gains, 95)),
        "median": float(np.median(gains)),
        "share_above_real": float(np.mean(np.array(gains) >= real)),
        "pass": bool(real > np.percentile(gains, 95)),
    }
    res["floor"] = {
        "mean_exposure": float(m4.mean()),
        "share_below_1": float((m4 < 0.999).mean()),
        "share_zero": float((m4 < 1e-6).mean()),
        "longest_zero_sessions": int(
            (m4 < 1e-6).astype(int).groupby((m4 >= 1e-6).cumsum()).sum().max()
        ),
    }
    # R5 placebo: block-bootstrap copies of the regime frame (all five together), theta refitted, fast path vs R2
    rng5 = np.random.default_rng(1)
    base5 = sharpe(fast(wtest["R2"]))
    real5 = sharpe(fast(wtest["R5"])) - base5
    regv, nr = reg.to_numpy(), len(reg)
    gains5 = []
    for _ in range(200):
        st_ = rng5.integers(0, nr - 63, size=nr // 63 + 1)
        rb = pd.DataFrame(
            np.concatenate([regv[a : a + 63] for a in st_])[:nr],
            index=reg.index,
            columns=reg.columns,
        )
        tm_b, _ = make_timing(rb)
        wb, _, _ = targets(fws["R2"], TEST[0], tm_b)
        gains5.append(sharpe(fast(wb.loc[: pd.Timestamp(TEST[1])])) - base5)
    res["placebo_R5"] = {
        "real_gain_fast_path": real5,
        "p95": float(np.percentile(gains5, 95)),
        "median": float(np.median(gains5)),
        "share_above_real": float(np.mean(np.array(gains5) >= real5)),
        "pass": bool(real5 > np.percentile(gains5, 95)),
        "gains": [round(g, 5) for g in gains5],
    }
    res["theta_R5"] = {
        str(y): {k: list(v) for k, v in th.items()}
        for y, th in theta5.items()
        if y >= 2010
    }
    res["params_R5"] = 2 * len(FAM)
    gser = pd.DataFrame(
        {
            d: timing5(d, d.year + 1 if d.month == 12 else d.year)
            for d in wtest["R5"].index
        }
    ).T
    res["timing_R5"] = {k: {"share_not_1": float((gser[k] != 1.0).mean()), "mean": float(gser[k].mean())} for k in FAM}  # fmt: skip
    record("R5 placebo", "200 block-bootstrap copies of the regime frame, theta refitted, fast gross path vs R2", {"real": real5, "p95": res["placebo_R5"]["p95"]})  # fmt: skip
    p = {(x["upper"], x["lower"]): x for x in res["promotion"]}
    placebo_ok = {"R4": res["placebo_R4"]["pass"], "R5": res["placebo_R5"]["pass"]}
    below = {"R2": "R1", "R3": "R2", "R4": "R3", "R5": "R4"}
    chosen = "R1"
    for rung in ("R2", "R3", "R4", "R5"):
        over_below = p[(rung, below[rung])]["pass"]
        over_chosen = (
            over_below if chosen == below[rung] else paired(rung, chosen)["pass"]
        )
        if over_below and over_chosen and placebo_ok.get(rung, True):
            chosen = rung
    res["chosen"] = chosen
    res["dsr_chosen"] = float(
        deflated_sharpe_ratio(book[chosen].dropna().to_numpy(), n_trials=5)
    )
    res["family_weights"] = {
        r: {str(y): v.round(4).to_dict() for y, v in fws[r].items()} for r in fws
    }
    res["gross_binds"] = {r: float(b.mean()) for r, b in binds_all.items()}
    res["capital_by_family"] = {r: {k: {"mean": float(f[k].mean()), "min": float(f[k].min()), "max": float(f[k].max())} for k in FAM} for r, f in famcap.items()}  # fmt: skip
    # episodes; 2008 from the separate early run (outside the test years)
    eps = {}
    for name, (a, b) in EPISODES.items():
        src = early if name == "2008" else book
        eps[name] = {
            k: window(src[k], a, b) for k in ("R1", "R2", "R3", "R4", "R5") if k in src
        }
        if name != "2008":
            eps[name].update({k: window(book[k], a, b) for k in ("R0", "60/40")})
        else:
            eps[name].update(
                {"R0": window(r0["recorded|R0"], a, b), "60/40": window(mix, a, b)}
            )
    res["episodes"] = eps
    # credit under each rung: its family weight, its capital, and its gross contribution in 2020-03
    cred = {}
    for r in ("R1", "R2", "R3", "R5"):
        w = wtest[r]
        hw = w.reindex(univ).ffill().shift(1).loc[TEST[0] : TEST[1]]
        cr = (hw[MODULES["CREDIT"]] * ret[MODULES["CREDIT"]].reindex(hw.index)).sum(
            axis=1
        )
        cred[r] = {
            "weight_min": float(
                min(v["CREDIT"] for y, v in fws[r].items() if y >= 2010)
            ),
            "weight_max": float(
                max(v["CREDIT"] for y, v in fws[r].items() if y >= 2010)
            ),
            "weight_2020": float(fws[r][2020]["CREDIT"]),
            "capital_mean": float(famcap[r]["CREDIT"].mean()),
            "capital_feb2020": float(famcap[r]["CREDIT"].loc["2020-02"].iloc[-1]),
            "return_2020_03": window(cr, "2020-03-01", "2020-03-31"),
            "return_a_year": float(cr.mean() * TD),
        }
    res["credit"] = cred
    OUT.mkdir(exist_ok=True)
    book.round(8).to_csv(
        OUT / "ladder_daily.csv.gz", compression={"method": "gzip", "mtime": 0}
    )
    pd.concat({r: f for r, f in famcap.items()}, names=["rung", "date"]).round(5).to_csv(OUT / "capital_by_family.csv.gz", compression={"method": "gzip", "mtime": 0})  # fmt: skip
    pd.DataFrame({"R4 exposure": m4}).round(5).to_csv(OUT / "r4_exposure.csv.gz", compression={"method": "gzip", "mtime": 0})  # fmt: skip
    res["placebo_R4"]["gains"] = [round(g, 5) for g in gains]
    res["placebo_R5_summary"] = {
        k: v for k, v in res["placebo_R5"].items() if k != "gains"
    }
    (OUT / "ladder.json").write_text(
        json.dumps(sg.clean(res), indent=1, ensure_ascii=False)
    )
    record("ladder reading", "promotion table, R4 and R5 placebos (200 copies each), credit and episodes", {"chosen": chosen, "promotion": [{k: x[k] for k in ("upper", "lower", "gain", "se", "pass")} for x in res["promotion"]]})  # fmt: skip
    print(json.dumps({k: res[k] for k in ("stats", "promotion", "placebo_R5_summary", "chosen", "dsr_chosen", "timing_R5", "theta_R5", "gross_binds", "floor", "credit", "episodes")}, indent=1, ensure_ascii=False, default=str)[:6000])  # fmt: skip


if __name__ == "__main__":
    main()
