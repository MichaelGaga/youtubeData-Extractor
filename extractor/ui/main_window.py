"""The window: Pull videos on one page, everything it has made so far on the other."""

import datetime as dt
import threading

from PySide6.QtCore import QDate, QFile, QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QCompleter, QDateEdit, QFrame, QHBoxLayout, QLabel,
                               QLineEdit, QMainWindow, QMessageBox, QPlainTextEdit, QProgressBar, QSizePolicy,
                               QStackedWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from .. import APP_NAME, __version__, ai, config, engine, paths, prompts
from .guide import Guide
from .parts import button, label, table
from .past_prompts import PastPrompts
from .reader import Reader
from .update_bar import UpdateBar

MANY = 10          # asks first above this many videos in one go


class Signals(QObject):
    log = Signal(str)
    models = Signal(str, object, bool)      # which AI, its models or what went wrong, quiet
    found = Signal(object, str)
    done = Signal(object, object)
    failed = Signal(str)


class PullPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.setObjectName("page")
        self.win, self.found, self.busy, self.reading, self.stopping = win, {}, False, False, False
        s = win.settings
        self.sig = Signals(self)
        self.sig.log.connect(self.say)
        self.sig.models.connect(self.on_models)
        self.sig.found.connect(self.on_found)
        self.sig.done.connect(self.on_done)
        self.sig.failed.connect(self.on_failed)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        row.addLayout(self.left(s), 1)
        row.addWidget(self.right(s))

    # ---- left: which videos ---------------------------------------------------
    def left(self, s) -> QVBoxLayout:
        lay = QVBoxLayout()
        lay.setContentsMargins(28, 22, 28, 22)
        lay.setSpacing(8)
        lay.addWidget(label("YouTube channels, one per line"))
        self.links = QPlainTextEdit(s.links)
        self.links.setPlaceholderText("https://www.youtube.com/@channelname")
        self.links.setFixedHeight(84)
        self.links.setTabChangesFocus(True)
        lay.addWidget(self.links)
        lay.addSpacing(6)
        lay.addWidget(label("Videos posted between"))
        row = QHBoxLayout()
        row.setSpacing(8)
        today = QDate.currentDate()
        self.start, self.end = QDateEdit(today.addDays(-14)), QDateEdit(today)
        for d in (self.start, self.end):
            d.setDisplayFormat("d MMM yyyy")
            d.setCalendarPopup(True)
            d.setFixedWidth(148)
        row.addWidget(self.start)
        row.addWidget(QLabel("and"))
        row.addWidget(self.end)
        for days in (7, 14, 30):
            row.addWidget(button(f"Last {days} days", lambda n=days: self.last(n)))
        row.addStretch(1)
        lay.addLayout(row)
        lay.addSpacing(6)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.find = button("Find videos", self.find_videos, "dark")
        row.addWidget(self.find)
        row.addWidget(button("Tick all", lambda: self.tick_all(True)))
        row.addWidget(button("Untick all", lambda: self.tick_all(False)))
        self.count = label("No videos yet")
        row.addSpacing(8)
        row.addWidget(self.count)
        row.addStretch(1)
        lay.addLayout(row)
        self.table = table(["Pull", "Video", "Posted, roughly", "Length", "Type"], [60, 0, 140, 90, 120])
        self.table.cellClicked.connect(lambda r, _c: self.flip(r))
        lay.addWidget(self.table, 1)
        return lay

    # ---- right: what to do with them -------------------------------------------
    def right(self, s) -> QFrame:
        side = QFrame()
        side.setObjectName("side")
        side.setFixedWidth(430)
        lay = QVBoxLayout(side)
        lay.setContentsMargins(24, 22, 24, 22)
        lay.setSpacing(8)
        row = QHBoxLayout()
        row.addWidget(label("What the AI should do"))
        row.addStretch(1)
        self.past = button("Past prompts", self.past_prompts)
        row.addWidget(self.past)
        lay.addLayout(row)
        self.prompt = QPlainTextEdit(s.prompt)
        self.prompt.setMinimumHeight(76)
        self.prompt.setTabChangesFocus(True)
        lay.addWidget(self.prompt, 3)
        self.notes_too = QCheckBox("Also sort picks, results and news by fight")
        self.notes_too.setChecked(s.notes_too)
        lay.addWidget(self.notes_too)
        lay.addSpacing(6)
        self.ai_box = QWidget()
        self.ai_box.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)      # never squeezed on a small screen
        box = QVBoxLayout(self.ai_box)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(8)
        box.addWidget(label("Which AI"))
        self.place = QComboBox()
        for kind, about in ai.PLACES.items():
            self.place.addItem(about["name"], kind)
        self.place.setCurrentIndex(max(0, self.place.findData(s.place)))
        box.addWidget(self.place)
        self.site = QLineEdit()                 # the address of any other AI
        self.site.setPlaceholderText("Address, like localhost:1234 or https://api.example.com/v1")
        self.site.returnPressed.connect(self.find_models)
        box.addWidget(self.site)
        row = QHBoxLayout()
        self.address = QLineEdit()              # Ollama's address, or the API key for an online AI
        self.address.returnPressed.connect(self.find_models)
        row.addWidget(self.address, 1)
        row.addWidget(button("Find models", self.find_models))
        box.addLayout(row)
        self.key_row = QWidget()
        row = QHBoxLayout(self.key_row)
        row.setContentsMargins(0, 0, 0, 0)
        self.hint = label("", "hint")
        row.addWidget(self.hint, 1)
        self.key_page = button("Get a key", self.get_key)
        row.addWidget(self.key_page)
        box.addWidget(self.key_row)
        self.model = QComboBox()
        self.model.setEditable(True)            # so a long list can be searched by typing
        self.model.setInsertPolicy(QComboBox.NoInsert)
        self.model.setMaxVisibleItems(14)
        self.model.lineEdit().setPlaceholderText("Press Find models, then pick one")
        self.model.completer().setCompletionMode(QCompleter.PopupCompletion)
        self.model.completer().setFilterMode(Qt.MatchContains)
        box.addWidget(self.model)
        lay.addWidget(self.ai_box)
        self.used = s.place                     # the AI whose key and model are on screen
        self.show_ai()
        self.place.currentIndexChanged.connect(lambda *_: self.switch_ai())
        lay.addSpacing(8)
        row = QHBoxLayout()
        self.read = button("Read the ticked videos", self.read_videos, "primary")
        self.read.setMinimumHeight(46)
        self.halt = button("Stop", self.stop)
        self.halt.setMinimumHeight(46)
        self.halt.setEnabled(False)
        row.addWidget(self.read, 1)
        row.addWidget(self.halt)
        lay.addLayout(row)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 1)
        lay.addWidget(self.bar)
        self.log = QPlainTextEdit()
        self.log.setObjectName("log")
        self.log.setReadOnly(True)
        self.log.setMinimumHeight(56)
        lay.addWidget(self.log, 4)
        return side

    def past_prompts(self) -> None:
        d = PastPrompts(self.win)
        if d.exec():
            prompts.hold(self.prompt.toPlainText())
            self.prompt.setPlainText(d.chosen)
            self.prompt.setFocus()

    # ---- the list ------------------------------------------------------------------
    def last(self, days: int) -> None:
        today = QDate.currentDate()
        self.start.setDate(today.addDays(-days))
        self.end.setDate(today)

    def ticked(self) -> list:
        return [v for v in self.found.values() if v["on"]]

    def mark(self, row: int) -> None:
        v = self.found[self.table.item(row, 1).data(Qt.UserRole)]
        self.table.item(row, 0).setCheckState(Qt.Checked if v["on"] else Qt.Unchecked)

    def flip(self, row: int) -> None:
        if not self.busy:
            v = self.found[self.table.item(row, 1).data(Qt.UserRole)]
            v["on"] = not v["on"]
            self.mark(row)
            self.recount()

    def tick_all(self, on: bool) -> None:
        if not self.busy:
            for v in self.found.values():
                v["on"] = on
            for row in range(self.table.rowCount()):
                self.mark(row)
            self.recount()

    def recount(self) -> None:
        self.count.setText(f"{len(self.ticked())} of {len(self.found)} ticked" if self.found else "No videos yet")

    def fill(self, videos: dict) -> None:
        self.found = dict(sorted(videos.items(), key=lambda x: x[1]["about"], reverse=True))
        self.table.setRowCount(len(self.found))
        for row, (vid, v) in enumerate(self.found.items()):
            day = engine.nice_date(dt.date.fromisoformat(v["about"])) if v["about"] else ""
            cells = ["", v["title"], day, engine.clock(v["seconds"]) if v["seconds"] else "",
                     "Live stream" if v["live"] else "Video"]
            for col, text in enumerate(cells):
                item = QTableWidgetItem(text)
                item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)     # ticking goes through flip()
                self.table.setItem(row, col, item)
            self.table.item(row, 1).setData(Qt.UserRole, vid)
            self.table.item(row, 1).setToolTip(v["title"])
            self.mark(row)
        self.recount()

    # ---- jobs ------------------------------------------------------------------------
    def say(self, text: str) -> None:
        self.log.appendPlainText(text)

    def set_busy(self, on: bool) -> None:
        self.busy, self.stopping = on, False
        self.find.setEnabled(not on)
        self.read.setEnabled(not on)
        self.halt.setEnabled(on)
        self.bar.setRange(0, 0 if on else 1)
        if not on:
            self.reading = False

    def stop(self) -> None:
        self.stopping = True
        self.say("Stopping after this step...")

    def keep(self) -> None:
        """Saves what's typed, so it is all there next time."""
        s = self.win.settings
        s.links, s.prompt = self.links.toPlainText().strip(), self.prompt.toPlainText().strip()
        s.notes_too, s.place = self.notes_too.isChecked(), self.used
        s.remember(self.chosen())
        s.save()

    # ---- which AI -----------------------------------------------------------------------------
    def chosen(self) -> ai.Ai:
        """The AI as it is on screen."""
        typed, model = self.address.text().strip(), self.model.currentText().strip()
        if self.used == "ollama":
            return ai.Ai(self.used, model, typed)
        return ai.Ai(self.used, model, self.site.text().strip() if self.used == "other" else "", typed)

    def show_ai(self) -> None:
        saved = self.win.settings.ai(self.used)
        self.address.setEchoMode(QLineEdit.Password if saved.online else QLineEdit.Normal)
        self.address.setPlaceholderText("Address, like 10.0.0.5 or localhost" if not saved.online else "API key, if it needs one"
                                        if self.used == "other" else f"Paste your {saved.name} API key")
        self.address.setText(saved.key if saved.online else saved.address)
        self.site.setVisible(self.used == "other")
        self.site.setText(saved.address if self.used == "other" else "")
        self.key_row.setVisible(saved.online)
        self.key_page.setVisible("keys" in ai.PLACES[self.used])
        self.hint.setText(ai.PLACES[self.used].get("hint", ""))
        self.model.clear()
        if saved.model:
            self.model.addItem(saved.model)

    def switch_ai(self) -> None:
        self.keep()                              # what was typed for the last one
        self.used = self.place.currentData()
        self.show_ai()
        self.keep()
        if self.address.text() or self.site.text():
            self.find_models(quiet=True)

    def get_key(self) -> None:
        self.win.open_outside(QUrl(ai.PLACES[self.used]["keys"]))

    def dates(self):
        a, b = self.start.date().toPython(), self.end.date().toPython()
        return (a, b) if a <= b else (b, a)

    def find_models(self, quiet: bool = False) -> None:
        one = self.chosen()
        if one.place == "other" and not one.address:
            return None if quiet else self.win.tell("AI", "Type that AI's address first, like localhost:1234.")
        if quiet and one.online and not one.key and one.place != "other":
            return

        def work():
            try:
                found = ai.models(one)
            except Exception as ex:  # noqa: BLE001 - off, wrong address or key, no internet
                found = str(ex) if isinstance(ex, (ai.AiGone, ai.NoAnswer)) else None
            self.sig.models.emit(one.place, found, quiet)
        threading.Thread(target=work, daemon=True).start()

    def on_models(self, place: str, names, quiet: bool) -> None:
        if place != self.used:                   # another AI was picked meanwhile
            return
        if names and not isinstance(names, str):
            now = self.model.currentText()
            self.model.clear()
            self.model.addItems(names)
            if now in names or place == "ollama" or len(names) == 1:
                self.model.setCurrentText(now if now in names else names[0])
            else:                                # some cost far more than others, so the choice is yours
                self.model.setCurrentIndex(-1)
                self.say(f"{len(names)} models found. Pick one in the list.")
            if not quiet:
                self.keep()
        elif quiet:
            return
        elif place != "ollama":
            self.win.tell(ai.PLACES[place]["name"], names or "It answered, but listed no models this app can use.",
                          "If you know the model's name, you can type it in the box yourself." if place == "other" else "")
        else:
            self.win.tell("Couldn't reach Ollama", "Nothing answered at that address." if names is None else
                          "Ollama answered, but it has no models yet.",
                          "Check that PC is on. In Ollama's settings there, turn on Expose Ollama to the network. "
                          "If Ollama runs on this PC, type localhost." if names is None else "Pull one in Ollama first.")

    def find_videos(self) -> None:
        links = [x.strip() for x in self.links.toPlainText().splitlines() if x.strip()]
        if not links:
            self.win.tell("Channels", "Paste at least one channel link first.")
            return
        days = self.dates()
        self.keep()
        self.set_busy(True)

        def work():
            got, wrong = {}, ""
            for link in links:
                if self.stopping:
                    break
                self.sig.log.emit(f"Looking through {link}")
                try:
                    for v in engine.list_videos(link, *days, self.sig.log.emit):
                        got.setdefault(v["id"], {**v, "on": False})
                except Exception as ex:  # noqa: BLE001 - shown in the box
                    wrong = engine.clean(ex)
                    self.sig.log.emit(f"  {wrong}")
            self.sig.found.emit(got, wrong)
        threading.Thread(target=work, daemon=True).start()

    def on_found(self, videos: dict, wrong: str) -> None:
        stopped = self.stopping
        self.set_busy(False)
        self.fill(videos)
        self.say(f"  {len(videos)} videos found.")
        if not videos and not stopped:
            self.win.tell("Nothing found", wrong or "No videos in those dates. Try going back further.")

    def read_videos(self) -> None:
        items = self.ticked()
        prompt, notes = self.prompt.toPlainText().strip(), self.notes_too.isChecked()
        one = self.chosen()
        if not items:
            return self.win.tell("Videos", "Tick at least one video in the list first.")
        if one.place == "other" and not one.address:
            return self.win.tell("AI", "Type that AI's address first, like localhost:1234.")
        if one.online and not one.key and one.place != "other":
            return self.win.tell("AI", f"Paste your {one.name} key first. Get a key opens the page that makes one.")
        if not one.model:
            return self.win.tell("AI", "Press Find models, then pick one." if one.online else
                                 "Turn on your Ollama PC, then press Find models.")
        if not prompt and not notes:
            return self.win.tell("AI", "Type what the AI should do, or tick the box under it.")
        if len(items) > MANY and not self.win.ask(
                "That's a lot at once", f"You ticked {len(items)} videos. YouTube may block you for a while if you pull "
                "too many in one go.", "Read them all"):
            return
        days = self.dates()
        self.keep()
        prompts.ran(prompt)
        self.set_busy(True)
        self.reading = True

        def work():
            try:
                page, counts = engine.run(items, *days, one, self.sig.log.emit, lambda: self.stopping, prompt, notes)
                self.sig.done.emit(page, counts)
            except Exception as ex:  # noqa: BLE001 - shown in a pop-up
                self.sig.failed.emit(str(ex))
        threading.Thread(target=work, daemon=True).start()

    def on_done(self, page, counts) -> None:
        self.set_busy(False)
        self.say(f"Done. Read {counts['captions']} of {counts['videos']} videos. The page is under Finished pages.")
        self.win.results.reload()
        self.win.open_page(page)

    def on_failed(self, why: str) -> None:
        self.set_busy(False)
        self.say(f"Stopped: {why}")
        self.win.tell("It stopped", why)


class ResultsPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.setObjectName("page")
        self.win, self.rows = win, []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 22, 28, 22)
        lay.setSpacing(10)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.back = button("Back", self.go_back)
        row.addWidget(self.back)
        self.title = label("")
        row.addWidget(self.title)
        row.addStretch(1)
        self.open = button("Open the page", self.open_row, "primary")
        row.addWidget(self.open)
        row.addWidget(button("Open the folder", lambda: win.open_outside(QUrl.fromLocalFile(str(paths.results_dir())))))
        lay.addLayout(row)
        self.table = table(["Made", "Channel", "Videos", "What you asked", "Model", ""], [190, 160, 0, 0, 160, 116])
        self.table.verticalHeader().setDefaultSectionSize(46)
        self.table.cellDoubleClicked.connect(lambda *_: self.open_row())
        lay.addWidget(self.table, 1)
        self.reader = Reader()
        self.reader.outside.connect(lambda url: win.open_outside(url))
        self.reader.moved.connect(self.refresh)
        lay.addWidget(self.reader, 1)
        self.reload()
        self.refresh()

    def refresh(self) -> None:
        """Either the list or the page being read."""
        reading = bool(self.reader.trail)
        self.reader.setVisible(reading)
        self.back.setVisible(reading)
        self.table.setVisible(not reading)
        self.title.setVisible(not reading)
        self.open.setVisible(not reading)

    def go_back(self) -> None:
        self.reader.back()
        if not self.reader.trail:
            self.table.setFocus()

    def reload(self) -> None:
        self.rows = engine.past_pages()
        self.title.setText(f"{len(self.rows)} finished page{'' if len(self.rows) == 1 else 's'}" if self.rows
                           else "Nothing here yet. Finished pages land here.")
        self.open.setEnabled(bool(self.rows))
        self.table.setRowCount(len(self.rows))
        for r, x in enumerate(self.rows):
            for c, text in enumerate((x["made"], x["channels"], "; ".join(x["videos"]), x["prompt"].replace("\n", " "),
                                      x.get("model") or "Not recorded")):      # pages made before 1.0.5
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                self.table.setItem(r, c, item)
            bin_it = button("Delete", lambda n=r: self.delete(n), "small")
            bin_it.setToolTip("Moves this page to the Recycle Bin")
            holder = QWidget()
            box = QHBoxLayout(holder)
            box.setContentsMargins(0, 0, 14, 1)
            box.addStretch(1)
            box.addWidget(bin_it)
            self.table.setCellWidget(r, 5, holder)
        if self.rows:
            self.table.selectRow(0)

    def open_row(self) -> None:
        r = self.table.currentRow()
        if 0 <= r < len(self.rows):
            self.win.open_page(paths.results_dir() / self.rows[r]["file"])

    def delete(self, at: int) -> None:
        """Asks, then puts one page in the Recycle Bin. Its transcripts stay, so YouTube isn't asked for them again."""
        self.table.selectRow(at)            # shows which one behind the question
        x, down = self.rows[at], self.table.verticalScrollBar().value()
        more = f"\nand {len(x['videos']) - 3} more" if len(x["videos"]) > 3 else ""
        if not self.win.ask("Delete this page?", f"Delete this page?\n\nMade {x['made']}\n" + "\n".join(x["videos"][:3]) + more
                            + "\n\nIt goes to the Recycle Bin, so you can get it back.", "Delete", careful=True):
            return
        page = paths.results_dir() / x["file"]
        gone = QFile(str(page)).moveToTrash() or not page.exists()
        self.reload()
        if not gone:
            return self.win.tell("Couldn't delete it", "Windows wouldn't move that page to the Recycle Bin. "
                                 "It may be open in another program.")
        self.table.selectRow(min(at, len(self.rows) - 1))
        self.table.verticalScrollBar().setValue(down)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = config.load()
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(1080, 660)
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.pages = QStackedWidget()
        self.results = ResultsPage(self)
        self.pull = PullPage(self)
        self.pages.addWidget(self.pull)
        self.pages.addWidget(self.results)
        self.update_bar = UpdateBar(self, lambda: self.pull.busy)
        lay.addWidget(self.header())
        lay.addWidget(self.update_bar)
        lay.addWidget(self.pages, 1)
        self.setCentralWidget(body)
        self.show_page(0)
        self.guide = Guide(self)

    def header(self) -> QFrame:
        h = QFrame()
        h.setObjectName("header")
        row = QHBoxLayout(h)
        row.setContentsMargins(28, 0, 28, 0)
        row.setSpacing(0)
        row.addWidget(label(APP_NAME, "appName"))
        row.addSpacing(28)
        self.tabs = []
        for i, name in enumerate(("Pull videos", "Finished pages")):
            b = button(name, lambda n=i: self.show_page(n), "tab")
            b.setCheckable(True)
            self.tabs.append(b)
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(label(f"Version {__version__}", "version"))
        row.addSpacing(14)
        row.addWidget(button("Check for updates", lambda: self.update_bar.check(), "light"))
        row.addSpacing(8)
        row.addWidget(button("Show guide", lambda: self.guide.start(), "light"))
        return h

    def begin(self) -> None:
        """Opens filling the screen, then looks for the AI and shows the guide the first time."""
        self.showMaximized()
        QTimer.singleShot(600, lambda: self.pull.find_models(quiet=True))
        if not self.settings.guide_done:
            QTimer.singleShot(900, self.guide.start)

    def show_page(self, n: int) -> None:
        self.pages.setCurrentIndex(n)
        for i, b in enumerate(self.tabs):
            b.setChecked(i == n)

    def open_page(self, path) -> None:
        """Shows a finished page in the app."""
        try:
            self.results.reader.open(path, fresh=True)
        except OSError:
            self.results.reload()
            self.tell("Page not found", "That page can't be opened. It may have been moved or deleted.")
            return
        self.show_page(1)

    def open_outside(self, url: QUrl) -> None:
        """Folders in Explorer, YouTube in the browser."""
        QDesktopServices.openUrl(url)

    def tell(self, title: str, text: str, more: str = "") -> None:
        m = QMessageBox(QMessageBox.Information, title, text, QMessageBox.Ok, QApplication.activeModalWidget() or self)
        m.setTextFormat(Qt.PlainText)       # what went wrong can hold anything
        m.setInformativeText(more)
        m.exec()

    def ask(self, title: str, text: str, yes: str, careful: bool = False) -> bool:
        """Careful means pressing Enter goes back."""
        m = QMessageBox(QMessageBox.Question, title, text, QMessageBox.NoButton, QApplication.activeModalWidget() or self)
        go = m.addButton(yes, QMessageBox.AcceptRole)
        back = m.addButton("Go back", QMessageBox.RejectRole)
        m.setDefaultButton(back if careful else go)
        m.setTextFormat(Qt.PlainText)       # a video's title can hold anything
        m.exec()
        return m.clickedButton() is go

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "guide"):
            self.guide.refresh()

    def closeEvent(self, e):
        self.pull.stopping = True
        self.pull.keep()
        super().closeEvent(e)
