"""Backtest of the eight checks on Yahoo 5-minute data (about 60 days), compared with random entries.
Leans use no news and no Nifty (not available historically), so only six checks count.
Charges are deducted. Results are history only, not a forecast."""
import bisect
import datetime

import pandas as pd
import streamlit as st

import graphics
import trading_brain

EXPECTED_PER_DAY = 75  # 9:15 to 15:25 start times, 5-minute candles
MIN_LEANS = 500  # below this, no pass or fail is shown
EDGE = 0.05  # rule must beat random entries by 5 points to count as an edge


def run_df(df):
    df = df.sort_index()
    per_day = df.groupby(df.index.date).size()
    data = {"days": int(len(per_day)), "candles": int(len(df)),
            "short_days": {str(d): int(n) for d, n in per_day.items() if n < EXPECTED_PER_DAY}}
    closes = pd.Series(df["Close"].values, index=df.index + pd.Timedelta(minutes=5))
    candles = [{"time": t.to_pydatetime(), "open": float(r.Open), "high": float(r.High), "low": float(r.Low),
                "close": float(r.Close), "volume": float(r.Volume)} for t, r in df.iterrows()]
    starts = list(df.index)
    days = sorted(set(df.index.date))
    test_days = set(days[int(len(days) * 0.7):])  # last 30% of days, never used to judge the rules above
    rows = []
    for day in days:
        for minute in range(9 * 60 + 45, 14 * 60 + 31, 15):  # decision every 15 minutes, 9:45 to 14:30
            when = datetime.datetime.combine(day, datetime.time(minute // 60, minute % 60))
            entry, future = closes.get(when), closes.get(when + datetime.timedelta(minutes=15))
            if entry is None or future is None:
                continue
            k = bisect.bisect_left(starts, when)  # candles that ended by this time
            outlook = trading_brain.analyse(candles[:k], 0, 0, now=when)["outlook"]
            cost = graphics.charges(entry, entry, 100) / (100 * entry)  # round trip, as a fraction
            rows.append({"outlook": outlook, "move": future / entry - 1, "cost": cost,
                         "up": future > entry * (1 + cost), "down": future < entry * (1 - cost),
                         "test": day in test_days})
    return {"data": data, "rows": rows}


def summarise(rows):
    leans = [r for r in rows if r["outlook"] != "NO TRADE"]
    wins = [r["up"] if r["outlook"] == "LEAN UP" else r["down"] for r in leans]
    random = [0.5 * r["up"] + 0.5 * r["down"] for r in rows]
    net = [(r["move"] if r["outlook"] == "LEAN UP" else -r["move"]) - r["cost"] for r in leans]
    return {"windows": len(rows), "leans": len(leans),
            "rule": sum(wins) / len(wins) if wins else None,
            "random": sum(random) / len(random) if random else None,
            "avg_net": 100 * sum(net) / len(net) if net else None}


@st.cache_data(ttl=3600, show_spinner="Running backtest on past data...")
def calc(symbol):
    df = graphics.bars(symbol + ".NS")
    res = run_df(df)
    rows = res["rows"]
    return {"data": res["data"], "all": summarise(rows),
            "test": summarise([r for r in rows if r["test"]])}


def verdict(s):
    """Judged on the held-out last 30% of days only: needs 500 signals and a 5-point edge."""
    if s["leans"] < MIN_LEANS:
        return f"Not enough signals on held-out days ({s['leans']}). Need {MIN_LEANS} to judge."
    if s["rule"] >= s["random"] + EDGE:
        return "PASS on held-out days: beats random entries after charges. Not a guarantee."
    return "FAIL on held-out days: no edge over random entries after charges."


def report(symbol):
    res = calc(symbol)
    d, a, t = res["data"], res["all"], res["test"]
    lines = [f"Data: {d['days']} days, {d['candles']} candles. "
             + (f"Short days (fewer than 75 candles): {len(d['short_days'])}." if d["short_days"] else "No short days.")]
    if a["rule"] is None:
        return lines + ["No decision points could be checked for this stock."]
    pct = lambda x: "n/a" if x is None else f"{100 * x:.1f}%"
    lines += [f"All days: {a['leans']} leans out of {a['windows']} checks. "
              f"Rule hit rate {pct(a['rule'])}, random entries {pct(a['random'])}, "
              f"average after charges {a['avg_net']:+.2f}%." if a["avg_net"] is not None else
              f"All days: {a['leans']} leans out of {a['windows']} checks.",
              f"Last 30% of days (not used to set rules): {t['leans']} leans, rule {pct(t['rule'])}, "
              f"random {pct(t['random'])}.",
              "Verdict (held-out days): " + verdict(t),
              "History only. Excludes news and Nifty. Yahoo gives about 60 days, so the sample is small."]
    return lines


def data_report(symbol):
    d = calc(symbol)["data"]
    lines = [f"Data check for {symbol}: {d['days']} days, {d['candles']} candles received."]
    if d["short_days"]:
        lines.append(f"{len(d['short_days'])} day(s) have fewer than 75 candles, so results for those days may be wrong:")
        lines += [f"- {day}: {n} candles" for day, n in list(d["short_days"].items())[:10]]
    else:
        lines.append("No short days found.")
    return lines
