"""The EDA walkthrough notebook (G232, owner request 2026-12-22): step through any EDA from its saved outputs.

``python -m knowledge.shared.eda notebook <folder>`` writes ``eda.ipynb``: one section per ``eda.md`` section (its text
as written), and under it cells that load the saved outputs of that step and show them as tables and charts. It is
**read-only**: no cell runs a predictive look, an ``eda_check``, a ``run_*.py`` script or anything that writes the signal
ledger, a trial or the lake (``walkthrough.py`` only reads saved files). The notebook is executed once here, so it opens
with its outputs; in JupyterLab *Run All* redraws it from the same files.

Every saved data file of the folder is in it, whatever subfolder it sits in (G254); ``problems`` names a folder whose
notebook leaves one out. Tables with a vendor's rows follow ``withheld.py``.

A folder whose ``eda.ipynb`` is still the scaffold of ``eda new`` gets the walkthrough in its place. A notebook someone
has worked in is never replaced: the walkthrough goes beside it as ``eda_walkthrough.ipynb``.

**An exploration that computes** (G257, owner 2026-12-22: "it has no EDA in it"). A folder may hold ``explore_cells.py``,
its exploration as a script in cells (``# %%``, ``# %% [markdown]``). Those cells come first in the notebook: they
compute from saved series and the lake, and the reader changes a parameter and runs them again. The saved text and
outputs follow below. Every number in the exploration's text must stand in an output of its section (``loose_numbers``).
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import nbformat as nbf

NAME = "eda.ipynb"
BESIDE = "eda_walkthrough.ipynb"
META = "eda_walkthrough"
SOURCES = ("eda.md", "eda_results.json", "p7_looks.json")
EXPLORE = "explore_cells.py"  # the study's own exploration, cells that compute (G257)
SKIP_FILES = {"study.yaml"}
#: a saved chart line named after the VIX with more points than this is Cboe data in a public file (G248)
MAX_VIX_POINTS = 60
SKIP_FOLDERS = {"deliverable", "notebooks", "__pycache__", ".ipynb_checkpoints"}
DATA_EXT = (".json", ".jsonl", ".csv", ".csv.gz")
MAX_FILES = (
    25  # shown as tables and charts; any file beyond them is named, never dropped
)
_HEADING = re.compile(r"^## (\d+)\. (.+)$", re.M)
_TABLE_MARKS = re.compile(r"<!--\s*/?eda-table[^>]*-->")

READ_ONLY = (
    "**Read-only walkthrough.** Every cell below loads files saved by the EDA run and shows them. No cell re-runs a "
    "predictive look, calls the signal ledger, or writes a trial or the lake. Text in each section is `eda.md` as "
    "written; tables and charts come from the saved outputs named above them."
)
SAVED_BELOW = (
    "# 下面是这项研究当时写下的正文和存下来的结果\n\n"
    "从这里往下只读存下来的文件，不重算，也不记账。正文是 `eda.md` 的原文，每张表、每张图上面写着它来自哪个文件。"
)
SETUP = (
    "import sys, pathlib\n"
    "ROOT = next(p for p in [pathlib.Path.cwd(), *pathlib.Path.cwd().parents] if (p / 'knowledge' / 'shared' / 'eda').is_dir())\n"
    "sys.path.insert(0, str(ROOT))  # so the notebook opens from any clone, with no PYTHONPATH\n"
    "from knowledge.shared.eda import walkthrough as W\n"
    "HERE = W.start()"
)
RERUN = (
    "# To make the numbers again from the data lake (needs the lake; it writes over the saved files, so work in a copy):\n"
    "<commands>"
    "# WARNING: a predictive look (P7) is counted. It is recorded in the signal ledger with a p-value and spends one of "
    "the card's three looks. This notebook never runs one.\n"
)


_MARK = re.compile(r"^# %%[ \t]*(\[markdown\])?[^\n]*$", re.M)


def digest(folder: Path) -> str:
    h = hashlib.sha256()
    for name in SOURCES:
        p = folder / name
        h.update(name.encode())
        h.update(p.read_bytes() if p.exists() else b"-")
    own = folder / EXPLORE
    if own.exists():  # only then, so a notebook without one stays as fresh as it was
        h.update(own.read_bytes())
    return h.hexdigest()[:16]


def explore_cells(folder: Path) -> List[Tuple[str, str]]:
    """``[(kind, text)]`` of the study's own exploration, kind ``md`` or ``code``; [] when the folder has none.

    ``# %%`` starts a code cell, ``# %% [markdown]`` a text cell whose lines begin with ``# ``. What stands before the
    first mark only makes the file run as a script (``ROOT``, ``HERE``) and is no cell: the notebook has its own set-up.
    """
    path = folder / EXPLORE
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    marks = list(_MARK.finditer(text))
    out = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        body = text[m.end() : end].strip()
        if m[1]:
            body = "\n".join(re.sub(r"^# ?", "", x) for x in body.splitlines()).strip()
        if body:
            out.append(("md" if m[1] else "code", body))
    return out


def _prints(folder: Path) -> Dict[str, str]:
    """``{path in the folder: short hash}`` of every saved output that is here."""
    return {
        p.relative_to(folder)
        .as_posix(): hashlib.sha256(p.read_bytes())
        .hexdigest()[:12]
        for p in _data_files(folder)
        if p.exists()
    }


def sections(text: str) -> List[Tuple[str, str, str]]:
    """``[(number, title, body)]`` of the numbered sections of ``eda.md``."""
    marks = list(_HEADING.finditer(text))
    out = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        out.append(
            (m[1], m[2].strip(), _TABLE_MARKS.sub("", text[m.end() : end]).strip())
        )
    return out


def _is_data(rel: Path) -> bool:
    """A saved output, by its path inside the study folder: any data file but the sources and the pages' own inputs."""
    return (
        rel.name.endswith(DATA_EXT)
        and rel.name not in SKIP_FILES
        and not (len(rel.parts) == 1 and rel.name in SOURCES)
        and not SKIP_FOLDERS & set(rel.parts)
        and not rel.parts[0].endswith("_assets")
    )


