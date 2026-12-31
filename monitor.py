"""Live monitoring on the phone: price, analysis and alerts every minute, with sound."""
import datetime, re, time
import streamlit as st
import yfinance as yf
import extras, helpers, local, phone, telegram

START = r"\b(monitor|monitoring|track|watch|nazar)\b"
STOP = r"\b(stop|exit|band|bandh|roko|close)\b"
NUMBER = r"\b\d+(?:\.\d+)?\b"


def command(text):
    """Handle monitor, short, stop, limit, log and test. Returns a reply, or None for other messages."""
    low = " ".join(text.lower().replace(",", "").split())
    watching = st.session_state.setdefault("monitor", {})
    if low in ("log", "alert log"):
        helpers.fill_log(st.session_state.setdefault("pending", []), datetime.datetime.now(phone.IST))
        return helpers.log_summary()
    found = re.fullmatch(r"(?:test|past test|backtest) (.+)", low)
    if found:
        stocks = local.find_stocks(found.group(1).split())
        return helpers.backtest(stocks[0]) if stocks else None
    short = bool(re.match(rf"short \D*?{NUMBER}", low))
    # only a clear request starts monitoring, not any sentence with "watch" in it
    starts = (short or re.match(r"(please |start )?(monitor|monitoring|track|watch)\b", low)
              or re.search(r"\b(monitor|track) karo\b|\b(monitor|track|nazar)( rakho)?$", low))
    stops = re.search(STOP, low)
    if re.search(r"\bstop[- ]?loss\b", low) and not starts:
        return None
    words = re.sub(f"{START}|{STOP}|{NUMBER}|^short", " ", low).split()
    stocks = local.find_stocks(words)
    if stops and (re.search(START, low) or low.startswith(("exit", "stop", "band"))):
        chosen = stocks or ([] if words and not {"all", "now", "karo", "it", "sab"} & set(words) else list(watching))
        stopped = [s for s in chosen if close(s)]
        if stopped:
            return f"Stopped monitoring {', '.join(stopped)}. Nothing was sold."
        return "I was not monitoring that."
    if not starts:
        return None
    if not stocks:
        return "Which stock? For example: monitor SBIN 850 780 (target, then stop-loss)"
    symbol = stocks[0]
    if len(watching) >= 3 and symbol not in watching:
        return "I can monitor 3 stocks at a time. Stop one first."
    n = [float(x) for x in re.findall(NUMBER, low)]
    side = -1 if short else 1
    qty = buy = target = stop = None
    if short and len(n) < 3:
        return "Type: short SBIN 10 800 760 (quantity, sold price, target)"
    if len(n) == 1:
        target = n[0]
    elif len(n) == 2:
        target, stop = n
    elif len(n) >= 3:
        qty, buy, target = n[:3]
        stop = n[3] if len(n) > 3 else round(buy * (1 - 0.05 * side), 2)
    if target and stop and side * (target - stop) <= 0:
        return f"The stop-loss must be {'below' if side == 1 else 'above'} the target."
    if target or stop or buy:  # reject numbers that cannot be prices
        try:
            price = float(yf.Ticker(symbol + ".NS").history(period="5d")["Close"].dropna().iloc[-1])
        except Exception as e:
            print(symbol, e)
            return "I could not get the current price to check your numbers. Try again."
        if any(abs(x / price - 1) > 0.3 for x in (target, stop, buy) if x):
            return f"{symbol} is near Rs {price:.2f}. Your numbers are too far from it, please check."
        if target and side * (target - price) <= 0:
            return f"{symbol} is near Rs {price:.2f}, already past that target. Enter a new one."
    watching[symbol] = {"qty": qty, "buy": buy, "target": target, "stop": stop, "side": side,
                        "gap": max(side * (buy - stop), buy * 0.005) if buy else None,
                        "added": str(datetime.datetime.now(phone.IST).date()),
                        "last": None, "at": 0, "line": "", "sides": {}, "sent": {}}
    details = (f" Target Rs {target:g}." if target else "") + (f" Stop-loss Rs {stop:g}." if stop else "")
    return (f"Monitoring {symbol}{' (short)' if short else ''}.{details} You will get an update every minute "
            f"while this page is open. Say 'stop monitoring {symbol}' to end.")


