"""Pass probability written before a trial (UP-24; the DX44 metric).

Before a recorded quick screen or conditional screen, the run writes ``prior.json`` beside
the spec: the IC it expects in the signal's stated direction, where that number comes from,
and the pass probability the UP-8 planted-signal study measured at that IC for the same test
on the nearest studied universe. The file is committed and pushed with the spec, before the
pre-check (``spec-check``). The weekly scoreboard counts a trial as *powered* when a prior
for its spec hash, committed before the trial ran, gives a pass probability of at least 20%
(DX44). Every quarter the lead compares predicted with actual pass rates.

The writer never types the probability. It is read off the generated UP-8 tables
(``docs/calibration/UP-8_planted_signal_results.md``):

* a ``signal.yaml`` is read on the "Quick screen" table; a ``condition.yaml`` whose base is
  a signal and whose primary metric is delta IC on the "Conditional gate" table (its IC is
  the in-regime IC; the gate's delta IC is about half of it);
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
# The UP-8 power table
# ---------------------------------------------------------------------------


def power_table_path() -> Path:
    return repo_root() / POWER_TABLE


def load_power_table(path: Optional[PathLike] = None) -> PowerTable:
    """``{(test, universe, scope): [(ic, {column: power}), ...]}``, ICs ascending."""
    path = Path(path) if path is not None else power_table_path()
    lines = path.read_text().splitlines()
    wanted = {col for _, col in N_TRIAL_COLUMNS}
    table: PowerTable = {}
    for test, heading in SECTIONS.items():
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
) -> Tuple[float, str]:
    """The UP-8 pass probability and a one-line ``method`` saying how it was read."""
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
    table = table if table is not None else load_power_table()
    grid = table.get((test, universe, scope))
    if not grid:
        raise PriorError(f"the UP-8 table has no {test} rows for {universe} / {scope}")

    column, studied = "", 0
    for n, col in N_TRIAL_COLUMNS:
        if all(col in values for _, values in grid):
            column, studied = col, n
            if n_trials <= n:
                break
    if not column:
        raise PriorError(f"the UP-8 {test} rows for {universe} / {scope} have no power")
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
        f"UP-8 {test} table, {universe}, {scope}: {column} at IC {ic:g} = {p:.3f} "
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
    covered: bool  # the UP-8 tables cover this test
    why_not_covered: str = ""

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
    source: Literal["up8_table", "manual"]
    method: str = Field(min_length=1)
    power_table_sha256: str = ""
    written_at: datetime
    written_by: str = Field(min_length=1)

    @model_validator(mode="after")
    def _complete(self) -> "Prior":
        if self.source == "up8_table":
            if self.expected_ic is None or not self.ic_source.strip():
                raise ValueError("a table prior states expected_ic and ic_source")
            if self.universe not in UNIVERSES or self.scope is None:
                raise ValueError("a table prior names a studied universe and a scope")
        elif self.test == "screen":
            raise ValueError(
                "the UP-8 table covers every quick screen: a manual pass probability is "
                "only for a test the tables do not cover"
            )
        if self.written_at.tzinfo is None:
            raise ValueError("written_at needs a timezone")
        return self

    @property
    def powered(self) -> bool:
        from alpha_research.lead.plan import POWERED_MIN

        return self.pass_probability >= POWERED_MIN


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
        written_at=(now or datetime.now(timezone.utc)).astimezone(timezone.utc),
        written_by=written_by or os.environ.get("CLAUDE_CODE_SESSION_ID", "local"),
    )
    if manual_probability is not None:
        if info.covered:
            raise PriorError(
                f"the UP-8 {info.test} table covers this test: give --ic and --ic-source; "
                "its pass probability is read off the table, never typed"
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
        table_file = Path(table_path) if table_path is not None else power_table_path()
        p, method = pass_probability(
            info.test,
            studied,
            info.scope or "",
            float(expected_ic),
            info.n_trials,
            load_power_table(table_file),
        )
        prior = parse_prior(
            dict(
                common,
                universe=studied,
                universe_note=note,
                expected_ic=float(expected_ic),
                ic_source=ic_source.strip(),
                pass_probability=p,
                source="up8_table",
                method=method,
                power_table_sha256=hashlib.sha256(table_file.read_bytes()).hexdigest(),
            )
        )
    out = prior_path(repo_root() / info.path)
    out.write_text(json.dumps(prior.model_dump(mode="json"), indent=2) + "\n")
    return out, prior
