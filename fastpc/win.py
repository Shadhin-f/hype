"""Low-level Windows access: windows, tagged input, user-takeover hooks, capture."""
import ctypes
import mmap
import os
import re
import ctypes.wintypes as w
import threading
import time

import psutil
import win32con
import win32gui
import win32job
import win32process
from PIL import Image, ImageChops, ImageGrab

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # real pixels everywhere

MAGIC = 0x46504341  # marks our own input, so any other input is the user's
ULONG_PTR = ctypes.c_size_t


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", w.LONG), ("dy", w.LONG), ("data", w.DWORD), ("flags", w.DWORD),
                ("time", w.DWORD), ("extra", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("vk", w.WORD), ("scan", w.WORD), ("flags", w.DWORD), ("time", w.DWORD),
                ("extra", ULONG_PTR)]


class _U(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", w.DWORD), ("u", _U)]


def _send(items):
    arr = (INPUT * len(items))(*items)
    if user32.SendInput(len(arr), arr, ctypes.sizeof(INPUT)) != len(arr):
        raise RuntimeError("Windows blocked the input (the app may be running as administrator)")


def _key(vk=0, scan=0, flags=0):
    return INPUT(1, _U(ki=KEYBDINPUT(vk, scan, flags, 0, MAGIC)))


def _mouse(flags, x=0, y=0, data=0):
    return INPUT(0, _U(mi=MOUSEINPUT(x, y, data & 0xFFFFFFFF, flags, 0, MAGIC)))


# ---------------------------------------------------------------- keyboard / mouse
VK = {"ctrl": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B, "enter": 0x0D, "tab": 0x09,
      "esc": 0x1B, "space": 0x20, "backspace": 0x08, "delete": 0x2E, "insert": 0x2D,
      "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22, "left": 0x25, "up": 0x26,
      "right": 0x27, "down": 0x28, **{f"f{i}": 0x6F + i for i in range(1, 13)},
      "multiply": 0x6A, "add": 0x6B, "subtract": 0x6D, "decimal": 0x6E, "divide": 0x6F, **{f"num{i}": 0x60 + i for i in range(10)}}
MEDIA = {"volumemute": 0xAD, "volumedown": 0xAE, "volumeup": 0xAF, "nexttrack": 0xB0, "prevtrack": 0xB1,
         "playpause": 0xB3}
VK.update(MEDIA)
ALIASES = {"escape": "esc", "return": "enter", "del": "delete", "control": "ctrl",
           "windows": "win", "pgup": "pageup", "pgdn": "pagedown", "plus": "add", "minus": "subtract", "times": "multiply", "equals": "=", "equal": "=", "period": ".", "comma": ","}
EXTENDED = {0x6F, 0x2E, 0x2D, 0x24, 0x23, 0x21, 0x22, 0x25, 0x26, 0x27, 0x28, 0x5B, *MEDIA.values()}


def parse_combo(combo):
    names = [ALIASES.get(k, k) for k in combo.lower().replace(" ", "").split("+") if k]
    if not names:
        raise ValueError("empty key")
    codes = []
    for n in names:
        if n in VK:
            codes.append(VK[n])
        elif len(n) == 1:
            vk = user32.VkKeyScanW(ord(n))
            if vk & 0xFFFF == 0xFFFF:
                raise ValueError(f"unknown key {n!r}")
            if vk >> 8 & 1 and 0x10 not in codes:  # such as * or ?
                codes.append(0x10)
            codes.append(vk & 0xFF)
        else:
            raise ValueError(f"unknown key {n!r}")
    return names, codes


def _stroke(code, up=False):
    """With the scan code as well, which is what games look at."""
    return _key(code, user32.MapVirtualKeyW(code, 0), (1 if code in EXTENDED else 0) | (2 if up else 0))


def press(codes):
    _send([_stroke(c) for c in codes] + [_stroke(c, up=True) for c in reversed(codes)])


# Keys that are being held down for Hype. Every process of it can see them and let go of them.
# Hype and its tools share these small pieces of memory. A test beside a running Hype has its own.
SHARED = "Local\\FastPC" + os.environ.get("HYPE_TEST", "") + "."
_down = mmap.mmap(-1, 16, tagname=SHARED + "Down")


def held_keys():
    return [c for c in _down[:16] if c]


def keys_down(codes):
    now = held_keys()
    new = [c for c in codes if c not in now]
    _down[:16] = bytes((now + new)[:16]).ljust(16, b"\0")  # noted first, so that it can always be undone
    _send([_stroke(c) for c in new]) if new else None


def keys_up(codes=None):
    """These, or all of them."""
    now = held_keys()
    out = [c for c in now if codes is None or c in codes]
    if out:
        _send([_stroke(c, up=True) for c in reversed(out)])
        _down[:16] = bytes(c for c in now if c not in out).ljust(16, b"\0")


def hold_keys(codes, secs):
    """Keep them pressed as a finger would, with the repeats that Windows sends."""
    INPUTS.fragile = time.perf_counter()  # the user using the PC ends it at once
    before = held_keys()
    mine = [c for c in codes if c not in before]
    try:
        keys_down(mine)
        end, again = time.perf_counter() + secs, time.perf_counter() + 0.4
        while time.perf_counter() < end:
            INPUTS.check()
            if INPUTS.told_to_wait():
                keys_up(mine)
                left = end - time.perf_counter()
                while INPUTS.told_to_wait():
                    INPUTS.check()
                    time.sleep(0.01)
                keys_down(mine)
                end = time.perf_counter() + left
            if mine and time.perf_counter() > again:
                _send([_stroke(mine[-1])])
                again = time.perf_counter() + 0.033
            time.sleep(0.008)
    finally:
        keys_up(mine)
        INPUTS.fragile = 0.0


class _GUI(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("flags", w.DWORD), ("active", w.HWND), ("focus", w.HWND), ("capture", w.HWND),
                ("menu", w.HWND), ("move", w.HWND), ("caret", w.HWND), ("rect", w.RECT)]


def rich_field():
    """The field with the cursor, if it is one of Windows' own rich text fields with many lines, as in Notepad."""
    g = _GUI(size=ctypes.sizeof(_GUI))
    if not user32.GetGUIThreadInfo(0, ctypes.byref(g)) or not g.focus:
        return 0
    try:
        many = win32gui.GetWindowLong(g.focus, -16) & 4  # ES_MULTILINE
        return g.focus if many and win32gui.GetClassName(g.focus).lower().startswith("richedit") else 0
    except win32gui.error:
        return 0


def hand_over(field, text):
    """The whole text in one message, at the cursor. Notepad mixes letters up when they come quickly one after the other."""
    send = user32.SendMessageTimeoutW
    send.argtypes, send.restype = [w.HWND, w.UINT, w.WPARAM, w.LPCWSTR, w.UINT, w.UINT, ctypes.c_void_p], ctypes.c_size_t
    ctypes.set_last_error(0)
    if send(field, 0x00C2, 1, text.replace("\r\n", "\n").replace("\n", "\r"), 2, 3000, None):  # EM_REPLACESEL, can be undone
        return True
    if ctypes.get_last_error() == 5:  # it belongs to a program with more rights: nothing has arrived
        return False
    raise Spoiled("the program did not answer while text was put in. Check the field and put it right")


def garbled(sent, before, now):
    """Did letters arrive mixed up? Then one of them stands there many times over."""
    return any(m[0] not in sent and m[0] not in before for m in re.finditer(r"([^\W_])\1{5,}", now))


def with_me(proc):
    """This program ends when the one that started it does, even if that is closed by force. What it opens for the user stays."""
    global _job
    try:
        if not _job:
            _job = win32job.CreateJobObject(None, "")
            i = win32job.QueryInformationJobObject(_job, win32job.JobObjectExtendedLimitInformation)
            i["BasicLimitInformation"]["LimitFlags"] = win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | win32job.JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK
            win32job.SetInformationJobObject(_job, win32job.JobObjectExtendedLimitInformation, i)
        win32job.AssignProcessToJobObject(_job, int(proc._handle))
    except win32job.error:  # then it ends as before, when its work is done
        pass
    return proc


_job = None


def type_text(text):
    if len(text) > 1 and (field := rich_field()):
        if INPUTS.check():
            raise Again()
        if hand_over(field, text):
            return
    data = text.replace("\r\n", "\n").encode("utf-16-le")
    units = [int.from_bytes(data[i:i + 2], "little") for i in range(0, len(data), 2)]
    for i in range(0, len(units), 40):  # small chunks: the check runs between them
        if INPUTS.check():
            raise Spoiled("the user used the PC while text was being typed. Check the field and put it right") \
                if i else Again()
        batch = []
        for u in units[i:i + 40]:
            if u == 10:
                batch += [_key(0x0D), _key(0x0D, 0, 2)]
            elif u == 9:
                batch += [_key(0x09), _key(0x09, 0, 2)]
            else:
                batch += [_key(0, u, 4), _key(0, u, 6)]
        _send(batch)
        time.sleep(0.004)


def _at(x, y):
    vx, vy, vw, vh = (user32.GetSystemMetrics(i) for i in (76, 77, 78, 79))
    nx, ny = ((x - vx) * 65536 + 32768) // vw, ((y - vy) * 65536 + 32768) // vh
    return _mouse(0x0001 | 0x8000 | 0x4000, nx, ny)


def mouse_move(x, y):
    _send([_at(x, y)])


def glide(x, y, secs=None):
    """Move the pointer in a quick sweep that the eye can follow."""
    p = w.POINT()
    user32.GetCursorPos(ctypes.byref(p))
    far = abs(x - p.x) + abs(y - p.y)
    if secs is None:
        secs = 0 if not far else min(0.05, far / 20000) if INPUTS.quick else 0.035 + min(0.085, far / 16000)
    n = max(1, int(secs / 0.008))
    for i in range(1, n + 1):
        INPUTS.steady()
        k = 1 - (1 - i / n) ** 2
        mouse_move(round(p.x + (x - p.x) * k), round(p.y + (y - p.y) * k))
        time.sleep(0.008)


def mouse_drag(points):
    glide(*points[0])
    rest = 0.012 if INPUTS.quick else 0.03  # the program has to notice that the button went down
    time.sleep(rest)
    INPUTS.fragile = time.perf_counter()  # using the PC now would spoil this, so it ends at once
    _send([_at(*points[0]), _mouse(0x0002)])
    try:
        was = points[0]
        for x, y in points[1:]:
            time.sleep(rest if was is points[0] else 0.004)
            far = abs(x - was[0]) + abs(y - was[1])
            glide(x, y, min(0.05, 0.02 + far / 15000) if INPUTS.quick else min(0.15, 0.03 + far / 2500))
            was = x, y
        time.sleep(rest)
    finally:
        _send([_mouse(0x0004)])
        INPUTS.fragile = 0.0


def mouse_hold(x, y, secs):
    glide(x, y)
    INPUTS.fragile = time.perf_counter()
    _send([_at(x, y), _mouse(0x0002)])
    try:
        end = time.perf_counter() + secs
        while time.perf_counter() < end:
            INPUTS.check()
            time.sleep(0.02)
    finally:
        _send([_mouse(0x0004)])  # never leave the button pressed
        INPUTS.fragile = 0.0


def mouse_click(x, y, button="left", count=1):
    down, up = {"left": (0x0002, 0x0004), "right": (0x0008, 0x0010), "middle": (0x0020, 0x0040)}[button]
    glide(x, y)
    time.sleep(0.004 if INPUTS.quick else 0.015)
    INPUTS.steady()
    # Position and click go in as one piece, so a nudge by the user cannot move the click elsewhere.
    _send([_at(x, y)] + [_mouse(f) for _ in range(count) for f in (down, up)])


def mouse_wheel(x, y, notches):
    glide(x, y)
    for i in range(abs(notches)):
        INPUTS.check()
        _send(([] if i else [_at(x, y)]) + [_mouse(0x0800, data=120 if notches > 0 else -120)])
        time.sleep(0.003)


# ---------------------------------------------------------------- user takeover
class Stopped(Exception):
    pass


class Again(Exception):
    """The user was busy just before a step took effect. Do that step afresh."""


class Spoiled(Exception):
    """The user's own input got in the way of a drag or of typing."""


class Flag:
    """A yes/no signal shared by the pet and the tool servers."""

    def __init__(self, name):
        kernel32.CreateEventW.restype = w.HANDLE
        self.h = w.HANDLE(kernel32.CreateEventW(None, True, False, SHARED + name))

    def set(self):
        kernel32.SetEvent(self.h)

    def reset(self):
        kernel32.ResetEvent(self.h)

    def is_set(self):
        return kernel32.WaitForSingleObject(self.h, 0) == 0


ACTING = Flag("Acting")  # the agent is using the mouse and keyboard right now
HOLD = Flag("Hold")      # wait: the user is talking to Hype
VOICE = Flag("Voice")    # the pet is listening, so it can ask questions aloud on screen


class Question:
    """One yes/no question from the tools to the pet, which gets the answer by voice."""

    def __init__(self, name="Question"):
        self.m = mmap.mmap(-1, 4096, tagname=SHARED + name)

    def put(self, text):
        data = text.encode("utf-8")[:4000]
        n = (int.from_bytes(self.m[1:5], "little") + 1) & 0xFFFFFFFF
        self.m[0:1] = b"\0"
        self.m[1:7] = n.to_bytes(4, "little") + len(data).to_bytes(2, "little")
        self.m[7:7 + len(data)] = data
        self.m[0:1] = b"\1"
        return n

    def pending(self):
        """(number, text) or None."""
        if self.m[0] != 1:
            return None
        size = int.from_bytes(self.m[5:7], "little")
        return int.from_bytes(self.m[1:5], "little"), self.m[7:7 + size].decode("utf-8", "ignore")

    def answer(self, n, yes):
        if self.m[0] == 1 and int.from_bytes(self.m[1:5], "little") == n:
            self.m[0:1] = b"\2" if yes else b"\3"

    def answered(self, n):
        """True, False, or None while it is open."""
        if int.from_bytes(self.m[1:5], "little") != n:
            return False
        return {2: True, 3: False}.get(self.m[0])

    def close(self, n=None):
        if n is None or int.from_bytes(self.m[1:5], "little") == n:
            self.m[0:1] = b"\0"


class Part:
    """Which part of its list the work has reached, from the tools to the pet."""

    def __init__(self, name="Part"):
        self.m = mmap.mmap(-1, 8, tagname=SHARED + name)

    def put(self, n):
        self.m[:5] = ((int.from_bytes(self.m[:4], "little") + 1) & 0xFFFFFFFF).to_bytes(4, "little") + bytes([min(n, 255)])

    def get(self):
        """(how often it changed, part)"""
        return int.from_bytes(self.m[:4], "little"), self.m[4]


class Meter:
    """What a Claude beside the tools has used so far, for the pet: tokens read, read again, written, and millionths of a dollar."""

    def __init__(self, name):
        self.m = mmap.mmap(-1, 32, tagname=SHARED + "Meter." + name)

    def read(self):
        return [int.from_bytes(self.m[i:i + 8], "little") for i in range(0, 32, 8)]

    def add(self, *more):
        self.m[:32] = b"".join(int(a + b).to_bytes(8, "little") for a, b in zip(self.read(), more))


class Reply:
    """Which of Claude's replies a tool call belongs to, from the pet to the tools. Claude Code runs a finished call while
    Claude is still writing the next one, so a later call may have been written without knowing how the earlier one went."""

    def __init__(self, name):
        self.m = mmap.mmap(-1, 16, tagname=SHARED + "Reply." + name)

    def begin(self):
        """A new reply starts: noted together with how often the user had said stop by then."""
        n = (int.from_bytes(self.m[:4], "little") + 1) & 0xFFFFFFFF
        self.m[:12] = n.to_bytes(4, "little") + cuts().to_bytes(8, "little")

    def now(self):
        """(number of the reply, cuts() when it began). (0, 0): nobody told"""
        while (a := self.m[:12]) != self.m[:12]:
            pass
        return int.from_bytes(a[:4], "little"), int.from_bytes(a[4:], "little")


PART = Part()
QUESTION = Question()
_cuts = mmap.mmap(-1, 8, tagname=SHARED + "Cuts")


def cuts():
    """How often the user has broken off a task. A tool call started before the latest one must end."""
    return int.from_bytes(_cuts[:8], "little")


def cut():
    _cuts[:8] = (cuts() + 1).to_bytes(8, "little")


class InputWatch:
    """Low-level hooks. While the user uses the mouse or keyboard the agent waits, and it goes on
    as soon as they stop. Ctrl+Alt+S locks the agent until it is pressed again."""
    STILL = 0.9  # seconds without user input before it goes on

    def __init__(self):
        self.active = False
        self.born = None      # cuts() when Claude's tool call began. None: the pet's own steps
        self.dropped = False  # Claude withdrew this call
        self.halted = False   # the user said stop while the pet was doing something itself
        self.fragile = 0.0    # when a drag began, if one is going on
        self.quick = False    # nothing on the screen will move, so there is no need to wait between steps
        self.moved = 0.0      # when the user last used the mouse or keyboard
        self.meddled = False  # the user clicked or typed since this was last cleared
        self.held = set()     # mouse buttons the user is holding down
        self.locked = False
        self._mods = set()
        self._pos = None         # where the pointer was last
        self._pushed = [0, 0.0]  # how far the user has moved it lately, and when
        self.ready = threading.Event()
        self.ok = False

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()
        self.ready.wait(3)
        if not self.ok:
            raise RuntimeError("could not install the stop-key hook; refusing to run without it")

    def begin(self):
        if not self.active:
            ctypes.windll.winmm.timeBeginPeriod(1)  # otherwise every short pause lasts 16 ms
        self.active, self.meddled = True, False
        ACTING.set()

    def end(self):
        if self.active:
            ctypes.windll.winmm.timeEndPeriod(1)
        self.active = False
        ACTING.reset()

    def told_to_wait(self):
        return self.born is not None and HOLD.is_set()

    def user_busy(self):
        if self.held and time.perf_counter() - self.moved > 30:
            self.held.clear()  # its release was missed
        return bool(self.held) or time.perf_counter() - self.moved < self.STILL

    def check(self):
        """Wait while the user is busy or speaking to Hype. True if it had to wait."""
        self._stop_if_told()
        if self.fragile:
            if self.moved > self.fragile:
                raise Spoiled("the user moved the mouse during a drag. Look at the result and put it right")
            return False
        waited, end, keys = False, time.perf_counter() + 900, []
        while self.user_busy() or self.told_to_wait():
            if not waited:
                waited, keys = True, held_keys()
                keys_up()  # the user must not type with our Shift
                ACTING.reset()
            if time.perf_counter() > end:
                raise Stopped("the user has been using the PC for 15 minutes")
            time.sleep(0.02)
            self._stop_if_told()
        if waited and self.active:
            ACTING.set()
            keys_down(keys)
        return waited

    def steady(self):
        """Right before something takes effect: if the user got in between, start the step afresh."""
        if self.check():
            raise Again

    def _stop_if_told(self):
        if self.born is not None and (self.dropped or cuts() != self.born):
            raise Stopped("the user has something new to say")
        if self.halted:
            raise Stopped("the user said stop")
        if self.locked:
            raise Stopped("locked by the user (Ctrl+Alt+S). Only the user can unlock it")

    def _run(self):
        PROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, w.WPARAM, ctypes.c_void_p)
        user32.CallNextHookEx.argtypes = [w.HHOOK, ctypes.c_int, w.WPARAM, ctypes.c_void_p]
        user32.CallNextHookEx.restype = ctypes.c_ssize_t
        user32.SetWindowsHookExW.argtypes = [ctypes.c_int, PROC, w.HINSTANCE, w.DWORD]
        user32.SetWindowsHookExW.restype = w.HHOOK
        kernel32.GetModuleHandleW.restype = w.HMODULE
        kernel32.GetModuleHandleW.argtypes = [w.LPCWSTR]

        class KB(ctypes.Structure):
            _fields_ = [("vk", w.DWORD), ("scan", w.DWORD), ("flags", w.DWORD),
                        ("time", w.DWORD), ("extra", ULONG_PTR)]

        class MS(ctypes.Structure):
            _fields_ = [("x", w.LONG), ("y", w.LONG), ("data", w.DWORD), ("flags", w.DWORD),
                        ("time", w.DWORD), ("extra", ULONG_PTR)]

        mods = {0x11: "c", 0xA2: "c", 0xA3: "c", 0x12: "a", 0xA4: "a", 0xA5: "a"}

        def on_key(code, wp, lp):
            if code == 0:
                e = ctypes.cast(lp, ctypes.POINTER(KB)).contents
                if e.extra != MAGIC:
                    down = wp in (0x100, 0x104)
                    if e.vk in mods:
                        (self._mods.add if down else self._mods.discard)(mods[e.vk])
                    if down:
                        if e.vk == 0x53 and self._mods == {"c", "a"}:
                            self.locked = not self.locked
                            user32.MessageBeep(0x30 if self.locked else 0x40)
                        if not 0xAD <= e.vk <= 0xB3:  # volume and media keys do not get in the way
                            self.moved = time.perf_counter()
                            if not (0xA0 <= e.vk <= 0xA5 or e.vk in (16, 17, 18)):
                                self.meddled = True
            return user32.CallNextHookEx(None, code, wp, lp)

        def on_mouse(code, wp, lp):
            if code == 0:
                e = ctypes.cast(lp, ctypes.POINTER(MS)).contents
                now = time.perf_counter()
                if e.extra != MAGIC:
                    if wp != 0x200:
                        if wp in (0x201, 0x204, 0x207):
                            self.held.add(wp)
                        self.held.discard(wp - 1)  # the matching button-up message
                        self.moved, self.meddled = now, True
                    elif self._pos:  # how far the user pushed it, wherever we are moving it ourselves
                        if now - self._pushed[1] > 0.5:
                            self._pushed = [0, now]
                        self._pushed = [self._pushed[0] + abs(e.x - self._pos[0]) + abs(e.y - self._pos[1]), now]
                        if self._pushed[0] > 25:
                            self.moved = now
                if wp == 0x200:
                    self._pos = (e.x, e.y)
            return user32.CallNextHookEx(None, code, wp, lp)

        self._refs = (PROC(on_key), PROC(on_mouse))
        mod = kernel32.GetModuleHandleW(None)
        hooks = [user32.SetWindowsHookExW(13, self._refs[0], mod, 0),
                 user32.SetWindowsHookExW(14, self._refs[1], mod, 0)]
        self.ok = all(hooks)
        self.ready.set()
        msg = w.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            pass


