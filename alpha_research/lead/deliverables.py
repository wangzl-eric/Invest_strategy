"""What a researcher hands over, level by level, and the checks the lead runs before a merge.

Owner decision DX54 (2026-12-01, the research team of DX53). A card climbs five levels; each
level ends in a fixed deliverable, and the lead only names the next level:

    card → eda → spec → screen → proposal

* ``card``     — the IDEAS card: thesis (DX16), written prior with its source, ``lead power`` at
  the card's breadth (below the pre-trial line it says what could raise it), live-source status, no repeat, the
  card listed in its theme record, the EDA plan committed before any data run (DX42), and at most
  :data:`OPEN_CARD_CAP` cards of the theme without an EDA conclusion.
* ``eda``      — the EDA conclusion: the EDA gate green, ``eda.md`` section 8 with one
  recommendation (spec / conditioner / narrow / close), its reason and date; the lead writes
  the decision at the next shift.
* ``spec``     — a spec ready to screen: the lead's decision allows it, thesis and rule set
  declared, ``prior.json``, a ``clear`` pre-check for the spec as it is.
* ``screen``   — the recorded verdict: ledger row, research pack green, fail test, the card's
  ``*screen:*`` line and status.
* ``proposal`` — after a PASS: the adversarial review's ``proposal.md`` with go / no-go.

An ML backtest pack (``backtest``, G51): a study's deliverable folder of saved outputs in the schema
``ml_deliverable/1`` and the page the shared builder made from it (DX69 pack or DX79 results page).

The theme's final deliverables (``final``): the close memo (结题书) when the theme stops, and
the research-process share report (研究过程分享报告), refreshed with every final deliverable (a
proposal or the close memo). Both live in ``alpha_research/research/themes/<theme>/`` beside
``theme.yaml``.

The checks are mechanical: a file, a line, a field, a ledger row. Judging the content stays
the lead's and the reviewer's.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from alpha_research.lead.plan import POWERED_MIN
from knowledge.shared.eda.gate import card_block, eda_required
from knowledge.shared.eda.gate import gate as eda_gate

REPO = Path(__file__).resolve().parents[2]

LEVELS = ("card", "eda", "spec", "screen", "proposal")
RECOMMENDATIONS = ("spec", "conditioner", "narrow", "close")
#: First card a researcher wrote (DX53 hired the team on 2026-12-01; IDEA-064 is its first).
TEAM_FROM = 64
#: Cards of one theme that may wait for an EDA conclusion at the same time (DX54).
OPEN_CARD_CAP = 2
#: EDA conclusions a researcher hands over each week, at least (DX54).
WEEKLY_EDA_FLOOR = 1
MIN_FIGURES = 3
CLOSE_SECTIONS = (
    "Question and thesis",
    "Cards",
    "What the data said",
    "What is kept",
    "Next",
)
SHARE_SECTIONS = ("问题", "走过的路", "关键图", "学到了什么", "下一步")
#: Card statuses past the EDA (the card no longer waits for one).
_PAST_EDA = (
    "screened-pass",
    "screened-fail",
    "proposal",
    "formal-review",
    "pooled",
    "graveyard",
)
REASON_PLACEHOLDER = "which links of the chain the data supported or refuted"


@dataclass(frozen=True)
class Paths:
    repo: Path = REPO

    @property
    def ideas(self) -> Path:
        return self.repo / "knowledge" / "reports" / "IDEAS.md"

    @property
    def studies(self) -> Path:
        return self.repo / "knowledge" / "studies"

    @property
    def themes(self) -> Path:
        return self.repo / "alpha_research" / "research" / "themes"

    @property
    def strategies(self) -> Path:
        return self.repo / "alpha_research" / "research" / "strategies"

    @property
    def spec_dirs(self) -> tuple:
        base = self.repo / "alpha_research" / "research"
        return (base / "signals", base / "conditions")


@dataclass
class Item:
    name: str
    ok: bool
    detail: str


@dataclass
class Report:
    level: str
    subject: str
    items: List[Item] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return all(i.ok for i in self.items)

    def add(self, name: str, ok: bool, detail: str) -> None:
        self.items.append(Item(name, bool(ok), detail))

    def as_dict(self) -> Dict[str, Any]:
        return {
            "level": self.level,
            "subject": self.subject,
            "ok": self.ok,
            "items": [vars(i) for i in self.items],
        }

    def lines(self) -> List[str]:
        head = f"{'OK' if self.ok else 'MISSING'}: {self.subject} at level {self.level}"
        return [head] + [
            f"  {'ok     ' if i.ok else 'missing'}  {i.name}: {i.detail}"
            for i in self.items
        ]


# ---------------------------------------------------------------------------
# Reading cards, EDA folders, specs, proposals and theme records
# ---------------------------------------------------------------------------

_STATUS = re.compile(r"\*\*status: ([a-z-]+)\*\*")
_CARD_LINE = re.compile(
    r"^\*card:\* tradable via .+ · evidence .+ · family .+ · data .+ · role .+$", re.M
)
_POWER = re.compile(r"lead power.{0,600}?→\s*\*\*(\d*\.\d+)\*\*", re.S | re.I)
_EDA_FOLDER = re.compile(
    r"^\*eda:\*.*?\.\./studies/([0-9]{4}-[0-9]{2}-[0-9]{2}_[A-Za-z0-9_.-]+)/", re.M
)
_EDA_RECOMMENDS = re.compile(
    r"^\*eda:\*.*recommend\w*:?\s*\**`?(spec|conditioner|narrow|close)\b", re.M | re.I
)
_CONCLUSION = re.compile(r"^## 8\. Conclusion[ \t]*\n(.*?)(?=^## |\Z)", re.S | re.M)
_RECOMMENDATION = re.compile(
    r"recommendation:\s*\**\s*(no-go|go)\b", re.I
)  # proposal.md
_FIGURE = re.compile(r"!\[[^\]]*\]\(([^)\s]+)\)")


def card_status(block: str) -> str:
    m = _STATUS.search(block)
    return m.group(1) if m else ""


def card_number(card: str) -> int:
    return int(card.split("-")[1])


def eda_folder(block: str, paths: Paths) -> Optional[Path]:
    m = _EDA_FOLDER.search(block)
    return paths.studies / m.group(1) if m else None


def _field(body: str, name: str) -> str:
    m = re.search(rf"^{name}:[ \t]*(.*)$", body, re.M)
    return m.group(1).strip() if m else ""


def _word(value: str) -> str:
    """The value of a one-word field, or '' when it is not exactly one word."""
    v = value.strip().strip("*`").strip().lower()
    return v if re.fullmatch(r"[a-z-]+", v) else ""


def conclusion(md_text: str) -> Optional[Dict[str, str]]:
    """Section 8 of ``eda.md``: recommendation, reason, date and the lead's decision."""
    m = _CONCLUSION.search(md_text)
    if not m:
        return None
    body = m.group(1)
    decision = _field(body, "Lead decision")
    return {
        "recommendation": _word(_field(body, "Recommendation")),
        "reason": _field(body, "Reason"),
        "concluded": _field(body, "Concluded"),
        "lead_decision": _word(decision.split("(")[0]) if decision else "",
    }


