"""Notices what pops up by itself: dialogs of programs, and Windows notifications.

Nothing is clicked here, and nothing leaves the PC from here. Codes, passwords and money matters are dropped at once.
"""
import collections
import ctypes
import os
import re
import sqlite3
import threading
import time
from pathlib import Path
from xml.etree import ElementTree

import comtypes
import win32con
import win32gui
from PySide6.QtCore import QObject, Signal

from fastpc import safety, uia, win

PRIVATE = re.compile(r"\b(otp|one[- ]time|passcode|pass ?word|verification|verify|security code|login code|sign-?in code|2fa|pin|cvv|"
                     r"bank\w*|bkash|nagad|paypal|payoneer|wallet|transaction|debited|credited|card)\b|"
                     r"\bcode\b.{0,20}\d{4,8}|\b\d{4,8}\b.{0,20}\bcode\b", re.I)
NOT_POPUPS = {"#32768", "tooltips_class32", "SysShadow", "MSCTFIME UI", "IME", "DropDown", "ComboLBox", "Auto-Suggest Dropdown",
              "TaskListThumbnailWnd", "XamlExplorerHostIslandWindow", "Shell_InputSwitchTopLevelWindow", "Xaml_WindowedPopupClass"}
NOT_APPS = {"explorer.exe:tray", "searchhost.exe", "startmenuexperiencehost.exe", "textinputhost.exe", "snippingtool.exe",
            "parsecd.exe", "wallpaper64.exe", "nvidia overlay.exe", "powertoys.exe", "lockapp.exe"}
DATABASE = Path(os.environ["LOCALAPPDATA"]) / r"Microsoft\Windows\Notifications\wpndatabase.db"


def do_not_disturb():
    """Is the Windows switch on? If it cannot be told, no."""
    name, stamp = ctypes.c_uint64(0x0D83063EA3BF1C75), ctypes.c_ulong()
    data, size = (ctypes.c_ubyte * 4)(), ctypes.c_ulong(4)
    if ctypes.windll.ntdll.NtQueryWnfStateData(ctypes.byref(name), None, None, ctypes.byref(stamp), data, ctypes.byref(size)):
        return False
    return size.value == 4 and data[0] != 0


def full_screen():
    """A game or a presentation: not the moment for questions."""
    state = ctypes.c_int()
    ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state))
    return state.value in (3, 4)


def idle_secs():
    class Info(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint), ("tick", ctypes.c_uint)]
    i = Info(8, 0)
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(i))
    return ((ctypes.windll.kernel32.GetTickCount() - i.tick) & 0xFFFFFFFF) / 1000


def looks_like_popup(h, ours=()):
    """By its shape alone. What it says is read afterwards."""
    if win.pid_of(h) in ours or win32gui.GetClassName(h) in NOT_POPUPS or win.process(h) in NOT_APPS:
        return False
    style = win32gui.GetWindowLong(h, win32con.GWL_EXSTYLE)
    a, b, c, d = win32gui.GetWindowRect(h)
    if style & win32con.WS_EX_TRANSPARENT or c - a < 160 or d - b < 60 or safety.blocked(h):
        return False
    if win32gui.GetClassName(h) == "#32770":
        return True
    owner = win32gui.GetWindow(h, win32con.GW_OWNER)
    small = c - a <= 760 and d - b <= 560
    return small and bool((owner and win32gui.IsWindowVisible(owner)) or style & win32con.WS_EX_TOPMOST)


def read_popup(h):
    """{app, title, text, buttons} or None if it is not one to talk about."""
    nodes = uia.read_window(h)
    if any(n.password for n in nodes) or any(re.match(r"file name:?$", n.name.strip(), re.I) for n in nodes):
        return None  # a login, or the user is choosing a file
    words = [n.name.strip() for n in nodes if n.kind in ("text", "doc", "item") and n.name.strip()]
    buttons = [n.name.strip()[:40] for n in nodes if n.kind in ("btn", "link", "check") and n.name.strip()]
    text = " ".join(dict.fromkeys(words))[:700]
    title = win32gui.GetWindowText(h)[:100]
    if len((title + " " + text).split()) < 4 or not [b for b in buttons if b.lower() not in ("close", "minimize", "maximize")]:
        return None
    return dict(kind="dialog", app=win.process(h), title=title, text=text, buttons=buttons[:8])