def close(symbol):
    """Stop monitoring, keeping today's profit or loss for the daily limit."""
    item = st.session_state.get("monitor", {}).pop(symbol, None)
    if item and item.get("day_pl") is not None:
        closed = st.session_state.get("closed", ("", 0))
        st.session_state.closed = (item["day"], item["day_pl"] + (closed[1] if closed[0] == item["day"] else 0))
    return item


def due(item, key, minutes):
    """True, and remember the time, if this check or alert has not happened in the last `minutes`."""
    if time.time() - item["sent"].get(key, 0) < minutes * 60:
        return False
    item["sent"][key] = time.time()
    return True


def breakouts(item, df, today):
    """Price crossing VWAP, the first 15 minute range or yesterday's high or low."""
    day, before = df[df.index.date == today], df[df.index.date < today]
    if day.empty:
        return []
    price, levels = day["Close"].iloc[-1], {}
    if day["Volume"].sum() > 0:
        vwap = ((day.High + day.Low + day.Close) / 3 * day.Volume).sum() / day.Volume.sum()
        levels["VWAP"] = (vwap, vwap)
    if day.index[-1].time() >= datetime.time(9, 30):
        first = day[day.index.time < datetime.time(9, 30)]
        if len(first):
            levels["first 15 minute range"] = (first.Low.min(), first.High.max())
    if len(before):
        last = before[before.index.date == before.index[-1].date()]
        levels["yesterday's range"] = (last.Low.min(), last.High.max())
    found = []
    for name, (low, high) in levels.items():
        where = "above" if price > high else "below" if price < low else "inside"
        old = item["sides"].get(name)
        if old and old != where and where != "inside" and due(item, name, 10):
            found.append(("breakout up" if where == "above" else "breakdown", f"Price went {where} {name}"))
        item["sides"][name] = where
    return found


def news_alerts(symbol, item):
    """New headlines and NSE announcements, checked every 5 minutes."""
    if not due(item, "news", 5):
        return []
    found = []
    news = [n.split("\n")[0][2:] for n in extras.get_news(f"{symbol} share NSE", 30) if n.startswith("- ")]
    new = [n for n in news if n not in item.get("news", news)]
    item["news"] = (item.get("news", []) + news)[-200:]
    if new:
        found.append(("news", "New headline: " + ". ".join(new[:2])))
    try:
        filings = helpers.announcements(symbol)
        seen = item.get("filings")
        item["filings"] = ([i for i, _ in filings] + (seen or []))[:100]
        fresh = [t.split("\n")[0] for i, t in filings if seen is not None and i not in seen]
        if fresh:
            found.append(("NSE", "NSE announcement: " + ". ".join(fresh[:2])))
    except Exception as e:
        print("NSE:", e)
        if not st.session_state.get("nse_told"):
            st.session_state.nse_told = True
            found.append(("", "NSE announcements are not reachable. Check the NSE website yourself"))
    return found


