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
from alpha_research.quant_data.futures.spec import load_specs
from alpha_research.quant_data.pipelines.ingest_etf_bars import VIX_ETPS
from alpha_research.quant_data.research import VIX_ETP_EXCLUDED
from alpha_research.quant_data.verify_vix_etp import PRODUCTS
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
    load_products,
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

FRICTION = {
    "daily_reset": "in_price",
    "fee": "in_price",
    "financing": 1.2,
    "spread_bps": 5,
}

SET_2 = {
    "local_list": False,
    "etf_long_only": True,
    "fastest_rebalance": "daily",
    "outside_core_pool": "named",
    "leveraged_needs_friction": True,
    "signal_only": ["ZQ", "SDA"],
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
        assert (block["current"], list(block["sets"])) == (2, [2])
        assert block["sets"][2] == SET_2

    def test_every_listed_product_has_a_sign_off_in_the_data_ledger(self):
        """Permission is not data (DX163): a row needs its dataset signed off, by name."""
        rows = (ROOT / "docs/data/ledger.jsonl").read_text().splitlines()
        signed = {
            e["dataset"]
            for e in map(json.loads, rows)
            if e["kind"] == "signoff" and e.get("status") != "FAIL"
        }
        etps, roots = load_products()
        assert {p.dataset for p in etps.values()} | set(roots.values()) <= signed
        lake = yaml.safe_load((ROOT / "config/universe/etf_lake.yaml").read_text())
        in_lake = {
            t
            for block in lake.values()
            for names in (block.values() if isinstance(block, dict) else [block])
            for t in names
        }
        for ticker, product in etps.items():
            if product.dataset.endswith("etf_us/1d"):
                assert ticker in in_lake, ticker
            else:
                assert ticker in VIX_ETPS and ticker not in VIX_ETP_EXCLUDED, ticker
        specs = load_specs()
        for root, dataset in roots.items():
            if "databento/futures_chain" in dataset:
                full = specs[specs[root].micro_of or root]
                assert full.in_lake and full.chain_dataset == dataset, root

    @pytest.mark.parametrize("row", [{}, {"leverage": 0}, {"leverage": 3, "fee": 1}])
    def test_a_product_row_must_say_its_leverage(self, tmp_path, row):
        path = tmp_path / "products.yaml"
        row = {"class": "equity", "dataset": "yfinance/bars/etf_us/1d", **row}
        path.write_text(yaml.safe_dump({"etps": {"TQQQ": row}}))
        with pytest.raises(ValueError, match="bad row for TQQQ"):
            load_products(path)

    def test_the_leveraged_rows_agree_with_the_vendor_check(self):
        etps, _ = load_products()
        for ticker, product in etps.items():
            if product.dataset.endswith("vix_etp/1d"):
                assert product.leverage == PRODUCTS[ticker][1][-1][1], ticker

    def test_the_old_block_is_left_as_it_was(self, live_factory_config):
        assert live_factory_config.raw["universe"] == {
            "tradable_list": "config/local/tradable_instruments.yaml",
            "core_pool": "config/universe/core_etfs.yaml",
            "etf_long_only": True,
            "core_pool_excludes": ["crypto", "volatility_etp"],
        }

    def test_the_committed_pool_is_unchanged_and_needs_no_friction(
        self, live_factory_config
    ):
        rules = live_factory_config.universe_rules(2)
        pool = {e["ticker"] for e in yaml.safe_load(CORE_POOL_PATH.read_text())["etfs"]}
        assert len(pool) == 106 and not pool & set(rules.etps)
        reg = tradable_registry(config=live_factory_config)
        assert reg.available and reg.hold_map(pool) == {}
        assert reg.check(pool).passed is True

    @pytest.mark.parametrize(
        "change, match",
        [
            ({"local_list": "no"}, "true or false"),
            ({"fastest_rebalance": "1h"}, "must be 'daily'"),
            ({"signal_only": "ZQ"}, "must be a list"),
            ({"outside_core_pool": "any"}, "must be 'named'"),
            ({"surprise": 1}, "unknown keys"),
            ({"leveraged_needs_friction": 1}, "true or false"),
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

    def test_a_screen_trades_the_core_pool_and_what_it_names(self, cfg2):
        ok = _signal(target_universe=["SPY", "VIXY", "XLC"], universe_rules=2)
        require_current_rules(ok, cfg2)
        # permitted by DX163, nothing signed off: VXZ, a crypto fund, a stock, a 3x fund
        for ticker in ("VXZ", "IBIT", "NVDA", "TQQQ"):
            bad = _signal(target_universe=["SPY", ticker], universe_rules=2)
            with pytest.raises(ValueError, match=f"{ticker}: .*no signed-off data"):
                require_current_rules(bad, cfg2)

    @pytest.mark.parametrize("ticker, times", [("UVXY", "1.5x"), ("SVXY", "-0.5x")])
    def test_a_leveraged_product_must_declare_its_friction(self, cfg2, ticker, times):
        names = {"target_universe": ["SPY", ticker], "universe_rules": 2}
        with pytest.raises(ValueError, match=f"{ticker}: a {times} product must decl"):
            require_current_rules(_signal(**names), cfg2)
        ok = _signal(**names, friction={ticker.lower(): FRICTION})
        require_current_rules(ok, cfg2)
        with pytest.raises(ValueError, match="VIXY: `friction` is declared but"):
            both = {ticker: FRICTION, "VIXY": FRICTION}
            require_current_rules(_signal(**names, friction=both), cfg2)
        book = {"universe": ["SPY", ticker], "universe_rules": 2}
        with pytest.raises(ValueError, match="must declare its `friction`"):
            require_current_review_rules(_make_manifest(**book), cfg2, is_new_spec=True)
        require_current_review_rules(
            _make_manifest(**book, friction={ticker: FRICTION}), cfg2, is_new_spec=True
        )

    def test_friction_is_in_the_hash_only_when_declared(self, tmp_path):
        for make, digest in (
            (_signal, lambda m: m.spec_hash()),
            (_make_manifest, manifest_spec_hash),
        ):
            assert digest(make(friction={})) == digest(make())
            assert "friction" not in make().to_yaml()
            declared = make(friction={"UVXY": FRICTION})
            wider = make(friction={"UVXY": {**FRICTION, "spread_bps": 9}})
            assert len({digest(m) for m in (make(), declared, wider)}) == 3
        path = declared.save(tmp_path / "manifest.yaml")
        assert load_manifest(path).friction == declared.friction

    @pytest.mark.parametrize(
        "change",
        [
            {"spread_bps": 0},
            {"spread_bps": "in_price"},
            {"fee": -1},
            {"fee": "unknown"},
            {"financing": None},
            {"decay": 1},
        ],
    )
    def test_a_half_written_friction_is_refused(self, change):
        with pytest.raises(ValueError):
            _signal(friction={"UVXY": {**FRICTION, **change}})
        for key in FRICTION:
            short = {k: v for k, v in FRICTION.items() if k != key}
            with pytest.raises(ValueError, match="Field required"):
                _signal(friction={"UVXY": short})

    def test_futures_roots_open_and_closed(self, cfg2):
        rules = cfg2.universe_rules(2)
        opened = ["ES", "VX", "jgb-mini", "6E", "ZB", "MCL", "HO"]
        assert universe_problems(rules, futures=opened) == []
        closed = universe_problems(rules, futures=["ZQ", "SDA"])
        assert len(closed) == 2 and all("never traded" in p for p in closed)
        assert "no signed-off" in universe_problems(rules, futures=["BTC"])[0]
        assert rules.derivative_status("ES_FUT_OPT") == "research"
        assert rules.derivative_status("VIX_OPT") == "unknown"  # permitted, no data

    def test_every_contract_we_have_is_open_but_the_two_signal_inputs(self, cfg2):
        rules = cfg2.universe_rules(2)
        shut = {r for r in load_specs() if rules.derivative_status(r) != "research"}
        assert shut == {"ZQ", "SDA"}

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
        with pytest.raises(ValueError, match="UVXY: a 1.5x product must declare"):
            require_current_condition_universe(on_signal, cfg2, ledger)
        monkeypatch.undo()
        base = book.base.model_copy(update={"universe": ["SPY", "UVXY"]})
        geared = new.model_copy(update={"base": base})
        with pytest.raises(ValueError, match="UVXY: a 1.5x product must declare"):
            require_current_condition_universe(geared, cfg2, ledger)
        declared = ConditionSpec.model_validate(
            {**geared.model_dump(mode="json"), "friction": {"UVXY": FRICTION}}
        )
        assert declared.spec_hash() != geared.spec_hash()
        require_current_condition_universe(declared, cfg2, ledger)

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
        with pytest.raises(ValueError, match="XLE: not in the core pool"):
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
        pool = self._pool(tmp_path, test_db, universe=["VXZ"], universe_rules=2)
        with pytest.raises(TransitionError, match="non-tradable"):
            pool.set_state("pipeline_test", "paper", reason="r")


def test_rules_default_to_version_one():
    assert UniverseRules() == UNIVERSE_RULES_V1
