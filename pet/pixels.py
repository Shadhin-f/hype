"""Turns the smooth drawing into pixel art: few colours, dithered shading, hard outline."""
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter

PALETTE = np.array([[int(c[i:i + 2], 16) for i in (0, 2, 4)] for c in (
    "060A2A 0E1A66 14268C 1C38B8 2450E0 3A70FF 4FA0FF "   # electric-blue scales
    "6FD0FF 7FDCFF A8F0FF D8FBFF FFFFFF 5A4BFF 8F97B8 "   # light, eyes, a little violet
    "B8465C E8697D 3E9DBD FFF3DC FFC857 8F9BFF FF8F5A").split()], np.float32)
_c = (np.indices((32, 32, 32)).reshape(3, -1).T * 8 + 4).astype(np.float32)
NEAREST = (((_c[:, None] - PALETTE) ** 2) * (0.9, 1.2, 0.9)).sum(-1).argmin(-1).astype(np.uint8)
OUTLINE = np.array([5, 9, 40], np.float32)
BAYER = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) / 16 - 0.47) * 6


def pixelate(draw, space, n):
    """Draw something `space` units wide as n by n pixels."""
    img = QImage(n, n, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(n / space, n / space)
    draw(p)
    p.end()
    a = np.frombuffer(img.bits(), np.uint8).reshape(n, n, 4).astype(np.float32)
    rgb, alpha = a[..., 2::-1], a[..., 3]
    solid = alpha > 120
    shadow = (alpha > 25) & ~solid
    # brighten the darks a little, or the scales would melt into one black shape
    rgb = np.clip(rgb * 1.12 + 5, 0, 255) + np.tile(BAYER, (n // 4 + 1, n // 4 + 1))[:n, :n, None]
    q = np.clip(rgb, 0, 255).astype(np.int32) >> 3
    near = NEAREST[q[..., 0] * 1024 + q[..., 1] * 32 + q[..., 2]]
    out = np.zeros((n, n, 4), np.uint8)
    out[solid, :3] = PALETTE[near[solid]][:, ::-1]
    out[solid, 3] = 255
    grown = solid.copy()
    grown[1:] |= solid[:-1]
    grown[:-1] |= solid[1:]
    grown[:, 1:] |= solid[:, :-1]
    grown[:, :-1] |= solid[:, 1:]
    checker = np.indices((n, n)).sum(0) % 2 == 0
    out[shadow & checker] = (10, 6, 5, 110)
    edge = grown & ~solid
    out[edge, :3], out[edge, 3] = OUTLINE[::-1], 255
    return QImage(out.tobytes(), n, n, n * 4, QImage.Format_ARGB32).copy()
