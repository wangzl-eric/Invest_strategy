# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G177, plan_d.md).
"""The page of the overfitting example. Reads results/plateau.json and the two saved csv files only.

Run: PYTHONPATH=.:<this folder> python <this folder>/build_example.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from page_parts import BLUE, CSS, INK, MUTED, ORANGE, notation, pc, plot, tbl

from knowledge.shared.book_chart import BookSpec, book_chart, books_table, plotly_script

HERE = Path(__file__).resolve().parent
D = json.loads((HERE / "results/plateau.json").read_text())
BASE, S = "trend x1", D["sharpe"]
GROUP = {"trend": "趋势回看天数", "vol_window": "波动窗口", "cov_window": "协方差窗口"}
SCALES = {"trend": (0.5, 0.6, 0.8, 1, 1.2, 1.4, 2), "vol_window": (0.6, 0.8, 1, 1.2, 1.4), "cov_window": (0.6, 0.8, 1, 1.2, 1.4)}  # fmt: skip


def key(group: str, v: float) -> str:
    return BASE if v == 1 else f"{group} x{v:g}"


def cn(k: str) -> str:
    if k == BASE:
        return "原设定"
    if k in ("EWMAC only", "breakout only"):
        return "只用均线" if k.startswith("EWMAC") else "只用突破"
    g, v = k.split(" x")
    return f"{GROUP[g]} ×{v}"


def curves() -> str:
    data, layout = [], {"annotations": []}
    for i, (g, scales) in enumerate(SCALES.items(), 1):
        ax = "" if i == 1 else str(i)
        for part, name, color in (("first half", "前半段", BLUE), ("second half", "后半段", ORANGE)):  # fmt: skip
            y = [S[part][key(g, v)] for v in scales]
            data.append(
                {
                    "type": "scatter",
                    "mode": "lines+markers",
                    "x": [f"×{v:g}" for v in scales],
                    "y": y,
                    "name": name,
                    "legendgroup": name,
                    "showlegend": i == 1,
                    "xaxis": f"x{ax}",
                    "yaxis": "y",
                    "line": {"color": color, "width": 2},
                    "marker": {"size": [13 if v == 1 else 8 for v in scales], "color": color, "line": {"color": "#fff", "width": 2}},
                    "hovertemplate": f"{GROUP[g]} %{{x}}<br>{name}：夏普 %{{y:.2f}}<extra></extra>",
                }
            )  # fmt: skip
        lo = (i - 1) * 0.345
        layout[f"xaxis{ax}"] = {
            "domain": [lo, lo + 0.31],
            "type": "category",
            "gridcolor": "#fff",
            "automargin": True,
        }
        layout["annotations"].append(
            {"x": lo + 0.155, "y": -0.2, "xref": "paper", "yref": "paper", "text": GROUP[g], "showarrow": False, "font": {"color": INK, "size": 13}}
        )  # fmt: skip
    layout["yaxis"] = {"title": {"text": "夏普（扣掉现金）"}, "range": [0, 1]}
    layout["margin"] = {"l": 10, "r": 20, "t": 10, "b": 70}
    return plot(
        "flat",
        data,
        layout,
        400,
        "图 1　参数怎么动，夏普都差不多；换一段年份，全都矮一截",
        f"大圆点是原来的设定。横着看：线平不平。上下看：两条线隔多远。前半段 {D['window'][0]} 起，后半段 {D['halves_split']} 起，到 {D['window'][1]}。纵轴从 0 开始，三格同一把尺。",
    )


def main() -> None:
    ret = pd.read_csv(
        HERE / "results/plateau_daily.csv.gz", index_col=0, parse_dates=True
    )
    held = pd.read_csv(
        HERE / "results/plateau_holdings.csv.gz", index_col=0, parse_dates=True
    )
    held = held.reindex(ret.index).ffill()
    far, f, dsr, cv = D["against_chosen"], D["flatness"], D["dsr"], D["cscv"]
    w = S["whole"]
    specs = {
        BASE: BookSpec("M-010 旧底仓：原来的趋势速度", "五类资产等风险，趋势向下就减仓", BLUE, main=True,
                       holds="18 只 ETF 加短债", differs="主账"),
        "trend x0.5": BookSpec("M-138 旧底仓：趋势看得快一倍", "九个回看天数都减半", ORANGE, holds="同上", differs="只改回看天数"),
        "trend x2": BookSpec("M-139 旧底仓：趋势看得慢一倍", "九个回看天数都加倍", "#2a9d8f", holds="同上", differs="只改回看天数"),
    }  # fmt: skip
    chart = book_chart(
        ret[list(specs)],
        specs,
        cash=ret["cash"],
        holdings=held,
        holdings_book=BASE,
        marks=[(D["halves_split"], "后半段 →")],
        fig_label="图 2",
        table_label="表 3",
        caption="同一本账，只改趋势看多少天。扣过成本",
        element_id="speeds",
        labels={k: k for k in held},
    )

    rows = []
    for g, name in GROUP.items():
        v = f[g]["whole"]
        wide = [key(g, x) for x in (SCALES[g][0], SCALES[g][-1])]
        rows.append(
            [
                name,
                " / ".join(f"{x:.2f}" for x in v["neighbours"]),
                f"{100 * v['kept']:.0f}%",
                " / ".join(f"{far[key(g, x)]['rho']:.3f}" for x in (0.8, 1.2)),
                " / ".join(f"{cn(k).split(' ')[1]}：{w[k]:.2f}" for k in wide),
                f"{100 * min(w[k] for k in wide) / w[BASE]:.0f}%",
            ]
        )
    flat = tbl(
        ["动哪个数", "±20% 的夏普", "差的那个还剩", "±20% 每天收益和原设定的相关性", "动到最远的夏普", "差的那个还剩"],
        rows,
        "表 1　第一个读法：平不平",
        f"原设定的夏普是 {w[BASE]:.2f}（整段，扣掉现金和成本）。红灯线：剩不到一半。",
    )  # fmt: skip
    fr = []
    for x in D["walk_forward"]:
        a, b = x["winner_in_out"], x["chosen_in_out"]
        fr.append([f"到 {x['choose_on'][1][:4]}", f"{x['score_on'][0][:4]} 到 {x['score_on'][1][:4]}", cn(x["winner"]),
                   f"{a[0]:.2f} → <b>{a[1]:.2f}</b>", f"{b[0]:.2f} → <b>{b[1]:.2f}</b>", f"{x['winner_place_out']}", f"{x['rank_correlation']:+.2f}"])  # fmt: skip
    gain = [x["winner_in_out"][1] - x["chosen_in_out"][1] for x in D["walk_forward"]]
    forward = tbl(
        ["用哪几年挑", "用哪几年考", "挑出来的第一名", "第一名：样本内 → 样本外", "原设定：样本内 → 样本外", "第一名在样本外排第几（共 17）", "前后排名的相关性"],
        fr,
        "表 2　第二个读法：挑参数有没有用",
        f"四次里，第一名比原设定在样本外多出 {'、'.join(f'{x:+.2f}' for x in gain)}，平均 {sum(gain) / 4:+.2f}。",
    )  # fmt: skip
    sec = f["vol_window"]["second half"]
    changes = tbl(
        ["原来的提议", "试出来的问题", "改成"],
        [
            ["只动 ±20%", f"动得太小。趋势动 20%，每天收益和原设定的相关性还有 {far['trend x0.8']['rho']:.3f} 和 {far['trend x1.2']['rho']:.3f}，几乎是同一本账，当然平", "加上<b>减半和加倍</b>，并写出相关性"],
            ["“比邻居高 2 倍误差”就算尖峰", f"会为一点点小事响。后半段里，波动窗口只比邻居高 {sec['lead']:.2f}，却有 {sec['lead_in_se']:.1f} 倍误差。因为上下两个邻居一平均，和原设定几乎一模一样，误差小得没意义", "<b>去掉。</b>只留一条红灯：剩不到一半，或者变号"],
            ["看第一名以后排第几，当红灯", "四段太少，四次里一次掉到中间以下，什么都说不准", "只展示"],
            ["DSR 换成论文公式", f"这里会<b>松很多</b>。论文公式看各组差多少，各组越像，门槛越低：只有 {dsr['published_luck_bar']:.2f}；我们的是 {dsr['ours_luck_bar']:.2f}", "两个并排展示，<b>不替换</b>"],
        ],
        "表 5　试过一次，检查该怎么改",
        "这些改动是看过这本账以后想到的，所以只是提议。要先在别的账上用过，才谈得上当关卡。",
    )  # fmt: skip
    f1 = "<div class='f'>两组参数的夏普之差，误差 SE = √( 2(1 − ρ) ÷ T )</div>" + notation(
        [
            ["SE", "标准误", "两组参数就算一样好，夏普也会差出这么多", "夏普", f"原设定对“快一倍”：{far['trend x0.5']['se']:.2f}；实际差 {abs(far['trend x0.5']['difference']):.2f}"],
            ["ρ", "柔", "两组参数每天收益的相关性", "−1 到 1", f"原设定对“快一倍”：{far['trend x0.5']['rho']:.3f}"],
            ["T", "T", "多少年数据", "年", f"{D['window'][2] / 252:.1f}"],
        ]
    )  # fmt: skip
    f2 = "<div class='f'>运气门槛 = E[最大值, N] × 夏普的散布</div>" + notation(
        [
            ["N", "N", "试过几组参数", "组", f"{dsr['n']}"],
            ["E[最大值, N]", "最大值的期望", "N 个纯靠运气的数里，最大的那个平均有多高", "倍", f"{dsr['ours_luck_bar'] / (252 / (D['window'][2] - 1)) ** 0.5:.2f}（17 组）"],
            ["夏普的散布", "散布", "我们的写法：只看数据多长。论文的写法：17 组的夏普实际差多少", "夏普", f"我们 {(252 / (D['window'][2] - 1)) ** 0.5:.2f}，论文 {pd.Series(w).std():.3f}"],
        ]
    )  # fmt: skip
    far_max = max(far.items(), key=lambda kv: abs(kv[1]["in_se"]))
    page = f"""<!doctype html><html lang='zh'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>
