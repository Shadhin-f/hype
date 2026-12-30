"""Files by command, and reading and writing on the side, with a made-up helper: nothing is opened.

The user's folder is a throw-away one for the whole test, so no command can reach a real file, even if a check were broken.
"""
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from fastpc import files, safety, side
from fastpc.agent import Agent
from fastpc.launch import Refused

bad = 0


def check(name, ok, detail=""):
    global bad
    bad += not ok
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"\n     {detail}"))


def fails(kind, fn, *a):
    try:
        return f"no error: {fn(*a)}"
    except kind:
        return True
    except Exception as e:
        return f"{type(e).__name__}: {e}"


home = Path(os.path.realpath(tempfile.mkdtemp(prefix="hype-test-")))
files.Path.home = classmethod(lambda cls: home)
files.known = lambda name: home / name.capitalize()
for name in files.KNOWN:
    files.known(name).mkdir()
desk = home / "Desktop"
asked = []


def no(what, h):
    asked.append(what)
    raise Refused("no")


safety.ask = no
run = lambda *a: files.command(list(a))

# ---- what is off limits: these only work out a path, nothing is touched
for p in ("C:\\Windows\\System32", "C:\\Program Files", "~\\AppData\\Local", "~\\.ssh", "~\\.claude", "C:\\x.txt", "\\\\server\\share",
          "Desktop\\..\\.codex", "Desktop\\..\\..\\..\\..\\..\\..\\Windows"):
    check(f"off limits: {p}", fails(Refused, files.path, p, False) is True, fails(Refused, files.path, p, False))
check("Desktop is found", files.path("Desktop") == desk and files.path("my downloads") == home / "Downloads")
check("Windows' own folders stay as they are", all(fails(Refused, files._changes, p) is True for p in (home, desk, Path("D:\\"))))
(desk / "tool.exe").write_text("x"), (desk / "plan.docx").write_text("x")
check("programs are not started from a file", fails(Refused, files.can_open, "Desktop\\tool.exe") is True)
check("documents are", files.can_open("Desktop\\plan.docx") == desk / "plan.docx" and files.can_open("Downloads") == home / "Downloads")
check("an app's name is no path", files.can_open("Paint") is None and files.can_open("https://x.org") is None)
check("settings pages", files.settings_page("settings:display") == "ms-settings:display" and files.settings_page("settings: x & calc") is None)

# ---- commands
run("folder", "Desktop\\a\\b")
run("write", "Desktop\\a\\one.txt", "hello\nyou")
check("writes and lists", "one.txt" in run("list", "Desktop\\a") and (desk / "a/one.txt").read_text() == "hello\nyou")
check("never overwrites", fails(FileExistsError, run, "write", "Desktop\\a\\one.txt", "x") is True and (desk / "a/one.txt").read_text() == "hello\nyou")
check("writes no scripts", fails(ValueError, run, "write", "Desktop\\a\\x.bat", "x") is True)
run("copy", "Desktop\\a\\one.txt", "Desktop\\a\\b")
check("copies into a folder", (desk / "a/b/one.txt").exists() and fails(FileExistsError, run, "copy", "Desktop\\a\\one.txt", "Desktop\\a\\b") is True)
run("rename", "Desktop\\a\\one.txt", "two")
check("renames and keeps the kind", (desk / "a/two.txt").exists())
check("a name is only a name", fails(ValueError, run, "rename", "Desktop\\a\\two.txt", "..\\x") is True)
run("move", "Desktop\\a\\two.txt", "Documents\\three.txt")
check("moves", (home / "Documents/three.txt").exists() and not (desk / "a/two.txt").exists())
run("zip", "Desktop\\a"), run("unzip", "Desktop\\a.zip", "Desktop\\out")
check("zips and unzips", (desk / "out/a/b/one.txt").read_text() == "hello\nyou")
check("finds by words", "three.txt" in run("find", "thr") and "nothing" in run("find", "zzz"))
check("removing needs a yes", fails(Refused, run, "recycle", "Documents\\three.txt") is True and "Recycle Bin" in asked[-1] and (home / "Documents/three.txt").exists())
(desk / "passwords.txt").write_text("x")
check("password files are not read", fails(Refused, files.read_text, desk / "passwords.txt") is True)

