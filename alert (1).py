import datetime, os, sys, urllib.parse, urllib.request
from zoneinfo import ZoneInfo
import extras
from signals import analyse, summary


def send(text):
    url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage"
    data = urllib.parse.urlencode({"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": text[:4000]}).encode()
    urllib.request.urlopen(url, data=data, timeout=15)


data, sha = extras.load()
today = datetime.datetime.now(ZoneInfo("Asia/Kolkata")).date()

if "morning" in sys.argv:
    lines = ["Morning news", ""] + extras.get_news("Sensex Nifty stock market", 5)
    for s in list(dict.fromkeys(data["watchlist"] + list(data["holdings"])))[:8]:
        lines += ["", s] + extras.get_news(f"{s} share NSE", 1)
    send("\n".join(lines))
elif "watch" in sys.argv:
    sent = data.setdefault("alerted", {})
    changed = False
    for key, text in extras.price_hits(data):
        if sent.get(key) != str(today):
            send(text)
            sent[key] = str(today)
            changed = True
    for s, (qty, buy) in data["holdings"].items():
        try:
            r = analyse(s)
            if r is None or r["date"] != today:
                continue
            level, text = extras.exit_check(r, buy)
            key = f"{today} {level}"
            if level != "OK" and sent.get(s) != key:
                send(text)
                sent[s] = key
                changed = True
        except Exception as e:
            print(s, e)
    if changed:
        extras.save(data, sha)
else:
    failed = []
    for s in dict.fromkeys(data["watchlist"] + list(data["holdings"])):
        try:
            r = analyse(s)
            if r is None:
                failed.append(s)
            elif r["date"] == today and (len(r["signals"]) >= 2 or (s in data["holdings"] and r["warnings"])):
                send(summary(r))
        except Exception as e:
            print(s, e)
            failed.append(s)
    if failed:
        send("Could not check: " + ", ".join(failed))