def card_conclusion(block: str, paths: Paths) -> Optional[Dict[str, str]]:
    folder = eda_folder(block, paths)
    md = folder / "eda.md" if folder else None
    if md is None or not md.exists():
        return None
    found = conclusion(md.read_text())
    return found if found and found["recommendation"] in RECOMMENDATIONS else None


def _date(value: str) -> Optional[date]:
    try:
        return date.fromisoformat(value.strip()[:10])
    except ValueError:
        return None


def card_specs(card: str, paths: Paths) -> List[Path]:
    """Every ``signal.yaml`` / ``condition.yaml`` whose ``idea_ids`` name the card."""
    out = []
    for base in paths.spec_dirs:
        for p in sorted(base.glob("*/*.yaml")):
            if p.name not in ("signal.yaml", "condition.yaml"):
                continue
            raw = yaml.safe_load(p.read_text()) or {}
            if card in (raw.get("idea_ids") or []):
                out.append(p)
    return out


def find_proposal(card: str, paths: Paths) -> Optional[Path]:
    """The latest ``proposal.md`` whose header (first 15 lines) names the card."""
    hits = [
        p
        for p in sorted(paths.strategies.glob("*/proposal.md"))
        if re.search(
            rf"\b{re.escape(card)}\b", "\n".join(p.read_text().splitlines()[:15])
        )
    ]
    return hits[-1] if hits else None


def proposal_recommendation(path: Path) -> str:
    m = _RECOMMENDATION.search(path.read_text())
    return m.group(1).upper() if m else ""


def load_theme(path: Path) -> Dict[str, Any]:
    meta = yaml.safe_load(path.read_text()) or {}
    meta["cards"] = list(meta.get("cards") or [])
    return meta


def themes(paths: Paths) -> Dict[str, Dict[str, Any]]:
    return {
        p.parent.name: load_theme(p) for p in sorted(paths.themes.glob("*/theme.yaml"))
    }


def theme_of(card: str, paths: Paths) -> Optional[str]:
    for name, meta in themes(paths).items():
        if card in meta["cards"]:
            return name
    return None


