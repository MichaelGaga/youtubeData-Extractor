"""Reading YouTube and the fight cards when the answer isn't the usual one."""

import datetime as dt
import json

import pytest

from extractor import engine, paths
from extractor.ai import Ai

DAYS = dt.date(2026, 3, 15), dt.date(2026, 3, 22)
A = {"id": "a", "title": "Card preview"}


@pytest.fixture
def youtube(monkeypatch):
    """youtube(answer) makes YouTube reply answer(url). An error is raised."""
    def use(answer, captions=b""):
        class Stand:
            heard = []

            def __enter__(self):
                return self

            def __exit__(self, *_):
                pass

            def extract_info(self, url, download=False):
                got = answer(url)
                if isinstance(got, Exception):
                    raise got
                return got

            def urlopen(self, _):
                import io
                return io.BytesIO(captions)
        monkeypatch.setattr(engine, "_ydl", lambda **_: Stand())
    return use


@pytest.mark.parametrize("typed,base", [
    ("@show", "https://www.youtube.com/@show"), ("youtube.com/@show/videos", "https://youtube.com/@show"),
    ("https://www.youtube.com/@show/streams?view=2", "https://www.youtube.com/@show"),
    (" https://www.youtube.com/channel/UC1/ ", "https://www.youtube.com/channel/UC1"), ("show", "https://www.youtube.com/@show"),
    ("https://www.youtube.com/@show/live", "https://www.youtube.com/@show"), ("@show/videos", "https://www.youtube.com/@show"),
    ("https://www.youtube.com/@show/search?query=ufc", "https://www.youtube.com/@show"), ("m.youtube.com/c/show/videos", "https://m.youtube.com/c/show")])
def test_any_kind_of_channel_link_works(typed, base):
    assert engine.channel_base(typed) == base


@pytest.mark.parametrize("typed", ["https://www.youtube.com/watch?v=abc", "https://youtu.be/abc?si=1", "youtube.com/live/abc", "https://www.youtube.com/playlist?list=1"])
def test_a_link_to_one_video_says_to_paste_the_channel(typed):
    with pytest.raises(RuntimeError, match="Paste the channel's link"):
        engine.list_videos(typed, *DAYS)


@pytest.mark.parametrize("days_ago,seen,asked", [(10, 11, [150]), (200, 244, [150, 600]), (2900, 2400, [150, 600, 2400])])
def test_a_busy_channel_is_looked_through_as_far_as_the_dates_go(monkeypatch, days_ago, seen, asked):
    """One video a day for ten years."""
    now, went, said = dt.datetime.now(), [], []

    class Busy:
        def __init__(self, playlistend, **_):
            self.most = playlistend

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def extract_info(self, url, download=False):
            if url.endswith("streams"):
                return {"entries": []}
            went.append(self.most)
            return {"entries": [{"id": str(i), "title": "x", "timestamp": (now - dt.timedelta(i)).timestamp()} for i in range(min(3650, self.most))]}
    monkeypatch.setattr(engine, "_ydl", Busy)
    found = engine.list_videos("@show", now.date() - dt.timedelta(days_ago), now.date(), said.append)
    assert went == asked and len(found) >= min(seen, days_ago)
    assert bool(said) == (days_ago == 2900)


def test_a_channel_with_no_live_tab_still_lists_its_videos(youtube):
    said = []
    youtube(lambda url: Exception("ERROR: \x1b[0;31mThis channel does not have a streams tab\x1b[0m") if url.endswith("streams")
            else {"entries": [None, {"id": "a", "title": "No date"}, {"title": "no id"}, {"id": "b", "title": "x", "live_status": "is_upcoming"}]})
    assert engine.list_videos("@show", *DAYS, said.append) == [{"id": "a", "title": "No date", "live": False, "seconds": 0, "about": ""}]
    assert said == ["  No live streams on this channel."]


def test_a_channel_that_never_answers_says_so(youtube):
    youtube(lambda _: Exception("ERROR: blocked"))
    said = []
    with pytest.raises(RuntimeError, match="YouTube didn't answer"):
        engine.list_videos("@show", *DAYS, said.append)
    assert said == ["  videos: blocked", "  streams: blocked"]


def track(name):
    return [{"ext": "vtt", "url": "no"}, {"ext": "json3", "url": name}]


@pytest.mark.parametrize("info,best", [
    ({"subtitles": {"en-GB": track("gb"), "en": track("en")}, "automatic_captions": {"en-orig": track("auto")}}, ("en", "typed")),
    ({"subtitles": {"es": track("es")}, "automatic_captions": {"en-orig": track("auto")}}, ("auto", "automatic")),
    ({"subtitles": {"en": [{"ext": "vtt", "url": "x"}]}, "automatic_captions": {"en": track("translated")}}, (None, "none")), ({}, (None, "none"))])
