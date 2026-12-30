"""Does Hype hear the user and not the PC? Voices are mixed on paper: no microphone and no speakers."""
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
import wave

import win32com.client
from pet.echo import RATE, Canceller

BLOCK = 1024
rng = np.random.default_rng(1)


def speak(text, voice, path):
    v = win32com.client.Dispatch("SAPI.SpVoice")
    v.Voice = next(x for x in v.GetVoices() if voice in x.GetDescription())
    f = win32com.client.Dispatch("SAPI.SpFileStream")
    f.Format.Type = 18
    f.Open(str(path), 3)
    v.AudioOutputStream = f
    v.Speak(text)
    f.Close()
    with wave.open(str(path)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype("float32") / 32768


class Played:
    def __init__(self, x):
        self.x = x

    def read(self, start, count):
        out = np.zeros(count, "float32")
        a, b = max(0, start), min(len(self.x), start + count)
        if b > a:
            out[a - start:b - start] = self.x[a:b]
        return out


with tempfile.TemporaryDirectory() as tmp:
    film = speak("Open the door and close the window. Then he said, play the next song and turn the volume down. "
                 "We should go to the station now, stop the car, and call my brother before it is too late. " * 2, "David", Path(tmp) / "a.wav")
    user = speak("Hey Hype, open notepad.", "Zira", Path(tmp) / "b.wav")
room = np.zeros(2400)
room[0] = 1
room += rng.normal(0, 1, 2400) * np.exp(-np.arange(2400) / 350) * 0.12  # a small room
delay = 1900
echo = np.convolve(np.concatenate([np.zeros(delay), film]), room)[:len(film)].astype("float32") * 0.5
echo = np.tanh(echo * 1.5) / 1.5  # small speakers distort a little
mic = echo + rng.normal(0, 0.0008, len(echo)).astype("float32")
at = int(len(mic) * 0.7)
mic[at:at + len(user)] += user * 0.5
c, src, out, t = Canceller(), Played(film), [], time.perf_counter()
for i in range(0, len(mic) - BLOCK, BLOCK):
    out.append(c.clean(mic[i:i + BLOCK], i, src))
took = time.perf_counter() - t
out = np.concatenate(out)
db = lambda a, b: 10 * np.log10(np.mean(a ** 2) / np.mean(b ** 2))
s = slice(int(at * 0.55), at - 2000)
print(f"delay found: {c.delay} (true {delay}); film reduced by {db(mic[s], out[s]):.0f} dB; "
      f"{took / (len(mic) / RATE) * 100:.0f}% of one processor core")
bad = 0
if "--words" in sys.argv:
    from pet.voice import Ears
    e = Ears()
    e.load()
    say = lambda x: " ".join(w[0] for w in e.transcribe(x))
    u = slice(at - 1600, at + len(user) + 1600)
    print("film and user, as the microphone hears it:", say(mic[u]))
    print("after cleaning:", say(out[u]))
    print("film alone, after cleaning:", repr(say(out[s])))
    bad = "notepad" not in say(out[u]).lower()
    e.room = SimpleNamespace(pc=src, best=SimpleNamespace(echo=c), at=0)

    def from_pc(part):
        e.room.at = part.stop
        return e._from_pc(say(out[part]).split(), part.stop - part.start)

    parts = [slice(RATE * k, RATE * (k + 3)) for k in range(3, at // RATE - 3)]
    leaks = [say(out[p]) for p in parts if say(out[p]) and not from_pc(p)]
    print(f"film pieces: {len(parts)}, not heard at all: {sum(not say(out[p]) for p in parts)}, "
          f"taken for a person: {leaks}; user taken for the PC: {from_pc(u)}")
    bad += len(leaks) > 0 or from_pc(u)
bad += abs(c.delay - delay) > 100 or db(mic[s], out[s]) < 10
print("ALL PASSED" if not bad else "FAILED")
