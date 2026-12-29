"""Speak a question instead of typing it. Gemini turns the recording into text."""
import hashlib, os
import streamlit as st
import extras
import phone

PROMPT = ("Write down exactly what is said in this recording, in English letters (Hindi words in Hinglish). "
          "The speaker is asking a stock market bot about Indian NSE stocks. Write numbers as digits. "
          "Reply with the words only. If nothing clear is said, reply with nothing.")


def listen():
    """Show the microphone. Return the spoken words once for each new recording, else None."""
    if not os.environ.get("GEMINI_API_KEY"):
        st.caption("For voice commands add GEMINI_API_KEY, or use the mic button on your phone keyboard.")
        return None
    clip = st.audio_input("Speak your question")
    if clip is None:
        return None
    sound = clip.getvalue()
    mark = hashlib.sha1(sound).hexdigest()
    if st.session_state.get("heard") == mark:
        return None  # this recording was already handled
    st.session_state.heard = mark
    try:
        with st.spinner("Listening..."):
            text = extras.ask(PROMPT, sound).strip().strip('"').rstrip(".?!")
    except Exception as e:
        st.error(f"Could not understand the recording: {e}")
        return None
    if not text:
        st.warning("I did not hear anything clear. Please try again.")
    return text or None


def say(reply):
    """Read the start of the answer aloud."""
    text = reply.get("text", "") if isinstance(reply, dict) else str(reply)
    for mark in ("*", "#", "|", "`"):
        text = text.replace(mark, "")
    lines = [line.strip("- ") for line in text.splitlines() if line.strip() and "http" not in line]
    phone.speak(". ".join(lines[:5])[:500])
