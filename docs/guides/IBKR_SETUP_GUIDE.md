# IBKR Account Setup Guide

## How IBKR Authentication Works

**Important**: IBKR API does NOT use username/password directly in the application. Instead:

1. You log into **TWS (Trader Workstation)** or **IB Gateway** with your IBKR username/password
2. TWS/Gateway runs locally on your computer and exposes an API socket
3. This application connects to TWS/Gateway via the local socket
4. TWS/Gateway handles all authentication with IBKR servers

## Step-by-Step Setup

### Step 1: Install TWS or IB Gateway

1. Download **TWS** (Trader Workstation) or **IB Gateway** from:
   - https://www.interactivebrokers.com/en/index.php?f=16042
   - **IB Gateway** is recommended (lighter, no GUI needed)

2. Install and launch the application

3. **Log in with your IBKR username and password** when TWS/Gateway starts

### Step 2: Enable API Access in TWS/Gateway

1. In TWS: Go to **Configure → API → Settings**
2. Enable **"Enable ActiveX and Socket Clients"**
3. Set **Socket port** to:
   - `7497` for **paper trading** (recommended for testing)
   - `7496` for **live trading** (real money)
4. Add `127.0.0.1` to **"Trusted IPs"** (click "Add" button)
5. Click **"OK"** and **restart TWS/Gateway**

### Step 3: Configure the Application

Edit `config/app_config.yaml`:

```yaml
ibkr:
  host: "127.0.0.1"           # Localhost (TWS/Gateway runs locally)
  port: 7497                  # 7497 for paper, 7496 for live
  client_id: 1                # Any unique integer
  timeout: 30

database:
  url: "sqlite:///./ibkr_analytics.db"
  echo: false

app:
  debug: false
  log_level: "INFO"
  update_interval_minutes: 15  # How often to fetch data automatically
```

### Step 4: Start TWS/Gateway

**IMPORTANT**: TWS/Gateway must be running before starting this application!

1. Launch TWS or IB Gateway
2. Log in with your IBKR credentials
3. Keep it running (minimize it if using IB Gateway)

### Step 5: Start the Application

Run the startup script:

```bash
./start.sh
```

This will:
- Start the backend API server (port 8000)
- Start the frontend dashboard (port 8050)
- **Note**: The scheduler will NOT start automatically - you need to manually trigger data fetching

### Step 6: Fetch Your Account Data

You have two options:

#### Option A: Manual Fetch (Recommended for First Time)

1. Open your browser to: `http://localhost:8000/docs`
2. Find the `/api/fetch-data` endpoint
3. Click "Try it out"
4. Optionally enter your account ID (leave blank to auto-detect)
5. Click "Execute"

Or use curl:

```bash
curl -X POST "http://localhost:8000/api/fetch-data?account_id=YOUR_ACCOUNT_ID"
```

#### Option B: Start Automatic Scheduler

Create a script to start the scheduler (or add it to your startup):

```python
# bin/start_scheduler.py
import asyncio
from backend.scheduler import scheduler
from backend.ibkr_client import IBKRClient

async def main():
    # Connect to IBKR
    ibkr_client = IBKRClient()
    await ibkr_client.connect()

    # Start scheduler (replace with your account ID)
    scheduler.start(account_id="YOUR_ACCOUNT_ID")

    print("Scheduler started! Data will be fetched every 15 minutes.")
    print("Press Ctrl+C to stop.")

    # Keep running
    try:
        while True:
            await asyncio.sleep(60)
    except KeyboardInterrupt:
        scheduler.stop()
        await ibkr_client.disconnect()
        print("Scheduler stopped.")

if __name__ == "__main__":
    asyncio.run(main())
```

Run it:
```bash
python bin/start_scheduler.py
```

### Step 7: View Your Data

1. Open the dashboard: `http://localhost:8050`
2. You should see:
   - **Overview**: Account summary and value chart
   - **Positions**: Your current positions
   - **Performance**: Returns and risk metrics
   - **Trades**: Trade history

## Troubleshooting

### "Failed to connect to IBKR TWS/Gateway"

