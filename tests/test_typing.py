"""Does every letter arrive? Types into a throw-away file in Notepad through the real tools, saves it and compares.

Opens a tab of its own in Notepad and closes it again; types only while that tab is in front. Hands off the PC for 20 seconds.
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ["HYPE_TEST"] = "Typing"  # beside a running Hype, not mixed up with it
import win32api
import win32gui
from fastpc import win
from fastpc.agent import Agent

bad = 0
IDEAS = "1. Build a blanket fort and watch a movie marathon.\n2. Bake cookies or try a new soup recipe.\n3. We’re glad you’re here: “Hello” (100% café).\n"


def check(name, ok, info=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else info, flush=True)


check("a mix-up is noticed", win.garbled("a movie", "", "1. vvvvvvvvie"))
check("what was there before is none", not win.garbled("a movie", "zzzzzzzz", "zzzzzzzz a movie") and not win.garbled("aaaaaaaah", "", "aaaaaaaah") and not win.garbled("x", "", "-------- ......."))
for _ in range(100):
    if win32api.GetTickCount() - win32api.GetLastInputInfo() > 3000:
        break
    time.sleep(0.2)
else:
    sys.exit("SKIPPED: the PC is in use")
win.INPUTS.start()
a, tmp = Agent(), Path(tempfile.mkdtemp())
for name, steps, want in (
        ("a long text", lambda: ['type "' + (IDEAS * 3).replace("\n", "\\n") + '"'], IDEAS * 3),
        ("a text in pieces, with keys between", lambda: ['type "one two three four five"', "key enter", 'type "six seven eight nine ten"', "key home", 'type "Then: "'], "one two three four five\nThen: six seven eight nine ten"),
        ("single letters", lambda: [f'type "{c}"' for c in "abcdef"], "abcdef")):
    f = tmp / f"hype typing {len(want)}.txt"
    f.write_text("", "utf-8")
    front = lambda: f.stem in win32gui.GetWindowText(win32gui.GetForegroundWindow())
    subprocess.Popen(["notepad.exe", str(f)])
    end = time.time() + 6
    while not front() and time.time() < end:
        time.sleep(0.05)
    time.sleep(0.5)
    if not front():
        check(name, False, "Notepad did not come to the front")
        break
    t = time.perf_counter()
    for s in steps():
        if front():
            a.step(s)
    ms = (time.perf_counter() - t) * 1000
    time.sleep(0.4)
    if front():
        win.press([0x11, 0x53])
        time.sleep(0.5)
        got = f.read_text("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
        check(f"{name}: {len(want)} letters in {ms:.0f} ms", got == want, repr(got[:120]))
        win.press([0x11, 0x57])
        time.sleep(0.4)
print("ALL PASSED" if not bad else f"{bad} FAILED", flush=True)
os._exit(bool(bad))
