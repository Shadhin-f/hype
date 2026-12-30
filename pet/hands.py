"""Runs instant commands and screen reads inside the pet, without a trip to Claude.

Uses the same PC tools and the same safety checks as Claude does, one job at a time.
"""
import queue
import threading
import time

from PySide6.QtCore import QObject, Signal


class Hands(QObject):
    done = Signal(object, bool, str)  # the job's tag, worked?, result
    glanced = Signal(object, str, object)  # the request, names on screen, picture
    watched = Signal(object, object)  # what for, picture of the screen while Claude works

    def __init__(self):
        super().__init__()
        self.jobs = queue.Queue()
        self.seen = None   # (when, window in front, what was on it)
        self.peeking = False  # a look is already waiting for its turn
        self.windows = []  # (program, title) of open windows, refreshed often
        threading.Thread(target=self._run, daemon=True).start()

    def do(self, tag, steps="", call=None):
        self.jobs.put(("do", tag, steps, call))

    def peek(self):
        """The name was called: look at the screen now, while the request is still being spoken."""
        if not self.peeking:  # one is enough: it will show the latest state
            self.peeking = True
            self.jobs.put(("glance", None, "", None))

    def glance(self, request):
        self.jobs.put(("glance", request, "", None))

    def watch(self, tag):
        self.jobs.put(("watch", tag, "", None))

    def drop(self):
        """Stop: what is running ends now, and what was waiting is forgotten."""
        from fastpc import win
        win.INPUTS.halted = True
        while True:
            try:
                self.jobs.get_nowait()
            except queue.Empty:
                self.peeking = False
                return

    def _run(self):
        # Imported here so that Windows automation belongs to this thread, not to the window thread.
        from fastpc import safety, win
        from fastpc.agent import Agent
        from fastpc.server import log, tidy
        tidy()
        win.INPUTS.start()
        agent = Agent()
        while True:
            try:
                kind, tag, steps, call = self.jobs.get(timeout=1.5)
            except queue.Empty:
                try:
                    self.windows = [(win.process(h).removesuffix(".exe"), win.win32gui.GetWindowText(h))
                                    for h in win.top_windows() if not safety.blocked(h)]
                except Exception:
                    pass
                continue
            t0 = time.perf_counter()
            if kind == "glance" and not tag:
                self.peeking = False
            win.INPUTS.halted = False
            try:
                if kind == "watch":
                    try:
                        picture = agent.snapshot(quiet=True)[1]
                    except Exception:
                        picture = None
                    self.watched.emit(tag, picture)
                    continue
                if kind == "glance":
                    now = (win.foreground(), win.win32gui.GetWindowText(win.foreground()))
                    if not (tag and self.seen and self.seen[1] == now and t0 - self.seen[0] < 1):
                        self.seen = t0, now, agent.snapshot()
                        log(dict(tool="glance", args="", ms=round((time.perf_counter() - t0) * 1000), result="ok"))
                    if tag:
                        self.glanced.emit(tag, *self.seen[2])
                    continue
                self.seen = None  # the screen is about to change
                if call:
                    if win.INPUTS.locked:
                        raise RuntimeError("STOPPED: locked with Ctrl+Alt+S")
                    call()
                    result = "ok"
                else:
                    end = time.perf_counter() + 1
                    while win.ACTING.is_set() and time.perf_counter() < end:
                        time.sleep(0.01)  # a task that was just broken off is letting go
                    agent.hwnd = None  # the user means the window in front
                    result = agent.act(steps, report=False)
            except Exception as e:
                result = str(e)
                if kind == "glance":
                    self.seen = None
                    if tag:
                        self.glanced.emit(tag, "", None)
                    continue
            log(dict(tool="instant", args=steps or str(getattr(tag, "label", tag)),
                     ms=round((time.perf_counter() - t0) * 1000), result=result.splitlines()[0][:160]))
            self.done.emit(tag, result.startswith("ok"), result)
