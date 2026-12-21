"""Strategy manifest: the canonical registration contract for the strategy pool.

A strategy is the pair ``(manifest.yaml, weights_fn)``:

* The **manifest** (this module) declares the spec — universe, entrypoint,
  rebalancing, cost model, data requirements, and pre-committed promotion
  rules. Manifests are git-versioned YAML files under
  ``alpha_research/research/pool/<strategy_id>/manifest.yaml``.

* The **weights function** (the manifest's ``entrypoint``) is a pure function

      weights_fn(prices, macro, params) -> pd.DataFrame

  - ``prices``: wide close-price DataFrame (DatetimeIndex x ticker columns)
    covering the manifest universe.
  - ``macro``: dict of series_id -> pd.Series (point-in-time shifted), or
    None when the manifest declares no macro requirements.
  - ``params``: the manifest ``params`` dict.

  It returns a DataFrame of **target portfolio weights** (DatetimeIndex x
  ticker columns; NaN = no position). Weights at date *t* may use only data
  with timestamp <= *t*; the review engine applies the execution-convention
  shift, so the function itself must NOT pre-shift.

The review pipeline (``alpha_research.review``) is the only supported path
from a manifest to a pool entry.
"""

from __future__ import annotations

import importlib
import re
from datetime import date
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Literal, Optional

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from alpha_research.factory.friction import FrictionMap
from alpha_research.signals.thesis import Thesis

SCHEMA_VERSION = 1
# v2 (WP-2.3): a manifest with a ``construct`` block runs through the generic composite
# runner; ``signals`` / ``combine`` / ``construct`` are part of the economic spec.
COMPOSITE_ENTRYPOINT = "alpha_research.backtests.runners.composite:build_weights"
GROSS_MAX_LIMIT = 1.5

_ENTRYPOINT_RE = re.compile(r"^[A-Za-z_][\w\.]*:[A-Za-z_]\w*$")
_STRATEGY_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_]*$")


class Track(str, Enum):
    """Asset-class track (EXECUTION_PLAN.md, locked decision D3)."""

    ETF_ROTATION = "etf_rotation"
    CTA_FUTURES = "cta_futures"
    FACTOR_ETF = "factor_etf"


class ExecutionConvention(str, Enum):
    """How target weights map onto realized returns.

    - ``t_close``: weights computed from data <= t are executed at the close
      of bar *t* (end-of-day trading) -> they earn the t+1 return (1-bar shift).
    - ``t+1_open`` / ``t+1_close``: executed on the next bar. With daily
      closes only, both are approximated conservatively with a 2-bar shift.
    """

    T_CLOSE = "t_close"
    T1_OPEN = "t+1_open"
    T1_CLOSE = "t+1_close"

    @property
    def shift_bars(self) -> int:
        """Bars between decision and the first earned return.

        ``t+1_open`` uses true open fills when open prices are available
        (engine ``open_prices``, shift 1); the 2-bar shift is its fallback.
        ``t+1_close`` is exact at 2 bars (fill at close t+1, earn t+1 -> t+2).
        """
        return 1 if self is ExecutionConvention.T_CLOSE else 2


class RebalanceSpec(BaseModel):
    """Rebalancing frequency and execution convention."""

    frequency: str = "monthly"  # daily | weekly | monthly | pandas offset alias
    execution_convention: ExecutionConvention = ExecutionConvention.T_CLOSE


class CostModelSpec(BaseModel):
    """Cost model reference.

    ``id``: ``proportional`` charges ``bps`` on turnover; ``ibkr_fixed`` /
    ``ibkr_tiered`` charge IBKR commissions (per share, per-order minimum) at the
    factory's design capital plus ``bps`` as half-spread slippage. ``None`` uses
    factory_config ``costs.default_model``.
    """

    id: Optional[str] = None  # None | proportional | ibkr_fixed | ibkr_tiered
    bps: float = 5.0


