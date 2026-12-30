"""Starts Hype and starts it again if anything closes it. Quit in Hype's own menu ends both.

What goes wrong is written to hype.log, which holds only errors, never what was said.
"""
import ctypes
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
LOG = ROOT / "hype.log"


def keep(command, wait=2.0, tries=5, within=600, log=LOG):
    """Runs the command until it ends by itself with 0. Gives up if it keeps falling over."""
    falls = []
    while True:
        with open(log, "a", encoding="utf-8") as f:
            code = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=f, stderr=f).wait()
            ctypes.windll.user32.SystemParametersInfoW(0x0057, 0, None, 0)  # the user's own mouse pointer, if it ended in the middle of its work
            if code == 0:
                return 0
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Hype was closed (code {code})\n")
        now = time.monotonic()
        falls = [t for t in falls if now - t < within] + [now]
        if len(falls) >= tries:
            return code
        time.sleep(wait)


def main():
    lock = ctypes.windll.kernel32.CreateMutexW(None, False, "FastPCPetKeeper")
    if ctypes.windll.kernel32.GetLastError() == 183:
        return 0
    if LOG.exists() and LOG.stat().st_size > 200_000:
        LOG.unlink()
    code = keep([sys.executable, "-X", "utf8", "-X", "faulthandler", "-m", "pet.app"])
    del lock
    return code


if __name__ == "__main__":
    sys.exit(main())
