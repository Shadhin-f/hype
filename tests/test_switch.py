"""The whole pet with the real mouse: a drawing job in Paint, changed half way, paused and continued.

Commands go in as if they had been heard. Saves nothing. Uses your plan. Hands off the PC for about 2 minutes.
"""
import ctypes
import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import who
import psutil
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from fastpc import win
from pet import app as pet_app

paint = lambda: {p.pid for p in psutil.process_iter(["name"]) if (p.info["name"] or "").lower() == "mspaint.exe"}
if paint():
    sys.exit("SKIPPED: Paint is already open, and this test would draw in it")


class LII(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint), ("tick", ctypes.c_uint)]


i = LII(8, 0)
for _ in range(200):
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(i))
    if ctypes.windll.kernel32.GetTickCount() - i.tick > 4000:
        break
    time.sleep(0.25)
else:
    sys.exit("SKIPPED: the PC is in use")

LOG = Path(__file__).parent.parent / "actions.log"
skip = len(LOG.read_text(encoding="utf-8").splitlines()) if LOG.exists() else 0
pet_app.Memory.DIR = Path(tempfile.mkdtemp())  # never the real memory
pet_app.autostart.enable = pet_app.autostart.disable = lambda: None  # not from a test
pet_app.Notice.set_on = lambda self, on: None
qt = QApplication([])
a = pet_app.App(qt)
a.ears._ensure = lambda: None  # nobody in the room is listened to
shown = []
real_show = a.todo.show_it
a.todo.show_it = lambda: (real_show(), shown.append([(x["text"], x["state"]) for x in a.todo.items]) if not shown or shown[-1] != [(x["text"], x["state"]) for x in a.todo.items] else None, say("list:", " | ".join({"done": "[x] ", "now": "[>] ", "wait": "[ ] "}[x["state"]] + x["text"] for x in a.todo.items)))
a.mode = "auto"
a.pet.show(), pet_app.hide_from_capture(a.pet), pet_app.hide_from_capture(a.chat.popup)
t0 = time.perf_counter()
say = lambda *x: print(f"{time.perf_counter() - t0:5.1f}s", *x, flush=True)
add = a.chat.add
a.chat.add = lambda who, text: (say(who + ":", text[:150]), add(who, text))
a.deep.warm()  # as after hearing the name
stage, cut_at = 0, 0.0


def step():
    global stage, cut_at
    if stage == 0:
        a.on_called()
        a.on_heard("draw a house with a door, two windows and a sun in Paint, do not save it")
        stage = 1
    elif stage == 1 and paint() and win.ACTING.is_set() and ctypes.windll.user32.GetAsyncKeyState(1) & 0x8000:
        say(">>> breaking in while the mouse button is down")
        cut_at = time.perf_counter()
        a.on_heard("make the roof red")
        stage = 2
    elif stage == 2 and not (win.ACTING.is_set() and ctypes.windll.user32.GetAsyncKeyState(1) & 0x8000):
        say(f">>> let go of the mouse after {(time.perf_counter() - cut_at) * 1000:.0f} ms")
        stage = 3
    elif stage == 3 and a.worker and win.ACTING.is_set() and time.perf_counter() - cut_at > 1:
        say(f">>> first action on the new request after {time.perf_counter() - cut_at:.1f} s")
        stage = 4
    elif stage == 4 and not a.busy and a.last:
        say(">>> finished. Left paused:", a.paused)
        finish()


def finish():
    a.pointer.stop()
    timer.stop()
    if len(sys.argv) > 1:
        for h in win.top_windows():
            if win.process(h) == "mspaint.exe":
                win.bring_front(h)
                time.sleep(0.4)
                win.grab(win.rect(h)).convert("RGB").save(sys.argv[1])
    for b in (a.brain, a.deep, a.judge, a.learner, a.watcher, a.clerk, a.scout):
        b.stop()
    for p in paint():
        psutil.Process(p).kill()  # only the Paint this test opened
    print("--- steps")
    for line in LOG.read_text(encoding="utf-8").splitlines()[skip:]:
        d = json.loads(line)
        if "todo" in line and d["args"] and "todo" in d["args"]:
            print("todo:", d["args"].pop("todo"))
        print(d["t"][11:], d["tool"], d["ms"], "ms |", json.dumps(d["args"], ensure_ascii=False)[:420], "|", d["result"][:140])
    sys.stdout.flush()
    os._exit(0)


timer = QTimer(timeout=step, interval=15)
QTimer.singleShot(3500, timer.start)
QTimer.singleShot(110000, lambda: (say("TIMEOUT"), finish()))
qt.exec()
