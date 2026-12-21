import datetime
import os
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

from signals import analyse, summary

WATCHLIST = ["RELIANCE", "TCS", "INFY", "HDFCBANK", "SBIN"]  # edit this


def send(text):
    url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage"
    data = urllib.parse.urlencode({"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": text}).encode()
    urllib.request.urlopen(url, data=data, timeout=15)


today = datetime.datetime.now(ZoneInfo("Asia/Kolkata")).date()
failed = []
for symbol in WATCHLIST:
    try:
        r = analyse(symbol)
        if r is None:
            failed.append(symbol)
        elif r["date"] == today and len(r["signals"]) >= 2:
            send(summary(r))
    except Exception as e:
        print(symbol, e)
        failed.append(symbol)

if failed:
    send("Could not check: " + ", ".join(failed))
