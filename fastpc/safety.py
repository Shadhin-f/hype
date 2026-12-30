"""What the agent may not touch, and what it must ask about first.

It asks only before messages, comments and posts, before losing something for good, and before
spending money. The pet shows the question and takes a spoken yes or no; if it is not listening,
a Windows pop-up asks. Either way this program asks, not the model, so text on screen that tricks
the model cannot skip it.
"""
import ctypes
import os
import re
import time

import win32gui

from . import win
from .launch import CONFIG, Refused

_words = lambda key: re.compile(r"\b(" + "|".join(CONFIG[key]) + r")\b", re.I)
RISKY = _words("confirm_words")
BLOCKED_TITLES = _words("blocked_title_words")
BLOCKED_APPS = set(CONFIG["blocked_apps"])
MESSENGERS = set(CONFIG["enter_sends_apps"])
TALK_SITE = re.compile(r"whatsapp|messenger|telegram|discord|slack|teams|instagram|gmail|outlook|inbox", re.I)
TALK_FIELD = re.compile(r"\b(message|comment|reply|chat|compose)\b", re.I)
MAIL = re.compile(r"\b(gmail|outlook|yahoo mail|proton ?mail)\b|@\S+\.\w+ - ", re.I)  # there Enter only starts a new line
AI_CHAT = re.compile(r"chatgpt|claude|gemini|copilot|perplexity|deepseek|grok", re.I)  # not a person


PET = "FastPC Pet"


def blocked(h):
    """Why this window is off limits, or None."""
    if win.pid_of(h) == os.getpid():
        return "the agent's own window"
    if win32gui.GetWindowText(h) == PET:
        return "the pet's own window"
    exe = win.process(h)
    if exe in BLOCKED_APPS:
        return f"{exe} is on the blocked list"
    if exe == "?":
        return "its program could not be identified (it may be running as administrator)"
    if win32gui.GetClassName(h) == "#32770" and win32gui.GetWindowText(h) == "Run":
        return "the Run box can start any command"
    if BLOCKED_TITLES.search(win32gui.GetWindowText(h)):
        return "its title matches a blocked word"
    return None


def check_window(h):
    why = blocked(h)
    if why:
        raise Refused(f"window is off limits: {why}")


def ask(what, h):
    """A yes from the user, or Refused. No answer within three minutes means no."""
    app = f"{win32gui.GetWindowText(h)[:60]}" if h else ""
    was_active = win.INPUTS.active
    win.INPUTS.end()
    try:
        yes = _by_voice(f"{what}\nin {app}") if win.VOICE.is_set() else ctypes.windll.user32.MessageBoxTimeoutW(
            0, f"Hype wants to:\n\n{what}\n\nin: {app}\n\nAllow this once?",
            "Fast PC agent - your OK needed", 0x4 | 0x30 | 0x100 | 0x40000 | 0x10000, 0, 60000) == 6
    finally:
        if was_active:
            win.INPUTS.begin()
    if yes is None:
        raise Refused(f"nobody answered, so this was not done: {what}. Leave it as it is, end your turn and say that it waits for a yes")
    if not yes:
        raise Refused(f"the user said no to: {what}. Do not retry or work around it")
    if h and win32gui.IsWindow(h):
        win.bring_front(h)


def _by_voice(text):
    n, end = win.QUESTION.put(text), time.perf_counter() + 180
    try:
        while time.perf_counter() < end:
            win.INPUTS._stop_if_told()
            yes = win.QUESTION.answered(n)
            if yes is not None:
                return yes
            time.sleep(0.03)
        return None
    finally:
        win.QUESTION.close(n)


def _focused():
    from . import uia
    try:
        return uia.focused()
    except Exception:
        return None


def _is_field(f):
    return bool(f and f.kind in ("edit", "doc", "combo"))


def _draft():
    """What is written in the field in use, to show what would be sent."""
    f = _focused()
    text = " ".join((f.value or "").split()) if _is_field(f) and not f.password else ""
    return f': "{text[:160]}"' if text else ""


def _why(name, kind, h):
    """What pressing a control with this name would do that needs a yes, or None."""
    low, title, exe = name.lower().strip(), win32gui.GetWindowText(h), win.process(h)
    if low == "yes" and re.search(r"\bdelete\b", title, re.I):
        return "Delete for good"
    if low == "leave":
        return "Leave this page and lose unsaved changes"
    words = len(low.split())
    if words > (3 if kind in ("link", "item", "tab", "row", "tree") else 7) or kind in ("edit", "doc", "combo"):
        return None  # a video title or a text field, not a command
    m = RISKY.search(low)
    if not m:
        return None
    word = m[0].lower()
    if word in ("send", "post", "comment", "reply", "publish", "tweet"):
        if AI_CHAT.search(title) or (word == "reply" and not _draft()):
            return None  # talking to an AI; or only opening the reply box
        return f'Press "{name[:60]}"{_draft()}'
    if word == "delete" and exe == "explorer.exe" and "permanent" not in low:
        return None  # goes to the Recycle Bin; Windows asks "Delete File" if it would not
    return f'Press "{name[:60]}"'


def check_click(node, h, verb="Click", also=""):
    """`also`: what the eyes or Claude say is there, for apps whose buttons have no readable name."""
    why = (_why(node.name or node.aid or "", node.kind, h) if node else None) or (_why(also, "btn", h) if also else None)
    if why:
        ask(why, h)


def check_keys(names, h):
    s = set(names)
    if ("win" in s and not (s - {"win", "shift"} <= {"up", "down", "left", "right", "d", "m", "e", "i", "tab"})) \
            or s >= {"ctrl", "alt", "delete"} or s >= {"ctrl", "shift", "esc"}:
        raise Refused("that system shortcut is not allowed. Use open instead")
    if "delete" in s and "shift" in s:
        ask("Press Shift+Delete, which deletes for good", h)
    if "enter" in s:
        f = _focused()
        if _sends(f, h) or ("ctrl" in s and _is_field(f) and not AI_CHAT.search(win32gui.GetWindowText(h))):
            ask(f"Send{_draft()}", h)
        elif f and not _is_field(f):
            check_click(f, h)


def _sends(f, h):
    """Would Enter send what is written here to somebody?"""
    title, name = win32gui.GetWindowText(h), (f.name or "") if f else ""
    if AI_CHAT.search(title + name) or re.search(r"search|find|address", name, re.I):
        return False
    if (MAIL.search(title) or win.process(h) in ("outlook.exe", "olk.exe")) and not re.search(r"\bchat\b|history is", name, re.I):
        return False  # Ctrl+Enter sends a mail, and that is asked about
    return win.process(h) in MESSENGERS or (_is_field(f) and bool(TALK_FIELD.search(name) or (
        TALK_SITE.search(title) and f.kind != "combo")))


def check_text(text, h):
    if "\n" in text and _sends(_focused(), h):
        ask(f'Send: "{text[:160]}"', h)
