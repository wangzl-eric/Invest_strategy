# 2026-12-04: created by researcher afml-etf-meta, assignment G52 (owner decision DX70). Definitions: plan.md s.9 and s.16.
"""The one backtest of s.9: for each primary with an informative family, G49 + those families, per-side fits.

    PYTHONPATH="$PWD:$PWD/<study>" python <study>/backtest.py run      # fits, books, DX69 tables
    PYTHONPATH="$PWD:$PWD/<study>" python <study>/backtest.py page     # the page from the saved tables

2006-2021 is the training period; 2022-01 to 2025-09 is data already seen (DX68) and is shown once, labelled.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
G49 = HERE.parent / "2026-12-04_afml_walkthrough"
sys.path[:0] = [str(HERE), str(G49), str(G49 / "deliverable")]

import build  # noqa: E402  (G50's DX69 table code)
import fam_d  # noqa: E402
import feats  # noqa: E402
import reads  # noqa: E402
import run_g52  # noqa: E402
import walk  # noqa: E402

DATA = HERE / "data"
OUT = HERE / "deliverable"
CLOCK_END = "2025-09-30"
LAST_YEAR = 2025
SEEN_FROM = pd.Timestamp("2022-01-01")
GATES = ["gate_logistic", "gate_hgb", "g49_logistic", "g49_hgb"]
BOOKS = ["primary", *GATES]
HEADLINE = "gate_logistic"
LABEL = {
    "trend": "趋势主信号（SMA50/200）",
    "reversion": "均值回归主信号（布林带）",
    "tsmom": "时间序列动量主信号（12 个月）",
    "vbreak": "波动调整突破主信号",
}
NAMES = {
    "primary": "主信号本身",
    "gate_logistic": "门控·逻辑（加新特征）",
    "gate_hgb": "门控·HGB（加新特征）",
    "g49_logistic": "门控·逻辑（只用 G49 特征）",
    "g49_hgb": "门控·HGB（只用 G49 特征）",
    "spy": "SPY（一直持有）",
    "equal_weight": "等权持有（104 只）",
}


def configuration() -> dict:
    """primary -> informative families (union of both sides), from the saved train reads."""
    reads_table = pd.read_csv(DATA / "family_reads.csv")
    good = reads_table[reads_table["informative"]]
    order = ["b", "c1", "d"]
    return {
        p: sorted(set(good.loc[good["primary"] == p, "family"]), key=order.index)
        for p in feats.PRIMARIES
        if p in set(good["primary"])
    }


def columns(primary: str, families: list) -> list:
    cols = {"b": feats.FAMILIES["b"], "c1": feats.FAMILIES["c1"], "d": fam_d.D}
    return feats.g49_features(primary) + [c for f in families for c in cols[f]]


def fit(frame: pd.DataFrame, cal, sets: dict, y0: int) -> pd.DataFrame:
    """Yearly refits on an expanding window, one side; out-of-sample p per (model, set)."""
    oos = frame[(frame["t0"].dt.year >= y0) & (frame["t0"].dt.year <= LAST_YEAR)].copy()
    for kind in walk.MODELS:
        for name in sets:
            oos[f"p_{kind}_{name}"] = np.nan
    for year in range(y0, LAST_YEAR + 1):
        test = (oos["t0"].dt.year == year).to_numpy()
        if not test.any():
            continue
        train = walk.training_set(frame, cal, year)
        for name, cols in sets.items():
            for kind in walk.MODELS:
                m = walk.MetaModel(kind).fit(
                    train[cols].to_numpy(float),
                    train["meta"].to_numpy(int),
                    train["w"].to_numpy(),
                )
                oos.loc[test, f"p_{kind}_{name}"] = m.predict(
                    oos.loc[test, cols].to_numpy(float)
                )
    return oos


def check_against_reads(primary: str, side: str, oos: pd.DataFrame) -> float:
    """The G49-feature predictions up to 2021 equal the train-clock read's: no later data leaks back."""
    saved = pd.read_csv(DATA / primary / f"{side}_etf_oos.csv.gz", parse_dates=["t0"])
    new = oos[oos["t0"] <= saved["t0"].max()]
    # the saved file has no ticker column; compare the sorted predictions per date
    gap = 0.0
    for kind in walk.MODELS:
        col = f"p_{kind}_g49"
        a = saved[["t0", col]].sort_values(["t0", col])
        b = new[["t0", col]].sort_values(["t0", col])
        both = (
            a.groupby("t0")
            .size()
            .to_frame("a")
            .join(b.groupby("t0").size().rename("b"))
        )
        assert (both["a"] <= both["b"]).all(), (primary, side)
        # dates whose event count is the same in both samples (a later clock only adds censored events)
        same = both.index[both["a"] == both["b"]]
        x = a[a["t0"].isin(same)][col].to_numpy()
        y = b[b["t0"].isin(same)][col].to_numpy()
        assert len(same) > 0.97 * len(both), (primary, side, len(same), len(both))
        gap = max(gap, float(np.abs(x - y).max()))
    assert gap < 1e-4, (primary, side, gap)  # the saved file keeps 5 digits
    return gap


