"""
NSE Market Monitor
==================
Combines two unofficial NSE libraries to monitor the Indian (NSE) market:

  1) NseIndiaApi  (Benny Thadikaran)  -> bulk deals
  2) nselib        (RuchiTanmay)      -> top gainers/losers, most active equities

IMPORTANT
---------
NSE blocks datacenter / cloud IPs. Run this on your OWN computer (home / office
internet), NOT on a cloud VM, or NSE will return 401/403/blank responses.

Install once:
    pip install nse nselib pandas

Usage:
    python nse_market_monitor.py            # one-shot snapshot + Telegram alert
    python nse_market_monitor.py --watch    # live polling loop (every 3 min)
    python nse_market_monitor.py --no-telegram   # console only, don't send

Telegram setup:
    1) Create a bot via @BotFather -> copy the bot token.
    2) Message your bot once, then get your chat id from @userinfobot.
    3) Paste both into TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID below.
"""

import argparse
import time
from datetime import datetime, timedelta

import pandas as pd
import requests

pd.set_option("display.max_rows", 50)
pd.set_option("display.width", 160)

# ---------------------------------------------------------------------------
# TELEGRAM CONFIG  --  paste your own values here
# ---------------------------------------------------------------------------
TELEGRAM_BOT_TOKEN = "<Your telegram bot token>"   # e.g. "8123456789:AAH3k...xyz"
TELEGRAM_CHAT_ID   = "<Your telegram chat ID>"     # e.g. "123456789"


# ---------------------------------------------------------------------------
# 1) BULK DEALS
# ---------------------------------------------------------------------------
def get_bulk_deals_nseindiaapi(day: datetime | None = None) -> pd.DataFrame:
    """Bulk deals via NseIndiaApi (the lib from link #1)."""
    from nse import NSE

    day = day or datetime.now()
    with NSE(download_folder=".") as nse:
        rows = nse.bulkdeals("bulk_deals", fromdate=day, todate=day)
    df = pd.DataFrame(rows)
    if not df.empty:
        # friendlier column names
        df = df.rename(
            columns={
                "BD_SYMBOL": "Symbol",
                "BD_CLIENT_NAME": "Client",
                "BD_BUY_SELL": "Side",
                "BD_QTY_TRD": "Qty",
                "BD_TP_WATP": "AvgPrice",
            }
        )
    return df


def get_bulk_deals_nselib(from_date: str | None = None,
                          to_date: str | None = None) -> pd.DataFrame:
    """Bulk deals via nselib (the lib from link #2). Dates: 'DD-MM-YYYY'.

    nselib requires to_date > from_date (a strict range), so a single-day
    query fails. To get just today's deals, query [today, tomorrow).
    """
    from nselib import capital_market as cm

    now = datetime.now()
    from_default = now.strftime("%d-%m-%Y")
    to_default = (now + timedelta(days=1)).strftime("%d-%m-%Y")
    data = cm.bulk_deal_data(from_date=from_date or from_default,
                             to_date=to_date or to_default)
    return pd.DataFrame(data)


def get_recent_bulk_deals(trading_days_back: int = 1,
                          window_days: int = 30) -> tuple[pd.DataFrame, str | None]:
    """Bulk deals for the Nth most recent day that ACTUALLY has data.

    Pulls a window of the last `window_days` calendar days, then picks the
    `trading_days_back`-th most recent date present (1 = last trading day,
    2 = the one before, ...). Because non-trading days (weekends/holidays)
    never appear in the data, this auto-skips them.

    Returns (deals_for_that_day, 'DD-MMM-YYYY' label) or (empty, None).
    """
    now = datetime.now()
    bulk = get_bulk_deals_nselib(
        from_date=(now - timedelta(days=window_days)).strftime("%d-%m-%Y"),
        to_date=(now + timedelta(days=1)).strftime("%d-%m-%Y"),
    )
    if bulk.empty:
        return bulk, None

    # distinct trading dates present, most recent first; exclude today
    today = now.date()
    dates = []
    for d in bulk["Date"].unique():
        try:
            dd = datetime.strptime(str(d), "%d-%b-%Y").date()
        except ValueError:
            continue
        if dd < today:
            dates.append((dd, d))
    if not dates:
        return bulk.iloc[0:0], None

    dates.sort(reverse=True)
    idx = min(max(trading_days_back, 1), len(dates)) - 1
    _, label = dates[idx]
    return bulk[bulk["Date"] == label], label