# ---- reading
html = "<html><head><title>Rules</title><style>x{}</style></head><body><nav>Menu</nav><h1>Group rules</h1><ul><li>No links<li>Be   kind</ul><script>bad()</script></body>"
check("a page as words", side.page_text(html) == "Rules\nGroup rules\n- No links\n- Be kind", repr(side.page_text(html)))
for url in ("http://127.0.0.1/", "http://192.168.0.1/", "http://localhost:80/", "file:///c:/x", "http://u:p@example.org/"):
    check(f"not read: {url}", fails(ValueError, side._public, url) is True, fails(ValueError, side._public, url))


class Helper:
    """Writes slowly, and corrects the text when it hears of the rule."""
    said = []

    def __init__(self, orders):
        pass

    def ask(self, text, secs=0):
        Helper.said.append(text)
        time.sleep(0.15)
        if text.startswith("This has been read now"):
            return "Come to the party" if "No links" in text else "SAME"
        return "Come at nine" if "Change it" in text else "Come to the party https://x.org"

    def stop(self):
        pass


board = home / "side.json"
gate = threading.Event()
side.fetch = lambda url: gate.wait(5) and side.page_text(html)
s = side.Side(Helper, board)
t0 = time.perf_counter()
s.read("rules", "https://group.example/rules")
s.draft("post", "invite to the party", ["rules"])
check("both start at once", time.perf_counter() - t0 < 0.1)
time.sleep(0.3)
check("the text is begun before the rules are read", len(Helper.said) == 1 and "Begin without it" in Helper.said[0] and s.jobs["post"].text)
check("the planner hears that it goes on", "rules (reading), post (writing)" in s.news(), s.news())
check("the pet can show it", '"state": "writing"' in board.read_text("utf-8"))
gate.set()
check("it is corrected once they are there", s.fill("{post}!") == "Come to the party!", s.jobs["post"].text)
news = s.news()
check("both are told, once", "No links" in news and "Come to the party" in news and s.news() == "", news)
s.draft("post", "say nine o'clock")
check("a draft can be changed", s.wait("post") == "Come at nine" and "Change it" in Helper.said[-1])
check("other braces stay", s.fill("{x} {rules2}") == "{x} {rules2}")
check("what is not there cannot be used", fails(ValueError, s.draft, "a", "b", ["nothing"]) is True)


def broken(url):
    raise OSError("no such page")


side.fetch = broken
s.read("gone", "https://x.example/")
s.jobs["gone"].over.wait(2)
check("a page that fails is told", "failed: no such page" in s.news())
s.draft("late", "write it", ["gone"])
check("and the text is written without it", s.wait("late").startswith("Come to the party"))

# ---- as steps
a = Agent()
a.side = side.Side(Helper, board)
a._step('pc list "Desktop\\a\\"')
check("a path that ends in a backslash", a.note.startswith(str(desk)), a.note)
a._step('pc write "Desktop\\new.txt" "one\\ntwo"')
check("lines in a written file", (desk / "new.txt").read_text() == "one\ntwo")
a._step('draft post "invite them"')
a._step('pc write "Desktop\\post.txt" "{post}"')
check("a draft goes into a file", (desk / "post.txt").read_text() == "Come to the party https://x.org")
a.step('pc list "Desktop\\none" || pc list "Desktop\\a"')
check("the second way when the first fails", a.note.startswith(str(desk / "a")), a.note)
check("an unknown command fails", fails(ValueError, a._step, 'pc format "D:"') is True)
print("ALL PASSED" if not bad else f"{bad} FAILED")
sys.exit(bool(bad))