<title>过拟合检查的示范：旧底仓（G177）</title><style>{CSS}</style>{plotly_script()}</head><body>
<h1>过拟合检查的示范：旧底仓，参数动一动，样本内外各看一遍（G177）</h1>
<p class='note'>2026-12-20 · 研究员会话写 · 真实 ETF 收益，{D['window'][0]} 到 {D['window'][1]}，全是以前看过的年份 · 训练沙盒，不算试验 · 没有重抽，没有人造数据 · 旧底仓原来的结论不变</p>
<!-- lead-note --><div class='lead'><b>主管的读法</b>（留给研究主管）</div>

<h2>1. 结论</h2><div class='box'>
<p><b>这本账不靠这三个数调得巧。</b>趋势看的天数减半或加倍，夏普从 {w['trend x0.5']:.2f} 到 {w['trend x2']:.2f}，原来是 {w[BASE]:.2f}。17 组设定全在 {min(w.values()):.2f} 到 {max(w.values()):.2f} 之间。没有红灯。</p>
<p><b>但是，不靠调参，不等于以后能赚。</b>后半段，17 组<b>全都</b>变差：原设定从 {S['first half'][BASE]:.2f} 掉到 {S['second half'][BASE]:.2f}。2013 到 2015 年，最好的那组也是亏的（夏普 {D['walk_forward'][1]['winner_in_out'][1]:.2f}）。17 组一起掉，所以是年份的事，不是参数的事。</p>
<p><b>检查本身要改。</b>我原来提的两条红灯，一条几乎不可能响，一条会为小事乱响。改法在表 5。</p></div>

