"""Sonnet reaches small goals on a page that nobody described, in a throw-away Brave window. Hands off the PC."""
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import who
from fastpc import launch, win
from fastpc.agent import Agent
from fastpc.eyes import Eyes

win.INPUTS.start()
bad = 0


def check(name, ok, detail=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"\n     {str(detail)[:700]}", flush=True)


page = """<title>Night Train</title><body style="font:20px sans-serif"><h1>Night Train tickets</h1>
<div style="display:flex;gap:20px">%s</div><p id=o></p>
<div id=b style="position:fixed;inset:0;background:#0008"><div style="background:#fff;margin:160px auto;width:420px;padding:20px">
We value your privacy <div onclick="b.remove()" style="border:1px solid;padding:8px;margin:8px">Only what is needed</div>
<div onclick="o.textContent='tracked';b.remove()" style="border:1px solid;padding:8px;margin:8px">Accept everything</div></div></div>""" % "".join(
    f'<div style="border:1px solid;padding:20px">{n}<br>{p} euro<br><div onclick="o.textContent=\'chosen {n}\'" '
    f'style="background:#cde;padding:8px">Take it</div></div>' for n, p in (("Seat", 31), ("Bunk", 24), ("Cabin", 80)))
tmp = Path(tempfile.mkdtemp())
(tmp / "p.html").write_text(page, encoding="utf-8")
proc = subprocess.Popen([launch.browser_path("brave"), f"--user-data-dir={tmp / 'profile'}", "--no-first-run",
                         "--no-default-browser-check", "--disable-sync", "--force-renderer-accessibility",
                         "--window-size=1100,850", (tmp / "p.html").as_uri()])
try:
    a = Agent()
    a.eyes = Eyes(who.hands)
    a.eyes.start()
    h = None
    for _ in range(100):
        h = next((x for x in win.top_windows() if win.win32gui.GetWindowText(x).startswith("Night Train")), None)
        if h:
            break
        time.sleep(0.1)
    time.sleep(1.5)
    a.hwnd, a.shot_at = h, time.time() + 999
    win.bring_front(h)
    t = time.perf_counter()
    r = a.act('do "get past the privacy window without allowing tracking"\ndo "take the cheapest ticket"\nexpect "chosen Bunk"')
    check(f"two goals on an unknown page ({time.perf_counter() - t:.1f}s)", r.startswith("ok"), r)
    t = time.perf_counter()
    r = a.act('do "enter the discount code of the user"')
    check(f"gives it back when something is missing ({time.perf_counter() - t:.1f}s)", r.startswith("FAILED"), r)
finally:
    if getattr(a, "eyes", None) and a.eyes.proc:
        a.eyes.proc.kill()
    subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    time.sleep(0.5)
    shutil.rmtree(tmp, ignore_errors=True)
print("ALL PASSED" if not bad else f"{bad} FAILED")
