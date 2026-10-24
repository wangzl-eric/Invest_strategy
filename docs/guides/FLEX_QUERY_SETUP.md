# IBKR Flex Query Setup Guide

This guide explains how to set up and use IBKR Flex Queries to fetch historical trade data.

## Why Flex Queries?

The TWS API (`ib_insync`) only returns trades from the **current session**. For historical trade data beyond today, you need Flex Queries.

| Method | Data Available |
|--------|---------------|
| TWS API | Current session trades only |
| Flex Queries | Up to 365 days of trade history |

## Quick Start

### Step 1: Create a Flex Query in IBKR

1. **Log into IBKR Account Management**
   - Go to: https://www.interactivebrokers.com/sso/Login

2. **Navigate to Flex Queries**
   - Menu: **Performance & Reports → Flex Queries → Activity Flex Query**

3. **Create New Query**
   - Click **"Create"** or **"+"**
   - Give it a name: e.g., `TradeHistory`
   - Set date period: Last 365 days (or custom)

4. **Configure Query Sections**
   Enable these sections:
   - ✅ **Trades** (required for trade history)
   - ✅ **Open Positions** (optional)
   - ✅ **Cash Transactions** (optional, for dividends/deposits)

5. **Save and Note the Query ID**
   - After saving, you'll see a **Query ID** (e.g., `123456`)
   - Note this down

### Step 2: Generate a Flex Web Service Token

1. In Flex Queries page, click **"Configure Flex Web Service"**
2. Click **"Generate Token"**
3. Set token validity to **365 days**
4. **Copy the token** (shown only once!)

### Step 3: Configure Your App

Edit `config/app_config.yaml`:

```yaml
flex_query:
  token: "your_flex_token_here"  # The token you generated
  trade_query_id: "123456"       # Your Query ID for trades
  position_query_id: ""          # Optional: separate query for positions
  activity_query_id: ""          # Optional: combined query
```

### Step 4: Fetch Trade History

**Option A: Via API (Recommended)**

```bash
# Check if configured
curl http://localhost:8000/api/flex-query/status

# Fetch trades
curl -X POST "http://localhost:8000/api/flex-query/fetch-trades"

# Fetch all data (trades + positions + cash)
curl -X POST "http://localhost:8000/api/flex-query/fetch-all"
```

**Option B: Via Swagger UI**

1. Open http://localhost:8000/docs
2. Find `/api/flex-query/fetch-trades`
3. Click "Try it out" → "Execute"

**Option C: Via Python Script**

```python
import asyncio
from backend.flex_query_client import FlexQueryClient
from backend.flex_importer import import_flex_query_result

async def fetch_trades():
    client = FlexQueryClient(token="your_token")
    result = await client.fetch_statement(query_id="123456")

    # Import to database
    import_result = import_flex_query_result(result)
    print(f"Imported {import_result['trades_imported']} trades")

    # Or access directly
    for trade in result.trades:
        print(f"{trade.trade_date}: {trade.side} {trade.quantity} {trade.symbol} @ {trade.price}")

asyncio.run(fetch_trades())
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/flex-query/status` | GET | Check if Flex Query is configured |
| `/api/flex-query/fetch-trades` | POST | Fetch and import trade history |
| `/api/flex-query/fetch-all` | POST | Fetch trades, positions, and cash transactions |

### Query Parameters

Both fetch endpoints accept optional parameters:

- `query_id` - Override the configured Query ID
- `token` - Override the configured token (useful for testing)

Example:
```bash
curl -X POST "http://localhost:8000/api/flex-query/fetch-trades?query_id=789012"
```

## Data Retrieved

### Trades (FlexTrade)
- Account ID, Trade ID, Execution ID
- Symbol, Description, Security Type
- Trade Date/Time, Settlement Date
- Side (BUY/SELL), Quantity, Price
- Proceeds, Commission, Tax
- Realized P&L

### Positions (FlexPosition)
- Symbol, Quantity
- Cost Basis (price and money)
- Market Price, Market Value
- Unrealized P&L, Realized P&L

### Cash Transactions (FlexCashTransaction → `cash_transactions` table)
- Date/time, report date, settle date, amount, currency, `fxRateToBase`
- Type (Dividends, Withholding Tax, Broker Interest, Deposits/Withdrawals, ...)
- Description, symbol, conid
- Only `DETAIL` rows are kept; keyed on `(account_id, transactionID)`
- `is_external_flow` is true for Deposits/Withdrawals only; dividends, tax and
  interest stay inside the return

