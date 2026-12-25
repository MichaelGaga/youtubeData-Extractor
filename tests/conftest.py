"""Every test gets a throwaway home folder and no real YouTube, ESPN or Ollama."""

import datetime as dt
import io
import json
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from extractor import engine  # noqa: E402
from extractor.ui import theme  # noqa: E402
from extractor.ui.main_window import MainWindow  # noqa: E402

ESPN = {"events": [{"name": "UFC Fight Night: Evloev vs. Murphy", "date": "2026-03-21T17:00Z", "competitions": [
    {"competitors": [{"athlete": {"displayName": a}}, {"athlete": {"displayName": b}}]}
    for a, b in (("Michael Page", "Sam Patterson"), ("Movsar Evloev", "Lerone Murphy"))]}]}
SAID = [(0, "welcome back to the show everyone"), (20, "i have a voyev by decision here at minus one fifteen"),
        (26, "he just holds people down for five rounds"), (600, "then mvp i am passing on this one the price is gone"),
        (4000, "late add i like lorone murphy small at plus two oh five half a unit")]


class Reply:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


def stamp(*day):
    return dt.datetime(*day, 12).timestamp()


class YouTube:
    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def extract_info(self, url, download=False):
        if url.endswith("/streams"):
            return {"entries": [{"id": "LIVE", "title": "on now", "live_status": "is_live"},
                                {"id": "old", "title": "Old", "timestamp": stamp(2025, 1, 1)}]}
        if url.endswith("/videos"):
            return {"entries": [{"id": "a", "title": "UFC London Murphy vs Evloev bets", "timestamp": stamp(2026, 3, 19)},
                                {"id": "c", "title": "No caps", "timestamp": stamp(2026, 3, 19)}]}
        info = {"title": "UFC London Murphy vs Evloev bets", "channel": "Test show", "timestamp": stamp(2026, 3, 19),
                "duration": 4100}
        if url.endswith("=c"):
            return {**info, "title": "No caps", "formats": [{}]}
        return {**info, "automatic_captions": {"en": [{"ext": "json3", "url": "translated"}],
                                               "en-orig": [{"ext": "json3", "url": "GOOD"}]}}

    def urlopen(self, url):
        assert url == "GOOD", "took a translated track"
        return io.BytesIO(json.dumps({"events": [{"tStartMs": s * 1000, "segs": [{"utf8": t}]} for s, t in SAID]
                                      + [{"tStartMs": 1}]}).encode())


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("EXTRACTOR_HOME", str(tmp_path / "home"))
    (tmp_path / "data").mkdir()
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))      # where Linux keeps its bin
    monkeypatch.setattr("pathlib.Path.home", classmethod(lambda cls: tmp_path / "user"))
    monkeypatch.setattr(engine, "_ydl", lambda **_: YouTube())
    monkeypatch.setattr(engine.requests, "get", lambda url, **_: Reply(ESPN if "espn" in url else {"models": [{"name": "a-model"}]}))
    return tmp_path


@pytest.fixture
def ai(monkeypatch):
    """ai(answer) makes the AI say answer(system, transcript, asked_for_a_shape). Returns what it was asked."""
    def use(answer):
        asked = []

        def post(url, json=None, **_):
            if url.endswith("/api/show"):
                return Reply({"model_info": {"m.context_length": 131072}})
            asked.append(json)
            return Reply({"message": {"content": answer(json["messages"][0]["content"], json["messages"][1]["content"],
                                                        "format" in json)}})
        monkeypatch.setattr(engine.requests, "post", post)
        return asked
    return use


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