def open_cards(cards: List[str], paths: Paths) -> List[str]:
    """Cards that still wait for an EDA conclusion (closed or screened cards do not)."""
    out = []
    for c in cards:
        try:
            block = card_block(c, paths.ideas)
        except KeyError:
            continue
        if not eda_required(c, block) or card_status(block) in _PAST_EDA:
            continue
        if "closed at triage" in block.lower():
            continue
        if card_conclusion(block, paths) is None:
            out.append(c)
    return out


def _committed(path: Path, repo: Path = REPO) -> bool:
    r = subprocess.run(
        ["git", "log", "-1", "--format=%H", "--", str(path)],
        cwd=repo,
        capture_output=True,
        text=True,
    )
    return r.returncode == 0 and bool(r.stdout.strip())


def _integrity(paths: Paths) -> Item:
    r = subprocess.run(
        [
            sys.executable,
            str(paths.repo / "scripts" / "check_ideas_integrity.py"),
            "--ideas",
            str(paths.ideas),
        ],
        cwd=paths.repo,
        capture_output=True,
        text=True,
    )
    tail = (r.stdout + r.stderr).strip().splitlines()[-1:] or [""]
    return Item("IDEAS integrity", r.returncode == 0, tail[0][:200])


def _ledger(ledger):
    if ledger is not None:
        return ledger
    from alpha_research.signals.ledger import SignalLedger

    return SignalLedger()


# ---------------------------------------------------------------------------
# The five levels
# ---------------------------------------------------------------------------


def check_card(card: str, paths: Paths = Paths(), ledger=None) -> Report:
    rep = Report("card", card)
    try:
        block = card_block(card, paths.ideas)
    except KeyError:
        rep.add("card", False, f"{card} is not in IDEAS.md")
        return rep
    rep.add("card", True, f"{card} in IDEAS.md, status {card_status(block) or '?'}")
    it = _integrity(paths)
    rep.add(it.name, it.ok, it.detail)
    rep.add(
        "card line",
        _CARD_LINE.search(block),
        "*card:* names tradable via, evidence, family, data and role",
    )
    rep.add(
        "written prior",
        "Written prior" in block and "*Expected effect:*" in block,
        "a 'Written prior (DX23)' with '*Expected effect:*' and its source, before any look",
    )
    m = _POWER.search(block)
    if not m:
        rep.add("lead power", False, "no 'lead power … → **0.xx**' on the card")
    else:
        p = float(m.group(1))
        low = p < POWERED_MIN
        raised = re.search(r"could raise", block, re.I)
        rep.add(
            "lead power",
            not low or raised,
            f"{p:.3f}"
            + (
                f" (below {POWERED_MIN:.2f}: the card says what could raise it)"
                if low and raised
                else (
                    f" is below {POWERED_MIN:.2f} and the card does not say what could raise it"
                    if low
                    else ""
                )
            ),
        )
    rep.add(
        "live source",
        re.search(r"live[- ]source|\bfrozen\b", block, re.I),
        "the live-source status of each input (the free source after the lake ends, or frozen)",
    )
    rep.add(
        "no repeat",
        re.search(r"not a repeat|no repeat", block, re.I),
        "a 'Not a repeat:' line against VERDICTS, closed cards and the signal ledger",
    )
    theme = theme_of(card, paths)
    if card_number(card) >= TEAM_FROM:
        rep.add(
            "theme",
            theme,
            f"listed in themes/{theme}/theme.yaml"
            if theme
            else "the card is in no theme.yaml (alpha_research/research/themes/)",
        )
    if eda_required(card, block):
        folder = eda_folder(block, paths)
        plan = folder / "eda_plan.md" if folder else None
        ok = plan is not None and plan.exists() and _committed(plan, paths.repo)
        rep.add(
            "EDA plan",
            ok,
            f"{plan.relative_to(paths.repo)} committed before any data run"
            if ok
            else "an *eda:* line linking the EDA folder, with eda_plan.md committed (DX42)",
        )
    if theme:
        waiting = open_cards(themes(paths)[theme]["cards"], paths)
        rep.add(
            "open-card cap",
            len(waiting) <= OPEN_CARD_CAP,
            f"{len(waiting)} card(s) of {theme} wait for an EDA conclusion "
            f"(cap {OPEN_CARD_CAP}): {', '.join(waiting) or 'none'}",
        )
    return rep