**Solutions:**
1. ✅ Make sure TWS/Gateway is running and you're logged in
2. ✅ Check that API is enabled in TWS/Gateway settings
3. ✅ Verify port number matches (7497 for paper, 7496 for live)
4. ✅ Ensure `127.0.0.1` is in Trusted IPs
5. ✅ Restart TWS/Gateway after changing API settings
6. ✅ Check firewall isn't blocking localhost connections

### "No account snapshot found"

**Solutions:**
1. ✅ Make sure you've fetched data at least once (use `/api/fetch-data`)
2. ✅ Verify TWS/Gateway is connected to your account
3. ✅ Check backend logs for errors

### "Connection refused"

**Solutions:**
1. ✅ TWS/Gateway must be running BEFORE starting this application
2. ✅ Check the port in `config/app_config.yaml` matches TWS/Gateway port
3. ✅ Try restarting TWS/Gateway

## Security Notes

- ✅ **Never commit** your IBKR credentials to version control
- ✅ TWS/Gateway handles authentication - no passwords in this app
- ✅ Only allow `127.0.0.1` in Trusted IPs (local connections only)
- ✅ Use paper trading port (7497) for testing
- ✅ Keep TWS/Gateway updated

## Finding Your Account ID

Your account ID is usually:
- Displayed in TWS/Gateway when you log in
- Found in TWS: Account → Account Window
- Format: Usually starts with "DU" (for demo) or "U" (for live)

You can also leave `account_id` blank when fetching - the system will auto-detect it from your account.

## Next Steps

1. ✅ Set up TWS/Gateway and enable API
2. ✅ Configure `config/app_config.yaml`
3. ✅ Start TWS/Gateway and log in
4. ✅ Run `./start.sh` to start the application
5. ✅ Fetch data using `/api/fetch-data` endpoint
6. ✅ View dashboard at `http://localhost:8050`
7. ✅ Set up scheduler for automatic updates (optional)

## L5.6 ETF cross-check (yfinance lake vs IBKR history)

SOP check L5.6 `etf_second_source` compares the yfinance ETF lake with IBKR daily
history. It only requests historical market data: the connection skips ib_insync's
startup sync (no positions, orders, executions or account updates) and never sends
an order. Claude cannot log in for you, so this is the owner's step:

1. **Start IB Gateway** (recommended; TWS works too) and log in to the account that
   holds the market-data subscriptions. A paper login works only if market data is
   shared with the paper account.
2. **API settings** (Gateway: *Configure → Settings → API → Settings*; TWS:
   *File/Edit → Global Configuration → API → Settings*):
   - **Enable ActiveX and Socket Clients**: on
   - **Read-Only API**: on
   - **Trusted IPs**: `127.0.0.1`
   - **Socket port**: note it. Defaults: IB Gateway 4001 live / 4002 paper;
     TWS 7496 live / 7497 paper.
3. **Run from the main checkout** (one command; about 40 minutes for all 114
   symbols, because requests are paced at one per 10.5 s):

   ```bash
   PYTHONPATH=. python -m alpha_research.quant_data.verify_etf --ibkr-crosscheck --port 4001
   ```

   Use the port from step 2. Without `--port` the configured `IBKR_PORT` is used
   (`config/app_config.yaml` sets 7497, i.e. TWS paper; an `IBKR_PORT` in `.env`
   wins over the YAML). The client id is the research id (`IBKR_CLIENT_ID_RESEARCH`,
   default 3); if a research notebook already holds it, add `--client-id 13`.
   For a quick smoke test first: `--symbols SPY QQQ GLD`.

If nothing listens on the port, the command prints
`IB Gateway/TWS not reachable on host:port` and writes nothing. When it runs, it
writes `data/verification/yfinance/bars/etf_us/<date>/ibkr_crosscheck.{json,md}` and
one `verify` event in the data tracker; the sign-off stays the owner's
(`python -m alpha_research.quant_data.tracker signoff ...`). Raw IBKR responses are
cached under `data/ibkr_cache/etf_us_1d/<date>/` (git-ignored), so a rerun on the
same day only asks IBKR for what is still missing.
