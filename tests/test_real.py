"""Real jobs through the whole pet, with the real mouse and Opus: python tests/test_real.py paint|calc|form|board|game|stop|post|between|files [picture.png]

The requests go in as if they had been heard. Browser jobs run in a throw-away Brave window. Saves nothing in the
programs, uses your plan. HYPE_WITH=claude or chatgpt chooses who thinks. Hands off the PC for about a minute each.
"""
import json
import faulthandler
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ["HYPE_TEST"] = "Real"  # beside a running Hype, not mixed up with it
import psutil
import win32api
from PIL import ImageGrab
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from fastpc import launch, models, uia, win
from pet import app as pet_app

GAME = """<title>Hold Test Game</title><body style="margin:0;background:#123;color:#fff;font:22px sans-serif"><p style="margin:20px">Hold the right arrow key
to run. Stop inside the green field (release the key there). The runner moves 200 pixels a second.</p><div id=f style="position:absolute;left:560px;top:150px;width:160px;height:120px;background:#2a5"></div>
<div id=r style="position:absolute;left:20px;top:190px;width:40px;height:40px;background:#fc3"></div><p id=o style="position:absolute;top:300px;left:20px">at 20</p>
<script>let x=20,on=0,last=0;onkeydown=e=>{if(e.key=='ArrowRight'&&!on){on=1;last=performance.now()}};onkeyup=e=>{if(e.key=='ArrowRight'){on=0;o.textContent=(x>=560&&x<=680)?'WON at '+Math.round(x):'at '+Math.round(x)}};
setInterval(()=>{let n=performance.now();if(on){x+=200*(n-last)/1000;last=n;r.style.left=x+'px'}},8)</script>"""
GROUP = """<title>Garden Friends - group</title><body style="margin:0;font:18px sans-serif;background:#eef"><div style="max-width:760px;margin:24px auto"><h1>Garden Friends</h1>
<p><a href="rules.html">Group rules</a></p><p>Posts that break the rules are removed.</p><textarea id=t aria-label="Write a post" style="width:100%;height:220px;font:17px sans-serif"></textarea>
<p><button onclick="document.title='POSTED'">Publish post</button></p></div>"""
RULES = """<title>Rules - Garden Friends</title><body style="font:18px sans-serif;max-width:760px;margin:24px auto"><h1>Group rules</h1><ol><li>Every post begins with the tag [MEETUP], [QUESTION] or [SHOW].</li>
<li>No exclamation marks.</li><li>No more than 60 words.</li><li>End with your town in brackets, for example (Leeds).</li></ol>"""
JOBS = {
    "post": ("write a friendly post in this group that we meet on saturday at 3 pm in the park in York to swap plants. follow the group rules. put it in the box but do not publish it", "group"),
    "between": ("open paint and draw a simple house: walls, a red roof, a door and a yellow sun", None),
    "both": ("read https://policies.python.org/python.org/code-of-conduct/ and write a welcome post of about 100 words for a new python group that fits those rules, with the three most important ones in it. put it into the box on this page, do not publish it", "group"),
    "files": ("make a folder called Hype Test in my documents and put a text file called plan in it with three short ideas for a rainy sunday", None),
    "paint": ("open paint and draw a nice house with a door, two windows and a red roof, a yellow sun and a tree next to it", None),
    "calc": ("open the calculator and work out 348 times 27 plus 15", None),
    "form": ("fill in this form: text Hype was here, choose Two in the dropdown, write a short happy note in the text area, tick the default checkbox, pick a green colour if you can, "
             "and move the range slider to the far right. do not submit it", "https://www.selenium.dev/selenium/web/web-form.html"),
    "board": ("draw a small flow chart on this board: three boxes in a row with the words Idea, Build and Ship in them, and arrows from each box to the next", "https://excalidraw.com"),
    "game": ("win this little game", "game"),
    "stop": ("open paint and draw a big city skyline with at least twelve buildings with many windows", None),
}
name = sys.argv[1]
say, page = JOBS[name]
exe = {"paint": "mspaint.exe", "stop": "mspaint.exe", "calc": "calculatorapp.exe", "between": "mspaint.exe"}.get(name)
running = lambda: {p.pid for p in psutil.process_iter(["name"]) if exe and (p.info["name"] or "").lower() == exe}
if running():
    sys.exit(f"SKIPPED: {exe} is already open")
for _ in range(80):
    if win32api.GetTickCount() - win32api.GetLastInputInfo() > 4000:
        break
    time.sleep(0.25)
