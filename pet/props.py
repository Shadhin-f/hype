"""Little things Hype holds or conjures up. Drawn in the dragon's own space, which faces left."""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPen

INK, PAPER, GOLD, SKY = QColor("#0B0C14"), QColor("#FFF3DC"), QColor("#FFC857"), QColor("#6FE3FF")
ROSE, EMBER, PURPLE, GREY = QColor("#E8697D"), QColor("#FF8F5A"), QColor("#8F9BFF"), QColor("#8F97B8")


def blob(p, colour, x, y, rx, ry=None):
    p.setPen(Qt.NoPen)
    p.setBrush(colour)
    p.drawEllipse(QPointF(x, y), rx, ry or rx)


def poly(p, colour, *pts):
    p.setPen(Qt.NoPen)
    p.setBrush(colour)
    p.drawPolygon([QPointF(*q) for q in pts])


def stroke(p, colour, width, *pts):
    p.setPen(QPen(colour, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    p.drawPolyline([QPointF(*q) for q in pts])


def glyph(p, side, x, y, scale, colour, *pts):
    """A letter-like shape that still reads correctly when the dragon faces right."""
    p.save()
    p.translate(x, y)
    p.scale(side * scale, scale)
    stroke(p, colour, 3.4, *pts)
    p.restore()


def heart(p, x, y, r):
    blob(p, ROSE, x - r * .5, y, r * .62)
    blob(p, ROSE, x + r * .5, y, r * .62)
    poly(p, ROSE, (x - r * 1.05, y + r * .2), (x + r * 1.05, y + r * .2), (x, y + r * 1.4))


def draw_prop(p, name, t, side, level=0.0):
    s = math.sin
    if name in ("fire", "smoke", "puff"):
        p.translate(-13, 17)  # at the mouth
    if name == "waves":
        p.setBrush(Qt.NoBrush)
        for i in range(2):
            p.setPen(QPen(SKY, 3.2, Qt.SolidLine, Qt.RoundCap))
            r = 48 + i * 9 + level * 5
            p.drawArc(QRectF(-30 - r, -108 - r, r * 2, r * 2), 128 * 16, 34 * 16)
    elif name == "dots":
        for i in range(3):
            blob(p, GOLD, -62 + i * 12, -143 - 4 * abs(s(t * 5 - i * .7)), 3.8)
    elif name == "book":
        poly(p, ROSE, (-88, -40), (-66, -34), (-44, -40), (-44, -11), (-66, -5), (-88, -11))
        poly(p, PAPER, (-85, -40), (-66, -35), (-66, -9), (-85, -14))
        poly(p, PAPER, (-47, -40), (-65, -35), (-65, -9), (-47, -14))
        for i in range(3):
            stroke(p, GREY, 1.8, (-81, -33 + i * 6), (-71, -30.5 + i * 6))
            stroke(p, GREY, 1.8, (-60, -30.5 + i * 6), (-51, -33 + i * 6))
        flip = (t * .6) % 1
        if flip < .35:  # a page turning
            x = -47 - flip / .35 * 38
            poly(p, QColor("white"), (-66, -35), (x, -46 + abs(x + 66) * .3), (x, -20 + abs(x + 66) * .3), (-66, -9))
    elif name == "lens":
        x, y = -70 + s(t * 2) * 5, -56 + s(t * 4) * 3
        stroke(p, GOLD, 5, (x + 9, y + 10), (x + 19, y + 21))
        blob(p, GOLD, x, y, 14)
        blob(p, SKY, x, y, 10.5)
        stroke(p, QColor("white"), 2.6, (x - 5, y - 1), (x - 1, y - 6))
    elif name == "keys":
        p.setPen(Qt.NoPen)
        p.setBrush(GREY)
        p.drawRoundedRect(QRectF(-92, -9, 50, 10), 3, 3)
        lit = int(t * 14) % 6
        for i in range(6):
            blob(p, GOLD if i == lit else PAPER, -87 + i * 8, -6, 2.6, 2.2)
        for i in range(2):  # letters flying up
            k = (t * 1.4 + i * .5) % 1
            blob(p, SKY, -80 + i * 22 + s(k * 6) * 3, -14 - k * 34, 2.8 * (1 - k) + 1)
    elif name == "button":
        down = max(0, s(t * 8)) * 4
        p.setPen(Qt.NoPen)
        p.setBrush(GREY)
        p.drawRoundedRect(QRectF(-86, -5, 34, 6), 2, 2)
        p.setBrush(ROSE)
        p.drawRoundedRect(QRectF(-81, -13 + down, 24, 9 - down), 3, 3)
        if down > 2:
            for a, b in ((-90, -20), (-69, -26), (-48, -20)):
                stroke(p, GOLD, 2.6, (a, b), (a + (a + 69) * .25, b - 5))
    elif name == "page":
        p.setPen(Qt.NoPen)
        p.setBrush(PAPER)
        p.drawRoundedRect(QRectF(-90, -56, 32, 46), 3, 3)
        for i in range(5):
            y = (i * 9 + t * 26) % 42
            stroke(p, GREY, 2, (-85, -53 + y), (-64 - (i % 2) * 6, -53 + y))
    elif name == "hourglass":
        poly(p, PAPER, (-80, -34), (-58, -34), (-58, -31), (-68, -18), (-58, -5), (-58, -2), (-80, -2), (-80, -5), (-70, -18), (-80, -31))
        k = (t * .5) % 1
        poly(p, GOLD, (-77 + k * 7, -30 + k * 10), (-61 - k * 7, -30 + k * 10), (-69, -19))
        poly(p, GOLD, (-77, -4), (-61, -4), (-69, -5 - k * 9))
    elif name in ("question", "alert"):
        y = -150 + s(t * 6) * 3
        colour = GOLD if name == "question" else ROSE
        if name == "question":
            glyph(p, side, -54, y, 1, colour, (-6, -5), (-4, -10), (3, -11), (7, -6), (4, -1), (0, 2), (0, 6))
        else:
            glyph(p, side, -54, y, 1, colour, (0, -10), (0, 4))
        blob(p, colour, -54, y + 13, 2.4)
    elif name == "sparkles":
        for i in range(6):
            a, k = i * 1.05 + .4, (t * .9 + i * .17) % 1
            x, y, r = math.cos(a) * (40 + k * 48), -70 - s(a) * (30 + k * 48), 6 * (1 - k) + 1.5
            c = (GOLD, SKY, ROSE)[i % 3]
            stroke(p, c, 2.6, (x - r, y), (x + r, y))
            stroke(p, c, 2.6, (x, y - r), (x, y + r))
    elif name in ("smoke", "puff"):
        for i in range(3):
            k = (t * (.7 if name == "smoke" else 1.6) + i * .33) % 1
            blob(p, GREY, -68 - k * 16, -108 - k * 30 + i * 3, 2.5 + k * 5)
    elif name == "fire":
        for colour, size in ((ROSE, 1.0), (EMBER, .74), (GOLD, .46)):
            w = 11 * size + s(t * 40) * 1.5
            tip = -64 - 26 * size - s(t * 31) * 3
            path = QPainterPath(QPointF(-58, -92))
            path.cubicTo(-68, -96 - w, -80, -94 - w, tip, -88 + s(t * 27) * 4)
            path.cubicTo(-80, -86 + w, -68, -84 + w, -58, -88)
            p.setPen(Qt.NoPen)
            p.setBrush(colour)
            p.drawPath(path)
    elif name == "fish":
        y = -9 - abs(s(t * 9)) * 6
        blob(p, SKY, -72, y, 12, 6)
        poly(p, SKY, (-62, y), (-52, y - 7), (-52, y + 7))
        blob(p, INK, -78, y - 1, 1.8)
    elif name == "butterfly":
        x, y = -66 + s(t * 1.4) * 22, -140 + s(t * 2.7) * 14
        w = abs(s(t * 16)) * 7 + 2
        for sx in (-1, 1):
            blob(p, PURPLE, x + sx * w * .7, y - 3, w * .7, 5)
            blob(p, ROSE, x + sx * w * .6, y + 4, w * .5, 3.4)
        stroke(p, INK, 2, (x, y - 5), (x, y + 6))
    elif name == "notes":
        for i in range(3):
            k = (t * .55 + i * .33) % 1
            x, y, c = -80 + i * 9 + s(k * 9) * 5, -84 - k * 66, (SKY, GOLD, ROSE)[i]
            blob(p, c, x, y, 4.4, 3.4)
            glyph(p, side, x, y, .8, c, (4 * side, 0), (4 * side, -14), (4 * side + 6, -10))
    elif name == "zzz":
        for i in range(3):
            k = (t * .3 + i * .33) % 1
            glyph(p, side, -48 - k * 26, -124 - k * 34, .5 + k * .7, SKY, (-5, -6), (5, -6), (-5, 6), (5, 6))
    elif name == "hearts":
        for i in range(3):
            k = (t * .7 + i * .33) % 1
            heart(p, -58 + i * 26 + s(k * 7) * 4, -122 - k * 34, 5.5 * (1 - k * .5))
