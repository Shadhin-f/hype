"""Opens apps and websites. Used by the PC tools, and by the pet for instant commands."""
import json
import os
import re
import subprocess
import threading
import time
import urllib.request
import winreg
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote_plus

CONFIG = json.loads((Path(__file__).parent.parent / "config.json").read_text("utf-8"))


class Refused(Exception):
    pass


BROWSERS = {"brave": "brave.exe", "chrome": "chrome.exe", "google chrome": "chrome.exe", "edge": "msedge.exe",
            "microsoft edge": "msedge.exe", "firefox": "firefox.exe", "opera": "opera.exe"}
SITES = {  # name: (address, search address)
    "youtube": ("https://www.youtube.com", "https://www.youtube.com/results?search_query="),
    "google": ("https://www.google.com", "https://www.google.com/search?q="),
    "gmail": ("https://mail.google.com", "https://mail.google.com/mail/u/0/#search/"),
    "github": ("https://github.com", "https://github.com/search?q="),
    "reddit": ("https://www.reddit.com", "https://www.reddit.com/search/?q="),
    "wikipedia": ("https://www.wikipedia.org", "https://en.wikipedia.org/w/index.php?search="),
    "amazon": ("https://www.amazon.com", "https://www.amazon.com/s?k="),
    "facebook": ("https://www.facebook.com", None), "instagram": ("https://www.instagram.com", None),
    "whatsapp web": ("https://web.whatsapp.com", None), "netflix": ("https://www.netflix.com", None),
    "twitter": ("https://x.com", None), "chatgpt": ("https://chatgpt.com", None),
    "claude": ("https://claude.ai", None), "google maps": ("https://maps.google.com", None)}


def browser_path(name):
    exe = BROWSERS.get(name.lower().removesuffix(" browser").strip())
    if not exe:
        return None
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            return winreg.QueryValue(root, rf"Software\Microsoft\Windows\CurrentVersion\App Paths\{exe}").strip('"')
        except OSError:
            pass
    return None


def open_url(url, browser=None):
    if not re.match(r"https?://[^\s\"]+$", url):
        raise ValueError("only http and https addresses can be opened")
    if browser:
        path = browser_path(browser)
        if not path:
            raise ValueError(f"{browser} is not installed")
        subprocess.Popen([path, url], creationflags=subprocess.DETACHED_PROCESS)
    else:
        os.startfile(url)


def apps():
    import win32com.client
    return [(a.Name, a.Path) for a in
            win32com.client.Dispatch("Shell.Application").NameSpace("shell:AppsFolder").Items()]


_known = [0.0, []]
NICKNAMES = {"mspaint": "paint", "calc": "calculator", "chrome": "google chrome", "edge": "microsoft edge",
             "msedge": "microsoft edge", "winword": "word", "explorer": "file explorer", "files": "file explorer",
             "vs code": "visual studio code", "vscode": "visual studio code", "code": "visual studio code"}


def know_apps():
    """Reading the list of installed apps takes most of a second, so it is done ahead of time."""
    import pythoncom
    pythoncom.CoInitialize()
    try:
        _known[:] = time.monotonic(), apps()
    except Exception:
        pass
    finally:
        pythoncom.CoUninitialize()


def find_app(name, exact=False):
    """(name, id) of an installed app, or None. Raises Refused for blocked ones."""
    if not _known[1]:
        _known[:] = time.monotonic(), apps()
    elif time.monotonic() - _known[0] > 300:  # what is known will do; look for new ones meanwhile
        _known[0] = time.monotonic()
        threading.Thread(target=know_apps, daemon=True).start()
    n, found = name.lower().strip().removesuffix(".exe"), _known[1]
    n = NICKNAMES.get(n, n)
    tests = [lambda a: a == n] + ([] if exact else [lambda a: a.startswith(n), lambda a: n in a])
    hit = next((a for t in tests for a in found if t(a[0].lower())), None)
    if hit:
        low = " ".join(hit).lower()
        if any(b in low for b in ("powershell", "command prompt", "cmd.exe", "terminal", "registry", "regedit",
                                  "git bash", "git cmd")) \
                or any(b.removesuffix(".exe") in low for b in CONFIG["blocked_apps"] if len(b) > 9):
            raise Refused(f"{hit[0]} is on the blocked list")
    return hit