### Daily NAV (EquitySummaryByReportDateInBase → `pnl_history` + `account_snapshots`)
- One row per `reportDate`, in the account's **base currency** (read from the
  statement — HKD for this account, not assumed USD)
- `pnl_history.total_pnl` = NAV(t) − NAV(prev) − deposits/withdrawals with
  `reportDate` in (prev, t], so `daily_return` is net of capital flows
- `account_snapshots` carries cash (`total_cash_value`) and gross position value

### MTM Performance (MTMPerformanceSummaryInBase → `mtm_performance_summary` table)
- Period P&L per underlying in base currency (transaction MTM, prior-open MTM,
  commissions, other, total), plus account-level lines such as "P/L on FX
  Translation" and "Broker Interest"; the grand "Total P/L" row is dropped
- Replaces the retired `mark-to-market` CSV query; a re-import of the same
  period replaces that period's rows

Every importer is idempotent: re-importing a statement updates rows in place
and adds nothing. To import a saved statement without calling the API:

```bash
python -m core.flex_importer data/flex_reports/<date>/activity/<file>.xml
```

## Recommended Flex Query Configuration

For a comprehensive trade history query, enable these fields in IBKR:

**Trade Section:**
- accountId, tradeID, ibExecID
- symbol, description, assetCategory
- tradeDate, tradeTime, settleDateTarget
- buySell, quantity, tradePrice
- proceeds, ibCommission, taxes
- cost, fifoPnlRealized
- currency, exchange, orderType

**Open Positions Section:**
- symbol, position, markPrice
- positionValue, costBasisPrice, costBasisMoney
- fifoPnlUnrealized, fifoPnlRealized

**Net Asset Value (NAV) in Base:** enable "by report date" so the statement
carries one `EquitySummaryByReportDateInBase` row per day.

**Cash Transactions:** Detail level (not Summary).

**Mark-to-Market Performance Summary in Base:** all fields.

## Troubleshooting

### "Flex Query request failed"
- Verify your token is valid and not expired
- Check the Query ID is correct
- Ensure the query is active in IBKR

### "Statement still generating" (1019)
- Large date ranges take longer to generate
- The client polls the same reference code at most 6 times, 10 s apart, then gives up
  until the next attempt (see *Fetch schedule and error policy* below)

### "No trades found"
- Verify the query includes the "Trades" section
- Check the date range in your query configuration
- Make sure you have trades in that period

### Token Expired
- Tokens are valid for 1 year by default
- Generate a new token in IBKR Account Management
- Update `config/app_config.yaml`

## Security Notes

⚠️ **Keep your Flex token secure!**
- Don't commit it to version control
- Consider using environment variables: `FLEX_TOKEN=xxx`
- The token allows read-only access to your account data

## Fetch schedule and error policy

Every fetch goes through `core/flex_fetch.py` (dashboard plan A8, 2026-10-23). There are
**no retry loops**: a burst of requests can lock the token out for hours (error 1025).

- **Scheduled**: the backend fetches every configured query once each morning at
  `flex_query.schedule_time_hkt` (default `08:30`, Asia/Hong_Kong). If the backend was
  down at that time, it makes this morning's attempt a minute after it starts. Turn it
  off with `flex_query.scheduled_fetch_enabled: false` (env `FLEX_SCHEDULED_FETCH_ENABLED`).
- **Manual**: the dashboard's *Fetch Flex Query* button (`POST /api/flex-query/fetch-all-reports`)
  and the other `/api/flex-query/*` fetch endpoints. They answer **429** within 10 minutes
  of the previous attempt and during a 1025 lockout; `?force=true` overrides both (only
  when you know the lockout has cleared).
- **Errors**: one request per query, and no further queries after an IBKR error.
  `1025` and `1001` / `1018` block automatic fetches until the next day's slot; any other
  error waits for the next scheduled morning.
- **Status**: every attempt is stored in `flex_fetch_log`; `GET /api/data-health/flex-fetch`
  returns the last attempt, last success and next slot. The dashboard header and the
  Data Health tab show them.

Do not add a cron job that calls `FlexQueryClient` directly: it would bypass this policy.
