"""IDEA-110: the second reading, "beyond the controls" (G225, 2026-12-22, made after the results).

The plan's residual e_t = r^FA_t - (alpha + betas x controls) has the training-period average alpha taken out, so e = 0
means "as good as the training average", not "no excess over the controls". The lead's review (2026-12-22) asked for
the level beyond the controls beside every residual level: b_t = e_t + alpha = r^FA_t - betas x controls, same betas
(fit 2012-05 to 2021-12), NW lag 3. The recorded verdicts and the three P7 looks are unchanged (a slope does not see the
constant); nothing here is a look or a refit choice beyond the one own-fit number for 2022-01 to 2025-09.

    PYTHONPATH=. python knowledge/studies/2026-12-21_eda_fallen-angels/beyond_controls.py   # writes results/beyond_controls.json
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.eda.stats import mean_nw, ols_hac

HERE = Path(__file__).resolve().parent
R = HERE / "results"
FED = ("2020-04", "2020-12")


def P(s):
    return pd.Period(s, "M")


def read():
    m = pd.read_csv(R / "monthly.csv", index_col=0)
    m.index = pd.PeriodIndex(m.index, freq="M")
    fits = json.loads((R / "fits.json").read_text())
    for f in ("ANGL", "FALN"):
        m[f"b_{f}"] = m[f"e_{f}"] + fits[f]["coef"]["alpha"]
    return m, fits


def ann(x):
    x = x.dropna()
    r = mean_nw(x, lags=3)
    return {"ann": float(r["mean"] * 12), "t": float(r["t"]), "n": int(len(x))}


def joint(df, dummy):
    d = (
        df[["x_ANGL", "x_HYG", "x_LQD", "x_IEF"]]
        .assign(dm=dummy.reindex(df.index))
        .dropna()
    )
    X = np.column_stack(
        [np.ones(len(d)), d[["x_HYG", "x_LQD", "x_IEF", "dm"]].to_numpy()]
    )
    r = ols_hac(d["x_ANGL"].to_numpy(), X, lags=3)
    return {
        "per_month": float(r["beta"][4]),
        "t": float(r["beta"][4] / r["se"][4]),
        "n": int(len(d)),
    }


def main():
    m, fits = read()
    tr = m[(m.index >= P("2012-05")) & (m.index <= P("2021-12"))]
    af = m[(m.index >= P("2022-01")) & (m.index <= P("2025-09"))]
    o = {
        "alpha_ANGL_month": fits["ANGL"]["coef"]["alpha"],
        "alpha_FALN_month": fits["FALN"]["coef"]["alpha"],
    }
    o["after_2022"] = {"beyond": ann(af["b_ANGL"]), "resid": ann(af["e_ANGL"])}
    d = af[["x_ANGL", "x_HYG", "x_LQD", "x_IEF"]].dropna()
    fit = ols_hac(
        d["x_ANGL"].to_numpy(),
        np.column_stack([np.ones(len(d)), d[["x_HYG", "x_LQD", "x_IEF"]].to_numpy()]),
        lags=3,
    )
    o["after_2022"]["own_fit"] = {
        "ann": float(fit["beta"][0] * 12),
        "t": float(fit["beta"][0] / fit["se"][0]),
        "n": len(d),
    }
    o["train_post_wave"] = ann(tr.loc[tr["wave"] == 1, "b_ANGL"])
    o["train_other"] = ann(tr.loc[tr["wave"] != 1, "b_ANGL"])

    def after(start, n=24):
        s = P(start)
        return m[(m.index > s) & (m.index <= s + n)]

    w2 = after("2020-02")
    nf = w2[~((w2.index >= P(FED[0])) & (w2.index <= P(FED[1])))]
    o["after_W1"] = ann(after("2015-12")["b_ANGL"])
    o["after_W2"] = ann(w2["b_ANGL"])
    o["after_W2_without_fed"] = {
        "beyond": ann(nf["b_ANGL"]),
        "resid": ann(nf["e_ANGL"]),
    }
    for nm, s, (a0, a1) in (
        ("W1", "2015-12", ("2015-12", "2016-03")),
        ("W2", "2020-02", ("2020-02", "2020-05")),
    ):
        pre = m[(m.index >= P(s) - 6) & (m.index < P(s))]
        wm = m[(m.index >= P(a0)) & (m.index <= P(a1))]
        o[f"{nm}_six_months_before"] = {
            "beyond_sum": float(pre["b_ANGL"].sum()),
            "resid_sum": float(pre["e_ANGL"].sum()),
        }
        o[f"{nm}_wave_months"] = {
            "beyond_sum": float(wm["b_ANGL"].sum()),
            "resid_sum": float(wm["e_ANGL"].sum()),
        }
        if nm == "W2":
            o["FALN_W2_six_months_before"] = {
                "beyond_sum": float(pre["b_FALN"].sum()),
                "resid_sum": float(pre["e_FALN"].sum()),
            }
            o["FALN_W2_wave_months"] = {
                "beyond_sum": float(wm["b_FALN"].sum()),
                "resid_sum": float(wm["e_FALN"].sum()),
            }
    dm = (tr["wave"] == 1).astype(float)
    fed = (tr.index >= P(FED[0])) & (tr.index <= P(FED[1]))
    w1 = pd.Series(
        ((tr.index > P("2015-12")) & (tr.index <= P("2017-12"))).astype(float),
        index=tr.index,
    )
    o["joint_post_wave_dummy"] = {
        "train": joint(tr, dm),
        "train_without_fed_months": joint(tr[~fed], dm),
        "W1_only_sample_to_2020-01": joint(tr[tr.index < P("2020-02")], w1),
    }
    o["FALN"] = {
        "after_2022": ann(af["b_FALN"]),
        "train_post_wave": ann(tr.loc[tr["wave"] == 1, "b_FALN"]),
        "train_other": ann(tr.loc[tr["wave"] != 1, "b_FALN"]),
    }
    periods = [
        ("2012-05", "2015-12"),
        ("2016-01", "2017-12"),
        ("2018-01", "2019-12"),
        ("2020-01", "2021-12"),
        ("2022-01", "2025-09"),
    ]
    o["periods"] = [
        {
            "from": a,
            "to": b,
            **ann(m.loc[(m.index >= P(a)) & (m.index <= P(b)), "b_ANGL"]),
        }
        for a, b in periods
    ]
    (R / "beyond_controls.json").write_text(json.dumps(o, indent=1) + "\n")
    return o


if __name__ == "__main__":
    print(json.dumps(main(), indent=1))
