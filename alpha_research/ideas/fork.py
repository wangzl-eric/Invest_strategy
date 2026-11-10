"""``ideas fork``: start a linked research problem from a saved stage of a recorded test.

    python -m alpha_research.ideas fork IDEA-049 \\
        --from alpha_research/research/signals/duration_carry_ts_idea049/signal.yaml \\
        --stage 02_features/carry --slug carry-in-the-cross-section-of-tips \\
        --statement "..." --sketch "..." --scores 3 3 4

(WP-2.8 part 3, DX14 item 5.) It writes

* a new IDEAS card (status ``unvalidated``) linked both ways to the parent card, with a
  ``*derived:*`` line: the test, the stage and the run fingerprint it starts from, flagged
  **derived after results**. It keeps the parent's family (so a screen of it enters the same
  BH pass) and its evidence tier is ``novel`` at most;
* ``alpha_research/research/forks/<IDEA>_<slug>/fork.json`` (the lineage) and a starter
  ``notebook.ipynb`` that loads the parent's saved stage and leaves the rest to the owner.

A spec screened from the fork carries ``derived_from`` (``signals.spec``), which enforces the
family and the tier. The card is checked with ``scripts/check_ideas_integrity.py`` before it
is kept; on any failure IDEAS.md is restored.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.paths import repo_root

IDEAS = Path("knowledge/reports/IDEAS.md")
FORKS = Path("alpha_research/research/forks")
MERGES = "\n---\n\n## Merges and independent arrivals"
CARD_RE = re.compile(
    r"^\*card:\* tradable via `(\w+)` · evidence `(\w+)` · family `(\w+)` · data `(\w+)`"
    r" · role `(\w+)`(?: · construction `(\w+)` · style `(\w+)` · asset `(\w+)`)?",
    re.M,
)
ROW_RE = re.compile(r"^\| \[(\d{3})\]\(#idea-\d{3}\) \| .* \| \*\*(\d+)\*\* \|$", re.M)


def _block(text: str, idea_id: str) -> Tuple[int, int]:
    """Span of a card, from its heading to the next card's anchor (or the Merges rule)."""
    head = re.search(rf"^### {re.escape(idea_id)} · ", text, re.M)
    if not head:
        raise ValueError(f"{idea_id} not found in IDEAS.md")
    nxt = re.search(r'^<a id="idea-\d{3}"></a>$', text[head.end() :], re.M)
    end = head.end() + nxt.start() if nxt else text.index(MERGES)
    return head.start(), end


def parent_card(text: str, idea_id: str) -> Dict[str, str]:
    i, j = _block(text, idea_id)
    block = text[i:j]
    card = CARD_RE.search(block)
    kind = re.search(r"^`(\w+)` · \*\*status:", block, re.M)
    if not card or not kind:
        raise ValueError(f"{idea_id} has no well-formed card line")
    via, _, family, _, role, con, sty, ast = card.groups()
    # RF-TAXO-1: a fork inherits its parent's axes; a method parent's `none` cannot carry over
    axes = (con, sty, ast) if con and role != "method" else (None, None, None)
    return {
        "kind": kind.group(1),
        "via": via,
        "family": family,
        "construction": axes[0],
        "style": axes[1],
        "asset": axes[2],
    }


def source_of(spec: Path, run: Optional[str] = None) -> Dict[str, Any]:
    """The recorded test a fork starts from: its id, kind, report and stage store."""
    from alpha_research.research_pack.build import spec_kind
    from alpha_research.research_pack.stages import StageStore

    kind = spec_kind(spec)
    if kind == "screen":
        from alpha_research.signals.spec import load_signal_manifest
        from alpha_research.signals.store import run_dir

        m = load_signal_manifest(spec)
        return {
            "test": m.signal_id,
            "store": StageStore(run_dir(m)),
            "report": spec.parent / "report.md",
        }
    if kind == "condition":
        from alpha_research.research_pack.condition_pack import condition_run_dir
        from alpha_research.signals.condition import load_condition_spec

        c = load_condition_spec(spec)
        return {
            "test": c.condition_id,
            "store": StageStore(condition_run_dir(c)),
            "report": spec.parent / "report.md",
        }
    if not run:
        raise ValueError("forking a formal review needs --run <run_id>")
    from alpha_research.backtests.strategies.manifest import load_manifest
    from alpha_research.research_pack.review_pack import pack_dir, review_run_dir

    sid = load_manifest(spec).strategy_id
    return {
        "test": f"{sid}@{run}",
        "store": StageStore(review_run_dir(run)),
        "report": pack_dir(sid, run) / "report.md",
    }


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(repo_root().resolve()).as_posix()
    except ValueError:  # outside the repo (tests)
        return path.as_posix()