def _data_files(folder: Path) -> List[Path]:
    """Saved outputs in the folder, whatever subfolder they sit in (``data/``, ``results/``, ...), ``data/`` first."""
    out: List[Path] = [
        p
        for p in sorted(folder.rglob("*"))
        if p.is_file() and _is_data(p.relative_to(folder))
    ]
    from knowledge.shared.eda import withheld

    have = {p.relative_to(folder).as_posix() for p in out}
    for rel in withheld.for_folder(
        folder.name
    ):  # a git-ignored file is absent here; the notebook lists it all the same
        if rel not in have:
            out.append(folder / rel)
    log = "sandbox_log.jsonl"  # what was run, in order: last
    return sorted(
        out, key=lambda p: (p.name == log, p.parent != folder / "data", str(p))
    )


def _says(script: Path) -> str:
    """The first sentence of a script's docstring, or ''."""
    try:
        doc = ast.get_docstring(ast.parse(script.read_text(encoding="utf-8"))) or ""
    except (SyntaxError, OSError, UnicodeDecodeError):
        return ""
    first = " ".join(doc.split("\n\n")[0].split())
    return first if len(first) <= 220 else first[:220].rsplit(" ", 1)[0] + " …"


def _commands(folder: Path, scripts: List[str]) -> str:
    """The commands that exist for this folder: the card's checks by the toolkit, then its own scripts by name."""
    here = f"knowledge/studies/{folder.name}"
    lines = []
    if "checks.py" in scripts:
        lines.append(
            f"#   python -m knowledge.shared.eda run {here}    # the implication checks -> eda_results.json"
        )
    for s in scripts:
        if s != "checks.py":
            lines.append(f"#   python {here}/{s}")
    return "".join(f"{x}\n" for x in lines) or "#   (this folder has no script)\n"