INPUTS = InputWatch()


# ---------------------------------------------------------------- windows
def _cloaked(h):
    v = w.DWORD()
    ctypes.windll.dwmapi.DwmGetWindowAttribute(w.HWND(h), 14, ctypes.byref(v), 4)
    return bool(v.value)


def rect(h):
    r = w.RECT()
    if ctypes.windll.dwmapi.DwmGetWindowAttribute(w.HWND(h), 9, ctypes.byref(r), 16) == 0:
        return r.left, r.top, r.right, r.bottom
    return win32gui.GetWindowRect(h)


def process(h):
    """Executable name in lower case, seeing through the Store-app frame window."""
    try:
        pid = win32process.GetWindowThreadProcessId(h)[1]
        name = psutil.Process(pid).name().lower()
        if name == "applicationframehost.exe":
            inner = []
            win32gui.EnumChildWindows(
                h, lambda c, _: inner.append(win32process.GetWindowThreadProcessId(c)[1]) or True, None)
            for p in inner:
                if p != pid:
                    return psutil.Process(p).name().lower()
        return name
    except Exception:
        return "?"


def pid_of(h):
    return win32process.GetWindowThreadProcessId(h)[1]


def top_windows(untitled=False):
    """Visible top-level windows, front to back."""
    out = []

    def cb(h, _):
        if win32gui.IsWindowVisible(h) and not _cloaked(h):
            r = win32gui.GetWindowRect(h)
            if (untitled or win32gui.GetWindowText(h)) and (
                    win32gui.IsIconic(h) or (r[2] - r[0] > 1 and r[3] - r[1] > 1)):
                if win32gui.GetClassName(h) not in ("Progman", "WorkerW", "Shell_TrayWnd",
                                                    "Shell_SecondaryTrayWnd"):
                    out.append(h)
        return True

    win32gui.EnumWindows(cb, None)
    return out