# ---------------------------------------------------------------------------
# 2) TOP GAINERS / LOSERS  &  MOST ACTIVE  (nselib)
# ---------------------------------------------------------------------------
def get_gainers_losers(to_get: str = "gainers") -> pd.DataFrame:
    """to_get = 'gainers' or 'loosers' (note nselib's spelling)."""
    from nselib import capital_market as cm
    return pd.DataFrame(cm.top_gainers_or_losers(to_get=to_get))


def get_most_active(fetch_by: str = "value") -> pd.DataFrame:
    """fetch_by = 'value' or 'volume'."""
    from nselib import capital_market as cm
    return pd.DataFrame(cm.most_active_equities(fetch_by=fetch_by))


# ---------------------------------------------------------------------------
# CROSS-LIST ANALYSIS: stocks common to >= 3 of the 4 lists
# ---------------------------------------------------------------------------
def find_common_stocks(min_lists: int = 3, bulk_days_ago: int = 1) -> pd.DataFrame:
    """Find stocks appearing in at least `min_lists` of the 4 lists:
    Top Gainers, Most Active (Value), Most Active (Volume) -- all for the
    current session (today) -- and Bulk Deals from `bulk_days_ago` trading
    days back (default 1 = last trading day; weekends/holidays auto-skipped).
    """
    from collections import defaultdict

    # the three live lists (symbol column = 'symbol')
    sources = {
        "TopGainers":       lambda: get_gainers_losers("gainers"),
        "MostActiveValue":  lambda: get_most_active("value"),
        "MostActiveVolume": lambda: get_most_active("volume"),
    }

    lists: dict[str, set[str]] = {}
    for name, fn in sources.items():
        try:
            df = fn()
            lists[name] = set(df["symbol"].astype(str).str.upper()) if not df.empty else set()
        except Exception as e:
            print(f"  ({name} failed: {type(e).__name__}: {e})")
            lists[name] = set()

    # bulk deals: Nth most recent trading day with data (skips weekends/holidays)
    bulk_day = None
    try:
        bulk, bulk_day = get_recent_bulk_deals(trading_days_back=bulk_days_ago)
        lists["BulkDeals"] = (set(bulk["Symbol"].astype(str).str.upper())
                              if not bulk.empty else set())
    except Exception as e:
        print(f"  (BulkDeals failed: {type(e).__name__}: {e})")
        lists["BulkDeals"] = set()

    print("\nList sizes:")
    for name, s in lists.items():
        print(f"  {name:18s}: {len(s)}")
    print(f"  (BulkDeals date used: {bulk_day})")

    # count membership per symbol
    member: dict[str, list[str]] = defaultdict(list)
    for name, s in lists.items():
        for sym in s:
            member[sym].append(name)

    rows = [
        {"Symbol": sym, "Count": len(ls), "Lists": ", ".join(sorted(ls))}
        for sym, ls in member.items()
        if len(ls) >= min_lists
    ]
    result = pd.DataFrame(rows)
    if not result.empty:
        result = result.sort_values(["Count", "Symbol"], ascending=[False, True]).reset_index(drop=True)
    return result


# ---------------------------------------------------------------------------
# TELEGRAM
# ---------------------------------------------------------------------------
def telegram_configured() -> bool:
    return (TELEGRAM_BOT_TOKEN and "PASTE_" not in TELEGRAM_BOT_TOKEN
            and TELEGRAM_CHAT_ID and "PASTE_" not in TELEGRAM_CHAT_ID)


