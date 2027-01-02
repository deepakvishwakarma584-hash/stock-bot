"""Keeps small log files (calls, practice trades, events) in your private GitHub data repo,
so they survive restarts. Uses DATA_REPO and DATA_TOKEN from Secrets. Never raises."""
import base64
import json
import os
import urllib.error
import urllib.request


def ready():
    return bool(os.environ.get("DATA_REPO") and os.environ.get("DATA_TOKEN"))


def _url(name):
    return f"https://api.github.com/repos/{os.environ['DATA_REPO']}/contents/{name}"


def _request(name, body=None):
    req = urllib.request.Request(_url(name), data=json.dumps(body).encode() if body else None,
                                 method="PUT" if body else "GET",
                                 headers={"Authorization": f"Bearer {os.environ['DATA_TOKEN']}",
                                          "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.load(r)


def pull(name):
    """Text of the file in the data repo, or None if missing or not configured."""
    if not ready():
        return None
    try:
        f = _request(name)
        return base64.b64decode(f["content"]).decode()
    except urllib.error.HTTPError as e:
        if e.code != 404:
            print("cloud pull:", e.code)
        return None
    except Exception as e:
        print("cloud pull:", type(e).__name__)
        return None


def push(name, text):
    """Saves the whole file to the data repo. Returns True on success."""
    if not ready():
        return False
    try:
        sha = None
        try:
            sha = _request(name)["sha"]
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
        body = {"message": f"update {name}", "content": base64.b64encode(text.encode()).decode()}
        if sha:
            body["sha"] = sha
        _request(name, body)
        return True
    except Exception as e:
        print("cloud push:", type(e).__name__)
        return False
