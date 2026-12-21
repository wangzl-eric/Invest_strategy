"""EDA checks for IDEA-111, one credit-cycle rule (G226, 2026-12-21).

One function per row of the implication table in eda_plan.md section 3. Written before any data: every check
returns "undecided" until the EDA runs. Rows marked blocked in the plan wait for data not yet in the lake.
"""

from __future__ import annotations

from types import SimpleNamespace

from knowledge.shared.eda.checks import Outcome, eda_check

PENDING = "not run: the plan is committed before any data (DX42)"
BLOCKED = "not run: needs ICI weekly flows and iShares daily NAV, not in the lake (hand download on the owner's yes)"
SIGNOFF = "not run: VCSH, IGSB and HYBB wait for the owner's sign-off (G225)"


def build_context(clock=None):
    """Nothing is loaded before the plan is committed."""
    return SimpleNamespace(clock=clock)


@eda_check(
    link="who",
    implication="BAA10Y's 10-year percentile is defined month by month without look-ahead",
    refuted_if="a month-end value revised after the fact, or gaps longer than five sessions",
)
def spread_state_audit(ctx):
    return Outcome("undecided", {}, PENDING)


@eda_check(
    link="pressure",
    implication="wide spreads follow selling (a 5% three-month hedged-credit loss), not calm repricing",
    refuted_if="fewer than half of wide months follow such a loss",
)
def wide_after_selloffs(ctx):
    return Outcome("undecided", {}, PENDING)


@eda_check(
    link="trace",
    implication="weekly bond-fund outflows below -2 sd mark the named runs",
    refuted_if="blocked: ICI flows not in the lake",
)
def run_trace_flows(ctx):
    return Outcome("undecided", {}, BLOCKED)


@eda_check(
    link="trace",
    implication="LQD's discount to NAV marks the same runs; HYG's may not",
    refuted_if="LQD never below -2% outside 2020; blocked: no NAV in the lake",
)
def run_trace_discount(ctx):
    return Outcome("undecided", {}, BLOCKED)


@eda_check(
    link="returns",
    implication="hedged credit earns more in the quarter after wide spreads (P7-1, P7-2)",
    refuted_if="slope <= 0 for both LQD and HYG",
)
def wide_spreads_pay(ctx):
    return Outcome("undecided", {}, PENDING)


@eda_check(
    link="returns",
    implication="stepping out while the trace is on avoids the loss and the re-entry catches most of the rebound (P7-3)",
    refuted_if="hedged return while the trace is on >= 0, or re-entry after most of the rebound; blocked",
)
def run_exit_then_reentry(ctx):
    return Outcome("undecided", {}, BLOCKED)


@eda_check(
    link="returns",
    implication="tight spreads are followed by widening over 24 months (1991 to 2021-12)",
    refuted_if="narrowing or no change after tight months",
)
def tight_spreads_widen(ctx):
    return Outcome("undecided", {}, PENDING)


@eda_check(
    link="returns",
    implication="at tight spreads the short and BB rungs pay more per unit of risk than LQD and HYG",
    refuted_if="the safe rungs no better in tight months than in others",
)
def safe_rungs_at_tight(ctx):
    return Outcome("undecided", {}, SIGNOFF)


@eda_check(
    link="failure:equity_bear",
    implication="buying when wide loses first inside a default wave",
    refuted_if="no difference inside and outside equity_bear",
)
def failure_default_wave(ctx):
    return Outcome("undecided", {}, PENDING)


@eda_check(
    link="failure:qe_expanding",
    implication="a backstop ends the run before the selling runs out, so the trace-based re-entry is late",
    refuted_if="the trace turns off before 2020-03-23; blocked",
)
def failure_backstop(ctx):
    return Outcome("undecided", {}, BLOCKED)


@eda_check(
    link="failure:vol_spike",
    implication="Treasuries fall with credit in a run, so the exit goes to bills",
    refuted_if="IEF positive on vol_spike days as reliably as on other days",
)
def failure_treasuries_sold(ctx):
    return Outcome("undecided", {}, PENDING)


@eda_check(
    link="failure:rates_rising",
    implication="in 2022 the trace fires with no fire sale and the step-out costs carry",
    refuted_if="a description of the cost; blocked",
)
def failure_slow_outflows(ctx):
    return Outcome("undecided", {}, BLOCKED)


@eda_check(
    link="failure:not measurable",
    implication="frothy issuance lowers credit returns at any spread",
    refuted_if="not measurable: no free issuer-quality series in the lake",
)
def failure_issuer_quality(ctx):
    return Outcome("undecided", {}, "not measurable")
