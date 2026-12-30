"""Whole path: pet brain -> Claude Code (your login) -> PC tools -> Calculator."""
import ctypes
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import who
from PySide6.QtCore import QCoreApplication, Qt, QTimer
from pet.brain import Brain


class LII(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint), ("tick", ctypes.c_uint)]


i = LII(8, 0)
for _ in range(180):
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(i))
    if ctypes.windll.kernel32.GetTickCount() - i.tick > 4000:
        break
    time.sleep(0.25)
else:
    sys.exit("SKIPPED: the PC is in use")

app = QCoreApplication([])
b = Brain(model=sys.argv[1] if len(sys.argv) > 1 else who.hands)
t0 = time.perf_counter()
stamp = lambda: f"{time.perf_counter() - t0:5.1f}s"
b.working.connect(lambda s, moves: print(stamp(), s, moves, flush=True))
b.done.connect(lambda r, s: (print(stamp(), "REPLY", r, "\n", json.dumps(
    {"turns": s["turns"], **{k: v for k, v in (s["usage"] or {}).items() if k.endswith("tokens")}})), app.quit()))
b.failed.connect(lambda w: (print(stamp(), "FAILED", w), app.quit()))
QTimer.singleShot(75000, lambda: (print("TIMEOUT"), app.quit()))
b.ask("Open Calculator and work out 128 times 46. Tell me the result it shows.")
app.exec()
b.stop()
subprocess.run(["taskkill", "/IM", "CalculatorApp.exe", "/F"], capture_output=True)
