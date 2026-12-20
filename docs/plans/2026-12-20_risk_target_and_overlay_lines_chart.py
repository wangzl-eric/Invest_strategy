# 2026-12-20: created by researcher session rf-team-g162-credit-hedge (lead goal G185).
"""The overlay picture of the risk-target page, from its two json files. Real data only.

Run: PYTHONPATH=. python docs/plans/2026-12-20_risk_target_and_overlay_lines_chart.py
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

BASE = Path(__file__).resolve().parent / "2026-12-20_risk_target_and_overlay_lines"
BLUE, ORANGE, INK, MUTED, GRID, PAPER = "#2a78d6", "#eb6834", "#1f1f1d", "#6b6a64", "#e4e3dd", "#fcfcfb"  # fmt: skip
plt.rcParams.update({"font.sans-serif": ["Arial Unicode MS"], "axes.unicode_minus": False, "figure.facecolor": PAPER,
                     "axes.facecolor": PAPER, "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": INK})  # fmt: skip


def frame(ax):
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def save(fig, name, note):
    fig.text(0.01, 0.01, note, color=MUTED, fontsize=8.5)
    fig.savefig(f"{BASE}_{name}.png", dpi=170, bbox_inches="tight")


def overlay(p):
    names = {"IDEA-104 M-119 on M-103": "IDEA-104 开关\n1993–2021", "IDEA-100 M-133 on M-070": "IDEA-100 V0\n2010–2021",
             "IDEA-100 M-117 on M-070": "IDEA-100 HC\n2010–2021", "IDEA-105 M-131 on M-130": "IDEA-105（月末）\n1995–2010"}  # fmt: skip
    items = (("夏普", lambda o: o["sharpe_kept"], "高"), ("最大回撤", lambda o: o["maxdd_pct"][0] / o["maxdd_pct"][1], "低"),
             ("最差 10% 的月份", lambda o: o["tail_pct"][0] / o["tail_pct"][1], "低"))  # fmt: skip
    fig, axes = plt.subplots(1, 3, figsize=(9.6, 3.7), sharey=True, sharex=True)
    for ax, (title, f, good) in zip(axes, items):
        for i, k in enumerate(names):
            v = f(p[k]["whole"])
            better = v > 1 if good == "高" else v < 1
            c = BLUE if better else ORANGE
            ax.plot([1, v], [3 - i, 3 - i], color=c, lw=2)
            ax.scatter([v], [3 - i], s=64, color=c, zorder=3)
            ax.annotate(f"{v:.2f}", (v, 3 - i), (0, 9), textcoords="offset points", ha="center", fontsize=9, color=INK)  # fmt: skip
        ax.axvline(1, color=MUTED, lw=1)
        ax.set_title(f"{title}（越{good}越好）", loc="left", fontsize=10.5)
        ax.set_xlim(0.4, 1.35)
        ax.set_ylim(-0.5, 3.6)
        ax.set_yticks([3, 2, 1, 0], list(names.values()))
        frame(ax)
    fig.suptitle(
        "IDEA-100 输在最差的月份；IDEA-105 三样都只好一点点", x=0.01, ha="left", fontsize=12.5, y=1.03
    )
    fig.subplots_adjust(bottom=0.2, wspace=0.08)
    save(fig, "overlay", "横轴：加了叠加层的底仓 ÷ 同样波动的原底仓，1 是一样。蓝色更好，橙色更差。真实数据，事后看的，不作判决。")


if __name__ == "__main__":
    d = json.loads(Path(f"{BASE}.json").read_text())
    inside = json.loads(
        (BASE.parent / "2026-12-20_risk_target_inside_signoff.json").read_text()
    )
    # IDEA-105 is read inside the pysystemtrade sign-off (monthly, to 2010-05); the first file's daily row is not used
    overlay(
        {
            **d["part2"],
            "IDEA-105 M-131 on M-130": inside["overlay_IDEA-105_M-131_on_M-130"],
        }
    )
