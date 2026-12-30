"""The window into Hype's mind: what is going on right now, the mind map of what it remembers, and the lists of choices and tasks.
Everything it remembers can be erased."""
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMessageBox, QPushButton,
                               QScrollArea, QTabWidget, QVBoxLayout, QWidget)

from .glass import FONT, ICE, BLUE, Glide, clear
from .memory import ago
from .orb import draw_orb

TINTS = [ICE, BLUE, QColor(190, 150, 255), QColor(255, 190, 110), QColor(255, 140, 160), QColor(240, 230, 120)]


class Map(QWidget):
    """All topics round the user; a click on one opens it, with its branches and facts."""

    def __init__(self, memory, changed):
        super().__init__()
        self.memory, self.changed = memory, changed
        self.topic = None   # the one that is open
        self.picked = None  # what "Forget selected" is about
        self.room = 860     # how wide the window is
        self.spots = []     # (box, what is there)
        self.setMouseTracking(True)
        self.glide = Glide(self, self.update, grow=0.0)
        self.glide.pace = dict(grow=9)
        self.lay_out()

    def branches(self):
        """[(name, what it stands for, [(text, what it stands for)])]"""
        if not self.topic:
            out = []
            for t in sorted(self.memory.topics, key=lambda t: -t["at"]):
                names = list(dict.fromkeys(f["branch"] for f in t["facts"]))
                out.append((t["name"], t, [(", ".join(names[:5]) + (" …" if len(names) > 5 else ""), t)]))
            return out
        out = {}
        for f in self.topic["facts"]:
            out.setdefault(f["branch"], []).append((f["text"], f))
        out = [(b, None, facts) for b, facts in out.items()]
        others = [(t["name"], t) for t in self.memory.topics if t["id"] in self.topic["links"]]
        return out + ([("Linked", None, others)] if others else [])

    def open(self, topic):
        self.topic, self.picked = topic, None
        self.lay_out()

    def lay_out(self):
        """Two columns beside the middle, balanced by how much is in them."""
        self.lay()
        self.glide.set(grow=0.0)
        self.glide.to(grow=1.0)

    def lay(self):
        if self.topic and self.topic not in self.memory.topics:
            self.topic = None
        small, big = QFont("Segoe UI", 9), QFont("Segoe UI", 10, QFont.DemiBold)
        self.small, self.big = small, big
        wide = max(760, self.room)
        # what a fact may be wide: the rest beside the middle and the widest branch
        names = [title for title, *_ in self.branches()]
        core = min(105.0, QFontMetricsF(big).horizontalAdvance(self.core()[0]) / 2 + 20)
        room = max(110.0, wide / 2 - core - 45 - max([QFontMetricsF(big).horizontalAdvance(n) + 26 for n in names] or [0]) - 22 - 16)
        measure, title = QFontMetricsF(small), QFontMetricsF(big)
        sides, tall = ([], []), [0.0, 0.0]
        for i, (name, what, leaves) in enumerate(self.branches()):
            rows = []
            for text, x in leaves:
                box = measure.boundingRect(QRectF(0, 0, room, 2000), Qt.TextWordWrap, text)
                rows.append((text, x, box.width() + 2, box.height()))
            high = max(26, sum(r[3] + 8 for r in rows))
            side = 0 if tall[0] <= tall[1] else 1
            sides[side].append((name, what, rows, high, TINTS[i % len(TINTS)], title.horizontalAdvance(name) + 26))
            tall[side] += high + 20
        self.high = max(380, max(tall) + 50)
        self.resize(int(wide), int(self.high))
        self.sides, self.tall = sides, tall
        self.update()

    def core(self):
        """What stands in the middle, and what to say instead of a map when there is nothing."""
        return (self.topic["name"] if self.topic else "You"), "" if self.memory.topics else (
            'Nothing memorised yet. Say for example:\n“Hype, memorise that the Aurora project is due on 14 January and Maya does the art.”')

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        self.spots, grow = [], self.glide["grow"]
        w, h = self.width(), max(self.height(), self.high)
        middle = QPointF(w / 2, h / 2)
        core, nothing = self.core()
        if nothing:
            p.setPen(QColor(200, 206, 235, 170))
            p.setFont(self.small)
            p.drawText(QRectF(60, 0, w - 120, h), Qt.AlignCenter | Qt.TextWordWrap, nothing)
            return
        half = min(105.0, QFontMetricsF(self.big).horizontalAdvance(core) / 2 + 20)
        for side, items in enumerate(self.sides):
            way = 1 if side == 0 else -1
            y = h / 2 - (self.tall[side] - 20) / 2
            for name, what, rows, high, tint, wide in items:
                at = QPointF(middle.x() + way * (half + 45 + wide / 2) * grow, middle.y() + (y + high / 2 - middle.y()) * grow)
                start = middle + QPointF(way * half * 0.9, 0)
                line = QPainterPath(start)
                end = at - QPointF(way * wide / 2, 0)
                line.cubicTo(QPointF((start.x() + end.x()) / 2, start.y()), QPointF((start.x() + end.x()) / 2, end.y()), end)
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(clear(tint, 150), 1.8))
                p.drawPath(line)
                box = QRectF(at.x() - wide / 2, at.y() - 13, wide, 26)
                p.setPen(QPen(clear(tint, 255 if what and what is self.picked else 120), 1.2))
                p.setBrush(clear(tint, 40))
                p.drawRoundedRect(box, 13, 13)
                p.setFont(self.big)
                p.setPen(QColor(246, 247, 255))
                p.drawText(box, Qt.AlignCenter, name)
                if what:
                    self.spots.append((box, what))
                p.setOpacity(max(0.0, grow * 2 - 1))
                p.setFont(self.small)
                top = at.y() - (sum(r[3] + 8 for r in rows) - 8) / 2
                for text, x, wd, hi in rows:
                    left = at.x() + way * (wide / 2 + 22) - (0 if way > 0 else wd)
                    spot = QRectF(left - 6, top - 3, wd + 12, hi + 6)
                    if x is self.picked:
                        p.setPen(Qt.NoPen)
                        p.setBrush(clear(tint, 60))
                        p.drawRoundedRect(spot, 7, 7)
                    p.setPen(QPen(clear(tint, 80), 1))
                    p.drawLine(QPointF(at.x() + way * wide / 2, at.y()), QPointF(at.x() + way * (wide / 2 + 14), top + hi / 2))
                    p.setPen(QColor(214, 219, 240))
                    p.drawText(QRectF(left, top, wd, hi), Qt.TextWordWrap | (Qt.AlignLeft if way > 0 else Qt.AlignRight), text)
                    self.spots.append((spot, x))
                    top += hi + 8
                p.setOpacity(1)
                y += high + 20
        box = QRectF(middle.x() - half, middle.y() - 19, half * 2, 38)
        light = QLinearGradient(box.topLeft(), box.bottomRight())
        light.setColorAt(0, ICE), light.setColorAt(1, BLUE)
        p.setPen(Qt.NoPen)
        p.setBrush(light)
        p.drawRoundedRect(box, 19, 19)
        p.setPen(QColor(17, 20, 33))
        p.setFont(self.big)
        p.drawText(box, Qt.AlignCenter, QFontMetricsF(self.big).elidedText(core, Qt.ElideRight, half * 2 - 16))
        self.spots.append((box, "middle"))

    def at(self, e):
        return next((x for box, x in self.spots if box.contains(e.position())), None)

    def mouseMoveEvent(self, e):
        self.setCursor(Qt.PointingHandCursor if self.at(e) else Qt.ArrowCursor)

    def mousePressEvent(self, e):
        x = self.at(e)
        if x == "middle":
            return self.open(None)
        if isinstance(x, dict) and "facts" in x:
            return self.open(x)
        self.picked = x
        self.update()

    def forget(self):
        x = self.picked or self.topic
        if x:
            self.memory.forget(x)
            self.picked = None
            self.lay_out(), self.changed()