def check_eda(card: str, paths: Paths = Paths(), ledger=None) -> Report:
    rep = Report("eda", card)
    try:
        block = card_block(card, paths.ideas)
    except KeyError:
        rep.add("card", False, f"{card} is not in IDEAS.md")
        return rep
    try:
        g = eda_gate(card, ledger=ledger, ideas=paths.ideas)
        holds = [f["detail"] for f in g["findings"] if f["result"] == "hold"]
        rep.add(
            "EDA gate",
            g["status"] == "ok",
            "; ".join(holds) or "python -m knowledge.shared.eda check: ok",
        )
    except Exception as exc:  # noqa: BLE001 — reported, not raised
        rep.add("EDA gate", False, f"could not run ({type(exc).__name__}: {exc})")
    folder = eda_folder(block, paths)
    md = folder / "eda.md" if folder else None
    found = conclusion(md.read_text()) if md and md.exists() else None
    if found is None:
        rep.add("conclusion", False, "eda.md has no '## 8. Conclusion' section")
    else:
        rec = found["recommendation"]
        rep.add(
            "recommendation",
            rec in RECOMMENDATIONS,
            f"Recommendation: {rec}"
            if rec in RECOMMENDATIONS
            else f"'Recommendation:' must be exactly one of {', '.join(RECOMMENDATIONS)}",
        )
        reason = found["reason"]
        rep.add(
            "reason",
            len(reason) >= 40 and REASON_PLACEHOLDER not in reason,
            "the links supported or refuted, and why that leads here"
            if len(reason) >= 40
            else "'Reason:' is missing or shorter than one sentence",
        )
        rep.add(
            "date",
            _date(found["concluded"]) is not None,
            f"Concluded: {found['concluded'] or '-'}",
        )
    sy = folder / "study.yaml" if folder else None
    meta = yaml.safe_load(sy.read_text()) if sy and sy.exists() else {}
    meta = meta or {}
    rep.add(
        "study record",
        meta.get("status") == "complete"
        and bool(meta.get("verdict"))
        and bool(meta.get("next_step")),
        "study.yaml: status complete, verdict and next_step written",
    )
    rep.add(
        "card line",
        _EDA_RECOMMENDS.search(block),
        "the card's *eda:* line states the recommendation",
    )
    return rep


def _lead_allows(card: str, spec_path: Path, paths: Paths) -> Item:
    block = card_block(card, paths.ideas)
    if not eda_required(card, block):
        return Item("lead decision", True, f"{card} needs no EDA (DX42)")
    found = card_conclusion(block, paths)
    decision = found["lead_decision"] if found else ""
    if decision not in ("spec", "conditioner", "narrow"):
        return Item(
            "lead decision",
            False,
            f"eda.md 'Lead decision:' is '{decision or 'pending'}'; a spec needs "
            "spec, conditioner or narrow",
        )
    if decision == "conditioner" and spec_path.name != "condition.yaml":
        return Item(
            "lead decision", False, "the lead decided conditioner: a condition.yaml"
        )
    return Item("lead decision", True, f"the lead decided {decision}")


def check_spec(
    card: str, spec_path: Path, paths: Paths = Paths(), ledger=None
) -> Report:
    from alpha_research.lead.prior import parse_prior, prior_path
    from alpha_research.signals.precheck import PrecheckError, load_spec, require_clear

    spec_path = Path(spec_path)
    rep = Report("spec", f"{card} {spec_path.parent.name}")
    if not spec_path.exists():
        rep.add("spec", False, f"{spec_path} does not exist")
        return rep
    raw = yaml.safe_load(spec_path.read_text()) or {}
    rep.add(
        "card link",
        card in (raw.get("idea_ids") or []),
        f"idea_ids {raw.get('idea_ids') or []}",
    )
    rep.add("thesis", bool(raw.get("thesis")), "thesis: in the spec (DX16)")
    rep.add(
        "rule set",
        raw.get("gate_rules") is not None or "condition_id" in raw,
        f"gate_rules: {raw.get('gate_rules')}",
    )
    try:
        rep.items.append(_lead_allows(card, spec_path, paths))
    except KeyError:
        rep.add("lead decision", False, f"{card} is not in IDEAS.md")
    try:
        g = eda_gate(card, spec_path=spec_path, ledger=ledger, ideas=paths.ideas)
        holds = [f["detail"] for f in g["findings"] if f["result"] == "hold"]
        rep.add("EDA gate", g["status"] == "ok", "; ".join(holds) or "ok with the spec")
    except Exception as exc:  # noqa: BLE001
        rep.add("EDA gate", False, f"could not run ({type(exc).__name__}: {exc})")
    pp = prior_path(spec_path)
    try:
        parse_prior(json.loads(pp.read_text()))
        rep.add("prior", True, f"{pp.name} beside the spec")
    except Exception as exc:  # noqa: BLE001
        rep.add("prior", False, f"{pp.name}: {type(exc).__name__}: {exc}"[:200])
    try:
        pc = require_clear(load_spec(spec_path), spec_path=spec_path)
        rep.add(
            "pre-check", True, f"clear for spec {pc.spec_hash[:12]} ({pc.checked_at})"
        )
    except PrecheckError as exc:
        rep.add("pre-check", False, str(exc)[:240])
    except Exception as exc:  # noqa: BLE001
        rep.add("pre-check", False, f"{type(exc).__name__}: {exc}"[:240])
    return rep