<h2>2. 平不平</h2>
<p><b>为什么该平：</b>这本账赚的是股、债、商品的溢价，趋势只管在下跌时减仓。如果趋势是真的，看 60 天和看 75 天该差不多。只有一个速度特别好，多半是碰巧。</p>
{curves()}
{flat}
<p><b>怎么读：</b>趋势那一格，前半段往右上走，越慢越好；后半段是平的。所以“慢一点更好”只是前半段的事。17 组里离原设定最远的是“{cn(far_max[0])}”，差 {far_max[1]['difference']:+.2f}，{abs(far_max[1]['in_se']):.1f} 倍误差。比了 16 次，碰上一次 2 倍，不稀奇。不过计划里写的是“有一组超过 2 倍就不算全平”，所以下面的排名照读。</p>
{f1}

<h2>3. 挑参数有没有用</h2>
{forward}
<p><b>怎么读：</b>前三次，前后的排名对得上（越慢越好）；最后一次正好反过来。费力去挑，平均只多 {sum(gain) / 4:.2f}，等于没多。</p>
<p><b>第二个数（CSCV）：</b>把历史切成 8 块，一半挑、一半考，{cv['halves']} 种切法全做。第一名掉到中间以下的占 {pc(cv['share_below_middle'], 0)}。全靠运气的话大约是一半。这些切法互相重叠，所以只看个大概：没有过拟合的迹象。</p>

