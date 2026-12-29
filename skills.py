"""The bot's memory: phrases and spellings you teach it. Saved with your other data."""
import re
import streamlit as st
import extras, local, symbols

TEACH = (r"^teach\s+(.+?)\s*=\s*(.+)$", r"^when i say\s+(.+?)\s+(?:do|show|run)\s+(.+)$",
         r"^jab (?:main|mai) (.+?) (?:bolu|likhu|kahu) (?:to|toh) (.+?)(?: karo| dikhao)?$")


def clean(text):
    return " ".join(re.sub(r"[^a-z0-9&\- ]", " ", text.lower()).split())


def _data():
    if "data" not in st.session_state:
        st.session_state.data, st.session_state.sha = extras.load()
    return st.session_state.data


def _memory():
    return _data().setdefault("learned", {"phrases": {}, "names": {}})


def _save():
    try:
        st.session_state.sha = extras.save(_data(), st.session_state.get("sha"))
    except Exception as e:
        print("skills save:", e)


def _template(text):
    """Swap the first stock name for {s}, so one lesson works for every stock."""
    words = clean(text).split()
    known = symbols.companies()
    names = {symbols.clean(n): s for s, n in known.items()}
    for i in range(len(words)):
        for size in (4, 3, 2, 1):
            part = words[i:i + size]
            phrase = " ".join(part)
            if len(part) < size or all(w in local.SKIP for w in part):
                continue
            symbol = local.ALIASES.get(phrase) or names.get(symbols.clean(phrase))
            symbol = symbol or (phrase.upper() if size == 1 and phrase.upper() in known else None)
            if symbol:
                return " ".join(words[:i] + ["{s}"] + words[i + size:]), symbol
    return " ".join(words), None


def teach(phrase, command):
    key, symbol = _template(phrase)
    command = command.strip()
    if symbol:
        command = " ".join("{s}" if w.upper() == symbol or local.ALIASES.get(w.lower()) == symbol else w
                           for w in command.split())
    _memory()["phrases"][key] = command
    _save()
    note = "" if extras.cloud_ready() else " It is lost on restart until DATA_REPO is set up."
    return f"Learned. When you say '{phrase}', I will run '{command.replace('{s}', symbol or '')}'.{note}"


def learn_name(typed, symbol):
    """Remember a spelling, after you pick the right stock once."""
    typed = clean(typed)
    if typed and typed.upper() != symbol:
        _memory()["names"][typed] = symbol
        _save()


def apply_names(text):
    for typed, symbol in _memory()["names"].items():
        text = re.sub(rf"\b{re.escape(typed)}\b", symbol, text, flags=re.I)
    return text


def recall(text):
    """The command you taught for this sentence, or None."""
    phrases = _memory()["phrases"]
    if clean(text) in phrases:
        return phrases[clean(text)]
    key, symbol = _template(text)
    if symbol and key in phrases:
        return phrases[key].replace("{s}", symbol)
    return None


def manage(text):
    """Handle teach, means, skills and forget. Returns a reply, or None for other messages."""
    low = text.strip().lower()
    for pattern in TEACH:
        found = re.match(pattern, text.strip(), re.I)
        if found:
            return teach(found.group(1), found.group(2))
    if low.startswith("means ") and st.session_state.get("unknown"):
        return teach(st.session_state.pop("unknown"), text.strip()[6:])
    if low in ("skills", "my skills", "what have you learned"):
        memory = _memory()
        rows = [f"- '{k}' runs '{v}'" for k, v in memory["phrases"].items()]
        rows += [f"- '{k}' means {v}" for k, v in memory["names"].items()]
        return "\n".join(rows) or "I have not learned anything yet. Try: teach morning check = scan"
    if low.startswith("forget "):
        key = clean(low[7:])
        memory = _memory()
        removed = [memory["phrases"].pop(key, None), memory["phrases"].pop(_template(key)[0], None),
                   memory["names"].pop(key, None)]
        _save()
        return "Forgotten." if any(removed) else "I had not learned that."
    return None