def foreground():
    return win32gui.GetForegroundWindow()


def bring_front(h):
    if win32gui.IsIconic(h):
        win32gui.ShowWindow(h, win32con.SW_RESTORE)
    for attempt in range(4):
        if foreground() == h:
            return True
        if attempt:
            _send([_key(0x12), _key(0x12, 0, 2)])  # lifts Windows' focus-steal lock
        try:
            win32gui.SetForegroundWindow(h)
        except Exception:
            pass
        for _ in range(10):
            if foreground() == h:
                return True
            time.sleep(0.01)
    return False


class _Info(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("w", w.LONG), ("h", w.LONG), ("planes", w.WORD), ("bits", w.WORD), ("comp", w.DWORD), ("image", w.DWORD),
                ("x", w.LONG), ("y", w.LONG), ("used", w.DWORD), ("important", w.DWORD)]


_gdi, _dc = ctypes.WinDLL("gdi32"), ctypes.WinDLL("user32")  # own copies: the types below are only for these
for _f, _r, *_a in ((_dc.GetDC, w.HDC, w.HWND), (_dc.ReleaseDC, ctypes.c_int, w.HWND, w.HDC), (_gdi.CreateCompatibleDC, w.HDC, w.HDC),
                    (_gdi.DeleteDC, w.BOOL, w.HDC), (_gdi.SelectObject, w.HANDLE, w.HDC, w.HANDLE), (_gdi.DeleteObject, w.BOOL, w.HANDLE),
                    (_gdi.CreateDIBSection, w.HANDLE, w.HDC, ctypes.c_void_p, w.UINT, ctypes.c_void_p, w.HANDLE, w.DWORD),
                    (_gdi.SetStretchBltMode, ctypes.c_int, w.HDC, ctypes.c_int),
                    (_gdi.StretchBlt, w.BOOL, w.HDC, *[ctypes.c_int] * 4, w.HDC, *[ctypes.c_int] * 4, w.DWORD)):
    _f.restype, _f.argtypes = _r, _a


