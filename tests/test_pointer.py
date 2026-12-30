"""The Mac-style pointer comes when work starts, and the user's own comes back afterwards. Changes the look of the pointer for a second."""
import ctypes
import ctypes.wintypes as w
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from PySide6.QtWidgets import QApplication
from fastpc import win
from pet import pointer

qt = QApplication([])
u, g = pointer.user32, ctypes.WinDLL("gdi32")
u.LoadCursorW.restype, u.LoadCursorW.argtypes = w.HANDLE, [w.HANDLE, ctypes.c_void_p]
u.DrawIconEx.argtypes = [w.HDC, ctypes.c_int, ctypes.c_int, w.HANDLE, ctypes.c_int, ctypes.c_int, w.UINT, w.HANDLE, w.UINT]
g.CreateCompatibleDC.restype, g.CreateCompatibleDC.argtypes = w.HDC, [w.HDC]
g.CreateDIBSection.restype, g.CreateDIBSection.argtypes = w.HANDLE, [w.HDC, ctypes.c_void_p, w.UINT, ctypes.c_void_p, w.HANDLE, w.DWORD]
g.SelectObject.argtypes = [w.HDC, w.HANDLE]
g.DeleteDC.argtypes = [w.HDC]
bad = 0


def looks():
    out = []
    for n in pointer.SHAPES:
        dc, bits, info = g.CreateCompatibleDC(None), ctypes.c_void_p(), win._Info(40, 64, -64, 1, 32)
        b = g.CreateDIBSection(dc, ctypes.byref(info), 0, ctypes.byref(bits), None, 0)
        g.SelectObject(dc, b)
        ctypes.memset(bits, 0x80, 64 * 64 * 4)
        u.DrawIconEx(dc, 0, 0, u.LoadCursorW(None, n), 0, 0, 0, None, 3)
        g.GdiFlush()
        out.append(ctypes.string_at(bits, 64 * 64 * 4))
        g.DeleteDC(dc), pointer.gdi32.DeleteObject(b)
    return out


def check(name, ok):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name)


pointer.take_off()
own, busy = looks(), [False]
p = pointer.Pointer(lambda: busy[0])
p.timer.stop()  # step by step here
real, win.ACTING = win.ACTING, win.Flag("ActingPointerTest")
try:
    p.tick()
    check("nothing changes while it rests", looks() == own)
    win.ACTING.set(), p.tick()
    now = looks()
    check("arrow, text and link pointer change while it works", all(a != b for a, b in zip(now, own)))
    busy[0] = True
    win.ACTING.reset(), p.tick()
    check("it stays while Claude thinks", looks() == now)
    busy[0] = False
    p.tick()
    check("the user's own come back when it is over", looks() == own)
    gdi = u.GetGuiResources
    gdi.argtypes = [w.HANDLE, w.DWORD]
    me = ctypes.windll.kernel32.GetCurrentProcess
    me.restype = w.HANDLE
    before = gdi(me(), 0)
    t = time.perf_counter()
    for _ in range(50):
        pointer.put_on(), pointer.take_off()
    check(f"no leak, {(time.perf_counter() - t) * 20:.1f} ms a change", gdi(me(), 0) <= before + 3)
    check("still the user's own", looks() == own)
finally:
    pointer.take_off()
print("ALL PASSED" if not bad else f"{bad} FAILED")
sys.exit(bool(bad))
