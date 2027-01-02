"""Extra graphs, saved calls (scorecard) and basic practice trading."""
import csv, datetime, math, os, re
import altair as alt
import pandas as pd
import streamlit as st
import yfinance as yf
import cloud_files, local, trading_brain

CALLS, TRADES, EVENTS = "calls.csv", "practice.csv", "events.csv"  # local files: lost when the app restarts
MIN15 = datetime.timedelta(minutes=15)


def read(path):
    if not os.path.exists(path):
        text = cloud_files.pull(path)  # restore from the data repo after a restart
        if text:
            open(path, "w").write(text)
    return list(csv.DictReader(open(path))) if os.path.exists(path) else []


def add(path, row):
    new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, row.keys())
        if new:
            w.writeheader()
        w.writerow(row)
    cloud_files.push(path, open(path).read())  # keep a copy in the data repo


def bars(ticker, interval="5m"):
    df = yf.Ticker(ticker).history(period="5d", interval=interval).dropna(subset=["Close"])
    if len(df):
        df.index = df.index.tz_convert("Asia/Kolkata").tz_localize(None)
    df.index.name = "Time"
    return df


def last_day(df):
    return df[df.index.date == df.index.date[-1]]


def levels(df):
    """Previous day high/low as resistance and support."""
    before = df[df.index.date < df.index.date[-1]]
    if before.empty:
        return {}
    day = last_day(before)
    return {"resistance": float(day.High.max()), "support": float(day.Low.min())}


def gauge(score):
    angle = math.pi * (1 - (score + 8) / 16)
    x, y = 150 + 95 * math.cos(angle), 140 - 95 * math.sin(angle)
    arc = lambda a, b, c: f'<path d="M{a} A120 120 0 0 1 {b}" fill="none" stroke="{c}" stroke-width="28"/>'
    st.image('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 175">'
             + arc("30 140", "65 55", "#E24B4A") + arc("65 55", "235 55", "#bbbbbb") + arc("235 55", "270 140", "#1D9E75")
             + f'<path d="M150 140L{x:.0f} {y:.0f}" stroke="#378ADD" stroke-width="6"/><circle cx="150" cy="140" r="9" fill="#378ADD"/>'
             + f'<text x="150" y="170" text-anchor="middle" font-size="18" fill="#888">Score {score:+d} of 8</text></svg>')


def record(symbol, result, price):
    """Save a lean once per 15 minutes so it can be checked later."""
    if not result["outlook"].startswith("LEAN"):
        return
    now = trading_brain.now_ist()
    for c in read(CALLS):
        if c["symbol"] == symbol and now - datetime.datetime.fromisoformat(c["when"]) < MIN15:
            return
    add(CALLS, {"when": now.isoformat(timespec="seconds"), "symbol": symbol,
                "side": 1 if result["outlook"] == "LEAN UP" else -1, "price": round(float(price), 2)})


def scorecard():
    done, data = [], {}
    for c in read(CALLS):
        when = datetime.datetime.fromisoformat(c["when"])
        if c["symbol"] not in data:
            data[c["symbol"]] = bars(c["symbol"] + ".NS")
        df = data[c["symbol"]]
        later = df[(df.index >= when + MIN15) & (df.index.date == when.date())]
        if len(later):
            right = int(c["side"]) * (later.Open.iloc[0] - float(c["price"])) > 0
            done.append({"Stock": c["symbol"], "Result": "Right" if right else "Wrong"})
    if not done:
        st.caption("No checked calls yet. A call can be checked after about 15 minutes.")
        return
    st.altair_chart(alt.Chart(pd.DataFrame(done)).mark_bar().encode(
        x="Stock:N", y="count():Q", color=alt.Color("Result:N", scale=alt.Scale(
            domain=["Right", "Wrong"], range=["#1D9E75", "#E24B4A"]))))
    right = sum(d["Result"] == "Right" for d in done)
    st.caption(f"{right} of {len(done)} right, before charges. Too few calls prove nothing.")


def charges(buy, sell, qty):
    """Estimated NSE intraday charges at a discount broker. Check your broker's rates."""
    b, s = buy * qty, sell * qty
    broker = min(20, b * .0003) + min(20, s * .0003)  # Zerodha intraday: Rs 20 or 0.03%, each side
    exchange = (b + s) * .0000297  # NSE transaction charges 0.00297%
    sebi = (b + s) * .000001  # SEBI Rs 10 per crore
    stt = s * .00025  # STT 0.025%, sell side only for intraday
    stamp = b * .00003  # stamp duty 0.003%, buy side
    return broker + stt + stamp + exchange + sebi + .18 * (broker + exchange + sebi)


