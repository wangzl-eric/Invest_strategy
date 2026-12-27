"""Loader for ``alpha_research/research/factory/factory_config.yaml`` (WP-0.3).

The YAML is the single source of truth for every gate, threshold and limit
(owner-only edits, each with a research tracker entry). The review pipeline reads
its candidate->paper gates, kill thresholds and iteration cap from here; a
strategy manifest may TIGHTEN a gate but never loosen it (``effective_gates``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Optional

import yaml

from core.paths import repo_root
from core.universe import UNIVERSE_RULES_V1, UniverseRules, load_products

CONFIG_PATH = (
    repo_root() / "alpha_research" / "research" / "factory" / "factory_config.yaml"
)
EVIDENCE_TIERS = ("documented", "novel")
BASELINE_RULES = ("ic_and_spanning", "spanning_only", "spanning_joint")
IC_TSTAT_METHODS = ("newey_west_lag_h", "newey_west_andrews")
COST_MODELS = ("flat", "etf_measured")
DRAWDOWN_RULES = ("absolute", "relative_long_only")
DRAWDOWN_REFERENCES = ("equal_weight_baseline", "benchmark")
MIN_LENGTH_CONFIDENCES = ("fixed_95", "evidence_tier")
# screen rule set 4 and review rule set 5 (DX195, G300); the first of each is what every
# earlier set does
CASH_ACCRUALS = ("days_360", "sessions_252")
SWITCH_RULES = (None, "spanning_joint_with_ungated")
ZERO_TARGETS = ("band_edge", "full_exit")
OWN_TRIES = ("as_recorded", "count_only")
EW_BASELINES = ("all_columns", "listed_only")
#: every key a set of ``universe_rules.sets`` must carry (G184)
UNIVERSE_SET_KEYS = (
    "local_list",
    "etf_long_only",
    "fastest_rebalance",
    "outside_core_pool",
    "leveraged_needs_friction",
    "signal_only",
)


class FactoryConfigError(ValueError):
    """factory_config.yaml is missing a required key or has the wrong version."""


# ---------------------------------------------------------------------------
# Rule sets (UP-26, DX50)
#
# How a result is judged is part of the test: a spec or a pool manifest declares the
# rule set it is judged under (``gate_rules``, default 1) and keeps it for life, so a
# recorded run replays to the same verdict after the rules change. Set 1 is the rules
# in force until DX50 and needs no config. Later sets live in factory_config.yaml
# (``gate_rules``); a set is frozen once a run is recorded under it.
# ---------------------------------------------------------------------------


def _number(name: str, value: Any, *, optional: bool = False) -> None:
    """A rule-set value that is compared with a statistic must be a real number."""
    if value is None and optional:
        return
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise FactoryConfigError(f"{name} must be a number, got {value!r}")
    if value != value:  # NaN compares false with everything: every gate would fail open
        raise FactoryConfigError(f"{name} must be a number, got NaN")


@dataclass(frozen=True)
class ScreenRules:
    """How the quick screen judges a spec. The defaults are rule set 1."""

    version: int = 1
    # time-series scope: a baseline is beaten on IC *and* spanning alpha (set 1), or on
    # spanning alpha alone — a timing edge carries none of the drift a long baseline earns.
    # ``spanning_only`` reads the alpha against each baseline on its own; ``spanning_joint``
    # reads one alpha, against all the baselines together (a book's passive market
    # exposure is then priced by whichever baseline holds it, so the alpha of a score
    # that is long most of the time and has no timing skill is zero on average)
    time_series_baseline_rule: str = "ic_and_spanning"
    # the spanning alpha t must be above this (time-series scope): against each baseline
    # (``ic_and_spanning``, ``spanning_only``) or against them together (``spanning_joint``)
    time_series_spanning_min_tstat: float = 0.0
    # BH-adjusted p ceiling for a time-series spec (None: quick_screen.bh_adjusted_p_max)
    time_series_bh_adjusted_p_max: Optional[float] = None
    # how the Newey-West lag of the IC t-stat is chosen
    ic_tstat_method: str = "newey_west_lag_h"
    # second significance gate: the t of the non-overlapping subsample (None: reported only)
    nonoverlap_tstat_min: Optional[float] = None
    # --- how the books are costed (UP-29, DX95; None / "flat": as in sets 1 and 2) ---
    # No-trade band on every book the battery costs, as a fraction of an equal slot:
    # b_t = no_trade_band / n_t (n_t = instruments with a valid open-to-open return).
    # On a rebalance day a holding more than b_t from its target trades to the band's
    # edge, else it does not trade; the book starts flat.
    no_trade_band: Optional[float] = None
    # "flat": the battery's one cost for every instrument (5 bp). "etf_measured": each
    # ETF's own one-way cost from the dated table (alpha_research/backtests/costs/
    # screen_costs.py): half its spread plus IBKR tiered fees on the design capital over
    # the spec's instruments, never below ``cost_floor_bps``; an ETF missing from the
    # table pays ``cost_missing_bps``. A futures spec keeps the flat cost.
    cost_model: str = "flat"
    cost_floor_bps: Optional[float] = None
    cost_missing_bps: Optional[float] = None
    # The net results at this multiple of the charged cost, shown beside the 1x line and
    # never gated (None: no stress line)
    cost_stress_multiple: Optional[float] = None
    # --- DX195 (screen rule set 4; each default is what sets 1 to 3 do) ---
    # The share of the annual T-bill rate (DTB3) one session earns or pays.
    # ``days_360``: 1/360 of it, so a year of 252 sessions collects about 7/10 of the
    # rate. ``sessions_252``: 1/252, the whole rate in a year, the review's formula.
    cash_accrual: str = "days_360"
    # A score that is an older score plus a switch must also beat the same score without
    # the switch. ``spanning_joint_with_ungated``: a spec declares ``switch.ungated``,
    # the screen builds that score and its book itself and adds it to the baselines, and
    # the one spanning alpha against all of them together (t above
    # ``switch_spanning_min_tstat``) replaces the per-baseline rule for that spec; a
    # cross-sectional spec whose whole book goes empty without that block is refused.
    switch_rule: Optional[str] = None
    switch_spanning_min_tstat: Optional[float] = None
    # What the no-trade band does with a target of exactly zero. ``band_edge``: the
    # holding trades only to the band's edge and keeps about a band's width.
    # ``full_exit``: it is sold in full that day (the instrument must have a price).
    zero_target: str = "band_edge"
    # How earlier looks and tests of the same card enter the family's BH adjustment.
    # ``as_recorded``: with their p-values. ``count_only``: counted as tries with p = 1,
    # so they raise the number of tests and never lower the bar.
    own_tries: str = "as_recorded"

    def __post_init__(self) -> None:
        if self.time_series_baseline_rule not in BASELINE_RULES:
            raise FactoryConfigError(
                f"time_series_baseline_rule must be one of {BASELINE_RULES}, "
                f"got {self.time_series_baseline_rule!r}"
            )
        if self.ic_tstat_method not in IC_TSTAT_METHODS:
            raise FactoryConfigError(
                f"ic_tstat_method must be one of {IC_TSTAT_METHODS}, got {self.ic_tstat_method!r}"
            )
        _number("time_series_spanning_min_tstat", self.time_series_spanning_min_tstat)
        _number("nonoverlap_tstat_min", self.nonoverlap_tstat_min, optional=True)
        p = self.time_series_bh_adjusted_p_max
        _number("time_series_bh_adjusted_p_max", p, optional=True)
        if p is not None and not 0.0 < p < 1.0:
            raise FactoryConfigError(
                f"time_series_bh_adjusted_p_max must be in (0, 1), got {p}"
            )
        band = self.no_trade_band
        _number("no_trade_band", band, optional=True)
        if band is not None and not 0.0 < band < 1.0:
            raise FactoryConfigError(
                f"no_trade_band is a fraction of an equal slot in (0, 1), got {band}"
            )
        if self.cost_model not in COST_MODELS:
            raise FactoryConfigError(
                f"cost_model must be one of {COST_MODELS}, got {self.cost_model!r}"
            )
        for name in ("cost_floor_bps", "cost_missing_bps", "cost_stress_multiple"):
            v = getattr(self, name)
            _number(name, v, optional=True)
            if v is not None and v <= 0:
                raise FactoryConfigError(f"{name} must be above 0, got {v}")
        measured = self.cost_model == "etf_measured"
        for name in ("cost_floor_bps", "cost_missing_bps"):
            if measured and getattr(self, name) is None:
                raise FactoryConfigError(f"cost_model etf_measured needs {name}")
            if not measured and getattr(self, name) is not None:
                raise FactoryConfigError(
                    f"{name} applies to cost_model etf_measured only"
                )
        for name, allowed in (
            ("cash_accrual", CASH_ACCRUALS),
            ("switch_rule", SWITCH_RULES),
            ("zero_target", ZERO_TARGETS),
            ("own_tries", OWN_TRIES),
        ):
            if getattr(self, name) not in allowed:
                raise FactoryConfigError(
                    f"{name} must be one of {allowed}, got {getattr(self, name)!r}"
                )
        t = self.switch_spanning_min_tstat
        _number("switch_spanning_min_tstat", t, optional=True)
        if (self.switch_rule is None) != (t is None):
            raise FactoryConfigError(
                "switch_rule and switch_spanning_min_tstat are set together or not at all"
            )

    @property
    def cash_days(self) -> int:
        """The T-bill rate is divided by this to give one session's cash return."""
        return 252 if self.cash_accrual == "sessions_252" else 360

    def baseline_rule(self, scope: str) -> str:
        return (
            self.time_series_baseline_rule
            if scope == "time_series"
            else "ic_and_spanning"
        )

    def spanning_min_tstat(self, scope: str) -> float:
        return self.time_series_spanning_min_tstat if scope == "time_series" else 0.0

    def p_max(self, scope: str, default: float) -> float:
        p = self.time_series_bh_adjusted_p_max
        return float(p) if scope == "time_series" and p is not None else default


