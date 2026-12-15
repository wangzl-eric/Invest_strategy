"""knowledge.shared.book_chart (G139): numbers, rebasing, holdings, the check, page size."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from knowledge.shared import book_chart as bc

ROOT = Path(__file__).resolve().parents[2]
D = pd.to_datetime(["2020-01-03", "2020-01-10", "2020-01-17", "2020-01-24"])


def growth():
    # Worked by hand: +10%, +10%, -10% a week.
    return pd.DataFrame(
        {"a": [1.0, 1.1, 1.21, 1.089], "b": [1.0, 1.0, 1.0, 1.0]}, index=D
    )


def specs(keys=("a", "b")):
    return {k: bc.BookSpec(f"示例账{k}", "测试用", "#123456", main=(k == "a")) for k in keys}


def example_module():
    path = ROOT / "docs/examples/build_book_chart_example.py"
    spec = importlib.util.spec_from_file_location("book_chart_example", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_drawdown_from_running_peak():
    g = pd.Series([1.0, 1.1, 0.99, 1.21, 1.089])
    assert bc.drawdown(g).round(12).tolist() == [0.0, 0.0, -0.1, 0.0, -0.1]


def test_start_index_takes_the_last_point_strictly_before():
    assert bc.start_index(D, "2020-01-15") == 1  # 01-10 is the last point before 01-15
    assert (
        bc.start_index(D, "2020-01-10") == 0
    )  # a point on the start date is not before it
    assert bc.start_index(D, "2019-01-01") == 0
    assert bc.start_index(D, "2021-01-01") == 3


def test_rebase_known_answer():
    # Start 2020-01-15: restart from 1.1 on 01-10, so 1.21 -> 1.1 and 1.089 -> 0.99.
    r = bc.rebase(growth(), "2020-01-15")
    assert list(r.index) == list(D[1:])
    assert np.allclose(r["a"], [1.0, 1.1, 0.99])
    assert np.allclose(bc.drawdown(r["a"]), [0.0, 0.0, -0.1])


def test_stats_known_answer():
    s = bc.stats(bc.rebase(growth(), "2020-01-15")).loc["a"]
    years = 14 / 365.25
    assert s["total"] == pytest.approx(-0.01)
    assert s["cagr"] == pytest.approx(0.99 ** (1 / years) - 1)
    assert s["max_dd"] == pytest.approx(-0.1)
    assert s["worst_month"] == pytest.approx(-0.01)  # one month, 01-10 to 01-24
    assert s["vol"] == pytest.approx(np.std([0.1, -0.1], ddof=1) * np.sqrt(2 / years))


def test_to_growth_and_weekly_sample():
    days = pd.bdate_range("2020-01-06", "2020-01-17")  # two full weeks
    r = pd.DataFrame({"a": 0.01}, index=days)
    g = bc.to_growth(r)
    assert g.iloc[0, 0] == 1.0 and g.index[0] == pd.Timestamp("2020-01-03")
    w = bc.sample(g)
    assert list(w.index) == list(
        pd.to_datetime(["2020-01-03", "2020-01-10", "2020-01-17"])
    )
    assert w.iloc[-1, 0] == pytest.approx(1.01**10)


def test_holdings_sum_per_date_and_both_views_agree():
    mod = example_module()
    returns, holdings, sleeves, cash = mod.synthetic("2019-01-01", "2019-12-31")
    data = bc.payload(
        returns,
        mod.SPECS,
        holdings=holdings,
        holdings_book="main",
        sleeves=sleeves,
        cash=cash,
    )
    h = data["holdings"]
    by_sleeve = np.sum([layer["y"] for layer in h["layers"]], axis=0)
    by_ticker = np.sum([t["y"] for t in h["tickers"]], axis=0)
    weekly = holdings.reindex(pd.DatetimeIndex(data["dates"]), method="ffill").fillna(0)
    assert len(h["tickers"]) == 30
    assert np.allclose(
        by_sleeve, by_ticker, atol=1e-2
    )  # 按类别 and 按基金 carry the same totals
    assert np.allclose(by_sleeve, h["net"], atol=1e-2)
    assert np.allclose(h["net"], weekly.sum(axis=1), rtol=1e-4)
    assert np.allclose(h["gross"], weekly.abs().sum(axis=1), rtol=1e-4)
    assert {layer["name"] for layer in h["layers"]} >= {
        "股票",
        "利率债",
        "其他",
    }  # XYZ* are unmapped
    assert {t["sleeve"] for t in h["tickers"] if t["name"].startswith("XYZ")} == {"其他"}
    assert all(len(t.split("、")) <= 5 for t in h["top"])


def test_ticker_colours_are_shades_of_their_sleeve():
    base = bc.SLEEVES["equity"][1]
    shades = [bc.shade(base, n, 8) for n in range(8)]
    assert len(set(shades)) == 8
    assert bc.shade(base, 0, 1) == base
    rgb = [tuple(int(c[k : k + 2], 16) for k in (1, 3, 5)) for c in shades]
    assert all(
        r[2] >= r[0] for r in rgb
    )  # stays blue: hue kept, only lighter or darker


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_browser_numbers_match_python():
    g = growth()
    cash = pd.Series([1.0, 1.001, 1.002, 1.003], index=D)
    script = (
        bc._CORE_JS + "const d=%s,y=%s,c=%s,i=BookChartCore.startIndex(d,'2020-01-15');"
        "console.log(JSON.stringify({i:i,g:BookChartCore.rebased(y,i),s:BookChartCore.stats(d,y,c,i)}));"
        % (
            json.dumps([x.strftime("%Y-%m-%d") for x in D]),
            json.dumps(g["a"].tolist()),
            json.dumps(cash.tolist()),
        )
    )
    out = json.loads(
        subprocess.run(
            ["node", "-e", script], capture_output=True, text=True, check=True
        ).stdout
    )
    py = bc.stats(
        bc.rebase(g, "2020-01-15"),
        cash=bc.rebase(cash.to_frame("c"), "2020-01-15")["c"],
    ).loc["a"]
    assert out["i"] == 1
    assert np.allclose(out["g"], [1.0, 1.1, 0.99])
    for key in ("total", "cagr", "vol", "max_dd", "calmar", "worst_month", "sharpe"):
        assert out["s"][key] == pytest.approx(py[key], rel=1e-9), key


def test_names_must_say_what_the_book_is():
    for bad in ("第一名", "候选主角", "B2", "base_book_v1", "主角"):
        with pytest.raises(ValueError):
            bc.BookSpec(bad, "说明", "#000")
    with pytest.raises(ValueError):
        bc.BookSpec("风险平价底仓", "", "#000")
    assert (
        bc.BookSpec("风险平价底仓", "说明", "#000", main=True).width
        > bc.BookSpec("60/40 股债", "说明", "#000").width
    )


def test_check_passes_the_module_and_refuses_a_bare_growth_chart(tmp_path):
    import plotly.graph_objects as go

    frag = bc.book_chart(
        growth(), specs(), kind="growth", marks=[("2020-01-15", "样本外 →")]
    )
    good = tmp_path / "good.html"
    good.write_text(
        "<html><script>Plotly.newPlot</script>" + frag + "</html>", encoding="utf-8"
    )
    fig = go.Figure(go.Scatter(x=D, y=[1, 1.1, 1.2, 1.3], name="主账"))
    fig.update_yaxes(title="1 元的增长")
    bare = tmp_path / "bare.html"
    bare.write_text(fig.to_html(include_plotlyjs=False), encoding="utf-8")
    other = tmp_path / "other.html"
    other.write_text(
        go.Figure(go.Bar(x=["a"], y=[1], name="成交量")).to_html(include_plotlyjs=False)
    )
    english = tmp_path / "english.html"
    fig.update_yaxes(title="Growth of $1")
    english.write_text(fig.to_html(include_plotlyjs=False))
    assert bc.MARKER in frag
    assert bc.check([str(good), str(other)]) == 0
    assert bc.check([str(bare)]) == 1
    assert bc.check([str(english)]) == 1
    assert bc.main(["check", str(good), str(bare)]) == 1


def test_twenty_year_weekly_page_is_small():
    mod = example_module()
    returns, holdings, sleeves, cash = mod.synthetic("2002-01-01", "2021-12-31")
    assert returns.shape[1] == 9 and holdings.shape[1] == 30
    frag = bc.book_chart(
        returns,
        mod.SPECS,
        holdings=holdings,
        holdings_book="main",
        sleeves=sleeves,
        cash=cash,
    )
    # The fragment without Plotly.js, which a page carries once (about 4.8 MB).
    assert len(frag.encode("utf-8")) < 2_000_000
