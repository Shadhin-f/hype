"""A wave that runs from the dragon over all screens when work begins, and back into it when work ends. Everything
on the screen sways as if it were seen through water. In between there is nothing on the screen.

Each screen has a window and a thread of its own that draw on the graphics card, one picture for every time the screen
is refreshed, so that it stays smooth whatever else is going on. Clicks go through it, and it is left out of the
pictures that Claude gets.
"""
import ctypes
import ctypes.wintypes as w
import math
import sys
import threading
import time

import win32api

from fastpc import safety

user32, gdi32, opengl, dwm = (ctypes.WinDLL(x) for x in ("user32", "gdi32", "opengl32", "dwmapi"))
P, I = ctypes.c_void_p, ctypes.c_int
PROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
for lib, name, gives, takes in (
        (user32, "DefWindowProcW", ctypes.c_ssize_t, [w.HWND, w.UINT, w.WPARAM, w.LPARAM]),
        (user32, "CreateWindowExW", w.HWND, [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, I, I, I, I, w.HWND, w.HMENU, w.HINSTANCE, P]),
        (user32, "GetDC", P, [w.HWND]), (user32, "ReleaseDC", I, [w.HWND, P]), (user32, "DestroyWindow", I, [w.HWND]),
        (user32, "SetLayeredWindowAttributes", I, [w.HWND, w.DWORD, ctypes.c_ubyte, w.DWORD]),
        (gdi32, "CreateCompatibleDC", P, [P]), (gdi32, "SelectObject", P, [P, P]), (gdi32, "DeleteObject", I, [P]), (gdi32, "DeleteDC", I, [P]),
        (gdi32, "CreateDIBSection", P, [P, P, w.UINT, P, P, w.DWORD]), (gdi32, "BitBlt", I, [P, I, I, I, I, P, I, I, w.DWORD]),
        (gdi32, "ChoosePixelFormat", I, [P, P]), (gdi32, "SetPixelFormat", I, [P, I, P]), (gdi32, "SwapBuffers", I, [P]),
        (opengl, "wglCreateContext", P, [P]), (opengl, "wglMakeCurrent", I, [P, P]), (opengl, "wglDeleteContext", I, [P]),
        (opengl, "wglGetProcAddress", P, [ctypes.c_char_p]),
        (opengl, "glTexImage2D", None, [w.UINT, I, I, I, I, I, w.UINT, w.UINT, P]),
        (opengl, "glTexSubImage2D", None, [w.UINT, I, I, I, I, I, w.UINT, w.UINT, P])):
    f = getattr(lib, name)
    f.restype, f.argtypes = gives, takes
GL_2D, GL_BGRA, GL_BYTES = 0x0DE1, 0x80E1, 0x1401


class Class(ctypes.Structure):
    _fields_ = [("style", w.UINT), ("proc", PROC), ("a", I), ("b", I), ("inst", w.HINSTANCE), ("icon", w.HICON),
                ("cursor", w.HANDLE), ("brush", w.HBRUSH), ("menu", w.LPCWSTR), ("name", w.LPCWSTR)]


class Pixels(ctypes.Structure):  # PIXELFORMATDESCRIPTOR
    _fields_ = [("size", w.WORD), ("version", w.WORD), ("flags", w.DWORD), ("kind", ctypes.c_ubyte), ("color", ctypes.c_ubyte),
                ("rgb", ctypes.c_ubyte * 6), ("alpha", ctypes.c_ubyte), ("rest", ctypes.c_ubyte * 9), ("masks", w.DWORD * 3)]


class Behind(ctypes.Structure):  # DWM_BLURBEHIND
    _fields_ = [("flags", w.DWORD), ("on", w.BOOL), ("region", P), ("max", w.BOOL)]


