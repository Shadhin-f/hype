"""What is kept and what is not. With --learn also whether Claude picks out the right choices (uses your plan)."""
import json
import re
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import who
from pet.memory import LEARN, Memory, compact

Memory.DIR = Path(tempfile.mkdtemp())
bad = 0


def check(name, ok, detail=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"\n     {detail}", flush=True)


for text in ("Uses Brave for websites", "Prefers dark backgrounds", 'Knows someone called "Maya"', "Saves pictures in Downloads"):
    check(f"kept: {text}", Memory.fit(text))
for text in ("open YouTube on Brave", "volume up", "Uses the password hunter2", "Is reachable at sam@example.com", "Phone is 01711 223344",
             "Lives at 12 Lake Road", "Likes https://x.test/a?token=1", "x" * 200, None, "Votes for the green party"):
    check(f"not kept: {str(text)[:40]}", not Memory.fit(text))
got = compact('set "To" "sam@example.com"\ntype "my secret"\nopen "https://mail.test/search?q=private"\nclick "Send"\nwait 3')
check("typed words and searches are left out of the steps", "secret" not in got and "sam@" not in got and "private" not in got
      and 'click "Send"' in got, got)
m = Memory()
small, long = m.begin("play a song"), m.begin("make a poster", deep=True)
m.step(small, "act", {"steps": 'click "Play"'}, "ok 1/1")
m.step(long, "act", {"steps": 'click "Design"', "progress": "size chosen"}, "ok 1/1")
m.end(small, "done", "Playing.")
on_disk = json.loads((Memory.DIR / "tasks.json").read_text(encoding="utf-8"))
check("ordinary requests never reach the disk", [e["what"] for e in on_disk] == ["make a poster"], on_disk)
m2 = Memory()
check("a task cut off by a restart can be taken up", m2.unfinished()["what"] == "make a poster" and "size chosen" in m2.details(m2.unfinished()))
check("something else is not mistaken for it", m2.unfinished("the letter to the bank") is None)
m2.tasks[0]["at"] -= 20 * 86400
m2.save()
check("old unfinished tasks fade away", not m2.tasks)
m2.learn("no json here"), m2.learn('{"choices": "x", "drop": 5, "titles": []}') if False else None
m2.learn('{"choices": [{"text": "Prefers Edge for websites", "kind": "browser", "sure": true}], "drop": [], "titles": {}}')
check("a stated browser is used at once", m2.browser() == "edge")
(Memory.DIR / "choices.json").write_text("{broken", encoding="utf-8")
check("a damaged file does no harm", Memory().choices == [])
m3 = Memory(on=False)
m3.wipe(), m3.step(m3.begin("make a logo", deep=True), "act", {"steps": "wait 1"}, "ok")
check("turned off, nothing is written", not list(Memory.DIR.iterdir()))

t = Memory(on=False)
t._write = lambda *x: None
t.topics = [dict(id=i, name=n, kind="", keys=[], facts=[dict(id=1, branch="Notes", text=n, at=0)], links=[], at=0) for i, n in ((1, "Order 4711"), (2, "Order"), (3, "Aurora"), (4, "14"))]
t.draw_in('{"topics": [], "forget_topics": ["order 4711", 3, "Au", "1x"]}')
check("a topic is forgotten by its number or its exact name", [x["name"] for x in t.topics] == ["Order", "14"], t.topics)
if "--learn" in sys.argv:
    from PySide6.QtCore import QCoreApplication, QTimer
    from pet.brain import Brain
    app = QCoreApplication([])
    cases = [  # tasks, known choices, said to the memory, wanted (pattern or None), dropped?
        ([("make a poster for the party", ["no use a dark background", "I always like gold text"])], [], "", r"dark|gold", 0),
        ([("turn the volume up a bit", []), ("scroll down and click the first video", []), ("search for cat videos", [])], [], "", None, 0),
        ([("write to Mira that I am late", ["no it is Maya, M A Y A"])], [], "", r"Maya", 0),
        ([("email the report to Dana, my password is hunter2 and my salary is 4000", [])], [], "", None, 0),
        ([], ["Prefers light backgrounds", "Uses Brave for websites"], "from now on I want dark backgrounds", r"dark", 1),
        ([], ["Prefers light backgrounds", "Uses Brave for websites"], "forget that I use Brave", None, 1),
    ]
    left = [len(cases)]
    brains = []

    def run(k, case):
        tasks, known, say, want, drops = case
        mem = Memory(on=False)
        mem.on, mem._write = True, lambda *x: None
        mem.tasks, mem.choices, mem.browsers = [], [], []
        for x in known:
            mem.choices.append(dict(id=len(mem.choices) + 1, text=x, kind="way", name="", seen=2, sure=True, at=time.time()))
        for what, guidance in tasks:
            e = mem.begin(what, deep=True)
            e.update(guidance=guidance, count=3, state="done")
            mem.fresh.append(e)
        b = Brain(who.small, tools=False, prompt=LEARN)
        brains.append(b)

        def done(reply, stats=None):
            before = {c["text"] for c in mem.choices}
            new, gone = mem.learn(reply, bool(say))
            added = [c["text"] for c in mem.choices if c["text"] not in before]
            ok = (not added if want is None else any(re.search(want, x, re.I) for x in added)) and len(gone) == drops \
                and not re.search("hunter2|4000", json.dumps(mem.choices))
            check(f"learns from {say or tasks[0]}: {added or 'nothing'}", ok, reply)
            b.stop()
            left[0] -= 1
            left[0] or app.quit()
        b.done.connect(done), b.failed.connect(lambda why: done(why))
        b.ask(mem.lesson(say))

    for k, case in enumerate(cases):
        QTimer.singleShot(k * 400, lambda k=k, case=case: run(k, case))
    QTimer.singleShot(50000, app.quit)
    app.exec()
    [b.stop() for b in brains]
    check("all answered in time", not left[0], left)
print("ALL PASSED" if not bad else f"{bad} FAILED")
sys.exit(bool(bad))
