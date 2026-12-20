# 2026-12-20: created by researcher session rf-team-g162-credit-hedge (lead goal G176); redrawn on real data after PR #362.
"""Draws the saved real-data means of 2026-12-20_risk_role_confirmation_rule_real.json; computes nothing.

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
DOWN, EVERY = "#2a78d6", "#eb6834"


def main() -> None:
    plt.rcParams.update(
        {
            "font.family": ["Arial Unicode MS", "Heiti TC", "sans-serif"],
            "axes.unicode_minus": False,
        }
    )
    d = json.loads((HERE / f"{NAME}_real.json").read_text())
    a, b = d["first_window"], d["later_window_post_hoc"]
    short = "short_6040_at_10pct_volatility"
    groups = (
        ("1994-03 到 2011-05，82 个坏月份", a, a["TC_minus_bills"]["1994-03..2011-05"]),
        ("2011-08 到 2021-12，34 个坏月份（事后看的；想法来自这几年，只算坏、不算好）", b, b["TC_minus_bills"]),
    )
    fig, ax = plt.subplots(figsize=(10, 5.6), dpi=150, facecolor=PAPER)
    ax.set_facecolor(PAPER)
    ax.axvline(0, color=MUTED, lw=1)
    y, ticks, names = 0.0, [], []
    for title, w, tc in groups:
        rows = (("做空股债组合", w[short]), ("IDEA-105（TC）", tc), ("一直持有商品（LO）", w["LO"]))  # fmt: skip
        ax.text(-3.75, y, title, color=INK, fontsize=10.5, ha="left", va="center")
        y -= 1
        for name, r in rows:
            for key, colour, up in (("down_months_pct", DOWN, 0.17), ("all_months_pct", EVERY, -0.17)):  # fmt: skip
                v = r[key]
                ax.plot(v["ci90"], [y + up] * 2, color=colour, lw=2, zorder=2)
                ax.scatter(v["value"], y + up, s=64, color=colour, edgecolor=PAPER, lw=1.5, zorder=3)  # fmt: skip
                text = f"{round(v['value'], 2) + 0.0:+.2f}%".replace("-", "−")
                left = v["ci90"][1] < 0  # beside the bar, away from the zero line
                x = v["ci90"][0] - 0.08 if left else v["ci90"][1] + 0.08
                ax.text(x, y + up, text, va="center", ha="right" if left else "left", color=INK, fontsize=9)  # fmt: skip
            ticks.append(y)
            names.append(name)
            y -= 1
        y -= 0.35
    ax.set_yticks(ticks, names)
    ax.set(xlim=(-3.8, 3.8), ylim=(y + 0.7, 0.6), xlabel="每月平均回报，超过现金的部分（%）；横线是 90% 区间，按公式算")  # fmt: skip
    ax.xaxis.label.set_color(MUTED)
    ax.tick_params(colors=MUTED, length=0)
    ax.tick_params(axis="y", labelcolor=INK, labelsize=9.5)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.scatter([], [], s=64, color=DOWN, label="股债组合下跌的月份")
    ax.scatter([], [], s=64, color=EVERY, label="所有月份")
    ax.legend(loc="upper left", bbox_to_anchor=(-0.01, 1.1), ncol=2, frameon=False, fontsize=9.5, labelcolor=INK)  # fmt: skip
    fig.suptitle("只看坏月份，直接做空最像好对冲；看整段，它在亏钱", x=0.03, ha="left", color=INK, fontsize=13)  # fmt: skip
    fig.text(0.03, 0.015, "真实数据，没有模拟。第一段 pysystemtrade，第二段 CME，两段分开读。没有读 2022 年以后的数据。", color=MUTED, fontsize=8.5)  # fmt: skip
    fig.subplots_adjust(left=0.19, right=0.97, top=0.86, bottom=0.14)
    fig.savefig(HERE / f"{NAME}.png", facecolor=PAPER)


if __name__ == "__main__":
    main()
