"""Loader for ``alpha_research/research/factory/factory_config.yaml`` (WP-0.3).

The YAML is the single source of truth for every gate, threshold and limit
(owner-only edits, each with a STRATEGY_TRACKER entry). The review pipeline reads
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

CONFIG_PATH = (
    repo_root() / "alpha_research" / "research" / "factory" / "factory_config.yaml"
)
EVIDENCE_TIERS = ("documented", "novel")


class FactoryConfigError(ValueError):
    """factory_config.yaml is missing a required key or has the wrong version."""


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
    return cfg


__all__ = [
    "CONFIG_PATH",
    "EVIDENCE_TIERS",
    "FactoryConfig",
    "FactoryConfigError",
    "load_factory_config",
]