def _card(new_id: str, a: Dict[str, Any]) -> str:
    n = new_id[-3:]
    e, d, t = a["scores"]
    p = a["parent"]
    p_anchor = f"#idea-{p[-3:]}"
    report_link = f"../../{a['report_rel']}"
    nb_link = f"../../{a['fork_rel']}/notebook.ipynb"
    mech = a.get("mechanism") or (
        "To be argued before any screen. A fork starts from a result, so who pays and why it "
        "persists must be written down first."
    )
    return "\n".join(
        [
            f'<a id="idea-{n}"></a>',
            f"### {new_id} · {a['slug']}",
            "",
            f"`{a['kind']}` · **status: unvalidated** · **{e + d + t}/15**",
            f"*source:* fork of [{p}]({p_anchor}): its recorded test [`{a['test']}`]({report_link}), "
            f"stage `{a['stage']}` ([starter notebook]({nb_link}))",
            f"*applies to:* as its parent, [{p}]({p_anchor}).",
            "<!-- edges -->",
            f"*related:* [{p}]({p_anchor}) the parent: this card starts from its recorded "
            f"`{a['test']}` (`{a['stage']}`)",
            f"*card:* tradable via `{a['via']}` · evidence `novel` · family `{a['family']}` · "
            "data `in_lake` · role `alpha`"
            + (
                f" · construction `{a['construction']}` · style `{a['style']}` · asset `{a['asset']}`"
                if a.get("construction")
                else ""
            ),
            f"*sketch:* {a['sketch']}",
            f"*derived:* {a['date']} · from [{p}]({p_anchor}) · `{a['test']}` · stage `{a['stage']}` · "
            f"fingerprint `{a['fingerprint']}` · **derived after results**: counted in family "
            f"`{a['family']}`, evidence never above `novel`",
            "",
            f"**Statement.** {a['statement']}",
            "",
            f"**Mechanism — who pays, why it persists.** {mech}",
            "",
            "| | | |",
            "|---|:--:|---|",
            f"| Economic rationale | **{e}/5** | Scored at the fork, after the parent's results were seen. |",
            f"| Durability | **{d}/5** | Scored at the fork, after the parent's results were seen. |",
            f"| Testability | **{t}/5** | The input is a saved stage of a recorded test; its data is in the lake. |",
            "",
            f"**Evidence so far.** None of its own. Derived after results from [{p}]({p_anchor})'s "
            f"recorded `{a['test']}`, whose sample is therefore in-sample for this idea.",
            "",
            "**To test later.** Pre-register a spec with `derived_from` (family "
            f"`{a['family']}`, evidence `novel`) before any screen; explore in the "
            f"[starter notebook]({nb_link}).",
            "",
        ]
    )


def _insert_row(text: str, row: str, total: int) -> str:
    rows = list(ROW_RE.finditer(text))
    if not rows:
        raise ValueError("IDEAS.md summary table not found")
    after = [m for m in rows if int(m.group(2)) >= total]
    at = after[-1] if after else None
    pos = at.end() + 1 if at else rows[0].start()
    return text[:pos] + row + "\n" + text[pos:]


def _link_parent(text: str, parent: str, new_id: str, test: str) -> str:
    i, j = _block(text, parent)
    block = text[i:j]
    link = f"[{new_id}](#idea-{new_id[-3:]}) a fork of its recorded `{test}`"
    if re.search(r"^\*related:\* ", block, re.M):
        block = re.sub(
            r"^(\*related:\* .*)$", rf"\1 · {link}", block, count=1, flags=re.M
        )
    elif "<!-- edges -->" in block:
        block = block.replace("<!-- edges -->", f"<!-- edges -->\n*related:* {link}", 1)
    else:
        raise ValueError(f"{parent} has no edges block to link the fork from")
    return text[:i] + block + text[j:]


def _starter(new_id: str, a: Dict[str, Any]) -> Any:
    from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

    stage, name = a["stage"].split("/", 1)
    intro = (
        f"# Fork · {new_id} · {a['slug']}\n\n"
        f"Derived **after results** from [{a['parent']}] — the recorded test `{a['test']}` "
        f"(fingerprint `{a['fingerprint']}`), stage `{a['stage']}`.\n\n"
        f"> {a['statement']}\n\n"
        "Rules: the parent's sample is in-sample for this idea. Write the mechanism and the "
        "spec down before any screen; the spec carries `derived_from`, stays in family "
        f"`{a['family']}` (its BH pass counts it) and is `novel` at most."
    )
    setup = (
        "import os, sys, json\nfrom pathlib import Path\n\n"
        "_here = Path.cwd().resolve()\n"
        'ROOT = next(p for p in (_here, *_here.parents) if (p / "CLAUDE.md").exists() and (p / "alpha_research").is_dir())\n'
        "os.chdir(ROOT); sys.path.insert(0, str(ROOT))\n\n"
        "import pandas as pd\n"
        "from alpha_research.ideas.fork import source_of\n\n"
        f'FORK = json.loads(Path("{a["fork_rel"]}/fork.json").read_text())\n'
        'src = source_of(Path(FORK["from"]), FORK.get("run"))\n'
        'store = src["store"]\n'
        'assert store.manifest()["fingerprint"]["id"] == FORK["fingerprint"], "the parent run was rebuilt since the fork"\n'
        f'x = store.get("{stage}", "{name}")\n'
        'print(FORK["test"], FORK["stage"], getattr(x, "shape", type(x)))\n'
    )
    nb = new_notebook(
        cells=[
            new_markdown_cell(intro),
            new_code_cell(setup),
            new_code_cell("x.tail() if hasattr(x, 'tail') else x"),
            new_markdown_cell("## Your research"),
            new_code_cell("%matplotlib inline\n"),
        ]
    )
    nb.metadata["kernelspec"] = {
        "name": "python3",
        "display_name": "Python 3",
        "language": "python",
    }
    nb.metadata["research_fork"] = {
        k: a[k] for k in ("parent", "test", "stage", "fingerprint", "family")
    }
    return nb


