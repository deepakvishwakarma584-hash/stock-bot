"""Spoken alerts on the phone. Works while this web page stays open with the screen on."""
import datetime, json, time
from zoneinfo import ZoneInfo
import streamlit as st
import yfinance as yf
import extras

IST = ZoneInfo("Asia/Kolkata")


def speak(text):
    """Make the phone's browser beep, vibrate and read the text aloud."""
    safe = json.dumps(text.replace("Rs ", "rupees ")).replace("<", "\\u003c")
    st.iframe(f"""<script>
    const w = window.parent;
    try {{ w.navigator.vibrate([300, 100, 300]); }} catch (e) {{}}
    try {{ w.navigator.wakeLock.request("screen"); }} catch (e) {{}}
    try {{ const a = new w.AudioContext(), o = a.createOscillator();
      o.frequency.value = 1100; o.connect(a.destination); o.start(); o.stop(a.currentTime + 0.3); }} catch (e) {{}}
    w.speechSynthesis.speak(new w.SpeechSynthesisUtterance({safe}));
    </script><!-- {time.time()} -->""", height=1)


def find_alerts(data, trends):
    """(key, message) for price levels, stop-losses and trend changes on your stocks."""
    today = datetime.datetime.now(IST).date()
    found = [(key, message) for key, message in extras.price_hits(data)]
    holdings = data.get("holdings", {})
    for symbol in list(dict.fromkeys(list(holdings) + list(data.get("targets", {}))))[:5]:
        try:
            prices = yf.Ticker(symbol + ".NS").history(period="1d", interval="1m")["Close"].dropna()
            if prices.empty or prices.index[-1].date() != today:
                continue
            price = prices.iloc[-1]
            if symbol in holdings and price <= holdings[symbol][1] * 0.95:
                found.append((f"{symbol} stop", f"{symbol} hit the 5 percent stop loss at Rs {price:.2f}"))
            view = extras.intraday(symbol)["state"][0]
            if trends.get(symbol, view) != view:
                found.append((f"{symbol} {view} {time.strftime('%H:%M')}",
                              f"{symbol} trend changed to {view} at Rs {price:.2f}"))
            trends[symbol] = view
        except Exception as e:
            print(symbol, e)
    return found


@st.fragment(run_every=60)
def watch():
    if st.button("Test voice"):
        speak("Voice alerts are working.")
    now = datetime.datetime.now(IST)
    if not (now.weekday() < 5 and datetime.time(9, 15) <= now.time() <= datetime.time(15, 30)):
        st.caption("Market is closed. Alerts start at 9:15 AM on trading days.")
        return
    try:
        data = st.session_state.get("data") or extras.load()[0]
    except Exception as e:
        st.caption(f"Could not load your stocks: {e}")
        return
    if not data.get("holdings") and not data.get("targets"):
        st.caption("Add a stock first, for example: buy SBIN 10 800 850")
        return
    told = st.session_state.setdefault("told", set())
    new = []
    for key, message in find_alerts(data, st.session_state.setdefault("trends", {})):
        if (now.date(), key) not in told:
            told.add((now.date(), key))
            new.append(message)
    log = st.session_state.setdefault("alert_log", [])
    log += [f"{now:%H:%M} {message}" for message in new]
    for line in log[-5:][::-1]:  # keep recent alerts on screen
        st.warning(line)
    if new:
        speak(". ".join(new))
    st.caption(f"Last checked {now:%H:%M:%S}. Keep this page open with the screen on.")


def panel():
    if st.toggle("Voice alerts on this phone"):
        watch()
