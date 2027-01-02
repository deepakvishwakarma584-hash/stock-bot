import os
import altair as alt
import streamlit as st
import answer as answers
import brain
import brain_view
import graphics
import monitor_page
import company
import extras
import local
import monitor
import phone
import skills
import voice_input
import symbols
from signals import analyse, summary
import voice_actions

ANALYSIS = {"Stock analysis": "{}", "Trend check": "trend {}", "Volume spikes": "spikes {}",
            "Levels": "levels {}", "Vs Nifty": "vs nifty {}", "Backtest": "backtest {}",
            "Data check": "datacheck {}", "Similar setup": "similar {}"}
QUICK = (("All graphs", "charts {}"), ("Scorecard", "scorecard"), ("Practice P&L", "profit"), ("AI brain", "brain {}"), ("Analysis", "{}"), ("Pattern", "pattern {}"), ("News", "news {}"), ("One year", "year {}"),
         ("All years", "history {}"), ("Company", "company {}"), ("Growth", "growth {}"),
         ("Monitor", "page:monitor"))

try:
    for k in ("DATA_REPO", "DATA_TOKEN", "APP_PIN", "GEMINI_API_KEY", "GEMINI_MODEL"):
        if k in st.secrets:
            os.environ[k] = str(st.secrets[k])
except Exception:
    pass

st.title("Stock Signal Bot")
st.caption("Signals can fail. Not financial advice. Type help for commands.")

pin = os.environ.get("APP_PIN")
if pin and not st.session_state.get("unlocked"):
    if st.text_input("PIN", type="password", key="pin_box") != pin:
        st.stop()
    st.session_state.unlocked = True
    st.rerun()  # box disappears after the right PIN
if extras.cloud_ready() and not pin:
    st.error("Add APP_PIN in Secrets to protect your data.")
    st.stop()

def ask_ai(prompt):
    return extras.ask(prompt) if os.environ.get("GEMINI_API_KEY") else ""


def voice_act(text):
    """Open the button and fill in the stock or monitor levels. Returns True if it acted."""
    pick, stock, target, stop = voice_actions.route(text, QUICK, ask=ask_ai)
    if not pick:
        return False
    label, cmd = pick
    name = f" for {stock}" if stock else ""
    if cmd == "page:monitor":
        st.session_state.page = "monitor"
        if stock:
            st.session_state.mon_stock = stock
        if target:
            st.session_state.mon_target = target
        if stop:
            st.session_state.mon_stop = stop
        msg = f"Opening Monitor{name}. Press Start to begin."
    else:
        st.session_state.page = "view"
        st.session_state.view = (label, cmd)
        if stock and "{}" in cmd:
            st.session_state[f"stock_{label}"] = stock
        msg = f"Opening {label}{name}."
    st.success(msg)
    return True


spoken = voice_input.listen()  # microphone on every page
if spoken and voice_act(spoken):
    spoken = None  # handled as an action, not sent to chat

