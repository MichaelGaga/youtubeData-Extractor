"""Pop-up guide: one bubble at a time, pointing at the thing to press. It moves on by itself
as soon as the app sees the step is done."""

from dataclasses import dataclass
from typing import Callable, Optional

from PySide6.QtCore import QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from . import theme


@dataclass
class Step:
    title: str
    text: str
    target: QWidget
    done: Callable[[], bool]
    next_label: str = ""          # shows a button to move on by hand


class Ring(QWidget):
    """An outline round the thing to press. Clicks go straight through it."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.hide()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(theme.RED), 4))
        p.drawRoundedRect(self.rect().adjusted(2, 2, -2, -2), 8, 8)


class Guide:
    def __init__(self, win):
        self.win, self.at, self.active = win, 0, False
        p = win.pull
        self.steps = [
            Step("Paste a channel", "Copy a YouTube channel's link and paste it here. One per line if you have more.",
                 p.links, lambda: "youtu" in p.links.toPlainText().lower() or "@" in p.links.toPlainText()),
            Step("Find its videos", "Leave the dates alone for now and press this.", p.find, lambda: bool(p.found)),
            Step("Tick what you want", "Click a video to tick it. Only ticked videos get pulled.",
                 p.table, lambda: bool(p.ticked())),
            Step("Tell the AI what to do", "Type anything you want to know, or keep what's there. Past prompts brings back one you used before.",
                 p.prompt, lambda: False, "Next"),
            Step("Pick your AI", "Using Ollama? Type that PC's address, or keep localhost if it's this one. For an online AI, "
                 "pick it in the list and paste your key. Not in the list? Pick Other. Then press Find models.", p.ai_box, lambda: bool(p.model.currentText())),
            Step("Read them", "Press this. The finished page opens by itself.", p.read, lambda: p.reading),
        ]
        self.ring = Ring(win)
        self.bubble = QFrame(win)
        self.bubble.setObjectName("bubble")
        self.bubble.setAttribute(Qt.WA_StyledBackground, True)
        self.bubble.setStyleSheet(f"#bubble {{ background: {theme.INK}; border-radius: 8px; }} "
                                  "#bubble QLabel { color: #ffffff; } "
                                  "#bubble QPushButton#quiet { background: transparent; color: #ffffff; border-color: #6c717b; }")
        self.bubble.setFixedWidth(340)
        lay = QVBoxLayout(self.bubble)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(8)
        self.count, self.title, self.text = QLabel(), QLabel(), QLabel()
        self.count.setStyleSheet("font-size: 13px;")
        self.title.setStyleSheet("font-size: 18px; font-weight: 700;")
        self.text.setWordWrap(True)
        for w in (self.count, self.title, self.text):
            lay.addWidget(w)
        row = QHBoxLayout()
        self.quit, self.next = QPushButton("Close guide"), QPushButton()
        self.quit.setObjectName("quiet")
        self.next.setObjectName("primary")
        self.quit.clicked.connect(self.finish)
        self.next.clicked.connect(self.forward)
        row.addWidget(self.quit)
        row.addStretch(1)
        row.addWidget(self.next)
        lay.addLayout(row)
        self.bubble.hide()
        self.timer = QTimer(win)
        self.timer.timeout.connect(self.refresh)

    def start(self) -> None:
        self.at, self.active = 0, True
        self.win.show_page(0)
        self.timer.start(300)
        self.refresh()

    def finish(self) -> None:
        self.active = False
        self.timer.stop()
        self.ring.hide()
        self.bubble.hide()
        self.win.settings.guide_done = True
        self.win.settings.save()

    def forward(self) -> None:
        self.at += 1
        self.refresh()

    def step(self) -> Optional[Step]:
        while self.at < len(self.steps) and self.steps[self.at].done():
            self.at += 1
        return self.steps[self.at] if self.at < len(self.steps) else None

    def refresh(self) -> None:
        if not self.active:
            return
        step = self.step()
        if step is None:
            return self.finish()
        if not step.target.isVisible():          # another page is open
            self.ring.hide()
            self.bubble.hide()
            return
        self.count.setText(f"Step {self.at + 1} of {len(self.steps)}")
        self.title.setText(step.title)
        self.text.setText(step.text)
        self.next.setVisible(bool(step.next_label))
        self.next.setText(step.next_label)
        self.bubble.layout().activate()
        self.bubble.resize(340, self.bubble.layout().totalHeightForWidth(340))
        r = QRect(step.target.mapTo(self.win, QPoint(0, 0)), step.target.size())
        self.ring.setGeometry(r.adjusted(-6, -6, 6, 6))
        b, w, h = self.bubble, self.win.width(), self.win.height()
        if r.height() > h * 0.4:                 # a big list: sit inside its bottom corner
            x, y = r.right() - b.width() - 24, r.bottom() - b.height() - 24
        elif r.bottom() + 16 + b.height() < h:
            x, y = r.left(), r.bottom() + 16
        else:
            x, y = r.left(), r.top() - b.height() - 16
        b.move(max(10, min(x, w - b.width() - 10)), max(10, min(y, h - b.height() - 10)))
        for thing in (self.ring, b):
            thing.show()
            thing.raise_()
