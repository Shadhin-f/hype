"""The real speech recogniser on sentences spoken by Windows voices, played in at normal speed.

Nothing is opened: only what was understood, and when, is checked. No microphone, no speakers.
"""
import queue
import sys
import tempfile
import threading
import time
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
import win32com.client
from PySide6.QtCore import QCoreApplication, Qt
from fastpc.launch import quick
from pet.voice import BLOCK, RATE, Ears

VOICES = ("David", "Zira")


def speak(text, voice, path):
    v = win32com.client.Dispatch("SAPI.SpVoice")
    v.Voice = next(x for x in v.GetVoices() if voice in x.GetDescription())
    f = win32com.client.Dispatch("SAPI.SpFileStream")
    f.Format.Type = 18  # 16 kHz, 16 bit, mono
    f.Open(str(path), 3)
    v.AudioOutputStream = f
    v.Speak(text)
    f.Close()
    with wave.open(str(path)) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype("float32") / 32768
    loud = np.nonzero(np.abs(a) > 0.01)[0]
    return a[loud[0]:loud[-1]]


app = QCoreApplication([])
ears = Ears()
ears._ensure = lambda: None  # never the real microphone
t = time.perf_counter()
ears.load()
ears.transcribe(np.zeros(RATE, "float32"))
print(f"model ready in {time.perf_counter() - t:.1f}s")
ears.always = True
got, passes = [], []
real = ears.transcribe


def timed(audio, *more):
    t = time.perf_counter()
    r = real(audio, *more)
    passes.append(time.perf_counter() - t)
    return r


ears.transcribe = timed
ears.instant = lambda s: bool((q := quick(s)) and q.complete)
ears.heard.connect(lambda s, first: got.append((s, time.perf_counter())), Qt.DirectConnection)
ears.woke.connect(lambda: got.append(("(woke)", time.perf_counter())), Qt.DirectConnection)
tests = [("Hey Hype, open YouTube on Brave and search for Believer by Imagine Dragons.", ["youtube", "believer"], 0),
         ("Hey Hype, volume up.", ["volume up"], 0), ("Hey Hype, open Notepad.", ["notepad"], 0),
         ("next tab", ["next tab"], 1), ("play Shape of You by Ed Sheeran", ["shape of you"], 1),
         ("I told him the game was amazing last night.", [], 1),
         ("Hype, open Notepad.", ["notepad"], 0), ("Hype, next tab.", ["next tab"], 0),
         ("Hype.", ["(woke)"], 0), ("The hype around this game is unreal.", [], 0),
         ("I really do not get all the hype about it.", [], 0)]
bad = 0
with tempfile.TemporaryDirectory() as tmp:
    for voice in VOICES:
        for n, (text, want, follow) in enumerate(tests):
            audio = np.concatenate([speak(text, voice, Path(tmp) / f"{voice}{n}.wav"), np.zeros(int(RATE * 1.1), "float32")])
            audio += np.random.default_rng(0).normal(0, 0.001, len(audio)).astype("float32")
            got.clear()
            ears.follow_until = ears.armed_until = 0
            if follow:
                ears.follow(60)
            q = queue.Queue()
            start = time.perf_counter()

            def feed():
                for i in range(0, len(audio) - BLOCK, BLOCK):
                    time.sleep(max(0, start + (i + BLOCK) / RATE - time.perf_counter()))
                    q.put(audio[i:i + BLOCK])
                q.put(None)

            threading.Thread(target=feed, daemon=True).start()
            ears.segment(q.get, q.qsize)
            end = start + len(audio) / RATE - 1.1
            ok = len(got) == len(want) and all(w in g[0].lower() for w, g in zip(want, got)) \
                and not any(g[0].lower().startswith("brave") for g in got)
            bad += not ok
            print("PASS" if ok else "FAIL", voice, repr(text[:44]), [(s, f"{at - end:+.1f}s after last word") for s, at in got])
for name, noise in (("quiet hiss", 0.02), ("loud hiss", 0.15)):
    got.clear()
    ears.follow(60)
    x = np.random.default_rng(3).normal(0, noise, RATE * 5).astype("float32") * (np.sin(np.arange(RATE * 5) / 2500) > 0)
    b = iter([x[i:i + BLOCK] for i in range(0, len(x) - BLOCK, BLOCK)] + [np.zeros(BLOCK, "float32")] * 14)
    ears.segment(lambda: next(b, None))
    bad += bool(got)
    print("FAIL" if got else "PASS", "nothing imagined in", name, got)
print(f"one look at the audio takes {np.median(passes):.2f}s (worst {max(passes):.2f}s)")
print("ALL PASSED" if not bad else f"{bad} FAILED")
