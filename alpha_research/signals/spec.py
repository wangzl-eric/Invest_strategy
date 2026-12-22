"""Signal manifest: the research unit of the factory (EXECUTION_PLAN.md D6, D9).

A signal is the pair ``(signal.yaml, signal_fn)``:

* The **manifest** (this module) declares the spec — family, evidence tier,
  inputs, target universe, primary horizon and params. The quick screen
  (WP-2.2) evaluates one manifest and writes one ledger row per spec.

* The **signal function** (``signal_fn``: a registered name or
  ``package.module:function``) is a pure function

      signal_fn(bundle, params) -> pd.DataFrame[date x instrument]

  - ``bundle``: a :class:`~alpha_research.signals.bundle.SignalBundle` whose
    frames are keyed by **availability date** and hard-truncated at the
    research clock.
  - It returns **unshifted** scores: the score at *t* uses only data available
    at or before *t*. The evaluation measures forward returns from the t+1
    open, so the function must never pre-shift.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator

from alpha_research.factory.friction import FrictionMap, friction_spec
from alpha_research.signals.thesis import Thesis

SCHEMA_VERSION = 1
HORIZONS = (1, 5, 21, 63)  # factory_config.yaml quick_screen.horizons_days
INPUT_KINDS = ("etf_bars", "fred", "futures_curve")

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_]*$")


class SignalInput(BaseModel):
    """One block of bundle data: a lake kind and the ids to load."""

    kind: Literal[
        "etf_bars",
        "fred",
        "futures_curve",
        "futures_range_vol",
        "futures_returns",
        "macro_calendar",
        "option_features",
        "treasury_auctions",
        "treasury_auction_calendar",
    ]
    ids: List[str]

    @field_validator("ids")
    @classmethod
    def _check_ids(cls, v: List[str]) -> List[str]:
        if not v:
            raise ValueError("input ids must not be empty")
        return [str(i).upper() for i in v]


class SignalManifest(BaseModel):
    """The unit the quick screen evaluates and the ledger counts."""

    schema_version: int = SCHEMA_VERSION
    signal_id: str
    family: str  # FDR grouping: every spec of a family shares one BH pass
    idea_ids: List[str] = Field(default_factory=list)
    # Declared on the idea card, written to the ledger, never changed afterwards.
    evidence_tier: Literal["documented", "novel"] = "novel"
    kind: Literal["direction", "continuous", "gate"] = "continuous"
    scope: Literal["time_series", "cross_sectional"]
    primary_horizon: int  # trading days; the only horizon that gates
    rebalance_days: int = 21  # IC half-life must be >= this to pass the screen
    signal_fn: str
    inputs: List[SignalInput]
    target_universe: List[str]
    params: Dict[str, Any] = Field(default_factory=dict)
    # UP-6 (DX40): what the target universe trades. "etf" labels are open-to-open total
    # returns minus DTB3 (fill at the t+1 open); "futures" labels are held-contract
    # settle-to-settle returns from the `futures_returns` input (fill at settle t+1; a
    # futures return is already an excess return, so no rf is taken off). In the spec
    # hash only when "futures", so every ETF spec keeps its hash.
    asset_class: Literal["etf", "futures"] = "etf"
    # UP-26 (DX50): the screen rule set this spec is judged under (factory_config
    # ``gate_rules.screen``). 1 = the rules in force until DX50. A recorded screen needs
    # the config's current set; a spec keeps its set for life, so an old run replays to
    # its recorded verdict. How a spec is judged is part of the test: in the spec hash
    # when > 1, so every earlier spec keeps its hash.
    gate_rules: int = 1
    # G184 (DX144, DX159): the tradable universe this spec is checked against
    # (factory_config ``universe_rules``). 1 = the universe in force until DX159. Kept for
    # life and in the spec hash when > 1, exactly as ``gate_rules``.
    universe_rules: int = 1
    # DX163: how a leveraged or inverse product's costs are modelled, by ticker
    # (alpha_research/factory/friction.py). In the spec hash when declared.
    friction: FrictionMap = Field(default_factory=dict)
    # G261: where an ETF book trades. "next_open" (D11): a score at the close of t fills at
    # the t+1 open. "same_close": it fills at the close of t, so the signal, the baselines and
    # the sizing see market data to t-1 only (``SignalBundle.lag_market_data``); only a
    # published schedule may be read at t. In the spec hash only when "same_close".
    fill: Literal["next_open", "same_close"] = "next_open"
    n_trials: int = 1  # declared variants tried before this spec (a floor)
    start: Optional[str] = None  # ISO date: earliest data the bundle loads
    author: str = ""
    created: Optional[date] = None
    description: str = ""
    # WP-2.8 fork (DX14): set by `ideas fork` when the spec starts from a saved stage of a
    # recorded test — {idea, parent_idea, test, fingerprint, stage, family}. Provenance, not
    # economics: not in the spec hash. A derived spec is judged after results were seen, so
    # it stays in the parent's family (counted in its BH pass) and can never be `documented`.
    derived_from: Optional[Dict[str, Any]] = None
    # DX16: rationale, what it earns, when it fails. Economics in prose, not in the
    # spec hash; required for committed specs and for running a new trial.
    thesis: Optional[Thesis] = None

    @field_validator("signal_id", "family")
    @classmethod
    def _check_slug(cls, v: str) -> str:
        if not _SLUG_RE.match(v):
            raise ValueError(f"must be a lowercase slug ([a-z0-9_]), got '{v}'")
        return v

    @field_validator("primary_horizon")
    @classmethod
    def _check_horizon(cls, v: int) -> int:
        if v not in HORIZONS:
            raise ValueError(f"primary_horizon must be one of {HORIZONS}, got {v}")
        return v

    @field_validator("rebalance_days", "n_trials", "gate_rules", "universe_rules")
    @classmethod
    def _check_positive(cls, v: int) -> int:
        if v < 1:
            raise ValueError("must be >= 1")
        return v

    @field_validator("target_universe")
    @classmethod
    def _check_universe(cls, v: List[str]) -> List[str]:
        v = [str(t).upper() for t in v]
        if not v:
            raise ValueError("target_universe must not be empty")
        if len(set(v)) != len(v):
            raise ValueError("target_universe contains duplicate tickers")
        return v

    @model_validator(mode="after")
    def _check_asset_class(self) -> "SignalManifest":
        if self.asset_class != "futures":
            return self
        have = {
            i for inp in self.inputs if inp.kind == "futures_returns" for i in inp.ids
        }
        missing = [t for t in self.target_universe if t not in have]
        if missing:
            raise ValueError(
                "asset_class 'futures' labels the target universe with the "
                f"`futures_returns` input; it does not cover {missing}"
            )
        return self

    @model_validator(mode="after")
    def _check_derived(self) -> "SignalManifest":
        d = self.derived_from
        if d is None:
            return self
        if self.evidence_tier != "novel":
            raise ValueError(
                "a derived spec (ideas fork) is derived after results: evidence_tier must be 'novel'"
            )
        fam = d.get("family")
        if fam and fam != self.family:
            raise ValueError(
                f"a derived spec stays in its parent's family '{fam}' (got '{self.family}'), "
                "so the family's BH pass counts it"
            )
        return self

    @model_validator(mode="after")
    def _check_fill(self) -> "SignalManifest":
        if self.fill == "next_open":
            return self
        kinds = {i.kind for i in self.inputs}
        if "macro_calendar" not in kinds:
            raise ValueError(
                "fill 'same_close' is for a trade on a published schedule: it needs a "
                "`macro_calendar` input"
            )
        if self.asset_class != "etf":
            raise ValueError("fill 'same_close' is for ETF specs only")
        other = sorted(kinds - {"etf_bars", "fred", "macro_calendar"})
        fred = [i for inp in self.inputs if inp.kind == "fred" for i in inp.ids]
        if other or set(fred) - {"DTB3"}:
            raise ValueError(
                "fill 'same_close' lags the market data by one session, built for "
                f"`etf_bars` and DTB3 only (got {other or fred})"
            )
        if self.params.get("before_open"):
            raise ValueError(
                "fill 'same_close': the window flag of `before_open` releases is built "
                "for the next-open label; leave `before_open` empty"
            )
        return self

    @property
    def fill_delay(self) -> int:
        """Sessions from the score's date to the session it fills on."""
        return 0 if self.fill == "same_close" else 1

    def spec_hash(self) -> str:
        """sha256 of the *economic* spec — the ledger's trial identity.

        Identity, provenance and prose (``signal_id``, ``idea_ids``, tier,
        author, dates, description, thesis) are excluded: renaming a spec is not a new
        trial, changing what it computes or how it is judged is.
        """
        spec = {
            "family": self.family,
            "signal_fn": self.signal_fn,
            "kind": self.kind,
            "scope": self.scope,
            "primary_horizon": self.primary_horizon,
            "rebalance_days": self.rebalance_days,
            "inputs": sorted(
                ({"kind": i.kind, "ids": sorted(i.ids)} for i in self.inputs),
                key=lambda d: d["kind"],
            ),
            "target_universe": sorted(self.target_universe),
            "params": self.params,
            "start": self.start,
        }
        if self.asset_class != "etf":
            spec["asset_class"] = self.asset_class
        if self.gate_rules != 1:
            spec["gate_rules"] = self.gate_rules
        if self.universe_rules != 1:
            spec["universe_rules"] = self.universe_rules
        if self.fill != "next_open":
            spec["fill"] = self.fill
        spec.update(friction_spec(self.friction))
        blob = json.dumps(spec, sort_keys=True, default=str)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    def to_yaml(self) -> str:
        data = self.model_dump(mode="json")
        for key in ("derived_from", "thesis"):
            if data.get(key) is None:
                data.pop(key, None)
        if data.get("asset_class") == "etf":
            data.pop("asset_class")
        if data.get("fill") == "next_open":
            data.pop("fill")
        for key in ("gate_rules", "universe_rules"):
            if data.get(key) == 1:
                data.pop(key)
        if not data.get("friction"):
            data.pop("friction", None)
        return yaml.dump(data, default_flow_style=False, sort_keys=False)


def load_signal_manifest(path: str | Path) -> SignalManifest:
    """Load and validate a signal YAML file."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Signal manifest not found: {path}")
    raw = yaml.safe_load(path.read_text())
    if not isinstance(raw, dict):
        raise ValueError(f"Signal manifest {path} did not parse to a mapping")
    return SignalManifest.model_validate(raw)


__all__ = [
    "HORIZONS",
    "INPUT_KINDS",
    "SignalInput",
    "SignalManifest",
    "load_signal_manifest",
]
