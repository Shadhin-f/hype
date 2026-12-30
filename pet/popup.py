"""What Hype says: a glass bubble that grows out of the dragon, follows its text and fades by itself.
Clicks go through it.

The window itself never changes size while it moves, only what is drawn in it does. That keeps it smooth.
"""
import html

from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QPainter, QPainterPath, QTextDocument
from PySide6.QtWidgets import QWidget

from .glass import FONT, Glide, glass


class Popup(QWidget):
    WIDTH, PAD, TAIL, SHADE = 290, 14, 8, 8

    def __init__(self, title):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle(title)
        self.setFixedSize(self.WIDTH + 2 * (self.PAD + self.SHADE), 420)
        self.below, self.tail_x = False, self.width() / 2  # set by whoever places it
        self.changed = lambda: None                        # called when its size changed
        self.text = ""
        self.new, self.old = self._page(""), None
        self.glide = Glide(self, self._step, w=60.0, h=30.0, show=0.0, mix=1.0, y=0.0)
        self.glide.pace = dict(show=15, mix=13, w=17, h=17, y=17)
        self.timer = QTimer(self, singleShot=True, timeout=self.leave)

    def _page(self, text):
        page = QTextDocument()
        page.setDocumentMargin(0)
        page.setHtml(f'<div style="font-family:{FONT}">{text}</div>')
        page.setTextWidth(self.WIDTH)
        page.setTextWidth(min(self.WIDTH, max(24, page.idealWidth() + 1)))
        return page

    @property
    def tall(self):
        """How much room the bubble needs, whatever it is growing or shrinking to."""
        return int(self.glide.goal["h"] + 2 * self.SHADE + self.TAIL)

    def say(self, heard, lines, secs=None):
        """heard: what the user said. lines: (big?, text)."""
        out = []
        if heard:
            out.append(f'<p style="margin:0 0 5px 0; color:#93A4DC; font-size:9pt">{html.escape(heard[:140])}</p>')
        for i, (big, text) in enumerate(lines):
            style = "color:#F6F7FF; font-size:10.5pt" if big else "color:#8FDDFF; font-size:9pt"
            text = html.escape(text[:420]).replace("\n", "<br>")
            out.append(f'<p style="margin:{4 if i else 0}px 0 0 0; {style}">{text}</p>')
        words = "|".join([heard] + [t for _, t in lines])
        page = self._page("".join(out))
        more = words.startswith(self.text) and self.text  # only goes on: no need to blend
        if words != self.text and not more and self.glide["show"] > 0.3:
            self.old = self.new
            self.glide.set(mix=0.0)
        self.new, self.text = page, words
        w, h = page.textWidth() + 2 * self.PAD, page.size().height() + 2 * self.PAD - 4
        if self.glide["show"] < 0.05:
            self.glide.set(w=w * 0.72, h=h * 0.8, mix=1.0, y=0.0)
        self.setFixedHeight(max(420, int(h + 2 * self.SHADE + self.TAIL)))
        self.glide.to(w=w, h=h, show=1.0, mix=1.0)
        if not self.isVisible():
            self.show()
        self.changed()
        self.update()
        self.timer.start(int(1000 * (secs or 3.5 + sum(len(t) for _, t in lines) / 16)))

    def put(self, x, y, smooth=False):
        """Where its window belongs. smooth: glide there."""
        if smooth and self.isVisible():
            self.glide.now["y"] = self.y() - y if abs(self.y() - y) < 120 else 0.0
            self.glide.to(y=0.0)
        else:
            self.glide.set(y=0.0)
        self.at = x, y
        self.move(x, round(y + self.glide["y"]))

    at = (0, 0)

    def leave(self):
        self.timer.stop()
        self.glide.to(show=0.0)
        self.changed()

    def left(self):
        """Where the bubble begins on the screen, or None if there is none."""
        w = self.glide.goal["w"]
        return self.at[0] + max(self.SHADE, min(self.tail_x - w / 2, self.width() - self.SHADE - w)) if self.glide.goal["show"] else None

    def _step(self):
        if self.glide["show"] == 0 == self.glide.goal["show"]:
            self.old = None
            return self.hide()
        if self.glide["mix"] == 1:
            self.old = None
        y = round(self.at[1] + self.glide["y"])
        if y != self.y():
            self.move(self.at[0], y)
        self.update()

    def shape(self):
        g, s = self.glide, self.SHADE
        w, h = g["w"], g["h"]
        slide = (1 - g["show"]) * 10  # it comes out of the dragon, and goes back into it
        x = max(s, min(self.tail_x - w / 2, self.width() - s - w))
        y = s + self.TAIL - slide if self.below else self.height() - s - self.TAIL - h + slide
        path = QPainterPath()
        path.addRoundedRect(x, y, w, h, 15, 15)
        at = max(x + 24, min(self.tail_x, x + w - 24))
        base, tip = (y + 1, y - self.TAIL) if self.below else (y + h - 1, y + h + self.TAIL)
        tail = QPainterPath(QPointF(at - 10, base))
        tail.cubicTo(QPointF(at - 4, base), QPointF(at - 2.5, tip), QPointF(at, tip))
        tail.cubicTo(QPointF(at + 2.5, tip), QPointF(at + 4, base), QPointF(at + 10, base))
        tail.closeSubpath()
        return path.united(tail), QPointF(x + self.PAD, y + self.PAD - 2), path

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        shape, at, body = self.shape()
        p.setOpacity(self.glide["show"])
        glass(p, shape, solid=226)
        p.setClipPath(body)
        p.translate(at)
        mix = self.glide["mix"]
        if self.old and mix < 1:
            p.setOpacity(self.glide["show"] * max(0.0, 1 - mix * 1.8))
            self.old.drawContents(p)
            p.translate(0, (1 - mix) * 6)
        p.setOpacity(self.glide["show"] * mix)
        self.new.drawContents(p)
