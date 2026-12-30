"""Hype's dashboard: which AI models are on this PC, and which one does what."""
import threading
import time

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from fastpc import models

from .glass import BLUE, FONT, ICE, clear
from .orb import draw_orb

STYLE = f"""
    QDialog, QScrollArea, QScrollArea > QWidget > QWidget {{ background: #080C24; border: none; }}
    QLabel {{ color: #A9B8E8; font: 9pt {FONT}; background: transparent; }}
    QLabel#title {{ color: #F2F8FF; font: 600 15pt {FONT}; }}
    QLabel#name {{ color: #F2F8FF; font: 600 10.5pt {FONT}; }}
    QFrame#card {{ background: rgba(58,112,255,26); border: 1px solid rgba(90,150,255,90); border-radius: 14px; }}
    QComboBox {{ background: rgba(58,112,255,46); color: #F2F8FF; border: 1px solid rgba(128,226,255,110); border-radius: 10px; padding: 6px 12px; font: 10pt {FONT}; min-width: 200px; }}
    QComboBox:hover {{ background: rgba(58,112,255,80); }}
    QComboBox::drop-down {{ border: none; width: 22px; }}
    QComboBox QAbstractItemView {{ background: #0D1440; color: #F2F8FF; selection-background-color: #3A70FF; border: 1px solid #3A70FF; outline: none; padding: 4px; }}
    QPushButton {{ background: rgba(58,112,255,60); color: #E6F2FF; border: none; border-radius: 15px; padding: 7px 16px; font: 9pt {FONT}; }}
    QPushButton:hover {{ background: rgba(58,112,255,120); }}
    QCheckBox {{ color: #A9B8E8; font: 9pt {FONT}; spacing: 8px; }}
    QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 5px; border: 1px solid rgba(128,226,255,150); background: rgba(58,112,255,40); }}
    QCheckBox::indicator:checked {{ background: #80E2FF; }}"""


class Ring(QWidget):
    """The energy ring, turning by itself."""

    def __init__(self, size=76):
        super().__init__()
        self.setFixedSize(size, size)
        self.timer = QTimer(self, interval=33, timeout=self.update)
        self.timer.start()

    def paintEvent(self, _):
        p = QPainter(self)
        draw_orb(p, QPointF(self.width() / 2, self.height() / 2), self.width() * 0.30, time.monotonic(), detail=0.8)


