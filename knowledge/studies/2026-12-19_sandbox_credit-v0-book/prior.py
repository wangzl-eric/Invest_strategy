# 2026-12-19: created for G170 (IDEA-100). Plan §3 (57d46ab1): the prior from documented evidence, power over the holdout.
"""Prior Sharpe of V0 from Asvanunt and Richardson (2017), and the pass probability of one run on 2022-01-03..2026-11-27.

    PYTHONPATH=. python <this folder>/prior.py

Reads no market data: the paper's numbers are typed below with their exhibit, the holdout length was read once as a
date count (plan §1), and the book numbers come from results/book.json. Writes results/prior.json.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import numpy as np
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
OUT, LOG = HERE / "results", HERE / "sandbox_log.jsonl"
G169 = (
    HERE.parent / "2026-12-19_sandbox_credit-vol-scaling" / "results" / "results.json"
)
SOURCE = (
    "Asvanunt, A. and Richardson, S. (2017), 'The Credit Risk Premium', Journal of Fixed Income 26(3), Winter 2017, "
    "text of Exhibit 3 (1988-2014 indices) and abstract / Exhibit 6 (spliced 1936-2014): credit excess return over "
    "duration-matched Treasuries (read from the AQR copy of the article, "
    "2026-12-19)"
)
# annualized (mean, Sharpe); volatility = mean / Sharpe. The 1936-2014 series is spliced by the authors: Ibbotson
# long-term corporates to 1988-07, Barclays US Corporate IG from 1988-08.
PAPER = {
    "IG 1936-2014 (spliced, abstract and Exhibit 6)": (0.0137, 0.37),
    "IG 1988-08..2014-12 (Barclays US Corporate IG, panel B)": (0.0050, 0.13),
    "HY 1988-08..2014-12 (Barclays US Corporate HY, panel B)": (0.0248, 0.26),
}
EXPENSE = {
    "LQD": 0.0014,
    "HYG": 0.0049,
}  # a year, the funds' expense ratios (returns of the ETFs are net of them)
SESSIONS, TD = (
    1231,
    252,
)  # 2022-01-03..2026-11-27 (lake's last session for LQD, HYG, IEF, read 2026-12-19)
LINE = 0.10  # pre-trial line (DX130)


def p_pass(s: float, t: float) -> float:
    return float(norm.cdf(s * np.sqrt(t) - 2.0))


def main() -> None:
    T = SESSIONS / TD
    ig_m, ig_s = PAPER["IG 1988-08..2014-12 (Barclays US Corporate IG, panel B)"]
    hy_m, hy_s = PAPER["HY 1988-08..2014-12 (Barclays US Corporate HY, panel B)"]
    ig_v, hy_v = ig_m / ig_s, hy_m / hy_s
    lr_m, lr_s = PAPER["IG 1936-2014 (spliced, abstract and Exhibit 6)"]
    fee = 0.5 * EXPENSE["LQD"] + 0.5 * EXPENSE["HYG"]
    combo = {}
    for rho in (0.6, 0.7, 0.8):
        mean = 0.5 * ig_m + 0.5 * hy_m
        vol = 0.5 * np.sqrt(ig_v**2 + hy_v**2 + 2 * rho * ig_v * hy_v)
        combo[rho] = {
            "mean": mean,
            "vol": vol,
            "sharpe_gross": mean / vol,
            "sharpe_net_of_fees": (mean - fee) / vol,
        }
    central = combo[0.7]["sharpe_net_of_fees"]
    g169 = json.loads(G169.read_text())
    train = g169["decision"]["V0"]["sharpe"]
    lqd_only = g169["D1_early_LQD_only"]["V0"]["sharpe"]
    module = {
        "central (½ IG + ½ HY 1988-2014, rho 0.7, net of fund fees)": central,
        "central gross of fees": combo[0.7]["sharpe_gross"],
        "low: IG 1988-2014 alone": ig_s,
        "high: IG 1936-2014 (long history, spliced)": lr_s,
        "high net of LQD's fee": lr_s - EXPENSE["LQD"] / (lr_m / lr_s),
        "not a prior: V0 train 2008-05..2021-12 (formed on these data)": train,
        "not a prior: V0 LQD-only 2003-08..2008-04": lqd_only,
    }
    power = {k: {"sharpe": v, "P": p_pass(v, T)} for k, v in module.items()}
    # the break-even Sharpe for the line
    s_line = (norm.ppf(LINE) + 2.0) / np.sqrt(T)

    # the book: R1 with V0 against R1; the gain is scaled by the module prior over its train Sharpe
    book = json.loads((HERE / "results" / "book.json").read_text())["arms"]
    bk = {}
    for arm in ("B-V0", "B-V3"):
        a = book[arm]
        se = float(np.sqrt(2 * (1 - a["rho"]) / T))
        g_train = a["gain"]
        g_prior = g_train * central / train
        bk[arm] = {
            "rho": a["rho"],
            "se_holdout": se,
            "line_holdout": 2 * se,
            "gain_train_2010_2021": g_train,
            "gain_prior": g_prior,
            "P_at_train_gain": float(norm.cdf(g_train / se - 2.0)),
            "P_at_prior_gain": float(norm.cdf(g_prior / se - 2.0)),
        }
    res = {
        "written": datetime.now().astimezone().isoformat(timespec="seconds"),
        "source": SOURCE,
        "paper": {
            k: {"mean": m, "sharpe": s, "vol": m / s} for k, (m, s) in PAPER.items()
        },
        "fund_fees_a_year": EXPENSE,
        "v0_fee_drag_a_year": fee,
        "combo_by_rho": {str(k): v for k, v in combo.items()},
        "holdout": {
            "from": "2022-01-03",
            "to": "2026-11-27",
            "sessions": SESSIONS,
            "years": T,
        },
        "formula": "P = Phi(S*sqrt(T) - 2); book: P = Phi(g/SE - 2), SE = sqrt(2(1-rho)/T)",
        "sharpe_needed_for_line": float(s_line),
        "module": power,
        "book": bk,
        "decision": {
            "central_sharpe": central,
            "central_P": p_pass(central, T),
            "line": LINE,
            "rule": "central P >= 10%: stop and tell the lead; else recommend closing the card",
            "caveat": "the source decides: the literal long-run Sharpe (IG 1936-2014, 0.37) is above the line, the "
            "investable indices V0 resembles are below it; the central was fixed in plan.md section 3 after the rough P "
            "of each candidate had been worked out, so the choice is not blind",
            "verdict": "below the line: recommend closing ('premium real, too small for the holdout')"
            if p_pass(central, T) < LINE
            else "at or above the line: stop and tell the lead",
        },
    }
    OUT.mkdir(exist_ok=True)
    (OUT / "prior.json").write_text(
        json.dumps(res, indent=1, ensure_ascii=False, default=float) + "\n"
    )
    with LOG.open("a") as fh:
        fh.write(
            json.dumps(
                {
                    "time": res["written"],
                    "goal": "G170",
                    "event": "prior and power (no market data read)",
                    "trial": False,
                    "data_to": "2021-12-31",
                    "central_sharpe": round(central, 4),
                    "central_P": round(p_pass(central, T), 4),
                    "years": round(T, 3),
                }
            )
            + "\n"
        )
    print(
        json.dumps(
            {
                k: res[k]
                for k in (
                    "holdout",
                    "sharpe_needed_for_line",
                    "module",
                    "book",
                    "decision",
                )
            },
            indent=1,
            default=float,
        )
    )


if __name__ == "__main__":
    main()
