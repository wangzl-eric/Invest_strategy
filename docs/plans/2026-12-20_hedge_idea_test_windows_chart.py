# 2026-12-20: created by researcher session spare-4 (lead goal G174).
"""Draws the power curves of the saved 2026-12-20_hedge_idea_test_windows_power.json; computes nothing.

Run: python docs/plans/2026-12-20_hedge_idea_test_windows_chart.py
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
NAME = "2026-12-20_hedge_idea_test_windows"
INK, MUTED, GRID, PAPER = "#0b0b0b", "#52514e", "#e1e0d9", "#fcfcfb"
LINES = (
    ("idea105", "IDEA-105：商品趋势加展期", "#2a78d6", 0.004),
    ("generic_matched", "一般的对冲：只看最差一成月份", "#eb6834", -0.006),
    ("idea100", "IDEA-100：信用利差", "#1baa7a", -0.002),
)


def main() -> None:
    plt.rcParams.update(
        {
            "font.family": ["Arial Unicode MS", "Heiti TC", "sans-serif"],
            "axes.unicode_minus": False,
        }
    )
    curves = json.loads((HERE / f"{NAME}_power.json").read_text())[
        "curves_pass_by_years"
    ]
    fig, ax = plt.subplots(figsize=(10, 5.4), dpi=150, facecolor=PAPER)
    ax.set_facecolor(PAPER)
    null = [100 * v for k in LINES for v in curves[f"{k[0]} null"].values()]
    ax.axhspan(min(null), max(null), color="#c3c2b7", alpha=0.45, lw=0)
    ax.text(40.4, sum(null) / len(null), "没有效果时\n误过 1.7%–2.9%", va="center", color=MUTED, fontsize=9)  # fmt: skip
    for key, label, color, dy in LINES:
        for effect, style in (("prior", "-"), ("half", (0, (4, 3)))):
            c = curves[f"{key} {effect}"]
            x, y = [float(t) for t in c], [100 * v for v in c.values()]
            ax.plot(x, y, color=color, lw=2, ls=style, solid_capstyle="round", label=label if effect == "prior" else None)  # fmt: skip
        end = 100 * curves[f"{key} prior"]["40.0"]
        ax.text(
            40.4,
            end + 100 * dy,
            f"{label.split('：')[0]}  {end:.0f}%",
            va="center",
            color=INK,
            fontsize=9.5,
        )
    ax.axhline(10, color=MUTED, lw=1)
    ax.text(1.2, 10.5, "开跑线 10%", color=MUTED, fontsize=9)
    ax.axvline(4.75, color=MUTED, lw=1)
    ax.text(5.1, 33, "2022 年起的保留段\n4.75 年：约 6%", color=INK, fontsize=9.5, va="top")  # fmt: skip
    ax.set(xlim=(0, 40), ylim=(0, 35), xlabel="测试窗口有多少年", ylabel="通过的机会（%）")  # fmt: skip
    ax.xaxis.label.set_color(MUTED)
    ax.yaxis.label.set_color(MUTED)
    ax.tick_params(colors=MUTED, length=0)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.suptitle("窗口越长，机会越大，但涨得很慢；50% 在 40 年内到不了", x=0.06, ha="left", color=INK, fontsize=13)  # fmt: skip
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.09), ncol=3, frameon=False, fontsize=9, labelcolor=INK)  # fmt: skip
    ax.text(0, -5.6, "实线：已写下的先验；虚线：先验的一半。模拟于 2026-12-20，每点 3,000 次；IDEA-100 为公式。", color=MUTED, fontsize=8.5)  # fmt: skip
    fig.subplots_adjust(left=0.06, right=0.82, top=0.86, bottom=0.15)
    fig.savefig(HERE / f"{NAME}_power.png", facecolor=PAPER)


if __name__ == "__main__":
    main()