class DataRequirement(BaseModel):
    """One data dependency of the strategy."""

    id: str  # ticker or FRED series id
    kind: str = "prices"  # prices | macro
    source: Optional[str] = None  # yfinance | fred | stooq | ... (auto if None)

    @field_validator("kind")
    @classmethod
    def _check_kind(cls, v: str) -> str:
        if v not in ("prices", "macro"):
            raise ValueError(f"kind must be 'prices' or 'macro', got '{v}'")
        return v


class PromotionRules(BaseModel):
    """Pre-committed promotion/demotion thresholds (EXECUTION_PLAN.md §6).

    Committed at registration time so promotion is mechanical, not a mood.
    ``candidate -> paper`` gates run inside the review pipeline;
    ``paper -> live`` gates are evaluated against the forward paper record.
    """

    # candidate -> paper. None = use factory_config.yaml (the single source of
    # truth); a set value can only TIGHTEN the config gate, never loosen it.
    min_dsr: Optional[float] = None
    min_psr: Optional[float] = None
    cost_multiplier_survival: Optional[float] = None  # Sharpe > 0 at this multiple
    max_abs_correlation: Optional[float] = None  # vs any active pool strategy
    # paper -> live (evaluated outside the backtest review)
    min_paper_trading_days: int = 60
    realized_vol_tolerance: float = 0.25  # |realized - design| / design


class SignalRef(BaseModel):
    """One component signal of a composite (a registered ``@signal`` or ``module:fn``)."""

    signal: str
    params: Dict[str, Any] = Field(default_factory=dict)
    label: Optional[str] = None  # distinguishes two uses of one signal


class CombineSpec(BaseModel):
    """How component signals become one forecast (``alpha_research.portfolio.combine``)."""

    method: Literal["ew_z", "ic_weighted"] = "ew_z"
    lookback: int = 252
    shrink: float = Field(0.5, ge=0.0, le=1.0)
    horizon: int = 21
    cap: float = 2.0


class ConstructSpec(BaseModel):
    """Forecast → weights (``alpha_research.portfolio.construct``)."""

    method: Literal["ts_vol_target", "xs_rank_topk", "risk_parity"] = "ts_vol_target"
    vol_target: float = Field(0.10, gt=0.0)
    vol_window: int = 63
    cov_window: int = 252
    forecast_cap: float = 2.0
    asset_classes: Dict[str, str] = Field(default_factory=dict)  # ticker -> class
    max_weight: float = Field(0.25, gt=0.0)
    long_only: bool = True
    gross_max: float = Field(1.0, gt=0.0, le=GROSS_MAX_LIMIT)
    no_trade_band: float = Field(0.0, ge=0.0)
    cash_instruments: List[str] = Field(default_factory=list)  # preference order
    top_k: Optional[int] = None


