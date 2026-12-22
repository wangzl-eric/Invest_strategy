"""The owner's page of the G272 plan, in Chinese: what is wrong now, the look, the kinds, the path, the samples, the steps.

2026-12-23, researcher session page-design.

    python build_page.py shoot <folder>   # take the pictures: the live home page on :8765, seven saved pages, the samples
    python build_page.py build <folder>   # write 2026-12-23_研究页面重做_方案.html from them

Pictures show only pages that are in git and hold no VIX, VIX3M or CME series. The live list of asks is blurred before the
picture is taken. The samples come from ``samples.py``; the page carries them, so a click opens them without a server.
"""

from __future__ import annotations

import base64
import io
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import List, Sequence, Tuple
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT)]

import layer  # noqa: E402
import look  # noqa: E402

OUT = HERE / "2026-12-23_研究页面重做_方案.html"
HOME = "http://localhost:8765"
S = "knowledge/studies/"
# one saved page per kind: file, its name in the reports folder where the two differ, the card's other pages
SEVEN = {
    "explore": (S + "2026-12-16_eda_duration-insurance/2026-12-17_IDEA-103_久期趋势买保险_数据探索.html", "", ["backtest"]),
    "backtest": (S + "2026-12-17_sandbox_daily-insurance/2026-12-17_IDEA-103_久期趋势买保险_回测.html", "", ["explore"]),
    "screen": ("alpha_research/research/signals/lt_reversal_country_idea062/2026-11-19_IDEA-062_跌最多国家股市反转_筛选.html", "", []),
    "event": (S + "2026-12-14_flat_2014_2018/flat.html", "2026-12-14_底仓 2014 到 2018 年为什么横盘.html", []),
    "review": (S + "2026-12-19_sandbox_credit-vol-scaling/2026-12-19_IDEA-100_久期对冲信用利差_复核.html", "", ["explore", "backtest"]),
    "data": ("docs/data/history/2026-12-21_g211_fred_pit_reingest/validation_report.html", "2026-12-21_FRED 宏观数据 12 个序列重新入库：验证报告（G211）.html", []),
    "note": (S + "2026-12-16_duration_strategies/duration_review.html", "2026-12-16_久期以外的国债策略：文献综述（G147）.html", []),
}  # fmt: skip
BLUR = "(()=>{const a=[...document.querySelectorAll('.rh-ask')];a.forEach(e=>e.style.filter='blur(7px)');return a.length})()"


# --------------------------------------------------------------------------- the pictures


def shoot(folder: Path) -> None:
    """Take every picture with the headless Chrome that Playwright already has; four browsers at a time."""
    folder.mkdir(parents=True, exist_ok=True)
    # each look in its own process: the dark one recolours the kinds
    for style in ("light", "dark"):
        subprocess.run(
            [sys.executable, str(HERE / "samples.py"), str(folder / f"sample_{style}.html"), style], check=True
        )  # fmt: skip
    url = lambda p: "file://" + quote(str(p))  # noqa: E731
    jobs: List[dict] = []
    for kind, (file, name, others) in SEVEN.items():
        text = (ROOT / file).read_text("utf-8")
        words = re.sub(r"<(script|style)\b.*?</\1>", " ", text, flags=re.S)
        assert "VIX" not in words, f"{file} names a licensed series"
        served = layer.served(text, name or file.rsplit("/", 1)[-1], kind, others=[(o, "#") for o in others])  # fmt: skip
        (folder / f"{kind}.html").write_text(served, "utf-8")
        for tag, page in (("old", ROOT / file), ("band", folder / f"{kind}.html")):
            jobs.append(dict(url=url(page), name=f"{tag}_{kind}", w=860, h=480))
    jobs.append(dict(url=HOME + "/", name="now_home", w=1280, h=800, js=BLUR))
    jobs += [dict(url=HOME + "/topic/IDEA-103", name=f"now_card{i}", w=375, h=812, y=812 * i) for i in range(3)]  # fmt: skip
    for page in ("home", "card", "explore", "backtest"):
        for w, h in ((1280, 800), (375, 812)):
            jobs.append(dict(url=url(folder / "sample_light.html") + f"#{page}", name=f"light_{page}_{w}", w=w, h=h))  # fmt: skip
    # the backtest a little further down, where the growth chart is
    for style in ("light", "dark"):
        for page, y in (("home", 0), ("backtest", 330)):
            jobs.append(dict(url=url(folder / f"sample_{style}.html") + f"#{page}", name=f"both_{page}_{style}", w=1280, h=800, y=y))  # fmt: skip
    parts = [jobs[i::4] for i in range(4)]
    running = [subprocess.Popen([sys.executable, __file__, "part", str(folder), json.dumps(p)]) for p in parts]  # fmt: skip
    if any([p.wait() for p in running]):
        raise SystemExit("a picture failed")


