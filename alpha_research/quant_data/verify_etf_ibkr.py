"""SOP L5.6 ``etf_second_source``: the yfinance ETF lake against IBKR daily history.

Read-only and historical data only: the connection opens the API socket without
ib_insync's startup sync (no positions, orders, executions or account updates are
requested) and the only call made is ``reqHistoricalData``. Never places orders.

Per symbol, two IBKR requests over the symbol's full lake history:
  TRADES        daily close, split-adjusted, not dividend-adjusted
  ADJUSTED_LAST daily close, adjusted for splits and distributions

Compared on a seeded random sample of older sessions plus the most recent
``recent_years`` in full. Thresholds were fixed before the first run and
calibrated on it (2026-11-18, 114 symbols): every disagreement outside QUAL sat in
IBKR's early history — IBKR's bars start in 2011-2017 for 9 symbols, all close
mismatches fell in 2000-2013, every missed ex-date preceded IBKR's first dividend
adjustment, and the correlation test misfired on a T-bill ETF's near-zero returns.
So each test now covers only the span IBKR actually serves, and the old sample is
held to a share rather than to a single day:

  scope   sessions before IBKR's first bar are counted (``before_ibkr_history``),
          not compared.
  close   lake close (as traded, converted to IBKR's split-adjusted space with the
          lake's own split ratios) vs IBKR TRADES close. A day is a mismatch when
          |diff| / IBKR > 0.5%. FAIL when >= 5 mismatches *and* > 5% of compared
          days, not counting days within 2 sessions of a lake corporate action
          (unchanged). WARN for any mismatch in the recent window (corporate-action
          edges included), or off-event mismatches on > 5% of the older sample.
  return  lake ``ret_total`` vs IBKR ADJUSTED_LAST daily return (both on the lake's
          session grid). Share of non-event days within 5bp: FAIL < 80%, WARN < 95%
          (unchanged). Correlation over the recent window only, and only when the
          lake's daily return s.d. there is >= 0.1% (below that rounding dominates):
          FAIL < 0.99, WARN < 0.999.
  exdate  ex-dates implied by jumps in IBKR ADJUSTED_LAST / TRADES vs the lake's
          distribution ex-dates (full overlap, not sampled), from IBKR's first
          implied ex-date on (earlier ones are counted as ``before_ibkr_adjustment``).
          Run only when the ratio is quiet between events (median |jump| on
          non-event days <= 2e-5; otherwise rounding of IBKR prices hides small
          dividends) — else reported ``not_checked``. Misses or unexplained IBKR
          ex-dates are WARN, never FAIL.
  missing IBKR returns no bars for a symbol (no contract, no permission): WARN.
          Lake sessions absent on IBKR (after its first bar) for > 2% of compared
          days: WARN.

Pacing: at most one request every ``min_interval`` seconds (default 10.5 s, i.e.
<= 57 per 10 minutes) and never the same request twice: raw responses are cached
under ``<shared root>/data/ibkr_cache/etf_us_1d/<run date>/`` (git-ignored), so a
rerun on the same date re-requests only what is missing.

Output: data/verification/yfinance/bars/etf_us/<run date>/ibkr_crosscheck.{json,md}
Usage:  python -m alpha_research.quant_data.verify_etf --ibkr-crosscheck
            [--symbols SPY QQQ ...] [--sample 60] [--port 7497]
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import socket
import time
import zlib
from datetime import date
from pathlib import Path
from typing import Any, Callable, Optional

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)

WHATS = ("TRADES", "ADJUSTED_LAST")
CLOSE_TOL = 0.005
CLOSE_FAIL_SHARE, CLOSE_FAIL_MIN = 0.05, 5
RET_TOL = 5e-4
RET_FAIL_CORR, RET_FAIL_SHARE = 0.99, 0.80
RET_WARN_CORR, RET_WARN_SHARE = 0.999, 0.95
RET_MIN_DAYS = 20
RET_CORR_MIN_VOL = 1e-3
CLOSE_OLD_WARN_SHARE = 0.05
EDGE_SESSIONS = 2
MISSING_WARN_SHARE = 0.02
RATIO_NOISE_MAX = 2e-5
RATIO_MIN_DAYS = 60
EXDATE_JUMP_MIN = 1e-4
EXDATE_YIELD_MIN = 5e-4
EXDATE_MATCH_SHARE = 0.90

#: fetch(symbol, what_to_show, duration) -> frame (date, close) or None when IBKR has none
Fetch = Callable[[str, str, str], Optional[pd.DataFrame]]


def port_open(host: str, port: int, timeout: float = 3.0) -> bool:
    """True when something listens on host:port (no API handshake)."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def duration_for(first: pd.Timestamp, today: str) -> str:
    """IBKR duration covering [first, today] in whole years (capped at 30 Y)."""
    years = (pd.Timestamp(today) - pd.Timestamp(first)).days / 365.25
    return f"{min(max(math.ceil(years) + 1, 1), 30)} Y"


