"""G53 drawdown early-warning scan (plan.md; DX71). Lake only, nothing after 2025-09-30.

Run one stage at a time:  python scan.py events | negative | positive | discovery | confirm | seen | usd
Each stage loads data cut at its own period end and writes its results under results/.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from knowledge.shared.eda.data import load_etf_panel, load_fred

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
SEED = 53
THETAS = (0.10, 0.15, 0.20)
HORIZONS = (21, 63)
PERIODS = {
    "discovery": ("1997-01-01", "2013-12-31"),
    "confirmation": ("2014-01-01", "2021-12-31"),
    "seen": ("2022-01-01", "2025-09-30"),
}
MIN_SHIFT, ALARM_Q, ALARM_WIN, ALARM_MIN = 126, 0.90, 1260, 252
CLUSTER_SPAN, MIN_CLUSTER, TAIL, COST = 63, 3, 21, 0.0005
MAX_TIME, MAX_FALSE = 0.20, 2.0

OTHER_BUCKETS = {
    "us_aggregate",
    "tips",
    "mbs",
    "munis",
    "floating_rate",
    "ig_credit",
    "gold",
    "silver",
    "crude_oil",
    "natural_gas",
    "platinum",
    "palladium",
    "copper",
    "agriculture",
    "wheat",
    "broad_commodity",
}
SECTORS = ["XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLK", "XLB", "XLF"]
# series id -> (take log, stress side, family)
FRED = {
    "VIXCLS": (True, 1, "volatility"),
    "BAA10Y": (False, 1, "credit"),
    "T10Y2Y": (False, -1, "rates"),
    "DGS10": (False, 1, "rates"),
    "DGS2": (False, 1, "rates"),
    "DTB3": (False, 1, "rates"),
    "DFII10": (False, 1, "rates"),
    "T10YIE": (False, -1, "rates"),
    "DTWEXBGS": (True, 1, "fx_liquidity"),
    "DEXJPUS": (True, -1, "fx_liquidity"),
    "WALCL": (True, -1, "fx_liquidity"),
    "WRESBAL": (True, -1, "fx_liquidity"),
    "TLAACBW027SBOG": (True, -1, "fx_liquidity"),
    "ICSA": (True, 1, "macro"),
    "UNRATE": (False, 1, "macro"),
    "PAYEMS": (True, -1, "macro"),
    "INDPRO": (True, -1, "macro"),
    "HOUST": (True, -1, "macro"),
    "RSAFS": (True, -1, "macro"),
    "CPIAUCSL": (True, 1, "macro"),
}
RATIOS = [
    ("HYG", "IEF", -1, "credit"),
    ("LQD", "IEF", -1, "credit"),
    ("XLY", "XLP", -1, "leadership"),
    ("XLI", "XLU", -1, "leadership"),
    ("XLF", "SPY", -1, "leadership"),
    ("SMH", "SPY", -1, "leadership"),
    ("IWM", "SPY", -1, "leadership"),
    ("EEM", "SPY", -1, "leadership"),
    ("RSP", "SPY", -1, "leadership"),
    ("XHB", "SPY", -1, "leadership"),
    ("IYT", "SPY", -1, "leadership"),
    ("XLB", "GLD", -1, "leadership"),
    ("GLD", "SPY", 1, "leadership"),
    ("TLT", "SPY", 1, "leadership"),
]


# ---------------------------------------------------------------- data
def universe() -> pd.Series:
    rows = yaml.safe_load(open("config/universe/core_etfs.yaml"))["etfs"]
    return pd.Series({r["ticker"]: r["bucket"] for r in rows if r["role"] == "core"})


def is_risk(bucket: str) -> bool:
    return not (bucket.startswith("ust_") or bucket in OTHER_BUCKETS)


def load(end: str, fred: bool = True) -> dict:
    buckets = universe()
    panel = load_etf_panel(list(buckets.index), start="1993-01-01", clock=end)
    cal = panel["ret"]["SPY"].dropna().index
    ret = panel["ret"].reindex(cal)
    tr = (1 + ret.fillna(0)).cumprod().where(ret.notna().cummax())
    d = {"buckets": buckets, "cal": cal, "ret": ret, "tr": tr}
    d["risk"] = [t for t in buckets.index if is_risk(buckets[t])]
    d["other"] = [t for t in buckets.index if not is_risk(buckets[t])]
    for k in ("close", "high", "low", "volume"):
        d[k] = panel[k].reindex(cal)
    if fred:
        ids, missing, frames = list(FRED) + ["VXVCLS", "DTB3"], [], {}
        for sid in dict.fromkeys(ids):
            try:
                s = load_fred([sid], start="1986-01-01", clock=end)[sid].dropna()
                frames[sid] = s.reindex(cal.union(s.index)).ffill().reindex(cal)
            except Exception as exc:  # a refused series is reported, never replaced
                missing.append(f"{sid}: {type(exc).__name__}: {str(exc)[:160]}")
        d["fred"], d["missing"] = pd.DataFrame(frames, index=cal), missing
    return d


# ---------------------------------------------------------------- events
def onsets_one(p: np.ndarray, theta: float) -> list:
    """(peak position, position where the theta fall is first reached)."""
    out = []
    s = pd.Series(p)
    is_high = (s >= s.rolling(252, min_periods=252).max()).to_numpy()
    for i in np.flatnonzero(is_high):
        rest = p[i + 1 :]
        up = np.flatnonzero(rest >= p[i])
        seg = rest[: up[0]] if len(up) else rest
        down = np.flatnonzero(seg <= p[i] * (1 - theta))
        if len(down):
            out.append((int(i), int(i + 1 + down[0])))
    return out


def all_onsets(d: dict) -> pd.DataFrame:
    cal, rows = d["cal"], []
    for t in d["buckets"].index:
        s = d["tr"][t].dropna()
        pos = cal.get_indexer(s.index)
        for theta in THETAS:
            for i, j in onsets_one(s.to_numpy(), theta):
                peak, cross = cal[pos[i]], cal[pos[j]]
                for name, (a, b) in PERIODS.items():
                    if pd.Timestamp(a) <= cross <= pd.Timestamp(b):
                        if name == "discovery" and peak < pd.Timestamp(a):
                            continue
                        rows.append(
                            (t, theta, name, peak, cross, int(pos[i]), int(pos[j]))
                        )
    ev = pd.DataFrame(
        rows, columns=["ticker", "theta", "period", "peak", "cross", "pos", "cpos"]
    )
    ev["pool"] = np.where(ev.ticker.isin(d["risk"]), "risk", "other")
    return ev


def clusters(ev: pd.DataFrame) -> pd.Series:
    """Anchored 63-session clusters over one set of onsets; -1 for dropped small ones."""
    order = ev.sort_values("pos")
    ids, anchor, k = [], None, -1
    for p in order.pos:
        if anchor is None or p - anchor > CLUSTER_SPAN:
            anchor, k = p, k + 1
        ids.append(k)
    c = pd.Series(ids, index=order.index)
    size = c.map(c.value_counts())
    return c.where(size >= MIN_CLUSTER, -1).reindex(ev.index)


# ---------------------------------------------------------------- candidates
def transforms(x: pd.Series, side: int) -> dict:
    roll = x.rolling(252, min_periods=252)
    return {
        "z252": side * (x - roll.mean()) / roll.std().replace(0, np.nan),
        "d21": side * (x - x.shift(21)),
        "d63": side * (x - x.shift(63)),
        "dist": side * (x - roll.max()),
    }


def candidates(d: dict) -> tuple:
    """date x candidate frame of signed transforms, and the (base, family) table."""
    tr, f, ret, cal = d["tr"], d["fred"], d["ret"], d["cal"]
    base = {}
    for sid, (take_log, side, fam) in FRED.items():
        if sid in f:
            x = f[sid]
            base[sid] = (np.log(x.where(x > 0)) if take_log else x, side, fam)
    if "VIXCLS" in f and "VXVCLS" in f:
        base["VIX_VXV"] = (np.log(f["VIXCLS"] / f["VXVCLS"]), 1, "volatility")
    for a, b, side, fam in RATIOS:
        base[f"{a}_{b}"] = (np.log(tr[a] / tr[b]), side, fam)

    def share(flag: pd.DataFrame, valid: pd.DataFrame) -> pd.Series:
        n = valid.sum(axis=1)
        return ((flag & valid).sum(axis=1) / n).where(n >= 20)

    ma = tr.rolling(200, min_periods=200).mean()
    hi = tr.rolling(252, min_periods=252).max()
    r21 = tr / tr.shift(21) - 1
    sec = ret[SECTORS]
    pairs = [
        sec[a].rolling(63, min_periods=63).corr(sec[b])
        for i, a in enumerate(SECTORS)
        for b in SECTORS[i + 1 :]
    ]
    rng = (d["high"]["SPY"] - d["low"]["SPY"]) / d["close"]["SPY"]
    structure = {
        "breadth200": (share(tr > ma, ma.notna()), -1),
        "share_at_high": (share(tr >= hi, hi.notna()), -1),
        "share_10_under": (share(tr < 0.9 * hi, hi.notna()), 1),
        "dispersion21": (r21.std(axis=1).where(r21.count(axis=1) >= 20), 1),
        "sector_corr63": (pd.concat(pairs, axis=1).mean(axis=1, skipna=False), 1),
        "spy_volume": (np.log(d["volume"]["SPY"].rolling(21).mean()), 1),
        "spy_range": (rng.rolling(21).mean(), 1),
    }
    for k, (x, side) in structure.items():
        base[k] = (x, side, "structure")
    cols, meta = {}, {}
    for name, (x, side, fam) in base.items():
        for tname, v in transforms(x, side).items():
            cols[f"{name}.{tname}"] = v
            meta[f"{name}.{tname}"] = (name, fam)
    changes = {t: ret[t] for t in ("SPY", "EEM", "TLT", "GLD", "HYG", "XLF")}
    if "DEXJPUS" in f:
        changes["DEXJPUS"] = np.log(f["DEXJPUS"]).diff()
    if "DGS10" in f:
        changes["DGS10"] = f["DGS10"].diff()
    for name, c in changes.items():
        v = c.rolling(21, min_periods=21).std() / c.rolling(
            252, min_periods=240
        ).std().replace(0, np.nan)
        cols[f"{name}.rvr"] = v
        meta[f"{name}.rvr"] = (name, "realised_vol")
    frame = pd.DataFrame(cols, index=cal).replace([np.inf, -np.inf], np.nan)
    return frame, pd.DataFrame(meta, index=["base", "family"]).T


def alarms(x: pd.DataFrame) -> tuple:
    q = x.rolling(ALARM_WIN, min_periods=ALARM_MIN).quantile(ALARM_Q)
    return (x >= q) & q.notna(), q.notna() & x.notna()


# ---------------------------------------------------------------- scoring
def trailing_any(a: np.ndarray, n: int) -> np.ndarray:
    """Circular: any alarm in the n positions ending at t."""
    ext = np.concatenate([a[-n:], a]).astype(np.int32)
    c = np.cumsum(ext)
    return (c[n:] - c[:-n]) > 0


class Period:
    """Everything about one period's onsets and pool returns, shared by all candidates."""

    def __init__(self, d: dict, name: str, pool: str = "risk"):
        a, b = PERIODS[name]
        cal = d["cal"]
        self.cal, self.name = cal, name
        self.start = int(cal.searchsorted(pd.Timestamp(a)))
        self.end = int(cal.searchsorted(pd.Timestamp(b), side="right")) - 1
        ev = all_onsets(d)
        ev = ev[(ev.period == name) & (ev.pool == pool)].copy()
        self.ev = {}
        for theta in THETAS:
            e = ev[ev.theta == theta].copy()
            e["cluster"] = clusters(e) if len(e) else []
            self.ev[theta] = e
        names = d[pool]
        tr = d["tr"][names]
        hist = tr.notna().rolling(252, min_periods=252).sum() >= 252
        self.eligible = hist.sum(axis=1).to_numpy().astype(float)
        high = (tr >= tr.rolling(252, min_periods=252).max()) & hist
        self.high_days = high.sum(axis=1).to_numpy().astype(float)
        ahead = pd.DataFrame(0.0, index=cal, columns=names)
        for t, g in self.ev[0.10].groupby("ticker"):
            flag = np.zeros(len(cal))
            flag[g.pos.to_numpy()] = 1
            ahead[t] = (
                pd.Series(flag[::-1]).rolling(63, min_periods=1).max().to_numpy()[::-1]
            )
        self.ahead = (ahead.to_numpy() * hist.to_numpy()).sum(axis=1)
        rf = (d["fred"]["DTB3"] / 100 / 252).fillna(0).to_numpy()
        self.rf = rf
        self.excess = np.nan_to_num(d["ret"][names].mean(axis=1).to_numpy() - rf)

    def score(self, alarm: np.ndarray, defined: np.ndarray) -> dict:
        ok = np.flatnonzero(defined[: self.end + 1])
        if len(ok) == 0:
            return {"evaluable": False}
        w0, w1 = max(self.start - 252, int(ok[0])), self.end
        t_len = w1 - w0 + 1
        if t_len < 4 * MIN_SHIFT:
            return {"evaluable": False}
        a = alarm[w0 : w1 + 1]
        shifts = np.arange(MIN_SHIFT, t_len - MIN_SHIFT + 1)
        res, zs, nulls = {"evaluable": True}, [], []
        for h in HORIZONS:
            r = trailing_any(a, h)
            for theta in THETAS:
                key = f"h{h}_t{int(theta * 100)}"
                e = self.ev[theta]
                e = e[(e.cluster >= 0) & (e.pos - h + 1 >= w0) & (e.pos <= w1)]
                n_c = e.cluster.nunique()
                res[f"clusters_{key}"] = n_c
                if n_c < 3:
                    continue
                size = e.groupby("cluster").pos.transform("size")
                w = (1.0 / size / n_c).groupby(e.pos - w0).sum()
                pos, weight = w.index.to_numpy(), w.to_numpy()
                obs = float(weight @ r[pos])
                null = r[(pos[None, :] - shifts[:, None]) % t_len] @ weight
                res[f"hit_{key}"] = obs
                res[f"base_{key}"] = float(null.mean())
                sd = null.std()
                if sd > 0:
                    zs.append((obs - null.mean()) / sd)
                    nulls.append((null - null.mean()) / sd)
                leads = []
                for p in e.pos:
                    seg = np.flatnonzero(a[p - w0 - h + 1 : p - w0 + 1])
                    if len(seg):
                        leads.append(h - 1 - seg[0])
                res[f"lead_{key}"] = float(np.median(leads)) if leads else np.nan
        first = self.ev[0.10]
        n10 = first[
            (first.cluster >= 0) & (first.pos - 20 >= w0) & (first.pos <= w1)
        ].cluster.nunique()
        res["n_clusters10"] = n10
        if not zs or n10 < 6:
            res["evaluable"] = False
            return res
        s = float(np.mean(zs))
        s_null = np.mean(nulls, axis=0)
        res["S"] = s
        res["p_S"] = float((1 + (s_null >= s).sum()) / (1 + len(s_null)))
        self._at_high(res, a, w0, w1)
        self._false(res, alarm, defined)
        self._cost(res, alarm, defined)
        res["within_limit"] = bool(
            res["time_in_alarm"] <= MAX_TIME and res["false_per_year"] <= MAX_FALSE
        )
        return res

    def _at_high(self, res, a, w0, w1):
        r = trailing_any(a, 21)
        e = self.ev[0.10]
        e = e[(e.pos - 20 >= w0) & (e.pos <= w1)]
        hd = self.high_days[w0 : w1 + 1].copy()
        hd[:20] = 0
        on = r[e.pos.to_numpy() - w0].mean() if len(e) else np.nan
        all_high = (hd @ r) / hd.sum() if hd.sum() else np.nan
        res["at_high_lift"] = float(on / all_high) if all_high > 0 else np.nan

    def _false(self, res, alarm, defined):
        span = np.arange(self.start, self.end + 1)
        span = span[defined[span]]
        days = span[alarm[span]]
        years = len(span) / 252
        res["years"] = years
        res["time_in_alarm"] = len(days) / len(span)
        groups = np.split(days, np.flatnonzero(np.diff(days) > 21) + 1)
        groups = [g for g in groups if len(g)]
        e = self.ev[0.10]
        false = 0
        for g in groups:
            hit = e[(e.pos >= g[0]) & (e.pos <= g[-1] + 63)].ticker.nunique()
            false += hit < 0.10 * self.eligible[g[0]]
        res["episodes_per_year"] = len(groups) / years
        res["false_per_year"] = false / years
        base = self.ahead[span].sum() / self.eligible[span].sum()
        prec = (
            self.ahead[days].sum() / self.eligible[days].sum() if len(days) else np.nan
        )
        res["precision"], res["base_rate"] = float(prec), float(base)
        res["precision_lift"] = float(prec / base)

    def _cost(self, res, alarm, defined):
        flag = pd.Series(alarm.astype(float)).rolling(TAIL, min_periods=1).max()
        weight = 1.0 - flag.shift(2).fillna(0).to_numpy()
        trade = np.abs(np.diff(weight, prepend=1.0))
        span = np.arange(self.start, self.end + 1)
        span = span[defined[span]]
        ex, rf = self.excess[span], self.rf[span]
        rule = weight[span] * ex - COST * trade[span]
        res["cost_value"] = float((rule - ex).mean() * 252)
        res["time_out"] = float(1 - weight[span].mean())
        for label, x in (("rule", rule), ("hold", ex)):
            nav = np.cumprod(1 + x + rf)
            res[f"sharpe_{label}"] = float(x.mean() / x.std() * np.sqrt(252))
            res[f"maxdd_{label}"] = float((nav / np.maximum.accumulate(nav) - 1).min())


