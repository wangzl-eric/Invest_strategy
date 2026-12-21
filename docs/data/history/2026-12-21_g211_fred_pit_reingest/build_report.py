"""G211: the owner's validation report (HTML, Chinese) for the 12-series FRED re-ingest, from results.json and the
verify_fred report. Writes validation_report.html beside this file.  python .../build_report.py"""
from __future__ import annotations

import html
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
V = json.loads(
    (
        HERE.parents[3] / "data/verification/fred/macro/global/2026-12-21/report.json"
    ).read_text()
)
S, G, SH = R["series"], R["golden"], R["shutdown"]
NAME = {
    "CPIAUCSL": "CPI 总指数",
    "CPILFESL": "核心 CPI",
    "PCEPI": "PCE 物价",
    "PCEPILFE": "核心 PCE",
    "INDPRO": "工业生产",
    "RSAFS": "零售销售",
    "HOUST": "新屋开工",
    "PAYEMS": "非农就业",
    "UNRATE": "失业率",
    "GDP": "名义 GDP",
    "GDPC1": "实际 GDP",
    "NCBEILQ027S": "Z.1 非金融企业股权市值",
}
e = html.escape


def table(head, rows, cls=""):
    h = "".join("<th>%s</th>" % e(x) for x in head)
    b = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % x for x in r) for r in rows)
    return '<div class="scroll"><table class="%s"><tr>%s</tr>%s</table></div>' % (
        cls,
        h,
        b,
    )


def note(how, what):
    return '<p class="how"><b>怎么看：</b>%s</p><p class="what"><b>说明什么：</b>%s</p>' % (
        how,
        what,
    )


ok = '<span class="ok">通过</span>'
warn = '<span class="warn">WARN</span>'
bad = '<span class="bad">FAIL</span>'
n_rev = sum(v["revised"] for v in S.values())

checks = [
    [
        "L0 清单、校验和、行数",
        "12 个序列的清单状态 success；原始快照 sha256 重算与清单一致；干净文件行数与清单一致",
        ok + " 12/12",
    ],
    ["L1 结构", "列名、日期不重复、数值有限、可用时间为 UTC", ok + " 12/12"],
    [
        "L2 缺口与新鲜度",
        "CPI、核心 CPI、失业率缺 2025-10（停摆，FRED 从未发布，已知问题 FRED-KI-2）；Z.1 早年（1946 年起）有 6 个缺口",
        warn + " 沿用已签收的例外",
    ],
    ["L3 数值范围", "百分比序列在 −20 到 100，其他单位不为负", ok + " 12/12"],
    [
        "L4 可用日 = 参考日 + 登记的滞后（09:00 ET）",
        "每一行重算，12 个序列全部相等；旧快照是旧滞后，新快照是新滞后（表 2）",
        ok + " 12/12，0 行不符",
    ],
    [
        "L5 恒等式（T10Y2Y、ZQ、H.4.1）",
        "需要的序列（DGS10、DGS2、DFF、TREAS*）这次没有重新入库，也没有改动；本次清单里没有它们，工具无法检查",
        "不适用",
    ],
    [
        "L6 公开记录里的黄金值",
        "失业率 2020-04 = 14.8：通过。工具另外两条是 DGS10 的黄金值，DGS10 不在本次清单里，工具读不到，于是总状态显示 FAIL（见下）",
        ok + " 本批 1/1；工具总状态 " + bad,
    ],
    ["L7 自上一快照以来的修订", "131 个观测值被 FRED 修订（表 3），0 个被删除；只报告，不评级", "只报告"],
    ["加：24 个已知发布日（本报告新增，表 4）", "每个序列取最坏的两个普通月份，核对库里存的可用日不早于真实首次发布日", ok + " 24/24"],
]
t1 = table(["检查", "做了什么、看到什么", "结果"], checks)

rows2 = []
for k, v in S.items():
    rows2.append(
        [
            k + "<br><small>%s</small>" % NAME[k],
            "%d" % v["lag_old_min"],
            "<b>%d</b>" % v["lag_new_min"],
            "%s → %s" % (format(v["rows_old"], ","), format(v["rows_new"], ",")),
            ("、".join(a[:7] for a in v["added_rows"]) or "—"),
            ok if v["l4_new_ok"] else bad,
        ]
    )
t2 = table(["序列", "旧滞后（天）", "新滞后（天）", "行数 旧 → 新", "新增月份", "L4"], rows2)

