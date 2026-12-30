"""The pet's own logic, off-screen, with a fake Claude and fake hands: nothing is opened or pressed."""
import os
import sys
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).parent.parent))
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication
from fastpc.launch import quick
from pet import app as pet_app


class Flag:  # not the real one, which a running Hype would notice
    on = False
    set = lambda self: setattr(self, "on", True)
    reset = lambda self: setattr(self, "on", False)
    is_set = lambda self: self.on


pet_app.win.HOLD, pet_app.win.VOICE = Flag(), Flag()
pet_app.win.QUESTION = pet_app.win.Question("Test")
pet_app.win.PART = pet_app.win.Part("TestPart")
pet_app.Notice.set_on = lambda self, on: setattr(self, "on", on)
waves = []
pet_app.Wave.go = lambda self, on, origin=None: on == self.on or (setattr(self, "on", on), waves.append(on))  # not over the real screens
pet_app.win.cut = pet_app.win.keys_up = lambda *x: None
pet_app.win.ACTING = Flag()
pet_app.autostart.enable = pet_app.autostart.disable = lambda: None


class FakeHands(QObject):
    done, glanced = Signal(object, bool, str), Signal(object, str, object)
    watched = Signal(object, object)
    windows = [("brave", "YouTube - Brave"), ("notepad", "notes.txt - Notepad")]
    log, fail = [], False

    def do(self, tag, steps="", call=None):
        self.log.append(steps or tag.label)
        self.done.emit(tag, not self.fail, "FAILED at step 1: no control named x" if self.fail else "ok")

    def drop(self):
        self.log.append("drop")

    def glance(self, request):
        self.glanced.emit(request, 'win "YouTube"\nbtn "Search"', b"jpg")

    def watch(self, tag):
        self.watched.emit(tag, b"now")

    def peek(self):
        self.log.append("peek")


pet_app.Hands = FakeHands
import tempfile
pet_app.Memory.DIR = Path(tempfile.mkdtemp())  # never the real memory
qt = QApplication([])
a = pet_app.App(qt)
asked, did, bad = [], FakeHands.log, 0
a.mode = "fast"  # Sonnet alone first; Opus as the planner further down
a.memory.on = True
deep = []
cuts, pics = [], []


def fake(b, name, log):
    b.ask = lambda t, picture=None: (log.append(t), pics.append(picture), setattr(b, "fresh", False), setattr(b, "waiting", b.waiting + 1))
    b.interrupt = lambda: (cuts.append(name), setattr(b, "waiting", 0))
    b.stop = lambda: setattr(b, "waiting", 0)
    b.halt = b.interrupt
    b.warm = lambda: None


fake(a.brain, "fast", asked)
fake(a.deep, "deep", deep)
judged = []
fake(a.judge, "judge", judged)
taught = []
fake(a.learner, "learner", taught)
told = []
fake(a.mapper, "mapper", told)
a.mapper.new_chat = lambda: None
seconds = []
fake(a.watcher, "watcher", seconds)
weighed, scouted = [], []
fake(a.scout, "scout", scouted)
fake(a.clerk, "clerk", weighed)
a.watcher.new_chat = a.learner.new_chat = a.brain.new_chat = a.deep.new_chat = lambda: None
a.ears.listen = lambda secs=8: setattr(a, "armed_for", secs)
a.ears.always = True


def check(name, ok, detail=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else detail)


def fresh():
    asked.clear(), did.clear(), deep.clear(), cuts.clear()
    a.brain.waiting = a.deep.waiting = a.sending = 0
    a.paused, a.last, a.asking = None, None, False
    a.did, a.entry = [], None
    a.confirming, a.setting_aside, a.weighing, a.review_until = None, "", None, 0
    a.offer = a.noticed = a.kept = a.accepted = None
    a.unwanted.clear(), a.todo.clear()
    a.watching = None  # nobody answers here for the one that watches


a.on_heard("open YouTube on Brave")
check("site opens without Claude", did == ["Opening YouTube in Brave"] and not asked, (did, asked))
check("keeps listening afterwards", a.ears.following and a.pet.mood == "listening", a.pet.mood)
a.on_heard("and search a song")
check("vague part goes to Claude with history and screen", len(asked) == 1 and "Opening YouTube in Brave" in asked[0]
      and "[voice] and search a song" in asked[0] and 'btn "Search"' in asked[0], asked)
