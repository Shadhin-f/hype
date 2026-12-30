"""Live test on a harmless practice window. Keep hands off the mouse for about 20 seconds."""
import ctypes
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from fastpc import safety, win
from fastpc.agent import Agent

safety.BLOCKED_APPS.discard("powershell.exe")  # this test only: it hosts the practice window
asked = []


def fake_ask(what, h):
    asked.append(what)
    raise safety.Refused("test says no: " + what)


def wait_idle(secs=4, limit=75):
    """Start only when the user has left the mouse and keyboard alone for a moment."""
    class LII(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint), ("tick", ctypes.c_uint)]
    i = LII(8, 0)
    for _ in range(limit * 4):
        win.user32.GetLastInputInfo(ctypes.byref(i))
        if win.kernel32.GetTickCount() - i.tick > secs * 1000:
            return
        time.sleep(0.25)
    print("SKIPPED: the PC is in use")
    sys.exit(3)


wait_idle()
win.HOLD = win.Flag("HoldTest")  # a running Hype clears the real one
safety.ask = fake_ask
win.INPUTS.start()
bad = 0


def check(name, ok, detail=""):
    global bad
    if not ok and "the user took over" in str(detail):
        print("INTERRUPTED: the user started using the PC, so the test stopped")
        sys.exit(3)
    bad += not ok
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"\n     {detail}"))