def split_adjusted_close(bars: pd.DataFrame, actions: pd.DataFrame) -> pd.Series:
    """Lake close (as traded) in today's share count: close_t / F_t, F_t = product of
    split ratios with ex-date after t (the inverse of the connector's build_clean)."""
    days = bars["session_date"].to_numpy()
    f = np.ones(len(bars))
    splits = actions.loc[actions["split_ratio"] != 1, ["ex_date", "split_ratio"]]
    for ex, ratio in splits.itertuples(index=False):
        f[days < np.datetime64(pd.Timestamp(ex))] *= float(ratio)
    return pd.Series(bars["close"].to_numpy() / f, index=pd.DatetimeIndex(days))


def near_events(sessions: pd.DatetimeIndex, events: pd.DatetimeIndex) -> np.ndarray:
    """Mask of sessions within EDGE_SESSIONS sessions of any event date."""
    mask = np.zeros(len(sessions), dtype=bool)
    for p in sessions.searchsorted(events):
        mask[max(p - EDGE_SESSIONS, 0) : p + EDGE_SESSIONS + 1] = True
    return mask


def recent_cut(sessions: pd.DatetimeIndex, recent_years: float) -> pd.Timestamp:
    """Sessions after this date form the recent window (compared in full)."""
    return sessions[-1] - pd.DateOffset(days=int(round(recent_years * 365.25)))


def sample_dates(
    sessions: pd.DatetimeIndex,
    *,
    sample: int,
    seed: int,
    symbol: str,
    recent_years: float,
) -> pd.DatetimeIndex:
    """The last ``recent_years`` of sessions in full + ``sample`` seeded older sessions."""
    cut = recent_cut(sessions, recent_years)
    recent, older = sessions[sessions > cut], sessions[sessions <= cut]
    rng = np.random.default_rng([seed, zlib.crc32(symbol.encode())])
    picked = rng.choice(len(older), size=min(sample, len(older)), replace=False)
    return older[np.sort(picked)].append(recent)


def _ib_series(frame: Optional[pd.DataFrame]) -> Optional[pd.Series]:
    if frame is None or frame.empty:
        return None
    idx = pd.to_datetime(frame["date"]).dt.tz_localize(None).dt.normalize()
    return pd.Series(frame["close"].to_numpy(dtype=float), index=pd.DatetimeIndex(idx))


def _dates(index: pd.Index, limit: int = 20) -> list[str]:
    return [str(d.date()) for d in index[:limit]]