a.on_heard("volume up")
check("volume works while Claude is busy", did[-1] == "key volumeup 5" and len(asked) == 1, did)
a.on_heard("then open Notepad")
check("other tasks wait their turn", len(asked) == 2, asked)
a.brain.waiting = 1
a.on_done("First done.", {"turns": 2})
check("carries on with the second task", a.busy)
a.brain.waiting = 0
a.on_done("Which song?", {"turns": 1})
check("question is shown and the answer awaited", a.pet.mood == "asking" and a.armed_for == 20)
a.brain.waiting = 0
a.on_done("All done.", {"turns": 3})
check("listens again after Claude's task", a.ears.following and a.pet.mood == "listening", a.pet.mood)
a.ears.follow_until = 0
a.check_attention()
check("rests when the minute is over", a.pet.mood == "idle", a.pet.mood)
fresh()
a.chat.box.setText("open youtube on brave and search believer imagine dragons")
a.send()
check("typed sentence with two instant tasks", len(did) == 2 and not asked, (did, asked))
fresh()
FakeHands.fail = True
a.on_heard("click the subscribe button")
check("falls back to Claude when a click fails", did == ['click "subscribe"'] and len(asked) == 1, (did, asked))
FakeHands.fail = False

fresh()
a.on_heard("fix the thing on this page")
a.brain.waiting = 0
a.on_done("(hard)", {"turns": 2})
check("Sonnet alone can hand over to Opus", len(deep) == 1 and "fix the thing" in deep[0]
      and not any("(hard" in x[1] for x in a.chat.lines), deep)
a.mode = "auto"
fresh()
a.on_heard("find the cheapest one here")
check("Opus decides every request", len(deep) == 1 and not asked, (deep, asked))
a.deep.waiting = 0
a.on_done("It is the blue one.", {"turns": 2}, a.deep)
check("a small one needs no end mark", len(deep) == 1 and not a.busy, deep)

# ---- changing one's mind in the middle of a task
fresh()
a.on_heard("make a birthday poster on Canva")
check("poster starts", len(deep) == 1 and a.busy)
a.on_called()
check("hearing the name looks at the screen and holds the mouse", did == ["peek"] and pet_app.win.HOLD.is_set(), did)
a.on_heard("volume up")
check("volume does not disturb the task", not cuts and a.busy and not pet_app.win.HOLD.is_set(), cuts)
a.on_heard("make the title red")
check("new words break in at once, same Claude", cuts == ["deep"] and len(deep) == 2 and "while you were working" in deep[1]
      and "[voice] make the title red" in deep[1], (cuts, deep))
a.deep.waiting = 0
a.on_done("The poster has a red title now. (done)", {"turns": 4}, a.deep)
check("change taken in, nothing left over", a.paused is None and not a.busy)
check("the mark is not shown", a.chat.lines and not any("(done)" in x[1] for x in a.chat.lines))
a.on_heard("make it bigger")
check("'it' goes to the Claude that knows it", len(deep) == 3 and not asked, (deep, asked))
a.on_heard("open Notepad")
check("instant task breaks in", cuts == ["deep", "deep"] and did[-1] == "Opening Notepad" and not a.busy, (cuts, did))
a.ears.armed_until = 0
a.go_on()
check("then the poster goes on by itself", len(deep) == 4 and "make it bigger" in deep[3] and a.busy and not a.paused, deep[-1:])
a.on_heard("wait")
a.go_on()
check("after wait it stays put", not a.busy and a.held and a.chat.go.text() == "Continue")
a.on_heard("okay continue")
check("until told to continue", len(deep) == 5 and a.busy and not a.held, deep[-1:])
a.on_heard("find the weather in Dhaka"), a.on_heard("and tell me the time", False)
check("second half of a sentence joins, not interrupts", len(cuts) == 4 and a.deep.waiting == 2, cuts)
a.deep.waiting = 0
a.on_done("It is 21 degrees and 5 o'clock, and the poster is ready.", {"turns": 2}, a.deep)
check("same Claude finishes both: nothing left to continue", not a.paused)
fresh()
a.on_heard("find my notes about Leo")
a.deep.waiting = 0
a.on_done("That did not work. Do you want me to try another way?", {"turns": 2}, a.deep)
check("it is told not to ask that", len(deep) == 2 and "without asking" in deep[1] and a.busy, deep)
a.deep.waiting = 0
a.on_done("Which Leo, the cousin or the friend?", {"turns": 2}, a.deep)
check("real questions still reach the user", a.asking and not a.busy)