def paired_sharpe(frame: pd.DataFrame, a: str, b: str, seed: int = 52) -> tuple:
    """Sharpe(a) - Sharpe(b) on daily excess returns, month-block bootstrap."""
    month = pd.PeriodIndex(pd.DatetimeIndex(frame["date"]), freq="M")
    codes = pd.factorize(month)[0]
    xa = (frame[f"{a}__total"] - frame["rf"]).to_numpy()
    xb = (frame[f"{b}__total"] - frame["rf"]).to_numpy()
    groups = [np.flatnonzero(codes == k) for k in range(codes.max() + 1)]
    rng = np.random.default_rng(seed)

    def diff(i):
        return walk.sharpe(xa[i]) - walk.sharpe(xb[i])

    boot = [
        diff(
            np.concatenate(
                [groups[k] for k in rng.integers(0, len(groups), len(groups))]
            )
        )
        for _ in range(reads.N_BOOT)
    ]
    lo, hi = np.quantile(boot, [0.025, 0.975])
    return diff(np.arange(len(xa))), float(lo), float(hi)


def stats_of(
    frame: pd.DataFrame, trades: pd.DataFrame, mkt, weights, mask
) -> pd.DataFrame:
    """G50's statistics (quantstats checked against the plain formula) on one period."""
    part = frame[mask].reset_index(drop=True)
    build.BOOKS = (
        []
    )  # skip G50's own trade counts: its size rule knows only G49's books
    stats = build.statistics(part, trades).set_index("book")
    build.BOOKS = BOOKS
    lo, hi = part["position_date"].iloc[0], part["position_date"].iloc[-1]
    inside = trades[(trades["t0"] >= lo) & (trades["t0"] <= hi)]
    for name in BOOKS:
        taken = inside if name == "primary" else inside[inside[f"p_{name}"] > 0.5]
        stats.loc[name, "trades_taken"] = len(taken)
        stats.loc[name, "trade_hit_rate"] = (taken["ret"] > 0).mean()
    years = mask.sum() / 252
    for name, w in weights.items():
        p = mkt.pnl(w)
        x = p["gross_excess"][mask]
        stats.loc[name, "sharpe_before_costs"] = x.mean() / x.std(ddof=1) * np.sqrt(252)
        stats.loc[name, "cost_per_year"] = p["cost"][mask].sum() / years
        stats.loc[name, "borrow_per_year"] = p["borrow"][mask].sum() / years
    return stats.reset_index()


def hold_summary(mkt, weights: dict, hold_map: dict) -> dict:
    """DX38 minimum hold: counts, and rounded whole-period figures only. Nothing per name or per day."""
    seen = np.asarray(mkt.earn_dates >= SEEN_FROM)
    keys = ("cagr", "sharpe_net", "max_drawdown", "avg_exposure", "turnover_per_year")
    out = {
        "panel_etfs": len(mkt.columns),
        "panel_etfs_with_hold": int(sum(c in hold_map for c in mkt.columns)),
        "with_hold": {},
    }
    for name in BOOKS:
        p = mkt.pnl(walk.hold_weights(weights[name], mkt, hold_map))
        out["with_hold"][name] = {
            period: {k: round(walk.stats(p, m)[k], 2) for k in keys}
            for period, m in (("train_to_2021", ~seen), ("seen_2022on", seen))
        }
    return out