rows3 = []
for k, v in S.items():
    if v["revised"]:
        if k == "NCBEILQ027S":
            big = "%.2f%%（%s：%s → %s，单位百万美元）" % (
                v["max_rel"] * 100,
                v["max_rel_month"][:7],
                format(v["max_rel_old"], ",.0f"),
                format(v["max_rel_new"], ",.0f"),
            )
            months = "1997-01 到 2026-04 的 %d 个季度（Z.1 每季度重估历史）" % v["revised"]
        else:
            big = "%.3f%%（%s：%s → %s）" % (
                v["max_rel"] * 100,
                v["max_rel_month"][:7],
                format(v["max_rel_old"], ",.4g"),
                format(v["max_rel_new"], ",.4g"),
            )
            months = "、".join(m[:7] for m in v["revised_months"])
        rows3.append([k, "%d" % v["revised"], big, months])
    else:
        rows3.append([k, "0", "—", "没有修订"])
t3 = table(["序列", "被修订的观测值", "最大的一笔（相对旧值）", "哪些月份"], rows3)

rows4 = []
for g in G:
    rows4.append(
        [
            g["series"],
            g["reference"][:7],
            g["first_published"],
            g["stored_old"],
            g["stored_new"],
            "早 %d 天" % g["old_early_days"] if g["old_early_days"] > 0 else "不早",
            ok if g["new_ok"] else bad,
        ]
    )
t4 = table(["序列", "参考月", "真实首次发布日", "旧库存的可用日", "新库存的可用日", "旧库存", "新库存不早于发布日"], rows4)

rows5 = []
for k, v in SH.items():
    rows5.append([k, "%d" % v["since_2010"], "%d" % v["still_early"]])
t5 = table(["序列", "2010 年以来被停摆推迟的月份（库里有值的）", "新滞后下仍然早于发布日"], rows5)

specs = [
    [
        "信号账本第 24 行 credit_equity_wedge_idea017",
        "名义 GDP、Z.1 股权市值",
        "筛选，FAIL",
        "重跑会看到更晚的可用日和修订后的值。滞后变长只会削弱信号，不会让 FAIL 变 PASS。",
    ],
    [
        "策略试验账本第 1、4 行 sector_rotation_v1",
        "CPI（复核的宏观读取器）",
        "复核，NON_TRADABLE；池里已退役",
        "月末决策本来就没用到未发布的 CPI；重跑的结论方向不会变。",
    ],
    ["信号账本第 64 行 eda:IDEA-101:P7-3", "CPI（通胀得分）", "探索分析的一次观察", "只在月末读取；新滞后更保守。"],
    [
        "IDEA-106 的 EDA（2026-12-21，PR #389）",
        "CPIAUCSL，作为 high_inflation 状态代理",
        "已记录的 EDA 结果",
        "<b>读的是旧库存滞后（45 天）；它已记录的数字不变，重跑会不同。</b>",
    ],
    ["描述性 EDA 行（IDEA-097、101、105 的 high_inflation）", "CPI", "不算试验", "重跑会略有不同；不计入任何账本。"],
    [
        "2026-12-16_eda_duration-direction、2026-12-19_sandbox_bond-state",
        "CPI",
        "研究脚本",
        "重跑时描述性数字会轻微变动。",
    ],
    [
        "afml-etf-meta 的 features_g63、2026-12-04_drawdown_leaders 的 scan",
        "失业率、非农、工业生产、核心 CPI；另有新屋开工、零售销售",
        "研究脚本",
        "重跑时特征的日期和修订后的值会变。",
    ],
]
t6 = table(["已记录的结果或脚本", "读哪些序列", "性质", "重跑会怎样"], specs)

css = """body{font-family:-apple-system,'PingFang SC',sans-serif;max-width:860px;margin:0 auto;padding:16px;line-height:1.65;color:#1f2328}
h1{font-size:1.5em}h2{font-size:1.15em;margin-top:1.8em;border-bottom:1px solid #d0d7de;padding-bottom:4px}
.box{background:#f6f8fa;border-left:4px solid #bf8700;padding:10px 14px;margin:14px 0}
table{border-collapse:collapse;width:100%;font-size:.9em}th,td{border:1px solid #d0d7de;padding:5px 8px;text-align:left;vertical-align:top}
th{background:#f6f8fa}.scroll{overflow-x:auto}.ok{color:#1a7f37;font-weight:600}.warn{color:#9a6700;font-weight:600}
.bad{color:#cf222e;font-weight:600}.how,.what{margin:6px 0;font-size:.93em}.how{color:#57606a}small{color:#57606a}"""

