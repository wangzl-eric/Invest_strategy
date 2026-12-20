# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G177, part B). Committed before its first run on data.
"""Part B of G177: score our pass chances on past windows, as fixed in plan_b.md.

``--check`` runs the whole estimator on made-up windows with a known shrink factor and spread, no market data. Without it, the real run:
Ken French's five factors from 1926 / 1963, and stocks, the Treasury and G127's 21 commodities from 1993, all to 2021-12-31. Every read is
filtered by series and date, so no reserved day is loaded. Train sandbox (DX136): no trial, one line in ``sandbox_log.jsonl``.

Run: PYTHONPATH=. python knowledge/studies/2026-12-20_simulation_calibration/calibration.py [--check]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

sys.path.insert(0, str(Path(__file__).resolve().parent))
import worlds as X  # noqa: E402

HERE, WEEKS, SEED = Path(__file__).resolve().parent, 52, 20261220177
STOP, PATHS, BLOCK, LEAST = pd.Timestamp("2021-12-31"), 2000, 26, 10
LAMBDAS = (0.5, 0.75, 1.0)
EDGES = [0.0, 0.05, 0.10, 0.20, 0.40, 1.01]
PUBLISHED = {"SMB": 1981, "HML": 1985, "Mom": 1993, "RMW": 2013, "CMA": 2008}
POOLED_OUT = ("treasury",)


# ------------------------------------------------------------------ the streams
def french(series: str, table: str, start: str) -> pd.Series:
    from measure import LAKE

    path = LAKE / f"ken_french/factors/us/native/table={table}/part-000.parquet"
    f = pd.read_parquet(
        path,
        columns=["date", "series", "value"],
        filters=[
            ("series", "==", series),
            ("date", ">=", pd.Timestamp(start)),
            ("date", "<=", STOP),
        ],
    )
    assert set(f["series"]) == {series} and f["date"].min() >= pd.Timestamp(start)
    return X.B.compound_week(f.set_index("date")["value"].sort_index())


def commodities() -> dict:
    """Equal-weight basket, 52-week trend and carry of G127's markets from 1993, weekly, before costs."""
    from measure import PST, read

    ret, carry = {}, {}
    for m in X.NAMES:
        px = {}
        for table, cols in (
            ("adjusted", ["price"]),
            ("multiple", ["price", "carry", "price_contract", "carry_contract"]),
        ):
            f = read(
                PST / f"table={table}/instrument={m}",
                "session_date",
                ["ts", "session_date", *cols],
            )
            f = f.sort_values("ts").drop_duplicates("session_date", keep="last")
            px[table] = f.set_index("session_date")[cols]
        week = {k: v.resample("W-FRI").last().ffill() for k, v in px.items()}
        ret[m] = week["adjusted"]["price"].diff() / week["multiple"]["price"].shift(1)
        q = px["multiple"].dropna()

        def months(c: pd.Series) -> pd.Series:
            s = c.astype(str).str[:6].astype(int)
            return s // 100 * 12 + s % 100

        gap = (months(q["carry_contract"]) - months(q["price_contract"])) / 12
        c = ((q["price"] - q["carry"]) / q["price"] / gap).where(gap != 0)
        carry[m] = c.resample("W-FRI").last().ffill(limit=8)
    r = pd.DataFrame(ret).iloc[1:]
    c = pd.DataFrame(carry).reindex(r.index)
    vol = r.rolling(26, min_periods=26).std() * np.sqrt(WEEKS)
    month = pd.Series(r.index, r.index).groupby(r.index.to_period("M")).max().to_numpy()
    growth = (1 + r.fillna(0)).cumprod()
    trend = np.sign(growth / growth.shift(52) - 1).where(r.notna().cumsum() >= 52)
    rank = c.rank(axis=1, pct=True)
    side = (rank > 2 / 3).astype(float) - (rank <= 1 / 3).astype(float)
    out = {"basket": r.mean(axis=1)}
    for name, s in (("trend", trend), ("carry", side.where(c.notna()))):
        w = (s * 0.10 / vol).loc[month]
        w = w.div(w.notna().sum(axis=1), axis=0).reindex(r.index).ffill().shift(2)
        out[name] = (w * r).sum(axis=1, min_count=1).dropna()
    return out