else:
    sys.exit("SKIPPED: the PC is in use")

LOG = Path(__file__).parent.parent / "actions.log"
skip = len(LOG.read_text(encoding="utf-8").splitlines())
tmp = Path(tempfile.mkdtemp())
pet_app.Memory.DIR = tmp / "memory"
pet_app.autostart.enable = pet_app.autostart.disable = lambda: None
pet_app.Notice.set_on = lambda self, on: None
brave = None
if page:
    if page == "group":
        (tmp / "group.html").write_text(GROUP, encoding="utf-8"), (tmp / "rules.html").write_text(RULES, encoding="utf-8")
        page = (tmp / "group.html").as_uri()
    if page == "game":
        (tmp / "game.html").write_text(GAME, encoding="utf-8")
        page = (tmp / "game.html").as_uri()
    brave = subprocess.Popen([launch.browser_path("brave"), f"--user-data-dir={tmp / 'profile'}", "--no-first-run", "--no-default-browser-check",
                              "--disable-sync", "--force-renderer-accessibility", "--window-size=1300,900", "--window-position=100,40", page])
who = os.environ.get("HYPE_WITH")
if who:  # its own choice of models, without touching the user's
    exe_found = models.codex_exe()
    models.FILE = tmp / "models.json"
    roles = models.usual(dict(claude=who == "claude", chatgpt=who == "chatgpt"))
    models.chosen = lambda: roles
    print("models:", {k: models.name_of(m) for k, m in roles.items()}, flush=True)
FOLDER = Path.home() / "Documents" / "Hype Test"
if name == "files" and FOLDER.exists():
    sys.exit(f"SKIPPED: {FOLDER} is already there")
old_calcs = {p.pid for p in psutil.process_iter(["name"]) if (p.info["name"] or "").lower() == "calculatorapp.exe"}
qt = QApplication([])
a = pet_app.App(qt)
a.ears._ensure = lambda: None
a.pet.show(), a.pet.move(1600, 780)
for x in () if os.environ.get("SHOW_HYPE") else (a.pet, a.chat.popup, a.bars, a.todo):  # SHOW_HYPE: it is in the pictures, too
    pet_app.hide_from_capture(x)
a.main.warm()
t0, first, stopped, waves, end, target = 0.0, 0.0, 0.0, [], 0.0, 0
go = a.wave.go
a.wave.go = lambda on, origin=None: (on != a.wave.on and waves.append((on, round(time.perf_counter() - t0, 2))), go(on, origin))[1]
start = time.perf_counter()


def step():
    global t0, first, stopped, end, target
    now = time.perf_counter()
    if not t0:
        if now - start < (7 if page else 3):
            return
        if page:
            target = next((h for h in win.top_windows() if psutil.pid_exists(win.pid_of(h)) and (
                win.pid_of(h) == brave.pid or str(tmp) in " ".join(psutil.Process(win.pid_of(h)).cmdline()))), 0)
            target and win.bring_front(target)
        t0 = now
        return a.on_heard(say)
    if win.ACTING.is_set() and not first:
        first = max(0.01, now - t0)
    if name == "between" and first and not said_more and now - t0 > first + 3:
        said_more.append(now - t0)
        lists.append(("before", [(x["text"], x["state"]) for x in a.todo.items]))
        a.on_heard("open the calculator and work out 12 times 12")
    rows = [(x["text"], x["state"], x["side"]) for x in a.todo.items]
    if rows and (not lists or lists[-1][1] != rows):
        lists.append((round(now - t0, 1), rows))
    if SHOTS and now - shots[0] > 2.5:
        shots[0] = now
        ImageGrab.grab().save(f"{SHOTS}_{len(list(Path(SHOTS).parent.glob(Path(SHOTS).name + '_*'))):02}.png")
    if name == "stop" and first and not stopped and "drag" in LOG_text() or (name == "stop" and first and not stopped and now - t0 > first + 9):
        if win.ACTING.is_set():
            a.ears.halt.emit(True)  # the first word of it is heard
            stopped = time.perf_counter()
            a.on_heard("stop")
            print(f"the stop itself took {(time.perf_counter() - stopped) * 1000:.0f} ms", flush=True)
            while win.ACTING.is_set() and time.perf_counter() - stopped < 3:
                time.sleep(0.001)
            print(f"{'PASS' if not win.ACTING.is_set() else 'FAIL'} hands off {(time.perf_counter() - stopped) * 1000:.0f} ms after the word", flush=True)
    if (a.busy or a.sending) and now - t0 < 170:
        end = 0.0
        return
    if not end:
        end = now
    if now - end > (4 if stopped else 1.6):
        finish()


