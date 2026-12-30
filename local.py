"""Built-in brain: understands English and Hinglish stock questions without any API key.
It works with keyword rules, so it is simpler than a real AI model."""
import difflib, re
import symbols

ALIASES = {"state bank of india": "SBIN", "state bank": "SBIN", "sbi": "SBIN", "infosys": "INFY",
           "reliance": "RELIANCE", "hdfc bank": "HDFCBANK", "hdfc": "HDFCBANK", "icici": "ICICIBANK",
           "vodafone idea": "IDEA", "vodafone": "IDEA", "tata motors": "TMPV", "zomato": "ETERNAL",
           "airtel": "BHARTIARTL", "maruti": "MARUTI", "axis bank": "AXISBANK", "kotak": "KOTAKBANK",
           "tata steel": "TATASTEEL", "bajaj finance": "BAJFINANCE", "larsen": "LT", "meesho": "MEESHO"}

TERMS = {
    "rsi": "RSI (0 to 100) shows how strong recent moves are. Above 70 is often called overbought, below 30 oversold.",
    "macd": "MACD compares two moving averages. Above its signal line suggests rising momentum, below suggests falling.",
    "vwap": "VWAP is the day's average price weighted by volume. Above it, buyers are stronger.",
    "ema": "EMA is a moving average that gives more weight to recent prices.",
    "supertrend": "Supertrend is a line that follows price using volatility. Price above it means an uptrend.",
    "adx": "ADX shows trend strength, not direction. Above 25 is a strong trend.",
    "stop loss": "A stop-loss is the price where you exit to limit your loss.",
    "stoploss": "A stop-loss is the price where you exit to limit your loss.",
    "support": "Support is a price area where falls have often paused.",
    "resistance": "Resistance is a price area where rises have often paused.",
}

# words that are never a stock name
# tickers that are also everyday words: only match them by company name, never the bare word
WORD_TICKERS = {"idea", "good", "next", "hero", "well", "sail", "one", "mood", "gold", "power"}

SKIP = set("""a an the is are was were be of for to in on at with and or me my i you it its this that what whats
say says tell show give get how about please can could will would should do does did today now share shares stock
price analysis analyse analyze report details detail chart candle candles indicator indicators news new top year
years yearly one last past every all history trend intraday buy bought sell sold target compare vs company result
results add remove watchlist portfolio good bad ka ke ki ko kya hai h batao bata do dikhao aaj kal saal ek mera
meri maine se liye liya pe par mein me aur khabar kaisa kaisi karo kar kharida becha chahiye lena""".split())


def find_stocks(words):
    """Stocks named in the message, in order, without using the internet for each word."""
    known = symbols.companies()
    names = {symbols.clean(n): s for s, n in known.items()}
    found, i = [], 0
    while i < len(words):
        for size in (4, 3, 2, 1):
            part = words[i:i + size]
            if len(part) < size or all(w in SKIP for w in part):
                continue
            phrase = " ".join(part)
            symbol = ALIASES.get(phrase) or names.get(symbols.clean(phrase))
            if not symbol and size == 1 and part[0].upper() in known and part[0] not in WORD_TICKERS:
                symbol = part[0].upper()
            if symbol:
                found.append(symbol)
                i += size - 1
                break
        i += 1
    if not found:  # spelling mistake in a well known name
        for w in words:
            if w not in SKIP and len(w) >= 4:
                close = difflib.get_close_matches(w, list(ALIASES), n=1, cutoff=0.75)
                if close:
                    found.append(ALIASES[close[0]])
    return list(dict.fromkeys(found))


def understand(text, last=None):
    """Return (command, answer). Both empty if the message is not understood."""
    low = re.sub(r"[^a-z0-9&\-. ]", " ", text.lower().replace(",", ""))
    low = " ".join(low.split())
    words = [w.strip(".") for w in low.split() if w.strip(".")]

    def has(*keys):
        return any(re.search(rf"\b{k}\b", low) for k in keys)

    for term, meaning in TERMS.items():
        if has(term) and (has("what is", "what are", "meaning", "explain", "kya hai", "kya hota") or words == term.split()):
            return "", meaning

    simple = {"help": ("what can you do", "help", "kya kar sakte"),
              "watchlist": ("show my watchlist", "my watchlist", "meri list", "watchlist dikhao"),
              "scan": ("scan", "check my watchlist", "watchlist check"),
              "nifty50": ("nifty50", "nifty 50", "strong stocks", "best stocks", "achhe share"),
              "stats": ("stats", "gap history", "weekday history"),
              "mynews": ("mynews", "my news", "meri news", "watchlist news")}
    for command, phrases in simple.items():
        if has(*phrases) and not find_stocks(words):
            return command, ""
    stocks = find_stocks(words)
    if not stocks and last and has("it", "its", "iska", "uska", "iski", "uski"):
        stocks = [last]
    calendar = re.search(r"\b(20[12]\d)\b", low)
    numbers = [n for n in re.findall(r"\b\d+(?:\.\d+)?\b", low) if not calendar or n != calendar.group()]

    if has("market", "nifty", "sensex") and has("news", "khabar", "today", "aaj") and not stocks:
        return "top news", ""
    if has("my portfolio", "portfolio", "my shares", "my holdings", "profit loss"):
        return "portfolio", ""
    if not stocks:
        if has("news", "khabar"):
            return "top news", ""
        return "", ""
    s = stocks[0]
    if has("remove", "delete", "hatao", "nikalo"):
        return ("unalert " + s if has("alert") else "remove " + " ".join(stocks)), ""
    if has("add", "jodo", "dalo") and not has("bought", "buy"):
        return "add " + " ".join(stocks), ""
    if has("alert", "notify", "batana jab"):
        return (f"alert {s} " + " ".join(numbers[:2]), "") if numbers else ("", f"At what price? Example: alert {s} 750 850")
    if has("export", "download", "excel"):
        return f"export {s}", ""
    if has("how many shares", "kitne share", "quantity", "position size") and numbers:
        return f"size {s} {numbers[-1]}", ""
    if has("compare", "vs", "versus", "better") and len(stocks) > 1:
        return "compare " + " ".join(stocks[:4]), ""
    if has("bought", "buyed", "kharida", "liye", "liya") or has("buy") and len(numbers) >= 2:
        if len(numbers) < 2:
            return "", f"Tell me the quantity and price, for example: buy {s} 10 500"
        return f"buy {s} " + " ".join(numbers[:3]), ""
    if has("sold", "becha"):
        return f"sell {s}", ""
    if has("pattern", "predict", "prediction", "odds", "chance", "chances", "badhega", "girega"):
        return f"pattern {s}", ""
    if has("growth", "npa", "npas", "bad loans", "loan growth"):
        return f"growth {s}", ""
    if calendar:
        return f"report {s} {calendar.group()}", ""
    if has("every year", "each year", "yearly", "history", "all years", "har saal") or re.search(r"\b(\d+|ten|five) (years|saal)\b", low):
        return f"history {s}", ""
    if has("one year", "1 year", "last year", "past year", "ek saal"):
        return f"year {s}", ""
    if has("news", "khabar"):
        return f"news {s}", ""
    if has("intraday", "today", "aaj", "live"):
        return f"intraday {s}", ""
    if has("chart", "candle", "candles", "indicator", "indicators", "trend"):
        return f"chart {s}", ""
    if has("company", "fundamental", "fundamentals", "results", "profit", "debt", "pe"):
        return f"company {s}", ""
    return s, ""