doc = """<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>FRED 宏观数据 12 个序列重新入库：验证报告（G211）</title><style>%s</style></head><body>
<h1>FRED 宏观数据 12 个序列重新入库：验证报告</h1>
<p><small>2026-12-21 · G211 · 研究员 spare-1 · 种类：新的入库（PR #391 的代码）加新的验证运行，本页数字都在 2026-12-21 当天算出；未做签收，未合并。</small></p>

<div class="box"><b>结论：数据层 WARN，可以请你签收；没有 FAIL 落在数据上。</b>
<ul>
<li>12 个序列已用新滞后重新入库（CPI 45→56，PCE 60→63，工业生产与零售 45→48，新屋开工 48→51，非农与失业率 38→40，GDP 120→121，Z.1 170→177）。可用日逐行等于“参考日 + 新滞后”（L4，12/12）。</li>
<li>验证工具的总状态显示 <b>FAIL</b>，原因只有一条：它的黄金值检查里有两条是 DGS10，而 DGS10 不在这次的清单里，读不到。这是工具只看最近一次清单的局限，不是数据问题；这 12 个序列自己的检查没有一个 FAIL。</li>
<li>修订：131 个观测值被 FRED 改了（Z.1 占 118 个，其中最大一笔 1.53%%；其余 13 个都在 2025-10 以后的月份，最大一笔是 2026-10 新屋开工的 2.06%%），没有删除。</li>
<li>已记录的任何结果和判定都不变；重跑才会看到不同的数字（表 6）。你签收之前 PR #391 不会合并。</li>
</ul></div>

<h2>表 1　逐项检查</h2>%s%s

<h2>表 2　每个序列：旧滞后、新滞后</h2>%s%s
<p><b>符号说明：</b></p>%s

<h2>表 3　自上一快照（2026-11-30）以来的修订</h2>%s%s

<h2>表 4　已知发布日核对：每个序列两个最坏的普通月份</h2>%s%s

<h2>表 5　停摆月份：滞后没有拉长</h2>%s%s

<h2>表 6　哪些已记录的结果在重跑时会读到不同的数字</h2>%s%s

<h2>没有解决的事（另立目标，不在这里改）</h2>
<ul>
<li><b>修订值 vs 首次公布值：</b>库里仍是 FRED 今天的修订值，只是日期改对了；只有首次公布的值（ALFRED）才能去掉这一层前视。</li>
<li><b>验证工具只检查最近一次清单：</b>这次清单换成了 12 个序列，其余 56 个序列（含 DGS10、DFF 等）这次没有被检查，也没有被改动。</li>
<li><b>15 个 OECD 序列（G168）没有登记滞后：</b>验证工具遇到它们会 KeyError；它们实际存的滞后是 45 天。</li>
<li><b>备份：</b>旧的干净文件和清单在湖里 <code>clean/fred/macro/global/native/_backup_before_g209_2026-12-21/</code>（含 SHA256SUMS），需要时可恢复旧快照；没有删除任何东西。</li>
</ul>
<p><small>复现：<code>compute.py</code> 和 <code>build_report.py</code> 在本页旁边；原始快照在 <code>raw/fred/macro/global/native/ingest=2026-12-21/</code>。</small></p>
</body></html>"""

sym = table(
    ["符号", "读作", "含义", "单位", "例子"],
    [
        [
            "可用日",
            "库里存的 value_available_at",
            "参考日加上登记的滞后，美东 09:00",
            "日历日",
            "2015-01-01 的 CPI：滞后 56 → 2015-02-26",
        ],
        ["滞后", "pit.py 里登记的天数", "从参考日（月初或季初）到我们认为数据已公布的天数", "日历日", "CPI 56 天"],
    ],
)
out = doc % (
    css,
    t1,
    note(
        "绿色“通过”是工具逐行检查后的结果；“WARN”是已知缺口，不是错误。",
        "这 12 个序列本身没有 FAIL；总状态 FAIL 来自工具读不到清单外的 DGS10。",
    ),
    t2,
    note(
        "旧滞后列是备份里存的，新滞后列是现在湖里存的，两列在每一行都是常数。",
        "湖里存的日期现在和 PR #391 的 pit.py 一致；以后读湖的复核、信号和 EDA 都用新滞后。",
    ),
    sym,
    t3,
    note(
        "“相对旧值”是修订后的值减旧值，除以旧值的绝对值。Z.1 的 118 个是每个季度历史估值的重估。",
        "修订都很小（最大 2.06% 是 2026-10 的新屋开工，初值被改）；它们是正常的宏观修订，不是入库出错。",
    ),
    t4,
    note(
        "真实首次发布日来自 G207（PR #390）对 ALFRED 的测量；最后一列比较的是新库存的可用日是否不早于它。",
        "新滞后下，决定每个滞后的那两个最坏普通月份都不再早于真实发布日；旧库存里它们早 1 到 11 天。",
    ),
    t5,
    note(
        "统计的是 2010 年以来被联邦停摆推迟发布的月份，且库里有值（CPI 与失业率缺 2025-10）。",
        "停摆月份仍然偏早：把滞后拉长到能盖住停摆，会让每个普通月份的值晚一个月才可用。这里不这样做；只有真实发布日能修好停摆月。",
    ),
    t6,
    note(
        "每行是一个已记录的结果；“重跑会怎样”是当它用新库存重跑时的变化。",
        "没有任何已记录的判定会变：滞后变长只会削弱信号，已记录的数字保持原样，重跑才写新版本。",
    ),
)
(HERE / "validation_report.html").write_text(out, encoding="utf-8")
print("wrote", HERE / "validation_report.html", len(out))
