"""Notation table for owner pages, and the check that a page with math has one (G158, 2026-12-16).

Twice on 2026-12-16 the owner could not read a page's symbols ($r^n_t$ on the steepener page, $S^{tr}_m$
on the G156 page: "我不知道是什么意思"). The owner's rule, by voice: signal construction comes with a
notation explanation. So:

* :func:`notation_table` writes ``<section class="notation"><h3>符号说明</h3><table>`` with the columns
  符号 | 读法 | 意思（白话） | 单位 | 例子（真实数据）;
* :func:`problems` is the check (run by ``python -m knowledge.shared.book_chart check``, the pre-commit
  hook on added or changed pages): a page with math (``$$``, ``\\(``, ``\\[`` or inline ``$...$`` with a
  backslash, ``^``, ``_`` or ``=`` in it) needs that section, and every symbol with a super- or subscript
  in its math, and every short ``\\text{..}`` / ``\\mathrm{..}`` label (an ASCII name such as DGS10, or any
  label inside a script, such as the 陡 of $r^{\\text{陡}}$), must appear in the table's symbols.

A heuristic, cheap and strict only where it is sure: it reads the page's text outside ``<script>`` and
``<style>``; a page without math passes; dollar amounts ("$50 and $60") are not math.

Example::

    from knowledge.shared.notation import notation_table
    notation_table([
        (r"s_t", "s 下标 t", "第 t 天的斜率：10 年期收益率减 2 年期", "百分点", "2019-07-31：2.02 − 1.87 = 0.15"),
    ], delim=("$", "$"))
"""

from __future__ import annotations

import html as _html
import re
from typing import Iterable, List, Optional, Sequence, Set, Tuple

COLUMNS = ("符号", "读法", "意思（白话）", "单位", "例子（真实数据）")

#: On a phone the five columns were one to three characters wide (G284): each symbol becomes one block, its meaning in
#: full width. The home server puts the same rules over the pages saved before (``home/layer.py``).
PHONE_CSS = """@media (max-width:760px){
.notation table,.notation tbody,.notation tr,.notation td{display:block;width:auto}
.notation thead{display:none}
.notation tr{border:1px solid #ddd;margin:0 0 8px;padding:6px 10px}
.notation td,.notation td:first-child{border:0;padding:1px 0;text-align:left;white-space:normal;position:static}
.notation td:empty{display:none}
.notation td:nth-child(2)::before{content:"读作 "}
.notation td:nth-child(4)::before{content:"单位："}
.notation td:nth-child(5)::before{content:"例子："}
.notation td:is(:nth-child(2),:nth-child(4),:nth-child(5)){color:#5f5f5f}
}"""

_SECTION = re.compile(
    r"<section[^>]*class=[\"'][^\"']*\bnotation\b[^\"']*[\"'][^>]*>[\s\S]*?</section>",
    re.I,
)
_DROP = re.compile(r"<(script|style)\b[^>]*>[\s\S]*?</\1>", re.I)
_MATH = re.compile(
    r"\$\$([\s\S]+?)\$\$|\\\[([\s\S]+?)\\\]|\\\(([\s\S]+?)\\\)|(?<![\\$\w])\$([^$<>\n]{1,300}?)\$(?!\w)"
)
_INLINE_MATH = re.compile(r"[\\^_=]")
_LABEL = re.compile(r"\\(?:text|mathrm|textrm|mathit|textit)\s*\{([^{}]*)\}")
_ACCENTS = (
    "hat",
    "widehat",
    "bar",
    "overline",
    "tilde",
    "widetilde",
    "dot",
    "ddot",
    "vec",
    "check",
)
_NOT_SYMBOLS = {
    "sum", "prod", "int", "lim", "max", "min", "sup", "inf", "arg", "argmax", "argmin", "log", "ln",
    "exp", "frac", "dfrac", "tfrac", "sqrt", "left", "right", "big", "Big", "bigg", "Bigg", "operatorname",
    "mathbb", "mathbf", "mathcal", "text", "mathrm", "quad", "qquad", "cdot", "times", "mid", "in",
    "limits", "underbrace", "overbrace", "E", "Pr",
}  # fmt: skip


def notation_table(
    rows: Iterable[Sequence[str]],
    *,
    title: str = "符号说明",
    delim: Tuple[str, str] = ("\\(", "\\)"),
    note: str = "",
) -> str:
    """The section: one row per symbol, (TeX symbol, how to read it, plain meaning, unit, a real example).

    ``delim`` wraps the symbol for the page's MathJax: ``("$", "$")`` on pages that set
    ``inlineMath: [['$','$']]``. Text cells are escaped; the symbol is TeX. The last column is left out when no row
    has an example."""
    body = []
    rows = [list(row) for row in rows]
    blank = ("", "-", "—", "–")
    bare = all(len(r) == len(COLUMNS) and r[-1].strip() in blank for r in rows)
    shown = COLUMNS[:-1] if bare else COLUMNS
    for row in rows:
        cells = list(row)
        if len(cells) != len(COLUMNS):
            raise ValueError(
                f"a notation row has {len(COLUMNS)} cells {COLUMNS}, got {len(cells)}: {cells!r}"
            )
        sym, rest = cells[0].strip(), cells[1:]
        if not sym or not all(c.strip() for c in rest[:2]):
            raise ValueError(f"symbol, reading and meaning are required: {cells!r}")
        tds = [f"<td>{delim[0]}{_html.escape(sym, quote=False)}{delim[1]}</td>"]
        tds += [f"<td>{_html.escape(c)}</td>" for c in rest[: len(shown) - 1]]
        body.append("<tr>" + "".join(tds) + "</tr>")
    head = "".join(f"<th>{c}</th>" for c in shown)
    extra = f'<p class="notation-note">{_html.escape(note)}</p>' if note else ""
    return (
        '<section class="notation"><style>.notation table{border-collapse:collapse;font-size:14px;margin:6px 0}'
        ".notation th,.notation td{border:1px solid #ddd;padding:4px 8px;text-align:left;vertical-align:top}"
        f".notation th{{background:#f4f6f8}}{PHONE_CSS}</style>"
        f"<h3>{_html.escape(title)}</h3>{extra}<table><thead><tr>{head}</tr></thead><tbody>"
        + "".join(body)
        + "</tbody></table></section>"
    )


