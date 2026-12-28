# 2026-12-21: created by researcher session spare-4 (G197).
"""Old figures beside the ones read inside the pysystemtrade sign-off: the table of signoff_reread.md and the dated box on both owner pages.

Reads saved results only. The boxes go in right after the page title; nothing else on a page changes. Both page builders call ``add``,
so a rebuild keeps the box.
Run: PYTHONPATH=. python knowledge/studies/2026-12-19_eda_commodity-trend-carry/signoff_note.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
MARK = re.compile(r'<section id="signoff-note".*?</section>', re.S)
WORD = {"stays": "不变", "changes": "变了", "smaller": "方向不变，幅度变小", "larger": "方向不变，幅度变大"}  # fmt: skip


def load(name: str) -> dict:
    return json.loads((HERE / "results" / f"{name}.json").read_text())


def eda(check: str) -> dict:
    """The recorded numbers of one check of eda.md section 2."""
    return next(c for c in json.loads((HERE / "eda_results.json").read_text()) if c["check"] == check)["numbers"]  # fmt: skip


def side(x: dict) -> tuple[bool, bool]:
    return x["value"] > 0, x["p"] <= 0.10


def rows() -> list[tuple]:
    """(study, English, Chinese, old, TC, trend alone, TC judged, trend judged)"""
    N, R, Q, P = load("signoff_reread"), load("rest"), load("less_exposure_formula")["first_window"], load("signoff_reread_posthoc")  # fmt: skip
    B = load("less_exposure")["books"]
    out = []

    def test(study, en, zh, old, tc, tr):
        f = lambda x: f"{x['value']:+.2f}%, t {x['t']:.1f}, p " + (  # noqa: E731
            f"{x['p']:.3f}" if x["p"] >= 0.001 else "&lt; 0.001"
        )
        j = lambda x: "stays" if side(x) == side(old) else "changes"  # noqa: E731
        out.append((study, en, zh, f(old), f(tc), f(tr) if tr else "–", j(tc), j(tr) if tr else ""))  # fmt: skip

    g, W = Q["G163_rule"]["TC_minus_LO"], ("full", "without_2008")
    test("G163", "TC − LO in down months, whole window", "股债下跌月，跟趋势减只做多，整段", g["full"]["down"], N["rule_TC"]["full"]["down"], N["rule_trend"]["full"]["down"])  # fmt: skip
    test("G163", "the same without 2008", "同上，去掉 2008 年", g["without_2008"]["down"], N["rule_TC"]["without_2008"]["down"], N["rule_trend"]["without_2008"]["down"])  # fmt: skip
    test("G163", "the same, to 2005 (old: recorded months 1994-08 to 2005-12)", "同上，只到 2005 年（原值按 1994-08 起的同样月份算）", P["recorded_gap_down_to_2005"]["TC"], N["rule_TC"]["to_2005"]["down"], N["rule_trend"]["to_2005"]["down"])  # fmt: skip
    test("G163", "TC − LO in all months", "所有月份，跟趋势减只做多", g["full"]["all"], N["rule_TC"]["full"]["all"], N["rule_trend"]["full"]["all"])  # fmt: skip

    def plain(study, en, zh, old, tc, tr, jt, jr=""):
        out.append((study, en, zh, old, tc, tr, jt, jr))

    s, a = N["stats"]["full"], R["arms_vs_lo"]
    lo = eda("d_whole_window")["LO"]
    v = (
        lambda x: f"{x['sharpe']:.2f} / {x['maxdd_pct']:.1f}% / {x['calmar']:.2f}"
    )  # noqa: E731
    plain("G163", "Sharpe / max drawdown / Calmar, TC", "夏普 / 最大回撤 / 卡玛，跟趋势", v(a["TC"]["stats"]), v(s["TC"]), v(s["trend"]), "smaller", "smaller")  # fmt: skip
    plain("G163", "the same, LO", "同上，只做多", v(lo), v(s["LO"]), "–", "stays")
    x = P["books_same_months"]["recorded"]
    plain("G163", "base-book proxy with TC (old: same months, 1995-02 to 2010-05)", "简化版底仓，商品跟趋势（原值按 1995-02 到 2010-05 同样月份算）", v(x["TC"]), v(N["books"]["TC"]), v(N["books"]["trend"]), "smaller", "smaller")  # fmt: skip
    plain("G163", "base-book proxy with LO (same months)", "简化版底仓，商品只做多（同样月份）", v(x["LO"]), v(N["books"]["LO"]), "–", "larger")  # fmt: skip
    e0, e1 = R["panels"]["episodes"], N["panels"]["episodes_pct"]
    for k, en, zh, jt, jr in (("1997-07..1998-12", "1997-07 to 1998-12, LO / arm", "1997-07 到 1998-12，只做多 / 跟趋势", "stays", "stays"),
                              ("2000-09..2002-09", "2000-09 to 2002-09, LO / arm", "2000-09 到 2002-09 股市熊市，只做多 / 跟趋势", "changes", "changes"),
                              ("2008-07..2008-12", "2008-07 to 2008-12, LO / arm", "2008 下半年，只做多 / 跟趋势", "smaller", "smaller")):  # fmt: skip
        o = next(y for q, y in e0.items() if q.startswith(k))
        plain("G163", en, zh, f"{o['LO_pct']:+.1f}% / {o['TC_pct']:+.1f}%", f"{e1[k]['LO']:+.1f}% / {e1[k]['TC']:+.1f}%", f"{e1[k]['LO']:+.1f}% / {e1[k]['trend']:+.1f}%", jt, jr)  # fmt: skip
    p0, p1 = R["panels"], N["panels"]
    q = lambda x: f"{x['beta']:+.2f} (t {x['t']:.1f})"  # noqa: E731
    plain("G163", "D's beta on SP500", "两者之差跟着标普 500 走多少", q(p0["P2_D_on_SP500_US10"]["SP500"]), q(p1["P2_D_on_SP500_US10"]["SP500"]), "–", "stays")  # fmt: skip
    plain("G163", "worst tenth of 60/40 months, D", "股债最差的一成月份，两者之差", f"{p0['P3_worst_decile']['mean_D_pct']:+.2f}%", f"{p1['P3_worst_decile']['D_pct']:+.2f}%", "–", "stays")  # fmt: skip
    st, s0 = N["eda_checks"]["equity_drawdown"], eda("risk_off_crash")
    plain("G163", "D a year, inside / outside `equity_drawdown`", "股市回撤超一成时 / 其他时候，两者之差每年", f"{s0['D_annualised_on_pct']:+.1f}% / {s0['D_annualised_off_pct']:+.1f}%", f"{st['D_on_pct_a_year']:+.1f}% / {st['D_off_pct_a_year']:+.1f}%", "–", "changes")  # fmt: skip

    A, Bv = Q["versions"]["A"], Q["versions"]["B"]
    nA, nB, tA, tB = N["versions"]["TC"]["A"], N["versions"]["TC"]["B"], N["versions"]["trend"]["A"], N["versions"]["trend"]["B"]  # fmt: skip
    for w, en, zh in (
        (W[0], "whole window", "整段"),
        (W[1], "without 2008", "去掉 2008 年"),
    ):
        test("G178", f"TC − beta-matched LO, down months, {en}", f"下跌月，比股债敏感度一样的替身多，{zh}", A[w]["down"], nA[w]["down"], tA[w]["down"])  # fmt: skip
        test("G178", f"TC − bills, down months, {en}", f"下跌月，比短期国债多，{zh}", Bv[w]["down"], nB[w]["down"], tB[w]["down"])  # fmt: skip
    for w, en, zh in (
        (W[0], "whole window", "整段"),
        (W[1], "without 2008", "去掉 2008 年"),
    ):
        test("G178", f"extra in down months against the beta match, {en}", f"下跌月的额外保护（和替身比），{zh}", A[w]["extra_in_down"], nA[w]["extra_in_down"], tA[w]["extra_in_down"])  # fmt: skip
    test("G178", "the same, to 2005", "同上，只到 2005 年", A["1994_2005"]["extra_in_down"], nA["to_2005"]["extra_in_down"], tA["to_2005"]["extra_in_down"])  # fmt: skip
    c = lambda x: f"{x['value']:+.2f}, t {x['t']:.1f}"  # noqa: E731
    plain("G178", "curvature against the beta match", "弯曲度（和替身比）", c(A["full"]["curvature"]), c(nA["full"]["curvature"]), c(tA["full"]["curvature"]), "changes", "changes")  # fmt: skip
    plain("G178", "size of the beta match, × LO", "替身要拿几份只做多", f"{A['full']['size']:+.2f}", f"{nA['full']['size']:+.2f}", f"{tA['full']['size']:+.2f}", "larger", "larger")  # fmt: skip
    m0 = Q["months_needed_one_sided_10pct"]["true_extra_0.282"]
    m1 = next(y for k, y in N["months_needed"].items() if k != "true_extra_0.5")
    plain("G178", "months to see the measured extra half the time / four times in five", "看清这点额外保护要多少个月（一半机会 / 八成机会）", f"{m0['half_the_time']['months']} / {m0['80pct']['months']}", f"{m1['half_the_time']['months']} / {m1['80pct']['months']}", "–", "larger")  # fmt: skip
    plain("G178", "book with bills / with the beta match, max drawdown", "简化版底仓换成国债 / 替身，最大回撤", f"{B['B']['full']['maxdd_pct']:.1f}% / {B['A']['full']['maxdd_pct']:.1f}%", f"{N['books']['bills']['maxdd_pct']:.1f}% / {N['books']['A']['maxdd_pct']:.1f}%", "–", "larger")  # fmt: skip
    return out


def md() -> str:
    h = "| study | figure | recorded (daily, to 2011-05) | monthly to 2010-05, TC | monthly, trend alone | judged |\n|---|---|---|---|---|---|\n"
    j = lambda a, b: a if not b or a == b else f"TC {a}; trend {b}"  # noqa: E731
    return h + "\n".join(f"| {s} | {en} | {o} | {t} | {u} | {j(a, b)} |" for s, en, _, o, t, u, a, b in rows())  # fmt: skip


def table(study: str) -> str:
    j = (
        lambda a, b: WORD[a] if not b or a == b else f"跟趋势{WORD[a]}；只看趋势{WORD[b]}"
    )  # noqa: E731
    head = "".join(f"<th>{x}</th>" for x in ("数字", "原来（每天的价格，到 2011-05）", "按月重算：跟趋势（到 2010-05）", "按月重算：只看趋势", "判断"))  # fmt: skip
    body = "".join("<tr>" + "".join(f"<td>{x}</td>" for x in (zh, o, t, u, j(a, b))) + "</tr>" for s, _, zh, o, t, u, a, b in rows() if s == study)  # fmt: skip
    return f"<table><tr>{head}</tr>{body}</table>"


def box(study: str) -> str:
    N = load("signoff_reread")
    tr = [x["trend"]["gap_down_without_2008"]["p"] for x in N["sensitivity"].values()]
    over = sum(p > 0.10 for p in tr)
    now, was = {
        "G163": (
            """<li><b>事先定的那条线仍然过了，但只是刚过。</b>60/40 组合（六成股票、四成国债）亏钱的月份里，跟趋势每月比只做多多赚 1.09%；去掉 2008 年是 0.95%。（说法 2026-12-28 更正：原来写成“股债一起亏钱”，这里数的是组合亏钱的月份，77 个月里只有 22 个月股票和国债都跌；后一个数按含股息的股票和含票息的国债算，不是本页的期货。）如果其实没有差别，碰巧也能看到这么大的机会分别约 3% 和 6%。它也靠 1998 年：去掉那年的三个下跌月份，只剩 0.59%，碰巧的机会约 8%；两年都去掉，剩 0.39%，约 15%。</li>