def streams() -> dict:
    out = {s: french(s, "ff3_daily", "1926-07-01") for s in ("SMB", "HML")}
    out["Mom"] = french("Mom", "mom_daily", "1926-11-03")
    out.update({s: french(s, "ff5_daily", "1963-07-01") for s in ("RMW", "CMA")})
    out["stocks"] = french("Mkt-RF", "ff3_daily", "1993-01-01")
    from measure import LAKE, read

    y = read(
        LAKE / "fred/macro/global/native/series_id=DGS10", "date", ["date", "value"]
    )
    y = y.set_index("date")["value"].dropna().resample("W-FRI").last().ffill() / 100
    out["treasury"] = pd.Series(
        X.B.par_bond_return(y.shift(1).to_numpy(), y.to_numpy(), 10.0), y.index
    ).dropna()
    out.update(commodities())
    return {k: v.loc[:STOP] for k, v in out.items()}


# ------------------------------------------------------------------ windows and forecasts
def moments(x: np.ndarray) -> tuple:
    d = x - x.mean(-1, keepdims=True)
    m2 = (d**2).mean(-1)
    return (
        x.mean(-1),
        x.std(-1, ddof=1),
        (d**3).mean(-1) / m2**1.5,
        (d**4).mean(-1) / m2**2 - 3,
    )


def rules(mean, sd, skew, kurt, n: int) -> dict:
    """Rule A: t >= 2. Rule B: PSR >= 0.90 and Sharpe >= 0.30."""
    sr = mean / sd
    se = np.sqrt((1 - skew * sr + (kurt + 2) / 4 * sr**2) / (n - 1))
    return {
        "A": sr * np.sqrt(n) >= 2,
        "B": (norm.cdf(sr / se) >= 0.90) & (sr * np.sqrt(WEEKS) >= 0.30),
    }


class Window:
    """One premium over one window, with the resampled formation weeks kept as moments, so any forecast is a shift."""

    def __init__(self, name: str, first: int, years: int, x: pd.Series, rng) -> None:
        before = x.loc[:f"{first - 1}-12-31"].to_numpy()
        now = x.loc[str(first) : str(first + years - 1)].to_numpy()
        self.name, self.first, self.years, self.n = name, first, years, len(now)
        self.s0 = before.mean() / before.std(ddof=1) * np.sqrt(WEEKS)
        self.formation_years = len(before) / WEEKS
        self.s1 = now.mean() / now.std(ddof=1) * np.sqrt(WEEKS)
        self.passed = {k: bool(v) for k, v in rules(*moments(now), self.n).items()}
        z = (before - before.mean()) / before.std(ddof=1)
        start = rng.integers(0, len(z), (PATHS, int(np.ceil(self.n / BLOCK))))
        idx = (start[:, :, None] + np.arange(BLOCK)) % len(z)
        self.m = moments(z[idx.reshape(PATHS, -1)[:, : self.n]])
        self.u = rng.standard_normal(PATHS)

    def chance(self, lam: float, tau: float = 0.0) -> dict:
        mean, sd, skew, kurt = self.m
        shift = (lam * self.s0 + tau * self.u) / np.sqrt(WEEKS)
        return {
            k: float(v.mean())
            for k, v in rules(mean + shift, sd, skew, kurt, self.n).items()
        }


def cut(data: dict, years: int, rng) -> list:
    out = []
    for name, x in data.items():
        start = x.index[0]
        for first in range(2022 - years, 1900, -years):
            if pd.Timestamp(f"{first}-01-01") - start >= pd.Timedelta(
                days=LEAST * 365.25 - 3
            ):
                out.append(Window(name, first, years, x, rng))
    return sorted(out, key=lambda w: (w.first, w.name))


# ------------------------------------------------------------------ the readings
def fit(s0: np.ndarray, s1: np.ndarray, years: float) -> tuple:
    lam = float((s0 @ s1) / (s0 @ s0))
    return lam, float(np.sqrt(max(np.mean((s1 - lam * s0) ** 2) - 1 / years, 0.0)))


def resample(ws: list, stat, rng, times: int = 2000) -> np.ndarray:
    """``stat`` on windows drawn by whole periods with replacement."""
    periods = sorted({w.first for w in ws})
    by = {p: [i for i, w in enumerate(ws) if w.first == p] for p in periods}
    return np.array(
        [
            stat(np.concatenate([by[p] for p in rng.choice(periods, len(periods))]))
            for _ in range(times)
        ]
    )


