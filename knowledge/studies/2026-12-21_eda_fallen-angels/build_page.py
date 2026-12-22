"""SUPERSEDED 2026-12-22 (G245): kept as the record of how the card's sections were built; do not run.

Its page, fallen_angels.html, became 2026-12-22_IDEA-110_高收益信用与堕落天使_数据探索.html, and its sections sit word for word in
section 7 there, carried over by build_exploration_page.py. Running this file would write a second page into the folder
(one report per card, DX173), so main() refuses.

IDEA-110 EDA owner page (G225): fallen_angels.html, Chinese, the card's one report (DX173).

Reads the saved results only: results/monthly.csv, results/fits.json, eda_results.json, p7_looks.json; the one
daily read is the growth figure (book_chart), from 2018-01 so that no daily return of ANGL before 2015 or FALN before
2018 is shown (the sign-off's use limit), HYBB from 2021-01 (its zero-volume days of 2020). Writes results/panels.json.
The lead's box (section#lead-note) is carried over word for word if the page already has one.

    PYTHONPATH=. python knowledge/studies/2026-12-21_eda_fallen-angels/build_page.py
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from knowledge.shared.book_chart import BookSpec, book_chart, books_table, plotly_script
from knowledge.shared.eda.stats import mean_nw, ols_hac

HERE = Path(__file__).resolve().parent
R = HERE / "results"
OUT = HERE / "fallen_angels.html"

K_DESC = "描述性检验 · 2026-12-22 运行 · 月度数据到 2025-09-30"
K_LOOK = "记录的 P7 看数 · 2026-12-22 约 08:00 SGT 各记录一次 · 只读训练期到 2021-12-31 · 信号账本第 92–94 行"
K_FIT = "残差回归 · 只用 2012-05 到 2021-12 拟合一次，之后原样沿用 · 2026-12-22"
K_LIT = "文献 · 2026-12-21 对过原文"
K_VER = "数据核验 · 2026-12-21 验证 WARN、六只无 FAIL · 所有者 2026-12-22 约 07:53 SGT 口头签收（主管转达）"
STATUS = {"holds": "成立", "refuted": "被否定", "undecided": "未定"}
CN = {
    "seller_on_record": "谁被迫卖：文献里有名有姓",
    "wave_drawdown": "压力：降级潮那几个月 ANGL 比对照跌得多",
    "wave_v_shape": "痕迹：残差先跌后涨（V 形）",
    "steady_or_wave": "收益：降级潮之后两年残差更高",
    "bb_tilt_rival": "对手解释：偏 BB 本身（对 HYBB）",
    "duration_part": "失效：利率上升（久期更长）",
    "fed_buyer": "失效：美联储接盘",
    "deep_recession": "失效：股市熊市里的违约",
    "old_angels": "失效：老的堕落天使稀释效果",
    "cost_and_liquidity": "实施：成交量够不够",
}


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    sys.modules[name] = m
    s.loader.exec_module(m)
    return m


def pct(x, k=2):
    return "—" if x is None or not np.isfinite(x) else f"{x * 100:.{k}f}%"


def num(x, k=2):
    return "—" if x is None or not np.isfinite(x) else f"{x:.{k}f}"


def tbl(head, rows, label, how, means, kind):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return (
        f"<p class='cap'>{label}</p><p class='kind'>{kind}</p><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody>"
        f"</table><p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>"
    )


def fig_html(fig, label, how, means, kind, height=380):
    fig.update_layout(
        template="plotly_white",
        font=dict(family="PingFang SC, sans-serif", size=12),
        margin=dict(l=60, r=20, t=40, b=40),
        height=height,
        legend=dict(orientation="h", y=1.1),
    )
    div = fig.to_html(
        full_html=False, include_plotlyjs=False, config={"displaylogo": False}
    )
    return (
        f"<p class='cap'>{label}</p><p class='kind'>{kind}</p>{div}"
        f"<p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>"
    )


def panels(m: pd.DataFrame, fits: dict) -> dict:
    """P2 (fit read to 2025-09 beside the train fit), P3 tails, P4 by period, P8 correlations; monthly."""
    p = {}
    cols = ["HYG", "LQD", "IEF"]
    d = m[["x_ANGL"] + [f"x_{c}" for c in cols]].dropna()
    d = d[d.index <= pd.Period("2025-09", "M")]
    X = np.column_stack([np.ones(len(d)), d[[f"x_{c}" for c in cols]].to_numpy()])
    fit = ols_hac(d["x_ANGL"].to_numpy(), X, lags=3)
    p["P2_full"] = {
        n: [float(b), float(b / s)]
        for n, b, s in zip(["alpha"] + cols, fit["beta"], fit["se"])
    }
    mm = m[
        (m.index >= pd.Period("2012-05", "M")) & (m.index <= pd.Period("2025-09", "M"))
    ]
    tr = mm[mm.index <= pd.Period("2021-12", "M")]
    k = float(tr["x_ANGL"].std() / tr["x_HYG"].std())
    hyg_v = k * mm["x_HYG"]
    spy = mm["x_SPY"]
    worst = spy <= spy.quantile(0.10)

    def tails(x):
        g = (1 + x).cumprod()
        dd = float((g / g.cummax() - 1).min())
        b = np.polyfit(spy[worst], x[worst], 1)[0]
        return {
            "vol": float(x.std() * np.sqrt(12)),
            "worst": float(x.min()),
            "worst_m": str(x.idxmin()),
            "mdd": dd,
            "beta_spy_worst10": float(b),
            "mean_a": float(x.mean() * 12),
        }

    p["P3"] = {
        "ANGL": tails(mm["x_ANGL"]),
        "HYG_same_vol": tails(hyg_v),
        "HYG": tails(mm["x_HYG"]),
        "k": k,
    }
    periods = [
        ("2012-05", "2015-12"),
        ("2016-01", "2017-12"),
        ("2018-01", "2019-12"),
        ("2020-01", "2021-12"),
        ("2022-01", "2025-09"),
    ]
    alpha = fits["ANGL"]["coef"]["alpha"]
    p["P4"] = []
    for a, b in periods:
        s = mm[(mm.index >= pd.Period(a, "M")) & (mm.index <= pd.Period(b, "M"))]
        e = mean_nw(s["e_ANGL"], lags=3)
        bc = mean_nw(s["e_ANGL"] + alpha, lags=3)
        r = mean_nw(s["x_ANGL"] - s["x_HYG"], lags=3)
        p["P4"].append(
            {
                "from": a,
                "to": b,
                "n": len(s),
                "resid_a": e["mean"] * 12,
                "resid_t": e["t"],
                "beyond_a": bc["mean"] * 12,
                "beyond_t": bc["t"],
                "raw_a": r["mean"] * 12,
                "raw_t": r["t"],
            }
        )
    sleeve = mm[["x_LQD", "x_HYG", "x_EMB"]].mean(axis=1)
    bi = np.polyfit(tr["x_IEF"], tr["x_HYG"], 1)[0]
    hedged = mm["x_HYG"] - bi * mm["x_IEF"]
    e = mm["e_ANGL"]
    p["P8"] = {
        "SPY": e.corr(mm["x_SPY"]),
        "LQD": e.corr(mm["x_LQD"]),
        "IEF": e.corr(mm["x_IEF"]),
        "sleeve": e.corr(sleeve),
        "HYG_hedged_IEF": e.corr(hedged),
        "wave": e.corr(mm["wave"]),
    }
    p["train_vs_after"] = {}
    for a, b in (("2012-05", "2021-12"), ("2022-01", "2025-09")):
        s = mm[(mm.index >= pd.Period(a, "M")) & (mm.index <= pd.Period(b, "M"))]
        p["train_vs_after"][f"{a}_{b}"] = {
            "raw_a": float((s["x_ANGL"] - s["x_HYG"]).mean() * 12),
            "raw_t": mean_nw(s["x_ANGL"] - s["x_HYG"], lags=3)["t"],
            "same_vol_a": float((s["x_ANGL"] - k * s["x_HYG"]).mean() * 12),
            "same_vol_t": mean_nw(s["x_ANGL"] - k * s["x_HYG"], lags=3)["t"],
            "resid_a": float(s["e_ANGL"].mean() * 12),
            "resid_t": mean_nw(s["e_ANGL"], lags=3)["t"],
            "beyond_a": float((s["e_ANGL"] + alpha).mean() * 12),
            "beyond_t": mean_nw(s["e_ANGL"] + alpha, lags=3)["t"],
            "n": len(s),
        }
    y22 = mm[
        (mm.index >= pd.Period("2022-01", "M"))
        & (mm.index <= pd.Period("2022-12", "M"))
    ]
    p["y2022"] = {
        "resid_sum": float(y22["e_ANGL"].sum()),
        "beyond_sum": float((y22["e_ANGL"] + alpha).sum()),
    }
    return p


def growth_fragment():
    from knowledge.shared.eda.data import load_cash, load_etf_panel

    pnl = load_etf_panel(["ANGL", "FALN", "HYBB", "HYG"], start="2018-01-01")
    r = pnl["ret"].loc["2018-01-02":"2025-09-30"]
    cash = load_cash(r.index)
    m, _ = _load("idea110_state", HERE / "state.py").read()
    tr = m[
        (m.index >= pd.Period("2012-05", "M")) & (m.index <= pd.Period("2021-12", "M"))
    ]
    k = float(tr["x_ANGL"].std() / tr["x_HYG"].std())
    books = pd.DataFrame(
        {
            "angl": r["ANGL"],
            "faln": r["FALN"],
            "hyg": cash + k * (r["HYG"] - cash),
            "hybb": r["HYBB"].where(r.index >= "2021-01-04"),
        }
    )
    specs = {
        "angl": BookSpec(
            "M-203 持有 ANGL（堕落天使高收益债）",
            "只持 ANGL，不交易",
            "#1f5fbf",
            main=True,
            holds="ANGL",
            differs="本卡要放进信用仓位的基金",
        ),
        "faln": BookSpec(
            "M-204 持有 FALN（iShares 堕落天使）",
            "只持 FALN，不交易",
            "#7aa6e0",
            holds="FALN",
            differs="同 M-203，换发行人",
        ),
        "hyg": BookSpec(
            "M-205 持有 HYG，调到 ANGL 的波动",
            f"HYG 超额收益乘 {k:.2f}（2012-05 到 2021-12 算一次）",
            "#8c8c8c",
            dash="dash",
            holds="HYG 与国库券",
            differs="底仓现在的高收益债",
        ),
        "hybb": BookSpec(
            "M-206 持有 HYBB（只持 BB 级）",
            "只持 HYBB，2021-01 起",
            "#c77c2e",
            dash="dot",
            holds="HYBB",
            differs="偏 BB 本身",
        ),
    }
    frag = book_chart(
        books,
        specs,
        cash=cash,
        fig_label="图 1",
        table_label="表 1",
        marks=[("2020-02-03", "W2 开始"), ("2022-01-03", "训练期结束 →")],
        caption="四个持有方案，2018-01 起（早年零成交日的签收限制）；HYBB 2021-01 起",
    )
    return frag, books_table(specs, "表 2"), k


def main():
    raise SystemExit(
        "superseded 2026-12-22 (G245): run build_exploration_page.py; section 7 of its page holds these sections"
    )
    st = _load("idea110_state", HERE / "state.py")
    m, fits = st.read()
    res = {r["check"]: r for r in json.loads((HERE / "eda_results.json").read_text())}
    looks = json.loads((HERE / "p7_looks.json").read_text())
    pn = panels(m, fits)
    R.mkdir(exist_ok=True)
    (R / "panels.json").write_text(json.dumps(pn, indent=2, default=float) + "\n")
    mm = m[
        (m.index >= pd.Period("2012-05", "M")) & (m.index <= pd.Period("2025-09", "M"))
    ]
    x = mm.index.to_timestamp()
    sv = res["steady_or_wave"]["numbers"]
    bb = res["bb_tilt_rival"]["numbers"]
    dp = res["duration_part"]["numbers"]
    ta = pn["train_vs_after"]
    t_tr, t_af = ta["2012-05_2021-12"], ta["2022-01_2025-09"]
    bc = json.loads((R / "beyond_controls.json").read_text())
    alpha = fits["ANGL"]["coef"]["alpha"]
    b_af = bc["after_2022"]["beyond"]
    b_post, b_oth = bc["train_post_wave"], bc["train_other"]
    b_nf = bc["after_W2_without_fed"]["beyond"]
    pre1, pre2 = bc["W1_six_months_before"], bc["W2_six_months_before"]
    wv1, wv2 = bc["W1_wave_months"], bc["W2_wave_months"]

    def shade(fig):
        for a, b, c in (
            ("2015-12-01", "2016-03-31", "rgba(200,60,60,.18)"),
            ("2020-02-01", "2020-05-31", "rgba(200,60,60,.18)"),
            ("2016-01-01", "2017-12-31", "rgba(60,120,200,.08)"),
            ("2020-03-01", "2022-02-28", "rgba(60,120,200,.08)"),
        ):
            fig.add_vrect(x0=a, x1=b, fillcolor=c, line_width=0)
        fig.add_vline(x="2022-01-01", line_dash="dash", line_color="#555")

    f2 = go.Figure()
    for col, nm, c in (
        ("e_ANGL", "ANGL 残差（累计）", "#1f5fbf"),
        ("e_FALN", "FALN 残差（累计）", "#7aa6e0"),
    ):
        s = mm[col]
        f2.add_trace(
            go.Scatter(
                x=x,
                y=(s.fillna(0).cumsum().where(s.notna())) * 100,
                name=nm,
                line=dict(color=c, width=2),
                hovertemplate="%{x|%Y-%m}: %{y:.1f}%<extra></extra>",
            )
        )
    sb = mm["e_ANGL"] + alpha
    f2.add_trace(
        go.Scatter(
            x=x,
            y=(sb.fillna(0).cumsum().where(sb.notna())) * 100,
            name="ANGL 超出对照（累计，不扣训练期平均）",
            line=dict(color="#1f5fbf", width=2, dash="dot"),
            hovertemplate="%{x|%Y-%m}: %{y:.1f}%<extra></extra>",
        )
    )
    shade(f2)
    f2.update_yaxes(title="累计（百分点）")
    fig2 = fig_html(
        f2,
        "图 2　剔除 HYG、LQD、IEF 之后的累计残差（实线）和超出对照（点线），红色 = 降级潮，浅蓝 = 降级潮之后 24 个月，竖虚线 = 训练期结束",
        f"实线是残差：它每月还扣掉训练期的平均 α（{pct(alpha, 2)}），所以竖虚线之前首尾相接，向上只表示“比训练期平均好”。点线是超出对照（残差 + α），向上才是 ANGL 真的比同评级、同久期的组合多赚。系数只用竖虚线之前拟合一次。",
        f"两段浅蓝里两条线都向上：降级潮之后两年 ANGL 多赚。竖虚线之后点线大致走平：2022-01 到 2025-09 超出对照每年 {pct(b_af['ann'], 1)}（t {num(b_af['t'])}），约为零；实线向下（每年 {pct(t_af['resid_a'], 1)}）只是因为训练期的平均没有延续，不是 ANGL 输给了对照。",
        K_FIT + " · " + K_DESC,
    )
    f3 = go.Figure()
    for wv, start, c in (
        ("第一次潮（2015-12）", "2015-12", "#1f5fbf"),
        ("第二次潮（2020-02）", "2020-02", "#d1495b"),
    ):
        s0 = pd.Period(start, "M")
        win = m[(m.index >= s0 - 6) & (m.index <= s0 + 24)]
        xs = [(i - s0).n for i in win.index]
        for col, add, dash, lab in (
            ("e_ANGL", 0.0, "solid", "残差"),
            ("e_ANGL", alpha, "dot", "超出对照"),
        ):
            cum = (win[col] + add).cumsum()
            cum = cum - cum.loc[s0 - 1]
            f3.add_trace(
                go.Scatter(
                    x=xs,
                    y=cum * 100,
                    name=f"ANGL {lab}，{wv}",
                    line=dict(color=c, width=2, dash=dash),
                    hovertemplate="第 %{x} 个月: %{y:.1f}%<extra></extra>",
                )
            )
    f3.add_vrect(x0=0, x1=3, fillcolor="rgba(200,60,60,.18)", line_width=0)
    f3.add_hline(y=0, line_color="#999")
    f3.update_xaxes(title="距降级潮开始的月数（0 = 开始月）")
    f3.update_yaxes(title="累计残差，相对开始前一个月（百分点）")
    fig3 = fig_html(
        f3,
        "图 3　每次降级潮前后 30 个月：累计残差（实线）和累计超出对照（点线），以开始前一个月为 0",
        "横轴 0 是我们事先定的降级潮开始月，红色是潮的四个月。实线每月多扣训练期平均 α，所以比点线斜得更往下；点线向上才是真的比对照多赚。",
        f"计划要的 V 形是“潮里跌、潮后涨”。按超出对照：潮前 6 个月只小跌（第一次 {pct(pre1['beyond_sum'], 1)}，第二次 {pct(pre2['beyond_sum'], 1)}），潮的四个月反而涨（{pct(wv1['beyond_sum'], 1)}、{pct(wv2['beyond_sum'], 1)}），之后继续涨。没有“潮里跌”，所以压力和痕迹两项按计划被否定。残差潮前跌得多一些（{pct(pre1['resid_sum'], 1)}、{pct(pre2['resid_sum'], 1)}），只是每月多扣了 α。",
        K_DESC,
    )
    f4 = go.Figure()
    for lab, key, c in (
        ("对 HYG 的原始差", "raw_a", "#8c8c8c"),
        ("残差（扣掉训练期平均 α）", "resid_a", "#9db8e3"),
        ("超出对照（不扣 α）", "beyond_a", "#1f5fbf"),
    ):
        f4.add_trace(
            go.Bar(
                x=[f"{q['from']}<br>到 {q['to']}" for q in pn["P4"]],
                y=[q[key] * 100 for q in pn["P4"]],
                name=lab,
                marker_color=c,
                hovertemplate="%{x}: 每年 %{y:.1f}%<extra></extra>",
            )
        )
    f4.update_yaxes(title="每年（百分点）")
    fig4 = fig_html(
        f4,
        "图 4　分时期：ANGL 每年比 HYG 多赚多少（灰），残差（浅蓝），超出同评级、同久期组合多少（深蓝）",
        "每组三根柱子，一个时期一组。2016–2017 和 2020–2021 是两次降级潮之后的时期。深蓝是真正超出对照的部分；浅蓝比深蓝低 α×12（约 2.7%）。",
        "超出对照集中在两次潮之后（2016–17、2020–21 每年约 +5%），其他时期接近零：2018–19 约 −1%，2022 年以后约 −0.6%。这支持“折价随降级潮来”，不支持“一直偏 BB 就能多赚”。",
        K_DESC,
    )
    frag1, btab, k = growth_fragment()

    def st_(n):
        return STATUS[res[n]["status"]]

    wd = res["wave_drawdown"]["numbers"]
    cl = res["cost_and_liquidity"]["numbers"]
    how = {
        "seller_on_record": "文献：保险公司交易记录（Ellul 等 2011）、指数剔除（Dick-Nielsen 和 Rossi 2019）；Ambrose 等 2012 反对“反弹”部分。免费数据测不了。",
        "wave_drawdown": f"潮里各月残差相加：ANGL 第一次 {pct(wd['ANGL_W1'], 1)}、第二次 {pct(wd['ANGL_W2'], 1)}，FALN 第二次 {pct(wd['FALN_W2'], 1)}；超出对照（加回 α）：{pct(wv1['beyond_sum'], 1)}、{pct(wv2['beyond_sum'], 1)}、{pct(bc['FALN_W2_wave_months']['beyond_sum'], 1)}。都为正。",
        "wave_v_shape": f"潮前 6 个月超出对照只跌 {pct(-pre1['beyond_sum'], 1)}（第一次）和 {pct(-pre2['beyond_sum'], 1)}（第二次），潮里就在涨，没有 V（图 3）。",
        "steady_or_wave": f"潮后月份残差平均每月 {pct(sv['ANGL']['mean_on'], 2)}，其他月份 {pct(sv['ANGL']['mean_off'], 2)}，差 t {num(sv['ANGL']['t'])}（2012-05 到 2025-09；差值不受 α 影响）。训练期超出对照：潮后每年 {pct(b_post['ann'], 1)}（t {num(b_post['t'])}），其他 {pct(b_oth['ann'], 1)}（t {num(b_oth['t'])}）。",
        "bb_tilt_rival": f"ANGL 减 HYBB，扣掉 IEF：每月 {pct(bb['alpha_after_IEF'], 2)}，t {num(bb['alpha_t'])}，59 个月，只在第二次潮之后。",
        "duration_part": f"利率上升的 21 个月：残差每月 {pct(dp['resid']['mean_on'], 2)}（差 t {num(dp['resid']['t'])}）；原始差 t {num(dp['raw_minus_HYG']['t'])}。",
        "fed_buyer": f"第一次潮后超出对照每年 {pct(bc['after_W1']['ann'], 1)}（t {num(bc['after_W1']['t'])}）；第二次潮后 {pct(bc['after_W2']['ann'], 1)}（t {num(bc['after_W2']['t'])}），去掉美联储的 9 个月 {pct(b_nf['ann'], 1)}（t {num(b_nf['t'])}，15 个月）：变弱，不为负。",
        "deep_recession": "熊市月份只有 3 个（2020-03、2022-06、2022-09），残差平均为正。",
        "old_angels": "量不了：没有免费的按降级日期分的持仓历史。",
        "cost_and_liquidity": f"2024-10 到 2025-09 每日成交额中位数：ANGL {cl['median_dollar_volume']['ANGL'] / 1e6:.0f} 百万美元，是 10 万美元仓位的 {cl['multiple_ANGL']:.0f} 倍。",
    }
    rows = []
    for n in CN:
        rows.append([CN[n], st_(n), how[n]])
    t3 = tbl(
        ["环节", "结果", "怎么量的"],
        rows,
        "表 3　推论表的结果（全部 10 行）",
        "每行是计划里事先写好的一个推论，“结果”按事先写好的推翻条件判定。",
        f"收益这一环成立：训练期潮后超出对照每年 {pct(b_post['ann'], 1)}（t {num(b_post['t'])}），其他月份 {pct(b_oth['ann'], 1)}（t {num(b_oth['t'])}）。压力和痕迹按事先的日期被否定（潮里不跌反涨）。偏 BB 的对手解释没有排除；第二次潮之后去掉美联储月份变弱（t {num(b_nf['t'])}）。",
        K_DESC,
    )
    lk = {q["look_id"]: q for q in looks}
    rl = json.loads((R / "right_lag.json").read_text())
    t4 = tbl(
        [
            "看数",
            "问题",
            "斜率（每月）",
            "记录的 t（滞后 21 行）",
            "单边 p",
            "BH 调整 p",
            "t（正确滞后 1 个月）",
            "单边 p",
            "月数",
        ],
        [
            [
                q["look_id"],
                q2,
                pct(q["slope"], 2),
                num(q["t"]),
                num(q["p_value"], 3),
                num(q.get("bh_adjusted_p"), 3),
                num(rl[q["look_id"]]["right_t"]),
                num(rl[q["look_id"]]["right_p_one_sided"], 3),
                q["n"],
            ]
            for q, q2 in (
                (lk["P7-1"], "ANGL 减 HYG"),
                (lk["P7-2"], "ANGL 剔除后的残差"),
                (lk["P7-3"], "FALN 减 HYG（只有第二次潮）"),
            )
        ],
        "表 4　三次计数的预测性看数（信用族，只读到 2021-12-31）",
        "斜率是“降级潮之后的月份”比“其他月份”每月多出的收益的一半（打分 +1 对 −1）。记录的 t 是工具算的：它把 21 个交易日的期限当成 Newey-West 滞后 21 行，可是每行是一个月末，21 个交易日的收益只和下一行重叠，正确的滞后是 1 个月；记录的行不改，工具由 G238 修。",
        f"三次斜率都为正：训练期里降级潮之后两年 ANGL 每月比 HYG 多赚约 {pct(2 * lk['P7-1']['slope'], 2)}。但按正确的滞后，t 只有 {num(rl['P7-1']['right_t'])}、{num(rl['P7-2']['right_t'])}、{num(rl['P7-3']['right_t'])}，没有一次到 2。加上只有两次潮（FALN 只有一次），这只算“方向和论点一致”，不是证据。",
        K_LOOK,
    )
    t5 = tbl(
        [
            "时期",
            "对 HYG 原始差（每年）",
            "t",
            "同波动下（每年）",
            "t",
            "残差（每年）",
            "t",
            "超出对照（每年）",
            "t",
            "月数",
        ],
        [
            [
                lab,
                pct(v["raw_a"], 1),
                num(v["raw_t"]),
                pct(v["same_vol_a"], 1),
                num(v["same_vol_t"]),
                pct(v["resid_a"], 1),
                num(v["resid_t"]),
                pct(v["beyond_a"], 1),
                num(v["beyond_t"]),
                v["n"],
            ]
            for lab, v in (
                ("2012-05 到 2021-12（训练期）", t_tr),
                ("2022-01 到 2025-09（之后）", t_af),
            )
        ],
        "表 5　训练期和之后：用 ANGL 代替 HYG 每年多赚多少",
        f"“同波动”把 HYG 的超额收益乘 {k:.2f}，让它和 ANGL 一样波动。残差扣掉了训练期每月平均 α（{pct(alpha, 2)}），所以训练期残差平均为零；“超出对照”不扣 α，是 ANGL 比同评级、同久期组合真正多赚的部分。",
        f"训练期里 ANGL 每年比 HYG 多赚 {pct(t_tr['raw_a'], 1)}（同波动 {pct(t_tr['same_vol_a'], 1)}）。之后对 HYG 少赚 {pct(-t_af['raw_a'], 1)}，主要是 2022 年久期更长；超出对照每年 {pct(t_af['beyond_a'], 1)}（t {num(t_af['beyond_t'])}），约为零。没有降级潮时约为零，正是论点的预测。残差 {pct(t_af['resid_a'], 1)} 只说明训练期的平均没有延续。“永远用 ANGL 代替 HYG”在 2022 年以后没有好处。",
        K_DESC,
    )
    p3 = pn["P3"]
    t6 = tbl(
        ["持有", "年化波动", "最差月", "最大回撤", "SPY 最差 10% 月份里的贝塔"],
        [
            [
                lab,
                pct(v["vol"], 1),
                f"{pct(v['worst'], 1)}（{v['worst_m']}）",
                pct(v["mdd"], 1),
                num(v["beta_spy_worst10"]),
            ]
            for lab, v in (
                ("ANGL", p3["ANGL"]),
                (f"HYG × {p3['k']:.2f}（同波动）", p3["HYG_same_vol"]),
                ("HYG", p3["HYG"]),
            )
        ],
        "表 6　尾部（月度超额收益，2012-05 到 2025-09）",
        "最大回撤按月度累计；贝塔只用 SPY 最差的 10% 个月份算，看股市大跌时谁跌得多。",
        "在同样波动下，ANGL 的最差月和最大回撤与 HYG 相近，股市大跌时的贝塔也相近：多赚不是靠多扛尾部风险换来的，但也没有更好的保护。",
        K_DESC,
    )
    p8 = pn["P8"]
    t7 = tbl(
        ["和谁比", "相关系数"],
        [
            [a, num(p8[b])]
            for a, b in (
                ("SPY", "SPY"),
                ("LQD", "LQD"),
                ("IEF", "IEF"),
                ("底仓信用（LQD、HYG、EMB 等权）", "sleeve"),
                ("HYG 对冲久期（IDEA-100 的静态溢价）", "HYG_hedged_IEF"),
                ("降级潮时钟", "wave"),
            )
        ],
        "表 7　ANGL 残差和其他东西的相关（月度，2012-05 到 2025-09）",
        "接近 0 表示残差是新的东西，不是已有仓位换了个名字。",
        "残差和股票、债券、底仓信用、IDEA-100 的静态信用溢价都只有弱相关，和降级潮时钟正相关：这是一个独立的、按事件来的收益来源。",
        K_DESC,
    )
    fits_rows = [
        [
            f,
            num(c["coef"]["alpha"] * 100, 2) + "%",
            num(c["coef"]["beta_HYG"]),
            num(c["coef"]["beta_LQD"]),
            num(c["coef"]["beta_IEF"]),
            num(c["t"]["alpha"]),
            c["n_train"],
            num(c["r2_train"]),
        ]
        for f, c in fits.items()
    ]
    t8 = tbl(
        ["基金", "α（每月）", "β HYG", "β LQD", "β IEF", "α 的 t", "月数", "R²"],
        fits_rows,
        "表 8　残差回归的系数（训练期拟合一次）",
        "α 是剔除 HYG、LQD、IEF 之后每月平均多赚的部分；三个 β 合起来代表评级和久期。",
        "ANGL 的 α 每月 0.22%（t 3.0），但表 5 显示它在 2022 年以后没有延续；FALN 的 α 只有 0.09%（t 1.3）。",
        K_FIT,
    )
    notation = """<section class="notation"><h3>符号说明</h3><table><thead><tr><th>符号</th><th>读法</th><th>意思（白话）</th><th>单位</th><th>例子（真实数据）</th></tr></thead><tbody>
