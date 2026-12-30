"""The line for typing: a slim strip of glass that unfolds from the dragon when it is clicked."""
import math
import time

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QConicalGradient, QPainter, QPen
from PySide6.QtWidgets import QLineEdit, QPushButton, QWidget

from .glass import FONT, INK, ICE, BLUE, Glide, clear, glass, pill
from .popup import Popup


class Sign(QPushButton):
    """A button that is only a sign, chosen by its text: Talk, Done, Send, Stop or Continue."""

    def __init__(self, text, parent, **more):
        super().__init__(text, parent, **more)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.before = text
        self.glide = Glide(self, self.update, mix=1.0, over=0.0, ready=0.0)

    def setText(self, text):
        if text == self.text():
            return
        self.before = self.text()
        super().setText(text)
        self.setAccessibleName(text)
        self.glide.set(mix=0.0)
        self.glide.to(mix=1.0)

    def event(self, e):
        if e.type() in (QEvent.Enter, QEvent.Leave):
            self.glide.to(over=1.0 if e.type() == QEvent.Enter else 0.0)
        return super().event(e)

    def sign(self, p, name, strength):
        """Drawn round 0,0."""
        full = name in ("Send", "Stop", "Continue")
        lit = self.glide["ready"] if name == "Send" else 1.0 if full or name == "Done" else 0.0
        over = self.glide["over"]
        if full:
            p.setPen(Qt.NoPen)
            p.setBrush(clear(ICE, (20 + 215 * lit + 20 * over) * strength))
            p.drawEllipse(QPointF(0, 0), 14 + over * 0.8, 14 + over * 0.8)
        elif over or lit:
            p.setPen(Qt.NoPen)
            p.setBrush(clear(ICE if lit else QColor(255, 255, 255), (26 * over + 34 * lit) * strength))
            p.drawEllipse(QPointF(0, 0), 14, 14)
        ink = clear(INK, 255 * strength) if full and lit > 0.5 else clear(ICE if name == "Done" else QColor(255, 255, 255), (150 + 90 * max(over, lit)) * strength)
        p.setPen(QPen(ink, 1.9, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        if name == "Send":
            p.drawLine(QPointF(0, 5.4), QPointF(0, -5))
            p.drawPolyline([QPointF(-4.4, -0.8), QPointF(0, -5.2), QPointF(4.4, -0.8)])
        elif name == "Stop":
            p.setBrush(ink)
            p.drawRoundedRect(QRectF(-3.6, -3.6, 7.2, 7.2), 1, 1)
        elif name == "Continue":
            p.setBrush(ink)
            p.drawPolygon([QPointF(-2.6, -4.4), QPointF(4.6, 0), QPointF(-2.6, 4.4)])
        else:
            p.drawRoundedRect(QRectF(-2.7, -7.5, 5.4, 9.4), 2.7, 2.7)
            p.drawArc(QRectF(-5.6, -6.4, 11.2, 11.2), 200 * 16, 140 * 16)
            p.drawLine(QPointF(0, 5), QPointF(0, 7.4))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        mix = self.glide["mix"]
        for name, much in ((self.before, 1 - mix), (self.text(), mix)):
            if much > 0.01:
                p.save()
                p.translate(self.width() / 2, self.height() / 2)
                p.scale(0.6 + 0.4 * much, 0.6 + 0.4 * much)
                self.sign(p, name, much)
                p.restore()


class Chat(QWidget):
    """Opened by clicking the dragon. What is said appears in the popup."""
    WIDE, TALL, SHADE = 330, 44, 8

    def __init__(self, title):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle(title)
        self.setFixedSize(self.WIDE + 2 * self.SHADE, self.TALL + 2 * self.SHADE)
        self.shut = lambda: None     # called when Esc closes it
        self.active = lambda: False  # is Hype working?
        self.view = QWidget(self)    # as wide as the strip is at the moment
        self.row = QWidget(self.view)
        self.row.setFixedSize(self.WIDE, self.TALL)
        self.box = QLineEdit(self.row, placeholderText="Ask Hype anything")
        self.box.setGeometry(18, 4, self.WIDE - 100, self.TALL - 8)
        self.box.setStyleSheet(f"QLineEdit {{ background: transparent; border: none; color: #F6F7FF; font: 10.5pt {FONT}; "
                               "selection-background-color: #3A70FF; selection-color: #FFFFFF; }")
        look = self.box.palette()
        look.setColor(look.ColorRole.PlaceholderText, QColor(200, 206, 235, 130))
        self.box.setPalette(look)
        self.mic = Sign("Talk", self.row, toolTip="Talk")
        self.go = Sign("Send", self.row, objectName="go")
        self.mic.setGeometry(self.WIDE - 78, 5, 34, 34)
        self.go.setGeometry(self.WIDE - 41, 5, 34, 34)
        self.box.textChanged.connect(lambda t: self.go.glide.to(ready=1.0 if t.strip() else 0.0))
        self.open = False
        self.glide = Glide(self, self._step, show=0.0, wide=float(self.TALL))
        self.glide.pace = dict(show=15, wide=14)
        self.shine = QTimer(self, interval=33, timeout=self.update)
        self.lines = []  # [who, text] with who = you, pet or note
        self.popup = Popup(title)

    # ---------------------------------------------------------------- the strip
    def unfold(self):
        self.open = True
        if not self.isVisible():
            self.glide.set(show=0.0, wide=float(self.TALL))
            self._step()
            self.show()
        self.glide.to(show=1.0, wide=float(self.WIDE))
        self.shine.start()

    def fold(self):
        self.open = False
        self.glide.to(show=0.0, wide=float(self.TALL))

    def _step(self):
        wide, show = self.glide["wide"], self.glide["show"]
        if not self.open and show == 0:
            self.shine.stop()
            return self.hide()
        self.view.setGeometry(round((self.width() - wide) / 2), self.SHADE, round(wide), self.TALL)
        self.row.move(round((wide - self.WIDE) / 2), 0)
        self.setWindowOpacity(show)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        wide = self.glide["wide"]
        shape = pill((self.width() - wide) / 2 + 0.5, self.SHADE + 0.5, wide - 1, self.TALL - 1)
        glass(p, shape, solid=222)
        middle, now = QPointF(self.width() / 2, self.height() / 2), time.monotonic()
        if self.active():  # a light runs round the edge while it works
            light = QConicalGradient(middle, -now * 150 % 360)
            for at, alpha in ((0, 0), (0.12, 230), (0.3, 0), (0.5, 0), (0.62, 150), (0.8, 0), (1, 0)):
                light.setColorAt(at, clear(ICE if at < 0.4 else BLUE, alpha))
            p.setPen(QPen(light, 1.6))
            p.drawPath(shape)
        elif self.mic.text() == "Done":  # listening
            p.setPen(QPen(clear(ICE, 130 + 80 * math.sin(now * 4)), 1.6))
            p.drawPath(shape)
        elif self.box.hasFocus():
            p.setPen(QPen(clear(ICE, 70), 1))
            p.drawPath(shape)

    # ---------------------------------------------------------------- what was said
    def add(self, who, text):
        self.lines.append([who, text])
        del self.lines[:-40]
        self.draw()

    def draw(self, secs=None):
        """Pop up the latest: what was heard, then the reply or what is being done."""
        since = max((i for i, x in enumerate(self.lines) if x[0] == "you"), default=-1)
        heard = self.lines[since][1] if since >= 0 else ""
        new = self.lines[since + 1:]
        reply = max((i for i, x in enumerate(new) if x[0] == "pet"), default=None)
        show = new[-1:] if reply is None else [new[reply]] + new[reply + 1:][-2:]
        self.popup.say(heard, [(who == "pet", text) for who, text in show], secs)

    def recent(self):
        self.popup.say("", [(who == "pet", f"You: {t}" if who == "you" else t)
                            for who, t in self.lines[-14:] if who != "note"][-7:], 15)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.fold()
            self.shut()