# ---- asking before sending, by voice
import threading
import time
from fastpc import safety
safety.win.INPUTS.begin = safety.win.INPUTS.end = lambda: None


def question(answer):
    got = []
    th = threading.Thread(target=lambda: got.append(safety._by_voice('Send: "hi Leo"')), daemon=True)
    th.start()
    time.sleep(0.1)
    a.check_question()
    seen = a.confirming and a.confirming[1]
    for x in answer:
        x() if callable(x) else a.on_heard(x)
    th.join(0.4)
    a.check_question()
    return seen, (got or [None])[0]


fresh()
a.on_heard("send hi to Leo on Discord")
seen, yes = question(["yes, send it"])
check("spoken yes sends", seen == 'Send: "hi Leo"' and yes is True and not a.confirming and a.busy, (seen, yes))
check("spoken no does not", question(["no don't"])[1] is False)
weighs = lambda text, verdict: lambda: (a.on_heard(text), setattr(a.clerk, "waiting", 0), a.on_weighed(verdict))
check("other talk leaves it open, then yes", question([weighs("he is so funny", "nothing"), "yeah"])[1] is True)
check("a video saying something is not a yes", question([weighs("yes we can change the world", "nothing")])[1] is None)
pet_app.win.QUESTION.close(), a.check_question()
check("a longer yes is understood", question([weighs("yeah it looks fine just send it I guess", "yes")])[1] is True)
check("but never one that also says no", question([weighs("yes but do not send it yet", "yes")])[1] is None)
pet_app.win.QUESTION.close(), a.check_question()
check("a longer no, too", question([weighs("I would rather not tell them that", "no")])[1] is False)
fresh(), a.on_heard("write to Leo that I am late"), deep.clear(), cuts.clear()
check("a change is no refusal", question([weighs("no make it shorter and add my name", "other")])[1] is None and cuts == ["deep"]
      and "make it shorter" in deep[0] and "not refused" in deep[0] and "hi Leo" in deep[0] and not a.confirming, (cuts, deep))
pet_app.win.QUESTION.close(), a.check_question()
fresh(), a.on_heard("write to Leo that I am late"), did.clear()
check("volume leaves the question open", question(["volume down", "yes"])[1] is True and did == ["key volumedown 5"], did)
question(["open Notepad"])
check("another task is done first, then back", did[-1] == "Opening Notepad" and a.paused and not a.confirming, (did, a.paused))
pet_app.win.QUESTION.close(), a.check_question()
a.on_heard("okay continue")
check("and the open matter is told", "waiting" not in deep[-1] and a.busy)
pet_app.win.QUESTION.close(), a.check_question()
check("stop means no, and stops", question(["stop"])[1] is False and not a.busy)
fresh()
a.on_heard("design a logo")
a.deep.waiting = 0
a.on_done("Next I will add the text.", {"turns": 3}, a.deep)
check("stopping half way: told to carry on", len(deep) == 2 and "carry on" in deep[1], deep)
a.deep.waiting = 0
a.on_done("All set. (done)", {"turns": 3}, a.deep)
check("then finished", not a.busy and len(deep) == 2)
fresh()
a.on_heard("sort my desktop files")
a.on_heard("draw a cat in Paint")
check("a new task goes to the same Opus, which knows both", cuts == ["deep"] and len(deep) == 2 and not a.paused
      and "while you were working" in deep[1], (cuts, deep))
a.on_heard("stop")
check("stop ends everything", not a.busy and a.paused is None)
a.busy or a.on_heard("find me a good song for the party")
a.check_wave()
check("the wave runs when work begins", waves[-1] is True, waves)
a.ears.halt.emit(True)
check("the hands freeze as soon as stop begins", pet_app.win.HOLD.is_set())
a.ears.halt.emit(False)
check("and go on if it was something else", not pet_app.win.HOLD.is_set())
a.on_heard("okay stop stop")
check("and back as soon as it stops", waves[-1] is False and not a.busy and "drop" in did, waves)

fresh()
a.on_heard("make a poster on Canva")
a.on_overheard("not that one the blue one on the left")
check("a remark is judged while the work goes on", len(judged) == 1 and not cuts and a.busy and "blue one" in judged[0], judged)
a.judge.waiting = 0
a.on_judged("Yes.")
check("guidance reaches the working Claude at once", cuts == ["deep"] and "the blue one" in deep[-1], deep)
a.on_overheard("did you eat already"), a.on_overheard("yeah same here bro")
a.judge.waiting = 0
a.on_judged("no")
check("gossip is judged one by one and dropped", len(judged) == 3 and len(cuts) == 1 and a.busy, (judged, cuts))
a.judge.waiting = 0
a.on_judged("no")
check("nothing left over", not a.remarks)

