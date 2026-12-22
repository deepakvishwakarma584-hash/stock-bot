"""Alert log, NSE announcements and chart pictures for tracker.py."""
import csv, datetime, http.cookiejar, io, json, urllib.parse, urllib.request, uuid
from pathlib import Path
import yfinance as yf

LOG = Path(__file__).with_name("alerts.csv")
FIELDS = ["time", "symbol", "type", "price", "price_30_min", "change_percent"]


def fill_log(pending, now):
    """Write alerts older than 30 minutes, with the price 30 minutes after each one."""
    for item in pending[:]:
        when = datetime.datetime.fromisoformat(item["time"])
        target = when + datetime.timedelta(minutes=30)
        if now < target:
            continue
        later, change = "", ""
        try:
            prices = yf.Ticker(item["symbol"] + ".NS").history(period="5d", interval="1m")["Close"].dropna()
            same_day = prices[(prices.index <= target) & (prices.index.date == when.date())]
            if len(same_day) and same_day.index[-1] > when:
                later = round(float(same_day.iloc[-1]), 2)
                change = round((later / item["price"] - 1) * 100, 2)
            elif now - target < datetime.timedelta(days=1):
                continue  # try again shortly
        except Exception as e:
            print("log:", e)
            continue
        new = not LOG.exists()
        with LOG.open("a", newline="") as f:
            out = csv.DictWriter(f, FIELDS)
            if new:
                out.writeheader()
            out.writerow({**item, "price_30_min": later, "change_percent": change})
        pending.remove(item)


def log_summary():
    if not LOG.exists():
        return "No finished alerts yet. Each one is recorded 30 minutes after it is sent."
    groups = {}
    with LOG.open() as f:
        for row in csv.DictReader(f):
            if row["change_percent"]:
                groups.setdefault(row["type"], []).append(float(row["change_percent"]))
    lines = [f"{kind}: {len(v)} alerts, price higher after 30 min {sum(x > 0 for x in v)}, "
             f"lower {sum(x < 0 for x in v)}, average {sum(v) / len(v):+.2f}%" for kind, v in groups.items()]
    return "\n".join(lines) or "No results yet."


def announcements(symbol):
    """Company filings on NSE as (id, text). Raises if NSE refuses the request."""
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    opener.addheaders = [("User-Agent", "Mozilla/5.0"), ("Accept", "*/*"),
                         ("Referer", "https://www.nseindia.com/")]
    opener.open("https://www.nseindia.com", timeout=10).read()
    url = ("https://www.nseindia.com/api/corporate-announcements?index=equities&symbol="
           + urllib.parse.quote(symbol))
    with opener.open(url, timeout=10) as resp:
        rows = json.load(resp)[:10]
    return [(str(r.get("seq_id") or r.get("an_dt")),
             f"{r.get('an_dt', '')}: {r.get('desc', '')}. {r.get('attchmntText', '')[:200]}\n"
             f"{r.get('attchmntFile', '')}") for r in rows]


def chart_png(symbol):
    """Today's 1-minute candles with VWAP, EMA lines and volume."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    df = yf.Ticker(symbol + ".NS").history(period="5d", interval="1m").dropna(subset=["Close"])
    for n in (9, 21):
        df[f"EMA{n}"] = df["Close"].ewm(span=n, adjust=False).mean()
    day = df[df.index.date == df.index.date[-1]]
    vwap = ((day.High + day.Low + day.Close) / 3 * day.Volume).cumsum() / day.Volume.cumsum()
    day, vwap = day.tail(90), vwap.tail(90)
    x = range(len(day))
    colors = ["green" if c >= o else "red" for o, c in zip(day.Open, day.Close)]
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(8, 6), sharex=True, height_ratios=[3, 1])
    top.vlines(x, day.Low, day.High, colors=colors, linewidth=1)
    top.bar(x, (day.Close - day.Open).abs(), bottom=day[["Open", "Close"]].min(axis=1), color=colors)
    for label, line in (("VWAP", vwap), ("EMA9", day.EMA9), ("EMA21", day.EMA21)):
        top.plot(x, line.values, label=label, linewidth=1)
    top.legend()
    top.set_title(f"{symbol} 1-min, {day.index[-1]:%d %b %H:%M}")
    bottom.bar(x, day.Volume, color=colors)
    bottom.set_ylabel("Volume")
    ticks = list(x)[::15]
    bottom.set_xticks(ticks, [f"{day.index[i]:%H:%M}" for i in ticks])
    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png", dpi=110)
    plt.close(fig)
    return buf.getvalue()


def send_photo(token, chat, png):
    mark = uuid.uuid4().hex
    body = (f'--{mark}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{chat}\r\n'
            f'--{mark}\r\nContent-Disposition: form-data; name="photo"; filename="chart.png"\r\n'
            f"Content-Type: image/png\r\n\r\n").encode() + png + f"\r\n--{mark}--\r\n".encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendPhoto", data=body,
                                 headers={"Content-Type": f"multipart/form-data; boundary={mark}"})
    urllib.request.urlopen(req, timeout=30).close()


COST = 0.1  # assumed brokerage, taxes and slippage per round trip, in percent. Change to match your broker.


def backtest(symbol):
    """Test the 5-minute trend signal (EMA 9 crossing EMA 21) on about 60 days, closing each day."""
    df = yf.Ticker(symbol + ".NS").history(period="60d", interval="5m").dropna(subset=["Close"])
    if len(df) < 100:
        return "Not enough past data to test."
    close = df["Close"]
    up = close.ewm(span=9, adjust=False).mean() > close.ewm(span=21, adjust=False).mean()
    results = {"Buy": [], "Short": []}
    for _, day in close.groupby(close.index.date):
        trade = None  # (side, entry price)
        for i in range(1, len(day)):
            now, before = up[day.index[i]], up[day.index[i - 1]]
            price, last = day.iloc[i], i == len(day) - 1
            if trade and (now != before or last):
                side, entry = trade
                move = (price / entry - 1) * 100 * (1 if side == "Buy" else -1)
                results[side].append(move - COST)
                trade = None
            if now != before and not last:
                trade = ("Buy" if now else "Short", price)
    lines = [f"{symbol}: 5-minute trend signal, last {len(set(close.index.date))} trading days, "
             f"after {COST}% costs per trade"]
    for side, v in results.items():
        if v:
            lines.append(f"{side}: {len(v)} trades, {sum(x > 0 for x in v) / len(v) * 100:.0f}% made money, "
                         f"average {sum(v) / len(v):+.2f}% per trade, total {sum(v):+.1f}%")
    return "\n".join(lines) + "\nPast results do not promise future results."


def new_split(symbol, since):
    """Date of a split or bonus on or after `since`, else None."""
    try:
        splits = yf.Ticker(symbol + ".NS").splits
        later = [d for d in splits.index if str(d.date()) >= since]
        return str(later[-1].date()) if later else None
    except Exception as e:
        print("split:", e)
        return None
