"""Planned steps that describe what to click, found by Sonnet on the practice window. Uses your plan. Hands off the PC."""
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import who
from fastpc import safety, win
from fastpc.agent import Agent
from fastpc.eyes import Eyes

safety.BLOCKED_APPS.discard("powershell.exe")  # this test only: it hosts the practice window
asked = []


def no(what, h):
    asked.append(what)
    raise safety.Refused("test says no: " + what)


safety.ask = no
win.INPUTS.start()
bad = 0


def run(name, steps, ok):
    global bad
    t = time.perf_counter()
    r = a.act(steps)
    good = ok(r)
    bad += not good
    print("PASS" if good else "FAIL", f"{time.perf_counter() - t:.1f}s", name, "" if good else "\n" + r, flush=True)


a = Agent()
a.eyes = Eyes(who.hands)
a.eyes.start()
proc = subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                         str(Path(__file__).with_name("form.ps1"))], creationflags=0x08000000)
try:
    for _ in range(100):
        if any("FastPC Practice" in win.win32gui.GetWindowText(h) for h in win.top_windows()):
            break
        time.sleep(0.1)
    a.look("FastPC Practice")
    run("two described targets, one look", 'click ~"tick box labelled Urgent"\nclick ~"the Create button"\n'
        'expect "urgent=True"', lambda r: r.startswith("ok 3/3"))
    run("drag between described places", 'drag ~"left part of the white drawing area" ~"right part of the white drawing area"\n'
        'expect "Dragged"', lambda r: r.startswith("ok"))
    run("missing thing is not guessed", 'click ~"green Publish button" || click "Create"\nexpect "Created"',
        lambda r: r.startswith("ok"))
    run("risky button still asks", 'click ~"button that deletes everything"', lambda r: r.startswith("REFUSED") and asked)
    run("result picture in the same go", 'click "Create"\nsee "which buttons are there?"',
        lambda r: r.startswith("ok") and "The picture shows it now" in r and len(a.view or b"") > 2000)
    note, spots = a.see(goal="which buttons are there?", places=True)[1], a.spots
    good = "Create" in note and len(spots) > 2
    bad += not good
    print("PASS" if good else "FAIL", "list of places when asked for", "" if good else note)
finally:
    subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    a.eyes.proc.kill()
print("ALL PASSED" if not bad else f"{bad} FAILED")
