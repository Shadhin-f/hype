"""The energy ring Hype turns into while it works: bright threads of light that swirl round a dark, finely woven middle."""
import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QConicalGradient, QPainter, QPen, QPolygonF, QRadialGradient

from .glass import BLUE, DEEP, ICE, VIOLET, clear

WHITE = QColor(232, 248, 255)
STEPS = 60
CIRCLE = [(math.cos(a * math.tau / STEPS), math.sin(a * math.tau / STEPS), a * math.tau / STEPS) for a in range(STEPS + 1)]
# Each thread: how far out, two waves (how many, how high, how fast), how it turns, its width, its colour and strength.
THREADS = [
    (1.00, (2, .050, .9), (3, .030, -1.3), 70, 2.6, WHITE, 235),
    (0.97, (3, .060, -.7), (5, .022, 1.7), -52, 1.7, ICE, 220),
    (1.03, (2, .075, 1.2), (4, .030, -.8), 96, 1.5, ICE, 190),
    (0.92, (4, .045, 1.0), (3, .040, -1.1), -80, 1.3, BLUE, 230),
    (1.08, (3, .070, -.9), (2, .050, .6), 44, 1.2, BLUE, 210),
    (0.86, (5, .035, 1.4), (2, .055, -.7), 60, 1.0, VIOLET, 190),
    (1.13, (2, .090, .7), (5, .020, 1.9), -36, 0.9, ICE, 130),
]


def thread(r, a, b, t):
    """A closed line that waves round the circle."""
    (n, high, pace), (m, low, rate) = a, b
    out = []
    for x, y, at in CIRCLE:
        far = r * (1 + high * math.sin(n * at + t * pace) + low * math.sin(m * at + t * rate))
        out.append(QPointF(x * far, y * far))
    return QPolygonF(out)


def draw_orb(p, middle, r, t, there=1.0, beat=0.0, detail=1.0, hollow=False):
    """r: radius of the ring. t: its own time, which runs faster while more is going on. there: 0 to 1, while it forms.
    beat: 0 to 1, a flash that runs through it when something has just been done. detail: fewer threads for small ones.
    hollow: what is in its middle stays to be seen."""
    if there <= 0.01:
        return
    p.save()
    p.translate(middle)
    p.setRenderHint(QPainter.Antialiasing)
    breath = 1 + 0.022 * math.sin(t * 1.9) + 0.05 * beat
    p.scale(breath, breath)
    thin = r / 44  # the widths are made for this size

    # the light round it, and the dark inside
    halo = QRadialGradient(QPointF(0, 0), r * 1.42)
    for at, colour, alpha in ((0, DEEP, 0 if hollow else 225), (.42, DEEP, 0 if hollow else 232), (.60, QColor(20, 40, 170), 60 if hollow else 225), (.70, BLUE, 165 + 60 * beat), (.80, QColor(40, 70, 235), 96), (1, BLUE, 0)):
        halo.setColorAt(at, clear(colour, alpha * there))
    p.setPen(Qt.NoPen)
    p.setBrush(halo)
    p.drawEllipse(QPointF(0, 0), r * 1.42, r * 1.42)
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    p.setBrush(Qt.NoBrush)

    # the fine weave in the middle
    if detail > 0.5:
        for i in range(9):
            tilt = i * math.pi / 9 + t * 0.16
            flat = 0.30 + 0.62 * abs(math.sin(t * 0.33 + i * 0.7))
            p.save()
            p.rotate(math.degrees(tilt))
            p.setPen(QPen(clear(BLUE if i % 3 else ICE, (46 if i % 3 else 58) * there), 0.6 * thin))
            p.drawEllipse(QPointF(0, 0), r * 0.80, r * 0.80 * flat)
            p.restore()

    # the threads: each one glows where its light is, and the lights run round at their own pace
    for i, (far, a, b, turn, width, colour, alpha) in enumerate(THREADS[:max(3, round(len(THREADS) * detail))]):
        line = thread(r * far * (1 + (1 - there) * (0.25 + i * 0.07)), a, b, t + i * 2.1)
        for wide, much in ((5.2, .16), (2.4, .32), (1.0, 1.0)) if i < 3 else ((3.0, .26), (1.0, 1.0)):
            light = QConicalGradient(QPointF(0, 0), (t * turn + i * 51) % 360)
            strong = min(255, alpha * much * there * (1 + 0.5 * beat))
            for at, k in ((0, .16), (.10, 1), (.26, .55), (.42, .10), (.58, .75), (.70, .30), (.86, .06), (1, .16)):
                light.setColorAt(at, clear(colour, strong * k))
            p.setPen(QPen(light, width * wide * thin, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPolyline(line)

    # sparks that leave the ring
    p.setPen(Qt.NoPen)
    for i in range(round(9 * detail)):
        k = (t * (0.23 + 0.03 * (i % 4)) + i * 0.37) % 1
        at = i * 2.39996 + t * (0.5 if i % 2 else -0.4)
        far = r * (1.0 + 0.36 * k)
        p.setBrush(clear(WHITE if i % 3 == 0 else ICE, 230 * (1 - k) ** 1.6 * there))
        s = (1.5 - 0.9 * k) * thin
        p.drawEllipse(QPointF(math.cos(at) * far, math.sin(at) * far), s, s)
    p.restore()


def ease(k):
    """Slow, quick, slow."""
    k = max(0.0, min(1.0, k))
    return k * k * k * (k * (6 * k - 15) + 10)
