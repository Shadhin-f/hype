"""The parts of the running task as small see-through pills beside the dragon. Finished ones get a tick.
Clicks go through them."""
import re
import time

from PySide6.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QConicalGradient, QFont, QFontMetrics, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .clauses import VERBS, head, norm
from .glass import BLUE, DEEP, ICE, INK, clear
from .orb import draw_orb

WAIT, NOW, DONE = "wait", "now", "done"


SMALL = set("a an the in on at to of for with and or my your our his her their this that these it is are into from by as so then me".split())
# Where a spoken sentence goes on about something that is no part of the name.
TAIL = re.compile(r"\s+(?:please|for me|right now|real quick|quickly|if you can|if possible|okay|ok|thanks|thank you|so that|because|since|which|and then|and make sure|and (?:tell|let|show) me|"
                  r"but|while|when you|once you|after that|before that)\b.*$|[,;:]\s.*$", re.I | re.S)
VERBAL = VERBS | set("""prepare build plan review test finish install collect gather apply correct fill sort pack crop trim record place position decorate polish verify confirm visit
sketch improve adjust align combine merge split convert publish schedule reserve compare summarise research outline brainstorm animate colour color shade highlight
enter submit join attach insert include highlight import count measure answer respond ask tidy clean""".split())
MAKING = set("draw paint sketch design write make create build compose".split())


def _cut(words, most=34):
    """As many whole words as fit, not ending on a small one."""
    out = []
    for w in words:
        if len(" ".join(out + [w])) > most and out:
            break
        out.append(w)
    while len(out) > 1 and len(out) < len(words) and norm(out[-1]) in SMALL:
        out.pop()
    text = " ".join(out).strip(" ,;:.!?-\"'")[:most + 8]
    return text[:1].upper() + text[1:]


def short(text):
    """A spoken sentence as a name for the list: what is to be done, without the talk around it."""
    text = re.sub(r"https?://(?:www\.)?([^/\s]+)\S*", r"\1", text)  # of an address only the site
    text = re.sub(r"\s+", " ", text).strip(" ,;.!?")
    words = text.split(" ")
    words = words[min(head(words), len(words) - 1):]
    core = TAIL.sub("", " ".join(words)).strip(" ,;.!?")
    return _cut(core.split(" ") if len(core.split(" ")) > 1 else words)


def title(name, task=""):
    """A name as the model gave it, made fit to be read on its own: "Roof", while a house is being drawn, is "Draw roof"."""
    name = re.sub(r"^\s*(?:\d+[.):]|[-*•])\s*", "", " ".join(str(name).split())).strip(" ,;:.\"'`*")
    words = name.split(" ")
    first = norm(words[0]) if words else ""
    if len(words) <= 3 and first not in VERBAL and not first.endswith("ing"):
        doing = [w for w in map(norm, task.split()) if w in MAKING]
        if doing:
            name = f"{doing[-1].capitalize()} {name if name[1:2].isupper() else name[:1].lower() + name[1:]}"
    return _cut(name.split(" "), 42)


def _core(text):
    return {norm(w)[:5] for w in text.split()} - {w[:5] for w in SMALL} - {""}


def alike(a, b):
    """Are these two names for the same thing?"""
    x, y = _core(a), _core(b)
    return a.lower() == b.lower() or bool(x and y) and len(x & y) * 2 > min(len(x), len(y)) and len(x & y) * 3 >= max(len(x), len(y))


