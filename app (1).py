import os
import altair as alt
import streamlit as st
import extras
from signals import analyse, summary

try:
    for k in ("DATA_REPO", "DATA_TOKEN", "APP_PIN", "GEMINI_API_KEY", "GEMINI_MODEL"):
        if k in st.secrets:
            os.environ[k] = str(st.secrets[k])
except Exception:
    pass

st.title("Stock Signal Bot")
st.caption("Signals can fail. Not financial advice. Type help for commands.")

pin = os.environ.get("APP_PIN")
if pin and st.text_input("PIN", type="password") != pin:
    st.stop()
if extras.cloud_ready() and not pin:
    st.error("Add APP_PIN in Secrets to protect your data.")
    st.stop()

HELP = """- TCS or TCS, INFY: check stocks
- scan: your watchlist
- ai TCS: short AI summary
- intraday TCS: 1-minute candles and indicators
- chart TCS: indicators and analysis
- nifty50: strong signals only
- add TCS / remove TCS / watchlist
- alert TCS 3500 3800: message below 3500 or above 3800
- unalert TCS: stop price alert
- buy TCS 10 3500 (quantity, price)
- sell TCS: remove from tracking
- portfolio: profit and loss
- size TCS 100000: quantity and stop for your capital
- stats: gap and weekday history"""


def report(symbol):
    r = analyse(symbol)
    if r is None:
        return f"{symbol}: not enough data"
    news = "\n".join(extras.get_news(f"{symbol} share NSE"))
    return summary(r).replace("\n", "  \n") + "\n\n**News**\n" + news


def portfolio(holdings):
    if not holdings:
        return "No stocks tracked. Use: buy TCS 10 3500"
    lines, total = [], 0
    for s, (qty, price) in holdings.items():
        r = analyse(s)
        if r is None:
            lines.append(f"- {s}: no data")
            continue
        pl = (r["close"] - price) * qty
        total += pl
        warn = "\n\n  " + extras.exit_check(r, price)[1].replace("\n", "  \n  ")
        lines.append(f"- {s}: {qty:g} at {price:.2f}, now {r['close']:.2f}, P&L Rs {pl:+.0f}{warn}")
    return "\n".join(lines) + f"\n\nTotal (before charges): Rs {total:+.0f}"


def run(text):
    if extras.cloud_ready() or "data" not in st.session_state:
        st.session_state.data, st.session_state.sha = extras.load()
    data = st.session_state.data
    words = text.upper().replace(",", " ").split()
    cmd, args = words[0], words[1:]
    changed = False
    if cmd == "HELP":
        return HELP
    if cmd == "AI":
        if not os.environ.get("GEMINI_API_KEY"):
            return "Add GEMINI_API_KEY in Streamlit Secrets."
        return extras.ai(args[0])
    if cmd == "INTRADAY":
        return extras.intraday(args[0])
    if cmd == "CHART":
        return extras.chart_analysis(args[0])
    if cmd == "SCAN":
        return "\n\n---\n\n".join(report(s) for s in data["watchlist"])
    if cmd == "NIFTY50":
        return extras.strong_scan()
    if cmd == "STATS":
        return extras.stats()
    if cmd == "PORTFOLIO":
        return portfolio(data["holdings"])
    if cmd == "SIZE":
        return extras.size(args[0], float(args[1]))
    if cmd in ("ALERT", "UNALERT"):
        targets = data.setdefault("targets", {})
        if cmd == "ALERT":
            targets[args[0]] = [float(args[1]), float(args[2]) if len(args) > 2 else 0]
        else:
            targets.pop(args[0], None)
        st.session_state.sha = extras.save(data, st.session_state.sha)
        note = "" if extras.cloud_ready() else " (not saved permanently until DATA_REPO is set up)"
        rows = [f"- {s}: below {lo:g}" + (f", above {hi:g}" if hi else "") for s, (lo, hi) in targets.items()]
        return "Price alerts" + note + ":\n" + ("\n".join(rows) or "none")
    if cmd == "ADD":
        data["watchlist"] += [s for s in args if s not in data["watchlist"]]
        changed = True
    elif cmd == "REMOVE":
        data["watchlist"] = [s for s in data["watchlist"] if s not in args]
        changed = True
    elif cmd == "BUY":
        data["holdings"][args[0]] = [float(args[1]), float(args[2])]
        changed = True
    elif cmd == "SELL":
        data["holdings"].pop(args[0], None)
        changed = True
    elif cmd != "WATCHLIST":
        return "\n\n---\n\n".join(report(s) for s in words)
    if changed:
        st.session_state.sha = extras.save(data, st.session_state.sha)
    note = "" if extras.cloud_ready() else "\n\nNot saved permanently until DATA_REPO is set up."
    return "Watchlist: " + ", ".join(data["watchlist"]) + "\n\n" + portfolio(data["holdings"]) + note


def draw(df):
    x = alt.X(df.columns[0] + ":T", title=None)
    color = alt.condition("datum.Close >= datum.Open", alt.value("#22a06b"), alt.value("#e34935"))
    base = alt.Chart(df).encode(x=x)
    y = alt.Scale(zero=False)
    chart = base.mark_rule().encode(y=alt.Y("Low:Q", scale=y, title="Price"), y2="High:Q", color=color)
    chart += base.mark_bar(size=4).encode(y="Open:Q", y2="Close:Q", color=color)
    for name, shade in (("VWAP", "orange"), ("EMA9", "blue"), ("EMA21", "purple"), ("Supertrend", "gray")):
        chart += base.mark_line(color=shade).encode(y=name + ":Q")
    st.altair_chart(chart, use_container_width=True)
    st.caption("VWAP orange, EMA9 blue, EMA21 purple, Supertrend gray")


def show(role, msg):
    with st.chat_message(role):
        if isinstance(msg, dict):
            st.markdown(msg["text"])
            if "candles" in msg:
                draw(msg["candles"])
            for title, frame in msg.get("charts", []):
                st.caption(title)
                st.line_chart(frame)
        else:
            st.markdown(msg)


history = st.session_state.setdefault("history", [])
for role, msg in history:
    show(role, msg)

prompt = st.chat_input("Type a stock or help")
if prompt and prompt.strip(" ,"):
    st.chat_message("user").markdown(prompt)
    with st.spinner("Checking..."):
        try:
            reply = run(prompt)
        except (IndexError, ValueError):
            reply = "I couldn't read that. Type help to see the format."
        except Exception as e:
            reply = f"Something failed: {e}"
    show("assistant", reply)
    history += [("user", prompt), ("assistant", reply)]
