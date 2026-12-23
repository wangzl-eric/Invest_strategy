"""Notation table and its page check (G158)."""

import pytest

from knowledge.shared import book_chart as bc
from knowledge.shared import notation as nt

STEEP = (
    "<p>斜率 $s_t = y^{10}_t - y^{2}_t$，腿：</p>"
    r"$$r^{\text{陡}}_t = \frac{r^2_t}{D_2} - \frac{r^{10}_t}{D_{10}}\quad\text{（每 1 单位 DV01 做多 2 年）}$$"
    r"<p>按 $0.10/\hat\sigma_{63}$ 缩放。</p>"
)

ROWS = [
    ("s_t", "s 下标 t", "第 t 天的斜率", "百分点", "0.15"),
    ("y^n_t", "y 上标 n 下标 t", "n 年期收益率", "%", "1.87"),
    ("r^n_t", "r 上标 n", "n 年期腿的日超额收益", "小数", "0.0004"),
    (r"r^{\text{陡}}_t", "r 陡", "陡峭化腿的日收益", "小数", "0.001"),
    ("D(n,y)", "D", "久期", "年", "D_2 = 1.96"),
    (r"\hat\sigma_{63}", "sigma hat", "63 天波动估计", "年化", "0.08"),
]


def page(body: str) -> str:
    return "<html><script>var x='$a_b$';</script><body>" + body + "</body></html>"


def test_table_has_the_five_columns_and_wraps_symbols():
    html = nt.notation_table(ROWS[:1], delim=("$", "$"))
    assert '<section class="notation">' in html and "<h3>符号说明</h3>" in html
    for col in nt.COLUMNS:
        assert f"<th>{col}</th>" in html
    assert "<td>$s_t$</td>" in html
    assert r"<td>\(s_t\)</td>" in nt.notation_table(ROWS[:1])
    with pytest.raises(ValueError):
        nt.notation_table([("s_t", "s", "斜率")])
    with pytest.raises(ValueError):
        nt.notation_table([("s_t", "", "", "", "")])


def test_pages_without_math_pass():
    assert nt.problems(page("<p>没有公式，只花了 $50 and $60。</p>")) is None
    assert nt.problems(page("<p>平均收益 5%</p>")) is None


def test_math_without_a_table_is_refused():
    why = nt.problems(page(STEEP))
    assert why and "notation table" in why


def test_symbols_are_read_whole_and_scripts_skipped():
    assert nt.scripted_symbols(r"y^n_{t-1} - y^{3m}_{t-1}") == {"y"}
    assert nt.scripted_symbols(r"0.10/\hat\sigma_{63}") == {r"\hat\sigma"}
    assert nt.scripted_symbols(r"\hat{\sigma}_{63}") == {r"\hat\sigma"}
    assert nt.scripted_symbols(r"\sum_{i} w_i \frac{a}{b}") == {"w"}
    assert nt.labels(r"r^{\text{陡}}_t \quad \text{（每 1 单位 DV01）} s=\text{DGS10}") == {
        "陡",
        "DGS10",
    }


def test_every_symbol_must_be_in_the_table():
    full = page(STEEP + nt.notation_table(ROWS, delim=("$", "$")))
    assert nt.problems(full) is None
    short = page(
        STEEP
        + nt.notation_table(
            [r for r in ROWS if r[0] != r"\hat\sigma_{63}"], delim=("$", "$")
        )
    )
    assert nt.problems(short) == r"symbols missing from the notation table: \hat\sigma"
    no_label = page(
        STEEP
        + nt.notation_table([r for r in ROWS if "陡" not in r[0]], delim=("$", "$"))
    )
    assert "陡" in nt.problems(no_label)


def test_book_chart_check_runs_the_notation_check(tmp_path):
    bad = tmp_path / "bad.html"
    bad.write_text(page(STEEP), encoding="utf-8")
    good = tmp_path / "good.html"
    good.write_text(
        page(STEEP + nt.notation_table(ROWS, delim=("$", "$"))), encoding="utf-8"
    )
    assert bc.check([str(good)]) == 0
    assert bc.check([str(bad)]) == 1


def test_r_squared_alone_is_not_page_math():
    assert nt.problems(page("<p>回归的 $R^2$ 是 0.12。</p>")) is None


def test_the_example_column_goes_when_no_row_has_one_and_phones_get_blocks():
    bare = [(s, r, m, u, x) for (s, r, m, u, _), x in zip(ROWS[:2], ("", "—"))]
    html = nt.notation_table(bare)
    assert "<th>单位</th>" in html and "例子（真实数据）</th>" not in html
    assert html.count("<td>") == 8 and "—" not in html.split("<table>")[1]
    one = nt.notation_table([bare[0], ROWS[1]])  # one example is enough to keep it
    assert "<th>例子（真实数据）</th>" in one and one.count("<td>") == 10
    assert nt.PHONE_CSS in html and nt.PHONE_CSS.count("{") == nt.PHONE_CSS.count("}")
