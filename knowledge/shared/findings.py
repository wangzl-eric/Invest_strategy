"""The findings library (G247, owner decision DX179, 2026-12-22).

Owner, by voice: put the exploration analyses of the different cards together, then brainstorm which directions
we can look at, or which new ideas they can lead to. A closed card's findings stay useful.

Every study folder with a concluded exploration holds one ``findings.yaml`` (no shared file, so no merge
conflicts): three to five findings, each copied from that study's own ``eda.md`` (conclusion, chain table, failure
review), never computed again::

    study: 2026-12-01_eda_idea064_52w_high
    card: IDEA-064        # or `market` for an exploration of a market with no card behind it (G252)
    page: 2026-12-22_标普500_…_数据探索.html   # only when the page is kept off main (exchange numbers): its file name
    findings:
      - zh: "一句话，带一个数。"
        where: "§8 Conclusion"
        product: [equity]
        driver: [flows]
        who_pays: "谁付出了代价"
        when: always
        evidence: training_only
        use: none

The vocabularies below are closed (a check refuses anything else); their Chinese labels are what the home page
shows. ``python -m knowledge.shared.findings check`` validates every file; the study registry holds a concluded
exploration dated 2026-12-23 or later to having one (``missing_for``).
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional

import yaml

ROOT = Path(__file__).resolve().parents[2]
STUDIES = ROOT / "knowledge" / "studies"
FILE = "findings.yaml"
#: A concluded exploration dated on or after this day must carry its findings (DX179).
REQUIRED_FROM = "2026-12-23"
MIN_FINDINGS, MAX_FINDINGS = 2, 5
#: ``card:`` of a market exploration that has no IDEAS card behind it (G252, US Treasuries); no card page to link to.
MARKET_CARD = "market"
#: ``page:`` of a study whose page holds exchange numbers and stays in the owner's reports folder (G259).
LOCAL_PAGE = re.compile(r"^20\d\d-\d\d-\d\d_[^/]+_数据探索\.html$")

PRODUCT: Dict[str, str] = {
    "equity": "股票",
    "rates": "利率债",
    "credit": "信用债",
    "commodity": "商品",
    "volatility": "波动率",
    "fx": "外汇",
    "multi_asset": "多资产",
}
DRIVER: Dict[str, str] = {
    "business_cycle": "经济周期",
    "inflation": "通胀",
    "rates": "利率",
    "volatility": "波动率",
    "flows": "资金流与被迫交易",
    "calendar": "日历",
    "valuation": "估值",
    "carry": "持有收益",
    "other": "其他",
}
WHEN: Dict[str, str] = {
    "before_stress": "压力之前",
    "during_stress": "压力之中",
    "after_stress": "压力之后",
    "always": "始终",
}
EVIDENCE: Dict[str, str] = {
    "training_only": "只在训练期",
    "also_2022_2025": "2022 到 2025 年也看了",
    "one_or_two_cases": "只有一两个案例",
    "contradicted_later": "后来被推翻",
}
USE: Dict[str, str] = {
    "stand_alone": "可单独成策略",
    "condition": "给别的策略做条件",
    "risk_warning": "风险提示",
    "none": "没有用处",
}
FIELDS = ("zh", "where", "product", "driver", "who_pays", "when", "evidence", "use")
#: Words a finding may not use (the lead, 2026-12-22): the owner reads the page in plain Chinese, and a finding is a fact
#: about a market or a limit of the data, never a pass chance, power or a made-up world (DX155, DX156, DX165).
#: Each entry is (pattern, what to say instead). ``refused_words`` is the check; the page's own check follows it.
REFUSED = (
    (r"P\d-\d", "test codes such as P7-1: say what was measured"),
    (
        r"(?<![A-Za-z])IC(?![A-Za-z])",
        "IC: say the correlation of the ranking with the next return",
    ),
    (r"(?<![A-Za-z])BH(?![A-Za-z])", "BH: leave out the adjusted p"),
    (r"VR\d+|(?<![A-Za-z])R1(?![A-Za-z0-9])", "VR12 and R1: say what was compared"),
    (r"[A-F] 臂|(?<![A-Za-z])F\d(?![A-Za-z0-9])", "arm names: say what the arm does"),
    (r"Spearman|Newey|类内|所有者的尺度", "method words: say what was measured"),
    (r"根(?![据本源])", "根 (a futures root): say the commodity or contract"),
    (
        r"先验|功效|有效下注|独立下注|通过概率|合成世界|多少机会",
        "a pass chance, power or made-up world (DX155, DX156, DX165)",
    ),
    (r"账本", "账本 (a book): say 组合 or 底仓"),
    (
        r"门控|债券袖|袖子|各自袖",
        "gate and sleeve: say the rule that cuts the position, and the bond part",
    ),
    (
        r"未签名|带符号|水平中性|虚拟变量|痕迹链|链条|持有收益链|择时读法",
        "the checks' own terms: say what was measured",
    ),
    (
        r"CM30|(?<![A-Za-z])[a-z]+_[a-z]+",
        "internal names such as high_vol: say it in Chinese",
    ),
    (
        r"\d(?:\.\d+)?e[+-]?\d+",
        "scientific notation: write the number in words or percent",
    ),
)
_CJK = re.compile(r"[一-鿿]")
_DIGIT = re.compile(r"\d")


def _as_list(v) -> List[str]:
    if v is None:
        return []
    return [str(x) for x in v] if isinstance(v, (list, tuple)) else [str(v)]


def path_of(study: str) -> Path:
    return STUDIES / study / FILE


def refused_words(zh: str) -> List[str]:
    """What a finding's sentence says that the owner's page does not use (empty when it is fine)."""
    return [why for pat, why in REFUSED if re.search(pat, zh)]


def problems_in(data: object, study: str) -> List[str]:
    """Everything wrong with one parsed ``findings.yaml`` (empty when it is fine)."""
    out: List[str] = []
    if not isinstance(data, dict):
        return [f"{study}: the file must be a mapping with study, card and findings"]
    if data.get("study") != study:
        out.append(f"{study}: study is {data.get('study')!r}, expected {study!r}")
    if not re.fullmatch(MARKET_CARD + r"|IDEA-\d{3}", str(data.get("card", ""))):
        out.append(
            f"{study}: card must look like IDEA-064, or be `{MARKET_CARD}` for an exploration of a market with no card"
        )
    page = data.get("page")
    if page is not None and not LOCAL_PAGE.match(str(page)):
        out.append(
            f"{study}: page is the file name of the exploration page kept in the owner's reports folder "
            f"(日期_短名_数据探索.html), not {page!r}"
        )
    items = data.get("findings")
    if not isinstance(items, list) or not (MIN_FINDINGS <= len(items) <= MAX_FINDINGS):
        n = len(items) if isinstance(items, list) else 0
        out.append(
            f"{study}: {MIN_FINDINGS} to {MAX_FINDINGS} findings expected, found {n}"
        )
        items = items if isinstance(items, list) else []
    for i, f in enumerate(items, 1):
        at = f"{study} finding {i}"
        if not isinstance(f, dict):
            out.append(f"{at}: must be a mapping")
            continue
        extra = sorted(set(f) - set(FIELDS))
        missing = [k for k in FIELDS if f.get(k) in (None, "", [])]
        if extra:
            out.append(f"{at}: unknown field {', '.join(extra)}")
        if missing:
            out.append(f"{at}: missing {', '.join(missing)}")
        zh = str(f.get("zh", ""))
        if zh and (not _CJK.search(zh) or not _DIGIT.search(zh)):
            out.append(f"{at}: zh is one plain Chinese sentence with a number")
        for why in refused_words(zh):
            out.append(f"{at}: zh uses {why}")
        if len(zh) > 160:
            out.append(f"{at}: zh is {len(zh)} characters, one sentence is at most 160")
        for key, vocab in (("product", PRODUCT), ("driver", DRIVER)):
            bad = [v for v in _as_list(f.get(key)) if v not in vocab]
            if bad:
                out.append(f"{at}: {key} {', '.join(bad)} not in {', '.join(vocab)}")
        for key, vocab in (("when", WHEN), ("evidence", EVIDENCE), ("use", USE)):
            if f.get(key) not in vocab:
                out.append(f"{at}: {key} {f.get(key)!r} not in {', '.join(vocab)}")
    return out


def load(study: str) -> Optional[dict]:
    p = path_of(study)
    if not p.exists():
        return None
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def all_findings(root: Path = STUDIES) -> List[dict]:
    """Every finding of every study, each with its study, card and the file's path."""
    rows: List[dict] = []
    for p in sorted(root.glob(f"*/{FILE}")):
        data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        for n, f in enumerate(data.get("findings") or [], 1):
            rows.append(
                {
                    **f,
                    "study": p.parent.name,
                    "card": data.get("card"),
                    "n": n,
                    "product": _as_list(f.get("product")),
                    "driver": _as_list(f.get("driver")),
                }
            )
    return rows