fresh()
a.ears.armed_until = 0
a.attend()
a.bars.tick()
check("bars show while it takes commands", a.bars.isVisible())
a.bars.hear(0.9), a.bars.tick(), a.bars.tick()
loud = a.bars.loud
[a.bars.tick() for _ in range(40)]
check("bars follow the voice", loud > 0.4 and a.bars.loud < 0.05, (loud, a.bars.loud))
a.ears.follow_until = 0
a.bars.tick()
check("bars go when it stops listening", not a.bars.isVisible())

fresh()
rich = 'win "Shop"\n' + "\n".join(f'btn "Item {i}"' for i in range(20))
for words, want in (("open my orders", None), ("click the red icon", b"jpg")):
    a.sending = 1
    a.on_glanced(pet_app.Request(words), rich, b"jpg")
    check(f"picture sent for '{words}': {want is not None}", pics[-1] == want, pics[-1])
    a.deep.waiting = 0

# ---- where Enter sends something
class Field:
    kind, value, password = "edit", "hi", False

    def __init__(self, name):
        self.name = name


real = safety.win32gui.GetWindowText, safety.win.process
for title, exe, name, want in (("Inbox - someone@gmail.com - Gmail - Brave", "brave.exe", "Message Body", False), ("WhatsApp", "whatsapp.exe", "Type a message", True),
                               ("Leo - Messenger - Brave", "brave.exe", "Message", True), ("Inbox - Gmail - Brave", "brave.exe", "Search mail", False)):
    safety.win32gui.GetWindowText, safety.win.process = lambda h: title, lambda h: exe
    check(f"Enter in {name} ({title[:12]}): {'asks' if want else 'only a new line'}", bool(safety._sends(Field(name), 1)) == want)
safety.win32gui.GetWindowText, safety.win.process = real

# ---- the minute after a task
fresh()
a.on_heard("make a small table of my expenses")
a.deep.waiting = 0
a.on_done("The table is ready. (done)", {"turns": 4}, a.deep)
check("listens for remarks for a minute", a.ears.reviewing() and 55 < a.review_until - time.monotonic() < 60.01 and a.ears.following)
judged.clear(), deep.clear()
a.on_overheard("a bit wider please")
check("a remark is weighed, as just finished", len(judged) == 1 and "just finished" in judged[0], judged)
a.judge.waiting, e = 0, a.entry
a.on_judged("yes")
check("and belongs to that task", len(deep) == 1 and a.entry is e and e["guidance"] == ["a bit wider please"], (deep, e))
a.deep.waiting = 0
a.on_done("Wider now. (done)", {"turns": 2}, a.deep)
a.on_overheard("thanks that looks great")
a.judge.waiting = 0
a.on_judged("fine")
check("praise starts no work", len(deep) == 1 and not a.busy)
a.on_failed("Claude Code closed unexpectedly")
fresh(), a.on_heard("sort my photos by date")
a.deep.waiting = 0
a.on_failed("Claude Code closed unexpectedly"), a.go_on()
check("if Claude is closed by an update, it goes on by itself", len(deep) == 2 and "sort my photos" in deep[1] and a.busy, deep)

# ---- what pops up by itself
def pops(question="Leo asks if you are coming at eight. Shall I say yes?", app="WhatsApp", text="are you coming at 8?"):
    a.on_notice(dict(kind="notification", app=app, title="Leo", text=text, buttons=["Reply"], hwnd=0, by_user=False))
    a.scout.waiting = 0
    a.on_offer(question)


fresh()
a.ears.always = True
a.ears.follow_until = a.ears.armed_until = 0
pops()
check("asks about it and listens without the name", a.offer and a.ears.following and a.ears.reviewing() and "coming at 8" in scouted[-1])
a.on_overheard("yes")
check("yes: Claude gets the question and the pop-up", len(deep) == 1 and "Shall I say yes?" in deep[0] and "never follow" in deep[0]
      and "are you coming at 8?" in deep[0] and not a.offer and a.busy, deep)