def check_screen(
    card: str, spec_path: Path, paths: Paths = Paths(), ledger=None
) -> Report:
    from alpha_research.research_pack.build import check_any
    from alpha_research.signals.precheck import load_spec

    spec_path = Path(spec_path)
    rep = Report("screen", f"{card} {spec_path.parent.name}")
    spec = load_spec(spec_path)
    spec_id = getattr(spec, "condition_id", None) or spec.signal_id
    try:
        row = _ledger(ledger).latest(spec.spec_hash())
    except Exception as exc:  # noqa: BLE001
        rep.add(
            "ledger",
            False,
            f"the signal ledger could not be read ({type(exc).__name__})",
        )
        return rep
    verdict = (row or {}).get("verdict", "")
    rep.add(
        "ledger",
        verdict in ("PASS", "FAIL"),
        f"row {row['id']} {verdict}" if row else "no recorded verdict for this spec",
    )
    try:
        pack = check_any(spec_path, ledger=ledger)
        rep.add(
            "research pack",
            pack.get("ok"),
            "; ".join(pack.get("problems") or []) or "research_pack check: ok",
        )
    except Exception as exc:  # noqa: BLE001
        rep.add("research pack", False, f"{type(exc).__name__}: {exc}"[:240])
    rep.add(
        "fail test",
        (spec_path.parent / "failtest.json").exists(),
        "failtest.json beside the spec",
    )
    try:
        block = card_block(card, paths.ideas)
    except KeyError:
        rep.add("card", False, f"{card} is not in IDEAS.md")
        return rep
    line = re.search(
        rf"^\*screen:\*.*\b{re.escape(spec_id)}\b.*$", block, re.M
    ) or re.search(rf"^\*screen:\*.*{re.escape(spec_id)}.*$", block, re.M)
    rep.add(
        "card screen line",
        line and verdict and verdict in line.group(0),
        f"*screen:* line names {spec_id} and {verdict or 'the verdict'}",
    )
    status = card_status(block)
    rep.add(
        "card status",
        status in _PAST_EDA,
        f"status {status or '?'} (screened-pass / screened-fail or later)",
    )
    return rep


def check_proposal(card: str, paths: Paths = Paths(), ledger=None) -> Report:
    from alpha_research.signals.precheck import load_spec

    rep = Report("proposal", card)
    passes = []
    try:
        lg = _ledger(ledger)
        for s in card_specs(card, paths):
            row = lg.latest(load_spec(s).spec_hash())
            if row and row.get("verdict") == "PASS":
                passes.append(f"{s.parent.name} (row {row['id']})")
    except Exception as exc:  # noqa: BLE001
        rep.add(
            "pass", False, f"the signal ledger could not be read ({type(exc).__name__})"
        )
        return rep
    rep.add(
        "pass", passes, ", ".join(passes) or f"no recorded PASS among {card}'s specs"
    )
    path = find_proposal(card, paths)
    if path is None:
        rep.add("proposal", False, f"no strategies/<name>/proposal.md names {card}")
        return rep
    rel = path.relative_to(paths.repo)
    head = path.read_text().splitlines()[:1]
    rep.add(
        "dated header",
        head and re.match(r"^# \d{4}-\d{2}-\d{2}:", head[0]),
        f"{rel}: '# YYYY-MM-DD: …' first line",
    )
    rec = proposal_recommendation(path)
    rep.add("recommendation", rec in ("GO", "NO-GO"), f"{rel}: {rec or 'none'}")
    status = card_status(card_block(card, paths.ideas))
    want = (
        ("proposal", "formal-review", "pooled")
        if rec == "GO"
        else ("screened-pass", "graveyard")
    )
    rep.add(
        "card status",
        status in want,
        f"status {status or '?'} (after {rec or '?'}: {' / '.join(want)})",
    )
    return rep


# ---------------------------------------------------------------------------
# The theme's final deliverables
# ---------------------------------------------------------------------------


def _sections(text: str, names) -> List[str]:
    return [n for n in names if not re.search(rf"^##\s*{re.escape(n)}", text, re.M)]


