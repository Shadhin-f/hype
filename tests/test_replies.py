"""Several acts in one reply: a later one never runs after a failure or a stop it could not know about. Touches nothing on the PC."""
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from fastpc import win

name = f"test{os.getpid()}"
reply = win.Reply(name)
p = subprocess.Popen([sys.executable, "-X", "utf8", "-m", "fastpc.server"], cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT), "FASTPC_REPLY": name},
                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8", creationflags=0x08000000)
n = bad = 0


def act(steps):
    global n
    n += 1
    p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": n, "method": "tools/call", "params": {"name": "act", "arguments": {"steps": steps}}}) + "\n")
    p.stdin.flush()
    return json.loads(p.stdout.readline())["result"]["content"][-1]["text"].splitlines()[0]


def check(what, got, want):
    global bad
    bad += not got.startswith(want)
    print("PASS" if got.startswith(want) else "FAIL", what, "->", got[:110])


try:
    check("works before any reply was announced", act("wait 0"), "ok")
    reply.begin()
    check("first act of a reply", act("wait 0.05"), "ok")
    check("second act of the same reply", act("wait 0.05"), "ok")
    check("a step that fails", act("nonsense"), "FAILED")
    check("nothing more of that reply", act("wait 0"), "SKIPPED")
    check("not even later", act("wait 0"), "SKIPPED")
    reply.begin()
    check("the next reply knows about it and may go on", act("wait 0"), "ok")
    threading.Timer(0.3, win.cut).start()
    t = time.perf_counter()
    check("stop in the middle of an act", act("wait 5"), "STOPPED")
    print("     after", round((time.perf_counter() - t - 0.3) * 1000), "ms")
    check("the rest of that reply does not start", act("wait 0"), "SKIPPED")
    reply.begin()
    check("a new request works again", act("wait 0"), "ok")
    win.cut()  # said between two acts, while none was running
    check("stop between two acts of one reply", act("wait 5"), "STOPPED")
    threading.Timer(0.2, reply.begin).start()  # the news of the new reply comes a little late
    check("a new reply that is announced late is not refused", act("wait 0"), "ok")
finally:
    p.kill()
print("ALL PASSED" if not bad else f"{bad} FAILED")
sys.exit(bool(bad))
