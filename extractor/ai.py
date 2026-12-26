"""The AIs that can read a transcript: Ollama on your own PC, or an online one with your API key."""

import re
import time
from dataclasses import dataclass
from typing import List, Optional

import requests

CONTEXT, CONTEXT_STEP = 16384, 8192    # Ollama's memory: grows in steps so the whole transcript always fits
ANSWER_ROOM = 16000                   # kept free for the AI to think and answer
LONGEST_WAIT = 65                     # seconds to sit out a per-minute limit before giving up

# how: which way of asking it understands. skip: models in its list that can't write text.
PLACES = {
    "ollama": {"name": "Ollama on my own PC", "how": "ollama"},
    "openrouter": {"name": "OpenRouter", "how": "openai", "base": "https://openrouter.ai/api/v1",
                   "keys": "https://openrouter.ai/keys", "hint": "Many models with one key. Names ending in :free cost nothing.",
                   "skip": ""},
    "gemini": {"name": "Google Gemini", "how": "openai", "base": "https://generativelanguage.googleapis.com/v1beta/openai",
               "keys": "https://aistudio.google.com/apikey", "hint": "Has a free tier with a daily limit.",
               "skip": "embedding|image|tts|live|audio|veo|imagen|robotics|computer|aqa|lyria"},
    "groq": {"name": "Groq", "how": "openai", "base": "https://api.groq.com/openai/v1", "keys": "https://console.groq.com/keys",
             "hint": "Fast, but its small per-minute limit only suits short videos.", "skip": "whisper|guard|tts|orpheus|safeguard"},
    "openai": {"name": "OpenAI", "how": "openai", "base": "https://api.openai.com/v1", "keys": "https://platform.openai.com/api-keys",
               "hint": "Paid. Each video is billed to your OpenAI account.",
               "skip": "embedding|image|tts|audio|realtime|whisper|transcribe|dall-e|sora|moderation|instruct|davinci|babbage|codex|search"},
    "claude": {"name": "Claude", "how": "claude", "base": "https://api.anthropic.com/v1",
               "keys": "https://platform.claude.com/settings/keys", "hint": "Paid. Each video is billed to your Claude Console account.",
               "skip": ""},
    "mistral": {"name": "Mistral", "how": "openai", "base": "https://api.mistral.ai/v1", "keys": "https://console.mistral.ai/api-keys",
                "hint": "Each video counts towards your Mistral plan.", "skip": "embed|ocr|moderation|voxtral"},
    "deepseek": {"name": "DeepSeek", "how": "openai", "base": "https://api.deepseek.com", "keys": "https://platform.deepseek.com/api_keys",
                 "hint": "Paid. Each video comes off your DeepSeek balance.", "skip": ""},
    "grok": {"name": "Grok (xAI)", "how": "openai", "base": "https://api.grok.com/v1", "keys": "https://console.x.ai/team/default/api-keys",
             "hint": "Paid. Each video is billed to your xAI account.", "skip": "image|imagine|video|voice|embedding"},
    "together": {"name": "Together AI", "how": "openai", "base": "https://api.together.ai/v1",
                 "keys": "https://api.together.ai/settings/projects/~current/api-keys", "hint": "Paid. Many open models with one key.",
                 "skip": ""},
    "cerebras": {"name": "Cerebras", "how": "openai", "base": "https://api.cerebras.ai/v1", "keys": "https://cloud.cerebras.ai",
                 "hint": "Very fast, with a few open models.", "skip": ""},
    "other": {"name": "Other (any address)", "how": "openai", "skip": "embed",
              "hint": "For LM Studio and most other AIs. Leave the key empty if it needs none."},
}


@dataclass
class Ai:
    """One AI, ready to ask."""
    place: str = "ollama"
    model: str = ""
    address: str = ""           # Ollama and other
    key: str = ""               # everything else

    @property
    def name(self) -> str:
        return re.sub(r"^\w+://|/.*", "", self.base) or "That AI" if self.place == "other" else PLACES[self.place]["name"]

    @property
    def base(self) -> str:
        return other_base(self.address) if self.place == "other" else PLACES[self.place]["base"]

    @property
    def online(self) -> bool:
        return self.place != "ollama"


class AiGone(RuntimeError):
    """The AI can't be used right now: off, too slow, a wrong key or model."""


class NoAnswer(ValueError):
    """The AI gave nothing usable. The message says why, in words for the page."""


# ---- Ollama -------------------------------------------------------------------------------------
def ollama_base(address: str) -> str:
    a = address.strip().rstrip("/")
    if a and "://" not in a:
        a = "http://" + a
    if a and a.count(":") < 2:
        a += ":11434"
    return a