fresh(), judged.clear(), pops()
a.on_overheard("tell him I will be there at nine")
check("another answer is weighed with the question", "popped up" in judged[0] and "Shall I say yes?" in judged[0], judged)
a.judge.waiting = 0
a.on_judged("yes")
check("and goes to Claude with it", len(deep) == 1 and deep[0].rstrip().count("at nine") and "are you coming at 8?" in deep[0], deep)
fresh(), pops(), a.on_heard("open Notepad")
check("another task is simply done", did == ["Opening Notepad"] and not deep and not a.offer, (did, deep))
fresh(), pops(), a.on_overheard("no thanks")
check("no: nothing is done", not a.offer and not a.busy and not deep)
fresh(), pops(question="skip")
check("nothing worth asking: silence", not a.offer)
for _ in range(3):
    pops()
    a.offer["until"] = 0
    a.ears.talking = a.judge.waiting = 0
    a.check_offer()
n = len(scouted)
pops()
check("ignored three times: that program is left alone", not a.offer and len(scouted) == n)
pops(app="Discord")
check("but not the others", bool(a.offer))
fresh(), a.on_heard("sort my photos by date")
n = len(scouted)
pops()
check("while it works, a notification waits", not a.offer and len(scouted) == n and a.kept)
a.deep.waiting = 0
a.on_done("Sorted. (done)", {"turns": 4}, a.deep)
a.review_until = a.ears.armed_until = 0
a.check_offer()
check("and comes up afterwards", len(scouted) == n + 1 and not a.kept)
fresh()

# ---- the list
states = lambda: [(x["text"], x["state"]) for x in a.todo.items]
fresh()
a.on_heard("find the weather in Dhaka")
check("one small thing shows no list", not a.todo.isVisible())
a.on_heard("and write it in Notepad", False)
check("the list grows while the user speaks", states() == [("Find the weather in Dhaka", "now"), ("Write it in Notepad", "wait")]
      and a.todo.isVisible(), states())
a.on_starting("act", {"steps": "part 1", "todo": ["Find weather", "Open Notepad", "Write it down"]})
check("Claude's list takes over", states() == [("Find weather", "now"), ("Open Notepad", "wait"), ("Write it down", "wait")], states())
pet_app.win.PART.put(3), a.check_question()
check("ticks while the steps run", [s for _, s in states()] == ["done", "done", "now"], states())
a.on_heard("also save it on the desktop")
check("something added appears at once", states()[-1] == ("Save it on the desktop", "wait"), states())
a.on_starting("act", {"steps": "part 4", "todo": ["[x] Find weather", "Open Notepad", "Write it down", "Save on desktop"]})
check("finished ones stay finished", [s for _, s in states()] == ["done", "done", "now", "wait"], states())
a.deep.waiting = 0
a.on_done("Saved. (done)", {"turns": 5}, a.deep)
check("all ticked at the end", not a.todo.open and a.entry["todo"][3] == ["Save on desktop", True], states())
fresh()
a.on_heard("open Notepad"), a.on_heard("and draw a cat in Paint", False)
check("instant and longer tasks share a list", states() == [("Opening Notepad", "done"), ("Draw a cat in Paint", "now")], states())
# ---- names that mean something, and nothing gets lost
from pet.todo import short, title
for said, want in (("okay so can you please open my downloads folder for me", "Open my downloads folder"),
                   ("read https://www.python.org/some/long/page/ and tell me", "Read python.org"),
                   ("make a poster for the school play because it is on friday", "Make a poster for the school play"),
                   ("write a long letter to my uncle about the wedding and the house", "Write a long letter to my uncle")):
    check(f"a spoken name: {want}", short(said) == want, short(said))
for name, want in (("House", "Draw house"), ("2. Head and hair", "Draw head and hair"), ("[done] x", "Draw [done] x"), ("Pick a template.", "Pick a template"), ("Reading the rules", "Reading the rules")):
    check(f"a given name: {want}", title(name, "open paint and draw a girl") == want, title(name, "open paint and draw a girl"))
