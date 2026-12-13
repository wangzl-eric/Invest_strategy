"""IDEA-088 EDA, section 9: the curves the idea would have been judged against (REPORT_STYLE, DX113).

2026-12-13: written by Claude (researcher afml-etf-meta, goal G102 follow-up), after the lead's close decision.

The idea was a switch for the 60/40 and for the base book. It never reached a recorded test, so it has no
return curve, and drawing one here would be an uncounted trial. This draws what it would have had to
improve, on the same days:

- the base book ``rp_trend_book_v1``: its recorded run d8cba4eb, saved daily net returns read again;
- the 60/40: 60% SPY, 40% IEF with dividends, reset at each month's last close, 5 bp on that trade;
- SPY, bought and held.

Both scales hold a constant multiple k of the return over cash and keep the rest in T-bills (FRED DTB3,
point in time): one scale sets the volatility to 10% a year, the other the worst fall to 10%. The
definitions are those of the two-scales page (G109). Every curve stops where the run stops, 2025-03-25,
which is inside the EDA cutoff (2025-09-30, DX42).

Usage (repo root): python knowledge/studies/2026-12-12_eda_option_structure/run_baseline.py
writes data/baselines.json, eda_assets/baseline_{vol10,dd10}.png and the generated part of eda.md section 9.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from knowledge.shared.eda import data as D  # noqa: E402

HERE = Path(__file__).resolve().parent
RUN_ID, RUN_DATE = "d8cba4eb", "2026-11-04"
TRAIN_END = pd.Timestamp("2021-12-31")
TARGET, TD = 0.10, 252
REBALANCE_BPS = 5.0
BOOKS = {"base book": "#00b894", "60/40": "#191919", "SPY": "#8a8f98"}
SCALES = {"vol10": "10% volatility", "dd10": "a 10% maximum drawdown"}
MARK = ("<!-- baselines:start -->", "<!-- baselines:end -->")


def recorded_run() -> pd.Series:
    """Daily net returns of the recorded run; run folders live in the main checkout, outside git."""
    git = ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"]
    common = subprocess.run(
        git, cwd=HERE, capture_output=True, text=True, check=True
    ).stdout.strip()
    run = Path(common).parent / "data" / "backtest_runs" / RUN_ID
    return pd.read_parquet(run / "daily_returns.parquet").iloc[:, 0].dropna()


def sixty_forty(levels: pd.DataFrame) -> pd.Series:
    """Daily returns of the 60/40, reset at each month's last close with that trade charged."""
    target = np.array([0.6, 0.4])
    ret, month = levels.pct_change().to_numpy(), levels.index.to_period("M")
    held, value, out = target.copy(), 1.0, []
    for i in range(1, len(levels)):
        if month[i] != month[i - 1]:
            traded = np.abs(held / held.sum() - target).sum()
            held = held.sum() * (1 - traded * REBALANCE_BPS / 1e4) * target
        held = held * (1 + ret[i])
        out.append(held.sum() / value - 1)
        value = held.sum()
    return pd.Series(out, index=levels.index[1:])


def growth(r: pd.Series) -> float:
    """Compound return a year."""
    return float((1 + r).prod() ** (TD / len(r)) - 1)


def under(r: pd.Series) -> pd.Series:
    """Fall from the highest level so far; the start counts as a high."""
    level = (1 + r).cumprod()
    return level / level.cummax().clip(lower=1.0) - 1


def k_for_drawdown(r: pd.Series, cash: pd.Series) -> float:
    lo, hi = 1e-3, 50.0
    for _ in range(60):
        mid = (lo + hi) / 2
        deep = under(cash + mid * (r - cash)).min() < -TARGET
        lo, hi = (lo, mid) if deep else (mid, hi)
    return (lo + hi) / 2


def worst_falls(r: pd.Series, n: int = 3) -> list[dict]:
    """The n deepest falls, each from a high to its lowest day before the next new high."""
    u = under(r)
    spell, rows = (u == 0).cumsum(), []
    for _, leg in u[u < 0].groupby(spell[u < 0]):
        high = u.index[max(u.index.get_loc(leg.index[0]) - 1, 0)]
        rows.append(
            {
                "from": str(high.date()),
                "to": str(leg.idxmin().date()),
                "depth": float(leg.min()),
            }
        )
    return sorted(rows, key=lambda x: x["depth"])[:n]


def read(r: pd.Series, cash: pd.Series) -> dict:
    x = r - cash
    vol = float(x.std() * np.sqrt(TD))
    out = {"sharpe": float(x.mean() / x.std() * np.sqrt(TD)), "vol": vol}
    for scale, k in (("vol10", TARGET / vol), ("dd10", k_for_drawdown(r, cash))):
        s = cash + k * x
        late = s.index > TRAIN_END
        out[scale] = {
            "k": k,
            "excess": growth(s) - growth(cash),
            "excess_train": growth(s[~late]) - growth(cash[~late]),
            "excess_validation": growth(s[late]) - growth(cash[late]),
            "worst": float(under(s).min()),
            "calmar": growth(s) / -float(under(s).min()),
            "falls": worst_falls(s),
        }
    assert abs(out["dd10"]["worst"] + TARGET) < 1e-6, "not at the drawdown line"
    return out