def compare_symbol(
    bars: pd.DataFrame,
    actions: pd.DataFrame,
    ib_trades: Optional[pd.DataFrame],
    ib_adjusted: Optional[pd.DataFrame],
    *,
    dates: pd.DatetimeIndex,
    recent_after: Optional[pd.Timestamp] = None,
) -> dict[str, Any]:
    """Every L5.6 comparison for one symbol; ``fail`` / ``warn`` like verify_etf.

    ``recent_after``: sessions after it are the recent window (None: all of them)."""
    fails: dict[str, Any] = {}
    warns: dict[str, Any] = {}
    out: dict[str, Any] = {"fail": fails, "warn": warns}
    sessions = pd.DatetimeIndex(bars["session_date"])
    trades, adjusted = _ib_series(ib_trades), _ib_series(ib_adjusted)
    if trades is None and adjusted is None:
        warns["ibkr_missing"] = "IBKR returned no TRADES and no ADJUSTED_LAST bars"
        return out

    acts = actions.copy()
    acts["ex_date"] = pd.to_datetime(acts["ex_date"])
    edge = pd.Series(
        near_events(sessions, pd.DatetimeIndex(acts["ex_date"])), index=sessions
    )
    dates = dates[dates.isin(sessions)]
    ib_start = min(s.index.min() for s in (trades, adjusted) if s is not None)
    out["before_ibkr_history"] = int((dates < ib_start).sum())
    dates = dates[dates >= ib_start]
    edge_d = edge.reindex(dates).to_numpy()
    recent = pd.Series(
        dates > recent_after if recent_after is not None else True, index=dates
    )

    # close vs TRADES
    if trades is None:
        warns["ibkr_trades_missing"] = True
    else:
        lake_c = split_adjusted_close(bars, actions).reindex(dates)
        ib_c = trades[~trades.index.duplicated()].reindex(dates)
        absent = ib_c.isna() & lake_c.notna()
        both = ib_c.notna() & lake_c.notna()
        rel = ((lake_c - ib_c).abs() / ib_c)[both]
        bad = rel > CLOSE_TOL
        bad_core = bad & ~pd.Series(edge_d, index=dates)[both]
        out["close"] = {
            "compared": int(both.sum()),
            "absent_on_ibkr": int(absent.sum()),
            "median_abs_pct": float(rel.median() * 100) if len(rel) else None,
            "share_within_0.5pct": float(1 - bad.mean()) if len(rel) else None,
            "mismatch": int(bad.sum()),
            "mismatch_off_event": int(bad_core.sum()),
        }
        if len(rel) and bad.any():
            info = {"n": int(bad.sum()), "dates": _dates(rel.index[bad])}
            many = (
                bad_core.sum() >= CLOSE_FAIL_MIN and bad_core.mean() > CLOSE_FAIL_SHARE
            )
            rec = recent[both]
            old_core = bad_core[~rec]
            out["close"]["mismatch_recent"] = int(bad[rec].sum())
            if many:
                fails["close_mismatch"] = info
            elif bad[rec].any() or (
                len(old_core) and old_core.mean() > CLOSE_OLD_WARN_SHARE
            ):
                warns["close_mismatch"] = info
        if len(lake_c) and absent.mean() > MISSING_WARN_SHARE:
            warns["sessions_absent_on_ibkr"] = {
                "n": int(absent.sum()),
                "dates": _dates(lake_c.index[absent]),
            }

    # total return vs ADJUSTED_LAST
    if adjusted is None:
        warns["ibkr_adjusted_missing"] = True
    else:
        adj_grid = adjusted[~adjusted.index.duplicated()].reindex(sessions)
        ib_r = adj_grid.pct_change(fill_method=None).reindex(dates)
        lake_r = pd.Series(bars["ret_total"].to_numpy(), index=sessions).reindex(dates)
        ok = ib_r.notna() & lake_r.notna()
        diff = (lake_r - ib_r).abs()[ok]
        plain = ~pd.Series(edge_d, index=dates)[ok]
        within = float((diff[plain] <= RET_TOL).mean()) if plain.any() else None
        rok = ok & recent
        corr_all = float(lake_r[ok].corr(ib_r[ok])) if ok.sum() > 2 else None
        corr = float(lake_r[rok].corr(ib_r[rok])) if rok.sum() > 2 else None
        vol = float(lake_r[rok].std()) if rok.sum() > 2 else None
        gate_corr = (
            corr is not None
            and rok.sum() >= RET_MIN_DAYS
            and vol is not None
            and vol >= RET_CORR_MIN_VOL
        )
        out["return"] = {
            "compared": int(ok.sum()),
            "corr": corr,
            "corr_all_dates": corr_all,
            "recent_daily_sd": vol,
            "corr_gated": bool(gate_corr),
            "share_within_5bp": within,
            "max_abs_bp": float(diff.max() * 1e4) if len(diff) else None,
        }
        if ok.sum() >= RET_MIN_DAYS and within is not None:
            worst = diff[plain].sort_values(ascending=False).index
            info = {
                "corr": corr,
                "share_within_5bp": within,
                "worst": _dates(worst, 10),
            }
            low = corr if gate_corr else 1.0
            if low < RET_FAIL_CORR or within < RET_FAIL_SHARE:
                fails["return_mismatch"] = info
            elif low < RET_WARN_CORR or within < RET_WARN_SHARE:
                warns["return_mismatch"] = info

    out["exdate"] = exdate_check(bars, acts, trades, adjusted, edge)
    if out["exdate"].get("warn"):
        warns["exdate"] = out["exdate"]["warn"]
    return out