<h2>4. 三种速度的收益、回撤和持仓</h2>
{chart}{books_table(specs, "表 4")}
<p><b>怎么读：</b>三条线几乎贴着走。慢的多赚一点，回撤也深一点：{pc(abs(D['max_drawdown']['trend x2']))}，原设定 {pc(abs(D['max_drawdown'][BASE]))}，快的 {pc(abs(D['max_drawdown']['trend x0.5']))}。慢，就是减仓减得晚。所以它更像是多担了一点风险，不像更聪明。</p>

<h2>5. 检查该怎么改</h2>
{changes}
{f2}
<p><b>一个没想到的发现：</b>趋势代码里只存了 8、16、32、64 这几个速度的换算数，换成 10 就报错。所以就算让评审去动回看天数，今天也动不了。这次在中间按直线补上，只写在这个研究里。要让正式评审也能查，得改公共代码，另立一件事。</p>
<p><b>它管不到的：</b>18 只 ETF、五类资产、要不要趋势门控，都是看着这些年份定的，不是数字，动不了。这次什么都没说明。</p>

<h2>数是什么时候、怎么来的</h2>
{tbl(["数字", "种类", "何时"], [
        ["全部新数字", "新跑，真实数据，训练沙盒。计划先提交（fff6b0e2），修改也先提交（d812e5fc）", D["made"][:16].replace("T", " ")],
        ["对照检查", f"原设定的持仓和正式评审 d8cba4eb 一样：{D['weights_check']['days']} 天，最大差 {D['weights_check']['largest_difference']:.0e}", "同上"],
        ["表 5 的改法", "看过结果以后写的提议", "2026-12-20"],
    ], "表 6　时间和种类")}
<p class='note'>夏普 {w[BASE]:.2f} 比评审记录的 0.49（同一种算法）高，因为这里停在 2021 年底，没有 2022 年以后。同一个脚本跑了三次：后两次只是多存了持仓，数字一样。“慢一倍”在头一年只用到已经够长的那几个速度。</p>
</body></html>
"""
    (HERE / "overfitting_example.html").write_text(page)
    print(len(page) // 1024, "KB", MUTED)


if __name__ == "__main__":
    main()