class Todo(QWidget):
    TALL, GAP, WIDE, ROWS = 21, 4, 205, 5

    def __init__(self, title):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle(title)
        self.items = []             # [{text, state, side: done in between, raw: the user's own words, as long as the model has not named it, extra: said during the work}]
        self.order = None           # the items as the model counts them
        self.right = True           # pills end at the right edge, next to the dragon
        self.changed = lambda: None
        self.type = QFont("Segoe UI", 8)
        self.type.setWeight(QFont.DemiBold)
        self.fade = QPropertyAnimation(self, b"windowOpacity", self)
        self.fade.setEasingCurve(QEasingCurve.OutCubic)
        self.fade.finished.connect(lambda: self.windowOpacity() < 0.05 and self.hide())
        self.leaving = QTimer(self, singleShot=True, timeout=lambda: self._fade_to(0.0, 600))
        self.turn = QTimer(self, interval=33, timeout=self.update)

    # ---------------------------------------------------------------- the list
    def reset(self, items=(), raw=False):
        self.items, self.order = [dict(text=t, state=s, side=False, raw=raw, extra=False) for t, s, *_ in items], None
        self.show_it()

    def plan(self, names, task=""):
        """The model's list. What was finished stays finished, and what is open stays on it, unless the user has dropped it."""
        now = next((x["text"] for x in self.items if x["state"] == NOW), "")
        left, new, order, taken = list(self.items), [], [], set()
        for name in names[:14]:
            m = re.match(r"\s*(?:\[(x| |-)\]|([x✓✔])\s)?\s*(>)?\s*(?:\[(x|-)\]\s*)?(.+)", str(name), re.I)
            if not m:
                continue
            mark, text = (m[1] or m[4] or "").lower(), title(m[5], task)
            old = next((x for x in left if x["text"].lower() == text.lower()), None) or next((x for x in left if alike(x["text"], text)), None)
            if old:
                left.remove(old)
                taken.add(old["raw"] or None)
            if mark == "-":
                order.append(None)
                continue
            ticked = mark == "x" or bool(m[2]) or bool(old and old["state"] == DONE and not old["raw"])
            new.append(dict(text=text, state=DONE if ticked else NOW if old and old["text"] == now else WAIT,
                            side=bool(m[3]) or bool(old and old["side"]), raw=False, extra=False))
            order.append(new[-1])
        if not new:
            return
        # The words the task began with are replaced by the list. Everything else that is still open was only forgotten.
        kept = [x for x in left if x["state"] != DONE and (not x["raw"] or x["extra"] and x["raw"] not in taken)]
        for x in kept:
            x["state"] = WAIT
        new += kept
        if not any(x["state"] == NOW for x in new):
            next((x for x in new if x["state"] == WAIT), new[-1]).update(
                state=NOW if any(x["state"] == WAIT for x in new) else DONE)
        self.items, self.order = new, order
        self.show_it()

    def add(self, text, state=WAIT, side=False, raw=False, extra=True):
        """Something more, said during the work. side: it is done in between, so it goes before what is open."""
        item = dict(text=short(text), state=state, side=side, raw=raw, extra=extra)
        self.items.append(item)
        self.show_it()
        return item

    def tick(self, item):
        item["state"] = DONE
        self.show_it()

    def part(self, n):
        """Work on the n-th one has begun, so the ones before it are finished. Something in between finishes nothing."""
        order = (self.order or []) + [x for x in self.items if x not in (self.order or [])]
        if not 1 <= n <= len(order) or not order[n - 1]:
            return
        it = order[n - 1]
        for i, x in enumerate(order, 1):
            if not x or x is it:
                continue
            if x["state"] == NOW:
                x["state"] = DONE if x["side"] or (i < n and not it["side"]) else WAIT
            elif i < n and not it["side"]:
                x["state"] = DONE
        it["state"] = NOW
        self.show_it()

    def finish(self, side=False):
        """All done. side: only what was done in between, because the rest is still waiting."""
        for x in self.items:
            if x["side"] or not side:
                x["state"] = DONE
        self.show_it()
        if not self.open:
            self.leaving.start(9000)

    def clear(self):
        self.items, self.order = [], None
        self.show_it()

    @property
    def open(self):
        return [x for x in self.items if x["state"] != DONE]

    # ---------------------------------------------------------------- the window
    def rows(self):
        """At most ROWS pills: finished ones, and what is far off, are summed up."""
        rows = [(x["text"], x["state"], x["side"]) for x in self.items]
        if len(rows) <= self.ROWS:
            return rows
        at = next((i for i, r in enumerate(rows) if r[1] != DONE), len(rows))
        start = max(0, min(at - 1, len(rows) - self.ROWS + 1))
        out = [(f"{start} done", DONE, False)] if start else []
        room = self.ROWS - len(out)
        rest = rows[start:]
        if len(rest) > room:
            return out + rest[:room - 1] + [(f"{len(rest) - room + 1} more", WAIT, False)]
        return out + rest

    def show_it(self):
        self.leaving.stop()
        if len(self.items) < 2:  # a single small thing needs no list
            self.turn.stop()
            return self.hide()
        self.setFixedSize(self.WIDE, len(self.rows()) * (self.TALL + self.GAP))
        self.changed()
        if not self.isVisible():
            self.setWindowOpacity(0.0)
            self.show()
        if self.windowOpacity() < 1:
            self._fade_to(1.0, 160)
        self.turn.start() if any(x["state"] == NOW for x in self.items) else self.turn.stop()
        self.update()

    def _fade_to(self, value, ms):
        self.fade.stop()
        self.fade.setDuration(ms)
        self.fade.setStartValue(self.windowOpacity())
        self.fade.setEndValue(value)
        self.fade.start()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(self.type)
        measure, now = QFontMetrics(self.type), time.monotonic()
        for i, (text, state, side) in enumerate(self.rows()):
            inset = 14 if side else 0  # something in between hangs below the one it came into
            text = measure.elidedText(text, Qt.ElideRight, self.WIDE - 36 - inset)
            wide = measure.horizontalAdvance(text) + 33
            y = i * (self.TALL + self.GAP) + 0.5
            box = QRectF(self.width() - wide - 0.5 if self.right else 0.5 + inset, y, wide, self.TALL - 1)
            round_ = box.height() / 2
            p.setPen(Qt.NoPen)
            body = QLinearGradient(box.topLeft(), box.topRight())
            body.setColorAt(0, clear(QColor(24, 48, 170) if state == NOW else INK, 232 if state == NOW else 212))
            body.setColorAt(1, clear(DEEP if state == NOW else INK, 232 if state == NOW else 212))
            p.setBrush(body)
            p.drawRoundedRect(box, round_, round_)
            p.setBrush(Qt.NoBrush)
            if state == NOW:  # light runs round the one that is being worked on
                light = QConicalGradient(box.center(), -now * 130 % 360)
                for at, colour, alpha in ((0, BLUE, 120), (0.12, ICE, 255), (0.3, BLUE, 120), (0.5, BLUE, 120), (0.62, ICE, 200), (0.8, BLUE, 120), (1, BLUE, 120)):
                    light.setColorAt(at, clear(colour, alpha))
                p.setPen(QPen(light, 1.3))
            else:
                p.setPen(QPen(clear(BLUE, 85 if state == DONE else 125), 1))
            p.drawRoundedRect(box, round_, round_)
            c = QPointF(box.left() + 12, box.center().y())
            if state == DONE:
                p.setPen(QPen(ICE, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.drawPolyline([c + QPointF(-4, 0), c + QPointF(-1.2, 3), c + QPointF(4, -3.4)])
            elif state == NOW:
                draw_orb(p, c, 4.6, now * 1.4, detail=0.45)
            elif side:
                p.setPen(QPen(clear(ICE, 170), 1.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.drawPolyline([c + QPointF(-3, -4), c + QPointF(-3, 1.5), c + QPointF(3.5, 1.5)])
            else:
                p.setPen(QPen(clear(ICE, 130), 1.4))
                p.drawEllipse(c, 3.6, 3.6)
            at = QRectF(box.left() + 21, y, wide - 24, self.TALL - 1)
            p.setPen(QColor(0, 0, 0, 150))  # readable on light and dark windows
            p.drawText(at.translated(0.7, 0.8), Qt.AlignVCenter, text)
            p.setPen(QColor(214, 232, 255, 175 if state == DONE else 252))
            p.drawText(at, Qt.AlignVCenter, text)
