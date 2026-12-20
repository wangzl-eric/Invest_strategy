# 2026-12-20: created by researcher session rf-team-g162-credit-hedge (lead goal G176), after the simulation's first run.
"""Draws pass rates of the saved 2026-12-20_risk_role_confirmation_rule_sim.json; computes nothing.

Run: python docs/plans/2026-12-20_risk_role_confirmation_rule_chart.py
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
NAME = "2026-12-20_risk_role_confirmation_rule"
INK, MUTED, GRID, PAPER = "#0b0b0b", "#52514e", "#e1e0d9", "#fcfcfb"
TODAY, RULE = "#2a78d6", "#eb6834"
GROUPS = (
    (
        "假对冲：应该几乎都不过",
        (
            ("short_stocks", "直接做空股票"),
            ("cut_equity_weight", "减少股票仓位"),
            ("short_other_index", "做空另一个股票指数"),
            ("bleeding_long_vol", "不断失血的做多波动率"),
            ("noise", "纯噪声"),
        ),
    ),
    ("我们的想法：先验", (("IDEA-105", "IDEA-105 商品"), ("IDEA-103", "IDEA-103 久期"))),
    (
        "理想的对冲：应该能过",
        (
            ("option_like_fair", "像期权，价格公道"),
            ("option_like_5pct", "像期权，每年还赚 5%"),
        ),
    ),
)


def main() -> None:
    plt.rcParams.update(
        {
            "font.family": ["Arial Unicode MS", "Heiti TC", "sans-serif"],
            "axes.unicode_minus": False,
        }
    )
    d = json.loads((HERE / f"{NAME}_sim.json").read_text())
    fig, ax = plt.subplots(figsize=(10, 6.2), dpi=150, facecolor=PAPER)
    ax.set_facecolor(PAPER)
    y, ticks, names = 0.0, [], []
    for title, rows in GROUPS:
        ax.text(-1, y, title, color=INK, fontsize=10.5, ha="left", va="center")  # fmt: skip
        y -= 1
        for key, name in rows:
            k = f"{key} x1 4.75y"
            a = 100 * d["step_by_step"][k]["today"]
            b = 100 * d["pass_rates"]["rule"][k]
            ax.plot([a, b], [y, y], color=GRID, lw=2, zorder=1)
            for v, c in ((a, TODAY), (b, RULE)):
                ax.scatter(v, y, s=70, color=c, edgecolor=PAPER, lw=1.5, zorder=3)
            right, left = max(a, b), min(a, b)
            if right - left > 12:
                ax.text(right + 1.8, y, f"{right:.0f}%", va="center", color=INK, fontsize=9)  # fmt: skip
                ax.text(left + 1.8, y + 0.36, f"{left:.1f}%", va="center", color=INK, fontsize=9)  # fmt: skip
            else:
                ax.text(right + 1.8, y, f"{a:.1f}% → {b:.1f}%", va="center", color=INK, fontsize=9)  # fmt: skip
            ticks.append(y)
            names.append(name)
            y -= 1
        y -= 0.35
    ax.set_yticks(ticks, names, color=INK, fontsize=9.5)
    ax.set(xlim=(-2, 108), ylim=(y + 0.6, 0.6), xlabel="通过的机会（%），窗口 4.75 年")
    ax.xaxis.label.set_color(MUTED)
    ax.tick_params(colors=MUTED, length=0)
    ax.tick_params(axis="y", labelcolor=INK)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.scatter([], [], s=70, color=TODAY, label="今天的规则：坏月份平均多赚")
    ax.scatter([], [], s=70, color=RULE, label="完整规则：形状、成本、放进底仓")
    ax.legend(loc="upper left", bbox_to_anchor=(-0.01, 1.08), ncol=2, frameon=False, fontsize=9.5, labelcolor=INK)  # fmt: skip
    fig.suptitle("完整规则挡住了假对冲，也挡住了我们的想法", x=0.03, ha="left", color=INK, fontsize=13)  # fmt: skip
    fig.text(0.03, 0.015, "模拟于 2026-12-20，每点 2,000 次。没有读 2022 年以后的数据，也没有读预留的 1970–1992 年。", color=MUTED, fontsize=8.5)  # fmt: skip
    fig.subplots_adjust(left=0.21, right=0.97, top=0.88, bottom=0.12)
    fig.savefig(HERE / f"{NAME}.png", facecolor=PAPER)


if __name__ == "__main__":
    main()
