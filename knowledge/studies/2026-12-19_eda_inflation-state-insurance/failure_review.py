"""G168 failure review (G132) after the two counted looks: what the weak P7-1 means, read on the SEEN markets only.

Nothing here reads a return of the four look markets (CA, AU, FR, SE): from those it uses only the recorded results in
``p7_looks.json``. US, DE, GB and JP were seen in G160, so every number is description (train sandbox, DX136, to 2021-12-31).

1. same_code: the looks' own statistic on the seen markets, to compare the size of the effect.
2. power: what the two looks could have seen, from their recorded standard errors.
3. cases: every state-1 stretch with the 12-month vote down ("out of bonds"), won or lost, and what tells them apart.
4. eras: the same slope before and after yields peaked (1981-12), in state 1.
5. neighbourhood: correlation window, trend window, horizon and score shape around the plan's choice.

Run: PYTHONPATH=. python knowledge/studies/2026-12-19_eda_inflation-state-insurance/failure_review.py
Writes results/failure_review.json and one line in sandbox_log.jsonl.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

from knowledge.shared.eda.predictive import forward_returns, pooled_within

HERE = Path(__file__).resolve().parent
END = "2021-12-31"
SEEN = ("US", "DE", "GB", "JP")
PEAK = "1981-12"


def _load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    sys.modules[name] = m
    s.loader.exec_module(m)
    return m


L7 = _load("g168_p7", HERE / "p7_looks.py")


def seen_returns() -> dict:
    """Monthly equity and sleeve excess returns: DE, GB, JP by the looks' own formula; US from G164's daily sleeve."""
    A = L7._load("g160_run_abroad", L7.G160 / "run_abroad.py")
    out = {}
    m = pd.read_csv(
        HERE / "results" / "monthly.csv.gz", index_col=0, parse_dates=True
    ).loc[:END]
    out["US"] = m[["US_eq", "US_bd"]].set_axis(["eq", "bd"], axis=1).asfreq("MS")
    for c in SEEN[1:]:
        ids = A.COUNTRIES[c]
        ids = list(ids.values()) if isinstance(ids, dict) else list(ids)
        ids = [next(i for i in ids if i.startswith(p)) for p in ("IRLTLT", "IR3TIB", "SPASTT")]  # fmt: skip
        out[c] = L7.market_returns(A.load_country(ids).loc[:END], ids)
    return out


def scores(rets, corr=36, trend=12, shape="sign"):
    """(state-1 score, state-0 score, returns) built as p7_looks.panels, with the window lengths open."""
    s1, s0, ret = {}, {}, {}
    for c, r in rets.items():
        rho = r["eq"].rolling(corr, min_periods=corr).corr(r["bd"])
        z = np.log1p(r["bd"]).rolling(trend, min_periods=trend).sum()
        if shape == "sign":
            z = np.sign(z)
        else:  # trend divided by its own volatility, capped at 2
            z = (z / (r["bd"].rolling(corr, min_periods=corr).std() * np.sqrt(trend))).clip(-2, 2)  # fmt: skip
        ok = rho.notna() & z.notna()
        s1[c] = L7._next_row(z.where(ok & (rho > 0)))
        s0[c] = L7._next_row(z.where(ok & ~(rho > 0)))
        ret[c] = r["bd"]
    return pd.DataFrame(s1), pd.DataFrame(s0), pd.DataFrame(ret)


def stat(s, ret, h=3):
    r = pooled_within(s, forward_returns(ret, h), h)
    return {"slope_pct": round(100 * r["slope"], 3), "t": round(r["t"], 2), "n": r["n"]}


def cases(rets) -> list:
    """Stretches of consecutive months held out of bonds: state 1 and a down vote, acting two months later."""
    rows = []
    for c, r in rets.items():
        state, lv = L7.state_and_vote(r)
        out = ((state == 1) & (lv < 0)).shift(2, fill_value=False)
        tr = np.log1p(r["bd"]).rolling(12, min_periods=12).sum().shift(2)
        gid = (out != out.shift()).cumsum()
        for _, w in r["bd"][out].groupby(gid[out]):
            w = w.dropna()
            if len(w):
                rows.append({"market": c, "start": f"{w.index[0]:%Y-%m}", "end": f"{w.index[-1]:%Y-%m}", "months": len(w),
                             "sleeve_pct": round(100 * float((1 + w).prod() - 1), 1),
                             "trend_at_start_pct": round(100 * float(tr.loc[w.index[0]]), 1)})  # fmt: skip
    return rows


def _clean(x):
    """NaN -> None, so the saved file is valid JSON."""
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_clean(v) for v in x]
    return None if isinstance(x, float) and not np.isfinite(x) else x


def main() -> None:
    rets = seen_returns()
    looks = {x["look_id"]: x for x in json.loads((HERE / "p7_looks.json").read_text())}
    s1, s0, ret = scores(rets)
    a1, a0, _ = L7.panels(rets)
    assert s1.equals(a1) and s0.equals(a0), "scores() must equal the looks' own panels"
    same = {"pooled": {"state1": stat(s1, ret), "state0": stat(s0, ret)}}
    west = ["US", "DE", "GB"]
    same["US_DE_GB"] = {"state1": stat(s1[west], ret[west]), "state0": stat(s0[west], ret[west])}  # fmt: skip
    fwd = forward_returns(ret, 3)
    for c in SEEN:
        same[c] = {"state1": stat(s1[[c]], ret[[c]]), "state0": stat(s0[[c]], ret[[c]])}
        f = fwd[c].reindex(s1.index)
        same[c]["state1"].update(
            mean_next3_after_down_pct=round(100 * float(f[s1[c] < 0].mean()), 2),
            mean_next3_after_up_pct=round(100 * float(f[s1[c] > 0].mean()), 2),
        )

    b1, b0 = looks["P7-1"]["slope"], looks["P7-2"]["slope"]
    e1, e0 = b1 / looks["P7-1"]["t"], b0 / looks["P7-2"]["t"]
    ref = same["US_DE_GB"]["state1"]["slope_pct"] / 100

    def pw(true, line):
        return round(float(norm.cdf(true / e1 - line)), 2)

    power = {
        "se_p7_1_pct": round(100 * e1, 3), "se_p7_2_pct": round(100 * e0, 3),
        "slope_needed_for_t_1_65_pct": round(165 * e1, 3), "seen_slope_pct": round(100 * ref, 3),
        "found_over_seen": round(b1 / ref, 2),
        "chance_t_ge_1_65": {"if_seen_size": pw(ref, 1.65), "if_half": pw(ref / 2, 1.65), "if_found_size": pw(b1, 1.65), "if_zero": pw(0, 1.65)},
        "chance_t_ge_1_0": {"if_seen_size": pw(ref, 1.0), "if_zero": pw(0, 1.0)},
        "data_multiple_for_even_chance_if_found_size": round((1.65 / looks["P7-1"]["t"]) ** 2, 1),
        "gap_between_states": {"slope_pct": round(100 * (b1 - b0), 3), "t_if_independent": round((b1 - b0) / float(np.hypot(e1, e0)), 2)},
    }  # fmt: skip

    cs = cases(rets)
    d = pd.DataFrame(cs)
    d["won"] = d["sleeve_pct"] < 0
    d["early"] = d["start"] <= PEAK
    d["long"] = d["months"] >= 6

    def grp(x):
        return {"n": len(x), "won": int(x["won"].sum()), "sum_sleeve_pct": round(float(x["sleeve_pct"].sum()), 1),
                "median_months": float(x["months"].median()) if len(x) else None,
                "median_trend_at_start_pct": float(x["trend_at_start_pct"].median()) if len(x) else None}  # fmt: skip

    split = {"all": grp(d), "won": grp(d[d.won]), "lost": grp(d[~d.won]),
             "to_1981": grp(d[d.early]), "from_1982": grp(d[~d.early]),
             "six_months_or_more": grp(d[d.long]), "under_six_months": grp(d[~d.long]),
             **{c: grp(d[d.market == c]) for c in SEEN}}  # fmt: skip

    cutm = pd.Timestamp(PEAK + "-01")
    eras = {}
    for k, cols in (("US_DE_GB", west), *((c, [c]) for c in west)):
        eras[k] = {"to_1981": stat(s1.loc[:cutm, cols], ret[cols]), "from_1982": stat(s1.loc[cutm + pd.offsets.MonthBegin(1):, cols], ret[cols])}  # fmt: skip

    x, y = eras["US_DE_GB"]["to_1981"], eras["US_DE_GB"]["from_1982"]
    gap = x["slope_pct"] - y["slope_pct"]
    eras["gap_t_if_independent"] = round(gap / float(np.hypot(x["slope_pct"] / x["t"], y["slope_pct"] / y["t"])), 2)  # fmt: skip

    grid = []
    for corr, trend, h, shape in [(36, 12, 3, "sign"), (24, 12, 3, "sign"), (60, 12, 3, "sign"), (36, 6, 3, "sign"), (36, 9, 3, "sign"),
                                  (36, 18, 3, "sign"), (36, 12, 1, "sign"), (36, 12, 6, "sign"), (36, 12, 12, "sign"), (36, 12, 3, "strength")]:  # fmt: skip
        g1, g0, _ = scores(rets, corr, trend, shape)
        grid.append({"corr_months": corr, "trend_months": trend, "horizon": h, "score": shape,
                     "state1": stat(g1[west], ret[west], h), "state0": stat(g0[west], ret[west], h)})  # fmt: skip

    res = {"read_to": END, "markets": list(SEEN), "same_code": same, "power": power, "cases": cs, "case_split": split, "eras": eras, "neighbourhood": grid}  # fmt: skip
    res = _clean(res)
    (HERE / "results" / "failure_review.json").write_text(
        json.dumps(res, indent=1) + "\n"
    )
    L7.log("failure_review_seen_markets", trial=False, counted_look=False, sample="train",
           what="G132 review on US, DE, GB, JP only; the look markets enter only through their recorded results",
           same_code=same["US_DE_GB"], power=power, neighbourhood_settings=len(grid))  # fmt: skip
    print(
        json.dumps(
            {
                k: res[k]
                for k in ("same_code", "power", "case_split", "eras", "neighbourhood")
            }
        )
    )
    print(d.to_string())


if __name__ == "__main__":
    main()
