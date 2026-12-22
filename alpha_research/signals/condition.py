"""Conditional screen: does X improve Y when used as a gate? (WP-2.2c, 2026-10-24)

Owner decision 2026-10-24: a factor that fails as a standalone return predictor may
still help indirectly, as a gate or conditioner on another signal or book. Track A is the
case: the trend signals failed the IC screen against drift, yet gating a risk-parity book
on them cut its crisis-month losses — and only that part survived matching the books'
volatility (the drawdown cut was just cash). This module makes that a repeatable,
multiplicity-honest test.

    python -m alpha_research.signals condition <condition.yaml>

A :class:`ConditionSpec` names

* the **base Y** — a ``signal.yaml`` (``base.kind: signal``) or a composite book
  (``base.kind: book``: universe + ``construct`` block, as the composite runner takes);
* the **conditioner X** — registered signals combined into one forecast (``ew_z`` or
  ``raw``), plus a **gating rule** turning it into a gate in [0, 1]:
  ``scale`` → ``(clip(x, floor, cap) − floor) / (cap − floor)``; ``threshold`` →
  ``when_true`` where ``x > level`` (or ``< level``), ``when_false`` elsewhere;
* the **primary metric**, declared up front:

  - signals: ``delta_ic`` — the daily gated-minus-ungated IC at Y's primary horizon on
    the same dates (a date the gate switches fully off counts as IC 0: the book is flat),
    Newey-West t with lag = horizon;
  - books: ``crisis_month_mean`` — gated minus ungated mean return in the worst
    ``crisis_quantile`` of 60/40 months, **at matched volatility** (one-sided paired t
    over those months), or ``sharpe`` — the Newey-West t of the daily difference of the
    vol-matched excess returns. Max drawdown is always reported but cannot be primary
    (it has no sampling distribution worth a p-value).

Vol matching de-levers the riskier book into cash (``k·r + (1−k)·rf``, ``k`` = ratio of
full-sample vols, never > 1): drawdown and crisis numbers are compared at equal risk.
Both raw and vol-matched numbers are reported.

Multiplicity: each conditional test is **one trial in Y's family** of the signal ledger
(``signal_id`` = ``condition_id``, which must start ``cond_``), so the family's
Benjamini–Hochberg pass counts it beside Y's own screens. PASS = BH-adjusted p ≤
``quick_screen.bh_adjusted_p_max`` and a positive primary delta. The spec file (and a
signal base's ``signal.yaml``) must be committed and unmodified before a recorded run;
the commit and the file sha256 are stored with the result. A recorded run also needs a
``clear`` pre-check beside the spec (``precheck.json``, UP-15 Check A); without one it is
refused before anything reaches the ledger. The research clock is the embargo cutoff at
the latest, exactly as in the quick screen.

Write-back to X's IDEAS cards is behind ``--writeback`` (off by default): the card grammar
knows only PASS / FAIL / PROVISIONAL screen verdicts, and a conditional PASS must not
move X's own lifecycle status, so the line is written as PROVISIONAL with the
conditional verdict in its summary until the card grammar gets a conditional line type.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import subprocess
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Union

import numpy as np
import pandas as pd
import yaml
from pydantic import BaseModel, Field, field_validator, model_validator
from scipy import stats

from alpha_research.factory.config import load_factory_config
from alpha_research.factory.friction import FrictionMap, friction_spec
from alpha_research.factory.universe import require_current_universe
from alpha_research.portfolio import combine as comb
from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle, load_bundle
from alpha_research.signals.evaluate import (
    MissingData,
    daily_ic,
    forward_excess_returns,
    hac_mean_test,
    ic_summary,
    label_index,
    label_rf,
    require_traded_prices,
    risk_free_daily,
)
from alpha_research.signals.ledger import SignalLedger
from alpha_research.signals.registry import (
    compute_scores,
    load_builtin,
    resolve_signal_fn,
)
from alpha_research.signals.spec import (
    HORIZONS,
    SignalInput,
    SignalManifest,
    load_signal_manifest,
)
from alpha_research.signals.thesis import Thesis
from core.paths import repo_root

log = logging.getLogger(__name__)

SCHEMA_VERSION = 1
TRADING_DAYS = 252
BOOK_HORIZON = 21  # books are judged on monthly returns; the ledger needs a horizon
SIGNAL_METRICS = ("delta_ic",)
BOOK_METRICS = ("crisis_month_mean", "sharpe")
_ID_RE = re.compile(r"^cond_[a-z0-9_]+$")
_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_]*$")


class SpecNotCommitted(RuntimeError):
    """A recorded conditional run needs its spec committed (pre-registration)."""


# ---------------------------------------------------------------------------
# Spec
# ---------------------------------------------------------------------------


class GateRule(BaseModel):
    type: Literal["scale", "threshold"]
    floor: float = 0.0  # scale
    cap: float = 2.0  # scale
    level: Optional[float] = None  # threshold
    direction: Literal["above", "below"] = "above"  # threshold: x > level / x < level
    when_true: float = 0.0  # threshold: gate where the condition holds
    when_false: float = 1.0

    @model_validator(mode="after")
    def _check(self) -> "GateRule":
        if self.type == "scale" and not self.cap > self.floor:
            raise ValueError("scale gate needs cap > floor")
        if self.type == "threshold" and self.level is None:
            raise ValueError("threshold gate needs a level")
        for v in (self.when_true, self.when_false):
            if not 0.0 <= v <= 1.0:
                raise ValueError("threshold gate values must lie in [0, 1]")
        return self


class SignalRef(BaseModel):
    signal: str
    params: Dict[str, Any] = Field(default_factory=dict)


class Conditioner(BaseModel):
    """X: registered signals → one forecast → a gate."""

    signals: List[SignalRef]
    combine: Literal["ew_z", "raw"] = "ew_z"
    cap: float = 2.0  # ew_z clip
    inputs: List[SignalInput] = Field(default_factory=list)  # beyond Y's own
    broadcast: Optional[str] = None  # one column of X gates every instrument
    # gate only these columns of Y (e.g. the bond leg of a 60/40 book); the rest keep
    # gate 1. Empty = gate every column (the original behaviour).
    gated_instruments: List[str] = Field(default_factory=list)
    rule: GateRule

    @model_validator(mode="after")
    def _check(self) -> "Conditioner":
        if not self.signals:
            raise ValueError("conditioner needs at least one signal")
        if self.combine == "raw" and len(self.signals) != 1:
            raise ValueError("combine 'raw' takes exactly one signal")
        self.gated_instruments = [str(t).upper() for t in self.gated_instruments]
        return self


class SignalBase(BaseModel):
    kind: Literal["signal"]
    manifest: str  # repo-relative path to Y's signal.yaml


class BookBase(BaseModel):
    kind: Literal["book"]
    family: str  # Y's family in the signal ledger
    universe: List[str]
    construct: Dict[str, Any]
    signals: List[Dict[str, Any]] = Field(default_factory=list)  # composite signals
    combine: Dict[str, Any] = Field(default_factory=dict)
    rebalance: str = "monthly"
    cash_instruments: List[str] = Field(default_factory=list)
    crisis_benchmark: Dict[str, float] = Field(
        default_factory=lambda: {"SPY": 0.6, "IEF": 0.4}
    )
    cost_model: str = "ibkr_tiered"
    slippage_bps: float = 5.0

    @field_validator("family")
    @classmethod
    def _slug(cls, v: str) -> str:
        if not _SLUG_RE.match(v):
            raise ValueError(f"family must be a lowercase slug, got '{v}'")
        return v

    @field_validator("universe", "cash_instruments")
    @classmethod
    def _upper(cls, v: List[str]) -> List[str]:
        return [str(t).upper() for t in v]


class ConditionSpec(BaseModel):
    schema_version: int = SCHEMA_VERSION
    condition_id: str
    idea_ids: List[str] = Field(default_factory=list)  # X's cards
    evidence_tier: Literal["documented", "novel"] = "novel"
    base: Union[SignalBase, BookBase] = Field(discriminator="kind")
    conditioner: Conditioner
    primary_metric: Literal["delta_ic", "crisis_month_mean", "sharpe"]
    crisis_quantile: float = 0.10
    n_trials: int = 1  # conditional variants of this X on this Y considered (a floor)
    # G184: the tradable universe of a new condition (factory_config ``universe_rules``).
    # A signal base keeps the universe its own recorded spec ran on.
    universe_rules: int = 1
    # DX163: for a book base (a signal base declares its own); in the hash when declared
    friction: FrictionMap = Field(default_factory=dict)
    start: Optional[str] = None
    author: str = ""
    created: Optional[date] = None
    description: str = ""
    thesis: Optional[Thesis] = None  # DX16; not in the spec hash

    @field_validator("condition_id")
    @classmethod
    def _check_id(cls, v: str) -> str:
        if not _ID_RE.match(v):
            raise ValueError(f"condition_id must match 'cond_[a-z0-9_]+', got '{v}'")
        return v

    @field_validator("n_trials", "universe_rules")
    @classmethod
    def _positive(cls, v: int) -> int:
        if v < 1:
            raise ValueError("n_trials and universe_rules must be >= 1")
        return v

    @model_validator(mode="after")
    def _check_metric(self) -> "ConditionSpec":
        allowed = SIGNAL_METRICS if self.base.kind == "signal" else BOOK_METRICS
        if self.primary_metric not in allowed:
            raise ValueError(
                f"primary_metric for a {self.base.kind} base must be one of {allowed}"
            )
        if not 0.0 < self.crisis_quantile < 0.5:
            raise ValueError("crisis_quantile must lie in (0, 0.5)")
        return self

    # -- derived ---------------------------------------------------------
    def base_manifest(self) -> Optional[SignalManifest]:
        if self.base.kind != "signal":
            return None
        base = load_signal_manifest(_repo_path(self.base.manifest))
        if base.fill != "next_open":  # the condition test measures from the next open
            raise ValueError(
                f"base signal {base.signal_id} fills at the {base.fill}: the condition "
                "test is built for the next-open fill"
            )
        return base

    @property
    def family(self) -> str:
        m = self.base_manifest()
        return m.family if m is not None else self.base.family  # type: ignore[union-attr]

    def spec_hash(self) -> str:
        """sha256 of the economic spec: Y (by its own spec hash), X, rule and metric."""
        base = self.base.model_dump(mode="json")
        m = self.base_manifest()
        if m is not None:
            base = {"kind": "signal", "spec_hash": m.spec_hash()}
        cond = self.conditioner.model_dump(mode="json")
        if not cond[
            "gated_instruments"
        ]:  # keeps hashes of specs written before the field
            del cond["gated_instruments"]
        spec = {
            "base": base,
            "conditioner": cond,
            "primary_metric": self.primary_metric,
            "crisis_quantile": self.crisis_quantile,
            "start": self.start,
        }
        if self.universe_rules != 1:
            spec["universe_rules"] = self.universe_rules
        spec.update(friction_spec(self.friction))
        blob = json.dumps(spec, sort_keys=True, default=str)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def load_condition_spec(path: str | Path) -> ConditionSpec:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"condition spec not found: {path}")
    raw = yaml.safe_load(path.read_text())
    if not isinstance(raw, dict):
        raise ValueError(f"condition spec {path} did not parse to a mapping")
    return ConditionSpec.model_validate(raw)


def _repo_path(p: str | Path) -> Path:
    p = Path(p)
    return p if p.is_absolute() else repo_root() / p


# ---------------------------------------------------------------------------
# Pre-registration: the spec is committed before the run
# ---------------------------------------------------------------------------


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=repo_root(), capture_output=True, text=True
    )


def committed(path: str | Path) -> Dict[str, str]:
    """Commit and sha256 of a tracked, unmodified file; raises SpecNotCommitted."""
    path = _repo_path(path).resolve()
    try:
        rel = str(path.relative_to(repo_root().resolve()))
    except ValueError:
        raise SpecNotCommitted(f"{path} is outside the repository") from None
    if _git("ls-files", "--error-unmatch", rel).returncode != 0:
        raise SpecNotCommitted(
            f"{rel} is not committed: commit the spec before the run"
        )
    if _git("diff", "--quiet", "HEAD", "--", rel).returncode != 0:
        raise SpecNotCommitted(f"{rel} has uncommitted changes: commit them first")
    commit = _git("log", "-1", "--format=%H", "--", rel).stdout.strip()
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    return {"path": rel, "commit": commit, "file_sha256": sha}


# ---------------------------------------------------------------------------
# Gates (pure, row-wise: row t uses rows <= t only)
# ---------------------------------------------------------------------------


def gate_from(x: pd.DataFrame, rule: GateRule) -> pd.DataFrame:
    """Map the conditioner forecast to a gate in [0, 1]; NaN where x is NaN."""
    if rule.type == "scale":
        g = (x.clip(rule.floor, rule.cap) - rule.floor) / (rule.cap - rule.floor)
    else:
        hit = x > rule.level if rule.direction == "above" else x < rule.level
        g = pd.DataFrame(
            np.where(hit, rule.when_true, rule.when_false), x.index, x.columns
        )
    return g.where(x.notna())


def conditioner_forecast(cond: Conditioner, bundle: SignalBundle) -> pd.DataFrame:
    """X's combined forecast on ``bundle`` (unshifted, PIT like any signal)."""
    load_builtin()
    scores = {}
    for i, ref in enumerate(cond.signals):
        with trace.prefix(
            f"x{i}.{ref.signal}" if len(cond.signals) > 1 else f"x.{ref.signal}"
        ):
            raw = resolve_signal_fn(ref.signal)(bundle, dict(ref.params))
        if not isinstance(raw, pd.DataFrame) or not isinstance(
            raw.index, pd.DatetimeIndex
        ):
            raise TypeError(f"conditioner signal '{ref.signal}' must return a frame")
        if len(raw) and raw.index[-1] > bundle.research_clock:
            raise ValueError(f"conditioner '{ref.signal}' extends past the clock")
        scores[f"{i}:{ref.signal}"] = raw.astype(float)
    x = (
        next(iter(scores.values()))
        if cond.combine == "raw"
        else comb.ew_z(scores, cond.cap)
    )
    trace.record("conditioner_forecast", x)
    return x


