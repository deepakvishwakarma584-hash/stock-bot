"""Quick Analysis views: trend, volume spikes, previous-day levels and stock vs Nifty.
Each returns one row per stock, shown as a table. Rule-based, not a prediction."""
import pandas as pd
import streamlit as st

import graphics


def trend(symbol, df):
    day = graphics.last_day(df)
    if len(day) < 22:
        return None
    close = day.Close
    diff = close.ewm(span=9, adjust=False).mean() - close.ewm(span=21, adjust=False).mean()
    up = diff > 0
    vwap = ((day.High + day.Low + day.Close) / 3 * day.Volume).cumsum() / day.Volume.cumsum()
    changes = up[up != up.iloc[-1]].index  # last moment the short average crossed the long one
    start = up.index[-1] if len(changes) == 0 else up.index[up.index.get_loc(changes[-1]) + 1]
    above = close.iloc[-1] > vwap.iloc[-1]
    word = "UP" if up.iloc[-1] and above else "DOWN" if not up.iloc[-1] and not above else "SIDEWAYS"
    return {"Stock": symbol, "Trend": word, "Since": start.strftime("%H:%M"),
            "Price": round(float(close.iloc[-1]), 2), "vs VWAP %": round(float((close.iloc[-1] / vwap.iloc[-1] - 1) * 100), 2)}


def spikes(symbol, df):
    daily = df.groupby(df.index.date).Volume.sum()
    if len(daily) < 2:
        return None
    today, average = float(daily.iloc[-1]), float(daily.iloc[:-1].tail(5).mean())
    ratio = today / average if average else 0
    return {"Stock": symbol, "Today volume": int(today), "5-day average": int(average),
            "Times average": round(ratio, 2), "Unusual (2x or more)": "YES" if ratio >= 2 else "no"}


def levels(symbol, df):
    days = sorted(set(df.index.date))
    if len(days) < 2:
        return None
    prev = df[df.index.date == days[-2]]
    return {"Stock": symbol, "Prev high": round(float(prev.High.max()), 2), "Prev low": round(float(prev.Low.min()), 2),
            "Prev close": round(float(prev.Close.iloc[-1]), 2), "Price now": round(float(df.Close.iloc[-1]), 2)}


def vs_nifty(symbol, df, nifty):
    day, nd = graphics.last_day(df), graphics.last_day(nifty)
    if day.empty or nd.empty:
        return None
    mine = (day.Close.iloc[-1] / day.Open.iloc[0] - 1) * 100
    market = (nd.Close.iloc[-1] / nd.Open.iloc[0] - 1) * 100
    return {"Stock": symbol, "Stock move %": round(float(mine), 2), "Nifty move %": round(float(market), 2),
            "Difference %": round(float(mine - market), 2)}


VIEWS = {"trend": ("Trend check", trend), "spikes": ("Volume spikes", spikes),
         "levels": ("Previous day levels", levels), "vs nifty": ("Stock vs Nifty", vs_nifty)}


def show(which, stocks):
    title, fn = VIEWS[which]
    st.subheader(title)
    if not stocks:
        st.info("Add stocks to your watchlist, or type them, for example: trend SBIN TCS")
        return
    rows = []
    nifty = graphics.bars("^NSEI") if which == "vs nifty" else None
    for s in stocks[:10]:
        try:
            df = graphics.bars(s + ".NS")
            row = fn(s, df, nifty) if nifty is not None else fn(s, df)
            if row:
                rows.append(row)
        except Exception as e:
            print(s, e)
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True)
    else:
        st.caption("No data for these stocks right now.")
    st.caption("Rule-based views from Yahoo prices, which may be late. Not a prediction.")
