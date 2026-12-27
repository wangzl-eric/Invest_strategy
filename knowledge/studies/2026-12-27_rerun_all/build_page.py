"""The Chinese page "every recorded backtest once more, with today's method" (G311, owner decision DX214).

    python knowledge/studies/2026-12-27_rerun_all/build_page.py                       # write the page from the files here
    python knowledge/studies/2026-12-27_rerun_all/build_page.py --extract --out DIR   # rows.json from a finished rerun-all

``--extract`` reads the result files of ``rerun-all`` under ``DIR`` (default ``data/rerun_all``) and the day each test
was recorded (the signal and experiment ledgers, opened read-only) and writes ``rows.json``. Of a test on licensed
exchange prices it keeps the name, the days and the outcome words, no number and no gate. ``--extract`` also keeps the
list of what the command left out (``summary.json``). The page is built from ``rows.json``, ``causes.yaml`` with
``counts.json`` (``load_causes.load()``), the Chinese card lines, the cards of ``IDEAS.md``, the conditional tests'
specs and the thresholds of the gate table. No test is run and nothing recorded changes. A sentence that no longer
holds stops the build.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

import yaml

from knowledge.shared import lessons as L

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
NAME = "2026-12-28_全部策略_按现在的方法重跑_复核.html"
TITLE = "以前存下的检验重算了一遍：结论变了没有"
BUILT = "2026-12-28"
WORDS = "alpha_research/research/words_zh.yaml"
CONFIG = "alpha_research/research/factory/factory_config.yaml"
CARDS = "knowledge/reports/IDEAS.md"
CONDITIONS = "alpha_research/research/conditions"
JUNE = ("611aceeb", "995752b0")  # one June 2026 review, saved twice
#: what ``rerun-all`` leaves out, by the words of ``summary.json``'s ``left_out``
LEFT_OUT = {
    "study": "a study run, not a formal review",
    "no_weights": "no saved target weights",
    "no_folder": "no saved run folder",
}

# ---------------------------------------------------------------- rows.json (--extract)


def outcome_word(column: Dict[str, Any]) -> str:
    """PASS / FAIL for a screen; for a formal review the gate's word, or FORCED when it was forced into the pool."""
    if column.get("verdict") == "FORCED":
        return "FORCED"
    return str(column.get("gate_verdict") or column.get("verdict"))


def row_of(result: Dict[str, Any], day: str) -> Dict[str, Any]:
    """What the page may say about one result. A test on licensed prices keeps words only."""
    columns = result["columns"]
    now = columns["now"]
    if now["status"] == "refused":
        today: Dict[str, Any] = {"status": "refused"}
    else:
        today = {"status": "pass" if now["gates_today"] == "all pass" else "fail"}
    cards = [c for c in result.get("idea") or [] if str(c).startswith("IDEA-")]
    row: Dict[str, Any] = {
        "test": result["test"],
        "kind": result["kind"],
        "card": cards[0] if cards else None,
        "date": day,
        "vendor": bool(result["vendor"]),
        "from_saved_data": columns["again"].get("reason") != "from raw data",
        "then": outcome_word(columns["recorded"]),
        "again": outcome_word(columns["again"]),
        "today": today,
        "outcome_differs": "now" in result["for_owner_why"],
    }
    if row["vendor"]:
        row["same_numbers"] = not result["differs_from_record"]
        return row
    if today["status"] == "fail":
        today["failed_gates"] = list(now["failed_gates"])
    row["data_to"] = (result.get("window") or {}).get("end") or result["clock"]
    row["rule_set_then"] = result["recorded_rule_set"]
    row["rule_set_now"] = now.get("rule_set")
    row["numbers_moved"] = len(result["differs_from_record"])
    if now.get("comparable") is False:
        row["comparable"] = False
    if result["kind"] == "condition":
        statistic = now["statistic"]
        row["primary"] = {
            "name": statistic["name"],
            "value": round(statistic["value"], 6),
        }
    row["sharpe"] = {
        key: (
            None
            if columns[key].get("net_sharpe") is None
            else round(columns[key]["net_sharpe"], 6)
        )
        for key in ("recorded", "again", "now")
    }
    row["drawdown"] = {
        key: (
            None
            if columns[key].get("max_drawdown_at_10_vol") is None
            else round(columns[key]["max_drawdown_at_10_vol"], 6)
        )
        for key in ("recorded", "again", "now")
    }
    return row


def recorded_days(shared: Path) -> Dict[str, str]:
    """test -> the day its record was written (UTC). The database is opened read-only."""
    db = str(shared / "ibkr_analytics.db").replace(" ", "%20")
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        days = {
            sig: str(day)[:10]
            for sig, day in con.execute(
                "select signal_id, created_at from signal_ledger where verdict in ('PASS', 'FAIL') order by id"
            )
        }
        days |= {
            run: str(day)[:10]
            for run, day in con.execute(
                "select run_id, created_at from experiment_ledger where run_id is not null"
            )
        }
    finally:
        con.close()
    return days


def extract(out: Path) -> Dict[str, Any]:
    shared = Path(os.environ.get("IBKR_SHARED_ROOT", str(ROOT)))
    days = recorded_days(shared)
    rows = []
    commits = set()
    for path in sorted(out.glob("*.json")):
        if path.name == "summary.json" or path.name.endswith(".explain.json"):
            continue
        result = json.loads(path.read_text(encoding="utf-8"))
        day = days.get(result["test"])
        if (
            day is None
        ):  # a review from before the experiment ledger: its own saved record
            saved = shared / "data/backtest_runs" / result["test"] / "review.json"
            text = saved.read_text(encoding="utf-8")
            day = text.split('"created_at": "', 1)[1][:10]
        rows.append(row_of(result, day))
        commits.add(result["code"]["commit"][:8])
    if not rows or len(commits) != 1:
        raise SystemExit(f"{out}: {len(rows)} results at {sorted(commits)}")
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    return {
        "schema": "rerun_rows/1",
        "run_commit": commits.pop(),
        "left_out": summary["left_out"],
        "rows": rows,
    }


