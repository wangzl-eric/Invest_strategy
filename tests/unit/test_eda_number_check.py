"""Unit tests for knowledge.shared.eda.number_check (G245, 2026-12-22). A made-up page checks the code only."""

from knowledge.shared.eda import number_check as nc
from knowledge.shared.eda.number_check import C, F, K

PAGE = """<html><body>
<section id="lead-note"><p>主管说 777。</p></section>
<div class="box"><p><b>尾巴：</b>去掉 50 天，峰度从 48 降到 7.0（表 3.2）。</p><ul><li>2020 年 3 月 19–23 日跌了 -29.3%。</li></ul></div>
<h2 id="s1">1. 产品</h2>
<p class='cap'>表 1.1　基本情况</p><table><tr><td>ANGL</td><td>4.40 年</td></tr><tr><td>FALN</td><td>4.38 年</td></tr></table>
<p class='how'><b>怎么看：</b>x</p><p class='means'><b>说明什么：</b>久期约 4.4 年，BAA10Y 在 1998–99 年和 2015–16 年宽了 +1.15（图 5.1、表 5.5，第 7 节）。</p>
<p class='cap'>图 4.1　贝塔</p><div></div><p class='how'><b>怎么看：</b>x</p><p class='means'><b>说明什么：</b>36 个月窗口里 0.55–0.59，2008Q4 是 83.6。</p>
<h2 id="s7">7. 旧页</h2>
<p class='cap'>表 7.1　旧</p><table></table><p class='how'>x</p><p class='means'><b>说明什么：</b>旧页的 123 不查。</p>
<h2 id="s8">8. 学到了什么</h2><table><tbody><tr><td>1</td><td>NBER 宣布时五次里 5 次已过最宽（+1、−8 个月）。</td><td>表 5.1</td></tr></tbody></table>
</body></html>"""

DATA = {
    "s3": {
        "k": {"all": 48.47, "ex": 6.99},
        "days": 50,
        "dd": [{"index": "ANGL", "x": -0.293}],
    },
    "s5": {
        "rise": 1.148,
        "nt": [{"peak": "1980-01", "v": 1}, {"peak": "1981-07", "v": -8}],
        "n": 5,
    },
    "s4": {"lo": 0.552, "hi": 0.594},
}

CLAIMS = {
    "top 1": [K("50", "s3.days"), K("48", "s3.k.all"), K("7.0", "s3.k.ex")],
    "top 2": [K("-29.3%", "s3.dd[ANGL].x", 100)],
    "表 1.1": [
        F(
            "4.4",
            "average duration",
            lambda d, h: (nc.first_number(nc.cell(h, "表 1.1", "ANGL", 1)) + 4.38) / 2,
        ),
        K("+1.15", "s5.rise"),
    ],
    "图 4.1": [
        C("36", "window"),
        K("0.55", "s4.lo"),
        K("0.59", "s4.hi"),
        C("83.6", "made-up"),
    ],
    "finding 1": [
        K("5", "s5.n"),
        K("+1", "s5.nt[peak=1980-01].v"),
        K("−8", "s5.nt[1].v"),
    ],
}


def test_lines_cover_top_box_reading_lines_and_findings_but_not_the_lead_box_or_section_7():
    got = nc.lines(PAGE)
    assert list(got) == ["top 1", "top 2", "表 1.1", "图 4.1", "finding 1"]
    assert "777" not in " ".join(got.values()) and "123" not in " ".join(got.values())


def test_tokens_leave_out_dates_years_months_references_and_ids():
    assert nc.tokens(
        "2020 年 3 月 19–23 日跌了 -29.3%，2008Q4 和 2023-12 是 0.90（表 3.2、表 3.7）"
    ) == ["-29.3%", "0.90"]
    assert nc.tokens("BAA10Y 在 1998–99 年和 2015–16 年宽了 +1.15，IDEA-110 第 7 节") == [
        "+1.15"
    ]
    assert nc.tokens("过去 12 个月，k = −1，1,947 天") == ["12", "−1", "1,947"]


def test_compare_rounds_as_printed_with_sign_percent_and_commas():
    assert nc.compare("48", 48.47) and not nc.compare("49", 48.47)
    assert nc.compare("−9.3%", -0.0931, 100) and nc.compare("+0.11", 0.1149)
    assert nc.compare("1,947", 1947) and nc.compare("7.0", 6.99)
    assert not nc.compare("−1.3", -1.244) and not nc.compare("1", float("nan"))


def test_a_page_whose_numbers_all_have_their_keys_passes():
    assert nc.run(PAGE, CLAIMS, DATA) == []
    assert nc.main(PAGE, CLAIMS, DATA) == 0


def test_a_wrong_number_a_number_without_key_a_stale_entry_and_a_bad_key_all_fail():
    page = PAGE.replace("降到 7.0", "降到 7.5").replace("0.55–0.59", "0.55–0.59，后来 0.24")
    claims = dict(CLAIMS)
    claims["top 2"] = [K("-29.3%", "s3.dd[FALN].x", 100)]
    claims["finding 1"] = CLAIMS["finding 1"] + [K("3", "s5.n")]
    claims["表 9.9"] = []
    bad = nc.run(page, claims, DATA)
    assert any(b.startswith("top 1: entry '7.0'") for b in bad)
    assert any(b == "top 1: 7.5 has no key" for b in bad)
    assert any(b == "图 4.1: 0.24 has no key" for b in bad)
    assert any(
        b.startswith("top 2: -29.3% -> s3.dd[FALN].x does not resolve") for b in bad
    )
    assert any(b.startswith("finding 1: entry '3'") for b in bad)
    assert any(b == "表 9.9: no such line on the page" for b in bad)
    assert nc.main(page, claims, DATA) == 1


def test_a_value_that_rounds_to_another_number_fails():
    data = {**DATA, "s4": {"lo": 0.552, "hi": 0.61}}
    assert nc.run(PAGE, CLAIMS, data) == ["图 4.1: prints 0.59, s4.hi gives 0.61"]