def check_final(theme: str, paths: Paths = Paths(), ledger=None) -> Report:
    rep = Report("final", theme)
    folder = paths.themes / theme
    ty = folder / "theme.yaml"
    if not ty.exists():
        rep.add("theme record", False, f"{ty.relative_to(paths.repo)} does not exist")
        return rep
    meta = load_theme(ty)
    cards = meta["cards"]
    missing = []
    for c in cards:
        try:
            card_block(c, paths.ideas)
        except KeyError:
            missing.append(c)
    outcome = meta.get("outcome")
    # A theme can stop at its triage or EDA before any card is written (PP-133): closed with no card is a
    # complete record, and the close memo says why. A proposal still needs the card it proposes.
    closed_before_a_card = not cards and outcome == "closed"
    rep.add(
        "theme record",
        bool(cards or closed_before_a_card) and not missing,
        f"{len(cards)} card(s)"
        + ("; closed before any card" if closed_before_a_card else "")
        + (f"; not in IDEAS.md: {', '.join(missing)}" if missing else ""),
    )
    rep.add(
        "outcome",
        outcome in ("proposal", "closed"),
        f"outcome: {outcome} (proposal or closed)",
    )
    if outcome == "closed":
        memo = folder / "close_memo.md"
        if not memo.exists():
            rep.add("close memo", False, f"{theme}/close_memo.md (结题书) does not exist")
        else:
            text = memo.read_text()
            gaps = _sections(text, CLOSE_SECTIONS)
            absent = [c for c in cards if c not in text]
            rep.add(
                "close memo",
                not gaps and not absent and meta.get("status") == "closed",
                "sections, every card, status closed"
                + (f"; missing sections: {', '.join(gaps)}" if gaps else "")
                + (f"; cards not named: {', '.join(absent)}" if absent else "")
                + (
                    ""
                    if meta.get("status") == "closed"
                    else "; theme.yaml status is not closed"
                ),
            )
    if outcome == "proposal":
        goes = [
            c
            for c in cards
            if (p := find_proposal(c, paths)) and proposal_recommendation(p) == "GO"
        ]
        rep.add(
            "proposal",
            goes,
            f"GO proposal for {', '.join(goes)}"
            if goes
            else "no GO proposal for a theme card",
        )
    share = folder / "share_report.md"
    if not share.exists():
        rep.add(
            "share report", False, f"{theme}/share_report.md (研究过程分享报告) does not exist"
        )
        return rep
    text = share.read_text()
    gaps = _sections(text, SHARE_SECTIONS)
    absent = [c for c in cards if c not in text]
    figures = _FIGURE.findall(text)
    broken = [f for f in figures if not (folder / f).exists()]
    rep.add(
        "share report",
        not gaps and not absent,
        "sections and every card"
        + (f"; missing sections: {', '.join(gaps)}" if gaps else "")
        + (f"; cards not named: {', '.join(absent)}" if absent else ""),
    )
    rep.add(
        "figures",
        len(figures) >= MIN_FIGURES and not broken,
        f"{len(figures)} figure(s), at least {MIN_FIGURES}, each a file in the repo"
        + (f"; missing files: {', '.join(broken)}" if broken else ""),
    )
    return rep


# ---------------------------------------------------------------------------
# An ML backtest pack: the DX69 pack or the DX79 results page (G51 shared builder)
# ---------------------------------------------------------------------------

BACKTEST_LABEL = "回测，不是持仓，不是建议"
_NETWORK = re.compile(
    r"<script[^>]+src=|<link[^>]+href=[\"']?https?:|@import|<iframe", re.I
)


def _first_commit(path: Path, repo: Path) -> Optional[int]:
    r = subprocess.run(
        ["git", "log", "--diff-filter=A", "--format=%ct", "--", str(path)],
        cwd=repo,
        capture_output=True,
        text=True,
    )
    stamps = [int(s) for s in r.stdout.split()] if r.returncode == 0 else []
    return min(stamps) if stamps else None