def test_the_best_captions_are_picked(info, best):
    assert engine.pick_track(info) == best


def test_a_transcript_is_pulled_once_and_a_damaged_one_again(youtube):
    asked = []

    def answer(url):
        asked.append(url)
        return {"title": "Card preview", "channel": "Show", "upload_date": "20260319", "duration": 60, "was_live": True,
                "subtitles": {"en": track("en")}}
    youtube(answer, json.dumps({"events": [{"tStartMs": 1500, "segs": [{"utf8": "hello\nthere"}]}, {"segs": [{"utf8": "\n"}]}]}).encode())
    first = engine.read_video(A)
    assert first.lines == [(1.5, "hello there")] and first.day == dt.date(2026, 3, 19) and first.live and first.captions == "typed"
    again = engine.read_video(A)
    assert len(asked) == 1 and again.title == "Card preview" and [tuple(x) for x in again.lines] == first.lines
    saved = paths.results_dir() / "transcripts" / "a.json"
    for broken in ('{"id": "a", "ti', '{"day": "2026-03-19"}', "[]"):
        saved.write_text(broken, encoding="utf-8")
        assert engine.read_video(A).lines == first.lines
    assert len(asked) == 4


def test_empty_captions_are_looked_for_again_next_time(youtube):
    youtube(lambda _: {"title": "x", "timestamp": 1773900000, "subtitles": {"en": track("en")}}, b'{"events": []}')
    assert engine.read_video(A).captions == "none" and not (paths.results_dir() / "transcripts" / "a.json").exists()


@pytest.mark.parametrize("heard,says", [
    (["[youtube] a: Sign in to confirm you're not a bot. Use --cookies", "[youtube] something small"], "turning this PC away"),
    (["[youtube] a: Private video. Sign in if you've been granted access"], "^Private video"),
    (["[youtube] a: This video isn't available in your country"], "^This video isn't available"), ([], "gave nothing")])
def test_being_turned_away_is_not_called_no_captions(youtube, monkeypatch, heard, says):
    youtube(lambda _: {"title": "x", "timestamp": 1773900000, "formats": []})
    y = engine._ydl()
    y.heard = heard
    monkeypatch.setattr(engine, "_ydl", lambda **_: y)
    with pytest.raises(RuntimeError, match=says):
        engine.read_video(A)


def test_one_video_that_wont_open_doesnt_stop_the_rest(youtube, ai):
    good = engine.Video("b", "Good one", "Show", DAYS[0], 60, False, "automatic", [(0.0, "hi")])
    folder = paths.results_dir() / "transcripts"
    folder.mkdir()
    (folder / "b.json").write_text(json.dumps({**engine.asdict(good), "day": "2026-03-15"}), encoding="utf-8")
    youtube(lambda _: Exception("Private video"))
    ai(lambda *_: "Fine")
    said = []
    page, counts = engine.run([A, {"id": "b", "title": "Good one"}], *DAYS, Ai(model="m"), said.append, prompt="Sum up", notes_too=False)
    assert counts["videos"] == 1 and "  Couldn't read it: Private video" in said and "Fine" in page.read_text(encoding="utf-8")
    with pytest.raises(RuntimeError, match="None of the ticked videos could be read"):
        engine.run([A], *DAYS, Ai(model="m"))


def test_no_fight_cards_is_not_the_end(youtube, ai, monkeypatch):
    def down(*_, **__):
        raise engine.requests.ConnectionError("down")
    monkeypatch.setattr(engine.requests, "get", down)
    monkeypatch.setattr(engine, "read_video", lambda *_: engine.Video("a", "x", "Show", DAYS[0], 60, False, "automatic", [(0.0, "hi")]))
    ai(lambda *_: "Fine")
    said = []
    engine.run([A], *DAYS, Ai(model="m"), said.append, prompt="Sum up", notes_too=False)
    assert any("Couldn't get the UFC cards (ConnectionError)" in x for x in said)


def test_which_event_a_video_is_about():
    day = dt.date(2026, 3, 19)
    card = engine.Event("UFC London", dt.date(2026, 3, 21), [("Movsar Evloev", "Lerone Murphy")])
    later = engine.Event("UFC Rio", dt.date(2026, 4, 25), [("A Oliveira", "B Silva")])

    def about(title):
        return engine.event_for(engine.Video("a", title, "Show", day), [later, card]).name
    assert about("Evloev vs Murphy: who wins?") == "UFC London"          # on a card
    assert about("Oliveira vs. Silva preview") == "UFC Rio"             # even one further away
    assert about("Jake Paul vs Cedric Doumbe") == "Jake Paul vs Cedric Doumbe"
    assert about("UFC picks and bets") == "UFC London"                  # the nearest
    assert about("Bankroll talk") == "Other fight talk"
    assert about("Ø vs Þ") == "Ø vs Þ"                                  # names with no plain letters