@dataclass(frozen=True)
class ReviewRules:
    """How the review applies its kill thresholds. The defaults are rule set 1."""

    version: int = 1
    # How sure the minimum-backtest-length gate must be that the Sharpe beats the best of
    # n_trials lucky tries. ``fixed_95``: 95% whatever the evidence tier (sets 1 and 2).
    # ``evidence_tier``: the tier's own DSR level (``gates.candidate_to_paper.min_dsr``),
    # because the two gates ask one question, once as a probability and once as a length
    # (G124, owner decision DX131).
    min_length_confidence: str = "fixed_95"
    # absolute: max drawdown below ``max_drawdown_limit`` kills (set 1).
    # relative_long_only: a book that is never short is killed only when its drawdown is
    # below the limit *and* more than ``max_excess_drawdown`` deeper than the reference
    # book's over the same days; a book with any short position keeps the absolute rule.
    drawdown_rule: str = "absolute"
    drawdown_reference: str = "equal_weight_baseline"
    max_excess_drawdown: Optional[float] = None
    # Which instruments the equal-weight comparison book splits its money over (DX195,
    # review rule set 5). ``all_columns``: a slot for every instrument of the universe,
    # also before it is listed (that slot earns nothing, not even interest).
    # ``listed_only``: 1/n over the instruments with a price at the rebalance, from the
    # strategy's own first day.
    equal_weight_baseline: str = "all_columns"

    def __post_init__(self) -> None:
        if self.equal_weight_baseline not in EW_BASELINES:
            raise FactoryConfigError(
                f"equal_weight_baseline must be one of {EW_BASELINES}, "
                f"got {self.equal_weight_baseline!r}"
            )
        if self.min_length_confidence not in MIN_LENGTH_CONFIDENCES:
            raise FactoryConfigError(
                f"min_length_confidence must be one of {MIN_LENGTH_CONFIDENCES}, "
                f"got {self.min_length_confidence!r}"
            )
        if self.drawdown_rule not in DRAWDOWN_RULES:
            raise FactoryConfigError(
                f"max_drawdown.rule must be one of {DRAWDOWN_RULES}, got {self.drawdown_rule!r}"
            )
        if self.drawdown_reference not in DRAWDOWN_REFERENCES:
            raise FactoryConfigError(
                f"max_drawdown.reference must be one of {DRAWDOWN_REFERENCES}, "
                f"got {self.drawdown_reference!r}"
            )
        _number(
            "max_drawdown.max_excess_drawdown", self.max_excess_drawdown, optional=True
        )
        if self.drawdown_rule == "relative_long_only":
            x = self.max_excess_drawdown
            if x is None or not -1.0 <= x <= 0.0:
                raise FactoryConfigError(
                    "max_drawdown.max_excess_drawdown must be in [-1, 0] for the relative rule, "
                    f"got {x}"
                )


