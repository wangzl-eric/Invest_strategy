"""Tests for the ES implied-vol surface and constant-maturity features (WP-1.2).

Every test prices a synthetic chain from a known smile, so the expected features
are known in closed form and the suite never touches the real lake.
"""

import numpy as np
import pandas as pd
import pytest
from scipy.optimize import brentq
from scipy.stats import norm

from alpha_research.quant_data import research
from alpha_research.quant_data.options import features as F
from alpha_research.quant_data.options import surface
from alpha_research.quant_data.options.black76 import baw_price, black76_price
from alpha_research.quant_data.options.spec import (
    get_parent,
    load_parents,
    parents_on,
    session_close,
)

RATE = 0.04
A, B, C = 0.18, -0.25, 0.6  # smile: σ(k) = A + B k + C k², k = ln(K/F)


def smile(k):
    return A + B * k + C * k * k


def _wing_vol(T: float, delta: float) -> float:
    """True vol at a forward delta on the synthetic smile (root-find, no grid)."""

    def f(k):
        s = smile(k)
        d1 = (-k + 0.5 * s * s * T) / (s * np.sqrt(T))
        return (norm.cdf(d1) if delta > 0 else norm.cdf(d1) - 1.0) - delta

    k = brentq(f, -1.0, 1.0)
    return smile(k)


def _expiries(session: pd.Timestamp) -> list[tuple[pd.Timestamp, str]]:
    """Weekly Fridays out to 10 weeks (EW1..EW4) + month ends (EW) + one ES quarterly."""
    out = []
    for w in range(1, 11):
        day = session + pd.offsets.Week(w, weekday=4)
        out.append(
            (
                day.normalize() + pd.Timedelta(hours=20),
                f"EW{min((day.day - 1) // 7 + 1, 4)}",
            )
        )
    for m in range(1, 5):
        day = (session + pd.offsets.BMonthEnd(m)).normalize()
        out.append((day + pd.Timedelta(hours=20), "EW"))
    out.append(
        (
            (session + pd.Timedelta(days=100)).normalize()
            + pd.Timedelta(hours=13, minutes=30),
            "ES",
        )
    )
    return out


def make_chain(sessions, forwards, *, deferred=False):
    """Synthetic PIT chain (lake reader schema) + futures chain + rates."""
    opt_rows, fut_rows = [], []
    for session, fwd in zip(sessions, forwards):
        session = pd.Timestamp(session)
        close = session_close(pd.Series([session]))[0]
        avail = session  # settles known the same exchange day
        fut_rows.append(
            {
                "date": avail,
                "reference_date": session,
                "instrument_id": 1,
                "settle": fwd,
            }
        )
        f_def = fwd * 1.01
        if not deferred:
            fut_rows.append(
                {
                    "date": avail,
                    "reference_date": session,
                    "instrument_id": 2,
                    "settle": f_def,
                }
            )
        for expiration, parent in _expiries(session):
            T = (pd.Timestamp(expiration, tz="UTC") - close).total_seconds() / (
                365 * 86400
            )
            # Options beyond 60 days sit on the deferred future.
            uid, und, f = (2, "ESZ0", f_def) if T > 60 / 365 else (1, "ESU0", fwd)
            american = parent == "ES"
            strikes = np.arange(round(f * 0.7 / 5) * 5, f * 1.3, 5.0)
            k = np.log(strikes / f)
            sig = smile(k)
            for cp, code in ((1, "C"), (-1, "P")):
                pricer = baw_price if american else black76_price
                px = pricer(f, strikes, T, RATE, sig, cp)
                for K, p in zip(strikes, px):
                    opt_rows.append(
                        {
                            "date": avail,
                            "reference_date": session,
                            "asset": parent,
                            "underlying": und,
                            "underlying_id": uid,
                            "option_type": code,
                            "strike": float(K),
                            "expiration": pd.Timestamp(expiration, tz="UTC"),
                            "settle": round(float(p), 6),
                            "settle_conflict": False,
                        }
                    )
    options = pd.DataFrame(opt_rows)
    futures = pd.DataFrame(fut_rows)
    rates = pd.DataFrame(
        {"date": pd.to_datetime(sessions) - pd.Timedelta(days=1), "rate": RATE}
    )
    return options, futures, rates


SESSIONS = pd.bdate_range("2020-08-03", periods=6)
FWDS = [3300.0, 3310.0, 3290.0, 3320.0, 3335.0, 3305.0]


@pytest.fixture(scope="module")
def chain():
    return make_chain(SESSIONS, FWDS)


@pytest.fixture(scope="module")
def smiles(chain):
    return surface.expiry_smiles(*chain)


