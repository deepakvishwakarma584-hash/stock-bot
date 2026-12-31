"""Turns a spoken request into a button to open and a stock to enter.
Keyword rules first. Gemini only fills in when the rules find no button.
It never places trades: it only opens pages and fills in fields."""
import json
import re

import local


def ai_pick(text, quick, ask):
    names = [label for label, _ in quick]
    prompt = ("Map this request to JSON only, with keys page and stock. page must be exactly one of "
              f"{names}, or null. stock is an NSE symbol or null. Request: {text}")
    try:
        data = json.loads(re.search(r"\{.*\}", ask(prompt), re.S)[0])
    except Exception:
        return None
    return next(((label, cmd) for label, cmd in quick if label == data.get("page")), None)


def route(text, quick, ask=None):
    """Returns (button, stock, target, stop). Any part can be None."""
    low = text.lower().strip()
    pick = None
    for label, cmd in sorted(quick, key=lambda x: len(x[0]), reverse=True):  # longest name first
        if label.lower() in low:
            pick = (label, cmd)
            break
    if pick is None and ask:
        pick = ai_pick(text, quick, ask)
    found = local.find_stocks(low.replace(",", " ").split())
    target = re.search(r"target (\d+(?:\.\d+)?)", low)
    stop = re.search(r"stop(?:[- ]loss)? (\d+(?:\.\d+)?)", low)
    return pick, (found[0] if found else None), (float(target[1]) if target else None), (float(stop[1]) if stop else None)
