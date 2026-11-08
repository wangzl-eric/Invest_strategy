"""The strategy thesis every tested idea states (owner decision DX16, 2026-11-08).

The owner asked that each proposed strategy say plainly:

1. **Economic rationale** (信号的经济学原理): why the signal should predict returns.
2. **What it earns** (信号赚的是什么钱): a *mispricing* (who misprices which exposure, and
   why it persists), a *risk premium* (which risk the holder bears, and who pays to shed
   it), or *both*.
3. **When it fails** (信号什么情况下会失效): the conditions under which it should stop
   working. Each names a measurable proxy from :data:`~alpha_research.signals.regimes.REGIMES`
   or says why it cannot be measured; the adversarial review checks the proxies against
   the data (``python -m alpha_research.signals failtest``).

The thesis is written once on the IDEAS card (a ``**Thesis.**`` block) and carried as a
``thesis:`` block in ``signal.yaml``, ``condition.yaml`` and the pool ``manifest.yaml``.
It is prose about the economics, not the computation: it is never part of a spec hash,
so stating or sharpening it is not a new trial. The research-pack report shows it first.

Committed specs must carry one (``scripts/check_strategy_thesis.py``, pre-commit), and
the commands that run a new trial refuse a spec without one (:func:`require_thesis`).
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from alpha_research.signals.regimes import REGIMES

EARNS_LABELS = {
    "mispricing": "Mispricing",
    "risk_premium": "Risk premium",
    "both": "Risk premium and mispricing",
}
_MIN_WORDS = 8


def _words(v: str, what: str) -> str:
    v = " ".join(str(v).split())
    if len(v.split()) < _MIN_WORDS:
        raise ValueError(f"{what} needs a real sentence ({_MIN_WORDS}+ words)")
    return v


class Earns(BaseModel):
    """What money the signal makes."""

    source: Literal["mispricing", "risk_premium", "both"]
    # mispricing: who misprices which exposure (over- or under-priced), and why it
    # persists; risk_premium: which risk the holder bears and who pays to offload it.
    detail: str

    @field_validator("detail")
    @classmethod
    def _detail(cls, v: str) -> str:
        return _words(v, "earns.detail")


class FailureCondition(BaseModel):
    """One condition under which the signal should stop working."""

    when: str
    proxy: Optional[str] = None  # a REGIMES name the fail test can split on
    unmeasured: Optional[str] = None  # why no proxy measures it (if proxy is absent)

    @field_validator("when")
    @classmethod
    def _when(cls, v: str) -> str:
        return " ".join(str(v).split())

    @model_validator(mode="after")
    def _one_of(self) -> "FailureCondition":
        if (self.proxy is None) == (self.unmeasured is None):
            raise ValueError(
                "each fails_when entry names a proxy or says why it is unmeasured "
                "(exactly one of proxy / unmeasured)"
            )
        if self.proxy is not None and self.proxy not in REGIMES:
            raise ValueError(
                f"unknown proxy '{self.proxy}'; known: {sorted(REGIMES)} "
                "(add one to alpha_research/signals/regimes.py first)"
            )
        return self


class Thesis(BaseModel):
    rationale: str
    earns: Earns
    fails_when: List[FailureCondition] = Field(min_length=1)

    @field_validator("rationale")
    @classmethod
    def _rationale(cls, v: str) -> str:
        return _words(v, "rationale")

    @property
    def proxies(self) -> List[str]:
        return [f.proxy for f in self.fails_when if f.proxy]


THESIS_TAG = "<!-- thesis: {} -->"
THESIS_TAG_RE = re.compile(r"<!-- thesis: (\w+) -->")


def thesis_digest(thesis: Optional[Thesis]) -> Optional[str]:
    """A short digest of the thesis text, written into each report and fail test.

    ``research_pack check`` compares it with the spec's current thesis, so a report or a
    fail test built before the thesis was written or sharpened is caught. It is not
    part of any spec hash.
    """
    if thesis is None:
        return None
    blob = json.dumps(
        thesis.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(blob.encode()).hexdigest()[:12]


class ThesisMissing(ValueError):
    pass


def require_thesis(spec: Any, path: str | Path = "") -> Thesis:
    """The spec's thesis, or :class:`ThesisMissing` (DX16: no new trial without one)."""
    thesis = getattr(spec, "thesis", None)
    if thesis is None:
        raise ThesisMissing(
            f"{path or 'this spec'} has no thesis block (DX16): state the economic "
            "rationale, what it earns (mispricing / risk_premium / both) and when it "
            "fails before running a trial — see docs/guides/strategy_thesis.md"
        )
    return thesis


def thesis_markdown(thesis: Optional[Thesis], *, failtest: Optional[str] = None) -> str:
    """The report's Thesis section body (empty-state text when there is none)."""
    if thesis is None:
        return "_No thesis recorded (written before DX16)._"
    fails = []
    for f in thesis.fails_when:
        how = f"proxy `{f.proxy}`" if f.proxy else f"not measured: {f.unmeasured}"
        fails.append(f"- {f.when} — {how}")
    lines = [
        f"**Economic rationale.** {thesis.rationale}",
        "",
        f"**What it earns — {EARNS_LABELS[thesis.earns.source]}.** {thesis.earns.detail}",
        "",
        "**When it fails.**",
        "",
        *fails,
    ]
    if failtest:
        lines += ["", f"Checked against the data: [{Path(failtest).name}]({failtest})."]
    return "\n".join(lines)


__all__ = [
    "EARNS_LABELS",
    "THESIS_TAG",
    "THESIS_TAG_RE",
    "Earns",
    "FailureCondition",
    "Thesis",
    "ThesisMissing",
    "require_thesis",
    "thesis_digest",
    "thesis_markdown",
]
