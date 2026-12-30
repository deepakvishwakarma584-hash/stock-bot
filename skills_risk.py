"""Five risk skills for the NSE bot, built from the day-trader ideas:
risk check (PASS/BLOCK), budget sizing, exit plan with 3 PM close-out,
alert-once, and entry waiting/expiry. Rule-based, untested on live data."""
import datetime

CLOSE_OUT = datetime.time(15, 0)  # flat by 3:00 PM IST
SETUP_TTL = datetime.timedelta(minutes=15)  # a lean older than this expires


def budget(capital, max_loss, entry, stop):
    """Shares so that hitting the stop loses no more than max_loss, and cost fits capital."""
    risk = abs(entry - stop)
    if risk <= 0 or entry <= 0:
        return 0
    return int(min(max_loss // risk, capital // entry))


def exit_plan(entry, stop, side):
    """side: 1 for a buy lean, -1 for a sell lean. Target is 1R (same distance as the stop)."""
    risk = abs(entry - stop)
    return {"stop": round(stop, 2), "target_1r": round(entry + side * risk, 2),
            "close_out": CLOSE_OUT.strftime("%H:%M")}


def risk_check(result, capital=20000, max_loss=500, now=None):
    """PASS or BLOCK for a brain result. Leans with no room, no stop or after close-out are blocked."""
    if not result["outlook"].startswith("LEAN"):
        return "PASS", "No trade to check"
    now = now or datetime.datetime.now()
    if now.time() >= CLOSE_OUT:
        return "BLOCK", "After 3:00 PM close-out, no new trades"
    if "stop" not in result or "entry" not in result:
        return "BLOCK", "No stop-loss, so the risk is unknown"
    qty = budget(capital, max_loss, result["entry"], result["stop"])
    if qty < 1:
        return "BLOCK", "Stop is too far for your max loss or capital"
    return "PASS", f"Within max loss Rs {max_loss} for {qty} shares"


def alert_once(seen, key):
    """True only the first time key is seen. Use with session state, so a level rings once."""
    if key in seen:
        return False
    seen.add(key)
    return True


def setup_state(store, symbol, outlook, now):
    """WAITING, TRIGGERED or EXPIRED for a lean. store is a dict kept in session state."""
    if not outlook.startswith("LEAN"):
        store.pop(symbol, None)
        return "WAITING"
    first = store.setdefault(symbol, {}).setdefault("since", now)
    if now - first > SETUP_TTL:
        store.pop(symbol, None)
        return "EXPIRED"
    return "TRIGGERED"