class TestParents:
    def test_exercise_style_per_parent(self):
        parents = load_parents()
        assert get_parent("ES").american
        assert not get_parent("ew3").american
        assert {p.exercise for p in parents.values()} == {"american", "european"}
        assert {p.underlying_root for p in parents.values()} == {"ES", "ZB"}

    def test_ozb_is_american_on_zb(self):
        ozb = get_parent("ozb")
        assert ozb.american and ozb.underlying_root == "ZB"
        assert ozb.universe == "cme_ozb"
        assert ozb.underlying_spec().settlement_time == "14:00"

    def test_es_builds_read_only_es_parents(self):
        es = parents_on("ES")
        assert "ES" in es and "EW3" in es and "OZB" not in es
        assert parents_on("ZB") == ["OZB"]
        inputs = research._option_feature_inputs(["es_iv"])
        assert not any("cme_ozb" in d for d in inputs)
        assert "databento/options_chain/cme_ew/1d" in inputs

    def test_expiry_time_uses_each_parents_own_close(self):
        rows = pd.DataFrame(
            {
                "asset": ["OZB", "EW"],
                "reference_date": [pd.Timestamp("2024-01-10")] * 2,
                "date": [pd.Timestamp("2024-01-10")] * 2,
                "expiration": [pd.Timestamp("2024-01-26 20:00", tz="UTC")] * 2,
                "settle": [1.0, 1.0],
                "strike": [120.0, 4800.0],
                "option_type": ["C", "C"],
            }
        )
        out = surface.prepare_options(rows).set_index("parent")["T"] * 365 * 24
        # ZB settles 14:00 CST (20:00 UTC), ES 15:00 CST (21:00 UTC): one hour more for OZB
        assert out["OZB"] - out["EW"] == pytest.approx(1.0)

    def test_unknown_parent(self):
        with pytest.raises(KeyError):
            get_parent("ZZZ")

    def test_session_close_uses_futures_spec(self):
        close = session_close(
            pd.Series([pd.Timestamp("2024-03-27"), pd.Timestamp("2024-01-10")])
        )
        assert close[0] == pd.Timestamp("2024-03-27 20:00", tz="UTC")  # 15:00 CDT
        assert close[1] == pd.Timestamp("2024-01-10 21:00", tz="UTC")  # 15:00 CST


class TestSmiles:
    def test_atm_and_wings_recover_true_smile(self, smiles):
        sm = smiles[smiles["tenor_days"] > 5]
        np.testing.assert_allclose(sm["atm_iv"], A, atol=2e-4)
        for _, row in sm.iterrows():
            assert row["iv_25p"] == pytest.approx(_wing_vol(row["T"], -0.25), abs=5e-4)
            assert row["iv_25c"] == pytest.approx(_wing_vol(row["T"], 0.25), abs=5e-4)

    def test_american_parent_is_de_americanised(self, smiles):
        es = smiles[smiles["parents"] == "ES"]
        assert len(es) == len(SESSIONS)
        assert (es["exercise"] == "american").all()
        np.testing.assert_allclose(es["atm_iv"], A, atol=2e-4)

    def test_forward_from_futures_via_underlying_id(self, smiles):
        assert (smiles["forward_source"] == "futures").all()
        front = (
            smiles[smiles["underlying_id"] == 1]
            .groupby("reference_date")["forward"]
            .first()
        )
        np.testing.assert_allclose(front.to_numpy(), FWDS)

    def test_parity_forward_when_future_not_in_chain(self):
        sm = surface.expiry_smiles(*make_chain(SESSIONS[:2], FWDS[:2], deferred=True))
        deferred = sm[sm["underlying_id"] == 2]
        assert (deferred["forward_source"] == "parity").all()
        expected = np.repeat(
            np.array(FWDS[:2]) * 1.01, deferred.groupby("reference_date").size()
        )
        np.testing.assert_allclose(deferred["forward"], expected, rtol=1e-6)
        np.testing.assert_allclose(deferred["atm_iv"], A, atol=2e-4)

    def test_late_rows_and_late_futures_are_pit(self, chain):
        options, futures, rates = (x.copy() for x in chain)
        s0 = SESSIONS[0]
        # A corrected strike arriving two days later must not enter the session's smile.
        late = options[(options["reference_date"] == s0)].index[:1]
        options.loc[late, "date"] = s0 + pd.Timedelta(days=2)
        options.loc[late, "settle"] = 1e6
        # The futures settle of session 1 lands a day late: its smiles move with it.
        s1 = SESSIONS[1]
        futures.loc[futures["reference_date"] == s1, "date"] = s1 + pd.Timedelta(days=1)
        sm = surface.expiry_smiles(options, futures, rates)
        assert (sm.loc[sm["reference_date"] == s0, "date"] == s0).all()
        assert (
            sm.loc[sm["reference_date"] == s1, "date"] == s1 + pd.Timedelta(days=1)
        ).all()
        assert sm["atm_iv"].max() < A + 1e-3


