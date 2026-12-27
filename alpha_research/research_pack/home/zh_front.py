"""The Chinese front of a report whose own text is English (G284).

Every page the owner opens starts in Chinese: the answer, then what was asked and what came out. The English original
stands below it, folded, with no number and no sentence changed. A front comes from one of three places:

* **a screen** (``report.md`` of a spec): written here by script, from the report's own tables, the dictionaries below
  and the card's Chinese line. Nothing is computed anew: a figure in the front is a figure of the report;
* **a formal review** (``report.md`` of a pool run, G287): written here by script too, from the run's own saved numbers
  beside it (``review_data.py``), with the return chart the card's cover shows;
* **an exploration** (``eda.md``): written by hand in ``eda_zh.md`` beside it (format: ``knowledge/studies/TEMPLATE.md``).
  :func:`number_problems` holds every number of it against ``eda.md`` and ``eda_results.json``.

A spec that reads exchange data (a futures curve, a futures return: found from its inputs, never from a list of cards)
gets a front in words only: such numbers are not written again anywhere.

Words: 通过 is kept for what may enter the pool (DX186), so a test is 达标 or 不达标. A gate says what it asks in one plain
sentence. A label that is not in a dictionary is shown as it is and named by :func:`unknown_labels`, which a test runs
over every saved report.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

CARDS_ZH = "alpha_research/research/cards_zh.yaml"
LUCK_T = 1.65  # a one-sided 5% test, the reading rule the pages use


@dataclass(frozen=True)
class Front:
    """The Chinese part of one page: Markdown, and the page's title."""

    title: str
    text: str  # Markdown, first line "# title"
    words_only: bool = False  # exchange data: no number, no picture
    unknown: Tuple[str, ...] = field(default=())  # labels without a Chinese name
    #: draws what stands where the text has a line that starts with CHART; the line names the data, so a page whose data
    #: changed is seen as old
    draw: Optional[Callable[[], str]] = field(default=None, compare=False)


CHART = '<div class="chart" data-of="'


# ---------------------------------------------------------------- dictionaries

#: naive baselines and books of a screen
BASELINES = {
    "equal_weight": "等权一直拿着",
    "inverse_vol": "波动小的多拿",
    "momentum_12_1": "追过去一年涨得多的",
    "reversal_1m": "买上个月跌得多的",
    "ts_momentum": "自己过去一年涨就拿、跌就不拿",
    "ungated": "不加开关的同一个做法",  # screen rule set 4, a spec with a `switch:` block
}
BOOKS = {
    "signal (net)": "按信号买高分、卖空低分",
    "equal_weight_long": "对照：等权一直拿着",
    "long_flat (net)": "只买不卖空，看跌就拿现金",
    "top_minus_ew_net": "买最高分的，减去等权一直拿着",
    "equal weight, same gate": "对照：等权拿着，也跟着同一个开关停",
}
#: screens whose signal has a score on part of the days only: the report's equal-weight book is held on those days alone
PART_OF_DAYS = {"rebalance_flow_6040_idea006": "只在每月最后五个交易日"}
#: the signal's own book where each fund is judged by itself: there are no high and low scores to choose between
EACH_ITSELF = "按信号买卖：看涨就买，看跌就卖空"
#: the books of a screen's replay
REPLAYED = {"signal": "按信号买卖", "long_flat": "只买不卖空"}
#: why the replay earns less than the books above it, where the card's backtest page has found it out
REPLAY_WHY = {
    "momentum_after_gain_xs_idea070": "回测页查过原因：只买 25 只那本，一部分是因为开关关掉以后，前面的算法还留着约四分之一的仓位，"
    "这里全部卖掉；其余是小账户的成本。按信号买卖那本，差的几乎都是成本。",
}
#: screens whose return chart was drawn at one risk (10% a year) before the as-run chart was kept beside it (G275, G276)
ONE_RISK = ("momentum_after_gain_xs_idea070",)
MEASURES = {
    "Sharpe": "夏普（每冒一份风险赚多少）",
    "CAGR": "年化收益（含现金利息）",
    "volatility": "波动（一年）",
    "max drawdown": "最大回撤",
}

#: what each signal does, in one or two sentences (key: signal_fn)
RULES = {
    "treasury_auction_cycle": "每只国债 ETF 只看自己期限的拍卖：拍卖前五个交易日看跌，拍卖当天和之后四天看涨；月底和非农公布前的日子不算。",
    "betting_against_beta": "给股票 ETF 排名，越不跟着大盘走的分数越高：买分数高的，卖空分数低的。",
    "breakout_multi": "看价格在最近一段高低区间里的位置，五种长短一起平均：靠近高点就多拿，靠近低点就少拿或卖空。",
    "commodity_curve_carry": "给五只商品 ETF 排名：近月合约比下一个月的贵得越多，分数越高。",
    "credit_equity_wedge": "信用利差很窄、股票估值却不高时，多拿股票、少拿公司债；反过来就相反。",
    "dollar_trend": "美元最近三个月走弱，就多拿美国以外的股票和新兴市场债；走强就相反。",
    "duration_carry_rolldown": "算出每只国债 ETF 每一份久期能收多少（票息加上曲线不动时的滚动收益），收得多的多拿。",
    "ewmac_multi": "拿快、慢两条均线比趋势，四种快慢一起平均：趋势向上就多拿，向下就少拿或卖空。",
    "issuance_private_absorption": "国债发行里要靠私人买家接的那一份，哪一段期限比自己的历史高得最多，就少拿那一段。",
    "lt_reversal_xs": "给各国股票 ETF 排名：过去五年里（不算最近一年）跌得越多，分数越高。",
    "xsmom_12_1_after_gain": "在 77 只股票 ETF 里买过去一年涨得多的、卖空涨得少的，但只在这种做法最近一个月赚钱时才做，否则空仓。",
    "oil_beta_diffusion": "先量出各国股市对油价有多敏感，再乘上最近一个月油价的涨跌，排名买卖。",
    "oil_shock": "油价最近一个月跌了，就多拿各国股票；涨了就少拿。",
    "policy_path_priced_change": "短期利率期货里算着要降息，就多拿国债；算着要加息，就少拿。",
    "rebalance_flow_6040": "只在每月最后五个工作日动手：这个月股票比债券涨得多，就少拿股票、多拿长期国债；反过来就相反。",
    "reserve_drain": "银行存在美联储的准备金一年里相对银行资产变多，就多拿股票和国债；变少就少拿。",
    "same_window_seasonality": "看每只股票 ETF 在往年同一段日子里的平均收益，减掉它自己平时的平均，排名买卖。",
    "stock_bond_corr_regime": "股票和国债最近半年反着走，就多拿国债；同涨同跌，就改拿黄金、商品和抗通胀债。",
    "stock_bond_hmm_regime": "让一个两种状态的统计模型猜股票和国债现在是反着走还是一起走：反着走就多拿国债，一起走就改拿黄金、商品和抗通胀债。",
    "trend_saturation": "趋势资金的仓位若已到自己一年里的最高，就反过来减；到了最低，就反过来加。",
    "tsmom_12_1": "每只 ETF 只跟自己比：过去一年（不算最近一个月）涨了就拿，跌了就卖空，波动大的少拿。",
    "vol_spike": "VIX 比自己过去一年的平常水平高得越多，越多拿股票。",
}
#: the same for the condition tests (key: the spec's folder)
GATES_OF = {
    "cond_rv_stress_gate_equity_rp": "五只股票 ETF 按风险均分着拿。标普最近一个月的波动冲到历史上最高的那一小段时，全部换成现金。",
    "cond_sbcorr_gate_6040_bond_leg": "股票六成、国债四成。股票和国债最近半年同涨同跌时，把国债那一份换成现金。",
    "cond_thresh_disp_gate_track_a_rp": "十八只 ETF 按风险均分着拿。各市场离自己的趋势触发点差不多远（历史上最挤的两成）时，只拿一半，其余放现金。",
    "cond_trend_gate_6040_equity_leg": "股票六成、国债四成。标普的趋势越弱，股票拿得越少，最少到零，省下的放现金；国债不动。",
    "cond_trend_gate_equity_rp": "五只股票 ETF 按风险均分着拿。哪一只的趋势弱，就少拿哪一只，最少到零，省下的放现金。",
    "cond_vix_term_gate_equity_rp": "五只股票 ETF 按风险均分着拿。一个月期的 VIX 比三个月期的高出一成以上时，全部换成现金。",
    "cond_vol_blend_track_a_rp": "十八只 ETF 按风险均分着拿。换一种量波动的办法来定仓位：七成看最近，三成看过去十年的平均。",
}
#: a dated note a report carries under its main result ("Note, 2026-12-23: …"), in Chinese: a correction of how the result
#: is read must stand in the part the owner reads. Key: (the spec's folder, the day of the note)
NOTES = {
    (
        "cond_trend_gate_equity_rp",
        "2026-12-23",
    ): "波动一样大，不等于股票拿得一样多。跟着大盘动的程度，加了开关的是 0.19，没加的是 0.32。"
    "调到一样多以后，大跌月份的好处几乎是零（每月 -0.04 个百分点，t 是 -0.2）。所以这个开关的作用主要是下跌时少拿股票。",
    (
        "cond_vol_blend_track_a_rp",
        "2026-12-23",
    ): "变差的那一点里，大约三分之一来自比较的方法，不是来自这种做法：它把闲钱放在现金基金里，收的利息比对照那本算的国库券利率略低。方向不变。",
    (
        "dollar_trend_idea051",
        "2026-12-23",
    ): "美元指数一周才公布一次，检验却当成第二天就知道，所以多数日子用早了。结果照样是负的，不达标的结论不变。",
    (
        "commodity_carry_xs_idea053",
        "2026-12-23",
    ): "白银和铜在九月和十二月的大部分日子没有读数，那些天的排名里就没有它们。每个月底都有，所以按月调仓的账不受影响。",
    (
        "credit_equity_wedge_idea017",
        "2026-12-27",
    ): "负号不是算错，也不是说反着用就对。规则偏向股票的日子里，之后一个季度股票跑赢两只公司债基金平均的有 66.8%；"
    "偏向公司债的日子里是 66.7%。两边一样，等于什么也没分出来。规则有 69% 的日子偏向公司债，而股票多数时候赢，所以平均下来是负数。",
}
_NOTE = re.compile(r"^Note, (20\d\d-\d\d-\d\d): ", re.M)
#: a line ``Correction, <day>: ...`` that a report carries under its table of books, in Chinese; the numbers are the report's
CORRECTIONS = {
    (
        "rebalance_flow_6040_idea006",
        "2026-12-24",
    ): "原来的表里，等权那一行只在有分数的那几天拿着，占全部日子的 27%。一直拿着的那一行是这次补上的，夏普是 0.75。"
    "门槛没有用到这两行，不达标的结论不变。",
    (
        "credit_equity_wedge_idea017",
        "2026-12-24",
    ): "表里把第一次买入以前的日子都当成零收益，占全部日子的 33%，所以收益和波动都偏小。"
    "从 2003 年 10 月第一次买入算起，等权一年赚 5.79%，夏普 0.60；按信号买卖一年亏 0.24%，夏普 -0.03。"
    "只买分数最高的那只，从 2004 年 2 月第一次买入算起，一年赚 5.28%，夏普 0.63（旧账，下面 12 月 27 日改正）。门槛没有用到这张表，不达标的结论不变。",
    (
        "credit_equity_wedge_idea017",
        "2026-12-27",
    ): "“只买分数最高的 1 只”原来记错了：一年赚 3.47%，波动 6.85%，夏普 0.51。两只公司债基金的分数永远一样，并列第一时旧账两只都没买，258 次调仓里有 155 次空着。"
    "表里最后两行已经换成各买一半以后的数；从 2004 年 2 月（旧账第一次买入）算起，一年赚 6.67%，夏普 0.61。"
    "高收益债基金 HYG 到 2007 年 4 月才有价格，在那以前给它的一半是空着的，没有收益。从 2007 年 4 月两只都有价格算起，一年赚 6.42%，夏普 0.57，旧账是 0.58。"
    "上面的图还是当时存下的旧账。门槛没有用到这本账，不达标的结论不变。",
    (
        "dollar_trend_idea051",
        "2026-12-27",
    ): "这两本账原来当成美元指数第二天就知道，其实美联储每周一才公布上一周的数，看早了几天。"
    "旧账是：按信号买卖一年赚 4.23%，波动 15.85%，夏普 0.27；只买不卖空一年赚 4.51%，波动 8.49%，夏普 0.53。"
    "表里这两行已经换成按公布日重做的数：夏普 0.18 和 0.40。"
    "上面的图、排序准不准的数字和“每年 6.58%”还是当时记下的，用的是看早了的日子；没过的检验不再重跑。门槛没有用到这张表，不达标的结论不变。",
    (
        "lt_reversal_country_idea062",
        "2026-12-24",
    ): "表里把第一次买入以前的日子都当成零收益，占全部日子的 17%，所以收益和波动都偏小。"
    "从 2001 年 3 月第一次买入算起，等权一年赚 7.73%，夏普 0.38；按信号买卖一年亏 2.35%，夏普 -0.33；"
    "只买分数最高的 7 只一年赚 5.48%，夏普 0.27。门槛没有用到这张表，不达标的结论不变。",
    (
        "seasonality_xs_idea056",
        "2026-12-24",
    ): "表里把每种做法第一次买入以前的日子都当成零收益，等权那行占 16%，按信号买卖那行占 25%，所以收益和波动都偏小。"
    "各自从第一次买入算起，等权（1998 年 1 月起）一年赚 6.62%，夏普 0.34；按信号买卖（2001 年 3 月起）一年亏 1.59%，夏普 -0.24；"
    "只买分数最高的 4 只一年赚 5.23%，夏普 0.26。门槛没有用到这张表，不达标的结论不变。",
    (
        "bab_equity_xs_idea008",
        "2026-12-24",
    ): "表里把第一次买入以前的日子都当成零收益，占全部日子的 11%，所以收益和波动都偏小。"
    "从 2001 年 1 月第一次买入算起，等权一年赚 6.76%，夏普 0.35；按信号买卖一年亏 1.66%，夏普 -0.23；"
    "只买分数最高的 4 只一年赚 6.48%，夏普 0.37。门槛没有用到这张表，不达标的结论不变。",
    (
        "stock_bond_hmm_regime_idea001",
        "2026-12-24",
    ): "表里把第一次买入以前的日子都当成零收益，占全部日子的 15%，所以收益和波动都偏小。"
    "从 2006 年 5 月第一次买入算起，等权一年赚 2.84%，夏普 0.35；按信号买卖一年亏 1.87%，夏普 -0.24；"
    "只买不卖空一年赚 1.57%，夏普 0.15。门槛没有用到这张表，不达标的结论不变。",
}
_CORRECTION = re.compile(r"^Correction, (20\d\d-\d\d-\d\d): ", re.M)
#: where the gain of a condition test comes from, told with its main result (numbers: ``results.md`` of the folder)
GAIN_FROM = {
    "cond_vix_term_gate_equity_rp": "这点好处全部来自两个月，2008 年 10 月和 2020 年 3 月。另外 19 个月开关没有动，两边拿的一样。"
    "209 个月末里它一共只关过 5 次，所以这个平均数靠不住。",
}