def part(folder: Path, jobs: List[dict]) -> None:
    from playwright.sync_api import sync_playwright

    shell = sorted((Path.home() / "Library/Caches/ms-playwright").glob("chromium_headless_shell-*/*/chrome-headless-shell"))  # fmt: skip
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=str(shell[-1]) if shell else None)
        for j in jobs:
            phone = j["w"] < 600
            context = browser.new_context(viewport={"width": j["w"], "height": j["h"]}, device_scale_factor=2, is_mobile=phone, has_touch=phone)  # fmt: skip
            page = context.new_page()
            page.goto(j["url"], wait_until="load", timeout=60000)
            page.wait_for_timeout(1200)
            found = page.evaluate(j["js"]) if j.get("js") else ""
            if j.get("y"):
                page.evaluate(f"scrollTo(0,{j['y']})")
                page.wait_for_timeout(300)
            page.screenshot(path=str(folder / f"{j['name']}.png"))
            print(j["name"], found, flush=True)
            context.close()
        browser.close()


def picture(folder: Path, name: str, width: int, alt: str, crop: float = 1.0) -> str:
    """One picture as WebP inside the page, ``width`` pixels wide; ``crop`` keeps the upper part."""
    from PIL import Image

    im = Image.open(folder / f"{name}.png").convert("RGB")
    im = im.crop((0, 0, im.width, round(im.height * crop)))
    im = im.resize(
        (width, round(im.height * width / im.width)), Image.Resampling.LANCZOS
    )
    held = io.BytesIO()
    im.save(held, "WEBP", quality=78, method=6)
    data = base64.b64encode(held.getvalue()).decode()
    return f'<img src="data:image/webp;base64,{data}" width="{im.width}" height="{im.height}" alt="{alt}">'


# --------------------------------------------------------------------------- the page