def _copy(box, size):
    """That part of the screen only. Pillow copies all screens first and cuts it out then, which takes twice as long."""
    screen = _dc.GetDC(None)
    mem, bits, bmp = _gdi.CreateCompatibleDC(screen), ctypes.c_void_p(), None
    try:
        info = _Info(40, size[0], -size[1], 1, 32)
        bmp = _gdi.CreateDIBSection(screen, ctypes.byref(info), 0, ctypes.byref(bits), None, 0)
        if not bmp:
            raise OSError("no memory for the picture")
        old = _gdi.SelectObject(mem, bmp)
        _gdi.SetStretchBltMode(mem, 3)  # plain picking of points when it is made smaller
        ok = _gdi.StretchBlt(mem, 0, 0, *size, screen, box[0], box[1], box[2] - box[0], box[3] - box[1], 0x00CC0020)
        data = ctypes.string_at(bits, size[0] * size[1] * 4) if ok else b""
        _gdi.SelectObject(mem, old)
        if not ok:
            raise OSError("the screen could not be copied")
        return Image.frombuffer("RGB", size, data, "raw", "BGRX", 0, 1)
    finally:
        if bmp:
            _gdi.DeleteObject(bmp)
        _gdi.DeleteDC(mem)
        _dc.ReleaseDC(None, screen)


