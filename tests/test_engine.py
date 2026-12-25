import datetime as dt
import json

import pytest

from extractor import ai as ais, engine
from extractor.ai import Ai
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
    page, counts = engine.run(engine.list_videos("@test", *DAYS), *DAYS, Ai(model="m"))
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
    page, _ = engine.run([{"id": "vid", "title": v.title}], *DAYS, Ai(model="m"))
    assert "<h3>Jake Paul vs Cedric Doumbe</h3>" in page.read_text(encoding="utf-8")


def run_prompt(monkeypatch, v, model="m"):
    monkeypatch.setattr(engine, "read_video", lambda *_: v)
    log = []
    page, _ = engine.run([{"id": "vid", "title": v.title}], *DAYS, Ai(model=model), log=log.append,
                         prompt="Who does he pick?", notes_too=False)
    return page.read_text(encoding="utf-8"), log


def test_own_prompt_reads_the_whole_video_at_once_and_never_becomes_page_code(ai, monkeypatch):
    v = video(text=[(float(x), f"line {x} " + "blah " * 20) for x in range(0, 9000, 10)], length=9000)

    def answer(system, said, shaped):
        assert not shaped and "Who does he pick?" in system
        assert "[0] line 0 " in said and " line 8990 " in said
        return "<think>hm</think>## Picks\n- **Prates** to win [75]\n- late [99999]\n- early [0–13]\n<script>x</script>"
    asked = ai(answer)
    text, _ = run_prompt(monkeypatch, v)
    assert len(asked) == 1
    assert asked[0]["options"]["num_ctx"] > len(asked[0]["messages"][1]["content"]) / 3.5 + 4000
    assert "<h4>Picks</h4>" in text and "&t=75s'>1:15</a>" in text and "&t=13s'>0:13</a>" in text and "&lt;script&gt;" in text
    assert "99999" not in text and "hm</think>" not in text


def test_no_sorted_notes_does_not_say_the_video_was_useless(ai, monkeypatch):
    monkeypatch.setattr(engine, "read_video", lambda *_: video())
    ai(lambda _, __, shaped: '{"notes": []}' if shaped else "- Prates to win")
    page, _ = engine.run([{"id": "vid", "title": "t"}], *DAYS, Ai(model="m"), prompt="Who does he pick?")
    text = page.read_text(encoding="utf-8")
    assert "Prates to win" in text and "nothing useful" not in text and "no separate notes" in text


def test_captions_are_joined_into_sentences_without_losing_a_word():
    v = video()
    v.lines = [(2.0, "He won. But I"), (4.0, "am not sure"), (6.0, "why. Maybe"), (50.0, "luck")]
    assert engine.sentences(v) == "[2] He won.\n[2] But I am not sure why.\n[6] Maybe\n[50] luck"


def test_prices_are_not_split_into_two_sentences():
    v = video()
    v.lines = [(5.0, "I got him at 1.85 with $2.50 on it. Then"), (9.0, "I stopped.")]
    assert engine.sentences(v) == "[5] I got him at 1.85 with $2.50 on it.\n[5] Then I stopped."


def test_finished_answers_are_kept_when_the_ai_stops_answering(ai, monkeypatch):
    two = {i: engine.Video(i, i, "Channel", dt.date(2026, 12, 25), 60, False, "automatic", [(0.0, "hello")]) for i in "ab"}
    monkeypatch.setattr(engine, "read_video", lambda item, *_: two[item["id"]])
    replies = ["Prates wins"]

    def answer(*_):
        if not replies:
            raise engine.requests.ReadTimeout("slow")
        return replies.pop()
    ai(answer)
    todo = [{"id": i, "title": i} for i in "ab"]
    page, _ = engine.run(todo, *DAYS, Ai(model="m"), prompt="Who wins?", notes_too=False)
    text = page.read_text(encoding="utf-8")
    assert "Prates wins" in text and "The AI didn&#x27;t answer" in text.replace("n't", "n&#x27;t")
    with pytest.raises(RuntimeError):
        engine.run(todo, *DAYS, Ai(model="m"), prompt="Who wins?", notes_too=False)


def test_an_answer_has_a_length_limit_and_both_kinds_of_time_become_links(ai, monkeypatch):
    asked = ai(lambda *_: "He might retire. 【0】 Or not. [0]")
    page = run_prompt(monkeypatch, video(), "gpt-oss:20b")
    assert asked[0]["options"]["num_predict"] == ais.ANSWER_ROOM
    assert "【" not in str(page) and engine.answer_html("a 【0】 b [0]", video()).count("<a href") == 2


def test_an_empty_answer_is_asked_again(ai, monkeypatch):
    replies = ["", "- Prates [0]"]
    asked = ai(lambda *_: replies.pop(0))
    text, _ = run_prompt(monkeypatch, video())
    assert len(asked) == 2 and "<li>Prates" in text and "empty answer" not in text


def test_no_answer_twice_is_said_out_loud(ai, monkeypatch):
    ai(lambda *_: "")
    text, log = run_prompt(monkeypatch, video())
    assert "The AI gave an empty answer" in text and any("empty answer" in line for line in log)


def test_a_video_too_long_for_the_model_says_so_and_is_not_cut(ai, monkeypatch):
    asked = ai(lambda *_: "- hi")
    monkeypatch.setattr(ais, "model_limit", lambda *_: 20000)
    text, _ = run_prompt(monkeypatch, video(text=[(0.0, "blah " * 20000)]))
    assert not asked and "too long for m to read whole" in text


def test_only_gpt_oss_is_told_how_much_to_think(ai, monkeypatch):
    asked = ai(lambda *_: '{"notes": []}')
    run_prompt(monkeypatch, video(), "gpt-oss:20b")
    run_prompt(monkeypatch, video(), "gemma3")
    engine.ask(Ai(model="gpt-oss:20b"), video(), engine.event_for(video(), []))
    assert asked[0]["think"] == "medium" and "think" not in asked[1]     # low gets facts wrong
    assert asked[2]["think"] == "medium"         # low thinking makes up the quotes


@pytest.mark.parametrize("said,kept", [
    ("The assistant's last message is nonsense. We need to produce a correct answer. Let's produce a concise summary "
     "with bullet points and timestamps.Fighters\n* Jake Paul", "Fighters\n* Jake Paul"),
    ("- Paul said we need to talk. Let's write that down.", "- Paul said we need to talk. Let's write that down.")])
def test_the_ai_talking_to_itself_is_left_out(said, kept):
    assert ais.tidy_answer(said) == kept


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
