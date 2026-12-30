"""While Hype is working the mouse pointer glows in electric blue, a ring of light glides along with it, and every click sends out a wave.

It is the real pointer that changes its look, so nothing lags behind it. Windows' own (or the user's) pointers come back when
the work is over; nothing is saved in Windows, so a restart brings them back in any case.
"""
import ctypes
import ctypes.wintypes as w

import time

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QCursor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient
from PySide6.QtWidgets import QWidget

from fastpc import safety, win

from .glass import BLUE, DEEP, ICE, clear
from .orb import WHITE, draw_orb

user32, gdi32 = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")


class _Icon(ctypes.Structure):
    _fields_ = [("icon", w.BOOL), ("x", w.DWORD), ("y", w.DWORD), ("mask", w.HBITMAP), ("color", w.HBITMAP)]


user32.CreateIconIndirect.restype, user32.CreateIconIndirect.argtypes = w.HANDLE, [ctypes.POINTER(_Icon)]
user32.SetSystemCursor.argtypes = [w.HANDLE, w.DWORD]
gdi32.CreateBitmap.restype, gdi32.CreateBitmap.argtypes = w.HBITMAP, [ctypes.c_int, ctypes.c_int, w.UINT, w.UINT, ctypes.c_void_p]
gdi32.DeleteObject.argtypes = [w.HANDLE]
SIZE = 32  # the drawings below are made for this size


def _path(*points):
    p = QPainterPath()
    p.addPolygon(QPolygonF([QPointF(x, y) for x, y in points]))
    p.closeSubpath()
    return p


def _arrow():
    """(shape, point that clicks, how round its corners are)"""
    return _path((0, 0), (5.9, 18.2), (9.5, 10.3), (17.6, 6.9)).translated(4.6, 4.4), (3, 3), 2.6


def _text():
    p = QPainterPath()
    p.addRoundedRect(QRectF(15.1, 7, 1.8, 18), 0.6, 0.6)
    for y, up in ((7, -1), (25, 1)):
        for side in (-1, 1):
            q = QPainterPath(QPointF(16, y - up * 1.4))
            q.quadTo(QPointF(16 + side * 0.6, y + up * 1.4), QPointF(16 + side * 4, y + up * 1.6))
            q.lineTo(QPointF(16 + side * 4, y + up * 0.1))
            q.quadTo(QPointF(16 + side * 1.4, y), QPointF(16, y - up * 3))
            p = p.united(q)
    return p, (16, 16), 0.4


def _hand():
    p = QPainterPath()
    p.addRoundedRect(QRectF(10, 3, 4.4, 18), 2.2, 2.2)
    for x, y in ((13.6, 10.4), (17.2, 11.2), (20.8, 12.4)):
        q = QPainterPath()
        q.addRoundedRect(QRectF(x, y, 4.4, 12), 2.2, 2.2)
        p = p.united(q)
    palm = QPainterPath()
    palm.addRoundedRect(QRectF(10, 15, 15.2, 12.4), 4.5, 4.5)
    thumb = QPainterPath(QPointF(11, 23.4))
    thumb.cubicTo(QPointF(8, 20), QPointF(7.6, 18), QPointF(5.4, 16.8))
    thumb.cubicTo(QPointF(4.2, 15.6), QPointF(6, 13.6), QPointF(8, 14.8))
    thumb.lineTo(QPointF(12, 18))
    thumb.closeSubpath()
    return p.united(palm).united(thumb), (12, 3), 0.5


SHAPES = {32512: _arrow, 32513: _text, 32649: _hand}  # Windows' numbers for arrow, text and link


def draw(shape, size=SIZE):
    """(picture, point that clicks)"""
    path, at, soft = shape()
    img = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / SIZE, size / SIZE)
    pen = lambda color, width: QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setBrush(Qt.NoBrush)
    for more, alpha in ((7.0, 26), (5.4, 44), (4.0, 80)):  # its glow
        p.setPen(pen(clear(BLUE, alpha), soft + more))
        p.drawPath(path)
    p.setPen(pen(DEEP, soft + 3.0))  # so that it stands out on white as well
    p.drawPath(path)
    p.setPen(pen(WHITE, soft + 1.7))
    p.drawPath(path)
    box = path.boundingRect()
    colours = QLinearGradient(box.topLeft(), box.bottomRight())
    colours.setColorAt(0, ICE)
    colours.setColorAt(0.35, BLUE)
    colours.setColorAt(1, QColor(24, 30, 150))
    p.setPen(pen(QBrush(colours), soft))
    p.setBrush(colours)
    p.drawPath(path)
    if shape is _hand:  # the lines between the fingers
        p.setPen(pen(QColor(255, 255, 255, 220), 1.0))
        for x, y in ((14.2, 14.5), (17.6, 15), (21.2, 15.6)):
            p.drawLine(QPointF(x, y), QPointF(x, y + 4.2))
    p.end()
    return img, (round(at[0] * size / SIZE), round(at[1] * size / SIZE))