<tr><td>r<sup>ANGL</sup><sub>t</sub></td><td>ANGL 第 t 月的超额收益</td><td>ANGL 当月总收益减去国库券收益</td><td>每月</td><td>2016-04：见图 2 的跳升</td></tr>
<tr><td>e<sub>t</sub></td><td>残差</td><td>ANGL 比“同样评级和久期的 HYG、LQD、IEF 组合”多赚的部分</td><td>每月</td><td>2015-12：−1.17%</td></tr>
<tr><td>b<sub>t</sub> = e<sub>t</sub> + α</td><td>超出对照</td><td>不扣训练期平均：ANGL 比同评级、同久期组合真正多赚的部分；e<sub>t</sub> = 0 只表示“和训练期平均一样好”</td><td>每月</td><td>2022-01 到 2025-09 平均每年 −0.6%</td></tr>
<tr><td>α</td><td>阿尔法</td><td>训练期里残差之外每月平均多赚的常数</td><td>每月</td><td>ANGL 0.22%</td></tr>
<tr><td>β<sub>H</sub>、β<sub>L</sub>、β<sub>I</sub></td><td>贝塔</td><td>ANGL 对 HYG、LQD、IEF 的敏感度</td><td>无</td><td>0.82、0.61、−0.41</td></tr>
<tr><td>w<sub>t</sub></td><td>降级潮时钟</td><td>降级潮开始后 24 个月为 +1，其他为 −1</td><td>无</td><td>2016-01 到 2017-12：+1</td></tr>
</tbody></table></section>"""
    old = OUT.read_text() if OUT.exists() else ""
    lead = re.search(r"<section id=\"lead-note\"[\s\S]*?</section>", old)
    lead_html = lead.group(0) if lead else ""
    css = (
        "body{font-family:-apple-system,'PingFang SC',sans-serif;max-width:1040px;margin:24px auto;padding:0 16px;color:#1f2328;line-height:1.65}"
        "h1{font-size:1.45em}h2{font-size:1.18em;margin-top:1.8em;border-bottom:1px solid #d0d7de;padding-bottom:4px}"
        "table{border-collapse:collapse;width:100%;margin:6px 0;font-size:.92em}th,td{border:1px solid #d0d7de;padding:4px 8px;text-align:left;vertical-align:top}"
        "th{background:#f6f8fa}.cap{font-weight:600;margin:16px 0 2px}.kind{color:#57606a;font-size:.85em;margin:0 0 4px}"
        ".how,.means{font-size:.92em;margin:3px 0}.box{border-left:4px solid #0969da;background:#f0f6ff;padding:8px 14px;margin:12px 0}"
        ".toc{background:#f6f8fa;border:1px solid #d0d7de;padding:6px 16px;border-radius:6px}.warn{border-left:4px solid #bf8700;background:#fff8c5;padding:8px 14px}"
    )
    html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><title>IDEA-110 堕落天使债：数据探索</title>
<style>{css}</style>{plotly_script()}</head><body>
<h1>IDEA-110 堕落天使债：在信用仓位里用 ANGL 代替 HYG（数据探索）</h1>
<p class="kind">研究员会话 rf-team-g162-credit-hedge，任务 G225，2026-12-22。计划 2026-12-21 在读任何数据之前提交；数据 2026-12-22 由所有者签收后才读。</p>
{lead_html}
<div class="toc"><b>目录</b><ol><li>结论（研究员）</li><li>怎么做的</li><li>持有表现：图 1，表 1、表 2</li><li>降级潮前后：图 2、图 3</li><li>推论表和计数看数：表 3、表 4</li><li>训练期和之后：图 4，表 5</li><li>尾部、冗余、系数：表 6、表 7、表 8</li><li>建议和失败复盘</li><li>卡片、文献与数据</li></ol></div>
<h2>1. 结论（研究员）</h2>
<div class="box">
<p><b>降级潮之后两年，ANGL 确实比同评级、同久期的组合多赚；其他时候大约持平。</b>训练期里，潮后月份超出对照每年 {pct(b_post['ann'], 1)}（t {num(b_post['t'])}），其他月份 {pct(b_oth['ann'], 1)}（t {num(b_oth['t'])}）；三次计数看数的斜率都为正，但按正确的 Newey-West 滞后，t 只有 {num(rl['P7-1']['right_t'])}、{num(rl['P7-2']['right_t'])}、{num(rl['P7-3']['right_t'])}（表 4；记录的 2.0–2.6 用错了滞后），单独看任何一次都不够。2022-01 到 2025-09 没有降级潮，超出对照每年 {pct(b_af['ann'], 1)}（t {num(b_af['t'])}），约为零，正是论点在没有潮时预测的样子。</p>
<p><b>残差要这样读。</b>残差扣掉了训练期的平均 α（每月 {pct(alpha, 2)}，每年约 {pct(alpha * 12, 1)}），所以残差为零是“和训练期平均一样好”，不是“没有超额”。2022 年以后残差每年 {pct(t_af['resid_a'], 1)} 只说明训练期的平均没有延续；ANGL 并没有输给对照。本页之前的版本把它读成“比对照差”，已撤回（主管 2026-12-22 复核）。</p>
<p><b>两处让我收窄。</b>第一，按计划的日期，“压力”和“痕迹”两环被否定：潮的四个月超出对照为正（第一次 {pct(wv1['beyond_sum'], 1)}，第二次 {pct(wv2['beyond_sum'], 1)}），潮前 6 个月只小跌（{pct(pre1['beyond_sum'], 1)}、{pct(pre2['beyond_sum'], 1)}），不是“潮里跌、潮后涨”。第二，第二次潮之后的多赚有一大块在美联储购买的月份；去掉这 9 个月，剩下 15 个月超出对照每年 {pct(b_nf['ann'], 1)}（t {num(b_nf['t'])}），变弱但不为负。偏 BB 的对手解释也没有排除：ANGL 对 HYBB 每月 +{pct(bb['alpha_after_IEF'], 2)}，t {num(bb['alpha_t'])}，只有 59 个月（表 3）。</p>
<p><b>主管决定：关闭（2026-12-22，G240 之后）。</b>研究员的建议原是“收窄”：只在降级潮之后把 HYG 换成 ANGL，潮要用实时、免费的数据判断。G240 的计划在读任何数据之前写好判读规则，结果第一条关闭规则已经成立：找不到一个免费、实时、又和“利差或 VIX 超过阈值”不同的降级潮信号，连用来检验的历年堕落天使规模也没有一个免费的、口径统一的序列（见同目录 <code>wave_signal_plan.md</code>）。效果只靠两次降级潮，三次看数按正确滞后都不到 t 2，所以不去买 ICE 的指数历史。</p>
</div>
<h2>2. 怎么做的</h2>
<ol><li><b>样本：</b>月度超额收益（当月每天总收益减国库券收益后相加），ANGL 2012-05 起，FALN 2016-07 起，HYBB 2020-11 起，读到 2025-09-30。签收规定 ANGL 2015 年前、FALN 2018 年前只能用月度收益，本页除图 1（2018 年起）外全部用月度。</li>
<li><b>剔除评级和久期：</b>把 ANGL 的月度超额收益对 HYG、LQD、IEF 做一次回归，只用 2012-05 到 2021-12，系数之后原样沿用（表 8）。剩下的叫残差。计划定义的残差扣掉了训练期的平均 α（每月 0.22%），所以训练期残差平均为零。主管 2026-12-22 复核后，本页在每个读水平的地方加上“超出对照”= 残差 + α（结果之后的第二种读法）；记录的判定和看数不变。</li>
<li><b>降级潮：</b>在看数据之前按公开报道定两次：第一次 2015-12 到 2016-03（油价下跌时的能源和金属公司），第二次 2020-02 到 2020-05。潮开始后 24 个月为“潮后”。</li>
<li><b>检验：</b>推论表 10 行，每行事先写好推翻条件（表 3）；三次计数看数记入信号账本信用族（表 4）。判读规则在跑之前写定：t ≥ 2 算“更大”，|t| &lt; 1 算“差不多”。</li>
<li><b>参照：</b>HYG 调到 ANGL 的波动（倍数 {k:.2f}，训练期算一次）；HYBB 代表单纯偏 BB。</li></ol>
<p>残差的定义：e<sub>t</sub> = r<sup>ANGL</sup><sub>t</sub> − (α + β<sub>H</sub> r<sup>HYG</sup><sub>t</sub> + β<sub>L</sub> r<sup>LQD</sup><sub>t</sub> + β<sub>I</sub> r<sup>IEF</sup><sub>t</sub>)。例：2015-12 ANGL 的残差是 −1.17%，即比同评级、同久期的组合多跌 1.17%。</p>
{notation}
<h2>3. 持有表现</h2>
<p class="kind">{K_DESC} · 日度，2018-01 起</p>
{frag1}
<p class="how"><b>怎么看：</b>上面是每 1 元的增长，中间是回撤，可以改起始日期；表 1 跟着起始日期重算。</p>
<p class="means"><b>说明什么：</b>2020-02 到 2021-12（第二次潮及之后）ANGL 累计超额 21%，同波动的 HYG 13%；2022 年两者在同波动下跌得一样（都约 −17%）；2023-01 到 2025-09 ANGL 13%、同波动的 HYG 17%，反过来落后。2021 年以后 ANGL 和 HYBB 合计只差 0.7 个百分点（月度累加）。</p>
{btab}
<h2>4. 降级潮前后</h2>
{fig2}
{fig3}
<h2>5. 推论表和计数看数</h2>
<p class="kind">“结果”栏是按计划的残差定义（含 α）记录的判定。超出对照是结果之后的第二种读法；在它下面，两项被否定的判定不变（潮里超出对照为正，潮前只小跌）。三次看数的斜率不受 α 影响。</p>
{t3}
{t4}
<h2>6. 训练期和之后</h2>
{fig4}
{t5}
<h2>7. 尾部、冗余、系数</h2>
{t6}
{t7}
{t8}
<p class="kind">利率：利率上升的 21 个月里，残差每月 {pct(dp['resid']['mean_on'], 2)}（和其他月份差 t {num(dp['resid']['t'])}），但 ANGL 对 HYG 的原始差每月 {pct(dp['raw_minus_HYG']['mean_on'], 2)}（t {num(dp['raw_minus_HYG']['t'])}）：直接持有 ANGL 时，更长的久期在加息时是真实的损失。2022 年 ANGL −16.6%，HYG −12.9%（超额）。</p>
<h2>8. 建议和失败复盘</h2>
<p><b>研究员原建议：收窄（主管 2026-12-22 改为关闭，见第 1 节）。</b>不推荐“永远用 ANGL 代替 HYG”：没有降级潮时超出对照约为零，直接持有时更长的久期在加息时是真实损失。也不推荐按现在事后定的日期去筛选。</p>
<p><b>哪里失败了：</b>压力和痕迹两环按事先的日期被否定：潮里超出对照为正（{pct(wv1['beyond_sum'], 1)}、{pct(wv2['beyond_sum'], 1)}），潮前只小跌（{pct(pre1['beyond_sum'], 1)}、{pct(pre2['beyond_sum'], 1)}）（表 3、图 3）。</p>
<p><b>数据里为什么：</b>重新定价大部分发生在降级之前，而且幅度不大，与 ECB 2020、富时 2025 一致；被迫卖出留下的折价在潮之后两年慢慢收回。第二次潮之后的多赚有一大块和美联储购买重叠。2022 年 ANGL 比 HYG 跌得多，主要是更长的久期；加回 IEF 之后超出对照全年 {pct(pn['y2022']['beyond_sum'], 1)}。</p>
<p><b>要补什么，什么能让卡片重开：</b>见 <code>eda.md</code> 第 9 节。利差宽的月份里 ANGL 超出对照是多少，保存的文件里没有：两份结果各缺一半（这里没有利差分位，IDEA-111 没有 ANGL），把它们配起来就是一次新的看数，要先写计划，所以没有算。重开需要两件事之一：免费又覆盖三次以上降级潮的实时信号，或者所有者决定买 ICE 堕落天使指数的历史。</p>
<h2>9. 卡片、文献与数据</h2>
<p>卡片、论点和文献核对见卡片 IDEA-110 和同目录 <code>citations.md</code>；EDA 计划 <code>eda_plan.md</code>；逐行结果 <code>eda.md</code>。数据：{K_VER}。</p>
<p class="kind">{K_LIT}</p>
</body></html>"""
    OUT.write_text(html)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