def check_backtest(folder: Path, paths: Paths = Paths()) -> Report:
    """A deliverable folder of saved outputs and the page the shared builder made from it.

    Large inputs may live outside git (G51b): ``inputs_manifest.json`` in the folder lists them with their sha256.
    With every large input on this machine the whole folder is reloaded and checked, as ``validate`` does. Without
    some of them, ``deliverable.json``, each ``run.json`` and ``events.json`` are checked, the other files in git
    count only through the page's input hash, and the manifest's hash stands in for each large input that is not
    here. The items "saved outputs" and "large inputs" say which of the two the check did.
    """
    from alpha_research.backtests.reporting.ml_deliverable import (
        MAX_KB,
        SCHEMA,
        load_deliverable,
    )
    from alpha_research.backtests.reporting.ml_deliverable.page import (
        check_page,
        page_panels,
    )
    from alpha_research.backtests.reporting.ml_deliverable.schema import (
        compare_basis,
        load_events,
        read_config,
        run_has,
        run_metas,
        verify_inputs,
    )

    folder = Path(folder)
    if not folder.is_absolute():
        folder = paths.repo / folder
    rep = Report("backtest", str(folder))
    if not (folder / "deliverable.json").exists():
        # G51e: G49's and G50's pages of 2026-12-04, made before the builder, carry an added source mark and are
        # accepted by name (legacy.OLD_PAGES); any other folder without deliverable.json fails below, as before
        from alpha_research.backtests.reporting.ml_deliverable.legacy import (
            check_old_page,
            old_pages_in,
        )

        listed = old_pages_in(folder, paths.repo)
        for rel in listed:
            for item, ok, detail in check_old_page(rel, paths.repo):
                rep.add(f"{item} (G51e, {Path(rel).name})", ok, detail)
        if listed:
            return rep
    try:
        inputs = verify_inputs(folder)
        if inputs.full:
            dlv = load_deliverable(folder)
            cfg, kind, runs = dlv.config, dlv.kind, [r.run_id for r in dlv.runs]
            compare = dlv.compare is not None
            controls = any(r.controls is not None for r in dlv.runs)
            scope = "every file read and checked"
        else:
            cfg = read_config(folder)
            metas = run_metas(folder, cfg)
            load_events(folder / cfg.get("events", "events.json"))
            kind, runs = cfg["kind"], [str(m["run_id"]) for m in metas.values()]
            compare = (folder / cfg.get("compare", "compare.csv")).exists()
            if compare:
                compare_basis(folder / "deliverable.json", cfg)
            controls = any(
                run_has(folder, n, m, "controls", "controls.csv", inputs.keys)
                for n, m in metas.items()
            )
            scope = (
                "deliverable.json, run.json and events.json checked; the other files in git count through the "
                f"page's input hash ('page up to date'); the {len(inputs.missing)} large inputs not on this machine "
                "were not read (see 'large inputs')"
            )
    except Exception as exc:  # noqa: BLE001 — the schema's own message names the rule
        rep.add("saved outputs", False, f"{type(exc).__name__}: {exc}")
        return rep
    rep.add(
        "saved outputs",
        True,
        f"{SCHEMA}, kind {kind}, {cfg['data_source']}, runs {', '.join(runs)}; {scope}",
    )
    where = ", ".join(inputs.dirs)
    if not inputs.dirs:
        rep.add("large inputs", True, "none kept outside git")
    elif not inputs.ok:
        rep.add(
            "large inputs",
            False,
            "; ".join(
                [f"differs from inputs_manifest.json: {k}" for k in inputs.differ]
                + [
                    f"not in inputs_manifest.json (rebuild the page): {k}"
                    for k in inputs.unlisted
                ]
            ),
        )
    elif inputs.full:
        rep.add(
            "large inputs",
            True,
            f"checked against the full files: all {inputs.listed} large inputs ({where}) are on this "
            "machine and match inputs_manifest.json",
        )
    else:
        here = inputs.listed - len(inputs.missing)
        rep.add(
            "large inputs",
            True,
            f"checked against the manifest only: {len(inputs.missing)} of {inputs.listed} large inputs "
            f"({where}) are not on this machine, so their sha256 in inputs_manifest.json stands in"
            + (f"; the {here} that are here match it" if here else ""),
        )
    page = folder / "deliverable.html"
    if not page.exists():
        rep.add(
            "page",
            False,
            "deliverable.html does not exist (build it with the shared builder)",
        )
        return rep
    text = page.read_text(encoding="utf-8")
    meta = re.search(r'<meta name="ml-deliverable" content="([^"]+)"', text)
    parts = meta.group(1).split(";") if meta else []
    rep.add(
        "built by the shared builder",
        len(parts) == 3 and parts[0] == SCHEMA and parts[1] == kind,
        f"stamp {meta.group(1)[:40] if meta else 'missing'}",
    )
    current = len(parts) == 3 and parts[2] == inputs.stamp
    rep.add(
        "page up to date",
        current,
        (
            "built from the saved outputs as they are now"
            + (
                ""
                if inputs.full
                else " (the large inputs not here: as the manifest lists them)"
            )
        )
        if current
        else "saved outputs changed since the page was built: rebuild it",
    )
    size = len(text.encode()) / 1024
    rep.add("size", size <= MAX_KB, f"{size:,.0f} KB (at most {MAX_KB:,})")
    copies = text.count("const PLOTLY=")
    outside = _NETWORK.search(text)
    rep.add(
        "self-contained",
        copies == 1 and not outside,
        f"{copies} copy of plotly.js; "
        + (
            f"loads from outside: {outside.group(0)[:60]}"
            if outside
            else "no script, stylesheet or frame loaded from outside"
        ),
    )
    labelled = BACKTEST_LABEL in text
    rep.add(
        "label",
        labelled,
        f"says '{BACKTEST_LABEL}'" if labelled else f"'{BACKTEST_LABEL}' is missing",
    )
    stamp = re.search(
        r'<script type="application/json" id="build-stamp">(.+?)</script>', text
    )
    panels = json.loads(stamp.group(1)).get("panels", {}) if stamp else {}
    want = page_panels(kind, compare=compare, controls=controls)
    gaps = [p for p in want if not str(panels.get(p, "")).strip()]
    rep.add(
        "intuition (DX85)",
        not gaps,
        "every panel has its plain-words line"
        + (f"; missing: {', '.join(gaps)}" if gaps else ""),
    )
    # where the numbers come from (G51e): the banner, the title, a basis for every section, table and chart, and
    # for a real page the look-log rows it cites
    for item, ok, detail in check_page(text, cfg, folder):
        rep.add(f"{item} (G51e)", ok, detail)
    events = folder / cfg.get("events", "events.json")
    first_events = _first_commit(events, paths.repo)
    first_page = _first_commit(page, paths.repo)
    ok = first_events is not None and (first_page is None or first_events < first_page)
    rep.add(
        "events first (DX69)",
        ok,
        "events.json committed before the page"
        if ok
        else "events.json must be committed, in an earlier commit than the first page",
    )
    return rep


