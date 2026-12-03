# 2026-12-03: created by researcher us-stocks-scoping, plan G44. Prints the report's tables from the two CSVs.
"""Markdown tables for report.md from power_table.csv and books_table.csv. No simulation."""

from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
NAMES = {
    "mom": "12-1 动量",
    "high52": "52 周高点",
    "lowvol": "低波动",
    "indmom": "行业动量",
    "resmom": "残差动量",
}
WINDOWS = ["32m", "44m", "120m", "168m", "264m"]
RULES = ["rebalance_all", "swap_only", "buffer", "buffer_band"]


def md(header, rows):
    print("| " + " | ".join(header) + " |")
    print("|" + "---|" * len(header))
    for r in rows:
        print("| " + " | ".join(str(x) for x in r) + " |")
    print()


def label(lens, ranking):
    within = ranking in (True, "within_industry")
    return NAMES[lens] + ("（行业内）" if within else "")


def power_tables(t):
    base = t[(t["read"] == "plausible") & (t.window == "264m")]
    keys = list(dict.fromkeys(zip(base.lens, base.ranking)))

    def one(lens, ranking, n, window="264m", read="plausible"):
        return t[
            (t.lens == lens)
            & (t.ranking == ranking)
            & (t.names == n)
            & (t.window == window)
            & (t["read"] == read)
        ].iloc[0]

    print("## breadth")
    md(
        ["信号", "IC", "B 500", "B 1000", "无风格风险 500", "无风格风险 1000", "实现的 IC 增量 500"],
        [
            [
                label(a, b),
                f"{one(a, b, 500).plausible_ic:.4f}",
                f"{one(a, b, 500).breadth_B:.0f}",
                f"{one(a, b, 1000).breadth_B:.0f}",
                f"{one(a, b, 500).breadth_B_clean:.0f}",
                f"{one(a, b, 1000).breadth_B_clean:.0f}",
                f"{one(a, b, 500).realised_gain:.4f}",
            ]
            for a, b in keys
        ],
    )
    for n in (500, 1000):
        print(f"## power30 plausible n={n}")
        md(
            ["信号"] + [w[:-1] + " 月" for w in WINDOWS],
            [
                [label(a, b)] + [f"{one(a, b, n, w).power30:.2f}" for w in WINDOWS]
                for a, b in keys
            ],
        )
    print("## history needed, and reads at 168m")
    rows = []
    for a, b in keys:
        for n in (500, 1000):
            need = next((w for w in WINDOWS if one(a, b, n, w).power30 >= 0.20), None)
            r = one(a, b, n, "168m")
            rows.append(
                [
                    label(a, b),
                    n,
                    "264 月内不够" if need is None else need[:-1] + " 月",
                    f"{r.ic_power:.2f}",
                    f"{r.power20:.2f}",
                    f"{r.power30:.2f} [{r.power30_lo:.2f}, {r.power30_hi:.2f}]",
                    f"{r.power50:.2f}",
                    f"{one(a, b, n, '168m', 'twice').power30:.2f}",
                    f"{one(a, b, n, '168m', 'half_style').power30:.2f}",
                    f"{one(a, b, n, '264m', 'twice').power30:.2f}",
                    f"{one(a, b, n, '264m', 'half_style').power30:.2f}",
                ]
            )
    md(
        [
            "信号",
            "N",
            "需要历史",
            "IC 检验",
            "前20",
            "前30 [95%]",
            "前50",
            "168 两倍IC",
            "168 半风格",
            "264 两倍IC",
            "264 半风格",
        ],
        rows,
    )


def book_tables(b):
    for col in ("fee_ibkr_fixed_year", "fee_ibkr_tiered_year", "alpha_year"):
        b[col] = b[col].astype(float)
    for n in (500, 1000):
        print(f"## books average over lenses, planted, n={n}")
        g = b[b.planted & (b.n == n)].groupby(["m", "rule"]).mean(numeric_only=True)
        z = b[~b.planted & (b.n == n)].groupby(["m", "rule"]).mean(numeric_only=True)
        rows = []
        for m in (20, 30, 50):
            for rule in RULES:
                r, r0 = g.loc[(m, rule)], z.loc[(m, rule)]
                spread = [2 * r.turnover_year * hs for hs in (2, 5, 10)]
                inc = (r.alpha_year - r0.alpha_year) * 1e4
                rows.append(
                    [
                        m,
                        rule,
                        f"{r.orders_month:.1f}",
                        f"{r.turnover_year:.2f}",
                        f"{r.fee_ibkr_fixed_year * 1e4:.0f}",
                        f"{r.fee_ibkr_tiered_year * 1e4:.0f}",
                        " / ".join(f"{s:.0f}" for s in spread),
                        f"{r.transfer_coef:.2f}",
                        f"{inc:.0f}",
                        f"{inc - r.fee_ibkr_fixed_year * 1e4 - spread[1]:.0f}",
                    ]
                )
        md(
            [
                "持股",
                "规则",
                "单/月",
                "单边换手/年",
                "Fixed bp/年",
                "Tiered bp/年",
                "半价差 2/5/10 bp",
                "转移系数",
                "植入 alpha bp/年",
                "减 Fixed 和 5bp",
            ],
            rows,
        )
    print("## per lens, 30 names, buffer and rebalance_all, n=500")
    rows = []
    sub = b[(b.n == 500) & (b.m == 30)]
    for (lens, within), g in sub.groupby(["lens", "within"], sort=False):
        for rule in ("rebalance_all", "buffer"):
            r = g[(g.rule == rule) & g.planted].iloc[0]
            r0 = g[(g.rule == rule) & ~g.planted].iloc[0]
            cost = r.fee_ibkr_fixed_year * 1e4 + 10 * r.turnover_year
            inc = (r.alpha_year - r0.alpha_year) * 1e4
            rows.append(
                [
                    label(lens, within),
                    rule,
                    f"{r.orders_month:.1f}",
                    f"{r.turnover_year:.2f}",
                    f"{cost:.0f}",
                    f"{r.transfer_coef:.2f}",
                    f"{inc:.0f}",
                    f"{inc - cost:.0f}",
                    f"{r.active_sd_year * 100:.1f}%",
                    f"{r.beta:.2f}",
                ]
            )
    md(
        [
            "信号",
            "规则",
            "单/月",
            "换手/年",
            "成本 bp/年",
            "转移系数",
            "植入 alpha bp/年",
            "净 bp/年",
            "主动波动",
            "beta",
        ],
        rows,
    )


if __name__ == "__main__":
    power_tables(pd.read_csv(HERE / "power_table.csv"))
    if (HERE / "books_table.csv").exists():
        book_tables(pd.read_csv(HERE / "books_table.csv"))
