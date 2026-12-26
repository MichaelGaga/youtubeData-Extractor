"""The update bar, with GitHub stood in for. Nothing is downloaded or installed."""

import threading

import pytest

from extractor import __version__, config, updater
from extractor.ui import update_bar
from test_window import click, wait

NEW = updater.Release("99.0.0", "https://github.com/x", 3)


@pytest.fixture
def bar(win, monkeypatch):
    monkeypatch.setattr(updater, "check", lambda: NEW)
    monkeypatch.setattr(updater, "can_update", lambda: True)
    monkeypatch.setattr(update_bar.QTimer, "singleShot", lambda _, do: do())
    return win.update_bar


def test_a_quiet_look_only_speaks_up_for_a_newer_version(qt, bar, monkeypatch):
    for found in (updater.Release(__version__, "", 0), None):
        monkeypatch.setattr(updater, "check", lambda r=found: r)
        bar.check(quiet=True)
        wait(qt, lambda: not bar.checking)
        assert not bar.isVisible()
    monkeypatch.setattr(updater, "check", lambda: NEW)
    bar.check(quiet=True)
    wait(qt, lambda: not bar.checking)
    assert bar.isVisible() and "99.0.0 is ready" in bar.msg.text() and bar.go.text() == "Update now"
    click(bar.later)
    assert not bar.isVisible()


def test_the_button_always_answers(qt, bar, monkeypatch):
    for found, words in ((updater.Release(__version__, "", 0), "You have the newest"), (None, "Couldn't reach GitHub")):
        monkeypatch.setattr(updater, "check", lambda r=found: r)
        bar.check()
        wait(qt, lambda: not bar.checking)
        assert words in bar.msg.text() and not bar.go.isVisible()
    go = threading.Event()                       # pressed while the first quiet look is still going
    monkeypatch.setattr(updater, "check", lambda: go.wait(10) and None)
    bar.hide()
    bar.check(quiet=True)
    bar.check()
    assert "Looking for" in bar.msg.text() and bar.isVisible()
    go.set()
    wait(qt, lambda: not bar.checking)
    assert "Couldn't reach GitHub" in bar.msg.text()


def test_update_now_downloads_closes_and_hands_over(qt, bar, win, monkeypatch):
    started, quit_ = [], []
    monkeypatch.setattr(updater, "prepare", lambda rel, progress: (progress(40), "script")[1])
    monkeypatch.setattr(updater, "launch", started.append)
    monkeypatch.setattr(update_bar.QApplication, "quit", lambda *_: quit_.append(1))
    win.pull.prompt.setPlainText("Keep me")
    bar.on_checked(NEW)
    click(bar.go)
    assert not bar.go.isEnabled()
    wait(qt, lambda: started)
    assert started == ["script"] and quit_ and not win.isVisible()
    assert "Keep me" in config.load().prompt


def test_it_waits_for_a_running_job(qt, bar, win, monkeypatch):
    monkeypatch.setattr(updater, "launch", lambda *_: pytest.fail("it closed the app during a job"))
    bar.on_checked(NEW)
    win.pull.set_busy(True)
    click(bar.go)
    assert "running job" in bar.msg.text() and not bar.updating
    win.pull.set_busy(False)
    monkeypatch.setattr(updater, "prepare", lambda *_: win.pull.set_busy(True) or "script")      # one starts meanwhile
    click(bar.go)
    wait(qt, lambda: not bar.updating)
    assert "running job" in bar.msg.text() and win.isVisible()
    win.pull.set_busy(False)


def test_a_failed_update_says_why_and_can_be_tried_again(qt, bar, win, monkeypatch):
    def broken(*_):
        raise OSError("The download didn't arrive whole.")
    monkeypatch.setattr(updater, "prepare", broken)
    bar.on_checked(NEW)
    click(bar.go)
    wait(qt, lambda: not bar.updating)
    assert "didn't arrive whole" in bar.msg.text() and bar.go.text() == "Try again" and bar.go.isEnabled()
    monkeypatch.setattr(updater, "prepare", lambda *_: "script")
    monkeypatch.setattr(updater, "launch", broken)
    click(bar.go)
    wait(qt, lambda: not bar.updating)
    assert win.isVisible() and bar.go.text() == "Try again"


def test_a_copy_run_from_source_opens_the_download_page(bar, monkeypatch):
    opened = []
    monkeypatch.setattr(updater, "can_update", lambda: False)
    monkeypatch.setattr(update_bar.QDesktopServices, "openUrl", lambda u: opened.append(u.toString()))
    bar.on_checked(NEW)
    click(bar.go)
    assert opened == [updater.PAGE]
