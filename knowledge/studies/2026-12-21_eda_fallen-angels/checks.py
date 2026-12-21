"""IDEA-110 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §3.

Written 2026-12-21 (G225) with the plan, before any data: the checks are declared here and implemented after the owner
signs off the six new ETFs. Until then each returns "undecided" and reads nothing.
"""

from __future__ import annotations

from types import SimpleNamespace

from knowledge.shared.eda.checks import Outcome, eda_check

NEW_FUNDS = ["ANGL", "FALN", "HYBB"]  # unverified until the owner's sign-off
CONTROLS = ["HYG", "LQD", "IEF", "EMB", "SPY"]
WAVES = {
    "W1": ("2015-12", "2016-03"),
    "W2": ("2020-02", "2020-05"),
}  # eda_plan.md §1, from public reports
POST_WAVE_MONTHS = 24
FED_FACILITY = ("2020-04", "2020-12")  # eda_plan.md §2

PENDING = "not run: waits for the owner's sign-off of the new ETFs (G225)"


def build_context(clock=None):
    """Nothing is loaded before the sign-off."""
    return SimpleNamespace(clock=clock)


@eda_check(
    link="who",
    implication="the forced seller is documented outside our data",
    refuted_if="not testable with free data",
)
def seller_on_record(ctx):
    return Outcome("undecided", {}, "literature only: see citations.md")


@eda_check(
    link="pressure",
    implication="in W1 and W2 the fallen-angel fund falls by more than HYG, LQD and IEF explain",
    refuted_if="the wave residual is zero or positive in both waves",
)
def wave_drawdown(ctx):
    return Outcome("undecided", {}, PENDING)


@eda_check(
    link="trace",
    implication="the residual falls into the wave and recovers within 24 months",
    refuted_if="no fall, or a fall that never recovers",
)
def wave_v_shape(ctx):
    return Outcome("undecided", {}, PENDING)


@eda_check(
    link="returns",
    implication="the residual is larger after waves than in other months",
    refuted_if="equal, or larger outside the waves (a steady tilt)",
)
def steady_or_wave(ctx):
    return Outcome("undecided", {}, PENDING)


@eda_check(
    link="failure:BB tilt",
    implication="ANGL earns more than HYBB at the same duration",
    refuted_if="ANGL is about equal to HYBB",
)
def bb_tilt_rival(ctx):
    return Outcome("undecided", {}, PENDING)


@eda_check(
    link="failure:rates_rising",
    implication="the residual is about the same in rate rises as elsewhere",
    refuted_if="the residual is negative in rate rises",
)
def duration_part(ctx):
    return Outcome("undecided", {}, PENDING)


@eda_check(
    link="failure:qe_expanding",
    implication="the post-wave residual is positive after W1 as well, and in W2 without the Fed's months",
    refuted_if="positive only in W2 and gone without the Fed's months",
)
def fed_buyer(ctx):
    return Outcome("undecided", {}, PENDING)


@eda_check(
    link="failure:equity_bear",
    implication="in equity bear months the residual stays near zero",
    refuted_if="a large negative residual that does not recover",
)
def deep_recession(ctx):
    return Outcome("undecided", {}, PENDING)


@eda_check(
    link="failure:dilution",
    implication="the effect survives the funds holding old fallen angels",
    refuted_if="not measurable with free data",
)
def old_angels(ctx):
    return Outcome(
        "undecided", {}, "not measurable: no free history of holdings by downgrade date"
    )


@eda_check(
    link="implementation",
    implication="the fund can be held in the book's size",
    refuted_if="median daily dollar volume below 50 times the sleeve's position",
)
def cost_and_liquidity(ctx):
    return Outcome("undecided", {}, PENDING)