def concluded_studies(root: Path = STUDIES) -> List[str]:
    """Study folders with a concluded ``eda.md`` (a filled Recommendation and a Concluded date)."""
    from knowledge.shared.eda.report import is_concluded

    return [
        p.parent.name
        for p in sorted(root.glob("*/eda.md"))
        if is_concluded(p.read_text(encoding="utf-8"))
    ]


def missing_for(root: Path = STUDIES) -> List[str]:
    """Concluded explorations dated on or after :data:`REQUIRED_FROM` with no ``findings.yaml`` (DX179)."""
    return [
        s
        for s in concluded_studies(root)
        if s[:10] >= REQUIRED_FROM and not (root / s / FILE).exists()
    ]


def check(root: Path = STUDIES) -> List[str]:
    out: List[str] = []
    for p in sorted(root.glob(f"*/{FILE}")):
        try:
            data = yaml.safe_load(p.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            out.append(f"{p.parent.name}: not valid YAML ({exc})")
            continue
        out += problems_in(data, p.parent.name)
    out += [
        f"{s}: a concluded exploration dated {REQUIRED_FROM} or later needs its {FILE} (DX179)"
        for s in missing_for(root)
    ]
    return out


def main(argv: Optional[Iterable[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["check", "list"])
    a = ap.parse_args(list(argv) if argv is not None else None)
    if a.cmd == "list":
        rows = all_findings()
        for r in rows:
            print(f"{r['card']} · {r['study']} #{r['n']} · {r['zh']}")
        print(f"{len(rows)} findings in {len({r['study'] for r in rows})} studies")
        return 0
    found = check()
    for line in found:
        print("FAIL", line)
    n = len(list(STUDIES.glob(f"*/{FILE}")))
    print(f"{'FAIL' if found else 'OK'}: {n} {FILE} file(s), {len(found)} problem(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
