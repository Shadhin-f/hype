"""The three tools: look (text list), act (checked batch), see (picture)."""
import io
import json
import os
import re
import shlex
import threading
import time
import zipfile
from pathlib import Path

import comtypes
import win32api
import win32com.client
import win32gui
from PIL import Image, ImageChops

from . import files, launch, safety, uia, win
from .launch import Refused
from .side import Side
from .win import INPUTS, Again, Spoiled, Stopped

MAX_ITEMS = 120
PLACES = Path.home() / ".fastpc" / "places.json"  # where described things were found before
SHOT = Path.home() / ".fastpc" / "shot.json"  # where the picture sent with a request was taken


CHECKS = ("expect", "gone")
ASIDE = ("read", "draft", "ready", "pc", "clipboard")  # nothing on the screen moves because of these
EDITING = re.compile(r'key\s+"?(?:ctrl\+a|ctrl\+end|ctrl\+home|home|end|backspace|delete)"?(?:\s+\d+)?$', re.I)  # stays within the text field
NAMED = re.compile(r'(?:set|pick|click|slide)\s+(?:\d+(?=\s|$)|"[^"]+")(?!\s*,)', re.I)  # by name or number, not by place


class StepError(Exception):
    pass


class Agent:
    REST = 0.045  # seconds between two different kinds of quick steps. 0.03 was enough on a drawing site, 0 lost steps

    def __init__(self):
        self.ids = {}      # runtime id -> our number, stable between looks
        self.nodes = {}    # our number -> Node
        self.shown = {}    # window -> {number: line} as the model last saw it
        self.hwnd = None   # window being worked on
        self.spots = []    # (x, y, description) from the last picture
        self.eyes = None   # describes pictures, if set
        self.shot = None   # (left, top, scale, hwnd) of the last picture
        self.shot_at = 0.0
        self.born = time.time() - 60
        self.next = ""       # the kind of step that follows
        self.patient = True  # False: there is another way, so do not wait long for a name
        self.typed_at = None  # the last field clicked, to go back to
        self.note = ""       # what a step wants to tell
        self.view = None     # the picture that goes with the result of an act
        self.unsettled = False  # the last step, if the screen was not waited for after it
        self.loose = False   # the last step was not waited for, because the next one can tell by itself when it may go on
        self.did = 0         # how many steps have changed something
        self.scan = (None, -1, "")  # (window, self.did, title) of the last read, if the screen was calm by then
        self.places = None   # remembered places
        self.coming = []   # things described with ~ that the planned steps still need
        self.side = Side()   # reads and writes beside the work
        self.found = {}    # description -> (x, y, what is there, window, how that spot looked)

    # ------------------------------------------------------------ look
    def find_window(self, title):
        t = title.lower()
        hits = [h for h in win.top_windows() if t in win32gui.GetWindowText(h).lower()
                or t == win.process(h).removesuffix(".exe")]
        if not hits:
            raise StepError(f'no open window matches "{title}". Open: {self.window_list()}')
        return hits[0]

    def window_list(self):
        return "; ".join(f'"{win32gui.GetWindowText(h)[:60]}" ({self.state(h)})' for h in win.top_windows()[:14]
                         if not safety.blocked(h) and not self.passer_by(h)) or "none"

    @staticmethod
    def state(h):
        """Which screen it is on, or that it is minimised."""
        if win32gui.IsIconic(h):
            return "minimised"
        a, b, c, d = win.rect(h)
        screens = sorted((m[2] for m in win32api.EnumDisplayMonitors()), key=lambda r: r != (0, 0, r[2], r[3]))
        share = lambda r: max(0, min(c, r[2]) - max(a, r[0])) * max(0, min(d, r[3]) - max(b, r[1]))
        return f"screen {1 + max(range(len(screens)), key=lambda i: share(screens[i]))}"

    def passer_by(self, h):
        """A small always-on-top window of another program, such as a notification: not ours to touch."""
        if not h or h == self.hwnd or (self.hwnd and win.pid_of(h) == win.pid_of(self.hwnd)):
            return False
        a, b, c, d = win.rect(h)
        big = win.user32.GetSystemMetrics(0) * win.user32.GetSystemMetrics(1)
        return bool(win32gui.GetWindowLong(h, -20) & 0x8) and (c - a) * (d - b) < big * 0.25

    def current(self):
        """The window being worked in, whatever the user has in front meanwhile. To begin with:
        the frontmost one the agent is allowed to use."""
        if self.hwnd and win32gui.IsWindow(self.hwnd) and win32gui.IsWindowVisible(self.hwnd) \
                and not win32gui.IsIconic(self.hwnd):
            return self.hwnd
        fg = win.foreground()
        if fg and win32gui.GetWindowText(fg) and not safety.blocked(fg) and not self.passer_by(fg):
            return fg
        for h in win.top_windows():
            if not safety.blocked(h) and not win32gui.IsIconic(h) and not self.passer_by(h):
                return h
        raise StepError("no usable window is open. Use: open \"app name\"")

    def glance(self):
        """What is on screen, by name only: sent along with a request, so Claude need not look first."""
        h = self.current()
        safety.check_window(h)
        self.hwnd = h
        lines = list(dict.fromkeys(self._scan(h).values()))
        return "\n".join([f'win "{win32gui.GetWindowText(h)[:80]}" ({self.state(h)})'] + [s[:110] for s in lines[:70]]
                         + ([f"… {len(lines) - 70} more"] if len(lines) > 70 else []))

    def snapshot(self, quiet=False):
        """(names on screen, jpeg or None) for the window in front, without touching anything."""
        self.hwnd = None  # what the user has in front counts now
        h = self.current()
        safety.check_window(h)
        shot, job = [], None
        if h == win.foreground():
            def take():
                try:
                    shot.append(self._picture(h, win.rect(h))[0])
                except (Refused, OSError):
                    pass
            job = threading.Thread(target=take, daemon=True)  # beside reading the names, which mostly is waiting for the program
            job.start()
        try:
            text = "" if quiet else self.glance() + "\nOther windows: " + self.window_list()
        finally:
            job and job.join()
        if not shot or h != win.foreground():
            return text, None  # something private is in front
        data = shot[0]
        if not quiet:  # quiet: Claude keeps working from its own picture
            SHOT.write_text(json.dumps([self.shot_at, *self.shot]))
        return text, data

    def _scan(self, h):
        lines = {}
        self.last_scan = uia.read_window(h)
        self.scan = (h, -1 if self.unsettled or self.loose else self.did, win32gui.GetWindowText(h))
        for n in self.last_scan:
            i = self.ids.setdefault(n.rid or (h, n.kind, n.name, n.box), len(self.ids) + 1)
            self.nodes[i] = n
            lines[i] = n.line()
        return lines

    def look(self, window=None, find=None, full=False):
        h = self.find_window(window) if window else self.current()
        safety.check_window(h)
        if win32gui.IsIconic(h):
            win32gui.ShowWindow(h, 9)
            win.settle(h, 1.0)
        self.hwnd = h
        lines = self._scan(h)
        head = f'win "{win32gui.GetWindowText(h)[:80]}"'
        if find:
            f = find.lower()
            hits = [f"{i} {s}" for i, s in lines.items() if f in s.lower()]
            return "\n".join([f'{head} matching "{find}": {len(hits)}'] + hits[:MAX_ITEMS])
        old = self.shown.get(h)
        self.shown[h] = lines
        if old is not None and not full:
            diff = [f"+{i} {s}" for i, s in lines.items() if i not in old]
            diff += [f"~{i} {s}" for i, s in lines.items() if i in old and old[i] != s]
            gone = [str(i) for i in old if i not in lines]
            if len(diff) < max(8, len(lines) * 0.6):
                if gone:
                    diff.append("gone " + " ".join(gone[:40]) + (" …" if len(gone) > 40 else ""))
                return "\n".join([head + (" changes:" if diff else " no change")] + diff)
        body = [f"{i} {s}" for i, s in lines.items()]
        if len(body) > MAX_ITEMS:
            body = body[:MAX_ITEMS] + [f"… {len(lines) - MAX_ITEMS} more, use look with find"]
        if len([s for s in lines.values() if not s.startswith('"')]) < 3:
            body.append("(few readable controls here: use see)")
        return "\n".join([head] + body)

    # ------------------------------------------------------------ see
    def see(self, window=None, id=None, goal="", places=False):
        """(jpeg, note) or, if places are wanted and there are eyes for it, (None, their list)."""
        data, note = self.capture(window, id)
        self.spots = []
        if self.eyes and places:
            text, self.spots = self.eyes.describe(data, goal)
            return None, f"{note}\n{text}"
        return data, note

    def capture(self, window=None, id=None):
        h = self.find_window(window) if window else self.current()
        safety.check_window(h)
        if not win.bring_front(h):
            raise StepError("could not bring the window to the front")
        self.hwnd = h
        win.settle(h, 0.6)
        box = win.rect(h)
        if id is not None:
            a, b, c, d = self.node(id).refresh().box
            box = (max(a - 20, box[0]), max(b - 20, box[1]), min(c + 20, box[2]), min(d + 20, box[3]))
        return self._picture(h, box)

    def _picture(self, h, box):
        for o in win.top_windows(untitled=True):  # nothing private may sit on top
            if o == h:
                break
            if win32gui.GetWindowText(o) == safety.PET:
                continue  # it hides itself from pictures
            r = win.rect(o)
            if safety.blocked(o) and r[0] < box[2] and r[2] > box[0] and r[1] < box[3] and r[3] > box[1]:
                raise Refused("a blocked window covers this one")
        img = win.grab(box)
        scale = max(img.width / 1280, img.height / 800, 1.0)
        if scale > 1:
            img = img.resize((round(img.width / scale), round(img.height / scale)), Image.BICUBIC, reducing_gap=1.5)
        self.shot, self.shot_at = (box[0], box[1], scale, h), time.time()
        buf = io.BytesIO()
        img.convert("RGB").save(buf, "JPEG", quality=75)
        return buf.getvalue(), f"{img.width}x{img.height}. To click in it: click @x,y"

    # ------------------------------------------------------------ act
    def node(self, ref, kind=""):
        """A control by its number, or by its name in the current window."""
        if str(ref).isdigit():
            if int(ref) not in self.nodes:
                raise StepError(f"no control {ref}. Use look first")
            return self.nodes[int(ref)]
        want = " ".join(str(ref).lower().split())
        cut_off = want.endswith(("…", "...")) or len(want) > 60  # a long name, as shown shortened in a list
        want = want.rstrip("….").strip()[:60 if cut_off else None]
        fits = lambda n: n.kind != "text" and (not kind or n.kind == kind)
        name = lambda n: " ".join(n.name.lower().split())
        same = [n for n in getattr(self, "last_scan", []) if fits(n) and name(n) == want]
        if len(same) == 1:  # known from the last read; live() still checks it
            try:
                return same[0].refresh()
            except comtypes.COMError:
                pass
        end = time.perf_counter() + (1.5 if self.patient else 0.15)
        while True:
            if INPUTS.check():
                end = time.perf_counter() + 1.5
            self._scan(self.hwnd or self.current())
            now = [n for n in self.last_scan if fits(n)]
            hits = [n for n in now if name(n) == want] or [n for n in now if name(n).startswith(want)] or \
                   [n for n in now if want in name(n)]
            if len(hits) > 1 and self.next in ("type", "set"):  # a field, not the button beside it
                hits = [n for n in hits if n.kind in ("edit", "combo", "doc")] or hits
            if len(hits) > 1:  # a button and its own frame or text: the innermost one is meant
                small = min(hits, key=lambda n: (n.box[2] - n.box[0]) * (n.box[3] - n.box[1]))
                x, y = small.center()
                if all(n.box[0] <= x < n.box[2] and n.box[1] <= y < n.box[3] for n in hits):
                    hits = [small]
            if len(hits) == 1:
                return hits[0]
            if hits:
                where = "; ".join(f"{self.ids.get(n.rid or (self.hwnd, n.kind, n.name, n.box))} {n.line()[:50]} at "
                                  f"{n.center()[0]},{n.center()[1]}" for n in hits[:6])
                raise StepError(f'{len(hits)} controls match "{ref}". Use the number: {where}')
            if time.perf_counter() > end:
                raise StepError(f'no control named "{ref}"')
            time.sleep(0.1)

    def live(self, ref, wait=1.5, kind=""):
        """The control, checked just before use: still there, same name, enabled."""
        n = self.node(ref, kind)
        kind, name = n.kind, n.name
        end = time.perf_counter() + wait
        while True:
            INPUTS.check()
            try:
                n.refresh()
            except comtypes.COMError:
                raise StepError(f'{ref} {kind} "{name[:40]}" is gone')
            if kind not in ("edit", "doc", "combo") and n.name != name:
                raise StepError(f'{ref} changed from "{name[:40]}" to "{n.name[:40]}"')
            if n.enabled:
                return n
            if time.perf_counter() > end:
                raise StepError(f'{ref} {kind} "{name[:40]}" is disabled')
            time.sleep(0.05)

    def front(self):
        h = self.hwnd or self.current()
        safety.check_window(h)
        fg = win.foreground()
        if fg != h:
            # A menu or dialog of the same app may rightly be in front.
            if fg and win.pid_of(fg) == win.pid_of(h):
                safety.check_window(fg)
                self.hwnd = h = fg
            elif not win.bring_front(h):
                raise StepError("another window is in front and would not give way")
        return h

    def physical(self, x, y, button="left", count=1, node=None):
        """A real click. node: the control that is meant, looked up once more when the pointer has arrived."""
        name = node.name if node else ""
        for _ in range(4):
            if not node:
                break
            self.clear_way(x, y)
            win.glide(x, y)
            try:
                node.refresh()
                if node.name != name and safety.RISKY.search(node.name):  # it was asked about, or harmless, under its old name
                    raise StepError(f'it changed from "{name[:40]}" to "{node.name[:40]}"')
                if node.center() == (x, y):
                    break
            except comtypes.COMError:
                raise StepError(f'"{node.name[:40]}" went away')
            x, y = node.center()  # the page has shifted meanwhile
        self.clear_way(x, y)
        win.mouse_click(x, y, button, count)

    def clear_way(self, x, y):
        h = self.front()
        under = win32gui.GetAncestor(win32gui.WindowFromPoint((x, y)), 2)
        if win32gui.GetWindowText(under) == safety.PET:  # the pet steps aside
            r = win.rect(under)
            left = r[0] - (r[2] - x) - 40 if r[0] > 500 else x + 40
            win32gui.SetWindowPos(under, 0, left, r[1], 0, 0, 0x1 | 0x4 | 0x10)
            time.sleep(0.05)
            under = win32gui.GetAncestor(win32gui.WindowFromPoint((x, y)), 2)
        if under != h and win.pid_of(under) != win.pid_of(h):
            raise StepError(f"point {x},{y} is covered by another window")
        safety.check_window(under)

    @staticmethod
    def call(fn):
        """Run an app call that may hang while a dialog it opened stays open."""
        err = []

        def run():
            comtypes.CoInitializeEx(0)
            try:
                fn()
            except Exception as e:
                err.append(e)

        t = threading.Thread(target=run, daemon=True)
        t.start()
        t.join(1.5)
        return not err

    def reachable(self, n):
        """Can the mouse hit this control right now, with nothing lying on top of it?"""
        x, y = n.center()
        a, b, c, d = win.rect(self.front())
        if not (a <= x < c and b <= y < d):
            return False
        try:
            top = uia.at_point(x, y)
        except comtypes.COMError:
            return False
        q, e = top.box, n.box  # the control itself, or a part of it such as its text
        return top.rid == n.rid or (q[0] >= e[0] - 2 and q[1] >= e[1] - 2 and q[2] <= e[2] + 2 and q[3] <= e[3] + 2)

    def adopt(self):
        """A new request came with a newer picture: work from that one, in that window."""
        try:
            at, *shot = json.loads(SHOT.read_text())
        except (OSError, ValueError):
            return
        if at > max(self.shot_at, self.born) and win32gui.IsWindow(shot[3]):
            self.shot, self.shot_at, self.spots, self.hwnd = tuple(shot), at, [], shot[3]

    def spot(self, text):
        """A point in the last picture, as a place on the screen."""
        self.adopt()
        if not self.shot or not win32gui.IsWindow(self.shot[3]):
            raise StepError("use see before pointing at a place")
        left, top, scale, self.hwnd = self.shot
        x, y = (float(v) for v in text.lstrip("@").split(","))
        return round(left + x * scale), round(top + y * scale)

    def spy(self, want):
        """Find something described in words on the screen as it is now: (x, y, what is there).

        One look also searches for whatever the next steps need, so those are ready at once.
        """
        if not self.eyes:
            raise StepError("~ is not available here. Use see")
        look = lambda x, y: win.grab((x - 14, y - 14, x + 14, y + 14)).convert("L").resize((14, 14)).tobytes()
        front = self.front()
        left, top, right, bottom = win.rect(front)
        key = f"{win.process(front)}|{right - left}x{bottom - top}|{want.lower()}"
        if self.places is None:
            try:
                self.places = json.loads(PLACES.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self.places = {}
        if want not in self.found and key in self.places:  # same size of window, and it looks the same there: no search
            x, y, label, before = self.places[key]
            self.found[want] = (left + x, top + y, label, front, bytes.fromhex(before))
        for last in (False, True):
            x, y, label, h, before = self.found.pop(want, (0, 0, "", 0, b""))
            if h and h == self.front():
                win.settle(h, 0.5)
                now = look(x, y)
                if sum(abs(p - q) for p, q in zip(now, before)) / len(now) < 12:  # still looks the same
                    if max(before) - min(before) > 60:  # something recognisable, not an empty spot
                        self.places[key] = [x - left, y - top, label, before.hex()]
                        try:
                            PLACES.write_text(json.dumps(dict(list(self.places.items())[-400:])), encoding="utf-8")
                        except OSError:
                            pass
                    return x, y, label
                self.places.pop(key, None)
            if last:
                break
            data, _ = self.capture()
            pic_left, pic_top, scale, h = self.shot
            wanted = list(dict.fromkeys([want] + self.coming))[:8]
            for w, (x, y, label) in self.eyes.find(data, wanted).items():
                x, y = round(pic_left + x * scale), round(pic_top + y * scale)
                self.found[w] = (x, y, label, h, look(x, y))
            if want not in self.found:
                raise StepError(f'cannot see "{want}" on the screen')
        raise StepError(f'"{want}" keeps moving')

    def place(self, ref):
        """x,y in the last picture, the middle of a control given by number or name, or ~"description"."""
        if ref.startswith("~"):
            return self.spy(ref[1:])[:2]
        if re.fullmatch(r"@?\d+(\.\d+)?,\d+(\.\d+)?", ref):
            return self.spot(ref)
        return self.live(ref).center()

    def open_ground(self, *points):
        """The window in use, once every point is known to lie in it with nothing on top."""
        h = self.front()
        left, top, right, bottom = win.rect(h)
        for x, y in points:
            if not (left <= x < right and top <= y < bottom):
                raise StepError("that place is outside the window")
            under = win32gui.GetAncestor(win32gui.WindowFromPoint((x, y)), 2)
            if under != h and win.pid_of(under) != win.pid_of(h):
                raise StepError("another window covers that place")
        return h

    def label_at(self, text):
        """What the eyes called this place, so that risky buttons without a name are still asked about."""
        x, y = (float(v) for v in text.lstrip("@").split(","))
        near = [(abs(a - x) + abs(b - y), s) for a, b, s in self.spots if abs(a - x) < 40 and abs(b - y) < 20]
        return min(near)[1] if near else ""

    def click(self, n):
        k = n.kind
        order = {"check": ["toggle"], "radio": ["select"], "tab": ["select"],
                 "combo": ["expand"], "menu": ["invoke", "expand"], "btn": ["invoke", "toggle", "expand"],
                 "link": ["invoke"]}.get(k, [])
        if self.loose:
            self.stand_still(n)
        if k in ("btn", "menu", "link", "tab", "item", "check", "radio", "row", "tree") and self.reachable(n):
            return self.physical(*n.center(), node=n)
        if n.legacy and k in ("btn", "menu", "link"):
            order = []  # older toolkits freeze this call while a dialog is open
        for name in order:
            p = n.pattern(name)
            if not p:
                continue
            fn = {"invoke": lambda: p.Invoke(), "toggle": lambda: p.Toggle(),
                  "select": lambda: p.Select(),
                  "expand": lambda: p.Collapse() if p.CurrentExpandCollapseState == 1 else p.Expand()}[name]
            if self.call(fn):
                return
        s = n.pattern("scrollitem")
        if s:
            self.call(lambda: s.ScrollIntoView())
            n.refresh()
        self.physical(*n.center(), node=n)

    @staticmethod
    def stand_still(n):
        """The screen was not waited for: make sure at least this control is not on its way somewhere else."""
        end = time.perf_counter() + 0.6
        while time.perf_counter() < end:
            INPUTS.check()
            box = n.box
            time.sleep(0.02)
            if n.refresh().box == box:
                return

    def set_text(self, ref, text):
        n = self.live(ref)
        if n.password:
            raise Refused("password fields must be filled in by the user")
        h = self.front()
        safety.check_text(text, h)
        norm = lambda s: (s or "").replace("\r\n", "\n").replace("\r", "\n").rstrip("\n")
        p = n.pattern("value")
        if p and not n.readonly and self.call(lambda: p.SetValue(text)):
            if norm(n.refresh().value) == norm(text):
                return
        self.call(lambda: n.el.SetFocus())
        f = uia.focused()
        if not f or f.rid != n.rid:
            self.physical(*n.center())
            time.sleep(0.05)
        win.press([0x11, 0x41])
        win.type_text(text) if text else win.press([0x2E])
        end = time.perf_counter() + 1
        while time.perf_counter() < end:
            got = norm(n.refresh().value)
            if got == norm(text):
                return
            time.sleep(0.05)
        if p:
            raise StepError(f'{ref} now reads "{got[:60]}", not the text asked for')

    @staticmethod
    def shows(text, title, nodes):
        plain = lambda x: re.sub(r"(?<=\d),(?=\d{3})", "", x.lower())  # 5,888 also matches 5888
        t = plain(text)
        return t in plain(title) or any(t in plain(n.name) or t in plain(n.value) for n in nodes)

    def visible_text(self, text):
        h = self.current()
        return self.shows(text, win32gui.GetWindowText(h), uia.read_window(h))

    def wait_for(self, text, secs, present=True):
        """Until the text is there (or gone). If the step before was not waited for, a text that is there at the first
        look may be an old one. It counts if it was seen to change; otherwise the screen is waited for and read again."""
        end = time.perf_counter() + min(float(secs), 30)
        h, when, title = self.scan
        s = self.unsettled
        changed = not s or (h == self.hwnd and when == self.did - 1 and self.shows(text, title, self.last_scan) != present)
        while True:
            if INPUTS.check():
                end = time.perf_counter() + min(float(secs), 30)
            if s:
                self._follow(s)
            if self.visible_text(text) != present:
                changed = True
            elif changed:
                self.unsettled, self.loose = False, bool(s)
                return
            else:
                self._catch_up()
                s, changed = False, True
                continue
            if time.perf_counter() > end:
                raise StepError(f'"{text}" ' + ("did not appear" if present else "is still there"))
            time.sleep(0.04)

    def open_app(self, name, browser=None):
        """An installed app, a web address, a folder, a document or a page of Windows' settings."""
        page = files.settings_page(name)
        place = None if page else files.can_open(name)
        web = name.lower().startswith(("http://", "https://"))
        hit = None if web or page or place else launch.find_app(name)
        if not (web or page or place or hit):
            raise StepError(f'no installed app matches "{name}"')
        before, was = set(win.top_windows()), win.foreground()
        if page or place:
            os.startfile(page or str(place))
        else:
            launch.open_url(name, browser) if web else launch.start_app(hit)
        end = time.perf_counter() + 10
        while time.perf_counter() < end:
            INPUTS.check()
            fg = win.foreground()
            new = [h for h in win.top_windows() if h not in before and not safety.blocked(h) and not self.passer_by(h)]
            if place and not new and fg and place.name.lower() and place.name.lower() in win32gui.GetWindowText(fg).lower():
                new = [fg]  # it was open already, or came as a tab
            h = new[0] if new else (fg if fg != was and fg in before and not safety.blocked(fg) else None)
            if web and not h and fg and win.process(fg) in launch.BROWSERS.values() and not safety.blocked(fg):
                h = fg  # a new tab in the browser already in front
                time.sleep(0.4)
            if h and win32gui.GetWindowText(h):
                safety.check_window(h)
                win.bring_front(h)
                self.hwnd = h
                win.settle(h, 1.2 if web else 2.0, quiet=3)
                return
            time.sleep(0.05)
        raise StepError(f"{name} was started but no window appeared")

    def step(self, line):
        """One planned step: `if "text" STEP` only if that is on screen, `STEP || STEP` if the first fails."""
        m = re.match(r'if\s+(not\s+)?"([^"]+)"\s+(.+)$', line, re.I)
        if m:
            return self.step(m[3]) if self.visible_text(m[2]) != bool(m[1]) else None
        was_patient = self.patient
        first, *others = re.split(r'\s+\|\|\s+(?=(?:[^"]*"[^"]*")*[^"]*$)', line)
        try:
            self.patient = not others or bool(re.match(r'do\s|\w+\s+~', others[0]))  # having Sonnet look takes longer than waiting
            for _ in range(30):
                try:
                    return self._step(first)
                except Again:  # the user was busy at the last moment; nothing was done yet
                    self.back()
            raise StepError("the user kept using the PC")
        except (StepError, comtypes.COMError, ValueError):
            if not others:
                raise
            return self.step(" || ".join(others))
        finally:
            self.patient = was_patient

    def back(self):
        """After the user has used the PC: our window in front again, and the text cursor where it was."""
        INPUTS.check()
        INPUTS.meddled = False
        if self.hwnd and win32gui.IsWindow(self.hwnd) and not win32gui.IsIconic(self.hwnd):
            self.front()
        if self.typed_at:
            try:
                self.typed_at.el.SetFocus()
            except (comtypes.COMError, OSError):
                raise StepError("the user used the PC meanwhile: click the field again before typing")

    def pause(self, secs, full=False):
        """Lets time pass, but not longer than needed: over once the screen has changed and then come to rest."""
        begun = calm = time.perf_counter()
        prev, moved = None, False
        while time.perf_counter() < begun + secs:
            INPUTS.check()
            if not full and secs <= 8 and self.hwnd:
                try:
                    now = win.glimpse(win.rect(win.foreground() or self.hwnd))
                except Exception:
                    now = None
                if now and prev and (now.size != prev.size or sum(ImageChops.difference(prev, now).histogram()[16:]) >= 40):
                    moved, calm = True, time.perf_counter()
                prev = now or prev
                if moved and time.perf_counter() - calm > max(0.5, 0.3 * secs):
                    return
            time.sleep(0.04)

    def tabs(self, h):
        """The open tabs of a browser window, in order."""
        return sorted((n for n in uia.read_window(h) if n.kind == "tab" and n.box[1] < win.rect(h)[1] + 90),
                      key=lambda n: (n.box[1], n.box[0]))

    @staticmethod
    def is_open(tab, h):
        """Is this the tab being shown? Browsers add things like "- Audio playing" to the name."""
        name = re.split(r" - (?:Memory usage|Audio|Part of|Pinned|Playing)", tab.name)[0].lower()[:60]
        return bool(name) and win32gui.GetWindowText(h).lower().startswith(name)

    def close_named(self, title):
        """A browser tab with that title, otherwise a window. Never a whole browser because of one tab."""
        want, browsers = title.lower(), set(launch.BROWSERS.values())
        if want not in launch.BROWSERS and want + ".exe" not in browsers:
            for h in win.top_windows():
                if win.process(h) not in browsers or safety.blocked(h) or win32gui.IsIconic(h):
                    continue
                hits = [t for t in self.tabs(h) if want in t.name.lower()]
                if len(hits) > 1:
                    hits = [t for t in hits if self.is_open(t, h)] or hits
                if len(hits) > 1:
                    raise StepError(f'{len(hits)} tabs match "{title}": ' + "; ".join(t.name[:50] for t in hits[:6]))
                if hits:
                    self.hwnd = h
                    self.front()
                    self.physical(*hits[0].center(), button="middle")  # closes just that tab
                    self.note = f'closed the tab "{hits[0].name[:60]}"'
                    return
        h = self.find_window(title)
        if win.process(h) in browsers and want not in launch.BROWSERS and want + ".exe" not in browsers:
            self.hwnd = h
            self.front()
            self.note = "closed that tab"
            return win.press(win.parse_combo("ctrl+w")[1])
        safety.check_window(h)
        win32gui.PostMessage(h, 0x0010, 0, 0)  # the app itself asks about unsaved work
        self.note, self.hwnd = f'asked "{title}" to close', None

    def aside(self, op, a):
        """Steps that need no window."""
        if op == "read":  # read NAME "address or file" | read NAME window
            if a[1].lower() == "window" or not re.search(r"[\\/.]", a[1]):
                h = self.find_window(a[1]) if a[1].lower() != "window" else self.current()
                safety.check_window(h)
                return self.side.read(a[0], win32gui.GetWindowText(h), uia.words(h))
            return self.side.read(a[0], a[1])
        if op == "draft":  # draft NAME "what to write" [with OTHER ...]
            return self.side.draft(a[0], a[1], [x.strip(",") for x in a[2:] if x.strip(",").lower() not in ("with", "and", "from", "")])
        if op == "ready":
            self.side.wait(a[0], min(float(a[1]) if len(a) > 1 else 30, 60))
        elif op == "clipboard":
            import win32clipboard
            text = self.side.fill(a[0].replace("\\n", "\n"))
            win32clipboard.OpenClipboard()
            try:
                win32clipboard.EmptyClipboard()
                win32clipboard.SetClipboardText(text, win32clipboard.CF_UNICODETEXT)
            finally:
                win32clipboard.CloseClipboard()
        else:
            if a[0].lower() == "write":
                a[2] = self.side.fill(a[2].replace("\\n", "\n"))
            try:
                self.note = files.command(a)
            except (OSError, zipfile.BadZipFile, UnicodeError) as e:
                raise StepError(str(e)[:200])

    def _step(self, line):
        if re.match(r"(?:open|read|pc)\s", line, re.I) and not re.match(r"pc\s+write\s", line, re.I):
            line = re.sub(r'(?<!\\)\\"(?=\s|$)', '"', line)  # "D:\" ends there
        lex = shlex.shlex(line, posix=True)
        lex.whitespace_split, lex.commenters, lex.quotes = True, "", '"'
        a = list(lex)
        op, a = a[0].lower(), a[1:]
        esc = lambda s: self.side.fill(s.replace("\\n", "\n").replace("\\t", "\t"))
        if op in ASIDE:
            return self.aside(op, a)
        if op == "do":
            return self.delegate(" ".join(a))
        if op in ("click", "dclick", "rclick"):
            if re.fullmatch(r"\d+(\.\d+)?,\d+(\.\d+)?", a[0]):
                a[0] = "@" + a[0]
            button, count = ("right" if op == "rclick" else "left"), (2 if op == "dclick" else 1)
            if a[0].startswith("@"):
                x, y = self.spot(a[0])
                h = self.front()
                under, label = uia.at_point(x, y), " ".join([self.label_at(a[0])] + a[1:2]).strip()
                if not label and not (under and under.name):
                    raise StepError(f'say what is there: {op} {a[0]} "Send button"')
                safety.check_click(under, h, also=label)
                return self.physical(x, y, button, count)
            if a[0].startswith("~"):
                x, y, label = self.spy(a[0][1:])
                h = self.front()
                safety.check_click(uia.at_point(x, y), h, also=f"{a[0][1:]} {label}")
                return self.physical(x, y, button, count)
            n = self.live(a[0], kind=a[1] if len(a) > 1 else "")
            h = self.front()
            if op != "rclick":
                safety.check_click(n, h)
            self.typed_at = n if op == "click" and n.kind in ("edit", "combo", "doc") else None
            return self.click(n) if op == "click" else self.physical(*n.center(), button, count)
        if op == "drag":
            spot = lambda p: re.fullmatch(r"@?\d+(\.\d+)?,\d+(\.\d+)?", p)
            if sum(bool(spot(p)) for p in a) > 1:  # drag @1,2 "the box" 3,4 "beside it": the words are only for us
                a = [p for i, p in enumerate(a) if spot(p) or not (i and spot(a[i - 1]))]
            points = [self.place(p) for p in a]
            if len(points) < 2:
                raise ValueError("drag needs at least two places")
            self.open_ground(*points)
            return win.mouse_drag(points)
        if op in ("hold", "hover"):
            x, y = self.place(a[0])
            h = self.open_ground((x, y))
            if op == "hover":
                return win.glide(x, y)
            safety.check_click(uia.at_point(x, y), h, "Hold the mouse on")
            return win.mouse_hold(x, y, min(float(a[1]) if len(a) > 1 else 1, 10))
        if op in ("keydown", "keyup", "holdkey"):
            names, codes = win.parse_combo(a[0])
            if op == "keyup":
                return win.keys_up(codes)
            h = self.front()
            self.no_password(names)
            safety.check_keys(self.with_held(names), h)
            if op == "keydown":
                INPUTS.steady()
                return win.keys_down(codes)
            return win.hold_keys(codes, max(0.02, min(float(a[1]) if len(a) > 1 else 1, 30)))
        if op == "set":
            return self.set_text(a[0], esc(a[1]))
        if op == "wait":
            return self.pause(min(float(a[0]), 60), full=len(a) > 1)
        if op == "slide":  # a slider, by the mouse, to a percentage of its length
            n = self.live(a[0])
            h, part = self.front(), max(0.0, min(100.0, float(a[1].rstrip("%")))) / 100
            x0, y0, x1, y1 = n.box
            flat = x1 - x0 >= y1 - y0
            x, y = (round(x0 + 2 + part * (x1 - x0 - 5)), (y0 + y1) // 2) if flat else \
                   ((x0 + x1) // 2, round(y1 - 3 - part * (y1 - y0 - 5)))
            was, end = n.value, time.perf_counter() + 0.5
            self.physical(x, y)
            while n.refresh().value == was and time.perf_counter() < end:
                time.sleep(0.03)
            self.note = f'slider now reads "{n.value[:40]}"' if n.value and n.value != was else ""
            return
        if op == "tab":  # next | previous | close
            h = self.front()
            tabs = self.tabs(h)
            at = next((i for i, t in enumerate(tabs) if self.is_open(t, h)), None)
            if at is None:
                return win.press(win.parse_combo({"next": "ctrl+tab", "previous": "ctrl+shift+tab", "close": "ctrl+w"}[a[0]])[1])
            if a[0] == "close":
                return self.physical(*tabs[at].center(), button="middle")
            return self.physical(*tabs[(at + (1 if a[0] == "next" else -1)) % len(tabs)].center())
        if op == "type":
            h = self.front()
            f = uia.focused()
            if f and f.password:
                raise Refused("password fields must be filled in by the user")
            text = esc(a[0])
            safety.check_text(text, h)
            win.type_text(text)
            if f and len(text) > 11 and not win32gui.GetClassName(h).startswith("Chrome"):  # browsers have never mixed letters up
                time.sleep(0.05)
                if win.garbled(text, f.value or "", f.refresh().value or ""):
                    raise StepError("this program mixed the letters up. Undo it with key ctrl+z or clear the field, then use set, "
                                    "or clipboard and key ctrl+v")
            return
        if op == "key":
            names, codes = win.parse_combo(a[0])
            times = min(int(a[1]), 50) if len(a) > 1 else 1
            if set(names) <= set(win.MEDIA):  # these go to Windows itself, not to a window
                for _ in range(times):
                    win.press(codes)
                    time.sleep(0.004)
                return
            h = self.front()
            self.no_password(names)
            safety.check_keys(self.with_held(names), h)
            for i in range(times):
                INPUTS.check()
                win.press(codes)
                if i % 4 == 3:
                    time.sleep(0.004)
            return
        if op == "pick":
            n = self.live(a[0])
            h = self.front()
            p = n.pattern("expand")
            self.call(lambda: p.Expand()) if p else self.physical(*n.center())
            end = time.perf_counter() + 2
            while time.perf_counter() < end:
                INPUTS.check()
                opts = [o for o in uia.read_window(h) if o.kind in ("item", "menu", "radio")]
                want = a[1].lower()
                o = next((o for o in opts if o.name.lower() == want), None) \
                    or next((o for o in opts if want in o.name.lower()), None)
                if o:
                    safety.check_click(o, h)
                    s = o.pattern("select")
                    if not (s and self.call(lambda: s.Select())):
                        self.click(o)
                    if p and p.CurrentExpandCollapseState == 1:
                        self.call(lambda: p.Collapse())
                    return
                time.sleep(0.05)
            raise StepError(f'option "{a[1]}" not found')
        if op == "scroll":
            if a[0] in ("up", "down"):  # the middle of the window
                left, top, right, bottom = win.rect(self.front())
                a.insert(0, "")
                x, y = (left + right) // 2, (top + bottom) // 2
            else:
                x, y = self.place(a[0])
            amount = min(int(a[2]) if len(a) > 2 else 5, 50)
            self.open_ground((x, y))
            return win.mouse_wheel(x, y, amount if a[1] == "up" else -amount)
        if op == "fullscreen":
            return win.press(win.parse_combo("f" if "youtube" in win32gui.GetWindowText(self.front()).lower() else "f11")[1])
        if op == "close" or (op == "window" and a[0] == "close" and len(a) > 1):
            return self.close_named(a[-1])
        if op == "window":
            h = self.find_window(a[1]) if len(a) > 1 else self.current()
            safety.check_window(h)
            title = win32gui.GetWindowText(h)[:60]
            if a[0] == "close":
                win32gui.PostMessage(h, 0x0010, 0, 0)  # the app itself asks about unsaved work
            else:
                win32gui.ShowWindow(h, {"min": 6, "max": 3, "restore": 9}[a[0]])
            if a[0] in ("min", "close"):  # done with this one: do not bring it back to look at it
                end = time.perf_counter() + 1
                while a[0] == "min" and not win32gui.IsIconic(h) and time.perf_counter() < end:
                    time.sleep(0.02)
                self.hwnd = None
                self.note = f'"{title}" is ' + ("minimised" if win32gui.IsIconic(h) else "closing" if a[0] == "close" else "NOT minimised")
            else:
                self.hwnd = h
            return
        if op == "open":
            return self.open_app(*a[:2])
        if op == "focus":
            h = self.find_window(a[0])
            safety.check_window(h)
            if not win.bring_front(h):
                raise StepError("could not bring that window to the front")
            self.hwnd = h
            return
        if op == "expect":
            return self.wait_for(a[0], a[1] if len(a) > 1 else 2)
        if op == "gone":
            return self.wait_for(a[0], a[1] if len(a) > 1 else 2, present=False)
        raise StepError(f'unknown step "{op}"')

    def act(self, steps, report=True):
        """Runs a plan, and tells what has become ready on the side meanwhile."""
        said = self._act(steps, report)
        news = self.side.news() if report else ""
        return f"{said}\n{news}" if news else said

    def _act(self, steps, report):
        """Runs a plan. Lines after "else:" are the next plan, used at once if the one before fails."""
        plans = [[s.strip() for s in part.splitlines() if s.strip()]
                 for part in re.split(r"(?im)^\s*else:?\s*$", steps)]
        plans = [p for p in plans if p][:4] or [[]]
        t0, status, done, total, failed = time.perf_counter(), None, 0, 0, []
        goal = self.view = None
        INPUTS.begin()
        INPUTS.quick = self.unsettled = False
        self.loose = False
        self.found.clear()
        self.note, self.typed_at, notes = "", None, []
        try:
            for k, todo in enumerate(plans):
                goal, status, done = None, None, 0
                if re.match(r"see\b", todo[-1] if todo else "", re.I):  # look at the result in the same go
                    goal = todo[-1][3:].strip(' "')
                    todo = todo[:-1]
                todo = [s for s in todo if not re.match(r"look\b", s, re.I)]  # the result shows the screen in any case
                total = len(todo)
                INPUTS.quick = False
                for s in todo:
                    try:
                        self._line(s, todo[done + 1:], notes)
                        done += 1
                    except (Stopped, Refused):
                        raise
                    except (Spoiled, StepError) as e:
                        status = f"FAILED at step {done + 1} ({s[:60]}): {e}"
                    except (IndexError, KeyError, ValueError) as e:
                        status = f"FAILED at step {done + 1} ({s[:60]}): bad step, {e}"
                    except (comtypes.COMError, RuntimeError) as e:
                        status = f"FAILED at step {done + 1} ({s[:60]}): {str(e)[:120]}"
                    if status:
                        break
                self._catch_up()
                if not status:
                    break
                if k + 1 < len(plans):
                    failed.append(f"plan {'ABCD'[k]} {status[:180]}")
        except Stopped as e:
            return f"STOPPED after {done}/{total} steps: {e}"
        except Refused as e:
            return f"REFUSED at step {done + 1}: {e}"
        finally:
            INPUTS.quick = False
            win.keys_up()  # nothing stays pressed when a plan is over, however it ended
            INPUTS.end()
        ms = round((time.perf_counter() - t0) * 1000)
        status = (status or f"ok {done}/{total} in {ms}ms") + (f" with plan {'ABCD'[len(failed)]}" if failed else "") \
            + "".join(f"\n({n})" for n in failed + notes)
        if not report:
            return status
        if goal is not None and status.startswith("ok"):
            try:
                if self.eyes:  # Claude looks at it itself: having it described first took longer than its whole answer
                    self.view, note = self.capture()
                    self.spots = []
                    return f"{status}\n{self.look()}\nThe picture shows it now, {note}"
                return f"{status}\n{self.look()}"
            except (StepError, Refused, RuntimeError) as e:
                return f"{status}\n({e})"
        try:
            return status + "\n" + self.look()
        except (StepError, Refused) as e:
            return f"{status}\n({e})"

    def _line(self, s, rest, notes):
        """One step, and wait until the screen has taken it in."""
        INPUTS.check()
        m = re.fullmatch(r"part\s+(\d+)\s*:?", s, re.I)
        if m:
            return win.PART.put(int(m[1]))
        if s.lower().rstrip(":") in ("still", "moving"):
            INPUTS.quick = s.lower().startswith("still")
            return
        op = s.split()[0].lower()
        if self.unsettled and op not in CHECKS and op not in ("click", "dclick", "rclick", "drag", "hold", "hover", "key", "keydown", "keyup", "holdkey", "type", "scroll"):
            self._catch_up()
        after = next((x for x in rest if not re.match(r"(?:part\s+\d+\s*:?|still:?|moving:?)$", x, re.I)), "")
        self.next = after.split()[0].lower() if after else ""
        self.coming = re.findall(r'~"([^"]+)"', "\n".join([s] + rest))
        if INPUTS.meddled:
            self.back()
        self.step(s)
        if self.note:
            notes.append(self.note)
            self.note = ""
        self.did += op not in CHECKS + ASIDE
        if op in ("expect", "gone", "hover", "wait", "window", "slide", "do", "keydown", "keyup", "holdkey") + ASIDE or not self.hwnd:
            return
        # Programs take clicks and keys in their order. If nothing moves in between there is no need to wait for the screen.
        drags = self.next == "drag" and re.match(r"drag\s+@?\d+(\.\d+)?,\d", after, re.I) and op not in ("open", "focus", "dclick")
        if (INPUTS.quick or op == "drag" or drags) and win.foreground() == self.hwnd:
            self.unsettled = s
            if op != self.next:  # another tool, a text field that opens: programs need a moment to switch, above all web pages
                time.sleep(self.REST * (2 if self.next == "type" else 1))
            return
        if self.next in CHECKS and op not in ("open", "focus", "tab", "close", "fullscreen"):
            self.unsettled = s  # that step waits for the outcome itself
            return
        self.unsettled = False
        if self._known(op, s, after):
            self.loose = True
            return
        win.settle(self.hwnd, 0.7)
        self.loose = False
        self._follow(s)

    def _known(self, op, s, after):
        """Is it certain what this step did, and does the next one check for itself where it goes? Then there is no need to
        look at the screen in between. Never before something that may send, delete or pay: that asks with what is written there."""
        if win.foreground() != self.hwnd or "||" in s or "||" in after or safety.RISKY.search(after):
            return False
        within = self.next == "type" or bool(EDITING.match(after))  # goes on in the same text field
        if op in ("set", "pick"):  # these read back what they did
            return bool(NAMED.match(after))
        if op == "type":
            return within or bool(NAMED.match(after))
        if EDITING.match(s):
            return within
        if op == "click" and self.typed_at and within:  # a text field: it has the cursor, or not
            end = time.perf_counter() + 0.25
            while time.perf_counter() < end:
                INPUTS.check()
                f = uia.focused()
                if f and f.rid and f.rid == self.typed_at.rid:
                    return True
                time.sleep(0.01)
        return False

    def _catch_up(self):
        """After a run of quick steps: let the screen take it all in."""
        s, self.unsettled = self.unsettled, False
        if s and self.hwnd:
            win.settle(self.hwnd, 0.7)
            self._follow(s)
        elif self.loose and self.hwnd:  # what had to come is there: only the rest of the picture is waited for
            win.settle(self.hwnd, 0.4, quiet=1)
        self.loose = False

    def delegate(self, goal, rounds=5):
        """Sonnet reaches a small goal on whatever screen is there now."""
        if not self.eyes:
            raise StepError("do is not available here: give the steps yourself")
        did, notes = [], []
        for _ in range(rounds):
            INPUTS.quick = False
            data, _note = self.capture()
            self.spots = []
            steps, finished, stuck = self.eyes.decide(data, goal, self.glance(), did[-8:])
            if stuck:
                raise StepError(f'"{goal[:60]}" needs a decision: {stuck[:160]}'
                                + (f" (done before: {'; '.join(did[-4:])[:200]})" if did else ""))
            failed = False
            for i, s in enumerate(steps):
                try:
                    self._line(s, steps[i + 1:], notes)
                    did.append(s[:70])
                except (Stopped, Refused):
                    raise
                except (StepError, Spoiled, IndexError, KeyError, ValueError, RuntimeError, comtypes.COMError) as e:
                    did.append(f"{s[:70]} FAILED: {str(e)[:80]}")
                    failed = True
                    break
            INPUTS.quick = False
            self._catch_up()
            if finished and not failed:
                self.note = f'done: {goal[:50]} ({"; ".join(did[-5:])[:200] or "nothing was needed"})'
                return
            if not steps and not finished:
                raise StepError(f'"{goal[:60]}": the helper had no idea')
        raise StepError(f'"{goal[:60]}" not reached after {rounds} looks: {"; ".join(did[-4:])[:240]}')

    @staticmethod
    def no_password(names):
        """Single letters into a password field are a password, too."""
        if any(len(n) == 1 for n in names) and not {"ctrl", "alt", "win"} & set(names):
            f = uia.focused()
            if f and f.password:
                raise Refused("password fields must be filled in by the user")

    @staticmethod
    def with_held(names):
        held = win.held_keys()
        return list(names) + [n for n, c in win.VK.items() if c in held]

    def _follow(self, s):
        """Follow a window that this step opened, but not one that just popped up."""
        fg = win.foreground()
        if INPUTS.meddled or not fg or fg == self.hwnd or safety.blocked(fg) or self.passer_by(fg):
            return
        gone = not self.hwnd or not win32gui.IsWindow(self.hwnd) or not win32gui.IsWindowVisible(self.hwnd)
        if gone or win.pid_of(fg) == win.pid_of(self.hwnd) or s.split()[0] in ("click", "dclick", "key"):
            self.hwnd = fg