def open_position(symbol):
    qty, price = 0, 0
    for t in read(TRADES):
        if t["symbol"] == symbol:
            qty, price = (int(t["qty"]), float(t["price"])) if t["side"] == "buy" else (0, 0)
    return qty, price


def trade(side, symbol, qty):
    now = trading_brain.now_ist()
    df = bars(symbol + ".NS", "1m")
    if df.empty or now - df.index[-1] > datetime.timedelta(minutes=5):
        return "No fresh price (market closed or data late), so no practice trade."
    price = round(float(df.Close.iloc[-1]), 2)
    held, bought = open_position(symbol)
    if side == "buy":
        if held or not qty:
            return f"You already hold {symbol}. Sell it first." if held else "Use: practice buy SBIN 10"
        net = 0
    else:
        if not held:
            return f"No practice position in {symbol}."
        qty, net = held, round((price - bought) * held - charges(bought, price, held), 2)
    add(TRADES, {"when": now.isoformat(timespec="seconds"), "symbol": symbol, "side": side,
                 "qty": qty, "price": price, "net": net})
    return f"Practice {side}: {symbol} {qty} at Rs {price}." + (f" Net after charges Rs {net}." if side == "sell" else "")


def profit_line():
    sells = [t for t in read(TRADES) if t["side"] == "sell"]
    if not sells:
        st.caption("No closed practice trades yet. Try: practice buy SBIN 10, then practice sell SBIN")
        return
    total = pd.DataFrame({"Profit/loss Rs": [float(t["net"]) for t in sells]}).cumsum()
    total["Trade"] = range(1, len(total) + 1)
    st.line_chart(total, x="Trade", y="Profit/loss Rs")


def heatmap(stocks):
    rows = []
    for s in stocks[:10]:
        try:
            df = bars(s + ".NS")
            prev = df[df.index.date < df.index.date[-1]].Close.iloc[-1]
            rows.append({"Stock": s, "Change %": round(float(df.Close.iloc[-1] / prev - 1) * 100, 2)})
        except Exception as e:
            print(s, e)
    if rows:
        base = alt.Chart(pd.DataFrame(rows)).encode(y=alt.Y("Stock:N", title=None))
        st.altair_chart(base.mark_rect().encode(color=alt.Color("Change %:Q", scale=alt.Scale(
            scheme="redyellowgreen", domainMid=0))) + base.mark_text(color="black").encode(text="Change %:Q"))


def all_graphs(symbol, stocks):
    df = bars(symbol + ".NS")
    closes = df.Close
    st.subheader("Score meter (price checks only, no news or Nifty)")
    candles = [{"time": t.to_pydatetime(), "open": float(r.Open), "high": float(r.High), "low": float(r.Low),
                "close": float(r.Close), "volume": float(r.Volume)} for t, r in df.iterrows()]
    result = trading_brain.analyse(candles)  # price checks only: no news or Nifty
    if "score" in result:
        gauge(result["score"])
    else:
        st.caption(", ".join(result["why"]))
    change = closes.diff()
    gain, loss = (x.ewm(alpha=1 / 14, adjust=False).mean() for x in (change.clip(lower=0), -change.clip(upper=0)))
    macd = closes.ewm(span=12, adjust=False).mean() - closes.ewm(span=26, adjust=False).mean()
    st.subheader("RSI (above 70 high, below 30 low)")
    st.line_chart(last_day((100 - 100 / (1 + gain / loss)).rename("RSI")), height=260)
    st.subheader("MACD and signal")
    st.line_chart(last_day(pd.DataFrame({"MACD": macd, "Signal": macd.ewm(span=9, adjust=False).mean()})), height=260)
    st.subheader("Today vs Nifty (% from open)")
    try:
        pair = {n: (d := last_day(bars(t))).Close / d.Open.iloc[0] * 100 - 100
                for n, t in ((symbol, symbol + ".NS"), ("Nifty", "^NSEI"))}
        st.line_chart(pd.DataFrame(pair), height=260)
    except Exception as e:
        print("nifty:", e)
        st.caption("Nifty data not available.")
    st.subheader("Watchlist today")
    heatmap(stocks)
    try:
        extra_graphs(symbol)
    except Exception as e:
        print("extra:", e)
        st.caption("Intraday extra graphs not available.")
    st.subheader("Yearly sales and profit (Rs crore)")
    try:
        t = yf.Ticker(symbol + ".NS").income_stmt
        years = (t.loc[["Total Revenue", "Net Income"]].T / 1e7).sort_index()
        years.index = years.index.year.astype(str)
        st.bar_chart(years.set_axis(["Sales", "Profit"], axis=1), stack=False)
    except Exception as e:
        print("yearly:", e)
        st.caption("Yearly figures not available.")


