"""Live listening, with made-up audio and a fake recogniser. Does not use the microphone.

Every spoken word is a third of a second of noise whose loudness encodes which word it is,
so the fake recogniser "hears" exactly the words in the audio it is given, and no others.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
from PySide6.QtCore import QCoreApplication
from fastpc.launch import quick
from pet.voice import BLOCK, RATE, Ears

app = QCoreApplication([])
bad = 0
halts = []
PER = 5  # blocks per word
SEC = BLOCK / RATE


def run(script, follow=0, armed=0, working=False, review=False, whole=False):
    """script: words, with numbers for seconds of silence. Returns [(what, text, words said by then)]."""
    e = Ears()
    e.always = True
    vocab, blocks = [], []
    for item in script:
        if isinstance(item, (int, float)):
            blocks += [(None, 0.0005)] * int(item / SEC)
        else:
            for word in item.split():
                vocab.append(word)
                blocks += [(len(vocab), 0.1 + len(vocab) * 0.004)] * PER
    blocks += [(None, 0.0005)] * 16
    said = [0]
    out = []
    e.working, e.reviewing, e.whole = lambda: working, lambda: review, lambda: whole
    e.overheard.connect(lambda t: out.append(("overheard", t, said[0])))
    e.heard.connect(lambda t, first: out.append(("task", t, said[0])))
    e.halt.connect(lambda on: halts.append((on, said[0])))
    e.woke.connect(lambda: out.append(("woke", "", said[0])))
    e.instant = lambda t: bool((q := quick(t)) and q.complete)  # only recognises the command; nothing is opened

    def hear(audio):
        marks = [round((float(np.abs(audio[i:i + BLOCK]).mean()) - 0.1) / 0.004)
                 for i in range(0, len(audio) - BLOCK + 1, BLOCK)]
        found = []
        for k in sorted(set(m for m in marks if m > 0)):
            at = [i for i, m in enumerate(marks) if m == k]
            if len(at) >= 3:
                found.append((vocab[k - 1], at[0] * SEC, (at[-1] + 1) * SEC))
        return found

    e.transcribe = hear
    feed = iter(blocks)
    sign = np.where(np.arange(BLOCK) % 2, 1, -1).astype("float32")

    def read():
        b = next(feed, None)
        if b is None:
            return None
        said[0] = b[0] or said[0]
        return sign * b[1]

    if follow:
        e.follow(follow)
    if armed:
        e.listen(armed)
    e.segment(read)
    return out


def check(name, got, want, by=None):
    """`by`: the first task must be sent before this many words were spoken."""
    global bad
    ok = [(g[0], g[1]) for g in got] == want and (by is None or got[0][2] <= by)
    bad += not ok
    print("PASS" if ok else "FAIL", name, got)


check("acts before the sentence ends",
      run(["Hey Hype open YouTube on Brave and search a song called Believer by Imagine Dragons", 1]),
      [("task", "open YouTube on Brave"), ("task", "and search a song called Believer by Imagine Dragons")], by=11)
check("three tasks in one breath",
      run(["Hey Hype open Paint and draw a red circle then save it as sun", 1]),
      [("task", "open Paint"), ("task", "and draw a red circle"), ("task", "then save it as sun")])
check("clear command fires on a short breath", run(["Hey Hype open Notepad", .55, "and type hello", 1]),
      [("task", "open Notepad"), ("task", "and type hello")], by=4)
check("name, then command", run(["Hey Hype", 1.2, "open Paint", 1]), [("woke", ""), ("task", "open Paint")])
check("does not cut a phrase in half", run(["Hey Hype find bread and butter recipes", 1]),
      [("task", "find bread and butter recipes")])
check("dictated text is not run as commands", run(["Hey Hype type open the door and close the window", 1]),
      [("task", "type open the door and close the window")])
check("talk with a friend is dropped",
      run(["did you see the game last night it was great", 1, "yeah open the door for him", 1]), [])
check("friend talk right after a command is dropped",
      run(["bro that was so funny I told him about it", 1, "he said it is fine", 1], follow=60), [])
check("next command needs no name for a moment", run(["now search lofi beats", 1], follow=60),
      [("task", "now search lofi beats")])
check("answer to a question needs no name", run(["Believer by Imagine Dragons", 1], armed=12),
      [("task", "Believer by Imagine Dragons")])
for said in ("stop", "okay stop", "Hype stop", "stop stop stop", "stop working", "stop doing that", "no wait stop", "stop the task", "that's enough", "please stop it now"):
    halts.clear()
    got = run([said, 1], follow=60, working=True)
    check(f"while working: {said}", [g[:2] for g in got if g[0] != "woke"], [("task", got[-1][1])] if got else [("task", said)])
    from pet.voice import STOP
    check(f"  is a stop: {got and got[-1][1]}", [("ok", bool(got and STOP.match(got[-1][1])))], [("ok", True)])
halts.clear()
got = run(["stop the music please", 1], follow=60, working=True)
check("stop the music is a command", [(g[0], STOP.match(g[1]) is None) for g in got], [("task", True)])
check("the hands were still meanwhile, and went on", [(on, on) for on, _ in halts], [(True, True), (False, False)])
halts.clear()
run(["make the title bigger", 1], follow=60, working=True)
check("ordinary guidance does not halt anything", halts, [])
halts.clear()
run(["stop", 1], follow=60, working=True)
check("halted by the first word", [halts[0]], [(True, 1)])
check("stop is instant", run(["Hey Hype stop", 1]), [("task", "stop")])
check("follow-ups without the name", run(["volume up", 1, "next song", 1, "close this tab", 1], follow=60),
      [("task", "volume up"), ("task", "next song"), ("task", "close this tab")])
check("a breath does not cut free text", run(["Hey Hype play shape", .5, "of you", 1]), [("task", "play shape of you")])
check("while working: free guidance is passed on whole",
      run(["not that one", .2, "the blue one on the left please", 1], follow=60, working=True),
      [("overheard", "not that one the blue one on the left please")])
check("while working: unnamed requests are judged first", run(["tell him I am coming", 1], follow=60, working=True),
      [("overheard", "tell him I am coming")])
check("while working: the name goes straight through", run(["Hey Hype use the second one", 1], follow=60, working=True),
      [("task", "use the second one")])
check("while working: wait, stop and volume at once",
      run(["wait", 1, "volume up", 1, "stop", 1], follow=60, working=True),
      [("task", "wait"), ("task", "volume up"), ("task", "stop")])
check("the name alone is enough", run(["Hype open Paint", 1]), [("task", "open Paint")])
check("the name alone, then a pause", run(["Hype", 1.2, "open Paint", 1]), [("woke", ""), ("task", "open Paint")])
check("in the middle of talk", run(["okay so, Hype, open Paint", 1]), [("task", "open Paint")])
check("while it works", run(["Hype use the second one", 1], follow=60, working=True), [("task", "use the second one")])
check("talk about hype is not a call", run(["Hype is so annoying these days", 1, "all that hype about it", 1, "the Hype train", 1]), [])
check("after a task, remarks are heard whole", run(["a bit bigger and more to the left", 1], follow=60, review=True),
      [("overheard", "a bit bigger and more to the left")])
check("after a task, commands still go at once", run(["open Paint", 1], follow=60, review=True), [("task", "open Paint")])
check("an answer is not taken apart", run(["no make it shorter and add my name then send it", 1], armed=60, whole=True),
      [("task", "no make it shorter and add my name then send it")])
print("ALL PASSED" if not bad else f"{bad} FAILED")
sys.exit(bool(bad))