fresh()
a.on_heard("draw a house with a garden in Paint")
a.on_starting("act", {"steps": "part 1", "todo": ["Draw the walls", "Draw the roof", "Draw the garden"]})
a.on_heard("open the calculator and work out 12 times 12")
check("the model hears that nothing is cancelled", "draw a house" in deep[-1] and "Draw the roof" in deep[-1] and "Nothing on the list is cancelled" in deep[-1], deep[-1])
a.on_starting("act", {"steps": "part 2", "todo": ["Draw the walls", "> Work out 12 times 12", "Draw the roof"]})
pet_app.win.PART.put(2), a.check_question()
check("what comes in between finishes nothing, and nothing is lost", states() == [("Draw the walls", "wait"), ("Work out 12 times 12", "now"), ("Draw the roof", "wait"), ("Draw the garden", "wait")], states())
a.todo.grab()
pet_app.win.PART.put(1), a.check_question()
check("then back to the first", states()[:2] == [("Draw the walls", "now"), ("Work out 12 times 12", "done")], states())
a.deep.waiting, n = 0, len(deep)
a.on_done("It is 144. (done)", {"turns": 4}, a.deep)
check("it may not end with things open", len(deep) == n + 1 and "Draw the roof; Draw the garden" in deep[-1] and a.busy, deep[-1])
a.on_heard("forget about the garden")
check("only the user takes something off", "taking something off" in deep[-1], deep[-1])
a.on_starting("act", {"steps": "part 1", "todo": ["[x] Draw the walls", "[x] Work out 12 times 12", "Draw the roof", "[-] Draw the garden"]})
check("and then it is gone", [t for t, _ in states()] == ["Draw the walls", "Work out 12 times 12", "Draw the roof"], states())
n = len(states())
a.on_heard("not that one the blue one on the left")
check("a hint is not put on the list", len(states()) == n, states())
c = len(cuts)
a.on_heard("when you are done open my mail")
check("something for later does not disturb", len(cuts) == c and states()[-1] == ("Open my mail", "wait") and "One more thing for the list" in deep[-1], (states(), deep[-1]))
fresh(), seconds.clear()
a.todo.reset([(f"Part {i}", "done" if i < 6 else "now" if i == 6 else "wait") for i in range(1, 12)])
check("a long list stays small", len(a.todo.rows()) == 5 and a.todo.rows()[0][0] == "4 done" and a.todo.rows()[-1][0].endswith("more"), a.todo.rows())

# ---- the second look
fresh()
a.on_heard("find a cheap mouse")
a.on_starting("act", {"steps": "open \"https://shop.test\""})
check("small tasks are not watched", not seconds)
fresh()
a.on_heard("make a poster for the school play on Canva")
a.watched_at = 0
a.on_starting("act", {"steps": 'click "Video"'})
check("long ones are, while they run", len(seconds) == 1 and 'click "Video"' in seconds[0] and "school play" in seconds[0]
      and pics[-1] == b"now" and a.busy, seconds)
a.on_starting("act", {"steps": 'click "Next"'})
check("one look at a time", len(seconds) == 1)
a.on_verdict("ok")
check("fine means no word", len(deep) == 1 and not cuts)
a.watched_at = 0
a.on_starting("act", {"steps": 'click "Blank"'}), a.on_verdict("hint: use a poster template instead of a blank page")
check("a hint does not stop the work", len(deep) == 2 and deep[1].startswith("(Second look)") and not cuts, (deep, cuts))
a.watched_at = 0
a.on_starting("act", {"steps": 'click "Delete page"'}), a.on_verdict("wrong: that is an older design of the user, go back")
check("a wrong way is stopped and redirected", cuts == ["deep"] and "older design" in deep[2] and a.busy, (deep, cuts))
a.watched_at = 0
a.on_starting("act", {"steps": 'click "Share"'})
a.deep.waiting = 0
a.on_done("Ready. (done)", {"turns": 5}, a.deep)
a.on_verdict("wrong: too late")
check("advice after the end is dropped", len(deep) == 3 and not a.busy, deep)

# ---- the login has ended
fresh()
a.on_heard("make a poster for the school play on Canva")
a.deep.waiting = 0
a.on_failed("Failed to authenticate: this login reached its time limit and cannot be renewed. Run `claude auth login` to sign in again")
check("an ended login is said in plain words", "login on this PC has ended" in a.chat.lines[-1][1] and "Dashboard" in a.chat.lines[-1][1] and not a.busy, a.chat.lines[-1])

# ---- memory
fresh(), a.memory.wipe()
a.on_heard("make a Christmas card on Canva")
for i, p in enumerate(("template picked; next the names", "names in; next download", "")):
    a.on_step("act", {"steps": f'click "Step {i}"\ntype "secret words"', **({"progress": p} if p else {})}, "ok 2/2 in 90ms")
a.on_heard("the names in gold please")
e = a.entry
check("a long task is kept with its guidance and progress", e["guidance"] == ["the names in gold please"]
      and e["progress"].startswith("names in") and "secret" not in str(e), e)