class StrategyManifest(BaseModel):
    """The unit of registration into the strategy pool."""

    # ``construct`` is the YAML key; the attribute is ``construction`` because
    # ``BaseModel.construct`` already exists.
    model_config = ConfigDict(populate_by_name=True)

    schema_version: int = SCHEMA_VERSION
    strategy_id: str
    name: str
    track: Track
    universe: List[str]  # the TRADED instruments — must be tradable (core.universe)
    # Instruments used only as signal inputs (never traded); may be non-tradable.
    signal_inputs: List[str] = Field(default_factory=list)
    entrypoint: Optional[
        str
    ] = None  # "package.module:function"; v2 defaults to composite
    params: Dict[str, Any] = Field(default_factory=dict)
    rebalance: RebalanceSpec = Field(default_factory=RebalanceSpec)
    cost_model: CostModelSpec = Field(default_factory=CostModelSpec)
    data_requirements: List[DataRequirement] = Field(default_factory=list)
    benchmark: Optional[str] = None
    naive_baseline: Optional[str] = None
    # WP-5.1: a mix (ticker -> weight) the review replays vol-matched to the book
    # (benchmark_portfolio.json); tickers are loaded like the benchmark, never traded.
    benchmark_portfolio: Optional[Dict[str, float]] = None
    backtest_start: Optional[str] = None  # ISO date
    backtest_end: Optional[str] = None  # ISO date
    n_trials: int = 1  # declared strategy variations tried — feeds DSR honestly
    # Pre-declared on the idea card; selects the DSR gate (factory_config), and from
    # review rule set 4 on the minimum-backtest-length gate's confidence too (G124):
    # documented (>= 2 independent OOS studies) or novel. Never changed after the fact.
    evidence_tier: Literal["documented", "novel"] = "novel"
    # Idea cards this strategy implements (knowledge/reports/IDEAS.md ids); metadata,
    # not part of the economic spec hash.
    idea_ids: List[str] = Field(default_factory=list)
    promotion_rules: PromotionRules = Field(default_factory=PromotionRules)
    proposal_path: Optional[str] = None
    author: str = ""
    created: Optional[date] = None
    description: str = ""
    # DX16: rationale, what it earns, when it fails; not in the spec hash
    thesis: Optional[Thesis] = None
    # UP-6 (DX40): universe members that are futures roots (contracts.yaml), traded
    # margined in research books only. Named explicitly because a root can share a
    # ticker with an ETF (SIL). Needs ``research_only``; in the spec hash when set.
    futures_roots: List[str] = Field(default_factory=list)
    # A research-only book: verdict RESEARCH_ONLY, never promoted past candidate
    # (the pool refuses, fail closed). Metadata, not in the spec hash.
    research_only: bool = False
    # UP-26 (DX50): the review rule set this book is judged under (factory_config
    # ``gate_rules.review``). 1 = the rules in force until DX50. A new spec must declare
    # the config's current set; a spec keeps its set for life, so its recorded runs
    # replay to their verdicts. In the spec hash when > 1.
    gate_rules: int = 1
    # G184 (DX144, DX159): the tradable universe this book is checked against
    # (factory_config ``universe_rules``). 1 = the universe in force until DX159. Kept for
    # life and in the spec hash when > 1, exactly as ``gate_rules``.
    universe_rules: int = 1
    # DX163: how a leveraged or inverse product's costs are modelled, by ticker
    # (alpha_research/factory/friction.py). In the spec hash when declared.
    friction: FrictionMap = Field(default_factory=dict)
    # v2 composite blocks (WP-2.3); absent on v1 manifests
    signals: List[SignalRef] = Field(default_factory=list)
    combine: Optional[CombineSpec] = None
    construction: Optional[ConstructSpec] = Field(None, alias="construct")

    @model_validator(mode="after")
    def _check_futures(self) -> "StrategyManifest":
        if not self.futures_roots:
            return self
        if not self.research_only:  # fail closed: no futures book without the flag
            raise ValueError(
                "futures_roots needs research_only: true (UP-6, DX40: futures are "
                "research-only until Phase 6)"
            )
        stray = sorted(set(self.futures_roots) - set(self.universe))
        if stray:
            raise ValueError(f"futures_roots must be in the universe: {stray}")
        from alpha_research.quant_data.futures.spec import load_specs

        unknown = sorted(set(self.futures_roots) - set(load_specs()))
        if unknown:
            raise ValueError(f"futures_roots not in contracts.yaml: {unknown}")
        return self

    @model_validator(mode="after")
    def _check_composite(self) -> "StrategyManifest":
        if self.construction is None:
            if self.signals or self.combine is not None:
                raise ValueError("signals/combine need a construct block (manifest v2)")
            if not self.entrypoint:
                raise ValueError("entrypoint is required without a construct block")
            return self
        self.schema_version = max(self.schema_version, 2)
        if not self.entrypoint:
            self.entrypoint = COMPOSITE_ENTRYPOINT
        if self.construction.method != "risk_parity" and not self.signals:
            raise ValueError(
                f"construct method '{self.construction.method}' needs signals"
            )
        # every component signal is a trial; choosing IC weights is one more
        floor = len(self.signals) + (
            1
            if self.combine is not None and self.combine.method == "ic_weighted"
            else 0
        )
        if self.n_trials < floor:
            raise ValueError(
                f"n_trials {self.n_trials} < {floor}: each component signal (and an "
                "ic_weighted combination) counts as a trial"
            )
        unknown = set(self.construction.cash_instruments) - set(self.universe)
        if unknown:
            raise ValueError(
                f"cash_instruments must be in the universe: {sorted(unknown)}"
            )
        return self

    @property
    def is_composite(self) -> bool:
        return self.construction is not None

    def runner_params(
        self, overrides: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """What the weights function receives: ``params`` (+ the v2 blocks for a composite)."""
        params = {**self.params, **(overrides or {})}
        if not self.is_composite:
            return params
        return {
            "signals": [s.model_dump(mode="json") for s in self.signals],
            "combine": self.combine.model_dump(mode="json") if self.combine else None,
            "construct": self.construction.model_dump(mode="json"),
            "rebalance": self.rebalance.frequency,
            **params,
        }

    @field_validator("strategy_id")
    @classmethod
    def _check_strategy_id(cls, v: str) -> str:
        if not _STRATEGY_ID_RE.match(v):
            raise ValueError(
                f"strategy_id must be a lowercase slug ([a-z0-9_]), got '{v}'"
            )
        return v

    @field_validator("entrypoint")
    @classmethod
    def _check_entrypoint(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not _ENTRYPOINT_RE.match(v):
            raise ValueError(
                f"entrypoint must look like 'package.module:function', got '{v}'"
            )
        return v

    @field_validator("universe")
    @classmethod
    def _check_universe(cls, v: List[str]) -> List[str]:
        if not v:
            raise ValueError("universe must not be empty")
        if len(set(v)) != len(v):
            raise ValueError("universe contains duplicate tickers")
        return v

    @field_validator("n_trials")
    @classmethod
    def _check_n_trials(cls, v: int) -> int:
        if v < 1:
            raise ValueError("n_trials must be >= 1")
        return v

    @field_validator("gate_rules", "universe_rules")
    @classmethod
    def _check_gate_rules(cls, v: int) -> int:
        if v < 1:
            raise ValueError("gate_rules and universe_rules must be >= 1")
        return v

    @property
    def trade_universe(self) -> List[str]:
        """Instruments the strategy trades (alias of ``universe``)."""
        return list(self.universe)

    # ------------------------------------------------------------------
    # IO + entrypoint resolution
    # ------------------------------------------------------------------

    def resolve_entrypoint(self) -> Callable:
        """Import and return the weights function declared in ``entrypoint``."""
        module_name, func_name = self.entrypoint.split(":")
        module = importlib.import_module(module_name)
        func = getattr(module, func_name, None)
        if func is None or not callable(func):
            raise ImportError(
                f"entrypoint '{self.entrypoint}' did not resolve to a callable"
            )
        return func

    def to_yaml(self) -> str:
        data = self.model_dump(mode="json", by_alias=True)
        if data.get("thesis") is None:
            data.pop("thesis", None)
        if not data.get("futures_roots"):  # keep ETF manifests as they were written
            data.pop("futures_roots", None)
        if not data.get("research_only"):
            data.pop("research_only", None)
        if (
            data.get("gate_rules") == 1
        ):  # rule set 1 manifests stay as they were written
            data.pop("gate_rules")
        if data.get("universe_rules") == 1:
            data.pop("universe_rules")
        if not data.get("friction"):
            data.pop("friction", None)
        return yaml.dump(data, default_flow_style=False, sort_keys=False)

    def save(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.to_yaml())
        return path


def load_manifest(path: str | Path) -> StrategyManifest:
    """Load and validate a manifest YAML file."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Manifest not found: {path}")
    raw = yaml.safe_load(path.read_text())
    if not isinstance(raw, dict):
        raise ValueError(f"Manifest {path} did not parse to a mapping")
    return StrategyManifest.model_validate(raw)


__all__ = [
    "SCHEMA_VERSION",
    "Track",
    "ExecutionConvention",
    "RebalanceSpec",
    "CostModelSpec",
    "DataRequirement",
    "PromotionRules",
    "SignalRef",
    "CombineSpec",
    "ConstructSpec",
    "COMPOSITE_ENTRYPOINT",
    "StrategyManifest",
    "load_manifest",
]
