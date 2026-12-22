"""Find the right NSE symbol, even when the name is misspelled."""
import csv, difflib, io, re, urllib.request
import yfinance as yf

URL = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
# used only if the NSE list cannot be downloaded
BACKUP = {"RELIANCE": "Reliance Industries", "TCS": "Tata Consultancy Services", "INFY": "Infosys",
          "HDFCBANK": "HDFC Bank", "SBIN": "State Bank of India", "ICICIBANK": "ICICI Bank",
          "ITC": "ITC", "WIPRO": "Wipro", "MEESHO": "Meesho", "ETERNAL": "Eternal (Zomato)"}
_list = None


def companies():
    global _list
    if _list:
        return _list
    try:
        req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            rows = list(csv.reader(io.StringIO(resp.read().decode("utf-8-sig"))))[1:]
        found = {r[0].strip(): r[1].strip() for r in rows if len(r) > 1}
        if found:
            _list = found
            return _list
    except Exception as e:
        print("NSE list:", e)
    return BACKUP


def clean(text):
    text = re.sub(r"\b(LIMITED|LTD)\b\.?", "", text.upper())
    return re.sub(r"[^A-Z0-9]", "", text)


def name(symbol):
    return re.sub(r"\s+(Limited|Ltd)\.?$", "", companies().get(symbol, ""), flags=re.I)


def exact(text):
    """Return the symbol if the text is exactly a symbol or company name, else None."""
    known, key = companies(), clean(text)
    symbol = text.upper().replace(" ", "")
    if symbol in known:
        return symbol
    for s, n in known.items():
        if clean(n) == key:
            return s
    try:  # ETFs and new listings may be missing from the list
        if re.fullmatch(r"[A-Z0-9&\-]+", symbol) and not yf.Ticker(symbol + ".NS").history(period="5d").empty:
            return symbol
    except Exception as e:
        print(symbol, e)
    return None


def suggest(text, count=5):
    """Possible matches as (symbol, company name), best first."""
    known, key = companies(), clean(text)
    if not key:
        return []
    keys = {}
    for s, n in known.items():
        words = re.sub(r"[^A-Z0-9 ]", "", n.upper()).split()
        for k in (clean(s), clean(n), words[0] if words else ""):
            keys.setdefault(k, []).append(s)
    found = []
    if len(key) >= 3:  # names that start with what was typed
        found += [s for s, n in known.items() if clean(n).startswith(key) or s.startswith(key)]
    for k in difflib.get_close_matches(key, list(keys), n=count, cutoff=0.6):
        found += keys[k]
    try:
        for q in yf.Search(text, max_results=8).quotes:
            if q.get("symbol", "").endswith(".NS"):
                s = q["symbol"][:-3]
                found.append(s)
                known = {s: q.get("longname") or q.get("shortname") or s, **known}
    except Exception as e:
        print("search:", e)
    return [(s, known.get(s, s)) for s in list(dict.fromkeys(found))[:count]]
