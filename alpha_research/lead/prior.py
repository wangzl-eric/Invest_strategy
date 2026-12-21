"""Pass probability written before a trial (UP-24; the DX44 metric).

Before a recorded quick screen or conditional screen, the run writes ``prior.json`` beside
the spec: the IC it expects in the signal's stated direction, where that number comes from,
and the pass probability the UP-8 planted-signal study measured at that IC for the same test
on the nearest studied universe. The file is committed and pushed with the spec, before the
pre-check (``spec-check``). The weekly scoreboard counts a trial as *powered* when a prior
for its spec hash, committed before the trial ran, gives a pass probability at or above the
pre-trial line: 10% for a prior written from 2026-12-13 01:30 SGT (DX130), 20% for an older
one (DX44). Every quarter the lead compares predicted with actual pass rates.

The writer never types the probability. It is read off a generated planted-signal table:

* a ``signal.yaml`` is read on the "Quick screen" table of the gate rule set it declares
  (``gate_rules``, UP-26): rule set 1 on the UP-8 results
  (``docs/calibration/UP-8_planted_signal_results.md``), rule set 2 on
  ``docs/calibration/UP-26_rule_set_2_screen_power.md``, rule set 3 on
  ``docs/calibration/UP-29_rule_set_3_screen_power.md`` (UP-29, DX95: band, measured ETF
  cost). A prior is for a new trial, and a
  new trial is judged under the config's current rule set, so a spec that declares another
  set gets no prior;
* a ``condition.yaml`` whose base is a signal and whose primary metric is delta IC is read
  on the "Conditional gate" table of the UP-8 results (its IC is the in-regime IC; the
  gate's delta IC is about half of it). The conditional test has no rule sets;
* the universe is the studied one nearest in breadth (12, 18 or 104 names, on a log scale),
  unless the writer names another and says why;
* the IC is interpolated linearly between the studied ICs; above the largest studied IC
  that IC's power is used (no extrapolation);
* the spec's declared ``n_trials`` picks the column: 1 reads ``power``, 2-3 ``power_n3``,
  more ``power_n7`` (screens only). Past the largest studied count the column overstates
  power, and ``method`` says so. Other specs already in the BH family can raise the bar
  further; the quarterly comparison shows how much this matters.

A test the tables do not cover (a book-based condition judged on Sharpe or crisis months)
takes a manual probability with its reasoning; the scoreboard marks it manual.

    python -m alpha_research.lead power --test screen --universe track_a --scope cross_sectional --ic 0.04
                                        [--gate-rules N]   # default: the config's current screen rule set
    python -m alpha_research.lead prior <spec> --ic 0.04 --ic-source "paper X, table 3: IC 0.08, halved"
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Literal, Optional, Tuple, Union

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from core.paths import repo_root

SCHEMA_VERSION = 1
PRIOR_FILE = "prior.json"
POWER_TABLE = "docs/calibration/UP-8_planted_signal_results.md"
# The quick-screen table of each screen rule set (UP-26). A rule set without a table here
# has no table prior: generate one first (python -m alpha_research.planted rule-set-power).
SCREEN_POWER_TABLES = {
    1: POWER_TABLE,
    2: "docs/calibration/UP-26_rule_set_2_screen_power.md",
    # UP-29 (DX95): judged under the candidate block until the config defines set 3
    3: "docs/calibration/UP-29_rule_set_3_screen_power.md",
}
# Prior.source, by rule set
TABLE_SOURCES = {1: "up8_table", 2: "rule_set_2_table", 3: "rule_set_3_table"}
TABLE_WORK_ITEMS = {2: "UP-26", 3: "UP-29"}  # the work item that generated each table
SECTIONS = {"screen": "## Quick screen", "condition": "## Conditional gate"}
UNIVERSES = {"equity12": 12, "track_a": 18, "theme104": 104}  # studied breadths
SCOPES = ("cross_sectional", "time_series")
N_TRIAL_COLUMNS = ((1, "power"), (3, "power_n3"), (7, "power_n7"))
MAX_IC = 0.5  # a stated IC above this is a typo

PathLike = Union[str, Path]
PowerTable = Dict[Tuple[str, str, str], List[Tuple[float, Dict[str, float]]]]


class PriorError(ValueError):
    """A prior that cannot be written or read."""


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


def table_source(test: str, gate_rules: int = 1) -> str:
    """``Prior.source`` of a probability read off a table."""
    return TABLE_SOURCES[gate_rules if test == "screen" else 1]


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


def nearest_universe(n_names: int) -> str:
    """The studied universe nearest in breadth, on a log scale."""
    if n_names < 1:
        raise PriorError("a universe has at least one name")
    return min(UNIVERSES, key=lambda u: abs(math.log(n_names / UNIVERSES[u])))


# ---------------------------------------------------------------------------
# The spec a prior is written for
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class SpecInfo:
    path: str  # repo-relative
    kind: str  # "signal" | "condition"
    spec_id: str
    spec_hash: str
    n_trials: int
    scope: Optional[str]
    n_names: int
    asset_class: str
    covered: bool  # the tables cover this test
    why_not_covered: str = ""
    gate_rules: int = 1  # the screen rule set a signal.yaml declares; 1 for a condition
    universe_rules: int = 1  # the universe version the spec declares (G184)

    @property
    def test(self) -> str:
        return "screen" if self.kind == "signal" else "condition"


def _rel(path: PathLike) -> str:
    p = Path(path).resolve()
    try:
        return p.relative_to(repo_root().resolve()).as_posix()
    except ValueError as exc:
        raise PriorError(f"{path} is not inside the repo") from exc


def spec_info(spec_path: PathLike) -> SpecInfo:
    """Kind, id, hash, n_trials, scope and breadth of a ``signal.yaml`` / ``condition.yaml``."""
    from alpha_research.signals import precheck as pc

    spec = pc.load_spec(spec_path)
    ident = pc.spec_identity(spec)
    if ident["spec_kind"] == "signal":
        manifest, covered, why = spec, True, ""
    else:
        base = spec.base
        if base.kind == "signal":
            from alpha_research.signals.spec import load_signal_manifest

            manifest = load_signal_manifest(repo_root() / base.manifest)
        else:
            manifest = None
        covered = manifest is not None and spec.primary_metric == "delta_ic"
        why = (
            ""
            if covered
            else "the UP-8 conditional table covers delta-IC tests on a signal; "
            f"this test is on a {base.kind} judged on {spec.primary_metric}"
        )
    names = (
        list(manifest.target_universe)
        if manifest is not None
        else list(spec.base.universe)
    )
    return SpecInfo(
        path=_rel(spec_path),
        kind=ident["spec_kind"],
        spec_id=ident["spec_id"],
        spec_hash=ident["spec_hash"],
        n_trials=int(ident["n_trials"]),
        scope=manifest.scope if manifest is not None else None,
        n_names=len(names),
        asset_class=str(getattr(manifest, "asset_class", "etf") or "etf"),
        covered=covered,
        why_not_covered=why,
        gate_rules=(
            int(getattr(spec, "gate_rules", 1) or 1)
            if ident["spec_kind"] == "signal"
            else 1
        ),
        universe_rules=int(getattr(spec, "universe_rules", 1) or 1),
    )


# ---------------------------------------------------------------------------
# prior.json
# ---------------------------------------------------------------------------


class Prior(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int = SCHEMA_VERSION
    spec_path: str
    spec_kind: Literal["signal", "condition"]
    spec_id: str
    spec_hash: str
    test: Literal["screen", "condition"]
    scope: Optional[Literal["cross_sectional", "time_series"]] = None
    n_names: int = Field(ge=1)
    asset_class: str
    universe: str  # studied universe the probability was read on; "" when manual
    universe_note: str = ""
    expected_ic: Optional[float] = Field(default=None, ge=0.0, le=MAX_IC)
    ic_source: str = ""
    n_trials: int = Field(ge=1)
    pass_probability: float = Field(ge=0.0, le=1.0)
    # The screen rule set the probability was read under (UP-26). 1 in a file written
    # before rule sets existed, and for every conditional test.
    gate_rules: int = Field(default=1, ge=1)
    source: Literal["up8_table", "rule_set_2_table", "rule_set_3_table", "manual"]
    method: str = Field(min_length=1)
    power_table_sha256: str = ""
    written_at: datetime
    written_by: str = Field(min_length=1)

    @model_validator(mode="after")
    def _complete(self) -> "Prior":
        if self.test != "screen" and self.gate_rules != 1:
            raise ValueError("a conditional test has no gate rule sets (gate_rules 1)")
        if self.source != "manual":
            if self.expected_ic is None or not self.ic_source.strip():
                raise ValueError("a table prior states expected_ic and ic_source")
            if self.universe not in UNIVERSES or self.scope is None:
                raise ValueError("a table prior names a studied universe and a scope")
            if self.source != TABLE_SOURCES.get(
                self.gate_rules if self.test == "screen" else 1
            ):
                raise ValueError(
                    f"source {self.source} is not the table of gate rule set "
                    f"{self.gate_rules} for a {self.test} test"
                )
        elif self.test == "screen":
            raise ValueError(
                "the tables cover every quick screen: a manual pass probability is "
                "only for a test the tables do not cover"
            )
        if self.written_at.tzinfo is None:
            raise ValueError("written_at needs a timezone")
        return self

    @property
    def pretrial_line(self) -> float:
        """The pre-trial line in force when this prior was written (DX130)."""
        from alpha_research.lead.plan import powered_min

        return powered_min(self.written_at)

    @property
    def powered(self) -> bool:
        return self.pass_probability >= self.pretrial_line


def prior_path(spec_path: PathLike) -> Path:
    """``prior.json`` beside the spec."""
    return Path(spec_path).parent / PRIOR_FILE


def parse_prior(raw: object) -> Prior:
    try:
        return Prior.model_validate(raw)
    except ValidationError as exc:
        raise PriorError(
            "; ".join(
                f"{'.'.join(str(p) for p in e['loc']) or 'prior'}: {e['msg']}"
                for e in exc.errors()
            )
        ) from exc


def _ledger_hashes() -> Optional[set]:
    from alpha_research.audit import sources

    rows, _why = sources.read_ledger()
    return None if rows is None else {row.spec_hash for row in rows}


def write_prior(
    spec_path: PathLike,
    *,
    expected_ic: Optional[float] = None,
    ic_source: str = "",
    universe: Optional[str] = None,
    universe_note: str = "",
    manual_probability: Optional[float] = None,
    manual_method: str = "",
    written_by: Optional[str] = None,
    now: Optional[datetime] = None,
    table_path: Optional[PathLike] = None,
    ledger_hashes: Optional[Iterable[str]] = None,
    info: Optional[SpecInfo] = None,
) -> Tuple[Path, Prior]:
    """Write ``prior.json`` beside the spec; refuse once the spec hash has been screened."""
    info = info or spec_info(spec_path)
    hashes = set(ledger_hashes) if ledger_hashes is not None else _ledger_hashes()
    if hashes is not None and info.spec_hash in hashes:
        raise PriorError(
            f"the signal ledger already has a trial of {info.spec_id} at this spec hash: "
            "a prior written after its trial is not a prior"
        )
    # after the ledger: a spec with a recorded trial is never told to change
    if info.kind == "signal":
        from alpha_research.factory.config import load_factory_config

        current = load_factory_config().screen_rules_version()
        if info.gate_rules != current:
            raise PriorError(
                f"{info.spec_id} declares screen rule set {info.gate_rules}, but a new "
                f"trial is judged under rule set {current} (factory_config "
                f"gate_rules.screen.current): set `gate_rules: {current}` in the spec, "
                "then write the prior. A prior is for a new trial; a spec that already "
                "has a recorded run is never changed"
            )
    from alpha_research.factory.config import load_factory_config

    current_universe = load_factory_config().universe_version()
    if info.universe_rules != current_universe:
        raise PriorError(
            f"{info.spec_id} declares universe version {info.universe_rules}, but a "
            f"new spec trades version {current_universe} (factory_config "
            f"universe_rules.current): set `universe_rules: {current_universe}` in the spec, "
            "then write the prior"
        )
    common = dict(
        spec_path=info.path,
        spec_kind=info.kind,
        spec_id=info.spec_id,
        spec_hash=info.spec_hash,
        test=info.test,
        scope=info.scope,
        n_names=info.n_names,
        asset_class=info.asset_class,
        n_trials=info.n_trials,
        gate_rules=info.gate_rules,
        written_at=(now or datetime.now(timezone.utc)).astimezone(timezone.utc),
        written_by=written_by or os.environ.get("CLAUDE_CODE_SESSION_ID", "local"),
    )
    if manual_probability is not None:
        if info.covered:
            raise PriorError(
                f"the {table_name(info.test, info.gate_rules)} {info.test} table covers "
                "this test: give --ic and --ic-source; its pass probability is read off "
                "the table, never typed"
            )
        if not manual_method.strip():
            raise PriorError("a manual pass probability needs its reasoning (--method)")
        prior = parse_prior(
            dict(
                common,
                universe="",
                universe_note=universe_note,
                expected_ic=expected_ic,
                ic_source=ic_source,
                pass_probability=manual_probability,
                source="manual",
                method=manual_method.strip(),
            )
        )
    else:
        if not info.covered:
            raise PriorError(
                f"{info.why_not_covered}; give --pass-probability with --method instead"
            )
        if expected_ic is None or not ic_source.strip():
            raise PriorError(
                "state the expected IC (--ic) and where it comes from (--ic-source)"
            )
        if universe is not None and not universe_note.strip():
            raise PriorError(
                "say why the named universe stands in for the spec's (--universe-note)"
            )
        studied = universe or nearest_universe(info.n_names)
        ratio = info.n_names / UNIVERSES[studied]
        note = universe_note.strip() or (
            f"{info.n_names} names ({info.asset_class}); nearest studied breadth "
            f"{studied} ({UNIVERSES[studied]} names)"
            + (
                "; breadth differs by more than 2x, so the probability is rough"
                if not 0.5 <= ratio <= 2.0
                else ""
            )
            + (
                "; the study used ETF returns, futures differ in volatility and correlation"
                if info.asset_class != "etf"
                else ""
            )
        )
        table_file = (
            Path(table_path)
            if table_path is not None
            else power_table_path(info.test, info.gate_rules)
        )
        p, method = pass_probability(
            info.test,
            studied,
            info.scope or "",
            float(expected_ic),
            info.n_trials,
            load_power_table(table_file, tests=(info.test,)),
            gate_rules=info.gate_rules,
        )
        prior = parse_prior(
            dict(
                common,
                universe=studied,
                universe_note=note,
                expected_ic=float(expected_ic),
                ic_source=ic_source.strip(),
                pass_probability=p,
                source=table_source(info.test, info.gate_rules),
                method=method,
                power_table_sha256=hashlib.sha256(table_file.read_bytes()).hexdigest(),
            )
        )
    out = prior_path(repo_root() / info.path)
    out.write_text(json.dumps(prior.model_dump(mode="json"), indent=2) + "\n")
    return out, prior