class TestConstantMaturity:
    def test_flat_smile_known_answers(self, smiles):
        feats = F.cm_features(smiles)
        assert list(feats.columns) == F.CM_COLUMNS
        assert len(feats) == len(SESSIONS)
        for tenor in F.TENORS:
            np.testing.assert_allclose(feats[f"atm_iv_{tenor}"], A, atol=3e-4)
        T = 30 / 365
        np.testing.assert_allclose(feats["iv_25p_30"], _wing_vol(T, -0.25), atol=5e-4)
        np.testing.assert_allclose(feats["iv_25c_30"], _wing_vol(T, 0.25), atol=5e-4)
        assert (feats["rr25_30"] < 0).all()  # B < 0: puts over calls
        np.testing.assert_allclose(
            feats["skew_30"], -feats["rr25_30"] / feats["atm_iv_30"], rtol=1e-12
        )
        np.testing.assert_allclose(feats["term_slope"], 0.0, atol=5e-4)
        assert (feats["bracket_30_lo"] <= 30).all() and (
            feats["bracket_30_hi"] >= 30
        ).all()

    def test_total_variance_interpolation(self):
        sm = pd.DataFrame(
            {
                "reference_date": pd.Timestamp("2024-01-02"),
                "tenor_days": [20.0, 40.0],
                "atm_iv": [0.10, 0.20],
                "forward_source": "futures",
            }
        )
        cm = F.constant_maturity(sm, "atm_iv", 30)
        expected = np.sqrt(
            (0.10**2 * 20 + 0.5 * (0.20**2 * 40 - 0.10**2 * 20)) / 30
        )
        assert cm["value"].iloc[0] == pytest.approx(expected)
        # No bracket above -> no value (never extrapolate).
        assert F.constant_maturity(sm, "atm_iv", 45).empty

    def test_bracket_too_wide_is_dropped(self):
        sm = pd.DataFrame(
            {
                "reference_date": pd.Timestamp("2024-01-02"),
                "tenor_days": [5.0, 120.0],
                "atm_iv": [0.10, 0.20],
                "forward_source": "futures",
            }
        )
        assert F.constant_maturity(sm, "atm_iv", 30).empty

    def test_realized_vol_and_vrp(self, smiles):
        idx = pd.bdate_range("2020-06-01", "2020-08-10")
        rets = np.tile([0.01, -0.01], len(idx))[: len(idx)]
        prices = pd.Series(3000 * np.exp(np.cumsum(rets)), index=idx)
        rv = F.realized_vol(prices)
        assert rv.dropna().iloc[-1] == pytest.approx(0.01 * np.sqrt(252), rel=1e-9)
        assert rv.iloc[: F.RV_WINDOW].isna().all()
        # The lake returns microsecond timestamps; the smiles here are nanosecond.
        rv.index = rv.index.astype("datetime64[us]")
        feats = F.cm_features(smiles, rv)
        np.testing.assert_allclose(feats["vrp"], feats["atm_iv_30"] - feats["rv_21"])
        assert feats["rv_21"].notna().all()

    def test_es_realized_vol_counts_sessions(self, monkeypatch):
        """A row that repeats a session takes no place in the 21-session window (G111)."""
        from alpha_research.quant_data.futures import continuous as C

        days = pd.bdate_range("2024-01-01", periods=40)  # a Monday
        px = 5000 * np.exp(np.cumsum(np.tile([0.01, -0.01], 20)))
        known = days.where(days.dayofweek != 4, days + pd.Timedelta(days=2))
        rows = pd.DataFrame({"reference_date": days, "ratio": px}, index=known)
        # Friday brings only another contract's settle: Thursday's session shows again
        again = rows.iloc[[28]].set_axis([days[29]])
        rows = pd.concat([rows, again]).sort_index().rename_axis("date")
        rolls = pd.DataFrame({"date": days[:1], "reference_date": days[:1]})
        cs = C.ContinuousSeries(root="ES", series=rows, rolls=rolls)
        monkeypatch.setattr(C, "continuous", lambda *a, **k: cs)

        rv = F.es_realized_vol()
        assert list(rv.index) == list(known)  # one value per session, when it came out
        vol = 0.01 * np.sqrt(252)
        np.testing.assert_allclose(rv.iloc[F.RV_WINDOW :], vol)
        assert F.realized_vol(rows["ratio"]).iloc[-1] < 0.98 * vol  # the old window


class TestTruncationInvariance:
    def test_features_do_not_change_when_history_is_cut(self, chain):
        options, futures, rates = chain
        idx = pd.bdate_range("2020-06-01", SESSIONS[-1])
        rng = np.random.default_rng(7)
        prices = pd.Series(
            3000 * np.exp(np.cumsum(rng.normal(0, 0.01, len(idx)))), index=idx
        )

        full = F.cm_features(
            surface.expiry_smiles(options, futures, rates), F.realized_vol(prices)
        )
        cut = SESSIONS[3]
        short = F.cm_features(
            surface.expiry_smiles(
                options[options["reference_date"] <= cut],
                futures[futures["reference_date"] <= cut],
                rates[rates["date"] <= cut],
            ),
            F.realized_vol(prices[prices.index <= cut]),
        )
        assert len(short) == 4
        pd.testing.assert_frame_equal(
            full[full["date"] <= cut].reset_index(drop=True),
            short.reset_index(drop=True),
        )

    def test_dates_are_monotonic_and_unique(self, smiles):
        feats = F.cm_features(smiles)
        assert feats["date"].is_monotonic_increasing and feats["date"].is_unique
        assert (feats["date"] >= feats["reference_date"]).all()
