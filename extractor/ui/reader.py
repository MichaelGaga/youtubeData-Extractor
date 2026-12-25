"""Shows a finished page inside the app. Only YouTube links leave it, for the browser."""

import re
from pathlib import Path

from PySide6.QtCore import QUrl, Signal
from PySide6.QtWidgets import QTextBrowser

from .. import paths
from .sections import lay_out
from .theme import BLUE, INK, LINE, RED, SOFT

WIDEST = 900       # longer lines are hard to read
CSS = f"""h1{{font-size:24px;font-weight:700;margin:20px 0 2px}} h2{{font-size:20px;font-weight:700;color:{RED};margin:28px 0 6px}}
h3{{font-size:17px;font-weight:700;margin:16px 0 6px}} h4{{font-size:16px;font-weight:700;margin:14px 0 4px}}
body,p,li,div{{font-size:15px;line-height:140%}} p{{margin:6px 0}} li{{margin:4px 0}} .n{{margin:8px 0}}
.s{{font-size:13px;color:{SOFT}}} .k{{background-color:{INK};color:#ffffff;font-size:13px}} .d{{color:#a33a00;font-size:14px}}
a{{color:{BLUE}}} .box{{border:1px solid {LINE};border-collapse:collapse}} .in{{padding:16px 20px}} .bar{{padding:10px 20px}}
.over{{color:#d5d7db;font-size:13px;font-weight:600}} .bar .big{{color:#ffffff}} .big{{font-size:18px;font-weight:700}}
.what{{font-size:13px;font-weight:700;color:{SOFT};margin:0 0 6px}} .gap{{font-size:12px;margin:0}}
.name{{padding:8px 20px;font-size:17px;font-weight:700}} .label{{font-weight:700;color:{RED};margin:12px 0 2px}}
.dates{{font-size:14px;margin:0 0 12px}} hr{{background-color:{LINE}}} .chan{{color:{SOFT}}}"""


class Reader(QTextBrowser):
    outside = Signal(QUrl)          # a YouTube link was clicked
    moved = Signal()                # another page is showing, or none is left

    def __init__(self):
        super().__init__()
        self.setObjectName("reader")
        self.setOpenLinks(False)
        self.anchorClicked.connect(self.follow)
        self.trail = []             # the pages Back goes through, each with how far down it was

    def open(self, page: Path) -> None:
        text = page.read_text(encoding="utf-8")
        if self.trail:
            self.trail[-1][1] = self.verticalScrollBar().value()
        self.trail.append([page, 0])
        self.fill(text)

    def fill(self, text: str) -> None:
        """Qt knows less styling than a browser, so the page's own styles are swapped for simpler ones."""
        text = lay_out(text)
        text = re.sub(r"<style>.*?</style>", lambda _: f"<style>{CSS}</style>", text, count=1, flags=re.S)
        text = text.replace("<small>", "<span class=s>").replace("</small>", "</span>")     # Qt shrinks small twice
        self.setHtml(re.sub(r"<span class=k>(.*?)</span>", r"<span class=k>&nbsp;\1&nbsp;</span>&nbsp; ", text))
        self.verticalScrollBar().setValue(self.trail[-1][1])
        self.setFocus()
        self.moved.emit()

    def back(self) -> None:
        self.trail.pop()
        while self.trail:
            try:
                return self.fill(self.trail[-1][0].read_text(encoding="utf-8"))
            except OSError:         # deleted while another page was showing
                self.trail.pop()
        self.moved.emit()

    def follow(self, url: QUrl) -> None:
        if url.scheme() == "https" and url.host() == "www.youtube.com":
            self.outside.emit(url)
        elif url.isRelative():
            home = paths.results_dir().resolve()
            page = (home / url.path()).resolve()
            if page.is_relative_to(home) and page.suffix == ".html" and page.exists():
                self.open(page)

    def resizeEvent(self, e):
        self.setViewportMargins(20, 0, max(20, self.width() - WIDEST - 40), 0)
        super().resizeEvent(e)