def figure(frame: pd.DataFrame, stats: dict, scale: str) -> None:
    fig, (top, low) = plt.subplots(
        2, 1, figsize=(10, 6.4), sharex=True, gridspec_kw={"height_ratios": [2.2, 1]}
    )
    for name, colour in BOOKS.items():
        k = stats[name][scale]["k"]
        s = frame["cash"] + k * (frame[name] - frame["cash"])
        top.plot((1 + s).cumprod(), color=colour, lw=1.5, label=f"{name} (k {k:.2f})")
        low.plot(100 * under(s), color=colour, lw=1.1)
    top.set_yscale("log")
    low_end, high_end = top.get_ylim()
    ticks = [t for t in (1, 1.25, 1.5, 2, 3, 4) if low_end < t < high_end]
    top.set_yticks(ticks, [f"{t:g}" for t in ticks])
    top.minorticks_off()
    top.set_ylabel("growth of 1 (log scale)", fontsize=9)
    low.set_ylabel("fall from the peak, %", fontsize=9)
    for ax in (top, low):
        ax.axvline(TRAIN_END, color="#666666", lw=1, ls="--")
        ax.grid(True, color="#e6e6e6", lw=0.8)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(labelsize=8)
    for side, word in ((-1, "training period"), (1, "validation")):
        top.text(
            TRAIN_END + pd.Timedelta(days=45 * side),
            0.03,
            word,
            transform=top.get_xaxis_transform(),
            ha="right" if side < 0 else "left",
            fontsize=8,
            color="#666666",
        )
    top.legend(fontsize=8.5, frameon=False, loc="upper left")
    top.set_title(
        f"What IDEA-088 would have had to improve, each book sized to {SCALES[scale]}",
        fontsize=11,
        loc="left",
    )
    note = (
        f"Base book: recorded run {RUN_ID} of {RUN_DATE}, saved returns read again; net of IBKR tiered fees and 5 bp,"
        " monthly, next open. 60/40: SPY 60 / IEF 40,\nreset monthly, 5 bp on that trade. SPY: no cost."
        " The idea has no curve of its own: it never reached a recorded test."
    )
    fig.text(0.01, 0.008, note, fontsize=7, color="#666666")
    fig.tight_layout(rect=(0, 0.045, 1, 1))
    fig.savefig(HERE / "eda_assets" / f"baseline_{scale}.png", dpi=150)
    plt.close(fig)


def pct(x: float) -> str:
    return f"{100 * x:+.1f}%".replace("-", "−")


def table(head: list[str], rows: list[list[str]]) -> str:
    lines = [head, ["---"] * len(head), *rows]
    return "\n".join("| " + " | ".join(r) + " |" for r in lines)


def tables(stats: dict) -> dict[str, str]:
    spans = ("excess", "excess_train", "excess_validation")
    heads = ["Excess a year", "to 2021", "after 2021"]
    vol, dd, falls = [], [], []
    for name, s in stats.items():
        v, d = s["vol10"], s["dd10"]
        row = [name, f"{s['sharpe']:.2f}", *(pct(v[c]) for c in spans)]
        vol.append([*row, pct(v["worst"]), f"{v['calmar']:.2f}", f"{v['k']:.2f}"])
        fall = f"{d['falls'][0]['from']} to {d['falls'][0]['to']}"
        dd.append([name, *(pct(d[c]) for c in spans), fall, f"{d['k']:.2f}"])
        falls.append(
            [
                name,
                *(f"{pct(f['depth'])}, {f['from']} to {f['to']}" for f in v["falls"]),
            ]
        )
    return {
        "vol10": table(["Book", "Sharpe", *heads, "Worst fall", "Calmar", "k"], vol)
        + "\n\nThe three deepest falls at this scale:\n\n"
        + table(["Book", "Deepest", "Second", "Third"], falls),
        "dd10": table(["Book", *heads, "Its 10% fall", "k"], dd),
    }


def fill_page(made: dict[str, str]) -> None:
    page = HERE / "eda.md"
    body = "\n\n".join(
        f"**Each book sized to {title}**\n\n![Growth of 1 and fall from the peak, sized to {title}]"
        f"(eda_assets/baseline_{scale}.png)\n\n{made[scale]}"
        for scale, title in SCALES.items()
    )
    head, rest = page.read_text().split(MARK[0])
    tail = rest.split(MARK[1])[1]
    page.write_text(f"{head}{MARK[0]}\n\n{body}\n\n{MARK[1]}{tail}")


def main() -> int:
    cut = pd.Timestamp(D.cutoff())
    levels = pd.read_csv(HERE / "data" / "measures.csv", index_col=0, parse_dates=True)
    levels = levels[["spy_tr", "ief_tr"]].dropna()
    book = recorded_run()
    frame = pd.DataFrame(
        {
            "base book": book,
            "60/40": sixty_forty(levels),
            "SPY": levels["spy_tr"].pct_change(),
        }
    ).loc[levels.index[1] : min(cut, book.index[-1])]
    lost = frame.isna().any(axis=1)
    assert lost.sum() <= 2, f"{int(lost.sum())} days are not shared"
    frame = frame[~lost]
    rate = D.load_fred(["DTB3"], start="2010-01-01", clock=cut)["DTB3"] / 100 / TD
    frame["cash"] = rate.reindex(frame.index, method="ffill")
    assert frame.notna().all().all()
    stats = {name: read(frame[name], frame["cash"]) for name in BOOKS}
    saved = {
        "run_id": RUN_ID,
        "run_date": RUN_DATE,
        "from": str(frame.index[0].date()),
        "to": str(frame.index[-1].date()),
        "sessions": len(frame),
        "days_not_shared": int(lost.sum()),
        "books": stats,
    }
    (HERE / "data" / "baselines.json").write_text(json.dumps(saved, indent=1) + "\n")
    for scale in SCALES:
        figure(frame, stats, scale)
    made = tables(stats)
    fill_page(made)
    print(
        saved["from"],
        saved["to"],
        saved["sessions"],
        "sessions;",
        int(lost.sum()),
        "dropped",
    )
    print(made["vol10"], "\n\n" + made["dd10"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