def send_telegram(text: str) -> None:
    """Send `text` to the configured Telegram chat. Splits long messages
    (>4096 chars) into multiple parts. No-op (with a notice) if not configured.
    """
    if not telegram_configured():
        print("\n[telegram] Not configured -- set TELEGRAM_BOT_TOKEN and "
              "TELEGRAM_CHAT_ID at the top of the script. Skipping send.")
        return

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    limit = 4000  # under Telegram's 4096 hard cap, leaves room for markup
    chunks = [text[i:i + limit] for i in range(0, len(text), limit)] or [""]
    for part in chunks:
        for attempt in range(1, 4):  # up to 3 tries per chunk
            try:
                r = requests.post(url, data={
                    "chat_id": TELEGRAM_CHAT_ID,
                    "text": part,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True,
                }, timeout=30)
                if r.status_code != 200:
                    print(f"[telegram] send failed ({r.status_code}): {r.text[:200]}")
                else:
                    print("[telegram] message sent.")
                break
            except Exception as e:
                print(f"[telegram] attempt {attempt} error: {type(e).__name__}: {e}")
                if attempt == 3:
                    print("[telegram] giving up on this chunk.")


def _fmt_movers(df: pd.DataFrame, n: int = 5) -> str:
    """Compact 'SYMBOL  LTP  +X.XX%' lines for a gainers/active dataframe."""
    if df is None or df.empty:
        return "  (no data)"
    price_col = "ltp" if "ltp" in df.columns else ("lastPrice" if "lastPrice" in df.columns else None)
    pct_col = "perChange" if "perChange" in df.columns else ("pChange" if "pChange" in df.columns else None)
    lines = []
    for _, r in df.head(n).iterrows():
        sym = str(r.get("symbol", "?"))
        price = f"{r[price_col]:.2f}" if price_col and pd.notna(r.get(price_col)) else "-"
        pct = f"{r[pct_col]:+.2f}%" if pct_col and pd.notna(r.get(pct_col)) else ""
        lines.append(f"  {sym:<12} {price:>10} {pct}")
    return "\n".join(lines)


def build_summary(min_lists: int = 3, bulk_days_ago: int = 1) -> str:
    """Build the full snapshot summary text sent to Telegram (HTML-formatted)."""
    from html import escape
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def safe(fn):
        try:
            return fn()
        except Exception:
            return pd.DataFrame()

    gainers = safe(lambda: get_gainers_losers("gainers"))
    losers  = safe(lambda: get_gainers_losers("loosers"))
    val     = safe(lambda: get_most_active("value"))
    vol     = safe(lambda: get_most_active("volume"))
    bulk_df, bulk_day = get_recent_bulk_deals(trading_days_back=bulk_days_ago)
    common = safe(lambda: find_common_stocks(min_lists=min_lists, bulk_days_ago=bulk_days_ago))

    parts = [f"<b>NSE SNAPSHOT</b>  {stamp}", ""]

    parts.append("<b>Top Gainers</b>")
    parts.append(f"<pre>{escape(_fmt_movers(gainers))}</pre>")
    parts.append("<b>Top Losers</b>")
    parts.append(f"<pre>{escape(_fmt_movers(losers))}</pre>")
    parts.append("<b>Most Active (Value)</b>")
    parts.append(f"<pre>{escape(_fmt_movers(val))}</pre>")
    parts.append("<b>Most Active (Volume)</b>")
    parts.append(f"<pre>{escape(_fmt_movers(vol))}</pre>")

    bulk_syms = sorted(set(bulk_df["Symbol"].astype(str).str.upper())) if not bulk_df.empty else []
    parts.append(f"<b>Bulk Deals</b> ({bulk_day or 'n/a'}) — {len(bulk_syms)} stocks")
    if bulk_syms:
        listed = ', '.join(bulk_syms[:30]) + (' ...' if len(bulk_syms) > 30 else '')
        parts.append(f"<pre>{escape(listed)}</pre>")

    parts.append(f"<b>★ COMMON STOCKS (in ≥ {min_lists} of 4 lists)</b>")
    if common is not None and not common.empty:
        lines = [f"  {r.Symbol:<12} [{r.Count}]  {r.Lists}" for r in common.itertuples()]
        parts.append(f"<pre>{escape(chr(10).join(lines))}</pre>")
    else:
        parts.append(f"<pre>  (no stock in {min_lists}+ lists)</pre>")

    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Snapshot + live watch