# ---------------------------------------------------------------- the words

#: which test of its card this is, or, for a book without a card, its name
VARIANTS = {
    "tsmom_12_1_track_a": "过去 12 个月涨跌定方向",
    "ewmac_multi_track_a": "长短均线之差定方向",
    "breakout_multi_track_a": "突破前期高低点定方向",
    "cond_trend_gate_equity_rp": "给股票组合加趋势开关",
    "cc1feaca": "旧底仓的总评审：不加杠杆的一版",
    "d8cba4eb": "旧底仓的总评审：记进策略池的一版",
    "stock_bond_corr_regime_idea001": "按股债相关的正负分状态",
    "stock_bond_hmm_regime_idea001": "用统计模型分状态",
    "cond_sbcorr_gate_6040_bond_leg": "股债同涨同跌时去掉 60/40 里的债",
    "duration_carry_ts_idea049": "每只国债基金单独择时",
    "duration_carry_xs_idea049": "几只国债基金互相排名",
    "cond_vix_term_gate_equity_rp": "VIX 期限倒挂时股票组合转现金",
    "cond_rv_stress_gate_equity_rp": "近期波动很高时股票组合转现金",
    "cond_thresh_disp_gate_track_a_rp": "各市场离触发点差得很少时的开关",
    "cond_trend_gate_6040_equity_leg": "给 60/40 的股票部分加趋势开关",
    "cond_vol_blend_track_a_rp": "换一种波动估计来定仓位",
    "20d2ae78": "第二次总评审的记录",
    "611aceeb": "第一次总评审的存档之一",
    "995752b0": "同一次总评审的另一份存档",
    "dbc75d7c": "总评审",
}
NO_CARD = {
    "20d2ae78": "波动高时的行业 5 日反转",
    "611aceeb": "波动高时的行业 5 日反转",
    "995752b0": "波动高时的行业 5 日反转",
    "dbc75d7c": "行业轮动（行业动量加宏观倾斜）",
}
GATES = {
    "baselines": "比简单组合多赚",
    "fdr": "试多了打折后仍显著",
    "nonoverlap": "不重叠时段复算",
    "half_life": "预测力撑到下次调仓",
    "improves": "加开关确实变好",
    "dsr": "按试验次数打折的把握",
    "minbtl": "历史够不够长",
    "spanning_alpha": "扣掉基准和策略池还多赚",
    "cost_survival": "成本加倍还赚钱",
    "psr": "夏普大于零的把握",
    "kill: standalone_sharpe": "放弃线：自身夏普",
    "kill: cost_3x_sharpe": "放弃线：三倍成本",
    "kill: max_drawdown": "放弃线：最大回撤",
    "kill: is_oos_ratio": "放弃线：后段比前段",
}


def need(holds: bool, words: str) -> None:
    if not holds:
        raise SystemExit(f"a sentence on the page no longer holds: {words}")


def nm(x: float, k: int = 2) -> str:
    """A number with a true minus sign; zero carries no sign."""
    if round(x, k) == 0:
        x = 0.0
    return f"{x:.{k}f}".replace("-", "−")


def pct(x: float, k: int = 1) -> str:
    """A share such as a drawdown, in percent with a true minus sign."""
    return nm(100 * x, k) + "%"


def gap(x: float) -> str:
    """How far below: two decimals, three when two would hide it."""
    return f"{abs(x):.{3 if abs(x) < 0.01 else 2}f}"


def two(how: str, means: str) -> str:
    return (
        f"<p class='note'><b>怎么看：</b>{how}</p>"
        f"<p class='note'><b>说明什么：</b>{means}</p>"
    )


