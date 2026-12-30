"""Does Claude draw what it is told into a good mind map? Uses your plan, about half a minute."""
import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import who
from PySide6.QtCore import QCoreApplication, QTimer
from fastpc.private import mask
from pet.brain import Brain
from pet.memory import MAP, Memory

Memory.DIR = Path(tempfile.mkdtemp())
app, bad = QCoreApplication([]), 0


def check(name, ok, detail=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"\n     {detail}", flush=True)


def ask(*jobs):
    """[(memory, said, now)], all at the same time. Returns the replies."""
    out, brains = [""] * len(jobs), []
    for i, (m, say, now) in enumerate(jobs):
        b = Brain(who.small, tools=False, prompt=MAP)
        brains.append(b)

        def done(reply, stats=None, i=i):
            out[i] = reply
            all(out) and app.quit()
        b.done.connect(done), b.failed.connect(lambda why, i=i: done("failed: " + why, i=i))
        b.ask(m.map_lesson(mask(say), now))
    QTimer.singleShot(45000, app.quit)
    app.exec()
    [b.stop() for b in brains]
    return out


m, n, k = Memory(on=False), Memory(on=False), Memory(on=False)
for x in (m, n, k):
    x.on, x._write = True, lambda *a: None
first = ask((m, "memorise that aurora is my roblox space game, maya does the art and jonas the sound, it has to be finished on 14 january and all the "
                "files are in D drive in the folder Aurora", None),
            (n, "remember that from now on I always want dark backgrounds", None),
            (k, "remember this", dict(task="", talk=[], screen='win "Order 4711 - Star Printing"\ntext "Business cards, 200 pieces, matt"\ntext "Pick up: Tuesday 29 December, 16:00"\n'
                                                              'edit "Password" ="Hunter2!x"')))
m.draw_in(first[0])
print(json.dumps(m.topics, ensure_ascii=False)[:1500])
a = next((t for t in m.topics if "aurora" in t["name"].lower()), None)
said = json.dumps(m.topics)
check("one topic holds the project", bool(a) and len(a["facts"]) >= 3, first[0])
check("with date, folder and people", all(re.search(x, said, re.I) for x in (r"14 Jan|Jan\w* 14", r"D:", "Maya", "Jonas")), said)
check("in several branches", a and len({f["branch"] for f in a["facts"]}) >= 3, a)
new, _ = n.learn(first[1], True)
n.draw_in(first[1])
check("a preference is a choice, not a topic", new and "dark" in new[0]["text"].lower() and not n.topics, first[1])
k.draw_in(first[2])
kept = json.dumps(k.topics)
check("this: what is on the screen", "29 Dec" in kept and re.search("card", kept, re.I) and "hunter" not in kept.lower(), first[2])
second = ask((m, "remember that the space game is now due on 28 january", None), (k, "forget everything about the business cards", None))
before = len(m.topics)
m.draw_in(second[0]), k.draw_in(second[1])
said = json.dumps(m.topics)
check("a change replaces the old fact in the same topic", re.search("28 Jan|Jan\\w* 28", said) and not re.search("14 Jan|Jan\\w* 14", said) and len(m.topics) == before, second[0])
check("a topic can be forgotten", not k.topics, second[1])
check("found again by other words", a in m.about("make a trailer for the space game"), a["keys"] if a else "")
print("ALL PASSED" if not bad else f"{bad} FAILED")
sys.exit(bool(bad))
