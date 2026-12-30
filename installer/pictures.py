"""Draws the icon and the pictures of the dragon for the guide, without showing a window: python installer/pictures.py"""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QPA_FONTDIR"] = r"C:\Windows\Fonts"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PIL import Image
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QRadialGradient
from PySide6.QtWidgets import QApplication
from pet.anims import pose_at
from pet import app, dashboard, recall
from pet.app import Pet
from fastpc import models

OUT = ROOT / "docs" / "images"
qt = QApplication([])


def pil(img):
    img = img.convertToFormat(QImage.Format_RGBA8888)
    return Image.frombytes("RGBA", (img.width(), img.height()), bytes(img.constBits()), "raw", "RGBA", img.bytesPerLine())


def picture(widget):
    return pil(widget.grab().toImage())


def posed(pixel, name="idle", at=1.0):
    pet = Pet()
    pet.set_pixel(pixel)
    pet.timer.stop()
    pet.t0, pet.blink_at = time.monotonic() - 50, 99
    pet.pose, pet.move_name, pet.move_at = pose_at(name, at), name, 50 - at
    return pet


def icon():
    im = picture(posed(8))
    im = im.crop(im.getbbox())
    side = max(im.size)
    square = Image.new("RGBA", (side, side))
    square.paste(im, ((side - im.width) // 2, side - im.height))
    square.resize((256, 256), Image.NEAREST).save(ROOT / "installer" / "hype.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])


def night(w, h):
    img = QImage(w, h, QImage.Format_ARGB32)
    img.fill(QColor(7, 10, 32))
    p = QPainter(img)
    glow = QRadialGradient(QPointF(w / 2, h * .55), w * .5)
    glow.setColorAt(0, QColor(30, 60, 170, 120))
    glow.setColorAt(1, QColor(7, 10, 32, 0))
    p.fillRect(0, 0, w, h, glow)
    p.end()
    return pil(img)


def turning():
    """The dragon curls up into the ring of energy, works, and turns back."""
    pet = Pet()
    pet.set_pixel(5)
    pet.fidget_at = 99
    back, frames, t0 = night(420, 240), [], time.monotonic()
    while (t := time.monotonic() - t0) < 7.0:
        busy = 1.2 < t < 5.0
        if busy != pet.working():
            pet.working = lambda busy=busy: busy
            pet.set_mood("thinking" if busy else "idle")
            if not busy:
                pet.play("success")
        im = back.copy()
        im.alpha_composite(picture(pet), (110, 22))
        frames.append(im.convert("RGB"))
        qt.processEvents()
        time.sleep(max(0, len(frames) * .06 - (time.monotonic() - t0)))
    look = frames[len(frames) // 2].quantize(128)
    frames = [f.quantize(palette=look, dither=Image.Dither.NONE) for f in frames]
    frames[0].save(OUT / "dragon.gif", save_all=True, append_images=frames[1:], duration=60, loop=0, optimize=True)


def settle(widget, seconds=.5):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        qt.processEvents()


def windows():
    """The mind map and the dashboard, with made-up contents."""
    folder = Path(tempfile.mkdtemp())
    models.FILE, app.Memory.DIR = folder / "models.json", folder
    m = app.Memory(True)
    fact = lambda i, branch, text: dict(id=i, branch=branch, text=text, at=1)
    m.topics = [
        dict(id=1, name="Aurora", kind="project", keys=[], links=[2], at=time.time(), facts=[
            fact(1, "Goal", "A small space game"), fact(2, "Deadline", "Due on 14 January"), fact(3, "People", "Maya does the art"),
            fact(4, "People", "Jonas does the sound"), fact(5, "Files", "Everything is in Documents, Aurora"), fact(6, "Style", "Dark blue with bright stars")]),
        dict(id=2, name="Maya", kind="person", keys=[], links=[1], at=time.time(), facts=[fact(1, "Role", "Does the art for Aurora")])]
    now = dict(task="Post in the garden group", busy=True, branches=[
        ("To do", [("\u2713 Read the group rules", None), ("\u25b6 Write the post", None), ("\u25b6 in between: Turn the music down", None), ("\u25cb Post it in the group", None)]),
        ("On the side", [("rules: ready", None), ("post: writing (a friendly 80 word post)", None)]),
        ("You added", [("keep it under 80 words", None)]),
        ("From memory", [("Aurora (6 facts)", m.topics[0]), ("Uses Brave for websites", None)]),
        ("Doing", [("Rules read; the post is being corrected", None)]),
        ("Thinking for me", [("Claude Opus: planner, second look", None), ("Claude Sonnet: helper", None)])])
    r = recall.Recall(m, now=lambda: now)
    r.show()
    settle(r)
    for part, name in ((r.live, "mind-map-now"), (r.map, "mind-map-topic")):
        if part is r.map:
            r.show_topic(m.topics[0])
            settle(r)
        part.glide.set(grow=1.0)
        settle(r, .1)
        part.glide.set(grow=1.0)
        picture(r).convert("RGB").save(OUT / f"{name}.png", optimize=True)
    d = dashboard.Dashboard(extra=lambda: ["Today: 412k tokens"], look=lambda: dict(
        claude=dict(there=True, ready=True, note="Signed in with Claude Code"), chatgpt=dict(there=True, ready=True, note="Signed in with Codex")))
    d.show()
    settle(d)
    picture(d).convert("RGB").save(OUT / "dashboard.png", optimize=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    icon()
    turning()
    windows()