class Dot(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(16, 16)
        self.colour = QColor(120, 130, 170)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(clear(self.colour, 70))
        p.drawEllipse(QRectF(1, 1, 14, 14))
        p.setBrush(self.colour)
        p.drawEllipse(QRectF(4.5, 4.5, 7, 7))


class _News(QObject):
    found = Signal(dict)


class Dashboard(QDialog):
    def __init__(self, changed=lambda: None, extra=lambda: [], look=models.look_up):
        """changed: called after another model was chosen. extra: lines about what has been used."""
        super().__init__(None, Qt.WindowStaysOnTopHint)
        self.changed, self.look = changed, look
        self.setWindowTitle("Hype's dashboard")
        self.setStyleSheet(STYLE)
        self.setMinimumWidth(660)
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 18, 24, 20)
        box.setSpacing(12)
        top = QHBoxLayout()
        top.addWidget(Ring())
        words = QVBoxLayout()
        words.addStretch()
        words.addWidget(QLabel("Hype's models", objectName="title"))
        words.addWidget(QLabel("Choose who thinks for Hype. It uses the login already on this PC, never an API key."))
        words.addStretch()
        top.addLayout(words, 1)
        box.addLayout(top)

        row = QHBoxLayout()
        self.signs = {}
        for key, name in (("claude", "Claude"), ("chatgpt", "ChatGPT")):
            card = QFrame(objectName="card")
            inside = QHBoxLayout(card)
            dot, note = Dot(), QLabel("Looking…")
            note.setWordWrap(True)
            text = QVBoxLayout()
            text.addWidget(QLabel(name, objectName="name")), text.addWidget(note)
            inside.addWidget(dot, 0, Qt.AlignTop), inside.addLayout(text, 1)
            self.signs[key] = dot, note
            row.addWidget(card, 1)
        box.addLayout(row)

        card = QFrame(objectName="card")
        grid = QGridLayout(card)
        grid.setContentsMargins(16, 12, 16, 12)
        grid.setVerticalSpacing(12)
        self.lists = {}
        for i, (role, (name, about)) in enumerate(models.ROLES.items()):
            text = QVBoxLayout()
            text.setSpacing(1)
            note = QLabel(about)
            note.setWordWrap(True)
            note.setMinimumSize(320, note.fontMetrics().lineSpacing() * 2 + 8)  # two lines, whatever Qt makes of wrapped text
            note.setAlignment(Qt.AlignTop)
            text.addWidget(QLabel(name, objectName="name")), text.addWidget(note)
            choice = QComboBox()
            choice.setCursor(Qt.PointingHandCursor)
            choice.activated.connect(lambda _, role=role: self.pick(role))
            grid.addLayout(text, i, 0), grid.addWidget(choice, i, 1, Qt.AlignVCenter)
            self.lists[role] = choice
        grid.setColumnStretch(0, 1)
        box.addWidget(card)

        self.hurry = QCheckBox("Fast ChatGPT answers also for the big models (uses up the plan sooner)")
        self.hurry.setChecked(models.hurry())
        self.hurry.toggled.connect(self.set_hurry)
        box.addWidget(self.hurry)

        row = QHBoxLayout()
        for text, do in (("All Claude", lambda: self.all_of("claude")), ("All ChatGPT", lambda: self.all_of("chatgpt")), ("Look again", self.refresh)):
            b = QPushButton(text)
            b.setAutoDefault(False)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, do=do: do())
            row.addWidget(b)
        row.addStretch()
        box.addLayout(row)
        self.used = QLabel("\n".join(extra()))
        box.addWidget(self.used)
        self.ready = None
        self.news = _News()
        self.news.found.connect(self.show_found)
        self.fill()
        self.refresh()

    def refresh(self):
        for dot, note in self.signs.values():
            note.setText("Looking…")
        news, look = self.news, self.look

        def run():
            try:
                news.found.emit(look())
            except RuntimeError:
                pass  # the window was closed meanwhile
        threading.Thread(target=run, daemon=True).start()

    def show_found(self, found):
        for key, x in found.items():
            dot, note = self.signs[key]
            dot.colour = ICE if x["ready"] else QColor(255, 190, 90) if x["there"] else QColor(120, 130, 170)
            dot.update()
            note.setText(x["note"])
        self.ready = found
        self.fill()

    def fill(self):
        now, there = models.chosen(), models.available()
        for role, choice in self.lists.items():
            choice.clear()
            for m, name, about in there or [(now[role], models.name_of(now[role]), "")]:
                choice.addItem(name, m)
                choice.setItemData(choice.count() - 1, about, Qt.ToolTipRole)
                provider = "chatgpt" if models.is_gpt(m) else "claude"
                if self.ready and not self.ready[provider]["ready"]:  # it can be chosen, but would not answer
                    choice.setItemData(choice.count() - 1, QColor(120, 130, 170), Qt.ForegroundRole)
            choice.setCurrentIndex(max(0, choice.findData(now[role])))
        self.hurry.setVisible(any(models.costs_more(m) for m in now.values()))  # the others are served fast anyway

    def pick(self, role):
        models.choose(**{role: self.lists[role].currentData()})
        self.hurry.setVisible(any(models.costs_more(m) for m in models.chosen().values()))
        self.changed()

    def set_hurry(self, on):
        models.set_hurry(on)
        self.changed()

    def all_of(self, provider):
        models.choose(**models.usual(dict(claude=provider == "claude", chatgpt=provider == "chatgpt")))
        self.fill()
        self.changed()