def ollama_models(address: str) -> List[str]:
    r = requests.get(f"{ollama_base(address)}/api/tags", timeout=10)
    r.raise_for_status()
    names = [m.get("name") or m.get("model") for m in r.json().get("models", [])]
    want = ("gpt-oss", "qwen", "gemma", "llama", "mistral")
    return sorted(names, key=lambda n: next((i for i, w in enumerate(want) if n.startswith(w)), 9))


def model_limit(address: str, model: str) -> int:
    """The most this model can hold, or 0 if Ollama doesn't say."""
    try:
        r = requests.post(f"{ollama_base(address)}/api/show", timeout=10, json={"model": model})
        r.raise_for_status()
        info = r.json().get("model_info") or {}
    except (requests.RequestException, ValueError):
        return 0
    return next((int(n) for k, n in info.items() if k.endswith(".context_length")), 0)


def context_for(address: str, model: str, text: str) -> int:
    """Memory for the whole transcript plus an answer. Ollama quietly drops whatever doesn't fit, so never ask for less."""
    need = len(text) // 3 + ANSWER_ROOM                      # captions run at about 3.5 letters a token
    size = max(CONTEXT, -(-need // CONTEXT_STEP) * CONTEXT_STEP)
    if size <= CONTEXT:
        return size
    limit = model_limit(address, model)
    if limit and need > limit:
        raise NoAnswer(f"This video is too long for {model} to read whole. Pick a model with a bigger context.")
    return min(size, limit) if limit else size


# gpt-oss sometimes talks to itself before the real answer: "We need to produce... Let's write..."
SELF_TALK = re.compile(r"\s*(?:The (?:assistant|user)\b|We (?:need to|should|must|have to)\b|"
                       r"Let's (?:produce|write|craft|answer|provide)\b)[^\n]*?(?:[.!?](?!\d)|(?=\n))")


def tidy_answer(text: str) -> str:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    while m := SELF_TALK.match(text):
        text = text[m.end():]
    return text.strip()


def ollama_said(r) -> str:
    try:
        return str(r.json()["error"])[:300]
    except (ValueError, TypeError, KeyError):
        return f"error {r.status_code}"


def ask_ollama(address: str, model: str, system: str, user: str, shape: Optional[dict], think: str) -> str:
    """Asks twice if need be: a model that thinks too long can run out of room and answer nothing.
    think is for gpt-oss only: low is quicker, but it makes things up."""
    size = context_for(address, model, system + user)
    for temperature in (0.1, 0.5):
        try:
            r = requests.post(f"{ollama_base(address)}/api/chat", timeout=900, json={
                "model": model, "stream": False, **({"format": shape} if shape else {}),
                **({"think": think} if "gpt-oss" in model else {}),
                "options": {"temperature": temperature, "num_ctx": size, "num_predict": ANSWER_ROOM},   # or it can loop for ever
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
            r.raise_for_status()
            got = r.json()
        except requests.HTTPError as ex:         # it's on, but it can't: no such model, not enough memory
            raise AiGone(f"Ollama couldn't run {model}. It said: {ollama_said(ex.response)}")
        except (requests.RequestException, ValueError) as ex:
            raise AiGone(f"The AI didn't answer ({ex.__class__.__name__}). Is the Ollama PC still on? The transcript "
                         "is saved, so it won't be pulled again.")
        text = tidy_answer((got.get("message") or {}).get("content") or "")
        if text and got.get("done_reason") != "length":
            return text
    raise NoAnswer("The AI ran out of room before it finished, twice. Try again, or try another model." if text
                   else "The AI gave an empty answer, twice. Try again, or try another model.")


# ---- online ----------------------------------------------------------------------------------
def other_base(address: str) -> str:
    """What you typed for Other, as an address to ask: "localhost:1234" is http://localhost:1234/v1."""
    a = address.strip().rstrip("/")
    if a and "://" not in a:
        host = re.split(r"[:/]", a)[0]
        a = ("http://" if "." not in host or re.search(r"^[\d.]+$|\.(local|lan|home|internal)$", host) else "https://") + a      # your own network, or the internet
    a = re.sub(r"/(chat/completions|completions|models)$", "", a)
    return a + "/v1" if a and a.count("/") == 2 else a


def headers(ai: Ai) -> dict:
    key = "".join(ai.key.split())
    if ai.place == "other" and not key:
        return {}
    if not key or not key.isascii():
        raise AiGone(f"Paste your {ai.name} key first." if not key else f"That doesn't look like a {ai.name} key. Copy it again.")
    if PLACES[ai.place]["how"] == "claude":
        return {"x-api-key": key, "anthropic-version": "2026-10-21"}
    return {"Authorization": f"Bearer {key}"}


def call(ai: Ai, path: str, body: Optional[dict] = None) -> dict:
    """One request. Sits out a short per-minute limit, and turns every failure into plain words without the key in it."""
    for go in range(3):
        try:
            r = requests.request("POST" if body else "GET", ai.base + path, headers=headers(ai), json=body,
                                 timeout=(15, 600))
        except requests.RequestException as ex:
            raise AiGone(f"Couldn't reach {ai.name} ({ex.__class__.__name__}). Check your internet and try again.") from None
        if r.status_code != 429 or go == 2:
            break
        wait = r.headers.get("retry-after", "20")
        wait = float(wait) if re.fullmatch(r"[\d.]+", wait) else LONGEST_WAIT + 1
        if wait > LONGEST_WAIT:
            break
        time.sleep(wait + 1)
    try:
        got = r.json()
    except ValueError:
        got = {}
    if isinstance(got, list):                    # Gemini wraps its errors in a list, Together sends its models as one
        got = got[0] if r.status_code >= 400 and got and isinstance(got[0], dict) else {"data": got}
    if not isinstance(got, dict):
        got = {}
    wrong = got.get("error")
    if r.status_code < 400 and not wrong:
        return got
    said = (wrong.get("message") if isinstance(wrong, dict) else wrong) or got.get("message") or got.get("detail") or f"error {r.status_code}"
    key = "".join(ai.key.split())
    said = " ".join((str(said).replace(key, "(your key)") if key else str(said)).split())[:300]     # some repeat it back
    if r.status_code in (401, 403) or "api key" in said.lower():
        raise AiGone(f"{ai.name} didn't accept your key. It said: {said}")
    if r.status_code == 402:
        raise AiGone(f"Your {ai.name} account is out of credit. It said: {said}")
    if r.status_code == 429:
        raise AiGone(f"You've hit {ai.name}'s limit for now. It said: {said}")
    if r.status_code >= 500:
        raise AiGone(f"{ai.name} is having trouble right now. It said: {said}")
    raise NoAnswer(f"{ai.name} turned this one down. It said: {said}")


def ask_online(ai: Ai, system: str, user: str) -> str:
    for _ in range(2):                           # an empty answer is asked for once more
        if PLACES[ai.place]["how"] == "claude":
            got = call(ai, "/messages", {"model": ai.model, "max_tokens": ANSWER_ROOM, "system": system,
                                         "messages": [{"role": "user", "content": user}]})
            text = "".join(b.get("text", "") for b in got.get("content", []) if b.get("type") == "text")
            end = got.get("stop_reason")
        else:
            body = {"model": ai.model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
            if ai.place == "openrouter":         # otherwise it sets money aside for the longest answer possible
                body["max_tokens"] = ANSWER_ROOM
            first = (call(ai, "/chat/completions", body).get("choices") or [{}])[0]
            text, end = (first.get("message") or {}).get("content") or "", first.get("finish_reason")
            if isinstance(text, list):           # Mistral's thinking models answer in pieces
                text = "".join(str(t.get("text") or "") for t in text if isinstance(t, dict) and t.get("type") == "text")
        if end in ("error", "aborted", "insufficient_system_resource"):
            raise NoAnswer(f"{ai.name} stopped halfway. Try again, or try another model.")
        if end in ("length", "max_tokens", "model_length"):
            raise NoAnswer("The AI ran out of room before it finished. Try another model.")
        if end in ("refusal", "content_filter"):
            raise NoAnswer(f"{ai.name} wouldn't answer this one. Try another model.")
        if tidy_answer(text):
            return tidy_answer(text)
    raise NoAnswer("The AI gave an empty answer, twice. Try again, or try another model.")


NOT_WRITERS = ("image", "embedding", "moderation", "rerank", "audio", "video", "transcribe")       # how Together sorts its models


def online_models(ai: Ai) -> List[str]:
    got = call(ai, "/models?limit=1000" if ai.place == "claude" else "/models").get("data") or []
    skip = PLACES[ai.place]["skip"]
    names = []
    for m in got:
        makes = (m.get("architecture") or {}).get("output_modalities") or ["text"]
        writes = (m.get("capabilities") or {}).get("completion_chat", True) if isinstance(m.get("capabilities"), dict) else True
        name = str(m.get("id", "")).removeprefix("models/")
        if name and "text" in makes and writes and m.get("type") not in NOT_WRITERS and not (skip and re.search(skip, name)):
            names.append(name)
    names = list(dict.fromkeys(names))
    if ai.place == "openrouter":
        return sorted(names, key=lambda n: (not n.endswith(":free"), n))
    return names if ai.place == "claude" else sorted(names, reverse=True)       # newest near the top


# ---- either kind --------------------------------------------------------------------------------
def models(ai: Ai) -> List[str]:
    return online_models(ai) if ai.online else ollama_models(ai.address)


def chat(ai: Ai, system: str, user: str, shape: Optional[dict] = None, think: str = "medium") -> str:
    return ask_online(ai, system, user) if ai.online else ask_ollama(ai.address, ai.model, system, user, shape, think)