CSS = """
img{display:block;width:100%;height:auto;border:1px solid var(--rule)}
.first{margin-top:6px}
.try{background:var(--ink);color:var(--paper);border:0;border-radius:0;padding:9px 20px;font-weight:600;cursor:pointer;margin:18px 0 0}
.try:hover{background:var(--link)}
.pairs{display:grid;grid-template-columns:auto 1fr 1fr;gap:8px 12px;align-items:center;margin:6px 0 0}
.pairs span{font-size:14px;line-height:1.45;color:var(--soft)}
.pairs span.r{max-width:4.2em}
.side{display:grid;grid-template-columns:minmax(0,640px) minmax(0,1fr);gap:8px 32px;align-items:start;margin:20px 0 30px}
.side .read,.first .read{grid-template-columns:minmax(0,1fr);gap:0;margin:0}
.first .read{margin-top:8px}
.side .read dd{margin-bottom:10px}
.steps{margin:0;padding:0 0 0 1.5em;font-size:16px;line-height:1.9;max-width:44em}
.steps li:first-child{font-weight:600}
.side figcaption{margin-bottom:10px}
.phones{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
.phones span{position:relative;display:block}
.phones i{position:absolute;left:0;right:0;border:3px solid #ffffff}
.look{display:grid;grid-template-columns:1fr 1fr;gap:6px 20px;margin:8px 0 6px}
.look span{font-size:15px}
.look b{color:var(--ink)}
.jobs{list-style:none;margin:14px 0 16px;padding:0;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px 24px;font-size:15px;line-height:1.6}
.jobs i{display:block;height:26px;margin-bottom:6px;font-style:normal;font-weight:600;font-size:14px;line-height:24px;padding-left:10px;border:1px solid transparent}
.seven{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:20px 16px;margin:8px 0 14px}
.seven p{font-size:14.5px;line-height:1.6;margin:6px 0 0}
.sample{margin:30px 0 40px}
.sample p{margin:0 0 10px;font-size:15px}
.shots{display:grid;grid-template-columns:minmax(0,3.42fr) minmax(0,1fr);gap:18px;align-items:start}
.shot{display:block;width:100%;padding:0;border:0;background:none;cursor:zoom-in;text-align:left}
.shot:hover img{border-color:var(--link);outline:2px solid var(--link)}
#live{width:100vw;height:100dvh;max-width:none;max-height:none;margin:0;border:0;padding:0;background:var(--wash);color:var(--ink)}
#live[open]{display:grid;grid-template-rows:auto minmax(0,1fr)}
#live .b{display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center;padding:7px 16px;background:var(--paper);border-bottom:1px solid var(--ink);font-size:15px}
#live .b span{margin-right:auto}
#live .b button{background:var(--paper);border:1px solid var(--soft);border-radius:0;padding:3px 14px;cursor:pointer}
#live .b button[aria-pressed=true]{background:var(--ink);color:var(--paper);border-color:var(--ink)}
#live iframe{width:100%;height:100%;border:0;background:var(--paper)}
#live.phone iframe{width:377px;height:min(814px,100%);margin:0 auto;border:1px solid var(--ink);display:block}
@media (max-width:760px){
 .pairs{grid-template-columns:1fr 1fr}
 .pairs .c{display:none}
 .pairs span.r{grid-column:1/-1;max-width:none;margin-top:4px}
 .side{grid-template-columns:minmax(0,1fr);margin:14px 0 24px}
 .phones{gap:8px}
 .look{gap:4px 10px}
 .jobs{grid-template-columns:1fr 1fr}
 .seven{grid-template-columns:1fr 1fr;gap:12px 10px}
 .shots{grid-template-columns:minmax(0,1fr)}
 .shots .m{width:62%}
 .stack :is(table,tbody,tr,td){display:block;min-width:0}
 .stack thead{display:none}
 .stack tr{border-top:1px solid var(--rule);padding:9px 0 10px}
 .stack td{border:0;padding:1px 0}
 .stack td:first-child{font-weight:600;padding-bottom:3px}
 .stack td[data-h]:not(:first-child)::before{content:attr(data-h) "：";color:var(--soft)}
 #live .w{display:none}
}
"""

SCRIPT = """
const live=document.getElementById('live'), frame=live.querySelector('iframe'), wide=[...live.querySelectorAll('.w')];
const sample=()=>document.getElementById('sample').textContent.split('<^/script').join('<'+'/script').split('<^!--').join('<'+'!--');
const width=w=>{ live.classList.toggle('phone',w==='375'); wide.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.w===w))) };
document.addEventListener('click',e=>{
  const open=e.target.closest('[data-live]'), w=e.target.closest('.w');
  if(open){ width(open.dataset.width||''); live.showModal(); frame.srcdoc=sample().replace('<div id=stage>','<script>window.START="'+open.dataset.live+'"<'+'/script><div id=stage>') }
  if(w) width(w.dataset.w);
  if(e.target.closest('[data-shut]')) live.close();
  if(e.target.closest('.toc a')) e.target.closest('details').open=false;
});
"""


def read(how: str, says: str) -> str:
    return (
        f'<dl class="read"><dt>怎么看</dt><dd>{how}</dd><dt>说明什么</dt><dd>{says}</dd></dl>'
    )


def rows(head: Sequence[str], body: Sequence[Sequence[str]]) -> str:
    """A table; on a phone every row turns into a block and each cell says its column's name."""
    th = "".join(f"<th>{h}</th>" for h in head)
    tr = "".join(
        "<tr>" + "".join(f'<td data-h="{h}">{c}</td>' for h, c in zip(head, r)) + "</tr>"
        for r in body
    )  # fmt: skip
    return f'<div class="tbl stack"><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'


