"""Knocks on every online AI's real door with a made-up key. Each one should answer that the key is wrong.

Run: python tools/check_ais.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from extractor import ai  # noqa: E402

wrong = 0
for place, about in ai.PLACES.items():
    if place in ("ollama", "other"):
        continue
    try:
        said = "answered, but should have refused: " + ai.chat(ai.Ai(place, "no-such-model", key="made-up-key"), "hi", "hi")
    except (ai.AiGone, ai.NoAnswer) as ex:
        said = str(ex)
    ok = "didn't accept your key" in said
    wrong += not ok
    print("OK   " if ok else "WRONG", about["name"], "|", said)
sys.exit(wrong)