# ---------------------------------------------------------------------------
def snapshot(min_lists: int = 3, bulk_days_ago: int = 1, send: bool = True):
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"\n{'='*70}\nNSE SNAPSHOT  {stamp}\n{'='*70}")

    bulk_df, bulk_day = get_recent_bulk_deals(trading_days_back=bulk_days_ago)
    bulk_label = f"BULK DEALS ({bulk_day or f'{bulk_days_ago} trading days ago'})"

    for title, fn in [
        ("TOP GAINERS",            lambda: get_gainers_losers("gainers")),
        ("TOP LOSERS",             lambda: get_gainers_losers("loosers")),
        ("MOST ACTIVE (by value)", lambda: get_most_active("value")),
        ("MOST ACTIVE (by volume)",lambda: get_most_active("volume")),
        (bulk_label,               lambda: bulk_df),
    ]:
        print(f"\n----- {title} -----")
        try:
            df = fn()
            print(df.head(10).to_string(index=False) if not df.empty else "(no data)")
        except Exception as e:
            print(f"  ERROR: {type(e).__name__}: {e}")

    # After all 4 lists: stocks common to at least `min_lists` of them
    print(f"\n----- COMMON STOCKS (in >= {min_lists} of 4 lists) -----")
    try:
        common = find_common_stocks(min_lists=min_lists, bulk_days_ago=bulk_days_ago)
        print("\n" + (common.to_string(index=False) if not common.empty
                       else f"(no stock appears in {min_lists}+ lists)"))
    except Exception as e:
        print(f"  ERROR: {type(e).__name__}: {e}")

    # Send the full snapshot summary to Telegram
    if send:
        print("\n----- TELEGRAM -----")
        send_telegram(build_summary(min_lists=min_lists, bulk_days_ago=bulk_days_ago))


def watch(interval_sec: int = 180):
    """Live polling loop. Tracks new bulk deals and prints them as they appear."""
    seen = set()
    print(f"Watching NSE every {interval_sec//60} min. Ctrl+C to stop.")
    while True:
        now = datetime.now().strftime("%H:%M:%S")
        try:
            df = get_bulk_deals_nselib()
            new = 0
            for _, r in df.iterrows():
                key = tuple(str(r.get(c, "")) for c in df.columns)
                if key not in seen:
                    seen.add(key)
                    new += 1
                    if len(seen) > len(df):  # skip first-run flood
                        print(f"[{now}] NEW BULK DEAL: {dict(r)}")
            print(f"[{now}] bulk deals seen: {len(df)} (+{new})")
        except Exception as e:
            print(f"[{now}] ERROR: {type(e).__name__}: {e}")
        time.sleep(interval_sec)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--watch", action="store_true", help="run live polling loop")
    p.add_argument("--interval", type=int, default=180, help="poll seconds")
    p.add_argument("--min-lists", type=int, default=3,
                   help="min number of lists a stock must appear in (default 3)")
    p.add_argument("--bulk-days-ago", type=int, default=1,
                   help="how many TRADING days back for bulk deals "
                        "(default 1 = last trading day; weekends/holidays skipped)")
    p.add_argument("--no-telegram", action="store_true",
                   help="print to console only; do not send the Telegram alert")
    args = p.parse_args()
    if args.watch:
        watch(args.interval)
    else:
        snapshot(min_lists=args.min_lists, bulk_days_ago=args.bulk_days_ago,
                 send=not args.no_telegram)