SCREEN_RULES_V1 = ScreenRules()
REVIEW_RULES_V1 = ReviewRules()


@dataclass(frozen=True)
class FactoryConfig:
    raw: Dict[str, Any] = field(repr=False)

    # ------------------------------------------------------------------
    def _get(self, *keys: str) -> Any:
        node: Any = self.raw
        for k in keys:
            if not isinstance(node, dict) or k not in node:
                raise FactoryConfigError(
                    f"factory_config.yaml missing {'.'.join(keys)}"
                )
            node = node[k]
        return node

    @property
    def version(self) -> int:
        return int(self.raw.get("version", 0))

    # -- candidate -> paper ------------------------------------------------
    def min_psr(self) -> float:
        return float(self._get("gates", "candidate_to_paper", "min_psr"))

    def min_dsr(self, evidence_tier: str = "novel") -> float:
        if evidence_tier not in EVIDENCE_TIERS:
            raise FactoryConfigError(f"unknown evidence tier '{evidence_tier}'")
        return float(self._get("gates", "candidate_to_paper", "min_dsr", evidence_tier))

    def cost_multiplier_survival(self) -> float:
        return float(
            self._get("gates", "candidate_to_paper", "cost_multiplier_survival")
        )

    def max_abs_correlation(self) -> float:
        return float(self._get("gates", "candidate_to_paper", "max_abs_correlation"))

    def spanning_alpha_min_tstat(self) -> float:
        return float(
            self._get("gates", "candidate_to_paper", "spanning_alpha_min_tstat")
        )

    def risk_free_series(self) -> str:
        return str(self._get("costs", "risk_free_series"))

    def default_cost_model(self) -> str:
        return str(self._get("costs", "default_model"))

    def design_capital(self) -> float:
        return float(self._get("capital", "design"))

    def first_live_capital(self) -> float:
        return float(self._get("capital", "first_live"))

    def report_levels(self) -> list:
        return [float(x) for x in self._get("capital", "report_levels")]

    def financing_spread(self) -> float:
        return float(self._get("costs", "financing_spread"))

    def no_trade_band_weight(self) -> Optional[float]:
        """``execution.no_trade_band_weight`` (per name), or None when unset."""
        value = (self.raw.get("execution") or {}).get("no_trade_band_weight")
        return None if value is None else float(value)

    # -- kill / rigor --------------------------------------------------------
    def kill_thresholds(self) -> Dict[str, float]:
        return {k: float(v) for k, v in self._get("gates", "kill_thresholds").items()}

    def iteration_cap(self) -> int:
        return int(self._get("rigor", "iteration_cap_formal_runs"))

    def embargo_months(self) -> int:
        return int(self._get("rigor", "embargo_months"))

    def exploratory_cutoff(self) -> Optional[str]:
        """``rigor.exploratory_cutoff`` (ISO date, DX42), or None for the legacy rolling embargo."""
        value = (self.raw.get("rigor") or {}).get("exploratory_cutoff")
        return None if value in (None, "") else str(value)

    # -- quick screen (signals) ---------------------------------------------
    def quick_screen_p_max(self) -> float:
        return float(self._get("quick_screen", "bh_adjusted_p_max"))

    def quick_screen_baselines(self) -> list:
        return list(self._get("quick_screen", "must_beat_baselines"))

    # -- rule sets (UP-26, DX50) ---------------------------------------------
    def _rule_block(self, kind: str) -> Dict[str, Any]:
        top = self.raw.get("gate_rules") or {}
        if not isinstance(top, dict):
            raise FactoryConfigError("factory_config.yaml gate_rules must be a mapping")
        block = top.get(kind) or {}
        if not isinstance(block, dict):
            raise FactoryConfigError(
                f"factory_config.yaml gate_rules.{kind} must be a mapping"
            )
        return block

    def _rule_sets(self, kind: str) -> Dict[int, Any]:
        """The rule sets factory_config.yaml defines for ``kind`` (set 1 is not one of them)."""
        sets = self._rule_block(kind).get("sets") or {}
        if not isinstance(sets, dict):
            raise FactoryConfigError(f"gate_rules.{kind}.sets must be a mapping")
        out: Dict[int, Any] = {}
        for key, value in sets.items():
            try:
                version = int(key)
            except (TypeError, ValueError):
                raise FactoryConfigError(
                    f"gate_rules.{kind}.sets: {key!r} is not a rule set number"
                ) from None
            if version <= 1:
                raise FactoryConfigError(
                    f"gate_rules.{kind}.sets.{key}: rule set 1 is the rules in force until "
                    "DX50 and cannot be redefined; later sets start at 2"
                )
            if not isinstance(value, dict):
                raise FactoryConfigError(
                    f"gate_rules.{kind}.sets.{key} must be a mapping"
                )
            out[version] = value
        return out

    def rule_set_versions(self, kind: str) -> list:
        """Every rule set a spec of ``kind`` ("screen" | "review") may declare."""
        return [1] + sorted(self._rule_sets(kind))

    def _rule_set(self, kind: str, version: int) -> Dict[str, Any]:
        sets = self._rule_sets(kind)
        raw = sets.get(version)
        if raw is None:
            raise FactoryConfigError(
                f"{kind} rule set {version} is not defined in factory_config.yaml "
                f"(gate_rules.{kind}.sets); defined: {[1] + sorted(sets)}"
            )
        return dict(raw)

    def _current_rules(self, kind: str) -> int:
        raw = self._rule_block(kind).get("current", 1)
        if isinstance(raw, bool) or not isinstance(raw, int) or raw < 1:
            raise FactoryConfigError(
                f"gate_rules.{kind}.current must be a rule set number (>= 1), got {raw!r}"
            )
        v = int(raw)
        if v != 1:
            self._rule_set(kind, v)  # fail fast: the current set must be defined
        return v

    def screen_rules_version(self) -> int:
        """The rule set a newly recorded screen must declare (``signal.yaml`` gate_rules)."""
        return self._current_rules("screen")

    def screen_rules(self, version: int = 1) -> ScreenRules:
        if version == 1:
            return SCREEN_RULES_V1
        raw = self._rule_set("screen", version)
        try:
            return ScreenRules(version=version, **raw)
        except TypeError as exc:
            raise FactoryConfigError(
                f"gate_rules.screen.sets.{version}: {exc}"
            ) from None

    def review_rules_version(self) -> int:
        """The rule set a newly recorded review must declare (pool manifest gate_rules)."""
        return self._current_rules("review")

    def review_rules(self, version: int = 1) -> ReviewRules:
        if version == 1:
            return REVIEW_RULES_V1
        raw = self._rule_set("review", version)
        min_length = raw.pop("min_length_confidence", "fixed_95")
        ew = raw.pop("equal_weight_baseline", "all_columns")
        dd = raw.pop("max_drawdown", None) or {}
        if not isinstance(dd, dict):
            raise FactoryConfigError(
                f"gate_rules.review.sets.{version}.max_drawdown must be a mapping"
            )
        dd = dict(dd)
        if raw:
            raise FactoryConfigError(
                f"gate_rules.review.sets.{version}: unknown keys {sorted(raw)}"
            )
        try:
            return ReviewRules(
                version=version,
                min_length_confidence=min_length,
                equal_weight_baseline=ew,
                drawdown_rule=dd.pop("rule", "absolute"),
                drawdown_reference=dd.pop("reference", "equal_weight_baseline"),
                max_excess_drawdown=dd.pop("max_excess_drawdown", None),
                **dd,
            )
        except TypeError as exc:
            raise FactoryConfigError(
                f"gate_rules.review.sets.{version}.max_drawdown: {exc}"
            ) from None

    # -- tradable universe, by version (G184, DX144/DX159) --------------------
    def _universe_block(self) -> Dict[str, Any]:
        block = self.raw.get("universe_rules") or {}
        if not isinstance(block, dict) or not isinstance(block.get("sets") or {}, dict):
            raise FactoryConfigError(
                "factory_config.yaml universe_rules must be a mapping with `current` "
                "and `sets`"
            )
        return block

    def _universe_sets(self) -> Dict[int, Any]:
        out: Dict[int, Any] = {}
        for key, value in (self._universe_block().get("sets") or {}).items():
            if isinstance(key, bool) or not isinstance(key, int) or key <= 1:
                raise FactoryConfigError(
                    f"universe_rules.sets: {key!r} is not a later version number (version "
                    "1 is the universe in force until DX159 and cannot be redefined)"
                )
            if not isinstance(value, dict):
                raise FactoryConfigError(f"universe_rules.sets.{key} must be a mapping")
            out[key] = value
        return out

    def universe_versions(self) -> list:
        """Every universe version a spec may declare."""
        return [1] + sorted(self._universe_sets())

    def universe_version(self) -> int:
        """The universe a new spec must declare (``universe_rules: N``)."""
        raw = self._universe_block().get("current", 1)
        if isinstance(raw, bool) or not isinstance(raw, int) or raw < 1:
            raise FactoryConfigError(
                f"universe_rules.current must be a version number (>= 1), got {raw!r}"
            )
        if raw not in self.universe_versions():
            raise FactoryConfigError(
                f"universe_rules.current {raw} is not defined; defined: "
                f"{self.universe_versions()}"
            )
        return raw

    def universe_rules(self, version: int = 1) -> UniverseRules:
        if version == 1:
            return UNIVERSE_RULES_V1
        sets = self._universe_sets()
        if version not in sets:
            raise FactoryConfigError(
                f"universe version {version} is not defined in factory_config.yaml "
                f"(universe_rules.sets); defined: {[1] + sorted(sets)}"
            )
        raw, where = dict(sets[version]), f"universe_rules.sets.{version}"
        missing = sorted(set(UNIVERSE_SET_KEYS) - set(raw))
        unknown = sorted(set(raw) - set(UNIVERSE_SET_KEYS))
        if missing or unknown:  # a half-written set must not fall back to a default
            raise FactoryConfigError(
                f"{where}: missing keys {missing}, unknown keys {unknown}"
            )
        for key in ("local_list", "etf_long_only", "leveraged_needs_friction"):
            if not isinstance(raw[key], bool):
                raise FactoryConfigError(f"{where}.{key} must be true or false")
        if raw["fastest_rebalance"] != "daily":
            raise FactoryConfigError(f"{where}.fastest_rebalance must be 'daily'")
        if raw["outside_core_pool"] != "named":
            raise FactoryConfigError(f"{where}.outside_core_pool must be 'named'")
        if not isinstance(raw["signal_only"], list):
            raise FactoryConfigError(f"{where}.signal_only must be a list")
        etps, roots = load_products()
        return UniverseRules(
            version=version,
            local_list=raw["local_list"],
            etf_long_only=raw["etf_long_only"],
            fastest_rebalance=raw["fastest_rebalance"],
            etps=etps,
            leveraged_needs_friction=raw["leveraged_needs_friction"],
            roots=roots,
            signal_only=tuple(str(r).upper() for r in raw["signal_only"]),
        )

    def validate_rule_sets(self) -> None:
        """Every rule set the config defines parses, and the current ones exist.

        Run when the config loads: a typo in a rule set must never surface only when an
        old run is replayed under it.
        """
        self.screen_rules_version(), self.review_rules_version()
        for version in self.rule_set_versions("screen"):
            self.screen_rules(version)
        for version in self.rule_set_versions("review"):
            self.review_rules(version)
        self.universe_version()
        for version in self.universe_versions():
            self.universe_rules(version)

    # -- idea queue (WP-2.4) ------------------------------------------------
    def queue_weights(self) -> Dict[str, float]:
        return {k: float(v) for k, v in self._get("queue_scoring", "weights").items()}

    def queue_data_readiness(self) -> Dict[str, float]:
        raw = self._get("queue_scoring", "data_readiness_values")
        return {k: float(v) for k, v in raw.items()}

    def queue_dispatch_threshold(self) -> float:
        return float(self._get("queue_scoring", "dispatch_threshold"))

    # ------------------------------------------------------------------
    def effective_gates(
        self, rules: Any, evidence_tier: str = "novel"
    ) -> Dict[str, float]:
        """Config gates tightened (never loosened) by a manifest's PromotionRules.

        A rule left as None defers to the config.
        """

        def tighter(cfg_value: float, rule: Any, pick: Any) -> float:
            return cfg_value if rule is None else pick(cfg_value, float(rule))

        return {
            "min_psr": tighter(self.min_psr(), rules.min_psr, max),
            "min_dsr": tighter(self.min_dsr(evidence_tier), rules.min_dsr, max),
            "cost_multiplier_survival": tighter(
                self.cost_multiplier_survival(), rules.cost_multiplier_survival, max
            ),
            "max_abs_correlation": tighter(
                self.max_abs_correlation(), rules.max_abs_correlation, min
            ),
        }


