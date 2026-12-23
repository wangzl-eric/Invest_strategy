"""Portfolio allocator across sleeves (EXECUTION_PLAN v2, WP-5.1, 2026-11-04).

A **sleeve** is a frame of per-unit instrument weights (date × ticker, unshifted: row *t*
uses data ≤ *t*). Today a sleeve is an asset-class book; later it is a pool strategy's
weights. :func:`allocate` turns several sleeves into one netted instrument book, on each
rebalance date *t* using data ≤ *t* only:

1. **sleeve returns** — each sleeve's unit return from its own weights held one bar;
2. **Ledoit-Wolf covariance** of the sleeve returns over ``cov_window`` days;
3. **ERC budgets** across live sleeves, each sleeve's share of risk capped at
   ``max_risk_contribution`` (water-filled; infeasible caps fail closed);
4. **netting** — instrument weights = Σ budget × sleeve weights;
5. **vol target** on the Ledoit-Wolf instrument covariance, gross ≤ ``gross_max``;
6. optional **per-instrument cap**, then an optional **conditioner** (a multiplier in
   [0, 1] per instrument, e.g. the trend gate) applied *after* leverage, so gated-out
   weight goes to cash and is not re-levered;
7. **drawdown tiers** on the book's own simulated NAV (close-to-close, the held weights
   lagged one bar): ``halve_gross`` and ``flatten_and_review`` with the re-entry rules
   in :class:`DrawdownRules`; tiers are checked daily, so a tier change issues a target
   row between rebalance dates;
8. idle budget to the first cash ETF that trades (``construct.add_cash``).

A rebalance does not wait for a new ETF: one with fewer than ``min_cov_obs`` returns is left
out until it has them, and the rest of its sleeve carries its weight (``short_history`` of
:func:`allocate`, G126, 2026-12-13).

Every limit comes from ``factory_config.yaml`` (``objective.target_portfolio_vol``,
``risk_limits``) through :meth:`AllocatorLimits.from_factory_config`; a limit missing
there falls back to the EXECUTION_PLAN number and is reported as ``provisional_default``.
A caller may tighten a limit, never loosen it.

Integer sizing is not done here: the review's native replay sizes the netted targets in
whole shares with ``sizing.ShareSizer`` and the no-trade band.

The risk contributions in the result are measured on the sleeves *before* the per-instrument cap (step 6). When the
cap binds, the book's real shares differ (the five-sleeve core: equity 30%, credit 25%, commodities 22%,
inflation-linked 14%, Treasuries 9%, not 20% each; note of 2026-12-23).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Collection, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from alpha_research.portfolio.construct import add_cash

logger = logging.getLogger(__name__)

TRADING_DAYS = 252
# EXECUTION_PLAN v2 Phase 5 row 5.1 — used only when factory_config lacks the key.
PLAN_DEFAULTS: Dict[str, Any] = {
    "vol_target": 0.10,
    "max_risk_contribution": 0.40,
    "gross_max": 1.5,
    "drawdown_tiers": (
        (-0.10, "halve_gross"),
        (-0.20, "flatten_and_review"),
    ),
}
TIER_ACTIONS = ("halve_gross", "flatten_and_review")
# What a rebalance does about an ETF that a sleeve wants before it has ``min_cov_obs`` returns.
SHORT_HISTORY_RULES = ("leave_out", "skip_rebalance")


class AllocatorError(ValueError):
    """An allocation that cannot satisfy its limits (fails closed)."""


# ----------------------------------------------------------------------------- limits
@dataclass(frozen=True)
class AllocatorLimits:
    vol_target: float
    max_risk_contribution: float
    gross_max: float
    drawdown_tiers: Tuple[Tuple[float, str], ...]
    sources: Dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_factory_config(
        cls, config: Any = None, **tighten: Optional[float]
    ) -> "AllocatorLimits":
        """Limits from factory_config; ``tighten`` may only lower a limit."""
        if config is None:
            from alpha_research.factory.config import load_factory_config

            config = load_factory_config()
        raw = getattr(config, "raw", config) or {}
        objective = raw.get("objective") or {}
        risk = raw.get("risk_limits") or {}
        values: Dict[str, Any] = {}
        sources: Dict[str, str] = {}
        for key, node, cfg_key in (
            ("vol_target", objective, "target_portfolio_vol"),
            ("max_risk_contribution", risk, "max_risk_contribution"),
            ("gross_max", risk, "max_gross_leverage"),
        ):
            if node.get(cfg_key) is not None:
                values[key], sources[key] = float(node[cfg_key]), "factory_config"
            else:
                values[key], sources[key] = PLAN_DEFAULTS[key], "provisional_default"
        if risk.get("drawdown_tiers"):
            tiers = tuple(
                (float(t["portfolio_drawdown"]), str(t["action"]))
                for t in risk["drawdown_tiers"]
            )
            sources["drawdown_tiers"] = "factory_config"
        else:
            tiers = PLAN_DEFAULTS["drawdown_tiers"]
            sources["drawdown_tiers"] = "provisional_default"
        for dd, action in tiers:
            if action not in TIER_ACTIONS or dd >= 0:
                raise AllocatorError(f"unsupported drawdown tier {dd} / {action}")
        for key, value in tighten.items():
            if value is None:
                continue
            if key not in values:
                raise AllocatorError(f"unknown limit {key}")
            if value > values[key] + 1e-12:
                raise AllocatorError(
                    f"{key}={value} loosens the factory limit {values[key]}"
                )
            values[key], sources[key] = float(value), f"tightened ({sources[key]})"
        return cls(
            drawdown_tiers=tuple(sorted(tiers, reverse=True)),
            sources=sources,
            **values,
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "vol_target": self.vol_target,
            "max_risk_contribution": self.max_risk_contribution,
            "gross_max": self.gross_max,
            "drawdown_tiers": [
                {"portfolio_drawdown": d, "action": a} for d, a in self.drawdown_tiers
            ],
            "sources": dict(self.sources),
        }


@dataclass(frozen=True)
class DrawdownRules:
    """Re-entry rules for the drawdown tiers (owner decision 2026-11-04, WP-5.1 Q4).

    * ``halve_gross`` holds until the drawdown recovers above ``recover_above``;
    * ``flatten_and_review`` goes flat for ``flat_days`` trading days, then re-enters at
      half gross with the high-water mark reset; full gross returns after
      ``probation_days`` at half unless the half tier is hit again from the new mark.
    """

    recover_above: float = -0.05
    flat_days: int = 21
    probation_days: int = 21

    @classmethod
    def from_dict(cls, d: Optional[Mapping[str, Any]]) -> "DrawdownRules":
        return cls(**dict(d or {}))


# ------------------------------------------------------------------- risk primitives
def ledoit_wolf(returns: np.ndarray) -> np.ndarray:
    """Ledoit-Wolf (2004) shrinkage to a scaled identity, annualised; rows with NaN dropped.

    Same estimator as ``risk.ledoit_wolf_cov`` (scikit-learn), on arrays.
    """
    from sklearn.covariance import ledoit_wolf as _lw

    x = np.asarray(returns, dtype=float)
    x = x[np.isfinite(x).all(axis=1)]
    if x.shape[0] < 2:
        raise AllocatorError("Ledoit-Wolf needs at least two complete rows")
    cov, _ = _lw(x)
    return np.atleast_2d(cov) * TRADING_DAYS


def risk_contributions(weights: np.ndarray, cov: np.ndarray) -> np.ndarray:
    """Share of portfolio variance per position (sums to 1; zeros for a zero book)."""
    w = np.asarray(weights, dtype=float)
    total = float(w @ cov @ w)
    if total <= 0:
        return np.zeros_like(w)
    return w * (cov @ w) / total


def cap_budgets(budgets: np.ndarray, cap: float) -> np.ndarray:
    """Water-fill risk budgets so none exceeds ``cap`` (budgets sum to 1)."""
    b = np.asarray(budgets, dtype=float)
    b = b / b.sum()
    if cap * len(b) < 1.0 - 1e-12:
        raise AllocatorError(
            f"risk-contribution cap {cap} is infeasible with {len(b)} sleeves"
        )
    capped = np.zeros(len(b), dtype=bool)
    for _ in range(len(b)):
        over = (b > cap + 1e-12) & ~capped
        if not over.any():
            break
        capped |= over
        free = ~capped
        b[capped] = cap
        rest = 1.0 - cap * capped.sum()
        b[free] = b[free] / b[free].sum() * rest if b[free].sum() > 0 else rest
    return b


def erc_weights(
    cov: np.ndarray,
    budgets: Optional[np.ndarray] = None,
    *,
    tol: float = 1e-10,
    max_iter: int = 10_000,
) -> np.ndarray:
    """Long-only risk-budget weights (sum 1) by cyclical coordinate descent.

    Solves ``w_i (Σw)_i = b_i`` up to scale (Griveau-Billion, Richard & Roncalli 2013):
    each step is the positive root of ``Σ_ii w_i² + c_i w_i − b_i = 0`` with
    ``c_i = Σ_{j≠i} Σ_ij w_j``.
    """
    cov = np.asarray(cov, dtype=float)
    n = cov.shape[0]
    b = np.full(n, 1.0 / n) if budgets is None else np.asarray(budgets, float)
    b = b / b.sum()
    diag = np.diag(cov)
    if (diag <= 0).any():
        raise AllocatorError("ERC needs a positive variance for every sleeve")
    w = 1.0 / np.sqrt(diag)
    w = w / w.sum()
    for _ in range(max_iter):
        prev = w.copy()
        for i in range(n):
            c = float(cov[i] @ w - cov[i, i] * w[i])
            w[i] = (-c + np.sqrt(c * c + 4.0 * cov[i, i] * b[i])) / (2.0 * cov[i, i])
        if np.abs(w - prev).max() < tol * max(1.0, np.abs(w).max()):
            break
    return w / w.sum()


# --------------------------------------------------------------------------- sleeves
def sleeve_returns(
    sleeves: Mapping[str, pd.DataFrame], prices: pd.DataFrame
) -> pd.DataFrame:
    """Daily unit return of each sleeve: forward-filled weights held one bar."""
    rets = prices.ffill().pct_change(fill_method=None)
    out = {}
    for name, w in sleeves.items():
        held = w.reindex(prices.index).ffill().shift(1)
        cols = [c for c in held.columns if c in rets.columns]
        live = held[cols].notna().any(axis=1)
        r = (held[cols].fillna(0.0) * rets[cols].fillna(0.0)).sum(axis=1)
        out[name] = r.where(live)
    return pd.DataFrame(out, index=prices.index)


def inverse_vol_sleeve(
    prices: pd.DataFrame, tickers: Sequence[str], vol_window: int = 63
) -> pd.DataFrame:
    """Equal risk per live ETF (weights ∝ 1/σ, sum 1); NaN before any ETF is live."""
    cols = [t for t in tickers if t in prices.columns]
    sigma = prices[cols].ffill().pct_change(fill_method=None).rolling(
        vol_window
    ).std() * np.sqrt(TRADING_DAYS)
    inv = 1.0 / sigma.where(sigma > 0)
    total = inv.sum(axis=1, min_count=1)
    return inv.div(total, axis=0)


# ------------------------------------------------------------------------ allocation
@dataclass
class AllocationResult:
    weights: pd.DataFrame  # targets on issue dates (rebalances + tier changes), NaN elsewhere
    sleeve_weights: pd.DataFrame  # ERC sleeve weights (unit capital) per rebalance date
    risk_contributions: pd.DataFrame  # ex-ante sleeve risk shares (pre-conditioner)
    risk_contributions_post: pd.DataFrame  # sleeve risk shares after the conditioner
    scale: pd.Series  # vol-target scalar per rebalance date
    ex_ante_vol: pd.Series  # ex-ante book vol after conditioner and tier, per rebalance
    gross: pd.Series  # issued gross exposure per issue date (risky legs)
    tier: pd.Series  # daily tier multiplier (1, 0.5, 0)
    events: List[Dict[str, Any]]
    sleeve_returns: pd.DataFrame
    nav: pd.Series  # simulated book NAV used for the tiers
    limits: AllocatorLimits
    rules: DrawdownRules
    # the rule, the ETFs it met (returns so far, per rebalance date), the rebalances skipped
    short_history: Dict[str, Any] = field(default_factory=dict)

    def diagnostics(self) -> Dict[str, Any]:
        """JSON-able summary written to ``allocator.json`` by the review."""

        def frame(df: pd.DataFrame) -> Dict[str, Dict[str, float]]:
            return {
                str(i.date()): {k: float(v) for k, v in row.items() if pd.notna(v)}
                for i, row in df.iterrows()
            }

        held_days = self.tier.value_counts().reindex([1.0, 0.5, 0.0]).fillna(0)
        return {
            "limits": self.limits.to_dict(),
            "drawdown_rules": self.rules.__dict__,
            "n_rebalances": int(len(self.sleeve_weights)),
            "sleeve_weights": frame(self.sleeve_weights),
            "risk_contributions_ex_ante": frame(self.risk_contributions),
            "risk_contributions_post_conditioner": frame(self.risk_contributions_post),
            "max_ex_ante_risk_contribution": float(
                self.risk_contributions.max(axis=1).max()
            )
            if len(self.risk_contributions)
            else None,
            "scale": {str(i.date()): float(v) for i, v in self.scale.items()},
            "ex_ante_vol": {
                str(i.date()): float(v) for i, v in self.ex_ante_vol.items()
            },
            "gross_issued": {
                "mean": float(self.gross.mean()) if len(self.gross) else None,
                "max": float(self.gross.max()) if len(self.gross) else None,
            },
            "tier_days": {
                "full": int(held_days[1.0]),
                "half": int(held_days[0.5]),
                "flat": int(held_days[0.0]),
            },
            "events": self.events,
            "simulated_nav_max_drawdown": float(
                (self.nav / self.nav.cummax() - 1).min()
            )
            if len(self.nav)
            else None,
            # not under "skip_rebalance": a recorded run's replay must match the file it saved
            **(
                {"short_history": self.short_history}
                if self.short_history.get("rule") == "leave_out"
                else {}
            ),
        }


class _TierState:
    def __init__(self, tiers: Tuple[Tuple[float, str], ...], rules: DrawdownRules):
        self.half_at = next((d for d, a in tiers if a == "halve_gross"), None)
        self.flat_at = next((d for d, a in tiers if a == "flatten_and_review"), None)
        self.rules = rules
        self.mult = 1.0
        self.hwm = 1.0
        self.days_flat = 0
        self.days_probation: Optional[int] = None

    def step(self, nav: float) -> Optional[str]:
        """Update at the close; return the event name when the multiplier changes."""
        self.hwm = max(self.hwm, nav)
        dd = nav / self.hwm - 1.0
        if self.mult == 0.0:
            self.days_flat += 1
            if self.days_flat >= self.rules.flat_days:
                self.mult, self.hwm, self.days_probation = 0.5, nav, 0
                return "reenter_half"
            return None
        if self.flat_at is not None and dd <= self.flat_at:
            self.mult, self.days_flat, self.days_probation = 0.0, 0, None
            return "flatten_and_review"
        if self.mult == 1.0:
            if self.half_at is not None and dd <= self.half_at:
                self.mult = 0.5
                return "halve_gross"
            return None
        # half gross
        if self.days_probation is not None:
            if self.half_at is not None and dd <= self.half_at:
                self.days_probation = None  # a new breach: back to the recovery rule
                return None
            self.days_probation += 1
            if self.days_probation >= self.rules.probation_days:
                self.mult, self.days_probation = 1.0, None
                return "restore_full"
            return None
        if dd > self.rules.recover_above:
            self.mult = 1.0
            return "restore_full"
        return None


def allocate(
    sleeves: Mapping[str, pd.DataFrame],
    prices: pd.DataFrame,
    rebalance: pd.DatetimeIndex,
    limits: AllocatorLimits,
    *,
    cov_window: int = 252,
    min_cov_obs: int = 126,
    max_weight: Optional[float] = None,
    conditioner: Optional[pd.DataFrame] = None,
    cash_instruments: Sequence[str] = (),
    rules: DrawdownRules = DrawdownRules(),
    start: Optional[pd.Timestamp] = None,
    risk_budgets: Optional[Mapping[str, float]] = None,
    short_history: str = "leave_out",
) -> AllocationResult:
    """Netted instrument targets from sleeves (see the module docstring for the steps).

    ``prices`` holds every sleeve instrument (and the cash ETFs). The book starts on the
    first rebalance date with every sleeve live, ``min_cov_obs`` sleeve returns for the
    covariance and ``t >= start``. ``conditioner`` is indexed by date × instrument with
    values in [0, 1]; it is read on the rebalance date.

    ``short_history`` is the rule for an ETF that a sleeve wants before it has
    ``min_cov_obs`` returns (an inverse-vol sleeve wants it after 63):

    * ``"leave_out"``: the book rebalances without it and the other ETFs of its sleeve
      carry its weight; it enters on the first rebalance on which it has them. The sleeve
      covariance keeps the sleeve's own returns, the new ETF's first weeks included.
    * ``"skip_rebalance"``: the whole book skips the rebalance and keeps every old target,
      the conditioner's included. Only for replaying the runs recorded before 2026-12-13.

    :attr:`AllocationResult.short_history` lists the dates and the ETFs under both, and a
    skipped rebalance is logged as a warning.
    """
    if short_history not in SHORT_HISTORY_RULES:
        raise AllocatorError(
            f"short_history must be one of {SHORT_HISTORY_RULES}, got {short_history!r}"
        )
    cash = [c for c in cash_instruments if c in prices.columns]
    names = list(sleeves)
    instruments = sorted({c for w in sleeves.values() for c in w.columns} - set(cash))
    missing = [c for c in instruments if c not in prices.columns]
    if missing:
        raise AllocatorError(f"no prices for sleeve instruments {missing}")
    srets = sleeve_returns(sleeves, prices)
    irets = prices[instruments].ffill().pct_change(fill_method=None)
    budgets_in = np.array(
        [float((risk_budgets or {}).get(n, 1.0)) for n in names], dtype=float
    )

    base_rows: Dict[pd.Timestamp, pd.Series] = {}
    rec_b, rec_rc, rec_rc_post, rec_scale, rec_vol = {}, {}, {}, {}, {}
    young: Dict[str, Dict[str, int]] = {}
    for t in rebalance:
        if start is not None and t < start:
            continue
        unit = {n: sleeves[n].reindex(prices.index).loc[t] for n in names}
        if any(u.isna().all() for u in unit.values()):
            continue  # a sleeve is not live yet
        hist = srets.loc[:t, names].tail(cov_window).dropna()
        ihist = irets.loc[:t].tail(cov_window)
        if len(hist) < min_cov_obs or len(ihist.dropna(how="all")) < min_cov_obs:
            continue
        n_obs = ihist.notna().sum()
        short = {
            c: int(n_obs[c])
            for c in instruments
            if n_obs[c] < min_cov_obs
            and any(abs(u.get(c, 0.0)) > 0 for u in unit.values())
        }
        if short:
            young[str(t.date())] = short
            if short_history == "leave_out":
                unit = {n: _without(u, short) for n, u in unit.items()}
        s_cov = ledoit_wolf(hist.values)
        b = cap_budgets(budgets_in, limits.max_risk_contribution)
        x = erc_weights(s_cov, b)
        net = pd.Series(0.0, index=instruments)
        for n, xs in zip(names, x):
            u = unit[n].reindex(instruments).fillna(0.0)
            net = net + xs * u
        live = net[net.abs() > 0].index
        if live.empty:
            raise AllocatorError(
                f"{t.date()}: no sleeve holds an ETF with {min_cov_obs} returns"
            )
        i_hist = ihist[live].dropna()
        if len(i_hist) < min_cov_obs:
            continue
        i_cov = ledoit_wolf(i_hist.values)
        w = net[live].values
        vol = float(np.sqrt(max(w @ i_cov @ w, 0.0)))
        if vol <= 0:
            continue
        k = min(limits.vol_target / vol, limits.gross_max / np.abs(w).sum())
        book = net * k
        if max_weight is not None:
            book = book.clip(-max_weight, max_weight)
        rc = risk_contributions(x, s_cov)
        post = book.copy()
        if conditioner is not None:
            g = conditioner.reindex(index=[t], columns=instruments).iloc[0]
            post = post * g.fillna(0.0).clip(0.0, 1.0)
        # sleeve risk shares after the conditioner: per-sleeve slices of the book
        post_share = _sleeve_shares(post, unit, x, k, max_weight, i_cov, live, names)
        base_rows[t] = post
        rec_b[t] = dict(zip(names, x))
        rec_rc[t] = dict(zip(names, rc))
        rec_rc_post[t] = post_share
        rec_scale[t] = k
        pv = post[live].values
        rec_vol[t] = float(np.sqrt(max(pv @ i_cov @ pv, 0.0)))

    if not base_rows:
        raise AllocatorError("no rebalance date satisfied the allocation preconditions")

    # daily pass: drawdown tiers on the simulated NAV, targets issued on change
    first = min(base_rows)
    later = [t for t in rebalance if t > first]
    skipped = [str(t.date()) for t in later if t not in base_rows]
    if skipped:
        logger.warning(
            "%d of %d rebalances after %s skipped, every old target kept: %s",
            len(skipped),
            len(later),
            first.date(),
            "; ".join(f"{d} {young.get(d, '')}" for d in skipped),
        )
    days = prices.index[prices.index >= first]
    all_rets = (
        prices.ffill()
        .pct_change(fill_method=None)
        .reindex(columns=instruments + cash)
        .fillna(0.0)
    )
    state = _TierState(limits.drawdown_tiers, rules)
    issued: Dict[pd.Timestamp, pd.Series] = {}
    held: Optional[pd.Series] = None
    base: Optional[pd.Series] = None
    nav, navs, mults, events = 1.0, {}, {}, []
    for d in days:
        event = None
        if held is not None:
            nav *= 1.0 + float((held * all_rets.loc[d, held.index]).sum())
            event = state.step(nav)
            if event:
                events.append(
                    {
                        "date": str(d.date()),
                        "event": event,
                        "drawdown": float(nav / max(state.hwm, nav) - 1.0)
                        if event != "reenter_half"
                        else 0.0,
                        "multiplier": state.mult,
                    }
                )
        navs[d], mults[d] = nav, state.mult
        new_base = d in base_rows
        if new_base:
            base = base_rows[d]
        if base is not None and (new_base or event):
            row = base * state.mult
            issued[d] = row
            held = _with_cash(row, d, prices, cash)
    targets = pd.DataFrame(issued).T.reindex(columns=instruments).fillna(0.0)
    gross = targets.abs().sum(axis=1)
    targets = add_cash(targets, prices, cash) if cash else targets
    out_cols = instruments + [c for c in cash if c in targets.columns]
    return AllocationResult(
        weights=targets[out_cols].reindex(prices.index),
        sleeve_weights=pd.DataFrame(rec_b).T,
        risk_contributions=pd.DataFrame(rec_rc).T,
        risk_contributions_post=pd.DataFrame(rec_rc_post).T,
        scale=pd.Series(rec_scale),
        ex_ante_vol=pd.Series(rec_vol),
        gross=gross,
        tier=pd.Series(mults),
        events=events,
        sleeve_returns=srets,
        nav=pd.Series(navs),
        limits=limits,
        rules=rules,
        short_history={
            "rule": short_history,
            "min_returns": min_cov_obs,
            "etfs": young,
            "skipped_rebalances": skipped,
        },
    )


def _without(unit: pd.Series, drop: Collection[str]) -> pd.Series:
    """A sleeve's unit row without the ETFs in ``drop``, the others scaled up to its gross.

    For a sleeve that sums to 1 (:func:`inverse_vol_sleeve`) this is exactly the sleeve built
    without them. A sleeve with nothing else to hold stays in cash.
    """
    kept = unit.drop([c for c in drop if c in unit.index])
    left = float(kept.abs().sum())
    return kept * (float(unit.abs().sum()) / left) if left > 0 else kept


def _with_cash(
    row: pd.Series, d: pd.Timestamp, prices: pd.DataFrame, cash: Sequence[str]
) -> pd.Series:
    """The held row the NAV simulation uses: risky legs + idle in the first live cash ETF."""
    out = row.copy()
    idle = max(0.0, 1.0 - float(row.sum()))
    for c in cash:
        if pd.notna(prices.at[d, c]):
            out[c] = idle
            break
    return out


def _sleeve_shares(
    post: pd.Series,
    unit: Mapping[str, pd.Series],
    x: np.ndarray,
    k: float,
    max_weight: Optional[float],
    i_cov: np.ndarray,
    live: pd.Index,
    names: Sequence[str],
) -> Dict[str, float]:
    """Each sleeve's share of the post-conditioner book variance (Euler split).

    A netted instrument is attributed to sleeves in proportion to their pre-cap
    contributions to it.
    """
    contrib = pd.DataFrame(
        {n: xs * k * unit[n].reindex(post.index).fillna(0.0) for n, xs in zip(names, x)}
    )
    total = contrib.sum(axis=1)
    frac = contrib.div(total.where(total.abs() > 0), axis=0).fillna(0.0)
    pv = post[live].values
    var = float(pv @ i_cov @ pv)
    if var <= 0:
        return {n: 0.0 for n in names}
    marginal = pd.Series(i_cov @ pv, index=live)
    inst_rc = post[live] * marginal / var
    return {n: float((frac.loc[live, n] * inst_rc).sum()) for n in names}


__all__ = [
    "AllocationResult",
    "AllocatorError",
    "AllocatorLimits",
    "DrawdownRules",
    "PLAN_DEFAULTS",
    "SHORT_HISTORY_RULES",
    "allocate",
    "cap_budgets",
    "erc_weights",
    "inverse_vol_sleeve",
    "ledoit_wolf",
    "risk_contributions",
    "sleeve_returns",
]
