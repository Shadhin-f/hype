"""Little sound bars beside the dragon: shown while it takes commands without its name, moving with the voice."""
import math
import time

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

from .glass import BLUE, ICE


class Bars(QWidget):
    COUNT, BAR, GAP, TALL = 5, 3, 3, 21  # in screen pixels; blocky, like the dragon

    def __init__(self, title, listening):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.listening = listening
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle(title)
        self.setFixedSize(self.COUNT * (self.BAR + self.GAP) + 13, self.TALL + 12)
        self.voice = self.loud = 0.0
        self.shown = lambda: None  # called when it appears
        self.timer = QTimer(self, timeout=self.tick, interval=150)
        self.timer.start()

    def hear(self, level):
        self.voice = max(self.voice, level)

    def tick(self):
        if self.listening() != self.isVisible():
            self.setVisible(not self.isVisible())
            self.timer.setInterval(33 if self.isVisible() else 150)
            if self.isVisible():
                self.shown()
        self.loud += (self.voice - self.loud) * (0.6 if self.voice > self.loud else 0.18)
        self.voice *= 0.6
        if self.isVisible():
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setPen(Qt.NoPen)
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(QColor(8, 12, 36, 215))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 9, 9)
        p.setRenderHint(QPainter.Antialiasing, False)
        t = time.monotonic()
        for i in range(self.COUNT):
            middle = 1 - abs(i - self.COUNT // 2) * 0.22
            rest = 0.2 + 0.09 * math.sin(t * 3.2 + i * 0.9)  # breathing while nobody speaks
            wave = self.loud * middle * (0.62 + 0.38 * math.sin(t * 17 + i * 2.1))
            tall = 3 * max(1, round(min(1.0, rest + wave) * self.TALL / 3))
            p.setBrush(ICE if self.loud > 0.12 else BLUE)
            p.drawRect(8 + i * (self.BAR + self.GAP), (self.height() - tall) // 2, self.BAR, tall)
