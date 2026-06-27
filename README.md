# NSE Market Monitor 📈

A Python tool that monitors the Indian stock market (NSE) and sends a daily
**snapshot to Telegram**. It combines two unofficial NSE libraries to pull
market movers and bulk-deal activity, then highlights stocks that show up
across multiple lists — a quick way to spot what's getting attention.

## What it does

It fetches and combines four lists from NSE:

| List | Source |
|------|--------|
| Top Gainers / Losers | `nselib` |
| Most Active (by value) | `nselib` |
| Most Active (by volume) | `nselib` |
| Bulk Deals | `NseIndiaApi` + `nselib` |

Then it:

- Prints a formatted snapshot to the console.
- **Cross-list analysis** — finds stocks that appear in **≥ 3 of the 4 lists**
  (configurable), surfacing names with unusual concentration of activity.
- Sends the full snapshot to your **Telegram** chat (HTML-formatted, auto-split
  for long messages).
- For bulk deals, auto-skips weekends/holidays and picks the last *actual*
  trading day with data.

A `--watch` mode polls live and reports new bulk deals as they appear.

> ⚠️ **Important:** NSE blocks datacenter / cloud IPs. Run this on your **own
> computer** (home / office internet), **not** on a cloud VM, or NSE will
> return 401/403/blank responses.

## Requirements

- Python 3.10+ (uses modern type-hint syntax like `X | None`)
- Packages: `nse`, `nselib`, `pandas`, `requests`

```bash
pip install nse nselib pandas requests
```

## Setup

### 1. Telegram bot (optional, for alerts)

1. Create a bot via [@BotFather](https://t.me/BotFather) and copy the **bot token**.
2. Send your bot any message, then get your **chat ID** from [@userinfobot](https://t.me/userinfobot).
3. Open `nse_market_monitor.py` and paste both values near the top:

   ```python
   TELEGRAM_BOT_TOKEN = "8123456789:AAH3k...xyz"
   TELEGRAM_CHAT_ID   = "123456789"
   ```

> 💡 Tip: keep your real token private — don't commit it. Consider moving these
> to environment variables before sharing the repo.

## Usage

```bash
# One-shot snapshot + Telegram alert
python nse_market_monitor.py

# Console only — don't send to Telegram
python nse_market_monitor.py --no-telegram

# Live polling loop (default every 3 min)
python nse_market_monitor.py --watch

# Custom poll interval (seconds)
python nse_market_monitor.py --watch --interval 120
```

### Options

| Flag | Default | Description |
|------|---------|-------------|
| `--watch` | off | Run the live polling loop instead of a one-shot snapshot |
| `--interval` | `180` | Poll interval in seconds (watch mode) |
| `--min-lists` | `3` | Min number of lists a stock must appear in to be flagged |
| `--bulk-days-ago` | `1` | Trading days back for bulk deals (1 = last trading day; weekends/holidays skipped) |
| `--no-telegram` | off | Print to console only; skip the Telegram alert |

## Run on a schedule (Windows)

Three helper `.bat` files automate scheduled runs via Windows Task Scheduler:

| File | Purpose |
|------|---------|
| `run_nse_monitor.bat` | Runs the snapshot and writes a timestamped log to `logs\` |
| `setup_schedule.bat` | Registers a scheduled task: every 60 min, Mon–Fri, 09:15–15:30 IST |
| `register_and_verify.bat` | Registers the task and writes a verification dump to `logs\task_verify.txt` |

To register the schedule, just double-click `setup_schedule.bat` (no admin
needed — it runs under the current user). Update the hardcoded path
`C:\MyDrive\DhanYoutube` in the `.bat` files if your project lives elsewhere.

## Project structure

```
nse_market_monitor.py     # main script
run_nse_monitor.bat       # scheduled runner (writes logs)
setup_schedule.bat        # registers the Windows scheduled task
register_and_verify.bat   # registers + verifies the task
logs/                     # run logs (gitignored)
```

## Notes

- Built on **unofficial** NSE libraries; NSE may change endpoints at any time.
- This tool is for **informational / educational use only** and is **not
  financial advice**.