#: figures: file name (without .png) -> (title, how to read it)
FIGURES = {
    "ic": (
        "信号每天猜得准不准",
        "蓝线是最近一年的平均，红线是从头到当天的平均。0 是没有关系，长期在 0 上面才算有用。",
    ),
    "baselines": (
        "和现成的简单做法比，谁猜得更准",
        "从左到右：这条信号、等权一直拿着、波动小的多拿、追过去一年涨得多的。柱子越高越准，信号要高过旁边三根才有意思。",
    ),
    "folds": (
        "分成五段日子，每段准不准",
        "绿色在 0 以上，红色在 0 以下。五段都是绿的才叫稳。",
    ),
    "decay": (
        "信号放几天就不灵了",
        "横轴是信号出来以后隔了几个交易日才用。线在 0 以上才有用，掉得越快，越要赶着交易。",
    ),
    "cumulative": (
        "照着做，一路赚了多少",
        "每条线都调到一年 10% 的波动，冒的险一样大，才能直接比高低。都已减掉现金利息和成本。",
    ),
    "scores": (
        "每只基金每天得几分",
        "分数越高越想拿，低于 0 就是想少拿或卖空。看它变得快不快、是不是老偏在一边。",
    ),
    "gate": (
        "开关什么时候关",
        "1 是照常拿满，0 是全换成现金，中间是只拿一部分。看它关得多不多、是不是关在该关的时候。",
    ),
    "books": (
        "加不加开关，一块钱变成多少",
        "红线（gated）加了开关，蓝线（ungated）没加。两条都调到一年 10% 的波动，冒的险一样大，红线在上面才算有用。",
    ),
    "drawdown": ("从最高点跌下来多少", "红线（gated）加了开关，蓝线（ungated）没加。越往下，离前面的最高点越远；看红线的坑是不是浅一些。"),
    "crisis": (
        "最糟的五个月里各亏多少",
        "每组三根，从左到右：股债六四、没加开关的、加了开关的。加了开关的那根越短越好。",
    ),
    "native": (
        "按整股成交、每单收手续费，再算一遍",
        "review engine 是快的算法，native 是按整股一单一单成交的算法。同一种做法的两条线应该几乎重合，" "重合说明结果不是计算方式造成的。",
    ),
}
#: a condition whose switch is no switch: how to read its picture (key: the spec's folder)
GATE_HOW = {
    "cond_vol_blend_track_a_rp": "这里不是一开一关，而是一直在调。0.5 是和原来拿得一样多，高过 0.5 是多拿，低过是少拿。"
    "2020 年春天大多冲到 1 附近，等于多拿一倍。",
}
#: the raw inputs of a signal (``feature_*``), folded: name -> (title, how to read it)
FEATURES = {
    "conditioner_forecast": ("开关用的读数", "它越过事先写好的线，开关才动。"),
    "vix_levels": (
        "两种期限的 VIX",
        "一个月期的那条平时在下面，跑到三个月期上面就是市场在抢短期保险。",
    ),
    "rv_and_threshold": ("标普最近一个月的波动，和触发线", "蓝线碰到触发线，开关才关。"),
    "rho": ("股票和国债是同涨同跌还是反着走", "0 以下是反着走，国债能挡一挡；0 以上是一起走。"),
    "filtered_rho": ("统计模型估出来的股债关系", "0 以下是反着走，0 以上是一起走。"),
    "hmm_inputs": ("喂给统计模型的每日涨跌", "按各自最近的波动缩放过，两条线大小才可比。"),
    "trigger_distance": (
        "每只 ETF 离趋势触发点多远",
        "数字越小，离触发越近。",
    ),
    "dispersion": ("各市场的距离差多少", "线低，说明大家挤在差不多的位置。"),
    "curve": ("国债各期限的利率", "各条线拉开，说明长期利率比短期高得多。"),
    "carry": ("每只 ETF 的利率减去短期资金利率", "0 以上是拿着就有利息差可收。"),
    "rolldown": ("曲线不动时，顺着往下滚能赚多少", "0 以上是时间站在持有的一边。"),
    "momentum_12_1": ("每只基金过去一年的涨跌（不算最近一个月）", "越高，追涨的做法越想买它。"),
    "winners_minus_losers": (
        "最近一个月，追涨的做法赚还是亏",
        "0 以上才动手，0 以下就空仓。",
    ),
    "cycle_score": ("离拍卖多近，该看涨还是看跌", "拍卖前是负的，拍卖当天和之后几天是正的。"),
    "blocked_by_controls": ("哪些日子不算", "1 是月底或非农公布前，这一天没有分数。"),
    "fp_beta": ("每只基金多大程度跟着大盘走", "1 是和大盘一样；越低，这条规则越想买。"),
    "credit_spread": ("公司债比国债多付多少利息", "线越低，信用越贵。"),
    "equity_valuation": ("美国股票总市值和经济规模的比", "线越高，股票越贵。"),
    "wedge": ("信用和股票，谁更贵", "0 以上是信用更贵，该拿股票；0 以下相反。"),
    "supply": ("各期限最近一季发了多少国债", "线越高，要接的货越多。"),
    "fed_change": ("美联储最近一季买进或减掉多少", "0 以上是在买，0 以下是在减。"),
    "private_share": ("要靠私人买家接的那一份", "线越高，私人要接的越多。"),
    "lt_return": ("各国股市前几年的涨跌（不算最近一年）", "越低，这条规则越想买。"),
    "dollar_level": ("美元对一篮子货币的水平", "往上是美元走强。"),
    "oil_level": ("油价 ETF 的水平", "看信号算的那段涨跌从哪里来。"),
    "oil_move": ("最近一个月油价的涨跌", "0 以上是涨。"),
    "vix_level": ("VIX 的水平", "高出平常很多的那几段，就是信号最想买股票的时候。"),
    "month_to_date_drift": (
        "这个月股票比该有的六成多出多少",
        "0 以上是股票涨多了，月底要卖股票的人多。",
    ),
    "reserve_ratio": ("准备金占银行资产多少", "往下走就是市场里的钱在变紧。"),
    "n_years": ("算平均时用了几个往年", "年头越多，平均数越靠得住。"),
    "trend_position": ("趋势资金大概拿多少", "0 以上是多头，越高越满。"),
    "realized_vol": ("每只基金最近的波动", "波动大的，同样的分数会少拿一些。"),
    "priced_path_change": ("期货里算着的利率走向", "0 以上是算着要降，0 以下是算着要加。"),
}
_FEATURE_PATTERNS = (
    (
        re.compile(r"ewmac_(\d+)$"),
        "快线 {} 天的均线趋势",
        "0 以上是趋势向上，越高越强。",
    ),
    (
        re.compile(r"breakout_(\d+)$"),
        "在最近 {} 天高低区间里的位置",
        "0 以上是靠近高点，0 以下是靠近低点。",
    ),
    (
        re.compile(r"(CL|NG|GC|SI|HG)_carry$"),
        "{} 期货近月和下一个月的价差",
        "0 以上是近月更贵。",
    ),
)

