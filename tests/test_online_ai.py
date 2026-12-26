"""The online AIs, with their servers stood in for. No key and no internet needed."""

import datetime as dt
import sys

import pytest

from extractor import ai as ais, config, engine, paths, secret
from extractor.ai import Ai, AiGone, NoAnswer

KEY = "sk-test-1234567890"


class Reply:
    def __init__(self, data, code=200, **headers):
        self.data, self.status_code, self.headers = data, code, headers

    def json(self):
        if self.data is None:
            raise ValueError("not json")
        return self.data


@pytest.fixture
def server(monkeypatch):
    """server(reply, reply...) answers in order, repeating the last. Returns what was sent."""
    def use(*replies):
        sent, left = [], list(replies)

        def request(method, url, headers=None, json=None, timeout=None):
            sent.append((method, url, headers, json))
            return left.pop(0) if len(left) > 1 else left[0]
        monkeypatch.setattr(ais.requests, "request", request)
        monkeypatch.setattr(ais.time, "sleep", lambda s: sent.append(("slept", s)))
        return sent
    return use


def says(text, end="stop"):
    return Reply({"choices": [{"message": {"content": text}, "finish_reason": end}]})


@pytest.mark.parametrize("place", [p for p, about in ais.PLACES.items() if about["how"] == "openai" and p != "other"])
def test_openai_style_places(server, place):
    sent = server(says("Prates wins"))
    assert ais.chat(Ai(place, "m1", key=f" {KEY}\n"), "rules", "the talk") == "Prates wins"
    method, url, headers, body = sent[0]
    assert (method, url) == ("POST", ais.PLACES[place]["base"] + "/chat/completions") and url.startswith("https://")
    assert headers == {"Authorization": f"Bearer {KEY}"} and body["model"] == "m1" and "temperature" not in body
    assert [m["content"] for m in body["messages"]] == ["rules", "the talk"]


def test_claude(server):
    sent = server(Reply({"content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": "Prates wins"}],
                         "stop_reason": "end_turn"}))
    assert ais.chat(Ai("claude", "m1", key=KEY), "rules", "the talk") == "Prates wins"
    _, url, headers, body = sent[0]
    assert url == "https://api.anthropic.com/v1/messages" and headers["x-api-key"] == KEY and headers["anthropic-version"]
    assert body["system"] == "rules" and body["max_tokens"] and "temperature" not in body


@pytest.mark.parametrize("reply,kind,words", [
    (Reply({"error": {"message": f"Incorrect API key: {KEY}"}}, 401), AiGone, "didn't accept your key"),
    (Reply([{"error": {"message": "API key not valid."}}], 400), AiGone, "didn't accept your key"),
    (Reply({"message": "Wrong API Key", "code": "wrong_api_key"}, 401), AiGone, "It said: Wrong API Key"),
    (Reply({"error": {"message": "no credits"}}, 402), AiGone, "out of credit"),
    (Reply({"error": {"message": "daily limit"}}, 429, **{"retry-after": "9000"}), AiGone, "limit"),
    (Reply(None, 503), AiGone, "trouble"),
    (Reply({"error": {"message": "context too long"}}, 400), NoAnswer, "context too long"),
    (says("half an ans", "length"), NoAnswer, "ran out of room"),
    (says(""), NoAnswer, "empty answer"),
    (Reply({"content": [], "stop_reason": "refusal"}), NoAnswer, "empty answer")])
def test_every_failure_is_said_in_plain_words(server, reply, kind, words):
    server(reply)
    with pytest.raises(kind, match=words) as ex:
        ais.chat(Ai("openai", "m1", key=KEY), "rules", "the talk")
    assert KEY not in str(ex.value)


def test_a_short_limit_is_waited_out(server):
    sent = server(Reply({"error": {"message": "slow down"}}, 429, **{"retry-after": "7"}), says("ok"))
    assert ais.chat(Ai("groq", "m1", key=KEY), "r", "t") == "ok" and ("slept", 8.0) in sent


def test_a_missing_or_odd_key_never_leaves_the_pc(server):
    sent = server(says("ok"))
    for key in ("", "ключ"):
        with pytest.raises(AiGone) as ex:
            ais.chat(Ai("openai", "m1", key=key), "r", "t")
        assert "ключ" not in str(ex.value)
    assert not sent


def test_model_lists_leave_out_what_cant_write(server):
    server(Reply({"data": [{"id": "models/gemini-a"}, {"id": "models/gemini-embedding-1"}, {"id": "models/gemini-b-tts"}]}))
    assert ais.models(Ai("gemini", key=KEY)) == ["gemini-a"]
    server(Reply({"data": [{"id": "z/paid"}, {"id": "a/pics", "architecture": {"output_modalities": ["image"]}}, {"id": "b/x:free"}]}))
    assert ais.models(Ai("openrouter", key=KEY)) == ["b/x:free", "z/paid"]