def grab(box):
    try:
        return _copy(box, (box[2] - box[0], box[3] - box[1]))
    except (OSError, ValueError):
        return ImageGrab.grab(bbox=box, all_screens=True)


def glimpse(box):
    """A quarter of the size, in grey: enough to see whether anything moves."""
    try:
        return _copy(box, (max(1, (box[2] - box[0]) // 4), max(1, (box[3] - box[1]) // 4))).convert("L")
    except (OSError, ValueError):
        return grab(box).convert("L").reduce(4)


CALM = 0.065  # seconds without a change that count as one quiet look


def settle(h, limit=1.5, quiet=2):
    """Wait until the window stops changing. A blinking caret is ignored, and so is a playing video:
    a part that keeps changing while nothing new changes around it."""
    end = time.perf_counter() + limit
    prev, calm, known, same, since = None, 0, set(), 0, 0.0
    time.sleep(0.03)
    while time.perf_counter() < end:
        INPUTS.check()
        cur_h = foreground() or h
        try:
            cur = glimpse(rect(cur_h))
        except Exception:
            time.sleep(0.03)
            continue
        if prev is not None and prev.size == cur.size:
            diff = ImageChops.difference(prev, cur)
            if sum(diff.histogram()[16:]) >= 40:
                calm = 0
            else:
                calm += 1
                if calm >= quiet and time.perf_counter() - since >= CALM * quiet:  # long enough for a slow program to react
                    return True
            tiles = diff.point(lambda v: 255 if v > 16 else 0).resize((24, 14), Image.BOX).tobytes()
            moving = {i for i, v in enumerate(tiles) if v > 2}
            same = same + 1 if moving and moving <= known else 0
            known |= {i + d for i in moving for d in (-25, -24, -23, -1, 0, 1, 23, 24, 25)}
            if same >= 5:
                return True
        else:
            calm, same, known = 0, 0, set()
        if not calm:
            since = time.perf_counter()
        prev = cur
        time.sleep(0.03)
    return False