def exdate_check(
    bars: pd.DataFrame,
    acts: pd.DataFrame,
    trades: Optional[pd.Series],
    adjusted: Optional[pd.Series],
    edge: pd.Series,
) -> dict[str, Any]:
    """Ex-dates implied by IBKR's adjusted / unadjusted ratio vs the lake's."""
    if trades is None or adjusted is None:
        return {"status": "not_checked", "reason": "needs both IBKR series"}
    sessions = edge.index
    ratio = adjusted[~adjusted.index.duplicated()].reindex(sessions) / trades[
        ~trades.index.duplicated()
    ].reindex(sessions)
    jump = (ratio / ratio.shift() - 1).abs()
    quiet = jump[~edge.to_numpy()].dropna()
    if len(quiet) < RATIO_MIN_DAYS:
        return {"status": "not_checked", "reason": f"only {len(quiet)} quiet days"}
    noise = float(quiet.median())
    if noise > RATIO_NOISE_MAX:
        return {
            "status": "not_checked",
            "reason": f"ratio noise {noise:.1e} > {RATIO_NOISE_MAX:.0e} (IBKR rounding)",
        }
    threshold = max(20 * noise, EXDATE_JUMP_MIN)
    implied = jump.index[(jump > threshold).to_numpy()]

    close = pd.Series(bars["close"].to_numpy(), index=sessions)
    dist = acts[(acts["dividend"] + acts["capital_gain"]) > 0]
    pos = sessions.searchsorted(dist["ex_date"])
    prev = close.iloc[np.clip(pos - 1, 0, len(sessions) - 1)].to_numpy()
    yld = (dist["dividend"] + dist["capital_gain"]).to_numpy() / prev
    covered = jump.reindex(dist["ex_date"]).notna().to_numpy()
    material = dist["ex_date"][(yld >= max(EXDATE_YIELD_MIN, 3 * threshold)) & covered]
    if not len(implied):
        return {
            "status": "not_checked",
            "reason": "IBKR shows no distribution adjustment",
            "lake_material_exdates": len(material),
        }
    adj_start = sessions[max(sessions.searchsorted(implied.min()) - 1, 0)]
    before = int((material < adj_start).sum())
    material = material[material >= adj_start]

    def near(day: pd.Timestamp, pool: pd.DatetimeIndex) -> bool:
        p = sessions.searchsorted(day)
        window = sessions[max(p - 1, 0) : p + 2]
        return bool(window.isin(pool).any())

    found = [d for d in material if near(d, implied)]
    lake_events = pd.DatetimeIndex(acts["ex_date"])
    unexplained = [d for d in implied if not near(d, lake_events)]
    res: dict[str, Any] = {
        "status": "checked",
        "ratio_noise": noise,
        "ibkr_adjusted_from": str(adj_start.date()),
        "before_ibkr_adjustment": before,
        "lake_material_exdates": len(material),
        "found_on_ibkr": len(found),
        "ibkr_implied": len(implied),
        "unexplained_ibkr": len(unexplained),
    }
    warn: dict[str, Any] = {}
    if len(material) and len(found) / len(material) < EXDATE_MATCH_SHARE:
        missed = [d for d in material if d not in found]
        warn["missing_on_ibkr"] = {
            "n": len(missed),
            "dates": _dates(pd.DatetimeIndex(missed)),
        }
    if unexplained:
        warn["unexplained_ibkr"] = {
            "n": len(unexplained),
            "dates": _dates(pd.DatetimeIndex(unexplained)),
        }
    if warn:
        res["warn"] = warn
    return res