_class = Class(style=0x20, proc=PROC(lambda *a: user32.DefWindowProcW(*a)), name="HypeWave")
user32.RegisterClassW(ctypes.byref(_class))
SHADER = """#version 130
uniform sampler2D screen;
uniform vec2 size, origin;     // in screen pixels, from the top left corner of this screen
uniform float front, fade, t;
out vec4 color;

void main() {
    vec2 at = vec2(gl_FragCoord.x, size.y - gl_FragCoord.y), d = at - origin;
    float far = max(length(d), 1.0), turn = atan(d.y, d.x);
    // The line of the wave sways, so that it looks like water and not like a drawn circle.
    float bent = far + 26.0 * sin(turn * 3.0 + t * 2.0) + 15.0 * sin(turn * 7.0 - t * 3.1) + 9.0 * sin(at.x * 0.011 + at.y * 0.008 + t * 4.0);
    float x = front - bent;    // how long ago it passed, in pixels
    float swell = smoothstep(-320.0, 120.0, x) * exp(-max(x, 0.0) / 460.0) * fade;
    float phase = x * 0.0150;
    float high = sin(phase) * swell, slope = cos(phase) * swell;
    vec2 way = d / far;
    vec2 shift = way * slope * 11.0 + vec2(-way.y, way.x) * high * 3.0;
    // Everything on the screen is seen through the moving water, with a hint of colour at the crests.
    vec3 seen = vec3(texture(screen, (at - shift * 1.03) / size).r, texture(screen, (at - shift) / size).g, texture(screen, (at - shift * 0.97) / size).b);
    vec3 tint = mix(vec3(0.50, 0.89, 1.0), vec3(0.23, 0.44, 1.0), 0.5 + 0.5 * sin(turn * 2.0 + far * 0.004));
    float shade = dot(way, normalize(vec2(-0.5, -0.86))) * slope;
    seen += max(shade, 0.0) * 0.07 + pow(max(high, 0.0), 3.0) * tint * 0.07;
    seen *= 1.0 - max(-shade, 0.0) * 0.10;
    float there = smoothstep(0.0, 0.035, swell);
    color = vec4(clamp(seen, 0.0, 1.0) * there, there);
}"""


VERTEX = """#version 130
void main() { gl_Position = vec4(gl_VertexID == 1 ? 3.0 : -1.0, gl_VertexID == 2 ? 3.0 : -1.0, 0.0, 1.0); }"""


def refresh(x, y):
    """How often a second the screen at this place shows a new picture."""
    try:
        name = win32api.GetMonitorInfo(win32api.MonitorFromPoint((x, y), 2))["Device"]
        return max(30, win32api.EnumDisplaySettings(name, -1).DisplayFrequency)
    except Exception:
        return 60


def gl(name, gives, *takes):
    at = opengl.wglGetProcAddress(name.encode())
    if not at:
        raise RuntimeError("the graphics card does not know " + name)
    return ctypes.WINFUNCTYPE(gives, *takes)(at)


