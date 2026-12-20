# 2026-12-20: created by researcher session rf-team-g162-credit-hedge (lead goal G185, second part).
"""Two pictures: how long a book at 10% volatility sat below the 10% line, and what today's brake does to it. Real data only.

Run: PYTHONPATH=. python docs/plans/2026-12-20_risk_target_conflict_chart.py
"""

import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"2026-12-20_{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


C = load("risk_target_and_overlay_lines_chart")
X = load("risk_target_conflict")
plt = C.plt
NAMES = {"M-103": "M-103 60/40", "M-010": "M-010 旧底仓", "M-030": "M-030 候选底仓", "M-070": "M-070 梯子 R1", "M-130": "M-130 股债商品三份"}  # fmt: skip


def done(fig, name, note):
    fig.text(0.01, 0.01, note, color=C.MUTED, fontsize=8.5)
    fig.savefig(HERE / f"2026-12-20_risk_target_conflict_{name}.png", dpi=170, bbox_inches="tight")  # fmt: skip


def water():
    books, _ = X.L.series()
    fig, axes = plt.subplots(2, 1, figsize=(9.2, 5.2), sharex=True, sharey=True)
    for ax, k in zip(axes, ("M-103", "M-010")):
        d = 100 * X.under(X.constant(books[k]))
        ax.plot(d.index, d, color=C.BLUE, lw=0.9)
        ax.fill_between(d.index, d, -10, where=d < -10, color=C.ORANGE, lw=0)
        ax.axhline(-10, color=C.INK, lw=1)
        ax.set_title(f"{NAMES[k]}，缩放到 10% 波动", loc="left", fontsize=10.5)
        C.frame(ax)
        ax.grid(axis="y", color=C.GRID, lw=0.8)
        ax.set_ylabel("离最高点，%")
    fig.suptitle("波动 10% 的底仓，会反复跌破 10% 这条线，有时一待好几年", x=0.01, ha="left", fontsize=12.5)  # fmt: skip
    fig.subplots_adjust(bottom=0.1, top=0.87, hspace=0.22)
    done(fig, "water", "橙色：比最高点低 10% 以上。真实数据，收益减掉现金，按每天收盘；旧底仓从 2006 年开始有。")


def brake(d):
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.7), sharey=True)
    for ax, key, title in ((axes[0], "maxdd_pct", "最大回撤，%（越低越好）"), (axes[1], "excess_pct", "每年比现金多赚，%（越高越好）")):  # fmt: skip
        for i, k in enumerate(NAMES):
            a, b = d["uses"][k]["as_is"][key], d["uses"][k]["braked"][key]
            y = len(NAMES) - 1 - i
            ax.plot([a, b], [y, y], color=C.GRID, lw=3, zorder=1)
            ax.scatter([a], [y], s=64, color=C.BLUE, zorder=3, label="不减仓" if i == 0 else None)  # fmt: skip
            ax.scatter([b], [y], s=64, color=C.ORANGE, zorder=3, label="今天的减仓规则" if i == 0 else None)  # fmt: skip
        ax.set_yticks(range(len(NAMES) - 1, -1, -1), list(NAMES.values()))
        ax.set_ylim(-0.6, len(NAMES) - 0.4)
        ax.set_xlim(0, None)
        ax.set_title(title, loc="left", fontsize=10.5)
        C.frame(ax)
    axes[0].axvline(10, color=C.INK, lw=1)
    axes[0].legend(loc="upper left", bbox_to_anchor=(0, -0.1), ncols=2, frameon=False, fontsize=9.5)  # fmt: skip
    fig.suptitle("减仓让回撤变浅，但五本都还在 10% 以外，收益也少了", x=0.01, ha="left", fontsize=12.5, y=1.03)  # fmt: skip
    fig.subplots_adjust(bottom=0.22, wspace=0.08)
    done(fig, "brake", "每本都缩放到 10% 波动。竖线是 10% 回撤。真实数据，事后看的；减仓规则是配置里现有的，没有调过。")


if __name__ == "__main__":
    water()
    brake(json.loads((HERE / "2026-12-20_risk_target_conflict.json").read_text()))
