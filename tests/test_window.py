"""Presses the real buttons, with stand-ins for YouTube and the AI."""

import json
import time
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QDate, Qt, QTimer, QUrl
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from extractor import ai as ais, config, engine, paths
from extractor.ui import theme
from extractor.ui.main_window import MainWindow
from extractor.ui.sections import lay_out


@pytest.fixture(scope="session")
def qt():
    app = QApplication.instance() or QApplication([])
    theme.apply(app)
    return app


@pytest.fixture
def win(qt, monkeypatch):
    w = MainWindow()
    w.opened, w.told = [], []
    w.open_outside = w.opened.append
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
    reader = win.results.reader
    wait(qt, lambda: reader.trail and not p.busy)
    assert "He picks Evloev" in reader.toPlainText() and reader.isVisible() and not win.opened
    assert win.results.table.rowCount() == 1 and not win.told
    assert "a-model" in reader.toPlainText() and win.results.table.item(0, 4).text() == "a-model"
    saved = config.load()
    assert saved.links.endswith("@test") and saved.model == "a-model"


def test_pages_open_in_the_app_and_only_youtube_goes_to_the_browser(qt, win):
    day = QDate(2026, 3, 19).toPython()
    v = engine.Video("vid", "Card preview", "Show", day, 9000, False, "automatic",
                     [(float(s), f"line {s}") for s in range(0, 9000, 10)])
    page = engine.write_page([v], [], {}, day, day, {}, "Sum it up", {"vid": "- pick [75]\n" * 80}, False)
    engine.remember(page, [v], "Sum it up")
    r = win.results
    r.reload()
    win.show_page(1)
    click(r.open)
    assert r.reader.isVisible() and not r.table.isVisible() and "pick 1:15" in r.reader.toPlainText()
    bar = r.reader.verticalScrollBar()
    bar.setValue(200)
    r.reader.follow(QUrl("transcripts/vid.html"))
    assert "line 8990" in r.reader.toPlainText() and bar.value() == 0
    r.reader.follow(QUrl("https://www.youtube.com/watch?v=vid&t=75s"))
    for bad in ("https://example.com", "file:///C:/Windows/win.ini", "../../config.json", "transcripts/none.html"):
        r.reader.follow(QUrl(bad))
    assert [u.host() for u in win.opened] == ["www.youtube.com"] and len(r.reader.trail) == 2
    click(r.back)
    assert "pick 1:15" in r.reader.toPlainText() and bar.value() == 200
    click(r.back)
    assert r.table.isVisible() and not r.reader.isVisible() and not r.back.isVisible()
    page.unlink()
    click(r.open)
    assert win.told[0][0] == "Page not found" and r.table.isVisible() and r.table.rowCount() == 0


def test_a_page_is_laid_out_in_blocks_and_nothing_is_lost(qt, win):
    day = QDate(2026, 3, 19).toPython()
    v = engine.Video("vid", "A vs B & more", "Show", day, 9000, False, "automatic", [(0.0, "hi")])
    n = {"video": v, "event": "A vs B", "fight": ("A", "B"), "fighter": "A", "kind": "pick", "bet": "to win", "odds": "",
         "stake": "", "who": "", "reason": "hands", "sec": 75, "doubts": ["odd one"]}
    said = "### Jake\n**What was said:**\n- hit [75]\n**What's next:** a rest\n### Also\nlast words"
    page = engine.write_page([v, v], [n], {"e": engine.Event("A vs B", day, [("A", "B")])}, day, day, {},
                             "First line\n**second** <b>", {"vid": said}, True, "a-model")
    old = page.read_text(encoding="utf-8")
    new = lay_out(old)
    assert new.count("class=box") == 5 and new.count("class=bar") == 3      # videos, prompt, two answers, notes
    assert new.count("class=name") == 4 and "<p class=label>What was said</p>" in new and "What's next</p><p>a rest" in new
    assert new.count("<table") == new.count("</table>") and new.count("<td") == new.count("</td>")
    two = lay_out(old, wide=True)
    assert two.index("The AI's answer") < two.index("Your prompt") < two.index("Sorted by fight")
    assert two.count("class=box") == 5 and two.count("<table") == two.count("</table>") == 6
    win.open_page(page)
    reader = win.results.reader
    assert reader.wide and reader.horizontalScrollBar().maximum() == 0
    win.resize(1080, 700)
    qt.processEvents()
    assert not reader.wide and reader.horizontalScrollBar().maximum() == 0
    shown = reader.toPlainText()
    for text in ("A vs B & more", "First line", "second <b>", "Jake", "hit 1:15", "last words", "to win", "hands", "odd one", "a-model"):
        assert text in shown, text
    script = engine.write_transcript(v).read_text(encoding="utf-8")
    assert lay_out(script) == script