def run() -> None:
    from core.universe import TradableRegistry

    config = configuration()
    if not config:
        raise SystemExit("no informative family: no backtest (plan.md s.9)")
    if any((OUT / p / "stats.csv").exists() for p in config):
        raise SystemExit("refused: the backtest has been run (one run, plan.md s.16)")
    registry = TradableRegistry.load()
    if not registry.available:
        raise SystemExit("refused: the local tradable list is not available")
    run_g52.log_look(
        "backtest",
        f"portfolio of the train-fixed configuration {config}; 2022-01 on is seen data, shown once",
        CLOCK_END,
    )
    data = feats.load(CLOCK_END)
    cal = data["tr"].index
    events = feats.build(data, list(config))
    eligible = walk.build_events(data, feats.D_FFD, labels=False)["eligible"]
    hold_map = registry.hold_map(data["tr"].columns)
    events_file = json.loads((G49 / "deliverable" / "events.json").read_text("utf-8"))
    build.BOOKS, build.NAME = BOOKS, NAMES
    build.SERIES = BOOKS + ["spy", "equal_weight"]
    OUT.mkdir(exist_ok=True)
    (OUT / "events.json").write_text(
        json.dumps(events_file, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    for primary, families in config.items():
        ev = fam_d.attach(data, events[primary])
        ev = feats.common(ev, fam_d.D)
        y0 = run_g52.first_year(ev, cal, primary)
        sets = {"g49": feats.g49_features(primary), "new": columns(primary, families)}
        parts, auc, gaps = [], [], {}
        for side, sign in run_g52.SIDES.items():
            oos = fit(run_g52.side_frame(ev, sign), cal, sets, y0)
            gaps[side] = check_against_reads(primary, side, oos)
            train = oos[oos["t0"] < SEEN_FROM]
            months = reads.Months(train["t0"])
            y, w = train["meta"].to_numpy(float), train["u"].to_numpy(float)
            for kind in walk.MODELS:
                a = months.auc(y, train[f"p_{kind}_new"].to_numpy(), w)
                b = months.auc(y, train[f"p_{kind}_g49"].to_numpy(), w)
                lo, hi = np.quantile(a[1] - b[1], [0.025, 0.975])
                auc.append(
                    {
                        "side": side,
                        "model": kind,
                        "n": len(train),
                        "auc_g49": b[0],
                        "auc_new": a[0],
                        "diff": a[0] - b[0],
                        "diff_lo": lo,
                        "diff_hi": hi,
                    }
                )
            parts.append(oos)
        oos = pd.concat(parts).sort_values(["p0", "col"], ignore_index=True)
        mkt = walk.Market(data, eligible, y0)
        inc = mkt.incidence(oos)
        side = oos["side"].to_numpy(float)
        sizes = {"primary": np.ones(len(oos))}
        for name in GATES:
            which, kind = name.split("_", 1)
            col = f"p_{kind}_{'new' if which == 'gate' else 'g49'}"
            assert oos[col].notna().all()
            oos[f"p_{name}"] = oos[col]
            sizes[name] = (oos[col].to_numpy() > 0.5).astype(float)
        weights = {n: inc.weights(side * sizes[n]) for n in BOOKS}
        weights["equal_weight"] = walk.baselines(mkt, data)["equal_weight"]
        folder, store = OUT / primary, DATA / "backtest" / primary
        folder.mkdir(exist_ok=True)
        store.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            store / "positions.npz",
            dates=np.array(mkt.dates.strftime("%Y-%m-%d")),
            tickers=np.array(mkt.columns),
            n_eligible=mkt.n_eligible.astype(np.int16),
            **{
                n: np.round(100 * inc.signal(side * sizes[n])).astype(np.int8)
                for n in BOOKS
            },
        )
        panel = {"mkt": mkt, "data": data}
        frame = build.daily_actual(panel, {"weights": weights})
        trades = oos[["t0", "side", "meta", "ret", *[f"p_{n}" for n in GATES]]]
        trades = trades.assign(t0=oos["t0"].dt.strftime("%Y-%m-%d"))
        train = np.asarray(pd.DatetimeIndex(frame["date"]) < SEEN_FROM)
        for stem, mask in (("stats", train), ("stats_seen", ~train)):
            table = stats_of(frame, trades, mkt, weights, mask)
            table.to_csv(folder / f"{stem}.csv", index=False, float_format="%.8g")
            print(primary, stem)
            keep = [
                "book",
                "sharpe",
                "annual_return",
                "max_drawdown",
                "avg_gross",
                "avg_net",
            ]
            print(table[keep].round(3).to_string(index=False))
        pairs = []
        for period, mask in (("train", train), ("seen", ~train)):
            for kind in walk.MODELS:
                for b in ("primary", f"g49_{kind}"):
                    d, lo, hi = paired_sharpe(frame[mask], f"gate_{kind}", b)
                    pairs.append(
                        {
                            "period": period,
                            "book": f"gate_{kind}",
                            "against": b,
                            "sharpe_diff": d,
                            "lo": lo,
                            "hi": hi,
                        }
                    )
        pd.DataFrame(pairs).to_csv(
            folder / "sharpe_pairs.csv", index=False, float_format="%.6g"
        )
        pd.DataFrame(auc).to_csv(folder / "auc.csv", index=False, float_format="%.6g")
        print(pd.DataFrame(pairs).round(3).to_string(index=False))
        print(pd.DataFrame(auc).round(4).to_string(index=False))
        build.run.table(folder / "daily_actual.csv.gz", frame)
        cases, facts = build.cases(frame, events_file, HEADLINE)
        build.run.table(folder / "cases.csv", cases)
        for e, fact in zip(events_file["events"], facts):
            fact["sentences"] = build.sentences(e, fact, cases, HEADLINE)
        build.run.dump(
            folder / "case_facts.json",
            {"best_gate": HEADLINE, "checks": {"g49_pred_gap": gaps}, "events": facts},
        )
        (folder / "config.json").write_text(
            json.dumps(
                {
                    "families": families,
                    "features": sets["new"],
                    "first_oos_year": y0,
                    "events_oos": len(oos),
                    "g49_pred_gap": gaps,
                },
                indent=1,
            )
            + "\n"
        )
        (folder / "hold.json").write_text(
            json.dumps(hold_summary(mkt, weights, hold_map), indent=1) + "\n"
        )
        tear(frame, primary, OUT / f"tearsheet_{primary}_{HEADLINE}.html")


def tear(frame: pd.DataFrame, primary: str, out: Path) -> None:
    """quantstats tear sheet of the headline gate against SPY, actual positions (constant average rf)."""
    import matplotlib
    import quantstats as qs

    matplotlib.use("Agg")
    index = pd.DatetimeIndex(frame["date"])
    book = pd.Series(frame[f"{HEADLINE}__total"].to_numpy(), index=index, name=HEADLINE)
    spy = pd.Series(frame["spy__total"].to_numpy(), index=index, name="SPY")
    rf = float(np.prod(1 + frame["rf"]) ** (252 / len(frame)) - 1)
    qs.reports.html(
        book,
        benchmark=spy,
        rf=rf,
        title=f"回测，不是持仓，不是建议 | {LABEL[primary]} · {NAMES[HEADLINE]} 对 SPY（2022 年后为看过的数据）",
        output=str(out),
        periods_per_year=252,
        match_dates=False,
    )
    text = out.read_text(encoding="utf-8")
    out.write_text(
        "\n".join(line.rstrip() for line in text.rstrip().split("\n")) + "\n",
        encoding="utf-8",
    )


BODY = """<main>
<h1>AFML 元标签加特征（G52）：组合回测（回测，不是持仓，不是建议）</h1>
<div class="warn">
<p><b>回测，不是持仓，不是建议。</b>探索性研究，没有卡、没有试验、没有通过或不通过。配置在训练段（到 2021-12-31）定下；<b>2022-01 到 2025-09 是看过的数据</b>，只展示一次。</p>
<p><b>仓位口径：</b>按实际仓位，不加杠杆、不缩放；现金赚 T-bill；成本和融券费与 G49 相同（NAV 10 万美元、IBKR 阶梯费率 + 5 基点滑点）。做空是研究持仓。这里画的是加最短持有期（DX38）之前的仓位；104 只里 __HOLD__ 只带持有期。</p>
<p><b>基准：</b>SPY 总回报、一直持有、不扣成本；等权持有 = 同一批 ETF 各 1/N、总敞口 100%、扣同样的成本。</p>
<p><b>读之前要知道：</b>这些组合的敞口远低于 100%，收益曲线低主要是因为大部分钱是现金；比好坏看夏普和回撤。“只用 G49 特征”的两个门控是对照：同一样本、同样两侧分别拟合，只差新特征。</p>
</div>
<div class="bar">
<span id="primaries"></span>
<label style="font-size:13px">热力图显示哪个组合 <select id="book"></select></label>
<span style="font-size:12px"><span class="sw" style="background:#2166ac"></span>做多<span class="sw" style="background:#e66101"></span>做空<span class="sw" style="background:#e6e6e6"></span>空仓（含尚未上市或历史不足的）。颜色深浅 = 这只 ETF 那一份 1/N 用掉多少</span>
</div>
<p id="loading">正在解压数据和画图（几秒钟）……</p>
<h2>1. 叠放图</h2>
<p><b>看什么：</b>上面板是起点为 1 的累计总收益（对数坐标），中间是每只 ETF 的仓位，下面是回撤。灰色竖带（带编号）是 SPY 从高点跌超 15% 的每一段。2022 年起是看过的数据。图例可点开两条对照。</p>
<div class="panel"><div id="stack"></div></div>
<p id="eventlist"></p>
<h2>2. 统计量</h2>
<p><b>看什么：</b>先看训练段那张表的夏普和最大回撤，对比“加新特征”和“只用 G49 特征”两行；第二张表是看过的数据，只作展示。夏普、Sortino 用超额收益；年化、波动、回撤、Calmar 用总收益。</p>
<div id="stats"></div>
<p id="tear"></p>
<h2>3. 关键事件案例</h2>
<p><b>看什么：</b>每个事件窗口 = 高点前 63 个交易日到低点后 126 个交易日。曲线在窗口起点归 1；灰带是高点到低点。热力图跟随上方的组合选择。2022 年和 2025 年的事件在看过的数据里。</p>
<div id="cases"></div>
<p>方案（plan.md 第 9、16 节）、代码（backtest.py）和结果表在同一个研究文件夹；中文报告见 report.md。</p>
</main>"""


class Root:
    """Stands in for G50's STUDY path: data/<primary>/{positions.npz, hold.json} of this backtest."""

    def __init__(self, parts=()):
        self.parts = parts

    def __truediv__(self, name):
        parts = (*self.parts, name)
        if len(parts) < 3:
            return Root(parts)
        _, primary, file = parts
        return (OUT if file == "hold.json" else DATA / "backtest") / primary / file


def page() -> None:
    import page as g50  # G50's page builder, pointed at this study's tables

    config = configuration()
    assert "trend" in config, "G50's page.main reads the trend tables"
    build.BOOKS, build.NAME = BOOKS, NAMES
    build.SERIES = BOOKS + ["spy", "equal_weight"]
    build.PRIMARY_NAME = {p: LABEL[p] for p in config}
    g50.HERE, g50.STUDY, g50.OUT, g50.BODY = OUT, Root(), OUT / "deliverable.html", BODY
    for old, new in (
        ("sized_logistic", "g49_logistic"),
        ("sized_hgb", "g49_hgb"),
        ("startsWith('sized')", "startsWith('g49')"),
        ("G49 报告里最好的门控 ", "主门控 "),
    ):
        assert old in g50.JS, old
        g50.JS = g50.JS.replace(old, new)
    base_payload = g50.primary_payload

    def payload(primary, order, events):
        out = base_payload(primary, order, events)
        seen = pd.read_csv(OUT / primary / "stats_seen.csv")
        out["stats"] = (
            "<h3>训练段 2006–2021</h3>"
            + out["stats"]
            + "<h3>2022-01 到 2025-09（看过的数据）</h3>"
            + g50.stats_table(seen)
        )
        return out

    g50.primary_payload = payload
    g50.main(g50.OUT)
    title = "G49 交付包（回测，不是持仓，不是建议）"
    text = g50.OUT.read_text(encoding="utf-8")
    assert title in text
    g50.OUT.write_text(text.replace(title, "G52 组合回测（回测，不是持仓，不是建议）"), encoding="utf-8")


if __name__ == "__main__":
    {"run": run, "page": page}[sys.argv[1]]()