def start_app(hit):
    os.startfile("shell:AppsFolder\\" + hit[1])


def first_video(query):
    """Address of the top YouTube result, or the results page if that cannot be read."""
    page = SITES["youtube"][1] + quote_plus(query)
    try:
        req = urllib.request.Request(page, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "en"})
        found = re.search(r'"videoRenderer":\{"videoId":"([\w-]{11})"', urllib.request.urlopen(req, timeout=4)
                          .read().decode("utf-8", "replace"))
        return "https://www.youtube.com/watch?v=" + found[1] if found else page
    except OSError:
        return page


# ---------------------------------------------------------------- instant commands, no model needed
@dataclass
class Quick:
    label: str
    steps: str = ""          # for the PC tools
    call: object = None      # or a function to run
    context: dict | None = None  # what "search ..." refers to from now on
    complete: bool = True    # False: more words may follow, so wait for the end of the sentence
    anytime: bool = False    # safe to do while another task is running


_BR = "|".join(sorted(BROWSERS, key=len, reverse=True))
_ON = rf"(?:\s+(?:on|in|with|using)\s+(?:the\s+|my\s+)?(?P<browser>{_BR})(?:\s+browser)?)?"
_LEAD = re.compile(r"^(?:(?:and|then|now|also|please|hype|okay|ok|so|just|can you|could you|will you|i want you to)[\s,]+)*", re.I)
_OPEN = re.compile(rf"^(?:open|launch|start|go to)\s+(?:up\s+)?(?:the\s+|my\s+)?(?P<what>.+?){_ON}$", re.I)
_FIND = re.compile(rf"^(?:search|look up|find)\s+(?:for\s+)?(?P<q>.+?)"
                   rf"(?:\s+(?:on|in)\s+(?P<site>{'|'.join(SITES)}))?{_ON}$", re.I)
_PLAY = re.compile(rf"^play\s+(?:(?:the|a)\s+)?(?:(?:song|music|video)\s+)?(?:called\s+)?(?P<q>.+?)"
                   rf"(?:\s+(?:on|in|from)\s+youtube)?{_ON}$", re.I)
_VAGUE = re.compile(r"^(a|an|the|some|any|something|anything|it|that|this|my|one|for|on|in|youtube|google|song|songs|"
                    r"music|video|videos|next|previous|again)\b", re.I)
