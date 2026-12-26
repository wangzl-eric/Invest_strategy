"""What the friends' edition takes out of its own copies of the pages (G283). The repository's files are never changed.

A sentence that addresses or quotes the owner is dropped, not the page. Signature lines say the day and the card only,
the words that say who did or decides something go, working labels go, and the "Reproduce" commands go. Patterns that
repeat are the rules here; single sentences are in ``friends_edits.yaml``, and one that is no longer found fails the
export. Every piece that is dropped or changed is returned, so the list can be read before anything is shown.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import List, Pattern, Tuple

import yaml

#: words that ask or address the owner, repeat what they said or say that something waits for them. A sign-off that was
#: given (所有者 <day> 签收) is not one of them.
OWNER_WORDS = re.compile(
    r"主人|你说|你定|你要|你问|你决定|要你|问你|你的决定|你的原话|所有者[^。；<]{0,16}(口头|决定|先签收|签收后)"
    r"|你(?:看过|看完)以后|你\s*(?:\d+\s*月\s*\d+\s*日|\d{4}-\d\d-\d\d)|你(?:同意|批准|点头|拍板|签收|确认|来定|再决定)"
    r"""|[Oo]wner,? (?:&quot;|["“「])"""
)

#: parts that are not prose: a style sheet, packed bytes (after their opening). Nothing is ever changed in them.
_KEEP = re.compile(
    r"(?P<style><style\b.*?</style>)|(?P<head>base64,|\"bdata\":\s*\")(?P<packed>[A-Za-z0-9+/=\\]+)",
    re.S,
)
_SCRIPT = re.compile(r"(<script\b.*?</script>)", re.S)
_BLOCK = re.compile(
    r"(</?(?:p|li|div|td|th|tr|table|thead|tbody|ul|ol|h[1-6]|section|article|blockquote|figcaption|figure|caption"
    r"|summary|details|br|pre|body|main|header|footer|aside|nav)\b[^>]*>)"
)
_TAG = re.compile(r"(<[^>]*>)")
_END = re.compile(r"[。；！？]|\.(?=\s|$)")

_DAY = r"(?P<day>\d{4}-\d\d-\d\d)"
_LABEL = r"(?:(?:plan )?goal )?(?:G\d{2,3}[a-z]?|DX\d+(?:/\d+)?|UP-\d+|PP-\d+|PRs? ?#\d+)(?![\w-])"
_OPEN, _SEP, _CLOSE = r"[（(]", r"[，,;；:：]", r"[)）]"

Rule = Tuple[Pattern[str], str]


def _rules(*pairs: Tuple[str, str]) -> Tuple[Rule, ...]:
    return tuple((re.compile(p, re.S), r) for p, r in pairs)


#: whole parts, and the lead's line under their note
_PARTS = _rules(
    (r"<!--.*?-->", ""),
    (
        r'<h2 id="reproduce">.*?(?=<h[12]\b|</main>|</article>|</div>|</body>|<script\b|\Z)',
        "",
    ),
    (r"<div[^>]*>\s*研究主管写于[^<]*</div>", ""),
    (r"研究主管写于[^<]*?下面是研究员的原页面[^<]*", ""),
)
#: the lead's box on a report page: an internal note (our own book, decisions, what was checked). It is dropped whole on
#: every page; the page's own conclusion stays.
_NOTE = re.compile(r'<section id="lead-note"[^>]*>.*?</section>', re.S)
#: what still points at the box once it is gone (only on a page that had one, so another box is never meant)
_POINTERS = _rules(
    (r"(?<=[。；>])[^，。；<>]{0,24}(?:最上面|上面|页首|页顶)的(?:那个)?框[^，。；<>]{0,10}[。；]", ""),
    (r"[，,]\s*[^，。；<>]{0,16}(?:最上面|上面|页首|页顶)的(?:那个)?框(?:里)?", ""),
)
#: signature lines; ``{card}`` is the page's card
_BYLINES = _rules(
    (r" · 研究员会话 [\w-]+(?: · 任务 G\d+)?(?: · 目标 G\d+(?:（[^（）<]*）)?)?", ""),
    (r"研究员会话 [\w-]+，任务 G\d+，", ""),
    (r" · 研究目标 G\d+", ""),
    (
        _DAY
        + r"\s*\(researcher [a-z0-9-]+,\s*(?:plan )?goal G\d+(?:,\s*theme [a-z-]+)?\)",
        r"\g<day> · {card}",
    ),
    (
        _DAY
        + r"\s*\(researcher [a-z0-9-]+,\s*(?:plan )?goal G\d+(?:,\s*theme [a-z-]+)?;\s*",
        r"\g<day> · {card} (",
    ),
    (
        _DAY
        + r"(?:\s*·|,)\s*researcher [a-z0-9-]+,\s*(?:plan )?goal G\d+(?:,\s*theme [a-z-]+)?",
        r"\g<day> · {card}",
    ),
)
#: the owner's words that can be cut out of a sentence; what is left of them costs the whole sentence
_PHRASES = _rules(
    (r",? ?[Oo]wner,? (?:&quot;.*?&quot;|“[^”<]*”)", ""),
    (r"（[^（）<]*(?:主人|语音|你 ?\d+ ?月)[^（）<]*）", ""),
    (r"对主人问题的回答", "回答"),
    (r"主人(?:点名的|提的|的(?=问题))", ""),
    (r"主人已签收，", ""),
    (r"主人 [\d: -]+签收数据(?:（[^（）<]*）)?之后，", ""),
    (r"主人签收数据(?:（[^（）<]*）)?后", ""),
    (r" ?· 所有者 [\d:]+ 口头同意开跑，主管读作签收", ""),
)
#: working labels, only where they stand in brackets or after a comma, or are part of a chart's name
_LABELS = _rules(
    (r"late:G\d+:", "late:"),
    (r"(图|表) G\d{2,3}-(\d+)", r"\1 \2"),
    (r"(图|表) G\d{2,3}(?!\d)", r"\1"),
    (r"review of PR ?#\d+", "review"),
    (r"PRs? ?#\d+ 不合并[^。<]*。", ""),
    (rf" ?{_OPEN}\s*{_LABEL}(?:\s*[，,;；、/和]\s*{_LABEL})*\s*{_CLOSE}", ""),
    (rf"({_OPEN})\s*{_LABEL}(?:\s*{_SEP}\s*|\s+(?![的和']))", r"\1"),
    (rf"\s*[，,;；]\s*{_LABEL}(?=\s*(?:{_CLOSE}|{_SEP}|[.。<]|$))", ""),
    (rf"((?:owner )?(?:decision|request)) {_LABEL}(?=\s*(?:{_CLOSE}|{_SEP}))", r"\1"),
    (r" ?PRs? ?#\d+(?: 分支上)?", ""),
    (r"mean short weight \(not tradable in ETFs\)", "mean short weight"),
)

_WHO = r"(?:研究主管|主管|负责人)"
#: who did or decides something, in card lines, report pages, tooltips and chart text
_WORDS = _rules(
    # the broker and the capital of a real account are not named; a backtest's design amount stays as an assumption
    (r"IBKR tiered fees", "tiered broker commission"),
    (r"(?<![A-Za-z_])ibkr_tiered(?![A-Za-z_\"])", "tiered broker commission"),
    (r"IBKR per-order", "broker per-order"),
    (r"IBKR Tiered(?: ?佣金)?", "券商分级佣金"),
    (r"(?<![A-Za-z_])IBKR(?![A-Za-z_])|Interactive Brokers|盈透(?:证券)?", "券商"),
    (r"首次实盘资金", "较小本金"),
    (r"first[- ]live capital", "a smaller capital"),
    (r"小账户逐笔回放", "按较小本金逐笔回放"),
    (r"小账户的交易成本", "本金较小时的交易成本"),
    (r"本金 ?5 ?万美元", "按较小本金重放"),
    (r"(?<=at )\$50,000", "a smaller capital"),
    (r"\$50,000", "smaller"),
    # our own book has no name of its own here
    (r"旧底仓", "分散组合（旧版）"),
    (r"底仓", "分散组合"),
    # a cover drawn from Moody's yields says whose they are
    (r"（穆迪 Baa 公司债减 10 年期国债）", "（穆迪 Baa 公司债减 10 年期国债；数据经 FRED，版权归穆迪）"),
    (r"(?:研究)?主管的决定", "决定"),
    (r"The researcher writes the first three lines.*?owner can overrule it\.", ""),
    (r"\bLead decision\b", "Decision"),
    (
        r"\(lead, (\d{4}-\d\d-\d\d)(?:, DX\d+)?(?:; recorded by the researcher[^()]*)?\)",
        r"(\1)",
    ),
    (r"\b([Tt])he (?:lead|owner)(?:'|’|&#x27;|&#39;)s ", r"\1he "),
    (r" by DX\d+", ""),
    (r"python -m alpha_research\.lead power", "power"),
    (r"\blead power\b", "power"),
    (r"\bLead power\b", "Power"),
    (r'<option value="lead">\s*等(?:研究)?主管决定\s*</option>', ""),
    (r"等(?:研究)?主管决定", "待定"),
    (r"(?:研究)?主管在复核能不能入池", "能不能入池还没定"),
    (r"(?:研究)?主管在复核", "还没定"),
    (r"等你决定", "待定"),
    (r"(?:研究)?主管决定(?=：)", "决定"),
    (r"(?:研究)?主管的读法", "读法"),
    (r"主管核对了什么", "核对了什么"),
    (r"主管(?:复算|重算)", "复算"),
    (r"主管先收窄", "先收窄"),
    (rf"（{_WHO}[，,] ?(?=\d{{4}})", "（"),
    (rf"决定（{_WHO}(?:[，,] ?DX\d+)?）", "决定"),
    (rf"{_WHO} (?=\d{{4}}-\d\d-\d\d(?: \d\d:\d\d)? ?(?:定|决定))", ""),
    # wording of 2026-12-23 (G284): folds that are for the researcher, and what was advised at the time
    (r"（给研究员看）", ""),
    (r"主管先缩小了范围", "先缩小了范围"),
    (r"研究员当时建议", "当时的建议是"),
    (r"研究员写于 (?=\d{4})", "写于 "),
    (r"，由主管决定(?=）)", ""),
    (r"、主管决定之前的更正", "、决定之前的更正"),
    (r"研究员也这样建议。", ""),
    (r"（研究员）", ""),
    (r"（研究员[，,] ?(?=\d{4})", "（"),
    (r"研究员 [\w/-]+(?: 会话)?，(?=\d{4})", ""),
    (r"研究员：(?=每一票)", "原算："),
    (r"研究员原建议", "原建议"),
    (r"研究员的建议原是", "原建议是"),
    (r"研究员建议", "建议"),
    (r"研究员的(?=推断|读法)", ""),
    (r"研究员子任务，", ""),
    (r"研究员查到", "另查到"),
    (r"研究员说", "原文说"),
    (r"与研究员一致", "与原结果一致"),
    (r"从研究员保存的", "从保存的"),
    (r"研究员(?=补|用|没能|都附)", ""),
    # sign-offs: the word goes, the fact about the data stays
    (r"[，,]\s*(?:已)?签收(?:，带警告)?(?=[）；])", ""),
    (r"（已签收）", ""),
    (r" 已签收(?=，)", ""),
    (r"(?<=<td>)已签收(?=</td>)", "有"),
    (
        r"[，,] ?(?:所有者|负责人|主管) ?\d{4}-\d\d-\d\d ?(?:签收|签字)(?:（[^（）<]*(?:（[^（）<]*）)?[^（）<]*）)?",
        "",
    ),
    (r"已经签收，工具有了", "数据和工具都有了"),
    (r"数据检查已签收", "做过数据检查"),
    (r"(?<=期货)已经签收", "已经有了"),
    (r"历史版本已经签收", "历史版本已经有了"),
    (r"数据在检验之后签收", "数据在检验之后才核对"),
    (r"要手工下载并签收", "要手工下载并核对"),
    (r"负责人签收了 \d+ 个，代码拒绝另外 \d+ 个。", ""),
    (r"会亏钱、会改变结果含义、不能撤回的事由负责人定；其余团队定，并且汇报。", "会亏钱、会改变结果含义、不能撤回的事，要先单独批准。"),
    # our working labels
    (r"UP-\d+ (?=rule set|condition table)", ""),
    (r"UP-\d+'s (?=power table)", "the "),
    (r"numbers\s+from\s+G\d+", "numbers from a later check"),
    (r"按 DX[\d/]+，", ""),
    (r"\bDX\d+ (?=hold)", ""),
    (r"G\d+ (?=修订|记录的)", ""),
    (r"\b[Oo]wner (?=events?\b|anchors?\b)", "listed "),
    (r"(?:[，,] ?|· ?)?任务 G\d+[a-z]?(?=[，,·。 <])", ""),
    (r"(?: ?· ?| ?)[（(]?late:G\d+:R\d+[）)]?", ""),
    (r"（G\d+）", ""),
    (r"扣 ?G\d+ 实测", "扣实测"),
    (r"G\d+ 的 (?=R0)", ""),
    (r"(?<=before any data), G\d+", ""),
    (r"\(G\d+, before any data\)", "(before any data)"),
    (r"\(before any data, G\d+\)", "(before any data)"),
    (r"\(researcher [a-z0-9-]+,\s*(?:plan )?goal G\d+\) ", ""),
)


#: one JavaScript string literal
_LITERAL = re.compile(r'"(?:[^"\\\n]|\\.)*"')
EDITS = Path(__file__).with_name("friends_edits.yaml")


def edits() -> dict:
    return yaml.safe_load(EDITS.read_text(encoding="utf-8")) or {}


def _wanted(old: str) -> Pattern[str]:
    out = re.escape(old).replace("…", ".*?")
    out = out.replace("'", "(?:'|’|&#x27;|&#39;)").replace('"', '(?:"|&quot;|“|”)')
    return re.compile(re.sub(r"(?:\\\ )+", r"\\s*", out), re.S)


def _splice(block: str, rx: Pattern[str], new: str) -> Tuple[str, int]:
    """``block`` with every match of ``rx`` in its visible text replaced by ``new``; inline tags stay."""
    pieces = _TAG.split(block)
    plain = "".join(pieces[::2])
    spans = [m.span() for m in rx.finditer(plain)]
    if not spans:
        return block, 0
    at = 0
    for n in range(0, len(pieces), 2):
        out = []
        for k, c in enumerate(pieces[n], at):
            hit = next((s for s in spans if s[0] <= k < s[1]), None)
            if hit is None:
                out.append(c)
            elif k == hit[0]:
                out.append(new)
        at += len(pieces[n])
        pieces[n] = "".join(out)
    out = "".join(pieces)
    return re.sub(r"<(b|i|em|strong|span|code|a)\b[^>]*>\s*</\1>", "", out), len(spans)


def _drop(part: str, rx: Pattern[str]) -> Tuple[str, int]:
    """``part`` without the rows, list items or paragraphs whose visible text holds ``rx``."""
    found = 0
    for tag in ("tr", "li", "p"):
        element = re.compile(rf"<{tag}\b[^>]*>(?:(?!<{tag}\b).)*?</{tag}>", re.S)

        def swap(m: "re.Match[str]") -> str:
            nonlocal found
            if rx.search(_TAG.sub("", m[0])):
                found += 1
                return ""
            return m[0]

        part = element.sub(swap, part)
        if found:
            break
    return part, found


def _without_panel(script: str, name: str) -> Tuple[str, int]:
    """One Plotly call without the trace ``name`` and, when that trace had a panel of its own in a column of panels,
    without the panel; the panels left share the height."""
    at = script.find("Plotly.newPlot(")
    if at < 0:
        return script, 0
    read = json.JSONDecoder().raw_decode
    start = script.index("[", at)
    data, end = read(script, start)
    gone = [t for t in data if t.get("name") == name]
    if not gone:
        return script, 0
    left = [t for t in data if t.get("name") != name]
    lay_at = script.index("{", end)
    layout, lay_end = read(script, lay_at)
    ref = gone[0].get("yaxis", "y")
    if ref != "y" and not any(t.get("yaxis", "y") == ref for t in left):
        yname, xname = "yaxis" + ref[1:], "xaxis" + gone[0].get("xaxis", "x")[1:]
        low, high = layout.pop(yname)["domain"]
        dead = layout.pop(xname, {})
        layout["annotations"] = [
            a for a in layout.get("annotations", []) if a.get("text") != name
        ]
        axes = [k for k in layout if k.startswith("yaxis")]
        floor = min(layout[k]["domain"][0] for k in axes)
        # the panels left stretch down to where the gone one began, then the chart loses the same share of height
        scale = (1 - low) / (1 - floor) if floor > low else 1.0
        for k in axes:
            a, b = layout[k]["domain"]
            layout[k]["domain"] = [
                round(max(0.0, 1 - (1 - a) * scale), 4),
                round(1 - (1 - b) * scale, 4),
            ]
        # the panel titles sit in paper coordinates and move with their panels
        for note in layout["annotations"]:
            if note.get("yref") == "paper" and "y" in note:
                note["y"] = round(max(0.0, 1 - (1 - note["y"]) * scale), 4)
        shared = "x" + xname[5:]
        xs = sorted({t.get("xaxis", "x") for t in left}, key=lambda x: int(x[1:] or 1))
        bottom = xs[-1]
        for x in xs:
            axis = layout.setdefault("xaxis" + x[1:], {})
            if x != bottom and axis.get("matches") == shared:
                axis["matches"] = bottom
        last = layout["xaxis" + bottom[1:]]
        last.pop("matches", None)
        last["showticklabels"] = dead.get("showticklabels", True)
        if "height" in layout:
            layout["height"] = round(layout["height"] / scale)
    out = (
        lambda x: json.dumps(x, ensure_ascii=True, separators=(",", ":"))
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
    )
    return script[:start] + out(left) + script[end:lay_at] + out(layout) + script[
        lay_end:
    ], len(gone)


def apply_edits(text: str, page: str) -> Tuple[str, List[str], List[str]]:
    """The page's own sentences of ``friends_edits.yaml``: the text, what was done, and what was not found."""
    cuts: List[str] = []
    missing: List[str] = []
    for edit in edits().get(page, []):
        if isinstance(edit, dict):
            parts = _SCRIPT.split(text)
            done = 0
            for n in range(1, len(parts), 2):
                parts[n], got = _without_panel(parts[n], edit["figure"])
                done += got
            text = "".join(parts)
            what = f"chart trace and its panel taken out: {edit['figure']}"
        else:
            old, new = edit
            rx = _wanted(old)
            parts = _SCRIPT.split(text)
            done = 0
            for n in range(0, len(parts), 2):
                if new is None:
                    parts[n], got = _drop(parts[n], rx)
                    done += got
                else:
                    blocks = _BLOCK.split(parts[n])
                    for k in range(0, len(blocks), 2):
                        blocks[k], got = _splice(blocks[k], rx, new)
                        done += got
                    parts[n] = "".join(blocks)
            text = "".join(parts)
            what = f"[{old}] -> [{'(row dropped)' if new is None else new}]"
        (cuts if done else missing).append(what if done else str(edit))
    return text, cuts, missing


def _escaped(script: str, cuts: List[str]) -> str:
    """The rules for words and labels inside string literals written as ``\\uXXXX``."""

    def swap(m: "re.Match[str]") -> str:
        if "\\u" not in m[0]:
            return m[0]
        try:
            said = json.loads(m[0])
        except ValueError:
            return m[0]
        new = said
        for pattern, to in _WORDS + _LABELS:
            new = pattern.sub(to, new)
        if new == said:
            return m[0]
        cuts.append(f"chart text: [{said}] -> [{new}]")
        return json.dumps(new).replace("<", "\\u003c").replace(">", "\\u003e")

    return _LITERAL.sub(swap, script)


def _seen(text: str) -> str:
    return " ".join(_TAG.sub("", text).split())


def _apply(part: str, rules: Tuple[Rule, ...], cuts: List[str], card: str = "") -> str:
    for pattern, new in rules:

        def swap(m: "re.Match[str]") -> str:
            got = m.expand(new.replace("{card}", card))
            around = (
                part[max(0, m.start() - 30) : m.start()],
                part[m.end() : m.end() + 30],
            )
            said = _seen(m[0]) or m[0]
            cuts.append(
                f"[{said}] -> [{got}]   …{_seen(around[0])}▮{_seen(around[1])}…"
            )
            return got

        part = pattern.sub(swap, part)
    return part


def _drop_sentences(block: str, cuts: List[str]) -> str:
    """The text between two block tags, without the sentences that hold a word of the owner; inline tags stay."""
    pieces = _TAG.split(block)
    plain = "".join(pieces[::2])
    hits = [m.start() for m in OWNER_WORDS.finditer(plain)]
    if not hits:
        return block
    edges = [0] + [m.end() for m in _END.finditer(plain)] + [len(plain)]
    gone = set()
    for start, end in zip(edges, edges[1:]):
        if any(start <= h < end for h in hits):
            gone.update(range(start, end))
            cuts.append(f"sentence dropped: {' '.join(plain[start:end].split())}")
    at = 0
    for n in range(0, len(pieces), 2):
        kept = "".join(c for k, c in enumerate(pieces[n], at) if k not in gone)
        at += len(pieces[n])
        pieces[n] = kept
    out = "".join(pieces)
    out = re.sub(r"<(b|i|em|strong|span|code|a)\b[^>]*>\s*</\1>", "", out)
    return out if _seen(out) else ""


def without_note(text: str) -> Tuple[str, List[str]]:
    """``text`` without the lead's box and without the half sentences that point at it."""
    text, found = _NOTE.subn("", text)
    if not found:
        return text, []
    cuts = ["the lead's box dropped whole"]
    parts = _SCRIPT.split(text)
    for n in range(0, len(parts), 2):
        parts[n] = _apply(parts[n], _POINTERS, cuts)
    return "".join(parts), cuts


def trim(text: str, card: str = "") -> Tuple[str, List[str]]:
    """``text`` without what this edition leaves out, and the list of what was dropped or changed. A word of the owner
    that sits in a script (a chart's own text) stays, and the page is then refused."""
    text, cuts = without_note(text)
    blobs: List[str] = []

    def hide(m: "re.Match[str]") -> str:
        blobs.append(m["style"] or m["packed"])
        return (m["head"] or "") + f"\x00{len(blobs) - 1}\x00"

    # packed bytes and style sheets are set aside, so a script that holds them is still read as one script
    parts = _SCRIPT.split(_KEEP.sub(hide, text))
    for j in range(0, len(parts), 2):
        part = _apply(parts[j], _PARTS, cuts, card)
        part = _apply(part, _BYLINES, cuts, card)
        part = _apply(part, _PHRASES, cuts, card)
        part = _apply(part, _WORDS, cuts, card)
        blocks = _BLOCK.split(part)
        for n in range(0, len(blocks), 2):
            blocks[n] = _drop_sentences(blocks[n], cuts)
        part = "".join(blocks)
        parts[j] = re.sub(r"<(p|li|h[1-6])\b[^>]*>\s*</\1>", "", part)
    for j in range(1, len(parts), 2):
        parts[j] = _apply(_escaped(parts[j], cuts), _WORDS, cuts, card)
    out = _apply("".join(parts), _LABELS, cuts, card)
    return re.sub("\x00(\\d+)\x00", lambda m: blobs[int(m[1])], out), cuts