def passes(res: dict) -> bool:
    return bool(
        res.get("evaluable")
        and res["p_S"] <= 0.05
        and res["within_limit"]
        and res["cost_value"] > 0
        and res["at_high_lift"] > 1
    )


def score_frame(period: Period, x: pd.DataFrame) -> pd.DataFrame:
    al, de = alarms(x)
    rows = {c: period.score(al[c].to_numpy(), de[c].to_numpy()) for c in x.columns}
    return pd.DataFrame(rows).T


def ar1(rng, phi: np.ndarray, n: int) -> np.ndarray:
    e = rng.standard_normal((n, len(phi)))
    out = np.empty_like(e)
    out[0] = e[0]
    s = np.sqrt(1 - phi**2)
    for t in range(1, n):
        out[t] = phi * out[t - 1] + s * e[t]
    return out


# ---------------------------------------------------------------- stages
def stage_events():
    d = load(PERIODS["seen"][1], fred=False)
    ev = all_onsets(d)
    rows = []
    for (period, pool, theta), g in ev.groupby(["period", "pool", "theta"]):
        c = clusters(g)
        rows.append(
            {
                "period": period,
                "pool": pool,
                "theta": theta,
                "onsets": len(g),
                "assets": g.ticker.nunique(),
                "clusters_3plus": c[c >= 0].nunique(),
                "onsets_in_them": int((c >= 0).sum()),
                "spy_onsets": int((g.ticker == "SPY").sum()),
            }
        )
    pd.DataFrame(rows).to_csv(OUT / "event_counts.csv", index=False)
    ev.drop(columns=["pos", "cpos"]).to_csv(OUT / "onsets.csv", index=False)
    spy = ev[(ev.ticker == "SPY")][["theta", "period", "peak", "cross"]]
    spy.to_csv(OUT / "spy_onsets.csv", index=False)
    print(pd.DataFrame(rows).to_string(index=False))
    print(spy.to_string(index=False))