def fork(
    parent: str,
    *,
    spec: Path,
    stage: str,
    slug: str,
    statement: str,
    sketch: str,
    scores: List[int],
    mechanism: str = "",
    run: Optional[str] = None,
    on: Optional[str] = None,
    ideas_path: Optional[Path] = None,
    forks_root: Optional[Path] = None,
    check: bool = True,
) -> Dict[str, Any]:
    import nbformat

    root = repo_root()
    ideas = ideas_path or root / IDEAS
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
        raise ValueError("slug: lowercase words joined by '-'")
    if len(scores) != 3 or not all(1 <= s <= 5 for s in scores):
        raise ValueError(
            "scores: three integers 1-5 (economic rationale, durability, testability)"
        )
    if "/" not in stage:
        raise ValueError("stage: <stage>/<name>, e.g. 02_features/carry")
    text = ideas.read_text()
    p = parent_card(text, parent)
    src = source_of(Path(spec), run)
    st, nm = stage.split("/", 1)
    src["store"].entry(st, nm)  # KeyError if the stage does not exist
    ids = [int(x) for x in re.findall(r"^### IDEA-(\d{3}) · ", text, re.M)]
    new_id = f"IDEA-{max(ids) + 1:03d}"
    fork_dir = (
        forks_root or root / FORKS
    ) / f"{new_id.lower()}_{slug.replace('-', '_')}"
    a: Dict[str, Any] = {
        "parent": parent,
        "test": src["test"],
        "stage": stage,
        "fingerprint": src["store"].manifest()["fingerprint"]["id"],
        "family": p["family"],
        "kind": p["kind"],
        "via": p["via"],
        "construction": p["construction"],
        "style": p["style"],
        "asset": p["asset"],
        "slug": slug,
        "statement": statement.strip(),
        "sketch": sketch.strip(),
        "scores": scores,
        "mechanism": mechanism.strip(),
        "date": on or date.today().isoformat(),
        "report_rel": _rel(src["report"]),
        "fork_rel": _rel(fork_dir) if fork_dir.is_absolute() else fork_dir.as_posix(),
    }
    fork_dir.mkdir(parents=True, exist_ok=True)
    (fork_dir / "fork.json").write_text(
        json.dumps(
            {
                "idea": new_id,
                **{
                    k: a[k]
                    for k in (
                        "parent",
                        "test",
                        "stage",
                        "fingerprint",
                        "family",
                        "date",
                    )
                },
                "from": Path(spec).as_posix(),
                "run": run,
                "derived_after_results": True,
                "evidence_tier_max": "novel",
            },
            indent=2,
        )
        + "\n"
    )
    nbformat.write(_starter(new_id, a), fork_dir / "notebook.ipynb")

    total = sum(scores)
    row = f"| [{new_id[-3:]}](#idea-{new_id[-3:]}) | `{p['kind']}` | **{slug}** | {scores[0]} | {scores[1]} | {scores[2]} | **{total}** |"
    new = _insert_row(text, row, total)
    new = _link_parent(new, parent, new_id, src["test"])
    new = new.replace(MERGES, "\n" + _card(new_id, a) + MERGES, 1)
    ideas.write_text(new)
    if check:
        res = subprocess.run(
            [sys.executable, "scripts/check_ideas_integrity.py"],
            cwd=root,
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            ideas.write_text(text)  # restore: never leave a broken pool
            raise RuntimeError(
                "IDEAS integrity check failed, card not added:\n"
                + res.stdout
                + res.stderr
            )
    return {
        "idea": new_id,
        "fork": a["fork_rel"],
        **{k: a[k] for k in ("parent", "test", "stage", "fingerprint", "family")},
    }


__all__ = ["fork", "parent_card", "source_of"]