<li><b>它不是对冲。</b>它赢在自己平时就赚钱，下跌的月份里没有看到额外的保护（见<a href="2026-12-20_IDEA-105_商品趋势加展期_复核.html">复核那一页</a>）。</li>
<li><b>放进底仓，好处大半不见了。</b>把只做多换成跟趋势，夏普从 1.16 到 1.17，最大回撤从 17.4% 到 15.3%。</li>""",
            f"""<p>只看趋势、不看展期时更勉强：去掉 2008 年，碰巧的机会是 9%；事先定好的六种参数里有 {over} 种超过 10%。展期信号是两个合约的价格比，核对数据时没有提到它，所以只看趋势是最稳妥的读法。</p>
<p>旧数，不再用：同样的月份里把只做多换成跟趋势，原来写的是夏普从 1.05 升到 1.30，最大回撤从 21.3% 收到 9.1%。2000–2002 年熊市里，原来写跟趋势赚 4.9%，重算是亏 6.0%，和只做多一样。</p>""",
        ),
        "G178": (
            """<li><b>商品跟着趋势做，不是对冲，只是平时赚得多；而且 2011 年以后也不赚了。</b>按月重算后，这个结论没有变。</li>
<li><b>赢在自己赚钱。</b>股债下跌的月份里，和一个股债敏感度一样的替身比，每月多赚 2.03%；和短期国债比，多赚 1.48%。</li>
<li><b>额外的保护还是看不清。</b>每月只有 +0.33%，比它平常的晃动还小。照这个大小，要 484 个月的数据才有一半机会看清，我们有 190 个月。</li>""",
            """<p>原来的三个数：比替身多 1.66%，比短期国债多 1.42%，额外保护 +0.28%，要 355 个月才有一半机会看清。</p>