def gate_frame(
    cond: Conditioner, bundle: SignalBundle, columns: List[str]
) -> pd.DataFrame:
    """The gate for every column of Y (broadcast from one X column, or per instrument).

    With ``gated_instruments`` only those columns are gated; the others hold gate 1.
    """
    g = gate_from(conditioner_forecast(cond, bundle), cond.rule)
    targets = list(columns)
    if cond.gated_instruments:
        unknown = sorted(set(cond.gated_instruments) - set(columns))
        if unknown:
            raise MissingData(f"gated_instruments {unknown} are not in Y")
        targets = [c for c in columns if c in cond.gated_instruments]
    if cond.broadcast:
        if cond.broadcast not in g.columns:
            raise MissingData(f"broadcast column '{cond.broadcast}' not in X")
        gated = {c: g[cond.broadcast] for c in targets}
    else:
        missing = sorted(set(targets) - set(g.columns))
        if missing:
            raise MissingData(f"conditioner has no gate for {missing}; use broadcast")
        gated = {c: g[c] for c in targets}
    ones = pd.Series(1.0, index=g.index)
    gate = pd.DataFrame({c: gated.get(c, ones) for c in columns}, index=g.index)
    trace.record("gate", gate)
    return gate


def gated_scores(scores: pd.DataFrame, gate: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """Ungated and gated Y on the same cells: where both Y and the gate are defined."""
    gate = gate.reindex(index=scores.index, columns=scores.columns)
    same = scores.notna() & gate.notna()
    return {"ungated": scores.where(same), "gated": (scores * gate).where(same)}


def _check_inputs(bundle: SignalBundle, inputs: List[SignalInput]) -> None:
    for inp in inputs:
        field = {"etf_bars": "tr_index", "fred": "value", "futures_curve": "carry"}[
            inp.kind
        ]
        try:
            frame = bundle.get(inp.kind, field)
        except KeyError:
            raise MissingData(f"bundle has no {inp.kind} data") from None
        absent = [i for i in inp.ids if i not in frame or frame[i].notna().sum() == 0]
        if absent:
            raise MissingData(
                f"{inp.kind}: no lake rows for {absent} — not screening on a data gap"
            )


# ---------------------------------------------------------------------------
# Signal base: delta IC
# ---------------------------------------------------------------------------


def evaluate_signal(
    spec: ConditionSpec, manifest: SignalManifest, bundle: SignalBundle
) -> Dict[str, Any]:
    universe = list(manifest.target_universe)
    scope, h = manifest.scope, manifest.primary_horizon
    col = "rank_ic" if scope == "cross_sectional" else "ic"
    y = compute_scores(manifest, bundle)
    gate = gate_frame(spec.conditioner, bundle, universe)
    pair = gated_scores(y, gate)
    adj = label_index(bundle, universe, manifest.asset_class).reindex(y.index)
    rf = label_rf(bundle, y.index, manifest.asset_class)

    horizons: Dict[str, Any] = {}
    primary: Dict[str, Any] = {}
    for k in HORIZONS:
        fwd = forward_excess_returns(adj, rf, k)
        ic_u = daily_ic(pair["ungated"], fwd, scope)
        ic_g = daily_ic(pair["gated"], fwd, scope).reindex(ic_u.index)
        ic_g = ic_g.fillna(0.0)  # gate fully off: a flat book carries no information
        diff = (ic_g - ic_u)[col]
        row = {
            "ungated": ic_summary(ic_u, k)[col],
            "gated": ic_summary(ic_g, k)[col],
            "delta": hac_mean_test(diff, k),
        }
        horizons[str(k)] = row
        if k == h:
            primary = row
    d = primary["delta"]
    t_u, t_g = primary["ungated"].get("tstat"), primary["gated"].get("tstat")
    on = gate.reindex(index=y.index, columns=universe).where(y.notna())
    return {
        "primary_horizon": h,
        "gate_statistic": col,
        "primary": {
            "metric": "delta_ic",
            "delta": d.get("mean"),
            "tstat": d.get("tstat"),
            "p_one_sided": d.get("p_one_sided"),
            "n_obs": d.get("n_obs"),
            "ic_ungated": primary["ungated"].get("mean"),
            "ic_gated": primary["gated"].get("mean"),
            "ic_t_ungated": t_u,
            "ic_t_gated": t_g,
            "delta_ic_t": (t_g - t_u) if None not in (t_u, t_g) else None,
        },
        "horizons": horizons,
        "gate": {
            "mean": float(on.stack().mean()),
            "share_fully_off": float((on.max(axis=1) == 0).mean()),
        },
        "sample": {
            "first": str(pair["ungated"].dropna(how="all").index.min().date()),
            "last": str(pair["ungated"].dropna(how="all").index.max().date()),
            "n_instruments": len(universe),
        },
    }


# ---------------------------------------------------------------------------
# Book base: crisis months, drawdown, Sharpe — raw and at matched vol
# ---------------------------------------------------------------------------


def book_weights(spec: ConditionSpec, bundle: SignalBundle) -> Dict[str, Any]:
    """Ungated and gated target weights (unshifted) on the same window.

    The gate multiplies the risky weights on each rebalance row; what it removes goes to
    the cash ETFs. Both books start on the first rebalance row where the ungated book
    holds every instrument and the gate is defined for all of them (same sample).
    """
    from alpha_research.backtests.runners.composite import build_weights
    from alpha_research.portfolio.construct import add_cash

    base: BookBase = spec.base  # type: ignore[assignment]
    uni, cash = list(base.universe), list(base.cash_instruments)
    px = bundle.etf("tr_index").reindex(columns=uni + cash)
    params = {
        "signals": base.signals,
        "combine": base.combine,
        "construct": {**base.construct, "cash_instruments": cash},
        "rebalance": base.rebalance,
    }
    with trace.prefix("base"):
        ungated = build_weights(px, None, params)
    gate = gate_frame(spec.conditioner, bundle, uni)
    rows = ungated.dropna(how="all").index
    g = gate.reindex(rows)
    risky = ungated.loc[rows, uni].fillna(0.0)
    ready = risky.gt(0).all(axis=1) & g.notna().all(axis=1)
    if not ready.any():
        raise MissingData("no rebalance date where the book and the gate are both live")
    start = ready[ready].index[0]
    gated = add_cash(risky * g.fillna(1.0), px, cash).reindex(ungated.index)
    for w in (ungated, gated):
        w.loc[w.index < start] = np.nan
    trace.record("weights_ungated", ungated)
    trace.record("weights_gated", gated)
    return {"ungated": ungated, "gated": gated, "gate": g, "start": start}


def vol_match(r_a: pd.Series, r_b: pd.Series, rf: pd.Series) -> Dict[str, Any]:
    """De-lever the riskier of two return streams into cash so both have equal vol."""
    va, vb = float(r_a.std()), float(r_b.std())
    out = {"a": r_a, "b": r_b, "k": 1.0, "scaled": None}
    if va <= 0 or vb <= 0:
        return out
    if va > vb:
        k = vb / va
        out.update(a=k * r_a + (1 - k) * rf, k=k, scaled="a")
    elif vb > va:
        k = va / vb
        out.update(b=k * r_b + (1 - k) * rf, k=k, scaled="b")
    return out


def _stats(r: pd.Series, rf: pd.Series) -> Dict[str, Optional[float]]:
    ex = r - rf
    eq = (1 + r).cumprod()
    dd = float((eq / eq.cummax() - 1).min())
    years = len(r) / TRADING_DAYS
    cagr = float(eq.iloc[-1] ** (1 / years) - 1) if years > 0 else None
    sd = float(ex.std())
    return {
        "sharpe": float(ex.mean() / sd * np.sqrt(TRADING_DAYS)) if sd > 0 else None,
        "cagr": cagr,
        "vol": float(r.std() * np.sqrt(TRADING_DAYS)),
        "max_drawdown": dd,
    }


def _monthly(r: pd.Series) -> pd.Series:
    return (1 + r).resample(pd.offsets.MonthEnd()).prod() - 1


def _episodes(months: pd.DatetimeIndex) -> int:
    """Runs of crisis months at most one calendar month apart count as one episode."""
    if len(months) == 0:
        return 0
    ords = sorted(m.year * 12 + m.month for m in months)
    return 1 + sum(b - a > 2 for a, b in zip(ords, ords[1:]))


def book_metrics(
    r_ungated: pd.Series,
    r_gated: pd.Series,
    rf: pd.Series,
    bench: pd.Series,
    *,
    crisis_quantile: float,
    primary_metric: str,
) -> Dict[str, Any]:
    """Raw and vol-matched comparison of two daily return streams on common dates."""
    idx = r_ungated.dropna().index.intersection(r_gated.dropna().index)
    ru, rg = r_ungated.loc[idx], r_gated.loc[idx]
    rf = rf.reindex(idx).fillna(0.0)
    vm = vol_match(ru, rg, rf)
    ru_vm, rg_vm = vm["a"], vm["b"]

    mb = _monthly(bench.reindex(idx).fillna(0.0))
    worst = mb[mb <= mb.quantile(crisis_quantile)].index
    m = {
        k: _monthly(v)
        for k, v in {"u": ru, "g": rg, "u_vm": ru_vm, "g_vm": rg_vm}.items()
    }
    crisis = {k: float(v.reindex(worst).mean()) for k, v in m.items()}

    d_crisis = (m["g_vm"] - m["u_vm"]).reindex(worst).dropna()
    n = len(d_crisis)
    if n >= 3 and d_crisis.std() > 0:
        t_c = float(d_crisis.mean() / (d_crisis.std(ddof=1) / np.sqrt(n)))
        p_c = float(stats.t.sf(t_c, df=n - 1))
    else:
        t_c, p_c = None, None
    d_sharpe = hac_mean_test((rg_vm - rf) - (ru_vm - rf), lag=5)

    raw = {"ungated": _stats(ru, rf), "gated": _stats(rg, rf)}
    matched = {"ungated": _stats(ru_vm, rf), "gated": _stats(rg_vm, rf)}
    if primary_metric == "crisis_month_mean":
        primary = {
            "metric": "crisis_month_mean",
            "delta": float(d_crisis.mean()) if n else None,
            "tstat": t_c,
            "p_one_sided": p_c,
            "n_obs": n,
        }
    else:
        primary = {
            "metric": "sharpe",
            "delta": (
                matched["gated"]["sharpe"] - matched["ungated"]["sharpe"]
                if None
                not in (matched["gated"]["sharpe"], matched["ungated"]["sharpe"])
                else None
            ),
            "tstat": d_sharpe.get("tstat"),
            "p_one_sided": d_sharpe.get("p_one_sided"),
            "n_obs": d_sharpe.get("n_obs"),
        }
    worst5 = mb.reindex(worst).nsmallest(5).index
    return {
        "primary": primary,
        "window": [str(idx[0].date()), str(idx[-1].date())] if len(idx) else None,
        "vol_match": {
            "k": vm["k"],
            "de_levered": {"a": "ungated", "b": "gated", None: None}[vm["scaled"]],
        },
        "raw": raw,
        "vol_matched": matched,
        "crisis_months": {
            "quantile": crisis_quantile,
            "n_months": int(len(worst)),
            "n_episodes": _episodes(worst),
            "mean_raw": {"ungated": crisis["u"], "gated": crisis["g"]},
            "mean_vol_matched": {"ungated": crisis["u_vm"], "gated": crisis["g_vm"]},
            "paired_t_vol_matched": t_c,
            "worst_5": {
                str(d.date()): {
                    "benchmark": float(mb[d]),
                    "ungated_vm": float(m["u_vm"].get(d, np.nan)),
                    "gated_vm": float(m["g_vm"].get(d, np.nan)),
                }
                for d in worst5
            },
        },
        "sharpe_difference_test": d_sharpe,
    }


def book_bundle(
    spec: ConditionSpec, clock: pd.Timestamp, settings=None
) -> SignalBundle:
    """The bundle a book-base conditional screen sees at ``clock``."""
    base: BookBase = spec.base  # type: ignore[assignment]
    ids = sorted(
        set(base.universe) | set(base.cash_instruments) | set(base.crisis_benchmark)
    )
    inputs = [
        SignalInput(kind="etf_bars", ids=ids),
        SignalInput(kind="fred", ids=["DTB3"]),
    ]
    return load_bundle(
        inputs + list(spec.conditioner.inputs),
        research_clock=clock,
        start=spec.start or "1990-01-01",
        settings=settings,
    )


def book_backtests(
    spec: ConditionSpec, bundle: SignalBundle, books: Dict[str, Any]
) -> Dict[str, Any]:
    """Backtest the ungated and gated books on the review engine (next-open fills, IBKR
    fees at design capital, cash leg). Returns the two results, the per-session risk-free
    rate, the crisis benchmark's daily return and the price frames the books traded."""
    from alpha_research.backtests.costs.ibkr import IBKRFixedCost
    from alpha_research.review.engine import run_weights_backtest
    from alpha_research.review.pipeline import COST_MODELS

    base: BookBase = spec.base  # type: ignore[assignment]
    cfg = load_factory_config()
    cols = list(base.universe) + list(base.cash_instruments)
    tr = bundle.etf("tr_index")
    adj = bundle.etf("open") * tr / bundle.etf("close")
    rf = risk_free_daily(bundle, tr.index) * 360.0 / TRADING_DAYS  # per session
    fee = COST_MODELS[base.cost_model]
    kw: Dict[str, Any] = {"cost_bps": base.slippage_bps}
    if fee is not None:
        kw["cost_fn"] = IBKRFixedCost(
            nav=cfg.design_capital(), slippage_bps=base.slippage_bps, **fee
        )
    res = {
        name: run_weights_backtest(
            books[name][cols],
            tr[cols],
            shift_bars=1,
            open_prices=adj[cols],
            cash_rate=rf,
            financing_spread=cfg.financing_spread(),
            **kw,
        )
        for name in ("ungated", "gated")
    }
    rets = tr[list(base.crisis_benchmark)].ffill().pct_change(fill_method=None)
    bench = sum(w * rets[t] for t, w in base.crisis_benchmark.items())
    for name, r in res.items():
        trace.record(f"returns_{name}", r.daily_returns)
    trace.record("crisis_benchmark", bench)
    return {
        "results": res,
        "rf": rf,
        "bench": bench,
        "close": tr[cols],
        "open": adj[cols],
    }


def book_result(
    spec: ConditionSpec, books: Dict[str, Any], bt: Dict[str, Any]
) -> Dict[str, Any]:
    """The conditional battery of a book base, from its weights and backtests."""
    base: BookBase = spec.base  # type: ignore[assignment]
    res, rf = bt["results"], bt["rf"]
    out = book_metrics(
        res["ungated"].daily_returns,
        res["gated"].daily_returns,
        rf,
        bt["bench"],
        crisis_quantile=spec.crisis_quantile,
        primary_metric=spec.primary_metric,
    )
    years = len(res["gated"].daily_returns) / TRADING_DAYS
    out["turnover_annual"] = {
        k: float(r.weights.diff().abs().sum(axis=1).sum() / years)
        for k, r in res.items()
    }
    out["gate"] = {"mean": float(books["gate"].loc[books["start"] :].stack().mean())}
    out["start_rule_date"] = str(books["start"].date())
    out["cost_model"] = f"{base.cost_model} + {base.slippage_bps:g} bps slippage"
    return out


def evaluate_book(
    spec: ConditionSpec, bundle: SignalBundle, *, parts: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Weights → backtests → battery. ``parts`` (a dict) receives the books and backtests."""
    books = book_weights(spec, bundle)
    bt = book_backtests(spec, bundle, books)
    if parts is not None:
        parts.update(books=books, backtests=bt)
    return book_result(spec, books, bt)


def condition_raw_sharpe(
    gated: Optional[pd.Series],
    cash: Optional[pd.Series],
    tr: Optional[pd.DataFrame],
) -> Dict[str, Any]:
    """DX93: the gated book against cash, beside a same-beta SPY hold (display only).

    ``gated``: the gated book's daily total returns (cash leg included); None for a
    signal base, which reads IC and has no book. ``tr``: total-return closes holding SPY.
    """
    from alpha_research.backtests.reporting import raw_sharpe as rs

    if gated is None:
        return rs.unavailable(
            "gated signal", "a signal-base conditional screen reads IC, not a book"
        )
    spy = (
        tr["SPY"].ffill().pct_change(fill_method=None)
        if tr is not None and "SPY" in tr.columns
        else None
    )
    return rs.raw_sharpe_line(
        gated, cash, spy, book="gated book, next-open fills, net of costs"
    )


def condition_checks(primary: Dict[str, Any], fdr: Dict[str, Any]) -> Dict[str, Any]:
    """The two pass conditions: BH-adjusted p within the screen gate, and a positive delta."""
    p_max = load_factory_config().quick_screen_p_max()
    delta = primary.get("delta")
    return {
        "fdr": {
            "passed": bool(fdr.get("available") and fdr["bh_adjusted_p"] <= p_max),
            "value": fdr.get("bh_adjusted_p"),
            "threshold": p_max,
        },
        "improves": {"passed": bool(delta is not None and delta > 0), "value": delta},
    }


# ---------------------------------------------------------------------------
# The run
# ---------------------------------------------------------------------------


def require_current_condition_universe(
    spec: ConditionSpec, cfg, ledger: SignalLedger
) -> None:
    """A new condition declares the current universe and its base lies inside it.

    One exception: a signal base with a row in ``ledger`` keeps the universe it ran on
    (DX159). A signal that was never recorded is a new spec, so it is checked as one.
    """
    book = spec.base if spec.base.kind == "book" else None
    require_current_universe(
        spec.condition_id,
        spec.universe_rules,
        config=cfg,
        etfs=[*book.universe, *book.cash_instruments] if book is not None else (),
        frequency=book.rebalance if book is not None else None,
        friction=spec.friction,
    )
    signal = spec.base_manifest()
    if signal is None or ledger.latest(signal.spec_hash()) is not None:
        return
    futures = signal.asset_class == "futures"
    require_current_universe(
        f"{spec.condition_id}: its base signal {signal.signal_id}, never recorded,",
        signal.universe_rules,
        config=cfg,
        etfs=() if futures else signal.target_universe,
        futures=signal.target_universe if futures else (),
        friction=signal.friction,
    )


def condition(
    spec_path: str | Path,
    *,
    clock: Optional[str | pd.Timestamp] = None,
    ledger: Optional[SignalLedger] = None,
    record: bool = True,
    root: Optional[Path] = None,
    settings=None,
    bundle: Optional[SignalBundle] = None,
    require_commit: bool = True,
    precheck=None,
) -> Dict[str, Any]:
    """Run one conditional screen; returns the ``condition_eval.json`` payload.

    With ``record`` the spec needs a ``clear`` pre-check for its current hash (UP-15):
    ``precheck.json`` beside ``spec_path``, or ``precheck=`` (an object or a path).

    With ``record`` a spec whose recorded verdict is PASS is refused before every other
    check (:class:`~alpha_research.signals.ledger.RecordedPass`, owner decision DX52):
    its ledger row and p-value stay as recorded, and a later clock is a diagnostic
    (``python -m alpha_research.signals clock-rerun <spec>``).
    """
    from alpha_research.signals.ledger import recorded_pass_guard
    from alpha_research.signals.precheck import require_clear
    from alpha_research.signals.screen import (
        _precheck_receipt,
        embargo_cutoff,
        embargo_rule,
    )
    from alpha_research.signals.store import DRY_DIR, dry_run_root, signal_runs_root

    spec = load_condition_spec(spec_path)
    ledger = ledger if ledger is not None else SignalLedger()
    guard_error: Optional[str] = None
    if record:  # DX52: a recorded PASS is never tested again as a trial
        guard_error = recorded_pass_guard(ledger, spec.spec_hash(), spec.condition_id)
    if record:  # G184: a new trial trades the current universe
        require_current_condition_universe(spec, load_factory_config(), ledger)
    cleared = (
        require_clear(spec, spec_path=spec_path, precheck=precheck) if record else None
    )
    cfg = load_factory_config()
    cutoff = embargo_cutoff()
    research_clock = pd.Timestamp(clock).normalize() if clock else cutoff
    if research_clock > cutoff:
        raise ValueError(
            f"research clock {research_clock.date()} is inside the embargo "
            f"({embargo_rule(cfg)}, cutoff {cutoff.date()}); conditional screens never see it"
        )
    manifest = spec.base_manifest()
    provenance: Dict[str, Any] = {}
    if record and require_commit:
        provenance["spec"] = committed(spec_path)
        if manifest is not None:
            provenance["base_manifest"] = committed(spec.base.manifest)  # type: ignore[union-attr]
    if record:
        ledger.check_tier(spec.condition_id, spec.evidence_tier)

    if manifest is not None:
        if bundle is None:
            inputs = list(manifest.inputs) + list(spec.conditioner.inputs)
            bundle = load_bundle(
                inputs,
                research_clock=research_clock,
                start=spec.start or manifest.start or "1990-01-01",
                settings=settings,
            )
        else:
            bundle = bundle.truncate(research_clock)
        _check_inputs(bundle, list(manifest.inputs) + list(spec.conditioner.inputs))
        if record:
            require_traded_prices(manifest, bundle)
        result = evaluate_signal(spec, manifest, bundle)
        horizon = manifest.primary_horizon
    else:
        if bundle is None:
            bundle = book_bundle(spec, research_clock, settings)
        else:
            bundle = bundle.truncate(research_clock)
        base: BookBase = spec.base  # type: ignore[assignment]
        _check_inputs(
            bundle,
            [
                SignalInput(
                    kind="etf_bars",
                    ids=base.universe
                    + base.cash_instruments
                    + list(base.crisis_benchmark),
                )
            ]
            + list(spec.conditioner.inputs),
        )
        parts: Dict[str, Any] = {}
        with trace.capture() as traced:
            result = evaluate_book(spec, bundle, parts=parts)
        horizon = BOOK_HORIZON

    primary = result["primary"]
    p = primary.get("p_one_sided")
    family, spec_hash = spec.family, spec.spec_hash()
    fdr: Dict[str, Any] = {"available": False}
    # the recorded-PASS check could not read the ledger: nothing is recorded (DX52)
    ledger_error: Optional[str] = guard_error
    try:
        fdr = {
            "available": True,
            **ledger.bh_adjust(family, spec_hash, p, spec.n_trials),
        }
    except Exception as exc:  # noqa: BLE001 — a broken ledger must not crash the run
        ledger_error = f"{type(exc).__name__}: {exc}"
        log.error("signal ledger unavailable: %s", ledger_error)

    checks = condition_checks(primary, fdr)
    verdict = "PASS" if all(c["passed"] for c in checks.values()) else "FAIL"
    if record and ledger_error is None:
        try:
            ledger.record(
                signal_id=spec.condition_id,
                family=family,
                spec_hash=spec_hash,
                evidence_tier=spec.evidence_tier,
                primary_horizon=horizon,
                research_clock=str(research_clock.date()),
                ic_mean=primary.get("delta"),
                ic_tstat=primary.get("tstat"),
                p_value=p,
                bh_adjusted_p=fdr.get("bh_adjusted_p"),
                n_family_specs=fdr.get("n_family_specs"),
                verdict=verdict,
                idea_ids=",".join(spec.idea_ids),
            )
        except Exception as exc:  # noqa: BLE001
            ledger_error = f"{type(exc).__name__}: {exc}"
            log.error("signal ledger write failed: %s", ledger_error)
    if ledger_error is not None or not record:
        verdict = "PROVISIONAL"

    result.update(
        {
            "condition_id": spec.condition_id,
            "mode": "conditional",
            "base_kind": spec.base.kind,
            "base": (
                {"signal_id": manifest.signal_id, "spec_hash": manifest.spec_hash()}
                if manifest is not None
                else {"family": family, "universe": spec.base.universe}  # type: ignore[union-attr]
            ),
            "conditioner": spec.conditioner.model_dump(mode="json"),
            "verdict": verdict,
            "checks": checks,
            "fdr": fdr,
            "family": family,
            "spec_hash": spec_hash,
            **(
                {"universe_rules": spec.universe_rules}
                if spec.universe_rules > 1
                else {}
            ),
            "n_trials_declared": spec.n_trials,
            "idea_ids": spec.idea_ids,
            "provenance": provenance,
            "precheck": _precheck_receipt(cleared),
            "ledger": {
                "recorded": record and ledger_error is None,
                "error": ledger_error,
            },
            "research_clock": str(research_clock.date()),
            "embargo_cutoff": str(cutoff.date()),
            "screened_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
    )
    if root is None and not result["ledger"]["recorded"]:
        # a run that records nothing leaves a recorded run's saved files alone
        root, kept = dry_run_root(spec.condition_id, spec_hash, ledger)
        if kept is not None:
            log.warning(
                "%s: nothing recorded, files under %s/ (%s)",
                spec.condition_id,
                DRY_DIR,
                kept,
            )
            result["kept_apart"] = {"written_under": DRY_DIR, "reason": kept}
    out = Path(root or signal_runs_root()) / spec.condition_id / spec_hash
    out.mkdir(parents=True, exist_ok=True)
    (out / "condition_eval.json").write_text(
        json.dumps(result, indent=2, default=_json)
    )
    raw: Optional[List[str]] = None
    try:  # DX93: raw Sharpe against cash opens verdict.md; display only
        from alpha_research.backtests.reporting.raw_sharpe import render_markdown

        bt = parts.get("backtests") if manifest is None else None
        raw = render_markdown(
            condition_raw_sharpe(
                bt["results"]["gated"].daily_returns if bt else None,
                bt["rf"] if bt else None,
                bundle.etf("tr_index") if bt else None,
            )
        )
    except Exception as exc:  # noqa: BLE001 — a display line never fails a run
        log.error("raw Sharpe line failed: %s", exc)
    (out / "verdict.md").write_text(render_condition(spec, result, raw))
    if manifest is None:  # WP-2.8: the research pack's saved stages (book base)
        try:
            from alpha_research.research_pack.condition_pack import (
                write_condition_stages,
            )

            write_condition_stages(
                out,
                spec,
                research_clock=research_clock,
                bundle=bundle,
                traced=dict(traced),
                parts=parts,
                result=result,
                verdict={k: result[k] for k in ("verdict", "checks", "fdr")},
                provenance="condition",
            )
        except (
            Exception
        ) as exc:  # noqa: BLE001 — never fail a recorded run on its receipts
            log.error("research-pack stages not written: %s", exc)
    result["artifacts"] = str(out)
    return result


def _json(o: Any) -> Any:
    if isinstance(o, pd.Timestamp):
        return str(o.date())
    if hasattr(o, "item"):
        return o.item()
    return str(o)


def _f(x: Optional[float], fmt: str = ".3f") -> str:
    return (
        "—" if x is None or (isinstance(x, float) and np.isnan(x)) else format(x, fmt)
    )


def condition_summary(result: Dict[str, Any]) -> str:
    """One line for a card or the tracker."""
    p = result["primary"]
    bh = result["fdr"].get("bh_adjusted_p")
    base = result["base"].get("signal_id") or result["family"]
    unit = ".4f" if p["metric"] == "delta_ic" else ".2%"
    return (
        f"conditional {result['verdict'] if result['ledger']['recorded'] else 'PROVISIONAL'} "
        f"as gate on `{base}` ({result['condition_id']}): Δ{p['metric']} "
        f"{_f(p.get('delta'), unit)} (t {_f(p.get('tstat'), '.2f')}, BH p {_f(bh)})"
    )


def render_condition(
    spec: ConditionSpec, r: Dict[str, Any], raw: Optional[List[str]] = None
) -> str:
    """``raw``: the raw-Sharpe-against-cash lines (DX93), placed first, under the title."""
    p, c = r["primary"], r["checks"]
    mark = {True: "pass", False: "**fail**"}
    lines = [
        f"# Conditional screen — `{spec.condition_id}`: **{r['verdict']}**",
        "",
        *(raw or []),
        f"Y = {spec.base.kind} `{r['base'].get('signal_id') or r['family']}` · family "
        f"`{r['family']}` · X = {', '.join(s.signal for s in spec.conditioner.signals)} "
        f"({spec.conditioner.combine}) · rule `{spec.conditioner.rule.type}` · spec "
        f"`{r['spec_hash'][:12]}` · research clock {r['research_clock']} (embargo cutoff "
        f"{r['embargo_cutoff']})",
        "",
        "| Check | Value | Threshold | Result |",
        "|---|---|---|---|",
        f"| BH-adjusted p (family of {r['fdr'].get('n_family_specs', '—')}) | "
        f"{_f(c['fdr']['value'], '.4f')} | ≤ {c['fdr']['threshold']} | {mark[c['fdr']['passed']]} |",
        f"| primary delta ({p['metric']}) > 0 | {_f(p.get('delta'), '.4f')} | > 0 | "
        f"{mark[c['improves']['passed']]} |",
        "",
        f"Primary {p['metric']}: delta {_f(p.get('delta'), '.4f')}, t {_f(p.get('tstat'), '.2f')}, "
        f"one-sided p {_f(p.get('p_one_sided'), '.4f')}, n = {p.get('n_obs')}.",
        "",
    ]
    if r["base_kind"] == "signal":
        lines += [
            f"IC ungated {_f(p['ic_ungated'], '.4f')} (t {_f(p['ic_t_ungated'], '.2f')}) → gated "
            f"{_f(p['ic_gated'], '.4f')} (t {_f(p['ic_t_gated'], '.2f')}); ΔIC-t "
            f"{_f(p['delta_ic_t'], '.2f')}. Mean gate {_f(r['gate']['mean'], '.2f')}, fully off on "
            f"{r['gate']['share_fully_off']:.1%} of dates.",
            "",
            "| h | IC ungated | IC gated | ΔIC | NW t |",
            "|---|---|---|---|---|",
        ]
        for h, row in r["horizons"].items():
            lines.append(
                f"| {h} | {_f(row['ungated']['mean'], '.4f')} | {_f(row['gated']['mean'], '.4f')} "
                f"| {_f(row['delta']['mean'], '.4f')} | {_f(row['delta']['tstat'], '.2f')} |"
            )
    else:
        cm = r["crisis_months"]
        lines += [
            f"Window {r['window'][0]} → {r['window'][1]} · {r['cost_model']} · vol match k = "
            f"{r['vol_match']['k']:.2f} ({r['vol_match']['de_levered'] or 'none'} de-levered into "
            f"cash) · mean gate {_f(r['gate']['mean'], '.2f')}",
            "",
            "| | Sharpe | CAGR | Vol | Max DD | crisis-month mean |",
            "|---|---|---|---|---|---|",
        ]
        for label, block, crisis in (
            ("raw", r["raw"], cm["mean_raw"]),
            ("vol-matched", r["vol_matched"], cm["mean_vol_matched"]),
        ):
            for k in ("ungated", "gated"):
                s = block[k]
                lines.append(
                    f"| {k} ({label}) | {_f(s['sharpe'], '.2f')} | {_f(s['cagr'], '.1%')} | "
                    f"{_f(s['vol'], '.1%')} | {_f(s['max_drawdown'], '.1%')} | {_f(crisis[k], '.2%')} |"
                )
        lines += [
            "",
            f"Crisis months: worst {cm['quantile']:.0%} of the benchmark's months — "
            f"{cm['n_months']} months in {cm['n_episodes']} episodes (the effective sample).",
        ]
    return "\n".join(lines) + "\n"


__all__ = [
    "ConditionSpec",
    "GateRule",
    "MissingData",
    "SpecNotCommitted",
    "book_metrics",
    "book_weights",
    "committed",
    "condition",
    "condition_summary",
    "gate_from",
    "gate_frame",
    "gated_scores",
    "load_condition_spec",
    "vol_match",
]