def discovery_inputs():
    d = load(PERIODS["discovery"][1])
    x, meta = candidates(d)
    return d, x, meta, Period(d, "discovery")


def stage_negative():
    d, x, _, period = discovery_inputs()
    window = x.iloc[period.start : period.end + 1]
    phi = window.apply(lambda s: s.dropna().autocorr()).dropna()
    rng = np.random.default_rng(SEED)
    draws = rng.choice(phi.clip(-0.99, 0.9995).to_numpy(), 1000)
    fake = pd.DataFrame(ar1(rng, draws, len(d["cal"])), index=d["cal"])
    res = score_frame(period, fake)
    res.insert(0, "phi", draws)
    res.to_csv(OUT / "negative_control.csv")
    ev = res[res.evaluable.astype(bool)]
    s = ev.S.astype(float).to_numpy()
    n = int(x.shape[1])
    best = np.array([rng.choice(s, n).max() for _ in range(2000)])
    out = {
        "random_series": len(res),
        "evaluable": len(ev),
        "share_p05": float((ev.p_S <= 0.05).mean()),
        "share_pass_full_rule": float(
            np.mean([passes(r) for r in ev.to_dict("records")])
        ),
        "candidates": n,
        "best_S_of_n_random_p95": float(np.quantile(best, 0.95)),
        "phi_median": float(np.median(draws)),
        "fred_missing": d["missing"],
    }
    out["expected_passers_by_luck"] = out["share_pass_full_rule"] * n
    (OUT / "negative_control.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


def stage_positive():
    d, _, _, period = discovery_inputs()
    e = period.ev[0.15]
    anchors = e[e.cluster >= 0].groupby("cluster").pos.min().to_numpy()
    rng = np.random.default_rng(SEED + 1)
    rows = []
    for q in (0.5, 0.75):
        for lead in (21, 42):
            x = ar1(rng, np.full(200, 0.97), len(d["cal"]))
            for k in range(200):
                for a in rng.choice(anchors, int(round(q * len(anchors))), False):
                    x[max(a - lead, 0) : max(a - lead, 0) + 21, k] += 2.5
            res = score_frame(period, pd.DataFrame(x, index=d["cal"]))
            ev = res[res.evaluable.astype(bool)]
            recs = ev.to_dict("records")
            rows.append(
                {
                    "q": q,
                    "lead": lead,
                    "clusters_planted": int(round(q * len(anchors))),
                    "of_clusters": len(anchors),
                    "detected_full_rule": float(np.mean([passes(r) for r in recs])),
                    "share_p05": float((ev.p_S <= 0.05).mean()),
                    "share_cost_positive": float((ev.cost_value > 0).mean()),
                    "share_within_limit": float(ev.within_limit.astype(bool).mean()),
                    "median_S": float(ev.S.astype(float).median()),
                }
            )
            print(rows[-1], flush=True)
            pd.DataFrame(rows).to_csv(OUT / "positive_control.csv", index=False)


def stage_discovery():
    d, x, meta, period = discovery_inputs()
    res = meta.join(score_frame(period, x))
    res["passes"] = [passes(r) for r in res.to_dict("records")]
    res = res.sort_values("S", ascending=False)
    res.to_csv(OUT / "discovery.csv")
    carried, seen_base = [], set()
    for name, r in res[res.passes].iterrows():
        if r.base not in seen_base and len(carried) < 3:
            carried.append(name)
            seen_base.add(r.base)
    ev = res[res.evaluable.astype(bool)]
    summary = {
        "candidates": len(res),
        "evaluable": len(ev),
        "n_p05": int((ev.p_S <= 0.05).sum()),
        "n_p05_limit": int(((ev.p_S <= 0.05) & ev.within_limit.astype(bool)).sum()),
        "n_cost_positive": int((ev.cost_value > 0).sum()),
        "n_pass": int(res.passes.sum()),
        "carried": carried,
        "fred_missing": d["missing"],
    }
    (OUT / "discovery.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))
    cols = ["S", "p_S", "time_in_alarm", "false_per_year", "precision_lift"]
    cols += ["at_high_lift", "cost_value", "hit_h63_t10", "base_h63_t10", "passes"]
    print(ev[cols].head(20).astype(float).round(3).to_string())


def later_stage(name: str, names: list):
    d = load(PERIODS[name][1])
    x, meta = candidates(d)
    res = meta.loc[names].join(score_frame(Period(d, name), x[names]))
    if name == "confirmation":
        res["confirmed"] = [
            bool(
                r.get("evaluable")
                and r["p_S"] <= 0.05
                and r["within_limit"]
                and r["cost_value"] > 0
            )
            for r in res.to_dict("records")
        ]
    res.T.to_csv(OUT / f"{name}.csv")
    print(res.T.to_string())
    return res


def stage_confirm():
    carried = json.loads((OUT / "discovery.json").read_text())["carried"]
    if not carried:
        print("nothing carried; confirmation is not looked at")
        return
    res = later_stage("confirmation", carried)
    done = [n for n in res.index if res.confirmed[n]]
    (OUT / "confirmation.json").write_text(json.dumps({"confirmed": done}))


def stage_seen():
    path = OUT / "confirmation.json"
    done = json.loads(path.read_text())["confirmed"] if path.exists() else []
    if not done:
        print("nothing confirmed; the seen period is not looked at")
        return
    later_stage("seen", done)
    for name in PERIODS:
        d = load(PERIODS[name][1])
        x, _ = candidates(d)
        res = score_frame(Period(d, name, pool="other"), x[done])
        res.T.to_csv(OUT / f"other_pool_{name}.csv")


INTL = set(
    "dev_ex_us_equity em_equity japan_equity europe_equity india_equity china taiwan korea brazil "
    "mexico canada uk germany france switzerland australia hong_kong south_africa singapore italy "
    "spain latin_america asia_ex_japan vietnam saudi_arabia indonesia china_internet".split()
)
MIXED = set(
    "gold_miners junior_gold_miners silver_miners copper_miners metals_mining uranium_nuclear "
    "lithium_battery clean_energy infrastructure agribusiness em_debt_usd".split()
)


def stage_usd():
    """Lead amendment 1 (post hoc, plan.md section 9): the dollar rows and the L8 group split."""
    d, x, _, period = discovery_inputs()
    names = [c for c in x.columns if c.startswith("DTWEXBGS.")]
    disc = pd.read_csv(OUT / "discovery.csv", index_col=0)
    disc.loc[names].T.to_csv(OUT / "usd_discovery.csv")
    al, de = alarms(x[names])
    cover = []
    for c in names:
        w0 = max(period.start - 252, int(np.flatnonzero(de[c].to_numpy())[0]))
        for h in HORIZONS:
            e = period.ev[0.10]
            e = e[(e.cluster >= 0) & (e.pos - h + 1 >= w0)]
            cover.append(
                {
                    "candidate": c,
                    "H": h,
                    "alarm_defined_from": d["cal"][w0].date(),
                    "first_scorable_onset": e.peak.min().date(),
                    "last_onset": e.peak.max().date(),
                }
            )
    pd.DataFrame(cover).to_csv(OUT / "usd_coverage.csv", index=False)
    b = d["buckets"]
    group = b.map(
        lambda k: "non_US"
        if k in INTL or k == "em_local_debt"
        else "mixed"
        if k in MIXED
        else "US"
    )
    full = dict(period.ev)
    rows = []
    for g in ("US", "non_US", "mixed"):
        for theta, e in full.items():
            e = e[e.ticker.map(group) == g].copy()
            e["cluster"] = clusters(e) if len(e) else []
            period.ev[theta] = e
        for c in names:
            r = period.score(al[c].to_numpy(), de[c].to_numpy())
            for h in HORIZONS:
                for theta in THETAS:
                    k = f"h{h}_t{int(theta * 100)}"
                    rows.append(
                        {
                            "group": g,
                            "assets": int((group[d["risk"]] == g).sum()),
                            "candidate": c,
                            "H": h,
                            "theta": theta,
                            "clusters": r.get(f"clusters_{k}"),
                            "hit": r.get(f"hit_{k}"),
                            "shifted_base": r.get(f"base_{k}"),
                            "median_lead": r.get(f"lead_{k}"),
                        }
                    )
    pd.DataFrame(rows).to_csv(OUT / "usd_groups.csv", index=False)
    print(disc.loc[names].T.to_string())
    print(pd.DataFrame(cover).to_string(index=False))
    print(pd.DataFrame(rows).drop(columns="assets").round(3).to_string(index=False))
    print(group[d["risk"]].value_counts())


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    pd.set_option("display.width", 200)
    {
        "events": stage_events,
        "negative": stage_negative,
        "positive": stage_positive,
        "discovery": stage_discovery,
        "confirm": stage_confirm,
        "seen": stage_seen,
        "usd": stage_usd,
    }[sys.argv[1]]()