def _is_scaffold(nb) -> bool:
    """The notebook ``eda new`` writes and nobody has worked in: a few cells that import the panels and the card's checks."""
    if META in nb.metadata:
        return False
    code = "\n".join(c.source for c in nb.cells if c.cell_type == "code")
    return (
        len(nb.cells) <= 10
        and "HERE = pathlib.Path.cwd()" in code
        and "importlib.util" in code
    )


def _cell(kind: str, text: str):
    return (
        nbf.v4.new_markdown_cell(text) if kind == "md" else nbf.v4.new_code_cell(text)
    )


def _exploration_only(own: List[Tuple[str, str]]) -> List:
    """A market exploration has no ``eda.md`` and no card (G260): its notebook is its own cells."""
    first = 1 if own and own[0][0] == "md" else 0
    return (
        [_cell(*c) for c in own[:first]]
        + [_cell("code", SETUP)]
        + [_cell(*c) for c in own[first:]]
    )


def build_cells(folder: Path) -> List:
    if not (folder / "eda.md").exists():
        return _exploration_only(explore_cells(folder))
    md = (folder / "eda.md").read_text()
    card = next(iter(re.findall(r"IDEA-\d+", md[:600])), folder.name)
    title = re.search(r"^# (.+)$", md, re.M)
    own = explore_cells(folder)
    if own:
        first = 1 if own[0][0] == "md" else 0
        cells = [_cell(*c) for c in own[:first]]
        cells.append(_cell("code", SETUP))
        cells += [_cell(*c) for c in own[first:]]
        cells.append(_cell("md", f"{SAVED_BELOW}\n\n*{title[1] if title else card}*"))
    else:
        cells = [
            _cell(
                "md",
                f"# {title[1] if title else 'EDA ' + card}\n\n{READ_ONLY}\n\nFolder: `{folder.name}`",
            ),
            _cell("code", SETUP),
        ]
    shown = set()
    data = _data_files(folder)
    names = {
        p.name: p for p in reversed(data)
    }  # two files of one name: the first in the order above
    for num, name, body in sections(md):
        cells.append(_cell("md", f"## {num}. {name}\n\n{body}"))
        low = name.lower()
        if low.startswith("implications") and (folder / "eda_results.json").exists():
            cells.append(
                _cell(
                    "md",
                    "*Saved result of every implication check (`eda_results.json`):*",
                )
            )
            cells.append(_cell("code", "W.results_table(HERE)"))
            shown.add("eda_results.json")
        elif "panels" in low and "panels.json" in names:
            cells.append(
                _cell(
                    "md",
                    f"*Saved panel numbers (`{names['panels.json'].relative_to(folder)}`):*",
                )
            )
            cells.append(
                _cell(
                    "code",
                    f"W.show_file(HERE / {str(names['panels.json'].relative_to(folder))!r})",
                )
            )
            shown.add(names["panels.json"].relative_to(folder).as_posix())
        elif "predictive" in low and (folder / "p7_looks.json").exists():
            cells.append(
                _cell(
                    "md",
                    "*Each counted look as the ledger recorded it (`p7_looks.json`; read, never re-run):*",
                )
            )
            cells.append(_cell("code", "W.looks_table(HERE)"))
            shown.add("p7_looks.json")
            if "p7_detail.json" in names:
                cells.append(
                    _cell(
                        "md",
                        f"*Detail behind the looks (`{names['p7_detail.json'].relative_to(folder)}`):*",
                    )
                )
                cells.append(
                    _cell(
                        "code",
                        f"W.show_file(HERE / {str(names['p7_detail.json'].relative_to(folder))!r})",
                    )
                )
                shown.add(names["p7_detail.json"].relative_to(folder).as_posix())
    rest = [p for p in data if p.relative_to(folder).as_posix() not in shown]
    rest, more = rest[:MAX_FILES], rest[MAX_FILES:]
    if rest:
        cells.append(
            _cell(
                "md",
                "## Other saved outputs\n\nEvery other data file the run left in this folder, one after the other.",
            )
        )
        for p in rest:
            rel = str(p.relative_to(folder))
            cells.append(_cell("md", f"### `{rel}`"))
            cells.append(_cell("code", f"W.show_file(HERE / {rel!r})"))
    if more:
        listed = "\n".join(f"- `{p.relative_to(folder).as_posix()}`" for p in more)
        cells.append(
            _cell(
                "md",
                f"### {len(more)} more saved files, not drawn here\n\n{listed}\n\nTo see one: `W.show_file(HERE / '<name>')`.",
            )
        )
    pics = sorted(folder.glob("*.png")) + sorted(
        (folder / "figures").glob("*.png") if (folder / "figures").is_dir() else []
    )
    if pics:
        cells.append(_cell("md", "## Pictures saved with the run"))
        for p in pics[:10]:
            cells.append(
                _cell("code", f"W.image(HERE / {str(p.relative_to(folder))!r})")
            )
    scripts = sorted(p.name for p in folder.glob("*.py") if p.name != EXPLORE)
    said = "\n".join(
        f"- `{s}`" + (f": {_says(folder / s)}" if _says(folder / s) else "")
        for s in scripts
    )
    cells.append(
        _cell(
            "md",
            "## How the numbers were made\n\nThe scripts that produced these files sit in this folder. Open them in the "
            "file browser to read the code. This notebook does not run them.\n\n"
            + said,
        )
    )
    cells.append(_cell("code", RERUN.replace("<commands>", _commands(folder, scripts))))
    return cells