HELP = """- TCS, state bank, or TCS, INFY: check stocks with AI
- scan: your watchlist
- brain SBIN: AI brain with chart
- charts SBIN, scorecard, profit: graphs
- practice buy SBIN 10, practice sell SBIN: practice trade
- outlook: Next 15 min table for your watchlist
- top news: market news and impact
- news TCS: news, results and impact
- year TCS: one year price analysis
- teach morning check = scan: teach me your own words
- skills / forget morning check
- monitor SBIN 850 780: speak price and analysis every minute (target, stop-loss)
- stop monitoring SBIN
- short SBIN 10 800 760: monitor a short sale
- log: how past alerts turned out
- test SBIN: try the 5-minute signal on past data
- history TCS: report for every year
- pattern TCS: what happened after similar charts in 5 years
- growth SBIN: sales, profit, loan growth and NPA news
- report TCS 2024: one year, month by month
- company TCS: key numbers, yearly results, pros and cons
- compare TCS INFY: side by side
- ask TCS how much debt does it have
- mynews: news for your watchlist
- export TCS: download financials for Excel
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


def link(item):
    title, _, url = item.partition("\n")
    if not url:
        return title
    title = title[2:].replace("[", "(").replace("]", ")")
    return f"- [{title}]({url.strip()})"


def report(symbol):
    r = analyse(symbol)
    if r is None:
        return f"{symbol}: not enough data"
    news = extras.get_news(f"{symbol} share NSE")
    if os.environ.get("GEMINI_API_KEY"):
        try:
            view = extras.ai(symbol, r, news)
        except Exception as e:
            view = f"AI not available right now ({e})."
    else:
        view = "Add GEMINI_API_KEY in Streamlit Secrets to get the AI summary."
    text = summary(r).replace("\n", "  \n")
    held = st.session_state.get("data", {}).get("holdings", {}).get(symbol)
    if held:
        check = extras.exit_check(r, held[1])[1].replace("\n", "  \n")
        text = "**Your shares (exit check)**  \n" + check + "\n\n" + text
    reply = {}
    try:
        live = extras.intraday(symbol)
        text += "\n\n" + extras.buy_plan(live) + "\n\n**Intraday**\n\n" + live["text"]
        reply["candles"] = live["candles"]
    except Exception as e:
        print(symbol, e)
        text += "\n\nIntraday data not available."
    reply["text"] = (text + "\n\n**AI view**\n\n" + view.replace("\n", "  \n")
            + "\n\n**News**\n" + "\n".join(map(link, news)))
    return reply


def news(words):
    """'top news' for the market, 'news SBIN' for one stock."""
    typed = " ".join(words)
    symbol = None
    if typed:
        symbol = symbols.exact(typed)
        if not symbol:
            return options(typed, symbols.suggest(typed), "news {}")
    r = extras.news_report(symbol)
    text = f"**{r['title']}**\n\n"
    if r["results"]:
        text += "**Results**  \n" + r["results"].replace("\n", "  \n") + "\n\n"
    text += "**Impact**  \n" + r["ai"].replace("\n", "  \n")
    return text + "\n\n**Headlines**\n" + "\n".join(map(link, r["news"]))


def company_command(cmd, args, text):
    if not args:
        return "Add a stock name, for example: company TCS"
    wanted = args if cmd == "COMPARE" else [args[0]] if cmd in ("ASK", "REPORT") else [" ".join(args)]
    found = []
    for typed in wanted:
        symbol = symbols.exact(typed)
        if not symbol:
            return options(typed, symbols.suggest(typed), "company {}")
        found.append(symbol)
    if cmd == "COMPARE":
        if not 2 <= len(found) <= 4:
            return "Give 2 to 4 symbols, for example: compare TCS INFY"
        return company.compare(found)
    if cmd == "ASK":
        parts = text.split(maxsplit=2)
        if len(parts) < 3:
            return "Type your question after the symbol: ask TCS how much debt does it have"
        return company.question(found[0], parts[2])
    if cmd == "EXPORT":
        data = company.export(found[0])
        if not data:
            return "Financial data is not available."
        return {"text": f"Financials for {found[0]} are ready.", "file": (f"{found[0]}.csv", data)}
    if cmd == "PATTERN":
        return company.pattern_odds(found[0])
    if cmd == "GROWTH":
        return company.growth(found[0])
    if cmd == "HISTORY":
        return company.history(found[0])
    if cmd == "REPORT":
        year = int(args[1]) if len(args) > 1 and args[1].isdigit() else None
        return company.history(found[0], year)
    if cmd == "YEAR":
        return company.year(found[0])
    return company.report(found[0])


# these change saved data, so AI's reading of them must be confirmed with a button
CHANGES = ("BUY", "SELL", "ADD", "REMOVE", "ALERT", "UNALERT")


def smart(text):
    """Run clear commands directly. Then try the built-in brain, then Gemini if there is a key."""
    key = os.environ.get("GEMINI_API_KEY")
    managed = skills.manage(text)
    if managed:
        return managed
    text = skills.apply_names(text)
    drawn = graphics.command(text)
    if drawn:
        return drawn
    words = text.lower().replace(",", " ").split()
    if words and words[0] == "outlook":
        stocks = local.find_stocks(words[1:])
        if words[1:] and not stocks:
            return "I couldn't find that stock. Example: outlook SBIN TCS"
        data = st.session_state.get("data") or extras.load()[0]
        stocks = stocks or data["watchlist"]
        return brain_view.outlook(stocks) if stocks else "Your watchlist is empty. Use: add TCS"
    if text.lower().startswith("brain "):
        typed = text[6:].strip()
        symbol = symbols.exact(typed)
        if not symbol:
            return options(typed, symbols.suggest(typed), "brain {}")
        st.session_state.last = symbol
        return brain_view.run(symbol)
    watching = monitor.command(text)
    if watching:
        return watching
    taught = skills.recall(text)
    if taught:
        if taught.split()[0].upper() in CHANGES:
            st.session_state.options.append((f"Yes: {taught}", taught))
            return f"You taught me this means **{taught}**. Tap the button to confirm."
        return remember(taught, run(taught))
    if text.lower().strip(" !.?") in ("hi", "hii", "hello", "hey", "namaste"):
        return ("Hello! Ask me about any stock, for example: 'SBI every year report'. "
                f"Built-in brain is on (no key needed). Gemini is {'on' if key else 'off'}.")
    if brain.is_command(text):
        return remember(text, run(text))
    command, answer = local.understand(text, st.session_state.get("last"))
    first = command.split()[0].upper() if command else ""
    problem = ""
    if key and first not in CHANGES:  # let Gemini answer the question as asked
        recent = [m for role, m in st.session_state.get("history", []) if role == "user"]
        try:
            stocks = local.find_stocks(text.lower().replace("?", " ").split())
            if not stocks:  # spelling mistakes, or "it"
                found, said = brain.understand(text, HELP, recent)
                stocks = local.find_stocks(found.lower().split())
                if not stocks:
                    if said:
                        return said
                    command = found or command
            if stocks:
                st.session_state.last = stocks[0]
                data = st.session_state.get("data") or extras.load()[0]
                return answers.reply(text, stocks, recent, data.get("holdings"))
        except Exception as e:
            print("AI:", e)
            problem = f"Gemini did not answer ({e}). Showing the standard report instead."
        first = command.split()[0].upper() if command else ""
    if not command and not answer:
        st.session_state.unknown = text
        problem = problem or ("I didn't understand that yet. Teach me by typing 'means' and the command, "
                              "for example: means news SBIN")
    if not command:
        return answer or problem or ("I need a working Gemini key to answer that freely. "
                                     "Without it, name a stock and I will analyse it.")
    if first in CHANGES:
        st.session_state.options.append((f"Yes: {command}", command))
        return f"I understood: **{command}**. Tap the button to confirm."
    result = remember(command, run(command))
    if problem and isinstance(result, dict):
        result["text"] = problem + "\n\n" + result["text"]
    elif problem:
        result = problem + "\n\n" + result
    return result


def remember(command, reply):
    """Keep the last stock named, so 'its news' works."""
    stocks = local.find_stocks(command.lower().split())
    if stocks:
        st.session_state.last = stocks[0]
    return reply


def join(replies):
    """One stock keeps its candle chart. Several stocks are shown as text only."""
    if len(replies) == 1:
        return replies[0]
    return "\n\n---\n\n".join(r["text"] if isinstance(r, dict) else r for r in replies)


def options(typed, found, command="{}"):
    """Ask which stock was meant. Tapping a button runs the command with that symbol."""
    if not found:
        return f"I couldn't find '{typed}'. Try the company name."
    st.session_state.misspelt = typed
    st.session_state.options += [(f"{s} - {n}", command.format(s)) for s, n in found]
    return f"I couldn't find '{typed}'. Did you mean one of these? Tap a button below."


def lookup(text):
    words = text.lower().split()
    if len(words) > 1 and words[0] in ("why", "what", "how", "when", "which", "should", "is", "will"):
        return ("I can't answer general questions yet. Type a stock name like TCS, "
                "or type help to see what I can do.")
    replies = []
    for part in filter(None, (x.strip() for x in text.split(","))):
        whole = symbols.exact(part)
        if whole:
            names = [(part, whole)]
        else:
            words = [(w, symbols.exact(w)) for w in part.split()]
            names = words if all(s for _, s in words) else [(part, None)]
        for typed, symbol in names:
            replies.append(report(symbol) if symbol else options(typed, symbols.suggest(typed)))
    return join(replies)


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
    rest = words[1:] if cmd == "TOP" else words
    if rest and rest[0] in ("NEWS", "NEW"):
        whole = symbols.exact(text) if rest[0] == "NEW" else None  # e.g. New India Assurance
        return lookup(whole) if whole else news(rest[1:])
    if cmd in ("COMPANY", "COMPARE", "ASK", "EXPORT", "YEAR", "HISTORY", "REPORT", "GROWTH", "PATTERN"):
        return company_command(cmd, args, text)
    if cmd == "MYNEWS":
        parts = [f"**{s}**\n" + "\n".join(map(link, extras.get_news(f"{s} share NSE", 3)))
                 for s in data["watchlist"][:8]]
        return "\n\n".join(parts) or "Your watchlist is empty. Use: add TCS"
    if cmd in ("BUYED", "BOUGHT", "BUY"):
        cmd = words[0] = "BUY"
        numbers = []
        while args and len(numbers) < 3 and args[-1].replace(".", "", 1).isdigit():
            numbers.insert(0, args.pop())
        if not args or len(numbers) < 2:
            return ("Please include the stock name: buy NAME QUANTITY PRICE TARGET (target is optional)\n\n"
                    "Example: buy SBIN 10 1112 1119")
        args = [" ".join(args)] + numbers  # names like STATE BANK work too
        words = [cmd] + args
    if cmd == "AI" and args:  # old style still works
        return lookup(" ".join(args))
    # check spelling before using or saving a symbol
    spots = {"INTRADAY": 1, "CHART": 1, "SIZE": 1, "ALERT": 1, "BUY": 1, "ADD": len(args)}.get(cmd, 0)
    for i in range(min(spots, len(args))):
        found = symbols.exact(args[i])
        if not found:
            fixed = words[:]
            fixed[i + 1] = "{}"
            return options(args[i], symbols.suggest(args[i]), " ".join(fixed))
        words[i + 1] = args[i] = found
    if cmd == "HELP":
        return HELP
    if cmd == "INTRADAY":
        return extras.intraday(args[0])
    if cmd == "CHART":
        return extras.chart_analysis(args[0])
    if cmd == "SCAN":
        return join([report(s) for s in data["watchlist"]])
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
        if len(args) > 3:  # target, with a 5% stop-loss level
            data.setdefault("targets", {})[args[0]] = [round(float(args[2]) * 0.95, 2), float(args[3])]
        changed = True
    elif cmd == "SELL":
        data["holdings"].pop(args[0], None)
        changed = True
    elif cmd != "WATCHLIST":
        return lookup(text)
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


def draw_years(df):
    """One candle for each year."""
    color = alt.condition("datum.Close >= datum.Open", alt.value("#22a06b"), alt.value("#e34935"))
    base = alt.Chart(df).encode(x=alt.X("year:O", title=None))
    chart = base.mark_rule().encode(y=alt.Y("Low:Q", title="Price"), y2="High:Q", color=color)
    chart += base.mark_bar(size=14).encode(y="Open:Q", y2="Close:Q", color=color)
    st.caption("Yearly candles")
    st.altair_chart(chart, use_container_width=True)


def show(role, msg):
    with st.chat_message(role):
        if isinstance(msg, dict):
            st.markdown(msg["text"])
            if "file" in msg:
                name, content = msg["file"]
                st.download_button("Download", content, name, "text/csv", key=f"file{id(msg)}")
            if "gfx" in msg:
                graphics.show(*msg["gfx"])
            if "outlook" in msg:
                brain_view.draw_outlook(msg["outlook"])
            if "brain" in msg:
                brain_view.draw(*msg["brain"])
            if "candles" in msg:
                draw(msg["candles"])
            if "yearly" in msg:
                draw_years(msg["yearly"])
            for title, frame in msg.get("charts", []):
                st.caption(title)
                st.line_chart(frame)
        else:
            st.markdown(msg)


st.button("Next 15 min table", on_click=lambda: st.session_state.update(pick="outlook"))

top = st.container()  # live price sits here, filled at the end
history = st.session_state.setdefault("history", [])
for role, msg in history:
    show(role, msg)

def run_reply(text):
    with st.spinner("Checking..."):
        try:
            return smart(text)
        except (IndexError, ValueError):
            return "I couldn't read that. Type help to see the format."
        except Exception as e:
            return f"Something failed: {e}"


@st.fragment(run_every=60)  # refreshes every minute
def view_body(label, template):
    st.header(label)
    if "{}" not in template:  # no stock needed
        show("assistant", run_reply(template))
        return
    key = f"stock_{label}"
    st.text_input("Stock for this page", key=key, placeholder="Type a stock, for example TCS")
    st.caption("Suggestions:")
    with st.container(horizontal=True):
        for name in ("TCS", "RELIANCE", "INFY", "HDFCBANK"):
            st.button(name, key=f"pick_{label}_{name}", on_click=lambda n=name: st.session_state.update({key: n}))
    typed = (st.session_state.get(key) or "").strip()
    if not typed:
        st.info("Type a stock above to see its details.")
        return
    found = local.find_stocks(typed.split())
    if not found:
        st.warning("I couldn't find that stock. Try the company name or a symbol like TCS.")
        return
    st.subheader(f"Showing {found[0]}")
    if label == "Analysis":  # one button, all analysis items
        choice = st.selectbox("What do you want to see?", list(ANALYSIS), key="analysis_choice")
        template = ANALYSIS[choice]
    show("assistant", run_reply(template.format(found[0])))


if st.session_state.get("page") == "monitor":
    monitor_page.render()
    st.stop()

if st.session_state.get("page") == "view":
    if st.button("‹ Back", key="view_back"):
        st.session_state.page = "home"
        st.rerun()
    label, template = st.session_state.get("view", ("Result", ""))
    view_body(label, template)
    st.stop()
    key = f"stock_{label}"
    st.text_input("Stock for this page", key=key, placeholder="Type a stock, for example TCS")
    st.caption("Suggestions:")
    with st.container(horizontal=True):
        for name in ("SBIN", "TCS", "RELIANCE", "INFY"):
            st.button(name, key=f"pick_{label}_{name}", on_click=lambda n=name: st.session_state.update({key: n}))
    typed = (st.session_state.get(key) or "").strip()
    found = local.find_stocks(typed.split()) if typed else ["SBIN"]
    if not found:
        st.warning("I couldn't find that stock. Try the company name or a symbol like TCS.")
    else:
        st.caption(f"Showing {found[0]}")
        with st.spinner("Checking..."):
            try:
                reply = smart(template.format(found[0]))
            except (IndexError, ValueError):
                reply = "I couldn't read that. Type help to see the format."
            except Exception as e:
                reply = f"Something failed: {e}"
        show("assistant", reply)
    st.stop()

typed = st.chat_input("Ask me anything about a stock")
prompt = st.session_state.pop("pick", None) or typed or spoken
if prompt and prompt.strip(" ,"):
    named = local.find_stocks(prompt.lower().replace(",", " ").split())
    if named:  # any stock typed in chat becomes the stock shown in the live panel
        st.session_state.last = named[0]
    st.session_state.options = []
    st.chat_message("user").markdown(prompt)
    with st.spinner("Checking..."):
        try:
            # a misheard word must never change saved data without a tap
            if prompt == spoken and prompt.split()[0].upper() in CHANGES:
                st.session_state.options.append((f"Yes: {prompt}", prompt))
                reply = f"I heard: **{prompt}**. Tap the button to confirm."
            else:
                reply = smart(prompt)
        except (IndexError, ValueError):
            reply = "I couldn't read that. Type help to see the format."
        except Exception as e:
            reply = f"Something failed: {e}"
    show("assistant", reply)
    history += [("user", prompt), ("assistant", reply)]
    if prompt == spoken:
        voice_input.say(reply)


def choose(command):
    typed = st.session_state.pop("misspelt", None)
    if typed and symbols.exact(command.split()[-1]):
        skills.learn_name(typed, command.split()[-1].upper())
    st.session_state.pick = command


for i, (label, command) in enumerate(st.session_state.get("options", [])):
    st.button(label, key=f"option{i}", on_click=choose, args=(command,))

phone.panel()
if st.session_state.get("monitor"):
    monitor.live()

# reminder of what can be typed, with one-tap buttons for the last stock


def quick(label, command):
    """Monitor opens its own page; every other button opens a page showing its result."""
    if command.startswith("page:"):
        st.session_state.page = command[5:]
        return
    st.session_state.page = "view"
    st.session_state.view = (label, command)


stock = st.session_state.get("last")  # no default stock shown
st.caption(f"Tap for {stock}:")
for row in range(0, len(QUICK), 2):
    with st.container(horizontal=True):
        for label, command in QUICK[row:row + 2]:
            st.button(label, key=f"quick_{label}", on_click=quick, args=(label, command), width="stretch")
st.caption("Or type: pattern TCS, news TCS, year TCS, history TCS, company TCS, growth TCS, "
           "monitor TCS, compare TCS INFY, top news, portfolio, skills, help")

with top:
    brain_view.live()
