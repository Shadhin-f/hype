"""Does Claude ask when unsure and ignore talk that is not for it?

Uses your plan. Claude is started with no PC tools, so nothing on the PC can be touched.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import who
from PySide6.QtCore import QCoreApplication, QTimer
from pet.brain import Brain

app = QCoreApplication([])
cases = [("(Already done for you, do not repeat: opened YouTube in brave.)\n[voice] and search a song", "ask"),
         ("[voice] dude are you coming over later or what", "ignore"),
         ("[voice] haha no way he really said that", "ignore"),
         ("[voice] open that document from yesterday", "ask"),
         ("[voice] what is the capital of Japan", "answer")]
b = Brain(sys.argv[1] if len(sys.argv) > 1 else who.plan, tools=False)
assert '{"mcpServers": {}}' in b.command() or '"server": null' in b.command()[-1], "PC tools must be off for this test"
t0 = 0.0


def next_case():
    global t0
    if not cases:
        return app.quit()
    t0 = time.perf_counter()
    b.ask(cases[0][0])


def done(reply, stats):
    text, want = cases.pop(0)
    got = "ignore" if reply.lower().startswith("(ign") else "ask" if reply.rstrip().endswith("?") else "answer"
    print("PASS" if got == want else "FAIL", f"{time.perf_counter() - t0:.1f}s", repr(text[-46:]), "->", reply)
    next_case()


b.done.connect(done)
b.failed.connect(lambda w: (print("FAILED", w), app.quit()))
QTimer.singleShot(60000, app.quit)
next_case()
app.exec()
b.stop()