# Not a web search, whatever site was open last.
_ELSEWHERE = re.compile(r"\b(e-?mails?|inbox|gmail|drive|folders?|files?|this (?:page|site|video)|my (?:pc|computer|desktop|documents|downloads))\b", re.I)
_THIS = r"(?:\s+(?:the|this|that|my|current))?"
_SONG = r"(?:song|track|video|music|one|it)"
_KEYS = [(re.compile(f"^(?:{p})$", re.I), label, steps, anytime) for p, label, steps, anytime in [
    # sound and playback
    (r"(?:turn\s+)?(?:the\s+)?volume\s+up|(?:turn|raise|increase)(?:\s+up)?\s+the\s+volume(?:\s+up)?|(?:turn\s+it\s+up|louder)", "Volume up", "key volumeup 5", 1),
    (r"(?:turn\s+)?(?:the\s+)?volume\s+down|(?:turn\s+down|lower|decrease|reduce)\s+the\s+volume|turn\s+the\s+volume\s+down|(?:turn\s+it\s+down|quieter)", "Volume down", "key volumedown 5", 1),
    (rf"(?:un)?mute(?:{_THIS}\s+(?:sound|volume|pc|it))?|mute\s+it", "Mute on or off", "key volumemute", 1),
    (rf"(?:pause|resume|continue)(?:{_THIS}\s+{_SONG}|\s+it)?|play(?:\s+it)?|stop{_THIS}\s+(?:song|music|video)", "Play or pause", "key playpause", 1),
    (rf"(?:play\s+|skip\s+to\s+)?(?:the\s+)?next\s+{_SONG}|skip(?:{_THIS}\s+{_SONG})?", "Next track", "key nexttrack", 1),
    (rf"(?:play\s+)?(?:the\s+)?previous\s+{_SONG}", "Previous track", "key prevtrack", 1),
    # browser
    (r"(?:open\s+)?(?:a\s+)?new\s+tab", "New tab", 'click "New Tab" btn || key ctrl+t', 0),
    (rf"close{_THIS}\s+tab", "Closing the tab", "tab close", 0),
    (r"(?:reopen|restore)\s+(?:the\s+|that\s+)?(?:last\s+|closed\s+)*tab", "Reopening the tab", "key ctrl+shift+t", 0),
    (r"(?:go\s+to\s+)?(?:the\s+)?next\s+tab|switch\s+tabs?", "Next tab", "tab next", 0),
    (r"(?:go\s+to\s+)?(?:the\s+)?previous\s+tab", "Previous tab", "tab previous", 0),
    (r"(?:go\s+)?back", "Back", 'click "Back" btn || key alt+left', 0),
    (r"(?:go\s+)?forward", "Forward", 'click "Forward" btn || key alt+right', 0),
    (rf"(?:refresh|reload)(?:{_THIS}\s+page|\s+it)?", "Refreshing", 'click "Reload" btn || key f5', 0),
    (r"zoom\s+in", "Zoom in", "key ctrl+=", 0), (r"zoom\s+out", "Zoom out", "key ctrl+-", 0),
    (r"(?:go\s+|make\s+it\s+|exit\s+)?full\s?screen", "Full screen", "fullscreen", 0),
    # any window
    (r"(?:scroll|page)\s+down(?:\s+a\s+(?:bit|little))?", "Scrolling down", "scroll down 6", 0),
    (r"(?:scroll|page)\s+up(?:\s+a\s+(?:bit|little))?", "Scrolling up", "scroll up 6", 0),
    (r"(?:scroll|go)\s+to\s+the\s+top", "To the top", "key ctrl+home", 0),
    (r"(?:scroll|go)\s+to\s+the\s+(?:bottom|end)", "To the bottom", "key ctrl+end", 0),
    (rf"minimi[sz]e(?:{_THIS}\s+window|\s+it)?", "Minimising", "window min", 0),
    (rf"maximi[sz]e(?:{_THIS}\s+window|\s+it)?", "Maximising", "window max", 0),
    (rf"close{_THIS}\s+(?:window|app|program)", "Closing the window", "window close", 0),
    (r"copy(?:\s+(?:it|that|this))?", "Copy", "key ctrl+c", 0), (r"paste(?:\s+(?:it|that|this))?", "Paste", "key ctrl+v", 0),
    (r"undo(?:\s+(?:it|that|this))?", "Undo", "key ctrl+z", 0), (r"redo(?:\s+(?:it|that|this))?", "Redo", "key ctrl+y", 0),
    (r"select\s+(?:all|everything)", "Select all", "key ctrl+a", 0), (r"save(?:\s+(?:it|that|this))?", "Save", "key ctrl+s", 0),
    (r"(?:press|hit)\s+enter", "Enter", "key enter", 0), (r"(?:press|hit)\s+escape", "Escape", "key esc", 0),
    (r"(?:press|hit)\s+(?:the\s+)?space(?:\s?bar)?", "Space", "key space", 0)]]
_LEVEL = re.compile(r"^(?:set\s+|turn\s+)?(?:the\s+)?volume\s+(?:to\s+|at\s+)?(\d{1,3})\s*(?:%|percent)?$", re.I)
_SWITCH = re.compile(r"^(?:switch|change|go)\s+(?:back\s+)?to\s+(?:the\s+|my\s+)?(.+?)(?:\s+window)?$", re.I)
_CLOSE = re.compile(r"^(?:close|quit|exit)\s+(?:the\s+|my\s+)?(.+?)(?:\s+(?:window|app))?$", re.I)
_CLICK = re.compile(r"^(?:click|press|tap)\s+(?:on\s+)?(?:the\s+)?(.+?)(?:\s+(?:button|link|tab|icon))?$", re.I)
_TYPE = re.compile(r"^type\s+(?:in\s+)?(.+)$", re.I)
_MORE = re.compile(r"\b(?:in|into|on|to)\s+(?:the|my|a|this|that)\b|\band\s+(?:then\s+)?(?:post|send|press|hit|click|submit|search|save|enter)\b", re.I)
_quote = lambda x: '"' + x.replace("\\", "").replace('"', "") + '"'


