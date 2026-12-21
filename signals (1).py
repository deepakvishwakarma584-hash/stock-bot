import yfinance as yf


def analyse(symbol):
    ticker = symbol if symbol.startswith("^") or "." in symbol else symbol + ".NS"
    df = yf.Ticker(ticker).history(period="10y").dropna(subset=["Close"])
    if len(df) < 70:
        return None

    close, vol, high = df["Close"], df["Volume"], df["High"]
    sma20, sma50 = close.rolling(20).mean(), close.rolling(50).mean()
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    down = (-d.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rsi = 100 - 100 / (1 + up / down)
    avg_vol = vol.shift(1).rolling(20).mean()

    flags = {
        "Volume is 2x or more the 20-day average": (avg_vol > 0) & (vol >= 2 * avg_vol),
        "Price broke above the 20-day high": close > high.shift(1).rolling(20).max(),
        "20-day average crossed above 50-day": (sma20 > sma50) & (sma20.shift(1) <= sma50.shift(1)),
        "RSI crossed above 50": (rsi > 50) & (rsi.shift(1) <= 50),
    }
    signals = [name for name, f in flags.items() if f.iloc[-1]]

    checks = {
        "Price broke below the 20-day low": close < df["Low"].shift(1).rolling(20).min(),
        "20-day average crossed below 50-day": (sma20 < sma50) & (sma20.shift(1) >= sma50.shift(1)),
        "RSI crossed below 50": (rsi < 50) & (rsi.shift(1) >= 50),
        "Heavy-volume fall": (vol >= 2 * avg_vol) & (avg_vol > 0) & (d < 0),
    }
    warnings = [name for name, f in checks.items() if f.iloc[-1]]
    # a volume spike on a falling day is not a buy signal
    if d.iloc[-1] < 0:
        signals = [x for x in signals if not x.startswith("Volume")]

    # Past record: days with 2+ signals, and whether price was higher 10 days later
    past = (sum(f.astype(int) for f in flags.values()) >= 2).iloc[50:-10]
    rose = (close.shift(-10) > close).iloc[50:-10]

    return {
        "symbol": symbol,
        "close": close.iloc[-1],
        "date": df.index[-1].date(),
        "signals": signals,
        "warnings": warnings,
        "stop": df["Low"].iloc[-10:].min(),
        "cases": int(past.sum()),
        "hit": rose[past].mean() * 100 if past.sum() else None,
        "base": rose.mean() * 100,
        "chart": close.tail(120),
    }


def summary(r):
    label = ["No signal", "Weak", "Watch", "Strong", "Very strong"][len(r["signals"])]
    lines = [f"{r['symbol']}: {label}", f"Close: Rs {r['close']:.2f} ({r['date']:%d %b})"]
    lines += [f"- {s}" for s in r["signals"]]
    if r["signals"]:
        lines.append(f"10-day low (possible stop-loss): Rs {r['stop']:.2f}")
    lines += [f"- SELL warning: {w}" for w in r["warnings"]]
    if r["cases"]:
        lines.append(f"Past record: after 2+ signals, price was higher 10 days later "
                     f"{r['hit']:.0f}% of the time ({r['cases']} cases). Any day: {r['base']:.0f}%.")
    else:
        lines.append("Past record: no days with 2+ signals to compare.")
    return "\n".join(lines)
