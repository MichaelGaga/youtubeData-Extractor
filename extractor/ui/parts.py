"""The small pieces every page is made of."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QLabel, QPushButton, QTableWidget


def label(text: str, name: str = "title") -> QLabel:
    w = QLabel(text)
    w.setObjectName(name)
    w.setWordWrap(name == "hint")
    return w


def button(text: str, on_click, name: str = "") -> QPushButton:
    b = QPushButton(text)
    b.setObjectName(name)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda *_: on_click())
    return b


def table(heads, widths) -> QTableWidget:
    t = QTableWidget(0, len(heads))
    t.setHorizontalHeaderLabels(heads)
    t.verticalHeader().hide()
    t.verticalHeader().setDefaultSectionSize(38)
    t.setShowGrid(False)
    t.setWordWrap(False)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    h = t.horizontalHeader()
    h.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    h.setHighlightSections(False)
    for i, w in enumerate(widths):
        h.setSectionResizeMode(i, QHeaderView.Fixed if w else QHeaderView.Stretch)
        if w:
            t.setColumnWidth(i, w)
    return t
