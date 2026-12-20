# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G182, re-check of PR #356 at f7ab2b7b).
"""My own version of the new read on IDEA-103 and IDEA-100 in PR #356, and of its book table by half. Nothing resampled.

Curvature: least squares of the hedge on (1, M, max(-M, 0)), error by the textbook heteroskedasticity- and
autocorrelation-robust formula (Bartlett weights, n as divisor). Shares no code with the PR's script. Rows before 1993
(reserved, RES-001) and after 2021 are dropped as text, before a number is parsed.

Run in a checkout of PR #356: PYTHONPATH=. python <this file> <repo root> <out.json>
"""

import gzip
import io
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT, OUT = Path(sys.argv[1]), Path(sys.argv[2])
S = ROOT / "knowledge/studies"


def frame(raw: bytes) -> tuple[pd.DataFrame, dict]:
    lines = gzip.decompress(raw).decode().splitlines()
    kept = [x for x in lines[1:] if "1993-01-01" <= x[:10] <= "2021-12-31"]
    info = {"first_row_in_file": lines[1][:10], "last_row_in_file": lines[-1][:10], "first_read": kept[0][:10],
            "last_read": kept[-1][:10]}  # fmt: skip
    return (
        pd.read_csv(
            io.StringIO("\n".join([lines[0], *kept])), index_col=0, parse_dates=True
        ),
        info,
    )


def monthly(x: pd.Series) -> pd.Series:
    return np.expm1(np.log1p(x.dropna()).resample("ME").sum())


def ols(y, X, lag: int) -> tuple[np.ndarray, np.ndarray]:
    inv = np.linalg.inv(X.T @ X)
    b = inv @ X.T @ y
    u = X * (y - X @ b)[:, None]
    meat = sum((1 - abs(k) / (lag + 1)) * (u[max(k, 0):len(u) + min(k, 0)].T @ u[max(-k, 0):len(u) - max(k, 0)])
               for k in range(-lag, lag + 1))  # fmt: skip
    return b, np.sqrt(np.diag(inv @ meat @ inv))


def card(h: pd.Series, m: pd.Series) -> dict:
    j = pd.concat([h, m], axis=1, keys=["h", "m"], sort=True).dropna()
    y, x, out = j["h"].to_numpy(), j["m"].to_numpy(), {}
    X = np.column_stack([np.ones(len(x)), x, np.maximum(-x, 0)])
    for lag in (3, 5, 11):
        b, e = ols(y, X, lag)
        out[f"lag{lag}"] = {"curvature": round(b[2], 4), "t": round(b[2] / e[2], 2)}
    down = (x < 0).astype(float)
    # an average over picked months: regression of h*down on down, no constant
    bd, ed = ols(y * down, down[:, None], 5)
    ba, ea = ols(y, np.ones((len(y), 1)), 5)
    out.update(window=f"{j.index[0]:%Y-%m}..{j.index[-1]:%Y-%m}", months=len(j), down_months=int(down.sum()),
               down_pct=round(100 * bd[0], 3), down_t=round(bd[0] / ed[0], 2), all_pct=round(100 * ba[0], 3),
               all_t=round(ba[0] / ea[0], 2), vol_pct=round(100 * y.std(ddof=1) * 12**0.5, 2))  # fmt: skip
    return out


ins, i1 = frame(
    (S / "2026-12-16_eda_duration-insurance/results/proxy_daily.csv.gz").read_bytes()
)
cre, i2 = frame(
    (
        S / "2026-12-19_sandbox_credit-vol-scaling/results/variants_daily.csv.gz"
    ).read_bytes()
)
m = monthly(ins["plain"])
h3, h0 = monthly(ins["A"]) - m, monthly(cre["V0"])
res = {
    "kind": "real data, errors by formula; post hoc re-read of saved training returns",
    "files": {"IDEA-103": i1, "IDEA-100": i2},
    "IDEA-103": {
        "1993-2021": card(h3, m),
        "1993-2006": card(h3[:"2006"], m),
        "2007-2021": card(h3["2007":], m),
    },
    "IDEA-100": {
        "2003-2021": card(h0, m),
        "2008-05..2021 (its own decision sample)": card(h0["2008-05":], m),
    },
}

raw = subprocess.run(["git", "show", "0e8c2849:knowledge/studies/2026-12-19_eda_commodity-trend-carry/results/"
                      "less_exposure_daily.csv.gz"], cwd=ROOT, check=True, capture_output=True).stdout  # fmt: skip
day, i3 = frame(raw)
res["files"]["G178 daily"] = i3
bk = pd.concat({n: monthly(day["BB_" + n]) for n in ("TC", "B", "A")}, axis=1).dropna()
for w, part in (("full", bk), ("1994-2002", bk[:"2002"]), ("2003-2011", bk["2003":])):  # fmt: skip
    for n in bk:
        g = np.r_[1.0, np.cumprod(1 + part[n].to_numpy())]
        dd = (g / np.maximum.accumulate(g) - 1).min()
        calmar = (g[-1] ** (12 / len(part)) - 1) / -dd
        cell = {"maxdd_pct": round(100 * dd, 1), "calmar": round(calmar, 2), "months": len(part)}  # fmt: skip
        res.setdefault("books", {}).setdefault(w, {})[n] = cell
OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
print(json.dumps(res, indent=1, ensure_ascii=False))
