"""Presses the real buttons, with stand-ins for YouTube and the AI."""

import json
import time

import pytest
from PySide6.QtCore import QDate, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from extractor import config, engine, paths
from extractor.ui import theme
from extractor.ui.main_window import MainWindow


@pytest.fixture(scope="session")
def qt():
    app = QApplication.instance() or QApplication([])
    theme.apply(app)
    return app


@pytest.fixture
def win(qt, monkeypatch):
    w = MainWindow()
    w.opened, w.told = [], []
    w.open_page = w.opened.append
    w.tell = lambda *a: w.told.append(a)
    w.resize(1536, 793)
    w.show()
    qt.processEvents()
    yield w
    w.guide.finish()
    w.close()


def wait(qt, ready):
    end = time.monotonic() + 20
    while not ready():
        assert time.monotonic() < end, "took too long"
        qt.processEvents()
        time.sleep(0.01)
    qt.processEvents()


def click(w):
    QTest.mouseClick(w, Qt.LeftButton)


def test_pull_videos_from_start_to_finish(qt, win, ai):
    ai(lambda *_: "- He picks Evloev [20]")
    p = win.pull
    win.guide.start()
    assert win.guide.title.text() == "Paste a channel"
    p.links.setPlainText("https://www.youtube.com/@test")
    win.guide.refresh()
    assert win.guide.title.text() == "Find its videos"
    p.start.setDate(QDate(2026, 3, 15))
    p.end.setDate(QDate(2026, 3, 22))
    click(p.find)
    wait(qt, lambda: p.found and not p.busy)
    win.guide.refresh()
    assert win.guide.title.text() == "Tick what you want" and p.ticked() == []
    row = next(r for r in range(p.table.rowCount()) if p.table.item(r, 1).data(Qt.UserRole) == "a")
    QTest.mouseClick(p.table.viewport(), Qt.LeftButton, pos=p.table.visualItemRect(p.table.item(row, 0)).center())
    assert [v["id"] for v in p.ticked()] == ["a"] and p.count.text() == "1 of 2 ticked"
    win.guide.refresh()
    click(win.guide.next)
    p.find_models()
    wait(qt, lambda: p.model.currentText() == "a-model")
    p.notes_too.setChecked(False)
    win.guide.refresh()
    assert win.guide.title.text() == "Read them"
    click(p.read)
    wait(qt, lambda: win.opened and not p.busy)
    assert "He picks Evloev" in win.opened[0].read_text(encoding="utf-8")
    assert win.results.table.rowCount() == 1 and not win.told
    saved = config.load()
    assert saved.links.endswith("@test") and saved.model == "a-model"


def test_says_what_is_missing(qt, win):
    click(win.pull.find)
    click(win.pull.read)
    assert [t[0] for t in win.told] == ["Channels", "Videos"]


def test_ollama_off_says_so(qt, win, monkeypatch):
    def off(*_, **__):
        raise engine.requests.ConnectionError("off")
    monkeypatch.setattr(engine.requests, "get", off)
    win.pull.find_models()
    wait(qt, lambda: win.told)
    assert win.told[0][0] == "Couldn't reach Ollama"


def test_nothing_is_cut_off_on_a_small_laptop(qt, win):
    win.resize(1366, 700)
    qt.processEvents()
    for i, page in enumerate((win.pull, win.results)):
        win.show_page(i)
        qt.processEvents()
        for b in page.findChildren(type(win.pull.find)):
            spot = b.mapTo(win, b.rect().bottomRight())
            assert b.isVisible() and spot.x() < win.width() and spot.y() < win.height(), b.text()
            assert b.width() >= b.sizeHint().width(), b.text()


def test_first_open_picks_up_the_test_versions_settings(home):
    old = home / "user" / "Desktop" / "Fight Channel Digest test 3"
    old.mkdir(parents=True)
    (old / "settings.json").write_text(json.dumps({"links": "@abc", "address": "10.1.1.1:11434", "model": "m", "extra": 1}))
    s = config.load()
    assert (s.links, s.address, s.model, s.guide_done) == ("@abc", "10.1.1.1:11434", "m", False)
    s.links = "@new"
    s.save()
    assert config.load().links == "@new" and paths.config_path().exists()
