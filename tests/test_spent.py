"""Counting tokens and money, with made-up messages in the form Claude Code sends them. No Claude, nothing on the screen."""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).parent.parent))
from PySide6.QtWidgets import QApplication
from fastpc import win
from pet import spent
from pet.brain import Brain

win_meter = win.Meter
win.Meter = lambda name: win_meter("Test")
qt = QApplication([])
file = Path(tempfile.mkdtemp()) / "usage.json"
busy, bad = [False], 0
s = spent.Spent("x", lambda: busy[0], file)
s.timer.stop()  # step by step here
b = Brain("sonnet", tools=False, prompt="x")
b.spent.connect(s.add)


def check(name, ok, detail=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else detail)


def message(new, again, *written):
    n = b._count({"type": "stream_event", "event": {"type": "message_start", "message": {"usage": {
        "input_tokens": 2, "cache_creation_input_tokens": new - 2, "cache_read_input_tokens": again, "output_tokens": 1}}}}, 99)
    for w in written:
        n = b._count({"type": "stream_event", "event": {"type": "message_delta", "usage": {"output_tokens": w}}}, n)


total = lambda usd: b._count({"type": "result", "total_cost_usd": usd}, 0)
near = lambda x, y: abs(x - y) < 1e-9
s.tick()
busy[0] = True
s.tick()
message(1000, 4000, 20, 60)
check("tokens count as soon as they are known", s.task[0] == 5060, s.task)
total(0.02)
message(100, 5000, 40)
total(0.025)
check("the running total of a conversation is not added twice", s.task[0] == 10200 and near(s.task[1], 0.025), s.task)
message(10, 5100)
check("a reply that is broken off still counts what it read", s.task[0] == 15310, s.task)
b.proc = None
total(0.03)  # started again with the same conversation: Claude Code goes on counting
check("also after it was started again", near(s.task[1], 0.03), s.task)
b.new_chat()
total(0.01)
check("a new conversation begins at nothing", near(s.task[1], 0.04), s.task)
s.eyes.add(500, 1500, 30, 0.002 * 1e6)
s.tick()
check("Sonnet's looks are part of it", s.task[0] == 17340 and near(s.task[1], 0.042), s.task)
s.show_as.set(tokens=s.task[0], usd=s.task[1])
check("label", s.label() == "17.3k tokens  ·  $0.04", s.label())
check("large and small numbers", [spent.many(x) for x in (0, 999, 1000, 99_960, 999_600)] == ["0", "999", "1.0k", "100k", "1.00M"]
      and [spent.money(x) for x in (0, 0.001, 0.05, 1234.5)] == ["$0.00", "under $0.01", "$0.05", "$1,234.50"])
check("it shows while it works", s.isVisible())
event = lambda info: b._count({"type": "rate_limit_event", "rate_limit_info": info}, 0)
soon = time.time() + 9000
check("no word about the limit before Claude has said it", s.week() is None and len(s.today()) == 3)
b.limits.connect(s.limit)
event({"status": "allowed_warning", "rateLimitType": "seven_day", "utilization": 0.885, "unifiedWindows": {
    "five_hour": {"utilization": 0.01, "resetsAt": soon}, "seven_day": {"utilization": 0.885, "resetsAt": soon}}})
check("while it works only tokens and money", "week" not in s.label(), s.label())
busy[0] = False
s.tick()
check("afterwards also what is left of the week, rounded down", s.label().endswith("·  11% of week left"), s.label())
check("the menu has both limits", s.today()[0].startswith("This week: 11%") and s.today()[1].startswith("These 5 hours: 99%"), s.today())
event({"status": "allowed"}), event({"rateLimitType": "seven_day", "utilization": None}), event({"rateLimitType": "overage", "utilization": 1})
check("an event without numbers changes nothing", s.week() == 11)
event({"rateLimitType": "five_hour", "utilization": 0.5, "resetsAt": soon})
check("the short form is understood", s.week() == 11 and s.windows["five_hour"][0] == 0.5)
event({"rateLimitType": "seven_day", "utilization": 1.02, "resetsAt": soon})
check("never below nothing", s.week() == 0)
event({"rateLimitType": "seven_day", "utilization": 0.9, "resetsAt": time.time() - 5})
check("a week that is over is not shown", s.week() is None and "week" not in s.label())
check("and for a moment after it", s.isVisible() and s.show_as.goal["there"] == 1.0)
again = spent.Sums(file)
check("kept for the day", again.of(1)[0] == 17340 and near(again.of(1)[1], 0.042), again.days)
check("only numbers in the file", set(file.read_text()) <= set("0123456789-.,:[]{}\" e"), file.read_text())
busy[0] = True
s.tick()
check("more of the same work adds up", s.task[0] == 17340)
busy[0], s.until = False, time.monotonic() - 1
s.tick(), s.tick()
busy[0] = True
s.until = time.monotonic() - 1
s.was_busy = False
s.tick()
check("new work starts at nothing, the day goes on", s.task == [0.0, 0.0] and s.sums.of(1)[0] == 17340, s.task)
s.sums.days["2001-01-01"] = [5, 5, 5, 1.0]
check("old days are not in the last 30", s.sums.of(30)[0] == 17340)
file.write_text("{broken")
check("a damaged file does no harm", spent.Sums(file).days == {})
s.on = False
message(10, 10, 5)
s.tick()
check("switched off, it still counts but goes away", s.show_as.goal["there"] == 0.0 and s.sums.of(1)[0] == 17365)
print("ALL PASSED" if not bad else f"{bad} FAILED")
sys.exit(bool(bad))
