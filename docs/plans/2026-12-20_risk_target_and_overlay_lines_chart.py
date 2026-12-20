# 2026-12-20: created by researcher session rf-team-g162-credit-hedge (lead goal G185).
"""The two pictures of the risk-target page, from its json. Real data only.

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
BOOKS = ("M-103", "M-001", "M-129", "M-010", "M-030", "M-070", "M-130")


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


def ratio(p):
    rows = [
        "1993-1997",
        "1998-2002",
        "2003-2007",
        "2008-2012",
        "2013-2017",
        "2018-2021",
    ]
    fig, ax = plt.subplots(figsize=(8.6, 4.3))
    for i, b in enumerate(rows):
        x = [p["stretches"][k][b]["rho"] for k in BOOKS if b in p["stretches"][k]]
        ax.scatter(x, [len(rows) - i] * len(x), s=64, color=BLUE, edgecolor=PAPER, lw=1.2, zorder=3, label="五年一段" if i == 0 else None)  # fmt: skip
    x = [p["whole"][k]["rho"] for k in BOOKS]
    ax.scatter(x, [0] * len(x), s=64, color=ORANGE, edgecolor=PAPER, lw=1.2, zorder=3, label="整段历史（12 到 29 年）")  # fmt: skip
    ax.set_yticks(
        range(len(rows), -1, -1), [r.replace("-", "–") for r in rows] + ["整段历史"]
    )
    ax.set_xlim(0, 4)
    ax.set_ylim(-0.6, 6.6)
    ax.set_xlabel("最大回撤是波动的几倍（都先缩放到最大回撤正好 10%）")
    ax.set_title(
        "平静的五年约 1 倍，坏的五年 2 到 2.6 倍，整段历史最多 3.5 倍", loc="left", fontsize=12.5, pad=30
    )
    ax.legend(
        loc="lower left", bbox_to_anchor=(0, 1.0), ncols=2, frameon=False, fontsize=9.5
    )
    frame(ax)
    fig.subplots_adjust(bottom=0.19)
    save(fig, "ratio", "真实数据，1993–2021 年，七本底仓；一个点是一本。其中三本是同一个 60/40 的三个数据来源，不算三份证据。")


def overlay(p):
    names = {"IDEA-104 M-119 on M-103": "IDEA-104 开关\n1993–2021", "IDEA-100 M-133 on M-070": "IDEA-100 V0\n2010–2021",
             "IDEA-100 M-117 on M-070": "IDEA-100 HC\n2010–2021", "IDEA-105 M-131 on M-130": "IDEA-105\n1994–2011"}  # fmt: skip
    items = (("夏普", lambda o: o["sharpe"][0] / o["sharpe"][1], "高"), ("最大回撤", lambda o: o["maxdd_pct"][0] / o["maxdd_pct"][1], "低"),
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
        "只有 IDEA-105 三样都更好，而那一段正是它被留下来的年份", x=0.01, ha="left", fontsize=12.5, y=1.03
    )
    fig.subplots_adjust(bottom=0.2, wspace=0.08)
    save(fig, "overlay", "横轴：加了叠加层的底仓 ÷ 同样波动的原底仓，1 是一样。蓝色更好，橙色更差。真实数据，事后看的，不作判决。")


if __name__ == "__main__":
    d = json.loads(Path(f"{BASE}.json").read_text())
    ratio(d["part1"])
    overlay(d["part2"])