def read_windows(ws: list, rng) -> dict:
    s0, s1 = np.array([w.s0 for w in ws]), np.array([w.s1 for w in ws])
    years = ws[0].years
    lam, tau = fit(s0, s1, years)
    draws = resample(ws, lambda i: fit(s0[i], s1[i], years), rng)
    out = {
        "windows": len(ws),
        "periods": len({w.first for w in ws}),
        "mean_s0": float(s0.mean()),
        "mean_s1": float(s1.mean()),
        "lambda": lam,
        "lambda_90": np.quantile(draws[:, 0], [0.05, 0.95]).tolist(),
        "tau": tau,
        "tau_90": np.quantile(draws[:, 1], [0.05, 0.95]).tolist(),
        "forecasts": {},
    }
    makers = {f"{v:g}": (v, 0.0) for v in LAMBDAS} | {
        "fitted, no spread": (lam, 0.0),
        "fitted": (lam, tau),
    }
    for rule in ("A", "B"):
        hit = np.array([w.passed[rule] for w in ws], float)
        for name, (v, t) in makers.items():
            p = np.array([w.chance(v, t)[rule] for w in ws])
            gap = resample(ws, lambda i: (hit[i] - p[i]).mean(), rng)
            lo, hi = np.quantile(gap, [0.05, 0.95])
            q = p.clip(1 / PATHS, 1 - 1 / PATHS)
            bins = []
            for a, b in zip(EDGES, EDGES[1:]):
                k = (p >= a) & (p < b)
                bins.append(
                    {
                        "from": a,
                        "to": min(b, 1.0),
                        "windows": int(k.sum()),
                        "said": float(p[k].mean()) if k.any() else None,
                        "passed": int(hit[k].sum()),
                    }
                )
            out["forecasts"][f"{rule} {name}"] = {
                "said": float(p.mean()),
                "passed": float(hit.mean()),
                "gap_90": [float(lo), float(hi)],
                "reading": "no evidence of miscalibration"
                if lo <= 0 <= hi
                else ("too low" if lo > 0 else "too high"),
                "brier": float(((p - hit) ** 2).mean()),
                "log_score": float(
                    -(hit * np.log(q) + (1 - hit) * np.log(1 - q)).mean()
                ),
                "bins": bins,
            }
    return out


def walk_forward(ws: list, since: int = 1962) -> dict:
    """Forecasts of rule A with the shrink and spread fitted on earlier periods only, against our fixed ones."""
    rows = []
    for w in [w for w in ws if w.first >= since]:
        past = [v for v in ws if v.first < w.first]
        lam, tau = fit(
            np.array([v.s0 for v in past]), np.array([v.s1 for v in past]), w.years
        )
        c = {
            "fitted before": w.chance(lam, tau)["A"],
            "fitted before, no spread": w.chance(lam)["A"],
        }
        c |= {f"{v:g}": w.chance(v)["A"] for v in LAMBDAS}
        rows.append((float(w.passed["A"]), c, lam, tau))
    hit = np.array([r[0] for r in rows])
    out = {
        "windows": len(rows),
        "passed": float(hit.mean()),
        "lambda_first_last": [rows[0][2], rows[-1][2]],
        "tau_first_last": [rows[0][3], rows[-1][3]],
    }
    for k in rows[0][1]:
        p = np.array([r[1][k] for r in rows])
        q = p.clip(1 / PATHS, 1 - 1 / PATHS)
        out[k] = {
            "said": float(p.mean()),
            "brier": float(((p - hit) ** 2).mean()),
            "log_score": float(-(hit * np.log(q) + (1 - hit) * np.log(1 - q)).mean()),
        }
    return out


