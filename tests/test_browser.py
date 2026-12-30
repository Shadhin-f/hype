"""Tabs, sliders and what needs a yes, in a separate throw-away Brave window with local pages. Hands off the PC."""
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from fastpc import launch, safety, win
from fastpc.agent import Agent
from fastpc.launch import quick

asked, answer = [], [False]


def ask(what, h):
    asked.append(what)
    if not answer[0]:
        raise safety.Refused("no: " + what)


safety.ask = ask
win.INPUTS.start()
bad = 0


def check(name, ok, detail=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"\n     {detail}", flush=True)


page = """<title>{t}</title><body style="font:20px sans-serif;height:4000px"><h1>{t}</h1>
<input type=range min=0 max=100 value=10 aria-label="Volume" style="width:300px" oninput="v.textContent='vol '+this.value"> <span id=v></span><br>
<button onclick="o.textContent='subscribed'">Subscribe</button> <button onclick="o.textContent='applied'">Apply</button><br>
<input aria-label="Add a comment" id=c> <button onclick="o.textContent='commented '+c.value">Comment</button><br>
<a href="{n}">Send me an angel, live concert video</a><p id=o></p><p id=s style="position:fixed;bottom:0"></p>
<script>onscroll=()=>s.textContent='scrolled '+Math.round(scrollY); c.onkeydown=e=>{{if(e.key=='Enter')o.textContent='entered '+c.value}}</script>"""
tmp = Path(tempfile.mkdtemp())
(tmp / "one.html").write_text(page.format(t="Page One", n="two.html"), encoding="utf-8")
(tmp / "two.html").write_text(page.format(t="Page Two", n="one.html"), encoding="utf-8")
proc = subprocess.Popen([launch.browser_path("brave"), f"--user-data-dir={tmp / 'profile'}", "--no-first-run",
                         "--no-default-browser-check", "--disable-sync", "--force-renderer-accessibility", "--window-size=1100,850",
                         (tmp / "one.html").as_uri(), (tmp / "two.html").as_uri()])
try:
    a = Agent()
    h = None
    for _ in range(100):
        h = next((x for x in win.top_windows() if win.win32gui.GetWindowText(x).startswith(("Page One", "Page Two"))), None)
        if h:
            break
        time.sleep(0.1)
    time.sleep(1.5)
    a.hwnd = h
    a.shot_at = time.time() + 999  # a running Hype's pictures do not matter here
    title = lambda: win.win32gui.GetWindowText(h)
    win.bring_front(h)
    first = title()[:8]
    r = a.act(quick("next tab").steps)
    time.sleep(0.3)
    check("next tab, by the mouse", r.startswith("ok") and title()[:8] != first, (r, title()))
    r = a.act('slide "Volume" 50%\nexpect "vol 5"')
    check("slider to half", r.startswith("ok"), r)
    r = a.act('click "Subscribe"\nexpect "subscribed"\nclick "Apply"\nexpect "applied"')
    check("ordinary buttons need no permission", r.startswith("ok") and not asked, (r, asked))
    r = a.act('click "Add a comment"\ntype "nice song"\nclick "Comment" btn')
    check("a comment needs a yes, and shows the text", r.startswith("REFUSED") and "nice song" in asked[-1], (r, asked))
    r = a.act("click \"Add a comment\"\nkey enter")
    check("so does sending it with Enter", r.startswith("REFUSED") and len(asked) == 2, (r, asked))
    answer[0] = True
    r = a.act('click "Comment" btn\nexpect "commented nice song"')
    check("after a yes it is posted", r.startswith("ok"), r)
    n, now = len(asked), title()[:8]
    r = a.act(f'click "Send me an angel" link\nexpect "{"Page Two" if now == "Page One" else "Page One"}"')
    check("a video title with 'send' is just a link", r.startswith("ok") and len(asked) == n, (r, asked))
    r = a.act(quick("go back").steps + f'\nexpect "{now}"')
    check("back, by the mouse", r.startswith("ok"), r)
    r = a.act(quick("scroll down").steps + '\nexpect "scrolled"')
    check("scrolling", r.startswith("ok"), r)
    r = a.act(quick("open a new tab").steps)
    time.sleep(0.5)
    check("new tab, by the mouse", r.startswith("ok") and "Page" not in title(), (r, title()))
    r = a.act('close "Page Two"')
    time.sleep(0.5)
    left = [t.name[:12] for t in a.tabs(h)]
    check("closing a tab by name leaves the browser open", win.win32gui.IsWindow(h) and len(left) == 2
          and not any("Two" in x for x in left), (r, left))
finally:
    subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    time.sleep(0.5)
    shutil.rmtree(tmp, ignore_errors=True)
print("ALL PASSED" if not bad else f"{bad} FAILED")