<p>替身本身不稳：它要做空的“只做多”从 0.61 份变成 1.12 份，因为按月算，只做多跟着股债走得少了，跟趋势反着走得多了。光是去掉最后 12 个月，就已经到 0.90 份。</p>""",
        ),
    }[study]
    return f"""<section id="signoff-note" style="border:1px solid #e0c080;border-left:4px solid #b26a00;background:#fffaf0;padding:12px 16px;margin:16px 0;border-radius:6px;line-height:1.65">
<div style="font-weight:600;font-size:16px;margin-bottom:6px">现在怎么看（2026-12-21）</div>
<ul style="margin:6px 0">{now}
<li><b>为什么重算。</b>这份历史数据只核对过月度和周度的数，原来却用了每天的价格，所以按月重算了一遍。这张卡现在暂存。</li></ul>
<details><summary>改过什么：原来和重算的每个数字</summary>
{was}
<p>怎么重算：每个品种每个月只读一个月末价格，1993-01 到 2010-05，比原来少 12 个月。算法照旧，只把“天”换成“月”：波动看 12 个月，仓位缩放也看 12 个月。做法写在读数据之前。这是重读，不是新试验。</p>
{table(study)}
<p class='note'>怎么看：先比第二列和第三列，再看“只看趋势”那一列。t 是多赚的钱相当于平常晃动的几倍；p 是其实没有差别时，碰巧也能看到这么大的机会，10% 是事先定的线。“不变”的意思是正负号一样，而且在这条线的同一边。月度版本信号更慢、波动估得更粗，又少了一年多，所以 t 变小在预料之中，不等于原来的数字算错了。</p>
<p>不能重算的：按天计的数字（波动急升后的 10 天、做空天数占比、每日换手）、三次看未来收益的检验、2010-06 到 2011-05 这一段。这些说法仍然只靠每天的价格，不作依据。</p>
<p>框外的原文没有改动结论，只改了说法。完整记录见 <code>signoff_reread.md</code>。</p></details></section>"""


def add(page: str, study: str) -> str:
    """The page with the box right after its title, once."""
    page = MARK.sub("", page)
    return page.replace("</h1>", "</h1>" + box(study), 1)


def main() -> None:
    for name, study in (
        ("2026-12-19_IDEA-105_商品趋势加展期_数据探索.html", "G163"),
        ("2026-12-20_IDEA-105_商品趋势加展期_复核.html", "G178"),
    ):
        p = HERE / name
        old = p.read_text()
        new = add(old, study)
        assert MARK.sub("", new) == MARK.sub("", old), "only the box may change"
        p.write_text(new)
        print("wrote", p.name)
    p = HERE / "signoff_reread.md"
    if p.exists():
        a, b = "<!-- table:start -->", "<!-- table:end -->"
        t = p.read_text()
        p.write_text(t[: t.index(a)] + a + "\n" + md() + "\n" + t[t.index(b) :])
        print("wrote", p.name)
    else:
        print(md())


if __name__ == "__main__":
    main()
