# 2026-12-20: RF-TEAM G184 (owner decisions DX144, DX159) — the tradable universe, by version.
"""A new spec declares the current universe; a recorded spec keeps the one it ran on.

Synthetic fixtures for the local list: the real one is private and never read here.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

import alpha_research.factory.config as fc
from alpha_research.backtests.strategies.manifest import load_manifest
from alpha_research.factory.config import FactoryConfigError, load_factory_config
from alpha_research.factory.universe import (
    daily_or_slower,
    require_current_universe,
    tradable_registry,
    universe_problems,
)
from alpha_research.lead import prior as pr
from alpha_research.pool.registry import PoolRegistry, TransitionError
from alpha_research.review.ledger import TrialLedger, manifest_spec_hash
from alpha_research.review.pipeline import (
    _apply_compliance,
    require_current_review_rules,
    run_review,
)
from alpha_research.signals.condition import (
    ConditionSpec,
    SignalBase,
    load_condition_spec,
    require_current_condition_universe,
)
from alpha_research.signals.ledger import SignalLedger
from alpha_research.signals.screen import require_current_rules
from alpha_research.signals.spec import load_signal_manifest
from core.paths import repo_root
from core.universe import (
    CORE_POOL_PATH,
    UNIVERSE_RULES_V1,
    TradableRegistry,
    UniverseRules,
    derivative_status,
)
from tests.unit.test_review_pipeline import (
    _macro_loader,
    _make_manifest,
    _price_loader_factory,
)
from tests.unit.test_up26_gate_rules import _signal

pytestmark = [pytest.mark.unit, pytest.mark.compliance]

ROOT = repo_root()
BEFORE = json.loads((ROOT / "tests/unit/data/g184_spec_hashes_before.json").read_text())
SECTORS = ("XLK", "XLF", "XLE", "XLV")

SET_2 = {
    "local_list": False,
    "etf_long_only": True,
    "fastest_rebalance": "daily",
    "volatility_etps": ["VIXY", "VIXM", "VXX"],
    "refused_etps": {
        "UVXY": "leveraged (DX144)",
        "SVXY": "inverse volatility product, not decided by the owner",
        "VXZ": "its data are not signed off (DX135)",
    },
    "futures": {
        "us_equity_index": ["ES", "NQ", "RTY", "MES", "MNQ", "M2K"],
        "us_rates": ["ZN", "SR3"],
        "commodities": ["CL", "NG", "GC", "SI", "HG", "ZC", "ZS", "ZW", "HO", "RB"],
        "volatility": ["VX"],
        "non_us_government_bonds": (
            "BUND BOBL SHATZ BUXL OAT OAT5 BTP BTP3 BTP5 BONO BONO-MEFF GILT GILT2 GILT5 "
            "CH10 CAD2 CAD5 CAD10 JGB JGB-MINI JGB-SGX-MINI KR3 KR10 BONO3 BONO10"
        ).split(),
    },
    "options": ["VIX_OPT", "SPX_OPT", "XSP_OPT", "RUT_OPT", "NDX_OPT", "ES_FUT_OPT"],
}


def _load(path: Path, hash_of):
    return {
        str(p.relative_to(ROOT)): hash_of(p)
        for p in sorted((ROOT / "alpha_research/research").glob(str(path)))
    }


def _config(tmp_path, block):
    raw = yaml.safe_load(Path(fc.CONFIG_PATH).read_text())  # gate rule sets at 1
    raw.pop("universe_rules", None)
    if block is not None:
        raw["universe_rules"] = block
    path = tmp_path / "factory_config.yaml"
    path.write_text(yaml.safe_dump(raw, sort_keys=False))
    return path


@pytest.fixture
def cfg2(tmp_path):
    """Gate rule sets at 1 (as the other tests), universe version 2 current."""
    return load_factory_config(_config(tmp_path, {"current": 2, "sets": {2: SET_2}}))


def _core(tmp_path, tickers=SECTORS):
    path = tmp_path / "core.yaml"
    path.write_text(
        yaml.safe_dump(
            {"min_hold_days_off_list": 30, "etfs": [{"ticker": t} for t in tickers]}
        )
    )
    return path


class TestRecordedSpecsDoNotMove:
    def test_every_spec_committed_before_keeps_its_hash(self):
        now = {
            **_load("signals/*/signal.yaml", lambda p: load_signal_manifest(p)),
            **_load("conditions/*/condition.yaml", lambda p: load_condition_spec(p)),
            **_load("pool/*/manifest.yaml", lambda p: load_manifest(p)),
        }
        assert len(BEFORE) == 36 and sum(v["recorded"] for v in BEFORE.values()) == 32
        for path, was in BEFORE.items():
            spec = now[path]
            if not was["recorded"] and spec.universe_rules > 1:
                continue  # a spec never run may still become a version-2 spec
            assert spec.universe_rules == 1, path
            got = (
                manifest_spec_hash(spec)
                if path.endswith("manifest.yaml")
                else spec.spec_hash()
            )
            assert got == was["spec_hash"], path

    def test_version_one_is_not_written_and_version_two_is_a_new_spec(self, tmp_path):
        one, two = _signal(), _signal(universe_rules=2)
        assert one.universe_rules == 1 and "universe_rules" not in one.to_yaml()
        assert _signal(universe_rules=1).spec_hash() == one.spec_hash()
        assert "universe_rules: 2" in two.to_yaml()
        assert two.spec_hash() != one.spec_hash()
        book1, book2 = _make_manifest(), _make_manifest(universe_rules=2)
        assert "universe_rules" not in book1.to_yaml()
        path = book2.save(tmp_path / "manifest.yaml")
        assert load_manifest(path).universe_rules == 2
        assert manifest_spec_hash(book2) != manifest_spec_hash(book1)
        for make in (_signal, _make_manifest):
            with pytest.raises(ValueError, match="must be >= 1"):
                make(universe_rules=0)

    def test_the_default_registry_is_version_one(self, tmp_path):
        local = tmp_path / "list.yaml"
        local.write_text(
            yaml.safe_dump({"instruments": [{"ticker": "XLK", "region": "USA"}]})
        )
        reg = TradableRegistry.load(local, _core(tmp_path))
        assert reg.rules is UNIVERSE_RULES_V1
        assert reg.hold_map(SECTORS) == {"XLF": 30, "XLE": 30, "XLV": 30}
        missing = TradableRegistry.load(tmp_path / "no.yaml", _core(tmp_path))
        assert not missing.available and not missing.is_tradable("XLK")
        for root in ("ES", "ZN", "SDA", "ES_FUT_OPT", "VX", "BUND"):
            assert UNIVERSE_RULES_V1.derivative_status(root) == derivative_status(root)

    def test_a_recorded_book_is_still_reviewed_under_version_one(self, cfg2):
        require_current_review_rules(_make_manifest(), cfg2, is_new_spec=False)


class TestLiveConfig:
    def test_version_two_is_current_and_frozen(self, live_factory_config):
        block = live_factory_config.raw["universe_rules"]
        sets = json.loads(json.dumps(block["sets"][2]))
        assert (block["current"], list(block["sets"])) == (2, [2])
        bonds = sets["futures"]["non_us_government_bonds"]
        assert sorted(bonds) == sorted(SET_2["futures"]["non_us_government_bonds"])
        sets["futures"]["non_us_government_bonds"] = SET_2["futures"][
            "non_us_government_bonds"
        ]
        assert sets == SET_2

    def test_the_old_block_is_left_as_it_was(self, live_factory_config):
        assert live_factory_config.raw["universe"] == {
            "tradable_list": "config/local/tradable_instruments.yaml",
            "core_pool": "config/universe/core_etfs.yaml",
            "etf_long_only": True,
            "core_pool_excludes": ["crypto", "volatility_etp"],
        }

    def test_the_committed_pool_holds_no_volatility_or_refused_product(
        self, live_factory_config
    ):
        rules = live_factory_config.universe_rules(2)
        pool = {e["ticker"] for e in yaml.safe_load(CORE_POOL_PATH.read_text())["etfs"]}
        assert not pool & (set(rules.volatility_etps) | set(rules.refused_etps))
        reg = tradable_registry(config=live_factory_config)
        assert reg.available and reg.hold_map(pool) == {}
        assert reg.check(pool).passed is True

    @pytest.mark.parametrize(
        "change, match",
        [
            ({"local_list": "no"}, "true or false"),
            ({"fastest_rebalance": "1h"}, "must be 'daily'"),
            ({"futures": ["ES"]}, "mappings"),
            ({"surprise": 1}, "unknown keys"),
            ({"volatility_etps": ["UVXY"]}, "both allowed and refused"),
        ],
    )
    def test_a_bad_set_fails_when_the_config_loads(self, tmp_path, change, match):
        block = {"current": 1, "sets": {2: {**SET_2, **change}}}
        with pytest.raises(FactoryConfigError, match=match):
            load_factory_config(_config(tmp_path, block))

    def test_a_missing_key_or_version_fails(self, tmp_path):
        short = {k: v for k, v in SET_2.items() if k != "etf_long_only"}
        for block, match in (
            ({"current": 1, "sets": {2: short}}, "missing keys"),
            ({"current": 3, "sets": {2: SET_2}}, "not defined"),
            ({"current": 1, "sets": {1: SET_2}}, "cannot be redefined"),
        ):
            with pytest.raises(FactoryConfigError, match=match):
                load_factory_config(_config(tmp_path, block))

    def test_no_block_is_version_one(self, tmp_path):
        assert load_factory_config(_config(tmp_path, None)).universe_version() == 1


class TestNewSpecs:
    def test_a_screen_must_declare_the_current_version(self, cfg2):
        with pytest.raises(ValueError, match="set `universe_rules: 2` in the spec"):
            require_current_rules(_signal(), cfg2)

    def test_a_screen_trades_the_core_pool_and_the_named_volatility_etps(self, cfg2):
        ok = _signal(target_universe=["SPY", "XLK", "VIXY"], universe_rules=2)
        require_current_rules(ok, cfg2)
        for ticker, why in (("UVXY", "leveraged"), ("XLC", "not in the committed")):
            bad = _signal(target_universe=["SPY", ticker], universe_rules=2)
            with pytest.raises(ValueError, match=f"{ticker}: .*{why}"):
                require_current_rules(bad, cfg2)

    def test_futures_roots_open_and_closed(self, cfg2):
        rules = cfg2.universe_rules(2)
        assert universe_problems(rules, futures=["ES", "VX", "jgb-mini"]) == []
        closed = universe_problems(rules, futures=["6E", "ZQ", "SDA"])
        assert len(closed) == 3 and all("open to research" in p for p in closed)
        assert rules.derivative_status("VIX_OPT") == "research"

    @pytest.mark.parametrize(
        "word",
        "daily weekly monthly quarterly Daily D 1d B 2D W W-FRI 1w M ME BME MS QE YE".split(),
    )
    def test_a_day_or_longer_is_allowed(self, cfg2, word):
        assert daily_or_slower(word)
        require_current_universe("x", 2, config=cfg2, etfs=["SPY"], frequency=word)

    @pytest.mark.parametrize(
        "word",
        ["1h", "30min", "intraday", "hourly", "15m", "m", "5 minutes", "1 hour", "H"]
        + ["30T", "bh", "minute", "0D", "", "every bar"],
    )
    def test_a_shorter_or_unknown_word_is_refused(self, cfg2, word):
        assert not daily_or_slower(word)
        with pytest.raises(ValueError, match="not a known frequency of a day"):
            require_current_universe("x", 2, config=cfg2, etfs=["SPY"], frequency=word)

    def test_a_condition_on_a_book_and_on_a_signal(self, cfg2, test_db, monkeypatch):
        ledger = SignalLedger(session=test_db)
        conditions = ROOT / "alpha_research/research/conditions"
        specs = [load_condition_spec(p) for p in conditions.glob("*/condition.yaml")]
        book = next(s for s in specs if s.base.kind == "book")
        recorded = "alpha_research/research/signals/tsmom_12_1_track_a/signal.yaml"
        signal = book.model_copy(
            update={"base": SignalBase(kind="signal", manifest=recorded)}
        )
        with pytest.raises(ValueError, match="universe_rules: 2"):
            require_current_condition_universe(book, cfg2, ledger)
        new = book.model_copy(update={"universe_rules": 2})
        assert new.spec_hash() != book.spec_hash()
        require_current_condition_universe(new, cfg2, ledger)
        # a signal nobody recorded is a new spec: its own version and names are checked
        on_signal = signal.model_copy(update={"universe_rules": 2})
        with pytest.raises(ValueError, match="never recorded, declares universe"):
            require_current_condition_universe(on_signal, cfg2, ledger)
        # once recorded, it keeps the universe it ran on
        base = on_signal.base_manifest()
        monkeypatch.setattr(
            ledger, "latest", lambda h: {"id": 1} if h == base.spec_hash() else None
        )
        require_current_condition_universe(on_signal, cfg2, ledger)
        outside = base.model_copy(
            update={"universe_rules": 2, "target_universe": ["SPY", "UVXY"]}
        )
        monkeypatch.setattr(ConditionSpec, "base_manifest", lambda self: outside)
        with pytest.raises(ValueError, match="UVXY: leveraged"):
            require_current_condition_universe(on_signal, cfg2, ledger)
        monkeypatch.undo()
        base = book.base.model_copy(update={"universe": ["SPY", "UVXY"]})
        with pytest.raises(ValueError, match="UVXY"):
            require_current_condition_universe(
                new.model_copy(update={"base": base}), cfg2, ledger
            )

    def test_the_prior_refuses_the_old_version(self, cfg2, monkeypatch):
        monkeypatch.setattr(fc, "load_factory_config", lambda path=None: cfg2)
        info = pr.SpecInfo(
            path="x/signal.yaml",
            kind="signal",
            spec_id="x",
            spec_hash="h",
            n_trials=1,
            scope="cross_sectional",
            n_names=5,
            asset_class="etf",
            covered=True,
        )
        with pytest.raises(pr.PriorError, match="set `universe_rules: 2`"):
            pr.write_prior("x/signal.yaml", info=info, ledger_hashes=[])


class TestReview:
    def _run(self, tmp_path, test_db, manifest, cfg, registry=None, **kw):
        pool = PoolRegistry(session=test_db)
        return run_review(
            manifest,
            output_dir=str(tmp_path / "runs"),
            price_loader=_price_loader_factory(),
            macro_loader=_macro_loader,
            pool=pool,
            tearsheet=False,
            tradable_registry=registry,
            factory_config=cfg,
            **kw,
        )

    def test_a_new_book_under_version_two_needs_no_list_and_has_no_hold(
        self, tmp_path, test_db, cfg2
    ):
        registry = TradableRegistry.load(
            tmp_path / "absent.yaml", _core(tmp_path), rules=cfg2.universe_rules(2)
        )
        out = self._run(
            tmp_path, test_db, _make_manifest(universe_rules=2), cfg2, registry
        )
        comp = out["gate_result"]["compliance"]
        assert comp["passed"] is True and comp["universe_rules"] == 2
        assert comp["hold_restricted"] == [] and comp["short_etfs"] == []
        assert out["verdict"] == out["gate_result"]["gate_verdict"]
        run_dir = Path(out["artifacts"]["run_dir"])
        assert "(universe version 2)" in (run_dir / "verdict.md").read_text()
        replay = json.loads((run_dir / "replay.json").read_text())
        assert (replay.get("min_hold") or {}).get("instruments", 0) == 0

    def test_a_new_book_is_refused_before_it_runs(self, tmp_path, test_db, cfg2):
        with pytest.raises(ValueError, match="set `universe_rules: 2`"):
            self._run(tmp_path, test_db, _make_manifest(), cfg2)
        small = TradableRegistry.load(
            None, _core(tmp_path, ["XLK"]), rules=cfg2.universe_rules(2)
        )
        with pytest.raises(ValueError, match="XLE: not in the committed core pool"):
            self._run(tmp_path, test_db, _make_manifest(universe_rules=2), cfg2, small)
        assert TrialLedger(session=test_db).list_rows().empty

    def test_a_registry_of_another_version_is_refused(self, tmp_path, test_db, cfg2):
        with pytest.raises(ValueError, match="registry passed in is version 1"):
            self._run(
                tmp_path,
                test_db,
                _make_manifest(universe_rules=2),
                cfg2,
                TradableRegistry.allow_all(),
                use_ledger=False,
            )

    def test_a_short_etf_is_not_tradable_under_version_two_only(self, cfg2):
        idx = pd.bdate_range("2020-01-01", periods=4)
        w = pd.DataFrame({"XLK": [1.0] * 4, "XLE": [0.0, -0.2, -0.2, np.nan]}, idx)
        for rules, verdict in (
            (UNIVERSE_RULES_V1, "PASS"),
            (cfg2.universe_rules(2), "NON_TRADABLE"),
        ):
            got = _apply_compliance(
                {"verdict": "PASS", "gates": {}}, w, TradableRegistry.allow_all(rules)
            )
            assert got["verdict"] == verdict
            assert ("short_etfs" in got["compliance"]) is (rules.version == 2)

    def test_futures_are_read_on_the_version_of_the_book(self, cfg2):
        idx = pd.bdate_range("2020-01-01", periods=2)

        class Book:
            futures_roots = ["VX", "ZQ"]
            research_only = True

        for root, rules, verdict in (
            ("VX", UNIVERSE_RULES_V1, "NON_TRADABLE"),
            ("VX", cfg2.universe_rules(2), "RESEARCH_ONLY"),
            ("ZQ", UNIVERSE_RULES_V1, "RESEARCH_ONLY"),
            ("ZQ", cfg2.universe_rules(2), "NON_TRADABLE"),
        ):
            got = _apply_compliance(
                {"verdict": "PASS", "gates": {}},
                pd.DataFrame({root: [-1.0, 1.0]}, idx),
                TradableRegistry.allow_all(rules),
                Book(),
            )
            assert got["verdict"] == verdict, (root, rules.version)


class TestPromotion:
    def _pool(self, tmp_path, test_db, **over):
        manifest = _make_manifest(**over)
        path = manifest.save(tmp_path / "manifest.yaml")
        pool = PoolRegistry(session=test_db)
        pool.register(manifest, manifest_path=str(path))
        return pool

    def test_the_manifest_decides_which_universe_is_checked(
        self, tmp_path, test_db, cfg2, monkeypatch
    ):
        monkeypatch.setattr(fc, "load_factory_config", lambda path=None: cfg2)
        monkeypatch.setattr("core.universe.LOCAL_LIST_PATH", tmp_path / "absent.yaml")
        old = self._pool(tmp_path, test_db, universe=["XLK", "SPY"])
        with pytest.raises(TransitionError, match="tradable list missing"):
            old.set_state("pipeline_test", "paper", reason="r")

    def test_a_version_two_book_does_not_need_the_list(
        self, tmp_path, test_db, cfg2, monkeypatch
    ):
        monkeypatch.setattr(fc, "load_factory_config", lambda path=None: cfg2)
        monkeypatch.setattr("core.universe.LOCAL_LIST_PATH", tmp_path / "absent.yaml")
        new = self._pool(tmp_path, test_db, universe=["XLK", "SPY"], universe_rules=2)
        out = new.set_state("pipeline_test", "paper", reason="r")
        assert out["state"] == "paper"

    def test_a_version_two_book_outside_the_pool_is_refused(
        self, tmp_path, test_db, cfg2, monkeypatch
    ):
        monkeypatch.setattr(fc, "load_factory_config", lambda path=None: cfg2)
        pool = self._pool(tmp_path, test_db, universe=["UVXY"], universe_rules=2)
        with pytest.raises(TransitionError, match="non-tradable"):
            pool.set_state("pipeline_test", "paper", reason="r")


def test_rules_default_to_version_one():
    assert UniverseRules() == UNIVERSE_RULES_V1
