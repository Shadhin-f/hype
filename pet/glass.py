"""The look of everything Hype shows: deep blue, see-through glass with a fine edge, and movement that glides into place."""
import math
import time

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QLinearGradient, QPainterPath, QPen

# The colours of the energy ring: white-hot cyan, electric blue, a touch of violet, and the deep blue of its middle.
ICE, BLUE, VIOLET, DEEP = QColor(128, 226, 255), QColor(58, 112, 255), QColor(122, 92, 255), QColor(10, 16, 62)
INK = QColor(8, 12, 36)
FONT = "'Segoe UI Variable Text', 'Segoe UI'"


def clear(color, alpha):
    return QColor(color.red(), color.green(), color.blue(), max(0, min(255, int(alpha))))


def glass(p, shape, strength=1.0, solid=190):
    """Soft shadow, dark see-through body, and an edge that catches light at the top."""
    p.setBrush(Qt.NoBrush)
    for i in range(6, 0, -1):
        p.setPen(QPen(QColor(0, 0, 0, int(9 * strength)), 2 * i))
        p.drawPath(shape)
    box = shape.boundingRect()
    p.setPen(Qt.NoPen)
    p.setBrush(clear(INK, solid * strength))
    p.drawPath(shape)
    light = QLinearGradient(box.topLeft(), box.bottomLeft())
    light.setColorAt(0, clear(ICE, 135 * strength))
    light.setColorAt(0.5, clear(BLUE, 80 * strength))
    light.setColorAt(1, clear(BLUE, 130 * strength))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(light, 1))
    p.drawPath(shape)


def pill(x, y, w, h, r=None):
    path = QPainterPath()
    r = min(w, h) / 2 if r is None else r
    path.addRoundedRect(QRectF(x, y, w, h), r, r)
    return path


class Glide:
    """Values that move smoothly to where they should be, also when the goal changes on the way."""

    def __init__(self, widget, moved, **values):
        self.now, self.goal = dict(values), dict(values)
        self.pace = {}  # how quickly each one follows; higher is faster
        self.moved = moved
        self.last = 0.0
        self.timer = QTimer(widget, interval=8, timerType=Qt.PreciseTimer, timeout=self.tick)

    def __getitem__(self, name):
        return self.now[name]

    def to(self, **goals):
        self.goal.update(goals)
        if self.goal != self.now and not self.timer.isActive():
            self.last = time.perf_counter()
            self.timer.start()

    def set(self, **values):
        self.now.update(values), self.goal.update(values)

    def tick(self):
        now = time.perf_counter()
        step, self.last = min(now - self.last, 0.04), now
        for k, goal in self.goal.items():
            gap = goal - self.now[k]
            size = max(1.0, abs(goal))
            self.now[k] = goal if abs(gap) < 0.004 * size else self.now[k] + gap * (1 - math.exp(-step * self.pace.get(k, 16)))
        if self.now == self.goal:
            self.timer.stop()
        self.moved()
