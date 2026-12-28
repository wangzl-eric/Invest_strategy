"""IDEA-120: the two charts of the page, from review.json. No number is made here.

python draw.py        # writes figures/falls.png and figures/cuts.png
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
BLUE, ORANGE, INK, GREY = "#2a6fbb", "#d9772b", "#222222", "#8a8a8a"
plt.rcParams.update(
    {
        "font.family": ["Hiragino Sans GB", "Heiti TC", "Arial Unicode MS"],
        "axes.unicode_minus": True,
        "font.size": 11,
        "text.color": INK,
    }
)


def bars(rows, title: str, second: str, name: str, height: float) -> None:
    """One line a row ``(label, avoided, given back, note)``, the first on top. Two of one sign stand end to end."""
    fig, ax = plt.subplots(figsize=(8.6, height))
    y = range(len(rows))
    ax.barh(y, [r[1] for r in rows], color=BLUE, height=0.68, label="下跌里躲开的点数")
    left = [r[1] if r[1] * r[2] > 0 else 0 for r in rows]
    ax.barh(y, [r[2] for r in rows], left=left, color=ORANGE, height=0.68, label=second)
    for i, (_, up, down, note) in enumerate(rows):
        if note:
            ax.text(max(up, 0) + max(down, 0) + 0.4, i, note, va="center", fontsize=10)
    ax.set_yticks(list(y), [r[0] for r in rows])
    ax.invert_yaxis()
    ax.axvline(0, color=INK, lw=0.8)
    ax.grid(axis="x", color="#e6e6e6", lw=0.7)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("点数（占本金的百分之一），和一直拿着 60/40 比", color=GREY)
    ax.set_title(title, loc="left", fontsize=13, pad=30)
    ax.legend(
        loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, frameon=False, fontsize=10
    )
    ax.margins(x=0.12, y=0.01)
    fig.tight_layout()
    (HERE / "figures").mkdir(exist_ok=True)
    fig.savefig(HERE / "figures" / name, dpi=140, metadata={"Software": None})
    plt.close(fig)


def main() -> None:
    told = json.loads((HERE / "review.json").read_text())
    falls = [
        (
            r["start"],
            r["avoided"],
            r["21 sessions after"],
            f"{r['avoided']:.1f}" if r["avoided"] >= 5 else "",
        )
        for r in told["by fall"]
    ]
    bars(
        falls,
        "躲开最多的是 2008 年和 2020 年，反弹里大多又还了回去",
        "低点后 21 个交易日里少赚的点数",
        "falls.png",
        11,
    )
    cuts = []
    for r in told["spells"]["shares"]:
        up, down = r["in the falls"], r["other days"]
        cuts.append(
            (
                f"{r['from']} 起，{r['sessions']} 天",
                up,
                down,
                f"合计 {up + down:+.1f}".replace("-", "−"),
            )
        )
    bars(
        cuts,
        "十二次减股票，算上反弹只有一次是赚的",
        "其余日子里少赚的点数",
        "cuts.png",
        5.6,
    )


if __name__ == "__main__":
    main()
