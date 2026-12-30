"""A complex task with the real mouse: Sonnet looks, Opus decides. Draws in Paint and saves nothing. Uses your plan."""
import ctypes
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import who
import psutil
from PySide6.QtCore import QCoreApplication, QTimer
from pet.brain import Brain

before = {p.pid for p in psutil.process_iter(["name"]) if (p.info["name"] or "").lower() == "mspaint.exe"}
if before:
    sys.exit("SKIPPED: Paint is already open, and this test would draw in it")


class LII(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint), ("tick", ctypes.c_uint)]


i = LII(8, 0)
for _ in range(160):
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(i))
    if ctypes.windll.kernel32.GetTickCount() - i.tick > 4000:
        break
    time.sleep(0.25)
else:
    sys.exit("SKIPPED: the PC is in use")
app = QCoreApplication([])
b = Brain(who.plan, eyes=who.hands)
t0 = time.perf_counter()
stamp = lambda: f"{time.perf_counter() - t0:5.1f}s"
b.working.connect(lambda s, moves: print(stamp(), s, moves, flush=True))
b.done.connect(lambda r, s: (print(stamp(), "REPLY", r, "\n", json.dumps(
    {"turns": s["turns"], **{k: v for k, v in (s["usage"] or {}).items() if k.endswith("tokens")}})), app.quit()))
b.failed.connect(lambda w: (print(stamp(), "FAILED", w), app.quit()))
QTimer.singleShot(150000, lambda: (print("TIMEOUT"), app.quit()))
b.ask("Open Paint and draw a simple house: a square with a triangle roof and a door. Do not save it.")
app.exec()
if len(sys.argv) > 1:  # keep a picture of the result
    from fastpc import win
    for h in win.top_windows():
        if win.process(h) == "mspaint.exe":
            win.bring_front(h)
            time.sleep(0.4)
            win.grab(win.rect(h)).convert("RGB").save(sys.argv[1])
b.stop()
for p in psutil.process_iter(["name"]):
    if (p.info["name"] or "").lower() == "mspaint.exe" and p.pid not in before:
        p.kill()  # only the Paint this test opened
