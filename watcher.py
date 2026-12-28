# Needs TELEGRAM_TOKEN, TELEGRAM_CHAT_ID, DATA_REPO, DATA_TOKEN set on this computer
import datetime, os, subprocess, sys, time, urllib.parse, urllib.request
from zoneinfo import ZoneInfo
import yfinance as yf
import extras
from signals import analyse


SPEAK = """
import sys, time, pyttsx3
engine = pyttsx3.init()
end = time.time() + 30
while time.time() < end:
    engine.say(sys.argv[1])
    engine.runAndWait()
    time.sleep(1)
"""


def speak(text):
    # runs separately so price checks continue while it talks
    subprocess.Popen([sys.executable, "-c", SPEAK, "Stock warning. " + " ".join(text.split()[:25])])


support = {}


def check_support(data, today):
    for s in dict.fromkeys(list(data.get("holdings", {})) + list(data.get("targets", {}))
                           + data.get("watchlist", [])):
        try:
            if support.get(s, (None,))[0] != today:
                df = yf.Ticker(s + ".NS").history(period="3mo").dropna(subset=["Low"])
                support[s] = (today, df[df.index.date < today]["Low"].tail(20).min(), False)
            day, level, done = support[s]
            live = yf.Ticker(s + ".NS").history(period="1d", interval="1m")["Close"].dropna()
            if done or live.empty or live.index[-1].date() != today:
                continue
            price = live.iloc[-1]
            if price <= level * 1.002:
                send(f"{s} reached support {level:.2f}. Price {price:.2f}")
                support[s] = (day, level, True)
        except Exception as e:
            print(s, e)


def send(text):
    url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage"
    data = urllib.parse.urlencode({"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": text}).encode()
    if text != "Watcher started":
        speak(text)
    urllib.request.urlopen(url, data=data, timeout=15)


history, sent = {}, {}
ai_state, last_ai = {}, 0
send("Watcher started")
while True:
    now = datetime.datetime.now(ZoneInfo("Asia/Kolkata"))
    if now.weekday() < 5 and datetime.time(9, 15) <= now.time() <= datetime.time(15, 30):
        try:
            data = extras.load()[0]
            holdings = data["holdings"]
            for key, text in extras.price_hits(data):
                if sent.get(key) != now.date():
                    send(text)
                    sent[key] = now.date()
            check_support(data, now.date())
            if time.time() - last_ai >= 60:
                last_ai = time.time()
                extras.ai_alerts(data, ai_state, send)
        except Exception as e:
            print("data:", e)
            holdings = {}
        for s, (qty, buy) in holdings.items():
            try:
                if s not in history or time.time() - history[s][0] > 900:
                    history[s] = (time.time(), analyse(s))
                r = history[s][1]
                live = yf.Ticker(s + ".NS").history(period="1d", interval="1m")["Close"].dropna()
                if r is None or live.empty or live.index[-1].date() != now.date():
                    continue
                chart = r["chart"].copy()
                if chart.index[-1].date() == now.date():
                    chart.iloc[-1] = live.iloc[-1]
                else:
                    chart.loc[live.index[-1]] = live.iloc[-1]
                level, text = extras.exit_check({**r, "chart": chart}, buy)
                print(now.strftime("%H:%M:%S"), s, f"{live.iloc[-1]:.2f}", level)
                if level != "OK" and sent.get(s) != (now.date(), level):
                    send(text)
                    sent[s] = (now.date(), level)
            except Exception as e:
                print(s, e)
    time.sleep(60)