def splits(ws: list, rng) -> dict:
    groups = {
        "before publication": [
            w
            for w in ws
            if w.name in PUBLISHED and w.first + w.years - 1 < PUBLISHED[w.name]
        ],
        "after publication": [
            w for w in ws if w.name in PUBLISHED and w.first >= PUBLISHED[w.name]
        ],
        "to 1961": [w for w in ws if w.first < 1962],
        "1962-1991": [w for w in ws if 1962 <= w.first < 1992],
        "from 1992": [w for w in ws if w.first >= 1992],
        "weak prior (below 0.4)": [w for w in ws if w.s0 < 0.4],
        "strong prior (0.4 or more)": [w for w in ws if w.s0 >= 0.4],
        "Ken French only": [w for w in ws if w.name in PUBLISHED],
    }
    out = {}
    for k, g in groups.items():
        if len(g) < 4:
            continue
        s0, s1 = np.array([w.s0 for w in g]), np.array([w.s1 for w in g])
        lam, tau = fit(s0, s1, g[0].years)
        d = resample(g, lambda i: fit(s0[i], s1[i], g[0].years)[0], rng)
        out[k] = {
            "windows": len(g),
            "mean_s0": float(s0.mean()),
            "mean_s1": float(s1.mean()),
            "lambda": lam,
            "lambda_90": np.quantile(d, [0.05, 0.95]).tolist(),
            "tau": tau,
            "passed_A": float(np.mean([w.passed["A"] for w in g])),
            "said_A_0.75": float(np.mean([w.chance(0.75)["A"] for w in g])),
        }
    return out


def check() -> None:
    """Made-up premiums whose window Sharpe is 0.6 of the formation's true one plus a spread of 0.25."""
    rng = np.random.default_rng(SEED)
    got = []
    for _ in range(40):
        ws = []
        for j in range(17):
            for i in range(5):
                true = 0.5 + 0.2 * rng.standard_normal()
                s1 = 0.6 * true + 0.25 * rng.standard_normal()
                idx = pd.date_range("1950-01-06", periods=52 * 35, freq="W-FRI")
                x = rng.standard_normal(len(idx)) + true / np.sqrt(52)
                late = idx >= "1980-01-01"
                x[late] += (s1 - true) / np.sqrt(52)
                w = Window(str(i), 1980, 4, pd.Series(x, idx).loc[:"1983-12-31"], rng)
                w.first = 1900 + j
                ws.append(w)
        s0, s1 = np.array([w.s0 for w in ws]), np.array([w.s1 for w in ws])
        lam, tau = fit(s0, s1, 4)
        p = np.mean([w.chance(lam, tau)["A"] for w in ws])
        got.append((lam, tau, p, np.mean([w.passed["A"] for w in ws])))
    g = np.array(got)
    print(
        "shrink (truth about 0.58 after noise in the formation), spread (0.25), said, passed:",
        g.mean(0).round(3),
        "sd",
        g.std(0).round(3),
    )
    assert abs(g[:, 0].mean() - 0.58) < 0.04 and abs(g[:, 1].mean() - 0.25) < 0.05
    assert abs(g[:, 2].mean() - g[:, 3].mean()) < 0.02


def main() -> None:
    data = streams()
    made = pd.Timestamp.now(tz="Asia/Singapore").isoformat(timespec="seconds")
    out: dict = {
        "made": made,
        "seed": SEED,
        "streams": {
            k: {
                "from": str(v.index[0].date()),
                "to": str(v.index[-1].date()),
                "weeks": len(v),
            }
            for k, v in data.items()
        },
    }
    for years in (5, 10):
        rng = np.random.default_rng([SEED, years])
        every = cut(data, years, rng)
        ws = [w for w in every if w.name not in POOLED_OUT]
        out[f"{years} years"] = {
            "pooled": read_windows(ws, rng),
            "walk_forward": walk_forward(ws),
            "splits": splits(ws, rng),
            "table": [
                {
                    "stream": w.name,
                    "first": w.first,
                    "s0": w.s0,
                    "s1": w.s1,
                    "formation_years": w.formation_years,
                    "passed_A": w.passed["A"],
                    "passed_B": w.passed["B"],
                    **{f"said_A_{v:g}": w.chance(v)["A"] for v in LAMBDAS},
                }
                for w in every
            ],
        }
    (HERE / "results/calibration.json").write_text(json.dumps(out, indent=1) + "\n")
    with open(HERE / "sandbox_log.jsonl", "a") as f:
        f.write(
            json.dumps(
                {
                    "when": made,
                    "event": "part B, calibration.py, first run as planned",
                    "data_to": "2021-12-31",
                    "trial": False,
                }
            )
            + "\n"
        )
    for y in ("5 years", "10 years"):
        p = out[y]["pooled"]
        print(y, {k: v for k, v in p.items() if k != "forecasts"})
        for k, v in p["forecasts"].items():
            print("  ", k, {a: b for a, b in v.items() if a != "bins"})
        print("   walk", out[y]["walk_forward"])
        print(pd.DataFrame(out[y]["splits"]).T.to_string())


if __name__ == "__main__":
    check() if "--check" in sys.argv else main()