def crosscheck(
    lake: dict[str, tuple[pd.DataFrame, pd.DataFrame]],
    fetch: Fetch,
    *,
    today: str,
    sample: int = 60,
    seed: int = 20261118,
    recent_years: float = 2.0,
) -> dict[str, Any]:
    """L5.6 over every symbol in ``lake`` ({symbol: (bars, actions)})."""
    per_symbol: dict[str, Any] = {}
    for sym, (bars, actions) in lake.items():
        sessions = pd.DatetimeIndex(bars["session_date"])
        duration = duration_for(sessions[0], today)
        frames = {what: fetch(sym, what, duration) for what in WHATS}
        dates = sample_dates(
            sessions, sample=sample, seed=seed, symbol=sym, recent_years=recent_years
        )
        res = compare_symbol(
            bars,
            actions,
            frames["TRADES"],
            frames["ADJUSTED_LAST"],
            dates=dates,
            recent_after=recent_cut(sessions, recent_years),
        )
        res["status"] = "FAIL" if res["fail"] else ("WARN" if res["warn"] else "PASS")
        per_symbol[sym] = res
    statuses = [r["status"] for r in per_symbol.values()]
    status = (
        "FAIL" if "FAIL" in statuses else ("WARN" if "WARN" in statuses else "PASS")
    )
    return {
        "check": "L5.6 etf_second_source",
        "run_date": today,
        "params": {"sample": sample, "seed": seed, "recent_years": recent_years},
        "status": status if per_symbol else "WARN",
        "counts": {s: statuses.count(s) for s in ("PASS", "WARN", "FAIL")},
        "missing_on_ibkr": sorted(
            s for s, r in per_symbol.items() if "ibkr_missing" in r["warn"]
        ),
        "per_symbol": per_symbol,
    }


class IBKRFetcher:
    """Paced, cached IBKR daily-history fetcher over ``core.ibkr_client.IBKRClient``."""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        client_id: int,
        cache_dir: Path,
        min_interval: float = 10.5,
        timeout: float = 30.0,
    ):
        self.host, self.port, self.client_id = host, port, client_id
        self.cache_dir, self.min_interval, self.timeout = (
            cache_dir,
            min_interval,
            timeout,
        )
        self.requests = 0
        self._last = 0.0
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self.client: Any = None

    def connect(self) -> Optional[str]:
        """None when connected, else the reason (nothing is written on failure)."""
        where = f"{self.host}:{self.port}"
        if not port_open(self.host, self.port):
            return f"IB Gateway/TWS not reachable on {where}"
        from core.ibkr_client import IBKRClient

        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        self.client = IBKRClient(client_id=self.client_id)
        ok = self._loop.run_until_complete(
            self.client.connect_historical_only(self.host, self.port, self.timeout)
        )
        if not ok:
            return (
                f"IB Gateway/TWS on {where} refused the API connection "
                f"(logged in? API enabled? client id {self.client_id} free?)"
            )
        return None

    def close(self) -> None:
        if self.client is not None:
            self.client.ib.disconnect()
        if self._loop is not None:
            self._loop.close()

    def _cache(self, symbol: str, what: str) -> Path:
        return self.cache_dir / f"{symbol}_{what}.parquet"

    def __call__(self, symbol: str, what: str, duration: str) -> Optional[pd.DataFrame]:
        path = self._cache(symbol, what)
        if path.exists():
            return pd.read_parquet(path)
        wait = self.min_interval - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.monotonic()
        self.requests += 1
        try:
            frame = self._loop.run_until_complete(
                self.client.get_historical_data(
                    symbol,
                    "STK",
                    duration=duration,
                    interval="1 day",
                    what_to_show=what,
                )
            )
        except Exception as e:  # noqa: BLE001 - one symbol must not stop the run
            log.warning("IBKR %s %s: %s", symbol, what, e)
            return None
        if frame is None or frame.empty:
            return None  # not cached: a rerun asks again
        frame = frame[["date", "close"]].copy()
        frame["date"] = pd.to_datetime(frame["date"]).dt.tz_localize(None)
        path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_parquet(path, index=False)
        return frame


def load_lake(settings: Any, symbols: Optional[list[str]] = None) -> dict:
    """{symbol: (bars, actions)} from the clean ETF lake (manifest order)."""
    from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
    from alpha_research.quant_data.pipelines.ingest_etf_bars import ACTIONS_ID, BARS_ID
    from alpha_research.quant_data.spec import DatasetLayer

    lake = DataLakeConfig(root=settings.data_lake_root)
    bars_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=BARS_ID)
    actions_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=ACTIONS_ID)
    manifest = json.loads((bars_root / "_ingest_manifest.json").read_text())
    known = [e["symbol"] for e in manifest.get("files", [])]
    wanted = [s.upper() for s in symbols] if symbols else known
    unknown = sorted(set(wanted) - set(known))
    if unknown:
        raise SystemExit(f"not in the ETF lake: {', '.join(unknown)}")
    return {
        sym: (
            pd.read_parquet(bars_root / f"symbol={sym}" / "part-000.parquet"),
            pd.read_parquet(actions_root / f"symbol={sym}" / "part-000.parquet"),
        )
        for sym in wanted
    }


