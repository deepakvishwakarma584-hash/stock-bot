"""Rule-based intraday outlook. It does NOT predict with certainty.
candles: list of dicts (time, open, high, low, close, volume), 5-minute,
oldest first, time = candle start as naive IST datetime.
news and nifty: +1 good/up, -1 bad/down, 0 neutral/unknown.
"""
from datetime import datetime, timedelta, timezone, time

IST = timezone(timedelta(hours=5, minutes=30))
BAR = timedelta(minutes=5)

def now_ist():
    return datetime.now(IST).replace(tzinfo=None)

def ema(values, n):
    k, e = 2 / (n + 1), values[0]
    for v in values[1:]:
        e = v * k + e * (1 - k)
    return e

def sign(x):
    return int(x > 0) - int(x < 0)

def adx(c, n=14):
    tr = up = down = value = 0
    for i in range(1, len(c)):
        rise, fall = c[i]["high"] - c[i - 1]["high"], c[i - 1]["low"] - c[i]["low"]
        true = max(c[i]["high"], c[i - 1]["close"]) - min(c[i]["low"], c[i - 1]["close"])
        tr += (true - tr) / n
        up += ((rise if rise > fall and rise > 0 else 0) - up) / n
        down += ((fall if fall > rise and fall > 0 else 0) - down) / n
        if up + down:
            value += (100 * abs(up - down) / (up + down) - value) / n
    return value

def no_trade(why):
    return {"outlook": "NO TRADE", "why": [why]}

def analyse(candles, news=0, nifty=0, max_loss=500, capital=20000, now=None):
    now = now or now_ist()
    done = [c for c in candles if c["time"] + BAR <= now]  # finished candles only
    today = [c for c in done if c["time"].date() == now.date()]
    if not time(9, 30) <= now.time() < time(15, 0):
        return no_trade("Outside 9:30 AM to 3:00 PM")
    if not time(9, 45) <= now.time() < time(14, 45):
        return no_trade("No new entries in the first or last 15 minutes")
    if len(done) < 21 or not today:
        return no_trade("Not enough data")
    if now - (today[-1]["time"] + BAR) > timedelta(minutes=5):
        return no_trade("Price data is delayed")
    volume = sum(c["volume"] for c in today)
    if volume <= 0:
        return no_trade("Volume data missing")

    last, price = today[-1], today[-1]["close"]
    closes = [c["close"] for c in done]
    vwap = sum((c["high"] + c["low"] + c["close"]) / 3 * c["volume"]
               for c in today) / volume
    usual = sum(c["volume"] for c in done[-21:-1]) / 20
    fast, slow = ema(closes, 9), ema(closes, 21)
    moves = [b - a for a, b in zip(closes[-15:], closes[-14:])]
    macd = [ema(closes[:i], 12) - ema(closes[:i], 26) for i in range(max(1, len(closes) - 40), len(closes) + 1)]
    momentum = sign(sum(moves)) + sign(macd[-1] - ema(macd, 9))  # RSI above 50 means net moves are up
    opening = [c for c in today if c["time"].time() < time(9, 30)]
    older = [c for c in done if c["time"].date() < now.date()]
    yesterday = [c for c in older if c["time"].date() == older[-1]["time"].date()] if older else []
    levels = 0
    for group in (opening, yesterday):
        if group:
            levels += 1 if price > max(c["high"] for c in group) else -1 if price < min(c["low"] for c in group) else 0
    a, pattern = done[-2], 0
    if a["close"] < a["open"] and last["close"] >= a["open"] and last["open"] <= a["close"]:
        pattern = 1
    elif a["close"] > a["open"] and last["close"] <= a["open"] and last["open"] >= a["close"]:
        pattern = -1
    votes = {
        "VWAP": sign(price - vwap),
        "Trend": 1 if fast > slow and price > slow else -1 if fast < slow and price < slow else 0,
        "Momentum": sign(momentum) if abs(momentum) == 2 else 0,
        "Key levels": sign(levels),
        "Volume": sign(price - last["open"]) if last["volume"] > 1.5 * usual else 0,
        "Candle": pattern,
        "News": sign(news),
        "Market": sign(nifty),
    }
    score = sum(votes.values())
    why = [f"{k}: {'up' if v > 0 else 'down'}" for k, v in votes.items() if v]
    strength = adx(done)
    if abs(score) < 4 or strength < 20:
        if strength < 20:
            why.append("Weak trend (ADX below 20)")
        return {"outlook": "NO TRADE", "why": why or ["No clear signal"], "score": score, "votes": votes}

    side = sign(score)
    risk = 1.5 * sum(c["high"] - c["low"] for c in done[-14:]) / 14
    if risk <= 0:
        return no_trade("Price is not moving")
    qty = int(min(max_loss // risk, capital // price))
    if qty < 1:
        return no_trade("Risk or price too high for your limits")
    return {"outlook": "LEAN UP" if side > 0 else "LEAN DOWN", "score": score, "votes": votes,
            "why": why, "entry": round(price, 2),
            "stop": round(price - side * risk, 2),
            "target": round(price + side * 2 * risk, 2), "qty": qty}