#: input kinds that hold no exchange data; any other kind makes a front in words only
OPEN_KINDS = {
    "etf_bars",
    "fred",
    "macro_calendar",
    "treasury_auction_calendar",
    "treasury_auctions",
}
#: dataset names of a study that hold exchange data (``study.yaml``, ``inputs[].dataset``)
_EXCHANGE_SET = re.compile(
    r"^(databento/|cboe/|features/(options|futures)/|futures/|pysystemtrade/)", re.I
)


# ---------------------------------------------------------------- reading a report


Table = Tuple[List[str], List[List[str]]]


def _cells(row: str) -> List[str]:
    return [c.strip() for c in re.split(r"(?<!\\)\|", row.strip().strip("|"))]


def tables(report: str) -> List[Tuple[str, Table]]:
    """``(heading, (header, rows))`` for every table of a report, in order."""
    out: List[Tuple[str, Table]] = []
    heading, lines, i = "", report.splitlines(), 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("#"):
            heading = line.lstrip("#").strip()
        rule = lines[i + 1] if i + 1 < len(lines) else ""
        if line.startswith("|") and re.match(r"^\|(?:\s*:?-+:?\s*\|)+\s*$", rule):
            rows, j = [], i + 2
            while j < len(lines) and lines[j].startswith("|"):
                rows.append(_cells(lines[j]))
                j += 1
            out.append((heading, (_cells(line), rows)))
            i = j
            continue
        i += 1
    return out


def _table(report: str, heading: str, first: Optional[str] = None) -> Table:
    for at, (head, rows) in tables(report):
        if at == heading and (first is None or head[0] == first):
            return head, rows
    return [], []


def _num(text: str) -> Optional[float]:
    m = re.search(r"[-+−]?\d[\d,]*(?:\.\d+)?", text or "")
    return float(m[0].replace(",", "").replace("−", "-")) if m else None


def passed(report: str) -> Optional[bool]:
    """The verdict in the report's title; None when it has none."""
    m = re.search(r"^# .*screen: \*\*(PASS|FAIL)\*\*", report, re.M)
    return None if not m else m[1] == "PASS"


# ---------------------------------------------------------------- the gates


@dataclass(frozen=True)
class Gate:
    name: str
    asks: str
    needs: str
    got: str
    ok: bool
    why_not: str  # its words in the conclusion when it fails


def _names(text: str, unknown: List[str]) -> List[str]:
    out = []
    for name in re.split(r",\s*", text.split(":", 1)[-1].strip()):
        if name and name != "none":
            if name not in BASELINES:
                unknown.append(name)
            out.append(BASELINES.get(name, name))
    return out


def _percent(text: str) -> str:
    """A p-value as the report has it, read as a chance: 0.035 -> 3.5%."""
    v = _num(text)
    return text if v is None else f"{v * 100:.1f}%"


def gates(report: str) -> Tuple[List[Gate], List[str]]:
    """The verdict table in Chinese, and the labels this module does not know."""
    head, rows = _table(report, "Verdict")
    unknown: List[str] = []
    out: List[Gate] = []
    joint = next((r for r in rows if r[0] == "baseline rule" and "joint" in r[1]), None)
    for label, value, need, ok in (r[:4] for r in rows):
        good = ok == "yes"
        if label.startswith("BH-adjusted p"):
            out.append(
                Gate(
                    "不像碰巧",
                    "规则若其实没用，光靠运气也能做到这么好的机会有多大？同类想法试得越多，这里算得越严。",
                    f"不超过 {_percent(need)}",
                    _percent(value),
                    good,
                    "分不清是真有用还是碰巧",
                )
            )
        elif label == "beats every baseline":
            lost = _names(value, unknown)
            every = _names(need, unknown)
            many = {2: "两种", 4: "四种", 5: "五种"}.get(len(every), "三种")
            got = f"{many}都赢了" if good else f"没赢过：{'、'.join(lost)}"
            needs = f"{many}都要赢"
            if joint:
                needs = f"扣掉{many}做法能解释的，剩下的收益还要站得住（t 大于 1.645）"
                got = (
                    f"剩下的收益 t 只有 {joint[1].split()[-1]}"
                    if not good
                    else f"剩下的收益 t 是 {joint[1].split()[-1]}"
                )
            out.append(
                Gate(
                    "比简单做法好",
                    f"不用动脑筋的做法有{many}：{'、'.join(every)}。它比这些强吗？",
                    needs,
                    got,
                    good,
                    "没赢过不用动脑筋的简单做法",
                )
            )
        elif label == "IC half-life":
            days = _num(need)
            # "not defined (IC not positive)": it never guessed right, so there is nothing that could fade
            never = value.startswith("not defined") or _num(value) == 0
            if value.startswith(">"):
                got = "看了 126 个交易日，还没掉到一半"
            elif never:
                got = "一开始就没有猜对的本事，谈不上能用几天"
            else:
                got = f"{value.split()[0]} 个交易日"
            out.append(
                Gate(
                    "够耐用",
                    "信号的本事过几天会掉到一半？要撑得到下一次调仓。",
                    f"至少 {days:.0f} 个交易日" if days is not None else need,
                    got,
                    good,
                    "一开始就没有猜对的本事" if never else "信号还没等到下次调仓就不灵了",
                )
            )
        elif label == "non-overlapping t":
            out.append(
                Gate(
                    "去掉重复的日子还在",
                    "只挑互不重叠的日子再算一遍，效果还看得出来吗？",
                    f"t 至少 {need.lstrip('≥ ')}",
                    f"t 是 {value}",
                    good,
                    "去掉重复的日子就看不出效果",
                )
            )
        elif label.startswith("gated improves"):
            out.append(
                Gate(
                    "加了开关真的更好",
                    "两边波动调到一样大，加开关的那个好一点吗？",
                    "比不加的好",
                    "好一点" if good else "没有更好",
                    good,
                    "加了开关没有更好",
                )
            )
        elif label == "baseline rule":
            continue  # how a baseline is beaten: told in that gate's own row
        else:
            unknown.append(label)
            out.append(Gate(label, "（这一项还没有中文说明）", need, value, good, label))
    return out, unknown


# ---------------------------------------------------------------- the parts of the front


def _every(days: Optional[float]) -> str:
    return {1: "每天", 5: "每周", 21: "每月", 63: "每季"}.get(
        int(days or 0), f"每 {int(days or 0)} 个交易日"
    )


def _span(days: Optional[float]) -> str:
    return {
        1: "下一个交易日",
        5: "之后一周",
        21: "之后一个月",
        63: "之后一个季度",
    }.get(int(days or 0), f"之后 {int(days or 0)} 个交易日")


def _luck(t: Optional[float], first_gate_ok: bool = False, chance: str = "") -> str:
    """How a t reads. ``chance`` is the first gate's own answer, counted over every similar idea that was tried."""
    if t is None:
        return ""
    if t <= -LUCK_T:
        return "t 是负数，而且不小：信号说好的，后来多半反而差"
    if t < 0:
        # "the direction is reversed" read as an error, or as advice to do the opposite (the owner, 2026-12-27)
        return "这个数是负的，但跟碰运气分不开，不能说方向反了"
    if t < LUCK_T and first_gate_ok:
        return f"t 比常用的 {LUCK_T} 低一点，刚够过第一道门槛，不算强"
    if t < LUCK_T:
        return f"t 低于大约 {LUCK_T}，跟碰运气分不开"
    if not first_gate_ok and chance:
        return (
            f"单看这一次，t 高过大约 {LUCK_T}；但同类想法试过不止一种，都算上以后，"
            f"碰巧做到这么好的机会是 {chance}，还是分不清是不是碰运气"
        )
    return f"t 高过大约 {LUCK_T}，不太像碰运气"


def _spec_row(report: str, name: str) -> str:
    return next((r[1] for r in _table(report, "Spec")[1] if r[0] == name), "")


def _main_sentence(report: str, first_gate_ok: bool = False, chance: str = "") -> str:
    head, rows = _table(report, "Primary result")
    if not rows:
        return ""
    row = dict(zip(head, rows[0]))
    if head[0] == "metric":  # a condition
        t, n = _num(row["t"]), row["n"]
        value = _num(row["gated − ungated"])
        if value is None:
            return ""
        more = "多" if value >= 0 else "少"
        if "crisis_month_mean" in row["metric"]:
            text = (
                f"在股债六四组合最糟的那一成月份里（{n} 个月），加了开关平均每月"
                f"{'少亏' if value >= 0 else '多亏'} {abs(value)} 个百分点，t 是 {row['t']}"
            )
        else:
            text = f"加了开关，夏普{'高' if more == '多' else '低'} {abs(value)}，t 是 {row['t']}"
        return f"{text}。{_luck(t, first_gate_ok, chance)}。两边的波动已经调到一样大。"
    mean, t = rows[0][0], _num(row["NW t"])
    days = [
        _num(x) for x in _spec_row(report, "primary horizon / rebalance").split("/")
    ]
    ranked = "cross_sectional" in _spec_row(report, "scope / kind")
    what = "信号给的名次" if ranked else "信号指的方向"
    against = "名次" if ranked else "涨跌"
    # the pooled time-series measure has no upper end at 1, a rank correlation has
    scale = "1 是全对，0 是没关系" if ranked else "0 是没关系，正数是说对的时候多"
    return (
        f"{what}和{_span(days[0])}真实{against}的吻合度平均是 {mean}（{scale}），"
        f"t 是 {row['NW t']}。{_luck(t, first_gate_ok, chance)}。"
    )


