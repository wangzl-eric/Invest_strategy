# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G186).
"""Every number of option_a.json again, by other code: inputs from the source files, no scipy distribution, no repo function.

Run: python <this folder>/check.py      (exit 1 when a number differs by more than 0.0005, G127 by more than 0.002)
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
STUDIES = HERE.parent
OUT = json.loads((HERE / "results/option_a.json").read_text())
FAMILY = json.loads((HERE / "results/family_p.json").read_text())
ROWS = {c["id"]: c for c in OUT["cards"]}


def cdf(x: float) -> float:
    return 0.5 * math.erfc(-x / math.sqrt(2))


def looks(folder: str) -> list:
    return json.loads((STUDIES / folder / "p7_looks.json").read_text())


def bar(others: list, n: int) -> float:
    """Step-up rule by hand: this spec passes when some rank k at or above its own holds p(k) <= 0.067 k / n."""
    n = max(n, len(others) + 1)

    def passes(p: float) -> bool:
        ps = sorted([*others, p] + [1.0] * (n - len(others) - 1))
        good = [x for k, x in enumerate(ps, 1) if x <= 0.067 * k / n]
        return bool(good) and p <= max(good)

    grid = np.linspace(1e-6, 0.067, 400001)
    lo, hi = 0, len(grid) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if passes(float(grid[mid])) else (lo, mid)
    target, a, b = float(grid[lo]), 0.0, 8.0
    for _ in range(80):
        m = (a + b) / 2
        a, b = (m, b) if cdf(-m) > target else (a, m)
    return a


def main() -> int:
    skew = looks("2026-12-12_eda_skew-premium")
    macro = looks("2026-12-07_eda_idea075_macro_announcement_days")[0]
    auction = looks("2026-12-07_eda_idea074_treasury_auction_cycle")[0]
    eq = 0.22
    day = 0.08 / math.sqrt(252)

    def turn(rho: float) -> float:
        return 12 * math.sqrt(2 * (1 - rho))

    def vol(bp: float, years: float, t: tuple) -> tuple:
        return tuple(
            x * bp / 1e4 / v * math.sqrt(years) for x, v in zip(t, (0.03, 0.10))
        )

    # card: effect, standard error, n_trials, cost in t at the dear and the cheap end, momentum gate or not
    s58 = skew[0]["ic_mean"] / skew[0]["t"]
    s61 = skew[2]["ic_mean"] / skew[2]["t"]
    sev = 0.85 / math.sqrt(3994)
    ev = {"076": (0.017 * 0.34, 26.1 / 25.7), "077": (0.03 * 0.354, 26.1 / 54.5)}
    pay = sorted(
        2 * a / b for a, b in ((24.1, 53.0), (21.6, 84.0), (20.4, 174.4), (21.3, 77.4))
    )
    e74 = 0.03 * auction["t"] / auction["ic_mean"]
    e75 = 0.04 * day * macro["t"] / macro["slope"]
    cards = {
        "058": (0.015 / (s58 * math.sqrt(127 / 172)), 4, vol(5, 172 / 12, (turn(0.853),) * 2), None),
        "061": (0.015 / (s61 * math.sqrt(127 / 178)), 12, vol(5, 178 / 12, (turn(0.993),) * 2), None),
        "067": (0.02 / (s58 * math.sqrt(127 / 173 * 14.35 / 13.44)), 9, vol(5, 173 / 12, (turn(0.957),) * 2), None),
        "068": (0.015 / (eq / math.sqrt(252)), 7, vol(3.47, 21, (24, 0)), (0.015, eq / math.sqrt(252))),
        "069": (0.012 / (eq / math.sqrt(249)), 15, vol(3.47, 249 / 12, (turn(-0.1),) * 2), (0.012, eq / math.sqrt(249))),
        "070": (0.002 / (eq * math.sqrt(1 / 114 + 1 / 137)), 3, vol(3.47, 251 / 12, (24, 0)), None),
        "071": (0.01 / (0.030 / 1.9), 8, (0.009 / 0.03 * math.sqrt(10), 0.009 / 0.10 * math.sqrt(10)), None),
        "075": (e75, 17, (e75 * 4.83 / 2.41,) * 2, None),
        "083": (0.0151 / (eq / math.sqrt(296)), 10, vol(4.83, 296 / 12, (turn(0.97),) * 2), (0.0151, eq / math.sqrt(296))),
        "084": (0.03 * math.sqrt(9.09 * 186), 6, vol(3.47, 186 / 12, (turn(0.869),) * 2), (0.03, 1 / math.sqrt(9.09 * 186))),
        "074": (e74, 11, (e74 * (pay[1] + pay[2]) / 2,) * 2, None),
    }  # fmt: skip
    for k, (g, ratio) in ev.items():
        cards[k] = (g / sev, 14, (g / sev * ratio,) * 2, None)
    worst = 0.0
    for k, (e, n, cost, gate) in cards.items():
        z = bar(FAMILY.get(k, []), n)
        top = cdf((gate[0] - 0.024) / gate[1] / math.sqrt(2)) if gate else 1.0
        for name, b in (("own", z), ("plain_bar", 1.6448536)):
            mine = [min(top, cdf(e - max(b, 1.645 + c))) for c in cost]
            gap = max(abs(a - b) for a, b in zip(mine, ROWS[k][name]))
            worst = max(worst, gap)
            print(k, name, [round(x, 4) for x in mine], f"gap {gap:.1e}")
    for k, key, e, n in (("058", "count", 0.015 * math.sqrt(14.35 * 172), 4), ("058", "independent", 0.015 * math.sqrt(34 * 172), 4),
                         ("061", "count", 0.015 * math.sqrt(7.96 * 178), 12), ("067", "count", 0.02 * math.sqrt(13.44 * 173), 9),
                         ("067", "independent", 0.02 * math.sqrt(25 * 173), 9)):  # fmt: skip
        mine = [cdf(e - max(bar(FAMILY[k], n), 1.645 + c)) for c in cards[k][2]]
        worst = max(
            worst, *(abs(a - b) for a, b in zip(mine, ROWS[k][f"own_by_{key}"]))
        )
        print(k, key, [round(x, 4) for x in mine])
    # IDEA-086: the noncentral t as an integral over the estimated standard deviation
    n, d = 27, 0.35
    s = np.linspace(1e-4, 3, 200001)
    log = (n - 2) * np.log(s) - (n - 1) * s**2 / 2
    w = np.exp(log - log.max())
    w /= w.sum()
    for name, crit in (
        ("own", 2.2451),
        ("plain_bar", 1.7056),
    ):  # t table, 26 degrees of freedom, p 0.01675 and 0.05
        mine = float(sum(w * np.array([cdf(d * math.sqrt(n) - crit * x) for x in s])))
        worst = max(worst, abs(mine - ROWS["086"][name][0]))
        print("086", name, round(mine, 4))
    # G127: exposures by fixed-point steps, the joint chance by a sum over one variable
    far = 0.0
    for key, rho in (("frozen +0.3", 0.3), ("measured -0.23", -0.23)):
        a = b = 0.5
        for _ in range(500):
            a = (a + (-rho * b + math.sqrt(rho * rho * b * b + 4 * 0.34)) / 2) / 2
            b = (b + (-rho * a + math.sqrt(rho * rho * a * a + 4 * 0.26)) / 2) / 2
        c, t = math.sqrt(0.31), 0.3
        vb = 0.0523 / 0.43
        paid = (0.75 * 0.38, 0.75 * 0.26, 0.75 * 0.43 - 0.01 / vb, 0.75 * 0.76)
        sharpe = a * paid[0] + b * paid[1] + c * paid[2] + t * paid[3]
        # stocks explain part of every leg; what is left of the mix explains part of what is left of the book
        bond = math.sqrt(1 - rho * rho)
        m = (0.085 / 3 * bond, vb / 3)
        k = (b * bond * m[0] + c * m[1]) / (m[0] ** 2 + m[1] ** 2)
        left = (b * bond - k * m[0], c - k * m[1], t)
        own = (paid[1] - rho * paid[0]) / bond
        noise = math.sqrt(sum(x * x for x in left))
        alpha = (
            (left[0] * own + left[1] * paid[2] + left[2] * paid[3])
            / noise
            * math.sqrt(22)
        )
        for tier, line in (("documented", 0.30), ("novel", 0.35)):
            u = np.linspace(-8, 8, 160001)
            dens = np.exp(-u * u / 2) / math.sqrt(2 * math.pi) * (u[1] - u[0])
            lo2 = (line - sharpe) * math.sqrt(22)
            tail = np.array(
                [cdf((noise * x - lo2) / math.sqrt(1 - noise**2)) for x in u]
            )
            mine = float((dens * tail)[u >= 1.96 - alpha].sum())
            row = OUT["g127"][f"{key}, {tier}"]
            far = max(
                far,
                abs(mine - row["both"]),
                abs(alpha - row["alpha_t"]),
                abs(sharpe - row["book_sharpe"]),
            )
            print(key, tier, round(sharpe, 4), round(alpha, 4), round(mine, 4))
    print(f"largest gap: cards {worst:.1e}, G127 {far:.1e}")
    return int(worst > 5e-4 or far > 2e-3)


if __name__ == "__main__":
    sys.exit(main())
