"""Read-only daily-bar check: counts, feed and |close-to-close log return| > 0.64.

Run from the PR #5 worktree; uses its own Alpaca client unchanged. No prices printed.
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date

sys.path.insert(0, ".")
import numpy as np

from src.data.alpaca_client import data_feed, download_historical_bars
from src.security import redact_secrets

START, END, LIMIT = "2023-09-14", date.today().isoformat(), 0.64
ASSETS = ("ARM", "NVDA", "AMD", "AVGO", "QQQ")


def check(asset):
    try:
        bars = download_historical_bars(asset, START, END, "1Day", "regular")
        ret = np.log(bars.close / bars.close.shift())
        days = bars.timestamp.dt.tz_convert("America/New_York").dt.date
        hits = [(str(days[i]), round(float(ret[i]), 4)) for i in ret.index[ret.abs() > LIMIT]]
        return (f"{asset}: bars={len(bars)} feed={bars.attrs.get('feed')} "
                f"first={days.iloc[0]} last={days.iloc[-1]} extreme={hits}"), True
    except Exception as error:
        return f"{asset}: ERROR {redact_secrets(str(error))}", False


print(f"feed={data_feed()} start={START} end_exclusive={END} threshold={LIMIT}")
with ThreadPoolExecutor(3) as ex:
    results = list(ex.map(check, ASSETS))
for line, _ in results:
    print(line)
sys.exit(0 if all(ok for _, ok in results) else 1)