def load_factory_config(path: Optional[Path | str] = None) -> FactoryConfig:
    """Load and minimally validate the factory config (v2 required)."""
    return _load(str(path or CONFIG_PATH))


@lru_cache(maxsize=8)
def _load(path: str) -> FactoryConfig:
    p = Path(path)
    if not p.exists():
        raise FactoryConfigError(f"factory config not found: {p}")
    cfg = FactoryConfig(raw=yaml.safe_load(p.read_text()) or {})
    if cfg.version < 2:
        raise FactoryConfigError(
            f"factory_config.yaml version {cfg.version} < 2 (v2 required)"
        )
    # fail fast on the keys the review depends on
    cfg.min_psr(), cfg.min_dsr("novel"), cfg.min_dsr("documented")
    cfg.cost_multiplier_survival(), cfg.max_abs_correlation()
    cfg.kill_thresholds(), cfg.iteration_cap(), cfg.embargo_months()
    cfg.validate_rule_sets()
    return cfg


__all__ = [
    "CONFIG_PATH",
    "EVIDENCE_TIERS",
    "REVIEW_RULES_V1",
    "ReviewRules",
    "SCREEN_RULES_V1",
    "ScreenRules",
    "FactoryConfig",
    "FactoryConfigError",
    "load_factory_config",
]