def _shown(cell) -> List[float]:
    """Every number a code cell puts before the reader: its printed text, its tables, the values and words of its charts,
    and the parameters written in it (0.05 also reads as 5%)."""
    text, out = [], []

    def walk(x):
        if isinstance(x, dict):
            if "bdata" in x and "dtype" in x:
                # plotly packs an array of numbers in base64
                import base64

                import numpy as np

                walk(np.frombuffer(base64.b64decode(x["bdata"]), x["dtype"]).tolist())
            else:
                for k, v in x.items():
                    if k not in ("template", "marker", "line", "font", "margin"):
                        walk(v)
        elif isinstance(x, (list, tuple)):
            for v in x:
                walk(v)
        elif isinstance(x, str):
            text.append(x)
        elif isinstance(x, (int, float)) and not isinstance(x, bool):
            out.append(float(x))

    for o in cell.get("outputs", []):
        text.append(o.get("text", ""))
        data = o.get("data", {})
        text.append(
            re.sub(r"<style[\s\S]*?</style>|<[^>]+>", " ", data.get("text/html", ""))
        )
        walk(data.get("application/vnd.plotly.v1+json", {}))
    number = re.compile(r"(?<![\w.])[-+]?\d[\d,]*(?:\.\d+)?")
    out += [float(x.replace(",", "")) for x in number.findall("\n".join(text))]
    typed = [float(x.replace(",", "")) for x in number.findall(cell.source)]
    return out + typed + [100 * x for x in typed if abs(x) < 1]