#: a report's own note on a control that the same gate switches off
_ALWAYS_HELD = re.compile(
    r"The (\d+) funds held at equal weight all the time have a Sharpe of ([\d.]+) above cash \(backtest page\); "
    r"top_(\d+) has ([\d.]+)\.(?!\d)"
)


#: the correction of a report whose equal-weight row is held on part of the days: the same funds held all the time
_HELD_ALL = re.compile(
    r"held at equal weight all the time earn (\S+%) a year at (\S+%) volatility, Sharpe ([\d.]+)\.(?!\d)"
)

#: the correction of a report whose books were booked wrong: the two rows of the table with the fault mended
_REBOOKED = re.compile(
    r"^Correction, 20\d\d-(\d\d)-(\d\d): .*?\b(top_\d+|signal) earns (\S+%), (\S+%), (\S+) in this table and "
    r"(top_minus_ew_net|long_flat) (\S+%), (\S+%), (-?[\d.]+);",
    re.M,
)


def _rebooked(report: str) -> Dict[str, Tuple[str, str, str, str]]:
    """row of the table of books -> (return, volatility, Sharpe, the day in Chinese) after a later correction."""
    m = _REBOOKED.search(report)
    if not m:
        return {}
    day = f"{int(m[1])} 月 {int(m[2])} 日"
    return {
        f"{m[3]} (net)": (m[4], m[5], m[6], day),
        m[7] + ("" if m[7].endswith("_net") else " (net)"): (m[8], m[9], m[10], day),
    }


def _books(report: str, unknown: List[str], folder: str = "") -> List[str]:
    head, rows = _table(report, "Books", "book")
    out: List[str] = []
    alone = "time_series" in _spec_row(report, "scope / kind")
    mended = _rebooked(report)
    if rows:
        out += ["| 做法 | 年化收益 | 波动 | 夏普 |", "|---|---|---|---|"]
        for name, ret, vol, sharpe in (r[:4] for r in rows):
            top = re.fullmatch(
                r"top_(\d+)( \(net\)| minus equal weight, same gate)", name
            )
            zh = BOOKS.get(name)
            if alone and name == "signal (net)":
                zh = EACH_ITSELF
            if name == "equal_weight_long" and folder in PART_OF_DAYS:
                zh = f"对照：等权拿着，但{PART_OF_DAYS[folder]}"
            if top:
                zh = f"只买分数最高的 {top[1]} 只"
                zh += "，减去上面那个对照" if "minus" in top[2] else ""
            if zh is None:
                unknown.append(name)
            if name in mended:
                ret, vol, sharpe, day = mended[name]
                zh = f"{zh or name}（{day}改正）"
            out.append(f"| {zh or name} | {ret} | {vol} | {sharpe} |")
            whole = _HELD_ALL.search(report) if name == "equal_weight_long" else None
            if whole:
                out.append(f"| {BOOKS[name]} | {' | '.join(whole.groups())} |")
        out += [
            "",
            "收益都已减掉现金利息和交易成本，所以 0 就等于只拿现金。夏普是每冒一份风险赚多少，越高越好。",
        ]
        always = _ALWAYS_HELD.search(report)
        if always:
            n, ew, k, own = always.groups()
            word = "高" if _num(ew) > _num(own) else "低"
            out += [
                "",
                f"表里的等权也会跟着开关停。{n} 只基金一直等权拿着、从不停，夏普是 {ew}（数字来自回测页），比只买 {k} 只的 {own} {word}。",
            ]
    head, rows = _table(report, "Books", "")
    if rows and "gated (vol-matched)" in head:
        a, b = head.index("ungated (vol-matched)"), head.index("gated (vol-matched)")
        out += ["| | 不加开关 | 加开关 |", "|---|---|---|"]
        for r in rows:
            if r[0] not in MEASURES:
                unknown.append(r[0])
            out.append(f"| {MEASURES.get(r[0], r[0])} | {r[a]} | {r[b]} |")
        out += ["", "两边已经调到一样的波动，可以直接比。"]
    return out


def _against_cash(report: str) -> List[str]:
    """The strategy beside a plain hold that follows the market as much as it does (DX93), when the report has it."""
    for _, (head, rows) in tables(report):
        if not head[0].startswith("Raw, against cash"):
            continue
        out = [
            "| 做法 | 夏普 | 年化收益（含现金利息） | 最大回撤 |",
            "|---|---|---|---|",
        ]
        for r in rows:
            m = re.match(r"Same-beta hold: (.+) × SPY \+ (.+) × cash", r[0])
            short = m is not None and m[1].startswith("-")
            name = (
                f"对照：卖空 {m[1][1:]} 份标普，拿 {m[2]} 份现金"
                if short
                else f"对照：{m[1]} 份标普加 {m[2]} 份现金"
                if m
                else "加了开关的组合，扣掉成本"
                if "conditional screen" in report[:400]
                else "照规则只买不卖空，扣掉成本"
            )
            out.append(f"| {name} | {r[1]} | {r[2]} | {r[3]} |")
        return out + [
            "",
            "对照组合跟着大盘走的程度和这条规则一样。规则要比它好，才算有自己的本事。",
        ]
    return []


def _legend(report: str, name: str, folder: str = "") -> str:
    """What the English names in the legend of the cumulative picture stand for."""
    if name != "cumulative":
        return ""
    rows = _table(report, "Books", "book")[1]
    gated = any(row[0] == "equal weight, same gate" for row in rows)
    held = "equal_weight 是等权一直拿着"
    if gated:
        held = "equal_weight 是等权拿着，也跟着同一个开关停"
    elif folder in PART_OF_DAYS:
        held = f"equal_weight 是等权拿着，但{PART_OF_DAYS[folder]}"
    again = {row: "（旧账，记错了，见下面的补充）" for row in _rebooked(report)}
    words = [f"signal 是按信号买卖{again.get('signal (net)', '')}", held]
    for row in rows:
        book, old = row[0].replace(" (net)", ""), again.get(row[0], "")
        top = re.fullmatch(r"top_(\d+)", book)
        if top:
            words.append(f"{book} 是只买分数最高的 {top[1]} 只{old}")
        elif book == "long_flat":
            words.append(f"long_flat 是只买不卖空，看跌就拿现金{old}")
    return f"图里的英文：{'；'.join(words)}。"


def _replay(report: str) -> str:
    """How to read the replay picture of a screen: its lines are two books, both share by share, not two ways to count;
    empty for a condition, whose picture has both."""
    head, rows = _table(
        report, "Native replay (diagnostic, not part of the verdict)", ""
    )
    by = {r[0]: r[1:] for r in rows}
    fast, slow = by.get("Sharpe, vectorized (excess)"), by.get(
        "Sharpe, native (excess)"
    )
    if not fast or not slow:
        return ""
    said, kept = [], []
    for book, a, b in zip(head[1:], fast, slow):
        top = re.fullmatch(r"top_(\d+)", book)
        zh = f"只买分数最高的 {top[1]} 只" if top else REPLAYED.get(book, book)
        said.append(f"{zh}（{book}）的夏普从 {a} 变成 {b}")
        kept.append((_num(b) or 0.0) >= 0.5 * (_num(a) or 0.0))
    end = "几乎没变，前面的结果不是计算方式造成的。" if all(kept) else "少了一半以上：照真实下单的方式做，前面那些数字拿不到。"
    return f"两条线是两种做法，都按整股一单一单成交，本金不大。这样算，{'；'.join(said)}。{end}"


def _figure(name: str) -> Optional[Tuple[str, str]]:
    """``(title, how to read it)`` of one figure of a report, None for a figure this module does not know."""
    if name in FIGURES:
        return FIGURES[name]
    if name.startswith("feature_"):
        key = name[len("feature_") :].rsplit(".", 1)[-1]
        if key in FEATURES:
            return FEATURES[key]
        for pattern, title, how in _FEATURE_PATTERNS:
            m = pattern.fullmatch(key)
            if m:
                return title.format(m[1]), how
    return None


def figures(report: str) -> List[str]:
    """The names (without ``.png``) of the figures of a report, in order."""
    return re.findall(r"!\[[^\]]*\]\(report_assets/([^)]+)\.png\)", report)


def _picture(name: str, got: Tuple[str, str], level: str = "###") -> List[str]:
    title, how = got
    return [
        f"{level} {title}",
        "",
        f"![{title}](report_assets/{name}.png)",
        "",
        f"怎么看：{how}",
        "",
    ]


# ---------------------------------------------------------------- the front of a screen


def _notes(
    report: str, folder: str, unknown: List[str], corrections: bool = False
) -> List[str]:
    """The dated notes of a report in Chinese, or its dated corrections of the table of books; one without its Chinese
    line is named in ``unknown``."""
    out: List[str] = []
    line, said = (_CORRECTION, CORRECTIONS) if corrections else (_NOTE, NOTES)
    for day in line.findall(report):
        words = said.get((folder, day))
        if words is None:
            unknown.append(f"{'correction' if corrections else 'note'} {day}")
            words = "报告在这一天加了一条说明，还没有中文，见下面的原文。"
        out += [f"{day} 补充：{words}", ""]
    return out


def spec_of(folder: Path) -> Tuple[Optional[Path], dict]:
    from alpha_research.research_pack.home import reports

    for name in ("signal.yaml", "condition.yaml"):
        file = folder / name
        if file.is_file():
            return file, reports._yaml(file.read_text(encoding="utf-8"))
    return None, {}


def _closed(inputs: object) -> bool:
    return any(
        isinstance(i, dict) and str(i.get("kind")) not in OPEN_KINDS
        for i in (inputs if isinstance(inputs, list) else [])
    )


