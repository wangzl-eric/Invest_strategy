"""DX16 (2026-11-08): strategy thesis, regime proxies, fail test, card grammar."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from pydantic import ValidationError

from alpha_research.signals.failtest import Subject, hac_diff, outcome, render, split
from alpha_research.signals.regimes import REGIMES, regime_frame
from alpha_research.signals.thesis import (
    Thesis,
    ThesisMissing,
    require_thesis,
    thesis_markdown,
)

REPO = Path(__file__).resolve().parents[2]

GOOD = {
    "rationale": "Price-insensitive buyers hold duration for reasons other than its return.",
    "earns": {
        "source": "risk_premium",
        "detail": "The term premium for bearing rate and inflation risk, paid by long borrowers.",
    },
    "fails_when": [
        {"when": "Bonds stop hedging equities", "proxy": "stock_bond_corr_positive"},
        {"when": "Issuance shifts to bills", "unmeasured": "no issuance-mix series"},
    ],
}


# -- the thesis schema ---------------------------------------------------------------


def test_a_thesis_states_rationale_earnings_and_failures():
    t = Thesis.model_validate(GOOD)
    assert t.proxies == ["stock_bond_corr_positive"]
    md = thesis_markdown(t, failtest="failtest.md")
    assert "**Economic rationale.**" in md and "**What it earns — Risk premium.**" in md
    assert (
        "proxy `stock_bond_corr_positive`" in md and "not measured: no issuance" in md
    )
    assert "[failtest.md](failtest.md)" in md
    assert "No thesis recorded" in thesis_markdown(None)


@pytest.mark.parametrize(
    "patch",
    [
        {
            "earns": {"source": "alpha", "detail": GOOD["earns"]["detail"]}
        },  # not a source
        {"rationale": "too short"},
        {"fails_when": []},
        {"fails_when": [{"when": "x", "proxy": "not_a_regime"}]},
        {"fails_when": [{"when": "x"}]},  # neither proxy nor reason
        {"fails_when": [{"when": "x", "proxy": "high_vol", "unmeasured": "both"}]},
    ],
)
def test_a_malformed_thesis_is_refused(patch):
    with pytest.raises(ValidationError):
        Thesis.model_validate({**GOOD, **patch})


def test_the_thesis_is_outside_every_spec_hash():
    from alpha_research.signals.spec import SignalManifest

    base = dict(
        signal_id="x_sig",
        family="carry",
        scope="time_series",
        primary_horizon=21,
        signal_fn="f",
        inputs=[{"kind": "etf_bars", "ids": ["SPY"]}],
        target_universe=["SPY"],
    )
    a = SignalManifest.model_validate(base)
    b = SignalManifest.model_validate({**base, "thesis": GOOD})
    assert a.spec_hash() == b.spec_hash()
    assert "thesis" not in a.to_yaml() and "thesis:" in b.to_yaml()
    with pytest.raises(ThesisMissing):
        require_thesis(a, "x.yaml")
    assert require_thesis(b).earns.source == "risk_premium"


def test_a_recorded_screen_refuses_a_spec_without_a_thesis(tmp_path):
    from alpha_research.signals.__main__ import _require_thesis

    p = tmp_path / "signal.yaml"
    p.write_text("signal_id: x\n")
    with pytest.raises(SystemExit, match="DX16"):
        _require_thesis(str(p))
    p.write_text("signal_id: x\nthesis:\n  rationale: short\n")
    with pytest.raises(ValidationError):
        _require_thesis(str(p))


def test_every_committed_spec_states_a_valid_thesis():
    sys.path.insert(0, str(REPO / "scripts"))
    import check_strategy_thesis

    assert check_strategy_thesis.main() == 0


# -- regime proxies --------------------------------------------------------------------


def _fake_market(n=900, seed=0):
    idx = pd.bdate_range("2015-01-01", periods=n)
    rng = np.random.default_rng(seed)
    spy = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.01, n))), index=idx)
    ief = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.004, n))), index=idx)
    tr = pd.DataFrame({"SPY": spy, "IEF": ief})
    vix = pd.Series(np.where(np.arange(n) % 200 < 20, 35.0, 14.0), index=idx)
    dgs10 = pd.Series(np.linspace(1.0, 4.0, n), index=idx)
    fred = pd.DataFrame({"VIXCLS": vix, "DGS10": dgs10})

    def loader(etf_ids, fred_ids, clock, start):
        return {"tr_index": tr.loc[:clock]}, fred.loc[:clock, list(fred_ids)]

    return idx, loader, fred


def test_regime_states_come_from_their_inputs_and_stop_at_the_clock():
    idx, loader, fred = _fake_market()
    clock = idx[700]
    f = regime_frame(
        ["high_vol", "low_vol", "rates_rising", "post_2021"],
        research_clock=clock,
        loader=loader,
    )
    assert f.index.max() == clock
    assert (f["high_vol"] == (fred["VIXCLS"].loc[f.index] > 25)).all()
    assert (f["low_vol"] == (fred["VIXCLS"].loc[f.index] < 15)).all()
    # 3pp over 900 days: about 21bp per 63 days, never a 50bp rise
    assert f["rates_rising"].dropna().eq(0).all()
    assert f["rates_rising"].iloc[:63].isna().all()  # undefined, never "outside"
    with pytest.raises(KeyError):
        regime_frame(["nope"], research_clock=clock, loader=loader)


def test_a_regime_state_never_uses_later_data():
    idx, loader, _ = _fake_market()
    full = regime_frame(
        ["stock_bond_corr_positive", "equity_drawdown"],
        research_clock=idx[-1],
        loader=loader,
    )
    early = regime_frame(
        ["stock_bond_corr_positive", "equity_drawdown"],
        research_clock=idx[600],
        loader=loader,
    )
    pd.testing.assert_frame_equal(full.loc[early.index], early)


def test_every_regime_has_a_description_and_known_inputs():
    from alpha_research.signals.bundle import KIND_FIELDS  # noqa: F401

    for r in REGIMES.values():
        assert r.description and r.fn
        assert set(r.etf) <= {"SPY", "IEF"}


# -- the fail test ---------------------------------------------------------------------


def test_hac_diff_recovers_a_regime_gap():
    rng = np.random.default_rng(1)
    d = pd.Series((np.arange(2000) % 10 < 3).astype(float))
    y = pd.Series(rng.normal(0.05, 0.1, 2000)) - 0.2 * d
    diff, t = hac_diff(y, d, lag=5)
    assert diff == pytest.approx(-0.2, abs=0.02) and t < -10


@pytest.mark.parametrize(
    "n_in, in_mean, diff, t, expected",
    [
        (30, -1.0, -1.0, -5.0, "too few days"),
        (500, -0.01, -0.05, -2.5, "fails there (significant)"),
        (500, 0.02, -0.03, -1.0, "weaker there"),
        (500, 0.10, 0.04, 1.0, "holds up there"),
    ],
)
def test_outcome_readings(n_in, in_mean, diff, t, expected):
    assert outcome(n_in, in_mean, diff, t) == expected


def test_split_reads_each_failure_condition():
    idx = pd.bdate_range("2010-01-01", periods=1500)
    regime = pd.Series((np.arange(1500) % 5 == 0).astype(float), index=idx)
    rng = np.random.default_rng(2)
    ic = pd.Series(rng.normal(0.05, 0.05, 1500), index=idx) - 0.08 * regime
    book = pd.Series(rng.normal(0.0004, 0.01, 1500), index=idx)
    thesis = Thesis.model_validate(
        {
            **GOOD,
            "fails_when": [
                {"when": "In the regime", "proxy": "high_vol"},
                {"when": "Never measured", "unmeasured": "no data for it"},
            ],
        }
    )
    subj = Subject(
        "screen",
        "x",
        Path("."),
        idx[-1],
        "fp",
        thesis,
        "daily IC",
        ic,
        True,
        5,
        {"book": book},
    )
    rows = split(subj, pd.DataFrame({"high_vol": regime}))
    assert rows[0]["outcome"].startswith("fails there")
    assert rows[0]["share_in"] == pytest.approx(0.2, abs=0.01)
    assert set(rows[0]["books"]["book"]) == {"in", "out"}
    assert rows[1]["outcome"] == "not measured"
    md = render(
        {
            "test": "x",
            "fingerprint": "fp",
            "research_clock": "2015-01-01",
            "primary": "daily IC",
            "primary_is_ic": True,
            "nw_lag": 5,
            "earns": "risk_premium",
            "rows": rows,
        },
        thesis,
    )
    assert md.startswith("<!-- research-pack fingerprint: fp -->")
    assert "`high_vol`" in md and "not measured: no data for it" in md
    assert "for the VIX states, one session after the close" in md


# -- the card grammar ------------------------------------------------------------------


CARD = """IDEA-999 · x
*card:* tradable via `etf` · evidence `novel` · family `carry` · data `in_lake` · role `alpha`

**Statement.** A statement.

**Thesis.**
- *Economic rationale:* Why it works.
- *What it earns:* **risk premium** — which risk, who pays.
- *When it fails:*
  - bonds stop hedging · proxy `stock_bond_corr_positive`
  - something else · not measurable: no data
"""


def test_card_thesis_grammar():
    sys.path.insert(0, str(REPO / "scripts"))
    import check_ideas_integrity as c

    assert c.thesis_problems("IDEA-999", CARD) == []
    assert (
        "needs exactly one"
        in c.thesis_problems("IDEA-999", CARD.replace("**Thesis.**", "Thesis"))[0]
    )
    bad_earns = CARD.replace("**risk premium**", "**alpha**")
    assert "not in" in c.thesis_problems("IDEA-999", bad_earns)[0]
    bad_proxy = CARD.replace("stock_bond_corr_positive", "made_up")
    assert "unknown regime proxy" in c.thesis_problems("IDEA-999", bad_proxy)[0]
    no_reason = CARD.replace(" · not measurable: no data", "")
    assert "needs '· proxy" in c.thesis_problems("IDEA-999", no_reason)[0]
    assert c.regime_names() == set(REGIMES)
