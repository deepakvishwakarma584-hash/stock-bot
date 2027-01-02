"""Similar setups: finds past 15-minute windows for the same stock where the indicators matched
the current window, shows them side by side, and counts what happened next (after charges).
Past results only. Not a forecast. No count is shown below MIN_MATCHES."""
import bisect
import datetime

import pandas as pd
import streamlit as st

import backtest
import graphics
import trading_brain

MIN_MATCHES = 500
FEATURES = ("VWAP", "Trend", "Volume", "Candle", "RSI", "ADX")


def rsi_value(close):
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean().iloc[-1]
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean().iloc[-1]
    if loss == 0:
        return 100.0
    return float(100 - 100 / (1 + gain / loss))


def key_at(df, k, candles):
    """Indicator labels using only the first k candles (those that ended by the decision time)."""
    sub = df.iloc[:k]
    if len(sub) < 22:
        return None
    day = sub[sub.index.date == sub.index.date[-1]]
    last = sub.iloc[-1]
    vwap = float(((day.High + day.Low + day.Close) / 3 * day.Volume).sum() / day.Volume.sum())
    ema9 = sub.Close.ewm(span=9, adjust=False).mean().iloc[-1]
    ema21 = sub.Close.ewm(span=21, adjust=False).mean().iloc[-1]
    average = sub.Volume.iloc[-21:-1].mean()
    rsi = rsi_value(sub.Close)
    adx = trading_brain.adx(candles[:k])
    return {"VWAP": "above" if last.Close > vwap else "below",
            "Trend": "up" if ema9 > ema21 else "down",
            "Volume": "high" if last.Volume >= 1.5 * average else "normal",
            "Candle": "bull" if last.Close > last.Open else "bear",
            "RSI": "low" if rsi < 30 else "high" if rsi > 70 else "mid",
            "ADX": "trend" if adx >= 20 else "weak"}


def summary_text(n, up):
    if n < MIN_MATCHES:
        return f"Too few matches ({n}). Need at least {MIN_MATCHES} before a count is shown."
    return (f"In {up} of {n} similar past cases ({100 * up / n:.1f}%), price was higher 15 minutes later, "
            f"after charges. Past results only, not a forecast.")


def calc_df(df, symbol=""):
    df = df.sort_index()
    candles = [{"time": t.to_pydatetime(), "open": float(r.Open), "high": float(r.High), "low": float(r.Low),
                "close": float(r.Close), "volume": float(r.Volume)} for t, r in df.iterrows()]
    closes = pd.Series(df.Close.values, index=df.index + pd.Timedelta(minutes=5))
    starts = list(df.index)
    days = sorted(set(df.index.date))
    now = trading_brain.now_ist()
    current = None
    if len(days) and days[-1] == now.date() and 9 * 60 + 45 <= now.hour * 60 + now.minute < 14 * 60 + 30:
        when = now.replace(minute=now.minute - now.minute % 15, second=0, microsecond=0)
        current = key_at(df, bisect.bisect_left(starts, when), candles)
    rows = []
    for day in days[:-1]:  # past days only
        for minute in range(9 * 60 + 45, 14 * 60 + 31, 15):
            when = datetime.datetime.combine(day, datetime.time(minute // 60, minute % 60))
            entry = closes.get(when)
            later15 = closes.get(when + datetime.timedelta(minutes=15))
            if entry is None or later15 is None:
                continue
            later60 = closes.get(when + datetime.timedelta(minutes=60))
            key = key_at(df, bisect.bisect_left(starts, when), candles)
            if key is None:
                continue
            cost = graphics.charges(entry, entry, 100) / (100 * entry)
            rows.append({"Date": str(day), "Time": when.strftime("%H:%M"), **key, "Price": round(float(entry), 2),
                         "15 min %": round(100 * (later15 / entry - 1), 2),
                         "60 min %": None if later60 is None else round(100 * (later60 / entry - 1), 2),
                         "up15": bool(later15 > entry * (1 + cost)),
                         "up60": None if later60 is None else bool(later60 > entry * (1 + cost)),
                         "net15 %": round(100 * (later15 / entry - 1 - cost), 2)})
    matches = [r for r in rows if current and all(r[f] == current[f] for f in FEATURES)]
    return {"symbol": symbol, "current": current, "checked": len(rows), "matches": matches[::-1][:60],
            "n": len(matches), "up15": sum(r["up15"] for r in matches),
            "n60": sum(1 for r in matches if r["up60"] is not None),
            "up60": sum(1 for r in matches if r["up60"])}


@st.cache_data(ttl=600, show_spinner="Comparing with past setups...")
def calc(symbol):
    return calc_df(graphics.bars(symbol + ".NS"), symbol)


def show(symbol):
    res = calc(symbol)
    st.subheader(f"Similar setups: {symbol}")
    if res["current"] is None:
        st.info("Not in a 15-minute decision window now (9:45 AM to 2:30 PM, on a trading day).")
        return
    st.markdown("**Now:** " + ", ".join(f"{f} {res['current'][f]}" for f in FEATURES))
    st.info(summary_text(res["n"], res["up15"]))
    if res["n60"] >= MIN_MATCHES:
        st.caption(f"60 minutes later: higher in {res['up60']} of {res['n60']} similar cases.")
    st.caption(f"Checked {res['checked']} past 15-minute windows. Matched on all six: "
               + ", ".join(FEATURES) + ". Yahoo gives about 60 days, so matches are few.")
    if res["matches"]:
        table = pd.DataFrame(res["matches"]).drop(columns=["up15", "up60"])
        st.dataframe(table, hide_index=True)
    else:
        st.caption("No past window matched all six checks.")