@pytest.mark.parametrize("typed,asks", [
    ("localhost:1234", "http://localhost:1234/v1"), ("192.168.1.5:8000/", "http://192.168.1.5:8000/v1"), ("my-pc:8000/v1", "http://my-pc:8000/v1"), ("mike-pc.local:1234", "http://mike-pc.local:1234/v1"),
    ("api.example.com", "https://api.example.com/v1"), ("https://api.example.com/inference/v1/chat/completions", "https://api.example.com/inference/v1"),
    ("https://x.com/v1/models", "https://x.com/v1"), (" ", "")])
def test_any_way_of_typing_an_address_works(typed, asks):
    assert ais.other_base(typed) == asks


def test_other_ai_with_and_without_a_key(server):
    sent = server(says("Prates wins"))
    assert ais.chat(Ai("other", "m1", "localhost:1234"), "r", "t") == "Prates wins"
    ais.chat(Ai("other", "m1", "localhost:1234", KEY), "r", "t")
    assert [s[2] for s in sent] == [{}, {"Authorization": f"Bearer {KEY}"}] and sent[0][1] == "http://localhost:1234/v1/chat/completions"
    server(Reply({"error": "no such model"}, 404))
    with pytest.raises(NoAnswer, match="localhost:1234 turned this one down. It said: no such model"):
        ais.chat(Ai("other", "m1", "localhost:1234"), "r", "t")


def test_answers_in_pieces_and_cut_off_ones(server):
    server(says([{"type": "thinking", "thinking": []}, {"type": "text", "text": "Prates "}, {"type": "text", "text": "wins"}]))
    assert ais.chat(Ai("mistral", "m", key=KEY), "r", "t") == "Prates wins"
    server(says("Prat", "insufficient_system_resource"))
    with pytest.raises(NoAnswer, match="DeepSeek stopped halfway"):
        ais.chat(Ai("deepseek", "m", key=KEY), "r", "t")


def test_model_lists_of_every_shape(server):
    server(Reply([{"id": "a/chat", "type": "chat"}, {"id": "a/draws", "type": "image"}, {"id": "a/new"}]))
    assert ais.models(Ai("together", key=KEY)) == ["a/new", "a/chat"]
    server(Reply({"data": [{"id": "m-ocr"}, {"id": "m-1", "capabilities": {"completion_chat": True}}, {"id": "m-1", "capabilities": {"completion_chat": True}},
                           {"id": "m-2", "capabilities": {"completion_chat": False}}]}))
    assert ais.models(Ai("mistral", key=KEY)) == ["m-1"]
    server(Reply("hello"))
    assert ais.models(Ai("other", address="localhost:1")) == []


@pytest.mark.parametrize("reply,asked", [(says("half", "length"), 1), (says("wont", "content_filter"), 1), (says("no notes here"), 2)])
def test_a_paid_ai_is_not_asked_again_after_a_no(server, monkeypatch, reply, asked):
    v = engine.Video("vid", "Prates vs Morales", "Show", dt.date(2026, 12, 25), 60, False, "automatic", [(5.0, "i like prates")])
    monkeypatch.setattr(engine, "read_video", lambda *_: v)
    sent = server(reply)
    page, counts = engine.run([{"id": "vid", "title": "t"}], v.day, v.day, Ai("openai", "big-model", key=KEY))
    assert len(sent) == asked and counts["notes"] == 0 and "Try another model" in page.read_text(encoding="utf-8")


def test_a_whole_run_with_a_key(server, monkeypatch):
    v = engine.Video("vid", "Prates vs Morales", "Show", dt.date(2026, 12, 25), 60, False, "automatic", [(5.0, "i like prates")])
    monkeypatch.setattr(engine, "read_video", lambda *_: v)
    sent = server(says("Prates it is [5]"), says('{"notes": [{"fighter": "Prates", "kind": "pick", "bet": "to win", "odds": "", '
                                                 '"stake": "", "who": "", "reason": "", "words": "i like prates", "sec": 5}]}'))
    page, counts = engine.run([{"id": "vid", "title": "t"}], v.day, v.day, Ai("openai", "big-model", key=KEY), prompt="Who?")
    text = page.read_text(encoding="utf-8")
    assert "Prates it is" in text and counts["notes"] == 1 and "big-model" in text and KEY not in text
    assert "JSON only" in sent[1][3]["messages"][0]["content"]


def test_keys_are_kept_per_place_and_locked_on_windows():
    s = config.load()
    s.remember(Ai("openai", "m1", key=KEY))
    s.remember(Ai("gemini", "m2", key="other"))
    s.remember(Ai(model="local", address="pc"))
    s.save()
    again = config.load()
    assert again.ai("openai") == Ai("openai", "m1", key=KEY) and again.ai("gemini").key == "other"
    assert again.ai("ollama") == Ai("ollama", "local", address="pc")
    on_disk = paths.config_path().read_text(encoding="utf-8")
    assert (KEY not in on_disk) == (sys.platform == "win32")
    again.remember(Ai("openai", "m1", key=""))
    assert "openai" not in again.keys
    assert secret.unlock("locked:bm90IGEga2V5") == "" and secret.unlock("") == ""