def test_delete_takes_one_page_and_keeps_the_rest(qt, win, monkeypatch):
    day = QDate(2026, 3, 19).toPython()
    v = engine.Video("vid", "Card preview", "Show", day, 60, False, "automatic", [(0.0, "hi")])
    for n in range(3):
        page = paths.results_dir() / f"{n}.html"
        page.write_text(f"page {n}", encoding="utf-8")
        engine.remember(page, [v], "Sum it up")
    r = win.results
    win.show_page(1)
    r.reload()
    assert r.table.item(0, 4).text() == "Not recorded"      # older pages never saved it

    asked = []

    def press(row, answer="Delete"):
        def reply():
            m = QApplication.activeModalWidget()
            assert isinstance(m, QMessageBox) and m.defaultButton().text() == "Go back"
            asked.append(m.text())
            click(next(b for b in m.buttons() if b.text() == answer))
        QTimer.singleShot(0, reply)
        click(r.table.cellWidget(row, 5).findChild(type(r.open)))
        qt.processEvents()

    def left():
        return [x["file"] for x in r.rows]
    press(1, "Go back")
    assert left() == ["2.html", "1.html", "0.html"] and "Card preview" in asked[0] and "Recycle Bin" in asked[0]
    press(1)
    assert left() == ["2.html", "0.html"] and not (paths.results_dir() / "1.html").exists()
    assert r.title.text() == "2 finished pages" and r.table.rowCount() == 2 and not win.told
    (paths.results_dir() / "1.html").write_text("back from the bin", encoding="utf-8")
    engine.remember(paths.results_dir() / "2.html", [v], "again")
    r.reload()
    assert "1.html" in left()
    monkeypatch.setattr("extractor.ui.main_window.QFile", lambda _: SimpleNamespace(moveToTrash=lambda: False))
    press(0)
    assert win.told[0][0] == "Couldn't delete it" and (paths.results_dir() / left()[0]).exists()


def test_past_prompts_come_back(qt, win, ai):
    day = QDate(2026, 3, 19).toPython()
    v = engine.Video("vid", "Card preview", "Show", day, 60, False, "automatic", [(0.0, "hi")])
    for n, asked in enumerate(("Sum it up", "Every bet", "Sum it up", "")):
        engine.remember(paths.results_dir() / f"{n}.html", [v], asked)
    p = win.pull

    def window(do):
        def reply():
            d = QApplication.activeModalWidget()
            do(d)
            if d.isVisible():
                d.reject()
        QTimer.singleShot(0, reply)
        click(p.past)

    def names(d):
        return [r["text"] for r in d.rows]

    def first(d):                               # they come from the pages made so far
        assert names(d) == ["Sum it up", "Every bet"] and d.rows[0]["times"] == 2 and d.text.toPlainText() == "Sum it up"
        d.list.setCurrentRow(1)
        click(d.top)
        assert names(d) == ["Every bet", "Sum it up"] and d.top.text() == "Don't keep at the top"
        click(d.go)
    p.prompt.setPlainText("Half typed")
    window(first)
    assert p.prompt.toPlainText() == "Every bet"

    def second(d):                              # what was in the box isn't lost
        assert names(d) == ["Every bet", "Half typed", "Sum it up"]
        d.list.setCurrentRow(2)
        win.ask = lambda *a, **k: False
        click(d.bin)
        assert len(d.rows) == 3
        win.ask = lambda *a, **k: True
        click(d.bin)
        assert names(d) == ["Every bet", "Half typed"] and d.text.toPlainText() == "Half typed"
    window(second)
    assert p.prompt.toPlainText() == "Every bet"

    ai(lambda *_: "Fine")                       # reading videos puts the prompt on the list, even a long one
    long = "**Everything** " + "about this fight " * 20 + "\nand more"
    p.prompt.setPlainText(long)
    p.fill({"a": {"id": "a", "title": "A", "seconds": 60, "live": False, "on": True, "about": "2026-03-19"}})
    p.model.addItem("a-model")
    p.model.setCurrentText("a-model")
    click(p.read)
    wait(qt, lambda: not p.busy)
    win.show_page(0)

    def third(d):
        assert names(d) == ["Every bet", long, "Half typed"] and d.rows[1]["times"] == 1
        assert d.list.horizontalScrollBar().maximum() == 0
        while d.rows:
            click(d.bin)
        assert not d.go.isEnabled() and "Nothing here yet" in d.title.text()
    window(third)


def test_says_what_is_missing(qt, win):
    click(win.pull.find)
    click(win.pull.read)
    assert [t[0] for t in win.told] == ["Channels", "Videos"]


def test_switching_ai_keeps_each_key_and_model(qt, win, monkeypatch):
    monkeypatch.setattr(ais, "online_models", lambda one: ["big", "small"])
    p = win.pull
    p.address.setText("my-pc")
    p.place.setCurrentIndex(p.place.findData("openai"))
    assert p.address.text() == "" and p.key_row.isVisible() and p.address.echoMode() == p.address.EchoMode.Password
    p.fill({"a": {"id": "a", "title": "t", "seconds": 1, "live": False, "on": True, "about": ""}})
    click(p.read)
    assert "Paste your OpenAI key" in win.told[-1][1]
    p.address.setText("sk-1")
    p.find_models()
    wait(qt, lambda: p.model.count() == 2)
    assert p.model.currentText() == ""          # never picks a paid model by itself
    p.model.setCurrentText("small")
    p.get_key()
    assert win.opened[-1].host() == "platform.openai.com"
    p.place.setCurrentIndex(p.place.findData("ollama"))
    assert p.address.text() == "my-pc" and not p.key_row.isVisible()
    p.place.setCurrentIndex(p.place.findData("openai"))
    assert p.chosen() == ais.Ai("openai", "small", key="sk-1") and config.load().place == "openai"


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
    page = paths.results_dir() / "a.html"
    page.write_text("<p>hi</p>", encoding="utf-8")
    pull, r = win.pull, win.results
    pull.place.setCurrentIndex(pull.place.findData("groq"))      # the one with the most to show
    for show, buttons in ((lambda: win.show_page(0), pull.findChildren(type(pull.find))),
                          (lambda: win.show_page(1), [b for b in r.findChildren(type(pull.find)) if b is not r.back]),
                          (lambda: win.open_page(page), [r.back])):
        show()
        qt.processEvents()
        for b in buttons:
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