def quick(text, context=None, windows=()):
    """Recognise a clear command that needs no thinking. Returns a Quick, or None for Claude.

    `context` is what the last command opened, so "search lofi beats" right after opening
    YouTube searches YouTube. `windows` are the open windows' (program, title) pairs.
    """
    s = _LEAD.sub("", " ".join(text.split()).strip(" .,!?"))
    s = re.sub(r"[\s,]+(?:please|for me|now)$", "", s, flags=re.I)
    context = context or {}
    usual = context.get("usual") or ""  # the browser the user normally wants
    usual = usual if usual and browser_path(usual) else ""
    for pattern, label, steps, anytime in _KEYS:
        if pattern.match(s):
            return Quick(label, steps, anytime=bool(anytime))
    m = _LEVEL.match(s)
    if m and int(m[1]) <= 100:
        ups = round(int(m[1]) / 2)
        return Quick(f"Volume {ups * 2}%", "key volumedown 50" + (f"\nkey volumeup {ups}" if ups else ""), anytime=True)
    m = _OPEN.match(s)
    if m:
        what = m["what"].lower().strip(" .,").removesuffix(" website")
        browser = (m["browser"] or "").lower()
        site = SITES.get(what, (None,))[0]
        if not site and re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)*\.(com|org|net|io|dev|ai|co|edu|gov|bd|uk)", what):
            site = "https://" + what
        if browser and not browser_path(browser):
            return None
        if site:
            return Quick(f"Opening {m['what']}" + (f" in {m['browser']}" if browser else ""),
                         call=lambda: open_url(site, browser or usual or None), context={"site": what, "browser": browser})
        if browser:
            return None
        hit = find_app(what, exact=True)
        if hit:
            return Quick(f"Opening {hit[0]}", call=lambda: start_app(hit),
                         context={"browser": what} if what in BROWSERS else {})
        return None
    m = _FIND.match(s)
    if m and not _VAGUE.match(m["q"]) and (m["site"] or not _ELSEWHERE.search(m["q"])):
        browser = (m["browser"] or context.get("browser") or "").lower()
        site = (m["site"] or context.get("site") or ("google" if browser else "")).lower()
        base = SITES.get(site, (None, None))[1]
        if base and (not browser or browser_path(browser)):
            return Quick(f"Searching {site.capitalize()} for {m['q']}",
                         call=lambda: open_url(base + quote_plus(m["q"]), browser or usual or None),
                         context={"site": site, "browser": browser}, complete=False)
        return None
    m = _PLAY.match(s)
    if m and not _VAGUE.match(m["q"]) and not re.search(r"\b(on|in|with|from)\s+\w+$", m["q"], re.I):
        browser = (m["browser"] or context.get("browser") or "").lower()
        return Quick(f"Playing {m['q']}", call=lambda: open_url(first_video(m["q"]), browser or usual or None),
                     context={"site": "youtube", "browser": browser}, complete=False)
    m = _TYPE.match(s)
    if m and not _MORE.search(m[1]):  # "type hello in the search box and press enter" is for Claude
        return Quick("Typing", "type " + _quote(m[1]), complete=False)
    for pattern, step, label in ((_SWITCH, "focus", "Switching to"), (_CLOSE, "close", "Closing")):
        m = pattern.match(s)
        if m:
            want = m[1].lower()
            hits = [w for w in windows if want == w[0] or (len(want) > 3 and want in w[1].lower())]
            return Quick(f"{label} {m[1]}", f"{step} {_quote(m[1])}") if len(hits) == 1 else None
    m = _CLICK.match(s)
    if m and len(m[1].split()) <= 5 and not _VAGUE.match(m[1]):
        return Quick(f"Clicking {m[1]}", "click " + _quote(m[1]), complete=False)
    return None
