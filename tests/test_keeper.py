"""Hype comes back when something closes it, and stays away after Quit. Uses stand-ins, not the running Hype."""
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from pet import autostart, keeper

bad = 0


def check(name, ok, detail=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else detail)


tmp = Path(tempfile.mkdtemp())
runs, log = tmp / "runs", tmp / "hype.log"
act = lambda code: [sys.executable, "-c", f"import sys; p=r'{runs}'; open(p,'a').write('x'); n=len(open(p).read()); {code}"]
check("closed twice, then ended by the user", keeper.keep(act("sys.exit(1 if n < 3 else 0)"), 0.05, log=log) == 0
      and len(runs.read_text()) == 3 and log.read_text().count("was closed") == 2)
runs.unlink()
t = time.monotonic()
check("one that always falls over is given up", keeper.keep(act("raise RuntimeError('broken')"), 0.05, log=log) == 1
      and len(runs.read_text()) == 5 and "broken" in log.read_text())
autostart.FOLDER = tmp
autostart.enable()
import win32com.client
s = win32com.client.Dispatch("WScript.Shell").CreateShortcut(str(autostart.shortcut()))
check("the shortcut starts the keeper from this folder", Path(s.TargetPath).exists() and s.Arguments.endswith("pet.keeper")
      and Path(s.WorkingDirectory) == autostart.ROOT, (s.TargetPath, s.Arguments, s.WorkingDirectory))
autostart.disable()
check("and can be taken away", not autostart.enabled())
print("ALL PASSED" if not bad else f"{bad} FAILED")
