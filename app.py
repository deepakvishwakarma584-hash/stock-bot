import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

import streamlit as st

from signals import analyse, summary

WATCHLIST = ["RELIANCE", "TCS", "INFY", "HDFCBANK", "SBIN"]


def get_news(symbol):
    query = urllib.parse.quote(f"{symbol} share NSE when:7d")
    url = f"https://news.google.com/rss/search?q={query}&hl=en-IN&gl=IN&ceid=IN:en"
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            items = ET.fromstring(resp.read()).findall("./channel/item")[:5]
    except Exception as e:
        return f"News not available ({e})"
    lines = ["**News (last 7 days)**"]
    if not items:
        lines.append("No recent headlines found.")
    for i in items:
        title = i.findtext("title", "").replace("[", "(").replace("]", ")")
        lines.append(f"- [{title}]({i.findtext('link')}) · {i.findtext('pubDate', '')[:16]}")
    return "\n".join(lines)


def answer(symbol):
    try:
        r = analyse(symbol)
    except Exception as e:
        return {"text": f"{symbol}: could not fetch data ({e})"}
    if r is None:
        return {"text": f"{symbol}: not enough data (check the symbol)"}
    text = summary(r).replace("\n", "  \n") + "\n\n" + get_news(symbol)
    return {"text": text, "chart": r["chart"]}


def show(msg):
    with st.chat_message(msg["role"]):
        st.markdown(msg["text"])
        if "chart" in msg:
            st.line_chart(msg["chart"])


st.title("Stock Signal Bot")
st.caption("Signals can fail. Not financial advice.")
history = st.session_state.setdefault("history", [])
for m in history:
    show(m)

prompt = st.chat_input("Type TCS, or TCS, INFY, or scan")
if prompt:
    history.append({"role": "user", "text": prompt})
    show(history[-1])
    if prompt.strip().lower() == "scan":
        symbols = WATCHLIST
    else:
        symbols = [x.strip().upper() for x in prompt.split(",") if x.strip()]
    for s in symbols:
        history.append({"role": "assistant", **answer(s)})
        show(history[-1])
