"""Reads windows as a short text list through Windows UI Automation, in bulk."""
import sys

sys.coinit_flags = 0  # multithreaded COM, so elements can be used from helper threads
import comtypes
import comtypes.client
import win32gui

from . import win

comtypes.client.GetModule("UIAutomationCore.dll")
from comtypes.gen import UIAutomationClient as U  # noqa: E402

TYPES = {50000: "btn", 50002: "check", 50003: "combo", 50004: "edit", 50005: "link",
         50007: "item", 50011: "menu", 50013: "radio", 50015: "slider", 50016: "spin",
         50019: "tab", 50020: "text", 50024: "tree", 50029: "row", 50030: "doc", 50031: "btn"}
P = dict(rid=30000, box=30001, type=30003, name=30005, focus=30008, enabled=30010, aid=30011, fw=30024,
         password=30019, off=30022, value=30045, readonly=30046, expand=30070, selected=30079,
         toggle=30086)
PATTERNS = dict(invoke=(10000, U.IUIAutomationInvokePattern),
                value=(10002, U.IUIAutomationValuePattern),
                expand=(10005, U.IUIAutomationExpandCollapsePattern),
                select=(10010, U.IUIAutomationSelectionItemPattern),
                toggle=(10015, U.IUIAutomationTogglePattern),
                scrollitem=(10017, U.IUIAutomationScrollItemPattern))

_auto = comtypes.client.CreateObject("{e22ad333-b25f-460c-83d0-0581107395c9}",
                                     interface=U.IUIAutomation2)
_auto.ConnectionTimeout = 2000
_auto.TransactionTimeout = 4000
_cache = _auto.CreateCacheRequest()
for _p in P.values():
    _cache.AddProperty(_p)
FRAME = {"Minimize", "Maximize", "Restore", "SystemMenuBar", "Minimize-Restore", "Maximize-Restore"}
_want = None
for _t in TYPES:
    _c = _auto.CreatePropertyCondition(P["type"], _t)
    _want = _c if _want is None else _auto.CreateOrCondition(_want, _c)
_want = _auto.CreateAndCondition(_want, _auto.CreatePropertyCondition(P["off"], False))


def _short(s, n):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[:n - 1] + "…"


class Node:
    """One control. `el` is live; the other fields are as last read."""

    def __init__(self, el):
        self.el = el
        self.read(el)

    def read(self, el):
        g = el.GetCachedPropertyValue
        self.kind = TYPES.get(g(P["type"]), "?")
        self.name = str(g(P["name"]) or "")
        self.aid = str(g(P["aid"]) or "")
        self.legacy = g(P["fw"]) in ("Win32", "WinForm")
        self.password = bool(g(P["password"]))
        self.enabled = bool(g(P["enabled"]))
        self.focus = bool(g(P["focus"]))
        r = el.CachedBoundingRectangle
        self.box = (r.left, r.top, r.right, r.bottom)
        # A missing pattern reads as the default value, so only trust these per control type.
        self.value = "" if self.password else str(g(P["value"]) or "")
        self.readonly = bool(g(P["readonly"]))
        self.selected = bool(g(P["selected"]))
        self.toggle = g(P["toggle"])
        rid = g(P["rid"])
        self.rid = tuple(rid) if rid else None

    def refresh(self):
        """Re-read from the app. Raises if the control no longer exists."""
        self.read(self.el.BuildUpdatedCache(_cache))
        return self

    def center(self):
        a, b, c, d = self.box
        return (a + c) // 2, (b + d) // 2

    def pattern(self, name):
        pid, iface = PATTERNS[name]
        try:
            p = self.el.GetCurrentPattern(pid)
            return p.QueryInterface(iface) if p else None
        except Exception:
            return None

    def line(self):
        if self.kind == "text":
            return f'"{_short(self.name, 90)}"'
        s = f'{self.kind} "{_short(self.name or self.aid, 60)}"'
        if self.password:
            s += " (password)"
        elif self.kind in ("edit", "doc", "combo", "spin", "slider") and self.value:
            s += f' ="{_short(self.value, 80)}"'
        if self.kind == "check":
            s += {1: " [x]", 2: " [-]"}.get(self.toggle, " [ ]")
        elif self.kind in ("radio", "tab", "item", "tree", "row") and self.selected:
            s += " *"
        if not self.enabled:
            s += " (off)"
        if self.focus and self.kind in ("edit", "doc", "combo"):
            s += " <focus>"
        return s


def roots(h):
    """The window plus its open menus, drop-downs and dialogs."""
    out, pid = [h], win.pid_of(h)
    for o in win.top_windows(untitled=True):
        if o == h:
            break  # only what sits in front of it
        if win.pid_of(o) == pid and (win32gui.GetWindow(o, 4) == h
                                     or win32gui.GetClassName(o) == "#32768"):
            out.append(o)
    return out


def read_window(h):
    nodes, seen = [], set()
    for r in roots(h):
        try:
            found = _auto.ElementFromHandle(r).FindAllBuildCache(4, _want, _cache)
        except comtypes.COMError:
            continue
        for i in range(found.Length):
            try:
                n = Node(found.GetElement(i))
            except comtypes.COMError:
                continue
            if n.box[2] - n.box[0] < 2 or n.box[3] - n.box[1] < 2 or n.rid in seen:
                continue
            if n.aid in FRAME or (n.kind == "menu" and n.name == "System"):
                continue
            if not (n.name.strip() or n.aid or n.kind in ("edit", "doc")):
                continue
            if n.rid:
                seen.add(n.rid)
            nodes.append(n)
    # Labels that only repeat a control's own name cost tokens and add nothing.
    names = {n.name for n in nodes if n.kind != "text"}
    out, last = [], None
    for n in nodes:
        if n.kind == "text" and (not n.name.strip() or n.name in names or n.name == last):
            continue
        if n.kind == "text":
            last = n.name
        out.append(n)
    return out


def words(h, limit=20000):
    """All text of the page or document in a window, also what is scrolled out of sight."""
    best = ""
    for kind in (50030, 50004):  # a page or document, else a big text field
        try:
            found = _auto.ElementFromHandle(h).FindAll(4, _auto.CreatePropertyCondition(P["type"], kind))
        except comtypes.COMError:
            continue
        for i in range(min(found.Length, 12)):
            try:
                el = found.GetElement(i)
                p = None if el.CurrentIsPassword else el.GetCurrentPattern(10014)
                text = p.QueryInterface(U.IUIAutomationTextPattern).DocumentRange.GetText(limit) if p else ""
            except comtypes.COMError:
                continue
            best = max(best, " ".join(text.split(" ")).strip(), key=len)
        if len(best) > 80:
            return best
    lines = [n.value if n.kind in ("edit", "doc") and n.value else n.name for n in read_window(h) if n.name or n.value]
    return max(best, "\n".join(dict.fromkeys(lines))[:limit], key=len)


def at_point(x, y):
    pt = U.tagPOINT(x, y)
    return Node(_auto.ElementFromPointBuildCache(pt, _cache))


def focused():
    try:
        return Node(_auto.GetFocusedElementBuildCache(_cache))
    except comtypes.COMError:
        return None
