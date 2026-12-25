import datetime as dt
import json

import pytest

from extractor import engine
from extractor.namematch import match

DAYS = dt.date(2026, 3, 15), dt.date(2026, 3, 22)


def note(fighter, kind, bet, odds, stake, words, sec):
    return dict(fighter=fighter, kind=kind, bet=bet, odds=odds, stake=stake, who="", reason="r", words=words, sec=sec)


def video(title="Weekly show", text=((0.0, "hello"),), day=dt.date(2026, 12, 25), length=492):
    return engine.Video("vid", title, "Channel", day, length, False, "automatic", list(text))


def test_lists_only_finished_videos_in_the_dates():
    found = engine.list_videos("@test", *DAYS)
    assert [v["id"] for v in found] == ["a", "c"]


def test_notes_are_checked_against_what_was_said(ai):
    def answer(_, said, __):
        n = []
        if "minus one fifteen" in said:
            n += [note("A Voyev", "prop", "by decision", "-115", "", "voyev by decision here at minus one fifteen", 20),
                  note("Sam Patterson", "pick", "to win", "+160", "", "patterson is my favourite underdog of the week", 30)]
        if "mvp" in said:
            n.append(note("MVP", "pass", "no bet", "", "", "mvp i am passing on this one", 0))
        if "half a unit" in said:
            n.append(note("Lerone Murphy", "pick", "to win", "+250", "0.5u", "i like lorone murphy small at plus two", 3990))
        return json.dumps({"notes": n})
    ai(answer)
    page, counts = engine.run(engine.list_videos("@test", *DAYS), *DAYS, "localhost", "m")
    text = page.read_text(encoding="utf-8")
    assert counts["videos"] == 2 and counts["captions"] == 1
    for wanted in ("Movsar Evloev", "Watch at 0:20", "Watch at 10:00", "Watch at 1:06:40",
                   "couldn&#x27;t find these words", "price +250 wasn", "no captions: this one"):
        assert wanted in text, wanted
    assert [p["file"] for p in engine.past_pages()] == [page.name]


def test_a_fight_off_the_ufc_card_and_a_model_that_ignores_the_shape(ai, monkeypatch):
    v = video("BRUTAL KO!!! It's Over for Jake Paul...(Jake Paul vs Cedric Doumbe)",
              [(0.0, "what a night jake paul walked into it"), (30.0, "cedric dumbe lands the right hand and paul is out cold")])
    monkeypatch.setattr(engine, "read_video", lambda *_: v)

    def answer(system, _, shaped):
        assert "Jake Paul vs Cedric Doumbe" in system
        return "Sure! Here you go." if shaped else "```json\n" + json.dumps({"notes": [
            note("Cedric Doumbe", "what happened", "Knocks Paul out", "", "", "lands the right hand and paul is out cold", 30)]}) + "\n```"
    ai(answer)
    page, _ = engine.run([{"id": "vid", "title": v.title}], *DAYS, "localhost", "m")
    assert "<h3>Jake Paul vs Cedric Doumbe</h3>" in page.read_text(encoding="utf-8")


def test_own_prompt_joins_the_pieces_and_never_becomes_page_code(ai, monkeypatch):
    v = video(text=[(float(x), f"line {x}") for x in range(0, 3000, 10)], length=3000)
    monkeypatch.setattr(engine, "read_video", lambda *_: v)

    def answer(system, _, shaped):
        assert not shaped and "Who does he pick?" in system
        if system.startswith("Below are"):
            return "<think>hm</think>## Picks\n- **Prates** to win [75]\n- late [99999]\n<script>x</script>"
        return "- part [10]"
    asked = ai(answer)
    page, _ = engine.run([{"id": "vid", "title": v.title}], *DAYS, "localhost", "m", prompt="Who does he pick?", notes_too=False)
    text = page.read_text(encoding="utf-8")
    assert len(asked) > 5
    assert "<h4>Picks</h4>" in text and "&t=75s'>1:15</a>" in text and "&lt;script&gt;" in text
    assert "99999" not in text and "hm</think>" not in text


@pytest.mark.parametrize("title,fight", [
    ("BRUTAL KO!!! (Jake Paul vs Cedric Doumbe)", ("Jake Paul", "Cedric Doumbe")),
    ("Tyson Fury vs Anthony Joshua: Predictions and Breakdown & Bets", ("Tyson Fury", "Anthony Joshua"))])
def test_reads_the_fight_from_the_title(title, fight):
    assert fight in engine.event_for(video(title), []).fights


def test_names_heard_wrong_still_find_the_fighter():
    card = ["Movsar Evloev", "Lerone Murphy", "Brando Peričić", "Louie Sutherland", "Losene Keita"]
    for heard, real in (("Vloyev", "Movsar Evloev"), ("Brando Parachich", "Brando Peričić"), ("Laron Murphy", "Lerone Murphy")):
        assert match(heard, card).fighter == real, heard
    assert match("Kamara Usman", card).status != "sure"


def test_prices_as_people_say_them():
    assert "two oh five" in engine.said_ways("+205") and "one fifteen" in engine.said_ways("-115")