class Now(Map):
    """The same for this moment: the task in the middle, and round it what is to do, what goes on beside it and what it uses."""

    def __init__(self, memory, now, show_topic):
        self.now, self.show_topic, self.seen = now, show_topic, None
        self.state = now()
        super().__init__(memory, lambda: None)
        self.clock = QTimer(self, interval=40, timeout=self.look)
        self.clock.start()
        self.looked = 0.0

    def look(self):
        if not self.isVisible():
            return
        if time.monotonic() - self.looked > 0.5:
            self.looked = time.monotonic()
            self.state = self.now()
            if self.state != self.seen:
                self.seen = self.state
                self.lay()
        if self.state["busy"]:
            self.update()  # the ring turns

    def branches(self):
        return [(name, None, leaves) for name, leaves in self.state["branches"] if leaves]

    def core(self):
        return self.state["task"], ""

    def paintEvent(self, e):
        super().paintEvent(e)
        if self.state["busy"]:
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            draw_orb(p, QPointF(self.width() / 2, max(self.height(), self.high) / 2 - 62), 24, time.monotonic() * 1.4)

    def open(self, topic):
        if topic:
            self.show_topic(topic)


class Recall(QDialog):
    def __init__(self, memory, changed=lambda: None, now=None):
        """now: tells what is going on, for the first page."""
        super().__init__(None, Qt.WindowStaysOnTopHint)
        self.memory, self.changed = memory, changed
        self.setWindowTitle("Hype's mind")
        self.resize(900, 600)
        self.setStyleSheet(f"""
            QDialog, QScrollArea, QScrollArea > QWidget > QWidget {{ background: #080C24; border: none; }}
            QLabel, QTabBar::tab {{ color: #A9B0D0; font: 9pt {FONT}; }}
            QTabWidget::pane {{ border: none; }}
            QTabBar::tab {{ padding: 7px 16px; margin-right: 4px; border-radius: 14px; background: transparent; }}
            QTabBar::tab:selected {{ background: rgba(58,112,255,90); color: #F6F7FF; }}
            QListWidget {{ background: transparent; border: none; color: #E6E9FA; font: 10pt {FONT}; outline: none; }}
            QListWidget::item {{ padding: 5px 8px; border-radius: 7px; }}
            QListWidget::item:selected {{ background: rgba(58,112,255,100); color: white; }}
            QScrollBar:vertical {{ background: transparent; width: 8px; }}
            QScrollBar::handle:vertical {{ background: rgba(255,255,255,50); border-radius: 4px; min-height: 30px; }}
            QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; height: 0; }}
            QPushButton {{ background: rgba(255,255,255,18); color: #E6E9FA; border: none; border-radius: 15px; padding: 7px 16px; font: 9pt {FONT}; }}
            QPushButton:hover {{ background: rgba(255,255,255,36); }}""")
        self.map = Map(memory, changed)
        self.area = area = QScrollArea()
        area.setWidget(self.map)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.setSelectionMode(QListWidget.ExtendedSelection)
        self.tabs = QTabWidget()
        self.live = None
        if now:
            self.live = Now(memory, now, self.show_topic)
            self.live_area = QScrollArea()
            self.live_area.setWidget(self.live)
            self.live_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            self.tabs.addTab(self.live_area, "Right now")
        self.tabs.addTab(area, "Memory map"), self.tabs.addTab(self.list, "Choices and tasks")
        one, everything = QPushButton("Forget selected"), QPushButton("Forget everything…")
        one.setAutoDefault(False), everything.setAutoDefault(False)
        one.clicked.connect(self.forget)
        everything.clicked.connect(self.wipe)
        row = QHBoxLayout()
        row.addWidget(one), row.addWidget(everything), row.addStretch()
        box = QVBoxLayout(self)
        about = QLabel("Kept only on this PC, never with passwords. What fits a request is given to the AI with it. "
                       "Click a topic to open it, and the middle to go back.")
        about.setWordWrap(True)
        box.addWidget(about), box.addWidget(self.tabs), box.addLayout(row)
        self.tabs.currentChanged.connect(lambda _: QTimer.singleShot(0, self.fit))
        self.fill()

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, self.fit)

    def show_topic(self, topic):
        self.tabs.setCurrentWidget(self.area)
        self.map.room = self.area.viewport().width()
        self.map.open(topic)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.fit()

    def fit(self):
        """As wide as the window, once Qt has given the pages their size."""
        for m, area in ((self.live, self.live and self.live_area), (self.map, self.area)):
            if m and m.room != area.viewport().width():
                m.room = area.viewport().width()
                m.lay_out()

    def fill(self):
        self.list.clear()
        self.map.lay_out()
        m = self.memory

        def add(text, item=None):
            x = QListWidgetItem(text, self.list)
            x.setData(Qt.UserRole, item and item["id"])
            x.item = item
            if item is None:
                x.setFlags(Qt.ItemIsEnabled)
                x.setForeground(ICE)

        add("Your choices")
        for c in m.usual():
            add(c["text"], c)
        maybe = [c for c in m.choices if not c["sure"]]
        if maybe:
            add("Seen once, not used yet")
            for c in maybe:
                add(c["text"], c)
        add("Longer tasks")
        for e in m.recent(40):
            add(f"{m.name(e)[:120]}  ({'finished' if e['state'] == 'done' else 'not finished'}, {ago(e['at'])})", e)

    def forget(self):
        if self.tabs.currentWidget() is self.area:
            return self.map.forget()
        if self.tabs.currentWidget() is not self.list:
            return
        for x in self.list.selectedItems():
            if x.item:
                self.memory.forget(x.item)
        self.fill(), self.changed()

    def wipe(self):
        if QMessageBox.question(self, "Forget everything?", "Erase the mind map, all choices and tasks for good?") == QMessageBox.Yes:
            self.memory.wipe()
            self.fill(), self.changed()