def write_report(report: dict, out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    path = out / "ibkr_crosscheck.json"
    path.write_text(json.dumps(report, indent=2, default=str) + "\n")
    c = report["counts"]
    lines = [
        f"# ETF L5.6 second source (yfinance vs IBKR) — {report['run_date']}",
        "",
        f"**Status: {report['status']}** — {len(report['per_symbol'])} symbols: "
        f"{c['PASS']} PASS, {c['WARN']} WARN, {c['FAIL']} FAIL; "
        f"{report.get('ibkr_requests', 0)} IBKR requests",
        "",
        f"- Params: `{json.dumps(report['params'])}`",
        f"- No IBKR bars: {', '.join(report['missing_on_ibkr']) or '—'}",
        "",
        "| symbol | status | close compared | median abs % | within 0.5% | ret corr | within 5bp "
        "| ex-dates found / lake | FAIL | WARN |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]

    def fmt(x: Any, spec: str) -> str:
        return "—" if x is None else format(x, spec)

    for sym, r in report["per_symbol"].items():
        cl, rt, ex = r.get("close", {}), r.get("return", {}), r.get("exdate", {})
        exs = (
            f"{ex['found_on_ibkr']}/{ex['lake_material_exdates']}"
            if ex.get("status") == "checked"
            else "not checked"
        )
        lines.append(
            f"| {sym} | {r['status']} | {cl.get('compared', '—')} "
            f"| {fmt(cl.get('median_abs_pct'), '.3f')} | {fmt(cl.get('share_within_0.5pct'), '.1%')} "
            f"| {fmt(rt.get('corr'), '.4f')} | {fmt(rt.get('share_within_5bp'), '.1%')} | {exs} "
            f"| {', '.join(r['fail']) or '—'} | {', '.join(r['warn']) or '—'} |"
        )
    (out / "ibkr_crosscheck.md").write_text("\n".join(lines) + "\n")
    return path


def run(
    *,
    symbols: Optional[list[str]] = None,
    sample: int = 60,
    seed: int = 20261118,
    recent_years: float = 2.0,
    host: Optional[str] = None,
    port: Optional[int] = None,
    client_id: Optional[int] = None,
    min_interval: float = 10.5,
    today: Optional[str] = None,
    repo: Optional[Path] = None,
) -> int:
    """CLI body. 0 when the check ran (whatever its status), 2 when IBKR is unreachable."""
    from alpha_research.quant_data.pipelines.ingest_etf_bars import BARS_ID
    from alpha_research.quant_data.qconfig import QuantDataSettings
    from alpha_research.quant_data.tracker import record_safely
    from core.config import settings as app_settings
    from core.paths import repo_root, shared_path

    today = today or date.today().isoformat()
    fetcher = IBKRFetcher(
        host=host or app_settings.ibkr.host,
        port=int(port or app_settings.ibkr.port),
        client_id=int(client_id or app_settings.ibkr.client_id_for("research")),
        cache_dir=shared_path("data", "ibkr_cache", "etf_us_1d", today),
        min_interval=min_interval,
    )
    problem = fetcher.connect()
    if problem:
        print(
            f"{problem}. Start IB Gateway or TWS, log in, enable the API, then rerun."
        )
        print("Nothing was written (no report, no ledger event).")
        fetcher.close()
        return 2
    try:
        lake = load_lake(QuantDataSettings.from_env(), symbols)
        report = crosscheck(
            lake,
            fetcher,
            today=today,
            sample=sample,
            seed=seed,
            recent_years=recent_years,
        )
    finally:
        fetcher.close()
    report["ibkr_requests"] = fetcher.requests
    out = (repo or repo_root()) / "data/verification/yfinance/bars/etf_us" / today
    path = write_report(report, out)
    c = report["counts"]
    record_safely(
        "verify",
        BARS_ID.slug(),
        f"L5.6 IBKR cross-check: {len(report['per_symbol'])} symbols "
        f"({c['PASS']} PASS, {c['WARN']} WARN, {c['FAIL']} FAIL); "
        f"no IBKR bars {len(report['missing_on_ibkr'])}; sample {sample} + last "
        f"{recent_years:g}y",
        status=report["status"],
        ref=str(path),
    )
    print("L5.6 STATUS", report["status"], "->", path)
    return 0
