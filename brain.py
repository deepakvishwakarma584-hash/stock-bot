"""Turns everyday language (English, Hindi or Hinglish) into bot commands, using Gemini."""
import json, re
import extras, symbols

NUMBER = r"\d+(?:\.\d+)?"
CHAT = ("hi", "hii", "hello", "hey", "namaste", "thanks", "thank", "ok", "okay", "bye", "good", "yes", "no")


def is_command(text):
    """True if the text is already a clear command or stock name, so AI is not needed."""
    words = text.upper().replace(",", " ").split()
    if words and words[0].lower().strip("!.?") in CHAT:
        return False  # small talk, not a stock name
    if len(words) <= 1 or symbols.exact(text):
        return True
    if all(symbols.exact(p.strip()) for p in text.split(",") if p.strip()):
        return True
    cmd, args = words[0], words[1:]
    if cmd == "TOP" and args[0] in ("NEWS", "NEW"):
        cmd, args = "NEWS", args[1:]
    name = " ".join(args)
    if cmd in ("AI", "NEWS", "INTRADAY", "CHART", "COMPANY", "EXPORT", "YEAR", "HISTORY", "GROWTH", "PATTERN", "UNALERT", "SELL"):
        return len(args) <= 1 or bool(symbols.exact(name))
    if cmd in ("ADD", "REMOVE", "COMPARE"):
        return all(symbols.exact(a) for a in args)
    if cmd == "REPORT":
        return bool(args and symbols.exact(args[0]))
    if cmd == "ASK":
        return bool(args and symbols.exact(args[0]))
    if cmd in ("BUY", "BUYED", "BOUGHT", "SIZE", "ALERT", "TRACK", "SHORT"):
        return bool(re.fullmatch(rf"\S+(?: {NUMBER}){{1,4}}", name))
    if cmd in ("EXIT", "LIMIT", "TEST"):
        return len(args) == 1
    return False


def understand(text, allowed, recent=()):
    """Return (command, answer). One of them is empty. `allowed` lists the command formats."""
    prompt = ("You read messages sent to an Indian (NSE) stock bot and choose what to run. "
              "The message may be English, Hindi or Hinglish with spelling mistakes.\n"
              "Commands:\n" + allowed + "\n"
              'Reply with JSON only: {"command": "...", "answer": "..."}\n'
              "- If a command fits, put it in command using NSE symbols, and leave answer empty. "
              "For one stock's general analysis the command is just the symbol.\n"
              "- Never invent a quantity or price. If one is missing, ask for it in answer.\n"
              "- If it is a general question, answer in at most 5 short lines in the user's language. "
              "Do not give live prices or news from memory, and do not promise any price move.\n"
              f"Earlier messages, for words like 'it': {list(recent)[-3:]}\n"
              f"Message: {json.dumps(text)}")
    reply = extras.ask(prompt)
    data = json.loads(re.search(r"\{.*\}", reply, re.S).group())
    command, answer = str(data.get("command") or "").strip(), str(data.get("answer") or "").strip()
    typed = {float(n) for n in re.findall(NUMBER, text.replace(",", ""))}
    if command and any(float(n) not in typed for n in re.findall(rf"(?<![A-Za-z]){NUMBER}(?![A-Za-z])", command)):
        return "", "Please tell me the exact quantity and price."
    return command, answer