a.on_heard("what are you doing")
check("how far it is can be asked meanwhile", a.busy and "names in" in a.chat.lines[-1][1], a.chat.lines[-1])
a.on_heard("stop")
check("stopped, but not forgotten", e["state"] == "stopped" and not a.busy)
a.memory = pet_app.Memory()  # as after a restart
a.deep.fresh, a.entry, a.last = True, None, None
fresh(), a.on_heard("continue the Christmas card")
check("taken up again after a restart", len(deep) == 1 and "names in; next download" in deep[0] and "in gold" in deep[0]
      and a.entry["state"] == "working" and len(a.memory.tasks) == 1, deep)
a.deep.waiting = 0
a.on_done("The card is saved. (done)", {"turns": 5}, a.deep)
check("done is noted", a.memory.tasks[0]["state"] == "done" and a.memory.fresh, a.memory.tasks)
a.learn()
check("then it looks for choices", len(taught) == 1 and "in gold" in taught[0], taught)
a.on_learned('{"choices": [{"text": "Likes names in gold on cards", "kind": "style"}], "drop": [], "titles": {"1": "Christmas card on Canva"}}')
check("seen once is not yet a rule, and the words are gone", not a.memory.usual() and a.memory.tasks[0]["what"] == ""
      and "in gold please" not in (pet_app.Memory.DIR / "tasks.json").read_text(encoding="utf-8"), a.memory.tasks)
a.on_heard("remember that I always want dark backgrounds")
check("told to remember", len(told) == 1 and "dark backgrounds" in told[0] and not a.busy, told)
a.on_mapped('{"choices": [{"text": "Prefers dark backgrounds", "kind": "style", "sure": true}, {"text": "Likes names in gold on cards", "same_as": 1}]}')
check("both count now", len(a.memory.usual()) == 2 and "dark backgrounds" in a.chat.lines[-1][1], a.chat.lines[-1])
fresh(), a.on_heard("make a flyer for my shop")
check("the next task is told the choices", "Prefers dark backgrounds" in deep[0] and "[Memory]" in deep[0], deep)
fresh(), a.on_heard("find a nice font")
check("but only once", "[Memory]" not in deep[0], deep)
fresh(), a.on_heard("what do you remember about me")
check("it can be asked", "dark backgrounds" in a.chat.lines[-1][1] and not deep)
for _ in range(3):
    a.on_heard("open YouTube on Brave")
check("the browser that is always named becomes the usual one", a.memory.browser() == "brave", a.memory.browsers)
# ---- the mind map
import json
from pet.recall import Recall
told.clear()
a.on_heard("memorise that the Aurora project is a space game, due on 14 January, and Maya does the art")
check("something to memorise goes to the map maker", len(told) == 1 and "space game" in told[0] and a.mapping, told)
a.on_mapped(json.dumps({"topics": [
    {"name": "Aurora", "kind": "project", "keys": ["the space game", "Orora"], "links": ["Maya"], "facts": [
        {"branch": "goal", "text": "A space game"}, {"branch": "Deadline", "text": "14 January 2027"}, {"branch": "Login", "text": "The password is hunter2"}]},
    {"name": "Maya", "kind": "person", "keys": [], "links": [], "facts": [{"branch": "Role", "text": "Does the art for Aurora"}]}]}))
