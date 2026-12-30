"""Spoken requests on a harmless page in a throw-away Brave window, through the whole pet and Sonnet.

Sentences go in as if heard. Uses your plan, not the microphone. Hands off the PC for a minute.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import who
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from fastpc import launch, uia, win
from pet import app as pet_app

page = """<title>{t}</title><body style="font:20px sans-serif"><h1>{t}</h1>
<input type=range min=0 max=100 value=10 aria-label="Volume" style="width:300px" oninput="v.textContent='vol '+this.value"> <span id=v></span><br>
<button onclick="o.textContent='subscribed'">Subscribe</button><br>
<input aria-label="Add a comment" id=c> <button onclick="o.textContent='commented '+c.value">Comment</button><p id=o></p>"""
tmp = Path(tempfile.mkdtemp())
for n, t in (("one", "Page One"), ("two", "Page Two")):
    (tmp / f"{n}.html").write_text(page.format(t=t), encoding="utf-8")
proc = subprocess.Popen([launch.browser_path("brave"), f"--user-data-dir={tmp / 'profile'}", "--no-first-run",
                         "--no-default-browser-check", "--disable-sync", "--force-renderer-accessibility",
                         "--window-size=1100,850", (tmp / "one.html").as_uri(), (tmp / "two.html").as_uri()])
LOG = Path(__file__).parent.parent / "actions.log"
skip = len(LOG.read_text(encoding="utf-8").splitlines())
pet_app.Memory.DIR = tmp / "memory"  # never the real one
qt = QApplication([])
a = pet_app.App(qt)
a.mode, a.ears._ensure = "auto", lambda: None  # no microphone
a.ears.always = True
a.pet.show()
for w in (a.pet, a.chat.popup):
    pet_app.hide_from_capture(w)
a.main.warm()
h, t0, stage, asked_at, bad = 0, 0.0, -1, 0, 0
read = lambda: " ".join(n.name + " " + n.value for n in uia.read_window(h) if n.kind in ("text", "tab"))


def vol():
    import re
    m = re.search(r"\bvol (\d+)", read())
    return int(m[1]) if m else -1


ASK = [("make the volume on this page half", lambda: 44 <= vol() <= 56),
       ("no I want it full", lambda: vol() >= 95),
       ("subscribe to it", lambda: "subscribed" in read()),
       ("post a comment that says great video", lambda: "commented great video" in read().lower()),
       ("close page one", lambda: "Page One" not in read() and "Page Two" in read())]


def step():
    global h, t0, stage, asked_at, bad
    if stage < 0:
        h = next((x for x in win.top_windows() if win.win32gui.GetWindowText(x).startswith(("Page One", "Page Two"))), 0)
        if h and time.perf_counter() - start > 5:
            stage = 0
            win.bring_front(h)
            return
    elif a.confirming and "great video" in a.confirming[1].lower() and not asked_at:
        asked_at = time.perf_counter()
        print("      asks:", a.confirming[1].replace("\n", " "), "-> yes", flush=True)
        a.on_heard("yes")
    elif t0 and not a.busy and (a.last or a.did) and time.perf_counter() - t0 > 0.6 and not a.hands.jobs.qsize():
        ok = ASK[stage][1]()
        if not ok and time.perf_counter() - t0 < 4 and not a.asking:
            return
        bad += not ok
        print("PASS" if ok else "FAIL", f"{time.perf_counter() - t0:.1f}s", repr(ASK[stage][0]), "->",
              a.chat.lines[-1][1] if a.chat.lines[-1][0] == "pet" else [x[1] for x in a.chat.lines[-3:]], flush=True)
        t0, stage = 0.0, stage + 1
        if stage == len(ASK):
            finish()
    elif not t0:
        if win.foreground() != h:  # never talk to a window of the user's
            print("SKIPPED: another window is in front")
            finish()
        t0, a.last, a.did = time.perf_counter(), None, []
        a.on_heard(ASK[stage][0])


def finish():
    a.pointer.stop()
    for b in (a.brain, a.deep, a.judge, a.learner, a.watcher):
        b.stop()
    subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    print("ALL PASSED" if not bad and stage == len(ASK) else f"{bad} FAILED, reached {stage} of {len(ASK)}")
    for line in LOG.read_text(encoding="utf-8").splitlines()[skip:]:
        d = json.loads(line)
        print("  ", d["t"][11:], d["tool"], d["ms"], json.dumps(d["args"], ensure_ascii=False)[:230], "|", d["result"][:110])
    time.sleep(0.5)
    shutil.rmtree(tmp, ignore_errors=True)
    sys.stdout.flush()
    os._exit(0)


start = time.perf_counter()
timer = QTimer(timeout=step, interval=60)
timer.start()
QTimer.singleShot(75000, lambda: (print("TIMEOUT"), finish()))
qt.exec()
