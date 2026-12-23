"""What the friends' edition takes out of its own copies of the pages (G283). The repository's files are never changed.

A sentence that addresses or quotes the owner is dropped, not the page. Signature lines say the day and the card only,
working labels in brackets or after a comma go, and the "Reproduce" commands go. Every piece that is dropped or changed
is returned, so the lead can read the list before anything is shown.
"""

from __future__ import annotations

import re
from typing import List, Pattern, Tuple

#: words that ask or address the owner, repeat what they said or say that something waits for them. A sign-off that was
#: given (所有者 <day> 签收) is not one of them.
OWNER_WORDS = re.compile(
    r"主人|你说|你定|你要|你问|你决定|要你|问你|你的决定|你的原话|所有者[^。；<]{0,16}(口头|决定|先签收|签收后)"
    r"|你(?:看过|看完)以后|你\s*(?:\d+\s*月\s*\d+\s*日|\d{4}-\d\d-\d\d)|你(?:同意|批准|点头|拍板|签收|确认|来定|再决定)"
    r"""|[Oo]wner,? (?:&quot;|["“「])"""
)

#: parts that are not prose: a style sheet, packed bytes. Nothing is ever changed in them.
_KEEP = re.compile(
    r"(<style\b.*?</style>|(?:base64,|\"bdata\":\s*\")[A-Za-z0-9+/=\\]+)", re.S
)
_SCRIPT = re.compile(r"(<script\b.*?</script>)", re.S)
_BLOCK = re.compile(
    r"(</?(?:p|li|div|td|th|tr|table|thead|tbody|ul|ol|h[1-6]|section|article|blockquote|figcaption|figure|caption"
    r"|summary|details|br|pre|body|main|header|footer|aside|nav)\b[^>]*>)"
)
_TAG = re.compile(r"(<[^>]*>)")
_END = re.compile(r"[。；！？]|\.(?=\s|$)")

_DAY = r"(?P<day>\d{4}-\d\d-\d\d)"
_LABEL = r"(?:(?:plan )?goal )?(?:G\d{2,3}[a-z]?|DX\d+(?:/\d+)?|PRs? ?#\d+)(?![\w-])"
_OPEN, _SEP, _CLOSE = r"[（(]", r"[，,;；:：]", r"[)）]"

Rule = Tuple[Pattern[str], str]


def _rules(*pairs: Tuple[str, str]) -> Tuple[Rule, ...]:
    return tuple((re.compile(p, re.S), r) for p, r in pairs)


#: whole parts, and the lead's line under their note
_PARTS = _rules(
    (
        r'<h2 id="reproduce">.*?(?=<h[12]\b|</main>|</article>|</div>|</body>|<script\b|\Z)',
        "",
    ),
    (r"<div[^>]*>\s*研究主管写于[^<]*</div>", ""),
    (r"研究主管写于[^<]*?下面是研究员的原页面[^<]*", ""),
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


def trim(text: str, card: str = "") -> Tuple[str, List[str]]:
    """``text`` without what this edition leaves out, and the list of what was dropped or changed. A word of the owner
    that sits in a script (a chart's own text) stays, and the page is then refused."""
    cuts: List[str] = []
    kept = _KEEP.split(text)
    for i in range(0, len(kept), 2):
        parts = _SCRIPT.split(kept[i])
        for j in range(0, len(parts), 2):
            part = _apply(parts[j], _PARTS, cuts, card)
            part = _apply(part, _BYLINES, cuts, card)
            part = _apply(part, _PHRASES, cuts, card)
            blocks = _BLOCK.split(part)
            for n in range(0, len(blocks), 2):
                blocks[n] = _drop_sentences(blocks[n], cuts)
            part = "".join(blocks)
            parts[j] = re.sub(r"<(p|li|h[1-6])\b[^>]*>\s*</\1>", "", part)
        kept[i] = _apply("".join(parts), _LABELS, cuts, card)
    return "".join(kept), cuts
