"""The Past prompts window: every prompt you've run on the left, the whole text of one on the right."""

import datetime as dt
import textwrap

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QListWidget, QListWidgetItem, QPlainTextEdit, QVBoxLayout, QWidget

from .. import engine, prompts
from .parts import button, label

LIST, ROW = 420, 402          # the list's width, and a row's beside the scroll bar


def first_line(text: str) -> str:
    return textwrap.shorten(text.strip().splitlines()[0].replace("**", "").lstrip("# "), 88, placeholder="...")


def about(r: dict) -> str:
    today = engine.nice_date(dt.date.today())
    times = {0: "Not run yet", 1: "used once", 2: "used twice"}.get(r["times"], f"used {r['times']} times")
    return (f"{'Today' if r['last'] == today else r['last']}, {times}" if r["times"] else times) + (
        "  ·  Kept at the top" if r["top"] else "")


class PastPrompts(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win, self.rows, self.chosen = win, [], ""
        self.setWindowTitle("Past prompts")
        self.setObjectName("page")
        self.resize(1040, 560)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(12)
        self.title = label("")
        lay.addWidget(self.title)
        row = QHBoxLayout()
        row.setSpacing(16)
        self.list = QListWidget()
        self.list.setFixedWidth(LIST)
        self.list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.currentRowChanged.connect(self.show_one)
        self.list.itemDoubleClicked.connect(lambda *_: self.use())
        row.addWidget(self.list)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setTabChangesFocus(True)
        row.addWidget(self.text, 1)
        lay.addLayout(row, 1)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.bin = button("Delete", self.delete)
        self.top = button("Keep at the top", self.keep_at_top)
        self.go = button("Use this prompt", self.use, "primary")
        row.addWidget(self.bin)
        row.addWidget(self.top)
        row.addStretch(1)
        row.addWidget(button("Go back", self.reject))
        row.addWidget(self.go)
        lay.addLayout(row)
        self.go.setDefault(True)
        self.fill()
        self.list.setFocus()

    def fill(self, at: str = "") -> None:
        """Lists them again, staying on the one with this text."""
        self.rows = prompts.past()
        self.title.setText("Every prompt you've used. Click one to read it." if self.rows
                           else "Nothing here yet. Prompts land here when you read videos.")
        self.list.clear()
        for r in self.rows:
            item, cell = QListWidgetItem(), QWidget()
            box = QVBoxLayout(cell)
            box.setContentsMargins(14, 11, 14, 11)
            box.setSpacing(4)
            for text, name in ((first_line(r["text"]), "rowTitle"), (about(r), "hint")):
                w = label(text, name)
                w.setTextFormat(Qt.PlainText)
                w.setWordWrap(True)
                w.ensurePolished()
                box.addWidget(w)
            cell.setFixedWidth(ROW)
            item.setData(Qt.AccessibleTextRole, first_line(r["text"]))
            item.setSizeHint(QSize(ROW, box.heightForWidth(ROW)))
            self.list.addItem(item)
            self.list.setItemWidget(item, cell)
        self.list.setCurrentRow(next((i for i, r in enumerate(self.rows) if r["text"] == at), 0) if self.rows else -1)
        self.show_one(self.list.currentRow())

    def show_one(self, n: int) -> None:
        r = self.rows[n] if 0 <= n < len(self.rows) else None
        self.text.setPlainText(r["text"] if r else "")
        self.top.setText("Don't keep at the top" if r and r["top"] else "Keep at the top")
        for b in (self.bin, self.top, self.go):
            b.setEnabled(bool(r))

    def keep_at_top(self) -> None:
        r = self.rows[self.list.currentRow()]
        prompts.keep_at_top(r["text"], not r["top"])
        self.fill(r["text"])

    def delete(self) -> None:
        n = self.list.currentRow()
        r = self.rows[n]
        if self.win.ask("Delete this prompt?", f"Delete this prompt?\n\n{first_line(r['text'])}\n\n"
                        "You can't get it back. Pages made with it stay.", "Delete", careful=True):
            prompts.delete(r["text"])
            after = self.rows[n + 1:] or self.rows[:n]
            self.fill(after[0]["text"] if self.rows[n + 1:] else after[-1]["text"] if after else "")

    def use(self) -> None:
        self.chosen = self.rows[self.list.currentRow()]["text"]
        self.accept()