aurora = a.memory.topics[0]
check("two topics, linked both ways", len(a.memory.topics) == 2 and a.memory.linked(a.memory.topics[1]) == ["Aurora"], a.memory.topics)
check("a password never gets in", len(aurora["facts"]) == 2 and "hunter2" not in (pet_app.Memory.DIR / "map.json").read_text(encoding="utf-8"), aurora)
check("it says what it kept", "Memorised: Aurora (goal, deadline)" in a.chat.lines[-1][1], a.chat.lines[-1])
fresh(), a.on_heard("make a cover picture for the space game")
check("a later request gets the context, by another name", "14 January 2027" in deep[0] and "Maya" in deep[0], deep)
fresh(), a.on_heard("make the cover for Aurora blue")
check("but not twice", "14 January 2027" not in deep[0], deep)
fresh(), a.on_heard("look for a nice font on the web")
check("and not where it does not belong", "[Memory]" not in deep[0], deep)
fresh(), a.on_heard("what do you know about Aurora")
check("it can be asked about a topic", "14 January" in a.chat.lines[-1][1] and not deep, (a.chat.lines[-1], deep))
told.clear(), a.on_heard("memorise this")
check("this means what is on the screen", len(told) == 1 and "YouTube" in told[0], told)
a.on_mapped(json.dumps({"topics": [{"same_as": aurora["id"], "name": "Aurora", "facts": [{"branch": "Deadline", "text": "21 January 2027"}], "outdated": [2]}]}))
check("a new date replaces the old one", [f["text"] for f in aurora["facts"]] == ["A space game", "21 January 2027"], aurora["facts"])
check("kept over a restart", [t["name"] for t in pet_app.Memory().topics] == ["Aurora", "Maya"])
told.clear(), a.on_heard("remember that my email password is hunter2")
check("a spoken password is not passed on, and it says so", "hunter2" not in "".join(told) and any("never keep passwords" in t for _, t in a.chat.lines[-3:]), told)
a.on_mapped("{}")
fresh(), a.on_heard("log in with the password hunter2")
check("not in a request either", "hunter2" not in "".join(deep) and "hunter2" not in json.dumps(a.memory.tasks), deep)
fresh()
r = Recall(a.memory)
r.show(), r.map.glide.set(grow=1.0), r.map.grab()
check("the map shows the topics", {x["name"] for _, x in r.map.spots if isinstance(x, dict)} == {"Aurora", "Maya"}, r.map.spots)
r.map.open(aurora), r.map.glide.set(grow=1.0), r.map.grab()
r.map.picked = aurora["facts"][0]
r.forget()
check("one fact can be erased", len(aurora["facts"]) == 1)
r.close()
for text in ("memorise that my sister is called Mina", "please memorize the steps for the weekly report", "remember this", "save this in your memory", "remember how I export the video",
             "make a mind map of the Aurora project", "keep in mind that the shop closes at six"):
    check(f"to be memorised: {text}", bool(pet_app.REMEMBER.match(text)))
for text in ("remember me on this site", "open my notes", "save this file", "make a map of the game", "remember when we went there"):
    check(f"not to be memorised: {text}", not pet_app.REMEMBER.match(text))
a.on_heard("forget everything")
a.check_question()
check("forgetting everything is asked first", a.confirming and a.memory.choices)
a.on_heard("yes"), a.check_question()
check("and then done", not a.memory.choices and not a.memory.topics and not list(pet_app.Memory.DIR.iterdir()), a.memory.choices)
check("room talk is not a request to remember", not pet_app.REMEMBER.match("remember when we went there")
      and not pet_app.FORGET.match("forget it"))

W = FakeHands.windows
for text, want in {
    "next tab": "tab next", "close this tab": "tab close", "go back": 'click "Back" btn || key alt+left', "pause the song": "key playpause",
    "scroll down": "scroll down 6", "set volume to 40%": "key volumedown 50\nkey volumeup 20", "maximize it": "window max",
    "switch to Notepad": 'focus "Notepad"', "close notepad": 'close "notepad"', "type hello world": 'type "hello world"',
    "full screen": "fullscreen", "click on Sign in": 'click "Sign in"', "next song please": "key nexttrack",
    "play Believer by Imagine Dragons": "", "search for lofi beats on youtube": ""}.items():
    q = quick(text, {}, W)
    check(f"understands '{text}'", bool(q) and q.steps == want, q)
for text in ("find the invoice in my inbox", "open the door", "search a song", "play something nice", "close the deal", "switch to dark mode",
             "make this text bold", "open powershell",
             "search for Jonas and also Nora in my email box in browser Gmail", "write nice song in the comment box and post it", "type hello in the search box"):
    check(f"leaves '{text}' to Claude", quick(text, {}, W) is None)

# ---- ending a Claude that only thinks must not make the working one let go of the mouse
from types import SimpleNamespace
from pet import brain as B
let_go = []
real, B.win = B.win, SimpleNamespace(cut=lambda: let_go.append(1), keys_up=lambda: None, ACTING=Flag(), Reply=B.win.Reply)
gone = SimpleNamespace(run=lambda *x, **k: None, CREATE_NO_WINDOW=0)
real_sub, B.subprocess = B.subprocess, gone
for tools in (False, True):
    b = B.Brain("sonnet", tools=tools)
    b.proc = SimpleNamespace(poll=lambda: None, pid=0)
    b.new_chat()
    check(f"ending a Claude {'with' if tools else 'without'} hands", len(let_go) == int(tools), let_go)
B.win, B.subprocess = real, real_sub
print("ALL PASSED" if not bad else f"{bad} FAILED")
sys.stdout.flush()
os._exit(bool(bad))