def loose_numbers(nb) -> List[str]:
    """Numbers in the text of an exploration that computes (``EXPLORE``) which no cell of their section shows.

    A section runs from one ``## `` heading to the next, and may also use the parameters of the first code cells; the
    opening summary may use every cell. Compared without the sign (a text says "loses 3.3%") and rounded as printed. It
    catches a number that no longer stands beside its chart, not one that stands there with another meaning.
    """
    from knowledge.shared.eda import number_check as NC

    cells = []
    for c in nb.cells:
        if c.cell_type == "markdown" and c.source.startswith(SAVED_BELOW[:20]):
            break
        cells.append(c)
    parts: List[Tuple[str, List, List]] = [("开头", [], [])]
    for c in cells:
        if c.cell_type == "markdown" and re.match(r"## ", c.source):
            parts.append((c.source.splitlines()[0].strip("# "), [], []))
        parts[-1][1 if c.cell_type == "markdown" else 2].append(c)
    every = [v for _, _, code in parts for c in code for v in _shown(c)]
    params = next(
        (v for _, _, code in parts[1:] if code for v in [_shown(code[0])]), []
    )
    out = []
    for i, (title, texts, code) in enumerate(parts):
        have = every if i == 0 else params + [v for c in code for v in _shown(c)]
        for c in texts:
            words = re.sub(r"`[^`]*`|M-\d{3}|60/40|^#+ .*$", " ", c.source, flags=re.M)
            # the numbers of a numbered list are no results
            words = re.sub(r"^\s*\d+\. ", " ", words, flags=re.M)
            for printed in NC.tokens(words):
                bare = printed.lstrip("-+−")
                if not any(NC.compare(bare, abs(v)) for v in have):
                    out.append(f"{title}: {printed}")
    return out


def execute(nb, folder: Path, timeout: int = 300) -> Optional[str]:
    """Run the notebook once in its folder so it opens with outputs. Returns the error text, or None."""
    import os

    from nbclient import NotebookClient

    from knowledge.shared.eda import withheld

    os.environ[
        withheld.PUBLIC_BUILD
    ] = "1"  # the kernel inherits it: rows of a withheld file stay out of the saved output
    try:
        NotebookClient(
            nb,
            timeout=timeout,
            resources={"metadata": {"path": str(folder)}},
            kernel_name="python3",
        ).execute()
    except Exception as exc:  # noqa: BLE001
        return f"{type(exc).__name__}: {str(exc)[-300:]}"
    finally:
        os.environ.pop(withheld.PUBLIC_BUILD, None)
    return None


def target(folder: Path) -> Path:
    """Where the walkthrough of this folder lives (or would): ``eda.ipynb`` unless someone's own notebook stands there."""
    nb_path = folder / NAME
    if not nb_path.exists():
        return nb_path
    nb = nbf.read(nb_path, as_version=4)
    return nb_path if (META in nb.metadata or _is_scaffold(nb)) else folder / BESIDE


def state(folder: Path) -> str:
    """``missing`` | ``stale`` | ``fresh`` for a folder with a concluded ``eda.md`` (the pre-check of a trial reads it).

    It compares ``SOURCES`` only; ``changed`` compares the other saved outputs."""
    path = target(folder)
    if not path.exists():
        return "missing"
    meta = nbf.read(path, as_version=4).metadata.get(META)
    if not meta:
        return "missing"
    return "fresh" if meta.get("source") == digest(folder) else "stale"


def _moved(folder: Path) -> Tuple[List[str], List[str]]:
    """``(changed, new)`` saved outputs since the walkthrough was made. A file that is not on this machine (a vendor's,
    git-ignored) cannot be compared, and is no reason to remake the notebook."""
    path = target(folder)
    if not path.exists():
        return [], []
    was = (nbf.read(path, as_version=4).metadata.get(META) or {}).get("files", {})
    now = _prints(folder)
    return [f for f in was if now.get(f, was[f]) != was[f]], [
        f for f in now if f not in was
    ]


def changed(folder: Path) -> List[str]:
    """Saved outputs that are no longer what the walkthrough shows (G254)."""
    return _moved(folder)[0]