class Sheet:
    """One screen: what is on it, seen through the wave. Everything here belongs to one thread."""

    def __init__(self, box, origin):
        x, y, right, bottom = box
        self.x, self.y, self.wide, self.high = x, y, right - x, bottom - y - 1  # a full cover would count as a full-screen program
        # layered, clicks go through, on top, not in the task bar, never active
        self.h = user32.CreateWindowExW(0x80000 | 0x20 | 0x8 | 0x80 | 0x8000000, "HypeWave", safety.PET, 0x80000000, x, y, self.wide,
                                        self.high, None, None, None, None)
        user32.SetWindowDisplayAffinity(w.HWND(self.h), 0x11)
        user32.SetLayeredWindowAttributes(self.h, 0, 255, 2)
        nothing = gdi32.CreateRectRgn(0, 0, -1, -1)
        dwm.DwmEnableBlurBehindWindow(w.HWND(self.h), ctypes.byref(Behind(3, True, nothing, False)))  # its alpha counts
        gdi32.DeleteObject(nothing)
        self.dc = user32.GetDC(self.h)
        self.rate = refresh(self.x, self.y)
        f = Pixels(ctypes.sizeof(Pixels), 1, 0x4 | 0x20 | 0x1 | 0x8000, 0, 32, alpha=8)
        gdi32.SetPixelFormat(self.dc, gdi32.ChoosePixelFormat(self.dc, ctypes.byref(f)), ctypes.byref(f))
        self.gl = opengl.wglCreateContext(self.dc)
        if not opengl.wglMakeCurrent(self.dc, self.gl):
            raise RuntimeError("no graphics card")
        self._program()
        gl("wglSwapIntervalEXT", I, I)(1)  # in step with the screen

        class Head(ctypes.Structure):
            _fields_ = [("size", w.DWORD), ("w", w.LONG), ("h", w.LONG), ("planes", w.WORD), ("bits", w.WORD), ("rest", w.DWORD * 6)]
        self.bits, self.seen = P(), gdi32.CreateCompatibleDC(None)
        self.bitmap = gdi32.CreateDIBSection(self.seen, ctypes.byref(Head(40, self.wide, -self.high, 1, 32)), 0, ctypes.byref(self.bits), None, 0)
        self.old = gdi32.SelectObject(self.seen, self.bitmap)
        opengl.glGenTextures(1, ctypes.byref(w.UINT()))
        opengl.glBindTexture(GL_2D, 1)
        for what, how in ((0x2801, 0x2601), (0x2800, 0x2601), (0x2802, 0x812F), (0x2803, 0x812F)):  # smooth, and no wrapping round
            opengl.glTexParameteri(GL_2D, what, how)
        opengl.glTexImage2D(GL_2D, 0, 0x8058, self.wide, self.high, 0, GL_BGRA, GL_BYTES, None)
        opengl.glViewport(0, 0, self.wide, self.high)
        self.set["size"](self.wide, self.high), self.set["origin"](origin[0] - x, origin[1] - y)

    def _program(self):
        make, source, build = gl("glCreateShader", w.UINT, w.UINT), gl("glShaderSource", None, w.UINT, I, P, P), gl("glCompileShader", None, w.UINT)
        add, program = gl("glAttachShader", None, w.UINT, w.UINT), gl("glCreateProgram", w.UINT)()
        for kind, text in ((0x8B31, VERTEX), (0x8B30, SHADER)):
            s = make(kind)
            source(s, 1, ctypes.byref(ctypes.c_char_p(text.encode())), None)
            build(s)
            add(program, s)
        gl("glLinkProgram", None, w.UINT)(program)
        fine = I()
        gl("glGetProgramiv", None, w.UINT, w.UINT, P)(program, 0x8B82, ctypes.byref(fine))
        if not fine.value:
            raise RuntimeError("the wave could not be built")
        gl("glUseProgram", None, w.UINT)(program)
        where, one = gl("glGetUniformLocation", I, w.UINT, ctypes.c_char_p), gl("glUniform1f", None, I, ctypes.c_float)
        two = gl("glUniform2f", None, I, ctypes.c_float, ctypes.c_float)
        self.set = {n: (lambda *v, f=two if n in ("size", "origin") else one, at=where(program, n.encode()): f(at, *v))
                    for n in ("size", "origin", "front", "fade", "t")}

    def take(self):
        """What is on the screen now. Hype's own windows are not in it."""
        dc = user32.GetDC(None)
        gdi32.BitBlt(self.seen, 0, 0, self.wide, self.high, dc, self.x, self.y, 0x00CC0020)
        user32.ReleaseDC(None, dc)
        gdi32.GdiFlush()
        opengl.glTexSubImage2D(GL_2D, 0, 0, 0, self.wide, self.high, GL_BGRA, GL_BYTES, self.bits)

    def draw(self, front, fade, t):
        """Returns when the screen has taken it."""
        self.set["front"](front), self.set["fade"](fade), self.set["t"](t)
        opengl.glDrawArrays(4, 0, 3)
        gdi32.SwapBuffers(self.dc)

    def show(self):
        user32.ShowWindow(w.HWND(self.h), 8)  # without taking the focus
        own_on_top()

    def hide(self):
        user32.ShowWindow(w.HWND(self.h), 0)

    def close(self):
        opengl.wglMakeCurrent(None, None), opengl.wglDeleteContext(self.gl)
        user32.ReleaseDC(self.h, self.dc), user32.DestroyWindow(self.h)
        gdi32.SelectObject(self.seen, self.old), gdi32.DeleteObject(self.bitmap), gdi32.DeleteDC(self.seen)


def own_on_top():
    """The dragon and its words stay above the water."""
    kind = ctypes.WINFUNCTYPE(ctypes.c_int, w.HWND, w.LPARAM)
    text, mine, pid, own = ctypes.create_unicode_buffer(64), [], w.DWORD(), ctypes.windll.kernel32.GetCurrentProcessId()

    def each(h, _):
        user32.GetWindowThreadProcessId(w.HWND(h), ctypes.byref(pid))
        if pid.value == own and user32.IsWindowVisible(w.HWND(h)):
            user32.GetClassNameW(w.HWND(h), text, 64)
            if text.value != "HypeWave":
                mine.append(h)
        return 1
    user32.EnumWindows(kind(each), 0)
    for h in reversed(mine):
        if user32.GetWindowLongW(w.HWND(h), -20) & 8:  # those that are always on top anyway
            user32.SetWindowPos(w.HWND(h), w.HWND(-1), 0, 0, 0, 0, 0x4000 | 0x13)


