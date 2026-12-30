"""How many tokens the work takes and what they are worth, in a small pill beside the dragon. Clicks go through it.

The numbers are Claude Code's own. The money is what the tokens would cost at list prices: a Claude plan is not charged for
them one by one. usage.json, beside the memory, holds only sums per day, nothing of what was said or done.
"""
import json
import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter
from PySide6.QtWidgets import QWidget

from fastpc import win

from .glass import ICE, BLUE, Glide, clear, glass, pill


AMBER, RED = QColor(255, 190, 70), QColor(255, 95, 95)


def many(n):
    """12345 -> 12.3k"""
    return f"{n / 1e6:.2f}M" if n >= 999_500 else f"{n / 1e3:.0f}k" if n >= 99_950 else f"{n / 1e3:.1f}k" if n >= 1000 else str(int(n))


def money(usd):
    return "under $0.01" if 0 < usd < 0.005 else f"${usd:,.2f}"


def left(part):
    """How much of a window is left, never better than it is."""
    return max(0, math.floor((1 - part) * 100 + 1e-6))


class Sums:
    """Per day: [new tokens read, tokens read again from Claude's cache, tokens written, US dollars at list prices]"""

    def __init__(self, file):
        self.FILE = file
        try:
            self.days = {k: [float(x) for x in v][:4] for k, v in json.loads(self.FILE.read_text(encoding="utf-8")).items() if len(v) == 4}
        except (OSError, ValueError, TypeError, AttributeError):
            self.days = {}
        self.dirty = False

    def add(self, new=0, again=0, out=0, usd=0.0):
        day = self.days.setdefault(time.strftime("%Y-%m-%d"), [0, 0, 0, 0.0])
        for i, x in enumerate((new, again, out, usd)):
            day[i] += x
        self.dirty = True

    def save(self):
        if self.dirty:
            self.dirty = False
            self.days = dict(sorted(self.days.items())[-60:])
            try:
                self.FILE.parent.mkdir(parents=True, exist_ok=True)
                self.FILE.write_text(json.dumps(self.days), encoding="utf-8")
            except OSError:
                pass

    def of(self, days):
        """(tokens, dollars) of the last so many days"""
        first = time.strftime("%Y-%m-%d", time.localtime(time.time() - (days - 1) * 86400))
        some = [v for k, v in self.days.items() if k >= first]
        return sum(sum(v[:3]) for v in some), sum(v[3] for v in some)


class Spent(QWidget):
    TALL, EDGE, STAY = 22, 6, 9  # height, room for the shadow, seconds it stays after the work

    def __init__(self, title, busy, file):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle(title)
        self.busy, self.sums, self.on = busy, Sums(file), True
        self.eyes, self.eyes_seen = win.Meter("Eyes"), None
        self.windows = {}        # what Claude Code last said about the plan: {"seven_day": (part used, when it starts anew)}
        self.task = [0.0, 0.0]   # tokens and dollars of the work that is going on, or was the last
        self.was_busy, self.until = False, 0.0
        self.right = True        # it ends at the right edge, next to the dragon
        self.changed = lambda: None
        self.type = QFont("Segoe UI", 8)
        self.type.setWeight(QFont.DemiBold)
        self.show_as = Glide(self, self.update, tokens=0.0, usd=0.0, there=0.0)
        self.setFixedSize(300, self.TALL + 2 * self.EDGE)
        self.timer = QTimer(self, timeout=self.tick, interval=250)
        self.timer.start()

    def add(self, new=0, again=0, out=0, usd=0.0):
        self.sums.add(new, again, out, usd)
        self.task[0] += new + again + out
        self.task[1] += usd
        self.show_as.to(tokens=self.task[0], usd=self.task[1])

    def limit(self, windows):
        self.windows.update(windows)
        self.update()

    def week(self):
        """Percent of the week's limit that is left, or None if Claude has not said."""
        part, anew = self.windows.get("seven_day", (None, 0))
        return None if part is None or 0 < anew < time.time() else left(part)

    def tick(self):
        now = self.eyes.read()  # Sonnet, who looks for Opus, runs beside its tools
        if self.eyes_seen is not None and now != self.eyes_seen:
            gone = [max(0, a - b) for a, b in zip(now, self.eyes_seen)]
            self.add(*gone[:3], gone[3] / 1e6)
        self.eyes_seen = now
        busy = self.busy()
        if busy and not self.was_busy and time.monotonic() > self.until:  # new work, not one more word to the last
            self.task = [0.0, 0.0]
            self.show_as.set(tokens=0.0, usd=0.0)
        if busy:
            self.until = time.monotonic() + self.STAY
        elif self.was_busy:
            self.sums.save()
        self.was_busy = busy
        there = self.on and self.task[0] > 0 and time.monotonic() < self.until
        if there and not self.isVisible():
            self.show_as.set(there=0.0)
            self.show()
            self.changed()
        self.show_as.to(there=1.0 if there else 0.0)
        if self.isVisible() and not there and self.show_as["there"] < 0.02:
            self.hide()
            self.changed()

    def label(self):
        s = self.show_as
        return f"{many(s['tokens'])} tokens" + (f"  ·  {money(s['usd'])}" if s["usd"] > 0 else "") + (
            f"  ·  {self.week()}% of week left" if not self.was_busy and self.week() is not None else "")  # when the work is over

    def today(self):
        """For the menu."""
        (a, x), (b, y) = self.sums.of(1), self.sums.of(30)
        plan = []
        for name, key in (("This week", "seven_day"), ("These 5 hours", "five_hour")):
            part, anew = self.windows.get(key, (None, 0))
            if part is not None and anew > time.time():
                plan.append(f"{name}: {left(part)}% of your plan left, until {time.strftime('%a %d %b, %H:%M', time.localtime(anew))}")
        return plan + [f"Today: {many(a)} tokens, worth {money(x)}", f"30 days: {many(b)} tokens, worth {money(y)}",
                "At list prices, as far as known. Your plan is not charged per token."]

    def paintEvent(self, _):
        there, text = self.show_as["there"], self.label()
        wide = QFontMetrics(self.type).horizontalAdvance(text) + 30
        x = self.width() - self.EDGE - wide if self.right else self.EDGE
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setOpacity(there)
        p.translate(0, (1 - there) * 4)
        glass(p, pill(x, self.EDGE, wide, self.TALL), solid=222)
        p.setPen(Qt.NoPen)
        week = self.week()
        low = not self.was_busy and week is not None and week < 15
        p.setBrush(clear(ICE if self.was_busy else (RED if week < 5 else AMBER) if low else BLUE, 230))
        p.drawEllipse(QPointF(x + 12, self.EDGE + self.TALL / 2), 2.6, 2.6)
        p.setPen(QColor(236, 241, 250))
        p.setFont(self.type)
        p.drawText(QRectF(x + 21, self.EDGE, wide - 24, self.TALL), Qt.AlignVCenter | Qt.AlignLeft, text)