# --------------------------------------------------------------------------- reading the math


def math_segments(text: str) -> List[str]:
    """TeX of every math segment in ``text`` (HTML outside scripts and styles)."""
    out = []
    for m in _MATH.finditer(text):
        display = m.group(1) or m.group(2) or m.group(3)
        if display is not None:
            out.append(_html.unescape(display))
        elif _INLINE_MATH.search(m.group(4)):
            out.append(_html.unescape(m.group(4)))
    return out


def _script_end(tex: str, k: int) -> int:
    """Index after the script argument starting at ``k`` (after ``^`` or ``_``)."""
    while k < len(tex) and tex[k] == " ":
        k += 1
    if k >= len(tex):
        return k
    if tex[k] == "{":
        depth = 0
        for j in range(k, len(tex)):
            depth += tex[j] == "{"
            depth -= tex[j] == "}"
            if depth == 0:
                return j + 1
        return len(tex)
    if tex[k] == "\\":
        m = re.match(r"\\[A-Za-z]+", tex[k:])
        return k + (m.end() if m else 1)
    return k + 1


_BASE = re.compile(
    r"(?:\\(?P<acc>"
    + "|".join(_ACCENTS)
    + r")\s*\{?\s*)?(?P<sym>\\[A-Za-z]+|(?<![A-Za-z])[A-Za-z](?![A-Za-z]))\s*\}?\s*(?=[\^_])"
)


def scripted_symbols(tex: str) -> Set[str]:
    """Base symbols that carry a super- or subscript, as "r", "\\sigma", "\\hat\\sigma". Scripts are
    skipped whole, so the n in y^n_t is not a symbol of its own."""
    found: Set[str] = set()
    k = 0
    while k < len(tex):
        m = _BASE.search(tex, k)
        if not m:
            break
        sym = m.group("sym")
        j = m.end()
        while j < len(tex) and tex[j] in "^_":
            j = _script_end(tex, j + 1)
            while j < len(tex) and tex[j] == " ":
                j += 1
        if sym.lstrip("\\") not in _NOT_SYMBOLS:
            found.add((f"\\{m.group('acc')}" if m.group("acc") else "") + sym)
        k = max(j, m.start() + 1)
    return found


def labels(tex: str) -> Set[str]:
    """Short \\text / \\mathrm labels that name something: an ASCII name (DGS10, tr) anywhere, or any
    label inside a super- or subscript (the 陡 of r^{\\text{陡}}). Prose in \\text is not a label.
    """
    out: Set[str] = set()
    for m in _LABEL.finditer(tex):
        lab = m.group(1).strip()
        if not lab or len(lab) > 8 or re.search(r"\s", lab):
            continue
        before = tex[: m.start()].rstrip()
        in_script = (
            before.endswith("{")
            and before[:-1].rstrip().endswith(("^", "_"))
            or before.endswith(("^", "_"))
        )
        if in_script or re.fullmatch(r"[A-Za-z][A-Za-z0-9.\-]*", lab):
            out.add(lab)
    return out


_TOKEN = re.compile(
    r"(?:\\(?P<acc>"
    + "|".join(_ACCENTS)
    + r")\s*\{?\s*)?(?P<sym>\\[A-Za-z]+|(?<![A-Za-z\\])[A-Za-z](?![A-Za-z]))"
)


def tokens(tex: str) -> Set[str]:
    """Every symbol in ``tex``, scripted or not: a table may list D(n,y) for a page's D_2."""
    out = scripted_symbols(tex)
    for m in _TOKEN.finditer(_LABEL.sub(" ", tex)):
        out.add((f"\\{m.group('acc')}" if m.group("acc") else "") + m.group("sym"))
    return out


def _norm(s: str) -> str:
    return re.sub(r"[\s{}]", "", s)


def problems(page_html: str) -> Optional[str]:
    """None if the page is fine, else why it is refused (naming the missing symbols)."""
    text = _DROP.sub("", page_html)
    sections = _SECTION.findall(text)
    outside = _SECTION.sub("", text)
    # R² is a common statistic's name, not a symbol the page defines.
    segs = [s for s in math_segments(outside) if _norm(s) not in ("R^2",)]
    if not segs:
        return None
    if not sections:
        return 'math without a notation table (<section class="notation">, knowledge.shared.notation.notation_table)'
    table_tex = [
        _html.unescape(next(g for g in m.groups() if g is not None))
        for m in _MATH.finditer("".join(sections))
    ]
    table_syms = {_norm(s) for t in table_tex for s in tokens(t)}
    table_plain = _html.unescape(_norm("".join(sections)))
    need_syms = {_norm(s) for t in segs for s in scripted_symbols(t)}
    need_labels = {lab for t in segs for lab in labels(t)}
    missing = sorted(s for s in need_syms if s not in table_syms)
    missing += sorted(lab for lab in need_labels if _norm(lab) not in table_plain)
    if missing:
        return "symbols missing from the notation table: " + ", ".join(missing[:12])
    return None
