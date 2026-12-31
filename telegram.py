"""Telegram alerts. Sends only if TELEGRAM_TOKEN and TELEGRAM_CHAT_ID are set in Secrets.
Never raises, and never prints the token."""
import json
import os
import urllib.parse
import urllib.request


def configured():
    return bool(os.environ.get("TELEGRAM_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID"))


def send(text):
    """Returns True if Telegram accepted the message, else False."""
    if not configured():
        return False
    try:
        data = urllib.parse.urlencode({"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": text[:4000]}).encode()
        url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage"
        with urllib.request.urlopen(url, data=data, timeout=10) as r:
            return bool(json.load(r).get("ok"))
    except Exception as e:
        print("telegram failed:", type(e).__name__)
        return False
