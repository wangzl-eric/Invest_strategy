"""Intuition with every method (owner decision DX85): each panel of the page carries one or two plain sentences.

The default text of a panel is an entry of the standing list, section 直觉理解 of
``docs/guides/ml_research_literature.md``: a bullet ``- **<name>。** <text>``. A panel names the entry it uses by the
start of that name (``PANEL_DEFAULTS``); ``deliverable.json`` ``intuition`` may replace any panel's text with one
that carries the study's own number. A panel with neither fails the build (:class:`IntuitionError`).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, Iterable, Optional

REPO = Path(__file__).resolve().parents[4]
STANDING_LIST = REPO / "docs" / "guides" / "ml_research_literature.md"
SECTION = "## 直觉理解"

#: Panel id -> the start of the standing-list entry used when the deliverable gives no text of its own.
PANEL_DEFAULTS: Dict[str, str] = {
    "stacked": "叠放图",
    "stats": "不只看夏普",
    "baselines": "和同敞口、同贝塔的基准比",
    "tail": "β 和尾部",
    "normal": "和正态模型比",
    "cases": "关键事件案例",
    "auc": "AUC",
    "f1": "F1",
    "calibration": "校准",
    "importance": "样本外置换重要性",
    "derivation": "从概率到仓位",
    "underlying": "逐只标的",
    "under_prob": "模型输出：概率与下注大小",
    "under_direction": "模型输出：方向",
    "under_vol": "模型输出：年化波动",
    "compare": "各次运行并排",
    "controls": "组合层面的对照",
}

_BULLET = re.compile(r"^- \*\*(?P<name>.+?)\*\*\s*(?P<text>.*)$")


class IntuitionError(ValueError):
    """A panel has no intuition line (DX85)."""


def standing_list(path: Path = STANDING_LIST) -> Dict[str, str]:
    """Entry name (without its closing 。) -> text, from the 直觉理解 section."""
    if not path.exists():
        return {}
    out: Dict[str, str] = {}
    inside = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            inside = line.strip().startswith(SECTION)
            continue
        m = _BULLET.match(line.strip()) if inside else None
        if m:
            out[m.group("name").rstrip("。.").strip()] = m.group("text").strip()
    return out


def lookup(key: str, entries: Dict[str, str]) -> Optional[str]:
    for name, text in entries.items():
        if name.startswith(key):
            return text
    return None


def _usable(text: Optional[str]) -> bool:
    """A sentence, not a bare name: some words and a full stop."""
    if not text or not text.strip():
        return False
    return len(text.strip()) >= 10 and any(
        mark in text for mark in ("。", ".", "！", "？")
    )


def resolve(
    panels: Iterable[str],
    overrides: Optional[Dict[str, str]] = None,
    entries: Optional[Dict[str, str]] = None,
    defaults: Optional[Dict[str, str]] = None,
) -> Dict[str, str]:
    """The intuition text of every panel shown; raises if one has none."""
    overrides = overrides or {}
    entries = standing_list() if entries is None else entries
    defaults = PANEL_DEFAULTS if defaults is None else defaults
    out, missing = {}, []
    for panel in panels:
        text = overrides.get(panel)
        if text is None and panel in defaults:
            text = lookup(defaults[panel], entries)
        if not _usable(text):
            missing.append(panel)
        else:
            out[panel] = text.strip()
    if missing:
        raise IntuitionError(
            "no intuition line for panel(s) "
            + ", ".join(missing)
            + " (DX85): add one to deliverable.json 'intuition' or to section 直觉理解 of "
            "docs/guides/ml_research_literature.md"
        )
    return out


__all__ = [
    "IntuitionError",
    "PANEL_DEFAULTS",
    "STANDING_LIST",
    "lookup",
    "resolve",
    "standing_list",
]