def screens():
    out = []
    kind = ctypes.WINFUNCTYPE(ctypes.c_int, w.HANDLE, w.HDC, ctypes.POINTER(w.RECT), w.LPARAM)
    user32.EnumDisplayMonitors(None, None, kind(lambda m, dc, r, d: out.append((r[0].left, r[0].top, r[0].right, r[0].bottom)) or 1), 0)
    return out


class Wave:
    OUT, BACK = 1.6, 1.15  # seconds
    TAIL = 1300            # pixels until the water behind the front is calm

    def __init__(self):
        self.on = False
        self.origin = (0, 0)
        self.turned = 0.0, 0.0  # when it last changed its mind, and how far it was then
        self.change = threading.Condition()
        self.threads = []
        self.gaps = []     # (rate, seconds between two pictures), for the tests
        self.wrong = None  # what kept it from being drawn

    @staticmethod
    def unwelcome():
        """A game that has the whole screen for itself."""
        state = I()
        ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state))
        return state.value == 3

    def far(self, now):
        """0: calm and nothing to see. 1: the wave has passed over everything."""
        since, start = self.turned
        return min(1.0, start + (now - since) / self.OUT) if self.on else max(0.0, start - (now - since) / self.BACK)

    def go(self, on, origin=None):
        if on == self.on:
            return
        with self.change:
            now = time.perf_counter()
            running = [t for t in self.threads if t.is_alive()]
            start = self.far(now) if running else 0.0
            if origin and not running:
                self.origin = origin
            self.on, self.turned = on, (now, start)
            self.change.notify_all()
            if not on or running:
                return
            boxes = screens()
            self.reach = max(math.hypot(x - self.origin[0], y - self.origin[1])
                             for a, b, c, d in boxes for x in (a, c) for y in (b, d)) + self.TAIL
            self.ready = threading.Barrier(len(boxes), action=lambda: setattr(self, "turned", (time.perf_counter(), 0.0)))
            self.threads = [threading.Thread(target=self._run, args=(box,), daemon=True) for box in boxes]
            for t in self.threads:
                t.start()

    def _run(self, box):
        user32.SetThreadDpiAwarenessContext(P(-4))
        sheet = None
        try:
            sheet = Sheet(box, self.origin)
            sheet.take()
            self.ready.wait(2)  # all screens together
            self._play(sheet)
        except Exception as e:
            self.wrong = e  # only decoration: it must never get in the way of the work
            self.ready.abort()
        finally:
            if sheet:
                sheet.close()

    def _play(self, sheet):
        msg, tick = w.MSG(), 1 / sheet.rate
        clock = born = last = time.perf_counter()
        shown, still = False, False
        patience, _ = sys.getswitchinterval(), sys.setswitchinterval(0.001)  # the drawing never waits long for the rest of Hype
        try:
            while True:
                while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                    user32.DispatchMessageW(ctypes.byref(msg))
                now = time.perf_counter()
                if not still and shown:
                    self.gaps = self.gaps[-800:] + [(sheet.rate, now - last)]
                last = now
                # Even steps, one for each refresh of the screen, however unevenly this thread is woken.
                clock += tick * max(1, round((now - clock) / tick))
                clock = now if abs(now - clock) > 3 * tick else clock
                t = self.far(clock)
                if t == 0.0 and not self.on:
                    return
                if t == 1.0:  # it has passed, so nothing stays on the screen until the way back
                    sheet.hide()
                    shown, still = False, True
                    with self.change:
                        if self.on:
                            self.change.wait(0.1)  # and its window keeps answering Windows
                    clock = time.perf_counter()
                    continue
                if still:  # on the way back, with the screen as it is now
                    sheet.take()
                    still = False
                p = t * t * (3 - 2 * t) * 0.6 + t * 0.4  # gently in and out
                sheet.draw(p * self.reach - 200, min(1.0, t * 4), clock - born)
                if not shown:
                    shown = True
                    sheet.show()
        finally:
            sys.setswitchinterval(patience)