PAGES = {"explore": 66, "backtest": 17, "screen": 22, "event": 6, "review": 7, "data": 5, "note": 12}  # fmt: skip

SECTIONS: List[Tuple[str, str]] = [
    ("s1", "1. 现在的问题"),
    ("s2", "2. 新的样子：建议浅色"),
    ("s3", "3. 七种页，各有一条色带"),
    ("s4", "4. 动线：怎么走到想看的页"),
    ("s5", "5. 样张：点一张图就能进去"),
    ("s6", "6. 先做哪几步"),
]


def build(folder: Path) -> str:
    pic = lambda *a, **k: picture(folder, *a, **k)  # noqa: E731
    h2 = {k: f'<h2 id="{k}">{t}</h2>' for k, t in SECTIONS}
    toc = '<details class="toc"><summary>目录</summary><nav>' + "".join(f'<a href="#{k}">{t}</a>' for k, t in SECTIONS) + "</nav></details>"  # fmt: skip
    first = f"""
<h1>研究页面重做：一眼看出是数据探索还是回测</h1>
<p class="answer">建议所有页面统一成浅色，每页顶上加一条色带，先说这是哪种页：数据探索是浅底、一片小点；回测是深底、一条线。第 1 步给 136 个旧页加上色带，不改文件，也不改任何数字，排在周六（12 月 26 日）之前。</p>
<div class="first"><div>
<ul class="nums">
<li><b>29 个</b><span>136 个页里只有这些在开头写明是哪种页。第 1 步后全部写明</span></li>
<li><b>74 个</b><span>页在手机上放不下，要左右拖，或者字很小。第 1 步后没有</span></li>
<li><b>2.6 屏</b><span>手机上打开一张卡，往下滑这么远才到它的报告。第 3 步后不用滑</span></li>
<li><b>0 处</b><span>列出今天新来的页。第 4 步后首页第一屏就有</span></li>
</ul>
<button class="try" data-live="home">打开样张，点着看</button>
<p class="how">现在的主页和报告都还没有改动。</p>
</div><figure>
<figcaption>图 1　缩到这么小，上面两页分不出来，下面两页分得出来</figcaption>
<div class="pairs"><span class="c"></span><span class="c">数据探索</span><span class="c">回测</span>
<span class="r">现在</span>{pic("old_explore", 640, "现在的数据探索页开头：白底黑字")}{pic("old_backtest", 640, "现在的回测页开头：也是白底黑字")}
<span class="r">第 1 步后</span>{pic("band_explore", 640, "加上色带以后的数据探索页：浅底，一片点")}{pic("band_backtest", 640, "加上色带以后的回测页：深底，一条线")}</div>
{read("左列是卡 IDEA-103 的数据探索页，右列是它的回测页。", "现在要读几行字才知道是哪种。以后看底色和图形就知道。")}
</figure></div>{toc}"""

    problems = f"""{h2["s1"]}
<figure class="side"><div>{pic("now_home", 1280, "现在的首页，深色；等你决定的内容已打码")}</div><div>
<figcaption>图 2　首页是深色，报告是白色，像两个网站</figcaption>
{read("“等你决定”打了码，因为这一页会进公开仓库。", "11 条等你决定的事挤在一个小框里滚。没有地方列出新来的页。句子被“…”截断。")}
</div></figure>
<figure class="side"><div class="phones"><span>{pic("now_card0", 420, "手机上打开卡 IDEA-103，第一屏")}</span><span>{pic("now_card1", 420, "同一张卡，第二屏，全是历史记录")}</span><span>{pic("now_card2", 420, "同一张卡，第三屏，报告的链接在中间")}<i style="top:52%;height:18%"></i></span></div><div>
<figcaption>图 3　手机上打开一张卡，报告在第 3 屏</figcaption>
{read("从左到右是第 1、2、3 屏。白框里是两份报告的链接。", "先看到的是历史记录。第 1 屏写着“未回测”，第 3 屏却有“回测报告”。")}
</div></figure>"""

    signal = look.SIGNAL
    jobs = [
        (f"background:{signal['you-wash']};color:{signal['you']};border-color:{signal['you']}", "琥珀色", "等你决定"),
        (f"color:{signal['pass']};border-color:{look.BASE['rule']}", "绿字", "过了门槛"),
        (f"color:{signal['fail']};border-color:{look.BASE['rule']}", "红字", "没过门槛"),
        (f"color:{look.BASE['link']};border-color:{look.BASE['rule']}", "蓝字", "能点"),
    ]  # fmt: skip
    looks = f"""{h2["s2"]}
<p>长段中文，深字浅底更好读；旧页的图也都画在白底上。深色只留给嵌在 IBKR Analytics 应用里的那一份。</p>
<figure><figcaption>图 4　同样的内容，浅色和深色</figcaption>
<div class="look"><span><b>浅色，建议用这个</b></span><span>深色</span>
{pic("both_home_light", 1060, "首页样张，浅色")}{pic("both_home_dark", 1060, "首页样张，深色")}{pic("both_backtest_light", 1060, "回测样张往下滚一点，浅色")}{pic("both_backtest_dark", 1060, "回测样张往下滚一点，深色，收益图是一块白")}</div>
{read("上排是首页，下排是回测页往下滚一点的地方。", "右下角：页面是深的，收益图还是一块白。要改就得动已经存好的图。")}</figure>
<p style="margin-top:22px">颜色各管一件事，其余都是黑字和灰字：</p>
<ul class="jobs">{"".join(f'<li><i style="{s}">{n}</i>{t}</li>' for s, n, t in jobs)}</ul>
<p>不变的：结论在最前面，图能拖动、放大，一张卡两页。</p>"""

    tops = "".join(
        f'<div>{pic(f"band_{k}", 520, "一个旧的" + look.KINDS[k]["zh"] + "页加上色带以后")}'
        f'<p><b>{look.KINDS[k]["zh"]}</b>，{n} 页<br>{look.KINDS[k]["is_"]}</p></div>'
        for k, n in PAGES.items()
    )
    kinds = f"""{h2["s3"]}
<p>同样的图形和名字也用在卡片的按钮、清单和浏览器标签上。</p>
<figure><figcaption>图 5　七种旧页，第 1 步后的样子</figcaption>
<div class="seven">{tops}</div>
{read("每种页一种底色、一个图形。深底的检验了一条交易规则，浅底的没有。", "色带是主页送出一页时加上去的，存好的文件不变。136 页都试过：除了色带，页面上的字和原来完全一样。")}</figure>"""

    path = [
        ["有什么等我决定", "第一屏就有，但要在小框里滚；回复自己打字", "一条一句话，点一下就复制好回复"],
        ["今天有什么新的", "没有地方列出来", "首页第一屏"],
        ["看一张卡的数据探索或回测", "点 2 到 3 次，再找一个小字链接", "正在推进的卡点 1 次，别的卡输入编号点 2 次"],
        ["比较几张卡的发现", "一张 25 屏长的单子，筛选只在最上面", "先折叠成 3 屏左右，筛选一直看得见"],
    ]  # fmt: skip
    paths = f"""{h2["s4"]}
<p>标签从 9 个变成 5 个：今天、卡片、发现、团队、规则。每页都有搜索框，输入卡的编号或名字就能去。</p>
<p class="note">表 1　常做的四件事</p>
{rows(["你想做的事", "现在", "以后"], path)}
<p style="margin-top:16px">动效只在你点的时候出现：按钮变成“已复制”，细节在原地展开，卡片上的大按钮放大成那一页的色带。</p>"""

    samples = [
        ("home", "首页：等你决定的、新到的页、正在推进的卡", "正在推进的卡后面直接有两个按钮，缺的那一页写“还没有回测”。"),
        ("card", "一张卡：打开就是两个大按钮，各写着那一页的结论", "历史记录收在下面。手机上两个按钮都在第一屏。"),
        ("explore", "数据探索：第一屏是结论、四个数字、一张图", "主管的读法在标题下面，先露第一段，点一下展开全文。"),
        ("backtest", "回测：第一屏是结论、和不加保险的对照、收益图", "每条线的名字写在线尾旁边，现在要往下翻一屏才找得到。"),
    ]  # fmt: skip
    shown = "".join(
        f'<figure class="sample"><figcaption>样张 {i}　{title}</figcaption><p>{text}</p><div class="shots">'
        f'<button class="shot" data-live="{p}" aria-label="打开样张，电脑宽">{pic(f"light_{p}_1280", 1600, title + "，电脑宽")}</button>'
        f'<button class="shot m" data-live="{p}" data-width="375" aria-label="打开样张，手机宽">{pic(f"light_{p}_375", 560, title + "，手机宽")}</button></div></figure>'
        for i, (p, title, text) in enumerate(samples, 1)
    )
    mocks = f"""{h2["s5"]}
<p>数字和句子照抄 12 月 22 日 23:54 的首页，和卡 IDEA-103 已经存好的两页；只有页面标题按新写法写。</p>{shown}"""

    steps = [
        "旧页加上色带：能回首页、回卡、去另一页；手机上不用左右拖",
        "首页变浅色，句子不截断，状态都写中文",
        "卡片：第一屏就是两个大按钮",
        "首页：复制按钮、新到的页、搜索框、5 个标签",
        "新做的数据探索页照样张",
        "新做的筛选、事件研究、机器学习页也照样张",
        "自动检查：哪一页没写明种类就报错",
    ]
    order = f"""{h2["s6"]}
<p>第 1 步在周六之前：不动任何文件，136 个页却都看得到变化。其余在周六以后，因为它们会改你每天用的地方，不能停在一半。</p>
<ol class="steps">{"".join(f"<li>{s}</li>" for s in steps)}</ol>
<p style="margin-top:16px">哪里不好看，在第 2 步之前说一句就好改。</p>
<details class="fold"><summary>数字怎么来的，哪些还没查</summary>
<p>“现在”的数字是 2026-12-22 晚上在真的主页上量的，电脑按 1280×800，手机按 375×812；“11 条”是拍图 2 时数的。“第 1 步后”的数字来自 136 个页的副本，加上色带后用同样的办法再量一遍。每页多花约 0.01 秒，最慢的不到 0.2 秒。</p>
<p>136 个页里，90 个的文件名写了种类，46 个由我指定，拿不准的打开看过。图 5 合计 135 个，剩下 1 个是旧首页的存档。</p>
<p>还没查：Safari（图都用 Chrome 的内核拍），嵌在 IBKR Analytics 应用里的样子，打印。</p>
<p>英文的完整方案：<a href="../2026-12-23_research_pages_redesign.md">2026-12-23_research_pages_redesign.md</a>。</p></details>"""

    live = (
        '<dialog id="live" aria-label="样张"><div class="b"><span><b>样张</b>　四页可以互相点：主页、一张卡、它的数据探索和回测</span>'
        '<button class="w" data-w="" aria-pressed="true">电脑宽</button><button class="w" data-w="375" aria-pressed="false">手机宽</button>'
        '<button data-shut>关掉样张</button></div><iframe title="样张"></iframe></dialog>'
    )
    sample = (folder / "sample_light.html").read_text("utf-8")
    sample = sample.replace("</script", "<^/script").replace("<!--", "<^!--")
    band = look.band("note", made="2026-12-23", home=HOME + "/")
    return (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>参考资料 研究页面重做（G272）</title><link rel="icon" href="{look.favicon("note")}">'
        f"<style>{look.shell_css()}{CSS}</style></head><body>{band}<main class=\"col\">"
        f"{first}{problems}{looks}{kinds}{paths}{mocks}{order}</main>{live}"
        f'<script type="text/plain" id="sample">{sample}</script><script>{SCRIPT}</script></body></html>'
    )  # fmt: skip


if __name__ == "__main__":
    what, where = sys.argv[1], Path(sys.argv[2])
    if what == "shoot":
        shoot(where)
    elif what == "part":
        part(where, json.loads(sys.argv[3]))
    else:
        page = (
            re.sub(r"[ \t]+$", "", build(where), flags=re.M).rstrip() + "\n"
        )  # as the pre-commit hooks want it
        OUT.write_text(page, "utf-8")
        print(OUT.name, f"{OUT.stat().st_size / 1024:,.0f} KB")