def build(folder: Path, run: bool = True, force: bool = False) -> Tuple[str, str]:
    """Write the walkthrough. Returns ``(state, detail)``: ``written``, ``fresh`` (nothing to do) or ``failed``."""
    folder = Path(folder).resolve()
    if not (folder / "eda.md").exists() and not (folder / EXPLORE).exists():
        return "failed", f"no eda.md and no {EXPLORE}"
    if not force and state(folder) == "fresh" and _moved(folder) == ([], []):
        return "fresh", ""
    path = target(folder)
    nb = nbf.v4.new_notebook(cells=build_cells(folder))
    nb.metadata["kernelspec"] = {
        "name": "python3",
        "display_name": "Python 3 (ipykernel)",  # as JupyterLab writes it, so that opening the file does not change it
        "language": "python",
    }
    nb.metadata[META] = {
        "version": 2,
        "source": digest(folder),
        "files": _prints(folder),
        "read_only": not (folder / EXPLORE).exists(),
    }
    err = execute(nb, folder) if run else None
    if err:
        return "failed", err
    loose = loose_numbers(nb) if run and (folder / EXPLORE).exists() else []
    if loose:
        return (
            "failed",
            f"{len(loose)} number(s) in the text of {EXPLORE} stand in no output of their section: "
            + "; ".join(loose[:12]),
        )
    for (
        cell
    ) in (
        nb.cells
    ):  # the HTML of a table says what its plain-text twin says: keep one, the file stays small
        for out in cell.get("outputs", []):
            data = out.get("data")
            if data and "text/html" in data:
                data.pop("text/plain", None)
    nbf.write(nb, path)
    return "written", path.name


def concluded_folders(root: Path) -> List[Path]:
    """Every EDA study folder with a concluded ``eda.md``."""
    from knowledge.shared.eda.report import is_concluded

    out = []
    for md in sorted((root / "knowledge" / "studies").glob("*/eda.md")):
        if (md.parent / "study.yaml").exists() and is_concluded(md.read_text()):
            out.append(md.parent)
    return out


def leaks(folder: Path) -> List[str]:
    """Cells of the saved walkthrough that show a withheld file (``withheld.py``) with rows instead of its summary."""
    from knowledge.shared.eda import withheld

    path = target(folder)
    if not path.exists():
        return []
    bad = []
    for cell in nbf.read(path, as_version=4).cells:
        if cell.cell_type != "code":
            continue
        for rel in re.findall(r"HERE / '([^']+)'", cell.source):
            if not withheld.rule_for(folder / rel):
                continue
            text = json.dumps(cell.get("outputs", []), ensure_ascii=False)
            if withheld.MARK not in text or "<table" in text or "dataframe" in text:
                bad.append(rel)
    return bad


def committed(root: Path) -> List[str]:
    """Paths under ``knowledge/studies`` that git holds, or [] where there is no git."""
    got = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "--", "knowledge/studies"],
        capture_output=True,
    )
    return [p for p in got.stdout.decode("utf-8", "replace").split("\0") if p]


def unshown(folder: Path, root: Path, files: List[str]) -> List[str]:
    """Saved outputs in git that the folder's walkthrough never names (G254: fifteen left out all of ``results/``)."""
    path = target(folder)
    if not path.exists():
        return []
    text = "\n".join(c.source for c in nbf.read(path, as_version=4).cells)
    pre = folder.relative_to(root).as_posix() + "/"
    mine = [f[len(pre) :] for f in files if f.startswith(pre)]
    named = {
        "eda_results.json": "W.results_table(HERE)",
        "p7_looks.json": "W.looks_table(HERE)",
    }
    return [
        m
        for m in mine
        if (m in named and named[m] not in text)
        or (_is_data(Path(m)) and f"'{m}'" not in text and f"`{m}`" not in text)
    ]


def _points(values) -> int:
    """How many numbers a saved plotly array holds; plotly stores long ones as base64 (``bdata``, ``dtype``)."""
    if isinstance(values, dict) and "bdata" in values:
        width = int(str(values.get("dtype", "f8"))[-1])
        return len(values["bdata"].rstrip("=")) * 3 // 4 // width
    return len(values) if isinstance(values, list) else 0


