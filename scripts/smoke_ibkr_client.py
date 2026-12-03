"""Live smoke test of core.ibkr_client against a running IB Gateway (paper).

Exercises every method fixed in the 2026-10 client repair and prints PASS / FAIL /
SKIP per check. Prints presence and counts only — never account values, positions
or P&L amounts — so the output is safe to share.

Prerequisites: IB Gateway running and logged in, API enabled (Configure → Settings →
API), "Read-Only API" ticked, and IBKR_PORT in .env = the Gateway socket port.

The guard is the ACCOUNT, not the port (ports are user-configurable): paper account
ids start with "D". A live account is refused unless --allow-live is given; even then
the connection is read-only and only presence / counts are printed.

Usage: PYTHONPATH=. python scripts/smoke_ibkr_client.py [--allow-live]
"""

import asyncio
import sys
import traceback

from core.config import settings
from core.ibkr_client import IBKRClient

RESULTS = []


def report(name, ok, detail=""):
    status = {True: "PASS", False: "FAIL", None: "SKIP"}[ok]
    RESULTS.append((name, status))
    print(f"[{status}] {name}{(' — ' + detail) if detail else ''}", flush=True)


async def check(name, coro_fn):
    try:
        await coro_fn()
    except Exception as e:  # noqa: BLE001
        report(name, False, f"{type(e).__name__}: {str(e)[:160]}")
        traceback.print_exc(limit=1)


async def main() -> int:
    print(
        f"host={settings.ibkr.host} port={settings.ibkr.port} readonly={settings.ibkr.readonly} "
        f"market_data_type={settings.ibkr.market_data_type}"
    )
    allow_live = "--allow-live" in sys.argv
    if not settings.ibkr.readonly:
        print("Refusing to run: IBKR_READONLY is false.")
        return 2

    client = IBKRClient(client_id=91)  # smoke test: its own id
    client.max_retries = 1
    if not await client.connect():
        report(
            "connect",
            False,
            "is IB Gateway running, logged in, API enabled on this port?",
        )
        return 1
    accounts = client.ib.managedAccounts()
    live = [a for a in accounts if not a.startswith("D")]
    if live and not allow_live:
        await client.disconnect(force=True)
        print(
            f"Refusing to run: LIVE account(s) {['…' + a[-2:] for a in live]} on port {settings.ibkr.port}. "
            "Log in to the paper account, or pass --allow-live (read-only, counts only)."
        )
        return 2
    report(
        "connect",
        True,
        f"clientId=91 readonly={settings.ibkr.readonly} accounts={['…' + a[-2:] for a in accounts]} "
        f"type={'LIVE' if live else 'PAPER'}",
    )

    async def summary():
        s = await client.get_account_summary()
        tags = [
            k
            for k in ("NetLiquidation", "TotalCashValue", "BuyingPower")
            if s.get(k) is not None
        ]
        report(
            "account summary",
            len(tags) == 3,
            f"tags present {tags}, currency {s.get('Currency')}",
        )

    async def positions():
        p = await client.get_positions()
        report(
            "positions",
            True,
            f"{len(p)} positions, types {sorted({x['contract']['secType'] for x in p})}",
        )

    async def pnl():
        p = await client.get_pnl(wait_seconds=8)
        got = {
            k: p[k] is not None for k in ("dailyPnL", "unrealizedPnL", "realizedPnL")
        }
        report(
            "pnl via reqPnL",
            any(got.values()),
            f"received {got} (None = IB sent nothing)",
        )

    async def trades():
        t = await client.get_trades()
        report(
            "executions (today)",
            True,
            f"{len(t)} executions, commissions present {all(x['commission'] is not None for x in t)}",
        )

    async def quote():
        q = await client.get_quote("SPY")
        has = any(q[k] is not None for k in ("bid", "ask", "last", "close"))
        report(
            "quote SPY (cancelled after)",
            has,
            f"market_data_type {q['market_data_type']}, fields {[k for k in ('bid', 'ask', 'last', 'close') if q[k] is not None]}",
        )

    async def hist():
        df = await client.get_historical_data("SPY", duration="5 D", interval="1 day")
        report("historical SPY 5 D", len(df) > 0, f"{len(df)} bars")

    async def fut():
        d = await client.get_contract_details("ES", exchange="CME", sec_type="FUT")
        cl = await client.get_contract_details("CL", exchange="NYMEX", sec_type="FUT")
        report(
            "futures contract details (ES CME, CL NYMEX continuous)",
            bool(d) and bool(cl),
            f"ES {len(d)} contracts, CL {len(cl)}",
        )

    async def chain():
        c = await client.get_options_chain("SPY")
        report(
            "options chain SPY",
            bool(c.get("expirations")),
            f"{len(c.get('expirations', []))} expirations",
        )

    async def news():
        providers = await client.ib.reqNewsProvidersAsync()
        a = await client.get_news_articles("SPY", provider_code="ALL", max_articles=3)
        report(
            "news (providers + SPY headlines)",
            True,
            f"providers {[p.code for p in providers]}, {len(a)} headlines",
        )

    async def bulletins():
        b = await client.get_market_bulletins(wait_seconds=2)
        report("market bulletins", True, f"{len(b)} bulletins")

    for name, fn in [
        ("summary", summary),
        ("positions", positions),
        ("pnl", pnl),
        ("trades", trades),
        ("quote", quote),
        ("historical", hist),
        ("futures", fut),
        ("chain", chain),
        ("news", news),
        ("bulletins", bulletins),
    ]:
        await check(name, fn)

    await client.disconnect(force=True)
    failed = [n for n, s in RESULTS if s == "FAIL"]
    print(
        f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} passed; failed: {failed or 'none'}"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