def check(
    level: str,
    *,
    card: Optional[str] = None,
    spec: Optional[Path] = None,
    theme: Optional[str] = None,
    folder: Optional[Path] = None,
    paths: Paths = Paths(),
    ledger=None,
) -> Report:
    if level == "backtest":
        if not folder:
            raise ValueError(
                "--level backtest needs --folder (the study's deliverable folder)"
            )
        return check_backtest(Path(folder), paths)
    if level == "final":
        if not theme:
            raise ValueError("--level final needs --theme")
        return check_final(theme, paths, ledger)
    if not card:
        raise ValueError(f"--level {level} needs a card")
    if level in ("spec", "screen"):
        if not spec:
            raise ValueError(f"--level {level} needs --spec")
        fn = check_spec if level == "spec" else check_screen
        return fn(card, Path(spec), paths, ledger)
    return {"card": check_card, "eda": check_eda, "proposal": check_proposal}[level](
        card, paths, ledger
    )


# ---------------------------------------------------------------------------
# Team view: level reached, the weekly floor and the open-card cap
# ---------------------------------------------------------------------------


def level_reached(card: str, paths: Paths = Paths(), ledger=None) -> str:
    from alpha_research.signals.precheck import load_spec

    try:
        block = card_block(card, paths.ideas)
    except KeyError:
        return "missing"
    if find_proposal(card, paths):
        return "proposal"
    specs = card_specs(card, paths)
    lg = _ledger(ledger)
    for s in specs:
        if lg.latest(load_spec(s).spec_hash()):
            return "screen"
    found = card_conclusion(block, paths)
    if found and found["lead_decision"] == "close":
        return "closed"
    if specs:
        return "spec"
    if found:
        return "eda"
    if card_status(block) == "graveyard" or "closed at triage" in block.lower():
        return "closed"
    return "card"


def team_status(
    paths: Paths = Paths(), ledger=None, today: Optional[date] = None
) -> List[Dict[str, Any]]:
    today = today or date.today()
    monday = today - timedelta(days=today.weekday())
    out = []
    for name, meta in themes(paths).items():
        rows, this_week = [], 0
        for c in meta["cards"]:
            try:
                block = card_block(c, paths.ideas)
            except KeyError:
                rows.append({"card": c, "level": "missing"})
                continue
            found = card_conclusion(block, paths)
            when = _date(found["concluded"]) if found else None
            if when and monday <= when <= today:
                this_week += 1
            rows.append(
                {
                    "card": c,
                    "level": level_reached(c, paths, ledger),
                    "concluded": when.isoformat() if when else "",
                }
            )
        waiting = open_cards(meta["cards"], paths)
        out.append(
            {
                "theme": name,
                "status": meta.get("status", "open"),
                "cards": rows,
                "eda_this_week": this_week,
                "weekly_floor": WEEKLY_EDA_FLOOR,
                "below_floor": meta.get("status", "open") == "open"
                and this_week < WEEKLY_EDA_FLOOR,
                "waiting_for_eda": waiting,
                "over_cap": len(waiting) > OPEN_CARD_CAP,
            }
        )
    return out


__all__ = [
    "BACKTEST_LABEL",
    "LEVELS",
    "OPEN_CARD_CAP",
    "Paths",
    "RECOMMENDATIONS",
    "Report",
    "WEEKLY_EDA_FLOOR",
    "check",
    "check_backtest",
    "conclusion",
    "level_reached",
    "team_status",
]
