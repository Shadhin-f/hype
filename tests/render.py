"""Draw every mood to one picture, without showing a window."""
import os
import sys
import time
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QPA_FONTDIR"] = r"C:\Windows\Fonts"
sys.path.insert(0, str(Path(__file__).parent.parent))
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import QApplication
from pet.anims import ANIMS, pose_at
from pet.app import Pet

qt = QApplication([])
names = sys.argv[4].split(",") if len(sys.argv) > 4 else list(ANIMS)
Pet.GRID, Pet.PIXEL = int(sys.argv[2]), int(sys.argv[3])
S = Pet.SIZE = Pet.GRID * Pet.PIXEL
cols = 9
out = QPixmap((S + 4) * cols, (S + 16) * -(-len(names) // cols))
out.fill(QColor("#C9D6E2"))
p = QPainter(out)
pet = Pet()
for i, name in enumerate(names):
    at = {"fire": 1.3, "yawn": 1.0, "fish": .8, "sneeze": 1.1, "success": .25, "landed": .1, "startled": .1}.get(name, 1.0)
    pet.t0, pet.blink_at, pet.level, pet.mic_on = time.monotonic() - 50, 99, .5, True
    pet.pose, pet.move_name, pet.move_at = pose_at(name, at), name, 50 - at
    p.drawPixmap(i % cols * (S + 4), i // cols * (S + 16) + 14, pet.grab())
    p.drawText(i % cols * (S + 4) + 4, i // cols * (S + 16) + 12, name)
p.end()
out.save(sys.argv[1])