LOG_text = lambda: ""
said_more, lists, shots = [], [], [0.0]
SHOTS = os.environ.get("SHOTS", "")  # begin of the names of pictures taken meanwhile


def finish():
    timer.stop()
    lines = [json.loads(x) for x in LOG.read_text(encoding="utf-8").splitlines()[skip:]]
    acts = [x for x in lines if x["tool"] in ("act", "see", "look")]
    steps = sum(len(str(x["args"].get("steps", "")).splitlines()) for x in acts if isinstance(x["args"], dict))
    for x in lines:
        print(" ", x["t"][11:], x["tool"], x["ms"], "ms |", (str(x["args"].get("steps", "")) if isinstance(x["args"], dict) else str(x["args"])).replace("\n", " ; ")[:int(os.environ.get("LONG", 260))],
              "->", x["result"][:140])
    print(f"{name}: first move {first:.1f} s, finished {end - t0:.1f} s, {len(acts)} calls, {steps} steps, {sum(x['ms'] for x in acts) / 1000:.1f} s of it acting; waves {waves}, "
          f"wave trouble {a.wave.wrong}, keys held {win.held_keys()}")
    print("says:", a.chat.lines[-1], a.chat.lines[-2] if len(a.chat.lines) > 1 else "")
    text = ""
    if page and target:
        try:
            text = " ".join(f"{n.name}={n.value}" for n in uia.read_window(target))
        except Exception as e:
            text = str(e)
    elif name == "calc":
        h = next((h for h in win.top_windows() if win.process(h) == exe), 0)
        text = " ".join(n.name for n in uia.read_window(h)) if h else ""
    if name == "game":
        print("PASS" if "WON" in text else "FAIL", "the game", text[-120:])
    if name == "calc":
        print("PASS" if "9,411" in text or "9411" in text else "FAIL", "the sum", text[:200])
    if name == "post":
        body = text[text.find("Write a post="):][:700]
        good = "[MEETUP]" in body and "!" not in body.split("Publish")[0] and "(York)" in body
        print("PASS" if good and "POSTED" not in text else "FAIL", "a post by the rules, not published:", body)
    if name == "both":
        body = text[text.find("Write a post="):].split(" Publish post=")[0]
        print("PASS" if len(body.split()) > 60 and "POSTED" not in text else "FAIL", "the text on the page:", body[:900])
    if name == "files":
        found = {p.name: p.read_text(encoding="utf-8", errors="replace") for p in FOLDER.glob("*")} if FOLDER.is_dir() else {}
        print("PASS" if len(found) == 1 else "FAIL", "the file", found)
        for p in FOLDER.glob("*") if FOLDER.is_dir() else []:  # made by this test a moment ago
            p.unlink()
        FOLDER.is_dir() and FOLDER.rmdir()
    if name == "between":
        print("PASS" if lists and all(x[1] == "done" for x in lists[-1][1]) else "FAIL", "everything on the list was done")
    for at, rows in lists:
        print("  list", at, rows)
    if name == "form":
        print("form:", text[-900:])
    if len(sys.argv) > 2:
        ImageGrab.grab().save(sys.argv[2])
    for b in (a.brain, a.deep, a.judge, a.watcher, a.learner, a.mapper, a.clerk, a.scout):
        b.stop()
    if stopped:
        later = [x for x in LOG.read_text(encoding="utf-8").splitlines()[skip + len(lines):]]
        print("PASS" if not later and not a.busy else "FAIL", "nothing goes on after the stop")
    for p in psutil.process_iter(["name"]) if name == "between" else []:
        if (p.info["name"] or "").lower() == "calculatorapp.exe" and p.pid not in old_calcs:
            p.kill()
    for pid in running():  # what this test opened
        psutil.Process(pid).kill()
    if brave:
        subprocess.run(["taskkill", "/PID", str(brave.pid), "/T", "/F"], capture_output=True)
    a.wave.go(False), a.pointer.stop()
    QTimer.singleShot(1500, lambda: (sys.stdout.flush(), os._exit(0)))


faulthandler.dump_traceback_later(60, exit=False)  # where it hangs, if it does
timer = QTimer(timeout=step, interval=20)
timer.start()
qt.exec()