def reads_exchange_data(folder: Path) -> bool:
    """True when a spec reads exchange data: one of its inputs is of a kind that is not on the open list, itself or
    through a signal its conditioner uses. No spec file at all counts as exchange data: then nothing is known.
    """
    file, spec = spec_of(folder)
    if file is None or not spec:
        return True
    if _closed(spec.get("inputs")):
        return True
    cond = spec.get("conditioner")
    if not isinstance(cond, dict):
        return False
    if _closed(cond.get("inputs")):
        return True
    used = {
        str(s.get("signal")) for s in cond.get("signals") or [] if isinstance(s, dict)
    }
    for other in folder.parent.parent.glob("signals/*/signal.yaml"):
        _, sig = spec_of(other.parent)
        if sig.get("signal_fn") in used and _closed(sig.get("inputs")):
            return True
    return False


def _card_words(card: str, root: Path) -> Tuple[str, str]:
    """``(short name, Chinese line)`` of a card."""
    from alpha_research.research_pack.home import mdhtml, reports

    file = root / CARDS_ZH
    entry = (
        reports._yaml(file.read_text(encoding="utf-8")).get(card)
        if file.is_file()
        else None
    )
    line = str(entry.get("zh", "")) if isinstance(entry, dict) else ""
    return (mdhtml.short_name(line) if line else ""), line


#: what the returns of the books are measured against, for the screens whose front shows words only (the books table
#: of those pages stays in the English text, which says nothing about cash). No number.
BASIS_SAID = {
    "commodity_carry_xs_idea053": "下面原文里账本的几行：只做多的几行，收益和夏普是扣掉现金利息以后的；多空的信号账本不占本金。",
    "policy_path_zq_idea050": "下面原文里账本的几行，收益和夏普都是扣掉现金利息以后的。",
}


#: the Chinese twin of research_pack/report.py BOOKS_COUNT; on the front of every report that carries that sentence
_BOOKS_COUNT_EN = "are no rival to beat"
BOOKS_COUNT_ZH = "收益和夏普都先扣掉现金利息。几种做法冒的险不一样大，比好坏只看夏普。" "这里不比高低，因为对照没有扣成本，只用来看收益从哪里来。"


#: the sentence of research_pack/condition_pack.py; the front then declares the rival (guard E-09)
RIVAL_EN = "The rival is the same book without the gate"


def _condition_rival(report: str) -> str:
    """The rival of a conditional screen in Chinese, with the days of the report; empty on reports before 2026-12-24."""
    days = re.search(r"^\| window \| (\S+) → (\S+)", report, re.M)
    if RIVAL_EN not in report or not days:
        return ""
    return (
        f"对手：不加开关的同一本账；同样的日子：{days[1]} 到 {days[2]}；同样的成本：两本用同一张成本表；"
        "同样的现金利息：两本的夏普都先扣掉现金利息；同样的波动：波动大的那本换一部分成现金，调到一样；"
        "为什么拿它来比：两本只差这个开关。调到同样波动的两列才是比高低用的。"
    )


def screen_front(report: str, folder: Path, root: Path) -> Optional[Front]:
    """The front of one ``report.md``; None when the file is not a recorded screen (no verdict in its title)."""
    from alpha_research.research_pack.home import mdhtml, reports

    ok = passed(report)
    if ok is None:
        return None
    _, spec = spec_of(folder)
    condition = "conditioner" in spec or "conditional screen" in report[:400]
    card = mdhtml._card_of(folder.relative_to(root).as_posix(), root)
    short, line = _card_words(card, root)
    named = [reports.NAME.match(f.name) for f in sorted(folder.glob("*_筛选.html"))]
    short = next((m["short"] for m in named if m), short)  # the page's own short name
    words_only = reads_exchange_data(folder)
    got, unknown = gates(report)
    failed = [g for g in got if not g.ok]

    name = " ".join(x for x in (card, short) if x) or folder.name
    asked = "当开关用，过一遍门槛" if condition else "一条规则过一遍门槛"
    title = f"{name}：{asked}"
    out = [f"# {title}", ""]
    if ok:
        out.append("结论：检验达标。")
    else:
        out.append(f"结论：检验不达标。{'；'.join(g.why_not for g in failed)}。")
    out.append("")
    if line:
        out += [f"想法：{line.rstrip('。')}。", ""]
    rule = (
        GATES_OF.get(folder.name)
        if condition
        else RULES.get(str(spec.get("signal_fn")))
    )
    if rule:
        when = "每月" if condition else _every(_num(str(spec.get("rebalance_days", 21))))
        out += [f"照着做的规则：{rule}{when}调一次仓。", ""]

    out += ["## 每道门槛问什么", ""]
    if words_only:
        out += ["| 门槛 | 问的是什么 | 达不达标 |", "|---|---|---|"]
        out += [f"| {g.name} | {g.asks} | {'达标' if g.ok else '不达标'} |" for g in got]
        out += [
            "",
            "这条规则用了交易所的期货数据，授权不许再写出来，所以这里只写文字。数字见下面的原文。",
            "",
            *([BASIS_SAID[folder.name], ""] if folder.name in BASIS_SAID else []),
            *([BOOKS_COUNT_ZH, ""] if _BOOKS_COUNT_EN in report else []),
            *_notes(report, folder.name, unknown),
            *_notes(report, folder.name, unknown, corrections=True),
        ]
        text = "\n".join(out) + _card_link(card, ok)
        return Front(title, text, True, tuple(unknown))
    out += ["| 门槛 | 问的是什么 | 要求 | 实际 | 达不达标 |", "|---|---|---|---|---|"]
    out += [
        f"| {g.name} | {g.asks} | {g.needs} | {g.got} | {'达标' if g.ok else '不达标'} |"
        for g in got
    ]
    out.append("")
    main = _main_sentence(
        report, bool(got) and got[0].ok, got[0].got if got else ""
    ) + GAIN_FROM.get(folder.name, "")
    notes = _notes(report, folder.name, unknown)
    if main or notes:
        out += ["## 主要结果", "", *([main, ""] if main else []), *notes]

    have = figures(report)
    first = next((n for n in ("cumulative", "books") if n in have), None)
    if first:
        title_of, how = FIGURES[first]
        if f"{first}_raw" not in have and folder.name not in ONE_RISK:
            # an older picture: its lines are not at one risk
            how = "每条线冒的险不一样大，线高不等于更好，要连下面表里的波动和夏普一起看。"
        out += _picture(first, (title_of, how + _legend(report, first, folder.name)))
    books = _books(report, unknown, folder.name)
    fixed = _notes(report, folder.name, unknown, corrections=True)
    if books or fixed:
        out += ["### 几种做法各赚多少", "", *books, ""]
        out += [BOOKS_COUNT_ZH, ""] if _BOOKS_COUNT_EN in report else []
        rival = _condition_rival(report)
        out += [rival, ""] if rival else []
        out += fixed
    cash = _against_cash(report)
    if cash:
        out += ["### 和一直拿标普加现金比", "", *cash, ""]

    rest, raw = [], []
    for n in dict.fromkeys(have):
        if n == first or n.endswith("_raw"):
            continue  # the as-run picture stays in the original: its lines do not carry the same risk
        fig = _figure(n)
        if fig is None:
            unknown.append(f"figure {n}")
            continue
        if n == "native":
            said = _replay(report)
            fig = (fig[0], said + REPLAY_WHY.get(folder.name, "") if said else fig[1])
        if n == "gate":
            fig = (fig[0], GATE_HOW.get(folder.name, fig[1]))
        (raw if n.startswith("feature_") or n == "scores" else rest).append((n, fig))
    if rest:
        out += ["## 其他几张图", ""]
        for n, fig in rest:
            out += _picture(n, fig)
    if raw:
        out += ["<details><summary>信号是怎么算出来的（图）</summary>", ""]
        for n, fig in raw:
            out += _picture(n, fig)
        out += ["</details>", ""]
    return Front(title, "\n".join(out) + _card_link(card, ok), False, tuple(unknown))


def _card_link(card: str, ok: bool) -> str:
    note = "达标只说明这一次统计检验没被挡下，不等于可以进策略池。" if ok else ""
    if not card:
        return f"\n{note}\n" if note else ""
    return (
        f"\n## 现在怎么定的\n\n{note}这一页是当时那一次检验。这张卡现在的决定以"
        f"[{card} 的卡片页](/topic/{card})为准。\n"
    )


def unknown_labels(report: str, folder: Path, root: Path) -> Tuple[str, ...]:
    front = screen_front(report, folder, root)
    return front.unknown if front else ()


# ---------------------------------------------------------------- the front of a formal review

#: what a reviewed book does: (in a few words, the rule in full, how it relates to the card it sits on); key: strategy id
REVIEWED = {
    "rp_trend_book_v1": (
        "旧底仓把股票、国债、公司债、抗通胀债和商品尽量按风险均分着拿，趋势弱的少拿",
        "十八只 ETF 分成五类：股票、国债、公司债、抗通胀债、商品。先让五类担的风险尽量一样大，每只最多占四分之一。"
        "再看每只自己的趋势：不向上就不拿，越强拿得越多，没拿的那部分放短期国库券。"
        "每月调一次。从最高点跌一成先减半，跌两成先全部卖掉。",
        "这本账是把这张卡的趋势开关装到一个股票、债券、商品的组合上。单独检验时达标的，是装在五只股票 ETF 上的那一版。",
    ),
}
#: the parameters a review turns up and down
KNOBS = {
    "vol_target": "目标波动",
    "gross_max": "总仓位上限",
    "vol_window": "量波动看几天",
    "cov_window": "量各类怎么一起动看几天",
    "max_weight": "单只 ETF 上限",
}
#: why the check of the prices stopped a review
DATA_FAULTS = {
    "extreme_returns": "有 {n:.0f} 天的涨跌大得不像真的（超过 25%），可能是拆股或分红没调好",
    "missing_bars": "缺了 {n:.0f} 天的价格",
    "stale_prices": "有 {n:.0f} 天价格一动不动",
}
#: a fault whose cause the data tracker has on record: (instrument, check, how many days) -> its words. Any other fault
#: gets the words above and the advice to look into it. CPER: issues ETF-KI-2 and ETF-KI-7 of docs/data/DATA_TRACKER.md
KNOWN_FAULTS = {
    ("CPER", "extreme_returns", 4): "有两天的报价是错的（2014-12-04 和 2015-02-02，当天没有成交），各造成一跌一涨，"
    "所以有 4 天的涨跌大得不像真的（超过 25%）。{held}到 2026-12-24 价格还没改好，改好之前，新的评审也会被这道检查挡住",
}


def _years(days: float) -> str:
    return f"约 {days / 252:.0f} 年"