def update(symbol, item, now):
    """One minute's price, analysis and alerts. Returns (text, finished)."""
    df = yf.Ticker(symbol + ".NS").history(period="5d", interval="1m").dropna(subset=["Close"])
    today, side = now.date(), item["side"]
    if df.empty or df.index[-1].date() != today:
        return f"{symbol}: no price for today. Check that the market is open, and your broker app.", False
    price = float(df["Close"].iloc[-1])
    change = (price / item["last"] - 1) * 100 if item["last"] else 0
    item["last"] = price
    move = "flat" if abs(change) < 0.05 else f"{'up' if change > 0 else 'down'} {abs(change):.2f} percent"
    parts, alerts, done = [f"{symbol}: Rs {price:.2f}, {move}"], [], False

    try:
        data = extras.intraday(symbol)
        view, trend = data["state"]
        parts.append(f"Trend {view}, {'above' if price > data['levels']['vwap'] else 'below'} VWAP, "
                     f"supertrend {'up' if trend == 1 else 'down'}")
        if item.get("view") and item["view"] != view and due(item, "trend", 10):
            alerts.append(("trend", f"Trend changed from {item['view']} to {view}"))
        item["view"] = view
        volume = data["candles"]["Volume"]
        usual = volume.iloc[-21:-1].mean()
        if len(volume) > 20 and usual > 0 and volume.iloc[-1] >= 3 * usual and due(item, "volume", 15):
            alerts.append(("volume", f"Sudden volume, {volume.iloc[-1] / usual:.1f} times the usual"))
    except Exception as e:
        print(symbol, e)

    if now - df.index[-1] > datetime.timedelta(minutes=5) and due(item, "late", 30):
        alerts.append(("", "Price data is delayed. Do not rely on it, check your broker app"))
    done_candles = df if now >= df.index[-1] + datetime.timedelta(minutes=1) else df.iloc[:-1]
    alerts += breakouts(item, done_candles, today)

    if item["qty"]:
        parts.append(f"Profit or loss Rs {(price - item['buy']) * item['qty'] * side:+.0f}")
        before = df["Close"][df.index.date < today]
        base = item["buy"] if item["added"] == str(today) or before.empty else float(before.iloc[-1])
        item["day"], item["day_pl"] = str(today), (price - base) * item["qty"] * side

    if item["stop"] and side * (price - item["stop"]) > 0:
        item["hit"] = False
    if item["target"] and side * (price - item["target"]) >= 0:
        alerts.insert(0, ("target", "TARGET REACHED. Monitoring stopped"))
        done = True
    elif item["stop"] and side * (price - item["stop"]) <= 0:
        alerts.insert(0, ("" if item.get("hit") else "stop-loss", "WARNING, STOP LOSS HIT. Check your broker app"))
        item["hit"] = True  # log it once, keep warning
    elif item["gap"]:  # trailing stop: it only moves in your favour
        better = round(price - side * item["gap"], 2)
        if side * (better - item["stop"]) > 0:
            item["stop"] = better
            if abs(better - item.get("told", 0)) >= price * 0.005:
                item["told"] = better
                alerts.append(("", f"Trailing stop moved to Rs {better:.2f}. Update it with your broker"))

    if now.time() >= datetime.time(15, 0) and item.get("closing") != str(today):
        item["closing"] = str(today)
        alerts.append(("", "3 PM reminder, close any intraday position"))
    try:
        alerts += news_alerts(symbol, item)
        if due(item, "split", 60):
            split = helpers.new_split(symbol, item["added"])
            if split and item.get("split") != split:
                item["split"] = split
                alerts.append(("", f"Split or bonus on {split}. Enter your price and target again"))
    except Exception as e:
        print(symbol, e)

    for kind, message in alerts:
        if kind in ("stop-loss", "target"):  # only these two go to Telegram
            telegram.send(f"{symbol}: {message}")
        if kind:
            st.session_state.setdefault("pending", []).append(
                {"time": now.isoformat(timespec="seconds"), "symbol": symbol, "type": kind, "price": price})
    heads = "".join(f"{message}. " for _, message in alerts)
    return heads + ". ".join(parts) + ".", done


@st.fragment(run_every=60)
def live():
    watching = st.session_state.get("monitor", {})
    if not watching:
        st.caption("Not monitoring any stock.")
        return
    now = datetime.datetime.now(phone.IST)
    open_now = now.weekday() < 5 and datetime.time(9, 15) <= now.time() <= datetime.time(15, 30)
    st.subheader("Live monitor")
    spoken = []
    for symbol, item in list(watching.items()):
        # once a minute, even if the page reloads more often; only once when the market is closed
        if not item["line"] or (open_now and time.time() - item["at"] >= 55):
            item["at"] = time.time()
            done = False
            try:
                if open_now:
                    text, done = update(symbol, item, now)
                else:
                    text = f"{symbol}: market is closed. Updates start at 9:15 AM on trading days."
            except Exception as e:
                print(symbol, e)
                text = f"{symbol}: price data is not available. Check your broker app."
            item["line"] = f"{now:%H:%M} {text}"
            spoken.append(text)
            if done:
                st.success(item["line"])
                close(symbol)
                continue
        st.info(item["line"])
    try:
        helpers.fill_log(st.session_state.setdefault("pending", []), now)
    except Exception as e:
        print("log:", e)
    if spoken:
        phone.speak(". ".join(spoken))
