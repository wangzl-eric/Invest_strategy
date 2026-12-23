"""The short table of a report page and the whole one behind it (G284, 2026-12-23)."""

import pytest

from knowledge.shared.table_fold import fold, short

TABLE = (
    '<div class="wrap"><table><thead><tr><th>书</th><th>夏普</th><th>t</th></tr></thead>'
    '<tbody><tr class="main"><td>甲</td><td>0.50</td><td>1.9</td></tr></tbody></table></div>'
)


def test_short_keeps_the_columns_asked_and_the_whole_table_behind_a_fold():
    out = short(TABLE, [0, 1])
    first, rest = out.split("<details>")
    assert "0.50" in first and "1.9" not in first and "<th>t</th>" not in first
    assert '<tr class="main"><td>甲</td><td>0.50</td></tr>' in first
    assert first.endswith("</div>")
    assert TABLE in rest and rest.endswith("</details>")


def test_the_caption_and_the_note_are_said_once():
    page = f'<p class="cap">表 1</p>{TABLE}<p class="note">怎么看</p>'
    out = short(page, [0, 1])
    assert out.count("表 1") == out.count("怎么看") == 1
    assert out.endswith(f"{TABLE}</details>")


def test_a_table_that_cannot_be_cut_safely_is_refused():
    with pytest.raises(ValueError):
        short(
            TABLE.replace("<td>0.50</td><td>1.9</td>", '<td colspan="2">没有</td>'),
            [0, 1],
        )
    with pytest.raises(ValueError):
        short(TABLE.replace("<td>1.9</td>", ""), [0, 2])
    with pytest.raises(ValueError):
        short("<p>没有表</p>", [0])


def test_fold_names_what_is_inside():
    assert (
        fold("<table></table>", "表 9")
        == "<details><summary>表 9</summary><table></table></details>"
    )
