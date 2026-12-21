"""The planted-signal pass-chance tables, kept to replay finished studies only.

The computed pass chance is abolished (owner decision DX165, 2026-12-21). Before a trial the
only question is whether the idea makes economic sense: the pre-check's ``economic_case``
(``.claude/skills/spec-check/SKILL.md``). Nothing here decides whether a trial runs,
``python -m alpha_research.lead prior`` and ``lead power`` refuse, and no new ``prior.json`` is
written. The ones in the repo are records of their time (DX44, DX130).

The EDAs of IDEA-058, IDEA-083 and IDEA-084 read the tables through :func:`pass_probability`,
so it stays and gives the numbers it gave. The tables come from simulated markets
(``python -m alpha_research.planted``): not evidence for a new decision (DX155).
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple, Union

from core.paths import repo_root

POWER_TABLE = "docs/calibration/UP-8_planted_signal_results.md"
# The quick-screen table of each screen rule set that had one when the number was in use.
SCREEN_POWER_TABLES = {
    1: POWER_TABLE,
    2: "docs/calibration/UP-26_rule_set_2_screen_power.md",
    3: "docs/calibration/UP-29_rule_set_3_screen_power.md",
}
TABLE_WORK_ITEMS = {2: "UP-26", 3: "UP-29"}  # the work item that generated each table
SECTIONS = {"screen": "## Quick screen", "condition": "## Conditional gate"}
UNIVERSES = {"equity12": 12, "track_a": 18, "theme104": 104}  # studied breadths
SCOPES = ("cross_sectional", "time_series")
N_TRIAL_COLUMNS = ((1, "power"), (3, "power_n3"), (7, "power_n7"))
MAX_IC = 0.5  # a stated IC above this is a typo

PathLike = Union[str, Path]
PowerTable = Dict[Tuple[str, str, str], List[Tuple[float, Dict[str, float]]]]


class PriorError(ValueError):
    """A table that cannot be read."""


# ---------------------------------------------------------------------------
# The power tables
# ---------------------------------------------------------------------------


def power_table_path(test: str = "screen", gate_rules: int = 1) -> Path:
    """The generated table a test's pass probability is read off.

    A quick screen is read on the table of its gate rule set; the conditional test has no
    rule sets and is always read on the UP-8 results.
    """
    if test != "screen":
        return repo_root() / POWER_TABLE
    if gate_rules not in SCREEN_POWER_TABLES:
        raise PriorError(
            f"no quick-screen power table for gate rule set {gate_rules} "
            f"(tables exist for: {sorted(SCREEN_POWER_TABLES)})"
        )
    return repo_root() / SCREEN_POWER_TABLES[gate_rules]


def table_name(test: str, gate_rules: int = 1) -> str:
    """How ``method`` names the table a probability was read off."""
    if test != "screen" or gate_rules == 1:
        return "UP-8"
    return f"{TABLE_WORK_ITEMS.get(gate_rules, 'UP-26')} rule set {gate_rules}"


def load_power_table(
    path: Optional[PathLike] = None, tests: Optional[Iterable[str]] = None
) -> PowerTable:
    """``{(test, universe, scope): [(ic, {column: power}), ...]}``, ICs ascending.

    ``tests`` names the sections to read (default: every section; the UP-8 results hold
    both, a rule set's quick-screen table holds ``screen`` only).
    """
    path = Path(path) if path is not None else power_table_path()
    lines = path.read_text().splitlines()
    wanted = {col for _, col in N_TRIAL_COLUMNS}
    table: PowerTable = {}
    for test in tests if tests is not None else SECTIONS:
        if test not in SECTIONS:
            raise PriorError(f"test must be one of: {', '.join(SECTIONS)}")
        heading = SECTIONS[test]
        start = next((i for i, ln in enumerate(lines) if ln.startswith(heading)), None)
        if start is None:
            raise PriorError(f"{path}: no section '{heading}'")
        rows = []
        for line in lines[start + 1 :]:
            if line.startswith("## "):
                break
            if line.startswith("|"):
                rows.append([c.strip() for c in line.strip().strip("|").split("|")])
        if len(rows) < 3:
            raise PriorError(f"{path}: section '{heading}' has no table")
        header = rows[0]
        for cells in rows[2:]:
            rec = dict(zip(header, cells))
            values = {
                col: float(rec[col])
                for col in wanted
                if rec.get(col, "") not in ("", "nan")
            }
            key = (test, rec["universe"], rec["scope"])
            table.setdefault(key, []).append((float(rec["target_ic"]), values))
    for grid in table.values():
        grid.sort(key=lambda point: point[0])
    return table


def pass_probability(
    test: str,
    universe: str,
    scope: str,
    ic: float,
    n_trials: int = 1,
    table: Optional[PowerTable] = None,
    gate_rules: int = 1,
) -> Tuple[float, str]:
    """The pass probability and a one-line ``method`` saying how it was read.

    ``gate_rules`` is the screen rule set the spec declares: it picks the table (when
    ``table`` is not given) and names it in ``method``. A conditional test ignores it.
    """
    if test not in SECTIONS:
        raise PriorError(f"test must be one of: {', '.join(SECTIONS)}")
    if universe not in UNIVERSES:
        raise PriorError(f"universe must be one of: {', '.join(UNIVERSES)}")
    if scope not in SCOPES:
        raise PriorError(f"scope must be one of: {', '.join(SCOPES)}")
    if not 0.0 <= ic <= MAX_IC:
        raise PriorError(
            f"expected IC {ic} is outside 0-{MAX_IC} (state it in the signal's direction)"
        )
    if n_trials < 1:
        raise PriorError("n_trials is at least 1")
    name = table_name(test, gate_rules)
    if table is None:
        table = load_power_table(power_table_path(test, gate_rules), tests=(test,))
    grid = table.get((test, universe, scope))
    if not grid:
        raise PriorError(
            f"the {name} table has no {test} rows for {universe} / {scope}"
        )

    column, studied = "", 0
    for n, col in N_TRIAL_COLUMNS:
        if all(col in values for _, values in grid):
            column, studied = col, n
            if n_trials <= n:
                break
    if not column:
        raise PriorError(
            f"the {name} {test} rows for {universe} / {scope} have no power"
        )
    caveats = []
    if n_trials > studied:
        caveats.append(
            f"n_trials {n_trials} is past the largest studied count ({studied}), "
            f"so {column} overstates power"
        )

    points = [(x, values[column]) for x, values in grid]
    if ic >= points[-1][0]:
        p = points[-1][1]
        if ic > points[-1][0]:
            caveats.append(
                f"IC above the largest studied ({points[-1][0]:g}): its power is used"
            )
    elif ic <= points[0][0]:
        p = points[0][1]
    else:
        p = points[-1][1]
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            if x0 <= ic <= x1:
                p = y1 if x1 == x0 else y0 + (y1 - y0) * (ic - x0) / (x1 - x0)
                break
    method = (
        f"{name} {test} table, {universe}, {scope}: {column} at IC {ic:g} = {p:.3f} "
        "(linear between studied ICs)"
    )
    if caveats:
        method += "; " + "; ".join(caveats)
    return round(p, 4), method