def command(text):
    """Return a reply for: charts SBIN, scorecard, profit, practice buy/sell. Else None."""
    low = text.lower().strip()
    if low == "scorecard":
        return {"text": "**Signal scorecard**", "gfx": ("scorecard",)}
    if low == "profit":
        return {"text": "**Practice profit and loss**", "gfx": ("profit",)}
    e = re.fullmatch(r"event (\S+) (\d{4}-\d{2}-\d{2})(?: (.+))?", low)
    if e:
        found = local.find_stocks([e[1]])
        if not found:
            return "I couldn't find that stock for the event."
        add(EVENTS, {"symbol": found[0], "date": e[2], "note": (e[3] or "event").strip()})
        return f"Saved: {found[0]} {e[3] or 'event'} on {e[2]}. You get a warning the day before and on the day."
    view = re.fullmatch(r"(trend|spikes|levels|vs nifty)(?: (.*))?", low)
    if view:
        found = local.find_stocks((view[2] or "").replace(",", " ").split()) if view[2] else []
        if view[2] and not found:
            return "I couldn't find those stocks."
        return {"text": f"**{view[1].title()}**", "gfx": ("analysis", view[1], found)}
    sim = re.fullmatch(r"similar (\S+)", low)
    if sim:
        found = local.find_stocks([sim[1]])
        if not found:
            return "I couldn't find that stock."
        return {"text": f"**Similar setups: {found[0]}**", "gfx": ("similar", found[0])}
    bt = re.fullmatch(r"(backtest|datacheck) (\S+)", low)
    if bt:
        found = local.find_stocks([bt[2]])
        if not found:
            return "I couldn't find that stock."
        return {"text": f"**{'Backtest' if bt[1] == 'backtest' else 'Data check'}: {found[0]}**", "gfx": (bt[1], found[0])}
    m = re.fullmatch(r"(?:charts|graphs|practice (buy|sell)) (\S+)(?: (\d+))?", low)
    if not m:
        return None
    found = local.find_stocks([m[2]])
    if not found:
        return "I couldn't find that stock."
    if m[1]:
        return trade(m[1], found[0], int(m[3] or 0))
    return {"text": f"**All graphs: {found[0]}**", "gfx": ("all", found[0])}


def show(kind, symbol=None, extra=None):
    try:
        if kind == "scorecard":
            scorecard()
        elif kind == "profit":
            profit_line()
        elif kind == "similar":
            import similar
            similar.show(symbol)
        elif kind == "analysis":
            import analysis_views
            stocks = extra or (st.session_state.get("data") or {}).get("watchlist") or []
            analysis_views.show(symbol, stocks)
        elif kind in ("backtest", "datacheck"):
            import backtest
            for line in (backtest.report(symbol) if kind == "backtest" else backtest.data_report(symbol)):
                st.write(line)
        else:
            all_graphs(symbol, (st.session_state.get("data") or {}).get("watchlist") or [symbol])
    except Exception as e:
        print("graphics:", e)
        st.caption("This graph is not available right now.")


def extra_graphs(symbol):
    """Three intraday graphics: range position, distance from VWAP and volume by time of day."""
    df = last_day(bars(symbol + ".NS"))
    price = float(df.Close.iloc[-1])
    low, high = float(df.Low.min()), float(df.High.max())
    st.subheader("Where price sits in today's range")
    share = (price - low) / (high - low) if high > low else 0.5
    st.progress(min(max(share, 0.0), 1.0), text=f"Rs {price:.2f} · low {low:.2f} · high {high:.2f}")
    vwap = float(((df.High + df.Low + df.Close) / 3 * df.Volume).sum() / df.Volume.sum())
    gap = (price / vwap - 1) * 100
    st.subheader("Distance from VWAP")
    st.metric("Price vs VWAP", f"{gap:+.2f}%", "above VWAP" if gap > 0 else "below VWAP")
    st.subheader("Volume by 30-minute slot")
    slots = df.Volume.groupby(df.index.floor("30min")).sum().reset_index()
    slots.columns = ["Slot", "Volume"]
    slots["Slot"] = slots.Slot.dt.strftime("%H:%M")
    st.altair_chart(alt.Chart(slots).mark_bar().encode(
        x=alt.X("Slot:N", sort=None, title=None), y=alt.Y("Volume:Q", title="Shares")), width="stretch")