def _month(day: str) -> str:
    return f"{day[:4]} 年 {int(day[5:7])} 月"


def _review_gate(name: str, g: dict, tried: int) -> Optional[Gate]:
    """One gate or kill line of a review in plain words; None for a name this module does not know."""
    ok = bool(g["passed"]) if "passed" in g else not g.get("breached")
    v, need = g.get("value"), g.get("threshold")

    def pct(x, digits: int = 0) -> str:
        return "没算出来" if x is None else f"{x * 100:.{digits}f}%"

    def num(x, digits: int = 2) -> str:
        return "没算出来" if x is None else f"{x:.{digits}f}"

    if name == "psr":
        return Gate(
            "不像碰巧",
            "真实的夏普大于 0，有多大把握",
            f"至少 {pct(need)}",
            pct(v, 1),
            ok,
            f"夏普真的大于 0 的把握只有 {pct(v)}，要 {pct(need)}",
        )
    if name == "dsr":
        return Gate(
            "不是挑出来的",
            f"前后试了 {tried} 种做法，试得多总会碰上一个好看的。扣掉这份运气，还有多大把握",
            f"至少 {pct(need)}",
            pct(v, 1),
            ok,
            f"试了 {tried} 种做法，扣掉挑选的运气，把握只有 {pct(v)}，要 {pct(need)}",
        )
    if name == "minbtl":
        return Gate(
            "日子够长",
            f"试了 {tried} 种做法，要多长的历史才排得掉运气",
            f"至少 {need:,.0f} 个交易日（{_years(need)}）",
            f"{v:,.0f} 个（{_years(v)}）",
            ok,
            f"历史不够长：试了 {tried} 种做法，要{_years(need)}才排得掉运气，只有{_years(v)}",
        )
    if name == "cost_survival":
        k = g.get("at_multiplier") or 2
        return Gate(
            "成本翻倍还赚",
            f"交易成本涨到 {k:g} 倍，还赚不赚得过现金",
            "夏普大于 0",
            f"夏普 {num(v)}",
            ok,
            f"成本涨到 {k:g} 倍就不赚了",
        )
    if name == "correlation":
        return Gate(
            "和池里的不重样",
            "和池里在用的策略，每天的涨跌像不像",
            f"相关不超过 {num(need, 1)}",
            "池里没有在用的策略可比，算达标" if v is None else num(v),
            ok,
            f"和池里的策略太像，相关 {num(v)}",
        )
    if name == "spanning_alpha":
        more = g.get("alpha_annual")
        return Gate(
            "有自己的本事",
            "扣掉“等权拿同一批 ETF”和标普能解释的部分，还剩不剩收益（t 值越大，越不像碰巧）",
            f"t 值至少 {num(need)}",
            f"t 值 {num(v)}" + (f"，每年多赚 {pct(more, 1)}" if more is not None else ""),
            ok,
            "扣掉简单做法能解释的部分，剩下的收益分不清是不是碰巧",
        )
    if name == "standalone_sharpe":
        return Gate(
            "单独拿着也值",
            "每冒一份风险赚多少（夏普）",
            f"至少 {num(need, 1)}",
            num(v),
            ok,
            f"夏普只有 {num(v)}，要 {num(need, 1)}",
        )
    if name == "max_drawdown":
        asks = "从最高点最多跌多少"
        if g.get("rule") == "relative_long_only":
            asks += "（只做多的账，要比参照多跌很多才算不达标）"
        return Gate(
            "跌得不太深",
            asks,
            f"不超过 {pct(abs(need))}",
            pct(abs(v), 1),
            ok,
            f"最多跌了 {pct(abs(v), 1)}，线是 {pct(abs(need))}",
        )
    if name == "cost_3x_sharpe":
        return Gate(
            "成本三倍也不亏",
            "交易成本涨到 3 倍，还赚不赚得过现金",
            f"夏普不低于 {need:g}",
            f"夏普 {num(v)}",
            ok,
            "成本涨到 3 倍就亏了",
        )
    if name == "is_oos_ratio":
        later = "留着没看的那段日子" if g.get("input") else "后来的几段日子"
        whole = "用来定规则的那段" if g.get("input") else "全程"
        return Gate(
            "后来没变差",
            f"{later}的夏普，是{whole}的百分之几",
            f"至少 {pct(need)}",
            pct(v),
            ok,
            f"{later}变差了，夏普只有{whole}的 {pct(v)}，要 {pct(need)}",
        )
    return None


def review_gates(said: dict) -> Tuple[List[Gate], List[str], int]:
    """(every gate and kill line of a review, the names this module does not know, how many of them are kill lines)."""
    tried = said["battery"].get("n_trials_declared") or 1
    out: List[Gate] = []
    unknown: List[str] = []
    kills = 0
    for name, g in [*said["gates"].items(), *said["kills"].items()]:
        got = _review_gate(name, g, tried)
        if got is None:
            unknown.append(f"gate {name}")
            ok = bool(g["passed"]) if "passed" in g else not g.get("breached")
            told = [str(g.get("threshold")), str(g.get("value"))]
            got = Gate(name, name, *told, ok, f"{name} 不达标")
        kills += "breached" in g
        out.append(got)
    return out, unknown, kills


def _data_faults(said: dict, unknown: List[str]) -> Tuple[List[str], bool]:
    """(What the check of the prices found wrong, one phrase an instrument; whether a cause is still to be found)."""
    from knowledge.shared.book_chart import etf_labels

    labels, out, open_ = etf_labels(), [], False
    for f in said.get("failed_checks") or []:
        ticker, check, n = (
            str(f.get("ticker")),
            str(f.get("check")),
            float(f.get("value") or 0),
        )
        name = labels.get(ticker, {}).get("label", "")
        known = KNOWN_FAULTS.get((ticker, check, int(n)))
        if known:
            share = (said.get("mean_weights") or {}).get(ticker)
            held = "" if share is None else f"这本账平均只拿 {share * 100:.1f}% 的{name}，影响很小。"
            out.append(f"{name}（{ticker}）{known.format(held=held)}")
            continue
        open_, words = True, DATA_FAULTS.get(check)
        if words is None:
            unknown.append(f"data check {check}")
            words = str(f.get("message")).replace("{", "{{").replace("}", "}}")
        out.append(f"{name}（{ticker}）{words.format(n=n)}")
    return out, open_


def _rule_at_work(said: dict, made: dict, c) -> str:
    """What the limits of the rule came to in this run: the volatility asked for and reached, and whether the drawdown rule
    ever acted. The chart is at 10% volatility, so its falls are deeper than the ones the rule looks at.
    """
    from alpha_research.research_pack.home import page

    limits, got = made.get("params") or {}, said["metrics"]
    drawn = c.same_vol and c.mult is not None and c.drawn_dd is not None
    out = ""
    if limits.get("vol_target") and limits.get("gross_max") and got.get("volatility"):
        out += f"目标是一年波动 {limits['vol_target'] * 100:.0f}%，总仓位最多 {limits['gross_max']:g} 倍。"
        out += f"实际波动只有 {got['volatility'] * 100:.1f}%"
        out += f"，所以图里放大了 {c.mult:.2f} 倍才好比。" if drawn and c.mult > 1 else "。"
    days = said.get("drawdown_rule_days") or {}
    if days and not days.get("half") and not days.get("flat"):
        out += f"这本账自己最多只跌过 {abs(got['max_drawdown']) * 100:.1f}%，跌了就减仓的规则一次也没用上"
        out += f"；图里的 {page._pct(c.drawn_dd)} 是放大以后的数。" if drawn else "。"
    return out


def _review_answer(said: dict, gates: Sequence[Gate], brief: str, span) -> str:
    """The answer in three sentences: what the book is, what the review measured, and what is missing before paper."""
    lost = sum(not g.ok for g in gates)
    asked = (
        f"总评审用 {_month(span[0])}到 {_month(span[1])}的行情从头算了一遍，看它能不能上模拟盘"
        if span[0]
        else "总评审把它从头算了一遍，看它能不能上模拟盘"
    )
    forced = said["verdict"] == "FORCED"
    if lost:
        end = f"结果不达标，{len(gates)} 道门槛里有 {lost} 道没达到"
    elif forced:
        end = "门槛都达到了，但这次结论不算数"
    elif said["verdict"] == "PASS":
        end = f"结果达标，{len(gates)} 道门槛都达到"
    else:
        end = "结果还没达标，原因见下面的原文"
    if forced:
        end += "，数据检查也是跳过去的" if said.get("failed_checks") else "，前置检查也是跳过去的"
    if said["verdict"] == "PASS":
        then = "下一步是决定要不要上模拟盘"
    elif "KILL" in (said["verdict"], said.get("gate_verdict")):
        then = "碰到了放弃线，照规矩这本账该放弃或者重做，现在不能上模拟盘"
    else:
        then = "补齐这些、再评审一次之前，不能上模拟盘"
    return f"结论：{brief}。{asked}。{end}。{then}。"


def _cost_table(said: dict) -> List[str]:
    rows = said.get("cost") or []
    if not rows:
        return []
    out = [
        "### 成本再高一些会怎样",
        "",
        "| 成本 | 每次买卖付多少 | 夏普 | 一年赚多少 |",
        "|---|---|---|---|",
    ]
    out += [
        f"| {r['cost_multiplier']:g} 倍 | {r['cost_bps'] / 100:.2f}% | {r['sharpe_ratio']:.2f} | "
        f"{r['annualized_return'] * 100:.1f}% |"
        for r in rows
    ]
    first, last = rows[0], rows[-1]
    return [
        *out,
        "",
        f"怎么看：成本从 {first['cost_multiplier']:g} 倍涨到 {last['cost_multiplier']:g} 倍，夏普从 "
        f"{first['sharpe_ratio']:.2f} 降到 {last['sharpe_ratio']:.2f}。",
        "",
    ]