def put_on():
    """All programs show these instead of the usual three."""
    size = max(32, min(96, user32.GetSystemMetrics(13)))  # as large as the user's own
    for number, shape in SHAPES.items():
        img, (x, y) = draw(shape, size)
        img = img.convertToFormat(QImage.Format_ARGB32)
        color = gdi32.CreateBitmap(size, size, 1, 32, bytes(img.constBits()))
        mask = gdi32.CreateBitmap(size, size, 1, 1, bytes(size * ((size + 15) // 16) * 2))
        cursor = user32.CreateIconIndirect(ctypes.byref(_Icon(False, x, y, mask, color)))
        gdi32.DeleteObject(color), gdi32.DeleteObject(mask)
        if cursor:
            user32.SetSystemCursor(cursor, number)  # Windows takes the handle over


def take_off():
    """The pointers the user has chosen in Windows."""
    user32.SystemParametersInfoW(0x0057, 0, None, 0)


class Ripple(QWidget):
    """Rings of light that run outwards from where the mouse was clicked, and fade."""
    R, LAST = 48, 0.6  # half the size of its little window; seconds

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle(safety.PET)  # the agent leaves windows with this title alone
        self.setFixedSize(self.R * 2, self.R * 2)
        self.born = 0.0

    def begin(self, at):
        self.born = time.perf_counter()
        self.move(at.x() - self.R, at.y() - self.R)
        if not self.isVisible():
            self.show()
            user32.SetWindowDisplayAffinity(w.HWND(int(self.winId())), 0x11)  # Hype's own eyes do not see it
        self.update()

    def tick(self):
        if self.isVisible():
            if time.perf_counter() - self.born > self.LAST:
                self.hide()
            else:
                self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        self.draw(p, (time.perf_counter() - self.born) / self.LAST)

    def draw(self, p, t):
        mid = QPointF(self.R, self.R)
        flash = max(0.0, 1 - t * 3.2)
        if flash:
            light = QRadialGradient(mid, 22)
            light.setColorAt(0, clear(WHITE, 210 * flash)), light.setColorAt(0.4, clear(ICE, 120 * flash)), light.setColorAt(1, clear(BLUE, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(light)
            p.drawEllipse(mid, 22, 22)
        p.setBrush(Qt.NoBrush)
        for late, far, colour, width in ((0.0, 42, BLUE, 2.6), (0.10, 34, ICE, 1.6), (0.24, 24, WHITE, 0.9)):  # each a little later
            k = (t - late) / (1 - late)
            if not 0 <= k < 1:
                continue
            r, left = 4 + (far - 4) * (1 - (1 - k) ** 3), (1 - k) ** 1.5  # quick at first, then slowing down
            for wide, much in ((4.5, 0.16), (2.2, 0.35), (1.0, 0.95)):
                p.setPen(QPen(clear(colour, 255 * much * left), width * wide * (0.4 + 0.6 * left)))
                p.drawEllipse(mid, r, r)


class Halo(QWidget):
    """A small ring of energy that glides after the pointer while Hype has the mouse."""
    R = 42

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle(safety.PET)
        self.setFixedSize(self.R * 2, self.R * 2)
        self.x_, self.y_, self.there, self.time, self.beat, self.last = 0.0, 0.0, 0.0, 0.0, 0.0, 0.0

    def tick(self, on):
        now = time.perf_counter()
        step, self.last = min(0.05, now - self.last), now
        at = QCursor.pos()
        if on and not self.isVisible():
            self.x_, self.y_, self.there = at.x(), at.y(), 0.0
            self.move(at.x() - self.R, at.y() - self.R)
            self.show()
            user32.SetWindowDisplayAffinity(w.HWND(int(self.winId())), 0x11)
        if not self.isVisible():
            return
        self.there += ((1.0 if on else 0.0) - self.there) * (1 - 0.5 ** (step / 0.09))
        if not on and self.there < 0.02:
            return self.hide()
        follow = 1 - 0.5 ** (step / 0.028)
        gap = abs(at.x() - self.x_) + abs(at.y() - self.y_)
        self.x_ += (at.x() - self.x_) * follow
        self.y_ += (at.y() - self.y_) * follow
        self.beat *= 0.5 ** (step / 0.12)
        self.time += step * (1.2 + min(2.5, gap / 40))  # it whirls while it moves
        self.move(round(self.x_) - self.R, round(self.y_) - self.R)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        self.draw(p)

    def draw(self, p):
        draw_orb(p, QPointF(self.R, self.R), 21 * (1.5 - 0.5 * self.there) * (1 - 0.18 * self.beat), self.time, self.there * 0.72, self.beat, detail=0.5, hollow=True)


class Pointer(QObject):
    def __init__(self, busy):
        super().__init__()
        self.busy = busy  # is a task running?
        self.ripples = [Ripple() for _ in range(5)]  # quick clicks: the older ones may still be fading
        self.halo = Halo()
        self.used, self.down = False, False
        take_off()  # in case it was ended in the middle of its work the last time
        self.timer = QTimer(timeout=self.tick, interval=60, timerType=Qt.PreciseTimer)
        self.timer.start()

    def tick(self):
        acting = win.ACTING.is_set()
        used = acting or (self.used and self.busy())  # stays while Claude thinks
        if used != self.used:
            self.used = used
            put_on() if used else take_off()
            self.timer.setInterval(16 if used or self.halo.isVisible() else 60)
        state = user32.GetAsyncKeyState(1)
        down = bool(state & 0x8000)
        if acting and (state & 1 or down) and not (down and self.down):  # pressed just now, or since the last look
            min(self.ripples, key=lambda r: r.born).begin(QCursor.pos())
            self.halo.beat = 1.0
        self.down = down
        for r in self.ripples:
            r.tick()
        self.halo.tick(acting)

    def stop(self):
        self.timer.stop()
        self.halo.hide()
        for r in self.ripples:
            r.hide()
        take_off()
