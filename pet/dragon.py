"""Draws Hype: a small electric-blue dragon sitting in side view. All shapes, no image files."""
import math
import random

from .props import draw_prop

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QCursor, QLinearGradient, QPainterPath, QPen, QRadialGradient

SKIN, SHADE, EDGE = QColor("#2450E0"), QColor("#14268C"), QColor("#7FDCFF")  # the colours of its energy ring
FAR = QColor("#0E1A66")


def shape(start, *curves):
    """A closed outline. Each curve is (x, y), (cx, cy, x, y) or (c1x, c1y, c2x, c2y, x, y)."""
    path = QPainterPath(QPointF(*start))
    for c in curves:
        {2: path.lineTo, 4: path.quadTo, 6: path.cubicTo}[len(c)](*c)
    path.closeSubpath()
    return path


def shaded(x, y, r, top="#4FA0FF"):
    g = QRadialGradient(QPointF(x, y), r)
    g.setColorAt(0, QColor(top))
    g.setColorAt(0.55, SKIN)
    g.setColorAt(1, SHADE)
    return g


SPACE = 192  # the drawing's own units, whatever its size on screen


def draw_dragon(p, t, pet, pose, prop_t):
    """Draw one frame of `pose` (see anims.py). Faces left; mirrored towards the mouse pointer."""
    o, size = pose, SPACE
    breath = math.sin(t * 1.8)
    to = pet.mapFromGlobal(QCursor.pos()) * (SPACE / pet.width()) - QPoint(size // 2, size - 100)
    if abs(to.x()) > 70:
        pet.flip = to.x() > 0
    side = -1 if pet.flip != bool(o["turn"]) else 1

    p.save()
    p.translate(size / 2, size - 14)  # origin: middle of the ground
    p.scale(side, 1)
    p.setPen(Qt.NoPen)
    s = QRadialGradient(QPointF(0, 0), 60)
    s.setColorAt(0, QColor(0, 0, 0, 90))
    s.setColorAt(1, QColor(0, 0, 0, 0))
    p.setBrush(s)
    p.drawEllipse(QPointF(4, 0), 62 - o["lift"], 7)
    p.translate(0, -o["lift"])
    p.rotate(o["lean"])
    p.scale(1 + o["squash"] / 100, 1 - o["squash"] / 100)
    line = QPen(EDGE, 2.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)

    p.save()
    p.scale(0.92, 0.8)  # small body, big head: baby proportions

    # tail: along the ground, then curling up to two fins
    pet.wag_phase += o["wagspeed"] * pet.dt
    wag = math.sin(pet.wag_phase) * o["wag"]
    tip = QPointF(74 + wag * 0.6, -36 + wag * 0.4)
    tail = QPainterPath(QPointF(26, -14))
    tail.cubicTo(50, 0, 84, 2, tip.x(), tip.y())
    p.setBrush(Qt.NoBrush)
    for colour, width in ((EDGE, 15), (SHADE, 11)):
        p.setPen(QPen(colour, width, Qt.SolidLine, Qt.RoundCap))
        p.drawPath(tail)
    p.save()
    p.translate(tip)
    p.rotate(-14 + wag * 2)
    p.setPen(line)
    p.setBrush(SKIN)
    p.drawPath(shape((-3, 5), (-14, -4, -17, -18), (-4, -16, 1, -3)))
    p.drawPath(shape((-1, 5), (4, -14, 18, -19), (17, -4, 5, 6)))
    p.restore()

    # far front leg
    p.setPen(line)
    p.setBrush(FAR)
    p.drawPath(shape((-6, -42), (-14, -20, -12, -4), (-14, 0, -8, 0), (4, 0), (4, -30)))

    # body: upright chest, sloping back, rounded rump
    b = breath * 0.8
    g = QLinearGradient(-26, 0, 42, 0)
    g.setColorAt(0, QColor("#6FD0FF"))
    g.setColorAt(0.45, SKIN)
    g.setColorAt(1, SHADE)
    p.setBrush(g)
    p.drawPath(shape((-14, -84), (-26 - b, -66, -28 - b, -46, -20, -30), (-14, -10, 0, -2),
                     (30, 0), (46, -4, 43, -24), (40, -50, 26, -64), (16, -74, 12, -88)))
    # hind leg and foot
    p.setBrush(shaded(14, -28, 32))
    p.drawEllipse(QPointF(20, -19), 21, 19)
    p.setBrush(SKIN)
    p.drawPath(shape((26, 0), (-2, 0), (-9, 0, -8, -5), (-4, -11, 8, -10), (24, -10, 28, -4)))
    # near front leg
    p.setBrush(shaded(-20, -34, 34))
    def front_leg():
        p.save()
        p.translate(-16, -44)
        p.rotate(o["paw"])
        p.translate(16, 44)
        p.setPen(line)
        p.setBrush(shaded(-20, -34, 34))
        p.drawPath(shape((-24, -50), (-30, -26, -26, -9), (-35, -7, -34, 0), (-12, 0), (-10, -20, -4, -42)))
        p.restore()

    if o["paw"] < 80:
        front_leg()
    p.setPen(line)

    # folded wing; it beats while working
    p.save()
    p.translate(0, -60)
    p.rotate(o["wing"] + breath * 1.6)
    p.setPen(line)
    p.setPen(QPen(EDGE, 4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(FAR)
    p.drawPath(shape((-4, 4), (4, -22, 32, -24), (50, -14, 62, 14), (52, 8, 47, 20), (39, 12, 33, 29),
                     (26, 18, 18, 30), (6, 24, -4, 4)))
    p.restore()

    # head
    p.restore()
    p.save()
    p.translate(-4 + o["hx"], -64 + breath * 1.1 + o["hy"] * 0.7)
    p.rotate(o["head"])
    p.scale(1.26, 1.26)
    perk = o["ears"] + math.sin(t * 2.1) * 2

    def ear(x, y, colour, turn):
        p.save()
        p.translate(x, y)
        p.rotate(turn - perk)
        p.setPen(line)
        p.setBrush(colour)
        p.drawPath(shape((-8, 3), (4, -17, 36, -21), (31, -5, 7, 9)))
        p.restore()

    ear(-4, -39, FAR, -20)
    p.setPen(line)
    p.setBrush(SHADE)  # frill behind the jaw
    p.drawPath(shape((17, -14), (32, -18, 37, -8), (27, 1, 14, -2)))
    p.setBrush(shaded(-18, -36, 58))
    gape = o["jaw"]
    if gape > 1.5:
        p.save()  # lower jaw, tongue showing
        p.translate(-10, -4)
        p.rotate(-gape * 2.2)
        p.setBrush(QColor("#E8697D"))
        p.drawPath(shape((0, -6), (-38, -7), (-42, 2, -34, 5), (-10, 9, 6, 6)))
        p.restore()
        p.setBrush(shaded(-18, -36, 58))
    p.drawPath(shape((20, -12), (25, -36, 8, -47), (-10, -57, -30, -45), (-38, -38, -43, -29),
                     (-53, -26, -53, -16), (-53, -6, -42, -4), (-22, 3, 2, 3), (16, 1, 20, -12)))
    p.setBrush(SHADE)  # little horns
    p.drawPath(shape((-14, -48), (-10, -58, -4, -59), (-3, -52, -4, -48)))
    ear(8, -40, SKIN, 0)

    # eye: follows the pointer, wide when paying attention
    dist = math.hypot(to.x(), to.y()) or 1
    reach = min(1, dist / 170) * o["watch"]
    look = QPointF(side * to.x() / dist * 3.4 * reach + o["lx"], to.y() / dist * 3.2 * reach + o["ly"])
    if t > pet.blink_at + 0.16:
        pet.blink_at = t + random.uniform(2, 5.5)
    c = QPointF(-21, -25)
    if o["happy"] and o["lid"] > 0.5:  # smiling eye
        p.setPen(QPen(QColor("#D8FBFF"), 4.5, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(c.x() - 9, c.y() - 5, 18, 16), 20 * 16, 140 * 16)
    elif pet.blink_at <= t or o["lid"] > 0.75:
        p.setPen(QPen(QColor("#D8FBFF"), 4, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(c.x() - 10, c.y() - 5, 20, 11), 200 * 16, 140 * 16)
    else:
        p.setPen(QPen(QColor("#060A2A"), 2.2))
        iris = QRadialGradient(c + QPointF(0, 4), 16)
        iris.setColorAt(0, QColor("#FFFFFF"))
        iris.setColorAt(0.6, QColor("#A8F0FF"))
        iris.setColorAt(1, QColor("#3FA8FF"))
        p.setBrush(iris)
        p.drawEllipse(c, 13, 14.5)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#060A2A"))
        p.drawEllipse(c + look, o["pupil"] * 1.25, 10.5)
        p.setBrush(Qt.white)
        p.drawEllipse(c + look + QPointF(-2.6 * side, -4.6), 3.9, 3.9)
        if o["lid"] > 0.15:  # half-closed
            p.save()
            p.setClipRect(QRectF(c.x() - 14, c.y() - 16, 28, 29 * o["lid"]))
            p.setBrush(SKIN)
            p.drawEllipse(c, 14, 15.5)
            p.restore()

    # nostril and mouth
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#060A2A"))
    p.drawEllipse(QPointF(-48, -20), 2.2, 2)
    if gape <= 1.5:
        mouth = QPainterPath(QPointF(-49, -10))
        mouth.quadTo(-38, *((-15, -30, -4) if o["ears"] < -28 and not o["happy"] and o["lid"] < 0.5 else (-3, -26, -9)))
        p.setPen(QPen(QColor("#060A2A"), 2.2, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawPath(mouth)

    p.restore()
    if o["paw"] >= 80:  # raised in front of the face
        p.save()
        p.scale(0.92, 0.8)
        front_leg()
        p.restore()
    if o["prop"]:
        draw_prop(p, o["prop"], prop_t, side, pet.level)
    p.restore()
    if pet.mic_on:  # shows that the microphone is on
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#6FE3FF"))
        p.drawEllipse(QPointF(size - 12, size - 12), 4, 4)