def _knob_table(said: dict, unknown: List[str]) -> List[str]:
    rows = said.get("params") or []
    base = said["metrics"].get("vectorized_sharpe_ratio")
    if not rows or base is None:
        return []
    scales = sorted({r["scale"] for r in rows})
    below, above = [x for x in scales if x < 1], [x for x in scales if x > 1]
    names = list(dict.fromkeys(r["param"] for r in rows))
    at = {(r["param"], r["scale"]): r["sharpe_ratio"] for r in rows}

    def cells(name: str, group: Sequence[float]) -> List[str]:
        got = [at.get((name, x)) for x in group]
        return ["—" if v is None else f"{v:.2f}" for v in got]

    head = ["改哪个数", *[f"调到 {x * 100:.0f}%" for x in below], "不改"]
    head += [f"调到 {x * 100:.0f}%" for x in above]
    out = ["### 参数改一改会怎样", "", f"| {' | '.join(head)} |", "|---" * len(head) + "|"]
    for name in names:
        if name not in KNOBS:
            unknown.append(f"parameter {name}")
        row = [KNOBS.get(name, name), *cells(name, below), f"{base:.2f}"]
        out.append(f"| {' | '.join(row + cells(name, above))} |")
    low, high = min(at.values()), max(at.values())
    steady = "没有哪一个数一改就垮。" if low > 0.5 * base else "有的数一改就明显变差，结果靠参数撑着。"
    return [
        *out,
        "",
        f"怎么看：表里都是夏普。一次只改一个数，最低 {low:.2f}，最高 {high:.2f}，不改是 {base:.2f}。{steady}",
        "",
    ]


def _part_table(said: dict) -> List[str]:
    battery = said["battery"]
    parts = battery.get("walkforward_segments") or []
    if not parts:
        return []
    out = ["### 分段看，后来有没有变差", "", "| 哪段日子 | 夏普 |", "|---|---|"]
    out += [f"| {p['start']} 到 {p['end']} | {p['sharpe']:.2f} |" for p in parts]
    good, mean = battery.get("walkforward_positive_segments"), battery.get(
        "walkforward_oos_sharpe_mean"
    )
    told = f"怎么看：{len(parts)} 段里 {good} 段是正的"
    whole = said["metrics"].get("sharpe_ratio")
    if mean is not None and whole is not None:
        told += f"，平均 {mean:.2f}，全程是 {whole:.2f}"
    return [*out, "", told + "。规则没有重新调过，只是分开来数。", ""]


def _sharpe_width(sharpe: float, days: int) -> float:
    """How far luck alone moves a yearly Sharpe ratio measured on ``days`` days: 1.96 standard errors (Lo 2002)."""
    daily = sharpe / 252**0.5
    return 1.96 * ((1 + daily**2 / 2) / days) ** 0.5 * 252**0.5


def review_front(folder: Path, root: Path) -> Optional[Front]:
    """The front of one formal review; None while its saved numbers have not been copied beside its report
    (:func:`review_data.collect`), unless it reads exchange data: then words only."""
    from alpha_research.research_pack.home import mdhtml, page, review_data

    made, said = review_data.snapshot(folder), review_data.load(folder)
    cards = [str(i) for i in made.get("idea_ids") or []]
    card = cards[0] if cards else ""
    strategy = folder.parent.parent.name
    brief, rule, kin = REVIEWED.get(strategy, ("", "", ""))
    unknown: List[str] = [] if brief else [f"strategy {strategy}"]
    if not brief:
        brief = _card_words(card, root)[1].rstrip("。") or f"这本账是 {strategy}"
    entry = review_data.named_runs(review_data.registry(root)).get(folder.name)
    short = mdhtml.review_short(folder, root)
    title = " ".join(x for x in (card, short) if x)
    link = f"[{card} 的卡片页](/topic/{card})" if card else "策略池里的记录"
    end = [
        "## 现在怎么定的",
        "",
        f"这一页只说这一次评审，这本账现在走到哪一步，以 {link} 为准。卡片上写的“通过”是说能进策略池，" "和总评审达不达标是两件事。",
        "",
    ]
    if not said:
        if not review_data.reads_exchange_data(folder, root):
            return None
        out = [f"# {title}", "", f"{brief}。", ""]
        out += ["这本账用了交易所的期货数据，授权不许再写出来，所以这里没有数字。数字见下面的原文。", "", *end]
        return Front(title, "\n".join(out), True, tuple(unknown))

    c = review_data.cover(folder, root)
    gates, odd, kills = review_gates(said)
    unknown += odd
    lost = [g for g in gates if not g.ok]
    out = [f"# {title}", "", _review_answer(said, gates, brief, c.span), ""]
    if kin:
        out += [kin, ""]
    if lost:
        out += ["没达到的：", "", *[f"- {g.why_not}。" for g in lost], ""]
    faults, open_ = _data_faults(said, unknown)
    if faults:
        told = "要先把这几天的价格查清、改好，再评审一次。" if open_ else ""
        out += [f"跳过的数据检查：{'；'.join(faults)}。{told}", ""]
    if rule:
        out += [f"规则：{rule}", ""]
        at_work = _rule_at_work(said, made, c)
        out += [at_work, ""] if at_work else []

    draw = None
    out += ["## 一路赚了多少", ""]
    if c.daily is not None and c.model:
        stamp = mdhtml.digest((folder / review_data.DAILY).read_bytes().hex())[:16]
        out += [
            f'{CHART}{stamp} {c.model} {c.model_short} {c.bench_model} {c.bench_short}"></div>',
            "",
        ]
        rival = f"，灰虚线是对照（{page._rival(c)}）" if c.bench_model else ""
        out += [
            f"怎么看：上图是 1 元长成多少，下图是从最高点跌了多少。蓝线是这本账{rival}。改起点，下面的表跟着重算。",
            "",
        ]
        draw = partial(_own_chart, c)

    elif c.problem:
        out += [f"{c.problem}，所以没有图。", ""]
    else:
        out += ["这次评审还没在模型谱系里登记编号，登记以后这里会自动画出曲线。", ""]
    ours = f"说明什么：{page._numbers_said(c)}"
    if c.same_vol and c.bench_sharpe is not None and c.drawn_sharpe is not None:
        ours += f"对照夏普 {c.bench_sharpe:.2f}，最大回撤 {page._pct(c.bench_dd)}。"
        gap = c.drawn_sharpe - c.bench_sharpe
        ours += (
            "冒一样的险，两边赚得差不多。"
            if abs(gap) < 0.05
            else f"冒一样的险，这本账赚得更{'多' if gap > 0 else '少'}。"
        )
    worst = said.get("worst_months") or {}
    if worst.get("mix") is not None:
        ours += (
            f"对照最糟的 {worst['n']} 个月里，这本账平均每月{_gain(worst['book'])}，"
            f"缩到同样波动的对照{_gain(worst['mix'])}。{_same_pull(c, worst['n'])}"
        )
    out += [ours, ""]

    out += [
        "## 每道门槛问什么",
        "",
        "| 门槛 | 问的是什么 | 要求 | 实际 | 达不达标 |",
        "|---|---|---|---|---|",
    ]
    out += [
        f"| {g.name} | {g.asks} | {g.needs} | {g.got} | {'达标' if g.ok else '不达标'} |"
        for g in gates
    ]
    out.append("")
    if kills:
        # a gate's name is its good outcome, so what was hit is told in the words of its failure
        hit = [g.why_not for g in gates[-kills:] if not g.ok]
        told = f"这次碰到了 {len(hit)} 道：{'；'.join(hit)}。" if hit else "这次一道也没碰到。"
        out += [
            f"表里最后 {kills} 道是放弃线，碰到一道，照规矩就该放弃或者重做。{told}",
            "",
        ]
    days = said["battery"].get("n_days")
    whole = said["metrics"].get("sharpe_ratio")
    if days and whole is not None:
        # the width comes from the length of the history by formula; the record's own interval is resampled (DX156)
        out += [
            f"夏普 {whole:.2f} 是按整股一单一单成交算的。历史有 {days:,} 个交易日，这么长的历史，光凭运气它就能上下差 "
            f"{_sharpe_width(whole, days):.2f}（按公式算，95% 的把握），所以不能只看这一个数。",
            "",
        ]
    more = _cost_table(said) + _knob_table(said, unknown) + _part_table(said)
    if more:
        fast = said["metrics"].get("vectorized_sharpe_ratio")
        told = (
            f"前两张表用快的算法算，不管整股，所以“不改”的夏普是 {fast:.2f}，不是上面的 {whole:.2f}。"
            if fast is not None
            and whole is not None
            and f"{fast:.2f}" != f"{whole:.2f}"
            else ""
        )
        out += ["## 换个条件还成不成立", "", *([told, ""] if told else []), *more]
    out += end
    out += ["<details><summary>出处</summary>", ""]
    out += [f"- {x}" for x in page._run_origin(c)]
    out += [
        f"- 策略池编号 {said['strategy']}。记录的结论 {said['verdict']}"
        + (f"，只看门槛是 {said['gate_verdict']}" if said.get("gate_verdict") else "")
        + "。"
    ]
    if said.get("forced_reasons"):
        out.append(f"- 跳过检查的记录原文：{'；'.join(said['forced_reasons'])}。")
    if c.note:
        out.append(f"- {c.note.replace('灰线', '灰虚线')}。")
    if entry is None:
        out.append("- 模型谱系里还没有这次运行。")
    for run, differs in review_data.other_runs(folder):
        changed = "、".join(
            f"{KNOBS.get(k, k)} {v}（这一次是 {(made.get('params') or {}).get(k)}）"
            for k, v in differs.items()
        )
        out.append(f"- 同一个策略还有一次评审：运行 {run}" + (f"，{changed}" if changed else "") + "。")
    out.append(
        f"- 数字来自评审保存的文件，抄在 {review_data.NUMBERS} 和 {review_data.DAILY} 里，和报告原文放在一起。"
    )
    out += ["", "</details>", ""]
    return Front(title, "\n".join(out), False, tuple(unknown), draw)


def _own_chart(c) -> str:
    """The chart the card's own page draws for the same run."""
    from alpha_research.research_pack.home import curves

    return curves.chart(c)[0]


def _same_pull(c, n: int) -> str:
    """The rival's ``n`` worst months again, with the rival scaled to move the book as much as it does (its daily beta over
    cash) and not to the same volatility: what is left is not a matter of holding less of the market. '' without cash.
    """
    if c.daily is None or c.bench_daily is None or c.cash is None or not n:
        return ""
    book, rival = c.daily - c.cash, c.bench_daily - c.cash
    beta = float(book.cov(rival) / rival.var())

    def months(daily):
        return (1 + daily).groupby(daily.index.to_period("M")).prod() - 1

    worst = (months(c.bench_daily) - months(c.cash)).nsmallest(int(n)).index
    gap = (months(c.daily) - months(c.cash + beta * rival))[worst] * 100
    mean, t = float(gap.mean()), float(gap.mean() / gap.std() * len(gap) ** 0.5)
    told = (
        f"但这本账本来就不太跟着对照动：对照一天涨跌 1%，它平均只跟着动 {beta:.2f}%。把对照缩到只动这么多再比，"
        f"这些月份里这本账每月{'多' if mean > 0 else '少'}赚 {abs(mean):.2f} 个百分点，t 是 {t:.1f}"
    )
    if abs(t) < LUCK_T:
        return f"{told}，分不出高低。所以前面的差别主要是它跟着市场动得少，不是它在大跌里另有本事。"
    return f"{told}。"