def _loader():
    """``load_causes.py``, which stands beside this file (the folder's name is no module name)."""
    spec = importlib.util.spec_from_file_location(
        "g311_causes", HERE / "load_causes.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Page:
    """The committed files the page is built from, and the sentences made of them."""

    def __init__(self, folder: Path = HERE, root: Path = ROOT) -> None:
        loader = _loader()
        self.causes = loader.load(folder)
        self.num = self.causes["page_numbers"]
        self.counts = self.causes["counts"]
        data = json.loads((folder / "rows.json").read_text(encoding="utf-8"))
        self.rows: List[Dict[str, Any]] = data["rows"]
        self.by = {r["test"]: r for r in self.rows}
        self.left_out = {
            k: sum(words in line for line in data["left_out"])
            for k, words in LEFT_OUT.items()
        }
        need(
            sum(self.left_out.values()) == len(data["left_out"]),
            "every entry left out is of a known kind",
        )
        self.card_text = (root / CARDS).read_text(encoding="utf-8")
        self.root = root
        self.cards = L.card_names(root)
        words = yaml.safe_load((root / WORDS).read_text(encoding="utf-8"))
        self.words = {k: v["word"] for k, v in words["test"].items()}
        self.config = yaml.safe_load((root / CONFIG).read_text(encoding="utf-8"))
        licensed = {r["test"] for r in self.rows if r["vendor"]}
        need(licensed == loader.VENDOR, "licensed tests")
        need(
            data["run_commit"] == self.causes["run"]["commit"],
            "rows and causes of one run",
        )

    # -------------------------------------------------- names and outcomes

    def name(self, test: str) -> str:
        card = self.by[test]["card"]
        return self.cards[card] if card else NO_CARD[test]

    def title(self, test: str) -> str:
        r = self.by[test]
        tags = [L.card_link(r["card"]) if r["card"] else "没有卡号"]
        if r["kind"] == "condition":
            tags.append("加开关检验")
        if test in VARIANTS:
            tags.append(VARIANTS[test])
        return f"<span class='t'>{L.esc(self.name(test))}</span><span class='ex'>{' · '.join(tags)}</span>"

    def short(self, test: str) -> str:
        """The name in a sentence."""
        r = self.by[test]
        inside = "，".join(x for x in (r["card"], VARIANTS.get(test)) if x)
        return f"“{self.name(test)}”（{inside}）"

    def today(self, r: Dict[str, Any]) -> str:
        status = r["today"]["status"]
        if status == "refused":
            return "<span class='out bad'>检验之前就会被拦下</span>"
        if status == "pass":
            return f"<span class='out good'>{self.words['PASS']}</span>"
        gates = r["today"].get("failed_gates")
        said = ""
        if gates:
            said = f"<span class='ex'>卡在：{'、'.join(GATES[g] for g in gates)}</span>"
        return f"<span class='out bad'>{self.words['FAIL']}</span>{said}"

    def then(self, r: Dict[str, Any]) -> str:
        return self.words[r["then"]]

    # -------------------------------------------------- one line per row

    def why(self, test: str) -> str:
        r, n = self.by[test], self.num
        if test == "currency_carry_xs_idea067":
            need(r["today"]["status"] == "pass", "IDEA-067 passes today's gates")
            closed = self.card_line("IDEA-067", "closed")
            need(
                closed.startswith("2026-12-23")
                and "counted as a FAIL" in closed
                and "written in the spec before the run did not pass" in closed,
                "IDEA-067 is closed as a FAIL on the condition written beforehand",
            )
            return "只是筛选的几关达标。卡片已在 2026-12-23 关闭，按不通过算：" "检验前另外写好的一个条件没有达到。"
        if r["vendor"]:
            return ""
        s = r["sharpe"]
        if test == "duration_carry_ts_idea049":
            a, dd = n[test], r["drawdown"]
            need(
                abs(s["now"] - s["recorded"]) < 0.05
                and dd["now"] < dd["recorded"] - 0.02,
                "IDEA-049: much the same Sharpe, a deeper drawdown",
            )
            return (
                f"今天要求对几种简单组合合起来算一次超额收益，它的 t 是 {a['t']:.3f}，线是 {a['line']:.3f}，"
                f"差 {a['short_by']:.3f}。当时的规则只要求逐个比赢。夏普差不多，但同样波动下最大回撤从 "
                f"{pct(dd['recorded'], 0)} 深到 {pct(dd['now'], 0)}。"
            )
        if test == "momentum_after_gain_xs_idea070":
            a = n[test]
            need(
                self.card_line("IDEA-070", "pool pick").startswith("2026-12-23"),
                "IDEA-070 is the owner's pool pick of 12-23",
            )
            return (
                "今天要求和几种简单组合、不带开关的自己放在一起比，"
                f"多出来的部分 t 只有 {a['t']:.2f}，线是 {a['line']:.3f}；当时存下来的数也只有 "
                f"{a['record_t']:.2f}，只是那时不看这一条。你 12 月 23 日把它列为可以进策略池，这一页不改变那个决定。"
            )
        if test == "rebalance_flow_6040_idea006":
            need(
                s["recorded"] < 0 < s["now"] < n[test]["gross"]
                and r["today"]["status"] == "fail",
                "IDEA-006: only the cost charge changed, still not met",
            )
            return (
                f"{nm(s['recorded'])} 到 {nm(s['now'])} 全部来自成本：今天按每只基金实测的成本扣，比当时统一的假设低。"
                f"信号没有变，扣成本前是 {n[test]['gross']:.2f}。仍不达标。"
            )
        if test == "credit_equity_wedge_idea017":
            return (
                f"有 {n[test]['empty_days']} 天三个打分都是零、账是空的。" "今天的规则要求这种情况先声明开关，不声明就不让检验。"
            )
        if test == "oil_beta_diffusion_idea055":
            return (
                f"有 {n[test]['empty_days']} 天打分全部并列为零、账是空的，同样会被拦下。"
                f"另有 {r['numbers_moved']} 个次要数字在很靠后的小数位上不同（换了计算库）。"
            )
        if test == "dbc75d7c":
            a = n[test]
            return (
                f"当时因为最大回撤超过固定的 {nm(a['old_limit'], 0)}% 判放弃。今天只做多的账还要比基准多跌 "
                f"{a['allowed']} 个点以上才算：它 {nm(a['drawdown'], 1)}%，基准 {nm(a['benchmark_drawdown'], 1)}%。"
                f"放弃线不再触发，仍差 {len(r['today']['failed_gates'])} 关。重算的数字略变，是物价数据改晚了公布日。"
            )
        if test == "611aceeb":
            steps = n[test]["steps"]
            line = self.config["gates"]["kill_thresholds"]["standalone_sharpe_min"]
            a = n[test]
            need(
                abs(a["before_history_was"]) < 0.1 and steps[1] < -0.9,
                "the added years earn next to nothing",
            )
            return (
                f"放弃线是评审以后才加的，当时记的 {nm(s['recorded'])} 本来就低于放弃线 {line}。"
                f"重算的 {nm(s['again'])} 不是策略变好。最大的一步是多算了 {a['history_was']} 年以前的 "
                f"{a['history_was'] - a['history_from']} 年：那些年它差不多不赚不亏（夏普约 {nm(a['before_history_was'])}），"
                f"{a['history_was']} 年以后还是 {nm(steps[1])}，平均下来就没那么差"
                f"（{nm(steps[1], 3)} 到 {nm(steps[2], 3)}）。其余三步：改在下一个开盘成交，到 {nm(steps[4], 3)}；"
                f"整股加小额不交易，到 {nm(steps[5], 3)}；加上那条已取消的最短持有规则，到 {nm(steps[6], 3)}。"
                "怎么算都不达标。"
            )
        if test == "995752b0":
            return "和“第一次总评审的存档之一”是同一次评审存了两份，原因相同。"
        if test == "20d2ae78":
            a = n[test]
            return (
                "重算里用了一条曾经用过、现在已经取消的最短持有规则：每年换手从 "
                f"{a['turnover_before']} 倍降到 {a['turnover_after']} 倍，成本少了，夏普从 {nm(s['recorded'])} "
                f"到 {nm(s['again'])}。不是策略变好；按今天的规则还是 {nm(s['now'])}。"
            )
        if test == "issuance_mix_xs_idea005":
            return (
                f"美联储周报里的国债持有量，现在有节日的周晚一个交易日才用（{n[test]['weeks']} 周）。数值没改，"
                f"夏普 {nm(s['recorded'], 3)} 到 {nm(s['again'], 3)}。"
            )
        if test == "reserve_drain_idea016":
            return (
                f"银行准备金数据，现在有节日的周晚一个交易日才用（{n[test]['weeks']} 周）。数值没改，"
                f"夏普前后都是 {nm(s['again'], 3)}。"
            )
        if test == "bab_equity_xs_idea008":
            return f"换了计算库，{r['numbers_moved']} 个次要数字在很靠后的小数位上不同；夏普没变。"
        need(
            not r["numbers_moved"] and not r["outcome_differs"],
            f"{test} moved and has no line",
        )
        return ""

    # -------------------------------------------------- the sections

    def card_line(self, card: str, field: str) -> str:
        """The words after ``*field:*`` on a card of ``IDEAS.md``, or nothing."""
        block = re.search(
            rf"(?ms)^#{{2,4}} {card}\b.*?(?=^#{{2,4}} [^\n]*IDEA-\d|\Z)", self.card_text
        )
        line = block and re.search(
            rf"(?m)^\*{re.escape(field)}:\* (.*)$", block.group()
        )
        return line.group(1) if line else ""

    def facts(self) -> Dict[str, Any]:
        rows = self.rows
        met = [r for r in rows if r["then"] == "PASS"]
        lost = [r["test"] for r in met if r["today"]["status"] != "pass"]
        return {
            "n": len(rows),
            "kinds": Counter(r["kind"] for r in rows),
            "again_differs": [r["test"] for r in rows if r["again"] != r["then"]],
            "met": [r["test"] for r in met],
            "lost": lost,
            "gained": [
                r["test"]
                for r in rows
                if r["then"] != "PASS" and r["today"]["status"] == "pass"
            ],
            "differs": [r["test"] for r in rows if r["outcome_differs"]],
        }

    def answer(self) -> str:
        f = self.facts()
        k = f["kinds"]
        need(
            sorted(f["again_differs"]) == ["611aceeb", "995752b0"],
            "only the June review differs",
        )
        june = self.by["611aceeb"]
        need(
            june["then"] == "REVISE" and june["again"] == "KILL",
            "it was revise, is now",
        )
        need(not f["gained"], "no test that was not met is met today")
        need(
            sorted(f["lost"])
            == ["duration_carry_ts_idea049", "momentum_after_gain_xs_idea070"],
            "the two that were met and are not",
        )
        need(
            all(
                self.by[t]["today"]["failed_gates"] == ["baselines"] for t in f["lost"]
            ),
            "both stop at the simple portfolios",
        )
        screens_lost = [t for t in f["differs"] if self.by[t]["kind"] != "review"]
        reviews = len(f["differs"]) - len(screens_lost)
        saved_twice = int(set(JUNE) <= set(f["differs"]))
        return (
            "<ol class='answer'>"
            f"<li>能重算的 {f['n']} 条存档检验全部重算了一遍（另有 {sum(self.left_out.values())} 条没有算，见最后一节）。"
            f"按当时的规则算，{f['n'] - len(f['again_differs'])} 条结论和记录一样；"
            f"另外 {len(f['again_differs'])} 条是 {june['date']} 同一次总评审存的两份，当时写“{self.words['REVISE']}”，"
            f"现在判“{self.words['KILL']}”（放弃线是后来才加的）。</li>"
            f"<li>当时不达标的，按今天的规则变成达标的有 {len(f['gained'])} 条。</li>"
            f"<li>当时达标的 {len(f['met'])} 条里，今天不达标的有 {len(f['lost'])} 条："
            f"{'和'.join(self.short(t) for t in f['lost'])}。两条都只卡在“{GATES['baselines']}”这一关。</li>"
            "<li>这不是新的检验，旧记录一个字没改。变了的行要不要再测由你决定，再测算一次新的试验。</li></ol>"
            f"<p class='note'>按今天的规则，结果和记录不一样的一共 {len(f['differs'])} 条，"
            f"其实是 {len(f['differs']) - saved_twice} 次检验（6 月那次评审存了两份）：第一张表里 {len(screens_lost)} 条，"
            f"总评审记录里 {reviews} 条，都排在最前面。</p>"
            "<p class='note'>直接看：<a href='#why'>数字为什么变</a> · <a href='#gates'>卡在哪一关</a> · "
            "<a href='#method'>对我们的做法说明什么</a></p>"
            f"<p class='note'>{k['screen']} 次筛选检验、{k['condition']} 次加开关检验、{k['review']} 条总评审记录。"
            "筛选检验看一个信号值不值得继续做；加开关检验看给现成组合加一个开关有没有用；"
            "总评审是进策略池之前的完整回测。“关”是检验事先写好的一条条线，全部达到才算达标。</p>"
            "<p class='note'>几个会反复出现的词：ETF 是在交易所像股票一样买卖的基金；VIX 是市场预期波动大小的指数；"
            "t 是一笔收益相对它自己波动大小的打分，越大越不像碰巧。</p>"
        )

    def order(self, kinds: tuple) -> List[str]:
        """Changed outcomes first, then moved numbers, then the rest; inside each by the day recorded."""

        def key(r):
            group = 0 if r["outcome_differs"] else 1 if r.get("numbers_moved", 0) else 2
            return group, r["date"], r["test"]

        return [
            r["test"] for r in sorted(self.rows, key=key) if r["kind"] in kinds
        ]  # fmt: skip

    def numbers(self, test: str) -> str:
        """The Sharpe of the three columns, the drawdown under it, and what cannot be compared."""
        r = self.by[test]
        three = ("recorded", "again", "now")
        said = " / ".join(
            "没有算" if r["sharpe"][k] is None else nm(r["sharpe"][k]) for k in three
        )
        fall = " / ".join(
            "没有算" if r["drawdown"][k] is None else pct(r["drawdown"][k]) for k in three
        )
        said += f"<span class='ex'>10% 波动下最大回撤：<br>{fall}</span>"
        if r.get("comparable") is False:
            why = "多了一条已取消的规则"
            if test in JUNE:
                why = "时段不同，还多了一条已取消的规则"
            said += f"<span class='ex'>“重算”这个数和另外两个不能直接比（{why}）。</span>"
        return said

    def table(self, kinds: tuple) -> str:
        head = ("策略", "记录日期", "夏普：当时 / 重算 / 今天规则", "当时结论", "按今天的规则", "为什么有变化")
        widths = ("21%", "9%", "17%", "9%", "16%", "28%")
        body = []
        for test in self.order(kinds):
            r = self.by[test]
            if r["vendor"]:
                sharpe = "<span class='ex'>数字只能在你电脑上看</span>"
            else:
                sharpe = self.numbers(test)
            then = self.then(r)
            if r["again"] != r["then"]:
                then += f"<span class='ex'>重算：{self.words[r['again']]}</span>"
            cells = (
                self.title(test),
                r["date"],
                sharpe,
                then,
                self.today(r),
                self.why(test),
            )
            tds = "".join(
                f"<td data-h='{h}'>{c}</td>" if i else f"<td class='who'>{c}</td>"
                for i, (h, c) in enumerate(zip(head, cells))
            )
            mark = " class='moved'" if r["outcome_differs"] else ""
            body.append(f"<tr{mark}>{tds}</tr>")
        ths = "".join(f"<th style='width:{w}'>{h}</th>" for h, w in zip(head, widths))
        return (
            f"<div class='wide'><table class='stack'><thead><tr>{ths}</tr></thead>"
            f"<tbody>{''.join(body)}</tbody></table></div>"
        )

    def tables(self) -> str:
        short = self.counts["etfs_held_short_not_a_gate"]["screen_and_condition"]
        saved = [r for r in self.rows if r["from_saved_data"]]
        sets = {
            (r["kind"] == "review", r["rule_set_now"])
            for r in self.rows
            if not r["vendor"] and r["rule_set_now"]
        }
        need(sets == {(False, 4), (True, 5)}, "today's rule sets")
        short_screens = self.counts["etfs_held_short_not_a_gate"]["screen"]
        need(
            short_screens["with_an_etf_short"] == short["with_an_etf_short"],
            "only screens hold an ETF short",
        )
        need(
            {r["test"] for r in self.rows if r.get("comparable") is False}
            == {"20d2ae78", *JUNE},
            "the three rows that cannot be compared",
        )
        return (
            "<p><b>三个夏普是怎么来的。</b>“当时”是记录里写的数。“重算”是按当时的规则，用今天的代码和数据从原始数据"
            f"再算一遍（{len(saved)} 条当时约定只跑一次的，从当时存下的数据起算）。“今天规则”是按现在的规则，"
            "只用这次检验当时存下的数据和信号来算，不读今天的数据；它不是结论。三列里只有“重算”读了今天的数据。</p>"
            "<p class='note'>只有 6 月那次评审三个数的时段不同：“重算”从 1999 年算起，另外两个从 2012 年算起。"
            "6 月那次评审做得早，“重算”里用的引擎和放弃线都是后来才有的。</p>"
            "<p class='note'>夏普是每担一份波动、比现金多赚多少；夏普都先扣掉现金利息，也扣过成本。只有 6 月那次评审例外："
            "当时没有存现金利率和开盘价，“当时”和“今天规则”两个数没有扣现金利息，“今天规则”的成交价也是近似的。"
            "夏普下面一行是同一本账缩放到 10% 波动以后，从高点跌得最深的一次，三个数顺序一样。"
            "用的是每次检验自己记的那个夏普，"
            "没有调到 10% 波动：它是收益除以波动，整本账放大或缩小，这个比值基本不变。"
            "不比高低，因为每一行只看同一次检验按三种算法的结果，不拿一个策略比另一个。"
            "“今天规则”这个数和“当时”不同，常常只是算账方式不同（差得很小就不交易、按每只基金实测的成本、现金利息按交易日计），"
            "不能读成策略变好或变差。橙色竖线标出的是换了说法的行。</p>"
            f"<p class='note'>筛选检验里有 {short_screens['with_an_etf_short']} 次的账包含卖空 ETF 的一边。"
            "今天新写的检验只买不卖空，所以这些想法要再测，得先改写成只买的账；表里仍按记录下来的账算。</p>"
            f"<h3>筛选检验和加开关检验</h3>{self.table(('screen', 'condition'))}"
            f"<h3>总评审记录</h3>{self.table(('review',))}"
        )

    def why_moved(self) -> str:
        n, by = self.num, self.by
        kinds = Counter(c["kind"] for c in self.causes["causes"])
        need(kinds == Counter(data_date=3, code=3, rounding=2), "eight moved, by cause")
        came = sum(map(len, self.causes["came_back"].values()))
        total = len(self.rows)
        need(came + sum(kinds.values()) == total, "every test has its place")
        cpi, mix, res = (
            by[t]["sharpe"]
            for t in ("dbc75d7c", "issuance_mix_xs_idea005", "reserve_drain_idea016")
        )
        a, june = n["20d2ae78"], n["611aceeb"]
        early, first = by["20d2ae78"]["sharpe"], by["611aceeb"]["sharpe"]
        need(round(june["steps"][0], 3) == round(first["recorded"], 3), "first step")
        need(round(june["steps"][-1], 3) == round(first["again"], 3), "last step")
        labels = (
            "记录里的数",
            "换成今天的价格和 VIX",
            f"检验时段从 {june['history_was']} 年起改成从 {june['history_from']} 年起"
            f"（多 {june['history_was'] - june['history_from']} 年）",
            "按超过现金的部分算",
            "成交改在下一个开盘",
            "只买卖整股，差得很小就不交易",
            "加上那条已取消的最短持有规则（得到“重算”的数）",
        )
        steps = "".join(
            f"<tr><td>{w}</td><td class='n'>{nm(x, 3)}</td></tr>"
            for w, x in zip(labels, june["steps"])
        )
        return (
            f"<p>{total} 条里 {came} 条的每个数字都和记录一样。另外 {total - came} 条查到了原因，做法是把旧的那一处放回去再算。</p>"
            f"<h3>数据现在算作更晚才公布（{kinds['data_date']} 条）</h3>"
            "<p>这几个序列没有一个数值被修订过，只是“哪一天能用”往后挪了。物价指数（CPI）晚 "
            f"{n['dbc75d7c']['days_later_min']} 到 {n['dbc75d7c']['days_later_max']} 天：行业轮动那条评审有 "
            f"{n['dbc75d7c']['month_ends']} 个月末的仓位变了，夏普 {nm(cpi['recorded'], 4)} 到 {nm(cpi['again'], 4)}。"
            f"美联储周报的两组数在有节日的周晚一个交易日：国债持有量 {n['issuance_mix_xs_idea005']['weeks']} 周"
            f"（夏普 {nm(mix['recorded'], 3)} 到 {nm(mix['again'], 3)}），银行准备金 {n['reserve_drain_idea016']['weeks']} 周"
            f"（夏普前后都是 {nm(res['again'], 3)}）。结论都没变。</p>"
            f"<h3>回测的代码改过（{kinds['code']} 条）</h3>"
            "<p><b>行业 5 日反转的第二次评审：</b>评审做完以后，引擎里加过一条最短持有规则，现在已经取消。"
            f"引擎后来把它归进了这条评审记的那一版规则，所以“重算”里有它：每年换手从 {a['turnover_before']} 倍降到 {a['turnover_after']} 倍，"
            f"成本少了一半左右，夏普从 {nm(early['recorded'], 3)} 到 {nm(early['again'], 3)}。信号和持仓目标没有变，"
            f"不是策略变好；按今天的规则是 {nm(early['now'], 3)}。结论没变。</p>"
            "<p><b>同一个策略 6 月的第一次评审（存了两份）：</b>当时的引擎比今天少很多东西。一步一步换，夏普这样走：</p>"
            f"<table class='steps'><tbody>{steps}</tbody></table>"
            f"<p>按今天的规则、用当时存下的数据算是 {nm(first['now'], 3)}，和记录差不多。哪种算法都不达标。"
            f"{june['targets']} 个周目标里有 {june['targets_unexplained']} 个解释不了：当时的 VIX 没有存下来。</p>"
            f"<h3>换了计算库，末位舍入（{kinds['rounding']} 条）</h3>"
            "<p>换到新版 Python 和新电脑芯片以后，打分在很靠后的小数位上不一样，本来并列的就可能不再并列。"
            f"按油价挑国家那条有 {by['oil_beta_diffusion_idea055']['numbers_moved']} 个次要数字不同，低风险股票那条有 "
            f"{by['bab_equity_xs_idea008']['numbers_moved']} 个；夏普和结论都没变。具体是哪个库造成的，没有分开查。</p>"
        )

    def stops(self) -> str:
        screen, cond, review = (
            self.counts[k] for k in ("screen", "condition", "review")
        )

        def bars(part: Dict[str, Any]) -> str:
            judged = part["counted_by_gate"]
            return "".join(
                f"<div class='bar'><span>{GATES[g]}</span><span class='track'>"
                f"<i style='width:{100 * v / judged:.0f}%'></i></span><span class='n'>{v} / {judged}</span></div>"
                for g, v in part["fail_each_gate"].items()
            )

        rf = review["fail_each_gate"]
        need(
            rf["dsr"] == rf["minbtl"] == review["judged"], "two gates fail every review"
        )
        licensed = screen["licensed_data_tests"]
        need(
            screen["counted_by_gate"] == screen["judged"] - licensed
            and cond["counted_by_gate"] == cond["judged"],
            "licensed tests stay out of the counts by gate",
        )
        need(next(iter(screen["fail_each_gate"])) == "baselines", "the widest gate")
        refused = len(screen["refused_before_the_test"])
        return (
            f"<p class='cap'>筛选检验（图里数 {screen['counted_by_gate']} 次，另有 {refused} 次检验前就会拦下）</p>"
            f"<p class='note'>用交易所授权数据的 {licensed} 次筛选不计在这张图里。</p>{bars(screen)}"
            f"<p class='cap'>加开关检验（{cond['judged']} 次）</p>{bars(cond)}"
            + two(
                "横条越长，没达到这一关的检验越多；右边是“没达到的次数 / 评了几次”。一次检验可以同时卡好几关。",
                f"筛选里卡得最多的是“{GATES['baselines']}”，加开关检验里是“{GATES['fdr']}”。"
                f"只差一关的筛选有 {screen['fail_exactly_one']} 次，差的都是“{GATES['baselines']}”。",
            )
            + f"<p>总评审的 {review['judged']} 条记录另算："
            f"“{GATES['dsr']}”和“{GATES['minbtl']}”{review['judged']} 条都没达到，"
            f"“{GATES['spanning_alpha']}”{rf['spanning_alpha']} 条没达到。</p>"
            f"<details><summary>每一关是什么意思</summary>{self.glossary()}</details>"
        )

    def improves(self) -> str:
        """What "the gate adds something" asks, by each conditional test's own primary measure."""
        tests = [r for r in self.rows if r["kind"] == "condition"]
        for r in tests:
            spec = self.root / CONDITIONS / r["test"] / "condition.yaml"
            metric = yaml.safe_load(spec.read_text(encoding="utf-8"))["primary_metric"]
            need(metric == r["primary"]["name"], f"{r['test']}: its primary measure")
        by_month = [r for r in tests if r["primary"]["name"] == "crisis_month_mean"]
        by_sharpe = [r for r in tests if r["primary"]["name"] == "sharpe"]
        missed = [r for r in tests if "improves" in r["today"].get("failed_gates", [])]
        need(
            len(by_month) + len(by_sharpe) == len(tests)
            and sorted(r["test"] for r in missed)
            == sorted(r["test"] for r in by_sharpe)
            and all(r["primary"]["value"] < 0 for r in missed),
            "the gate is missed by the tests judged on Sharpe, and only by them",
        )
        said = "，".join(
            f"{r['card']} 低 {gap(r['primary']['value'])}"
            for r in sorted(missed, key=lambda r: r["card"])
        )
        return (
            f"加了开关以后，事先选定的那个指标要比不加时好。{len(tests)} 次里有 {len(by_month)} 次看最差那些月份的平均收益，"
            f"{len(by_sharpe)} 次看夏普；没达到的正是看夏普的这 {len(missed)} 次（{said}）。"
        )

    def glossary(self) -> str:
        c = self.config
        gate, kill = c["gates"]["candidate_to_paper"], c["gates"]["kill_thresholds"]
        rules = c["gate_rules"]["screen"]["sets"][c["gate_rules"]["screen"]["current"]]
        p_max = c["quick_screen"]["bh_adjusted_p_max"]
        said = {
            "baselines": "和几种不用动脑的拿法（平均拿、按波动拿、追过去的涨幅）放在一起算，要多出它们解释不了的一块。"
            f"多出部分的 t（这点收益相对它自己波动大小的打分）至少 {rules['time_series_spanning_min_tstat']}。"
            "这是对单个品种择时的检验；给几个品种排名的检验要逐个比赢，带开关的还要合起来算一次。",
            "fdr": "同一类想法试得越多，门槛越高。打折以后的 p 值（假如其实没有预测力，出现这么好成绩的机会）" f"不超过 {p_max}。",
            "nonoverlap": f"只用互不重叠的时段再算一次，t 至少 {rules['nonoverlap_tstat_min']}。",
            "half_life": "预测力减到一半要的天数，不能短于两次调仓的间隔。",
            "improves": self.improves(),
            "dsr": "试过很多版本以后挑出最好的，夏普会偏高；按版本数打折以后还要有足够把握大于零。",
            "minbtl": "试的次数这么多，历史至少要多长，好成绩才不能用碰巧解释。",
            "spanning_alpha": "用基准和策略池里已有的账去解释它，还要剩下明显的超额收益"
            f"（t 至少 {gate['spanning_alpha_min_tstat']}）。",
            "cost_survival": f"成本乘 {gate['cost_multiplier_survival']:.0f} 以后夏普仍大于零。",
            "psr": f"夏普大于零的把握至少 {100 * gate['min_psr']:.0f}%。",
            "放弃线": f"碰到任何一条就放弃：自身夏普低于 {kill['standalone_sharpe_min']}；成本乘 3 以后夏普小于 "
            f"{kill['cost_3x_sharpe_min']:.0f}；最大回撤超过 {nm(100 * kill['max_drawdown_limit'], 0)}%"
            f"（只做多的账还要比基准多跌 {self.num['dbc75d7c']['allowed']} 个点以上）；"
            f"后段夏普不到前段的 {kill['is_oos_sharpe_ratio_min']} 倍。",
        }
        rows = "".join(f"<p><b>{GATES.get(k, k)}：</b>{v}</p>" for k, v in said.items())
        return rows

    def lessons(self) -> str:
        screen = self.counts["screen"]
        fails = screen["fail_each_gate"]
        dated = [c for c in self.causes["causes"] if c["kind"] == "data_date"]
        june = self.num["611aceeb"]
        saved = sum(r["from_saved_data"] for r in self.rows)
        need(
            not any(self.by[c["test"]]["from_saved_data"] for c in dated),
            "the re-dated tests ran from raw data",
        )
        return (
            "<ol class='answer'>"
            f"<li>和简单拿法比，是卡住最多的一关：{screen['counted_by_gate']} 次里 {fails['baselines']} 次没达到"
            f"（“试多了打折后仍显著”是 {fails['fdr']} 次）。当时达标、今天不达标的两条，也都只卡在这一关。</li>"
            "<li>这次看到的数据变化，主要是“哪一天能用”："
            f"{len(self.rows) - saved} 条从原始数据重算的检验里有 {len(dated)} 条因此数字变了，涉及的 "
            f"{self.num['lessons']['series_redated']} 个序列数值没有改过，结论也没变。"
            f"另外 {saved} 条从当时存下的数据起算，这里看不出来。</li>"
            "<li>当时没把用到的数据全存下来，以后就说不清：6 月那次评审没存 VIX、开盘价和现金利率，"
            f"{june['targets']} 个周目标里有 {june['targets_unexplained']} 个到现在解释不了。</li></ol>"
        )

    def again(self) -> str:
        saved, left = sum(r["from_saved_data"] for r in self.rows), self.left_out
        return (
            "<p>方法以后再改，在仓库根目录、存着数据的这台电脑上跑这一条命令就行。每条检验存一个结果文件，"
            "中断了接着跑；账本、记录和结论一个字都不写。</p>"
            "<pre>PYTHONPATH=. python -m alpha_research.research_pack rerun-all</pre>"
            "<p><b>这条命令没有管的：</b></p><ul>"
            f"<li>账本和存档里还有 {sum(left.values())} 条没有重算：{left['study']} 条是研究里另外搭的账"
            "（底仓阶梯、组合搭法的比较），做法和正式评审不同，是下一步的事；"
            f"{left['no_weights']} 条是 2026 年 6 月行业轮动的早期评审，没有存下目标仓位；"
            f"{left['no_folder']} 条评审没有存档文件夹。</li>"
            "<li>只看过数据、没有做成检验的想法，和写好了从来没跑的检验。</li>"
            f"<li>{saved} 条当时约定只跑一次的检验从存下的数据起算，数据改了公布日在这里看不出来。</li>"
            f"<li>6 月那次评审的 {self.num['611aceeb']['targets_unexplained']} 个周目标：缺当时的数据，补不回来。</li></ul>"
        )

    def html(self) -> str:
        last = max(r["data_to"] for r in self.rows if not r["vendor"])
        others = max(
            r["data_to"]
            for r in self.rows
            if not r["vendor"] and r["test"] not in ("611aceeb", "995752b0")
        )
        body = (
            f"<h1>{TITLE}</h1>"
            f"<p class='note'>{BUILT} 重算并做页。每条检验停在它当时用到的日期：最晚 {others}，"
            f"只有 6 月那次评审用到 {last}。没有做新的检验，没有改任何记录。</p>"
            f"<h2>一、先说结论</h2>{self.answer()}"
            f"<h2>二、每一条检验</h2>{self.tables()}"
            f"<h2 id='why'>三、数字为什么变</h2>{self.why_moved()}"
            f"<h2 id='gates'>四、按今天的规则，卡在哪一关最多</h2>{self.stops()}"
            f"<h2 id='method'>五、这对我们的做法说明什么</h2>{self.lessons()}"
            f"<h2>六、以后怎么再跑一遍</h2>{self.again()}"
        )
        return L.document(TITLE, body, CSS)


CSS = """
html{overflow-y:scroll}
body{max-width:1240px;overflow-wrap:break-word}
p,li{max-width:62em}
.one{font-size:18px;font-weight:650}
.answer{padding-left:22px;font-size:17px} .answer li{margin:10px 0}
.cap{font-weight:650;margin:22px 0 4px}
table.stack{table-layout:fixed} td .ex{overflow-wrap:break-word}
tr.moved td.who{box-shadow:inset 4px 0 0 #f47230;padding-left:10px}
.out{font-weight:650} .good{color:#17703f} .bad{color:#ad2f27}
table.steps{max-width:40em} td.n{text-align:right;white-space:nowrap;padding-right:0;width:6em}
.bar{display:grid;grid-template-columns:12em minmax(0,1fr) 4.5em;column-gap:10px;align-items:center;max-width:52em;margin:5px 0;font-size:14.5px}
.track{display:block;background:#eef2f6;height:14px} .track i{display:block;height:14px;background:#257de0}
.bar .n{text-align:right;white-space:nowrap}
pre{background:#eef2f6;padding:12px 14px;font-size:13.5px;white-space:pre-wrap;word-break:break-all}
details{border-bottom:1px solid #d5dce3} summary{cursor:pointer;padding:12px 0;font-weight:650}
summary:focus-visible{outline:3px solid #1553a8}
@media(max-width:700px){
 .answer{font-size:16px} .bar{grid-template-columns:8.5em minmax(0,1fr) 3.8em;font-size:13.5px}
 table.stack td:empty{display:none!important}
 tr.moved{box-shadow:inset 4px 0 0 #f47230} tr.moved td{padding-left:10px!important} tr.moved td.who{box-shadow:none}
}
"""


def build(folder: Path = HERE, root: Path = ROOT) -> str:
    return Page(folder, root).html()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--extract",
        action="store_true",
        help="write rows.json from a finished rerun-all",
    )
    ap.add_argument("--out", type=Path, default=Path("data/rerun_all"))
    args = ap.parse_args()
    if args.extract:
        data = extract(args.out)
        (HERE / "rows.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
    text = build()
    (HERE / NAME).write_text(text, encoding="utf-8")
    print(HERE / NAME, len(text) // 1024, "KB")


if __name__ == "__main__":
    main()