def vix_lines(folder: Path) -> List[str]:
    """Charts of the saved walkthrough that draw the VIX or VIX3M day by day (Cboe forbids redistribution).

    A trace counts when its name or its chart's title says VIX and it has more than ``MAX_VIX_POINTS`` points. The CFTC
    open interest of VIX futures is public and passes. Tables are not read here.
    """
    bad = []
    books = [
        p for p in (folder / NAME, folder / BESIDE) if p.exists()
    ]  # the builder's two file names
    for cell in [c for path in books for c in nbf.read(path, as_version=4).cells]:
        for out in cell.get("outputs", []):
            fig = out.get("data", {}).get("application/vnd.plotly.v1+json")
            if not fig:
                continue
            title = fig.get("layout", {}).get("title")
            title = str(
                title.get("text", "") if isinstance(title, dict) else title or ""
            )
            for trace in fig.get("data", []):
                words = f"{trace.get('name') or ''} {title}"
                if not re.search("VIX", words, re.I) or re.search(
                    "未平仓|持仓|open interest|CFTC", words, re.I
                ):
                    continue
                if _points(trace.get("y")) > MAX_VIX_POINTS:
                    bad.append(f"{title or trace.get('name')}")
                    break
    return bad


def problems(root: Path, folders: Optional[List[Path]] = None) -> List[str]:
    """A concluded EDA without a fresh walkthrough notebook, one that leaves out a saved output or shows an older version
    of it, one that shows rows of a withheld file, or an exploration whose text gives a number no output shows (G257).
    """
    out = []
    files = committed(root)
    with_notebook = folders
    if (
        with_notebook is None
    ):  # every study, concluded or not: a published line cannot wait for the verdict
        with_notebook = [
            p for p in sorted((root / "knowledge" / "studies").glob("*/")) if p.is_dir()
        ]
    for f in with_notebook:
        for title in vix_lines(f):
            out.append(
                f"{f.relative_to(root).as_posix()}: a saved notebook draws a VIX line ({title}): leave it out with "
                f"withheld.PUBLIC_BUILD in the cell, then python -m knowledge.shared.eda notebook --force "
                f"{f.relative_to(root).as_posix()}"
            )
    for f in folders if folders is not None else concluded_folders(root):
        for what, names in (
            ("leaves out", unshown(f, root, files)),
            ("shows an older version of", changed(f)),
        ):
            if names and state(f) == "fresh":
                rel = f.relative_to(root).as_posix()
                out.append(
                    f"{rel}: the walkthrough notebook {what} {len(names)} saved file(s) ({', '.join(names[:3])}): "
                    f"python -m knowledge.shared.eda notebook --force {rel}"
                )
        for rel in leaks(f):
            out.append(
                f"{f.relative_to(root).as_posix()}: the saved notebook shows rows of {rel}, a withheld vendor file "
                f"(knowledge/shared/eda/withheld.py): python -m knowledge.shared.eda notebook --force {f.relative_to(root).as_posix()}"
            )
        s = state(f)
        rel = f.relative_to(root).as_posix()
        if s != "fresh":
            out.append(
                f"{rel}: the walkthrough notebook is {s}: python -m knowledge.shared.eda notebook {rel}"
            )
        elif (f / EXPLORE).exists():
            loose = loose_numbers(nbf.read(target(f), as_version=4))
            if loose:
                out.append(
                    f"{rel}: {len(loose)} number(s) in the text of {EXPLORE} stand in no output of their section "
                    f"({'; '.join(loose[:3])}): correct the text, then python -m knowledge.shared.eda notebook {rel}"
                )
    return out


def refresh(folder: Path) -> str:
    """For the EDA tools: remake the notebook after they write ``eda.md``. Never raises."""
    try:
        from knowledge.shared.eda.report import is_concluded

        folder = Path(folder)
        if not is_concluded((folder / "eda.md").read_text()):
            return "not concluded"
        return "/".join(build(folder))
    except (
        Exception
    ) as exc:  # noqa: BLE001 — a notebook that cannot be made must not fail the tool
        return f"failed: {exc}"