def read_toast(app, payload):
    """A Windows notification as {app, title, text, buttons}, or None."""
    try:
        root = ElementTree.fromstring(payload.decode("utf-8", "ignore") if isinstance(payload, bytes) else payload)
    except ElementTree.ParseError:
        return None
    texts = [" ".join((t.text or "").split()) for t in root.iter("text") if (t.text or "").strip()]
    if not texts:
        return None
    return dict(kind="notification", app=app.split("!")[0].split("_")[0].split("\\")[-1], title=texts[0][:100],
                text=" ".join(texts[1:])[:700], buttons=[a.get("content", "")[:40] for a in root.iter("action") if a.get("content")][:5])


def private(n):
    return bool(PRIVATE.search(f'{n["app"]} {n["title"]} {n["text"]}'))


class Toasts:
    """New entries in Windows' own list of notifications, which it keeps on this PC. Only ever read."""

    def __init__(self, path=DATABASE):
        self.path, self.stamp = path, None
        self.last = self._ask("select coalesce(max(Id), 0) from Notification")[0][0]

    def _ask(self, question, *values):
        db = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True, timeout=0.5)
        try:
            return db.execute(question, values).fetchall()
        finally:
            db.close()

    def new(self):
        wal = Path(str(self.path) + "-wal")
        stamp = [(p.stat().st_mtime_ns, p.stat().st_size) for p in (self.path, wal) if p.exists()]
        if stamp == self.stamp:
            return []
        rows = self._ask("select n.Id, h.PrimaryId, n.Payload from Notification n join NotificationHandler h on h.RecordId = "
                         "n.HandlerId where n.Type = 'toast' and n.Id > ? order by n.Id", self.last)
        self.stamp = stamp
        if rows:
            self.last = rows[-1][0]
        return [t for _, app, payload in rows if (t := read_toast(app or "", payload or b""))]


class Notice(QObject):
    found = Signal(dict)

    def __init__(self):
        super().__init__()
        self.on = False
        self.ours = {os.getpid()}
        self.told = collections.OrderedDict()  # what was reported when, so that nothing comes twice

    def set_on(self, on):
        if on and not self.on:
            self.on = True
            threading.Thread(target=self._watch, daemon=True).start()
        self.on = on

    def report(self, n):
        key = n["app"], re.sub(r"[\d.,]+", "#", n["title"] + n["text"])  # "14.9 of 15.8 GB" is the same as "15.0 of"
        now = time.monotonic()
        if private(n) or now - self.told.get(key, -1e9) < 600:
            return False
        self.told[key] = now
        while len(self.told) > 50:
            self.told.popitem(last=False)
        self.found.emit(n)
        return True

    def _watch(self):
        comtypes.CoInitializeEx(0)
        known, waiting = set(win.top_windows(untitled=True)), {}
        try:
            toasts = Toasts()
        except Exception:
            toasts = None
        while self.on:
            time.sleep(0.4)
            try:
                here = set(win.top_windows(untitled=True))
                if win.ACTING.is_set():  # Hype's own doing
                    known, waiting = here, {}
                for h in here - known:
                    waiting[h] = (time.monotonic(), idle_secs() < 1.2)
                known = here
                for h, (at, by_user) in list(waiting.items()):
                    if h not in here:
                        del waiting[h]
                    elif time.monotonic() - at > 0.7:  # still there, so somebody may want to answer it
                        del waiting[h]
                        if looks_like_popup(h, self.ours) and not full_screen():
                            n = read_popup(h)
                            if n:
                                self.report({**n, "hwnd": h, "by_user": by_user})
                new = toasts.new() if toasts else []
                if new and not do_not_disturb() and not full_screen():
                    for n in new[-3:]:
                        self.report({**n, "hwnd": 0, "by_user": False})
            except Exception:
                continue  # a window that closed meanwhile, or a locked list
