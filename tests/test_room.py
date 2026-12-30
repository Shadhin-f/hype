"""Several microphones, plugged in and out, quiet, noisy or hung. All made up, except the last check."""
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
from PySide6.QtCore import QCoreApplication
from pet.echo import RATE, Room, Sound, inputs
from pet.voice import BLOCK, Ears

app = QCoreApplication([])
rng = np.random.default_rng(2)
bad, T = 0, [100.0]


def check(name, ok, detail=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else detail, flush=True)


class Fake:
    """A microphone with a noise level and stretches of speech: (from second, to second, loudness)."""

    def __init__(self, noise=0.001, speech=()):
        self.noise, self.speech, self.ok = noise, speech, True
        self.end = 1 << 60

    start = lambda self: None

    def stop(self):
        self.ok = False

    def read(self, start, count):
        t = start / RATE - 100
        loud = sum(v for a, b, v in self.speech if a <= t < b and (t - a) % 0.8 < 0.62)  # with gaps, like words
        return (rng.normal(0, 1, count) * (self.noise + loud)).astype("float32")


def room(devices, plugged=lambda t: None):
    """plugged(t) gives the names that are connected at that second; None means all of them."""
    T[0] = 100.0

    def clock():
        return T[0]

    def find():
        now = plugged(T[0] - 100)
        return {k: k for k in devices if now is None or k in now}

    def make(k=None):
        f = devices.get(k) or Fake(0)
        f.ok = True
        return f

    return Room(BLOCK, find=find, make=make, clock=clock)


def listen(r, secs):
    """What the pet would take for speech: [(from, to, microphone)]."""
    e, out = Ears(), []
    e.room, e.always, e.every = r, True, 9  # no looking into other people's talk here

    def heard(final=False, breath=False):
        if final:
            size = len(e.parts) * BLOCK / RATE
            out.append((round(T[0] - 100 - size, 1), round(T[0] - 100, 1), r.best.name))
    e._pass = heard

    def read():
        if T[0] - 100 > secs:
            e.always, e.parts = False, []
            return None
        T[0] += BLOCK / RATE
        return r.read()
    while e.always:  # as the pet does: with no microphone it tries again
        e.segment(read, lambda: 0, r)
    return out


got = listen(room({"desk": Fake(0.001, [(3, 5, 0.02)]), "headset": Fake(0.001, [(3, 5, 0.2)])}), 7)
check("the clearer microphone is used", [g[2] for g in got] == ["headset"], got)
got = listen(room({"desk": Fake(0.001, [(3, 5, 0.03), (8, 10, 0.01)]), "headset": Fake(0.001, [(3, 5, 0.003), (8, 10, 0.05)])}), 12)
check("it follows the voice from one to the other", [g[2] for g in got] == ["desk", "headset"], got)
got = listen(room({"loud hiss": Fake(0.03, [(5, 7, 0.02)]), "quiet": Fake(0.0004, [(5, 7, 0.006)])}), 9)
check("a hissing microphone does not win", got and got[-1][2] == "quiet", got)
got = listen(room({"desk": Fake(0.0004, [(4, 6, 0.004)])}), 8)
check("a microphone turned down low is still heard", len(got) == 1 and 3 < got[0][0] < 4.4, got)
noisy = Fake(0.0004, [(12, 14, 0.12)])
noisy.read = (lambda f: lambda s, n: f(s, n) + (rng.normal(0, 0.02, n).astype("float32") if s / RATE - 100 > 3 else 0))(noisy.read)
got = listen(room({"desk": noisy}), 16)
check("steady noise does not keep it busy for ever", any(11 < g[0] < 12.4 and g[1] < 15.5 for g in got), got)
got = listen(room({"desk": Fake(0.001, [(3, 5, 0.03), (11, 13, 0.03)]), "headset": Fake(0.001, [(3, 5, 0.1), (7, 9, 0.1), (11, 13, 0.1)])},
                  lambda t: ["desk"] if t < 6 or t > 10 else ["desk", "headset"]), 15)
check("plugged in and pulled out while running", [g[2] for g in got] == ["desk", "headset", "desk"], got)
got = listen(room({"desk": Fake(0.001, [(3, 5, 0.03), (11, 13, 0.03)])}, lambda t: [] if 6 < t < 9 else ["desk"]), 15)
check("the only microphone goes and comes back", [g[2] for g in got] == ["desk", "desk"], got)

if "--real" in sys.argv:  # opens every microphone for a few seconds; prints numbers, keeps nothing
    names = inputs()
    print("microphones now:", list(names.values()))
    r = Room(BLOCK)
    r.start(), r.refresh()
    time.sleep(1)
    t, n = time.perf_counter(), 0
    while time.perf_counter() - t < 3:
        n += r.read() is not None
    for m in r.mics.values():
        print(f"  {m.name}: level {np.mean(m.levels):.4f}, lag {(time.perf_counter() * RATE - m.sound.end) / RATE * 1000:.0f} ms")
    check(f"real sound arrives ({n} blocks in 3 s)", names and n >= 42 and r.best and max(r.best.levels) > 0, n)
    before = [m.sound for m in r.mics.values()]
    for s in before:  # what a hung driver looks like: no more packets
        s.running = False
    time.sleep(0.7)
    for s in before:
        s.start()
    time.sleep(1)
    r.at = None
    n = sum(r.read() is not None for _ in range(15))
    check("reopened after a break", n == 15 and r.alive, n)
    r.stop()
print("ALL PASSED" if not bad else f"{bad} FAILED")