proc = subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                         str(Path(__file__).with_name("form.ps1"))], creationflags=0x08000000)
try:
    a = Agent()
    for _ in range(100):
        if any("FastPC Practice" in win.win32gui.GetWindowText(h) for h in win.top_windows()):
            break
        time.sleep(0.1)
    t = time.perf_counter()
    s = a.look("FastPC Practice")
    print(s, f"\n[{len(s)} chars, {(time.perf_counter() - t) * 1000:.0f}ms]\n")
    ident = lambda name: int(re.search(rf'^\+?~?(\d+) \w+ "{name}"', s, re.M)[1])
    name, typ, urgent, create = (ident(x) for x in ("Customer", "Type", "Urgent", "Create"))
    slow, delete, details, secret = (ident(x) for x in ("Load slowly", "Delete all", "Details", "Secret"))
    check("password value never shown", "hidden-value" not in s and "(password)" in s, s)

    r = a.act(f'set {name} "Zoë Co #1"\npick {typ} "PDF"\nclick {urgent}\nclick {create}\n'
              'expect "Created: Zoë Co #1 / PDF / urgent=True"')
    print(r, "\n")
    check("5-step batch", r.startswith("ok 5/5"), r)
    check("second result is only changes", "changes:" in r, r)

    r = a.act(f'click {slow}\nexpect "Slow load finished" 3')
    check("waits for slow content", r.startswith("ok"), r)
    r = a.act(f'click {delete}\nclick {create}')
    check("risky button asks and stops", r.startswith("REFUSED at step 1") and asked, r)
    check("risky button was not pressed", not a.visible_text("EVERYTHING DELETED"))
    r = a.act(f'set {secret} "x"')
    check("password field refused", r.startswith("REFUSED"), r)
    r = a.act(f'click {details}')
    check("dialog is followed", "FastPC Dialog" in r and "Some details" in r, r)
    r = a.act(f'key esc\ngone "Some details"')
    check("dialog closes", r.startswith("ok"), r)
    r = a.act(f'click {name}\nkey ctrl+a\ntype "typed by keys"\nexpect "typed by keys"')
    check("keyboard typing", r.startswith("ok"), r)
    r = a.act(f'click 9999\nclick {create}')
    check("stops at first failure", r.startswith("FAILED at step 1"), r)
    # ---- quick runs and held keys
    s = a.look(full=True)
    pad = next(n for n in a.last_scan if n.name == "Canvas") if any(n.name == "Canvas" for n in a.last_scan) else None
    x0, y0, x1, y1 = win.rect(a.hwnd)
    a.shot = (0, 0, 1, a.hwnd)  # places in screen pixels
    left, top = x0 + 60, y1 - 250
    spots = [(left + 60 * i, top + 50 * j) for j in range(2) for i in range(5)]
    marks = "\n".join(f'drag {x},{y} {x + 30},{y + 25}' for x, y in spots)
    slow = a.act("\n".join(f'click @{x},{y} "canvas"' for x, y in spots[:5]) + '\nexpect "Marks 5 with shift 0"')
    t = time.perf_counter()
    r = a.act(f"still\n{marks}\nkeydown shift\n{marks}\nkeyup shift\nmoving\nexpect \"Marks 25 with shift 10\"")
    took = (time.perf_counter() - t) * 1000
    print(f"5 clicks one by one: {slow.splitlines()[0]}; 20 drags in a quick run: {took:.0f} ms")
    check("20 drags in a quick run, half of them with shift", r.startswith("ok"), r)
    check("in under 4 seconds", took < 4000, took)
    check("no key stays pressed", not win.held_keys())
    a.act(f'click {create}')
    r = a.act('holdkey w 1.2\nexpect "Key W held 1.2 s"')
    check("a key can be held", r.startswith("ok"), r)
    r = a.act('keydown shift\nclick "Nowhere"')
    check("a failed plan lets go of its keys", r.startswith("FAILED") and not win.held_keys() and not win.user32.GetAsyncKeyState(0x10) & 0x8000, r)
    r = a.act(f'click {name}\nkey tab\nholdkey x 0.2')
    check("no letters into a password field", r.startswith("REFUSED"), r)

    # ---- stopping in the middle
    for what, plan in (("a held key", "holdkey w 8"), ("a quick run", "still\n" + "\n".join([marks] * 6)), ("waiting", 'expect "never" 20'),
                       ("scrolling", f"scroll {spots[0][0]},{spots[0][1]} down 50")):
        a.act(f'click {create}')
        win.INPUTS.born, out = win.cuts(), []
        th = threading.Thread(target=lambda: (win.comtypes_init(), out.append(a.act(plan))) if hasattr(win, "comtypes_init") else out.append(a.act(plan)))
        th.start()
        time.sleep(0.12 if what == "scrolling" else 0.7)
        t = time.perf_counter()
        win.cut()
        while (win.ACTING.is_set() or win.held_keys()) and time.perf_counter() - t < 3:
            time.sleep(0.001)
        took = (time.perf_counter() - t) * 1000
        th.join(5)
        print(f"stopped {what} after {took:.0f} ms")
        check(f"stops {what} at once", took < 120 and out and out[0].startswith("STOPPED"), (took, out))
        win.INPUTS.born = None
    a.act(f'set {name} "typed by keys"')
    r = a.act('click "Create"\nexpect "Created: typed by keys"')
    check("press a button by name", r.startswith("ok"), r)
    r = a.act('click "Nothing like this"')
    check("unknown name fails cleanly", "no control named" in r, r)
    r = a.act("key win+r")
    check("Windows-key shortcut refused", r.startswith("REFUSED"), r)
    a.look("FastPC Practice")
    jpg, note = a.see()
    check("picture", len(jpg) > 2000, note)
    x, y = a.nodes[create].refresh().center()
    left, top, scale, _ = a.shot
    r = a.act(f'click @{(x - left) / scale:.0f},{(y - top) / scale:.0f}\nexpect "Created: typed by keys"')
    check("click a point in the picture", r.startswith("ok"), r)

    a.see()
    left, top, scale, h = a.shot
    r0 = win.rect(h)
    at = lambda dx, dy: f"{(r0[0] + dx - left) / scale:.0f},{(r0[1] + dy - top) / scale:.0f}"
    r = a.act(f'drag {at(80, 380)} {at(280, 430)}\nexpect "Dragged"')
    check("click, hold and drag", r.startswith("ok") and "Dragged 200 50" in r, r)
    r = a.act(f'hold {at(150, 400)} 0.8\nexpect "Held"')
    check("click and hold", r.startswith("ok"), r)
    r = a.act(f'click "Customer"\nscroll {at(150, 400)} down 2\nexpect "Wheel -"')
    check("scroll at a place", r.startswith("ok"), r)
    r = a.act("drag 5,5 5000,5000")
    check("drag outside the window refused", "outside the window" in r, r)

    # planning ahead
    r = a.act('if "No such banner" click "Delete all"\nclick "Nope" || click "Create"\nexpect "Created"')
    check("if and || steps", r.startswith("ok 3/3"), r)
    r = a.act(f'click @5,400')
    check("a place must be named", "say what is there" in r or r.startswith("ok"), r)

    # the user joins in while steps are running
    def soon(secs, *fns):
        def go():
            time.sleep(secs)
            for f in fns:
                f()
                time.sleep(0.05)
        threading.Thread(target=go, daemon=True).start()

    nudge = lambda: win.user32.mouse_event(0x0001, 60, 60, 0, 0)  # unmarked input looks like the user's
    slow_job = 'click "Load slowly"\nexpect "Slow load finished" 6\nclick "Create"\nexpect "Created"'
    soon(0.3, nudge, nudge, nudge)
    t = time.perf_counter()
    r = a.act(slow_job)
    check(f"a mouse nudge only makes it wait ({time.perf_counter() - t:.1f}s)", r.startswith("ok 4/4"), r)
    tap = lambda: (win.user32.keybd_event(0x7C, 0, 0, 0), win.user32.keybd_event(0x7C, 0, 2, 0))  # F13
    soon(0.3, *[lambda: (tap(), time.sleep(0.2))] * 5)
    t = time.perf_counter()
    r = a.act(slow_job)
    took = time.perf_counter() - t
    check(f"typing makes it wait, then it goes on by itself ({took:.1f}s)", r.startswith("ok 4/4") and took > 2, r)
    soon(0.0, tap)
    time.sleep(0.1)
    t = time.perf_counter()
    r = a.act('click "Customer"\ntype "after you"\nexpect "after you"')
    check("does not start while the user is typing", r.startswith("ok") and time.perf_counter() - t > 0.8, r)
    a.see()
    left, top, scale, h = a.shot
    r0 = win.rect(h)
    soon(0.45, nudge, nudge, nudge)
    r = a.act(f'drag {at(80, 380)} {at(280, 380)} {at(80, 430)} {at(280, 430)} {at(80, 380)} {at(280, 430)}')
    check("a drag that the user disturbs is reported, not hidden", r.startswith("FAILED") and "drag" in r, r)
    t = time.perf_counter()
    r = a.act('click "No such button"\nelse:\nclick "Nor this one"\nelse:\nclick "Customer"\ntype "plan c"\nexpect "plan c"')
    check(f"second and third plan follow at once ({time.perf_counter() - t:.1f}s)", r.startswith("ok") and "with plan C" in r, r)
    r = a.act('wait 0.4\nwindow min "FastPC Practice"')
    h = a.find_window("FastPC Practice")
    time.sleep(0.3)
    check("minimised and it stays that way", "is minimised" in r and win.win32gui.IsIconic(h), r)
    a.act('focus "FastPC Practice"')
    win.INPUTS.born = win.cuts()
    soon(0.3, win.cut)
    t = time.perf_counter()
    r = a.act(slow_job)
    check(f"a new request stops it ({(time.perf_counter() - t - 0.3) * 1000:.0f}ms)",
          r.startswith("STOPPED") and time.perf_counter() - t < 0.8, r)
    time.sleep(2.5)  # the slow button of the job above still has to finish
    win.INPUTS.born = win.cuts()
    win.HOLD.set()
    soon(1.0, win.HOLD.reset)
    t = time.perf_counter()
    r = a.act('click "Create"\nexpect "Created"')
    check("waits while the user is speaking", r.startswith("ok") and time.perf_counter() - t > 0.9, r)
    win.INPUTS.born = None
    text, jpg = a.snapshot()
    check("snapshot of the front window", "FastPC Practice" in text and jpg and len(jpg) > 2000, text[:80])
    win.INPUTS.locked = True
    r = a.act(f"click {create}")
    check("lock stops everything", r.startswith("STOPPED after 0/1"), r)
    win.INPUTS.locked = False
    safety.BLOCKED_APPS.add("powershell.exe")
    r = a.act(f"click {create}")
    check("blocked app refused", r.startswith("REFUSED"), r)
finally:
    subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
print("\nALL PASSED" if not bad else f"\n{bad} FAILED")
sys.exit(bool(bad))
