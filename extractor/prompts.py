"""Every prompt you've run, so an old one can be used again. Nothing to save or name."""

import datetime as dt
import json
from typing import List

from . import engine, paths


def _file():
    return paths.data_dir() / "prompts.json"


def past() -> List[dict]:
    """The ones you keep at the top, then the last used first. The first time, they come from the pages made so far."""
    try:
        rows = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        rows = []
        for page in reversed(engine.all_pages()):
            rows = _add(rows, page["prompt"], page["made"].split(",")[0])
    return sorted(rows, key=lambda r: not r["top"])


def _add(rows: List[dict], text: str, day: str) -> List[dict]:
    """day is empty when it was typed but never run."""
    text = text.strip()
    if not text:
        return rows
    old = next((r for r in rows if r["text"] == text), {"text": text, "last": "", "times": 0, "top": False})
    if day:
        old = {**old, "last": day, "times": old["times"] + 1}
    return [old] + [r for r in rows if r["text"] != text]


def _save(rows: List[dict]) -> None:
    _file().write_text(json.dumps(rows, indent=1), encoding="utf-8")


def ran(text: str) -> None:
    _save(_add(past(), text, engine.nice_date(dt.date.today())))


def hold(text: str) -> None:
    """Something typed but not run, kept so that picking another prompt never loses it."""
    if text.strip() not in [r["text"] for r in past()]:
        _save(_add(past(), text, ""))


def keep_at_top(text: str, on: bool) -> None:
    _save([{**r, "top": on} if r["text"] == text else r for r in past()])


def delete(text: str) -> None:
    _save([r for r in past() if r["text"] != text])