def _gain(x: float) -> str:
    return f"{'赚' if x > 0 else '亏'} {abs(x) * 100:.1f}%"


# ---------------------------------------------------------------- the front of an exploration

_OF = re.compile(r"^\s*<!--\s*of:\s*([0-9a-f]{6,64})\s*-->\s*\n?")


def zh_beside(md: Path) -> Path:
    """The hand-written Chinese front of an ``eda.md``: ``eda_zh.md`` in the same folder."""
    return md.with_name(md.stem + "_zh.md")


def written_front(zh_file: Path) -> Front:
    return front_of_text(zh_file.read_text(encoding="utf-8"), zh_file.stem)


def front_of_text(written: str, name: str) -> Front:
    """A hand-written front from its text; ``name`` is its title when it has no heading."""
    text = _OF.sub("", written, count=1)
    head = re.search(r"^#\s+(.+)$", text, re.M)
    return Front(head[1].strip() if head else name, text.strip() + "\n")


def of_stamp(zh_file: Path) -> str:
    m = _OF.match(zh_file.read_text(encoding="utf-8"))
    return m[1] if m else ""


def front_for(md_path: str, root: Path) -> Optional[Front]:
    """The Chinese front of the page made from ``md_path`` (repo path), None when it has none."""
    md = root / md_path
    if md.name == "report.md" and re.search(
        r"/research/(signals|conditions)/", md_path
    ):
        return screen_front(md.read_text(encoding="utf-8"), md.parent, root)
    if md.name == "report.md" and re.search(r"/research/pool/[^/]+/runs/", md_path):
        return review_front(md.parent, root)
    zh = zh_beside(md)
    return written_front(zh) if zh.is_file() else None


# ---------------------------------------------------------------- the numbers check

_NUM = re.compile(
    r"(?<![\w.])([-+−]?)(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s*(%|个百分点|个基点|基点|万|亿)?"
)
#: numbers a front may use without a source: reading rules and round words
_FREE = {0.0, 1.0, 2.0, 10.0, 60.0, 40.0, 100.0, 1.65, 1.645}
_SCALES = {
    "%": (1.0, 100.0),
    "个百分点": (1.0, 100.0, 0.01),
    "个基点": (1.0, 100.0, 1e4),
    "基点": (1.0, 100.0, 1e4),
    "万": (1e-4, 1.0),
    "亿": (1e-8, 1.0, 0.1, 10.0),
}


def _visible(text: str) -> str:
    """The Markdown without what is no statement: comments, link targets, card ids, dates, list and heading numbers."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"\]\([^)]*\)", "]", text)
    text = re.sub(r"标普\s*500|罗素\s*\d+|纳斯达克\s*100", " ", text)  # an index's name
    text = re.sub(r"\b(?:IDEA|DATA|GL|DX|G|P)-?\d+\b", " ", text)
    text = re.sub(r"^(#{1,6}\s*)\d+[.、)]?\s", r"\1", text, flags=re.M)
    text = re.sub(r"^\s*\d+[.)]\s", "", text, flags=re.M)
    return re.sub(r"(20\d\d)-(\d\d)-(\d\d)", " ", text)


def _source_numbers(texts: Iterable[str]) -> List[float]:
    out = set()
    for text in texts:
        for m in re.finditer(
            r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?(?:e[-+]?\d+)?", text
        ):
            out.add(float(m[0].replace(",", "")))
    return sorted(out)


def number_problems(zh_text: str, sources: Sequence[str]) -> List[str]:
    """The numbers of a front that none of its sources has. A front may round to fewer digits, read 0.0021 as 0.21% or as
    21 基点, and write 1.2 亿 for 120,000,000; it may not hold a number of its own."""
    import bisect

    have = _source_numbers(sources)
    bad = []
    for m in _NUM.finditer(_visible(zh_text)):
        digits, unit = m[2].replace(",", ""), m[3] or ""
        value = float(digits)
        if value in _FREE:
            continue
        half = 0.5 * 10 ** -(len(digits.split(".")[1]) if "." in digits else 0)
        for k in _SCALES.get(unit, (1.0,)):
            lo, hi = (value - half) / k, (value + half) / k
            if "." not in digits and unit == "":
                lo, hi = value - 0.5, value + 0.5
            slack = 1e-9 * max(1.0, abs(hi))
            i = bisect.bisect_left(have, lo - slack)
            if i < len(have) and have[i] <= hi + slack:
                break
        else:
            bad.append(m[0].strip())
    return list(dict.fromkeys(bad))


def study_reads_exchange_data(study: dict) -> bool:
    return any(
        isinstance(i, dict) and bool(_EXCHANGE_SET.match(str(i.get("dataset") or "")))
        for i in study.get("inputs") or []
    )


def mostly_english(text: str) -> bool:
    text = re.sub(r"```.*?```|`[^`]*`|\]\([^)]*\)", " ", text, flags=re.S)
    zh = len(re.findall(r"[\u4e00-\u9fff]", text))
    en = len(re.findall(r"[A-Za-z]{2,}", text))
    return en > 60 and zh < en


#: from this day a new English exploration must bring its Chinese front; an older one is only named
FRONT_FROM = "2026-12-24"


#: what a row of an exploration's link table may say: is the sentence under 应该看到 true in the data
RESULTS = ("成立", "不成立", "说不清")


def result_words(front: str) -> List[str]:
    """What the 结果 column of a hand-written front says beside the three words."""
    odd = []
    for _, (head, rows) in tables(front):
        if "结果" in head:
            k = head.index("结果")
            odd += [r[k] if k < len(r) else "" for r in rows]
    return [w or "(empty)" for w in odd if w not in RESULTS]


def exploration_problems(root: Path) -> Tuple[List[str], List[str]]:
    """``(problems, warnings)`` over every ``eda.md`` / ``eda_zh.md`` of the studies: a front whose English changed since,
    a result that is none of the three words, a number its sources do not have, a number of an exchange study, and an
    English exploration with no front.
    """
    from alpha_research.research_pack.home import mdhtml, reports

    bad: List[str] = []
    warn: List[str] = []
    for eda in sorted((root / "knowledge/studies").glob("*/eda.md")):
        rel, zh = eda.relative_to(root).as_posix(), zh_beside(eda)
        text = eda.read_text(encoding="utf-8")
        if not zh.is_file():
            if mostly_english(text) and _concluded(text):
                late = eda.parent.name[:10] >= FRONT_FROM
                (bad if late else warn).append(
                    f"{rel}: in English, and no Chinese front beside it (eda_zh.md)"
                )
            continue
        name = zh.relative_to(root).as_posix()
        page = mdhtml.page_of_front(zh, root)
        if page and not mdhtml.converted_from(mdhtml._top(page)):
            if mdhtml.closed_to_edits(page, root):
                warn.append(
                    f"{name}: only the home server shows it; {page.name} may not be edited until its growth chart is redrawn (G139)"
                )
        front, stamp = zh.read_text(encoding="utf-8"), of_stamp(zh)
        if not stamp or not mdhtml.digest(text).startswith(stamp):
            bad.append(
                f"{name}: eda.md changed since it was written (or no `<!-- of: ... -->` line); read it again and set "
                f"of: {mdhtml.digest(text)[:12]}"
            )
        odd = result_words(front)
        if odd:
            bad.append(
                f"{name}: the 结果 column says {', '.join(RESULTS)} and nothing else, not {', '.join(odd[:4])}"
            )
        study = eda.parent / "study.yaml"
        meta = (
            reports._yaml(study.read_text(encoding="utf-8")) if study.is_file() else {}
        )
        if study_reads_exchange_data(meta):
            told = _measured(front)
            if told:
                bad.append(
                    f"{name}: the study reads exchange data, so its front holds words only, not {', '.join(told[:6])}"
                )
            continue
        results = eda.parent / "eda_results.json"
        sources = [text] + (
            [_flat(results.read_text(encoding="utf-8"))] if results.is_file() else []
        )
        lost = number_problems(front, sources)
        if lost:
            bad.append(
                f"{name}: not in eda.md or eda_results.json: {', '.join(lost[:8])}"
            )
    # the front of a page that is no exploration: its numbers stand in the study's own notes
    for zh in sorted((root / "knowledge/studies").glob("**/zh_front.md")):
        study = root.joinpath(*zh.relative_to(root).parts[:3])
        notes = [p.read_text(encoding="utf-8") for p in sorted(study.glob("*.md"))]
        lost = number_problems(zh.read_text(encoding="utf-8"), notes)
        if lost:
            bad.append(
                f"{zh.relative_to(root).as_posix()}: not in the study's notes: {', '.join(lost[:8])}"
            )
    return bad, warn


def _concluded(eda: str) -> bool:
    """The exploration has a conclusion (a study still running needs no front yet)."""
    return bool(re.search(r"^#+ .*(conclusion|recommendation)", eda, re.I | re.M))


def _measured(front: str) -> List[str]:
    """Decimals, percentages and basis points of a front: what a measured number looks like."""
    out = []
    for m in _NUM.finditer(_visible(front)):
        if float(m[2].replace(",", "")) in (LUCK_T, 1.645):
            continue
        if "." in m[2] or (m[3] or "") in ("%", "个百分点", "个基点", "基点"):
            out.append(m[0].strip())
    return list(dict.fromkeys(out))


def _flat(raw: str) -> str:
    """Every number of a JSON file, one per line (a list's own length counts too: '5 of 9 checks')."""
    out: List[str] = []

    def walk(x: object) -> None:
        if isinstance(x, dict):
            for k, v in x.items():
                out.append(str(k))
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, (int, float)) and not isinstance(x, bool):
            out.append(repr(abs(x)))
        elif isinstance(x, str):
            out.append(x)

    try:
        walk(json.loads(raw))
    except ValueError:
        return raw
    return "\n".join(out)


__all__ = [
    "Front",
    "exploration_problems",
    "figures",
    "front_for",
    "gates",
    "number_problems",
    "reads_exchange_data",
    "screen_front",
    "unknown_labels",
]
